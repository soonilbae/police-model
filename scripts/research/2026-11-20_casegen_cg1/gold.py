import json
from collections import Counter
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
c = Counter(); ex = {}
for r in rows:
    for f, g in r['gold'].items():
        c[(f, g['kind'])] += 1
        ex.setdefault(f, []).append((r['id'], g))
print(c)
for f in ('apply_article', 'apply_offense', 'concurrence', 'repeat_date', 'arrest', 'prosecution', 'amount_calc'):
    print(f, ex.get(f, [])[:3])
# apply_article gold 에 구법·개정 뒤 조가 들었나
n = 0; m = 0
for r in rows:
    g = r['gold'].get('apply_article')
    if not g: continue
    sk = r['sk']
    keys = g.get('keys') or []
    if any(k in sk['old_law'] for k in keys): n += 1
    if any(k in sk['revised_since'] for k in keys): m += 1
print('apply_article gold 구법 조 포함', n, '개정 뒤 조 포함', m, '전체', sum(1 for r in rows if 'apply_article' in r['gold']))
# 금액: amount_lookup gold 값이 fact_amounts 안에 있나, 금액 반복
bad = [r['id'] for r in rows if 'amount_lookup' in r['gold'] and r['gold']['amount_lookup']['value'] not in r['sk']['fact_amounts']]
print('amount_lookup 값이 뼈대 금액 밖', bad)
# repeat_date 금 gold: prior_end + 3년 = 이동 후
for r in rows:
    if 'repeat_date' in r['gold']:
        print(r['id'], r['gold']['repeat_date'], r['sk']['repeat'])
