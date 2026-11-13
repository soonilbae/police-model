# SPDX-License-Identifier: Apache-2.0
"""D2-0464 — CPT 문답 기준(판 3.0) 시험: 지식 열쇠 지명(key_named) · 같은 사실의 꼴 묶음(역방향·참거짓·응용) · 응용 꼴 · 사실 지표 · 판정 점검 목록 V3,
그리고 같은 회차의 추가 범위(독립 감사 판 6): 원문 글 품질 문(추출 깨짐) · 값 묶음 완전성 · 거짓 값 타당성 확인.

순수 함수 시험은 메인·gen-agent 어느 쪽에서나, 종단은 fake 엔진(envs/gen-agent). 음성 대조는 「일부러 망가뜨려 잡히는지」."""

from __future__ import annotations

import qagen_testlib as T
import test_generate as TG
from pmodel_qagen import _frame as F
from pmodel_qagen import checks as CK
from pmodel_qagen import factmeasure as FM
from pmodel_qagen import feedback as FB
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U

ALL_FORMS = [
    "span_question",
    "truefalse",
    "value_question",
    "list_question",
    "reverse_question",
    "application",
]


def _assign(text, stratum, *, fps, forms=ALL_FORMS, max_items=4, seed=7, extra_rows=()):
    pool = K.build_doc_pool([("d", text, stratum), *extra_rows])
    return K.assign_slots(
        "c",
        "d",
        text,
        stratum=stratum,
        forms=forms,
        seed=seed,
        max_items=max_items,
        pool=pool,
        forms_per_span=fps,
    )


def _plan(text, source, stratum, kind, *, forms, fps=2, src=None, max_items=4):
    p = P.QagenParams.model_validate(
        {
            "min_chars": 100,
            "seed": 7,
            "forms": {stratum: forms},
            "forms_per_span": fps,
            "max_items_per_chunk": max_items,
        }
    )
    row = T.chunk_row("doc-1", 1, text, source=source, stratum=stratum, kind=kind, src=src or {})
    cs = [U.make_chunk(row, None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    plans = U.plan_slots(p, cs, set(), {}, pool)
    return p, next(iter(plans.values())).slots


# ───────────────────────────── 1. 같은 사실의 묶음 ─────────────────────────────


def test_bundle_one_fact_many_forms_shares_fact_id_and_is_deterministic():
    a, st = _assign(T.MANUAL_TEXT, "manual", fps=3)
    b, _ = _assign(T.MANUAL_TEXT, "manual", fps=3)
    assert [(s.id, s.form, s.start, s.end) for s in a] == [
        (s.id, s.form, s.start, s.end) for s in b
    ]
    assert st["facts"] == len({s.fact_id for s in a}) and st["items"] == len(a) > st["facts"]
    ids = [s.id for s in a]
    assert len(set(ids)) == len(ids), "묶음 안에서도 자리 id 는 서로 다름(꼴 이름이 붙음)"
    for fid in {s.fact_id for s in a}:
        grp = [s for s in a if s.fact_id == fid]
        assert 1 <= len(grp) <= 3 and sorted(s.bundle for s in grp) == list(range(len(grp)))
        assert {s.bundle_size for s in grp} == {len(grp)}
        assert len({s.form for s in grp}) == len(grp), "한 사실에 같은 꼴이 둘 있지 않음"
        first = next(s for s in grp if s.bundle == 0)
        assert first.id == fid, "첫 문항의 id 는 옛 규칙(조각@시작-끝) 그대로"
        fwd = [s for s in grp if s.form in K.FORWARD_FORMS]
        assert len(fwd) <= 1, "정방향 질문은 사실마다 하나"


def test_forms_per_span_one_is_the_old_behaviour_negative_control():
    a, st = _assign(T.MANUAL_TEXT, "manual", fps=1)
    assert st["items"] == st["facts"] == len(a)
    assert all(s.bundle == 0 and s.bundle_size == 1 for s in a)
    assert all(s.id == f"{s.chunk_id}@{s.start}-{s.end}" for s in a)
    b, _ = _assign(T.MANUAL_TEXT, "manual", fps=3)
    assert len(b) > len(a)
    # 묶음의 첫 문항들 = 묶음 없이 고른 사실들(사실 선정은 묶음 크기와 무관)
    assert [s.id for s in b if s.bundle == 0] == [s.id for s in a]


def test_reverse_definition_and_subject_spans_are_cut_by_code():
    t = T.LAW_TEXT
    cs = K.extract_candidates(t, stratum="law")
    d = next(c for c in cs if c.kind == "definition")
    s0, e0, kind = K.reverse_target(t, d)
    assert kind == "definition_body" and t[s0:e0] == "경찰관이 거동수상자를 정지시켜 질문하는 것"
    m = T.MANUAL_TEXT
    sj = next(c for c in K.extract_candidates(m, stratum="manual") if c.kind == "subject")
    s1, e1, kind1 = K.reverse_target(m, sj)
    assert kind1 == "duty" and m[s1:e1] == "처분을 안 날부터 90일 이내에 제기하여야 한다"
    num = next(c for c in cs if c.kind == "number")
    assert K.reverse_target(t, num) is None, "수치에는 역방향이 없음"
    # 길이 상한 — 60자를 넘는 할 일은 자르지 않음(음성 대조)
    long_t = "이의신청은 " + "아주 " * 30 + "제기하여야 한다. 그리고 다른 문장이 이어진다.\n"
    c_long = next(
        (c for c in K.extract_candidates(long_t, stratum="manual") if c.kind == "subject"), None
    )
    assert c_long is None or K.reverse_target(long_t, c_long) is None


def test_reverse_slot_has_anchor_and_reverse_kind_limit_is_enforced():
    a, _ = _assign(T.LAW_TEXT, "law", fps=3, forms=["span_question", "reverse_question"])
    rv = [s for s in a if s.form == "reverse_question"]
    assert rv and all(s.kind in K.REVERSE_KINDS and s.extra["anchor"] for s in rv)
    for s in rv:
        sent = T.LAW_TEXT[s.sent_start : s.sent_end]
        assert sent and s.sent_start <= s.start < s.end <= s.sent_end
        probs = K.verify_answer(
            T.LAW_TEXT,
            s.start,
            s.end,
            T.LAW_TEXT[s.start : s.end],
            s.sent_start,
            s.sent_end,
            sent,
            kind=s.kind,
        )
        assert probs == []
    # 같은 구간을 일반 후보 상한(30자)으로 재면 걸림 — 역방향 종류만 60자까지 허용
    long_span = "가" * 45
    t = "● " + long_span
    assert K.verify_answer(t, 2, 2 + 45, long_span, 0, len(t), t, kind="duty") == []
    assert K.verify_answer(t, 2, 2 + 45, long_span, 0, len(t), t, kind="number")


def test_application_is_a_comparison_judgment_on_value_rules_only():
    """판 3.2 — 응용은 값(+경계어)이 있는 규칙 문장만, 상황 값·예/아니오 정답은 코드가 정함(주체·정의 응용은 규칙 회상이라 폐지)."""
    a, _ = _assign(T.MANUAL_TEXT, "manual", fps=3, forms=["value_question", "application"])
    app = [s for s in a if s.form == "application"]
    assert app
    for s in app:
        assert K.rule_sentence_ok(T.MANUAL_TEXT[s.sent_start : s.sent_end])
        assert s.kind in ("number", "boundary_pair") and "anchor" not in s.extra
        ap = s.extra["app"]
        assert ap["label"] == ("예" if K.compare_holds(ap["op"], ap["x"], ap["n"]) else "아니오")
        assert ap["x"] != ap["n"] and ap["x_text"] not in T.MANUAL_TEXT[s.sent_start : s.sent_end]
    # 주체·정의 용어를 정답으로 하는 응용은 더 만들지 않음(옛 코드: 주체 → 할 일 응용) — 음성 대조
    assert K.FORM_KINDS["application"] == (
        "number",
        "boundary_pair",
        "subject",
    )  # 판 3.3 — 주체는 식별형 응용
    b, _ = _assign(T.LAW_TEXT, "law", fps=3, forms=["span_question", "application"])
    # 판 3.3 — 주체·조치가 정답인 응용은 식별형(`extra.ident`: 조건절이 있는 규범 문장에서 코드가 자른 구간)일 때만 서고, 정의 용어는 여전히 없음
    assert not [s for s in b if s.form == "application" and s.kind == "definition"]
    assert all(
        "ident" in s.extra for s in b if s.form == "application" and s.kind in ("subject", "duty")
    )
    # 규칙 문장이 아닌 것(질문·잘린 글)은 응용 근거가 못 됨 — 음성 대조
    assert not K.rule_sentence_ok("경찰관은 어떤 경우에 동행을 요구할 수 있습니까?")
    assert not K.rule_sentence_ok(
        "경찰관은 다음 각 호의 어느 하나에 해당하는 경우 신분증을 제시하여야 한다."
    )
    assert not K.rule_sentence_ok("짧은 글이다.")


def test_truefalse_companion_for_subject_and_definition_swaps_only_names_from_the_same_chunk():
    """판 3.2(감사 판 9 Q024) — 거짓 진술의 바꾼 주체·용어는 **이 조각 안**의 낱말만. 이웃 조각의 이름을 끌어오면 이 맥락에서 성립 불가 진술이 됨."""
    t = "경찰서장은 유치장에 입감하는 피의자의 소지품을 보관하여야 한다.\n"
    other = (
        "d",
        "지방경찰청장은 구속영장을 청구하는 때에는 소명자료를 제출하여야 한다.\n",
        "manual",
    )
    # 음성 대조(옛 동작) — 같은 문서의 **다른 조각**에만 있는 이름이면 이제 쓰지 않음(옛 코드는 「지방경찰청장」으로 바꿈 → Q024 꼴)
    a, _ = _assign(
        t, "manual", fps=2, forms=["span_question", "truefalse"], max_items=2, extra_rows=[other]
    )
    assert not [s for s in a if s.form == "truefalse"], "이웃 조각의 이름은 바꿔 넣지 않음"
    # 같은 조각 안의 같은 종류 이름이면 씀(그 이름이 같은 일을 한다고 하는 문장이 없을 때)
    both = t + other[1]
    b, _ = _assign(both, "manual", fps=2, forms=["span_question", "truefalse"], max_items=2)
    tfs = [s for s in b if s.form == "truefalse" and s.kind == "subject"]
    assert tfs, b
    for s in tfs:
        assert s.swap_to in both and s.swap_to not in both[s.sent_start : s.sent_end]
        assert s.swap_to in ("경찰서장", "지방경찰청장") and s.bundle == 1
        assert s.fact_id == f"c@{s.start}-{s.end}"
    # 바꿀 이름이 같은 일을 한다고 다른 문장이 말하면(지지됨) 거짓이 아니므로 쓰지 않음 — 음성 대조
    echo = t + "지방경찰청장은 유치장에 입감하는 피의자의 소지품을 보관하여야 한다.\n"
    c, _ = _assign(echo, "manual", fps=2, forms=["span_question", "truefalse"], max_items=2)
    assert not [s for s in c if s.form == "truefalse" and s.start == 0]
    # 풀에 다른 값이 없으면(조각에 주체가 하나) 만들지 못함
    d, _ = _assign(t, "manual", fps=2, forms=["span_question", "truefalse"], max_items=2)
    assert not [s for s in d if s.form == "truefalse"]


def test_verify_item_rejects_a_swapped_name_that_is_not_in_this_chunk():
    t = "경찰서장은 유치장에 입감하는 피의자의 소지품을 보관하여야 한다. 법원은 보석을 허가할 수 있다.\n"
    span, sent = "경찰서장", t.split("\n")[0]

    def probs(to):
        return K.verify_item(
            t,
            start=0,
            end=4,
            span=span,
            sent_start=0,
            sent_end=len(sent),
            sentence=sent,
            form="truefalse",
            kind="subject",
            truth=False,
            swap={"from": span, "to": to},
        )

    assert not any("이 조각에 없음" in p for p in probs("법원"))
    bad = probs("파산수뢰죄")
    assert any("이 조각에 없음" in p for p in bad), bad


def test_primary_forms_are_only_the_old_five_and_application_only_fallback():
    a, _ = _assign(T.MANUAL_TEXT, "manual", fps=1, forms=["reverse_question"])
    assert a == [], "역방향은 동반 꼴 — 정방향 꼴 없이 혼자서는 사실을 고르지 않음"
    b, _ = _assign(T.MANUAL_TEXT, "manual", fps=1, forms=["application"])
    assert b and all(s.form == "application" for s in b)


# ───────────────────────────── 2. 지식 열쇠 지명(key_named) ─────────────────────────────


def _law_su(form="value_question", fps=1):
    p, slots = _plan(
        T.LAW_TEXT,
        "law",
        "law",
        "law",
        forms=[form],
        fps=fps,
        src={"법령명한글": "경찰관 직무집행법"},
    )
    return p, slots[0]


def test_key_named_requires_law_name_and_article_when_heading_known():
    _p, su = _law_su()
    assert K.article_key(su.chunk.text, su.slot.sent_start) == "제3조"
    blank = su.sentence.replace(su.span, "얼마", 1)
    ok = f"경찰관 직무집행법 제3조에서 '{blank}' 의 값은?"
    assert U.key_named_check(su, ok) == ("pass", None)
    st, why = U.key_named_check(su, f"경찰관 직무집행법에서 '{blank}' 의 값은?")
    assert st == "fail" and "조문 번호(제3조)" in why, (
        "법령 이름만으로는 부족 — 조문 번호가 있어야 함"
    )
    st, why = U.key_named_check(su, f"'{blank}' 의 값은?")
    assert st == "fail" and "법령 이름" in why
    st, why = U.key_named_check(su, f"경찰관 직무집행법 제30조에서 '{blank}' 의 값은?")
    assert st == "fail", "다른 조문 번호(제30조)는 제3조가 아님 — 접두 일치로 통과하면 안 됨"


def test_key_named_skips_law_name_when_unknown_and_checks_anchor_for_reverse():
    text = T.LAW_TEXT.replace(
        "# 경찰관 직무집행법\n\n", ""
    )  # 조각 메타·제목 줄 어디에도 법령 이름이 없음
    p, slots = _plan(text, "law", "law", "law", forms=["span_question", "reverse_question"], fps=3)
    rv = next(s for s in slots if s.form == "reverse_question")
    assert U.key_named_check(rv, "무엇입니까 이 규정은 어떤 뜻입니까?")[0] in ("fail",)
    anchor = rv.anchor
    assert anchor == "불심검문"
    st, _ = U.key_named_check(rv, f"{anchor}이란 무엇입니까?")
    assert st == "skip", (
        "법령 이름을 모르는 조각은 법령 이름 몫은 skip(통과로 적지 않음) — 핵심어는 통과"
    )
    st, why = U.key_named_check(rv, "이 용어란 무엇입니까?")
    assert st == "fail" and "핵심어" in why


def test_text_checks_key_named_is_independent_of_self_contained_and_follows_the_rule_switch():
    p, su = _law_su()
    ctx = U.check_ctx(p, None, set(), {})
    blank = su.sentence.replace(su.span, "얼마", 1)
    ch, failed, _ = U.text_checks(ctx, su, f"경찰관 직무집행법에서 '{blank}' 의 값은?")
    assert ch["qg.self_contained"] == "pass" and ch["qg.key_named"] == "fail"
    assert [x for x in failed if x["check"] == "qg.key_named"]
    off = U.check_ctx(
        P.QagenParams.model_validate(
            {"min_chars": 100, "qa_rules": {"self_contained_question": False}}
        ),
        None,
        set(),
        {},
    )
    ch2, _f, _i = U.text_checks(off, su, f"'{blank}' 의 값은?")
    assert ch2["qg.key_named"] == "skip", "규칙을 끄면(음성 대조) 열쇠 검사도 꺼짐"


def test_feedback_explains_key_named_and_application_failures():
    m1 = FB.explain(
        "qg.key_named",
        "조문 번호(제3조)가 질문에 없음",
        text="q",
        span="s",
        titles=("경찰관 직무집행법",),
    )
    assert "조문 번호" in m1[0] and "경찰관 직무집행법" in m1[0]
    m2 = FB.explain("qg.key_named", "핵심어 '불심검문' 가 질문에 없음", text="q", span="s")
    assert "묻는 대상의 이름" in m2[0]
    m3 = FB.explain("qg.application_ok", "상황에 금액 '30만원'", text="질문", span="s")
    assert "짧은 상황" in m3[0]


# ───────────────────────────── 3. 응용 꼴 점검 ─────────────────────────────

RULE = "소송서류는 접수일부터 14일 이내에 송달하여야 한다."


def test_application_problem_accepts_generic_situation_and_rejects_case_specifics():
    ok = "법원 직원 A 는 소송서류를 접수했다. 이 서류를 당사자에게 보내야 한다. 이때 송달 기한은 접수일부터 얼마입니까?"
    assert K.application_problem(ok, RULE) is None
    for bad, key in (
        ("송달 기한은 얼마입니까?", "문장이 하나뿐"),
        ("2024. 3. 1. 법원 직원 A 는 서류를 접수했다. 송달 기한은 얼마입니까?", "날짜"),
        ("법원 직원 A 는 3천만원 사건의 서류를 접수했다. 송달 기한은 얼마입니까?", "금액"),
        ("홍길동 씨는 서류를 접수했다. 송달 기한은 얼마입니까?", "사람 이름"),
        ("피고인은 서류를 접수했다. 송달 기한은 얼마입니까?", "개별 사건"),
        ("A 는 서류를 접수했다. " * 7 + "송달 기한은 얼마입니까?", "너무 김"),
    ):
        why = K.application_problem(bad, RULE)
        assert why and key in why, (bad[:30], why)
    # 규칙 문장에 있는 날짜·금액은 상황에 써도 됨(사건 고유값이 아니라 규칙의 값) — 음성 대조
    rule2 = "과태료는 3천만원 이하로 한다."
    assert (
        K.application_problem(
            "운전자 A 는 위반했다. 이때 과태료의 상한은 3천만원 이하입니까 무엇입니까?", rule2
        )
        is None
    )


def test_application_questions_may_have_several_sentences_but_others_may_not():
    multi = "법원 직원 A 는 서류를 접수했다. 이때 기한은 얼마입니까?"
    assert K.format_problem(multi, multi_sentence=True) is None
    assert K.format_problem(multi) and "두 문장" in K.format_problem(multi)


def test_application_c1_runs_in_text_checks_and_is_skipped_for_other_forms():
    p, slots = _plan(
        T.MANUAL_TEXT,
        "police_manual_md",
        "manual",
        "manual",
        forms=["value_question", "application"],
        fps=2,
    )
    app = next(s for s in slots if s.form == "application")
    ctx = U.check_ctx(p, None, set(), {})
    blank = app.sentence.replace(app.span, "얼마", 1)
    one_sentence = f"'{blank}' 의 값은 얼마입니까?"
    ch, f, _ = U.text_checks(ctx, app, one_sentence)
    assert ch["qg.application_ok"] == "fail" and [x for x in f if x["check"] == "qg.application_ok"]
    # 판 3.2 — 옛 꼴(상황 + 규칙 값 묻기)은 상황 문장이 있어도 적용 판단이 없어 탈락(음성 대조: 판 3.1 에서는 통과했음)
    recall = f"경찰관 A 는 현장에 출동했다. '{blank}' 의 값은 얼마입니까?"
    chr_, fr, _ = U.text_checks(ctx, app, recall)
    assert chr_["qg.application_ok"] == "fail"
    assert any("상황 값" in x["detail"] for x in fr if x["check"] == "qg.application_ok")
    good = f"경찰관 A 는 기준일로부터 {app.app['x_text']} 만에 처리했다. 이는 규칙이 정한 기준을 충족합니까?"
    ch2, _f, _i = U.text_checks(ctx, app, good)
    assert ch2["qg.application_ok"] == "pass", _f
    assert ch2["qg.fact_preserve"] == "pass", (
        "상황 값은 규칙 문장에 없는 값이지만 코드가 정한 값이라 허용"
    )
    other = next(s for s in slots if s.form == "value_question")
    ch3, _f3, _i3 = U.text_checks(ctx, other, f"'{other.sentence}'")
    assert ch3["qg.application_ok"] == "skip"


# ───────────────────────────── 4. 판정 점검 목록 V3 · 모호함은 기록만 ─────────────────────────────


def test_judge_checklist_v3_ambiguity_is_recorded_not_a_failure():
    assert U.QJ_CHECKLIST_V3 == (
        "key_named",
        "general_knowledge",
        "answer_correct",
        "answer_whole",
        "grounded",
        "natural_form",
        "conditions_kept",
    )
    assert "multiple_answers" not in U.QJ_REASONS_V3 and "multiple_answers" in G.QJ_REASONS_V1
    props = U.JUDGE_SCHEMA["properties"]
    assert props["ambiguous"]["type"] == "boolean" and "ambiguous" in U.JUDGE_SCHEMA["required"]
    src = "경찰관은 필요한 때에는 동행을 요구할 수 있다. 이 경우 6시간을 초과할 수 없다."
    ok = {
        "checklist": [{"item": i, "ok": True} for i in U.QJ_CHECKLIST_V3],
        "ambiguous": True,
        "verdict": "pass",
        "reasons": [],
        "quotes": [{"claim": "c", "quote": "동행을 요구할 수 있다"}],
    }
    r = G.check_judge(ok, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V3)
    assert r.outcome == "pass", "답이 둘로 읽혀도 점검 항목이 모두 true 면 통과"
    # 음성 대조 — 옛 이유 코드(multiple_answers)로 탈락시키는 판정은 해석 실패
    old = {**ok, "verdict": "fail", "reasons": ["multiple_answers"]}
    assert (
        G.check_judge(old, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V3).outcome
        == "c2.parse"
    )
    # 엄격 항목(정답 틀림)은 그대로 탈락
    wrong = {
        **ok,
        "checklist": [{**c, "ok": c["item"] != "answer_correct"} for c in ok["checklist"]],
    }
    assert (
        G.check_judge(wrong, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V3).outcome
        == "fail"
    )


def test_new_form_skills_and_prompts_exist_and_describe_the_form():
    for n in (
        "qg-form-application",
        "qj-form-application",
        "qg-form-reverse-question",
        "qj-form-reverse-question",
    ):
        s = G.load_skill(U.SKILLS_DIR, n)
        assert s.version >= 1 and s.body
    assert "상황" in G.load_skill(U.SKILLS_DIR, "qg-form-application").body
    assert "grounded" in G.load_skill(U.SKILLS_DIR, "qj-form-application").body
    base = G.load_skill(U.SKILLS_DIR, "qj-base").body
    for k in (
        "지식을 이름으로",
        "일반 지식",
        "ambiguous",
        "key_named",
        "general_knowledge",
        "grounded",
    ):
        assert k in base, k
    assert "single_answer" not in base and "worth_learning" not in base
    assert "상황에 적용되는 원문 규칙의 기준" in U.prompt_template(U.PROMPT_RT_ID, "system.txt")


def test_user_prompt_carries_key_note_and_form_notes():
    p, slots = _plan(
        T.LAW_TEXT,
        "law",
        "law",
        "law",
        forms=["span_question", "reverse_question", "application"],
        fps=3,
        src={"법령명한글": "경찰관 직무집행법"},
    )
    seen = {}
    for su in slots:
        seen[su.form] = U.user_prompt(su, None)
    assert "제3조" in next(iter(seen.values())) and "지식의 열쇠" in next(iter(seen.values()))
    if "reverse_question" in seen:
        assert (
            "역방향 문항" in seen["reverse_question"]
            and "핵심어 「불심검문」" in seen["reverse_question"]
        )
    if "application" in seen:
        assert "응용 문항" in seen["application"]


def test_judge_candidate_text_for_application_and_reverse_shows_rule_sentence_and_anchor():
    p, slots = _plan(
        T.MANUAL_TEXT,
        "police_manual_md",
        "manual",
        "manual",
        forms=["value_question", "application", "reverse_question"],
        fps=3,
    )
    app = next(s for s in slots if s.form == "application")
    c = U.candidate_text(app, "질문 글")
    assert "근거 규칙 문장:" in c and "응용(적용 판단) 문항" in c and "application_judgment" in c
    assert (
        f"정답: {app.app['label']}" in c
        and f"상황의 값(코드가 정해 질문에 쓰게 함): {app.app['x_text']}" in c
    )
    rv = next((s for s in slots if s.form == "reverse_question"), None)
    if rv is not None:
        c2 = U.candidate_text(rv, "질문 글")
        assert "핵심어(묻는 대상):" in c2


# ───────────────────────────── 5. 사실 지표 ─────────────────────────────


def test_fact_measures_pure_functions_and_missing_is_not_zero():
    cov = FM.fact_coverage(10, ["a", "b", "c"], ["a", "a", "b"])
    assert cov["facts"] == 10 and cov["facts_planned"] == 3 and cov["facts_touched"] == 2
    assert cov["touched_fraction"] == 0.2 and cov["touched_of_planned"] == round(2 / 3, 4)
    assert FM.fact_coverage(0, [], [])["touched_fraction"] is None, "분모 0 이면 null(0 이 아님)"
    fpf = FM.forms_per_fact(
        {"a": ["x", "y", "z"], "b": ["x", "y"], "c": ["x"]}, {"a": ["x", "y"], "b": ["x"]}
    )
    assert fpf["hist"] == {"1": 1, "2": 1} and fpf["mean"] == 1.5 and fpf["multi_form_facts"] == 1
    assert fpf["planned"]["hist"] == {"1": 1, "2": 1, "3": 1}
    assert FM.forms_per_fact({}, {})["mean"] is None
    mix = FM.form_mix(["x", "x", "y"])
    assert mix == {"n": 3, "by_form": {"x": 2, "y": 1}, "share": {"x": 0.6667, "y": 0.3333}}
    assert FM.form_mix([])["share"] == {}
    amb = FM.ambiguous_recorded([(True, False), (None, True), (False, False), (None, False)])
    assert amb == {"n": 2, "judge": 1, "value": 1, "accepted": 4, "judge_unknown": 2}


# ───────────────────────────── 6. 같은 사실의 꼴은 중복으로 보지 않음 ─────────────────────────────


def _outcome(unit_id, text):
    return G.UnitOutcome(unit_id, "generated", None, [], [{"attempt": 0, "c1": {}}], None, text)


def test_dedup_exempts_same_fact_forms_but_not_other_facts():
    p, slots = _plan(
        T.MANUAL_TEXT,
        "police_manual_md",
        "manual",
        "manual",
        forms=["value_question", "truefalse"],
        fps=2,
        max_items=1,
    )
    assert len(slots) == 2 and slots[0].fact_id == slots[1].fact_id
    same = "경찰관은 신고를 접수한 날부터 30일 이내에 처리 결과를 신고인에게 통보하여야 한다"
    outs = [_outcome(su.id, same) for su in slots]
    units = {su.id: su for su in slots}
    assert U.dedup_pass(outs, units) == {}, (
        "같은 사실의 서로 다른 꼴은 같은 말이어도 유지(정답이 다름)"
    )
    # 음성 대조 — 사실이 다른 같은 조각의 같은 질문은 그대로 중복으로 걸림
    p2, slots2 = _plan(
        T.MANUAL_TEXT,
        "police_manual_md",
        "manual",
        "manual",
        forms=["value_question"],
        fps=1,
        max_items=2,
    )
    assert len(slots2) == 2 and slots2[0].fact_id != slots2[1].fact_id
    outs2 = [_outcome(su.id, same) for su in slots2]
    got = U.dedup_pass(outs2, {su.id: su for su in slots2})
    assert len(got) == 1


# ───────────────────────────── 7. 추가 범위 — 원문 글 품질 문(a) ─────────────────────────────

# 감사 판 6 에서 해로운 결함(broken_text)이던 원문 문장의 형태를 줄여 옮긴 것(지어낸 값 섞음 — 원문 그대로가 아님)
GARBLED = [
    (
        "피의자가 결제한 기프트캐쉬 490,5000원, 같은 날 300,000원 상당의 기프트콘을 결제하였고",
        "broken_thousands",
    ),
    (
        "형사소송규칙 제 조의 규정에 의하면 피의자에 대한 심문절차는 공개하 96 14 “지 아니한다 다만 판사는 인정하는 경우에는 허가할 수 있다”고 규정하고 있다.",
        "scattered_digits",
    ),
    (
        "족적을 검색한바 상표는 퓨마이고 전체 , , , 크기는 약 센티미터 실제 발크기는 약 밀리미터 추정 로 확인되었고 보고합니다.",
        "punct_run",
    ),
    ("과ㆍ팀장은 ‘관리자용 임시사건’ 목록(’19. 11월 신설)을 통해 및", "dangling_end"),
    ("[제목개정 2007. 6. 1.]", "revision_tag"),
    (
        "신체적 물리력을 고위험 물리력으로 사용할 수밖에 없는 경우에는 항의 권총 사용 한계 가 마 를 따른다 이다.",
        "one_char_run",
    ),
    (
        "경찰관은 신원을 확인하고 필요한 사항을 질문할 수 있으며(다만 정당한 사유가 있는 경우에는 그러하지 아니하다.",
        "unclosed_bracket",
    ),
    ("보고서에 약 센티미터 의 족흔이 있었다고 기재하였다.", "orphan_unit"),
    ("가격은 10 000원이었다고 기재하였다.", "broken_thousands"),
]
CLEAN = [
    "경찰관은 신분증을 제시하여야 한다. 다만, 긴급한 경우에는 그러하지 아니하다.",
    "소송서류는 접수일부터 14일 이내에 송달하여야 한다.",
    "갑 5, 6, 7호증, 을 1 내지 7호증의 각 기재에 변론 전체의 취지를 종합하여 이를 인정할 수 있다.",
    "과태료는 3,000,000원 이하로 하고 1,250원을 가산한다.",
    "2021. 11. 4. 16:12 에 사건을 접수하였다.",
    "가. 나. 다. 순서로 처리한다(제5조 제1항).",
    "제1항 및 제2항에 따른 신고는 24시간 안에 하여야 한다.",
]


def test_garbled_reason_catches_extraction_breakage_and_spares_clean_text():
    for text, _why in GARBLED:
        assert K.garbled_reason(text) is not None, text
    # 이유 이름이 하나는 정확히 맞아야 함(같은 문장에 이유가 겹칠 수 있어 첫 번째 이유 기준)
    for text, why in GARBLED[:5]:
        assert K.garbled_reason(text) == why, (text, K.garbled_reason(text))
    for text in CLEAN:
        assert K.garbled_reason(text) is None, text


def test_garbled_sentence_is_excluded_from_candidates_and_counted_negative_control():
    good = "소송서류는 접수일부터 14일 이내에 송달하여야 한다.\n"
    bad = "수수료는 490,5000원이고 보증금은 300,000원으로 정한다.\n"
    drops: dict[str, int] = {}
    cs = K.extract_candidates(good + bad, stratum="manual", drops=drops)
    spans = {c.span(good + bad) for c in cs}
    assert "14일 이내" in spans and not any("490" in s or "300,000" in s for s in spans)
    assert drops.get("garbled:broken_thousands") == 1
    # 깨짐 검사를 끄면(대역) 같은 문장이 후보로 돌아옴 — 이 문이 한 일임을 보임
    orig = K.garbled_reason
    K.garbled_reason = lambda t: None
    try:
        again = {c.span(good + bad) for c in K.extract_candidates(good + bad, stratum="manual")}
    finally:
        K.garbled_reason = orig
    assert any("300,000" in s for s in again)
    _, st = _assign(good + bad, "manual", fps=1, forms=["value_question"])
    assert st["drops"].get("garbled:broken_thousands") == 1


def test_statement_source_must_be_a_complete_sentence_for_truefalse():
    assert K.statement_source_ok("소송서류는 접수일부터 14일 이내에 송달하여야 한다.")
    assert K.statement_source_ok(
        "젊은 성인 763명을 조사한 바에 의하면 31.8%가 그러하였다(Benotsch et al., 2013)."
    )
    cut = "The infamous tape that was televised by the Australian Broadcasting Corporation on November 1997 saw the then Prime Minister"
    assert not K.statement_source_ok(cut), "마침표 없이 잘린 영문 문장"
    assert K.statement_source_ok(cut + " resign.")
    assert not K.statement_source_ok("경찰관은 무엇을 하여야 합니까?")
    # 참거짓 자리 배정에서도 반영 — 잘린 영문 문장은 참거짓 후보가 아님(음성 대조: 마침표를 붙이면 후보)
    for tail, expect in ((" resign", False), (" resign.", True)):
        t = (
            "경찰관은 신분증을 제시하여야 한다. "
            + cut.replace(
                "saw the then Prime Minister", "saw the then Prime Minister" + tail.rstrip(".")
            )
            + ("." if tail.endswith(".") else "")
            + "\n"
        )
        a, _ = _assign(t, "kci", fps=1, forms=["truefalse"], max_items=4)
        got_en = [s for s in a if "1997" in t[s.start : s.end]]
        assert bool(got_en) == expect, (tail, got_en)


# ───────────────────────────── 8. 추가 범위 — 값 묶음 완전성(b) ─────────────────────────────


def test_range_and_enumeration_become_one_answer_never_a_single_member():
    t = "1일 평균 환자수는 15~20명 정도이고 소단위부대는 분기별 500,000원 또는 200,000원을 지급한다.\n"
    cs = K.extract_candidates(t, stratum="manual")
    sets = [t[c.start : c.end] for c in cs if c.kind == "value_set"]
    assert "15~20명" in sets and "500,000원 또는 200,000원" in sets, sets
    singles = {t[c.start : c.end] for c in cs if c.kind in ("number", "boundary_pair")}
    assert not singles & {"15", "20명", "500,000원", "200,000원"}, singles
    # 음성 대조 — 서로 떨어진 값(문장 속 다른 곳)은 묶지 않음
    far = "접수는 30일 이내에 하고, 이의신청은 처분을 안 날부터 90일 이내에 제기한다.\n"
    cf = K.extract_candidates(far, stratum="manual")
    assert not [c for c in cf if c.kind == "value_set"]
    assert {far[c.start : c.end] for c in cf} >= {"30일 이내", "90일 이내"}
    # 슬래시(사건·결정 번호 꼴)는 나열로 묶지 않음
    slash = "결정 번호는 2016/1250 으로 변경되었다.\n"
    assert not [c for c in K.extract_candidates(slash, stratum="manual") if c.kind == "value_set"]


def test_value_set_that_is_too_long_drops_all_members_instead_of_asking_one():
    t = "기준은 1,000,000원, 2,000,000원, 3,000,000원, 4,000,000원, 5,000,000원을 각각 적용한다.\n"
    drops: dict[str, int] = {}
    cs = K.extract_candidates(t, stratum="manual", drops=drops)
    assert not [c for c in cs if c.kind in ("number", "value_set")], [
        t[c.start : c.end] for c in cs
    ]
    assert drops.get("multi_value:too_long", 0) >= 5


def test_value_set_is_asked_by_value_question_but_never_truefalse_or_mcq():
    t = "1일 평균 환자수는 15~20명 정도로 본다.\n"
    a, _ = _assign(t, "manual", fps=3, forms=["value_question", "truefalse", "mcq4", "application"])
    kinds = {(s.form, t[s.start : s.end]) for s in a}
    assert ("value_question", "15~20명") in kinds
    assert not [s for s in a if s.form in ("truefalse", "mcq4")], kinds


def test_roundtrip_for_value_set_needs_the_whole_set():
    assert K.roundtrip_match("value_question", "15~20명", "15~20명")
    assert not K.roundtrip_match("value_question", "20명", "15~20명"), "한쪽만 답하면 불일치"


# ───────────────────────────── 9. 추가 범위 — 거짓 값 타당성 확인(c·d) ─────────────────────────────


def test_audited_false_value_cases_are_still_blocked_and_boundary_swap_has_no_same_meaning_value():
    cases = [
        (
            "2개",
            "boundary_pair",
            "영상녹화물(CD, DVD 등) 2개를 제작하고, 그 중 하나는 기명날인을 받고 나머지 하나는 보관한다.",
            True,
        ),
        (
            "138/94",
            "number",
            "2018. 5. 21.자 건강검진 결과에서 원고의 혈압은 138/94mmHg였다.",
            True,
        ),
        ("1/4", "number", "검찰의 수사인력은 대략 경찰 수사인력의 1/4에 이르는 규모이다.", True),
    ]
    for span, kind, sent, _blocked in cases:
        at = sent.index(span)
        assert K.alt_values(span, kind, sentence=sent, at=at, legal=False) == [], span
    # 범위가 뒤집히는 값은 만들지 않음(「60~35%」)
    s = "약 60~35%정도는 국고에서 지원되고 나머지는 자부담이다."
    at = s.index("35%")
    alts = K.alt_values("35%", "number", sentence=s, at=at, legal=False)
    assert alts and all(int(a.rstrip("%")) > 60 for a in alts), alts
    # 법령 밖 갈래에서 뜻이 같은 경계어 바꿈(「1개월 이내 → 1개월 미만」)은 만들지 않음, 방향이 반대인 것만
    sent2 = "재발생한 사례 중 395 사례는 처음 1개월 이내에 재발생하였다."
    alts2 = K.alt_values(
        "1개월 이내", "boundary_pair", sentence=sent2, at=sent2.index("1개월"), legal=False
    )
    assert "1개월 미만" not in alts2 and any(a.endswith(("초과", "이상")) for a in alts2), alts2
    # 음성 대조 — 법령 갈래는 옛 표(미만 포함)를 그대로 씀
    legal = K.alt_values(
        "1개월 이내", "boundary_pair", sentence=sent2, at=sent2.index("1개월"), legal=True
    )
    assert any(a.endswith("미만") or a.endswith("초과") for a in legal)


def test_fragment_answers_from_audit_are_rejected():
    for frag in ("신뢰관계자라 함", "소매치기라", "다음의 각 사실", "아직 전동킥보드"):
        assert K.answer_fragment(frag) is not None, frag
    for whole in ("경찰관이 거동수상자를 정지시켜 질문하는 것", "불심검문", "14일 이내"):
        assert K.answer_fragment(whole, "definition") is None, whole


# ───────────────────────────── 10. 종단(fake 엔진) ─────────────────────────────

E2E_FORMS = {
    "law": ["value_question", "truefalse", "reverse_question", "application"],
    "manual": ["span_question", "value_question", "truefalse", "reverse_question", "application"],
    "precedent": ["span_question", "truefalse", "application"],
}


def test_e2e_bundles_measures_postcheck_and_records(tmp_path):
    out, rc, _st, log, _ = TG.go(
        tmp_path, n=1, forms=E2E_FORMS, forms_per_span=3, max_items_per_chunk=3
    )
    assert rc == 0, log
    assert TG.postcheck_all(out) == ([], [])
    recs = TG.items_of(out)
    by_fact: dict[str, list[str]] = {}
    for r in recs:
        g = r["meta"]["gen"]
        assert g["fact_id"] and set(g["bundle"]) == {"index", "size"}
        by_fact.setdefault(g["fact_id"], []).append(g["form"])
        text = TG.chunk_text(out, g["unit_id"])
        a = g["answer"]
        assert text[a["start"] : a["end"]] == a["span"]
        if g["form"] == "application":
            q = r["meta"]["qa"]["question"]
            assert len([x for x in q.replace("?", ". ").split(". ") if x.strip()]) >= 2, q
            assert g["checks"]["qg.application_ok"] == "pass"
            # 판 3.2 — 정답은 규칙 값과 상황 값의 비교로 코드가 정한 「예/아니오」(+ 한 줄 근거), 레코드가 상황 값·라벨을 담음
            ap = g["application"]
            if (
                ap.get("mode") == "ident"
            ):  # 판 3.3 — 식별형: 정답 = 코드가 규칙 문장에서 자른 주체·조치
                assert a["span"] == (ap["subject"] if ap["ask"] == "subject" else ap["duty"])
                assert r["meta"]["qa"]["answer"].startswith(a["span"] + ". 규칙: 「")
                assert a["span"] not in q and "이 상황" in q
            else:
                assert ap["label"] == (
                    "예" if K.compare_holds(ap["op"], ap["x"], ap["n"]) else "아니오"
                )
                assert r["meta"]["qa"]["answer"].startswith(
                    ap["label"] + ". 규칙이 정한 기준은 「"
                ) or r["meta"]["qa"]["answer"].startswith(
                    ap["label"] + ". 규칙이 정한 기준의 한 갈래"
                )
                assert ap["x_text"] in q and f"{ap['n_text']}{ap['unit']}" not in q
            assert g["roundtrip"]["match"] is True
        if g["form"] == "reverse_question":
            assert g["anchor"] and g["slot_rule"] in K.REVERSE_KINDS
    assert any(len(v) >= 2 for v in by_fact.values()), (
        "한 사실에 문항이 둘 이상 채택된 사실이 있어야 함"
    )
    assert {r["meta"]["gen"]["form"] for r in recs} >= {"application"}
    ms = TG.measures(out)
    cov = ms["qagen.coverage"]
    assert cov["facts"] >= cov["facts_planned"] >= cov["facts_touched"] >= 1
    assert cov["touched_fraction"] == round(cov["facts_touched"] / cov["facts"], 4)
    fpf = ms["qagen.forms_per_fact"]
    assert fpf["facts_with_items"] == len(by_fact) and fpf["multi_form_facts"] >= 1
    assert sum(fpf["hist"].values()) == len(by_fact)
    mix = ms["qagen.form_mix"]
    assert mix["n"] == len(recs) and sum(mix["by_form"].values()) == len(recs)
    assert ms["qagen.by_form"] and set(mix["by_form"]) <= set(ms["qagen.by_form"])
    amb = ms["qagen.ambiguous_recorded"]
    assert amb["accepted"] == len(recs) and amb["judge_unknown"] <= amb["accepted"]
    assert isinstance(ms["qagen.candidate_drops"], dict)
    # 슬롯 장부에도 사실 id·묶음 순번
    for ln in TG.slots_of(out):
        assert ln["fact_id"] and set(ln["bundle"]) == {"index", "size"}


def test_e2e_forms_per_span_one_has_single_form_facts_negative_control(tmp_path):
    out, rc, _st, log, _ = TG.go(
        tmp_path, n=1, forms=E2E_FORMS, forms_per_span=1, max_items_per_chunk=3
    )
    assert rc == 0, log
    assert TG.postcheck_all(out) == ([], [])
    ms = TG.measures(out)
    assert (
        set(ms["qagen.forms_per_fact"]["hist"]) == {"1"}
        and ms["qagen.forms_per_fact"]["multi_form_facts"] == 0
    )
    assert all(r["meta"]["gen"]["bundle"] == {"index": 0, "size": 1} for r in TG.items_of(out))


def test_e2e_postcheck_catches_a_tampered_fact_id_and_bundle_index(tmp_path):
    out, rc, _st, log, _ = TG.go(
        tmp_path, n=1, forms=E2E_FORMS, forms_per_span=2, max_items_per_chunk=2
    )
    assert rc == 0, log
    d = TG.items_dir(out)
    recs = TG.items_of(out)
    recs[0]["meta"]["gen"]["fact_id"] += "x"  # 사실 id 를 모델 글처럼 바꾼 대역
    F.write_sharded(d / "records", recs)
    f = CK.postcheck(d, out=out)
    assert "qg.span_recompute" in {x.item for x in f}
    assert any("사실 id" in x.message for x in f if x.item == "qg.span_recompute")
    recs = TG.items_of(out)
    recs[0]["meta"]["gen"]["fact_id"] = recs[0]["meta"]["gen"]["fact_id"].rstrip("x")
    recs[0]["meta"]["gen"]["bundle"] = {"index": 5, "size": 9}
    F.write_sharded(d / "records", recs)
    assert "qg.span_recompute" in {x.item for x in CK.postcheck(d, out=out)}
