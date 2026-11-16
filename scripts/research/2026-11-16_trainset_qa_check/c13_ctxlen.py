"""13. 지문 글자 수 분포(지시학습 줄) — 원천·과제별 최대·p99·긴 것 수. 가장 긴 줄과 그 문서."""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
for src in SRCS[2:]:
    by = collections.defaultdict(list); top = []
    for r in records(src, "sft"):
        ch = r["meta"]["context"]["chars"]; t = r["task_name"] + (":mcq" if r["id"].endswith(":mcq") else "")
        by[t].append(ch)
        top.append((ch, r["id"], r["meta"]["context"].get("doc_id")))
    top.sort(reverse=True)
    for t, v in sorted(by.items()):
        v.sort(); n = len(v)
        print(f"{src:15} {t:26} n={n:7} p50={v[n//2]:7} p99={v[int(n*.99)]:8} max={v[-1]:8} >32k={sum(x>32000 for x in v):6} >100k={sum(x>100000 for x in v):5} 0자={sum(x==0 for x in v)}")
    print("   가장 긴 3:", top[:3])
m = json.loads(open("/tmp/ts-real4/measures-aihub_criminal.json").read())
print("criminal measures context", m["trainset.context"])
