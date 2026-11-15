# SPDX-License-Identifier: Apache-2.0
"""판 3.2 시험 — 독립 감사 판 9(두 감사자)가 가리킨 세 가지 고침.

① 응용 = 상황의 값이 규칙의 기준을 충족하는지의 **적용 판단**(코드가 상황 값·「예/아니오」 정답을 정함). 「상황만 씌운 조문 회상」(감사 12 중 10)은 C1 에서 탈락.
② 외국어 원문 조각에서도 질문·진술은 한국어(Q022). ③ 거짓 진술의 바꾼 이름은 같은 조각 안에서만(Q024). 겸해서 값싸게 잡히는 Q008(다른 규칙의 개정 문안)·Q030(형제 호 참조).

음성 대조는 「옛 검사는 통과시키고 새 검사는 거르는」 꼴로 보임(옛 `application_problem`·`language_purity`·`foreign_script`·`sentence_low_value` 가 아직 있음)."""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

import pytest
import qagen_testlib as T
from pmodel_qagen import feedback as FB
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U
from pmodel_qagen._vendor.pmodel_gen import factcheck as FC

AUDIT9 = Path("/DATA/police-model/work/p3-baseline/audit9")


def _spec(sentence: str, span: str):
    s0 = sentence.index(span)
    return K.compare_spec(sentence, s0, s0 + len(span))


# ───────────────────────────── ① 비교 기준 읽기 ─────────────────────────────


@pytest.mark.parametrize(
    "sentence,span,op,rule",
    [
        ("경찰서장은 민원을 접수일부터 7일 이내에 처리하여야 한다.", "7일", "le", "7일 이내"),
        (
            "분야별 책임자는 알게 된 때에는 72시간 이내에 통지하여야 한다.",
            "72시간",
            "le",
            "72시간 이내",
        ),
        ("신고인은 집회 개시일 3일 전까지 신고하여야 한다.", "3일", "ge_before", "3일 전까지"),
        (
            "감사계획을 수립하여 감사실시 예정일 전 15일까지 감사관에게 통보하여야 한다.",
            "15일",
            "ge_before",
            "15일 전까지",
        ),
        ("위원은 3명 이상으로 구성하여야 한다.", "3명", "ge", "3명 이상"),
        ("신청인은 만 19세 미만이어서는 아니 된다.", "19세", "lt", "19세 미만"),
        ("징수액이 1,000원 초과인 경우에는 납부하여야 한다.", "1,000원", "gt", "1,000원 초과"),
        ("제출은 접수일까지 하여야 하고 보완은 5일까지 할 수 있다.", "5일", "le", "5일 까지"),
    ],
)
def test_compare_spec_reads_value_unit_and_direction(sentence, span, op, rule):
    sp = _spec(sentence, span)
    assert sp is not None and sp["op"] == op
    assert sp["rule"].replace(" ", "") == rule.replace(" ", "")


@pytest.mark.parametrize(
    "sentence,span,why",
    [
        ("임기는 2년으로 하되 재위촉할 수 있다.", "2년", "경계어 없는 값"),
        ("3월 5일 이내에 신고하여야 한다.", "5일", "날짜"),
        ("2024년 이내에 처리하여야 한다.", "2024년", "연도"),
        ("예정일 전 7일 이내에 신고하여야 한다.", "7일", "방향 모호(전 N일 이내)"),
        ("7일 이내에 처리하되 다만 연장할 수 있다.", "7일", "단서 있는 문장"),
        ("3일 이상 7일 이내에 신청하여야 한다.", "7일", "경계 값이 둘"),
        ("요 마크는 3분 이내에 사라지기도 한다.", "3분", "규범 문장이 아님(현상 서술)"),
        ("전화는 112로 하여야 한다.", "112", "단위 없음"),
    ],
)
def test_compare_spec_refuses_ambiguous_rules(sentence, span, why):
    assert _spec(sentence, span) is None, why


def test_pick_situation_label_matches_comparison_for_every_operator_and_is_deterministic():
    seen_yes = seen_no = 0
    for op, word in (
        ("le", "이내"),
        ("lt", "미만"),
        ("ge", "이상"),
        ("gt", "초과"),
        ("ge_before", "전까지"),
    ):
        for n in (1, 2, 7, 15, 72, 1000):
            spec = {
                "n": n,
                "n_text": str(n),
                "unit": "일",
                "op": op,
                "word": word,
                "rule": f"{n}일 {word}",
            }
            for k in range(12):
                a = K.pick_situation(spec, "규칙은 31일 이내에 한다.", f"app:{k}:c@0-1")
                b = K.pick_situation(spec, "규칙은 31일 이내에 한다.", f"app:{k}:c@0-1")
                assert a == b, "결정적"
                if a is None:
                    continue
                assert a["x"] != n and a["x"] >= 1 and a["x"] != 31, (
                    "N 이나 규칙 문장의 수와 같은 값은 쓰지 않음"
                )
                assert a["fits"] is K.compare_holds(op, a["x"], n)
                assert a["label"] == ("예" if a["fits"] else "아니오")
                assert a["x_text"] == f"{a['x']}일"
                seen_yes += a["fits"]
                seen_no += not a["fits"]
    assert seen_yes > 20 and seen_no > 20, "예·아니오가 모두 나옴(한쪽으로 쏠리지 않음)"
    # 음성 대조 — 비교 함수가 한 칸만 틀려도 라벨이 거꾸로(이내 ↔ 미만은 경계 값에서 갈림)
    assert K.compare_holds("le", 7, 7) and not K.compare_holds("lt", 7, 7)
    assert K.compare_holds("ge", 3, 3) and not K.compare_holds("gt", 3, 3)


def test_application_explanation_states_rule_value_and_situation_value():
    spec = _spec("경찰서장은 민원을 접수일부터 7일 이내에 처리하여야 한다.", "7일")
    app = K.pick_situation(spec, "…", "app:1:c@0-1")
    assert app is not None
    txt = K.application_explanation(app)
    assert txt.startswith(app["label"] + ".") and "「7일 이내」" in txt and app["x_text"] in txt
    assert ("충족합니다" in txt) == app["fits"]


# ───────────────────────────── ① 적용 판단 점검(C1) ─────────────────────────────

SENT = "경찰서장은 민원을 접수일부터 7일 이내에 처리하여야 한다."
APP = K.pick_situation(_spec(SENT, "7일"), SENT, "app:0:c@0-1")
assert APP is not None
XT = APP["x_text"]
GOOD = f"시민안심 민원 처리 규칙 제6조에 따를 때, 경찰관 A 는 민원을 접수한 지 {XT} 만에 처리했다. 이는 규칙이 정한 처리 기한을 지킨 것에 해당합니까?"


def test_judgment_accepts_a_real_application_question():
    assert K.application_problem(GOOD, f"{SENT} {XT}") is None
    assert K.application_judgment_problem(GOOD, APP) is None
    # 한 문장(상황절 + 쉼표 + 질문)도 허용
    one = f"경찰관 A 가 민원을 접수한 지 {XT} 만에 처리한 경우, 이는 규칙이 정한 기한을 충족합니까?"
    assert K.application_judgment_problem(one, APP) is None


@pytest.mark.parametrize(
    "bad,key",
    [
        # 판 3.1 이 통과시키던 꼴 — 상황만 씌운 규칙 회상(감사 판 9 의 application_weak 꼴)
        (
            "경찰관 A 는 민원을 접수했다. 이때 A 가 민원을 처리해야 하는 기한은 접수일부터 얼마입니까?",
            "상황 값",
        ),
        # 상황 값은 있으나 값을 묻는 질문
        (
            f"경찰관 A 는 접수한 지 {XT} 만에 처리했다. 이때 규칙이 정한 처리 기한은 얼마입니까?",
            "예/아니오",
        ),
        # 규칙의 값(7일)이 질문에 노출
        (
            f"경찰관 A 는 접수한 지 {XT} 만에 처리했다. 처리 기한인 7일을 지킨 것에 해당합니까?",
            "규칙의 값",
        ),
        # 방향 뒤집힘(위반 여부)
        (
            f"경찰관 A 는 접수한 지 {XT} 만에 처리했다. 이는 규칙이 정한 기한을 위반한 것입니까?",
            "충족",
        ),
        # 충족 여부 낱말이 없음
        (f"경찰관 A 는 접수한 지 {XT} 만에 처리했다. 이는 담당 부서가 하는 일입니까?", "충족"),
        # 의문형이 아님
        (
            f"경찰관 A 는 접수한 지 {XT} 만에 처리했다. 이는 규칙이 정한 기한을 지킨 것에 해당한다.",
            "예/아니오",
        ),
    ],
)
def test_judgment_rejects_recall_costume_and_wrong_shapes(bad, key):
    why = K.application_judgment_problem(bad, APP)
    assert why and key in why, (bad, why)


def test_judgment_requires_an_application_with_a_comparison_negative_control():
    """옛 응용(코드가 상황 값을 정하지 않음)은 어떤 질문이든 적용 판단이 없음으로 탈락 — 옛 검사 `application_problem` 은 통과시킴."""
    recall = "경찰관 A 는 민원을 접수했다. 이 민원은 직접 처리해야 한다. 이때 처리 기한은 접수일부터 얼마입니까?"
    assert K.application_problem(recall, SENT) is None, "옛 검사는 통과(판 3.1)"
    why = K.application_judgment_problem(recall, None)
    assert why and "적용 판단" in why


def test_text_checks_use_the_judgment_check_and_state_value_is_not_a_new_fact():
    p, slots = _plan_manual()
    app = next(s for s in slots if s.form == "application")
    ctx = U.check_ctx(p, None, set(), {})
    xt = app.app["x_text"]
    good = (
        f"경찰관 A 는 기준일로부터 {xt} 만에 업무를 처리했다. 이는 규칙이 정한 기준을 충족합니까?"
    )
    ch, f, _ = U.text_checks(ctx, app, good)
    assert ch["qg.application_ok"] == "pass" and ch["qg.fact_preserve"] == "pass", f
    # 상황 값이 둘째 번 나와도(같은 값) 허용, 코드가 정하지 않은 다른 수는 여전히 「질문에만 있는 값」
    other = good.replace("업무를", "업무를 " + str(app.app["x"] + 1000) + "건")
    ch2, f2, _ = U.text_checks(ctx, app, other)
    assert ch2["qg.fact_preserve"] == "fail", f2


def _plan_manual():

    p = P.QagenParams.model_validate(
        {
            "min_chars": 100,
            "seed": 7,
            "forms": {"manual": ["value_question", "application"]},
            "forms_per_span": 2,
            "max_items_per_chunk": 4,
        }
    )
    row = T.chunk_row(
        "m-1", 1, T.MANUAL_TEXT, source="police_manual_md", stratum="manual", kind="manual"
    )
    cs = [U.make_chunk(row, None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    return p, next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots


def test_expected_answer_record_answer_and_prompt_for_a_compare_slot():
    _, slots = _plan_manual()
    app = next(s for s in slots if s.form == "application")
    assert app.expected_answer in ("예", "아니오") and app.expected_answer == app.app["label"]
    assert U.assistant_content(app).startswith(app.expected_answer + ". 규칙이 정한 기준은 「")
    prompt = U.user_prompt(app, None)
    assert app.app["x_text"] in prompt and f"정답: {app.expected_answer}" in prompt
    assert "<빈칸 문장>" not in prompt
    info = U.answer_info(app)
    assert info["label"] == app.expected_answer and info["application"]["rule"] == app.app["rule"]


def test_roundtrip_match_for_application_labels():
    for got, exp, ok in (
        ("예", "예", True),
        ("네", "예", True),
        ("예. 충족합니다", "예", True),
        ("아니오", "아니오", True),
        ("아니요", "아니오", True),
        ("충족하지 못합니다", "아니오", True),
        ("아니오", "예", False),
        ("예", "아니오", False),
        ("7일 이내", "예", False),
        ("", "예", False),
    ):
        assert K.roundtrip_match("application", got, exp) is ok, (got, exp)


def test_judge_checklist_v4_has_application_judgment_and_skills_describe_it():
    assert (*U.QJ_CHECKLIST_V3, "application_judgment") == U.QJ_CHECKLIST_V4
    assert U.JUDGE_SCHEMA["properties"]["checklist"]["items"]["properties"]["item"]["enum"][
        :8
    ] == list(U.QJ_CHECKLIST_V4)  # 판 3.5 — V5 = V4 + 둘
    base = G.load_skill(U.SKILLS_DIR, "qj-base")
    assert "`application_judgment`" in base.body and "열 항목" in base.body and base.version >= 9
    form = G.load_skill(U.SKILLS_DIR, "qj-form-application")
    assert (
        form.version >= 2
        and "application_judgment" in form.body
        and "상황 문장을 지워도" in form.body
    )
    # 점검 항목 하나가 false 면 fail — 응용이 회상이면 판정 통과 불가(음성 대조)
    src = SENT
    ok = {
        "checklist": [{"item": i, "ok": True} for i in U.QJ_CHECKLIST_V4],
        "verdict": "pass",
        "reasons": [],
        "quotes": [{"claim": "c", "quote": "접수일부터 7일 이내에 처리하여야 한다"}],
    }
    assert (
        G.check_judge(ok, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V4).outcome == "pass"
    )
    weak = {
        **ok,
        "checklist": [{**c, "ok": c["item"] != "application_judgment"} for c in ok["checklist"]],
    }
    r = G.check_judge(weak, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V4)
    assert r.outcome == "fail" and r.checklist_override
    # 옛 목록(V3)만 채운 판정은 새 목록에서 해석 실패
    old = {**ok, "checklist": [c for c in ok["checklist"] if c["item"] != "application_judgment"]}
    assert (
        G.check_judge(old, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V4).outcome
        == "c2.parse"
    )


def test_application_feedback_explains_the_judgment_shape():
    why = K.application_judgment_problem(
        "경찰관 A 는 민원을 접수했다. 이때 처리 기한은 얼마입니까?", APP
    )
    m = FB.explain("qg.application_ok", why or "", text="질문", span="7일 이내")[0]
    assert "충족" in m and "규칙의 값" in m and "예:" in m


# ───────────────────────────── ② 질문이 한국어 ─────────────────────────────

GERMAN = "Der Kampf für eine unabhängige Öffentlichkeit und die Abwehr des Mfs waren Schlüsselthemen des Widerstandes bis 1989."


def test_korean_check_rejects_a_foreign_language_question_that_old_checks_pass():
    # 옛 검사들은 독일어 조각의 독일어 질문을 통과시킴(감사 판 9 Q022) — 새 검사만 거름
    assert K.language_purity(GERMAN) is None
    assert FC.foreign_script(GERMAN, GERMAN) is None
    why = K.korean_problem(GERMAN, span="1989")
    assert why and "한국어가 아님" in why
    # 한국어 문장 속 영문 약어·고유명사·숫자는 통과
    for ok in (
        "DNA 검사로 확인한 경우 증거능력이 인정되는 요건은 무엇입니까?",
        "독일 Stasi 문서 공개를 둘러싼 시민운동이 1989년까지 이어졌다는 진술은 참입니까?",
        "112 신고를 접수한 경찰관은 무엇을 하여야 합니까?",
        "1989",
    ):
        assert K.korean_problem(ok) is None, ok
    # 참거짓은 정답 구절(원문 글 그대로)을 뺀 나머지로 봄 — 정답이 외국어 구절이어도 진술은 한국어면 통과
    assert (
        K.korean_problem("공개 문서에서 Stasi 의 폐지는 시민운동의 목표였다.", span="Stasi") is None
    )


def test_text_checks_fail_language_purity_for_a_non_korean_question_and_prompt_warns():
    p, slots = _plan_manual()
    su = next(s for s in slots if s.form == "value_question")
    ctx = U.check_ctx(p, None, set(), {})
    ch, f, _ = U.text_checks(
        ctx, su, "When must the police officer notify the reporter of the result in this case?"
    )
    assert ch["qg.language_purity"] == "fail"
    assert any("한국어가 아님" in x["detail"] for x in f if x["check"] == "qg.language_purity")
    # 정답 문장이 외국어면 프롬프트에 한국어 안내가 붙음 — 한국어 원문에는 없음(음성 대조)
    assert "한국어가 아닙니다" not in U.user_prompt(su, None)
    foreign = T.chunk_row(
        "doc-f", 1, GERMAN + " " + GERMAN + " " + GERMAN, source="kci", stratum="kci", kind="kci"
    )

    pf = P.QagenParams.model_validate(
        {
            "min_chars": 100,
            "seed": 7,
            "forms": {"kci": ["span_question", "value_question"]},
            "forms_per_span": 1,
            "max_items_per_chunk": 3,
        }
    )
    cs = [U.make_chunk(foreign, None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    plans = U.plan_slots(pf, cs, set(), {}, pool)
    fs = next(iter(plans.values())).slots
    if fs:  # 후보가 서는 경우에만 — 서면 한국어 안내가 있어야 함
        assert "한국어가 아닙니다" in U.user_prompt(fs[0], None)
    assert "**한국어로**" in U.prompt_template(U.PROMPT_GEN_ID)


# ───────────────────────────── ③ 거짓 진술은 같은 조각의 이름만 / 거를 문장 ─────────────────────────────

AMEND = (
    "## 부칙 <제1호, 2014. 10. 16.>\n\n"
    "제1조(시행일) 이 규칙은 2014년 10월 16일부터 적용한다.\n\n"
    "제2조(다른 규칙의 개정) 「경찰공무원 직장훈련 시행규칙」 별표 1 중 비고 제2호를 다음과 같이 한다.\n\n"
    "2. 부정행위자(대리참석, 허위기재 등)는 해당 훈련(사격훈련은 해당 훈련 포함 3년간) 불참 및 0점 처리한다.\n\n"
    "제3조(경과조치) 이 규칙 시행 전의 훈련은 종전의 규정에 따라 평가하여야 한다.\n"
)


def test_amendment_text_of_another_rule_is_not_a_candidate_of_this_rule():
    pos = AMEND.index("부정행위자")
    assert K.amends_other_law(AMEND, pos)
    assert not K.amends_other_law(AMEND, AMEND.index("종전의 규정"))
    assert not K.amends_other_law(AMEND, AMEND.index("시행일"))
    d: dict[str, int] = {}
    cs = K.extract_candidates(AMEND, stratum="admrule", drops=d)
    assert not [c for c in cs if AMEND[c.start : c.end] == "3년"], (
        "다른 규칙의 별표 내용이라 이 규칙의 값이 아님"
    )
    assert d.get("sentence:amends_other_law", 0) >= 1
    # 옛 거름(`sentence_low_value`)은 이 문장을 거르지 못함 — 음성 대조(감사 판 9 Q008)
    sent = next(AMEND[s:e] for s, e in K.sentence_spans(AMEND) if "부정행위자" in AMEND[s:e])
    assert K.sentence_low_value(sent, "admrule") is None
    # 법령 밖 갈래에서는 이 거름이 켜지지 않음
    assert [
        c for c in K.extract_candidates(AMEND, stratum="manual") if AMEND[c.start : c.end] == "3년"
    ]


SIB = (
    "## 제2조(적용례)\n\n대통령령 제1호의 개정규정은 다음 각 호의 구분에 따른 시험에 적용한다.\n\n"
    "1. 경찰간부후보생 공개경쟁선발시험과 제16조제4항제2호에 따른 경력경쟁채용시험: 2023년 1월 1일\n\n"
    "2. 제1호에 따른 시험을 제외한 시험: 2026년 1월 1일\n\n"
    "3. 제3조제1항제2호·제3호에 해당하는 분야는 최근 5년 이내 전문교육을 수료하여야 한다.\n"
)


def test_list_item_pointing_at_a_sibling_item_is_dropped_but_full_path_references_are_not():
    assert K.sibling_item_reference(SIB, SIB.index("제1호에 따른"))
    assert not K.sibling_item_reference(SIB, SIB.index("경찰간부후보생 공개"))
    assert not K.sibling_item_reference(SIB, SIB.index("제3조제1항제2호"))
    assert not K.sibling_item_reference("제1호에 따른 시험을 제외한 시험이다.", 0), (
        "목록 항목이 아니면 해당 없음"
    )
    d: dict[str, int] = {}
    cs = K.extract_candidates(SIB, stratum="law", drops=d)
    assert "2026년 1월 1일" not in {SIB[c.start : c.end] for c in cs}
    assert d.get("sentence:sibling_item_reference", 0) >= 1


# ───────────────────────────── 감사 판 9 재생 ─────────────────────────────


def _rd(name):
    return {json.loads(x)["id"]: json.loads(x) for x in (AUDIT9 / name).open(encoding="utf-8")}


@pytest.mark.skipif(not (AUDIT9 / "sheet.jsonl").exists(), reason="감사 판 9 시트가 이 장비에 없음")
def test_audit9_replay_new_checks_catch_the_flagged_items_and_drop_no_normal_one():
    sheet, key, la, lb = (
        _rd("sheet.jsonl"),
        _rd("key.jsonl"),
        _rd("labels_A.jsonl"),
        _rd("labels_B.jsonl"),
    )
    strata = {
        "admrul": "admrule",
        "law": "law",
        "police_manual": "manual",
        "police_textbook": "textbook",
        "kci": "kci",
        "precedent": "precedent",
    }
    caught: dict[str, list[str]] = {}
    for i, sh in sheet.items():
        m = re.search(r"@(\d+)-(\d+)", key[i]["unit_key"])
        a, b = int(m.group(1)), int(m.group(2))
        t, q = sh["chunk_text"], sh["question"]
        strat = strata.get(sh["source"], "textbook")
        why: list[str] = []
        if sh["form"] == "application" and K.application_judgment_problem(q, None):
            why.append("적용판단없음")
        if K.korean_problem(q, span=t[a:b] if sh["form"] == "truefalse" else None):
            why.append("한국어아님")
        if strat in ("law", "admrule") and K.amends_other_law(t, a):
            why.append("다른법령개정문안")
        if K.sibling_item_reference(t, a):
            why.append("형제호참조")
        if sh["form"] == "truefalse" and sh["answer"] == "거짓":
            c = next(
                (c for c in K.extract_candidates(t, stratum=strat) if (c.start, c.end) == (a, b)),
                None,
            )
            if c is not None and c.kind in K.TRUEFALSE_POOL_KINDS:
                sent = t[c.sent_start : c.sent_end]
                for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, sent, q).get_opcodes():
                    if (
                        tag == "replace"
                        and i1 <= a - c.sent_start < i2 + 1
                        and not K.answer_in_question(q[j1:j2], t)
                    ):
                        why.append("바꾼이름_조각밖")
        if why:
            caught[i] = why
    weak_both = {
        i
        for i in sheet
        if "application_weak" in la[i]["soft"] and "application_weak" in lb[i]["soft"]
    }
    assert len(weak_both) == 10 and weak_both <= set(caught), sorted(weak_both - set(caught))
    strict_both = {i for i in sheet if la[i]["strict"] != "ok" and lb[i]["strict"] != "ok"}
    strict_one = {i for i in sheet if (la[i]["strict"] != "ok") != (lb[i]["strict"] != "ok")}
    assert strict_both == {"Q022", "Q024"} and strict_both <= set(caught)
    assert {"Q008", "Q030"} == strict_one and strict_one <= set(caught)
    # 감사자 둘 다 결함이 없다고 본(응용 꼴이 아닌) 문항은 새 검사에 하나도 걸리지 않음
    normal = {
        i
        for i in sheet
        if la[i]["strict"] == "ok" and lb[i]["strict"] == "ok" and sheet[i]["form"] != "application"
    }
    assert normal and not (normal & set(caught)), sorted(normal & set(caught))


def test_application_direction_text_follows_operator_and_unit():
    def d(op, word, unit):
        return U.application_direction(
            {"op": op, "word": word, "unit": unit, "x_text": f"5{unit}", "n": 7, "n_text": "7"}
        )

    assert "이 지난 시점" in d("le", "이내", "일") and "5일" in d("le", "이내", "일")
    assert "전에 한 일" in d("ge_before", "전까지", "일")
    # 수량이 기준이면 「지난 시점」 이 아니라 그 값 자체(「7명 이내」에 「5명이 지난 시점」이라 쓰게 하면 비문) — 음성 대조
    assert "자체가 5명" in d("le", "이내", "명") and "지난 시점" not in d("le", "이내", "명")
    assert "자체가 5일" in d("ge", "이상", "일") and "자체가 5일" in d("le", "이하", "일")


def test_application_is_the_preferred_companion_when_it_can_stand():
    pool = K.build_doc_pool([("d", T.MANUAL_TEXT, "manual")])
    forms = ["value_question", "truefalse", "reverse_question", "application"]
    slots, _ = K.assign_slots(
        "c",
        "d",
        T.MANUAL_TEXT,
        stratum="manual",
        forms=forms,
        seed=7,
        max_items=4,
        pool=pool,
        forms_per_span=2,
    )
    firsts = [s for s in slots if s.bundle == 0 and s.kind in ("number", "boundary_pair")]
    assert firsts
    for f in firsts:
        sp = next(s for s in slots if s.fact_id == f.fact_id and s.bundle == 1)
        assert sp.form == "application", (
            "값 규칙 사실의 동반 꼴은 응용이 먼저(나머지 꼴은 해시 순 그대로)"
        )
