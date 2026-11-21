# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, PLC0415 — 하위 프로세스 출력(JSON 한 줄)·torch 는 함수 안에서 import
"""분할 학습 시험의 하위 프로세스 — train-hf 인터프리터로 실행한다(시험 본체는 torch 없는 workspace 환경).

    python fsdp_driver.py '<JSON 인자>'      →  표준출력 마지막 줄에 결과 JSON

작은 가짜 모델(Qwen3 꼴, 수만 매개변수)을 만들어 같은 데이터로 학습한다. 모드:
  legacy — hf.train(num_gpus=1)  (한 장 경로 — device 기본 cuda, "cpu" 면 GPU 없이 같은 경로)
  doc_lens·fused(판 3 C2) — 문서 경계 마스킹(학습 열을 이 길이의 문서로 되풀이해 나눔)·융합 손실을 켬
  fsdp   — fsdp.train_sharded(num_gpus=world, device=cpu|cuda)
"""

from __future__ import annotations

import json
import sys
from array import array
from pathlib import Path


def make_init(d: Path, *, tie: bool, arch: str = "qwen3", seed: int = 0) -> None:
    import torch
    import transformers

    base = {
        "vocab_size": 128,
        "hidden_size": 32,
        "intermediate_size": 64,
        "num_hidden_layers": 2,
        "num_attention_heads": 4,
        "num_key_value_heads": 2,
        "head_dim": 8,
        "max_position_embeddings": 64,
        "tie_word_embeddings": tie,
    }
    if arch == "gemma4":  # 저장 버퍼(layer_scalar)·로짓 소프트캡·층별 임베딩이 있는 구조
        cfg = transformers.Gemma4TextConfig(
            **base,
            final_logit_softcapping=30.0,
            vocab_size_per_layer_input=128,
            hidden_size_per_layer_input=8,
        )
    elif (
        arch == "gemma4_wrap"
    ):  # 다중모달 래퍼(비전 타워가 있고 글자만 학습하면 타워는 안 쓰임 — v1 D-0561)
        text = {
            **base,
            "final_logit_softcapping": 30.0,
            "vocab_size_per_layer_input": 128,
            "hidden_size_per_layer_input": 8,
        }
        vision = {
            "hidden_size": 16,
            "intermediate_size": 32,
            "num_hidden_layers": 1,
            "num_attention_heads": 2,
            "num_key_value_heads": 2,
            "head_dim": 8,
        }
        cfg = transformers.Gemma4Config(text_config=text, vision_config=vision, audio_config=None)
    else:
        cfg = transformers.Qwen3Config(**base)
    torch.manual_seed(seed)
    m = transformers.AutoModelForCausalLM.from_config(cfg).to(
        torch.bfloat16
    )  # 실제 init 체크포인트처럼 bf16 저장
    m.save_pretrained(str(d), safe_serialization=True)


def main() -> None:
    a = json.loads(sys.argv[1])
    work = Path(a["work"])
    work.mkdir(parents=True, exist_ok=True)
    init = Path(a["init"])
    if not init.exists():
        make_init(init, tie=a.get("tie", True), arch=a.get("arch", "qwen3"))
    seq, mb, ga, steps = a["seq_len"], a["micro_batch"], a["grad_accum"], a["steps"]
    import random

    rng = random.Random(1234)
    # 배울 수 있는 열: 시퀀스마다 무작위 시작에서 +3 씩 세는 규칙(어휘 50 안에서 돎) — 손실이 눈에 띄게 내려가야 곡선 비교가 의미 있음
    stream = array("i")
    for _ in range(steps * mb * ga):
        st = rng.randrange(50)
        stream.extend((st + 3 * t) % 50 for t in range(seq))
    stream.extend([1] * 7)  # 모자란 꼬리
    if a.get(
        "bad_token_rank1"
    ):  # 실패 주입: 두 번째 순위 몫에 어휘 밖 토큰 → 그 순위만 죽고 나머지는 집합 연산에서 기다림
        stream[(mb * ga // 2) * seq + 3] = 9999
    kw = {
        "init_model_dir": init,
        "stream": stream,
        "seq_len": seq,
        "micro_batch": mb,
        "grad_accum": ga,
        "steps_total": steps,
        "steps_run": steps,
        "lr_peak": 2e-3,
        "warmup_steps": 2,
        "seed": 0,
        "dtype": a["dtype"],
        "deterministic": bool(a.get("det", False)),
        "out_model_dir": work / "model",
    }
    if a.get(
        "doc_lens"
    ):  # 판 3 C2 — 문서 경계 마스킹: 학습 열을 이 길이들의 문서로 나눔(되풀이) → 문서 머리 위치
        heads, acc, i = array("q"), 0, 0
        while acc < len(stream):
            heads.append(acc)
            acc += a["doc_lens"][i % len(a["doc_lens"])]
            i += 1
        kw["doc_starts"] = heads
    if a.get("fused"):
        kw["fused_loss"] = True
    if a["mode"] == "legacy":
        from pmodel_cpt.engines import hf

        res = hf.train(
            **kw, activation_checkpointing=a.get("ac", False), device=a.get("device", "cuda")
        )
    else:
        from pmodel_cpt.engines import fsdp

        res = fsdp.train_sharded(
            **kw,
            num_gpus=a["world"],
            activation_checkpointing=a.get("ac", False),
            scratch_dir=work / "scratch",
            device=a["device"],
        )
    print(json.dumps({"res": res, "files": sorted(p.name for p in (work / "model").iterdir())}))


if __name__ == "__main__":
    main()
