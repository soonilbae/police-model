"""17. 민사 지문의 <삭제> 자리표: 문서당 개수·답에 있는지·같은 원천 기록 중 몇 %"""
import sys, os, re, collections, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
c = collections.Counter(); per = []
ex = []
for r in records("aihub-civil", "sft"):
    u = r["messages"][0]["content"]; a = r["messages"][1]["content"]
    k = u.count("<삭제>")
    if k: c["with"] += 1; per.append(k)
    if "<삭제>" in a: c["in_answer"] += 1
    q = u.rsplit("질문:", 1)[1]
    if "<삭제>" in q: c["in_question"] += 1
    if k and len(ex) < 4 and len(per) % 5000 == 1: ex.append([m.group() for m in re.finditer(r".{15}<삭제>.{15}", u.replace("\n", " "))][:3])
    c["n"] += 1
per.sort()
print(dict(c), "문서당 개수 p50/p90/max", per[len(per)//2], per[int(len(per)*.9)], per[-1])
for e in ex: print(e)
