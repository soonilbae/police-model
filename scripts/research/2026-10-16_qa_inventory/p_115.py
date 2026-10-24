"""115 상황별 판례 프로파일. 사용: p_115.py <dataset_dir> <z115.json.prov> <outdir>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, prov_p, outdir = sys.argv[1:4]
prov = load_json(prov_p)
files = sorted(os.listdir(ddir))
def zinfo(fn):
    z = prov.get(fn)
    if not z: return ('?', '?')
    z = z[0]
    b = os.path.basename(z)
    if b.startswith('TL_'): return ('Training', b)
    if b.startswith('VL_'): return ('Validation', b)
    sp = 'Training' if '/Training/' in z else 'Validation' if '/Validation/' in z else 'Sublabel' if 'Sublabel' in z else 'Other' if '/Other/' in z else '?'
    return sp, os.path.basename(z)
sbl = set(f[4:] for f in files if f.startswith('SbL_'))
subs = collections.OrderedDict()
def S(k):
    if k not in subs:
        subs[k] = dict(files=0, schema=Schema(), split=collections.Counter(), zip=collections.Counter(), res=Reservoir(), parse_err=[], keys=collections.Counter())
    return subs[k]
L = S('p115_issue_qa'); L.update(qn=Dist(), qlen=Dist(), ans=collections.Counter(), ans_by_split_zip=collections.Counter(), summ_n=Dist(),
      pass_len=Dist(), ctxt_len=Dist(), jdgmn_len=Dist(), q_eq_jdgmn=0, q_in_jdgmn=0, jeok_so=collections.Counter(), jeok_vs_ans=collections.Counter(),
      courtType=collections.Counter(), cls=collections.Counter(), ref_rules_nonempty=0, ref_case_nonempty=0, sbl_found=0, kw_n=Dist(), dupq=collections.Counter())
O = S('p115_qna_other'); O.update(qlen=Dist(), alen=Dist(), comlen=Dist(), ref_rules_nonempty=0, ref_case_nonempty=0, ref_gen_nonempty=0,
      dupq=collections.Counter(), law_top=collections.Counter(), title_dup=collections.Counter())
P = S('p115_sbl_prec'); P.update(bodylen=Dist(), jeok=0, has_pansi=0, sakun=collections.Counter())
J = S('p115_sbl_adjud'); J.update(bodylen=Dist(), jumun_nonempty=0, yoji_nonempty=0, jaegyeol=collections.Counter())
JS = re.compile(r'\((적극|소극)\)')
for fn in files:
    sp, zp = zinfo(fn)
    p = os.path.join(ddir, fn)
    try: d = load_json(p)
    except Exception as e: (S('p115_unknown'))['parse_err'].append([fn, repr(e)[:100]]); continue
    if fn.startswith('Other_QA_'):
        s = O; s['files'] += 1; s['schema'].add(d); s['split'][sp] += 1; s['zip'][zp] += 1; s['keys'][tuple(d)] += 1
        s['qlen'].add(len(d.get('question') or '')); s['alen'].add(len(d.get('answer') or '')); s['comlen'].add(len(d.get('commentary') or ''))
        for f, c in (('reference_rules', 'ref_rules_nonempty'), ('reference_court_case', 'ref_case_nonempty'), ('reference_general', 'ref_gen_nonempty')):
            if d.get(f): s[c] += 1
        s['dupq'][h8(d.get('question') or '')] += 1
        rr = d.get('reference_rules') or ''
        s['law_top'][re.split(r'\s*제\d', rr)[0].strip()[:30]] += 1
        s['res'].add(lambda: {'_file': fn, '_split': sp, **trunc(d)})
    elif fn.startswith('SbL_'):
        if '판례일련번호' in d:
            s = P; s['files'] += 1; s['schema'].add(d); s['split'][sp] += 1; s['keys'][tuple(d)] += 1
            s['bodylen'].add(len(d.get('판례내용') or '')); s['sakun'][d.get('사건종류명')] += 1
            if d.get('판시사항'): s['has_pansi'] += 1
            if JS.search(d.get('판시사항') or ''): s['jeok'] += 1
        else:
            s = J; s['files'] += 1; s['schema'].add(d); s['split'][sp] += 1; s['keys'][tuple(d)] += 1
            s['bodylen'].add(len(d.get('이유') or '')); s['jaegyeol'][d.get('재결청')] += 1
            if d.get('주문'): s['jumun_nonempty'] += 1
            if d.get('재결요지'): s['yoji_nonempty'] += 1
        s['res'].add(lambda: {'_file': fn, '_split': sp, **trunc(d, 1200)})
    else:
        s = L; s['files'] += 1; s['schema'].add(d); s['split'][sp] += 1; s['zip'][zp] += 1; s['keys'][tuple(d)] += 1
        ji = d.get('jdgmnInfo') or []; s['qn'].add(len(ji))
        jd = d.get('jdgmn') or ''; s['jdgmn_len'].add(len(jd))
        for qa in ji:
            q, a = qa.get('question') or '', qa.get('answer')
            s['qlen'].add(len(q)); s['ans'][a] += 1; s['ans_by_split_zip'][f'{sp}|{zp}|{a}'] += 1; s['dupq'][h8(q)] += 1
            if jd and q.strip() == jd.strip(): s['q_eq_jdgmn'] += 1
            elif jd and q.strip() and q.strip()[:60] in jd: s['q_in_jdgmn'] += 1
            m = JS.search(q)
            if m: s['jeok_so'][m.group(1)] += 1; s['jeok_vs_ans'][f'{m.group(1)}->{a}'] += 1
        sm = d.get('Summary') or []; s['summ_n'].add(len(sm))
        for x in sm: s['pass_len'].add(len(x.get('summ_pass') or '')); s['ctxt_len'].add(len(x.get('summ_contxt') or ''))
        s['kw_n'].add(len(d.get('keyword_tagg') or []))
        info = d.get('info', {}); s['courtType'][info.get('courtType')] += 1
        ci = d.get('Class_info') or {}; s['cls'][f"{ci.get('class_name')}/{ci.get('instance_name')}"] += 1
        ri = d.get('Reference_info') or {}
        if ri.get('reference_rules'): s['ref_rules_nonempty'] += 1
        if ri.get('reference_court_case'): s['ref_case_nonempty'] += 1
        if fn in sbl: s['sbl_found'] += 1
        s['res'].add(lambda: {'_file': fn, '_split': sp, '_zip': zp, '_sbl_pair': ('SbL_' + fn) if fn in sbl else None, **trunc(d)})
out = {'dir': ddir, 'files_total': len(files), 'subs': {}}
samples = {}
for k, s in subs.items():
    o = {}
    for kk, vv in s.items():
        if kk in ('res', 'dupq'): continue
        if isinstance(vv, collections.Counter): o[kk] = top(vv, 40) if kk != 'keys' else [[list(a), b] for a, b in vv.most_common(4)]
        elif hasattr(vv, 'out'): o[kk] = vv.out()
        else: o[kk] = vv
    if 'dupq' in s: o['dup_question_extra'] = sum(v - 1 for v in s['dupq'].values() if v > 1)
    o['records'] = s['files']
    out['subs'][k] = o; samples[k] = s['res'].items
write_part(outdir, 'p115', out, samples)
print('done', {k: v['records'] for k, v in out['subs'].items()})
