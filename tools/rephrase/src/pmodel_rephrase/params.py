# SPDX-License-Identifier: Apache-2.0
"""rephrase 파라미터 — docs/tools/rephrase.md §4 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
STYLES = ("explanatory", "plain_language", "structured_summary", "question_led")
STYLES_IMPLEMENTED = ("explanatory", "plain_language", "structured_summary")
AUDIENCES = ("officer", "examinee", "citizen")
LAW_KINDS = ("name_expand", "frame", "quoted_explain")
LAW_KINDS_IMPLEMENTED = ("quoted_explain",)
FACT_CHECKS = ("numbers", "polarity", "modality", "proviso", "fluency")
SPEECH_LEVELS = ("handa", "hamnida")
VARIANTS_IMPLEMENTED = (1,)
STRATA = ("law", "admrule", "precedent", "manual", "textbook", "kci")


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


class RephraseParams(BaseModel):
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
    reuse: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택 — 같은 도구·같은 모델의 앞선 단위 장부(generation_units). 그 호출 기록을 캐시로 읽음"
        },
    )
    arms: list[ArtRef] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "compare 의 입력 — 모델 갈래마다 단위 장부 generation_units(many)"
        },
    )
    audits: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "compare 의 선택 입력 — 사람 감사 gen_audit(다음 회차). 없으면 사람 감사 칸은 null"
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
            "doc": "생성 에이전트에 결정적 검사기 도구 check_draft 를 줄지(Q2-162 — null 이면 거부)"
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
    variants: int = Field(
        default=1,
        ge=1,
        json_schema_extra={
            "doc": "조각마다 변종 수(config rephrase.variants_per_chunk)",
            "implemented": list(VARIANTS_IMPLEMENTED),
        },
    )
    styles: list[Literal["explanatory", "plain_language", "structured_summary", "question_led"]] = (
        Field(
            default=["explanatory", "plain_language", "structured_summary"],
            min_length=1,
            json_schema_extra={
                "doc": "허용 문체(question_led 는 구현 안 됨 — D2-0268 ①)",
                "implemented": list(STYLES_IMPLEMENTED),
            },
        )
    )
    styles_by_stratum: (
        dict[
            str,
            list[Literal["explanatory", "plain_language", "structured_summary", "question_led"]],
        ]
        | None
    ) = Field(
        default=None,
        json_schema_extra={
            "doc": "원천 갈래별 허용 문체(판 2.4) — 갈래 → 문체 목록. 적힌 갈래는 `styles` 대신 이 목록으로만 배정(법령·행정규칙은 quoted_explain 고정이라 키로 못 씀). 없으면(null) 모든 갈래가 `styles`. 예: 매뉴얼·논문은 구조 요약을 빼고 explanatory·plain_language 만",
            "implemented": list(STYLES_IMPLEMENTED),
        },
    )
    audiences: list[Literal["officer", "examinee", "citizen"]] = Field(
        default=["officer", "examinee", "citizen"],
        min_length=1,
        json_schema_extra={"doc": "허용 독자(변종 배정 재료)"},
    )
    law_variant_kinds: list[Literal["name_expand", "frame", "quoted_explain"]] = Field(
        default=["quoted_explain"],
        min_length=1,
        json_schema_extra={
            "doc": "법령·행정규칙 변종 종류 — 이 판은 quoted_explain(모델)만",
            "implemented": list(LAW_KINDS_IMPLEMENTED),
        },
    )
    fact_checks: list[Literal["numbers", "polarity", "modality", "proviso", "fluency"]] = Field(
        default=["numbers", "polarity", "modality", "proviso"],
        json_schema_extra={
            "doc": "켤 결정적 검사(config rephrase.fact_checks). 빠진 검사는 skip 으로 기록. fluency = 한국어 자연스러움(rp.fluency — 새 외국 문자·어체 혼용·기대 어체·반복 문장)"
        },
    )
    speech_levels: dict[str, str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "독자별 어체(config rephrase.speech_levels) — 독자 → handa(한다체) | hamnida(합니다체). 있으면 프롬프트에 어체를 밝히고 rp.fluency 가 다수 어체를 대조. 없으면 어체 혼용만 봄"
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
        json_schema_extra={"doc": "엔진 — 시험은 fake(env PMODEL_REPHRASE_ENGINE=fake 도 같음)"},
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

    @field_validator("styles_by_stratum")
    @classmethod
    def _styles_by_stratum_closed(
        cls, v: dict[str, list[str]] | None
    ) -> dict[str, list[str]] | None:
        """키는 비법령 갈래만(법령은 quoted_explain 고정), 값은 구현된 문체를 하나 이상 — 오타·빈 목록이 조용히 무시되지 않게."""
        for k, styles in (v or {}).items():
            if k not in STRATA or k in ("law", "admrule"):
                raise ValueError(
                    f"styles_by_stratum 의 {k!r} — 비법령 갈래만 {[x for x in STRATA if x not in ('law', 'admrule')]}"
                )
            if not any(x in STYLES_IMPLEMENTED for x in styles):
                raise ValueError(
                    f"styles_by_stratum[{k!r}] 에 구현된 문체가 없음 — {STYLES_IMPLEMENTED}"
                )
        return v

    @field_validator("speech_levels")
    @classmethod
    def _speech_levels_closed(cls, v: dict[str, str] | None) -> dict[str, str] | None:
        """독자 이름은 닫힌 목록, 값은 handa|hamnida — 오타가 조용히 어체 없음이 되지 않게."""
        for a, lv in (v or {}).items():
            if a not in AUDIENCES or lv not in SPEECH_LEVELS:
                raise ValueError(
                    f"speech_levels 의 {a!r}: {lv!r} — 독자 {AUDIENCES}, 값 {SPEECH_LEVELS}"
                )
        return v


PARAMS_MODEL = RephraseParams
MODELS: dict[str, type[BaseModel]] = {"generate": RephraseParams, "compare": RephraseParams}
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")
