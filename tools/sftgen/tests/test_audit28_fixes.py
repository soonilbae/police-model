# SPDX-License-Identifier: Apache-2.0
"""묶음 1.2 — 대량 시범 감사(D2-0539) 결함 꼴 고침의 최소 자기 시험. 합성 글만(감사 원문을 옮기지 않음), 산출물·네트워크 없음.

① 절차 순서 꼴 배정: 순서 표지 없는 병렬 목록은 자리 없음, 순서 표지(앞 머리·원소 머리·못 박는 말)가 있으면 자리
② 잘린 조각: 목록이 열린 조각 끝까지 가면(뒤 조각이 다음 번호로 이어짐) 자리 없음 · 문장 중간 끊김 · 문서/조 끝은 닫힘 ·
   정의·규칙 문장이 본문을 「다음 각 호」로 밖에 둠 · 번호 목록 원소에 다음 항목이 붙음
③ 1차 검사: 사례 적용 질문의 구체 상황 · 꾸민 순서 틀 · 순서 열거 넘침 · 근거 뒤 단서 빠짐
④ 판정 점검표·skill·규칙 파일 지문
각 규칙은 음성 대조(규칙이 걸리면 안 되는 글)를 같이 둔다.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

import pytest
from pmodel_sftgen import core as C
from pmodel_sftgen import formfit as FF
from pmodel_sftgen import packdata as PK
from pmodel_sftgen import sgchk as S
from pmodel_sftgen import sgreq as RQ
from pmodel_sftgen import sgtypes as T
from pmodel_sftgen.params import SftgenParams

PACK = Path(__file__).resolve().parents[1] / "pack"


def _row(
    text: str, *, n: int = 2, start: int = 100, boundary: str = "paragraph", doc: str = "md:x/a.pdf"
):
    return {
        "id": f"{doc}#kdeadbeef-{n:05d}",
        "text": text,
        "source": "police_manual",
        "metadata": {
            "src": {},
            "chunk": {
                "rule": "chunk-1",
                "rule_digest": "deadbeef",
                "doc_id": doc,
                "n": n,
                "start": start,
                "end": start + len(text),
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "chars": len(text),
                "boundary": boundary,
                "short": False,
                "pilot": {"stratum": "manual", "split": "opt"},
            },
        },
    }


def _steps(text: str) -> list[C.Core]:
    return [
        c
        for b in C.list_blocks(text)
        if (c := C._list_core("procedure_order", "steps", text, b, 3))
    ]


def _slots(
    text: str, form: str, next_first: str | None = "끝.", **row
) -> tuple[list[T.SlotUnit], Counter]:
    p = SftgenParams(forms={"manual": [form]}, max_items_per_chunk=6)
    ch = T.make_chunk(_row(text, **row), None)
    uf: Counter = Counter()
    return T.chunk_slots(p, ch, None, uf, FF.Edges(None, next_first)), uf


PARALLEL = (
    "### 장비 사용 요건\n\n경찰관은 다음 각 호의 어느 하나에 해당하는 경우 장비를 쓸 수 있다.\n\n"
    "1. 현행범을 체포하는 경우\n\n2. 도주를 막아야 하는 경우\n\n3. 자해를 막아야 하는 경우\n\n끝 문단이다.\n"
)
ORDERED = (
    "### 분실물 접수\n\n분실물을 받은 경찰관은 다음 순서에 따라 처리한다.\n\n"
    "1. 습득 장소를 적는다.\n\n2. 물건을 봉인한다.\n\n3. 보관 대장에 올린다.\n\n끝 문단이다.\n"
)


# ───────────────────────────── ① 절차 순서 꼴 배정 ─────────────────────────────


def test_parallel_list_gets_no_procedure_slot_but_ordered_list_does():
    slots, uf = _slots(PARALLEL, "procedure_order")
    assert slots == [] and uf == {"procedure_order:parallel_list": 1}
    # 음성 대조 — 앞 머리에 「순서에 따라」가 있으면 자리
    slots, uf = _slots(ORDERED, "procedure_order")
    assert len(slots) == 1 and not uf


def test_element_markers_and_strong_lead_make_order():
    els = "1. 먼저 현장을 통제한다.\n\n2. 다음으로 부상자를 옮긴다.\n\n3. 마지막으로 보고한다.\n"
    ok, why = FF.order_evidence("### 조치 사항\n\n" + els, _steps("### 조치 사항\n\n" + els)[0])
    assert (
        ok and why.get("element_order") == 3
    )  # 앞 머리가 병렬 말(사항)이어도 원소 머리 표지가 순서
    t = "시험은 다음 각 호의 구분에 따라 순차적으로 실시한다.\n\n1. 서류 심사\n\n2. 필기 시험\n\n3. 면접 시험\n"
    ok, why = FF.order_evidence(t, _steps(t)[0])
    assert ok and "lead_order_strong" in why
    t = "처리 절차에서 다음 각 호의 어느 하나에 해당하면 예외로 한다.\n\n1. 서면 신청\n\n2. 구두 신청\n\n3. 전자 신청\n"
    assert (
        FF.order_evidence(t, _steps(t)[0])[0] is False
    )  # 「절차」가 있어도 병렬 말(어느 하나·경우)이면 순서 아님


# ───────────────────────────── ② 잘린 조각 ─────────────────────────────

CUT_LIST = (
    "### 보호처분의 종류\n\n판사는 다음 각 호의 어느 하나에 해당하는 처분을 하여야 한다.\n\n"
    "1. 보호자에게 감호 위탁\n\n2. 수강명령\n\n3. 사회봉사명령\n\n"
)


def test_list_running_into_open_chunk_end_is_dropped():
    slots, uf = _slots(CUT_LIST, "requirement_list", next_first="4. 단기 보호관찰")
    assert slots == [] and uf == {"requirement_list:list_cut_tail": 1}
    # 뒤 조각을 모르면 이어진다고 봄(보수적)
    assert FF.tail_cut(CUT_LIST, _row(CUT_LIST), FF.Edges(None, None)) == "list"
    # 음성 대조 — 뒤 조각이 새 목록(1.)·머리로 시작하거나, 문서 끝·조 끝에서 자른 조각이면 닫힘
    assert FF.tail_cut(CUT_LIST, _row(CUT_LIST), FF.Edges(None, "1. 다른 목록")) is None
    assert FF.tail_cut(CUT_LIST, _row(CUT_LIST), FF.Edges(None, "## 제33조(다음 조)")) is None
    assert FF.tail_cut(CUT_LIST, _row(CUT_LIST, boundary="doc"), FF.Edges(None, None)) is None
    assert FF.tail_cut(CUT_LIST, _row(CUT_LIST, boundary="article"), FF.Edges(None, None)) is None
    slots, uf = _slots(CUT_LIST, "requirement_list", next_first="### 다른 절")
    assert len(slots) == 1 and not uf


def test_sentence_cut_and_noun_style_line():
    body = "가. 첫 문장이다.\n\n이 제도는 플랫폼 규제를 그 취지\n\n"
    assert (
        FF.tail_cut(
            "머리글이다.\n\n" + "이 법률은 플랫폼 규제를 그 취지로\n\n",
            _row("x"),
            FF.Edges(None, "하고 있다."),
        )
        == "sentence"
    )
    # 조각기가 문단 안에서 자른 조각(boundary sentence)은 문장 끝 글자가 아니면 끊김
    assert FF.tail_cut(body, _row(body, boundary="sentence"), FF.Edges(None, None)) == "sentence"
    # 음성 대조 — 명사로 끝나는 개조식 줄·글머리표 줄·끝의 머리 줄은 끊김이 아님
    assert (
        FF.tail_cut("가해자와 피해자 분리 조치\n\n", _row("x"), FF.Edges(None, "피해자 귀가 조치"))
        is None
    )
    assert FF.tail_cut("- 결재 뒤 영장 신청\n\n", _row("x"), FF.Edges(None, "그 뒤에")) is None
    assert (
        FF.tail_cut("문장이 끝났다.\n\n### 다음 절 제목\n\n", _row("x"), FF.Edges(None, "본문"))
        is None
    )


def test_explanatory_on_cut_chunk_is_dropped_and_head_continuation():
    text = (
        "## 운영 요령\n\n"
        + "이 제도는 현장 대응을 돕는다. " * 30
        + "\n\n다음 각 호의 사항을 지켜야 한다.\n\n1. 첫째 사항\n\n"
    )
    slots, uf = _slots(text, "explanatory", next_first="2. 둘째 사항")
    assert slots == [] and uf == {"explanatory:span_cut_tail": 1}
    head = "② 둘째 항은 이렇다.\n\n" + "이 제도는 현장 대응을 돕는다. " * 30 + "\n"
    assert FF.head_open(head, _row(head), FF.Edges("① 첫째 항은 이렇다.", "끝."))
    # 음성 대조 — 문서 처음 조각이거나 앞 조각이 목록으로 끝나지 않으면 열린 처음이 아님
    assert not FF.head_open(head, _row(head, start=0), FF.Edges(None, None))
    assert not FF.head_open(head, _row(head), FF.Edges("앞 문단은 문장으로 끝났다.", None))


def test_definition_and_rule_with_body_outside_are_dropped():
    text = "## 제2조(정의)\n\n1. “가상물품”이란 다음 각 목의 어느 하나에 해당하는 것을 말한다.\n\n가. 첫째 것\n\n끝 문단이다.\n"
    cores = C.find_terms(text)
    assert cores and FF.unfit(text, _row(text), "definition", cores[0]) == "dangling_body"
    # 음성 대조 — 본문이 문장 안에 있는 정의는 그대로
    ok = "## 제2조(정의)\n\n1. “가상물품”이란 화면 안에서만 쓰이는 물건을 말한다.\n"
    assert FF.unfit(ok, _row(ok), "definition", C.find_terms(ok)[0]) is None


def test_glued_list_items_are_dropped():
    text = "다음 각 호의 어느 하나에 해당하는 사건은 지휘를 받아야 한다.\n\n1. 입건 지휘를 받은 사건\n\n2. 폭력 사건으로 입건한 사건 3. 이의 제기가 있는 사건\n\n끝.\n"
    core = C.find_sets(text)[0]
    assert len(core.elements) == 2 and FF.glued_items(core) == [2]
    assert FF.unfit(text, _row(text, boundary="doc"), "requirement_list", core) == "list_glued"
    ok = "다음 각 호의 사건은 지휘를 받는다.\n\n1. 입건 지휘를 받은 사건\n\n2. 1980. 5. 18. 무렵 일어난 사건\n\n끝.\n"
    assert (
        FF.glued_items(C.find_sets(ok)[0]) == []
    )  # 음성 대조 — 원소 안 날짜 숫자는 붙은 항목이 아님


# ───────────────────────────── ③ 1차 검사 재료 ─────────────────────────────


@pytest.mark.parametrize(
    ("q", "want"),
    [
        ("특정 시설 보호 제도는 어떤 대상자를 위해 마련된 것입니까?", False),  # 상황 없음
        ("관리자가 표지판을 설치할 때 지켜야 하는 기준은 무엇입니까?", False),  # 일반 조건(ㄹ 받침)
        (
            "야간 근무가 많은 상황에서 공백을 초래한 원인은 무엇입니까?",
            False,
        ),  # 묻는 말이 원인 — 설명 질문
        (
            "경찰관 갑은 순찰 중 쓰러진 사람을 발견했습니다. 갑은 어떤 조치를 해야 합니까?",
            True,
        ),  # 서술문
        (
            "위탁 교육생이 외부 장학금을 받은 경우, 학자금은 어떻게 처리합니까?",
            True,
        ),  # 사실 조건(ㄴ 받침)
        ("청사가 도로에서 잘 보이지 않는 곳에 있을 때 무엇을 설치해야 합니까?", True),  # 있을 때
        ("재정 보증에 가입하지 않은 채 출납 업무를 할 수 있습니까?", True),  # 않은 채
        (
            "원고가 점유를 되찾으려 한 행위가 자력 탈환에 해당하는지 판단하십시오.",
            True,
        ),  # 들어맞는지 묻는 꼴
    ],
)
def test_situation_in(q, want):
    assert FF.situation_in(q)[0] is want, FF.situation_in(q)


def test_invented_order_and_ordinal_overcount():
    t = "### 구조 요건\n\n① 사방이 막힌 구조로 설치\n\n② 자동 개폐 방식으로 설치\n\n③ 비상구 설치\n"
    core = [c for b in C.list_blocks(t) if (c := C._list_core("requirement_list", "set", t, b, 2))][
        0
    ]
    assert FF.invented_order("호송 차고 구조 설치의 단계별 요건은 무엇입니까?", t, core) == [
        "단계별"
    ]
    assert FF.invented_order("호송 차고 구조 설치 요건은 무엇입니까?", t, core) == []
    t2 = t.replace(
        "구조 요건", "설치 절차"
    )  # 음성 대조 — 원문 머리에 「절차」가 있으면 순서 틀은 원문에 있는 것
    core2 = [
        c for b in C.list_blocks(t2) if (c := C._list_core("requirement_list", "set", t2, b, 2))
    ][0]
    assert FF.invented_order("설치 절차를 단계별로 설명하십시오.", t2, core2) == []
    assert FF.ordinal_overcount("첫째, 가. 둘째, 나. 셋째, 다. 넷째, 라.", core) == {
        "said": 4,
        "elements": 3,
    }
    assert FF.ordinal_overcount("첫째, 가. 둘째, 나. 셋째, 다.", core) is None


def test_proviso_after_evidence():
    src = "기관장은 매년 점검하여야 한다. 다만, 재난이 난 경우에는 점검을 미룰 수 있다.\n"
    end = src.index(". 다만")
    quote = src[:end]
    assert (
        FF.proviso_dropped(src, end, "기관장은 매년 점검하여야 합니다.", quote)
        == "재난이 난 경우에는 점검을 미룰 수 있다"
    )
    # 음성 대조 — 단서를 풀어 담았거나, 규범 단서가 아닌 말 잇기 「다만」이면 걸리지 않음
    assert (
        FF.proviso_dropped(
            src, end, "기관장은 매년 점검해야 하며 재난이 난 때에는 점검을 미룰 수 있습니다.", quote
        )
        is None
    )
    talk = "이 제도는 효과가 컸다. 다만, 몇 가지 고려할 부분이 있다.\n"
    assert (
        FF.proviso_dropped(talk, talk.index(". 다만"), "효과가 컸습니다.", "이 제도는 효과가 컸다")
        is None
    )


def test_c1_checks_wired_on_slot_units():
    p = SftgenParams()
    text = (
        "### 현장 조치\n\n출동한 경찰관은 사고 현장의 출입을 통제하여야 한다. 다만, 소방이 먼저 온 경우에는 지원만 한다.\n\n"
        + "이어서 설명하는 문장이다. " * 20
    )
    ch = T.make_chunk(_row(text, boundary="doc"), None)
    rule = [c for c in C.find_rules(text, law_name=None, regulation=False, terms=("이상",))][0]
    su = T.SlotUnit("s1", ch, "situation_to_rule", rule, "officer", "0")
    env = type("E", (), {"keys": set(), "near": None, "law_names": set()})()
    bad = S.check_question("sg.q_situation", su, "현장 조치 제도는 왜 생겼습니까?", env=env, p=p)
    good = S.check_question(
        "sg.q_situation",
        su,
        "경찰관 갑은 불이 난 건물에 먼저 도착했습니다. 갑은 무엇을 해야 합니까?",
        env=env,
        p=p,
    )
    assert bad.passed is False and good.passed is True
    expl = T.SlotUnit(
        "s2",
        ch,
        "explanatory",
        C.Core("explanatory", "none", 0, len(text), ((0, len(text)),)),
        "officer",
        "0",
    )
    assert (
        S.check_question("sg.q_situation", expl, "왜입니까?", env=env, p=p).passed is None
    )  # 사례 적용 꼴만
    ev = {"evidence": [{"quote": "출동한 경찰관은 사고 현장의 출입을 통제하여야 한다"}]}
    fc = S.check_answer(
        "sg.a_fact_consistency",
        expl,
        "현장 조치에서 출동한 경찰관은 사고 현장의 출입을 통제하여야 합니다.",
        question="q",
        fields=ev,
        env=env,
        p=p,
    )
    assert fc.passed is False and "proviso_after_evidence" in fc.detail


# ───────────────────────────── ④ 판정·skill·규칙 파일 ─────────────────────────────


def test_judge_checklist_has_new_items_and_question_side_form_reason():
    ck = PK.pack().checklist("checklists/judge.yaml")
    ids = [it["id"] for it in ck["items"]]
    assert {"no_addition", "form_kept", "scope_kept"} <= set(ids) and len(ids) == 13
    assert all(it["fail_if_false"] for it in ck["items"])
    assert "form_mismatch" in RQ.QUESTION_SIDE_REASONS
    base = (PACK / "skills/sj-base/SKILL.md").read_text(encoding="utf-8")
    for needle in (
        "form_kept→form_mismatch",
        "scope_kept→overclaimed_scope",
        "no_addition→added_content",
        "열세 항목",
    ):
        assert needle in base
    a = (PACK / "skills/sg-a/SKILL.md").read_text(encoding="utf-8")
    for needle in ("「제2조」", "작은따옴표", "소제목을 출처처럼", "전부라고 말하지 않습니다"):
        assert needle in a


def test_rules_file_fingerprint_is_pinned():
    raw = FF.RULES_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == FF.RULES_SHA256, (
        "form_rules.yaml 을 고쳤으면 formfit.RULES_SHA256 도 고친다"
    )
    assert FF.rules().version == "sg-fit-1"
