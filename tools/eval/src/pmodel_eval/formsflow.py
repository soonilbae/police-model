# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·A·SC·FR·FM·FC·ST), 계약 오류 이름(Fail), 명령 줄 출력
"""`forms`·`formcheck` 명령 — 시작 전 검사·산출·종료 검사·명령 줄(docs/tools/eval.md §18).

- `forms`: 반입 산출 qa_jsonl(여럿) → `item_forms`(문항 id → 꼴 표지, 글 없음) + (열린 묶음 `pool` 이 있으면) `form_sheet`(사람 확인 시트).
- `formcheck`: `form_sheet` + 사람이 채운 양식(config `eval.item_forms.judgments_path`) → `form_check`(정밀도·놓침·Wilson).
둘 다 CPU·엔진 없음·결정적(seed 는 시트 뽑기 규칙의 입력 `forms_seed`). 실패는 status.json + 끝 코드, 산출물이 있는 쪽만 manifest 를 씀.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import sys
import time
import traceback
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import formcheck as FC
from . import formrules as FR
from . import forms as FM
from . import stats as ST
from . import suitecheck as SC
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import (
    LEAKPRINT_ONLY_KEYS,
    PROBE_ONLY_KEYS,
    QC_ONLY_KEYS,
    TRAINBLOCK_ONLY_KEYS,
    VALIDITY_ONLY_KEYS,
    EvalParams,
)
from .runtime import (
    ALL_ALLOW,
    Fail,
    Finding,
    _find_dir,
    absolute_path_problems,
    common_artifact_problems,
    input_root,
    machine_roots,
    read_input,
    revoked_problems,
    rights_min,
    rights_of,
    run_context_paths,
    sample_problem,
    sha256_bytes,
    write_json_atomic,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
COMMANDS = ("forms", "formcheck")
ENGINE = "builtin"
#: 명령 → 산출 역할(앞에서부터 만듦)
OUTPUT_ROLES = {"forms": ("item_forms", "form_sheet"), "formcheck": ("form_check",)}
TYPES = {"item_forms": "item_forms", "form_sheet": "form_sheet", "form_check": "form_check"}
DEFAULT_NAMES = {
    "item_forms": "item-forms",
    "form_sheet": "form-sheet",
    "form_check": "form-check",
}
ROLE_MEASURES = {
    "item_forms": ("eval.forms_counts",),
    "form_sheet": ("eval.sheet_strata",),
    "form_check": ("eval.formcheck_summary",),
}
#: 이 명령에 맞지 않는 칸(값이 있으면 param_invalid)
FOREIGN = {
    "forms": (
        "suite",
        "model",
        "model_native",
        "shots",
        "fewshot_k",
        "sheet",
        "forms",
        "qc",
        "position",
        "bootstrap_n",
    ),
    "formcheck": (
        "suite",
        "model",
        "model_native",
        "shots",
        "fewshot_k",
        "qa",
        "pool",
        "qc",
        "position",
        "bootstrap_n",
    ),
}
#: heldsuite 전용 칸(eval.md §21.3) — forms·formcheck 에 값이 있으면 param_invalid
HELD_FOREIGN = (
    "task",
    "seed",
    "size",
    "strata",
    "registry",
    "case_qa",
    "law_qa",
    "law_train",
    "statute",
    "prec",
    "issue_qa",
    "passage",
    "exclude_suite",
    "calc_sft",
    "calc_rl",
    "calc_sheet",
    "deadline",
    "rule_calc",
)
COMMON_FOREIGN_SEED = ("fewshot_seed",)
COMMON_TOP = {"manifest.json", "measures.json", "resolved_config.yaml"}
FORMS_TOP = {"forms.json", *COMMON_TOP}
SHEET_TOP = {"sheet.json", *COMMON_TOP}
CHECK_TOP = {"check.json", *COMMON_TOP}


class PrecheckFailed(Exception):
    def __init__(self, failures: list[Finding]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


@dataclass
class FormsPlan:
    command: str
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    qa: list[tuple[str, str, Path, dict[str, Any]]] = field(
        default_factory=list
    )  # (역할, content_id, 폴더, manifest)
    pool: list[tuple[str, str, Path, dict[str, Any]]] = field(default_factory=list)
    pool_items: dict[str, dict[str, Any]] = field(default_factory=dict)
    forms_dir: Path | None = None
    forms_m: dict[str, Any] = field(default_factory=dict)
    forms_header: dict[str, Any] = field(default_factory=dict)
    forms_rows: list[dict[str, Any]] = field(default_factory=list)
    sheet_dir: Path | None = None
    sheet_m: dict[str, Any] = field(default_factory=dict)
    sheet_header: dict[str, Any] = field(default_factory=dict)
    sheet_keys: list[dict[str, Any]] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)  # forms: 새로 만든 표지 줄
    docs: list[dict[str, Any]] = field(default_factory=list)
    judgments_raw: bytes = b""
    judgments_rows: list[dict[str, str]] = field(default_factory=list)
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = (
        None  # 이 명령의 첫 산출(forms = item_forms, formcheck = form_check)의 derivation_key
    )
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성(산출 역할마다) ═══════════════════════════


def identity_params(raw: Mapping[str, Any], role: str) -> dict[str, Any]:
    """resolved params 본문 — 산출 역할이 실제로 의존하는 칸만(다른 칸이 바뀌어도 이 산출의 정체성은 그대로)."""
    ic = raw.get("item_forms") or {}
    if role == "item_forms":
        return {"qa": raw["qa"], "limit": raw.get("limit")}
    if role == "form_sheet":
        return {
            "pool": raw["pool"],
            "forms_seed": raw.get("forms_seed", 0),
            "sheet_per_stratum": ic["sheet_per_stratum"],
            "sheet_per_task": ic["sheet_per_task"],
            "limit": raw.get("limit"),
        }
    return {
        "forms": raw["forms"],
        "sheet": raw["sheet"],
        "criteria": ic.get("criteria"),
        "polqa_first": ic.get("polqa_first", True),
        "judgments_sha256": ic.get("judgments_sha256"),
        "limit": raw.get("limit"),
    }


def resolved_body(
    p: EvalParams, command: str, role: str, *, parents_in_run: Mapping[str, str] | None = None
) -> dict[str, Any]:
    raw = p.model_dump(mode="json")
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": command,
        "contract_version": CONTRACT_VERSION,
        "params": identity_params(raw, role),
        "params_hash_excludes": ["item_forms.judgments_path"] if role == "form_check" else [],
        "parents_in_run": dict(parents_in_run or {}),
    }


def parents_of(p: EvalParams, role: str, *, forms_cid: str | None = None) -> list[dict[str, str]]:
    if role == "item_forms":
        return [{"role": "qa", "content_id": r.content_id} for r in (p.qa or [])]
    if role == "form_sheet":
        out = [{"role": "pool", "content_id": r.content_id} for r in (p.pool or [])]
        assert forms_cid is not None
        return [*out, {"role": "item_forms", "content_id": forms_cid}]
    assert p.forms is not None and p.sheet is not None
    return [
        {"role": "forms", "content_id": p.forms.content_id},
        {"role": "sheet", "content_id": p.sheet.content_id},
    ]


def zstd_versions() -> dict[str, str]:
    try:
        return {"zstandard": importlib.metadata.version("zstandard")}
    except importlib.metadata.PackageNotFoundError:
        return {}


def derivation_key(
    p: EvalParams,
    command: str,
    role: str,
    *,
    engine_versions: Mapping[str, str],
    forms_cid: str | None = None,
) -> str:
    body = resolved_body(
        p, command, role, parents_in_run={"item_forms": forms_cid} if forms_cid else None
    )
    return M.derivation_key(
        parents=parents_of(p, role, forms_cid=forms_cid),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=ENGINE,
        engine_versions=dict(engine_versions),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=p.forms_seed if role == "form_sheet" else None,
    )


# ═══════════════════════════ 표지 산출 읽기·경계 검사(소비자 공용) ═══════════════════════════


def forms_boundary(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """item_forms 의 checks(layout.forms_shards·jsonl.parse_utf8·entry.required_fields·entry.order_by_id·forms.header) →
    (머리, 줄들, 문제들) — 생산자 postcheck·소비자 precheck 가 같이 씀."""
    probs: list[str] = []
    rules = FR.rules()
    stray = [
        rel
        for rel, _ in M.content_files(d)
        if rel not in FORMS_TOP and not rel.startswith("forms/")
    ]
    if stray:
        probs.append(f"layout.forms_shards: 선언 밖 파일 {stray[:3]}")
    try:
        rows, sp = FM.read_sharded(d, "forms")
    except (UnicodeDecodeError, ValueError, Fail) as e:
        return {}, [], [*probs, f"jsonl.parse_utf8: {e}"]
    probs += [f"layout.forms_shards: {s}" for s in sp]
    try:
        header = json.loads((d / "forms.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, rows, [*probs, f"jsonl.parse_utf8: forms.json — {e}"]
    for r in rows:
        why = _form_row_problem(r, rules)
        if why:
            probs.append(f"entry.required_fields: {why}")
            break
    ids = [r.get("item_id") for r in rows if isinstance(r, dict)]
    if len(set(ids)) != len(ids) or ids != sorted(ids):
        probs.append("entry.order_by_id: item_id 코드포인트 오름차순·중복 없음이 아님")
    probs += [f"forms.header: {s}" for s in _header_problems(header, rows, rules)]
    return header, rows, probs


def _form_row_problem(r: Any, rules: FR.Rules) -> str | None:
    if not isinstance(r, dict) or set(r) != set(FM.FORM_KEYS):
        return f"키가 {list(FM.FORM_KEYS)} 와 다른 줄 {str(r)[:60]}"
    if not isinstance(r["item_id"], str) or not r["item_id"] or not isinstance(r["source"], str):
        return f"item_id·source 가 문자열이 아님: {r['item_id']!r}"
    if r["subset"] is not None and not isinstance(r["subset"], str):
        return f"{r['item_id']} 의 subset 이 문자열도 null 도 아님"
    if r["case_form"] not in FR.CASE_FORMS or r["basis"] not in FR.BASES:
        return (
            f"{r['item_id']} 의 case_form·basis 가 닫힌 목록 밖: {r['case_form']!r}·{r['basis']!r}"
        )
    if (r["case_form"] == "unmarked") != (r["basis"] == "none"):
        return (
            f"{r['item_id']} 의 case_form {r['case_form']!r} 와 basis {r['basis']!r} 가 맞지 않음"
        )
    names = [n for n, _ in rules.signals]
    sig = r["signals"]
    if (
        not isinstance(sig, list)
        or not set(sig) <= set(names)
        or sig != [n for n in names if n in sig]
        or (r["basis"] != "rule" and sig)
    ):
        return f"{r['item_id']} 의 signals 가 규칙의 신호 이름(순서대로)이 아님: {sig!r}"
    if r["basis"] == "rule" and (r["case_form"] == "case") != bool(sig):
        return f"{r['item_id']} 의 case_form 이 signals 와 맞지 않음(case ⇔ 신호가 하나 이상)"
    if r["src_type"] is not None and r["src_type"] not in rules.src_types:
        return f"{r['item_id']} 의 src_type 이 닫힌 목록 밖: {r['src_type']!r}"
    return None


def _header_problems(h: Any, rows: Sequence[Mapping[str, Any]], rules: FR.Rules) -> list[str]:
    if not isinstance(h, dict) or set(h) != set(FM.HEADER_KEYS):
        return [
            f"forms.json 키가 {list(FM.HEADER_KEYS)} 와 다름: {sorted(h) if isinstance(h, dict) else h!r}"
        ]
    probs = []
    if h["rows"] != len(rows):
        probs.append(f"rows {h['rows']} ≠ 줄 수 {len(rows)}")
    try:
        if h["counts"] != FM.counts_of(rows, rules):
            probs.append("counts 가 줄에서 다시 센 것과 다름")
    except (KeyError, TypeError):
        probs.append("counts 를 다시 세지 못함(줄 꼴 이상)")
    ins = h["inputs"]
    if not isinstance(ins, list) or any(
        not isinstance(i, dict)
        or set(i) != {"role", "content_id", "source", "records"}
        or not isinstance(i["records"], int)
        for i in ins
    ):
        probs.append("inputs 의 꼴이 [{role, content_id, source, records}] 가 아님")
    elif sum(i["records"] for i in ins) != len(rows):
        probs.append(f"inputs 의 records 합 {sum(i['records'] for i in ins)} ≠ 줄 수 {len(rows)}")
    return probs


def rule_known_problems(h: Mapping[str, Any], rules: FR.Rules) -> list[str]:
    """forms.rule_known — 이 도구가 아는 규칙 판(이름과 규칙 파일 sha256 모두)."""
    probs = []
    if h.get("rule") != rules.rule or h.get("task_map") != rules.task_map:
        probs.append(
            f"규칙 판 {h.get('rule')!r}·{h.get('task_map')!r} 를 이 도구는 모름(아는 판: {rules.rule}·{rules.task_map})"
        )
    elif h.get("rule_sha256") != rules.sha256:
        probs.append(
            f"규칙 이름은 {rules.rule} 로 같으나 규칙 파일 sha256 이 다름(표지 {str(h.get('rule_sha256'))[:12]} ≠ 이 도구 {rules.sha256[:12]}) — 한 이름의 뜻은 바꾸지 않음"
        )
    return probs


# ═══════════════════════════ 시트 읽기·경계 검사 ═══════════════════════════


def sheet_boundary(
    d: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """form_sheet 의 checks(sheet.fields) → (머리, 행들, 열쇠들, 문제들)."""
    probs: list[str] = []
    stray = [
        rel
        for rel, _ in M.content_files(d)
        if rel not in SHEET_TOP
        and not rel.startswith(("rows/", "key/"))
        and rel != "form/judgments.tsv"
    ]
    if stray:
        probs.append(f"sheet.fields: 선언 밖 파일 {stray[:3]}")
    try:
        rows, p1 = FM.read_sharded(d, "rows")
        keys, p2 = FM.read_sharded(d, "key")
        header = json.loads((d / "sheet.json").read_text(encoding="utf-8"))
        tsv = (d / "form" / "judgments.tsv").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError, Fail) as e:
        return {}, [], [], [f"sheet.fields: 시트 파일을 읽지 못함 — {e}"]
    probs += [f"sheet.fields: {s}" for s in p1 + p2]
    if not isinstance(header, dict) or set(header) != set(FM.SHEET_HEADER_KEYS):
        probs.append(f"sheet.fields: sheet.json 키가 {list(FM.SHEET_HEADER_KEYS)} 와 다름")
        return header if isinstance(header, dict) else {}, rows, keys, probs
    if any(not isinstance(r, dict) or set(r) != set(FM.SHEET_ROW_KEYS) for r in rows):
        probs.append(
            f"sheet.fields: rows 의 키가 {list(FM.SHEET_ROW_KEYS)} 와 다른 줄(표지가 새면 안 됨)"
        )
    if any(not isinstance(k, dict) or set(k) != set(FM.SHEET_KEY_KEYS) for k in keys):
        probs.append(f"sheet.fields: key 의 키가 {list(FM.SHEET_KEY_KEYS)} 와 다른 줄")
    if probs:
        return header, rows, keys, probs
    rid, kid = [r["row_id"] for r in rows], [k["row_id"] for k in keys]
    trows, tprobs = FC.parse_judgments(tsv)
    tid = [t["row_id"] for t in trows]
    probs += [f"sheet.fields: 양식 {s}" for s in tprobs]
    if not (rid == kid == tid) or len(set(rid)) != len(rid):
        probs.append(
            "sheet.fields: rows·key·form/judgments.tsv 의 row_id 가 같은 순서·같은 집합이 아님"
        )
    if any(any(t[c] for c in FM.JUDGMENT_COLUMNS[1:]) for t in trows):
        probs.append("sheet.fields: 낸 양식에 이미 채워진 칸이 있음(빈 양식이어야 함)")
    if header["rows"] != len(rows):
        probs.append(f"sheet.fields: rows {header['rows']} ≠ 행 수 {len(rows)}")
    st = header["strata"]
    if not isinstance(st, dict) or sum(int(v.get("drawn", -1)) for v in st.values()) != len(rows):
        probs.append("sheet.fields: strata.drawn 합 ≠ 행 수")
    else:
        per: dict[str, int] = {}
        for k in keys:
            per[k["layer"]] = per.get(k["layer"], 0) + 1
        for lay, v in st.items():
            if v.get("drawn") != per.get(lay, 0) or v["drawn"] > min(v["pool"], v["requested"]):
                probs.append(
                    f"sheet.fields: 층 {lay} 의 drawn {v.get('drawn')} 가 열쇠·pool·요청과 맞지 않음"
                )
                break
        if set(per) - set(st):
            probs.append("sheet.fields: 열쇠에 strata 에 없는 층이 있음")
    return header, rows, keys, probs


# ═══════════════════════════ precheck ═══════════════════════════


def _foreign_problems(raw: Mapping[str, Any], command: str, plan: FormsPlan) -> None:
    bad = [
        k
        for k in (
            *FOREIGN[command],
            *HELD_FOREIGN,
            *QC_ONLY_KEYS,
            *VALIDITY_ONLY_KEYS,
            *PROBE_ONLY_KEYS,
            *TRAINBLOCK_ONLY_KEYS,
            *LEAKPRINT_ONLY_KEYS,
        )
        if raw.get(k) is not None
    ]
    if command == "formcheck" and raw.get("forms_seed") not in (None, 0):
        bad.append("forms_seed")
    if raw.get("fewshot_seed") is not None:
        bad.append("fewshot_seed")
    if bad:
        plan.fail(
            "forms.params_consistent",
            "param_invalid",
            f"{command} 명령에는 주지 않는 칸이 있습니다 — {sorted(set(bad))}(이 칸들은 evaluate 의 입력·설정입니다)",
        )


def _read_art_list(
    plan: FormsPlan,
    root: Path,
    role: str,
    refs: Sequence[Any],
    types: tuple[str, ...],
    is_sample: bool,
) -> list[tuple[str, str, Path, dict[str, Any]]]:
    got: list[tuple[str, str, Path, dict[str, Any]]] = []
    seen: set[str] = set()
    for i, ref in enumerate(refs):
        if ref.content_id in seen:
            plan.fail(
                "inputs.manifest",
                "input_invalid",
                f"입력 `{role}` 에 같은 산출물이 두 번 있습니다({ref.content_id[-12:]})",
            )
            continue
        seen.add(ref.content_id)
        try:
            d, m = read_input(root, f"{role}[{i}]", ref, types)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
            continue
        try:
            why = sample_problem(m, d, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = f"입력 `{role}[{i}]` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
        got.append((role, ref.content_id, d, m))
    return got


def _validate(raw: Mapping[str, Any], plan: FormsPlan) -> EvalParams | None:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존

    try:
        p = EvalParams.model_validate(dict(raw))
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return None
    plan.params = p
    return p


def _writable(out: Path, plan: FormsPlan) -> None:
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )


def precheck(
    raw_params: dict[str, Any], out: Path, *, command: str, names: Mapping[str, str] | None = None
) -> FormsPlan:
    """forms·formcheck 시작 전 전수 조사 — 실패를 모두 모아 알림(앞 입력이 없으면 그 입력이 필요한 검사는 건너뜀)."""
    plan = FormsPlan(command=command)
    p = _validate(raw_params, plan)
    if p is None:
        return plan
    _foreign_problems(raw_params, command, plan)
    root = input_root(out)
    is_sample = p.limit is not None
    if command == "forms":
        _precheck_forms(plan, p, root, is_sample)
    else:
        _precheck_formcheck(plan, p, root, is_sample)
    _writable(out, plan)
    if plan.failures:
        return plan
    plan.engine_versions = zstd_versions()
    first = OUTPUT_ROLES[command][0]
    plan.key = derivation_key(p, command, first, engine_versions=plan.engine_versions)
    nm = (names or {}).get(first)
    if nm:
        hit, why = keyindex.lookup(Path(out), plan.key, tool=TOOL, name=nm)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hit = hit
                plan.notes.append(f"같은 derivation_key 의 {first} 완성본을 재사용({why})")
    return plan


def _precheck_forms(plan: FormsPlan, p: EvalParams, root: Path, is_sample: bool) -> None:
    rules = FR.rules()
    if not p.qa:
        plan.fail(
            "forms.params_consistent",
            "param_invalid",
            "forms 에는 입력 qa(반입 산출 qa_jsonl 목록)가 필요합니다",
        )
        return
    if p.pool and p.item_forms is None:
        plan.fail(
            "forms.params_consistent",
            "param_invalid",
            "pool(시트 후보 묶음)을 주었는데 item_forms 설정(시트 층 크기 — config eval.item_forms)이 없습니다",
        )
    plan.qa = _read_art_list(plan, root, "qa", p.qa, ("qa_jsonl",), is_sample)
    plan.pool = _read_art_list(plan, root, "pool", p.pool or [], ("eval_suite",), is_sample)
    # inputs.boundary_recheck — 반입 산출의 가벼운 경계(샤드 이름·표지에 쓰는 칸)와 pool 의 eval_suite 경계
    bad: list[str] = []
    for _role, cid, d, _m in plan.qa:
        _files, sp = FM.qa_files(d)
        bad += [f"qa {cid[-12:]}: {s}" for s in sp]
        try:
            for r in FM.iter_qa(d):
                why = FM.qa_record_problem(r)
                if why:
                    bad.append(f"qa {cid[-12:]}: {why}")
                    break
        except (UnicodeDecodeError, ValueError) as e:
            bad.append(f"qa {cid[-12:]}: jsonl.parse_utf8 {e}")
        except Fail as e:
            plan.fail("inputs.boundary_recheck", e.error_type, f"qa 경계 검사: {e.message}")
    if bad:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "qa(qa_jsonl) 경계 검사 실패: " + "; ".join(bad[:5]),
        )
    # sheet.pool_open — 봉인 tier 를 시트 후보로 주지 않음(EV-17). 봉인 묶음은 문항을 읽지도 않음(경계 검사 대상에서 뺌)
    open_pool: list[tuple[str, str, Path, dict[str, Any]]] = []
    for role, cid, d, m in plan.pool:
        try:
            tier = A.read_tier(d)
        except A.AccessDenied as e:
            plan.fail(
                "sheet.pool_open",
                "input_invalid",
                f"pool `{m.get('name')}` 의 tier 를 읽지 못함 — {e}",
            )
            continue
        if tier not in FM.OPEN_TIERS:
            plan.fail(
                "sheet.pool_open",
                "sheet_pool_sealed",
                f"pool `{m.get('name')}`({cid[-12:]}) 의 tier 가 {tier!r} — 시트 후보로 받는 tier 는 {'·'.join(FM.OPEN_TIERS)} 뿐입니다(봉인 tier 의 문항은 시트에 싣지 않습니다)",
            )
            continue
        open_pool.append((role, cid, d, m))
    pool_ok = len(open_pool) == len(plan.pool)
    for _role, cid, d, _m in open_pool:
        try:
            items, sp = SC.boundary_problems(d)
        except Fail as e:
            plan.fail(
                "inputs.boundary_recheck", e.error_type, f"pool(eval_suite) 경계 검사: {e.message}"
            )
            pool_ok = False
            continue
        if sp:
            pool_ok = False
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"pool {cid[-12:]} 경계 검사 실패: " + "; ".join(sp[:5]),
            )
            continue
        clash = [it["id"] for it in items if it["id"] in plan.pool_items]
        if clash:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"pool 사이에 문항 id 가 겹침 {len(clash)}개(예: {clash[0]})",
            )
        for it in items:
            plan.pool_items.setdefault(it["id"], it)
    # forms.source_mapped — 원천·하위 과제가 과제표(tm-1)에 있음. 표지는 여기서 한 번에 만들어 둠(실패는 모아서 알림)
    if plan.qa and not any(f.item == "inputs.boundary_recheck" for f in plan.failures):
        unmapped: dict[tuple[str, str | None], int] = {}
        try:
            plan.rows, plan.docs = FM.build_rows(
                [(r, c, d) for r, c, d, _ in plan.qa], rules, limit=p.limit, unmapped=unmapped
            )
        except ValueError as e:
            plan.fail("inputs.boundary_recheck", "input_invalid", f"qa 입력: {e}")
        except Fail as e:
            plan.fail("inputs.boundary_recheck", e.error_type, e.message)
        if unmapped:
            listing = ", ".join(
                f"{s}·{sub or '(하위 과제 없음)'} {n}건"
                for (s, sub), n in sorted(unmapped.items(), key=str)[:6]
            )
            plan.fail(
                "forms.source_mapped",
                "forms_source_unmapped",
                f"과제표 {rules.task_map} 에 없는 원천·하위 과제의 기록이 있습니다({listing}) — 이 원천은 표지 단계의 입력에서 빼거나 규칙 판(tm-2)을 계약 회차에서 정합니다",
            )
    allp = [(r, c, d, m) for r, c, d, m in plan.qa + plan.pool]
    rv = revoked_problems(root, [c for _r, c, _d, _m in allp])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    for role, _c, _d, m in allp:
        if rights_of(m)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"입력 `{role}` 산출물 `{m.get('name')}` 의 rights.evaluate = deny",
            )
    if not pool_ok and plan.pool:
        plan.notes.append("pool 경계 검사에 실패해 시트는 만들지 못합니다")


def _read_judgments(plan: FormsPlan, ic: Any) -> None:
    if ic.judgments_path is None:
        plan.fail(
            "judgments.pinned",
            "param_invalid",
            "item_forms.judgments_path(채운 확인 양식의 자리)가 없습니다 — 사람이 config 에 적습니다",
        )
        return
    path = Path(ic.judgments_path)
    path = path if path.is_absolute() else Path.cwd() / path
    try:
        plan.judgments_raw = path.read_bytes()
    except OSError as e:
        plan.fail(
            "judgments.pinned",
            "input_missing",
            f"채운 확인 양식을 읽지 못합니다: {ic.judgments_path} — {e}",
        )
        return
    got = sha256_bytes(plan.judgments_raw)
    if ic.judgments_sha256 != got:
        plan.fail(
            "judgments.pinned",
            "judgments_pin_mismatch",
            f"양식 파일의 sha256 이 설정에 적은 값과 다릅니다(설정 {str(ic.judgments_sha256)[:12] if ic.judgments_sha256 else '없음'} → 지금 파일 {got}) — 양식이 맞다면 설정의 judgments_sha256 을 이 값으로 바꿉니다",
        )
        return
    try:
        text = plan.judgments_raw.decode("utf-8")
    except UnicodeDecodeError as e:
        plan.fail(
            "judgments.matches_sheet", "judgments_mismatch", f"양식이 UTF-8 이 아닙니다 — {e}"
        )
        return
    rows, probs = FC.parse_judgments(text)
    if probs:
        plan.fail(
            "judgments.matches_sheet", "judgments_mismatch", "양식 구조: " + "; ".join(probs[:3])
        )
        return
    plan.judgments_rows = rows


def _precheck_formcheck(plan: FormsPlan, p: EvalParams, root: Path, is_sample: bool) -> None:
    rules = FR.rules()
    if p.forms is None or p.sheet is None:
        plan.fail(
            "forms.params_consistent",
            "param_invalid",
            "formcheck 에는 입력 forms(item_forms)·sheet(form_sheet)가 필요합니다",
        )
        return
    if p.item_forms is None:
        plan.fail(
            "forms.params_consistent",
            "param_invalid",
            "formcheck 에는 설정 item_forms(config eval.item_forms — 기준·양식 자리)가 필요합니다",
        )
        return
    try:
        plan.forms_dir, plan.forms_m = read_input(root, "forms", p.forms, ("item_forms",))
        plan.sheet_dir, plan.sheet_m = read_input(root, "sheet", p.sheet, ("form_sheet",))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return
    for role, d, m in (
        ("forms", plan.forms_dir, plan.forms_m),
        ("sheet", plan.sheet_dir, plan.sheet_m),
    ):
        try:
            why = sample_problem(m, d, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    plan.forms_header, plan.forms_rows, fp = forms_boundary(plan.forms_dir)
    if fp:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "forms(item_forms) 경계 검사 실패: " + "; ".join(fp[:5]),
        )
    plan.sheet_header, _rows, plan.sheet_keys, sp = sheet_boundary(plan.sheet_dir)
    if sp:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "sheet(form_sheet) 경계 검사 실패: " + "; ".join(sp[:5]),
        )
    if not fp and not sp:
        rk = rule_known_problems(plan.forms_header, rules)
        if rk:
            plan.fail("forms.rule_known", "forms_rule_unknown", "; ".join(rk))
        if plan.sheet_header.get("forms_content_id") != p.forms.content_id:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"시트가 다른 표지 산출에서 나왔습니다(시트의 forms_content_id {str(plan.sheet_header.get('forms_content_id'))[-12:]} ≠ 입력 forms {p.forms.content_id[-12:]})",
            )
    rv = revoked_problems(root, [p.forms.content_id, p.sheet.content_id])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    _read_judgments(plan, p.item_forms)
    if plan.judgments_rows and plan.sheet_keys:
        mism, unfilled = FC.judgment_problems(plan.judgments_rows, plan.sheet_keys, rules)
        if mism:
            plan.fail(
                "judgments.matches_sheet",
                "judgments_mismatch",
                f"양식의 행이 시트와 다릅니다(시트 {str(p.sheet.content_id)[-12:]}) — {mism}",
            )
        elif unfilled:
            plan.fail("judgments.filled", "judgments_unfilled", unfilled)


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def _load_inputs(
    root: Path, refs: Sequence[Mapping[str, Any]]
) -> tuple[list[tuple[str, str, Path]], list[str]]:
    dirs, miss = [], []
    for r in refs:
        d = _find_dir(root, r["content_id"])
        if d is None:
            miss.append(r["content_id"][-12:])
        else:
            dirs.append(("qa", r["content_id"], d))
    return dirs, miss


def item_forms_problems(art: Path, params: Mapping[str, Any], root: Path) -> list[str]:
    rules = FR.rules()
    header, rows, probs = forms_boundary(art)
    if header:
        probs += [f"forms.rule_known: {s}" for s in rule_known_problems(header, rules)]
    if probs and not rows and not header:
        return probs
    # forms.covers_suite(생산자 몫) · eval.forms_recompute — 입력 qa 에서 처음부터 다시 만들어 같음
    dirs, miss = _load_inputs(root, params.get("qa") or [])
    if miss:
        probs.append(
            f"eval.forms_recompute: 입력 qa 산출물 {miss} 를 출력 루트에서 찾지 못해 다시 셈하지 못함"
        )
    else:
        try:
            exp_rows, exp_docs = FM.build_rows(dirs, rules, limit=params.get("limit"))
        except (ValueError, FR.UnmappedSource, Fail) as e:
            probs.append(f"eval.forms_recompute: 입력에서 다시 만들지 못함 — {e}")
        else:
            got_ids, want_ids = {r.get("item_id") for r in rows}, {r["item_id"] for r in exp_rows}
            if got_ids != want_ids:
                probs.append(
                    f"forms.covers_suite: 줄이 입력 기록과 1:1 이 아님(빠진 {len(want_ids - got_ids)}·남는 {len(got_ids - want_ids)})"
                )
            if rows != exp_rows:
                probs.append("eval.forms_recompute: 입력에서 다시 만든 표지 줄이 산출과 다름")
            if header and header.get("inputs") != exp_docs:
                probs.append("eval.forms_recompute: 머리 inputs 가 다시 만든 것과 다름")
            blob = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + json.dumps(
                header, ensure_ascii=False
            )
            for _r, _c, d in dirs:
                leak = _text_leak(d, blob)
                if leak:
                    probs.append(
                        f"eval.forms_no_text: 표지 산출에 입력 글(질문·보기)이 있음 — {leak}"
                    )
                    break
    probs += absolute_path_problems(art, machine_roots(), check="eval.no_absolute_paths")
    probs += common_artifact_problems(art, ROLE_MEASURES["item_forms"])
    return probs


def _text_leak(d: Path, blob: str) -> str | None:
    """입력 qa 의 질문·보기 글(6자 이상)이 표지 산출 글에 그대로 들어 있나 — 있으면 문제 글."""
    for r in FM.iter_qa(d):
        pr = r["prompt"]
        for s in [pr.get("question") or "", *[o["text"] for o in pr["options"]]]:
            s = s.strip()
            if len(s) >= 6 and s in blob:
                return f"기록 {r['id'][:40]} 의 글이 표지 칸에 있음"
    return None


def _forms_dir_of(root: Path, cid: Any) -> Path | None:
    return _find_dir(root, cid) if isinstance(cid, str) else None


def _pool_items(
    root: Path, cids: Sequence[str]
) -> tuple[dict[str, dict[str, Any]], list[str], list[str]]:
    """(문항 id → 문항, 못 찾은 content_id, 열린 tier 가 아닌 것 설명)."""
    items: dict[str, dict[str, Any]] = {}
    miss: list[str] = []
    sealed: list[str] = []
    for cid in cids:
        d = _find_dir(root, cid)
        if d is None:
            miss.append(cid[-12:])
            continue
        try:
            tier = A.read_tier(d)
        except A.AccessDenied as e:
            sealed.append(f"{cid[-12:]}: {e}")
            continue
        if tier not in FM.OPEN_TIERS:
            sealed.append(f"{cid[-12:]}: tier {tier}")
        for it in SC.load_items(d):
            items.setdefault(it["id"], it)
    return items, miss, sealed


def form_sheet_problems(art: Path, params: Mapping[str, Any], root: Path) -> list[str]:
    header, rows, keys, probs = sheet_boundary(art)
    if not header or any(x.startswith("sheet.fields: 시트 파일을 읽지 못함") for x in probs):
        return probs
    if not isinstance(header.get("pool_content_ids"), list):
        return [*probs, "sheet.fields: pool_content_ids 가 목록이 아님"]
    items, miss, sealed = _pool_items(root, header["pool_content_ids"])
    if miss:
        probs.append(f"eval.sheet_pool_open: pool 산출물 {miss} 를 출력 루트에서 찾지 못함")
    if sealed:
        probs.append(
            f"eval.sheet_pool_open: 열린 tier(easy·main)가 아닌 pool 이 있음 — {sealed[:3]}"
        )
    if not miss:
        by_key = {k["row_id"]: k for k in keys}
        for r in rows:
            k = by_key.get(r["row_id"])
            it = items.get(k["item_id"]) if k else None
            if it is None:
                probs.append(f"eval.sheet_pool_open: 시트 행 {r['row_id']} 의 문항이 pool 에 없음")
                break
            if r["question"] != it["prompt"]["question"] or r["options"] != [
                o["text"] for o in it["prompt"]["options"]
            ]:
                probs.append(
                    f"eval.sheet_pool_open: 시트 행 {r['row_id']} 의 글이 pool 문항과 다름"
                )
                break
    if header.get("seed") != params.get("forms_seed", 0) or header.get("per_task") != params.get(
        "sheet_per_task"
    ):
        probs.append(
            "eval.sheet_recompute: sheet.json 의 seed·층 크기가 산출의 resolved params 와 다름"
        )
    fd = _forms_dir_of(root, header.get("forms_content_id"))
    if fd is None:
        probs.append("eval.sheet_recompute: 표지 산출물을 출력 루트에서 찾지 못해 다시 뽑지 못함")
    elif not miss and not sealed:
        fh, frows = FM.load_forms(fd)
        del fh
        r2, k2, s2, _c = FM.draw_sheet(
            frows,
            items,
            seed=int(params.get("forms_seed", 0)),
            per_case=int(params["sheet_per_stratum"]["case"]),
            per_other=int(params["sheet_per_stratum"]["other"]),
            per_task=int(params["sheet_per_task"]),
        )
        if r2 != rows or k2 != keys or s2 != header["strata"]:
            probs.append("eval.sheet_recompute: 표지·pool·시드에서 다시 뽑은 시트가 산출과 다름")
    probs += absolute_path_problems(art, machine_roots(), check="eval.no_absolute_paths")
    probs += common_artifact_problems(art, ROLE_MEASURES["form_sheet"])
    return probs


def form_check_problems(art: Path, params: Mapping[str, Any], root: Path) -> list[str]:
    probs: list[str] = []
    try:
        doc = json.loads((art / "check.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"check.fields: check.json 을 읽지 못함 — {e}"]
    stray = [rel for rel, _ in M.content_files(art) if rel not in CHECK_TOP]
    if stray:
        probs.append(f"check.fields: 선언 밖 파일 {stray[:3]}")
    if not isinstance(doc, dict) or set(doc) != set(FC.CHECK_KEYS):
        return [*probs, f"check.fields: check.json 키가 {list(FC.CHECK_KEYS)} 와 다름"]
    for sect in ("precision", "miss"):
        for src, d in doc[sect].items():
            denom = d["n"] - d["unsure"]
            k = d["yes"] if sect == "precision" else d["found"]
            want = ST.wilson(k, denom) if denom > 0 else None
            ok = (
                (d["est"] is None and d["wilson"] is None)
                if want is None
                else (d["est"] == want[0] and d["wilson"] == [want[1], want[2]])
            )
            if not ok:
                probs.append(
                    f"check.fields: {sect}[{src}] 의 분모(행 수 − 모름)·추정·Wilson 이 다시 셈과 다름"
                )
                break
    sd = _forms_dir_of(root, doc.get("sheet_content_id"))
    if sd is None:
        probs.append(
            "eval.formcheck_recompute: 시트 산출물을 출력 루트에서 찾지 못해 다시 셈하지 못함"
        )
    else:
        _h, _r, keys, sp = sheet_boundary(sd)
        if sp:
            probs.append(
                "eval.formcheck_recompute: 입력 시트 경계 검사 실패 — " + "; ".join(sp[:2])
            )
        elif [j["row_id"] for j in doc["judgments"]] != sorted(k["row_id"] for k in keys):
            probs.append("check.fields: judgments 의 row_id 가 시트 행과 다름")
        else:
            want = FC.tally(
                keys,
                doc["judgments"],
                FR.rules(),
                criteria=doc["criteria"],
                polqa_first=bool(doc["first_round"]),
            )
            got = {k: doc[k] for k in want}
            if got != want:
                diff = sorted(k for k in want if want[k] != got[k])
                probs.append(
                    f"eval.formcheck_recompute: 열쇠·판정에서 다시 센 값이 산출과 다름 — 다른 칸 {diff}"
                )
    probs += absolute_path_problems(art, machine_roots(), check="eval.no_absolute_paths")
    probs += common_artifact_problems(art, ROLE_MEASURES["form_check"])
    return probs


def postcheck(
    art: Path, role: str, params: Mapping[str, Any], root: Path | None = None
) -> list[str]:
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    if role == "item_forms":
        return item_forms_problems(art, params, root)
    if role == "form_sheet":
        return form_sheet_problems(art, params, root)
    if role == "form_check":
        return form_check_problems(art, params, root)
    return [f"eval.role: 모르는 역할 {role!r}"]


# ═══════════════════════════ 산출 ═══════════════════════════


def _measures(role: str, doc: Mapping[str, Any]) -> dict[str, Any]:
    if role == "item_forms":
        h = doc["header"]
        return {
            "eval.forms_counts": {
                "rows": h["rows"],
                "by_source": h["counts"],
                "unmarked": sum(c["unmarked"] for c in h["counts"].values()),
            }
        }
    if role == "form_sheet":
        sh = doc["sheet"]
        return {
            "eval.sheet_strata": {
                "rows": sh["rows"],
                "strata": sh["strata"],
                "short_strata": sorted(
                    k for k, v in sh["strata"].items() if v["drawn"] < v["requested"]
                ),
                "counted": doc["counted"],
            }
        }
    ch = doc["check"]
    return {
        "eval.formcheck_summary": {
            "rows": len(ch["judgments"]),
            "meets": ch["meets"],
            "precision": {k: v["est"] for k, v in ch["precision"].items()},
            "miss": {k: v["est"] for k, v in ch["miss"].items()},
        }
    }


def _commit(
    out: Path,
    *,
    command: str,
    role: str,
    p: EvalParams,
    plan: FormsPlan,
    name: str,
    key: str,
    files: Mapping[str, Any],
    sharded: Mapping[str, Sequence[Any]],
    texts: Mapping[str, str],
    measures_doc: Mapping[str, Any],
    bundle: Mapping[str, Any],
    argv: list[str],
    parents_in_run: Mapping[str, str] | None,
    forms_cid: str | None,
    rights: Mapping[str, str],
) -> Path:
    body = resolved_body(p, command, role, parents_in_run=parents_in_run)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    for rel, doc in files.items():
        FM.write_json(w.path / rel, doc)
    for sub, rows in sharded.items():
        FM.write_sharded(w.path / sub, list(rows))
    for rel, text in texts.items():
        (w.path / rel).parent.mkdir(parents=True, exist_ok=True)
        (w.path / rel).write_text(text, encoding="utf-8")
    M.write_resolved_config(w.path, body=body)
    meas = _measures(role, measures_doc)
    FM.write_json(w.path / M.MEASURES_NAME, meas)
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={},
    )
    FM.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = postcheck(w.path, role, body["params"], input_root(out))
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item=f"postcheck.{role}")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": TYPES[role],
            "provenance_class": "derived",
            "parents": parents_of(p, role, forms_cid=forms_cid),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": ENGINE,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(rights),
            "measures": M.MEASURES_NAME,
        }
    )
    keyindex.record(out, key, final)
    return final


def run_forms(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    names = {**DEFAULT_NAMES, **(bundle.get("outputs") or {})}
    plan = precheck(bundle.get("params") or {}, out, command="forms", names=names)
    if plan.failures:
        raise PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None
    rules = FR.rules()
    cached: dict[str, bool] = {}
    res: dict[str, Any] = {}
    # 1) item_forms
    if plan.hit is not None:
        forms_dir = plan.hit
        cached["item_forms"] = True
    else:
        header = FM.header_doc(plan.rows, plan.docs, rules)
        forms_dir = _commit(
            out,
            command="forms",
            role="item_forms",
            p=p,
            plan=plan,
            name=names["item_forms"],
            key=plan.key,
            files={"forms.json": header},
            sharded={"forms": plan.rows},
            texts={},
            measures_doc={"header": header},
            bundle=bundle,
            argv=argv,
            parents_in_run=None,
            forms_cid=None,
            rights=ALL_ALLOW,  # 글이 없어 원천 권리를 내리지 않음(parents 는 기록, carries 아님)
        )
        cached["item_forms"] = False
    res["item_forms"] = forms_dir.relative_to(out).as_posix()
    forms_m = M.read_manifest(forms_dir) or {}
    forms_cid = str(forms_m["content_id"])
    # 2) form_sheet — pool 이 있을 때만
    if p.pool:
        assert p.item_forms is not None
        skey = derivation_key(
            p, "forms", "form_sheet", engine_versions=plan.engine_versions, forms_cid=forms_cid
        )
        hit, _why = keyindex.lookup(Path(out), skey, tool=TOOL, name=names["form_sheet"])
        if hit is not None and not M.verify_dir(hit):
            sheet_dir, cached["form_sheet"] = hit, True
        else:
            _fh, frows = FM.load_forms(forms_dir)
            ic = p.item_forms
            srows, skeys, strata, counted = FM.draw_sheet(
                frows,
                plan.pool_items,
                seed=p.forms_seed,
                per_case=ic.sheet_per_stratum.case,
                per_other=ic.sheet_per_stratum.other,
                per_task=ic.sheet_per_task,
            )
            sheet = {
                "seed": p.forms_seed,
                "forms_content_id": forms_cid,
                "pool_content_ids": [c for _r, c, _d, _m in plan.pool],
                "strata": strata,
                "guide": FM.GUIDE + "\n" + FM.TYPE_GUIDE,
                "rows": len(srows),
                "per_stratum": {
                    "case": ic.sheet_per_stratum.case,
                    "other": ic.sheet_per_stratum.other,
                },
                "per_task": ic.sheet_per_task,
            }
            sheet_dir = _commit(
                out,
                command="forms",
                role="form_sheet",
                p=p,
                plan=plan,
                name=names["form_sheet"],
                key=skey,
                files={"sheet.json": sheet},
                sharded={"rows": srows, "key": skeys},
                texts={"form/judgments.tsv": FM.judgments_template(skeys)},
                measures_doc={"sheet": sheet, "counted": counted},
                bundle=bundle,
                argv=argv,
                parents_in_run={"item_forms": forms_cid},
                forms_cid=forms_cid,
                rights=rights_min(
                    *[rights_of(m) for _r, _c, _d, m in plan.pool]
                ),  # 글(pool 문항)이 실려 권리가 내려감
            )
            cached["form_sheet"] = False
        res["form_sheet"] = sheet_dir.relative_to(out).as_posix()
    return {**res, "cached": cached}


def run_formcheck(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    names = {**DEFAULT_NAMES, **(bundle.get("outputs") or {})}
    plan = precheck(bundle.get("params") or {}, out, command="formcheck", names=names)
    if plan.failures:
        raise PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None and p.item_forms is not None
    assert p.forms is not None and p.sheet is not None
    if plan.hit is not None:
        return {"form_check": plan.hit.relative_to(out).as_posix(), "cached": {"form_check": True}}
    ic = p.item_forms
    assert ic.judgments_sha256 is not None
    crit = None if ic.criteria is None else ic.criteria.model_dump(mode="json")
    doc = FC.check_doc(
        forms_content_id=p.forms.content_id,
        sheet_content_id=p.sheet.content_id,
        judgments_sha256=ic.judgments_sha256,
        rows=plan.judgments_rows,
        keys=plan.sheet_keys,
        rules=FR.rules(),
        criteria=crit,
        polqa_first=ic.polqa_first,
    )
    final = _commit(
        out,
        command="formcheck",
        role="form_check",
        p=p,
        plan=plan,
        name=names["form_check"],
        key=plan.key,
        files={"check.json": doc},
        sharded={},
        texts={},
        measures_doc={"check": doc},
        bundle=bundle,
        argv=argv,
        parents_in_run=None,
        forms_cid=None,
        rights=ALL_ALLOW,  # 글 없음 — 판정·집계만
    )
    return {"form_check": final.relative_to(out).as_posix(), "cached": {"form_check": False}}


# ═══════════════════════════ 명령 줄 ═══════════════════════════


def _failure_doc(failures: list[Finding], t0: float) -> dict[str, Any]:
    first = failures[0]
    return {
        "state": "failed",
        "error_type": first.error,
        "exit_code": exit_code(first.error),
        "message": first.message,
        "failures": [
            {"item": f.item, "error": f.error, "message": f.message, "recovery": recovery(f.error)}
            for f in failures
        ],
        "cached": {},
        "seconds": round(time.monotonic() - t0, 3),
    }


def cmd_run(command: str, a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        names = {**DEFAULT_NAMES, **(bundle.get("outputs") or {})}
        plan = precheck(raw, out, command=command, names=names)
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            print(f"{TOOL}: 시작 전 검사 통과 — 같은 명령을 --precheck-only 없이 돌립니다")
            return 0
        f0 = plan.failures[0]
        write_json_atomic(
            Path(a.run_dir) / "precheck.json",
            {
                "error_type": f0.error,
                "exit_code": exit_code(f0.error),
                "failures": [
                    {
                        "item": f.item,
                        "error": f.error,
                        "message": f.message,
                        "recovery": recovery(f.error),
                    }
                    for f in plan.failures
                ],
            },
        )
        return exit_code(f0.error)
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status = run_dir / ("status.sample.json" if raw.get("limit") is not None else "status.json")
    try:
        res = (run_forms if command == "forms" else run_formcheck)(bundle, out, argv, t0)
        write_json_atomic(
            status,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        shown = " ".join(f"{k} {v}" for k, v in res.items() if k != "cached")
        print(f"{TOOL}: 끝 — {shown}")
        return 0
    except PrecheckFailed as e:
        write_json_atomic(status, _failure_doc(e.failures, t0))
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        write_json_atomic(status, _failure_doc([Finding(e.item, e.error_type, e.message)], t0))
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = _failure_doc([Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0)
        doc["traceback"] = traceback.format_exc()
        write_json_atomic(status, doc)
        traceback.print_exc()
        return 1
