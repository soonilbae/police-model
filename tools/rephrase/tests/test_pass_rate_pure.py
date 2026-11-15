# SPDX-License-Identifier: Apache-2.0
"""판 2.9 다르게쓰기 통과율 개선 순수 시험 — 숫자·조건 검사의 법령 되풀이 허용과 탐지기 오탐 고침(fc-8) · 보존 목록 더하기 · 문체별 판정 지시 · 판정 탈락 피드백 ·
상태 기계의 C2 되돌림 재시도. 외부 의존 없음. 음성 대조: 고친 규칙을 켜지 않았을 때(또는 진짜 결함일 때) 여전히 탈락하는지로 보임."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
import rephrase_testlib as T
from pmodel_rephrase import cli
from pmodel_rephrase import gencore as G
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC
from pmodel_rephrase.params import RephraseParams

SKILLS = Path(__file__).resolve().parents[1] / "pack" / "skills"

# ───────────────────────────── 1 숫자 — 인용 + 풀이 되풀이(법령 quoted_explain) ─────────────────────────────

LAW_SRC = (
    "제1조(시행일) 이 영은 2025년 7월 8일부터 시행한다.\n제2조(보존) 기록은 3년간 보존하여야 한다."
)
LAW_OUT_REPEAT = (
    "제1조(시행일) 「이 영은 2025년 7월 8일부터 시행한다」 쉽게 말하면 2025년 7월 8일부터 시행된다는 뜻이다.\n"
    "제2조(보존) 「기록은 3년간 보존하여야 한다」 쉽게 말하면 3년간 보존해야 한다는 뜻이다."
)


def test_numbers_allow_repeat_for_quote_plus_explanation():
    assert (
        FC.check_numbers(LAW_SRC, LAW_OUT_REPEAT).status == "fail"
    )  # 옛 동작(허용 끔) — 되풀이가 새 값으로 셈
    assert FC.check_numbers(LAW_SRC, LAW_OUT_REPEAT, allow_repeat=True).status == "pass"
    legal = {r.check: r.status for r in FC.run_checks(LAW_SRC, LAW_OUT_REPEAT, legal_quoted=True)}
    plain = {r.check: r.status for r in FC.run_checks(LAW_SRC, LAW_OUT_REPEAT, legal_quoted=False)}
    assert legal["rp.numbers"] == "pass" and plain["rp.numbers"] == "fail"


def test_numbers_allow_repeat_still_rejects_invented_or_dropped_values():
    invented = LAW_OUT_REPEAT.replace("뜻이다.\n제2조", "뜻이며 5년 뒤에는 폐기한다.\n제2조")
    r = FC.check_numbers(LAW_SRC, invented, allow_repeat=True)
    assert r.status == "fail" and "5년" in r.detail  # 원문에 없는 새 값
    dropped = LAW_OUT_REPEAT.replace("3년간 보존하여야", "보존하여야").replace(
        "3년간 보존해야", "보존해야"
    )
    r2 = FC.check_numbers(LAW_SRC, dropped, allow_repeat=True)
    assert r2.status == "fail" and "3년" in r2.detail  # 빠진 값은 허용과 무관하게 탈락
    counted = LAW_OUT_REPEAT + " 두 개 조문이다."  # 개수를 세어 쓴 새 수
    assert FC.check_numbers(LAW_SRC, counted, allow_repeat=True).status == "fail"


def test_repeat_tolerant_added_only_drops_values_present_in_source():
    a = FC.value_counter(LAW_SRC)
    assert FC.repeat_tolerant_added(a, {"3년": 1, "9년": 1}) == {"9년": 1}


# ───────────────────────────── 2 조건 구절 — 인용 + 풀이 두 번 ─────────────────────────────

COND_SRC = "제5조 신고는 필요한 경우에 한하여 한다. 다만 위반한 경우는 제외한다."


def test_conditions_repeat_cap_allows_one_restatement_only():
    once = COND_SRC + " " + COND_SRC  # 인용 한 번 + 풀이 한 번(2배)
    assert FC.check_conditions(COND_SRC, once).status == "fail"  # 옛 동작
    assert FC.check_conditions(COND_SRC, once, repeat_cap=2).status == "pass"
    thrice = once + " " + COND_SRC  # 3배는 허용 밖
    assert FC.check_conditions(COND_SRC, thrice, repeat_cap=2).status == "fail"
    # 원문에 없던 조건 갈래가 생기면 배수와 무관하게 탈락
    new = "제5조 신고를 한다. 다만 위반한 경우는 제외한다. 신고는 부득이한 경우에 한하여 한다."
    r = FC.check_conditions("제5조 신고를 한다.", new, repeat_cap=2)
    assert r.status == "fail"
    # 줄어든 것(조건 빠짐)도 그대로 탈락
    assert FC.check_conditions(COND_SRC, "제5조 신고는 한다.", repeat_cap=2).status == "fail"


def test_run_checks_uses_cap_two_only_for_legal_quoted():
    once = COND_SRC + " " + COND_SRC
    assert {r.check: r.status for r in FC.run_checks(COND_SRC, once, legal_quoted=True)}[
        "rp.conditions"
    ] == "pass"
    assert {r.check: r.status for r in FC.run_checks(COND_SRC, once, legal_quoted=False)}[
        "rp.conditions"
    ] == "fail"


def test_explain_failure_for_legal_uses_same_tolerance():
    once = COND_SRC + " " + COND_SRC
    lines = FC.explain_failure("rp.conditions", COND_SRC, once, style="quoted_explain")
    assert lines == []  # 허용 안이라 설명할 문제가 없음
    assert FC.explain_failure("rp.conditions", COND_SRC, once, style="explanatory")


# ───────────────────────────── 3 탐지기 오탐 고침(fc-8) ─────────────────────────────


def test_percent_decimals_after_year_are_not_dates():
    src = "여성의 점유율이 2005년 9.8%에서 2009년 8.5%로 감소했고 2009년 17.1%로 늘었다."
    toks = [v.token for v in FC.values(src)]
    assert not any(t.startswith("D:") for t in toks), toks
    assert "9.8%" in toks and "17.1%" in toks and "8.5%" in toks
    # 음성 대조: 진짜 날짜는 그대로 날짜
    assert [v.token for v in FC.values("2005년 9월 8일에 발생했다.")] == ["D:2005-09-08"]
    assert [v.token for v in FC.values("2005. 9. 8. 발생")] == ["D:2005-09-08"]
    assert FC.values("2009년 17.1%")[0].token != "D:2009-17-01"


def test_question_mark_as_space_in_dates():
    toks = [v.token for v in FC.values("피고가?2016.?8.?17.?원고에게?한 처분")]
    assert "D:2016-08-17" in toks
    # 같은 날짜가 정상 표기로 출력에 있으면 같은 값
    assert (
        FC.check_numbers(
            "피고가?2016.?8.?17.?원고에게?한 처분", "피고가 2016. 8. 17. 원고에게 한 처분"
        ).status
        == "pass"
    )
    # 날짜가 바뀌면 여전히 탈락
    assert FC.check_numbers("피고가?2016.?8.?17.?처분", "피고가 2016. 8. 18. 처분").status == "fail"


def test_long_revision_annotations_are_not_values():
    src = "하여야 한다. <개정 2012. 10. 22., 2016. 1. 7., 2017. 1. 17.>\n\n[전문개정 2010. 6. 8.]\n\n본문이다."
    assert FC.values(src) == []
    out = "하여야 한다.\n\n본문이다."
    assert FC.check_numbers(src, out).status == "skip"  # 값이 없음(1.0 이 아님)
    # 음성 대조: 이력 주석이 아닌 곳의 날짜는 값
    assert [v.token for v in FC.values("<개정 2012. 10. 22.> 시행일은 2020. 1. 2. 이다.")] == [
        "D:2020-01-02"
    ]


def test_circled_numbers_found_even_when_text_has_other_nfkc_changes():
    src = "①부터 ⑪까지 생략 ㉑ 이하 ㆍ"  # 「ㆍ」 와 ⑪ 이 NFKC 로 글자 수를 바꿈
    assert FC.struct_numbers(src) >= {1, 11, 21}
    assert [v.token for v in FC.values(src)] == []  # 동그라미 수는 값이 아님
    out = "①부터 ⑪까지 생략한다. ㉑ 이하"
    assert FC.check_numbers(src, out).status in ("pass", "skip")
    # 음성 대조: 원문에 없는 새 번호는 여전히 탈락
    new = FC.check_numbers("①부터 ⑪까지 생략", "①부터 ⑪까지 생략하고 ⑫ 도 있다")
    assert new.status == "fail" and "12" in new.detail


def test_inline_and_bracket_enumerations_are_structure_numbers():
    s1 = "다음과 같이 판단된다.  1)○○동 새마을금고 2) △△동 사무소"
    assert FC.values(s1) == [] and FC.struct_numbers(s1) >= {1, 2}
    s2 = "그렇다고 보는 입장 4)   초기부터 관심이 있었다."
    assert FC.values(s2) == []
    s3 = "[1] 텔레비전방송은 해당한다.  [2] 영화 및 비디오는 해당하지 않는다.  [3] 위성방송"
    assert FC.values(s3) == [] and FC.struct_numbers(s3) >= {1, 2, 3}
    # 음성 대조: 논문 인용 번호 「[8]and」·「Version 2.7 [8] 또는」 는 값으로 둔다(번호가 바뀌면 탈락)
    cite = "MNCP Version 2.7 [8]and MCNP6 [9]. 코드이다."
    assert {"8", "9"} <= {v.token for v in FC.values(cite)}
    assert FC.check_numbers(cite, "MNCP Version 2.7 [8] 또는 MCNP6 [9] 코드이다.").status == "pass"
    assert FC.check_numbers(cite, "MNCP Version 2.7 [8] 또는 MCNP6 [10] 코드이다.").status == "fail"


def test_real_value_changes_are_still_caught_by_numbers():
    src = "기간은 5년이고 벌금은 1,000만 원 이하이다. 2020. 3. 1. 시행."
    assert (
        FC.check_numbers(src, "기간은 5년이고 벌금은 1,000만 원 이하이다. 2020. 3. 1. 시행.").status
        == "pass"
    )
    assert (
        FC.check_numbers(src, "기간은 6년이고 벌금은 1,000만 원 이하이다. 2020. 3. 1. 시행.").status
        == "fail"
    )
    assert (
        FC.check_numbers(src, "기간은 5년이고 벌금은 1,000만 원 이하이다. 2020. 3. 2. 시행.").status
        == "fail"
    )
    assert (
        FC.check_numbers(src, "기간은 5년이고 벌금은 2,000만 원 이하이다. 2020. 3. 1. 시행.").status
        == "fail"
    )


def test_checker_version_and_digest_move():
    assert FC.CHECKER_VERSION == "fc-10"


# ───────────────────────────── 4 보존 목록 더하기 ─────────────────────────────

HEDGE_SRC = (
    "이 사건 범행은 대체로 야간에 이루어진 것으로 알려져 있다. 다소 부적절하다고 볼 여지가 있다. "
    '"예방순찰"이란 범죄 예방을 위하여 순찰하는 것을 말한다. 시설을 운영하려는 자는 필요한 경우에 한하여 신고할 수 있다. '
    "이 규칙은 시행한다. 지급제시와 손괴는 별도로 본다."
)


def test_extras_cover_hedges_legal_terms_defined_terms_and_conditions():
    lines = FC.preservation_extras(HEDGE_SRC, legal=True)
    blob = "\n".join(lines)
    assert "대체로" in blob and "다소" in blob and "알려져" in blob  # 정도어·완곡 표현
    assert "시행한다" in blob and "지급제시" in blob and "손괴" in blob  # 법령 문언·법률 용어
    assert "예방순찰" in blob  # 정의한 용어
    assert "필요한 경우" in blob and "한하여" in blob  # 조건 구절
    assert 1 <= len(lines) <= FC.EXTRAS_MAX_LINES
    assert all(len(ln) <= FC.EXTRAS_LINE_CHARS for ln in lines)
    assert lines == FC.preservation_extras(HEDGE_SRC, legal=True)  # 결정적


def test_extras_is_bounded_and_empty_for_plain_text():
    assert FC.preservation_extras("그냥 글이다.") == []
    many = " ".join(
        f"{w} 일이 있다."
        for w in (
            "다소",
            "약간",
            "매우",
            "아주",
            "전혀",
            "거의",
            "일부",
            "대체로",
            "주로",
            "상당히",
            "비교적",
            "때로",
        )
    )
    lines = FC.preservation_extras(many)
    assert len(lines) <= FC.EXTRAS_MAX_LINES and all(
        len(ln) <= FC.EXTRAS_LINE_CHARS for ln in lines
    )
    assert sum(ln.count("「") for ln in lines) <= FC.EXTRAS_MAX_LINES * FC.EXTRAS_PER_LINE


def test_preservation_checklist_default_is_unchanged_and_extras_is_opt_in():
    base = FC.preservation_checklist(HEDGE_SRC)
    with_extras = FC.preservation_checklist(HEDGE_SRC, extras=True)
    assert base == FC.preservation_checklist(HEDGE_SRC, extras=False)
    assert set(base) < set(with_extras) and len(with_extras) > len(base)


def test_checklist_block_carries_extras_and_value_instruction():
    blk = RQ.checklist_block("이 사건은 대체로 야간에 일어난 것으로 알려져 있다. 기간은 3년이다.")
    assert "<보존 목록>" in blk and "정도어·완곡 표현" in blk and "대체로" in blk and "3년" in blk
    assert "하나도 빠짐없이" in blk and "새로 세어 쓰지 않습니다" in blk
    assert RQ.checklist_block("그냥 글이다.") == ""
    legal = RQ.checklist_block("제1조 「갑」을 「을」로 한다.", legal=True)
    assert "법령 문언" in legal and "개정 문언" in legal
    assert "개정 문언" not in RQ.checklist_block("제1조 「갑」을 「을」로 한다.", legal=False)


# ───────────────────────────── 5 문체별 판정 지시 ─────────────────────────────


def test_judge_prompt_carries_style_and_skill_defines_allowances():
    tpl = U.prompt_template(U.PROMPT_JUDGE_ID)
    assert U.PROMPT_JUDGE_ID == "rj-9" and "{style}" in tpl and "문체별 허용" in tpl
    text = tpl.format(
        unit_id="u#1",
        style="structured_summary",
        source="원",
        candidate="후",
        c1_summary="요약",
        aligned_pairs="짝 1: …",  # 판 2.14 문장 맞대기 자리
        pair_count="1",
    )
    assert "문체: structured_summary" in text
    body = G.load_skill(U.SKILLS_DIR, "rj-base")
    assert body.version == 10
    sec = body.body.split("## 문체별 허용", 1)[1].split("## 절차", 1)[0]
    for style in ("explanatory", "plain_language", "structured_summary", "quoted_explain"):
        assert f"`{style}`" in sec, style
    # 구조 요약: 글머리표·소제목 허용, 번호 목록·원문에 없는 해석은 여전히 false
    assert "허용" in sec and "번호 목록" in sec and "해석·결론·평가·사실" in sec
    # 나머지 여섯 항목은 문체와 무관하게 엄격하다는 문장(판 2.13 — 점검 목록 일곱 항목)
    assert "여섯 항목" in sec and "똑같이 엄격" in sec


def test_law_judge_skill_describes_quote_then_restatement():
    sk = G.load_skill(U.SKILLS_DIR, "rj-law-verbatim")
    assert sk.version == 5  # 판 2.13: 여덟 줄 → 세 줄
    for phrase in (
        "풀이 허용 범위",
        "덧붙임이 아닙니다",
        "false",
        "원문에 없는 조건",
        "인용한 같은 말이 풀이에서 한 번 더",
    ):
        assert phrase in sk.body, phrase
    assert sum(1 for ln in sk.body.splitlines() if ln.startswith("- ")) == 3, "세 줄만 남김"


def test_quoted_explain_gen_skill_drops_mechanical_template():
    sk = G.load_skill(U.SKILLS_DIR, "rp-law-quoted-explain")
    assert sk.version == 7  # 판 2.12
    assert "풀이:" in sk.body  # 「풀이:」 를 쓰지 말라는 설명에 나옴
    code_block = sk.body.split("```", 2)[1]
    assert "라고 정한다" not in code_block and "풀이:" not in code_block
    ex = sk.body.split("답: `", 1)[1].split("`", 1)[0]
    assert "「" in ex and "라고 정한다" not in ex and "풀이:" not in ex


def test_quoted_explain_skill_example_passes_c1():
    sk = G.load_skill(U.SKILLS_DIR, "rp-law-quoted-explain")
    src = sk.body.split("원문: `", 1)[1].split("`", 1)[0]
    ex = sk.body.split("답: `", 1)[1].split("`", 1)[0]
    res = FC.run_checks(src, ex, legal_quoted=True, speech_level="handa", style="quoted_explain")
    assert [r.check for r in res if r.failed] == [], [(r.check, r.detail) for r in res if r.failed]


def test_structured_summary_skill_bumped_and_limits_headings():
    sk = G.load_skill(U.SKILLS_DIR, "rp-style-structured-summary")
    assert sk.version == 5 and "이름" in sk.body and "해석·결론·평가" in sk.body  # 판 2.11
    base = G.load_skill(U.SKILLS_DIR, "rp-base")
    assert (
        base.version == 7
        and "보존 목록" in base.body
        and "개수를 세어 새 수를 쓰지 않습니다" in base.body
    )


# ───────────────────────────── 6 판정 탈락 피드백 ─────────────────────────────

UNIT_SRC = "제5조 신고는 30일 이내에 하여야 한다. 다만, 예외가 있다. 신고하지 아니한 때에는 과태료를 부과한다."


def _unit(style: str):
    return SimpleNamespace(style=style, text=UNIT_SRC)


def _jo(items_false=(), reasons=("fact_added",), quotes=None, outcome="fail"):
    cl = [{"item": it, "ok": it not in items_false} for it in T.RJ_CHECKLIST_V2]
    q = (
        quotes
        if quotes is not None
        else [{"claim": "신고 기한", "quote": "신고는 30일 이내에 하여야 한다", "found": True}]
    )
    res = G.JudgeResult("fail", list(reasons), q, True, outcome, cl)
    return G.JudgeOutcome(res, ["k1"], 2, [], "ok")


def test_c2_feedback_is_style_aware_and_points_to_source_spans():
    draft = "초안 글이다."
    fb_s = RQ.c2_feedback_of(_unit("structured_summary"), _jo(("nothing_added",)), draft)
    assert fb_s.startswith("[재시도 피드백]") and "검수자가 다음 이유로 탈락" in fb_s
    assert (
        "글머리표(-)와 짧은 소제목은 쓰되" in fb_s
        and "소제목은 원문의 제목이나 원문 낱말로만 짓고" in fb_s
    )
    fb_q = RQ.c2_feedback_of(_unit("quoted_explain"), _jo(("nothing_added",)), draft)
    assert "인용 뒤에 이어 쓴 풀이" in fb_q and "글머리표" not in fb_q
    fb_e = RQ.c2_feedback_of(_unit("explanatory"), _jo(("nothing_added", "facts_kept")), draft)
    assert "원문에 없는 결론·평가·추측" in fb_e and "빠진 문장·항목" in fb_e
    # 근거 인용과 위치(원문 앞에서 N% 지점)
    assert (
        "신고는 30일 이내에 하여야 한다" in fb_e and "원문 앞에서 약" in fb_e and "% 지점" in fb_e
    )
    # 지난 초안·지적된 곳만 고치라는 안내
    assert "<지난초안>\n초안 글이다.\n</지난초안>" in fb_e and "지적된 곳만 고쳐" in fb_e
    # 판정이 낸 점검 항목만(통과 항목의 안내는 없음)
    assert "숫자·날짜" not in fb_e and RQ.ITEM_LABEL["nothing_added"] in fb_e
    assert fb_e == RQ.c2_feedback_of(
        _unit("explanatory"), _jo(("nothing_added", "facts_kept")), draft
    )


def test_c2_feedback_falls_back_to_reasons_and_skips_non_verdict_outcomes():
    jo = _jo(items_false=(), reasons=("law_text_altered",))
    fb = RQ.c2_feedback_of(_unit("explanatory"), jo, "초안")
    assert fb and "법령 인용 글자가 바뀌었습니다" in fb
    for oc in ("c2.parse", "c2.quote_missing", "c2.no_quote", "c2.judge_incomplete", "pass"):
        assert (
            RQ.c2_feedback_of(_unit("explanatory"), _jo(("facts_kept",), outcome=oc), "초안")
            is None
        ), oc
    assert RQ.c2_feedback_of(_unit("explanatory"), _jo(("facts_kept",)), "  ") is None
    # 못 찾은 인용은 피드백에 넣지 않음
    miss = [{"claim": "x", "quote": "원문에 없는 말 ZZZ", "found": False}]
    assert "ZZZ" not in RQ.c2_feedback_of(
        _unit("explanatory"), _jo(("facts_kept",), quotes=miss), "초안"
    )


def test_c2_feedback_is_bounded():
    quotes = [
        {"claim": "주장" * 40, "quote": "신고는 30일 이내에 하여야 한다" * 30, "found": False}
    ] + [
        {"claim": f"c{i}", "quote": "신고는 30일 이내에 하여야 한다", "found": True}
        for i in range(20)
    ]
    fb = RQ.c2_feedback_of(
        _unit("explanatory"), _jo(tuple(T.RJ_CHECKLIST_V2), quotes=quotes), "x" * 10
    )
    head = fb.split("\n위 지적된 곳만", 1)[0]
    assert len(head) <= RQ.C2_FB_MAX_CHARS
    assert head.count("  · ") <= RQ.C2_FB_QUOTES


# ───────────────────────────── 7 상태 기계 — C2 되돌림 재시도 ─────────────────────────────


def _run(c2_outcomes, *, c1_failures=(), with_c2=True, parse=None):
    """상태 기계를 대역 칸으로 돌림. c2_outcomes = 판정 호출마다의 outcome 목록, c1_failures = 생성 시도마다 C1 탈락 여부."""
    calls = {"gen": 0, "judge": 0, "fb": []}
    judged = iter(c2_outcomes)

    async def gen(attempt, fb):
        calls["gen"] += 1
        calls["fb"].append(fb)
        return G.GenAttempt(text=f"글 {attempt}입니다.", call_keys=[f"g{attempt}"], n_calls=1)

    def c1(g, text):
        i = calls["gen"] - 1
        bad = i < len(c1_failures) and c1_failures[i]
        return G.C1Result({}, [{"check": "rp.numbers", "detail": "x"}] if bad else [])

    async def judge(text, res):
        calls["judge"] += 1
        oc = next(judged)
        verdict = {"pass": "pass", "fail": "fail"}.get(oc)
        r = G.JudgeResult(verdict, [] if oc == "pass" else ["fact_added"], [], oc == "pass", oc)
        return G.JudgeOutcome(r, [f"j{calls['judge']}"], 1, [])

    def fb_c1(res, g):
        return "C1 피드백"

    def fb_c2(jo, text):
        return "C2 피드백:" + text

    out = asyncio.run(
        G.run_state_machine(
            "u#1",
            source="원문",
            gen=gen,
            c1=c1,
            judge=judge,
            unit_key=lambda a, f: f"key{a}",
            feedback=fb_c1,
            c2_feedback=fb_c2 if with_c2 else None,
        )
    )
    return out, calls


def test_state_machine_default_has_no_c2_retry_and_old_ledger_shape():
    out, calls = _run(["fail"], with_c2=False)
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c2", ["c2.verdict_fail"])
    assert calls["gen"] == 1 and len(out.attempts) == 1
    assert set(out.attempts[0]) == {
        "attempt",
        "unit_key",
        "call_keys",
        "c1",
        "c1_failed",
        "cleanup",
        "text_sha256",
    }  # 새 칸 없음 — 옛 장부 바이트 그대로
    out2, calls2 = _run(["pass"], with_c2=False)
    assert (
        out2.status == "generated"
        and calls2["gen"] == 1
        and "retry_trigger" not in out2.attempts[0]
    )


def test_state_machine_c2_retry_recovers_with_fresh_judgement():
    out, calls = _run(["fail", "pass"])
    assert out.status == "generated" and calls["gen"] == 2 and calls["judge"] == 2
    assert (
        calls["fb"][0] is None and calls["fb"][1] == "C2 피드백:글 0입니다."
    )  # 지난 초안이 피드백에 실림
    a0, a1 = out.attempts
    assert a0["c2"]["outcome"] == "fail" and "c2" not in a1
    assert a1["retry_trigger"] == "c2" and "retry_trigger" not in a0
    assert out.c2["outcome"] == "pass" and out.c2["call_keys"] == [
        "j2"
    ]  # 최종 판정은 재시도 글의 것
    assert out.text == "글 1입니다." and out.judge_calls == 2 and out.gen_calls == 2


def test_state_machine_second_judge_failure_ends_without_third_generation():
    out, calls = _run(["fail", "fail"])
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c2", ["c2.verdict_fail"])
    assert calls["gen"] == 2 and calls["judge"] == 2  # 단위당 생성 합쳐 2번을 넘지 않음
    assert out.attempts[0]["c2"]["outcome"] == "fail" and out.c2["call_keys"] == ["j2"]


@pytest.mark.parametrize(
    "oc", ["c2.parse", "c2.quote_missing", "c2.no_quote", "c2.judge_incomplete"]
)
def test_state_machine_no_c2_retry_for_judge_side_problems(oc):
    out, calls = _run([oc])
    assert out.status == "check_failed" and out.stage == "c2" and out.reasons == [oc]
    assert calls["gen"] == 1 and "c2" not in out.attempts[0]


def test_state_machine_c1_retry_uses_the_one_retry_so_c2_failure_is_final():
    out, calls = _run(["fail"], c1_failures=[True, False])
    assert out.stage == "c2" and calls["gen"] == 2 and calls["judge"] == 1
    assert out.attempts[1]["retry_trigger"] == "c1" and "c2" not in out.attempts[0]
    ok, calls_ok = _run(["pass"], c1_failures=[True, False])
    assert ok.status == "generated" and calls_ok["fb"][1] == "C1 피드백"


def test_state_machine_c2_retry_draft_failing_c1_is_a_c1_failure():
    out, calls = _run(["fail"], c1_failures=[False, True])
    assert (out.status, out.stage) == ("check_failed", "c1") and out.reasons == ["rp.numbers"]
    assert out.c2 is None and out.attempts[0]["c2"]["outcome"] == "fail"
    assert (
        calls["gen"] == 2 and calls["judge"] == 1
    )  # 재시도 글이 C1 에서 떨어져 두 번째 판정은 없음


def test_state_machine_transport_failure_on_c2_retry_is_recorded():
    async def gen(attempt, fb):
        if attempt == 1:
            raise G.TransportFailure("transport", "boom")
        return G.GenAttempt(text="글", call_keys=["g"], n_calls=1)

    async def judge(text, res):
        return G.JudgeOutcome(
            G.JudgeResult("fail", ["fact_added"], [], False, "fail"), ["j"], 1, []
        )

    out = asyncio.run(
        G.run_state_machine(
            "u#1",
            source="s",
            gen=gen,
            c1=lambda g, t: G.C1Result({}, []),
            judge=judge,
            unit_key=lambda a, f: "k",
            feedback=lambda r, g: "x",
            c2_feedback=lambda jo, t: "fb",
        )
    )
    assert out.status == "gen_failed" and out.reasons == ["transport"]
    assert out.attempts[1]["retry_trigger"] == "c2" and out.attempts[0]["c2"]["outcome"] == "fail"


def test_c2_dict_matches_final_c2_shape():
    jo = _jo(("facts_kept",))
    d = G.c2_dict(jo)
    assert set(d) >= {
        "verdict",
        "reasons",
        "quotes",
        "quotes_ok",
        "call_keys",
        "judge_skills",
        "outcome",
        "checklist",
    }


# ───────────────────────────── 8 정체성 — 꺼 두면 옛 바이트 ─────────────────────────────


def test_params_for_drops_c2_retry_when_false_and_keeps_it_when_true():
    base = {"seed": 1}
    off = cli.params_for(RephraseParams.model_validate({**base}), "generate", "fake")
    off2 = cli.params_for(
        RephraseParams.model_validate({**base, "c2_retry": False}), "generate", "fake"
    )
    on = cli.params_for(
        RephraseParams.model_validate({**base, "c2_retry": True}), "generate", "fake"
    )
    assert "c2_retry" not in off and off == off2 and on["c2_retry"] is True
    assert "c2_retry" not in cli.params_for(
        RephraseParams.model_validate({**base, "c2_retry": True}), "compare", "fake"
    )
    with pytest.raises(Exception):  # noqa: B017 — extra="forbid"
        RephraseParams.model_validate({"c2_retrry": True})
