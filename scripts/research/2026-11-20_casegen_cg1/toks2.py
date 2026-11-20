import json, re, unicodedata
from collections import Counter, defaultdict
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
docs = json.load(open(W + 'docs.json'))
texts = {i: unicodedata.normalize('NFC', d['text']) for i, d in docs.items()}
toks = defaultdict(set)
for r in rows:
    for t in r['sk']['source_tokens']:
        toks[t].add(r['id'])
geo = re.compile(r'(도|시|군|구|동|읍|면|리|로|길|광역시|특별시)$')
res = []
for t, ids in toks.items():
    if re.search(r'\d', t) or geo.search(t):
        continue
    pat = re.compile(r'(?<![가-힣])' + re.escape(t))
    df = sum(1 for i, x in texts.items() if pat.search(x))
    res.append((df, t, len(ids)))
res.sort(reverse=True)
print(res[:50])
generic = {'간에', '건설', '공금', '등에', '본사', '인수', '산업', '제공', '으로', '장으로', '사이에', '하여금', '상호간', '근로자', '해고자', '주식에', '정비품', '감사보고서', '견적서', '경리담당인', '공동명의로', '과장인', '기업가치', '등기부등본', '동업자였던', '변경등기', '본사에', '부사장으로서', '상임이사', '예수금현황', '이사회의장', '자금차입', '자산관리팀', '주식등변동상황명세서', '주식지분비율확인', '차입금에', '택시운전기사로서', '홈페이지에', '현장창고에', '광고대행', '감정평가법인', '개발촉진지구', '울주군으로', '요양병원', '전문병원', '대학병원', '한방병원', '동물병원', '노인요양병원', '저축은행', '상호저축은행', '결제은행', '경영지원', '관리지원', '금전지원', '업무지원', '운영지원', '자금지원', '생활안정지원'}
gen_inv = {t for t in toks if t in generic or re.search(r'내역$|용역$|징역$|번역$|무역$|노역$', t)}
docs_with = {i for t in gen_inv for i in toks[t]}
print('일반 낱말 의심 토큰 종류', len(gen_inv), '전체 토큰 종류', len(toks), '그 토큰을 가진 자리', len(docs_with))
hi = [(df, t) for df, t, n in res if t in gen_inv and df >= 10]
print('다른 문서에도 10곳 이상', hi)
json.dump(sorted(gen_inv), open(W + 'generic_tokens.json', 'w'), ensure_ascii=False)
