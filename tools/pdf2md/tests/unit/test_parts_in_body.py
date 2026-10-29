# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L) 한 글자 이름
"""pdf2md.no_parts_in_body(계약 판 2, §2.4.2) — 텍스트층 사본 수 대조.

보호하는 수정: `checks._layer_nonspace_str` 가 공백 글리프(SPACE_GLYPH_CHARS: U+0001~0003·U+FFFE·U+FFFF)를 건너뜀
(KCI ARTI_527460 — 글자 사이에 U+0001 이 낀 머리말이 쪽에 두 번 인쇄돼 있는데 사본 수 0 으로 읽혀 문서가 통째로 격리됨).
"""

from __future__ import annotations

import pytest
from pdf2md_unit_synth import layer
from pmodel_pdf2md import checks
from pmodel_pdf2md.triage import SPACE_GLYPH_CHARS

#: 글자 사이에 공백 글리프가 낀 머리말(NFKC 비공백 글 = HEADER)
HEADER_RAW = "경\x01찰\x01학\x01연\x01구"
HEADER = "경찰학연구"
BODY_A = "본문 첫 문장입니다"
BODY_B = "본문 둘째 문장입니다"


def _rec(
    body_blocks: list[str],
    parts: list[tuple[str, str]],
    page: int = 1,
) -> dict:
    """md = 본문 블록들을 빈 줄로 이은 것. blocks[] 는 각 블록의 오프셋."""
    md = ""
    blocks = []
    for t in body_blocks:
        start = len(md)
        md += t
        blocks.append({"page": page, "kind": "text", "start_char": start, "end_char": len(md)})
        md += "\n\n"
    return {
        "md": md,
        "blocks": blocks,
        "page_parts": [{"page": page, "role": role, "text": text} for role, text in parts],
    }


def _page_layer(*lines: str):
    return layer(1, [(ln, 50, 100 + 15 * i) for i, ln in enumerate(lines)])


# ── 공백 글리프 건너뛰기(보호 대상) ────────────────────────────────────────────────────────────


def test_layer_nonspace_str_skips_space_glyphs():
    """텍스트층 글자 사이의 공백 글리프(U+0001~0003·U+FFFE·U+FFFF)는 변환에서 공백이 되므로 비공백 문자열에 넣지 않음."""
    for g in SPACE_GLYPH_CHARS:
        L = _page_layer(f"경{g}찰{g}학")
        assert checks._layer_nonspace_str(L) == "경찰학", repr(g)


def test_layer_nonspace_str_keeps_visible_letters_only():
    """공백 글리프를 건너뛰어도 보이는 글자·NFKC 정규화는 그대로(숨은 줄·생성 줄바꿈은 빠짐)."""
    L = layer(1, [("가\x01나", 50, 100), ("숨김", 50, 115), ("ＡＢ", 50, 130)], hidden={1})
    assert checks._layer_nonspace_str(L) == "가나AB"


# ── 양성: 공백 글리프 낀 반복 머리말은 오격리하지 않음 ────────────────────────────────────────


def test_repeated_header_with_space_glyphs_not_flagged():
    """KCI 527460 꼴 — 텍스트층에 같은 머리말이 두 번(둘 다 글자 사이 U+0001): 출력 사본 2(본문 1 + 부속 1) ≤ 텍스트층 사본 2."""
    L = _page_layer(HEADER_RAW, BODY_A, HEADER_RAW)
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    assert checks.parts_in_body_problems(r, {1: L}) == []


@pytest.mark.parametrize("glyph", list(SPACE_GLYPH_CHARS))
def test_repeated_header_every_space_glyph_kind(glyph):
    raw = HEADER_RAW.replace("\x01", glyph)
    L = _page_layer(raw, BODY_A, raw)
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    assert checks.parts_in_body_problems(r, {1: L}) == [], repr(glyph)


def test_header_once_in_body_and_parts_when_printed_once_but_split_by_glyph_still_counted():
    """공백 글리프가 낀 머리말이 텍스트층에 한 번뿐이면 부속 한 곳만 인정 — 출력 사본 1 ≤ 1."""
    L = _page_layer(HEADER_RAW, BODY_A)
    r = _rec([BODY_A], [("header", HEADER)])
    assert checks.parts_in_body_problems(r, {1: L}) == []


# ── 음성 대조: 진짜 섞임은 여전히 잡힘 ────────────────────────────────────────────────────────


def test_real_mix_is_still_caught_even_with_space_glyphs():
    """텍스트층에 머리말이 한 번뿐인데 변환이 본문에도 넣음(출력 사본 2 > 텍스트층 1) → 실패."""
    L = _page_layer(HEADER_RAW, BODY_A)
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    out = checks.parts_in_body_problems(r, {1: L})
    assert len(out) == 1 and "header" in out[0] and "(1)보다 많음(2)" in out[0], out


def test_three_copies_against_two_printed_is_caught():
    """텍스트층에 두 번 인쇄됐는데 출력이 셋(본문 둘 + 부속 하나) → 실패."""
    L = _page_layer(HEADER_RAW, BODY_A, HEADER_RAW)
    r = _rec([HEADER, HEADER, BODY_A], [("header", HEADER)])
    out = checks.parts_in_body_problems(r, {1: L})
    assert len(out) == 1 and "(2)보다 많음(3)" in out[0], out


def test_without_space_glyph_skip_the_false_isolation_returns(monkeypatch):
    """음성 대조(시험의 힘): 공백 글리프를 건너뛰지 않는 사본이면 양성 사례가 오격리로 되돌아옴 — 위 양성 시험들이 이 수정을 지킨다."""
    monkeypatch.setattr(checks, "SPACE_GLYPH_CHARS", "")
    L = _page_layer(HEADER_RAW, BODY_A, HEADER_RAW)
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    out = checks.parts_in_body_problems(r, {1: L})
    assert out and "(0)보다 많음(2)" in out[0], out


# ── 방어: 텍스트층 사본 수 0 = 읽기 실패 신호 — 조용히 격리하지 않고 까닭을 적음 ──────────────────


def test_zero_layer_copies_says_part_not_found_in_layer():
    """텍스트층에서 부속 글 자체를 못 찾으면(사본 0) 판정은 그대로 실패이되 상세에 까닭이 적힘."""
    L = _page_layer("전혀 다른 글자들")
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    out = checks.parts_in_body_problems(r, {1: L})
    assert len(out) == 1, out
    assert "텍스트층에서 부속 글 자체를 못 찾음" in out[0], out
    assert "(0)보다 많음(2)" in out[0], out


def test_missing_page_layer_also_says_not_found():
    """그 쪽 텍스트층이 아예 없어도(읽기 실패) 같은 까닭이 적힘."""
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    out = checks.parts_in_body_problems(r, {})
    assert len(out) == 1 and "텍스트층에서 부속 글 자체를 못 찾음" in out[0], out


def test_nonzero_layer_copies_has_no_not_found_note():
    """사본이 있는데 모자란 보통의 섞임은 옛 문구 그대로(까닭 덧붙임 없음) — 독립 셈 스크립트가 이 앞 문구를 파싱한다."""
    L = _page_layer(HEADER_RAW, BODY_A)
    r = _rec([HEADER, BODY_A], [("header", HEADER)])
    (msg,) = checks.parts_in_body_problems(r, {1: L})
    assert "못 찾음" not in msg
    assert msg.startswith("쪽 1: header 글이 본문에도 있고 텍스트층 사본 수(1)보다 많음(2)"), msg


def test_no_body_copy_no_problem_even_when_layer_missing():
    """본문에 같은 글이 없으면(보통의 정상 변환) 텍스트층이 비어도 이 검사는 말이 없음 — 읽기 실패는 text_layer_only 몫."""
    r = _rec([BODY_A], [("header", HEADER)])
    assert checks.parts_in_body_problems(r, {}) == []
