"""읽기 전용: ingest 의 derivation_key 를 쓰기 없이 재계산해 기존 산출물과 대조.
경로 A = recipe(recipes/police) 해석 경로, 경로 B = 각 산출물 resolved_config.yaml(--params) 경로.
lookup 은 keyindex.check_pointer(읽기 전용) + manifest 훑기(포인터 재기록 없음)."""
import json, sys
from pathlib import Path
from pmodel_ingest import cli as C, register as R, source_set as S
from pmodel_ingest.params import RegisterParams, PRODUCES_TEXT, PRODUCES_QA
from pmodel_ingest._vendor import keyindex as K, manifest as M

ROOT = Path("/DATA/police-model"); OUT = ROOT / "output"; CORPUS = ROOT / "corpus"; REC = ROOT / "recipes/police"
print("source_digest", R.source_digest()); print("engine", R.engine_versions())

def scan(name, key):
    d = OUT / "ingest" / name
    for c in sorted(d.iterdir()) if d.is_dir() else []:
        m = M.read_manifest(c) if (c / "manifest.json").is_file() else None
        if m and m.get("derivation_key") == key:
            return c
    return None

def chain(params, review, names, tag):
    roles = [("raw", names[0])]
    if params.adapter in PRODUCES_TEXT: roles.append(("text", names[1]))
    if params.adapter in PRODUCES_QA: roles.append(("qa", names[2]))
    inv = S.inventory(params, CORPUS); parents = []; res = []
    for role, name in roles:
        key = R.derivation(params, list(parents), role, review, inv)
        ptr, why = K.check_pointer(OUT, key, tool="ingest", name=name)
        sc = scan(name, key)
        hit = ptr or sc
        res.append((tag, params.source, role, name, key[7:19], "PTR" if ptr else "-", "SCAN" if sc else "-",
                    str(hit.relative_to(OUT)) if hit else "MISS"))
        if hit is None: break
        parents.append({"role": role, "content_id": M.read_manifest(hit)["content_id"]})
    return res

rows = []
runs = C.recipe_runs(REC)
done = {p.name for p in (OUT / "_runs/register").iterdir()}
for run in runs:
    p0 = run.get("source_entry") or run.get("id")
    if p0 not in done: continue
    val, _ = C.config_value(REC, *str(run.get("enabled_by", "")).split("."))
    v = str(val).lower() if val is not None else ""
    p, _o = C.params_from_run(REC, run, register_only=(v == "register_only"))
    review = C.source_review_of(REC, p["source"])
    params = RegisterParams.model_validate(p)
    stem = p["source"].replace("_", "-"); outs = run.get("outputs") or {}
    names = (outs.get("raw") or f"{stem}-raw", outs.get("text") or f"{stem}-text", outs.get("qa") or f"{stem}-qa")
    rows += chain(params, review, names, f"A(enabled_by={v})")
# 경로 B: 각 raw 산출물의 resolved_config 로
for rc in sorted((OUT / "ingest").glob("*-raw/*/resolved_config.yaml")):
    raw, review = C.load_params_file(rc)
    params = RegisterParams.model_validate(raw)
    nm = rc.parent.parent.name; stem = nm[:-4]
    rows += chain(params, review, (nm, f"{stem}-text", f"{stem}-qa"), "B")
for r in rows: print(*r, sep="\t")
hits = {r[7] for r in rows if r[7] != "MISS"}
print("MISS rows:", sum(r[7] == "MISS" for r in rows), "distinct hit dirs:", len(hits))
