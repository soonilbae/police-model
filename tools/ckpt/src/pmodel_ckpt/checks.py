# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""ckpt 시작 전·종료 검사(docs/tools/ckpt.md §5, 공통 §A5, D2-0048).

- `precheck(raw_params, out)` — 시작 전 전수 조사. 실패를 한 번에 모아 돌려준다(엔진이 없어도 import·호출된다).
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋). 통과해야 manifest 를 쓴다.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import tokline as TL
from ._vendor import keyindex
from ._vendor import manifest as M
from .params import IMPLEMENTED, ImportParams
from .runtime import (
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    machine_roots,
    safetensors_header,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
COMMAND = "import"
ENGINE = "hf"
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
MEASURES = (
    "ckpt.params",
    "ckpt.vocab_size",
    "ckpt.embedding_share",
    "ckpt.tokenizer_line",
    "ckpt.wall_seconds",
    "ckpt.peak_rss_mb",
)
CACHE_IGNORE = ("log_level",)
#: 없어진·바뀐 키(spine outdated.toml 규칙의 도구 쪽 사본). 판 1 은 비어 있음 — 모르는 키는 schema(extra=forbid)가 막음.
OUTDATED: dict[str, str] = {}
CHECKPOINT_FILES = ("model/config.json", "tokenizer-audit.json", "checkpoint.json")
CHECKPOINT_KEYS = (
    "format",
    "arch",
    "model_family",
    "params",
    "dtype",
    "init",
    "tokenizer_line",
    "step",
    "tokens_seen",
)
INIT_MODES = ("random", "pretrained", "continued")


@dataclass
class Plan:
    """precheck 결과 — 실행이 이어 쓰는 값."""

    params: ImportParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    cache_files: dict[str, Path] = field(default_factory=dict)  # 파일 이름 → HF 캐시 경로
    engine_versions: dict[str, str] = field(default_factory=dict)
    audit: dict[str, Any] | None = None
    keys: dict[str, str] = field(default_factory=dict)
    hits: dict[str, Path] = field(default_factory=dict)

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


def params_for_identity(p: ImportParams, role: str = "checkpoint") -> dict[str, Any]:
    """정체성에 드는 파라미터. tokenizer 산출물은 토크나이저 자리(model.tokenizer)만 — 구조·시드가 바뀌어도
    토크나이저 산출물은 같아야 하므로(docs/tools/ckpt.md CK-02 「init_seed 를 바꾸면 checkpoint 만 달라짐」)."""
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    if role == "tokenizer":
        return {"model": {"tokenizer": d["model"]["tokenizer"]}}
    return d


def resolved_body(p: ImportParams, role: str, parents_in_run: dict[str, str]) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": params_for_identity(p, role),
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": dict(parents_in_run),
    }


def derivation_key(
    p: ImportParams,
    role: str,
    *,
    parents_in_run: dict[str, str],
    line: str,
    engine_versions: dict[str, str],
) -> str:
    body = resolved_body(p, role, parents_in_run)
    return M.derivation_key(
        parents=[{"role": r, "content_id": c} for r, c in parents_in_run.items()],
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=ENGINE,
        engine_versions=engine_versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], REPO_ROOT),
        image_digest=None,
        tokenizer_line=line,
        chat_line=None,
        seed=None,
    )


def _cache_lookup(repo: str, revision: str, name: str) -> Path | None:
    from huggingface_hub import try_to_load_from_cache  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    got = try_to_load_from_cache(repo, name, revision=revision)
    return Path(got) if isinstance(got, str) and Path(got).is_file() else None


def precheck(raw_params: dict[str, Any], out: Path, *, names: dict[str, str] | None = None) -> Plan:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존(이 모듈 import 를 싸게)

    plan = Plan()
    # params.outdated
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    # params.schema
    try:
        p = ImportParams.model_validate(raw_params)
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    if p.model.tokenizer.revision is None:
        plan.fail(
            "params.schema",
            "param_invalid",
            "model.tokenizer.revision 이 null 입니다 — revision 을 고정합니다(이 기계 HF 캐시의 refs/main 값)",
        )
    if p.model.dims.hidden % p.model.dims.heads or p.model.dims.heads % p.model.dims.kv_heads:
        plan.fail(
            "params.schema",
            "param_invalid",
            "model.dims: hidden 은 heads 로, heads 는 kv_heads 로 나눠떨어져야 합니다(head_dim = hidden ÷ heads)",
        )
    # params.implemented
    if p.model.kind not in IMPLEMENTED["kind"]:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"model.kind = {p.model.kind!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(IMPLEMENTED['kind'])})",
        )
    if p.model.arch not in IMPLEMENTED["arch"]:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"model.arch = {p.model.arch!r} 는 이 판에 등록된 구조가 아닙니다(등록: {', '.join(IMPLEMENTED['arch'])})",
        )
    # env.engine_present
    plan.engine_versions, eprobs = engine_status(ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
        return plan
    # env.offline
    from huggingface_hub import constants  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    if not constants.HF_HUB_OFFLINE:
        plan.fail(
            "env.offline",
            "engine_missing",
            "HF 오프라인이 꺼져 있습니다 — `python -m pmodel_ckpt` 로 띄우면 도구가 HF_HUB_OFFLINE=1 을 import 전에 넣습니다",
        )
    # env.tokenizer_files
    tk = p.model.tokenizer
    if tk.revision is not None:
        for name in TL.REQUIRED_FILES + TL.OPTIONAL_FILES:
            got = _cache_lookup(tk.repo, tk.revision, name)
            if got is not None:
                plan.cache_files[name] = got
            elif name in TL.REQUIRED_FILES:
                plan.fail(
                    "env.tokenizer_files",
                    "model_files_missing",
                    f"HF 캐시에 {tk.repo}@{tk.revision[:12]} 의 {name} 이 없습니다",
                )
    # output.dir_writable
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )
    if plan.failures:
        return plan
    # output.by_key — tokenizer 의 line·키를 미리 계산해 재사용할 완성본을 찾는다
    try:
        plan.audit = TL.build_audit(
            plan.cache_files,
            repo=tk.repo,
            revision=str(tk.revision),
            doc_sep_token=tk.doc_sep_token,
        )
    except (OSError, ValueError, KeyError) as e:
        plan.fail(
            "env.tokenizer_files", "model_files_missing", f"토크나이저 파일을 읽지 못했습니다 — {e}"
        )
        return plan
    if plan.audit["doc_sep_id"] is None:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"model.tokenizer.doc_sep_token = {tk.doc_sep_token!r} 이 이 토크나이저 어휘에 없습니다"
            "(Qwen 계열은 <|endoftext|> — config base_model.models.<이름>.tokenizer.doc_sep_token)",
        )
        return plan
    if plan.audit["eos_id"] is None:
        plan.fail(
            "env.tokenizer_files",
            "model_files_missing",
            "tokenizer_config.json 의 eos_token 을 어휘에서 찾지 못했습니다",
        )
        return plan
    line = plan.audit["line"]
    names = names or {}
    plan.keys["tokenizer"] = derivation_key(
        p, "tokenizer", parents_in_run={}, line=line, engine_versions=plan.engine_versions
    )
    hit = _reusable(plan, Path(out), "tokenizer", names.get("tokenizer"))
    if hit is not None:
        tok_cid = M.read_manifest(hit)["content_id"]
        plan.keys["checkpoint"] = derivation_key(
            p,
            "checkpoint",
            parents_in_run={"tokenizer": tok_cid},
            line=line,
            engine_versions=plan.engine_versions,
        )
        _reusable(plan, Path(out), "checkpoint", names.get("checkpoint"))
    return plan


def _reusable(plan: Plan, out: Path, role: str, name: str | None) -> Path | None:
    if not name:
        return None
    hit, why = keyindex.lookup(out, plan.keys[role], tool=TOOL, name=name)
    if hit is None:
        return None
    probs = M.verify_dir(hit)
    if probs:
        plan.fail(
            "output.by_key",
            "artifact_check_failed",
            f"재사용하려던 {role} 완성본 {hit.relative_to(out)} 이 manifest 와 다릅니다: {probs[0]}",
        )
        return None
    plan.hits[role] = hit
    plan.notes.append(
        f"{role}: 같은 derivation_key 의 완성본을 재사용({why}) — {hit.relative_to(out)}"
    )
    return hit


# ══════════════════════════ 종료 검사 ══════════════════════════


def _read_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def tokenizer_problems(art: Path, *, manifest_line: str | None) -> list[str]:
    """types tokenizer_line checks(+ 도구 검사 license·절대경로는 postcheck 에서)."""
    probs: list[str] = []
    tok = art / "tokenizer"
    try:
        audit = _read_json(art / "tokenizer-audit.json")
    except (OSError, ValueError) as e:
        return [f"tokenizer.audit_shape: tokenizer-audit.json 을 읽지 못함 — {e}"]
    # tokenizer.files_present
    files = ((audit.get("source") or {}).get("files")) or {}
    have = sorted(p.name for p in tok.iterdir()) if tok.is_dir() else []
    for name in TL.REQUIRED_FILES:
        if name not in have:
            probs.append(f"tokenizer.files_present: tokenizer/{name} 없음")
    if sorted(files) != have:
        probs.append(
            f"tokenizer.files_present: tokenizer/ 파일 {have} ≠ audit source.files {sorted(files)}"
        )
    for name in sorted(set(files) & set(have)):
        if M.file_sha256(tok / name) != files[name]:
            probs.append(f"tokenizer.files_present: tokenizer/{name} 의 sha256 이 audit 과 다름")
    # tokenizer.audit_shape
    missing = [k for k in TL.AUDIT_KEYS if k not in audit]
    if missing:
        probs.append(f"tokenizer.audit_shape: 키 없음 {missing}")
    pr = audit.get("probes")
    if not (
        isinstance(pr, list)
        and pr
        and all(isinstance(x, dict) and set(x) == {"text", "ids_sha256"} for x in pr)
    ):
        probs.append(
            "tokenizer.audit_shape: probes 가 [{text, ids_sha256}] 꼴의 비지 않은 목록이 아님"
        )
    elif [x["text"] for x in pr] != list(TL.PROBES_V1):
        probs.append("tokenizer.audit_shape: probe 문자열이 생산자 상수 PROBES_V1 과 다름")
    if not all(isinstance(audit.get(k), int) for k in ("eos_id", "doc_sep_id", "vocab_size")):
        probs.append("tokenizer.audit_shape: eos_id·doc_sep_id·vocab_size 가 정수가 아님")
    if probs:
        return probs
    # tokenizer.line_recomputes
    try:
        probs += TL.recompute_problems(tok, audit, manifest_line)
    except ImportError as e:
        probs.append(f"tokenizer.line_recomputes: tokenizers 가 없어 다시 계산하지 못함 — {e}")
    return probs


def checkpoint_problems(art: Path, *, manifest_line: str | None, native: bool = False) -> list[str]:
    """types checkpoint_hf(·checkpoint_native) checks ∪ requires — 생산자 postcheck 와 소비자 precheck 가 같이 쓴다."""
    probs: list[str] = []
    for rel in CHECKPOINT_FILES:
        if not (art / rel).is_file():
            probs.append(f"checkpoint.files_present: {rel} 없음")
    weights = sorted((art / "model").glob("*.safetensors"))
    if not weights:
        probs.append("checkpoint.files_present: model/*.safetensors 없음")
    tok = art / "tokenizer"
    if not all((tok / n).is_file() for n in TL.REQUIRED_FILES):
        probs.append(
            "checkpoint.files_present: tokenizer/ 의 필수 파일(tokenizer.json·tokenizer_config.json) 없음"
        )
    if probs:
        return probs
    try:
        from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

        want = hf.expected_shapes(art / "model")
        got: dict[str, list[int]] = {}
        for w in weights:
            got.update(
                {k: v["shape"] for k, v in safetensors_header(w).items() if k != "__metadata__"}
            )
        if set(want) != set(got):
            probs.append(
                f"checkpoint.files_present: 가중치 이름이 config 와 다름 — 빠짐 {sorted(set(want) - set(got))[:3]}, "
                f"남음 {sorted(set(got) - set(want))[:3]}"
            )
        bad = [k for k in sorted(set(want) & set(got)) if want[k] != got[k]]
        if bad:
            probs.append(f"checkpoint.files_present: 모양이 config 와 다른 가중치 {bad[:3]}")
    except ImportError as e:
        probs.append(
            f"checkpoint.files_present: 엔진이 없어 가중치 이름·모양을 대조하지 못함 — {e}"
        )
    try:
        meta = _read_json(art / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [*probs, f"checkpoint.meta_shape: checkpoint.json 을 읽지 못함 — {e}"]
    missing = [k for k in CHECKPOINT_KEYS if k not in meta]
    if missing:
        probs.append(f"checkpoint.meta_shape: 키 없음 {missing}")
    if meta.get("format") != "hf":
        probs.append(f"checkpoint.meta_shape: format = {meta.get('format')!r} (판 1 은 hf)")
    init = meta.get("init")
    if not (isinstance(init, dict) and init.get("mode") in INIT_MODES):
        probs.append(f"checkpoint.meta_shape: init.mode 가 {INIT_MODES} 가 아님: {init!r}")
    for k in ("step", "tokens_seen", "params"):
        v = meta.get(k)
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            probs.append(f"checkpoint.meta_shape: {k} 가 0 이상 정수가 아님: {v!r}")
    # checkpoint.tokenizer_line_matches
    try:
        audit_line = _read_json(art / "tokenizer-audit.json").get("line")
    except (OSError, ValueError):
        audit_line = None
    lines = {
        "checkpoint.json": meta.get("tokenizer_line"),
        "tokenizer-audit.json": audit_line,
        "manifest": manifest_line,
    }
    if len(set(lines.values())) != 1 or None in lines.values():
        probs.append(f"checkpoint.tokenizer_line_matches: 세 값이 같지 않음 {lines}")
    return probs


def postcheck(
    art: Path,
    role: str | None = None,
    *,
    manifest_line: str | None = None,
    params: ImportParams | None = None,
) -> list[str]:
    """산출물 하나의 종료 검사. 단독 재검사(dev 명령 postcheck)는 role·params·line 을 manifest·resolved_config 에서 읽는다."""
    art = Path(art)
    m = M.read_manifest(art)
    if role is None or params is None or manifest_line is None:
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        role = role or body["role"]
        if role == "checkpoint":
            params = params or ImportParams.model_validate(body["params"])
        manifest_line = manifest_line or m.get("tokenizer_line")
    roots = machine_roots(os.environ.get("HF_HOME"))
    if role == "tokenizer":
        probs = tokenizer_problems(art, manifest_line=manifest_line)
        lic = art / "tokenizer" / "LICENSE"
        if not (lic.is_file() and lic.stat().st_size > 0):
            probs.append(
                "ckpt.license_present: tokenizer/LICENSE 가 없거나 비었음(Apache-2.0 고지 의무 — 공통 §A9)"
            )
    elif role == "checkpoint":
        probs = checkpoint_problems(art, manifest_line=manifest_line)
        if not probs:
            probs += reinit_problems(art, params)
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, roots, check="ckpt.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs


def reinit_problems(art: Path, params: ImportParams) -> list[str]:
    """ckpt.reinit_matches — 같은 시드로 다시 만든 가중치(bf16)의 digest = 저장한 가중치의 digest(작은 모델이라 전수)."""
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    audit = _read_json(art / "tokenizer-audit.json")
    want = hf.reinit_digest(
        params.model.arch,
        params.model.dims,
        vocab_size=audit["vocab_size"],
        eos_id=audit["eos_id"],
        seed=params.model.init_seed,
    )
    got = hf.tensor_digest(hf.saved_state(art / "model"))
    return (
        []
        if want == got
        else [f"ckpt.reinit_matches: 같은 시드로 다시 만든 가중치 {want[:12]} ≠ 저장본 {got[:12]}"]
    )
