# SPDX-License-Identifier: Apache-2.0
"""mix 파라미터 — 계약 판 1(docs/tools/mix.md §4). pydantic 이 정본이고 tool.toml [parameters] 는 여기서 생성한다
(`python -m pmodel_mix toolspec --write`). extra="forbid"·frozen, 중첩 모델도 forbid."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema, create_model, model_validator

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
            "doc": '문서 표집 몫(cpt·blend — count 는 1.0 만 받음, blend 는 도메인 문서에만 — 판 8 §27.10). 정제 문서마다 sha256("<doc_sample_seed>:<문서 id>") 앞 8바이트 ÷ 2^64 가 이 값 미만이면 남김. 토크나이저·순서·일꾼 수와 무관해 같은 seed 면 모델이 달라도 같은 문서 집합. 제외 규칙을 먼저 적용한 뒤 표집. 학습 과제(derived)는 표집하지 않음. 기본 1.0 = 표집 없음(산출물 바이트 그대로)'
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
    bench_qa: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft) 13 어절 겹침 대조 재료 — 평가 전용 벤치 반입 qa_jsonl(§35, D2-0654 ④). 덧붙는 차단목록에 eval trainblock 산출이 있으면 필수이고 그 산출의 bench_qa 와 같은 목록"
        ),
    )
    bench_text: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft) bench_qa 반입의 지문 문서(text_jsonl — qa 기록 doc_ref 가 가리킴, §35). 지문이 있는 반입이면 필수"
        ),
    )
    tokenizer: ArtRef = Field(json_schema_extra=_d("tokenizer_line 산출물(ckpt)"))
    leak_list: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft·sft-instruct-start·blend-relevance·rl·near-allow · 판 15 §54) 다섯 평가 몫 지문 목록(eval leakprint 산출 eval_leak_fingerprints — "
            "제어 입력: parents·권리 밖, 실행 열쇠 안). near_block 이 참이면 필수 · near-allow 는 늘 필수. list.json rule = leakprint-1b 만 받음"
        ),
    )
    near_block: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft·sft-instruct-start·blend-relevance·rl · 판 15 §54) 참이면 학습 기록의 사용자 턴(blend-relevance 는 문답 질문)을 지문 목록과 "
            "ndb-1(pbench gen.near_human 사본)로 대조해 적중·대조 불가 기록을 뺌(사유 blocklist · measure mix.near_block). 거짓(기본)이면 "
            "leak_list 를 받지 않고 두 칸이 본문에서 빠짐(판 14 이하 산출 바이트·열쇠 그대로)"
        ),
    )
    excluded_sources: list[str] = Field(
        default=[], json_schema_extra=_d("config mix.excluded_sources")
    )
    general_ratio: Annotated[float, Field(ge=0, le=1)] | Literal["pending"] = Field(
        json_schema_extra=_d(
            "(sft) config sft.general_ratio — 일반 지시 몫(안전 포함, 목표). sft-instruct-start 는 sft.mix.instruct_start_general_ratio(판 9 §31.4 — "
            "pending 이면 param_value_missing)"
        ),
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
        json_schema_extra=_d(
            "(sft) config sft.mix.police_share_min — 경찰 몫 하한(판 9 §31.2 — 분모 = 총 건수). sft-instruct-start 는 sft.mix.instruct_start_police_share_min"
        ),
    )
    police_share_targets: list[str] = Field(
        json_schema_extra=_d(
            "(sft) config sft.mix.police_share_targets — 경찰 몫으로 세는 몫 이름(판정자 = 레코드 task.share_tags)"
        )
    )
    police_share_extra: list[str] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft) config sft.mix.police_share_extra_targets — 경찰 몫으로 더 세는 몫 이름(덧붙임 목록 — 사람 결정 D2-0557 ②, casegen.md §10.1). "
            "경찰 판정 = 레코드 몫 이름 ∩ (기존 목록 ∪ 이 목록), 두 목록이 겹치면 param_invalid. 설정에 키가 없으면 빈 목록"
        ),
    )
    police_statute_ids_path: str | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft) config sft.mix.police_statute_ids_path — 경찰 출제 법령 ID 목록 파일(저장소 뿌리 기준 상대 경로, TSV 첫 열 법령ID 6 자리 — "
            "사람 결정 D2-0628 ①, mix.md §33). 주면 meta.source = law·task.family ∈ {norm, calc}(조문 과제·기간 계산 — §33.6) 기록 가운데 meta.source_doc_id 의 「law:」 뒤 6 자리가 "
            "목록에 있는 것에 가상 몫 이름 law_statute_qa_police 를 붙여 경찰 몫으로 셈(입력 기록은 그대로). null(배선 전)이면 없음 — sha256 과 함께 적음"
        ),
    )
    police_statute_ids_sha256: str | None = Field(
        default=None,
        pattern=r"^(sha256:)?[0-9a-f]{64}$",
        json_schema_extra=_d(
            "(sft) config sft.mix.police_statute_ids_sha256 — 위 목록 파일의 sha256(고정 — 파일이 바뀌면 시작 전 거부). 경로와 함께 적음"
        ),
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
            "(sft) config mix.sft_total_records — 지시학습 총 건수. null 이면 지금 재료의 최대값을 알리고 멈춤(param_value_missing, Q2-176 ①). "
            "sft-instruct-start 는 sft.instruct_start.max_records(목표 건수 — 판 9 §31.4)"
        ),
    )
    response_form: str | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft) config sft.response_form.form — 지시학습 응답 꼴(판 9 §31.5 ③). rationale_then_answer_line 이면 재작성 안 된 객관식·단답 기록을 "
            "거부(response_form_unmet)하고 재작성 입력의 생산자 form 과 대조. null(배선 전)이면 꼴 검사를 하지 않음"
        ),
    )
    sft_max_repeats: int = Field(
        ge=1,
        json_schema_extra=_d("(sft) config mix.sft_max_repeats — 같은 레코드 등장 상한(Q2-176 ②)"),
    )
    # 거름 규칙 넷 sq-1(지시학습 원재료 감사 2026-11-25 §7 — pmodel_mix.sftfilter). 기본값 = 끔(옛 판 거동·실행 본문 바이트 그대로 — 본문에서 빠짐)
    excluded_tasks: dict[str, list[str]] = Field(
        default={},
        json_schema_extra=_d(
            "(sft) config sft.mix.excluded_tasks — 원천(meta.source)마다 뺄 과제 이름(task_name) 목록(사유 excluded_task). "
            "예: precedent·aihub_019 의 reference_articles. 입력에 없는 원천·과제를 적으면 시작 전 거부(param_invalid — 표본 실행은 measure 로만). 기본 빈 표"
        ),
    )
    drop_foreign_script: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft) config sft.mix.drop_foreign_script — 참이면 다시 쓴 응답(meta.rewrite.applied)에서 괄호 속 한자만의 병기(「영(零)」)를 지운 뒤 "
            "가나(가운뎃점 「・」 밖)가 있거나, 당사자 표지(천간 甲乙丙丁…) 밖 한자 가운데 사용자 턴·원 정답 글(meta.qa.answer)에 없는 글자가 있는 "
            "기록을 뺌(사유 foreign_script — mix.md §39.1). 다시 쓰지 않은 원 응답은 대상 밖. 기본 거짓"
        ),
    )
    drop_span_answer_not_in_rationale: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft) config sft.mix.drop_span_answer_not_in_rationale — 참이면 다시 쓴 구간 답(meta.task.form = span)의 마지막 줄 「답: X」 의 X 가 "
            "근거 글에 없는 기록을 뺌(사유 span_answer_not_in_rationale). 기본 거짓"
        ),
    )
    addenda_question_sources: list[str] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft) config sft.mix.addenda_question_sources — 이 원천(meta.source)의 기록 가운데 사용자 질문이 부칙·시행일을 묻는 것을 뺌"
            "(사유 addenda_question). 예: police_manual. 입력에 없는 원천을 적으면 시작 전 거부. 기본 빈 목록"
        ),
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


class Per1k(BaseModel):
    """config cpt.instruction_mix_per_1k_source_tokens — 붙는 글 1,000 토큰당 문답 토큰(구간별, D2-0212 ③)."""

    model_config = _STRICT
    main: float = Field(ge=0)
    anneal: float = Field(ge=0)


class QaTypeCaps(BaseModel):
    """config cpt.qa_type_caps(D2-0213 — 셈 단위 건수 D2-0523): 원천 갈래별 풀 안 꼴 몫 상한."""

    model_config = _STRICT
    per_form_max: float = Field(ge=0, le=1)
    judged_task_like_max: float = Field(ge=0, le=1)
    structural_2hop_max: float = Field(ge=0, le=1)
    model_generated_max: float = Field(ge=0, le=1)


class GroupMember(BaseModel):
    """반복 그룹 표 원소의 둘째 꼴(판 8 — mix.md §27.4, D2-0563 ①): 원천 `source` 의 문서 가운데 정제 문서의 점 경로 `field` 값이 `equals` 와 같은 것만.
    칸이 없는 문서는 「맞지 않음」. 문자열 원소(원천 키 — 그 원천의 문서 전부)보다 구체적이라 이김."""

    model_config = _STRICT
    source: str = Field(min_length=1)
    field: str = Field(min_length=1)
    equals: str | int | float | bool


class EnglishChannel(BaseModel):
    """config replay.english_channel(D2-0082 ②·D2-0119 ③)."""

    model_config = _STRICT
    primary: str
    gutenberg_max_share: float = Field(ge=0, le=1)


#: 판 14(mix.md §46) 중첩 모델 — 설정 열쇠 `class`·`list` 는 파이썬 이름과 겹쳐 별칭으로 받고 별칭으로 냄(본문·설정 대조가 설정 글자 그대로)
_STRICT_ALIAS = ConfigDict(
    extra="forbid", frozen=True, populate_by_name=False, serialize_by_alias=True
)
RelTier = Literal["direct", "indirect", "unrelated"]


class RelClass(BaseModel):
    """관련성 등급 하나(rel-1 — §46.2): 층(직접·간접·무관) · 원문 등장 수(0 = 학습에서 뺌) · 등급 표집 몫(null = run 의 doc_sample_share)."""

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
    """규칙 하나: 원천이 같고 `when` 의 **모든** 칸(정제 문서 점 경로)이 맞으면 등급 `class`."""

    model_config = _STRICT_ALIAS
    source: str = Field(min_length=1)
    when: dict[str, list[str] | RelListRef] = Field(min_length=1)
    class_: str = Field(alias="class", min_length=1)


class Relevance(BaseModel):
    """파라미터 relevance(규칙 rel-1 — mix.md §46.2). 판정자는 원천이 적어 둔 칸만(제목·본문 휴리스틱 없음)."""

    model_config = _STRICT
    classes: dict[str, RelClass] = Field(min_length=1)
    lists: dict[
        str, RelList
    ]  # 넷 다 필수(빈 표는 {}·[] 로 적음) — 생성기(toolgen)가 기본값 집합을 셀 때 사전 기본값을 받지 못함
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


class CrossSourceJudgments(BaseModel):
    """파라미터 cross_source_judgments(규칙 xdup-1 — mix.md §46.3): 남길 원천 하나 · 지울 쪽 원천 목록."""

    model_config = _STRICT
    keeper: str = Field(min_length=1)
    sources: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)

    @model_validator(mode="after")
    def _distinct(self) -> CrossSourceJudgments:
        if self.keeper in self.sources or len(set(self.sources)) != len(self.sources):
            raise ValueError("keeper 가 지울 쪽 sources 에 있거나 sources 에 같은 원천이 둘")
        return self


class FormGroupCap(BaseModel):
    """꼴 묶음 상한(§46.4): 묶음 안 꼴들의 합 건수 몫 ≤ max_share(원천 갈래별 풀 안 — 오차 없음)."""

    model_config = _STRICT
    forms: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    max_share: float = Field(ge=0, le=1)


BLEND_CACHE_IGNORE = ("log_level", *VIEW_PARAMS)
#: 판 14 파라미터 넷(§46.5·§46.10 ①) — 명령 blend-relevance 전용(relevance 필수 · 나머지 선택). blend 는 받지 않음(주면 param_invalid) —
#: 주지 않은(None) 값은 본문에서 빠져 blend 는 판 11 출력·열쇠 그대로
BLEND_V14_PARAMS = ("relevance", "cross_source_judgments", "anneal_qa_share", "qa_form_group_caps")


class BlendParams(BaseModel):
    """blend 명령(본 학습 CPT, 판 7 §19.4.1)의 파라미터(실행 검증용). 값은 모두 레시피가 설정 키에서 넘김(리터럴 금지 — §19.3 ③)."""

    model_config = _STRICT
    corpus: list[ArtRef] = Field(
        min_length=1,
        json_schema_extra=_d(
            "정제 문서(clean_text_jsonl) 참조 목록 — 도메인·되새김(원천 배정은 cpt.epochs_group·replay.channel_sources)"
        ),
    )
    marks: ArtRef | None = Field(default=None, json_schema_extra=_d("prep cross clean_marks"))
    chunks: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(blend) 조각(source_chunks) 참조 목록 — 문답 입력의 조상 조각 산출(조각 잇기 열쇠). 문답을 받으면 필수"
        ),
    )
    qa: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(blend) 생성 문답(synthetic_jsonl — qagen 재거름·판 3.7 이상 산출) 참조 목록"
        ),
    )
    rule_qa: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(blend) CPT 규칙 문답(cpt_qa_jsonl — trainset cpt, 원천마다 하나) 참조 목록 — 레코드 attach 의 조각 뒤에 붙임(판 8 §23·§29)"
        ),
    )
    rephrase: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(blend) 재서술(synthetic_text_jsonl) — 재서술 몫 0 인 동안 주면 거부(rephrase_not_allowed)"
        ),
    )
    registry: ArtRef = Field(json_schema_extra=_d("보존 ID v0(id_registry)"))
    registry_v01: ArtRef | None = Field(default=None, json_schema_extra=_d("보존 목록 v0.1"))
    blocklist: ArtRef | None = Field(default=None, json_schema_extra=_d("차단목록(blocklist)"))
    blocklist_add: list[ArtRef] = Field(default=[], json_schema_extra=_d("덧붙는 차단목록"))
    tokenizer: ArtRef = Field(json_schema_extra=_d("tokenizer_line 산출물(ckpt)"))
    leak_list: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft·sft-instruct-start·blend-relevance·rl·near-allow · 판 15 §54) 다섯 평가 몫 지문 목록(eval leakprint 산출 eval_leak_fingerprints — "
            "제어 입력: parents·권리 밖, 실행 열쇠 안). near_block 이 참이면 필수 · near-allow 는 늘 필수. list.json rule = leakprint-1b 만 받음"
        ),
    )
    near_block: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft·sft-instruct-start·blend-relevance·rl · 판 15 §54) 참이면 학습 기록의 사용자 턴(blend-relevance 는 문답 질문)을 지문 목록과 "
            "ndb-1(pbench gen.near_human 사본)로 대조해 적중·대조 불가 기록을 뺌(사유 blocklist · measure mix.near_block). 거짓(기본)이면 "
            "leak_list 를 받지 않고 두 칸이 본문에서 빠짐(판 14 이하 산출 바이트·열쇠 그대로)"
        ),
    )
    excluded_sources: list[str] = Field(
        default=[], json_schema_extra=_d("config mix.excluded_sources")
    )
    context_to_cpt: bool = Field(json_schema_extra=_d("config qa.context_to_cpt"))
    exclude_surrogate: bool = Field(
        default=False, json_schema_extra=_d("가상 값 문서 제외 비교 분기")
    )
    budget_tokens: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra=_d(
            "(blend) config cpt.budget_tokens — 참고값(판 8 §27.1 — D2-0562: 고정 상한 아님). 값이 있으면 점검표 mix.adequacy.budget_reference 에 「필요 토큰 ÷ 값」 한 줄만, 거부하지 않음. null 이 정상"
        ),
    )
    replay_ratio: float = Field(
        default=0.0,
        ge=0,
        lt=1,
        json_schema_extra=_d("(blend) config cpt.replay_ratio — 되새김 명목 비율"),
    )
    epochs_max: dict[str, int] = Field(
        default={},
        json_schema_extra=_d(
            "(blend) config cpt.epochs_max — 반복 그룹별 원문 등장 수. 0 = 그 그룹 문서를 학습에서 뺌(사람 결정 D2-0575 — 행정규칙 첨부, mix.md §29). blend-relevance 는 받지 않음(§46.10 ①)"
        ),
    )
    epochs_group: dict[str, list[str | GroupMember]] | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend) config cpt.epochs_group — 반복 그룹 → 원소 목록. 원소 = 원천 키(그 원천의 문서 전부) 또는 {source, field, equals}(그 원천에서 정제 문서의 점 경로 칸 값이 같은 문서만 — 판 8 §27.4). blend 필수 · blend-relevance 는 받지 않음(§46.10 ①)"
        ),
    )
    instruction_mix_status: str | None = Field(
        default=None,
        json_schema_extra=_d("(blend) config cpt.instruction_mix_status — measure 에 그대로"),
    )
    instruction_mix_placement: Literal["every_occurrence", "anneal_only"] = Field(
        default="every_occurrence",
        json_schema_extra=_d("(blend) config cpt.instruction_mix_placement — 문답을 붙이는 자리"),
    )
    instruction_mix_per_1k: Per1k | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend) config cpt.instruction_mix_per_1k_source_tokens — 구간별 붙는 글 1,000 토큰당 문답 토큰(상한)"
        ),
    )
    instruction_mix_distinct_per_occurrence: bool = Field(
        default=True,
        json_schema_extra=_d("(blend) config cpt.instruction_mix_distinct_per_occurrence"),
    )
    instruction_mix_max_repeats: int = Field(
        default=1,
        ge=1,
        json_schema_extra=_d(
            "(blend) config cpt.instruction_mix_max_repeats — 같은 문항 등장 상한"
        ),
    )
    instruction_mix_attach_to_rephrase: bool = Field(
        default=True,
        json_schema_extra=_d(
            "(blend) config cpt.instruction_mix_attach_to_rephrase — 재서술 0 이라 값 검사만"
        ),
    )
    instruction_mix_denominator: str = Field(
        default="attached_text_tokens",
        json_schema_extra=_d(
            "(blend) config cpt.instruction_mix_denominator — 구현 값 attached_text_tokens 하나"
        ),
    )
    anneal_share: float = Field(
        default=0.2,
        gt=0,
        lt=1,
        json_schema_extra=_d("(blend) config cpt.anneal_share — 감쇠 구간 = 토큰의 마지막 몫"),
    )
    kci_gate: str = Field(
        default="always", json_schema_extra=_d("(blend) config cpt.kci_gate — 구현 값 always·never")
    )
    qa_answer_render: Literal["span", "span_sentence"] = Field(
        default="span_sentence", json_schema_extra=_d("(blend) config cpt.qa_answer_render — 답 꼴")
    )
    qa_type_caps: QaTypeCaps | None = Field(
        default=None,
        json_schema_extra=_d("(blend) config cpt.qa_type_caps — 원천 갈래별 꼴 몫 상한(건수)"),
    )
    precedent_low_relevance_max_share: float | None = Field(
        default=None,
        ge=0,
        le=1,
        json_schema_extra=_d(
            "(blend) config cpt.precedent_low_relevance_max_share — 판례 그룹 원문 토큰 안 저관련 판례 상한"
        ),
    )
    closed_book_qa: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(blend) config cpt.closed_book_qa — 닫힌 책 문답 cb-1(판 11 §38): 등장마다 원문 문서와 문답 문서를 따로 씀(고르기·양·꼴 몫·구간 경계 그대로). 기본 false = 판 9 동작(params 본문에서 빠짐)"
        ),
    )
    relevance: Relevance | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend-relevance · 판 14 §46.2) config cpt.relevance_pilot.relevance — 과목 관련성 등급 rel-1 {classes{<등급>: {tier, epochs, sample_share}}, lists{<목록>: {names, suffixes}}, "
            "rules[{source, when{<점 경로>: [글…] | {list}}, class}], source_default{<원천>: <등급>}}. blend-relevance 필수(그 명령은 epochs_max·epochs_group 을 받지 않음 — 주면 param_invalid, §46.10 ①). blend 는 받지 않음"
        ),
    )
    cross_source_judgments: CrossSourceJudgments | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend-relevance · 판 14 §46.3) config cpt.relevance_pilot.cross_source_judgments — 원천 간 같은 판결 하나 xdup-1 {keeper, sources}: 지울 쪽 src.판례일련번호 = 남길 쪽 "
            "src.판례정보일련번호로 잇고 사건번호(공백 지움)·선고일(date-norm-1)로 확인. 없으면 본문에서 빠짐"
        ),
    )
    anneal_qa_share: float | None = Field(
        default=None,
        gt=0,
        lt=1,
        json_schema_extra=_d(
            "(blend-relevance · 판 14 §46.4) config cpt.relevance_pilot.anneal_qa_share — 담금질 구간 문답 실현 몫 aqa-1(문답 토큰 ÷ 담금질 구간 토큰, closed_book_qa 참일 때만). "
            "담금질 등장에 먼저 붙이고 목표에서 멈춤 · 이 run 에서 instruction_mix_per_1k.anneal 은 「대체됨」. 실현 < 값 − share_abs 면 share_unmet. 없으면 본문에서 빠짐"
        ),
    )
    qa_form_group_caps: dict[str, FormGroupCap] | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend-relevance · 판 14 §46.4) config cpt.relevance_pilot.qa_form_group_caps — 꼴 묶음 {<묶음>: {forms, max_share}} 합 건수 몫 상한(원천 갈래별 풀 안 — "
            "qa_type_caps 와 같은 자리에서 셈, 오차 없음). 없으면 본문에서 빠짐"
        ),
    )
    rephrase_replace_repeat_share: float = Field(
        default=0.0,
        ge=0,
        le=1,
        json_schema_extra=_d(
            "(blend) config synth.rephrase_replace_repeat_share.core — 구현 값 0 하나"
        ),
    )
    rephrase_epoch_assignment: str | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend) config synth.rephrase_epoch_assignment — 재서술 0 이라 값 검사만"
        ),
    )
    rephrase_min_original_occurrences: int = Field(
        default=1,
        ge=1,
        json_schema_extra=_d(
            "(blend) config synth.rephrase_min_original_occurrences — ≤ 반복 상한 검사만"
        ),
    )
    cpt_forms_removed: list[str] = Field(
        default=[],
        json_schema_extra=_d(
            "(blend) config synth.domain_doc_qa.cpt_forms_removed — 꼴 대응표로 집행"
        ),
    )
    cpt_forms_start_share_zero: list[str] = Field(
        default=[],
        json_schema_extra=_d(
            "(blend) config synth.domain_doc_qa.cpt_forms_start_share_zero — 꼴 대응표로 집행"
        ),
    )
    qa_share_unit: str = Field(
        default="items",
        json_schema_extra=_d("(blend) config synth.qa_share_unit — 구현 값 items 하나(D2-0523)"),
    )
    channel_ratio: dict[str, float] = Field(
        default={}, json_schema_extra=_d("(blend) config replay.channel_ratio — 채널 비율")
    )
    empty_channel: str = Field(
        default="shrink_total",
        json_schema_extra=_d("(blend) config replay.empty_channel — 구현 값 shrink_total 하나"),
    )
    genre_caps: dict[str, float] = Field(
        default={},
        json_schema_extra=_d(
            "(blend) config replay.genre_caps — 장르 판정 표(원천 칸)가 생기기 전에는 한국어 되새김이 있으면 거부"
        ),
    )
    council_max_share: float | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend) config replay.aihub121_council_max_share — 판정 표가 생기기 전에는 121 말뭉치가 있으면 거부"
        ),
    )
    english_channel: EnglishChannel | None = Field(
        default=None,
        json_schema_extra=_d("(blend) config replay.english_channel — 1순위 원천·Gutenberg 상한"),
    )
    channel_sources: dict[str, list[str]] | None = Field(
        default=None,
        json_schema_extra=_d("(blend) config replay.channel_sources — 되새김 채널 → 원천 목록"),
    )
    share_tolerance: ShareTolerance | None = Field(
        default=None, json_schema_extra=_d("config mix.share_tolerance — 허용 오차(Q2-177)")
    )
    seed: str | None = Field(default=None, json_schema_extra=_d("config mix.seed"))
    arm: str | None = Field(
        default=None,
        json_schema_extra=_d(
            "(blend) 대리 갈래 이름(§19.3 ⑤) — 갈래 덮어쓰기는 다음 회차(값을 주면 param_value_not_implemented)"
        ),
    )
    doc_sample_share: float = Field(
        default=1.0,
        gt=0,
        le=1,
        json_schema_extra=_d(
            "문서 표집 몫(cpt·blend — blend 는 도메인 문서에만, 판 8 §27.10). 1.0 = 표집 없음(params 본문에서 빠짐)"
        ),
    )
    doc_sample_seed: str = Field(
        default="mix-sample-1",
        min_length=1,
        json_schema_extra=_d("문서 표집 seed(doc_sample_share 가 1 미만일 때만 뜻이 있음)"),
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra=_d("표본 실행: 입력마다 문서·레코드 id 해시 순 앞 N")
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )
    cfg_mix: dict | None = Field(
        default=None, json_schema_extra=_d("설정 mix 부분 트리 보기(cache_ignore)")
    )
    cfg_replay: dict | None = Field(
        default=None, json_schema_extra=_d("설정 replay 부분 트리 보기(cache_ignore)")
    )
    cfg_sft: dict | None = Field(
        default=None, json_schema_extra=_d("설정 sft 부분 트리 보기(cache_ignore)")
    )
    cfg_cpt: dict | None = Field(
        default=None, json_schema_extra=_d("설정 cpt 부분 트리 보기(cache_ignore)")
    )
    cfg_synth: dict | None = Field(
        default=None, json_schema_extra=_d("설정 synth 부분 트리 보기(cache_ignore)")
    )
    cfg_rl: dict | None = Field(
        default=None, json_schema_extra=_d("설정 rl 부분 트리 보기(cache_ignore)")
    )
    cfg_qa: dict | None = Field(
        default=None, json_schema_extra=_d("설정 qa 부분 트리 보기(cache_ignore)")
    )
    cfg_experiments: dict | None = Field(
        default=None, json_schema_extra=_d("설정 experiments 부분 트리 보기(cache_ignore)")
    )


#: blend 에서 구현된 값(params.implemented — 다른 값은 param_value_not_implemented)
BLEND_IMPLEMENTED = {
    "instruction_mix_denominator": ["attached_text_tokens"],
    "kci_gate": ["always", "never"],
    "qa_share_unit": ["items"],
    "empty_channel": ["shrink_total"],
    "rephrase_replace_repeat_share": [0.0],
}

RL_CACHE_IGNORE = ("log_level", *VIEW_PARAMS)


class RlParams(BaseModel):
    """rl 명령(강화학습 과제·선호 쌍 혼합, 판 7 §19.4.3)의 파라미터(실행 검증용). 값은 레시피가 설정 키에서 넘김(리터럴 금지 — §19.3 ③).
    tokenizer 는 받지 않는다(§19.2 — 보존·차단 넷만): 레코드를 토큰으로 세는 규칙이 없음."""

    model_config = _STRICT
    tasks: list[ArtRef] = Field(
        min_length=1,
        json_schema_extra=_d(
            "(rl) 강화학습 과제(rl_tasks — trainset build 의 원천별 산출) 참조 목록 — 역할 하나에 여러 산출"
        ),
    )
    pairs: list[ArtRef] = Field(
        min_length=1,
        json_schema_extra=_d(
            "(rl) 규칙 선호 쌍(preference_jsonl — trainset build 의 MRC 답 없음 쌍) 참조 목록"
        ),
    )
    pairs_external: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(rl) 외부 선호 쌍(preference_jsonl — smoltalk2 tulu 변환분, 변환기는 아직 없음) 참조 목록. 주면 외부 쌍 몫 상한이 정해져 있어야 함(pending 이면 param_value_missing)"
        ),
    )
    verifier: ArtRef = Field(
        json_schema_extra=_d(
            "(rl) 검증기 묶음(verifier — trainset verifiers) — 과제의 (verifier_ref, verifier_sha256) 가 묶음에 있는지 다시 대조(혼합은 검증기를 실행하지 않음)"
        )
    )
    registry: ArtRef = Field(json_schema_extra=_d("보존 ID v0(id_registry)"))
    registry_v01: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(rl) 보존 목록 v0.1(pbench final 의 id_registry) — 판 6 §18. 본 학습 명령(rl)은 필수(precheck 가 확인)"
        ),
    )
    blocklist: ArtRef | None = Field(default=None, json_schema_extra=_d("차단목록(blocklist)"))
    blocklist_add: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(rl) 덧붙는 차단목록(판 6 §18 — 파생 층만). 본 학습 명령(rl)은 하나 이상 필수"
        ),
    )
    leak_list: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft·sft-instruct-start·blend-relevance·rl·near-allow · 판 15 §54) 다섯 평가 몫 지문 목록(eval leakprint 산출 eval_leak_fingerprints — "
            "제어 입력: parents·권리 밖, 실행 열쇠 안). near_block 이 참이면 필수 · near-allow 는 늘 필수. list.json rule = leakprint-1b 만 받음"
        ),
    )
    near_block: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft·sft-instruct-start·blend-relevance·rl · 판 15 §54) 참이면 학습 기록의 사용자 턴(blend-relevance 는 문답 질문)을 지문 목록과 "
            "ndb-1(pbench gen.near_human 사본)로 대조해 적중·대조 불가 기록을 뺌(사유 blocklist · measure mix.near_block). 거짓(기본)이면 "
            "leak_list 를 받지 않고 두 칸이 본문에서 빠짐(판 14 이하 산출 바이트·열쇠 그대로)"
        ),
    )
    excluded_sources: list[str] = Field(
        default=[], json_schema_extra=_d("config mix.excluded_sources")
    )
    external_preference_max_share: float | Literal["pending"] = Field(
        json_schema_extra=_d(
            "(rl) config rl.external_preference.max_share — 선호 쌍 안 외부 쌍 몫 상한(Q2-087). pending 이면 외부 쌍 입력을 준 실행은 param_value_missing, 안 준 실행은 몫 0"
        ),
    )
    thinking_span_in_loss: bool = Field(
        json_schema_extra=_d(
            "(rl) config rl.external_preference.thinking_span_in_loss — false 면 생각 구간은 학습 신호에서 뺌(마스킹은 학습 도구 rl). 혼합은 쌍 글의 <think> 표시가 짝이 맞는지만 검사"
        )
    )
    seed: str | None = Field(
        default=None,
        json_schema_extra=_d(
            "(rl) config mix.seed — 외부 쌍 상한·노출 열쇠당 과제 상한을 넘을 때 덜어내는 순서의 결정적 seed(null 이면 param_value_missing)"
        ),
    )
    max_tasks_per_exposure_key: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra=_d(
            "(rl) config rl.mix.max_tasks_per_exposure_key — 노출 열쇠(같은 조문·규칙·QA) 하나에서 나온 강화학습 과제 수 상한(D2-0532 ①). "
            "넘으면 그 열쇠의 과제를 sha256(seed:입력␟id) 순 끝에서 덜어냄(장부 exposure_cap). null 이면 param_value_missing"
        ),
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra=_d("표본 실행: 입력마다 레코드 id 해시 순 앞 N")
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )
    cfg_mix: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 mix 부분 트리 보기(cache_ignore)")
    )
    cfg_replay: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 replay 부분 트리 보기(cache_ignore)")
    )
    cfg_sft: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 sft 부분 트리 보기(cache_ignore)")
    )
    cfg_cpt: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 cpt 부분 트리 보기(cache_ignore)")
    )
    cfg_synth: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 synth 부분 트리 보기(cache_ignore)")
    )
    cfg_rl: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 rl 부분 트리 보기(cache_ignore)")
    )
    cfg_qa: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 qa 부분 트리 보기(cache_ignore)")
    )
    cfg_experiments: dict | None = Field(
        default=None, json_schema_extra=_d("(rl) 설정 experiments 부분 트리 보기(cache_ignore)")
    )


# ───────────────────────────── 판 12 — sft-pick · sft-overlay(N3 응답 분포 축, mix.md §42) ─────────────────────────────

OV_CACHE_IGNORE = ("log_level",)


class PickParams(BaseModel):
    """sft-pick(§42.2 — 규칙 pick-1, sft 몫 표집 sft-pick-1 의 사본)의 파라미터. 값은 대조군 sft 파일럿이 읽는 같은 잎(사본 값을 두지 않음)."""

    model_config = _STRICT
    base: ArtRef = Field(
        json_schema_extra=_d(
            "(sft-pick·sft-overlay) 지시학습 혼합(mixed_training_jsonl) 참조 — sft-pick 은 생산자 명령 sft·sft-instruct-start, "
            "sft-overlay 는 그 둘과 sft-pick(표본의 표본·덧씌움의 덧씌움 금지)"
        )
    )
    pick_share: float = Field(
        gt=0,
        le=1,
        json_schema_extra=_d(
            "(sft-pick) config sft.alarm.pilot_share — 고르는 몫(⌈몫 × N⌉ 기록, 1 이상이면 전부). 대조군 sft 파일럿의 records_share 와 같은 잎"
        ),
    )
    pick_seed: int = Field(
        ge=0,
        json_schema_extra=_d(
            '(sft-pick) config cpt.training.schedule.seed — 순서 sha256("<seed>:pick:<id>") 의 씨앗(대조군 sft 의 seed 와 같은 잎)'
        ),
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )


class OverlayParams(BaseModel):
    """sft-overlay(§42.3 — 규칙 ov-2, 판 13 §44)의 파라미터. 경계 재료 여섯·토크나이저는 sft 와 같은 역할 이름."""

    model_config = _STRICT
    base: ArtRef = Field(json_schema_extra=PickParams.model_fields["base"].json_schema_extra)
    swap: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft-overlay) 자기 재작성 산출(selfrw_jsonl — respgen selfrw) 참조. 부모 mixed = base 여야 함. 없으면 덧씌움 없이 되새김만"
        ),
    )
    replay: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d(
            "(sft-overlay) 자기 생성 되새김 산출(general_selfgen_jsonl — respgen selfgen, 원천마다 하나) 참조 목록. 없으면 되새김 없음"
        ),
    )
    registry: ArtRef = Field(json_schema_extra=_d("보존 ID v0(id_registry)"))
    registry_v01: ArtRef = Field(json_schema_extra=_d("(sft-overlay) 보존 목록 v0.1(id_registry)"))
    blocklist: ArtRef = Field(json_schema_extra=_d("(sft-overlay) 차단목록 v0.1(blocklist)"))
    blocklist_add: list[ArtRef] = Field(
        min_length=1, json_schema_extra=_d("(sft-overlay) 덧붙는 차단목록 — 하나 이상")
    )
    bench_qa: list[ArtRef] = Field(
        default=[],
        json_schema_extra=_d("(sft-overlay) 13 어절 겹침 대조 벤치 반입(sft 와 같은 목록)"),
    )
    bench_text: list[ArtRef] = Field(
        default=[], json_schema_extra=_d("(sft-overlay) 그 반입의 지문 문서(text_jsonl)")
    )
    tokenizer: ArtRef = Field(
        json_schema_extra=_d(
            "(sft-overlay) 토큰 셈 보고의 토크나이저(학습 출발 모델 것 — tokenizer_line)"
        )
    )
    allow_ids: ArtRef | None = Field(
        default=None,
        json_schema_extra=_d(
            "(sft-overlay · 판 15 §54.3) 허용 기록 집합(mix near-allow 산출 near_allow_ids — 제어 입력). 주면 base 줄 가운데 허용 밖 id 를 빼고 "
            "되새김 후보 가운데 허용 밖을 몫 채우기 전에 뺌 · allow.json inputs.base·replay = 이 run 의 base·replay 여야 함 · measure mix.near_block. "
            "없으면 판 13·15 출력 그대로"
        ),
    )
    replay_share: float = Field(
        ge=0,
        lt=1,
        json_schema_extra=_d(
            "(sft-overlay) config sft.selfrw.replay_share — 되새김 ÷ 산출 전체. R = 반올림(몫 ÷ (1 − 몫) × N′). 0 = 「재작성만」(되새김 입력을 받지 않음)"
        ),
    )
    replay_weights: dict[str, float] = Field(
        default={},
        json_schema_extra=_d(
            "(sft-overlay) config sft.selfrw.replay_weights — 되새김 원천(meta.source) → 비중(합 1). 되새김이 있으면 replay 입력의 원천 집합과 같아야 함"
        ),
    )
    seed: str = Field(
        min_length=1,
        json_schema_extra=_d(
            '(sft-overlay) config mix.seed — 되새김 후보 순서 sha256("ov:<seed>:<id>") 의 씨앗'
        ),
    )
    share_tolerance: ShareTolerance = Field(
        json_schema_extra=_d(
            "(sft-overlay) config mix.share_tolerance — replay 몫 행의 허용 오차(share_abs)"
        )
    )
    drop_foreign_script: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft-overlay) config sft.mix.drop_foreign_script — 참이면 새 응답(덧씌운 기록·되새김)의 외국 문자 혼입을 sq-1 규칙으로 재검"
        ),
    )
    drop_span_answer_not_in_rationale: bool = Field(
        default=False,
        json_schema_extra=_d(
            "(sft-overlay) config sft.mix.drop_span_answer_not_in_rationale — 참이면 새 구간 답 응답의 답이 근거 글에 없는지 sq-1 규칙으로 재검"
        ),
    )
    rationale_min_share: float | None = Field(
        default=None,
        gt=0,
        le=1,
        json_schema_extra=_d(
            "(sft-overlay · 판 15 §52) config sft.selfrw.rationale_min_share — 풀이 몫 규칙 rsn-share-1 의 하한: 답 줄 기록 가운데 풀이 글"
            "(마지막 답 줄을 뺀 글)이 32 토큰 이상인 몫 < 값이면 사후 검사 mix.rationale_share 가 share_unmet 으로 멈춤(산출 없음). "
            "없으면(null) 보고만(measure mix.overlay.rationale) — 본문에서 빠져 판 13 열쇠 그대로"
        ),
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )


#: 판 15 파라미터(§52.3) — sft-overlay 선택 칸. 주지 않은(None) 값은 본문에서 빠져 판 13 출력·열쇠 그대로(ovmix.contract_of)
OVERLAY_V15_PARAMS = ("rationale_min_share", "allow_ids")  # allow_ids = §54.3(MX-ndb)


class NearAllowParams(BaseModel):
    """near-allow(판 15 §54.3 — 두 교사 갈래 공통 허용 기록 집합)의 파라미터. 사용자 턴만 보므로 응답·토크나이저를 받지 않음."""

    model_config = _STRICT
    base: ArtRef = Field(json_schema_extra=PickParams.model_fields["base"].json_schema_extra)
    replay: list[ArtRef] = Field(
        default=[],
        json_schema_extra=OverlayParams.model_fields["replay"].json_schema_extra,
    )
    leak_list: ArtRef = Field(
        json_schema_extra=_d("(near-allow) 다섯 평가 몫 지문 목록(eval_leak_fingerprints) — 필수")
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )


class SwapPlanParams(BaseModel):
    """swap-plan(판 16 §55.2 — 규칙 gswap-2): 기준 혼합 + qgen SFT 응답 기록 + 지문 목록 + 학생 토크나이저 → 교체 계획(mix_swap_plan)."""

    model_config = _STRICT
    base: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-plan·swap-apply · 판 16 §55.2) 기준 혼합(mixed_training_jsonl — 대조군이 이미 학습한 mix 산출 하나, 생산자 mix). "
            "기준 혼합의 measure mix.near_block.list_content_id 가 이 run 의 leak_list 와 같아야 학습 전 판정 ok"
        )
    )
    gen_swap: list[ArtRef] = Field(
        min_length=1,
        json_schema_extra=_d(
            "(swap-plan·swap-apply) 교체로 들어갈 후보 — respgen qanswer 산출(qgen_sft_jsonl, mode sft) 참조 목록(원천마다 하나)"
        ),
    )
    leak_list: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-plan) 다섯 평가 몫 지문 목록(eval_leak_fingerprints — 제어 입력, 필수). 후보 사용자 턴에 ndb-1 — 적중은 후보에서 뺌"
        )
    )
    tokenizer: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-plan·swap-apply) 학생 토크나이저(tokenizer_line — 기준 혼합을 학습한 run 의 init 과 같은 판). 층 토큰 맞춤·풀이 몫 토큰 셈"
        )
    )
    gen_swap_share: float | None = Field(
        gt=0,
        le=1,
        json_schema_extra=_d(
            "(swap-plan) config sft.selfrw.gen_swap_share — 층마다 교체 수 n_s = min(반올림(몫 × 층 기준 답 줄 수), 층 후보 수). "
            "사람 값 — null 이면 시작하지 않음(param_value_missing)"
        ),
    )
    gen_swap_token_tol: float = Field(
        ge=0,
        lt=1,
        json_schema_extra=_d(
            "(swap-plan·swap-exposure) config sft.selfrw.gen_swap_token_tol — 층별 총 렌더 토큰 차 허용(|Δ| ÷ 빠질 기록 토큰). "
            "swap-plan 학습 전 판정과 swap-exposure 학습 뒤 판정이 같은 값(swap-exposure 는 plan.token_tol 과 같아야 함)"
        ),
    )
    gen_swap_seed: int = Field(
        ge=0,
        json_schema_extra=_d(
            '(swap-plan) config sft.selfrw.gen_swap_seed — 교체 자리·짝 순서 sha256("gswap:<seed>:<id>") 의 씨앗'
        ),
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )


class SwapApplyParams(BaseModel):
    """swap-apply(판 16 §55.2): 계획의 짝대로 기준 혼합의 교체 자리 기록만 qgen 기록으로 바꾼 처리군 혼합(mixed_training_jsonl)."""

    model_config = _STRICT
    base: ArtRef = Field(json_schema_extra=SwapPlanParams.model_fields["base"].json_schema_extra)
    swap_plan: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-apply·swap-exposure · 판 16 §55.2) 교체 계획(mix_swap_plan — mix swap-plan 산출 · 입력 역할 이름은 산출 역할 plan 과 다름 — D2-1122). "
            "swap-apply 는 plan.json pre_status = ok 일 때만 산출"
        )
    )
    gen_swap: list[ArtRef] = Field(
        min_length=1, json_schema_extra=SwapPlanParams.model_fields["gen_swap"].json_schema_extra
    )
    control_trained: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-apply·swap-exposure · 판 16 §55.2) 대조군 = 기존 학습 run 을 판정 저장점(final)과 함께 돌린 sft trained-ids(sft_trained_ids). "
            "swap-apply 시작 전 inputs.control_link: ids.json.records_content_id = plan.base.content_id · checkpoint.role = final"
        )
    )
    tokenizer: ArtRef = Field(
        json_schema_extra=SwapPlanParams.model_fields["tokenizer"].json_schema_extra
    )
    rationale_min_share: float | None = Field(
        default=None,
        gt=0,
        le=1,
        json_schema_extra=_d(
            "(swap-apply · 판 16 §55.2 「풀이 몫」) config sft.selfrw.rationale_min_share — 처리군 혼합의 rsn-share-1 하한(sft-overlay 와 같은 함수). "
            "null 이면 보고만(measure mix.overlay.rationale)"
        ),
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )


class SwapExposureParams(BaseModel):
    """swap-exposure(판 16 §55.2 — 규칙 gswap-exp-2, 읽기 전용): 계획 + 두 trained-ids + 처리군 혼합 → 층별 실제 노출량·비교 성립(mix_swap_exposure)."""

    model_config = _STRICT
    swap_plan: ArtRef = Field(json_schema_extra=SwapApplyParams.model_fields["swap_plan"].json_schema_extra)
    control_trained: ArtRef = Field(
        json_schema_extra=SwapApplyParams.model_fields["control_trained"].json_schema_extra
    )
    treatment_trained: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-exposure) 처리군 학습 run 을 같은 저장점 역할과 함께 돌린 sft trained-ids(sft_trained_ids) — records_content_id = treatment"
        )
    )
    treatment: ArtRef = Field(
        json_schema_extra=_d(
            "(swap-exposure) 처리군 혼합(swap-apply 산출 mixed_training_jsonl) — measure mix.gen_swap.plan_content_id = plan"
        )
    )
    gen_swap_token_tol: float = Field(
        ge=0, lt=1, json_schema_extra=SwapPlanParams.model_fields["gen_swap_token_tol"].json_schema_extra
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_d("진행 줄의 자세함(cache_ignore)")
    )


_SWAP_MODELS = (SwapPlanParams, SwapApplyParams, SwapExposureParams)


_SFT_ONLY = [k for k in SftParams.model_fields if k not in MixParams.model_fields]
_BLEND_ONLY = [
    k
    for k in BlendParams.model_fields
    if k not in MixParams.model_fields and k not in SftParams.model_fields
]
_RL_ONLY = [
    k
    for k in RlParams.model_fields
    if k not in MixParams.model_fields
    and k not in SftParams.model_fields
    and k not in BlendParams.model_fields
]
_OV_ONLY = [
    k
    for k in (*PickParams.model_fields, *OverlayParams.model_fields)
    if k not in MixParams.model_fields
    and k not in SftParams.model_fields
    and k not in BlendParams.model_fields
    and k not in RlParams.model_fields
]
_OV_MODEL = {k: (PickParams if k in PickParams.model_fields else OverlayParams) for k in _OV_ONLY}
#: 판 16 §55.2 — 교체 갈래 셋의 전용 칸(앞 모델들에 없는 것만 — base·leak_list·tokenizer·rationale_min_share 는 앞 칸을 그대로 씀)
_SWAP_ONLY = {
    k: m
    for m in _SWAP_MODELS
    for k in m.model_fields
    if k not in MixParams.model_fields
    and k not in SftParams.model_fields
    and k not in BlendParams.model_fields
    and k not in RlParams.model_fields
    and k not in _OV_MODEL
    and k not in PickParams.model_fields
}


def _union_field(name: str, model: Any = None) -> Any:
    """합집합 모델의 sft·blend 전용 칸 — 기본값이 없는 칸은 null 허용 선택 칸으로(cpt·count 는 받지 않음)."""
    f = (model or SftParams).model_fields[name]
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
    **{k: _union_field(k, BlendParams) for k in _BLEND_ONLY},
    **{k: _union_field(k, RlParams) for k in _RL_ONLY},
    **{k: _union_field(k, _OV_MODEL[k]) for k in dict.fromkeys(_OV_ONLY)},
    **{k: _union_field(k, m) for k, m in _SWAP_ONLY.items()},
)
