"""019 판결서 라벨 품질(전수 9,000). 사용: q_019.py <dataset_dir> <z019.json.prov>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, prov_p = sys.argv[1:3]
prov = load_json(prov_p)
def sp_of(fn):
    z = prov.get(fn)
    if not z: return '?'
    b = os.path.basename(z[0]); return 'Training' if b.startswith('TL') or '/Training/' in z[0] else 'Validation' if b.startswith('VL') or '/Validation/' in z[0] else '?'
WS = re.compile(r'\s+')
def nows(s): return WS.sub('', s or '')
KW = [('기각', r'기각'), ('파기', r'파기'), ('취소', r'취소'), ('징역', r'징역'), ('벌금', r'벌금'), ('금고', r'금고'), ('무죄', r'무죄'), ('면소', r'면소'), ('공소기각', r'공소를\s?기각'),
      ('집행유예', r'집행(을)?\s?유예'), ('각하', r'각하'), ('지급하라', r'지급하라'), ('선고유예', r'선고(를)?\s?유예'), ('환송', r'환송')]
R = []
for fn in sorted(os.listdir(ddir)):
    if not fn.endswith('.json') or '_가공' in fn: continue
    d = load_json(os.path.join(ddir, fn))
    if 'disposal' not in d: continue
    info = d.get('info', {}); disp = d.get('disposal', {})
    body_in = '\n'.join(sum([(d.get('facts') or {}).get('bsisFacts') or [], (d.get('assrs') or {}).get('acusrAssrs') or [], (d.get('assrs') or {}).get('dedatAssrs') or [],
                             (d.get('dcss') or {}).get('courtDcss') or []], []))
    close = '\n'.join((d.get('close') or {}).get('cnclsns') or [])
    dc = '\n'.join(disp.get('disposalcontent') or [])
    R.append(dict(fn=fn, split=sp_of(fn), cf=info.get('caseField'), df=info.get('detailField'), tf=info.get('trailField'), nm=info.get('caseNm'), court=info.get('courtNm'),
                  laws=info.get('relateLaword') or [], form=disp.get('disposalform'), dc=dc, close=close, body=body_in, req='\n'.join((d.get('mentionedItems') or {}).get('rqestObjet') or [])))
o = {'records': len(R)}
o['caseField'] = collections.Counter(r['cf'] for r in R).most_common()
o['detailField_by_caseField'] = {cf: collections.Counter(r['df'] for r in R if r['cf'] == cf).most_common() for cf in ('1', '2', '3')}
o['trailField'] = collections.Counter(r['tf'] for r in R).most_common()
o['disposalform'] = collections.Counter(r['form'] for r in R).most_common()
o['disposalform_majority_pct'] = round(100 * collections.Counter(r['form'] for r in R).most_common(1)[0][1] / len(R), 1)
o['disposalform_by_caseField'] = {cf: collections.Counter(r['form'] for r in R if r['cf'] == cf).most_common() for cf in ('1', '2', '3')}
crim = [r for r in R if r['cf'] == '2']
o['criminal_disposalform_majority_pct'] = round(100 * collections.Counter(r['form'] for r in crim).most_common(1)[0][1] / len(crim), 1)
# 코드별 주문 키워드 — 라벨 일관성
kw = {}
for code in sorted(set(r['form'] for r in R), key=lambda x: int(x) if (x or '').isdigit() else 99):
    rs = [r for r in R if r['form'] == code]; c = collections.Counter()
    for r in rs:
        for name, pat in KW:
            if re.search(pat, r['dc']): c[name] += 1
    kw[code] = {'n': len(rs), 'kw': c.most_common(8), 'caseField': collections.Counter(r['cf'] for r in rs).most_common()}
o['disposalform_keywords'] = kw
# 형사(2) 에서 코드 ↔ 주문 키워드 교차(징역·벌금·기각)
o['criminal_code_vs_kw'] = {code: {'n': v['n']} for code, v in kw.items()}
cx = collections.defaultdict(collections.Counter)
for r in crim:
    k = 'appeal_dismiss' if re.search(r'(항소|상고)를?\s?(모두\s?)?기각', r['dc']) else 'jingyeok' if '징역' in r['dc'] else 'beolgeum' if '벌금' in r['dc'] else 'mujoe' if '무죄' in r['dc'] else 'other'
    cx[r['form']][k] += 1
o['criminal_code_x_disposal_text'] = {k: dict(v) for k, v in cx.items()}
# 누출: 주문 문구가 입력(사실·주장·판단) 또는 결론(close)에 그대로
o['disposalcontent_eq_close'] = frac(sum(1 for r in R if nows(r['dc']) and nows(r['dc']) == nows(r['close'])), len(R))
o['disposal_sentence_in_body'] = frac(sum(1 for r in R if r['dc'] and any(len(nows(x)) > 15 and nows(x) in nows(r['body']) for x in r['dc'].split('\n'))), len(R))
o['body_has_jumun_word'] = frac(sum(1 for r in R if re.search(r'(주문과 같이|주문과같이|원고의 청구를 기각|항소를 기각|상고를 기각)', r['body'])), len(R))
# 관련 법조 근거성: relateLaword 의 조문번호가 본문(사실·주장·판단)에 있나
tot = ok = 0; recs_all = 0
for r in R:
    if not r['laws']: continue
    B = nows(r['body']); allok = True
    for l in r['laws']:
        a = ART.findall(l)
        if not a: continue
        tot += 1
        if re.sub(r'\s', '', a[0]) in B: ok += 1
        else: allok = False
    recs_all += allok
o['relateLaword_article_in_body'] = frac(ok, tot); o['records_all_relateLaword_in_body'] = frac(recs_all, sum(1 for r in R if r['laws']))
o['relateLaword_n'] = dist([len(r['laws']) for r in R]); o['relateLaword_empty'] = frac(sum(1 for r in R if not r['laws']), len(R))
o['body_len'] = dist([len(r['body']) for r in R]); o['body_empty'] = sum(1 for r in R if not r['body'].strip())
o['criminal_caseNm_top'] = collections.Counter(r['nm'] for r in crim).most_common(25)
pol = [r for r in crim if POLICE_KW.search(r['nm'] or '')]
o['criminal_police_kw_caseNm'] = frac(len(pol), len(crim))
o['masked_placeholder_body'] = frac(sum(1 for r in R if re.search(r'(00|○○|OOO)', r['body'])), len(R))
o['split'] = collections.Counter(r['split'] for r in R).most_common()
S = strat_sample(R, key=lambda r: (r['split'], r['cf']), k=500)
flagged = [r for r in R if r['cf'] == '2' and r['form'] not in ('6', '9', '10')] + [r for r in crim if r['form'] == '10' and '징역' in r['dc'] and not re.search('기각', r['dc'])]
rv = []
for pick, r in pick_review(S, flagged):
    rv.append({'source': 'p019_judgment', 'pick': pick, 'file': r['fn'], 'split': r['split'], 'meta': {'caseField': r['cf'], 'detailField': r['df'], 'trailField': r['tf'], 'caseNm': r['nm'], 'court': r['court'], 'relateLaword': r['laws']},
               'label_disposalform': r['form'], 'disposalcontent': cut(r['dc'], 500), 'request': cut(r['req'], 300), 'body_head': cut(r['body'], 600)})
write_review('p019_judgment', rv)
write_part('p019', o); print('done', len(R))
