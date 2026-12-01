# SPDX-License-Identifier: Apache-2.0
"""G 시험용 작은 통합 글자 모델과 패킹 대조. CPU에서만 실행한다."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import torch
from transformers import Gemma4UnifiedForCausalLM, Gemma4UnifiedTextConfig

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/sft/src"))
from pmodel_sft import data, engine  # noqa: E402
from pmodel_sft._vendor.pmodel_train import lossfn as lf  # noqa: E402

torch.manual_seed(11)
dst = Path(sys.argv[1])
cfg = Gemma4UnifiedTextConfig(
    vocab_size=262144,
    hidden_size=16,
    intermediate_size=32,
    num_hidden_layers=6,
    num_attention_heads=2,
    num_key_value_heads=1,
    num_global_key_value_heads=1,
    head_dim=8,
    global_head_dim=8,
    attention_k_eq_v=True,
    sliding_window=4,
    layer_types=["sliding_attention", "sliding_attention", "full_attention"] * 2,
    final_logit_softcapping=30.0,
    bos_token_id=2,
    eos_token_id=1,
    pad_token_id=0,
)
model = Gemma4UnifiedForCausalLM(cfg).eval().float()
model.to(torch.bfloat16).save_pretrained(dst)
# 작은 어휘 사본에서 머리 배율을 키워 소프트캡 누락을 검출할 수 있게 한다.
cfg.vocab_size = 128
model = Gemma4UnifiedForCausalLM(cfg).eval().float()
with torch.no_grad():
    model.get_output_embeddings().weight.mul_(30)
rows = [
    ([2, 4, 8, 9, 11, 13], [0, 0, 1, 1, 1, 1]),
    ([2, 6, 7, 8, 10, 12, 14], [0, 1, 0, 1, 1, 1, 1]),
]
lm = lf.make_lm(model, fused=True, softcap=30.0)
dev = torch.device("cpu")


def packed(records, **kwargs):
    return lf.pack_selfcheck(lm, records, dev, autocast=False, **kwargs)


def step(cap):
    x, lab, pos, _ = lf.packed_inputs(rows)
    model.zero_grad()
    loss = lf.loss_sum(model, x, lab, pos, fused=True, softcap=cap)
    loss.backward()
    return loss.item()


reference = 0
for row in rows:
    x, lab, _, n = lf.packed_inputs([row])
    reference += model(x, labels=lab, use_cache=False).loss.item() * n
out = dict(
    clean=packed(rows),
    leaked=packed(rows, restart_positions=False),
    single=packed(rows[:1]),
    reference=reference,
    loss=step(30.0),
    uncapped=step(None),
)
original = lf._forward_kw


def cache_default(x, pos):
    kw = original(x, pos)
    kw.pop("use_cache")
    return kw


with patch.object(lf, "_forward_kw", cache_default):
    out["cache"] = packed(rows)
small = dst.parent / "small"
model.save_pretrained(small)
cache = dst.parent / "cache"
writer = data._TokWriter(cache)
for i, (ids, mask) in enumerate(rows):
    writer.add(str(i), ids, mask, sum(mask[1:]))
writer.finish(None)
spec = dict(
    device="cpu",
    init_model_dir=str(small),
    tok_dir=str(cache),
    seed=11,
    deterministic=True,
    activation_checkpointing=False,
    epochs=1,
    per_step=2,
    fused_loss=True,
    seq_len=32,
    restart_positions=True,
    steps_total=1,
    steps_run=1,
    lrs=[1e-4],
)


def train_step():
    # CPU에서만 자동 혼합 정밀을 꺼서 계약의 fp32 상대 오차를 잰다.
    with patch.object(torch, "autocast", lambda *a, **kw: nullcontext()):
        (row,) = engine.train(spec, num_gpus=1, log=lambda message: None)["trace"]
    return row["loss"] * row["loss_tokens"]


out["train_loss"] = train_step()
with patch.object(lf, "softcap_of", lambda model: None):
    out["train_uncapped"] = train_step()
print(json.dumps(out))  # noqa: T201 — 상위 시험에 수치 전달
