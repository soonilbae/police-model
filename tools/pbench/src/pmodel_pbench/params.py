# SPDX-License-Identifier: Apache-2.0
"""pbench 파라미터 — docs/tools/pbench.md §5 표가 문안. 기본값은 이 모델에만 둔다(tool.toml [parameters] 는 여기서 생성).

명령마다 엄격 모델 하나(`IdsParams`·`HoldoutParams`)로 검증하고, tool.toml 의 `params_model` 은 두 모델의 **합집합** `PbenchParams`
(명령마다 필수인 키는 합집합에서 null 허용·선택 — 명령별 필수는 precheck `params.schema` 가 그 명령의 모델로 봄. 계약 §5 「생성 표는 합집합의 표」).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)
REGROUP_KEYS = ("doc_id", "case_key", "context_hash", "question_near_dup")
REGROUP_IMPLEMENTED = (
    "doc_id",
    "case_key",
    "context_hash",
    "question_near_dup",
)  # 넷째는 QA 입력이 없을 때 해당 없음으로 통과
TIERS = ("easy", "main", "gate_once", "final_heldout")
TIERS_IMPLEMENTED = ("easy", "main")
POLICIES = ("keep_in_cpt", "remove_held_out")
POLICIES_IMPLEMENTED = ("keep_in_cpt",)
POSITIONS = ("balanced_cyclic", "random_once", "pride")
POSITIONS_IMPLEMENTED = ("balanced_cyclic",)
LOG_LEVELS = ("debug", "info", "warning", "error")
IDS_KEYS = (
    "text",
    "qa",
    "final_heldout_sources",
    "time_split_after",
    "item_sampling",
    "source_doc_policy",
    "regroup_keys",
    "seed",
    "limit",
    "log_level",
)
HOLDOUT_KEYS = (
    "candidates",
    "registry",
    "external",
    "tiers",
    "easy_share",
    "position",
    "seed",
    "limit",
    "log_level",
)


def _doc(text: str, **extra: object) -> dict[str, object]:
    return {"doc": text, **extra}


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class ItemSampling(BaseModel):
    model_config = _STRICT
    per_statute: int = Field(ge=0)
    police_statute_max: int = Field(ge=0)
    police_ministries: list[str]


D_TEXT = _doc(
    "ids: 입력 text_jsonl 참조 목록 [{ref, content_id, path}] — spine 이 레시피 consumes.text(목록, S2)를 해석해 넣음. 판 3: text·qa 가운데 하나 이상(precheck)"
)
D_QA = _doc(
    "ids: 입력 qa_jsonl 참조 목록 [{ref, content_id, path}] — 평가 전용 원천(권리 train = deny 이고 evaluate ≠ deny)의 문항 기록을 보존 단위(kind record)로(계약 판 3, pbench.md §16). spine 이 레시피 consumes.qa(목록, S2)를 해석해 넣음. text·qa 가운데 하나 이상"
)
D_FINAL = _doc(
    "ids: 최종 보존 후보 원천 이름 목록 — qa 입력 원천이 여기 들면 단위 사유 final_reserve, 아니면 eval_source. config holdout.final_heldout_sources. 목록의 원천은 qa 입력에 있어야 함(precheck inputs.final_sources_wired). 계약 판 3"
)
D_SPLIT = _doc(
    "ids: 시점 분리 기준 달 YYYY-MM(그 달 1일 이후 선고 판례를 문서째 보존) — config holdout.recent_precedent_after. text 입력이 있으면 필수(판 3)"
)
D_SAMP = _doc(
    "ids: 법령 조문 항목 표집 {per_statute, police_statute_max, police_ministries} — config holdout.statute_qa_sampling. text 입력이 있으면 필수(판 3)"
)
D_POLICY = _doc(
    "ids: 원천 문서 정책 — config holdout.source_doc_policy. text 입력이 있으면 필수(판 3)",
    implemented=list(POLICIES_IMPLEMENTED),
)
D_REGROUP = _doc(
    "ids: 묶음 키 — config holdout.regroup_unit. question_near_dup 는 qa 입력이 있을 때 뜻이 있음(판 3 — 같은 원천 안 같은 group_id + 원천 사이 정규화 질문·보기 일치; case_key·context_hash 는 기록에 해당 없어 pbench.qa_units.keys_not_applied). ids 명령 필수",
    implemented=list(REGROUP_IMPLEMENTED),
)
D_SEED = _doc("항목 표집·tier 나누기 시드(도구 기본값 0 — 보존 집합을 바꾸는 손잡이)")
D_LIMIT = _doc(
    "표본 실행 — ids: 입력마다 단위 해시 순 앞 N 단위 + 보존 바닥, holdout: 입력이 표본이면 전부(공통 §A3)"
)
D_LOG = _doc("로그 수준(cache_ignore)")
D_CAND = _doc("holdout: 평가 후보 bench_candidates 참조 목록 ≥ 1(S2). holdout 명령 필수")
D_REG = _doc("holdout: 보존 ID id_registry 참조(제어 parent). holdout 명령 필수")
D_EXT = _doc(
    "holdout: 외부 다지선다 qa_jsonl 참조 목록(선택 — ingest 어댑터가 생긴 뒤의 조건부 갈래)"
)
D_TIERS = _doc("holdout: 만들 tier — 판 1 구현은 easy·main", implemented=list(TIERS_IMPLEMENTED))
D_EASY = _doc("holdout: 묶음을 easy 로 보낼 몫(sha256 첫 바이트 < 256 × 값)")
D_POS = _doc(
    "holdout: 정답 위치 처리 — config bench.mcq_position. holdout 명령 필수",
    implemented=list(POSITIONS_IMPLEMENTED),
)


class IdsParams(BaseModel):
    model_config = _STRICT
    text: list[ArtRef] = Field(default=[], json_schema_extra=D_TEXT)
    qa: list[ArtRef] = Field(default=[], json_schema_extra=D_QA)
    final_heldout_sources: list[str] = Field(default=[], json_schema_extra=D_FINAL)
    time_split_after: str | None = Field(
        default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", json_schema_extra=D_SPLIT
    )
    item_sampling: ItemSampling | None = Field(default=None, json_schema_extra=D_SAMP)
    source_doc_policy: Literal["keep_in_cpt", "remove_held_out"] | None = Field(
        default=None, json_schema_extra=D_POLICY
    )
    regroup_keys: list[Literal["doc_id", "case_key", "context_hash", "question_near_dup"]] = Field(
        min_length=1, json_schema_extra=D_REGROUP
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


class HoldoutParams(BaseModel):
    model_config = _STRICT
    candidates: list[ArtRef] = Field(min_length=1, json_schema_extra=D_CAND)
    registry: ArtRef = Field(json_schema_extra=D_REG)
    external: list[ArtRef] = Field(default=[], json_schema_extra=D_EXT)
    tiers: list[Literal["easy", "main", "gate_once", "final_heldout"]] = Field(
        default=["easy", "main"], min_length=1, json_schema_extra=D_TIERS
    )
    easy_share: float = Field(default=0.5, ge=0.0, le=1.0, json_schema_extra=D_EASY)
    position: Literal["balanced_cyclic", "random_once", "pride"] = Field(json_schema_extra=D_POS)
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


class PbenchParams(BaseModel):
    """두 명령의 합집합(tool.toml [parameters] 생성용). 실행 검증은 명령별 모델."""

    model_config = _STRICT
    text: list[ArtRef] | None = Field(default=None, json_schema_extra=D_TEXT)
    qa: list[ArtRef] = Field(default=[], json_schema_extra=D_QA)
    final_heldout_sources: list[str] = Field(default=[], json_schema_extra=D_FINAL)
    time_split_after: str | None = Field(
        default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", json_schema_extra=D_SPLIT
    )
    item_sampling: ItemSampling | None = Field(default=None, json_schema_extra=D_SAMP)
    source_doc_policy: Literal["keep_in_cpt", "remove_held_out"] | None = Field(
        default=None, json_schema_extra=D_POLICY
    )
    regroup_keys: (
        list[Literal["doc_id", "case_key", "context_hash", "question_near_dup"]] | None
    ) = Field(default=None, json_schema_extra=D_REGROUP)
    candidates: list[ArtRef] | None = Field(default=None, json_schema_extra=D_CAND)
    registry: ArtRef | None = Field(default=None, json_schema_extra=D_REG)
    external: list[ArtRef] = Field(default=[], json_schema_extra=D_EXT)
    tiers: list[Literal["easy", "main", "gate_once", "final_heldout"]] = Field(
        default=["easy", "main"], json_schema_extra=D_TIERS
    )
    easy_share: float = Field(default=0.5, ge=0.0, le=1.0, json_schema_extra=D_EASY)
    position: Literal["balanced_cyclic", "random_once", "pride"] | None = Field(
        default=None, json_schema_extra=D_POS
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


MODELS: dict[str, type[BaseModel]] = {"ids": IdsParams, "holdout": HoldoutParams}
#: 없어진·바뀐 키(spine outdated 규칙과 같은 꼴 — 키 → 이주 안내). 판 1 은 비어 있음
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level",)
PARAMS_MODEL = PbenchParams  # tool.toml [tool].params_model
