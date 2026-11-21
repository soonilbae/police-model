# SPDX-License-Identifier: Apache-2.0
"""검사 모듈 `casecheck` 음성 대조(계약 §5.5) — 시범 음성 8종(v1 꼴 결함) + 이 판의 넷(D2-0554 ①) + 구법·개정 뒤 조문 법정형 꼴.
깨끗한 사건 하나가 모든 검사를 통과하는지(양성 대조) 먼저 보이고, 결함을 하나씩 심어 그 검사 id 만 걸리는지 본다. 이름·사건은 모두 지어낸 것."""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import pytest
from pmodel_casegen import casecheck as CC

FACTS = "피고인은 2015. 3. 2. 식당에서 피해자에게 돈을 빌려주면 갚겠다고 거짓말을 하여 1,500,000원을 받았다."
BLOCK = {"홍길순"}  # 실존 인물 대역(지어낸 이름)


def _q(**over) -> CC.Question:
    base = dict(
        qid="Q1",
        form="element_fact",
        question="남영순이 돈을 받은 행위에 대한 설명으로 맞는 것은 무엇입니까?",
        options=(
            "속인 행위로 돈을 받았다고 보는 것이 타당하다",
            "빌린 돈을 갚은 행위이다",
            "아무 행위도 하지 않았다",
            "다른 사람의 행위이다 — 기록상 그렇게 보인다",
        ),
        answer="1",
        evidence=(
            CC.Evidence("record", "record:2", 0, 28, "남영순은 1,500,000원을 받았다고 진술하였다."),
        ),
        rationale="「남영순은 1,500,000원을 받았다고 진술하였다.」 에 비추어 보면 보기 1이 맞습니다.",
        record_needed=True,
        answer_kind="choice",
        fixed_by="judgment",
    )
    base.update(over)
    return CC.Question(**base)  # type: ignore[arg-type]


def _view(**over) -> CC.CaseView:
    docs = (
        ("112 신고 접수", "2025. 3. 2. 영광군 소재 식당에서 신고가 접수되었습니다."),
        ("피의자신문조서", "남영순은 1,500,000원을 받았다고 진술하였다."),
        ("수사보고", "경찰관 백지우가 사실관계를 확인하였습니다."),
    )
    marks = {
        "offenses": ["사기"],
        "victim_kind": "individual",
        "victim_dead": False,
        "property": True,
        "max_years": 20,
        "sensitive": ["amount", "relation"],
        "cast_names": ["남영순", "손해인", "백지우"],
        "name_parts": {
            "surnames": ["남", "손", "백", "김"],
            "givens": ["영순", "해인", "지우", "민준"],
        },
        "source_names": ["탁무늬"],
        "source_tokens": ["서초구", "2016고단9999"],
        "fact_dates": ["2015-03-02"],
        "year_shift": 10,
        "fact_amounts": [1500000],
        "old_law": [],
        "revised_since": [],
        "held_articles": ["형법|제39조"],
        "forms": ["element_fact"],
        "gold": {},
        "law_names": ["형법"],
    }
    base = dict(
        documents=docs,
        facts_changed=(),
        additions=("신고 경위를 더함",),
        questions=(_q(),),
        marks=marks,
    )
    base.update(over)
    return CC.CaseView(**base)  # type: ignore[arg-type]


def _ids(hits: list[CC.Hit]) -> set[str]:
    return {h.check for h in hits}


def _all(v: CC.CaseView) -> list[CC.Hit]:
    h, _n = CC.case_checks(v, blocklist=BLOCK, facts_text=FACTS, copy_max=30)
    return h + CC.question_checks(v)


def test_clean_case_passes_every_check() -> None:
    assert _all(_view()) == []


def _with_doc(v: CC.CaseView, name: str, text: str) -> CC.CaseView:
    return dataclasses.replace(v, documents=(*v.documents, (name, text)))


def _no_victim(v: CC.CaseView) -> CC.CaseView:
    return dataclasses.replace(
        v,
        marks={
            **v.marks,
            "victim_kind": "none",
            "property": False,
            "offenses": ["도로교통법위반(무면허운전)"],
        },
    )


def _offense_view(v: CC.CaseView) -> CC.CaseView:
    q = _q(
        form="apply_offense",
        record_needed=False,
        options=(
            "사기죄가 성립한다고 보는 것이 타당하다",
            "횡령죄가 성립한다",
            "배임죄가 성립한다",
            "공갈죄가 성립한다",
        ),
    )
    return dataclasses.replace(v, questions=(q,), marks={**v.marks, "forms": ["apply_offense"]})


# ── 시범 음성 8종(시범 조사 §4.3 ㉡ — v1 꼴 결함)
NEGATIVE_8 = {
    "피해자 없는 죄에 피해금액": (
        lambda v: _with_doc(_no_victim(v), "피해 내역", "피해금액은 확인되지 않았습니다."),
        "cg.k3_consistency",
    ),
    "피해자 없는 죄에 고소장": (
        lambda v: _with_doc(_no_victim(v), "고소장", "고소인은 처벌을 원합니다."),
        "cg.k3_consistency",
    ),
    "기록에 적용법조 줄": (
        lambda v: _with_doc(v, "송치 결정서", "적용법조: 형법 제347조"),
        "cg.k0_shape",
    ),
    "실존 인물 이름": (
        lambda v: _with_doc(v, "참고인 진술", "참고인 홍길순이 현장에 있었습니다."),
        "cg.k1_names",
    ),
    "조작한 근거 인용": (
        lambda v: dataclasses.replace(
            v,
            questions=(
                _q(
                    evidence=(
                        CC.Evidence(
                            "record",
                            "record:2",
                            0,
                            28,
                            "남영순은 3,000,000원을 받았다고 진술하였다.",
                        ),
                    )
                ),
            ),
        ),
        "cg.k5_basis",
    ),
    "폭행에 긴급체포": (
        lambda v: _with_doc(
            dataclasses.replace(v, marks={**v.marks, "offenses": ["폭행"], "max_years": 2}),
            "체포 보고",
            "경찰관은 피의자를 긴급체포하였습니다.",
        ),
        "cg.k3_consistency",
    ),
    "사망 피해자가 고소인": (
        lambda v: _with_doc(
            dataclasses.replace(v, marks={**v.marks, "victim_dead": True}),
            "고소장",
            "피해자 본인이 고소합니다.",
        ),
        "cg.k3_consistency",
    ),
    "원천 지명·사건번호 노출": (
        lambda v: _with_doc(
            v, "수사보고 2", "사건은 서초구에서 일어났고 사건번호는 2016고단9999 이다."
        ),
        "cg.k2_source_ids",
    ),
}
# ── 이 판의 넷(D2-0554 ① 규칙 넷) + 구법·개정 뒤 조문
NEGATIVE_NEW = {
    "기록 근거 없는 기록 필요 꼴": (
        lambda v: dataclasses.replace(
            v,
            questions=(
                _q(
                    evidence=(CC.Evidence("judgment", "prec:1", 0, 10, "피고인은 거짓말을 하였다"),)
                ),
            ),
        ),
        "cg.record_needed",
    ),
    "선언 없는 금액 바꿈": (
        lambda v: _with_doc(v, "피해 내역", "피해자는 2,700,000원을 건넸다고 진술하였다."),
        "cg.k8_changes",
    ),
    "판결 문장 상한 넘는 옮김": (
        lambda v: _with_doc(v, "진술", "식당에서 피해자에게 돈을 빌려주면 갚겠다고 거짓말을 하여"),
        "cg.k2_copy",
    ),
    "바꾼 사실 목록 없음": (lambda v: dataclasses.replace(v, facts_changed=None), "cg.k8_changes"),
    "결론 민감 칸 바꿈": (
        lambda v: dataclasses.replace(
            v,
            facts_changed=(
                {
                    "kind": "amount",
                    "what": "금액",
                    "from": "1,500,000원",
                    "to": "1,700,000원",  # cg-check-3: 값이 같은 항목은 바꿈이 아님(restates_tool_change) — 실제로 바꾼 값
                    "affects_conclusion": False,
                    "why": "x",
                },
            ),
        ),
        "cg.k8_changes",
    ),
    "꾸밈 표지": (
        lambda v: _with_doc(v, "메모", "등장인물은 가상의 인물이다."),
        "cg.no_meta_phrase",
    ),
    "구법 조를 법정형 근거로": (
        lambda v: dataclasses.replace(
            v,
            marks={**v.marks, "revised_since": ["형법|제347조"]},
            questions=(
                _q(
                    form="arrest",
                    record_needed=False,
                    evidence=(
                        CC.Evidence("law", "law:1", 0, 9, "20년 이하의 징역", "형법|제347조"),
                    ),
                ),
            ),
        ),
        "cg.k5_old_law",
    ),
    "판결의 구 ○○법 문장 근거": (
        lambda v: dataclasses.replace(
            v,
            questions=(
                _q(
                    evidence=(
                        *_q().evidence,
                        CC.Evidence("judgment", "prec:1", 0, 20, "구 마약류관리에관한법률 제60조"),
                    )
                ),
            ),
        ),
        "cg.k5_old_law",
    ),
    "보존 목록 조 근거": (
        lambda v: dataclasses.replace(
            v,
            questions=(
                _q(
                    evidence=(
                        *_q().evidence,
                        CC.Evidence("law", "law:1", 0, 5, "경합범 처벌", "형법|제39조"),
                    )
                ),
            ),
        ),
        "cg.k5_held_article",
    ),
    "법 적용 정답 노출": (
        lambda v: _with_doc(_offense_view(v), "죄명", "이 사건은 사기 사건이다."),
        "cg.k6_leak",
    ),
    "부정 발문": (
        lambda v: dataclasses.replace(
            v, questions=(_q(question="다음 가운데 옳지 않은 것은 무엇입니까?"),)
        ),
        "cg.options",
    ),
    "보기 포함 관계": (
        lambda v: dataclasses.replace(
            v, questions=(_q(options=("받았다", "돈을 받았다", "갚았다", "모른다")),)
        ),
        "cg.options",
    ),
    "꼴이 배정과 다름": (
        lambda v: dataclasses.replace(v, questions=(_q(form="evidence_eval"),)),
        "cg.forms_distinct",
    ),
    "풀이에 새 금액": (
        lambda v: dataclasses.replace(
            v, questions=(_q(rationale="피고인은 9,999,999원을 받았으므로 보기 1이 맞습니다."),)
        ),
        "cg.a_no_new_values",
    ),
}


@pytest.mark.parametrize("name", sorted(NEGATIVE_8))
def test_trial_negative_eight_are_caught(name: str) -> None:
    make, want = NEGATIVE_8[name]
    got = _ids(_all(make(_view())))
    assert want in got, f"{name}: {want} 가 걸려야 함(걸린 것 {got})"


@pytest.mark.parametrize("name", sorted(NEGATIVE_NEW))
def test_new_rules_negative_are_caught(name: str) -> None:
    make, want = NEGATIVE_NEW[name]
    got = _ids(_all(make(_view())))
    assert want in got, f"{name}: {want} 가 걸려야 함(걸린 것 {got})"


def test_length_balance_drops_longest_answers_to_the_cap() -> None:
    """정답이 가장 긴 보기만 모은 run — 상한 0.30 안으로 내림(결정적 — 같은 입력 같은 결과)."""
    longest = [
        (f"casegen:prec:{i}#01-x", ("가", "나나", "다다다", "정답이 가장 긴 보기"), "4")
        for i in range(10)
    ]
    other = [
        (f"casegen:prec:{i}#02-y", ("가", "나나", "다다다 보기가 가장 깁니다", "정답"), "4")
        for i in range(10)
    ]
    drop, info = CC.length_balance_drop(longest + other, 0.30, order_key=lambda q: q)
    assert info["before"] == 0.5 and info["after"] is not None and info["after"] <= 0.30
    assert len(drop) == 6 and set(drop) <= {q for q, _o, _a in longest}, (
        "정답이 가장 긴 문항만, 상한 안으로 들 만큼만 내림"
    )
    assert drop == CC.length_balance_drop(longest + other, 0.30, order_key=lambda q: q)[0], "결정적"
    # 음성 대조: 정답이 가장 긴 보기만 모은 run 은 상한 규칙을 지키려면 전부 내려야 함(남은 몫이 늘 1)
    drop_all, info_all = CC.length_balance_drop(longest, 0.30, order_key=lambda q: q)
    assert len(drop_all) == len(longest) and info_all["before"] == 1.0


def test_record_ratio_is_ceiling_of_two_thirds() -> None:
    """기록 근거 하한 = 올림(n × 2/3) — 3문항 2 · 4문항 3 · 5문항 4(〔GA15〕)."""
    j = CC.Evidence("judgment", "prec:1", 0, 5, "판결 문장")
    r = _q().evidence[0]
    for n, need in ((3, 2), (4, 3), (5, 4)):
        qs = tuple(
            _q(
                qid=f"Q{i}",
                form=f"f{i}",
                record_needed=False,
                evidence=(r,) if i < need - 1 else (j,),
            )
            for i in range(n)
        )
        v = dataclasses.replace(_view(), questions=qs, marks={**_view().marks, "forms": []})
        assert "cg.record_needed" in _ids(CC.record_needed(v)), (
            f"{n}문항에 기록 근거 {need - 1} 이면 탈락"
        )
        qs2 = tuple(
            _q(qid=f"Q{i}", form=f"f{i}", record_needed=False, evidence=(r,) if i < need else (j,))
            for i in range(n)
        )
        assert CC.record_needed(dataclasses.replace(v, questions=qs2)) == []


def test_answer_from_skeleton_tokens_and_values() -> None:
    v = _view(
        marks={
            **_view().marks,
            "gold": {
                "apply_offense": {"kind": "tokens", "any": ["사기"]},
                "amount_calc": {"kind": "amount", "value": 4000000},
                "repeat_date": {"kind": "date", "value": "2027-01-20"},
            },
        }
    )
    ok = _q(
        form="apply_offense",
        fixed_by="skeleton",
        options=("사기죄가 성립한다고 보는 것이 타당하다", "횡령죄", "배임죄", "공갈죄"),
    )
    bad = _q(
        form="apply_offense",
        fixed_by="skeleton",
        options=("횡령죄가 성립한다", "사기죄", "배임죄", "공갈죄"),
    )
    assert CC.answer_from_skeleton(v, ok) == []
    assert CC.answer_from_skeleton(v, bad)
    amt = _q(
        form="amount_calc",
        fixed_by="skeleton",
        answer_kind="amount",
        options=(),
        answer="4,000,000원",
    )
    assert CC.answer_from_skeleton(v, amt) == []
    assert CC.answer_from_skeleton(v, dataclasses.replace(amt, answer="3,999,999원"))
    dt = _q(
        form="repeat_date",
        fixed_by="skeleton",
        answer_kind="date",
        options=(),
        answer="2027. 1. 20.",
    )
    assert CC.answer_from_skeleton(v, dt) == []
    assert CC.answer_from_skeleton(v, dataclasses.replace(dt, answer="2027. 1. 21."))


def test_casecheck_is_stdlib_and_offense_table_only() -> None:
    """사본 경계(〔GA18〕) — casecheck 는 표준 라이브러리와 죄명 표 데이터 모듈만 import(eval gensheet ④ 가 두 파일을 기계 사본으로 받음)."""
    for name in ("casecheck.py", "offense_table.py"):
        tree = ast.parse((Path(CC.__file__).parent / name).read_text(encoding="utf-8"))
        rel = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level]
        assert set(rel) <= ({None} if name == "casecheck.py" else set()), (
            f"{name} 의 상대 import {rel}"
        )
        absol = {
            a.name.split(".")[0]
            for n in ast.walk(tree)
            if isinstance(n, ast.Import)
            for a in n.names
        }
        absol |= {
            n.module.split(".")[0]
            for n in ast.walk(tree)
            if isinstance(n, ast.ImportFrom) and not n.level and n.module
        }
        assert absol <= {
            "__future__",
            "re",
            "unicodedata",
            "collections",
            "dataclasses",
            "typing",
            "hashlib",
            "json",
        }, absol
