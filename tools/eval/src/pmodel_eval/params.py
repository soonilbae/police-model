# SPDX-License-Identifier: Apache-2.0
"""eval 파라미터(계약 판 1 — docs/tools/eval.md §4 · 문항 꼴 표지 §18.4 · 떼어 둔 몫 평가 묶음 §21.3 · 최종 평가 품질 확인 §24). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

여섯 명령(evaluate·forms·formcheck·heldsuite·qcsheet·qcapply)의 합집합 한 모델이다. 명령마다 필요한 칸은 precheck 가 검사한다(필수 칸도 모델 위에서는
선택 — verdict·trainset 의 선례). 모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)


#: qcsheet·qcapply 전용 칸(eval.md §24) — 다른 명령의 정체성·입력에 들지 않음(evaluate params_for_identity 가 뺌, 다른 명령은 주면 param_invalid)
QC_SHEET_KEYS = (
    "scope",
    "qc_seed",
    "exam_qa",
    "exam_text",
    "law_ref",
    "gate_ids",
    "gate_ids_sha256",
    "final_heldout_sources",
    "held",
    "bench_qa",
    "bench_text",
    "units",
    "calc_sample_per_rule",
)
QC_APPLY_KEYS = ("judged_sheet", "held", "review", "bench")
QC_ONLY_KEYS = tuple(dict.fromkeys((*QC_SHEET_KEYS, *QC_APPLY_KEYS)))
#: validity 전용 칸(eval.md §27.3) — 다른 명령의 정체성·입력에 들지 않음(evaluate params_for_identity 가 뺌, 다른 명령은 주면 param_invalid)
VALIDITY_ONLY_KEYS = ("likelihood", "generation", "validity", "row")
#: probe 전용 칸(망각 문항 — eval.md §30) — 다른 명령의 정체성·입력에 들지 않음(evaluate params_for_identity 가 뺌, 다른 명령은 주면 param_invalid)
PROBE_ONLY_KEYS = ("watch", "dev")
#: trainblock 전용 칸(외부 벤치 차단 목록 — eval.md §21.2.3 · §34) — 다른 명령의 정체성·입력에 들지 않음. 입력 bench_qa 는 qcsheet 와 같은 칸(QC_SHEET_KEYS)
TRAINBLOCK_ONLY_KEYS = ("suites",)
#: leakprint 전용 칸(다섯 평가 몫 지문 목록 — eval.md §48) — 다른 명령의 정체성·입력에 들지 않음. 열린 개발 묶음 입력은 probe 와 같은 칸 dev(PROBE_ONLY_KEYS)
LEAKPRINT_ONLY_KEYS = ("near_index",)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class SheetPerStratum(BaseModel):
    model_config = _STRICT
    case: int = Field(ge=0)
    other: int = Field(ge=0)


class FormsCriteria(BaseModel):
    """통과 기준(config eval.item_forms.criteria) — 값이 null 이면 그 기준은 아직 정해지지 않음(meets 가 null 이 될 수 있음)."""

    model_config = _STRICT
    pooled_precision_wilson_lo_min: float | None = Field(default=None, ge=0, le=1)
    precision_min: float | None = Field(default=None, ge=0, le=1)
    miss_max: float | None = Field(default=None, ge=0, le=1)


class BaseWindow(BaseModel):
    """기한 계산 평가 창(config eval.held_suites.deadline.base_window) — 날짜 글 YYYY-MM-DD. 키 이름이 from·to 라 파이썬 이름에 별칭."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )
    date_from: str = Field(alias="from", pattern=r"^\d{4}-\d{2}-\d{2}$")
    date_to: str = Field(alias="to", pattern=r"^\d{4}-\d{2}-\d{2}$")


class HeldDeadline(BaseModel):
    """config eval.held_suites.deadline 사본(docs/tools/eval.md §21.7)."""

    model_config = _STRICT
    base_window: BaseWindow
    per_rule: int = Field(ge=1)


class HeldRuleCalc(BaseModel):
    """config trainset.rule_calc 사본(값의 집 하나 — eval.md §21.3.2 ⑥). per_rule_max 는 trainset 의 학습 과제 상한이라 이 도구는 쓰지 않음(받기만 — 정체성에서 뺌)."""

    model_config = _STRICT
    per_rule_max: int | None = Field(default=None, ge=1)
    reviewers: int | None = Field(default=None, ge=1)
    filled_path: str | None = None
    filled_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class ItemFormsConfig(BaseModel):
    """config eval.item_forms 사본(docs/tools/eval.md §18.12 — 사람 결정 D2-0501 ②)."""

    model_config = _STRICT
    sheet_per_stratum: SheetPerStratum
    sheet_per_task: int = Field(ge=0)
    criteria: FormsCriteria | None = None
    polqa_first: bool = True
    judgments_path: str | None = None
    judgments_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class QcUnit(BaseModel):
    """config eval.final_qc.bench.units.<벤치> 의 원소 하나(docs/tools/eval.md §24.7 ② — 판정 단위).
    subsets = 이 단위에 드는 반입 하위 칸(metadata.subset) 값 목록 — null 이면 그 원천의 모든 기록(그때 단위는 하나뿐)."""

    model_config = _STRICT
    unit: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    mode: Literal["sample", "full"]
    n: int | None = Field(default=None, ge=1)
    stratified_n: int | None = Field(default=None, ge=1)
    subsets: list[str] | None = Field(default=None, min_length=1)


class QcReview(BaseModel):
    """config eval.final_qc.review.<범위 키>(§24.13) — 두 판정 파일·열람 장부의 자리와 sha256. 경로는 정체성 밖(sha 가 고정)."""

    model_config = _STRICT
    filled_path: str | None = None
    filled_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    access_path: str | None = None
    access_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    judges: int = Field(default=2, ge=2, le=2)


class QcBench(BaseModel):
    """config eval.final_qc.bench 의 단위 판정 칸(§24.4.5 ④) — bench 범위 qcapply 만."""

    model_config = _STRICT
    defect_upper_max: float = Field(gt=0, le=1)
    defect_rule: Literal["agreed", "not_adopted"]
    stages: list[int] = Field(min_length=1)


class ServedThinking(BaseModel):
    """등록부 선언 thinking(끝점 채점 §44.2 — 끄는 법은 off_method = template_kwarg 이고 chat_template_kwargs[off_value] = false 만)."""

    model_config = _STRICT
    default: str | None = None
    off_method: str | None = None
    off_value: str | None = None
    reasoning_channel: Literal["separate"] | None = None

    @field_validator("default", mode="before")
    @classmethod
    def _bool_default(cls, v: Any) -> Any:
        # YAML 의 따옴표 없는 on·off 는 참·거짓 — 문자열로 받아 시작 전 검사가 안내하게(respgen 등록부 항목과 같은 처리)
        return {True: "<true>", False: "<false>"}[v] if isinstance(v, bool) else v


class ServedTokenizer(BaseModel):
    model_config = _STRICT
    repo: str | None = None
    revision: str | None = None
    doc_sep_token: str | None = None


class ServedDims(BaseModel):
    model_config = _STRICT
    hidden: int | None = None
    layers: int | None = None
    heads: int | None = None
    kv_heads: int | None = None
    intermediate: int | None = None
    max_seq: int | None = None


class ServedModel(BaseModel):
    """끝점 채점(eval.md §44.2) — 레시피 each_model(use: baseline)이 파라미터 model 에 넣는 등록부 항목 + name·use(config base_model.models.<이름>).
    spine 은 이 name 과 같은 pmodel.toml [endpoints."<이름>"] 이 있으면 env PMODEL_ENDPOINT 를 줌(runner `_endpoint_env`). 칸 꼴은 등록부 공통(respgen ModelEntry 와 같음)."""

    model_config = _STRICT
    repo: str | None = None
    revision: str | None = None
    kind: str | None = None
    params_b: float | None = None
    family: str | None = None
    instruct_pair: str | None = None
    arch: str | None = None
    chat_template: str | None = None
    thinking: ServedThinking | None = None
    released: str | None = None
    license: str | None = None
    actions: dict[str, str] | None = None
    dims: ServedDims | None = None
    init_seed: int | None = None
    tokenizer: ServedTokenizer | None = None
    chat_template_kwargs: dict[str, Any] | None = None
    request_fields: dict[str, Any] | None = None
    reasoning_channel: Literal["separate"] | None = None
    name: str = Field(min_length=1)
    use: str = Field(min_length=1)


class PublicRef(BaseModel):
    """config eval.validity.public_reference 의 항목(§27.4) — 원문(기술 보고서·카드)에서 직접 읽은 공개 점수. 보고만(관문 아님)."""

    model_config = _STRICT
    model: str = Field(min_length=1)
    bench: str = Field(min_length=1)
    value: float = Field(ge=0, le=1)
    condition: dict[str, Any]
    source: str = Field(min_length=1)


class ValidityConfig(BaseModel):
    """config eval.validity(§27.3 — 사람 결정 D2-0579 [3]) — 하네스 타당성 관문의 값."""

    model_config = _STRICT
    chance_margin_pp: float = Field(ge=0)
    position_margin_pp: float = Field(ge=0)
    render_gap_pp: float = Field(ge=0)
    denominator: Literal["all_items"]
    public_reference: list[PublicRef] = Field(default_factory=list)


class EvalParams(BaseModel):
    model_config = _STRICT
    suite: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가 묶음 eval_suite 참조 {ref, content_id, path} — spine 이 넣음. evaluate 필수(없으면 param_invalid), forms·formcheck 는 받지 않음"
        },
    )
    model: ArtRef | ServedModel | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가할 checkpoint_hf 참조 — model·model_native 가운데 정확히 하나. 끝점 채점(engine = openai_http — eval.md §44)은 입력 대신 "
            "레시피 each_model(use: baseline)이 넣는 등록부 항목 + name·use(spine 이 그 이름의 끝점 env PMODEL_ENDPOINT 를 줌)"
        },
    )
    model_native: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가할 checkpoint_native(꼴 hf) 참조 — model·model_native 가운데 정확히 하나"
        },
    )
    model_base: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "비병합 채점의 기반 checkpoint_hf(·checkpoint_native) 참조(eval.md §42) — evaluate 는 adapter·adapter_check 와 셋이 함께, "
            "adaptercheck 는 model_native 의 init. 없으면 resolved params 본문에서 빠짐"
        },
    )
    adapter: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "비병합 채점할 LoRA 어댑터 lora_adapter 참조(eval.md §42) — model_base·adapter_check 와 셋이 함께. 결과 model_content_id = 이 content_id. "
            "없으면 resolved params 본문에서 빠짐"
        },
    )
    adapter_check: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "비병합 채점 동일성 점검 adapter_check 참조(eval adaptercheck 산출 — 같은 엔진 판·구조·랭크·대상 규칙에서 pass) — model_base·adapter 와 셋이 함께. "
            "없으면 resolved params 본문에서 빠짐"
        },
    )
    adapter_scale: float | None = Field(
        default=None,
        gt=0.0,
        le=1.0,
        json_schema_extra={
            "doc": "어댑터 배율 α(0 < α ≤ 1 — y = W x + α · (alpha ÷ r) · B (A x), eval.md §42). null = 1.0 이고 resolved params 본문에서 빠짐. "
            "비병합(model_base·adapter·adapter_check)에서만 줌"
        },
    )
    engine: Literal["hf", "vllm", "openai_http"] = Field(
        default="hf",
        json_schema_extra={
            "doc": "추론 엔진 — 보기 문자 우도(letter_likelihood)는 hf, 생성 채점(generate_parse — render-7)은 vllm(이미지 infer-vllm). "
            "adaptercheck 는 vllm 만(빠지거나 hf 면 param_invalid — 실행 이미지를 이 값으로 고르므로 infer-vllm 이어야 우도·생성이 다 돎). "
            "openai_http = 끝점 채점(eval.md §44 — 우리 서버가 서빙하는 등록부 모델의 채팅 API, render-7c · 이 기계 주소만 · evaluate 만, config eval.generation.engine_served)",
            "implemented": ["hf", "vllm", "openai_http"],
        },
    )
    scoring: list[Literal["letter_likelihood", "generate_parse"]] = Field(
        default=["letter_likelihood"],
        min_length=1,
        json_schema_extra={
            "doc": "채점 형식(사전 등록 형식 가운데) — 실행 하나에 하나: letter_likelihood(보기 문자 우도 — render-1·render-2) 또는 generate_parse(채팅 틀 생성 + 마지막 「답:」 줄 — render-7·extract-2, 채팅 틀 선언 from_tokenizer 체크포인트만, eval.md §27.2)",
            "implemented": ["letter_likelihood", "generate_parse"],
        },
    )
    position: Literal["balanced_cyclic", "random_once", "pride"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정답 위치 편향 처리(config bench.mcq_position) — 채점 몫 = 보기 순환. evaluate 필수",
            "implemented": ["balanced_cyclic"],
        },
    )
    condition: Literal["closed", "fewshot", "rag"] = Field(
        default="closed",
        json_schema_extra={
            "doc": "평가 조건 — 도구가 정함: fewshot_k·shots 가 둘 다 있으면 fewshot, 둘 다 없으면 closed(닫힌 책·0-shot), 한쪽만 있으면 param_invalid. rag 는 쓰지 않음(D2-0204)",
            "implemented": ["closed", "fewshot"],
        },
    )
    thinking: Literal["off", "on"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "생성 채점의 생각 모드 — null·off = 끔(주 채점, D2-0579 [6]), on = 켬(보조 표 — 출력 상한 GEN_MAX_THINK_V1, eval.md §27.6). 우도 채점에는 주지 않음. null·off 면 resolved params 본문에서 빠짐"
        },
    )
    batch_invariant: Literal["required", "best_effort"] = Field(
        default="required",
        json_schema_extra={
            "doc": "생성 채점 엔진의 배치 불변 계산 모드 정책(eval.md §39) — required(기본) = 반드시 켬, 엔진이 이 모델 구조는 지원하지 않는다고 하면 engine_batch_invariant_unsupported 로 멈춤 · "
            "best_effort = 그 경우에만 끄고 재며 bundle.json batch_invariant·measures eval.determinism 에 「배치 불변 아님」과 엔진 글을 적음(측정 전용 단계만 — 학습·연구 갈래 측정은 required). "
            "생성 채점(generate_parse)에만 줌. required 면 resolved params 본문에서 빠짐"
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
    bootstrap_n: int | None = Field(
        default=None,
        ge=100,
        json_schema_extra={"doc": "부트스트랩 반복 수(config eval.bootstrap_n). evaluate 필수"},
    )
    ci_seed: int = Field(default=0, ge=0, json_schema_extra={"doc": "부트스트랩 시드"})
    forms: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "문항 꼴 표지 산출 item_forms 참조 {ref, content_id, path} — spine 이 넣음. evaluate 는 선택(있으면 결과 줄에 표지·bundle 에 하위 점수 subscores, 없으면 바이트 그대로 — eval.md §18.6), formcheck 는 필수"
        },
    )
    qc: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "evaluate 의 선택 입력 — 최종 평가 품질 확인 제외 목록 qc_exclusions 참조들(판 고정 @v<N>, eval.md §24.9.1). 있으면 목록 원천의 문항을 정책대로 빼 bundle dropped_items(qc_excluded·qc_unchecked)로 셈, 없으면 결과 바이트 그대로. probe·watchsuite 도 같은 정책으로 받음(장부 qc_excluded·qc_unchecked). 그 밖 명령에는 주지 않음"
        },
    )
    qa: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "forms·leakprint 의 입력 — 반입 산출 qa_jsonl 참조들(forms: 기출 2022~2025·2026 반입·KBL·KCL · leakprint: 열린 개발 묶음 둘을 지은 원 반입 — 접기 전 원 질문, 각 묶음 suite.json 의 external 과 같은 판(eval.md §50.1), 글은 읽기만). forms·leakprint 필수"
        },
    )
    pool: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "forms 의 선택 입력 — 확인 시트 후보가 될 열린(easy·main) 평가 묶음 eval_suite 참조들. 봉인 tier 를 주면 sheet_pool_sealed. 없으면 시트를 만들지 않음"
        },
    )
    sheet: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "formcheck 의 입력 — 사람이 채울 시트 form_sheet 참조 {ref, content_id, path}. formcheck 필수"
        },
    )
    item_forms: ItemFormsConfig | None = Field(
        default=None,
        json_schema_extra={
            "doc": "문항 꼴 표지 설정(config eval.item_forms) — forms 는 시트 층 크기(sheet_per_stratum·sheet_per_task), formcheck 는 통과 기준·양식 자리(criteria·polqa_first·judgments_path·judgments_sha256)를 읽음"
        },
    )
    forms_seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "forms 의 시트 뽑기 시드(도구 기본값 0 — 바꾸면 새 시트, eval.md §18.4). evaluate·formcheck 에는 주지 않음"
        },
    )
    task: Literal["case", "law_basis", "issue", "grounding", "prec_articles", "deadline"] | None = (
        Field(
            default=None,
            json_schema_extra={
                "doc": "heldsuite 의 과제(config eval.held_suites.task_ids 의 배선 값, eval.md §21.3.2) — heldsuite 필수. 과제마다 받는 입력 역할이 정해져 있음(precheck inputs.task_roles)",
                "implemented": [
                    "case",
                    "law_basis",
                    "issue",
                    "grounding",
                    "prec_articles",
                    "deadline",
                ],
            },
        )
    )
    seed: int | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "heldsuite 표본 씨앗(config eval.held_suites.seed) — 층 안 순서 = sha256(held:<과제>:<seed>:<문항 id>). 표본을 고르는 과제(law_basis·issue·grounding·prec_articles)와 deadline(후보 순서 sha256(calc-eval:<seed>:…))은 필수, case 는 주지 않음(288 전부)"
        },
    )
    size: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "heldsuite 규모(config eval.held_suites.size) — 적격 문항이 이보다 적으면 held_short(조용히 적게 내지 않음). 표본을 고르는 과제는 필수, case·deadline 은 주지 않음(deadline 규모 = 채택 규칙 수 × deadline.per_rule)"
        },
    )
    strata: list[str] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "heldsuite 층 순서(config eval.held_suites.strata.<과제>) — 앞 층부터 채움. 그 과제의 층 이름 전부를 한 번씩(law_basis: aihub_criminal·aihub_admin, issue·grounding: criminal·other, prec_articles: time_split·other). case·deadline 은 주지 않음"
        },
    )
    registry: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite 의 보존 목록 id_registry 참조(판 고정 @v<N> — eval.md §21.3.1). 레코드·문서 재료를 고르는 기준(제어 — 권리 싣지 않음)"
        },
    )
    case_qa: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite case 의 019 반입 qa_jsonl 참조 — 보존 목록을 지은 판이어야 함(inputs.registry_qa_lineage)"
        },
    )
    law_qa: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite law_basis 의 법령 문답 반입 qa_jsonl 참조들(형사법·행정법 — 입력마다 원천 하나)"
        },
    )
    law_train: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite law_basis 의 trainset 지시학습 산출 sft_jsonl 참조들(제어 — law_qa 마다 그 반입을 qa 부모로 가진 산출 하나, resolved_config 의 registry_final 이 이 보존 목록 판: inputs.law_train_pin)"
        },
    )
    statute: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite law_basis 의 법령 정제 clean_text_jsonl 참조 — 보존 조 단위의 문서 id 를 법령 이름으로 읽고 정답 조를 찾는 재료"
        },
    )
    prec: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite prec_articles 의 판례 정제 clean_text_jsonl 참조 — 보존 문서 단위의 판시사항·참조조문 구간"
        },
    )
    issue_qa: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite issue·grounding 의 115 반입 qa_jsonl 참조 — 보존 목록을 지은 판이어야 함(inputs.registry_qa_lineage)"
        },
    )
    passage: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite issue·grounding 의 115 정제 clean_text_jsonl 참조 — 지문 문서(정답 구간을 뺀 글이 프롬프트의 지문)"
        },
    )
    exclude_suite: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite grounding 의 쟁점 판단 묶음 held_suite 참조(제어 — 같은 기록을 두 과제에 쓰지 않음, 같은 보존 목록·115 반입으로 지은 issue 묶음: inputs.exclude_suite_match)"
        },
    )
    calc_sft: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite deadline 의 trainset 법령 run 지시학습 산출 sft_jsonl 참조(제어 — 판 고정, 학습 프롬프트·(규칙, 기산일)과 겹치지 않음을 셈)"
        },
    )
    calc_rl: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite deadline 의 같은 run 강화학습 산출 rl_tasks 참조(제어 — 판 고정)"
        },
    )
    calc_sheet: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite deadline 의 trainset 규칙표 판정 시트 audit_sheet 참조(제어 — calc_sft·calc_rl 의 resolved_config 입력 참조 calc_sheet 와 같은 판: inputs.calc_sheet_pin)"
        },
    )
    deadline: HeldDeadline | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite deadline 설정(config eval.held_suites.deadline — base_window{from, to}·per_rule). deadline 필수, 다른 과제는 주지 않음"
        },
    )
    rule_calc: HeldRuleCalc | None = Field(
        default=None,
        json_schema_extra={
            "doc": "heldsuite deadline 의 규칙 채택 판정 파일(config trainset.rule_calc 그대로 — filled_path·filled_sha256·reviewers; per_rule_max 는 받기만 하고 정체성에서 뺌). deadline 필수"
        },
    )
    scope: Literal["polqa", "held", "bench"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet 의 범위(config eval.final_qc.scope_ids 의 배선 값, eval.md §24.7) — qcsheet 필수. 범위마다 받는 입력 역할이 정해져 있음(precheck inputs.scope_roles)",
            "implemented": ["polqa", "held", "bench"],
        },
    )
    qc_seed: str | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "qcsheet 의 행 순서·표본 씨앗(config eval.final_qc.seed — 글 값) — 행 순서 = sha256(fqc:<범위>:<seed>:<문항 id>). qcsheet 필수(heldsuite 의 정수 seed 와 다른 칸). probe·watchsuite 는 MMLU-Pro 층화 씨앗으로 같은 값(같은 2,000) — watchsuite 는 층화 원천(MMLU-Pro)이면 필수"
        },
    )
    exam_qa: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet polqa 의 기출 반입 qa_jsonl 참조들(2022~2025 반입·2026 반입 — 판 고정 @v<N>, 글을 실음)"
        },
    )
    exam_text: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet polqa 의 기출 반입 글 text_jsonl 참조들(지문 문항의 지문 — doc_ref 문서)"
        },
    )
    law_ref: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet 의 현행 법령 대조 기준(제어 — prep 법령·판례 정제 clean_text_jsonl 참조들, 시트 머리에 content_id·만든 날을 기록만). polqa·held 필수, bench 선택"
        },
    )
    gate_ids: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet polqa 의 고정 gate 목록 — 승인된 pbench suite-tune-v0 의 measure pbench.dev 통째(params_from_art). exam_split.gate_ids 를 읽고 그 sha256 을 gate_ids_sha256 과 대조(inputs.gate_ids_fixed)"
        },
    )
    gate_ids_sha256: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        json_schema_extra={
            "doc": "qcsheet polqa 의 gate 목록 고정 기록(config holdout.final_aux_gate_ids_sha256 — 정렬한 id 를 개행으로 이은 글의 sha256)"
        },
    )
    final_heldout_sources: list[str] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "qcsheet polqa 의 2026 원천 이름들(config holdout.final_heldout_sources) — 이 원천의 반입 기록은 전부 시트 행"
        },
    )
    held: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet held·qcapply(held 범위) 의 떼어 둔 몫 평가 묶음 held_suite 참조(판 고정 @v<N> — qcapply 는 시트를 지은 같은 판: inputs.sheet_suite_match)"
        },
    )
    bench_qa: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가 전용 반입 qa_jsonl 참조들(manifest 권리 train = deny ∧ evaluate ≠ deny: inputs.bench_eval_only). qcsheet bench 는 정확히 하나, "
            "trainblock 은 하나 이상(sources.toml 의 평가 전용 켜진 원천의 반입 전부 — 반입마다 원천 하나). 참조 하나(목록 아님)도 받아 한 원소 목록으로 읽음"
        },
    )
    suites: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "trainblock 의 선택 입력 — 떼어 둔 몫 평가 묶음 held_suite 참조들(block_view 의 질문·정답 글로 두 열쇠; 보존 목록을 받은 묶음들은 같은 보존 목록: inputs.suites_one_registry)"
        },
    )
    near_index: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "leakprint 의 입력 — pbench 근접 색인 overlap_index 참조(봉인 셋 final_heldout·final_aux·scored 의 해시 색인 — 제어 입력, 봉인 묶음을 열지 않음). "
            "rules(tmpl·norm·shingle·bands·rows)는 지문 목록에 그대로 옮기고, 짧은 글 규칙 값은 이 색인을 지은 run 의 near_dup. leakprint 필수(eval.md §48)"
        },
    )
    bench_text: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcsheet bench 의 선택 입력 — 같은 반입의 글 text_jsonl 참조들(지문 문항이 있는 벤치만 — 지문이 필요한 기록이 있는데 없으면 input_invalid)"
        },
    )
    units: list[QcUnit] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "qcsheet bench 의 판정 단위(config eval.final_qc.bench.units.<벤치>) — 단위마다 {unit, mode(sample|full), n, stratified_n, subsets}. 한 벤치의 단위는 모두 sample 이거나 모두 full"
        },
    )
    calc_sample_per_rule: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "qcsheet held(기한 계산 묶음)의 규칙마다 끝에서 끝까지 확인할 문항 수(config eval.final_qc.deadline.sample_per_rule). 기한 계산 묶음일 때만 필수"
        },
    )
    judged_sheet: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcapply 의 입력 — 두 판정자가 판정한 qc_sheet 참조(판 고정 @v<N> — 판정 파일 이름의 12자 = 이 content_id 앞 12). qcapply 필수"
        },
    )
    review: QcReview | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcapply 의 판정 파일·열람 장부 자리(config eval.final_qc.review.<범위 키> — filled_path·filled_sha256·access_path·access_sha256·judges). 경로가 null 이면 review_pending"
        },
    )
    bench: QcBench | None = Field(
        default=None,
        json_schema_extra={
            "doc": "qcapply bench 범위의 단위 판정(config eval.final_qc.bench — defect_upper_max·defect_rule·stages). bench 범위만 필수, 다른 범위는 주지 않음"
        },
    )
    likelihood: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "validity 의 입력 — 같은 모델의 보기 문자 우도 결과 eval_results 참조들(큰 벤치마다 하나 — 기본·CPT 는 render-1, 지시·지시학습 뒤는 render-3). likelihood·generation 가운데 하나 이상"
        },
    )
    generation: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "validity 의 입력 — 같은 모델의 생성 채점 결과 eval_results 참조들(render-7 — 채팅 틀 선언 from_tokenizer 모델만)"
        },
    )
    validity: ValidityConfig | None = Field(
        default=None,
        json_schema_extra={
            "doc": "validity 의 관문 값(config eval.validity — chance_margin_pp·position_margin_pp·render_gap_pp·denominator·public_reference). validity 필수"
        },
    )
    row: str | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "validity 의 표 행 이름(기준점 행렬 baseline.matrix 의 등록부 이름 — 공개 점수 항목의 model 과 맞춤). null 이면 체크포인트 산출물 이름"
        },
    )
    watch: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "probe 의 입력 — 일반 능력 감시 벤치 반입 qa_jsonl 참조들(원천마다 하나 — KMMLU-Redux·KMMLU-Pro·HAE-RAE·MMLU-Pro, 규칙 fp-1 이 원천 이름으로 벤치를 정함). 규칙에 있는데 안 준 원천은 probe.json excluded_benches(input_not_given). watchsuite 는 정확히 하나(원천 하나 → 그 원천의 경보 평균 벤치 묶음 하나 — eval.md §31)"
        },
    )
    dev: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "probe·leakprint 의 입력 — 개발 기출 열린 개발 묶음 eval_suite 참조들(suite-tune-v0·suite-tune-pool-v0 — probe: part domain_watch, eval.md §27.5 · leakprint: 열린 몫 dev_299·frozen_dev_505, eval.md §48 — 둘 다 필수). 봉인 tier 는 거부. probe 는 없으면 domain_watch 부분 없음(excluded_benches)"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "문항 id 순 앞 N 문항(표본 실행, 공통 §A3). forms 는 qa 기록을 id 순 앞 N 개만 표시, formcheck 는 자르지 않고 표본 산출로만 표시, heldsuite 는 고른 묶음(고르기·held_short 판정은 전체로)의 줄 순서 앞 N 문항만, qcsheet 는 열린 범위면 행 순서 앞 N 행만·봉인 범위(polqa)면 행·열쇠 없이 셈만, qcapply 는 시트 행 순서 앞 N 행만 적용, probe 는 벤치마다 앞 N 문항, watchsuite 는 타입 거름 뒤 id 순 앞 N 문항"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
    engine_max_model_len: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "생성 채점·동일성 점검의 지역 vLLM 엔진 문맥 상한(토큰 — vllm.LLM max_model_len, EV-ctx · respgen 선례 RG-ctx 장부 D2-0961~0963 · eval.md §46). "
            "null = 모델 config 값 그대로이고 resolved params 본문에서 빠짐(기존 run 의 열쇠·바이트 불변). "
            "31B 기준점(ev_ref_upper_gemma)은 config eval.generation.reference_upper_engine.max_model_len — 모델 config 의 262,144 로는 KV 캐시가 모자라 엔진이 뜨지 않음. "
            "출력 상한 + 1 보다 작거나 engine 이 vllm 이 아니면 시작 전 param_invalid, 남긴 문항의 렌더 프롬프트 + 출력 상한이 이 값을 넘으면 생성 전에 param_invalid"
        },
    )
    engine_max_num_seqs: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "생성 채점·동일성 점검의 지역 vLLM 엔진 동시 처리 수(vllm.LLM max_num_seqs = 엔진 배치 — 호출마다 이 수 이하를 넣음, EV-ctx · eval.md §46). "
            "null = 도구 상수 GEN_BATCH_V1(64)이고 resolved params 본문에서 빠짐(기존 run 의 열쇠·바이트 불변). "
            "31B 기준점은 config eval.generation.reference_upper_engine.max_num_seqs. engine 이 vllm 이 아니면 시작 전 param_invalid"
        },
    )

    @field_validator("bench_qa", mode="before")
    @classmethod
    def _bench_qa_list(cls, v: Any) -> Any:
        """참조 하나(qcsheet bench 의 옛 꼴)도 한 원소 목록으로 받음 — trainblock 회차 TB1 에서 역할 bench_qa 가 여럿 받기로 바뀜(역할 하나에 [[consumes]] 하나)."""
        return [v] if isinstance(v, dict) else v

    @field_validator("thinking", mode="before")
    @classmethod
    def _thinking_not_bool(cls, v: Any) -> Any:
        """YAML 1.1(spine 의 safe_load)은 따옴표 없는 off·on 을 참/거짓으로 읽음 — 설정에 thinking: off 로 적으면 False 가 옴.
        받는 값은 그대로(off·on·null)이고, 참/거짓이 오면 고칠 방법을 오류 글에 적는다(A0 배선 준비 — eval.md §31)."""
        if isinstance(v, bool):
            raise ValueError(
                f"참/거짓 값({v})이 왔습니다 — 설정 파일(YAML)에서 off·on 을 따옴표 없이 쓰면 참/거짓으로 읽힙니다. "
                '"off" 또는 "on" 처럼 따옴표로 감싸 적습니다(끔은 null 도 됨)'
            )
        return v
