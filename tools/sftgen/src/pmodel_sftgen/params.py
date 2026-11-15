# SPDX-License-Identifier: Apache-2.0
"""sftgen 파라미터 — docs/tools/sftgen.md §10 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만.

엔진 공통 칸(`GenParamsBase`)을 잇고 도구 고유 칸만 더한다. 이 도구가 **뜻을 덮는** 공통 칸(`purpose`·`harness`·`limit`·`min_chars`)은 칸을 다시 적어 기본값·문안을 바꾸고,
**받지 않는** 공통 칸(`UNACCEPTED`)은 null 만 허용한다 — 값이 오면 precheck `params.not_accepted` 가 param_invalid 로 시작 전에 거부한다(GE135).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ._vendor.pmodel_gen.params import _STRICT, ArtRef, GenParamsBase

#: 원천 층(config synth.generation.pilot.strata 의 갈래 이름 — 계약 §5.3)
STRATA = ("manual", "textbook", "law", "admrule", "kci", "precedent")
#: 꼴 여섯(D2-0487 ② — 계약 §5.1). 이름은 config synth.domain_doc_qa.verifiable_forms 이름을 씀(definition·explanatory 는 이 도구가 더함)
FORMS = (
    "definition",
    "explanatory",
    "procedure_order",
    "requirement_list",
    "situation_to_rule",
    "two_span_compare",
)
FormName = Literal[
    "definition",
    "explanatory",
    "procedure_order",
    "requirement_list",
    "situation_to_rule",
    "two_span_compare",
]
#: 규범 문서 층(법령·행정규칙) — task.family = regulation, 열린 자리 police_statute_qa, 응답에 「「법령 이름」 제N조에 따르면」 꼴 필수
REGULATION_STRATA = ("law", "admrule")
#: 층 → 생성을 연 자리(config synth.open_slots 의 이름 — 계약 §10)
OPEN_SLOT_OF = {
    "law": "police_statute_qa",
    "admrule": "police_statute_qa",
    "manual": "domain_doc_qa",
    "textbook": "domain_doc_qa",
    "kci": "domain_doc_qa",
}
#: 층 → 경찰 몫 이름(D2-0487 ⑦ — 계약 §5.3 표). 논문은 경찰 몫 아님(빈 목록)
SHARE_TAG_OF: dict[str, list[str]] = {
    "law": ["sftgen_law"],
    "admrule": ["sftgen_admrule"],
    "manual": ["sftgen_manual"],
    "textbook": ["sftgen_textbook"],
    "kci": [],
}
SHARE_TAGS = ("sftgen_law", "sftgen_admrule", "sftgen_manual", "sftgen_textbook")
#: D2-0487 ①② 의 층별 허용 꼴(config sftgen.forms 가 덮음 — 기본값은 이 표)
DEFAULT_FORMS: dict[str, list[str] | None] = {
    "manual": list(FORMS),
    "textbook": list(FORMS),
    "law": [
        "definition",
        "explanatory",
        "requirement_list",
        "situation_to_rule",
        "two_span_compare",
    ],
    "admrule": list(FORMS),
    "kci": ["definition", "explanatory"],
    "precedent": None,
}
FACT_CHECKS = ("numbers", "polarity", "modality", "proviso")
#: 받지 않는 공통 칸 — null 만(값이 오면 precheck params.not_accepted 가 param_invalid). 판정 비교 명령 칸은 판 2 에서 그 명령을 더할 때 쓰는 칸 목록에 넣음(계약 §10)
UNACCEPTED = (
    "agent_max_model_calls",
    "eval_index",
    "audits",
    "base",
    "judge_reuse",
    "judge_arms",
    "origin_units",
    "origin_texts",
    "rounds",
    "audit_dir",
    "audit_pins",
    "judge_arm",
    "acceptance_drop_max_pp",
    "defect_rise_max_pp",
    "require_cost_reduction",
    "quality_cost_cap",
    "defect_decide_on",
    "new_pass_topup_max",
    "quality_target",
)


class QaRules(BaseModel):
    """config synth.qa_generation_rules 의 켜고 끄는 값 다섯(기본 모두 켬). 이 도구가 읽는 것은 forbid_metadata_questions·self_contained_question 둘 — 나머지 셋(보기·거짓 값·숫자 표기)은 짧은 답 문항 규칙이라 받기만 함."""

    model_config = _STRICT
    forbid_metadata_questions: bool = True
    self_contained_question: bool = True
    distractors_by_code: bool = True
    reject_swap_value_in_evidence: bool = True
    normalize_number_format: bool = True


class NearDup(BaseModel):
    """config holdout.near_dup(한 곳 — 다시 적지 않음). 이 도구는 short_min_words·answer_token_vocab(짧은 글 규칙)를 쓰고, 나머지 셋은 봉인 묶음 쪽 판정 값이라 받기만 함(근접 판정은 pbench final_gen 규칙 — 계약 §11 B4, GE130)."""

    model_config = _STRICT
    exact_max_chars: int = Field(ge=0)
    jaccard_from_chars: int = Field(ge=1)
    jaccard: float = Field(gt=0, le=1)
    short_min_words: int = Field(ge=1)
    answer_token_vocab: list[str] = Field(default_factory=list)


class SftgenParams(GenParamsBase):
    near_index: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 봉인 문항 근접 색인 overlap_index 참조(필수 — pbench near-index-v01). 질문이 봉인 문항과 가까우면 1차 탈락(sg.eval_near)"
        },
    )
    purpose: str = Field(
        default="sft",
        json_schema_extra={
            "doc": "용도 — 엔진 어휘(cpt·sft·rl·bench) 가운데 이 도구 묶음이 하는 용도(sft)만 허용 — 어휘 밖은 param_invalid, 어휘 안이어도 sft 가 아니면 param_value_not_implemented",
            "implemented": ["sft"],
        },
    )
    harness: Literal["agent", "single_call"] = Field(
        default="single_call",
        json_schema_extra={
            "doc": "생성 칸 꼴 — 이 도구는 single_call 만(생성 칸에 LLM 도구 반복이 없음, 계약 §10). agent 는 시작 전 param_invalid. 판정 칸은 언제나 도구 반복"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — 계획 자리 N(층·꼴로 고르게 펼친 앞 N, 계약 §10 — 첫 보기 20 자리). 입력 조각의 앞 N 이 아님"
        },
    )
    min_chars: int = Field(
        default=500,
        ge=1,
        json_schema_extra={
            "doc": "이보다 짧은 조각은 생성 전에 뺌(config sftgen.min_chars — 사람 결정 D2-0488 ③). null 은 param_invalid"
        },
    )
    forms: dict[str, list[FormName] | None] = Field(
        default_factory=lambda: {k: (list(v) if v else None) for k, v in DEFAULT_FORMS.items()},  # type: ignore[misc]
        json_schema_extra={
            "doc": "층별 허용 꼴(config sftgen.forms — 사람 결정 D2-0487 ①②). null 이거나 빠진 층의 조각은 skipped(out_of_scope). null 이 아닌 층의 원천이 허용 원천의 정본(계약 §5.3)"
        },
    )
    exclude_addenda: bool = Field(
        default=True,
        json_schema_extra={
            "doc": "법령·행정규칙 부칙 조각(조각 metadata.doc_kind 가 law_addenda·admrul_addenda — 개정령 시행일·적용례·경과조치)을 생성 전에 뺌(config sftgen.exclude_addenda — 사람 결정 D2-0493 ②). 끄면 부칙도 자리가 됨. 빠진 조각은 skipped(addenda)"
        },
    )
    open_slots: list[str] = Field(
        default=["police_statute_qa", "domain_rephrase", "domain_doc_qa"],
        json_schema_extra={
            "doc": "생성을 연 자리(config synth.open_slots) — 법령·행정규칙 층은 police_statute_qa, 그 밖 층은 domain_doc_qa 가 있어야 함(없으면 시작 전 forms_not_open)"
        },
    )
    police_ministries: list[str] = Field(
        default=["경찰청"],
        json_schema_extra={
            "doc": "소관 거름(config synth.generation.pilot.police_ministries) — 법령 metadata.src.소관부처 · 행정규칙 metadata.src.소관부처명(쉼표로 나눈 값)이 이 안인 문서만. 밖이면 skipped(ministry)"
        },
    )
    max_items_per_chunk: int = Field(
        default=3,
        ge=1,
        json_schema_extra={
            "doc": "조각마다 자리 수 상한(config synth.domain_doc_qa.max_items_per_chunk)"
        },
    )
    explanatory_max_share: float = Field(
        default=0.30,
        ge=0,
        le=1,
        json_schema_extra={
            "doc": "설명형(explanatory) 자리 몫 상한(config synth.domain_doc_qa.explanatory_max_share) — 계획에서 지키고 채택 몫을 measure, 최종 집행은 mix(D2-0487 ③)"
        },
    )
    qa_rules: QaRules = Field(
        default_factory=QaRules,
        json_schema_extra={"doc": "문항 규칙 켜고 끄기(config synth.qa_generation_rules)"},
    )
    fact_checks: list[Literal["numbers", "polarity", "modality", "proviso"]] = Field(
        default=["numbers", "polarity", "modality", "proviso"],
        json_schema_extra={
            "doc": "sg.a_fact_consistency 의 켜는 갈래(config synth.fact_checks) — numbers = 수치+경계어 짝, polarity = 부정 수, modality = 의무·허용·금지, proviso = 단서. 빠진 갈래는 재지 않음"
        },
    )
    near_dup: NearDup | None = Field(
        default=None,
        json_schema_extra={
            "doc": "근접 대조의 짧은 글 규칙(config holdout.near_dup — 한 곳). generate 는 필수"
        },
    )
    share_tags_known: list[str] = Field(
        default=[],
        json_schema_extra={
            "doc": "config sft.mix.police_share_targets — 이 도구가 쓰는 경찰 몫 이름 넷(sftgen_law·sftgen_admrule·sftgen_manual·sftgen_textbook)이 모두 있어야 함(없으면 시작 전 share_tag_unknown)"
        },
    )
    c2_retry: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "판정 탈락에 응답 단계를 판정 피드백으로 한 번 다시 생성(config synth.generation.c2_retry — 단위당 응답 생성 합쳐 2번 이하). 질문 쪽 탈락 이유는 다시 쓰지 않음"
        },
    )


PARAMS_MODEL = SftgenParams
MODELS: dict[str, type[BaseModel]] = {"generate": SftgenParams}
#: 파라미터 칸마다 열쇠 쪽 표지(엔진 설계 §E7.3) — 공통 칸은 엔진 keys.COMMON_KEY_SIDE, 여기에는 이 도구 고유 칸과 뜻을 덮은 칸만.
KEY_SIDE: dict[str, str] = {
    "near_index": "run",  # 입력 산출 — 내용 정체는 unit_key.input 이 잡음
    "purpose": "run",  # 묶음 pack.yaml 의 purpose 가 요청 정체에 듦
    "strata": "request",  # 원천 → 층(skill·프롬프트가 층으로 갈림)
    "boundary_terms": "request",  # 맥락 플러그인이 값 짝 보존 목록을 프롬프트에 줌
    "min_chars": "run",
    "exclude_addenda": "run",  # 자리 유무만 바꿈(forms·min_chars 와 같은 갈래)
    "forms": "run",  # 자리 목록만 바꿈(꼴은 assignment 에 직접 듦)
    "open_slots": "run",
    "police_ministries": "run",
    "max_items_per_chunk": "run",
    "explanatory_max_share": "run",
    "qa_rules": "request",  # 질문 규칙 안내가 프롬프트에 닿음(보수 쪽)
    "fact_checks": "check",
    "near_dup": "check",
    "share_tags_known": "check",
}

OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level",)  # num_workers 는 빼지 않음 — 비결정(원격 생성) 도구(D2-0031)
