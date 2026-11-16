"""19. 보기→스팬 변환(mrc_choice RL): 정답 글이 짧아 지문의 아무 곳에나 있는 경우(조용한 오변환), 질문에 정답이 든 경우. 인자: 원천"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src = sys.argv[1]
c = collections.Counter(); ex = []
for r in records(src, "rl"):
    if r["task_name"] != "mrc_choice": continue
    u = r["messages"][0]["content"]; e = r["meta"]["reward"]["expected"][0]
    passage = u.split("\n\n", 1)[1].rsplit("\n\n질문:", 1)[0]
    c["n"] += 1
    L = len(e)
    c["len<=2"] += L <= 2; c["len<=4"] += L <= 4
    k = passage.count(e)
    if k >= 2: c["occurs>=2"] += 1
    if L <= 4 and k >= 2 and len(ex) < 6: ex.append((e, k, u.rsplit("질문:", 1)[1].split("\n")[0][:80]))
print(src, dict(c)); print(ex)
