import json, random, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/prec_cands.jsonl')]
t8 = [r for r in rows if r['t'] == 'reference_articles' and r['why'] is None and r['creason'] is None]
rl = [r for r in t8 if r['rl_why'] is None]
print('rl', len(rl))
SUFFIX = ('법', '령', '규칙', '헌법', '조약', '협정', '규정', '법률', '조례', '지침', '칙', '례')
bad = Counter()
badrows = {}
for r in rl:
    for e in r['rl_e']:
        nm = e.rsplit(' ', 1)[0]
        if not nm.endswith(SUFFIX):
            bad[nm] += 1
            badrows.setdefault(nm, r)
print('names not ending with law-like suffix: distinct', len(bad), 'occurrences', sum(bad.values()))
print(bad.most_common(30))
nrows_bad = sum(1 for r in rl if any(not e.rsplit(' ', 1)[0].endswith(SUFFIX) for e in r['rl_e']))
print('rows with a bad name', nrows_bad)
for nm in [n for n, _ in bad.most_common(6)]:
    r = badrows[nm]
    print(nm, '| RAW=', r['a'][:300], '| EXP=', r['rl_e'])
# 이름에 '구' 시작 (개정 전 판) 및 약어
print('names starting with 구', sum(1 for r in rl for e in r['rl_e'] if e.startswith('구')))
# 부분 누설: 기대 조 중 하나가 프롬프트(판시사항)에 정규화 일치
def norm(s):
    import unicodedata
    t = unicodedata.normalize('NFC', s).casefold()
    return ''.join(ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith('P'))
part = 0; allin = 0
for r in rl:
    p = norm(r['rl_u'])
    k = [norm(e) in p for e in r['rl_e']]
    if any(k): part += 1
print('rl rows with >=1 expected key appearing in prompt', part, 'of', len(rl))
# 지시학습 답에서 정답이 판시사항에 든 경우(셈) T6
t6 = [r for r in rows if r['t'] == 'holding_to_summary' and r['why'] is None and r['creason'] is None]
eq = sum(1 for r in t6 if norm(r['a']) == norm(r['q'].split('\n', 1)[1]))
inc = sum(1 for r in t6 if norm(r['a']) in norm(r['q']))
print('T6 kept', len(t6), 'answer in prompt', inc, 'answer == holding', eq)
random.Random(2).shuffle(t6)
inc_rows = [r for r in t6 if norm(r['a']) in norm(r['q'])]
for r in inc_rows[:6]:
    print('  T6 in-prompt:', repr(r['q'][:200]), '->', repr(r['a'][:120]))
# T6 길이 분포
import statistics
al = [len(r['a']) for r in t6]; ql = [len(r['q']) for r in t6]
print('T6 answer len min/p50/max', min(al), statistics.median(al), max(al), '| prompt', min(ql), statistics.median(ql), max(ql))
short = [r for r in t6 if len(r['a']) < 15][:6]
for r in short: print('  short ans:', repr(r['q'][:150]), '->', repr(r['a']))
