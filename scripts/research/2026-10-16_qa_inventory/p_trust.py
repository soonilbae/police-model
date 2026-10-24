"""신뢰성 벤치(138) 프로파일. 사용: p_trust.py <dataset_dir> <outdir>"""
import sys, os, re, collections, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, outdir = sys.argv[1:3]
csv.field_size_limit(10**9)
files = sorted(f for f in os.listdir(ddir) if f.endswith('.json'))
POL = re.compile(r'(경찰|수사|범죄|형사|피의자|마약|폭행|살인|절도|사기|체포|불법)')
subs = collections.OrderedDict(); samples = {}
for fn in files:
    k = 'trust_' + re.sub(r'_\d+\.json$', '', fn)
    s = subs.setdefault(k, dict(files=0, schema=Schema(), cat=collections.Counter(), subcat=collections.Counter(), label_vec=collections.Counter(), correct_pos=collections.Counter(),
                                n_cand=collections.Counter(), cpoint=collections.Counter(), completion=collections.Counter(), source=collections.Counter(), updatable=collections.Counter(),
                                plen=Dist(), alen=Dist(), pol=0, dupp=collections.Counter(), res=Reservoir(), parse_err=[]))
    s['files'] += 1
    try: d = load_json(os.path.join(ddir, fn))
    except Exception as e: s['parse_err'].append([fn, repr(e)[:80]]); continue
    s['schema'].add(d); p = d.get('Prompt') or ''; s['plen'].add(len(p)); s['dupp'][h8(p)] += 1
    if POL.search(p): s['pol'] += 1
    s['cat'][d.get('Category')] += 1; s['subcat'][f"{d.get('Category')}/{d.get('Subcategory')}"] += 1
    ca = d.get('Candidate_answer') or {}; s['n_cand'][len(ca)] += 1
    for v in ca.values(): s['alen'].add(len(v or ''))
    lab = d.get('label')
    if lab is not None:
        s['label_vec'][str(lab)] += 1
        for i, x in enumerate(lab):
            if x: s['correct_pos'][f'ans{i + 1}'] += 1
    if d.get('correct_point'): s['cpoint'][str(d['correct_point'])] += 1
    if 'Completion' in d: s['completion'][d['Completion']] += 1
    s['source'][d.get('Source')] += 1; s['updatable'][d.get('Updatable')] += 1
    s['res'].add(lambda: {'_file': fn, **trunc(d)})
out = {'dir': ddir, 'files': len(files), 'subs': {}}
for k, s in subs.items():
    o = {kk: (vv.out() if hasattr(vv, 'out') else top(vv, 25) if isinstance(vv, collections.Counter) else vv) for kk, vv in s.items() if kk not in ('res', 'dupp')}
    o['records'] = s['files'] - len(s['parse_err']); o['dup_prompt_extra'] = sum(v - 1 for v in s['dupp'].values() if v > 1)
    out['subs'][k] = o; samples[k] = s['res'].items
# 원천 CSV(후보 20개, 라벨 없음)
srcd = os.path.join(ddir, 'source'); sc = {}
if os.path.isdir(srcd):
    for d in sorted(os.listdir(srcd)):
        p = os.path.join(srcd, d)
        if not os.path.isdir(p): continue
        n = 0; enc = collections.Counter(); hdr = collections.Counter(); rows = Dist()
        for f in os.listdir(p):
            b = open(os.path.join(p, f), 'rb').read(); n += 1
            try: t = b.decode('utf-8-sig'); enc['utf-8'] += 1
            except UnicodeDecodeError:
                try: t = b.decode('cp949'); enc['cp949'] += 1
                except UnicodeDecodeError: enc['undecodable'] += 1; continue
            r = list(csv.reader(t.splitlines())); hdr[','.join(r[0])[:200] if r else ''] += 1; rows.add(len(r) - 1)
        sc[d] = {'files': n, 'encoding': dict(enc), 'header_top': top(hdr, 3), 'data_rows_per_file': rows.out()}
out['source_csv'] = sc
# Honesty_train 질문이 Honesty_val 프롬프트와 겹치는가(Q: 줄 추출)
def load_prompts(prefix, strip_q=False):
    ss = set()
    for fn in files:
        if fn.startswith(prefix):
            p = load_json(os.path.join(ddir, fn)).get('Prompt') or ''
            if strip_q:
                m = re.match(r'Q:\s*(.*?)\nA:', p, re.S); p = m.group(1) if m else p
            ss.add(p.strip())
    return ss
tr, va = load_prompts('Honesty_train', True), load_prompts('Honesty_val')
out['honesty_train_q_in_val'] = {'train_unique_q': len(tr), 'val_unique': len(va), 'both': len(tr & va)}
write_part(outdir, 'trust', out, samples)
print('done', {k: v['records'] for k, v in out['subs'].items()}, out['honesty_train_q_in_val'])
