"""우리 정본(법령·판례·행정규칙)과 121 말뭉치의 겹침. 산출 parts/c6_canon.json
- 판례: 본문 안 사건번호(정규식) 와 위키문헌 제목 사건번호를 hf_joonhok 사건번호 집합과 대조, 일치 표본 200 의 본문 10자 shingle 포함률
- 법령: 위키문헌 제목에서 법령명 추출(괄호 공포번호 제거) → lawcorpus/data/raw 법령명_한글 대조
- 행정규칙: 제목 → admrul 행정규칙명 대조"""
import sys, json, re, glob, collections, random
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows
import pyarrow.parquet as pq

def case_set():
    m = {}
    for f in sorted(glob.glob('/DATA/police-model/corpus/lawcorpus/hf_joonhok/data/train-*.parquet')):
        t = pq.read_table(f, columns=['사건번호', '판례정보일련번호', '법원명', '사건종류명']).to_pylist()
        for r in t:
            for c in re.split(r'[,\s]+', r['사건번호'] or ''):
                c = c.strip()
                if c: m.setdefault(c, r)
    return m

def law_names():
    s = set()
    for f in glob.glob('/DATA/police-model/corpus/lawcorpus/data/raw/*.json'):
        try:
            s.add(json.load(open(f, encoding='utf-8'))['법령']['기본정보']['법령명_한글'].replace(' ', ''))
        except Exception:
            pass
    return s

def admrul_names():
    s = set()
    for f in glob.glob('/DATA/police-model/corpus/lawcorpus/admrul/raw/*.json'):
        try:
            s.add(json.load(open(f, encoding='utf-8'))['AdmRulService']['행정규칙기본정보']['행정규칙명'].replace(' ', ''))
        except Exception:
            pass
    return s

TITLE_CASE = re.compile(r'^\s*((?:19|20)?\d{2}(?:도|노|고합|고단|다|나|가합|가단|두|누|구합|헌마|헌바|헌가|후|허|모|재도|재다)\d{1,6})\s*$')

if __name__ == '__main__':
    df = load_rows()
    cs = case_set(); ln = law_names(); an = admrul_names()
    res = {'canon': {'case_numbers': len(cs), 'law_names': len(ln), 'admrul_names': len(an)}}
    o = df[df.aug_type == 'None']
    # 1) 본문 안 사건번호(모든 레코드, 원본/증강 구분)
    rows = df[df.n_case > 0]
    hit = rows.cases.map(lambda s: [c for c in s.split(';') if c in cs])
    rows = rows.assign(hit=hit.map(len))
    res['body_case'] = {'records_with_case_pattern': int(len(rows)), 'records_with_canon_case': int((rows.hit > 0).sum()),
                        'orig_records_with_canon_case': int(((rows.hit > 0) & (rows.aug_type == 'None')).sum()),
                        'by_inst_orig': rows[(rows.hit > 0) & (rows.aug_type == 'None')].groupby('inst').size().to_dict(),
                        'distinct_canon_cases_cited': len({c for l in hit for c in l})}
    # 2) 위키문헌 제목 = 사건번호
    w = df[df.inst == '위키문헌'].copy()
    w['tcase'] = w.title.str.extract(TITLE_CASE)[0]
    wc = w[w.tcase.notna()]
    wc = wc.assign(in_canon=wc.tcase.isin(cs))
    res['wikisource_court'] = {'records': int(len(wc)), 'orig_records': int((wc.aug_type == 'None').sum()),
                               'distinct_cases': int(wc.tcase.nunique()), 'distinct_in_canon': int(wc[wc.in_canon].tcase.nunique()),
                               'records_in_canon': int(wc.in_canon.sum()), 'eoj_all': int(wc.n_eoj.sum()), 'eoj_orig': int(wc[wc.aug_type == 'None'].n_eoj.sum()),
                               'court_kind_in_canon': collections.Counter(cs[c]['법원명'] for c in wc[wc.in_canon].tcase.unique()).most_common(5),
                               'case_kind_in_canon': collections.Counter(cs[c]['사건종류명'] for c in wc[wc.in_canon].tcase.unique()).most_common(6),
                               'by_aug': wc.groupby('aug_type').size().to_dict()}
    # 3) 위키문헌 법령·행정규칙 제목
    def lawname(t):
        t = re.sub(r'\s*\((?:대한민국,?\s*)?[^()]*제\s*[\d\-]+\s*호[^()]*\)\s*$', '', t).strip()
        t = re.sub(r'\s*\(대한민국\)\s*$', '', t).strip()
        return t.replace(' ', '')
    w['lname'] = w.title.map(lawname)
    w['in_law'] = w.lname.isin(ln); w['in_admrul'] = w.lname.isin(an)
    res['wikisource_law'] = {'records_in_law_names': int(w.in_law.sum()), 'orig_in_law_names': int((w.in_law & (w.aug_type == 'None')).sum()),
                             'distinct_laws': int(w[w.in_law].lname.nunique()), 'eoj_all': int(w[w.in_law].n_eoj.sum()),
                             'records_in_admrul_names': int(w.in_admrul.sum()), 'orig_in_admrul': int((w.in_admrul & (w.aug_type == 'None')).sum()),
                             'distinct_admrul': int(w[w.in_admrul].lname.nunique()),
                             'police_laws_present': sorted(set(w[w.lname.str.contains('경찰|형사소송|도로교통|집회및시위|총포|범죄수사|성폭력|가정폭력|아동학대|마약', regex=True) & (w.in_law | w.in_admrul)].lname))[:40],
                             'examples_law': w[w.in_law & (w.aug_type == 'None')].title.sample(10, random_state=1).tolist() if (w.in_law & (w.aug_type == 'None')).sum() >= 10 else []}
    # 4) 판례 본문 겹침 표본: 위키문헌 원본 사건 문서 vs 정본 전문
    smp = wc[(wc.in_canon) & (wc.aug_type == 'None')].sample(min(200, int(((wc.in_canon) & (wc.aug_type == 'None')).sum())), random_state=1)
    want = dict(zip(smp.data_file, smp.tcase))
    texts = {}
    for rf, g in smp.groupby('rowfile'):
        d, f = rf.split('__')
        for r in json.load(open(f'{ROOT}/{d}/{f}.json', encoding='utf-8'))['data_info']:
            if r['data_file'] in want: texts[r['data_file']] = r['contents']
    ids = {cs[c]['판례정보일련번호'] for c in want.values()}
    full = {}
    for f in sorted(glob.glob('/DATA/police-model/corpus/lawcorpus/hf_joonhok/data/train-*.parquet')):
        for r in pq.read_table(f, columns=['판례정보일련번호', '전문']).to_pylist():
            if r['판례정보일련번호'] in ids: full[r['판례정보일련번호']] = r['전문'] or ''
    def sh(s, k=10):
        s = re.sub(r'\s+', '', s); return {s[i:i+k] for i in range(0, max(0, len(s) - k + 1))}
    cont = []
    for dfl, c in want.items():
        a = texts.get(dfl, ''); b = full.get(cs[c]['판례정보일련번호'], '')
        A = sh(a); B = sh(b)
        if A and B: cont.append(len(A & B) / len(A))
    cont.sort()
    res['wikisource_court_text_overlap'] = {'n': len(cont), 'median_containment_in_canon': cont[len(cont) // 2] if cont else None,
                                            'ge0.5': sum(1 for x in cont if x >= .5), 'lt0.2': sum(1 for x in cont if x < .2)}
    dump('c6_canon.json', res)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
