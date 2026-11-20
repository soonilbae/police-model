import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return ''
CN = re.compile(r'(?<!\d)(?:19|20)\d{2}\s*[가-힣]{1,4}\s*\d{1,6}(?!\d)')
c = Counter(); ex = []
for r in rows:
    sk = r['sk']; f = unicodedata.normalize('NFC', facts_of(docs[r['id']]['text']))
    toks = set(sk['source_tokens'])
    nums = {re.sub(r'\s+', '', m.group(0)) for m in CN.finditer(f)}
    # 날짜 꼴(2008. 10. 24.)과 구분: 한글 1~4자 붙은 것만; 「2005. 초경」 같은 건 제외
    nums = {n for n in nums if re.search(r'(고|노|도|나|가|다|마|바|사|차|카|타|파|하|재|초|감|오|합|단|정|형|비)', n) and not re.search(r'(년|월|일|경|초순|중순|하순|분기|개월|회|명|세|원|만|억|천)', n)}
    miss = {n for n in nums if n not in toks}
    if nums:
        c['docs_with_caseno_in_facts'] += 1
    if miss:
        c['docs_missing'] += 1
        if len(ex) < 12: ex.append((r['id'], sorted(miss)[:4], sk['case_no']))
print(dict(c))
for e in ex: print(e)
