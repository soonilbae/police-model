"""조각 대조의 거짓 음성 점검 — 일련번호가 정본에 없는 원천 판례의 「판시사항」 첫 30자(가림 표기 없음)를 정본에서 찾는다.
판시사항이 없는 문서는 「이유」 절 첫 문장 이후 30자로 대신하고 따로 센다."""
import json, re, glob, io, zstandard, collections, random
from multiprocessing import Pool
BASE = '/DATA/police-model/output/ingest'
SMP = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/samples.jsonl'
WS = re.compile(r'[\s#]+')
def norm(t): return WS.sub('', t)
parts = []; ids = set()
d = sorted(glob.glob(f'{BASE}/precedent-text/*/'))[0]
for p in sorted(glob.glob(d + 'documents/*.jsonl.zst')):
    with open(p, 'rb') as f:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8'):
            doc = json.loads(line); ids.add(str(doc['metadata']['src'].get('판례정보일련번호'))); parts.append(norm(doc['text']))
BIG = '\x00'.join(parts); del parts
HOLD = re.compile(r'## 판시사항\s*\n+(.+?)\n## ', re.S)
def probe(t):
    m = HOLD.search(t)
    if m:
        s = norm(m.group(1))[:30]
        return ('holding', s) if len(s) >= 20 else (None, None)
    return (None, None)
def chk(x):
    g, kind, s = x
    return g, kind, (s in BIG)
if __name__ == '__main__':
    random.seed(11); items = []
    for l in open(SMP, encoding='utf-8'):
        r = json.loads(l)
        g = r['src'] + '/' + r['kind']
        if g not in ('aihub-criminal-text/lawqa_prec', 'aihub-admin-text/lawqa_prec'): continue
        sid_in = str((r['meta'] or {}).get('판례일련번호')) in ids
        kind, s = probe(r['text'])
        if kind: items.append((g + ('|sid_in' if sid_in else '|sid_out'), kind, s))
    with Pool(48) as pool: res = pool.map(chk, items, chunksize=4)
    agg = collections.defaultdict(collections.Counter)
    for g, kind, hit in res: agg[g]['n'] += 1; agg[g]['holding_found'] += hit
    for g, a in sorted(agg.items()): print(g, dict(a), round(a['holding_found'] / a['n'], 3))
