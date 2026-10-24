"""표본 확인: (path, 쪽 번호 1-based) 목록 → 쪽 텍스트 앞부분·문제 글자 구성. 렌더링 안 함.
실행: <scan venv>/bin/python -I s04_probe.py <in.tsv: path\tpage[\ttag]> <out.jsonl>  (파일별 subprocess 격리는 바깥 timeout)
"""
import sys, json, collections, re, unicodedata
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
ROOT = "/DATA/police-model/corpus"
BAD = re.compile(r"[�-\U000F0000-\U0010FFFF\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
out = open(sys.argv[2], "a")
cur = None; doc = None
for line in open(sys.argv[1]):
    parts = line.rstrip("\n").split("\t")
    path, pg = parts[0], int(parts[1]); tag = parts[2] if len(parts) > 2 else ""
    try:
        if path != cur:
            if doc: doc.close()
            doc = pymupdf.open(f"{ROOT}/{path}"); cur = path
        page = doc.load_page(pg - 1)
        t = page.get_text("text")
        bad = collections.Counter(f"U+{ord(ch):04X}" for ch in BAD.findall(t)).most_common(5)
        fonts = sorted({(f[3], f[2]) for f in page.get_fonts()})[:6]   # (basefont, type)
        flat = re.sub(r"\s+", " ", t).strip()
        rec = dict(path=path, page=pg, tag=tag, nonspace=len(re.sub(r"\s", "", t)), head=flat[:160],
                   top_bad=bad, fonts=fonts)
    except Exception as e:
        rec = dict(path=path, page=pg, tag=tag, error=str(e)[:120])
    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
