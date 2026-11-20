import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
nf = lambda s: unicodedata.normalize('NFC', s)

def sect(t, pat):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    for i, m in enumerate(hs):
        if re.match(pat, re.sub(r'\s+', '', m.group(1))):
            end = hs[i + 1].start() if i + 1 < len(hs) else len(t)
            return t[m.end():end].strip()
    return None

stats = Counter()
flag = []
for r in rows:
    sk = r['sk']; t = nf(docs[r['id']]['text'])
    app = sect(t, '법령의적용')
    facts = sect(t, '범죄사실')
    stats['no_app'] += app is None
    stats['no_facts'] += facts is None
    if app is None:
        flag.append((r['id'], 'NOAPP', sk['articles'])); continue
    # 해당법조 부분: 첫 항목 ("1. 범죄사실에 대한 해당법조" 부터 다음 "1. " 항목 직전)
    m = re.search(r'해당\s*법\s*조|적용\s*법\s*조', app)
    part = app
    if m:
        rest = app[m.start():]
        mm = re.search(r'\n\s*(?:\d+\.|[가-하]\.)\s*(?:경합|상상|형의\s*선택|누범|법률상|작량|집행|몰수|추징|노역|가납|선고|형의\s*감경|소년|보호|사회|수강|이수|취업|공개|고지|정상|양형|미결)', rest)
        part = rest[:mm.start()] if mm else rest
    nums = re.findall(r'제\s*(\d+)\s*조(?:의\s*(\d+))?', part)
    nums = {a + ('의' + b if b else '') for a, b in nums}
    sk_nums = {k.split('|')[1].replace('제', '').replace('조', '') for k in sk['articles']}
    miss = nums - sk_nums
    extra = sk_nums - nums
    if miss or extra:
        flag.append((r['id'], 'MISMATCH', sorted(miss), sorted(extra), part[:200].replace('\n', ' / ')))
    # old law
    oldtxt = bool(re.search(r'구\s*[가-힣 ]+(?:법|령)\s*[\(제]|개정되기\s*전', part))
    if oldtxt != bool(sk['old_law']):
        flag.append((r['id'], 'OLD', sk['old_law'], part[:300].replace('\n', ' / ')))
    # concurrence
    wh = app
    c37 = bool(re.search(r'제\s*37\s*조', wh)); c40 = bool(re.search(r'제\s*40\s*조', wh))
    exp = 'imaginative' if c40 and not c37 else 'real' if c37 and not c40 else None
    if exp != sk['concurrence']:
        flag.append((r['id'], 'CONC', sk['concurrence'], exp, c37, c40))
    stats['n'] += 1
for f in flag:
    print(f)
print(stats)
