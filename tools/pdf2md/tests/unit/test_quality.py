# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""quality — v1 조사 규칙 이식(어절 길이·단 전환·낮은 출력·제어문자)."""

from __future__ import annotations

from pmodel_pdf2md import quality as Q


def test_eojeol_and_spacing_fail():
    assert Q.eojeol_len("") == (None, 0)
    m, n = Q.eojeol_len("결집성이다소불안정하고 " * 40)
    assert n == 40 and m == 11 and Q.spacing_fail(m, n, 4.5)
    m, n = Q.eojeol_len("결집성이 다소 불안정하고 " * 40)
    assert not Q.spacing_fail(m, n, 4.5)
    assert not Q.spacing_fail(11.0, 29, 4.5)  # 어절이 모자라면 판정하지 않음


def test_column_switches_v1_cases():
    two = [
        (50, 100, 280, 150, 300),
        (320, 110, 550, 160, 300),
        (50, 300, 280, 350, 300),
        (320, 310, 550, 360, 300),
    ]
    assert Q.column_switches(sorted(two, key=lambda b: (b[1], b[0])), 600) == 3
    assert Q.column_switches(sorted(two, key=lambda b: (b[0] > 300, b[1])), 600) == 1
    assert Q.column_switches([(50, 100, 550, 150, 300)], 600) is None


def test_low_output_pages():
    assert Q.low_output_pages({1: 100, 2: 100, 3: 10}) == [3]
    assert Q.low_output_pages({1: 0}) == [] and Q.low_output_pages({1: 0, 2: 0}) == []


def test_control_problems():
    assert Q.control_problems("가\n나") == []
    assert Q.control_problems("가\t나\x85￾(cid:12)") == [
        "U+0009 × 1",
        "U+0085 × 1",
        "U+FFFE × 1",
        "「(cid:」 × 1",
    ]
