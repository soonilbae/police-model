# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 별칭·계약 오류 이름·순위 0 진행 출력
"""엔진 hf — 지시학습 학습 루프(docs/tools/sft.md §5·§6.1·§9 — 구현 회차 S1). 공용 학습 엔진 사본(`_vendor/pmodel_train`)의 손실 경로·재개 상태·분할 조각을 쓴다.

- **한 루프 두 길**: num_gpus = 1 이면 도구 프로세스 안에서(fp32 주 가중치 + bf16 autocast), ≥ 2 면 순위 프로세스 `python -m pmodel_sft.engine <spec>` 를
  띄워 FSDP2(MixedPrecisionPolicy bf16 계산 · fp32 줄이기)로. 두 길이 같은 `_loop` 를 부름 — 손실 정의·순서·패킹이 갈라지지 않게.
- 걸음 s: 기록 R 개(StepPlan) → 장 r 몫 R ÷ G 를 seq_len 까지 이어 붙여(기록 경계 주의 차단 — 위치 번호 기록마다 0 부터) 시퀀스마다 순전파.
  걸음 손실 = Σ 손실 대상 토큰 NLL ÷ 그 걸음의 손실 대상 토큰 수(장 사이 전역 — sft.md §4.3). 분할 경로는 장마다 시퀀스 수가 다를 수 있어
  모자란 장은 표지 없는 빈 순전파로 채움(집합 연산 수를 맞춤 — 기울기 0).
- 첫 걸음 전 자기 점검(init 가중치): 패킹 동일성(이어 붙인 손실 = 기록별 손실 합, 상대 2e-3 — 경계 주의가 새면 학습하지 않음, sft.md §11 ④ 의 같은 식).
- 옵티마이저 계약 상수 SFT_OPT_V1 = AdamW(β 0.9·0.95 · ε 1e-8 · 감쇠 0.0) · 기울기 자르기 1.0(sft.md §6.1). LoRA 어댑터도 같은 상수(감쇠 0 — D2-0611 조율자 선택과 같음).
  〔S-full — §42.30〕 spec["weight_decay"] 가 있으면(파라미터 weight_decay) 감쇠만 그 값(분리 감쇠 — torch AdamW 그대로, 대상 = 옵티마이저가 받는 매개변수 전부).
- 〔S-full — §42.31 판 1.1〕 검증 손실(spec["val"] = {points[걸음], dir}): 분할을 받은 run 은 토큰 캐시의 val 기록(학습 걸음 계획 밖)을 바퀴 끝 걸음(train-keep 은
  저장 걸음도)마다 학습과 같은 손실 함수(응답 + 턴 끝 토큰 NLL 합 ÷ 그 토큰 수 — 기록마다 따로 순전파 · 기울기 없음 · eval 모드 · 분할이면 장마다 몫)로 재서
  `<dir>/step-<걸음>.json` 에 씀(순위 0 · 다 쓴 뒤 이름 바꿈 — 끊고 이으면 이미 잰 지점은 다시 재지 않음, 조기 신호와 같은 꼴). 재개 상태 저장보다 먼저.
- LoRA(sft.md §6.2 — 구현 회차 S3, spec["lora"]): 공용 엔진 사본 lora 로 대상 선형마다 A(kaiming 균등 — seed 에서 파생한 따로 흐름)·B(0) 를 달고 기반을 동결 bf16 으로,
  옵티마이저·기울기 자르기는 어댑터만. 재개 상태 = 어댑터·옵티마이저·난수(state.Checkpointer lora 칸) · 내보내기 = 병합 가중치 + adapter/. 분할 경로는 분할 전에 닮(모든 순위 같은 A).
  merge_probe 면 마지막 걸음 뒤 어댑터를 단 모델의 걸음 n 기록 손실(출발 전 점검 ⑧ (가) — (나) 는 merged_probe_loss).
  〔T3-S — sft.md §42.28 ③〕 train-adapter: out_model_dir 없이 lora.adapter_out 만 주면 병합하지 않고 adapter/ 만 씀(final 의 adapter/ 와 같은 함수 save_adapter ·
  같은 A·B 상태 — 바이트 같음) · lora.adapter_probe(기록 id 목록)면 마지막 걸음 뒤 살아 있는 A·B 모델 ⓣ 의 기록별 손실 합(내보내기 왕복 adapter-rt-1 의 기준 —
  autocast 없이: 동결 기반 bf16 + A·B fp32, 분할이면 혼합 정밀 그대로 · 모든 순위가 함께 잼).
- 조기 신호(sft.md §8.1 ③ — 구현 회차 S4, spec["watch"]): 지점 걸음(이번 run 의 시작 − 1 · 구간 안 경보 지점 · 마지막)에서 망각 문항 보기 로그 확률을 채점해
  고른 보기를 `<watch.dir>/step-<걸음>.json` 에 씀(순위 0 · 다 쓴 뒤 이름 바꿈 — 끊고 이으면 이미 쓴 지점은 다시 채점하지 않음). 채점은 eval 모드·기울기 없음·
  난수 소비 없음이라 학습 바이트에 영향 없음. 걸음 0(init)은 eval 기준 점수와 대조(점검 ⑨ 와 같은 forget.check_5b) — 어긋나면 첫 걸음 전에 preflight_check_failed.
  지점 s 의 채점은 그 걸음의 재개 상태 저장(after_step)보다 먼저 — 상태를 쓴 직후 끊겨도 그 지점 결과가 이미 디스크에 있음(cpt C5 교훈).
torch·transformers 는 함수 안에서만 import 한다(공통 §A2).
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

SFT_OPT_V1 = {"betas": (0.9, 0.95), "eps": 1e-8, "weight_decay": 0.0, "clip_grad_norm": 1.0}
#: 순위 실패 가운데 계약 오류 이름으로 옮기는 것
FAILURE_KINDS = (
    "oom",
    "nan_loss",
    "param_value_not_implemented",
    "preflight_check_failed",
    "internal_error",
)
#: 점검 ⑩ 이 붙잡는 첫 걸음 시퀀스 수(순위 0 · 앞에서 — sft.md §42.15 (나))
TAP_SEQS = 8
#: 학습 전 자기 점검(기록 경계 주의 차단) 실패 문구 머리 — 출발 전 점검이 점검 ④ 실패로 옮겨 적을 때 알아봄
PACK_FAIL_PREFIX = "기록 경계 주의 차단이 이 모델 구조에서 걸리지 않습니다"
#: 학습 경로 채점 자료형 이름(점검 ⑨ · 걸음 0 대조의 (ⅱ) dtype — cpt.md §15.38 ④-8·9): 몸통 bf16(한 장 autocast · 분할 FSDP 혼합 정밀) + 머리 fp32 명시 계산
SCORE_DTYPE = "bf16 · 머리 fp32"


class EngineFailure(Exception):
    """학습 중 실패 — kind 는 tool.toml [errors] 이름(oom·nan_loss·param_value_not_implemented)."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message


def gpu_status() -> tuple[bool, int, str | None]:
    import torch  # noqa: PLC0415

    ok = torch.cuda.is_available()
    n = torch.cuda.device_count() if ok else 0
    return ok, n, (torch.cuda.get_device_name(0) if n else None)


def train(
    spec: dict[str, Any], *, num_gpus: int, log: Callable[[str], None] = print
) -> dict[str, Any]:
    """학습하고 spec["out_model_dir"] 에 bf16 safetensors 로 저장. 반환: trace·걸음 시간·결정 조건·자기 점검·메모리·재개 기록.

    spec = {init_model_dir, tok_dir, seed, epochs, per_step, seq_len, steps_total, steps_run, lrs[T], deterministic, out_model_dir,
            activation_checkpointing, fused_loss, restart_positions, device("cuda"|"cpu" — cpu 는 시험 전용), scratch, ck,
            lora?{spec{r, alpha, targets, dropout}, seed, base_ref, adapter_out, merge_probe, break_no_scale} — 없거나 None 이면 전체 학습}"""
    if num_gpus <= 1:
        return _loop(spec, rank=0, world=1, dev_type=spec["device"], log=log)
    from ._vendor.pmodel_train import fsdp as FS  # noqa: PLC0415

    scratch = Path(spec["scratch"])
    env = (
        {"CUBLAS_WORKSPACE_CONFIG": os.environ["CUBLAS_WORKSPACE_CONFIG"]}
        if os.environ.get("CUBLAS_WORKSPACE_CONFIG")
        else {}
    )
    log(
        f"sft: 분할 학습 — 순위 {num_gpus}개({spec['device']}), 장당 한 걸음 기록 {spec['per_step'] // num_gpus}"
    )
    codes = FS.launch_ranks(
        module="pmodel_sft.engine",
        spec=spec,
        scratch=scratch,
        num_ranks=num_gpus,
        env_extra=env,
        log=log,
    )
    if any(c != 0 for c in codes):
        try:
            FS.raise_worker_failure(scratch, codes, kinds=FAILURE_KINDS)
        except FS.WorkerFailure as e:
            if e.kind is not None:
                raise EngineFailure(e.kind, e.message) from e
            raise RuntimeError(e.message) from e
    return json.loads((scratch / FS.RESULT_NAME).read_text(encoding="utf-8"))


def _loop(
    spec: dict[str, Any], *, rank: int, world: int, dev_type: str, log: Callable[[str], None]
) -> dict[str, Any]:
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    from . import data as D  # noqa: PLC0415
    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415
    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415
    from ._vendor.pmodel_train.state import Checkpointer  # noqa: PLC0415

    sharded = world > 1
    dist = None
    if sharded:
        import torch.distributed as dist  # noqa: PLC0415

        from ._vendor.pmodel_train import fsdp as FS  # noqa: PLC0415

        rank, world, dev = FS.init_dist(Path(spec["scratch"]), dev_type)
    else:
        dev = torch.device("cuda:0") if dev_type == "cuda" else torch.device("cpu")
    cuda = dev_type == "cuda"
    # torch + 파이썬 전역 난수(공용 엔진 tr-5 — 학습 계산은 파이썬 난수를 쓰지 않으나 재개 상태 rng_rank*.pt 에 실려, 시드 없이는 train_state 산출 바이트가 갈림)
    DT.seed_all(int(spec["seed"]), cuda=cuda)
    det = DT.determinism_setup(bool(spec["deterministic"]), single_device=not sharded)
    # 점검 ⑨ · 걸음 0 대조의 (ⅰ) eval 동형 채점(cpt.md §15.38 ④-1·9 · sft.md ⑨ 〔2026-11-28〕) — 학습 모델을 세우기 전에 init 을 eval 꼴로 따로 올려 잼
    eval_check, eval_secs = _eval_form_check(spec, dev, rank, world, sharded, log)
    model, info = transformers.AutoModelForCausalLM.from_pretrained(
        spec["init_model_dir"],
        dtype=torch.float32,
        attn_implementation=DT.ATTN_IMPLEMENTATION,
        output_loading_info=True,
    )
    missing = list(info.get("missing_keys") or ())
    if (
        missing and rank == 0
    ):  # 체크포인트에 없는 가중치는 조용히 난수 초기화됨(v1 gemma4 사고) — 크게 알림
        log(
            f"sft: 경고 — init 체크포인트에 없는 가중치 {len(missing)}개는 난수 초기화됨: {missing[:5]}"
        )
    if not sharded:
        model.to(dev)
    model.train()
    lora = spec.get("lora")
    lspec = lora_attach(
        model, lora
    )  # LoRA(sft.md §6.2 ②) — 분할 전에 달기. None 이면 전체 학습 그대로
    if spec["activation_checkpointing"]:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    lm = LF.make_lm(model, fused=bool(spec["fused_loss"]), softcap=LF.softcap_of(model))
    if sharded:
        FS.shard_model(model, dev_type, world, True, root=lm)
    autocast = not sharded  # 분할 경로는 혼합 정밀 정책(param_dtype bf16)이 맡음
    params = list(model.parameters()) if lspec is None else trainable(model)
    n_lora = sum(p.numel() for p in params) if lspec is not None else None
    wd = spec.get("weight_decay")  # 〔§42.30〕 null = 계약 상수(0.0)
    opt = torch.optim.AdamW(
        params,
        lr=float(spec["lrs"][0]) if spec["lrs"] else 0.0,
        betas=SFT_OPT_V1["betas"],
        eps=SFT_OPT_V1["eps"],
        weight_decay=SFT_OPT_V1["weight_decay"] if wd is None else float(wd),
    )
    cache = D.TokCache(Path(spec["tok_dir"]))
    used = list(cache.where)
    lengths = {r: v[1] for r, v in cache.where.items()}
    n_loss = {r: v[2] for r, v in cache.where.items()}
    sp = D.StepPlan(used, int(spec["epochs"]), int(spec["per_step"]), int(spec["seed"]))
    seq_len = int(spec["seq_len"])
    restart = bool(spec["restart_positions"])
    if sp.total != int(spec["steps_total"]):
        raise RuntimeError(f"걸음 계획 T {sp.total} ≠ 시작 전 검사의 {spec['steps_total']}")
    # 자기 점검 — 패킹 동일성(init 가중치, 첫 걸음 전 · 모든 순위가 같은 입력): 걸음 1 기록 가운데 앞 둘 이상을 이어 붙임
    #   〔판 2 — sft.md §42.7〕 출발 전 점검은 잴 묶음을 도구가 골라 줌(spec.pack_probe — 창 층이면 경계 하나 이상 · 창보다 긴 기록 포함)
    first_recs = sp.step_records(1)
    probe_ids = D.pack(first_recs, lengths, seq_len)[0] if first_recs else []
    if len(probe_ids) < 2:
        probe_ids = first_recs[:2]
    if spec.get("pack_probe"):
        probe_ids = [str(r) for r in spec["pack_probe"]]
    probe_recs = [cache.get(r) for r in probe_ids]
    vocab = int(model.config.get_text_config().vocab_size)
    mchk = LF.record_mask_selfcheck(lm, probe_recs, dev, vocab, restart_positions=restart)
    chk = LF.pack_selfcheck(lm, probe_recs, dev, autocast=autocast, restart_positions=restart)
    chk = {**chk, "judged_on": "학습 계산 자료형(bf16)"}
    if chk["ok"] is False:
        # 〔2026-12-01 — D2-0871 점검 ④ 실패 진단〕 bf16 계산(분할 혼합 정밀·동결 기반 bf16·autocast)에서는 이어 붙인 시퀀스와 기록별 순전파의
        #   커널 축약 순서 차이가 큰 모델에서 상대 1e-2 가까이 나와(Gemma-4-12B 8장 0.0084) 경계 누설과 가르지 못함 → 같은 묶음을 init 가중치 fp32 로
        #   다시 재어 그 값으로 판정(문턱 그대로). 첫 걸음 전 = init(LoRA 는 B = 0)이라 fp32 init 과 같은 함수. 누설이면 fp32 에서도 그대로 남음
        f32 = _pack_check_fp32(spec, probe_recs, dev, rank, sharded, restart)
        chk = {**f32, "judged_on": "fp32(init 다시 올림)", "bf16": chk}
    chk = {**chk, "mask": mchk}
    if mchk["ok"] is False:
        raise EngineFailure(
            "param_value_not_implemented",
            f"{PACK_FAIL_PREFIX} — 앞 기록 토큰을 바꾸자 뒤 기록 은닉 상태가 {mchk['masked_change']:.3g} 만큼 바뀜"
            f"(경계 없음 {mchk['unmasked_change']:.3g} 의 {mchk['masked_change'] / max(mchk['unmasked_change'], 1e-30):.3g} 배 — 허용 {LF.SELFCHECK_RATIO} 배 이하). "
            "위치 번호로 기록을 끊지 못하는 주의 구조이거나 transformers 판이 다릅니다(sft.md §5)",
        )
    if chk["ok"] is False:
        raise EngineFailure(
            "param_value_not_implemented",
            f"{PACK_FAIL_PREFIX} — 이어 붙인 시퀀스의 손실 합 {chk['packed']:.6g} ≠ 기록별 합 "
            f"{chk['separate']:.6g}(상대 {chk['rel']:.3g} > {LF.PACK_SELFCHECK_REL} · {chk.get('judged_on')}). 위치 번호로 기록을 끊지 못하는 주의 구조이거나 transformers 판이 다릅니다(sft.md §5)",
        )
    # 출발 전 점검의 init 가중치 측정(첫 걸음 전 · 재개 상태를 불러오기 전 — sft.md §11 ②③⑨). 학습 명령은 켜지 않음
    pre = _preflight_measures(
        spec, lm, model, cache, sp, dev, autocast, rank, world, sharded, log, eval_check
    )
    if eval_secs is not None:
        pre["probe_eval_seconds"] = (
            eval_secs  # (ⅰ) 시간 — measure 의 판정 칸 밖(점검 학습 계획 재료)
        )
    ckp = Checkpointer(
        spec.get("ck"),
        sharded=sharded,
        rank=rank,
        world=world,
        cuda=cuda,
        init_model_dir=spec["init_model_dir"],
        attn=DT.ATTN_IMPLEMENTATION,
        lora=lora,
        log=log if rank == 0 else (lambda m: None),
    )

    def step_recs(s: int) -> list[str]:
        """자료 선택기(tr-11) — 걸음 s 의 기록(전역 순서). 학습 고리와 상태 지문이 같이 씀. 밀림 0(시험 손잡이 fp_break=data 가 아니면 언제나)이면
        걸음 계획 그대로(이전 판과 같은 값)."""
        if not ckp.data_shift:
            return sp.step_records(s)
        e, kk = divmod(s - 1, sp.spe)
        order = sp.orders[e]
        st = kk * sp.per_step + ckp.data_shift
        return [order[(st + j) % len(order)] for j in range(sp.per_step)]

    ckp.data_selector = _fp_selector(step_recs, sp, rank, world)
    st0 = ckp.restore(model, opt)
    wsc = (
        _Watch(spec["watch"], lm, model, dev, autocast, rank, world, sharded, log, eval_check)
        if spec.get("watch")
        else None
    )
    if (
        wsc is not None
    ):  # 시작 지점(이번 run 첫 걸음 − 1) · 끊고 이은 걸음이 지점인데 결과가 없으면 그 자리에서
        wsc.at(int(st0["start"]) - 1)
    vsc = (
        _Val(spec["val"], lm, cache, dev, autocast, rank, world, sharded, log)
        if spec.get("val")
        else None
    )
    if (
        vsc is not None
    ):  # 끊고 이은 걸음이 검증 지점인데 결과가 없으면 그 자리에서(재개 상태는 그 걸음 뒤 상태)
        vsc.at(int(st0["start"]) - 1)
    trace: list[dict[str, Any]] = st0["trace"]
    step_secs: list[float] = st0["step_seconds"]
    first = st0["start"]
    steps_run = int(spec["steps_run"])
    lrs = spec["lrs"]
    lbreak = spec.get("label_break")  # 시험 손잡이(label-tap-1 음성 대조) — 보통 None
    tap: list[dict[str, Any]] | None = (
        [] if spec.get("label_tap") else None
    )  # 점검 ⑩ 붙잡기(출발 전 점검만)
    if cuda:
        torch.cuda.reset_peak_memory_stats(dev)
        torch.cuda.synchronize(dev)
    t0 = time.monotonic()
    t1 = None
    try:
        for s in range(first, steps_run + 1):
            ts = time.monotonic()
            lr = float(lrs[s - 1])
            for g in opt.param_groups:
                g["lr"] = lr
            recs = step_recs(s)  # 자료 선택기(tr-11 — 상태 지문이 같은 함수를 읽음)
            n_step = sum(n_loss[r] for r in recs)
            seqs = D.pack(D.rank_slice(recs, rank, world), lengths, seq_len)
            n_iter = len(seqs)
            if sharded:
                t = torch.tensor([n_iter], dtype=torch.long, device=dev)
                dist.all_reduce(t, op=dist.ReduceOp.MAX)
                n_iter = int(t)
            acc = torch.zeros((), dtype=torch.float32, device=dev)
            scale = spec.get("loss_scale")  # 시험 손잡이(출발 전 점검 ② 음성 대조) — 보통 None
            n_lab = 0  # 〔label-tap-1 (가) — sft.md §42.15〕 모델 호출 직전 라벨의 무시 아님 수(장 안 합)
            for i in range(n_iter):
                if i < len(seqs):
                    x, lab, pos, _nl = LF.packed_inputs(
                        [cache.get(r) for r in seqs[i]], restart_positions=restart
                    )
                else:  # 채움 순전파(분할 경로 — 이 장의 시퀀스가 모자람): 표지 없음 → 손실·기울기 0
                    x, lab, pos, _nl = LF.packed_inputs(
                        [cache.get(recs[0])], restart_positions=restart
                    )
                    lab.fill_(LF.IGNORE)
                if lbreak is not None and i < len(seqs):  # 시험 손잡이 label_break(음성 대조)
                    lab = _break_labels(lbreak, x, lab, pos)
                if tap is not None and s == first and rank == 0 and i < len(seqs) and i < TAP_SEQS:
                    tap.append(
                        {
                            "rids": list(seqs[i]),
                            "x": [int(t) for t in x[0].tolist()],
                            "lab": [int(t) for t in lab[0].tolist()],
                            "pos": None if pos is None else [int(t) for t in pos[0].tolist()],
                        }
                    )
                n_lab += int((lab != LF.IGNORE).sum())
                pd = None if pos is None else pos.to(dev)
                with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                    ls = lm(x.to(dev), labels=lab.to(dev), pos=pd)
                if scale is not None:
                    ls = ls * float(scale)
                (
                    ls * world / n_step
                ).backward()  # FSDP 가 장 사이 기울기를 평균으로 줄이므로 × world → 전역 토큰 평균
                acc += ls.detach().float()
            if sharded:
                dist.all_reduce(acc)
                tl = torch.tensor([n_lab], dtype=torch.long, device=dev)
                dist.all_reduce(tl)
                n_lab = int(tl)
            if (
                tap is not None and s == first and rank == 0
            ):  # 점검 ⑩ 재료 — 첫 걸음의 실제 호출 인자
                tp = Path(spec["label_tap"])
                tp.parent.mkdir(parents=True, exist_ok=True)
                tp.write_text(json.dumps({"step": s, "sequences": tap}), encoding="utf-8")
            if n_lab != n_step and not spec.get("label_tap_compensate"):
                raise EngineFailure(
                    "internal_error",
                    f"학습기 입구의 손실 대상 토큰 수 {n_lab} 가 계획 {n_step} 와 다릅니다(걸음 {s}) — 묶기·가림 코드 회귀",
                )
            mean = float(acc) / n_step
            gn = torch.nn.utils.clip_grad_norm_(params, SFT_OPT_V1["clip_grad_norm"])
            opt.step()
            opt.zero_grad(set_to_none=True)
            if not math.isfinite(mean):
                raise EngineFailure("nan_loss", f"걸음 {s} 의 손실이 유한한 수가 아님({mean})")
            gn_f = float(gn.full_tensor() if hasattr(gn, "full_tensor") else gn)
            row = {
                "step": s,
                "epoch": sp.epoch_of(s),
                "records": len(recs),
                "tokens": sum(lengths[r] for r in recs),
                "loss_tokens": n_step,
                "loss": mean,
                "lr": lr,
                "grad_norm": gn_f,
                "clipped": gn_f > SFT_OPT_V1["clip_grad_norm"],
            }
            if cuda:
                torch.cuda.synchronize(dev)
            step_secs.append(round(time.monotonic() - ts, 6))
            trace.append(row)
            if s == first:
                t1 = time.monotonic()
            if rank == 0 and (s in (first, steps_run) or s % 50 == 0):
                log(f"sft: 걸음 {s}/{steps_run} 손실 {mean:.4f} lr {lr:.3g}")
            if wsc is not None:  # 조기 신호 지점 — 재개 상태 저장보다 먼저
                wsc.at(s)
            if vsc is not None:  # 〔§42.31〕 검증 지점 — 재개 상태 저장보다 먼저
                vsc.at(s)
            ckp.after_step(s, model, opt, trace, step_secs, 0)
    except torch.cuda.OutOfMemoryError as e:
        raise EngineFailure("oom", f"GPU 메모리 부족: {e}") from e
    if cuda:
        torch.cuda.synchronize(dev)
    t_end = time.monotonic()
    peak = torch.cuda.max_memory_allocated(dev) / 2**20 if cuda else 0.0
    if sharded:
        pk = torch.tensor([peak], dtype=torch.float64, device=dev)
        dist.all_reduce(pk, op=dist.ReduceOp.MAX)
        peak = float(pk)
    lprobe = None
    if lspec is not None and lora.get(
        "merge_probe"
    ):  # 출발 전 점검 ⑧ (가) — 걸음 n 기록, 어댑터를 단 모델 자신의 손실(기록마다 따로)
        ids = sp.step_records(steps_run)
        tot, cnt = _ref_sums(lm, cache, ids, dev, autocast, rank, world, sharded)
        # 〔§42.23 ②〕 같은 모델·같은 기록에서 어댑터를 끈 손실(B 를 잠시 0 — 순전파 한 번, 뒤에 바이트 그대로 되돌림) → 어댑터 효과
        with lora_off(model):
            tot0, cnt0 = _ref_sums(lm, cache, ids, dev, autocast, rank, world, sharded)
        lprobe = {
            "step": steps_run,
            "records": ids,
            "loss_tokens": cnt,
            "loss": tot / cnt if cnt else None,
            "loss_init": tot0 / cnt0 if cnt0 else None,
        }
    aprobe = None
    if (
        lspec is not None and lora.get("adapter_probe")
    ):  # 〔T3-S — §42.28 ③〕 adapter-rt-1 의 ⓣ — 살아 있는 A·B · 내보내기 왕복 ⓟ 와 같은 계산 꼴(autocast 없음 — 한 장)
        ids = [str(r) for r in lora["adapter_probe"]]
        tot, cnt = _ref_sums(lm, cache, ids, dev, False, rank, world, sharded)
        aprobe = {"records": len(ids), "loss_tokens": cnt, "loss_sum": tot}
    out_dir = spec.get("out_model_dir")
    adapter_only = not out_dir and lspec is not None and bool(lora.get("adapter_out"))
    t_save = time.monotonic()
    adapter_sha = None
    if (
        out_dir and lspec is not None
    ):  # LoRA final — 병합 가중치 + adapter/(sft.md §6.2 ④ — 모든 순위가 모으기에 참여)
        adapter_sha = ckp.write_lora(model, Path(out_dir), Path(lora["adapter_out"]))
    elif adapter_only:  # 〔T3-S — §42.28 ③〕 train-adapter — 병합 없이 adapter/ 만
        adapter_sha = write_adapter_only(model, lora, rank, sharded)
    elif out_dir:
        if sharded:
            full = FS.full_bf16_state(model, rank)
            if rank == 0:
                ref = ckp._ref or transformers.AutoModelForCausalLM.from_pretrained(
                    spec["init_model_dir"],
                    dtype=torch.bfloat16,
                    attn_implementation=DT.ATTN_IMPLEMENTATION,
                )
                ref.load_state_dict(full, strict=True)
                ref.config.dtype = "bfloat16"
                ref.save_pretrained(str(out_dir), safe_serialization=True)
                DT.share_mode(Path(out_dir))
        else:
            model.to(torch.bfloat16)
            model.config.dtype = "bfloat16"
            model.save_pretrained(str(out_dir), safe_serialization=True)
            DT.share_mode(Path(out_dir))
    export_seconds = round(time.monotonic() - t_save, 3) if out_dir or adapter_only else None
    n_run = steps_run - first + 1
    sps = (n_run - 1) / (t_end - t1) if t1 is not None and n_run > 1 and t_end > t1 else None
    res = {
        "trace": trace,
        "step_seconds": step_secs,
        "determinism": det,
        "pack_check": chk,
        "peak_gpu_mb": round(float(peak), 1),
        "train_seconds": round(t_end - t0, 3),
        "first_step_seconds": round(t1 - t0, 3) if t1 is not None else None,
        "steps_per_second": round(sps, 3) if sps else None,
        "device": dev_type,
        "checkpointing": ckp.summary(),
        "export_seconds": export_seconds,
        **pre,
        **(
            {
                "lora": {
                    "trainable_params": n_lora,
                    "merge_probe": lprobe,
                    "adapter_sha256": adapter_sha,
                    **({"adapter_probe": aprobe} if aprobe is not None else {}),
                }
            }
            if lspec is not None
            else {}
        ),
    }
    if sharded:
        if rank == 0:
            scratch = Path(spec["scratch"])
            tmp = scratch / "result.json.tmp"
            tmp.write_text(json.dumps(res, allow_nan=False), encoding="utf-8")
            os.replace(tmp, scratch / "result.json")
        dist.barrier()
        dist.destroy_process_group()
    return res


def _eval_form_check(
    spec: dict[str, Any],
    dev: Any,
    rank: int,
    world: int,
    sharded: bool,
    log: Callable[[str], None],
) -> tuple[dict[str, Any] | None, float | None]:
    """점검 ⑨ · 걸음 0 대조의 (ⅰ) eval 동형 채점(cpt.md §15.38 ④-1·5·9 · sft.md ⑨ 〔2026-11-28〕) — 학습 모델을 세우기 전에 부름(모든 순위).
    재료 = spec.probe(preflight ⑨) 또는 check_start 인 spec.watch(학습 첫 조각). eval_skip(받은 점검이 같은 probe 로 (ⅰ) 통과)이면 건너뛰고 그 수를 옮겨 적음,
    아니면 init 을 probe.json.batch 꼴로 따로 올려 채점 → forget.check_5b. 학습 명령은 어긋나면 여기서 멈춤(점검은 끝에 판정 — 산출 없음)."""
    from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415
    from ._vendor.pmodel_train import probescore as PS  # noqa: PLC0415

    w = spec.get("watch")
    src = spec.get("probe") or (w if w and w.get("check_start") else None)
    if not src:
        return None, None
    ef = src.get("eval_form") or {}
    secs = None
    skip = src.get("eval_skip")
    if skip is not None:
        chk = {
            **{k: v for k, v in (skip.get("check") or {}).items() if k != "train_path"},
            "status": "skipped",
            "from_preflight": skip.get("from_preflight"),
        }
        if rank == 0:
            log(
                f"sft: 걸음 0 대조의 (ⅰ) eval 동형 채점은 점검 {skip.get('from_preflight')} 에서 함(같은 probe)"
            )
    else:
        plan = json.loads(Path(src["rows"]).read_text(encoding="utf-8"))
        meta = json.loads(Path(src["meta"]).read_text(encoding="utf-8"))
        lps, info = PS.score_eval_form(
            spec["init_model_dir"],
            plan,
            src["tokens"],
            [int(m[5]) for m in meta["lines"]],
            dtype=str(ef.get("dtype")),
            dev=dev,
            rank=rank,
            world=world,
            sharded=sharded,
        )
        chk = {
            **FG.check_5b(meta["lines"], lps, meta["ref"], meta["benches"]),
            "status": "run",
            "from_preflight": None,
        }
        secs = info["seconds"]  # 시간은 판정 칸 밖(실행마다 다름)
        if rank == 0:
            log(
                f"sft: (ⅰ) eval 동형 채점({info['dtype']}) — 일치 {chk['agree_share']}·경보 평균 차 {chk['avg_diff_pp']}%p · {info['seconds']}초"
            )
    chk["dtype"] = ef.get("dtype")
    chk["probe"] = src.get("probe_cid")
    if w and w.get("check_start") and not spec.get("probe") and not FG.check_5b_pass(chk):
        raise EngineFailure("preflight_check_failed", "(ⅰ) " + FG.check_5b_message(chk))
    return chk, secs


class _Watch:
    """조기 신호 채점(sft.md §8.1 ③). w = {rows, tokens, meta(probe.score_spec 의 파일), points[걸음], dir, check_start, rotate}."""

    def __init__(
        self,
        w: dict[str, Any],
        lm: Any,
        model: Any,
        dev: Any,
        autocast: bool,
        rank: int,
        world: int,
        sharded: bool,
        log: Callable[[str], None],
        eval_check: dict[str, Any] | None = None,
    ) -> None:
        self.w, self.lm, self.model, self.dev = w, lm, model, dev
        self.eval_check = eval_check
        self.autocast, self.rank, self.world, self.sharded, self.log = (
            autocast,
            rank,
            world,
            sharded,
            log,
        )
        self.points = {int(x) for x in w["points"]}
        self.dir = Path(w["dir"])
        self._meta: dict[str, Any] | None = None
        self._plan: dict[str, Any] | None = None

    def path(self, step: int) -> Path:
        return self.dir / f"step-{step:09d}.json"

    def at(self, step: int) -> None:
        if step not in self.points or self.path(step).is_file():
            return
        from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415
        from ._vendor.pmodel_train import probescore as PS  # noqa: PLC0415

        if self._meta is None:
            self._plan = json.loads(Path(self.w["rows"]).read_text(encoding="utf-8"))
            self._meta = json.loads(Path(self.w["meta"]).read_text(encoding="utf-8"))
        meta = self._meta
        t = time.monotonic()
        lps = PS.score(
            self.lm,
            self.model,
            self._plan,
            self.w["tokens"],
            [int(m[5]) for m in meta["lines"]],
            dev=self.dev,
            autocast=self.autocast,
            rank=self.rank,
            world=self.world,
            sharded=self.sharded,
            head_fp32=True,  # 학습 경로 채점 = 몸통 학습 자료형 · 머리 fp32(cpt.md §15.38 ④-2·9)
        )
        if self.w.get("rotate"):  # 시험 손잡이(시작 대조 음성 대조 — probe_rotate)
            lps = [v[1:] + v[:1] for v in lps]
        doc: dict[str, Any] = {
            "step": step,
            "picks": [FG.argmax_first(v) for v in lps],
            "seconds": round(time.monotonic() - t, 3),
        }
        if step == 0 and self.w.get("check_start"):
            # 두 겹(sft.md ⑨ 〔2026-11-28〕 = cpt §15.38): (ⅰ) 첫 걸음 전 eval 동형 채점(또는 받은 점검에서 함) · (ⅱ) 이 학습 경로 채점
            if self.eval_check is None:
                raise RuntimeError("걸음 0 대조의 (ⅰ) 이 없음 — 엔진이 학습 모델을 세우기 전에 잼")
            chk = {
                **self.eval_check,
                "train_path": FG.check_5b_train(
                    meta["lines"], lps, meta["ref"], meta["benches"], dtype=SCORE_DTYPE
                ),
            }
            doc["check"] = chk
            if not FG.check_5b_both_pass(chk):
                raise EngineFailure("preflight_check_failed", FG.check_5b_messages(chk))
        if self.rank == 0:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / f"_tmp-{step:09d}.json"
            tmp.write_text(json.dumps(doc, allow_nan=False), encoding="utf-8")
            os.replace(tmp, self.path(step))
            self.log(f"sft: 조기 신호 망각 문항 채점 — 걸음 {step}({doc['seconds']}초)")
        if self.sharded:
            import torch.distributed as dist  # noqa: PLC0415

            dist.barrier()


def write_adapter_only(model: Any, lora: dict[str, Any], rank: int, sharded: bool) -> str | None:
    """〔T3-S — sft.md §42.28 ③〕 병합하지 않고 adapter/(PEFT 꼴)만 — 공용 엔진 Checkpointer.write_lora 의 어댑터 쪽과 같은 함수·같은 상태
    (한 장 = state_dict 의 A·B CPU 사본 · 분할 = 모든 순위가 모으기에 참여하고 순위 0 만 씀). 반환 = 어댑터 파일 sha256(순위 0 — 그 밖은 None)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415
    from ._vendor.pmodel_train.determinism import share_mode  # noqa: PLC0415

    spec = LR.spec_of(lora["spec"])
    if sharded:
        ad = LR.gather_lora_state(model, rank)
    else:
        ad = {k: v.detach().cpu() for k, v in LR.lora_state(model).items()}
    sha = None
    if rank == 0:
        sha = LR.save_adapter(Path(lora["adapter_out"]), ad, spec, str(lora["base_ref"]))
        share_mode(Path(lora["adapter_out"]))
    del ad
    if sharded:
        import torch.distributed as dist  # noqa: PLC0415

        dist.barrier()
    return sha


def lora_attach(model: Any, lora: dict[str, Any] | None) -> Any:
    """LoRA 달기(sft.md §6.2 ② — 공용 엔진 사본 lora): 대상 선형마다 A(kaiming 균등 — seed 에서 파생한 따로 흐름)·B(0) · 기반 동결 · 동결 매개변수 bf16
    (계산 자료형 bf16 고정 — 버퍼는 그대로). 반환 = LoraSpec | None."""
    if lora is None:
        return None
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    spec = LR.spec_of(lora["spec"])
    LR.attach(model, spec, int(lora["seed"]))
    LR.cast_frozen(model, torch.bfloat16)
    return spec


def trainable(model: Any) -> list[Any]:
    """학습 매개변수(LoRA 면 A·B 만) — 등록 순서."""
    return [p for p in model.parameters() if p.requires_grad]


def merged_probe_loss(
    *, model_dir: Path, tok_dir: Path, ids: list[str], device: str = "cuda"
) -> dict[str, Any]:
    """출발 전 점검 ⑧ (나)(sft.md §11 ⑧ · cpt §15.24 ⑦) — 내보낸 병합 가중치를 새로 올린 모델로 (가) 와 같은 기록의 모델 자신의 손실(기록마다 따로 —
    transformers 순전파 + labels, 응답 토큰만). (가) 와 같은 자료형: 매개변수 bf16 + autocast(학습 쪽 동결 기반 bf16 + autocast 와 같은 꼴). 한 장치."""
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    from . import data as D  # noqa: PLC0415
    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415
    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    cuda = device == "cuda"
    dev = torch.device("cuda:0") if cuda else torch.device("cpu")
    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(model_dir), dtype=torch.float32, attn_implementation=DT.ATTN_IMPLEMENTATION
    ).to(dev)
    with torch.no_grad():
        for p in model.parameters():
            p.data = p.data.to(torch.bfloat16)
    lm = LF.make_lm(model, fused=False, softcap=LF.softcap_of(model))
    tot, cnt = _ref_sums(lm, D.TokCache(Path(tok_dir)), ids, dev, True, 0, 1, False)
    del model, lm
    if cuda:
        torch.cuda.empty_cache()
    return {"loss_tokens": cnt, "loss": tot / cnt if cnt else None}


class lora_off:  # noqa: N801 — 문맥 관리자(함수처럼 씀)
    """어댑터를 잠시 끔(sft.md §42.23 ② — 어댑터 효과의 L_init): 모든 lora_B 가중치를 0 으로 두었다가 나올 때 사본으로 바이트 그대로 되돌림.
    LoRA 훅의 더함 = out + 배율 · B(A x) 이 0 이 되어 어댑터를 건너뛴 순전파와 같음. 분할(FSDP2)이면 순위마다 자기 조각만."""

    def __init__(self, model: Any) -> None:
        self.params = [p for n, p in model.named_parameters() if n.endswith("lora_B.weight")]
        self.saved: list[Any] = []

    def __enter__(self) -> lora_off:
        import torch  # noqa: PLC0415

        with torch.no_grad():
            for p in self.params:
                self.saved.append(p.detach().clone())
                p.zero_()
        return self

    def __exit__(self, *exc: Any) -> None:
        import torch  # noqa: PLC0415

        with torch.no_grad():
            for p, v in zip(self.params, self.saved, strict=True):
                p.copy_(v)
        self.saved = []


def _pack_check_fp32(
    spec: dict[str, Any], recs: list[Any], dev: Any, rank: int, sharded: bool, restart: bool
) -> dict[str, Any]:
    """점검 ④ 패킹 동일성의 fp32 재셈(bf16 값이 문턱을 넘을 때만 — sft.md §11 ④ · §42.7): 순위 0 이 init 가중치를 fp32 로 따로 올려(같은 주의 구현 ·
    같은 손실 경로 · TF32 끔) 같은 묶음의 이어 붙인 손실 대 기록별 합을 잼, 분할이면 결과를 모든 순위에 나눔. eval 모드·기울기 없음·난수 소비 없음."""
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415
    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    out: list[Any] = [None]
    if rank == 0:
        cuda = dev.type == "cuda"
        tf = (
            (torch.backends.cuda.matmul.allow_tf32, torch.backends.cudnn.allow_tf32)
            if cuda
            else None
        )
        if cuda:
            torch.backends.cuda.matmul.allow_tf32 = False
            torch.backends.cudnn.allow_tf32 = False
        try:
            m = transformers.AutoModelForCausalLM.from_pretrained(
                spec["init_model_dir"],
                dtype=torch.float32,
                attn_implementation=DT.ATTN_IMPLEMENTATION,
            ).to(dev)
            lm = LF.make_lm(m, fused=bool(spec["fused_loss"]), softcap=LF.softcap_of(m))
            out[0] = LF.pack_selfcheck(lm, recs, dev, autocast=False, restart_positions=restart)
            del m, lm
        finally:
            if tf is not None:
                torch.backends.cuda.matmul.allow_tf32, torch.backends.cudnn.allow_tf32 = tf
                torch.cuda.empty_cache()
    if sharded:
        import torch.distributed as dist  # noqa: PLC0415

        dist.broadcast_object_list(out, src=0)
    return out[0]


def _fp_selector(
    step_recs: Callable[[int], list[str]], sp: Any, rank: int, world: int
) -> Callable[[int], dict[str, Any]]:
    """상태 지문의 자료 위치(공용 엔진 tr-11 — cpt.md §15.54 ① 4 · sft.md §42.36 · 리뷰 235301Z ④): 학습 고리의 자료 선택기 step_recs 가
    걸음 s 에 이 순위에 주는 기록 id(rank_slice — 학습과 같은 몫) + 걸음 계획 전체 순서 해시(처음 부를 때 한 번 셈). 범위 밖 걸음은 next_batch = None."""
    import hashlib  # noqa: PLC0415

    from . import data as D  # noqa: PLC0415

    cache: dict[str, str] = {}

    def sel(s: int) -> dict[str, Any]:
        if "order" not in cache:
            cache["order"] = hashlib.sha256(
                json.dumps(sp.orders, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
        nb = None
        if 1 <= s <= sp.total:
            mine = D.rank_slice(step_recs(s), rank, world)
            nb = {"step": s, "rank": rank, "keys": [str(r) for r in mine]}  # 기록 id — 실제 순서
        return {"seqs_per_step": sp.per_step, "order_sha256": cache["order"], "next_batch": nb}

    return sel


def _break_labels(kind: str, x: Any, lab: Any, pos: Any | None) -> Any:
    """시험 손잡이 label_break(sft.md §42.15 음성 대조 넷 — 제품 경로에서는 부르지 않음). x·lab·pos = [1, L]. 반환 = 바꾼 라벨(새 텐서).
    user = 첫 라벨 앞(사용자·system 턴) 자리 라벨 켬 · all = 기록 첫 자리 밖 모두 라벨(가림 누락) · shift = 한 칸 밀림 · cross = 뒤 기록 첫 자리 라벨 켬."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    lab = lab.clone()
    n = lab.shape[1]
    starts = (
        [t for t in range(n) if int(pos[0, t]) == 0] if pos is not None else [0]
    )  # 기록 첫 자리
    if kind == "user":
        on = [t for t in range(n) if int(lab[0, t]) != LF.IGNORE]
        f = on[0] if on else n
        for t in range(1, f):
            lab[0, t] = x[0, t]
    elif kind == "all":
        for t in range(n):
            if t not in starts:
                lab[0, t] = x[0, t]
    elif kind == "shift":
        lab = torch.roll(lab, shifts=1, dims=1)
        lab[0, 0] = LF.IGNORE
    elif kind == "cross":
        for t in starts[1:]:
            lab[0, t] = x[0, t]
    else:
        raise ValueError(f"모르는 label_break {kind!r}")
    return lab


#: 병합 왕복 탐욕 생성의 한 묶음 프롬프트 수(왼쪽 채움 · 주의 가림 — ⓟ·ⓠ 가 같은 묶음 꼴이라 대조가 같은 조건, 설계 범위)
MRT_BATCH = 8


def _greedy_batch(
    model: Any, prompts: list[list[int]], stop: set[int], max_new: int, dev: Any
) -> list[list[int]]:
    """탐욕 생성(병합 왕복 — sft.md §42.16 (나)): 프롬프트 여럿을 왼쪽 채움(주의 가림 0 · 위치 번호 = 가림 누적 − 1)으로 묶어 캐시 순전파 ·
    마지막 자리 로짓만(logits_to_keep 1) argmax · 줄마다 멈춤 목록 토큰을 내면 그 토큰까지 넣고 그 줄은 끝. 난수 소비 없음. 반환 = 줄별 생성 id."""
    import torch  # noqa: PLC0415

    b = len(prompts)
    if not b:
        return []
    width = max(len(p) for p in prompts)
    ids = torch.zeros((b, width), dtype=torch.long)
    att = torch.zeros((b, width), dtype=torch.long)
    for i, p in enumerate(prompts):
        ids[i, width - len(p) :] = torch.tensor(p, dtype=torch.long)
        att[i, width - len(p) :] = 1
    ids, att = ids.to(dev), att.to(dev)
    pos = (att.cumsum(-1) - 1).clamp(min=0)
    out: list[list[int]] = [[] for _ in range(b)]
    done = [False] * b
    with torch.no_grad():
        o = model(
            input_ids=ids, attention_mask=att, position_ids=pos, use_cache=True, logits_to_keep=1
        )
        for _ in range(max_new):
            nxt = torch.argmax(o.logits[:, -1].float(), dim=-1)
            for i, t in enumerate(nxt.tolist()):
                if not done[i]:
                    out[i].append(int(t))
                    done[i] = int(t) in stop
            if all(done):
                break
            att = torch.cat([att, torch.ones((b, 1), dtype=torch.long, device=dev)], dim=1)
            pos = pos[:, -1:] + 1
            o = model(
                input_ids=nxt[:, None],
                attention_mask=att,
                position_ids=pos,
                past_key_values=o.past_key_values,
                use_cache=True,
                logits_to_keep=1,
            )
    return out


def _load_adapter(model: Any, adapter_dir: Path, lora: dict[str, Any]) -> None:
    """병합 전 모델 ⓟ(sft.md §42.16) — init 에 도구의 LoRA 경로로 A·B 를 달고(공용 엔진 사본 lora.attach) 내보낸 adapter/ 파일 값을 불러 넣음(어댑터 파일 왕복).
    어댑터 파일의 A·B 열쇠 집합이 단 모듈의 것과 정확히 같아야 함."""
    import torch  # noqa: PLC0415
    from safetensors.torch import load_file  # noqa: PLC0415

    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    spec = LR.spec_of(lora["spec"])
    LR.attach(model, spec, int(lora["seed"]))
    got = load_file(str(Path(adapter_dir) / LR.ADAPTER_WEIGHTS))
    want = set(LR.lora_names(model))
    keys = {k[len(LR.PEFT_PREFIX) :]: v for k, v in got.items() if k.startswith(LR.PEFT_PREFIX)}
    if set(keys) != want:
        raise ValueError(
            f"어댑터 파일의 A·B 열쇠 {len(keys)}개가 단 모듈 {len(want)}개와 다름(빠짐 {sorted(want - set(keys))[:3]} · 남음 {sorted(set(keys) - want)[:3]})"
        )
    params = dict(model.named_parameters())
    with torch.no_grad():
        for k, v in keys.items():
            params[k].copy_(v.to(params[k].dtype))


def merge_roundtrip(
    *,
    q_model_dir: Path,
    init_model_dir: Path | None,
    adapter_dir: Path | None,
    lora: dict[str, Any] | None,
    tok_dir: Path,
    rids: list[str],
    prompts: list[list[int]],
    stop_ids: list[int],
    max_new: int,
    device: str = "cuda",
) -> dict[str, Any]:
    """병합 내보내기 왕복 `merge-rt-1` 의 잼(sft.md §42.16) — 한 장(순위 0 · 도구 프로세스) · bf16 · ⓠ(내보낸 model/ 을 디스크에서 다시 읽음)와
    ⓟ(LoRA 만 — init + 내보낸 adapter/ 를 도구의 LoRA 경로로 다시 붙임)를 차례로 올려 같은 기록의 (가) 응답 손실 합·수 · (나) 탐욕 생성 id 를 잼.
    판정은 부르는 쪽(cli.merge_roundtrip_check). 전체 학습은 pre = None. 반환 {post: [{loss_sum, loss_n, gen}], pre: [...] | None, seconds}."""
    import torch  # noqa: PLC0415

    from . import data as D  # noqa: PLC0415

    cuda = device == "cuda"
    dev = torch.device("cuda:0") if cuda else torch.device("cpu")
    cache = D.TokCache(Path(tok_dir))
    stop = {int(x) for x in stop_ids}
    t0 = time.monotonic()
    q = _mrt_load(Path(q_model_dir), dev)
    post = _mrt_measure(q, cache, rids, prompts, stop, max_new, dev)
    del q
    if cuda:
        torch.cuda.empty_cache()
    pre = None
    if lora is not None and adapter_dir is not None and init_model_dir is not None:
        pre = _mrt_reattached(
            Path(init_model_dir), Path(adapter_dir), lora, cache, rids, prompts, stop, max_new, dev
        )
    return {"post": post, "pre": pre, "seconds": round(time.monotonic() - t0, 3)}


def _mrt_load(path: Path, dev: Any) -> Any:
    """왕복 재료 모델 — 디스크에서 bf16 으로 올림(한 장)."""
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415

    return transformers.AutoModelForCausalLM.from_pretrained(
        str(path), dtype=torch.bfloat16, attn_implementation=DT.ATTN_IMPLEMENTATION
    ).to(dev)


def _mrt_measure(
    model: Any,
    cache: Any,
    rids: list[str],
    prompts: list[list[int]],
    stop: set[int],
    max_new: int,
    dev: Any,
) -> list[dict[str, Any]]:
    """왕복 (가) 기록마다 응답 손실 합·수(autocast 없음 · lossfn ref 경로) · (나) 탐욕 생성 id(MRT_BATCH 묶음)."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    model.eval()
    lm = LF.make_lm(model, fused=False, softcap=LF.softcap_of(model))
    rows = []
    with torch.no_grad():
        for rid in rids:
            x, lab, pos, n = LF.packed_inputs([cache.get(rid)])
            pd = None if pos is None else pos.to(dev)
            loss = lm(x.to(dev), labels=lab.to(dev), pos=pd, ref=True)
            rows.append({"loss_sum": float(loss.float()) * n if n else 0.0, "loss_n": int(n)})
    gens: list[list[int]] = []
    for i in range(0, len(prompts), MRT_BATCH):
        gens += _greedy_batch(model, prompts[i : i + MRT_BATCH], stop, max_new, dev)
    for r, g in zip(rows, gens, strict=True):
        r["gen"] = g
    return rows


def _mrt_reattached(
    init_model_dir: Path,
    adapter_dir: Path,
    lora: dict[str, Any],
    cache: Any,
    rids: list[str],
    prompts: list[list[int]],
    stop: set[int],
    max_new: int,
    dev: Any,
) -> list[dict[str, Any]]:
    """ⓟ — init(bf16) + 내보낸 adapter/ 를 도구 LoRA 경로로 다시 붙인 모델의 (가)·(나) + 기록마다 어댑터를 끈 손실 합 loss_sum_init(§42.23 ② — 어댑터 효과)."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    pm = _mrt_load(init_model_dir, dev)
    _load_adapter(pm, adapter_dir, lora)
    pre = _mrt_measure(pm, cache, rids, prompts, stop, max_new, dev)
    # 〔§42.23 ②〕 같은 ⓟ·같은 기록에서 어댑터를 끈 손실(생성 없이 순전파만) → 어댑터 효과
    lm0 = LF.make_lm(pm, fused=False, softcap=LF.softcap_of(pm))
    with lora_off(pm), torch.no_grad():
        for row, rid in zip(pre, rids, strict=True):
            x, lab, pos, n = LF.packed_inputs([cache.get(rid)])
            pd = None if pos is None else pos.to(dev)
            v = lm0(x.to(dev), labels=lab.to(dev), pos=pd, ref=True)
            row["loss_sum_init"] = float(v.float()) * n if n else 0.0
    del pm, lm0
    if dev.type == "cuda":
        torch.cuda.empty_cache()
    return pre


def adapter_roundtrip(
    *,
    init_model_dir: Path,
    adapter_dir: Path,
    lora: dict[str, Any],
    tok_dir: Path,
    rids: list[str],
    prompts: list[list[int]],
    stop_ids: list[int],
    max_new: int,
    device: str = "cuda",
) -> dict[str, Any]:
    """〔T3-S — sft.md §42.28 ③〕 내보내기 왕복 `adapter-rt-1` 의 ⓟ 잼 — merge-rt-1 의 ⓟ 와 같은 함수(init + 내보낸 adapter/ · 한 장 · 순위 0 · bf16).
    ⓣ(살아 있는 A·B)는 학습 엔진이 학습 끝에 잼(spec.lora.adapter_probe). 판정은 부르는 쪽(cli.adapter_roundtrip_check). 반환 {pre: [...], seconds}."""
    import torch  # noqa: PLC0415

    from . import data as D  # noqa: PLC0415

    dev = torch.device("cuda:0") if device == "cuda" else torch.device("cpu")
    t0 = time.monotonic()
    pre = _mrt_reattached(
        Path(init_model_dir),
        Path(adapter_dir),
        lora,
        D.TokCache(Path(tok_dir)),
        rids,
        prompts,
        {int(x) for x in stop_ids},
        max_new,
        dev,
    )
    return {"pre": pre, "seconds": round(time.monotonic() - t0, 3)}


class _Val:
    """검증 손실(sft.md §42.31 판 1.1). v = {points[걸음], dir}. 잴 기록 = 토큰 캐시의 val(길이 안 검증 기록 — id 정렬 순)."""

    def __init__(
        self,
        v: dict[str, Any],
        lm: Any,
        cache: Any,
        dev: Any,
        autocast: bool,
        rank: int,
        world: int,
        sharded: bool,
        log: Callable[[str], None],
    ) -> None:
        self.lm, self.cache, self.dev, self.autocast = lm, cache, dev, autocast
        self.rank, self.world, self.sharded, self.log = rank, world, sharded, log
        self.points = {int(x) for x in v["points"]}
        self.dir = Path(v["dir"])
        self.ids = sorted(cache.val_where)

    def path(self, step: int) -> Path:
        return self.dir / f"step-{step:09d}.json"

    def at(self, step: int) -> None:
        if step not in self.points or self.path(step).is_file():
            return
        t = time.monotonic()
        tot, cnt = _val_sums(
            self.lm,
            self.cache,
            self.ids,
            self.dev,
            self.autocast,
            self.rank,
            self.world,
            self.sharded,
        )
        doc = {
            "step": step,
            "records": len(self.ids),
            "loss_tokens": cnt,
            "loss": tot / cnt if cnt else None,
            "seconds": round(time.monotonic() - t, 3),
        }
        if doc["loss"] is not None and not math.isfinite(doc["loss"]):
            raise EngineFailure(
                "nan_loss", f"걸음 {step} 의 검증 손실이 유한한 수가 아님({doc['loss']})"
            )
        if self.rank == 0:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / f"_tmp-{step:09d}.json"
            tmp.write_text(json.dumps(doc, allow_nan=False), encoding="utf-8")
            os.replace(tmp, self.path(step))
            self.log(
                f"sft: 검증 손실 — 걸음 {step} · 기록 {len(self.ids)} · {doc['loss']}({doc['seconds']}초)"
            )
        if self.sharded:
            import torch.distributed as dist  # noqa: PLC0415

            dist.barrier()


def _val_sums(
    lm: Any,
    cache: Any,
    ids: list[str],
    dev: Any,
    autocast: bool,
    rank: int,
    world: int,
    sharded: bool,
) -> tuple[float, int]:
    """검증 기록의 (응답 NLL 합, 손실 대상 토큰 수) — 학습 걸음과 같은 손실 함수(lossfn 감싼 모듈의 합 경로 — 융합 손실이면 그대로 · 같은 자료형 autocast)를
    기록마다 따로(위치 번호 0 부터) 순전파. 기울기 없음 · eval 모드(드롭아웃·난수 소비 없음 — 학습 바이트에 영향 없음). 분할이면 기록을 순위마다 나눠
    모든 순위가 같은 횟수 순전파(모자란 순위는 표지 없는 순전파) 뒤 모아 더함."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    mine = ids[rank::world]
    n_iter = -(-len(ids) // world) if ids else 0
    tot = torch.zeros((), dtype=torch.float64, device=dev)
    cnt = 0
    was = lm.training
    lm.eval()
    try:
        with torch.no_grad():
            for i in range(n_iter):
                real = i < len(mine)
                x, lab, pos, n = LF.packed_inputs([cache.get(mine[i] if real else ids[0])])
                if not real:
                    lab.fill_(LF.IGNORE)
                pd = None if pos is None else pos.to(dev)
                with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                    ls = lm(x.to(dev), labels=lab.to(dev), pos=pd)
                if real:
                    tot += ls.detach().double()
                    cnt += int(n)
    finally:
        lm.train(was)
    if sharded:
        import torch.distributed as dist  # noqa: PLC0415

        t = torch.stack([tot, torch.tensor(float(cnt), dtype=torch.float64, device=dev)])
        dist.all_reduce(t)
        return float(t[0]), int(t[1])
    return float(tot), cnt


def _ref_sums(
    lm: Any,
    cache: Any,
    ids: list[str],
    dev: Any,
    autocast: bool,
    rank: int,
    world: int,
    sharded: bool,
) -> tuple[float, int]:
    """기록마다 따로(이어 붙이지 않음) 모델 자신의 손실(transformers 순전파 + labels — lossfn 감싼 모듈의 ref 경로, 융합 손실·합 경로를 거치지 않음)의
    (손실 합, 손실 대상 토큰 수). 분할이면 기록을 순위마다 나눠 모든 순위가 같은 횟수 순전파(모자란 순위는 버리는 순전파) 뒤 모아 더함.
    eval 모드·기울기 없음(드롭아웃·난수 소비 없음 — 학습 결정성에 영향 없음)."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415

    mine = ids[rank::world]
    n_iter = -(-len(ids) // world) if ids else 0
    tot, cnt = 0.0, 0
    was = lm.training
    lm.eval()
    try:
        with torch.no_grad():
            for i in range(n_iter):
                real = i < len(mine)
                x, lab, pos, n = LF.packed_inputs([cache.get(mine[i] if real else ids[0])])
                pd = None if pos is None else pos.to(dev)
                with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                    loss = lm(x.to(dev), labels=lab.to(dev), pos=pd, ref=True)
                if real and n:
                    tot += float(loss.float()) * n
                    cnt += n
    finally:
        lm.train(was)
    if sharded:
        import torch.distributed as dist  # noqa: PLC0415

        t = torch.tensor([tot, float(cnt)], dtype=torch.float64, device=dev)
        dist.all_reduce(t)
        tot, cnt = float(t[0]), int(t[1])
    return tot, cnt


def _preflight_measures(
    spec: dict[str, Any],
    lm: Any,
    model: Any,
    cache: Any,
    sp: Any,
    dev: Any,
    autocast: bool,
    rank: int,
    world: int,
    sharded: bool,
    log: Callable[[str], None],
    eval_check: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """출발 전 점검의 init 가중치 측정(spec 칸이 있을 때만 — 학습 명령은 모두 없음): ② ref_first(걸음 1 기록의 모델 자신의 손실) ·
    ③ gap_records(분포 격차 고정 표본의 응답 손실) · ⑨ probe(망각 문항 채점 → forget.check_5b)."""
    out: dict[str, Any] = {}
    if spec.get("ref_first"):
        tot, cnt = _ref_sums(lm, cache, sp.step_records(1), dev, autocast, rank, world, sharded)
        out["ref_loss_first"] = tot / cnt if cnt else None
    if spec.get("gap_records"):
        t = time.monotonic()
        tot, cnt = _ref_sums(
            lm, cache, list(spec["gap_records"]), dev, autocast, rank, world, sharded
        )
        out["start_response_nll"] = {
            "records": len(spec["gap_records"]),
            "loss_tokens": cnt,
            "nll": tot / cnt if cnt else None,
            "seconds": round(time.monotonic() - t, 3),
        }
    pr = spec.get("probe")
    if pr:
        from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415
        from ._vendor.pmodel_train import probescore as PS  # noqa: PLC0415

        t = time.monotonic()
        plan = json.loads(Path(pr["rows"]).read_text(encoding="utf-8"))
        meta = json.loads(Path(pr["meta"]).read_text(encoding="utf-8"))
        lps = PS.score(
            lm,
            model,
            plan,
            pr["tokens"],
            [int(m[5]) for m in meta["lines"]],
            dev=dev,
            autocast=autocast,
            rank=rank,
            world=world,
            sharded=sharded,
            head_fp32=True,  # 학습 경로 채점(⑨ (ⅱ)) — 몸통 학습 자료형 · 머리 fp32
        )
        if spec.get("probe_rotate"):  # 시험 손잡이(점검 ⑨ 음성 대조 — 학습 경로 겹)
            lps = [v[1:] + v[:1] for v in lps]
        if eval_check is None:
            raise RuntimeError("점검 ⑨ 의 (ⅰ) 이 없음 — 엔진이 학습 모델을 세우기 전에 잼")
        out["probe_check"] = {
            **eval_check,
            "train_path": FG.check_5b_train(
                meta["lines"], lps, meta["ref"], meta["benches"], dtype=SCORE_DTYPE
            ),
        }
        out["probe_seconds"] = round(time.monotonic() - t, 3)
        if rank == 0:
            log(
                f"sft: 망각 문항 init 채점 — (ⅰ) 일치 {eval_check['agree_share']}·경보 평균 차 {eval_check['avg_diff_pp']}%p · "
                f"(ⅱ) {'통과' if FG.check_5b_train_pass(out['probe_check']['train_path']) else '어긋남'}"
            )
    return out


def main(argv: list[str] | None = None) -> int:
    """순위 프로세스 진입점(분할 학습 — train 이 띄움)."""
    spec_path = Path((argv if argv is not None else sys.argv[1:])[0])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    rank = int(os.environ.get("RANK", "0"))
    scratch = Path(spec["scratch"])
    from ._vendor.pmodel_train import fsdp as FS  # noqa: PLC0415

    try:
        _loop(
            spec,
            rank=rank,
            world=int(os.environ["WORLD_SIZE"]),
            dev_type=spec["device"],
            log=(lambda m: print(m, flush=True)) if rank == 0 else (lambda m: None),
        )
        return 0
    except BaseException as e:  # noqa: BLE001 — 순위마다 실패 이유를 파일로 남기고 비정상 종료(부모가 나머지를 정리)
        kind = e.kind if isinstance(e, EngineFailure) else None
        msg = e.message if isinstance(e, EngineFailure) else f"{type(e).__name__}: {e}"
        FS.write_error(scratch, rank, kind, msg, traceback.format_exc())
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
