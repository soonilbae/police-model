# SPDX-License-Identifier: Apache-2.0
"""묶음 A ↔ 묶음 B 경계 자료형(docs/tools/pdf2md.md §9) — **확정 2026-10-23 06:39 UTC (묶음 A)**.

확정 뒤 바꿀 일이 생기면 여기서 바꾸지 않고 조율자에게 보고한다(묶음 B 가 이 모양에 붙음).

규약(모든 자료형 공통):
- 쪽 번호 `page` 는 언제나 **물리 쪽 1부터**(MinerU `page_idx` + 1).
- 좌표 `bbox`·`boxes` 는 **표시 쪽 크기 대비 0~1, 원점 왼쪽 위 `[x0, y0, x1, y1]`**(MinerU bbox 와 같은 틀 — 쪽 /Rotate 를
  반영한 화면 방향). 글자 간격처럼 pt 가 필요한 값은 `width_pt`·`height_pt`(표시 방향)를 곱해 얻는다.
- 모두 JSON 직렬화 가능(`to_dict()`/`from_dict()` — 정수 키는 문자열로 바뀌었다가 되돌아옴). 절대경로를 담지 않는다
  (EngineJob.pdf_path 는 실행 중에만 쓰고 산출물에 적지 않음).
- 사유 이름은 계약 §2.2.1 의 닫힌 목록. 파일 단위 실패 코드 → exclude_reason 대응은 `exclude_reason_for()`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

# ───────────────────────────── 닫힌 목록(계약 §2.2.1·§2.6) ─────────────────────────────

PAGE_CLASSES = ("T", "P", "G", "O", "I", "V", "B", "E")  # census §2 쪽 분류
# 쪽 분류 → 쪽 제외 사유(빼는 쪽만). T·P·B 는 남김.
PAGE_CLASS_REASON = {
    "I": "scan_image",
    "O": "ocr_layer",
    "V": "vector_only",
    "G": "garbled",
    "E": "page_error",
}
PAGE_REASONS = (
    "scan_image",
    "ocr_layer",
    "vector_only",
    "garbled",
    "page_error",
    "engine_failed",
    "ocr_only_file",
)
FILE_CLASSES = (
    "text",
    "mixed",
    "scan_only",
    "garbled",
    "hangul_missing",
    "empty",
    "broken",
    "image_only",
    "prior_ocr_only",
)
# 파일째 ocr_only 로 빠지는 파일 판정(엔진을 부르지 않음)
OCR_ONLY_FILE_CLASSES = frozenset(
    {"scan_only", "garbled", "hangul_missing", "image_only", "prior_ocr_only"}
)
SCRIPTS = ("ko", "latin", "other")

# MinerU 블록 type(EngineBlock.type — 하위를 펼친 뒤) 표의 정본(계약 §3.4.1, 감사 PD49 — 2026-10-23 확정 뒤 더함).
# 병합(merge.py)은 이 셋을 가져다 쓰고, engine/worker.py 의 KNOWN(엔진 환경에서 단독으로 돌아 import 못 함)은 이것과 같아야 함
# (단위 시험 test_engine_cache::test_block_type_table_single_source 가 대조).
ENGINE_BLOCK_KIND = {
    "doc_title": "heading",
    "paragraph_title": "heading",
    "text": "text",
    "abstract": "text",
    "list": "list",
    "ref_text": "reference",
    "index": "toc",
    "table": "table",
    "image": "figure",
    "chart": "figure",
    "image_caption": "caption",
    "table_caption": "caption",
    "chart_caption": "caption",
    "image_footnote": "caption",
    "table_footnote": "caption",
    "chart_footnote": "caption",  # 그림·표에 딸린 주(D2-0183 ⑱)
}
ENGINE_PART_ROLE = {
    "header": "header",
    "footer": "footer",
    "page_number": "page_number",
    "page_footnote": "footnote",
    "aside_text": "margin_note",
}
ENGINE_FORMULA_TYPES = frozenset({"equation", "interline_equation"})
ENGINE_BLOCK_TYPES = (
    frozenset(ENGINE_BLOCK_KIND) | frozenset(ENGINE_PART_ROLE) | ENGINE_FORMULA_TYPES
)

# failure.code(머리) → exclude_reason. drm:<이름>·engine_error:<종류>·doc_check:<검사> 는 머리로 찾음.
_FAILURE_EXCLUDE = {
    "not_pdf": "conversion_error",
    "empty_file": "conversion_error",
    "open_failed": "conversion_error",
    "zero_pages": "conversion_error",
    "engine_error": "conversion_error",
    "doc_check": "conversion_error",
    "extract_failed": "conversion_error",
    "engine_timeout": "conversion_timeout",
    "drm": "encrypted",
    "password": "encrypted",
}


def failure_head(code: str) -> str:
    """failure.code 의 머리(`drm:HLSW:TYP6` → `drm`) — 장부 files_failed 의 칸 이름."""
    return code.split(":", 1)[0]


def exclude_reason_for(code: str) -> str:
    """파일 단위 failure.code → triage.exclude_reason(계약 §2.2.1 표). 모르는 코드는 KeyError(도구 결함)."""
    return _FAILURE_EXCLUDE[failure_head(code)]


class _Ser:
    """dataclass ↔ dict(JSON) 공용. 하위 클래스가 from_dict 에서 중첩·정수 키를 되돌림."""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)  # type: ignore[call-overload]

    @classmethod
    def _kw(cls, d: dict[str, Any]) -> dict[str, Any]:
        names = {f.name for f in fields(cls)}  # type: ignore[arg-type]
        return {k: v for k, v in d.items() if k in names}


def _intkeys(d: dict[Any, Any] | None) -> dict[int, Any]:
    return {int(k): v for k, v in (d or {}).items()}


# ───────────────────────────── §3.1 바이트 확인 ─────────────────────────────


@dataclass(frozen=True)
class ByteVerdict(_Ser):
    """`pdfbytes.precheck_bytes(path)` 결과 — 파일을 열기 전 바이트만 본 판정(계약 §3.1, §2.2.1 ※ 순서 ①).

    failure_code: None(통과) | "empty_file" | "not_pdf" | "open_failed"(파일을 읽지 못함 — 권한·입출력, 감사 PD44). 암호·DRM 은 여기서 실패시키지 않는다 — encrypt_filter 는 표지이고
    판정은 `textlayer.open_document`(열린 문서의 보안 처리기 판·열기 오류 5 — 계약 판 1.2 §3.1).
    (확정 뒤 고침 2026-10-23: 처음 문안은 drm:<이름> 도 여기서 냈음 — 조율자 통지 ④)
    """

    size: int
    failure_code: str | None
    detail: (
        str | None
    )  # 참고(failure.detail 후보): not_pdf 의 꼴(html·appledouble·magic) 등 — 절대경로 없음
    encrypt_filter: (
        str | None
    )  # 트레일러 /Encrypt 사전의 /Filter 이름(`Standard`·`HLSW:TYP6` …), 없으면 None
    count_zero: bool  # 바이트 쪽 트리 `/Type /Pages` 의 /Count 최댓값이 0 이하(0·음수)(열지 못했을 때 zero_pages 판정, 순서 ④)


@dataclass(frozen=True)
class DocOpen(_Ser):
    """`textlayer.open_document(path, verdict)` 결과 — 순서 ②③④ 뒤 파일 단위 판정.

    failure_code None ⇔ 열렸고 쪽 ≥ 1. 실패 코드: empty_file·not_pdf(ByteVerdict 그대로)·open_failed·zero_pages·password·drm:<이름>.
    pages_total: 열렸으면 pdfium 이 센 쪽 수(0쪽이면 0), 못 열었거나 암호면 None(공용 규칙).
    """

    pages_total: int | None
    failure_code: str | None
    detail: (
        str | None
    )  # pdfium 오류 코드 값 등 참고만(사유를 이 값으로 가르지 않음 — 계약 §2.2.1 ※)
    encrypted_standard: bool  # 열린 문서에 보안 처리기가 있음(판 ≥ 0 — 빈 사용자 암호로 열린 표준 암호) → quality.encrypted_standard


# ───────────────────────────── §3.2 텍스트층 ─────────────────────────────


@dataclass
class PageLayer(_Ser):
    """`textlayer.read_pages(path, pages)` 의 쪽 하나 — pdfium 텍스트층 + 쪽 객체 지표.

    글자는 **pdfium 글자 색인 순서(= 텍스트층 순서)** 의 평행 배열이다(길이가 모두 같음). 한 칸 = 코드포인트 하나.
    - text      정규화 전 원문(제어문자·U+FFFD·사용자 정의 영역 그대로). pdfium 이 만든 공백·줄바꿈(`generated`)도 들어 있음
                — 이것을 이으면 pdfium `get_text_range()` 와 같은 글(쪽 판정 지표의 입력 — census 원형과 같음).
    - boxes     글자 상자(느슨한 상자 = 글꼴 높이·전진 폭 기준). 만든 글자는 이웃 글자에서 얻은 상자 또는 (0,0,0,0)
    - sizes     글꼴 크기(pt). 만든 글자는 0
    - visible   False = 그 글자의 텍스트 객체 렌더 모드가 3(보이지 않음) 또는 7(자르기 경로만) — §3.4.2 ①
    - generated True = 원문에 없는 글자(pdfium 이 낱말 간격·줄 바뀜에서 만든 공백·`\\r`·`\\n`)
    - lines     텍스트층 줄 번호(쪽 안 0부터, 만든 줄바꿈을 지날 때마다 +1 — 같은 기준선 묶음)
    - objs      그 글자가 속한 텍스트 객체의 그리기 순번(쪽 객체 순회 순서 — 형식 XObject 안까지), 모르면 -1
    metrics: 쪽 객체 지표(census 키 — `triage` 가 글자 부류 지표와 합쳐 쪽을 분류):
      cov 그림 덮음 %(24×24 격자) · ima 그림 면적 합 %(겹침 중복, 상한 1000) · imk 1비트 그림 수 · pth 경로 객체 수 ·
      seg 경로 조각 수(census 의 내용 스트림 바이트 대리 — 계약 §3 상수 표) · vis/inv 보이는/보이지 않는 텍스트 객체 수 ·
      bur 뒤에 그린 큰 그림(쪽 면적 50% 이상)에 중심이 묻힌 보이는 텍스트 객체 수
    error: 그 쪽 추출 중 예외가 나면 예외 종류 이름(쪽 판정 E), 그때 글자 배열은 비고 metrics 는 0.
    """

    page: int
    width_pt: float
    height_pt: float
    rotation: int
    text: str = ""
    boxes: list[tuple[float, float, float, float]] = field(default_factory=list)
    sizes: list[float] = field(default_factory=list)
    visible: list[bool] = field(default_factory=list)
    generated: list[bool] = field(default_factory=list)
    hyphen: list[bool] = field(
        default_factory=list
    )  # 글자마다 pdfium 줄끝 하이픈 표시(FPDFText_IsHyphen = 1). 기본 빈 리스트 = 전부 False. 묶음 B(merge.py)가 이 이름·꼴로 읽음 — 바꾸려면 조율자 경유(계약 판 2 §9)
    lines: list[int] = field(default_factory=list)
    objs: list[int] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    error: str | None = None

    def visible_text(self) -> str:
        """보이는 글자만 이은 글(§3.4.2 ①의 「보이지 않는 글자를 뺀 것」 — 정규화 전)."""
        return "".join(c for c, v in zip(self.text, self.visible, strict=True) if v)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> PageLayer:
        kw = cls._kw(d)
        kw["boxes"] = [tuple(b) for b in kw.get("boxes", [])]
        return cls(**kw)


# ───────────────────────────── §3.2 쪽 판정 ─────────────────────────────


@dataclass(frozen=True)
class TriageConfig(_Ser):
    """쪽 판정 문턱(파라미터 = config `convert.pdf_triage.*`). 계약 상수(SCAN_FILE 등)는 triage.py 에 있음."""

    page_min_chars: int
    garbled_page_share: float
    garbled_file_share: float
    hangul_missing_char_ratio: float
    invisible_ocr_layer: str = "exclude_and_count"
    revive_prior_ocr_only: bool | None = None
    # (확정 뒤 더함 2026-10-23 — 계약 판 1.2 §2.3 새 파라미터, config convert.pdf_triage.vector_path_segments)
    # 벡터만 쪽 V 판정의 쪽 경로 조각 수 합 문턱. None 이면 triage.classify 가 멈춤(값을 지어내지 않음).
    vector_path_segments: int | None = None

    @classmethod
    def from_params(cls, p: Any) -> TriageConfig:
        """ConvertParams(또는 같은 이름의 속성을 가진 무엇이든)에서. 기본값이 있는 칸은 속성이 없으면 기본값."""
        kw = {}
        for f in fields(cls):
            if hasattr(p, f.name):
                kw[f.name] = getattr(p, f.name)
        return cls(**kw)


@dataclass
class TriageResult(_Ser):
    """`triage.classify(layers, cfg, script)` 결과 — 파일 하나의 쪽·파일 판정(계약 §3.2.2·§3.2.3·§3.2.4).

    - page_classes: 판정한 쪽 전부 → T P G O I V B E
    - excluded: 뺀 쪽 → 쪽 사유. 파일째 ocr_only 면 **모든 쪽**(쪽 자체 사유가 없는 T·P·B 쪽은 `ocr_only_file`)
    - kept: 남은 쪽(오름차순) — 엔진에 넘길 쪽. ocr_only 면 []. near_empty(모든 쪽 B)면 모든 쪽(표식만 남는 쪽 —
      엔진을 부를지는 묶음 B, 계약 「md 는 표식만 든 그대로」)
    - exclude_reason: 파일 단위 None | "ocr_only" | "near_empty" | "conversion_error"(모든 쪽이 추출 예외 E — 그때
      failure_code = "extract_failed", 계약 판 1.3 D2-0183 ⑦). 바이트·열기 실패는 DocOpen 쪽 — 여기 오지 않음
    - flags: triage 가 붙이는 레코드 flag(`ocr_only`·`prior_ocr_only`·`near_empty` — enums.triage_flags 이름)
    - page_stats: 쪽 → {chars(공백 아닌 글자 — 보이는+보이지 않는), visible_chars, invisible_chars, eojeol_n,
      eojeol_mean(보이는 텍스트층 한글 어절 — 띄어쓰기 탐지 입력, 어절이 없으면 None), pua, c01, nul, ctl}
    - legacy: revive_prior_ocr_only = false 일 때 옛 규칙의 판정 근거 {scanned, garbled, reasons[]} (아니면 None)
    """

    script: str
    pages_total: int
    page_classes: dict[int, str]
    file_class: str
    excluded: dict[int, str]
    kept: list[int]
    exclude_reason: str | None
    flags: list[str] = field(default_factory=list)
    page_stats: dict[int, dict[str, Any]] = field(default_factory=dict)
    legacy: dict[str, Any] | None = None
    # (확정 뒤 더함 2026-10-23 — 계약 판 1.3 D2-0183 ⑦) exclude_reason = conversion_error 일 때만 "extract_failed"
    failure_code: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TriageResult:
        kw = cls._kw(d)
        for k in ("page_classes", "excluded", "page_stats"):
            kw[k] = _intkeys(kw.get(k))
        return cls(**kw)


# ───────────────────────────── §3.3 엔진 ─────────────────────────────


@dataclass
class EngineBlock(_Ser):
    """MinerU middle JSON(docvortex.middle 2.0)의 블록 하나 — 쓰는 부분만(계약 §3.3.5).

    - type: MinerU type 이름 그대로. 그림·표·차트 블록의 하위(content 안 `image_body`·`table_caption` …)는 **펼쳐서**
      자기 블록으로 낸다 — `*_body` 는 부모 type(`image`·`table`·`chart`)으로, 설명·각주는 하위 type 그대로
      (`image_caption`·`table_caption`·`chart_caption`·`image_footnote`·`table_footnote`·`chart_footnote`).
      순서는 middle JSON 에 나온 순서 그대로(다시 정렬하지 않음 — D2-0029).
    - index: MinerU 의 읽기 순서 번호(쪽 안). 펼친 하위는 자기 index(없으면 부모 index)
    - group: 펼친 하위면 부모 type(`image`·`table`·`chart`), 아니면 None. group_index = 부모 블록의 index
    - bbox: 0~1, 원점 왼쪽 위
    - content: 블록 글(MinerU 문자열 — span 을 이은 것). 목차(`index`)처럼 줄 묶음이 중첩된 블록은 항목 사이 `\\n`.
      표(`table`)는 "" 이고 표는 html 에. 그림 몸체는 ""
    - inline_equations: content 안 행내 수식 span(`equation_inline`)의 [start, end) 코드포인트 범위
    - level·continues_prev: MinerU 값(없으면 None)
    """

    type: str
    index: int
    bbox: tuple[float, float, float, float]
    content: str = ""
    level: int | None = None
    continues_prev: bool | None = None
    html: str | None = None
    group: str | None = None
    group_index: int | None = None
    inline_equations: list[tuple[int, int]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EngineBlock:
        kw = cls._kw(d)
        kw["bbox"] = tuple(kw["bbox"])
        kw["inline_equations"] = [tuple(x) for x in kw.get("inline_equations", [])]
        return cls(**kw)


@dataclass
class EnginePage(_Ser):
    page: int  # 1부터(= MinerU page_idx + 1 — 쪽 범위로 나눠 돌려도 원본 번호)
    width_pt: float  # MinerU 가 본 쪽 크기(docvortex_layout) — 없으면 0
    height_pt: float
    blocks: list[EngineBlock] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EnginePage:
        kw = cls._kw(d)
        kw["blocks"] = [EngineBlock.from_dict(b) for b in kw.get("blocks", [])]
        return cls(**kw)


@dataclass
class EngineEvents(_Ser):
    """엔진 로그에서 쪽별로 수거한 것(계약 §3.3.4 ④, v1 H3)."""

    dropped_blocks: dict[int, int] = field(
        default_factory=dict
    )  # 쪽 → 정규화가 버린 블록 수(`dropped=N`)
    post_ocr: int | None = (
        None  # 후처리 OCR 인식 조각 수(진행 막대 수거) — 수거 못 하면 None(0 과 다름)
    )
    warnings: list[str] = field(default_factory=list)  # 경고 줄(절대경로 지운 것, 최대 50줄)
    unknown_types: dict[str, int] = field(
        default_factory=dict
    )  # 펼친 뒤 §3.4.1 표에 없는 type → 수(기록만)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EngineEvents:
        kw = cls._kw(d)
        kw["dropped_blocks"] = _intkeys(kw.get("dropped_blocks"))
        return cls(**kw)


@dataclass
class EngineResult(_Ser):
    """엔진 결과 하나(파일 하나 또는 쪽 범위 하나) — 캐시에 이 꼴 그대로 들어감."""

    engine: str  # mineru | fake
    tier: str
    pages: list[EnginePage]
    events: EngineEvents
    versions: dict[str, str]  # 그 실행의 판(engine_versions — 캐시 키·manifest 와 같은 값)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EngineResult:
        kw = cls._kw(d)
        kw["pages"] = [EnginePage.from_dict(p) for p in kw.get("pages", [])]
        kw["events"] = EngineEvents.from_dict(kw.get("events") or {})
        return cls(**kw)


@dataclass(frozen=True)
class EngineJob(_Ser):
    """엔진 작업 하나 = 파일 하나(계약 §3.3.1). pages = triage.kept(1부터, 오름차순)."""

    job_id: str  # 레코드 id 등 — 결과 대조용(산출에 그대로 남겨도 됨)
    pdf_path: str  # 실행 중 열 경로(절대경로 가능 — 산출물에 쓰지 않음)
    file_sha256: str
    pages: tuple[int, ...]


@dataclass
class EngineFailure(_Ser):
    """파일째 실패(재시도 뒤에도 모든 범위 실패) — 레코드 failure 로 옮김."""

    code: str  # engine_error:<종류> | engine_timeout
    detail: str  # 첫 줄 ≤ 200자, 절대경로 없음
    log_lines: list[str] = field(
        default_factory=list
    )  # 엔진 출력 앞 60줄 + 뒤 40줄(절대경로 바꿈) → logs/engine_failures/


@dataclass
class EngineOutcome(_Ser):
    """`EngineSession.run(job)` 결과(계약 §3.3.4 의 재시도·쪽 격리를 거친 뒤).

    - result: 성공한 쪽만 모은 결과(시도 1 전체, 또는 시도 2 의 성공 범위들을 쪽 순으로 합친 것). 모두 실패면 None
    - failed_pages: 시도 2 에서도 실패한 범위의 쪽 → pages_excluded reason `engine_failed`
    - failure: 모든 범위가 실패했을 때만(그때 failed_pages = 작업의 모든 쪽)
    - attempts: [{attempt: 1|2, pages: [첫 쪽, 끝 쪽], n: 쪽 수, ok, kind(ok·timeout·crash·error:<예외>·oom), seconds,
      cache_hit}] — measure engine_runs 의 재료
    """

    job_id: str
    result: EngineResult | None
    failed_pages: list[int] = field(default_factory=list)
    failure: EngineFailure | None = None
    cache_hit: bool = False
    attempts: list[dict[str, Any]] = field(default_factory=list)

    @property
    def first_ok(self) -> bool:
        """시도 1 의 범위가 모두 성공(캐시 적중 포함). standard 는 큰 파일을 시도 1 에서도 여러 범위로 나눔."""
        a1 = [a for a in self.attempts if a["attempt"] == 1]
        return bool(a1) and all(a["ok"] for a in a1)

    @property
    def retry_ok(self) -> bool:
        """시도 1 의 어느 범위가 실패했고 시도 2 의 범위가 모두 성공."""
        a2 = [a for a in self.attempts if a["attempt"] == 2]
        return bool(a2) and all(a["ok"] for a in a2)

    @property
    def timeouts(self) -> int:
        return sum(1 for a in self.attempts if a["kind"] == "timeout")

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EngineOutcome:
        kw = cls._kw(d)
        if kw.get("result") is not None:
            kw["result"] = EngineResult.from_dict(kw["result"])
        if kw.get("failure") is not None:
            kw["failure"] = EngineFailure(**kw["failure"])
        return cls(**kw)


# ───────────────────────────── 점검 결과 ─────────────────────────────


@dataclass(frozen=True)
class Problem(_Ser):
    """시작 전 점검 하나의 실패 — `envcheck.check_engine_env` 가 돌려줌(checks.py 가 status.json failures 로 옮김)."""

    item: str  # precheck 항목 이름(tool.toml [precheck].items — env.engine_pins …)
    error: str  # tool.toml [errors] 이름
    message: str  # 무엇이·왜(두 값을 함께 — 절대경로는 <repo>/… 로)
