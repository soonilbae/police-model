import sys, os, glob, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
crim = {q for q, r in inp.items() if str(r["metadata"]["src"]["caseField"]) == "2"}
print("형사 입력", len(crim))
SPL = re.compile(r"[,，、;；\n]")
def nfc(s): return unicodedata.normalize("NFC", s)
def kn(s): return re.sub(r"\s+", "", nfc(s))
HEAD = "다음 형사 사건의 기초사실을 읽고 죄명을 모두 적으십시오.\n\n"
TAIL = "\n\n마지막 줄에 「답: <항목>, <항목>, …」 꼴로 적으십시오."
res = Counter(); bad = []
sft = {}; rl = {}
for r in recs("sft"):
    if r["id"].startswith("charge_names:"): sft[r["meta"]["qa_ref"]["qa_id"]] = r
for r in recs("rl"):
    if r["id"].startswith("charge_names:"): rl[r["meta"]["qa_ref"]["qa_id"]] = r
print("sft", len(sft), "rl", len(rl), "rl⊂sft", set(rl) <= set(sft), "모두 형사", set(sft) <= crim)
exposed_sft = 0; exposed_rl = 0
exp_unsplit = 0
paren_bad = []
for q, r in sft.items():
    s = inp[q]["metadata"]["src"]
    facts = "\n".join(x.strip() for x in s["facts"]["bsisFacts"] if x.strip())
    exp_user = HEAD + facts
    got = r["messages"][0]["content"]
    res["prompt_equal"] += got == exp_user
    items = [x.strip() for x in SPL.split(nfc(s["caseNm"])) if x.strip()]
    res["ans_equal"] += r["messages"][1]["content"] == ", ".join(items)
    ex = any(kn(i) and kn(i) in kn(facts) for i in items)
    exposed_sft += ex
    for i in items:
        if i.count("(") != i.count(")"): paren_bad.append((q, s["caseNm"]))
    if q in rl:
        res["rl_prompt_equal"] += rl[q]["messages"][0]["content"] == exp_user + TAIL
        assert not ex, q
# RL 에 정답 죄명 노출 0 검증은 rl 에서 직접
exposed_rl = 0
for q, r in rl.items():
    s = inp[q]["metadata"]["src"]
    facts = "\n".join(x.strip() for x in s["facts"]["bsisFacts"] if x.strip())
    items = [x.strip() for x in SPL.split(nfc(s["caseNm"])) if x.strip()]
    exposed_rl += any(kn(i) and kn(i) in kn(facts) for i in items)
print(dict(res), "SFT 노출", exposed_sft, "/", len(sft), "RL 노출", exposed_rl, "/", len(rl))
print("sft 중 rl 에 없는 수", len(set(sft) - set(rl)), "= 노출", exposed_sft)
print("괄호 불균형 답", len(paren_bad), paren_bad[:3])
# 형사 후보 2,626 중 빠진 것의 이유 확인: 입력에 없는 형사 레코드?
fl = Counter()
for q in crim:
    s = inp[q]["metadata"]["src"]
    fl["facts_empty"] += not any(x.strip() for x in s["facts"]["bsisFacts"])
    fl["caseNm_empty"] += not SPL.split(nfc(s["caseNm"]))[0].strip()
print("형사 입력 중 기초사실 빈 것", fl)
# 사실 글 길이 분포 / 답 항목 수 / 개략
L = sorted(len(r["messages"][0]["content"]) - len(HEAD) for r in sft.values())
print("facts chars min/p10/p50/p90/max", L[0], L[len(L)//10], L[len(L)//2], L[9*len(L)//10], L[-1])
cnt = Counter(len([x for x in SPL.split(inp[q]["metadata"]["src"]["caseNm"]) if x.strip()]) for q in sft)
print("답 항목 수 분포", sorted(cnt.items())[:8])
top = Counter()
for q in sft:
    for x in SPL.split(inp[q]["metadata"]["src"]["caseNm"]):
        if x.strip(): top[x.strip()] += 1
print("상위 죄명", top.most_common(10))
# 죄명 수 대 보기: 법령 조문이 사실에 있나 샘플 2건
import hashlib
for q in sorted(sft, key=lambda q: hashlib.sha256(("t5:" + q).encode()).hexdigest())[:3]:
    s = inp[q]["metadata"]["src"]
    print("--", q[-24:], "caseNm:", s["caseNm"], "| facts:", sft[q]["messages"][0]["content"][len(HEAD):][:300].replace("\n", "|"), "| ans:", sft[q]["messages"][1]["content"])
