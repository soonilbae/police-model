"""pdf2md 품질 4건 셈 — 판 2 규칙(data-engineer, 2026-10-26). 제품 코드(pmodel_pdf2md) import 없음, 읽기만.

판 1(2026-10-24 count4.py — 같은 폴더의 count4_v1_copy.py 는 원본 사본)과 달라진 점은 docs/tools/pdf2md.md §10.1 첫 문단·표와 §3.4.2·§3.4.4 에 있다:

  ① 줄끝 하이픈: 텍스트층 읽기(tl_layer.py 판 2)가 pdfium 의 줄끝 하이픈 표시(FPDFText_IsHyphen)를 보이는 글자 '-' 로 읽고 그 뒤에서
     줄을 바꾼다. md 에는 그 '-' 가 있어야 하고(엔진이 뺀 것을 병합이 되살림) 그 바로 뒤가 line_ends 에 있어야 한다. 표시 없는 U+0002 는 공백 글리프.
  ① 재추출 대상 쪽: 쪽 표시 respaced·spacing_fail 이 있거나, 독립 탐지(보이는 텍스트층에서 공백 기준 낱말 중 한글이 든 것 ≥ 30 개이고
     평균 길이 > 4.5 — D2-0024 ①, 판 1 과 같은 문턱)에 걸린 쪽. 이 쪽의 공백 이음매는 따로 셈:
        - 줄끝 계열: 재추출 대상 쪽의 pdfium 생성 공백 자리(tsep = gen)는 「남는 것」(Q2-124), 그 밖은 0 이어야 함
        - 공백 계열: 재추출 대상이 아닌 쪽에서 0 (대상 쪽은 따로 — 원문 공백 글자 잃음은 계약상 대상 쪽에서도 되살려야 하므로 따로 눈에 띄게)
        - 반대 방향(텍스트층에 가름이 없는데 md 에 줄 안 공백): 대상 쪽 밖에서 0, 대상 쪽은 따로(0.15 규칙과 맞는지 가름)
  ① 한 글자씩 벌린 조판: 수만 보고(md 가 붙인 수 = 판 1 과 같은 뜻, md 가 텍스트층대로 띄운 수 = 판 2 의 새 동작)
  ② R1 대상: 본문에 남은 머리말·꼬리말 중 진단 규칙 R1 에 걸린 블록(+ 지킴 조건 — 문서에서 처음 나온 쪽의 제목 — 에 걸린 수를 따로)
  ③ 격리: doc_check 격리 수 + 세 편(KCI 10828343·527460, 매뉴얼 manual1132)의 상태 + 독립 no_parts_in_body 재검사(텍스트층 사본 수와 견줌)
  ④ measure pdf2md.prior_ocr_only(computed·mode·flagged·excluded·revived·also_new_rule) 존재·값·정합, 레코드 flag 수와 대조

실행: nice -n 15 .venv/bin/python -I count4_v2.py --art <md_docs 산출물 디렉터리> [--art …] [--tag 이름] --out <json> --cases <tsv> [--workers 8]
입력: 산출물(manifest·measures·resolved_config·documents), 원천 PDF(corpus/ + source_id 상대 경로), 정답지 pilot_truth.jsonl(④ 참고).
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
WR = f"{BASE}/work/research/2026-10-26_pdf2md_v5_judge"
TRUTH = f"{BASE}/work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl"
TAG = re.compile(r"<!-- figure: \d+ -->|</?(?:table|tr|td|th)(?:\s[^>]*)?>")
ENT = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"'}
LINE_CAUSES = ["line_unrecorded", "visual_line_no_newline"]
SPACE_CAUSES = ["lost_raw_space", "pdfium_gap_space_nospace_pdf", "pdfium_gap_space_other"]
EXCL_CAUSE = "broken_glyph_excluded"  # D2-0233 — 셈 밖(따로 세고 사례를 남김)
BENIGN_CAUSES = ["letterspaced", "symbols_only"]
CTX_MIN = 3  # 이음매 양쪽 일치 글자 수 하한(판 1 과 같음)
FORBID = {"header", "footer", "page_number", "footnote", "margin_note"}
DETECT_MIN_TOK, DETECT_LEN = 30, 4.5  # D2-0024 ① — 계약 §3.4.4 「탐지」
HG = re.compile(r"[가-힣]")
LS_RE = re.compile(r"(?<!\S)[가-힣] [가-힣](?!\S)")


def broken_glyph(ch):
    """D2-0233 — 글꼴이 깨진 글자: CJK 확장 A(U+3400~4DBF)·사용자 영역(BMP U+E000~F8FF·보충 평면 15·16)."""
    o = ord(ch[0]) if ch else 0
    return 0x3400 <= o <= 0x4DBF or 0xE000 <= o <= 0xF8FF or 0xF0000 <= o <= 0xFFFFD or 0x100000 <= o <= 0x10FFFD


# 깨진 글 문맥(참고 — 셈 밖으로 빼지는 않음): 확장 A·사용자 영역에 더해 부수·기호 칸의 글자
def broken_ctx_glyph(ch):
    o = ord(ch[0]) if ch else 0
    return broken_glyph(ch) or 0x2E80 <= o <= 0x2FDF or 0x2B00 <= o <= 0x2BFF or 0x2300 <= o <= 0x23FF or 0x2190 <= o <= 0x21FF or 0x2980 <= o <= 0x29FF


def zread(p):
    raw = zstandard.ZstdDecompressor().stream_reader(open(p, "rb")).read()
    return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]


def key(c):
    return unicodedata.normalize("NFKC", c)


def is_hangul(ch):
    return "가" <= ch <= "힣"


def md_chars(md, a, b):
    """md[a:b] 의 공백 아닌 본문 글자 [(오프셋, 글자, 끝 오프셋)] 와 이웃 사이 가름 여부 [bool](공백·줄바꿈·태그·주석이 끼면 True). 판 1 과 같음."""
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


def classify(tsep, gap_em, dy_em, ltok, rtok, pair, raw_share, around=""):
    """붙은 이음매 하나의 원인 분류(판 1 과 같은 순수 함수 — 우선순위 순).
    line_unrecorded        pdfium 줄바꿈(또는 판 2 의 줄끝 하이픈 표시)이 있었는데 line_ends 에 없음
    visual_line_no_newline 눈으로는 줄이 바뀌었는데(다음 글자가 1em 넘게 아래 또는 3em 넘게 왼쪽) pdfium 이 줄바꿈을 만들지 않음
    symbols_only           이음매 앞뒤 12글자에 문자가 하나도 없음(문장부호 찌꺼기)
    letterspaced           한글 한 글자씩 벌려 쓴 조판(양쪽 토막이 한 글자)
    lost_raw_space         줄 안 원문 공백 글자를 잃음
    pdfium_gap_space_nospace_pdf  원문 공백 글자가 거의 없는 쪽에서 pdfium 이 간격으로 만든 공백을 잃음
    pdfium_gap_space_other        그 밖의 pdfium 간격 공백을 잃음"""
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


def detect_page(L):
    """독립 재추출 탐지(D2-0024 ①): 보이는 텍스트층(공백 글리프·pdfium 생성 공백·줄바꿈 = 공백)의 공백 토막 중 한글이 든 것 ≥ 30, 평균 길이 > 4.5."""
    parts = []
    for ch, sp in zip((c[0] for c in L["chars"]), L["sep"] + ["none"]):
        parts.append(ch)
        if sp != "none":
            parts.append(" ")
    toks = [w for w in "".join(parts).split() if HG.search(w)]
    if len(toks) < DETECT_MIN_TOK:
        return False, len(toks), 0.0
    mean = sum(map(len, toks)) / len(toks)
    return mean > DETECT_LEN, len(toks), round(mean, 2)


def token_spans(L):
    """글자 j 가 든 토막(sep 가 none 으로 이어진 글자들)의 (시작, 끝+1) — 한 글자 벌린 조판 판정용."""
    n = len(L["chars"])
    start = [0] * n
    end = [0] * n
    s = 0
    for j in range(n):
        if j > 0 and L["sep"][j - 1] != "none":
            s = j
        start[j] = s
    e = n
    for j in range(n - 1, -1, -1):
        if j < n - 1 and L["sep"][j] != "none":
            e = j + 1
        end[j] = e
    return start, end


def one_doc(args):
    art_name, rec = args
    md = rec.get("md") or ""
    path = rec["source_id"][4:]
    res = {"path": path, "art": art_name, "junctions": collections.Counter(), "glue": collections.Counter(), "cases": [],
           "reverse_baseline_style": 0, "unaligned_pages": 0, "glue_cat": collections.Counter(), "pib": collections.Counter(), "pib_cases": [],
           "hyph": collections.Counter(), "region": collections.Counter(), "pages": collections.Counter(), "pib_v2": [], "pib_v2_repeat_ok": 0,
           "letterspaced_kept": 0, "letterspaced_strict": 0, "tl_line_total": 0, "tl_line_with_le": 0, "target_pages": [], "pages_detect_only": 0, "pages_flag_only": 0}
    fail = rec.get("failure") or {}
    pm = rec.get("page_map") or []
    pages_needed = [x["page"] for x in pm]
    m = re.match(r"쪽 (\d+): (\w+) 글이 본문에도 있고 텍스트층 사본 수\((\d+)\)보다 많음\((\d+)\) — (['\"].*['\"])", fail.get("detail") or "")
    m_old = re.match(r"쪽 (\d+): (\w+) 글이 본문 블록에 있음\((['\"].*['\"])\)", fail.get("detail") or "")
    if fail.get("code") == "doc_check:pdf2md.no_parts_in_body" and (m or m_old):
        pages_needed.append(int((m or m_old).group(1)))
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
        except Exception:  # noqa: BLE001
            layers[p] = None
            res.setdefault("page_errors", []).append(p)
    tlstr = {p: "".join(key(c[0]) for c in L["chars"]) for p, L in layers.items() if L}
    # ③ 격리 문서: 걸린 글이 그 쪽 텍스트층에 몇 번(독립 셈)
    mm = m or m_old
    if mm:
        pg, role = int(mm.group(1)), mm.group(2)
        raw_t = mm.group(5) if m else mm.group(3)
        try:
            t = ast.literal_eval(raw_t)
        except Exception:  # noqa: BLE001
            t = raw_t[1:-1]
        tk = "".join(key(c) for c in t if not c.isspace())
        n = tlstr.get(pg, "").count(tk) if tk else 0
        res["pib"]["failed_doc_text_in_layer_" + (">=2" if n >= 2 else str(n))] += 1
        res["pib_cases"].append({"path": path, "page": pg, "role": role, "text": t, "layer_count": n, "failed": True,
                                 "product_layer_count": int(m.group(3)) if m else None, "product_out_count": int(m.group(4)) if m else None})
    if not md:
        return res
    le = set(rec.get("line_ends") or [])
    blocks = sorted(rec.get("blocks") or [], key=lambda x: x["start_char"])
    tables = [(x["start_char"], x["end_char"]) for x in rec.get("tables") or []]
    flags = {x["page"]: set(x.get("flags") or []) for x in pm}
    # ③ 변환된 문서 독립 no_parts_in_body 재검사(계약 §2.4.2 판 2: 출력 사본 수 > 텍스트층 사본 수일 때만 실패)
    body_t = collections.defaultdict(list)
    for bl in blocks:
        t = "".join(hf_rule._plain(md[bl["start_char"]:bl["end_char"]]).split())
        if t:
            body_t[bl["page"]].append(t)
    parts_t = collections.defaultdict(collections.Counter)
    for pp in rec.get("page_parts") or []:
        if pp.get("role") in FORBID:
            t = "".join((pp.get("text") or "").split())
            if t:
                parts_t[pp["page"]][t] += 1
    for pgx, cnt in parts_t.items():
        for t, npart in cnt.items():
            nbody = sum(1 for b in body_t.get(pgx, []) if b == t)
            if not nbody:
                continue
            tk = "".join(key(c) for c in t)
            nlayer = tlstr.get(pgx, "").count(tk)
            out_n = nbody + npart
            if out_n > nlayer:
                res["pib_v2"].append({"path": path, "page": pgx, "text": t[:80], "out": out_n, "layer": nlayer})
            else:
                res["pib_v2_repeat_ok"] += 1
                res["pib_cases"].append({"path": path, "page": pgx, "role": "(parts)", "text": t[:80], "layer_count": nlayer, "failed": False,
                                         "product_layer_count": None, "product_out_count": out_n})
    # ① 이음매
    for x in pm:
        L = layers.get(x["page"])
        if not L:
            continue
        det, ntok, mean = detect_page(L)
        flag_t = bool({"respaced", "spacing_fail"} & flags.get(x["page"], set()))
        target = flag_t or det
        res["pages"]["kept_pages"] += 1
        res["pages"]["target_pages"] += int(target)
        res["pages"]["target_by_flag"] += int(flag_t)
        res["pages"]["target_by_detect"] += int(det)
        res["pages"]["detect_only"] += int(det and not flag_t)
        res["pages"]["flag_only"] += int(flag_t and not det)
        if target:
            res["target_pages"].append(x["page"])
        reg = "target" if target else "non"
        mc, ms = md_chars(md, x["start_char"], x["end_char"])
        a = [key(c) for _, c, _e in mc]
        bch = [key(c[0]) for c in L["chars"]]
        if not a or not bch:
            continue
        tstart, tend = token_spans(L)
        sm = difflib.SequenceMatcher(None, a, bch, autojunk=False)
        mb = sm.get_matching_blocks()
        seps_pg = collections.Counter(L["sep"])
        raw_share = round(seps_pg["raw"] / max(1, seps_pg["raw"] + seps_pg["gen"]), 3)
        # 줄끝 하이픈 — 텍스트층의 각 하이픈 표시 글자가 md 에 '-' 로 있고 그 바로 뒤가 line_ends 에 있나
        j2i = {}
        for i0, j0, size in mb:
            for k in range(size):
                j2i[j0 + k] = i0 + k
        for j, hflag in enumerate(L["hyph"]):
            if not hflag:
                continue
            res["hyph"]["tl_hyphens"] += 1
            res["hyph"]["tl_hyphens_" + reg] += 1
            i = j2i.get(j)
            if i is None:
                # difflib 이 같은 낱말의 다른 자리와 맞춘 경우가 있어(반복 낱말·단 순서 어긋난 쪽) 앞뒤 5글자로 md 쪽 글을 직접 찾는다
                res["hyph"]["unmatched_by_diff"] += 1
                pat = "".join(bch[max(0, j - 5):j]) + "-" + "".join(bch[j + 1:j + 6])
                a_str = "".join(a)
                idx = a_str.find(pat)
                if idx >= 0:
                    ih = idx + len(bch[max(0, j - 5):j])
                    res["hyph"]["in_md"] += 1
                    res["hyph"]["found_by_search"] += 1
                    if mc[ih][2] in le:
                        res["hyph"]["line_end_recorded"] += 1
                    else:
                        res["hyph"]["line_end_missing"] += 1
                        lo, hi = max(0, ih - 8), min(len(mc) - 1, ih + 9)
                        res["cases"].append({"type": "hyphen_no_line_end", "art": art_name, "path": path, "page": x["page"], "off": mc[ih][2], "region": reg,
                                             "tsep": "line", "md_state": "no_le", "where": "?", "cat": "hyphen_line_end_missing", "script": "latin",
                                             "ctx": md[mc[lo][0]:mc[ih][2]].replace("\n", "⏎") + "|" + md[mc[ih][2]:mc[hi][2]].replace("\n", "⏎"), "pair": "-",
                                             "tl_ctx": "".join(c[0] for c in L["chars"][max(0, j - 6):j + 1]) + "|" + "".join(c[0] for c in L["chars"][j + 1:j + 7]),
                                             "rule015": "", "gap_em": "", "dy_em": "", "ltok": "", "rtok": "", "page_raw_space_share": raw_share,
                                             "respaced_page": "respaced" in flags.get(x["page"], set()), "spacing_fail_page": "spacing_fail" in flags.get(x["page"], set()),
                                             "sepch": ""})
                    continue
                # 2차: 뒤 글자가 다른 블록(단 순서가 다른 쪽)일 수 있어 앞 5글자 + '-' 만으로 본문, 그다음 쪽 부속에서 찾는다
                pat2 = "".join(bch[max(0, j - 5):j]) + "-"
                if pat2 in a_str:
                    res["hyph"]["in_md"] += 1
                    res["hyph"]["found_by_search_before_only"] += 1
                    continue
                parts_sq = "".join(key(c) for pp in (rec.get("page_parts") or []) if pp["page"] == x["page"] for c in (pp.get("text") or "") if not c.isspace())
                if pat2 in parts_sq:
                    res["hyph"]["found_in_page_parts"] += 1
                    continue
                res["hyph"]["unmatched"] += 1
                lo, hi = max(0, j - 6), min(len(L["chars"]), j + 7)
                res["cases"].append({"type": "hyphen_unmatched", "art": art_name, "path": path, "page": x["page"], "off": -1, "region": reg,
                                     "tsep": "line", "md_state": "unmatched", "where": "?", "cat": "hyphen_not_in_md", "script": "latin",
                                     "ctx": "", "pair": "-", "tl_ctx": "".join(c[0] for c in L["chars"][lo:j + 1]) + "|" + "".join(c[0] for c in L["chars"][j + 1:hi]),
                                     "rule015": "", "gap_em": "", "dy_em": "", "ltok": "", "rtok": "", "page_raw_space_share": raw_share,
                                     "respaced_page": "respaced" in flags.get(x["page"], set()), "spacing_fail_page": "spacing_fail" in flags.get(x["page"], set()),
                                     "sepch": ""})
                continue
            res["hyph"]["in_md"] += 1
            if mc[i][2] in le:
                res["hyph"]["line_end_recorded"] += 1
            else:
                res["hyph"]["line_end_missing"] += 1
                lo, hi = max(0, i - 8), min(len(mc) - 1, i + 9)
                res["cases"].append({"type": "hyphen_no_line_end", "art": art_name, "path": path, "page": x["page"], "off": mc[i][2], "region": reg,
                                     "tsep": "line", "md_state": "no_le", "where": "?", "cat": "hyphen_line_end_missing", "script": "latin",
                                     "ctx": md[mc[lo][0]:mc[i][2]].replace("\n", "⏎") + "|" + md[mc[i][2]:mc[hi][2]].replace("\n", "⏎"), "pair": "-",
                                     "tl_ctx": "".join(c[0] for c in L["chars"][max(0, j - 6):j + 1]) + "|" + "".join(c[0] for c in L["chars"][j + 1:j + 7]),
                                     "rule015": "", "gap_em": "", "dy_em": "", "ltok": "", "rtok": "", "page_raw_space_share": raw_share,
                                     "respaced_page": "respaced" in flags.get(x["page"], set()), "spacing_fail_page": "spacing_fail" in flags.get(x["page"], set()),
                                     "sepch": ""})
        for i0, j0, size in mb:
            res["junctions"]["unjudged_short_block"] += max(0, size - 1) - max(0, size - 2 * CTX_MIN + 1)
            for k in range(CTX_MIN - 1, size - CTX_MIN):
                i, j = i0 + k, j0 + k
                tsep = L["sep"][j]
                msep = ms[i]
                off_next = mc[i][2]  # 앞 글자(엔티티면 그 끝) 바로 뒤
                rec_le = off_next in le
                sepstr = md[mc[i][2]:mc[i + 1][0]] if msep else ""
                if not msep:
                    mk = "le" if rec_le else "glued"
                elif "\n" in sepstr:
                    mk = "newline"
                elif "<" in sepstr:
                    mk = "tag"
                else:
                    mk = "space"
                res["junctions"][f"tl_{tsep}|md_{mk}"] += 1
                if tsep == "line":
                    res["tl_line_total"] += 1
                    res["tl_line_with_le"] += int(rec_le)
                bl = block_of(blocks, mc[i][0])
                in_tab = any(s <= mc[i][0] < e for s, e in tables)
                where = "table_cell" if in_tab else (bl["kind"] if bl else "?")
                c1, c2 = L["chars"][j], L["chars"][j + 1]
                gap_em = dy_em = None
                if c1[2] > 0:
                    gap_em = round((c2[1][0] - c1[1][2]) * L["W"] / c1[2], 3)
                    dy_em = round((c2[1][1] - c1[1][1]) * L["H"] / c1[2], 3)
                rule015 = bool(tsep == "raw" or (gap_em is not None and dy_em is not None and abs(dy_em) < 1.0 and gap_em > 0.15))
                ltok = j - tstart[j] + 1
                rtok = tend[j + 1] - (j + 1)
                pair = c1[0] + c2[0]
                around = "".join(c[0] for c in L["chars"][max(0, j - 5):j + 7])
                base_case = {"art": art_name, "path": path, "page": x["page"], "off": off_next, "region": reg, "tsep": tsep, "md_state": mk, "where": where,
                             "respaced_page": "respaced" in flags.get(x["page"], set()), "spacing_fail_page": "spacing_fail" in flags.get(x["page"], set()),
                             "pair": pair, "script": ("hangul" if all("가" <= ch <= "힣" for ch in pair) else
                                                      "latin_digit" if all(ch.isascii() and ch.isalnum() for ch in pair) else "mixed"),
                             "gap_em": gap_em, "dy_em": dy_em, "ltok": ltok, "rtok": rtok, "page_raw_space_share": raw_share, "rule015": rule015,
                             "sepch": L["sepch"][j],
                             "tl_ctx": "".join(c[0] for c in L["chars"][max(0, j - 6):j + 1]) + "|" + "".join(c[0] for c in L["chars"][j + 1:j + 7])}
                lo = max(x["start_char"], mc[i][0] - 8)
                hi = min(x["end_char"], mc[i + 1][0] + 9)
                ctx = (md[lo:mc[i][2]] + "|" + md[mc[i][2]:hi]).replace("\n", "⏎")
                # 반대 방향 — 텍스트층에 가름이 없는데 md 가 줄 안 공백을 둠
                if tsep == "none" and mk in ("space", "newline"):
                    res["reverse_baseline_style"] += 1  # 판 1 식(줄바꿈 포함)
                if tsep == "none" and mk == "space":
                    res["region"][f"reverse|{reg}|rule015={int(rule015)}"] += 1
                    res["cases"].append({**base_case, "type": "reverse", "cat": "engine_inserted_space", "ctx": ctx})
                # 한 글자씩 벌린 조판 — md 가 텍스트층대로 띄운 수
                if tsep in ("raw", "gen", "rawnl") and mk == "space" and ltok == 1 and rtok <= 2 and all(is_hangul(c) for c in pair):
                    res["letterspaced_kept"] += 1
                    if ltok == 1 and rtok == 1:
                        res["letterspaced_strict"] += 1  # 2차: 문서 정의 그대로 — 양쪽 토막이 한글 한 글자
                # 하이픈 이음 자리의 하이픈 자체가 md 에 있나는 위에서 봄. 아래는 md 가 붙인(공백 없음·줄끝 기록 없음) 이음매
                if mk != "glued" or tsep == "none":
                    if mk == "glued" and tsep == "none":
                        pass
                    continue
                res["glue"][f"{tsep}|{where}"] += 1
                cat = classify(tsep, gap_em, dy_em, ltok, rtok, pair, raw_share, around)
                if cat in SPACE_CAUSES and tsep != "line" and len(c1[0]) >= 1 and len(c2[0]) >= 1 and broken_glyph(c1[0]) and broken_glyph(c2[0]):
                    cat = EXCL_CAUSE  # D2-0233: 이음매 양쪽 글자가 모두 깨진 글자
                base_case["broken_ctx_share"] = round(sum(1 for c in L["chars"][max(0, j - 5):j + 7] if broken_ctx_glyph(c[0])) / max(1, len(L["chars"][max(0, j - 5):j + 7])), 2)
                res["glue_cat"][cat] += 1
                res["region"][f"glue|{reg}|{cat}|{tsep}"] += 1
                res["cases"].append({**base_case, "type": "glue", "cat": cat, "ctx": ctx, "hyphen": bool(L["hyph"][j])})
        if len(mb) > max(50, len(a) // 20):
            res["unaligned_pages"] += 1
    return res


def band_guard(rec, hits):
    """② R1 에 걸린 블록 가운데 지킴 조건(제목이고, 그 꼴의 글이 문서에서 처음 나오는 쪽이 이 블록의 쪽)에 해당하는 것."""
    md = rec.get("md") or ""
    first = {}
    for p in rec.get("page_parts") or []:
        t = hf_rule.norm(p.get("text") or "")
        if t:
            first[t] = min(first.get(t, 10 ** 9), p["page"])
    for b in rec.get("blocks") or []:
        if b.get("kind") in ("table", "figure"):
            continue
        t = hf_rule.norm(hf_rule._plain(md[b["start_char"]:b["end_char"]]))
        if t:
            first[t] = min(first.get(t, 10 ** 9), b["page"])
    out = []
    for h in hits:
        t = hf_rule.norm(h["text"]) if len(h["text"]) < 80 else hf_rule.norm(hf_rule._plain(md[h["start_char"]:h["end_char"]]))
        g = h["kind"] == "heading" and first.get(t) == h["page"]
        out.append({**h, "guard": bool(g)})
    return out


def load_truth(sel_path):
    if not os.path.exists(TRUTH):
        return None
    sel = set()
    for l in open(sel_path, encoding="utf-8"):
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
    ap.add_argument("--out", default=f"{WR}/count4_v2.json")
    ap.add_argument("--cases", default=f"{WR}/count4_v2_cases.tsv")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rule", default="count4 판 2(2026-10-26)")
    a = ap.parse_args()
    report = {"artifacts": [], "rule": a.rule}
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
        gcat = collections.Counter(); junc = collections.Counter(); pib = collections.Counter(); reg = collections.Counter(); hy = collections.Counter(); pg = collections.Counter()
        cause_docs = collections.defaultdict(set)
        ls_strict = 0
        rev_base = unal = ls_kept = tl_line = tl_line_le = pib_ok = 0
        pib_v2 = []
        for o in outs:
            for cc in o["cases"]:
                if cc["type"] == "glue":
                    cause_docs[cc["cat"]].add(o["path"])
            gcat.update(o["glue_cat"]); junc.update(o["junctions"]); pib.update(o["pib"]); reg.update(o["region"]); hy.update(o["hyph"]); pg.update(o["pages"])
            rev_base += o["reverse_baseline_style"]; unal += o["unaligned_pages"]; ls_kept += o["letterspaced_kept"]; ls_strict += o["letterspaced_strict"]
            tl_line += o["tl_line_total"]; tl_line_le += o["tl_line_with_le"]; pib_ok += o["pib_v2_repeat_ok"]; pib_v2 += o["pib_v2"]
            all_cases += o["cases"]; all_pib += o["pib_cases"]
        errs = [(o["path"], o.get("error"), o.get("page_errors")) for o in outs if o.get("error") or o.get("page_errors")]

        def R(typ, cat=None, region=None, tsep=None):
            return sum(1 for c in all_cases if c["art"] == name and c["type"] == typ and (cat is None or c["cat"] in cat)
                       and (region is None or c["region"] == region) and (tsep is None or c["tsep"] == tsep))

        line_all = R("glue", LINE_CAUSES)
        line_remain = R("glue", LINE_CAUSES, "target", "gen")
        space_non = R("glue", SPACE_CAUSES, "non")
        space_tgt = R("glue", SPACE_CAUSES, "target")
        space_tgt_by = {c: R("glue", [c], "target") for c in SPACE_CAUSES}
        excl_non = R("glue", [EXCL_CAUSE], "non")
        excl_tgt = R("glue", [EXCL_CAUSE], "target")
        rev_non = R("reverse", None, "non")
        rev_tgt = R("reverse", None, "target")
        rev_tgt_rule = sum(1 for c in all_cases if c["art"] == name and c["type"] == "reverse" and c["region"] == "target" and c["rule015"])
        # ② 띠
        band = collections.Counter(); band_docs = set(); band_kind = collections.Counter(); guard_n = 0
        for r in recs:
            hits = [h for h in hf_rule.band_blocks(r)]
            hits = band_guard(r, hits)
            for h in hits:
                band[h["rule"]] += 1
                band_kind[h["kind"]] += 1
                band_docs.add(r["source_id"])
                guard_n += int(h["guard"] and h["rule"].startswith("R1"))
                all_band.append({"art": name, "path": r["source_id"][4:], **h})
        r1_all = band.get("R1_engine_band_elsewhere", 0)
        # ③ 격리
        fails = collections.Counter((r.get("failure") or {}).get("code") for r in recs if r.get("failure"))
        # ④ 되살림
        flags_prior = sum(1 for r in recs if "prior_ocr_only" in ((r.get("triage") or {}).get("flags") or []))
        po = meas.get("pdf2md.prior_ocr_only")
        truth = load_truth(P.get("pilot_selection", {}).get("path") and os.path.join(BASE, P["pilot_selection"]["path"])) if P.get("source") == "kci" else None
        exp = None
        if truth:
            paths = [r["source_id"][4:] for r in recs]
            leg = [(truth.get(p) or {}).get("legacy") or {} for p in paths]
            exp = {"files": len(paths), "truth_rows_found": sum(1 for p in paths if p in truth),
                   "old_flag_2026_10_15": sum(1 for x in leg if x.get("old_flag")),
                   "impl_rule_on_pdfium_flags": sum(1 for x in leg if x.get("rule_on_pdfium_impl")),
                   "expect_flag_pdf2md": sum(1 for x in leg if x.get("expect_flag_pdf2md"))}
        report["artifacts"].append({
            "dir": d, "name": name, "content_id": man.get("content_id"), "contract_version": man.get("contract_version"), "tier": P.get("tier"),
            "engine_version": P.get("engine_version"), "records": len(recs), "converted": sum(1 for r in recs if r.get("md")), "read_errors": errs,
            "pages": dict(pg),
            "q1_line": {"줄끝_계열 전체(공백 아닌 이음매가 붙고 line_ends 도 없음)": line_all,
                        "그중 재추출 대상 쪽의 생성 공백 자리(남는 것 — Q2-124)": line_remain,
                        "판정값(전체 − 남는 것)": line_all - line_remain,
                        "by_cause_region_tsep": {k: v for k, v in sorted(reg.items()) if k.startswith("glue|") and k.split("|")[2] in LINE_CAUSES},
                        "하이픈(텍스트층 표시)": dict(hy),
                        "tl_line_이음매_수": tl_line, "tl_line_중_line_ends_있음": tl_line_le},
            "q1_space": {"공백_계열 재추출 대상이 아닌 쪽(판정값)": space_non, "공백_계열 재추출 대상 쪽(따로)": space_tgt, "대상 쪽 원인별": space_tgt_by,
                         "깨진 글자 이음매 제외(D2-0233, 셈 밖) — 대상 아닌 쪽": excl_non, "깨진 글자 이음매 제외 — 대상 쪽": excl_tgt,
                         "제외 전 판정값(1차 식 = 판정값 + 제외)": space_non + excl_non,
                         "by_cause_region_tsep": {k: v for k, v in sorted(reg.items()) if k.startswith("glue|") and k.split("|")[2] in SPACE_CAUSES}},
            "q1_reverse": {"반대_방향 재추출 대상 쪽 밖(판정값)": rev_non, "재추출 대상 쪽(따로)": rev_tgt, "그중 0.15 규칙과 일치": rev_tgt_rule,
                           "판 1 식(줄바꿈 가름 포함, 전체)": rev_base},
            "q1_letterspaced": {"md 가 붙인 수(판 1 과 같은 뜻)": gcat.get("letterspaced", 0), "md 가 텍스트층대로 띄운 수": ls_kept, "그중 양쪽 토막 한 글자(문서 정의 — 텍스트층 토막 기준)": ls_strict,
                                "md 정규식 (?<!\\S)[가-힣] [가-힣](?!\\S) 수(주석·표 태그 뺀 md 전체)": sum(len(LS_RE.findall(TAG.sub(" ", re.sub(r"<!--.*?-->", "", r.get("md") or "")))) for r in recs),
                                "제품 measure inline_spaces.letterspaced": (meas.get("pdf2md.inline_spaces") or {}).get("letterspaced"),
                                "문장부호 찌꺼기(symbols_only, 셈 밖)": gcat.get("symbols_only", 0)},
            "q1_misc": {"by_cause": dict(gcat.most_common()), "docs_by_cause": {k: len(v) for k, v in sorted(cause_docs.items())},
                        "junctions": dict(sorted(junc.items())), "pages_alignment_fragmented": unal},
            "q2_band": {"R1 대상 블록 수(지킴 포함)": r1_all, "그중 지킴 조건(문서에서 처음 나온 쪽의 제목)": guard_n, "R1 판정값(지킴 뺀 것)": r1_all - guard_n,
                        "R2(참고 — 판정 아님)": band.get("R2_same_position_repeat", 0), "docs": len(band_docs), "by_kind": dict(band_kind),
                        "measure_parts_reclassified": meas.get("pdf2md.parts_reclassified")},
            "q3_doc_check": {"failures_by_code": dict(fails), "measure_doc_check_failures": meas.get("pdf2md.doc_check_failures"),
                             "failed_docs_layer_multiplicity(독립)": dict(pib), "독립 재검사 실패(출력 사본 > 텍스트층 사본)": pib_v2,
                             "원문 반복으로 통과한 쪽·글 수": pib_ok},
            "q4_revive": {"param_revive_prior_ocr_only": P.get("revive_prior_ocr_only"), "measure_prior_ocr_only": po,
                          "records_flag_prior_ocr_only": flags_prior, "measure_file_classes.prior_ocr_only": (meas.get("pdf2md.file_classes") or {}).get("prior_ocr_only"),
                          "truth_expect_in_this_sample": exp},
            "measures_keys_has_new_three": {k: (k in meas) for k in ("pdf2md.inline_spaces", "pdf2md.parts_reclassified", "pdf2md.prior_ocr_only")},
        })
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(report, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cols = ["art", "type", "cat", "path", "page", "off", "region", "tsep", "md_state", "where", "script", "respaced_page", "spacing_fail_page",
            "page_raw_space_share", "ltok", "rtok", "dy_em", "gap_em", "rule015", "sepch", "pair", "ctx", "tl_ctx", "broken_ctx_share"]
    with open(a.cases.replace(".tsv", "_excluded.tsv"), "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for c in all_cases:
            if c.get("cat") == EXCL_CAUSE:
                fh.write("\t".join(str(c.get(k, "")) for k in cols) + "\n")
    with open(a.cases, "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for c in all_cases:
            fh.write("\t".join(str(c.get(k, "")) for k in cols) + "\n")
    with open(a.cases.replace(".tsv", "_band.tsv"), "w", encoding="utf-8") as fh:
        cols2 = ["art", "path", "page", "rule", "guard", "kind", "y", "text"]
        fh.write("\t".join(cols2) + "\n")
        for c in all_band:
            fh.write("\t".join(str(c[k]) for k in cols2) + "\n")
    with open(a.cases.replace(".tsv", "_parts_in_body.tsv"), "w", encoding="utf-8") as fh:
        cols3 = ["path", "page", "role", "layer_count", "product_layer_count", "product_out_count", "failed", "text"]
        fh.write("\t".join(cols3) + "\n")
        for c in all_pib:
            fh.write("\t".join(str(c.get(k, "")) for k in cols3) + "\n")
    for x in report["artifacts"]:
        print(x["name"], json.dumps({k: x[k] for k in ("q1_line", "q1_space", "q1_reverse", "q1_letterspaced", "q2_band", "q3_doc_check", "q4_revive")}, ensure_ascii=False)[:2500])


if __name__ == "__main__":
    main()
