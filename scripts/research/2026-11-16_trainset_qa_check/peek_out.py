"""산출 레코드 첫 n 줄(긴 글 줄임). 인자: 원천 채널 [n]"""
import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src, kind = sys.argv[1], sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 1
def tr(x, m=120):
    if isinstance(x, str): return x[:m]
    if isinstance(x, list): return [tr(v, m) for v in x[:4]]
    if isinstance(x, dict): return {a: tr(b, m) for a, b in x.items()}
    return x
for r in itertools.islice(records(src, kind), n):
    print(json.dumps(tr(r), ensure_ascii=False)[:2500])
