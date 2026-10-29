# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·P·R·Q·C …), 진행 줄 출력
"""경계 검사 — 시작 전(precheck, 전수 — D2-0048)과 끝날 때(postcheck — 자기 checks + 하류 requires 전수), 문서 단위 검사(§3.6).

docs/tools/pdf2md.md §2.4 가 항목의 정본이고 이름은 tool.toml [precheck].items·[[produces]].postcheck 와 같다.
공용 md_docs 검사(types.toml `[types.md_docs]` checks ∪ requires)의 닫힌 목록은 아래 `MD_ENUMS` 사본이다 — 도구는 실행 때
types.toml 을 읽지 않으므로(설치본에 없을 수 있음) 사본을 두고 `toolspec --check` 가 types.toml 과 같은지 본다.
엔진 환경 점검(env.engine_* · env.gpu)은 묶음 A 의 `envcheck.check_engine_env` 를 부른다.
"""

from __future__ import annotations

import concurrent.futures
import concurrent.futures.process
import contextlib
import hashlib
import io
import json
import math
import multiprocessing
import os
import re
import shutil
import unicodedata
import uuid
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import zstandard

from . import labels as LB
from . import ledger as LG
from . import quality as Q
from . import render as R
from ._vendor import manifest as M
from .merge import normalize_layer
from .model import PageLayer
from .params import (
    RIGHT_ACTIONS,
    ConvertParams,
    applicability_problems,
    implemented_problems,
    input_mode_problems,
)
from .triage import SPACE_GLYPH_CHARS

# ── 닫힌 목록 사본(types.toml — toolspec --check 가 대조) ─────────────────────────────
MD_ENUMS: dict[str, tuple[str, ...]] = {
    "page_basis": ("pdf-physical", "rhwp-layout", "xlsx-sheet", "none"),
    "exclude_reason": (
        "conversion_error",
        "conversion_timeout",
        "encrypted",
        "near_empty",
        "ocr_only",
    ),
    "triage_flags": (
        "conversion_error",
        "conversion_timeout",
        "encrypted",
        "near_empty",
        "engine_warning",
        "parts_dropped",
        "partial_result",
        "pages_unmapped",
        "layout_line_breaks",
        "ocr_only",
        "prior_ocr_only",
        "text_stripped",
        "page_parts_mixed",
    ),
    "part_role": (
        "header",
        "footer",
        "page_number",
        "footnote",
        "endnote",
        "margin_note",
        "figure_text",
        "formula_text",
        "unplaced",
    ),
    "page_flags": ("respaced", "spacing_fail", "column_order_suspect", "low_output"),
    "block_kind": (
        "heading",
        "text",
        "list",
        "reference",
        "toc",
        "table",
        "figure",
        "caption",
        "other",
    ),
}
RAW_ENUMS: dict[str, tuple[str, ...]] = {
    "format": (
        "json",
        "jsonl",
        "parquet",
        "csv",
        "xml",
        "pdf",
        "hwp",
        "hwpx",
        "hwtx",
        "hml",
        "docx",
        "doc",
        "xlsx",
        "xls",
        "txt",
        "image",
        "other",
    ),
    "route": ("hwp2md", "pdf2md"),
}
FAILURE_REASONS = frozenset({"conversion_error", "conversion_timeout", "encrypted"})
#: 쪽 사유(생산자 계약 목록 — pdf2md.md §2.2.1, model.PAGE_REASONS 와 같음)
PAGE_REASONS = (
    "scan_image",
    "ocr_layer",
    "vector_only",
    "garbled",
    "page_error",
    "engine_failed",
    "ocr_only_file",
)
#: 쪽 부속 중 본문에 있으면 안 되는 역할(pdf2md.no_parts_in_body)
BODY_FORBIDDEN_ROLES = frozenset({"header", "footer", "page_number", "footnote", "margin_note"})
#: env.disk_free — output_dir·work_dir 여유 ≥ 고른 행 바이트 합 × DISK_FACTOR(계약 §3 도구 상수 표 — 판 1.3 ⑭)
DISK_FACTOR = 1.0
SHARD_DIR = "documents"
SHARD_RE = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
OK_TOP = frozenset({SHARD_DIR, M.RESOLVED_CONFIG_NAME})
PILOT_COLUMNS = (
    "source",
    "path",
    "sha256",
    "size",
    "stratum",
    "script",
)  # script = 글자 판정 방식(D2-0183 ㉒)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def problem(item: str, error: str, message: str) -> dict[str, str]:
    return {"item": item, "error": error, "message": message}


@dataclass
class Ctx:
    """실행 문맥 — 경로는 이 기계의 절대경로(산출물에 쓰지 않음)."""

    corpus_dir: Path | None
    output_dir: Path
    work_dir: Path
    repo_root: Path


@dataclass
class InputSet:
    """고른 행과 그 출처(보통 방식 = parent raw_files, 파일럿 방식 = 선정 목록)."""

    mode: str  # normal | pilot
    rows: list[dict[str, Any]]  # 고른 행(convert ∧ route = pdf2md, 또는 선정 목록 행) — id 순
    rows_in: int
    rows_not_routed: int
    rights: dict[str, str]
    parent_dir: Path | None = None
    parent_manifest: dict[str, Any] | None = None
    source_inventory: dict[str, Any] | None = None
    source_review: dict[str, Any] | None = None
    problems: list[dict[str, str]] = field(default_factory=list)
    env_facts: dict[str, Any] = field(
        default_factory=dict
    )  # 시작 전 검사가 잰 엔진 판·구성(envcheck facts)


# ───────────────────────────── 샤드 읽기 ─────────────────────────────


def read_jsonl_zst(path: Path) -> Iterable[dict[str, Any]]:
    with open(path, "rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh) as r:
        for n, line in enumerate(io.TextIOWrapper(r, encoding="utf-8", errors="strict"), 1):
            if not line.strip():
                continue
            o = json.loads(line)
            if not isinstance(o, dict):
                raise ValueError(f"{path.name}:{n}: JSON 객체가 아님")
            yield o


def shard_paths(d: Path) -> tuple[list[Path], list[str]]:
    """documents|index 아래 shard_{idx:06d}.jsonl.zst — (정렬된 경로, 문제)."""
    if not d.is_dir():
        return [], []
    probs, got = [], []
    for p in sorted(d.iterdir()):
        m = SHARD_RE.match(p.name)
        if not m or not p.is_file():
            probs.append(f"{d.name}/{p.name}: 샤드 이름 꼴(shard_NNNNNN.jsonl.zst)이 아님")
            continue
        got.append((int(m.group(1)), p))
    got.sort()
    if [i for i, _ in got] != list(range(len(got))):
        probs.append(f"{d.name}: 샤드 번호가 000000 부터 연속이 아님 {[i for i, _ in got]}")
    return [p for _, p in got], probs


# ───────────────────────────── 입력(raw_files 소비자 검사 · 파일럿 목록) ─────────────────────────────


def _resolve_art_path(path: str, output_dir: Path) -> Path:
    """spine 의 산출물 참조 path(`<output>/<도구>/<이름>/<id12>` 또는 절대경로) → 이 기계의 디렉터리(끝 세 조각만 씀)."""
    parts = PurePosixPath(path).parts
    return output_dir.joinpath(*parts[-3:]) if len(parts) >= 3 else output_dir / path


def raw_consumer_problems(
    raw_dir: Path, corpus_dir: Path | None
) -> tuple[list[dict[str, Any]], list[str]]:
    """types.toml raw_files 의 checks ∪ requires(소비자 전수) — (행, 문제)."""
    probs: list[str] = []
    paths, sp = shard_paths(raw_dir / "index")
    probs += sp
    rows: list[dict[str, Any]] = []
    for p in paths:
        try:
            rows.extend(read_jsonl_zst(p))
        except (ValueError, UnicodeDecodeError, zstandard.ZstdError) as e:
            probs.append(f"jsonl.parse_utf8: {p.name}: {e}")
    ids = [r.get("id") for r in rows]
    if len(set(ids)) != len(ids):
        probs.append("entry.id_unique: id 가 겹침")
    if ids != sorted(ids, key=lambda x: str(x)):
        probs.append("entry.order_by_id: 줄 순서가 id 오름차순이 아님")
    refs = set()
    by_id = {r.get("id"): r for r in rows}
    for r in rows:
        rid = r.get("id")
        for k, t in (
            ("id", str),
            ("path", str),
            ("size", int),
            ("sha256", str),
            ("format", str),
            ("triage", dict),
        ):
            if not isinstance(r.get(k), t):
                probs.append(f"entry.required_fields: {rid}: {k} 가 없거나 형이 틀림")
        if probs and len(probs) > 50:
            break
        path = r.get("path") or ""
        if (
            unicodedata.normalize("NFC", path) != path
            or path.startswith("/")
            or "\\" in path
            or ".." in PurePosixPath(path).parts
        ):
            probs.append(f"entry.path_relative_nfc: {rid}: path 가 NFC·상대·POSIX 가 아님")
        if r.get("format") not in RAW_ENUMS["format"]:
            probs.append(f"entry.enums: {rid}: format {r.get('format')!r}")
        tr = r.get("triage") or {}
        route = tr.get("route")
        if route is not None and route not in RAW_ENUMS["route"]:
            probs.append(f"entry.enums: {rid}: triage.route {route!r}")
        if tr.get("convert") is True and route not in RAW_ENUMS["route"]:
            probs.append(f"triage.route_consistent: {rid}: convert = true 인데 route = {route!r}")
        if route is None and tr.get("convert") is True:
            probs.append(f"triage.route_consistent: {rid}: route = null 인데 convert = true")
        if (
            tr.get("canonical") is False
            and by_id.get(tr.get("canonical_of"), {}).get("triage", {}).get("canonical") is not True
        ):
            probs.append(
                f"triage.canonical_pairing: {rid}: canonical_of 가 canonical 행을 가리키지 않음"
            )
        refs.add(r.get("rights_ref"))
        if corpus_dir is not None:
            disk = corpus_dir / (r.get("path_on_disk") or path)
            try:
                if disk.stat().st_size != r.get("size"):
                    probs.append(
                        f"entry.files_exist_size_match: {rid}: 크기 {disk.stat().st_size} ≠ {r.get('size')}"
                    )
            except OSError:
                probs.append(f"entry.files_exist_size_match: {rid}: 파일이 없음")
    if len(refs) > 1:
        probs.append(f"entry.single_rights_ref: rights_ref 가 여럿 {sorted(map(str, refs))}")
    return rows, probs[:200]


def _glob_regex(pat: str) -> re.Pattern[str]:
    out, i = [], 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pat.startswith("**", i):
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def read_pilot_list(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """선정 목록 TSV — 주석 줄(#)을 건너뛰고 머리 줄 `source path sha256 size stratum`."""
    probs: list[str] = []
    rows: list[dict[str, Any]] = []
    header: list[str] | None = None
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if header is None:
            header = cols
            if tuple(cols[: len(PILOT_COLUMNS)]) != PILOT_COLUMNS:
                probs.append(f"머리 줄이 {'·'.join(PILOT_COLUMNS)} 가 아님: {cols}")
                return [], probs
            continue
        d = dict(zip(header, cols, strict=False))
        try:
            d["size"] = int(d["size"])
        except (KeyError, ValueError):
            probs.append(f"{n}행: size 가 정수가 아님")
            continue
        rows.append(d)
    if header is None:
        probs.append("머리 줄이 없음")
    return rows, probs


def _ext_format(path: str) -> str:
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    return {
        "pdf": "pdf",
        "jpg": "image",
        "jpeg": "image",
        "png": "image",
        "gif": "image",
        "bmp": "image",
        "tif": "image",
        "tiff": "image",
    }.get(ext, "other")


def load_inputs(params: ConvertParams, ctx: Ctx, *, verify_files: bool = True) -> InputSet:
    """inputs.* 항목(보통: manifest·not_sample·revoked·rows_selected·route_format, 파일럿: pilot_selection·requires_sample)."""
    if params.raw is not None:
        return _load_normal(params, ctx)
    return _load_pilot(params, ctx, verify_files=verify_files)


def _load_normal(params: ConvertParams, ctx: Ctx) -> InputSet:
    assert params.raw is not None
    s = InputSet("normal", [], 0, 0, {})
    d = _resolve_art_path(params.raw.path, ctx.output_dir)
    s.parent_dir = d
    try:
        man = M.read_manifest(d)
    except M.ManifestError as e:
        s.problems.append(
            problem("inputs.manifest", "artifact_check_failed", f"입력 manifest 를 읽지 못함: {e}")
        )
        return s
    if man is None:
        s.problems.append(
            problem(
                "inputs.manifest",
                "input_missing",
                f"입력 산출물이 없음: <output>/{'/'.join(d.parts[-3:])}",
            )
        )
        return s
    s.parent_manifest = man
    bad = M.validate_manifest(man, d)
    if man.get("type") != "raw_files":
        bad.append(f"type = {man.get('type')!r} (raw_files 여야 함)")
    if man.get("content_id") != params.raw.content_id:
        bad.append("content_id 가 참조와 다름")
    if bad:
        s.problems.append(
            problem(
                "inputs.manifest", "artifact_check_failed", "입력 manifest: " + "; ".join(bad[:5])
            )
        )
        return s
    why = M.sample_input_problem(man, d, consumer_is_sample=params.is_sample)
    if why:
        s.problems.append(problem("inputs.not_sample", "input_is_sample", why))
    revoked = _revoked(ctx.output_dir)
    if (
        "_retired" in d.parts
        or man["content_id"] in revoked
        or any(p.get("content_id") in revoked for p in man.get("parents") or [])
    ):
        s.problems.append(
            problem(
                "upstream.revoked", "upstream_revoked", "입력 산출물(또는 그 parent)이 철회·은퇴됨"
            )
        )
    rows, probs = raw_consumer_problems(d, ctx.corpus_dir)
    gone = [x for x in probs if x.startswith("entry.files_exist_size_match")]
    other = [x for x in probs if x not in gone]
    if (
        gone
    ):  # 원천 파일이 없거나 크기가 다름 — 이 기계에 원천이 없음(input_missing, 산출물 결함이 아님)
        s.problems.append(
            problem(
                "inputs.manifest",
                "input_missing",
                f"입력 원본 파일 목록의 원천 파일 {len(gone)}건이 없거나 크기가 다름: "
                + "; ".join(gone[:5]),
            )
        )
    if other:
        s.problems.append(
            problem(
                "inputs.manifest",
                "artifact_check_failed",
                f"입력 원본 파일 목록의 소비자 검사 {len(other)}건: " + "; ".join(other[:5]),
            )
        )
    s.rights = {a: (man.get("rights") or {}).get(a, "deny") for a in RIGHT_ACTIONS}
    s.rows_in = len(rows)
    chosen = [
        r
        for r in rows
        if (r.get("triage") or {}).get("convert") is True
        and (r.get("triage") or {}).get("route") == "pdf2md"
    ]
    s.rows_not_routed = len(rows) - len(chosen)
    s.rows = sorted(chosen, key=lambda r: r["id"])
    if not s.rows:
        s.problems.append(
            problem(
                "inputs.rows_selected",
                "no_rows_selected",
                f"고른 행 0(입력 {len(rows)}행 모두 convert = true ∧ route = pdf2md 가 아님)",
            )
        )
    for r in s.rows:
        if (
            r.get("format") not in ("pdf", "image")
            or (r.get("triage") or {}).get("exclude_reason") is not None
        ):
            s.problems.append(
                problem(
                    "inputs.route_format",
                    "input_route_format",
                    f"{r['id']}: format {r.get('format')!r}, exclude_reason "
                    f"{(r.get('triage') or {}).get('exclude_reason')!r}",
                )
            )
            break
    return s


def _revoked(output_dir: Path) -> set[str]:
    p = output_dir / "_registry" / "promotions.jsonl"
    out: set[str] = set()
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            with contextlib.suppress(ValueError):
                o = json.loads(line)
                if (
                    isinstance(o, dict)
                    and o.get("event") == "revoke"
                    and isinstance(o.get("content_id"), str)
                ):
                    out.add(o["content_id"])
    return out


def _load_pilot(params: ConvertParams, ctx: Ctx, *, verify_files: bool) -> InputSet:
    sel = params.pilot_selection
    assert sel is not None and params.inputs is not None and params.source is not None
    s = InputSet("pilot", [], 0, 0, (params.rights.model_dump() if params.rights else {}))
    item, err = "inputs.pilot_selection", "pilot_selection_invalid"
    rel = PurePosixPath(sel.path)
    if rel.is_absolute() or ".." in rel.parts:
        s.problems.append(
            problem(item, err, f"선정 목록 경로는 저장소 뿌리 기준 상대경로여야 함: {sel.path!r}")
        )
        return s
    lp = ctx.repo_root / sel.path
    if not lp.is_file():
        s.problems.append(problem(item, err, f"선정 목록 파일이 없음: {sel.path}"))
        return s
    got = M.file_sha256(lp)
    if got != sel.sha256:
        s.problems.append(
            problem(
                item,
                err,
                f"선정 목록 sha256 {got} ≠ 설정 {sel.sha256} ({sel.path}) — 목록을 다시 만들었으면 앞 값을 config 에",
            )
        )
        return s
    allrows, probs = read_pilot_list(lp)
    s.problems += [problem(item, err, f"선정 목록 {sel.path}: {p}") for p in probs]
    mine = [r for r in allrows if r.get("source") == params.source]
    s.rows_in = len(mine)
    if not mine:
        s.problems.append(problem(item, err, f"선정 목록에 원천 {params.source!r} 의 행이 없음"))
        return s
    globs = [_glob_regex(g) for g in params.inputs]
    rows = []
    for r in mine:
        p = r.get("path", "")
        if (
            unicodedata.normalize("NFC", p) != p
            or p.startswith("/")
            or ".." in PurePosixPath(p).parts
        ):
            s.problems.append(problem(item, err, f"{p!r}: NFC·상대경로가 아님"))
            continue
        if not any(g.match(p) for g in globs):
            s.problems.append(problem(item, err, f"{p}: 원천 위치(inputs glob) 밖"))
            continue
        if not _HEX64.match(r.get("sha256", "")):
            s.problems.append(problem(item, err, f"{p}: sha256 꼴이 아님"))
            continue
        if r.get("script") not in ("ko", "latin", "other"):
            s.problems.append(
                problem(item, err, f"{p}: script 열 {r.get('script')!r} 이 ko·latin·other 가 아님")
            )
            continue
        fmt = _ext_format(p)
        if fmt not in ("pdf", "image"):
            s.problems.append(problem(item, err, f"{p}: PDF·그림 확장자가 아님"))
            continue
        if verify_files and ctx.corpus_dir is not None:
            disk = ctx.corpus_dir / p
            if not disk.is_file():
                s.problems.append(problem(item, "input_missing", f"{p}: 원천 파일이 없음"))
                continue
            size = disk.stat().st_size
            sha = M.file_sha256(disk) if size == r["size"] else None
            if size != r["size"] or sha != r["sha256"]:
                s.problems.append(
                    problem(
                        item,
                        err,
                        f"{p}: 파일 바이트가 목록과 다름 — 크기 {size} (목록 {r['size']}), "
                        f"sha256 {sha or '(크기가 달라 재지 않음)'} (목록 {r['sha256']})",
                    )
                )
                continue
        rows.append(
            {
                "id": "raw:" + p,
                "path": p,
                "size": r["size"],
                "sha256": r["sha256"],
                "format": fmt,
                "triage": {"convert": True, "route": "pdf2md", "exclude_reason": None},
                "origin": {},
                "stratum": r.get("stratum"),
                "script": r["script"],
            }
        )
    s.rows = sorted(rows, key=lambda r: r["id"])
    if len({r["id"] for r in s.rows}) != len(s.rows):
        s.problems.append(problem(item, err, "선정 목록에 같은 경로가 두 번"))
    if params.sample is None:
        s.problems.append(
            problem(
                "inputs.pilot_requires_sample",
                "pilot_requires_sample",
                f"파일럿 방식은 표본 실행만 — --sample files:{len(mine)}",
            )
        )
    elif params.sample.get("files") != len(mine):
        s.problems.append(
            problem(
                "inputs.pilot_requires_sample",
                err,
                f"--sample {params.sample} 가 그 원천 목록 행 수 {len(mine)} 과 다름",
            )
        )
    inv_rows = sorted(
        [r["path"], r["sha256"], r["size"], r.get("stratum"), r.get("script")] for r in mine
    )
    s.source_inventory = {
        "digest": M.KEY_PREFIX
        + hashlib.sha256(json.dumps(inv_rows, ensure_ascii=False).encode("utf-8")).hexdigest(),
        "files": len(mine),
        "bytes": sum(r["size"] for r in mine),
        "sidecars": [{"path": sel.path, "sha256": sel.sha256}],
    }
    return s


# ───────────────────────────── precheck ─────────────────────────────


def params_problems(params: ConvertParams) -> list[dict[str, str]]:
    out = [
        problem("params.implemented", "param_value_not_implemented", m)
        for m in implemented_problems(params)
    ]
    if params.tier == "decide_after_pilot":
        out.append(
            problem(
                "params.tier_decided",
                "tier_undecided",
                "tier = decide_after_pilot(config convert.pdf_tier)",
            )
        )
    out += [
        problem("params.engine_applicability", "param_not_applicable", m)
        for m in applicability_problems(params)
    ]
    out += [
        problem("params.input_mode", "param_not_applicable", m) for m in input_mode_problems(params)
    ]
    return out


def env_problems(
    params: ConvertParams, ctx: Ctx, rows: list[dict[str, Any]], engine_check: Any
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """env.* · output.* · work.* 항목 — (문제, 잰 사실). engine_check = 묶음 A envcheck.check_engine_env(params, repo_root)
    → (Problem 목록, facts{engine_versions, weights_lock_sha256, network_mode, gpus, …}). env.python_deps 도 그 함수가 봄."""
    out: list[dict[str, str]] = []
    facts: dict[str, Any] = {}
    if engine_check is not None:
        probs, facts = engine_check(params, ctx.repo_root)
        out += [problem(p.item, p.error, p.message) for p in probs]
    need = sum(int(r.get("size") or 0) for r in rows) * DISK_FACTOR
    for item, d in (("output.dir_writable", ctx.output_dir), ("work.cache_writable", ctx.work_dir)):
        try:
            d.mkdir(parents=True, exist_ok=True)
            t = d / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
            t.mkdir()
            t.rmdir()
        except OSError as e:
            where = "output" if "output" in item else "work"
            out.append(
                problem(item, "output_not_writable", f"<{where}> 에 쓸 수 없음: {e.strerror}")
            )
            continue
        free = shutil.disk_usage(d).free
        if free < need:
            out.append(problem("env.disk_free", "disk_full", f"여유 {free} B < 필요 {int(need)} B"))
    return out, facts


def _artifact_source(params: Mapping[str, Any], output_dir: Path) -> str | None:
    """실행이 읽은 원천 키 — 파일럿 방식은 params.source, 보통 방식은 raw 산출물의 resolved_config params.source
    (없으면 그 행들의 rights_ref)."""
    if params.get("source"):
        return params["source"]
    raw = params.get("raw") or {}
    if not raw.get("path"):
        return None
    d = _resolve_art_path(raw["path"], output_dir)
    try:
        src = (M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"].get("params") or {}).get(
            "source"
        )
    except (OSError, M.ManifestError, ValueError, KeyError):
        src = None
    if src:
        return src
    paths, _ = shard_paths(d / "index")
    for p in paths:
        for row in read_jsonl_zst(p):
            return row.get("rights_ref")
    return None


def approval_problems(
    params: ConvertParams,
    ctx: Ctx,
    facts: Mapping[str, Any],
    *,
    tool: str,
    tool_version: str,
    contract_version: int,
    source_digest: str,
    origin: Mapping[str, str] | None = None,
    sample_files: int | None = None,
) -> list[dict[str, str]]:
    """params.full_run_approved(D2-0185 ②) — 표본 실행이 아니면 승인 값 D2-NNNN@<id12> 가 있고, 그 id 의 산출물이 pdf2md 표본
    산출물이며 지금 실행과 원천·등급·엔진 이름·계약 판·도구 판·소스 digest·엔진 정체(판 전부·가중치 lock)가 같음.
    승인 값은 쉼표로 구분한 여러 항목일 수 있다(원천마다 파일럿 표본 산출물이 달라서) — 항목 하나라도 이 실행과 맞으면 통과하고,
    하나도 안 맞으면 항목마다 무엇이 다른지 모두 알린다. 결정 장부에 그 번호가 있는지는 보지 않음(번호는 사람 기록)."""
    item, err = "params.full_run_approved", "full_run_not_approved"
    if params.is_sample:
        # 승인 없는 표본 실행은 그 원천의 파일럿 수(sample_cap) 이하만(D2-0190 ②). null 이면 승인 없이는 거부
        if params.sample_cap is not None and (sample_files or 0) <= params.sample_cap:
            return []
        if params.full_run_approval is None:
            why = (
                "그 원천의 파일럿 수(sample_cap)가 정해지지 않음"
                if params.sample_cap is None
                else f"표본 파일 {sample_files} > 파일럿 수 sample_cap {params.sample_cap}"
            )
            return [problem(item, err, f"승인 없는 표본 실행이 파일럿 크기를 넘음 — {why}")]
    if origin is not None and origin.get("engine_version") not in (
        None,
        "config",
        "tool_default",
        "recipe",
    ):
        # 전체 실행의 엔진 판은 config 정본만(PD42) — config.local.yaml·명령 줄 덮기로 사전 파일럿 판을 쓰지 못하게
        return [
            problem(
                "params.full_run_approved",
                "engine_version_mismatch",  # 판 덮기는 판 대조 실패(D2-0190 ①·§10 S-approval-cap)
                f"전체 실행에서 엔진 판(engine_version = {params.engine_version!r})을 "
                f"{origin.get('engine_version')} 층에서 덮음 — 전체 실행은 config.yaml 의 판만 씀",
            )
        ]
    if params.full_run_approval is None:
        return [
            problem(
                item,
                err,
                "표본 실행이 아닌데 전체 변환 승인 값(full_run_approval = D2-NNNN@<파일럿 표본 id 12자>"
                "[,D2-NNNN@<id 12자>…])이 비었음",
            )
        ]
    # 승인 값은 쉼표로 구분한 여러 항목일 수 있음(원천마다 파일럿 표본 산출물이 다름 — 항목 하나가 이 실행과 맞으면 통과)
    items = approval_items(params.full_run_approval)
    if not items:
        return [problem(item, err, "전체 변환 승인 값에 항목(D2-NNNN@<id 12자>)이 하나도 없음")]
    per_item = [
        _approval_item_problems(
            it,
            params,
            ctx,
            facts,
            tool=tool,
            tool_version=tool_version,
            contract_version=contract_version,
            source_digest=source_digest,
        )
        for it in items
    ]
    if any(not x for x in per_item):
        return []
    return [pr for x in per_item for pr in x]


def approval_items(value: str) -> list[str]:
    """승인 값 → 항목 목록(`D2-NNNN@<id12>` 쉼표 구분, 공백 허용, 순서 유지·중복 제거)."""
    seen: dict[str, None] = {}
    for it in value.split(","):
        it = it.strip()
        if it:
            seen.setdefault(it, None)
    return list(seen)


def _approval_item_problems(
    approval: str,
    params: ConvertParams,
    ctx: Ctx,
    facts: Mapping[str, Any],
    *,
    tool: str,
    tool_version: str,
    contract_version: int,
    source_digest: str,
) -> list[dict[str, str]]:
    """승인 항목 하나(D2-NNNN@<id12>)와 지금 실행의 대조 — 빈 목록 = 맞음."""
    item, err = "params.full_run_approved", "full_run_not_approved"
    dec, _, id12 = approval.partition("@")
    hits = sorted(ctx.output_dir.glob(f"{tool}/[!_]*/{id12}/{M.MANIFEST_NAME}"))
    if not hits:
        return [
            problem(
                item,
                err,
                f"승인 값 {approval}: 파일럿 표본 산출물 {tool}/<이름>/{id12} 가 출력 루트에 없음",
            )
        ]
    d = hits[0].parent
    try:
        m = M.read_manifest(d) or {}
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        meas = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))
    except (M.ManifestError, OSError, ValueError) as e:
        return [problem(item, err, f"승인 값 {approval}: 표본 산출물을 읽지 못함 — {e}")]
    sp = body.get("params") or {}
    prod = m.get("producer") or {}
    diffs: list[str] = []
    if m.get("type") != "md_docs" or prod.get("tool") != tool:
        diffs.append(f"pdf2md 산출물이 아님(type {m.get('type')!r})")
    if sp.get("sample") is None and sp.get("limit") is None:
        diffs.append("표본 실행 산출물이 아님(sample·limit 이 모두 null)")
    now_src = _artifact_source(params.model_dump(mode="json"), ctx.output_dir)
    if _artifact_source(sp, ctx.output_dir) != now_src:
        diffs.append(
            f"원천이 다름(표본 {_artifact_source(sp, ctx.output_dir)!r} ≠ 지금 {now_src!r})"
        )
    if sp.get("tier") != params.tier:
        diffs.append(f"등급이 다름(표본 {sp.get('tier')!r} ≠ 지금 {params.tier!r})")
    if prod.get("engine") != params.engine:
        diffs.append(f"엔진이 다름(표본 {prod.get('engine')!r} ≠ 지금 {params.engine!r})")
    if m.get("contract_version") != contract_version or prod.get("tool_version") != tool_version:
        diffs.append("계약 판·도구 판(contract_version·tool_version)이 다름")
    try:
        key = M.derivation_key(
            parents=m.get("parents") or [],
            params_hash=m.get("params_hash", ""),
            resolved_config_sha256=M.KEY_PREFIX + M.file_sha256(d / M.RESOLVED_CONFIG_NAME),
            tool=tool,
            tool_version=tool_version,
            engine=prod.get("engine"),
            engine_versions=prod.get("engine_versions"),
            contract_version=contract_version,
            source_digest=source_digest,
            image_digest=None,
            tokenizer_line=None,
            chat_line=None,
            seed=sp.get("seed"),
        )
        if key != m.get("derivation_key"):
            diffs.append("도구 소스가 다름(표본을 만든 뒤 도구 코드가 바뀜)")
    except M.ManifestError as e:
        diffs.append(f"표본의 캐시 키를 다시 셈하지 못함: {e}")
    if dict(prod.get("engine_versions") or {}) != dict(facts.get("engine_versions") or {}):
        diffs.append(
            f"엔진 정체(판)가 다름(표본 {prod.get('engine_versions')} ≠ 지금 {facts.get('engine_versions')})"
        )
    w_then = (meas.get("pdf2md.engine") or {}).get("weights_lock_sha256")
    if w_then != facts.get("weights_lock_sha256"):
        diffs.append("모델 가중치 lock 이 다름")
    return [
        problem(
            item,
            err,
            f"승인 값 {approval}({dec}): 파일럿 표본 {id12} 과 지금 실행이 다름 — {x}",
        )
        for x in diffs
    ]


def precheck(
    params: ConvertParams,
    ctx: Ctx,
    *,
    engine_check: Any = None,
    inputs: InputSet | None = None,
    verify_files: bool = True,
    approval: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, str]], InputSet | None]:
    """시작 전 검사 전수 — (실패 목록, 입력). 실패가 하나라도 있으면 실행하지 않는다(끝 코드 2)."""
    out = params_problems(params)
    if any(p["item"] == "params.input_mode" for p in out):
        return out, None
    s = inputs or load_inputs(params, ctx, verify_files=verify_files)
    out += s.problems
    store = s.rights.get("store", "deny")
    if store not in ("allow", "poc_only"):
        out.append(
            problem("rights.store_allowed", "rights_store_denied", f"권리 store = {store!r}")
        )
    env, s.env_facts = env_problems(params, ctx, s.rows, engine_check)
    out += env
    if approval is not None:
        n = len(choose(s.rows, params.sample, params.limit)[0]) if s.rows else 0
        out += approval_problems(params, ctx, s.env_facts, sample_files=n, **approval)
    return out, s


# ───────────────────────────── 고르기(표본·limit) ─────────────────────────────


def path_key(row: Mapping[str, Any]) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", row["path"]).encode("utf-8")).hexdigest()


def choose(
    rows: list[dict[str, Any]], sample: Mapping[str, Any] | None, limit: int | None
) -> tuple[list[dict[str, Any]], int, int]:
    """(고른 행 — id 순, sampled_out, limited_out). sample = NFC 경로 sha256 순 앞 N(또는 ceil(p × 전체), 최소 1)."""
    chosen = list(rows)
    sampled_out = limited_out = 0
    if sample:
        n = (
            sample["files"]
            if "files" in sample
            else max(1, math.ceil(sample["fraction"] * len(rows)))
        )
        chosen = sorted(rows, key=path_key)[:n]
        sampled_out = len(rows) - len(chosen)
    chosen.sort(key=lambda r: r["id"])
    if limit is not None and len(chosen) > limit:
        limited_out = len(chosen) - limit
        chosen = chosen[:limit]
    return chosen, sampled_out, limited_out


# ───────────────────────────── 문서 단위 검사(§3.6) · postcheck 공용 ─────────────────────────────


def _strings(o: Any) -> Iterable[str]:
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v)


def required_fields(r: Mapping[str, Any]) -> list[str]:
    """record.required_fields(md_docs 공용)."""
    e = MD_ENUMS
    out: list[str] = []

    def need(cond: bool, why: str) -> None:
        if not cond:
            out.append(why)

    sid, rid = r.get("source_id"), r.get("id")
    need(isinstance(rid, str) and bool(rid), "id 가 비지 않은 str 이 아님")
    need(
        isinstance(sid, str) and sid.startswith("raw:"), "source_id 가 raw: 로 시작하는 str 이 아님"
    )
    if isinstance(sid, str) and isinstance(rid, str):
        need(rid == "md:" + sid[4:], "id ≠ md: + source_id[4:]")
    need(isinstance(r.get("md"), str), "md 가 str 이 아님")
    need(r.get("page_basis") in e["page_basis"], f"page_basis {r.get('page_basis')!r}")
    pt = r.get("pages_total")
    need(pt is None or (type(pt) is int and pt >= 1), f"pages_total {pt!r}")
    need(
        isinstance(r.get("page_map"), list) and isinstance(r.get("pages_excluded"), list),
        "page_map·pages_excluded 목록",
    )
    ex = r.get("extractor")
    need(
        isinstance(ex, dict)
        and all(
            isinstance(ex.get(k), str) and ex.get(k) for k in ("tool", "engine", "engine_version")
        ),
        "extractor{tool, engine, engine_version}",
    )
    q = r.get("quality")
    need(
        isinstance(q, dict) and type(q.get("body_chars")) is int and q["body_chars"] >= 0,
        "quality.body_chars",
    )
    tr = r.get("triage") or {}
    flags = tr.get("flags")
    need(
        isinstance(flags, list) and all(f in e["triage_flags"] for f in flags),
        f"triage.flags {flags!r}",
    )
    reason = tr.get("exclude_reason")
    need(reason is None or reason in e["exclude_reason"], f"triage.exclude_reason {reason!r}")
    if reason is not None and isinstance(flags, list):
        need(reason in flags, "exclude_reason ⊄ flags")
    need(
        ("failure" in r and r["failure"] is not None) == (reason in FAILURE_REASONS),
        "failure ⇔ 실패 사유",
    )
    if r.get("failure") is not None:
        f = r["failure"]
        need(
            isinstance(f, dict)
            and isinstance(f.get("code"), str)
            and isinstance(f.get("detail"), str)
            and len(f.get("detail", "")) <= 200,
            "failure{code, detail ≤ 200}",
        )
    for pm in r.get("page_map") or []:
        need(
            isinstance(pm, dict)
            and type(pm.get("page")) is int
            and (pm.get("label") is None or isinstance(pm["label"], str))
            and type(pm.get("start_char")) is int
            and type(pm.get("end_char")) is int,
            "page_map 항목 꼴",
        )
        if isinstance(pm, dict) and "flags" in pm:
            need(
                isinstance(pm["flags"], list) and all(x in e["page_flags"] for x in pm["flags"]),
                f"page_map.flags {pm['flags']!r}",
            )
    for pe in r.get("pages_excluded") or []:
        need(
            isinstance(pe, dict)
            and type(pe.get("page")) is int
            and pe.get("reason") in PAGE_REASONS,
            f"pages_excluded 항목 {pe!r}",
        )
    for pp in r.get("page_parts") or []:
        need(
            isinstance(pp, dict)
            and pp.get("role") in e["part_role"]
            and isinstance(pp.get("text"), str),
            f"page_parts 항목 {pp!r}"[:120],
        )
    for b in r.get("blocks") or []:
        need(
            isinstance(b, dict)
            and b.get("kind") in e["block_kind"]
            and type(b.get("start_char")) is int
            and type(b.get("end_char")) is int
            and ("continues_prev" not in b or isinstance(b["continues_prev"], bool)),
            f"blocks 항목 {b!r}"[:120],
        )
    for t in r.get("tables") or []:
        need(
            all(
                k in t
                for k in (
                    "n",
                    "page",
                    "start_char",
                    "end_char",
                    "rows",
                    "cols",
                    "cells",
                    "merged_cells",
                    "nested",
                )
            ),
            "tables 항목 칸",
        )
    for fg in r.get("figures") or []:
        need(all(k in fg for k in ("n", "page", "start_char", "end_char")), "figures 항목 칸")
    le = r.get("line_ends")
    need(le is None or (isinstance(le, list) and all(type(x) is int for x in le)), "line_ends 꼴")
    return out


def markers_problems(r: Mapping[str, Any]) -> list[str]:
    """page.markers_match_map(공용)."""
    md = r.get("md") or ""
    pm = r.get("page_map") or []
    pt = r.get("pages_total")
    ms = list(R.MARKER.finditer(md))
    out: list[str] = []
    excl = {e["page"] for e in r.get("pages_excluded") or []}
    want_n = 0 if pt is None else pt - len(r.get("pages_excluded") or [])
    if not (len(ms) == len(pm) == want_n):
        out.append(f"표식 {len(ms)} · page_map {len(pm)} · pages_total − 제외 {want_n} 가 다름")
        return out
    if pt is not None and [p["page"] for p in pm] != [k for k in range(1, pt + 1) if k not in excl]:
        out.append("page_map 쪽 ≠ 1..pages_total − 제외 쪽")
    for k, (m, p) in enumerate(zip(ms, pm, strict=True)):
        lab = json.loads(m.group(2)) if m.group(2) else None
        if int(m.group(1)) != p["page"] or lab != p.get("label"):
            out.append(f"표식 {k}: 쪽·label 이 page_map 과 다름")
        if m.end() != p["start_char"]:
            out.append(f"표식 {k}: page_map.start_char 가 표식 바로 뒤가 아님")
        nxt = ms[k + 1].start() if k + 1 < len(ms) else len(md)
        if p["end_char"] != nxt:
            out.append(f"쪽 {p['page']}: end_char 가 다음 표식 시작이 아님")
    if ms and ms[0].start() != 0:
        out.append("첫 표식 앞에 글이 있음")
    return out


def offsets_problems(r: Mapping[str, Any]) -> list[str]:
    """page.map_offsets_in_range(공용)."""
    n = len(r.get("md") or "")
    out: list[str] = []
    last = 0
    for p in r.get("page_map") or []:
        if not (0 <= p["start_char"] <= p["end_char"] <= n) or p["start_char"] < last:
            out.append(f"page_map 쪽 {p['page']} 범위 [{p['start_char']}, {p['end_char']})")
        last = p["end_char"]
    for k in ("tables", "figures", "blocks"):
        for x in r.get(k) or []:
            if not (0 <= x["start_char"] <= x["end_char"] <= n):
                out.append(f"{k} 범위 [{x['start_char']}, {x['end_char']})")
    for x in r.get("line_ends") or []:
        if not 0 <= x <= n:
            out.append(f"line_ends {x} 범위 밖")
    for pp in r.get("page_parts") or []:
        a = pp.get("anchor_char")
        if a is not None and not 0 <= a <= n:
            out.append(f"page_parts.anchor_char {a}")
    return out


def nfc_problems(r: Mapping[str, Any]) -> list[str]:
    bad = sum(1 for s in _strings(r) if not unicodedata.is_normalized("NFC", s))
    return [f"NFC 아닌 문자열 {bad}개"] if bad else []


def control_problems(r: Mapping[str, Any]) -> list[str]:
    """pdf2md.no_control_chars."""
    out = [f"md: {x}" for x in Q.control_problems(r.get("md") or "")]
    for pp in r.get("page_parts") or []:
        out += [
            f"page_parts 쪽 {pp.get('page')}: {x}" for x in Q.control_problems(pp.get("text") or "")
        ]
    return out


def page_slices(r: Mapping[str, Any]) -> dict[int, str]:
    md = r.get("md") or ""
    return {p["page"]: md[p["start_char"] : p["end_char"]] for p in r.get("page_map") or []}


def _units(s: str) -> Counter:
    return Counter(u for u in unicodedata.normalize("NFKC", s) if not u.isspace())


def layer_units(layer: PageLayer) -> Counter:
    view = normalize_layer(layer)
    return Counter(
        u for c in view.chars for u in unicodedata.normalize("NFKC", c.ch) if not u.isspace()
    )


def text_layer_extra(s: str, parts: Iterable[str], lay: Counter) -> Counter:
    """본문 범위 s(구조를 뗀 뒤) + 쪽 부속의 공백 아닌 글자 가운데 텍스트층 다중집합 lay 를 넘는 것.
    렌더 이스케이프는 넣은 꼴의 글자가 텍스트층에 없을 때만 되돌린다(D2-0183 ㉑ — 원천에 처음부터 그 꼴이 있었으면 그대로 셈)."""
    body, escs = R.strip_structure(s)
    got = _units(body) + _units(" ".join(parts))
    extra = got - lay
    avail = lay - got
    for form, orig in escs:
        need = _units(form)
        if not need or any(extra[u] < n for u, n in need.items()):
            continue  # 넣은 꼴이 텍스트층으로 설명됨 → 되돌리지 않음
        extra -= need
        for u in _units(orig):
            if avail[u] > 0:
                avail[u] -= 1
            else:
                extra[u] += 1
    return +extra


def text_layer_problems(r: Mapping[str, Any], layers: Mapping[int, PageLayer]) -> list[str]:
    """pdf2md.text_layer_only — 남은 쪽마다 (본문 범위 + 그 쪽 page_parts) 공백 아닌 글자 다중집합 ⊆ 보이는 텍스트층."""
    out: list[str] = []
    parts: dict[int, list[str]] = {}
    for pp in r.get("page_parts") or []:
        parts.setdefault(pp["page"], []).append(pp["text"])
    for page, s in page_slices(r).items():
        lay = layers.get(page)
        if lay is None:
            out.append(f"쪽 {page}: 텍스트층을 다시 읽지 못함")
            continue
        extra = text_layer_extra(s, parts.get(page, []), layer_units(lay))
        if extra:
            sample = "".join(sorted(extra.elements()))[:20]
            out.append(f"쪽 {page}: 텍스트층에 없는 글자 {sum(extra.values())}개(예: {sample!r})")
    return out


def _layer_nonspace_str(lay: PageLayer) -> str:
    """텍스트층에서 보이는 원문 글자만 NFKC 비공백 문자열로 이음(계약 판 2 parts_in_body v2 검사용)."""
    buf: list[str] = []
    hyphen_flags = getattr(lay, "hyphen", [])
    for i, c in enumerate(lay.text):
        if lay.generated[i] or not lay.visible[i]:
            continue
        is_hyph = bool(hyphen_flags and i < len(hyphen_flags) and hyphen_flags[i])
        if is_hyph:
            buf.append("-")
            continue
        if c in SPACE_GLYPH_CHARS:
            continue  # 공백 글리프(U+0001~0003·U+FFFE·U+FFFF)는 변환에서 공백이 되므로 비공백 문자열에서 뺀다(KCI 527460)
        for u in unicodedata.normalize("NFKC", c):
            if not u.isspace():
                buf.append(u)
    return "".join(buf)


def _count_substr(hay: str, needle: str) -> int:
    """hay 안에 needle 이 겹치지 않게 몇 번 나오는지."""
    if not needle:
        return 0
    n = k = 0
    while True:
        k = hay.find(needle, k)
        if k < 0:
            break
        n += 1
        k += len(needle)
    return n


def parts_in_body_problems(
    r: Mapping[str, Any],
    layers: Mapping[int, PageLayer] | None = None,
) -> list[str]:
    """pdf2md.no_parts_in_body — 쪽 부속이 본문에 중복 등장하는지 검사.
    계약 판 2(layers 가 있을 때): 출력 사본 수(본문 + 부속) > 텍스트층 사본 수일 때만 실패.
    계약 판 1(layers 없을 때): 부속 글과 같은 본문 블록이 그 쪽에 있으면 실패(하위 호환)."""
    md = r.get("md") or ""
    parts = r.get("page_parts") or []

    if layers is not None:
        # ── 판 2: 사본 수 비교 ──────────────────────────────────────────────────
        body: dict[int, list[str]] = {}
        for b in r.get("blocks") or []:
            t = "".join(
                u
                for u in unicodedata.normalize(
                    "NFKC", R.unrender(md[b["start_char"] : b["end_char"]])
                )
                if not u.isspace()
            )
            if t:
                body.setdefault(b["page"], []).append(t)
        layer_nonspace: dict[int, str] = {
            pg: _layer_nonspace_str(lay) for pg, lay in layers.items()
        }
        out = []
        seen: set[tuple[int, str]] = set()
        for pp in parts:
            if pp["role"] not in BODY_FORBIDDEN_ROLES:
                continue
            t = "".join(u for u in unicodedata.normalize("NFKC", pp["text"]) if not u.isspace())
            if not t or (pp["page"], t) in seen:
                continue
            seen.add((pp["page"], t))
            in_body = sum(1 for b in body.get(pp["page"], []) if b == t)
            if not in_body:
                continue
            in_parts = sum(
                1
                for q in parts
                if q["page"] == pp["page"]
                and q["role"] in BODY_FORBIDDEN_ROLES
                and "".join(u for u in unicodedata.normalize("NFKC", q["text"]) if not u.isspace())
                == t
            )
            in_layer = _count_substr(layer_nonspace.get(pp["page"], ""), t)
            if in_body + in_parts > in_layer:
                msg = (
                    f"쪽 {pp['page']}: {pp['role']} 글이 본문에도 있고 텍스트층 사본 수"
                    f"({in_layer})보다 많음({in_body + in_parts}) — {t[:30]!r}"
                )
                if in_layer == 0:
                    # 사본 0 = 텍스트층 읽기 실패·글자 규칙 어긋남의 신호(KCI 527460) — 조용히 격리하지 않고 까닭을 적는다.
                    # 판정은 그대로(출력 사본 > 텍스트층 사본이면 실패 — §2.4.2). 앞 문구는 독립 셈(count4)이 파싱하므로 바꾸지 않고 뒤에 붙인다.
                    msg += " · 텍스트층에서 부속 글 자체를 못 찾음(텍스트층을 읽지 못했거나 글자 규칙이 어긋났을 수 있음)"
                out.append(msg)
        return out
    else:
        # ── 판 1 하위 호환 ──────────────────────────────────────────────────────
        body_set: dict[int, set[str]] = {}
        for b in r.get("blocks") or []:
            t = "".join(R.unrender(md[b["start_char"] : b["end_char"]]).split())
            if t:
                body_set.setdefault(b["page"], set()).add(t)
        out = []
        for pp in parts:
            if pp["role"] in BODY_FORBIDDEN_ROLES:
                t = "".join(pp["text"].split())
                if t and t in body_set.get(pp["page"], set()):
                    out.append(f"쪽 {pp['page']}: {pp['role']} 글이 본문 블록에 있음({t[:30]!r})")
        return out


_ENTITY_CHAR = {b: a for a, b in R.CELL_ENTITIES}
_TAG_OR_ENTITY = re.compile(r"</?(?:table|tr|td|th)(?:\s[^>]*)?>|&(?:amp|lt|gt|quot);")


def _mask_table(seg: str) -> str:
    """표 HTML 의 태그는 공백으로, 엔티티는 원래 글자 + 공백으로 — 길이(위치)를 그대로 두고 칸 글자만 맞춤에 쓰게."""
    return _TAG_OR_ENTITY.sub(
        lambda m: (
            (_ENTITY_CHAR.get(m.group(0), " ") + " " * (len(m.group(0)) - 1))
            if m.group(0).startswith("&")
            else " " * len(m.group(0))
        ),
        seg,
    )


#: 공백 글리프 표 — 상수 표만 triage 에서 가져옴(병합의 함수는 부르지 않음, D2-0196 ②)
_RAW_SPACE_GLYPHS = frozenset(SPACE_GLYPH_CHARS)
_LE_CTX = 8  # 줄 끝 글자 짝짓기에 쓰는 앞쪽 글자 수(NFKD 단위)
_LE_BOX_MARGIN = 0.005


@dataclass
class _RawChar:
    """pdfium 원시 글자열의 보이는 원문 글자 하나(공백 아님)."""

    ch: str
    box: tuple[float, float, float, float]
    line: int
    space_after: bool = False  # 이 글자 바로 뒤, 다음 공백 아닌 글자 앞에 공백 글자가 있었음


def _raw_chars(lay: PageLayer) -> list[_RawChar]:
    """병합과 따로 짠 원시 읽기(D2-0196 ②) — 만든 글자·보이지 않는 글자·제어 글자를 빼고, 공백 글자(공백 글리프 포함)는
    앞 글자의 space_after 로만 기록. 정규화(NFC·결합)는 하지 않고 글자 하나 = 한 칸.
    계약 판 2: pdfium 줄끝 하이픈 표시(is_hyphen=True)는 공백 글리프가 아닌 '-' 로 처리."""
    out: list[_RawChar] = []
    hyphen_flags = getattr(lay, "hyphen", [])  # list[bool] 또는 빈 리스트
    for i, c in enumerate(lay.text):
        if lay.generated[i] or not lay.visible[i]:
            continue
        o = ord(c)
        # 계약 판 2: 하이픈 표시 글자를 공백 글리프보다 먼저 확인
        is_hyph = bool(hyphen_flags and i < len(hyphen_flags) and hyphen_flags[i])
        if c in _RAW_SPACE_GLYPHS:
            if is_hyph:
                c = "-"  # 줄끝 하이픈 → '-' 로
                # fall through to normal char handling below
            else:
                if out:
                    out[-1].space_after = True
                continue
        if o == 0 or (o < 0x20 and c not in "\t\n\r") or 0x80 <= o <= 0x9F:
            continue
        if c.isspace():
            if c not in "\r\n" and out:
                out[-1].space_after = True
            continue
        line = int(lay.lines[i])
        if (
            out
            and not out[-1].space_after
            and out[-1].line == line
            and (unicodedata.combining(c) != 0 or 0x1160 <= o <= 0x11FF or 0xD7B0 <= o <= 0xD7FF)
        ):
            out[-1].ch += c  # 결합 문자·한글 낱자는 앞 글자에 붙임
            continue
        out.append(_RawChar(c, tuple(lay.boxes[i]), line))
    for rc in out:
        rc.ch = unicodedata.normalize("NFC", rc.ch)
    return out


def _nfkd_units(s: str) -> list[str]:
    """글자 하나(NFC 묶음)씩 NFKC 로 — 호환 동치(전각·합자)를 같게 봄. 낱자로 쪼개지 않음."""
    return [
        u
        for u in (unicodedata.normalize("NFKC", ch) for ch in unicodedata.normalize("NFC", s))
        if u and not u.isspace()
    ]


def line_end_problems(r: Mapping[str, Any], layers: Mapping[int, PageLayer]) -> list[str]:
    """pdf2md.line_end_spaces — 줄끝 자리 at 마다 `md[at]` 이 공백 ⇔ 원시 텍스트층에서 그 줄 마지막 글자(md[at-1])와 다음 공백
    아닌 글자 사이에 공백 글자가 있었음, 그리고 그 공백은 하나(§3.4.4 「줄 경계의 공백」, D2-0196 ①②).
    **병합 모듈의 함수를 쓰지 않는다** — 짝짓기는 여기서 독자적으로: md 쪽 줄끝 앞 글자 몇 개(NFKD 단위)와 같은 꼴로 끝나는
    원시 글자 자리를 찾고(가장 길게 맞는 자리, 동점이면 다음 글자까지 맞는 자리), 그 글자의 space_after 로 정답을 정한다.
    블록의 마지막 줄 끝(at == 블록 끝)은 공백 판정 대상이 아님. 여러 줄 블록 = 상자 중심이 블록 안(가장 작은 블록
    우선)인 원시 줄 가운데 그 줄 글자의 절반 이상이 블록 글에 있고 그런 글자가 둘 이상이며
    그 줄의 공백 아닌 글자열이 블록 글(공백 제외)의 연속 부분인 줄이 둘 이상인 본문 블록
    — 그런 블록이 있는 남은 쪽은 줄끝 ≥ 1(표 블록은 이 하한에서만 뺌). 한 글자 줄·연도 줄은 세지 않음(D2-0240)."""
    md = r.get("md") or ""
    out: list[str] = []
    ends = r.get("line_ends") or []
    blocks_by_page: dict[int, list[Mapping[str, Any]]] = {}
    for b in r.get("blocks") or []:
        blocks_by_page.setdefault(b["page"], []).append(b)
    for pm in r.get("page_map") or []:
        page = pm["page"]
        lay = layers.get(page)
        if lay is None:
            continue
        raw = _raw_chars(lay)
        pblocks = [b for b in blocks_by_page.get(page, []) if b["kind"] != "figure"]
        # 원시 글자 → NFKD 단위(글자 번호 기억)
        units: list[str] = []
        unit_char: list[int] = []
        last_of_char: list[bool] = []
        for ci, rc in enumerate(raw):
            us = _nfkd_units(rc.ch)
            for k, u in enumerate(us):
                units.append(u)
                unit_char.append(ci)
                last_of_char.append(k == len(us) - 1)
        where: dict[str, list[int]] = {}
        for t, u in enumerate(units):
            where.setdefault(u, []).append(t)
        mine = [x for x in ends if pm["start_char"] <= x <= pm["end_char"]]
        # 표 HTML — 태그 자리는 글자 취급하지 않고(칸 경계), 엔티티는 원래 글자로
        view: dict[int, str] = {}  # 블록 start → 가린 글(길이 같음)
        tags: dict[int, set[int]] = {}
        for b in pblocks:
            seg = md[b["start_char"] : b["end_char"]]
            if b["kind"] == "table":
                view[b["start_char"]] = _mask_table(seg)
                tags[b["start_char"]] = {
                    b["start_char"] + i
                    for m in _TAG_OR_ENTITY.finditer(seg)
                    if not m.group(0).startswith("&")
                    for i in range(m.start(), m.end())
                }
            else:
                view[b["start_char"]] = seg
                # 렌더가 넣은 제목 표시(`#`×깊이 + 공백, §3.5.1 ⑦)는 텍스트층에 없음 — 표 태그처럼 짝짓기에서 뺌(D2-0240)
                heads = {
                    b["start_char"] + m.start() + i
                    for m in R._HEADING.finditer(seg)
                    for i in range(m.end() - m.start())
                }
                if heads:
                    tags[b["start_char"]] = heads
        for at in mine:
            hit = next((b for b in pblocks if b["start_char"] < at < b["end_char"]), None)
            if hit is None:
                continue  # 블록 끝(이음 자리 등)이거나 글 블록이 아님 — 공백 판정 대상 아님
            s0 = hit["start_char"]
            mv = view[s0]
            tg = tags.get(s0, set())
            prev: list[str] = []
            j = at - 1
            while j >= s0 and len(prev) < _LE_CTX and j not in tg:
                if not mv[j - s0].isspace():
                    prev = _nfkd_units(mv[j - s0]) + prev
                j -= 1
            nxt: list[str] = []
            j = at
            while j < hit["end_char"] and not nxt and j not in tg:
                if not mv[j - s0].isspace():
                    nxt = _nfkd_units(mv[j - s0])
                j += 1
            prev = prev[-_LE_CTX:]
            has_space = md[at].isspace() if at < len(md) else False
            if not prev:
                out.append(f"쪽 {page}: 줄끝 {at} 앞 글자를 읽지 못함")
                continue
            best: list[tuple[int, int]] = []  # (점수, 원시 글자 번호)
            need = min(len(prev), 2)
            for t in where.get(prev[-1], []):
                if not last_of_char[t]:
                    continue
                m = 0  # 맞은 앞쪽 글자 수
                skips = 0  # 엔진이 버린 글자 때문에 건너뛴 자리 수
                a = len(prev) - 1
                b = t
                while a >= 0 and b >= 0:
                    if units[b] == prev[a]:
                        m += 1
                        a -= 1
                        b -= 1
                        continue
                    d = next(
                        (d for d in range(1, 301) if b - d >= 0 and units[b - d] == prev[a]), 0
                    )
                    if m == 0:
                        break
                    skips += 1
                    if d:
                        b -= d  # 엔진이 버린 원시 글자를 건너뜀
                    elif skips <= 6:
                        a -= 1  # 원시에 없는 출력 글자(점선 등)를 건너뜀
                    else:
                        break
                if m < need:
                    continue
                base = m * 10 - skips * 6
                ci = unit_char[t]
                tier = 0  # 다음 글자 단서: 2 = 바로 다음 글자가 맞고 줄이 다름, 1 = 몇 글자 뒤, 0 = 모름, -1 = 맞는데 같은 줄(줄끝일 수 없음)
                if nxt:
                    for k2 in range(
                        1, 5
                    ):  # 엔진이 버린 글자가 사이에 있을 수 있어 가까운 몇 글자까지 봄
                        if ci + k2 < len(raw) and _nfkd_units(raw[ci + k2].ch)[:1] == nxt[:1]:
                            tier = (
                                (2 if k2 == 1 else 1) if raw[ci + k2].line != raw[ci].line else -1
                            )
                            break
                best.append(((base, tier), ci))
            if not best:
                out.append(
                    f"쪽 {page}: 줄끝 {at} 앞 글자 {md[max(0, at - 5) : at]!r} 를 원시 텍스트층 글자에 맞추지 못함"
                )
                continue
            # 가장 길게 맞는 후보들 가운데, 다음 글자까지 줄이 다르게 맞는 후보(단서 ≥ 1)가 있으면 그것만, 없으면 모두 —
            # 후보가 갈리면(같은 낱말이 여러 곳에 있음) 출력과 같은 쪽이 하나라도 있으면 통과(거짓 실패를 피함)
            top_base = max(sc[0] for sc, _ in best)
            pool = [(sc, ci) for sc, ci in best if sc[0] == top_base]
            if top_base >= 30 and any(
                sc[1] >= 1 for sc, _ in pool
            ):  # 맞춘 글자가 3개 미만이면 단서도 약해 모두 봄
                pool = [(sc, ci) for sc, ci in pool if sc[1] >= 1]
            want = {raw[ci].space_after for _, ci in pool}
            if has_space not in want:
                exp = next(iter(want))
                out.append(
                    f"쪽 {page}: 줄끝 {at} 의 공백이 원시 텍스트층과 다름 — 텍스트층에는 공백 {'있음' if exp else '없음'}, "
                    f"출력은 {'있음' if has_space else '없음'}(앞 글자 {md[max(0, at - 5) : at]!r})"
                )
            elif has_space and at + 1 < len(md) and md[at + 1].isspace():
                out.append(f"쪽 {page}: 줄끝 {at} 의 공백이 하나가 아님")
        # 여러 줄 블록 → 줄끝 ≥ 1
        # 한 글자 줄(세로 쪼갠 「사/후/관/리」 등)은 제목 글자에 우연히 들어 가도 줄로 세지 않음(D2-0240)
        multi = False
        if not mine:
            cand = [b for b in pblocks if b["kind"] != "table"]
            match_n: dict[int, dict[int, int]] = {}
            total_n: dict[int, dict[int, int]] = {}
            line_ch: dict[int, dict[int, list[str]]] = {}
            texts = {
                id(b): {u for u in _nfkd_units(md[b["start_char"] : b["end_char"]])} for b in cand
            }
            block_ns = {
                id(b): "".join(
                    u for u in _nfkd_units(md[b["start_char"] : b["end_char"]]) if not u.isspace()
                )
                for b in cand
            }
            for rc in raw:
                cx = (rc.box[0] + rc.box[2]) / 2
                cy = (rc.box[1] + rc.box[3]) / 2
                best_b = None
                best_area = 0.0
                for b in pblocks:
                    x0, y0, x1, y1 = b["source_bbox"]
                    if (
                        x0 - _LE_BOX_MARGIN <= cx <= x1 + _LE_BOX_MARGIN
                        and y0 - _LE_BOX_MARGIN <= cy <= y1 + _LE_BOX_MARGIN
                    ):
                        area = (x1 - x0) * (y1 - y0)
                        if best_b is None or area < best_area:
                            best_b, best_area = b, area
                if best_b is None or best_b["kind"] == "table":
                    continue
                bid = id(best_b)
                tn = total_n.setdefault(bid, {})
                tn[rc.line] = tn.get(rc.line, 0) + 1
                line_ch.setdefault(bid, {}).setdefault(rc.line, []).append(rc.ch)
                us = _nfkd_units(rc.ch)
                if us and all(u in texts[bid] for u in us):
                    mn = match_n.setdefault(bid, {})
                    mn[rc.line] = mn.get(rc.line, 0) + 1
            multi = False
            for bid, tn in total_n.items():
                mn = match_n.get(bid, {})
                ns = block_ns.get(bid, "")
                n_lines = 0
                for ln, tot in tn.items():
                    hit = mn.get(ln, 0)
                    ln_ns = "".join(
                        u
                        for ch in line_ch.get(bid, {}).get(ln, [])
                        for u in _nfkd_units(ch)
                        if not u.isspace()
                    )
                    if hit >= 2 and hit * 2 >= tot and ln_ns and ln_ns in ns:
                        n_lines += 1
                if n_lines >= 2:
                    multi = True
                    break
        if multi and not mine:
            out.append(f"쪽 {page}: 여러 줄 블록이 있는데 줄끝 기록 0")
    return out


#: 한 문서 줄끝 문제가 이 수 이상이면 심각(실행 중단). 줄끝 기록이 20 이상이면 max(이 값, 기록÷4).
_LE_SERIOUS_MIN = 10
_LE_SERIOUS_FRAC_DEN = 4
_LE_SERIOUS_FRAC_FLOOR = 20
LINE_END_REPORTS_NAME = "line_end_reports.json"
_LE_DOC = re.compile(r"^(.+): 쪽 ")
_LE_KIND = (
    ("여러 줄 블록이 있는데 줄끝 기록 0", "missing_line_ends"),
    ("맞추지 못함", "unpaired"),
    ("앞 글자를 읽지 못함", "unpaired"),
    ("하나가 아님", "multi_space"),
    ("공백이 원시 텍스트층과 다름", "space_mismatch"),
)


def line_end_kind(msg: str) -> str:
    """줄끝 검사 메시지 → 닫힌 종류 이름(보고 칸)."""
    for needle, name in _LE_KIND:
        if needle in msg:
            return name
    return "other"


def line_end_serious_threshold(n_ends: int) -> int:
    """한 문서에서 이 수 이상이면 심각. n_ends < 20 이면 10, 아니면 max(10, n_ends//4)."""
    if n_ends >= _LE_SERIOUS_FRAC_FLOOR:
        return max(_LE_SERIOUS_MIN, n_ends // _LE_SERIOUS_FRAC_DEN)
    return _LE_SERIOUS_MIN


def _line_end_doc_id(msg: str) -> str:
    m = _LE_DOC.match(msg)
    return m.group(1) if m else msg.split(": ", 1)[0]


def split_line_end_issues(
    messages: list[str], ends_by_id: Mapping[str, int]
) -> tuple[list[str], list[str]]:
    """줄끝 문제 목록 → (심각, 보고). 한 문서의 개수가 문턱 미만이면 전부 보고(실행을 멈추지 않음 — D2-0242)."""
    by: dict[str, list[str]] = {}
    for msg in messages:
        by.setdefault(_line_end_doc_id(msg), []).append(msg)
    serious: list[str] = []
    reports: list[str] = []
    for did, msgs in by.items():
        if len(msgs) >= line_end_serious_threshold(ends_by_id.get(did, 0)):
            serious.extend(msgs)
        else:
            reports.extend(msgs)
    return serious, reports


def _write_line_end_reports(
    d: Path, reports: list[str], serious: list[str], measures: dict[str, Any]
) -> None:
    """logs/line_end_reports.json 과 measures.pdf2md.line_ends 의 보고 칸. 정체성 밖(logs·measures)."""
    by_kind = dict(Counter(line_end_kind(m) for m in reports))
    files = sorted({_line_end_doc_id(m) for m in reports})
    payload = {
        "reports": len(reports),
        "report_files": len(files),
        "report_by_kind": by_kind,
        "serious": len(serious),
        "items": reports,
        "serious_items": serious,
    }
    logs = d / M.LOGS_DIR
    logs.mkdir(exist_ok=True)
    (logs / LINE_END_REPORTS_NAME).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    le = measures.get("pdf2md.line_ends")
    if isinstance(le, dict):
        le["reports"] = len(reports)
        le["report_files"] = len(files)
        le["report_by_kind"] = by_kind
        le["serious"] = len(serious)
        (d / M.MEASURES_NAME).write_text(
            json.dumps(measures, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )


def label_problems(r: Mapping[str, Any]) -> list[str]:
    """pdf2md.label_rule."""
    pm = r.get("page_map") or []
    want, _ = LB.compute([p["page"] for p in pm], r.get("page_parts") or [])
    bad = [p["page"] for p in pm if p.get("label") != want.get(p["page"])]
    return [f"label 이 §3.5.3 규칙과 다른 쪽 {bad[:10]}"] if bad else []


#: §3.6 문서 단위 검사 — 어기면 그 문서를 conversion_error(doc_check:<이름>)로 격리
DOC_CHECKS = (
    "page.markers_match_map",
    "page.map_offsets_in_range",
    "text.nfc",
    "pdf2md.text_layer_only",
    "pdf2md.no_control_chars",
    "pdf2md.no_parts_in_body",
)


def doc_check(r: Mapping[str, Any], layers: Mapping[int, PageLayer]) -> dict[str, list[str]]:
    res = {
        "page.markers_match_map": markers_problems(r),
        "page.map_offsets_in_range": offsets_problems(r),
        "text.nfc": nfc_problems(r),
        "pdf2md.text_layer_only": text_layer_problems(r, layers),
        "pdf2md.no_control_chars": control_problems(r),
        "pdf2md.no_parts_in_body": parts_in_body_problems(r, layers),
    }
    return {k: v for k, v in res.items() if v}


# ───────────────────────────── postcheck(산출물 전수) ─────────────────────────────


@dataclass(frozen=True)
class LayerReader:
    """산출물 사후 검사가 원문 PDF 의 텍스트층을 다시 읽는 함수 — 피클 가능한 값 객체(프로세스 풀 일꾼으로 보내려고)."""

    corpus_dir: Path | None

    def __call__(self, row: Mapping[str, Any], pages: list[int]) -> dict[int, PageLayer] | None:
        from . import textlayer as tl  # noqa: PLC0415 — pypdfium2 는 쓸 때만 읽음

        try:
            path = (self.corpus_dir or Path(".")) / (row.get("path_on_disk") or row["path"])
            return {x.page: x for x in tl.read_pages(path, pages)}
        except Exception:  # noqa: BLE001 — 다시 읽지 못함은 검사 실패로 적음
            return None


def _post_doc(
    job: tuple[dict[str, Any], dict[str, Any] | None, Any, bool],
) -> tuple[list[str], list[str], list[str]]:
    """문서 하나의 텍스트층 재독 검사 → (no_parts_in_body 문제, text_layer_only 문제, line_end_spaces 문제) — 문제마다 「<id>: 」를 앞에 붙임.
    모듈 최상위 함수(프로세스 풀 일꾼으로 피클 가능). 텍스트층은 문서마다 한 번만 읽음."""
    r, row, read_layers, skip = job
    rid = r["id"]
    layers = None
    if r.get("page_map") and not skip and row is not None and read_layers is not None:
        layers = read_layers(row, [p["page"] for p in r["page_map"]])
    pibb = [f"{rid}: {m}" for m in parts_in_body_problems(r, layers)]
    if not r.get("page_map") or skip:
        return pibb, [], []
    if layers is None:
        return pibb, [f"{rid}: 텍스트층을 다시 읽지 못함"], []
    return (
        pibb,
        [f"{rid}: {m}" for m in text_layer_problems(r, layers)],
        [f"{rid}: {m}" for m in line_end_problems(r, layers)],
    )


def _map_docs(fn: Any, jobs: list[Any], workers: int) -> list[Any]:
    """문서 단위 일을 workers 개 프로세스(spawn)로 나눠 돌리되 결과는 jobs 순서 그대로(pool.map). 일이 적거나 workers ≤ 1 이면 순차.
    일꾼 프로세스가 비정상 종료하면(BrokenProcessPool) 순차로 다시 돌림. 일꾼의 일반 예외는 그대로 올림(결함 — 숨기지 않음)."""
    n = min(workers, len(jobs))
    if n <= 1:
        return [fn(j) for j in jobs]
    ctx = multiprocessing.get_context("spawn")
    try:
        with concurrent.futures.ProcessPoolExecutor(max_workers=n, mp_context=ctx) as pool:
            return list(pool.map(fn, jobs, chunksize=max(1, len(jobs) // (n * 4))))
    except concurrent.futures.process.BrokenProcessPool:
        return [fn(j) for j in jobs]


@dataclass
class PostInputs:
    """postcheck 가 산출물 밖에서 받는 것 — 재선정한 행·텍스트층 읽기 함수·절대경로 목록·잰 엔진 판."""

    selected: (
        list[dict[str, Any]] | None
    )  # 고른 행(표본·limit 반영) — None 이면 records_closed 를 보지 못함
    read_layers: Any = None  # (row) → {page: PageLayer} | None
    skip_layer_checks: bool = False  # 개발 재검사에서 corpus_dir 를 주지 않음 — 텍스트층 두 검사를 건너뜀(결과에 그렇게 적음)
    abs_paths: tuple[str, ...] = ()
    engine_versions: Mapping[str, str] | None = None
    measure_names: tuple[str, ...] = ()
    workers: int = 1  # 재독 검사 프로세스 수(문서 단위 병렬 — 결과는 순차와 같음). read_layers 가 LayerReader 일 때만 씀


def postcheck(artifact_dir: Path, post: PostInputs) -> dict[str, list[str]]:
    """[[produces]] md 의 postcheck 전수 — {검사 이름: 문제 목록}(빈 목록 = 통과). manifest 를 쓰기 전에 부른다."""
    d = Path(artifact_dir)
    res: dict[str, list[str]] = {}
    top = {p.name for p in d.iterdir()} - {M.MANIFEST_NAME, M.MEASURES_NAME, M.LOGS_DIR}
    paths, sp = shard_paths(d / SHARD_DIR)
    res["layout.documents_shards"] = sp + [
        f"산출물 맨 위에 모르는 것: {sorted(top - OK_TOP)}"
    ] * bool(top - OK_TOP)
    recs: list[dict[str, Any]] = []
    parse: list[str] = []
    for p in paths:
        try:
            recs.extend(read_jsonl_zst(p))
        except (ValueError, UnicodeDecodeError, zstandard.ZstdError) as e:
            parse.append(f"{p.name}: {e}")
    res["jsonl.parse_utf8"] = parse
    if paths and not recs:
        res["layout.documents_shards"].append("샤드가 있는데 문서 0")
    res["record.required_fields"] = [
        f"{r.get('id')}: {m}" for r in recs for m in required_fields(r)
    ][:50]
    ids = [r.get("id") for r in recs]
    res["record.id_unique"] = ["id 가 겹침"] if len(set(ids)) != len(ids) else []
    res["record.order_by_id"] = (
        ["문서 순서가 id 오름차순이 아님"] if ids != sorted(ids, key=str) else []
    )
    res["text.nfc"] = [f"{r.get('id')}: {m}" for r in recs for m in nfc_problems(r)]
    res["page.markers_match_map"] = [
        f"{r.get('id')}: {m}" for r in recs for m in markers_problems(r)
    ][:50]
    res["page.map_offsets_in_range"] = [
        f"{r.get('id')}: {m}" for r in recs for m in offsets_problems(r)
    ][:50]
    res["page.basis_present"] = [
        f"{r.get('id')}: page_basis"
        for r in recs
        if r.get("page_basis") not in MD_ENUMS["page_basis"]
    ]
    # 도구 고유
    try:
        measures = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        measures = {}
        res["artifact.measures_present"] = [f"measures.json 을 읽지 못함: {e}"]
    else:
        names = set(post.measure_names)
        res["artifact.measures_present"] = (
            [
                f"measures 이름 차이: 없음 {sorted(names - set(measures))}, 남음 "
                f"{sorted(set(measures) - names)}"
            ]
            if set(measures) != names
            else []
        )
    sel = post.selected
    if sel is None:
        res["pdf2md.records_closed"] = ["고른 행을 다시 셀 수 없음(입력을 읽지 못함)"]
    else:
        want = [f"md:{row['id'][4:]}" for row in sel]
        res["pdf2md.records_closed"] = (
            [f"레코드 {len(ids)} ≠ 고른 행 {len(want)} 또는 id 집합이 다름"]
            if sorted(ids) != sorted(want)
            else []
        )
    lg = measures.get("pdf2md.ledger")
    if not isinstance(lg, dict):
        res["pdf2md.ledger_closure"] = ["measure pdf2md.ledger 가 없음"]
    else:
        again = LG.build(
            recs,
            **{
                k: lg.get(k, 0)
                for k in (
                    "rows_in",
                    "rows_not_routed",
                    "files_selected",
                    "files_sampled_out",
                    "files_limited_out",
                    "pages_blank",
                )
            },
        )
        res["pdf2md.ledger_closure"] = LG.closure_problems(lg, len(recs)) + (
            ["measure 장부 ≠ 레코드에서 다시 센 장부"] if again != lg else []
        )
    res["pdf2md.no_control_chars"] = [f"{r['id']}: {m}" for r in recs for m in control_problems(r)][
        :50
    ]
    mk: list[str] = []
    for r in recs:
        md = r.get("md") or ""
        got = [int(m.group(1)) for m in R.MARKER.finditer(md)]
        excl = {e["page"] for e in r.get("pages_excluded") or []}
        pt = r.get("pages_total") or 0
        if got != [k for k in range(1, pt + 1) if k not in excl]:
            mk.append(f"{r['id']}: 표식 {got[:10]}… ≠ 1..{pt} − 제외 {sorted(excl)[:10]}")
    res["pdf2md.markers_on_kept_pages"] = mk[:50]
    # ── 텍스트층을 다시 읽는 세 검사(no_parts_in_body·text_layer_only·line_end_spaces) — 문서마다 한 번 읽어 셋을 함께 ──
    # 문서 단위로 독립이라 프로세스 풀로 병렬화해도 같은 결과(문서 순서 보존 — pool.map). post.workers = 1 이거나 읽기 함수가
    # 피클 가능한 LayerReader 가 아니면 순차(결과는 같음). 판 2: parts_in_body 는 텍스트층 사본 수 비교(§2.4.2·D2-0196 ②).
    rows_by_id = {f"md:{row['id'][4:]}": row for row in sel or []}
    jobs = [(r, rows_by_id.get(r["id"]), post.read_layers, post.skip_layer_checks) for r in recs]
    per_doc = _map_docs(
        _post_doc, jobs, post.workers if isinstance(post.read_layers, LayerReader) else 1
    )
    res["pdf2md.no_parts_in_body"] = [m for x in per_doc for m in x[0]][:50]
    res["pdf2md.label_rule"] = [f"{r['id']}: {m}" for r in recs for m in label_problems(r)][:50]
    tl = [m for x in per_doc for m in x[1]]
    le = [m for x in per_doc for m in x[2]]
    res["pdf2md.text_layer_only"] = tl[:50]
    ends_by_id = {str(r.get("id")): len(r.get("line_ends") or []) for r in recs}
    serious, reports = split_line_end_issues(le, ends_by_id)
    res["pdf2md.line_end_spaces"] = serious[:50]
    if not post.skip_layer_checks:
        _write_line_end_reports(d, reports, serious, measures)
    ei: list[str] = []
    eng = measures.get("pdf2md.engine") or {}
    for r in recs:
        ex = r.get("extractor") or {}
        if ex.get("tool") != "pdf2md" or ex.get("engine") != eng.get("name"):
            ei.append(f"{r['id']}: extractor {ex}")
            break
        want_v = (eng.get("versions") or {}).get(ex.get("engine"))
        if ex.get("engine_version") != want_v:
            ei.append(f"{r['id']}: engine_version {ex.get('engine_version')!r} ≠ 잰 판 {want_v!r}")
            break
    if post.engine_versions is not None and dict(eng.get("versions") or {}) != dict(
        post.engine_versions
    ):
        ei.append("measure pdf2md.engine.versions ≠ precheck 가 잰 판")
    res["pdf2md.engine_identity"] = ei
    res["pdf2md.no_absolute_paths"] = absolute_path_hits(d, post.abs_paths)
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        res["artifact.resolved_config"] = M.check_resolved_body(body)
    except (OSError, M.ManifestError, ValueError) as e:
        res["artifact.resolved_config"] = [f"resolved_config 를 읽지 못함: {e}"]
    listed = {rel for rel, _ in M.content_files(d)}
    want_files = {f"{SHARD_DIR}/{p.name}" for p in paths} | {M.RESOLVED_CONFIG_NAME}
    res["artifact.files_listed"] = (
        [f"내용 파일 차이: {sorted(listed ^ want_files)[:10]}"] if listed != want_files else []
    )
    return res


def absolute_path_hits(d: Path, abs_paths: Iterable[str]) -> list[str]:
    """pdf2md.no_absolute_paths — 레코드·measures·logs 안에 이 기계의 절대경로 문자열."""
    needles = sorted({p.rstrip("/") for p in abs_paths if p and len(p) > 1}, key=len, reverse=True)
    if not needles:
        return []
    hits: list[str] = []
    # logs/run_context.json 은 뺀다 — spine 규약(manifest.write_run_context)이 실행 문맥의 절대경로를 그 파일에 적게 함
    # (정체성 밖 자리). 계약 §2.4.2 의 「logs 에 절대경로 없음」과 부딪히는 곳이라 보고함.
    skip = {f"{M.LOGS_DIR}/{M.RUN_CONTEXT_NAME}"}  # manifest.json 도 봄(있으면 — 재검사 때, PD47)
    files = [p for p in d.rglob("*") if p.is_file() and p.relative_to(d).as_posix() not in skip]
    for p in files:
        try:
            if p.suffix == ".zst":
                with open(p, "rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh) as rd:
                    text = rd.read().decode("utf-8", "replace")
            else:
                text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for n in needles:
            if n in text:
                hits.append(f"{p.relative_to(d).as_posix()}: 절대경로 {n[:3]}…")
                break
    return hits


def failed(res: Mapping[str, list[str]]) -> list[dict[str, str]]:
    return [problem(k, "postcheck_failed", m) for k, ms in res.items() for m in ms]


def os_paths(ctx: Ctx) -> tuple[str, ...]:
    """이 기계의 절대경로 — 네 뿌리 + 엔진 환경(PMODEL_PDF2MD_ENGINE_PYTHON 이 가리키는 환경 뿌리, PD47)."""
    out = [
        str(p)
        for p in (ctx.corpus_dir, ctx.output_dir, ctx.work_dir, ctx.repo_root)
        if p is not None
    ]
    py = os.environ.get("PMODEL_PDF2MD_ENGINE_PYTHON")
    if py and os.path.isabs(py):
        out.append(os.path.dirname(os.path.dirname(py)))  # <환경>/bin/python → <환경>
    return tuple(os.path.realpath(p) for p in out) + tuple(out)
