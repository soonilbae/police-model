import json, re, unicodedata
from collections import Counter
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
miss = []; tot = 0; capt = 0
STOP = {'외', '법무법인', '법률', '합동', '유한', '담당', '변호사', '공판', '출석', '부장검사', '검사', '공소', '판사', '재판장', '군판사'}
for r in rows:
    t = unicodedata.normalize('NFC', docs[r['id']]['text'])
    got = set(r['sk']['source_names'])
    hs = list(re.finditer(r'(?m)^###[ \t]*([^\n]*)$', t))
    cand = set()
    for i, m in enumerate(hs):
        h = m.group(1).strip()
        if h.startswith(('검사', '변호인', '피고인', '원고', '피고,', '항소인', '상고인', '피청구', '청구인')) and len(h) < 12:
            seg = t[m.end():hs[i + 1].start() if i + 1 < len(hs) else len(t)]
            if h.startswith('검사') or h.startswith('변호인'):
                for mm in re.finditer(r'(?:변호사|검사|담당변호사|공판검사)\s*([가-힣]{2,4})', seg):
                    cand.add(mm.group(1))
                for line in seg.split('\n'):
                    line = line.strip()
                    if re.fullmatch(r'[가-힣]{2,4}', line): cand.add(line)
    for mm in re.finditer(r'(?:재판장|판사|대법관|부장판사|군판사)\s+(?:대령|중령|소령|대위)?\s*([가-힣]{2,4})(?=\s|$|\()', t):
        cand.add(mm.group(1))
    cand = {c for c in cand if c not in STOP and c not in ('외', '법무', '법인', '변호')}
    for c in cand:
        tot += 1
        if c in got: capt += 1
        else: miss.append((r['id'], c))
print('후보', tot, '잡힘', capt, '못 잡음', len(miss))
print(Counter(len(c) for _, c in miss))
print(miss[:40])
