import sys, json, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from concurrent.futures import ProcessPoolExecutor
def one(t):
    d, f, p = t
    j = json.load(open(p, encoding='utf-8'))
    di = j['dataset_info']; recs = j['data_info']
    keys = collections.Counter(tuple(r.keys()) for r in recs)
    ctype = collections.Counter(type(r['contents']).__name__ for r in recs)
    return d, f, di, len(recs), dict((str(k), v) for k, v in keys.items()), dict(ctype)
def main():
  with ProcessPoolExecutor(48) as ex:
    res = list(ex.map(one, corpus_files(), chunksize=2))
  return res

if __name__ == '__main__':
    res = main()
    di_c = collections.Counter(); keys = collections.Counter(); ct = collections.Counter()
    rows = []
    for d, f, di, n, k, c in res:
        di_c[json.dumps(di, ensure_ascii=False, sort_keys=True)] += 1
        for kk, v in k.items(): keys[kk] += v
        for kk, v in c.items(): ct[kk] += v
        rows.append([d, f, di.get('augmentation_type'), di.get('augmentation_id'), n])
    dump('probe_files.json', rows)
    print(len(res), sum(r[4] for r in rows))
    for k, v in di_c.most_common(40): print(v, k)
    print(keys); print(ct)
