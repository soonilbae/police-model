# SPDX-License-Identifier: Apache-2.0
"""eval evaluate 파라미터(계약 판 1 — docs/tools/eval.md §4). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class EvalParams(BaseModel):
    model_config = _STRICT
    suite: ArtRef = Field(
        json_schema_extra={
            "doc": "평가 묶음 eval_suite 참조 {ref, content_id, path} — spine 이 넣음"
        }
    )
    model: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가할 checkpoint_hf 참조 — model·model_native 가운데 정확히 하나"
        },
    )
    model_native: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가할 checkpoint_native(꼴 hf) 참조 — model·model_native 가운데 정확히 하나"
        },
    )
    engine: Literal["hf", "vllm"] = Field(
        default="hf", json_schema_extra={"doc": "추론 엔진", "implemented": ["hf"]}
    )
    scoring: list[Literal["letter_likelihood", "generate_parse"]] = Field(
        default=["letter_likelihood"],
        min_length=1,
        json_schema_extra={
            "doc": "채점 형식(사전 등록 형식 가운데)",
            "implemented": ["letter_likelihood"],
        },
    )
    position: Literal["balanced_cyclic", "random_once", "pride"] = Field(
        json_schema_extra={
            "doc": "정답 위치 편향 처리(config bench.mcq_position) — 채점 몫 = 보기 순환",
            "implemented": ["balanced_cyclic"],
        }
    )
    condition: Literal["closed", "fewshot", "rag"] = Field(
        default="closed",
        json_schema_extra={
            "doc": "평가 조건 — 도구가 정함: fewshot_k·shots 가 둘 다 있으면 fewshot, 둘 다 없으면 closed(닫힌 책·0-shot), 한쪽만 있으면 param_invalid. rag 는 쓰지 않음(D2-0204)",
            "implemented": ["closed", "fewshot"],
        },
    )
    shots: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "few-shot 예시 묶음 eval_suite 참조 {ref, content_id, path} — spine 이 넣음(선택, fewshot_k 와 함께). 시험 묶음과 다른 산출물·tier easy·main 만. 닫힌 책이면 resolved params 본문에서 빠짐"
        },
    )
    fewshot_k: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "few-shot 예시 수(config bench.fewshot.mcq) — null = 닫힌 책. shots 와 함께 줄 때만 뜻이 있음. 닫힌 책이면 resolved params 본문에서 빠짐"
        },
    )
    fewshot_seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "few-shot 예시 고르기·순서·보기 자리의 시드(config bench.fewshot.seed) — 한 실행 = 시드 하나. 닫힌 책에 주면 param_invalid, 닫힌 책이면 resolved params 본문에서 빠짐"
        },
    )
    bootstrap_n: int = Field(
        ge=100, json_schema_extra={"doc": "부트스트랩 반복 수(config eval.bootstrap_n)"}
    )
    ci_seed: int = Field(default=0, ge=0, json_schema_extra={"doc": "부트스트랩 시드"})
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "문항 id 순 앞 N 문항(표본 실행, 공통 §A3)"}
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
