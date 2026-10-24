"""AI Hub RLHF 프로파일. 사용: p_rlhf.py <dataset_dir> <outdir>"""
import sys, os, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, outdir = sys.argv[1:3]
RAWSPLIT = {'SFTdata.json': 'Training', 'PPOdata.json': 'Training', 'RMdata.json': 'Training', 'RMlabel.json': 'Validation', 'SFTlabel.json': 'Validation'}  # raw-data 디렉터리 기준(㉠ 2026-10-16 find)
out = {'dir': ddir, 'subs': {}, 'id_overlap': {}}; samples = {}; ids = {}; qs = {}
for fn in sorted(os.listdir(ddir)):
    d = load_json(os.path.join(ddir, fn)); recs = d.get('data_info') or []
    k = 'rlhf_' + fn[:-5]
    s = dict(file=fn, raw_split=RAWSPLIT.get(fn), dataset_info=d.get('dataset_info'), records=len(recs), schema=Schema(), qtype=collections.Counter(), cat=collections.Counter(),
             qlen=Dist(), alen=Dist(), qcount=Dist(), rank_by_pos=collections.Counter(), rank_sets=collections.Counter(), len_by_rank=collections.defaultdict(Dist), dupq=0)
    seen = collections.Counter()
    for r in recs:
        s['schema'].add(r); s['qtype'][r.get('question_type')] += 1; c = r.get('data_category') or {}; s['cat'][f"{c.get('main')}/{c.get('middle')}"] += 1
        s['qlen'].add(len(r.get('question') or '')); s['qcount'].add(r.get('question_count')); seen[r.get('question')] += 1
        if isinstance(r.get('answer'), dict): s['alen'].add(len(r['answer'].get('contents') or ''))
        rk = []
        for i in range(1, 6):
            a = r.get(f'answer0{i}')
            if isinstance(a, dict):
                s['alen'].add(len(a.get('contents') or ''))
                if 'ranking' in a: s['rank_by_pos'][f'answer0{i}=rank{a["ranking"]}'] += 1; rk.append(a['ranking']); s['len_by_rank'][a['ranking']].add(len(a.get('contents') or ''))
        if rk: s['rank_sets'][tuple(rk)] += 1
    s['dupq'] = sum(v - 1 for v in seen.values() if v > 1)
    ids[fn] = set(r.get('data_id') for r in recs); qs[fn] = set(r.get('question') for r in recs)
    o = {kk: (vv.out() if hasattr(vv, 'out') else top(vv, 30) if isinstance(vv, collections.Counter) else vv) for kk, vv in s.items() if kk not in ('rank_sets', 'len_by_rank')}
    o['rank_sets'] = [[list(a), b] for a, b in s['rank_sets'].most_common(10)]
    o['len_by_rank'] = {kk: vv.out() for kk, vv in sorted(s['len_by_rank'].items())}
    out['subs'][k] = o
    rr = random.Random(SEED); samples[k] = [dict({'_file': fn}, **trunc(x, 1500)) for x in rr.sample(recs, min(5, len(recs)))]
fs = sorted(ids)
for i, a in enumerate(fs):
    for b in fs[i + 1:]:
        out['id_overlap'][f'{a}&{b}'] = {'data_id': len(ids[a] & ids[b]), 'question': len(qs[a] & qs[b])}
write_part(outdir, 'rlhf', out, samples)
print('done', {k: v['records'] for k, v in out['subs'].items()}, out['id_overlap'])
