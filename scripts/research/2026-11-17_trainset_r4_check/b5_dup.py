import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
marks = {}
for p in sorted(glob.glob(f"{REAL}/prep/clean-marks/9cb2b5758314/marks/*.zst")):
    for r in iter_zst(p):
        if r.get("source") == "aihub_019": marks[r["id"]] = r
print("019 mark docs", len(marks))
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
kept = {r["meta"]["qa_ref"]["qa_id"] for r in recs("sft") if r["id"].startswith("disposition_labels:")}
keptT8 = {r["meta"]["qa_ref"]["qa_id"] for r in recs("sft") if r["id"].startswith("reference_articles:")}
keptT5 = {r["meta"]["qa_ref"]["qa_id"] for r in recs("sft") if r["id"].startswith("charge_names:")}
# 019 문서(정제 산출) 의 triage dup_group 같은 019 내부 쌍?
c = Counter(); jac = []
marked_q = []
for q, r in inp.items():
    d = r["group_id"]
    m = marks.get(d)
    if m and m.get("dup") and m["dup"]["kind"] in ("near", "exact") and not m["dup"].get("of_reserved") and not m.get("eval"):
        marked_q.append(q)
        rep = m["dup"]["rep_id"]
        c["rep_" + rep.split(":")[0]] += 1
        jac.append(m["dup"]["jaccard"])
        c["rep_is_self"] += rep == d
print("duplicate-marked 019 records", len(marked_q), dict(c))
jac.sort(); print("jaccard min/p10/p50", jac[0], jac[len(jac) // 10], jac[len(jac) // 2])
# T4 에서 빠진 것 vs 표시: 표시 레코드 중 T8 에서도 빠졌나
mq = set(marked_q)
print("표시 기록 중 T4 산출에 든 것", len(mq & kept), " T8 에 든 것", len(mq & keptT8), "T5 에 든 것", len(mq & keptT5))
# 대표 문서(rep)가 019 내부냐, 판례 코퍼스냐 → 판례 대표는 라벨 없음
# 같은 사건번호 확인: rep 가 prec 이면 사건번호가 019 caseNo 와 같은지 (정제 산출 prec 문서 제목/사건번호). 앞 5개만 출력.
shown = 0
for q in marked_q:
    if shown >= 3: break
    m = marks[inp[q]["group_id"]]
    s = inp[q]["metadata"]["src"]
    print("  ", s["caseNo"], s["courtNm"], "rep", m["dup"]["rep_id"], "jac", m["dup"]["jaccard"], "field", s["caseField"])
    shown += 1
json.dump(marked_q, open("/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/work/research/2026-11-17_trainset_r4_check/marked_q.json", "w"))
