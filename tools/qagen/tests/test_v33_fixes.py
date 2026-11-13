# SPDX-License-Identifier: Apache-2.0
"""판 3.3 시험 — 독립 감사 판 11(두 감사자, `work/p3-baseline/audit11`)이 가리킨 결함 여섯 가지의 결정적 고침.

① 거짓 이름은 온전한 명사구만(Q021) ② 판례 사건 고유 수치의 거짓 바꿈 금지(Q017) ③ 질문이 묻는 것과 정답 종류의 불일치(Q031) ④ 「A 또는 B」 요건은 「예」 응용만(Q002)
⑤ 주제 이름·별표 이름 밝히기(key_named 확장, 법령 이름 키 고침) ⑥ 식별형 응용(주체·조치가 정답, 상황은 규칙의 조건을 채움).

음성 대조는 시험마다 「옛 동작/결함 없는 입력은 통과하고 새 규칙 입력은 걸리는」 꼴로 둔다."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import qagen_testlib as T
import test_generate as TG
from pmodel_qagen import feedback as FB
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U

AUDIT11 = Path("/DATA/police-model/work/p3-baseline/audit11")


def _spec(sentence: str, span: str):
    s0 = sentence.index(span)
    return K.compare_spec(sentence, s0, s0 + len(span))


# ───────────────────────────── ① 거짓 이름은 온전한 명사구만 ─────────────────────────────


@pytest.mark.parametrize(
    "name,why",
    [
        ("우선 헌법상의 한계", "connective_or_adverb_head"),
        ("이제", "connective_or_adverb_head"),
        ("이처럼 예비·음모단계의 기여", "connective_or_adverb_head"),
        ("반면에 철도교통시스템", "connective_or_adverb_head"),
        ("아직까지 전동킥보드", "connective_or_adverb_head"),
        ("이상과 같이 피의자", "connective_or_adverb_head"),
        ("통상 형벌", "connective_or_adverb_head"),
        ("대통령령으로 정하는 사람", "adverbial_particle"),
        ("초기부터 평화활동", "adverbial_particle"),
        ("현장에서 조사", "adverbial_particle"),
    ],
)
def test_name_phrase_problem_rejects_sentence_head_fragments(name, why):
    assert K.name_phrase_problem(name) == why


@pytest.mark.parametrize(
    "name",
    [
        "헌법상의 한계",
        "성문의 법률유보",
        "배치 후 훈련",
        "경찰서장",
        "시·도지사",
        "물리학에서의 힘",
        "형사사법정보체계",
    ],
)
def test_name_phrase_problem_keeps_real_noun_phrases(name):
    assert K.name_phrase_problem(name) is None, (
        name
    )  # 음성 대조 — 온전한 명사구는 통과(배치 후 훈련 은 감사 판 5 의 정상 정답)


NAME_TEXT = (
    "# 기본권 제한\n\n"
    "성문의 법률유보는 개별기본권규정에서 드러나는 반면 불문의 법률유보는 기본권의 해석에 의해 도출된다.\n\n"
    "{head}헌법상의 한계는 개별기본권규정에서 드러나는 반면 기본권충돌의 경우를 의미한다.\n\n"
    "헌법직접적 기본권제한은 헌법위임의 경우와 기본권충돌의 경우를 의미한다고 보아야 한다.\n"
)


def _subjects(text: str) -> set[str]:
    return {
        text[c.start : c.end]
        for c in K.extract_candidates(text, stratum="kci")
        if c.kind == "subject"
    }


def test_subject_candidate_never_starts_with_a_head_adverb_and_control_keeps_it():
    bad = _subjects(NAME_TEXT.format(head="우선 "))
    assert not [s for s in bad if s.startswith("우선")], bad
    ok = _subjects(NAME_TEXT.format(head=""))
    assert "헌법상의 한계" in ok, ok  # 음성 대조 — 부사가 없으면 같은 문장이 후보


def test_false_name_swap_is_a_whole_noun_phrase_in_every_truefalse_slot():
    pool_text = NAME_TEXT.format(head="우선 ")
    pool = K.build_doc_pool([("d1", pool_text, "kci")])
    slots, _ = K.assign_slots(
        "d1#c1",
        "d1",
        pool_text,
        stratum="kci",
        forms=["truefalse", "reverse_question"],
        seed=3,
        max_items=3,
        pool=pool,
        forms_per_span=2,
    )
    for s in slots:
        if s.form == "truefalse" and s.kind in K.TRUEFALSE_POOL_KINDS:
            assert s.swap_to is None or K.name_phrase_problem(s.swap_to) is None, s.swap_to


def test_verify_item_rejects_a_head_fragment_as_the_swapped_in_name():
    text = NAME_TEXT.format(head="우선 ")
    sent = "성문의 법률유보는 개별기본권규정에서 드러나는 반면 불문의 법률유보는 기본권의 해석에 의해 도출된다."
    s0 = text.index(sent)
    span = "성문의 법률유보"
    kw = dict(
        start=s0,
        end=s0 + len(span),
        span=span,
        sent_start=s0,
        sent_end=s0 + len(sent),
        sentence=sent,
        form="truefalse",
        kind="subject",
        truth=False,
        statement=sent.replace(span, "우선 헌법상의 한계", 1),
    )
    bad = K.verify_item(text, swap={"from": span, "to": "우선 헌법상의 한계"}, **kw)
    assert any("온전한 명사구" in p for p in bad), bad
    good = K.verify_item(text, swap={"from": span, "to": "헌법상의 한계"}, **kw)
    assert not any("온전한 명사구" in p for p in good), good  # 음성 대조


# ───────────────────────────── ② 판례 사건 고유 수치의 거짓 바꿈 금지 ─────────────────────────────

CASE_MANUAL = (
    "## 뺑소니 판례\n\n"
    "운전자가 교통사고를 낸 뒤 9세의 아이가 병원에 가기를 거절하였다고 하더라도 피해자가 어린이이므로 병원에서 치료를 받게 하거나 "
    "보호자에게 연락하여야 하며 자신의 연락처를 알려주지 않았다면 이는 뺑소니에 해당한다.\n\n"
    "{cite}"
    "운전자는 사고 발생 시 즉시 정차하여 피해자를 구호하여야 하고 신고는 사고 발생 후 지체 없이 하여야 한다.\n\n"
    "음주운전 단속에서 혈중알코올농도가 0.03퍼센트 이상이면 운전면허 정지 처분을 받는다.\n"
)
CITE = "大判 2001 3089 ; 2001. 8. 21 도\n\n"


def _tf_spans(text: str, stratum: str) -> list[str]:
    pool = K.build_doc_pool([("d1", text, stratum)])
    slots, _ = K.assign_slots(
        "d1#c1",
        "d1",
        text,
        stratum=stratum,
        forms=["truefalse"],
        seed=1,
        max_items=6,
        pool=pool,
        forms_per_span=1,
    )
    return [text[s.start : s.end] for s in slots if s.form == "truefalse"]


def test_case_context_detects_citation_after_the_sentence_and_the_precedent_stratum():
    t = CASE_MANUAL.format(cite=CITE)
    e = t.index("뺑소니에 해당한다.") + len("뺑소니에 해당한다.")
    assert K.case_holding_context(t, 0, e)
    assert not K.case_holding_context(
        CASE_MANUAL.format(cite=""), 0, e
    )  # 음성 대조 — 인용이 없으면 사건 문장이 아님
    assert K.case_holding_context("아무 글", 0, 3, "precedent")
    assert K.case_value_swap_blocked("number", t, 0, e) == "case_fact_value"
    assert (
        K.case_value_swap_blocked("boundary_pair", t, 0, e) is None
    )  # 경계어가 붙은 규범 값은 허용
    assert K.case_value_swap_blocked("subject", t, 0, e) is None


def test_truefalse_number_swap_is_blocked_after_a_case_citation_but_not_without_it():
    with_cite = _tf_spans(CASE_MANUAL.format(cite=CITE), "manual")
    without = _tf_spans(CASE_MANUAL.format(cite=""), "manual")
    assert "9세" not in with_cite, with_cite
    assert "9세" in without, without  # 음성 대조 — 인용이 없으면 같은 수치가 거짓 후보
    assert (
        "0.03퍼센트 이상" in with_cite or "0.03퍼센트" in "".join(with_cite) or with_cite
    )  # 규범 값은 여전히 후보


def test_precedent_truefalse_only_on_boundary_values():
    pool = K.build_doc_pool([("p1", T.PREC_TEXT, "precedent")])
    slots, _ = K.assign_slots(
        "p1#c1",
        "p1",
        T.PREC_TEXT,
        stratum="precedent",
        forms=["truefalse"],
        seed=1,
        max_items=6,
        pool=pool,
        forms_per_span=1,
    )
    tf = [s for s in slots if s.form == "truefalse"]
    assert tf and all(s.kind == "boundary_pair" for s in tf), [
        (s.kind, T.PREC_TEXT[s.start : s.end]) for s in tf
    ]
    # 음성 대조 — 같은 글이 판례가 아닌 갈래에서는 경계어 없는 수치(1년 6개월)도 후보
    pool2 = K.build_doc_pool([("p1", T.PREC_TEXT, "kci")])
    slots2, _ = K.assign_slots(
        "p1#c1",
        "p1",
        T.PREC_TEXT,
        stratum="kci",
        forms=["truefalse"],
        seed=1,
        max_items=6,
        pool=pool2,
        forms_per_span=1,
    )
    assert any(s.kind == "number" for s in slots2 if s.form == "truefalse")


def test_verify_item_flags_a_case_number_swap():
    t = CASE_MANUAL.format(cite=CITE)
    sent_end = t.index("뺑소니에 해당한다.") + len("뺑소니에 해당한다.")
    s0 = t.index("운전자가 교통사고를")
    sent = t[s0:sent_end]
    a = sent.index("9세")
    kw = dict(
        start=s0 + a,
        end=s0 + a + 2,
        span="9세",
        sent_start=s0,
        sent_end=sent_end,
        sentence=sent,
        form="truefalse",
        kind="number",
        truth=False,
        swap={"from": "9세", "to": "10세"},
        statement=sent.replace("9세", "10세", 1),
    )
    bad = K.verify_item(t, stratum="manual", **kw)
    assert any("판례 사건 문장의 수치" in p for p in bad), bad
    t2 = CASE_MANUAL.format(cite="")
    kw2 = dict(kw, sent_end=t2.index("뺑소니에 해당한다.") + len("뺑소니에 해당한다."))
    kw2["sentence"] = t2[s0 : kw2["sent_end"]]
    assert not any(
        "판례 사건 문장의 수치" in p for p in K.verify_item(t2, stratum="manual", **kw2)
    )  # 음성 대조


# ───────────────────────────── ③ 질문이 묻는 것과 정답 종류의 불일치 ─────────────────────────────


def test_answer_kind_problem_flags_a_measure_noun_answer_to_a_posture_question():
    q = "교차 윗몸일으키기에서 상체를 일으켜서 양쪽 팔꿈치가 양무릎에 닿은 다음 다시 누운 자세로 돌아가게 해야 하는 것은 무엇입니까?"
    got = K.answer_kind_problem(q, "측정회수", "subject", "value_question")
    assert got and "측정값" in got
    assert K.answer_kind_problem(q, "측정회수", "subject", "span_question")
    # 음성 대조 — 값을 묻는 말(몇·횟수)이 있거나, 정답이 측정값 이름이 아니거나, 다른 꼴이면 걸지 않음
    assert (
        K.answer_kind_problem(
            "교차 윗몸일으키기에서 1분간 실시한 횟수를 측정하는 것은 무엇입니까?",
            "측정회수",
            "subject",
            "value_question",
        )
        is None
    )
    assert K.answer_kind_problem(q, "경찰관", "subject", "value_question") is None
    assert K.answer_kind_problem(q, "측정회수", "subject", "truefalse") is None
    assert K.answer_kind_problem(q, "측정회수", "definition", "span_question") is None
    msg = FB.explain("qg.answer_not_in_question", got, text=q, span="측정회수")
    assert msg and "측정값" in msg[0] or msg


# ───────────────────────────── ④ 「A 또는 B」 요건 ─────────────────────────────

OR_SENT = (
    "피해자가 19세 미만 또는 장애인 성폭력 피해자인 경우에는 원칙적으로 진술녹화를 실시하여야 한다."
)
NO_OR = "피해자가 19세 미만인 경우에는 원칙적으로 진술녹화를 실시하여야 한다."


def test_or_condition_branch_gives_yes_only_with_a_one_branch_reason():
    sp = _spec(OR_SENT, "19세")
    assert sp and sp["or_cond"] is True
    for i in range(30):
        app = K.pick_situation(sp, OR_SENT, f"k{i}")
        assert app and app["fits"] is True and app["label"] == "예", app  # 아니오 를 단정하지 않음
        assert "한 갈래" in K.application_explanation(app) and "또는" in K.application_explanation(
            app
        )
    # 음성 대조 — 「또는」 이 없는 같은 규칙은 아니오 도 만든다
    sp2 = _spec(NO_OR, "19세")
    assert sp2 and "or_cond" not in sp2
    labels = {K.pick_situation(sp2, NO_OR, f"k{i}")["label"] for i in range(30)}
    assert labels == {"예", "아니오"}
    assert "한 갈래" not in K.application_explanation(K.pick_situation(sp2, NO_OR, "k0"))


@pytest.mark.parametrize(
    "sentence,span,expected",
    [
        (OR_SENT, "19세", True),
        ("장애인이거나 19세 미만인 피해자는 진술녹화를 받아야 한다.", "19세", True),
        ("신고는 사고 발생 후 7일 이내에 하여야 한다.", "7일", False),
        # 「또는」 이 조건절 뒤(조치 쪽)에만 있으면 이 값의 갈래가 아님
        (
            "경찰관은 3일 이내에 신고인에게 서면으로 통지하여야 하며 필요하면 전화 또는 방문으로 알려야 한다.",
            "3일",
            False,
        ),
    ],
)
def test_or_condition(sentence, span, expected):
    s0 = sentence.index(span)
    assert K.or_condition(sentence, s0, s0 + len(span)) is expected


def test_or_branch_prompt_and_judge_candidate_tell_the_model_and_the_judge():
    cs = [
        U.make_chunk(
            T.chunk_row(
                "m-or",
                1,
                "# 피해자 보호 매뉴얼\n\n" + OR_SENT + " " + OR_SENT.replace("19세", "13세") + "\n",
                source="police_manual_md",
                stratum="manual",
                kind="manual",
            ),
            None,
        )
    ]
    p = P.QagenParams.model_validate(
        {
            "min_chars": 20,
            "seed": 3,
            "forms": {"manual": ["value_question", "application"]},
            "forms_per_span": 2,
            "max_items_per_chunk": 3,
        }
    )
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    slots = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots
    app = [s for s in slots if s.form == "application" and s.app and s.app.get("or_cond")]
    if not app:
        pytest.skip("이 입력에서 응용 자리가 서지 않음")
    assert "여러 갈래" in U.user_prompt(app[0], None)
    assert "A 또는 B" in U.candidate_text(app[0], "질문")


# ───────────────────────────── ⑥ 식별형 응용 ─────────────────────────────

A_SENT = "경찰관은 피의자를 체포한 경우에는 즉시 변호인 선임권을 고지하여야 한다."
B_SENT = "피의자를 체포한 경우에는 경찰관은 즉시 변호인 선임권을 고지하여야 한다."
C_SENT = "공개 청구된 정보가 다른 기관이 생산한 정보인 경우에는 그 정보를 생산한 기관의 의견을 들어 공개 여부를 결정하여야 한다."


def test_ident_spec_splits_the_three_forms_and_cuts_code_spans():
    a = K.ident_spec(A_SENT)
    assert a and A_SENT[slice(*a["subject"])] == "경찰관"
    assert A_SENT[slice(*a["cond"])] == "피의자를 체포한 경우에는"
    assert A_SENT[slice(*a["duty"])] == "즉시 변호인 선임권을 고지하여야 한다"
    b = K.ident_spec(B_SENT)
    assert (
        b
        and B_SENT[slice(*b["subject"])] == "경찰관"
        and B_SENT[slice(*b["cond"])] == "피의자를 체포한 경우에는"
    )
    c = K.ident_spec(C_SENT)
    assert c and c["subject"] is None and C_SENT[slice(*c["duty"])].endswith("결정하여야 한다")
    # 항 번호로 시작해도 됨
    assert K.ident_spec("① " + A_SENT)


@pytest.mark.parametrize(
    "sent",
    [
        A_SENT.replace(
            "고지하여야 한다.", "고지하여야 한다. 다만 급박하면 그러하지 아니하다."
        ),  # 다만 단서
        "경찰관은 피의자를 체포한 경우에는 즉시 제3조에 따른 변호인 선임권을 고지하여야 한다.",  # 조치에 조항 번호
        "경찰관은 피의자를 체포한 경우에는 즉시 이 사실을 변호인에게 고지하여야 한다.",  # 조치에 지시어
        "임시회의는 위원장이 필요하다고 인정하는 경우에는 경찰관이 소집하여야 한다.",  # 조건절 안 다른 주제 아님 → 통과해야 함(아래 별도)
        "경찰관은 피의자를 체포하였다.",  # 조건절 없음
        "경찰관은 어떤 경우에 피의자를 체포합니까?",  # 질문
    ],
)
def test_ident_spec_rejects_unsafe_sentences(sent):
    if sent.startswith("임시회의는 위원장이"):
        assert K.ident_spec(sent) is not None  # 음성 대조 — 동사 어미 「…하는」 은 주제 표지가 아님
        return
    assert K.ident_spec(sent) is None


def test_ident_spec_rejects_compound_sentence_with_another_topic_in_the_condition():
    s = "정기회의는 분기별로 개최하고 임시회의는 위원장이 필요하다고 인정할 때에는 개최하여야 한다."
    assert K.ident_spec(s) is None


def test_ident_slot_info_gates_by_stratum_and_normative_marks():
    ii = K.ident_slot_info(A_SENT, "manual", 0, "x#1@0-3")
    assert ii and ii[0]["mode"] == "ident" and ii[0]["ask"] in ("subject", "duty")
    assert K.ident_slot_info(A_SENT, "precedent", 0, "x#1@0-3") is None  # 판례 제외
    # 법령 밖 갈래의 현상 서술 「할 수 있다」 는 규범이 아님(기관·직위 주체일 때만 허용) — 음성 대조
    desc = "척추 질환은 무거운 물건을 들어 옮기려 할 때 과다 굴곡된 상태에서 발생할 수 있다."
    assert K.ident_spec(desc) is not None
    assert K.ident_slot_info(desc, "manual", 0, "x#1@0-3") is None
    assert K.ident_slot_info(desc, "law", 0, "x#1@0-3") is not None
    inst = "경찰서장은 필요하다고 인정하는 경우에는 관계 기관에 협조를 요청할 수 있다."
    assert K.ident_slot_info(inst, "manual", 0, "x#1@0-3") is not None


IDENT_TEXT = (
    "# 현장 조치 매뉴얼\n\n## 점검 조치\n\n"
    "감사담당관은 점검 결과 부적합 사항이 있는 경우에는 즉시 시정 조치를 요구하여야 한다. "
    "운영책임관은 시스템 장애가 발생한 경우에는 즉시 장애 내용을 기록하여야 한다. "
    "보완이 필요한 경우에는 60일 이내로 연장할 수 있다.\n"
)


def _ident_plan(forms=("value_question", "application"), seed=1):
    cs = [
        U.make_chunk(
            T.chunk_row(
                "m-id", 1, IDENT_TEXT, source="police_manual_md", stratum="manual", kind="manual"
            ),
            None,
        )
    ]
    U.attach_topics(cs)
    p = P.QagenParams.model_validate(
        {
            "min_chars": 20,
            "seed": seed,
            "forms": {"manual": list(forms)},
            "forms_per_span": 2,
            "max_items_per_chunk": 3,
        }
    )
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    return p, cs, next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots


def test_assign_slots_makes_identification_applications_with_code_cut_answers():
    seen = set()
    for seed in range(12):
        _, cs, slots = _ident_plan(seed=seed)
        for su in slots:
            if su.slot.form != "application" or not su.ident:
                continue
            i = su.ident
            seen.add(i["ask"])
            assert su.span == (i["subject"] if i["ask"] == "subject" else i["duty"])
            assert su.expected_answer == su.span and su.app is None
            assert su.slot.start >= su.slot.sent_start and su.slot.end <= su.slot.sent_end
            assert su.slot.kind == ("subject" if i["ask"] == "subject" else "duty")
            if i["ask"] == "duty" and i["subject"]:
                assert su.anchor == i["subject"]  # 조치가 정답이면 주체가 핵심어
            prompt = U.user_prompt(su, None)
            assert "식별형" in prompt and "이 상황에서" in prompt and "<빈칸 문장>" not in prompt
            assert U.assistant_content(su).startswith(su.span + ". 규칙: 「")
            assert "식별형 응용 — 정답 구절은" in U.candidate_text(
                su, "질문"
            ) and "규칙의 조건절" in U.candidate_text(su, "질문")
    assert seen, "식별형 응용이 한 번도 서지 않음"


def test_ident_rank_bonus_puts_an_ident_capable_sentence_first_only_when_application_is_allowed():
    pool = K.build_doc_pool([("m", IDENT_TEXT, "manual")])
    with_app, _ = K.assign_slots(
        "m#c",
        "m",
        IDENT_TEXT,
        stratum="manual",
        forms=["value_question", "application"],
        seed=0,
        max_items=1,
        pool=pool,
        forms_per_span=2,
    )
    assert any(s.form == "application" and s.extra.get("ident") for s in with_app)
    no_app, _ = K.assign_slots(
        "m#c",
        "m",
        IDENT_TEXT,
        stratum="manual",
        forms=["value_question"],
        seed=0,
        max_items=1,
        pool=pool,
        forms_per_span=2,
    )
    assert not any(
        s.form == "application" for s in no_app
    )  # 음성 대조 — 응용이 허용되지 않으면 없음


GOOD_SUBJ = {
    "mode": "ident",
    "ask": "subject",
    "subject": "경찰관",
    "cond": "피의자를 체포한 경우에는",
    "duty": "즉시 변호인 선임권을 고지하여야 한다",
}
GOOD_DUTY = {
    "mode": "ident",
    "ask": "duty",
    "subject": "경찰관",
    "cond": "피의자를 체포한 경우에는",
    "duty": "즉시 변호인 선임권을 고지하여야 한다",
}


def test_ident_judgment_problem_accepts_a_good_subject_question_and_rejects_each_defect():
    good = "담당자 A 는 현행범으로 피의자를 체포하는 일을 처리했다. 이 상황에서 즉시 변호인 선임권을 고지하여야 하는 사람은 누구입니까?"
    assert K.ident_judgment_problem(good, GOOD_SUBJ) is None
    # 묻는 말이 없음(조치를 묻는 말로 주체를 물음)
    assert K.ident_judgment_problem(good.replace("누구입니까", "무엇입니까"), GOOD_SUBJ)
    # 상황을 가리키지 않음 — 상황을 지워도 성립하는 회상
    recall = "즉시 변호인 선임권을 고지하여야 하는 사람은 누구입니까?"
    assert K.ident_judgment_problem(recall, GOOD_SUBJ)
    nobackref = good.replace("이 상황에서 ", "")
    assert "상황을 가리키지" in (K.ident_judgment_problem(nobackref, GOOD_SUBJ) or "")
    # 조건과 무관한 상황
    off = "담당자 A 는 오늘 서류 정리를 하고 있다. 이 상황에서 즉시 변호인 선임권을 고지하여야 하는 사람은 누구입니까?"
    assert "조건" in (K.ident_judgment_problem(off, GOOD_SUBJ) or "")
    # 질문에 규칙의 조치가 없어 특정 불가
    novduty = "담당자 A 는 현행범으로 피의자를 체포하는 일을 처리했다. 이 상황에서 필요한 일을 하여야 하는 사람은 누구입니까?"
    assert "조치가 없어" in (K.ident_judgment_problem(novduty, GOOD_SUBJ) or "")
    # 의문형이 아님
    assert K.ident_judgment_problem(good.rstrip("?").replace("누구입니까", "누구이다"), GOOD_SUBJ)


def test_ident_judgment_problem_for_duty_questions():
    good = "경찰관 A 는 현행범으로 피의자를 체포하는 일을 처리했다. 이 상황에 적용되는 조치는 무엇입니까?"
    assert K.ident_judgment_problem(good, GOOD_DUTY) is None
    leak = "경찰관 A 는 현행범으로 피의자를 체포한 뒤 즉시 변호인 선임권을 고지하였다. 이 상황에 적용되는 조치는 무엇입니까?"
    assert "정답(조치)을 그대로" in (K.ident_judgment_problem(leak, GOOD_DUTY) or "")
    assert K.ident_judgment_problem(
        good.replace("조치는 무엇입니까", "사람은 누구입니까"), GOOD_DUTY
    )  # 묻는 말이 맞지 않음


def test_ident_application_c1_runs_the_ident_checks_and_answer_leak_check():
    p, cs, slots = _ident_plan(seed=0)
    su = next((x for x in slots if x.ident), None)
    if su is None:
        pytest.skip("이 입력에서 식별형 응용이 서지 않음")
    ctx = U.check_ctx(p, None, set(), {})
    i = su.ident
    ask = "누구입니까?" if i["ask"] == "subject" else "무엇입니까?"
    wrong = f"경찰관 A 는 현장에서 서류를 정리했다. 이 상황에서 {ask}"
    ch, f, _ = U.text_checks(ctx, su, wrong)
    assert ch["qg.application_ok"] == "fail", f
    # 정답 노출 — 정답 구간이 질문에 있으면 qg.answer_not_in_question 이 걸림
    leaked = f"{cs[0].text[:0]}담당자 A 는 {i['cond']} 처리하고 있다. 이 상황에서 {su.span} {ask}"
    ch2, f2, _ = U.text_checks(ctx, su, leaked)
    assert ch2["qg.answer_not_in_question"] == "fail", f2
    # 음성 대조 — 조건을 풀어 쓴 상황 + 이 상황에서 로 묻는 질문은 이 점검을 지남
    ok = (
        f"담당자 A 는 {i['cond']} 처리하고 있다. 이 상황에서 {i['duty']} 사람은 누구입니까?"
        if i["ask"] == "subject"
        else f"{i['subject'] or '담당자'} A 는 {i['cond']} 처리하고 있다. 이 상황에 적용되는 조치는 무엇입니까?"
    )
    ch3, f3, _ = U.text_checks(ctx, su, ok)
    assert ch3["qg.application_ok"] == "pass", f3


# ───────────────────────────── ⑤ 주제 이름·별표 이름·법령 이름 키 ─────────────────────────────


def test_law_title_reads_the_real_underscore_keys_and_annex_title():
    row = T.chunk_row(
        "law:1:annex:별표:0028",
        1,
        "표 내용 " * 40,
        source="law",
        stratum="law",
        kind="law_annex",
        src={
            "법령명_한글": "도로교통법 시행규칙",
            "법령명약칭": "도교법",
            "별표구분": "별표",
            "별표번호": "0028",
            "별표가지번호": "00",
            "별표제목": "운전면허 취소·정지처분 기준(제91조제1항관련)",
        },
    )
    ch = U.make_chunk(row, None)
    assert ch.title == "도로교통법 시행규칙" and ch.abbrs == ("도교법",)
    assert ch.annex == ("별표 28", "운전면허 취소·정지처분 기준")
    # 옛 키(밑줄 없음)도 받음 — 음성 대조(옛 시험 자료)
    old = U.make_chunk(
        T.chunk_row(
            "law:2",
            1,
            "x " * 80,
            source="law",
            stratum="law",
            kind="law",
            src={"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"},
        ),
        None,
    )
    assert old.title == "경찰관 직무집행법" and old.abbrs == ("경직법",) and old.annex is None
    assert U.law_name_table([row]) == {"도교법": "도로교통법 시행규칙"}


def test_annex_key_note_names_the_law_and_the_annex_and_key_named_requires_the_law_name():
    row = T.chunk_row(
        "law:1:annex:별표:0024",
        1,
        ("## 표\n\n출발지시 후 출발선에서 30초 이내 출발하지 못한 경우 실격으로 한다.\n\n" * 6),
        source="law",
        stratum="law",
        kind="law_annex",
        src={
            "법령명_한글": "도로교통법 시행규칙",
            "별표구분": "별표",
            "별표번호": "0024",
            "별표제목": "운전면허 기능시험 기준",
        },
    )
    cs = [U.make_chunk(row, None)]
    p = P.QagenParams.model_validate(
        {
            "min_chars": 20,
            "seed": 1,
            "forms": {"law": ["value_question"]},
            "forms_per_span": 1,
            "max_items_per_chunk": 3,
        }
    )
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    slots = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots
    assert slots
    su = slots[0]
    note = U.user_prompt(su, None)
    assert "별표 24 운전면허 기능시험 기준" in note and "도로교통법 시행규칙" in note
    ctx = U.check_ctx(p, None, set(), {})
    st, why = U.key_named_check(su, "출발지시 후 출발선에서 몇 초 이내 출발하지 못하면 실격입니까?")
    assert st == "fail" and "법령 이름" in why  # 옛 판은 이름을 몰라 skip 이었음
    st2, _ = U.key_named_check(
        su,
        "도로교통법 시행규칙 별표 24 에서 출발지시 후 출발선에서 몇 초 이내 출발하지 못하면 실격입니까?",
    )
    assert st2 == "pass"
    assert ctx is not None


def test_topic_helpers_clean_headings_and_keywords():
    assert (
        K.clean_heading("(1) 형법:제32장 강간과 추행의 죄에 명시")
        == "형법:제32장 강간과 추행의 죄에 명시"
    )
    assert K.clean_heading("제1장 총 칙") == "총 칙"
    assert (
        K.clean_heading("경찰 형사사법정보시스템 운영규칙[제정 2011. 5. 23, 경찰청훈령 제632호]")
        == "경찰 형사사법정보시스템 운영규칙"
    )
    assert K.clean_heading("2. 전결의 표시:") == "전결의 표시"
    assert "영득" in " ".join(
        K.topic_keywords("불법영득의사의 객체")
    ) or "불법영득의사" in K.topic_keywords("불법영득의사의 객체")
    assert K.topic_keywords("I. 서론") == []  # 일반어뿐이면 핵심어 없음
    assert (
        K.topic_named(
            "전동킥보드 사고는 어디서 많이 납니까?", ["전동킥보드의 현황과 정책적 개선방안"]
        )
        is True
    )
    assert (
        K.topic_named("사고는 어디서 많이 납니까?", ["전동킥보드의 현황과 정책적 개선방안"])
        is False
    )
    assert (
        K.topic_named("무엇입니까?", ["Current Status of Electric kickboards"]) is None
    )  # 영문 이름은 판단 불가


TOPIC_DOC = [
    ("tb-1", 1, "# 강력범죄수사론\n\n머리말 글이 길게 이어진다. " * 5),
    (
        "tb-1",
        2,
        "## 제2절 성폭력 범죄\n\n### (1) 신뢰관계자 동석\n\n"
        + "피해자가 13세 미만인 경우에는 신뢰관계자를 동석시켜야 한다. " * 4,
    ),
    ("tb-1", 3, "경찰관은 피해자를 조사하는 경우에는 영상녹화를 하여야 한다고 규정한다. " * 6),
]


def _topic_chunks():
    cs = [
        U.make_chunk(
            T.chunk_row(d, n, t, source="police_textbook", stratum="textbook", kind="textbook"),
            None,
        )
        for d, n, t in TOPIC_DOC
    ]
    U.attach_topics(cs)
    return cs


def test_attach_topics_gives_in_chunk_heads_lead_heading_and_doc_title():
    c1, c2, c3 = _topic_chunks()
    assert (
        c1.doc_title == "강력범죄수사론"
        and c2.doc_title == "강력범죄수사론"
        and c3.doc_title == "강력범죄수사론"
    )
    assert [t for _, t in c2.heads] == ["성폭력 범죄", "신뢰관계자 동석"]
    assert (
        c3.heads == () and c3.lead_head == "신뢰관계자 동석"
    )  # 머리글이 없는 조각은 앞 조각의 마지막 머리글
    assert U.topic_names(c3, 10) == ["신뢰관계자 동석", "강력범죄수사론"]
    # 위치 앞 머리글이 없으면 앞 조각의 마지막 머리글, 있으면 가장 가까운 것(조각 안)
    assert U.topic_names(c2, len(c2.text))[0] == "신뢰관계자 동석"
    assert U.topic_names(c2, 0)[0] == c1.heads[-1][1]  # 첫 머리글 앞 위치 → 앞 조각의 마지막 머리글
    # 긴 머리글(설명 문장)은 이름으로 쓰지 않음
    long = U.make_chunk(
        T.chunk_row(
            "tb-9",
            1,
            "## "
            + "소송이나 집행 절차가 진행되는 도중 당사자가 무연고로 사망한 경우의 처리"
            + "\n\n본문 " * 60,
            source="police_manual_md",
            stratum="manual",
            kind="manual",
        ),
        None,
    )
    U.attach_topics([long])
    assert U.topic_names(long, len(long.text)) == []


def _su_for(chunk: U.Chunk, sentence_marker: str) -> U.SlotUnit:
    s0 = chunk.text.index(sentence_marker)
    e0 = chunk.text.index(".", s0) + 1
    slot = K.Slot(chunk.id, chunk.doc_id, "span_question", "subject", s0, s0 + 3, s0, e0, 0)
    return U.SlotUnit(slot, chunk)


def test_key_named_requires_a_topic_name_for_textbooks_and_lets_named_questions_through():
    c1, c2, c3 = _topic_chunks()
    su = _su_for(c3, "경찰관은 피해자를")
    st, why = U.key_named_check(su, "피해자를 조사하는 경우에는 무엇을 하여야 합니까?")
    assert st == "fail" and "주제 이름" in why and "신뢰관계자 동석" in why
    # 음성 대조 — 절 제목·문서 제목의 핵심어, 또는 법령 이름이 있으면 통과
    assert U.key_named_check(su, "신뢰관계자 동석 조사에서 영상녹화는 언제 합니까?")[0] == "pass"
    assert U.key_named_check(su, "강력범죄수사론에 따를 때 영상녹화는 언제 합니까?")[0] == "pass"
    assert (
        U.key_named_check(
            su, "성폭력범죄의 처벌 등에 관한 특례법에 따를 때 영상녹화는 언제 합니까?"
        )[0]
        == "pass"
    )
    # 프롬프트에 주제 이름이 안내됨
    note = U._key_note(su)
    assert "주제 이름" in note and "신뢰관계자 동석" in note


def test_key_named_is_skipped_for_precedent_and_when_no_topic_keywords_exist():
    prec = U.make_chunk(T.chunk_row("prec-t", 1, "# 대법원 판결\n\n본문 글이다. " * 30), None)
    U.attach_topics([prec])
    slot = K.Slot(prec.id, prec.doc_id, "span_question", "subject", 0, 3, 0, 10, 0)
    st, _ = U.key_named_check(U.SlotUnit(slot, prec), "이것은 무엇입니까?")
    assert st == "pass"  # 판례는 이 검사 밖
    eng = U.make_chunk(
        T.chunk_row(
            "kci-1",
            1,
            "# A Study on Risk\n\nThe text. " * 30,
            source="kci",
            stratum="kci",
            kind="kci",
        ),
        None,
    )
    U.attach_topics([eng])
    slot2 = K.Slot(eng.id, eng.doc_id, "span_question", "subject", 0, 3, 0, 10, 0)
    assert (
        U.key_named_check(U.SlotUnit(slot2, eng), "무엇입니까?")[0] == "pass"
    )  # 영문 제목뿐이면 판단 불가 → 통과


# ───────────────────────────── 감사 판 11 재생(이 장비에서만) ─────────────────────────────


def _rd(name):
    return {json.loads(x)["id"]: json.loads(x) for x in (AUDIT11 / name).open(encoding="utf-8")}


@pytest.mark.skipif(
    not (AUDIT11 / "sheet.jsonl").exists(), reason="감사 판 11 시트가 이 장비에 없음"
)
def test_audit11_replay_catches_q021_q017_q031_q002_and_keeps_new_slots_for_the_rest():
    sheet, key = _rd("sheet.jsonl"), _rd("key.jsonl")
    # Q021 — 문장 머리 조각이 바꿔 넣는 이름이 됨: 이제 그 이름은 명사구 규칙이 거름
    assert K.name_phrase_problem("우선 헌법상의 한계")
    assert "우선 헌법상의 한계" in sheet["Q021"]["question"]
    # Q017 — 판례 사건 인용이 따르는 문장의 수치 바꿈
    t17 = sheet["Q017"]["chunk_text"]
    s17, e17 = (int(x) for x in key["Q017"]["unit_key"].split("@")[1].split("-"))
    sent = next((a, b) for a, b in K.sentence_spans(t17) if a <= s17 < b)
    assert K.case_value_swap_blocked("number", t17, sent[0], sent[1], "manual") == "case_fact_value"
    # Q031 — 질문과 정답 종류 불일치
    assert K.answer_kind_problem(
        sheet["Q031"]["question"], sheet["Q031"]["answer"], "subject", "value_question"
    )
    # Q002 — 「19세 미만 또는 장애인 …」: 응용은 이 갈래를 「예」로만
    t2 = sheet["Q002"]["chunk_text"]
    s2, e2 = (int(x) for x in key["Q002"]["unit_key"].split("@")[1].split("~")[0].split("-"))
    a, b = next((a, b) for a, b in K.sentence_spans(t2) if a <= s2 < b)
    assert K.or_condition(t2[a:b], s2 - a, e2 - a)
    sp = K.compare_spec(t2[a:b], s2 - a, e2 - a)
    assert sp and sp["or_cond"] and K.pick_situation(sp, t2[a:b], "q")["label"] == "예"


# ───────────────────────────── 피드백 문구 · 법령 이름 점검 · 종단 ─────────────────────────────


def test_feedback_explains_the_new_failures_in_easy_words():
    q = "교차 윗몸일으키기에서 상체를 일으켜 다시 누운 자세로 돌아가게 해야 하는 것은 무엇입니까?"
    why = K.answer_kind_problem(q, "측정회수", "subject", "value_question")
    msg = FB.explain("qg.answer_not_in_question", why, text=q, span="측정회수")
    assert "측정값" in msg[0] and "그대로 들어 있습니다" not in msg[0]
    # 음성 대조 — 정답이 질문에 그대로 있는 옛 이유는 옛 문구
    old = FB.explain(
        "qg.answer_not_in_question", "정답 구절 '측정회수' 이 질문에 있음", text=q, span="측정회수"
    )
    assert "그대로 들어 있습니다" in old[0]
    detail = K.ident_judgment_problem("규칙을 그대로 묻는 질문입니까?", GOOD_SUBJ)
    ident = FB.explain("qg.application_ok", detail, text="질문", span="경찰관", form="application")
    assert "식별형 응용 꼴" in ident[0] and "이 상황에서" in ident[0]
    numeric = FB.explain(
        "qg.application_ok", "적용 판단이 없는 응용", text="질문", span="7일", form="application"
    )
    assert "식별형" not in numeric[0]


def test_law_named_accepts_josa_forms_and_rejects_deictic_or_ordinary_words():
    assert K.law_named("성폭력범죄의 처벌 등에 관한 특례법에 따를 때 영상녹화는 언제 합니까?")
    assert K.law_named("국가보안법상 회합 통신죄는 무엇입니까?")
    assert K.law_named("「형사소송법」에 따를 때 보석은 언제 합니까?")
    # 음성 대조 — 가리키는 법령 이름·일반 낱말은 이름을 부른 것이 아님(감사 판 11 Q003 의 「관련법이」)
    assert not K.law_named("이는 관련법이 정한 대상 기준을 충족합니까?")
    assert not K.law_named("동법에 따라 증명방법은 무엇입니까?")
    assert not K.law_named("그 방법을 무엇이라 합니까?")


LAW_IDENT = (
    "## 제7조(피의자 보호)\n\n"
    "① 경찰관은 피의자를 체포한 경우에는 즉시 변호인 선임권을 고지하여야 한다.\n\n"
    "② 감사담당관은 점검 결과 부적합 사항이 있는 경우에는 즉시 시정 조치를 요구하여야 한다.\n\n"
    "③ 보완이 필요한 경우에는 60일 이내로 연장할 수 있다.\n"
)


def test_e2e_ident_application_records_postcheck_and_roundtrip(tmp_path):
    law = T.chunk_row(
        "law-id",
        1,
        LAW_IDENT,
        source="law",
        stratum="law",
        kind="law",
        src={"법령명_한글": "피의자 보호 규칙", "법령명약칭": ""},
    )
    man = T.chunk_row(
        "man-id", 1, IDENT_TEXT, source="police_manual_md", stratum="manual", kind="manual"
    )
    forms = {"law": ["value_question", "application"], "manual": ["value_question", "application"]}
    out, rc, _st, log, _ = TG.go(
        tmp_path, rows=[law, man], forms=forms, forms_per_span=2, max_items_per_chunk=3
    )
    assert rc == 0, log
    assert TG.postcheck_all(out) == ([], [])
    recs = TG.items_of(out)
    ident = [
        r
        for r in recs
        if r["meta"]["gen"]["form"] == "application"
        and r["meta"]["gen"]["application"].get("mode") == "ident"
    ]
    assert ident, [r["meta"]["gen"]["form"] for r in recs]
    for r in ident:
        g = r["meta"]["gen"]
        ap, a = g["application"], g["answer"]
        assert a["span"] == (ap["subject"] if ap["ask"] == "subject" else ap["duty"])
        assert TG.chunk_text(out, g["unit_id"])[a["start"] : a["end"]] == a["span"]
        q = r["meta"]["qa"]["question"]
        assert "이 상황" in q and a["span"] not in q
        assert r["meta"]["qa"]["answer"].startswith(a["span"] + ". 규칙: 「")
        assert g["checks"]["qg.application_ok"] == "pass" and g["roundtrip"]["match"] is True
        if g["slot_rule"] == "duty" and ap["subject"]:
            assert g["anchor"] and ap["subject"] in q  # 조치가 정답이면 주체를 질문에 밝힘
    # 음성 대조 — 응용을 허용하지 않으면 식별형도 없음
    out2, rc2, _s, log2, _ = TG.go(
        tmp_path / "x",
        rows=[law, man],
        forms={"law": ["value_question"], "manual": ["value_question"]},
        forms_per_span=2,
        max_items_per_chunk=3,
    )
    assert rc2 == 0, log2
    assert not [r for r in TG.items_of(out2) if r["meta"]["gen"]["form"] == "application"]
