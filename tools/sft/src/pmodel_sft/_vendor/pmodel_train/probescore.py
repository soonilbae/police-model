# vendored from: packages/pmodel-train/src/pmodel_train/probescore.py
# sha256: 28d28f92a0f8a40fece2f0c7a6098f322e8e442ebc4449e8853fc889a71b82be
# SPDX-License-Identifier: Apache-2.0
"""망각 문항 순전파 채점 — 공용 학습 엔진 사본(tr-2, docs/tools/sft.md §11 ⑨·§8.1 ③·§17). 원본 = tools/cpt/src/pmodel_cpt/engines/watch.py 의
`Watcher._score`(cpt.md §15.8 — 구현 회차 C5)를 읽어 함수 하나로 옮김(판정·경보·결과 파일은 도구 몫이라 옮기지 않음).

채점 = eval 의 보기 문자 우도와 같은 계산: 묶음 계획(forget.build_batches — 도구 프로세스가 미리 짜서 파일로 넘김)의 순전파 줄을 오른쪽 채움으로
돌려 프롬프트 줄은 마지막 위치 분포에서 보기 토큰 값을, 전체 줄은 이어쓰기 토큰 로그 확률 합을 읽는다(eval engines/hf.HFScorer.logprobs 와 같은 순서).
torch 는 함수 안에서만 import 한다.

두 갈래(tr-8 — cpt.md §15.38 점검 ⑤b 두 겹):
- `score` = **학습 경로 채점**(경보 기준점 · 지점 · ⑤b (ⅱ)): 학습과 같은 뿌리 모듈·같은 몸통 자료형(한 장 = autocast bf16, 분할 = FSDP 혼합 정밀)으로,
  **캐시를 끈** 호출(lossfn._forward_kw). `head_fp32` 면 머리만 fp32 — 머리(lm_head) 입력(= 마지막 정규화 뒤 숨은 상태, 로짓을 남길 자리만)을 앞 훅으로
  받아 fp32 로 올리고, 머리 가중치를 그 순간 fp32 온전한 텐서로 모아(분할이면 DTensor.full_tensor — 모든 순위가 함께) 로짓 · 소프트캡을 fp32 로 셈.
  정책(FSDP 모듈별 정밀)이 아니라 채점 안의 명시 계산이다(Gemma 는 머리가 입력 임베딩과 묶여 머리만 다른 정밀로 둘 수 없음). eval 모드 · 기울기 없음이라
  학습 상태 불변. 분할이면 배치를 순위마다 나눠 돌리고(모든 순위가 같은 횟수 — 모자란 순위는 버리는 순전파) 결과를 모음.
- `score_eval_form` = **eval 동형 채점**(⑤b (ⅰ)): init 을 eval 과 같은 꼴(fp32 가중치 · autocast 없음 · sdpa · 결정 조건 · TF32 끔)로 **따로** 올려 채점하고
  내려놓음 — 학습 모델을 세우기 전에 부름(분할 학습 모델의 혼합 정밀 정책을 건드리지 않음). 분할이면 묶음(chunk_lines)을 통째로 순위마다 나눔
  (묶음 안 배치 구성이 eval 과 같아야 비트가 같으므로 묶음을 쪼개지 않음). 순전파에 집합 연산이 없어 순위마다 자기 몫만 돌고 끝에 모음.
"""

from __future__ import annotations

import time
from typing import Any

from .forget import lps_of_requests

#: eval 채점 꼴(probe.json.batch.dtype) → torch 자료형 이름 · 주의 구현(eval engines/hf.ATTN_IMPLEMENTATION 과 같음 — 시험이 대조)
EVAL_TORCH_DTYPE = {"float32": "float32"}
EVAL_ATTN_IMPLEMENTATION = "sdpa"


def _head_parts(model: Any) -> tuple[Any, Any, Any, float | None]:
    """(머리 모듈, fp32 머리 가중치, fp32 치우침 | None, 소프트캡 | None). 분할(FSDP2)이면 매개변수가 DTensor — full_tensor 로 모음(모든 순위가 함께 불러야 함)."""
    from .lossfn import softcap_of  # noqa: PLC0415

    head = model.get_output_embeddings()
    if head is None or getattr(head, "weight", None) is None:
        raise RuntimeError("머리 fp32 채점: 모델의 출력 임베딩(lm_head)을 찾지 못함")

    def full(t: Any) -> Any:
        t = t.detach()
        if hasattr(t, "full_tensor"):  # DTensor(분할 매개변수)
            t = t.full_tensor()
        return t.float()

    bias = getattr(head, "bias", None)
    return head, full(head.weight), (None if bias is None else full(bias)), softcap_of(model)


def _batches_scores(
    root: Any,
    model: Any,
    plan: dict[str, Any],
    toks: Any,
    mine: list[list[int]],
    n_iter: int,
    *,
    dev: Any,
    autocast: bool,
    head_fp32: bool,
) -> dict[int, float]:
    """배치 목록 mine 을 차례로 돌려 요청 번호 → 로그 확률. n_iter > len(mine) 이면 모자란 만큼 버리는 순전파(분할 학습 모델의 집합 연산 맞춤)."""
    import inspect  # noqa: PLC0415

    import torch  # noqa: PLC0415

    from .lossfn import _forward_kw  # noqa: PLC0415

    rows, batches = plan["rows"], plan["batches"]
    wrapped = root is not model
    keep_logits = "logits_to_keep" in inspect.signature(model.forward).parameters
    out: dict[int, float] = {}
    head_w = head_b = cap = None
    grab: dict[str, Any] = {}
    hook = None
    if head_fp32:
        head, head_w, head_b, cap = _head_parts(model)
        hook = head.register_forward_pre_hook(lambda _m, a: grab.__setitem__("h", a[0]))
    was = root.training
    root.eval()
    try:
        with torch.no_grad():
            for i in range(n_iter):
                real = i < len(mine)
                bt = mine[i] if real else (mine[0] if mine else batches[0])
                chunk = [rows[r] for r in bt]
                width = max(int(r[1]) for r in chunk)
                x = torch.zeros((len(chunk), width), dtype=torch.long)
                for j, r in enumerate(chunk):
                    off, ln = int(r[0]), int(r[1])
                    x[j, :ln] = toks[off : off + ln].to(torch.long)
                start = min(int(r[2]) - 1 for r in chunk) if keep_logits else 0
                keep = torch.arange(start, width, device=dev) if keep_logits else None
                with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                    if wrapped:
                        logits = root(x.to(dev), keep=keep, logits=True)
                    else:
                        kw = _forward_kw(x.to(dev), None)
                        if keep is not None:
                            kw["logits_to_keep"] = keep
                        logits = root(**kw).logits
                if not real:
                    grab.clear()
                    continue
                if head_fp32:
                    # 머리 입력(로짓을 남길 자리만 — 모델이 logits_to_keep 으로 자른 뒤) → fp32 로짓 · 소프트캡(모델 머리와 같은 순서)
                    h = grab.pop("h")
                    with torch.autocast(dev.type, enabled=False):
                        logits = torch.nn.functional.linear(h.float(), head_w, head_b)
                        if cap is not None:
                            logits = logits / cap
                            logits = torch.tanh(logits)
                            logits = logits * cap
                logits = logits.float()
                pr = [(j, r) for j, r in enumerate(chunk) if r[3] is not None]
                if pr:
                    ri = torch.tensor([j for j, _ in pr], device=dev)
                    last = torch.tensor([int(r[1]) - 1 - start for _, r in pr], device=dev)
                    lp = torch.log_softmax(logits[ri, last], dim=-1)
                    pick = [(k, t) for k, (_, r) in enumerate(pr) for t in r[3]]
                    vals = lp[
                        torch.tensor([k for k, _ in pick], device=dev),
                        torch.tensor([t for _, t in pick], device=dev),
                    ].tolist()
                    n = 0
                    for _k, (_, r) in enumerate(pr):
                        for q in r[4]:
                            out[int(q)] = float(vals[n])
                            n += 1
                for j, r in enumerate(chunk):
                    if r[3] is not None:
                        continue
                    pl, ln = int(r[2]), int(r[1])
                    c = x[j, pl:ln].to(dev)
                    pos = torch.arange(pl - 1 - start, ln - 1 - start, device=dev)
                    rr = torch.log_softmax(logits[j, pos], dim=-1)
                    out[int(r[4][0])] = float(rr.gather(-1, c[:, None]).sum())
    finally:
        root.train(was)
        if hook is not None:
            hook.remove()
        del head_w, head_b
    return out


def _gather(out: dict[int, float], world: int) -> dict[int, float]:
    import torch.distributed as dist  # noqa: PLC0415

    got: list[Any] = [None] * world
    dist.all_gather_object(got, out)
    for g in got:
        out.update(g)
    return out


def score(
    root: Any,
    model: Any,
    plan: dict[str, Any],
    tokens_path: str,
    n_opts: list[int],
    *,
    dev: Any,
    autocast: bool,
    rank: int = 0,
    world: int = 1,
    sharded: bool = False,
    head_fp32: bool = False,
) -> list[list[float]]:
    """학습 경로 채점 — 모든 순위가 부름. plan = build_batches 의 rows·batches·req_line·req_opt + n_tokens · tokens_path = 이은 토큰 int32 파일 ·
    n_opts = 줄마다 보기 수. root = 학습 뿌리(make_lm 의 감싼 모듈이면 logits=True 경로). head_fp32 = 머리만 fp32(⑤b (ⅱ) · 경보 — cpt.md §15.38 ④-2).
    반환 = 줄마다 보기 로그 확률(모든 순위에 같은 값)."""
    import torch  # noqa: PLC0415

    batches = plan["batches"]
    toks = torch.from_file(tokens_path, shared=False, size=int(plan["n_tokens"]), dtype=torch.int32)
    mine = batches[rank::world]
    n_iter = -(-len(batches) // world)
    out = _batches_scores(
        root, model, plan, toks, mine, n_iter, dev=dev, autocast=autocast, head_fp32=head_fp32
    )
    if sharded:
        out = _gather(out, world)
    vals = [out[q] for q in range(len(plan["req_line"]))]
    return lps_of_requests(len(n_opts), plan["req_line"], plan["req_opt"], vals, n_opts)


def chunk_batches(plan: dict[str, Any], rank: int, world: int) -> list[list[int]]:
    """⑤b (ⅰ) 의 순위 몫 — 묶음 번호 c 가 c % world == rank 인 묶음의 배치 전부(묶음을 쪼개지 않음 · 배치 순서 그대로)."""
    bc = plan.get("batch_chunk")
    if bc is None or len(bc) != len(plan["batches"]):
        raise RuntimeError("묶음 계획에 batch_chunk 가 없음(forget.build_batches tr-8 이전 판)")
    return [b for b, c in zip(plan["batches"], bc, strict=True) if int(c) % world == rank]


def score_eval_form(
    model_dir: str,
    plan: dict[str, Any],
    tokens_path: str,
    n_opts: list[int],
    *,
    dtype: str,
    dev: Any,
    rank: int = 0,
    world: int = 1,
    sharded: bool = False,
) -> tuple[list[list[float]], dict[str, Any]]:
    """eval 동형 채점(⑤b (ⅰ) — cpt.md §15.38 ④-1): init(model_dir)을 eval engines/hf.HFScorer 와 같은 꼴(dtype 가중치 · autocast 없음 · sdpa ·
    결정 조건 켬 · TF32 끔)로 따로 올려 이 순위 몫의 묶음을 채점하고 내려놓음. 결정 조건 · TF32 설정 · 난수 상태(torch · 파이썬)는 끝나면 되돌림(학습 쪽을 바꾸지 않음).
    반환 = (줄마다 보기 로그 확률 — 모든 순위에 같은 값, 정보 {dtype, attn, seconds, chunks, batches})."""
    import gc  # noqa: PLC0415
    import os  # noqa: PLC0415
    import random  # noqa: PLC0415

    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    if dtype not in EVAL_TORCH_DTYPE:
        raise RuntimeError(
            f"eval 채점 자료형 {dtype!r} 은 이 엔진이 모름({list(EVAL_TORCH_DTYPE)})"
        )
    t0 = time.monotonic()
    saved = {
        "det": torch.are_deterministic_algorithms_enabled(),
        "warn": torch.is_deterministic_algorithms_warn_only_enabled(),
        "cudnn_det": torch.backends.cudnn.deterministic,
        "cudnn_bench": torch.backends.cudnn.benchmark,
        "tf32": torch.backends.cuda.matmul.allow_tf32,
        "prec": torch.get_float32_matmul_precision(),
    }
    model = None
    py_rng = random.getstate()
    rng = torch.random.fork_rng(devices=[dev] if dev.type == "cuda" else [])
    rng.__enter__()  # 난수 상태를 되돌림 — 이 갈래가 학습 쪽 난수 흐름(가중치 초기화 · 드롭아웃)을 바꾸지 않게
    try:
        # eval 결정 조건(engines/hf.determinism_setup) — 작업 공간 환경 변수가 없으면(결정 조건 끔 음성 대조) 경고만
        torch.use_deterministic_algorithms(
            True, warn_only=not os.environ.get("CUBLAS_WORKSPACE_CONFIG")
        )
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.set_float32_matmul_precision("highest")
        model = transformers.AutoModelForCausalLM.from_pretrained(
            str(model_dir),
            dtype=getattr(torch, EVAL_TORCH_DTYPE[dtype]),
            attn_implementation=EVAL_ATTN_IMPLEMENTATION,
        ).to(dev)
        model.eval()
        toks = torch.from_file(
            tokens_path, shared=False, size=int(plan["n_tokens"]), dtype=torch.int32
        )
        mine = chunk_batches(plan, rank, world)
        out = _batches_scores(
            model, model, plan, toks, mine, len(mine), dev=dev, autocast=False, head_fp32=False
        )
    finally:
        del model
        gc.collect()
        if dev.type == "cuda":
            torch.cuda.empty_cache()
        torch.use_deterministic_algorithms(saved["det"], warn_only=saved["warn"])
        torch.backends.cudnn.deterministic = saved["cudnn_det"]
        torch.backends.cudnn.benchmark = saved["cudnn_bench"]
        torch.backends.cuda.matmul.allow_tf32 = saved["tf32"]
        torch.set_float32_matmul_precision(saved["prec"])
        rng.__exit__(None, None, None)
        random.setstate(py_rng)
    if sharded:
        out = _gather(out, world)
    vals = [out[q] for q in range(len(plan["req_line"]))]
    lps = lps_of_requests(len(n_opts), plan["req_line"], plan["req_opt"], vals, n_opts)
    bc = plan.get("batch_chunk") or []
    info = {
        "dtype": dtype,
        "attn": EVAL_ATTN_IMPLEMENTATION,
        "seconds": round(time.monotonic() - t0, 3),
        "chunks": len(set(bc)),
        "chunks_per_rank": [len({c for c in bc if int(c) % world == r}) for r in range(world)],
        "batches": len(plan["batches"]),
    }
    return lps, info
