# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812 — 한글 문장부호 · 모듈 한 글자 별칭
"""exam(계약 판 3 §22) 구현자 최소 자기 시험 — 규칙 함수 단위(참 문장·변형 여덟 꼴·문항 단서·응답·관문 식).
수용 시험(TS-EX1~EX11 — 음성 대조·종단 fixture)은 test-engineer 몫(EX2)."""

from __future__ import annotations

import random
import re

import pytest
from pmodel_trainset import cptdocs as CD
from pmodel_trainset import exam as E
from pmodel_trainset import examcmd as XC
from pmodel_trainset import examgate as G
from pmodel_trainset import examrules as X


def _o(text: str, s: int = 0, e: int | None = None, unit: str | None = "제1조") -> X.Origin:
    return X.Origin("law:1", unit, s, len(text) if e is None else e)


#: EX1c — 주체 바꾸기는 참 문장 주어 빈도가 있는 이름만 고름(시험 재료는 모든 이름 1)
_ALL_AGENTS = {n: 1 for g in X.EX_AGENTS_V1.values() for n in g}


def _ec(text: str, **k: object) -> X.EditCtx:
    base = dict(text=text, scope=text, pool_set=frozenset(), pool_blob="", agent_freq=_ALL_AGENTS)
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


def test_same_article_ref_not_self_contained() -> None:
    """EX1b — 같은 조의 항·호를 가리키는 문장은 혼자 읽히지 않음(조에 묶인 참조·이어진 참조는 둠)."""
    assert (
        X.true_reason(
            "제1항에 따른 신고를 받은 경찰서장은 지체 없이 그 사실을 보고하여야 한다.", "norm"
        )
        == "not_self_contained"
    )
    assert (
        X.true_reason(
            "제3호에 해당하는 사람은 경찰서장에게 그 사실을 지체 없이 신고하여야 한다.", "norm"
        )
        == "not_self_contained"
    )
    assert (
        X.true_reason(
            "제5조제1항에 따른 신고를 받은 경찰서장은 지체 없이 그 사실을 보고하여야 한다.", "norm"
        )
        is None
    )
    assert not X.refers_same_article(
        "같은 법 제5조제1항제2호 및 제3호에 해당하는 자는 신고하여야 한다."
    )


def test_conj_off_and_fault_pair_off() -> None:
    """EX1b — conj 꼴 끔 · 고의↔과실 짝 뺌 · 이름씨 묶음의 금지는 바꾸지 않음."""
    assert "conj" not in X.EX_EDITS_V1 and "conj" not in X.EDITS_OF["norm"]
    t = "선원의 과실로 인하여 손해가 발생한 때에는 선박소유자가 배상할 책임이 있다."
    assert X.edit_antonym(_o(t), t, _ec(t), 0) == "no_polarity_site"
    t2 = "고의로 사람의 신체를 상해한 자는 그 손해를 배상할 책임이 있다."  # 고의→과실도 뺌(짝째)
    assert X.edit_antonym(_o(t2), t2, _ec(t2), 0) == "no_polarity_site"
    t3 = "누구든지 공직자등에게 수수 금지 금품등을 제공하여서는 아니 된다고 정한 규정은 유효하다."
    e3 = X.edit_antonym(
        _o(t3), t3, _ec(t3), 0
    )  # 이름씨 묶음 「수수 금지 금품」은 바꾸지 않고 「유효하다」만
    assert isinstance(e3, X.Edit) and (e3.frm, e3.to) == ("유효하다", "무효이다")


def _item(iid: str, topic: str) -> E.Item:
    return E.Item(iid, "law", "neg", topic, "가상법", "norm", [], 0)


def test_subject_select_civil_cap_and_priority() -> None:
    """EX1b — 민사·상사 몫 ≤ 상한 · 양 상한은 우선 → 그 밖 → 민사·상사 차례."""
    subj = E.Subjects(
        civil=frozenset({"001706"}), civil_share_max=0.10, priority=frozenset({"001692"})
    )
    items = [_item(f"a{i}", "001692") for i in range(10)] + [
        _item(f"b{i}", "001725") for i in range(8)
    ]
    items += [_item(f"c{i}", "001706") for i in range(10)]
    o = E.ExamBuilt()
    kept = E.subject_select(items, subj, None, o)
    civ = sum(1 for it in kept if it.topic_key == "001706")
    assert civ == 2 and civ / len(kept) <= 0.10 and o.item_dropped["subject_quota"] == 8
    o2 = E.ExamBuilt()
    top = E.subject_select(items, subj, 12, o2)
    assert sum(1 for it in top if it.topic_key == "001692") == 10 and len(top) == 12
    assert not any(it.topic_key == "001706" for it in top)


def test_agent_joint_and_particle() -> None:
    t = "검사 또는 사법경찰관은 피의자를 체포한 때에는 즉시 그 사실을 알려야 한다."
    assert X.edit_agent(_o(t), t, _ec(t), 0) == "agent_joint"
    t2 = "사법경찰관은 피의자를 체포한 때에는 즉시 그 사실을 가족에게 알려야 한다."
    e = X.edit_agent(_o(t2), t2, _ec(t2), 0)
    assert isinstance(e, X.Edit) and e.frm == "사법경찰관은"
    assert e.to[-1] == ("은" if X.has_batchim(e.to[-2]) else "는")


def test_agent_court_side_not_swapped_among_itself() -> None:
    t = "법원은 피고인이 공판기일에 정당한 사정을 밝힌 때에는 공판을 연기하는 것이 원칙이다."
    e = X.edit_agent(_o(t, unit=None), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and e.to[:-1] not in X.COURT_SIDE
    # EX1b — 부정 진술의 주체는 바꾸지 않음(다른 주체도 그렇지 않아 참이 남음)
    t2 = "법원은 피고인이 공판기일에 출석하지 아니한 때에는 판결을 선고할 수 없다."
    assert X.edit_agent(_o(t2, unit=None), t2, _ec(t2), 0) == "negated"


def test_neg_drop_and_ambiguous() -> None:
    t = "피고인이 범행을 자백하였다는 사정만으로는 그 증거능력을 인정할 수 없다."
    e = X.edit_neg_drop(_o(t), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and e.apply(t, _o(t)).endswith("인정할 수 있다.")
    t2 = "그 사실을 알지 못한 자의 행위는 처벌하지 아니한다."  # 마지막 절에 부정 둘
    assert X.edit_neg_drop(_o(t2), t2, _ec(t2), 0) == "polarity_ambiguous"


def test_antonym_boundaries() -> None:
    t = "행정청이 법령의 근거 없이 한 그 처분은 당연무효는 아니지만 취소사유가 있어 위법하다."
    # EX1b — 꾸밈 꼴(「위법한 처분」)은 바꾸지 않음
    t0 = "행정청이 법령의 근거 없이 한 그 처분은 당연무효가 아니라 취소할 수 있는 위법한 처분이다."
    assert X.edit_antonym(_o(t0), t0, _ec(t0), 0) == "no_polarity_site"
    e = X.edit_antonym(_o(t), t, _ec(t), 0)
    assert isinstance(e, X.Edit) and (e.frm, e.to) == ("위법", "적법")
    t2 = "그 처분의 위법성은 처분 당시를 기준으로 판단하는 것이 원칙이라는 것이 판례이다."
    assert X.edit_antonym(_o(t2), t2, _ec(t2), 0) == "no_polarity_site"


@pytest.mark.parametrize(
    ("st", "frm", "to"),
    [
        (
            "그 행위는 법령에 의하여 사전에 신고된 것이 아니라면 금지를 받아야 하는 것으로 보아야 한다.",
            "금지를",
            "허용을",
        ),
        (  # EX1b — 판례에서는 고의·과실을 바꾸지 않으므로 받침이 다른 다른 짝(제외↔포함)으로
            "그 물건은 압수의 대상에서 제외를 하여야 하는 것으로 보는 것이 판례의 태도이다.",
            "제외를",
            "포함을",
        ),
    ],
)
def test_antonym_particle_follows_batchim(
    st: str, frm: str, to: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX2: 둘째 문장(「…대상에서 포함을」)은 한 문장 안 모순 T1 에 걸림 — 조사 맞추기만 보려고 규칙 표를 비움
    want = "edit_incoherent" if "에서 제외" in st else None
    if want:
        assert X.edit_antonym(_o(st), st, _ec(st), 0) == want
    monkeypatch.setattr(X, "EX_COHERE_V1", {})
    e = X.edit_antonym(
        _o(st), st, _ec(st), 0
    )  # 조사 맞추기는 원천과 무관 — 법령 단위로(판례는 끝 술어 조건이 따로 있음)
    assert isinstance(e, X.Edit) and (e.frm, e.to) == (frm, to)
    # EX1b — 판례는 바꾼 낱말이 문장 끝 술어 안에 있을 때만
    assert X.edit_antonym(_o(st, unit=None), st, _ec(st), 0) == "no_polarity_site"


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


def test_near_question_strips_stem_template() -> None:
    """EX1b(막힘 선택 (a)) — 근접 대조 글은 발문 틀 글을 뺀 주제(법령 문항은 빈 글) + 보기 넷."""
    stem = "사기와 공갈의 죄에 관한 설명으로 옳지 않은 것은? (다툼이 있는 경우 판례에 의함)"
    assert E.near_question("case", stem) == "사기와 공갈의 죄"
    assert E.near_question("norm", "경찰관 직무집행법에 관한 설명으로 옳은 것은?") == ""


# ───────────────────────────── EX1c ─────────────────────────────


def test_this_law_head_kept_but_this_case_not() -> None:
    """계약 §22.4 ③ — 「이 법」·「이 영」 머리는 둠, 「이 경우」·「이」 지시는 뺌."""
    assert (
        X.true_reason(
            "이 법은 국민의 자유와 권리를 보호하고 경찰관의 직무 수행에 필요한 사항을 규정함을 목적으로 한다.",
            "norm",
        )
        is None
    )
    assert (
        X.true_reason(
            "이 영은 경찰관 직무집행법에서 위임된 사항과 그 시행에 필요한 사항을 규정함을 목적으로 한다.",
            "norm",
        )
        is None
    )
    assert (
        X.true_reason(
            "이 경우 경찰서장은 그 사실을 지체 없이 시·도경찰청장에게 보고하여야 한다.", "norm"
        )
        == "not_self_contained"
    )
    assert (
        X.true_reason(
            "이 영업은 경찰서장이 지체 없이 그 사실을 시·도경찰청장에게 보고하여야 하는 것이다.",
            "norm",
        )
        == "not_self_contained"
    )


def test_agent_target_weighted_by_true_subjects() -> None:
    """참 문장에 주어로 안 나오는 이름으로는 바꾸지 않음(rare_target) · 나오면 그 이름만."""
    t = "사법경찰관은 피의자를 체포한 때에는 즉시 그 사실을 가족에게 알려야 한다."
    assert X.edit_agent(_o(t), t, _ec(t, agent_freq={}), 0) == "rare_target"
    e = X.edit_agent(_o(t), t, _ec(t, agent_freq={"검사": 5}), 0)
    assert isinstance(e, X.Edit) and e.to == "검사는"


def _lex_items(n: int, cue: bool, seed: int = 0) -> list[tuple[list[str], int, str, str, str]]:
    rnd = random.Random(seed)
    words = ["경찰서장", "허가", "신고", "취소", "통보", "보고", "위원회", "의결", "처분", "기간"]
    out = []
    for i in range(n):
        texts = [" ".join(rnd.choice(words) for _ in range(8)) + "다." for _ in range(4)]
        key = rnd.randrange(4)
        if cue:  # 거짓 보기(neg 정답)에만 나오는 낱말
            texts[key] = texts[key][:-2] + " 사법경찰리다."
        out.append((texts, key, "neg", f"t{i % 40}", "agent"))
    return out


def test_lexical_ruler_negative_and_positive_controls() -> None:
    """음성 대조: 낱말이 정답과 무관하면 우연(0.25) 근처 · 양성 대조: 거짓 보기에만 나오는 낱말이 있으면 높음 · 결정적."""
    neg = X.lexical_ruler(_lex_items(600, cue=False))
    assert neg["neg"]["n"] == 600 and abs(neg["neg"]["accuracy"] - 0.25) < 0.06
    pos = X.lexical_ruler(_lex_items(600, cue=True))
    assert pos["neg"]["accuracy"] > 0.9
    assert X.lexical_ruler(_lex_items(600, cue=True)) == pos
    assert pos["by_kind"]["neg:agent"]["n"] == 600


def test_cue_problems_lexical_threshold() -> None:
    """어휘 학습 자 정확도가 문턱(0.35)을 넘으면 사후 검사 문제 — 그 꼴 문항이 판정 하한(200) 아래면 보고만."""
    st = {
        "n": 0,
        "lexical": {"neg": {"n": 300, "accuracy": 0.40}, "pos": {"n": 100, "accuracy": 0.9}},
    }
    st["n"] = 500
    st.update(key_positions={k: 125 for k in "ABCD"}, neg_parity=0.0, num_parity=0.0, key_longest=0.25,
              key_shortest=0.25, tokens={}, surface_baseline=0.25, by_stem={})  # fmt: skip
    msgs = E.cue_problems(st)
    assert len(msgs) == 1 and "neg" in msgs[0] and "어휘" in msgs[0]
    # 기록 400 아래(법령 run 이 판례 × 1.5 로 잘림)여도 발문 꼴 문항 200 이상이면 어휘 자는 판정
    st["n"] = 357
    assert E.cue_problems(st) == msgs
    st["lexical"]["neg"]["accuracy"] = 0.30
    assert E.cue_problems(st) == []


def test_charge_isolated() -> None:
    texts = [
        "사기죄는 기망이 있어야 한다.",
        "사기죄의 기수 시기는 처분 때이다.",
        "살인죄는 고의가 있어야 한다.",
        "다른 문장이다.",
    ]
    assert X.charge_isolated(texts) == [False, False, True, False]
    assert X.charge_isolated(["사기죄다.", "a", "b", "c"]) == [False] * 4


@pytest.mark.parametrize(
    "st",
    [
        "여기서의 ‘소비자’에 동물판매업자 등 반려동물을 구매하여 다른 사람에게 판매하는 영업을 하는 자도 포함된다고 본다.",
        "만약 그러한 조치를 취하지 않았다면 압수·수색을 위법하다고 평가하여야 한다고 보는 것이 옳다.",
        "(나) 동산매매의 경우에도 당사자 사이에 중도금이 수수되는 등으로 계약의 이행이 일정한 단계를 넘어선 때에는 배임죄로 처벌한다.",
        "이와 달리 처분상대방의 명시적인 동의가 없다면 법원은 처분사유 추가·변경을 허용해서는 안 된다.",
    ],
)
def test_case_anaphora_ex1c(st: str) -> None:
    """EX1c 판례 눈 확인 — 앞 논증을 가리키는 머리(여기서·만약 그러한·「(나)」 표지·이와 달리)는 혼자 읽히지 않음."""
    assert X.true_reason(st, "case") == "not_self_contained"
    ok = "만약의 경우에 대비하여 경찰서장은 필요한 조치를 하여야 하는 것으로 정하고 있다고 본다."
    assert X.true_reason(ok, "case") is None


@pytest.mark.parametrize(
    "st",
    [
        "군사상의 기밀이라 함은 협의의 군사상의 기밀뿐만 아니라 국가기밀도 이를 포함한다고 할 것이다.",
        "그 소재를 확인할 수 없는 경우도 포함한다.",
        "단편적인 블랙아웃과 전면적인 블랙아웃이 모두 포함한다.",
    ],
)
def test_antonym_inclusive_frame_not_flipped(st: str) -> None:
    """EX1c 판례 눈 확인 — 「…도 포함」·「모두 포함」·「뿐만 아니라」를 「제외」로 바꾸면 말이 꼬여 문장 모양으로 거짓이 드러남."""
    o = X.Origin("d", None, 0, len(st))
    assert X.edit_antonym(o, st, _ec(st), 0) == "polarity_ambiguous"


def test_exam_case_only_for_law_run() -> None:
    """EX1c 법령 문항 상한의 기준(판례 run 산출)은 법령 run 만 받음."""

    class _Inp:
        ref = "art://x"

    assert XC.case_problems(_Inp(), "precedent")  # type: ignore[arg-type]


def _pool(names: list[str]) -> object:
    alt = "|".join(re.escape(n) for n in sorted(names, key=lambda n: (-len(n), n)))
    pat = re.compile(r"(?<![가-힣])(?P<name>" + alt + r")죄")
    return CD.ChargePool(
        tuple(sorted(names)), {n: frozenset() for n in names}, pat, {n: 10 for n in names}
    )


def _charge_to(st: str, names: list[str]) -> set[str] | str:
    ec = _ec(st, charges=_pool(names), topic_charges=frozenset(names))
    got = X.edit_charge(X.Origin("d", None, 0, len(st)), st, ec, 0)
    return got if isinstance(got, str) else {e.to for e in got}


def test_charge_same_doctrine_table_ex1d(monkeypatch: pytest.MonkeyPatch) -> None:
    """EX1d(D2-0700 ③) 법리가 같은 죄 짝 막는 표 — EX1c 눈 확인 결함 두 문장 + 음성 대조(표를 비우면 그 짝이 다시 나옴)."""
    names = ["주거침입", "건조물침입", "퇴거불응", "절도", "동행사", "사문서위조등"]
    st = "절취할 목적으로 회사 사무실에 들어간 것은 주거침입죄에 해당한다."
    # 같은 조(제319조) 객체 갈래·같은 장 퇴거불응 뺌 · 사건명 조각 「동행사」「…등」 뺌
    assert _charge_to(st, names) == {"절도"}
    st2 = "사기죄의 이득액은 단일한 범의로 취득한 재산상 이익을 합한 금액으로 정한다."
    assert _charge_to(st2, ["사기", "업무상횡령", "살인"]) == {"살인"}  # 특경법 이득액 문장
    st3 = "타인을 기망하여 재물을 교부받으면 사기죄가 성립한다."
    assert _charge_to(st3, ["사기", "업무상횡령"]) == {
        "업무상횡령"
    }  # 이득액 문장 밖에서는 막지 않음
    st4 = "절도죄는 재물의 소유권 등 본권을 보호법익으로 하는 범죄이다."
    assert _charge_to(st4, ["절도", "횡령", "살인"]) == "same_doctrine"  # 보호법익 문장은 모든 짝
    st5 = "부진정 부작위범의 고의는 법익침해의 결과발생을 방지할 의무를 인식하면 족하고 사기죄도 같다."
    # 총론 법리 문장(data-engineer 전수 검증)
    assert _charge_to(st5, ["사기", "살인"]) == "same_doctrine"
    assert X.charge_same_doctrine("강도살인미수", "강도", "")  # 미수 꼬리 뗌 · 결합범
    assert X.charge_same_doctrine("공무상표시무효", "공무집행방해", "공무집행이 적법하여야 한다.")
    assert not X.charge_same_doctrine("공무상표시무효", "공무집행방해", "봉인을 손상한 경우이다.")
    assert not X.charge_same_doctrine("횡령", "배임", "")  # 시험이 묻는 구별은 막지 않음
    assert not X.charge_same_doctrine("공문서위조", "허위공문서작성", "")
    assert X.charge_same_doctrine(
        "공문서위조", "허위공문서작성", "행사의 목적은 위조할 때 있으면 족하다."
    )
    # 음성 대조: 표를 비우면 같은 짝이 다시 나옴(막는 것이 표임을 보임)
    monkeypatch.setattr(X, "_CHARGE_FAM", {})
    monkeypatch.setattr(X, "EX_CHARGE_CONTEXT_V1", ())
    assert _charge_to(st, names) == {"절도", "건조물침입", "퇴거불응"}
    assert _charge_to(st2, ["사기", "업무상횡령", "살인"]) == {"살인", "업무상횡령"}


def test_charge_family_table_well_formed() -> None:
    """표 모양 — 무리마다 근거(법 이름) · 죄명은 한글 2~12자 · 꼬리(미수·교사 …) 없는 기본 이름 · 무리 안 겹침 없음."""
    for fam, (why, ns) in X.EX_CHARGE_FAMILY_V1.items():
        assert "법" in why and len(ns) == len(set(ns)) >= 2, fam
        for n in ns:
            assert re.fullmatch(r"[가-힣0-9]{2,12}", n) and X.charge_core(n) == n, (fam, n)
    for why, rx, ns in X.EX_CHARGE_CONTEXT_V1:
        assert why and rx.pattern and (ns is None or len(ns) >= 2)


# ───────────────────────── EX1e(첫 실검수 보정 — ex-true-5 · ex-edit-5 · ex-item-4) ─────────────────────────

_LAW_TEXT = (
    "# 형법\n\n제27장 낙태의 죄\n\n## 제269조(낙태)\n\n"
    "- ①부녀가 약물 기타 방법으로 낙태한 때에는 1년 이하의 징역 또는 200만원 이하의 벌금에 처한다.\n"
    "- ②부녀의 촉탁 또는 승낙을 받어 낙태하게 한 자도 제1항의 형과 같다.\n\n"
    "제37장 권리행사를 방해하는 죄\n\n## 제324조(강요)\n\n"
    "- ① 폭행 또는 협박으로 사람의 권리행사를 방해하거나 의무 없는 일을 하게 한 자는 5년 이하의 징역에 처한다.\n"
    "- ② 삭제\n\n"
    "## 제329조(절도)\n\n타인의 재물을 절취한 자는 6년 이하의 징역 또는 1천만원 이하의 벌금에 처한다.\n\n"
    "## 제331조의2(자동차등 불법사용)\n\n"
    "다음 각 호의 어느 하나에 해당하는 자는 3년 이하의 징역에 처한다.\n\n"
    "  - 1. 권리자의 동의없이 타인의 자동차를 일시 사용한 자는 3년 이하의 징역에 처한다.\n"
    '  - 2. "자동차등"이란 자동차, 선박, 항공기 또는 원동기장치자전거를 말한다.\n'
)


def _law_doc() -> X.LawDoc:
    d = {"id": "law:형법", "text": _LAW_TEXT,
         "metadata": {"doc_kind": "law_main", "src": {"법령ID": "001692", "법령명_한글": "형법"}}}  # fmt: skip
    ld = X.LawDoc.of(d)
    assert ld is not None
    return ld


@pytest.mark.parametrize(
    ("st", "why"),
    [
        (
            "즉, 신고대상 악취배출시설로 지정·고시되었다는 것은 이미 생활환경에 피해가 발생하였다는 것을 의미한다.",
            "not_self_contained",
        ),
        (
            "항소심에서의 심리에 있어서 본조의 규정은 피고인이 항소한 경우 뿐 아니라 검사가 항소한 경우에도 적용된다.",
            "not_self_contained",
        ),
        (
            "그때부터 매도인은 배임죄에서 말하는 ‘타인의 사무를 처리하는 자’에 해당한다고 보아야 한다.",
            "not_self_contained",
        ),
        (
            "이는 설령 인정된 징계사유를 기준으로 볼 때 당초의 징계양정이 과중한 것이라 하더라도 마찬가지이다.",
            "not_self_contained",
        ),
        (
            "형벌법규의 해석은 엄격하여야 하고 유추해석은 죄형법정주의의 원칙에 어긋나는 것이기 때문이다.",
            "not_self_contained",
        ),
        (
            "'가'항의 범의로써 문의 시정장치를 부수는 등 침입을 위한 구체적 행위를 시작하였다면 실행의 착수가 있다.",
            "not_self_contained",
        ),
        (
            "이상에서 살펴본 위 각 법 규정의 내용을 고려할 때 부당이득징수는 기속행위라고 보는 것이 옳다.",
            "not_self_contained",
        ),
        (
            '선거인이 투표용지에 기표를 하는 때에는 "null"표가 각인된 기표용구를 사용하여야 한다.',
            "broken_text",
        ),
        (
            "사립학교법 제33조의 위임으로 제정된 규칙 제43조는 ‘법인의 모든 재산의 관리책임자는 이사장이 된다.",
            "broken_text",
        ),
        (
            "구민법 아래에서 매도인이 목적물을 이중으로 매도한 경우에는 횡령죄가 성립한다고 보았던 것이다.",
            "old_law",
        ),
        (
            "종전 판례는 채권양도인이 추심한 금전을 임의로 소비한 경우 횡령죄가 성립한다고 보았던 것이다.",
            "old_law",
        ),
        (
            "범행일시가 1991.5.14.이라는 공소사실에 대하여 1991.6.14.로 인정한 조치를 적법하다고 본 사례. 다.",
            "case_ref",
        ),
        # 음성 대조 — 지시어 아닌 머리·「이 법」 머리·「이의신청」은 그대로
        (
            "이의신청은 처분이 있음을 안 날부터 90일 이내에 하여야 한다는 것이 판례의 확립된 태도이다.",
            None,
        ),
        (
            "이 법은 경찰관의 직무수행에 필요한 사항을 규정함을 목적으로 한다는 점에서 일반법이라 할 수 있다.",
            None,
        ),
    ],
)
def test_true_reason_ex1e(st: str, why: str | None) -> None:
    assert X.true_reason(st, "case") == why


def test_true_reason_case_only_refs_ex1e() -> None:
    st = "동법 제3조의 규정에 의하여 허가를 받지 아니한 자는 처벌을 받는다고 보아야 한다는 것이 판례이다."
    assert X.true_reason(st, "case") == "not_self_contained"
    st2 = "본법은 경찰관의 직무수행에 필요한 사항을 규정함을 목적으로 하는 법률이라고 할 수 있다."
    assert X.true_reason(st2, "norm") is None  # 법령 문항의 「본법」은 「이 법」과 같음
    assert X.true_reason(st2, "case") == "not_self_contained"
    st3 = "甲이 운영하는 어린이집이 공공형 어린이집으로 선정되었는데 그 선정이 취소된 사안이다."
    assert X.true_reason(st3, "case") == "case_ref"


def test_minority_spans_ex1e() -> None:
    nested = "## 판결요지\n\n[1] [다수의견] 갑은 을이다. [반대의견] 갑은 병이다. 정이다. [2] 무는 기이다.\n\n## 참조조문\n\n형법 제1조\n"
    s = nested.index("[반대의견]")
    assert X.minority_spans(nested) == [
        (s, nested.index("[2]"))
    ]  # 의견이 항목 안 — 다음 항목에서 끊김
    outer = (
        "## 판결요지\n\n[다수의견] [1] 갑은 을이다. [2] 병이다. [대법관 김갑동의 반대의견] [1] 갑은 정이다. [2] 무이다.\n\n"
        "## 참조조문\n\n형법 제1조\n"
    )
    sp2 = X.minority_spans(outer)
    assert (
        len(sp2) == 1
        and outer[sp2[0][0] :].startswith("[대법관")
        and sp2[0][1] > outer.index("무이다")
    )
    paren = "## 판결요지\n\n(다수의견) 갑이다. (반대보충의견) 을이다. (다수의견에 대한 보충의견) 병이다.\n\n## 참조조문\n\n형법 제1조\n"
    sp3 = X.minority_spans(paren)
    assert len(sp3) == 1 and paren[sp3[0][0] :].startswith("(반대보충의견)")
    assert X.minority_spans("## 판결요지\n\n갑은 을이다.\n\n## 참조조문\n\n형법 제1조\n") == []


def test_case_year_ex1e() -> None:
    assert X.case_year({"선고일자": 19840612, "사건번호": "82도2112"}) == 1984
    assert X.case_year({"선고일자": "42891015", "사건번호": "4289형상1"}) == 1956  # 단기
    assert X.case_year({"선고일자": "", "사건번호": "82도2112"}) == 1982  # 두 자리 = 19xx
    assert X.case_year({"사건번호": "2019도9756"}) == 2019
    assert X.case_year({}) is None


def test_void_and_item_fragment_ex1e() -> None:
    ld = _law_doc()
    a269 = ld.art("제269조")
    assert a269 is not None
    body = ld.text[a269.body[0] : a269.body[1]]
    assert X.void_law_sentence("001692", "제269조", 1, body)  # 자기낙태 — 헌법불합치 시한 지남
    assert not X.void_law_sentence("001692", "제269조", 2, body)  # 결정 밖 항
    assert not X.void_law_sentence("001692", "제329조", None, "")
    assert X.void_case_sentence(
        "형법 제269조 제1항의 낙태죄는 태아의 생명을 보호법익으로 한다.", None
    )
    assert not X.void_case_sentence("군형법 제269조는 다른 조문이다.", None)
    a = ld.art("제331조의2")
    assert a is not None
    ss = X.law_sentences(ld.text, a)
    frag = [s for s in ss if "일시 사용" in ld.text[s.start : s.end]]
    defn = [s for s in ss if "이란" in ld.text[s.start : s.end]]
    head = [s for s in ss if "다음 각 호" in ld.text[s.start : s.end]]
    assert frag and X.item_fragment(
        ld.text, frag[0]
    )  # 호 조각 — 본문(항 머리) 없이 혼자 읽히지 않음
    assert defn and not X.item_fragment(ld.text, defn[0])  # 호여도 정의 문장은 둠
    assert head and not X.item_fragment(ld.text, head[0])  # 머리 문장은 list_header 가 맡음


def test_stale_citation_and_current_charge_ex1e() -> None:
    ld = _law_doc()
    laws = {"형법": ld}
    assert X.stale_citation("형법 제324조 제2항의 죄는 친고죄이다.", laws)  # 삭제된 항
    assert X.stale_citation("형법 제324조 제3항의 죄는 친고죄이다.", laws)  # 없는 항
    assert X.stale_citation("형법 제482조 제1항 제1호에 의하여 산입된다.", laws)  # 없는 조
    assert X.stale_citation("형법 제331조의2 제5호의 행위이다.", laws)  # 없는 호
    assert X.stale_citation("형법 제324조 제1항의 강요죄는 위험범이다.", laws) is None
    assert X.stale_citation("민법 제750조의 불법행위이다.", laws) is None  # 모르는 법령은 판정 밖
    ec = _ec("x", art_titles={"형법": ld.title_of}, default_law="형법")
    assert X.cited_titles("형법 제324조의 폭력에 의한 권리행사방해죄를 구성한다.", ec) == ["강요"]
    assert X.charge_is_current("강요", ["강요"]) and X.charge_is_current("특수강요", ["강요"])
    assert not X.charge_is_current("공갈", ["강요"])
    assert X.cited_titles("제329조의 절도죄가 성립한다.", ec) == [
        "절도"
    ]  # 법령 이름 없으면 문서 주제 법령


def test_sentence_topics_item_scoped_ex1e() -> None:
    ld = _law_doc()
    laws = {"형법": ld}
    text = (
        "# 사건\n\n## 판결요지\n\n[1] 타인의 재물을 절취한 자는 절도죄로 처벌된다. [2] 폭행으로 의무 없는 일을 하게 하면 강요죄가 성립한다. "
        "[3] 민사상 손해배상 책임은 별개로 본다.\n\n## 참조조문\n\n[1] 형법 제329조 / [2] 형법 제324조 / [3] 민법 제750조\n"
    )
    tops = X.sentence_topics({"id": "prec:1", "text": text}, laws, frozenset({"001692"}))
    got = {text[s:e][:6]: ((t[0], t[1], t[4]) if t else None) for (s, e), t in tops.items()}
    assert got["타인의 재물"] == (
        "001692:제329조",
        "절도",
        1,
    )  # 항목 [1] 의 조 · 제목 낱말이 문장에 있음
    assert got["폭행으로 의"] == ("001692:제324조", "강요", 1)
    assert got["민사상 손해"] is None  # 항목 [3] 은 목록 밖 법령만 — 주제 없음(no_topic)
    flat = text.replace(
        "[1] 형법 제329조 / [2] 형법 제324조 / [3] 민법 제750조", "형법 제324조, 제329조"
    )
    t2 = X.sentence_topics({"id": "prec:2", "text": flat}, laws, frozenset({"001692"}))
    g2 = {flat[s:e][:6]: (t[0] if t else None) for (s, e), t in t2.items()}
    assert g2["타인의 재물"] == "001692:제329조"  # 항목 표지 없는 참조조문 — 맞음 점수 큰 조
    assert g2["폭행으로 의"] == "001692:제324조"


def test_ex1e_second_round() -> None:
    """EX1e 둘째(data-engineer 검증) — 고쳐진 조의 옛 판시 · 주제 점수 모든 낱말 · 머리 「그뿐」."""
    st = "판결선고전 구금일수의 일부만 본형에 산입할 것인가의 여부는 법원의 재량에 속한다(형법 제57조)."
    assert X.void_case_sentence(st, None, 20010101)  # 2007헌바25 이전 선고
    assert not X.void_case_sentence(st, None, 20150101)  # 개정 뒤 판시는 둠
    assert X.void_case_sentence("구금일수 산입 판시이다.", ("001692", "제57조"), 19950101)
    assert X.case_date({"선고일자": "42891015"}) == 19561015
    ld = _law_doc()
    ld.title_of["제999조"] = "해고사유 등의 서면통지"
    assert (
        X.topic_score("해고사유를 서면으로 통지하여야 한다.", ld, "제999조") == 0
    )  # 「서면통지」 없음
    assert X.topic_score("해고사유와 시기를 서면통지하지 않으면 효력이 없다.", ld, "제999조") == 1
    ld.title_of["제998조"] = "횡령, 배임"
    assert X.topic_score("배임죄가 성립한다.", ld, "제998조") == 1  # 나열 제목은 하나로 충분
    st2 = "그뿐 아니라 재정신청인이 신청을 취소한 경우에도 같은 법리가 적용된다고 보아야 한다."
    assert X.true_reason(st2, "case") == "not_self_contained"
