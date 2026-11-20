import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
nf = lambda s: unicodedata.normalize('NFC', s)
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return ''
# 독립 날짜 정규식 (다른 꼴 포함): 2014. 3. 5. / 2014.3.5 / 2014년 3월 5일 / 2014-03-05 / 2014. 3.경 / 14. 3. 5.(2자리 연도)
D1 = re.compile(r'(?<!\d)((?:19|20)\d{2})\s*(?:\.|년|-|/)\s*(\d{1,2})\s*(?:\.|월|-|/)?\s*(?:(\d{1,2})\s*(?:\.|일)?)?(?!\d)')
tot = Counter(); jd_docs = set(); diffdocs = []
ex_j = []
for r in rows:
    sk = r['sk']; f = nf(facts_of(docs[r['id']]['text']))
    mine = []
    for m in D1.finditer(f):
        y, mo = int(m.group(1)), int(m.group(2)); d = m.group(3)
        if not 1 <= mo <= 12: continue
        if d and not 1 <= int(d) <= 31: d = None
        mine.append(f'{y:04d}-{mo:02d}' + (f'-{int(d):02d}' if d else ''))
    if Counter(mine) != Counter(sk['fact_dates']):
        a = Counter(mine) - Counter(sk['fact_dates']); b = Counter(sk['fact_dates']) - Counter(mine)
        diffdocs.append((r['id'], dict(a), dict(b)))
    # 판결·전과 날짜 오탐
    for m in re.finditer(r'(?<!\d)((?:19|20)\d{2})\s*[.년]\s*(\d{1,2})\s*[.월]\s*(\d{1,2})\s*[.일]?', f):
        ctx_after = f[m.end():m.end() + 30]
        ctx_before = f[max(0, m.start() - 20):m.start()]
        tot['dates'] += 1
        if re.search(r'선고|확정|판결|결정을|항소|상고|기소|고소', ctx_after[:22]) or re.search(r'(?:법원|지원)\s*$', ctx_before) or re.search(r'(출소|가석방|만기|집행(?:을)?\s*종료|석방)', ctx_after[:25]):
            tot['non_offense_dates'] += 1; jd_docs.add(r['id'])
            if len(ex_j) < 12: ex_j.append((r['id'], f[max(0, m.start() - 25):m.end() + 25].replace('\n', ' ')))
print(tot, 'docs with prior-judgment/release dates', len(jd_docs))
for e in ex_j: print(e)
print('mine vs skeleton date diffs', len(diffdocs))
for d in diffdocs[:15]: print(d)
# 날짜 폭
span = Counter()
for r in rows:
    ys = [int(x[:4]) for x in r['sk']['fact_dates']]
    span['none' if not ys else ('>2' if max(ys) - min(ys) > 2 else '<=2')] += 1
print(span)
# 날짜 없는 자리에서 year_shift
print('no-date docs', [(r['id'], r['sk']['year_shift']) for r in rows if not r['sk']['fact_dates']][:10])
# 선고일 vs 이동 결과: 이동 후 최대 날짜 > 2025?
over = [(r['id'], max(r['sk']['fact_dates']), r['sk']['year_shift']) for r in rows if r['sk']['fact_dates'] and int(max(r['sk']['fact_dates'])[:4]) + r['sk']['year_shift'] > 2025]
print('shifted >2025', over)
under = [(r['id'], min(r['sk']['fact_dates']), r['sk']['year_shift']) for r in rows if r['sk']['fact_dates'] and int(min(r['sk']['fact_dates'])[:4]) + r['sk']['year_shift'] < 2023]
print('shifted min <2023', len(under))
