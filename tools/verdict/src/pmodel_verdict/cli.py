# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·H·P·PR·TS)·계약 오류 이름(Fail); 명령 줄 출력
"""verdict 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_verdict {oc|prereg|judge} --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_verdict postcheck <산출물 디렉터리>        # 개발용: 완성된 산출물 단독 재검사
    python -m pmodel_verdict toolspec [--check|--write]          # 개발용: [parameters] 생성·대조, errors·measures 사본 대조

params.json = spine 꾸러미 `{bundle_version, params, origin, recipe, outputs{역할: 이름}, stage, run_id}`(도구 단독 실행도 같은 꼴).
산출: oc → oc_table(`oc.json`) · prereg → preregistration(`prereg.md`·`prereg.json`) · judge → outcome_record(`record.json`).
세 명령 모두 결정적(시드는 seed-1 로 유도 — 사전 등록 content_id·시험 id·비교 이름). 네트워크 없음.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks
from . import holdout as H
from . import judge as J
from . import oc as O
from . import plan as P
from . import prereg as PR
from . import toolspec as TS
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .runtime import ALL_ALLOW, Fail, run_context_paths, write_json, write_json_atomic

TEST_ID = "gate_once"
TYPES = {role: typ for role, typ in checks.ROLES.values()}


def _status(run_dir: Path, doc: dict[str, Any]) -> None:
    write_json_atomic(run_dir / "status.json", doc)


def _failure_doc(failures: list[Any], t0: float) -> dict[str, Any]:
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


class _PrecheckFailed(Exception):
    def __init__(self, failures: list[Any]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


def _measures(command: str, doc: dict[str, Any]) -> dict[str, Any]:
    m: dict[str, Any] = dict.fromkeys(checks.MEASURES)
    if command == "oc":
        m["verdict.oc_false_worse_analytic"] = doc["false_worse"]["analytic"]
        m["verdict.oc_false_worse_sim"] = doc["false_worse"]["sim"]
        m["verdict.oc_false_go"] = doc["false_go"]["max"]
        m["verdict.oc_false_stop"] = doc["false_stop"]["max"]
        m["verdict.oc_reps_min"] = doc["reps"]
        m["verdict.oc_mcse_max"] = doc["mcse_max"]
        m["verdict.oc_fastpath_agreement"] = doc["fastpath_agreement"]["rate"]
    elif command == "prereg":
        m["verdict.prereg_items"] = len(doc["items"])
        m["verdict.analysis_code_sha256"] = doc["analysis_code_sha256"]
        m["verdict.dryrun_verdict"] = doc["dryrun"]["outcome"]
    else:
        m["verdict.verdict"] = doc["outcome"]
        m["verdict.g1_delta"] = doc["delta"]
        m["verdict.g1_ci_low"] = doc["ci_low"]
        m["verdict.g1_ci_high"] = doc["ci_high"]
        m["verdict.task_ci_high_min"] = min(v["ci_high"] for v in doc["tasks"].values())
        m["verdict.trend_slope"] = doc["trend"]["slope"]
        m["verdict.seed_disagree"] = not doc["seed_agree"]
        m["verdict.midp_disagree"] = doc["sensitivity"]["midp_disagree"]
        m["verdict.cross_task_groups"] = doc["sensitivity"]["cross_task_groups"]
        m["verdict.groups_by_task"] = {t: v["groups"] for t, v in doc["tasks"].items()}
        m["verdict.items_by_task"] = {t: v["items"] for t, v in doc["tasks"].items()}
        m["verdict.time_split_check"] = doc["validity"]["time_split_notice"] or "ran"
    return m


def _build(command: str, plan: checks.Plan, files: dict[str, str]) -> dict[str, Any]:
    """명령마다 산출 본문(dict)과 파일 본문을 만든다. files 에 {파일 이름: 글} 을 채움."""
    p = plan.params
    assert p is not None
    if command == "oc":
        assert plan.view is not None and plan.holdout_m is not None
        doc = O.run_oc(
            H.group_sizes(plan.view),
            weight_mode=p.g1_task_weight,
            worse_mode=p.g1_any_task_negative,
            stop_threshold_pp=float(p.pilot_gain_threshold_pp),
            min_cpt_gain_pp=float(p.min_cpt_gain_pp),
            checkpoints=[float(x) for x in p.learning_curve_checkpoints],
            audit_n=p.audit_sample_per_task,
            audit_max_rate=float(p.audit_max_error_rate),
            n_boot=p.bootstrap_n,
            seed_context=plan.holdout_m["content_id"],
            trend_rule=str(p.trend_rule),
            reps_null=O.REPS_NULL_MIN,
            reps_other=O.REPS_OTHER_MIN,
            real_reps=O.REAL_REPS,
        )
        doc["versions"] = P.versions()
        doc["inputs"] = [{"role": "holdout_ids", "content_id": plan.holdout_m["content_id"]}]
        doc["config_used"] = checks.oc_config_used(p)
        files["oc.json"] = _dumps(doc)
        return doc
    if command == "prereg":
        assert (
            plan.view is not None
            and plan.holdout_m is not None
            and plan.oc_doc is not None
            and plan.oc_m is not None
            and plan.registry is not None
        )
        doc = PR.build(
            p,
            id_lists=H.id_lists(plan.view),
            gate_view=plan.view["gate_once"],
            registry=plan.registry,
            holdout_cid=plan.holdout_m["content_id"],
            oc=plan.oc_doc,
            oc_cid=plan.oc_m["content_id"],
        )
        files["prereg.json"] = _dumps(doc)
        files["prereg.md"] = PR.render_md(doc, plan.oc_doc, str(p.trend_rule))
        return doc
    assert plan.prereg_m is not None
    spec = P.spec_from_params(p)
    try:
        doc = J.run_judgement(
            plan.scores["gate"],
            plan.scores["curve"],
            plan.scores["bpb"],
            spec,
            prereg_id=plan.prereg_m["content_id"],
            test_id=TEST_ID,
        )
    except J.TextInInput as e:
        raise Fail("sealed_text_in_input", str(e), item="input.no_item_text") from e
    except J.TimeSplitMissing as e:
        raise Fail("time_split_missing", str(e), item="input.time_split_marked") from e
    except J.ScoreError as e:
        raise Fail("item_scores_incomplete", str(e), item="input.scores_complete") from e
    files["record.json"] = _dumps(doc)
    return doc


def _dumps(doc: Any) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


def run_command(
    command: str, bundle: dict[str, Any], out: Path, argv: list[str], t0: float
) -> dict[str, Any]:
    names = {**checks.DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    plan = checks.precheck(bundle.get("params") or {}, out, command=command, names=names)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None
    role, typ = checks.ROLES[command]
    if plan.hit is not None:
        return {role: plan.hit.relative_to(out).as_posix(), "cached": {role: True}}
    files: dict[str, str] = {}
    doc = _build(command, plan, files)
    body = checks.resolved_body(p, command)
    w = M.ArtifactWriter(out, tool=TOOL, name=names[role])
    for rel, text in sorted(files.items()):
        (w.path / rel).write_text(text, encoding="utf-8")
    M.write_resolved_config(w.path, body=body)
    meas = _measures(command, doc)
    write_json(w.path / M.MEASURES_NAME, meas)
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(p, k) for k in checks.CACHE_IGNORE},
    )
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = checks.postcheck(w.path, role, params=p, plan=plan, fresh=True)
    if probs:
        # 독립 재셈이 산출 값과 다르면 통계·판정 모듈 결함 의심 — 계약 오류 이름이 따로 있다(verdict.md §6·§7)
        name = (
            "verdict_recheck_mismatch"
            if any(x.startswith("verdict.recheck:") for x in probs)
            else "postcheck_failed"
        )
        raise Fail(name, "; ".join(probs), item=f"postcheck.{role}")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": w.name,
            "type": typ,
            "provenance_class": "derived",
            "parents": checks.parents_of(p, command),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": checks.ENGINE,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(ALL_ALLOW),
            "measures": M.MEASURES_NAME,
        }
    )
    keyindex.record(out, plan.key, final)
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}


def cmd_run(command: str, a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    run_dir = Path(a.run_dir)
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    if a.precheck_only:
        plan = checks.precheck(
            bundle.get("params") or {},
            out,
            command=command,
            names={**checks.DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})},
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
            run_dir / "precheck.json",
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
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        res = run_command(command, bundle, out, argv, t0)
        _status(
            run_dir,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        role = checks.ROLES[command][0]
        print(f"{TOOL}: 끝 — {role} {res[role]}")
        return 0
    except _PrecheckFailed as e:
        _status(run_dir, _failure_doc(e.failures, t0))
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        _status(run_dir, _failure_doc([checks.Finding(e.item, e.error_type, e.message)], t0))
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = _failure_doc(
            [checks.Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0
        )
        doc["traceback"] = traceback.format_exc()
        _status(run_dir, doc)
        traceback.print_exc()
        return 1


def cmd_postcheck(a: argparse.Namespace) -> int:
    probs = checks.postcheck(Path(a.artifact))
    for pr in probs:
        print(pr)
    print(
        f"{TOOL}: postcheck {'실패 ' + str(len(probs)) + '건' if probs else '통과'}: {a.artifact}"
    )
    return exit_code("artifact_check_failed") if probs else 0


def cmd_toolspec(a: argparse.Namespace) -> int:
    if a.write:
        TS.write_parameters()
        TS.sync_copies()
    diffs = TS.compare() + TS.copies_diff()
    for d in diffs:
        print(d)
    print(f"{TOOL}: toolspec {'차이 ' + str(len(diffs)) + '건' if diffs else '일치'}")
    return 1 if diffs else 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(
        prog="pmodel_verdict",
        description="verdict — 판정 통계·작동특성·사전 등록(docs/tools/verdict.md)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    helps = {
        "oc": "작동특성 표 → oc_table",
        "prereg": "사전 등록 → preregistration",
        "judge": "판정 → outcome_record",
    }
    for c in checks.COMMANDS:
        r = sub.add_parser(c, help=helps[c])
        r.add_argument("--params", required=True)
        r.add_argument("--out", required=True)
        r.add_argument("--run-dir", required=True)
        r.add_argument("--corpus-dir")
        r.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="VerdictParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd in checks.COMMANDS:
        return cmd_run(a.cmd, a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
