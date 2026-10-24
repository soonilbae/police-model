"""원천 박스 표에서 「가로선 없이 이어진 여러 논리 행」을 추정(독립 검사).
GFM 변환 조건(열 경계 한결같음·열≥2·행≥2)을 흉내 내고, 두 가로선 사이 내용 줄이 2줄 이상이며 그 줄들이 **모든 칸에 글자가 있는** 경우를
「행 병합 위험 구간」으로 센다(줄바꿈된 한 셀이면 이어지는 줄의 일부 칸이 빈다).
실행: cd /tmp && python3 -I box_rows.py <corpus_dir>
"""
import sys, glob, json, os, unicodedata, re
from multiprocessing import Pool, set_start_method
from collections import Counter
VERT = set("│┃║┆┇┊┋")
HORIZ_ROW = re.compile(r"^[\s├┝┞┟┠┡┢┣┼┿╀╁╂╃╄╅╆╇╈╉╊╋─━┬┭┮┯┰┱┲┳┴┵┶┷┸┹┺┻┌┍┎┏┐┑┒┓└┕┖┗┘┙┚┛┤┥┦┧┨┩┪┫═╞╟╠╡╢╣╤╥╦╧╨╩╪╫╬╔╗╚╝]+$")
BOX = re.compile(r"[─-╿]")
def w(ch): return 2 if unicodedata.east_asian_width(ch) in "WF" else 1
def cols(line):
    pos = 0; out = []
    for ch in line:
        if ch in VERT: out.append(pos)
        pos += w(ch)
    return tuple(out)
def cells(line):
    return [c.strip() for c in re.split("[" + "".join(VERT) + "]", line)[1:-1]]
def segs(text):
    cur = []
    for ln in text.split("\n"):
        if BOX.search(ln): cur.append(ln.rstrip())
        else:
            if cur: yield cur; cur = []
    if cur: yield cur
def one(p):
    root = "법령" if "/data/raw/" in p else "AdmRulService"
    j = json.load(open(p))[root]; b = j.get("별표") or {}
    us = b.get("별표단위", []) if isinstance(b, dict) else []
    if isinstance(us, dict): us = [us]
    c = Counter()
    for u in us:
        cont = u.get("별표내용") or []
        flat = [x for r in cont for x in (r if isinstance(r, list) else [r]) if isinstance(x, str)]
        for seg in segs("\n".join(flat)):
            content = [l for l in seg if not HORIZ_ROW.match(l)]
            if len(content) < 2: continue
            cs = {cols(l) for l in content}
            if len(cs) != 1 or len(next(iter(cs))) < 3: continue  # 열 경계 한결같고 열≥2(세로선≥3)
            c["gfm_candidate_segments"] += 1
            groups = []; g = []
            for l in seg:
                if HORIZ_ROW.match(l):
                    if g: groups.append(g); g = []
                else: g.append(l)
            if g: groups.append(g)
            if len(groups) < 2: continue
            risky = 0
            for g in groups[1:]:  # 첫 묶음 = 머리
                if len(g) >= 2 and all(all(cells(l)) for l in g): risky += 1
            if risky: c["segments_with_merged_rows"] += 1; c["merged_groups"] += risky
    return c
if __name__ == "__main__":
    set_start_method("fork")
    C = sys.argv[1]
    for name, pat in (("law", "lawcorpus/data/raw/*.json"), ("admrul", "lawcorpus/admrul/raw/*.json")):
        with Pool(48) as pool: rs = pool.map(one, sorted(glob.glob(os.path.join(C, pat))), chunksize=20)
        t = Counter()
        for r in rs: t.update(r)
        print(name, dict(t))
