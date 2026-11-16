"""보존 목록 단위 적재 도우미 + 꼴 통계"""
import sys, os, glob, collections, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
REG = f"{REAL}/pbench/id-registry-study-v0/8b1408a33847/units"
def units():
    for p in sorted(glob.glob(REG + "/*.zst")):
        yield from iter_jsonl_zst(p)
if __name__ == "__main__":
    c = collections.Counter(); first = {}
    for u in units():
        k = (u.get("kind"), u.get("policy") or u.get("exclude_policy"), bool(u.get("item_key")), (u.get("source") or u.get("src") or "")[:20])
        c[k] += 1; first.setdefault(k, u)
    for k, v in sorted(c.items(), key=str): print(k, v)
    for k, u in list(first.items())[:4]: print(json.dumps(u, ensure_ascii=False)[:500])
