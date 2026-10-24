# SPDX-License-Identifier: Apache-2.0
"""prep 파라미터 — 계약 판 1(docs/tools/prep.md §4). pydantic 이 정본이고 tool.toml [parameters] 는 여기서 생성한다
(`python -m pmodel_prep toolspec --write`). extra="forbid"·frozen, 중첩 모델도 forbid."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)

PiiCategory = Literal[
    "resident_id",
    "foreigner_id",
    "phone",
    "email",
    "account",
    "passport",
    "driver_license",
    "vehicle_plate",
    "street_address",
]
PiiKeep = Literal["case_number", "statute_citation"]
PII_ALL = list(PiiCategory.__args__)  # type: ignore[attr-defined]
KEEP_ALL = list(PiiKeep.__args__)  # type: ignore[attr-defined]
BOX_ALL = ["normalize_to_gfm", "keep"]
#: tool.toml [parameters].<키>.implemented 의 사본(params.implemented 검사가 씀)
IMPLEMENTED = {"pii_mask": PII_ALL, "pii_keep": KEEP_ALL, "box_tables": BOX_ALL}
#: 없어진·바뀐 키(params.outdated — 판 1 은 비어 있음). {옛 키: 안내 문구}
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class CleanParams(BaseModel):
    model_config = _STRICT
    text: ArtRef = Field(
        json_schema_extra={
            "doc": "정제할 ingest text_jsonl 산출물(원천 하나) 참조 {ref, content_id, path} — spine 이 recipe consumes.text 를 해석해 넣음"
        }
    )
    registry: ArtRef = Field(
        json_schema_extra={
            "doc": "보존 ID 산출물(id_registry) 참조 — 필수 parent(prep.md §3.5 split-aware). 이 원천이 registry.json.sources 에 있어야 함"
        }
    )
    pii_mask: list[PiiCategory] = Field(
        json_schema_extra={
            "implemented": PII_ALL,
            "doc": "가릴 PII 범주(config clean.pii_mask). 가린 자리 = [PII:<범주>](prep.md §3.3)",
        }
    )
    pii_keep: list[PiiKeep] = Field(
        json_schema_extra={
            "implemented": KEEP_ALL,
            "doc": "가리지 않을 보호 꼴(config clean.pii_keep) — 먼저 보호 구간으로 잡음",
        }
    )
    box_tables: Literal["normalize_to_gfm", "keep"] = Field(
        json_schema_extra={
            "implemented": BOX_ALL,
            "doc": "괘선 표(config clean.box_tables): normalize_to_gfm = 규칙에 맞는 표만 GFM, keep = 판정만 하고 그대로",
        }
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행: registry 표본 단위의 문서 ∪ 단위 열쇠 해시 순 앞 N 단위의 문서(공통 §A3·prep.md §9)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "진행 줄의 자세함(cache_ignore)"}
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "작업자 수(0 = 자동). 결정적이고 샤드 경계가 워커 수와 무관해 cache_ignore — 판 1 은 한 프로세스로 돎"
        },
    )
