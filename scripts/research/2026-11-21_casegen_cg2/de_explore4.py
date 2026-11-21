import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *

PREC = Path("/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents")
units = LD(P_UNI, "units")
want = {u["id"] for u in units}
n = 0
for d in iter_shards(PREC):
    if d["id"] in want:
        print(d["id"], list(d), {k: (sk(v) if not isinstance(v, (dict, list)) else sk(v)) for k, v in d.items() if k != "text"})
        t = d["text"]
        print(len(t)); print(t[:600].replace("\n", "|")); print("...", t[-500:].replace("\n", "|"))
        n += 1
        if n >= 2:
            break
