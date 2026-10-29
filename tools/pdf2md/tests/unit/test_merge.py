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
    # 계약 판 2: 줄 안 공백 규칙(§3.4.4)은 respace 감지 여부와 무관하게 적용 — sep=raw 공백 복원
    assert po3.blocks[0].text == "가나 다라" and "respaced" not in po3.flags


def test_respace_mismatch_keeps_merge():
    L = layer(1, [("가나 다라마", 50, 100)])
    E = epage(
        1, [block("text", (0.05, 0.1, 0.9, 0.2), "가나다라")]
    )  # 엔진이 텍스트층 글자 하나를 빠뜨림
    po = _merge(L, E, words=(12.0, 30))
    # 계약 판 2: mismatch 블록에도 줄 안 공백 규칙(§3.4.4) 적용 — sep=raw 공백 복원
    assert po.blocks[0].text == "가나 다라" and po.stats["blocks_mismatch_kept"] == 1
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


# ── letterspaced 정의(§3.4.4·§10.1): 양쪽 토막이 각각 한글 한 글자 — `(?<!\S)[가-힣] [가-힣](?!\S)` ──────────


def _ls(line: str, engine: str | None = None) -> tuple[str, int]:
    """텍스트층 한 줄 line(공백은 원문 공백)을 엔진 글(기본 = 공백을 뺀 글)과 맞춰 병합 → (출력 글, letterspaced 수)."""
    L = layer(1, [(line, 50, 100)])
    E = epage(
        1,
        [block("text", (0.05, 0.1, 0.5, 0.2), line.replace(" ", "") if engine is None else engine)],
    )
    po = _merge(L, E)
    return po.blocks[0].text, po.stats.get("inline_spaces_letterspaced", 0)


def test_letterspaced_counts_isolated_single_syllables():
    """「구 분」「항 목」 — 앞뒤가 글자열 끝·공백인 낱글자 둘 사이 공백만 센다."""
    assert _ls("구 분") == ("구 분", 1)
    assert _ls("가 구 분 나") == ("가 구 분 나", 3)  # 낱글자 넷 — 틈마다 양쪽이 낱글자
    assert (
        _ls("해당 여부 구 분 비고")[1] == 1
    )  # 두 글자 낱말 사이 공백(「해당 여부」)은 낱글자가 아니라 세지 않음


def test_letterspaced_does_not_count_words_next_to_single_syllable():
    """공백 양옆이 한글 음절이어도 한쪽 토막이 두 글자 이상이면 아님(옛 코드는 이것들을 전부 셌음)."""
    for line in [
        "공범이 있게",
        "구 분류",
        "분류 구",
        "가나 다",
        "가 나다",
        "우리나라 법원은 판결한다",
    ]:
        text, n = _ls(line)
        assert text == line and n == 0, (line, n)


def test_letterspaced_ignores_non_korean_and_punctuation_neighbors():
    for line in ["a b", "구 b", "가 1", "가.나 다", "(구 분)"]:
        assert _ls(line)[1] == 0, line


def test_letterspaced_not_counted_across_line_end_without_space():
    """줄 바뀜만 있고 공백 글자가 없는 자리(「구⏎분」)는 공백이 아니라 붙은 글자 — 셈에 안 듦(글은 판 2 규칙대로 붙음)."""
    L = layer(1, [("구", 50, 100), ("분", 50, 115)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "구분")])
    po = _merge(L, E)
    assert po.blocks[0].text == "구분" and po.stats.get("inline_spaces_letterspaced", 0) == 0


def test_letterspaced_not_counted_for_engine_judged_gap():
    """텍스트층에서 바로 이웃이 아닌 짝(엔진 판단 공백)은 from_raw·from_generated 가 아니므로 letterspaced 에 안 듦."""
    L = layer(1, [("구분", 50, 100)])
    E = epage(1, [block("text", (0.05, 0.1, 0.5, 0.2), "구 분")])
    po = _merge(L, E)
    assert po.stats.get("inline_spaces_letterspaced", 0) == 0, po.stats


def test_letterspaced_counted_only_changes_the_measure_not_the_text(monkeypatch):
    """판정(본문)에는 영향 없음 — 셈 함수를 항상 거짓으로 바꿔도 출력 글은 같고 수만 0. (옛 정의 「음절 양옆」으로 되돌린 사본은 낱말 사이도 세므로 위 시험이 잡는다.)"""
    cases = ["구 분", "공범이 있게", "가 구 분 나"]
    base = [_ls(c) for c in cases]
    monkeypatch.setattr(merge, "_is_letterspaced_gap", lambda s, p: False)
    off = [_ls(c) for c in cases]
    assert [t for t, _ in base] == [t for t, _ in off]
    assert all(n == 0 for _, n in off)
    # 옛 정의(공백 양옆이 한글 음절이면 셈) 사본
    monkeypatch.setattr(
        merge,
        "_is_letterspaced_gap",
        lambda s, p: (
            0 < p < len(s) - 1
            and merge._is_single_korean(s[p - 1])
            and merge._is_single_korean(s[p + 1])
        ),
    )
    assert (
        _ls("공범이 있게")[1] == 1
    )  # 옛 정의라면 1 — 새 정의 시험(위)이 0 을 요구하므로 되돌림이 잡힌다


# ── 판 2 줄 안 공백 규칙 — D2-0226 ①(재추출 문자열도 생성 공백을 공백으로) · D2-0223 ②(남긴 블록은 엔진 공백을 지우지 않음) · M4(셈) ──


def _gen_layer(line: str, gen_at: set[int]):
    """텍스트층 한 줄(공백은 원문 공백) — gen_at 번째 글자(공백)는 pdfium 이 만든 공백으로 표시. 글자 간격 0.1em(문턱 0.15em 아래)."""
    L = layer(1, [(line, 50, 100)], cw=10.0)
    for i in gen_at:
        assert line[i] == " "
        L.generated[i] = True
    # 공백 글자가 자리(폭)를 차지하지 않게 뒤 글자를 당김 — 이웃 글자 간격이 0.1em 으로 문턱(0.15em) 아래라 기하로는 공백이 안 생김
    for i in sorted((i for i, ch in enumerate(line) if ch == " "), reverse=True):
        for j in range(i + 1, len(line)):
            x0, y0, x1, y1 = L.boxes[j]
            L.boxes[j] = (x0 - 10.0 / 600.0, y0, x1 - 10.0 / 600.0, y1)
    return L


def _chars(L):
    v = merge.normalize_layer(L)
    return v.chars, v.width_pt


def test_normalize_marks_raw_and_generated_spaces():
    chars, _ = _chars(_gen_layer("가 나 다", {3}))
    assert [c.sep for c in chars] == ["raw", "gen", "none"]


def test_respaced_text_treats_generated_space_as_space():
    """D2-0226 ①: 재추출 문자열에서도 pdfium 생성 공백 = 원래 공백(글자 간격은 문턱 0.15em 아래여도)."""
    chars, w = _chars(_gen_layer("가나 다라", {2}))
    assert merge.respaced_text(chars, w)[0] == "가나 다라"
    chars, w = _chars(_gen_layer("가나 다 라", {4}))
    assert merge.respaced_text(chars, w)[0] == "가나 다 라"  # 원문 공백(앞) + 생성 공백(뒤)
    chars, w = _chars(layer(1, [("가나다라", 50, 100)], cw=10.0))
    assert merge.respaced_text(chars, w)[0] == "가나다라"  # 가름 없고 간격이 문턱 아래 → 붙음


def test_respaced_text_line_end_rule_unchanged():
    """줄이 바뀌는 자리는 원문 공백이 있을 때만 공백(생성 공백 규칙과 무관 — 줄끝·하이픈 규칙은 그대로)."""
    chars, w = _chars(layer(1, [("가나", 50, 100), ("다라", 50, 115)]))
    assert merge.respaced_text(chars, w)[0] == "가나다라"
    chars, w = _chars(layer(1, [("가나 ", 50, 100), ("다라", 50, 115)]))
    assert merge.respaced_text(chars, w)[0] == "가나 다라"


def _inline(line: str, gen_at: set[int], engine: str, respace="auto"):
    L = _gen_layer(line, gen_at)
    E = epage(1, [block("text", (0.05, 0.1, 0.9, 0.2), engine)])
    po = _merge(L, E, respace=respace, words=(2.0, 30))
    return po, {
        k.removeprefix("inline_spaces_"): v
        for k, v in po.stats.items()
        if k.startswith("inline_spaces_")
    }


def test_inline_restored_counts_only_spots_the_engine_had_joined():
    """M4: restored = 엔진 원문에서 그 자리 공백이 0 이었는데 되살린 수. from_raw·from_generated 는 출처별 수라 엔진이 이미 띄운 자리도 듦."""
    line = "가 나 다"  # 원문 공백(1) · 생성 공백(3)
    for engine, restored in (("가나다", 2), ("가 나다", 1), ("가나 다", 1), ("가 나 다", 0)):
        po, s = _inline(line, {3}, engine)
        assert po.blocks[0].text == line, (engine, po.blocks[0].text)
        assert (s.get("from_raw"), s.get("from_generated"), s.get("restored", 0)) == (
            1,
            1,
            restored,
        ), (engine, s)


def test_inline_engine_judged_counts_only_non_adjacent_spots():
    """engine_judged = 텍스트층에서 바로 이웃이 아닌 짝(맞춤 틈)에서 엔진이 둔 공백만. 이웃 자리의 엔진 공백은 engine_removed 쪽."""
    po, s = _inline("가나다라", set(), "가나 다라")  # 이웃인데 가름 없음 → 엔진 공백 지움
    assert (
        po.blocks[0].text == "가나다라"
        and s.get("engine_removed") == 1
        and not s.get("engine_judged")
    ), s
    po, s = _inline(
        "가나다라", set(), "가 라"
    )  # 엔진이 가운데 둘을 뺌 → 가·라 는 텍스트층에서 이웃이 아님 → 엔진 공백이 판단으로 남음
    assert po.blocks[0].text == "가 라" and s.get("engine_judged") == 1, (po.blocks[0].text, s)
    assert not s.get("restored") and not s.get("from_raw") and not s.get("engine_removed"), s


def test_inline_stats_not_added_for_replaced_block_but_added_for_kept_block():
    """M4: 재추출 문자열로 바뀐 블록은 inline_spaces·letterspaced 에 더하지 않음, 못 바꿔 남긴 블록은 더함."""
    line = "가 나 다 라"  # 낱글자 넷 — 줄 안 공백이 모두 letterspaced 후보
    po, s = _inline(
        line, {3}, "가나다라", respace="always"
    )  # 엔진 글자 = 텍스트층 글자 → 재추출 문자열로 바뀜
    assert po.blocks[0].text == line and not any(s.values()), s
    po, s = _inline(line, {3}, "가나다", respace="always")  # 엔진이 끝 글자를 뺌 → 남김
    assert po.stats["blocks_mismatch_kept"] == 1
    assert (
        s.get("from_raw"),
        s.get("from_generated"),
        s.get("restored"),
        s.get("letterspaced"),
    ) == (
        1,
        1,
        2,
        2,
    ), s


def test_kept_block_on_respace_page_keeps_engine_space_at_none_spot():
    """D2-0223 ②: 재추출 대상 쪽에서 못 바꿔 남긴 블록은 가름 없는 자리의 엔진 공백을 지우지 않음. 재추출 대상이 아니면 텍스트층을 따름."""
    line = "비율은 측정값이영점일팔이다"
    engine = "비율은 측정값이영 점일팔이"  # 「다」를 빠뜨려 재추출 문자열로 못 바꿈 · 「영 점」 엔진 공백
    po, s = _inline(line, set(), engine, respace="always")
    assert po.stats["blocks_mismatch_kept"] == 1
    assert po.blocks[0].text == "비율은 측정값이영 점일팔이", po.blocks[0].text
    assert not s.get("engine_removed"), s
    po, s = _inline(line, set(), engine, respace="never")  # 재추출 대상 아님 → 텍스트층 따름
    assert po.blocks[0].text == "비율은 측정값이영점일팔이" and s.get("engine_removed") == 1, (
        po.blocks[0].text,
        s,
    )


def test_kept_block_keeps_raw_and_generated_spaces_even_when_engine_joined():
    """남긴 블록이라도 원문·생성 공백 자리는 텍스트층대로 공백(D2-0226 ①). 엔진이 끝 글자 「바」를 빠뜨려 「공백만 다름」이 성립하지
    않아야 남긴 블록이 됨(엔진에만 있는 글자는 걷어내져 공백 아닌 글자열이 같아지므로 재추출 블록이 되어 이 시험이 헛돎)."""
    po, s = _inline("가나 다라 마바", {5}, "가나다라마", respace="always")
    assert po.stats["blocks_mismatch_kept"] == 1, po.stats
    assert po.blocks[0].text == "가나 다라 마", po.blocks[0].text
    assert (s.get("from_raw"), s.get("from_generated"), s.get("restored")) == (1, 1, 2), s
