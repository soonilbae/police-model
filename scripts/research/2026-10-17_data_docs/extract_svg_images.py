"""rhwp SVG 안에 data:image/svg+xml;base64 로 박힌 그림(WMF 변환분)을 꺼내 따로 저장. 인자: <out_dir> <svg...>"""
import base64, re, sys, pathlib
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for f in sys.argv[2:]:
    s = pathlib.Path(f).read_text(encoding="utf-8")
    for i, m in enumerate(re.finditer(r'href="data:image/(svg\+xml|png|jpeg|bmp);base64,([^"]+)"', s), 1):
        ext = {"svg+xml": "svg", "png": "png", "jpeg": "jpg", "bmp": "bmp"}[m.group(1)]
        p = out / f"{pathlib.Path(f).stem}_emb{i}.{ext}"
        p.write_bytes(base64.b64decode(m.group(2)))
        print(p, p.stat().st_size)
