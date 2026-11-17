import sys, os, glob, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src/pmodel_trainset/_vendor")
from common import *
from collections import Counter
from pmodel_verify import norms as VN
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
SPL = re.compile(r"[,，、;；\n]")
sft = {r["meta"]["qa_ref"]["qa_id"]: r for r in recs("sft") if r["id"].startswith("charge_names:")}
crim = [q for q, r in inp.items() if str(r["metadata"]["src"]["caseField"]) == "2"]
nA = 0; nB = 0; diff = []
for q in sft:
    s = inp[q]["metadata"]["src"]
    facts = "\n".join(x.strip() for x in s["facts"]["bsisFacts"] if x.strip())
    items = [x.strip() for x in SPL.split(VN.nfc(s["caseNm"])) if x.strip()]
    t = VN.key_norm(facts)
    a = any(k and k in t for k in (VN.key_norm(x) for x in items))
    b = any(k and k in re.sub(r"\s+", "", facts) for k in (re.sub(r"\s+", "", x) for x in items))
    nA += a; nB += b
    if a != b: diff.append((q, items, [VN.key_norm(x) for x in items]))
print("tool-식(key_norm) 노출", nA, " 내 식(공백만 제거) 노출", nB)
for d in diff[:6]: print(d)
# 입력 전체 형사 2626 에서 노출(보존·표시 포함)
tot = 0
for q in crim:
    s = inp[q]["metadata"]["src"]
    facts = "\n".join(x.strip() for x in s["facts"]["bsisFacts"] if x.strip())
    items = [x.strip() for x in SPL.split(VN.nfc(s["caseNm"])) if x.strip()]
    t = VN.key_norm(facts)
    tot += any(k and k in t for k in (VN.key_norm(x) for x in items))
print("형사 2626 전체 노출", tot, round(tot / 2626, 3))
