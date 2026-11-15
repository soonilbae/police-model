# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 환경 설정 뒤에 지역 import 를 씀
"""qagen 판 2.8 「판례 사실 제외·거짓 값 타당성」 시험 — 순수 함수·파일만(메인 .venv·gen-agent 어느 쪽에서도 돎).

독립 감사 판 5(감사자 둘, 판정 통과 문답의 60~69% 결함) — ① 개별 사건의 사실(피고인·망인·소외 N·사례·연구 참여자·연습문제)을 지식처럼 묻는 문항
② 그럴듯하지 않은 거짓 값(뒤집힌 범위·모순·뜻이 같은 경계어 바꿈·겹치는 범주·알려진 사건보다 이른 연도) ③ 조각 정답·답이 둘로 갈리는 질문 ④ 풀리지 않은 「다음 각 목」·「이 중에서」.
거름마다 음성 대조(거름을 끄면 결함이 돌아옴)와 양성 대조(지식 문장은 안 막힘)를 붙였다. 예문은 지어낸 것이다."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import qagen_testlib as T
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from test_cross_judge import _text_checks
from test_pure import manual_row, plans_for, qp

AUDIT5 = Path("/DATA/police-model/work/p3-baseline/audit5")

# 지어낸 판례 — 판시사항·판결요지(법리) · 이유(사실 적용과 법리가 섞임)
PREC5 = (
    "# 임대차보증금반환 [2020다00000]\n\n"
    "## 판시사항\n\n"
    "임대인의 보증금 반환의무와 임차인의 목적물 반환의무가 동시이행 관계에 있는지 여부\n\n"
    "## 판결요지\n\n"
    "임대인은 임대차가 끝난 날부터 30일 이내에 임차인에게 보증금을 반환하여야 하고, 이는 임차인의 목적물 반환의무와 동시이행의 관계에 있다.\n\n"
    "임차인이 차임을 3개월 이상 연체한 경우에 임대인은 계약을 해지할 수 있다.\n\n"
    "## 전문\n\n### 원고, 피상고인\n\n원고\n\n### 이유\n\n"
    "원고는 2018. 3. 5. 피고와 이 사건 건물에 관하여 보증금 3,000만 원의 임대차계약을 체결하였다.\n\n"
    "임차인은 2019년 5월부터 6개월 동안 차임을 연체하였다.\n\n"
    "소외 1이 건물을 7일 동안 점유한 사실은 증거에 의하여 인정된다.\n\n"
    "임차인의 차임 지급 의무는 목적물을 사용·수익하게 할 임대인의 의무와 대응하는 관계에 있으므로, 연체 기간이 2기에 달하면 해지할 수 있다.\n\n"
    "그러므로 상고를 기각하고 상고비용은 원고가 부담한다.\n"
)


def cands(text: str, stratum: str = "") -> set[str]:
    return {c.span(text) for c in K.extract_candidates(text, stratum=stratum)}


def drops_of(text: str, stratum: str) -> dict[str, int]:
    d: dict[str, int] = {}
    K.extract_candidates(text, stratum=stratum, drops=d)
    return d


# ───────────────────────────── 판례 구간 ─────────────────────────────


def test_precedent_sections_split_principle_fact_and_reason():
    secs = K.precedent_sections(PREC5)
    kinds = [k for _s, _e, k in secs]
    assert "principle" in kinds and "fact" in kinds and "reason" in kinds
    at = PREC5.index("30일 이내")
    assert K.section_at(secs, at) == "principle"
    assert K.section_at(secs, PREC5.index("보증금 3,000만 원")) == "reason"
    assert K.section_at(secs, PREC5.index("원고\n\n### 이유")) == "fact"
    # 머리글 없이 시작하는 조각(이유 중간)은 reason
    assert [k for *_x, k in K.precedent_sections("문장이다.\n다음 문장이다.\n")] == ["reason"]
    # 번호 줄이 머리글 구실(서술어로 안 끝나는 짧은 줄)
    t = "1. 사실관계\n\n사실이 있었다.\n\n2. 관련 법리\n\n법리가 있다.\n"
    ks = {t[s:e].strip().split("\n")[0]: k for s, e, k in K.precedent_sections(t)}
    assert ks["1. 사실관계"] == "fact" and ks["2. 관련 법리"] == "principle"


def test_precedent_candidates_only_from_legal_principle_sentences():
    got = cands(PREC5, "precedent")
    assert "30일 이내" in got and "3개월 이상" in got, got  # 판결요지의 법리 수치
    # 사실관계·원심 사실 인정·사건 처리 결과의 값은 후보가 아님
    for bad in ("3,000만 원", "6개월", "2018. 3. 5", "7일", "2기"):
        assert bad not in got, (bad, got)
    d = drops_of(PREC5, "precedent")
    assert d.get("sentence:case_fact:case_party", 0) >= 1  # 소외 1
    assert d.get("sentence:case_fact:case_reference", 0) >= 1  # 이 사건
    assert (
        d.get("sentence:case_fact:case_event", 0) >= 1
    )  # 2019년 5월부터 …(판 3.4: 사건 사실 거름 이유는 네 묶음)


def test_precedent_principle_filter_negative_control(monkeypatch):
    monkeypatch.setattr(K, "case_fact_reason", lambda *a, **k: None)
    got = cands(PREC5, "precedent")
    assert "6개월" in got or "7일" in got or "2기" in got, "거름을 끄면 사실 문장의 값이 돌아옴"


@pytest.mark.parametrize(
    "sentence,stratum,section,reason",
    [
        ("원심은 소외 1이 건물을 인도받았다고 인정하였다.", "precedent", "reason", "case_party"),
        ("이 사건 계약은 2018. 3. 5. 체결되었다.", "precedent", "reason", "case_reference"),
        ("망인의 통상 근무일수는 1주당 5일이다.", "precedent", "reason", "case_party"),
        (
            "피고인은 피해자를 기망하여 합계 98,625,000원을 송금 받았다.",
            "precedent",
            "reason",
            "case_party",
        ),
        (
            "임차인은 2019년 5월부터 6개월 동안 차임을 연체하였다.",
            "precedent",
            "reason",
            "case_event",
        ),
        (
            "증거에 의하면 임차인이 차임을 연체한 사실이 인정된다.",
            "precedent",
            "reason",
            "case_reference",
        ),
        (
            "고용노동부장관은 수급권을 인정할 수 없다고 주장한다.",
            "precedent",
            "reason",
            "case_reference",
        ),
        ("피고인이 당시 현장에 있었다.", "precedent", "reason", "case_party"),
        ("원고는 임대차계약을 체결하였다.", "precedent", "fact", "case_reference"),
        (
            "술에 취한 무상동승자에게 10%의 과실상계를 인정한 사례",
            "precedent",
            "principle",
            "case_reference",
        ),
        ("통상 근무일수·시간: 1주당 5일", "precedent", "reason", "not_a_statement"),
        # 판례 밖 갈래
        (
            "피의자는 2021. 6. 1. ○○구 00동에서 현금카드를 건네받았다.",
            "textbook",
            None,
            "case_party",
        ),
        ("이재○는 우미○를 만나 감금하였다.", "manual", None, "case_party"),
        ("피고인이 자동차를 후진하여 운전하다가 갑을 역과하였다.", "textbook", None, "case_party"),
        ("연구참여자 A 는 면담에서 불안을 호소하였다.", "kci", None, "case_party"),
        (
            "사고 후 피해자가 병원에 가지 않겠다고 하여 이송하지 못하였다.",
            "manual",
            None,
            "case_party",
        ),
    ],
)
def test_case_fact_reason_flags_individual_case_sentences(sentence, stratum, section, reason):
    assert K.case_fact_reason(sentence, stratum, section) == reason


@pytest.mark.parametrize(
    "sentence,stratum,section",
    [
        # 법리·일반 지식은 통과
        (
            "임차인이 차임을 3개월 이상 연체한 경우에 임대인은 계약을 해지할 수 있다.",
            "precedent",
            "reason",
        ),
        ("점유자는 소유의 의사로 점유하는 것으로 추정된다.", "precedent", "principle"),
        (
            "정당방위가 인정되려면 침해행위가 현재 존재하여야 한다(대법원 2008. 11. 20. 선고 2007도1234 판결 참조).",
            "precedent",
            "reason",
        ),
        (
            "구 특허법(2001. 2. 3. 법률 제6411호로 개정되기 전의 것) 제140조는 요지변경을 허용하지 않는다.",
            "precedent",
            "principle",
        ),
        # 법령·행정규칙은 해당 없음 — 「피고인」「원고」가 규정에 나옴
        ("피고인은 법원의 허가를 받아 공판정에서 퇴정할 수 있다.", "law", None),
        ("원고는 소장을 법원에 제출하여야 한다.", "law", None),
        # 판례 밖 갈래의 일반 절차 서술은 통과(역할어만 있고 과거 서술·날짜·금액이 없음)
        ("피의자는 변호인의 조력을 받을 권리가 있다.", "manual", None),
        ("원고는 소장을 제출하여야 하며 피고는 답변서를 제출한다.", "textbook", None),
        ("사법경찰관은 피해자에게 신변보호 조치를 안내하여야 한다.", "manual", None),
    ],
)
def test_case_fact_reason_keeps_general_knowledge(sentence, stratum, section):
    assert K.case_fact_reason(sentence, stratum, section) is None


def test_case_fact_filter_applies_to_other_strata_with_negative_control(monkeypatch):
    text = (
        "# 사례\n\n"
        "피의자는 2021. 6. 1. ○○구 00동에서 망(亡) 000로부터 현금카드를 건네받아 보관하던 중 2주 동안 750,000원을 인출하여 소비하였다.\n\n"
        "사법경찰관은 구속영장을 신청한 날부터 48시간 이내에 피의자를 석방하여야 한다.\n"
    )
    got = cands(text, "textbook")
    assert "48시간 이내" in got and "2주" not in got and "750,000원" not in got, got
    monkeypatch.setattr(K, "case_fact_reason", lambda *a, **k: None)
    off = cands(text, "textbook")
    assert "750,000원" in off or "2주" in off, "거름을 끄면 사례 문장의 값이 돌아옴"


def test_study_participant_and_worked_example_values_are_not_candidates(monkeypatch):
    study = "본 연구의 분석 대상 28,505건 중 395건이 처음 1개월 이내에 재발생한 것으로 나타났다.\n"
    assert not (cands(study, "kci") & {"28,505건", "395건"})
    drops = drops_of(study, "kci")
    assert drops.get("study_specific_value", 0) >= 1
    ex = "자동차의 움직인 거리 d 는 30m, 시간 t 는 2초, 처음속도는 18m/s 일 경우 가속도를 구하는 문제이다.\n"
    assert not cands(ex, "textbook")
    # 같은 문장이라도 법령은 영향 없음
    assert "30일 이내" in cands(
        "신고인은 접수한 날부터 30일 이내에 처리 결과를 통보받는다.\n", "law"
    )
    monkeypatch.setattr(K, "_STUDY_SPECIFIC", re.compile(r"(?!x)x"))
    monkeypatch.setattr(K, "_WORKED_EXAMPLE", re.compile(r"(?!x)x"))
    assert cands(study, "kci") or cands(ex, "textbook"), "거름을 끄면 값이 돌아옴"


def test_event_dates_are_not_answers_outside_law_but_stay_in_law():
    s = "금융감독원은 2025. 6. 23. 보도자료를 배포하였다."
    assert K.low_value_reason("number", "2025. 6. 23", s, "manual") == "event_date"
    assert (
        K.low_value_reason("number", "1990. 1. 23", "대법원은 1990. 1. 23. 선고하였다.", "textbook")
        == "event_date"
    )
    # 제목·인용 줄(서술어로 안 끝남)의 날짜
    assert (
        K.low_value_reason(
            "number", "2018. 10. 19", "2018. 10. 19. MBC 기술 유출 직원 구속", "manual"
        )
        == "event_date"
    )
    assert (
        K.low_value_reason(
            "number", "2015.02.11", "안전사고 발생 (교통기획과-811, 2015.02.11.)", "manual"
        )
        == "event_date"
    )
    assert K.low_value_reason("number", "2025. 6. 23", s, "law") is None
    # 서술 문장의 역사 날짜·연도만·기간은 이 규칙 밖(기존 결정 그대로)
    assert (
        K.low_value_reason(
            "number", "2018. 8. 23", "경찰청은 2018. 8. 23. 추진단을 설치하였다.", "textbook"
        )
        is None
    )
    assert K.low_value_reason("number", "3년", "징역 3년에 처한다.", "manual") is None
    # 끝의 각주 번호가 있어도 서술 문장(보수 확인: 감사 판 4 의 정상 문항 「1991. 5. 31. 제1조 제2항을 신설하여 …」을 새로 버리지 않음)
    long_s = "현행 국가보안법은 1991. 5. 31. 제1조 제2항을 신설하여 해석 적용의 한계를 규정하여 국민의 기본권이 부당하게 침해되지 않도록 선언하였다.85)"
    assert K.low_value_reason("number", "1991. 5. 31", long_s, "textbook") is None


def test_enumerated_and_bibliographic_values():
    assert (
        K.low_value_reason("number", "15년", "15년·18년·20년 시점의 결과를 본다.", "kci")
        == "number_enumeration"
    )
    assert (
        K.low_value_reason("number", "112", "신고는 112·119 로 한다.", "manual")
        == "number_enumeration"
    )
    assert (
        K.sentence_low_value("Prison education in Norway. Cogent Education, 6(1), 1628409.", "kci")
        == "bibliographic"
    )
    assert K.sentence_low_value("경찰관은 신고를 접수하면 즉시 출동한다.", "kci") is None
    t = "< ’21년 주요성과 >"
    i = t.index("21")
    assert K.number_noise(t, i, i + 3) == "code"  # 판 3.4: 줄임 연도·각주·전화번호는 한 이유
    t2 = "경찰청 경비과 - 2047(’19.3.22.) 개선대책"
    j = t2.index("2047")
    assert K.number_noise(t2, j, j + 4) == "doc_number"


# ───────────────────────────── 조각 정답 ─────────────────────────────


@pytest.mark.parametrize(
    "span,kind,why",
    [
        ("신뢰관계자라 함", "subject", "tail"),
        ("소매치기라", "subject", "tail"),
        ("소매치기라는", "subject", "tail"),
        ("아직 전동킥보드", "subject", "head"),
        ("다음의 각 사실", "subject", "head"),
        ("또한 차량", "subject", "head"),
    ],
)
def test_answer_fragment_rejects_particles_connectives_and_adverb_heads(span, kind, why):
    assert K.answer_fragment(span, kind) == why


@pytest.mark.parametrize(
    "span,kind",
    [
        ("신뢰관계자", "subject"),
        ("사법경찰관", "subject"),
        ("전동킥보드", "subject"),
        ("긴급체포", "definition"),
        ("인정할 수 없다", "conclusion"),  # 결론은 온전한 절
        ("지방인민위원회 전원회의", "subject"),
    ],
)
def test_answer_fragment_keeps_whole_phrases(span, kind):
    assert K.answer_fragment(span, kind) is None


def test_fragment_subject_is_not_extracted_and_negative_control(monkeypatch):
    t = "신뢰관계자라 함은 피해자의 배우자, 직계친족, 가족, 동거인을 포함하여 피해자의 안정에 도움을 줄 수 있는 사람을 말한다.\n"
    assert "신뢰관계자라 함" not in cands(t, "textbook")
    assert drops_of(t, "textbook").get("answer_phrase:tail", 0) >= 1  # 판 3.4: 조각 이름 한 이유
    monkeypatch.setattr(K, "answer_fragment", lambda *a, **k: None)
    assert "신뢰관계자라 함" in cands(t, "textbook"), "거름을 끄면 조각 정답이 돌아옴"


def test_definition_by_list_is_not_a_candidate():
    t = "사회복지사업이란 다음 각 목의 법률에 따른 보호·선도 또는 복지에 관한 사업을 말한다.\n"
    assert not cands(t, "manual")
    assert drops_of(t, "manual").get("definition_by_list", 0) >= 1


# ───────────────────────────── 답이 둘로 갈리는 값 ─────────────────────────────

AMB = (
    "상설중대는 분기별 1백만원, 기타 소단위부대는 분기별 500,000원 또는 200,000원을 지급한다. "
    "신고 접수 및 출동 지시는 112 상황실과 119 상황실이 각각 한다.\n"
)


def test_ambiguous_values_coordinated_and_bare_codes():
    cs = K.extract_candidates(AMB, stratum="manual")
    amb = K.ambiguous_values(AMB, cs)
    spans = {AMB[s:e] for s, e in amb}
    assert {"112", "119"} <= spans
    assert "1백만원" not in spans
    # D2-0464 추가 — 「500,000원 또는 200,000원」은 한 값 묶음(value_set)으로 합쳐져 한쪽만 정답이 되지 않음
    sets = [AMB[c.start : c.end] for c in cs if c.kind == "value_set"]
    assert "500,000원 또는 200,000원" in sets, sets
    assert not {"500,000원", "200,000원"} & {AMB[c.start : c.end] for c in cs if c.kind == "number"}


def test_middle_dot_enumerated_values_are_dropped_at_candidate_stage():
    t = "기타 소단위부대는 분기별 500,000원·200,000원을 지급한다.\n"
    assert not [c for c in K.extract_candidates(t, stratum="manual") if c.kind == "number"]
    assert drops_of(t, "manual").get("number_enumeration", 0) >= 2


def test_assign_slots_records_ambiguous_values_instead_of_dropping_them_and_completes_value_sets():
    """D2-0464 ① — 답이 둘로 갈리는 값은 더 이상 후보에서 빼지 않고 기록만(slot.extra). 나열 값은 한 정답(value_set)으로 묶임(한쪽만 정답이 되지 않음)."""
    pool = K.build_doc_pool([("d", AMB, "manual")])
    sl, st = K.assign_slots(
        "c", "d", AMB, stratum="manual", forms=["value_question"], seed=0, max_items=6, pool=pool
    )
    got = {AMB[s.start : s.end]: s for s in sl}
    assert not {"500,000원", "200,000원"} & set(got), "나열의 한쪽만 정답이 되면 안 됨"
    cs = K.extract_candidates(AMB, stratum="manual")
    assert [
        c
        for c in cs
        if c.kind == "value_set" and AMB[c.start : c.end] == "500,000원 또는 200,000원"
    ]
    codes = {k: v for k, v in got.items() if k in ("112", "119")}
    assert codes and all(v.extra.get("ambiguous_value") for v in codes.values()), (
        "갈리는 맨숫자는 거르지 않고 표시만"
    )
    assert st["ambiguous"] >= 2


# ───────────────────────────── 거짓 값 타당성 ─────────────────────────────


def _n(alts: list[str]) -> set[int]:
    return {int(re.match(r"\d+", a).group(0)) for a in alts}


def test_reversed_range_is_never_produced(monkeypatch):
    s = "약 60~70%정도는 국고에서 지원되고 나머지는 모금으로 충당한다."
    at = s.index("70%")
    on = K.alt_numbers("70%", sentence=s, at=at)
    assert on and all(n > 60 for n in _n(on)), on
    assert K.alt_inconsistent("70%", "35%", s, at) == "range_reversed(35%)"
    # 앞 수 쪽을 바꿀 때도(60 → 80 이면 80~70)
    at0 = s.index("60~")
    assert (
        all(n < 70 for n in _n(K.alt_numbers("60", sentence=s, at=at0)))
        or K.alt_numbers("60", sentence=s, at=at0) == []
    )
    # 구절 자신이 범위인 꼴
    assert K.alt_inconsistent("60~70%", "120~70%", "60~70%를 지원한다.", 0) is not None
    monkeypatch.setattr(K, "alt_inconsistent", lambda *a, **k: None)
    off = K.alt_numbers("70%", sentence=s, at=at)
    assert any(n <= 60 for n in _n(off)), "거름을 끄면 뒤집힌 범위가 돌아옴"


def test_ratio_pair_and_partition_counts_are_not_swapped(monkeypatch):
    bp = "2018. 5. 21.자 건강검진 결과 혈압은 138/94mmHg였다."
    at = bp.index("138")
    assert K.slot_swap_blocked("138/94mmHg", bp, at) == "ratio_pair"
    assert K.alt_numbers("138/94mmHg", sentence=bp, at=at) == []
    part = "영상녹화물 2개를 제작하고, 그 중 하나는 봉인하여 보관하고, 나머지 하나는 수사기록에 편철한다."
    at2 = part.index("2개")
    assert K.slot_swap_blocked("2개", part, at2) == "partition_count"
    assert K.alt_numbers("2개", sentence=part, at=at2) == []
    # 양성 대조: 나눈 개수가 없는 문장의 개수는 바꿀 수 있음
    assert K.alt_numbers("2개", sentence="영상녹화물 2개를 제작한다.", at=6)
    monkeypatch.setattr(K, "slot_swap_blocked", lambda *a, **k: None)
    assert K.alt_numbers("2개", sentence=part, at=at2), "거름을 끄면 나눈 개수의 값이 돌아옴"


def test_whole_part_order_and_equal_other_value():
    s = "신청인 10명 중 3명이 출석하였다."
    assert K.alt_inconsistent("10명", "2명", s, s.index("10명")) is not None  # 전체 < 부분
    assert K.alt_inconsistent("3명", "11명", s, s.index("3명")) is not None  # 부분 > 전체
    assert K.alt_inconsistent("10명", "20명", s, s.index("10명")) is None
    # 같은 문장의 다른 수와 같아지면 구분이 사라짐
    s2 = "신청은 30일 이내에 하고 처리는 60일 이내에 한다."
    assert K.alt_inconsistent("30일", "60일", s2, s2.index("30일")) == "equals_other_value(60일)"


def test_event_year_floor_and_short_year(monkeypatch):
    s = "코로나19 유행 시점(2020년)에 비해 종료 시점에 피해율이 증가하였다."
    at = s.index("2020")
    on = K.alt_numbers("2020년", sentence=s, at=at)
    assert on and all(n >= 2019 for n in _n(on)), on
    assert K.alt_inconsistent("2020년", "2010년", s, at) == "year_before_event(2010년)"
    monkeypatch.setattr(K, "_EVENT_YEAR_FLOOR", ())
    assert any(n < 2019 for n in _n(K.alt_numbers("2020년", sentence=s, at=at))), (
        "표를 비우면 돌아옴"
    )
    assert (
        K.year_sentence_guard("2021", "시행(’20.12월) 및 IPS 2021 개최") == "short_year_in_sentence"
    )
    assert K.year_sentence_guard("2021", "IPS 2021 개최") is None


def test_boundary_swaps_drop_near_equivalents_outside_law():
    # 이내 → 미만 은 어느 갈래에서도 뺌(경계 한 점 차이라 같은 뜻으로 읽힘)
    assert "1개월 미만" not in K.alt_values("1개월 이내", "boundary_pair")
    assert "1개월 미만" not in K.alt_values("1개월 이내", "boundary_pair", legal=False)
    assert "10일 초과" in K.alt_values("10일 이내", "boundary_pair", legal=False)
    # 법령 밖: 방향이 반대인 바꿈만 / 법령: 경계 한 점 차이(초과)도 규정의 내용
    out = K.alt_values("3년 이상", "boundary_pair", legal=False)
    assert "3년 미만" in out and "3년 초과" not in out
    assert "3년 초과" in K.alt_values("3년 이상", "boundary_pair", legal=True)
    assert "3년 이상" in K.alt_values("3년 미만", "boundary_pair", legal=False)
    assert "3년 이하" not in K.alt_values("3년 미만", "boundary_pair", legal=False)


def test_sibling_boundary_blocks_swaps_that_overlap_categories(monkeypatch):
    s = "19세 이상의 사람과 19세 미만의 사람은 분리하여 유치하여야 한다."
    at = s.index("19세 이상")
    out = K.alt_values("19세 이상", "boundary_pair", sentence=s, at=at, legal=True)
    assert not [a for a in out if a.endswith(("이하", "초과", "미만"))], out
    assert K.sibling_boundary("19세 이상", s, at)
    far = "19세 이상의 사람은 유치실에 둘 수 있다."
    assert not K.sibling_boundary("19세 이상", far, 0)
    assert "19세 미만" in K.alt_values("19세 이상", "boundary_pair", sentence=far, at=0, legal=True)
    monkeypatch.setattr(K, "sibling_boundary", lambda *a, **k: False)
    off = K.alt_values("19세 이상", "boundary_pair", sentence=s, at=at, legal=True)
    assert [a for a in off if a.endswith(("이하", "초과", "미만"))], (
        "거름을 끄면 겹치는 범주 바꿈이 돌아옴"
    )


def test_pick_alt_threads_position_and_legal_into_the_falsifier():
    s = "약 60~70%정도는 국고에서 지원된다."
    chunk = s
    at = s.index("70%")
    alt = K.pick_alt("70%", "number", "k", chunk_text=chunk, sentence=s, at=at, legal=False)
    assert alt is not None and int(re.match(r"\d+", alt).group(0)) > 60
    # 위치를 모르면 범위 검사를 못 함(옛 호출 모양 그대로 돌아감 — 호환)
    assert K.pick_alt("6시간", "number", "k", chunk_text="x") is not None


# ───────────────────────────── 질문·진술 글 검사 ─────────────────────────────


@pytest.mark.parametrize(
    "text,hit",
    [
        ("소외 1이 보험계약을 체결한 건수는 몇 건입니까?", "소외 1"),
        ("망인의 통상 근무일수는 1주당 며칠입니까?", "망인"),
        ("원고가 소유한 토지의 지분은 얼마입니까?", "원고"),
        ("이재○가 현금서비스를 받은 곳은 어디입니까?", "○"),
        ("갑이 역과한 사람은 누구입니까?", "갑"),
    ],
)
def test_individual_case_reference_flags_party_markers(text, hit):
    assert hit in (K.individual_case_reference(text) or "")


@pytest.mark.parametrize(
    "text",
    [
        "사법경찰관은 피해자에게 신변보호 조치를 안내하여야 합니까?",
        "피의자의 진술거부권은 누가 고지하여야 합니까?",
        "범죄피해자가 요청하면 형사절차 관련 정보를 제공할 수 있는 주체는 누구입니까?",
    ],
)
def test_individual_case_reference_keeps_general_questions(text):
    assert K.individual_case_reference(text) is None


@pytest.mark.parametrize(
    "text,name",
    [
        ("특히 이 중에서 요리, 컴퓨터, 운전 등의 자격증이 선호된다.", "이 중에서·이 가운데"),
        ("이 가운데 가장 큰 비중을 차지하는 것은 무엇입니까?", "이 가운데"),
    ],
)
def test_unresolved_deixis_flags_lists_and_partitives(text, name):
    assert name in (K.unresolved_deixis(text) or "")


@pytest.mark.parametrize(
    "text,hit",
    [
        ("다음 각 목의 법률에 따른 복지 사업을 무엇이라고 합니까?", "다음 각 목"),
        ("다음 각 호의 어느 하나에 해당하는 사람은 누구입니까?", "다음 각 호"),
    ],
)
def test_list_reference_flags_missing_lists(text, hit):
    assert K.list_reference(text) == hit
    assert K.list_reference("경찰관은 신분증을 제시하여야 하는 경우는 언제입니까?") is None


def test_unresolved_deixis_keeps_plain_questions():
    assert K.unresolved_deixis("이 중요한 규정을 정한 법령은 무엇입니까?") is None


def test_c1_self_contained_rejects_party_markers_outside_law_only():
    p = qp(forms={"manual": ["value_question"]}, max_items_per_chunk=3)
    pl, _cs = plans_for(p, manual_row())
    su = next(iter(pl.values())).slots[0]
    ok = f"현장 조치 매뉴얼에서 '{su.sentence.replace(su.span, '무엇', 1)}' 의 무엇은?"
    ch, f, _ = _text_checks(p, su, ok)
    assert ch["qg.self_contained"] == "pass"
    ch2, f2, _ = _text_checks(p, su, "소외 1이 신고한 " + ok)
    assert ch2["qg.self_contained"] == "fail" and any(
        "개별 사건의 인물" in x["detail"] for x in f2 if x["check"] == "qg.self_contained"
    )
    ch3, f3, _ = _text_checks(p, su, "다음 각 호의 어느 하나에 해당하는 경우 " + ok)
    assert ch3["qg.self_contained"] == "fail" and any(
        "다음 각 호·목" in x["detail"] for x in f3 if x["check"] == "qg.self_contained"
    )
    # 법령 갈래는 조문의 「각 호」가 조건 자체라 이 검사 밖 — 개별 사건 인물 검사도 마찬가지
    from test_tuning import _law_su

    pl, su_law = _law_su()
    law_ok = f"경찰관 직무집행법에서 '{su_law.sentence.replace(su_law.span, '무엇', 1)}' 의 무엇은?"
    chl, _fl, _ = _text_checks(
        pl, su_law, "원고가 다음 각 호의 어느 하나에 해당하는 경우 " + law_ok
    )
    assert chl["qg.self_contained"] == "pass"
    from pmodel_qagen import feedback as FB

    fb = FB.build_feedback(
        [{"check": "qg.self_contained", "detail": "개별 사건의 인물·표현 '소외 1'"}],
        text="소외 1이 신고한 건수는?",
        span="3건",
    )
    assert "개별 사건의 인물" in fb and "소외 1" in fb and "법리·일반 지식" in fb
    assert not re.search(r"\b(?:qg|c1|c2)\.", fb)


# ───────────────────────────── 객관식 보기 꼴 ─────────────────────────────


def test_distractors_keep_the_same_digit_count():
    text = "2019년 성과를 정리하였다. 2030년 목표를 세웠다. 21년 말에 마쳤다. 2024년에 시행한다.\n"
    cs = K.extract_candidates(text, stratum="manual")
    ans = next(c for c in cs if c.span(text).startswith("2024"))
    pool = K.build_doc_pool([("d", text, "manual")])
    d = K.distractors(ans, text, "d", pool, key="k", n=2)
    assert d is None or all(len(re.match(r"\d+", v).group(0)) == 4 for v in d), d


# ───────────────────────────── 버전·skill ─────────────────────────────


def test_qakit_version_and_skill_pins_for_case_facts():
    from pmodel_qagen import gencore as G
    from pmodel_qagen import units as U

    assert K.QAKIT_VERSION == "qk-10"
    judge = G.load_skill(U.SKILLS_DIR, "qj-base")
    assert judge.version >= 8
    for k in (
        "개별 사건의 사실",
        "소외 1",
        "다음 각 목",
        "이 중에서",
        "60~35%",
        "1개월 이내 → 1개월 미만",
    ):
        assert k in judge.body, k
    for name, v in (
        ("qj-src-precedent", 7),
        ("qj-src-kci", 7),  # 판 3.5 — 주제 이름 문단(절 제목은 출처 위치로)
        ("qj-src-manual", 7),
        ("qj-src-textbook", 6),
        ("qj-form-truefalse", 9),
        ("qj-form-value-question", 5),
        ("qj-form-span-question", 4),
        ("qg-src-precedent", 7),
        ("qg-base", 7),
    ):
        assert G.load_skill(U.SKILLS_DIR, name).version == v, name
    prec = G.load_skill(U.SKILLS_DIR, "qj-src-precedent").body
    assert "사실관계" in prec and "법리" in prec and "당사자의 **주장**" in prec


# ───────────────────────────── 감사 판 5 재생(이 장비에서만) ─────────────────────────────


def _replay_stratum(uid: str) -> str:
    if uid.startswith("law:"):
        return "law"
    if uid.startswith("admrul:"):
        return "admrule"
    if uid.startswith("prec:"):
        return "precedent"
    for name in ("manual", "textbook", "kci"):
        if f"/{name}/" in uid:
            return name
    return ""


def _replay5_rejects(prompt: str, uid: str) -> bool:
    chunk = re.search(r"<원문>\n(.*?)\n</원문>", prompt, re.S).group(1)
    cand = re.search(r"<후보>\n(.*?)\n</후보>", prompt, re.S).group(1)
    s, e = (int(x) for x in re.search(r"@(\d+)-(\d+)$", uid).groups())
    st = _replay_stratum(uid)
    cs = K.extract_candidates(chunk, stratum=st)
    hit = [c for c in cs if (c.start, c.end) == (s, e)]
    if not hit:
        return True
    c = hit[0]
    mt = re.search(r"^(질문|진술):\s*(.*)$", cand, re.M)
    text = mt.group(2).strip()
    sw = re.search(r"^바꾼 값:\s*(.*?)\s*→\s*(.*?)(?:\s*//|\s*$)", cand, re.M)
    if sw and "정답: 거짓" in cand:
        vals = K.alt_values(
            chunk[s:e],
            c.kind,
            sentence=chunk[c.sent_start : c.sent_end],
            at=c.start - c.sent_start,
            legal=st in ("law", "admrule"),
        )
        if K.norm1(sw.group(2)) not in {K.norm1(v) for v in vals}:
            return True
    elif (s, e) in K.ambiguous_values(chunk, cs):
        return True
    if st not in ("law", "admrule") and K.individual_case_reference(text):
        return True
    return bool(K.unresolved_deixis(text))


@pytest.mark.skipif(not (AUDIT5 / "sheet.jsonl").exists(), reason="감사 판 5 산출이 이 장비에 없음")
def test_replay_on_audit5_catches_judge_passed_defects_without_rejecting_consensus_passes():
    d = AUDIT5
    rd = lambda n: {  # noqa: E731
        json.loads(x)["id"]: json.loads(x) for x in (d / n).open(encoding="utf-8")
    }
    sheet, key, la, lb = (
        rd("sheet.jsonl"),
        rd("key.jsonl"),
        rd("labels_A.jsonl"),
        rd("labels_B.jsonl"),
    )
    fail_pass = {"n": 0, "caught": 0}
    ok_pass = {"n": 0, "rejected": 0}
    both_fail = {"n": 0, "caught": 0}
    for i, r in sheet.items():
        if r["task"] != "qagen":
            continue
        a, b = la[i]["verdict"], lb[i]["verdict"]
        if a != b:
            continue
        rej = _replay5_rejects(r["prompt_seen_by_judge"], key[i]["unit_id"])
        if a == "fail":
            both_fail["n"] += 1
            both_fail["caught"] += rej
            if key[i]["outcome"] == "pass":
                fail_pass["n"] += 1
                fail_pass["caught"] += rej
        else:
            ok_pass["n"] += 1
            ok_pass["rejected"] += rej
    assert fail_pass["n"] >= 15 and ok_pass["n"] >= 10, (fail_pass, ok_pass)
    assert fail_pass["caught"] >= 0.7 * fail_pass["n"], fail_pass  # 판정 통과·감사 둘 다 결함
    assert both_fail["caught"] >= 0.75 * both_fail["n"], both_fail
    assert ok_pass["rejected"] == 0, "감사 둘 다 정상인 문항은 새 규칙에서도 통과해야 함"


def test_params_and_testlib_imports_are_alive():
    # 시험 파일이 쓰는 도우미가 살아 있는지(리팩터링으로 사라지면 여기서 알림)
    assert callable(T.chunk_row) and P.QagenParams is not None
