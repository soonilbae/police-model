# SPDX-License-Identifier: Apache-2.0
"""검사 판 cg-check-4 최소 자기 시험(원격 0) — 피해자 특정 꼴의 `cg.k6_leak` 조건부 면제(계약 질문 §24.4 (a) · D2-0617).

① 피해자 특정 꼴 · 보기 넷이 모두 기록에 그대로 나옴 → 정답 글이 기록에 있어도 통과(양성).
② 면제 조건이 깨지면(보기 하나가 기록 밖 · 보기 셋 · 같은 보기 겹침) → 그대로 탈락(음성).
③ 질문 속 노출은 피해자 특정 꼴도 그대로 탈락 · 다른 꼴은 보기가 모두 기록에 있어도 그대로 탈락(음성).
④ 보기 포함 관계는 글자 포함 그대로(바꾸지 않음).
⑤ 재시도 안내가 피해자 특정 꼴 갈래를 고름.
계약·골든·음성 대조 전수는 test-engineer 몫. 이름·기관은 모두 지어낸 것."""

from __future__ import annotations

from types import SimpleNamespace

from pmodel_casegen import casecheck as CC
from pmodel_casegen import cgreq as RQ

DOCS = (
    ("고소장", "고소인 한빛운수 주식회사는 피고인 남영순의 업무방해를 고소합니다."),
    (
        "참고인진술조서",
        "참고인 탁가람은 한빛운수 노동조합 조합원이며 서남지방노동위원회에 진정한 바 있다.",
    ),
    ("수사보고", "담당 경찰관 백지우가 한빛운수 주식회사의 운행 기록을 확인하였습니다."),
)
OPTS = ("한빛운수 주식회사", "한빛운수 노동조합", "서남지방노동위원회", "탁가람")


def _q(**kw) -> CC.Question:
    base = dict(
        qid="Q1",
        form="victim_identify",
        question="남영순의 업무방해로 운행 업무가 마비된 피해자는 누구인가?",
        options=OPTS,
        answer="1",
        evidence=(CC.Evidence("record", "고소장", 0, 10, "고소인 한빛운수 주식회사는"),),
        record_needed=True,
    )
    base.update(kw)
    return CC.Question(**base)


def _view(q: CC.Question) -> CC.CaseView:
    return CC.CaseView(DOCS, (), (), (q,), {"offenses": ["업무방해"]})


def _k6(q: CC.Question) -> list[str]:
    return [h.detail for h in CC.k6_leak(_view(q), q)]


def test_check_rule_bumped():
    # 뒤 회차가 올림(cg-check-5 — 문항 단계 집중 고침)
    assert int(CC.CHECK_RULE.rsplit("-", 1)[1]) >= 4
    assert frozenset({"victim_identify"}) == CC.RECORD_CHOICE_FORMS


def test_victim_all_options_in_record_exempt():
    q = _q()
    assert CC.options_all_in_record(q, _view(q).record)
    assert _k6(q) == []


def test_victim_option_outside_record_fails():
    # 보기 하나(「한빛운수 소속 기사」)가 기록 밖 → 면제 없음 → 정답 글이 기록에 있으니 그대로 탈락
    q = _q(
        options=(
            "한빛운수 주식회사",
            "한빛운수 노동조합",
            "서남지방노동위원회",
            "한빛운수 소속 기사",
        )
    )
    assert not CC.options_all_in_record(q, _view(q).record)
    d = _k6(q)
    assert len(d) == 1 and d[0].startswith("피해자 특정 꼴")


def test_victim_three_options_or_duplicate_fails():
    for opts in (OPTS[:3], (OPTS[0], OPTS[0], OPTS[1], OPTS[2])):
        q = _q(options=opts)
        assert not CC.options_all_in_record(q, _view(q).record)
        assert _k6(q), opts


def test_victim_answer_not_in_record_unaffected():
    # 정답이 기록에 없으면 면제 조건과 상관없이 k6 기록 노출은 없음(이 회차가 새 탈락을 만들지 않음)
    q = _q(options=("동남철도 주식회사", "한빛운수 노동조합", "서남지방노동위원회", "모름"))
    assert _k6(q) == []


def test_victim_question_leak_still_fails():
    q = _q(question="피해자 한빛운수 주식회사의 업무가 마비된 경위로 옳은 것은?")
    assert "정답 글이 질문에 그대로 있음" in _k6(q)


def test_other_form_not_exempt():
    q = _q(form="claim_judgment")
    assert _k6(q) == ["정답 글이 기록에 그대로 있음"]


def test_options_inclusion_word_level():
    """cg-check-5(D2-0617 조율자 선택의 재실행 뒤 갈래): 보기 포함은 어절 단위 — 앞이 한글로 붙은 「과실치상죄」 ⊂ 「업무상과실치상죄」 는 포함이 아님(이 판 전에는 글자 포함으로 탈락)."""
    q = _q(options=("업무방해죄", "업무상과실치상죄", "과실치상죄", "공무집행방해죄"))
    assert not any("포함됨" in h.detail for h in CC.options_check(q))


def test_feedback_victim_branch():
    rep = SimpleNamespace(
        failed=[
            {
                "check": "cg.k6_leak",
                "detail": "피해자 특정 꼴 — 정답 글이 기록에 그대로 있는데 보기 넷이 모두 기록에 나오지 않음",
            }
        ]
    )
    assert "기록에 나오는 인물·기관 이름 그대로" in RQ.c1_feedback(None, rep, None)
    rep2 = SimpleNamespace(
        failed=[{"check": "cg.k6_leak", "detail": "정답 글이 기록에 그대로 있음"}]
    )
    # cg-check-5 — 「정답 글이 기록에 그대로」 갈래 안내
    assert "바꿔 쓰십시오" in RQ.c1_feedback(None, rep2, None)
