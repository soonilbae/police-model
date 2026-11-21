# SPDX-License-Identifier: Apache-2.0
"""시험 전용 — 작은 무작위 Qwen3 모델을 만든다(train-hf 인터프리터). argv: <dst model 폴더> <seed> <vocab> <generation_config JSON | null>."""

import json
import os
import sys

import torch
import transformers


def main() -> None:
    dst, seed, vocab, gen = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), json.loads(sys.argv[4])
    torch.manual_seed(seed)
    cfg = transformers.Qwen3Config(
        vocab_size=vocab,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=1,
        head_dim=8,
        max_position_embeddings=1024,
        tie_word_embeddings=True,
        bos_token_id=151643,
        eos_token_id=151643,
        pad_token_id=None,
    )
    m = transformers.AutoModelForCausalLM.from_config(
        cfg, dtype=torch.float32, attn_implementation="sdpa"
    )
    m.to(torch.bfloat16)
    m.config.dtype = "bfloat16"
    m.save_pretrained(dst, safe_serialization=True)
    g = f"{dst}/generation_config.json"
    if os.path.exists(g):
        os.remove(g)
    if gen is not None:
        with open(g, "w", encoding="utf-8") as f:
            json.dump(gen, f)


if __name__ == "__main__":
    main()
