"""PDF → 쪽별 텍스트 Markdown(pypdfium2) + 표 JSON(pymupdf find_tables). 인자: <pdf> <out.md> <out.tables.json>.
실행: uv run --no-project --with pypdfium2 --with pymupdf python -I pdf2md.py …  (작업 디렉터리는 데이터 밖)"""
import json, sys, unicodedata
import pypdfium2 as pdfium
import pymupdf

src, out_md, out_tj = sys.argv[1:4]
pdf = pdfium.PdfDocument(src)
parts = [f"# {src.rsplit('/', 1)[-1]} — 본문 텍스트 (pypdfium2, 쪽별)", ""]
for i in range(len(pdf)):
    tp = pdf[i].get_textpage()
    txt = unicodedata.normalize("NFC", tp.get_text_range()).replace("\r\n", "\n").replace("\r", "\n")
    parts.append(f"## 쪽 {i+1}\n\n{txt.rstrip()}\n")
open(out_md, "w", encoding="utf-8").write("\n".join(parts))
tables = []
for i, page in enumerate(pymupdf.open(src), 1):
    try:
        for j, t in enumerate(page.find_tables().tables):
            tables.append({"page": i, "index": j, "rows": [[unicodedata.normalize("NFC", c) if c else c for c in row] for row in t.extract()]})
    except Exception as e:
        tables.append({"page": i, "error": repr(e)})
json.dump({"source": src.rsplit("/", 1)[-1], "tables": tables}, open(out_tj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({"pages": len(pdf), "tables": len(tables)}))
