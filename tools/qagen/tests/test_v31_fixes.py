# SPDX-License-Identifier: Apache-2.0
"""판 3.1 작은 고침 회차 시험 — 실제 파일럿(qwen3.5-122b, 문항 자리 628·채택 271)에서 나온 세 가지 탈락 원인.

① 응용: 한 문장 「(법령 인용,) 경찰관 A 가 …한 경우, …은 무엇입니까?」 도 상황이 있으면 통과(규칙 되풀이는 여전히 탈락) · 응용 빈칸 안내가 상황 서술을 요구
② qg.no_new_entities: 조각 자신의 법령·규칙 이름과 약칭·접미 꼴(「운영규칙」)은 새 이름이 아님 — 진짜 새 법령 이름은 계속 잡힘
③ 참거짓: 주체·용어를 갈아 끼운 거짓 진술의 조사(「방법론는」)를 새 낱말 받침에 맞춤

음성 대조는 「일부러 고치기 전 동작으로 돌려 실패하는지」를 함께 보임."""

from __future__ import annotations

import re

import qagen_testlib as T
from pmodel_qagen import feedback as FB
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U
from pmodel_qagen._vendor.pmodel_gen import factcheck as FC

RULE = "경찰서장은 접수한 민원을 접수일부터 7일 이내에 처리하여야 한다."


# ───────────────────────────── ① 응용 한 문장 상황절 ─────────────────────────────


def test_one_sentence_situation_with_actor_passes():
    q = "시민안심 민원 처리 규칙 제6조에 따를 때, 민원 담당 경찰관 A 가 민원을 접수한 경우, 처리 기한은 접수일부터 얼마입니까?"
    assert K.one_sentence_situation(q)
    assert K.application_problem(q, RULE) is None
    # 인용 머리 없이도, 「~하였다면」 꼴도
    assert (
        K.application_problem("운전자 B 가 정지선을 넘어 정차하였다면, 범칙금은 얼마입니까?", RULE)
        is None
    )
    # 인용 머리에 인물이 먼저 나오는 꼴(머리를 떼면 인물이 사라지는 경우)
    assert K.one_sentence_situation(
        "경찰관 A 가 가나다 규칙 제3조에 따라 유실물을 인계받은 경우, 보관 기간은 얼마입니까?"
    )


def test_one_sentence_without_concrete_situation_still_fails_negative_controls():
    for bad in (
        # 규칙 문장을 빈칸만 바꿔 한 문장으로 쓴 것(저장 파일럿 첫 시도의 대부분)
        "가나다 운영규칙 제8조에 따라 위원장이 소집하는 정기회의는 분기에 몇 회 개최합니까?",
        # 조건절은 있으나 인물이 없음 — 규칙 되풀이
        "가나다 감사 규칙 제15조에 따라 감사를 실시하기로 결정하고 감사계획을 수립한 경우, 감사관에게 통보해야 하는 기한은 며칠까지입니까?",
        # 인물은 있으나 상황절 + 쉼표 + 질문 꼴이 아님
        "경찰관 A 가 민원을 접수하면 처리 기한은 얼마입니까?",
        # 질문으로 끝나지 않음
        "경찰관 A 가 민원을 접수한 경우, 처리 기한이 정해져 있다.",
        # 약어에 든 대문자는 인물이 아님
        "S&P 500에 포함된 기업을 조사하는 연구자가 확인한 경우, 플랫폼 기업 수는 몇 개입니까?",
        # 너무 짧은 상황절
        "A 가 간 경우, 얼마입니까?",
    ):
        assert not K.one_sentence_situation(bad), bad
        why = K.application_problem(bad, RULE)
        assert why and "문장이 하나뿐" in why, bad


def test_other_application_rules_still_apply_to_one_sentence_situations():
    # 상황절 허용이 날짜·금액·이름 거름까지 풀면 안 됨
    for bad, key in (
        ("2024. 3. 1. 경찰관 A 가 민원을 접수한 경우, 처리 기한은 얼마입니까?", "날짜"),
        ("경찰관 A 가 3천만원 사건의 민원을 접수한 경우, 처리 기한은 얼마입니까?", "금액"),
        ("경찰관 A 가 홍길동 씨의 민원을 접수한 경우, 처리 기한은 얼마입니까?", "사람 이름"),
        ("경찰관 A 가 피고인의 민원을 접수한 경우, 처리 기한은 얼마입니까?", "개별 사건"),
    ):
        why = K.application_problem(bad, RULE)
        assert why and key in why, (bad, why)


def test_application_skill_examples_pass_the_application_check():
    """판 3.2 — 응용 skill 의 예시 셋이 코드 검사(상황 + 적용 판단)를 모두 통과하고, 정답 라벨이 규칙 값과 상황 값의 비교와 같음."""
    sk = G.load_skill(U.SKILLS_DIR, "qg-form-application")
    assert sk.version >= 3
    ex = re.findall(
        r"\*\*예 \d\((예|아니오)\)\*\* — 규칙 「…(.+?)」\(정답 구절 「(.+?)」\), 상황의 값 「(.+?)」, 정답 (?:예|아니오):\n「(.+?)」",
        sk.body,
    )
    assert len(ex) == 3
    for label, rule, span, xt, q in ex:
        sent = "경찰서장은 " + rule + "."
        s0 = sent.index(span)
        spec = K.compare_spec(sent, s0, s0 + len(span))
        assert spec is not None, rule
        m = re.match(r"(\d+)", xt)
        x = int(m.group(1))
        fits = K.compare_holds(spec["op"], x, spec["n"])
        assert label == ("예" if fits else "아니오"), (rule, xt)
        app = {**spec, "x": x, "x_text": xt, "fits": fits, "label": label}
        assert K.application_judgment_problem(q, app) is None, q
        assert K.application_problem(q, f"{sent} {xt}") is None, q
        assert span not in q, "정답 구절이 예시 질문에 드러남"
        # 음성 대조 — 같은 예시에서 상황 값을 빼거나 규칙 값을 쓰면 걸림
        assert K.application_judgment_problem(q.replace(xt, "며칠"), app)
        assert K.application_judgment_problem(q + f" ({spec['n_text']}{spec['unit']})", app)


def test_application_blank_note_asks_for_a_situation_not_a_question_rewrite():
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
    slots = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots
    app = next(su for su in slots if su.form == "application")
    val = next(su for su in slots if su.form == "value_question")
    pa, pv = U.user_prompt(app, None), U.user_prompt(val, None)
    # 판 3.2 — 응용(적용 판단)은 정답이 「예/아니오」라 빈칸 문장이 없고, 상황의 값·정답 라벨을 안내
    assert (
        "<빈칸 문장>" not in pa and "상황의 값 「" in pa and "정답: " in pa and "규칙의 값 「" in pa
    )
    # 음성 대조 — 다른 꼴의 빈칸 안내는 그대로(옛 문구)
    if "<빈칸 문장>" in pv:
        assert "질문으로 쓰십시오" in pv and "그대로 질문으로 바꾸지 마십시오" not in pv


def test_application_feedback_carries_example_and_one_sentence_rule():
    m = FB.explain("qg.application_ok", "문장이 하나뿐", text="질문", span="s")[0]
    assert "경찰관 A" in m and "상황절" in m and "예:" in m


# ───────────────────────────── ② 새 법령 이름 오탐 ─────────────────────────────

TITLE = "외사치안협력위원회 운영규칙"
SRC = "## 제8조(회의)\n\n- ② 정기회의는 위원장이 소집하며 분기에 1회 개최한다.\n"  # 조각 글에는 이름 줄이 없음(원천이 출처 줄로만 줌)


def _fp(out, title=TITLE, abbrs=()):
    r = FC.check_no_new_entities(SRC, out, known_names=K.own_title_names(title, abbrs))
    return r.failed


def test_own_title_and_suffix_forms_are_not_new_law_names():
    full = f"{TITLE} 제8조에 따라 정기회의는 분기에 몇 회 개최합니까?"
    assert _fp(full) is False
    assert _fp("외사치안협력위원회 운영규칙에 따라 정기회의는 분기에 몇 회 개최합니까?") is False
    # 끝 낱말만 쓴 약칭(「운영규칙」) · 붙여 쓴 꼴
    assert _fp("운영규칙 제8조에서 정한 정기회의는 분기에 몇 회 개최합니까?") is False
    assert _fp("외사치안협력위원회운영규칙 제8조의 정기회의는 몇 회입니까?") is False
    # 따옴표로 감싼 정식 이름
    assert _fp(f"「{TITLE}」 제8조의 정기회의는 몇 회입니까?") is False
    # 긴 이름 — 실제 파일럿에서 오탐이던 이름
    long_t = "경찰 물리력 행사의 기준과 방법에 관한 규칙"
    assert _fp(f"「{long_t}」 제8조 …", title=long_t) is False
    assert _fp(f"{long_t} 제8조 …", title=long_t) is False
    assert _fp("처리규칙 제8조에서 …", title="경찰청 소관 국가연구개발사업 처리규칙") is False
    # 법령약칭명도 알려진 이름
    assert _fp("경직법 제8조에서 …", title="경찰관 직무집행법", abbrs=("경직법",)) is False


def test_new_law_names_are_still_caught_negative_controls():
    # 같은 접미(…규칙)라도 이름에 없는 낱말이 붙으면 새 이름
    assert _fp("개인정보 보호법 제5조에 따라 정기회의는 몇 회 개최합니까?") is True
    assert _fp("도로교통법에 따라 정기회의는 분기에 몇 회 개최합니까?") is True
    assert _fp("감사규칙 제8조에 따라 정기회의는 몇 회 개최합니까?") is True
    # 접미를 바꾼 꼴(규칙→법)은 허용하지 않음
    assert _fp("외사치안협력위원회 운영법 제8조에 따라 …") is True
    # 새 조문·새 사람 이름은 그대로 잡힘
    r = FC.check_no_new_entities(SRC, "제31조에 따라 …", known_names=K.own_title_names(TITLE))
    assert r.failed and "제31조" in r.detail
    # 옛 동작(조각 이름을 모름)에서는 같은 정상 문장이 실패 — 이 고침이 오탐의 원인을 짚음
    old = FC.check_no_new_entities(SRC, f"{TITLE} 제8조에 따라 …", known_names=())
    assert old.failed


def test_text_checks_use_chunk_title_for_no_new_entities():
    p = P.QagenParams.model_validate(
        {
            "min_chars": 50,
            "seed": 7,
            "forms": {"law": ["value_question"]},
            "max_items_per_chunk": 4,
        }
    )
    text = (
        "## 제8조(회의)\n\n- ① 회의는 정기회의와 임시회의로 구분한다.\n- ② 정기회의는 위원장이 소집하며 분기에 1회 개최한다.\n"
        "- ③ 임시회의는 위원장이 필요하다고 인정하는 경우 소집한다.\n"
    )
    row = T.chunk_row(
        "a-1", 1, text, source="law", stratum="law", kind="law", src={"행정규칙명": TITLE}
    )
    cs = [U.make_chunk(row, None)]
    assert cs[0].title == TITLE and TITLE not in cs[0].text
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs])
    su = next(iter(U.plan_slots(p, cs, set(), {}, pool).values())).slots[0]
    ctx = U.check_ctx(p, None, set(), {})
    ok = f"{TITLE} 제8조에 따라 위원장이 소집하는 회의의 개최 주기는 무엇입니까? 운영규칙 기준입니다."
    ch, _f, _i = U.text_checks(ctx, su, ok)
    assert ch["qg.no_new_entities"] == "pass"
    bad = "개인정보 보호법 제8조에 따라 위원장이 소집하는 회의의 개최 주기는 무엇입니까?"
    ch2, f2, _i2 = U.text_checks(ctx, su, bad)
    assert ch2["qg.no_new_entities"] == "fail" and any(
        x["check"] == "qg.no_new_entities" for x in f2
    )


# ───────────────────────────── ③ 거짓 참거짓의 조사 ─────────────────────────────


def test_subject_swap_fixes_the_josa_after_the_new_word():
    sw = K.swap_in_statement
    assert (
        sw("빅데이터는 Big 과 Data 가 결합된 단어이다", "빅데이터", "방법론", fix_josa=True)
        == "방법론은 Big 과 Data 가 결합된 단어이다"
    )
    assert (
        sw("기업들은 빅데이터를 처리한다", "기업들", "유럽연합 집행위원회", fix_josa=True)
        == "유럽연합 집행위원회는 빅데이터를 처리한다"
    )
    assert sw("가는 서울을 본다", "서울", "경찰서", fix_josa=True) == "가는 경찰서를 본다"
    assert sw("방법론으로 처리", "방법론", "서울", fix_josa=True) == "서울로 처리"  # ㄹ 받침 + 으로
    assert sw("서울로 처리", "서울", "방법론", fix_josa=True) == "방법론으로 처리"
    # 조사가 아니라 낱말이 이어지면 그대로(「이내」「가능」)
    assert sw("서울이내에서", "서울", "경찰", fix_josa=True) == "경찰이내에서"
    assert sw("서울이 가능하다", "서울", "경찰서", fix_josa=True) == "경찰서가 가능하다"


def test_josa_fix_is_off_for_value_swaps_and_reversible():
    # 값 바꿈(기본)은 이전과 같은 글자 — 같은 입력에 같은 출력(골든 불변)
    assert K.swap_in_statement("가는 6시간이다", "6시간", "12시간") == "가는 12시간이다"
    assert K.swap_in_statement("5년으로 한다", "5년", "4년") == "4년으로 한다"
    # 되돌림 왕복(postcheck 가 하는 일): 원래 진술이 맞는 조사였다면 같은 글이 복원됨
    orig = "빅데이터는 가공 기술이다"
    fake = K.swap_in_statement(orig, "빅데이터", "방법론", fix_josa=True)
    assert K.swap_in_statement(fake, "방법론", "빅데이터", fix_josa=True) == orig
    # 한글로 끝나지 않는 낱말은 읽는 법을 몰라 조사를 건드리지 않음
    assert K.fix_josa_after("KICS는 시스템이다", 4, "KICS") == "KICS는 시스템이다"
