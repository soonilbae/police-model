"""옛 OCR 표지(2026-10-15 선별) 재현 실패 파일 확인: 구현의 legacy_flags 를 pdfium 글(구현 textlayer.read_pages)과
PyMuPDF 글(그때 엔진) 양쪽에 걸어 비교 — 제품 코드는 읽기(import)만.
실행: envs/extract-gpu/bin/python -I s06_legacy_probe.py pdfium <rel.pdf>...   /  work/venvs/scan/bin/python -I s06_legacy_probe.py pymupdf <rel.pdf>...
"""
import sys, json, importlib.util, os, types
ROOT = "/DATA/police-model/corpus"
SRC = "/DATA/police-model/tools/pdf2md/src/pmodel_pdf2md"
eng = sys.argv[1]
if eng == "pdfium":
    sys.path.insert(0, "/DATA/police-model/tools/pdf2md/src")
    from pmodel_pdf2md import textlayer, triage
    legacy = triage.legacy_flags
else:
    # triage.py 는 패키지 상대 import 를 하므로 legacy 부분만 쓰려고 패키지를 통째로 올림(의존 없는 모듈만 필요)
    sys.path.insert(0, "/DATA/police-model/tools/pdf2md/src")
    from pmodel_pdf2md import triage
    legacy = triage.legacy_flags
for rel in sys.argv[2:]:
    p = os.path.join(ROOT, rel)
    if eng == "pdfium":
        import pypdfium2 as pdfium
        n = len(pdfium.PdfDocument(p))
        layers = textlayer.read_pages(p, list(range(1, n + 1)))
        texts = [L.text for L in layers]
    else:
        import pymupdf
        d = pymupdf.open(p); n = d.page_count
        texts = [d.load_page(i).get_text("text") for i in range(min(n, 400))]
    full = "\n".join(t.replace("\x00", "") for t in texts[:400])
    ns = sum(1 for ch in full if not ch.isspace())
    fffd = full.count("�"); pua = sum(1 for ch in full if 0xE000 <= ord(ch) <= 0xF8FF or ord(ch) >= 0xF0000)
    r = legacy(texts, n)
    print(json.dumps({"eng": eng, "file": rel.split("/")[-1], "pages": n, "nonspace": ns, "fffd": fffd, "pua": pua,
                      "garb": round((fffd + pua + 5 * full.count("(cid:")) / (ns + 1), 4), **{k: r[k] for k in ("scanned", "garbled", "reasons", "cpp", "pages_low")}}, ensure_ascii=False))
