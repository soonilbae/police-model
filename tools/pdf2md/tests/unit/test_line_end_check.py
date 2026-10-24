# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""pdf2md.line_end_spaces 검사(D2-0196 ②) — 원시 텍스트층만으로 판정하고 병합 함수를 쓰지 않는다."""

from __future__ import annotations

import inspect

from pdf2md_unit_synth import block, epage, layer
from pmodel_pdf2md import checks, merge, quality


def _page(l1: str, l2: str, engine: str):
    L = layer(1, [(l1, 50, 100), (l2, 50, 115)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), engine)])
    po = merge.merge_page(
        L,
        E,
        respace="auto",
        detect_len=4.5,
        min_words=30,
        eojeol_fn=quality.eojeol_len,
        layer_words=None,
    )
    b = po.blocks[0]
    return L, b


def _rec(md: str, ends: list[int]) -> dict:
    n = len(md)
    return {
        "md": md,
        "line_ends": ends,
        "blocks": [
            {
                "page": 1,
                "kind": "text",
                "start_char": 0,
                "end_char": n,
                "source_bbox": (0.05, 0.1, 0.5, 0.2),
            }
        ],
        "page_map": [{"page": 1, "start_char": 0, "end_char": n}],
    }


def test_merge_output_passes_all_boundary_kinds():
    for l1, l2, eng in [
        ("공범이", "있게", "공범이 있게"),
        ("공범이 ", "있게", "공범이있게"),
        ("공범이", " 있게", "공범이있게"),
        ("다.", " -비오는", "다.-비오는"),
    ]:
        L, b = _page(l1, l2, eng)
        assert checks.line_end_problems(_rec(b.text, b.line_ends), {1: L}) == [], (l1, l2, b.text)


def test_dropped_head_space_is_caught():
    """v3 의 결함 — 텍스트층 「공범이⏎ 있게」가 「공범이있게」로 붙으면 실패."""
    L, b = _page("공범이", " 있게", "공범이있게")
    assert b.text == "공범이 있게"
    bad = _rec("공범이있게", b.line_ends)
    assert checks.line_end_problems(bad, {1: L})


def test_engine_space_left_is_caught():
    """텍스트층에 없던 공백(엔진이 끼움)이 줄 경계에 남으면 실패."""
    L, b = _page("공범이", "있게", "공범이 있게")
    assert b.text == "공범이있게"
    assert checks.line_end_problems(_rec("공범이 있게", b.line_ends), {1: L})


def test_two_spaces_is_caught():
    L, b = _page("공범이", " 있게", "공범이있게")
    assert checks.line_end_problems(_rec("공범이  있게", b.line_ends), {1: L})


def test_independent_of_merge_functions(monkeypatch):
    """병합의 함수를 깨뜨려도(공백 기록·글자 배정·맞춤) 검사는 같은 결과 — 검사가 병합 함수를 부르지 않음."""
    L, b = _page("공범이", " 있게", "공범이있게")
    good = _rec(b.text, b.line_ends)
    bad = _rec("공범이있게", b.line_ends)

    def boom(*a, **k):
        raise AssertionError("검사가 병합 함수를 불렀음")

    for name in ("normalize_layer", "assign_chars", "lcs_pairs", "align", "_compose"):
        monkeypatch.setattr(merge, name, boom)
        monkeypatch.setattr(checks, name, boom, raising=False)
    assert checks.line_end_problems(good, {1: L}) == []
    assert checks.line_end_problems(bad, {1: L})
    src = inspect.getsource(checks.line_end_problems) + inspect.getsource(checks._raw_chars)
    for name in ("normalize_layer", "assign_chars", "lcs_pairs", "merge."):
        assert name not in src.replace("raw_chars", ""), name


def test_multi_line_block_needs_line_ends():
    L, b = _page("공범이", " 있게", "공범이있게")
    out = checks.line_end_problems(_rec(b.text, []), {1: L})
    assert out and "줄끝 기록 0" in out[0]
