# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 결과를 표준 출력 JSON 한 줄로 냄
"""hf 우도 훅(adapter.attach_hooks) = 공용 엔진 pmodel_train.lora 의 순전파 훅과 같은 셈인지(eval.md §42.3) — torch 가 있는 이미지 인터프리터로 CPU 에서.

python adapter_hook_script.py <임시 폴더>  → 표준 출력 JSON {same, half_differs, renamed_hooked, names}. PYTHONPATH = eval src + pmodel-train src.
작은 모델의 대상 선형에 공용 엔진 attach 로 A·B 를 달아 값을 채우고, 같은 A·B 를 PEFT 꼴 파일(bf16)로 저장해 eval 훅을 기반 사본에 달아 출력을 견줌.
음성 대조: 배율 0.5 로 단 eval 훅은 공용 엔진(배율 1)과 달라야 함 · 열쇠 이름이 모델과 안 맞으면 훅이 하나도 안 달림(engine_adapter_partial 재료).
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import torch
from pmodel_eval import adapter as AD  # noqa: N812
from pmodel_train import lora
from safetensors.torch import save_file


class _Tiny(torch.nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.model = torch.nn.Module()
        layer = torch.nn.Module()
        layer.self_attn = torch.nn.Module()
        layer.self_attn.q_proj = torch.nn.Linear(8, 8, bias=False)
        layer.mlp = torch.nn.Module()
        layer.mlp.up_proj = torch.nn.Linear(8, 16, bias=False)
        self.model.layers = torch.nn.ModuleList([layer])

    def forward(self, x):
        lay = self.model.layers[0]
        return lay.mlp.up_proj(lay.self_attn.q_proj(x))


def setup(d: Path, *, rename: bool = False):
    torch.manual_seed(0)
    base = _Tiny()
    ref = copy.deepcopy(base)
    names = lora.attach(
        ref, lora.LoraSpec(r=4, alpha=8.0, targets="all_linear", dropout=0.0), seed=1
    )
    with torch.no_grad():
        for n in names:
            m = ref.get_submodule(n)
            m.lora_B.weight.normal_()
            for w in (m.lora_A.weight, m.lora_B.weight):  # 파일 값(bf16 반올림)과 맞춤
                w.copy_(w.to(torch.bfloat16).float())
    sd = {
        lora.PEFT_PREFIX + k: v.detach().to(torch.bfloat16).contiguous()
        for k, v in lora.lora_state(ref).items()
    }
    if rename:
        sd = {k.replace("model.layers.", "model.language_model.layers."): v for k, v in sd.items()}
    d.mkdir(parents=True)
    save_file(sd, str(d / AD.ADAPTER_WEIGHTS))
    (d / AD.ADAPTER_CONFIG).write_text(json.dumps({"r": 4, "lora_alpha": 8.0}))
    return base, ref, names


def main() -> int:
    tmp = Path(sys.argv[1])
    x = torch.randn(3, 8)
    base, ref, names = setup(tmp / "a")
    half = copy.deepcopy(base)
    got = AD.attach_hooks(base, tmp / "a", 1.0)
    AD.attach_hooks(half, tmp / "a", 0.5)
    b2, _r2, _n2 = setup(tmp / "b", rename=True)
    renamed = AD.attach_hooks(b2, tmp / "b", 1.0)
    with torch.no_grad():
        same = bool(torch.allclose(base(x), ref(x), atol=1e-6, rtol=1e-6))
        half_differs = not bool(torch.allclose(half(x), ref(x), atol=1e-4))
    print(json.dumps({"same": same, "half_differs": half_differs, "renamed_hooked": len(renamed),
                      "names": sorted(got) == sorted(names)}))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
