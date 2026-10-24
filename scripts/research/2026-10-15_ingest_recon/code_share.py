"""코드 블록(박스 표 fallback) 안 글자 구성: 박스문자·공백·한글·기타 비율. 실행: cd /tmp && python3 -I code_share.py <text_artifact_dir>"""
import sys, glob, io, json, os, re
from collections import Counter
import zstandard
c = Counter()
for p in sorted(glob.glob(os.path.join(sys.argv[1], "documents", "*.zst"))):
    for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
        t = json.loads(ln)["text"]; fence = False
        for line in t.split("\n"):
            if line.startswith("```"): fence = not fence; continue
            if not fence: continue
            for ch in line:
                o = ord(ch)
                c["box" if 0x2500 <= o <= 0x257F else "space" if ch in " 　\t" else "hangul" if 0xAC00 <= o <= 0xD7A3 else "other"] += 1
tot = sum(c.values()); print({k: (v, round(v / tot, 3)) for k, v in c.items()}, tot)
