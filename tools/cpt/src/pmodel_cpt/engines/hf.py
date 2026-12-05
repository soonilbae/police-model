# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N818, N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""엔진 hf — transformers + torch. 기본은 GPU 1장·단일 프로세스(docs/tools/cpt.md §3 ②③), `num_gpus ≥ 2` 는 FSDP2 분할 학습(`engines/fsdp.py`, §13).

torch·transformers·safetensors 는 **함수 안에서만** import 한다(공통 §A2). 결정 조건 ①(CUBLAS_WORKSPACE_CONFIG)은
`__main__` 이 torch import 전에 넣고, ②~⑤ 는 `determinism_setup` 이 켠다(끄는 손잡이 없음 — 시험용 env 만).
"""

from __future__ import annotations

import math
import os
import time
from array import array
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..schedule import lr_at  # noqa: F401 — 판 1 식(fsdp 가 이 이름으로 import)

#: AdamW 상수(cpt.md §3 ② — 도구 상수 OPT_V1)
OPT_V1 = {"betas": (0.9, 0.95), "eps": 1e-8, "weight_decay": 0.1, "clip_grad_norm": 1.0}
#: LoRA 경로의 어댑터 가중치 감쇠(cpt.md §15.24 ④ — D2-0611: 사람 사전 파일럿의 HF 기본값과 맞춤,
#: 전체 학습 경로는 OPT_V1 의 0.1 그대로)
LORA_WEIGHT_DECAY = 0.0


def weight_decay_for(lspec: Any) -> float:
    """옵티마이저 가중치 감쇠 — 전체 학습(lspec None)은 OPT_V1, LoRA 어댑터는 0(D2-0611)."""
    return OPT_V1["weight_decay"] if lspec is None else LORA_WEIGHT_DECAY


ATTN_IMPLEMENTATION = (
    "sdpa"  # 결정 조건 실측(work/research/2026-10-23_vslice_env/probe_sdpa)과 같은 값
)
CUBLAS_WORKSPACE = ":4096:8"


class EngineFailure(Exception):
    """학습 중 실패 — kind 는 tool.toml [errors] 이름(oom·nan_loss)."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message


def gpu_status() -> tuple[bool, int, str | None]:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    ok = torch.cuda.is_available()
    n = torch.cuda.device_count() if ok else 0
    return ok, n, (torch.cuda.get_device_name(0) if n else None)


def determinism_setup(deterministic: bool) -> dict[str, Any]:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    if deterministic:
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    flags = {
        "cublas_workspace": os.environ.get("CUBLAS_WORKSPACE_CONFIG") == CUBLAS_WORKSPACE,
        "deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled()),
        "cudnn_deterministic": bool(torch.backends.cudnn.deterministic),
        "cudnn_benchmark_off": not torch.backends.cudnn.benchmark,
        "single_device": True,
    }
    flags["ok"] = all(flags.values())
    return flags


def determinism_off() -> None:
    """출발 점검 ⑥ 의 결정 조건 속도 비용 측정 전용 — 같은 프로세스(한 장 경로)에서 앞 run 이 켠 결정 조건 ②~④ 를 끔.
    ①(CUBLAS_WORKSPACE_CONFIG)은 프로세스 시작 때 정해져 끌 수 없음(측정의 한계 — 점검 보고에 적음)."""
    import torch  # noqa: PLC0415

    torch.use_deterministic_algorithms(False)
    torch.backends.cudnn.deterministic = False
    torch.backends.cudnn.benchmark = True


def train(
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
    num_gpus: int = 1,
    activation_checkpointing: bool = False,
    scratch_dir: Path | None = None,
    lrs: list[float] | None = None,
    trace_v3: bool = False,
    doc_starts: array | None = None,
    fused_loss: bool = False,
    device: str = "cuda",
    ck: dict[str, Any] | None = None,
    tokens_path: str | None = None,
    ref_first: bool = False,
    undo_determinism: bool = False,
    watch: dict[str, Any] | None = None,
    lora: dict[str, Any] | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """학습하고 out_model_dir 에 bf16 safetensors 로 저장. 반환: trace 줄·결정 조건·GPU 최대 메모리·처리 속도.

    num_gpus ≥ 2 면 순위 프로세스를 띄워 FSDP2 로 학습(scratch_dir = 토큰 임시 파일·순위 결과 자리, 끝나면 호출자가 지움).
    num_gpus = 1 이면 아래 단일 프로세스 경로 — activation_checkpointing 이 꺼져 있으면 이 파일의 이전 판과 같은 동작.
    lrs = 걸음별 학습률(판 3 일정 — schedule.SchedulePlan.lrs). None 이면 판 1 식 lr_at(steps_total, warmup_steps, lr_peak) — 판 2 경로 그대로.
    trace_v3 = trace 줄에 판 3 칸(clipped — cpt.md §15.9)을 더함. 판 2 경로(False)는 줄 바이트가 판 2 와 같음. 걸음 시간은 trace 가 아니라
    반환 `step_seconds`(→ logs/·measures — D2-0576 ②, trace 바이트 결정성)로.
    doc_starts = 문서 경계 마스킹(학습 열 좌표의 문서 머리 — None 이면 끔), fused_loss = 융합 손실(engines/lossfn — cpt.md §15.5·§15.6).
    둘 중 하나라도 켜면 판 3 손실 경로(걸음 표지 합 ÷ 걸음 유효 표지 수), 둘 다 끄면 이 파일의 이전 판 경로 그대로.
    device = "cuda"(기본 — 한 장) | "cpu"(시험 전용 — 작은 가짜 모델로 같은 경로를 GPU 없이 돎). num_gpus ≥ 2 면 분할 경로에 그대로 넘김.
    ck = 재개 상태·평가 지점·이어 학습(공용 엔진 사본 state.Checkpointer — 구현 회차 C3, C6 부터 공용 판). None 이면 이전 판 경로 그대로(걸음 1…steps_run).
    steps_run = 이번 run 의 마지막 걸음 번호(이어 학습이면 첫 걸음은 ck.first_step). lrs 는 걸음 1 부터의 목록(첫 걸음이 1 이 아니어도 걸음 번호로 찾음).
    tokens_path = 학습 열 파일(int32 little-endian — binidx.assemble_phased_file). 주면 stream 대신 mmap 으로 읽음(실규모에서 열 전체를 메모리에 올리지 않음).
    ref_first = 출발 점검 ① — 학습 전 모델로 첫 걸음 시퀀스의 모델 자신의 손실(lossfn.ref_loss_sums)을 재서 반환 `ref_loss_first` 에(재개 전, init 가중치로).
    undo_determinism = 출발 점검 ⑥ 결정 조건 속도 비용 — deterministic = False 와 함께, 같은 프로세스의 앞 run 이 켠 결정 조건을 끔(한 장 경로만 — 분할 경로는 새 순위 프로세스).
    watch = 망각 문항 채점·경보·점검 ⑤b(engines/watch.Watcher — 구현 회차 C5). None 이면 이전 경로 그대로. 경보면 그 걸음 재개 상태를 쓰고
    EngineFailure(forgetting_alarm | domain_alarm), 학습 run 의 ⑤b 가 어긋나면 첫 걸음 전에 EngineFailure(preflight_check_failed).
    lora = LoRA 학습(cpt.md §15.24 — 구현 회차 C-lora, 공용 엔진 사본 _vendor/pmodel_train/lora) {spec{r, alpha, targets, dropout}, seed, base_ref,
    adapter_out(final 의 adapter/ 자리 — out_model_dir 와 함께), merge_probe(출발 점검 ⑨ — 마지막 걸음 뒤 어댑터 단 모델의 한 묶음 손실)}. None 이면 전체 학습 경로 그대로.
    """
    if num_gpus > 1:
        if scratch_dir is None:
            raise ValueError("num_gpus ≥ 2 는 scratch_dir 이 필요함")
        from . import fsdp  # noqa: PLC0415 — 분할 학습에서만(순위 프로세스를 띄움)

        return fsdp.train_sharded(
            init_model_dir=init_model_dir,
            stream=stream,
            seq_len=seq_len,
            micro_batch=micro_batch,
            grad_accum=grad_accum,
            steps_total=steps_total,
            steps_run=steps_run,
            lr_peak=lr_peak,
            warmup_steps=warmup_steps,
            seed=seed,
            dtype=dtype,
            deterministic=deterministic,
            out_model_dir=out_model_dir,
            num_gpus=num_gpus,
            activation_checkpointing=activation_checkpointing,
            scratch_dir=scratch_dir,
            lrs=lrs,
            trace_v3=trace_v3,
            doc_starts=doc_starts,
            fused_loss=fused_loss,
            device=device,
            ck=ck,
            tokens_path=tokens_path,
            ref_first=ref_first,
            watch=watch,
            lora=lora,
            log=log,
        )
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cuda = device == "cuda"
    seed_all(
        seed, cuda=cuda
    )  # torch + 파이썬 random(공용 엔진 tr-5 — 재개 상태의 난수 파일까지 결정적, cpt.md §15.27 ⑤ ②)
    if undo_determinism and not deterministic:
        determinism_off()
    det = determinism_setup(deterministic)
    dev = torch.device("cuda:0") if cuda else torch.device("cpu")
    autocast = dtype == "bf16"
    from .watch import Watcher  # noqa: PLC0415

    wt = Watcher(watch, dev=dev, autocast=autocast, log=log)
    # 점검 ⑤b (ⅰ) eval 동형 채점 — 학습 모델을 세우기 전에 init 을 eval 꼴로 따로 올려 잼(cpt.md §15.38 ④-1). 어긋나면 여기서 멈춤
    wt.pre_model(str(init_model_dir))
    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(init_model_dir), dtype=torch.float32, attn_implementation=ATTN_IMPLEMENTATION
    ).to(dev)
    model.train()
    lspec = lora_attach(
        model, lora, dtype
    )  # LoRA(cpt.md §15.24 ④) — 어댑터를 달고 기반을 동결(None 이면 전체 학습 그대로)
    if activation_checkpointing:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    # 판 3 손실 경로(engines/lossfn) — 아니면 이전 판 그대로
    v3_loss = doc_starts is not None or fused_loss
    lm = None
    mask_check = None
    if v3_loss:
        from . import lossfn  # noqa: PLC0415

        lm = lossfn.make_lm(model, fused=fused_loss, softcap=lossfn.softcap_of(model))
    opt = torch.optim.AdamW(
        model.parameters() if lspec is None else trainable(model),
        lr=lr_peak,
        betas=OPT_V1["betas"],
        eps=OPT_V1["eps"],
        weight_decay=weight_decay_for(lspec),
    )
    n_lora = sum(p.numel() for p in trainable(model)) if lspec is not None else None
    per_step = micro_batch * grad_accum
    n_tok = steps_run * per_step * seq_len
    if tokens_path is not None:  # 학습 열 파일을 mmap 으로(구현 회차 C3) — 조각마다 long 으로
        data = torch.from_file(tokens_path, shared=False, size=n_tok, dtype=torch.int32).view(
            steps_run, grad_accum, micro_batch, seq_len
        )
    else:
        data = torch.tensor(stream[:n_tok], dtype=torch.long).view(
            steps_run, grad_accum, micro_batch, seq_len
        )
    ckp = checkpointer(
        ck,
        sharded=False,
        cuda=cuda,
        init_model_dir=init_model_dir,
        attn=ATTN_IMPLEMENTATION,
        lora=lora,
        log=log,
    )
    flat_rows = data.view(steps_run * per_step, seq_len)

    def batch_of(s: int) -> tuple[Any, Any]:
        """자료 선택기(tr-11) — 걸음 s 의 (전역 시퀀스 번호, 시퀀스 [per_step, seq_len]). 학습 고리와 상태 지문이 같이 씀.
        밀림 0(시험 손잡이 fp_break=data 가 아니면 언제나)이면 학습 열의 그 걸음 행 그대로(이전 판과 같은 값)."""
        base = (s - 1) * per_step
        if not ckp.data_shift:
            return base + torch.arange(per_step), flat_rows[base : base + per_step]
        idx = (base + ckp.data_shift + torch.arange(per_step)) % (steps_run * per_step)
        return idx, flat_rows[idx]

    ckp.data_selector = fp_selector(
        batch_of, last_step=steps_run, per_step=per_step, rank=0, order=flat_rows
    )
    starts_t = torch.tensor(doc_starts, dtype=torch.long) if doc_starts is not None else None
    # 마스킹이 실제로 걸리는지 학습 전에(같은 몸통 호출) — 안 걸리는 구조면 학습하지 않음
    if starts_t is not None:
        mask_check = lossfn.doc_mask_selfcheck(
            lm, data[0, 0, 0].to(dev), int(model.config.get_text_config().vocab_size)
        )
        if not mask_check["ok"]:
            raise EngineFailure("param_value_not_implemented", lossfn_mask_message(mask_check))
    ref_loss = None
    if ref_first:  # 출발 점검 ① — 재개 전(init 가중치)에 첫 걸음 시퀀스로
        from . import lossfn as lf  # noqa: PLC0415

        chunks = [
            (data[0, k].to(dtype=torch.long), k * micro_batch + torch.arange(micro_batch))
            for k in range(grad_accum)
        ]
        tot, cnt = lf.ref_loss_sums(
            lm if lm is not None else model,
            chunks,
            starts_t,
            seq_len,
            dev,
            wrapped=lm is not None,
            autocast=autocast,
        )
        ref_loss = tot / cnt if cnt else None
    root_m = lm if lm is not None else model
    wt.baseline(
        root_m, model
    )  # 망각 문항 기준점·점검 ⑤b — 재개 전(init 가중치), 첫 걸음 전(구현 회차 C5)
    st0 = ckp.restore(model, opt)  # 부분 산출 재개 상태 · 이어 학습 상태 · 처음
    trace: list[dict[str, Any]] = st0["trace"]
    step_secs: list[float] = st0["step_seconds"]
    dropped_total = st0["labels_dropped"]
    first = st0["start"]
    al = wt.check_restart(
        first, root_m, model
    )  # 앞 run 이 멈춘 경보를 인정하지 않고 다시 돌리면 그대로 멈춤
    if al is not None:
        raise EngineFailure(al["kind"], al["message"])
    if cuda:
        torch.cuda.reset_peak_memory_stats(dev)
        torch.cuda.synchronize(dev)
    t0 = time.monotonic()
    t1 = None
    try:
        for s in range(first, steps_run + 1):
            ts = time.monotonic()
            lr = lr_at(s, steps_total, warmup_steps, lr_peak) if lrs is None else lrs[s - 1]
            for g in opt.param_groups:
                g["lr"] = lr
            idx_all, rows = batch_of(s)  # 자료 선택기(tr-11 — 상태 지문이 같은 함수를 읽음)
            if not v3_loss:
                total = 0.0
                for k in range(grad_accum):
                    x = rows[k * micro_batch : (k + 1) * micro_batch].to(dev, dtype=torch.long)
                    with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                        loss = model(input_ids=x, labels=x).loss
                    (loss / grad_accum).backward()
                    total += float(loss.detach())
                mean = total / grad_accum
            else:
                # 걸음 유효 표지 수를 먼저 셈(표지는 토큰·문서 머리에서 정해짐) → 조각마다 합 ÷ 걸음 유효 수
                batches = []
                n_valid = 0
                for k in range(grad_accum):
                    x = rows[k * micro_batch : (k + 1) * micro_batch].to(dtype=torch.long)
                    idx = idx_all[k * micro_batch : (k + 1) * micro_batch]
                    lab, pos, nv = lossfn.seq_inputs(x, starts_t, idx, seq_len)
                    batches.append((x.to(dev), lab.to(dev), None if pos is None else pos.to(dev)))
                    n_valid += nv
                dropped_total += micro_batch * grad_accum * (seq_len - 1) - n_valid
                acc = torch.zeros((), dtype=torch.float32, device=dev)
                for x, lab, pos in batches:
                    with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                        ls = lm(x, labels=lab, pos=pos)
                    (ls / n_valid).backward()
                    acc += ls.detach().float()
                mean = float(acc) / n_valid
            gn = torch.nn.utils.clip_grad_norm_(model.parameters(), OPT_V1["clip_grad_norm"])
            opt.step()
            opt.zero_grad(set_to_none=True)
            if not math.isfinite(mean):
                raise EngineFailure("nan_loss", f"스텝 {s} 의 손실이 유한한 수가 아님({mean})")
            row = {
                "step": s,
                "tokens": s * per_step * seq_len,
                "loss": mean,
                "lr": lr,
                "grad_norm": float(gn),
            }
            if trace_v3:  # 판 3 칸 — 자르기 걸림(cpt.md §15.9). 걸음 시간은 trace 밖(D2-0576 ②)
                row["clipped"] = row["grad_norm"] > OPT_V1["clip_grad_norm"]
            if cuda:
                torch.cuda.synchronize(dev)
            step_secs.append(round(time.monotonic() - ts, 6))  # 학습 경로만(평가·저장 제외)
            trace.append(row)
            if s == first:
                t1 = time.monotonic()
            if s in (first, steps_run) or s % 50 == 0:
                log(f"cpt: 스텝 {s}/{steps_run} 손실 {mean:.4f} lr {lr:.3g}")
            ckp.after_step(
                s, model, opt, trace, step_secs, dropped_total
            )  # 평가 지점·재개 상태(구현 회차 C3)
            al = wt.at_point(s, root_m, model)  # 평가 지점 망각 채점·판정(구현 회차 C5)
            if (
                al is not None
            ):  # 경보 — 그 걸음까지의 재개 상태를 쓰고 멈춤(사람 확인 — cpt.md §15.8·§15.8a)
                ckp.save_now(s, model, opt, trace, step_secs, dropped_total)
                raise EngineFailure(al["kind"], al["message"])
    except torch.cuda.OutOfMemoryError as e:
        raise EngineFailure("oom", f"GPU 메모리 부족: {e}") from e
    if cuda:
        torch.cuda.synchronize(dev)
    t_end = time.monotonic()
    peak_mb = round(torch.cuda.max_memory_allocated(dev) / 2**20, 1) if cuda else 0.0
    n_run = steps_run - first + 1
    lprobe = None
    if lspec is not None and lora.get(
        "merge_probe"
    ):  # 출발 점검 ⑨ (가) — 마지막 걸음 첫 시퀀스 묶음, 어댑터를 단 모델 자신의 손실
        from . import lossfn as lf  # noqa: PLC0415

        tot, cnt = lf.ref_loss_sums(
            root_m,
            [(data[steps_run - 1, 0].to(dtype=torch.long), torch.arange(micro_batch))],
            None,
            seq_len,
            dev,
            wrapped=lm is not None,
            autocast=autocast,
        )
        lprobe = {"step": steps_run, "sequences": micro_batch, "loss": tot / cnt if cnt else None}
    if (
        out_model_dir is not None and lspec is not None
    ):  # LoRA final — 병합 가중치 + adapter/(cpt.md §15.24 ⑤)
        ckp.write_lora(model, Path(out_model_dir), Path(lora["adapter_out"]))
    elif out_model_dir is not None:  # stable 은 final 을 내지 않음(state·points 만)
        model.to(torch.bfloat16)
        model.config.dtype = "bfloat16"
        model.save_pretrained(str(out_model_dir), safe_serialization=True)
        _share_mode(out_model_dir)
    del model, opt, data, lm
    if cuda:
        torch.cuda.empty_cache()
    sps = (n_run - 1) / (t_end - t1) if t1 is not None and n_run > 1 and t_end > t1 else None
    return {
        "trace": trace,
        "determinism": det,
        "peak_gpu_mb": peak_mb,
        "train_seconds": round(t_end - t0, 3),
        "first_step_seconds": round(t1 - t0, 3) if t1 is not None else None,
        "steps_per_second": round(sps, 3) if sps else None,
        "step_seconds": step_secs,
        "doc_mask_check": mask_check,
        "labels_dropped": dropped_total if v3_loss else None,
        "ref_loss_first": ref_loss,
        "watch": wt.summary(),
        "device": "cuda" if cuda else "cpu",
        **({"checkpointing": ckp.summary()} if ck is not None else {}),
        **(
            {"lora": {"trainable_params": n_lora, "merge_probe": lprobe}}
            if lspec is not None
            else {}
        ),
    }


def seed_all(seed: int, *, cuda: bool) -> None:
    """엔진 시드 — 공용 엔진 사본 determinism.seed_all(torch CPU → 파이썬 random → CUDA, tr-5). 학습 계산은 파이썬 난수를 쓰지 않아 학습 바이트 불변."""
    from .._vendor.pmodel_train.determinism import seed_all as _seed_all  # noqa: PLC0415

    _seed_all(seed, cuda=cuda)


def checkpointer(ck: dict[str, Any] | None, *, lora: dict[str, Any] | None, **kw: Any) -> Any:
    """재개 상태·내보내기 = 공용 엔진 사본 state.Checkpointer(tr-5 — 구현 회차 C6, cpt.md §15.27 ⑤ ①: cpt 의 engines/state.py 를 지우고 옮겨 탐).
    도구 시험 손잡이 둘은 칸으로 넘김: skip_optim_resume(재개 결함 음성 대조) · lora_break:no_scale → lora.break_no_scale. 진행 문구 머리 = 「cpt」."""
    from .. import knobs  # noqa: PLC0415
    from .._vendor.pmodel_train.state import Checkpointer  # noqa: PLC0415

    if (
        ck is not None
    ):  # None 이면 Checkpointer 가 아무것도 하지 않음(이전 판 경로) — 칸을 더하면 켜진 것으로 읽히므로 그대로 둠
        ck = {**ck, "skip_optim_resume": knobs.skip_optim_resume(), "log_prefix": "cpt"}
    if lora is not None and knobs.lora_break() == "no_scale":
        lora = {**lora, "break_no_scale": True}
    return Checkpointer(ck, lora=lora, **kw)


def fp_selector(
    batch_of: Callable[[int], tuple[Any, Any]],
    *,
    last_step: int,
    per_step: int,
    rank: int,
    order: Any,
) -> Callable[[int], dict[str, Any]]:
    """상태 지문의 자료 위치(공용 엔진 tr-11 — cpt.md §15.54 ① 4 · 리뷰 235301Z ④): 학습 고리가 쓰는 바로 그 자료 선택기 batch_of(걸음 → (전역 시퀀스 번호, 시퀀스))가
    걸음 s 에 이 순위에 주는 묶음의 순서 열쇠(실제 순서)·토큰 해시 + 학습 열 전체 해시(order — 처음 부를 때 한 번 셈). 범위 밖 걸음은 next_batch = None."""
    import hashlib  # noqa: PLC0415

    cache: dict[str, str] = {}

    def sel(s: int) -> dict[str, Any]:
        if "order" not in cache:
            h = hashlib.sha256()
            flat = order.reshape(-1)
            step = 1 << 26
            for i in range(0, flat.numel(), step):
                h.update(flat[i : i + step].contiguous().numpy().tobytes())
            cache["order"] = h.hexdigest()
        nb = None
        if 1 <= s <= last_step:
            idx, rows = batch_of(s)
            # 순서 열쇠 = 학습 열(구간 순으로 이어 붙인 한 파일)의 전역 시퀀스 번호 — 정렬하지 않은 실제 순서(cpt.md §15.54 ⑦-4 ·
            # 시퀀스는 문서·자료를 가로질러 잘리므로 「구간:자료:번호」 대신 「seq:번호」 + 그 토큰 바이트 해시)
            nb = {
                "step": s,
                "rank": rank,
                "keys": [f"seq:{int(i)}" for i in idx.tolist()],
                "tokens_sha256": hashlib.sha256(rows.contiguous().numpy().tobytes()).hexdigest(),
            }
        return {"seqs_per_step": per_step, "order_sha256": cache["order"], "next_batch": nb}

    return sel


def lora_attach(model: Any, lora: dict[str, Any] | None, dtype: str) -> Any:
    """LoRA 달기(cpt.md §15.24 ④ — 공용 엔진 사본): 대상 선형마다 A(kaiming 균등 — schedule.seed 에서 파생한 따로 흐름)·B(0) · 기반 동결 ·
    bf16 학습이면 동결 매개변수를 bf16 으로(반입 체크포인트 값 그대로 — 버퍼는 그대로). 반환 = LoraSpec | None."""
    if lora is None:
        return None
    import torch  # noqa: PLC0415

    from .._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    spec = LR.spec_of(lora["spec"])
    LR.attach(model, spec, int(lora["seed"]))
    if dtype == "bf16":
        LR.cast_frozen(model, torch.bfloat16)
    return spec


def trainable(model: Any) -> list[Any]:
    """학습 매개변수(LoRA 면 A·B 만) — 등록 순서."""
    return [p for p in model.parameters() if p.requires_grad]


def merged_probe_loss(
    *, model_dir: Path, tokens: list[list[int]], dtype: str, device: str = "cuda"
) -> float | None:
    """출발 점검 ⑨ (나)(cpt.md §15.24 ⑦) — 내보낸 병합 가중치를 새로 올린 모델로 (가) 와 같은 묶음의 모델 자신의 손실(engines/lossfn.ref_loss_sums —
    표지 = 다음 토큰, 마스킹 없음). (가) 와 같은 자료형: bf16 이면 매개변수를 bf16 으로 두고 autocast(학습 쪽 동결 기반 bf16 + autocast 와 같은 꼴)."""
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    from . import lossfn as lf  # noqa: PLC0415

    cuda = device == "cuda"
    dev = torch.device("cuda:0") if cuda else torch.device("cpu")
    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(model_dir), dtype=torch.float32, attn_implementation=ATTN_IMPLEMENTATION
    ).to(dev)
    if dtype == "bf16":
        with torch.no_grad():
            for p in model.parameters():
                p.data = p.data.to(torch.bfloat16)
    x = torch.tensor(tokens, dtype=torch.long)
    tot, cnt = lf.ref_loss_sums(
        model,
        [(x, torch.arange(x.shape[0]))],
        None,
        int(x.shape[1]),
        dev,
        wrapped=False,
        autocast=dtype == "bf16",
    )
    del model
    if cuda:
        torch.cuda.empty_cache()
    return tot / cnt if cnt else None


def prefix_probe(
    *,
    init_model_dir: Path,
    seqs: list[list[int]],
    prefix: list[int],
    dtype: str,
    device: str = "cuda",
) -> dict[str, Any]:
    """출발 점검 ⑧(cpt.md §15.5·§15.9) — init 모델로 「문서 중간에서 시작하는 시퀀스」 표본의 앞 토큰 손실을 접두(BOS) 유무로 짝지어 잼.
    seqs = 시퀀스마다 앞 n 토큰. 같은 표적(seq[1:])을 두 조건에서 셈: 접두 없음(seq 그대로) · 접두 있음(prefix + seq — 접두 자리·seq 첫 토큰은 표지 없음).
    반환 {without[], with[]} — 시퀀스마다 평균 교차 엔트로피(자연로그). eval·기울기 없음. 한 장(device 의 첫 장)에서 — 분할 학습 run 이어도 추론 하나라 한 장."""
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    cuda = device == "cuda"
    dev = torch.device("cuda:0") if cuda else torch.device("cpu")
    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(init_model_dir), dtype=torch.float32, attn_implementation=ATTN_IMPLEMENTATION
    ).to(dev)
    model.eval()
    k = len(prefix)
    out: dict[str, list[float]] = {"without": [], "with": []}
    with torch.no_grad(), torch.autocast(dev.type, dtype=torch.bfloat16, enabled=dtype == "bf16"):
        for sq in seqs:
            a = torch.tensor([sq], dtype=torch.long, device=dev)
            la = model(input_ids=a, labels=a, use_cache=False).loss
            b = torch.tensor([list(prefix) + list(sq)], dtype=torch.long, device=dev)
            lb = b.clone()
            lb[0, : k + 1] = -100  # 표적은 seq[1:] 만(접두 없음 조건과 같은 표적)
            lw = model(input_ids=b, labels=lb, use_cache=False).loss
            out["without"].append(float(la.float()))
            out["with"].append(float(lw.float()))
    del model
    if cuda:
        torch.cuda.empty_cache()
    return out


def lossfn_mask_message(chk: dict[str, Any]) -> str:
    """마스킹 자기 점검 실패 문구(param_value_not_implemented — 회복 칸이 「그 값을 구현된 값으로」)."""
    return (
        f"doc_mask = true 는 이 모델 구조에서 구현되지 않았습니다 — 학습 전 자기 점검에서 앞 문서 토큰을 바꾸자 뒤 문서 은닉 상태가 "
        f"{chk['masked_change']:.3g} 만큼 바뀜(마스킹 끔 {chk['unmasked_change']:.3g} 의 {chk['masked_change'] / max(chk['unmasked_change'], 1e-30):.3g} 배 — "
        f"허용 0.001 배 이하). 위치 번호로 문서를 끊지 못하는 주의 구조(선형 주의 등)이거나 transformers 판이 다릅니다. "
        f"config.local.yaml 에 cpt.training.doc_boundary_mask: false 를 적거나 이 구조의 마스킹 경로를 구현합니다(cpt.md §15.5)"
    )


def _share_mode(d: Path) -> None:
    """save_pretrained 가 가중치를 600 으로 남김 — 다른 산출물 파일과 같은 권한(umask 기준)으로 맞춤(내용·정체성 영향 없음)."""
    mask = os.umask(0)
    os.umask(mask)
    for p in d.iterdir():
        if p.is_file():
            p.chmod(0o666 & ~mask)


def finite_problems(model_dir: Path) -> list[str]:
    """cpt.finite_weights — 저장한 가중치에 NaN·inf 가 없음."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    from safetensors.torch import load_file  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    bad = []
    for p in sorted(model_dir.glob("*.safetensors")):
        for name, t in load_file(str(p)).items():
            if not bool(torch.isfinite(t.float()).all()):
                bad.append(name)
    return [f"cpt.finite_weights: NaN·inf 가 든 가중치 {bad[:3]}"] if bad else []


def expected_shapes(model_dir: Path) -> dict[str, list[int]]:
    """config.json 으로 meta 장치에 모델을 세워 저장될 텐서 이름·모양(checkpoint.files_present 의 기준)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cfg = transformers.AutoConfig.from_pretrained(str(model_dir))
    with torch.device("meta"):
        model = transformers.AutoModelForCausalLM.from_config(cfg)
    # 저장되는 이름 = 매개변수(묶인 것은 한 번) + 저장되는 버퍼(예: 층별 스칼라 — state_dict 에만 있음). ckpt verify_hf 와 같은 기준(D2-0417)
    shapes = {n: list(p.shape) for n, p in model.named_parameters()}
    all_param_names = {n for n, _ in model.named_parameters(remove_duplicate=False)}
    for n, t in model.state_dict().items():
        if n not in all_param_names:
            shapes[n] = list(t.shape)
    return shapes


def versions() -> dict[str, str]:
    import importlib.metadata  # noqa: PLC0415

    return {
        d: importlib.metadata.version(d)
        for d in (
            "torch",
            "transformers",
            "tokenizers",
            "safetensors",
            "accelerate",
            "huggingface-hub",
        )
    }
