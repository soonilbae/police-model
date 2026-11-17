import sys, os, glob, hashlib, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
out = {}
for r in recs("sft"):
    if r["id"].startswith("disposition_labels:"):
        out[r["meta"]["qa_ref"]["qa_id"]] = r
print(len(out))
ids = sorted(out, key=lambda q: hashlib.sha256(("t4:" + q).encode()).hexdigest())
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
for q in ids[:N]:
    s = inp[q]["metadata"]["src"]
    print("--", q[-40:], "field", s["caseField"], "form", s["disposalform"])
    for x in s["disposalcontent"]:
        print("   |", x.strip().replace("\n", " ")[:160])
    print("   => ", out[q]["messages"][-1]["content"])
