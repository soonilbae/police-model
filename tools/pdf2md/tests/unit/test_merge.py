# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""merge — 정규화·배정·걷어냄·줄끝·기하 재추출·표(단위, PDF 없이 합성 PageLayer)."""

from __future__ import annotations

from pdf2md_unit_synth import block, epage, layer
from pmodel_pdf2md import merge, quality


def _merge(L, E, respace="auto", words=None):
    return merge.merge_page(
        L,
        E,
        respace=respace,
        detect_len=4.5,
        min_words=30,
        eojeol_fn=quality.eojeol_len,
        layer_words=words,
    )


def test_lcs_pairs_exact():
    a, b = list("abcbdab"), list("bdcaba")
    pairs = merge.lcs_pairs(a, b)
    assert len(pairs) == 4
    assert all(a[i] == b[j] for i, j in pairs)
    assert [i for i, _ in pairs] == sorted(i for i, _ in pairs) and [j for _, j in pairs] == sorted(
        j for _, j in pairs
    )
    assert merge.lcs_pairs([], b) == [] and merge.lcs_pairs(a, []) == []


def test_normalize_closed_table():
    L = layer(1, [("가\x00나\x01다\ufffe라\x07마\x85바\uffff사", 50, 100)])
    v = merge.normalize_layer(L)
    assert "".join(c.ch for c in v.chars) == "가나다라마바사"
    assert v.counts["nul_removed"] == 1 and v.counts["space_glyph_to_space"] == 1
    assert v.counts["fffe_to_space"] == 2 and v.counts["other_removed"] == 2
    assert [c.space_after for c in v.chars][:3] == [False, True, True]


def test_normalize_nfd_and_invisible():
    L = layer(1, [("각 나", 50, 100), ("숨은제목", 50, 140)], hidden={1})
    v = merge.normalize_layer(L)
    assert [c.ch for c in v.chars] == ["각", "나"]
    assert v.counts["invisible"] == 4


def test_strip_engine_chars_not_in_layer():
    L = layer(1, [("가나다 라마", 50, 100)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "가나다 ▣OCR▣ 라마 \\alpha")])
    po = _merge(L, E)
    assert po.blocks[0].text == "가나다 라마"
    assert po.stats["chars_stripped"] == 5 + 6
    assert po.stripped_by_kind["text"] == 11


def test_line_end_engine_space_removed_and_recorded():
    L = layer(1, [("공범이 있", 50, 100), ("게 된다", 50, 115)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "공범이 있 게 된다")])
    po = _merge(L, E)
    b = po.blocks[0]
    assert b.text == "공범이 있게 된다"
    assert b.line_ends == [5]
    assert po.stats["engine_spaces_removed"] == 1


def test_line_end_keeps_layer_space():
    L = layer(1, [("공범이 있다 ", 50, 100), ("그리고", 50, 115)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "공범이 있다 그리고")])
    b = _merge(L, E).blocks[0]
    assert b.text == "공범이 있다 그리고" and b.line_ends == [6]


def test_parts_unplaced_and_order_kept():
    L = layer(1, [("오른쪽", 400, 100), ("왼쪽", 50, 300), ("- 7 -", 280, 760), ("밖글", 300, 500)])
    E = epage(
        1,
        [
            block("text", (0.6, 0.1, 0.9, 0.15), "오른쪽", index=0),
            block("text", (0.05, 0.35, 0.3, 0.4), "왼쪽", index=1),
            block("page_number", (0.4, 0.94, 0.7, 0.98), "- 7 -", index=2),
        ],
    )
    po = _merge(L, E)
    assert [b.text for b in po.blocks] == ["오른쪽", "왼쪽"]  # 엔진 순서 그대로(다시 정렬하지 않음)
    roles = {p["role"]: p["text"] for p in po.parts}
    assert roles == {"page_number": "- 7 -", "unplaced": "밖글"}


def test_figure_and_formula_text_to_parts():
    L = layer(1, [("그림속글", 50, 100), ("수식글", 50, 300)])
    E = epage(
        1, [block("image", (0.05, 0.1, 0.5, 0.2)), block("equation", (0.05, 0.35, 0.5, 0.4), "x^2")]
    )
    po = _merge(L, E)
    assert [b.kind for b in po.blocks] == ["figure"]
    assert {p["role"]: p["text"] for p in po.parts} == {
        "figure_text": "그림속글",
        "formula_text": "수식글",
    }
    assert po.stats["formula_blocks"] == 1


def test_respace_only_when_detected_and_only_spaces_change():
    txt = "가나다라" * 3
    L = layer(1, [(txt, 50, 100)], cw=10.0)
    # 글자 폭 9pt·간격 1pt → 0.1em: 문턱 0.15 아래라 띄우지 않음, 같은 글이라 respaced 표시 없음
    E = epage(1, [block("text", (0.05, 0.1, 0.9, 0.2), txt)])
    po = _merge(L, E, words=(12.0, 30))
    assert po.stats["respace_detected"] == 1 and "respaced" not in po.flags
    L2 = layer(1, [("가나 다라", 50, 100)], cw=10.0)
    E2 = epage(1, [block("text", (0.05, 0.1, 0.9, 0.2), "가나다라")])
    po2 = _merge(L2, E2, words=(12.0, 30))
    assert po2.blocks[0].text == "가나 다라" and "respaced" in po2.flags
    po3 = _merge(L2, E2, words=(2.0, 30))
    assert po3.blocks[0].text == "가나다라" and "respaced" not in po3.flags


def test_respace_mismatch_keeps_merge():
    L = layer(1, [("가나 다라마", 50, 100)])
    E = epage(
        1, [block("text", (0.05, 0.1, 0.9, 0.2), "가나다라")]
    )  # 엔진이 텍스트층 글자 하나를 빠뜨림
    po = _merge(L, E, words=(12.0, 30))
    assert po.blocks[0].text == "가나다라" and po.stats["blocks_mismatch_kept"] == 1
    E2 = epage(
        1, [block("text", (0.05, 0.1, 0.9, 0.2), "다라마가나")]
    )  # 블록 안 순서가 텍스트층과 다르면 LCS 밖 글자는 걷힘
    assert _merge(L, E2).blocks[0].text in ("다라마", "가나")


def test_table_cells_stripped_structure_kept():
    L = layer(1, [("강력범죄 23,443", 50, 100)])
    html = '<table><tr><td>강력범죄</td><td colspan="2">23,443▣</td></tr><tr><td>모델글</td></tr></table>'
    E = epage(1, [block("table", (0.05, 0.1, 0.9, 0.2), html=html)])
    po = _merge(L, E)
    t = po.blocks[0].table
    assert [[c.text for c in r] for r in t.rows] == [["강력범죄", "23,443"], [""]]
    assert t.shape() == {"rows": 2, "cols": 3, "cells": 3, "merged_cells": 1, "nested": 0}
    assert po.stats["table_empty_cells"] == 1 and po.stats["chars_stripped"] == 4


def test_heading_depth():
    assert merge.heading_depth("doc_title", None) == 1
    assert merge.heading_depth("paragraph_title", None) == 2
    assert merge.heading_depth("paragraph_title", 1) == 2
    assert merge.heading_depth("paragraph_title", 5) == 3


def test_figure_footnote_is_caption_and_below_min_counted():
    L = layer(1, [("그림 주석", 50, 100)])
    E = epage(1, [block("image_footnote", (0.05, 0.1, 0.5, 0.2), "그림 주석")])
    po = _merge(L, E, words=(12.0, 5))
    assert [b.kind for b in po.blocks] == ["caption"]
    assert po.stats["respace_below_min_tokens"] == 1 and not po.spacing_lost


def test_block_types_one_set_with_engine_worker():
    """PD49 — 병합의 type 표가 정본 model.ENGINE_* 그 자체이고, 엔진 펼침의 알려진 type(engine/worker.KNOWN)과 한 벌."""
    import ast  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    from pmodel_pdf2md import model  # noqa: PLC0415

    assert merge.BODY_KIND is model.ENGINE_BLOCK_KIND and merge.PART_ROLE is model.ENGINE_PART_ROLE
    assert merge.FORMULA_TYPES is model.ENGINE_FORMULA_TYPES
    src = Path(merge.__file__).with_name("engine") / "worker.py"
    tree = ast.parse(src.read_text(encoding="utf-8"))
    known = next(
        (
            n.value
            for n in tree.body
            if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "KNOWN" for t in n.targets)
        ),
        None,
    )
    if known is not None and isinstance(known, ast.Set | ast.List | ast.Tuple):
        assert set(ast.literal_eval(known)) == set(model.ENGINE_BLOCK_TYPES)


def test_table_without_html_goes_to_unplaced():
    L = layer(1, [("가나 다라", 50, 100), ("본문", 50, 400)])
    E = epage(
        1,
        [
            block("table", (0.0, 0.1, 1.0, 0.15), "가나 다라"),
            block("text", (0.0, 0.49, 1.0, 0.53), "본문"),
        ],
    )
    po = _merge(L, E)
    assert [b.kind for b in po.blocks] == ["text"]
    assert po.parts == [{"page": 1, "role": "unplaced", "text": "가나 다라"}]
    assert po.stats["table_no_html"] == 1 and po.stats["chars_unplaced"] == 4


def test_leading_space_of_next_line_is_kept_as_one_space():
    """D2-0196 ①: 공백이 다음 텍스트층 줄 머리에 있어도 줄 경계의 공백 하나로 남는다(「번짐이 있⏎ 다.」)."""
    L = layer(1, [("번짐이 있", 50, 100), (" 다.", 50, 115)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "번짐이 있 다.")])
    b = _merge(L, E).blocks[0]
    assert b.text == "번짐이 있 다." and b.line_ends == [5]


def test_line_boundary_space_rule_all_cases():
    """텍스트층 공백 위치 4가지 × 엔진 공백 유무: 끝/머리/없음/둘 다(→ 하나) — 엔진이 끼운 공백은 남지 않는다."""
    cases = [
        (("공범이", "있게"), "공범이있게"),  # 텍스트층에 공백 없음 → 없음(엔진이 끼운 공백도 지움)
        (("공범이 ", "있게"), "공범이 있게"),  # 앞 줄 끝에 공백
        (("공범이", " 있게"), "공범이 있게"),  # 다음 줄 머리에 공백(PD56)
        (("공범이 ", " 있게"), "공범이 있게"),  # 양쪽 → 공백 하나
        (("다.", " -비오는"), "다. -비오는"),
    ]
    for (l1, l2), want in cases:
        for engine in (
            want,
            "공범이 있게" if "공범이" in want else "다. -비오는",
            want.replace(" ", ""),
        ):
            L = layer(1, [(l1, 50, 100), (l2, 50, 115)])
            E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), engine)])
            b = _merge(L, E).blocks[0]
            assert b.text == want, (l1, l2, engine, b.text)
            assert len(b.line_ends) == 1 and b.text[b.line_ends[0] - 1] != " "


def test_space_glyph_at_line_head_counts_as_space():
    """정규화로 공백이 되는 공백 글리프(U+0001)가 다음 줄 머리에 있어도 공백 하나."""
    L = layer(1, [("공범이", 50, 100), ("\x01있게", 50, 115)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "공범이있게")])
    assert _merge(L, E).blocks[0].text == "공범이 있게"


def test_table_cell_line_boundary_head_space_kept():
    """표 칸 안 줄 바뀜도 같은 규칙 — 다음 줄 머리 공백이 칸 글에 남는다."""
    L = layer(1, [("확인에", 50, 100), (" 필요한", 50, 115)])
    html = "<table><tr><td>확인에필요한</td></tr></table>"
    E = epage(1, [block("table", (0.05, 0.1, 0.5, 0.2), html=html)])
    c = _merge(L, E).blocks[0].table.rows[0][0]
    assert c.text == "확인에 필요한" and c.line_ends == [3]


def test_table_cell_line_end_recorded():
    """수사 교재 17쪽 「확인에⏎필요한」: 표 칸 안 텍스트층 줄 바뀜도 줄끝으로 기록(칸 글자는 그대로)."""
    L = layer(1, [("확인에", 50, 100), ("필요한", 50, 115)])
    html = "<table><tr><td>확인에필요한</td></tr></table>"
    E = epage(1, [block("table", (0.05, 0.1, 0.5, 0.2), html=html)])
    c = _merge(L, E).blocks[0].table.rows[0][0]
    assert c.text == "확인에필요한" and c.line_ends == [3]
