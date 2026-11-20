import json, sys, re
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
rows.sort(key=lambda r: r['sk']['sha256'])
a, b = int(sys.argv[1]), int(sys.argv[2])
for r in rows[a:b]:
    sk = r['sk']
    d = docs[r['id']]
    t = d['text']
    print('=' * 100)
    print(r['id'], 'decided', sk['decided'], d['metadata']['src'].get('사건종류명'), len(t))
    print({k: sk[k] for k in ['offenses', 'articles', 'old_law', 'revised_since', 'concurrence', 'prosecution', 'repeat', 'fact_dates', 'fact_amounts', 'amount_total', 'roles', 'source_names', 'source_tokens', 'region', 'cast', 'markers', 'not_guilty'] if k in sk})
    # 전문 sections of interest
    heads = [(m.start(), m.group(2)) for m in re.finditer(r'(?m)^(#{3})[ \t]*([^\n]*)$', t)]
    print('HEADS', [h[1] for h in heads])
    full = t
    for i, (pos, h) in enumerate(heads):
        hn = re.sub(r'\s+', '', h)
        if hn.startswith('범죄사실') or hn.startswith('법령의적용'):
            end = heads[i + 1][0] if i + 1 < len(heads) else len(t)
            seg = t[pos:end]
            lim = int(sys.argv[3]) if len(sys.argv) > 3 else 2500
            print(seg[:lim] + (' …[잘림]' if len(seg) > lim else ''))
