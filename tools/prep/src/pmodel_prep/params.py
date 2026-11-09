# SPDX-License-Identifier: Apache-2.0
"""prep 파라미터 — 계약 판 2(docs/tools/prep.md §17.12·§17.19). pydantic 이 정본이고 tool.toml [parameters] 는 여기서 생성한다
(`python -m pmodel_prep toolspec --write`). extra="forbid"·frozen, 중첩 모델까지 forbid.

두 명령(`clean`·`cross`)이 한 모델을 나눠 쓴다(spine 의 params_model 은 도구 하나에 하나 — pbench 도 같은 꼴): 명령마다 필요한 키는
`REQUIRED[<명령>]` 이고 precheck `params.schema` 가 명령별로 본다. 중첩 모델 칸은 `Obj`·`ObjList` 로 감싼다 — spine 의
`toolgen.parameters_table` 이 중첩 칸의 `$ref` 를 풀지 못하므로 JSON 스키마에는 `object` 로만 보이게 하고(검증은 pydantic 이 그대로 함),
목록 기본값은 `default_factory` 로 둔다(생성기가 기본값을 집합 원소로 쓰므로 list 기본값 금지).
"""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema, field_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
Obj = WithJsonSchema({"type": "object"})
ObjList = WithJsonSchema({"type": "array", "items": {"type": "object"}})

PII_ALL = [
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
KEEP_ALL = ["case_number", "statute_citation"]
BOX_ALL = ["normalize_to_gfm", "keep"]
EDITIONS = ("canonical", "processed", "web")
SAME_VALUE_ALL = ["title_key", "kind_per_doc", "per_occurrence"]
SYMBOL_CATEGORIES = ["math", "clause_number", "quote_bracket", "mask_symbol", "unit", "currency"]
#: tool.toml [parameters].<키>.implemented 의 사본(params.implemented 검사가 씀). 키 경로 → 허용 값
IMPLEMENTED: dict[str, list[str]] = {
    "pii_mask": PII_ALL,
    "pii_keep": KEEP_ALL,
    "box_tables": BOX_ALL,
    "near_empty_docs": ["exclude_from_train", "keep"],
    "hygiene.normalization": ["nfc_map"],
    "hygiene.symbols": ["keep_listed"],
    "hygiene.jamo": ["restore_then_exclude"],
    "hygiene.nul": ["to_space"],
    "hygiene.tag_judge": ["known_elements"],
    "hygiene.mask_surrogate.same_value": SAME_VALUE_ALL,
    "formula_delimiters": ["dollar"],
    "think_spans": ["mark_boundaries"],
    "table_rules.merged_cell": ["repeat_value"],
    "table_rules.pipe_in_cell": ["backslash"],
    "near_dup.verify": ["exact_jaccard"],
    "near_dup.shingle": ["char20_nows"],
    "ad_marking.status": ["provisional", "confirmed"],
}
#: 없어진·바뀐 키(params.outdated). {옛 키: 안내 문구}
OUTDATED: dict[str, str] = {
    "spacing_model": "판 2 는 읽지 않음 — 띄어쓰기는 측정만(prep.md §17.3)",
    "page_roles_drop": "판 2 는 읽지 않음 — page_roles_mark 로 표시만(D2-0323 ⑬)",
    "keep_law_footnotes": "판 2 는 읽지 않음 — 각주는 학습 글에 넣지 않음(D2-0323 ⑪)",
    "dedup": "판 2 는 읽지 않음 — near_dup(cross)이 대체",
    "mask_tag_density_max": "판 2 는 읽지 않음 — 사람 결정 D2-0327 ⑤ 로 삭제",
}
CACHE_IGNORE = ("log_level", "num_workers", "max_rss_mb", "full_run_approval")
#: 명령별 필수 키(precheck params.schema 가 봄 — 입력 역할은 따로)
REQUIRED: dict[str, tuple[str, ...]] = {
    "clean": (
        "registry",
        "pii_mask",
        "pii_keep",
        "box_tables",
        "hygiene",
        "tables",
        "table_rules",
        "page_roles_mark",
        "near_empty_page_chars",
        "ad_marking",
        "formula_delimiters",
        "think_spans",
        "shard_docs",
    ),
    "cross": (
        "registry",
        "registry_eval",
        "cleans",
        "eval_qa",
        "hygiene",
        "tables",
        "formula_delimiters",
        "near_dup",
        "dedup_priority",
        "eval_overlap",
        "min_chars",
        "source_rules",
        "ad_marking",
        "shard_docs",
    ),
}


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class SampleRisk(BaseModel):
    """무작위 표본 밖에 더할 문서 단위 위험 모양 표본(계약 §17)."""

    model_config = _STRICT
    max_extra_docs: int = Field(ge=1, le=20)
    seed: str
    kinds: list[Literal["fullwidth_run", "long_leading_spaces", "table", "fence", "html_like"]]
    fullwidth_run: int = Field(ge=3)
    long_leading_spaces: int = Field(ge=1)
    required_ids_by_source: dict[str, list[str]]

    @field_validator("kinds")
    @classmethod
    def unique_kinds(cls, value):
        if not value or len(value) != len(set(value)):
            raise ValueError("sample_risk.kinds는 비지 않은 중복 없는 닫힌 목록")
        return value

    @field_validator("required_ids_by_source")
    @classmethod
    def bounded_required(cls, value):
        for ids in value.values():
            if len(ids) != len(set(ids)) or len(ids) > 20 or any(not x for x in ids):
                raise ValueError("sample_risk 필수 id는 원천별 중복 없이 20개 이하")
        return value


class TableRef(BaseModel):
    model_config = _STRICT
    path: str
    sha256: str | None = Field(default=None)


class TablesParams(BaseModel):
    model_config = _STRICT
    char_map: Annotated[TableRef, Obj]
    symbol_keep: Annotated[TableRef, Obj]
    symbol_extra_targets: Annotated[TableRef, Obj]
    jamo_restore: Annotated[TableRef, Obj]
    html_elements: Annotated[TableRef, Obj]
    entity_keep: Annotated[TableRef, Obj]
    mask_tag_map: Annotated[TableRef, Obj]
    surrogate_names: Annotated[TableRef, Obj]
    surrogate_regions: Annotated[TableRef, Obj]
    surrogate_titles: Annotated[TableRef, Obj]
    latex_commands: Annotated[TableRef, Obj]
    context_dependent_phrases: Annotated[TableRef, Obj]
    ad_keywords: Annotated[TableRef, Obj]
    pua: dict[str, TableRef]


# ───────────────────────── 가림 표지 → 가상 값(§17.3.4) ─────────────────────────


class Patterns(BaseModel):
    model_config = _STRICT
    patterns: list[str] = Field(min_length=1)


class Landline(BaseModel):
    model_config = _STRICT
    patterns: list[str] = Field(min_length=1)
    area_codes: list[str] = Field(min_length=1)


class SynNumberCard(BaseModel):
    model_config = _STRICT
    patterns: list[str] = Field(min_length=1)
    check: Literal["luhn", "resreg"] | None = None


class SynName(BaseModel):
    model_config = _STRICT
    list: str  # noqa: A003 — 설정 키 이름(표 이름)
    josa_match: bool
    drop_hanja_paren: bool


class SynPhone(BaseModel):
    model_config = _STRICT
    mobile: Annotated[Patterns, Obj]
    landline: Annotated[Landline, Obj]


class SynDate(BaseModel):
    model_config = _STRICT
    mode: str
    range: list[str] = Field(min_length=2, max_length=2)
    step_days: list[int] = Field(min_length=2, max_length=2)
    format: str
    birth_range: list[str] = Field(min_length=2, max_length=2)
    birth_format: str


class SynAddress(BaseModel):
    model_config = _STRICT
    region: str
    email: str
    url: str


class SynCharge(BaseModel):
    model_config = _STRICT
    forms: list[str] = Field(min_length=1)
    n_range: list[int] = Field(min_length=2, max_length=2)
    n_step: int = Field(ge=1)


class SynPassword(BaseModel):
    model_config = _STRICT
    patterns: list[str] = Field(min_length=1)
    context_digits: bool


class SynNumber(BaseModel):
    model_config = _STRICT
    plain: Annotated[SynNumberCard, Obj]
    card: Annotated[SynNumberCard, Obj]
    account: Annotated[SynNumberCard, Obj]
    resreg: Annotated[SynNumberCard, Obj]


class Synthetic(BaseModel):
    model_config = _STRICT
    NAME: Annotated[SynName, Obj]
    PHONE: Annotated[SynPhone, Obj]
    DATE: Annotated[SynDate, Obj]
    ADDRESS: Annotated[SynAddress, Obj]
    CHARGE: Annotated[SynCharge, Obj]
    PASSWORD: Annotated[SynPassword, Obj]
    NUMBER: Annotated[SynNumber, Obj]
    UNK: str


class CourtNumber(BaseModel):
    model_config = _STRICT
    plain: str
    card: str
    account: str
    resreg: str


class CourtDate(BaseModel):
    model_config = _STRICT
    date: str
    birth: str


class Court(BaseModel):
    model_config = _STRICT
    NAME: str
    PHONE: str
    ADDRESS: str
    NUMBER: Annotated[CourtNumber, Obj]
    DATE: Annotated[CourtDate, Obj]
    CHARGE: str
    PASSWORD: str
    UNK: str


class MaskSurrogate(BaseModel):
    model_config = _STRICT
    seed: int
    same_value: str = Field(json_schema_extra={"implemented": SAME_VALUE_ALL})
    synthetic: Annotated[Synthetic, Obj]
    court: Annotated[Court, Obj]


class NormalizeBlockGuard(BaseModel):
    model_config = _STRICT
    enabled: bool
    blocks: list[
        Literal[
            "fence",
            "heading",
            "table_separator",
            "blockquote",
            "unordered_list",
            "ordered_list",
            "thematic_break",
        ]
    ]

    @field_validator("blocks")
    @classmethod
    def unique_blocks(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("normalize_block_guard.blocks 중복")
        return value


class Hygiene(BaseModel):
    model_config = _STRICT
    normalization: str
    normalize_block_guard: Annotated[NormalizeBlockGuard, Obj] | None = None
    symbols: str
    symbol_keep_categories: list[str]
    jamo: str
    sentence_gap_after_da: bool
    entity_max_passes: int = Field(ge=1)
    nul: str
    collapse_inline_spaces: bool
    max_blank_lines: int = Field(ge=0)
    tag_judge: str
    mask_surrogate: Annotated[MaskSurrogate, Obj]
    # D2-0372: 게이트·방언 검사에 걸린 문서는 내보내지 않고 장부 dropped.hygiene_gate_failed 로 셈.
    # 입력 문서 대비 이 비율을 넘으면 postcheck 실패. None = 종전(문서 하나라도 걸리면 실패)
    gate_fail_drop_max_rate: float | None = Field(default=None, ge=0, le=1)


class TableRules(BaseModel):
    model_config = _STRICT
    digit_recall_min: float = Field(ge=0, le=1)
    form_table_min_cells: int = Field(ge=1)
    form_table_empty_share: float = Field(ge=0, le=1)
    multiline_cell_separator: str
    merged_cell: str
    pipe_in_cell: str
    cpt_by_outcome: dict[str, Literal["keep", "exclude"]] | None = None

    @field_validator("cpt_by_outcome")
    @classmethod
    def complete_outcomes(cls, value):
        if value is not None and set(value) != {
            "html_gfm",
            "single_cell_unwrapped",
            "nested_flattened",
            "nested_excluded",
            "form_table",
            "box_gfm",
            "box_flattened",
            "box_kept",
        }:
            raise ValueError("cpt_by_outcome must cover all eight table outcomes")
        return value


class PageJoin(BaseModel):
    model_config = _STRICT
    dictionary: Annotated[TableRef, Obj]
    min_frequency: int = Field(ge=1)
    min_log_score: float


class FigurePolicy(BaseModel):
    model_config = _STRICT
    caption_pattern: str
    max_caption_chars: int = Field(ge=1)


class QaPolicy(BaseModel):
    model_config = _STRICT
    mode: Literal["mark_minor_exclude_unusable"]
    link_list_min: int = Field(ge=1)
    title_max_chars: int = Field(ge=1)
    title_pattern: str


class NearGuard(BaseModel):
    model_config = _STRICT
    length_ratio_min: float = Field(gt=0, le=1)
    max_unmatched_chars: int = Field(ge=0)
    legal_sources: list[str]
    component_max_docs: int = Field(ge=2)
    max_compare_chars: int | None = Field(
        default=None, ge=1
    )  # 두 글 중 하나라도 이 글자 수를 넘으면 글자 대조 없이 「합치지 않음」(거대 문서 쌍의 대조 시간 상한 — 없으면 상한 없음)


class NearDup(BaseModel):
    model_config = _STRICT
    shingle: str
    bands: int = Field(ge=1)
    rows: int = Field(ge=1)
    threshold: float = Field(gt=0, le=1)
    verify: str
    precision_sample_pairs: int = Field(ge=0)
    guard: NearGuard | None = None


class EvalOverlap(BaseModel):
    model_config = _STRICT
    citation_doc_count_over: int = Field(ge=0)
    citation_editions: list[str]
    stem_jaccard_min: float | None = Field(default=None, gt=0, le=1)


class AdMarking(BaseModel):
    model_config = _STRICT
    status: str
    review_sample_docs: int = Field(ge=0)
    keyword_hits_mark: int = Field(ge=1)
    keyword_hits_strong: int = Field(ge=1)
    contact_lines_mark: int | None = Field(default=None, ge=1)
    repeated_line_docs_mark: int | None = Field(default=None, ge=1)


# ───────────────────────── 원천 규칙(§17.4) ─────────────────────────


class BookRule(BaseModel):
    model_config = _STRICT
    id_from: Literal["file"]


class RegroupRule(BaseModel):
    model_config = _STRICT
    subset: str
    key: list[str] = Field(min_length=1)
    order: str
    min_run: int = Field(ge=2)


class FieldRule(BaseModel):
    model_config = _STRICT
    field: str


class ExcludeDoc(BaseModel):
    model_config = _STRICT
    id: str
    reason: Literal["conversion_loss"]


class OverlapList(BaseModel):
    model_config = _STRICT
    path: str
    sha256: str | None = None
    column: str


class SourceRule(BaseModel):
    """원천 하나의 규칙 — 규칙 이름은 §17.4 닫힌 목록(모르는 이름 = extra forbidden → source_rule_invalid)."""

    model_config = _STRICT
    edition: Literal["canonical", "processed", "web"] | None = None
    book: Annotated[BookRule, Obj] | None = None
    regroup: Annotated[RegroupRule, Obj] | None = None
    restore_jamo: bool | None = None
    pua_family: list[str] | None = None
    header_lines: Annotated[FieldRule, Obj] | None = None
    page_number_lines: bool | None = None
    print_stamp_lines: bool | None = None
    math: Literal["latex"] | None = None
    think_markers: list[str] | None = Field(default=None, min_length=2, max_length=2)
    ad: bool | None = None
    mask_tags: bool | None = None
    mask_style: Literal["court"] | None = None
    form_field_tags: list[str] | None = None
    doc_license: Annotated[FieldRule, Obj] | None = None
    commentary_from_qa: Annotated[FieldRule, Obj] | None = None
    context_dependent: bool | None = None
    exclude_docs: Annotated[list[ExcludeDoc], ObjList] | None = None
    page_overlap_list: Annotated[OverlapList, Obj] | None = None
    table_digit_check: bool | None = None
    labeler_instructions: Literal["mark"] | None = None
    short_paragraph_chars: int | None = Field(default=None, ge=1)


# ───────────────────────── 최상위 ─────────────────────────

D_ART = "입력 산출물 참조 {ref, content_id, path} — spine 이 recipe consumes 를 해석해 넣음"


class PrepParams(BaseModel):
    page_join: Annotated[PageJoin, Obj] | None = Field(
        default=None, json_schema_extra={"doc": "쪽 경계 빈도 사전/문턱(config clean.page_join)"}
    )
    train_enabled: bool | None = Field(
        default=None,
        json_schema_extra={"doc": "원천 학습 포함(config clean.source_enabled.<원천>)"},
    )
    group_enabled: bool | None = Field(
        default=None, json_schema_extra={"doc": "원천 묶음 스위치. false이면 도구 직접 실행도 거부"}
    )
    figure_policy: Annotated[FigurePolicy, Obj] | None = Field(
        default=None,
        json_schema_extra={"doc": "그림과 이름표 제외 표시(config clean.figure_policy)"},
    )
    qa_policy: Annotated[QaPolicy, Obj] | None = Field(
        default=None,
        json_schema_extra={"doc": "학습 QA 위생 표시/사용 불가 제외(config clean.qa_policy)"},
    )
    model_config = _STRICT
    # ── 입력(역할 이름 = 파라미터 이름) ──
    text: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정제할 ingest text_jsonl 산출물(원천 하나) — text·md 가운데 정확히 하나(clean)"
        },
    )
    md: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정제할 변환 md_docs 산출물(pdf2md·hwp2md) — text·md 가운데 정확히 하나(clean)"
        },
    )
    qa: ArtRef | list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "clean: 같은 원천의 qa_jsonl(해설·보존 record 단위가 부를 때만 — 참조 하나); cross: 학습 쪽 qa_jsonl 여럿(참조 목록)"
        },
    )
    registry: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "보존 ID 산출물(id_registry) — clean: 연구용 판 · cross: 같은 연구용 판"
        },
    )
    digits: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "변환이 잰 쪽 숫자 재현율(page_digits_jsonl) — 원천 규칙 table_digit_check 가 있을 때만(clean)"
        },
    )
    cleans: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "cross: 승인된 clean_text_jsonl 정제 산출 여럿(역할 이름이 `clean` 이면 같은 이름의 산출 역할과 겹쳐 spine 이 못 풀어 `cleans`)"
        },
    )
    registry_eval: ArtRef | None = Field(
        default=None, json_schema_extra={"doc": "cross: 평가 목록 id_registry(평가 겹침 대조 쪽)"}
    )
    eval_qa: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "cross: 평가 목록이 만들어진 qa 산출물 여럿(평가 문항 글 — 메모리에만)"
        },
    )
    # ── clean 값(설정 clean.*) ──
    pii_mask: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "implemented": PII_ALL,
            "doc": "가릴 PII 범주(config clean.pii_mask) — 빈 목록이면 가리지 않고 labels.pii 만",
        },
    )
    pii_keep: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "implemented": KEEP_ALL,
            "doc": "가리지 않을 보호 꼴(config clean.pii_keep)",
        },
    )
    box_tables: str | None = Field(
        default=None,
        json_schema_extra={
            "implemented": BOX_ALL,
            "doc": "괘선 표(config clean.box_tables): normalize_to_gfm | keep",
        },
    )
    annex_train_keep: list[str] = Field(
        default_factory=lambda: ["별표"],
        json_schema_extra={
            "doc": "학습에 넣는 별표구분(config clean.annex_train_keep) — 밖은 annex_form"
        },
    )
    near_empty_docs: str = Field(
        default="exclude_from_train",
        json_schema_extra={
            "implemented": ["exclude_from_train", "keep"],
            "doc": "변환의 거의 빈 문서(config clean.near_empty_docs)",
        },
    )
    train_exclude_docs: list[str] = Field(
        default_factory=list,
        json_schema_extra={"doc": "학습에서 뺄 변환 문서 경로(config clean.train_exclude_docs)"},
    )
    hygiene: Annotated[Hygiene, Obj] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "위생 규칙 값(config clean.hygiene) — clean·cross(학습 QA 위생의 같은 게이트)"
        },
    )
    tables: Annotated[TablesParams, Obj] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "대응표 파일 {path, sha256}(config clean.tables) — 해시는 표 파일 바이트의 sha256"
        },
    )
    table_rules: Annotated[TableRules, Obj] | None = Field(
        default=None, json_schema_extra={"doc": "표 규칙 값(config clean.table_rules)"}
    )
    page_roles_mark: list[str] | None = Field(
        default=None, json_schema_extra={"doc": "표시할 쪽 역할(config clean.page_roles_mark)"}
    )
    near_empty_page_chars: int | None = Field(
        default=None,
        ge=0,
        json_schema_extra={"doc": "거의 빈 쪽 문턱(config clean.near_empty_page_chars)"},
    )
    source_rule: Annotated[SourceRule, Obj] | None = Field(
        default=None,
        json_schema_extra={"doc": "이 run 원천의 규칙(config clean.source_rules.<원천>) — clean"},
    )
    ad_marking: Annotated[AdMarking, Obj] | None = Field(
        default=None, json_schema_extra={"doc": "광고성 표시 문턱(config clean.ad_marking)"}
    )
    formula_delimiters: str | None = Field(
        default=None,
        json_schema_extra={
            "implemented": ["dollar"],
            "doc": "수식 구분자(config clean.formula_delimiters)",
        },
    )
    think_spans: str | None = Field(
        default=None,
        json_schema_extra={
            "implemented": ["mark_boundaries"],
            "doc": "영어 생각 구간 처리(config clean.think_spans)",
        },
    )
    ccl_train_allowed: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "문서 단위 이용허락 허용 목록(config replay.ccl_train_allowed) — 원천 규칙 doc_license 가 있는 run 에만"
        },
    )
    # ── cross 값 ──
    near_dup: Annotated[NearDup, Obj] | None = Field(
        default=None, json_schema_extra={"doc": "근접 중복 값(config clean.near_dup) — cross"}
    )
    dedup_priority: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "중복 묶음에서 남길 판의 순서(config clean.dedup_priority) — cross"
        },
    )
    eval_overlap: Annotated[EvalOverlap, Obj] | None = Field(
        default=None,
        json_schema_extra={"doc": "평가 문항 겹침 값(config clean.eval_overlap) — cross"},
    )
    min_chars: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "평가 겹침 길이 하한(config holdout.eval_overlap_min_chars — norm_win 정규화 길이)"
        },
    )
    source_rules: dict[str, SourceRule] | None = Field(
        default=None,
        json_schema_extra={"doc": "모든 원천의 규칙(config clean.source_rules) — cross"},
    )
    # ── 공통 ──
    shard_docs: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "출력 샤드당 문서 수(config clean.shard_docs) — 바꾸면 산출 id 가 바뀜"
        },
    )
    max_rss_mb: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "메모리 상한(MB, 자원 — cache_ignore): 넘어도 실패하지 않고 경고(config clean.max_rss_mb)"
        },
    )
    gate_fail_drop_min_docs: int | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "게이트로 뺀 문서 상한의 최소 문서 수 — 상한 = max(비율 × 입력, 이 값)(D2-0376, config clean.gate_fail_drop_min_docs; 없으면 비율만)"
        },
    )
    full_run_approval: str | None = Field(
        default=None,
        pattern=r"^D2-\d{4}@[0-9a-f]{12}$",
        json_schema_extra={
            "doc": "표본 없는 전체 실행 승인 `D2-NNNN@<표본 id 12자>`(cache_ignore·run.approval_param, config clean.full_run_approval.<run>)"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={"doc": "표본 실행: 단위 열쇠 해시 순 앞 N 단위(공통 §A3·prep.md §9)"},
    )
    sample_risk: Annotated[SampleRisk, Obj] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "무작위 표본 외 위험 모양 문서 최대20개 추가(config clean.sample_risk); limit 없는 전체에는 선택을 줄이지 않음"
        },
    )
    subset_keep_rate: float | None = Field(
        default=None,
        gt=0,
        le=1,
        json_schema_extra={
            "doc": "큰 일반 원천 전체 실행의 부분집합 — 단위 열쇠 해시 순위가 이 비율(0 초과 1 이하) 아래인 단위만 정제(결정적·표본과 같은 해시). 없으면 전체(D2-0380, config clean.subset_keep_rate_by_run.<run>) — clean"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "진행 줄의 자세함(cache_ignore)"}
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "작업자 수(0 = 자동 — clean: CPU 의 절반·최대 8, cross: CPU 수·최대 32). 결정적이고 샤드·작업 조각 경계가 작업자 수와 무관해 cache_ignore(config clean.cross_workers)"
        },
    )


# 옛 이름(판 1 시험·문서가 쓰던 클래스 이름) — 같은 모델
CleanParams = PrepParams


def implemented_problems(p: PrepParams) -> list[tuple[str, Any, list[str]]]:
    """(키 경로, 받은 값, 구현된 값) — params.implemented 검사."""
    out: list[tuple[str, Any, list[str]]] = []
    raw = p.model_dump(mode="python")
    for path, allowed in IMPLEMENTED.items():
        node: Any = raw
        for part in path.split("."):
            node = node.get(part) if isinstance(node, dict) else None
            if node is None:
                break
        if node is None:
            continue
        vals = node if isinstance(node, list) else [node]
        bad = [v for v in vals if v not in allowed]
        if bad:
            out.append((path, bad, allowed))
    return out


# ───────────────────────── 꼴 문자열(자리 표시 열둘 — §17.3.4) ─────────────────────────

_PH = re.compile(r"\{([A-Za-z]+)(\d*)\}")
FIXED_PLACEHOLDERS = ("area", "birth", "sex", "c", "month", "day", "won", "man", "surname")
SIZED_PLACEHOLDERS = ("d", "n", "a")
#: 쓰는 자리 → 허용 표시 (자리 = 설정 키 경로 끝)
ALLOWED_AT = {
    "PHONE.mobile": {"d", "n"},
    "PHONE.landline": {"d", "n", "area"},
    "DATE.format": {"month", "day"},
    "DATE.birth_format": {"birth"},
    "ADDRESS.email": {"a"},
    "ADDRESS.url": {"a"},
    "CHARGE.forms": {"won", "man"},
    "PASSWORD": {"d", "n"},
    "NUMBER.plain": {"d", "n"},
    "NUMBER.card": {"d", "n", "c"},
    "NUMBER.account": {"d", "n"},
    "NUMBER.resreg": {"birth", "sex", "d", "n", "c"},
    "court.NAME": {"surname"},
}


def placeholders_in(s: str) -> list[tuple[str, int | None]]:
    """꼴 문자열 속 `{…}` 표시들 [(이름, 자리 수|None)] — 목록 밖 글자열은 ('?', None) 으로 돌려줌."""
    out: list[tuple[str, int | None]] = []
    for m in re.finditer(r"\{[^{}]*\}", s):
        mm = _PH.fullmatch(m.group(0))
        if not mm:
            out.append((m.group(0), None))
            continue
        name, num = mm.group(1), mm.group(2)
        if name in SIZED_PLACEHOLDERS and num and 1 <= int(num) <= 19 and not num.startswith("0"):
            out.append((name, int(num)))
        elif name in FIXED_PLACEHOLDERS and not num:
            out.append((name, None))
        else:
            out.append((m.group(0), None))
    return out


def template_problems(ms: MaskSurrogate) -> list[str]:
    """설정의 모든 꼴 문자열이 닫힌 목록·쓰는 자리 안인지(precheck params.schema → param_invalid)."""
    probs: list[str] = []

    def chk(where: str, s: str, allowed_key: str, *, check: str | None = None) -> None:
        allowed = ALLOWED_AT[allowed_key]
        names = []
        for name, num in placeholders_in(s):
            if name not in (*FIXED_PLACEHOLDERS, *SIZED_PLACEHOLDERS) or (
                name in SIZED_PLACEHOLDERS and num is None
            ):
                probs.append(f"{where}: 목록 밖 자리 표시 {name!r} — {s!r}")
            elif name not in allowed:
                probs.append(
                    f"{where}: 표시 {{{name}}} 는 이 자리({allowed_key})에서 쓰지 않음 — {s!r}"
                )
            names.append(name)
        if "c" in names:
            if check is None:
                probs.append(f"{where}: {{c}} 는 check 가 있는 꼴에서만 — {s!r}")
            elif not s.endswith("{c}") or s.count("{c}") != 1:
                probs.append(f"{where}: {{c}} 는 꼴의 끝 한 자리 — {s!r}")
        if "sex" in names:
            i, j = s.find("{sex}"), s.find("{birth}")
            if j < 0 or j > i:
                probs.append(f"{where}: {{sex}} 는 {{birth}} 뒤에만 — {s!r}")
        if check == "luhn" and "c" not in names:
            probs.append(f"{where}: check = luhn 인데 {{c}} 가 없음 — {s!r}")
        if check == "resreg" and not ("c" in names and "birth" in names and "sex" in names):
            probs.append(f"{where}: check = resreg 는 {{birth}}{{sex}}…{{c}} 꼴 — {s!r}")

    sy = ms.synthetic
    for p in sy.PHONE.mobile.patterns:
        chk("synthetic.PHONE.mobile.patterns", p, "PHONE.mobile")
    for p in sy.PHONE.landline.patterns:
        chk("synthetic.PHONE.landline.patterns", p, "PHONE.landline")
    chk("synthetic.DATE.format", sy.DATE.format, "DATE.format")
    chk("synthetic.DATE.birth_format", sy.DATE.birth_format, "DATE.birth_format")
    chk("synthetic.ADDRESS.email", sy.ADDRESS.email, "ADDRESS.email")
    chk("synthetic.ADDRESS.url", sy.ADDRESS.url, "ADDRESS.url")
    for p in sy.CHARGE.forms:
        chk("synthetic.CHARGE.forms", p, "CHARGE.forms")
    for p in sy.PASSWORD.patterns:
        chk("synthetic.PASSWORD.patterns", p, "PASSWORD")
    for k in ("plain", "card", "account", "resreg"):
        sub = getattr(sy.NUMBER, k)
        for p in sub.patterns:
            chk(f"synthetic.NUMBER.{k}.patterns", p, f"NUMBER.{k}", check=sub.check)
    chk("court.NAME", ms.court.NAME, "court.NAME")
    return probs
