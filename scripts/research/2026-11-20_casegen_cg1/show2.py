import json, re, sys, unicodedata
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
rows.sort(key=lambda r: r['sk']['sha256'])
a, b = int(sys.argv[1]), int(sys.argv[2])
for r in rows[a:b]:
    sk = r['sk']; t = unicodedata.normalize('NFC', docs[r['id']]['text'])
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    app = ''
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('법령의적용'):
            app = t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)].strip()
    print('=' * 60)
    print(r['id'], sk['decided'], sk['case_name'], '| offenses', sk['offenses'], '| articles', sk['articles'], '| old', sk['old_law'], '| conc', sk['concurrence'], '| repeat', sk['repeat'] and sk['repeat']['prior_end'])
    print('amounts', sk['fact_amounts'][:6], 'total', sk['amount_total'], '| roles', sk['roles'], '| src_tokens', sk['source_tokens'][:8], '| names', sk['source_names'], '| region', sk['region'])
    print('APP:', re.sub(r'\n+', ' / ', app)[:520])
