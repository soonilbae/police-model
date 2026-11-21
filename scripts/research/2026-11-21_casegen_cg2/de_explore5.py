import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *

rec = LD(P_REC, "records"); rl = LD(P_RL, "records")
c = Counter((r["meta"]["case"]["form"], r["meta"]["case"]["answer_kind"], r["meta"]["case"]["answer_fixed_by"], r["meta"]["case"]["gold"] is None) for r in rec)
for k, v in sorted(c.items()):
    print(k, v)
for r in rec:
    m = r["meta"]["case"]
    if m["answer_fixed_by"] == "skeleton" and m["answer_kind"] != "choice":
        print(r["id"], m["answer_kind"], json.dumps(m["gold"], ensure_ascii=False), "| answer:", m["answer"], "| last:", r["messages"][1]["content"].splitlines()[-1], "| opts", len(m["options"]))
print("----- RL")
for t in rl:
    print(t["id"], json.dumps(t["meta"]["reward"], ensure_ascii=False), t["meta"]["task"], t["meta"].get("qa_ref"))
    print("  user tail:", t["messages"][0]["content"].splitlines()[-1])
# choice with skeleton-fixed?
print(Counter((r["meta"]["case"]["answer_kind"], r["meta"]["case"]["answer_fixed_by"]) for r in rec))
