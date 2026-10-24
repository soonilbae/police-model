"""옛 OCR 표지(2026-10-15 선별 규칙 — 구현 triage.legacy_flags, 읽기만)를 표본 KCI 전부에 두 엔진 글로 걸기.
실행: envs/extract-gpu/bin/python -I s07_legacy_all.py pdfium  [workers=32]  → work/…/legacy_pdfium.jsonl
      work/venvs/scan/bin/python  -I s07_legacy_all.py pymupdf [workers=32]  → work/…/legacy_pymupdf.jsonl (+ legacy_qflags.jsonl: 2026-10-15 quality.parquet 의 qflags)
대상: pilot_truth.jsonl 의 KCI 중 broken 아님.
"""
import sys, os, json
from multiprocessing import Pool
ROOT = "/DATA/police-model/corpus"
OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline"
sys.path.insert(0, "/DATA/police-model/tools/pdf2md/src")
eng = sys.argv[1]; W = int(sys.argv[2]) if len(sys.argv) > 2 else 32


def one(rel):
    from pmodel_pdf2md import triage
    p = os.path.join(ROOT, rel)
    try:
        if eng == "pdfium":
            import pypdfium2 as pdfium
            from pmodel_pdf2md import textlayer
            n = len(pdfium.PdfDocument(p))
            texts = [L.text for L in textlayer.read_pages(p, list(range(1, min(n, 400) + 1)))]
        else:
            import pymupdf
            d = pymupdf.open(p); n = d.page_count
            texts = [d.load_page(i).get_text("text") for i in range(min(n, 400))]
        r = triage.legacy_flags(texts, n)
        return {"path": rel, "scanned": r["scanned"], "garbled": r["garbled"], "cpp": r["cpp"], "pages_low": r["pages_low"]}
    except Exception as e:
        return {"path": rel, "error": str(e)[:120]}


if __name__ == "__main__":
    rows = [json.loads(l) for l in open(os.path.join(OUT, "pilot_truth.jsonl"), encoding="utf-8")]
    paths = [r["path"] for r in rows if r["source"] == "kci" and r["expect"]["file_class"] != "broken"]
    of = os.path.join(OUT, f"legacy_{eng}.jsonl")
    done = {json.loads(l)["path"] for l in open(of, encoding="utf-8")} if os.path.exists(of) else set()   # 이어 돌리기
    paths_all = paths; paths = [p for p in paths if p not in done]
    with Pool(W, maxtasksperchild=50) as pool, open(of, "a", encoding="utf-8") as f:
        for o in pool.imap_unordered(one, paths, chunksize=4):
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    if eng == "pymupdf":
        import pyarrow.parquet as pq
        cen = {}
        for l in open("/DATA/police-model/work/research/2026-10-23_pdf_census/census_files.jsonl", encoding="utf-8"):
            r = json.loads(l); cen[r["id"]] = r["path"]
        want = set(paths_all)
        with open(os.path.join(OUT, "legacy_qflags.jsonl"), "w", encoding="utf-8") as f:
            for r in pq.read_table("/DATA/police-model/work/research/2026-10-15_doc_screen/kci/quality.parquet", columns=["id", "qflags"]).to_pylist():
                p = cen.get(r["id"])
                if p in want:
                    f.write(json.dumps({"path": p, "qflags": r["qflags"]}, ensure_ascii=False) + "\n")
    print("done", len(paths))
