# SPDX-License-Identifier: Apache-2.0
"""시험 전용 — 점검 ④ 용 「로그잇이 뾰족한」 작은 무작위 Qwen3(train-hf 인터프리터). argv: <dst model 폴더> <seed> <머리(lm_head) 배율> <주의 o_proj 배율>.

tiny_model.py 와 같은 모양에 머리(lm_head — 묶지 않음)와 주의 o_proj 를 키운다(머리만 키우면 누설 상대 차 8e-5, 임베딩을 키우면 1.3e-5 — 시험자 실측. o_proj ×20 + 머리 ×30 이면 작은 모형 단독 측정 6.6e-3). 기본 작은 모형은 손실이 ln(어휘) 근처라(로그잇이 거의 같음) 기록 경계 누설이 손실에 거의 안 보인다
(누설 사본의 패킹 상대 차 2.6e-7 — 시험자 실측). 뾰족하게 만들면 누설이 문턱(2e-3)을 크게 넘는다.
"""

import json
import os
import sys

import torch
import transformers


def main() -> None:
    dst, seed, scale, oscale = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    torch.manual_seed(seed)
    cfg = transformers.Qwen3Config(
        vocab_size=151936,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=1,
        head_dim=8,
        max_position_embeddings=1024,
        tie_word_embeddings=False,
        bos_token_id=151643,
        eos_token_id=151643,
        pad_token_id=None,
    )
    m = transformers.AutoModelForCausalLM.from_config(
        cfg, dtype=torch.float32, attn_implementation="sdpa"
    )
    with torch.no_grad():
        m.lm_head.weight.mul_(scale)
        for layer in m.model.layers:  # 주의 출력이 잔차에서 차지하는 몫을 키움 — 경계 누설이 손실에 보이게
            layer.self_attn.o_proj.weight.mul_(oscale)
    m.to(torch.bfloat16)
    m.config.dtype = "bfloat16"
    m.save_pretrained(dst, safe_serialization=True)
    g = f"{dst}/generation_config.json"
    if os.path.exists(g):
        os.remove(g)
    json.dumps(None)


if __name__ == "__main__":
    main()
