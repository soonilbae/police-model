"""Worker: read PDF paths from stdin, emit NDJSON per file with per-page text + image flag + text-layer stats. (PyMuPDF)"""
import sys, json, re
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
HANGUL = re.compile(r'[가-힣]')
OK = re.compile(r'[가-힣ㄱ-ㆎ0-9A-Za-z\s\.,\(\)\[\]「」『』<>〈〉《》·ㆍ‧:;\-–—~/%○●◎□■△▲▶※\'\"“”‘’!?①-⑳ⅠⅡⅢⅣⅤ一-鿿+=*&#@_|^$]')
for line in sys.stdin:
    p = line.rstrip('\n')
    rec = {'source': p, 'extractor': 'pymupdf'}
    try:
        doc = pymupdf.open(p)
        pages = []; low = 0; img_low = 0
        for pg in doc:
            t = pg.get_text()
            img = bool(pg.get_images())
            nc = len(re.sub(r'\s', '', t))
            if nc < 30:
                low += 1
                if img: img_low += 1
            pages.append({'text': t, 'img': img})
        ns = re.sub(r'\s', '', ''.join(x['text'] for x in pages))
        n = len(ns)
        rec.update(ok=True, pageCount=doc.page_count, pages=pages, chars=n, bad=n - len(OK.findall(ns)), fffd=ns.count('�'),
                   low_pages=low, img_low_pages=img_low)
    except Exception as e:
        rec.update(ok=False, error=repr(e)[:300])
    print(json.dumps(rec, ensure_ascii=False), flush=True)
