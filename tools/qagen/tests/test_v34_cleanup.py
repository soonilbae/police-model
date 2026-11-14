# SPDX-License-Identifier: Apache-2.0
"""판 3.4 시험 — 규칙 정리(D2-0468 ⑤·D2-0469, 정리안 docs/research/2026-11-14_qagen-rule-consolidation.md).

① 판 3.3 응용 변경(식별형·「또는」 갈래) 되돌림 ② 주제 이름 고침(조항 제목·숫자 머리글·정답 겹침 이름 뺌 · 이름 가리고 숫자 비교 · 이름 없음은 기록만)
③ 기록만(사건 수치 거짓 바꿈·질문-답 종류·일반 역할어 정답) ④ 삭제(익명·사건 금액·결론 사건 한정) ⑤ 통합(문서 번호·사건 사실 4묶음·숫자 4묶음·날짜·조각 이름·지시어 한 호출)
⑥ 서지 질문 패턴 오탐 고침.

음성 대조는 시험마다 「결함이 아닌 입력은 통과·옛 동작/규칙을 끄면 돌아오는」 꼴로 둔다."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import qagen_testlib as T
import test_generate as TG
import test_v33_fixes as V33
from pmodel_qagen import factmeasure as FM
from pmodel_qagen import feedback as FB
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import qgchk
from pmodel_qagen import units as U

AUDIT11 = Path("/DATA/police-model/work/p3-baseline/audit11")

OR_SENT = (
    "피해자가 19세 미만 또는 장애인 성폭력 피해자인 경우에는 원칙적으로 진술녹화를 실시하여야 한다."
)
COND_SENT = "경찰관은 피의자를 체포한 경우에는 즉시 변호인 선임권을 고지하여야 한다."


# ───────────────────────────── ① 판 3.3 응용 변경 되돌림 ─────────────────────────────


def test_ident_and_or_application_changes_are_removed_and_the_kept_ones_remain():
    for name in (
        "ident_spec",
        "ident_slot_info",
        "ident_judgment_problem",
        "ident_normative",
        "ident_situation_ok",
        "or_condition",
        "has_topic_in_cond",
    ):
        assert not hasattr(K, name), name
    assert K.FORM_KINDS["application"] == ("number", "boundary_pair")
    assert not hasattr(U, "_IDENT_NOTE_SUBJECT") and not hasattr(U, "_APPLICATION_OR_NOTE")
    assert not hasattr(U.SlotUnit, "ident")
    # 남기는 것 — 법령명 키 고침·주제 이름 재료·명사구 규칙(판 3.3)
    for name in ("name_phrase_problem", "topic_keywords", "topic_named", "law_named"):
        assert hasattr(K, name), name
    assert hasattr(U, "attach_topics") and hasattr(U, "topic_names") and hasattr(U, "annex_of")


def test_or_branch_rule_gives_both_labels_again_like_version_3_2():
    s0 = OR_SENT.index("19세")
    sp = K.compare_spec(OR_SENT, s0, s0 + len("19세"))
    assert sp and "or_cond" not in sp
    labels = {K.pick_situation(sp, OR_SENT, f"k{i}")["label"] for i in range(30)}
    assert labels == {"예", "아니오"}  # 음성 대조 — 판 3.3 은 「또는」 갈래에서 예 만 만들었음
    app = K.pick_situation(sp, OR_SENT, "k0")
    assert "한 갈래" not in K.application_explanation(app)


def test_condition_rule_sentences_make_only_value_comparison_applications():
    text = (
        "# 피의자 보호 규칙\n\n" + COND_SENT + "\n\n"
        "신고는 사고 발생 후 7일 이내에 하여야 하며 신고를 받은 경찰관은 30일 이내에 통보하여야 한다.\n"
    )
    p = P.QagenParams.model_validate(
        {
            "min_chars": 20,
            "seed": 3,
            "forms": {"manual": ["value_question", "application"]},
            "forms_per_span": 2,
            "max_items_per_chunk": 4,
        }
    )
    cs = [
        U.make_chunk(
            T.chunk_row(
                "m-1",
                1,
                text,
                source="police_manual_md",
                stratum="manual",
                kind="manual",
            ),
            None,
        )
    ]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    slots = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots
    app = [s for s in slots if s.form == "application"]
    assert all(s.kind in ("number", "boundary_pair") and "ident" not in s.extra for s in app), app
    # 주체를 묻는 조건 문장(COND_SENT)은 더 이상 주체·조치 응용이 되지 않음
    assert not [
        s
        for s in slots
        if s.form == "application" and s.sent_start == text.index("경찰관은 피의자")
    ]


# ───────────────────────────── ② 주제 이름 고침 ─────────────────────────────


def _head_chunk(
    *heads: str, body: str = "경찰관은 민원을 접수하면 즉시 담당자에게 전달하여야 한다."
):
    text = "".join(f"## {h}\n\n" for h in heads) + body + "\n"
    c = U.make_chunk(
        T.chunk_row("hd-1", 1, text, source="police_manual_md", stratum="manual", kind="manual"),
        None,
    )
    U.attach_topics([c])
    return c


@pytest.mark.parametrize(
    "head",
    [
        "제39조(응급구조사의 준수 사항)",
        "제16조의2 (장애학생의 보호)",
        "182경찰민원콜센터 운영규칙",
        "3 친족 성폭력의 특성",
        "2종 소형",
    ],
)
def test_topic_names_drop_article_titles_and_digit_leading_headings(head):
    c = _head_chunk(head)
    assert U.topic_names(c, len(c.text)) == [], head
    assert U.topic_names(c, len(c.text), raw=True), (
        head
    )  # 거르지 않은 이름은 따로 남음(질문 속 이름 가리기용)
    assert "주제 이름" not in U._key_note(
        U.SlotUnit(K.Slot(c.id, c.doc_id, "span_question", "subject", 0, 3, 0, 10, 0), c)
    ), "유일한 이름이 조항 제목·숫자 머리글이면 안내 없음"


def test_topic_names_keep_usable_names_and_drop_names_overlapping_the_answer():
    c = _head_chunk("신뢰관계자 동석", "순찰의 종류")
    assert U.topic_names(c, len(c.text)) == [
        "순찰의 종류",
        "신뢰관계자 동석",
    ]  # 음성 대조 — 쓸 만한 이름은 그대로
    assert U.topic_names(c, len(c.text), "경범죄") == ["순찰의 종류", "신뢰관계자 동석"]
    # 정답 구절이 이름 속 낱말이면 그 이름은 안내하지 않음(이름을 부르면 정답이 샘)
    assert U.topic_names(c, len(c.text), "순찰") == ["신뢰관계자 동석"]
    assert U.topic_names(c, len(c.text), "동석") == ["순찰의 종류"]
    assert U.topic_name_usable("순찰의 종류") and not U.topic_name_usable("순찰의 종류", "순찰")


# ───────────────────────────── ② 이름을 가리고 사실 보존 비교 ─────────────────────────────


def _manual_su(heading: str, body: str, span: str):
    c = _head_chunk(heading, body=body)
    s0 = c.text.index(span)
    e0 = c.text.index(".", s0) + 1
    slot = K.Slot(c.id, c.doc_id, "span_question", "subject", s0, s0 + len(span), s0, e0, 0)
    return U.SlotUnit(slot, c)


def _ctx():
    return U.check_ctx(P.QagenParams.model_validate({"min_chars": 20}), None, set(), {})


def _failed(ctx, su, text):
    _ch, failed, info = U.text_checks(ctx, su, text)
    return {f["check"]: f["detail"] for f in failed}, info


def test_fact_preserve_ignores_digits_inside_a_topic_name_and_still_catches_real_new_numbers(
    monkeypatch,
):
    su = _manual_su(
        "182경찰민원콜센터 운영규칙",
        "경찰관은 민원을 접수하면 즉시 담당자에게 전달하여야 한다.",
        "경찰관은",
    )
    ctx = _ctx()
    q = "182경찰민원콜센터 운영규칙에서 민원을 접수하면 즉시 담당자에게 전달하여야 하는 사람은 누구입니까?"
    failed, _ = _failed(ctx, su, q)
    assert "qg.fact_preserve" not in failed, failed
    # 음성 대조 ① — 가리지 않으면 이름 속 숫자가 새 값으로 잡힘(판 3.3 의 130/95 증가분)
    monkeypatch.setattr(qgchk, "mask_names", lambda su_, text: text)
    failed2, _ = _failed(ctx, su, q)
    assert "qg.fact_preserve" in failed2 and "182" in failed2["qg.fact_preserve"]
    monkeypatch.undo()
    # 음성 대조 ② — 이름 밖의 진짜 새 숫자는 가려도 계속 잡힘
    q3 = "182경찰민원콜센터 운영규칙에서 민원을 접수하면 30일 안에 담당자에게 전달하여야 하는 사람은 누구입니까?"
    failed3, _ = _failed(ctx, su, q3)
    assert "qg.fact_preserve" in failed3 and "30" in failed3["qg.fact_preserve"]


def test_fact_preserve_ignores_the_annex_label_digits_in_a_law_annex_question():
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
    su = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots[0]
    ctx = U.check_ctx(p, None, set(), {})
    q = "도로교통법 시행규칙 별표 24 운전면허 기능시험 기준에서 출발지시 후 출발선에서 몇 초 이내 출발하지 못하면 실격입니까?"
    failed, _ = _failed(ctx, su, q)
    assert "qg.fact_preserve" not in failed, failed
    assert "별표 24" not in U.mask_names(su, q) and "도로교통법 시행규칙" not in U.mask_names(su, q)


# ───────────────────────────── ③ 기록만 — 주제 이름 없음 · 질문-답 종류 ─────────────────────────────


def test_topic_name_missing_is_recorded_not_failed_and_the_law_name_part_still_fails():
    c1, c2, c3 = V33._topic_chunks()
    su = V33._su_for(c3, "경찰관은 피해자를")
    ctx = _ctx()
    failed, info = _failed(ctx, su, "피해자를 조사하는 경우에는 무엇을 하여야 합니까?")
    assert "qg.key_named" not in failed, failed  # 판 3.3 은 이것으로 탈락시켰음
    rec = info["recorded"]
    assert [r["rule"] for r in rec] == ["topic_name_missing"] and "신뢰관계자 동석" in rec[0][
        "detail"
    ]
    ch, _f, _i = U.text_checks(ctx, su, "피해자를 조사하는 경우에는 무엇을 하여야 합니까?")
    assert ch["qg.key_named"] == "pass"
    # 음성 대조 — 이름을 부르면 기록도 없음
    _failed_ok, info_ok = _failed(
        ctx, su, "신뢰관계자 동석 조사에서 피해자를 조사하는 경우에는 무엇을 하여야 합니까?"
    )
    assert info_ok["recorded"] == []
    # 법령 이름 요구는 그대로 탈락
    st, why = U.key_named_check(
        _law_su_for_key_named(), "출발지시 후 출발선에서 몇 초 이내 출발하지 못하면 실격입니까?"
    )
    assert st == "fail" and "법령 이름" in why


def _law_su_for_key_named():
    row = T.chunk_row(
        "law:1:annex:별표:0024",
        1,
        ("## 표\n\n출발지시 후 출발선에서 30초 이내 출발하지 못한 경우 실격으로 한다.\n\n" * 6),
        source="law",
        stratum="law",
        kind="law_annex",
        src={
            "법령명_한글": "도로교통법 시행규칙",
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
    return next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots[0]


def test_answer_kind_mismatch_is_recorded_not_failed():
    body = "교차 윗몸일으키기에서 측정회수는 1분 동안 실시한 횟수를 말한다."
    c = _head_chunk("교차 윗몸일으키기", body=body)
    s0 = c.text.index("측정회수")
    e0 = c.text.index(".", s0) + 1
    slot = K.Slot(c.id, c.doc_id, "value_question", "subject", s0, s0 + 4, s0 - 10, e0, 0)
    su = U.SlotUnit(slot, c)
    q = "교차 윗몸일으키기에서 상체를 일으킨 다음 다시 누운 자세로 돌아가게 해야 하는 것은 무엇입니까?"
    failed, info = _failed(_ctx(), su, q)
    assert "qg.answer_not_in_question" not in failed, failed
    assert any(r["rule"] == "answer_kind" and "측정값" in r["detail"] for r in info["recorded"])
    # 음성 대조 — 정답이 질문에 그대로 있는 노출은 여전히 탈락
    q2 = "교차 윗몸일으키기에서 측정회수는 무엇입니까?"
    failed2, _ = _failed(_ctx(), su, q2)
    assert "qg.answer_not_in_question" in failed2
    # 질문이 값을 물으면 기록도 없음
    q3 = "교차 윗몸일으키기에서 1분 동안 실시한 횟수를 부르는 말은 무엇입니까?"
    _f3, info3 = _failed(_ctx(), su, q3)
    assert not [r for r in info3["recorded"] if r["rule"] == "answer_kind"]
    # 피드백은 더 이상 「측정값의 이름」 전용 문구를 쓰지 않음(탈락 이유가 아님)
    msg = FB.explain(
        "qg.answer_not_in_question", "정답 '측정회수' 은 측정값의 이름인데", text=q, span="측정회수"
    )
    assert msg and "측정값" not in msg[0]


# ───────────────────────────── ③ 기록만 — 판례 사건 수치 바꿈 · 일반 역할어 정답 ─────────────────────────────


def _tf_slots(text: str, stratum: str):
    pool = K.build_doc_pool([("d1", text, stratum)])
    slots, st = K.assign_slots(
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
    return slots, st


def test_case_number_swap_slot_stands_and_is_recorded_after_a_case_citation():
    t = V33.CASE_MANUAL.format(cite=V33.CITE)
    slots, st = _tf_slots(t, "manual")
    nine = [s for s in slots if t[s.start : s.end] == "9세"]
    assert nine and nine[0].extra.get("recorded") == ["case_value_swap"], (
        slots
    )  # 판 3.3 은 이 자리를 막았음
    assert st["recorded"].get("case_value_swap", 0) >= 1
    # 음성 대조 — 인용이 없으면 기록도 없음
    t2 = V33.CASE_MANUAL.format(cite="")
    slots2, st2 = _tf_slots(t2, "manual")
    assert [s for s in slots2 if t2[s.start : s.end] == "9세"]
    assert not st2["recorded"].get("case_value_swap")
    assert all(not s.extra.get("recorded") for s in slots2)


def test_verify_item_no_longer_rejects_a_case_number_swap_and_has_no_stratum_argument():
    t = V33.CASE_MANUAL.format(cite=V33.CITE)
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
    assert not any("판례 사건 문장의 수치" in p for p in K.verify_item(t, **kw))
    with pytest.raises(TypeError):
        K.verify_item(t, stratum="manual", **kw)


def test_precedent_truefalse_may_use_number_slots_again_but_records_them():
    slots, st = _tf_slots(T.PREC_TEXT, "precedent")
    tf = [s for s in slots if s.form == "truefalse"]
    assert tf, slots
    nums = [s for s in tf if s.kind == "number"]
    assert nums and all(s.extra.get("recorded") == ["case_value_swap"] for s in nums)
    assert st["recorded"].get("case_value_swap") == len(nums)


def test_generic_role_answer_candidate_stands_with_a_recorded_count():
    t = "경찰관은 신고를 접수하면 즉시 현장에 출동하여야 한다. 경찰서장은 보고를 받으면 즉시 조치하여야 한다."
    rec: dict[str, int] = {}
    d: dict[str, int] = {}
    cs = K.extract_candidates(t, stratum="manual", drops=d, recorded=rec)
    subj = {t[c.start : c.end] for c in cs if c.kind == "subject"}
    assert {"경찰관", "경찰서장"} <= subj
    assert rec == {"generic_role_answer": 1} and "generic_role_answer" not in d
    # 음성 대조 — 옛 판 2.6 규칙(법령 밖 갈래의 일반 역할어 거름)을 흉내 내면 경찰관 후보가 사라짐(규칙이 하던 일)
    assert K.generic_role_recorded("subject", "경찰관", "manual")
    assert not K.generic_role_recorded("subject", "경찰관", "law")
    assert not K.generic_role_recorded("number", "경찰관", "manual")


# ───────────────────────────── ④ 삭제 — 후보 수 불변 ─────────────────────────────


def test_deleted_rules_are_gone_and_their_sentences_are_still_caught_by_case_fact():
    for name in ("_TIMEISH", "_MONEY", "_CASE_PARTY", "_CASE_ACTOR"):
        assert not hasattr(K, name), name
    cases = [
        ("근로자 대표 박○○는 2014. 07. 24 근무를 시작하였다.", "manual"),
        ("원고가 청구한 하도급 보수는 공사내역금의 일부인 8,525,000원이다.", "precedent"),
        ("원심이 원고의 청구를 배척한 것은 정당하다.", "precedent"),
    ]
    for sent, stratum in cases:
        d: dict[str, int] = {}
        got = K.extract_candidates(sent, stratum=stratum, drops=d)
        assert not got, (sent, got)
        assert (
            d.get("sentence:case_fact:case_party", 0)
            + d.get("sentence:case_fact:case_reference", 0)
            >= 1
        ), (sent, d)
        assert not any(k.startswith(("anonymized", "case_amount", "conclusion:")) for k in d), d


# ───────────────────────────── ⑤ 통합 ─────────────────────────────


def test_doc_number_is_one_drop_reason_for_sentence_and_value_level():
    d1: dict[str, int] = {}
    K.extract_candidates(
        "수사기획과-666 호 문건으로 시행한다. 긴급한 경우에는 10일 이내에 조치하여야 한다.",
        stratum="manual",
        drops=d1,
    )
    d2: dict[str, int] = {}
    K.extract_candidates("수사기획과-666 문서로 시행한다는 내용이다.", stratum="manual", drops=d2)
    assert d1.get("doc_number") == 1 and d2.get("doc_number", 0) >= 1, (d1, d2)
    for d in (d1, d2):
        assert "sentence:doc_number" not in d and "number:doc_number" not in d


@pytest.mark.parametrize(
    "sentence,stratum,section,group",
    [
        ("원심은 소외 1이 건물을 인도받았다고 인정하였다.", "precedent", "reason", "case_party"),
        ("연구참여자 A 는 면담에서 불안을 호소하였다.", "kci", None, "case_party"),
        ("이 사건 계약은 2018. 3. 5. 체결되었다.", "precedent", "reason", "case_reference"),
        ("원고는 임대차계약을 체결하였다.", "precedent", "fact", "case_reference"),
        (
            "증거에 의하면 임차인이 차임을 연체한 사실이 인정된다.",
            "precedent",
            "reason",
            "case_reference",
        ),
        (
            "임차인은 2019년 5월부터 6개월 동안 차임을 연체하였다.",
            "precedent",
            "reason",
            "case_event",
        ),
        ("통상 근무일수·시간: 1주당 5일", "precedent", "reason", "not_a_statement"),
    ],
)
def test_case_fact_reasons_are_four_groups(sentence, stratum, section, group):
    assert K.case_fact_reason(sentence, stratum, section) == group
    assert group in {"case_party", "case_reference", "case_event", "not_a_statement"}


NOISE_FAMILIES = {
    "citation": [
        ("가난은 범죄의 원인이다(김OO, 1999: 163).", "163"),
        ("정보를 신뢰하기도 한다(Ruva, 2010). 특히 판단이", "2010"),
        ("대법원 1994. 9. 27. 선고 94도1905 판결(공1994하, 2912)", "1994"),
    ],
    "code": [
        ("버스전용차선(504) 표시의 설치 예시도이다", "504"),
        ("전화번호 02-3150-1505 로 연락한다", "3150"),
        ("식별번호 [0026] 라고 기재하고 있는바", "0026"),
        ("< ’21년 주요성과 >", "21"),
    ],
    "doc_number": [("수사기획과-666 문서로 시행", "666")],
}


@pytest.mark.parametrize("family", sorted(NOISE_FAMILIES))
def test_number_noise_reasons_are_merged_into_few_families(family):
    for text, needle in NOISE_FAMILIES[family]:
        s = text.index(needle)
        assert K.number_noise(text, s, s + len(needle), K._citation_spans(text)) == family, needle


def test_number_noise_amendment_marker_rule_is_deleted():
    t = "<112>부터 <382>까지 생략 한다는 내용이다"
    s = t.index("112")
    assert (
        K.number_noise(t, s, s + 3) is None
    )  # 판 3.2 부터 개정 문안은 문장째 거르므로 0발동이라 삭제


def test_answer_phrase_problem_is_one_reason_for_fragments_and_non_noun_phrases():
    assert K.answer_phrase_problem("우선 헌법상의 한계", "subject") == "connective_or_adverb_head"
    assert K.answer_phrase_problem("대통령령으로 정하는 사람", "definition") == "adverbial_particle"
    assert K.answer_phrase_problem("신뢰관계자라 함", "subject") == "tail"
    assert K.answer_phrase_problem("아직까지 전동킥보드", "subject") == "connective_or_adverb_head"
    # 음성 대조 — 온전한 명사구·값은 통과, 결론은 끝말 검사만
    assert K.answer_phrase_problem("경찰서장", "subject") is None
    assert K.answer_phrase_problem("3년 이하", "number") is None
    assert K.answer_phrase_problem("증거능력을 인정할 수 없다", "conclusion") is None
    t = "신뢰관계자라 함은 피해자의 배우자, 직계친족, 가족, 동거인을 포함하여 피해자의 안정에 도움을 줄 수 있는 사람을 말한다.\n"
    d: dict[str, int] = {}
    K.extract_candidates(t, stratum="textbook", drops=d)
    assert d.get("answer_phrase:tail", 0) >= 1 and not any(
        k.startswith("fragment_answer") for k in d
    )


def test_date_reasons_are_merged_procedural_into_case_date_and_partial_into_event_date():
    r = K.low_value_reason
    assert r("number", "2018. 4. 19", "변론종결일은 2018. 4. 19이다.", "precedent") == "case_date"
    assert r("number", "2022. 4. 28", "이 논문의 심사일자는 2022. 4. 28이다.", "kci") == "case_date"
    assert (
        r("number", "2015", "甲은 2015. 7.경까지 접대를 하였다.", "manual", ". 7.경까지")
        == "event_date"
    )
    # 음성 대조 — 법령의 연도·일반 값은 막지 않음
    assert r("number", "3년", "징역 3년을 선고한다.", "precedent") is None


def test_unresolved_references_is_one_call_for_context_phrase_and_deixis():
    both = "이 글에 따르면 동법 제3조는 무엇을 정합니까?"
    got = dict(K.unresolved_references(both))
    assert got.get("context") == "이 글에 따르면" and "동법" in got.get("deixis", "")
    assert K.unresolved_references("경찰관 직무집행법 제3조는 무엇을 정합니까?") == []
    assert [k for k, _v in K.unresolved_references("이 글에 따르면 신고는 몇 일 이내입니까?")] == [
        "context"
    ]
    # 두 검사 이름은 그대로(선언된 id) — 같은 호출 결과로 둘 다 올림
    su = _manual_su(
        "민원 처리", "경찰관은 민원을 접수하면 즉시 담당자에게 전달하여야 한다.", "경찰관은"
    )
    failed, _ = _failed(_ctx(), su, both)
    assert "qg.no_context_attribution" in failed and "qg.self_contained" in failed, failed
    ok, _ = _failed(
        _ctx(),
        su,
        "민원 처리에서 민원을 접수하면 즉시 담당자에게 전달하여야 하는 사람은 누구입니까?",
    )
    assert "qg.no_context_attribution" not in ok and "qg.self_contained" not in ok


# ───────────────────────────── ⑥ 서지 질문 패턴 오탐 고침 ─────────────────────────────


@pytest.mark.parametrize(
    "q",
    [
        "심의회가 지급결정일부터 14일 이내에 지급하여야 하는 금액은 얼마입니까?",
        "소속 심의회부 결정일로부터 몇 일 이내에 이의를 신청할 수 있습니까?",
        "미군이 발행하는 신분증을 가진 사람은 누구입니까?",
        "회사가 채권을 발행하여 모집한 금액은 얼마입니까?",
    ],
)
def test_metadata_question_ignores_conditional_decision_date_and_issuing_verb(q):
    assert K.metadata_question(q) is None, q


@pytest.mark.parametrize(
    "q,hit",
    [
        ("이 판결의 결정일은 언제입니까?", "결정일"),
        ("해당 심의 결정일이 며칠입니까?", "결정일"),
        ("이 보고서의 발행 연도는 언제입니까?", "발행"),
        ("이 책을 발행처는 어디입니까?", "발행"),
        ("2010년에 발행한 출판사는 어디입니까?", "발행"),
        ("이 법의 시행일은 언제입니까?", "시행일"),
        ("이 사건의 사건번호는 무엇입니까?", "사건번호"),
    ],
)
def test_metadata_question_still_catches_real_bibliographic_questions(q, hit):
    assert K.metadata_question(q) == hit or hit in (K.metadata_question(q) or ""), q


# ───────────────────────────── 기록 칸 · 측정 · 종단 ─────────────────────────────


def test_rules_recorded_measure_shape_counts_zeros_as_zero_and_separates_stages():
    m = FM.rules_recorded(
        [{"generic_role_answer": 2}, {"case_value_swap": 1}, {}],
        [["answer_kind"], ["topic_name_missing", "case_value_swap"], [], []],
    )
    assert m["candidate"] == {"generic_role_answer": 2}
    assert m["slot"] == {
        "case_value_swap": 1
    }  # 자리 단계는 계획에서만 셈(C1 쪽에 같은 이름이 와도 이중으로 안 셈)
    assert m["c1"] == {"answer_kind": 1, "topic_name_missing": 1} and m["slots_seen"] == 4
    z = FM.rules_recorded([], [])
    assert z["candidate"] == {"generic_role_answer": 0} and z["c1"] == {
        "answer_kind": 0,
        "topic_name_missing": 0,
    }


def test_e2e_recorded_rules_reach_records_and_measure_and_postcheck_passes(tmp_path):
    row = T.chunk_row(
        "man-case",
        1,
        V33.CASE_MANUAL.format(cite=V33.CITE) * 2,
        source="police_manual_md",
        stratum="manual",
        kind="manual",
    )
    out, rc, _st, log, _ = TG.go(
        tmp_path,
        rows=[row],
        forms={"manual": ["truefalse"]},
        forms_per_span=1,
        max_items_per_chunk=4,
    )
    assert rc == 0, log
    assert TG.postcheck_all(out) == ([], [])
    m = TG.measures(out)["qagen.rules_recorded"]
    assert m["slot"]["case_value_swap"] >= 1 and set(m["c1"]) == {
        "answer_kind",
        "topic_name_missing",
    }
    recs = TG.items_of(out)
    marked = [r for r in recs if r["meta"]["gen"].get("recorded")]
    assert marked and all(r["meta"]["gen"]["recorded"] == ["case_value_swap"] for r in marked), [
        r["meta"]["gen"].get("recorded") for r in recs
    ]
    # 음성 대조 — 인용이 없는 같은 글은 기록이 없고 칸도 없음
    row2 = T.chunk_row(
        "man-case2",
        1,
        V33.CASE_MANUAL.format(cite="") * 2,
        source="police_manual_md",
        stratum="manual",
        kind="manual",
    )
    out2, rc2, _s2, log2, _ = TG.go(
        tmp_path / "b",
        rows=[row2],
        forms={"manual": ["truefalse"]},
        forms_per_span=1,
        max_items_per_chunk=4,
    )
    assert rc2 == 0, log2
    assert TG.measures(out2)["qagen.rules_recorded"]["slot"]["case_value_swap"] == 0
    assert not [r for r in TG.items_of(out2) if "recorded" in r["meta"]["gen"]]


# ───────────────────────────── 감사 판 11 재생(이 장비에서만) ─────────────────────────────


def _rd(name):
    return {json.loads(x)["id"]: json.loads(x) for x in (AUDIT11 / name).open(encoding="utf-8")}


@pytest.mark.skipif(
    not (AUDIT11 / "sheet.jsonl").exists(), reason="감사 판 11 시트가 이 장비에 없음"
)
def test_audit11_replay_q021_blocked_q017_q031_detected_but_recorded_only_q002_back_to_32():
    sheet, key = _rd("sheet.jsonl"), _rd("key.jsonl")
    # Q021 — 문장 머리 조각이 바꿔 넣는 이름: 명사구 규칙(남김)이 거름
    assert K.name_phrase_problem("우선 헌법상의 한계")
    assert "우선 헌법상의 한계" in sheet["Q021"]["question"]
    # Q017 — 판례 사건 인용 문장의 수치 바꿈: 알아보되(기록) 막지는 않음
    t17 = sheet["Q017"]["chunk_text"]
    s17, _e17 = (int(x) for x in key["Q017"]["unit_key"].split("@")[1].split("-"))
    sent = next((a, b) for a, b in K.sentence_spans(t17) if a <= s17 < b)
    assert K.case_value_swap_blocked("number", t17, sent[0], sent[1], "manual") == "case_fact_value"
    # Q031 — 질문과 정답 종류 불일치: 알아보되 기록만
    assert K.answer_kind_problem(
        sheet["Q031"]["question"], sheet["Q031"]["answer"], "subject", "value_question"
    )
    # Q002 — 「또는」 갈래는 판 3.2 동작으로 돌아감(예·아니오 둘 다 만듦)
    t2 = sheet["Q002"]["chunk_text"]
    s2, e2 = (int(x) for x in key["Q002"]["unit_key"].split("@")[1].split("~")[0].split("-"))
    a, b = next((a, b) for a, b in K.sentence_spans(t2) if a <= s2 < b)
    sp = K.compare_spec(t2[a:b], s2 - a, e2 - a)
    assert sp and "or_cond" not in sp and not hasattr(K, "or_condition")
