"""① 기준 셈 맞춤 — s08(2026-10-23) 의 「glue_unrecorded」 낱말 셈을 그대로 다시 돌려 사례를 전부 꺼내고(s08 은 문서당 3건만 defects.tsv 에 씀),
각 사례 자리를 count4 의 이음매 판정(독립 텍스트층 글자 단위 짝)으로 다시 본다.

실행: nice -n 15 .venv/bin/python -I s03_reconcile_s08.py --art <dir> [...]
출력: work/research/2026-10-24_pdf2md_quality/s08_reconcile.tsv · s08_reconcile.json(표준 출력에도)
s08 셈(그대로): 쪽 글 = pilot_textlayer.jsonl(get_text_bounded — pdfium 이 만든 공백·줄바꿈 포함) 의 낱말 집합 tw.
  md 낱말 w(\\S+, 길이 ≥3, '<' 로 시작 안 함, tw 에 없음)를 앞에서부터 w[:k]·w[k:] 가 둘 다 tw 에 있는 첫 k 에서 자름 →
  그 자리가 line_ends 에 없으면 「붙음(기록 밖)」.
"""
import argparse, collections, difflib, glob, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count4 as C4  # noqa: E402
import tl_layer  # noqa: E402

TLJ = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline/pilot_textlayer.jsonl"
WR = C4.WR


def s08_hits(rec, T):
    md = rec.get("md") or ""
    le = set(rec.get("line_ends") or [])
    out = []
    for x in rec.get("page_map") or []:
        pg = x["page"]
        seg = md[x["start_char"]:x["end_char"]]
        tp = T.get(pg)
        if not tp:
            continue
        tls = unicodedata.normalize("NFC", tp["text"])
        tw = set(w for w in tls.split() if len(w) >= 1)
        for m in re.finditer(r"\S+", seg):
            w = m.group(0)
            if w in tw or len(w) < 3 or w.startswith("<"):
                continue
            for k in range(1, len(w)):
                if w[:k] in tw and w[k:] in tw:
                    off = x["start_char"] + m.start() + k
                    out.append({"page": pg, "off": off, "recorded": off in le, "word": f"{w[:k]}|{w[k:]}"})
                    break
    return out


def judge(rec, layers, hits):
    """각 사례 자리의 이음매를 count4 방식으로 판정."""
    md = rec["md"]
    le = set(rec.get("line_ends") or [])
    pm = {x["page"]: x for x in rec["page_map"]}
    by_page = collections.defaultdict(list)
    for h in hits:
        by_page[h["page"]].append(h)
    for pg, hs in by_page.items():
        x = pm[pg]
        L = layers.get(pg)
        mc, ms = C4.md_chars(md, x["start_char"], x["end_char"])
        idx = {e: i for i, (o, c, e) in enumerate(mc)}
        a = [C4.key(c) for _, c, _e in mc]
        bch = [C4.key(c[0]) for c in L["chars"]]
        sm = difflib.SequenceMatcher(None, a, bch, autojunk=False)
        pair = {}
        for i0, j0, size in sm.get_matching_blocks():
            for k in range(C4.CTX_MIN - 1, size - C4.CTX_MIN):
                pair[i0 + k] = j0 + k
        for h in hs:
            i = idx.get(h["off"])
            if i is None or i + 1 >= len(mc):
                h["judge"] = "md_자리_아님"
                continue
            if ms[i]:
                h["judge"] = "md_가름있음"
                continue
            j = pair.get(i)
            if j is None:
                h["judge"] = "짝없음(짧은 일치·순서 다름)"
                continue
            tsep = L["sep"][j]
            if tsep == "none":
                h["judge"] = "원문도_붙음(s08 거짓 양성)"
                continue
            if h["off"] in le:
                h["judge"] = "줄끝_기록됨"
                continue
            c1, c2 = L["chars"][j], L["chars"][j + 1]
            gap_em = dy_em = None
            if c1[2] > 0:
                gap_em = (c2[1][0] - c1[1][2]) * L["W"] / c1[2]
                dy_em = (c2[1][1] - c1[1][1]) * L["H"] / c1[2]
            ltok = rtok = 0
            q = j
            while q >= 0 and (q == j or L["sep"][q] == "none"):
                ltok += 1
                q -= 1
            q = j + 1
            while q < len(L["chars"]) and (q == j + 1 or L["sep"][q - 1] == "none"):
                rtok += 1
                q += 1
            seps = collections.Counter(L["sep"])
            rs = seps["raw"] / max(1, seps["raw"] + seps["gen"])
            around = "".join(c[0] for c in L["chars"][max(0, j - 5):j + 7])
            h["judge"] = "count4:" + C4.classify(tsep, gap_em, dy_em, ltok, rtok, c1[0] + c2[0], rs, around)
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--art", action="append", required=True)
    a = ap.parse_args()
    T = {}
    for l in open(TLJ, encoding="utf-8"):
        o = json.loads(l)
        T[o["path"]] = {p["page"]: p for p in o.get("pages", [])}
    rows = []
    summ = {}
    for d in a.art:
        name = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))["name"]
        recs = []
        for sh in sorted(glob.glob(os.path.join(d, "documents", "*.jsonl.zst"))):
            recs += C4.zread(sh)
        cnt = collections.Counter()
        first3 = 0
        for r in recs:
            if not r.get("md"):
                continue
            p = r["source_id"][4:]
            hits = [h for h in s08_hits(r, T.get(p, {})) if not h["recorded"]]
            first3 += min(3, len(hits))
            if not hits:
                continue
            doc = tl_layer.open_doc(os.path.join(C4.CORPUS, p))
            layers = {pg: tl_layer.read_page(doc, pg) for pg in sorted({h["page"] for h in hits})}
            for h in judge(r, layers, hits):
                cnt[h["judge"]] += 1
                rows.append({"art": name, "path": p, **h})
        summ[name] = {"s08_unrecorded_all": sum(cnt.values()), "s08_defects_tsv_rows(문서당 3건 자름)": first3, "judged": dict(cnt.most_common())}
    with open(f"{WR}/s08_reconcile.tsv", "w", encoding="utf-8") as fh:
        cols = ["art", "path", "page", "off", "word", "judge"]
        fh.write("\t".join(cols) + "\n")
        for x in rows:
            fh.write("\t".join(str(x[k]) for k in cols) + "\n")
    json.dump(summ, open(f"{WR}/s08_reconcile.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
