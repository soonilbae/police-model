import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        h = re.sub(r'\s+', '', m.group(1))
        if h.startswith('범죄사실'):
            return h, t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return '', ''
out = []
for r in rows:
    t = unicodedata.normalize('NFC', docs[r['id']]['text'])
    h, f = facts_of(t)
    ref = re.search(r'(?:원심|제1심|원판결|제1심판결)[^\n]{0,200}?(?:같으므로|같다|동일하므로|같이)[^\n]{0,60}?인용', f)
    ref2 = re.search(r'인용한다|인용하기로|그대로 인용', f)
    if ref or ref2 or h != '범죄사실':
        out.append((r['id'], h, len(f), bool(ref), bool(ref2), r['sk']['roles'][:4], r['sk']['forms']))
print(len(out))
for o in out: print(o)
