import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
nf = lambda s: unicodedata.normalize('NFC', s)
def facts_of(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.sub(r'\s+', '', m.group(1)).startswith('범죄사실'):
            return t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
    return ''
bare = Counter(); after = Counter(); latin = []
miss_roles = []
for r in rows:
    sk = r['sk']; f = nf(facts_of(docs[r['id']]['text']))
    if '공소외' in sk['roles']:
        ctx = [f[max(0, m.start() - 8):m.end() + 6].replace('\n', ' ') for m in re.finditer(r'공소외(?![\s]*\d)', f)][:2]
        bare[r['id']] = ctx
    for m in re.finditer(r'(피해자|공소외|피고인)\s*([^\s\d,.가-힣]{1,3})', f):
        after[m.group(0)] += 1
    # 피해자 + 이름? 「피해자 ○○」 / 「피해자 甲」
    for m in re.finditer(r'(피해자|피고인|공소외)\s*([甲乙丙丁]|[A-Z]\b|○○|[가-힣]○)', f):
        latin.append((r['id'], m.group(0)))
    # 사람 역할 말 중 roles 에 안 잡히는 호칭
    for w in ('고소인', '신고자', '목격자', '피의자', '증인', '참고인', '소외'):
        pass
    nums_f = set(re.findall(r'(피고인|공소외)\s*(\d{1,2})(?!\d)', f))
    nums_r = {tuple(x.split(' ')) for x in sk['roles'] if ' ' in x}
    if {(a, b) for a, b in nums_f} != nums_r:
        miss_roles.append((r['id'], sorted(nums_f - nums_r), sorted(nums_r - nums_f)))
print('bare 공소외 role docs', len(bare))
for k, v in list(bare.items())[:8]: print(' ', k, v)
print('latin/○ forms', Counter(x[1] for x in latin).most_common(10), len({x[0] for x in latin}))
print('number mismatch', miss_roles[:10])
# 판결문 안 호칭 중 이름 후보: 고소인/피해자(법인)
