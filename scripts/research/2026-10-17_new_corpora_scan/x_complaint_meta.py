"""민원 원천의 메타(consulting_date·client_gender·client_age·consulting_category)가 같은 상담의 라벨 중 적어도 하나에 같은 값으로 있나."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool
import p_complaint as P
F = ['consulting_date', 'client_gender', 'client_age', 'consulting_category', 'consulting_turns', 'consulting_length']

def rd(args):
    path, org, kind = args
    return [(org, str(r.get('source_id')), kind, {f: str(r.get(f) if r.get(f) is not None else '').strip() for f in F}) for r in load_json(path)]

def main():
    out = {}
    for which in ('civil', 'public'):
        KEY, ROOT = P.CFG[which]
        args = [(f'{ROOT}/{r["path"]}', P.org_of(r['zip'])[0], r['kind']) for r in members(ROOT)]
        with Pool(64) as p: R = [x for o in p.map(rd, args, chunksize=64) for x in o]
        lab = collections.defaultdict(lambda: collections.defaultdict(set))
        for org, sid, kind, m in R:
            if kind == '라벨':
                for f, v in m.items(): lab[(org, sid)][f].add(v)
        c = collections.Counter()
        for org, sid, kind, m in R:
            if kind != '원천': continue
            for f, v in m.items():
                if not v: c[f'{f}:원천 빈값'] += 1
                elif v in lab[(org, sid)][f]: c[f'{f}:라벨에 같은 값'] += 1
                else: c[f'{f}:라벨에 없음/다름'] += 1
        out[KEY] = dict(sorted(c.items()))
    json.dump(out, open(f'{OUT}/parts/complaint_meta.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
