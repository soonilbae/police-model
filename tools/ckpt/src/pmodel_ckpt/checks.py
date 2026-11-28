# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""ckpt 시작 전·종료 검사(docs/tools/ckpt.md §5·§13, 공통 §A5, D2-0048).

- `precheck(raw_params, out, command=…)` — 명령마다 시작 전 전수 조사. 실패를 한 번에 모아 돌려준다(엔진이 없어도 import·호출된다).
  **네트워크를 쓰지 않는다**(fetch 의 precheck 도).
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋). 통과해야 manifest 를 쓴다.
  반입·영수증·관문의 재셈은 산출 쪽 모듈(engines/hf.py·hubfetch.py·gate.py)을 부르지 않고 `verify.py`·`engines/verify_hf.py` 가 따로 한다(v1 L10).
"""

from __future__ import annotations

import datetime
import json
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, adapters, hubfetch, stfile
from . import tokline as TL
from . import verify as VF
from ._vendor import keyindex
from ._vendor import manifest as M
from .params import IMPLEMENTED_OPTIMIZER_SAVING, ArtRef, CkptParams, ModelEntry
from .runtime import (
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    machine_roots,
    read_input,
    revoked_problems,
    safetensors_header,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
COMMANDS = ("fetch", "import", "gate")
ENGINE = "hf"
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
FETCH_DISTS = ("huggingface-hub",)
IMPORT_MEASURES = (
    "ckpt.params",
    "ckpt.vocab_size",
    "ckpt.embedding_share",
    "ckpt.tokenizer_line",
    "ckpt.wall_seconds",
    "ckpt.peak_rss_mb",
    "ckpt.params_total",
    "ckpt.params_text",
    "ckpt.params_dropped",
    "ckpt.max_ref_diff",
    "ckpt.reload_exact",
    "ckpt.nll_ratio",
    "ckpt.load_missing_keys",
    "ckpt.load_unexpected_keys",
)
FETCH_MEASURES = (
    "ckpt.fetch_files",
    "ckpt.fetch_bytes",
    "ckpt.fetch_downloaded_bytes",
    "ckpt.fetch_weight_bytes",
    "ckpt.fetch_custom_code",
    "ckpt.wall_seconds",
    "ckpt.peak_rss_mb",
)
GATE_MEASURES = (
    "ckpt.gate_pass",
    "ckpt.train_state_gb",
    "ckpt.train_capacity_gb",
    "ckpt.license_allowed",
    "ckpt.license_card_matches",
    "ckpt.wall_seconds",
    "ckpt.peak_rss_mb",
)
MEASURES = tuple(dict.fromkeys(IMPORT_MEASURES + FETCH_MEASURES + GATE_MEASURES))
MEASURES_BY_ROLE = {
    "tokenizer": IMPORT_MEASURES,
    "checkpoint": IMPORT_MEASURES,
    "receipt": FETCH_MEASURES,
    "gate": GATE_MEASURES,
}
ROLE_COMMAND = {"tokenizer": "import", "checkpoint": "import", "receipt": "fetch", "gate": "gate"}
CACHE_IGNORE = ("log_level",)
#: 없어진·바뀐 키(spine outdated.toml 규칙의 도구 쪽 사본). 모르는 키는 schema(extra=forbid)가 막음.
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
DECLARATION_KEYS = ("arch", "chat_template", "thinking", "released", "license")
CHAT_TEMPLATES = ("from_tokenizer", "none")
THINKING_DEFAULTS = ("on", "off", "none")
THINKING_METHODS = ("template_kwarg", "system_prompt", "none")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: 등록부 항목이 이 용도에서 반드시 적어야 하는 항목(config base_model.models 머리 주석의 표)
NEED_BY_USE = {
    "candidate": (
        "repo",
        "revision",
        "family",
        "arch",
        "chat_template",
        "thinking",
        "released",
        "license",
    ),
    "baseline": ("repo", "revision", "chat_template", "thinking", "released"),
}
NEED_BY_USE["primary"] = NEED_BY_USE["candidate"]
#: 사전학습 문서 끝 표지 칸(D2-0189 ⑩) — 학습에 쓰는 용도(후보·주 모델)에서 필수(기준점은 kind 와 상관없이 아님 — D2-0407)(아래 `needs_doc_sep`)
DOC_SEP_KEY = "tokenizer.doc_sep_token"

RECOVERY_DECLARATION = (
    "config base_model.models.<이름> 에 적습니다 — 항목마다 확인할 곳은 그 절 머리 주석에 있습니다"
)


@dataclass
class Plan:
    """precheck 결과 — 실행이 이어 쓰는 값."""

    command: str = "import"
    params: CkptParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    cache_files: dict[str, Path] = field(
        default_factory=dict
    )  # 토크나이저 파일 이름 → 경로(HF 캐시·스냅숏)
    engine_versions: dict[str, str] = field(default_factory=dict)
    audit: dict[str, Any] | None = None
    keys: dict[str, str] = field(default_factory=dict)
    hits: dict[str, Path] = field(default_factory=dict)
    # 가중치를 들이는 kind(base·instruct) 와 gate 가 쓰는 것
    receipt: dict[str, Any] | None = None  # receipt.json 본문
    receipt_cid: str | None = None
    receipt_dir: Path | None = None
    snapshot: Path | None = None
    adapter: adapters.Adapter | None = None
    tensors: dict[str, stfile.TensorRef] | None = None
    part: stfile.Partition | None = None
    doc_sep_token: str | None = None
    doc_sep_from: str = "param"
    imported_dir: Path | None = None
    imported_cid: str | None = None
    imported_meta: dict[str, Any] | None = None
    #: 입력 산출물 참조 → 도구 쪽 검사에서 쓰는 출력 루트
    root: Path | None = None
    params_total: int = 0
    memory_need_bytes: int = 0
    memory_available_bytes: int | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))

    @property
    def pretrained(self) -> bool:
        return self.params is not None and self.params.model.kind != "random_init"


# ══════════════════════════ 정체성(resolved_config 본문)·키 ══════════════════════════


def _ref_dump(r: ArtRef | None) -> dict[str, str] | None:
    return None if r is None else {"ref": r.ref, "content_id": r.content_id, "path": r.path}


def params_for_identity(p: CkptParams, role: str = "checkpoint") -> dict[str, Any]:
    """정체성에 드는 파라미터(CACHE_IGNORE·`name`·`use` 는 뺌 — 이름은 산출물 이름이 가지고, 용도가 바뀌어도 같은 반입 내용은 재사용).

    - tokenizer(무작위 초기화): 토크나이저 자리(model.tokenizer)만 — 구조·시드가 바뀌어도 같아야 함(CK-02).
    - tokenizer(가중치를 들임): 같은 revision 의 영수증 + 문서 구분 토큰.
    - receipt(fetch): repo·revision 만 — 영수증 내용은 그것의 함수.
    - gate: 이름·용도·입력 참조·장비 값·허용 목록(⑤⑥ 의 입력 전부).
    """
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    m = d["model"]
    m.pop("name", None)
    m.pop("use", None)
    if role == "receipt":
        return {"model": {"repo": m["repo"], "revision": m["revision"]}}
    if role == "gate":
        return {
            "model": {"name": p.model.name, "use": p.model.use},
            "imported_checkpoint": _ref_dump(p.imported_checkpoint),
            "approved_receipt": _ref_dump(p.approved_receipt),
            "gpus": p.gpus,
            "gpu_memory_gb": p.gpu_memory_gb,
            "headroom_share": p.headroom_share,
            "optimizer_memory_saving": p.optimizer_memory_saving,
            "allowed_licenses": list(p.allowed_licenses or []),
        }
    pre = p.model.kind != "random_init"
    if role == "tokenizer":
        if pre:
            return {
                "model": {
                    "tokenizer": {"doc_sep_token": (m.get("tokenizer") or {}).get("doc_sep_token")}
                },
                "approved_receipt": _ref_dump(p.approved_receipt),
            }
        return {"model": {"tokenizer": m["tokenizer"]}}
    out: dict[str, Any] = {"model": m}
    if pre:
        out["approved_receipt"] = _ref_dump(p.approved_receipt)
    return out


def resolved_body(p: CkptParams, role: str, parents_in_run: dict[str, str]) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": ROLE_COMMAND[role],
        "contract_version": CONTRACT_VERSION,
        "params": params_for_identity(p, role),
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": dict(parents_in_run),
    }


def derivation_key(
    p: CkptParams,
    role: str,
    *,
    parents_in_run: dict[str, str],
    line: str | None,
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


# ══════════════════════════ 시작 전 검사 ══════════════════════════


def _cache_lookup(repo: str, revision: str, name: str) -> Path | None:
    from huggingface_hub import try_to_load_from_cache  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    got = try_to_load_from_cache(repo, name, revision=revision)
    return Path(got) if isinstance(got, str) and Path(got).is_file() else None


def needs_doc_sep(m: ModelEntry, use: str | None) -> bool:
    """문서 구분 토큰(사전학습 문서 끝 표지)을 등록부가 반드시 적어야 하는가.

    가중치를 들이는 항목 중 사전학습에 쓰일 수 있는 것 — 용도가 학습 후보·주 모델(용도 없음 = 후보로 봄).
    **기준점(baseline)은 kind 와 상관없이 제외**(조율자 결정 D2-0407 — kind = base 인 기준점도 학습·사전학습 문서 묶기에 쓰이지 않음) —
    eos 로 대신한 사실은 audit `doc_sep_from` 에 남김(docs/tools/ckpt.md §3 ② · §14.2 7). 무작위 초기화는 `_precheck_random` 이 따로 필수로 봄.
    """
    if m.kind == "random_init":
        return False
    return (use or "candidate") in ("candidate", "primary")


def declaration_problems(m: ModelEntry, use: str | None) -> list[str]:
    """model.declared_for_use — 이 용도에서 빈 항목들(없으면 빈 목록). 값의 모양(닫힌 값·날짜) 문제는 `declaration_shape_problems`."""
    need: list[str]
    if m.kind == "random_init":
        need = ["arch"]
    else:
        need = list(NEED_BY_USE.get(use or "candidate", NEED_BY_USE["candidate"]))
        if needs_doc_sep(m, use):
            need.append(DOC_SEP_KEY)
    empty: list[str] = []
    th = m.thinking
    for k in need:
        if k == "thinking":
            if th is None or th.default in (None, "") or th.off_method in (None, ""):
                empty.append("thinking(default·off_method — 생각 끄는 법)")
            elif th.off_method in ("template_kwarg", "system_prompt") and not th.off_value:
                empty.append(f"thinking.off_value(off_method = {th.off_method} 이면 필요)")
        elif k == DOC_SEP_KEY:
            if m.tokenizer is None or m.tokenizer.doc_sep_token in (None, ""):
                empty.append(
                    f"{DOC_SEP_KEY}(사전학습 문서 끝 표지 — 토크나이저 어휘에 있는 문자열)"
                )
        elif getattr(m, k) in (None, ""):
            empty.append(k)
    return empty


def declaration_shape_problems(m: ModelEntry) -> list[str]:
    probs = []
    th = m.thinking
    if th is not None:
        if th.default in ("<true>", "<false>"):
            probs.append(
                'thinking.default: 따옴표 없는 on·off 는 참·거짓으로 읽힙니다 — "on" 또는 "off" 로 따옴표를 붙입니다'
            )
        elif th.default not in (None, *THINKING_DEFAULTS):
            probs.append(
                f"thinking.default = {th.default!r} — {'·'.join(THINKING_DEFAULTS)} 중 하나"
            )
        if th.off_method not in (None, *THINKING_METHODS):
            probs.append(
                f"thinking.off_method = {th.off_method!r} — {'·'.join(THINKING_METHODS)} 중 하나"
            )
        if th.default == "none" and (
            th.off_method not in (None, "none") or th.off_value is not None
        ):
            probs.append(
                "thinking: default 가 none(생각 모드 없음)이면 off_method 는 none, off_value 는 null"
            )
    if m.released is not None:
        try:
            datetime.date.fromisoformat(m.released)
            ok = bool(_DATE.match(m.released))
        except ValueError:
            ok = False
        if not ok:
            probs.append(f'released = {m.released!r} — "YYYY-MM-DD"(따옴표)')
    return probs


def _schema(plan: Plan, raw_params: dict[str, Any]) -> bool:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존(이 모듈 import 를 싸게)

    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        plan.params = CkptParams.model_validate(raw_params)
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return False
    return True


def _check_declared(plan: Plan, m: ModelEntry) -> None:
    empty = declaration_problems(m, m.use)
    if empty:
        plan.fail(
            "model.declared_for_use",
            "model_declaration_missing",
            f"`{m.name or '(이름 없음)'}` 의 등록부 선언에서 빈 항목: {', '.join(empty)}. {RECOVERY_DECLARATION}",
        )
    for pr in declaration_shape_problems(m):
        plan.fail(
            "model.declared_for_use", "param_invalid", f"등록부 선언 값이 꼴에 맞지 않습니다 — {pr}"
        )


def _check_revision(plan: Plan, m: ModelEntry) -> bool:
    if m.revision is None or not hubfetch.REVISION_RE.match(m.revision):
        plan.fail(
            "model.revision_pinned",
            "param_invalid",
            f"model.revision = {m.revision!r} — HF 저장소의 커밋 해시(40자리 16진)를 적습니다. 이름은 시간이 지나면 다른 파일을 가리킵니다",
        )
        return False
    return True


def _output_writable(plan: Plan, out: Path) -> None:
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )


def _engine(plan: Plan, dists: tuple[str, ...]) -> bool:
    plan.engine_versions, eprobs = engine_status(dists)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
        return False
    return True


def precheck(
    raw_params: dict[str, Any],
    out: Path,
    *,
    names: dict[str, str] | None = None,
    command: str = "import",
) -> Plan:
    plan = Plan(command=command, root=input_root(out))
    if not _schema(plan, raw_params):
        return plan
    assert plan.params is not None
    {"fetch": _precheck_fetch, "import": _precheck_import, "gate": _precheck_gate}[command](
        plan, Path(out), names or {}
    )
    return plan


def _precheck_fetch(plan: Plan, out: Path, names: dict[str, str]) -> None:
    p = plan.params
    assert p is not None
    m = p.model
    _check_revision(plan, m)  # null·이름(main)은 param_invalid 가 먼저 — 계약 §13.2 ①
    _check_declared(plan, m)
    if not m.repo:
        plan.fail(
            "model.declared_for_use",
            "model_declaration_missing",
            f"`{m.name or '(이름 없음)'}` 의 repo 가 비어 있습니다. {RECOVERY_DECLARATION}",
        )
    if m.kind == "random_init":
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            "model.kind = 'random_init' 는 내려받을 가중치가 없습니다(fetch 는 base·instruct)",
        )
    if not _engine(plan, FETCH_DISTS):
        return
    _output_writable(plan, out)
    if plan.failures:
        return
    plan.keys["receipt"] = derivation_key(
        p, "receipt", parents_in_run={}, line=None, engine_versions=plan.engine_versions
    )
    _reusable(plan, out, "receipt", names.get("receipt"))


def _receipt_input(plan: Plan, p: CkptParams) -> bool:
    """입력 영수증을 읽고 등록부와 맞는지 본다(plan.receipt·receipt_dir·receipt_cid 를 채움)."""
    if p.approved_receipt is None:
        plan.fail(
            "inputs.manifest",
            "input_missing",
            "영수증 입력(receipt)이 없습니다 — 레시피의 consumes 에 승인한 영수증을 적습니다(fetch_models 단계 산출)",
        )
        return False
    assert plan.root is not None
    try:
        d, man = read_input(plan.root, "approved_receipt", p.approved_receipt, ("model_receipt",))
        plan.receipt = json.loads((d / "receipt.json").read_text(encoding="utf-8"))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return False
    except (OSError, ValueError) as e:
        plan.fail("inputs.manifest", "input_missing", f"영수증 receipt.json 을 읽지 못함 — {e}")
        return False
    plan.receipt_dir, plan.receipt_cid = d, man["content_id"]
    probs = revoked_problems(plan.root, [man["content_id"]])
    if probs:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(probs))
    return True


def _precheck_import(plan: Plan, out: Path, names: dict[str, str]) -> None:
    p = plan.params
    assert p is not None
    m = p.model
    _check_declared(plan, m)
    if m.kind != "random_init":
        _precheck_pretrained(plan, p, out)
    else:
        _precheck_random(plan, p, out)
    if plan.failures:
        return
    _finish_import_plan(plan, p, out, names)


def _precheck_random(plan: Plan, p: CkptParams, out: Path) -> None:
    m = p.model
    if m.family in (None, ""):
        plan.fail("params.schema", "param_invalid", "model.family 가 비어 있습니다")
    if m.dims is None or m.init_seed is None or m.tokenizer is None:
        plan.fail(
            "params.schema",
            "param_invalid",
            "무작위 초기화(random_init)는 model.dims·init_seed·tokenizer 가 필요합니다",
        )
        return
    tk = m.tokenizer
    if not tk.repo or tk.revision is None or not tk.doc_sep_token:
        plan.fail(
            "params.schema",
            "param_invalid",
            "model.tokenizer.repo·revision·doc_sep_token 이 필요합니다 — revision 을 고정합니다(이 기계 HF 캐시의 refs/main 값)"
            if tk.revision is None
            else "model.tokenizer.repo·doc_sep_token 이 필요합니다",
        )
        return
    if m.dims.hidden % m.dims.heads or m.dims.heads % m.dims.kv_heads:
        plan.fail(
            "params.schema",
            "param_invalid",
            "model.dims: hidden 은 heads 로, heads 는 kv_heads 로 나눠떨어져야 합니다(head_dim = hidden ÷ heads)",
        )
    _implemented_arch(plan, m)
    if not _engine(plan, ENGINE_DISTS):
        return
    _offline(plan)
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
    _output_writable(plan, out)
    plan.doc_sep_token = tk.doc_sep_token
    plan.adapter = adapters.get(m.arch)


def _implemented_arch(plan: Plan, m: ModelEntry) -> None:
    if m.arch is None:
        if "arch" not in NEED_BY_USE.get(
            m.use or "candidate", ()
        ):  # 이 용도의 필수 선언이 아니면 declared_for_use 가 알리지 않았으므로 여기서
            plan.fail(
                "params.implemented",
                "arch_not_supported",
                f"등록부 base_model.models.{m.name or '<이름>'}.arch 가 비어 있습니다 — arch 를 적습니다(모델 카드·config.json 의 구조 이름을 확인). 받는 구조: {', '.join(adapters.names())}",
            )
        return  # 필수 용도의 빈 arch 는 declared_for_use 가 이미 알림
    if m.arch not in adapters.names():
        plan.fail(
            "params.implemented",
            "arch_not_supported",
            f"등록부 base_model.models.{m.name or '<이름>'}.arch 의 값 `{m.arch}` 은 이 도구가 받는 구조가 아닙니다. 받는 구조: {', '.join(adapters.names())}. "
            "다른 후보를 고르거나, 이 구조의 어댑터를 더하는 개발 안건으로 올립니다",
        )


def _offline(plan: Plan) -> None:
    from huggingface_hub import constants  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    if not constants.HF_HUB_OFFLINE:
        plan.fail(
            "env.offline",
            "engine_missing",
            "HF 오프라인이 꺼져 있습니다 — `python -m pmodel_ckpt` 로 띄우면 도구가 HF_HUB_OFFLINE=1 을 import 전에 넣습니다",
        )


def _precheck_pretrained(plan: Plan, p: CkptParams, out: Path) -> None:
    m = p.model
    if not _check_revision(plan, m):
        return
    if m.repo is None:
        return  # declared_for_use 가 알림
    _implemented_arch(plan, m)
    if not _receipt_input(plan, p):
        return
    rc = plan.receipt or {}
    if rc.get("repo") != m.repo or rc.get("revision") != m.revision:
        plan.fail(
            "model.receipt_matches",
            "param_invalid",
            f"영수증의 저장소·revision({rc.get('repo')}@{str(rc.get('revision'))[:12]})이 등록부({m.repo}@{str(m.revision)[:12]})와 다릅니다 — fetch_models 를 다시 돌려 새 영수증을 승인합니다",
        )
        return
    if (rc.get("config") or {}).get("custom_code") is True:
        plan.fail(
            "model.receipt_matches",
            "arch_not_supported",
            "이 저장소의 config.json 은 저장소 안 코드로 모델을 짓는 표지(auto_map)가 있습니다 — 실행 코드를 켜지 않으므로 받을 수 없는 구조입니다. 다른 후보를 고릅니다",
        )
        return
    if not _engine(plan, ENGINE_DISTS):
        return
    _offline(plan)
    # model.receipt_matches ⓐ — 그 revision 의 스냅숏 디렉터리가 정확히 있어야 함(다른 스냅숏으로 대체하지 않음, v1 L6)
    snap = hubfetch.snapshot_dir(m.repo, m.revision or "")
    if not snap.is_dir():
        plan.fail(
            "model.receipt_matches",
            "model_files_missing",
            f"HF 캐시에 {m.repo}@{str(m.revision)[:12]} 스냅숏 디렉터리가 없습니다 — 다른 revision 의 스냅숏으로 대체하지 않습니다. fetch_models 를 먼저 돌립니다",
        )
        return
    plan.snapshot = snap
    # ⓑ — 영수증의 파일이 모두 있고 sha256 이 같음
    changed = VF.receipt_vs_cache(rc, snap)
    if changed:
        plan.fail(
            "model.receipt_matches",
            "model_files_changed",
            "승인한 영수증 뒤에 캐시 파일이 바뀌었거나 빠졌습니다 — "
            + "; ".join(changed[:5])
            + ". config.local.yaml 의 base_model.fetch_enabled 를 true 로 켜고 fetch_models 를 다시 돌려 새 영수증을 승인합니다",
        )
        return
    adapter = adapters.get(m.arch)
    plan.adapter = adapter
    if adapter is not None:
        mt = (rc.get("config") or {}).get("model_type")
        if mt not in adapter.model_types:
            plan.fail(
                "model.arch_matches",
                "arch_declaration_mismatch",
                f"등록부 arch 는 `{m.arch}` 인데 고정한 revision 의 config.json(pmodel show fetch_models 의 card/config.json)의 model_type 은 `{mt}` 입니다. "
                f"그 구조의 어댑터가 있으면(받는 구조: {', '.join(adapters.names())}) arch 를 그 이름으로 고치고, 없으면 이 도구 판에서는 쓸 수 없습니다 — 다른 후보를 고릅니다",
            )
            return
    # 토크나이저 파일(스냅숏 안) · 채팅 틀
    for name in TL.REQUIRED_FILES + TL.OPTIONAL_FILES:
        if (snap / name).is_file():
            plan.cache_files[name] = snap / name
        elif name in TL.REQUIRED_FILES:
            plan.fail(
                "env.tokenizer_files",
                "model_files_missing",
                f"스냅숏 {m.repo}@{str(m.revision)[:12]} 에 {name} 이 없습니다",
            )
    if (
        m.chat_template == "from_tokenizer"
        and "tokenizer_config.json" in plan.cache_files
        and not VF.has_chat_template(plan.cache_files)
    ):
        plan.fail(
            "model.chat_template",
            "chat_template_missing",
            f"`{m.name}` 은 chat_template = from_tokenizer 로 선언됐지만 고정한 revision 의 토크나이저 파일에 채팅 틀이 없습니다. "
            "틀 없이 재려면 none 으로 고칩니다(base 모델), 지시 모델이면 revision 을 확인합니다",
        )
    # 가중치 머리(torch 없이) — 읽을 수 있는 꼴인지·크기
    try:
        plan.tensors = stfile.snapshot_tensors(snap)
        plan.params_total = stfile.counts(plan.tensors)
        if adapter is not None:
            plan.part = stfile.partition(plan.tensors, adapter)
    except stfile.SnapshotError as e:
        plan.fail(
            "model.weights_readable",
            "model_roundtrip_failed",
            f"가중치 파일을 읽을 수 없는 꼴입니다 — {e}",
        )
    # 도구 상수: 문서 구분 토큰 · 메모리(fp32 × 2 남짓을 차례로)
    tk = m.tokenizer
    plan.doc_sep_token = tk.doc_sep_token if tk is not None else None
    if plan.params_total:
        plan.memory_need_bytes = plan.params_total * 4 * 2
        avail = VF.mem_available_bytes()
        plan.memory_available_bytes = avail
        if avail is not None and avail < plan.memory_need_bytes:
            plan.fail(
                "env.memory",
                "insufficient_memory",
                f"순전파 대조에 필요한 메모리(모델 fp32 크기 × 2 = {plan.memory_need_bytes / 2**30:.1f} GiB)가 지금 쓸 수 있는 {avail / 2**30:.1f} GiB 보다 큽니다. 다른 프로세스를 끝내거나 메모리가 큰 기계에서 돌립니다",
            )
    _output_writable(plan, out)


def _finish_import_plan(plan: Plan, p: CkptParams, out: Path, names: dict[str, str]) -> None:
    """토크나이저 audit 와 두 산출물의 키·재사용 대상(output.by_key)."""
    m = p.model
    if plan.pretrained:
        repo, rev = str(m.repo), str(m.revision)
    else:
        assert m.tokenizer is not None
        repo, rev = m.tokenizer.repo or "", str(m.tokenizer.revision)
    doc_sep = plan.doc_sep_token
    if doc_sep is None:
        # precheck 의 선언 검사가 먼저 막지만, 그 길이 빠져도 eos 로 조용히 대신하지 않음
        if needs_doc_sep(m, m.use):
            plan.fail(
                "model.declared_for_use",
                "model_declaration_missing",
                f"`{m.name or '(이름 없음)'}` 의 등록부 선언에서 빈 항목: {DOC_SEP_KEY}. {RECOVERY_DECLARATION}",
            )
            return
        # 기준점(공식 지시 모델)은 사전학습 문서를 묶지 않음 — 토크나이저의 eos 를 쓰고 audit 에 그렇게 적음
        doc_sep = VF.eos_token_string(plan.cache_files)
        plan.doc_sep_from = "eos_token"
        plan.doc_sep_token = doc_sep
    try:
        plan.audit = TL.build_audit(
            plan.cache_files, repo=repo, revision=rev, doc_sep_token=doc_sep or ""
        )
    except (OSError, ValueError, KeyError) as e:
        plan.fail(
            "env.tokenizer_files", "model_files_missing", f"토크나이저 파일을 읽지 못했습니다 — {e}"
        )
        return
    if plan.audit["doc_sep_id"] is None:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"문서 구분 토큰 {doc_sep!r} 이 이 토크나이저 어휘에 없습니다(config base_model.models.<이름>.tokenizer.doc_sep_token)",
        )
        return
    if plan.audit["eos_id"] is None:
        plan.fail(
            "env.tokenizer_files",
            "model_files_missing",
            "tokenizer_config.json 의 eos_token 을 어휘에서 찾지 못했습니다",
        )
        return
    plan.audit["doc_sep_from"] = plan.doc_sep_from
    line = plan.audit["line"]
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


def _precheck_gate(plan: Plan, out: Path, names: dict[str, str]) -> None:
    p = plan.params
    assert p is not None
    m = p.model
    need = {
        "imported_checkpoint": p.imported_checkpoint,
        "approved_receipt": p.approved_receipt,
        "gpus": p.gpus,
        "gpu_memory_gb": p.gpu_memory_gb,
        "optimizer_memory_saving": p.optimizer_memory_saving,
        "allowed_licenses": p.allowed_licenses,
    }
    missing = [k for k, v in need.items() if v is None]
    if missing:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"gate 에 필요한 파라미터가 없습니다: {', '.join(missing)} — 레시피의 consumes·params_from_config 를 확인합니다",
        )
        return
    if m.name is None or m.use is None:
        plan.fail(
            "params.schema",
            "param_invalid",
            "model.name·use 가 없습니다 — gate 는 each_model 로 펼친 run 에서만 돕니다",
        )
        return
    if m.use != "candidate":
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"model.use = {m.use!r} — gate 는 candidate 만 받습니다(기준점은 이 단계를 거치지 않음)",
        )
    if p.optimizer_memory_saving not in IMPLEMENTED_OPTIMIZER_SAVING:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"optimizer_memory_saving = {p.optimizer_memory_saving!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(IMPLEMENTED_OPTIMIZER_SAVING)})",
        )
    if p.headroom_share is not None and not 0 <= p.headroom_share < 1:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"headroom_share = {p.headroom_share} — 0 이상 1 미만(config compute.train_memory_headroom_share)",
        )
    if plan.failures:
        return
    assert (
        p.imported_checkpoint is not None
        and p.approved_receipt is not None
        and plan.root is not None
    )
    try:
        d, man = read_input(
            plan.root, "imported_checkpoint", p.imported_checkpoint, ("checkpoint_hf",)
        )
        plan.imported_dir, plan.imported_cid = d, man["content_id"]
        plan.imported_meta = json.loads((d / "checkpoint.json").read_text(encoding="utf-8"))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
    except (OSError, ValueError) as e:
        plan.fail(
            "inputs.manifest",
            "input_missing",
            f"입력 체크포인트의 checkpoint.json 을 읽지 못함 — {e}",
        )
    _receipt_input(plan, p)
    if plan.failures:
        return
    assert plan.imported_meta is not None and plan.receipt is not None
    bad = checkpoint_meta_problems(plan.imported_meta)
    if bad:
        plan.fail(
            "inputs.checkpoint_meta",
            "input_missing",
            "입력 체크포인트의 checkpoint.json 이 계약 꼴이 아닙니다 — " + "; ".join(bad[:3]),
        )
    probs = revoked_problems(plan.root, [plan.imported_cid or ""])
    if probs:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(probs))
    decl = plan.imported_meta.get("declaration")
    if isinstance(decl, dict) and decl.get("license") != m.license:
        plan.fail(
            "inputs.declaration_current",
            "param_invalid",
            f"등록부 선언이 반입 뒤에 바뀌었습니다(license: 반입 {decl.get('license')!r} → 지금 {m.license!r}) — model_import 부터 다시 돌립니다",
        )
    _output_writable(plan, out)
    if plan.failures:
        return
    plan.engine_versions = {}
    plan.keys["gate"] = derivation_key(p, "gate", parents_in_run={}, line=None, engine_versions={})
    _reusable(plan, out, "gate", names.get("gate"))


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


def checkpoint_meta_problems(meta: Any) -> list[str]:
    """checkpoint.json 의 모양(torch 없이) — types checkpoint_hf checks 의 checkpoint.meta_shape. 선택 키는 있으면 모양이 맞아야 함."""
    if not isinstance(meta, dict):
        return ["checkpoint.meta_shape: checkpoint.json 이 JSON 객체가 아님"]
    probs: list[str] = []
    missing = [k for k in CHECKPOINT_KEYS if k not in meta]
    if missing:
        probs.append(f"checkpoint.meta_shape: 키 없음 {missing}")
    if meta.get("format") != "hf":
        probs.append(f"checkpoint.meta_shape: format = {meta.get('format')!r} (hf 만)")
    init = meta.get("init")
    if not (isinstance(init, dict) and init.get("mode") in INIT_MODES):
        probs.append(f"checkpoint.meta_shape: init.mode 가 {INIT_MODES} 가 아님: {init!r}")
    for k in ("step", "tokens_seen", "params"):
        v = meta.get(k)
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            probs.append(f"checkpoint.meta_shape: {k} 가 0 이상 정수가 아님: {v!r}")
    probs += VF.optional_key_problems(meta)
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
        meta = _read_json(art / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [f"checkpoint.meta_shape: checkpoint.json 을 읽지 못함 — {e}"]
    try:
        from .engines import verify_hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

        ad = adapters.get(meta.get("arch")) if isinstance(meta, dict) else None
        want = verify_hf.expected_shapes(
            art / "model", ad.text_class if ad else "AutoModelForCausalLM"
        )
        got: dict[str, list[int]] = {}
        for w in weights:
            got.update(
                {k: v["shape"] for k, v in safetensors_header(w).items() if k != "__metadata__"}
            )
        if set(want) != set(got):
            probs.append(
                f"checkpoint.files_present: 가중치 이름이 config 와 다름 — 빠짐 {sorted(set(want) - set(got))[:3]}, 남음 {sorted(set(got) - set(want))[:3]}"
            )
        bad = [k for k in sorted(set(want) & set(got)) if want[k] != got[k]]
        if bad:
            probs.append(f"checkpoint.files_present: 모양이 config 와 다른 가중치 {bad[:3]}")
    except ImportError as e:
        probs.append(
            f"checkpoint.files_present: 엔진이 없어 가중치 이름·모양을 대조하지 못함 — {e}"
        )
    probs += checkpoint_meta_problems(meta)
    # checkpoint.tokenizer_line_matches
    try:
        audit_line = _read_json(art / "tokenizer-audit.json").get("line")
    except (OSError, ValueError):
        audit_line = None
    lines = {
        "checkpoint.json": meta.get("tokenizer_line") if isinstance(meta, dict) else None,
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
    params: CkptParams | None = None,
    out: Path | None = None,
) -> list[str]:
    """산출물 하나의 종료 검사. 단독 재검사(dev 명령 postcheck)는 role·params·line 을 manifest·resolved_config 에서 읽는다.

    `out`(출력 루트) — 입력 산출물(영수증·체크포인트)을 찾는 자리. 단독 재검사는 `<out>/ckpt/<이름>/<id12>` 꼴에서 거꾸로 구함.
    """
    art = Path(art)
    m = M.read_manifest(art)
    if (
        role is None
        or (params is None and role != "tokenizer")
        or (manifest_line is None and role in ("tokenizer", "checkpoint"))
    ):
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        role = role or body["role"]
        if params is None and role in ("checkpoint", "gate", "receipt"):
            try:
                params = CkptParams.model_validate(_params_from_body(body, role))
            except Exception as e:  # noqa: BLE001 — 재검사 입력을 못 읽음 자체가 검사 실패
                return [f"artifact.resolved_config: 본문 params 를 읽지 못함 — {e}"]
        manifest_line = manifest_line or m.get("tokenizer_line")
    out = Path(out) if out is not None else art.parents[2]
    roots = machine_roots(os.environ.get("HF_HOME"))
    if role == "tokenizer":
        probs = tokenizer_problems(art, manifest_line=manifest_line)
        if not probs:  # 봉인 예외(D2-0716 ②): audit bos_prefix 칸 = 두 단계 규칙으로 다시 센 값
            probs += VF.tokenizer_bos_problems(art, params)
        probs += VF.license_present_problems(art)
    elif role == "checkpoint":
        probs = checkpoint_problems(art, manifest_line=manifest_line)
        if not probs:
            probs += VF.checkpoint_independent_problems(art, params, out)
    elif role == "receipt":
        probs = VF.receipt_problems(art)
    elif role == "gate":
        probs = VF.gate_problems(art, params, out)
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, roots, check="ckpt.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES_BY_ROLE[role])
    return probs


def _params_from_body(body: dict[str, Any], role: str) -> dict[str, Any]:
    """resolved_config 본문의 정체성 params → CkptParams 입력(단독 재검사용 — 정체성에서 뺀 name·use 는 모름)."""
    prm = dict(body["params"])
    if role == "checkpoint":
        model = dict(prm["model"])
        model.setdefault("kind", "base" if prm.get("receipt") else "random_init")
        return {**prm, "model": model}
    if role == "receipt":
        return {"model": {**prm["model"], "kind": "base"}}
    if role == "gate":
        model = {**prm["model"], "kind": "base"}
        return {**prm, "model": model}
    return prm
