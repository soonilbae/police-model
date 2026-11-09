# SPDX-License-Identifier: Apache-2.0
"""ckpt 파라미터(계약 판 2·3 — docs/tools/ckpt.md §4·§13). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

한 모델(`CkptParams`)이 세 명령(fetch·import·gate)의 파라미터를 합집합으로 담고, 명령마다 필요한 키는 precheck 가 본다.
모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다.
`model` 은 config 등록부 항목 그대로 + spine 이 넣는 `name`·`use` — 선언 항목이 비어 있어도 스키마는 받고(None),
빈 항목은 precheck 의 `model.declared_for_use` 가 **모두 한 번에** 알린다(§12.1).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import adapters

_STRICT = ConfigDict(extra="forbid", frozen=True)

#: 이 판에서 구현한 값(나머지는 `param_value_not_implemented`). tool.toml [parameters].model.implemented 의 사본.
IMPLEMENTED = {"kind": ["random_init", "base", "instruct"], "arch": adapters.names()}
KINDS = ("random_init", "base", "instruct")
#: 장비 칸이 구현한 옵티마이저 메모리 절감 값(config compute.optimizer_memory_saving)
IMPLEMENTED_OPTIMIZER_SAVING = ["none"]


class Dims(BaseModel):
    model_config = _STRICT
    hidden: int = Field(ge=1)
    layers: int = Field(ge=1)
    heads: int = Field(ge=1)
    kv_heads: int = Field(ge=1)
    intermediate: int = Field(ge=1)
    max_seq: int = Field(ge=1)


class TokenizerRef(BaseModel):
    model_config = _STRICT
    #: 무작위 초기화는 둘 다 필요(토크나이저 파일만 이 기계 캐시에서 읽음). 가중치를 들이는 kind 는 스냅숏 안의 토크나이저 파일을 쓰므로 비워 둠
    repo: str | None = None
    revision: str | None = None
    #: 사전학습 문서 끝에 붙이는 문서 구분 토큰(대화 끝 eos 와 따로 — D2-0189 ⑩). 어휘에 없으면 param_invalid.
    #: 학습에 쓰는 용도(후보·주 모델)에서는 필수(기준점은 kind = base 여도 아님 — D2-0407)(비면 model_declaration_missing — eos 로 대신하지 않음).
    #: 기준점(공식 지시 모델)만 비어 있으면 토크나이저의 eos 토큰을 쓰고 audit `doc_sep_from` 에 그렇게 적음
    doc_sep_token: str | None = Field(default=None, min_length=1)


class ThinkingDecl(BaseModel):
    """등록부 `thinking` 선언 — 「생각 끄는 법」. 값의 짝 규칙은 precheck 가 봄(config base_model.models 머리 주석)."""

    model_config = _STRICT
    default: str | None = None
    off_method: str | None = None
    off_value: str | None = None

    @field_validator("default", mode="before")
    @classmethod
    def _bool_default(cls, v: Any) -> Any:
        # YAML 에서 따옴표 없는 on·off 는 참·거짓으로 읽힌다 — 문자열로 받아 precheck 가 「따옴표」 안내를 하게 함
        return {True: "<true>", False: "<false>"}[v] if isinstance(v, bool) else v


class ModelEntry(BaseModel):
    """config `base_model.models.<이름>` 등록부 항목 그대로 + `name`·`use`(spine 이 each_model 로 넣음)."""

    model_config = _STRICT
    name: str | None = None
    use: Literal["candidate", "baseline", "primary"] | None = None
    repo: str | None = None
    revision: str | None = None
    kind: Literal["random_init", "base", "instruct"]
    params_b: float | None = None
    family: str | None = None
    instruct_pair: str | None = None
    arch: str | None = None
    chat_template: Literal["from_tokenizer", "none"] | None = None
    thinking: ThinkingDecl | None = None
    released: str | None = None
    license: str | None = None
    #: 권리 행위 선택 키(없으면 evaluate·store 만 allow — §11.1). 행위 이름 → allow|poc_only|deny
    actions: dict[str, Literal["allow", "poc_only", "deny"]] | None = None
    #: 무작위 초기화(배선 시험) 전용 — 가중치를 들이는 kind 에서는 쓰지 않음
    dims: Dims | None = None
    init_seed: int | None = Field(default=None, ge=0)
    tokenizer: TokenizerRef | None = None


class ArtRef(BaseModel):
    """spine 이 입력 산출물 참조를 푼 꼴 `{ref, content_id, path}`."""

    model_config = _STRICT
    ref: str
    content_id: str
    path: str


class CkptParams(BaseModel):
    model_config = _STRICT
    model: ModelEntry = Field(
        json_schema_extra={
            "doc": "모델 등록부 항목(config base_model.models.<이름>) + name·use(spine) — kind 구현 값 random_init·base·instruct, arch 구현 값은 구조 어댑터 표의 이름",
            "implemented": IMPLEMENTED,
        }
    )
    approved_receipt: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "승인한 영수증(model_receipt) 참조 — import(kind base·instruct)·gate 가 받음. spine 이 넣음"
        },
    )
    imported_checkpoint: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "반입을 통과한 체크포인트(checkpoint_hf) 참조 — gate 가 받음. spine 이 넣음"
        },
    )
    gpus: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "config compute.gpus — gate 칸 ⑤ 장비"}
    )
    gpu_memory_gb: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={"doc": "config compute.gpu_memory_gb — 한 장 메모리(GB, 10^9 바이트)"},
    )
    headroom_share: float | None = Field(
        default=None,
        json_schema_extra={
            "doc": "config compute.train_memory_headroom_share — 활성값·조각 여유 몫(0 이상 1 미만). 비어 있으면 칸 ⑤ 는 기준 미정(판단 불가)"
        },
    )
    optimizer_memory_saving: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "config compute.optimizer_memory_saving",
            "implemented": IMPLEMENTED_OPTIMIZER_SAVING,
        },
    )
    allowed_licenses: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "config base_model.training_licenses — 학습 후보로 허용하는 라이선스(SPDX 이름)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
