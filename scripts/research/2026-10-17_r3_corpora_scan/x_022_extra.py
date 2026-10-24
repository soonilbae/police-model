"""022 보충 — 어절 길이 꼬리·마스킹 표지·개인정보 규칙 적중·split 양쪽 같은 지문의 정체. 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
from concurrent.futures import ProcessPoolExecutor
R = ROOT['aihub_summary_report']
def one(row):
    d = load_json(f'{R}/{row["path"]}'); a = d['Meta(Acqusition)']; P = d['Meta(Refine)']['passage']
    m = MASK.findall(P); pc = {k: rx.findall(P)[:3] for k, rx in PII.items() if rx.search(P)}
    return {'path': row['path'], 'split': row['split'], 't': a['doc_type'], 'did': a['doc_id'], 'eoj': eojeol_len(P), 'mask': m[:5], 'pii': pc, 'h': hsha(ws(P)), 'P': P}
def main():
    rows = [r for r in members(R) if r['kind'] == '라벨']
    with ProcessPoolExecutor(48) as ex: res = list(ex.map(one, rows, chunksize=500))
    C = collections.Counter; out = {}
    big = [r for r in res if r['eoj'] > 4.5]
    out['eoj_gt45_by_type'] = top(C(r['t'] for r in big))
    out['eoj_gt45_examples'] = [(r['path'], round(r['eoj'], 2), r['P'][:200]) for r in sorted(big, key=lambda r: -r['eoj'])[:6]]
    mk = C(); [mk.update(set(r['mask'])) for r in res]; out['mask_tokens'] = top(mk, 25)
    out['mask_examples'] = [(r['path'], r['mask'], re.sub(r'\s+', ' ', r['P'])[max(0, r['P'].find(r['mask'][0]) - 60): r['P'].find(r['mask'][0]) + 60]) for r in res if r['mask'] and r['t'] in ('speech', 'news_r')][:8]
    pk = C(); [pk.update(r['pii'].keys()) for r in res]
    out['pii_examples'] = {k: [(r['path'], r['pii'][k]) for r in res if k in r['pii']][:8] for k in pk}
    hs = collections.defaultdict(list)
    for r in res: hs[r['h']].append(r)
    both = [v for v in hs.values() if len({x['split'] for x in v}) > 1]
    out['hash_both'] = len(both); out['hash_both_types'] = top(C(v[0]['t'] for v in both))
    out['hash_both_same_doc'] = sum(1 for v in both if len({x['did'] for x in v}) == 1)
    out['hash_both_examples'] = [[(x['path'], x['split']) for x in v][:3] for v in both[:5]]
    dup = [v for v in hs.values() if len(v) > 1]
    out['dup_groups'] = len(dup); out['dup_types'] = top(C(v[0]['t'] for v in dup)); out['dup_max'] = max(len(v) for v in dup)
    write_part('022_extra', out); print(json.dumps(out, ensure_ascii=False, indent=1)[:6000])
if __name__ == '__main__': main()
