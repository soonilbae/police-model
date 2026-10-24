"""세로 한 줄 입력 기준선 — law/precedent/admrul text_jsonl 전수 프로파일(읽기만).
실행: .venv/bin/python -I profile_text.py <out_dir>
"""
import sys, io, json, glob, re, hashlib, unicodedata, statistics
from collections import Counter, defaultdict
from multiprocessing import Pool
import zstandard

B = "/DATA/police-model/output/ingest/"
SRCS = {"law": "law-text", "precedent": "precedent-text", "admrul": "admrul-text"}

ART_H = re.compile(r"^## (제(\d+)조(?:의(\d+))?)\s?(?:\(([^)\n]*)\))?(.*)$")
H2 = re.compile(r"^(#{1,6}) (.*)$", re.M)
CASE_NO = re.compile(r"(\d{2,4})\s?([가-힣]{1,4})\s?(\d{1,7})")
PAGE_MARK = re.compile(r"(?:^|\n)\s*-\s*\d+\s*-\s*(?:\n|$)")
HANGUL = re.compile(r"[가-힣]")

def norm_hash(t):
    t = unicodedata.normalize("NFC", t)
    t = re.sub(r"\s+", " ", t).strip()
    return hashlib.sha256(t.encode()).hexdigest()[:16]

def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)

def shape(h):
    s = re.sub(r"\d+", "N", h)
    s = re.sub(r"\(([^)]*)\)", "(…)", s)
    return s[:40]

def polarity(jumun):
    j = jumun.replace(" ", "")
    tags = []
    if "파기" in j: tags.append("파기")
    if "환송" in j: tags.append("환송")
    if "이송" in j: tags.append("이송")
    if "상고를기각" in j or "상고를모두기각" in j or "상고들을기각" in j or "상고를각기각" in j: tags.append("상고기각")
    if "항소를기각" in j or "항소를모두기각" in j or "항소들을기각" in j: tags.append("항소기각")
    if "재항고를기각" in j or "항고를기각" in j: tags.append("(재)항고기각")
    if "각하" in j: tags.append("각하")
    if "무죄" in j: tags.append("무죄")
    if re.search(r"징역|벌금|금고|구류|과료", j): tags.append("형선고")
    if "청구를기각" in j or "청구를모두기각" in j: tags.append("청구기각")
    if re.search(r"취소한다", j): tags.append("취소")
    if "지급하라" in j: tags.append("지급명령")
    return tags

def work(args):
    src, path = args
    A = defaultdict(Counter)
    lens = defaultdict(list)
    rows = []          # per-record small tuples for cross analysis
    ids = []
    with open(path, "rb") as fh:
        r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")
        for line in r:
            o = json.loads(line)
            m = o.get("metadata", {})
            k = m.get("doc_kind")
            t = o["text"]
            ids.append(o["id"])
            A["n"][k] += 1
            for key in o: A["top_keys"][key] += 1
            for key in m: A["meta_keys:" + k][key] += 1
            src_ = m.get("src") or {}
            for key, v in src_.items():
                A["src_keys:" + k][key] += 1
                if v in (None, ""): A["src_empty:" + k][key] += 1
            A["doc_role"][(k, m.get("doc_role"))] += 1
            tr = m.get("triage") or {}
            for f in tr.get("flags") or []: A["flags"][(k, f)] += 1
            if tr.get("exclude_reason"): A["exclude"][(k, tr["exclude_reason"])] += 1
            if tr.get("dup_group"): A["dup_group_docs"][k] += 1
            A["render"][json.dumps(m.get("render"), ensure_ascii=False)] += 1
            lens[k].append(len(t))
            # NFC
            if not unicodedata.is_normalized("NFC", t): A["nfc_bad_text"][k] += 1
            if any(not unicodedata.is_normalized("NFC", s) for s in strings(m)): A["nfc_bad_meta"][k] += 1
            if PAGE_MARK.search(t): A["page_mark_docs"][k] += 1
            if "<!--" in t: A["html_comment_docs"][k] += 1
            toks = [w for w in t.split() if HANGUL.search(w)]
            if toks:
                ml = sum(map(len, toks)) / len(toks)
                if ml > 4.5 and len(toks) >= 20: A["eojeol_gt45"][k] += 1
            # headings
            heads = H2.findall(t)
            for lv, h in heads:
                if src == "precedent":
                    if len(h) <= 20: A["prec_heads"][(len(lv), h)] += 1
                else:
                    A["head_shape:" + k][(len(lv), shape(h))] += 1
            nh = norm_hash(t)
            rec = {"id": o["id"], "k": k, "h": nh, "len": len(t), "dg": tr.get("dup_group"),
                   "ex": tr.get("exclude_reason")}
            if src in ("law", "admrul"):
                arts = []
                cur = None
                body_lines = []
                def flush():
                    if cur is not None:
                        arts.append((cur[0], cur[1], cur[2], "\n".join(body_lines).strip()))
                for ln in t.split("\n"):
                    mm = ART_H.match(ln)
                    if mm:
                        flush()
                        cur = (mm.group(1), mm.group(4), mm.group(5).strip())
                        body_lines = []
                    elif ln.startswith("## ") or ln.startswith("# "):
                        flush(); cur = None; body_lines = []
                    elif cur is not None:
                        body_lines.append(ln)
                flush()
                if k.endswith("_main"):
                    A["main_has_article"][bool(arts)] += 1
                    na = len(arts)
                    A["art_per_doc_hist"][min(na, 200) // 10 * 10] += 1
                    numbers = [a[0] for a in arts]
                    if len(set(numbers)) != len(numbers): A["main_dup_article_numbers"]["docs"] += 1
                    for no, title, rest, body in arts:
                        A["art"]["total"] += 1
                        if title is None: A["art"]["no_title"] += 1
                        elif title.strip() == "": A["art"]["empty_title"] += 1
                        if rest: A["art"]["trailing_after_title"] += 1
                        if "삭제" in (rest or "") or re.fullmatch(r"\s*삭제\s*(<[^>]*>)?\s*", body or "") :
                            A["art"]["deleted"] += 1
                        elif len(body) == 0: A["art"]["empty_body"] += 1
                        else:
                            bl = len(body)
                            lens["art_body:" + src].append(bl)
                            if 40 <= bl <= 1500 and title: A["art"]["cloze_ok_40_1500_titled"] += 1
                            if title: A["art"]["titled_nonempty"] += 1
                            if re.search(r"제\d+조", body): A["art"]["body_cites_other_article"] += 1
                    rec["arts"] = [(a[0], a[1]) for a in arts]
                    if src == "law":
                        rec["name"] = src_.get("법령명_한글"); rec["abbr"] = src_.get("법령명약칭")
                        rec["lawid"] = src_.get("법령ID"); rec["key"] = src_.get("법령키")
                        rec["kind"] = src_.get("법종구분")
                        rec["dept"] = src_.get("소관부처")
                    else:
                        rec["name"] = src_.get("행정규칙명"); rec["rid"] = src_.get("행정규칙ID")
                        rec["ser"] = src_.get("행정규칙일련번호"); rec["dept"] = src_.get("소관부처명")
                        rec["kind"] = src_.get("행정규칙종류"); rec["fmt"] = src_.get("조문형식여부")
                        rec["cur"] = src_.get("현행여부")
                else:
                    rec["key"] = src_.get("법령키") or src_.get("행정규칙일련번호")
            else:
                secs = {}
                cur = None
                for ln in t.split("\n"):
                    mm = re.match(r"^(#{2,3}) (.+)$", ln)
                    if mm:
                        cur = mm.group(2).strip(); secs.setdefault(cur, [])
                    elif cur is not None:
                        secs[cur].append(ln)
                secs = {kk: "\n".join(v).strip() for kk, v in secs.items()}
                for s in ("판시사항", "판결요지", "참조조문", "참조판례", "전문", "주문", "이유", "원심판결", "전문(全文)"):
                    if s in secs and secs[s]: A["prec_sec_nonempty"][s] += 1
                ps = secs.get("판시사항", "")
                if ps:
                    if re.search(r"\((적극|소극)\)", ps): A["prec_pansi"]["적극소극_marker"] += 1
                    A["prec_pansi"]["적극"] += len(re.findall(r"\(적극\)", ps))
                    A["prec_pansi"]["소극"] += len(re.findall(r"\(소극\)", ps))
                    A["prec_pansi"]["items_가나"] += len(re.findall(r"(?:^|\n)\s*\[\d+\]|(?:^|\n)\s*[가-하]\.", ps))
                ju = secs.get("주문", "")
                pol = polarity(ju) if ju else ["주문없음"]
                A["prec_polarity"][tuple(pol) if pol else ("미분류",)] += 1
                for p in pol: A["prec_polarity_tag"][p] += 1
                ref = src_.get("참조조문")
                A["prec_ref_present"][bool(ref)] += 1
                ws = src_.get("원심판결") if "원심판결" in src_ else None
                orig = secs.get("원심판결", "")
                rec.update({"case": src_.get("사건번호"), "court": src_.get("법원명"),
                            "date": src_.get("선고일자"), "ser": src_.get("판례정보일련번호"),
                            "ref": ref, "orig": orig[:300], "pol": pol,
                            "ctype": src_.get("사건종류명"), "ptype": src_.get("판결유형"),
                            "has_pansi": bool(ps), "has_yoji": bool(secs.get("판결요지")),
                            "ju": ju[:200], "refprec": src_.get("참조판례")})
            rows.append(rec)
    return src, path, A, dict(lens), rows, ids

def pct(xs, ps=(0, 1, 5, 25, 50, 75, 95, 99, 100)):
    if not xs: return {}
    xs = sorted(xs); n = len(xs)
    return {f"p{p}": xs[min(n - 1, int(p / 100 * n))] for p in ps} | {"mean": round(sum(xs) / n, 1), "n": n}

def main():
    out = sys.argv[1]
    jobs = []
    for s, d in SRCS.items():
        for f in sorted(glob.glob(B + d + "/*/documents/shard_*.jsonl.zst")):
            jobs.append((s, f))
    with Pool(min(len(jobs), 24)) as p:
        res = p.map(work, jobs)
    agg = {s: defaultdict(Counter) for s in SRCS}
    L = {s: defaultdict(list) for s in SRCS}
    rows = {s: [] for s in SRCS}
    order = {s: [] for s in SRCS}
    for s, path, A, lens, rr, ids in sorted(res, key=lambda x: x[1]):
        for kk, c in A.items(): agg[s][kk].update(c)
        for kk, v in lens.items(): L[s][kk].extend(v)
        rows[s].extend(rr); order[s].extend(ids)
    rep = {}
    for s in SRCS:
        ids = order[s]
        r = {kk: {str(a): b for a, b in sorted(c.items(), key=lambda x: -x[1])[:60]} for kk, c in agg[s].items()}
        r["id_unique"] = len(set(ids)) == len(ids)
        r["id_sorted"] = ids == sorted(ids)
        r["len"] = {kk: pct(v) for kk, v in L[s].items()}
        # 정규화 해시 중복
        hc = Counter(x["h"] for x in rows[s])
        r["normhash_dup_groups"] = sum(1 for v in hc.values() if v > 1)
        r["normhash_dup_docs"] = sum(v for v in hc.values() if v > 1)
        r["normhash_dup_extra"] = sum(v - 1 for v in hc.values() if v > 1)
        hk = defaultdict(Counter)
        for x in rows[s]:
            if hc[x["h"]] > 1: hk[x["k"]][x["h"]] += 1
        r["normhash_dup_docs_by_kind"] = {kk: sum(v.values()) for kk, v in hk.items()}
        # dup_group vs normhash
        dg = Counter(x["dg"] for x in rows[s] if x["dg"])
        r["triage_dup_groups"] = len(dg); r["triage_dup_docs"] = sum(dg.values())
        rep[s] = r
    json.dump({"rep": rep}, open(out + "/profile_text.json", "w"), ensure_ascii=False, indent=1)
    # rows for cross analysis
    import pickle
    pickle.dump(rows, open(out + "/rows.pkl", "wb"))
    print("ok")

if __name__ == "__main__":
    main()
