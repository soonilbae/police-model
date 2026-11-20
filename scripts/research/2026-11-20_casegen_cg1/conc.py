import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
def app_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('법령의적용'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return ''
c = Counter(); ex = []
for r in rows:
    sk = r['sk']
    app = unicodedata.normalize('NFC', app_of(docs[r['id']]['text']))
    if sk['concurrence'] == 'imaginative':
        m = re.search(r'형법\s*제\s*40\s*조[^\n]{0,120}', app)
        print('IMAG', r['id'], sk['offenses'], repr(m.group(0)) if m else None)
    if sk['concurrence'] == 'real':
        jeon = bool(re.search(r'제\s*37\s*조\s*전단', app)) or bool(re.search(r'제\s*38\s*조', app))
        hu = bool(re.search(r'제\s*37\s*조\s*후단', app))
        key = 'real_전단' if jeon else ('real_후단만' if hu else 'real_기타')
        c[key] += 1
        if key == 'real_후단만': ex.append((r['id'], sk['offenses']))
        if key == 'real_기타' and len(ex) < 30:
            m = re.search(r'제\s*37\s*조[^\n]{0,40}', app); ex.append((r['id'], m.group(0) if m else None))
print(c)
print(ex[:14])
