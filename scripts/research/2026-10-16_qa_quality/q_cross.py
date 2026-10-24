"""원천 사이 겹침: 형사·행정 판결 QA/SUM ↔ 115 쟁점 ↔ 판례 정본(hf_joonhok) ↔ 019.
사용: q_cross.py <hs_dir> <hj_dir> <p115_dir> <hf_data_dir> <p019_dir> <split_hs.json> <split_hj.json> <z115.prov>"""
import sys, os, re, collections, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
import pyarrow.parquet as pq
hs, hj, p115, hfd, p019, shs, shj, z115 = sys.argv[1:9]
def ncase(s):
    """사건번호 정규화: 공백·하이픈 제거, 앞의 (지원) 괄호 제거, 쉼표로 여러 개면 목록."""
    out = []
    for x in re.split(r'[,，]', s or ''):
        x = re.sub(r'^\([^)]*\)', '', re.sub(r'[\s\-]', '', x))
        m = re.search(r'(\d{2,4}[가-힣]{1,4}\d+)', x)
        if m: out.append(m.group(1))
    return out
# 판례 정본
hf_serial, hf_case = set(), collections.Counter(); hf_case_type = {}
for f in sorted(glob.glob(os.path.join(hfd, '*.parquet'))):
    t = pq.read_table(f, columns=['판례정보일련번호', '사건번호', '사건종류명']).to_pylist()
    for r in t:
        hf_serial.add(str(r['판례정보일련번호']))
        for c in ncase(r['사건번호']): hf_case[c] += 1; hf_case_type[c] = r['사건종류명']
o = {'hf_records_serial': len(hf_serial), 'hf_distinct_case_no': len(hf_case)}
# 115 쟁점
prov = load_json(z115)
c115 = {}
for fn in os.listdir(p115):
    if fn.startswith(('SbL_', 'Other_')) or not fn.endswith('.json'): continue
    z = os.path.basename((prov.get(fn) or ['?'])[0]); sp = 'Training' if z.startswith('TL_') else 'Validation' if z.startswith('VL_') else '?'
    cl = re.sub(r'^(TL|VL)_\d+\.', '', z).replace('.zip', '')
    for c in ncase(fn[:-5]): c115[c] = (sp, cl)
o['p115_case_no'] = len(c115)
# 형사·행정 판결 QA/SUM
def load_ll(d, smap_p, pref):
    smap = load_json(smap_p); out = collections.defaultdict(list)
    for fn in os.listdir(d):
        m = re.match(rf'^{pref}_P_(\d+)_(QA|SUM)_\d+\.json$', fn)
        if not m: continue
        j = load_json(os.path.join(d, fn)); info = j.get('info', {})
        out[m.group(2)].append(dict(serial=m.group(1), cases=ncase(info.get('caseNum')), split=smap.get(fn, ['?'])[0], court=info.get('courtName')))
    return out
for name, d, sm, pref in (('hs', hs, shs, 'HS'), ('hj', hj, shj, 'HJ')):
    L = load_ll(d, sm, pref)
    for task, R in L.items():
        k = f'{name}_prec_{task.lower()}'
        docs = {r['serial']: r for r in R}
        x = {'records': len(R), 'docs': len(docs)}
        x['docs_serial_in_hf'] = frac(sum(1 for s in docs if s in hf_serial), len(docs))
        x['docs_caseno_in_hf'] = frac(sum(1 for r in docs.values() if any(c in hf_case for c in r['cases'])), len(docs))
        x['docs_caseno_in_115'] = frac(sum(1 for r in docs.values() if any(c in c115 for c in r['cases'])), len(docs))
        x['records_caseno_in_115'] = frac(sum(1 for r in R if any(c in c115 for c in r['cases'])), len(R))
        # 위험 조합: 115 VL(평가 후보) 사건이 이 원천의 학습 쪽에 있음
        x['docs_in_115_validation'] = sum(1 for r in docs.values() if any(c115.get(c, ('',))[0] == 'Validation' for c in r['cases']))
        x['docs_in_115_criminal'] = sum(1 for r in docs.values() if any(c115.get(c, ('', ''))[1].startswith('형사') for c in r['cases']))
        x['triangle_hf_and_115'] = sum(1 for r in docs.values() if any(c in c115 for c in r['cases']) and (r['serial'] in hf_serial or any(c in hf_case for c in r['cases'])))
        x['court_top_overlap_115'] = collections.Counter(r['court'] for r in docs.values() if any(c in c115 for c in r['cases'])).most_common(5)
        o[k] = x
# 115 → 판례 정본
o['p115_in_hf'] = frac(sum(1 for c in c115 if c in hf_case), len(c115))
crim = [c for c, v in c115.items() if v[1].startswith('형사')]
o['p115_criminal_in_hf'] = frac(sum(1 for c in crim if c in hf_case), len(crim))
vl_crim = [c for c, v in c115.items() if v[1].startswith('형사') and v[0] == 'Validation']
o['p115_VL_criminal_in_hf'] = frac(sum(1 for c in vl_crim if c in hf_case), len(vl_crim))
# 019 판결 → 판례 정본 / 115
c019 = []
for fn in os.listdir(p019):
    if fn.endswith('.json') and '_가공' not in fn: c019 += [(c, fn) for c in ncase(fn[:-5])][:1]
o['p019_in_hf'] = frac(sum(1 for c, _ in c019 if c in hf_case), len(c019))
o['p019_in_115'] = frac(sum(1 for c, _ in c019 if c in c115), len(c019))
write_part('cross', o); print('done')
