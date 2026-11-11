# SPDX-License-Identifier: Apache-2.0
"""mix 파라미터 — 계약 판 1(docs/tools/mix.md §4). pydantic 이 정본이고 tool.toml [parameters] 는 여기서 생성한다
(`python -m pmodel_mix toolspec --write`). extra="forbid"·frozen, 중첩 모델도 forbid."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)

#: tool.toml [parameters].<키>.implemented 의 사본(params.implemented 검사가 씀)
IMPLEMENTED = {"tier_filter": ["none"], "blend_rule": ["natural"]}
#: 없어진·바뀐 키(params.outdated — 판 1 은 비어 있음)
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers", "title_answer_alert_share", "model")


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class MixParams(BaseModel):
    model_config = _STRICT
    excluded_sources: list[str] = Field(
        default=[],
        json_schema_extra={"doc": "학습에서 제외할 등록 원천(config mix.excluded_sources)"},
    )
    exclude_surrogate: bool = Field(
        default=False, json_schema_extra={"doc": "가상 값 문서를 제외하는 비교 분기. 기본 포함"}
    )
    marks: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "prep cross clean_marks 제어 입력. prep 판2 clean이면 필수, 판1 기본 없음"
        },
    )
    title_answer_alert_share: float = Field(
        default=0.1,
        ge=0,
        le=1,
        json_schema_extra={
            "doc": "제목 열쇠 제외 수 / 제목 필수 법령 학습 기록 수가 이 몫을 넘으면 알림. 실행은 계속(cache_ignore)"
        },
    )
    corpus: list[ArtRef] = Field(
        min_length=1,
        json_schema_extra={
            "doc": "정제 문서(clean_text_jsonl) 참조 목록 — 레시피 순서 = 데이터셋 순서(spine S2 — 한 역할에 참조 여럿)"
        },
    )
    derived: list[ArtRef] = Field(
        default=[],
        json_schema_extra={
            "doc": "파생 학습 과제(training_jsonl) 참조 목록 — 평문화(plain-1)해 넣음. 없으면 빈 목록"
        },
    )
    registry: ArtRef = Field(
        json_schema_extra={
            "doc": "보존 ID(id_registry) — 입력 corpus·derived·blocklist 의 parent registry 와 같은 판이어야 함"
        }
    )
    blocklist: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "차단목록(blocklist) — 파생 층 열쇠와 학습 과제를 대조해 빼고, 남은 적중 0 을 확인. cpt 는 필수(precheck 가 확인), count 는 받지 않음(과제를 안 받음)"
        },
    )
    tokenizer: ArtRef = Field(
        json_schema_extra={
            "doc": "tokenizer_line 산출물(ckpt) — tokenizer/tokenizer.json 과 tokenizer-audit.json(doc_sep_id·probe)"
        }
    )
    context_to_cpt: bool = Field(
        json_schema_extra={
            "doc": "config qa.context_to_cpt — false 면 doc_role corpus 만, true 면 corpus·qa_context(binidx.doc_role_allowed)"
        }
    )
    tier_filter: Literal["none", "by_source_config"] = Field(
        default="none",
        json_schema_extra={
            "implemented": ["none"],
            "doc": "관련성 등급 거름(판 1 은 none — 입력 등급이 U 라 켤 수 없음)",
        },
    )
    blend_rule: Literal["natural", "phase_budget"] = Field(
        default="natural",
        json_schema_extra={
            "implemented": ["natural"],
            "doc": "데이터셋 무게 규칙(판 1 은 natural — 실제 토큰 몫)",
        },
    )
    doc_sample_share: float = Field(
        default=1.0,
        gt=0,
        le=1,
        json_schema_extra={
            "doc": '문서 표집 몫(cpt 만 — count 는 1.0 만 받음). 정제 문서마다 sha256("<doc_sample_seed>:<문서 id>") 앞 8바이트 ÷ 2^64 가 이 값 미만이면 남김. 토크나이저·순서·일꾼 수와 무관해 같은 seed 면 모델이 달라도 같은 문서 집합. 제외 규칙을 먼저 적용한 뒤 표집. 학습 과제(derived)는 표집하지 않음. 기본 1.0 = 표집 없음(산출물 바이트 그대로)'
        },
    )
    doc_sample_seed: str = Field(
        default="mix-sample-1",
        min_length=1,
        json_schema_extra={
            "doc": "문서 표집 seed(doc_sample_share 가 1 미만일 때만 뜻이 있음 — 1.0 이면 산출물에 남지 않음)"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행: 입력이 표본이면 전부, 전체면 입력마다 문서 해시 순 앞 N(공통 §A3)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "진행 줄의 자세함(cache_ignore)"}
    )
    model: dict | None = Field(
        default=None,
        json_schema_extra={
            "doc": "each_model 등록부 항목(spine 이 넣음 — 레시피 token_census). 셈에 쓰지 않고 cache_ignore — 어느 모델인지는 tokenizer 입력의 content_id 가 정함(D2-0417)"
        },
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "작업자 수(0 = 자동). 결정적이고 샤드 경계가 워커 수와 무관해 cache_ignore — cpt 는 한 프로세스로 돌고, count 는 입력 샤드마다 일꾼 프로세스로 나눠 돎"
        },
    )
