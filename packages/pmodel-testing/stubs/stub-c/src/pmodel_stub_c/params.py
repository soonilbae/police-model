# SPDX-License-Identifier: Apache-2.0
"""stub-c 파라미터 모델 — tool.toml `[parameters]` 의 정본(spine `toolgen` 이 이 모델의 JSON 스키마에서 표를 만든다, §5.12).

`adapter`·`id_fields` 는 spine `config.source_entry_params` 가 원천 항목에서 **언제나** 옮기는 키라(SOURCE_RENAMED) forbid
모델이 받는다(spine.md §5.13 — S2-T 가 찾은 빈틈을 계약이 받음).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
Level = Literal["deny", "poc_only", "allow"]
TIERS = ("easy", "main", "final_aux", "final_heldout")


class Rights(BaseModel):
    model_config = _STRICT
    download: Level = "deny"
    store: Level = "deny"
    train: Level = "deny"
    evaluate: Level = "deny"
    rag_index: Level = "deny"
    serve_output: Level = "deny"
    distribute: Level = "deny"
    serve_passage: Level = "deny"
    cross_border_process: Level = "deny"
    release_weights: Level = "deny"


def sample_problem(v: Any) -> str | None:
    if not isinstance(v, dict) or len(v) != 1:
        return f"sample 은 {{files: N}} 또는 {{fraction: p}} 하나여야 한다 (값 {v!r})"
    ((k, x),) = v.items()
    if k == "files":
        return (
            None
            if isinstance(x, int) and not isinstance(x, bool) and x >= 1
            else f"sample.files 는 1 이상 정수 (값 {x!r})"
        )
    if k == "fraction":
        ok = isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x < 1
        return None if ok else f"sample.fraction 은 0 < p < 1 (값 {x!r})"
    return f"sample 의 키는 files 또는 fraction — {k!r} 는 모른다"


class MakeParams(BaseModel):
    model_config = _STRICT
    source: str = Field(
        pattern=r"^[a-z][a-z0-9_]*$", json_schema_extra={"doc": "sources.toml 원천 키"}
    )
    adapter: str = Field(
        pattern=r"^[a-z][a-z0-9_]*$",
        json_schema_extra={"doc": "원천 항목의 adapter(source_entry 가 언제나 옮김)"},
    )
    inputs: list[str] = Field(
        min_length=1, json_schema_extra={"doc": "corpus_dir 기준 상대 glob — 파일 하나 = 청크 하나"}
    )
    id_fields: list[dict[str, Any]] = Field(
        default_factory=list,
        json_schema_extra={"doc": "원천 항목의 id_fields(source_entry 가 언제나 옮김, 쓰지 않음)"},
    )
    rights: Rights = Field(
        default_factory=Rights, json_schema_extra={"doc": "원천 권리 — 빠진 행위 deny"}
    )
    score: float = Field(
        json_schema_extra={"doc": "measures stub-c.score 로 그대로(게이트 시험용)"}
    )
    score_ci: list[float] | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        json_schema_extra={"doc": "[low, high] → measures stub-c.score_ci_low·high"},
    )
    access_tier: Literal["easy", "main", "final_aux", "final_heldout"] | None = Field(
        default=None,
        json_schema_extra={"doc": "있으면 산출물에 access.json {tier} 를 씀(정체성에 듦)"},
    )
    sample: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "표본 실행 — 정렬한 원천 파일 앞 N 개, fraction 이면 ceil(p × 전체) 개",
            "one_of": [{"files": "int ≥ 1"}, {"fraction": "float, 0 < p < 1"}],
        },
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "문항 수 상한(표본 실행)"}
    )

    full_run_approval: str | None = Field(
        default=None,
        json_schema_extra={"doc": "전체 실행 승인 표시(사람이 적음) — 정체성 밖(cache_ignore)"},
    )

    @field_validator("sample")
    @classmethod
    def _sample_shape(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and (why := sample_problem(v)):
            raise ValueError(why)
        return v

    @field_validator("score_ci")
    @classmethod
    def _ci_order(cls, v: list[float] | None) -> list[float] | None:
        if v is not None and v[0] > v[1]:
            raise ValueError(f"score_ci 는 [low, high] (low ≤ high): {v!r}")
        return v
