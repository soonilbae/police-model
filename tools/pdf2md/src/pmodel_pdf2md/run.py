# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·P·R·Q·C …), 진행 줄 출력
"""convert 실행(docs/tools/pdf2md.md §2·§3·§4·§5) — 행 고르기·표본·청크·partial·파일 하나 변환·조립·manifest.

파일 하나의 흐름(§3): 바이트 확인(A pdfbytes) → 열기(A textlayer) → 쪽 판정(A triage) → 엔진(A engine, 남은 쪽만)
→ 병합(merge) → 렌더(render) → 문서 단위 검사(checks.doc_check — 어기면 그 문서만 conversion_error 로 격리).
청크(id 순 CHUNK_FILES 개)마다 부분 산출물(_vendor/partial)에 원자적으로 쓰고 receipt — 같은 명령을 다시 돌리면 끝난 청크를 건너뜀.
"""

from __future__ import annotations

import concurrent.futures
import concurrent.futures.process
import hashlib
import importlib
import json
import multiprocessing
import os
import resource
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from dataclasses import fields as dc_fields
from pathlib import Path
from typing import Any

import zstandard

from . import TOOL, TOOL_VERSION
from . import checks as C
from . import errors as E
from . import labels as LB
from . import ledger as LG
from . import quality as Q
from . import render as R
from ._vendor import keyindex as K
from ._vendor import manifest as M
from ._vendor import partial as P
from .meaning import MEASURES_MEANING, subset
from .merge import TEXT_KINDS, PageOut, merge_page, reclassify_band_blocks
from .model import EngineJob, PageLayer, TriageConfig, exclude_reason_for
from .params import CACHE_IGNORE, CONTRACT_VERSION, DIGITS_ONLY_MEASURES, ConvertParams

ROLE = "md"
TYPE = "md_docs"
COMMAND = "convert"
CHUNK_FILES = 32  # 청크 = 고른 행 id 순 32개(§5.1)
SHARD_RECORDS = 1000  # 산출 샤드 하나의 레코드 수(content_id 에 영향 — 도구 상수)
ZSTD_LEVEL = 10
PAGE_SIZE_TOL_PT = 1.0  # 엔진 쪽 크기와 텍스트층 자르기 상자 크기의 허용 차이(pt) — 넘으면 경고·measure(판 1.6, PD45)
CRASH_EXIT = 75  # 시험 손잡이 PMODEL_PDF2MD_CRASH_AFTER=<k>: 이번 실행에서 새 청크 k 개 뒤 이 끝 코드로 죽음(재개 시험)
DETAIL_MAX = 200
SRC_DIR = Path(__file__).resolve().parents[1]  # <root>/tools/pdf2md/src
REPO_ROOT = Path(__file__).resolve().parents[4]  # <root>
MEASURE_NAMES = tuple(
    n for n in MEASURES_MEANING.get("names", {}) if n not in DIGITS_ONLY_MEASURES
)  # convert 의 measure 이름(digits 전용 이름은 뺌 — 판 2 산출과 같은 집합)


class Fail(Exception):  # noqa: N818 — 실행을 멈추는 분류된 실패(status.json error_type)
    def __init__(
        self,
        error_type: str,
        message: str,
        failures: list[dict[str, Any]] | None = None,
        *,
        precheck: bool = False,
    ) -> None:
        super().__init__(message)
        self.error_type, self.message, self.failures = error_type, message, failures or []
        self.precheck = (
            precheck  # 시작 전 검사 실패 — 끝 코드는 언제나 2(spine.md §5.4 「도구 끝 코드」)
        )

    @property
    def exit_code(self) -> int:
        return 2 if self.precheck else E.exit_code(self.error_type)


@dataclass
class Side:
    """레코드 밖에서 measure 로만 가는 파일 하나의 값(청크 파일에 레코드와 함께 저장 — 재개해도 같은 measure)."""

    file_class: str | None = None
    script: str | None = None
    page_classes: dict[str, int] = field(default_factory=dict)
    pages_blank: int = 0
    encrypted_standard: bool = False
    engine_called: bool = False
    engine: dict[str, Any] = field(default_factory=dict)
    stats: dict[str, int] = field(default_factory=dict)
    stripped_by_kind: dict[str, int] = field(default_factory=dict)
    post_ocr: int | None = None
    unknown_lang: str | None = None
    unknown_types: dict[str, int] = field(default_factory=dict)
    doc_check: list[str] = field(default_factory=list)
    failure_log: list[str] = field(default_factory=list)
    labels: dict[str, int] = field(default_factory=dict)
    columns: dict[str, int] = field(default_factory=dict)
    low_output: int = 0
    gpu_seconds: float = 0.0
    page_size_mismatch: list[int] = field(default_factory=list)
    page_size_unknown: int = 0
    parts_reclassified: dict = field(default_factory=dict)  # 계약 판 2: 띠 바로잡기 통계 dict


# ───────────────────────────── 엔진·판정(묶음 A) 접점 ─────────────────────────────


def _mod(name: str) -> Any:
    return importlib.import_module(f"{__package__}.{name}")


def triage_config(p: ConvertParams) -> TriageConfig:
    return TriageConfig(
        **{f.name: getattr(p, f.name) for f in dc_fields(TriageConfig) if hasattr(p, f.name)}
    )


def engine_check() -> Any:
    """precheck env.* — 묶음 A envcheck.check_engine_env(params, repo_root) → (Problem 목록, facts)."""
    return _mod("envcheck").check_engine_env


def open_engine(p: ConvertParams, ctx: C.Ctx) -> Any:
    """엔진 세션(묶음 A — engine.get_engine(name).open(EngineContext)), 컨텍스트 관리자. .versions·.run_many(jobs)."""
    eng = _mod("engine")
    work = ctx.work_dir / "pdf2md"
    redact = {
        k: str(d)
        for k, d in (
            ("<corpus>", ctx.corpus_dir),
            ("<work>", ctx.work_dir),
            ("<output>", ctx.output_dir),
            ("<repo>", ctx.repo_root),
        )
        if d is not None
    }
    ectx = eng.EngineContext(
        tier=p.tier,
        seed=p.seed,
        workdir=work,
        repo_root=ctx.repo_root,
        cache_dir=work / "engine_cache",
        engine_version=p.engine_version,
        redact=redact,
    )
    return eng.get_engine(p.engine).open(ectx)


class LazyEngine:
    """엔진 세션을 **필요할 때** 연다 — 판 정보(캐시 키 재료)는 시작 전 검사가 잰 facts 에서 먼저 받아, 같은 키의 완성본이
    있으면 엔진(mineru 면 이름공간·VLM 서버·워커)을 띄우지 않음. 연 뒤에는 세션의 판이 facts 와 같은지 대조(다르면 멈춤)."""

    def __init__(self, p: ConvertParams, ctx: C.Ctx, facts: dict[str, Any]) -> None:
        self.p, self.ctx, self.facts = p, ctx, facts
        self._cm: Any = None
        self.session: Any = None
        self.versions: dict[str, Any] = dict(facts.get("engine_versions") or {})
        if not self.versions:  # facts 가 판을 주지 못한 경우만 — 세션을 열어 판을 받음
            self._open()

    def _open(self) -> Any:
        if self.session is None:
            self._cm = open_engine(self.p, self.ctx)
            self.session = self._cm.__enter__()
            got = dict(self.session.versions)
            if self.versions and got != self.versions:
                raise Fail(
                    "engine_version_mismatch",
                    f"엔진 세션 판 {got} ≠ 시작 전 검사가 잰 판 {self.versions}",
                )
            self.versions = got
        return self.session

    def run_many(self, jobs: list[EngineJob]) -> Any:
        return self._open().run_many(jobs)

    @property
    def weights_lock_sha256(self) -> str | None:
        if self.session is not None:
            return getattr(self.session, "weights_lock_sha256", None)
        return self.facts.get("weights_lock_sha256")

    @property
    def run_context(self) -> dict[str, Any]:
        if self.session is not None:
            return dict(getattr(self.session, "run_context", {}) or {})
        return {
            "engine": self.p.engine,
            "opened": False,
            "network_mode": self.facts.get("network_mode"),
        }

    def close(self) -> None:
        if self._cm is not None:
            self._cm.__exit__(None, None, None)
            self._cm = self.session = None


# ───────────────────────────── 레코드 ─────────────────────────────


def _base(
    row: dict[str, Any], p: ConvertParams, engine_version: str, script: str
) -> dict[str, Any]:
    sid = row["id"]
    return {
        "id": "md:" + sid[4:],
        "source_id": sid,
        "md": "",
        "page_basis": "pdf-physical",
        "pages_total": None,
        "page_map": [],
        "pages_excluded": [],
        "extractor": {"tool": TOOL, "engine": p.engine, "engine_version": engine_version},
        "quality": {
            "body_chars": 0,
            "file_class": None,
            "script": script,
            "pages_respaced": None,
            "chars_stripped": None,
            "chars_unplaced": None,
            "invisible_chars_removed": None,
            "pua_chars": None,
            "engine_dropped_blocks": None,
            "encrypted_standard": False,
            "content_sha256": None,
        },
        "triage": {"flags": [], "exclude_reason": None},
        "page_parts": [],
        "tables": [],
        "figures": [],
        "blocks": [],
        "line_ends": [],
    }


def _first_line(s: str | None) -> str:
    return ((s or "").strip().splitlines() or [""])[0][:DETAIL_MAX]


def _fail_record(rec: dict[str, Any], code: str, detail: str | None) -> dict[str, Any]:
    """파일 실패 레코드 한 규칙(D2-0185 ④): conversion_error·conversion_timeout·encrypted 면 failure.code 와 무관하게
    md ""·page_map []·pages_excluded []·pages_total null, 만든 본문·위치 칸은 버림. 버린 본문을 잰 quality 값도 null(재지 않음)."""
    reason = exclude_reason_for(code)
    rec.update(
        {
            "md": "",
            "pages_total": None,
            "page_map": [],
            "pages_excluded": [],
            "page_parts": [],
            "tables": [],
            "figures": [],
            "blocks": [],
            "line_ends": [],
        }
    )
    q = rec["quality"]
    for k in (
        "pages_respaced",
        "chars_stripped",
        "chars_unplaced",
        "invisible_chars_removed",
        "pua_chars",
        "engine_dropped_blocks",
    ):
        q[k] = None
    q["body_chars"] = 0
    q["content_sha256"] = content_sha256("")
    rec["triage"] = {"flags": [reason], "exclude_reason": reason}
    rec["failure"] = {"code": code, "detail": _first_line(detail) or code}
    return rec


def content_sha256(md: str) -> str:
    s = "".join(R.strip_markers(md).split())
    return M.KEY_PREFIX + hashlib.sha256(s.encode("utf-8")).hexdigest()


def _redact(s: str, ctx: C.Ctx) -> str:
    for k, d in (
        ("<corpus>", ctx.corpus_dir),
        ("<work>", ctx.work_dir),
        ("<output>", ctx.output_dir),
        ("<repo>", ctx.repo_root),
    ):
        if d is not None:
            s = s.replace(os.path.realpath(d), k).replace(str(d), k)
    return s


@dataclass
class Prep:
    """변환 전 단계(바이트·열기·쪽 판정)를 마친 파일 하나 — done 이면 레코드가 이미 끝남(엔진을 부르지 않음)."""

    row: dict[str, Any]
    rec: dict[str, Any]
    side: Side
    done: bool = True
    path: Path | None = None
    layers: dict[int, PageLayer] = field(default_factory=dict)
    tri: Any = None
    kept: list[int] = field(default_factory=list)

    def job(self) -> EngineJob | None:
        if self.done or self.tri.exclude_reason == "near_empty" or not self.kept:
            return None
        return EngineJob(
            job_id=self.rec["id"],
            pdf_path=str(self.path),
            file_sha256=self.row["sha256"],
            pages=tuple(self.kept),
        )


def prepare(row: dict[str, Any], p: ConvertParams, ctx: C.Ctx, versions: dict[str, str]) -> Prep:
    """§3.1·§3.2 — 바이트 확인 → 열기 → 쪽 판정(CPU 만). 파일의 실패는 예외가 아니라 레코드 표시."""
    tri_mod, tl, pb = _mod("triage"), _mod("textlayer"), _mod("pdfbytes")
    lang = (row.get("origin") or {}).get("lang")
    # 파일럿 방식은 선정 목록의 script 열(D2-0183 ㉒), 보통 방식은 origin.lang → script_for
    script = row.get("script") or tri_mod.script_for(lang, p.script_default)
    side = Side(script=script)
    if lang and lang.strip().lower().split("-")[0] not in tri_mod.LANG_SCRIPT:
        side.unknown_lang = lang
    rec = _base(row, p, versions.get(p.engine) or "", script)
    if row.get("format") == "image":
        side.file_class = "image_only"
        rec["quality"]["file_class"] = "image_only"
        rec["quality"]["content_sha256"] = content_sha256("")
        rec["triage"] = {"flags": ["ocr_only"], "exclude_reason": "ocr_only"}
        return Prep(row, rec, side)
    path = (ctx.corpus_dir or Path(".")) / (row.get("path_on_disk") or row["path"])
    try:
        verdict = pb.precheck_bytes(path)
        doc = None if verdict.failure_code else tl.open_document(path, verdict)
    except OSError as e:  # 읽을 수 없는 파일(권한 등) — 그 파일만 실패로 격리, 실행은 계속(PD44)
        side.file_class = rec["quality"]["file_class"] = "broken"
        return Prep(
            row,
            _fail_record(rec, "open_failed", f"파일을 읽지 못함 {type(e).__name__}: {e.strerror}"),
            side,
        )
    if verdict.failure_code:
        side.file_class = rec["quality"]["file_class"] = "broken"
        return Prep(row, _fail_record(rec, verdict.failure_code, verdict.detail), side)
    assert doc is not None
    if doc.failure_code:
        side.file_class = rec["quality"]["file_class"] = "broken"
        return Prep(row, _fail_record(rec, doc.failure_code, doc.detail), side)
    side.encrypted_standard = bool(doc.encrypted_standard)
    rec["quality"]["encrypted_standard"] = side.encrypted_standard
    try:
        layers: list[PageLayer] = tl.read_pages(path, None)
    except Exception as e:  # noqa: BLE001 — 파일 하나의 추출 예외가 실행을 세우지 않게(데이터 실패는 격리 — 레코드 표시)
        side.file_class = rec["quality"]["file_class"] = "broken"
        return Prep(
            row,
            _fail_record(rec, "extract_failed", f"텍스트층 읽기 예외 {type(e).__name__}: {e}"),
            side,
        )
    tri = tri_mod.classify(layers, triage_config(p), script)
    side.file_class = tri.file_class
    side.page_classes = dict(Counter(tri.page_classes.values()))
    rec["quality"]["file_class"] = tri.file_class
    rec["pages_total"] = tri.pages_total
    rec["pages_excluded"] = [{"page": k, "reason": v} for k, v in sorted(tri.excluded.items())]
    rec["triage"] = {"flags": sorted(set(tri.flags)), "exclude_reason": tri.exclude_reason}
    if tri.failure_code:  # 모든 쪽 추출 예외(쪽 판정이 모두 E) — extract_failed(판 1.3 ⑦)
        return Prep(
            row, _fail_record(rec, tri.failure_code, "모든 쪽에서 텍스트층 추출 예외"), side
        )
    if tri.exclude_reason == "ocr_only":
        rec["quality"]["content_sha256"] = content_sha256("")
        return Prep(row, rec, side)
    return Prep(
        row,
        rec,
        side,
        done=False,
        path=path,
        layers={L.page: L for L in layers},
        tri=tri,
        kept=list(tri.kept),
    )


def _drop_processing_counts(side: Side) -> None:
    """문서 단위 검사로 격리된 문서의 처리 중 셈을 지움(measure = 레코드에 남은 결과의 합 — 계약 §2.6 「measure 의 셈 범위」).
    엔진을 부른 사실(engine_called·engine·gpu_seconds·post_ocr·unknown_types)과 쪽 판정·파일 판정은 그대로 — 격리 수는 doc_check 가 센다."""
    side.stats = {}
    side.stripped_by_kind = {}
    side.parts_reclassified = {}
    side.labels = {}
    side.columns = {}
    side.pages_blank = 0
    side.low_output = 0
    side.page_size_mismatch = []


def finish(prep: Prep, out: Any, p: ConvertParams, ctx: C.Ctx) -> tuple[dict[str, Any], Side]:
    """§3.4~§3.6 — 엔진 결과(out = EngineOutcome | None) → 병합·렌더·문서 단위 검사."""
    rec, side, tri, by_page = prep.rec, prep.side, prep.tri, prep.layers
    if prep.done:
        return rec, side
    kept = list(prep.kept)
    epages: dict[int, Any] = {}
    events = None
    if out is not None:
        side.engine_called = True
        side.engine = {
            "cache_hit": bool(out.cache_hit),
            "first_ok": out.first_ok,
            "retry_ok": out.retry_ok,
            "timeouts": out.timeouts,
            "failed": out.failure is not None,
            "pages_isolated": len(out.failed_pages) if out.failure is None else 0,
        }
        if p.tier == "standard":
            side.gpu_seconds = round(sum(float(a.get("seconds") or 0) for a in out.attempts), 3)
        if out.failure is not None:
            side.failure_log = [_redact(x, ctx) for x in out.failure.log_lines]
            return _fail_record(rec, out.failure.code, _redact(out.failure.detail, ctx)), side
        failed = set(out.failed_pages)
        if failed:
            rec["pages_excluded"] = sorted(
                rec["pages_excluded"] + [{"page": k, "reason": "engine_failed"} for k in failed],
                key=lambda e: e["page"],
            )
            kept = [k for k in kept if k not in failed]
        if out.result is not None:
            epages = {ep.page: ep for ep in out.result.pages}
            # 엔진이 본 쪽 크기 ≠ 텍스트층(자르기 상자) 크기 — 좌표 맞춤이 어긋날 수 있음: 경고·measure(PD45)
            for ep in out.result.pages:
                lay = prep.layers.get(ep.page)
                if lay is None:
                    continue
                if (
                    not ep.width_pt or not ep.height_pt
                ):  # 엔진이 쪽 크기를 주지 않음(0) — 「모름」, 불일치로 세지 않음
                    side.page_size_unknown += 1
                    continue
                if (
                    abs(ep.width_pt - lay.width_pt) > PAGE_SIZE_TOL_PT
                    or abs(ep.height_pt - lay.height_pt) > PAGE_SIZE_TOL_PT
                ):
                    side.page_size_mismatch.append(ep.page)
            events = out.result.events
    side.pages_blank = sum(1 for k in kept if tri.page_classes.get(k) == "B")
    unknown: Counter = Counter()
    pages_out: list[PageOut] = []
    st: Counter = Counter()
    by_kind: Counter = Counter()
    for k in kept:
        ps = tri.page_stats.get(k) or {}
        po = merge_page(
            by_page[k],
            epages.get(k),
            respace=p.respace,
            detect_len=p.spacing_detect_word_len,
            min_words=Q.MIN_HANGUL_WORDS,
            eojeol_fn=Q.eojeol_len,
            layer_words=(ps.get("eojeol_mean"), int(ps.get("eojeol_n") or 0)) if ps else None,
            unknown=unknown,
        )
        # §3.4.4 처리 뒤 검사: 소실 쪽(쪽 텍스트층 기준 — 어절 수 조건은 거기서 봄)의 출력 블록 어절 평균이 여전히 > fail.
        # 출력은 줄끝 공백을 지우므로 어절 수가 줄어 — 출력 쪽에 어절 수 하한을 다시 걸지 않음
        if po.eojeol_after is not None and po.eojeol_after > p.spacing_fail_word_len:
            po.flags.append("spacing_fail")
        sw = Q.column_switches(
            [(*b.bbox, len("".join(b.text.split()))) for b in po.blocks if b.kind in TEXT_KINDS]
        )
        po.column_switches = sw
        if sw is not None:
            side.columns["two_column_pages"] = side.columns.get("two_column_pages", 0) + 1
            key = "switches_eq_1" if sw <= 1 else "switches_gt_1"
            side.columns[key] = side.columns.get(key, 0) + 1
            if sw > 1:
                po.flags.append("column_order_suspect")
        st.update(po.stats)
        by_kind.update(po.stripped_by_kind)
        pages_out.append(po)
    # 계약 판 2: 띠 바로잡기(§3.4.1) — 쪽 부속으로 옮긴 블록을 집계
    band_stats = reclassify_band_blocks(pages_out)
    side.parts_reclassified = band_stats
    # pdf2md.parts 에도 반영: 옮긴 블록의 역할별 수를 st 에 더함
    for _role, _cnt in (band_stats.get("by_role") or {}).items():
        st[f"part_{_role}"] = st.get(f"part_{_role}", 0) + _cnt

    per_page = {
        po.page: Q.nonspace_count(
            [b.text for b in po.blocks]
            + [c.text for b in po.blocks if b.table for row_ in b.table.rows for c in row_]
        )
        for po in pages_out
    }
    low = set(Q.low_output_pages(per_page))
    for po in pages_out:
        if po.page in low:
            po.flags.append("low_output")
    side.low_output = len(low)
    parts = [x for po in pages_out for x in po.parts]
    labels, conflict = LB.compute(kept, parts)
    side.labels = {
        "pages_with_label": sum(1 for v in labels.values() if v is not None),
        "pages_label_conflict": conflict,
    }
    doc_r = R.render_doc(pages_out, labels)
    st["comment_escaped"] += doc_r.pop("comment_escaped")
    rec.update(doc_r)
    dropped = sum(events.dropped_blocks.values()) if events is not None else 0
    side.post_ocr = events.post_ocr if events is not None else None
    side.unknown_types = (
        dict(events.unknown_types) if events is not None and events.unknown_types else dict(unknown)
    )
    st["line_ends"] = len(rec["line_ends"])
    side.stats = dict(st)
    side.stripped_by_kind = dict(by_kind)
    flags = set(rec["triage"]["flags"])
    if st["chars_stripped"]:
        flags.add("text_stripped")
    if st["formula_blocks"]:
        flags.add("parts_dropped")
    if dropped or (events is not None and events.warnings) or side.page_size_mismatch:
        flags.add("engine_warning")  # 쪽 크기 불일치도 엔진 경고(D2-0190 ④)
    rec["triage"]["flags"] = sorted(flags)
    q = rec["quality"]
    q.update(
        {
            "body_chars": R.body_chars(rec["md"]),
            "pages_respaced": sum(1 for po in pages_out if "respaced" in po.flags),
            "chars_stripped": st["chars_stripped"],
            "chars_unplaced": st["chars_unplaced"],
            "invisible_chars_removed": st["invisible"],
            "pua_chars": st["pua"],
            "engine_dropped_blocks": dropped if events is not None else None,
            "content_sha256": content_sha256(rec["md"]),
        }
    )
    bad = C.doc_check(rec, by_page)
    if bad:
        # measure 는 레코드에 남은 결과만 셈 — 격리된 문서의 처리 중 셈은 뺌(격리 수는 doc_check_failures)
        _drop_processing_counts(side)
        side.doc_check = sorted(bad)
        name = sorted(bad)[0]
        rec = _fail_record(rec, f"doc_check:{name}", "; ".join(bad[name])[:DETAIL_MAX])
        rec["quality"]["file_class"] = tri.file_class
        rec["quality"]["encrypted_standard"] = side.encrypted_standard
    return rec, side


# ───────────────────────────── measures ─────────────────────────────


def _sum(d: list[dict[str, int]]) -> dict[str, int]:
    c: Counter = Counter()
    for x in d:
        c.update(x)
    return dict(sorted(c.items()))


def _n_workers() -> int:
    """D2-0226 ③ — 문서 단위 병렬 프로세스 수: min(CPU 코어, env 상한, 64).
    64 상한: v1 의 805 스레드 사고 방지(§13). env PMODEL_PDF2MD_WORKERS = 없으면 코어 수.
    이 값은 실행 환경 변수이므로 content_id·cache_ignore·derivation_key 에 포함하지 않음."""
    cpu = os.cpu_count() or 1
    cap = int(os.environ.get("PMODEL_PDF2MD_WORKERS") or 0) or cpu
    return min(cpu, cap, 64)


def _cancel(futs: list[Any]) -> None:
    for f in futs:
        f.cancel()


def _prepare_one(
    row: dict[str, Any], p: ConvertParams, ctx: C.Ctx, versions: dict[str, str]
) -> Prep:
    """프로세스 풀 일꾼 — prepare 래핑(D2-0226 ③). 모듈 최상위 함수: ProcessPoolExecutor(spawn) 에서 피클 가능해야 함.
    입력 파일 자체의 문제(손상·암호 등)는 prepare 가 레코드로 적음. 그 밖의 예외(프로그래밍 오류·환경 문제)는 레코드로 바꾸지 않고
    그대로 올려 실행 실패(internal_error, 끝 코드 1)로 끝낸다 — 결함이 「추출 실패 파일 몇 편」으로 묻히지 않게(계약 §2.5)."""
    return prepare(row, p, ctx, versions)


def _finish_one(prep: Prep, out: Any, p: ConvertParams, ctx: C.Ctx) -> tuple[dict[str, Any], Side]:
    """프로세스 풀 일꾼 — finish 래핑(D2-0226 ③). 문서 단위 검사 위반은 finish 가 그 문서만 격리 레코드로 적음.
    그 밖의 예외는 레코드로 바꾸지 않고 그대로 올려 실행 실패(internal_error)로 끝낸다(_prepare_one 과 같음)."""
    return finish(prep, out, p, ctx)


def _build_prior_ocr_measure(recs: list[dict[str, Any]], p: ConvertParams) -> dict[str, Any]:
    """pdf2md.prior_ocr_only 계측(계약 판 2, params.revive_prior_ocr_only 세 가지 모드)."""
    mode_val = p.revive_prior_ocr_only
    if mode_val is None:
        return {
            "computed": False,
            "mode": None,
            "flagged": None,
            "excluded": None,
            "revived": None,
            "also_new_rule": None,
        }
    flagged = sum(1 for r in recs if "prior_ocr_only" in r["triage"]["flags"])
    # excluded: 옛 규칙에 의해 제외된 것(file_class == "prior_ocr_only" 로 판별)
    excluded = sum(1 for r in recs if r["quality"].get("file_class") == "prior_ocr_only")
    # revived: 옛 규칙에 걸렸지만 새 규칙에 의해 제외되지 않아 살아남은 것(mode=true 일 때)
    revived = (
        sum(
            1
            for r in recs
            if "prior_ocr_only" in r["triage"]["flags"]
            and r["triage"].get("exclude_reason") is None
        )
        if mode_val is True
        else 0
    )
    # also_new_rule: 옛 규칙 flag 가 있으면서 새 규칙(scan_only 등)으로도 제외된 것
    also_new_rule = sum(
        1
        for r in recs
        if "prior_ocr_only" in r["triage"]["flags"]
        and r["quality"].get("file_class") != "prior_ocr_only"
        and r["triage"].get("exclude_reason") is not None
    )
    return {
        "computed": True,
        "mode": "revive" if mode_val is True else "exclude",
        "flagged": flagged,
        "excluded": excluded,
        "revived": revived,
        "also_new_rule": also_new_rule,
    }


def _aggregate_parts_reclassified(sides: list[Side]) -> dict:
    """여러 문서의 parts_reclassified dict 를 합산(계약 §2.6)."""
    total_blocks = 0
    total_docs = 0
    by_role: Counter = Counter()
    by_kind: Counter = Counter()
    total_kept = 0
    for s in sides:
        d = s.parts_reclassified or {}
        total_blocks += d.get("blocks", 0)
        total_docs += d.get("docs", 0)
        by_role.update(d.get("by_role") or {})
        by_kind.update(d.get("by_kind") or {})
        total_kept += d.get("kept_first_heading", 0)
    return {
        "blocks": total_blocks,
        "docs": total_docs,
        "by_role": dict(by_role),
        "by_kind": dict(by_kind),
        "kept_first_heading": total_kept,
    }


def build_measures(
    recs: list[dict[str, Any]],
    sides: list[Side],
    *,
    inp: C.InputSet,
    sampled_out: int,
    limited_out: int,
    p: ConvertParams,
    versions: dict[str, str],
    sample_m: dict[str, Any] | None,
    wall: float,
    rss: float,
    weights_sha: str | None,
    engine_events: dict[str, int],
) -> dict[str, Any]:
    st = _sum([s.stats for s in sides])
    fc = Counter(s.file_class for s in sides if s.file_class)
    # prior_ocr_only 는 파일 판정이 아니라 flag 로 셈(D2-0190 ③ — 새 규칙으로 이미 빠진 파일은 판정 그대로에 flag 만 붙음)
    fc["prior_ocr_only"] = sum(1 for r in recs if "prior_ocr_only" in r["triage"]["flags"])
    pcs = _sum([s.page_classes for s in sides])
    engaged = [s for s in sides if s.engine_called]
    stripped_total = st.get("chars_stripped", 0)
    gpu = round(sum(s.gpu_seconds for s in sides), 3)
    post = [s.post_ocr for s in engaged]
    m: dict[str, Any] = {
        "pdf2md.ledger": LG.build(
            recs,
            rows_in=inp.rows_in,
            rows_not_routed=inp.rows_not_routed,
            files_selected=len(inp.rows),
            files_sampled_out=sampled_out,
            files_limited_out=limited_out,
            pages_blank=sum(s.pages_blank for s in sides),
        ),
        "pdf2md.file_classes": {
            k: fc.get(k, 0)
            for k in (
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
        },
        "pdf2md.page_classes": {k: pcs.get(k, 0) for k in ("T", "P", "G", "O", "I", "V", "B", "E")},
        "pdf2md.ocr_layer_pages": pcs.get("O", 0),
        "pdf2md.encrypted_standard_files": sum(1 for s in sides if s.encrypted_standard),
        "pdf2md.engine": {
            "name": p.engine,
            "versions": dict(versions),
            "weights_lock_sha256": weights_sha,
            "tier": p.tier,
            "ocr_mode": "txt",
        },
        "pdf2md.engine_runs": {
            "calls": len(engaged),
            "cache_hits": sum(1 for s in engaged if s.engine.get("cache_hit")),
            "first_ok": sum(1 for s in engaged if s.engine.get("first_ok")),
            "retry_ok": sum(1 for s in engaged if s.engine.get("retry_ok")),
            "failed": sum(1 for s in engaged if s.engine.get("failed")),
            "timeouts": sum(int(s.engine.get("timeouts") or 0) for s in engaged),
            "pages_isolated": sum(int(s.engine.get("pages_isolated") or 0) for s in engaged),
            **engine_events,
        },
        "pdf2md.engine_dropped_blocks": sum(
            int(r["quality"].get("engine_dropped_blocks") or 0) for r in recs
        ),
        "pdf2md.engine_post_ocr_events": (
            None if not post or any(x is None for x in post) else sum(post)
        ),
        "pdf2md.chars_stripped": {
            "total": stripped_total,
            "by_kind": _sum([s.stripped_by_kind for s in sides]),
            # share = 걷어낸 글자 / 엔진 출력 공백 아닌 글자 전부(수식·그림 블록 포함), share_text_blocks = 맞춘 블록만(판 1.6 ⑤)
            "share": (
                round(stripped_total / (st["engine_chars"] + st.get("engine_chars_unused", 0)), 6)
                if st.get("engine_chars") or st.get("engine_chars_unused")
                else None
            ),
            "share_text_blocks": (
                round(stripped_total / st["engine_chars"], 6) if st.get("engine_chars") else None
            ),
        },
        "pdf2md.chars_unplaced": st.get("chars_unplaced", 0),
        "pdf2md.invisible_chars_removed": st.get("invisible", 0),
        "pdf2md.control_chars": {
            k: st.get(k, 0)
            for k in ("nul_removed", "space_glyph_to_space", "fffe_to_space", "other_removed")
        },
        "pdf2md.pua_chars": st.get("pua", 0),
        "pdf2md.respace": {
            "pages_detected": st.get("respace_detected", 0),
            "pages_respaced": sum(int(r["quality"].get("pages_respaced") or 0) for r in recs),
            "blocks_mismatch_kept": st.get("blocks_mismatch_kept", 0),
            "pages_below_min_tokens": st.get("respace_below_min_tokens", 0),
            "pages_spacing_fail": sum(
                1 for r in recs for pm in r["page_map"] if "spacing_fail" in pm["flags"]
            ),
        },
        "pdf2md.column_order": {
            k: sum(s.columns.get(k, 0) for s in sides)
            for k in ("two_column_pages", "switches_eq_1", "switches_gt_1")
        },
        "pdf2md.line_ends": {
            "recorded": sum(len(r["line_ends"]) for r in recs),
            "engine_spaces_removed": st.get("engine_spaces_removed", 0),
            "hyphen_breaks": st.get("hyphen_breaks", 0),  # 계약 판 2
            "hyphens_restored": st.get("hyphens_restored", 0),  # 계약 판 2
            "reports": 0,  # 사후 검사가 채움(D2-0242)
            "report_files": 0,
            "report_by_kind": {},
            "serious": 0,
        },
        "pdf2md.inline_spaces": {  # 계약 판 2
            "from_raw": st.get("inline_spaces_from_raw", 0),
            "from_generated": st.get("inline_spaces_from_generated", 0),
            "restored": st.get("inline_spaces_restored", 0),
            "engine_removed": st.get("inline_spaces_engine_removed", 0),
            "engine_judged": st.get("inline_spaces_engine_judged", 0),
            "letterspaced": st.get("inline_spaces_letterspaced", 0),
        },
        "pdf2md.parts_reclassified": _aggregate_parts_reclassified(sides),  # 계약 판 2
        "pdf2md.prior_ocr_only": _build_prior_ocr_measure(recs, p),  # 계약 판 2
        "pdf2md.parts": {
            k: st.get(f"part_{k}", 0)
            for k in (
                "header",
                "footer",
                "page_number",
                "footnote",
                "margin_note",
                "figure_text",
                "formula_text",
                "unplaced",
            )
        },
        "pdf2md.labels": {
            k: sum(s.labels.get(k, 0) for s in sides)
            for k in ("pages_with_label", "pages_label_conflict")
        },
        "pdf2md.table_cells": {
            "tables": st.get("tables", 0),
            "cells": st.get("table_cells", 0),
            "empty_cells": st.get("table_empty_cells", 0),
        },
        "pdf2md.low_output_pages": sum(s.low_output for s in sides),
        "pdf2md.tables_without_html": st.get("table_no_html", 0),
        "pdf2md.page_size_mismatch": sum(len(s.page_size_mismatch) for s in sides),
        "pdf2md.doc_check_failures": dict(
            sorted(Counter(n for s in sides for n in s.doc_check).items())
        ),
        "pdf2md.content_dup_groups": sum(
            1
            for n in Counter(
                r["quality"]["content_sha256"]
                for r in recs
                if r["triage"]["exclude_reason"] is None
            ).values()
            if n > 1
        ),
        "pdf2md.sample": sample_m,
        "pdf2md.extrapolated_full": None,
        "pdf2md.wall_seconds": wall,
        "pdf2md.peak_rss_mb": rss,
        "pdf2md.gpu_seconds": gpu,
    }
    if sample_m is not None:
        r = float(sample_m.get("byte_ratio") or 0) or 1.0
        m["pdf2md.extrapolated_full"] = {
            "basis": "bytes_linear",
            "wall_seconds": round(wall / r, 1),
            "peak_rss_mb": rss,
            "gpu_seconds": round(gpu / r, 1),
        }
    return m


def sample_measure(
    p: ConvertParams, inp: C.InputSet, chosen: list[dict[str, Any]], ctx: C.Ctx
) -> dict[str, Any] | None:
    """pdf2md.sample(ingest 판 7 꼴). 보통 방식의 located = 고른 행, 파일럿 방식 = 원천 위치(inputs glob) 전체 파일."""
    if not p.is_sample:
        return None
    if inp.mode == "pilot" and ctx.corpus_dir is not None and p.inputs:
        import glob  # noqa: PLC0415

        located = sorted(
            {f for g in p.inputs for f in glob.glob(str(ctx.corpus_dir / g)) if os.path.isfile(f)}
        )
        bl, nl = sum(os.path.getsize(f) for f in located), len(located)
    else:
        bl, nl = sum(int(r.get("size") or 0) for r in inp.rows), len(inp.rows)
    bs = sum(int(r.get("size") or 0) for r in chosen)
    mode, value = (
        ("files", p.sample["files"])
        if p.sample and "files" in p.sample
        else ("fraction", p.sample["fraction"])
        if p.sample
        else ("limit", p.limit)
    )
    return {
        "mode": mode,
        "value": value,
        "limit": p.limit,
        "files_located": nl,
        "bytes_located": bl,
        "files_sampled": len(chosen),
        "bytes_sampled": bs,
        "byte_ratio": (bs / bl) if bl else 1.0,
    }


def peak_rss_mb() -> float:
    """자기 + 이미 거둔 하위 프로세스 가운데 최대(ru_maxrss, KB) 합 — 엔진 프로세스는 아직 살아 있을 때 재므로 들지 않음(프로세스 나무 합 아님)."""
    me = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    ch = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round((me + ch) / 1024.0, 1)


# ───────────────────────────── 실행 ─────────────────────────────


def _dump(o: Any) -> str:
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _write_shards(d: Path, recs: list[dict[str, Any]]) -> None:
    if not recs:
        return
    (d / C.SHARD_DIR).mkdir()
    cz = zstandard.ZstdCompressor(level=ZSTD_LEVEL)
    for k in range(0, len(recs), SHARD_RECORDS):
        data = "".join(_dump(r) + "\n" for r in recs[k : k + SHARD_RECORDS]).encode("utf-8")
        (d / C.SHARD_DIR / f"shard_{k // SHARD_RECORDS:06d}.jsonl.zst").write_bytes(
            cz.compress(data)
        )


def _read_layers_fn(ctx: C.Ctx) -> C.LayerReader:
    """산출물 사후 검사가 원문 텍스트층을 다시 읽는 함수(피클 가능 — 문서 단위 병렬 재독용)."""
    return C.LayerReader(ctx.corpus_dir)


def convert(
    params: ConvertParams,
    ctx: C.Ctx,
    bundle: dict[str, Any],
    *,
    argv: list[str],
    t0: float,
    precheck_only: bool,
) -> dict[str, Any]:
    """convert 하나 — 성공이면 status 의 산출 칸 {md: <도구>/<이름>/<id12>, cached}. 분류된 실패는 Fail."""
    fails, inp = C.precheck(
        params,
        ctx,
        engine_check=engine_check(),
        approval={
            "tool": TOOL,
            "tool_version": TOOL_VERSION,
            "contract_version": CONTRACT_VERSION,
            "source_digest": M.tree_digest([SRC_DIR], REPO_ROOT),
            "origin": bundle.get("origin") or {},
        },
    )
    if precheck_only:
        print(json.dumps({"precheck": fails}, ensure_ascii=False))
        raise SystemExit(2 if fails else 0)
    if fails:
        raise Fail(fails[0]["error"], fails[0]["message"], fails, precheck=True)
    assert inp is not None
    chosen, sampled_out, limited_out = C.choose(inp.rows, params.sample, params.limit)
    eng = _mod("engine")
    lazy: LazyEngine | None = None
    try:
        lazy = LazyEngine(params, ctx, inp.env_facts)
        return _convert(
            params,
            ctx,
            bundle,
            inp,
            chosen,
            sampled_out,
            limited_out,
            lazy,
            lazy.versions,
            argv=argv,
            t0=t0,
        )
    except eng.EngineStartError as e:
        raise Fail("engine_env_missing", f"변환 엔진이 뜨지 않음: {e}") from e
    finally:
        if lazy is not None:
            lazy.close()


def _convert(
    params: ConvertParams,
    ctx: C.Ctx,
    bundle: dict[str, Any],
    inp: C.InputSet,
    chosen: list[dict[str, Any]],
    sampled_out: int,
    limited_out: int,
    session: Any,
    versions: dict[str, str],
    *,
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    out = ctx.output_dir
    pd = params.model_dump(mode="json")
    body_params = {k: v for k, v in pd.items() if k not in CACHE_IGNORE}
    body: dict[str, Any] = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": body_params,
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }
    if inp.source_inventory is not None:
        body["source_inventory"] = inp.source_inventory
    if bundle.get("source_review") is not None:
        body["source_review"] = bundle["source_review"]
    parents = (
        [{"role": "raw", "content_id": inp.parent_manifest["content_id"]}]
        if inp.parent_manifest is not None
        else []
    )
    key = M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body_params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=params.engine,
        engine_versions=versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=params.seed,
    )
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not name:
        raise Fail("param_invalid", "params 꾸러미에 outputs.md(산출물 이름)가 없음")
    hit, _why = K.lookup(out, key, tool=TOOL, name=name)
    if hit is not None:
        bad = M.verify_dir(hit)
        if bad:
            raise Fail("artifact_check_failed", f"재사용하려던 완성본이 manifest 와 다름: {bad[0]}")
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    part = P.Partial(out, key, COMMAND)
    crash_after = int(os.environ.get("PMODEL_PDF2MD_CRASH_AFTER") or 0)
    n_workers_run = _n_workers()  # 문서 풀·사후 검사 프로세스 수(실행 문맥에 기록)
    recs: list[dict[str, Any]] = []
    sides: list[Side] = []
    fresh = 0
    for k in range(0, len(chosen), CHUNK_FILES):
        chunk = chosen[k : k + CHUNK_FILES]
        cname = f"chunk-{k // CHUNK_FILES:05d}.jsonl"
        sig = (
            M.KEY_PREFIX
            + hashlib.sha256(_dump([[r["id"], r["sha256"]] for r in chunk]).encode()).hexdigest()
        )
        if part.done(cname, sig) is not None:
            for line in (part.dir / cname).read_text(encoding="utf-8").splitlines():
                o = json.loads(line)
                recs.append(o["record"])
                sides.append(Side(**o["side"]))
            continue
        part.claim(cname, sig)
        lines = []
        # D2-0226 ③: 문서 단위 병렬 처리 — spawn ProcessPool(GIL 우회 + pdfium 상태 비상속).
        # n_workers == 1 이면 풀 없이 직접 실행(시험 기준선 · 재현 가능성 보장).
        n_workers = n_workers_run
        _use_pool = n_workers > 1 and len(chunk) > 1

        # ① prepare (쪽 판정·텍스트층 읽기) — 프로세스 풀
        if _use_pool:
            _mp_ctx = multiprocessing.get_context("spawn")
            try:
                with concurrent.futures.ProcessPoolExecutor(
                    max_workers=n_workers, mp_context=_mp_ctx
                ) as pool:
                    # submit 으로 제출 후 순서 보존(입력 순서 == 결과 순서)
                    futs = [pool.submit(_prepare_one, row, params, ctx, versions) for row in chunk]
                    try:
                        preps = [f.result() for f in futs]
                    except BaseException:
                        _cancel(futs)  # 일꾼 예외는 실행 실패로 올림 — 남은 문서를 더 돌리지 않음
                        raise
            except concurrent.futures.process.BrokenProcessPool:
                # 일꾼 프로세스 비정상 종료(세그폴트 등) → 이 청크를 직렬로 재시도
                preps = [_prepare_one(row, params, ctx, versions) for row in chunk]
        else:
            preps = [_prepare_one(row, params, ctx, versions) for row in chunk]

        # ② 엔진 — 부모 프로세스에서 한 번에(세션·GPU 상태 공유)
        jobs = [j for j in (x.job() for x in preps) if j is not None]
        outs = {o.job_id: o for o in session.run_many(jobs)} if jobs else {}

        # ③ finish (병합·렌더·문서 검사) — 프로세스 풀
        if _use_pool:
            try:
                with concurrent.futures.ProcessPoolExecutor(
                    max_workers=n_workers, mp_context=_mp_ctx
                ) as pool:
                    futs = [
                        pool.submit(_finish_one, prep, outs.get(prep.rec["id"]), params, ctx)
                        for prep in preps
                    ]
                    try:
                        results = [f.result() for f in futs]
                    except BaseException:
                        _cancel(futs)
                        raise
            except concurrent.futures.process.BrokenProcessPool:
                results = [
                    _finish_one(prep, outs.get(prep.rec["id"]), params, ctx) for prep in preps
                ]
        else:
            results = [_finish_one(prep, outs.get(prep.rec["id"]), params, ctx) for prep in preps]

        for x, (rec, side) in zip(preps, results, strict=True):
            x.layers = {}
            recs.append(rec)
            sides.append(side)
            lines.append(_dump({"record": rec, "side": side.__dict__}))
        part.write_file(cname, ("\n".join(lines) + "\n").encode("utf-8"))
        part.complete(cname, sig, {"records": len(chunk)}, [cname])
        fresh += 1
        print(
            f"{TOOL}: 청크 {k // CHUNK_FILES + 1}/{-(-len(chosen) // CHUNK_FILES)} 끝({len(recs)}/{len(chosen)} 파일)",
            flush=True,
        )
        if crash_after and fresh >= crash_after:
            sys.stdout.flush()
            os._exit(CRASH_EXIT)
    order = sorted(range(len(recs)), key=lambda i: recs[i]["id"])
    recs = [recs[i] for i in order]
    sides = [sides[i] for i in order]
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    _write_shards(w.path, recs)
    M.write_resolved_config(w.path, body=body)
    sample_m = sample_measure(params, inp, chosen, ctx)
    weights_sha = getattr(session, "weights_lock_sha256", None)
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "engine_run_context.json").write_text(
        json.dumps(
            getattr(session, "run_context", {}) or {}, ensure_ascii=False, indent=2, sort_keys=True
        )
        + "\n",
        encoding="utf-8",
    )
    engine_events: dict[str, int] = {}
    wall = round(time.monotonic() - t0, 3)
    measures = build_measures(
        recs,
        sides,
        inp=inp,
        sampled_out=sampled_out,
        limited_out=limited_out,
        p=params,
        versions=versions,
        sample_m=sample_m,
        wall=wall,
        rss=peak_rss_mb(),
        weights_sha=weights_sha,
        engine_events=engine_events,
    )
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(measures, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    logs = w.path / M.LOGS_DIR
    logs.mkdir(exist_ok=True)
    (logs / "measures_meaning.json").write_text(
        json.dumps(subset(drop=DIGITS_ONLY_MEASURES), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    unknown_langs = sorted({s.unknown_lang for s in sides if s.unknown_lang})
    unknown_types = _sum([s.unknown_types for s in sides])
    (logs / "triage_notes.json").write_text(
        json.dumps(
            {
                "unknown_langs_as_latin": unknown_langs,
                "engine_unknown_types": unknown_types,
                "engine_page_size_unknown_pages": sum(s.page_size_unknown for s in sides),
                "engine_page_size_mismatch": {
                    r["id"]: s.page_size_mismatch
                    for r, s in zip(recs, sides, strict=True)
                    if s.page_size_mismatch
                },
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    # 엔진 실패 레코드는 출력이 비어도 실패 기록 파일을 남김(§3.3.4 ③ — 아무 출력 없이 시간 초과한 경우도)
    fl = [
        (r, s)
        for r, s in zip(recs, sides, strict=True)
        if s.failure_log
        or (r.get("failure") or {}).get("code", "").split(":", 1)[0]
        in ("engine_error", "engine_timeout")
    ]
    if fl:
        (logs / "engine_failures").mkdir()
        for r, s in fl:
            h = hashlib.sha256(r["id"].encode("utf-8")).hexdigest()[:16]
            body = s.failure_log or [
                f"# {r['failure']['code']}: 엔진 출력 없음 — {r['failure']['detail']}"
            ]
            (logs / "engine_failures" / f"{h}.log").write_text(
                "\n".join(body) + "\n", encoding="utf-8"
            )
    paths = {
        "output_dir": {"path": str(out), "origin": "인자"},
        "work_dir": {"path": str(ctx.work_dir), "origin": "인자"},
    }
    if ctx.corpus_dir is not None:
        paths["corpus_dir"] = {"path": str(ctx.corpus_dir), "origin": "인자"}
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=paths,
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        # 실행 문맥(정체성 밖): 일꾼 수는 파라미터가 아니라 도구가 정함 — 실제로 쓴 값을 여기에 남김(D2-0226 ③·M6).
        # document_pool_workers = 문서 풀 프로세스 수(상한 min(코어, env PMODEL_PDF2MD_WORKERS, 64)), max_concurrent_documents =
        # 청크(CHUNK_FILES 파일) 안에서만 병렬이라 동시에 처리되는 문서 수의 상한, postcheck_pool_workers = 산출물 재독 검사 프로세스 수.
        params_ignored={
            **{k: pd[k] for k in CACHE_IGNORE},
            "document_pool_workers": n_workers_run,
            "max_concurrent_documents": min(n_workers_run, CHUNK_FILES),
            "postcheck_pool_workers": min(n_workers_run, len(chosen)),
        },
        dotlist=None,
    )
    post = C.postcheck(
        w.path,
        C.PostInputs(
            selected=chosen,
            read_layers=_read_layers_fn(ctx),
            abs_paths=C.os_paths(ctx),
            engine_versions=inp.env_facts.get(
                "engine_versions"
            ),  # precheck 가 잰 판(엔진 세션 판과 대조)
            measure_names=MEASURE_NAMES,
            workers=n_workers_run,
        ),
    )
    bad = C.failed(post)
    if bad:
        w.abort()
        raise Fail("postcheck_failed", f"{bad[0]['item']}: {bad[0]['message']}", bad)
    rights = (inp.parent_manifest or {}).get("rights") if inp.mode == "normal" else inp.rights
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": TYPE,
            "provenance_class": "human",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": params.engine,
                "engine_versions": versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body_params),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": {a: (rights or {}).get(a, "deny") for a in M.RIGHT_ACTIONS},
            "measures": M.MEASURES_NAME,
        }
    )
    K.record(out, key, final)
    if not P.cleanup(out, key):
        print(
            f"{TOOL}: 경고 — 부분 산출물 _partial/{key.split(':')[-1]}/ 를 지우지 못함(산출물은 완성)",
            file=sys.stderr,
        )
    print(
        f"chunks_processed={fresh} chunks_skipped={len(part.resumed)} files={len(chosen)}",
        flush=True,
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}
