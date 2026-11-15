# SPDX-License-Identifier: Apache-2.0
"""qagen 파라미터 — docs/tools/qagen.md §7 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ._vendor.pmodel_gen.params import (  # noqa: F401 — 옛 이름 다시 내보내기(시험·cli 호환)
    _RESERVED_REQUEST_FIELDS,
    _STRICT,
    ArtRef,
    GenModel,
    GenParamsBase,
    PairedSpec,
    Sampling,
)

STRATA = ("law", "admrule", "precedent", "manual", "textbook", "kci")
FORMS = (
    "span_question",
    "truefalse",
    "mcq4",
    "value_question",
    "list_question",
    "reverse_question",
    "application",
)
FACT_CHECKS = ("numbers", "polarity", "modality", "proviso")
#: 원천 갈래 → 생성을 연 자리(config synth.open_slots 의 이름). 판례는 경찰 소관 법령과 같은 줄(판결요지·판단 부분 — 조율자 확인 항목)
OPEN_SLOT_OF = {
    "law": "police_statute_qa",
    "admrule": "police_statute_qa",
    "precedent": "police_statute_qa",
    "manual": "domain_doc_qa",
    "textbook": "domain_doc_qa",
    "kci": "domain_doc_qa",
}
#: D2-0213 의 모델 생성 꼴 표(config qagen.forms 가 덮음 — 기본값은 이 표)
DEFAULT_FORMS: dict[str, list[str] | None] = {
    "law": ["truefalse", "value_question", "list_question"],
    "admrule": None,
    "precedent": ["span_question", "truefalse"],
    "manual": ["span_question", "truefalse", "mcq4", "value_question", "list_question"],
    "textbook": ["span_question", "truefalse", "mcq4", "list_question"],
    "kci": ["span_question", "truefalse"],
}
FormName = Literal[
    "span_question",
    "truefalse",
    "mcq4",
    "value_question",
    "list_question",
    "reverse_question",
    "application",
]


class QaRules(BaseModel):
    """config synth.qa_generation_rules 의 켜고 끄는 값 다섯(기본 모두 켬)."""

    model_config = _STRICT
    forbid_metadata_questions: bool = True
    self_contained_question: bool = True
    distractors_by_code: bool = True
    reject_swap_value_in_evidence: bool = True
    normalize_number_format: bool = True


class QagenParams(GenParamsBase):
    covered: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택(many) — derive 학습 산출(training_jsonl) 원천마다 하나. 같은 원천 문서의 조각 글에서 meta.qa.answer 가 나오는 구간을 덮음으로 표시. 없으면 덮음 입력 null"
        },
    )
    self_check_tool: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "생성 에이전트에 결정적 검사기 도구 check_question 을 줄지(Q2-162 — null 이면 거부)"
        },
    )
    forms: dict[str, list[FormName] | None] = Field(
        default_factory=lambda: dict(DEFAULT_FORMS),  # type: ignore[arg-type]
        json_schema_extra={
            "doc": "원천 갈래별 허용 꼴(config qagen.forms — 사람 결정 D2-0213 의 모델 생성 꼴). null 이거나 빠진 갈래의 조각은 skipped(out_of_scope)"
        },
    )
    open_slots: list[str] = Field(
        default=["police_statute_qa", "domain_rephrase", "domain_doc_qa"],
        json_schema_extra={
            "doc": "생성을 연 자리(config synth.open_slots) — 꼴이 있는 갈래의 자리가 여기 없으면 시작 전 거부(forms_not_open)"
        },
    )
    max_items_per_chunk: int = Field(
        default=3,
        ge=1,
        json_schema_extra={
            "doc": "조각마다 사실(정답 구간) 수 상한(config synth.domain_doc_qa.max_items_per_chunk) — 문항 자리 수 상한은 이 값 × forms_per_span"
        },
    )
    forms_per_span: int = Field(
        default=2,
        ge=1,
        le=4,
        json_schema_extra={
            "doc": "한 사실(정답 구간)마다 내는 문항 꼴 수 상한(config qagen.forms_per_span, D2-0464 — 같은 사실의 정방향·역방향·참거짓·응용 묶음). 1 이면 묶음 없이 옛 동작(한 사실 한 문항). 묶음 동반 꼴은 forms 에 든 것 중 그 사실에 맞는 것만. 조각마다 사실 수 상한은 max_items_per_chunk"
        },
    )
    exclude_addenda: bool = Field(
        default=True,
        json_schema_extra={
            "doc": "법령·행정규칙 부칙 조각(조각 metadata.doc_kind 가 law_addenda·admrul_addenda — 개정령 시행일·적용례·경과조치)을 생성 전에 뺌(config qagen.exclude_addenda — 사람 결정 D2-0496). 끄면 부칙도 자리가 됨. 빠진 조각은 skipped(addenda)"
        },
    )
    bm25_k: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "역검색 답 가능성 문턱(config qagen.bm25_k) — null 이면 순위만 기록하고 버리지 않음(0 이 아님)"
        },
    )
    qa_rules: QaRules = Field(
        default_factory=QaRules,
        json_schema_extra={"doc": "문항 규칙 켜고 끄기(config synth.qa_generation_rules)"},
    )
    fact_checks: list[Literal["numbers", "polarity", "modality", "proviso"]] = Field(
        default=["numbers", "polarity", "modality", "proviso"],
        json_schema_extra={
            "doc": "켤 사실 보존 검사(config synth.fact_checks). 빠진 검사는 skip 으로 기록"
        },
    )
    topic_name_hint: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "교재·논문·매뉴얼 질문에 주제 이름(절 제목·문서 제목)을 밝히게 하는 안내와 그 재료(판 3.3·3.4)를 켤지 — 기본 끔(판 3.5, D2-0492 ② (가): 확인 표본 감사에서 틀린 절 제목을 붙인 결함 7/80). 끄면 생성 안내·기록만 규칙(topic_name_missing)·사실 보존 비교 전 주제 이름 가리기가 모두 빠진다. 법령 이름·별표 이름 안내는 이 값과 무관하게 그대로"
        },
    )


PARAMS_MODEL = QagenParams
MODELS: dict[str, type[BaseModel]] = {
    c: QagenParams for c in ("generate", "audit_import", "rejudge", "judge_compare")
}
#: 파라미터 칸마다 **열쇠 쪽 표지**(엔진 설계 §E7.3 〔GE4〕) — `request`(요청 본문의 바이트를 짓거나 바꿈 → `unit_key`) · `check`(같은 요청을 다시 보낼지·어느 결과를 고를지·탈락시킬지만 바꿈 → `checker_version`) ·
#: `run`(요청도 결과도 안 바꿈 — run 정체에만). 분류 기준 한 줄(GE38): 요청 본문 바이트를 직접 지으면 요청 쪽, 재요청 여부만 바꾸면 검사 쪽. 공통 칸(model·sampling·seed·harness·…)의 표지는 엔진 `keys.COMMON_KEY_SIDE` 가 갖고,
#: 여기에는 문답 고유 칸만 적는다. 표지가 없는 칸이 있으면 시험 `test_params_key_side_declared` 가 실패한다.
KEY_SIDE: dict[str, str] = {
    "covered": "run",  # 이미 만든 문항의 정답 구간(차단) — 자리 목록만 바꿈
    "purpose": "run",  # 묶음 pack.yaml 의 purpose 가 요청 정체에 듦
    "strata": "request",  # 원천 → 갈래(skill·프롬프트가 갈래로 갈림)
    "forms": "run",  # 갈래별 허용 꼴 — 자리 목록을 바꿈(꼴은 unit_key.assignment 에 직접 듦)
    "open_slots": "run",
    "max_items_per_chunk": "run",
    "forms_per_span": "run",
    "exclude_addenda": "run",  # 자리 유무만 바꿈(forms·min_chars 와 같은 갈래) — 요청 본문 바이트는 그대로
    "bm25_k": "check",  # 역검색 순위 문턱 — 탈락 판정만
    "qa_rules": "request",  # 정답 구간·보기·표기 규칙 — 질문·보기 글에 닿음(보수적으로 요청 쪽)
    "fact_checks": "check",  # 사실 보존 검사의 켜는 갈래. 다만 자기 점검 도구(check_question)가 읽어 요청 쪽에도 듦(reads_params)
    "boundary_terms": "request",  # 자기 점검 도구·보존 검사가 읽는 경계어
    "min_chars": "run",
    "topic_name_hint": "request",  # 판 3.5 — 생성 칸 안내(지식의 열쇠 줄)의 주제 이름 부분을 짓거나 뺌
}

OUTDATED: dict[str, str] = {}
CACHE_IGNORE = (
    "log_level",
)  # num_workers 는 빼지 않는다 — 비결정(원격 생성) 도구는 num_workers 를 cache_ignore 할 수 없음(D2-0031, 계약 시험)
