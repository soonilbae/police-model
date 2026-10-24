"""파일럿 표본 72편의 텍스트층(독립 측정 — 제품 코드 안 씀): 쪽마다 자르기 상자 안 글(pdfium get_text_bounded),
쪽 크기·회전, 그리고 줄(\\r\\n 단위)마다 세로 위치(그 줄 첫 글자 상자의 위쪽 y / 쪽 높이, 0 = 위).
실행: envs/extract-gpu/bin/python -I s09_textlayer.py → work/…/pilot_textlayer.jsonl
"""
import json, os, sys
from multiprocessing import Pool
ROOT = "/DATA/police-model/corpus"
OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline"
PL = "/DATA/police-model/recipes/police/pilots/pdf2md_pilot_2026-10.tsv"


def one(rel):
    import pypdfium2 as pdfium
    try:
        doc = pdfium.PdfDocument(os.path.join(ROOT, rel))
    except Exception as e:
        return {"path": rel, "error": str(e)[:120]}
    pages = []
    for i in range(len(doc)):
        pg = doc[i]; tp = pg.get_textpage()
        l, b, r, t = pg.get_cropbox(); H = (t - b) or 1
        txt = tp.get_text_bounded(l, b, r, t)
        # 줄 위치: 범위 글을 줄로 나누고 각 줄 첫 글자의 상자(글자 색인 기준)
        lines = []
        rng = tp.get_text_range()
        k = 0   # 글자 색인(get_text_range 의 \r\n 은 pdfium 이 만든 글자 두 칸)
        for seg in rng.split("\r\n"):
            ln = len(seg)
            if seg.strip():
                try:
                    bx = tp.get_charbox(k)
                    yy = round((t - bx[3]) / H, 3)
                    xx = round((bx[0] - l) / ((r - l) or 1), 3)
                except Exception:
                    yy = xx = None
                inside = yy is not None and 0 <= yy <= 1
                if inside:
                    lines.append([yy, xx, seg])
            k += ln + 2
        pages.append({"page": i + 1, "text": txt, "lines": lines, "W": round(r - l), "H": round(H), "rot": pg.get_rotation()})
        tp.close(); pg.close()
    return {"path": rel, "pages": pages}


if __name__ == "__main__":
    rows = [l.rstrip("\n").split("\t") for l in open(PL, encoding="utf-8") if not l.startswith("#")]
    hdr = rows[0]; paths = [dict(zip(hdr, r))["path"] for r in rows[1:]]
    with Pool(16) as pool, open(os.path.join(OUT, "pilot_textlayer.jsonl"), "w", encoding="utf-8") as f:
        for o in pool.imap_unordered(one, paths):
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print("done", len(paths))
