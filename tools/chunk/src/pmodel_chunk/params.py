# SPDX-License-Identifier: Apache-2.0
"""chunk 파라미터 — docs/design/generation-common.md §G2 가 문안(두 명령 공용 모델 하나). 기본값은 이 모델에만.

명령마다 요구하는 키가 다르다(split: clean·marks / sample: chunks·strata·…) — 그 대조는 precheck `params.schema` 가 한다.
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


class ChunkParams(BaseModel):
    model_config = _STRICT
    clean: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "split 의 입력 — 정제 문서 clean_text_jsonl(원천 하나) 참조 {ref, content_id, path}"
        },
    )
    marks: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "split 의 제어 입력 clean_marks. 정제 판 2 의 clean 이면 필수(정제 판 1 은 없음)"
        },
    )
    chunks: list[ArtRef] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "sample 의 입력 — 원천마다 split 이 낸 source_chunks 참조들(many 역할)"
        },
    )
    min_chars: int = Field(
        default=500,
        ge=1,
        json_schema_extra={
            "doc": "조각 하한(글자) — 못 채운 조각은 short 표시(config synth.rephrase.min_chars)"
        },
    )
    max_chars: int = Field(
        default=2000,
        ge=1,
        json_schema_extra={"doc": "조각 상한(글자, config chunk.max_chars)"},
    )
    strata: dict[str, list[str]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sample — 층(원천 갈래) 이름 → 그 층에 드는 원천 이름 목록(레코드 source 와 맞춤, config synth.generation.pilot.strata)"
        },
    )
    police_ministries: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sample — 법령·행정규칙 층은 metadata.src.소관부처명 이 이 안인 문서만(config synth.generation.pilot.police_ministries)"
        },
    )
    chunks_per_stratum: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "sample — 층마다 뽑을 조각 수(config synth.generation.pilot.chunks_per_stratum)"
        },
    )
    confirm_share: float | None = Field(
        default=None,
        ge=0,
        le=1,
        json_schema_extra={
            "doc": "sample — 확인(confirm) 몫, 나머지는 최적화(opt)(config synth.generation.pilot.confirm_share)"
        },
    )
    seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "sample — 해시 순서·opt/confirm 나눔의 시드(config synth.generation.seed). split 은 읽지 않음"
        },
    )
    exclude_chunks: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sample(선택 — 준 run 만 · generation-common §G2.3 ⑥ ⓐ) — 제어 입력 source_chunks 하나(권리를 옮기지 않음 · 산출의 부모 아님): "
            "그 산출의 조각 id 를 뽑기 전에 자격에서 뺌(확인 표본이 개발 표본과 겹치지 않게). 주지 않으면 resolved params 본문에서 칸이 빠짐"
        },
    )
    exclude_doc_kinds: list[str] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "sample(선택 — 준 run 만 · §G2.3 ⑥ ⓑ) — metadata.doc_kind 가 이 목록 안인 조각을 뽑기 전에 자격에서 뺌(부칙 law_addenda·admrul_addenda — "
            "D2-0496 출제 제외를 표본 단계로). 주지 않으면 본문에서 칸이 빠짐"
        },
    )
    doc_head: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sample(선택 — 준 run 만 · respgen.md §35.32 ② 규칙 dochead-1) — true 면 md 렌더 문서(render.renderer = prep.md)의 표본 조각에 "
            "metadata.doc_head{rule, title|null, authors[], basis} 를 붙임(같은 문서 첫 조각의 「# 」 제목 줄 · 다음 줄 저자 이름 꼴) · measure "
            "chunk.pilot_sample.doc_head. 주지 않으면 resolved params 본문에서 칸이 빠져 산출 바이트 그대로"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — split 은 입력 문서 앞 N(id 순), sample 은 입력 조각 앞 N(공통 §A3)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "작업자 수(cache_ignore — 이 판은 한 프로세스, 결과는 워커 수와 무관)"
        },
    )


PARAMS_MODEL = ChunkParams
MODELS: dict[str, type[BaseModel]] = {"split": ChunkParams, "sample": ChunkParams}
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")
#: 한 문서에서 파일럿 표본으로 뽑을 수 있는 조각 수 상한(설계 상수 — generation-common §G2.3 ③)
MAX_CHUNKS_PER_DOC = 2
