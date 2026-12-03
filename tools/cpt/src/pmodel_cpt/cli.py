# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail); 명령 줄 출력
"""cpt 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_cpt train|stable|pretrain|preflight|graft --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_cpt postcheck <산출물 디렉터리>
    python -m pmodel_cpt toolspec [--check|--write]

산출: train = final(checkpoint_native, 꼴 hf) · trace(train_trace). stable = trace · points(평가 지점) · state(일정 유지 끝 재개 상태),
pretrain = final · trace · points · merged(감쇠 구간 k 평균) — cpt.md §15.2(구현 회차 C3), preflight = report(cpt_preflight — 점검표·측정·학습 계획,
구현 회차 C4 — preflight.py), graft = final(다른 init 에서 학습한 LoRA 어댑터를 이 init 에 병합 — 학습 없음, cpt.md §15.44 · graft.py).
parents = train·init(이어 학습이면 + resume_from · graft 는 init·adapter), rights = 그 입력들의 최솟값(공통 §A9).
시험용 env `PMODEL_CPT_BREAK=nondeterministic` — 결정 조건을 켜지 않음 · `kill_after_state:<걸음>` — 그 걸음 재개 상태를 쓴 뒤 죽음 ·
`drop_eos` — 내보낸 생성 설정의 끝 토큰을 비움(음성 대조 전용, knobs.py).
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
from . import binidx as BX
from . import series as SR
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

DEFAULT_OUTPUTS = {
    "final": "cpt-final",
    "trace": "cpt-trace",
    "points": "cpt-points",
    "merged": "cpt-merged",
    "train_state": "cpt-state",
}
#: 부분 산출 폴더(spine.md §5.4 ③ — pmodel_core/partial.py 의 PARTIAL_DIR 와 같은 이름)
PARTIAL_DIR = "_partial"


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
    resumed_from: str | None = None,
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
    command: str = checks.COMMAND,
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


def _link_tree(src: Path, dst: Path) -> None:
    """부분 산출 폴더의 내보내기·상태를 산출 자리로 — 파일마다 하드 링크(같은 파일 시스템에서 복사 없음), 안 되면 복사.
    부분 산출은 commit 이 다 끝난 뒤에야 지우므로 사후 검사가 실패해도 재료가 남음."""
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


def _copy_tokenizer(init_dir: Path, art: Path) -> None:
    (art / "tokenizer-audit.json").write_bytes((init_dir / "tokenizer-audit.json").read_bytes())
    (art / "tokenizer").mkdir()
    for f in sorted((init_dir / "tokenizer").iterdir()):
        (art / "tokenizer" / f.name).write_bytes(f.read_bytes())


def _ckpt_meta(
    plan: checks.Plan, init_meta: dict[str, Any], step: int, tokens: int, extra: dict[str, Any]
) -> dict[str, Any]:
    """산출 checkpoint.json(final·points 지점·merged 같은 꼴). 판 2 경로는 schedule 칸 없음(판 2 바이트)."""
    p = plan.params
    sched = plan.schedule
    assert p is not None and sched is not None
    return {
        "format": "hf",
        "arch": init_meta["arch"],
        "model_family": init_meta["model_family"],
        "params": init_meta["params"],
        "dtype": "bf16",
        "init": {"mode": "continued", "from_content_id": p.init.content_id},
        "tokenizer_line": plan.init_m.get("tokenizer_line"),
        "step": step,
        "tokens_seen": tokens,
        # init 의 선언·BOS 접두를 값 그대로 이어 적음(ckpt.md §12.1, D2-0419) — 검사 cpt.declaration_inherited
        **checks.inherited_of(init_meta),
        # 판 3(§15.4 재가열 금지 장치) — 다음 학습의 precheck params.no_rewarm 이 읽음. 판 2 경로는 칸 없음(판 2 바이트 그대로)
        **({} if plan.legacy else {"schedule": sched.record(step, tokens)}),
        **extra,
    }


def _lora_extra(p: Any, d: Path) -> dict[str, Any]:
    """LoRA 체크포인트 한 벌의 checkpoint.json training 칸(adapter_sha256 = d/adapter/ 파일 sha256 — cpt.md §15.24 ⑤). 전체 학습은 칸 없음."""
    if p.lora is None:
        return {}
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    sha = LR.file_sha256(d / "adapter" / LR.ADAPTER_WEIGHTS)
    if (
        knobs.lora_break() == "adapter_sha"
    ):  # 시험 손잡이 — 적은 sha 를 틀리게(cpt.lora_meta·checkpoint.lora_adapter_shape 음성 대조)
        sha = "0" * 64
    return {"training": checks.training_meta(p, sha)}


def _drop_eos(model_dir: Path) -> None:
    """시험 손잡이 drop_eos — 내보낸 생성 설정의 끝 토큰을 비움(사후 검사 cpt.eos_preserved 음성 대조)."""
    g = model_dir / "generation_config.json"
    if g.is_file():
        d = json.loads(g.read_text(encoding="utf-8"))
        d["eos_token_id"] = []
        g.write_text(json.dumps(d), encoding="utf-8")


def watch_spec(
    plan: checks.Plan,
    partial: Path,
    step_tok: int,
    sig: str,
    *,
    points: list[int],
    enforce_5b: bool,
    eval_skip: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """망각 문항 채점 계획(engines/watch.Watcher 의 w — 구현 회차 C5): 묶음 계획·이은 토큰·판정 칸을 부분 산출 폴더 probe_plan/ 에 파일로
    (순위 프로세스가 읽고 measures 가 다시 읽음 — 실행마다 새로 씀). 결과 자리 = 부분 산출 폴더 probe/(같은 서명이면 다시 돌릴 때 재사용).
    〔PT5-impl — cpt.md §15.38〕 eval_form = probe.json.batch 의 {dtype, device}(점검 ⑤b (ⅰ) 꼴 — 시작 전 검사가 아는 값만 통과시킴) ·
    eval_skip = 받은 점검이 같은 probe 로 (ⅰ) 을 통과했을 때 {from_preflight, check}(학습 run — preflight_eval_skip) · train_dtype = 학습 경로 채점 자료형 이름."""
    from array import array  # noqa: PLC0415

    from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415

    p = plan.params
    assert p is not None and plan.probe_doc is not None and plan.probe_batch is not None
    lines = plan.probe_lines
    bp = FG.build_batches(lines, **plan.probe_batch)
    toks = array("i", bp.pop("tokens"))
    scratch = partial / "probe_plan"
    scratch.mkdir(parents=True, exist_ok=True)
    with open(scratch / "probe_tokens.i32", "wb") as f:
        toks.tofile(f)
    bp["n_tokens"] = len(toks)
    write_json(scratch / "probe_rows.json", bp)
    write_json(
        scratch / "probe_meta.json",
        {
            "lines": FG.line_meta(lines),
            "benches": FG.bench_meta(plan.probe_doc),
            "ref": [ln["ref_logprobs"] for ln in lines],
        },
    )
    return {
        "dir": str(partial / "probe"),
        "sig": sig,
        "rows": str(scratch / "probe_rows.json"),
        "tokens": str(scratch / "probe_tokens.i32"),
        "meta": str(scratch / "probe_meta.json"),
        "step_tokens": step_tok,
        "points": points,
        "forgetting": p.forgetting_alarm.model_dump() if p.forgetting_alarm else None,
        "domain": p.domain_alarm.model_dump() if p.domain_alarm else None,
        "domain_level": p.domain_alarm.ci_level if p.domain_alarm else None,
        "enforce_5b": enforce_5b,
        "flip": knobs.watch_flip(),
        "probe": p.probe.content_id if p.probe is not None else None,
        "eval_form": FG.eval_form_of(plan.probe_doc)[0],
        "eval_skip": eval_skip,
        "train_dtype": score_dtype_of(p.schedule.dtype),
    }


def score_dtype_of(dtype: str) -> str:
    """학습 경로 채점 자료형 이름(measure cpt.forgetting_watch·cpt.domain_watch 의 score_dtype · 점검 ⑤b (ⅱ) 의 dtype — cpt.md §15.38 ④-8).
    bf16 학습 = 몸통 bf16(한 장 autocast · 분할 FSDP 혼합 정밀) + 머리(lm_head · 소프트캡) fp32 명시 계산, fp32 학습 = 모두 fp32."""
    return "bf16 · 머리 fp32" if dtype == "bf16" else "fp32"


def preflight_eval_skip(plan: checks.Plan) -> dict[str, Any] | None:
    """학습 run(stable·pretrain)의 점검 ⑤b (ⅰ) 건너뜀(cpt.md §15.38 ④-5): 받은 출발 점검 report.json 의 measures.cpt.preflight.probe_vs_eval 이
    (ⅰ) 을 이 run 의 probe 로 직접 돌려(status run) 통과했으면 {from_preflight: 점검 content_id, check: 그 수}. init 이 같은지는 edges.preflight_same 이
    이미 대조. 아니면(점검이 probe 없이 돎 · 다른 probe · 옛 판 점검이라 칸 없음) None — 0 지점에서 첫 걸음 전에 (ⅰ) 을 함."""
    from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415

    p = plan.params
    pdir = plan.control_dirs.get("preflight")
    if p is None or p.probe is None or p.preflight is None or pdir is None:
        return None
    try:
        rep = json.loads((pdir / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pv = (((rep.get("measures") or {}).get("cpt.preflight") or {}).get("probe_vs_eval")) or None
    if (
        not isinstance(pv, dict)
        or pv.get("status") != "run"
        or pv.get("probe") != p.probe.content_id
        or not FG.check_5b_pass(pv)
    ):
        return None
    return {"from_preflight": p.preflight.content_id, "check": pv}


def watch_measures(
    plan: checks.Plan, w: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """부분 산출 폴더의 기준점·지점 고른 보기 → (measure cpt.forgetting_watch·cpt.domain_watch, 개발 기출 판정 logs 문서 | None).
    measure 는 경보·인정·경보 설정과 무관하게 같은 값(§15.8 · §15.8a 〔D2-0595 — 처분 (b)〕): 개발 기출 지점 = {tokens, acc, diff_pp, ci95}(구간 수준은 계약 상수
    95% — ci_level 은 판정에만). 판정 칸(judged·low·alarm_at — 실행 열쇠 밖 설정 domain_alarm 의 after_tokens·consecutive·ci_level 로 셈)은 trace 산출
    logs/domain_judgment.json 으로(설정이 없거나 개발 기출 부분이 없으면 None)."""
    from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415
    from .engines import watch as W  # noqa: PLC0415

    p = plan.params
    assert p is not None
    base, pts = W.read_results(Path(w["dir"]), w["sig"])
    if base is None:
        raise Fail("internal_error", "망각 문항 기준점 결과가 부분 산출 폴더에 없음", item="watch")
    meta = json.loads(Path(w["meta"]).read_text(encoding="utf-8"))

    def book_at(level: float) -> Any:
        bk = FG.Book(meta["lines"], meta["benches"], base["picks"], level)
        for st in w["points"]:
            tok = st * w["step_tokens"]
            if tok not in pts:
                raise Fail(
                    "internal_error",
                    f"평가 지점 {tok} 토큰의 망각 채점 결과가 없음",
                    item="watch",
                )
            bk.add(tok, pts[tok])
        return bk

    fa = p.forgetting_alarm.model_dump() if p.forgetting_alarm else None
    book95 = book_at(FG.FORGET_CI_LEVEL)
    out = FG.measures_of(book95, fa, None, base["check"])
    out["cpt.forgetting_watch"]["score_dtype"] = w.get("train_dtype")
    dw = out["cpt.domain_watch"]
    if dw.get("part_present"):
        out["cpt.domain_watch"] = {
            "part_present": True,
            "points": [
                {
                    "tokens": pt["tokens"],
                    "acc": pt["acc"],
                    "diff_pp": pt["diff_pp"],
                    "ci95": pt["ci"],
                }
                for pt in dw["points"]
            ],
            "baseline": dw["baseline"],
            "boot_reps": dw["boot_reps"],
            "score_dtype": w.get("train_dtype"),
        }
    else:
        out["cpt.domain_watch"] = {
            "part_present": False,
            "points": [],
            "baseline": None,
            "score_dtype": w.get("train_dtype"),
        }
    da = p.domain_alarm.model_dump() if p.domain_alarm else None
    judgment = None
    if da is not None and dw.get("part_present"):
        level = float(da["ci_level"])
        bk = book95 if level == FG.FORGET_CI_LEVEL else book_at(level)
        dpts = bk.dpoints()
        flags = FG.domain_flags(dpts, da)
        judgment = {
            "ci_level": level,
            "after_tokens": da["after_tokens"],
            "consecutive": da["consecutive"],
            "points": [
                {"tokens": pt["tokens"], "ci": pt["ci"], "judged": f["judged"], "low": f["low"]}
                for pt, f in zip(dpts, flags, strict=True)
            ],
            "alarm_at": FG.domain_alarm_at(dpts, da, None),
            "note": "개발 기출 경보 판정(경보 설정 domain_alarm 으로 셈 — 실행 열쇠 밖이라 measure 가 아니라 logs, cpt.md §15.8a 〔D2-0595〕). alarm_at = 인정과 무관하게 연속 consecutive 번 「뚜렷이 낮음」이 처음 닿은 지점",
        }
    return out, judgment


def run_train(
    bundle: dict[str, Any], out: Path, argv: list[str], t0: float, command: str = checks.COMMAND
) -> dict[str, Any]:
    """명령 하나(train·stable·pretrain — cpt.md §15.2)의 전 경로: 시작 전 검사 → 순서 조립 → 학습(재개·내보내기) → 산출 쓰기 → 종료 검사 → manifest."""
    names = {**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    base_rss = extrap.rss_now_mb()  # 입력을 읽기 전(파이썬·의존 import 몫 — 공통 §A3 base_rss_mb)
    plan = checks.precheck(bundle.get("params") or {}, out, names=names, command=command)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.train_dir is not None and plan.init_dir is not None
    roles = plan.roles
    test_knobs = knobs.measure()
    # 결정 조건 ②~④ = 파라미터 bitwise ∧ 시험 손잡이 꺼짐(cpt.md §15.40 ①)
    deterministic = checks.kernel_deterministic(p)
    if test_knobs is None and set(plan.hits) == set(roles):
        return {
            **{r: plan.hits[r].relative_to(out).as_posix() for r in roles},
            "cached": dict.fromkeys(roles, True),
        }
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    s = p.schedule
    per_step = s.micro_batch * s.grad_accum
    step_tok = per_step * s.seq_len
    sched = plan.schedule
    span = plan.span
    assert sched is not None and span is not None
    # 재개 상태·평가 지점 내보내기·임시 자리의 부분 산출 폴더(spine.md §5.4 ③, 열쇠 = trace 역할의 derivation_key — 모든 명령이 냄).
    # 학습 열 파일·분할 학습 자리(scratch)와 마지막 가중치(final_model)도 여기 — 죽은 run 의 찌꺼기가 출력 루트 `_tmp-` 로 남지 않고,
    # 같은 열쇠로 다시 돌리면 처음에 비우며, commit 이 다 끝나면 폴더째 지움(데이터 검증 C3 지적 ⑧)
    partial = out / PARTIAL_DIR / plan.keys["trace"].split(":")[-1]
    scratch = partial / "scratch"
    final_model = partial / "final_model"
    final_adapter = partial / "final_adapter"
    for d in (scratch, final_model, final_adapter):
        shutil.rmtree(d, ignore_errors=True)
    resumed_from_state = p.resume_from is not None and command == "pretrain"
    ck = None
    if command in checks.SERIES_COMMANDS or p.resume_every_tokens is not None:
        ck = {
            "sig": f"{plan.keys['trace']}:{span.first}:{span.last}",
            "first_step": span.first,
            "last_step": span.last,
            "step_tokens": step_tok,
            "resume_root": str(partial / "state"),
            "resume_every": SR.every_steps(p.resume_every_tokens, step_tok),
            "save_last": "train_state" in roles,
            "export_root": str(partial / "points") if "points" in roles else None,
            "export_steps": plan.point_steps,
            "init_state": str(plan.state_dir / "state")
            if resumed_from_state and plan.state_dir
            else None,
            "kill_after_state": knobs.kill_after_state(),
        }
    watch = None
    # LoRA(cpt.md §15.24 — 구현 회차 C-lora): 어댑터 설정·A 초기값 씨앗(schedule.seed 에서 따로 흐름)·final 의 adapter/ 자리
    lora = (
        {
            "spec": p.lora.model_dump(mode="json"),
            "seed": s.seed,
            "base_ref": p.init.content_id,
            "adapter_out": str(final_adapter),
        }
        if p.lora is not None
        else None
    )
    try:
        # 망각 문항 채점·경보·점검 ⑤b(stable·pretrain — cpt.md §15.8·§15.8a·§15.9 ⑤b, 구현 회차 C5)
        if command in checks.SERIES_COMMANDS:
            assert p.probe is not None
            watch = watch_spec(
                plan,
                partial,
                step_tok,
                f"{plan.keys['trace']}|{p.probe.content_id}",
                points=list(plan.point_steps),
                enforce_5b=True,
                eval_skip=preflight_eval_skip(plan),
            )
        # 시퀀스 첫 BOS 접두(plan.seq_prefix — cpt.md §15.5). 구간 있는 학습 자료는 학습 열을 파일로 흘려 씀(구현 회차 C3 — 실규모 메모리)
        if plan.phased:
            scratch.mkdir(parents=True, exist_ok=True)
            asm = BX.assemble_phased_file(
                plan.train_dir,
                s.seed,
                s.seq_len,
                per_step,
                prefix=plan.seq_prefix,
                path=scratch / "tokens.i32",
            )
            stream, tokens_path = None, str(asm["path"])
        else:
            asm = BX.assemble(plan.train_dir, s.seed, s.seq_len, prefix=plan.seq_prefix)
            stream, tokens_path = asm["stream"], None
        # 닫힌 책 문답 순서(cpt.md §15.33): 순서를 정한 즉시 「먼저 나온 문답 0」 — GPU 첫 걸음 전. 아니면 None
        cb_measure = checks.closed_book_gate(asm, plan.steps_run, per_step, s.seq_len)
        try:
            res = hf.train(
                init_model_dir=plan.init_dir / "model",
                stream=stream,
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
                out_model_dir=final_model if "final" in roles else None,
                num_gpus=p.num_gpus,
                activation_checkpointing=p.activation_checkpointing,
                scratch_dir=scratch,
                # 판 2 경로는 엔진이 판 1 식을 그대로 계산(lrs = None — 바이트 보존), 판 3 은 일정 목록(걸음 1 부터)을 넘김
                lrs=None if plan.legacy else sched.lrs(plan.steps_run),
                trace_v3=not plan.legacy,
                # 판 3 손실 경로(cpt.md §15.5·§15.6) — 둘 다 끔이면 엔진은 이전 판 경로 그대로
                doc_starts=asm["doc_starts"] if p.doc_mask else None,
                fused_loss=p.fused_loss,
                **({"ck": ck} if ck is not None else {}),
                **({"tokens_path": tokens_path} if tokens_path is not None else {}),
                **({"watch": watch} if watch is not None else {}),
                **({"lora": lora} if lora is not None else {}),
            )
        except hf.EngineFailure as e:
            raise Fail(e.kind, e.message, item="train") from e
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    # 산출 쓰기 자리는 학습이 끝난 뒤에 만듦(학습 중 죽으면 출력 루트에 빈 `_tmp-` 가 남지 않게)
    if (
        lora is not None
    ):  # 엔진이 단 어댑터 매개변수 수 = 시작 전 검사가 init 가중치 머리에서 센 P_a(대상 층 고르기 규칙이 두 자리에서 같은지)
        got = (res.get("lora") or {}).get("trainable_params")
        if got != plan.lora_params:
            raise Fail(
                "internal_error",
                f"LoRA 학습 매개변수 수 {got} ≠ 시작 전 검사가 센 {plan.lora_params}(대상 층 고르기가 엔진과 다름)",
                item="train",
            )
    writers = {r: M.ArtifactWriter(out, tool=TOOL, name=names[r]) for r in roles}
    if "final" in roles:
        _link_tree(final_model, writers["final"].path / "model")
        if lora is not None:
            _link_tree(final_adapter, writers["final"].path / "adapter")
    trace = res["trace"]
    used_seq = plan.steps_run * per_step
    tokens_seen = trace[-1]["tokens"]
    init_meta = json.loads((plan.init_dir / "checkpoint.json").read_text(encoding="utf-8"))
    # ── trace ──
    w_trace = writers["trace"]
    (w_trace.path / "trace.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in trace),
        encoding="utf-8",
    )
    order = {
        "seed": s.seed,
        "order_rule": (
            (BX.ORDER_RULE_AFTER if asm.get("closed_book") else BX.ORDER_RULE_PHASED)
            if plan.phased
            else BX.ORDER_RULE
        ),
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
    if (
        ck is not None
    ):  # 재개 기록 — 끊겼다 이었는지는 산출 정체 밖(logs/ — 끊지 않은 run 과 산출이 같아야 하므로)
        write_json(
            w_trace.path / M.LOGS_DIR / "resume.json",
            {
                **(res.get("checkpointing") or {}),
                # 이은 상태 산출(resume_from 입력 — cpt_train_state) · 끊긴 같은 run 의 재시작 걸음은 restarted_at_step(이름이 비슷해 헷갈리지 않게 — §15.22 ③)
                "resumed_from_state": p.resume_from.content_id if p.resume_from else None,
                "first_step": span.first,
                "last_step": span.last,
            },
        )
    watch_m, judgment = (
        watch_measures(plan, watch)
        if watch is not None
        else ({"cpt.forgetting_watch": None, "cpt.domain_watch": None}, None)
    )
    if (
        judgment is not None
    ):  # 개발 기출 판정 칸(경보 설정으로 셈 — 정체 밖 logs, §15.8a 〔D2-0595〕)
        write_json(w_trace.path / M.LOGS_DIR / "domain_judgment.json", judgment)
    if (
        watch is not None
    ):  # 채점 시간·재사용(logs/ — 정체 밖) · 사람 인정 기록은 logs 에만(measure 를 같게 두려고 — §15.8)
        write_json(w_trace.path / M.LOGS_DIR / "watch.json", res.get("watch"))
        acks = {
            k: getattr(p, k).acknowledged_until_tokens
            for k in ("forgetting_alarm", "domain_alarm")
            if getattr(p, k) is not None and getattr(p, k).acknowledged_until_tokens is not None
        }
        if acks:
            write_json(
                w_trace.path / M.LOGS_DIR / "alarm_ack.json",
                {
                    "acknowledged_until_tokens": acks,
                    "note": "사람이 경보를 보고 계속하기로 한 지점 — 그 토큰까지는 경보를 다시 내지 않고 이어 감(measure 는 인정과 무관)",
                },
            )
    # ── final ──
    if "final" in roles:
        w_final = writers["final"]
        _copy_tokenizer(plan.init_dir, w_final.path)
        write_json(
            w_final.path / "checkpoint.json",
            _ckpt_meta(plan, init_meta, plan.steps_run, tokens_seen, _lora_extra(p, w_final.path)),
        )
        if knobs.drop_eos():
            _drop_eos(w_final.path / "model")
    # ── points(평가 지점 — §15.7) ──
    merge_steps = (plan.merge or {}).get("member_steps") or []
    if "points" in roles:
        assert p.checkpoints is not None
        w_pts = writers["points"]
        whys = SR.point_whys(
            span,
            p.checkpoints.eval_points_tokens,
            p.checkpoints.eval_every_tokens_after,
            p.merge_k if command == "pretrain" else None,
            merge_steps,
        )
        series = []
        for st in plan.point_steps:
            tok = st * step_tok
            src = partial / "points" / str(tok)
            dst = w_pts.path / "points" / str(tok)
            _link_tree(src, dst)
            if knobs.drop_eos():
                _drop_eos(dst / "model")
            _copy_tokenizer(plan.init_dir, dst)
            write_json(
                dst / "checkpoint.json",
                _ckpt_meta(plan, init_meta, st, tok, _lora_extra(p, dst)),
            )
            series.append(
                {
                    "tokens_seen": tok,
                    "step": st,
                    "phase": sched.phase_at(st),
                    "merged_member": st in merge_steps,
                    "why": whys[st],
                }
            )
        write_json(w_pts.path / "series.json", {"step_tokens": step_tok, "points": series})
    # ── merged(감쇠 구간 k 평균 — §15.7) ──
    merge_info = None
    if "merged" in roles:
        from . import merge as MG  # noqa: PLC0415

        w_m = writers["merged"]
        members = [partial / "points" / str(st * step_tok) / "model" for st in merge_steps]
        info = MG.average_points(members, w_m.path / "model")
        _copy_tokenizer(plan.init_dir, w_m.path)
        last_m = max(merge_steps)
        merge_info = {
            "rule": p.merge,
            "k": p.merge_k,
            "planned_steps": plan.merge["planned_steps"] if plan.merge else [],
            "member_steps": merge_steps,
            "sample_cut": bool(plan.merge and plan.merge["sample_cut"]),
            "mean": "bf16 지점 가중치를 fp32 로 더해 k 로 나눈 뒤 bf16(걸음 오름차순)",
            "tensors": info["tensors"],
        }
        write_json(
            w_m.path / "checkpoint.json",
            _ckpt_meta(
                plan,
                init_meta,
                last_m,
                last_m * step_tok,
                {
                    "merge": {k: merge_info[k] for k in ("rule", "k", "member_steps", "mean")},
                    # LoRA — 병합 가중치끼리의 평균(어댑터를 따로 평균하지 않음 — cpt.md §15.24 ⑤), 어댑터 파일 없음
                    **(
                        {"training": checks.training_meta(p, None, merged=True)}
                        if p.lora is not None
                        else {}
                    ),
                },
            ),
        )
        if knobs.drop_eos():
            _drop_eos(w_m.path / "model")
    # ── state(일정 유지 끝의 재개 상태 — §15.7, stable) ──
    if "train_state" in roles:
        w_st = writers["train_state"]
        src = partial / "state" / f"step-{plan.steps_run:09d}"
        _link_tree(src, w_st.path / "state")
        write_json(
            w_st.path / "state.json",
            {
                "step": plan.steps_run,
                "tokens_seen": tokens_seen,
                "phase_at_end": sched.phase_at(plan.steps_run),
                "schedule": sched.record(plan.steps_run, tokens_seen),
                "num_gpus": p.num_gpus,
                "binidx": p.train.content_id,
                "init": p.init.content_id,
                "params_digest": SR.resume_digest(checks.params_for_identity(p)),
                # 상태 꼴 — 한 장 경로 torch.save(model.pt·optim.pt) | 분할 경로 DCP 분할 파일(같은 장 수로만 이어 감 — §15.14)
                "format": "torch_save" if (w_st.path / "state" / "model.pt").is_file() else "dcp",
                # LoRA 상태(어댑터·그 옵티마이저 상태만 — cpt.md §15.24 ⑤). 전체 학습 상태는 칸 없음(없으면 full — 판 3 바이트 그대로)
                **(
                    {"training_method": "lora", "lora": p.lora.model_dump(mode="json")}
                    if p.lora is not None
                    else {}
                ),
            },
        )
    # ── measures ──
    wall = round(time.monotonic() - t0, 3)
    rss = peak_rss_mb()
    seen_src = checks.covered_trained(asm, plan.steps_run, per_step, s.seq_len, plan.phased)
    beyond = asm["tokens_in"] - asm["tail"] - seen_src
    # stable 이 맡지 않는 감쇠 구간(A…T) 토큰은 「예산 밖」이 아니라 이은 pretrain 이 셈 — 사유 deferred_anneal(§15.22 ③)
    deferred = (
        checks.deferred_anneal_tokens(asm, plan.steps_total, per_step, s.seq_len)
        if command == "stable"
        else 0
    )
    beyond -= deferred
    n_bound = BX.boundary_labels(asm["doc_starts"], tokens_seen, s.seq_len)
    dropped_labels = n_bound if p.doc_mask else 0
    sample = (
        {
            "limit": p.limit,
            "units_in": span.planned_last - span.first + 1,
            "units_taken": span.steps,
        }
        if p.limit is not None
        else None
    )
    measures = {
        "cpt.tokens_seen": tokens_seen,
        "cpt.steps": span.steps,
        "cpt.loss_first": next(r["loss"] for r in trace if r["step"] == span.first),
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
        # out = 학습한 원 열 토큰(시퀀스 첫 BOS 로 붙인 접두는 원 열 밖이라 빼고 셈) − 손실에서 뺀 경계 표지(마스킹 켬 — cpt.md §15.5).
        # 이어 학습(resume_from)은 같은 학습의 누적(걸음 1…T — 앞 run 몫 포함, 설계 범위 — 가중치가 담은 학습 전체)
        "cpt.ledger": {
            "unit": "토큰",
            "in": asm["tokens_in"],
            "out": seen_src - dropped_labels,
            "dropped": {
                "beyond_budget": beyond,
                "tail": asm["tail"],
                **({"doc_boundary_labels": dropped_labels} if p.doc_mask else {}),
                **({"deferred_anneal": deferred} if command == "stable" else {}),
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
        # 이번 실행이 잰 걸음만(이은 pretrain 은 A…T — 이어 받은 앞 run 의 걸음 시간은 다른 실행에서 잰 값이라 섞지 않음, §15.22 ③)
        "cpt.throughput": checks.throughput_of(
            checks.run_steps(res.get("step_seconds"), span.first, span.last), step_tok
        ),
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
        # 판 3 C3(§15.7) — 평가 지점·병합·디스크 어림. 그 역할을 내지 않는 명령은 null(해당 없음)
        "cpt.points": (
            {
                "count": len(plan.point_steps),
                "steps": plan.point_steps,
                "tokens_seen": [st * step_tok for st in plan.point_steps],
            }
            if "points" in roles
            else None
        ),
        "cpt.merge": merge_info,
        "cpt.disk": plan.disk,
        # 출발 전 점검·학습 계획은 preflight 명령만(§15.13) — 학습 명령은 null(해당 없음)
        "cpt.preflight": None,
        "cpt.plan": None,
        # 학습 중 망각·개발 기출 감시(stable·pretrain — §15.8·§15.8a). train 은 null(감시하지 않는 명령)
        **watch_m,
        # LoRA(cpt.md §15.24 ⑨) — 전체 학습이면 null(재지 않음)
        "cpt.lora": checks.lora_measure(plan, p, int(init_meta.get("params") or 0)),
        # 닫힌 책 문답 순서(cpt.md §15.33 · mix.md §38.3 ⑧) — 닫힌 책 표지 없는 binidx 는 null(해당 없음)
        "cpt.closed_book_order": cb_measure,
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
            own_wall=_extrapolate(wall, res, span.planned_last - span.first + 1, span.steps),
        )
    rights = rights_min(rights_of(plan.train_m), rights_of(plan.init_m))
    if plan.state_dir is not None:  # 이어 학습 상태도 조상(권리 최솟값 — §15.2)
        rights = rights_min(rights, rights_of(M.read_manifest(plan.state_dir) or {}))
    ignored = {k: v for k, v in p.model_dump(mode="json").items() if k in checks.CACHE_IGNORE}
    bodies = {r: checks.resolved_body(p, r, command) for r in roles}
    for r in roles:
        _write_common(writers[r].path, bodies[r], measures, bundle, argv, out, ignored, command)
    line = plan.init_m.get("tokenizer_line")
    probs: list[str] = []
    ctx = {
        "params": p,
        "manifest_line": line,
        "train_dir": plan.train_dir,
        "init_dir": plan.init_dir,
        "command": command,
        "trace_dir": w_trace.path,
        "points_dir": writers["points"].path if "points" in roles else None,
    }
    for r in roles:
        probs += checks.postcheck(writers[r].path, r, **ctx)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    result: dict[str, Any] = {"cached": {}, "steps_per_second": res["steps_per_second"]}
    resumed = (res.get("checkpointing") or {}).get("restarted_at_step")
    resumed_tag = (
        "sha256:" + hashlib.sha256(f"step-{resumed:09d}".encode()).hexdigest() if resumed else None
    )
    for role in ("trace", *[r for r in roles if r != "trace"]):
        final = _commit(
            writers[role],
            role=role,
            key=plan.keys[role],
            body=bodies[role],
            plan=plan,
            rights=rights,
            resumed_from=resumed_tag,
        )
        if (
            test_knobs is None
        ):  # 시험 손잡이가 켜진 산출물은 캐시 포인터에 올리지 않음 — 정상 실행이 재사용하지 않게
            keyindex.record(out, plan.keys[role], final)
        result[role] = final.relative_to(out).as_posix()
        result["cached"][role] = False
    # 그 열쇠의 산출을 모두 commit 한 뒤에 부분 산출 폴더를 지움(spine.md §5.4 「정리」 — 실패·중단 run 은 남김)
    shutil.rmtree(partial, ignore_errors=True)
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
        if not plan.failures and a.cmd == "graft":
            print(
                f"{TOOL}: 시작 전 검사 통과(이식 — 디스크 어림 {(plan.disk or {}).get('estimate_bytes')} 바이트) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
        elif not plan.failures:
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
        if a.cmd == "preflight":
            from .preflight import run_preflight  # noqa: PLC0415

            res = run_preflight(bundle, out, argv, t0)
        elif a.cmd == "graft":  # §15.44 — 어댑터 이식(학습 없음)
            from .graft import run_graft  # noqa: PLC0415

            res = run_graft(bundle, out, argv, t0)
        else:
            res = run_train(bundle, out, argv, t0, a.cmd)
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
        print(f"{TOOL}: 끝 — {made}" + (f" · {sps} 스텝/초" if sps else ""))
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
    helps = {
        "train": "binidx + checkpoint_hf → checkpoint_native + train_trace",
        "stable": "예열 → 일정 유지 끝(감쇠 시작 직전)까지 → train_trace + 평가 지점 + 재개 상태(cpt.md §15.2)",
        "pretrain": "처음부터 끝까지(또는 resume_from 상태에서 감쇠 구간만) → final + train_trace + 평가 지점 + 병합(cpt.md §15.2)",
        "preflight": "출발 전 점검 — 본 학습과 같은 설정으로 앞 몫만 학습해 점검표·측정·학습 계획 → cpt_preflight(cpt.md §15.9)",
        "graft": "어댑터 이식 — 다른 init 에서 학습한 LoRA 어댑터(adapter)를 이 init 에 병합 → checkpoint_native(학습 없음, cpt.md §15.44)",
    }
    for cmd, h in helps.items():
        r = sub.add_parser(cmd, help=h)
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
    if a.cmd in checks.COMMAND_ROLES:
        return cmd_train(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
