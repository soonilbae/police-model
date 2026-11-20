# SPDX-License-Identifier: Apache-2.0
"""꼴 목록 `cg-forms-1`(닫힌 목록 — docs/tools/casegen.md §6.2, 시범 19꼴 ㉡ 시범 조사 §3.3). 정본은 이 데이터 모듈(표준 라이브러리만).

꼴마다:
- `record_needed` — 기록이 있어야 풀림(정답 근거에 기록 문장 ≥ 1 이어야 함 — cg.record_needed)
- `answer_kind` ∈ {choice, short, set, date, amount}
- `answer_fixed_by` ∈ {skeleton, judgment} 〔GA23〕 — skeleton = 정답을 코드가 뼈대에서 계산(레코드 지을 때 cg.answer_from_skeleton 이 대조),
  judgment = 모델이 쓰고 판정 칸만 확인(지시학습에만 — 강화학습 대상 아님)
- `lookup` — 「기록 한 줄 찾기」 꼴(사건당 ≤ 1)
- `needs` — 뼈대 재료 조건(없으면 그 사건에 배정하지 않음 — §4.2)

계약 표에 고정 갈래가 적히지 않은 두 꼴(죄수·금액의 뜻)은 이 판에서 정함(설계 범위 안의 결정 — 구현 회차 CG1): 죄수 = skeleton(「법령의 적용」의 경합 표지로 계산),
금액의 뜻 = judgment(어느 금액이 피해금액인지는 서술 판단).
"""

from __future__ import annotations

FORMS_VERSION = "cg-forms-1"
ANSWER_KINDS = ("choice", "short", "set", "date", "amount")
FIXED_BY = ("skeleton", "judgment")

#: 꼴 id → 표지. 순서 = 배정 순환의 바탕 순서(sha256 순위가 덮음)
FORMS: dict[str, dict[str, object]] = {
    "apply_offense": {
        "label": "법 적용 — 죄명 고르기",
        "record_needed": False,
        "answer_kind": "choice",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["offense"],
    },
    "apply_article": {
        "label": "법 적용 — 처벌 조문 고르기",
        "record_needed": False,
        "answer_kind": "set",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["current_article"],
    },
    "prosecution": {
        "label": "소추조건(반의사불벌·친고)",
        "record_needed": False,
        "answer_kind": "choice",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["prosecution"],
    },
    "arrest": {
        "label": "체포 요건(긴급체포 — 법정형 장기)",
        "record_needed": False,
        "answer_kind": "choice",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["max_years"],
    },
    "repeat_date": {
        "label": "누범 날짜 계산",
        "record_needed": True,
        "answer_kind": "date",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["repeat"],
    },
    "concurrence": {
        "label": "죄수(상상적·실체적 경합)",
        "record_needed": False,
        "answer_kind": "choice",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["concurrence"],
    },
    "element_fact": {
        "label": "구성요건 요소 ↔ 기록 사실",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["offense"],
    },
    "evidence_eval": {
        "label": "증거 평가",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["offense"],
    },
    "amount_calc": {
        "label": "금액 계산",
        "record_needed": True,
        "answer_kind": "amount",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["amount_total"],
    },
    "amount_meaning": {
        "label": "금액의 뜻(피해금액과 다른 금액 가리기)",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["amount_two", "property"],
    },
    "claim_judgment": {
        "label": "주장에 대한 판단",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["judge_section"],
    },
    "confiscation": {
        "label": "몰수·추징 근거 조문",
        "record_needed": False,
        "answer_kind": "set",
        "answer_fixed_by": "skeleton",
        "lookup": False,
        "needs": ["confiscation"],
    },
    "confession": {
        "label": "자백 감면 특례",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["confession"],
    },
    "victim_identify": {
        "label": "피해자 특정",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["victim"],
    },
    "attempt": {
        "label": "미수",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["attempt"],
    },
    "co_principal": {
        "label": "공동정범",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["co_principal"],
    },
    "causation": {
        "label": "인과·결과 귀속",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["result_offense"],
    },
    "post_accident": {
        "label": "사고 후 조치 의무",
        "record_needed": True,
        "answer_kind": "choice",
        "answer_fixed_by": "judgment",
        "lookup": False,
        "needs": ["accident"],
    },
    "amount_lookup": {
        "label": "금액 찾기(기록 찾기)",
        "record_needed": True,
        "answer_kind": "amount",
        "answer_fixed_by": "skeleton",
        "lookup": True,
        "needs": ["amount_one"],
    },
}
FORM_IDS = tuple(FORMS)
#: 법정형·소추조건·구성요건을 묻는 꼴 — 그 조문이 구법(old_law)·개정 뒤(revised_since)면 배정하지 않음(§5.4)
LAW_TIME_FORMS = ("prosecution", "arrest", "apply_article", "apply_offense")


def is_record_needed(form: str) -> bool:
    return bool(FORMS[form]["record_needed"])


def fixed_by(form: str) -> str:
    return str(FORMS[form]["answer_fixed_by"])


def answer_kind(form: str) -> str:
    return str(FORMS[form]["answer_kind"])


def needed_records(n: int) -> int:
    """사건 문항 수 n 가운데 기록 근거 문항 하한 = 올림(n × min / of)(설정 record_evidence_min — 기본 3 중 2, 〔GA15〕)."""
    return needed_of(n, 2, 3)


def needed_of(n: int, mn: int, of: int) -> int:
    return -(-n * mn // of)


__all__ = [
    "ANSWER_KINDS",
    "FIXED_BY",
    "FORMS",
    "FORMS_VERSION",
    "FORM_IDS",
    "LAW_TIME_FORMS",
    "answer_kind",
    "fixed_by",
    "is_record_needed",
    "needed_of",
    "needed_records",
]
