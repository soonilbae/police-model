"""본문(울타리 밖)에 남은 개정 꼬리표를 자리별·괄호 안/밖으로 전수 분류. 실행: cd /tmp && python3 -I amend_residual.py <text_artifact_dir>"""
import sys, glob, io, json, re, os
from collections import Counter, defaultdict
import zstandard
KW = r"(?:개정|신설|전문개정|본조신설|타법개정|제목개정|일부개정|삭제)"
DATE = r"['‘’]?\s*\d{2,4}\s*\.\s*\d{1,2}\s*\.\s*\d{1,2}\s*\.?"
AMEND = re.compile(rf"<\s*(?:{KW}\s*)?{DATE}(?:\s*,\s*(?:{KW}\s*)?{DATE})*\s*>")
c = Counter(); smp = defaultdict(list)
for p in sorted(glob.glob(os.path.join(sys.argv[1], "documents", "*.zst"))):
    for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
        d = json.loads(ln); k = d["metadata"]["doc_kind"]; fence = False
        for line in d["text"].split("\n"):
            if line.startswith("```"): fence = not fence; continue
            if fence: continue
            for m in AMEND.finditer(line):
                pre = line[:m.start()]; inbr = pre.count("[") > pre.count("]")
                w = ("h2" if line.startswith("## ") else "편장절머리" if re.match(r"^제\d+(편|장|절|관|속)", line) else "table" if line.startswith("|") else "list" if line.lstrip().startswith("- ") else "para")
                key = f"{k}|{w}|{'[]안' if inbr else '맨'}"; c[key] += 1
                if len(smp[key]) < 2: smp[key].append((d["id"], line[max(0, m.start() - 50):m.end() + 10]))
for k, v in sorted(c.items(), key=lambda x: -x[1]): print(v, k, smp[k])
print("합계", sum(c.values()), "괄호 밖", sum(v for k, v in c.items() if k.endswith("맨")))
