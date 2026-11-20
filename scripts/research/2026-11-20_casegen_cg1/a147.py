import json, re, sys, unicodedata
sys.path.insert(0, '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/scripts/research/2026-11-20_casegen_cg1')
import cg1_rules as R
docs = json.load(open('/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/docs.json'))
t = unicodedata.normalize('NFC', docs['prec:147056']['text'])
hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
for i, m in enumerate(hs):
    if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
        f = t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
for m in R.AMOUNT2.finditer(f):
    s = m.group(1).replace(',', '').replace(' ', '')
    v = R.amounts2(m.group(0))
    if v and v[0] > 10**12:
        print(repr(f[max(0, m.start() - 40):m.end() + 10]), '->', m.group(1), v)
