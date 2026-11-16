import json, random, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/prec_cands.jsonl')]
by = {}
for r in rows:
    by.setdefault(r['t'], []).append(r)
for t, rs in by.items():
    c = Counter((r['why'] or r['creason'] or 'KEEP') for r in rs)
    print(t, len(rs), dict(c))
t8 = [r for r in by['reference_articles'] if r['why'] is None and r['creason'] is None]
print('T8 kept sft', len(t8), 'rl_why', Counter(r['rl_why'] for r in t8))
rl = [r for r in t8 if r['rl_why'] is None]
print('T8 rl', len(rl))
# 법령 이름 분포
names = Counter()
nk = Counter()
for r in rl:
    for e in r['rl_e']:
        names[e.rsplit(' ', 1)[0]] += 1
    nk[len(r['rl_e'])] += 1
print('expected size dist', sorted(nk.items())[:12])
print('top names', names.most_common(25))
# 원문 조 언급 수 대 열쇠 수
ART = re.compile(r'제\s*\d+\s*조')
mism = []
for r in rl:
    n = len(ART.findall(r['a']))
    if n != len(r['rl_e']):
        mism.append((n, len(r['rl_e']), r))
print('mention count != keys', len(mism), 'of', len(rl))
random.Random(3).shuffle(mism)
for n, k, r in mism[:12]:
    print(f"  [{n}->{k}] RAW={r['a'][:260]!r}\n      EXP={r['rl_e']}")
# 이름 이어받기 표지
for pat in ('같은 법', '동법', '같은법', '구 ', '신 '):
    rs = [r for r in rl if pat in r['a']]
    print(pat, len(rs))
random.Random(5).shuffle(rl)
print('--- 같은 법 표본')
for r in [r for r in rl if '같은 법' in r['a'] or '동법' in r['a']][:10]:
    print(f"  RAW={r['a'][:300]!r}\n      EXP={r['rl_e']}")
print('--- 무작위 T8 RL 15')
for r in rl[:15]:
    print(f"  RAW={r['a'][:200]!r}\n      EXP={r['rl_e']}")
