# SPDX-License-Identifier: Apache-2.0
"""ckpt import 파라미터(계약 판 1 — docs/tools/ckpt.md §4). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)

#: 이 판에서 구현한 값(나머지는 `param_value_not_implemented`). tool.toml [parameters].model.implemented 의 사본.
IMPLEMENTED = {"kind": ["random_init"], "arch": ["qwen3"]}
KINDS = ("random_init", "base", "instruct")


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
    repo: str = Field(min_length=1)
    # null 이면 precheck params.schema 가 param_invalid(「revision 을 고정합니다」)
    revision: str | None
    #: 사전학습 문서 끝에 붙이는 문서 구분 토큰(대화 끝 eos 와 따로 — D2-0189 ⑩). 어휘에 없으면 param_invalid
    doc_sep_token: str = Field(min_length=1)


class ModelEntry(BaseModel):
    """config `base_model.models.<이름>` 등록부 항목 그대로(이름은 산출물 이름이 가짐)."""

    model_config = _STRICT
    repo: str | None
    revision: str | None
    kind: Literal["random_init", "base", "instruct"]
    params_b: float | None
    family: str = Field(min_length=1)
    instruct_pair: str | None
    arch: str = Field(min_length=1)
    dims: Dims
    init_seed: int = Field(ge=0)
    tokenizer: TokenizerRef


class ImportParams(BaseModel):
    model_config = _STRICT
    model: ModelEntry = Field(
        json_schema_extra={
            "doc": "모델 등록부 항목(config base_model.models.<이름>) — kind 구현 값 random_init, arch 구현 값 qwen3",
            "implemented": IMPLEMENTED,
        }
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
