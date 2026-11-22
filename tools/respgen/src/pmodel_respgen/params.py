# SPDX-License-Identifier: Apache-2.0
"""respgen 파라미터(docs/tools/respgen.md §4·§7·§8·§14). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec --write).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. 사람 값(primary·form·keep)의 「값 밖」은
스키마가 아니라 시작 전 검사가 이름 붙여 거부한다(params.values_present·params.form_known — 오류 이름이 계약 §11).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
FORMS_IMPLEMENTED = ["rationale_then_answer_line"]
KEEP_IMPLEMENTED = ["answer_match_only"]
ENGINES = ("vllm", "fake")


class ArtRef(BaseModel):
    """spine 이 입력 산출물 참조를 푼 꼴 `{ref, content_id, path}`."""

    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class ThinkingDecl(BaseModel):
    model_config = _STRICT
    default: str | None = None
    off_method: str | None = None
    off_value: str | None = None
    #: 생성 끝점 항목(gpt-oss 등)의 선언 — 추론을 응답 따로 칸에 냄. 이 도구는 읽지 않음(등록부 통째 받기 — §17 막힘 ①)
    reasoning_channel: Literal["separate"] | None = None

    @field_validator("default", mode="before")
    @classmethod
    def _bool_default(cls, v: Any) -> Any:
        # YAML 의 따옴표 없는 on·off 는 참·거짓 — 문자열로 받아 시작 전 검사가 안내하게(ckpt 와 같은 처리)
        return {True: "<true>", False: "<false>"}[v] if isinstance(v, bool) else v


class TokenizerRef(BaseModel):
    model_config = _STRICT
    repo: str | None = None
    revision: str | None = None
    doc_sep_token: str | None = None


class Dims(BaseModel):
    model_config = _STRICT
    hidden: int | None = None
    layers: int | None = None
    heads: int | None = None
    kv_heads: int | None = None
    intermediate: int | None = None
    max_seq: int | None = None


class ModelEntry(BaseModel):
    """config `base_model.models.<이름>` 등록부 항목 그대로(모든 칸 선택 — 이 도구는 repo·revision·family·license 만 읽음).

    등록부를 통째로 받으므로(respgen.md §17 결정 3) 다른 갈래 항목의 칸도 선언해 받는다 — 생성 끝점 항목의
    `chat_template_kwargs`·`request_fields`·`reasoning_channel`(꼴은 pmodel-gen `GenModel` 과 같음). 받기만 하고 읽지 않는다.
    모르는 칸(오타)은 여전히 거부(extra 금지 — 중첩까지).
    """

    model_config = _STRICT
    repo: str | None = None
    revision: str | None = None
    kind: str | None = None
    params_b: float | None = None
    family: str | None = None
    instruct_pair: str | None = None
    arch: str | None = None
    chat_template: str | None = None
    thinking: ThinkingDecl | None = None
    released: str | None = None
    license: str | None = None
    actions: dict[str, str] | None = None
    dims: Dims | None = None
    init_seed: int | None = None
    tokenizer: TokenizerRef | None = None
    #: 생성 끝점 항목 전용(원격 생성 모델 — 요청의 틀 변수·최상위 칸, 생성 공통 판 2.5). 이 도구는 읽지 않음
    chat_template_kwargs: dict[str, Any] | None = None
    request_fields: dict[str, Any] | None = None
    reasoning_channel: Literal["separate"] | None = None


class RespgenParams(BaseModel):
    model_config = _STRICT
    records: ArtRef = Field(
        json_schema_extra={
            "doc": "다시 쓸 기록 — trainset build 의 sft_jsonl 승인 산출 하나(원천 하나). spine 이 consumes.records 를 해석해 넣음"
        }
    )
    model: ArtRef = Field(
        json_schema_extra={
            "doc": "재작성 모델 — checkpoint_hf(ckpt import 산출). 이름·판·선언은 checkpoint.json 의 source·declaration 에서 읽음"
        }
    )
    verifier: ArtRef = Field(
        json_schema_extra={
            "doc": "검증기 묶음 verifier(trainset verifiers 의 산출 bundle — 제어 입력, 부모 아님)"
        }
    )
    evidence: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정제 문서 clean_text_jsonl(여럿, 선택 — 제어 입력). 지문 없는 조문 과제의 조 글을 source_doc_id·unit_key 로 찾는 재료"
        },
    )
    pairs: dict[str, str] = Field(
        json_schema_extra={
            "doc": "기반 모델 → 짝 공식 지시 모델(config base_model.instruct_pairs — 값 = 등록부 이름)"
        }
    )
    primary: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "주 모델(config base_model.primary — 사람 값). null 이면 param_value_missing"
        },
    )
    deploy_start: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "배포 후보 갈래 출발 모델(config base_model.deploy_start — null = pairs[primary])"
        },
    )
    models: dict[str, ModelEntry] = Field(
        json_schema_extra={
            "doc": "모델 등록부(config base_model.models) — 받은 체크포인트의 등록부 이름(repo·revision 대조)·계열·라이선스"
        }
    )
    prohibited_models: list[str] = Field(
        json_schema_extra={
            "doc": "출력 학습 금지 계열(config qa.llm_generated_policy.prohibited_models — D2-0068 ②)"
        }
    )
    form: str = Field(
        json_schema_extra={
            "doc": "응답 꼴(config sft.response_form.form — 사람 결정 값)",
            "implemented": FORMS_IMPLEMENTED,
        }
    )
    keep: str = Field(
        json_schema_extra={
            "doc": "채택 규칙(config sft.response_form.keep — 사람 결정 값)",
            "implemented": KEEP_IMPLEMENTED,
        }
    )
    engine: Literal["vllm", "fake"] = Field(
        default="vllm",
        json_schema_extra={
            "doc": "생성 엔진 — vllm(실엔진) | fake(결정적 가짜 — 시험·배선 점검, 산출 engine.name = fake 로 언제나 갈림)"
        },
    )
    batch: int = Field(
        ge=1,
        json_schema_extra={
            "doc": "엔진 동시 처리 수 상한(config sft.respgen.batch — 기계 값). 배치 구성이 비트를 바꿀 수 있어 실행 열쇠에 듦(§7)"
        },
    )
    seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "엔진 표집 씨앗 자리·표본 순서 sha256(rw:<seed>:<id>)·분포 격차 표본 순서의 씨앗"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행(원칙 10) — 기록 sha256(rw:<seed>:<id>) 순 앞 N(입력이 표본이면 그 전부)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )


PARAMS_MODEL = RespgenParams  # tool.toml [tool].params_model
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level",)
