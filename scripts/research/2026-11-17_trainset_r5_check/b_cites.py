import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
b = OUT + "/trainset-rule-table-sheet/2555b75582e3/"
rows = zjson(b + "rows/shard_000000.jsonl.zst")
laws = law_docs()
cache = {}
shown = set()
for r in rows:
    if r["kind"] != "rule":
        continue
    print("\n==", r["claim"].split("\n")[0])
    for ln in r["claim"].split("\n")[1:6]:
        print("  ", ln)
    for ev in r["evidence"]:
        k = (ev["law"], ev["article"])
        if k in shown:
            continue
        shown.add(k)
        t = ev["text"]
        print(f"  [{ev['law']} {ev['article']}] " + t.replace("\n", " ")[:420])
