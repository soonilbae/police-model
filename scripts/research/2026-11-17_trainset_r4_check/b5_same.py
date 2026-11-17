import sys, os, glob, re, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
marks = {}
for p in sorted(glob.glob(f"{REAL}/prep/clean-marks/9cb2b5758314/marks/*.zst")):
    for r in iter_zst(p):
        if r.get("source") == "aihub_019": marks[r["id"]] = r
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
kept = {r["meta"]["qa_ref"]["qa_id"]: r for r in recs("sft")}
keptq = {r["meta"]["qa_ref"]["qa_id"] for r in recs("sft")}
# 표시 기록: 문서가 중복 표시(대표가 자기 자신이 아님·eval 없음)
mq = []
for q, r in inp.items():
    m = marks.get(r["group_id"])
    if m and m.get("dup") and not m["dup"].get("of_reserved") and not m.get("eval") and m["dup"]["rep_id"] != r["group_id"]:
        mq.append(q)
print("중복 표시 019 기록(대표≠자기)", len(mq), " 그 중 산출(T4·T5·T8 어디든)에 든 것", len(set(mq) & keptq))
reps = {inp[q]["group_id"]: marks[inp[q]["group_id"]]["dup"]["rep_id"] for q in mq}
c = Counter(x.split(":")[0] for x in reps.values()); print("대표 출처", dict(c))
need = {v for v in reps.values() if v.startswith("prec:")}
prec = {}
for p in sorted(glob.glob(f"{REAL}/prep/precedent-clean/202ba460530d/documents/*.zst")):
    for r in iter_zst(p):
        if r["id"] in need:
            prec[r["id"]] = r["metadata"]["src"]
print("대표 판례 문서 적재", len(prec), "/", len(need))
def norm(s): return re.sub(r"\s+", "", str(s or ""))
cmp = Counter(); samples = []
for q in mq:
    d = inp[q]["group_id"]; rep = reps[d]
    if not rep.startswith("prec:") or rep not in prec: cmp["rep_not_prec"] += 1; continue
    ps = prec[rep]; s = inp[q]["metadata"]["src"]
    cno = norm(s["caseNo"]); pno = norm(ps.get("사건번호"))
    # 019 사건번호는 '(전주)2010누1281' 꼴, 판례는 '2010누1281'
    core = re.sub(r"^\([^)]*\)", "", cno)
    same_no = core == pno or pno in cno or core in pno
    cmp["same_caseno"] += same_no
    cmp["diff_caseno"] += not same_no
    refs019 = {norm(x) for x in s["relateLaword"]}; refsP = {norm(x) for x in re.split(r"[,\n]", str(ps.get("참조조문") or ""))}
    cmp["ref_overlap_any"] += bool(refs019 & refsP)
    if not same_no and len(samples) < 6:
        samples.append((s["caseNo"], s["courtNm"], rep, ps.get("법원명"), ps.get("사건번호"), ps.get("사건명"), s["caseNm"]))
print(dict(cmp))
for x in samples: print("  다른 사건번호:", x)
# 019 안에서 서로 같은 사건 쌍(대표가 019)인 경우: 라벨 동일?
selfrep = 0; same_lab = 0; diff = []
for q in mq:
    rep = reps[inp[q]["group_id"]]
    if rep.startswith("aihub_019:"):
        selfrep += 1
        rq = "qa:aihub_019:" + rep.split(":", 2)[2]
        if rq in inp:
            a = inp[q]["metadata"]["src"]; b = inp[rq]["metadata"]["src"]
            same = (a["facts"]["bsisFacts"] == b["facts"]["bsisFacts"], a["relateLaword"] == b["relateLaword"], a["caseNm"] == b["caseNm"], a["disposalcontent"] == b["disposalcontent"])
            cmp["019rep:" + str(same)] += 1
print("대표가 다른 019 문서", selfrep, {k: v for k, v in cmp.items() if k.startswith("019rep")})
# 표시 기록 라벨 분포(과제별 손실 후보): T8 정답 있는 것·형사
cc = Counter()
for q in mq:
    s = inp[q]["metadata"]["src"]
    cc["criminal"] += str(s["caseField"]) == "2"
    cc["has_relate"] += bool(s["relateLaword"])
    cc["has_facts"] += bool([x for x in s["facts"]["bsisFacts"] if x.strip()])
print(dict(cc))
