import json, io, zstandard, glob, re, unicodedata
from collections import Counter
D = '/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/drygen/out/casegen/casegen-pilot/ca8c2c006b3f/records/'
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
recs = []
for f in sorted(glob.glob(D + '*.jsonl.zst')):
    with open(f, 'rb') as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding='utf-8'):
            recs.append(json.loads(l))
rows = {json.loads(l)['id']: json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')}
docs = json.load(open(W + 'docs.json'))
DATE = re.compile(r'(?<!\d)((?:19|20)\d{2})\s*(?:\.|년)\s*(\d{1,2})\s*(?:\.|월)(?:\s*(\d{1,2})\s*(?:\.|일)?)?(?!\d)')
AMT = re.compile(r'(\d[\d,]*)\s*원')
c = Counter()
# 1) record 근거 좌표 어느 기준인가
pos = Counter()
for r in recs[:77]:
    cs = r['meta']['case']
    user = r['messages'][0]['content']
    for ev in cs['evidence']:
        if ev['source'] != 'record': continue
        n = int(ev['doc_id'].split(':')[1])
        d = cs['documents'][n - 1]['text']
        q = ev['quote']
        a = d[ev['start']:ev['end']] == q
        blk = user[user.find('<기록>'):user.find('</기록>')]
        b = blk[ev['start']:ev['end']] == q
        cc = user[ev['start']:ev['end']] == q
        pos[(a, b, cc)] += 1
print('record 좌표 (문서내, 기록블록내, 사용자메시지내) 일치', dict(pos))
# law 근거
lawev = [(r['id'], ev) for r in recs for ev in r['meta']['case']['evidence'] if ev['source'] == 'law']
print('law ev', len(lawev), lawev[0][1]['doc_id'], lawev[0][1]['quote'][:60])
# 2) 날짜: 기록 속 날짜 집합 vs 이동된 원천 날짜
newd = Counter(); tot = 0
for r in recs:
    cs = r['meta']['case']; sk = rows[cs['case_id']]['sk']
    shifted = set()
    for x in sk['fact_dates']:
        shifted.add((int(x[:4]) + sk['year_shift'], int(x[5:7]), int(x[8:10]) if len(x) > 7 else None))
    rec_txt = '\n'.join(d['text'] for d in cs['documents'])
    for m in DATE.finditer(rec_txt):
        tot += 1
        v = (int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None)
        if v not in shifted and (v[0], v[1], None) not in shifted:
            newd[r['id'].split('#')[0]] += 1
print('기록 날짜', tot, '이동된 원천 날짜 밖', sum(newd.values()), dict(list(newd.items())[:8]))
# 3) 금액: amount_calc 답이 기록 금액 합으로 나오나
for r in recs:
    cs = r['meta']['case']
    if cs['form'] != 'amount_calc': continue
    txt = '\n'.join(d['text'] for d in cs['documents'])
    vals = [int(x.replace(',', '')) for x in AMT.findall(txt)]
    ans = int(re.sub(r'[^\d]', '', cs['answer']))
    uniq = sorted(set(vals))
    ok = any(sum(c_) == ans for k in range(2, min(5, len(uniq)) + 1) for c_ in __import__('itertools').combinations(uniq, k))
    print('amount_calc', r['id'], 'answer', ans, 'record amounts', uniq[:8], 'solvable from record sums?', ok)
# 4) 원천 이름·토큰 노출
leak = Counter()
for r in recs:
    cs = r['meta']['case']; sk = rows[cs['case_id']]['sk']
    txt = r['messages'][0]['content']
    for n in sk['source_names']:
        if n in txt: leak['source_name'] += 1
    for t in sk['source_tokens']:
        if re.search(r'(?<![가-힣])' + re.escape(t), txt): leak['source_token'] += 1
    src = unicodedata.normalize('NFC', docs[cs['case_id']]['text'])
    for role, nm in sk['cast']:
        if nm not in txt: leak['cast_missing_in_rec'] += 1
print('유출', dict(leak))
# 5) 꼴 분포 vs 뼈대 forms: 레코드 꼴이 뼈대 배정에 있나
bad = [r['id'] for r in recs if r['meta']['case']['form'] not in rows[r['meta']['case']['case_id']]['sk']['forms']]
print('뼈대 배정 밖 꼴', bad[:5])
# 6) revised/old 표지 전달
print(Counter((bool(r['meta']['case'].get('old_law')), bool(r['meta']['case'].get('revised_since'))) for r in recs))
print('meta.case keys', sorted(recs[0]['meta']['case'].keys()))
# 7) 사건명 가상화?
print([ (r['id'], r['messages'][0]['content'].split('사건(')[1][:12]) for r in recs[:5]])
