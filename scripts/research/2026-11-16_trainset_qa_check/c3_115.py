"""3a. 115 지시학습: 근거 구간이 발췌인가, 프롬프트 문서에 참조조문·판결요지가 있나. 강화학습 프롬프트 누출."""
import sys, os, re, collections, json, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *

def ws(s): return "".join(s.split())

st = collections.Counter()
bad = []
for r in records("aihub-115", "sft"):
    u = r["messages"][0]["content"]; a = r["messages"][1]["content"]
    m = r["meta"]; sp = m["task"].get("evidence_span")
    t = r["task_name"]
    st["n"] += 1
    if sp is None:
        st["span_none"] += 1
    else:
        s, e = sp
        ev = a[s:e]
        # 앞뒤 접두 확인
        if a[s - len("\n근거: "):s] != "\n근거: ":
            st["span_prefix_bad"] += 1
        if e < len(a) and not a[e:].startswith("\n참조조문: "):
            st["span_suffix_bad"] += 1
        if e > len(a): st["span_out_of_range"] += 1
        if ev in u: st["ev_exact_in_doc"] += 1
        elif ws(ev) in ws(u): st["ev_ws_in_doc"] += 1
        else:
            st["ev_not_in_doc"] += 1
            if len(bad) < 3: bad.append((r["id"], ev[:200]))
        # 문서에서 판결요지 구간 / 참조조문 구간
        sm = re.search(r"## 판결요지\n\n(.*?)\n\n## ", u, re.S)
        if sm and ws(ev) in ws(sm.group(1)): st["ev_in_summary_sec"] += 1
        # 근거 길이 비
    refpart = a.split("\n참조조문: ")[-1] if "\n참조조문: " in a else None
    if refpart is None: st["no_ref_in_ans"] += 1
    rs = re.search(r"## 참조조문\n\n(.*?)\n\n## ", u, re.S)
    if rs:
        st["prompt_has_refsec"] += 1
        if refpart and ws(rs.group(1)) == ws(refpart): st["refsec_equals_ans_ref"] += 1
    if re.search(r"## 판결요지", u): st["prompt_has_summary_sec"] += 1
    if re.search(r"## 판시사항", u): st["prompt_has_holding"] += 1
    st["t:" + t] += 1
print("SFT", json.dumps(st, ensure_ascii=False, sort_keys=True))
print("ev 비발췌 예", bad)

# RL
c = collections.Counter()
for r in records("aihub-115", "rl"):
    u = r["messages"][0]["content"]
    exp = r["meta"]["reward"]["expected"]
    c["n"] += 1
    nums = set()
    leak = False
    for art in exp["articles"]:
        mm = re.search(r"(제\d+조(?:의\d+)?)$", art)
        if mm and mm.group(1) in ws(u): leak = True
    if leak: c["article_no_in_prompt"] += 1
    law_names = {re.sub(r"\s*제\d+조.*$", "", a) for a in exp["articles"]}
    if any(l and l in ws(u) for l in law_names): c["lawname_in_prompt"] += 1
    if "참조조문" in u.replace("참조조문을 쓰십시오", "").replace("참조조문: <법령 이름 제N조>", ""): c["sec_words"] += 1
    if "## " in u: c["has_heading"] += 1
    c["pol:" + exp["polarity"]] += 1
    c["chance:" + str(r["meta"]["task"]["chance"])] += 1
print("RL", json.dumps(c, ensure_ascii=False, sort_keys=True))
