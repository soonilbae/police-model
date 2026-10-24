# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""render — 쪽 표식·쪽 이음·이스케이프와 되돌림(unrender)이 닫힌 목록대로인지."""

from __future__ import annotations

from collections import Counter

from pmodel_pdf2md import render
from pmodel_pdf2md.checks import _units, text_layer_extra
from pmodel_pdf2md.merge import Cell, OutBlock, PageOut, Table


def _po(page, blocks, flags=()):
    return PageOut(page, blocks, [], list(flags))


def test_markers_map_and_continues_prev():
    a = _po(1, [OutBlock("text", "앞 문단의", (0, 0, 1, 1), line_ends=[2])])
    b = _po(2, [OutBlock("text", "이어짐", (0, 0, 1, 1), continues_prev=True)], ["respaced"])
    c = _po(4, [OutBlock("text", "#해시", (0, 0, 1, 1), continues_prev=True)])
    r = render.render_doc([a, b, c], {1: "217", 2: None, 4: None})
    md = r["md"]
    assert (
        md
        == '<!-- page: 1 label="217" -->\n앞 문단의<!-- page: 2 -->\n이어짐\n\n<!-- page: 4 -->\n\\#해시'
    )
    assert render.strip_markers(md) == "앞 문단의이어짐\n\n\\#해시"
    pm = r["page_map"]
    assert [(p["page"], md[p["start_char"] : p["end_char"]]) for p in pm] == [
        (1, "앞 문단의"),
        (2, "이어짐\n\n"),
        (4, "\\#해시"),
    ]
    assert pm[1]["flags"] == ["respaced"] and pm[0]["flags"] == []
    first = md.index("앞")
    assert r["line_ends"] == [first + 2, md.index("<!-- page: 2")]  # 쪽을 넘는 이음 자리도 줄끝
    assert all("continues_prev" in b for b in r["blocks"])


def test_escape_and_unrender_roundtrip():
    t = Table([[Cell("td", 1, 2, 'A&B<"C">')]])
    pages = [
        _po(
            1,
            [
                OutBlock("heading", "제목 <!--", (0, 0, 1, 1), level=2),
                OutBlock("text", "```코드", (0, 0, 1, 1)),
                OutBlock("table", "", (0, 0, 1, 1), table=t),
                OutBlock("figure", "", (0, 0, 1, 1)),
            ],
        )
    ]
    r = render.render_doc(pages, {1: None})
    md = r["md"]
    assert (
        "## 제목 &lt;!--" in md
        and "\\```코드" in md
        and '<td colspan="2">A&amp;B&lt;&quot;C&quot;&gt;</td>' in md
    )
    assert "<!-- figure: 1 -->" in md and r["comment_escaped"] == 1
    back = render.unrender(md[r["page_map"][0]["start_char"] :])
    assert "".join(back.split()) == "제목<!--```코드" + 'A&B<"C">'
    assert r["tables"][0]["cols"] == 2 and r["figures"][0]["n"] == 1


def test_body_chars_excludes_markup():
    r = render.render_doc(
        [_po(1, [OutBlock("text", "가 나", (0, 0, 1, 1)), OutBlock("figure", "", (0, 0, 1, 1))])],
        {1: None},
    )
    assert render.body_chars(r["md"]) == 2


def test_escape_undo_only_when_not_in_layer():
    """D2-0183 ㉑ — 원천에 처음부터 `&lt;!--` 가 있었으면 되돌리지 않고 셈, 렌더가 바꾼 것은 되돌려 셈."""
    src_had = "본문 &lt;!-- 그대로"
    assert text_layer_extra(src_had, [], _units(src_had)) == Counter()
    esc, _, n = render.escape_text("본문 <!-- 주석")
    assert n == 1 and text_layer_extra(esc, [], _units("본문 <!-- 주석")) == Counter()
    assert text_layer_extra(esc, [], _units("본문 !-- 주석")) == Counter({"<": 1})


def test_table_entities_always_undone():
    """PD41 — 표 칸 엔티티는 렌더가 넣은 것이라 언제나 되돌림(원천에 & 가 있어도 a·m·p·; 가 남지 않음)."""
    md = render.render_table(Table([[Cell("td", 1, 1, "R&D")]]))
    assert text_layer_extra(md, [], _units("R&D")) == Counter()
    assert text_layer_extra(md, [], _units("RD")) == Counter({"&": 1})


def test_line_end_space_when_layer_line_split_across_blocks():
    """파일럿(KCI ARTI_4510750 쪽 1)에서 뜬 꼴: 한 텍스트층 줄 「김재민**Ⅰ. 서 론 」 이 엔진 블록 둘로 나뉘고 그 줄 끝에
    텍스트층 공백이 있음 → 병합은 공백을 남기고 줄끝을 기록, line_end_spaces 는 통과(앞 글자 몇 개로 어림하던 검사는 거짓 실패)."""
    from pdf2md_unit_synth import H, W, block, epage, layer  # noqa: PLC0415
    from pmodel_pdf2md import merge, quality  # noqa: PLC0415
    from pmodel_pdf2md.checks import line_end_problems  # noqa: PLC0415

    lay = layer(1, [("김재민**Ⅰ. 서 론 ", 50, 100), ("Ⅱ. 이론", 50, 115)])
    blocks = [
        block("text", (45 / W, 98 / H, 95 / W, 112 / H), "김재민**"),
        block("text", (48 / W, 98 / H, 300 / W, 130 / H), "Ⅰ. 서 론 Ⅱ. 이론", index=1),
    ]
    po = merge.merge_page(
        lay,
        epage(1, blocks),
        respace="off",
        detect_len=4.5,
        min_words=30,
        eojeol_fn=quality.eojeol_len,
    )
    assert [b.text for b in po.blocks] == ["김재민**", "Ⅰ. 서 론 Ⅱ. 이론"]
    r = render.render_doc([po], {1: None})
    rec = {**r, "pages_total": 1, "pages_excluded": []}
    at = r["line_ends"][0]
    assert r["md"][at] == " " and r["md"][:at].endswith("론")
    assert line_end_problems(rec, {1: lay}) == []
    # 음성 대조: 텍스트층에 그 공백이 없으면(엔진이 끼운 공백) 잡힘
    lay2 = layer(1, [("김재민**Ⅰ. 서 론", 50, 100), ("Ⅱ. 이론", 50, 115)])
    assert line_end_problems(rec, {1: lay2})


def test_table_cell_line_ends_mapped_through_entities():
    t = Table([[Cell("td", 1, 1, "A&B", line_ends=[2]), Cell("td", 1, 1, "가나", line_ends=[1])]])
    html, ends = render.render_table_ends(t)
    assert [html[x - 1 : x + 1] for x in ends] == [";B", "가나"]
