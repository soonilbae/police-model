# SPDX-License-Identifier: Apache-2.0
"""변환 전 쪽 판정(docs/tools/pdf2md.md §3.2) — census 순수 함수의 이식.

정본 원형: `scripts/research/2026-10-23_pdf_census/census_rules.py`(쪽 분류·파일 판정)·`s02_scan.py`(글자 부류 지표) +
pdfium 재측정 기준선 `scripts/research/2026-10-23_pdf2md_baseline/`(s02 의 `text_metrics`·s03 의 `pf_fix` 변형 — census 와 쪽 분류
99.6% 일치, 조율자 통지 2026-10-23). 기준선에서 가져온 보정 셋:
  ① 글자는 자르기 상자 안만(textlayer 가 이미 거름) ② U+FFFE(pdfium 이 대응 글자 없는 글리프에 냄 — 계약 판 1.2 §3.4.2)는 깨짐이 아니라
  공백 글리프로 셈(census 의 U+0001~0003 과 같은 칸) ③ 글자가 문턱 미만이고 그림·경로가 적어 B 로 나온 쪽이라도 경로 조각 수 합이
  문턱 이상이면 V(census 의 내용 스트림 바이트 대신 — 문턱은 파라미터).
U+0000 은 글자로 세지 않는다(pdfium 의 상자 안 글 추출과 같음 — 정규화에서 지우는 글자).

★ 사람이 정하는 문턱은 TriageConfig(파라미터 = config `convert.pdf_triage.*`)에서만 읽는다. 아래 TH_FIXED 는 census 가 구현값으로 둔
문턱(★ 표시 없음)과 D2-0022 고정 규칙 — 계약 「도구 상수」(바꾸면 contract_version 을 올림).
원천 이름 상수(census 의 KOREAN_SOURCES·KCI 언어 목록)는 옮기지 않았다 — 글자 판정 방식은 행의 원천 언어(LANG_SCRIPT)로.
"""

from __future__ import annotations

import contextlib
import re
import unicodedata
from collections.abc import Sequence
from typing import Any

from .common_han import COMMON_HAN
from .model import PAGE_CLASS_REASON, PageLayer, TriageConfig, TriageResult

# ───────────────────────────── 도구 상수(계약 §3 표) ─────────────────────────────

TH_FIXED: dict[str, float] = dict(
    IMG_COV=30,
    IMG_AREA=15,
    IMK_MIN=10,
    VEC_PATHS=300,
    OCR_COV=80,
    OCR_HIDDEN=0.8,
    SHIFT_MIN_WORDS=80,
    SHIFT_STOP=0.05,
    SHIFT_UPPER=0.6,
    SHIFT_VOWEL=0.20,
    DROP_LETTERS=0.2,
    DROP_DIGITS=0.3,
    DROP_GPU=0.3,
    HAN_MIN=50,
    HAN_SHARE=0.5,
    HAN_COMMON=0.3,
    PUA_GARBLED=0.5,
    PUA_KEEP_HG=0.2,
    HD_MIN_CHARS=1000,
    HD_HANGUL=0.05,
    SCAN_FILE=0.9,  # 고정 규칙 fixed.ocr_only_pdf(D2-0022 — D2-0165 ⑪: config 에 복제하지 않는 계약 상수)
)
EOJEOL_MIN = 30  # 띄어쓰기 판정 최소 한글 어절 수(docs/research/2026-10-15_spacing.md §3) — page_stats 의 참고값에만

# 2026-10-15 선별의 옛 OCR 표지(§3.2.4) — 정본 scripts/research/2026-10-15_doc_screen/s1_scan.py·s3_quality.py 의 값 그대로.
# ※ 계약 판 1 의 문안(「쪽당 글자 < 200 인 쪽 ≥ 0.9」)과 다름 — 스크립트가 정본이라 스크립트를 따름(보고함).
LEGACY_MAX_PAGES = 400  # 그때 앞 400쪽만 봄(v1 REPORT G4)
LEGACY_LOW_PAGE_CHARS = 200  # 쪽 글(앞뒤 공백만 뗀 길이) < 200 이면 「낮은 쪽」
LEGACY_CPP = 200  # 쪽당 공백 아닌 글자(앞 400쪽 글자 / 전체 쪽 수) < 200 이면 scanned
LEGACY_LOW_SHARE = 0.5  # 낮은 쪽 / 전체 쪽 > 0.5 이면 scanned
LEGACY_GARB = 0.03  # (U+FFFD + PUA + 5×cid) / 글자 > 0.03 이면 garbled
LEGACY_RARE_HG = 0.2  # 첫 3쪽 + 끝쪽 글에서 KS X 1001 완성형 밖 한글 비율 > 0.2(한글 ≥ 200)
LEGACY_OTHER_L = 0.3  # 그 밖 문자 비율 > 0.3
LEGACY_JAMO = 0.05  # 낱자모 비율 > 0.05
LEGACY_UNKNOWN_MIN = 3000  # 글 언어 판정 불가 + 글자 ≥ 3000 이면 garbled

# 원천 언어(ISO 639-1) → 글자 판정 방식(§3.2.1). 모르는 부호는 latin(깨짐을 덜 잡는 쪽).
LANG_SCRIPT = {
    "ko": "ko",
    "zh": "other",
    "ja": "other",
    "ar": "other",
    "fa": "other",
    "he": "other",
    "hi": "other",
    "th": "other",
    **{
        c: "latin"
        for c in (
            "en",
            "de",
            "es",
            "fr",
            "pt",
            "it",
            "nl",
            "id",
            "ms",
            "tr",
            "pl",
            "cs",
            "sk",
            "sl",
            "hr",
            "sr",
            "ro",
            "hu",
            "sv",
            "da",
            "no",
            "nb",
            "fi",
            "et",
            "lv",
            "lt",
            "vi",
            "ru",
            "uk",
            "bg",
            "el",
            "ca",
            "eu",
        )
    },
}

# ───────────────────────────── 글자 부류 지표(census s02 정규식 그대로) ─────────────────────────────

RX = {
    "hg": re.compile(r"[가-힣]"),
    "han": re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]"),
    "lat": re.compile(r"[A-Za-z]"),
    "dig": re.compile(r"[0-9]"),
    "apu": re.compile(r"[!-/:-@\[-`{-~]"),
    "l1a": re.compile(r"[\u00C0-\u017F]"),
    "l1b": re.compile(r"[\u0180-\u02FF]"),
    "grk": re.compile(r"[\u0370-\u03FF]"),
    "cyr": re.compile(r"[\u0400-\u052F]"),
    "jm": re.compile(r"[\u3131-\u318E\u1100-\u11FF\uA960-\uA97F\uD7B0-\uD7FF]"),
    "kana": re.compile(r"[\u3040-\u30FF\u31F0-\u31FF\uFF66-\uFF9F]"),
    "lxa": re.compile(r"[\u1E00-\u1EFF]"),
    "mth": re.compile(r"[\U0001D400-\U0001D7FF]"),
    "cmb": re.compile(r"[\u0300-\u036F]"),
    "gpu": re.compile(
        r"[\u00A0-\u00BF\u00D7\u00F7\u2000-\u2BFF\u3000-\u303F\u3200-\u33FF\uFE30-\uFE4F\uFF00-\uFF65\uFFA0-\uFFEF]"
    ),
    "ffd": re.compile(r"\uFFFD"),
    "pua": re.compile(r"[\uE000-\uF8FF\U000F0000-\U0010FFFF]"),
    "c01": re.compile(r"[\x01-\x03]"),
    "nul": re.compile(r"\x00"),
    "ctl": re.compile(r"[\x04-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]"),
}
WS = re.compile(r"\s+")
FFR = re.compile(r"\uFFFD+")
PUR = re.compile(r"[\uE000-\uF8FF\U000F0000-\U0010FFFF]+")
LATW = re.compile(r"[A-Za-z]+")
HG1 = re.compile(r"[가-힣]")
_STOP_TEXT = """the of and to in a is that for on with as by are be this was or from at an it which not were have has their its can we
these also but been they more other than such between into all our one may has had would there will about only who when
de la que el en y los del se las por un para con no una su al es lo como más pero sus le ya o este entre cuando sin sobre
do da em um é com não uma os no na mais as dos ao das tem seu sua ou ser muito há já está também pelo pela até isso
yang dan di dari ini itu dengan untuk dalam tidak pada adalah ke akan oleh atau juga sebagai karena ada
le les des du et est qui dans pour pas sur au par plus ce sont avec der die das und zu den von ist mit sich auf für nicht im dem ein eine als auch"""  # census s02 목록 그대로
STOP = frozenset(_STOP_TEXT.split())
SPACE_GLYPH_CHARS = "".join(
    map(chr, (0x01, 0x02, 0x03, 0xFFFE, 0xFFFF))
)  # §3.4.2 공백 글리프 표(쪽 판정·병합 공통). 정본 한 곳(D2-0185 ⑧) — 병합·검사가 여기서 가져감.
# 계약 판 2 줄끝 하이픈 예외(§3.4.2 ②): FPDFText_IsHyphen = 1 인 글자(pdfium U+0002)는 textlayer._chars 가
# '-' 로 바꿔 PageLayer.text 에 넣음 → 이 정규화·c01 셈에서는 공백 글리프 U+0002 로 보이지 않음.
# 표시 없는 U+0002 는 여전히 공백 글리프로 정규화됨(census §5 와 같음).
_SPACE_GLYPHS = re.compile("[" + re.escape(SPACE_GLYPH_CHARS) + "]")


def text_metrics(t: str) -> dict[str, int]:
    """census s02(pdfium 기준선 판)의 글자 지표. t = normalize_for_triage 를 거친 쪽 글(공백 글리프는 이미 공백)."""
    nows = WS.sub("", t)
    m = {"c": len(nows), "ws": len(t) - len(nows) - t.count("\n") - t.count("\r")}
    for k, rx in RX.items():
        m[k] = len(rx.findall(nows))
    m["oth"] = m["c"] - sum(m[k] for k in RX)
    m["ffr"] = len(FFR.findall(nows))
    lw = LATW.findall(t)
    m["lwn"] = len(lw)
    m["lws"] = sum(1 for w in lw if w.lower() in STOP)
    m["upc"] = sum(1 for ch in nows if "A" <= ch <= "Z")
    m["vow"] = sum(1 for ch in nows if ch in "aeiouAEIOU")
    m["pur"] = len(PUR.findall(nows))
    m["hcm"] = sum(1 for ch in nows if ch in COMMON_HAN) if m["han"] else 0
    m["cid"] = t.count("(cid:")
    toks = [w for w in t.split() if HG1.search(w)]
    m["ejn"], m["ejl"] = len(toks), sum(len(w) for w in toks)
    return m


# ───────────────────────────── census_rules 이식 ─────────────────────────────


def _th(cfg: TriageConfig) -> dict[str, float]:
    return {
        **TH_FIXED,
        "MIN_CHARS": cfg.page_min_chars,
        "BAD_PAGE": cfg.garbled_page_share,
        "GARBLED_FILE": cfg.garbled_file_share,
        "HD_LETTERS": cfg.hangul_missing_char_ratio,
    }


def junk_count(m: dict[str, Any], mode: str) -> int:
    j = m["ffr"] + m.get("pur", m["pua"]) + m["ctl"]
    if mode in ("ko", "latin"):
        j += m["oth"] + m["l1b"]
    if mode == "ko" or (mode == "latin" and m["c"] and m["l1a"] / m["c"] >= 0.3):
        j += m["l1a"]
    return j


def letters(m: dict[str, Any]) -> int:
    return m["hg"] + m["han"] + m["lat"] + m["kana"] + m["cyr"] + m["grk"] + m["l1a"] + m["lxa"]


def shifted(m: dict[str, Any], th: dict[str, float]) -> bool:
    if (
        m.get("lwn", 0) < th["SHIFT_MIN_WORDS"]
        or not m["lat"]
        or m["lat"] / m["c"] < 0.5
        or m["hg"] / m["c"] >= 0.05
    ):
        return False
    if m["lws"] / m["lwn"] >= th["SHIFT_STOP"]:
        return False
    return m["upc"] / m["lat"] >= th["SHIFT_UPPER"] or m["vow"] / m["lat"] < th["SHIFT_VOWEL"]


def page_class(m: dict[str, Any], mode: str, th: dict[str, float], vector_segments: int) -> str:
    """census page_class + 기준선 보정 ③(경로 조각 수). m = text_metrics ∪ 쪽 객체 지표(+ err)."""
    if m.get("err"):
        return "E"
    c = m["c"]
    if c >= th["MIN_CHARS"]:
        boxes = m["vis"] + m["inv"]
        if (
            m["cov"] >= th["OCR_COV"]
            and boxes
            and (m["inv"] + m["bur"]) / boxes >= th["OCR_HIDDEN"]
        ):
            return "O"
        j = junk_count(m, mode)
        if j / c >= th["BAD_PAGE"]:
            pu = m.get("pur", m["pua"])
            rest = j - pu
            if (
                pu / c < th["PUA_GARBLED"]
                and rest / c < th["BAD_PAGE"]
                and (mode != "ko" or m["hg"] / c >= th["PUA_KEEP_HG"])
            ):
                return "P"
            return "G"
        if shifted(m, th):
            return "G"
        if (
            mode != "other"
            and letters(m) / c < th["DROP_LETTERS"]
            and m["dig"] / c < th["DROP_DIGITS"]
            and m["gpu"] / c < th["DROP_GPU"]
        ):
            return "G"
        if (
            m["han"] >= th["HAN_MIN"]
            and m["han"] / (m["hg"] + m["han"] + m["lat"] + m["kana"]) >= th["HAN_SHARE"]
            and m["hcm"] / m["han"] < th["HAN_COMMON"]
        ):
            return "G"
        return "T"
    if (
        m["cov"] >= th["IMG_COV"]
        or m.get("imk", 0) >= th["IMK_MIN"]
        or m.get("ima", 0) >= th["IMG_AREA"]
    ):
        return "I"
    if m["pth"] >= th["VEC_PATHS"] or m.get("seg", 0) >= vector_segments:
        return "V"
    return "B"


def file_text_stats(rows: Sequence[dict[str, Any]], mode: str) -> dict[str, Any]:
    c = sum(m["c"] for m in rows)
    return dict(
        mode=mode,
        chars=c,
        hangul=sum(m["hg"] for m in rows) / c if c else 0.0,
        letters=sum(letters(m) for m in rows) / c if c else 0.0,
    )


def hangul_dropped(st: dict[str, Any], th: dict[str, float]) -> bool:
    return (
        st["mode"] == "ko"
        and st["chars"] >= th["HD_MIN_CHARS"]
        and st["hangul"] < th["HD_HANGUL"]
        and st["letters"] < th["HD_LETTERS"]
    )


def file_verdict(
    classes: Sequence[str], th: dict[str, float], text_stats: dict[str, Any] | None = None
) -> str:
    """census file_verdict. 한글 빠짐은 pdf2md 이름 `hangul_missing`(census 는 garbled 로 묶었음 — §3.2.3)."""
    n = len(classes)
    if n == 0:
        return "broken"
    k = {x: classes.count(x) for x in "ETPGOIVB"}
    k["T"] += k["P"]
    if k["E"] == n:
        return "broken"
    nb = n - k["B"]
    if nb == 0:
        return "empty"
    if (k["I"] + k["O"] + k["V"]) / nb >= th["SCAN_FILE"]:
        return "scan_only"
    if k["T"] + k["G"] and k["G"] / (k["T"] + k["G"]) >= th["GARBLED_FILE"]:
        return "garbled"
    if text_stats is not None and hangul_dropped(text_stats, th):
        return "hangul_missing"
    if k["I"] + k["O"] + k["V"] + k["G"] + k["E"]:
        return "mixed"
    return "text"


# ───────────────────────────── 옛 OCR 표지(§3.2.4) ─────────────────────────────

_KSX1001: frozenset[str] | None = None
_KANA = re.compile(r"[\u3040-\u30FF]")
_LEG_W = re.compile(r"[A-Za-z]+")
_LEG_SW_TEXT = (
    "the of and in to is that for with are was this by on as be from"  # s3_quality.SW 그대로
)
_LEG_SW = frozenset(_LEG_SW_TEXT.split())


def _ksx1001() -> frozenset[str]:
    global _KSX1001
    if _KSX1001 is None:
        s = set()
        for hi in range(0xB0, 0xC9):
            for lo in range(0xA1, 0xFF):
                with contextlib.suppress(UnicodeDecodeError):
                    s.add(bytes([hi, lo]).decode("euc_kr"))
        _KSX1001 = frozenset(s)
    return _KSX1001


def _legacy_charstats(s: str) -> dict[str, int]:
    """s1_scan.charstats 그대로."""
    c = dict(
        hangul=0,
        jamo=0,
        latin=0,
        han=0,
        cyr=0,
        arab=0,
        otherL=0,
        digit=0,
        fffd=0,
        pua=0,
        ctrl=0,
        lat1=0,
        sym=0,
        nonspace=0,
    )
    for ch in s:
        o = ord(ch)
        if ch.isspace():
            continue
        c["nonspace"] += 1
        if 0xAC00 <= o <= 0xD7A3:
            c["hangul"] += 1
        elif o < 128:
            if ch.isalpha():
                c["latin"] += 1
            elif ch.isdigit():
                c["digit"] += 1
            elif o < 32:
                c["ctrl"] += 1
        elif 0x3130 <= o <= 0x318F or 0x1100 <= o <= 0x11FF:
            c["jamo"] += 1
        elif 0x4E00 <= o <= 0x9FFF:
            c["han"] += 1
        elif o == 0xFFFD:
            c["fffd"] += 1
        elif 0xE000 <= o <= 0xF8FF or o >= 0xF0000:
            c["pua"] += 1
        elif 0xC0 <= o <= 0xFF:
            c["lat1"] += 1
            c["latin"] += 1
        elif 0x0400 <= o <= 0x04FF:
            c["cyr"] += 1
        elif 0x0600 <= o <= 0x06FF:
            c["arab"] += 1
        elif ch.isalpha():
            c["otherL"] += 1
        elif ch.isdigit():
            c["digit"] += 1
        elif unicodedata.category(ch).startswith("C"):
            c["ctrl"] += 1
        else:
            c["sym"] += 1
    return c


def legacy_flags(texts: Sequence[str], pages_total: int) -> dict[str, Any]:
    """2026-10-15 선별의 scanned·garbled 표지(s1_scan.scan + s3_quality.flags). texts = 앞 400쪽의 쪽 글.
    제목·메타 언어가 필요한 두 갈래(「한국어 제목인데 글이 한국어 아님」)는 pdf2md 입력에 제목이 없어 옮기지 못함 — 일치율은
    시험 S-legacy-census 가 잰다."""
    texts = [t.replace("\r\n", "\n").replace("\x00", "") for t in texts[:LEGACY_MAX_PAGES]]
    per = [len(t.strip()) for t in texts]
    full = "\n".join(texts)
    cs = _legacy_charstats(full)
    pages = max(pages_total, 1)
    ns = cs["nonspace"]
    let = cs["hangul"] + cs["latin"] + cs["han"] + cs["cyr"] + cs["arab"] + cs["otherL"]
    cpp = ns / pages
    pages_low = sum(1 for x in per if x < LEGACY_LOW_PAGE_CHARS)
    reasons: list[str] = []
    scanned = cpp < LEGACY_CPP or pages_low / pages > LEGACY_LOW_SHARE
    if scanned:
        reasons.append("scanned")
    ft = "\n".join(texts[:3])[:4000] + " " + (texts[-1] if texts else "")[:1500]
    hg = [ch for ch in ft if "가" <= ch <= "힣"]
    rare = (sum(1 for ch in hg if ch not in _ksx1001()) / len(hg)) if len(hg) >= 200 else 0.0
    garb = (cs["fffd"] + cs["pua"] + 5 * full.count("(cid:")) / (ns + 1)
    other_l = cs["otherL"] / (let + 1)
    jamo = cs["jamo"] / (cs["hangul"] + cs["jamo"] + 1)
    garbled = (
        garb > LEGACY_GARB
        or rare > LEGACY_RARE_HG
        or other_l > LEGACY_OTHER_L
        or jamo > LEGACY_JAMO
    )
    if (
        not scanned
        and not garbled
        and ns >= LEGACY_UNKNOWN_MIN
        and _legacy_text_lang(cs, ft, let) == "unknown"
    ):
        garbled = True
    if garbled:
        reasons.append("garbled")
    return {
        "scanned": scanned,
        "garbled": garbled,
        "reasons": reasons,
        "cpp": round(cpp, 1),
        "pages_low": pages_low,
        "pages_seen": len(texts),
    }


def _legacy_text_lang(cs: dict[str, int], ft: str, let: int) -> str:
    ns = cs["nonspace"]
    if ns < 500:
        return "none"
    if cs["hangul"] / (let + 1) >= 0.25:
        return "ko"
    if len(_KANA.findall(ft)) / (len(ft) + 1) > 0.03:
        return "ja"
    if cs["han"] / (let + 1) > 0.3:
        return "zh"
    if cs["cyr"] / (let + 1) > 0.3:
        return "ru"
    if cs["arab"] / (let + 1) > 0.3:
        return "ar/fa"
    w = _LEG_W.findall(ft)
    en_stop = sum(1 for x in w if x.lower() in _LEG_SW) / (len(w) + 1)
    if en_stop >= 0.12:
        return "en"
    if en_stop >= 0.03:
        return "latin-other"
    if let / (ns + 1) > 0.85 and cs["han"] / (let + 1) < 0.1 and cs["otherL"] / (let + 1) < 0.1:
        return "latin-other"
    return "unknown"


# ───────────────────────────── 공개 함수 ─────────────────────────────


def script_for(lang: str | None, default: str) -> str:
    """원천 언어 부호 → ko·latin·other(§3.2.1). 없으면 default, 모르는 부호는 latin."""
    if not lang:
        return default
    return LANG_SCRIPT.get(lang.strip().lower().split("-")[0], "latin")


def _page_stats(layer: PageLayer, m: dict[str, Any]) -> dict[str, Any]:
    vis = normalize_for_triage(layer.visible_text())
    toks = [w for w in vis.split() if HG1.search(w)]
    nvis = len(WS.sub("", vis))
    return {
        "chars": m["c"],
        "visible_chars": nvis,
        "invisible_chars": m["c"] - nvis if m["c"] >= nvis else 0,
        "eojeol_n": len(toks),
        "eojeol_mean": round(sum(map(len, toks)) / len(toks), 3) if toks else None,
        "pua": m["pua"],
        "c01": sum(
            layer.text.count(c) for c in SPACE_GLYPH_CHARS
        ),  # 공백으로 바꾼 공백 글리프 수(원문 기준). 줄끝 하이픈 표시(FPDFText_IsHyphen=1)는 textlayer 가 '-' 로 바꿔
        # layer.text 에 넣으므로 U+0002 로 세이지 않음(계약 판 2 — space_glyph_to_space 가 아닌 line_ends.hyphen_breaks 로 셈)
        "nul": layer.text.count("\x00"),
        "ctl": m["ctl"],
    }


def normalize_for_triage(t: str) -> str:
    """판정 전 정규화(계약 판 1.3 §3.4.2 ② — D2-0183 ⑥): U+0000 지움, 공백 글리프(U+0001~0003·U+FFFE·U+FFFF) → 공백, NFC.
    그 밖의 C0·C1 은 지우지 않는다(판정에서는 깨짐 신호 — census 와 같음; 「C0 전부를 공백으로」 안은 기각, D2-0180 ②)."""
    return unicodedata.normalize("NFC", _SPACE_GLYPHS.sub(" ", t.replace("\x00", "")))


def page_metrics(layer: PageLayer) -> dict[str, Any]:
    """쪽 하나의 판정 입력(글자 지표 ∪ 쪽 객체 지표). 쪽 오류면 err = 1."""
    if layer.error:
        m = {
            k: 0
            for k in (
                "c",
                "ws",
                "oth",
                "ffr",
                "lwn",
                "lws",
                "upc",
                "vow",
                "pur",
                "hcm",
                "cid",
                "ejn",
                "ejl",
                *RX,
            )
        }
        m.update({k: 0 for k in ("cov", "ima", "imk", "pth", "seg", "vis", "inv", "bur")})
        m["err"] = 1
        return m
    m = text_metrics(normalize_for_triage(layer.text))
    m.update(layer.metrics)
    m["err"] = 0
    return m


def classify(layers: Sequence[PageLayer], cfg: TriageConfig, script: str) -> TriageResult:
    """파일 하나의 쪽·파일 판정. layers = 그 파일의 **모든 쪽**(쪽 번호 오름차순, read_pages(chars=False) 로 충분)."""
    if cfg.invisible_ocr_layer != "exclude_and_count":
        raise ValueError(f"invisible_ocr_layer={cfg.invisible_ocr_layer!r} 는 구현되지 않음")
    if cfg.vector_path_segments is None:
        raise ValueError(
            "vector_path_segments(쪽의 경로 조각 수 문턱 — 계약 판 1.2 의 config 새 키)가 없음"
        )
    if script not in ("ko", "latin", "other"):
        raise ValueError(f"script={script!r}")
    th = _th(cfg)
    rows = [page_metrics(L) for L in layers]
    classes = [page_class(m, script, th, cfg.vector_path_segments) for m in rows]
    pages = [L.page for L in layers]
    verdict = file_verdict(classes, th, file_text_stats(rows, script))
    pc = dict(zip(pages, classes, strict=True))
    stats = {L.page: _page_stats(L, m) for L, m in zip(layers, rows, strict=True) if not L.error}
    legacy = None
    flags: list[str] = []
    prior_hit = False
    if cfg.revive_prior_ocr_only is not None and verdict != "broken":
        # 계약 판 2(D2-0223 ⑤): false·true 모두 옛 규칙을 계산해 flag 를 붙임.
        # false: 판 1 그대로 — 걸리면(text·mixed·empty) verdict 를 prior_ocr_only 로 바꿔 뺌.
        # true: 판정을 바꾸지 않고 flag prior_ocr_only 만(「되살림」 모드 — D2-0209 ⑦).
        # D2-0190 ③: 새 규칙으로 이미 파일째 빠지는 파일에도 flag 는 붙고 판정·제외 사유는 앞선 것 그대로.
        legacy = legacy_flags([L.text for L in layers], len(layers))
        prior_hit = bool(legacy["scanned"] or legacy["garbled"])
        if (
            cfg.revive_prior_ocr_only is False
            and prior_hit
            and verdict in ("text", "mixed", "empty")
        ):
            verdict = "prior_ocr_only"
    if verdict in ("scan_only", "garbled", "hangul_missing", "prior_ocr_only"):
        excluded = {p: PAGE_CLASS_REASON.get(c, "ocr_only_file") for p, c in pc.items()}
        flags = ["ocr_only"] + (["prior_ocr_only"] if prior_hit else [])
        return TriageResult(
            script=script,
            pages_total=len(layers),
            page_classes=pc,
            file_class=verdict,
            excluded=excluded,
            kept=[],
            exclude_reason="ocr_only",
            flags=flags,
            page_stats=stats,
            legacy=legacy,
        )
    excluded = {p: PAGE_CLASS_REASON[c] for p, c in pc.items() if c in PAGE_CLASS_REASON}
    kept = [p for p in pages if p not in excluded]
    reason = failure = None
    if verdict == "empty":
        reason, flags = "near_empty", ["near_empty"]
    elif verdict == "broken":  # 모든 쪽이 추출 예외(E) — census broken 과 같음(D2-0183 ⑦)
        reason, failure, kept = "conversion_error", "extract_failed", []
    # 계약 판 2: true 모드(되살림)에서 옛 규칙에 걸린 파일은 판정을 바꾸지 않되 flag 를 붙임(D2-0190 ③)
    if prior_hit:
        flags = flags + ["prior_ocr_only"]
    return TriageResult(
        script=script,
        pages_total=len(layers),
        page_classes=pc,
        file_class=verdict,
        excluded=excluded,
        kept=kept,
        exclude_reason=reason,
        flags=flags,
        page_stats=stats,
        legacy=legacy,
        failure_code=failure,
    )


def image_only() -> TriageResult:
    """형식이 image 인 행 — 열지 않고 ocr_only(§3.1·§3.2.3 ※: pages_total = null, pages_excluded = [])."""
    return TriageResult(
        script="other",
        pages_total=0,
        page_classes={},
        file_class="image_only",
        excluded={},
        kept=[],
        exclude_reason="ocr_only",
        flags=["ocr_only"],
    )
