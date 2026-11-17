import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
d = REAL + "/ingest/aihub-019-qa/b4891246465c/records"
n = 0
for p in sorted(glob.glob(d + "/*.zst")):
    for r in iter_zst(p):
        n += 1
        if n <= 2:
            print(json.dumps(r, ensure_ascii=False)[:3500])
print(n)
# prep documents
for p in sorted(glob.glob(REAL + "/prep/aihub-019-clean/1348dd71beb3/documents/*"))[:5]:
    print(p, os.path.getsize(p))
for p in sorted(glob.glob(REAL + "/prep/aihub-019-clean/1348dd71beb3/attributes/*"))[:5]:
    print(p, os.path.getsize(p))
for p in sorted(glob.glob(REAL + "/prep/clean-marks/9cb2b5758314/marks/*"))[:5]:
    print(p, os.path.getsize(p))
print(open(REAL + "/prep/clean-marks/9cb2b5758314/marks.json").read()[:1500])
print(open(REAL + "/pbench/id-registry-study-v0/8b1408a33847/registry.json").read()[:1500])
print(os.listdir(REAL + "/pbench/id-registry-study-v0/8b1408a33847/units"))
