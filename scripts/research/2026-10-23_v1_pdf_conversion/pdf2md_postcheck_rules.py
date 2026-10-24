"""pdf2md 변환 전·후 검사 규칙 — 순수 함수 (tool-builder 이식 후보, 2026-10-23 v1 PDF 변환 오류 조사).
값(임계)은 config 후보이고 기본값은 이번 실측에서 나왔다. 실행: python3 -I pdf2md_postcheck_rules.py (자기시험).
"""
from __future__ import annotations
import re
import unicodedata

HG = re.compile(r"[가-힣]")
_STD_STREAM_FILTERS = {"FlateDecode", "LZWDecode", "ASCII85Decode", "ASCIIHexDecode", "RunLengthDecode",
                       "CCITTFaxDecode", "JBIG2Decode", "DCTDecode", "JPXDecode", "Crypt", "Standard",
                       "Fl", "LZW", "A85", "AHx", "RL", "CCF", "DCT"}

# ── 변환 전 판정 ─────────────────────────────────────────────
def precheck_bytes(head: bytes, size: int, tail: bytes = b"") -> str | None:
    """파일 앞머리(권장 256 KB)·꼬리(권장 8 KB)만으로 변환하지 않을 사유. None 이면 통과.
    v1 실측: 0바이트 3건, AppleDouble 스텁 212B, HTML 을 PDF 로 받은 3,352건, KCI 암호 17편
    (비표준 처리기 `/Filter /HLSW:TYP6` 13 · `/Filter/Adobe.*` 4 — 둘 다 트레일러에 `/Encrypt`)."""
    if size == 0:
        return "empty_file"
    if not head.startswith(b"%PDF-"):
        if head[:4] == b"\x00\x05\x16\x07":
            return "appledouble_stub"
        if head.lstrip()[:1] == b"<":
            return "html_not_pdf"
        return "not_pdf_magic"
    if b"/Encrypt" in tail or b"/Encrypt" in head:
        names = {m.decode("latin-1") for m in re.findall(rb"/Filter\s*/([A-Za-z0-9:_.#-]+)", head + tail)}
        odd = sorted(n for n in names if n not in _STD_STREAM_FILTERS)
        return ("custom_security_handler:" + odd[0]) if odd else "encrypted_standard"
    return None

# ── 쪽 텍스트 품질 ───────────────────────────────────────────
def eojeol_len(text: str) -> tuple[float, int]:
    """한글이 든 공백 어절의 평균 길이와 개수 (D2-0024 탐지기와 같은 정의)."""
    toks = [w for w in text.split() if HG.search(w)]
    return (sum(map(len, toks)) / len(toks), len(toks)) if toks else (0.0, 0)

def spacing_loss(text: str, min_tokens: int = 30, thr: float = 4.5) -> bool:
    el, n = eojeol_len(text)
    return n >= min_tokens and el > thr

_CID = re.compile(r"\(cid:\d+\)")
def char_defects(text: str) -> dict:
    """글자 깨짐 신호. v1 산출 실측: NUL 51,530 · C1 제어 수백 · PUA 7,481 · FFFD 1,632 · 호환 한자 수백."""
    out = {"fffd": 0, "pua": 0, "c0": 0, "c1": 0, "nul": 0, "cid": len(_CID.findall(text)),
           "jamo_isolated": 0, "cjk_compat": 0, "conjoining_jamo": 0}
    for c in text:
        o = ord(c)
        if c == "�": out["fffd"] += 1
        elif 0xE000 <= o <= 0xF8FF or o >= 0xF0000: out["pua"] += 1
        elif o == 0: out["nul"] += 1
        elif o < 32 and c not in "\n\t\r": out["c0"] += 1
        elif 0x80 <= o <= 0x9F: out["c1"] += 1
        elif 0x3131 <= o <= 0x318E: out["jamo_isolated"] += 1
        elif 0xF900 <= o <= 0xFAFF: out["cjk_compat"] += 1
        elif 0x1100 <= o <= 0x11FF: out["conjoining_jamo"] += 1
    return out

_EN_STOP = {"the", "of", "and", "in", "to", "is", "for", "with", "on", "by", "contents", "abstract", "introduction"}
def shifted_ascii(text: str, max_shift: int = 40) -> int:
    """글꼴 부호가 일정하게 밀린 텍스트층(v1 psi_paper222: 'Contents'→'&RQWHQWV', 부호 −29)을 찾는다.
    되돌리는 이동량(+k)을 돌려주고, 0 이면 밀림 없음. 고치지 않는다 — 그 쪽을 깨짐으로 표시하는 데만 쓴다.
    글자(라틴)가 없는 낱말은 뺀다('10'→'ON'·'2)'→'OF' 오탐). 서로 다른 불용어 3종 이상이 살아나야 한다."""
    words = [w for w in re.findall(r"[!-~]{2,}", text) if any(c.isalpha() for c in w)][:600]
    def kinds(ws):
        return {w.lower() for w in ws if w.lower() in _EN_STOP}
    base = len(kinds(words))
    best, arg = base, 0
    for k in range(1, max_shift + 1):
        sh = ["".join(chr(ord(ch) + k) if 33 <= ord(ch) + k <= 126 else ch for ch in w) for w in words]
        h = len(kinds(sh))
        if h > best:
            best, arg = h, k
    return arg if best >= 3 and best >= 2 * base + 2 else 0

# ── 읽기 순서 ─────────────────────────────────────────────────
def column_switches(blocks: list[tuple[float, float, float, float, int]], page_width: float) -> int | None:
    """블록 (x0,y0,x1,y1,글자수) 를 **주어진 순서대로** 읽을 때 왼단↔오른단 전환 수. 2단 쪽이 아니면 None.
    단 순서(왼 전부 → 오른 전부)면 1. v1 의 (y,x) 정렬은 KCI 2단 쪽 97.8% 에서 >1 이었다(표본 600편)."""
    body = [b for b in blocks if b[4] >= 20]
    tot = sum(b[4] for b in body) or 1
    side = ["L" if b[2] <= 0.56 * page_width else ("R" if b[0] >= 0.44 * page_width else "S") for b in body]
    lc = sum(b[4] for b, s in zip(body, side) if s == "L"); rc = sum(b[4] for b, s in zip(body, side) if s == "R")
    if lc < 0.2 * tot or rc < 0.2 * tot:
        return None
    seq = [s for s in side if s != "S"]
    return sum(1 for a, b in zip(seq, seq[1:]) if a != b)

_SENT_END = set("다요음함됨임")
def marker_inside_sentence(prev_text: str, next_text: str) -> bool:
    """머리말·꼬리말·쪽 번호·각주 덩어리가 문장 한가운데 끼었나 (v1: 30,270곳 · 1,309문서)."""
    p, n = prev_text.rstrip(), next_text.lstrip()
    return bool(p and n and HG.match(p[-1]) and p[-1] not in _SENT_END and HG.match(n[0]))

def classify_line_join(left_tok: str, right_tok: str, freq: dict) -> str:
    """한글-한글 줄바꿈 자리: 'mid_word'(붙임) / 'boundary'(띄움) / 'undecided'(모델·prep 로).
    v1 s02 는 전부 붙였다 — 판정 가능한 것 중 경계가 academic 42.6%·manual 53.3% 였다(코퍼스 빈도 추정)."""
    if freq.get(left_tok + right_tok, 0) >= 2:
        return "mid_word"
    if freq.get(left_tok, 0) >= 2 and freq.get(right_tok, 0) >= 2:
        return "boundary"
    return "undecided"


from collections import Counter as _Counter
def not_in_text_layer(out_text: str, layer_text: str) -> tuple[int, float]:
    """출력 쪽 글자 중 텍스트층에 없는 글자 수와 비율(공백·마크업 제외, NFC 비교).
    MinerU 는 txt 모드에서도 OCR-rec 4,516건·VLM 2,451건·수식 821건을 돌렸다(policecorpus 140작업 로그) —
    표 셀·그림 서술·수식이 텍스트층이 아닌 모델 글자일 수 있다. 0 에 가까워야 「OCR 안 씀」이 참이다."""
    def norm(t):
        t = unicodedata.normalize("NFC", re.sub(r"<[^>]+>|\s|[#|*_`$\\{}^]", "", t))
        return _Counter(t)
    o, l = norm(out_text), norm(layer_text)
    extra = sum((o - l).values())
    return extra, extra / max(1, sum(o.values()))

# ── 변환 후 검사 ─────────────────────────────────────────────
_PAGE = re.compile(r"<!-- page: (\d+)(?: label=\"[^\"]*\")? -->")
def page_marker_check(md: str, n_pages: int, excluded: set[int] = frozenset()) -> list[str]:
    """쪽 표식 = 쪽수(제외 쪽 빼고), 1부터 오름차순, 빠짐·겹침 없음. v1 은 108,102쪽 전부 표식 0."""
    got = [int(x) for x in _PAGE.findall(md)]
    want = [i for i in range(1, n_pages + 1) if i not in excluded]
    errs = []
    if got != want:
        errs.append(f"page_markers {len(got)} != expected {len(want)}")
    if not unicodedata.is_normalized("NFC", md):
        errs.append("not_nfc")
    d = char_defects(md)
    for k in ("nul", "c0", "c1", "cid"):
        if d[k]:
            errs.append(f"{k}={d[k]}")
    return errs

def output_ratio_outlier(out_chars_per_page: float, source_median: float, frac: float = 0.5) -> bool:
    """파일마다 출력/쪽이 소스 중앙값의 절반 미만이면 연다 (v1 manual: 70파일·1,463쪽)."""
    return out_chars_per_page < frac * source_median

if __name__ == "__main__":
    # 양성·음성 대조
    assert precheck_bytes(b"", 0) == "empty_file"
    assert precheck_bytes(b"<!DOCTYPE html>", 100) == "html_not_pdf"
    assert precheck_bytes(b"%PDF-1.4\n2203 0 obj\n<< /Filter /HLSW:TYP6 ", 10, b"trailer <</Encrypt 2203 0 R>>").startswith("custom_security_handler:HLSW")
    assert precheck_bytes(b"%PDF-1.4\n1 0 obj<</Filter/FlateDecode>> 9 0 obj<</Filter/Adobe.APS", 10, b"/Encrypt 9 0 R").startswith("custom_security_handler:Adobe")
    assert precheck_bytes(b"%PDF-1.4\n9 0 obj<</Filter/Standard/V 2>>", 10, b"/Encrypt 9 0 R") == "encrypted_standard"
    assert precheck_bytes(b"%PDF-1.7\n1 0 obj << /Filter /FlateDecode >>", 10) is None
    assert spacing_loss("결집성이다소불안정하고 " * 40) and not spacing_loss("결집성이 다소 불안정하고 " * 40)
    assert shifted_ascii("&RQWHQWV ,QWURGXFWLRQ WKH RI DQG WKH") == 29 and shifted_ascii("Contents Introduction the of and") == 0
    two = [(50, 100, 280, 150, 300), (320, 110, 550, 160, 300), (50, 300, 280, 350, 300), (320, 310, 550, 360, 300)]
    assert column_switches(sorted(two, key=lambda b: (b[1], b[0])), 600) == 3       # v1 식 정렬: 섞임
    assert column_switches(sorted(two, key=lambda b: (b[0] > 300, b[1])), 600) == 1  # 단 순서
    assert column_switches([(50, 100, 550, 150, 300)], 600) is None
    assert marker_inside_sentence("가정폭", "력, 아동학대") and not marker_inside_sentence("연구를 진행하였다", "다음")
    f = {"신속한": 5, "수": 9, "있겠으나": 3}
    assert classify_line_join("신", "속한", f) == "mid_word" and classify_line_join("수", "있겠으나", f) == "boundary"
    md = '<!-- page: 1 label="217" -->\n본문\n<!-- page: 2 -->\n본문'
    assert page_marker_check(md, 2) == [] and page_marker_check("본문\x00", 1) != []
    assert char_defects("조직공정성,\x00 조직")["nul"] == 1 and char_defects("acc\x88s")["c1"] == 1
    assert not_in_text_layer("| 강력범죄 | 23,443 |", "강력범죄 23,443")[0] == 0
    assert not_in_text_layer("Pure geometric grid pattern", "")[1] == 1.0
    print("selftest ok")
