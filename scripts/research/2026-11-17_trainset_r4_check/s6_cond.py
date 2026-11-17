import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src")
from common import *
from collections import Counter
from pmodel_trainset import interp as IP
docs = {}
for name, d in [("admin", "prep/aihub-admin-clean/b76a9c9b0334"), ("crim", "prep/aihub-criminal-clean/51649befdd65")]:
    for p in sorted(glob.glob(f"{REAL}/{d}/documents/*.zst")):
        for r in iter_zst(p):
            t = r["text"]
            if "## 질의요지" in t and "## 회답" in t: docs[r["id"]] = t
COND = re.compile(r"않는\s*한|않고는|않으면|다면|라면|이면|하는\s*경우에는|있는\s*한|아니하는\s*한|제외하고는|이외에는|이상\s*[,，]")
n = 0; c = Counter(); ex = []
for did, t in docs.items():
    pol, cue, q, a, fs = IP.judge_doc(t)
    if pol is None: continue
    n += 1
    m = COND.search(fs)
    if m:
        c[(pol, m.group(0))] += 1
        if len(ex) < 8: ex.append((did, pol, fs[-110:]))
print("판정", n, "조건 표지가 든 것", sum(c.values()), c.most_common(8))
for e in ex: print(" ", e)
