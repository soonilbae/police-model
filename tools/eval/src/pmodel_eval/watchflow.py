# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(W·P·PF·SC·QU·FF·F·M); 명령 줄 출력
"""명령 `watchsuite` — 망각 감시 생성 채점 묶음(eval_suite) 생산(docs/tools/eval.md §31 · 4B 배선 계획 FW-gen · 사람 결정 D2-0579 [5] · D2-0597 Q2-225).

    python -m pmodel_eval watchsuite --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]

입력: watch(일반 능력 감시 벤치 반입 qa_jsonl **하나** — 원천 하나) · qc(품질 확인 제외 목록 qc_exclusions 여럿 — 선택, evaluate·probe 와 같은 역할).
파라미터: qc_seed(MMLU-Pro 층화 씨앗 — probe·품질 확인 시트와 같은 값이어야 같은 2,000) · limit(표본 — 타입 거름 뒤 id 순 앞 N).
산출: watch_suite(eval_suite — tier main · 과제 하나 = 벤치 이름). 문항 = probe 의 같은 벤치(경보 평균) 문항에서 생성 채점 묶음 타입 검사에 걸리는
문항을 사유로 뺀 것(규칙 ws-1). CPU 만 — 엔진 없음, 결정적(같은 입력·같은 씨앗이면 바이트 같음).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, knobs
from . import forms as F
from . import formsflow as FF
from . import probe as P
from . import probeflow as PF
from . import qcuse as QU
from . import suitecheck as SC
from . import watchsuite as W
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import EvalParams
from .runtime import (
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    input_root,
    machine_roots,
    peak_rss_mb,
    read_input,
    revoked_problems,
    rights_min,
    rights_of,
    run_context_paths,
    write_json,
    write_json_atomic,
)

COMMAND = "watchsuite"
ROLE = "watch_suite"
TYPE = "eval_suite"
DEFAULT_NAME = "eval-watch-suite"
MEASURE = "eval.watchsuite"
MEASURES = (MEASURE, "eval.sample", "eval.test_knobs", "eval.wall_seconds", "eval.peak_rss_mb")
#: 이 명령이 받는 칸(그 밖 칸이 기본값이 아니면 param_invalid)
KEYS = ("watch", "qc", "qc_seed", "limit", "log_level")
#: items 샤드 하나의 문항 수
ITEMS_PER_SHARD = 20000


@dataclass
class WatchPlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    watch: tuple[str, Path, dict[str, Any], str, list[dict[str, Any]]] | None = (
        None  # (content_id, 폴더, manifest, 원천, 기록)
    )
    qc_lists: list[QU.QcList] = field(default_factory=list)
    built: W.Built | None = None
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: dict[str, Any]) -> dict[str, Any]:
    out = {k: raw.get(k) for k in KEYS if k != "log_level"}
    if out.get("qc") is None:
        out.pop("qc", None)
    return out


def resolved_body(p: EvalParams) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": identity_params(p.model_dump(mode="json")),
        "params_hash_excludes": ["log_level"],
        "parents_in_run": {},
    }


def parents_of(p: EvalParams) -> list[dict[str, str]]:
    out = [{"role": "watch", "content_id": r.content_id} for r in p.watch or []]
    out += [{"role": "qc", "content_id": r.content_id} for r in p.qc or []]
    return out


def derivation_key(p: EvalParams, *, engine_versions: dict[str, str]) -> str:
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
        seed=None,
    )


# ═══════════════════════════ 입력 읽기(precheck · 종료 검사 공용) ═══════════════════════════


def read_inputs(plan: WatchPlan, p: EvalParams, root: Path, *, for_postcheck: bool = False) -> None:
    """watch(하나)·qc 를 읽어 plan 에 채움 — 실패는 plan.fail."""
    is_sample = p.limit is not None
    known = W.known_sources()
    got = FF._read_art_list(plan, root, "watch", p.watch or [], ("qa_jsonl",), is_sample)  # type: ignore[arg-type]  # noqa: SLF001
    if for_postcheck:  # 종료 검사는 표본 여부를 다시 막지 않음(같은 입력을 다시 읽을 뿐)
        plan.failures = [f for f in plan.failures if f.item != "inputs.not_sample"]
    for _role, cid, d, m in got:
        try:
            recs = PF.read_records(d)
        except Fail as e:
            plan.fail(
                "inputs.boundary_recheck", e.error_type, f"watch {m.get('name')}: {e.message}"
            )
            continue
        srcs = sorted({str(x.get("source")) for x in recs})
        if len(srcs) != 1:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"watch 입력 {m.get('name')} 의 원천이 하나가 아님({srcs[:4]}) — 반입 하나 = 원천 하나",
            )
            continue
        src = srcs[0]
        if src not in known:
            plan.fail(
                "inputs.source_known",
                "input_invalid",
                f"watch 입력 {m.get('name')} 의 원천 {src} 는 망각 감시 벤치가 아님(규칙 fp-1 의 원천: {known})",
            )
            continue
        if rights_of(m)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"watch 입력 {m.get('name')} 의 rights.evaluate = deny",
            )
        plan.watch = (cid, d, m, src, recs)
    for i, ref in enumerate(p.qc or []):
        try:
            qd, _qm = read_input(root, f"qc[{i}]", ref, ("qc_exclusions",))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
            continue
        ql, probs = QU.load(ref.content_id, qd)
        for item, msg in probs:
            plan.fail(item, "input_invalid", msg)
        if ql is not None:
            plan.qc_lists.append(ql)


def assemble(plan: WatchPlan, p: EvalParams) -> None:
    assert plan.watch is not None
    _cid, _d, _m, src, recs = plan.watch
    drop, checked, units = PF.qc_closure(plan.qc_lists)
    try:
        plan.built = W.build(
            recs,
            src,
            qc_drop=drop,
            checked_sources=checked,
            qc_seed=p.qc_seed,
            qc_units=units,
            limit=p.limit,
        )
    except ValueError as e:
        raise Fail("param_invalid", str(e), item="watchsuite.params_consistent") from e


def inputs_doc(p: EvalParams) -> list[dict[str, str]]:
    return parents_of(p)


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def precheck(raw: dict[str, Any], out: Path, *, name: str | None = None) -> WatchPlan:
    plan = WatchPlan()
    p = FF._validate(raw, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in KEYS and got.get(k) != dflt.get(k))
    n_watch = len(p.watch or [])
    if bad or n_watch != 1:
        plan.fail(
            "watchsuite.params_consistent",
            "param_invalid",
            f"watchsuite 칸이 맞지 않습니다 — 받지 않는 칸 {bad} · watch 입력 {n_watch}개(정확히 하나 — 원천 하나가 묶음 하나)"
            f"(받는 칸: {list(KEYS)})",
        )
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    root = input_root(out)
    read_inputs(plan, p, root)
    if plan.watch is not None and not plan.failures:
        src = plan.watch[3]
        strat = next(
            (s.get("stratified") for s in P.rule().doc["watch"] if str(s["source"]) == src), None
        )
        if strat is not None and not p.qc_seed:
            plan.fail(
                "watchsuite.params_consistent",
                "param_invalid",
                f"원천 {src} 는 층화 고르기(품질 확인 시트와 같은 {strat.get('stratified_n')} 문항)라 qc_seed 가 필요합니다"
                "(config eval.final_qc.seed 와 같은 값 — probe 와 같은 집합)",
            )
    if (
        plan.qc_lists and plan.watch is not None and not plan.failures
    ):  # qc.related — 엉뚱한 목록이 조용히 0 개를 빼지 않게
        _c, _d, _m, src, recs = plan.watch
        for item, msg in QU.plan(
            plan.qc_lists, [{"id": x["id"], "source": src} for x in recs]
        ).problems:
            plan.fail(item, "input_invalid", msg)
    if plan.watch is not None and not plan.failures:
        try:
            assemble(plan, p)
        except Fail as e:
            plan.fail(e.item, e.error_type, e.message)
        except (OSError, ValueError, KeyError) as e:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"문항 짓기 실패 — {type(e).__name__}: {e}",
            )
    b = plan.built
    if b is not None and not b.items:
        why = f"(규칙 fp-1 이 벤치를 뺌: {b.bench_excluded})" if b.bench_excluded else ""
        plan.fail(
            "watchsuite.items_present",
            "input_invalid",
            f"벤치 {b.bench['name']} 에 남은 문항이 0 입니다{why} — 장부 {dict((k, v) for k, v in b.dropped.items() if v)}",
        )
    plan.engine_versions = FF.zstd_versions()
    ids = [r.content_id for r in p.watch or []] + [r.content_id for r in p.qc or []]
    rv = revoked_problems(root, ids)
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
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
                plan.notes.append(f"같은 derivation_key 의 감시 묶음 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def law_problems(items: list[dict[str, Any]], recs: dict[str, dict[str, Any]]) -> list[str]:
    """eval.watchsuite_law_outside — 원천 기록을 다시 읽어 법 경계(fp-1 law_guard)에 걸리는 문항이 묶음에 없는지(배정 코드와 따로 셈)."""
    lines = [{"bench": it["task"], "item_id": it["id"]} for it in items]
    benches = {str(it["task"]): {"in_alarm_avg": True, "part": "forgetting_watch"} for it in items}
    got = P.law_guard_problems(lines, benches, recs, P.rule())
    return [g.replace("eval.probe_law_outside_avg", "eval.watchsuite_law_outside") for g in got]


def postcheck(art: Path, params: dict[str, Any], root: Path | None = None) -> list[str]:
    """eval_suite checks ∪ requires(suitecheck — 소비자 evaluate 의 inputs.boundary_recheck 와 같은 함수) + 도구 고유 둘."""
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    items, probs = SC.boundary_problems(art)
    try:
        suite = json.loads((art / "suite.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"suite.header: suite.json — {e}"] + common_artifact_problems(art, MEASURES)
    try:
        p = EvalParams.model_validate(dict(params))
        plan = WatchPlan(params=p)
        read_inputs(plan, p, root, for_postcheck=True)
        if plan.failures or plan.watch is None:
            raise Fail(
                "input_invalid",
                "; ".join(f.message for f in plan.failures[:3]) or "watch 없음",
                item="eval.watchsuite_recompute",
            )
        assemble(plan, p)
    except Fail as e:
        return [
            *probs,
            f"eval.watchsuite_recompute: 입력에서 다시 짓지 못함 — {e.error_type}: {e.message}",
        ] + common_artifact_problems(art, MEASURES)
    except Exception as e:  # noqa: BLE001 — 다시 짓기 실패도 검사 실패로
        return [
            *probs,
            f"eval.watchsuite_recompute: 입력에서 다시 짓지 못함 — {type(e).__name__}: {e}",
        ] + common_artifact_problems(art, MEASURES)
    b = plan.built
    assert b is not None and plan.watch is not None
    tag = "eval.watchsuite_recompute"
    if items != b.items:
        diff = next(
            (i for i, (x, y) in enumerate(zip(items, b.items, strict=False)) if x != y),
            min(len(items), len(b.items)),
        )
        probs.append(
            f"{tag}: 입력에서 다시 지은 문항과 산출 문항이 다름(문항 수 {len(items)} 대 {len(b.items)}, 처음 다른 자리 {diff})"
        )
    want_suite = W.suite_doc(b, qc_seed=p.qc_seed, inputs=inputs_doc(p))
    if suite != want_suite:
        diff = sorted(k for k in set(want_suite) | set(suite) if want_suite.get(k) != suite.get(k))
        probs.append(f"{tag}: suite.json 이 다시 지은 것과 다름 — 칸 {diff}")
    try:
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8")).get(MEASURE)
        want_m = W.measure(b, qc_content_ids=[ql.content_id for ql in plan.qc_lists])
        if meas != want_m:
            diff = sorted(
                k for k in set(want_m) | set(meas or {}) if want_m.get(k) != (meas or {}).get(k)
            )
            probs.append(f"{tag}: measure {MEASURE} 가 다시 셈과 다름 — 칸 {diff}")
        led = (meas or {}).get("ledger") or {}
        if led.get("in") != led.get("out", 0) + sum((led.get("dropped") or {}).values()):
            probs.append(f"{tag}: 장부 in ≠ out + Σ dropped")
    except (OSError, ValueError) as e:
        probs.append(f"{tag}: measures.json 을 읽지 못함 — {e}")
    # 같은 문항 — 묶음 문항 id 는 모두 fp-1 이 이 벤치에 배정한 문항(probe 의 같은 벤치 집합) 안
    _c, _d, _m, src, recs = plan.watch
    drop, checked, units = PF.qc_closure(plan.qc_lists)
    fpb = P.build(
        {src: recs},
        [],
        r=P.rule(),
        qc_drop=drop,
        checked_sources=checked,
        qc_seed=p.qc_seed,
        qc_units=units,
    )
    sel = {e.item_id for e in fpb.entries if e.bench == b.bench["name"]}
    stray = sorted(it["id"] for it in items if it["id"] not in sel)
    if stray:
        probs.append(f"{tag}: probe 의 같은 벤치(fp-1)에 없는 문항 {len(stray)}개(예: {stray[0]})")
    probs += law_problems(items, {str(x["id"]): x for x in recs})
    probs += absolute_path_problems(art, machine_roots(root), check="eval.no_absolute_paths")
    return probs + common_artifact_problems(art, MEASURES)


# ═══════════════════════════ 실행 ═══════════════════════════


def run(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME
    plan = precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert (
        p is not None and plan.key is not None and plan.built is not None and plan.watch is not None
    )
    test_knobs = knobs.measure()
    if plan.hit is not None and test_knobs is None:
        return {ROLE: plan.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    b = plan.built
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_json(w.path / "access.json", {"tier": str(W.rule().doc["tier"])})
    write_json(w.path / "suite.json", W.suite_doc(b, qc_seed=p.qc_seed, inputs=inputs_doc(p)))
    F.write_sharded(w.path / "items", b.items, ITEMS_PER_SHARD)
    M.write_resolved_config(w.path, body=body)
    write_json(
        w.path / M.MEASURES_NAME,
        {
            MEASURE: W.measure(b, qc_content_ids=[ql.content_id for ql in plan.qc_lists]),
            "eval.sample": {"limit": p.limit, "units_in": b.selected, "units_taken": len(b.items)}
            if p.limit is not None
            else None,
            "eval.test_knobs": test_knobs,
            "eval.wall_seconds": round(time.monotonic() - t0, 3),
            "eval.peak_rss_mb": peak_rss_mb(),
        },
    )
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={"log_level": p.log_level},
    )
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = postcheck(w.path, body["params"] | {"log_level": p.log_level}, input_root(out))
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs[:8]), item=f"postcheck.{ROLE}")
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
                rights_of(plan.watch[2])
            ),  # 문항 글이 실려 반입의 권리가 내려감(제외 목록은 글 없음 — 싣지 않음)
            "measures": M.MEASURES_NAME,
        }
    )
    if test_knobs is None:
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
            b = plan.built
            print(
                f"{TOOL}: 시작 전 검사 통과(벤치 {b.bench['name'] if b else '?'} · 문항 {len(b.items) if b else 0}) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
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
        res = run(bundle, out, argv, t0)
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
