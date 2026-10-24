"""v1 s01 PDF 산출 markdown(/DATA/artifacts/raw/<source>/**.md) 전수 품질 측정 (읽기 전용).
문서마다 한 줄 JSON: 수지(쪽·글자), 띄어쓰기, 깨짐, 표식, 표, 줄끝 이음, 문단 끊김.
사용: python3 -I s04_v1_md_quality.py <out.jsonl>"""
import json, os, re, sys, hashlib, unicodedata
from multiprocessing import Pool

ART = "/DATA/artifacts"
SOURCES = ["academic_papers", "police_manual", "police_academy_textbook",
           "investigation_textbook", "police_whitepaper", "crime_statistics"]
HG = re.compile(r"[가-힣]+")
HGC = re.compile(r"[가-힣]")
REVIVED = re.compile(r"<!-- revived: ([a-z_]+) -->")
LETTER_SPACED = re.compile(r"^(?:[가-힣A-Za-z0-9] )+[가-힣A-Za-z0-9][.,)\]]?$")   # v1 _LETTER_SPACED 그대로
TERMINAL = set("다.?!:;)]」』\"'”’>|")
EN_HYPH = re.compile(r"[A-Za-z]-\n[a-z]")
HG_LINEJOIN = re.compile(r"[가-힣]\n[가-힣]")
LATEX_HG = re.compile(r"\$[^$\n]{0,200}[가-힣][^$\n]{0,200}\$")
LATEX_ANY = re.compile(r"\$[^$\n]{1,300}\$")
TD = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
TABLE = re.compile(r"<table.*?</table>", re.S)

def eojeol_len(t):
    toks = [w for w in t.split() if HGC.search(w)]
    return (sum(map(len, toks)) / len(toks), len(toks)) if toks else (0.0, 0)

def analyze(args):
    src, origin = args
    p = os.path.join(ART, origin["output"]) if origin.get("output") else None
    r = {"source": src, "origin": origin["origin"], "pages": origin.get("pages"),
         "src_bytes": origin.get("bytes"), "track": origin.get("track"), "md": origin.get("output")}
    if not p or not os.path.exists(p):
        r["missing"] = True; return r
    t = open(p, encoding="utf-8", errors="replace").read()
    r["md_bytes"] = len(t.encode("utf-8"))
    r["sha"] = hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]
    r["nfc"] = unicodedata.is_normalized("NFC", t)
    rv = {}
    for k in REVIVED.findall(t):
        rv[k] = rv.get(k, 0) + 1
    r["revived"] = rv
    r["image_desc"] = t.count("<!-- image_desc -->")
    r["image_empty"] = t.count("<!-- image: 글자 없음 -->")
    r["page_markers"] = len(re.findall(r"<!--\s*page", t))
    body = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    tables = TABLE.findall(body)
    cells = [c for tb in tables for c in TD.findall(tb)]
    r["tables"] = len(tables)
    r["table_cells"] = len(cells)
    r["table_cells_empty"] = sum(1 for c in cells if not re.sub(r"<[^>]+>|\s", "", c))
    r["table_chars"] = sum(len(x) for x in tables)
    nt = TABLE.sub(" ", body)
    r["chars"] = len(nt)
    ns = re.sub(r"\s", "", nt)
    r["nonspace"] = len(ns)
    r["hangul"] = len(HGC.findall(nt))
    r["fffd"] = nt.count("�")
    r["pua"] = sum(1 for c in nt if 0xE000 <= ord(c) <= 0xF8FF or ord(c) >= 0xF0000)
    r["cid"] = nt.count("(cid:")
    r["jamo"] = sum(1 for c in nt if 0x3130 <= ord(c) <= 0x318F or 0x1100 <= ord(c) <= 0x11FF)
    r["han"] = sum(1 for c in nt if 0x4E00 <= ord(c) <= 0x9FFF)
    r["ctrl"] = sum(1 for c in nt if unicodedata.category(c) == "Cc" and c not in "\n\t\r")
    el, ntok = eojeol_len(nt)
    r["eojeol_len"] = round(el, 3); r["hg_tokens"] = ntok
    lines = [ln.strip() for ln in nt.splitlines() if ln.strip()]
    r["lines"] = len(lines)
    r["letter_spaced_lines"] = sum(1 for ln in lines if not ln.startswith("<") and len(ln.replace(" ", "")) >= 3 and LETTER_SPACED.match(ln))
    r["en_hyphen_breaks"] = len(EN_HYPH.findall(nt))
    r["hg_line_joins"] = len(HG_LINEJOIN.findall(nt))
    r["latex_inline"] = len(LATEX_ANY.findall(nt))
    r["latex_with_hangul"] = len(LATEX_HG.findall(nt))
    r["sup_sub_tags"] = len(re.findall(r"<su[bp]>", nt))
    # 문단(빈 줄로 나뉜 덩어리) 끝이 문장 중간(한글로 끝남)인 비율 — 쪽·단·블록 경계로 끊긴 흔적
    paras = [x.strip() for x in re.split(r"\n\s*\n", nt) if x.strip() and not x.strip().startswith(("#", "|", "<"))]
    r["paras"] = len(paras)
    r["paras_mid_sentence"] = sum(1 for x in paras if len(x) >= 20 and HGC.match(x[-1]) and x[-1] not in "다요음함됨임")
    # 되살린 머리말·꼬리말·쪽번호 표식이 문장 중간에 끼었나: 표식 바로 앞 본문 덩어리가 한글로 끝나고, 표식 묶음 뒤가 한글로 시작
    blocks = re.split(r"\n\s*\n", t)
    inter = 0
    i = 0
    while i < len(blocks):
        b = blocks[i].strip()
        if b.startswith("<!-- revived:"):
            j = i
            while j < len(blocks) and blocks[j].strip().startswith("<!-- revived:"):
                j += 1
            prev = blocks[i-1].strip() if i > 0 else ""
            nxt = blocks[j].strip() if j < len(blocks) else ""
            if prev and nxt and HGC.match(prev[-1]) and prev[-1] not in "다요음함됨임" and HGC.match(nxt[0]):
                inter += 1
            i = j
        else:
            i += 1
    r["revived_inside_sentence"] = inter
    hl = re.findall(r"^(#{1,6}) ", t, flags=re.M)
    r["headings"] = {str(len(h)): hl.count(h) for h in set(hl)}
    return r

def main():
    out = sys.argv[1]
    jobs = []
    for s in SOURCES:
        op = os.path.join(ART, "raw", s, "origin.jsonl")
        if not os.path.exists(op):
            continue
        for ln in open(op, encoding="utf-8"):
            o = json.loads(ln)
            if o.get("role") == "data":
                jobs.append((s, o))
    with Pool(32) as pool, open(out, "w", encoding="utf-8") as f:
        for r in pool.imap_unordered(analyze, jobs, chunksize=8):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    main()
