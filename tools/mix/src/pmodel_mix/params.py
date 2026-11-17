# SPDX-License-Identifier: Apache-2.0
"""mix 파라미터 — 계약 판 1(docs/tools/mix.md §4). pydantic 이 정본이고 tool.toml [parameters] 는 여기서 생성한다
(`python -m pmodel_mix toolspec --write`). extra="forbid"·frozen, 중첩 모델도 forbid."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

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


# ───────────────────────────── 판 7 — sft(지시학습 혼합, mix.md §19.4.2) ─────────────────────────────

#: sft 의 보기 파라미터 — 혼합 소유 부분 트리를 통째로 받음(cache_ignore — 실행 열쇠 밖, §19.3 ②). 사본: configreads.CONFIG_READS["views"]
VIEW_PARAMS = (
    "cfg_mix",
    "cfg_replay",
    "cfg_sft",
    "cfg_cpt",
    "cfg_synth",
    "cfg_rl",
    "cfg_qa",
    "cfg_experiments",
)
SFT_CACHE_IGNORE = ("log_level", *VIEW_PARAMS)


def _d(text: str) -> dict[str, str]:
    return {"doc": text}


class ShareTolerance(BaseModel):
    """config mix.share_tolerance(Q2-177 — D2-0522): 상한은 오차 없이, 몫 하한·목표는 절대 share_abs, 총량은 상대 budget_rel."""

    model_config = _STRICT
    share_abs: float = Field(ge=0, le=1)
    budget_rel: float = Field(ge=0, le=1)


class SftParams(BaseModel):
    """sft 명령의 파라미터(실행 검증용). 값은 모두 레시피가 설정 키에서 넘김(리터럴 금지 — §19.3 ③), 보기 cfg_* 로 대조."""

    model_config = _STRICT
    human: list[ArtRef] = Field(
        min_length=1,
        json_schema_extra=_d(
            "(sft) 사람 저작 지시학습 레코드(sft_jsonl — trainset build) 참조 목록. 일반·안전 원천 변환분도 여기"
        ),
    )
    generated: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft) 생성 지시학습 문답(synthetic_sft_jsonl — sftgen) 참조 목록. 없으면 빈 목록(생성 몫 0)"
        ),
    )
    registry: ArtRef = Field(json_schema_extra=_d("보존 ID v0(id_registry)"))
    registry_v01: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft) 보존 목록 v0.1(pbench final 의 id_registry) — 판 6 §18. 본 학습 명령(sft)은 필수(precheck 가 확인)"
        ),
    )
    blocklist: ArtRef | None = Field(default=None, json_schema_extra=_d("차단목록(blocklist)"))
    blocklist_add: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft) 덧붙는 차단목록(생성 갈래 문항 단위 — 파생 층만, 판 6 §18). 본 학습 명령(sft)은 하나 이상 필수"
        ),
    )
    tokenizer: ArtRef = Field(json_schema_extra=_d("tokenizer_line 산출물(ckpt)"))
    excluded_sources: list[str] = Field(
        default=[], json_schema_extra=_d("config mix.excluded_sources")
    )
    general_ratio: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d("(sft) config sft.general_ratio — 일반 지시 몫(안전 포함, 목표)"),
    )
    general_sources: list[str] = Field(
        json_schema_extra=_d("(sft) config sft.general_sources — 일반 지시 원천 닫힌 목록")
    )
    general_safety: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d("(sft) config sft.general_safety — 안전 몫(전체 대비, 목표)"),
    )
    general_safety_sources: list[str] = Field(
        json_schema_extra=_d("(sft) config sft.general_safety_sources — 안전 원천 닫힌 목록")
    )
    denominator: Literal["records"] = Field(
        json_schema_extra=_d("(sft) config sft.mix.denominator — 몫의 분모(구현 값 records 하나)")
    )
    long_response_max_tokens: int | Literal["none", "pending"] = Field(
        json_schema_extra=_d(
            "(sft) config sft.mix.long_response_max_tokens — 응답 토큰 상한(정수) · none(사람이 고른 「상한 없음」) · pending(거부 — param_value_missing)"
        )
    )
    police_share_min: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d("(sft) config sft.mix.police_share_min — 도메인 안 경찰 몫 하한"),
    )
    police_share_targets: list[str] = Field(
        json_schema_extra=_d(
            "(sft) config sft.mix.police_share_targets — 경찰 몫으로 세는 몫 이름(판정자 = 레코드 task.share_tags)"
        )
    )
    generated_share_max: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d("(sft) config sft.mix.generated_share_max — 도메인 안 생성분 상한"),
    )
    domain_reading_max: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d("(sft) config sft.mix.domain_reading_max — 도메인 안 문서 독해 상한"),
    )
    admin_doc_reading_max: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d(
            "(sft) config sft.mix.admin_doc_reading_max — 도메인 안 행정문서 독해 상한(도메인 건수 기준)"
        ),
    )
    news_mrc_share: Literal["general"] = Field(
        json_schema_extra=_d(
            "(sft) config sft.mix.news_mrc_share — 017 뉴스 MRC 의 갈래(구현 값 general 하나)"
        )
    )
    cpt_qa_overlap: Literal["allowed_with_exposure_count"] = Field(
        json_schema_extra=_d(
            "(sft) config sft.mix.cpt_qa_overlap — 겹침 허용 + 노출 장부(구현 값 하나)"
        )
    )
    safety_refuse_share: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d(
            "(sft) config sft.mix.safety_refuse_share — 안전 몫 안 거절 응답 몫(목표)"
        ),
    )
    domain_sources: list[str] | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft) config sft.mix.domain_sources — 도메인 원천 닫힌 목록(설정에 아직 없음 — null 이면 param_value_missing)"
        ),
    )
    general_source_caps: dict[str, float | None] = Field(
        default={},
        json_schema_extra=_d(
            "(sft) config sft.mix.general_source_caps — 일반 몫 안 원천별 상한(분모 = 일반 몫, 설정에 아직 없음 — Q2-179). 값이 null 인 원천이 있으면 param_value_missing"
        ),
    )
    explanatory_max_share: float = Field(
        ge=0,
        le=1,
        json_schema_extra=_d(
            "(sft) config synth.domain_doc_qa.explanatory_max_share — 생성분 안 설명형 상한(최종 집행)"
        ),
    )
    knowledge_dialog_reference_loss: str = Field(
        json_schema_extra=_d(
            "(sft) config qa.knowledge_dialog_reference_loss — 생산자 기록값 대조만(변환은 trainset 판 2)"
        )
    )
    sft_total_records: int | None = Field(
        ge=1,
        json_schema_extra=_d(
            "(sft) config mix.sft_total_records — 지시학습 총 건수. null 이면 지금 재료의 최대값을 알리고 멈춤(param_value_missing, Q2-176 ①)"
        ),
    )
    sft_max_repeats: int = Field(
        ge=1,
        json_schema_extra=_d("(sft) config mix.sft_max_repeats — 같은 레코드 등장 상한(Q2-176 ②)"),
    )
    share_tolerance: ShareTolerance = Field(
        json_schema_extra=_d("(sft) config mix.share_tolerance — 허용 오차(Q2-177)")
    )
    seed: str | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft) config mix.seed — 고르기·덜어내기 순서의 결정적 seed(설정에 아직 없음 — null 이면 param_value_missing)"
        ),
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra=_d("표본 실행: 입력마다 레코드 id 해시 순 앞 N")
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )
    cfg_mix: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 mix 부분 트리 보기(cache_ignore — §19.3 ②)")
    )
    cfg_replay: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 replay 부분 트리 보기(cache_ignore)")
    )
    cfg_sft: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 sft 부분 트리 보기(cache_ignore)")
    )
    cfg_cpt: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 cpt 부분 트리 보기(cache_ignore)")
    )
    cfg_synth: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 synth 부분 트리 보기(cache_ignore)")
    )
    cfg_rl: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 rl 부분 트리 보기(cache_ignore)")
    )
    cfg_qa: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 qa 부분 트리 보기(cache_ignore)")
    )
    cfg_experiments: dict | None = Field(
        default=None, json_schema_extra=_d("(sft) 설정 experiments 부분 트리 보기(cache_ignore)")
    )


_SFT_ONLY = [k for k in SftParams.model_fields if k not in MixParams.model_fields]


def _union_field(name: str) -> Any:
    """합집합 모델의 sft 전용 칸 — 기본값이 없는 칸은 null 허용 선택 칸으로(cpt·count 는 받지 않음)."""
    f = SftParams.model_fields[name]
    if f.is_required():
        return (f.annotation | None, Field(default=None, json_schema_extra=f.json_schema_extra))
    return (f.annotation, Field(default=f.default, json_schema_extra=f.json_schema_extra))


class _UnionBase(MixParams):
    """명령 셋 합집합의 바탕 — cpt·count 의 필수 칸 가운데 sft 가 받지 않는 것은 선택 칸으로."""

    corpus: list[ArtRef] = Field(
        default=[],
        json_schema_extra={
            "doc": "(cpt·count) 정제 문서(clean_text_jsonl) 참조 목록 — 레시피 순서 = 데이터셋 순서. cpt·count 는 하나 이상 필수(명령별 모델 MixParams)"
        },
    )
    context_to_cpt: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "(cpt·count) config qa.context_to_cpt — false 면 doc_role corpus 만, true 면 corpus·qa_context. cpt·count 는 필수"
        },
    )


#: tool.toml params_model — 세 명령(cpt·count·sft)의 합집합([parameters] 생성용). 실행 검증은 명령별 모델(cpt·count = MixParams, sft = SftParams)
MixToolParams = create_model(
    "MixToolParams",
    __base__=_UnionBase,
    **{k: _union_field(k) for k in _SFT_ONLY},
)
