import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
sft = {r["meta"]["qa_ref"]["qa_id"]: r for r in recs("sft") if r["id"].startswith("charge_names:")}
c = Counter(); ex = []
for q, r in sft.items():
    nm = inp[q]["metadata"]["src"]["caseNm"]
    for ch in "·ㆍ/ᆞ&+":
        if ch in nm: c[ch] += 1
    if "·" in nm or "ㆍ" in nm: ex.append(nm)
    if re.search(r"\s(및|와|과)\s", nm): c["및류"] += 1
    if "\n" in nm: c["newline"] += 1
print(dict(c), len(ex)); print(ex[:5])
# 쉼표 안 괄호 쪼개짐: 답 항목 중 '(' 로 시작하지 않고 ')' 로 끝나 괄호가 닫히지 않은 조각
bad = 0; ex2 = []
for q, r in sft.items():
    items = [x.strip() for x in r["messages"][1]["content"].split(", ")]
    for it in items:
        if it.count("(") != it.count(")"):
            bad += 1; ex2.append(it); break
print("괄호 쪼개짐 레코드", bad, "/", len(sft), ex2[:6])
