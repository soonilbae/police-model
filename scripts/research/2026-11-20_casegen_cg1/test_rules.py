import json, re, sys, unicodedata
from collections import Counter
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
# 1
hit = []
for r in rows:
    f = unicodedata.normalize('NFC', sec(docs[r['id']]['text'], '범죄사실'))
    if R.by_reference_any(f): hit.append(r['id'])
print('by_reference_any 적중', len(hit), hit)
# 2
d = 0
for r in rows:
    f = unicodedata.normalize('NFC', sec(docs[r['id']]['text'], '범죄사실'))
    new = sorted(R.amounts2(f)); old = sorted(r['sk']['fact_amounts'])
    if new != old:
        d += 1; print('금액 차이', r['id'], 'new-old', sorted(set(new) - set(old)), 'old-new', sorted(set(old) - set(new)))
print('금액 집합 달라진 자리', d)
# 4
for r in rows:
    t = unicodedata.normalize('NFC', docs[r['id']]['text'])
    sk = r['sk']
    if '형법|제35조' not in sk['articles'] and not sk['repeat'] and '누범' not in t: continue
    cands = R.repeat_candidates(sec(t, '범죄사실'))
    if sk['repeat'] or cands:
        print(r['id'], 'tool', sk['repeat'] and sk['repeat']['prior_end'], '| 새 규칙 후보', [c[1] for c in cands])
# 5
n = 0
for r in rows:
    app = unicodedata.normalize('NFC', sec(docs[r['id']]['text'], '법령의적용'))
    cit = R.old_cited_articles(app)
    keys = {f'{a}|{b}' for a, b in cit}
    if bool(r['sk']['old_law']) != bool(keys) or (keys and not set(r['sk']['old_law']) <= keys):
        n += 1
print('구법 표지 범위 다른 자리', n, '(구 인용 조만 표지하면 형법 제347조·제355조 등 6자리의 표지가 사라짐)')
# 6
texts = {i: unicodedata.normalize('NFC', x['text']) for i, x in docs.items()}
drop = Counter(); kept_geo = []
geo = re.compile(r'(도|시|군|구|동|읍|면|리|로|길)$')
for r in rows:
    for t in r['sk']['source_tokens']:
        if re.search(r'\d', t): continue
        df = sum(1 for x in texts.values() if re.search(r'(?<![가-힣])' + re.escape(t), x))
        g = R.is_generic_token(t, df - 1, len(texts) - 1)
        if g:
            drop['dropped'] += 1
            if geo.search(t) or t.endswith(('법원', '경찰서', '검찰청', '대학교')) or re.fullmatch(r'(서울|부산|대구|인천|광주|대전|울산|세종).*', t):
                kept_geo.append(t)
        else:
            drop['kept'] += 1
print('토큰(사건번호 제외) 거름', dict(drop), '지명·기관인데 잘못 빠진 것', sorted(set(kept_geo))[:20])
