import json
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/law_cands.jsonl')]
t10 = [r for r in rows if r['t'] == 'article_cloze' and r['why'] is None and r['creason'] is None and r['rl_why'] is None]
c = Counter(r['a'] for r in t10)
print('T10 rl', len(t10), c.most_common(5), [round(v / len(t10), 4) for _, v in c.most_common(3)])
t9 = [r for r in rows if r['t'] == 'article_number' and r['why'] is None and r['creason'] is None]
c9 = Counter(r['rl_e'] for r in t9)
print('T9 rl const top', c9.most_common(3), round(c9.most_common(1)[0][1] / len(t9), 4))
# T9 near 후보 제외가 법령 길이별로 쏠리는가 — 법령 종류별 근접 비율
import re
kind = Counter(); kk = Counter()
for r in rows:
    if r['t'] != 'article_number':
        continue
    if r['creason'] or r['why'] in ('held_out', 'distractor_of_held_out', 'blocklist'):
        continue
    # 질문 글은 근접/keep 에만 있음
    q = r.get('q')
    if not q:
        continue
    nm = re.match(r'「(.+?)」', q).group(1)
    k = '시행규칙' if nm.endswith('시행규칙') else '시행령' if nm.endswith('시행령') else '법·기타'
    kind[k] += 1
    if r['why'] == 'eval_similar':
        kk[k] += 1
print({k: (kk[k], kind[k], round(kk[k] / kind[k], 3)) for k in kind})
# 질문 길이(제목 길이) 별 근접 비율
import statistics
bins = Counter(); bn = Counter()
for r in rows:
    if r['t'] != 'article_number' or r.get('q') is None or r['creason'] or r['why'] in ('held_out', 'distractor_of_held_out', 'blocklist'):
        continue
    L = len(r['q'])
    b = min(L // 20, 8)
    bins[b] += 1
    if r['why'] == 'eval_similar':
        bn[b] += 1
print({b * 20: (bn[b], bins[b], round(bn[b] / bins[b], 3)) for b in sorted(bins)})
