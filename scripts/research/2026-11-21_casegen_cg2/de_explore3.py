import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *

calls = LD(P_UNI, "calls"); units = LD(P_UNI, "units")
print(Counter(c["cell"] for c in calls))
print(Counter(c.get("turn") for c in calls))
byk = {c["call_key"]: c for c in calls}
u = units[1]
print(u["id"], [(a["step"], a["attempt"], a["unit_key"][:20], a["call_keys"]) for a in u["attempts"]])
for a in u["attempts"][:3]:
    for ck in a["call_keys"]:
        c = byk[ck]
        print("CALL", a["step"], c["cell"], c["unit_id"], c["request"].get("response_format") is not None)
        print(c["response"]["raw"]["choices"][0]["message"]["content"][:2500])
        print("REQ last user", c["request"]["messages"][-1]["content"][:600])
