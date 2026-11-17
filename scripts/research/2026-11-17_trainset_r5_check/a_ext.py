import sys, datetime as dt, math
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
hs = holiday_set()
days = [dt.date(2021, 4, 1) + dt.timedelta(i) for i in range((dt.date(2023, 10, 31) - dt.date(2021, 4, 1)).days + 1)]
days = [d for d in days if not closed(d, hs)]
print("창 평일 후보", len(days))
sft = zjson(OUT + "/law-trainset-sft/554f061ae019/records/shard_000000.jsonl.zst")
from collections import defaultdict, Counter
obs = defaultdict(lambda: [0, 0])
for r in sft:
    rid, _t, sds = r["id"].rsplit(":", 3)[1:]
    e = ind_calc(rid, dt.date.fromisoformat(sds), hs)[1] > 0
    obs[rid][0] += 1; obs[rid][1] += e
for rid in RULE_IND:
    p = sum(ind_calc(rid, d, hs)[1] > 0 for d in days) / len(days)
    n, k = obs[rid]
    z = (k - n * p) / math.sqrt(n * p * (1 - p))
    print(f"{rid:28s} 모집단 연장률 {p:.3f}  표본 {k}/{n}  z={z:+.2f}")
# 연장 일수 분포
dist = Counter(); skipset = Counter()
for r in sft:
    rid, _t, sds = r["id"].rsplit(":", 3)[1:]
    e = ind_calc(rid, dt.date.fromisoformat(sds), hs)[1]
    dist[e] += 1
print("연장 일수 분포", dict(sorted(dist.items())))
