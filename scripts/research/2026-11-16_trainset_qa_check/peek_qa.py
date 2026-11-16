"""입력 QA 기록 꼴 보기. 인자: 원천 서브셋 [n]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
QA = {"aihub-115":"2369d81d2adc","aihub-criminal":"6e1e8df4a628","aihub-admin":"926dc93a912f","aihub-civil":"cac3f6bd185b",
      "aihub-mrc016":"4a20afd47c07","aihub-mrc151":"3fb4caa9da08","aihub-news-mrc":"d29454cbd011"}
src, sub = sys.argv[1], sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 1
d = f"{REAL}/ingest/{src}-qa/{QA[src]}/records"
import glob
k = 0
def tr(x, m=300):
    if isinstance(x, str): return x[:m]
    if isinstance(x, list): return [tr(v, m) for v in x[:5]]
    if isinstance(x, dict): return {a: tr(b, m) for a, b in x.items()}
    return x
for p in sorted(glob.glob(d + "/*.zst")):
    for r in iter_jsonl_zst(p):
        if (r.get("metadata") or {}).get("subset") == sub:
            print(json.dumps(tr(r), ensure_ascii=False)); k += 1
            if k >= n: sys.exit()
