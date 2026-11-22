# SPDX-License-Identifier: Apache-2.0
"""검사 판 cg-check-5 · 묶음 판 6 최소 자기 시험(원격 0) — 시범 재실행 문항 단계 집중 고침(D2-0625 ④).

① 보기 포함은 어절 단위(앞뒤가 한글로 붙은 포함은 뺌) — 낱말째 포함은 그대로 탈락(음성).
② 뼈대 계산 꼴(날짜·금액)의 뼈대 정답 값은 풀이에 써도 됨 — 다른 값·판단 꼴은 그대로 탈락(음성).
③ 법 적용 꼴 정답 글이 기록에 있으면 서류 단계에서 잡음 — 표지가 없으면 검사하지 않음.
④ 옮김 지적에 옮긴 구절 · 재시도 안내가 그 구절을 보임 · 문항 지적 「Q3: 」를 떼고 갈래를 고름(cg-check-4 피해자 갈래가 맞지 않던 것).
⑤ 긴급체포 보기 넷(도구가 씀)이 뼈대 정답 규칙·보기 규칙을 지킴 · 죄명 정답 보기 글이 정답 표지를 담음.
⑥ 기록 작성 날짜는 선언 없는 바꿈이 아님 · 그 밖 날짜는 그대로 탈락.
⑦ 원천 사실을 다시 적은 판결 문장은 문항 칸 원천에서 빠지고 남은 번호는 그대로.
⑧ 「관할 경찰서로 112 신고」 는 도로명 주소가 아님.
계약·골든·음성 대조 전수는 test-engineer 몫. 이름·기관은 모두 지어낸 것."""

from __future__ import annotations

from types import SimpleNamespace

from pmodel_casegen import casecheck as CC
from pmodel_casegen import cgreq as RQ
from pmodel_casegen import cgtypes as T
from pmodel_casegen import cgview as V

DOCS = (
    ("피해자 진술조서", "피해자 손해인은 2024. 3. 5. 남영순에게 맞아 다쳤다고 진술하였다."),
    ("수사보고", "담당 경찰관 백지우가 2024. 3. 19. 피의자 남영순을 조사하였습니다."),
)


def _q(**kw) -> CC.Question:
    base = dict(
        qid="Q1",
        form="apply_offense",
        question="남영순의 행위에 적용되는 죄명은?",
        options=("상해죄", "공갈죄", "협박죄", "업무방해죄"),
        answer="1",
        evidence=(CC.Evidence("record", "record:1", 0, 10, "피해자 손해인은"),),
    )
    base.update(kw)
    return CC.Question(**base)


# ① 보기 포함 — 어절 단위
def test_word_level_inclusion():
    assert not CC.word_in("과실치상죄", "업무상과실치상죄")
    assert not CC.word_in("치상죄", "과실치상죄")
    assert CC.word_in("할 수 있다", "검사의 승인 없이 할 수 있다")
    assert CC.word_in("상해죄", "상해죄 및 폭행죄")
    ok = _q(options=("과실치상죄", "업무상과실치상죄", "중과실치상죄", "업무방해죄"))
    assert not any("포함됨" in h.detail for h in CC.options_check(ok))
    bad = _q(options=("할 수 있다", "검사의 승인 없이 할 수 있다", "할 수 없다", "모른다"))
    assert any("포함됨" in h.detail for h in CC.options_check(bad))


# ② 뼈대 계산 꼴의 뼈대 정답 값
def _repeat_view() -> CC.CaseView:
    return CC.CaseView(
        DOCS, (), (), (), {"gold": {"repeat_date": {"kind": "date", "value": "2026-11-18"}}}
    )


def test_gold_value_allowed_in_rationale():
    q = _q(
        form="repeat_date",
        options=(),
        answer="2026. 11. 18.",
        answer_kind="date",
        fixed_by="skeleton",
        rationale="집행을 마친 날부터 3년이 되는 날은 2026. 11. 18.입니다.",
    )
    assert CC.a_no_new_values(_repeat_view(), q) == []
    other = _q(
        form="repeat_date",
        options=(),
        answer="2026. 11. 18.",
        answer_kind="date",
        fixed_by="skeleton",
        rationale="2027. 1. 2.까지 누범 기간입니다.",
    )
    assert CC.a_no_new_values(_repeat_view(), other)
    judged = _q(form="claim_judgment", rationale="2026. 11. 18.에 끝납니다.")
    assert CC.a_no_new_values(_repeat_view(), judged)


# ③ 법 적용 꼴 정답 글 — 서류 단계
def test_k6_record_at_render():
    v = CC.CaseView(
        (*DOCS, ("수사보고", "의견: 상해 결과를 초래한 것으로 보임")),
        (),
        (),
        (),
        {"answer_cores": ["상해"]},
    )
    hits = CC.k6_record(v)
    assert [h.check for h in hits] == ["cg.k6_leak"] and "「상해」" in hits[0].detail
    assert CC.k6_record(CC.CaseView(DOCS, (), (), (), {"answer_cores": ["상해"]})) == []
    assert CC.k6_record(CC.CaseView(v.documents, (), (), (), {})) == []  # 표지 없음 = 검사 안 함
    rep = SimpleNamespace(failed=[{"check": "cg.k6_leak", "detail": hits[0].detail}])
    assert "행위·결과로" in RQ.c1_feedback(None, rep, None)


# ④ 옮김 지적·재시도 안내·문항 번호 떼기
def test_copy_detail_and_feedback_show_piece():
    facts = "피고인은 피해자에게 금값이 오르니 돈을 빌려주면 석 달 뒤 이자와 함께 갚겠다고 거짓말하였다."
    v = CC.CaseView((("진술", "그는 " + facts[4:50] + " 하였다"),), (), ())
    hits, n = CC.k2_copy(v, facts, 30)
    assert n > 30 and "옮긴 구절 「" in hits[0].detail
    rep = SimpleNamespace(failed=[{"check": "cg.k2_copy", "detail": hits[0].detail}])
    fb = RQ.c1_feedback(None, rep, None)
    assert CC.common_piece(v.record, facts, n) in fb and "표(순번" in fb


def test_feedback_strips_question_prefix():
    rep = SimpleNamespace(
        failed=[
            {
                "check": "cg.k6_leak",
                "detail": "Q3: 피해자 특정 꼴 — 정답 글이 기록에 그대로 있는데 보기 넷이 모두 기록에 나오지 않음",
            },
            {"check": "cg.options", "detail": "Q4: 부정 발문(옳지 않은 것·틀린 것)"},
            {"check": "cg.options", "detail": "Q2: 보기 0개·서로 다름이 아님"},
        ]
    )
    fb = RQ.c1_feedback(None, rep, None)
    assert "기록에 나오는 인물·기관 이름 그대로" in fb
    assert "「가장 적절한 것」" in fb and "단답으로 쓰지 않음" in fb


# ⑤ 도구가 쓰는 정답 보기
def _unit_with(gold: dict, offenses=("상해",), forms=("arrest",), uid="prec:1") -> SimpleNamespace:
    sk = SimpleNamespace(offenses=offenses, forms=forms, shifted_dates=["2024-03-05"])
    return SimpleNamespace(id=uid, gold=gold, sk=sk, forms=forms)


def test_arrest_options_follow_gold_rule():
    for ok in (True, False):
        g = {
            "kind": "tokens",
            "any": ["할 수 있", "가능"] if ok else ["할 수 없", "불가"],
            "max_years": 7 if ok else 2,
            "phrase": {"key": "형법|제257조", "phrase": "7년 이하의 징역 또는 1천만원 이하의 벌금"},
        }
        for uid in ("prec:1", "prec:2", "prec:3"):
            opts, k = RQ.arrest_options(_unit_with({"arrest": g}, uid=uid))
            q = _q(form="arrest", options=tuple(opts), answer=str(k), fixed_by="skeleton")
            v = CC.CaseView(DOCS, (), (), (q,), {"gold": {"arrest": g}})
            assert CC.answer_from_skeleton(v, q) == [], (ok, uid, opts)
            assert CC.options_check(q) == [], (ok, uid, opts)
            assert not CC.longest_is_answer(opts, str(k))
            assert "벌금" not in opts[k - 1]


def test_apply_answer_and_cores():
    u = _unit_with(
        {"apply_offense": {"kind": "tokens", "any": ["공무집행방해", "무면허운전", "상해"]}},
        offenses=("공무집행방해", "상해", "도로교통법위반(무면허운전)"),
        forms=("apply_offense",),
    )
    assert V.apply_answer(u) == "공무집행방해죄"
    assert V.answer_cores(u) == ["공무집행방해"]
    assert V.offense_display("도로교통법위반(무면허운전)") == "도로교통법위반(무면허운전)"
    q = _q(options=("공무집행방해죄", "폭행죄", "협박죄", "업무방해죄"), fixed_by="skeleton")
    v = CC.CaseView(DOCS, (), (), (q,), {"gold": u.gold})
    assert CC.answer_from_skeleton(v, q) == []


# ⑥ 기록 작성 날짜
def test_record_dates_allowed_in_k8():
    u = _unit_with({})
    rd = V.record_dates(u)
    assert rd == ["2024-03-12", "2024-03-19", "2024-03-26"]
    marks = {"fact_dates": ["2024-03-05"], "year_shift": 0, "allowed_dates": rd}
    v = CC.CaseView(DOCS, (), (), (), marks)
    assert CC.k8_changes(v) == []
    bad = CC.CaseView((*DOCS, ("회보", "2024. 4. 30. 회보")), (), (), (), marks)
    assert any("undeclared_change" in h.detail for h in CC.k8_changes(bad))


# ⑦ 원천 사실을 다시 적은 판결 문장은 문항 칸에서 뺌
def test_source_block_hides_labels_keeps_numbers():
    sents = (
        T.Sent("J1", "judgment", "prec:1", 0, 5, "판단 하나"),
        T.Sent("J2", "judgment", "prec:1", 6, 11, "판단 둘"),
        T.Sent("J3", "judgment", "prec:1", 12, 17, "판단 셋"),
    )
    u = SimpleNamespace(sents=sents)
    out = RQ.source_block(u, {"J2"})
    assert "[J1] 판단 하나" in out and "[J3] 판단 셋" in out and "J2" not in out


# ⑧ 「관할 경찰서로 112 신고」 는 도로명 주소가 아님 — 도로명은 그대로 잡음(음성)
def test_road_number_not_emergency_call():
    base = CC.CaseView(DOCS, (), (), ())
    call = CC.CaseView((*DOCS, ("신고", "관할 경찰서로 112 신고 접수")), (), (), ())
    assert CC.k2_source_ids(call) == CC.k2_source_ids(base) == []
    road = CC.CaseView((*DOCS, ("진술", "은하수로 12 앞에서")), (), (), ())
    assert [h.check for h in CC.k2_source_ids(road)] == ["cg.k2_source_ids"]
