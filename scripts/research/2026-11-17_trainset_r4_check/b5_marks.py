import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
n = 0; c = Counter(); first = None
for p in sorted(glob.glob(f"{REAL}/prep/clean-marks/9cb2b5758314/marks/*.zst")):
    for r in iter_zst(p):
        if r.get("source") == "aihub_019":
            n += 1
            if first is None: first = r
            c[json.dumps(r.get("dup") and {k: r["dup"].get(k) for k in ("kind", "of_reserved")}, sort_keys=True)] += 1
            c["flags=" + ",".join(r.get("flags") or [])] += 1
            c["eval=" + json.dumps(r.get("eval"), sort_keys=True)[:60]] += 1
print(n); print(json.dumps(first, ensure_ascii=False)[:800]); print(c.most_common(12))
