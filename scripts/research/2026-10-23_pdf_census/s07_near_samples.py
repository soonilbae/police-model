"""문턱 근처 목록(near_threshold.tsv)의 쪽 사례에 글자 표본을 붙인다(렌더링 없음).
실행: <scan venv>/bin/python -I s07_near_samples.py <work dir>   → near_threshold_samples.tsv
파일 사례는 첫 쪽이 아니라 '가장 문제 쪽'(제외 쪽 첫 번째, 없으면 1쪽)의 표본.
"""
import sys, json, re
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
W = sys.argv[1]; ROOT = "/DATA/police-model/corpus/"
F = {json.loads(l)["path"]: json.loads(l) for l in open(f"{W}/census_files.jsonl")}
out = open(f"{W}/near_threshold_samples.tsv", "w")
out.write("kind\tsource\tpath\tpage\tdetail\tsample(앞 100자, 공백 정리)\n")
for i, line in enumerate(open(f"{W}/near_threshold.tsv")):
    if i == 0: continue
    kind, src, path, detail = line.rstrip("\n").split("\t")
    m = re.search(r"page=(\d+)", detail)
    if m:
        pg = int(m.group(1))
    else:
        ex = F[path].get("pages_excluded") or []
        pg = ex[0] if ex else 1
    try:
        d = pymupdf.open(ROOT + path)
        t = re.sub(r"\s+", " ", d[pg - 1].get_text()).strip()
        t = "".join(ch if ch.isprintable() else f"<U+{ord(ch):04X}>" for ch in t)[:100]
        d.close()
    except Exception as e:
        t = f"[오류 {e}]"
    out.write(f"{kind}\t{src}\t{path}\t{pg}\t{detail}\t{t}\n")
