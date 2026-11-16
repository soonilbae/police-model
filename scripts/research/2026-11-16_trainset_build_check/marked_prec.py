import json, sys
from collections import Counter
from pathlib import Path

W = "/DATA/police-model/.claude/worktrees/agent-a706149f0f2c7f423/tools/trainset"
sys.path.insert(0, W + "/src")
sys.path.insert(0, W + "/tests")
exec(open("/tmp/de6/dump_head.py").read().replace('src = "law"', 'src = "precedent"'))
view_out = {str(d["id"]): (d.get("labels") or {}).get("exclude_reason") for d in ctx.docs if (d.get("labels") or {}).get("exclude_reason") is not None}
print("view_out reasons", Counter(view_out.values()), flush=True)
why = {}
for line in open("/tmp/de6/prec_cands.jsonl"):
    r = json.loads(line)
    did = "prec:" + r["id"].split(":prec:")[1].split(":")[0]
    why.setdefault(did, Counter())[r["why"] or r["creason"] or "KEEP"] += 1
c = Counter()
for did, rs in view_out.items():
    if rs == "empty_body":
        continue
    cc = why[did]
    c["docs"] += 1
    c["has_held"] += 1 if cc["held_out"] else 0
    c["has_keep"] += 1 if cc["KEEP"] else 0
    c["has_marked"] += 1 if cc["marked"] else 0
print(dict(c))
print(Counter(r for r in view_out.values()))
