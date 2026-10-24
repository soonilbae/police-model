"""114 법률 지식기반 관계 프로파일(트리플 라벨). 사용: p_114.py <dataset_dir> <z114.json.prov> <outdir>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, prov_p, outdir = sys.argv[1:4]
prov = load_json(prov_p)
files = sorted(f for f in os.listdir(ddir) if f.endswith('.json'))
def grp(f):
    m = re.search(r'_(de|se|dc)_', f)
    return ('SbL_' if f.startswith('SbL_') else 'Other_' if f.startswith('Other_') else '') + (m.group(1) if m else 'meta')
subs = collections.OrderedDict()
for fn in files:
    g = grp(fn); k = 'p114_' + g.lower()
    s = subs.setdefault(k, dict(files=0, schema=Schema(), split=collections.Counter(), triples=Dist(), entities=Dist(), pred=collections.Counter(),
                                doctype=collections.Counter(), category=collections.Counter(), textlen=Dist(), res=Reservoir(), parse_err=[]))
    s['files'] += 1
    z = prov.get(fn, ['?'])[0]; sp = 'Training' if '/Training/' in z else 'Validation' if '/Validation/' in z else 'Sublabel' if 'Sublabel' in z else 'Other' if '/Other/' in z else '?'
    s['split'][sp] += 1
    try: d = load_json(os.path.join(ddir, fn))
    except Exception as e: s['parse_err'].append([fn, repr(e)[:80]]); continue
    s['schema'].add(d)
    if 'text' in d and len(d) == 1: s['textlen'].add(len(d['text']))
    tr = d.get('Triple') or []; s['triples'].add(len(tr)); s['entities'].add(len(d.get('Entities') or []))
    for t in tr[:200]: s['pred'][t.get('Predicate')] += 1
    info = d.get('info') or {}; s['doctype'][info.get('DocType')] += 1
    s['category'][((info.get('Precedent') or {}).get('PrecedentCategory'))] += 1
    s['res'].add(lambda: {'_file': fn, '_split': sp, **trunc(d, 600)})
out = {'dir': ddir, 'files_total': len(files), 'subs': {}}; samples = {}
for k, s in subs.items():
    o = {kk: (vv.out() if hasattr(vv, 'out') else top(vv, 20) if isinstance(vv, collections.Counter) else vv) for kk, vv in s.items() if kk != 'res'}
    o['records'] = s['files']; out['subs'][k] = o
samples['p114_triples'] = subs.get('p114_de', subs[next(iter(subs))])['res'].items
write_part(outdir, 'p114', out, samples)
print('done', {k: (v['records'], v['split']) for k, v in out['subs'].items()})
