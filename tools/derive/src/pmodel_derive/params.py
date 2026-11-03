# SPDX-License-Identifier: Apache-2.0
"""derive 파라미터 — docs/tools/derive.md §4 표가 문안(두 명령 공용 모델 하나). 기본값은 이 모델에만."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)
TASKS = ("article_number", "holding_polarity", "article_cloze", "disposition", "cited_article")
TASKS_IMPLEMENTED = ("article_number", "holding_polarity")
TEMPLATES = ("tmpl-1",)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class DeriveParams(BaseModel):
    model_config = _STRICT
    marks: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "prep cross clean_marks 제어 입력. prep 판2 clean이면 필수, 판1 기본 없음"
        },
    )
    clean: ArtRef = Field(
        json_schema_extra={
            "doc": "정제 문서 clean_text_jsonl(원천 하나) 참조 {ref, content_id, path} — spine 이 consumes.clean 을 해석해 넣음"
        }
    )
    registry: ArtRef = Field(
        json_schema_extra={
            "doc": "보존 ID id_registry 참조(제어 parent) — clean 을 만들 때의 판과 같아야 함"
        }
    )
    tasks: list[
        Literal[
            "article_number", "holding_polarity", "article_cloze", "disposition", "cited_article"
        ]
    ] = Field(
        default=["article_number", "holding_polarity"],
        min_length=1,
        json_schema_extra={
            "doc": "지을 과제 — 문서 doc_kind 에 맞는 과제만 돎",
            "implemented": list(TASKS_IMPLEMENTED),
        },
    )
    template: Literal["tmpl-1"] = Field(
        default="tmpl-1", json_schema_extra={"doc": "틀 문구 판(계약 상수)"}
    )
    seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={"doc": "오답 고르기·보기 섞기 시드(sha256 규칙, derive.md §3.4)"},
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — 입력이 표본이면 전부, 전체면 단위 해시 순 앞 N 단위(공통 §A3)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "작업자 수(cache_ignore — 판 1 은 한 프로세스, 결과는 워커 수와 무관)"
        },
    )


PARAMS_MODEL = DeriveParams  # tool.toml [tool].params_model
MODELS: dict[str, type[BaseModel]] = {"bench": DeriveParams, "train": DeriveParams}
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")
