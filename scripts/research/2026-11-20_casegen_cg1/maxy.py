import json
from collections import Counter
rows = [json.loads(l)['sk'] for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
c = Counter()
for sk in rows:
    if sk['max_years'] is not None:
        c[(tuple(sk['offenses']), sk['max_years'], sk['max_phrase']['phrase'], sk['max_phrase']['key'], 'arrest' in sk['forms'], bool(sk['revised_since']))] += 1
for k, v in sorted(c.items(), key=lambda x: -x[1]): print(v, k)
print('prosecution', Counter((p['kind'], p['key'], p['offense']) for sk in rows for p in sk['prosecution']))
print('victim_kind', Counter(sk['victim_kind'] for sk in rows))
print('markers', Counter(m for sk in rows for m in sk['markers']))
