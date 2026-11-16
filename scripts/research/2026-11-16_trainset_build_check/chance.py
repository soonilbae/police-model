import json, sys
from collections import Counter
sys.path.insert(0, '/DATA/police-model/.claude/worktrees/agent-a706149f0f2c7f423/tools/trainset/src')
from pmodel_trainset._vendor.pmodel_verify import norms as VN

rows = [json.loads(l) for l in open('/tmp/de6/prec_cands.jsonl')]
rl = [r for r in rows if r['t'] == 'reference_articles' and r['why'] is None and r['creason'] is None and r['rl_why'] is None]
exp = [set(VN.item_keys(r['rl_e'], 'article')) for r in rl]
print('rows', len(rl))


def f1(a, b):
    if not a or not b:
        return 0.0
    i = len(a & b)
    if i == 0:
        return 0.0
    p, r = i / len(a), i / len(b)
    return 2 * p * r / (p + r)


# 단일 최빈 집합(빌더 방식) — 재계산
cnt = Counter(frozenset(s) for s in exp)
top, n = cnt.most_common(1)[0]
print('builder-style top set', sorted(top), n, round(sum(f1(set(top), s) for s in exp) / len(exp), 4))
# 최빈 조문 몇 개를 늘 답함(상수 답) — 최적 k
ac = Counter(k for s in exp for k in s)
for k in (1, 2, 3, 5, 8):
    cs = set(x for x, _ in ac.most_common(k))
    print('const top-%d articles' % k, round(sum(f1(cs, s) for s in exp) / len(exp), 4), sorted(cs)[:5])
# 프롬프트에서 조문 언급을 베낌 — 판시사항에 든 조 언급만 답함(없으면 민법 제750조)
mm = []
for r, s in zip(rl, exp):
    pk = set(VN.item_keys(x, 'article')[0] for x in [''] if False)
    keys = set(VN.article_keys(r['q']))
    mm.append(f1(keys, s))
print('prompt-mention copy baseline mean F1', round(sum(mm) / len(mm), 4), 'rows with >0:', sum(1 for x in mm if x > 0))
# 법령 이름만 답함(민법 계열 조 번호 맞추기)은 생략
