"""rhwp export-markdown 출력 품질 독립 대조(엔진 재실행 없음, engine_out 재사용).
순수 함수: merge_span_global(쪽 넘는 표 되풀이 제거 후보), src_text(원문 문단 텍스트), mid_word_breaks, injected_labels.
"""
import json, os, re, struct, sys, zipfile, zlib, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as T, s5_dup_tables as D
ROOT = "/DATA/police-model"; W = f"{ROOT}/work/research/2026-10-23_hwp2md"
HANGUL = re.compile(r"[가-힣]")
IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
SUBREF = re.compile(r"\[하위 표 [\d\-]+ 참조\]")
SUBHEAD = re.compile(r"^\*\*하위 표 .*\*\*\s*$", re.M)

def src_text(path):
    data = open(path, "rb").read(); k = T.sniff(data)
    if k == "ole":
        c = T.CFB(data); fh = c.read("FileHeader"); prop = struct.unpack_from("<I", fh, 36)[0]
        if prop & 6: return None
        out = []
        for p in sorted([p for p in c.paths if p.startswith("BodyText/Section")], key=lambda p: int(re.sub(r"\D", "", p) or 0)):
            raw = c.read(p); buf = zlib.decompress(raw, -15) if prop & 1 else raw
            out += [T.para_text(b) for t, l, b in T._records(buf) if t == 67]
        return "".join(out)
    if k == "zip":
        z = zipfile.ZipFile(path)
        if "word/document.xml" in z.namelist() or "xl/workbook.xml" in z.namelist(): return None
        out = []
        for n in sorted([n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)], key=lambda n: int(re.sub(r"\D", "", n))):
            x = z.read(n).decode("utf-8", "replace")
            for m in re.finditer(r"<hp:t(?:\s[^>]*)?>(.*?)</hp:t>|</hp:p>", x, re.S):
                out.append("\n" if m.group(1) is None else T._unesc(T._TAG.sub("", m.group(1))))
        return "".join(out)
    return None

def merge_span_global(pages):
    """쪽 k+1 의 첫 표 블록이 지금까지 낸 마지막 표 블록과 같거나 행 단위 접두 관계면, 긴 쪽 하나만 남긴다."""
    out = []; last = None  # (page_idx, block)
    for md in pages:
        bl = D.table_blocks(md)
        if bl and last is not None:
            a, b = last[1].splitlines(), bl[0].splitlines()
            if a == b or (len(a) >= 3 and b[:len(a)] == a) or (len(b) >= 3 and a[:len(b)] == b):
                if len(b) > len(a):
                    pi, blk = last; i = out[pi].rfind(blk); out[pi] = out[pi][:i] + bl[0] + out[pi][i+len(blk):]
                    last = (pi, bl[0])
                j = md.find(bl[0]); md = md[:j] + md[j+len(bl[0]):]
                bl = bl[1:]
        out.append(md)
        if bl: last = (len(out) - 1, bl[-1])
    return out

def clean_md(md):
    md = IMG.sub("", md); md = SUBREF.sub("", md); md = SUBHEAD.sub("", md)
    lines = [l for l in md.splitlines() if not (T._SEP.match(l) and "|" in l)]
    return "\n".join(lines).replace("<br>", " ").replace("|", " ")

def mid_word_breaks(md, src_nows):
    """표 밖 줄 i 끝 글자와 줄 i+1 첫 글자가 둘 다 한글이고, 두 어절을 붙인 문자열이 원문(공백 제거)에 있는 경우 = 낱말 중간 줄바꿈."""
    lines = [l for l in md.splitlines() if not l.lstrip().startswith("|")]
    n = tot = 0
    for a, b in zip(lines, lines[1:]):
        if not a.strip() or not b.strip(): continue
        tot += 1
        if a and b and HANGUL.match(a[-1]) and HANGUL.match(b.lstrip()[0]) and b[0] != " ":
            wa = a.split()[-1]; wb = b.split()[0]
            if (wa + wb) in src_nows: n += 1
    return n, tot

if __name__ == "__main__":
    R = [json.loads(l) for l in open(f"{W}/engine_baseline.jsonl", encoding="utf-8")]
    FR = [json.loads(l) for l in open(f"{W}/pilot_frame.jsonl", encoding="utf-8")]
    out = open(f"{W}/quality.jsonl", "w", encoding="utf-8")
    for r in R:
        if r["md_rc"] != 0: continue
        od = f"{W}/engine_out/{r['n']:03d}"
        pages = [open(os.path.join(od, f), encoding="utf-8").read() for f in sorted(os.listdir(od)) if f.endswith(".md")]
        merged = merge_span_global(pages); mmd = "\n".join(merged); raw = "\n".join(pages)
        s = src_text(f"{ROOT}/corpus/{FR[r['n']]['path']}")
        q = dict(n=r["n"], stratum=r["stratum"], format=r["format"])
        q["sub_labels"] = len(SUBREF.findall(raw)) + len(SUBHEAD.findall(raw))
        q["merged_tables"] = T.md_tables(mmd); q["truth_all"] = r["truth"].get("tables_all")
        cm = clean_md(mmd)
        q["merged_nonspace"] = T.nonspace(cm)
        q["src_nonspace"] = T.nonspace(s) if s is not None else None
        if s is not None:
            src_nows = re.sub(r"\s+", "", s)
            q["src_tokens"] = len(s.split()); q["md_tokens"] = len(cm.split())
            q["mid_word_breaks"], q["md_line_pairs"] = mid_word_breaks(mmd, src_nows)
            q["dot_space"] = (len(re.findall(r"\d\. \d", cm)), len(re.findall(r"\d\. \d", s)))
        out.write(json.dumps(q, ensure_ascii=False) + "\n")
    out.close()
    Q = [json.loads(l) for l in open(f"{W}/quality.jsonl", encoding="utf-8")]
    for g in ("hwp.", "hwpx."):
        qs = [q for q in Q if q["stratum"].startswith(g) and q.get("src_nonspace")]
        rat = [q["merged_nonspace"] / q["src_nonspace"] for q in qs]
        tr = [q["md_tokens"] / q["src_tokens"] for q in qs if q["src_tokens"]]
        print(g, "n", len(qs), "merged chars total", round(sum(q["merged_nonspace"] for q in qs) / sum(q["src_nonspace"] for q in qs), 3),
              "file>1.1", sum(x > 1.1 for x in rat), "file<0.9", sum(x < 0.9 for x in rat),
              "| tables merged==truth_all", sum(q["merged_tables"] == q["truth_all"] for q in qs), "/", len(qs),
              "| tokens md/src med", round(st.median(tr), 3), "total", round(sum(q["md_tokens"] for q in qs) / sum(q["src_tokens"] for q in qs), 3),
              "| mid-word breaks", sum(q["mid_word_breaks"] for q in qs), "of line pairs", sum(q["md_line_pairs"] for q in qs), "files", sum(q["mid_word_breaks"] > 0 for q in qs),
              "| sub_labels", sum(q["sub_labels"] for q in qs), "files", sum(q["sub_labels"] > 0 for q in qs),
              "| 'd. d' md/src", sum(q["dot_space"][0] for q in qs), sum(q["dot_space"][1] for q in qs))
        for q in qs:
            x = q["merged_nonspace"] / q["src_nonspace"]
            if x > 1.1 or x < 0.9 or q["merged_tables"] != q["truth_all"]:
                print("   ", q["n"], round(x, 2), q["src_nonspace"], q["merged_nonspace"], "tbl", q["truth_all"], q["merged_tables"])
