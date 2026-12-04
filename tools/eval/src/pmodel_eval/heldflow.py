# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(M·FF·FM·HS), 명령 줄 출력
"""`heldsuite` 명령 — 시작 전 검사·산출·종료 검사·명령 줄(docs/tools/eval.md §21.3 · 구현 회차 H1·H2).

보존 목록(판 고정) + 재료 입력 → 떼어 둔 몫 평가 묶음 `held_suite`(과제 하나). CPU·엔진 없음·결정적(seed 는 표본 규칙의 입력).
실패는 status.json + 끝 코드(데이터 실패 held_empty·held_short·held_input_mismatch 는 끝 코드 2, manifest 없음).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import time
import traceback
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import calctasks as CT
from . import forms as FM
from . import formsflow as FF
from . import heldcalc as HC
from . import heldissue as HI
from . import heldsrc as H
from . import heldsrc_review as RV
from . import heldsuite as HS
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
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    input_root,
    iter_jsonl_zst,
    machine_roots,
    read_input,
    revoked_problems,
    rights_min,
    rights_of,
    run_context_paths,
    shard_files,
    write_json_atomic,
)

COMMAND = "heldsuite"
ROLE = "held_suite"
TYPE = "held_suite"
DEFAULT_NAME = "held-suite"
MEASURES = ("eval.held_suite",)
TOP = {"held_suite.json", "manifest.json", "measures.json", "resolved_config.yaml"}
#: heldsuite 에 맞지 않는 칸(값이 있으면 param_invalid) — evaluate·forms·formcheck 의 입력·설정
FOREIGN = (
    "suite",
    "model",
    "model_native",
    "shots",
    "fewshot_k",
    "position",
    "bootstrap_n",
    "forms",
    "qc",
    "qa",
    "pool",
    "sheet",
    "item_forms",
)
HELD_KEYS = ("task", "seed", "size", "strata", *HS.ROLE_TYPES, "deadline", "rule_calc")
REGISTRY_VERSIONS = ("v0.1", "v1")


@dataclass
class HeldPlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    #: 역할 → [(content_id, 폴더, manifest)] (하나짜리 역할도 목록)
    inputs: dict[str, list[tuple[str, Path, dict[str, Any]]]] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)  # law_qa content_id → 원천 이름
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


#: H2 가 더한 칸 — 값이 있을 때만 정체성에 듦(H1 과제 case·law_basis·prec_articles 의 resolved params 본문은 H1 과 같은 키)
H2_KEYS = (
    "issue_qa",
    "passage",
    "exclude_suite",
    "calc_sft",
    "calc_rl",
    "calc_sheet",
    "deadline",
    "rule_calc",
)


def identity_params(raw: Mapping[str, Any]) -> dict[str, Any]:
    """resolved params 본문 — heldsuite 칸과 limit 만(evaluate·forms 칸이 바뀌어도 이 산출의 정체성은 그대로).
    rule_calc.per_rule_max(trainset 의 학습 과제 상한 — 이 도구는 쓰지 않음)는 뺌: trainset 상한을 바꿔도 평가 묶음 정체성은 그대로."""
    out = {
        k: raw.get(k) for k in (*HELD_KEYS, "limit") if k not in H2_KEYS or raw.get(k) is not None
    }
    rc = out.get("rule_calc")
    if isinstance(rc, Mapping):
        out["rule_calc"] = {k: v for k, v in rc.items() if k != "per_rule_max"}
    return out


def resolved_body(p: EvalParams) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": identity_params(p.model_dump(mode="json")),
        "params_hash_excludes": [],
        "parents_in_run": {},
    }


def refs_of(p: EvalParams) -> list[tuple[str, Any]]:
    """(역할, 참조) — 역할 순서 = ROLE_TYPES 순서, 여럿 역할은 목록 순서."""
    out: list[tuple[str, Any]] = []
    for role in HS.ROLE_TYPES:
        v = getattr(p, role)
        if v is None:
            continue
        out += [(role, r) for r in v] if isinstance(v, list) else [(role, v)]
    return out


def parents_of(p: EvalParams) -> list[dict[str, str]]:
    return [{"role": role, "content_id": r.content_id} for role, r in refs_of(p)]


def derivation_key(p: EvalParams, *, engine_versions: Mapping[str, str]) -> str:
    body = resolved_body(p)
    return M.derivation_key(
        parents=parents_of(p),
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
        seed=p.seed,
    )


# ═══════════════════════════ 입력 읽기 ═══════════════════════════


def iter_rows(d: Path, sub: str) -> Iterator[dict[str, Any]]:
    files, probs = shard_files(d, sub)
    if probs:
        raise Fail(
            "input_invalid",
            f"{d.name}: {sub} 샤드 — {'; '.join(probs[:3])}",
            item="inputs.manifest",
        )
    for f in files:
        yield from iter_jsonl_zst(f)


def read_registry(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    head = json.loads((d / "registry.json").read_text(encoding="utf-8"))
    return head, list(iter_rows(d, "units"))


def resolved_input_params(d: Path) -> dict[str, Any]:
    """상류 산출 폴더 resolved_config.yaml 의 params(입력 참조 포함 — mix inputs.producer_config_same 선례)."""
    return dict(
        (M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"] or {}).get("params") or {}
    )


def first_source(d: Path) -> str | None:
    for r in iter_rows(d, "records"):
        return str(r.get("source"))
    return None


# ═══════════════════════════ precheck ═══════════════════════════


def _params_consistent(raw: Mapping[str, Any], p: EvalParams, plan: HeldPlan) -> bool:
    bad = [
        k
        for k in (
            *FOREIGN,
            *QC_ONLY_KEYS,
            *VALIDITY_ONLY_KEYS,
            *PROBE_ONLY_KEYS,
            *TRAINBLOCK_ONLY_KEYS,
            *LEAKPRINT_ONLY_KEYS,
        )
        if raw.get(k) is not None
    ]
    if raw.get("fewshot_seed") is not None:
        bad.append("fewshot_seed")
    if raw.get("forms_seed") not in (None, 0):
        bad.append("forms_seed")
    if bad:
        plan.fail(
            "held.params_consistent",
            "param_invalid",
            f"heldsuite 명령에는 주지 않는 칸이 있습니다 — {sorted(set(bad))}(evaluate·forms·formcheck 의 입력·설정입니다)",
        )
    if p.task is None:
        plan.fail(
            "held.params_consistent", "param_invalid", "heldsuite 에는 task(과제)가 필요합니다"
        )
        return False
    if p.task not in HS.TASKS_IMPLEMENTED:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"task = {p.task} 은 이 판에서 구현되지 않았습니다 — 구현된 값: {', '.join(HS.TASKS_IMPLEMENTED)}",
        )
        return False
    trio = {"seed": p.seed, "size": p.size, "strata": p.strata}
    calc = {"deadline": p.deadline, "rule_calc": p.rule_calc}
    if p.task != "deadline":
        given = [k for k, v in calc.items() if v is not None]
        if given:
            plan.fail(
                "held.params_consistent",
                "param_invalid",
                f"task = {p.task} 에는 기한 계산 칸 {given} 를 주지 않습니다(deadline 과제만)",
            )
    if p.task == "deadline":
        _deadline_params(p, plan)
    elif p.task in HS.SAMPLED:
        miss = [k for k, v in trio.items() if v is None]
        if miss:
            plan.fail(
                "held.params_consistent",
                "param_invalid",
                f"task = {p.task} 은 표본을 고르는 과제라 {miss} 가 필요합니다(config eval.held_suites.seed·size·strata)",
            )
        elif sorted(p.strata or []) != sorted(HS.SAMPLED[p.task]):
            plan.fail(
                "held.params_consistent",
                "param_invalid",
                f"task = {p.task} 의 strata {p.strata} 는 층 이름 {list(HS.SAMPLED[p.task])} 를 한 번씩 담은 순서여야 합니다(빠진 층의 문항이 조용히 재료에서 빠지지 않게)",
            )
    else:
        given = [k for k, v in trio.items() if v is not None]
        if given:
            plan.fail(
                "held.params_consistent",
                "param_invalid",
                f"task = {p.task} 은 표본을 고르지 않습니다(전부) — {given} 를 주지 않습니다",
            )
    return True


def window_of(p: EvalParams) -> tuple[_dt.date, _dt.date]:
    assert p.deadline is not None
    w = p.deadline.base_window
    return _dt.date.fromisoformat(w.date_from), _dt.date.fromisoformat(w.date_to)


def _deadline_params(p: EvalParams, plan: HeldPlan) -> None:
    """deadline — seed·deadline·rule_calc(판정 파일 자리 셋) 필수, size·strata 는 주지 않음, 평가 창은 학습 창 밖·공휴일 표 안."""
    bad = []
    if p.seed is None:
        bad.append("seed 가 필요합니다(config eval.held_suites.seed)")
    if p.size is not None or p.strata is not None:
        bad.append("size·strata 를 주지 않습니다(규모 = 채택 규칙 수 × deadline.per_rule)")
    if p.deadline is None:
        bad.append("deadline(config eval.held_suites.deadline — base_window·per_rule)이 필요합니다")
    else:
        try:
            lo, hi = window_of(p)
        except ValueError as e:
            bad.append(f"deadline.base_window 날짜를 읽지 못함 — {e}")
        else:
            bad += HC.window_problems(lo, hi)
    rc = p.rule_calc
    if rc is None or rc.filled_path is None or rc.filled_sha256 is None or rc.reviewers is None:
        bad.append(
            "rule_calc(config trainset.rule_calc — filled_path·filled_sha256·reviewers)가 모두 있어야 합니다(판정 파일이 없으면 채택 규칙이 없음)"
        )
    for b in bad:
        plan.fail("held.params_consistent", "param_invalid", f"task = deadline: {b}")


def _task_roles(p: EvalParams, plan: HeldPlan) -> bool:
    assert p.task is not None
    need, allowed = HS.TASK_ROLES[p.task]
    given = {role for role, _r in refs_of(p)}
    extra, missing = sorted(given - allowed), sorted(need - given)
    if extra or missing:
        plan.fail(
            "inputs.task_roles",
            "input_invalid",
            f"task = {p.task} 의 입력 역할이 맞지 않습니다 — 받지 않는 역할 {extra} · 빠진 역할 {missing}(과제마다 받는 역할: {sorted(allowed)})",
        )
        return False
    return True


def _read_inputs(plan: HeldPlan, p: EvalParams, root: Path, is_sample: bool) -> None:
    for role in HS.ROLE_TYPES:
        v = getattr(p, role)
        if v is None:
            continue
        refs = v if isinstance(v, list) else [v]
        got = FF._read_art_list(  # noqa: SLF001 — 같은 도구의 공용 읽기(중복·표본 검사 포함)
            plan,  # type: ignore[arg-type]
            root,
            role,
            refs,
            (HS.ROLE_TYPES[role],),
            is_sample,
        )
        plan.inputs[role] = [(c, d, m) for _r, c, d, m in got]


def _one(plan: HeldPlan, role: str) -> tuple[str, Path, dict[str, Any]] | None:
    xs = plan.inputs.get(role) or []
    return xs[0] if xs else None


def _registry_checks(plan: HeldPlan, p: EvalParams) -> None:
    reg = _one(plan, "registry")
    if reg is None:
        return
    rcid, rd, rm = reg
    try:
        head = json.loads((rd / "registry.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        plan.fail(
            "inputs.registry_version",
            "input_invalid",
            f"보존 목록 registry.json 을 읽지 못함 — {e}",
        )
        return
    if head.get("version") not in REGISTRY_VERSIONS:
        plan.fail(
            "inputs.registry_version",
            "input_invalid",
            f"보존 목록 판 {head.get('version')!r} 은 받지 않습니다 — v0.1 이상(이름이 아니라 registry.json 의 version 으로 가름)",
        )
    parents = {str(x.get("content_id")) for x in rm.get("parents") or []}
    for cid, _d, m in [
        *(plan.inputs.get("case_qa") or []),
        *(plan.inputs.get("issue_qa") or []),
    ]:  # 보존 단위 재료 역할에만(S6 — 법령 문답 반입은 보존 목록 부모가 아님)
        if cid not in parents:
            plan.fail(
                "inputs.registry_qa_lineage",
                "held_input_mismatch",
                f"반입 기록 `{m.get('name')}`({cid[14:26]}) 의 판이 보존 목록을 지은 판과 다릅니다(보존 목록 parents 에 없음) — 레시피의 반입 기록 참조를 그 판으로 맞춥니다",
            )
    # inputs.law_train_pin(S6·S19) — 판정 재료는 law_train 산출 resolved_config 의 입력 참조(부모 목록이 아님)
    trains = plan.inputs.get("law_train") or []
    for qcid, _qd, qm in plan.inputs.get("law_qa") or []:
        owners = [
            (tcid, td, tm)
            for tcid, td, tm in trains
            if any(
                x.get("role") == "qa" and x.get("content_id") == qcid
                for x in tm.get("parents") or []
            )
        ]
        if len(owners) != 1:
            plan.fail(
                "inputs.law_train_pin",
                "held_input_mismatch",
                f"법령 문답 반입 `{qm.get('name')}`({qcid[14:26]}) 를 qa 부모로 가진 law_train 산출이 {len(owners)}개입니다 — 정확히 하나여야 합니다(trainset 이 같은 반입 판으로 학습에서 뺀 몫의 증거)",
            )
            continue
        tcid, td, tm = owners[0]
        try:
            rf = (resolved_input_params(td).get("registry_final") or {}).get("content_id")
        except M.ManifestError as e:
            plan.fail(
                "inputs.law_train_pin",
                "held_input_mismatch",
                f"law_train `{tm.get('name')}` 의 resolved_config 를 읽지 못함 — {e}",
            )
            continue
        if rf != rcid:
            plan.fail(
                "inputs.law_train_pin",
                "held_input_mismatch",
                f"law_train `{tm.get('name')}`({tcid[14:26]}) 의 resolved_config 입력 참조 registry_final 이 {str(rf)[14:26] if rf else 'null'} 입니다 — 이 묶음의 보존 목록({rcid[14:26]})과 같은 판이어야 합니다",
            )


def _exclude_suite_check(plan: HeldPlan) -> None:
    """inputs.exclude_suite_match — grounding 의 exclude_suite 가 같은 보존 목록·같은 115 반입으로 지은 쟁점 판단(issue) 묶음."""
    ex = _one(plan, "exclude_suite")
    if ex is None:
        return
    _c, d, m = ex
    try:
        head = json.loads((d / "held_suite.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        plan.fail(
            "inputs.exclude_suite_match",
            "input_invalid",
            f"exclude_suite 의 held_suite.json 을 읽지 못함 — {e}",
        )
        return
    ins = {str(i.get("role")): str(i.get("content_id")) for i in head.get("inputs") or []}
    want = {role: (_one(plan, role) or ("",))[0] for role in ("registry", "issue_qa")}
    bad = [role for role, cid in want.items() if ins.get(role) != cid]
    if head.get("task") != "issue" or bad:
        plan.fail(
            "inputs.exclude_suite_match",
            "held_input_mismatch",
            f"exclude_suite `{m.get('name')}` 는 같은 보존 목록·115 반입으로 지은 쟁점 판단(issue) 묶음이어야 합니다 — 과제 {head.get('task')!r}, 다른 입력 {bad}",
        )


def _calc_checks(plan: HeldPlan, p: EvalParams, root: Path) -> None:
    """deadline — inputs.calc_sheet_pin(S4·S19) · inputs.review_pin(관문 함수 사본) · inputs.rule_articles_present · held.calc_templates(평가 전용 틀 상수)."""
    for why in HC.template_problems():
        plan.fail(
            "held.calc_templates",
            "internal_error",
            f"평가 전용 틀 {HC.EVAL_TEMPLATE_VERSION}: {why}",
        )
    sheet = _one(plan, "calc_sheet")
    if sheet is not None:
        scid, sd, _sm = sheet
        for role in ("calc_sft", "calc_rl"):
            for tcid, td, tm in plan.inputs.get(role) or []:
                try:
                    got = (resolved_input_params(td).get("calc_sheet") or {}).get("content_id")
                except M.ManifestError as e:
                    plan.fail(
                        "inputs.calc_sheet_pin",
                        "held_input_mismatch",
                        f"{role} `{tm.get('name')}` 의 resolved_config 를 읽지 못함 — {e}",
                    )
                    continue
                if got != scid:
                    plan.fail(
                        "inputs.calc_sheet_pin",
                        "held_input_mismatch",
                        f"{role} `{tm.get('name')}`({tcid[14:26]}) 의 resolved_config 입력 참조 calc_sheet 가 {str(got)[14:26] if got else 'null'} 입니다 — 이 묶음의 판정 시트({scid[14:26]})와 같은 판이어야 합니다(학습이 쓴 판정 시트로 채택을 봄)",
                    )
        if p.rule_calc is not None and p.rule_calc.filled_path is not None:
            g = RV.calc_gate(p.rule_calc, RV.Input(scid, sd))
            for f in g.findings:
                plan.fail(
                    "inputs.review_pin",
                    "held_input_mismatch",
                    f"규칙표 판정 관문(trainset 과 같은 함수): {f.message}",
                )
            if not g.findings and g.status not in ("passed", "failed"):
                plan.fail(
                    "inputs.review_pin",
                    "held_input_mismatch",
                    f"규칙표 판정 관문 상태 {g.status} — {g.info.get('why')}",
                )
    st = _one(plan, "statute")
    if st is not None:
        try:
            ld = CT.LawDocs.of_docs(iter_rows(st[1], "documents"))
        except Fail as e:
            plan.fail("inputs.rule_articles_present", e.error_type, e.message)
            return
        probs = CT.article_problems(ld)
        if probs:
            plan.fail(
                "inputs.rule_articles_present",
                "input_invalid",
                f"규칙표 {HC.R.RULE_VERSION} 의 조 글이 입력 법령 정제 문서와 맞지 않습니다 — {'; '.join(probs[:3])}",
            )


def _law_sources(plan: HeldPlan, p: EvalParams) -> None:
    seen: dict[str, str] = {}
    for cid, d, m in plan.inputs.get("law_qa") or []:
        try:
            srcs = {str(r.get("source")) for r in iter_rows(d, "records")}
        except Fail as e:
            plan.fail("inputs.one_source_each", e.error_type, e.message)
            continue
        if len(srcs) != 1:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"law_qa `{m.get('name')}` 에 원천이 {len(srcs)}개({sorted(srcs)[:3]}) — 입력마다 원천 하나",
            )
            continue
        s = next(iter(srcs))
        if s in seen:
            plan.fail(
                "inputs.one_source_each", "input_invalid", f"law_qa 에 원천 {s} 가 두 번 있습니다"
            )
        elif s not in (p.strata or []):
            plan.fail(
                "inputs.one_source_each",
                "param_invalid",
                f"law_qa `{m.get('name')}` 의 원천 {s} 가 층 순서 strata {p.strata} 에 없습니다",
            )
        seen[s] = cid
        plan.sources[cid] = s


def precheck(raw_params: dict[str, Any], out: Path, *, name: str | None = None) -> HeldPlan:
    """heldsuite 시작 전 전수 조사 — 실패를 모두 모아 알림(앞 입력이 없으면 그 입력이 필요한 검사는 건너뜀)."""
    plan = HeldPlan()
    p = FF._validate(raw_params, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    if not _params_consistent(raw_params, p, plan):
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    root = input_root(out)
    if _task_roles(p, plan):
        _read_inputs(plan, p, root, p.limit is not None)
        _registry_checks(plan, p)
        if p.task == "law_basis":
            _law_sources(plan, p)
        elif p.task == "grounding":
            _exclude_suite_check(plan)
        elif p.task == "deadline" and not plan.failures:
            _calc_checks(plan, p, root)
        cids = [c for xs in plan.inputs.values() for c, _d, _m in xs]
        rv = revoked_problems(root, cids)
        if rv:
            plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
        for role in HS.CARRY_ROLES:
            for _c, _d, m in plan.inputs.get(role) or []:
                if rights_of(m)["evaluate"] == "deny":
                    plan.fail(
                        "rights.evaluate_allowed",
                        "rights_action_denied",
                        f"입력 `{role}` 산출물 `{m.get('name')}` 의 rights.evaluate = deny",
                    )
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
    plan.engine_versions = FF.zstd_versions()
    plan.key = derivation_key(p, engine_versions=plan.engine_versions)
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
                plan.notes.append(f"같은 derivation_key 의 held_suite 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 짓기 ═══════════════════════════


def build(p: EvalParams, root: Path) -> tuple[HS.Rule, HS.Built, list[dict[str, str]]]:
    """입력을 읽어 과제 하나를 짓는다(산출·postcheck 다시 셈이 같이 씀). 반환 = (규칙, 결과, 머리 inputs)."""
    assert p.task is not None
    r = HS.rule(p.task)

    def d_of(role: str, ref: Any) -> Path:
        d, _m = read_input(root, role, ref, (HS.ROLE_TYPES[role],))
        return d

    if p.task == "deadline":
        return r, build_deadline(p, r, d_of), parents_of(p)
    assert p.registry is not None
    _head, units = read_registry(d_of("registry", p.registry))
    if p.task == "case":
        assert p.case_qa is not None
        want = {
            str(u["doc_id"])
            for u in units
            if u.get("source") == HS.P019 and u.get("kind") == "record"
        }
        recs = {
            str(x["id"]): x
            for x in iter_rows(d_of("case_qa", p.case_qa), "records")
            if str(x["id"]) in want
        }
        b = HS.build_case(units, recs, r)
    elif p.task == "law_basis":
        assert p.statute is not None and p.law_qa and p.seed is not None and p.size is not None
        st = H.StatuteIndex.of_docs(HS.law_docs(iter_rows(d_of("statute", p.statute), "documents")))
        ins = []
        for ref in p.law_qa:
            recs = [
                x
                for x in iter_rows(d_of("law_qa", ref), "records")
                if (x.get("metadata") or {}).get("subset") == HS.LAW_SUBSET
            ]
            src = str(recs[0]["source"]) if recs else first_source(d_of("law_qa", ref)) or ""
            ins.append((src, recs))
        b = HS.build_law(units, ins, st, r, seed=p.seed, size=p.size, strata=p.strata or [])
    elif p.task in ("issue", "grounding"):
        assert p.issue_qa is not None and p.passage is not None
        assert p.seed is not None and p.size is not None
        want = {str(u["doc_id"]) for u in HI.units_115(units)}
        recs = {
            str(x["id"]): x
            for x in iter_rows(d_of("issue_qa", p.issue_qa), "records")
            if str(x["id"]) in want
        }
        dids = {
            str((x.get("doc_ref") or {}).get("doc_id"))
            for x in recs.values()
            if (x.get("doc_ref") or {}).get("resolved")
        }
        docs = {
            str(x["id"]): x
            for x in iter_rows(d_of("passage", p.passage), "documents")
            if str(x["id"]) in dids
        }
        if p.task == "issue":
            b = HI.build_issue(
                units, recs, docs, r, seed=p.seed, size=p.size, strata=p.strata or []
            )
        else:
            assert p.exclude_suite is not None
            ex_lines, _sp = FM.read_sharded(d_of("exclude_suite", p.exclude_suite), "items")
            b = HI.build_grounding(
                units,
                recs,
                docs,
                {str(ln["id"]) for ln in ex_lines},
                r,
                seed=p.seed,
                size=p.size,
                strata=p.strata or [],
            )
    else:
        assert p.prec is not None and p.seed is not None and p.size is not None
        want = {
            str(u["doc_id"])
            for u in units
            if u.get("source") == HS.PREC_SOURCE and u.get("kind") == "doc"
        }
        docs = {
            str(x["id"]): x
            for x in iter_rows(d_of("prec", p.prec), "documents")
            if str(x["id"]) in want
        }
        b = HS.build_prec(units, docs, r, seed=p.seed, size=p.size, strata=p.strata or [])
    inputs = parents_of(p)
    return r, b, inputs


def build_deadline(p: EvalParams, r: HS.Rule, d_of: Any) -> HS.Built:
    """기한 계산 — 관문 함수 사본으로 채택 규칙을 읽고(시작 전 검사가 판정 파일·시트 판을 이미 봄), 평가 창·평가 전용 틀로 짓고,
    학습 산출과의 겹침을 셈(measure detail.train_disjoint — postcheck eval.calc_disjoint_from_train 이 0 인지 다시 셈)."""
    assert p.calc_sheet is not None and p.rule_calc is not None and p.deadline is not None
    assert p.calc_sft is not None and p.calc_rl is not None and p.seed is not None
    sd = d_of("calc_sheet", p.calc_sheet)
    g = RV.calc_gate(p.rule_calc, RV.Input(p.calc_sheet.content_id, sd))
    if g.findings:
        raise Fail(
            "held_input_mismatch",
            "; ".join(f.message for f in g.findings),
            item="inputs.review_pin",
        )
    lo, hi = window_of(p)
    b = HC.build_deadline(
        list(g.info.get("rules_adopted") or []),
        r,
        seed=p.seed,
        per_rule=p.deadline.per_rule,
        lo=lo,
        hi=hi,
        gate_info=g.info,
    )
    train: list[tuple[str, str, str]] = []
    for role, ref in (("calc_sft", p.calc_sft), ("calc_rl", p.calc_rl)):
        train += HC.train_rows(iter_rows(d_of(role, ref), "records"))
    b.extra["train_disjoint"] = HC.disjoint(b.lines, train, lo.isoformat(), hi.isoformat())
    return b


def output_lines(b: HS.Built, limit: int | None) -> list[dict[str, Any]]:
    """표본 실행이면 줄 순서 앞 limit 문항(같은 문항의 줄 과제는 함께)."""
    if limit is None:
        return b.lines
    keep: list[str] = []
    for ln in b.lines:
        if ln["id"] not in keep:
            keep.append(str(ln["id"]))
    ks = set(keep[:limit])
    return [ln for ln in b.lines if ln["id"] in ks]


def make_docs(
    p: EvalParams, root: Path
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    r, b, inputs = build(p, root)
    lines = output_lines(b, p.limit)
    header = HS.header_doc(
        str(p.task), r, b, seed=p.seed, size=p.size, strata=p.strata, inputs=inputs, lines=lines
    )
    meas = HS.measure_doc(header, lines, b, limit=p.limit)
    return header, lines, meas


# ═══════════════════════════ postcheck ═══════════════════════════


def boundary(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """held_suite 의 checks(layout.held_shards·jsonl.parse_utf8·held.required_fields·held.order_by_id·held.header) — (머리, 줄, 문제)."""
    probs: list[str] = []
    stray = [
        rel for rel, _ in M.content_files(d) if rel not in TOP and not rel.startswith("items/")
    ]
    if stray:
        probs.append(f"layout.held_shards: 선언 밖 파일 {stray[:3]}")
    try:
        lines, sp = FM.read_sharded(d, "items")
    except (UnicodeDecodeError, ValueError, Fail) as e:
        return {}, [], [*probs, f"jsonl.parse_utf8: {e}"]
    probs += [f"layout.held_shards: {s}" for s in sp]
    try:
        header = json.loads((d / "held_suite.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, lines, [*probs, f"jsonl.parse_utf8: held_suite.json — {e}"]
    task = header.get("task") if isinstance(header, dict) else None
    r = HS.rule(task) if task in HS.RULE_FILES else None
    if r is None:
        return header, lines, [*probs, f"held.header: 이 도구가 모르는 과제 {task!r}"]
    for ln in lines:
        why = HS.line_problem(ln, r.line_tasks())
        if why:
            return header, lines, [*probs, f"held.required_fields: {why}"]
    keys = [(ln["id"], ln["task"]) for ln in lines]
    if keys != sorted(keys) or len(set(keys)) != len(keys):
        probs.append("held.order_by_id: (id, task) 코드포인트 오름차순·중복 없음이 아님")
    probs += [f"held.header: {s}" for s in HS.header_problems(header, lines, r)]
    return header, lines, probs


def postcheck(art: Path, params: Mapping[str, Any], root: Path | None = None) -> list[str]:
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    header, lines, probs = boundary(art)
    if probs:
        return probs + common_artifact_problems(art, MEASURES)
    probs += [f"held.prompt_no_expected: {s}" for s in HS.prompt_problems(header, lines)]
    probs += [f"held.verifier_known: {s}" for s in HS.verifier_known_problems(header, lines)]
    probs += [f"eval.held_gold_passes: {s}" for s in HS.gold_problems(lines)]
    if header.get("task") == "deadline":
        probs += [
            f"eval.calc_disjoint_from_train: {s}"
            for s in calc_disjoint_problems(params, root, lines)
        ]
    try:
        p = EvalParams.model_validate(dict(params))
        h2, l2, m2 = make_docs(p, root)
    except Fail as e:
        probs.append(f"eval.held_recompute: 입력에서 다시 짓지 못함 — {e.error_type}: {e.message}")
    except Exception as e:  # noqa: BLE001 — 다시 셈 실패도 검사 실패로 남김
        probs.append(f"eval.held_recompute: 입력에서 다시 짓지 못함 — {type(e).__name__}: {e}")
    else:
        if l2 != lines:
            probs.append(
                f"eval.held_recompute: 입력에서 다시 지은 줄이 산출과 다름(다시 {len(l2)} · 산출 {len(lines)})"
            )
        if h2 != header:
            diff = sorted(k for k in set(h2) | set(header) if h2.get(k) != header.get(k))
            probs.append(f"eval.held_recompute: 다시 지은 머리가 산출과 다름 — 칸 {diff}")
        try:
            meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
            if meas.get("eval.held_suite") != m2:
                probs.append("eval.held_recompute: measure eval.held_suite 가 다시 셈과 다름")
        except (OSError, ValueError):
            pass  # artifact.measures_present 가 잡음
    probs += absolute_path_problems(art, machine_roots(root), check="eval.no_absolute_paths")
    return probs + common_artifact_problems(art, MEASURES)


def calc_disjoint_problems(
    params: Mapping[str, Any], root: Path, lines: list[dict[str, Any]]
) -> list[str]:
    """eval.calc_disjoint_from_train — 묶음 프롬프트 가운데 학습(calc_sft·calc_rl) 질문 글과 같은 것 0 · (규칙, 기산일) 짝 겹침 0 · 학습 기산일이 모두 평가 창 밖."""
    try:
        p = EvalParams.model_validate(dict(params))
        lo, hi = window_of(p)
        train: list[tuple[str, str, str]] = []
        for role in ("calc_sft", "calc_rl"):
            d, _m = read_input(root, role, getattr(p, role), (HS.ROLE_TYPES[role],))
            train += HC.train_rows(iter_rows(d, "records"))
    except Exception as e:  # noqa: BLE001 — 읽기 실패도 검사 실패로 남김
        return [f"학습 산출을 읽지 못함 — {type(e).__name__}: {e}"]
    got = HC.disjoint(lines, train, lo.isoformat(), hi.isoformat())
    bad = {k: v for k, v in got.items() if k != "train_pairs" and v}
    return [f"학습 산출과 겹침 {bad}(학습 (규칙, 기산일) {got['train_pairs']})"] if bad else []


# ═══════════════════════════ 산출 ═══════════════════════════


def run(bundle: dict[str, Any], out: Path, argv: list[str]) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME
    plan = precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None
    if plan.hit is not None:
        return {ROLE: plan.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    root = input_root(out)
    header, lines, meas = make_docs(p, root)
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    FM.write_json(w.path / "held_suite.json", header)
    FM.write_sharded(w.path / "items", lines)
    M.write_resolved_config(w.path, body=body)
    FM.write_json(w.path / M.MEASURES_NAME, {"eval.held_suite": meas})
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={},
    )
    FM.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = postcheck(w.path, body["params"], root)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item=f"postcheck.{ROLE}")
    carried = [rights_of(m) for role in HS.CARRY_ROLES for _c, _d, m in plan.inputs.get(role) or []]
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": name,
            "type": TYPE,
            "provenance_class": "derived",
            "parents": parents_of(p),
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
            "rights": rights_min(
                *carried
            ),  # 프롬프트 글이 실려 재료 입력의 권리가 내려감(보존 목록·제어 입력은 싣지 않음)
            "measures": M.MEASURES_NAME,
        }
    )
    keyindex.record(out, plan.key, final)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def cmd_run(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = precheck(raw, out, name=(bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME)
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
        res = run(bundle, out, argv)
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
        print(f"{TOOL}: 끝 — {ROLE} {res[ROLE]}")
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
