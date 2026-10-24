"""형사법·행정법 라벨: 같은 원문(문서 id)의 레코드가 split 을 건너는가, QA·SUM 이 같은 문서를 공유하는가. 사용: x_docsplit.py <split_map.json> <outdir> <tag>"""
import sys, os, re, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json
smap = load_json(sys.argv[1]); outdir, tag = sys.argv[2], sys.argv[3]
pat = re.compile(r'^(HS|HJ)_([BPKH])_(\d+)_(QA|SUM)_(\d+)\.json$')
doc = collections.defaultdict(lambda: collections.defaultdict(set))
for fn, (sp, z) in smap.items():
    m = pat.match(fn)
    if m: doc[(m.group(2), m.group(3))][m.group(4)].add(sp)
res = collections.Counter()
for (k, did), t in doc.items():
    allsp = set().union(*t.values())
    res[f'{k}|docs'] += 1
    if len(allsp) > 1: res[f'{k}|docs_spanning_train_and_val'] += 1
    if 'QA' in t and 'SUM' in t: res[f'{k}|docs_with_QA_and_SUM'] += 1
    if len(t.get('QA', ())) > 1: res[f'{k}|docs_QA_in_both_splits'] += 1
out = dict(sorted(res.items())); print(tag, out)
json.dump(out, open(os.path.join(outdir, 'parts', f'docsplit_{tag}.json'), 'w'), ensure_ascii=False, indent=1)
