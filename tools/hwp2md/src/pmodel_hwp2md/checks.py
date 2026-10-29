# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""precheck(설계 §2.4 — 시작 전 전수)·postcheck(types.toml md_docs 의 checks ∪ requires + 도구 고유, docs/tools/hwp2md.md §7·§8).

precheck 는 [{item, error, message}] 를 돌려준다(빈 목록 = 통과). postcheck 는 {검사 이름: [문제…]} — 문제가 하나라도 있으면 manifest 를
쓰지 않는다(D2-0048). 검사 이름은 tool.toml [[produces]].postcheck 와 같다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import CONTRACT_VERSION, TOOL, probe, rawio, select
from . import engine as E
from ._vendor import manifest as M
from .body import FIG_MARK, PAGE_MARK, PART_ROLES, body_chars
from .convert import ENGINE_OF, FAIL_REASONS, PAGE_BASIS, RHWP_FORMATS, engine_version, record_id
from .htmltable import shape_of
from .params import (
    IMPLEMENTED_ENGINES,
    IMPLEMENTED_INPUT_SELECT,
    ConvertParams,
    parse_pilot,
    pilot_problems,
    pilot_sample_problems,
    sample_problems,
)

PAGE_BASIS_ENUM = ("pdf-physical", "rhwp-layout", "xlsx-sheet", "none")
EXCLUDE_ENUM = ("conversion_error", "conversion_timeout", "encrypted", "near_empty", "ocr_only")
FLAG_ENUM = (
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
)
PAGE_FLAGS = ("respaced", "spacing_fail", "column_order_suspect", "low_output")
DISK_FACTOR = 3  # 출력 여유 ≥ 고른 파일 크기 합 × 이 값(도구 상수 — md·zstd 가 원본보다 작다는 실측 전제 없이 넉넉히)
WORK_FACTOR = 4  # 작업 디렉터리 여유 ≥ 가장 큰 파일 × 이 값(그림 자원·쪽 파일)


def finding(item: str, error: str, message: str) -> dict[str, str]:
    return {"item": item, "error": error, "message": message}


def find_artifact(output_dir: Path, content_id: str) -> Path | None:
    for m in sorted(
        output_dir.glob(
            f"[!_]*/[!_]*/{content_id.split(':')[-1][: M.ID_DIR_LEN]}/{M.MANIFEST_NAME}"
        )
    ):
        try:
            if (M.read_manifest(m.parent) or {}).get("content_id") == content_id:
                return m.parent
        except M.ManifestError:
            continue
    return None


def revoked_problems(output_dir: Path, content_ids: list[str]) -> list[str]:
    """입력·조상의 철회 사건(`_registry/promotions.jsonl` 의 event = revoke) — 읽기만(spine registry.revoked_ancestors 와 같은 규칙)."""
    led = output_dir / "_registry" / "promotions.jsonl"
    revs: dict[str, str] = {}
    if led.is_file():
        for n, ln in enumerate(led.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
            except ValueError:
                return [f"사건 장부 {led.name}:{n} 이 깨짐 — 철회 여부를 확인하지 못함"]
            if r.get("event") == "revoke" and isinstance(r.get("content_id"), str):
                revs[r["content_id"]] = r.get("reason") or ""
    probs: list[str] = []
    seen = set(content_ids)
    queue = list(content_ids)
    while queue:
        cid = queue.pop(0)
        if cid in revs:
            probs.append(f"{cid[:26]}…: 철회됨(이유: {revs[cid]})")
        d = find_artifact(output_dir, cid)
        if (
            d is None
        ):  # 입력 자신이면 inputs.manifest 가, 조상이면 그 생산자의 일 — 여기서는 철회 사건만 셈
            continue
        for p in (M.read_manifest(d) or {}).get("parents") or []:
            if p["content_id"] not in seen:
                seen.add(p["content_id"])
                queue.append(p["content_id"])
    return probs


# ── precheck ─────────────────────────────────────────────────────────────
#: 파라미터 → 값을 적는 자리(운영자가 고칠 곳 — param_invalid 문구에 함께)
PARAM_SOURCE = {
    "input_select": "config convert.hwp_input_select",
    "engine": "config convert.hwp_engine",
    "timeout_seconds": "config convert.hwp_timeout_seconds",
    "near_empty_chars": "config convert.hwp_near_empty_chars",
    "pilot": "config convert.hwp_pilot",
    "full_run_approval": "config convert.hwp_full_run_approval",
    "sample": "명령 줄 --sample",
    "raw": "레시피 convert 단계 consumes.raw",
    "text": "레시피 convert 단계 consumes.text",
    "num_workers": "config(.local) convert 의 num_workers",
    "log_level": "명령 줄 log_level",
}
_KO = {
    "missing": "값이 없음",
    "too_short": "비어 있으면 안 됨",
    "extra_forbidden": "모르는 키(오타인지 확인)",
    "literal_error": "허용 값 밖",
    "string_pattern_mismatch": "꼴이 틀림",
    "greater_than_equal": "최솟값보다 작음",
    "int_parsing": "정수여야 함",
    "int_type": "정수여야 함",
    "int_from_float": "정수여야 함",
    "string_type": "문자열이어야 함",
    "dict_type": "키-값 묶음이어야 함",
    "list_type": "목록이어야 함",
    "model_type": "키-값 묶음이어야 함",
}


def ko_errors(e: ValidationError, prefix: str = "") -> str:
    """pydantic 오류 → 한국어 한 줄씩(어느 칸·무엇이 틀림·받은 값·고칠 자리)."""
    out = []
    for er in e.errors(include_url=False):
        loc = prefix + ".".join(str(x) for x in er["loc"])
        what = _KO.get(er["type"], er["msg"])
        ctx = er.get("ctx") or {}
        if er["type"] == "literal_error" and "expected" in ctx:
            what += f"(허용: {ctx['expected']})"
        if er["type"] == "string_pattern_mismatch" and "pattern" in ctx:
            what += f"(꼴: {ctx['pattern']})"
        if er["type"] == "greater_than_equal" and "ge" in ctx:
            what += f"(≥ {ctx['ge']})"
        got = "" if er["type"] == "missing" else f" — 받은 값 {er.get('input')!r:.60}"
        top = loc.split(".")[0].split("[")[0]
        where = f" [고칠 곳: {PARAM_SOURCE[top]}]" if top in PARAM_SOURCE else ""
        out.append(f"{loc}: {what}{got}{where}")
    return "; ".join(out)


def validate_params(raw: dict[str, Any]) -> tuple[ConvertParams | None, list[dict[str, str]]]:
    try:
        p = ConvertParams.model_validate(raw)
    except ValidationError as e:
        return None, [
            finding("params.schema", "param_invalid", f"파라미터가 맞지 않음 — {ko_errors(e)}")
        ]
    out: list[dict[str, str]] = []
    for nm, ref in (("raw", p.raw), ("text", p.text)):
        parts = ref.path.split("/") if ref is not None else []
        if ref is not None and (
            parts[0] != "<output>" or len(parts) != 4 or any(not x or x == ".." for x in parts)
        ):
            out.append(
                finding(
                    "params.schema",
                    "param_invalid",
                    f"{nm}.path 는 자리표시 `<output>/<도구>/<이름>/<id 12자>` 꼴이어야 함(절대경로·상대경로 아님): {ref.path!r}",
                )
            )
        if ref is not None and not M.is_content_id(ref.content_id):
            out.append(
                finding(
                    "params.schema",
                    "param_invalid",
                    f"{nm}.content_id 꼴이 아님: {ref.content_id!r}",
                )
            )
    if p.input_select not in IMPLEMENTED_INPUT_SELECT or p.engine not in IMPLEMENTED_ENGINES:
        out.append(
            finding(
                "params.implemented",
                "param_value_not_implemented",
                f"input_select={p.input_select}·engine={p.engine} 중 이 판에 없는 값",
            )
        )
    out += [finding("params.sample_shape", "param_invalid", m) for m in sample_problems(p.sample)]
    if p.sample is None and p.full_run_approval is None:
        out.append(
            finding(
                "params.full_run_approved",
                "full_run_not_approved",
                "표본 실행이 아닌데 전체 변환 승인 값(full_run_approval = D2-NNNN@<파일럿 표본 id 12자>)이 비었음",
            )
        )
    if p.pilot is not None:
        try:
            parse_pilot(p.pilot)
        except ValidationError as e:
            out.append(
                finding(
                    "params.pilot_shape",
                    "param_invalid",
                    f"파일럿 층 꼴이 틀림 — {ko_errors(e, 'pilot.')}",
                )
            )
            return p, out
    out += [
        finding("params.pilot_shape", "pilot_sample_mismatch", m) for m in pilot_sample_problems(p)
    ]
    out += [finding("params.pilot_shape", "param_invalid", m) for m in pilot_problems(p)]
    return p, out


def paths_unknown_message(dirs: dict[str, Path | None]) -> str:
    miss = [k for k, v in dirs.items() if v is None]
    how = {
        "corpus_dir": "--corpus-dir 또는 env PMODEL_CORPUS",
        "output_dir": "--out 또는 env PMODEL_OUTPUT",
        "work_dir": "--work-dir 또는 env PMODEL_WORK",
    }
    return (
        f"{'·'.join(miss)} 를 모름 — 저장소 루트의 pmodel.toml(현재 디렉터리와 그 위에서 찾음)에 적거나 "
        + ", ".join(f"{k}: {how[k]}" for k in miss)
        + " 로 준다"
    )


def precheck(
    raw_params: dict[str, Any] | ConvertParams,
    *,
    output_dir: Path | None = None,
    corpus_dir: Path | None = None,
    work_dir: Path | None = None,
) -> list[dict[str, str]]:
    """tool.toml [precheck].items 전수(빈 목록 = 통과). 경로를 모르면(None) paths_unknown."""
    return run_precheck(
        raw_params, output_dir=output_dir, corpus_dir=corpus_dir, work_dir=work_dir
    )[0]


def run_precheck(
    raw_params: dict[str, Any] | ConvertParams,
    *,
    output_dir: Path | None,
    corpus_dir: Path | None,
    work_dir: Path | None,
    name: str | None = None,
) -> tuple[list[dict[str, str]], InputCtx | None, ConvertParams | None]:
    """name = 이 실행의 산출물 이름(꾸러미 outputs.md) — 승인 값의 파일럿 표본을 같은 이름 아래에서 찾음."""
    if isinstance(raw_params, ConvertParams):
        p, out = raw_params, []
    else:
        p, out = validate_params(raw_params)
    if p is None or any(
        f["error"] in ("param_invalid", "param_value_not_implemented") for f in out
    ):  # 틀린 값으로 고르지 않게
        return out, None, p
    if output_dir is None or corpus_dir is None or work_dir is None:
        return (
            out
            + [
                finding(
                    "env.paths_known",
                    "paths_unknown",
                    paths_unknown_message(
                        {"corpus_dir": corpus_dir, "output_dir": output_dir, "work_dir": work_dir}
                    ),
                )
            ],
            None,
            p,
        )
    try:
        import zstandard  # noqa: F401, PLC0415
    except ImportError:
        out.append(
            finding("env.python_deps", "env_missing_dependency", "zstandard 를 불러오지 못함")
        )
        return out, None, p
    offline_notice()
    eng = engine_findings(E.binary(work_dir))
    out += eng
    ctx = InputCtx.load(p, output_dir, corpus_dir)
    out += ctx.findings
    if p.sample is None and p.full_run_approval is not None and not eng:
        out += [
            finding("params.full_run_approved", "full_run_not_approved", m)
            for m in approval_problems(p, output_dir, work_dir, name)
        ]
    if ctx.selected is not None:
        need = sum(r["size"] for r in ctx.selected) * DISK_FACTOR
        big = max((r["size"] for r in ctx.selected), default=0) * WORK_FACTOR
        for item, d, n in (("env.disk_free", output_dir, need), ("env.disk_free", work_dir, big)):
            try:
                free = shutil.disk_usage(d if d.exists() else d.parent).free
                if free < n:
                    out.append(
                        finding(item, "disk_full", f"{d} 여유 {free} 바이트 < 필요 추정 {n} 바이트")
                    )
            except OSError as e:
                out.append(finding(item, "output_not_writable", f"{d}: {e}"))
    for item, d in (
        ("env.work_dir_writable", work_dir / "hwp2md"),
        ("output.dir_writable", output_dir),
    ):
        try:
            d.mkdir(parents=True, exist_ok=True)
            t = d / f"_tmp-precheck-{os.getpid()}"
            t.mkdir()
            t.rmdir()
        except OSError as e:
            out.append(finding(item, "output_not_writable", f"{d} 에 쓸 수 없음: {e}"))
    return out, ctx, p


OFFLINE_KEYS = ("HF_HUB_OFFLINE", "HF_DATASETS_OFFLINE", "TRANSFORMERS_OFFLINE", "UV_OFFLINE")


def offline_notice() -> None:
    """precheck env.offline(알림 항목) — 이 도구는 네트워크를 열지 않음(tool.toml network = false). spine 의 오프라인 env 주입 여부를 알림."""
    have = [k for k in OFFLINE_KEYS if os.environ.get(k) == "1"]
    state = (
        "주입됨(" + "·".join(have) + ")"
        if have
        else "없음(도구 단독 실행 — 이 도구는 어차피 연결을 열지 않음)"
    )
    print(  # noqa: T201 — 운영자 알림
        f"hwp2md: 알림 — 네트워크 없이 돈다(rhwp·판독기 모두 로컬). 오프라인 env: {state}",
        file=sys.stderr,
    )  # noqa: T201


#: 재사용·승인 대조에 쓰는 엔진 정체 키(D2-0187 ①) — rhwp_sha256·python 은 manifest 에 기록만(다른 기계 빌드·파이썬을 막지 않게)
ENGINE_COMPARE_KEYS = ("rhwp", "rhwp_commit", "rhwp_probe")


def same_engine(a: dict[str, Any] | None, b: dict[str, Any]) -> bool:
    return isinstance(a, dict) and all(a.get(k) == b.get(k) for k in ENGINE_COMPARE_KEYS)


def cache_engine_versions(ident: Mapping[str, Any] | None) -> dict[str, str] | None:
    """캐시 키에 넣는 엔진 정체 — 행동만(판·커밋·탐침). 바이너리 해시·파이썬 판은 기록만이고 키에 넣지 않음(D2-0187 ①·§5.18.6 E1)."""
    if not isinstance(ident, Mapping) or any(
        k not in ident or not isinstance(ident[k], str) for k in ENGINE_COMPARE_KEYS
    ):
        return None
    return {k: ident[k] for k in ENGINE_COMPARE_KEYS}


def convert_derivation_key(
    *,
    parents: list[dict[str, Any]],
    params_hash: str,
    resolved_config_sha256: str,
    source_digest: str,
    engine_versions: dict[str, str] | None,
) -> str:
    """변환 캐시 키. engine 인자는 None(producer.engine 기록과 별개 — 예전 호출과 같은 자리)."""
    from . import CONTRACT_VERSION, TOOL_VERSION  # noqa: PLC0415

    return M.derivation_key(
        parents=parents,
        params_hash=params_hash,
        resolved_config_sha256=resolved_config_sha256,
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=None,
        engine_versions=engine_versions,
        contract_version=CONTRACT_VERSION,
        source_digest=source_digest,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )


def engine_identity(work_dir: Path) -> dict[str, str]:
    """manifest producer.engine_versions(키 = rhwp·rhwp_commit·rhwp_sha256·rhwp_probe·python — D2-0182 ⑤)."""
    h = hashlib.sha256()
    with open(E.binary(work_dir), "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return {
        "rhwp": E.VERSION,
        "rhwp_commit": E.COMMIT,
        "rhwp_sha256": h.hexdigest(),
        "rhwp_probe": probe.PROBE_DIGEST,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
    }


def approval_problems(
    p: ConvertParams, output_dir: Path, work_dir: Path, name: str | None = None
) -> list[str]:
    """승인 값 D2-NNNN@<id12> 의 파일럿 표본이 지금 실행과 같은 입력·층·도구 판·도구 소스·엔진으로 만든 표본 실행 산출물인가(D2-0182 ②).
    결정 장부에 그 번호가 있는지는 보지 않음."""
    from . import TOOL_VERSION  # noqa: PLC0415
    from .cli import (  # noqa: PLC0415
        CACHE_IGNORE,  # noqa: PLC0415
        ROOT,
        SRC_DIR,
    )

    dec, _, id12 = (p.full_run_approval or "").partition("@")
    if not name:
        return [
            f"승인 값 {p.full_run_approval}: 이 실행의 산출물 이름(꾸러미 outputs.md)을 몰라 파일럿 표본을 찾지 못함"
        ]
    d = output_dir / TOOL / name / id12
    if not (d / M.MANIFEST_NAME).is_file():
        return [
            f"승인 값 {p.full_run_approval}: 파일럿 표본 산출물 {TOOL}/{name}/{id12} 가 출력 루트({output_dir})에 없음"
        ]
    try:
        m = M.read_manifest(d) or {}
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError) as e:
        return [f"승인 값 {p.full_run_approval}: 표본 산출물을 읽지 못함 — {e}"]
    sp = dict(body.get("params") or {})
    diffs: list[str] = []
    if sp.get("sample") is None:
        diffs.append("표본 실행 산출물이 아님(sample = null)")
    if sp.get("pilot") is None:
        diffs.append(
            "파일럿 층 없이 만든 표본임(pilot = null — 층을 무시한 표본은 승인 근거가 될 수 없음)"
        )
    now = p.model_dump(mode="json")
    drop = {"sample", *CACHE_IGNORE}

    def ident(
        d: dict[str, Any],
    ) -> dict[str, Any]:  # raw·text 는 content_id 만(ref·path 는 이름표 — H59)
        return {
            k: ((v or {}).get("content_id") if k in ("raw", "text") else v)
            for k, v in d.items()
            if k not in drop
        }

    a, b = ident(sp), ident(now)
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            diffs.append(f"파라미터 {k} 가 다름(표본 {a.get(k)!r:.60} · 지금 {b.get(k)!r:.60})")
    if (
        body.get("contract_version") != CONTRACT_VERSION
        or m.get("contract_version") != CONTRACT_VERSION
        or (m.get("producer") or {}).get("tool_version") != TOOL_VERSION
    ):
        diffs.append("도구 판(tool_version·contract_version)이 다름")
    cur = engine_identity(work_dir)
    try:
        key = convert_derivation_key(
            parents=m.get("parents") or [],
            params_hash=m.get("params_hash", ""),
            resolved_config_sha256=M.KEY_PREFIX + M.file_sha256(d / M.RESOLVED_CONFIG_NAME),
            source_digest=M.tree_digest([SRC_DIR], ROOT),
            engine_versions=cache_engine_versions(cur),
        )
        if key != m.get("derivation_key"):
            diffs.append("도구 소스가 다름(표본을 만든 뒤 도구 코드가 바뀜)")
    except M.ManifestError as e:
        diffs.append(f"표본의 캐시 키를 다시 셈하지 못함: {e}")
    got = (m.get("producer") or {}).get("engine_versions") or {}
    if any(got.get(k) != cur.get(k) for k in ENGINE_COMPARE_KEYS):
        diffs.append("엔진 정체(rhwp 판·커밋·행동 대조 탐침)가 다름")
    return [
        f"승인 값 {p.full_run_approval}({dec}): 파일럿 표본 {id12} 과 지금 실행이 다름 — {x}"
        for x in diffs
    ]


def engine_findings(exe: Path) -> list[dict[str, str]]:
    if not exe.is_file() or not os.access(exe, os.X_OK):
        return [
            finding(
                "env.engine_present",
                "engine_missing",
                "rhwp 실행 파일이 <work_dir>/tools/bin/rhwp 에 없거나 실행 권한이 없음",
            )
        ]
    rc, line, err = E.version_of(exe)
    alert_if_other_build(exe)
    if rc != 0:
        return [
            finding(
                "env.engine_runs",
                "engine_cannot_run",
                f"rhwp --version 끝 코드 {rc}: {err.strip()[:160]}",
            )
        ]
    if line != f"rhwp {E.VERSION}":
        return [
            finding(
                "env.engine_version", "engine_version_mismatch", f"판 {line!r} ≠ 'rhwp {E.VERSION}'"
            )
        ]
    try:
        got = probe.run_probe(exe)
    except (E.Timeout, E.EngineStuck, OSError) as e:
        return [
            finding(
                "env.engine_probe", "engine_probe_mismatch", f"탐침 실행 실패: {type(e).__name__}"
            )
        ]
    if got != probe.PROBE_DIGEST:
        return [
            finding(
                "env.engine_probe",
                "engine_probe_mismatch",
                f"탐침 digest {got[:23]}… ≠ 고정값 {probe.PROBE_DIGEST[:23]}…",
            )
        ]
    return []


def alert_if_other_build(exe: Path) -> None:
    """바이너리 해시가 기준 빌드와 다르면 알림만(§4.1 — 다른 기계 빌드를 막지 않음). 표준 오류로."""
    try:
        h = hashlib.sha256(exe.read_bytes()).hexdigest()
    except OSError:
        return
    if h != E.REFERENCE_SHA256:
        print(  # noqa: T201 — 운영자 알림
            f"hwp2md: 알림 — rhwp 바이너리 sha256 {h[:12]}… 가 기준 빌드({E.REFERENCE_SHA256[:12]}…)와 다른 빌드 — "
            "판·행동 대조로 확인함(manifest 에 이 해시를 적음)",
            file=sys.stderr,
        )


class InputCtx:
    """입력 산출물(raw·text)과 고르기 — precheck·실행·postcheck 가 같은 것을 씀."""

    def __init__(self) -> None:
        self.findings: list[dict[str, str]] = []
        self.raw_dir: Path | None = None
        self.raw_manifest: dict[str, Any] = {}
        self.rows: list[dict[str, Any]] = []
        self.text_docs: dict[str, dict[str, Any]] | None = None
        self.selection: select.Selection | None = None
        self.sampled: select.SampleResult | None = None
        self.selected: list[dict[str, Any]] | None = None

    @classmethod
    def load(
        cls, p: ConvertParams, output_dir: Path, corpus_dir: Path, *, recheck: bool = True
    ) -> InputCtx:
        c = cls()
        f = c.findings
        raw_dir = rawio.resolve_art(output_dir, p.raw.model_dump())
        try:
            m = M.read_manifest(raw_dir)
        except M.ManifestError as e:
            m = None
            f.append(
                finding("inputs.manifest", "input_missing", f"입력 raw manifest 를 읽지 못함: {e}")
            )
        if m is None:
            if not f:
                f.append(
                    finding(
                        "inputs.manifest", "input_missing", f"입력 raw 산출물이 없음: {p.raw.path}"
                    )
                )
            return c
        if m.get("type") != "raw_files" or m.get("content_id") != p.raw.content_id:
            f.append(
                finding(
                    "inputs.manifest",
                    "input_missing",
                    f"입력 raw 의 타입·content_id 가 다름({m.get('type')})",
                )
            )
            return c
        sp = M.sample_input_problem(m, raw_dir, consumer_is_sample=p.sample is not None)
        if sp:
            f.append(finding("inputs.not_sample", "input_is_sample", sp))
        c.raw_dir, c.raw_manifest = raw_dir, m
        rows, probs = rawio.read_records(raw_dir, rawio.INDEX_DIR)
        c.rows = rows
        if recheck:
            probs += rawio.raw_boundary_problems(raw_dir, rows, corpus_dir)
        for pr in probs[:20]:
            f.append(finding("inputs.boundary_recheck", "input_invalid", pr))
        store = (m.get("rights") or {}).get("store", "deny")
        if store not in ("allow", "poc_only"):
            f.append(
                finding(
                    "rights.store_allowed", "rights_store_denied", f"입력 rights.store = {store}"
                )
            )
        for pr in revoked_problems(
            output_dir, [p.raw.content_id] + ([p.text.content_id] if p.text else [])
        ):
            f.append(finding("upstream.revoked", "upstream_revoked", pr))
        if p.text is not None:
            tdir = rawio.resolve_art(output_dir, p.text.model_dump())
            try:
                tm = M.read_manifest(tdir)
            except M.ManifestError:
                tm = None
            if (
                tm is None
                or tm.get("type") != "text_jsonl"
                or tm.get("content_id") != p.text.content_id
            ):
                f.append(
                    finding(
                        "inputs.manifest",
                        "input_missing",
                        f"입력 text 산출물이 없거나 타입·content_id 가 다름: {p.text.path}",
                    )
                )
            elif p.raw.content_id not in {x.get("content_id") for x in tm.get("parents") or []}:
                f.append(
                    finding(
                        "inputs.text_pairing",
                        "input_invalid",
                        "text 산출물의 parents 에 raw 의 content_id 가 없음(같은 원천이 아님)",
                    )
                )
            elif p.sample is not None and p.pilot is not None:  # 층 고르기에만 읽음(§2.1)
                docs, tp = rawio.read_records(tdir, rawio.DOCS_DIR)
                for pr in tp[:5]:
                    f.append(finding("inputs.text_pairing", "input_invalid", pr))
                c.text_docs = {d["id"]: d for d in docs if isinstance(d.get("id"), str)}
        sel = select.select_rows(rows, p.input_select)
        c.selection = sel
        if p.input_select == "ingest_format" and sel.obsolete_rows:
            f.append(
                finding(
                    "inputs.selection",
                    "input_select_obsolete",
                    f"입력에 경로 배정(triage.route·convert)이 적힌 행 {sel.obsolete_rows}개 — input_select = route 로",
                )
            )
        if not sel.selected:
            f.append(
                finding(
                    "inputs.selection",
                    "no_rows_selected",
                    f"input_select = {p.input_select} 로 고른 행 0 (입력 {sel.rows_in}행)",
                )
            )
            return c
        strata = (
            parse_pilot(p.pilot).strata if (p.pilot is not None and p.sample is not None) else None
        )  # type: ignore[union-attr]
        c.sampled = select.sample_rows(sel.selected, p.sample, strata, c.text_docs)
        c.selected = c.sampled.rows
        return c


# ── postcheck ────────────────────────────────────────────────────────────
def _all_nfc(x: Any) -> bool:
    if isinstance(x, str):
        return unicodedata.normalize("NFC", x) == x
    if isinstance(x, dict):
        return all(_all_nfc(k) and _all_nfc(v) for k, v in x.items())
    if isinstance(x, list):
        return all(_all_nfc(v) for v in x)
    return True


def _bad_char(c: str) -> bool:
    o = ord(c)
    return (c not in "\n\t") and (
        o < 0x20 or 0x7F <= o <= 0x9F or o in (0xFFFE, 0xFFFF) or 0xD800 <= o <= 0xDFFF
    )


def _strings(x: Any) -> list[str]:
    if isinstance(x, str):
        return [x]
    if isinstance(x, dict):
        return [s for v in x.values() for s in _strings(v)]
    if isinstance(x, list):
        return [s for v in x for s in _strings(v)]
    return []


def record_problems(r: dict[str, Any]) -> dict[str, list[str]]:
    """레코드 하나의 꼴 검사(record.required_fields·text.nfc·page.*·도구 고유 중 레코드로 끝나는 것)."""
    P: dict[str, list[str]] = {}

    def add(k: str, m: str) -> None:
        P.setdefault(k, []).append(f"{r.get('id')}: {m}")

    req = (
        ("id", str),
        ("source_id", str),
        ("md", str),
        ("page_basis", str),
        ("page_map", list),
        ("pages_excluded", list),
        ("extractor", dict),
        ("quality", dict),
        ("triage", dict),
    )
    for k, t in req:
        if not isinstance(r.get(k), t):
            add("record.required_fields", f"{k} 없음 또는 형 틀림")
    if P:
        return P
    if not r["id"] or not r["source_id"].startswith("raw:") or r["id"] != record_id(r["source_id"]):
        add("record.required_fields", "id ≠ 'md:' + source_id[4:]")
    pt = r.get("pages_total")
    if pt is not None and (type(pt) is not int or pt < 1):
        add("record.required_fields", f"pages_total {pt!r}")
    ex = r["extractor"]
    if not all(
        isinstance(ex.get(k), str) and ex.get(k) for k in ("tool", "engine", "engine_version")
    ):
        add("record.required_fields", "extractor 칸")
    q = r["quality"]
    if type(q.get("body_chars")) is not int or q["body_chars"] < 0:
        add("record.required_fields", "quality.body_chars")
    tri = r["triage"]
    flags, exr = tri.get("flags"), tri.get("exclude_reason", "∅")
    if not isinstance(flags, list) or exr == "∅" or any(f not in FLAG_ENUM for f in flags or []):
        add("record.required_fields", f"triage 칸·flags 닫힌 목록 {flags}")
    elif exr is not None and (exr not in EXCLUDE_ENUM or exr not in flags):
        add("record.required_fields", f"exclude_reason {exr!r} 가 목록 밖이거나 flags 에 없음")
    if r["page_basis"] not in PAGE_BASIS_ENUM:
        add("page.basis_present", f"page_basis {r['page_basis']!r}")
    if ("failure" in r) != (exr in FAIL_REASONS):
        add(
            "record.required_fields",
            "failure ⇔ exclude_reason ∈ {conversion_error, conversion_timeout, encrypted} 어긋남",
        )
    for pp in r.get("page_parts") or []:
        if pp.get("role") not in PART_ROLES or not isinstance(pp.get("text"), str):
            add("record.required_fields", f"page_parts 항목 꼴 {pp}")
    for pm in r["page_map"]:
        for fl in pm.get("flags") or []:
            if fl not in PAGE_FLAGS:
                add("record.required_fields", f"page_map flags {fl}")
    if not _all_nfc(r):
        add("text.nfc", "NFC 가 아닌 문자열이 있음")
    md = r["md"]
    n = len(md)
    marks = list(PAGE_MARK.finditer(md))
    pm = r["page_map"]
    exc = {e.get("page") for e in r["pages_excluded"]}
    if pt is None:
        if marks or pm:
            add("page.markers_match_map", "pages_total null 인데 표식·page_map 이 있음")
    else:
        want = [k for k in range(1, pt + 1) if k not in exc]
        if len(marks) != len(pm) or [e.get("page") for e in pm] != want:
            add(
                "page.markers_match_map",
                f"표식 {len(marks)}·page_map {len(pm)}·쪽 {len(want)} 어긋남",
            )
        else:
            for k, (m, e) in enumerate(zip(marks, pm, strict=True)):
                lab = json.loads(m.group(2)) if m.group(2) else None
                nxt = marks[k + 1].start() if k + 1 < len(marks) else n
                if (
                    int(m.group(1)) != e["page"]
                    or lab != e.get("label")
                    or e["start_char"] != m.end()
                    or e["end_char"] != nxt
                ):
                    add("page.markers_match_map", f"쪽 {e.get('page')} 표식·범위 어긋남")
                    break
            if marks and marks[0].start() != 0:
                add(
                    "page.markers_match_map",
                    "첫 표식 앞에 본문이 있음(쪽 범위가 본문을 다 덮지 않음)",
                )
    if r["page_basis"] == "none" and (marks or pm or pt is not None):
        add("page.markers_match_map", "page_basis none 인데 쪽이 있음")
    prev = 0
    for e in pm:
        s, en = e.get("start_char"), e.get("end_char")
        if not (type(s) is int and type(en) is int and prev <= s <= en <= n):
            add("page.map_offsets_in_range", f"page_map 범위 {s}–{en}")
            break
        prev = en
    for name in ("tables", "figures", "outline"):
        for t in r.get(name) or []:
            s, en = t.get("start_char"), t.get("end_char")
            if not (type(s) is int and type(en) is int and 0 <= s <= en <= n):
                add("page.map_offsets_in_range", f"{name} 범위 {s}–{en}")
    for pp in r.get("page_parts") or []:
        a = pp.get("anchor_char")
        if a is not None and not (type(a) is int and 0 <= a <= n):
            add("page.map_offsets_in_range", f"anchor_char {a}")
    # 도구 고유 — 레코드 안에서 끝나는 것
    if exr in FAIL_REASONS and (md != "" or pm or pt is not None):
        add("hwp2md.exclusion_consistent", "실패 문서인데 본문·쪽이 있음")
    recount = body_chars(md, r.get("tables") or [])
    if recount != q.get("body_chars"):
        add("hwp2md.body_chars_recount", f"body_chars {q.get('body_chars')} ≠ 다시 셈 {recount}")
    tabs = r.get("tables") or []
    if exr not in FAIL_REASONS and len(tabs) != q.get("engine_table_count", len(tabs)):
        add(
            "hwp2md.tables_shape",
            f"최상위 표 {len(tabs)} ≠ engine_table_count {q.get('engine_table_count')}",
        )
    top_open = _top_tables(md, tabs)
    if top_open != len(tabs):
        add("hwp2md.tables_shape", f"본문 최상위 <table> {top_open} ≠ tables {len(tabs)}")
    for t in tabs:
        try:
            sh = shape_of(md[t["start_char"] : t["end_char"]])
        except ValueError as e:
            add("hwp2md.tables_shape", f"표 {t.get('n')}: {e}")
            continue
        for k in ("rows", "cols", "cells", "nested"):
            if sh[k] != t.get(k):
                add("hwp2md.tables_shape", f"표 {t.get('n')}: {k} {t.get(k)} ≠ 다시 읽음 {sh[k]}")
        if t.get("merged_cells") is not None and sh["merged_cells"] != t["merged_cells"]:
            add(
                "hwp2md.tables_shape",
                f"표 {t.get('n')}: merged_cells {t['merged_cells']} ≠ {sh['merged_cells']}",
            )
        if pm and not any(
            e["start_char"] <= t["start_char"] and t["end_char"] <= e["end_char"] for e in pm
        ):
            add("hwp2md.tables_shape", f"표 {t.get('n')} 가 한 쪽 범위 안에 있지 않음")
    figs = list(FIG_MARK.finditer(md))
    fl = r.get("figures") or []
    if len(figs) != len(fl) or (
        exr not in FAIL_REASONS and len(fl) != q.get("engine_image_count", len(fl))
    ):
        add(
            "hwp2md.figures_shape",
            f"자리 표시 {len(figs)}·figures {len(fl)}·engine_image_count {q.get('engine_image_count')}",
        )
    elif [int(m.group(1)) for m in figs] != list(range(1, len(figs) + 1)) or any(
        m.start() != f.get("start_char") or m.end() != f.get("end_char")
        for m, f in zip(figs, fl, strict=True)
    ):
        add("hwp2md.figures_shape", "그림 번호가 1부터 빈틈없지 않거나 자리가 다름")
    pages = {e["page"] for e in pm}
    for pp in r.get("page_parts") or []:
        pg = pp.get("page")
        if (r["page_basis"] == "none" and pg is not None) or (pg is not None and pg not in pages):
            add("hwp2md.page_parts_shape", f"page_parts page {pg}")
        if ("anchor_char" in pp) and pp.get("role") not in ("footnote", "endnote"):
            add("hwp2md.page_parts_shape", "anchor_char 는 각주·미주에만")
    for s in _strings({k: v for k, v in r.items() if k not in ("id", "source_id")}):
        if any(_bad_char(c) for c in s):
            add("hwp2md.control_chars", "제어문자가 있음")
            break
    return P


def _top_tables(md: str, tabs: list[dict[str, Any]]) -> int:
    """본문의 최상위 `<table`(대소문자 무관) 수 — 표 범위 밖의 것도 셈(원천 글자는 표 밖에서 `&lt;table` 로 바뀌므로 0 이어야 함,
    D2-0187 ②). 표 범위 안쪽(중첩)은 세지 않음."""
    n = 0
    spans = sorted((t["start_char"], t["end_char"]) for t in tabs)
    for m in re.finditer(r"(?i)<table", md):
        if not any(a < m.start() < b for a, b in spans):
            n += 1
    return n


def dispatch_problems(r: dict[str, Any], row: dict[str, Any] | None) -> list[str]:
    if row is None:
        return [f"{r.get('id')}: source_id 가 입력 raw_files 에 없음"]
    fmt = row["format"]
    ex = r["extractor"]
    want_basis = PAGE_BASIS.get(fmt)
    flags = r["triage"]["flags"]
    probs = []
    if (
        ex.get("engine") != ENGINE_OF.get(fmt)
        or ex.get("engine_version") != engine_version(fmt)
        or ex.get("tool") != TOOL
    ):
        probs.append(f"{r['id']}: extractor {ex} ≠ 형식 {fmt} 의 엔진")
    if (
        r["triage"]["exclude_reason"] in FAIL_REASONS
    ):  # 실패 문서는 형식과 무관하게 page_basis none(D2-0193 ③)
        if r["page_basis"] != "none":
            probs.append(f"{r['id']}: 실패 문서인데 page_basis {r['page_basis']}(none 이어야 함)")
    elif "pages_unmapped" in flags:
        if fmt not in RHWP_FORMATS or r["page_basis"] != "none":
            probs.append(f"{r['id']}: pages_unmapped 는 rhwp 문서·page_basis none 에만")
    elif r["page_basis"] != want_basis:
        probs.append(f"{r['id']}: page_basis {r['page_basis']} ≠ {want_basis}")
    return probs


def exclusion_problems(r: dict[str, Any], near_empty: int) -> list[str]:
    exr = r["triage"]["exclude_reason"]
    bc = r["quality"].get("body_chars", 0)
    if exr in FAIL_REASONS:
        return [] if "failure" in r else [f"{r['id']}: 실패인데 failure 없음"]
    if exr == "near_empty" and not bc < near_empty:
        return [f"{r['id']}: near_empty 인데 body_chars {bc} ≥ {near_empty}"]
    if exr is None and bc < near_empty:
        return [f"{r['id']}: 표시 없음인데 body_chars {bc} < {near_empty}"]
    return []


def postcheck_records(
    records: list[dict[str, Any]],
    *,
    params: ConvertParams,
    ctx: InputCtx | None,
    measures: dict[str, Any] | None,
) -> dict[str, list[str]]:
    P: dict[str, list[str]] = {}

    def add(k: str, ms: list[str]) -> None:
        if ms:
            P.setdefault(k, []).extend(ms)

    ids = [r.get("id") for r in records]
    if len(set(ids)) != len(ids):
        add("record.id_unique", ["id 가 겹침"])
    if ids != sorted(ids, key=lambda x: str(x)):
        add("record.order_by_id", ["문서 순서가 id 오름차순이 아님"])
    by_id = {r["id"]: r for r in (ctx.rows if ctx else [])}
    for r in records:
        for k, ms in record_problems(r).items():
            add(k, ms[:3])
        if (
            isinstance(r.get("triage"), dict)
            and isinstance(r.get("extractor"), dict)
            and isinstance(r.get("quality"), dict)
        ):
            add("hwp2md.engine_dispatch", dispatch_problems(r, by_id.get(r.get("source_id"))))
            add("hwp2md.exclusion_consistent", exclusion_problems(r, params.near_empty_chars))
    if ctx is not None and ctx.selected is not None:
        want = {r["id"] for r in ctx.selected}
        got = {r.get("source_id") for r in records}
        if want != got:
            add(
                "hwp2md.selection_recheck",
                [
                    f"고른 행 {len(want)} ≠ 레코드 source_id {len(got)} (빠짐 {len(want - got)}·남음 {len(got - want)})"
                ],
            )
    elif ctx is not None:
        add("hwp2md.selection_recheck", ["입력 고르기를 다시 하지 못함"])
    if measures is not None:
        add("hwp2md.ledger_closure", ledger_problems(records, measures))
    return P


def ledger_problems(records: list[dict[str, Any]], measures: dict[str, Any]) -> list[str]:
    L = measures.get("hwp2md.ledger")
    sel = measures.get("hwp2md.selection")
    erc = measures.get("hwp2md.exclude_reason_counts")
    if not isinstance(L, dict) or not isinstance(sel, dict) or not isinstance(erc, dict):
        return ["hwp2md.ledger·selection·exclude_reason_counts 가 없음"]
    probs = []
    notsel = sum((L.get("rows_not_selected") or {}).values())
    if L["rows_in"] != notsel + L["rows_sampled_out"] + L["rows_selected"]:
        probs.append("① rows_in ≠ Σ rows_not_selected + rows_sampled_out + rows_selected")
    if L["rows_selected"] != L["documents_emitted"]:
        probs.append("② rows_selected ≠ documents_emitted")
    if L["documents_emitted"] != L["documents_ok"] + sum(
        (L.get("documents_excluded") or {}).values()
    ):
        probs.append("③ documents_emitted ≠ documents_ok + Σ documents_excluded")
    if (
        L["documents_emitted"] != len(records)
        or sel.get("rows_in") != L["rows_in"]
        or sel.get("not_selected") != L.get("rows_not_selected")
        or {k: v for k, v in (L.get("documents_excluded") or {}).items() if v}
        != {k: v for k, v in erc.items() if v}
        or L["documents_ok"] != sum(1 for r in records if r["triage"]["exclude_reason"] is None)
    ):
        probs.append("④ 장부 칸 ≠ selection·exclude_reason_counts·실제 레코드 수")
    return probs


#: 절대경로 검사에서 빼는 파일 — spine 규약상 실행 문맥에는 절대경로가 들어감(write_run_context 의 paths·argv).
NO_ABS_EXEMPT = ("logs/run_context.json", "manifest.json")  # §8(판 1, 되돌림 2회차 D2-0182)


def no_abs_problems(artifact_dir: Path, roots: list[str]) -> list[str]:
    """§8(D2-0187 ③): 실제 루트 문자열은 산출물 전부(본문 포함)에, `/DATA/` 바늘은 본문 밖 값(failure.detail·resolved_config·
    measures·logs)에만 — 본문 원천 글자에 그 글자열이 있을 수 있어서. 제외: NO_ABS_EXEMPT."""
    probs = []
    roots = [r for r in roots if r]
    for p in sorted(artifact_dir.rglob("*")):
        rel = p.relative_to(artifact_dir).as_posix()
        if not p.is_file() or rel in NO_ABS_EXEMPT:
            continue
        if rel.startswith(rawio.DOCS_DIR + "/"):
            recs, _ = (
                rawio.read_records(artifact_dir, rawio.DOCS_DIR)
                if rel.endswith("000000.jsonl.zst")
                else ([], [])
            )
            if not rel.endswith("000000.jsonl.zst"):
                continue  # 샤드 전부를 첫 샤드에서 한 번에 읽음
            for r in recs:
                blob = json.dumps(r, ensure_ascii=False)
                hit = next((x for x in roots if x in blob), None)
                det = (r.get("failure") or {}).get("detail", "")
                if hit or "/DATA/" in det:
                    probs.append(
                        f"{rawio.DOCS_DIR}/ 문서 {r.get('id')}: 절대경로 {(hit or '/DATA/')!r} 가 들어 있음"
                    )
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for nd in [*roots, "/DATA/"]:
            if nd in txt:
                probs.append(f"{rel}: 절대경로 {nd!r} 가 들어 있음")
                break
    return probs


def postcheck(
    artifact_dir: str | Path,
    *,
    output_dir: Path | None = None,
    corpus_dir: Path | None = None,
    roots: list[str] | None = None,
    measure_names: list[str] | None = None,
) -> dict[str, list[str]]:
    """산출물 단독 재검사(개발 명령 postcheck · 도구 안 실행 끝). 입력 raw 는 output_dir 아래에서 parents 로 찾음."""
    from .errors import MEASURE_NAMES  # noqa: PLC0415

    d = Path(artifact_dir)
    P: dict[str, list[str]] = {}
    for k, ms in (
        ("layout.documents_shards", rawio.layout_problems(d, rawio.DOCS_DIR, allow_empty=True)),
    ):
        if ms:
            P[k] = ms
    records, jp = rawio.read_records(d, rawio.DOCS_DIR)
    if jp:
        P["jsonl.parse_utf8"] = jp
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        params = ConvertParams.model_validate(body["params"])
        if body.get("contract_version") != CONTRACT_VERSION:
            P.setdefault("artifact.resolved_config", []).append("contract_version 다름")
    except (OSError, M.ManifestError, ValidationError, KeyError, ValueError) as e:
        P.setdefault("artifact.resolved_config", []).append(f"resolved_config 를 읽지 못함: {e}")
        return P
    mp = d / M.MEASURES_NAME
    measures = None
    try:
        measures = json.loads(mp.read_text(encoding="utf-8"))
        miss = sorted(set(measure_names or MEASURE_NAMES) - set(measures))
        extra = sorted(set(measures) - set(measure_names or MEASURE_NAMES))
        if miss or extra:
            P.setdefault("artifact.measures_present", []).append(f"없음 {miss}·남음 {extra}")
    except (OSError, ValueError) as e:
        P.setdefault("artifact.measures_present", []).append(f"measures.json: {e}")
    ctx = None
    out = output_dir or d.parents[2]
    if corpus_dir is not None:
        ctx = InputCtx.load(params, out, corpus_dir, recheck=False)
        if ctx.raw_dir is None:
            P.setdefault("hwp2md.selection_recheck", []).append("입력 raw 산출물을 찾지 못함")
            ctx = None
    else:
        P.setdefault("hwp2md.selection_recheck", []).append(
            "corpus_dir 를 모름 — 고르기를 다시 하지 못함"
        )
    for k, ms in postcheck_records(records, params=params, ctx=ctx, measures=measures).items():
        P.setdefault(k, []).extend(ms)
    nab = no_abs_problems(d, roots or [])
    if nab:
        P["hwp2md.no_absolute_paths"] = nab
    listed = M.read_manifest(d)
    if listed is not None:
        names = {f["path"] for f in listed.get("files", [])}
        have = {x for x, _ in M.content_files(d)}
        if names != have:
            P.setdefault("artifact.files_listed", []).append("manifest.files ≠ 디렉터리 내용")
    return P
