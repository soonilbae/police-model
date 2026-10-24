# SPDX-License-Identifier: Apache-2.0
"""ConvertParams — tool.toml `[parameters]` 의 정본(docs/tools/hwp2md.md §6). `toolspec --write` 가 이 모델에서 표를 생성한다.

extra = forbid·frozen(중첩까지). 값은 레시피 config `convert.hwp_*` 에서 spine 이 넣는다 — 기본값이 사람 값이면 두지 않음(필수).
`sample` 의 꼴(files | fraction)은 precheck `params.sample_shape` 가, `pilot` 의 의미 규칙은 `params.pilot_shape` 가 본다.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

INPUT_SELECT = ("route", "ingest_format")
IMPLEMENTED_INPUT_SELECT = ("route", "ingest_format")
ENGINES = ("rhwp",)
#: pilot 층 조건 field 의 머리(§11.2) — raw.<점 경로>(raw_files 행), text.<점 경로>(attached_to 문서),
#: text_rule.<점 경로>(attached_to 문서와 `<그 id>:` 로 이어 붙은 하위 문서 — 별표·부칙, D2-0184)
FIELD_HEADS = ("raw", "text", "text_rule")
IMPLEMENTED_ENGINES = ("rhwp",)
#: pilot 층 조건 field 의 머리(§11.2) — raw.<점 경로>(raw_files 행), text.<점 경로>(attached_to 문서),
#: text_rule.<점 경로>(attached_to 문서와 `<그 id>:` 로 이어 붙은 하위 문서 — 별표·부칙, D2-0184)
FIELD_HEADS = ("raw", "text", "text_rule")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ArtRef(_Strict):
    ref: str
    content_id: str
    path: str


class Where(_Strict):
    field: str = Field(min_length=1)
    values: list[str] = Field(min_length=1)


class Stratum(_Strict):
    name: str = Field(min_length=1)
    count: int = Field(ge=0)
    where: list[Where] = Field(min_length=1)
    order: Literal["sha256", "size_desc"] = "sha256"


class Pilot(_Strict):
    strata: list[Stratum] = Field(min_length=1)


class ConvertParams(_Strict):
    raw: ArtRef = Field(
        json_schema_extra={
            "doc": "입력 raw_files 참조 {ref, content_id, path} — spine 이 recipe consumes.raw 를 해석해 넣음(path 는 <output>/… 자리표시)"
        },
    )
    text: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "같은 원천의 text_jsonl 참조 — 표본 실행 + pilot 층이 text. 필드를 쓸 때만 읽음"
        },
    )
    input_select: Literal["route", "ingest_format"] = Field(
        default="route",
        json_schema_extra={
            "implemented": list(IMPLEMENTED_INPUT_SELECT),
            "doc": "입력 행 고르기: route = triage.convert = true ∧ route = hwp2md(설계 정본), ingest_format = format ∈ {hwp, hwpx, hml, docx, xlsx} ∧ exclude_reason = null ∧ canonical(임시 고르기 — 입력에 경로 배정이 있으면 거부). config convert.hwp_input_select. hwp2md.md §2.2",
        },
    )
    engine: Literal["rhwp"] = Field(
        json_schema_extra={
            "enum": list(ENGINES),
            "implemented": list(IMPLEMENTED_ENGINES),
            "doc": "HWP 류 엔진. config convert.hwp_engine",
        },
    )
    timeout_seconds: int = Field(
        ge=1,
        json_schema_extra={
            "doc": "파일 하나의 엔진 호출 합계 시간 상한(초). config convert.hwp_timeout_seconds"
        },
    )
    near_empty_chars: int = Field(
        ge=0,
        json_schema_extra={
            "doc": "본문 글자(body_chars)가 이보다 적으면 near_empty 로 표시(본문은 지우지 않음). config convert.hwp_near_empty_chars"
        },
    )
    sample: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "one_of": [{"files": "int ≥ 1"}, {"fraction": "float, 0 < p ≤ 1"}],
            "doc": "표본 실행 {files: N} | {fraction: p} — 고른 행을 NFC path sha256 순으로 앞 N 개. null = 전체. CLI --sample",
        },
    )
    pilot: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "표본 실행의 층별 고르기 {strata: [{name, count, where: [{field: raw.<점 경로>|text.<점 경로>|text_rule.<점 경로>, values}], order: sha256(기본)|size_desc}]} — 층 차례로, 모자람은 다음 층에, 같은 sha256 은 한 번만. sample = null 이면 읽지 않음. config convert.hwp_pilot. hwp2md.md §11.2"
        },
    )
    full_run_approval: str | None = Field(
        default=None,
        pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}$",
        json_schema_extra={
            "doc": "전체 변환 승인 = 결정 번호@승인한 파일럿 표본 산출물 id 12자(사람이 적음). 표본 실행이 아닌데 null 이거나 그 표본이 지금 실행과 다르면 precheck 거부(full_run_not_approved). config convert.hwp_full_run_approval. hwp2md.md §0"
        },
    )
    log_level: Literal["debug", "info", "warning"] = "info"
    num_workers: int = Field(
        default=0, ge=0, json_schema_extra={"doc": "0 = 자동. 결과에 영향 없음"}
    )


def sample_problems(sample: Any) -> list[str]:
    """`sample` 꼴(ingest §12.4 와 같은 규칙): {files: int ≥ 1} 또는 {fraction: 0 < p ≤ 1} 중 하나, 다른 키 없음."""
    if sample is None:
        return []
    if not isinstance(sample, dict) or len(sample) != 1:
        return [f"sample 은 {{files: N}} 또는 {{fraction: p}} 하나여야 한다: {sample!r}"]
    ((k, v),) = sample.items()
    if k == "files":
        if type(v) is not int or v < 1:
            return [f"sample.files 는 1 이상 정수: {v!r}"]
        return []
    if k == "fraction":
        if type(v) not in (int, float) or isinstance(v, bool) or not 0 < v <= 1:
            return [f"sample.fraction 은 0 < p ≤ 1: {v!r}"]
        return []
    return [f"sample 의 키는 files 또는 fraction: {k!r}"]


def parse_pilot(raw: dict[str, Any] | None) -> Pilot | None:
    """`pilot` 을 중첩 모델(extra = forbid)로 검증. 파라미터 칸은 dict(스키마 생성기가 배열 안 중첩 모델을 펴지 못해서 —
    spine toolgen 이 `$ref` 원소에서 멈춤), 꼴 검사는 여기서 같은 forbid 규칙으로 한다(ValidationError 는 호출자가 param_invalid 로)."""
    return None if raw is None else Pilot.model_validate(raw)


def pilot_sample_problems(p: ConvertParams) -> list[str]:
    """층 합 ≠ --sample files, 또는 fraction 과 함께 — 오류 pilot_sample_mismatch(판 1(되돌림 1·2회차), D2-0181)."""
    if p.pilot is None or p.sample is None:
        return []
    try:
        pilot = parse_pilot(p.pilot)
    except ValueError:
        return []
    assert pilot is not None
    total = sum(s.count for s in pilot.strata)
    if "fraction" in p.sample:
        return [
            f"pilot 층이 있어 --sample fraction:<p> 은 쓸 수 없다 — 층 몫의 합 {total} 으로 --sample files:{total}"
        ]
    if p.sample.get("files") != total:
        return [
            f"pilot 층 몫의 합은 {total} 인데 --sample files:{p.sample.get('files')} — --sample files:{total} 으로 다시 돌린다"
        ]
    return []


def pilot_problems(p: ConvertParams) -> list[str]:
    """`pilot` 의미 규칙(§7 params.pilot_shape) — 표본 실행이 아니면(sample = null) 보지 않음(읽지 않으므로)."""
    if p.pilot is None or p.sample is None:
        return []
    try:
        pilot = parse_pilot(p.pilot)
    except ValueError as e:
        return [f"pilot 꼴이 틀렸다: {e}"]
    assert pilot is not None
    probs: list[str] = []
    names = [s.name for s in pilot.strata]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        probs.append(f"pilot 층 이름이 겹친다: {dup}")
    uses_text = False
    for s in pilot.strata:
        for w in s.where:
            head, _, rest = w.field.partition(".")
            if head not in FIELD_HEADS or not rest:
                probs.append(
                    f"pilot 층 {s.name}: field 는 raw.<점 경로>·text.<점 경로>·text_rule.<점 경로>: {w.field!r}"
                )
            uses_text = uses_text or head in ("text", "text_rule")
    if uses_text and p.text is None:
        probs.append(
            "pilot 층이 text.·text_rule. 필드를 쓰는데 text 입력(consumes.text)이 없다 — 레시피의 convert 단계 consumes 에 text 를 준다"
        )
    return probs
