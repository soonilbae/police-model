"""export-text(.md) 가 표 JSON 의 셀 글을 빠짐없이 담았나 — 셀마다 공백 제거 후 부분 문자열로 찾는다. 인자: corpus/aihub/data-doc"""
import json, re, sys
from pathlib import Path
root = Path(sys.argv[1])
def cells(t):
    for c in t["cells"]:
        yield c.get("text") or ""
        for n in c.get("nested") or []:
            yield from cells(n)
for tj in sorted(root.glob("*/*.tables.json")):
    md = tj.with_name(tj.name.replace(".tables.json", ".md"))
    body = re.sub(r"\s+", "", re.sub(r"(?m)^(#.*|>.*)$", "", md.read_text(encoding="utf-8")))
    d = json.loads(tj.read_text(encoding="utf-8"))
    if "tables" not in d or (d["tables"] and "cells" not in d["tables"][0]):
        continue
    tot = miss = mchars = tchars = 0; ex = []
    for t in d["tables"]:
        for s in cells(t):
            k = re.sub(r"\s+", "", s)
            if not k: continue
            tot += 1; tchars += len(k)
            if k not in body:
                # 셀 안 줄 단위로 다시 찾음(글머리표·중첩 표 끼임 때문에 셀 전체는 안 맞을 수 있음)
                for line in s.splitlines():
                    kl = re.sub(r"\s+", "", line)
                    if len(kl) >= 2 and kl not in body:
                        miss += 1; mchars += len(kl)
                        if len(ex) < 3: ex.append(line[:60])
    print(f"{tj.parent.name}\tcells={tot}\tmissing={miss}\tmissing_chars={mchars}/{tchars}\t{ex}")
