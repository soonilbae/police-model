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
print('old_law 있는 자리', sum(1 for r in rows if r['sk']['old_law']))
CIT = re.compile(r'구\s*([가-힣 ·ㆍ]{2,40}?(?:법률|법|령))\s*(?:\(([^()]*개정되기\s*전[^()]*)\))?\s*(제\s*\d+\s*조(?:의\s*\d+)?)')
cnt = Counter(); only_other = []
for r in rows:
    sk = r['sk']
    if not sk['old_law']: continue
    app = unicodedata.normalize('NFC', app_of(docs[r['id']]['text']))
    cites = [(m.group(1).replace(' ', ''), m.group(3).replace(' ', '')) for m in CIT.finditer(app)]
    laws_old = sorted({k.split('|')[0] for k in sk['old_law']})
    # 구법 인용 조 vs 표지가 붙은 조
    marked = sk['old_law']
    cited_keys = {f'{l}|{a}' for l, a in cites}
    over = [k for k in marked if k not in cited_keys]
    cnt['docs'] += 1
    if over: cnt['over_marked_docs'] += 1
    print(r['id'], 'old', marked, '| 구 인용', sorted(cited_keys)[:5], '| 부풀림', over)
print(cnt)
# 죄수: 37·40 둘 다
both = []; real_single = []
for r in rows:
    sk = r['sk']
    app = unicodedata.normalize('NFC', app_of(docs[r['id']]['text']))
    c37 = bool(re.search(r'제\s*37\s*조', app)); c40 = bool(re.search(r'형법\s*제\s*40\s*조(?!의)', app))
    if c37 and c40: both.append((r['id'], sk['concurrence']))
    if sk['concurrence'] == 'real' and len(sk['offenses']) == 1: real_single.append(r['id'])
print('37·40 둘 다', len(both), both)
print('real 인데 죄명 1개', len(real_single), real_single[:10])
print('concurrence 분포', Counter(r['sk']['concurrence'] for r in rows))
