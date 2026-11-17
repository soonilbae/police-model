import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
def f1(a, b):
    if not a and not b: return 1.0
    if not a or not b: return 0.0
    return 2 * len(a & b) / (len(a) + len(b))
sets = {"disposition_labels": [], "charge_names": []}
for r in recs("rl"):
    t = r["id"].split(":")[0]
    if t in sets:
        ans = r["messages"][-1]["content"] if len(r["messages"]) > 1 else r["meta"]["qa"]["answer"]
        sets[t].append(frozenset(x.strip().replace(" ", "") for x in r["meta"]["qa"]["answer"].split(",") if x.strip()))
for t, ss in sets.items():
    cnt = Counter(ss)
    top = cnt.most_common(1)[0][0]
    base = sum(f1(top, s) for s in ss) / len(ss)
    # 가장 좋은 상수 집합: 빈도 상위 12 항목의 모든 부분집합(≤4개)
    items = [k for k, _ in Counter(x for s in ss for x in s).most_common(10)]
    best = (0, None)
    for k in range(1, 5):
        for comb in itertools.combinations(items, k):
            cs = frozenset(comb)
            sc = sum(f1(cs, s) for s in ss) / len(ss)
            if sc > best[0]: best = (sc, comb)
    print(t, "n", len(ss), "가장 흔한 집합", sorted(top), round(base, 4), "| 최선 상수 집합", best[1], round(best[0], 4))
