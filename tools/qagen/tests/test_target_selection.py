# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 환경 설정 뒤에 지역 import 를 씀
"""qagen 판 2.6 「문항 대상 고르기」 시험 — 메인 .venv·gen-agent 어느 쪽에서도 돎(순수 함수·파일만).

독립 감사 판 3(합의 34/38)에서 qagen 통과분의 약 70% 가 결함이었고 그 원인이 판정 앞단(대상 고르기·혼자 서기·값 바꾸기)에 있었다 —
후보 거름(사건 처리 결과·공문 번호·쪽수·이용허락·그림표 연도·일반 역할어) · 값 바꾸기 개연성 · 법령 이름 없는 조항 번호 · 지시어 확장 · 잘린 글.
모든 거름에 음성 대조(거름을 끄면 후보·문항이 돌아옴)를 붙였다. 예문은 지어낸 것이다."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import qagen_testlib as T
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U

AUDIT = Path("/DATA/police-model/work/p3-baseline")


def cands(text: str, stratum: str = "") -> set[str]:
    return {c.span(text) for c in K.extract_candidates(text, stratum=stratum)}


# ───────────────────────────── 문장 단위 거름 ─────────────────────────────


@pytest.mark.parametrize(
    "sentence,stratum,reason",
    [
        ("원심판결을 파기하고, 사건을 서울고등법원에 환송한다.", "precedent", "case_outcome"),
        (
            "그러므로 상고를 기각하고 상고비용은 패소자의 부담으로 하기로 한다.",
            "precedent",
            "case_outcome",
        ),
        ("원고들의 청구를 모두 기각한다.", "precedent", "case_outcome"),
        ("소송비용은 원고들의 부담으로 한다.", "precedent", "case_outcome"),
        (
            "피고는 원고에게 12,000,000원을 지급하라는 취지로 선고하였다.",
            "precedent",
            "case_outcome",
        ),
        ("피고인에게 징역 1년 6개월에 집행유예 2년을 선고하였다.", "precedent", "case_outcome"),
        (
            "범죄수사규칙 제14조의2 관련 수사기획과-666(’19. 1. 10.) 추진계획",
            "manual",
            "doc_number",
        ),
        (
            "기 지시공문(과학수사센터-47525 2011. 7. 15)은 본 계획으로 대체한다.",
            "manual",
            "doc_number",
        ),
        ("저작자표시-비영리-변경금지 2.0 대한민국", "manual", "license_or_version"),
        (
            "이 저작물은 Creative Commons 라이선스 3.0 에 따라 이용할 수 있다.",
            "textbook",
            "license_or_version",
        ),
        ("<표 2-1> 선의 종류 및 규격", "manual", "caption"),
        ("[그림 2-6]은 신호등에서 정지한 차량의 대기행렬을 나타낸 것이다.", "textbook", "caption"),
        ("자료: 통계청, 각 연도 범죄통계", "kci", "caption"),
    ],
)
def test_sentence_low_value_flags_case_outcome_doc_number_license_and_caption(
    sentence, stratum, reason
):
    assert K.sentence_low_value(sentence, stratum) == reason


@pytest.mark.parametrize(
    "sentence,stratum",
    [
        # 음성 대조 — 지식인 문장은 막지 않음
        ("법원은 증거가 없으면 무죄를 선고하여야 한다.", "precedent"),
        (
            "수형사실은 금고 이상의 형의 집행유예선고를 받고 그 유예기간 중에 있는 사실을 말한다.",
            "textbook",
        ),
        ("현재 인터넷의 IP 버전은 4이며 32비트 주소를 쓴다.", "manual"),
        ("경찰관은 신고를 접수한 날부터 30일 이내에 처리 결과를 통보하여야 한다.", "manual"),
        ("법원은 청구를 기각한다.", "law"),  # 법령 갈래의 「기각한다」는 규정 문구
        ("징역 3년 이하의 징역 또는 1천만 원 이하의 벌금에 처한다.", "law"),
    ],
)
def test_sentence_low_value_keeps_knowledge_sentences(sentence, stratum):
    assert K.sentence_low_value(sentence, stratum) is None


def test_extract_candidates_drops_case_outcome_sentences_and_negative_control(monkeypatch):
    text = (
        "그러므로 상고를 기각하고 상고비용은 패소자의 부담으로 하며 이행기한은 7일 이내로 정한다. "
        "경찰관은 신고를 접수한 날부터 30일 이내에 처리 결과를 통보하여야 한다."
    )
    on = cands(text, "precedent")
    assert "30일 이내" in on and "7일 이내" not in on
    d: dict[str, int] = {}
    K.extract_candidates(text, stratum="precedent", drops=d)
    assert d.get("sentence:case_outcome", 0) >= 1, "거른 이유가 센 값에 남음(측정용)"
    monkeypatch.setattr(K, "sentence_low_value", lambda *a, **k: None)
    off = cands(text, "precedent")
    assert "7일 이내" in off, "거름을 끄면 사건 결과 문장의 값이 후보로 돌아옴(음성 대조)"


def test_extract_candidates_drops_license_and_doc_number_sentences(monkeypatch):
    text = (
        "저작자표시-비영리-변경금지 2.0 대한민국 이용허락 조건을 따라야 한다. "
        "수사기획과-666 호 문건으로 시행한다. "
        "긴급한 경우에는 10일 이내에 조치하여야 한다."
    )
    on = cands(text, "manual")
    assert "10일 이내" in on and "2.0" not in on and "666" not in on
    monkeypatch.setattr(K, "sentence_low_value", lambda *a, **k: None)
    off = cands(text, "manual")
    assert "2.0" in off or "666" in off


def test_conclusion_candidates_keep_legal_holding_but_drop_case_specific_results():
    holding = "수사경찰관이 들은 진술은 피고인이 부인하는 이상 증거능력을 인정할 수 없다."
    case = "원심이 원고의 청구를 배척한 것은 정당하다."
    assert any(c.kind == "conclusion" for c in K.extract_candidates(holding, stratum="precedent"))
    d: dict[str, int] = {}
    got = K.extract_candidates(case, stratum="precedent", drops=d)
    assert not [c for c in got if c.kind == "conclusion"]
    assert (
        d.get("sentence:case_fact:case_reference") == 1
    )  # 판 2.8 — 이제 문장째 거름(원심·사건 경위)
    # 판 3.4 — 옛 결론 거름(conclusion:case_specific)은 0발동이라 삭제(문장째 거르는 case_fact 가 먼저 걸러 옴). 음성 대조: 문장 거름을 끄면 이 문장을 막는 것은 없음 —
    # 안전은 case_fact 한 곳에만 있음을 시험이 밝혀 둠
    d2: dict[str, int] = {}
    orig = K.case_fact_reason
    try:
        K.case_fact_reason = lambda *a, **k: None
        got2 = K.extract_candidates(case, stratum="precedent", drops=d2)
    finally:
        K.case_fact_reason = orig
    assert [c for c in got2 if c.kind == "conclusion"] and "conclusion:case_specific" not in d2


# ───────────────────────────── 숫자 단위 거름 ─────────────────────────────


def _noise(text: str, needle: str) -> str | None:
    s = text.index(needle)
    return K.number_noise(text, s, s + len(needle), K._citation_spans(text))


def test_number_noise_flags_citation_pages_and_doc_numbers_but_not_values():
    assert (
        _noise("가난은 범죄의 원인이다(김OO, 1999: 163).", "163") == "citation"
    )  # 판 3.4: 인용·쪽수·연도는 한 이유
    assert _noise("자세한 내용은 30쪽 참고", "30") == "citation"
    assert _noise("수사기획과-666 문서로 시행", "666") == "doc_number"
    assert _noise("신고 후 14일 이내에 처리한다", "14일") is None
    assert _noise("벌금 200만원 이하", "200만원") is None


def test_citation_page_negative_control(monkeypatch):
    t = "가난은 범죄를 낳는다는 연구가 있다(김OO, 1999: 163)."
    assert "163" not in cands(t, "kci")
    monkeypatch.setattr(K, "number_noise", lambda *a, **k: None)
    assert "163" in cands(t, "kci"), "number_noise 를 끄면 쪽수가 후보로 돌아옴"


def test_year_lists_ranges_and_durations_are_not_answers_outside_law():
    lst = "통계자료는 1980년, 1990년, 2000년, 2007년도의 각 범죄유형별 비율을 보여 주고 있다."
    rng = "오레곤주에서 2000년부터 2004년까지 5년간 가석방된 성폭력범죄자의 재범율을 분석하였다."
    one = "경찰청은 1991년에 독립하여 외청으로 신설되었다."
    for t in (lst, rng):
        assert not [s for s in cands(t, "kci") if re.search(r"\d{4}", s)], t
    assert "1991년" in cands(one, "kci"), "음성 대조 — 한 해 값은 지식일 수 있어 둠"
    law = "② 2012년부터 2014년까지 다음해 7월 1일 이전에 정년퇴직이 예정된 경위에 대하여는 특례를 둔다."
    assert "2014년" in cands(law, "admrule"), "법령의 특례 기간 연도는 규정 내용"


def test_case_amounts_are_dropped_only_in_precedent():
    t = "원고가 청구한 하도급 보수는 공사내역금의 일부인 8,525,000원이다."
    assert not [s for s in cands(t, "precedent") if "8,525,000" in s]
    # 판 2.8 — 당사자가 나오는 금액은 판례 밖 갈래에서도 사건 사실(「원고」+금액)이라 거름. 당사자 없는 금액은 판례 밖 갈래에서 둠
    assert not [s for s in cands(t, "textbook") if "8,525,000" in s]
    t2 = "공사내역금의 일부로 책정된 하도급 보수는 8,525,000원이다."
    assert any("8,525,000" in s for s in cands(t2, "textbook")), (
        "판례 밖 갈래의 당사자 없는 금액은 둠"
    )


def test_generic_role_answers_are_recorded_only_outside_law_and_demoted_inside():
    # 판 3.4(D2-0469) — 법령 밖 갈래의 일반 역할어 정답은 더 이상 거르지 않고 기록만(주체도 지식 — 판 3.0 기준)
    t = "경찰관은 언어적 통제 시 대상자를 불필요하게 자극하여서는 아니 된다. 경찰관은 신고를 접수하면 즉시 현장에 출동하여야 한다."
    assert "경찰관" in cands(t, "manual"), "거르지 않음"
    d: dict[str, int] = {}
    rec: dict[str, int] = {}
    K.extract_candidates(t, stratum="manual", drops=d, recorded=rec)
    assert rec.get("generic_role_answer", 0) >= 1 and "generic_role_answer" not in d
    # 음성 대조 — 법령 갈래는 기록 대상이 아니라(순위 벌점이 이미 있음) 세지 않음
    rec2: dict[str, int] = {}
    K.extract_candidates(t, stratum="law", recorded=rec2)
    assert "generic_role_answer" not in rec2
    assert K.low_value_reason("subject", "경찰관", "경찰관은 신고하여야 한다.", "manual") is None
    law_c = [c for c in K.extract_candidates(t, stratum="law") if c.kind == "subject"]
    assert law_c and all(K.cand_penalty(t, c, "law") == 1 for c in law_c), "법령 갈래는 순위만 낮춤"
    # 검사·판사·법원은 역할 구분이 내용일 수 있어 거르지 않고 순위만 낮춤
    t2 = "판사는 체포의 사유 외에 체포의 필요가 있는지 여부를 심사하여야 한다."
    c2 = [c for c in K.extract_candidates(t2, stratum="manual") if c.kind == "subject"]
    assert c2 and K.cand_penalty(t2, c2[0], "manual") == 1


def test_candidate_penalty_demotes_sentences_with_unresolved_references():
    t = (
        "도로교통법 제78조에 따라 운전면허를 취소한 때에는 1년의 범위에서 정지할 수 있다. "
        "동법 제5조에 따른 정지기간은 6개월이다."
    )
    cs = {c.span(t): c for c in K.extract_candidates(t, stratum="manual")}
    assert K.cand_penalty(t, cs["1년"], "manual") == 0
    assert K.cand_penalty(t, cs["6개월"], "manual") == 1


# ───────────────────────────── 값 바꾸기 개연성 ─────────────────────────────


@pytest.mark.parametrize(
    "span,alt,bad",
    [
        ("12월", "36월", "month_out_of_range"),
        ("11월", "21월", "month_out_of_range"),
        ("1월 31일", "2월 31일", "day_exceeds_month"),
        ("2월 29일", "3월 29일", None),  # 해를 모르면 2월 29일도 있을 수 있음
        ("30%", "130%", "percent_over_100"),
        ("1년", "11년", "count_out_of_order"),
        ("2024. 3. 1", "2040. 3. 1", "year_far_or_future"),
        ("2020. 2. 29", "2021. 2. 29", "day_exceeds_month"),
        ("18시", "25시", "hour_out_of_range"),
    ],
)
def test_alt_plausible_rejects_impossible_or_trivially_false_values(span, alt, bad):
    r = K.alt_plausible(span, alt)
    assert (r is None) if bad is None else (r or "").startswith(bad), (span, alt, r)


@pytest.mark.parametrize(
    "span,alt",
    [
        ("12월", "11월"),
        ("30%", "60%"),
        ("2년", "3년"),
        ("2024. 3. 1", "2025. 3. 1"),
        ("1,000만 원", "2,000만 원"),
    ],
)
def test_alt_plausible_accepts_plausible_values(span, alt):
    assert K.alt_plausible(span, alt) is None


def test_alt_numbers_never_produce_impossible_values_and_negative_control(monkeypatch):
    for span in ("12월", "1월", "100%", "1개", "0%", "31일", "2022. 4. 28"):
        for alt in K.alt_numbers(span):
            assert K.alt_plausible(span, alt) is None, (span, alt)
    m = {int(re.match(r"\d+", a).group(0)) for a in K.alt_numbers("12월")}
    assert m <= set(range(1, 13)) and m, "달은 1~12 안"
    p = {int(re.match(r"\d+", a).group(0)) for a in K.alt_numbers("100%")}
    assert p and max(p) <= 100
    assert max(int(re.match(r"\d+", a).group(0)) for a in K.alt_numbers("1개")) <= 3
    monkeypatch.setattr(K, "alt_plausible", lambda *a, **k: None)
    off = {int(re.match(r"\d+", a).group(0)) for a in K.alt_numbers("12월")}
    assert max(off) > 12, "개연성 검사를 끄면 「36월」이 돌아옴(음성 대조)"


def test_years_move_within_ten_and_not_into_the_future():
    ys = [int(re.match(r"\d+", a).group(0)) for a in K.alt_numbers("2024. 3. 1")]
    assert ys[:2] == [2025, 2023] and all(abs(y - 2024) <= 10 and y <= K.YEAR_NOW for y in ys)
    assert K.alt_numbers("2000만원") and all("만원" in a for a in K.alt_numbers("2000만원")), (
        "「2000만원」은 연도가 아니라 금액"
    )
    # 이중 날짜(윤년 2월 29일)
    assert all(a != "2021. 2. 29" for a in K.alt_numbers("2020. 2. 29"))


def test_year_values_are_not_falsified_when_the_sentence_has_other_years_or_a_period():
    s = "오레곤주에서 2000년부터 2004년까지 5년간 가석방된 범죄자의 재범율을 분석하였다."
    assert K.alt_numbers("2004년", sentence=s) == [] and K.year_sentence_guard("2004년", s)
    assert K.alt_numbers("2004년", sentence="연구는 2004년에 시작되었다.")
    chunk = "오레곤주에서 2000년부터 2004년까지 5년간 가석방된 범죄자의 재범율을 분석하였다."
    assert K.pick_alt("2004년", "number", "k", chunk_text=chunk, sentence=s) is None


def test_pick_alt_passes_sentence_context_for_days():
    s = "신청은 2월 14일까지 하여야 한다."
    for a in K.alt_numbers("14일", sentence=s):
        assert int(re.match(r"\d+", a).group(0)) <= 28
    assert K.alt_plausible("14일", "40일", s) is not None  # 달의 일수를 넘음


# ───────────────────────────── 법령 이름 없는 조항 번호 ─────────────────────────────


@pytest.mark.parametrize(
    "text,bad",
    [
        ("법 제78조 제1항 각 호에 해당하는 때 정지할 수 있는 기간은?", "제78조"),
        ("조례 제29조 제2항에 따른 과태료의 부과처분은 어떻습니까?", "제29조"),
        ("모든 수사에서 제8조의2 제1항 각호의 사유가 있으면 회피하는 사람은?", "제8조의2"),
        ("수색영장에 대해 제88조에 따라 이의제기할 수 있는 기간은?", "제88조"),
        ("이 법 제3조에서 정한 기간은?", "제3조"),
        ("같은 법 시행령 제5조 제1항은 무엇입니까?", "제5조"),
        ("제3항에 따라 보호하면 즉시 서면을 내보여야 하는 사람은?", "제3항"),
        ("본 규칙 제5조에 따른 기한은?", "제5조"),
    ],
)
def test_article_without_law_flags_bare_article_numbers(text, bad):
    assert K.article_without_law(text) == bad


@pytest.mark.parametrize(
    "text",
    [
        "도로교통법 제78조 제1항 각 호에 해당하는 때 정지할 수 있는 기간은?",
        "「범죄수사규칙」(경찰청 훈령) 제14조의2 에서 정한 기한은?",
        "형사소송법 제312조 제2항의 규정에 비추어 증거능력이 없는 것은?",
        "경찰공무원 징계령 제5조 제1항 제3호가 정한 것은?",
        "하수도 사용료 부과 조례 제29조 제2항에 따른 과태료는?",
        "도로교통법 제5조 및 제6조, 제7조가 정한 것은?",
        "법률 제6565호 도로교통법중개정법률의 시행 전 정산금액은?",  # 법률 번호는 조항이 아님
        "갑 제2호증의 약정내용을 해석한 것은?",  # 증거 번호
        "경찰관은 신고를 접수하면 즉시 출동하여야 한다.",
    ],
)
def test_article_without_law_accepts_grounded_references(text):
    assert K.article_without_law(text) is None, text


def test_article_without_law_is_grounded_by_the_chunk_title():
    assert K.article_without_law("제3조 제2항에서 정한 시간은?") == "제3조"
    assert K.article_without_law("경찰관 직무집행법 제3조 제2항에서 정한 시간은?") is None
    assert K.article_without_law("경직법에서 제3조 제2항이 정한 시간은?", ("경직법",)) is None
    assert K.article_without_law("이 법 제3조에서 정한 시간은?", ("경찰관 직무집행법",)) == "제3조"


def test_text_checks_self_contained_fails_for_article_without_law_and_negative_control(monkeypatch):
    p = P.QagenParams.model_validate(
        {"min_chars": 100, "seed": 7, "forms": {"manual": ["value_question"]}}
    )
    row = T.chunk_row("man-1", 1, T.MANUAL_TEXT, source="police_manual_md", stratum="manual")
    cs = [U.make_chunk(row, None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    su = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots[0]
    ctx = U.check_ctx(p, None, set(), {})
    blank = su.sentence.replace(su.span, "얼마", 1)
    bad = f"법 제78조 제1항에 따라 {blank}"
    ch, f, _ = U.text_checks(ctx, su, bad)
    assert ch["qg.self_contained"] == "fail"
    assert any(
        "법령 이름 없는 조항 번호" in x["detail"] for x in f if x["check"] == "qg.self_contained"
    )
    good = f"도로교통법 제78조 제1항에 따라 {blank}"
    ch2, f2, _ = U.text_checks(ctx, su, good)
    assert not [x for x in f2 if "조항 번호" in x["detail"]]
    monkeypatch.setattr(K, "article_without_law", lambda *a, **k: None)
    _, f3, _ = U.text_checks(ctx, su, bad)
    assert not [x for x in f3 if "조항 번호" in x["detail"]], "검사를 끄면 탈락하지 않음(음성 대조)"


def test_feedback_explains_article_without_law():
    from pmodel_qagen import feedback as FB

    msg = FB.explain(
        "qg.self_contained",
        "법령 이름 없는 조항 번호 '제78조'",
        text="법 제78조에 따라 무엇입니까?",
        span="1년",
        out_key="question",
        titles=(),
        form="value_question",
    )
    assert msg and "정식 이름" in msg[0] and "내용" in msg[0]


def test_law_names_in_chunk_text_for_the_generation_note():
    t = "구 도로교통법 제78조는 「도로교통법 시행령」에 따라 취소한다. 형법 제250조와 상법 제395조가 있다."
    assert K.law_names_in(t)[:2] == [
        "도로교통법 시행령",
        "도로교통법",
    ] or "도로교통법" in K.law_names_in(t)
    assert "형법" in K.law_names_in(t) and "상법" in K.law_names_in(t)
    assert K.law_names_in("법 제3조에 따라") == [], "이름 없는 「법」은 이름이 아님"


def test_generation_prompt_notes_when_the_answer_sentence_has_a_bare_article():
    t = (
        "# 운전면허 업무 안내\n\n"
        "지방경찰청장은 운전면허를 받은 사람이 법 제78조 제1항 각 호에 해당하는 때에는 "
        "1년의 범위 안에서 효력을 정지시킬 수 있다. 도로교통법에 따른 안전기준은 별도로 정한다.\n"
    )
    p = P.QagenParams.model_validate(
        {"min_chars": 50, "seed": 3, "forms": {"manual": ["value_question"]}}
    )
    row = T.chunk_row("man-9", 1, t, source="police_manual_md", stratum="manual")
    cs = [U.make_chunk(row, None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    slots = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots
    assert slots
    su = next(s for s in slots if "제78조" in s.sentence)
    prompt = U.user_prompt(su, None)
    assert "법령 이름이 없습니다" in prompt and "「도로교통법」" in prompt
    clean = U.SlotUnit(slots[0].slot, slots[0].chunk)
    if "제" not in clean.sentence:
        assert "법령 이름이 없습니다" not in U.user_prompt(clean, None)


# ───────────────────────────── 지시어·잘린 글 ─────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "이로부터 4년 후 대법원은 판례를 변경하였다.",
        "본건과 관련된 증거방법에 대한 설명이 기재되어 있다.",
        "참고인이 출국 예정이어서 동인에 대해 당사자신문을 신청하였다.",
        "본 계획으로 대체되는 기 지시공문의 번호는 무엇입니까?",
        "본 연구에서 사용한 표본은 몇 명입니까?",
        "위 표에 따르면 증가율은 얼마입니까?",
        "다음 표와 같이 구분되는 것은 무엇입니까?",
        "상기 기준에 따라 부과하는 금액은 얼마입니까?",
        "경찰직무 응원법 부칙에서 이를 폐지하는 법률은 무엇입니까?",
        "동 조항에서 정한 기간은 얼마입니까?",
    ],
)
def test_unresolved_deixis_new_list(text):
    assert K.unresolved_deixis(text), text


@pytest.mark.parametrize(
    "text",
    [
        "음주운전을 한 사람이 이를 숨기려 하면 어떻게 처벌합니까?",  # 앞에 가리킬 목적어가 있음
        "경찰관이 불심검문을 할 때 신분증을 제시하여야 하는 시간은 몇 시간입니까?",
        "원본 계획서를 보관하는 기간은 얼마입니까?",
        "도로교통법에서 정한 운전면허 정지 기간의 상한은 얼마입니까?",
    ],
)
def test_unresolved_deixis_does_not_flag_resolved_text(text):
    assert K.unresolved_deixis(text) is None, text


@pytest.mark.parametrize(
    "text,tf,word",
    [
        ("내사종결철, 범죄사건부와 같은 보관기간 적용(25년)", True, "끝맺지"),
        ("임시사건 접수 후 14일 경과시 7일마다 승인 필요(미승인시 임시사건", True, "괄호"),
        ("출발선에서 몇 초 이내에 출발하지 못한 경우", False, "끝맺지"),
        (
            "관계도를 작성할 수 있다. 이때 관계도를 작성해야 하는 대상은 누구입니까?",
            False,
            "두 문장",
        ),
    ],
)
def test_format_problem_flags_fragments_unclosed_brackets_and_two_sentences(text, tf, word):
    assert word in (K.format_problem(text, truefalse=tf) or "")


@pytest.mark.parametrize(
    "text,tf",
    [
        ("경찰관은 신고를 접수하면 즉시 출동하여야 한다.", True),
        ("경찰관은 신고를 접수하면 즉시 출동하여야 한다(제3조 참조).", True),
        ("경찰관은 “신고하여야 한다.”고 규정되어 있다.", True),
        ("경찰관이 출동하는 기한은 얼마입니까?", False),
        ("경찰관이 출동하는 기한을 쓰십시오.", False),
        ("접수한 날부터 처리까지 걸리는 기한은 어떻게 됩니까", False),
        (
            "계획을 세울 수 있다. 다만, 예외가 있는 때에는 그러하지 아니하다는 규정은 무엇입니까?",
            False,
        ),
    ],
)
def test_format_problem_keeps_well_formed_text(text, tf):
    assert K.format_problem(text, truefalse=tf) is None, text


# ───────────────────────────── 지문·판 표시 ─────────────────────────────


def test_qakit_version_and_skill_pins_for_target_selection():
    assert K.QAKIT_VERSION == "qk-10"
    base = G.load_skill(U.SKILLS_DIR, "qg-base")
    assert base.version >= 3
    for k in (
        "조항 번호에는 법령 이름",
        "가리키는 말을 남기지",
        "조건·맥락을 지우지",
        "온전한 한 문장",
    ):
        assert k in base.body, k
    for k in ("성폭력 사건에서", "본건", "이로부터"):
        assert k in base.body
    judge = G.load_skill(U.SKILLS_DIR, "qj-base")
    assert judge.version >= 6
    for k in ("점검 항목별 fail 예시", "조례 제12조 제2항", "사건 처리 결과", "13월"):
        assert k in judge.body, k
    tf = G.load_skill(U.SKILLS_DIR, "qj-form-truefalse")
    assert tf.version >= 4 and "존재할 수 없거나 한눈에 틀린 값" in tf.body
    assert G.load_skill(U.SKILLS_DIR, "qg-form-truefalse").version >= 3


def test_judge_example_text_is_invented_not_copied_from_the_audit_sheets():
    sheet = AUDIT / "audit3" / "sheet.jsonl"
    if not sheet.exists():
        pytest.skip("감사 시트가 이 장비에 없음")
    corpus = "\n".join(json.loads(x)["prompt_seen_by_judge"] for x in sheet.open(encoding="utf-8"))
    body = G.load_skill(U.SKILLS_DIR, "qj-base").body
    for m in re.finditer(r"「([^」]{14,})」", body):
        assert m.group(1) not in corpus, f"감사 문항 원문을 그대로 옮김: {m.group(1)}"


# ───────────────────────────── 감사 문항 재생(이 장비에서만) ─────────────────────────────


@pytest.mark.skipif(
    not (AUDIT / "audit3" / "sheet.jsonl").exists(), reason="감사 산출이 이 장비에 없음"
)
def test_replay_on_audit3_catches_most_defects_without_rejecting_consensus_passes():
    d = AUDIT / "audit3"
    rows = {json.loads(x)["id"]: json.loads(x) for x in (d / "sheet.jsonl").open(encoding="utf-8")}
    key = {json.loads(x)["id"]: json.loads(x) for x in (d / "key.jsonl").open(encoding="utf-8")}
    lab_a = {
        json.loads(x)["id"]: json.loads(x) for x in (d / "labels_A.jsonl").open(encoding="utf-8")
    }
    lab_b = {
        json.loads(x)["id"]: json.loads(x) for x in (d / "labels_B.jsonl").open(encoding="utf-8")
    }
    caught = {"fail": 0, "pass": 0}
    total = {"fail": 0, "pass": 0}
    for i, r in rows.items():
        if r["task"] != "qagen":
            continue
        a, b = lab_a[i]["verdict"], lab_b[i]["verdict"]
        if a != b:
            continue
        total[a] += 1
        if _replay_rejects(r["prompt_seen_by_judge"], key[i]["unit_id"]):
            caught[a] += 1
    assert total["fail"] >= 20 and total["pass"] >= 6
    assert caught["fail"] >= 0.7 * total["fail"], (caught, total)
    assert caught["pass"] == 0, "합의 통과 문항은 새 규칙에서도 통과해야 함"


def _stratum_of(uid: str) -> str:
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


def _replay_rejects(prompt: str, unit_id: str) -> bool:
    chunk = re.search(r"<원문>\n(.*?)\n</원문>", prompt, re.S).group(1)
    cand = re.search(r"<후보>\n(.*?)\n</후보>", prompt, re.S).group(1)
    s, e = (int(x) for x in re.search(r"@(\d+)-(\d+)$", unit_id).groups())
    st = _stratum_of(unit_id)
    sent = K.sentence_of(K.sentence_spans(chunk), s, e)
    stext = chunk[sent[0] : sent[1]] if sent else ""
    kept = any((c.start, c.end) == (s, e) for c in K.extract_candidates(chunk, stratum=st))
    if not kept:
        return True
    mt = re.search(r"^(질문|진술):\s*(.*)$", cand, re.M)
    text = mt.group(2).strip()
    titles = ()
    if st in ("law", "admrule"):
        m = re.search(r"^#\s+(.+?)\s*$", chunk, re.M)
        titles = (m.group(1),) if m else ()
    if (
        K.article_without_law(text, titles)
        or K.unresolved_deixis(text)
        or K.format_problem(text, truefalse=mt.group(1) == "진술")
    ):
        return True
    sw = re.search(r"^바꾼 값:\s*(.*?)\s*→\s*(.*?)(?:\s*//|\s*$)", cand, re.M)
    return bool(
        sw
        and (
            K.alt_plausible(sw.group(1), sw.group(2), stext)
            or K.year_sentence_guard(sw.group(1), stext)
        )
    )
