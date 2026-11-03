# SPDX-License-Identifier: Apache-2.0
"""`convert` 파라미터의 정본 — pydantic v2(extra="forbid", frozen, 중첩까지 forbid). 값은 레시피(config convert.*)가 준다.

tool.toml `[parameters]` 는 `pmodel_pdf2md.toolspec.parameters_table()` 이 이 모델의 model_json_schema() 에서 만든다
(`python -m pmodel_pdf2md toolspec --write`). 기본값은 이 모델에만 둔다(설계 §6.6). 문턱 값은 모두 필수 파라미터 —
코드에 사람 값을 두지 않는다. 결과에 영향이 있는 구현 기준값(도구 상수)은 그 값을 쓰는 모듈에 있고 contract_version 에 묶인다
(docs/tools/pdf2md.md §3 「도구 상수」 표).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

#: tool.toml [tool].contract_version 과 같아야 한다(계약 시험). 출력 모양·규칙·도구 상수를 바꾸면 올린다.
#: 판 3 = 명령 digits 추가만(prep.md §17.21) — convert 의 출력 규칙은 판 2 와 같아 tool.toml [compat].compatible_from = 2 를 유지한다.
CONTRACT_VERSION = 3
#: 이 판에서 구현된 값(params.implemented — 그 밖은 param_value_not_implemented).
IMPLEMENTED: dict[str, tuple[str, ...]] = {
    "tier": ("flash", "standard"),
    "engine": ("mineru", "fake"),
}
#: 결과에 영향이 없어 캐시 키에서 빼는 것(tool.toml cache_ignore).
CACHE_IGNORE = (
    "log_level",
    "full_run_approval",
    "sample_cap",
)  # 승인 표시는 산출물 정체 밖(D2-0185 ②)
RIGHT_ACTIONS = (
    "download",
    "store",
    "train",
    "evaluate",
    "rag_index",
    "serve_output",
    "distribute",
    "serve_passage",
    "cross_border_process",
    "release_weights",
)
#: 파일럿 방식(pdf2md.md §5.3)의 파라미터 묶음 — 보통 방식(raw)과 함께 올 수 없음.
PILOT_KEYS = ("source", "adapter", "inputs", "id_fields", "rights", "pilot_selection")

Level = Literal["deny", "poc_only", "allow"]
_STRICT = ConfigDict(extra="forbid", frozen=True)


class ArtRef(BaseModel):
    """spine 이 recipe consumes.raw 를 해석해 넣는 산출물 참조."""

    model_config = _STRICT
    ref: str
    content_id: str
    path: str


class Rights(BaseModel):
    """행위 10개 → deny/poc_only/allow. 적히지 않은 행위 = deny(D2-0034)."""

    model_config = _STRICT
    download: Level = "deny"
    store: Level = "deny"
    train: Level = "deny"
    evaluate: Level = "deny"
    rag_index: Level = "deny"
    serve_output: Level = "deny"
    distribute: Level = "deny"
    serve_passage: Level = "deny"
    cross_border_process: Level = "deny"
    release_weights: Level = "deny"


class PilotSelection(BaseModel):
    """커밋된 파일럿 선정 목록 — 저장소 뿌리 기준 경로와 바이트 sha256(config convert.pdf_pilot.selection)."""

    model_config = _STRICT
    path: str
    sha256: str


def sample_problem(v: Any) -> str | None:
    """sample 꼴(ingest 판 7 §12.4 와 같음): {files: int ≥ 1} 또는 {fraction: 0 < p ≤ 1} 하나. 맞으면 None."""
    if not isinstance(v, dict) or len(v) != 1:
        return f"sample 은 {{files: N}} 또는 {{fraction: p}} 하나여야 한다 (값 {v!r})"
    ((k, x),) = v.items()
    if k == "files":
        if type(x) is not int or x < 1:
            return f"sample.files 는 1 이상 정수여야 한다 (값 {x!r})"
        return None
    if k == "fraction":
        if type(x) not in (int, float) or not (0 < x <= 1):
            return f"sample.fraction 은 0 < p ≤ 1 인 수여야 한다 (값 {x!r})"
        return None
    return f"sample 의 키는 files 또는 fraction — {k!r} 는 모른다"


class ConvertParams(BaseModel):
    """pdf2md convert 의 파라미터(계약 판 1, docs/tools/pdf2md.md §2.3)."""

    model_config = _STRICT

    raw: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "보통 방식의 입력 raw_files 참조(spine 이 recipe consumes.raw 를 해석해 넣음). 파일럿 방식에서는 없음"
        },
    )
    source: str | None = Field(
        default=None,
        json_schema_extra={"doc": "파일럿 방식(pdf2md.md §5.3): source_entry 의 원천 키"},
    )
    adapter: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 방식: source_entry 가 옮기는 후보 어댑터 이름 — 기록만(도구는 형식 판정을 하지 않음)"
        },
    )
    meta_index: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "source_entry 가 옮기는 kci 보조 색인(ingest 몫). pdf2md 는 받지 않고 기록만"
        },
    )
    inputs: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 방식: 원천 위치 glob(corpus_dir 기준) — 선정 목록의 경로가 이 안에 있어야 함"
        },
    )
    id_fields: list[dict[str, Any]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 방식: source_entry 가 언제나 옮기는 키 — 빈 목록이어야 함"
        },
    )
    rights: Rights | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 방식: sources.toml 원천 항목의 해석값(manifest rights). 보통 방식은 parent 에서 전파"
        },
    )
    sample_cap: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "승인 없는 표본 실행의 파일 수 상한 = 그 원천의 파일럿 수(config convert.pdf_pilot 의 그 원천 몫 — run 마다 배선). null = 그 원천의 파일럿 수가 정해지지 않음 → 승인 없는 표본 실행을 거부. 승인(full_run_approval)이 맞으면 보지 않음. 산출물 정체 밖(cache_ignore)"
        },
    )
    full_run_approval: str | None = Field(
        default=None,
        pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}(,[ ]*D2-[0-9]{4}@[0-9a-f]{12})*$",
        json_schema_extra={
            "doc": "전체 변환 승인 = 결정 번호@승인한 파일럿 표본 산출물 id 12자(사람이 적음). 원천마다 파일럿 표본 산출물이 달라 쉼표로 여러 항목을 적을 수 있음(D2-NNNN@id12,D2-NNNN@id12) — 항목 하나라도 이 실행의 원천·등급·엔진·계약 판·도구 판·소스 digest 와 맞으면 통과. 표본 실행이 아닌데 null 이거나 어느 표본도 지금 실행과 맞지 않으면 precheck 거부(full_run_not_approved). config convert.pdf_full_run_approval"
        },
    )
    pilot_selection: PilotSelection | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 방식: 커밋된 선정 목록(저장소 뿌리 기준 경로·sha256) — config convert.pdf_pilot.selection"
        },
    )
    engine: Literal["mineru", "fake"] = Field(
        default="mineru",
        json_schema_extra={
            "implemented": list(IMPLEMENTED["engine"]),
            "doc": "fake = 시험·배선 점검용(산출물에 그대로 남음). 레시피는 주지 않음",
        },
    )
    engine_version: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "config convert.pdf_engine_version. engine = mineru 이면 필수·설치 판과 같아야 함"
        },
    )
    tier: Literal["flash", "basic", "standard", "advanced", "decide_after_pilot"] = Field(
        json_schema_extra={
            "implemented": list(IMPLEMENTED["tier"]),
            "doc": "config convert.pdf_tier. decide_after_pilot 이면 tier_undecided",
        }
    )
    non_text_layer_chars: Literal["strip"] = Field(
        json_schema_extra={
            "enum": ["strip"],
            "doc": "config convert.pdf_non_text_layer_chars(D2-0163 ②)",
        }
    )
    respace: Literal["auto", "always", "off"] = Field(
        json_schema_extra={"doc": "config convert.respace(D2-0024 ①)"}
    )
    spacing_detect_word_len: float = Field(
        gt=0, json_schema_extra={"doc": "config convert.spacing_word_len.detect"}
    )
    spacing_fail_word_len: float = Field(
        gt=0, json_schema_extra={"doc": "config convert.spacing_word_len.fail"}
    )
    page_min_chars: int = Field(
        ge=1, json_schema_extra={"doc": "config convert.pdf_triage.page_min_chars"}
    )
    garbled_page_share: float = Field(
        gt=0, lt=1, json_schema_extra={"doc": "config convert.pdf_triage.garbled_page_share"}
    )
    garbled_file_share: float = Field(
        gt=0, le=1, json_schema_extra={"doc": "config convert.pdf_triage.garbled_file_share"}
    )
    hangul_missing_char_ratio: float = Field(
        gt=0, lt=1, json_schema_extra={"doc": "config convert.pdf_triage.hangul_missing_char_ratio"}
    )
    invisible_ocr_layer: Literal["exclude_and_count"] = Field(
        json_schema_extra={
            "enum": ["exclude_and_count"],
            "doc": "config convert.pdf_triage.invisible_ocr_layer(D2-0163 ③)",
        }
    )
    vector_path_segments: int = Field(
        ge=1,
        json_schema_extra={
            "doc": "config convert.pdf_triage.vector_path_segments — 벡터만 쪽(V)의 경로 조각 수 합 문턱(D2-0180 ④)"
        },
    )
    revive_prior_ocr_only: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "config convert.pdf_triage.revive_prior_ocr_only — kci run 에만 배선. false = 옛 OCR 표지 규칙을 계산해 걸리면 표시하고 뺌, true = 계산해 표시만(되살림), null = 계산 안 함"
        },
    )
    script_default: Literal["ko", "latin", "other"] = Field(
        default="ko", json_schema_extra={"doc": "행에 origin.lang 이 없을 때의 글자 판정 방식"}
    )
    seed: int = Field(default=0, ge=0)  # 엔진 워커에 넘김(seeded = true, D2-0031 ①)
    sample: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "one_of": [{"files": "int ≥ 1"}, {"fraction": "float, 0 < p ≤ 1"}],
            "doc": "표본 실행 — 고른 행의 NFC 경로 sha256 순 앞 N 개 또는 ceil(p × 전체)",
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={"doc": "고른(표본이면 표본 안의) 행을 id 순 앞 N 개 — 배선 점검용"},
    )
    log_level: Literal["debug", "info", "warning"] = "info"  # 결과에 영향 없음(cache_ignore)

    @field_validator("sample")
    @classmethod
    def _sample_shape(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and (why := sample_problem(v)):
            raise ValueError(why)
        return v

    # ── 방식 판정(precheck params.input_mode 가 씀) ──────────────────────────────
    @property
    def is_pilot(self) -> bool:
        return self.raw is None and self.pilot_selection is not None

    @property
    def is_sample(self) -> bool:
        return self.sample is not None or self.limit is not None


#: 명령 digits 의 산출만 가진 measure 이름 — convert 의 measure 이름 집합(postcheck artifact.measures_present)에서 뺀다(convert 산출 불변).
DIGITS_ONLY_MEASURES = ("pdf2md.digits",)
#: digits 의 숫자 문턱 기본값 — 쪽의 글자층 숫자가 이보다 적으면 recall = null(재현율을 판단하지 않음). 조사 §3.4 의 「표가 있는 쪽 중 숫자 15자 이상」
#: (work/research/2026-11-01_cleaning/rules_candidates.py `digit_recall_pages` 의 기본값 — 설계 값). 값이 바뀌면 산출이 달라지므로 파라미터(실행 키에 듦)다.
DIGITS_MIN_DEFAULT = 15
_MIN_DIGITS_DOC = (
    "digits: 쪽의 글자층(보이는 글자) 숫자가 이 값보다 적으면 그 쪽(묶음)의 recall = null(재현율을 판단하지 않음 — 「0」이 아님). "
    "기본 15(조사 §3.4 의 표 쪽 숫자 문턱 — 설계 값). 명령 digits 에서만 읽음"
)
_MD_DOC = "digits: 숫자 재현율을 잴 변환 산출물 md_docs 참조(spine 이 recipe consumes.md_in 을 해석해 넣음 — 역할 이름이 md 가 아닌 까닭: convert 의 산출 역할 md 와 같은 이름이면 spec 의 parent 검사가 산출 쪽으로 읽음). 그 manifest 의 raw 부모가 `raw` 와 같아야 함. 명령 digits 에서만 읽음"


class DigitsParams(BaseModel):
    """pdf2md digits 의 파라미터(계약 판 3, prep.md §17.21) — 엔진·등급·쪽 판정 문턱을 받지 않는다(변환을 다시 하지 않음)."""

    model_config = _STRICT
    full_run_approval: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "쪽 숫자 전체 실행 승인, 같은 입력·기준의 표본 D2-NNNN@id12. cache_ignore"
        },
    )

    md_in: ArtRef = Field(json_schema_extra={"doc": _MD_DOC})
    raw: ArtRef = Field(
        json_schema_extra={
            "doc": "digits: md 의 raw 부모(원본 파일 목록 raw_files) 참조 — 원 PDF 를 다시 여는 길. 보통 방식(convert)과 같은 역할 이름"
        }
    )
    min_digits: int = Field(
        default=DIGITS_MIN_DEFAULT, ge=1, json_schema_extra={"doc": _MIN_DIGITS_DOC}
    )
    sample: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "one_of": [{"files": "int ≥ 1"}, {"fraction": "float, 0 < p ≤ 1"}],
            "doc": "표본 실행 — 입력 md 문서 중 raw 경로 NFC sha256 순 앞 N 개 또는 ceil(p × 문서 수)",
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={"doc": "고른(표본이면 표본 안의) 문서를 id 순 앞 N 개 — 배선 점검용"},
    )
    log_level: Literal["debug", "info", "warning"] = "info"  # 결과에 영향 없음(cache_ignore)

    @field_validator("sample")
    @classmethod
    def _sample_shape(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and (why := sample_problem(v)):
            raise ValueError(why)
        return v

    @property
    def is_sample(self) -> bool:
        return self.sample is not None or self.limit is not None


class PdfParams(ConvertParams):
    """두 명령(convert·digits)의 합집합 — tool.toml [parameters] 생성용(실행 검증은 명령별 모델: convert = ConvertParams, digits = DigitsParams).

    convert 는 이 모델을 쓰지 않는다 — 그래서 convert 산출의 resolved_config·params_hash 바이트가 판 2 와 같다(`[compat]` 의 근거)."""

    md_in: ArtRef | None = Field(default=None, json_schema_extra={"doc": _MD_DOC})
    min_digits: int = Field(
        default=DIGITS_MIN_DEFAULT, ge=1, json_schema_extra={"doc": _MIN_DIGITS_DOC}
    )


def implemented_problems(p: ConvertParams) -> list[str]:
    """params.implemented — 이 판이 구현하지 않은 값."""
    out = []
    for k, ok in IMPLEMENTED.items():
        v = getattr(p, k)
        if v not in ok and not (k == "tier" and v == "decide_after_pilot"):
            out.append(f"{k} = {v!r} 은 이 판에서 구현하지 않음(구현: {', '.join(ok)})")
    return out


def applicability_problems(p: ConvertParams) -> list[str]:
    """params.engine_applicability — mineru ⇒ engine_version 있음, fake ⇒ 없음."""
    if p.engine == "mineru" and not p.engine_version:
        return ["engine = mineru 인데 engine_version(config convert.pdf_engine_version)이 없음"]
    if p.engine == "fake" and p.engine_version is not None:
        return [
            f"engine = fake 인데 engine_version = {p.engine_version!r} 이 있음(가짜 엔진은 판을 받지 않음)"
        ]
    return []


def input_mode_problems(p: ConvertParams) -> list[str]:
    """params.input_mode — raw 와 파일럿 묶음 가운데 정확히 한 방식."""
    given = [k for k in PILOT_KEYS if getattr(p, k) is not None and k != "adapter"]
    if p.raw is not None:
        return (
            [f"보통 방식(raw)과 파일럿 방식의 파라미터 {given} 를 함께 줄 수 없음"] if given else []
        )
    if not given:
        return [
            "입력이 없음 — raw(보통 방식) 또는 source·inputs·rights·pilot_selection(파일럿 방식) 가운데 하나"
        ]
    missing = [
        k for k in ("source", "inputs", "rights", "pilot_selection") if getattr(p, k) is None
    ]
    out = [f"파일럿 방식인데 {missing} 가 없음"] if missing else []
    if p.id_fields:
        out.append(f"파일럿 방식의 id_fields 는 빈 목록이어야 함(값 {len(p.id_fields)}개)")
    if p.inputs is not None and not p.inputs:
        out.append("파일럿 방식의 inputs(원천 위치 glob)가 빈 목록")
    return out
