import json, re, sys, unicodedata
sys.path.insert(0, '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/scripts/research/2026-11-20_casegen_cg1')
import cg1_rules as R
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
def sec(t, pre):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith(pre):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return ''
for r in rows:
    app = unicodedata.normalize('NFC', sec(docs[r['id']]['text'], '법령의적용'))
    keys = {f'{a}|{b}' for a, b in R.old_cited_articles(app)}
    if keys and not r['sk']['old_law']:
        print(r['id'], sorted(keys), [m.group(0)[:70] for m in re.finditer(r'구\s*[가-힣 ]{2,20}(?:\([^()]*\))?\s*제\s*\d+\s*조', app)][:2], '| app 앞:', app.strip()[:0])
