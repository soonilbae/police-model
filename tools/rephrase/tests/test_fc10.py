# SPDX-License-Identifier: Apache-2.0
"""판 2.11 검사 오탐 보정 시험(검사기 fc-10) — 독립 감사 40건(C1 탈락 시도, 사람이 보기에 괜찮은 재서술 18건이 탈락)에서 찾은 숫자·한국어 자연스러움·덧붙은 구조·정도어의 과한 규칙을
합성 fixture 로 재현한다. 코퍼스 글은 옮기지 않고 짧은 꾸민 글만 쓴다.

모든 항목에 음성 대조를 붙인다 — 같은 모양의 진짜 결함(값이 완전히 사라짐·두 번뿐인 값의 손실·원문에 한 번뿐인 문장의 되풀이·원문에 없는 번호 목록·새 완곡 표현)은 여전히 탈락.
오프라인 재생(work/p3-baseline/audit8·audit7 시트)의 결과는 docs/design/generation-common.md 판 2.11 에 적는다.
"""

from __future__ import annotations

from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC

# ───────────────────────────── 숫자 ─────────────────────────────


def test_numbers_tolerates_dropped_repeats_when_value_stays():
    """같은 금액·기간이 서너 번 되풀이되는 글을 풀어 쓰며 한두 번 합친 것은 손실이 아님(되풀이가 3번 이상·출력에 1번 이상·잃은 수가 절반 이하)."""
    src = (
        "원고는 1972년부터 3년간의 손해로 돈 500,000원을 구하였다. 위 3년간의 손해는 돈 500,000원이라 할 것이고, "
        "별도로 3년간 임대료는 돈 500,000원이다. 이 기간 3년간 점유가 계속되었다."
    )
    out = (
        "원고는 1972년부터 3년간의 손해로 돈 500,000원을 구하였다. 위 손해는 같은 금액이라 할 것이고, "
        "별도로 3년간 임대료는 돈 500,000원이다. 이 기간 점유가 계속되었다."
    )
    assert FC.check_numbers(src, out).status == "pass"


def test_numbers_repeat_loss_negative_controls():
    # 값이 완전히 사라지면 탈락
    src = "신고는 7일 이내에 한다. 7일 이내에 보완한다. 7일 이내에 확인한다."
    assert FC.check_numbers(src, "신고는 기한 안에 한다. 보완한다. 확인한다.").failed
    # 두 번만 나온 값의 한 번 손실은 여전히 탈락
    src2 = "신고는 7일 이내에 한다. 보완은 7일 이내에 끝낸다."
    assert FC.check_numbers(src2, "신고는 7일 이내에 한다. 보완은 곧 끝낸다.").failed
    # 절반을 넘게 잃으면(4 → 1) 탈락
    src4 = "7일 이내에 신고한다. 7일 이내에 보완한다. 7일 이내에 확인한다. 7일 이내에 통보한다."
    assert FC.check_numbers(src4, "7일 이내에 신고하고 보완하고 확인하고 통보한다.").failed
    # 3번 나온 값을 2번으로 줄이는 것(절반 이하 손실)은 통과
    src3 = "7일 이내에 신고한다. 7일 이내에 보완한다. 7일 이내에 확인한다."
    assert not FC.check_numbers(src3, "7일 이내에 신고하고 보완한다. 7일 이내에 확인한다.").failed


def test_numbers_gubun_is_not_nine_minutes():
    """「구분」(distinguish)을 한자 수사 구 + 분 = 9분으로 읽지 않음 — 구조 요약 소제목의 「구분」이 새 값으로 잡히던 오탐."""
    assert "9분" not in FC.value_counter("개인정보 제공과 열람의 구분 및 소결론")
    assert "9분" not in FC.value_counter("구분 일련번호 업무")
    assert not FC.check_numbers(
        "제공과 열람이 다르다.", "## 제공과 열람의 구분\n- 제공과 열람이 다르다."
    ).failed
    # 음성 대조: 두 글자 이상 수사 + 분(구십 분 = 90분)은 여전히 값
    assert FC.value_counter("약 구십 분 걸린다")["90분"] == 1
    assert FC.check_numbers("약 구십 분 걸린다.", "약 오십 분 걸린다.").failed


def test_numbers_flattened_table_digit_run_matches_split_cells():
    """PDF 표를 펴며 칸 사이 공백이 사라진 긴 숫자열을 출력이 칸마다 나눠 쓴 것은 같은 값."""
    src = "구분6월7월8월\n\n주행거리(km)956843863\n\n활선작업(건)-27-"
    out = "- 6월, 7월, 8월\n- 주행거리(km): 956, 843, 863\n- 활선작업(건): -, 27, -"
    assert not FC.check_numbers(src, out).failed
    # 음성 대조: 한 칸 값이 다르면 탈락
    assert FC.check_numbers(src, out.replace("863", "864")).failed
    # 음성 대조: 칸 하나가 빠져도 탈락
    assert FC.check_numbers(src, out.replace("956, 843, 863", "956, 843")).failed


def test_numbers_structured_summary_heading_may_repeat_a_date():
    """구조 요약은 소제목이 항목의 날짜를 되풀이함(「## 2018년 4월 …」 아래 「- 2018년 4월 …」) — 원문에 있는 값의 초과분은 새 값이 아님. 다른 문체는 여전히 탈락."""
    src = "2018년 4월 감독관리총국이 설립되었다. 이후 제도가 정비되었다."
    out = "## 2018년 4월 감독관리총국 설립\n- 2018년 4월 감독관리총국이 설립되었다.\n- 이후 제도가 정비되었다."
    res = FC.run_checks(src, out, legal_quoted=False, style="structured_summary")
    assert next(r for r in res if r.check == "rp.numbers").status == "pass"
    res2 = FC.run_checks(src, out, legal_quoted=False, style="explanatory")
    assert next(r for r in res2 if r.check == "rp.numbers").failed
    # 음성 대조: 원문에 없는 날짜는 구조 요약에서도 탈락
    res3 = FC.run_checks(
        src,
        out.replace("## 2018년 4월", "## 2019년 4월"),
        legal_quoted=False,
        style="structured_summary",
    )
    assert next(r for r in res3 if r.check == "rp.numbers").failed


# ───────────────────────────── 한국어 자연스러움 ─────────────────────────────


def test_fluency_mixed_levels_in_source_are_not_blamed_on_output():
    """원문이 두 어체를 섞은 글(면담·답변 기록)이면 출력이 따라 섞은 것은 어체 혼용 결함이 아님."""
    src = (
        "조사관은 사건을 확인한다. 피해자는 경위를 설명한다. 현장은 보존되었다. "
        "증인은 그렇게 봤습니다. 피의자는 부인합니다. 목격자는 기억나지 않는다고 합니다."
    )
    assert FC.speech_level_counts(src) == {"handa": 3, "hamnida": 3}
    assert not FC.check_fluency(src, src, speech_level=None).failed
    # 음성 대조: 원문이 한 어체인데 출력이 섞으면 탈락
    pure = "조사관은 사건을 확인한다. 피해자는 경위를 설명한다. 현장은 보존되었다. 증인은 그렇게 보았다. 피의자는 부인한다."
    mixed = "조사관은 사건을 확인한다. 피해자는 경위를 설명한다. 현장은 보존되었다. 증인은 그렇게 봤습니다. 피의자는 부인합니다."
    assert FC.check_fluency(pure, mixed, speech_level=None).failed


_CLAUSE = "이 규칙은 발령한 날부터 시행한다."


def test_fluency_repeated_explanation_of_repeated_source_clause_is_ok():
    """부칙마다 같은 시행일 조항이 되풀이되는 원문을 인용 + 풀이로 옮기면 풀이도 되풀이됨 — 원문이 되풀이한 만큼은 결함이 아님(공백 차이 무시)."""
    src = f"## 부칙 <제1호>\n\n제1조(시행일) {_CLAUSE}\n\n## 부칙 <제2호>\n\n제1조(시행일){_CLAUSE}\n\n## 부칙 <제3호>\n\n제1조(시행일) {_CLAUSE}\n"
    out = (
        "## 부칙 <제1호>\n\n제1조(시행일) 「이 규칙은 발령한 날부터 시행한다」 발령된 그날부터 규칙의 효력이 생긴다는 뜻이다.\n\n"
        "## 부칙 <제2호>\n\n제1조(시행일) 「이 규칙은 발령한 날부터 시행한다」 발령된 그날부터 규칙의 효력이 생긴다는 뜻이다.\n\n"
        "## 부칙 <제3호>\n\n제1조(시행일) 「이 규칙은 발령한 날부터 시행한다」 발령된 그날부터 규칙의 효력이 생긴다는 뜻이다.\n"
    )
    assert FC.repeated_sentences(src, out) == []
    # 음성 대조 1: 원문에 한 번뿐인 문장을 출력이 두 번 쓰면 탈락
    once = "이 사건 처분은 적법하다고 판단한다. 따라서 청구는 이유 없다."
    twice = "이 사건 처분은 적법하다고 판단한다. 따라서 청구는 이유 없다. 이 사건 처분은 적법하다고 판단한다."
    assert FC.repeated_sentences(once, twice)
    # 음성 대조 2: 원문 되풀이와 무관한 풀이 문장을 되풀이하면 탈락(원문 되풀이가 있어도 연관이 없으면 허용 안 함)
    unrelated = (
        out
        + "\n"
        + "위원회는 반드시 외부 전문가를 포함하여 구성해야 하며 이를 어기면 무효가 된다는 뜻이다.\n"
        * 2
    )
    assert any("위원회는 반드시" in x for x in FC.repeated_sentences(src, unrelated))
    # 음성 대조 3: 풀이만 따로 되풀이하는 꼴(인용 없이)도 원문 되풀이 횟수(3) 이하면 허용, 그보다 많으면 탈락
    expl = "이 규칙은 발령된 그날부터 시행되며 효력이 생긴다는 뜻이다."
    quoted = "제1조(시행일) 「이 규칙은 발령한 날부터 시행한다」\n"
    three = "\n".join(quoted + expl for _ in range(3))
    four = "\n".join(quoted + expl for _ in range(4))
    assert FC.repeated_sentences(src, three) == []
    assert any(expl[:15] in x for x in FC.repeated_sentences(src, four))


# ───────────────────────────── 덧붙은 구조 ─────────────────────────────


def test_structure_added_numbered_heading_glued_to_previous_sentence_in_source():
    """원문이 앞 문장 뒤에 「### 1) 왜 …」 를 줄바꿈 없이 이어 붙여 둔 것을 출력이 줄로 나눈 것은 새 번호 목록이 아님."""
    src = "이 서비스는 수사에 도움이 될 것입니다.### 1) 왜 보안 서비스가 사용되는가\n\n여러 사이트가 사용한다."
    out = "이 서비스는 수사에 도움이 될 것이다.\n\n### 1) 왜 보안 서비스가 사용되는가\n\n여러 사이트가 사용한다."
    assert not FC.check_structure_added(src, out).failed
    # 음성 대조: 원문에 없는 「1)」 목록을 만들면 탈락
    out2 = "이 서비스는 수사에 도움이 될 것이다.\n\n1) 새로 만든 항목 하나\n2) 새로 만든 항목 둘\n\n여러 사이트가 사용한다."
    assert FC.check_structure_added(src, out2).failed


# ───────────────────────────── 정도어 ─────────────────────────────


def test_hedges_active_conclusion_rewritten_as_passive_is_not_a_new_hedge():
    """원문이 「정당행위로 판단, 불기소 의견」(능동·명사형 결론)인데 출력이 「판단되어」 로 바꾼 것은 새 완곡 표현(추정·판단 갈래)이 아님."""
    src = "피의자의 행위는 사회상규에 위배되지 않는 정당행위로 판단, 불기소 의견으로 송치한다."
    out = "피의자의 행위는 사회상규에 위배되지 않는 정당행위로 판단되어 불기소 의견으로 송치한다."
    assert not FC.check_hedges(src, out).failed
    # 음성 대조: 원문에 결론 표현이 전혀 없는데 「~것으로 보인다」 가 생기면 탈락
    plain = "피의자의 행위는 사회상규에 위배되지 않는 정당행위이다. 불기소 의견으로 송치한다."
    assert FC.check_hedges(
        plain, "피의자의 행위는 정당행위인 것으로 보인다. 불기소 의견으로 송치한다."
    ).failed
    # 음성 대조: 능동형이 한 번뿐인데 피동이 둘이면 새 완곡 표현이 남음
    assert FC.check_hedges(
        src, out + " 피해자의 진술은 신빙성이 있다고 판단되고 사정도 인정된다고 판단되며 추정된다."
    ).failed
