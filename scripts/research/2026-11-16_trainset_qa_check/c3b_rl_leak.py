"""3b. RL 프롬프트에 정답 조번호가 드는 기록 표본 — 115 (도구 rl_answer_in_prompt 와 독립). 인자: 원천 [표본 수]"""
import sys, os, re, collections, json, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src = sys.argv[1]
ws = lambda s: "".join(s.split())
c = collections.Counter(); ex = []
for r in records(src, "rl"):
    if r["task_name"] not in ("aihub_115_issue", "aihub_115_criminal_issue", "criminal_statute_qa", "admin_statute_qa"):
        continue
    u = r["messages"][0]["content"]
    q = u.split("질문:", 1)[1].rsplit("\n\n마지막 줄", 1)[0] if "질문:" in u else u
    exp = r["meta"]["reward"]["expected"]
    arts = exp["articles"] if isinstance(exp, dict) else [exp]
    c["n"] += 1
    hit_k = hit_law_k = False
    for a in arts:
        mm = re.match(r"(.*?)\s*(제\d+조(?:의\d+)?)$", a)
        if not mm: c["unparsed_expected"] += 1; continue
        law, k = mm.groups()
        # 제N조 뒤에 의M 이 붙지 않는 형태로
        pat = re.escape(k) + (r"" if "의" in k else r"(?!의\d)")
        if re.search(pat, ws(q)):
            hit_k = True
            if law and ws(law) in ws(q): hit_law_k = True
    if hit_k: c["answer_no_in_q"] += 1
    if hit_law_k: c["law_and_no_in_q"] += 1
    if hit_k and not hit_law_k and len(ex) < 6 and hashlib.sha256(r["id"].encode()).hexdigest()[0] in "0123":
        ex.append((r["id"], q[:200], arts[:4]))
print(src, json.dumps(c, ensure_ascii=False))
for e in ex: print(e)
