"""SVG/PDF 쪽 → PNG (pymupdf). 인자: <out_dir> <zoom> <file...>  — 눈 검토용(work 에만 둠)."""
import sys, pathlib
import pymupdf
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
zoom = float(sys.argv[2])
for f in sys.argv[3:]:
    d = pymupdf.open(f)
    for i, page in enumerate(d, 1):
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        name = pathlib.Path(f).stem + (f"_p{i:02d}" if len(d) > 1 else "") + ".png"
        pix.save(str(out / name))
        print(out / name, pix.width, pix.height)
