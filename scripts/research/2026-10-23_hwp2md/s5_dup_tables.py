"""export-markdown 쪽 파일에서 「쪽을 넘는 표가 쪽마다 통째로 되풀이」를 잰다(순수 함수 table_blocks·dedupe_pages)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as T
W = "/DATA/police-model/work/research/2026-10-23_hwp2md"

def table_blocks(md):
    """연속한 '|' 시작 줄 묶음 = 표 블록(구분선 포함)."""
    blocks, cur = [], []
    for l in md.splitlines():
        if l.lstrip().startswith("|"):
            cur.append(l)
        else:
            if cur: blocks.append("\n".join(cur)); cur = []
    if cur: blocks.append("\n".join(cur))
    return blocks

def dedupe_pages(pages):
    """앞 쪽에 이미 나온 표 블록과 같거나(=) 앞 블록을 접두로 품은(⊃) 블록을 센다. 반환 (같음, 확장, 남길 표 수)."""
    seen = []; same = ext = 0; keep = 0
    for md in pages:
        for b in table_blocks(md):
            if b in seen: same += 1; continue
            if any(b.startswith(s.rsplit("\n", 1)[0]) for s in seen if s.count("\n") >= 2): ext += 1
            seen.append(b); keep += 1
    return same, ext, keep

if __name__ == "__main__":
    R = [json.loads(l) for l in open(f"{W}/engine_baseline.jsonl", encoding="utf-8")]
    tot = dict(files=0, dupfiles=0, same=0, ext=0)
    for r in R:
        if r["md_rc"] != 0: continue
        od = f"{W}/engine_out/{r['n']:03d}"
        pages = [open(os.path.join(od, f), encoding="utf-8").read() for f in sorted(os.listdir(od)) if f.endswith(".md")]
        same, ext, keep = dedupe_pages(pages)
        tot["files"] += 1
        if same or ext:
            tot["dupfiles"] += 1; tot["same"] += same; tot["ext"] += ext
            print(r["n"], r["stratum"], "pages", len(pages), "md_tables", r["md_tables"], "truth_top", r["truth"].get("tables_top"), "dup_same", same, "dup_prefix_ext", ext, "keep", keep)
    print(tot)

def span_dups(pages):
    """쪽 k 의 마지막 표 블록과 쪽 k+1 의 첫 표 블록이 같거나 앞 것이 뒤 것의 접두(행 단위)인 경우 = 쪽 넘는 표 되풀이 후보."""
    n = 0; prev_last = None
    for md in pages:
        bl = table_blocks(md)
        if bl and prev_last is not None:
            a, b = prev_last.splitlines(), bl[0].splitlines()
            if a == b or (len(a) >= 3 and b[:len(a)] == a) or (len(b) >= 3 and a[:len(b)] == b):
                n += 1
        prev_last = bl[-1] if bl else None
    return n
