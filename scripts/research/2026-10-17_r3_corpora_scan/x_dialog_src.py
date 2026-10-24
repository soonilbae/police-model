"""045/046 원천 TSV 대조 보충 — 큰 차이·라벨에 없는 행·깨진 행·reference_date 차이·라벨에만 있는 발화의 정체. 읽기 전용.
사용: x_dialog_src.py knowledge|empathy"""
import sys, difflib; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
import importlib.util as iu
sp = iu.spec_from_file_location('pd', '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan/p_dialog.py')
MODE = sys.argv[1]; sys.argv = [sys.argv[0], MODE]
pd = iu.module_from_spec(sp); sp.loader.exec_module(pd)
R = pd.R; TEXTCOL = pd.TEXTCOL
def one(row):
    p = f'{R}/{row["path"]}'; L = load_json(p); U = L['utterances']
    d = row['path'].split('/')[0]
    s = f'{R}/{"source/TS_" if row["split"] == "Training" else "source/VS_"}{d[3:]}/{os.path.basename(p)[:-5]}.tsv'
    raw = open(s, encoding='utf-8', newline='').read()
    hdr, rows, bad = pd.tsv_rows(s)
    lu = {str(u['utterance_id']).split('.')[-1]: u for u in U}
    o = {'path': row['path'], 'big': [], 'nolabel': [], 'bad': [], 'rdate': collections.Counter(), 'labelonly': [], 'idmis': None, 'big_by_role': collections.Counter(),
         'mid_len_delta': []}
    if bad:
        for ln in raw.split('\n')[1:]:
            if ln and len(ln.rstrip('\r').split('\t')) != len(hdr): o['bad'].append(ln[:200])
    ids = {r['id'] for r in rows}
    if ids != {L['info']['id']}: o['idmis'] = (L['info']['id'], sorted(ids)[:3])
    seen = set()
    for r in rows:
        k = r['utterance_id']; seen.add(k); u = lu.get(k)
        if u is None: o['nolabel'].append((k, r.get(TEXTCOL, '')[:150])); continue
        a, b = u.get('text') or '', r.get(TEXTCOL, '')
        x = pd.rel(a, b)
        if x in ('중간 수정(0.6~0.9)', '크게 다름(<0.6)'):
            o['big_by_role'][(x, u.get('role'))] += 1
            o['mid_len_delta'].append(len(a) - len(b))
            if x == '크게 다름(<0.6)': o['big'].append((k, u.get('role'), b[:200], a[:200]))
        if MODE == 'knowledge':
            rd = r.get('reference_date') or ''; ld = u.get('reference_date') or ''
            if rd.replace('/', '-') != ld:
                kind = ('원천 빈칸' if not rd else ('원천 엑셀일련번호' if re.fullmatch(r'\d{5}', rd) else '원천 날짜')) + ' / ' + ('라벨 null' if not ld else ('라벨 엑셀일련번호' if re.fullmatch(r'\d{5}', str(ld)) else '라벨 날짜'))
                o['rdate'][kind] += 1
                if len(o.setdefault('rdate_ex', [])) < 2: o['rdate_ex'].append((rd, ld))
    for k in set(lu) - seen: o['labelonly'].append((k, lu[k].get('role'), (lu[k].get('text') or '')[:120]))
    return o
def main():
    from concurrent.futures import ProcessPoolExecutor
    rows = [r for r in members(R) if r['kind'] == '라벨']
    with ProcessPoolExecutor(48) as ex: res = list(ex.map(one, rows, chunksize=100))
    C = collections.Counter; out = {}
    out['big_n'] = sum(len(r['big']) for r in res); out['big_examples'] = [x for r in res for x in r['big']][:12]
    bb = C(); [bb.update(r['big_by_role']) for r in res]; out['mid_big_by_role'] = [[list(k), v] for k, v in bb.items()]
    d = Dist(); [d.add(x) for r in res for x in r['mid_len_delta']]; out['mid_big_len_delta_label_minus_src'] = d.out()
    out['nolabel_n'] = sum(len(r['nolabel']) for r in res); out['nolabel_examples'] = [x for r in res for x in r['nolabel']][:10]
    out['bad_rows'] = [x for r in res for x in r['bad']][:6]; out['bad_files'] = sum(1 for r in res if r['bad'])
    out['idmis'] = [(r['path'], r['idmis']) for r in res if r['idmis']]
    rd = C(); [rd.update(r['rdate']) for r in res]; out['rdate'] = dict(rd); out['rdate_ex'] = [x for r in res for x in r.get('rdate_ex', [])][:8]
    out['labelonly_n'] = sum(len(r['labelonly']) for r in res); out['labelonly_files'] = sum(1 for r in res if r['labelonly'])
    out['labelonly_examples'] = [(r['path'], r['labelonly'][:2]) for r in res if r['labelonly']][:6]
    write_part(f'x_src_{MODE}', out); print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:8000])
if __name__ == '__main__': main()
