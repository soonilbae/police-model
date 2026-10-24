"""115 보조 점검: summ_pass·summ_contxt 의 SbL 근사 일치(문자 4-gram), 참조조문 첫 법령 재집계, 부정형 질문 표본. 사용: q_115b.py <dataset_dir> <z115.prov>"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, prov_p = sys.argv[1:3]
prov = load_json(prov_p)
files = [f for f in sorted(os.listdir(ddir)) if not f.startswith(('SbL_', 'Other_'))]
r = random.Random(SEED); S = r.sample(files, 600)
c4p, c4c, kinds = [], [], collections.Counter(); ex = []
for fn in S:
    d = load_json(os.path.join(ddir, fn)); p = os.path.join(ddir, 'SbL_' + fn)
    if not os.path.exists(p): continue
    s = load_json(p)
    T = '\n'.join(str(s.get(k) or '') for k in (('판시사항', '판결요지', '참조조문', '참조판례', '판례내용') if '판례일련번호' in s else ('재결요지', '주문', '청구취지', '이유')))
    sm = (d.get('Summary') or [{}])[0]
    a = char4_overlap(sm.get('summ_pass') or '', T); b = char4_overlap(sm.get('summ_contxt') or '', T)
    c4p.append(a); c4c.append(b)
    if a is not None and a < 0.6 and len(ex) < 4: ex.append({'file': fn, 'summ_pass': (sm.get('summ_pass') or '')[:300], 'c4': round(a, 3)})
o = {'sample_cases': len(c4p), 'summ_pass_char4_in_sbl': dist(c4p), 'summ_pass_char4_ge_0.9': frac(ge(c4p, 0.9), len(c4p)), 'summ_pass_char4_lt_0.6': frac(sum(1 for x in c4p if x is not None and x < 0.6), len(c4p)),
     'summ_contxt_char4_in_sbl': dist(c4c), 'summ_contxt_char4_ge_0.9': frac(ge(c4c, 0.9), len(c4c)), 'low_examples': ex}
rl = collections.Counter(); n = 0; crim_core = 0
for fn in files:
    d = load_json(os.path.join(ddir, fn)); rr = ((d.get('Reference_info') or {}).get('reference_rules') or '')
    if not rr: continue
    n += 1
    names = set()
    for part in re.split(r'\[\d+\]|,|/|;', rr):
        part = re.sub(r'^\s*(구|舊)\s*', '', part.strip())
        m = re.match(r'([^\d(]+?)\s*(제\s?\d|\(|$)', part)
        if m and m.group(1).strip(): names.add(re.sub(r'\s', '', m.group(1).strip()))
    for x in names: rl[x] += 1
    if any(is_core_police_law(x) for x in names): crim_core += 1
o['ref_rules_cases'] = n; o['ref_rules_law_top'] = rl.most_common(30); o['cases_citing_core_police_law'] = frac(crim_core, n)
# 부정형 질문 표본
neg = []
for fn in files:
    d = load_json(os.path.join(ddir, fn))
    for qa in d.get('jdgmnInfo') or []:
        q = qa.get('question') or ''
        if re.search(r'(않|아니|없|못)[가-힣]{0,6}\?*\s*$', q): neg.append({'file': fn, 'q': q, 'a': qa.get('answer'), 'jdgmn': (d.get('jdgmn') or '')[:250]})
o['negated_examples'] = random.Random(SEED).sample(neg, 12)
write_part('p115b', o); print('done')
