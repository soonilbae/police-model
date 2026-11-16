import json
from collections import Counter, defaultdict
docs = defaultdict(Counter)
rows = []
for line in open('/tmp/de6/law_cands.jsonl'):
    r = json.loads(line)
    if r['t'] != 'article_number':
        continue
    did = r['id'].split(':', 1)[1].rsplit(':', 1)[0]
    r['doc'] = did
    why = r['why'] or r['creason'] or 'KEEP'
    docs[did][why] += 1
    rows.append(r)
# 근접 적중 문서 대 보존 조가 있는 문서
near_docs = {d for d, c in docs.items() if c['eval_similar']}
held_docs = {d for d, c in docs.items() if c['held_out'] or c['distractor_of_held_out']}
print('docs', len(docs), 'near_docs', len(near_docs), 'held_docs', len(held_docs), 'near&held', len(near_docs & held_docs))
# 근접 문서 중 보존 조가 없는 것
nh = near_docs - held_docs
print('near without held', len(nh), list(nh)[:5])
# 보존 조 문서 중 근접 0
hn = held_docs - near_docs
print('held without near', len(hn))
# 문서 안 근접 비율: 근접 문서 안에서 근접 / (근접 + KEEP)
tot_near = sum(docs[d]['eval_similar'] for d in near_docs)
tot_keep_in_near = sum(docs[d]['KEEP'] for d in near_docs)
print('in near docs: near', tot_near, 'keep', tot_keep_in_near)
tot_keep_all = sum(c['KEEP'] for c in docs.values())
print('KEEP total', tot_keep_all)
# 근접 문서와 보존 조 문서 비교 — 근접 문서가 모두 적격 조 전부 근접인가
full = sum(1 for d in near_docs if docs[d]['KEEP'] == 0)
print('near docs with zero KEEP', full)
# 보존 문서 중 KEEP 이 남은 것
print('held docs with KEEP>0', sum(1 for d in held_docs if docs[d]['KEEP'] > 0))
# how
print(Counter(r['how'] for r in rows if r['why'] == 'eval_similar'))
# 법령명 수 / 근접 문서 수
json.dump(sorted(near_docs), open('/tmp/de6/near_docs.json', 'w'))
json.dump(sorted(held_docs), open('/tmp/de6/held_docs.json', 'w'))
# 보존 조 없는 문서에서 근접?
print('docs total with KEEP>0', sum(1 for c in docs.values() if c['KEEP'] > 0))
