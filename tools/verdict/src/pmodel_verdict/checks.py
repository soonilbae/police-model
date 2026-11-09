# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·J·H·P·R)·계약 오류 이름(Fail)
"""verdict 시작 전·종료 검사(docs/tools/verdict.md §7, 공통 §A5, D2-0048).

- `precheck(raw_params, out, command=…)` — 시작 전 전수 조사. 실패를 한 번에 모아 돌려준다.
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋). 통과해야 manifest 를 쓴다.
  판정 재셈은 `recheck.py`(stats·table·judge 를 import 하지 않음) — 산출 모듈과 따로.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import holdout as H
from . import judge as J
from . import plan as P
from . import prereg as PR
from . import recheck as R
from ._vendor import keyindex
from ._vendor import manifest as M
from .params import HUMAN_VALUES, IMPLEMENTED, VerdictParams
from .runtime import (
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    lineage_has,
    machine_roots,
    read_input,
    revoked_problems,
    sample_problem,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
ENGINE = "builtin"
ENGINE_DISTS = ("numpy",)
#: 명령 → (산출 역할, 산출 타입)
ROLES = {
    "oc": ("oc_table", "oc_table"),
    "prereg": ("preregistration", "preregistration"),
    "judge": ("outcome_record", "outcome_record"),
}
COMMANDS = tuple(ROLES)
MEASURES = (
    "verdict.oc_false_worse_analytic",
    "verdict.oc_false_worse_sim",
    "verdict.oc_false_go",
    "verdict.oc_false_stop",
    "verdict.oc_reps_min",
    "verdict.oc_mcse_max",
    "verdict.oc_fastpath_agreement",
    "verdict.prereg_items",
    "verdict.analysis_code_sha256",
    "verdict.dryrun_verdict",
    "verdict.verdict",
    "verdict.g1_delta",
    "verdict.g1_ci_low",
    "verdict.g1_ci_high",
    "verdict.task_ci_high_min",
    "verdict.trend_slope",
    "verdict.seed_disagree",
    "verdict.midp_disagree",
    "verdict.cross_task_groups",
    "verdict.groups_by_task",
    "verdict.items_by_task",
    "verdict.time_split_check",
)
CACHE_IGNORE = ("log_level",)
#: 없어진·바뀐 키(spine outdated.toml 규칙의 도구 쪽 사본). 판 1 은 비어 있음 — 모르는 키는 schema(extra=forbid)가 막음.
OUTDATED: dict[str, str] = {}
SCORE_FILES = {"gate": "gate.jsonl", "curve": "curve.jsonl", "bpb": "bpb.jsonl"}
DEFAULT_OUTPUTS = {"oc_table": "oc", "preregistration": "prereg", "outcome_record": "verdict"}
OC_CONSUMER_KEYS = (
    "false_worse",
    "audit_demotion",
    "scenarios",
    "false_go",
    "false_stop",
    "mcse_max",
    "fastpath_agreement",
)
#: oc.json 이 만들 때 읽은 config 값(prereg 가 지금 값과 대조)
OC_CONFIG_KEYS = (
    "g1_tasks",
    "g1_task_weight",
    "g1_any_task_negative",
    "pilot_gain_threshold_pp",
    "min_cpt_gain_pp",
    "audit_sample_per_task",
    "audit_max_error_rate",
    "learning_curve_checkpoints",
    "bootstrap_n",
    "trend_rule",
)


@dataclass
class Plan:
    """precheck 결과 — 실행이 이어 쓰는 값."""

    command: str = ""
    params: VerdictParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None
    holdout_dir: Path | None = None
    holdout_m: dict | None = None
    registry: dict | None = None
    view: dict | None = None
    oc_dir: Path | None = None
    oc_m: dict | None = None
    oc_doc: dict | None = None
    prereg_dir: Path | None = None
    prereg_m: dict | None = None
    prereg_doc: dict | None = None
    scores_dir: Path | None = None
    scores_m: dict | None = None
    scores: dict[str, list[dict]] = field(default_factory=dict)

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


def params_for_identity(p: VerdictParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    return d


def resolved_body(p: VerdictParams, command: str) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLES[command][0],
        "command": command,
        "contract_version": CONTRACT_VERSION,
        "params": params_for_identity(p),
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }


def parents_of(p: VerdictParams, command: str) -> list[dict[str, str]]:
    refs = {"oc": ("holdout_ids",), "prereg": ("holdout_ids", "oc"), "judge": ("prereg", "scores")}[
        command
    ]
    return [
        {"role": r, "content_id": getattr(p, r).content_id}
        for r in refs
        if getattr(p, r) is not None
    ]


def derivation_key(p: VerdictParams, command: str, *, engine_versions: dict[str, str]) -> str:
    body = resolved_body(p, command)
    return M.derivation_key(
        parents=parents_of(p, command),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=ENGINE,
        engine_versions=engine_versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )


def oc_config_used(p: VerdictParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    return {k: d[k] for k in OC_CONFIG_KEYS}


# ══════════════════════════ 점수 파일 ══════════════════════════


def read_score_files(d: Path) -> dict[str, list[dict[str, Any]]]:
    """gate·curve·bpb 점수 기록. 파일이 없으면 item_scores_incomplete, 문항 글 칸이 있으면 sealed_text_in_input, JSON 이 아니면 input_invalid."""
    out: dict[str, list[dict[str, Any]]] = {}
    for kind, fname in SCORE_FILES.items():
        f = d / fname
        if not f.is_file():
            raise Fail(
                "item_scores_incomplete",
                f"점수 기록 파일 {fname} 이 없습니다 — 빠진 점수를 오답으로 채우지 않습니다",
                item="input.scores_complete",
            )
        rows = []
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError as e:
                raise Fail(
                    "input_invalid",
                    f"{fname} {n} 번째 줄이 JSON 이 아닙니다 — {e}",
                    item="inputs.manifest",
                ) from e
            if not isinstance(r, dict):
                raise Fail(
                    "input_invalid",
                    f"{fname} {n} 번째 줄이 JSON 객체가 아닙니다",
                    item="inputs.manifest",
                )
            rows.append(r)
        out[kind] = rows
    return out


def text_keys_problem(rows: dict[str, list[dict[str, Any]]]) -> str | None:
    for kind, rs in rows.items():
        bad = J.forbidden_keys_in(rs)
        if bad:
            return f"점수 입력({SCORE_FILES[kind]})에 문항 글 칸이 있습니다: {bad} — 판정 도구는 문항 글 없는 점수 기록만 받습니다"
    return None


# ══════════════════════════ precheck ══════════════════════════


def precheck(
    raw_params: dict[str, Any], out: Path, *, command: str, names: dict[str, str] | None = None
) -> Plan:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존(이 모듈 import 를 싸게)

    plan = Plan(command=command)
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        p = VerdictParams.model_validate(raw_params)
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    if command not in ROLES:
        plan.fail(
            "params.schema", "param_invalid", f"모르는 명령 {command!r} — {', '.join(COMMANDS)}"
        )
        return plan
    pts = list(p.learning_curve_checkpoints)
    if pts != sorted(set(pts)):
        plan.fail(
            "params.schema",
            "param_invalid",
            f"learning_curve_checkpoints 는 오름차순·중복 없음이어야 합니다: {pts}",
        )
    if len(set(p.g1_tasks)) != len(p.g1_tasks):
        plan.fail("params.schema", "param_invalid", f"g1_tasks 에 중복이 있습니다: {p.g1_tasks}")
    need_refs = {
        "oc": ("holdout_ids",),
        "prereg": ("holdout_ids", "oc"),
        "judge": ("prereg", "scores"),
    }[command]
    for r in need_refs:
        if getattr(p, r) is None:
            plan.fail(
                "params.schema",
                "param_invalid",
                f"명령 {command} 는 입력 참조 `{r}` 가 필요합니다(레시피 consumes)",
            )
    for k, allowed in IMPLEMENTED.items():
        v = getattr(p, k)
        if v is not None and v not in allowed:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {v!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(allowed)})",
            )
    for k in HUMAN_VALUES:
        if getattr(p, k) is None:
            plan.fail(
                "params.human_values_set",
                "human_value_missing",
                f"config `{'stop_rule.' + k}` 가 비어 판정식을 등록할 수 없습니다. config.local.yaml 에 `stop_rule.{k}: <값>` 을 적습니다 — 값 목록과 추천은 config 그 키의 주석에 있습니다",
            )
    plan.engine_versions, eprobs = engine_status(ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    if plan.failures:
        return plan
    root = input_root(out)
    _read_inputs(plan, p, command, root)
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
    names = names or {}
    plan.key = derivation_key(p, command, engine_versions=plan.engine_versions)
    nm = names.get(ROLES[command][0])
    if nm:
        hit, why = keyindex.lookup(Path(out), plan.key, tool=TOOL, name=nm)
        if hit is not None:
            probs = M.verify_dir(hit)
            if probs:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 완성본 {hit.relative_to(out)} 이 manifest 와 다릅니다: {probs[0]}",
                )
            else:
                plan.hit = hit
                plan.notes.append(
                    f"같은 derivation_key 의 완성본을 재사용({why}) — {hit.relative_to(out)}"
                )
    return plan


def _read_inputs(plan: Plan, p: VerdictParams, command: str, root: Path) -> None:
    """입력 산출물 읽기·검사. 실패는 plan 에 모은다(앞 입력이 없으면 뒤 검사를 건너뜀)."""
    mans: list[tuple[str, Path, dict]] = []

    def get(role: str, ref: Any, types: tuple[str, ...]) -> tuple[Path, dict] | None:
        try:
            d, m = read_input(root, role, ref, types)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
            return None
        mans.append((role, d, m))
        return d, m

    if command in ("oc", "prereg"):
        got = get("holdout_ids", p.holdout_ids, ("id_registry",))
        if got:
            plan.holdout_dir, plan.holdout_m = got
    if command == "prereg":
        got = get("oc", p.oc, ("oc_table",))
        if got:
            plan.oc_dir, plan.oc_m = got
    if command == "judge":
        got = get("prereg", p.prereg, ("preregistration",))
        if got:
            plan.prereg_dir, plan.prereg_m = got
        got = get("scores", p.scores, ("eval_results",))
        if got:
            plan.scores_dir, plan.scores_m = got
    if plan.failures:
        return
    for role, d, m in mans:  # inputs.not_sample
        try:
            why = sample_problem(m, d, consumer_is_sample=False)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    try:  # upstream.revoked
        probs = revoked_problems(root, [m["content_id"] for _r, _d, m in mans])
    except (OSError, ValueError, KeyError) as e:
        probs = [f"철회 장부를 읽지 못함 — {e}"]
    if probs:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(probs))
    if plan.failures:
        return
    if plan.holdout_dir is not None:
        _read_holdout(plan, p)
    if plan.oc_dir is not None and not plan.failures:
        _read_oc(plan, p)
    if command == "judge" and not plan.failures:
        _read_judge_inputs(plan, p, root)


def _read_holdout(plan: Plan, p: VerdictParams) -> None:
    assert plan.holdout_dir is not None
    try:
        reg, units = H.read_registry(plan.holdout_dir)
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return
    plan.registry = reg
    if reg.get("version") not in H.ACCEPT_VERSIONS or reg.get("purpose") != "study":
        plan.fail(
            "inputs.manifest",
            "input_invalid",
            f"보존 ID 목록이 v0.1 이상의 연구용(purpose = study) 판이 아닙니다(version = {reg.get('version')!r}, purpose = {reg.get('purpose')!r}) — 배선용·v0 판은 사전 등록 대상이 아닙니다",
        )
        return
    plan.view = H.build_view(units, p.g1_tasks)
    sizes = H.group_sizes(plan.view)
    bad = [t for t in sorted(p.g1_tasks) if len(sizes.get(t, [])) < 2]
    if bad:
        plan.fail(
            "inputs.manifest",
            "input_invalid",
            f"보존 ID 목록의 판정 몫에 과제 {bad} 의 단위가 없거나 묶음이 둘 미만입니다(과제 = 단위의 source — 잠정 규칙, docs 참조) — 묶음 단위 구간을 낼 수 없습니다",
        )
        return
    for why in H.split_count_problems(  # D2-0398 감사 V1 · 최종 보존 개수 D2-0407
        plan.view, p.g1_tasks, p.polqa_split.gate, p.polqa_split.reserve
    ):
        plan.fail("inputs.consistent", "input_invalid", why)


def _read_oc(plan: Plan, p: VerdictParams) -> None:
    assert plan.oc_dir is not None
    try:
        plan.oc_doc = R.load_json(plan.oc_dir / "oc.json")
    except (OSError, ValueError) as e:
        plan.fail("inputs.manifest", "input_invalid", f"작동특성 표 oc.json 을 읽지 못함 — {e}")
        return
    doc = plan.oc_doc
    why = PR.reps_problem(doc)
    if why:
        plan.fail(
            "inputs.consistent",
            "prereg_incomplete",
            why + " — `verdict oc` 를 하한 이상으로 다시 돌립니다",
        )
    used = doc.get("config_used")
    if used != oc_config_used(p):
        diff = sorted(
            k
            for k in set(used or {}) | set(OC_CONFIG_KEYS)
            if (used or {}).get(k) != oc_config_used(p).get(k)
        )
        plan.fail(
            "inputs.consistent",
            "input_invalid",
            f"작동특성 표가 지금 config 로 만든 것이 아닙니다 — 다른 값: {diff}. `verdict oc` 를 다시 돌립니다",
        )
    held = (plan.holdout_m or {}).get("content_id")
    if held and held not in [i.get("content_id") for i in doc.get("inputs", [])]:
        plan.fail(
            "inputs.consistent",
            "input_invalid",
            "작동특성 표가 이 보존 ID 목록(content_id)으로 만든 것이 아닙니다 — `verdict oc` 를 같은 보존 ID 목록으로 다시 돌립니다",
        )
    if plan.view is not None:
        shape = {
            t: {"items": sum(sz), "groups": len(sz)} for t, sz in H.group_sizes(plan.view).items()
        }
        got = {
            t: {"items": v["items"], "groups": v["groups"]}
            for t, v in (doc.get("task_shape") or {}).items()
        }
        if shape != got:
            plan.fail(
                "inputs.consistent",
                "input_invalid",
                "작동특성 표의 과제별 문항·묶음 수가 보존 ID 목록과 다릅니다 — `verdict oc` 를 다시 돌립니다",
            )


def _read_judge_inputs(plan: Plan, p: VerdictParams, root: Path) -> None:
    assert plan.prereg_dir is not None and plan.scores_dir is not None
    try:
        plan.prereg_doc = R.load_json(plan.prereg_dir / "prereg.json")
    except (OSError, ValueError) as e:
        plan.fail("inputs.manifest", "input_invalid", f"사전 등록 prereg.json 을 읽지 못함 — {e}")
        return
    try:
        plan.scores = read_score_files(plan.scores_dir)
    except Fail as e:
        plan.fail(
            e.item
            if e.item in ("input.scores_complete", "inputs.manifest")
            else "input.no_item_text",
            e.error_type,
            e.message,
        )
        return
    why = text_keys_problem(plan.scores)
    if why:
        plan.fail("input.no_item_text", "sealed_text_in_input", why)
        return
    try:
        mism = prereg_intact_problems(plan, p, root)
    except (KeyError, TypeError, AttributeError) as e:
        plan.fail(
            "inputs.manifest",
            "input_invalid",
            f"사전 등록 prereg.json 이 틀을 갖추지 못했습니다(칸 {e}) — 사전 등록을 `verdict prereg` 로 다시 만듭니다",
        )
        return
    if mism:
        plan.fail(
            "prereg.intact",
            "prereg_mismatch",
            "사전 등록 뒤 바뀐 것: "
            + "; ".join(mism)
            + " — 판정하지 않습니다. 판정 시험을 이미 열었는지는 `pmodel status --stage <판정 시험 단계>`(봉인 사용 기록)로 봅니다. "
            "열기 전이면 `pmodel run prereg`(새 사전 등록 — 변경 기록 칸에 이유) → `pmodel decide`(서명) → 다시. 연 뒤라면 등록된 판으로 되돌려 판정합니다 "
            "(코드는 prereg.json 의 repo_commit 과 analysis_code_sha256, 값은 그 산출물의 config 사본). 결과를 본 뒤 기준을 바꾸지 않습니다",
        )
        return
    try:
        miss = scores_missing(plan, p)
    except (KeyError, TypeError, AttributeError) as e:
        plan.fail(
            "inputs.manifest",
            "input_invalid",
            f"점수 기록 또는 사전 등록의 틀이 맞지 않습니다(칸 {e})",
        )
        return
    if miss:
        plan.fail("input.scores_complete", "item_scores_incomplete", miss)
        return
    # D2-0398 ① — 시점 분리 표시가 모든 판정 몫 문항에 있어야 함(없으면 그 검사를 조용히 건너뛰던 길을 없앰)
    try:
        why_ts = J.time_split_problem(J._items(plan.scores["gate"], "correct"))
    except (J.ScoreError, ValueError, KeyError) as e:
        # 모양 문제는 위 scores_missing 이 먼저 알렸으므로 여기는 안전망
        msg = f"점수 기록의 틀이 맞지 않습니다 — {e}"
        plan.fail("input.scores_complete", "item_scores_incomplete", msg)
        return
    if why_ts:
        plan.fail("input.time_split_marked", "time_split_missing", why_ts)


def scores_missing(plan: Plan, p: VerdictParams) -> str | None:
    """판정 몫 점수의 완결: 사전 등록 id 가 모두 있고(B0 하나·B1 시드 pilot_seeds 개), 곡선 지점마다 B1 이 있음. 없으면 문구."""
    assert plan.prereg_doc is not None
    want = {t: set(ids) for t, ids in plan.prereg_doc["holdout_id_lists"]["gate_once"].items()}
    gate = plan.scores["gate"]
    got: dict[str, set[str]] = {}
    for r in gate:
        got.setdefault(r.get("task"), set()).add(str(r.get("item_id")))
    lost = {t: sorted(want[t] - got.get(t, set()))[:3] for t in want if want[t] - got.get(t, set())}
    if lost:
        return f"판정 몫 문항 점수가 빠졌습니다(사전 등록 id 기준, 과제별 앞 3개): {lost} — 빠진 점수를 오답으로 채우지 않습니다. 실행 실패는 같은 설정으로 다시 재는 것이 먼저입니다"
    try:
        spec = P.spec_from_params(p)
        J.check_rows(gate, "gate")
        J.check_rows(plan.scores["curve"], "curve")
        J.check_rows(plan.scores["bpb"], "bpb")
        items = J._items(gate, "correct")
        seeds = J._seeds_of(items, None)
        if len(seeds) != spec.pilot_seeds:
            return f"B1 시드 수 {len(seeds)} ≠ 사전 등록 {spec.pilot_seeds}"
        citems = J._items(plan.scores["curve"], "correct")
        for pt in spec.checkpoints:
            J._seeds_of(citems, pt)
        bitems = J._items(plan.scores["bpb"], "bpb")
        if {i for i, it in bitems.items()} != {i for i in items}:
            return "정답 BPB 점수의 문항 집합이 판정 몫 점수와 다릅니다"
    except (J.ScoreError, ValueError) as e:
        return f"점수 기록이 모자라거나 모양이 틀립니다 — {e}"
    return None


def prereg_intact_problems(plan: Plan, p: VerdictParams, root: Path) -> list[str]:
    """`prereg.intact`: 지금 분석 모듈 sha256 · 지금 config 값 · 점수의 문항 id 집합 · 점수 계보가 사전 등록과 하나라도 다르면 목록."""
    assert plan.prereg_doc is not None and plan.scores_m is not None
    doc = plan.prereg_doc
    out: list[str] = []
    now = P.analysis_modules()
    if P.analysis_code_sha256(now) != doc.get("analysis_code_sha256"):
        reg = {m["path"]: m["sha256"] for m in doc.get("analysis_modules", [])}
        changed = [m["path"] for m in now if reg.get(m["path"]) != m["sha256"]]
        out.append(f"분석 코드 sha256({', '.join(changed) or '모듈 목록'})")
    out += P.snapshot_diff(P.config_snapshot(p), doc.get("config_snapshot", {}))
    want = {t: set(ids) for t, ids in doc["holdout_id_lists"]["gate_once"].items()}
    got: dict[str, set[str]] = {}
    for r in plan.scores["gate"]:
        got.setdefault(r.get("task"), set()).add(str(r.get("item_id")))
    extra = {t: sorted(got[t] - want.get(t, set()))[:3] for t in got if got[t] - want.get(t, set())}
    if extra:
        out.append(f"사전 등록에 없는 문항이 점수에 있음(과제별 앞 3개 {extra})")
    held = doc.get("holdout_ids_content_id")
    if not lineage_has(root, [plan.scores_m["content_id"]], held):
        out.append(
            "점수 → 문항 묶음 → 보존 ID 목록 계보가 사전 등록의 보존 ID 목록(content_id)으로 이어지지 않음"
        )
    return out


# ══════════════════════════ 종료 검사 ══════════════════════════


def _read_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def postcheck(
    art: Path,
    role: str | None = None,
    *,
    params: VerdictParams | None = None,
    plan: Plan | None = None,
    fresh: bool = False,
) -> list[str]:
    """산출물 하나의 종료 검사. 앞에 붙은 이름이 tool.toml [[produces]].postcheck 의 검사 이름이다.

    role = oc | prereg | verdict. 비우면 resolved_config 본문의 role. fresh = 방금 만든 산출물(분석 모듈 바이트도 지금 파일과 대조).
    """
    art = Path(art)
    probs: list[str] = []
    if role is None or params is None:
        try:
            rc = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)
            role = role or rc["body"]["role"]
            if params is None:
                params = VerdictParams.model_validate(rc["body"]["params"])
        except (M.ManifestError, ValueError, KeyError) as e:
            return [f"artifact.resolved_config: resolved_config 를 읽지 못함 — {e}"]
    assert role is not None and params is not None
    if role == "oc_table":
        probs += _oc_problems(art, params, plan)
    elif role == "preregistration":
        probs += _prereg_problems(art, params, plan, fresh)
    elif role == "outcome_record":
        probs += _verdict_problems(art, params, plan)
    else:
        return [f"verdict.role: 모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, machine_roots(), check="verdict.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs


def _oc_problems(art: Path, p: VerdictParams, plan: Plan | None) -> list[str]:
    try:
        doc = _read_json(art / "oc.json")
    except (OSError, ValueError) as e:
        return [f"oc.shape: oc.json 을 읽지 못함 — {e}"]
    probs = R.oc_problems(doc)
    miss = [k for k in OC_CONSUMER_KEYS if doc.get(k) is None]
    if miss:
        probs.append(f"oc.consumer_fields: 소비자(prereg)가 읽는 칸이 없음 {miss}")
    ids = [i.get("content_id") for i in doc.get("inputs", [])]
    if p.holdout_ids is not None and p.holdout_ids.content_id not in ids:
        probs.append("verdict.oc_inputs_match: oc.json inputs 에 보존 ID 목록 content_id 가 없음")
    if doc.get("config_used") != oc_config_used(p):
        probs.append("verdict.oc_inputs_match: oc.json config_used 가 이 실행의 config 값과 다름")
    return probs


def _prereg_problems(art: Path, p: VerdictParams, plan: Plan | None, fresh: bool) -> list[str]:
    try:
        doc = _read_json(art / "prereg.json")
    except (OSError, ValueError) as e:
        return [f"prereg.shape: prereg.json 을 읽지 못함 — {e}"]
    probs = R.prereg_problems(art, doc, fresh_base=SRC_DIR if fresh else None)
    inc = PR.incomplete_items(doc)
    probs += [f"prereg.shape: {x}" for x in inc]
    sha = doc.get("analysis_code_sha256")
    if not (isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)):
        probs.append("prereg.freeze_fields: analysis_code_sha256 이 hex 64자가 아님")
    if not doc.get("analysis_modules"):
        probs.append("prereg.freeze_fields: analysis_modules 가 비었음")
    if not isinstance(doc.get("config_snapshot"), dict) or not doc["config_snapshot"]:
        probs.append("prereg.freeze_fields: config_snapshot 이 비지 않은 표가 아님")
    if "dryrun" not in doc:
        probs.append("prereg.freeze_fields: dryrun 칸이 없음")
    if doc.get("config_snapshot") != P.config_snapshot(p):
        probs.append(
            "verdict.analysis_code_recompute: config_snapshot 이 이 실행의 config 값과 다름"
        )
    if p.oc is not None and doc.get("oc_table_content_id") != p.oc.content_id:
        probs.append("verdict.analysis_code_recompute: oc_table_content_id 가 입력 oc 와 다름")
    if p.holdout_ids is not None and doc.get("holdout_ids_content_id") != p.holdout_ids.content_id:
        probs.append(
            "verdict.analysis_code_recompute: holdout_ids_content_id 가 입력 보존 ID 목록과 다름"
        )
    return probs


def _verdict_problems(art: Path, p: VerdictParams, plan: Plan | None) -> list[str]:
    try:
        rec = _read_json(art / "record.json")
    except (OSError, ValueError) as e:
        return [f"judged.shape: record.json 을 읽지 못함 — {e}"]
    probs = R.record_shape_problems(rec)
    if probs and any(x.startswith("judged.shape: record.json 키 없음") for x in probs):
        return probs
    if p.prereg is not None and rec.get("prereg_content_id") != p.prereg.content_id:
        probs.append(
            f"judged.prereg_lineage: record.prereg_content_id {rec.get('prereg_content_id')} ≠ 입력 prereg {p.prereg.content_id}"
        )
    mp = art / M.MANIFEST_NAME
    if mp.is_file():
        parents = [x["content_id"] for x in (M.read_manifest(art) or {}).get("parents", [])]
        if rec.get("prereg_content_id") not in parents:
            probs.append("judged.prereg_lineage: manifest parents 에 사전 등록 산출물이 없음")
    try:
        if plan is not None and plan.scores:
            scores = plan.scores
        else:
            root = input_root(art.parents[2])
            assert p.scores is not None and p.prereg is not None
            _sd, _sm = read_input(root, "scores", p.scores, ("eval_results",))
            read_input(
                root, "prereg", p.prereg, ("preregistration",)
            )  # 입력이 승인 판으로 풀리는지·content_id 가 같은지만 확인
            scores = read_score_files(_sd)
        cfg = {
            "tasks": sorted(p.g1_tasks),
            "weight_mode": p.g1_task_weight,
            "worse_mode": p.g1_any_task_negative,
            "stop_threshold_pp": float(p.pilot_gain_threshold_pp),
            "trend_rule": p.trend_rule,
            "checkpoints": [float(x) for x in p.learning_curve_checkpoints],
            "n_boot": p.bootstrap_n,
            "pilot_seeds": p.pilot_seeds,
            "subject_subscores": p.polqa_subject_subscores,
        }
        new = R.recompute_judgement(
            scores["gate"],
            scores["curve"],
            scores["bpb"],
            cfg,
            str(rec["prereg_content_id"]),
            str(rec.get("test_id", "")),
        )
        probs += [f"verdict.recheck: {d}" for d in R.compare_record(rec, new, cfg["tasks"])]
    except (Fail, KeyError, ValueError, TypeError, AssertionError, OSError) as e:
        probs.append(f"verdict.recheck: 독립 재셈을 하지 못함 — {type(e).__name__}: {e}")
    return probs
