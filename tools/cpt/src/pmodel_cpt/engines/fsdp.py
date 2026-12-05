# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N818, T201 — 계약 오류 이름·순위 0 의 진행 출력
"""엔진 hf 의 분할 학습 갈래 — GPU 여러 장, PyTorch FSDP2(`fully_shard`)(docs/tools/cpt.md §13).

`num_gpus ≥ 2` 일 때만 쓴다(1 이면 hf.train 의 지금 경로가 그대로 — 이 모듈을 import 하지 않음).

구조 — pmodel CLI 가 도구를 **한 프로세스**로 부르는 것은 그대로고, 그 프로세스(부모)가 순위 프로세스 `num_gpus` 개를
`python -m pmodel_cpt.engines.fsdp <spec.json>` 로 띄운다(`torch.multiprocessing.spawn` 이 아닌 자체 띄우기 — 이유: spawn 은
부모의 `__main__`(= `python -m pmodel_cpt` 의 모듈 최상위)을 다시 실행하고, 부모가 죽으면 순위 프로세스가 GPU 를 쥔 채 남기 때문.
여기서는 PR_SET_PDEATHSIG 로 부모가 죽으면 순위도 같이 죽게 한다). 부모는 토큰열을 임시 파일로 내리고 순위 프로세스는 그것을 mmap 으로
읽는다(순위마다 열 전체를 메모리에 올리지 않음). **순위 0 만** 가중치·결과 JSON 을 쓴다 — 산출물 파일(trace·manifest 포함)은 부모(=도구)가 쓴다.

데이터·손실 — 한 걸음의 시퀀스 `micro_batch × grad_accum` 개를 순서대로 놓고 순위 r 이 연속한 `1/num_gpus` 몫을 맡는다(num_gpus 로 나누어떨어져야 함 —
params 검사). 장은 그 몫을 최대 `micro_batch` 시퀀스씩 잘라 돌리고, 손실은 시퀀스 수로 가중해 장 평균 → 순위 평균(전역 평균)이라 한 걸음의
전체 토큰 수·순서·손실 정의가 num_gpus 와 무관하다.

혼합 정밀 — dtype = bf16 이면 `MixedPrecisionPolicy(param_dtype=bf16, reduce_dtype=fp32)`(주 가중치·기울기 몫·Adam 은 fp32, 계산·모으기는 bf16)로
지금 경로의 「fp32 주 가중치 + bf16 autocast」와 같은 뜻. fp32 이면 혼합 없음.
"""

from __future__ import annotations

import json
import math
import os
import signal
import subprocess
import sys
import time
import traceback
from array import array
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

from .hf import (
    ATTN_IMPLEMENTATION,
    CUBLAS_WORKSPACE,
    OPT_V1,
    EngineFailure,
    _share_mode,
    checkpointer,
    determinism_setup,
    lr_at,
    seed_all,
    weight_decay_for,
)

#: 순위 프로세스가 서로를 기다리는 한도(분) — 한 순위가 멎으면 이 시간 뒤 모두 실패(부모는 죽은 순위를 먼저 알아채 정리)
DIST_TIMEOUT_MIN = 30
SPEC_NAME = "spec.json"
RESULT_NAME = "result.json"


# ─────────────────────────── 부모(도구 프로세스) ───────────────────────────


def _pdeathsig() -> None:  # pragma: no cover — 자식 프로세스에서만
    """부모가 죽으면 SIGKILL (리눅스 prctl PR_SET_PDEATHSIG)."""
    try:
        import ctypes  # noqa: PLC0415

        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)
    except OSError:
        pass


def _kill_all(procs: list[subprocess.Popen]) -> None:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    t_end = time.monotonic() + 10
    for p in procs:
        try:
            p.wait(timeout=max(0.1, t_end - time.monotonic()))
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def _tail(path: Path, n: int = 12) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError:
        return ""


def train_sharded(
    *,
    init_model_dir: Path,
    stream: array,
    seq_len: int,
    micro_batch: int,
    grad_accum: int,
    steps_total: int,
    steps_run: int,
    lr_peak: float,
    warmup_steps: int,
    seed: int,
    dtype: str,
    deterministic: bool,
    out_model_dir: Path | None,
    num_gpus: int,
    activation_checkpointing: bool,
    scratch_dir: Path,
    device: str = "cuda",
    lrs: list[float] | None = None,
    trace_v3: bool = False,
    doc_starts: array | None = None,
    fused_loss: bool = False,
    ck: dict[str, Any] | None = None,
    tokens_path: str | None = None,
    ref_first: bool = False,
    undo_determinism: bool = False,
    watch: dict[str, Any] | None = None,
    lora: dict[str, Any] | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """순위 프로세스 num_gpus 개로 학습하고 out_model_dir 에 bf16 safetensors 통짜로 저장. 반환은 hf.train 과 같은 꼴.

    device = "cuda"(nccl, 순위 r = cuda:r) | "cpu"(gloo — 시험 전용, 작은 가짜 모델).
    doc_starts·fused_loss = 판 3 손실 경로(engines/lossfn — hf.train 과 같은 뜻). 문서 머리는 임시 파일로 내려 순위가 mmap 으로 읽음.
    ck·tokens_path = hf.train 과 같은 뜻(구현 회차 C3 — 재개 상태는 DCP 분할 파일, 학습 열 파일이 있으면 내리지 않고 그대로 mmap).
    out_model_dir = None 이면 마지막 가중치를 쓰지 않음(stable).
    ref_first = 출발 점검 ① 기준 손실(hf.train 과 같은 뜻 — 순위마다 자기 몫을 재 합침). undo_determinism 은 받기만 함(순위 프로세스는 새로 떠 끌 것이 없음).
    lora = LoRA 학습(hf.train 과 같은 뜻 — cpt.md §15.24, 구현 회차 C-lora). 층 묶음 하나에 동결 기반·학습 어댑터가 섞여 분할됨(§15.24 ④).
    """
    per_step = micro_batch * grad_accum
    if per_step % num_gpus:
        raise ValueError(f"micro_batch × grad_accum = {per_step} 가 num_gpus {num_gpus} 로 안 나뉨")
    n_tok = steps_run * per_step * seq_len
    scratch_dir.mkdir(parents=True, exist_ok=True)
    if tokens_path is not None:
        tok_path = Path(tokens_path)
    else:
        tok_path = scratch_dir / "tokens.i32"
        tok = stream[:n_tok] if stream.typecode == "i" else array("i", stream[:n_tok])
        with open(tok_path, "wb") as f:
            tok.tofile(f)
        del tok
    starts_path = None
    if doc_starts is not None:
        starts_path = scratch_dir / "doc_starts.i64"
        st = doc_starts if doc_starts.typecode == "q" else array("q", doc_starts)
        with open(starts_path, "wb") as f:
            st.tofile(f)
    spec = {
        "init_model_dir": str(init_model_dir),
        "tokens": str(tok_path),
        "seq_len": seq_len,
        "micro_batch": micro_batch,
        "grad_accum": grad_accum,
        "steps_total": steps_total,
        "steps_run": steps_run,
        "lr_peak": lr_peak,
        "warmup_steps": warmup_steps,
        "seed": seed,
        "dtype": dtype,
        "deterministic": deterministic,
        "out_model_dir": str(out_model_dir) if out_model_dir is not None else None,
        "num_gpus": num_gpus,
        "activation_checkpointing": activation_checkpointing,
        "device": device,
        "scratch": str(scratch_dir),
        "lrs": lrs,
        "trace_v3": trace_v3,
        "doc_starts": str(starts_path) if starts_path is not None else None,
        "n_doc_starts": len(doc_starts) if doc_starts is not None else 0,
        "fused_loss": fused_loss,
        "ck": ck,
        "ref_first": ref_first,
        "watch": watch,
        "lora": lora,
    }
    (scratch_dir / SPEC_NAME).write_text(json.dumps(spec), encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)  # 부모가 본 import 경로 그대로
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["TOKENIZERS_PARALLELISM"] = "false"
    if deterministic:
        env["CUBLAS_WORKSPACE_CONFIG"] = CUBLAS_WORKSPACE
    procs: list[subprocess.Popen] = []
    logs: list[Path] = []
    try:
        for r in range(num_gpus):
            logf = scratch_dir / f"rank{r}.log"
            logs.append(logf)
            procs.append(
                subprocess.Popen(  # noqa: S603 — 같은 인터프리터·같은 모듈
                    [
                        sys.executable,
                        "-P",
                        "-m",
                        "pmodel_cpt.engines.fsdp",
                        str(scratch_dir / SPEC_NAME),
                    ],
                    env={**env, "RANK": str(r), "WORLD_SIZE": str(num_gpus), "LOCAL_RANK": str(r)},
                    stdout=None if r == 0 else open(logf, "w", encoding="utf-8"),  # noqa: SIM115
                    stderr=subprocess.STDOUT if r != 0 else None,
                    preexec_fn=_pdeathsig,  # noqa: PLW1509
                )
            )
        log(
            f"cpt: 분할 학습 — 순위 {num_gpus}개({device}), 장당 한 걸음 {per_step // num_gpus} 시퀀스"
        )
        while True:
            codes = [p.poll() for p in procs]
            if all(c == 0 for c in codes):
                break
            if any(
                c not in (None, 0) for c in codes
            ):  # 하나라도 실패 — 나머지는 집합 연산에서 멎어 있으니 정리
                _kill_all(procs)
                break
            time.sleep(0.2)
        codes = [p.returncode for p in procs]
    finally:
        _kill_all(procs)
    bad = [r for r, c in enumerate(codes) if c != 0]
    if bad:
        _raise_worker_failure(scratch_dir, bad, codes, logs)
    res = json.loads((scratch_dir / RESULT_NAME).read_text(encoding="utf-8"))
    return res


_SECONDARY = ("Connection closed by peer", "NCCL", "ProcessGroup", "Timed out", "watchdog")


def _raise_worker_failure(
    scratch: Path, bad: list[int], codes: list[int], logs: list[Path]
) -> None:
    errs = []
    for r in range(len(codes)):
        p = scratch / f"err_rank{r}.json"
        if p.is_file():
            errs.append((r, json.loads(p.read_text(encoding="utf-8"))))
    # 계약 오류 이름으로 옮길 수 있는 것 먼저
    for kind in (
        "oom",
        "nan_loss",
        "param_value_not_implemented",
        "preflight_check_failed",
        "forgetting_alarm",
        "domain_alarm",
    ):
        for r, e in errs:
            if e.get("kind") == kind:
                # 사람이 판단할 멈춤(점검·경보)은 모든 순위가 같은 판정이라 순위 이름을 붙이지 않음
                human = kind in ("preflight_check_failed", "forgetting_alarm", "domain_alarm")
                raise EngineFailure(
                    kind, str(e.get("message")) if human else f"순위 {r}: {e.get('message')}"
                )
    detail = ""
    # 한 순위가 죽으면 나머지는 「상대가 끊김」류 오류를 내므로 그런 것은 뒤로(원인이 앞에 오게)
    errs.sort(key=lambda re: any(w in str(re[1].get("message")) for w in _SECONDARY))
    for r, e in errs:
        detail += f"\n[순위 {r}] {e.get('traceback') or e.get('message')}"
    if not detail:
        detail = "\n" + "\n".join(f"[순위 {r} 로그]\n{_tail(logs[r])}" for r in bad if r)
    raise RuntimeError(f"분할 학습 순위 프로세스 실패(종료 코드 {codes}){detail}")


# ─────────────────────────── 순위 프로세스 ───────────────────────────


def _wrap_blocks(model: Any) -> list[Any]:
    """FSDP 묶음 단위 = HF 가 「쪼개지 않는 모듈」로 선언한 층(`_no_split_modules`). 없으면 가장 긴 ModuleList 의 원소."""
    import torch  # noqa: PLC0415

    names = set(getattr(model, "_no_split_modules", None) or ())
    blocks = [m for m in model.modules() if type(m).__name__ in names]
    if blocks:
        return blocks
    lists = [m for m in model.modules() if isinstance(m, torch.nn.ModuleList) and len(m) > 1]
    return list(max(lists, key=len)) if lists else []


def _shard_model(model: Any, device_type: str, world: int, bf16: bool, root: Any = None) -> None:
    """층 묶음은 model 안에서 찾고, 뿌리 묶음은 root(판 3 손실 경로의 감싼 모듈 — lossfn.make_lm) 또는 model."""
    import torch  # noqa: PLC0415
    from torch.distributed.device_mesh import init_device_mesh  # noqa: PLC0415
    from torch.distributed.fsdp import MixedPrecisionPolicy, fully_shard  # noqa: PLC0415

    mesh = init_device_mesh(device_type, (world,))
    kw: dict[str, Any] = {"mesh": mesh}
    if bf16:
        kw["mp_policy"] = MixedPrecisionPolicy(
            param_dtype=torch.bfloat16, reduce_dtype=torch.float32
        )
    for b in reversed(_wrap_blocks(model)):  # 안쪽부터
        fully_shard(b, **kw)
    # 뿌리 묶음 = 임베딩·lm_head(묶인 것은 한 번)·마지막 노름·남은 것
    fully_shard(model if root is None else root, **kw)


def _full_bf16_state(model: Any, rank: int) -> dict[str, Any]:
    """분할 상태를 bf16 으로 낮춰 모은다(모든 순위가 같은 순서로 집합 연산에 참여, 순위 0 만 CPU 로 받음).
    `get_model_state_dict(full_state_dict=True, cpu_offload=True)` 와 같은 뜻이되 fp32 통짜를 만들지 않음 — 저장은 어차피 bf16."""
    import torch  # noqa: PLC0415
    from torch.distributed.tensor import DTensor  # noqa: PLC0415

    out: dict[str, Any] = {}
    seen: dict[int, Any] = {}  # 묶인 가중치(임베딩 = lm_head)는 한 번만 모음
    for k, v in model.state_dict(keep_vars=True).items():
        key = id(v)
        if key not in seen:
            t = v.detach()
            if t.is_floating_point():
                t = t.to(torch.bfloat16)  # 지금 경로의 model.to(bf16) 과 같은 반올림(fp32 → bf16)
            if isinstance(t, DTensor):
                t = t.full_tensor()
            seen[key] = t.cpu() if rank == 0 else None
        if rank == 0:
            out[k] = seen[key]
    return out


def _worker(spec: dict[str, Any]) -> None:
    import torch  # noqa: PLC0415
    import torch.distributed as dist  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    rank, world = int(os.environ["RANK"]), int(os.environ["WORLD_SIZE"])
    scratch = Path(spec["scratch"])
    device_type = spec["device"]
    if device_type == "cuda":
        torch.cuda.set_device(rank)
        dev = torch.device("cuda", rank)
        backend = "nccl"
    else:
        dev = torch.device("cpu")
        backend = "gloo"
    init_kw: dict[str, Any] = {
        "backend": backend,
        "init_method": f"file://{scratch / 'rendezvous'}",
        "rank": rank,
        "world_size": world,
        "timeout": timedelta(minutes=DIST_TIMEOUT_MIN),
    }
    if device_type == "cuda":
        init_kw["device_id"] = dev
    dist.init_process_group(**init_kw)
    seed_all(
        spec["seed"], cuda=device_type == "cuda"
    )  # torch + 파이썬 random(tr-5 — 한 장 경로와 같은 순서)
    det = determinism_setup(bool(spec["deterministic"]))
    det["single_device"] = (
        world == 1
    )  # 여러 장이면 모으기·줄이기의 합산 순서까지 비트 단위로 고정하지 못함 → ok = false(cpt.md §13.4)
    det["ok"] = all(v for k, v in det.items() if k != "ok")
    seq, mb, ga = spec["seq_len"], spec["micro_batch"], spec["grad_accum"]
    steps_run, steps_total = spec["steps_run"], spec["steps_total"]
    per_step = mb * ga
    local = per_step // world
    chunk = min(mb, local)
    bf16 = spec["dtype"] == "bf16"
    from .watch import Watcher  # noqa: PLC0415

    wt = Watcher(
        spec.get("watch"),
        rank=rank,
        world=world,
        sharded=True,
        dev=dev,
        autocast=False,  # 혼합 정밀은 FSDP 정책(param_dtype)이 맡음 — 학습 순전파와 같은 자료형
        log=(lambda m: print(m, flush=True)) if rank == 0 else (lambda m: None),
    )
    # 점검 ⑤b (ⅰ) eval 동형 채점 — 학습 모델을 세우기 전에 순위마다 init 을 eval 꼴로 따로 올려 묶음을 통째로 나눠 잼(cpt.md §15.38 ④-1)
    wt.pre_model(spec["init_model_dir"])

    model, info = transformers.AutoModelForCausalLM.from_pretrained(
        spec["init_model_dir"],
        dtype=torch.float32,
        attn_implementation=ATTN_IMPLEMENTATION,
        output_loading_info=True,
    )
    missing = list(info.get("missing_keys") or ())
    if (
        rank == 0 and missing
    ):  # 체크포인트에 없는 가중치는 조용히 난수 초기화됨(v1 gemma4 사고: 손실 13~14) — 막지는 않고 크게 알림
        print(
            f"cpt: 경고 — init 체크포인트에 없는 가중치 {len(missing)}개는 난수 초기화됨: {missing[:5]}",
            flush=True,
        )
    model.train()
    from .hf import lora_attach, trainable  # noqa: PLC0415

    lora = spec.get("lora")
    lspec = lora_attach(
        model, lora, spec["dtype"]
    )  # LoRA(cpt.md §15.24 ④) — 분할 전에 달기(모든 순위가 같은 씨앗으로 같은 A)
    if spec["activation_checkpointing"]:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    v3_loss = bool(spec.get("doc_starts")) or bool(spec.get("fused_loss"))
    lm = None
    if v3_loss:  # 판 3 손실 경로 — 감싼 모듈이 FSDP 뿌리(lm_head 를 따로 부르는 융합 손실도 뿌리 순전파 훅 안에서 돎)
        from . import lossfn  # noqa: PLC0415

        lm = lossfn.make_lm(
            model, fused=bool(spec.get("fused_loss")), softcap=lossfn.softcap_of(model)
        )
    _shard_model(model, device_type, world, bf16, root=lm)
    n_lora = None
    if lspec is not None:  # 학습 매개변수 수(분할 전 모양 — DTensor 의 numel 은 전체 모양)
        n_lora = sum(p.numel() for p in trainable(model))
    opt = torch.optim.AdamW(
        model.parameters() if lspec is None else trainable(model),
        lr=spec["lr_peak"],
        betas=OPT_V1["betas"],
        eps=OPT_V1["eps"],
        weight_decay=weight_decay_for(lspec),
    )
    tokens = torch.from_file(
        spec["tokens"], shared=False, size=steps_run * per_step * seq, dtype=torch.int32
    ).view(steps_run, per_step, seq)
    starts_t = None
    mask_check = None
    if spec.get("doc_starts"):
        starts_t = torch.from_file(
            spec["doc_starts"], shared=False, size=int(spec["n_doc_starts"]), dtype=torch.int64
        )
        # 모든 순위가 같은 입력(학습 열 첫 시퀀스)으로 — 순전파 집합 연산에 함께 참여
        mask_check = lossfn.doc_mask_selfcheck(
            lm, tokens[0, 0].to(dev), int(model.config.get_text_config().vocab_size)
        )
        if not mask_check["ok"]:
            from .hf import lossfn_mask_message  # noqa: PLC0415

            raise EngineFailure("param_value_not_implemented", lossfn_mask_message(mask_check))
    ckp = checkpointer(
        spec.get("ck"),
        sharded=True,
        rank=rank,
        world=world,
        cuda=device_type == "cuda",
        init_model_dir=spec["init_model_dir"],
        attn=ATTN_IMPLEMENTATION,
        lora=lora,
        log=(lambda m: print(m, flush=True)) if rank == 0 else (lambda m: None),
    )
    flat_rows = tokens.view(steps_run * per_step, seq)

    def batch_of(s: int) -> tuple[Any, Any]:
        """자료 선택기(tr-11) — 걸음 s 의 이 순위 몫 (전역 시퀀스 번호, 시퀀스 [local, seq]). 학습 고리와 상태 지문이 같이 씀(밀림 0 이면 이전 판과 같은 값)."""
        base = (s - 1) * per_step + rank * local
        if not ckp.data_shift:
            mine = tokens[s - 1, rank * local : (rank + 1) * local]
            return base + torch.arange(local), mine
        idx = (base + ckp.data_shift + torch.arange(local)) % (steps_run * per_step)
        return idx, flat_rows[idx]

    from .hf import fp_selector  # noqa: PLC0415

    ckp.data_selector = fp_selector(
        batch_of, last_step=steps_run, per_step=per_step, rank=rank, order=tokens
    )
    ref_loss = None
    if spec.get(
        "ref_first"
    ):  # 출발 점검 ① — 재개 전(init 가중치), 첫 걸음의 이 순위 몫을 재 순위 합
        from . import lossfn as lf  # noqa: PLC0415

        mine0 = tokens[0, rank * local : (rank + 1) * local]
        chunks = [
            (
                mine0[i : i + chunk].to(dtype=torch.long),
                rank * local + i + torch.arange(min(chunk, local - i)),
            )
            for i in range(0, local, chunk)
        ]
        tot, cnt = lf.ref_loss_sums(
            model if lm is None else lm,
            chunks,
            starts_t,
            seq,
            dev,
            wrapped=lm is not None,
            autocast=False,
        )
        red = torch.tensor([tot, float(cnt)], dtype=torch.float64, device=dev)
        dist.all_reduce(red)
        ref_loss = float(red[0] / red[1]) if float(red[1]) else None
    root_m = lm if lm is not None else model
    wt.baseline(
        root_m, model
    )  # 망각 문항 기준점·점검 ⑤b — 재개 전(init 가중치), 첫 걸음 전(구현 회차 C5 — 모든 순위)
    st0 = ckp.restore(model, opt)  # 부분 산출 재개 상태 · 이어 학습 상태 · 처음(구현 회차 C3)
    trace: list[dict[str, Any]] = st0["trace"]
    step_secs: list[float] = st0["step_seconds"]
    dropped_total = st0["labels_dropped"]
    first = st0["start"]
    al = wt.check_restart(first, root_m, model)
    if al is not None:
        raise EngineFailure(al["kind"], al["message"])
    if device_type == "cuda":
        torch.cuda.reset_peak_memory_stats(dev)
        torch.cuda.synchronize(dev)
    t0 = time.monotonic()
    t1 = None
    lrs = spec.get("lrs")
    for s in range(first, steps_run + 1):
        ts = time.monotonic()
        lr = (
            lr_at(s, steps_total, spec["warmup_steps"], spec["lr_peak"])
            if lrs is None
            else lrs[s - 1]
        )
        for g in opt.param_groups:
            g["lr"] = lr
        idx_mine, mine = batch_of(s)  # 이 순위 몫(연속한 시퀀스 — 자료 선택기, tr-11)
        total = torch.zeros((), dtype=torch.float32, device=dev)
        if not v3_loss:
            for i in range(0, local, chunk):
                x = mine[i : i + chunk].to(dev, dtype=torch.long)
                w = x.shape[0] / local  # 시퀀스 수 가중 — 장 평균이 순위 몫의 평균이 되게
                loss = model(input_ids=x, labels=x).loss
                (loss * w).backward()  # FSDP 가 순위 평균으로 기울기를 줄임(reduce-scatter, fp32)
                total += loss.detach().float() * w
            dist.all_reduce(total)  # 합
            mean = float(total) / world
        else:
            # 걸음 전체의 유효 표지 수(모든 순위가 문서 머리에서 같은 값을 셈) — 조각 손실 합 ÷ 이 수 × 장 수(FSDP 가 장 평균으로 줄이므로)
            n_valid = per_step * (seq - 1)
            if starts_t is not None:
                lo, hi = (s - 1) * per_step * seq, s * per_step * seq
                a = int(torch.searchsorted(starts_t, lo))
                z = int(torch.searchsorted(starts_t, hi))
                n_drop = int(((starts_t[a:z] % seq) != 0).sum())
                n_valid -= n_drop
                dropped_total += n_drop
            for i in range(0, local, chunk):
                xc = mine[i : i + chunk].to(dtype=torch.long)
                idx = idx_mine[i : i + xc.shape[0]]
                lab, pos, _nv = lossfn.seq_inputs(xc, starts_t, idx, seq)
                x = xc.to(dev)
                ls = lm(x, labels=lab.to(dev), pos=None if pos is None else pos.to(dev))
                (ls * (world / n_valid)).backward()
                total += ls.detach().float()
            dist.all_reduce(total)  # 표지 손실 합
            mean = float(total) / n_valid
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), OPT_V1["clip_grad_norm"])
        gn_f = float(gn.full_tensor() if hasattr(gn, "full_tensor") else gn)
        opt.step()
        opt.zero_grad(set_to_none=True)
        if not math.isfinite(mean):
            raise EngineFailure("nan_loss", f"스텝 {s} 의 손실이 유한한 수가 아님({mean})")
        row = {
            "step": s,
            "tokens": s * per_step * seq,
            "loss": mean,
            "lr": lr,
            "grad_norm": gn_f,
        }
        # 판 3 칸(cpt.md §15.9) — 판 2 경로는 줄 바이트 그대로. 걸음 시간은 trace 밖(D2-0576 ②)
        if spec.get("trace_v3"):
            row["clipped"] = gn_f > OPT_V1["clip_grad_norm"]
        if device_type == "cuda":
            torch.cuda.synchronize(dev)
        step_secs.append(round(time.monotonic() - ts, 6))  # 학습 경로만(평가·저장 제외)
        trace.append(row)
        if s == first:
            t1 = time.monotonic()
        if rank == 0 and (s in (first, steps_run) or s % 50 == 0):
            print(f"cpt: 스텝 {s}/{steps_run} 손실 {mean:.4f} lr {lr:.3g}", flush=True)
        ckp.after_step(
            s, model, opt, trace, step_secs, dropped_total
        )  # 평가 지점·재개 상태(모든 순위 — 집합 연산)
        al = wt.at_point(
            s, root_m, model
        )  # 평가 지점 망각 채점·판정(모든 순위 — 판정은 순위 0 이 하고 알림)
        if al is not None:
            ckp.save_now(s, model, opt, trace, step_secs, dropped_total)
            raise EngineFailure(al["kind"], al["message"])
    if device_type == "cuda":
        torch.cuda.synchronize(dev)
    t_end = time.monotonic()
    peak = torch.zeros((), dtype=torch.float64, device=dev)
    if device_type == "cuda":
        peak.fill_(torch.cuda.max_memory_allocated(dev) / 2**20)
    dist.all_reduce(peak, op=dist.ReduceOp.MAX)  # 장 가운데 최대
    lprobe = None
    if lspec is not None and lora.get(
        "merge_probe"
    ):  # 출발 점검 ⑨ (가) — 마지막 걸음 첫 시퀀스 묶음(모든 순위가 같은 입력으로 순전파)
        from . import lossfn as lf  # noqa: PLC0415

        tot, cnt = lf.ref_loss_sums(
            root_m,
            [(tokens[steps_run - 1, 0:chunk].to(dtype=torch.long), torch.arange(chunk))],
            None,
            seq,
            dev,
            wrapped=lm is not None,
            autocast=False,
        )
        lprobe = {"step": steps_run, "sequences": chunk, "loss": tot / cnt if cnt else None}
    # ── 저장: 분할 상태를 모아(모든 순위 참여) 순위 0 만 HF 형식으로 쓴다 ──
    save_final = spec.get("out_model_dir") is not None  # stable 은 final 을 내지 않음
    if (
        save_final and lspec is not None
    ):  # LoRA final — 병합 가중치 + adapter/(cpt.md §15.24 ⑤ — 모든 순위가 모으기에 참여)
        ckp.write_lora(model, Path(spec["out_model_dir"]), Path(lora["adapter_out"]))
        save_final = False
    full = _full_bf16_state(model, rank) if save_final else {}
    del opt, lm
    if rank == 0:
        if save_final:
            ref = ckp._ref or transformers.AutoModelForCausalLM.from_pretrained(
                spec["init_model_dir"],
                dtype=torch.bfloat16,
                attn_implementation=ATTN_IMPLEMENTATION,
            )
            ref.load_state_dict(full, strict=True)
            ref.config.dtype = "bfloat16"
            out_dir = Path(spec["out_model_dir"])
            ref.save_pretrained(str(out_dir), safe_serialization=True)
            _share_mode(out_dir)
        n_run = steps_run - first + 1
        sps = (n_run - 1) / (t_end - t1) if t1 is not None and n_run > 1 and t_end > t1 else None
        res = {
            "trace": trace,
            "determinism": det,
            "peak_gpu_mb": round(float(peak), 1),
            "train_seconds": round(t_end - t0, 3),
            "first_step_seconds": round(t1 - t0, 3) if t1 is not None else None,
            "steps_per_second": round(sps, 3) if sps else None,
            "step_seconds": step_secs,
            "doc_mask_check": mask_check,
            "labels_dropped": dropped_total if v3_loss else None,
            "ref_loss_first": ref_loss,
            "watch": wt.summary(),
            "device": device_type,
            **({"checkpointing": ckp.summary()} if spec.get("ck") is not None else {}),
            **(
                {"lora": {"trainable_params": n_lora, "merge_probe": lprobe}}
                if lspec is not None
                else {}
            ),
        }
        tmp = scratch / (RESULT_NAME + ".tmp")
        tmp.write_text(json.dumps(res, allow_nan=False), encoding="utf-8")
        os.replace(tmp, scratch / RESULT_NAME)
    dist.barrier()
    dist.destroy_process_group()


def main(argv: list[str] | None = None) -> int:
    spec_path = Path((argv if argv is not None else sys.argv[1:])[0])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    rank = int(os.environ.get("RANK", "0"))
    scratch = Path(spec["scratch"])
    try:
        _worker(spec)
        return 0
    except BaseException as e:  # noqa: BLE001 — 순위마다 실패 이유를 파일로 남기고 비정상 종료(부모가 나머지를 정리)
        kind = e.kind if isinstance(e, EngineFailure) else None
        msg = e.message if isinstance(e, EngineFailure) else f"{type(e).__name__}: {e}"
        try:
            import torch  # noqa: PLC0415

            if isinstance(e, torch.cuda.OutOfMemoryError):
                kind, msg = "oom", f"GPU 메모리 부족: {e}"
        except ImportError:
            pass
        (scratch / f"err_rank{rank}.json").write_text(
            json.dumps({"kind": kind, "message": msg, "traceback": traceback.format_exc()}),
            encoding="utf-8",
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
