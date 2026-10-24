"""precheck_bytes 를 KCI·DOAJ 원문 PDF 전수에 돌린다 (앞 256 KB·뒤 8 KB 만 읽음, 읽기 전용)."""
import json, os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdf2md_postcheck_rules import precheck_bytes
K = "/DATA/police-model/work/research/2026-10-15_doc_screen/kci"
recs = [json.loads(l) for fn in ("pdf_list.jsonl", "pdf_list_boundary.jsonl") for l in open(f"{K}/{fn}")]
c = Counter(); ex = {}
for r in recs:
    p = r["path"]
    if not os.path.exists(p):
        c["missing"] += 1; continue
    n = os.path.getsize(p)
    with open(p, "rb") as f:
        h = f.read(262144); f.seek(max(0, n - 8192)); t = f.read()
    v = precheck_bytes(h, n, t) or "pass"
    c[v] += 1; ex.setdefault(v, []).append(r["id"])
json.dump({"counts": dict(c), "ids": {k: v[:30] for k, v in ex.items() if k != "pass"}}, sys.stdout, ensure_ascii=False, indent=1)
