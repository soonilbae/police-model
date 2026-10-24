"""진단 전용(data-engineer, 2026-10-24) — 산출물의 각 문서를 엔진 캐시에서 다시 병합해(제품 코드를 import 만, 고치지 않음)
「문서 단위 검사 전」 레코드와 엔진 블록(type·bbox·content)을 꺼낸다. 격리된 문서(만든 본문을 버림)를 보려고 씀.

실행: nice -n 15 .venv/bin/python -I s01_replay.py <산출물 디렉터리> [...] → work/research/2026-10-24_pdf2md_quality/replay/<name>.jsonl.zst
  - 캐시 키 = 제품 cache_key(file_sha256 = 선정 목록 sha256, pages = 제품 triage 의 kept, versions·weights = measures)
  - doc_check 는 원래 함수를 그대로 부르되 그 결과를 「전부」 기록(제품은 첫 이름 하나·DETAIL_MAX 로 자름)
  - 재생 md 의 sha 가 산출물 md 의 sha 와 같은지(격리 문서 제외) 대조 — 재생이 산출과 같음을 확인
쓰기: work/ 아래만. 캐시는 읽기만(EngineCache.get).
"""
import json, os, sys, hashlib, collections
from pathlib import Path
import zstandard

BASE = Path("/DATA/police-model")
OUT = BASE / "work/research/2026-10-24_pdf2md_quality/replay"
SEL = BASE / "recipes/police/pilots/pdf2md_pilot_2026-10.tsv"

from pmodel_pdf2md import run as RUN, checks as C  # noqa: E402
from pmodel_pdf2md.params import ConvertParams  # noqa: E402
from pmodel_pdf2md.engine.cache import EngineCache, cache_key  # noqa: E402
from pmodel_pdf2md.model import EngineOutcome  # noqa: E402


def zread(p):
    raw = zstandard.ZstdDecompressor().stream_reader(open(p, "rb")).read()
    return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]


def main(art):
    art = Path(art)
    man = json.load(open(art / "manifest.json", encoding="utf-8"))
    meas = json.load(open(art / "measures.json", encoding="utf-8"))
    rc = json.loads("".join(l for l in open(art / "resolved_config.yaml", encoding="utf-8") if not l.startswith("#")))
    p = ConvertParams.model_validate(rc["params"])
    eng = meas["pdf2md.engine"]
    ctx = C.Ctx(corpus_dir=BASE / "corpus", output_dir=OUT / "_unused", work_dir=BASE / "work", repo_root=BASE)
    cache = EngineCache(BASE / "work/pdf2md/engine_cache")
    sel = {}
    for l in open(SEL, encoding="utf-8"):
        if l.startswith("#"):
            continue
        f = l.rstrip("\n").split("\t")
        if f[0] == "source":
            hdr = f
            continue
        r = dict(zip(hdr, f))
        sel[r["path"]] = r
    recs = []
    for sh in sorted((art / "documents").glob("*.jsonl.zst")):
        recs += zread(sh)
    OUT.mkdir(parents=True, exist_ok=True)
    out_path = OUT / f"{man['name']}.jsonl.zst"
    cctx = zstandard.ZstdCompressor(level=6)
    lines = []
    stat = collections.Counter()
    for r0 in recs:
        path = r0["source_id"][4:]
        s = sel[path]
        row = {"id": r0["source_id"], "path": path, "sha256": s["sha256"], "size": int(s["size"]), "script": s.get("script"), "format": "pdf"}
        prep = RUN.prepare(row, p, ctx, eng["versions"])
        o = {"path": path, "artifact_failure": r0.get("failure"), "replayed": False}
        if prep.done:
            o["note"] = "prepare 에서 끝남(엔진 안 부름)"
            lines.append(o)
            stat["prepare_done"] += 1
            continue
        key = cache_key(file_sha256=s["sha256"], pages=sorted(prep.kept), engine=p.engine, versions=eng["versions"],
                        weights_lock_sha256=eng.get("weights_lock_sha256"), tier=p.tier, seed=p.seed)
        hit = cache.get(key)
        if hit is None:
            o["note"] = f"캐시 미적중 key={key[:16]}"
            lines.append(o)
            stat["cache_miss"] += 1
            continue
        out = EngineOutcome(job_id=row["id"], result=hit, cache_hit=True, attempts=[])
        captured = {}
        orig = C.doc_check

        def cap(rec, layers):
            res = orig(rec, layers)
            captured["res"] = res
            captured["rec"] = json.loads(json.dumps(rec, ensure_ascii=False))
            return res
        C.doc_check = cap
        try:
            rec, side = RUN.finish(prep, out, p, ctx)
        finally:
            C.doc_check = orig
        pre = captured.get("rec") or rec
        same = hashlib.sha256(pre["md"].encode()).hexdigest() == hashlib.sha256((r0.get("md") or "").encode()).hexdigest()
        if not r0.get("failure"):
            stat["md_same" if same else "md_differs"] += 1
        o.update(replayed=True, cache_key=key, md_same_as_artifact=same, doc_check_all=captured.get("res"),
                 record_pre_check=pre,
                 engine_pages=[{"page": ep.page, "width_pt": ep.width_pt, "height_pt": ep.height_pt,
                                "blocks": [{"index": b.index, "type": b.type, "bbox": list(b.bbox), "content": b.content,
                                            "continues_prev": b.continues_prev, "has_html": bool(b.html)} for b in ep.blocks]}
                               for ep in hit.pages])
        lines.append(o)
    with open(out_path, "wb") as fh:
        fh.write(cctx.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in lines).encode("utf-8")))
    print(man["name"], dict(stat), "→", out_path)


if __name__ == "__main__":
    for a in sys.argv[1:]:
        main(a)
