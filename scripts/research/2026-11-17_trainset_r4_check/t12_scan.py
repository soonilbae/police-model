import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter, defaultdict
for name, d in [("admin", "ingest/aihub-admin-qa/926dc93a912f"), ("crim", "ingest/aihub-criminal-qa/6e1e8df4a628")]:
    kinds = Counter(); ids = Counter(); first = None
    grp = defaultdict(list); unres = 0; interp = []
    for p in sorted(glob.glob(f"{REAL}/{d}/records/*.zst")):
        for r in iter_zst(p):
            kinds[(r["kind"], r["source"])] += 1
            tag = r["id"].split(":")[-1]
            m = re.match(r"([A-Z]+_[A-Z]_\d+)_([A-Z]+)_", tag)
            ids[m.group(2) if m else tag[:8]] += 1
            if first is None: first = r
            if re.search(r"_(ID|INTERP|HS)_", r["id"]) or "interp" in json.dumps(r.get("triage"), ensure_ascii=False).lower():
                pass
    print(name, dict(kinds)); print(" id-kinds", ids.most_common(8))
    print(" id example", first["id"], "triage", first.get("triage"), "doc_ref", first.get("doc_ref"))
