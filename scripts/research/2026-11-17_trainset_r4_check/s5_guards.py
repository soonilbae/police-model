import sys, os, glob, re, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src")
from common import *
from collections import Counter
from pmodel_trainset import interp as IP
docs = {}
for name, d in [("admin", "prep/aihub-admin-clean/b76a9c9b0334"), ("crim", "prep/aihub-criminal-clean/51649befdd65")]:
    for p in sorted(glob.glob(f"{REAL}/{d}/documents/*.zst")):
        for r in iter_zst(p):
            t = r["text"]
            if "## 질의요지" in t and "## 회답" in t: docs[r["id"]] = t
c = Counter(); resc = []
for did, t in docs.items():
    pol, cue, q, a, fs = IP.judge_doc(t)
    if pol is not None or not q or not a: continue
    if IP.single_yes_no(q): continue
    why = []
    n_q = q.count("?") + q.count("？")
    if n_q > 1: why.append("물음 2개 이상")
    if n_q == 0 and not q.rstrip(". ").endswith("여부"): why.append("물음표·여부 없음")
    if IP._SUBQ.search(q): why.append("하위 물음 나.")
    m = IP._WH.search(q)
    if m: why.append("의문사:" + m.group(0))
    m2 = IP._ALT.search(q)
    if m2: why.append("선택·필요조건:" + m2.group(0).strip())
    for w in why: c[w] += 1
    c["단독:" + (why[0] if len(why) == 1 else "복수")] += 1
    # 구해 보기: 질의 가드를 무시하고 시작어만 본 극성(맞물림 포함)
    if why == ["의문사:어느"] or (len(why) == 1 and why[0].startswith("의문사")) or why == ["물음표·여부 없음"]:
        fs2 = IP.first_sentence(a)
        end = IP._WRAP.sub("다", fs2.rstrip(" .").rstrip())
        for name, p_, rx in IP._CUES:
            if rx.search(end) and p_ in ("된다", "안 된다") and not IP._ANSWER_HEAD.search(a) and not IP._CONDITIONAL.search(fs2):
                if IP.same_question(q, name, end):
                    resc.append((did, why[0], p_, q[-80:], fs2[-70:]))
                break
print(c.most_common(30))
print("질의 가드만 풀면 극성이 나오는 후보(의문사 단독·물음표 없음)", len(resc), Counter(r[1] for r in resc).most_common(6))
resc.sort(key=lambda x: hashlib.sha256(("r:" + x[0]).encode()).hexdigest())
for r in resc[:10]: print("  ", r)
