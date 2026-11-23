# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(M·FF·FM·FQ·HS·QR), 명령 줄 출력
"""`qcsheet`·`qcapply` 명령 — 최종 평가 품질 확인(docs/tools/eval.md §24 · 구현 회차 QC1·QC2).

- qcsheet: 확인할 문항을 원천 칸 그대로 시트로(rows | key | 봉인 범위는 지문 파일) → `qc_sheet`. 봉인 묶음은 입력으로 받지 않는다(§24.3 ①) —
  기출은 열린 반입 산출 + 고정 gate 목록(pbench suite-tune-v0 measure, sha256 고정 기록 대조)으로 짓는다.
- qcapply: 두 판정 파일 + 열람 장부(config 의 경로·sha256) → 채택 규칙 fq-1 → 글 없는 `qc_exclusions`.
CPU·엔진 없음·결정적. 실패는 status.json + 끝 코드(manifest 없음).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import finalqc as FQ
from . import forms as FM
from . import formsflow as FF
from . import heldflow as HF
from . import heldsuite as HS
from . import qcadopt as QA
from . import qcrecheck as QK
from . import qcreview as QR
from . import rules_calc as RC
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import QC_APPLY_KEYS, QC_SHEET_KEYS, EvalParams
from .runtime import (
    ALL_ALLOW,
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    input_root,
    machine_roots,
    read_input,
    revoked_problems,
    rights_min,
    rights_of,
    run_context_paths,
    sha256_bytes,
    write_json_atomic,
)

COMMANDS = ("qcsheet", "qcapply")
ROLE = {"qcsheet": "qc_sheet", "qcapply": "qc_exclusions"}
DEFAULT_NAME = {"qcsheet": "qc-sheet", "qcapply": "qc-exclusions"}
MEASURE = {"qc_sheet": "eval.qcsheet", "qc_exclusions": "eval.qcapply"}
COMMON_TOP = {"manifest.json", "measures.json", "resolved_config.yaml"}
#: 입력 역할 → 받는 타입(여럿 역할은 목록 파라미터)
ROLE_TYPES = {
    "exam_qa": "qa_jsonl",
    "exam_text": "text_jsonl",
    "law_ref": "clean_text_jsonl",
    "held": "held_suite",
    "bench_qa": "qa_jsonl",
    "bench_text": "text_jsonl",
    "judged_sheet": "qc_sheet",
}
SHEET_ROLES = ("exam_qa", "exam_text", "law_ref", "held", "bench_qa", "bench_text")
APPLY_ROLES = ("judged_sheet", "held")
#: 글을 싣는 역할(권리를 내림) — law_ref 는 제어(기록만)
CARRY = ("exam_qa", "exam_text", "held", "bench_qa", "bench_text")
#: 범위 → (필수 역할, 허용 역할) — §24.7 소비 칸
SCOPE_ROLES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "polqa": (frozenset({"exam_qa", "law_ref"}), frozenset({"exam_qa", "exam_text", "law_ref"})),
    "held": (frozenset({"held", "law_ref"}), frozenset({"held", "law_ref"})),
    "bench": (frozenset({"bench_qa"}), frozenset({"bench_qa", "bench_text", "law_ref"})),
}
#: 범위 → (필수 파라미터, 주지 않는 파라미터)
SCOPE_PARAMS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "polqa": (
        ("qc_seed", "gate_ids", "gate_ids_sha256", "final_heldout_sources"),
        ("units", "calc_sample_per_rule"),
    ),
    "held": (("qc_seed",), ("gate_ids", "gate_ids_sha256", "final_heldout_sources", "units")),
    "bench": (
        ("qc_seed", "units"),
        ("gate_ids", "gate_ids_sha256", "final_heldout_sources", "calc_sample_per_rule"),
    ),
}
GATE_MSG = (
    "gate 목록 sha256 {got} 이 고정 기록 {want} 과 다릅니다 — gate 목록이 기준점 때 고정한 것과 다릅니다"
    "(입력 기출 산출물·시드·분할 값이 바뀌었는지 `pmodel show holdout_dev` 와 대조)"
)


@dataclass
class QcPlan:
    command: str
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    inputs: dict[str, list[tuple[str, Path, dict[str, Any]]]] = field(default_factory=dict)
    held_header: dict[str, Any] = field(default_factory=dict)
    sheet_header: dict[str, Any] = field(default_factory=dict)
    sheet_rows: list[dict[str, Any]] = field(default_factory=list)
    sheet_keys: list[dict[str, Any]] = field(default_factory=list)
    review_raw: bytes = b""
    review_lines: list[dict[str, Any]] = field(default_factory=list)
    prompt_sha: str | None = None
    ledger: QR.Ledger | None = None
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: Mapping[str, Any], command: str) -> dict[str, Any]:
    """resolved params 본문 — 이 명령의 칸과 limit 만(값이 있는 것). qcapply 는 판정 파일 경로를 빼고 sha 만(경로 이동은 정체성 밖)."""
    keys = QC_SHEET_KEYS if command == "qcsheet" else QC_APPLY_KEYS
    out = {k: raw.get(k) for k in keys if raw.get(k) is not None}
    if command == "qcapply" and isinstance(out.get("review"), Mapping):
        out["review"] = {
            k: v for k, v in out["review"].items() if k not in ("filled_path", "access_path")
        }
    out["limit"] = raw.get("limit")
    return out


def resolved_body(p: EvalParams, command: str) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE[command],
        "command": command,
        "contract_version": CONTRACT_VERSION,
        "params": identity_params(p.model_dump(mode="json"), command),
        "params_hash_excludes": ["review.filled_path", "review.access_path"]
        if command == "qcapply"
        else [],
        "parents_in_run": {},
    }


def refs_of(p: EvalParams, command: str) -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []
    for role in SHEET_ROLES if command == "qcsheet" else APPLY_ROLES:
        v = getattr(p, role)
        if v is None:
            continue
        out += [(role, r) for r in v] if isinstance(v, list) else [(role, v)]
    return out


def parents_of(p: EvalParams, command: str) -> list[dict[str, str]]:
    return [{"role": role, "content_id": r.content_id} for role, r in refs_of(p, command)]


def derivation_key(p: EvalParams, command: str, *, engine_versions: Mapping[str, str]) -> str:
    body = resolved_body(p, command)
    return M.derivation_key(
        parents=parents_of(p, command),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=FF.ENGINE,
        engine_versions=dict(engine_versions),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([FF.SRC_DIR], FF.REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )


# ═══════════════════════════ 입력 읽기 ═══════════════════════════


def _read_inputs(plan: QcPlan, p: EvalParams, root: Path, roles: Sequence[str]) -> None:
    for role in roles:
        v = getattr(p, role)
        if v is None:
            continue
        refs = v if isinstance(v, list) else [v]
        got = FF._read_art_list(plan, root, role, refs, (ROLE_TYPES[role],), p.limit is not None)  # type: ignore[arg-type]  # noqa: SLF001
        plan.inputs[role] = [(c, d, m) for _r, c, d, m in got]


def records_of(dirs: Sequence[Path]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for d in dirs:
        out += list(HF.iter_rows(d, "records"))
    return out


def docs_of(dirs: Sequence[Path], want: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for d in dirs:
        for x in HF.iter_rows(d, "documents"):
            if str(x.get("id")) in want:
                out[str(x["id"])] = str(x.get("text") or "")
    return out


def gate_list(gate_ids: Mapping[str, Any] | None) -> list[str] | None:
    ex = (gate_ids or {}).get("exam_split") if isinstance(gate_ids, Mapping) else None
    ids = (ex or {}).get("gate_ids") if isinstance(ex, Mapping) else None
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        return None
    return list(ids)


def _dirs(plan_inputs: Mapping[str, Any], role: str) -> list[Path]:
    return [d for _c, d, _m in plan_inputs.get(role) or []]


# ═══════════════════════════ precheck ═══════════════════════════


def _foreign(raw: Mapping[str, Any], p: EvalParams, command: str, plan: QcPlan) -> None:
    allowed = set(QC_SHEET_KEYS if command == "qcsheet" else QC_APPLY_KEYS) | {"limit", "log_level"}
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in allowed and got.get(k) != dflt.get(k))
    if bad:
        plan.fail(
            "qc.params_consistent",
            "param_invalid",
            f"{command} 명령에는 주지 않는 칸이 있습니다 — {bad}(다른 명령의 입력·설정입니다)",
        )


def _units_params(p: EvalParams, plan: QcPlan) -> None:
    us = p.units or []
    names = [u.unit for u in us]
    bad = []
    if len(set(names)) != len(names):
        bad.append(f"단위 이름이 겹침 {names}")
    if len({u.mode for u in us}) > 1:
        bad.append("한 벤치의 단위는 모두 sample 이거나 모두 full 이어야 합니다(정책이 원천 단위)")
    for u in us:
        if u.mode == "sample" and (u.n is None or u.stratified_n is not None):
            bad.append(f"{u.unit}: sample 단위는 n 만 받음")
        if u.mode == "full" and u.n is not None:
            bad.append(f"{u.unit}: full 단위는 n 을 받지 않음(stratified_n 은 선택)")
    nulls = [u.unit for u in us if u.subsets is None]
    if nulls and len(us) > 1:
        bad.append(f"subsets 가 null 인 단위 {nulls} 는 단위가 하나일 때만(모든 기록)")
    seen: dict[str, str] = {}
    for u in us:
        for s in u.subsets or []:
            if s in seen:
                bad.append(f"하위 {s} 가 두 단위({seen[s]}·{u.unit})에 있음")
            seen[s] = u.unit
    for b in bad:
        plan.fail("qc.params_consistent", "param_invalid", f"units: {b}")


def _sheet_params(raw: Mapping[str, Any], p: EvalParams, plan: QcPlan) -> bool:
    if p.scope is None:
        plan.fail(
            "qc.params_consistent",
            "param_invalid",
            "qcsheet 에는 scope(범위 — polqa·held·bench)가 필요합니다",
        )
        return False
    need, forbid = SCOPE_PARAMS[p.scope]
    miss = [k for k in need if getattr(p, k) is None]
    extra = [k for k in forbid if getattr(p, k) is not None]
    if miss or extra:
        plan.fail(
            "qc.params_consistent",
            "param_invalid",
            f"scope = {p.scope}: 빠진 칸 {miss} · 주지 않는 칸 {extra}(config eval.final_qc·holdout 의 값)",
        )
    if p.scope == "bench" and p.units:
        _units_params(p, plan)
    given = {role for role, _r in refs_of(p, "qcsheet")}
    req, allowed = SCOPE_ROLES[p.scope]
    if given - allowed or req - given:
        plan.fail(
            "inputs.scope_roles",
            "input_invalid",
            f"scope = {p.scope} 의 입력 역할이 맞지 않습니다 — 받지 않는 역할 {sorted(given - allowed)} · 빠진 역할 {sorted(req - given)}"
            f"(받는 역할: {sorted(allowed)})",
        )
        return False
    return not miss and not extra


def _precheck_sheet(plan: QcPlan, p: EvalParams, root: Path) -> None:
    _read_inputs(plan, p, root, SHEET_ROLES)
    if any(f.item == "inputs.manifest" for f in plan.failures):
        return
    if p.scope == "polqa":
        ids = gate_list(p.gate_ids)
        if ids is None:
            plan.fail(
                "inputs.gate_ids_fixed",
                "input_invalid",
                "gate_ids 에 exam_split.gate_ids(글 목록)가 없습니다 — pbench suite-tune-v0 의 measure pbench.dev 를 잇습니다",
            )
        elif FQ.sha_ids(ids) != p.gate_ids_sha256:
            plan.fail(
                "inputs.gate_ids_fixed",
                "input_invalid",
                GATE_MSG.format(got=FQ.sha_ids(ids), want=p.gate_ids_sha256),
            )
        srcs = set()
        for d in _dirs(plan.inputs, "exam_qa"):
            for x in HF.iter_rows(d, "records"):
                srcs.add(str(x.get("source")))
        miss = sorted(set(p.final_heldout_sources or []) - srcs)
        if miss:
            plan.fail(
                "inputs.heldout_source_present",
                "input_invalid",
                f"2026 원천 {miss} 의 기록이 exam_qa 입력에 없습니다 — 레시피의 exam_qa 에 2026 반입 산출을 잇습니다",
            )
    elif p.scope == "bench":
        if (
            len(p.bench_qa or []) != 1
        ):  # 역할 bench_qa 가 trainblock 과 함께 여럿 받기로 바뀜(TB1) — bench 범위는 반입 하나 = 시트 하나
            plan.fail(
                "inputs.scope_roles",
                "input_invalid",
                f"scope = bench 의 bench_qa 는 정확히 하나입니다(받은 수 {len(p.bench_qa or [])}) — 벤치마다 run 하나",
            )
        for _c, d, m in plan.inputs.get("bench_qa") or []:
            rt = rights_of(m)
            if not (rt["train"] == "deny" and rt["evaluate"] != "deny"):
                plan.fail(
                    "inputs.bench_eval_only",
                    "input_invalid",
                    f"bench_qa `{m.get('name')}` 는 평가 전용 반입이 아닙니다(rights.train = {rt['train']}, evaluate = {rt['evaluate']}) — 학습 원천을 벤치로 넣지 않습니다",
                )
            subs = {
                str((x.get("metadata") or {}).get("subset")) for x in HF.iter_rows(d, "records")
            }
            for u in p.units or []:
                for s in u.subsets or []:
                    if s not in subs:
                        plan.fail(
                            "inputs.units_known",
                            "param_invalid",
                            f"{u.unit} 단위의 하위 이름 {s} 이 반입 산출에 없습니다 — 반입 하위 이름을 `pmodel show <반입 단계>` 로 보고 설정 eval.final_qc.bench.units 를 맞춥니다",
                        )
    elif p.scope == "held":
        for _c, d, _m in plan.inputs.get("held") or []:
            try:
                plan.held_header = json.loads((d / "held_suite.json").read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                plan.fail("inputs.manifest", "input_invalid", f"held_suite.json 을 읽지 못함 — {e}")
                return
        task = plan.held_header.get("task")
        if task not in FQ.rule().doc["held_tasks"]:
            plan.fail(
                "inputs.scope_roles",
                "input_invalid",
                f"묶음 과제 {task!r} 를 품질 확인 규칙이 모릅니다",
            )
        elif (task == "deadline") != (p.calc_sample_per_rule is not None):
            plan.fail(
                "qc.params_consistent",
                "param_invalid",
                "calc_sample_per_rule(config eval.final_qc.deadline.sample_per_rule)은 기한 계산 묶음에만 주고, 그때는 필수입니다",
            )
    for role in CARRY:
        for _c, _d, m in plan.inputs.get(role) or []:
            if rights_of(m)["evaluate"] == "deny":
                plan.fail(
                    "rights.evaluate_allowed",
                    "rights_action_denied",
                    f"입력 `{role}` 산출물 `{m.get('name')}` 의 rights.evaluate = deny",
                )


def _precheck_apply(plan: QcPlan, p: EvalParams, root: Path) -> None:
    rv = p.review
    if rv is None or all(
        v is None for v in (rv.filled_path, rv.filled_sha256, rv.access_path, rv.access_sha256)
    ):  # 네 칸 모두 비면 판정 전(한쪽만 비면 아래 _read_pin 이 review_mismatch·review_pending)
        plan.fail(
            "inputs.review_matches",
            "review_pending",
            "판정 파일 경로가 비었습니다 — 판정 전에는 이 단계를 돌리지 않습니다",
        )
        return
    if p.judged_sheet is None:
        plan.fail(
            "qc.params_consistent",
            "param_invalid",
            "qcapply 에는 judged_sheet(판정한 시트 qc_sheet)가 필요합니다",
        )
        return
    _read_inputs(plan, p, root, APPLY_ROLES)
    if any(f.item == "inputs.manifest" for f in plan.failures):
        return
    sc, sd, _sm = plan.inputs["judged_sheet"][0]
    header, rows, keys, probs = sheet_boundary(sd)
    if probs:
        plan.fail(
            "inputs.manifest",
            "input_invalid",
            f"판정한 시트가 qc_sheet 경계 검사를 통과하지 못함 — {'; '.join(probs[:3])}",
        )
        return
    r = FQ.rule()
    if header.get("rule") != r.name or header.get("rule_sha256") != r.sha256:
        plan.fail(
            "qc.rule_known",
            "input_invalid",
            f"시트의 규칙 {header.get('rule')}({str(header.get('rule_sha256'))[:12]}) 를 이 eval 이 모릅니다 — 같은 판의 eval 로 시트를 다시 지었는지 확인합니다",
        )
        return
    plan.sheet_header, plan.sheet_rows, plan.sheet_keys = header, rows, keys
    scope = str(header["scope"])
    is_held = scope.startswith("held:")
    if is_held != (p.held is not None):
        plan.fail(
            "qc.params_consistent",
            "param_invalid",
            f"시트 범위 {scope}: held 입력은 held 범위에만, 그때는 필수입니다",
        )
    elif is_held:
        want = [x["content_id"] for x in header.get("inputs") or [] if x.get("role") == "held"]
        if want != [p.held.content_id]:  # type: ignore[union-attr]
            plan.fail(
                "inputs.sheet_suite_match",
                "input_invalid",
                f"시트를 지은 묶음({[w[-12:] for w in want]})과 이번 held({p.held.content_id[-12:]})가 다릅니다",
            )  # type: ignore[union-attr]
        else:
            plan.held_header = json.loads(
                (plan.inputs["held"][0][1] / "held_suite.json").read_text(encoding="utf-8")
            )
    if scope.startswith("bench:") != (p.bench is not None):
        plan.fail(
            "qc.params_consistent",
            "param_invalid",
            f"시트 범위 {scope}: bench(단위 판정 기준)는 bench 범위에만, 그때는 필수입니다",
        )
    _review_matches(plan, p, sc)


def _read_pin(path_s: str | None, sha: str | None, what: str, plan: QcPlan) -> bytes | None:
    if (path_s is None) != (sha is None):
        plan.fail(
            "inputs.review_matches",
            "review_mismatch",
            f"설정의 {what} 경로·sha256 은 함께 적어야 합니다(한쪽만 있음)",
        )
        return None
    if path_s is None:
        plan.fail(
            "inputs.review_matches",
            "review_pending",
            f"{what} 경로가 비었습니다 — 판정 전에는 이 단계를 돌리지 않습니다",
        )
        return None
    path = Path(path_s)
    path = path if path.is_absolute() else Path.cwd() / path
    try:
        raw = path.read_bytes()
    except OSError as e:
        plan.fail(
            "inputs.review_matches",
            "review_mismatch",
            f"설정의 {what}({path_s})을 읽지 못합니다 — {e}",
        )
        return None
    if sha256_bytes(raw) != sha:
        plan.fail(
            "inputs.review_matches",
            "review_mismatch",
            f"설정의 {what}({path_s}) sha256 {sha256_bytes(raw)[:12]} 이 설정 값 {str(sha)[:12]} 과 다릅니다",
        )
        return None
    return raw


def _review_matches(plan: QcPlan, p: EvalParams, sheet_cid: str) -> None:
    rv = p.review
    assert rv is not None
    header, rows, keys = plan.sheet_header, plan.sheet_rows, plan.sheet_keys
    scope = str(header["scope"])
    cid12 = sheet_cid.split(":")[-1][:12]
    stem = f"{scope.replace(':', '-')}-{cid12}"
    sealed = bool(header.get("sealed"))
    r = FQ.rule()
    pre = f"설정의 판정 파일({rv.filled_path})이 시트({cid12})와"
    if rv.filled_path is not None and Path(rv.filled_path).name != f"{stem}.jsonl":
        plan.fail(
            "inputs.review_matches",
            "review_mismatch",
            f"{pre} 파일 이름에서 맞지 않습니다(기대 {stem}.jsonl)",
        )
    if rv.access_path is not None and Path(rv.access_path).name != f"{stem}.access.jsonl":
        plan.fail(
            "inputs.review_matches",
            "review_mismatch",
            f"{pre} 열람 장부 이름에서 맞지 않습니다(기대 {stem}.access.jsonl)",
        )
    raw = _read_pin(rv.filled_path, rv.filled_sha256, "판정 파일", plan)
    acc = _read_pin(rv.access_path, rv.access_sha256, "열람 장부", plan)
    prompt_raw = None
    if rv.filled_path is not None:
        pp = Path(rv.filled_path)
        pp = (pp if pp.is_absolute() else Path.cwd() / pp).with_name(f"{stem}.prompt.txt")
        try:
            prompt_raw = pp.read_bytes()
            plan.prompt_sha = sha256_bytes(prompt_raw)
        except OSError as e:
            plan.fail(
                "inputs.review_matches",
                "review_mismatch",
                f"{pre} 지시문 사본에서 맞지 않습니다 — {stem}.prompt.txt 를 읽지 못함({e})",
            )
    if raw is None or acc is None:
        return
    lines, perr = QR.parse_jsonl(raw, "판정 파일")
    events, aerr = QR.parse_jsonl(acc, "열람 장부")
    for e in perr + aerr:
        plan.fail(
            "inputs.review_matches", "review_mismatch", f"{pre} 줄 꼴에서 맞지 않습니다 — {e}"
        )
    if perr or aerr:
        return
    probs = QR.envelope_problems(
        lines,
        row_ids=[x["row_id"] for x in rows],
        judges=r.judges if rv.judges == 2 else [],
        prompt_sha256=plan.prompt_sha,
    )
    by_row = {x["row_id"]: x for x in rows}
    for x in lines:
        row = by_row.get(str(x.get("row_id")))
        if row is not None:
            probs += QR.fq_line_problems(x, row, r)
    for pr in probs[:20]:
        plan.fail("inputs.review_matches", "review_mismatch", f"{pre} {pr} 에서 맞지 않습니다")
    if len(probs) > 20:
        plan.fail(
            "inputs.review_matches",
            "review_mismatch",
            f"{pre} 그 밖 {len(probs) - 20} 곳에서 맞지 않습니다",
        )
    lg = QR.access_check(events, lines, row_order=[x["row_id"] for x in rows], sealed=sealed)
    for pr in lg.problems[:20]:
        plan.fail("inputs.access_ledger", "review_mismatch", f"열람 장부({rv.access_path}): {pr}")
    plan.ledger = lg
    # review.no_item_text — 봉인 범위 basis = null · 그 밖 ≤ 200자 · 세 파일에 시트 글 20자 이상 연속 일치 0
    bprobs = [b for x in lines for b in QR.basis_problems(x, r, sealed=sealed)]
    wins = QR.window_set(FQ.sheet_strings(rows, keys), r.window)
    hits = QR.text_hits(Path(str(rv.filled_path)).name, raw, wins, r.window)
    hits += QR.text_hits(Path(str(rv.access_path)).name, acc, wins, r.window)
    if prompt_raw is not None:
        hits += QR.text_hits(f"{stem}.prompt.txt", prompt_raw, wins, r.window)
    for h in bprobs[:10] + hits[:10]:
        plan.fail(
            "review.no_item_text",
            "review_text_found",
            f"판정 파일·지시문 사본·열람 장부의 {h} 에 문항 글 또는 허용 밖 근거 글이 있습니다",
        )
    if not probs and not lg.problems and not bprobs and not hits:
        plan.review_raw = raw
        plan.review_lines = lines


def precheck(
    raw_params: dict[str, Any], out: Path, *, command: str, name: str | None = None
) -> QcPlan:
    plan = QcPlan(command=command)
    p = FF._validate(raw_params, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    _foreign(raw_params, p, command, plan)
    root = input_root(out)
    if command == "qcsheet":
        if _sheet_params(raw_params, p, plan):
            _precheck_sheet(plan, p, root)
    else:
        _precheck_apply(plan, p, root)
    cids = [c for xs in plan.inputs.values() for c, _d, _m in xs]
    rv = revoked_problems(root, cids)
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
    plan.engine_versions = FF.zstd_versions()
    plan.key = derivation_key(p, command, engine_versions=plan.engine_versions)
    if name:
        hit, why = keyindex.lookup(Path(out), plan.key, tool=TOOL, name=name)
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
                plan.notes.append(f"같은 derivation_key 의 {ROLE[command]} 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 짓기(qcsheet) ═══════════════════════════


def _held_inputs(
    p: EvalParams, root: Path
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    assert p.held is not None
    d, _m = read_input(root, "held", p.held, ("held_suite",))
    header = json.loads((d / "held_suite.json").read_text(encoding="utf-8"))
    lines, _sp = FM.read_sharded(d, "items")
    try:
        meas = (
            json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8")).get("eval.held_suite")
            or {}
        )
    except (OSError, ValueError):
        meas = {}
    return header, lines, meas


def _ref_dirs(p: EvalParams, root: Path) -> list[tuple[str, Path, dict[str, Any]]]:
    out = []
    for ref in p.law_ref or []:
        d, m = read_input(root, "law_ref", ref, ("clean_text_jsonl",))
        out.append((ref.content_id, d, m))
    return out


def ref_texts_doc(refs: Sequence[tuple[str, Path, Mapping[str, Any]]]) -> dict[str, Any]:
    return {
        "content_ids": [c for c, _d, _m in refs],
        "collected": [str(m.get("created") or "")[:10] or None for _c, _d, m in refs],
    }


def build(p: EvalParams, root: Path) -> FQ.Built:
    r = FQ.rule()
    seed = str(p.qc_seed)

    def dirs(role: str, typ: str) -> list[Path]:
        v = getattr(p, role)
        refs = v if isinstance(v, list) else ([] if v is None else [v])
        return [read_input(root, role, ref, (typ,))[0] for ref in refs]

    def need_docs(recs: Sequence[Mapping[str, Any]], role: str) -> dict[str, str]:
        want = {d for d in (FQ.needs_doc(x) for x in recs) if d}
        docs = docs_of(dirs(role, "text_jsonl"), want) if want else {}
        miss = sorted(want - set(docs))
        if miss:
            raise Fail(
                "input_invalid",
                f"지문이 필요한 기록의 문서 {len(miss)} 개가 글 입력({role})에 없습니다(예 문서 id 앞 {miss[0][:24]}) — 같은 반입의 글 산출을 레시피 {role} 에 잇습니다",
                item="inputs.context_present",
            )
        return docs

    if p.scope == "polqa":
        recs = records_of(dirs("exam_qa", "qa_jsonl"))
        ids = gate_list(p.gate_ids) or []
        gate, held_src = set(ids), set(p.final_heldout_sources or [])
        chosen = [x for x in recs if str(x.get("source")) in held_src or str(x["id"]) in gate]
        b = FQ.build_polqa(
            recs,
            need_docs(chosen, "exam_text"),
            gate_ids=ids,
            heldout_sources=sorted(held_src),
            r=r,
        )
        if b.extra.get("gate_missing"):
            raise Fail(
                "input_invalid",
                f"고정 gate 목록의 문항 {len(b.extra['gate_missing'])} 개가 exam_qa 입력에 없습니다 — 레시피 exam_qa 의 2022~2025 반입 판을 확인합니다",
                item="inputs.gate_ids_fixed",
            )
        return b
    if p.scope == "held":
        header, lines, meas = _held_inputs(p, root)
        task = str(header["task"])
        cr = {str(x["rule_id"]): RC.canonical(x) for x in RC.RULES} if task == "deadline" else None
        bw = ((meas.get("detail") or {}).get("base_window")) if task == "deadline" else None
        try:
            return FQ.build_held(
                header,
                lines,
                held_rule=HS.rule(task).doc,
                calc_rules=cr,
                base_window=bw,
                seed=seed,
                per_rule=p.calc_sample_per_rule,
                r=r,
            )
        except KeyError as e:
            raise Fail(
                "input_invalid",
                f"기한 계산 묶음의 규칙 {e} 을 eval 규칙표 사본({RC.RULE_VERSION})이 모릅니다",
                item="inputs.manifest",
            ) from e
    assert p.bench_qa is not None and p.units is not None
    recs = records_of(dirs("bench_qa", "qa_jsonl"))
    units = [u.model_dump(mode="json") for u in p.units]
    in_unit = [
        x
        for x in recs
        if FQ.unit_of(str((x.get("metadata") or {}).get("subset")), units) is not None
    ]
    return FQ.build_bench(recs, need_docs(in_unit, "bench_text"), units=units, seed=seed, r=r)


def make_docs(p: EvalParams, root: Path) -> dict[str, Any]:
    """시트 문서 묶음 {header, rows, keys, measure, fingerprint|None} — 산출·사후 다시 셈이 같이 씀."""
    r = FQ.rule()
    b = build(p, root)
    rows, keys = FQ.finish(b, str(p.qc_seed))
    full = len(rows)
    rows, keys, units = FQ.truncate(b, rows, keys, p.limit)
    refs = _ref_dirs(p, root)
    header = FQ.header_doc(
        b,
        seed=str(p.qc_seed),
        r=r,
        rows=rows,
        units=units,
        ref_texts=ref_texts_doc(refs),
        inputs=parents_of(p, "qcsheet"),
    )
    fp = None
    if b.sealed:
        texts = (
            str(x.get("text") or "") for _c, d, _m in refs for x in HF.iter_rows(d, "documents")
        )
        fp = FQ.fingerprint(rows, keys, texts, r)
    meas = FQ.measure_doc(
        header,
        rows,
        b,
        fingerprint_windows=None
        if fp is None
        else len(fp) // int(r.doc["fingerprint_prefix_bytes"]),
        limit=p.limit,
        rows_full=full,
    )
    return {
        "header": header,
        "rows": rows,
        "keys": keys,
        "measure": meas,
        "fingerprint": fp,
        "built": b,
    }


# ═══════════════════════════ 경계 검사(생산자 postcheck·소비자 precheck 공용) ═══════════════════════════

SHEET_KEYS = (
    "scope",
    "rule",
    "rule_sha256",
    "seed",
    "sealed",
    "ref_texts",
    "units",
    "pre_excluded_items",
    "rows",
    "rule_rows",
    "calc_rows",
    "inputs",
)
ROW_KEYS = (
    "row_id",
    "source",
    "unit",
    "family",
    "checks",
    "prompt",
    "meta",
)  # 원 문항 id 없음(D2-0571 ② — 대응은 key 에만)
PROMPT_KEYS = ("question", "options", "context", "instruction")
KEY_KEYS = ("row_id", "item_id", "gold", "pre")
UNIT_KEYS = ("source", "mode", "pool", "pre_excluded", "requested", "drawn")
#: rows.meta 의 닫힌 키 집합(벤치 · 떼어 둔 몫 묶음 · 기한 계산 규칙 행) — 정답에서 파생된 표지가 rows 로 새지 않게(D2-0571 ②)
META_KEYS = (
    frozenset({"subset", "kind"}),
    frozenset({"line_tasks"}),
    frozenset({"rule_id", "base_window", "items"}),
)


def sheet_boundary(
    d: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """qc_sheet checks(sheet.fields·jsonl.parse_utf8·text.nfc) — (머리, rows, key, 문제).

    디스크의 rows 줄에는 원 문항 id 가 없다(D2-0571 ②). 돌려주는 rows 는 key 의 item_id 를 이어 붙인 **메모리 보기**(rows·key 의 row_id 순서가
    같을 때만 — 채택·다시 셈 코드가 행의 문항 id 를 씀). 디스크 꼴과 대조할 때는 `disk_rows` 로 그 칸을 뗀다."""
    import re  # noqa: PLC0415
    import unicodedata  # noqa: PLC0415

    probs: list[str] = []
    allowed_top = {"sheet.json", *COMMON_TOP}
    stray = [
        rel
        for rel, _ in M.content_files(d)
        if rel not in allowed_top
        and not rel.startswith(("rows/", "key/"))
        and rel != "leak/fingerprint.bin"
    ]
    if stray:
        probs.append(f"sheet.fields: 선언 밖 파일 {stray[:3]}")
    try:
        header = json.loads((d / "sheet.json").read_text(encoding="utf-8"))
        rows, sp1 = FM.read_sharded(d, "rows")
        keys, sp2 = FM.read_sharded(d, "key")
    except (OSError, UnicodeDecodeError, ValueError, Fail) as e:
        return {}, [], [], [*probs, f"jsonl.parse_utf8: {e}"]
    probs += [f"sheet.fields: {s}" for s in sp1 + sp2]
    if not isinstance(header, dict) or set(header) != set(SHEET_KEYS):
        return (
            {},
            rows,
            keys,
            [*probs, f"sheet.fields: sheet.json 열쇠가 {list(SHEET_KEYS)} 와 다름"],
        )
    pat = re.compile(r"^r\d{5}-[0-9a-f]{6}$")
    for i, x in enumerate(rows, 1):
        if set(x) != set(ROW_KEYS) or set(x.get("prompt") or {}) != set(PROMPT_KEYS):
            probs.append(f"sheet.fields: rows {i}번 열쇠가 다름(정답 칸 없음 — {list(ROW_KEYS)})")
            break
        if not pat.match(str(x["row_id"])) or int(str(x["row_id"])[1:6]) != i:
            probs.append(f"sheet.fields: rows {i}번 row_id 꼴")
            break
        if not isinstance(x.get("meta"), dict) or frozenset(x["meta"]) not in META_KEYS:
            probs.append(
                f"sheet.fields: rows {i}번 meta 열쇠 {sorted(x.get('meta') or {})} 가 닫힌 꼴 밖"
                "({subset, kind} · {line_tasks} · {rule_id, base_window, items})"
            )
            break
    for x in keys:
        if set(x) != set(KEY_KEYS):
            probs.append(f"sheet.fields: key 줄 열쇠가 {list(KEY_KEYS)} 와 다름")
            break
    if [x.get("row_id") for x in rows] != [k.get("row_id") for k in keys]:
        probs.append("sheet.fields: rows·key 의 row_id 순서·집합이 다름")
    else:
        rows = [{**x, "item_id": k.get("item_id")} for x, k in zip(rows, keys, strict=True)]
    units = header.get("units") or {}
    if any(set(u) != set(UNIT_KEYS) for u in units.values()):
        probs.append("sheet.fields: units 칸이 다름")
    elif sum(int(u["drawn"]) for u in units.values()) != len(rows) or header.get("rows") != len(
        rows
    ):
        probs.append("sheet.fields: units drawn 합·rows 가 행 수와 다름")
    if header.get("rule_rows") != sum(1 for x in rows if x.get("family") == "rule") or header.get(
        "calc_rows"
    ) != sum(1 for x in rows if x.get("family") == "calc"):
        probs.append("sheet.fields: rule_rows·calc_rows 가 행에서 다시 센 값과 다름")
    ids = [x.get("item_id") for x in rows]
    if len(set(ids)) != len(ids):
        probs.append("sheet.fields: 문항 id 가 겹침")
    if {x.get("item_id") for x in header.get("pre_excluded_items") or []} & set(ids):
        probs.append("sheet.fields: 선거름으로 뺀 문항이 행에도 있음")
    fp = d / "leak" / "fingerprint.bin"
    if fp.exists() != bool(header.get("sealed")):
        probs.append(
            "sheet.fields: leak/fingerprint.bin 은 봉인 범위에만(있음·없음이 sealed 와 다름)"
        )
    bad_nfc = sum(1 for s in FQ.sheet_strings(rows, keys) if unicodedata.normalize("NFC", s) != s)
    if bad_nfc:
        probs.append(f"text.nfc: NFC 가 아닌 글 {bad_nfc}")
    return header, rows, keys, probs


QC_KEYS = (
    "scope",
    "rule",
    "rule_sha256",
    "sheet_content_id",
    "review",
    "sources",
    "units",
    "checked_ids_sha256",
    "passed_ids_sha256",
    "counts",
)
LINE_KEYS = ("item_id", "source", "unit", "status", "reasons", "judges")
REVIEW_KEYS = ("path", "sha256", "access_path", "access_sha256", "prompt_sha256", "judges")
FREE_TEXT_MAX = 64
#: 64자 넘어도 되는 칸(식별자·경로·해시 — 자유 글이 아님)
LONG_OK = {
    "item_id",
    "path",
    "access_path",
    "sheet_content_id",
    "sha256",
    "access_sha256",
    "prompt_sha256",
    "rule_sha256",
    "checked_ids_sha256",
    "passed_ids_sha256",
}


def _long_strings(obj: Any, key: str = "") -> int:
    if isinstance(obj, str):
        return int(key not in LONG_OK and len(obj) > FREE_TEXT_MAX)
    if isinstance(obj, Mapping):
        return sum(_long_strings(v, str(k)) for k, v in obj.items())
    if isinstance(obj, list):
        return sum(_long_strings(v, key) for v in obj)
    return 0


def qc_boundary(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """qc_exclusions checks(qc.fields·jsonl.parse_utf8·qc.no_text) — (머리, 줄, 문제)."""
    r = FQ.rule()
    probs: list[str] = []
    stray = [
        rel
        for rel, _ in M.content_files(d)
        if rel not in {"qc.json", *COMMON_TOP} and not rel.startswith("rows/")
    ]
    if stray:
        probs.append(f"qc.fields: 선언 밖 파일 {stray[:3]}")
    try:
        qc = json.loads((d / "qc.json").read_text(encoding="utf-8"))
        lines, sp = FM.read_sharded(d, "rows")
    except (OSError, UnicodeDecodeError, ValueError, Fail) as e:
        return {}, [], [*probs, f"jsonl.parse_utf8: {e}"]
    probs += [f"qc.fields: {s}" for s in sp]
    if (
        not isinstance(qc, dict)
        or set(qc) != set(QC_KEYS)
        or set(qc.get("review") or {}) != set(REVIEW_KEYS)
    ):
        return {}, lines, [*probs, "qc.fields: qc.json 열쇠가 다름"]
    codes = set(r.codes("fail")) | set(r.codes("apply")) | set(r.codes("pre"))
    for ln in lines:
        if (
            set(ln) != set(LINE_KEYS)
            or ln.get("status") not in ("passed", "excluded")
            or set(ln.get("reasons") or []) - codes
        ):
            probs.append(
                f"qc.fields: 줄 {ln.get('item_id')} 의 열쇠·status·사유 코드가 닫힌 목록 밖"
            )
            break
        if (ln["status"] == "passed") == bool(ln["reasons"]):
            probs.append(
                f"qc.fields: 줄 {ln.get('item_id')} — 통과 줄은 사유 없음, 제외 줄은 사유 있음"
            )
            break
    if [x.get("item_id") for x in lines] != sorted({x.get("item_id") for x in lines}):
        probs.append("qc.fields: 줄 순서가 문항 id 코드포인트 오름차순·중복 없음이 아님")
    if {str(s.get("policy")) for s in (qc.get("sources") or {}).values()} - {
        "checked_only",
        "drop_failed",
    }:
        probs.append("qc.fields: sources.policy 가 닫힌 값이 아님")
    src: dict[str, list[int]] = {}
    for ln in lines:
        c = src.setdefault(str(ln["source"]), [0, 0, 0])
        c[0] += 1
        c[1 if ln["status"] == "passed" else 2] += 1
    got = {
        k: [v.get("checked"), v.get("passed"), v.get("excluded")]
        for k, v in (qc.get("sources") or {}).items()
    }
    if got != src:
        probs.append("qc.fields: sources 셈이 줄에서 다시 센 값과 다름")
    by_reason: dict[str, int] = {}
    for ln in lines:
        for c in ln["reasons"]:
            by_reason[c] = by_reason.get(c, 0) + 1
    if (qc.get("counts") or {}).get("by_reason") != dict(sorted(by_reason.items())):
        probs.append("qc.fields: counts.by_reason 가 줄에서 다시 센 값과 다름")
    if qc.get("checked_ids_sha256") != FQ.sha_ids([x["item_id"] for x in lines]) or qc.get(
        "passed_ids_sha256"
    ) != FQ.sha_ids([x["item_id"] for x in lines if x["status"] == "passed"]):
        probs.append("qc.fields: checked_ids_sha256·passed_ids_sha256 다시 셈과 다름")
    n_long = _long_strings(qc) + sum(_long_strings(ln) for ln in lines)
    if n_long:
        probs.append(f"qc.no_text: {FREE_TEXT_MAX}자 넘는 자유 글 칸 {n_long}")
    return qc, lines, probs


def _sheet_dir(root: Path, ref: Any) -> Path:
    d, _m = read_input(root, "judged_sheet", ref, ("qc_sheet",))
    return d


def _no_eval_text(art: Path, strings: Any, r: FQ.Rule, *, files: Sequence[str]) -> list[str]:
    wins = QR.window_set(strings, r.window)
    hits: list[str] = []
    for rel in [M.MEASURES_NAME, *files]:
        for f in sorted(art.glob(rel)):
            raw = f.read_bytes()
            if f.suffix == ".zst":
                raw = "".join(
                    json.dumps(x, ensure_ascii=False) + "\n"
                    for x in FM.read_sharded(f.parent.parent, f.parent.name)[0]
                ).encode()
            hits += QR.text_hits(f.relative_to(art).as_posix(), raw, wins, r.window)
    return [f"eval.no_eval_text: 문항 글이 {h} 에 있음" for h in sorted(set(hits))[:5]]


def postcheck(
    art: Path, role: str, params: Mapping[str, Any], root: Path | None = None
) -> list[str]:
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    r = FQ.rule()
    if role == "qc_sheet":
        header, rows, keys, probs = sheet_boundary(art)
        if probs:
            return probs + common_artifact_problems(art, (MEASURE[role],))
        if (
            header.get("rule") != r.name or header.get("rule_sha256") != r.sha256
        ):  # 하류 requires(qcapply)
            probs.append("qc.rule_known: rule·rule_sha256 이 이 eval 의 규칙 파일과 다름")
        try:
            p = EvalParams.model_validate(dict(params))
            again = make_docs(p, root)
        except Fail as e:
            probs.append(
                f"eval.qc_sheet_recheck: 입력에서 다시 짓지 못함 — {e.error_type}: {e.message}"
            )
        except Exception as e:  # noqa: BLE001 — 다시 셈 실패도 검사 실패로 남김
            probs.append(
                f"eval.qc_sheet_recheck: 입력에서 다시 짓지 못함 — {type(e).__name__}: {e}"
            )
        else:
            probs += sheet_recheck(art, p, header, rows, keys, again)
            if p.scope == "polqa" and p.limit is None:
                b = again["built"]
                want = {e["item_id"] for e in b.entries}
                gate = set(gate_list(p.gate_ids) or [])
                have = {x["item_id"] for x in rows}
                if not gate <= have or want != have:
                    probs.append(
                        f"eval.qc_covers_gate: gate {len(gate - have)} · 2026 기록 {len(want - have)} 이 행에 없음"
                    )
        probs += _no_eval_text(art, FQ.sheet_strings(rows, keys), r, files=[])
        probs += absolute_path_problems(art, machine_roots(root), check="eval.no_absolute_paths")
        return probs + common_artifact_problems(art, (MEASURE[role],))
    qc, lines, probs = qc_boundary(art)
    if probs:
        return probs + common_artifact_problems(art, (MEASURE[role],))
    if (
        qc.get("rule") != r.name or qc.get("rule_sha256") != r.sha256
    ):  # 하류 requires(evaluate·heldeval — QC3)
        probs.append("qc.policy_known: rule·rule_sha256 이 이 eval 의 규칙 파일과 다름")
    try:
        p = EvalParams.model_validate(dict(params))
        sd = _sheet_dir(root, p.judged_sheet)
        header, rows, keys, sprobs = sheet_boundary(sd)
        if sprobs:
            raise Fail("input_invalid", "; ".join(sprobs[:3]))
        rel = Path(str((qc.get("review") or {}).get("path")))
        raw = (rel if rel.is_absolute() else Path.cwd() / rel).read_bytes()
        if sha256_bytes(raw) != (qc.get("review") or {}).get("sha256"):
            raise Fail("review_mismatch", "판정 파일 sha256 이 qc.json 기록과 다름")
        held_items = None
        if header["scope"] == "held:deadline":
            _hh, hl, _hm = _held_inputs(p, root)
            held_items = rule_items_of(hl)
        probs += [
            f"eval.qc_recheck: {s}"
            for s in QK.recheck(
                header,
                rows,
                raw,
                rule_doc=r.doc,
                held_rule_items=held_items,
                bench=p.bench.model_dump(mode="json") if p.bench else None,
                qc=qc,
                lines=lines,
                limit=p.limit,
            )
        ]
        probs += _no_eval_text(
            art, FQ.sheet_strings(rows, keys), r, files=["qc.json", "rows/*.zst"]
        )
    except Fail as e:
        probs.append(f"eval.qc_recheck: 다시 셈 재료를 읽지 못함 — {e.error_type}: {e.message}")
    except Exception as e:  # noqa: BLE001
        probs.append(f"eval.qc_recheck: 다시 셈 재료를 읽지 못함 — {type(e).__name__}: {e}")
    probs += absolute_path_problems(art, machine_roots(root), check="eval.no_absolute_paths")
    return probs + common_artifact_problems(art, (MEASURE[role],))


def disk_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """sheet_boundary 가 이어 붙인 item_id 를 뗀 디스크 꼴 rows."""
    return [{k: v for k, v in x.items() if k != "item_id"} for x in rows]


def rule_items_of(lines: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    out: dict[str, set[str]] = {}
    for ln in lines:
        out.setdefault(str((ln.get("src") or {}).get("rule_id")), set()).add(str(ln["id"]))
    return {k: sorted(v) for k, v in sorted(out.items())}


def sheet_recheck(
    art: Path,
    p: EvalParams,
    header: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    keys: Sequence[Mapping[str, Any]],
    again: Mapping[str, Any],
) -> list[str]:
    """eval.qc_sheet_recheck — 입력에서 다시 지은 행·열쇠·머리·지문이 산출과 같음 + 행 순서·row_id 를 따로 다시 셈(정렬 식 독립)."""
    import hashlib  # noqa: PLC0415

    probs: list[str] = []
    if list(again["rows"]) != disk_rows(rows) or list(again["keys"]) != list(keys):
        probs.append(
            f"eval.qc_sheet_recheck: 다시 지은 행·열쇠가 산출과 다름(다시 {len(again['rows'])} · 산출 {len(rows)})"
        )
    if dict(again["header"]) != dict(header):
        diff = sorted(
            k for k in set(header) | set(again["header"]) if header.get(k) != again["header"].get(k)
        )
        probs.append(f"eval.qc_sheet_recheck: 다시 지은 머리가 다름 — 칸 {diff}")
    scope, seed = str(header["scope"]), str(header["seed"])
    keyed = [
        (
            hashlib.sha256(
                ("fqc:" + scope + ":" + seed + ":" + str(x["item_id"])).encode("utf-8")
            ).hexdigest(),
            str(x["item_id"]),
        )
        for x in rows
    ]
    if keyed != sorted(keyed):
        probs.append(
            "eval.qc_sheet_recheck: 행 순서가 sha256(fqc:<범위>:<seed>:<문항 id>) 순이 아님"
        )
    for n, x in enumerate(rows, 1):
        want = "r%05d-%s" % (n, hashlib.sha256(str(x["item_id"]).encode("utf-8")).hexdigest()[:6])  # noqa: UP031
        if x["row_id"] != want:
            probs.append(f"eval.qc_sheet_recheck: {n}번 row_id 가 다시 셈과 다름")
            break
    fp = art / "leak" / "fingerprint.bin"
    if again["fingerprint"] is not None and (
        not fp.is_file() or fp.read_bytes() != again["fingerprint"]
    ):
        probs.append("eval.qc_sheet_recheck: leak/fingerprint.bin 이 다시 셈과 다름")
    try:
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
        if meas.get(MEASURE["qc_sheet"]) != again["measure"]:
            probs.append("eval.qc_sheet_recheck: measure eval.qcsheet 가 다시 셈과 다름")
    except (OSError, ValueError):
        pass
    return probs


# ═══════════════════════════ 산출 ═══════════════════════════


def _commit(
    out: Path,
    w: Any,
    *,
    command: str,
    p: EvalParams,
    plan: QcPlan,
    name: str,
    argv: list[str],
    bundle: Mapping[str, Any],
    meas: Mapping[str, Any],
    rights: Mapping[str, str],
) -> Path:
    role = ROLE[command]
    body = resolved_body(p, command)
    M.write_resolved_config(w.path, body=body)
    FM.write_json(w.path / M.MEASURES_NAME, {MEASURE[role]: meas})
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
    probs = postcheck(w.path, role, p.model_dump(mode="json"), input_root(out))
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item=f"postcheck.{role}")
    assert plan.key is not None
    return w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": name,
            "type": role,
            "provenance_class": "derived",
            "parents": parents_of(p, command),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": FF.ENGINE,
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


def run(command: str, bundle: dict[str, Any], out: Path, argv: list[str]) -> dict[str, Any]:
    role = ROLE[command]
    name = (bundle.get("outputs") or {}).get(role) or DEFAULT_NAME[command]
    plan = precheck(bundle.get("params") or {}, out, command=command, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None
    if plan.hit is not None:
        return {role: plan.hit.relative_to(out).as_posix(), "cached": {role: True}}
    root = input_root(out)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    if command == "qcsheet":
        docs = make_docs(p, root)
        FM.write_json(w.path / "sheet.json", docs["header"])
        FM.write_sharded(w.path / "rows", docs["rows"])
        FM.write_sharded(w.path / "key", docs["keys"])
        if docs["fingerprint"] is not None:
            (w.path / "leak").mkdir(parents=True, exist_ok=True)
            (w.path / "leak" / "fingerprint.bin").write_bytes(docs["fingerprint"])
        carried = [rights_of(m) for rl in CARRY for _c, _d, m in plan.inputs.get(rl) or []]
        final = _commit(
            out,
            w,
            command=command,
            p=p,
            plan=plan,
            name=name,
            argv=argv,
            bundle=bundle,
            meas=docs["measure"],
            rights=rights_min(*carried),
        )
    else:
        r = FQ.rule()
        rv = p.review
        assert rv is not None and plan.ledger is not None
        lines = plan.review_lines
        by_judge: dict[str, dict[str, Any]] = {}
        for x in lines:
            by_judge.setdefault(str(x["judge"]), {})[str(x["row_id"])] = x
        held_items = None
        if plan.sheet_header["scope"] == "held:deadline":
            _hh, hl, _hm = _held_inputs(p, root)
            held_items = rule_items_of(hl)
        review_doc = {
            "path": rv.filled_path,
            "sha256": rv.filled_sha256,
            "access_path": rv.access_path,
            "access_sha256": rv.access_sha256,
            "prompt_sha256": plan.prompt_sha,
            "judges": [
                {"judge": j, "model": next(iter(by_judge[j].values()))["model"]} for j in r.judges
            ],
        }
        lg = plan.ledger
        qc, qlines, meas = QA.apply(
            plan.sheet_header,
            plan.sheet_rows,
            by_judge,
            held_rule_items=held_items,
            bench=p.bench.model_dump(mode="json") if p.bench else None,
            review_doc=review_doc,
            sheet_content_id=p.judged_sheet.content_id,  # type: ignore[union-attr]
            access={
                "events": lg.events,
                "sessions": lg.sessions,
                "rounds_closed": lg.rounds_closed,
            },
            r=r,
            limit=p.limit,
        )
        FM.write_json(w.path / "qc.json", qc)
        FM.write_sharded(w.path / "rows", qlines)
        final = _commit(
            out,
            w,
            command=command,
            p=p,
            plan=plan,
            name=name,
            argv=argv,
            bundle=bundle,
            meas=meas,
            rights=ALL_ALLOW,
        )
    keyindex.record(out, plan.key, final)  # type: ignore[arg-type]
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}


def cmd_run(command: str, a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    role = ROLE[command]
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = precheck(
            raw,
            out,
            command=command,
            name=(bundle.get("outputs") or {}).get(role) or DEFAULT_NAME[command],
        )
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
        res = run(command, bundle, out, argv)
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
        print(f"{TOOL}: 끝 — {role} {res[role]}")
        return 0
    except FF.PrecheckFailed as e:
        write_json_atomic(status, FF._failure_doc(e.failures, t0))  # noqa: SLF001
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        write_json_atomic(status, FF._failure_doc([Finding(e.item, e.error_type, e.message)], t0))  # noqa: SLF001
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = FF._failure_doc(
            [Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0
        )  # noqa: SLF001
        doc["traceback"] = traceback.format_exc()
        write_json_atomic(status, doc)
        traceback.print_exc()
        return 1
