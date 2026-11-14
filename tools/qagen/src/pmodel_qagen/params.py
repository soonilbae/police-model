# SPDX-License-Identifier: Apache-2.0
"""qagen 파라미터 — docs/tools/qagen.md §7 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: 등록부 항목의 `request_fields` 가 덮으면 안 되는 최상위 칸(gencore.RESERVED_REQUEST_FIELDS 와 같은 목록 — 시험이 같은지 봄)
_RESERVED_REQUEST_FIELDS = frozenset(
    {
        "model",
        "messages",
        "seed",
        "tools",
        "tool_choice",
        "response_format",
        "temperature",
        "top_p",
        "top_k",
        "presence_penalty",
        "max_tokens",
        "max_completion_tokens",
        "stream",
        "n",
        "stop",
        "chat_template_kwargs",
    }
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
    #: 판 2.5 — 요청 몸통의 최상위 칸으로 그대로 더하는 값(예 gpt-oss: {reasoning_effort: low} — 틀 변수 길로는 안 통함). 없으면 옛 동작
    request_fields: dict[str, Any] | None = None
    #: 판 2.5 — 추론을 응답의 따로 칸(reasoning/reasoning_content)에 내는 모델이면 "separate"(= `thinking.reasoning_channel: separate` 와 같은 뜻, 둘 중 하나만 적어도 됨).
    #: 이 모델은 생각을 끌 수 없으므로(`thinking.off_method: none`) 그 칸이 차 있는 것은 생각 샘이 아님 — 본문·최종 글에 섞이면 그대로 샘
    reasoning_channel: Literal["separate"] | None = None

    @field_validator("request_fields")
    @classmethod
    def _request_fields_not_reserved(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        """호출 장부·샘플링·구조 출력이 정하는 칸을 덮지 못하게(오타가 조용히 요청을 바꾸지 않게)."""
        bad = sorted(set(v or {}) & _RESERVED_REQUEST_FIELDS)
        if bad:
            raise ValueError(f"request_fields 가 예약된 칸을 덮을 수 없음: {bad}")
        return v

    @property
    def separate_channel(self) -> bool:
        """추론을 따로 칸에 내는 모델인가(think_leak 가 그 칸을 샘으로 세지 않음)."""
        return "separate" in (
            self.reasoning_channel,
            (self.thinking or {}).get("reasoning_channel"),
        )

    def extra_body(self) -> dict[str, Any]:
        """요청의 `extra_body` — 틀 변수(`chat_template_kwargs`) + 최상위 칸(`request_fields`). 호출 장부가 최상위 칸으로 풀어 보냄."""
        body: dict[str, Any] = {}
        if self.chat_template_kwargs or not self.request_fields:
            body["chat_template_kwargs"] = dict(self.chat_template_kwargs)
        body.update(self.request_fields or {})
        return body


class PairedSpec(GenModel):
    """교차 판정 모델의 등록부 항목(`paired_model_specs` 의 값) — 생성 모델 항목과 같은 꼴이되, 등록부 원본 항목에는 없는 name·use·chat_template_kwargs 는 생략 가능
    (이름은 `paired_model_specs` 의 열쇠, 틀 변수는 빈 값)."""

    name: str | None = None  # type: ignore[assignment]
    use: Literal["generator", "judge"] | None = None  # type: ignore[assignment]
    chat_template_kwargs: dict[str, Any] = Field(default_factory=dict)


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
    paired_models: dict[str, str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "교차 판정(판 2.5) — 생성 모델 등록부 이름 → 판정 모델 등록부 이름. 이 run 의 모델 이름이 열쇠이면 2차 판정·왕복·망침 표본 칸 전부를 판정 모델 끝점(env PMODEL_PAIRED_ENDPOINT)으로 보내고 생성·1차 재시도는 생성 모델에 남김. 없으면(null) 옛 동작 = 같은 모델이 판정"
        },
    )
    paired_model_specs: dict[str, PairedSpec] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "paired_models 가 가리키는 판정 모델의 등록부 항목(이름 → 항목 — 생성 모델 항목과 같은 꼴, request_fields·thinking.reasoning_channel 포함). paired_models 의 모든 값이 여기 있어야 함"
        },
    )
    purpose: str = Field(
        default="cpt",
        json_schema_extra={
            "doc": "용도 — 엔진 어휘(cpt·sft·rl·bench) 가운데 이 도구 묶음이 하는 용도(cpt)만 허용 — 어휘 밖은 param_invalid, 어휘 안이어도 묶음 용도가 아니면 param_value_not_implemented",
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
            "doc": "생성 칸 꼴 — agent(LLM 도구 반복 — 엔진 own 반복) | single_call(대조 꼴, 도구 없음). 판정 칸은 언제나 에이전트"
        },
    )
    loop_runner: Literal["own"] = Field(
        default="own",
        json_schema_extra={
            "doc": "도구 반복 구현(닫힌 목록 — 지금은 own 하나, 엔진 설계 §E3.4). 이름·판이 열쇠의 harness 에 듦. 이 환경에 없는 구현은 시작 전 거부"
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
    judge_max_tokens: int | None = Field(
        default=None,
        ge=256,
        le=32768,
        json_schema_extra={
            "doc": "2차 판정·왕복·망침 표본 칸(C2)의 출력 토큰 상한(요청 max_tokens) — null 이면 계약 상수 2048(옛 동작, 정체성·열쇠 그대로). 값을 주면 요청 몸통·호출 열쇠·단위 열쇠에 들어감(생성 칸·끝점 검사는 그대로). 추론 몫이 큰 판정 모델(gpt-oss)용"
        },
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
    engine: Literal["openai_http", "fake", "replay"] = Field(
        default="openai_http",
        json_schema_extra={
            "doc": "엔진 — openai_http(실제 끝점) | fake(시험 대역, 파라미터로만 고름) | replay(장부 재생 — reuse 필수, 모델·네트워크 호출 0)"
        },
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
        json_schema_extra={
            "doc": "작업자 수(동시성은 끝점 표의 max_concurrency — 비결정 도구라 cache_ignore 아님)"
        },
    )

    @model_validator(mode="after")
    def _paired_closed(self) -> QagenParams:
        """paired_models 의 판정 모델은 모두 paired_model_specs 에 있어야 하고(이름 오타가 조용히 옛 동작이 되지 않게), specs 만 있고 paired_models 가 없으면 거부."""
        pm, specs = self.paired_models or {}, self.paired_model_specs or {}
        missing = sorted({v for v in pm.values() if v not in specs})
        if missing:
            raise ValueError(
                f"paired_models 의 판정 모델 {missing} 의 항목이 paired_model_specs 에 없음"
            )
        if specs and not pm:
            raise ValueError("paired_model_specs 만 있고 paired_models 가 없음")
        return self


PARAMS_MODEL = QagenParams
MODELS: dict[str, type[BaseModel]] = {"generate": QagenParams}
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
    "bm25_k": "check",  # 역검색 순위 문턱 — 탈락 판정만
    "qa_rules": "request",  # 정답 구간·보기·표기 규칙 — 질문·보기 글에 닿음(보수적으로 요청 쪽)
    "fact_checks": "check",  # 사실 보존 검사의 켜는 갈래. 다만 자기 점검 도구(check_question)가 읽어 요청 쪽에도 듦(reads_params)
    "boundary_terms": "request",  # 자기 점검 도구·보존 검사가 읽는 경계어
    "min_chars": "run",
}

OUTDATED: dict[str, str] = {}
CACHE_IGNORE = (
    "log_level",
)  # num_workers 는 빼지 않는다 — 비결정(원격 생성) 도구는 num_workers 를 cache_ignore 할 수 없음(D2-0031, 계약 시험)
