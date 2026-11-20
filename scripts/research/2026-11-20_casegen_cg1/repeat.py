import json, re, unicodedata
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
nf = lambda s: unicodedata.normalize('NFC', s)
D = re.compile(r'((?:19|20)\d{2})\s*[.년]\s*(\d{1,2})\s*[.월]\s*(\d{1,2})')
for r in rows:
    sk = r['sk']; t = nf(docs[r['id']]['text'])
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    app = ''
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('법령의적용'):
            app = t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    has35 = bool(re.search(r'형법\s*제\s*35\s*조|누범', app))
    rep = sk['repeat']
    ends = [(m.start(), m.end()) for m in re.finditer(r'(?:형의\s*집행을\s*(?:종료|마치)|집행을\s*종료|형기를\s*마치|출소|집행을\s*면제|잔형기\s*면제)', t)]
    if has35 or rep:
        print('---', r['id'], 'has35', has35, 'rep', rep and rep['prior_end'], 'ends', len(ends))
        for s, e in ends[:3]:
            print('    ', repr(t[max(0, s - 90):e + 8]))
