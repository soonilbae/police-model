"""설명서 .md(export-text)를 읽기 좋게 — 빈 줄 제거, 쪽 안의 줄을 공백으로 이음. 인자: <md>"""
import re, sys
t = open(sys.argv[1], encoding="utf-8").read()
for blk in re.split(r"(?m)^## ", t)[1:]:
    head, _, body = blk.partition("\n")
    print(f"\n## {head} :: " + re.sub(r"\s*\n\s*", " ", body.strip()))
