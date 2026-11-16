"""18. 115 강화학습 chance 독립 재계산: 늘 가장 흔한 (극성, 조 집합)을 답하는 전략의 기대 점수(극성 맞을 때만 조 집합 F1)"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
by = collections.defaultdict(list)
for r in records("aihub-115", "rl"):
    e = r["meta"]["reward"]["expected"]
    by[r["task_name"]].append((e["polarity"], frozenset(e["articles"])))
def f1(a, b):
    k = len(a & b)
    if not a or not b or k == 0: return 0.0
    p, rc = k / len(b), k / len(a); return 2 * p * rc / (p + rc)
for t, pairs in by.items():
    cnt = collections.Counter(pairs)
    best = 0.0
    top = cnt.most_common(1)[0][0]
    # 최적 전략도 보고: 가장 흔한 쌍 / 흔한 극성 + 흔한 집합
    s = sum(f1(set(top[1]), set(s)) if pol == top[0] else 0.0 for pol, s in pairs) / len(pairs)
    print(t, "n", len(pairs), "가장 흔한 쌍", (top[0], sorted(top[1])[:2]), cnt[top], "chance(재계산)", round(s, 5))
