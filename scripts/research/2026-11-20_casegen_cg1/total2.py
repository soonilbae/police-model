import json, re, unicodedata, itertools
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
U = {'조': 10**12, '억': 10**8, '천만': 10**7, '백만': 10**6, '만': 10**4, '천': 10**3}
def val(s):
    s = s.replace(',', '').replace(' ', ''); tot = 0; pos = 0
    for m in re.finditer(r'(\d+(?:\.\d+)?)(조|억|천만|백만|만|천)?', s):
        if m.start() != pos: return None
        tot += int(round(float(m.group(1)) * U.get(m.group(2) or '', 1))); pos = m.end()
    return tot if pos == len(s) and tot else None
A2 = re.compile(r'((?:\d[\d,]*(?:\.\d+)?[ ]?(?:조|억|천만|백만|만|천)?[ ]?){1,6}?)원')
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
res = Counter(); bad = []
for r in rows:
    sk = r['sk']
    if sk['amount_total'] is None: continue
    f = unicodedata.normalize('NFC', facts_of(docs[r['id']]['text']))
    T = sk['amount_total']
    # 합계 위치(첫 일치) 앞 같은 문단 금액
    m = re.search(r'(?:합계|총|모두\s*합하여|도합|합\s*계)\s*(?:금\s*)?((?:\d[\d,]*\s*(?:억|천만|백만|만|천)?\s*)+)원', f)
    para_start = f.rfind('\n\n', 0, m.start()) + 1
    before = f[max(para_start, m.start() - 900):m.start()]
    vals = []
    for mm in A2.finditer(before):
        v = val(mm.group(1))
        if v and v != T: vals.append(v)
    ok = False
    vs = vals[-8:]
    for k in range(2, min(6, len(vs)) + 1):
        for c in itertools.combinations(vs, k):
            if sum(c) == T: ok = True; break
        if ok: break
    # 후행 금액(합계 뒤 같은 문장)이 합계의 부분이 되는 경우도 허용 안 함
    res[("verifiable" if ok else "not_sum_of_prior") + (" calc" if "amount_calc" in sk["forms"] else "")] += 1
    if not ok: bad.append((r['id'], T, vals[-5:], sk['offenses'][:2]))
print(res)
for b in bad: print(b)
