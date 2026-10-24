"""KCI 원문 PDF 표본의 쪽 구조 탐침 (CPU, PyMuPDF — 탐색용, D2-0024). 읽기 전용.
쪽마다: 2단 여부, v1 식 (y,x) 정렬이 단을 섞는가, 머리말·꼬리말·쪽 번호, 각주, 띄어쓰기 소실,
줄끝 한글 이음, 영문 하이픈, 보이지 않는 텍스트(OCR 층), 회전, 전면 이미지+텍스트, PUA/FFFD.
사용: python -I s07_kci_layout_probe.py <pdf_list.jsonl> <n_sample> <out.jsonl> [workers]"""
import json, random, re, sys, time
from multiprocessing import Pool
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
HGC = re.compile(r"[가-힣]")
PNUM = re.compile(r"^\s*[-–—]?\s*\(?\d{1,4}\)?\s*[-–—]?\s*$")
MAXP = 60

def page_probe(pg):
    W, H = pg.rect.width, pg.rect.height
    raw = pg.get_text("dict")
    blocks = [b for b in raw["blocks"] if b.get("type", 0) == 0]
    out = {"rot": pg.rotation}
    sizes = []; bl = []
    for b in blocks:
        txt_lines = []
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln.get("spans", []))
            for s in ln.get("spans", []):
                if s["text"].strip(): sizes.append((round(s["size"], 1), len(s["text"])))
            txt_lines.append(t)
        t = "\n".join(txt_lines)
        n = len(t.strip())
        if n == 0: continue
        fs = [s["size"] for ln in b.get("lines", []) for s in ln.get("spans", []) if s["text"].strip()]
        bl.append({"x0": b["bbox"][0], "y0": b["bbox"][1], "x1": b["bbox"][2], "y1": b["bbox"][3], "n": n, "t": t, "fs": max(fs) if fs else 0})
    tot = sum(b["n"] for b in bl)
    out["chars"] = tot
    out["blocks"] = len(bl)
    if not bl:
        imgs = pg.get_images()
        out["no_text"] = True; out["has_image"] = bool(imgs)
        return out
    # 본문 글자 크기(글자 수 가중 최빈)
    cnt = {}
    for s, n in sizes: cnt[s] = cnt.get(s, 0) + n
    body_fs = max(cnt, key=cnt.get) if cnt else 0
    # 여백 띠: 위 7%·아래 7%
    top = [b for b in bl if b["y1"] <= 0.08 * H]; bot = [b for b in bl if b["y0"] >= 0.92 * H]
    out["margin_lines"] = len(top) + len(bot)
    pn = [b["t"].strip() for b in top + bot if PNUM.match(b["t"].strip())]
    out["page_num_label"] = re.sub(r"\D", "", pn[0]) if pn else None
    # 각주: 아래 35% 안, 본문보다 작은 글자
    out["footnote_blocks"] = sum(1 for b in bl if b["y0"] >= 0.6 * H and b["fs"] and body_fs and b["fs"] < 0.88 * body_fs and b not in bot)
    # 2단
    body = [b for b in bl if b not in top and b not in bot and b["n"] >= 20]
    bt = sum(b["n"] for b in body) or 1
    L = [b for b in body if b["x1"] <= 0.56 * W]; R = [b for b in body if b["x0"] >= 0.44 * W]
    lc, rc = sum(b["n"] for b in L), sum(b["n"] for b in R)
    two = lc >= 0.2 * bt and rc >= 0.2 * bt
    out["two_col"] = two
    if two:
        def side(b):
            return "L" if b in L else ("R" if b in R else "S")
        # v1 _middle_md 정렬: (round(y0,1), round(x0,1))
        seq = [side(b) for b in sorted(body, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))]
        seq = [s for s in seq if s != "S"]
        sw = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
        out["v1sort_switches"] = sw          # 단 순서(왼→오)면 1
    # 띄어쓰기 소실(쪽)
    full = "\n".join(b["t"] for b in bl)
    toks = [w for w in full.split() if HGC.search(w)]
    out["hg_tokens"] = len(toks)
    out["eojeol_len"] = round(sum(map(len, toks)) / len(toks), 3) if toks else 0
    # 줄끝 이음: 블록 안 한글로 끝난 줄 → 다음 줄 한글 시작
    joins = 0; enjoin = 0; lines_total = 0
    for b in bl:
        ls = b["t"].split("\n"); lines_total += len(ls)
        for a, c in zip(ls, ls[1:]):
            a, c = a.rstrip(), c.lstrip()
            if a and c and HGC.match(a[-1]) and HGC.match(c[0]): joins += 1
            if a.endswith("-") and len(a) > 1 and a[-2].isalpha() and c[:1].islower(): enjoin += 1
    out["hg_line_joins"] = joins; out["en_hyphen"] = enjoin; out["lines"] = lines_total
    out["fffd"] = full.count("�")
    out["pua"] = sum(1 for ch in full if 0xE000 <= ord(ch) <= 0xF8FF)
    # 보이지 않는 글자(렌더 모드 3) — 스캔 위 OCR 층
    try:
        tr = pg.get_texttrace()
        inv = sum(len(s.get("chars", ())) for s in tr if s.get("type") == 3)
        out["invisible_chars"] = inv
    except Exception:
        out["invisible_chars"] = -1
    # 전면 이미지
    try:
        area = W * H; big = 0
        for info in pg.get_image_info():
            x0, y0, x1, y1 = info["bbox"]
            if (x1 - x0) * (y1 - y0) >= 0.85 * area: big += 1
        out["fullpage_image"] = big > 0
    except Exception:
        out["fullpage_image"] = None
    return out

def probe(rec):
    t0 = time.time()
    o = {"id": rec["id"], "path": rec["path"]}
    try:
        doc = pymupdf.open(rec["path"])
    except Exception as e:
        o["open_error"] = str(e)[:120]; return o
    o["pages"] = doc.page_count
    md = doc.metadata or {}
    o["producer"] = (md.get("producer") or "")[:60]; o["creator"] = (md.get("creator") or "")[:60]
    o["encrypted"] = doc.is_encrypted
    pp = []
    for i in range(min(doc.page_count, MAXP)):
        try:
            pp.append(page_probe(doc.load_page(i)))
        except Exception as e:
            pp.append({"error": str(e)[:80]})
    doc.close()
    o["pp"] = pp
    o["secs"] = round(time.time() - t0, 3)
    return o

if __name__ == "__main__":
    lst, n, outp = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 12
    recs = [json.loads(l) for l in open(lst)]
    recs = [r for r in recs if r.get("source") == "kci"]
    random.Random(20261023).shuffle(recs)
    recs = recs[:n]
    with Pool(w) as pool, open(outp, "w") as f:
        for o in pool.imap_unordered(probe, recs, chunksize=2):
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
