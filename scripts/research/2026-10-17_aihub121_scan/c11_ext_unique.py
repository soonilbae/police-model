"""외부데이터 고유(정확 중복 제거) 문서·글자·어절. 산출 parts/c11_ext_unique.json"""
import sys, os, json, hashlib
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from concurrent.futures import ProcessPoolExecutor
EXT = f'{ROOT}/Other/외부데이터'
def one(p):
    return [(hashlib.blake2b(x['text'].encode('utf-8', 'replace'), digest_size=8).hexdigest(), len(x['text']), x.get('nw') or 0) for x in json.load(open(p, encoding='utf-8'))]
if __name__ == '__main__':
    res = {}
    for sub in ['peS2o', 'project_gutenberg']:
        files = sorted(f'{EXT}/{sub}/{f}' for f in os.listdir(f'{EXT}/{sub}'))
        with ProcessPoolExecutor(32) as ex:
            rows = [x for part in ex.map(one, files) for x in part]
        seen = {}
        for h, c, w in rows: seen.setdefault(h, (c, w))
        res[sub] = {'records': len(rows), 'unique': len(seen), 'chars_unique': sum(c for c, w in seen.values()), 'nw_unique': sum(w for c, w in seen.values()),
                    'chars_all': sum(c for _, c, _ in rows)}
    dump('c11_ext_unique.json', res); print(res)
