"""원본 레코드의 제목-본문 어긋남: 제목(괄호·[]·_N 접미 제거)의 한글 2-gram 중 본문 전체에 있는 비율. < 0.3 이면 어긋남 후보. 산출 parts/c13_title.json"""
import sys, json, re, collections, random
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from concurrent.futures import ProcessPoolExecutor
def bg(s):
    s = re.sub(r'[^가-힣]', '', s); return {s[i:i+2] for i in range(len(s) - 1)}
def one(t):
    d, f, p = t
    j = json.load(open(p, encoding='utf-8'))
    if j['dataset_info']['augmentation_type'] != 'None': return []
    out = []
    for r in j['data_info']:
        title = re.sub(r'\[[^\]]*\]|\([^)]*\)|_\d+\s*$', '', r.get('data_title') or '')
        B = bg(title)
        if len(B) < 3: out.append((r['data_institution'], None, r['data_file'], r.get('data_title'), '')); continue
        C = r['contents']
        cb = bg(C[:20000])
        out.append((r['data_institution'], len(B & cb) / len(B), r['data_file'], r.get('data_title'), C[:200]))
    return out
if __name__ == '__main__':
    with ProcessPoolExecutor(56) as ex:
        rows = [x for part in ex.map(one, corpus_files()) for x in part]
    by = collections.defaultdict(list)
    for i, s, *_ in rows: by[i].append(s)
    res = {'n': len(rows), 'by_inst': {}}
    for i, v in sorted(by.items()):
        vv = [x for x in v if x is not None]
        res['by_inst'][i] = {'n': len(v), 'short_title': len(v) - len(vv), 'lt0.3': sum(1 for x in vv if x < 0.3), 'lt0.3_pct': round(100 * sum(1 for x in vv if x < 0.3) / max(1, len(vv)), 2)}
    vv = [x for x in rows if x[1] is not None]
    res['lt0.3_total'] = sum(1 for x in vv if x[1] < 0.3); res['scored'] = len(vv)
    rnd = random.Random(3)
    res['examples'] = [{'inst': x[0], 'score': round(x[1], 2), 'title': x[3], 'head': x[4]} for x in rnd.sample([x for x in vv if x[1] < 0.3], 12)]
    dump('c13_title.json', res); print(json.dumps(res, ensure_ascii=False, indent=1))
