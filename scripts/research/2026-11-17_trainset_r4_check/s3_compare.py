import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
# 내가 키를 보기 전에 읽고 적은 판정(Y=된다, N=안 된다)
MINE = ("NYYNYYNYNN" "NYYNNNNNNN" "YYNYNYYYYN" "NNNYNYNNYN" "NNNYYNNNNY"
        "NYYNNYNNNN" "NYYNYNYYYN" "YNNNNNYYNN" "NNNNYNYYNN" "NNNNYYNYYN")
rows = list(iter_zst(f"{ROOT}/{RUNS['sheet']}/rows/shard_000000.jsonl.zst"))
key = {k["row_id"]: k for k in iter_zst(f"{ROOT}/{RUNS['sheet']}/key/shard_000000.jsonl.zst")}
c = Counter(); diff = []
for i, r in enumerate(rows):
    k = key[r["row_id"]]
    mine = "된다" if MINE[i] == "Y" else "안 된다"
    c[(k["polarity"], mine)] += 1
    if k["polarity"] != mine:
        diff.append((i, k["polarity"], mine, k["cue"]))
print(dict(c)); print("다른 행", len(diff), diff)
print("key 극성 분포", Counter(k["polarity"] for k in key.values()), "source", Counter(k["source"] for k in key.values()), "rule", Counter(k["rule"] for k in key.values()))
print("cue 분포", Counter(k["cue"] for k in key.values()).most_common(12))
