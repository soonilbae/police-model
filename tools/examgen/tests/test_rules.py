# SPDX-License-Identifier: Apache-2.0
"""결정 검사 순수 함수(docs/tools/examgen.md §5) — 한 자리 차이·부정·조사·단정어·길이·수치·자족성·판정 point 겹침. 음성 대조는 계약 §12 TS-EG1·TS-EG2 꼴."""

from __future__ import annotations

import pytest
from pmodel_examgen import egrules as R

A = "사법경찰관은 피의자를 체포한 때에는 지체 없이 관할 지방검찰청 검사에게 그 사실을 보고하여야 한다."
N = "피고인은 3일 이내에 항소할 수 있다고 정한 규정은 당사자에게 적용되지 아니한다."


def test_one_site_passes_and_records_minimal_span():
    st = A.replace("지체 없이", "48시간 이내에")
    d = R.diff(A, st)
    assert d.ok and d.blocks == 1 and (d.from_eojeol, d.to_eojeol) == (2, 2)
    assert A[d.at[0] : d.at[1]] == d.frm and A[: d.at[0]] + d.to + A[d.at[1] :] == st


@pytest.mark.parametrize(
    ("st", "why"),
    [
        (A.replace("지체 없이", "7일 안에").replace("검사에게", "법원에"), "군데"),  # 두 곳
        (A.replace("검사에게 ", "검사에게  "), "띄어쓰기"),  # 공백만
        (
            "이 문장은 법률과 무관한 다른 내용으로 모두 바꾼 글입니다 그러니 보고하여야 한다.",
            "한도",
        ),  # 통째로(덩이 하나지만 어절 한도 밖)
        (A, "같은 글"),
    ],
)
def test_negative_not_one_site(st, why):
    d = R.diff(A, st)
    assert not d.ok and why in d.why


def test_negative_too_many_eojeol():
    st = A.replace(
        "지체 없이 관할 지방검찰청 검사에게", "어떠한 경우에도 즉시 상급 경찰관서의 장에게"
    )
    assert not R.diff(A, st).ok


def test_particle_only_is_trivial():
    st = A.replace("사법경찰관은", "사법경찰관이")
    d = R.diff(A, st)
    assert d.ok and R.trivial(A, st, d) == "조사만 바꿈"
    st2 = A.replace("검사에게", "법원에")
    assert R.trivial(A, st2, R.diff(A, st2)) is None


def test_negation_added_and_negation_only():
    st = A.replace("보고하여야 한다.", "보고하지 아니하여야 한다.")
    assert R.neg_added(A, st)
    st2 = N.replace("적용되지 아니한다", "적용된다")
    assert not R.neg_added(N, st2) and R.neg_only(N, st2)
    st3 = N.replace("당사자에게", "피해자에게")
    assert not R.neg_only(N, st3)
    assert R.neg_only(
        "그는 이를 거부할 수 없다고 정한 규정이 이 법의 다른 조항에도 함께 있다.",
        "그는 이를 거부할 수 있다고 정한 규정이 이 법의 다른 조항에도 함께 있다.",
    )


def test_absolutizer_counts_only_new_ones():
    assert R.absolutizer_added(A, A.replace("지체 없이", "반드시 지체 없이")) == ["반드시"]
    assert (
        R.absolutizer_added(
            "오직 법원만 할 수 있다고 정한 규정은 이 법의 다른 조항에도 있다.",
            "오직 검사만 할 수 있다고 정한 규정은 이 법의 다른 조항에도 있다.",
        )
        == []
    )
    # 「3천만 원」의 「만」은 단정어가 아님
    assert R.absolutizer_added(A, A.replace("지체 없이", "3천만 원 이상")) == []


def test_number_scale_and_unit():
    d = R.diff(N, N.replace("3일", "300년"))
    assert R.number_problem(d) is not None
    d2 = R.diff(N, N.replace("3일", "7일"))
    assert R.number_problem(d2) is None
    d3 = R.diff(N, N.replace("3일", "300일"))
    assert "10 배" in str(R.number_problem(d3))


def test_length_window_and_gap():
    assert R.length_problem(A, A.replace("검사에게", "법원에")) is None
    short = "피의자는 지체 없이 변호인을 선임할 수 있다."
    assert "창" in str(R.length_problem(A, short))


def test_self_contained_new_head_only():
    assert R.self_contained_problem(A, "그러나 " + A) is not None
    head = "이 법에 따른 허가를 받지 아니하고는 그 물건을 판매하거나 진열하지 못한다고 정한다."
    assert R.self_contained_problem(head, head.replace("허가", "신고")) is None


def test_declared_match_containment():
    st = A.replace("지체 없이", "48시간 이내에")
    d = R.diff(A, st)
    assert R.declared_match(d, "지체 없이", "48시간 이내에") is None
    assert R.declared_match(d, "검사에게", "법원에") is not None


def test_point_overlap():
    st = A.replace("검사에게", "법원에")
    d = R.diff(A, st)
    assert R.point_overlaps(st, "법원에", d.at_new)
    assert R.point_overlaps(st, "법원 에", d.at_new)  # 띄어쓰기만 다른 구절
    assert not R.point_overlaps(st, "사법경찰관은", d.at_new)
    assert not R.point_overlaps(st, "없는 구절", d.at_new)


def test_neg_regex_copy_matches_trainset_rule():
    """trainset examrules EX_NEG_RE_V1·EX_NEG_OK_V1 와 같은 셈(사본 — 「아니라」 대조·「면할 수 없」은 셈 밖)."""
    assert R.neg_count("A 뿐만 아니라 B 도 처벌하지 아니한다") == 1
    assert R.neg_count("책임을 면할 수 없다") == 0


def test_verb_ending_is_not_a_particle():
    """data-engineer EG2 독립 자 A — 「지급받은 → 지급받을」(과거·장래 수급자)은 조사 바꿈이 아님. 「크기는 → 크기가」는 조사 바꿈."""
    a = "이 법에 따라 급여를 지급받은 사람은 그 사실을 관할 기관의 장에게 신고하여야 한다."
    st = a.replace("지급받은", "지급받을")
    assert R.trivial(a, st, R.diff(a, st)) is None
    b = "그 물건의 크기는 대통령령으로 정하는 기준에 맞아야 하며 관할 기관이 확인한다."
    st2 = b.replace("크기는", "크기가")
    assert R.trivial(b, st2, R.diff(b, st2)) == "조사만 바꿈"


def test_number_units_adjacent_and_open_ended():
    """B — 닫힌 목록 밖 단위(mm → km)도 단위 바뀜 · B2 — 「10 초과」의 「초」는 단위가 아님."""
    a = "그 시설의 폭은 1,200mm 이상이어야 하며 관할 기관이 이를 매년 점검하여야 한다."
    d = R.diff(a, a.replace("1,200mm", "1,200km"))
    assert "단위" in str(R.number_problem(d))
    assert R._nums("10 초과") == [(10.0, "")]
