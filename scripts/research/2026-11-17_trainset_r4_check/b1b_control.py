import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
res = set()
for p in sorted(glob.glob(f"{REAL}/pbench/id-registry-study-v0/8b1408a33847/units/*.zst")):
    for r in iter_zst(p):
        if r.get("source") == "aihub_019" and r["kind"] == "record":
            res.add(r["unit_id"][len("record:"):])
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
print("input", len(inp), "reserved", len(res), "reserved in input", len(res & set(inp)))
crim = {k for k in res if k in inp and inp[k]["metadata"]["src"]["caseField"] == "2"}
print("reserved criminal", len(crim))
docs = Counter(r["group_id"] for r in inp.values())
print("input records per group_id: multi", sum(1 for v in docs.values() if v > 1), "of", len(docs))
resdocs = {inp[k]["group_id"] for k in res if k in inp}
# 산출 점검: 학습 산출 qa_id ∩ res, 학습 산출 문서가 보존 기록 문서와 같은 group
for run in ["sft", "rl"]:
    hit = Counter(); gh = Counter()
    for r in recs(run):
        t = r["id"].split(":")[0]
        q = r["meta"]["qa_ref"]["qa_id"]
        if q in res: hit[t] += 1
        if r["meta"]["group_id"] in resdocs: gh[t] += 1
        # id 형식 일치
        assert r["id"] == f"{t}:{q}", r["id"]
    print(run, "qa_id in reserved:", dict(hit), "group in reserved docs:", dict(gh))
# 음성 대조: 보존 기록이 산출에 들었다면 잡히는가 — 산출 qa_id 집합에 res 의 하나를 더해 본다
sft_q = {r["meta"]["qa_ref"]["qa_id"] for r in recs("sft")}
print("산출 qa_id 수(고유)", len(sft_q), "입력-보존 후보 중 산출에 있는 것", len(sft_q & set(inp)))
print("음성 대조: 가짜 추가", len((sft_q | {next(iter(res))}) & res))
