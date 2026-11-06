# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101 — 시험
"""행이 없는 HTML 표(`<table></table>`)가 정제를 죽이지 않는다 — 빈 한 칸 표와 같은 결과로 접히고 새 통계 키는 없다(실제 실행 결함, aihub_national_archives)."""

from __future__ import annotations

import copy

import prep_v2_world as W
import pytest
from pmodel_prep import docclean as DC
from test_prep_v2_dev import _cx

EMPTIES = [
    "<table></table>",
    "<TABLE border=1></TABLE>",
    "<table>\n</table>",
    "<table><tbody></tbody></table>",
    "<table><tr></tr></table>",
    "<table><tr></tr><tr></tr></table>",
]


def _text(run, body):
    return DC.process(W.text_doc("t:1", body), run)


@pytest.mark.parametrize("tbl", EMPTIES)
def test_text_doc_with_empty_table_survives(tbl):
    run = _cx({"edition": "processed"})[0]
    out = _text(run, f"앞 문단입니다.\n\n{tbl}\n\n뒤 문단입니다.")
    assert out.dropped is None
    assert "<table" not in out.rec["text"].lower()
    assert "앞 문단입니다." in out.rec["text"] and "뒤 문단입니다." in out.rec["text"]


def test_zero_row_table_counts_as_single_cell_unwrapped_only():
    run = _cx({"edition": "processed"})[0]
    out = _text(run, "앞\n\n<table></table>\n\n뒤")
    assert out.rec["text"] == "앞\n\n뒤"
    keys = {k for k in out.st if k.startswith("tables_outcome.")}
    assert keys == {"tables_outcome.single_cell_unwrapped"}  # 새 통계 키 없음
    assert out.st["tables_outcome.single_cell_unwrapped"] == 1
    # 빈 한 칸 표와 같은 결과(글·통계)
    same = _text(run, "앞\n\n<table><tr><td></td></tr></table>\n\n뒤")
    assert same.rec["text"] == out.rec["text"]
    assert same.st["tables_outcome.single_cell_unwrapped"] == 1


def test_empty_table_next_to_a_normal_table_keeps_coordinates():
    run = _cx({"edition": "processed"})[0]
    body = "<table></table>\n\n<table><tr><th>구분</th><th>값</th></tr><tr><td>a</td><td>b</td></tr></table>"
    out = _text(run, body)
    assert "| 구분 | 값 |" in out.rec["text"] and out.st["tables_outcome.html_gfm"] == 1
    assert out.st["tables_outcome.single_cell_unwrapped"] == 1


def test_cpt_exclude_policy_is_honoured_without_crash():
    rules = W.cfg("table_rules")
    pol = copy.deepcopy(rules["cpt_by_outcome"])
    pol["single_cell_unwrapped"] = "exclude"
    rules["cpt_by_outcome"] = pol
    run = _cx({"edition": "processed"}, table_rules=rules)[0]
    for tbl in ("<table></table>", "<table><tr><td></td></tr></table>"):
        out = _text(run, f"앞 문단입니다.\n\n{tbl}\n\n뒤 문단입니다.")
        assert out.dropped is None and "<table" not in out.rec["text"]


@pytest.mark.parametrize("tbl", EMPTIES[:2])
def test_md_doc_with_empty_table_survives(tbl):
    run = _cx({"edition": "processed"}, kind="md")[0]
    pages = [
        {
            "text": f"쪽 첫 문단이 충분히 길게 이어집니다.\n\n{tbl}\n\n쪽 끝 문단이 충분히 길게 이어집니다."
        }
    ]
    out = DC.process(W.md_doc("x/e.pdf", pages), run)
    assert out.dropped is None
    assert "<table" not in out.rec["text"].lower()
    assert out.st["tables_outcome.single_cell_unwrapped"] == 1
