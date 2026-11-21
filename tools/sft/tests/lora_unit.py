# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812, I001 — 결과를 표준 출력 JSON 으로(시험이 읽음) · 모듈 별칭
"""시험 전용(train-hf 인터프리터) — sft 엔진의 LoRA 달기(engine.lora_attach — 공용 엔진 사본 lora) 단위 성질을 JSON 으로 냄. argv: <tiny model 폴더>.

① B = 0 이면 어댑터를 단 모델의 로짓 = 같은 동결 자료형(bf16) 기반 모델의 로짓(바이트) · ② 전역 난수를 쓰지 않음 · ③ 역전파 뒤 기울기는 lora_A·lora_B 뿐 ·
④ B 를 무작위로 채운 뒤 병합 가중치(merged_state_dict) 모델의 손실 = 어댑터 단 모델의 손실(fp32 — 상대 차) · ⑤ 배율 빠진 병합은 다름(음성 대조).
"""

import copy
import json
import sys

import torch
import transformers

from pmodel_sft import engine as E
from pmodel_sft._vendor.pmodel_train import lora as LR


def main() -> None:
    src = sys.argv[1]
    torch.manual_seed(0)
    base = transformers.AutoModelForCausalLM.from_pretrained(
        src, dtype=torch.float32, attn_implementation="sdpa"
    )
    x = torch.randint(0, 1000, (1, 24))
    spec = {"r": 4, "alpha": 8.0, "targets": "all_linear", "dropout": 0.0}
    m = copy.deepcopy(base)
    st0 = torch.get_rng_state()
    ls = E.lora_attach(m, {"spec": spec, "seed": 7})
    rng_same = bool(torch.equal(st0, torch.get_rng_state()))
    ref = copy.deepcopy(base)
    with torch.no_grad():
        for p in ref.parameters():
            p.data = p.data.to(torch.bfloat16)
    with torch.no_grad(), torch.autocast("cpu", dtype=torch.bfloat16):
        a = m(x).logits
        b = ref(x).logits
    same_logits = bool(torch.equal(a, b))
    # 기울기
    m.train()
    with torch.autocast("cpu", dtype=torch.bfloat16):
        loss = m(x, labels=x).loss
    loss.backward()
    with_grad = sorted(n for n, p in m.named_parameters() if p.grad is not None)
    only_lora = bool(with_grad) and all(LR.is_lora_key(n) for n in with_grad)
    frozen_dtypes = sorted({str(p.dtype) for p in m.parameters() if not p.requires_grad})
    lora_dtypes = sorted({str(p.dtype) for p in m.parameters() if p.requires_grad})
    # 병합 동일성(fp32 — 동결도 fp32 로 둔 사본)
    m2 = copy.deepcopy(base)
    LR.attach(m2, ls, 7)
    g = torch.Generator().manual_seed(3)
    with torch.no_grad():
        for n, p in m2.named_parameters():
            if n.endswith(LR.B_SUFFIX):
                p.copy_(torch.randn(p.shape, generator=g) * 0.05)
    m2.eval()
    with torch.no_grad():
        la = float(m2(x, labels=x).loss)

    def merged_loss(sp):
        sd = LR.merged_state_dict(m2.state_dict(), sp)
        mm = copy.deepcopy(base)
        mm.load_state_dict({k: v.float() for k, v in sd.items()}, strict=True)
        mm.eval()
        with torch.no_grad():
            return float(mm(x, labels=x).loss)

    lb = merged_loss(ls)
    lc = merged_loss(LR.LoraSpec(r=ls.r, alpha=float(ls.r), targets=ls.targets, dropout=0.0))
    print(
        json.dumps(
            {
                "same_logits": same_logits,
                "rng_untouched": rng_same,
                "only_lora_grads": only_lora,
                "n_grads": len(with_grad),
                "frozen_dtypes": frozen_dtypes,
                "lora_dtypes": lora_dtypes,
                "trainable": sum(p.numel() for p in E.trainable(m)),
                "merge_rel": abs(lb - la) / abs(la),
                "no_scale_rel": abs(lc - la) / abs(la),
            }
        )
    )


if __name__ == "__main__":
    main()
