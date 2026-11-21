# SPDX-License-Identifier: Apache-2.0
"""시범 실생성(채택 0/20) 뒤 고침 회차 최소 자기 시험(원격 0) — 검사 판 cg-check-3 · 뼈대 판 cg-skeleton-2 · 묶음 판 5.

① `cg.k8_changes`: 바꾼 사실 목록에 도구 몫(가상 이름·날짜 이동·지명)을 모델 kind 로 되풀이한 항목은 바꿈이 아님(양성) —
   값·관계·나이가 하나라도 다르거나 빠지면 그대로 탈락(음성).
② `cg.k2_source_ids`: 「명목으로 16,000,000원」 을 도로명 주소로 읽지 않음 · 진짜 도로명 번호는 잡음.
③ `cg.a_no_new_values`: 법령 근거의 조 번호는 근거의 조 열쇠에서도 읽음 · 근거에 없는 다른 조 번호는 잡음.
④ 서류 칸 범죄사실: 날짜를 도구가 옮겨 보이고 원천 지명·기관은 「○○」 로 가림 · `cg.k2_copy` 는 보인 글 그대로 옮김도 잼.
⑤ 뼈대: 「피해자 공소외 N」 판결은 따로 「피해자」 인물을 두지 않음.
⑥ 재시도 안내: 지적 갈래별 고치는 법.
계약·골든·음성 대조 전수는 test-engineer 몫. 이름·지명은 모두 지어낸 것."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

from pmodel_casegen import casecheck as CC
from pmodel_casegen import cgreq as RQ
from pmodel_casegen import cgview as V
from pmodel_casegen import skeleton as SK

MARKS = {
    "offenses": ["사기"],
    "victim_kind": "individual",
    "victim_dead": False,
    "property": True,
    "max_years": 10,
    "sensitive": ["amount", "relation", "time_of_day", "age", "status"],
    "cast_names": ["남영순", "손해인", "백지우", "탁가람"],
    "cast_roles": ["피고인", "공소외 1", "담당 경찰관", "참고인"],
    "region_tokens": ["전라남도", "영광군"],
    "source_names": [],
    "source_tokens": ["서초구"],
    "source_places": ["서울", "서초구"],
    "fact_dates": ["2015-03-02"],
    "year_shift": 10,
    "fact_amounts": [1500000],
}


def _c(kind: str, frm: str, to: str) -> dict:
    return {
        "kind": kind,
        "what": "x",
        "from": frm,
        "to": to,
        "affects_conclusion": False,
        "why": "x",
    }


def _view(changes: tuple[dict, ...]) -> CC.CaseView:
    docs = (
        ("112 신고 접수", "2025. 3. 2. 영광군 소재 식당에서 신고가 접수되었습니다."),
        ("피의자신문조서", "남영순은 1,500,000원을 받았다고 진술하였다."),
        ("수사보고", "경찰관 백지우가 사실관계를 확인하였습니다."),
    )
    return CC.CaseView(docs, changes, ("신고 경위를 더함",), (), MARKS)


# ① 도구 몫 되풀이 — 바꿈이 아님
RESTATED = {
    "날짜 이동을 시각 칸으로": _c("time_of_day", "2015. 3. 2. 13:00", "2025. 3. 2. 13:00"),
    "ISO 날짜 이동": _c("time_of_day", "2015-03-02", "2025-03-02"),
    "익명 피해자를 가상 이름으로": _c("relation", "피해자 공소외 1", "손해인"),
    "괄호 속 신분 그대로 이름만": _c("relation", "공소외 1 (○○○○ 사장)", "손해인 (○○○○ 사장)"),
    "번호 붙은 피고인": _c("relation", "피고인 1", "남영순"),
    "관계 그대로 이름만": _c("relation", "남편인 피해자 공소외 1", "남편인 피해자 손해인"),
    "없던 참고인을 등장인물로": _c("relation", "없음", "참고인 탁가람"),
    "금액 표기만 바꿈": _c("amount", "약 150만원", "1,500,000원"),
    "같은 금액": _c("amount", "1,500,000원", "1,500,000원"),
    "장소를 정해 준 곳으로": _c("status", "서울 서초구", "전라남도 영광군 (일반 업종)"),
}
# 모델 몫 바꿈 — 그대로 결론 민감 칸 탈락
REAL = {
    "금액 값 바꿈": _c("amount", "1,500,000원", "1,700,000원"),
    "관계 바꿈": _c("relation", "공소외 1 (장인)", "손해인 (장모)"),
    "나이·성별 바꿈": _c("relation", "남, 18세", "손해인 (여, 19세)"),
    "시각 바꿈": _c("time_of_day", "2015. 3. 2. 13:00", "2025. 3. 2. 23:00"),
    "날짜 이동이 틀림": _c("time_of_day", "2015. 3. 2.", "2026. 3. 2."),
    "야간 표지 지움": _c("time_of_day", "야간 2015. 3. 2.", "2025. 3. 2."),
    "역할 바꿈": _c("relation", "피해자 공소외 1", "참고인 손해인"),
    "신분 덧붙임": _c("status", "공소외 1", "공무원 손해인"),
}


def test_restated_tool_changes_are_not_model_changes():
    for name, c in RESTATED.items():
        assert CC.restates_tool_change(c, MARKS), name
        hits = CC.k8_changes(_view((c,)))
        assert hits == [], (name, hits)


def test_real_model_changes_still_fail_sensitive():
    for name, c in REAL.items():
        assert not CC.restates_tool_change(c, MARKS), name
        hits = CC.k8_changes(_view((c,)))
        assert any("fact_change_sensitive" in h.detail for h in hits), (name, hits)


def test_narrative_never_counts_as_restatement():
    assert not CC.restates_tool_change(_c("narrative", "a", "a"), MARKS)


def test_undeclared_unshifted_source_date_still_caught():
    v = _view(())
    v = dataclasses.replace(
        v, documents=(*v.documents, ("진술", "피의자는 2015. 3. 2. 식당에 갔다고 하였다."))
    )
    assert any("undeclared_change" in h.detail for h in CC.k8_changes(v))


# ② 도로명 주소 — 금액 자릿수 쉼표
def test_road_number_vs_amount_comma():
    v = _view(())
    amt = dataclasses.replace(
        v, documents=(*v.documents, ("진술", "투자 명목으로 1,500,000원을 받았다."))
    )
    assert CC.k2_source_ids(amt) == []
    road = dataclasses.replace(v, documents=(*v.documents, ("진술", "은하수로 12, 2층 식당")))
    assert [h.check for h in CC.k2_source_ids(road)] == ["cg.k2_source_ids"]
    road2 = dataclasses.replace(v, documents=(*v.documents, ("진술", "별빛길 3-4 앞에서")))
    assert [h.check for h in CC.k2_source_ids(road2)] == ["cg.k2_source_ids"]


# ③ 풀이의 조 번호 — 법령 근거의 조 열쇠
def _q(rationale: str) -> CC.Question:
    return CC.Question(
        qid="Q1",
        form="apply_offense",
        question="남영순의 행위에 적용되는 죄명은?",
        options=("사기죄", "횡령죄", "배임죄", "공갈죄"),
        answer="1",
        evidence=(
            CC.Evidence(
                "law", "law:1", 0, 10, "사람을 기망하여 재물을 교부받은 자는", "형법|제347조"
            ),
        ),
        rationale=rationale,
    )


def test_rationale_article_from_evidence_key():
    v = _view(())
    assert CC.a_no_new_values(v, _q("형법 제347조에 따라 사기죄가 성립합니다.")) == []
    hits = CC.a_no_new_values(v, _q("형법 제355조에 따라 판단합니다."))
    assert hits and "제355조" in hits[0].detail


# ④ 서류 칸 범죄사실 — 날짜 옮김·지명 가림·옮김 상한
def _unit(facts: str, shift: int = 10, toks: tuple[str, ...] = ("서울", "서초구", "가온은행")):
    sk = SimpleNamespace(year_shift=shift, source_tokens=toks)
    return SimpleNamespace(facts=facts, sk=sk)


REGIONS = [("서울특별시", "서초구"), ("전라남도", "영광군")]


def test_shifted_and_shown_facts():
    u = _unit(
        "피고인은 2015. 3. 2. 서울 서초구에 있는 식당에서 2016년 2월 29일 가온은행 계좌로 공동명의로 받았다."
    )
    sh = V.shifted_facts(u)
    assert "2025. 3. 2." in sh and "2026년 2월 28일" in sh and "2015" not in sh
    shown = V.shown_facts(u, REGIONS)
    assert "서초구" not in shown and "가온은행" not in shown and "서울" not in shown
    assert "○○ ○○에 있는 식당" in shown and "2025. 3. 2." in shown
    assert V.shifted_facts(_unit("2015. 3. 2.", shift=0)) == "2015. 3. 2."


def test_copy_of_shown_facts_is_measured():
    facts = "피고인은 2015. 3. 2. 서울 서초구에 있는 식당에서 피해자에게 돈을 빌려주면 한 달 안에 갚겠다고 거짓말을 하였다."
    u = _unit(facts)
    shown = V.shown_facts(u, REGIONS)
    v = _view(())
    v = dataclasses.replace(v, documents=(*v.documents, ("진술", shown[:70])))
    hits_orig, n_orig = CC.k2_copy(v, facts, 30)
    hits_also, n_also = CC.k2_copy(v, facts, 30, (V.shifted_facts(u), shown))
    assert n_also >= 60 and hits_also and n_also > n_orig


# ⑤ 뼈대 — 「피해자 공소외 N」 이면 따로 「피해자」 없음
def test_roles_drop_phantom_victim():
    f = "피고인은 피해자 공소외 1(남, 8세)을 때렸다. 피해자는 다쳤다. 공소외 2가 보았다."
    assert SK.victim_aliases(f) == ["공소외 1"]
    assert "피해자" not in SK._roles(f) and "공소외 1" in SK._roles(f)
    assert "피해자" in SK._roles("피고인은 피해자를 때렸다.")
    assert SK.victim_aliases("피해자 공소외인에게 상해를 가하였다.") == ["공소외"]


def test_cast_marks_victim_role():
    sk = SimpleNamespace(cast=(("피고인", "남영순"), ("공소외 1", "손해인")))
    u = SimpleNamespace(sk=sk, facts="피고인은 피해자 공소외 1을 때렸다.")
    assert RQ._cast(u) == "- 피고인: 남영순\n- 공소외 1(피해자): 손해인"


# ⑥ 재시도 안내 — 지적 갈래별
def test_feedback_by_detail():
    rep = SimpleNamespace(
        failed=[
            {
                "check": "cg.k8_changes",
                "detail": "fact_change_sensitive — 결론 민감 칸 relation 을(를) 바꿈",
            },
            {"check": "cg.k8_changes", "detail": "undeclared_change — 날짜 ['2015.3.2']"},
            {"check": "cg.k8_changes", "detail": "facts_changed·additions 칸이 없음(필수)"},
        ]
    )
    fb = RQ.c1_feedback(None, rep, None)
    assert "facts_changed 에 적지 마십시오" in fb
    assert "원래 연도를 쓰지 말고" in fb
    assert "도구가 정한 이름·장소·날짜 이동은 빼고" in fb
