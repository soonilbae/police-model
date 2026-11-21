# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail); 명령 줄 출력
"""cpt 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_cpt train --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_cpt postcheck <산출물 디렉터리>
    python -m pmodel_cpt toolspec [--check|--write]

산출: final(checkpoint_native, 꼴 hf) · trace(train_trace). 둘 다 parents = train·init, rights = 두 입력의 최솟값(공통 §A9).
시험용 env `PMODEL_CPT_BREAK=nondeterministic` — 결정 조건을 켜지 않음(음성 대조 전용, `__main__` 참조).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap, knobs
from . import binidx as BX
from . import toolspec as TS
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .runtime import (
    Fail,
    Finding,
    peak_rss_mb,
    rights_min,
    rights_of,
    run_context_paths,
    write_json,
    write_json_atomic,
)

DEFAULT_OUTPUTS = {"final": "cpt-final", "trace": "cpt-trace"}


class _PrecheckFailed(Exception):
    def __init__(self, failures: list[Finding]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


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


def _commit(
    w: M.ArtifactWriter,
    *,
    role: str,
    key: str,
    body: dict[str, Any],
    plan: checks.Plan,
    rights: dict[str, str],
) -> Path:
    p = plan.params
    assert p is not None
    return w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": key,
            "name": w.name,
            "type": checks.ROLES[role],
            "provenance_class": "derived",
            "parents": checks.parents_of(p),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": p.engine,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": plan.init_m.get("tokenizer_line"),
            "chat_line": None,
            "rights": rights,
            "measures": M.MEASURES_NAME,
        }
    )


def _write_common(
    art: Path,
    body: dict[str, Any],
    measures: dict[str, Any],
    bundle: dict[str, Any],
    argv: list[str],
    out: Path,
    ignored: dict[str, Any],
) -> None:
    M.write_resolved_config(art, body=body)
    write_json(art / M.MEASURES_NAME, measures)
    M.write_run_context(
        art,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {checks.COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored=ignored,
    )
    write_json(art / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)


def _extrapolate(wall: float, res: dict[str, Any], total: int, run: int) -> float:
    """표본 → 전체 벽시계 외삽: 고정 몫(적재·검사·저장) + 첫 스텝 초 + (전체 − 1) ÷ 둘째 스텝부터의 초당 스텝.
    초당 스텝을 못 잰 표본(1 스텝)은 학습 초 × 전체 ÷ 표본으로."""
    train, first, sps = (
        res["train_seconds"],
        res.get("first_step_seconds"),
        res.get("steps_per_second"),
    )
    if first is not None and sps:
        return round(wall - train + first + (total - 1) / sps, 3)
    return round(wall - train + train * total / max(1, run), 3)


def _blend_doc_unit(train_dir: Path) -> str | None:
    try:
        return json.loads((train_dir / "blend.json").read_text(encoding="utf-8")).get("doc_unit")
    except (OSError, ValueError):
        return None


def run_train(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    names = {**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    base_rss = extrap.rss_now_mb()  # 입력을 읽기 전(파이썬·의존 import 몫 — 공통 §A3 base_rss_mb)
    plan = checks.precheck(bundle.get("params") or {}, out, names=names)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.train_dir is not None and plan.init_dir is not None
    test_knobs = knobs.measure()
    deterministic = not knobs.nondeterministic()
    if test_knobs is None and set(plan.hits) == set(checks.ROLES):
        return {
            **{r: plan.hits[r].relative_to(out).as_posix() for r in checks.ROLES},
            "cached": dict.fromkeys(checks.ROLES, True),
        }
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    s = p.schedule
    per_step = s.micro_batch * s.grad_accum
    sched = plan.schedule
    assert sched is not None
    # 시퀀스 첫 BOS 접두(plan.seq_prefix — seq_start_bos = doc_prefix 이고 학습 자료 접두가 있을 때만, cpt.md §15.5)를 붙여 짬. 비면 판 1 짜기 그대로
    if plan.phased:  # 구간별 순서·한 바퀴(cpt.md §15.3) — 걸음 정렬 열(걸음 1…A−1 main, A…T anneal)
        asm = BX.assemble_phased(
            plan.train_dir, s.seed, s.seq_len, per_step, prefix=plan.seq_prefix
        )
    else:
        asm = BX.assemble(plan.train_dir, s.seed, s.seq_len, prefix=plan.seq_prefix)
    w_final = M.ArtifactWriter(out, tool=TOOL, name=names["final"])
    w_trace = M.ArtifactWriter(out, tool=TOOL, name=names["trace"])
    # 분할 학습의 임시 자리(토큰 파일·순위 결과) — 출력 루트 안 `_tmp-` 접두(ArtifactWriter 임시와 같은 규약, 목록·색인에서 빠짐). 끝나면 지움
    scratch = out / f"{M.TMP_DIR_PREFIX}fsdp-{uuid.uuid4().hex}"
    try:
        res = hf.train(
            init_model_dir=plan.init_dir / "model",
            stream=asm["stream"],
            seq_len=s.seq_len,
            micro_batch=s.micro_batch,
            grad_accum=s.grad_accum,
            steps_total=plan.steps_total,
            steps_run=plan.steps_run,
            lr_peak=checks.lr_peak_of(p),
            warmup_steps=s.warmup_steps,
            seed=s.seed,
            dtype=s.dtype,
            deterministic=deterministic,
            out_model_dir=w_final.path / "model",
            num_gpus=p.num_gpus,
            activation_checkpointing=p.activation_checkpointing,
            scratch_dir=scratch,
            # 판 2 경로는 엔진이 판 1 식을 그대로 계산(lrs = None — 바이트 보존), 판 3 은 일정 목록을 넘김
            lrs=None if plan.legacy else sched.lrs(plan.steps_run),
            trace_v3=not plan.legacy,
            # 판 3 손실 경로(cpt.md §15.5·§15.6) — 둘 다 끔이면 엔진은 이전 판 경로 그대로
            doc_starts=asm["doc_starts"] if p.doc_mask else None,
            fused_loss=p.fused_loss,
        )
    except hf.EngineFailure as e:
        raise Fail(e.kind, e.message, item="train") from e
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    trace = res["trace"]
    used_seq = plan.steps_run * per_step
    tokens_seen = trace[-1]["tokens"]
    # ── trace ──
    (w_trace.path / "trace.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in trace),
        encoding="utf-8",
    )
    order = {
        "seed": s.seed,
        "order_rule": BX.ORDER_RULE_PHASED if plan.phased else BX.ORDER_RULE,
        "sequences": used_seq,
        "first_sha256": asm["first_sha256"],
        "order_sha256": asm["order_sha256"],
    }
    if plan.phased:  # 판 3(§15.3 ④) — 판 1 칸은 그대로, 구간 없는 binidx 는 칸 없음
        order["phases"] = checks.order_phases(asm, plan.steps_run, per_step)
    write_json(w_trace.path / "data_order.json", order)
    # 걸음 시간 — trace 밖(실행마다 달라 trace 바이트 결정성을 깸, D2-0576 ②). logs/ 는 content_id 밖
    write_json(
        w_trace.path / M.LOGS_DIR / "step_seconds.json",
        {
            "scope": "학습 경로만(평가·저장 제외) — 걸음 시작부터 옵티마이저 걸음 뒤 동기화까지",
            "step_seconds": res.get("step_seconds"),
        },
    )
    # ── final ──
    for name in ("tokenizer-audit.json",):
        (w_final.path / name).write_bytes((plan.init_dir / name).read_bytes())
    (w_final.path / "tokenizer").mkdir()
    for f in sorted((plan.init_dir / "tokenizer").iterdir()):
        (w_final.path / "tokenizer" / f.name).write_bytes(f.read_bytes())
    init_meta = json.loads((plan.init_dir / "checkpoint.json").read_text(encoding="utf-8"))
    write_json(
        w_final.path / "checkpoint.json",
        {
            "format": "hf",
            "arch": init_meta["arch"],
            "model_family": init_meta["model_family"],
            "params": init_meta["params"],
            "dtype": "bf16",
            "init": {"mode": "continued", "from_content_id": p.init.content_id},
            "tokenizer_line": plan.init_m.get("tokenizer_line"),
            "step": plan.steps_run,
            "tokens_seen": tokens_seen,
            # init 의 선언·BOS 접두를 값 그대로 이어 적음(ckpt.md §12.1 「cpt 가 낸 체크포인트는 init 의 선언을 그대로 이어받음」, D2-0419) —
            # 학습 뒤 체크포인트를 읽는 eval 이 같은 접두를 쓰고 다음 학습의 precheck 가 접두를 대조할 수 있게(init 에 없으면 칸도 없음). 검사 cpt.declaration_inherited
            **checks.inherited_of(init_meta),
            # 판 3(§15.4 재가열 금지 장치) — 다음 학습의 precheck params.no_rewarm 이 읽음. 판 2 경로는 칸 없음(판 2 바이트 그대로)
            **({} if plan.legacy else {"schedule": sched.record(plan.steps_run, tokens_seen)}),
        },
    )
    # ── measures ──
    wall = round(time.monotonic() - t0, 3)
    rss = peak_rss_mb()
    seen_src = checks.covered_trained(asm, plan.steps_run, per_step, s.seq_len, plan.phased)
    beyond = asm["tokens_in"] - asm["tail"] - seen_src
    n_bound = BX.boundary_labels(asm["doc_starts"], tokens_seen, s.seq_len)
    dropped_labels = n_bound if p.doc_mask else 0
    sample = (
        {"limit": p.limit, "units_in": plan.steps_total, "units_taken": plan.steps_run}
        if p.limit is not None
        else None
    )
    measures = {
        "cpt.tokens_seen": tokens_seen,
        "cpt.steps": plan.steps_run,
        "cpt.loss_first": trace[0]["loss"],
        "cpt.loss_final": trace[-1]["loss"],
        "cpt.data_exhausted": (
            checks.phased_steps(p, asm["steps_available"], None)[2]
            if plan.phased
            else checks.plan_steps(
                s.budget_tokens,
                s.seq_len,
                s.micro_batch,
                s.grad_accum,
                asm["sequences_available"],
                None,
            )[2]
        ),
        # 구간 있는 binidx 는 구간별(§15.3 ① — {main, anneal}), 아니면 판 1 그대로 정수
        "cpt.tail_tokens_dropped": (
            {ph["name"]: ph["tail"] for ph in asm["phases"]} if plan.phased else asm["tail"]
        ),
        "cpt.memory_estimate_gb": plan.memory_estimate_gb,
        "cpt.peak_gpu_mb": res["peak_gpu_mb"],
        "cpt.determinism": res["determinism"],
        # out = 학습한 원 열 토큰(시퀀스 첫 BOS 로 붙인 접두는 원 열 밖이라 빼고 셈) − 손실에서 뺀 경계 표지(마스킹 켬 — cpt.md §15.5)
        "cpt.ledger": {
            "unit": "토큰",
            "in": asm["tokens_in"],
            "out": seen_src - dropped_labels,
            "dropped": {
                "beyond_budget": beyond,
                "tail": asm["tail"],
                **({"doc_boundary_labels": dropped_labels} if p.doc_mask else {}),
            },
        },
        "cpt.sample": sample,
        "cpt.extrapolated_full": None,
        "cpt.test_knobs": test_knobs,
        "cpt.wall_seconds": wall,
        "cpt.peak_rss_mb": rss,
        # 판 3(§15.13) — 구간 없는 binidx 는 null(구간이 없음 — 0 이 아님)
        "cpt.phases": (
            {
                ph["name"]: {
                    "steps": ph["steps"],
                    "tokens": ph["tokens"],
                    "tail_dropped": ph["tokens"] - ph["cover_steps"],
                }
                for ph in asm["phases"]
            }
            if plan.phased
            else None
        ),
        "cpt.schedule": sched.measure(plan.steps_run),
        "cpt.throughput": checks.throughput_of(res.get("step_seconds"), per_step * s.seq_len),
        "cpt.doc_mask": {
            "enabled": p.doc_mask,
            "unit": _blend_doc_unit(plan.train_dir),
            "boundaries_in_trained": n_bound,
            "labels_dropped": dropped_labels,
            "engine_labels_dropped": res.get("labels_dropped") if p.doc_mask else None,
            "selfcheck": res.get("doc_mask_check"),
            "seq_start_bos": "doc_prefix" if plan.seq_prefix else "none",
            "prefix_tokens_inserted": tokens_seen - seen_src,
        },
        "cpt.loss_path": checks.loss_path_of(p),
    }
    if sample is not None:
        ins = [(plan.train_m, plan.train_dir), (plan.init_m, plan.init_dir)]
        measures["cpt.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="토큰",
            wall=wall,
            peak=rss,
            base=base_rss,
            inputs_sample=any(M.is_sample_artifact(m, d) for m, d in ins),
            upstream=extrap.upstream_ratio(ins),
            own_wall=_extrapolate(wall, res, plan.steps_total, plan.steps_run),
        )
    rights = rights_min(rights_of(plan.train_m), rights_of(plan.init_m))
    ignored = {k: getattr(p, k) for k in checks.CACHE_IGNORE}
    bodies = {r: checks.resolved_body(p, r) for r in checks.ROLES}
    _write_common(w_trace.path, bodies["trace"], measures, bundle, argv, out, ignored)
    _write_common(w_final.path, bodies["final"], measures, bundle, argv, out, ignored)
    line = plan.init_m.get("tokenizer_line")
    probs = checks.postcheck(
        w_trace.path, "trace", params=p, manifest_line=line, train_dir=plan.train_dir
    )
    probs += checks.postcheck(
        w_final.path,
        "final",
        params=p,
        manifest_line=line,
        trace_dir=w_trace.path,
        train_dir=plan.train_dir,
        init_dir=plan.init_dir,
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    result: dict[str, Any] = {"cached": {}, "steps_per_second": res["steps_per_second"]}
    for role, w in (("trace", w_trace), ("final", w_final)):
        final = _commit(
            w, role=role, key=plan.keys[role], body=bodies[role], plan=plan, rights=rights
        )
        if (
            test_knobs is None
        ):  # 시험 손잡이가 켜진 산출물은 캐시 포인터에 올리지 않음 — 정상 실행이 재사용하지 않게
            keyindex.record(out, plan.keys[role], final)
        result[role] = final.relative_to(out).as_posix()
        result["cached"][role] = False
    return result


def cmd_train(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = checks.precheck(raw, out, names={**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})})
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            print(
                f"{TOOL}: 시작 전 검사 통과(스텝 {plan.steps_run}/{plan.steps_total}, 메모리 추정 "
                f"{plan.memory_estimate_gb} GB) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
        if plan.failures:  # 사전 점검 실패만 기록(공통 §A1, D2-0194 ⑦ — spine 이 오류 종류로 화면을 분류, 완료 판정에는 안 씀)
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
        return 0
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status = run_dir / ("status.sample.json" if raw.get("limit") is not None else "status.json")
    try:
        res = run_train(bundle, out, argv, t0)
        sps = res.pop("steps_per_second", None)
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
        print(
            f"{TOOL}: 끝 — final {res['final']} · trace {res['trace']}"
            + (f" · {sps} 스텝/초" if sps else "")
        )
        return 0
    except _PrecheckFailed as e:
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
        prog="pmodel_cpt", description="cpt — 추가 사전학습(docs/tools/cpt.md)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("train", help="binidx + checkpoint_hf → checkpoint_native + train_trace")
    r.add_argument("--params", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--run-dir", required=True)
    r.add_argument("--corpus-dir")
    r.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="TrainParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "train":
        return cmd_train(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
