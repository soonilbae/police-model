# SPDX-License-Identifier: Apache-2.0
"""chunk 파라미터 — docs/design/generation-common.md §G2 가 문안(세 명령 공용 모델 하나). 기본값은 이 모델에만.

명령마다 요구하는 키가 다르다(split: clean·marks / sample: chunks·strata·… / select: chunks·strata·relevance·classes 또는 shard_size·shard_index)
— 그 대조는 precheck `params.schema` 가 한다(checks.validate).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: select 의 relevance 덩이 — 설정 열쇠 `class`·`list` 는 파이썬 이름과 겹쳐 별칭으로 받고 별칭으로 냄(본문 = 설정 글자 그대로).
#: 아래 Rel* 다섯은 mix params(판 14 §46.2)의 같은 이름 모델과 같은 꼴(도구끼리 import 하지 않음 — 꼴 대조는 단위 시험)
_STRICT_ALIAS = ConfigDict(
    extra="forbid", frozen=True, populate_by_name=False, serialize_by_alias=True
)
RelTier = Literal["direct", "indirect", "unrelated"]


class RelClass(BaseModel):
    """관련성 등급 하나(rel-1): 층(직접·간접·무관) · 원문 등장 수 · 등급 표집 몫(select 는 이름만 씀 — 나머지는 혼합 몫 · 덩이 지문에 듦)."""

    model_config = _STRICT
    tier: RelTier
    epochs: int = Field(ge=0)
    sample_share: Annotated[float, Field(gt=0, le=1)] | None = None


class RelList(BaseModel):
    """이름 목록(rel-1): 칸 값과 대조하는 글 = names × suffixes 를 이어 붙인 글 전부(비교는 NFC 뒤 모든 공백을 지운 글)."""

    model_config = _STRICT
    names: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    suffixes: list[str] = Field(default=[""], min_length=1)


class RelListRef(BaseModel):
    """규칙 칸 값 `{list: <목록 이름>}`."""

    model_config = _STRICT_ALIAS
    list_: str = Field(alias="list", min_length=1)


class RelRule(BaseModel):
    """규칙 하나: 원천이 같고 `when` 의 **모든** 칸(레코드 점 경로)이 맞으면 등급 `class`."""

    model_config = _STRICT_ALIAS
    source: str = Field(min_length=1)
    when: dict[str, list[str] | RelListRef] = Field(min_length=1)
    class_: str = Field(alias="class", min_length=1)


class Relevance(BaseModel):
    """파라미터 relevance(규칙 rel-1 — config cpt.relevance_pilot.relevance 덩이 통째). 판정자는 원천이 적어 둔 칸만."""

    model_config = _STRICT
    classes: dict[str, RelClass] = Field(min_length=1)
    lists: dict[str, RelList]  # 넷 다 필수(빈 표는 {}·[] 로 적음)
    rules: list[
        Annotated[RelRule, WithJsonSchema({"type": "object"})]
    ]  # 생성기가 원소 꼴을 「object」로 읽게
    source_default: dict[str, str]

    @model_validator(mode="after")
    def _refs(self) -> Relevance:
        bad = [
            f"rules[{i}].class {r.class_!r}"
            for i, r in enumerate(self.rules)
            if r.class_ not in self.classes
        ]
        bad += [
            f"source_default.{s} {c!r}"
            for s, c in self.source_default.items()
            if c not in self.classes
        ]
        bad += [
            f"rules[{i}].when.{k} 목록 {v.list_!r}"
            for i, r in enumerate(self.rules)
            for k, v in r.when.items()
            if isinstance(v, RelListRef) and v.list_ not in self.lists
        ]
        bad += [
            f"rules[{i}].when.{k} 빈 값 목록"
            for i, r in enumerate(self.rules)
            for k, v in r.when.items()
            if isinstance(v, list) and not v
        ]
        if bad:
            raise ValueError("등급·목록 이름이 표에 없음(또는 빈 값 목록): " + ", ".join(bad))
        return self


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
            "doc": "sample·select 의 입력 — 원천마다 split 이 낸 source_chunks 참조들(many 역할). select 꼴 ⓑ(샤드)는 select 목록 산출 하나"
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
            "doc": "sample·select 꼴 ⓐ — 층(원천 갈래) 이름 → 그 층에 드는 원천 이름 목록(레코드 source 와 맞춤, config synth.generation.pilot.strata). select 꼴 ⓑ 는 읽지 않음"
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
            "doc": "sample — 해시 순서·opt/confirm 나눔의 시드(config synth.generation.seed) · select 꼴 ⓐ — per_stratum 뽑기 해시 sha256(pilot:<seed>:<id>)(config qa.gen.qty.seed) · select 꼴 ⓑ — 샤드 순서 해시 sha256(shard:<seed>:<id>)(config qa.gen.mass.w<n>.shard_seed). split 은 읽지 않음"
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
            "doc": "sample·select 꼴 ⓐ(선택 — 준 run 만 · §G2.3 ⑥ ⓑ · §G2.5) — metadata.doc_kind 가 이 목록 안인 조각을 뽑기 전에 자격에서 뺌(부칙 law_addenda·admrul_addenda — "
            "D2-0496 출제 제외를 표본·목록 단계로). 주지 않으면 본문에서 칸이 빠짐"
        },
    )
    doc_head: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sample·select 꼴 ⓐ(선택 — 준 run 만 · respgen.md §35.32 ② 규칙 dochead-1) — true 면 md 렌더 문서(render.renderer = prep.md)의 표본·목록 조각에 "
            "metadata.doc_head{rule, title|null, authors[], basis} 를 붙임(같은 문서 첫 조각의 「# 」 제목 줄 · 다음 줄 저자 이름 꼴) · measure "
            "chunk.pilot_sample.doc_head(select 는 chunk.select.doc_head). 주지 않으면 resolved params 본문에서 칸이 빠져 산출 바이트 그대로"
        },
    )
    exclude_sets: list[ArtRef] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "select 꼴 ⓐ(선택 — 준 run 만 · generation-common §G2.5) — 제어 입력 source_chunks 여럿(권리를 옮기지 않음 · 산출의 부모 아님): "
            "그 산출들의 조각 id 를 자격에서 뺌(excluded_chunk). 주지 않으면 resolved params 본문에서 칸이 빠짐"
        },
    )
    relevance: Relevance | None = Field(
        default=None,
        json_schema_extra={
            "doc": "select 꼴 ⓐ(필수) — config cpt.relevance_pilot.relevance 덩이 통째(과목 관련성 등급 rel-1 {classes, lists, rules, source_default} — "
            "mix blend-relevance 와 같은 판정 · 판정기 사본 relgrade). 꼴 ⓑ(샤드)는 받지 않음"
        },
    )
    classes: dict[str, list[Annotated[str, Field(min_length=1)]]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "select 꼴 ⓐ(필수) — 층 이름(strata 의 열쇠) → 그 층에서 자격이 있는 rel-1 등급 이름 목록(relevance.classes 의 이름). "
            "목록에 없는 층의 조각은 not_in_class(config qa.gen.qty.classes · qa.gen.mass.w<n>.classes). 꼴 ⓑ 는 받지 않음"
        },
    )
    per_stratum: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "select 꼴 ⓐ(선택) — null = 자격 조각 전부 · 수 = 층마다 sha256(pilot:<seed>:<id>) 오름차순 앞 N(문서당 2 — §G2.3 ③ 과 같은 뽑기)"
            "(config qa.gen.qty.per_stratum). 꼴 ⓑ 는 받지 않음"
        },
    )
    shard_size: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "select 꼴 ⓑ(shard_index 와 함께) — 샤드 규칙 shard-1 의 샤드 크기: 입력 목록(select 산출 하나)을 sha256(shard:<seed>:<id>) 오름차순으로 "
            "세워 [index·size, (index+1)·size)(config qa.gen.mass.w<n>.shard_size)"
        },
    )
    shard_index: int | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "select 꼴 ⓑ(shard_size 와 함께) — 샤드 번호(0부터 · of = ⌈목록 크기 ÷ shard_size⌉ 이상이면 param_invalid)"
            "(config qa.gen.mass.w<n>.shard_index.s<k>)"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — split 은 입력 문서 앞 N(id 순), sample·select 는 입력 조각 앞 N(공통 §A3)"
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
MODELS: dict[str, type[BaseModel]] = {
    "split": ChunkParams,
    "sample": ChunkParams,
    "select": ChunkParams,
}
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")
#: 한 문서에서 파일럿 표본으로 뽑을 수 있는 조각 수 상한(설계 상수 — generation-common §G2.3 ③)
MAX_CHUNKS_PER_DOC = 2
