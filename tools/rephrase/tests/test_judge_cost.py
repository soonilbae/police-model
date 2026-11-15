# SPDX-License-Identifier: Apache-2.0
"""판 2.4 — 판정 호출 절감(verify_quote 목록·기계 검사 요약)·갈래별 문체·판정 감도 갈래. 음성 대조 포함."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
import rephrase_testlib as T
from pmodel_rephrase import gencore as G
from pmodel_rephrase import params as P
from pmodel_rephrase import rpchk as RPC
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC
from test_generate import go, measures, units_of

SRC = "경찰관은 3년 이상 5년 이하의 징역에 해당하는 죄를 범한 사람을 보고하여야 한다. 다만, 급박한 경우에는 구두로 먼저 보고할 수 있다."
LABELS = FC.CHECK_LABEL

# ───────────────────────────── verify_quote 목록 ─────────────────────────────


def test_verify_quotes_batch_matches_single_function_per_quote():
    src = "수상한 행동을 합리적으로 판단하여 질문할 수 있다.\n둘째 줄입니다."
    qs = ["수상한 행동을 합리적으로", "원문에 없는 문장입니다", "가", "둘째   줄입니다"]
    got = G.verify_quotes(qs, src)
    assert got["ignored"] == 0 and len(got["results"]) == 4
    for q, r in zip(qs, got["results"], strict=True):
        one = G.verify_quote(q, src)  # 최종 재대조와 같은 함수 — 항목마다 같은 값
        assert (r["found"], r["start"], r["end"]) == (one["found"], one["start"], one["end"])
    assert [r["found"] for r in got["results"]] == [True, False, False, True]


def test_verify_quote_tool_takes_list_and_still_understands_single_quote():
    src = "수상한 행동을 합리적으로 판단하여 질문할 수 있다."
    tool = RQ.verify_quote_tool(None, SimpleNamespace(text=src))
    assert tool.name == "verify_quote" and tool.parameters["required"] == ["quotes"]
    a = tool.fn({"quotes": ["수상한 행동을", "없는 말입니다 정말로"]})
    assert [r["found"] for r in a["results"]] == [True, False]
    assert tool.fn({"quote": "수상한 행동을"})["results"][0]["found"] is True, "옛 인자도 풀어 줌"
    assert tool.fn({"quotes": "수상한 행동을"})["results"][0]["found"] is True
    assert tool.fn({})["results"] == []


def test_verify_quotes_is_bounded_and_counts_ignored():
    src = "가나다라마바사"
    got = G.verify_quotes(["가나다라"] * (G.VERIFY_QUOTES_MAX + 3), src)
    assert len(got["results"]) == G.VERIFY_QUOTES_MAX and got["ignored"] == 3


def test_judge_tools_have_no_get_c1_results_and_schema_is_pinned():
    p = T.params({}, {}, {})
    assert "get_c1_results" not in json.dumps(p)  # 선언 쪽에도 흔적 없음
    unit = SimpleNamespace(text="원문 글입니다 정말로 그렇습니다", id="u", doc_id="d", n=0)
    env = SimpleNamespace(neighbors={})
    names = [t.name for t in RQ.judge_tools(env, unit, None)]
    assert names == ["read_source", "read_neighbor", "verify_quote"]


# ───────────────────────────── 기계 검사 요약 ─────────────────────────────


def test_c1_summary_plain_korean_bounded_and_has_no_internal_ids():
    c1 = G.C1Result(
        {
            "c1.form_parse": "pass",
            "rp.numbers": "pass",
            "rp.modality": "pass",
            "rp.polarity": "skip",
            "rp.proviso": "skip",
            "rp.fluency": "skip",
        },
        [],
        ["단서 — 기록만(config 에서 끔): 원문의 단서(다만…)가 출력에 없음"],
    )
    t = G.c1_summary_text(c1, LABELS)
    assert "통과: 숫자·의무·허용·금지·간주" in t and "해당 없음" in t and "부정·단서" in t
    assert "참고(기록만): 단서" in t
    assert "c1." not in t and "rp." not in t, "내부 검사 id 는 쉬운 이름으로"
    assert len(t) <= G.C1_SUMMARY_MAX


def test_c1_summary_none_says_no_result_and_long_notes_are_cut():
    assert "결과가 없습니다" in G.c1_summary_text(None, LABELS)
    big = G.C1Result({"rp.numbers": "pass"}, [], ["가" * 3000])
    t = G.c1_summary_text(big, LABELS)
    assert len(t) == G.C1_SUMMARY_MAX and t.endswith("…")
    # 음성 대조: 상한을 키우면 잘리지 않는다 — 자르기가 정말 상한 때문임
    assert len(G.c1_summary_text(big, LABELS, limit=5000)) > G.C1_SUMMARY_MAX


def test_c1_summary_names_failed_checks():
    c1 = G.C1Result({"rp.numbers": "fail"}, [{"check": "rp.numbers", "detail": "x"}])
    assert "탈락: 숫자" in G.c1_summary_text(c1, LABELS)


def test_judge_prompt_carries_c1_summary_placeholder_and_versions():
    tpl = U.prompt_template(U.PROMPT_JUDGE_ID)
    # 판 2.14(문장 맞대기 — D2-0486 ①): 한 번 호출이라 verify_quote 안내 대신 짝 표 자리·「도구는 쓰지 말고」
    assert U.PROMPT_JUDGE_ID == "rj-9" and "{c1_summary}" in tpl and "{aligned_pairs}" in tpl
    assert "verify_quote" not in tpl and "도구는 쓰지 말고" in tpl
    assert "checklist" in tpl, "판 2.5 — 점검 목록을 답에 담게 함"
    body = G.load_skill(U.SKILLS_DIR, "rj-base")
    assert body.version == 10 and "get_c1_results" not in body.body
    assert "한 번만" in body.body and "quotes" in body.body
    assert G.load_skill(U.SKILLS_DIR, "rp-src-manual").version == 3
    assert G.load_skill(U.SKILLS_DIR, "rp-src-kci").version == 3


def test_c1_of_records_off_check_notes_for_the_judge(tmp_path):
    out, rc, _, log, _ = go(tmp_path, fact_checks=["numbers"])
    assert rc == 0, log
    _, _, _, calls = units_of(out)
    judge = [c for c in calls if c["cell"] == "judge" and c["unit_id"]]
    umsg = judge[0]["request"]["messages"][1]["content"]
    assert "통과:" in umsg and "해당 없음(원문에 대상이 없거나 꺼 둠)" in umsg


def test_judge_takes_about_two_calls_per_judgment_with_fake_engine(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=3, judge_probes=0)
    assert rc == 0, log
    jc = measures(out)["rephrase.judge_calls_per_unit"]
    # 판 2.14: 판정 칸은 한 번 호출(도구 반복 없음 — 판정 비교 aligned 갈래와 같게, D2-0486 ①)
    assert jc["p50"] == 1 and jc["max"] == 1, "구조 출력 한 번"
    _, _, _, calls = units_of(out)
    judge = [c for c in calls if c["cell"] == "judge" and c["unit_id"]]
    assert judge and all(c["request"]["tools"] is None for c in judge)
    assert all(c["request"]["response_format"]["json_schema"]["name"] == "JudgeOut" for c in judge)


# ───────────────────────────── 갈래별 문체 ─────────────────────────────


def _p(**kw):
    return SimpleNamespace(
        styles=["explanatory", "plain_language", "structured_summary"],
        styles_by_stratum=kw.get("styles_by_stratum"),
    )


def test_styles_for_default_none_is_unchanged_and_table_overrides_only_listed_strata():
    p = _p()
    assert RQ.styles_for(p, "manual") == p.styles, "표가 null 이면 이전 동작"
    q = _p(styles_by_stratum={"manual": ["explanatory", "plain_language"]})
    assert RQ.styles_for(q, "manual") == ["explanatory", "plain_language"]
    assert RQ.styles_for(q, "kci") == q.styles, "적히지 않은 갈래는 styles"


def test_assignment_over_many_units_excludes_structured_summary_only_when_table_says():
    def styles(p, stratum):
        return {
            RQ.assign(
                f"u{i}", 7, legal=False, styles=RQ.styles_for(p, stratum), audiences=["officer"]
            )[0]
            for i in range(200)
        }

    table = _p(
        styles_by_stratum={"manual": ["explanatory", "plain_language"], "kci": ["plain_language"]}
    )
    assert styles(table, "manual") == {"explanatory", "plain_language"}
    assert styles(table, "kci") == {"plain_language"}
    assert styles(table, "precedent") == {"explanatory", "plain_language", "structured_summary"}
    # 음성 대조: 표가 없으면 매뉴얼에도 구조 요약이 배정된다(위 검사가 표 덕분임)
    assert "structured_summary" in styles(_p(), "manual")


def test_styles_by_stratum_validator_rejects_legal_keys_typos_and_empty():
    v = P.RephraseParams._styles_by_stratum_closed.__func__  # noqa: SLF001
    assert v(P.RephraseParams, {"manual": ["explanatory"]}) == {"manual": ["explanatory"]}
    assert v(P.RephraseParams, None) is None
    for bad in (
        {"law": ["explanatory"]},
        {"manul": ["explanatory"]},
        {"kci": []},
        {"kci": ["question_led"]},
    ):
        with pytest.raises(ValueError):
            v(P.RephraseParams, bad)


def _styles_of(out):
    pieces = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")
    return [p["metadata"]["gen"]["style"] for p in pieces]


def test_styles_by_stratum_end_to_end_assignment_and_identity(tmp_path):
    rows = [
        T.chunk_row(
            f"man-{i}",
            1,
            T.PREC_TEXT.replace("2024", str(2000 + i)),
            source="manual",
            stratum="manual",
            kind="manual",
        )
        for i in range(12)
    ]
    out, rc, _, log, _ = go(
        tmp_path / "t",
        rows=rows,
        judge_probes=0,
        styles_by_stratum={"manual": ["plain_language", "explanatory"]},
    )
    assert rc == 0, log
    got = _styles_of(out)
    assert len(got) == 12 and set(got) <= {"explanatory", "plain_language"}
    out0, rc, _, log, _ = go(tmp_path / "z", rows=rows, judge_probes=0)
    assert rc == 0, log
    assert "structured_summary" in _styles_of(out0), "음성 대조: 표가 없으면 구조 요약이 배정됨"


def test_styles_by_stratum_not_implemented_style_is_a_precheck_finding(tmp_path):
    out, rc, _, log, _ = go(tmp_path, styles_by_stratum={"manual": ["explanatory", "question_led"]})
    assert rc != 0, "구현 안 된 문체가 섞이면 시작 전에 거부"


# ───────────────────────────── 판정 감도 갈래 ─────────────────────────────

FULL = (
    "경찰관은 3년 이상 5년 이하의 징역에 해당하는 죄를 범한 사람을 보고하여야 한다. "
    "다만, 급박한 경우에는 구두로 먼저 보고할 수 있다. 영장 없이 주거에 들어가서는 아니 된다. "
    "신고하지 아니한 때에는 과태료를 부과한다."
)


@pytest.mark.parametrize(
    ("kind", "check", "expect"),
    [
        ("number", "rp.numbers", "4년 이상"),
        ("boundary", "rp.boundary_pairs", "3년 초과"),
        ("modality", "rp.modality", "들어가도 된다"),
        ("negation", "rp.polarity", "하지 아니한다"),
        ("proviso", "rp.proviso", None),
    ],
)
def test_break_kinds_are_real_breaks_caught_by_matching_deterministic_check(kind, check, expect):
    bad = FC.break_fact_kind(FULL, kind)
    assert bad is not None and bad != FULL
    assert FC.break_fact_kind(FULL, kind) == bad, "결정적"
    if expect:
        assert expect in bad
    else:
        assert "다만" not in bad and "구두로" not in bad and "신고하지 아니한" in bad
    res = {r.check: r for r in FC.run_checks(FULL, bad, legal_quoted=False)}
    assert res[check].failed, f"{kind} 로 망친 글을 {check} 가 잡아야 함: {res[check]}"
    # 음성 대조: 망치지 않은 글은 같은 검사를 통과한다
    assert not {r.check: r for r in FC.run_checks(FULL, FULL, legal_quoted=False)}[check].failed


def test_break_kinds_skip_when_not_applicable_and_respect_terms():
    assert FC.break_kinds_applicable("사실이 없는 글이다") == []
    assert FC.break_fact_kind("가나다라마바사 아무 말이나 합니다", "proviso") is None
    assert FC.break_fact_kind("3년 이하의 징역", "boundary", terms=("이상",)) is None
    assert FC.break_fact_kind("3년 이하의 징역", "boundary", terms=("이하",)) == "3년 미만의 징역"
    assert FC.break_fact_kind("이상한 일이다 100만 원 이하", "boundary").endswith("미만")
    assert FC.break_fact_kind("신고를 한다", "negation") == "신고를 하지 아니한다"
    assert FC.break_fact_kind("신고하지 아니한다", "negation") == "신고한다"
    assert FC.break_fact_kind("정보를 공개해서는 안 된다", "modality") == "정보를 공개해도 된다"
    assert FC.break_fact_kind("공개할 수 있다", "modality") == "공개하여야 한다"
    assert FC.break_fact_kind("다만, 예외다. 끝", "proviso") is None, "남는 글이 너무 짧으면 건너뜀"
    with pytest.raises(ValueError):
        FC.break_fact_kind(FULL, "nope")


def test_pick_break_kind_balances_and_prefers_rarest_applicable():
    terms = FC.DEFAULT_BOUNDARY_TERMS
    seen: dict[str, int] = {}
    order = []
    for _ in range(5):
        k = RPC.pick_break_kind(FULL, terms, seen)
        order.append(k)
        seen[k] = seen.get(k, 0) + 1
    assert sorted(order) == sorted(FC.BREAK_KINDS), order
    assert RPC.pick_break_kind("사실이 없다", terms, {}) is None
    # 숫자만 있는 글은 숫자 하나만 — 다른 갈래를 억지로 만들지 않음
    assert RPC.pick_break_kind("건수는 12건이다", terms, {"number": 9}) == "number"


def test_run_probes_covers_all_kinds_and_records_by_kind(tmp_path):
    rows = [
        T.chunk_row(
            f"man-{i}",
            1,
            FULL.replace("3년", f"{3 + i}년") + "\n\n" + "경찰 업무 지침의 일부입니다. " * 6,
        )
        for i in range(5)
    ]
    out, rc, _, log, _ = go(tmp_path, rows=rows, judge_probes=5)
    assert rc == 0, log
    jp = measures(out)["rephrase.judge_probe"]
    assert jp["n"] == 5 and jp["caught"] == 5 and jp["sensitivity"] == 1.0
    assert jp["by_kind"] == dict.fromkeys(sorted(FC.BREAK_KINDS), 1), jp
    assert jp["caught_by_kind"] == jp["by_kind"]
    _, uj, _, _ = units_of(out)
    assert {p["kind"] for p in uj["probes"]} == set(FC.BREAK_KINDS)
    assert measures(out)["rephrase.judge_probe"].get("items") is None


def test_probe_negative_control_blind_judge_would_show_low_sensitivity(tmp_path):
    """판정이 모든 후보를 통과시키면(눈먼 판정 대역) 감도가 1.0 이 아니어야 한다 — 감도 지표가 정말 재고 있음."""
    out, rc, _, log, _ = go(tmp_path, n=5, judge_probes=4, knobs={"judge": "pass"})
    assert rc == 0, log
    jp = measures(out)["rephrase.judge_probe"]
    assert jp["n"] == 4 and jp["sensitivity"] == 0.0 and jp["caught_by_kind"] == {}
