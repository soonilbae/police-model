"""19b. 보기 없는 mrc_choice RL 질문 중 보기에 기대는 질문(「다음 중」「옳은」「아닌」 등)"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
pat = re.compile(r"(다음 중|보기|옳은|옳지|틀린|아닌 것|해당하지|해당하는 것|무엇이 아닌|가장 적절)")
for src in ["aihub-mrc016", "aihub-mrc151"]:
    c = collections.Counter(); ex = []
    for r in records(src, "rl"):
        if r["task_name"] != "mrc_choice": continue
        q = r["meta"]["qa"]["question"]
        c["n"] += 1
        if pat.search(q):
            c["option_dependent"] += 1
            if len(ex) < 4: ex.append(q[:90])
    print(src, dict(c), ex)
