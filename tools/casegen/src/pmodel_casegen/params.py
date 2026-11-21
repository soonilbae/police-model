# SPDX-License-Identifier: Apache-2.0
"""casegen 파라미터 — docs/tools/casegen.md §9 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만.

엔진 공통 칸(`GenParamsBase`)을 잇고 도구 고유 칸만 더한다. 이 도구가 **뜻을 덮는** 공통 칸(`purpose`·`harness`·`limit`)은 칸을 다시 적고,
**받지 않는** 공통 칸(`UNACCEPTED`)은 null 만 허용한다 — 값이 오면 precheck `params.not_accepted` 가 param_invalid 로 시작 전에 거부한다.
config 실키·레시피 배선은 배선 회차 CG3(계약 §14.1) — 이 판은 칸과 기본값만(실키가 없을 때의 값 = 계약 §9 의 제안값).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ._vendor.pmodel_gen.params import _STRICT, ArtRef, GenParamsBase
from .forms import FORM_IDS

#: 이 도구 레코드의 경찰 몫 이름(D2-0557 ② — 덧붙임 목록 sft.mix.police_share_extra_targets 에 있어야 함)
SHARE_TAG = "casegen"
#: sheet 틀(계약 §3 — CG1 은 offense_table, CG2 는 first_look. new·calibration 은 파일럿 감사 회차)
FRAMES = ("first_look", "new", "calibration", "offense_table")
FRAMES_IMPLEMENTED = ("offense_table", "first_look")
#: 받지 않는 공통 칸 — null 만(판정 방식 비교 명령 셋·생성 범위 고르기는 이 도구 계약에 없음)
UNACCEPTED = (
    "agent_max_model_calls",
    "chunks",
    "eval_index",
    "strata",
    "audits",
    "base",
    "judge_reuse",
    "judge_arms",
    "origin_units",
    "origin_texts",
    "rounds",
    "audit_dir",
    "audit_pins",
    "judge_arm",
    "acceptance_drop_max_pp",
    "defect_rise_max_pp",
    "require_cost_reduction",
    "quality_cost_cap",
    "defect_decide_on",
    "new_pass_topup_max",
    "quality_target",
    "part",
    "subsets",
    "src_filters",
)


class TableRef(BaseModel):
    """저장소 뿌리 기준 파일 하나 — `sha256` 은 `sha256:<소문자 16진 64자>`(정제 대응표와 같은 꼴, prep tables 규칙)."""

    model_config = _STRICT
    path: str
    sha256: str | None = None


class QuestionsPerCase(BaseModel):
    model_config = _STRICT
    min: int = Field(default=3, ge=1, le=5)
    max: int = Field(default=5, ge=1, le=5)


class RecordEvidenceMin(BaseModel):
    """사건 문항 가운데 기록 근거 문항 하한 = 올림(n × min / of)(D2-0554 ①·D2-0555 ① 「3 중 2」 — 〔GA15〕)."""

    model_config = _STRICT
    min: int = Field(default=2, ge=0)
    of: int = Field(default=3, ge=1)


class OffenseReview(BaseModel):
    """죄명 표 두 에이전트 판정 파일(계약 §4.3) — 경로·sha256 은 함께(한쪽만이면 review_mismatch). 둘 다 null 이면 모든 행 미채택(offense_not_adopted)."""

    model_config = _STRICT
    filled_path: str | None = None
    filled_sha256: str | None = None
    judges: int = Field(default=2, ge=1)


class NearDup(BaseModel):
    """config holdout.near_dup(한 곳 — 다시 적지 않음). 짧은 글 규칙(short_min_words·answer_token_vocab)을 씀(sftgen 과 같은 규칙 — 이 도구에서 다시 지음)."""

    model_config = _STRICT
    exact_max_chars: int = Field(ge=0)
    jaccard_from_chars: int = Field(ge=1)
    jaccard: float = Field(gt=0, le=1)
    short_min_words: int = Field(ge=1)
    answer_token_vocab: list[str] = Field(default_factory=list)


FormName = Literal[
    "apply_offense",
    "apply_article",
    "prosecution",
    "arrest",
    "repeat_date",
    "concurrence",
    "element_fact",
    "evidence_eval",
    "amount_calc",
    "amount_meaning",
    "claim_judgment",
    "confiscation",
    "confession",
    "victim_identify",
    "attempt",
    "co_principal",
    "causation",
    "post_accident",
    "amount_lookup",
]


class CasegenParams(GenParamsBase):
    prec: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate·sheet(first_look) 의 입력 — 판례 정제 문서 clean_text_jsonl(권리 전달, action train)"
        },
    )
    statute: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate·sheet 의 입력 — 법령 정제 문서 clean_text_jsonl(현행 조문·법정형·개정 꼬리표 확인)"
        },
    )
    near_index: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 봉인 문항 근접 색인 overlap_index 참조(필수 — pbench near-index-v01). 질문이 봉인 문항과 가까우면 1차 탈락(cg.eval_near)"
        },
    )
    records: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sheet(first_look) 의 입력 — generate 산출 case_sft_jsonl 하나 · rl 의 입력 — 판정 통과분 case_sft_jsonl 여럿(계약 §3)"
        },
    )
    ledger: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sheet(first_look) 의 입력 — 같은 generate run 의 단위 장부 generation_units(채택·탈락 전부와 탈락 이유)"
        },
    )
    verifier: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rl 의 입력 — 검증기 묶음 verifier(trainset verifiers 산출 — 보상 검증기 이름·sha 와 사전 검증 결과)"
        },
    )
    frame: Literal["first_look", "new", "calibration", "offense_table"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "sheet 의 틀(계약 §3) — offense_table(죄명 표 행마다 현행 근거 조 글 — CG1) · first_look(첫 보기 — 채택·탈락 전부와 탈락 이유, CG2). new·calibration 은 아직 구현 안 됨"
        },
    )
    purpose: str = Field(
        default="sft",
        json_schema_extra={
            "doc": "용도 — 엔진 어휘(cpt·sft·rl·bench) 가운데 이 도구 묶음이 하는 용도(sft)만 허용 — 어휘 밖은 param_invalid, 어휘 안이어도 sft 가 아니면 param_value_not_implemented",
            "implemented": ["sft"],
        },
    )
    harness: Literal["agent", "single_call"] = Field(
        default="single_call",
        json_schema_extra={
            "doc": "생성 칸 꼴 — 이 도구는 single_call 만(생성 두 단계는 단일 호출, 계약 §6). 판정 칸은 언제나 도구 반복"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — 생성 자리(판결) N(자리 id sha256 순 앞 N — 법원·연도가 몰리지 않게). 첫 보기 = config casegen.first_look_units(20)"
        },
    )
    min_facts_chars: int = Field(
        default=250,
        ge=1,
        json_schema_extra={
            "doc": "범죄사실 절이 이보다 짧은 판결은 자리에서 뺌(skipped facts_short — config casegen.min_facts_chars, 시범 조사 §4.4 ④)"
        },
    )
    questions_per_case: QuestionsPerCase = Field(
        default_factory=QuestionsPerCase,
        json_schema_extra={
            "doc": "사건당 문항 수 {min, max}(config casegen.questions_per_case — 3~5)"
        },
    )
    forms: list[FormName] = Field(
        default_factory=lambda: list(FORM_IDS),  # type: ignore[arg-type]
        json_schema_extra={
            "doc": "켠 꼴(config casegen.forms — 꼴 목록 cg-forms-1 의 이름, 기본 전부)"
        },
    )
    offense_table_review: OffenseReview = Field(
        default_factory=OffenseReview,
        json_schema_extra={
            "doc": "죄명 표 두 에이전트 판정 파일 {filled_path, filled_sha256, judges}(config casegen.offense_table_review — 계약 §4.3)"
        },
    )
    name_blocklist: TableRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "실존 인물 차단 목록 {path, sha256}(config synth.case_application.name_blocklist — D2-0554 ③, 출처 D2-0555 ①). 비면 시작 전 param_value_missing"
        },
    )
    surrogate_names: TableRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정제 가상 이름 표 {path, sha256}(정제 config clean.tables.surrogate_names 와 같은 파일) — 가상 이름을 도구가 먼저 정함(계약 §4.2)"
        },
    )
    surrogate_regions: TableRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정제 가상 지명 표 {path, sha256}(정제 config clean.tables.surrogate_regions 와 같은 파일) — 원천과 다른 시·군·구를 도구가 정함"
        },
    )
    copy_max_chars: int = Field(
        default=30,
        ge=1,
        json_schema_extra={
            "doc": "판결 범죄사실 절과 기록의 가장 긴 공통 부분 문자열 상한(config synth.case_application.copy_max_chars — D2-0555 ① 30)"
        },
    )
    record_evidence_min: RecordEvidenceMin = Field(
        default_factory=RecordEvidenceMin,
        json_schema_extra={
            "doc": "기록 근거 문항 하한 {min, of}(config synth.case_application.record_evidence_min — D2-0555 ① 「3 중 2」)"
        },
    )
    longest_option_max: float = Field(
        default=0.30,
        ge=0,
        le=1,
        json_schema_extra={
            "doc": "채택 객관식 가운데 정답이 가장 긴 보기인 몫 상한(config synth.generated_mcq.longest_option_max — D2-0555 ① 0.30)"
        },
    )
    police_share_extra: list[str] = Field(
        default=[],
        json_schema_extra={
            "doc": "config sft.mix.police_share_extra_targets(경찰 몫 덧붙임 목록 — D2-0557 ②) — 이 도구의 몫 이름 casegen 이 있어야 함(없으면 시작 전 share_tag_unknown). 기존 목록 police_share_targets 는 받지 않음"
        },
    )
    near_dup: NearDup | None = Field(
        default=None,
        json_schema_extra={
            "doc": "근접 대조의 짧은 글 규칙(config holdout.near_dup — 한 곳). generate 는 필수"
        },
    )
    c2_retry: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "판정 탈락에 문항 단계를 판정 피드백으로 한 번 다시 생성(config synth.generation.c2_retry). 서류 쪽 판정 이유(record_invalid·fact_change_affects·statement_missing)는 다시 쓰지 않음"
        },
    )


PARAMS_MODEL = CasegenParams
MODELS: dict[str, type[BaseModel]] = {
    "generate": CasegenParams,
    "sheet": CasegenParams,
    "rl": CasegenParams,
}
#: 파라미터 칸마다 열쇠 쪽 표지(엔진 설계 §E7.3) — 공통 칸은 엔진 keys.COMMON_KEY_SIDE, 여기에는 이 도구 고유 칸과 뜻을 덮은 칸만.
KEY_SIDE: dict[str, str] = {
    "prec": "run",  # 입력 산출 — 내용 정체는 unit_key.input(자리 글 sha)이 잡음
    "statute": "run",
    "near_index": "run",
    "frame": "run",
    "records": "run",
    "ledger": "run",
    "verifier": "run",
    "purpose": "run",
    "min_facts_chars": "run",  # 자리 유무만 바꿈
    "questions_per_case": "run",  # 꼴 배정은 assignment(자리 글)에 직접 듦
    "forms": "run",
    "offense_table_review": "run",  # 자리 유무만(채택 행) — 채택된 뼈대는 assignment 에 듦
    "name_blocklist": "run",  # 가상 이름은 assignment 에 듦(차단 목록 자체는 검사도 씀 — 바뀌면 검사 결과가 바뀌어 run 정체·checker 로)
    "surrogate_names": "run",
    "surrogate_regions": "run",
    "copy_max_chars": "check",
    "record_evidence_min": "check",
    "longest_option_max": "check",
    "police_share_extra": "check",
    "near_dup": "check",
    # 받지 않거나(strata — null 만) 쓰지 않는 공통 칸(boundary_terms·min_chars — 이 도구는 min_facts_chars 를 씀). 정체에 들지 않게 run
    "strata": "run",
    "boundary_terms": "run",
    "min_chars": "run",
}

OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level",)  # num_workers 는 빼지 않음 — 비결정(원격 생성) 도구(D2-0031)
