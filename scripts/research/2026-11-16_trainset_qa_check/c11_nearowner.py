"""11. T9 근접 적중의 주인 나눔 독립 재계산 — 회차 2 방법(색인 항목의 주인 = 보존 조 문항을 다시 지어 16 밴드 전부 + 길이 일치로 복원) 을
회차 2 후보 목록(/tmp/de6/law_cands.jsonl, eval_similar 60,314) 전수에 적용. 도구의 near_owners(완전 일치 열쇠)와 별개 방법.
읽기만. 임시 루트 /tmp/ts-real4 의 링크를 씀."""
import json, os, sys, random
from collections import Counter
from pathlib import Path

W = "/DATA/police-model/.claude/worktrees/agent-a90b9dcd7c124dabc/tools/trainset"
sys.path.insert(0, W + "/src")
sys.path.insert(0, W + "/tests")
import trainset_testlib as L
from pmodel_trainset import checks as C
from pmodel_trainset import doctasks as D
from pmodel_trainset import articles as A
from pmodel_trainset import nearhash as NH
from pmodel_trainset._vendor import manifest as M

REAL = Path("/DATA/police-model/output")
out = Path("/tmp/ts-real4/output")
links = {
    "law-clean": "prep/law-clean/5d7fc3014a2d", "clean-marks": "prep/clean-marks/9cb2b5758314",
    "reg": "pbench/id-registry-study-v0/8b1408a33847", "regf": "pbench/id-registry-v01/a2c512702d56",
    "bl": "pbench/blocklist-v01/c071258a33a6", "ni": "pbench/near-index-v01/7c231ef9215f",
}
refs = {}
for k, rel in links.items():
    m = M.read_manifest(out / rel)
    refs[k] = {"ref": f"art://{k}", "content_id": m["content_id"], "path": "<output>/" + rel}
vb = sorted((out / "trainset/trainset-verifiers").glob("*/manifest.json"))[0].parent
vref = {"ref": "art://v", "content_id": M.read_manifest(vb)["content_id"], "path": "<output>/" + vb.relative_to(out).as_posix()}
p = L.build_params(
    {"clean": refs["law-clean"], "marks": refs["clean-marks"], "registry": refs["reg"], "registry_final": refs["regf"],
     "blocklist": refs["bl"], "near_index": refs["ni"], "verifiers": vref},
    ["article_number", "article_cloze"],
    near_dup={"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 3,
              "answer_token_vocab": ["O", "X", "예", "아니오", "갑", "을", "병", "정", "가", "나", "다", "라"]},
)
pp = C.BuildParams.model_validate(p)
ctx = C.build_ctx(pp, out)
bd = ctx.bd; idx = bd.near
print("색인 항목", len(idx.lens), flush=True)
docs = {d["id"]: d for d in ctx.docs if (d.get("metadata") or {}).get("doc_kind") == "law_main"}

def entry_hits(question, options):
    res = {}
    for vi, (text, Ln, bands) in enumerate(NH.variants(question, options, idx)):
        hits = Counter()
        for b in bands or ():
            for e in idx.by_band.get(b, ()): hits[e] += 1
        for e, n in hits.items():
            le = idx.lens[e]
            if n >= NH.GEN_MIN_BAND_HITS and min(Ln, le) >= NH.GEN_LEN_RATIO * max(Ln, le, 1):
                if e not in res or n > res[e][0]: res[e] = (n, vi)
    return res

owner = {}
for did, doc in docs.items():
    held = bd.held.held_items_of(did)
    if not held: continue
    arts = A.judge(doc["text"]); elig = [a.key for a in arts if a.reason is None]
    for a in arts:
        if a.key in held and a.reason is None:
            q = D.ARTICLE_TMPL.format(law=D.law_name(doc), title=a.title)
            wrong = D.distractors(did, a.key, elig, 0)
            order = D.shuffle(f"article_number:{did}:{a.key}", [a.key, *wrong], 0)
            for opts in (order, []):
                t0, L0, _k = NH.compose(NH.norm(q), [NH.norm(o) for o in opts])
                hits = Counter()
                for b in NH.bands_of(t0):
                    for e in idx.by_band.get(b, ()): hits[e] += 1
                for e, n in hits.items():
                    if n == 16 and idx.lens[e] == L0: owner[e] = (did, a.key)
print("주인 되짚은 색인 항목(독립 16 밴드 방법)", len(owner), "/", len(idx.lens), flush=True)
# 도구의 되짚기
tool_owner = bd.near_owner
print("도구 near_owner 항목", len(tool_owner), "독립 방법과 같은 항목집합", set(tool_owner) == set(owner), "교집합", len(set(tool_owner) & set(owner)),
      "주인 문서 불일치", sum(1 for e in set(tool_owner) & set(owner) if tool_owner[e] != owner[e][0]), flush=True)
rows = [json.loads(l) for l in open("/tmp/de6/law_cands.jsonl")]
rows = [r for r in rows if r["t"] == "article_number" and r["why"] == "eval_similar"]
print("회차 2 후보 중 eval_similar", len(rows), flush=True)
cnt = Counter(); cnt_tool = Counter()
for r in rows:
    did = r["id"].split(":", 1)[1].rsplit(":", 1)[0]
    res = entry_hits(r["q"], r["opt"])
    owners = {owner[e][0] for e in res if e in owner}
    cls = "same_law" if did in owners else ("other_law" if owners else "not_law_item")
    cnt[cls] += 1
    cnt_tool[bd.near_owner_class(r["q"], r["opt"], did)] += 1
n = sum(cnt.values())
print("독립(16밴드 주인) :", dict(cnt), {k: round(v / n, 4) for k, v in cnt.items()})
print("도구(near_owner_class):", dict(cnt_tool))
