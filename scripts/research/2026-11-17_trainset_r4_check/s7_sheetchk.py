import sys, os, glob, hashlib, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src")
from common import *
from collections import Counter, defaultdict
from pmodel_trainset import interp as IP
rows = list(iter_zst(f"{ROOT}/{RUNS['sheet']}/rows/shard_000000.jsonl.zst"))
keys = list(iter_zst(f"{ROOT}/{RUNS['sheet']}/key/shard_000000.jsonl.zst"))
h = [hashlib.sha256(("sheet:0:" + k["qa_id"]).encode()).hexdigest() for k in keys]
print("해시 오름차순", h == sorted(h), "row_id 접미 = 기록 id sha 앞 6", all(r["row_id"].split("-")[1] == hashlib.sha256(k["qa_id"].encode()).hexdigest()[:6] for r, k in zip(rows, keys)))
# 보존 목록
res = set(); resdoc = set()
for d in ("id-registry-study-v0/8b1408a33847", "id-registry-v01/a2c512702d56"):
    for p in sorted(glob.glob(f"{REAL}/pbench/{d}/units/*.zst")):
        for r in iter_zst(p):
            res.add(r["unit_id"]); resdoc.add(r.get("doc_id"))
print("시트 행이 보존 단위", sum(("record:" + k["qa_id"]) in res for k in keys), "문서 단위", sum(k["doc_id"] in resdoc or ("doc:" + k["doc_id"]) in res for k in keys))
docs = {}
for d in ("prep/aihub-admin-clean/b76a9c9b0334", "prep/aihub-criminal-clean/51649befdd65"):
    for p in sorted(glob.glob(f"{REAL}/{d}/documents/*.zst")):
        for r in iter_zst(p):
            if r["id"] in {k["doc_id"] for k in keys}: docs[r["id"]] = r["text"]
ok = Counter()
for k in keys:
    pol, cue, q, a, fs = IP.judge_doc(docs[k["doc_id"]])
    ok["pol_equal"] += pol == k["polarity"]
    ok["cue_equal"] += cue == k["cue"]
print(dict(ok), "qa_id 고유", len({k["qa_id"] for k in keys}), "doc 고유", len({k["doc_id"] for k in keys}))
# 첫 기록(id 최소)인가 — 같은 문서를 가리키는 해석례 기록 중
grp = defaultdict(list)
for d in ("ingest/aihub-admin-qa/926dc93a912f",):
    for p in sorted(glob.glob(f"{REAL}/{d}/records/*.zst")):
        for r in iter_zst(p):
            if r["metadata"].get("subset") in ("interp_qa", "interp_sum") and (r.get("doc_ref") or {}).get("resolved"):
                grp[r["doc_ref"]["doc_id"]].append(r["id"])
print("문서의 최소 id 기록", sum(min(grp[k["doc_id"]]) == k["qa_id"] for k in keys), "/", len(keys))
print("rows 칸 이름", sorted(rows[0].keys()), "| 판정 새는지: rows 에 polarity/cue 글자", any(("polarity" in r or "cue" in r) for r in rows))
