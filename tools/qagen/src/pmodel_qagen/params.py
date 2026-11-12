# SPDX-License-Identifier: Apache-2.0
"""qagen 파라미터 — docs/tools/qagen.md §7 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)
STRATA = ("law", "admrule", "precedent", "manual", "textbook", "kci")
FORMS = ("span_question", "truefalse", "mcq4", "value_question", "list_question")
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
FormName = Literal["span_question", "truefalse", "mcq4", "value_question", "list_question"]


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class GenModel(BaseModel):
    """spine each_model 이 넣는 등록부 항목 + name·use(base_model.models 한 항목)."""

    model_config = _STRICT
    name: str
    use: Literal["generator"]
    repo: str | None = None
    revision: str | None = None
    kind: str | None = None
    params_b: float | None = None
    family: str
    license: str
    thinking: dict[str, str] | None = None
    chat_template_kwargs: dict[str, Any]
    instruct_pair: str | None = None


class Sampling(BaseModel):
    model_config = _STRICT
    temperature: float = Field(ge=0)
    top_p: float = Field(gt=0, le=1)
    top_k: int = Field(ge=-1)
    presence_penalty: float
    max_tokens_ratio: float = Field(gt=0)


class QaRules(BaseModel):
    """config synth.qa_generation_rules 의 켜고 끄는 값 다섯(기본 모두 켬)."""

    model_config = _STRICT
    forbid_metadata_questions: bool = True
    self_contained_question: bool = True
    distractors_by_code: bool = True
    reject_swap_value_in_evidence: bool = True
    normalize_number_format: bool = True


class QagenParams(BaseModel):
    model_config = _STRICT
    chunks: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 입력 — 조각 source_chunks(파일럿은 chunk sample 산출) 참조"
        },
    )
    registry: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 보존 ID id_registry 참조(제어) — 보존 문서의 조각은 생성 전에 뺌"
        },
    )
    blocklist: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 차단목록 blocklist 참조(제어) — 출력 쪽 「같음」 대조"
        },
    )
    eval_index: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택 — 평가 대조 색인 ngram_index(생산자 pbench 안건). 없으면 「닮음」 표지는 null"
        },
    )
    covered: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택(many) — derive 학습 산출(training_jsonl) 원천마다 하나. 같은 원천 문서의 조각 글에서 meta.qa.answer 가 나오는 구간을 덮음으로 표시. 없으면 덮음 입력 null"
        },
    )
    reuse: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택 — 같은 도구·같은 모델의 앞선 단위 장부(generation_units). 그 호출 기록을 캐시로 읽음"
        },
    )
    model: GenModel | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 생성 모델 — spine each_model 이 넣는 등록부 항목(한 run = 한 모델)"
        },
    )
    purpose: str = Field(
        default="cpt",
        json_schema_extra={
            "doc": "용도 — 닫힌 목록(cpt·sft·rl·bench). 지금 열린 값은 cpt 뿐, 나머지는 「아직 열지 않음」 오류",
            "implemented": ["cpt"],
        },
    )
    scope: Literal["pilot", "all"] = Field(
        default="pilot",
        json_schema_extra={
            "doc": "pilot = 입력 표본 조각 전부(gen.use = pilot_only) · all = 대량 생성(이 판은 미구현)",
            "implemented": ["pilot"],
        },
    )
    harness: Literal["agent", "single_call"] = Field(
        default="agent",
        json_schema_extra={
            "doc": "생성 칸 꼴 — agent(deepagents 최소 꼴) | single_call(대조 꼴, 도구 없음). 판정 칸은 언제나 에이전트"
        },
    )
    agent_max_model_calls: int | None = Field(
        default=None,
        ge=1,
        le=10,
        json_schema_extra={
            "doc": "생성 칸 attempt 하나의 모델 호출 상한(Q2-162 — null 이면 시작 전 검사가 거부)"
        },
    )
    judge_max_model_calls: int | None = Field(
        default=None,
        ge=1,
        le=10,
        json_schema_extra={"doc": "판정 에이전트의 모델 호출 상한(Q2-162 — null 이면 거부)"},
    )
    self_check_tool: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "생성 에이전트에 결정적 검사기 도구 check_question 을 줄지(Q2-162 — null 이면 거부)"
        },
    )
    http_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        json_schema_extra={
            "doc": "전송 오류에 같은 호출을 다시 보내는 최대 수(대기 2·4·8초 — attempt 로 세지 않음)"
        },
    )
    abort_after_consecutive_failures: int = Field(
        default=20,
        ge=1,
        json_schema_extra={"doc": "연속 전송 실패가 이만큼이면 run 을 멈춤(endpoint_unavailable)"},
    )
    judge_probes: int = Field(
        default=64,
        ge=0,
        json_schema_extra={
            "doc": "판정 감도를 재는 망친 표본 수(0 이면 안 잼 — measure judge_probe 는 null)"
        },
    )
    sampling: dict[str, Sampling] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "생성 칸 샘플링 — 등록부 이름 → {temperature, top_p, top_k, presence_penalty, max_tokens_ratio}. model.name 항목이 없으면 거부"
        },
    )
    strata: dict[str, list[str]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "원천 갈래 표(config synth.generation.pilot.strata) — 조각에 pilot 층 표지가 없을 때 source 로 갈래를 정함"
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
            "doc": "조각마다 문항 자리 상한(config synth.domain_doc_qa.max_items_per_chunk)"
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
    boundary_terms: list[str] = Field(
        default=["이상", "이하", "초과", "미만", "이내", "내지"],
        json_schema_extra={
            "doc": "「수치 + 경계어」 짝 검사의 경계어(config synth.legal_boundary_terms). 빈 목록이면 검사 skip"
        },
    )
    min_chars: int = Field(
        default=500,
        ge=1,
        json_schema_extra={
            "doc": "이보다 짧은 조각은 생성 전에 뺌(config synth.rephrase.min_chars)"
        },
    )
    training_licenses: list[str] = Field(
        default=[],
        json_schema_extra={
            "doc": "학습 허용 라이선스 목록(config base_model.training_licenses) — 파일럿은 기록만, 대량만 막음"
        },
    )
    seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={"doc": "배정·표본·호출 시드의 바탕(config synth.generation.seed)"},
    )
    engine: Literal["openai_http", "fake"] = Field(
        default="openai_http",
        json_schema_extra={"doc": "엔진 — 시험은 fake(env PMODEL_QAGEN_ENGINE=fake 도 같음)"},
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={"doc": "표본 실행 — 입력 조각의 앞 N(id 순, 공통 §A3)"},
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={"doc": "작업자 수(cache_ignore — 동시성은 끝점 표의 max_concurrency)"},
    )


PARAMS_MODEL = QagenParams
MODELS: dict[str, type[BaseModel]] = {"generate": QagenParams}
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")
