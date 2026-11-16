import json
from collections import Counter, defaultdict

rows = [json.loads(l) for l in open('/tmp/de6/prec_cands.jsonl')]
for t in ('holding_polarity', 'holding_to_summary', 'reference_articles'):
    rs = [r for r in rows if r['t'] == t and r['why'] is None and r['creason'] is None]
    by = defaultdict(set)
    n = Counter(r['q'] for r in rs)
    for r in rs:
        by[r['q']].add(r['a'])
    dup = [q for q, c in n.items() if c > 1]
    conf = [q for q in dup if len(by[q]) > 1]
    print(t, len(rs), 'dup prompts', len(dup), 'rows', sum(n[q] for q in dup), 'conflicting answers', len(conf))
    if t == 'holding_polarity' and conf:
        for q in conf[:3]:
            print('   ', repr(q[-80:]), by[q])
# T7 에서 같은 문서 두 항목이 쟁점은 같고 극성이 다른가 -- 생략
