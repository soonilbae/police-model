import re
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *
rec = LD(P_REC, "records")
n = 0
for r in rec:
    c = r["meta"]["case"]
    for o in c["options"]:
        if re.search("[①②③④]|보기\s*\d|\d\s*번", o):
            n += 1; print("보기 글 속 번호 참조", r["id"], o)
    if re.search("[①②③④]", c.get("answer", "")) : print("answer", r["id"])
    # question stem (user 턴 질문 부분)에서 원문자 보기 줄 말고 원문자
    stem = r["messages"][0]["content"].split("</기록>")[1].split("\n")
    stem = [l for l in stem if not re.match("^[①②③④] ", l)]
    for l in stem:
        if re.search("[①②③④]", l):
            print("stem 원문자", r["id"], l[:100])
    # 풀이의 원문자 (2건)
    rat = r["messages"][1]["content"].rsplit("\n", 1)[0]
    if c["answer_kind"] == "choice" and re.search("[①②③④]", rat):
        print("풀이 원문자", r["id"], "답", c["answer"], [m.group(0) + "..." + rat[max(0, m.start() - 15):m.end() + 15].replace("\n", "|") for m in re.finditer("[①②③④]", rat)][:4])
print("보기 글 속 번호 참조 건수", n)
