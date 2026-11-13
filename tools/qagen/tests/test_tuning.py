# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 환경 설정 뒤에 지역 import 를 씀
"""qagen 판 2.3(문답 생성 성공률 최적화) 시험 — 후보 거름 · 쉬운 말 피드백 · 인용 맞춤 · 생각 샘 보정 · 빈칸 문장.

파일럿(370 조각 · 492 자리 × 두 모델)에서 잰 탈락 원인에 한 줄씩 대응한다. 시험마다 **음성 대조**(고친 규칙을 끈 대역이 옛 결함을 되살리는지)를 둔다.
순수 함수 시험이라 메인 .venv 에서도 돈다(langchain 불필요) — 종단 한 건만 gen-agent 에서."""

from __future__ import annotations

import json
import re

import pytest
import qagen_testlib as T
from pmodel_qagen import feedback as FB
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U


def qp(**over):
    return P.QagenParams.model_validate({"min_chars": 100, "seed": 7, "forms_per_span": 1, **over})


# ───────────────────────────── 후보 거름(qakit qk-2) ─────────────────────────────

GOOD_SUBJECTS = [
    "경찰관",
    "시·도지사",
    "법의간호사 자격",
    "재난관리주관기관의 장",
    "북한경찰의 정치사업",
    "호스팅 서비스",
    "출입국관리공무원",
    "국가 및 지방자치단체",
]
#: 파일럿 492 자리에서 실제로 나온 조각난 주체 구(정답으로 쓰면 질문이 정답을 품거나 왕복이 어긋남)
BAD_SUBJECTS = [
    "회피하려",
    "이는 최근 많",
    "또한 차량 뒷유리",
    "한편 이러한 규정들",
    "정당하지 않",
    "원래 허용목적을 넘어서",
    "가 경찰관",
    "음주운전 또",
    "지역관서에서 체포한 피의자",
    "수색영장에 대해서",
    "우리",
    "이것",
    "그러나 한국은행",
    "업무를 추진하",
    "자신이 겪고 있",
    "농촌유수소년의 개념에 관해서",
]


def test_subject_phrase_filter_keeps_noun_phrases_and_rejects_fragments():
    for g in GOOD_SUBJECTS:
        assert K.subject_phrase_ok(g) is None, g
    for b in BAD_SUBJECTS:
        assert K.subject_phrase_ok(b) is not None, b


def test_subject_candidates_end_to_end_and_negative_control(monkeypatch):
    t = (
        "회피하려는 경찰관은 소속 부서장에게 별지 서식을 작성하여 제출하여야 한다.\n\n"
        "경찰서장은 유치장 입감 시 피의자의 소지품을 보관하여야 한다.\n"
    )
    spans = {c.span(t) for c in K.extract_candidates(t) if c.kind == "subject"}
    assert spans == {"경찰서장"}, "조각난 「회피하려」는 후보가 아님"
    # 음성 대조 — 거름을 끈 대역은 옛 결함(조각난 주체 구)을 되살림
    monkeypatch.setattr(K, "subject_phrase_ok", lambda s: None)
    spans0 = {c.span(t) for c in K.extract_candidates(t) if c.kind == "subject"}
    assert "회피하려" in spans0


def _term(sentence):
    r = K.definition_term_span(sentence)
    return None if r is None else sentence[r[0] : r[1]]


def test_definition_term_is_the_defined_word_not_a_fragment():
    assert (
        _term("불심검문이란 경찰관이 거동이 수상한 자를 정지시켜 질문하는 것을 말한다.")
        == "불심검문"
    )
    assert (
        _term(
            "참여적 개발이란 현지 주민을 개발사업에 적극적으로 참여시켜 효과성을 높이는 것을 의미한다."
        )
        == "참여적 개발"
    )
    assert (
        _term("법 제8조제2항 단서에서“대통령령으로 정한 사항”이란 다음 각 호의 비용을 말한다.")
        == "대통령령으로 정한 사항"
    )
    # 앞에 절이 붙었거나 막연한 낱말이면 용어가 아님
    assert (
        _term("여기서 말하는 정부란 입법부와 행정부와 사법부를 모두 포함한 정부를 의미한다.")
        is None
    )
    assert (
        _term("출석요구에 불응할 우려가 있는 경우라 함은 피의자가 도망하거나 하는 경우를 말한다.")
        is None
    )
    assert _term("그러나 불심검문이란 경찰관이 수상한 자를 정지시켜 질문하는 것을 말한다.") is None
    # 음성 대조 — 옛 정규식(탐욕적 t2)은 「이」를 용어에 딸려 보냄(「불심검문이」)
    old = re.compile(
        r"(?:[“\"「'‘](?P<t1>[^”\"」’'\n]{2,20})[”\"」’']|(?P<t2>[가-힣A-Za-z·]{2,16}))\s*(?:이란|이라 함은|라 함은|란)\s+(?P<d>.{4,}?)(?:말한다|뜻한다|의미한다|이르는 말이다)"
    )
    m = old.search("불심검문이란 경찰관이 수상한 자를 정지시켜 질문하는 것을 말한다.")
    assert m and m.group("t2") == "불심검문이"


NOISE_CASES = [
    ("법률 대리인의 지정은 감독을 확보하려는 것이다.137) 또한 중요하다", "137", "footnote_or_code"),
    ("규칙(이하 ‘P2B 규칙’이라고 함)”139)에 이어서 DSA는", "139", "footnote_or_code"),
    ("버스전용차선(504) 표시의 설치 예시도이다", "504", "footnote_or_code"),
    ("전화번호 02-3150-1505 로 연락한다", "3150", "phone_or_id"),
    ("서울고등법원 1986. 9. 23. 선고 86구38 판결 [교통사고]", "1986. 9. 23", "citation"),
    ("원칙이다(대법원 2009. 3. 12. 선고 2008도763 판결 참조)", "763", "citation"),
    ("정보를 신뢰하기도 한다(Ruva, 2010). 특히 판단이", "2010", "citation_year"),
    ("식별번호 [0026] 라고 기재하고 있는바", "0026", "zero_padded"),
    ("통계 결과 F(4, 1949)=89.37 로 유의하였다", "4, 1949", "number_list"),
    ("<112>부터 <382>까지 생략 한다는 내용이다", "112", "amendment_marker"),
    ("대법원 1994. 9. 27. 선고 94도1905 판결(공1994하, 2912)", "1994", "citation"),
]
KEEP_CASES = [
    ("경찰관은 6시간을 초과하여 머물게 할 수 없다", "6시간"),
    ("피고는 2010. 3. 5. 원고에게 5,000만원을 지급하였다", "2010. 3. 5"),
    ("피고는 2010. 3. 5. 원고에게 5,000만원을 지급하였다", "5,000만원"),
    ("벌금은 2,000만 원 이하로 한다", "2,000만 원"),
    ("경찰청장은 30일 이내에 통보하여야 한다", "30일"),
    ("대법원은 2020년에 이 법리를 선언하였다", "2020년"),
]


def _noise(text, needle):
    s = text.index(needle)
    return K.number_noise(text, s, s + len(needle), K._citation_spans(text))


def test_number_noise_rejects_bibliography_footnotes_and_codes_but_keeps_values():
    for text, needle, why in NOISE_CASES:
        assert _noise(text, needle) == why, (needle, _noise(text, needle))
    for text, needle in KEEP_CASES:
        assert _noise(text, needle) is None, needle


def test_number_noise_negative_control_footnote_becomes_candidate_again(monkeypatch):
    t = "버스전용차선(504) 표시의 설치 예시도는 다음과 같은 방식으로 그린다."
    assert not [c for c in K.extract_candidates(t) if c.kind == "number"], "부호 번호는 값이 아님"
    monkeypatch.setattr(K, "number_noise", lambda *a, **k: None)
    assert [c for c in K.extract_candidates(t) if c.kind == "number" and c.span(t) == "504"]


def test_candidate_spans_never_start_or_end_with_space_or_comma():
    texts = [
        T.LAW_TEXT,
        T.PREC_TEXT,
        "1. 증인 공소외 15, 공소외 5의 법정 각 진술은 위 인정에 반하는 부분을 제외하고 증거로 쓴다.\n",
        "민원 접수 후 14일이 경과하면 승인 주기는 7일이며 연도는 2019 에 시행하였다고 한다.\n",
    ]
    for t in texts:
        for c in K.extract_candidates(t, stratum="law"):
            sp = c.span(t)
            assert sp == sp.strip(" ,\t") or c.kind == "list", repr(sp)


# ───────────────────────────── 쉬운 말 피드백 ─────────────────────────────

CASES = [
    ("qg.answer_not_in_question", "정답 구절 '호스팅 서비스' 이 질문에 있음"),
    ("qg.self_contained", "법령 이름('경찰관 직무집행법')이 질문에 없음"),
    ("qg.no_context_attribution", "문맥 귀속 표현 '위 판결'"),
    ("qg.no_metadata_question", "서지 질문 표현 '시행일'"),
    (
        "qg.fact_preserve",
        "numbers: 질문에만 있는 값 {'1명': 1}; modality: 진술에 근거 문장에 없는 양태(의무·허용·금지)가 있음",
    ),
    ("qg.no_new_entities", "새 조문 ['제125조'] · 새 법령 이름 [] · 새 사람 이름 []"),
    ("qg.language_purity", "간체자 '几' 가 섞임"),
    ("c1.form_parse", "참거짓 진술에 정답 구절이 정확히 한 번 있어야 함"),
    ("c1.form_parse", "구조 출력 해석 실패"),
    ("c1.form_parse", "빈칸 표시 '[정답]' 가 글에 남음"),
    ("c1.think_leak", "완성 토큰 170 > 1.5 × 글 25 + 64"),
    ("c1.empty_form", "정리 뒤 비었거나 빈 양식"),
    ("c1.truncated", "finish_reason = length"),
    ("c1.call_limit", "생성 칸 모델 호출 상한 도달"),
    ("qg.eval_match", "차단목록 열쇠 abcd…"),
]


def test_feedback_is_plain_korean_with_location_draft_and_no_bare_check_ids():
    draft = "호스팅 서비스는 정보의 저장 및 접근 권한을 이용자에게 제공하기 때문에 중요한 역할을 하는 이유는 무엇입니까?"
    for check, detail in CASES:
        fb = FB.build_feedback(
            [{"check": check, "detail": detail}],
            text=draft,
            span="호스팅 서비스",
            titles=["경찰관 직무집행법"],
        )
        assert fb.startswith("[재시도 피드백]\n"), check
        assert "지난 시도의 질문" in fb and draft[:30] in fb, "지난 글을 보여 줌"
        assert not re.search(r"\b(?:qg|c1|c2)\.", fb), (check, fb)
        assert len(fb) < 1500, "길이 상한"
        assert fb == FB.build_feedback(
            [{"check": check, "detail": detail}],
            text=draft,
            span="호스팅 서비스",
            titles=["경찰관 직무집행법"],
        ), "결정적"
    fb = FB.build_feedback(
        [{"check": "qg.answer_not_in_question", "detail": CASES[0][1]}],
        text=draft,
        span="호스팅 서비스",
    )
    assert "「호스팅 서비스」" in fb and "정답 구절을 빼고" in fb and "호스팅 서비스는 정보" in fb
    # 참거짓 — 정답 구절을 고쳐 쓴 경우 구체적으로 알려 줌
    tf = FB.build_feedback(
        [{"check": "c1.form_parse", "detail": "참거짓 진술에 정답 구절이 정확히 한 번 있어야 함"}],
        text="원고는 1997년 7월 10일에 대형면허를 취득했다.",
        span="1997. 7. 10",
        out_key="statement",
    )
    assert "지난 시도의 진술" in tf and "「1997. 7. 10」" in tf and "고쳐 쓰거나" in tf
    # 여러 문제는 항마다 한 줄, 같은 말 중복 없음
    multi = FB.build_feedback(
        [{"check": c, "detail": d} for c, d in CASES[:7]], text=draft, span="호스팅 서비스"
    )
    assert multi.count("\n1. ") == 1 and "\n6. " in multi and "\n7. " not in multi, "항은 6 개까지"
    assert len(multi) < 1800


def test_old_style_feedback_listed_bare_check_ids_negative_control():
    res = G.C1Result(
        {"qg.answer_not_in_question": "fail"}, [{"check": CASES[0][0], "detail": CASES[0][1]}]
    )
    g = G.GenAttempt(text="호스팅 서비스는 무엇입니까?")
    old = U.feedback_of(res, g)  # su 없이 부르면 옛 꼴(검사 id 줄)
    assert "qg.answer_not_in_question" in old and "지난 시도의 질문" not in old


def test_check_question_tool_report_is_plain_korean_and_bounded():
    rep = FB.tool_report(
        [{"check": "qg.answer_not_in_question", "detail": CASES[0][1]}],
        text="호스팅 서비스는 무엇입니까?",
        span="호스팅 서비스",
    )
    assert rep["passed"] is False and rep["problems"] and "정답 구절을 빼고" in rep["problems"][0]
    assert "qg." not in json.dumps(rep, ensure_ascii=False)
    ok = FB.tool_report([], text="질문", span="x")
    assert ok["passed"] is True and ok["problems"] == []


# ───────────────────────────── 판정 인용 맞춤 ─────────────────────────────

SRC = (
    "경찰관서별 KICS관리자 인사배치와 관련한 기 지시공문(과학수  사센터-47525 2011. 7. 15)은 본 계획으로 대체한다.\n"
    "또한 대법원은 ‘선의의 제3자에 대하여 책임을 지도록’ 규정한 것으로 보고, 그 요건은 생각하여문제를 해결하려는 태도이다.\n"
    "항고는 재판의 공고가 있는 때에는 그 공고가 있은 날부터 14일이내에 하여야 한다."
)


def test_snap_quote_fixes_format_only_differences_and_never_fabrications():
    # 띄어쓰기·따옴표 종류만 다른 인용 → 원문의 실제 글로
    q1 = "경찰관서별 KICS관리자 인사배치와 관련한 기 지시공문(과학수사센터-47525 2011. 7. 15)은 본 계획으로 대체한다."
    real = U.snap_quote(q1, SRC)
    assert real and G.verify_quote(real, SRC)["found"]
    q2 = "또한 대법원은 '선의의 제3자에 대하여 책임을 지도록' 규정한 것으로 보고"
    assert (U.snap_quote(q2, SRC) or "").startswith("또한 대법원은 ‘선의의")
    q3 = "그 요건은 생각하여 문제를 해결하려는 태도이다."
    assert U.snap_quote(q3, SRC)
    # 음성 대조 — 숫자·낱말을 바꾼 인용, 너무 짧은 인용, 이미 정확한 인용은 맞추지 않음
    assert U.snap_quote("항고는 재판의 공고가 있은 날부터 15일 이내에 하여야 한다", SRC) is None
    assert (
        U.snap_quote("또한 대법원은 선의의 제3자에게 책임을 지우도록 규정한 것으로 보고", SRC)
        is None
    )
    assert U.snap_quote("14일", SRC) is None and U.snap_quote("거짓", SRC) is None
    exact = "항고는 재판의 공고가 있는 때에는"
    assert U.snap_quote(exact, SRC) is None
    # 지어낸 글
    assert (
        U.snap_quote("경찰청장은 모든 사건에 대하여 즉시 보고하여야 한다고 규정하고 있다", SRC)
        is None
    )


def test_snap_judge_quotes_turns_quote_missing_into_pass_and_fabrication_stays_dropped():
    good = {
        "verdict": "pass",
        "reasons": [],
        "quotes": [
            {
                "claim": "조건",
                "quote": "또한 대법원은 '선의의 제3자에 대하여 책임을 지도록' 규정한 것으로 보고",
            }
        ],
    }
    plain = G.check_judge(good, SRC, G.QJ_REASONS_V1)
    assert plain.outcome == "c2.quote_missing", "맞춤 전: 따옴표 모양 때문에 탈락(파일럿 결함)"
    snapped, log = U.snap_judge_quotes(good, SRC)
    assert len(log) == 1
    res = G.check_judge(snapped, SRC, G.QJ_REASONS_V1)
    assert res.outcome == "pass" and res.quotes_ok
    fake = {
        "verdict": "pass",
        "reasons": [],
        "quotes": [
            {"claim": "조건", "quote": "항고는 재판의 공고가 있은 날부터 15일 이내에 하여야 한다"}
        ],
    }
    snapped2, log2 = U.snap_judge_quotes(fake, SRC)
    assert (
        log2 == [] and G.check_judge(snapped2, SRC, G.QJ_REASONS_V1).outcome == "c2.quote_missing"
    )
    assert (
        U.snap_judge_quotes(None, SRC) == (None, [])
        and U.snap_judge_quotes({"quotes": 3}, SRC)[1] == []
    )


# ───────────────────────────── 생각 샘 보정 ─────────────────────────────


def _raw(tool_args, ct, extra=None):
    msg = {
        "content": "",
        "tool_calls": [
            {
                "function": {
                    "name": "check_question",
                    "arguments": json.dumps({"question": a}, ensure_ascii=False),
                }
            }
            for a in tool_args
        ],
        **(extra or {}),
    }
    return {
        "choices": [{"message": msg, "finish_reason": "tool_calls"}],
        "usage": {"completion_tokens": ct},
    }


def test_think_leak_does_not_count_parallel_tool_call_arguments_but_still_catches_leaks():
    args = ["서남지구전투경찰대설치법은 언제 폐지되었습니까?"] * 4
    text = "서남지구전투경찰대설치법은 언제 폐지되었습니까?"
    raws = [_raw(args, 170)]
    # 판 2.5 — qagen 에 있던 도구 호출 인지 비율이 공용 규칙으로 올라감: 공용 규칙도 병렬 도구 호출 턴을 샘으로 세지 않는다(옛 이름은 같은 함수를 부름)
    assert G.think_leak(raws, text) is None
    assert U.think_leak_tool_aware(raws, text) is None
    # 음성 대조 — 숨은 생각 토큰(도구 인수·본문으로 설명 안 됨)은 여전히 샘
    assert U.think_leak_tool_aware([_raw(args[:1], 900)], text)
    # reasoning 필드가 있으면 그대로 샘
    assert U.think_leak_tool_aware([_raw(args, 170, {"reasoning_content": "음…"})], text)
    assert U.think_leak_tool_aware([_raw(args, 40)], "<think>…</think> 질문") is not None


# ───────────────────────────── 빈칸 문장 · 자리표시 검사 ─────────────────────────────


def _law_su(form="value_question"):
    p = qp(forms={"law": [form]}, max_items_per_chunk=3)
    row = T.chunk_row(
        "law-1",
        1,
        T.LAW_TEXT,
        source="law",
        stratum="law",
        kind="law",
        src={"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"},
    )
    cs = [U.make_chunk(row, None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs if c.stratum])
    pl = U.plan_slots(p, cs, set(), {}, pool)
    return p, next(iter(pl.values())).slots[0]


def test_user_prompt_gives_blank_sentence_so_model_masks_the_answer():
    _, su = _law_su()
    bl = U.blank_sentence(su)
    assert bl and U.BLANK_MARK in bl and su.span not in bl
    assert bl.replace(U.BLANK_MARK, su.span) == su.sentence
    up = U.user_prompt(su, None)
    assert "<빈칸 문장>" in up and U.BLANK_MARK in up and "의문사" in up
    fb = "[재시도 피드백]\n지난 시도의 질문(고칠 대상): 「x」\n"
    assert fb.strip() in U.user_prompt(su, fb)


def test_truefalse_prompt_has_no_blank_but_requires_verbatim_span():
    p = qp(forms={"precedent": ["truefalse"]}, max_items_per_chunk=2)
    cs = [U.make_chunk(T.chunk_row("prec-0", 1, T.PREC_TEXT), None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs if c.stratum])
    su = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots[0]
    assert U.blank_sentence(su) is None
    up = U.user_prompt(su, None)
    assert "<빈칸 문장>" not in up and "글자 하나 바꾸지 말고" in up and su.span in up


def test_placeholder_left_in_question_is_a_form_parse_failure():
    p, su = _law_su()
    ctx = U.check_ctx(p, None, set(), {})
    base = f"경찰관 직무집행법에서 '{su.sentence.replace(su.span, '무엇', 1)}' 의 무엇은?"
    for bad in (base + " [정답]", base.replace("무엇", U.BLANK_MARK, 1), base + " ____"):
        _, f, _ = U.text_checks(ctx, su, bad)
        assert "c1.form_parse" in {x["check"] for x in f}, bad
    _, f_ok, _ = U.text_checks(ctx, su, base)
    assert "c1.form_parse" not in {x["check"] for x in f_ok}, "자리표시가 없으면 통과(음성 대조)"


def test_roundtrip_system_prompt_asks_for_shortest_phrase_not_whole_sentence():
    sysmsg = U.prompt_template(U.PROMPT_RT_ID, "system.txt")
    assert "가장 짧은 구절" in sysmsg and "문장 전체" in sysmsg
    assert U.PROMPT_GEN_ID == "qg-6" and U.PROMPT_RT_ID == "qx-6"
    assert U.RT_SCHEMA["properties"]["answer"]["description"]
    assert U.Q_SCHEMA["properties"]["question"]["description"]
    assert U.S_SCHEMA["properties"]["statement"]["description"]


@pytest.mark.parametrize(
    "name,version",
    [
        ("qg-base", 7),
        ("qg-form-span-question", 3),
        ("qg-form-truefalse", 5),
        ("qj-base", 10),
        ("qj-form-truefalse", 8),
    ],
)
def test_skill_versions_bumped_and_consistent_with_checks(name, version):
    s = G.load_skill(U.SKILLS_DIR, name)
    assert s.version == version
    body = s.body
    if name == "qg-base":
        assert "빈칸 문장" in body and "정답 문장" in body and "구조 출력 도구" in body
    if name == "qg-form-truefalse":
        assert "고쳐 쓰지 않기" in body and "정확히 한 번" in body
    if name == "qj-base":
        assert "close_match" in body and "12자 이상" in body
    if name == "qj-form-truefalse":
        assert "일부러 바꾼" in body and "결함이 아닙니다" in body


def test_truefalse_candidate_tells_judge_that_false_label_differs_on_purpose():
    p = qp(forms={"precedent": ["truefalse"]}, max_items_per_chunk=3)
    cs = [U.make_chunk(T.chunk_row("prec-0", 1, T.PREC_TEXT), None)]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs if c.stratum])
    slots = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots
    seen = set()
    for su in slots:
        cand = U.candidate_text(su, "진술 글")
        if su.slot.truth is False:
            assert "바꾼 값:" in cand and "결함이 아닙니다" in cand
        else:
            assert "바꾼 값:" not in cand and "「참」인 문항" in cand
        seen.add(bool(su.slot.truth))
    assert seen  # 적어도 한 갈래는 시험됨
