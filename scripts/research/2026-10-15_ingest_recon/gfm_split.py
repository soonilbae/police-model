"""GFM 표 셀의 「낱말 안 공백 주입」 추정(독립 검사, 휴리스틱).
문단(표·코드 밖) 낱말 빈도를 사전으로, 표 셀 안 인접 낱말 (a,b) 중 b 단독 빈도 < 2 이고 a+b 빈도 ≥ 2 인 쌍을 「주입 의심」으로 센다.
대조군: 같은 기준을 문단 자체에 적용(원문 공백이라 오탐률).
실행: cd /tmp && python3 -I gfm_split.py <text_artifact_dir> <out.json>
"""
import sys, glob, io, json, re, os
from collections import Counter
import zstandard
art, out = sys.argv[1:3]
TOK = re.compile(r"[가-힣]+")
def it():
    for p in sorted(glob.glob(os.path.join(art, "documents", "*.zst"))):
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
            yield json.loads(ln)
vocab = Counter(); prose_lines = []; cells = []
import random; random.seed(0)
for d in it():
    infence = False
    for line in d["text"].split("\n"):
        if line.startswith("```"): infence = not infence; continue
        if infence or line.startswith("#"): continue
        if line.startswith("| "):
            if "| --- |" in line or line.startswith("|---") : continue
            for c in re.split(r"(?<!\\)\|", line.strip().strip("|")):
                cells.append((d["id"], c.strip()))
        else:
            ws = line.split()
            for w in ws:
                m = TOK.fullmatch(w.strip("()[]「」『』\"',.·ㆍ:;")) 
                if m: vocab[m.group(0)] += 1
            if random.random() < 0.05: prose_lines.append((d["id"], line))
def susp(text):
    ws = [w.strip("()[]「」『』\"',.·ㆍ:;") for w in text.split()]
    n = 0; ex = []
    for a, b in zip(ws, ws[1:]):
        if TOK.fullmatch(a) and TOK.fullmatch(b) and vocab[b] < 2 and vocab[a + b] >= 2:
            n += 1; ex.append(f"{a} {b}→{a+b}")
    return n, ex
tc = 0; tn = 0; ex = []; cells_hit = 0; pairs_cells = 0
for did, c in cells:
    n, e = susp(c); tn += n; cells_hit += n > 0; pairs_cells += max(0, len(c.split()) - 1)
    if e and len(ex) < 30: ex.append((did, e[:3]))
pn = 0; pp = 0; pex = []
for did, l in prose_lines:
    n, e = susp(l); pn += n; pp += max(0, len(l.split()) - 1)
    if e and len(pex) < 10: pex.append((did, e[:3]))
o = dict(cells=len(cells), cells_with_suspect=cells_hit, suspect_pairs=tn, adjacent_pairs_in_cells=pairs_cells,
         rate_cells=tn / max(1, pairs_cells), prose_pairs_sampled=pp, prose_suspect=pn, rate_prose=pn / max(1, pp), examples=ex, prose_examples=pex)
json.dump(o, open(out, "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in o.items() if "examples" not in k}, ensure_ascii=False)); print(ex[:12]); print(pex[:5])
