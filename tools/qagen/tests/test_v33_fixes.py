# SPDX-License-Identifier: Apache-2.0
"""판 3.3 시험 가운데 판 3.4 에도 남은 것 — 독립 감사 판 11(두 감사자, `work/p3-baseline/audit11`)이 가리킨 결함의 결정적 고침.

남은 것: ① 거짓 이름은 온전한 명사구만(Q021) · ②③ 판례 사건 수치 바꿈·질문-답 종류를 **알아보는 순수 함수**(판 3.4 부터 거르지 않고 기록만 — 기록됨 시험은 test_v34_cleanup.py)
· ⑤ 주제 이름·별표 이름·법령 이름 키 고침. 식별형 응용·「또는」 갈래 시험은 판 3.4 에서 그 기능과 함께 지움(D2-0469).

음성 대조는 시험마다 「옛 동작/결함 없는 입력은 통과하고 새 규칙 입력은 걸리는」 꼴로 둔다."""

from __future__ import annotations

from pathlib import Path

import pytest
import qagen_testlib as T
from pmodel_qagen import feedback as FB
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U

AUDIT11 = Path("/DATA/police-model/work/p3-baseline/audit11")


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


# ───────────────────────────── ② 판례 사건 고유 수치(판 3.4: 거짓 바꿈은 기록만) ─────────────────────────────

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


# ───────────────────────────── 피드백 문구 · 법령 이름 점검 · 종단 ─────────────────────────────


def test_law_named_accepts_josa_forms_and_rejects_deictic_or_ordinary_words():
    assert K.law_named("성폭력범죄의 처벌 등에 관한 특례법에 따를 때 영상녹화는 언제 합니까?")
    assert K.law_named("국가보안법상 회합 통신죄는 무엇입니까?")
    assert K.law_named("「형사소송법」에 따를 때 보석은 언제 합니까?")
    # 음성 대조 — 가리키는 법령 이름·일반 낱말은 이름을 부른 것이 아님(감사 판 11 Q003 의 「관련법이」)
    assert not K.law_named("이는 관련법이 정한 대상 기준을 충족합니까?")
    assert not K.law_named("동법에 따라 증명방법은 무엇입니까?")
    assert not K.law_named("그 방법을 무엇이라 합니까?")
