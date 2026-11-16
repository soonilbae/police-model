"""15. 「답 없음」 쌍의 라벨 신빙: 질문 + 그럴듯한 스팬이 든 문장. 인자: 원천 n"""
import sys, os, re, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src = sys.argv[1]; n = int(sys.argv[2])
rows = []
for r in records(src, "pref"):
    if r["meta"]["pair"]["kind"] != "abstain_preferred": continue
    rows.append((hashlib.sha256(r["id"].encode()).hexdigest(), r))
rows.sort(key=lambda t: t[0])
for _, r in rows[:n]:
    ps = r["prompt"][0]["content"]; rj = r["rejected"][0]["content"]
    q = ps.rsplit("질문: ", 1)[1]
    body = ps.split("\n\n", 1)[1].rsplit("\n\n질문:", 1)[0]
    i = body.find(rj)
    sent = body[max(0, i - 120): i + len(rj) + 120].replace("\n", " ")
    print(f"[{r['id']}]\n  Q: {q}\n  rejected(그럴듯한 스팬): {rj}\n  주변: …{sent}…\n")
