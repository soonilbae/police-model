import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return ''
c = Counter(); ex = []
ORG = re.compile(r'피해자\s*(?:공소외\s*\d+\s*)?(?:주식회사|회사|조합|법인|공사|공단|은행|협회|재단|학교|병원|새마을금고|농협|금고|보험|생명|화재|위원회|주식회사)')
for r in rows:
    sk = r['sk']; f = unicodedata.normalize('NFC', facts_of(docs[r['id']]['text']))
    org = bool(ORG.search(f))
    c[(sk['victim_kind'], 'org-mention' if org else 'no-org')] += 1
    if sk['victim_kind'] == 'individual' and org and len(ex) < 6:
        m = ORG.search(f); ex.append((r['id'], sk['offenses'][:2], f[max(0, m.start() - 20):m.end() + 20].replace('\n', ' ')))
print(c)
for e in ex: print(e)
# 사망 피해자
print('victim_dead', sum(1 for r in rows if r['sk']['victim_dead']), [r['sk']['offenses'] for r in rows if r['sk']['victim_dead']][:5])
