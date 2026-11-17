import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
for run in ["sft", "rl"]:
    n = 0; c = Counter()
    for r in recs(run):
        n += 1
        t = r["meta"].get("task")
        c[json.dumps(t, ensure_ascii=False)[:60] if not isinstance(t, str) else t] += 1
        if n <= 1: print(run, json.dumps(r, ensure_ascii=False)[:2500])
    print(run, n, c)
