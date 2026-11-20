import json, re, unicodedata
from collections import Counter, defaultdict
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
texts = {i: unicodedata.normalize('NFC', d['text']) for i, d in docs.items()}
c = Counter(); by = defaultdict(list)
for r in rows:
    for n in r['sk']['source_names']:
        c[n] += 1; by[n].append(r['id'])
print('unique', len(c), 'total', sum(c.values()), 'docs with 0 names', sum(1 for r in rows if not r['sk']['source_names']))
# 이름 같지 않은 낱말 후보: 다른 문서 본문에 낱말로 흔히 등장
res = []
for n in c:
    pat = re.compile(r'(?<![가-힣])' + n + r'(?![가-힣])')
    df = sum(1 for i, t in texts.items() if pat.search(t))
    res.append((df, n, c[n]))
res.sort(reverse=True)
print(res[:40])
print('하나라도 이름 아닌 것으로 의심')
# 검사·변호인·서명 절 어디서 뽑혔나 — 사람 이름 같지 않은 것: 흔한 낱말 목록
words = ['변호사', '신빙성', '법무법인', '검사장', '지청장', '부장검', '공판검', '기소검', '국선변', '피고인', '공소외', '증거의', '판사의', '다음과', '이하와', '피해자', '재판장', '담당변']
sus = [(n, by[n][:3]) for n in c if re.search(r'(법인|변호|검사|판사|공판|국선|사무|합동|법률|법무|지청|피고|피해|공소|증거|재판|주문|이유|항소|상고|원심|원고|참여|담당)', n)]
print('직함·기관 조각 의심', sus)
# 서명 줄에서 뽑힌 이름 vs 검사·변호인 절 이름 구분 + 이름 모양: 마지막 글자가 조사/어미 같은 것
odd = [n for n in c if n[-1] in '의은는이가을를에로와과도만께서' and n[0] in '가-힣' ]
print('끝 글자가 조사 꼴인 것(진짜 이름일 수도)', odd[:40])
# 판사 서명 이름 대비: 서명 줄 이름 누락 — 판결에 「판사 OOO」 있는데 source_names 에 없는 문서
miss = []
SIG = re.compile(r'(?:재판장|판사|대법관|부장판사)\s+([가-힣]{2,4})(?=\s|$|\()')
for r in rows:
    t = texts[r['id']]
    got = set(r['sk']['source_names'])
    sig = {m.group(1) for m in SIG.finditer(t)}
    sig -= {'의', '은'}
    m2 = sig - got
    if m2: miss.append((r['id'], sorted(m2)[:4]))
print('서명 줄에서 이름이 읽히나 source_names 에 없는 자리', len(miss), miss[:12])
