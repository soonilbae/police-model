"""Other/외부데이터(peS2o·project_gutenberg) 전수 집계. 산출 parts/c10_external.json, tok_input/ext_*.txt(토큰 표본)"""
import sys, os, json, re, collections, random, hashlib
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from concurrent.futures import ProcessPoolExecutor
EXT = f'{ROOT}/Other/외부데이터'
LANG = re.compile(r'^Language:\s*(.+)$', re.M)
def one(p):
    j = json.load(open(p, encoding='utf-8'))
    c = collections.Counter(); src = collections.Counter(); ver = collections.Counter(); ds = collections.Counter(); lang = collections.Counter()
    yr = collections.Counter(); mkeys = collections.Counter(); ids = []; hs = []
    nw = 0; ch = 0; ascii_low = 0; pg_header = 0; pg_license = 0; nw_eq = 0
    rnd = random.Random(os.path.basename(p)); smp = []
    for x in j:
        t = x.get('text') or ''
        ds[x.get('dataset')] += 1
        m = x.get('metadata') or x.get('meta') or {}
        mkeys[','.join(sorted(m.keys())) + ('|metadata' if 'metadata' in x else '|meta')] += 1
        src[m.get('source')] += 1; ver[m.get('version')] += 1
        if m.get('created'): yr[str(m['created'])[:4]] += 1
        ids.append(str(m.get('id'))); hs.append(hashlib.blake2b(t.encode('utf-8', 'replace'), digest_size=8).hexdigest())
        nw += x.get('nw') or 0; ch += len(t)
        if x.get('nw') == len(t.split()): nw_eq += 1
        s = t[:5000]
        if s and sum(1 for k in s if ord(k) < 128) / len(s) < 0.9: ascii_low += 1
        if 'Project Gutenberg' in t[:3000]: pg_header += 1
        if 'Project Gutenberg License' in t or 'PROJECT GUTENBERG LICENSE' in t: pg_license += 1
        lm = LANG.search(t[:5000]);
        if lm: lang[lm.group(1).strip()[:20]] += 1
        if rnd.random() < (0.003 if 'peS2o' in p else 0.03): smp.append(t[:20000])
    return dict(file=os.path.basename(p), n=len(j), nw=nw, chars=ch, nw_eq=nw_eq, ascii_low=ascii_low, pg_header=pg_header, pg_license=pg_license,
                ds=dict(ds), src=dict(src), ver=dict(ver), yr=dict(yr), lang=dict(lang), mkeys=dict(mkeys), ids=ids, hs=hs, smp=smp,
                bytes=os.path.getsize(p))
if __name__ == '__main__':
    res = {}
    os.makedirs(f'{OUT}/tok_input', exist_ok=True)
    for sub in ['peS2o', 'project_gutenberg']:
        files = sorted(f'{EXT}/{sub}/{f}' for f in os.listdir(f'{EXT}/{sub}'))
        with ProcessPoolExecutor(32) as ex:
            rs = list(ex.map(one, files))
        agg = collections.defaultdict(collections.Counter); tot = collections.Counter()
        ids = []; hs = []; smp = []
        for r in rs:
            for k in ['n', 'nw', 'chars', 'nw_eq', 'ascii_low', 'pg_header', 'pg_license', 'bytes']: tot[k] += r[k]
            for k in ['ds', 'src', 'ver', 'yr', 'lang', 'mkeys']: agg[k].update(r[k])
            ids += r['ids']; hs += r['hs']; smp += r['smp']
        tot = dict(tot)
        tot.update({k: dict(v.most_common(15)) for k, v in agg.items()})
        tot['files'] = len(rs); tot['dup_ids'] = len(ids) - len(set(ids)); tot['dup_text'] = len(hs) - len(set(hs))
        tot['empty_files'] = [r['file'] for r in rs if r['n'] == 0]
        tot['per_file_n_min_max'] = [min(r['n'] for r in rs), max(r['n'] for r in rs)]
        res[sub] = tot
        with open(f'{OUT}/tok_input/ext_{sub}.txt', 'w', encoding='utf-8') as fo:
            fo.write('\x1e'.join(smp[:600]))
    dump('c10_external.json', res)
    print(json.dumps(res, ensure_ascii=False, indent=1))
