import json, re, unicodedata
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
n = 0
for r in rows:
    sk = r['sk']; f = unicodedata.normalize('NFC', facts_of(docs[r['id']]['text']))
    hits = [m for m in re.finditer(r'(합계|합하여|도합|총액|총\s*\d)', f)]
    if sk['amount_total'] is not None:
        n += 1
        m = re.search(r'(?:합계|총|모두\s*합하여|도합|합\s*계)\s*(?:금\s*)?((?:\d[\d,]*\s*(?:억|천만|백만|만|천)?\s*)+)원', f)
        print('TOTAL', r['id'], sk['amount_total'], sk['fact_amounts'][:8], repr(f[max(0, m.start() - 60):m.end() + 10]))
    elif hits:
        print('NOTOTAL', r['id'], sk['fact_amounts'][:6], repr(f[max(0, hits[0].start() - 40):hits[0].end() + 25]))
print(n)
