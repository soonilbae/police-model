"""019 판결서·약관 프로파일. 사용: p_019.py <dataset_dir> <z019.json.prov> <outdir>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, prov_p, outdir = sys.argv[1:4]
prov = load_json(prov_p)
files = sorted(f for f in os.listdir(ddir) if f.endswith('.json'))
srcx = {}
for d in ('TS_1.판결문', 'VS_1.판결문', 'TS_2.약관', 'VS_2.약관'):
    p = os.path.join(ddir, 'source', d)
    if os.path.isdir(p):
        for f in os.listdir(p): srcx.setdefault(f[:-4], []).append(d)
def zsp(fn):
    z = prov.get(fn, ['?'])[0]
    return 'Training' if '1.Training' in z else 'Validation' if '2.Validation' in z else '?'
subs = collections.OrderedDict()
def S(k):
    if k not in subs: subs[k] = dict(files=0, schema=Schema(), split=collections.Counter(), res=Reservoir(), parse_err=[], keys=collections.Counter(), src_found=0, src_split_x=collections.Counter())
    return subs[k]
J = S('p019_judgment'); J.update(caseField=collections.Counter(), caseField_by_split=collections.Counter(), detailField=collections.Counter(), trailField=collections.Counter(),
      disposalform=collections.Counter(), disposalform_crim=collections.Counter(), law_n=Dist(), prec_n=Dist(), textlen=Dist(), sec_nonempty=collections.Counter(), xml_len=Dist())
T = S('p019_terms'); T.update(clauseField=collections.Counter(), dvAntageous=collections.Counter(), unfavorableProvision=collections.Counter(), ftcCnclsns=collections.Counter(),
      art_len=Dist(), basis_n=Dist(), law_n=Dist(), cross=collections.Counter())
def strlen(o):
    if isinstance(o, str): return len(o)
    if isinstance(o, list): return sum(strlen(x) for x in o)
    if isinstance(o, dict): return sum(strlen(v) for v in o.values())
    return 0
for fn in files:
    sp = zsp(fn); stem = fn[:-5]
    try: d = load_json(os.path.join(ddir, fn))
    except Exception as e: S('p019_unknown')['parse_err'].append([fn, repr(e)[:100]]); continue
    if 'info' in d:
        s = J; s['files'] += 1; s['schema'].add(d); s['split'][sp] += 1; s['keys'][tuple(d)] += 1
        info = d['info']; cf = info.get('caseField'); s['caseField'][cf] += 1; s['caseField_by_split'][f'{sp}|{cf}'] += 1
        s['detailField'][f"{cf}/{info.get('detailField')}"] += 1; s['trailField'][info.get('trailField')] += 1
        df = (d.get('disposal') or {}).get('disposalform'); s['disposalform'][df] += 1
        if cf == '2': s['disposalform_crim'][f'{df}|' + ' '.join((d.get('disposal') or {}).get('disposalcontent') or [])[:30]] += 1
        s['law_n'].add(len(info.get('relateLaword') or [])); s['prec_n'].add(len(info.get('qotatPrcdnt') or []))
        s['textlen'].add(strlen({k: v for k, v in d.items() if k != 'info'}))
        for sec in ('mentionedItems', 'assrs', 'facts', 'dcss', 'close'):
            if strlen(d.get(sec)): s['sec_nonempty'][sec] += 1
    else:
        s = T; s['files'] += 1; s['schema'].add(d); s['split'][sp] += 1; s['keys'][tuple(d)] += 1
        for c in ('clauseField', 'dvAntageous', 'unfavorableProvision', 'ftcCnclsns'): s[c][d.get(c)] += 1
        s['cross'][f"dvAntageous={d.get('dvAntageous')}|unfavorable={d.get('unfavorableProvision')}|ftc={d.get('ftcCnclsns')}"] += 1
        s['art_len'].add(strlen(d.get('clauseArticle'))); s['basis_n'].add(len(d.get('illdcssBasiss') or [])); s['law_n'].add(len(d.get('relateLaword') or []))
    if stem in srcx:
        s['src_found'] += 1; s['src_split_x'][f"label={sp}|src={'/'.join(srcx[stem])}"] += 1
    s['res'].add(lambda: {'_file': fn, '_split': sp, '_src_xml': srcx.get(stem), **trunc(d, 1200)})
out = {'dir': ddir, 'files_total': len(files), 'subs': {}}
samples = {}
for k, s in subs.items():
    o = {}
    for kk, vv in s.items():
        if kk == 'res': continue
        if isinstance(vv, collections.Counter): o[kk] = top(vv, 40) if kk != 'keys' else [[list(a), b] for a, b in vv.most_common(4)]
        elif hasattr(vv, 'out'): o[kk] = vv.out()
        else: o[kk] = vv
    o['records'] = s['files']; out['subs'][k] = o; samples[k] = s['res'].items
write_part(outdir, 'p019', out, samples)
print('done', {k: v['records'] for k, v in out['subs'].items()})
