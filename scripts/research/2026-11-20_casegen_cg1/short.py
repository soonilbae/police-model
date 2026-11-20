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
SHORT = '서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주|충청북도|충청남도|전라북도|전라남도|경상북도|경상남도|경기도|강원도|제주도'
P = re.compile(r'(?<![가-힣])(' + SHORT + r')(?![가-힣]*(?:법원|검찰|경찰|대학|은행|지방|고등|중앙|지검|지법|고법))(?=[\s,.)\]]|시|도|에|의|로|까지|내|지역|특별|광역|및|와|과|에서|이)')
miss = Counter(); docs_hit = 0; docs_unc = 0; ex = []
for r in rows:
    sk = r['sk']
    f = unicodedata.normalize('NFC', facts_of(docs[r['id']]['text']))
    found = {m.group(1) for m in P.finditer(f)}
    if found:
        docs_hit += 1
        toks = set(sk['source_tokens'])
        # 토큰 가운데 접두로 덮이는 것: 토큰이 '서울특별시' 이면 '서울' 단독을 K2 가 못 잡음
        unc = {x for x in found if x not in toks}
        if unc:
            docs_unc += 1
            for x in unc: miss[x] += 1
            if len(ex) < 8: ex.append((r['id'], sorted(unc), sk['region']))
print('범죄사실에 광역 약칭·전체 이름이 나오는 자리', docs_hit, '그 가운데 토큰으로 안 덮인 자리', docs_unc)
print(miss.most_common())
for e in ex: print(e)
# 시·군·구 이름(표에 없는 것?) — 범죄사실 안 'OO시' 'OO군' 'OO구' 낱말 중 토큰에 없는 것
C = Counter(); dd = Counter()
for r in rows:
    sk = r['sk']
    f = unicodedata.normalize('NFC', facts_of(docs[r['id']]['text']))
    toks = set(sk['source_tokens'])
    for m in re.finditer(r'(?<![가-힣○])([가-힣]{2,4}(?:시|군))(?![가-힣])', f):
        w = m.group(1)
        if w in toks: continue
        if w.endswith(('개시', '착시', '시작', '고시', '지시', '표시', '공시', '게시', '제시', '명시', '묵시', '입시', '표시', '예시', '의시', '이시', '재시', '개군')): continue
        C[w] += 1; dd[w] = dd[w] + 0
print('토큰 밖 ~시/~군 낱말 상위', C.most_common(60))
