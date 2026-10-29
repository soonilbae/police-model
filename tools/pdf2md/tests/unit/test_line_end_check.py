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


def test_heading_prefix_not_used_in_pairing():
    """D2-0240: 줄끝 앞 글자 `### 사` — 제목 표시는 짝짓기에서 빼고 `사` 만 텍스트층에 맞춤."""
    L = layer(1, [("사", 50, 100), ("후", 50, 115), ("관", 50, 130), ("리", 50, 145)])
    md = "### 사후관리"
    rec = {
        "md": md,
        "line_ends": [5],
        "blocks": [
            {
                "page": 1,
                "kind": "heading",
                "start_char": 0,
                "end_char": len(md),
                "source_bbox": (0.05, 0.10, 0.40, 0.22),
            }
        ],
        "page_map": [{"page": 1, "start_char": 0, "end_char": len(md)}],
    }
    assert checks.line_end_problems(rec, {1: L}) == []
    # 제목 표시를 본문으로 읽으면 짝을 못 맞춤 — 음성 대조
    src = inspect.getsource(checks.line_end_problems)
    assert "HEADING" in src or "_HEADING" in src


def test_cover_joined_title_records_line_ends():
    """D2-0240: 표지 세 줄이 한 제목 블록이면 줄끝을 적고, 검사도 통과."""
    L = layer(
        1,
        [
            ("수사 사례 사건기록 분석 2", 50, 80),
            ("문성준 저", 50, 200),
            ("2025", 50, 320),
        ],
    )
    E = epage(
        1,
        [
            block(
                "doc_title",
                (0.05, 0.05, 0.70, 0.50),
                "수사 사례 사건기록 분석 2 문성준 저 2025",
            )
        ],
    )
    po = merge.merge_page(
        L,
        E,
        respace="auto",
        detect_len=4.5,
        min_words=30,
        eojeol_fn=quality.eojeol_len,
        layer_words=None,
    )
    assert po.blocks and po.blocks[0].line_ends, (po.blocks[0].text if po.blocks else None)
    b = po.blocks[0]
    prefix = "#" * (b.level or 1) + " "
    md = prefix + b.text
    ends = [len(prefix) + e for e in b.line_ends]
    rec = {
        "md": md,
        "line_ends": ends,
        "blocks": [
            {
                "page": 1,
                "kind": "heading",
                "start_char": 0,
                "end_char": len(md),
                "source_bbox": (0.05, 0.05, 0.70, 0.50),
            }
        ],
        "page_map": [{"page": 1, "start_char": 0, "end_char": len(md)}],
    }
    assert checks.line_end_problems(rec, {1: L}) == [], (md, ends, b.text, b.line_ends)


def test_letterspaced_title_does_not_trip_floor():
    """D2-0240: 제목 「사후관리」 한 줄 + 같은 글자를 세로로 쪼갠 한 글자 줄은 여러 줄 블록이 아님."""
    L = layer(
        1,
        [
            ("다. 사후관리", 50, 80),
            ("사", 20, 200),
            ("후", 20, 220),
            ("관", 20, 240),
            ("리", 20, 260),
        ],
    )
    md = "## 다. 사후관리"
    rec = {
        "md": md,
        "line_ends": [],
        "blocks": [
            {
                "page": 1,
                "kind": "heading",
                "start_char": 0,
                "end_char": len(md),
                "source_bbox": (0.02, 0.02, 0.98, 0.98),
            }
        ],
        "page_map": [{"page": 1, "start_char": 0, "end_char": len(md)}],
    }
    assert checks.line_end_problems(rec, {1: L}) == []


def test_year_line_in_title_bbox_does_not_trip_floor():
    """D2-0240: 제목 상자에 연도 줄(2025)이 들어 있어도 제목 글에 연도가 없으면 여러 줄이 아님."""
    L = layer(
        1,
        [
            ("2025", 50, 40),
            ("수사 사례 사건기록 분석 2", 50, 80),
        ],
    )
    md = "### 수사 사례 사건기록 분석 2"
    rec = {
        "md": md,
        "line_ends": [],
        "blocks": [
            {
                "page": 1,
                "kind": "heading",
                "start_char": 0,
                "end_char": len(md),
                "source_bbox": (0.10, 0.10, 0.90, 0.40),
            }
        ],
        "page_map": [{"page": 1, "start_char": 0, "end_char": len(md)}],
    }
    assert checks.line_end_problems(rec, {1: L}) == []


def test_few_mismatches_are_reports_not_serious():
    """한 문서 4곳(매뉴얼 전체 변환에서 본 상한)은 보고만 — 실행을 멈추지 않음."""
    msgs = [
        f"md:manual1.pdf: 쪽 1: 줄끝 {i} 의 공백이 원시 텍스트층과 다름 — 텍스트층에는 공백 없음, 출력은 있음(앞 글자 '가나')"
        for i in range(4)
    ]
    serious, reports = checks.split_line_end_issues(msgs, {"md:manual1.pdf": 6000})
    assert serious == []
    assert reports == msgs


def test_many_mismatches_on_one_doc_are_serious():
    """한 문서 10곳 이상은 심각 — 병합이 통째로 깨진 음성 대조를 그대로 잡음."""
    msgs = [
        f"md:x.pdf: 쪽 1: 줄끝 {i} 의 공백이 원시 텍스트층과 다름 — 텍스트층에는 공백 없음, 출력은 있음(앞 글자 '가나')"
        for i in range(10)
    ]
    serious, reports = checks.split_line_end_issues(msgs, {"md:x.pdf": 12})
    assert serious == msgs
    assert reports == []


def test_fraction_threshold_when_many_line_ends():
    """줄끝 기록이 20 이상이면 문턱 = max(10, 기록÷4). 5곳/40 = 보고, 10곳/40 = 심각."""
    five = [
        f"md:y.pdf: 쪽 2: 줄끝 {i} 앞 글자 'td>II' 를 원시 텍스트층 글자에 맞추지 못함"
        for i in range(5)
    ]
    s, r = checks.split_line_end_issues(five, {"md:y.pdf": 40})
    assert s == [] and r == five
    ten = five + ["md:y.pdf: 쪽 3: 여러 줄 블록이 있는데 줄끝 기록 0"] * 5
    s2, r2 = checks.split_line_end_issues(ten, {"md:y.pdf": 40})
    assert s2 == ten and r2 == []


def test_line_end_kind_names():
    assert checks.line_end_kind("쪽 1: 여러 줄 블록이 있는데 줄끝 기록 0") == "missing_line_ends"
    assert (
        checks.line_end_kind("쪽 1: 줄끝 3 앞 글자 'td>II' 를 원시 텍스트층 글자에 맞추지 못함")
        == "unpaired"
    )
    assert (
        checks.line_end_kind(
            "쪽 1: 줄끝 3 의 공백이 원시 텍스트층과 다름 — 텍스트층에는 공백 있음, 출력은 없음"
        )
        == "space_mismatch"
    )
    assert checks.line_end_kind("쪽 1: 줄끝 3 의 공백이 하나가 아님") == "multi_space"
