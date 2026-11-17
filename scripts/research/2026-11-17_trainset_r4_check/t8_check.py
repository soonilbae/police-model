import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
HEAD = "다음 사건의 기초사실을 읽고 적용될 법령 조문을 모두 적으십시오.\n\n"
c = Counter(); L = []; nart = []
sft = {}
for r in recs("sft"):
    if not r["id"].startswith("reference_articles:"): continue
    q = r["meta"]["qa_ref"]["qa_id"]; sft[q] = r
    s = inp[q]["metadata"]["src"]
    facts = "\n".join(x.strip() for x in s["facts"]["bsisFacts"] if x.strip())
    pr = r["messages"][0]["content"]
    c["prompt_equal"] += pr == HEAD + facts
    refs = [str(x).strip() for x in s["relateLaword"] if str(x).strip()]
    c["ans_equal"] += r["messages"][1]["content"] == ", ".join(refs)
    L.append(len(facts)); nart.append(len(refs))
    if len(facts) < 100: c["facts<100"] += 1
    if len(facts) < 200: c["facts<200"] += 1
    if re.search(r"(제1심|원심|제1심 판결)[^.]{0,30}(인용|같다|같으므로)", facts) and len(facts) < 400: c["인용만(<400자)"] += 1
    # 정답의 '제N조' 가 사실 글에 있나(공백 제거, 조 번호까지)
    fs = re.sub(r"\s+", "", facts)
    hit = [x for x in refs if re.sub(r"\s+", "", x) in fs]
    c["any_ref_verbatim_in_facts"] += bool(hit)
    nums = [re.search(r"제\d+조(의\d+)?", x) for x in refs]
    nums = [m.group(0) for m in nums if m]
    c["any_조번호_in_facts"] += any(n in fs for n in nums)
L.sort()
print(len(sft), dict(c))
print("facts chars p10/p50/p90", L[len(L) // 10], L[len(L) // 2], L[9 * len(L) // 10])
import statistics
print("정답 조문 수 평균", round(statistics.mean(nart), 2), "중앙", statistics.median(nart))
# 표본 3: 짧은 facts + 많은 조문
n = 0
for q, r in sft.items():
    s = inp[q]["metadata"]["src"]
    f = r["messages"][0]["content"][len(HEAD):]
    if len(f) < 120 and len(r["messages"][1]["content"].split(", ")) >= 4 and n < 4:
        n += 1
        print("  짧은 사실+다조문:", q[-22:], "|", f[:120].replace("\n", "|"), "=>", r["messages"][1]["content"][:150])
