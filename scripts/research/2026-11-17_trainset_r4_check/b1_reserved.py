"""B1 독립 재계산: 보존 목록 aihub_019 기록 단위 대 산출 qa_ref.qa_id"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
res = {}
for name, d in [("v0", "pbench/id-registry-study-v0/8b1408a33847"), ("v01", "pbench/id-registry-v01/a2c512702d56")]:
    c = Counter(); ids = {"record": set(), "doc": set(), "item": set()}
    for p in sorted(glob.glob(f"{REAL}/{d}/units/*.zst")):
        for r in iter_zst(p):
            if r.get("source") in ("aihub_019", "aihub_criminal", "aihub_admin"):
                c[(r["source"], r["kind"], r["reason"], r["train_policy"])] += 1
                ids[r["kind"] if r["kind"] in ids else "item"].add(r["unit_id"])
    print(name, dict(c))
    res[name] = ids
    for k, v in ids.items():
        print(" ", name, k, len(v), list(v)[:2])
# 산출 qa_id
for run in ["sft", "rl"]:
    qa = Counter(); byt = {}
    docs = set()
    for r in recs(run):
        t = r["id"].split(":")[0]
        qa[t] += 1
        byt.setdefault(t, set()).add(r["meta"]["qa_ref"]["qa_id"])
        docs.add(r["meta"]["source_doc_id"])
    print(run, dict(qa))
    for v in ("v0", "v01"):
        recids = res[v]["record"]
        for t, s in byt.items():
            # 단위 ID 형식 추정: unit_id 가 'rec:'+qa_id 또는 qa_id
            hit = {u for u in recids if (u in s) or (u.split(":", 1)[-1] in s)}
            print("  ", run, v, t, "records", len(s), "hit by unit_id", len(hit))
        print("  ", run, v, "doc-unit hit", len({u for u in res[v]["doc"] if u.split(":",1)[-1] in docs or u in docs}))
