import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
idx = [int(x) for x in sys.argv[1:]]
rows = list(iter_zst(f"{ROOT}/{RUNS['sheet']}/rows/shard_000000.jsonl.zst"))
if len(idx) == 2 and idx[1] - idx[0] > 5:
    idx = list(range(idx[0], idx[1]))
for i in idx:
    r = rows[i]
    q = r["question"].replace("\n", " ")
    q = q if len(q) <= 200 else "…" + q[-190:]
    a = r["answer_first"].replace("\n", " ")
    a = a if len(a) <= 230 else a[:60] + " … " + a[-160:]
    print(f"{i:02d}|Q: {q}\n   A: {a}")
