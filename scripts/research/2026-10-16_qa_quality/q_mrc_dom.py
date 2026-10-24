"""MRC 문서 도메인(제목·기관) 재집계 — 좁은(경찰·범죄)/넓은(+안전·재난·소방) 규칙과 적중 표본. 사용: q_mrc_dom.py <dir> <key>"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, KEY = sys.argv[1:3]
NARROW = re.compile(r'(경찰|치안|범죄|(?<![우잠운])수사(?!례)|피의자|피해자|112|실종|마약|성폭력|성폭행|성범죄|성희롱|가정폭력|아동학대|스토킹|교통사고|음주운전|교통단속|불법촬영|테러|학교폭력|보이스피싱|전화금융사기|(?<![심감조검])사기(?!업)|폭력|교정시설|검찰|형사|형벌|처벌|공소|불법)')
BROAD = re.compile(NARROW.pattern[:-1] + r'|소방|재난|구급|안전사고|안전관리|교통안전|방재|화재|응급|위기관리|민방위|비상대비|안전점검)')
docs = {}
for fn in sorted(os.listdir(ddir)):
    if not fn.endswith('.json'): continue
    d = load_json(os.path.join(ddir, fn))
    for doc in d.get('data', []):
        nq = sum(len(p.get('qas') or []) for p in doc.get('paragraphs', []))
        t, s = doc.get('doc_title') or '', doc.get('doc_source') or ''
        if doc.get('doc_id') in docs: docs[doc['doc_id']][2] += nq
        else: docs[doc.get('doc_id')] = [t, s, nq]
N = len(docs); Q = sum(v[2] for v in docs.values())
nar = {k: v for k, v in docs.items() if NARROW.search(v[0])}
bro = {k: v for k, v in docs.items() if BROAD.search(v[0])}
agency = {k: v for k, v in docs.items() if re.search(r'(경찰|해양경찰|소방|법무부|검찰)', v[1])}
r = random.Random(SEED)
o = {'docs': N, 'qas': Q,
     'narrow_title_docs': frac(len(nar), N), 'narrow_title_qas': frac(sum(v[2] for v in nar.values()), Q),
     'broad_title_docs': frac(len(bro), N), 'broad_title_qas': frac(sum(v[2] for v in bro.values()), Q),
     'police_justice_fire_agency_docs': frac(len(agency), N), 'agency_top': collections.Counter(v[1] for v in agency.values()).most_common(10),
     'narrow_examples': [v[0] for v in r.sample(list(nar.values()), min(30, len(nar)))],
     'broad_only_examples': [v[0] for v in r.sample([v for k, v in bro.items() if k not in nar], min(15, len(bro) - len(nar)))]}
write_part(f'{KEY}_domain', o); print('done', KEY)
