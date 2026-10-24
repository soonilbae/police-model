"""정확·근사 중복. 정확 = 공백 정규화 해시(h_ws)·문자만 해시(h_loose). 근사 = 어절 3-gram MinHash 32, 8밴드×4행 LSH 후보 → 서명 일치율 ≥ 0.8.
원본(None)끼리, 그리고 증강 묶음(data_file) 밖의 근사 중복을 셈. 산출 parts/c5_dedup.json"""
import sys, json, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows, load_sigs
import numpy as np, pandas as pd

def lsh_pairs(sig, idx, bands=8, rows=4, thr=0.8, maxbucket=200):
    pairs = set()
    for b in range(bands):
        keys = sig[idx, b*rows:(b+1)*rows]
        kk = keys[:, 0].astype(np.uint64) * np.uint64(1000003) ^ keys[:, 1].astype(np.uint64) * np.uint64(10007) ^ keys[:, 2].astype(np.uint64) * np.uint64(101) ^ keys[:, 3].astype(np.uint64)
        order = np.argsort(kk, kind='stable'); ks = kk[order]
        brk = np.flatnonzero(np.diff(ks)) + 1
        for grp in np.split(order, brk):
            if len(grp) < 2: continue
            g = idx[grp]
            if len(g) > maxbucket: g = g[:maxbucket]
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    pairs.add((g[i], g[j]))
    out = []
    for a, b in pairs:
        s = (sig[a] == sig[b]).mean()
        if s >= thr: out.append((a, b, s))
    return out

if __name__ == '__main__':
    df = load_rows(); sig = load_sigs()
    assert len(df) == len(sig)
    res = {}
    for scope, m in [('all', np.ones(len(df), bool)), ('original', (df.aug_type == 'None').values)]:
        d = df[m]
        res[scope] = {'records': int(len(d)),
                      'exact_ws_dup_records': int(d.h_ws.duplicated().sum()),
                      'exact_loose_dup_records': int(d.h_loose.duplicated().sum()),
                      'exact_ws_dup_eoj': int(d[d.h_ws.duplicated()].n_eoj.sum()),
                      'empty_or_short_lt20eoj': int((d.n_eoj < 20).sum())}
    o = df[df.aug_type == 'None']
    dd = o[o.h_loose.duplicated(keep=False)]
    res['original']['exact_loose_dup_by_inst'] = dd.groupby('inst').size().sort_values(ascending=False).to_dict()
    res['original']['exact_loose_dup_cross_inst_groups'] = int((dd.groupby('h_loose').inst.nunique() > 1).sum())
    # 근사(원본끼리)
    idx = np.flatnonzero((df.aug_type == 'None').values & (df.n_eoj.values >= 20))
    pr = lsh_pairs(sig, idx)
    inst = df.inst.values; dfile = df.data_file.values; split = df.split.values
    near = [(a, b, s) for a, b, s in pr if dfile[a] != dfile[b]]
    # 연결 성분 수 → 근사 중복으로 버릴 레코드 수(성분 크기-1 합)
    parent = {}
    def f(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x]); x = parent[x]
        return x
    for a, b, s in near:
        ra, rb = f(a), f(b)
        if ra != rb: parent[ra] = rb
    comp = collections.Counter(f(x) for x in set([a for a, _, _ in near] + [b for _, b, _ in near]))
    res['original_near'] = {'candidates_ge0.8': len(pr), 'pairs_diff_datafile': len(near),
                            'records_in_clusters': int(sum(comp.values())), 'removable_records': int(sum(v - 1 for v in comp.values())),
                            'cross_inst_pairs': int(sum(1 for a, b, s in near if inst[a] != inst[b])),
                            'cross_split_pairs': int(sum(1 for a, b, s in near if split[a] != split[b])),
                            'by_inst_pair': collections.Counter(f'{inst[a]}|{inst[b]}' if inst[a] <= inst[b] else f'{inst[b]}|{inst[a]}' for a, b, s in near).most_common(25)}
    ex = [(int(a), int(b), float(s)) for a, b, s in near[:0]]
    import random; random.seed(7)
    smp = random.sample(near, min(30, len(near)))
    res['original_near']['examples'] = [{'a': df.iloc[a][['inst', 'title', 'data_file', 'n_eoj']].to_dict(), 'b': df.iloc[b][['inst', 'title', 'data_file', 'n_eoj']].to_dict(), 'sim': round(float(s), 3)} for a, b, s in smp]
    # 증강 묶음이 실제로 근사한가(묶음 안 원본-변형 서명 일치율)
    g = df.reset_index()[['index', 'data_file', 'aug_type']]
    o_idx = g[g.aug_type == 'None'].drop_duplicates('data_file').set_index('data_file')['index']
    v = g[g.aug_type != 'None']
    v = v[v.data_file.isin(o_idx.index)].sample(min(200000, len(v)), random_state=1)
    oi = o_idx.loc[v.data_file].values; vi = v['index'].values
    simv = (sig[oi] == sig[vi]).mean(axis=1)
    res['family_sim'] = {t: {'n': int((v.aug_type == t).sum()), 'median': float(np.median(simv[v.aug_type.values == t])),
                             'p10': float(np.quantile(simv[v.aug_type.values == t], 0.1)), 'p90': float(np.quantile(simv[v.aug_type.values == t], 0.9)),
                             'ge0.8': float((simv[v.aug_type.values == t] >= 0.8).mean())} for t in ['typeA', 'typeB']}
    # 원본 없는 묶음(증강만 있음)
    fam = df.groupby('data_file').aug_type.agg(lambda s: (s == 'None').sum())
    res['families'] = {'n_data_file': int(len(fam)), 'with_original': int((fam >= 1).sum()), 'without_original': int((fam == 0).sum()),
                       'records_without_original': int(df[df.data_file.isin(fam[fam == 0].index)].shape[0]),
                       'without_original_by_inst': df[df.data_file.isin(fam[fam == 0].index)].groupby('inst').size().to_dict()}
    dump('c5_dedup.json', res)
    print(json.dumps({k: v for k, v in res.items()}, ensure_ascii=False, indent=1, default=str)[:6000])
