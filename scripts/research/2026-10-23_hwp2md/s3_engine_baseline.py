"""표본 틀 각 파일에 rhwp 를 직접 돌린 기준선. 입력은 corpus 파일을 읽기만.
출력: work/research/2026-10-23_hwp2md/engine_out/<n>/ (md 쪽 파일), engine_baseline.jsonl
"""
import json, os, re, subprocess, sys, time, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as T

ROOT = "/DATA/police-model"; W = f"{ROOT}/work/research/2026-10-23_hwp2md"
RHWP = f"{ROOT}/work/tools/bin/rhwp"; TO = 60

def run(args):
    t = time.monotonic()
    try:
        p = subprocess.run(args, capture_output=True, timeout=TO)
        return p.returncode, time.monotonic() - t, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return "timeout", time.monotonic() - t, b"", b""

IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
def merge_span(pages):
    """쪽 k 끝 표 블록과 쪽 k+1 첫 표 블록이 같거나(행 단위) 접두 관계면 하나로 합친다 — 쪽 넘는 표 되풀이 제거 후보 규칙."""
    import s5_dup_tables as D
    out = []
    for md in pages:
        bl = D.table_blocks(md)
        if out and bl:
            prev_bl = D.table_blocks(out[-1])
            if prev_bl:
                a, b = prev_bl[-1].splitlines(), bl[0].splitlines()
                if a == b or (len(a) >= 3 and b[:len(a)] == a) or (len(b) >= 3 and a[:len(b)] == b):
                    longer = bl[0] if len(b) >= len(a) else prev_bl[-1]
                    i = out[-1].rfind(prev_bl[-1])
                    out[-1] = out[-1][:i] + longer + out[-1][i+len(prev_bl[-1]):]
                    j = md.find(bl[0]); md = md[:j] + md[j+len(bl[0]):]
        out.append(md)
    return out

PAGE_NO = re.compile(r"^\s*[-–]\s*\d+\s*[-–]\s*$")
def md_measure(md):
    imgs = len(IMG.findall(md)); md = IMG.sub("", md)
    body = "\n".join(l for l in md.splitlines() if not (T._SEP.match(l) and "|" in l))
    body = body.replace("<br>", " ").replace("|", " ")
    return dict(md_chars=len(md), md_nonspace=T.nonspace(body), md_tables=T.md_tables(md),
                md_pua=T.pua(md), md_page_no_lines=sum(1 for l in md.splitlines() if PAGE_NO.match(l)),
                md_jamo=sum(1 for ch in md if 0x1100 <= ord(ch) <= 0x11FF),
                md_nfc_changed=unicodedata.normalize("NFC", md) != md,
                md_html=len(re.findall(r"<(?!br>)[a-zA-Z/][^>]*>", md)), md_img_refs=imgs,
                md_heading_lines=sum(1 for l in md.splitlines() if l.startswith("#")),
                md_emph=md.count("**"))

def main():
    fr = [json.loads(l) for l in open(f"{W}/pilot_frame.jsonl", encoding="utf-8")]
    out = open(f"{W}/engine_baseline.jsonl", "w", encoding="utf-8")
    for i, r in enumerate(fr):
        src = f"{ROOT}/corpus/{r['path']}"
        od = f"{W}/engine_out/{i:03d}"; os.makedirs(od, exist_ok=True)
        rec = dict(n=i, id=r["id"], stratum=r["stratum"], format=r["format"], magic=r["magic"], size=r["size"], sha256=r["sha256"])
        rec["truth"] = T.truth(src)
        rc, dt, so, se = run([RHWP, "export-markdown", src, "-o", od, "--json"])
        rec.update(md_rc=rc, md_sec=round(dt, 4), md_err=se.decode("utf-8", "replace")[:300])
        pages = sorted(f for f in os.listdir(od) if f.endswith(".md"))
        ptxt = [open(os.path.join(od, f), encoding="utf-8", errors="replace").read() for f in pages]
        md = "\n".join(ptxt)
        rec["md_pages"] = len(pages)
        rec.update(md_measure(md))
        mm = md_measure("\n".join(merge_span(ptxt)))
        rec.update(merged_nonspace=mm["md_nonspace"], merged_tables=mm["md_tables"])
        rec["assets_bytes"] = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(od) for f in fs if not f.endswith(".md"))
        try:
            j = json.loads(so); rec["md_images"] = j.get("imageCount"); rec["md_pagecount"] = j.get("pageCount")
        except Exception:
            pass
        rc2, dt2, so2, se2 = run([RHWP, "export-tables", src, "--json"])
        rec.update(tbl_rc=rc2, tbl_sec=round(dt2, 4))
        try:
            j = json.loads(so2)
            rec["rhwp_tables_top"] = j.get("tableCount")
            def cnt(ts):
                n = 0
                for t in ts:
                    n += 1
                    for c in t.get("cells", []):
                        n += cnt(c.get("nested", []) or [])
                return n
            rec["rhwp_tables_all"] = cnt(j.get("tables", []))
        except Exception:
            rec["rhwp_tables_top"] = None
        rc3, dt3, so3, se3 = run([RHWP, "explain", src, "--json"])
        try:
            j = json.loads(so3)
            rec.update(ex_format=j.get("format"), ex_encrypted=j.get("encrypted"), ex_foot=j.get("footnoteCount"), ex_end=j.get("endnoteCount"), ex_pages=j.get("pageCount"))
        except Exception:
            rec["ex_err"] = (se3 or so3).decode("utf-8", "replace")[:200]
        out.write(json.dumps(rec, ensure_ascii=False) + "\n"); out.flush()
        print(i, r["stratum"], rc, round(dt, 3), rec.get("md_nonspace"), file=sys.stderr)

if __name__ == "__main__":
    main()
