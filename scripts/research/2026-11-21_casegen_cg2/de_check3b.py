import re
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *
rl = LD(P_RL, "records")
for t in rl:
    u = t["messages"][0]["content"]
    amts = re.findall(r"([\d,]+)원", u.split("</기록>")[0])
    uniq = set(a.replace(",", "") for a in amts)
    dates = set(re.findall(r"\d{4}\. \d{1,2}\. \d{1,2}\.", u.split("</기록>")[0]))
    print(t["id"].split(":", 1)[1], "기록 속 서로 다른 금액", len(uniq), "서로 다른 날짜", len(dates), "정답", t["meta"]["reward"]["expected"], "| 질문 줄:", u.split("</기록>")[1].strip().split("\n")[0][:60])
