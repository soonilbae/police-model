"""pdf2md 품질 4건 셈(data-engineer, 2026-10-24 — 사람 결정 D2-0216 ③ 의 수정 후 판정 기준). 제품 코드 import 없음, 읽기만.

실행: nice -n 15 .venv/bin/python -I count4.py --art <md_docs 산출물 디렉터리> [--art …] [--out <json>] [--cases <tsv>] [--workers 8]
  기본 --out  work/research/2026-10-24_pdf2md_quality/count4.json
       --cases work/research/2026-10-24_pdf2md_quality/count4_cases.tsv (사례 전부 — 잘라 내지 않음)
입력: 산출물(manifest·measures·resolved_config·documents), 원천 PDF(corpus/ + source_id 상대 경로), 정답지
  work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl(④ 의 기대값 — 없으면 null).

① glue — 「줄끝 기록 밖에서 붙은 낱말」: md 의 이웃한 두 공백 아닌 글자(사이에 공백·태그 없음)가 독립 텍스트층에서 연달아 있는
   두 글자이고 텍스트층에서는 그 사이에 가름(줄바꿈·공백)이 있었는데, 그 자리(앞 글자 바로 뒤 오프셋)가 line_ends 에 없음.
   md ↔ 텍스트층 짝은 쪽마다 difflib 최장 일치 블록(NFKC 글자 단위) — 일치 블록 안의 이음매만 판정(블록 경계는 「짝 없음」으로 셈).
   분류(텍스트층 가름 종류 × 자리): line(줄 바뀜 미기록) · raw(줄 안 원문 공백 글자를 잃음) · gen(줄 안 pdfium 간격 공백만 — 원문 공백 글자 없음)
   · rawnl(원문 줄바꿈 글자) × 자리(표 칸·본문 블록 kind) — 기준 셈 = line + raw + rawnl(원문에 있던 가름을 잃음).
   gen 은 따로 셈(원문 글자가 없으므로 계약 「없던 공백은 만들지 않음」과 부딪힘 — 사람·계약 판단).
② band — 본문에 남은 머리말·꼬리말: hf_rule.band_blocks(R1 = 엔진이 같은 문서 다른 쪽에서 header·footer·page_number 로 분류한 글과
   같은 글의 본문 블록이 쪽 위·아래 띠에 있음, R2 = 같은 자리 되풀이 ≥3쪽 — 숫자는 '#' 로 접지 않은 정확한 글만).
③ parts_in_body — 문서 단위 검사 격리 수(failure.code 별) + 격리 문서의 걸린 글이 그 쪽 텍스트층에 몇 번 있나(≥2 = 원문 반복 → 검사 오탐)
   + 변환된 문서에서 같은 판정(글 일치)을 다시 걸었을 때 원문 반복/진짜 중복 수.
④ revive — kci run 의 revive_prior_ocr_only 값, 레코드 flag prior_ocr_only 수, measure 값, 정답지 기대(옛 표지 수·되살릴 수).
"""
import argparse, ast, collections, difflib, glob, html, json, os, re, sys, unicodedata
from multiprocessing import Pool

import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hf_rule  # noqa: E402
import tl_layer  # noqa: E402

BASE = "/DATA/police-model"
CORPUS = f"{BASE}/corpus"
WR = f"{BASE}/work/research/2026-10-24_pdf2md_quality"
TRUTH = f"{BASE}/work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl"
SEL = f"{BASE}/recipes/police/pilots/pdf2md_pilot_2026-10.tsv"
TAG = re.compile(r"<!-- figure: \d+ -->|</?(?:table|tr|td|th)(?:\s[^>]*)?>")
ENT = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"'}
LINE_CAUSES = ["line_unrecorded", "visual_line_no_newline"]
SPACE_CAUSES = ["lost_raw_space", "pdfium_gap_space_nospace_pdf", "pdfium_gap_space_other"]
BENIGN_CAUSES = ["letterspaced", "symbols_only"]
CTX_MIN = 3  # 이음매 양쪽 일치 글자 수 하한
FORBID = {"header", "footer", "page_number", "footnote", "margin_note"}


def zread(p):
    raw = zstandard.ZstdDecompressor().stream_reader(open(p, "rb")).read()
    return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]


def md_chars(md, a, b):
    """md[a:b] 의 공백 아닌 본문 글자 [(오프셋, 글자, 끝 오프셋)] 와 이웃 사이 가름 여부 [bool](공백·줄바꿈·태그·주석이 끼면 True).
    끝 오프셋 = 그 글자를 나타낸 md 글의 끝(엔티티 &gt; 면 4글자 뒤) — 줄끝 기록 위치와 맞춤."""
    out, sep = [], []
    pend = False
    i = a
    line_start = True
    while i < b:
        m = TAG.match(md, i)
        if m and m.end() <= b:
            pend = True
            i = m.end()
            line_start = False
            continue
        c = md[i]
        if c == "&":
            hit = next((e for e in ENT if md.startswith(e, i)), None)
            if hit:
                if out:
                    sep.append(pend)
                out.append((i, ENT[hit], i + len(hit)))
                pend = False
                i += len(hit)
                line_start = False
                continue
        if line_start:
            mh = re.match(r"#{1,6} ", md[i:i + 8])
            if mh:
                i += len(mh.group(0))
                pend = True
                line_start = False
                continue
            if c == "\\" and i + 1 < b and md[i + 1] in "#`":
                i += 1
                line_start = False
                continue
        if c.isspace():
            pend = True
            line_start = c == "\n"
            i += 1
            continue
        if out:
            sep.append(pend)
        out.append((i, c, i + 1))
        pend = False
        line_start = False
        i += 1
    return out, sep


def key(c):
    return unicodedata.normalize("NFKC", c)


def is_hangul(ch):
    return "가" <= ch <= "힣"


def classify(tsep, gap_em, dy_em, ltok, rtok, pair, raw_share, around=""):
    """붙은 이음매 하나의 원인 분류(순수 함수 — 규칙 후보의 근거). 우선순위 순.
    line_unrecorded        pdfium 줄바꿈이 있었는데 line_ends 에 없음(결함 — 기록 누락)
    visual_line_no_newline 눈으로는 줄이 바뀌었는데(다음 글자가 1em 넘게 아래 또는 3em 넘게 왼쪽) pdfium 이 줄바꿈을 만들지 않음 —
                           가름은 줄끝 하이픈·공백 글리프(U+0002 등). 낱말은 대개 맞음(엔진이 하이픈을 뺌), line_ends 만 빠짐
    symbols_only           이음매 앞뒤 12글자에 문자(한글·라틴·숫자)가 하나도 없음 — 글자 빠짐 문서의 문장부호 찌꺼기(낱말이 아님)
    letterspaced           한글 한 글자씩 벌려 쓴 조판(양쪽 토막이 한 글자, 예 「구 분」「항 목」) — 엔진이 붙인 쪽이 낱말로 맞음
    lost_raw_space         줄 안 원문 공백 글자를 잃음(결함 — 원문에 있던 공백)
    pdfium_gap_space_nospace_pdf  원문 공백 글자가 거의 없는 쪽(쪽의 원문 공백 몫 < 0.2)에서 pdfium 이 간격으로 만든 공백 — 낱말 경계(결함 후보)
    pdfium_gap_space_other        그 밖의 pdfium 간격 공백(원문 공백 글자가 있는 쪽 — 판단 보류)"""
    if tsep == "line":
        return "line_unrecorded"
    if (dy_em is not None and dy_em > 1.0) or (gap_em is not None and gap_em < -3.0):
        return "visual_line_no_newline"
    if not any(c.isalnum() for c in (around or pair)):
        return "symbols_only"
    if ltok == 1 and rtok <= 2 and all(is_hangul(c) for c in pair):
        return "letterspaced"
    if tsep in ("raw", "rawnl"):
        return "lost_raw_space"
    if raw_share < 0.2:
        return "pdfium_gap_space_nospace_pdf"
    return "pdfium_gap_space_other"


def block_of(blocks, off):
    lo, hi = 0, len(blocks) - 1
    while lo <= hi:
        m = (lo + hi) // 2
        bl = blocks[m]
        if off < bl["start_char"]:
            hi = m - 1
        elif off >= bl["end_char"]:
            lo = m + 1
        else:
            return bl
    return None


def one_doc(args):
    art_name, rec = args
    md = rec.get("md") or ""
    path = rec["source_id"][4:]
    res = {"path": path, "art": art_name, "junctions": collections.Counter(), "glue": collections.Counter(), "cases": [],
           "inserted_spaces": 0, "unaligned_pages": 0, "glue_cat": collections.Counter(), "pib": collections.Counter(), "pib_cases": []}
    fail = rec.get("failure") or {}
    pm = rec.get("page_map") or []
    pages_needed = [x["page"] for x in pm]
    m = re.match(r"쪽 (\d+): (\w+) 글이 본문 블록에 있음\((['\"].*['\"])\)", fail.get("detail") or "")
    if fail.get("code") == "doc_check:pdf2md.no_parts_in_body" and m:
        pages_needed.append(int(m.group(1)))
    if not pages_needed:
        return res
    try:
        doc = tl_layer.open_doc(os.path.join(CORPUS, path))
    except Exception as e:  # noqa: BLE001
        res["error"] = f"{type(e).__name__}: {e}"[:200]
        return res
    layers = {}
    for p in sorted(set(pages_needed)):
        try:
            layers[p] = tl_layer.read_page(doc, p)
        except Exception as e:  # noqa: BLE001
            layers[p] = None
            res.setdefault("page_errors", []).append(p)
    tlstr = {p: "".join(key(c[0]) for c in L["chars"]) for p, L in layers.items() if L}
    # ③ 격리 문서: 걸린 글이 그 쪽 텍스트층에 몇 번
    if m:
        pg, role = int(m.group(1)), m.group(2)
        try:
            t = ast.literal_eval(m.group(3))  # 제품 detail 은 repr(글[:30])
        except Exception:  # noqa: BLE001
            t = m.group(3)[1:-1]
        tk = "".join(key(c) for c in t if not c.isspace())
        n = tlstr.get(pg, "").count(tk) if tk else 0
        res["pib"]["failed_doc_text_in_layer_" + (">=2" if n >= 2 else str(n))] += 1
        res["pib_cases"].append({"path": path, "page": pg, "role": role, "text": t, "layer_count": n, "failed": True})
    if not md:
        return res
    le = set(rec.get("line_ends") or [])
    blocks = sorted(rec.get("blocks") or [], key=lambda x: x["start_char"])
    tables = [(x["start_char"], x["end_char"]) for x in rec.get("tables") or []]
    flags = {x["page"]: set(x.get("flags") or []) for x in pm}
    # ③ 변환된 문서에도 같은 판정(글 일치) — 원문 반복인가
    body_t = collections.defaultdict(list)
    for bl in blocks:
        t = "".join(hf_rule._plain(md[bl["start_char"]:bl["end_char"]]).split())
        if t:
            body_t[bl["page"]].append(t)
    for pp in rec.get("page_parts") or []:
        if pp.get("role") in FORBID:
            t = "".join((pp.get("text") or "").split())
            if t and t in body_t.get(pp["page"], []):
                tk = "".join(key(c) for c in t)
                n = tlstr.get(pp["page"], "").count(tk)
                res["pib"]["converted_doc_text_match_layer_" + (">=2" if n >= 2 else str(n))] += 1
                res["pib_cases"].append({"path": path, "page": pp["page"], "role": pp["role"], "text": pp["text"][:80],
                                         "layer_count": n, "failed": False})
    # ① 이음매
    page_sep = {}
    for x in pm:
        L = layers.get(x["page"])
        if not L:
            continue
        mc, ms = md_chars(md, x["start_char"], x["end_char"])
        a = [key(c) for _, c, _e in mc]
        bch = [key(c[0]) for c in L["chars"]]
        if not a or not bch:
            continue
        sm = difflib.SequenceMatcher(None, a, bch, autojunk=False)
        for i0, j0, size in sm.get_matching_blocks():
            # 이음매 양쪽에 일치 글자가 CTX_MIN 개 이상 있어야 판정(짧은 일치 블록의 엉뚱한 짝을 막음) — 나머지는 짝 없음
            res["junctions"]["unjudged_short_block"] += max(0, size - 1) - max(0, size - 2 * CTX_MIN + 1)
            for k in range(CTX_MIN - 1, size - CTX_MIN):
                i, j = i0 + k, j0 + k
                tsep = L["sep"][j]
                msep = ms[i]
                off_next = mc[i][2]  # 앞 글자(엔티티면 그 끝) 바로 뒤
                rec_le = off_next in le
                res["junctions"][f"tl_{tsep}|md_{'sep' if msep else ('le' if rec_le else 'glued')}"] += 1
                if msep and tsep == "none" and mc[i + 1][0] - mc[i][2] >= 1 and md[mc[i][2]:mc[i + 1][0]].strip() == "":
                    res["inserted_spaces"] += 1
                if msep or rec_le or tsep == "none":
                    continue
                bl = block_of(blocks, mc[i][0])
                in_tab = any(s <= mc[i][0] < e for s, e in tables)
                where = "table_cell" if in_tab else (bl["kind"] if bl else "?")
                res["glue"][f"{tsep}|{where}"] += 1
                c1, c2 = L["chars"][j], L["chars"][j + 1]
                gap_em = dy_em = None
                if c1[2] > 0:
                    gap_em = round((c2[1][0] - c1[1][2]) * L["W"] / c1[2], 3)
                    dy_em = round((c2[1][1] - c1[1][1]) * L["H"] / c1[2], 3)
                ltok = rtok = 0
                q = j
                while q >= 0 and (q == j or L["sep"][q] == "none"):
                    ltok += 1
                    q -= 1
                q = j + 1
                while q < len(L["chars"]) and (q == j + 1 or L["sep"][q - 1] == "none"):
                    rtok += 1
                    q += 1
                seps_pg = page_sep.setdefault(x["page"], collections.Counter(L["sep"]))
                raw_share = round(seps_pg["raw"] / max(1, seps_pg["raw"] + seps_pg["gen"]), 3)
                around = "".join(c[0] for c in L["chars"][max(0, j - 5):j + 7])
                cat = classify(tsep, gap_em, dy_em, ltok, rtok, c1[0] + c2[0], raw_share, around)
                res["glue_cat"][cat] += 1
                lo = max(x["start_char"], mc[i][0] - 8)
                hi = min(x["end_char"], mc[i + 1][0] + 9)
                ctx = (md[lo:mc[i][2]] + "|" + md[mc[i][2]:hi]).replace("\n", "⏎")
                res["cases"].append({"art": art_name, "path": path, "page": x["page"], "off": off_next, "class": tsep,
                                     "where": where, "respaced_page": "respaced" in flags.get(x["page"], set()), "spacing_fail_page": "spacing_fail" in flags.get(x["page"], set()),
                                     "ctx": ctx, "pair": c1[0] + c2[0],
                                     "script": ("hangul" if all("가" <= ch <= "힣" for ch in c1[0] + c2[0]) else
                                                "latin_digit" if all(ch.isascii() and ch.isalnum() for ch in c1[0] + c2[0]) else "mixed"),
                                     "tl_line_same": L["line"][j] == L["line"][j + 1], "gap_em": gap_em, "dy_em": dy_em, "ltok": ltok, "rtok": rtok,
                                     "page_raw_space_share": raw_share, "cat": cat, "sepch": L["sepch"][j],
                                     "tl_ctx": "".join(c[0] for c in L["chars"][max(0, j - 6):j + 1]) + "|" + "".join(c[0] for c in L["chars"][j + 1:j + 7])})
        if len(sm.get_matching_blocks()) > max(50, len(a) // 20):
            res["unaligned_pages"] += 1
    return res


def revive_verdict(source, param, flagged, rev_keys, exp):
    """④ 판정 글(사람이 읽는 한 줄). kci run 이 아니면 해당 없음."""
    if source != "kci":
        return "해당 없음(kci run 아님)"
    want = None if exp is None else exp["impl_rule_on_pdfium_flags"]
    recorded = flagged > 0 or bool(rev_keys)
    if param is True and not recorded:
        base = "되살림 켜짐인데 옛 표지·되살린 수를 기록하지 않음(셈 안 함)"
    elif param is False:
        base = f"옛 규칙 적용(되살림 꺼짐) — 표지 {flagged}건"
    else:
        base = f"되살림 켜짐 — 표지 {flagged}건·되살림 measure {sorted(rev_keys) or '없음'}"
    if want == 0:
        return base + " · 표본에 옛 표지 문서가 0 이라 기록이 맞는지 판정할 수 없음(정답지 기대 0)"
    if want is not None:
        return base + f" · 정답지 기대 표지 {want}건 — {'일치' if flagged == want else '불일치'}"
    return base


def load_truth():
    if not os.path.exists(TRUTH):
        return None
    sel = set()
    for l in open(SEL, encoding="utf-8"):
        if not l.startswith("#") and not l.startswith("source\t"):
            sel.add(l.split("\t")[1])
    t = {}
    for l in open(TRUTH, encoding="utf-8"):
        o = json.loads(l)
        if o["path"] in sel:
            t[o["path"]] = o
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--art", action="append", required=True)
    ap.add_argument("--out", default=f"{WR}/count4.json")
    ap.add_argument("--cases", default=f"{WR}/count4_cases.tsv")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    truth = load_truth()
    report = {"artifacts": [], "rule": "count4 판 1(2026-10-24)"}
    all_cases, all_pib, all_band = [], [], []
    for d in a.art:
        man = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
        meas = json.load(open(os.path.join(d, "measures.json"), encoding="utf-8"))
        rc = json.loads("".join(l for l in open(os.path.join(d, "resolved_config.yaml"), encoding="utf-8") if not l.startswith("#")))
        P = rc.get("params", {})
        recs = []
        for sh in sorted(glob.glob(os.path.join(d, "documents", "*.jsonl.zst"))):
            recs += zread(sh)
        name = man.get("name")
        with Pool(a.workers) as pool:
            outs = pool.map(one_doc, [(name, r) for r in recs], chunksize=1)
        glue = collections.Counter(); junc = collections.Counter(); pib = collections.Counter(); gcat = collections.Counter()
        cause_docs = collections.defaultdict(set)
        ins = 0; unal = 0; docs_glue = collections.Counter()
        for o in outs:
            for cc in o["cases"]:
                cause_docs[cc["cat"]].add(o["path"])
            gcat.update(o["glue_cat"]); glue.update(o["glue"]); junc.update(o["junctions"]); pib.update(o["pib"]); ins += o["inserted_spaces"]; unal += o["unaligned_pages"]
            all_cases += o["cases"]; all_pib += o["pib_cases"]
            for c in o["cases"]:
                docs_glue[c["class"]] += 0
            if any(c["class"] in ("line", "raw", "rawnl") for c in o["cases"]):
                docs_glue["docs_with_lost_separator"] += 1
        by_class = collections.Counter(); by_where = collections.Counter()
        for k, v in glue.items():
            c, w = k.split("|")
            by_class[c] += v
            by_where[k] += v
        lost = sum(v for k, v in by_class.items() if k in ("line", "raw", "rawnl"))
        # ② 띠
        band = collections.Counter(); band_docs = set(); band_kind = collections.Counter()
        for r in recs:
            for h in hf_rule.band_blocks(r):
                band[h["rule"]] += 1
                band_kind[h["kind"]] += 1
                band_docs.add(r["source_id"])
                all_band.append({"art": name, "path": r["source_id"][4:], **h})
        # ③ 격리
        fails = collections.Counter((r.get("failure") or {}).get("code") for r in recs if r.get("failure"))
        # ④ 되살림
        flags_prior = sum(1 for r in recs if "prior_ocr_only" in ((r.get("triage") or {}).get("flags") or []))
        fc = meas.get("pdf2md.file_classes", {})
        rev_keys = {k: v for k, v in meas.items() if "reviv" in k or "prior" in k}
        exp = None
        if truth is not None and P.get("source") == "kci":
            paths = [r["source_id"][4:] for r in recs]
            leg = [(truth.get(p) or {}).get("legacy") or {} for p in paths]
            exp = {"files": len(paths),
                   "old_flag_2026_10_15": sum(1 for x in leg if x.get("old_flag")),
                   "impl_rule_on_pdfium_flags": sum(1 for x in leg if x.get("rule_on_pdfium_impl")),
                   "revivable(old_flag ∧ 새 규칙으로 남음)": sum(1 for p, x in zip(paths, leg)
                                                             if x.get("old_flag") and (truth.get(p) or {}).get("expect", {}).get("exclude_reason") is None)}
        report["artifacts"].append({
            "dir": d, "name": name, "content_id": man.get("content_id"), "tier": P.get("tier"), "engine_version": P.get("engine_version"),
            "records": len(recs), "converted": sum(1 for r in recs if r.get("md")),
            "q1_glue": {"기준_셈(낱말 경계를 잃은 이음매, 양성 제외)": sum(gcat.get(k, 0) for k in LINE_CAUSES + SPACE_CAUSES),
                        "줄끝_계열(line_ends 에 적어야 함)": sum(gcat.get(k, 0) for k in LINE_CAUSES),
                        "공백_계열(원문 가름을 공백으로 되살려야 함)": sum(gcat.get(k, 0) for k in SPACE_CAUSES),
                        "양성_셈밖(한 글자씩 벌린 조판·문장부호 찌꺼기)": sum(gcat.get(k, 0) for k in BENIGN_CAUSES),
                        "by_cause": dict(gcat.most_common()), "docs_by_cause": {k: len(v) for k, v in sorted(cause_docs.items())},
                        "lost_separator_any(line+raw+rawnl)": lost, "by_class": dict(by_class), "by_class_where": dict(sorted(by_where.items())),
                        "docs_with_lost_separator": docs_glue["docs_with_lost_separator"], "gen_only(pdfium 간격 공백)": by_class.get("gen", 0),
                        "junctions": dict(sorted(junc.items())), "engine_inserted_spaces(텍스트층에 가름 없음)": ins, "pages_alignment_fragmented": unal},
            "q2_band": {"기준_셈(R1 ∪ R2 블록 수)": sum(band.values()), "R1_engine_band_elsewhere": band.get("R1_engine_band_elsewhere", 0),
                        "R2_same_position_repeat(R1 에 안 걸린 것만)": band.get("R2_same_position_repeat", 0), "docs": len(band_docs),
                        "by_kind": dict(band_kind)},
            "q3_doc_check": {"failures_by_code": dict(fails), "parts_in_body_layer_multiplicity": dict(pib)},
            "q4_revive": {"판정": revive_verdict(P.get("source"), P.get("revive_prior_ocr_only"), flags_prior, rev_keys, exp),
                          "param_revive_prior_ocr_only": P.get("revive_prior_ocr_only"), "records_flag_prior_ocr_only": flags_prior,
                          "measure_file_classes.prior_ocr_only": fc.get("prior_ocr_only"), "measures_with_revive_or_prior_in_name": rev_keys,
                          "truth_expect_in_this_sample": exp},
        })
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(report, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cols = ["art", "path", "page", "off", "class", "where", "cat", "script", "respaced_page", "spacing_fail_page", "page_raw_space_share", "ltok", "rtok", "dy_em", "tl_line_same", "gap_em", "sepch", "pair", "ctx", "tl_ctx"]
    with open(a.cases, "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for c in all_cases:
            fh.write("\t".join(str(c[k]) for k in cols) + "\n")
    with open(a.cases.replace(".tsv", "_band.tsv"), "w", encoding="utf-8") as fh:
        cols2 = ["art", "path", "page", "rule", "kind", "y", "text"]
        fh.write("\t".join(cols2) + "\n")
        for c in all_band:
            fh.write("\t".join(str(c[k]) for k in cols2) + "\n")
    with open(a.cases.replace(".tsv", "_parts_in_body.tsv"), "w", encoding="utf-8") as fh:
        cols3 = ["path", "page", "role", "layer_count", "failed", "text"]
        fh.write("\t".join(cols3) + "\n")
        for c in all_pib:
            fh.write("\t".join(str(c[k]) for k in cols3) + "\n")
    for x in report["artifacts"]:
        print(x["name"], json.dumps({k: x[k] for k in ("q1_glue", "q2_band", "q3_doc_check", "q4_revive")}, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
