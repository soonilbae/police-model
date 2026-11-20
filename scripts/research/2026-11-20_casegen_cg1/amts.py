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
U = {'조': 10**12, '억': 10**8, '천만': 10**7, '백만': 10**6, '만': 10**4, '천': 10**3}
def val(s):
    s = s.replace(',', '').replace(' ', '')
    tot = 0; pos = 0
    for m in re.finditer(r'(\d+(?:\.\d+)?)(조|억|천만|백만|만|천)?', s):
        if m.start() != pos: return None
        tot += int(round(float(m.group(1)) * U.get(m.group(2) or '', 1))); pos = m.end()
    return tot if pos == len(s) and tot else None
# 독립: 「…원」 앞의 숫자열(공백·쉼표·단위 한글 혼합)을 뒤에서 거꾸로 읽음
A = re.compile(r'((?:\d[\d,]*(?:\.\d+)?\s*(?:조|억|천만|백만|만|천)?\s*)+)\s*원(?![가-힣])')
A2 = re.compile(r'((?:\d[\d,]*(?:\.\d+)?[ ]?(?:조|억|천만|백만|만|천)?[ ]?){1,6}?)원')
diffs = []; extra_ctx = Counter(); nonval = []
for r in rows:
    sk = r['sk']; f = nf(facts_of(docs[r['id']]['text']))
    mine = []
    for m in A2.finditer(f):
        # 숫자 앞이 숫자·쉼표 연속(잘린 수)이거나 별지·순번 등 번호인지
        v = val(m.group(1))
        if v: mine.append(v)
    if Counter(mine) != Counter(sk['fact_amounts']):
        a = Counter(mine) - Counter(sk['fact_amounts']); b = Counter(sk['fact_amounts']) - Counter(mine)
        diffs.append((r['id'], dict(a), dict(b)))
print('docs diff', len(diffs))
for d in diffs[:25]: print(d)
# 원 앞에 한글 수 (「오백만 원」·「일금 삼백만원」) 같은 한글 수사 금액 / 달러
kor = Counter()
for r in rows:
    f = nf(facts_of(docs[r['id']]['text']))
    for m in re.finditer(r'([일이삼사오육칠팔구십백천만억]{2,})\s*원', f): kor[r['id']] += 1
    for m in re.finditer(r'(\d[\d,]*)\s*(?:달러|엔|위안|유로|USD|\$)', f): kor['FX ' + r['id']] += 1
print('한글수·외화', dict(kor))
