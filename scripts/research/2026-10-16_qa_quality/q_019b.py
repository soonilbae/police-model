"""019 보조: 청구취지(rqestObjet)=주문 누출 비율, 형사 '파기 후 자판' 꼴의 코드 분포. 사용: q_019b.py <dir>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
d = sys.argv[1]; R = []
for fn in os.listdir(d):
    if not fn.endswith('.json') or '_가공' in fn: continue
    j = load_json(os.path.join(d, fn))
    if 'disposal' not in j: continue
    dc = ' '.join(j['disposal'].get('disposalcontent') or []); rq = ' '.join((j.get('mentionedItems') or {}).get('rqestObjet') or [])
    R.append((j['info'].get('caseField'), j['disposal'].get('disposalform'), dc, rq, j['info'].get('trailField')))
o = {}
for cf in ('1', '2', '3'):
    S = [r for r in R if r[0] == cf]
    eq = sum(1 for r in S if norm_q(r[2]) and norm_q(r[2]) == norm_q(r[3]))
    cont = sum(1 for r in S if norm_q(r[2]) and len(norm_q(r[2])) > 10 and (norm_q(r[2]) in norm_q(r[3]) or norm_q(r[3]) and norm_q(r[3]) in norm_q(r[2]) and len(norm_q(r[3])) > 10))
    o[f'caseField{cf}_request_eq_disposal'] = frac(eq, len(S)); o[f'caseField{cf}_request_overlaps_disposal'] = frac(cont, len(S))
crim = [r for r in R if r[0] == '2']
pat = collections.defaultdict(collections.Counter)
for cf, code, dc, rq, tf in crim:
    k = ('파기' if '파기' in dc else '원심유지') + '|' + ('집유' if re.search(r'집행(을)?\s?유예', dc) else '징역' if '징역' in dc else '벌금' if '벌금' in dc else '선고유예' if re.search('선고(를)?\s?유예', dc) else '무죄' if '무죄' in dc else '기각' if '기각' in dc else '기타')
    pat[k][code] += 1
o['criminal_pattern_x_code'] = {k: dict(v) for k, v in sorted(pat.items())}
o['trailField_x_code_criminal'] = {tf: dict(collections.Counter(r[1] for r in crim if r[4] == tf)) for tf in ('1', '2')}
write_part('p019b', o); print(json.dumps(o, ensure_ascii=False, indent=0))
