# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭·계약 오류 이름; 명령 줄 출력
"""sft 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_sft train --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_sft postcheck <산출물 디렉터리>
    python -m pmodel_sft toolspec [--check|--write]

산출(train): final(checkpoint_native, 꼴 hf — 틀 출처의 토크나이저·생성 설정·선언을 바이트 그대로, LoRA 면 병합 가중치 + adapter/) · trace(sft_trace). parents = records·init(·chat_source),
rights = 그 입력들의 최솟값(공통 §A9). 시험용 env `PMODEL_SFT_BREAK`(knobs.py) — 켜진 산출은 measure sft.test_knobs 를 남기고 캐시 포인터에 올리지 않음.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap, knobs
from . import chat as C
from . import data as D
from . import schedule as SC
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

DEFAULT_OUTPUTS = {"final": "sft-final", "trace": "sft-trace", "report": "sft-preflight"}
PARTIAL_DIR = "_partial"
TOK_ROOT = "sft-tok"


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
    resumed_from: str | None,
) -> Path:
    p = plan.params
    assert p is not None
    return w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": resumed_from,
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
            "tokenizer_line": plan.src_m.get("tokenizer_line"),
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
    command: str = "train",
) -> None:
    M.write_resolved_config(art, body=body)
    write_json(art / M.MEASURES_NAME, measures)
    M.write_run_context(
        art,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored=ignored,
    )
    write_json(art / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)


def _link_tree(src: Path, dst: Path) -> None:
    """부분 산출 폴더의 내보내기를 산출 자리로 — 파일마다 하드 링크(같은 파일 시스템), 안 되면 복사."""
    import os  # noqa: PLC0415

    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if f.is_dir():
            (dst / rel).mkdir(parents=True, exist_ok=True)
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(f, dst / rel)
        except OSError:
            shutil.copy2(f, dst / rel)


def _copy_template_source(src_dir: Path, art: Path) -> None:
    """틀 출처의 tokenizer/·tokenizer-audit.json·model/generation_config.json 을 바이트 그대로(sft.md §4.1·§10 ⑤)."""
    (art / "tokenizer-audit.json").write_bytes((src_dir / "tokenizer-audit.json").read_bytes())
    (art / "tokenizer").mkdir()
    for f in sorted((src_dir / "tokenizer").iterdir()):
        (art / "tokenizer" / f.name).write_bytes(f.read_bytes())
    g = art / "model" / "generation_config.json"
    if g.exists():
        g.unlink()  # save_pretrained 가 init 에서 이어 쓴 것 — 틀 출처 것으로 바꿈(하드 링크라 부분 산출 원본은 그대로)
    g.write_bytes((src_dir / "model" / "generation_config.json").read_bytes())


def _break_exports(model_dir: Path) -> None:
    """시험 손잡이 — drop_eos(생성 설정 끝 토큰 비움) · config_token(모델 설정 eos 바꿈). 사후 검사 음성 대조 전용."""
    if knobs.drop_eos():
        g = model_dir / "generation_config.json"
        d = json.loads(g.read_text(encoding="utf-8"))
        g.unlink()
        d["eos_token_id"] = []
        g.write_text(json.dumps(d), encoding="utf-8")
    if knobs.config_token():
        c = model_dir / "config.json"
        d = json.loads(c.read_text(encoding="utf-8"))
        c.unlink()
        d["eos_token_id"] = 0
        c.write_text(json.dumps(d), encoding="utf-8")


def lora_spec(
    p: Any, adapter_out: Path | None, *, merge_probe: bool = False
) -> dict[str, Any] | None:
    """엔진 spec 의 lora 칸(sft.md §6.2 — 전체 학습이면 None). base_ref = init content_id(adapter_config.json base_model_name_or_path — 절대 경로 없음)."""
    if p.lora is None:
        return None
    return {
        "spec": p.lora.model_dump(mode="json"),
        "seed": p.seed,
        "base_ref": p.init.content_id,
        "adapter_out": str(adapter_out) if adapter_out is not None else None,
        "merge_probe": merge_probe,
        "break_no_scale": knobs.lora_break() == "no_scale",
    }


def _ckpt_meta(
    plan: checks.Plan, step: int, tokens: int, adapter_sha256: str | None = None
) -> dict[str, Any]:
    p = plan.params
    assert p is not None
    im, sm = plan.init_meta, plan.src_meta
    decl = dict(im.get("declaration") or {})
    decl["chat_template"] = "from_tokenizer"
    decl["thinking"] = (sm.get("declaration") or {}).get("thinking")
    meta: dict[str, Any] = {
        "format": "hf",
        "arch": im["arch"],
        "model_family": im["model_family"],
        "params": im["params"],
        "dtype": "bf16",
        "init": {"mode": "continued", "from_content_id": p.init.content_id},
        "tokenizer_line": plan.src_m.get("tokenizer_line"),
        "step": step,
        "tokens_seen": tokens,
        "declaration": decl,
    }
    if "bos" in im:
        meta["bos"] = im["bos"]
    meta["training"] = {
        "kind": "sft",
        "method": p.training_method,
        "records": p.records.content_id,
        "records_share": p.records_share,
        "chat_source": p.chat_source.content_id if p.chat_source else None,
        "template": {"official_sha256": plan.official_sha, "marks_ref": C.marks_ref()},
        "params_digest": checks.params_digest(p),
        "pilot_digest": checks.pilot_digest(p),
        **checks.training_lora_meta(p, adapter_sha256),  # LoRA 만(sft.md §14 — 전체 학습은 칸 없음)
    }
    if (
        p.lora is not None and knobs.lora_break() == "adapter_sha"
    ):  # 시험 손잡이 — 어댑터 sha 를 틀리게(sft.lora_merged 음성 대조)
        meta["training"]["adapter_sha256"] = "0" * 64
    return meta


def _throughput(step_secs: list[float], trace: list[dict[str, Any]]) -> dict[str, Any]:
    secs = step_secs[1:]
    toks = [r["tokens"] for r in trace[1:]]
    if not secs or not sum(secs):
        return {"tok_s": None, "mfu": None, "step_seconds_p50": None}
    s = sorted(secs)
    return {
        "tok_s": round(sum(toks) / sum(secs), 1),
        "mfu": None,
        "step_seconds_p50": s[len(s) // 2],
    }


def run_train(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    """train 의 전 경로: 시작 전 검사(전수 렌더·가림 → 토큰 캐시) → 학습(재개) → 산출 쓰기 → 종료 검사 → manifest."""
    names = {**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    base_rss = extrap.rss_now_mb()
    tok_root = out / PARTIAL_DIR / TOK_ROOT
    plan = checks.precheck(bundle.get("params") or {}, out, names=names, tok_root=tok_root)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    sv = plan.survey
    assert (
        p is not None
        and sv is not None
        and plan.init_dir is not None
        and plan.src_dir is not None
        and plan.tok_dir is not None
    )
    roles = checks.COMMAND_ROLES["train"]
    test_knobs = knobs.measure()
    if test_knobs is None and set(plan.hits) == set(roles):
        shutil.rmtree(plan.tok_dir, ignore_errors=True)
        return {
            **{r: plan.hits[r].relative_to(out).as_posix() for r in roles},
            "cached": dict.fromkeys(roles, True),
        }
    from . import engine as E  # noqa: PLC0415

    partial = out / PARTIAL_DIR / plan.keys["trace"].split(":")[-1]
    scratch = partial / "scratch"
    final_model = partial / "final_model"
    final_adapter = partial / "final_adapter"
    for d in (scratch, final_model, final_adapter):
        shutil.rmtree(d, ignore_errors=True)
    lrs = SC.lrs(plan.steps_total, float(p.lr or 0), p.schedule.model_dump())
    assert p.records_per_step is not None
    ck = {
        "sig": plan.keys["trace"],
        "first_step": 1,
        "last_step": plan.steps_run,
        "step_tokens": 1,
        "resume_root": str(partial / "state"),
        "resume_every": p.resume_every_steps,
        "save_last": False,
        "export_root": None,
        "export_steps": [],
        "init_state": None,
        "kill_after_state": knobs.kill_after_state(),
        "skip_optim_resume": knobs.skip_optim_resume(),
        "log_prefix": TOOL,
    }
    spec = {
        "init_model_dir": str(plan.init_dir / "model"),
        "tok_dir": str(plan.tok_dir),
        "seed": p.seed,
        "epochs": p.epochs,
        "per_step": p.records_per_step,
        "seq_len": p.seq_len,
        "steps_total": plan.steps_total,
        "steps_run": plan.steps_run,
        "lrs": lrs,
        "deterministic": not knobs.nondeterministic(),
        "out_model_dir": str(final_model),
        "activation_checkpointing": p.memory.activation_checkpointing,
        "fused_loss": p.memory.fused_loss,
        "restart_positions": not knobs.no_record_mask(),
        "device": "cuda",
        "scratch": str(scratch),
        "ck": ck,
        "lora": lora_spec(p, final_adapter),
    }
    try:
        res = E.train(spec, num_gpus=p.num_gpus)
    except E.EngineFailure as e:
        raise Fail(e.kind, e.message, item="train") from e
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    lr_n = (res.get("lora") or {}).get("trainable_params")
    if (
        p.lora is not None and lr_n != plan.lora_params
    ):  # 대상 층 고르기가 두 자리(엔진 · 시작 전 검사)에서 같은지
        raise Fail(
            "internal_error",
            f"엔진이 단 어댑터 매개변수 {lr_n} ≠ 시작 전 검사가 init 가중치 머리에서 센 {plan.lora_params}",
            item="train",
        )
    writers = {r: M.ArtifactWriter(out, tool=TOOL, name=names[r]) for r in roles}
    trace = res["trace"]
    tokens_seen = sum(r["tokens"] for r in trace)
    # ── final ──
    wf = writers["final"]
    _link_tree(final_model, wf.path / "model")
    adapter_sha = None
    if p.lora is not None:  # adapter/(PEFT 꼴 — sft.md §6.2 ④)
        from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

        _link_tree(final_adapter, wf.path / "adapter")
        adapter_sha = LR.file_sha256(wf.path / "adapter" / LR.ADAPTER_WEIGHTS)
    _copy_template_source(plan.src_dir, wf.path)
    _break_exports(wf.path / "model")
    write_json(
        wf.path / "checkpoint.json",
        _ckpt_meta(plan, plan.steps_run, tokens_seen, adapter_sha),
    )
    # ── trace ──
    wt = writers["trace"]
    (wt.path / "trace.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in trace),
        encoding="utf-8",
    )
    sp = D.StepPlan(sv.used, p.epochs, p.records_per_step, p.seed)
    order: dict[str, Any] = {
        "seed": p.seed,
        "order_rule": D.ORDER_RULE,
        "records_used": len(sv.used),
        "records_share": p.records_share,
        "epochs": p.epochs,
        "records_per_step": p.records_per_step,
        "steps": sp.total,
        "dropped_tail": sp.dropped_tail,
        "too_long": len(sv.too_long),
        "epoch_order_sha256": [D.order_sha(o) for o in sp.orders],
    }
    if p.limit is not None:
        order["sample_steps"] = plan.steps_run
    write_json(wt.path / "data_order.json", order)
    write_json(
        wt.path / M.LOGS_DIR / "step_seconds.json",
        {
            "scope": "학습 경로만(저장 제외) — 걸음 시작부터 옵티마이저 걸음 뒤까지",
            "step_seconds": res.get("step_seconds"),
        },
    )
    write_json(wt.path / M.LOGS_DIR / "resume.json", res.get("checkpointing") or {})
    write_json(
        wt.path / M.LOGS_DIR / "selfcheck.json",
        {
            "pack_check": res.get("pack_check"),
            "determinism": res.get("determinism"),
            "device": res.get("device"),
        },
    )
    # ── measures ──
    wall = round(time.monotonic() - t0, 3)
    rss = peak_rss_mb()
    loss_tok = sum(r["loss_tokens"] for r in trace)
    lens = [sv.lengths[r] for r in sv.used]
    sample = (
        {"limit": p.limit, "units_in": plan.steps_total, "units_taken": plan.steps_run}
        if p.limit is not None
        else None
    )
    vers = dict(plan.engine_versions)
    measures: dict[str, Any] = {
        "sft.records": {
            "in": sv.n_in,
            "picked": len(sv.picked),
            "too_long": len(sv.too_long),
            "used": len(sv.used),
            "dropped_tail": sp.dropped_tail,
            "bucket_share": D.bucket_share(sv),
        },
        "sft.records.render_trimmed": sv.trimmed,
        "sft.tokens": {
            "total": tokens_seen,
            "loss": loss_tok,
            "response_share": round(loss_tok / tokens_seen, 6) if tokens_seen else None,
            "per_record": {
                "p50": D.percentile(lens, 0.5),
                "p90": D.percentile(lens, 0.9),
                "max": max(lens) if lens else None,
            },
            "pack_fill": (plan.pack or {}).get("fill"),
        },
        "sft.tokens.boundary_straddle": sv.straddle,
        "sft.steps": {
            "T": plan.steps_total,
            "warmup": plan.warmup,
            "records_per_step": p.records_per_step,
            "run": plan.steps_run,
        },
        "sft.loss": {
            "first": trace[0]["loss"] if trace else None,
            "last": trace[-1]["loss"] if trace else None,
            "start_response_nll": None,
        },
        "sft.lora": checks.lora_measure(plan, p),
        "sft.engine": {
            "torch": vers.get("torch"),
            "transformers": vers.get("transformers"),
            "attn_implementation": "sdpa",
            "flash_attn": False,
            "num_gpus": p.num_gpus,
            "dtype": "bf16",
            "fused_loss": p.memory.fused_loss,
            "activation_checkpointing": p.memory.activation_checkpointing,
            "determinism": res.get("determinism"),
        },
        "sft.throughput": _throughput(res.get("step_seconds") or [], trace),
        # 출발 전 점검·학습 계획은 preflight 명령만(sft.md §11) — 학습 명령은 null(해당 없음)
        "sft.preflight": None,
        "sft.plan": None,
        "sft.sample": sample,
        "sft.extrapolated_full": None,
        "sft.test_knobs": test_knobs,
        "sft.wall_seconds": wall,
        "sft.peak_rss_mb": rss,
    }
    ins = [(plan.records_m, plan.records_dir), (plan.init_m, plan.init_dir)]
    if sample is not None:
        measures["sft.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="걸음",
            wall=wall,
            peak=rss,
            base=base_rss,
            inputs_sample=any(M.is_sample_artifact(m, d) for m, d in ins),
            upstream=extrap.upstream_ratio(ins),
            own_wall=round(
                wall
                - res["train_seconds"]
                + res["train_seconds"] * plan.steps_total / max(1, plan.steps_run),
                3,
            ),
        )
    rights = rights_min(rights_of(plan.records_m), rights_of(plan.init_m))
    if p.chat_source is not None:
        rights = rights_min(rights, rights_of(plan.src_m))
    ignored = {k: v for k, v in p.model_dump(mode="json").items() if k in checks.CACHE_IGNORE}
    bodies = {r: checks.resolved_body(p, r) for r in roles}
    for r in roles:
        _write_common(writers[r].path, bodies[r], measures, bundle, argv, out, ignored)
    probs: list[str] = []
    for r in roles:
        probs += checks.postcheck(
            writers[r].path,
            r,
            params=p,
            manifest_line=plan.src_m.get("tokenizer_line"),
            trace_dir=wt.path,
            records_dir=plan.records_dir,
            init_dir=plan.init_dir,
            src_dir=plan.src_dir,
            used=sv.used,
        )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    result: dict[str, Any] = {"cached": {}, "steps_per_second": res.get("steps_per_second")}
    resumed = (res.get("checkpointing") or {}).get("restarted_at_step")
    resumed_tag = (
        "sha256:" + hashlib.sha256(f"step-{resumed:09d}".encode()).hexdigest() if resumed else None
    )
    for role in ("trace", "final"):
        final = _commit(
            writers[role],
            role=role,
            key=plan.keys[role],
            body=bodies[role],
            plan=plan,
            rights=rights,
            resumed_from=resumed_tag,
        )
        if test_knobs is None:
            keyindex.record(out, plan.keys[role], final)
        result[role] = final.relative_to(out).as_posix()
        result["cached"][role] = False
    shutil.rmtree(partial, ignore_errors=True)
    shutil.rmtree(plan.tok_dir, ignore_errors=True)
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
        plan = checks.precheck(
            raw, out, names={**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}, command=a.cmd
        )
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            print(
                f"{TOOL}: 시작 전 검사 통과(걸음 {plan.steps_run}/{plan.steps_total}, 메모리 추정 {plan.memory_estimate_gb} GB) — "
                "같은 명령을 --precheck-only 없이 돌립니다"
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
        if a.cmd == "preflight":
            from .preflight import run_preflight  # noqa: PLC0415

            res = run_preflight(bundle, out, argv, t0)
        else:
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
        made = " · ".join(f"{r} {res[r]}" for r in checks.COMMAND_ROLES[a.cmd])
        print(f"{TOOL}: 끝 — {made}" + (f" · {sps} 걸음/초" if sps else ""))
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
    ap = argparse.ArgumentParser(prog="pmodel_sft", description="sft — 지시학습(docs/tools/sft.md)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser(
        "train",
        help="mixed_training_jsonl + checkpoint_hf(+ chat_source) → checkpoint_native + sft_trace",
    )
    r.add_argument("--params", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--run-dir", required=True)
    r.add_argument("--corpus-dir")
    r.add_argument("--precheck-only", action="store_true")
    f = sub.add_parser(
        "preflight",
        help="출발 전 점검 — 본 학습과 같은 설정으로 짧게 학습해 점검표·측정·학습 계획 → sft_preflight(sft.md §11)",
    )
    f.add_argument("--params", required=True)
    f.add_argument("--out", required=True)
    f.add_argument("--run-dir", required=True)
    f.add_argument("--corpus-dir")
    f.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="SftParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd in ("train", "preflight"):
        return cmd_train(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
