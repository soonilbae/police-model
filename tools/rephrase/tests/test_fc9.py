# SPDX-License-Identifier: Apache-2.0
"""판 2.10 다르게쓰기 품질 보정 시험 — 독립 감사(blind 2인, 판정 통과 40건 중 일치 결함 11건) 갈래를 합성 fixture 로 재현한다(검사기 fc-9).

구조 요약: 문장 보존·소제목·이력 표지·항 번호·단계 표지 / 법령 인용 + 풀이: 같은 갈래 낱말 바꿈·기간 단위 바꿈·단서 인용 안·이력 표지·항 번호 /
정도어: 많은 경우에·급작스럽게·아무런 / 전문 용어: 가시성·따옴표 용어. 모든 항목에 음성 대조(고친 글은 통과)를 붙인다.
원천 감사 40건의 오프라인 재생(결함 11/11 포착, 일치 통과 26건 중 새 탈락 0 — 구조 요약 소제목 낱말 규칙으로 통과 5건 중 2건 탈락은 split 아닌 설계상 탈락)은
work/p3-baseline/audit7 의 시트로 돌렸고(docs/design/generation-common.md 판 2.10), 여기에는 코퍼스 글을 옮기지 않는다.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pmodel_rephrase import rpchk as RPC
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC

SKILLS = Path(U.SKILLS_DIR)


# ───────────────────────────── 정도어 ─────────────────────────────


def test_hedges_many_cases_vs_generally_are_different_classes():
    src = "퇴직급여채무는 많은 경우에 보험수리적 가정에 의해 측정한다."
    assert FC.check_hedges(src, src).status == "pass"
    bad = FC.check_hedges(src, src.replace("많은 경우에", "대체로"))
    assert bad.failed and "많은 경우에" in bad.detail
    # 같은 갈래 안의 바꿈은 허용(경우가 많다 ≈ 많은 경우에)
    assert not FC.check_hedges(
        src, "퇴직급여채무는 보험수리적 가정에 의해 측정하는 경우가 많다."
    ).failed
    # 음성 대조: 원문이 「대체로」 이면 「대체로」 → 「대개」 는 같은 갈래
    assert not FC.check_hedges("대체로 그러하다.", "대개 그러하다.").failed


def test_hedges_sudden_and_gradual_adverbs_of_change():
    src = "2016년 이후 급작스럽게 사상자가 늘어난 사건이 있다."
    assert FC.check_hedges(src, src).status == "pass"
    bad = FC.check_hedges(src, "2016년 이후 사상자가 늘어난 사건이 있다.")
    assert bad.failed and "급작스럽게" in bad.detail
    assert not FC.check_hedges(src, "2016년 이후 갑자기 사상자가 늘어난 사건이 있다.").failed
    g = "범죄가 점차 줄어들었다."
    assert FC.check_hedges(g, "범죄가 줄어들었다.").failed
    assert not FC.check_hedges(g, "범죄가 서서히 줄어들었다.").failed
    # 갈래가 다름: 점차(천천히) → 급격히(빠르게) 는 탈락
    assert FC.check_hedges(g, "범죄가 급격히 줄어들었다.").failed
    # 복합어 오탐 없음(「급증거」 같은 말이 아님), 「아무런」
    assert FC.check_hedges("아무런 거리낌이 없었다.", "거리낌이 없었다.").failed
    assert not FC.check_hedges("아무런 거리낌이 없었다.", "아무런 거리낌이 없었다.").failed


# ───────────────────────────── 법률 용어 갈래 ─────────────────────────────

LAW = (
    "## 제4조(위원)\n① 위원은 경찰청장 또는 시ㆍ도경찰청장이 임명하는 5명으로 한다.\n"
    "## 제5조(위촉)\n경찰청 자문관은 경찰청장이, 시ㆍ도경찰청 자문관은 시ㆍ도경찰청장이 각각 위촉한다.\n"
    "## 제6조(시행일)\n이 규칙은 발령한 날부터 시행한다.\n"
    "## 제7조(보고)\n감사종료 후 30일 이내에 경찰청장에게 보고서를 제출하여야 한다.\n"
)
LAW_OK = (
    "## 제4조(위원)\n① 「위원은 경찰청장 또는 시ㆍ도경찰청장이 임명하는 5명으로 한다」 위원은 5명이며 기관장이 임명한다.\n"
    "## 제5조(위촉)\n「경찰청 자문관은 경찰청장이, 시ㆍ도경찰청 자문관은 시ㆍ도경찰청장이 각각 위촉한다」 각 기관장이 자문관을 위촉한다는 뜻이다.\n"
    "## 제6조(시행일)\n「이 규칙은 발령한 날부터 시행한다」 발령한 날부터 시행된다는 뜻이다.\n"
    "## 제7조(보고)\n「감사종료 후 30일 이내에 경찰청장에게 보고서를 제출하여야 한다」 감사가 끝나고 30일 이내에 경찰청장에게 보고서를 낸다는 뜻이다.\n"
)


def _legal(out: str, src: str = LAW) -> FC.CheckResult:
    return FC.check_legal_terms(src, out, legal=True)


def test_quoted_explain_faithful_output_passes_the_new_term_checks():
    r = _legal(LAW_OK)
    assert r.status == "pass", r.detail


@pytest.mark.parametrize(
    "old,new,needle",
    [
        (
            "각 기관장이 자문관을 위촉한다는 뜻이다.",
            "각 기관장이 자문관을 임명한다는 뜻이다.",
            "위촉",
        ),
        ("발령한 날부터 시행된다는 뜻이다.", "공포된 날부터 효력이 생긴다는 뜻이다.", "공포"),
        (
            "30일 이내에 경찰청장에게 보고서를 낸다는 뜻이다.",
            "한 달 안에 경찰청장에게 보고서를 낸다는 뜻이다.",
            "개월",
        ),
        (
            "30일 이내에 경찰청장에게 보고서를 낸다는 뜻이다.",
            "30일 이내에 청장에게 보고서를 낸다는 뜻이다.",
            "청장",
        ),
    ],
)
def test_quoted_explain_swapped_term_or_period_unit_in_the_explanation_fails(old, new, needle):
    assert LAW_OK.count(old) == 1
    r = _legal(LAW_OK.replace(old, new))
    assert r.failed and needle in r.detail, r.detail


def test_period_units_are_not_converted():
    q = "「임기는 6개월로 한다」"
    src = "임기는 6개월로 한다."
    for ok in ("임기는 6개월이라는 뜻이다.", "임기는 육 개월이 아니라 6개월이다."):
        assert not FC.pair_problems(src, q + " " + ok), ok
    for bad in ("임기는 반년이라는 뜻이다.", "임기는 한 해의 절반이라는 뜻이다. 한 해"):
        assert FC.pair_problems(src, q + " " + bad), bad
    assert FC.durations("30일 이내에 한 달 하루 일주일 반년 6개월 2년 1년 3시간") >= {
        (30.0, "일"),
        (1.0, "개월"),
        (1.0, "일"),
        (1.0, "주일"),
        (0.5, "년"),
        (6.0, "개월"),
        (2.0, "년"),
    }
    # 날짜는 기간이 아님
    assert FC.durations("2016년 8월 17일에 시행한다. 2016. 8. 17.") == set()


def test_swap_classes_apply_to_every_style_by_total_counts():
    src = "자문관은 시ㆍ도경찰청장이 위촉한다. 지체 없이 통보하여야 한다."
    assert not FC.swap_problems(src, src)
    assert FC.swap_problems(src, src.replace("위촉", "임명"))  # 갈래 낱말 바뀜
    assert FC.swap_problems(src, src.replace("시ㆍ도경찰청장", "청장"))
    assert FC.swap_problems(src, src.replace("지체 없이", "즉시"))
    # 원문에 갈래 낱말이 없으면 보지 않음(음성 대조) · 공포심·시행령 은 갈래 낱말이 아님
    assert not FC.swap_problems(
        "공포심이 크다. 시행령에 따른다.", "공포심이 크다. 시행령에 따른다."
    )
    assert not FC.swap_problems("서울경찰청장이 말한다.", "서울경찰청장이 말한다.")


def test_amendment_tags_and_paragraph_numbers_must_stay_for_law_strata():
    src = (
        "제38조 ① 시장은 계획을 수립한다. <개정 2012. 10. 22., 2016. 1. 7.>\n"
        "② 도지사는 제1항에 따른 계획을 기초로 한다. <신설 2016. 1. 7.>\n[전문개정 2010. 6. 8.]"
    )
    good = (
        "제38조 ① 「시장은 계획을 수립한다」 시장이 계획을 세운다는 뜻이다. <개정 2012. 10. 22., 2016. 1. 7.>\n"
        "② 「도지사는 제1항에 따른 계획을 기초로 한다」 제1항 계획이 기초라는 뜻이다. <신설 2016. 1. 7.>\n[전문개정 2010. 6. 8.]"
    )
    assert FC.mark_problems(src, good) == []
    assert _legal(good, src).status == "pass"
    no_tags = re.sub(r"<[^>]*>|\[전문개정[^\]]*\]", "", good)
    bad = FC.mark_problems(src, no_tags)
    assert bad and "개정 이력 표지 3개" in bad[0]
    no_num = good.replace("② ", "").replace("① ", "")
    bad = FC.mark_problems(src, no_num)
    assert bad and "①" in bad[-1] and "②" in bad[-1]
    assert _legal(no_num, src).failed
    # 이력 표지의 날짜가 바뀌어도 탈락(수치 검사는 이력 표지를 값 밖에 둠)
    assert FC.mark_problems(src, good.replace("2016. 1. 7.>\n②", "2016. 1. 8.>\n②"))


def test_proviso_cut_out_of_the_quote_fails_and_kept_inside_passes():
    src = "회의는 공개를 원칙으로 한다. 다만, 심의 중인 안건은 공개하지 아니할 수 있다."
    inside = (
        "「회의는 공개를 원칙으로 한다. 다만, 심의 중인 안건은 공개하지 아니할 수 있다」 "
        "공개가 원칙이고 심의 중인 안건은 공개하지 않을 수 있다는 뜻이다."
    )
    cut = "「회의는 공개를 원칙으로 한다」 공개가 원칙이나, 다만 심의 중인 안건은 공개하지 않을 수 있다는 뜻이다."
    assert FC.proviso_outside_quote(src, inside) == 0
    assert FC.proviso_outside_quote(src, cut) == 1
    assert _legal(inside, src).status == "pass"
    r = _legal(cut, src)
    assert r.failed and "단서" in r.detail
    # 음성 대조: 원문을 그대로 옮긴 출력(인용 없음)·단서를 별도 인용으로 옮긴 출력은 해당 없음
    assert FC.proviso_outside_quote(src, src) == 0
    two = (
        "「회의는 공개를 원칙으로 한다」 공개가 원칙이다. "
        "「다만, 심의 중인 안건은 공개하지 아니할 수 있다」 심의 중인 안건은 비공개가 가능하다는 뜻이다."
    )
    assert FC.proviso_outside_quote(src, two) == 0


def test_marked_terms_and_curated_technical_terms_must_stay():
    src = "순찰의 효과는 경찰의 가시성이 범죄자의 판단에 영향을 준다는 억제이론에 토대를 둔다. 이를 ‘기본순찰’이라 한다. 그는 ‘서로 돕자’고 말했다."
    assert FC.marked_terms(src) == ["기본순찰"]  # 말하는 문장 「…자」 는 제외
    ok = src.replace("이를 ‘기본순찰’이라 한다", "이를 기본순찰이라 한다")
    assert FC.check_legal_terms(src, ok, legal=False).status == "pass", "따옴표 모양만 바뀜"
    gone = src.replace("경찰의 가시성이", "경찰의 모습이")
    r = FC.check_legal_terms(src, gone, legal=False)
    assert r.failed and "가시성" in r.detail
    # 두 번 나온 용어 중 하나만 바꿔도 탈락(수로 셈)
    twice = src + " 경찰의 가시성은 중요하다."
    assert FC.check_legal_terms(twice, twice.replace("가시성은", "모습은"), legal=False).failed
    assert FC.check_legal_terms(src, src.replace("‘기본순찰’", "순찰"), legal=False).failed


# ───────────────────────────── 구조 요약 ─────────────────────────────

SRC_S = (
    "제12조(점검) ① 점검자는 분기마다 1회 이상 시설을 점검하여야 한다. <개정 2020. 3. 1.> "
    "② 점검 결과 이상이 발견되면 7일 이내에 개선 계획을 제출하여야 한다. 다만, 경미한 사항은 구두로 보고할 수 있다. "
    "③ 점검자는 점검 내용을 아무런 지체 없이 기록으로 남겨야 한다. 이와 같이 기록한 내용은 3년간 보존한다."
)
OUT_S = (
    "## 제12조(점검)\n"
    "- ① 점검자는 분기마다 1회 이상 시설을 점검하여야 한다. <개정 2020. 3. 1.>\n"
    "- ② 점검 결과 이상이 발견되면 7일 이내에 개선 계획을 제출하여야 한다. 다만, 경미한 사항은 구두로 보고할 수 있다.\n"
    "- ③ 점검자는 점검 내용을 아무런 지체 없이 기록으로 남겨야 한다. 이와 같이 기록한 내용은 3년간 보존한다."
)


def _sk(out: str, src: str = SRC_S) -> FC.CheckResult:
    return FC.check_structured_keep(src, out)


def test_structured_keep_passes_a_regrouped_copy_and_skips_other_styles():
    assert _sk(OUT_S).status == "pass", _sk(OUT_S).detail
    # 순서를 바꾸거나 소제목 아래로 묶는 것은 허용
    lines = OUT_S.split("\n")
    shuffled = "\n".join([lines[0], lines[3], lines[1], lines[2]])
    assert _sk(shuffled).status == "pass"
    rs = {
        r.check: r
        for r in FC.run_checks(SRC_S, OUT_S, legal_quoted=False, style="structured_summary")
    }
    assert rs["rp.structured_keep"].status == "pass"
    rs2 = {r.check: r for r in FC.run_checks(SRC_S, OUT_S, legal_quoted=False, style="explanatory")}
    assert rs2["rp.structured_keep"].status == "skip"


def test_structured_keep_rejects_rewritten_sentences():
    reworded = (
        OUT_S.replace("점검 결과 이상이 발견되면", "점검에서 이상을 찾아내면")
        .replace("개선 계획을 제출하여야 한다", "개선안을 내야 한다")
        .replace("점검 내용을 아무런 지체 없이 기록으로 남겨야 한다", "내용을 곧바로 기록해 둔다")
    )
    r = _sk(reworded)
    assert r.failed and "다시 쓴" in r.detail
    assert (
        FC.keep_ratio(SRC_S, OUT_S) > 0.97 > FC.STRUCTURED_KEEP_MIN > FC.keep_ratio(SRC_S, reworded)
    )


def test_structured_keep_headings_must_use_source_words_only():
    interp = OUT_S.replace("## 제12조(점검)", "## 점검 결과의 법적 효과와 쟁점")
    r = _sk(interp)
    assert r.failed and "소제목" in r.detail and "쟁점" in r.detail
    # 중립 낱말(및·등·관련·사항)과 원문 낱말 + 어미 차이는 허용
    neutral = OUT_S.replace("## 제12조(점검)", "## 점검자 및 점검 관련 사항")
    assert _sk(neutral).status == "pass", _sk(neutral).detail
    assert FC.heading_words_not_in_source(SRC_S, interp)


def test_structured_keep_amendment_tags_and_paragraph_numbers_must_stay():
    r = _sk(OUT_S.replace(" <개정 2020. 3. 1.>", ""))
    assert r.failed and "개정 이력 표지" in r.detail
    r = _sk(OUT_S.replace("- ① ", "- ").replace("- ② ", "- ").replace("- ③ ", "- "))
    assert r.failed and "항 번호" in r.detail and "①" in r.detail
    # 항 번호가 모두 남은 원문 그대로의 한 줄 복사는 통과
    assert _sk(SRC_S).status == "pass"


def test_structured_keep_stage_markers_must_not_break():
    src = (
        "경찰 삼단봉 방어 자세를 잡고 대상자를 주시한다.### 02\n\n"
        "신속하게 대상자의 좌측으로 파고들며 양손으로 삼단봉을 잡아 각목을 막는다.### 03\n\n"
        "몽둥이를 막은 후 신속하게 대상자의 어깨 부분을 삼단봉의 손잡이 끝부분으로 타격한다.\n\n### 04\n\n"
        "삼단봉으로 목을 압박한 상태로 그대로 앉아 대상자를 완전 제압한다.### 05"
    )
    ok = (
        "## 삼단봉 방어\n"
        "- 경찰 삼단봉 방어 자세를 잡고 대상자를 주시한다.### 02\n"
        "- 신속하게 대상자의 좌측으로 파고들며 양손으로 삼단봉을 잡아 각목을 막는다.### 03\n"
        "- 몽둥이를 막은 후 신속하게 대상자의 어깨 부분을 삼단봉의 손잡이 끝부분으로 타격한다.\n\n### 04\n"
        "- 삼단봉으로 목을 압박한 상태로 그대로 앉아 대상자를 완전 제압한다.### 05"
    )
    assert FC.check_structured_keep(src, ok).status == "pass", FC.check_structured_keep(
        src, ok
    ).detail
    broken = ok.replace("\n\n### 04\n", "\n- ### 04\n")
    r = FC.check_structured_keep(src, broken)
    assert r.failed and "글머리표 뒤" in r.detail
    lost = ok.replace("### 05", "")
    assert FC.check_structured_keep(src, lost).failed


def test_structured_keep_explain_failure_and_labels():
    msgs = FC.explain_failure("rp.structured_keep", SRC_S, OUT_S.replace(" <개정 2020. 3. 1.>", ""))
    assert msgs and "개정 이력 표지" in msgs[0]
    assert FC.CHECK_LABEL["rp.structured_keep"]
    # 법률 용어 설명도 새 갈래를 쉬운 말로 내보냄
    msgs = FC.explain_failure(
        "rp.legal_terms",
        LAW_OK,
        LAW_OK.replace("위촉한다는 뜻", "임명한다는 뜻"),
        style="quoted_explain",
    )
    assert any("위촉" in m and "임명" in m for m in msgs)


# ───────────────────────────── 보존 목록·배선·skill ─────────────────────────────


def test_checklist_carries_marks_for_law_and_structured_and_technical_terms():
    blk = RQ.checklist_block(LAW + " <개정 2016. 1. 7.>", legal=True)
    assert "항 번호" in blk and "개정 이력 표지" in blk
    assert "항 번호" in RQ.checklist_block(SRC_S, style="structured_summary")
    assert "항 번호" not in RQ.checklist_block(SRC_S, style="explanatory")
    tech = RQ.checklist_block("경찰의 가시성이 억제이론의 핵심이다.")
    assert "가시성" in tech and "전문 용어" in tech


def test_structured_keep_is_always_on_and_in_c1_ids():
    assert "rp.structured_keep" in RPC.ALWAYS_ON and "rp.structured_keep" in RPC.C1_IDS
    assert FC.CHECKER_VERSION == "fc-10"


def test_skills_were_bumped_and_say_the_new_rules():
    def meta(name: str) -> tuple[int, str]:
        t = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        return int(re.search(r"version: (\d+)", t).group(1)), t

    v, t = meta("rp-style-structured-summary")
    assert (
        v == 5 and "문장은 옮깁니다" in t and "개정 이력 표지" in t and "원문에 있는 낱말로만" in t
    )  # 판 2.11: 4 → 5
    v, t = meta("rp-law-quoted-explain")
    assert (
        v == 7 and "위촉" in t and "한 달 안에" in t and "단서" in t and "항 번호" in t
    )  # 판 2.11: 5 → 6, 판 2.12: 6 → 7
    v, t = meta("rj-base")
    assert v == 10 and "원문의 제목이나 원문에 있는 낱말로만" in t  # 판 2.13: 9 → 10
    v, t = meta("rj-law-verbatim")
    assert v == 5 and "인용마다 대 봅니다" in t  # 판 2.13: 4 → 5 (여덟 줄 → 세 줄)
