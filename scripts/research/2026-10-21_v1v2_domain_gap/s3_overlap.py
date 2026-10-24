"""AI Hub 원천 판례류가 판례 정본(HF, v2 precedent-text)에 이미 있는가 — 본문 조각 대조.
정규화: 공백·'#' 제거. 문서마다 25/50/75% 지점의 40자 조각 3개를 정본 연결 문자열에서 찾는다.
함께: 원천 일련번호가 정본 판례정보일련번호와 같은가(v1 의 ID 겹침 6,333 재검)."""
import zstandard, io, json, glob, re, sys, random, collections, time
from multiprocessing import Pool
BASE = '/DATA/police-model/output/ingest'
SMP = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/samples.jsonl'
OUT = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/overlap.json'
WS = re.compile(r'[\s#]+')
def norm(t): return WS.sub('', t)
t0 = time.time()
parts = []; ids = set(); cases = set()
d = sorted(glob.glob(f'{BASE}/precedent-text/*/'))[0]
for p in sorted(glob.glob(d + 'documents/*.jsonl.zst')):
    with open(p, 'rb') as f:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8'):
            doc = json.loads(line); s = doc['metadata'].get('src') or {}
            ids.add(str(s.get('판례정보일련번호')))
            cases.add(norm(str(s.get('사건번호') or '')))
            parts.append(norm(doc['text']))
BIG = '\x00'.join(parts); del parts
print('canon chars(norm)', len(BIG), 'load s', round(time.time() - t0), file=sys.stderr)
def check(item):
    t = item['n']; L = len(t); hits = 0; tried = 0
    for q in (0.25, 0.5, 0.75):
        a = int(L * q); s = t[a:a + 40]
        if len(s) < 40: continue
        tried += 1
        if s in BIG: hits += 1
    return item['g'], tried, hits, item['sid_in'], item['case_in']
if __name__ == '__main__':
    random.seed(7)
    groups = collections.defaultdict(list)
    for l in open(SMP, encoding='utf-8'):
        r = json.loads(l)
        if r['src'] in ('precedent-text', 'law-text') or r['kind'] == 'lawqa_law': continue
        groups[r['src'] + '/' + r['kind']].append(r)
    items = []
    for g, rs in groups.items():
        for r in random.sample(rs, min(500, len(rs))):
            m = r['meta'] or {}
            sid = m.get('판례일련번호') or m.get('결정례일련번호') or m.get('판례정보일련번호')
            cn = m.get('사건번호') or m.get('file_stem') or ''
            items.append({'g': g, 'n': norm(r['text']), 'sid_in': (str(sid) in ids) if sid else None,
                          'case_in': (norm(str(cn)) in cases) if cn else None})
    with Pool(48) as pool:
        res = pool.map(check, items, chunksize=4)
    agg = collections.defaultdict(collections.Counter)
    for g, tried, hits, sid_in, case_in in res:
        a = agg[g]; a['n'] += 1
        if tried == 0: a['too_short'] += 1; continue
        a['ge1'] += hits >= 1; a['ge2'] += hits >= 2; a['all'] += hits == tried
        if sid_in is not None:
            a['sid_present'] += 1; a['sid_in_canon'] += sid_in
            a['sid_in_and_text_ge2'] += bool(sid_in and hits >= 2)
        if case_in is not None: a['case_present'] += 1; a['case_in_canon'] += case_in
    out = {g: dict(a) for g, a in agg.items()}
    for g, a in out.items(): print(g, a)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('total s', round(time.time() - t0), file=sys.stderr)
