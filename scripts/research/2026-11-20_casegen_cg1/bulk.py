import json, re, unicodedata, sys
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
nf = lambda s: unicodedata.normalize('NFC', s)

def sections(t):
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    out = []
    for i, m in enumerate(hs):
        end = hs[i + 1].start() if i + 1 < len(hs) else len(t)
        out.append((re.sub(r'\s+', '', m.group(1)), t[m.end():end].strip()))
    return out

C = Counter()
which = sys.argv[1]
for r in rows:
    sk = r['sk']; d = docs[r['id']]; t = nf(d['text']); src = d['metadata']['src']
    secs = sections(t)
    facts = next((b for h, b in secs if h.startswith('범죄사실')), '')
    fhead = next((h for h, b in secs if h.startswith('범죄사실')), '')
    if which == 'meta':
        if str(src.get('선고일자')) != str(sk['decided']): print('DECIDED', r['id'], src.get('선고일자'), sk['decided'])
        if src.get('사건번호') != sk['case_no']: print('CASENO', r['id'])
        if src.get('사건종류명') != '형사': C['non_criminal ' + str(src.get('사건종류명'))] += 1
        C['facthead ' + ('범죄사실' if fhead == '범죄사실' else fhead)] += 1
        if not sk['offense_keys']: print('NO_OFFKEYS', r['id'], sk['offenses'], sk['articles'], sk['case_name'])
        C['facts_len<300'] += len(facts) < 300
    if which == 'roles':
        found = []
        for m in re.finditer(r'(피고인|공소외|피해자)(?:\s*(\d{1,2})(?!\d)|\s*([A-Z])(?![A-Za-z]))?', facts):
            tag = m.group(2) or m.group(3)
            x = m.group(1) + (f' {tag}' if tag else '')
            if x not in found: found.append(x)
        # 독립: 「피고인1」·「피고인 甲」·「피해자 ○○」등 다른 꼴 찾기
        alt = set(re.findall(r'(?:피고인|피해자|공소외)\s*[甲乙丙丁戊A-Z가-힣]{1}(?=[은는이가을를의에과와,.\s])', facts))
        extra_forms = Counter(m for m in re.findall(r'(피해자들|피해자\s*[가-힣]{2,4}|공소외\s*[가-힣]{2,}|피고인들|공동피고인|피해회사|피해업체)', facts))
        if set(found) != set(sk['roles']):
            print('ROLES', r['id'], 'skel', sk['roles'], 'mine', found)
        if extra_forms:
            C['extra_form_docs'] += 1
            print('EXTRAFORM', r['id'], dict(list(extra_forms.items())[:6]), 'roles', sk['roles'][:8])
    if which == 'cast':
        names = [n for _, n in sk['cast']]
        for n in names:
            if n in t or n[1:] in t: print('CASTINTEXT', r['id'], n)
        if len(set(names)) != len(names): print('CASTDUP', r['id'])
        reg = sk['region']
        for x in reg:
            if x in t: print('REGIONINTEXT', r['id'], reg, x)
        short = re.sub(r'(특별시|광역시|특별자치시|특별자치도|도)$', '', reg[0])
        if short and short in t[:]: pass
        # cast roles vs roles
        cr = [x for x, _ in sk['cast']]
        if cr[:len(sk['roles'])] != sk['roles']: print('CASTROLES', r['id'])
for k, v in sorted(C.items()): print(k, v)
