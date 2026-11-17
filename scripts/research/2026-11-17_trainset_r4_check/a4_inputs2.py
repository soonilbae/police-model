import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
d = REAL + "/ingest/aihub-019-qa/b4891246465c/records"
for p in sorted(glob.glob(d + "/*.zst")):
    for r in iter_zst(p):
        s = r["metadata"]["src"]
        print({k: (type(v).__name__, (list(v.keys()) if isinstance(v, dict) else None)) for k, v in s.items()})
        print(json.dumps(s["facts"], ensure_ascii=False)[:800])
        print(s["disposalcontent"] if "disposalcontent" in s else "no disposalcontent")
        print([k for k in r.keys()])
        print(r.get("question"), r.get("context"))
        break
    break
u = REAL + "/pbench/id-registry-study-v0/8b1408a33847/units"
for p in sorted(glob.glob(u + "/*.zst"))[:1]:
    for i, r in enumerate(iter_zst(p)):
        if i < 3: print(json.dumps(r, ensure_ascii=False)[:800])
d = REAL + "/prep/aihub-019-clean/1348dd71beb3/documents"
for p in sorted(glob.glob(d + "/*.zst"))[:1]:
    for i, r in enumerate(iter_zst(p)):
        if i < 1: print(json.dumps({k: (v if k != "text" else v[:300]) for k, v in r.items()}, ensure_ascii=False)[:1500])
m = REAL + "/prep/clean-marks/9cb2b5758314/marks"
for p in sorted(glob.glob(m + "/*.zst"))[:1]:
    for i, r in enumerate(iter_zst(p)):
        if i < 2: print(json.dumps(r, ensure_ascii=False)[:500])
