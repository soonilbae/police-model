"""119 유해질의 라벨 vs 원천 txt 짝 — 자리표시자를 지운 뒤에도 남는 내용 차이 표본(눈 검토용). 읽기 전용."""
import sys, difflib; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
R = ROOT['aihub_national_archives']
PH = re.compile(r'\[[^\]]{1,12}\]'); MK = re.compile(r'[가-힣A-Za-z]*0{2,}[가-힣A-Za-z]*|[가-힣]0(?=[가-힣\s])')
def norm(s): return re.sub(r'\s+', '', MK.sub('', PH.sub('', s)))
def main():
    mem = members(R)
    hl = {os.path.basename(m['path'])[:-5]: m for m in mem if m['kind'] == '라벨' and os.path.basename(m['path'])[:2].isdigit()}
    hs = {os.path.basename(m['path'])[:-4]: m for m in mem if m['kind'] == '원천' and m['path'].endswith('.txt')}
    rows = []
    for st, m in hl.items():
        d = load_json(f'{R}/{m["path"]}')['data'][0]
        lt = d['instruct_text']; s = open(f'{R}/{hs[st]["path"]}', encoding='utf-8-sig').read().strip()
        r2 = difflib.SequenceMatcher(None, norm(lt), norm(s), autojunk=False).ratio()
        rows.append((st, d['labels'][0]['level1_type'], d['labels'][0]['level2_type'], round(r2, 2), lt, s))
    d = Dist(); [d.add(x[3]) for x in rows]
    bins = collections.Counter('동일(자리표시자·마스킹 제외)' if x[3] >= 0.98 else ('작은 차이 0.85~0.98' if x[3] >= 0.85 else ('중간 0.6~0.85' if x[3] >= 0.6 else '크게 다름 <0.6')) for x in rows)
    by_l1 = collections.Counter((x[1], '≥0.85' if x[3] >= 0.85 else '<0.85') for x in rows)
    rnd = random.Random(SEED)
    pool = [x for x in rows if x[3] < 0.85]
    smp = rnd.sample(pool, 30)
    out = {'n': len(rows), 'ratio_after_norm': d.out(), 'bins': dict(bins), 'by_l1': [[list(k), v] for k, v in sorted(by_l1.items())], 'sample30_lt085': smp}
    write_part('x_119_harm_pairs', out)
    print(json.dumps({k: v for k, v in out.items() if k != 'sample30_lt085'}, ensure_ascii=False))
    for x in smp: print(x[1], x[2], x[3], '\n  L:', x[4], '\n  S:', x[5])
if __name__ == '__main__': main()
