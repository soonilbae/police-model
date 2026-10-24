# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""labels — 인쇄 쪽 번호는 같은 차이가 절반 이상·3쪽 이상일 때만, 맞는 쪽에만(§3.5.3)."""

from __future__ import annotations

from pmodel_pdf2md import labels


def _parts(m):
    return [{"page": p, "role": "page_number", "text": t} for p, t in m.items()]


def test_consistent_offset():
    got, conflict = labels.compute(
        [1, 2, 3, 4], _parts({1: "- 217 -", 2: "218", 3: "—219—", 4: "학술지 220"})
    )
    assert got == {1: "217", 2: "218", 3: "219", 4: None} and conflict == 0


def test_too_few_or_conflict():
    assert labels.compute([1, 2], _parts({1: "5", 2: "6"}))[0] == {1: None, 2: None}
    got, conflict = labels.compute(
        [1, 2, 3, 4, 5], _parts({1: "10", 2: "11", 3: "12", 4: "99", 5: "2"})
    )
    assert got == {1: "10", 2: "11", 3: "12", 4: None, 5: None} and conflict == 2
    # 최빈 차이가 성립하지 않은 갈래의 후보는 conflict 로 세지 않음(D2-0183 ⑲)
    assert labels.compute([1, 2, 3], _parts({1: "5", 2: "9", 3: "40"})) == (
        {1: None, 2: None, 3: None},
        0,
    )


def test_roman_separately():
    got, _ = labels.compute([1, 2, 3, 4], _parts({1: "i", 2: "ii", 3: "iii", 4: "1"}))
    assert got == {1: "i", 2: "ii", 3: "iii", 4: None}
    assert labels.candidate("12345") is None and labels.candidate("abc") is None
