"""문서 id ↔ metadata.src 재계산, raw_file_id·raw_sha256 ↔ parent raw_files, render 값 전수. 실행: cd /tmp && python3 -I id_ref_check.py <output/ingest>"""
import sys, glob, io, json, os
from collections import Counter
import zstandard
ING = sys.argv[1]
PICK = dict(x.split("=") for x in os.environ.get("INGEST_PICK", "").split(",") if x)  # 예: law-raw=70e142620dc2,...
def rd(p):
    for f in sorted(glob.glob(p)):
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f, "rb")), encoding="utf-8"): yield json.loads(ln)
for s in ("law", "precedent", "admrul"):
    raw = {r["id"]: r["sha256"] for r in rd(f"{ING}/{s}-raw/{PICK.get(s + '-raw', '*')}/index/*.zst")}
    c = Counter(); bad = []
    for d in rd(f"{ING}/{s}-text/{PICK.get(s + '-text', '*')}/documents/*.zst"):
        m = d["metadata"]; src = m["src"]; k = m["doc_kind"]
        if s == "law":
            base = f"law:{src['법령키']}"
            exp = base if k == "law_main" else base + ":addenda" if k == "law_addenda" else f"{base}:annex:{src['별표구분']}:{src['별표키']}"
        elif s == "precedent": exp = f"prec:{src['판례정보일련번호']}"
        else:
            base = f"admrul:{src['행정규칙일련번호']}"
            exp = base if k == "admrul_main" else base + ":addenda" if k == "admrul_addenda" else f"{base}:annex:{src['별표구분']}:{src['별표키']}"
        if d["id"] == exp: c["id_ok"] += 1
        elif d["id"].rsplit(":", 1)[0] == exp and d["id"].rsplit(":", 1)[1].isdigit(): c["id_suffix"] += 1
        else: c["id_bad"] += 1; bad.append((d["id"], exp))
        c["ref_ok" if raw.get(m["raw_file_id"]) == m["raw_sha256"] else "ref_bad"] += 1
        c[f"render={m['render']['dialect']}|{m['render']['renderer']}|{m['render']['version']}"] += 1
        c["source_ok" if d["source"] == s else "source_bad"] += 1
    print(s, dict(c), bad[:5])
