"""tool-builder 이식 후보 규칙(순수 함수 — data-engineer 2026-10-24, D2-0216 ③ 진단). 제품 코드 import 없음.
값(문턱)은 config 후보가 아니라 도구 상수 후보 — 사람 변수가 아님(판정 기준을 바꾸지 않는 구현 세부). 단 ①-b 「pdfium 이 만든
공백을 원문 공백으로 본다」는 계약 문구(§3.4.4 「없던 공백은 만들지 않음」)의 뜻을 바꾸므로 contract-designer 결정.

① 줄·공백
  line_id_with_hyphen(chars)        — pdfium 줄끝 하이픈(FPDFText_IsHyphen = 1, 글자값 U+0002)을 「줄 바뀜」으로 본다(공백 글리프 아님)
  within_line_space(sep, eng_space, letterspaced) — 같은 줄 두 글자 사이 공백 하나를 둘지
③ 문서 단위 검사
  parts_in_body_problems_v2(rec, layer_nonspace_by_page) — 글이 같다고 막지 않고, 본문+부속의 사본 수가 텍스트층 사본 수를 넘을 때만
"""
from __future__ import annotations

import collections
import unicodedata

SPACE_GLYPHS = frozenset("\x01\x02\x03￾￿")


# ───────────── ①-a 줄끝 하이픈 ─────────────
def line_id_with_hyphen(chars):
    """chars = [(글자, is_generated, is_hyphen)] (pdfium 글자열 순서) → 글자마다 줄 번호.
    지금 제품(textlayer._chars): 줄 번호는 pdfium 이 만든 \\n 에서만 +1, U+0002 는 공백 글리프로 바뀜(merge 정규화).
    pdfium 은 줄끝 하이픈으로 낱말을 이으면 그 하이픈을 U+0002(IsHyphen=1)로 내고 줄바꿈 글자를 만들지 않는다
    (v4 표본 ㉠: KCI 10872722 쪽 2 「condi\\x02tions」, IsHyphen=1 34자, 생성 \\n 63) → 줄 번호가 안 바뀌어 line_ends 가 빠지고,
    공백 글리프로 바뀌어 「space_after」 가 켜짐(엔진이 하이픈을 지워 붙였으므로 지금은 공백이 안 들어가지만, 줄 안 공백을
    텍스트층대로 되살리는 ①-b 를 넣으면 「condi tions」 가 됨 — 그래서 ①-b 와 함께 반드시 이 규칙이 먼저 필요).
    규칙: is_hyphen 글자 **뒤에서** 줄 번호 +1, 그 글자는 공백도 글자도 아님(버림 — 하이픈 존재는 prep 이 볼 수 있게 셈만).
    """
    out = []
    line = 0
    for ch, gen, hyph in chars:
        out.append(line)
        if (gen and ch == "\n") or hyph:
            line += 1
    return out


# ───────────── ①-b 줄 안 공백 ─────────────
def within_line_space(sep: str, engine_space: bool, letterspaced: bool = False, honor_generated: bool = True) -> bool:
    """같은 텍스트층 줄 안의 이웃 두 글자(엔진 글자 짝이 텍스트층에서 연달아 있음) 사이에 공백 하나를 둘지.
    sep = 텍스트층 가름: 'raw'(원문 공백 글자·공백 글리프 — 하이픈 제외) | 'gen'(pdfium 이 간격으로 만든 공백만) | 'none'
    engine_space = 엔진 문자열에 그 자리 공백이 있었나.
    지금 제품: engine_space 그대로(merge._compose — 줄 안에서는 엔진 공백만). v4 결과 ㉠: 텍스트층에 가름이 있는데 엔진이 붙인 곳
    KCI 659+28+2, 매뉴얼 57+7+40(공백 계열), 반대로 텍스트층에 가름이 없는데 엔진이 띄운 곳 KCI 276·매뉴얼 78(「박 진 훈 ,」「0 . 1 8」).
    후보 규칙(대칭): 줄 안 공백은 텍스트층을 따름 — raw 면 공백, gen 이면 honor_generated 일 때 공백, none 이면 공백 없음.
    letterspaced(한글 한 글자씩 벌린 조판 「구 분」 — 양쪽 토막이 한 글자)는 엔진 판단을 둠(엔진이 붙인 쪽이 낱말로 맞음, v4 매뉴얼 113곳).
    오탐 위험: gen 을 따르면 글자 간격이 넓은 조판(제목 「《참 고 문 헌》」)이 띄어짐 — 원문 모양 그대로라 계약상 허용, 이음은 prep.
    pdfium 생성 공백과 엔진 공백의 일치율 ㉠ v4 KCI 101,198 / (101,198 + 719) = 99.3% — gen 이 낱말 경계라는 근거.
    """
    if letterspaced:
        return engine_space
    if sep == "raw":
        return True
    if sep == "gen":
        return honor_generated or engine_space
    return False


# ───────────── ③ 쪽 부속이 본문에 섞임 ─────────────
def _units(s: str) -> str:
    return "".join(u for u in unicodedata.normalize("NFKC", s) if not u.isspace())


def _count(hay: str, needle: str) -> int:
    n = k = 0
    while needle:
        k = hay.find(needle, k)
        if k < 0:
            break
        n += 1
        k += len(needle)
    return n


def parts_in_body_problems_v2(blocks_by_page, parts, layer_nonspace_by_page, forbidden=("header", "footer", "page_number", "footnote", "margin_note")):
    """blocks_by_page = {쪽: [본문 블록 글(렌더 되돌린 것)]}, parts = [{page, role, text}],
    layer_nonspace_by_page = {쪽: 그 쪽 보이는 텍스트층 공백 아닌 글자열(NFKC)}.
    지금 제품(checks.parts_in_body_problems): 부속 글(공백 뺌) = 같은 쪽 어떤 본문 블록 글 → 실패. v4 격리 3편이 모두 이 판정:
    머리말과 같은 글이 그 쪽에 따로 한 번 더 인쇄됨(논문 제목 = 머리말, 표어가 위·아래 두 번) — 텍스트층에 2번 있음 ㉠.
    병합은 엔진 블록 하나를 본문이나 부속 한 곳에만 보냄(merge_page 의 continue) → 「같은 블록이 양쪽」은 구조상 생기지 않고,
    글 일치 판정은 원문 반복만 잡는다(계약 §2.4.2 「같은 글이 본문에 따로 나오는 것은 막지 않음」과 어긋남).
    후보: 같은 쪽에서 그 글이 (본문 블록 + 금지 역할 부속)에 나온 수 > 텍스트층에 나온 수 일 때만 실패(변환이 사본을 만든 것).
    """
    out = []
    body_units = {p: [_units(t) for t in ts] for p, ts in blocks_by_page.items()}
    seen = set()
    for pp in parts:
        if pp["role"] not in forbidden:
            continue
        t = _units(pp["text"])
        if not t or (pp["page"], t) in seen:
            continue
        seen.add((pp["page"], t))
        in_body = sum(1 for b in body_units.get(pp["page"], []) if b == t)
        if not in_body:
            continue
        in_parts = sum(1 for q in parts if q["page"] == pp["page"] and q["role"] in forbidden and _units(q["text"]) == t)
        in_layer = _count(layer_nonspace_by_page.get(pp["page"], ""), t)
        if in_body + in_parts > in_layer:
            out.append(f"쪽 {pp['page']}: {pp['role']} 글이 본문에도 있고 텍스트층 사본 수({in_layer})보다 많음({in_body + in_parts}) — {t[:30]!r}")
    return out


if __name__ == "__main__":
    # 자기 확인(장난감 입력)
    assert line_id_with_hyphen([("a", False, False), ("\x02", False, True), ("b", False, False)]) == [0, 0, 1]
    assert within_line_space("raw", False) and not within_line_space("none", True) and within_line_space("gen", False)
    assert within_line_space("raw", False, letterspaced=True) is False
    assert parts_in_body_problems_v2({39: ["공공안전 인프라"]}, [{"page": 39, "role": "header", "text": "공공안전 인프라"}],
                                     {39: _units("공공안전 인프라") * 2}) == []
    assert parts_in_body_problems_v2({39: ["공공안전 인프라"]}, [{"page": 39, "role": "header", "text": "공공안전 인프라"}],
                                     {39: _units("공공안전 인프라")}) != []
    print("ok")
