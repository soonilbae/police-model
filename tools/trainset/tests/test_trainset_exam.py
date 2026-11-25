# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812 — 한글 문장부호 · 모듈 한 글자 별칭
"""exam(계약 판 3 §22) 구현자 최소 자기 시험 — 규칙 함수 단위(참 문장·변형 여덟 꼴·문항 단서·응답·관문 식).
수용 시험(TS-EX1~EX11 — 음성 대조·종단 fixture)은 test-engineer 몫(EX2)."""

from __future__ import annotations

import pytest

from pmodel_trainset import exam as E
from pmodel_trainset import examgate as G
from pmodel_trainset import examrules as X


def _o(text: str, s: int = 0, e: int | None = None, unit: str | None = "제1조") -> X.Origin:
    return X.Origin("law:1", unit, s, len(text) if e is None else e)


def _ec(text: str, **k: object) -> X.EditCtx:
    base = dict(text=text, scope=text, pool_set=frozenset(), pool_blob="")
    base.update(k)
    return X.EditCtx(**base)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("st", "why"),
    [
        (
            "이 경우 경찰서장은 그 사실을 지체 없이 시·도경찰청장에게 보고하여야 한다.",
            "not_self_contained",
        ),
        (
            "원심이 피고인의 행위를 정당행위로 보아 무죄를 선고한 것은 법리를 오해한 잘못이 있다.",
            "case_ref",
        ),
        (
            "경찰서장은 다음 각 호의 어느 하나에 해당하는 경우에는 그 허가를 취소할 수 있다.",
            "list_header",
        ),
        ("경찰서장은 그 허가를 취소할 수 있다", "not_sentence"),
        ("짧다.", "length_out"),
        (
            "구 도로교통법에 따른 운전면허 취소처분은 그 처분사유가 있는 때에만 할 수 있는 것이다.",
            "old_law",
        ),
        ("경찰서장은 집회 신고서를 받은 때에는 신고자에게 접수증을 즉시 내주어야 한다.", None),
    ],
)
def test_true_reason(st: str, why: str | None) -> None:
    assert X.true_reason(st, "norm") == why


def test_modal_both_ways_and_proviso() -> None:
    t = "경찰서장은 위원회의 의결을 거쳐 그 허가를 취소할 수 있다."
    e = X.edit_modal(_o(t), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and e.apply(t, _o(t)).endswith("취소하여야 한다.")
    t2 = "신고를 받은 경찰서장은 그 사실을 즉시 통보하여야 한다."
    e2 = X.edit_modal(_o(t2), t2, _ec(t2), 0)
    assert isinstance(e2, X.Edit) and e2.to == "할 수 있다"
    t3 = "경찰서장은 허가를 취소할 수 있다, 다만 중대한 위반이면 취소할 수 있다."
    assert X.edit_modal(_o(t3), t3, _ec(t3), 0) == "modal_proviso"


def test_conj_single_in_condition_only() -> None:
    t = "신고서를 제출한 사람이 그 신고 및 납부를 마친 경우에는 경찰서장이 접수증을 내주어야 한다."
    e = X.edit_conj(_o(t), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and (e.frm, e.to) == ("및", "또는")
    t1 = "집회 또는 시위의 주최자가 신고를 하지 아니한 경우에는 경찰서장이 해산을 명할 수 있다."
    assert X.edit_conj(_o(t1), t1, _ec(t1), 0) == "no_conj_site"  # 또는→및 은 조건을 좁혀 참이 됨
    t2 = "경찰서장은 집회 및 시위의 일시 및 장소를 정한다."  # 조건 절 없음
    assert X.edit_conj(_o(t2), t2, _ec(t2), 0) == "no_conj_site"


def test_agent_joint_and_particle() -> None:
    t = "검사 또는 사법경찰관은 피의자를 체포한 때에는 즉시 그 사실을 알려야 한다."
    assert X.edit_agent(_o(t), t, _ec(t), 0) == "agent_joint"
    t2 = "사법경찰관은 피의자를 체포한 때에는 즉시 그 사실을 가족에게 알려야 한다."
    e = X.edit_agent(_o(t2), t2, _ec(t2), 0)
    assert isinstance(e, X.Edit) and e.frm == "사법경찰관은"
    assert e.to[-1] == ("은" if X.has_batchim(e.to[-2]) else "는")


def test_agent_court_side_not_swapped_among_itself() -> None:
    t = "법원은 피고인이 공판기일에 출석하지 아니한 때에는 공판을 연기하는 것이 원칙이다."
    e = X.edit_agent(_o(t, unit=None), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and e.to[:-1] not in X.COURT_SIDE


def test_neg_drop_and_ambiguous() -> None:
    t = "피고인이 범행을 자백하였다는 사정만으로는 그 증거능력을 인정할 수 없다."
    e = X.edit_neg_drop(_o(t), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and e.apply(t, _o(t)).endswith("인정할 수 있다.")
    t2 = "그 사실을 알지 못한 자의 행위는 처벌하지 아니한다."  # 마지막 절에 부정 둘
    assert X.edit_neg_drop(_o(t2), t2, _ec(t2), 0) == "polarity_ambiguous"


def test_antonym_boundaries() -> None:
    t = "행정청이 법령의 근거 없이 한 그 처분은 당연무효가 아니라 취소할 수 있는 위법한 처분이다."
    e = X.edit_antonym(_o(t), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and (e.frm, e.to) == ("위법", "적법")
    t2 = "그 처분의 위법성은 처분 당시를 기준으로 판단하는 것이 원칙이라는 것이 판례이다."
    assert X.edit_antonym(_o(t2), t2, _ec(t2), 0) == "no_polarity_site"


@pytest.mark.parametrize(
    ("st", "frm", "to"),
    [
        (
            "산림실화죄는 산림을 소훼케 한 것을 구성요건으로 하므로 그 과실과 산림소훼 사이에 인과관계가 있어야 한다.",
            "과실과",
            "고의와",
        ),
        (
            "그 행위는 법령에 의하여 사전에 신고된 것이 아니라면 금지를 받아야 하는 것으로 보아야 한다.",
            "금지를",
            "허용을",
        ),
        (
            "피고인의 행위는 처음부터 범행을 저지를 생각이 있었으므로 고의로 보아야 하는 것이 판례이다.",
            "고의로",
            "과실로",
        ),
    ],
)
def test_antonym_particle_follows_batchim(st: str, frm: str, to: str) -> None:
    e = X.edit_antonym(_o(st, unit=None), st, _ec(st), 0)
    assert isinstance(e, X.Edit) and (e.frm, e.to) == (frm, to)


def test_penalty_swap_from_other_article() -> None:
    t = "제5조를 위반하여 신고를 하지 아니한 자는 1년 이하의 징역 또는 1천만원 이하의 벌금에 처한다."
    ec = _ec(
        t,
        penalties=[
            ("제20조", "1년 이하의 징역 또는 1천만원 이하의 벌금"),
            ("제21조", "3년 이하의 징역"),
        ],
        art_key="제20조",
        other_arts_blob="",
    )
    e = X.edit_penalty(_o(t, unit="제20조"), t, ec, 0)
    assert isinstance(e, X.Edit) and e.to == "3년 이하의 징역"


def test_common_reason_negation_and_elsewhere() -> None:
    t = "경찰서장은 그 허가를 취소할 수 있다."
    o = _o(t)
    bad = X.Edit("modal", (t.index("할 수"), len(t) - 1), "할 수 있다", "할 수 없다")
    assert X.common_reason(bad, o, t, _ec(t)) == "neg_added"
    good = X.Edit("modal", (t.index("할 수"), len(t) - 1), "할 수 있다", "하여야 한다")
    pool = X.nz("경찰서장은 그 허가를 취소하여야 한다.")
    assert (
        X.common_reason(good, o, t, _ec(t, pool_set=frozenset({pool}), pool_blob=pool))
        == "edit_true_elsewhere"
    )
    assert X.common_reason(good, o, t, _ec(t)) is None


def test_item_cue_reason() -> None:
    a = "경찰서장은 그 허가를 취소할 수 있으며 그 사실을 알려야 한다."
    b = "시·도경찰청장은 집회의 금지를 통고할 수 있으며 이를 알려야 한다."
    c = "국가경찰위원회는 경찰 인사에 관한 사항을 심의하고 의결한다."
    d = "경찰청장은 국가경찰사무를 총괄하고 경찰청 업무를 관장한다."
    assert X.item_cue_reason([a, b, c, d], 0) is None
    longest = d + " 그리고 이 문장은 일부러 아주 길게 늘여서 길이 단서가 생기게 만든 것이다."
    assert X.item_cue_reason([a, b, c, longest], 3) == "length"


def test_wilson_upper_matches_d2_0694() -> None:
    assert round(X.wilson_upper(0, 80), 4) == 0.0458
    assert X.wilson_upper(1, 80) > 0.05 > X.wilson_upper(0, 80)


def test_surface_baseline_chance_on_symmetric() -> None:
    items = [(f"i{i}", [("len1", "neg0", "num0")] * 4, i % 4) for i in range(400)]
    assert X.surface_baseline(items) == pytest.approx(0.25)
    biased = [
        (f"i{i}", [("len1",) if j == 0 else ("len2",) for j in range(4)], 0) for i in range(400)
    ]
    assert X.surface_baseline(biased) == 1.0


def test_response_lines_match_truth() -> None:
    texts = [
        "경찰서장은 허가를 취소할 수 있다.",
        "경찰청장은 사무를 총괄한다.",
        "위원회는 사항을 심의한다.",
        "시·도경찰청장은 이를 관장한다.",
    ]
    sents = [
        X.Sent(
            X.Origin("law:1", f"제{i + 1}조", 0, len(t)),
            t,
            "norm",
            "001",
            "가상법",
            "가상법",
            f"제{i + 1}조",
        )
        for i, t in enumerate(texts)
    ]
    ed = X.Edit("modal", (texts[0].index("할 수"), len(texts[0]) - 1), "할 수 있다", "하여야 한다")
    opts = [E.Opt(sents[0], ed, ed.apply(texts[0], sents[0].origin))] + [
        E.Opt(s, None, s.text) for s in sents[1:]
    ]
    it = E.Item("exam:law:001:x", "law", "neg", "001", "가상법", "norm", opts, 0)
    resp = E.render_assistant(it).split("\n")
    assert resp[0].startswith("A. 틀린 설명이다. 원문은 「경찰서장은 허가를 취소할 수 있다.」이다.")
    assert all(resp[i].startswith(f"{X.LETTERS[i]}. 옳은 설명이다.") for i in (1, 2, 3))
    assert resp[-1] == "답: A"


def test_gate_template_roundtrip() -> None:
    ids = ["modal:exam:law:1:a", "agent:exam:law:1:b"]
    rows, probs = G.parse(G.agent_template(ids))
    assert probs  # 빈 양식은 판정 파일이 아님(solved·verdict 빈 글)
    assert len(rows) == 2
