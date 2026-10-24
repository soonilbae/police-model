"""corpus/aihub/data-doc/*/<stem>_images/*.bin(BMP) → .png 로 바꿔 둔다(pymupdf). WMF 는 그대로 .wmf 로 이름만 바꾼다(변환기 없음 —
대신 rhwp export-svg 가 그린 쪽 SVG 에서 꺼낸 그림을 render 단계에서 PNG 로 둠). 인자: <data-doc 디렉터리>"""
import sys, pathlib
import pymupdf
root = pathlib.Path(sys.argv[1])
for f in sorted(root.glob("*/*_images/*.bin")):
    head = f.read_bytes()[:4]
    if head[:2] == b"BM":
        pix = pymupdf.Pixmap(str(f))
        if pix.alpha: pix = pymupdf.Pixmap(pix, 0)
        out = f.with_suffix(".png"); pix.save(str(out)); f.unlink()
        print("bmp->png", out.name, out.stat().st_size)
    elif head in (b"\xd7\xcd\xc6\x9a",) or head[:2] in (b"\x01\x00", b"\x02\x00"):
        out = f.with_suffix(".wmf"); f.rename(out); print("wmf", out.name)
    else:
        print("unknown", f.name, head)
