import json, re, sys
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = {json.loads(l)['id']: json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')}
docs = json.load(open(W + 'docs.json'))
i = sys.argv[1]
which = sys.argv[2]  # app | facts | sk | full
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
sk = rows[i]['sk']
t = docs[i]['text']
if which == 'sk':
    print(json.dumps({k: v for k, v in sk.items() if k not in ('cast', 'sha256')}, ensure_ascii=False))
    sys.exit()
hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
for n, m in enumerate(hs):
    h = re.sub(r'\s+', '', m.group(1))
    if (which == 'app' and h.startswith('법령의적용')) or (which == 'facts' and h.startswith('범죄사실')):
        end = hs[n + 1].start() if n + 1 < len(hs) else len(t)
        print(t[m.start():end][:lim])
if which == 'full':
    print(t[:lim])
