"""v1 산출의 한글-한글 줄바꿈 자리가 「낱말 안」인지 「낱말 경계」인지 코퍼스 빈도로 가른다 (읽기 전용).
v1 s02 는 이 자리를 공백 없이 이었다(paragraph_joined_hangul). 경계 자리였다면 공백을 잃은 것이다.
판정: 합친 꼴 ab 가 줄 안 온전한 어절로 ≥2회 → 낱말 안 / ab 는 0회이고 a·b 각각 ≥2회 → 경계 / 나머지 미정."""
import os, re, json, sys
from collections import Counter
ART = "/DATA/artifacts/raw"
HGW = re.compile(r"^[가-힣]+$")
def clean_tok(w):
    return re.sub(r"^[^가-힣]+|[^가-힣]+$", "", w)
res = {}
for src in ["academic_papers", "police_manual"]:
    files = [os.path.join(dp, f) for dp, _, fs in os.walk(f"{ART}/{src}") for f in fs if f.endswith(".md")]
    freq = Counter(); joins = []
    for p in files:
        t = re.sub(r"<!--.*?-->|<table.*?</table>", " ", open(p, encoding="utf-8", errors="replace").read(), flags=re.S)
        lines = t.split("\n")
        for ln in lines:
            ws = ln.split()
            for w in ws[1:-1] if len(ws) > 2 else []:      # 줄 안쪽 어절만(줄끝에 걸치지 않은 것)
                c = clean_tok(w)
                if c and HGW.match(c): freq[c] += 1
        for a, b in zip(lines, lines[1:]):
            a, b = a.rstrip(), b.lstrip()
            if a and b and re.search(r"[가-힣]$", a) and re.match(r"[가-힣]", b) and not a.startswith(("#", "|", "<")):
                la = clean_tok(a.split()[-1]); fb = clean_tok(b.split()[0])
                if la and fb: joins.append((la, fb))
    c = Counter()
    for la, fb in joins:
        ab = la + fb
        if freq[ab] >= 2: c["mid_word"] += 1
        elif freq[la] >= 2 and freq[fb] >= 2: c["boundary"] += 1
        else: c["undecided"] += 1
    n = len(joins)
    res[src] = {"joins": n, **c, "boundary_share_of_decided": round(c["boundary"] / max(1, c["boundary"] + c["mid_word"]), 3)}
json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
