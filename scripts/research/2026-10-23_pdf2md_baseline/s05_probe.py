"""어긋난 쪽 원문 보기: 두 엔진의 쪽 글자열 앞부분 + 지표. 실행:
  envs/extract-gpu/bin/python -I s05_probe.py pdfium  <rel.pdf>:<쪽> ...
  work/venvs/scan/bin/python  -I s05_probe.py pymupdf <rel.pdf>:<쪽> ...
"""
import sys, os, json
ROOT = "/DATA/police-model/corpus"
eng = sys.argv[1]
for a in sys.argv[2:]:
    rel, pg = a.rsplit(":", 1); pg = int(pg)
    d = open(os.path.join(ROOT, rel), "rb").read()
    if eng == "pdfium":
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(d); p = doc[pg - 1]; tp = p.get_textpage(); t = tp.get_text_range(); tp.close()
    else:
        import pymupdf
        doc = pymupdf.open(stream=d, filetype="pdf"); t = doc.load_page(pg - 1).get_text("text")
    print(f"=== {eng} {rel}:{pg} len={len(t)}")
    print(repr(t[:int(os.environ.get('N', '300'))]))
