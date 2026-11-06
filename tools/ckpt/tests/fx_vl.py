# SPDX-License-Identifier: Apache-2.0
"""시험용 가짜 「이미지-텍스트」 구조(torch·transformers 가 있는 환경에서만 import) — 텍스트 텐서는 `model.language_model.*` 접두,
시각 텐서는 `model.visual.*` 로 따로 있는 합성 체크포인트와 그 어댑터(rename·drop). 원천 발췌 없음, 시험용 작은 크기.

`register()` — 어댑터 표와 엔진의 클래스 이름 표에 가짜 구조를 꽂는다(시험 하위 프로세스가 도구를 부르기 전에 한 번).
`TinyVLLeaky` — 떼어 낸 시각 층을 순전파에 섞는 대역(CK-12 음성 대조: ③-a 가 잡아야 함).
"""

# ruff: noqa: PLC0415 — register() 는 시험 하위 프로세스가 도구를 부르기 전에 한 번 부르는 함수라 안에서 import
from __future__ import annotations

import dataclasses
from typing import Any

import torch
from torch import nn
from transformers import PretrainedConfig, PreTrainedModel, Qwen3Config, Qwen3Model
from transformers.modeling_outputs import CausalLMOutput

ARCH = "tinyvl"
ARCH_LEAKY = "tinyvl-leaky"
ARCH_NO_RENAME = "tinyvl-norename"


class TinyVLConfig(PretrainedConfig):
    model_type = "tiny_vl"
    sub_configs = {"text_config": Qwen3Config}

    def __init__(self, text_config: Any = None, vision_dim: int = 8, **kw: Any) -> None:
        if isinstance(text_config, dict):
            text_config = Qwen3Config(**text_config)
        self.text_config = text_config if text_config is not None else Qwen3Config()
        self.vision_dim = vision_dim
        super().__init__(**kw)


class TinyVLModel(PreTrainedModel):
    config_class = TinyVLConfig

    def __init__(self, config: TinyVLConfig) -> None:
        super().__init__(config)
        self.language_model = Qwen3Model(config.text_config)
        self.visual = nn.Linear(config.vision_dim, config.text_config.hidden_size)
        self.post_init()


class TinyVLForConditionalGeneration(PreTrainedModel):
    config_class = TinyVLConfig
    base_model_prefix = "model"

    def __init__(self, config: TinyVLConfig) -> None:
        super().__init__(config)
        self.model = TinyVLModel(config)
        self.lm_head = nn.Linear(
            config.text_config.hidden_size, config.text_config.vocab_size, bias=False
        )
        self.post_init()

    def get_input_embeddings(self) -> nn.Module:
        return self.model.language_model.embed_tokens

    def forward(self, input_ids: torch.Tensor, **_: Any) -> CausalLMOutput:
        h = self.model.language_model(input_ids=input_ids).last_hidden_state
        return CausalLMOutput(logits=self.lm_head(h))


class TinyVLLeaky(TinyVLForConditionalGeneration):
    """시각 층의 출력을 은닉 상태에 섞는 대역 — 텍스트 몸통만 꺼내면 같은 답이 나오지 않는다."""

    def forward(self, input_ids: torch.Tensor, **_: Any) -> CausalLMOutput:
        h = self.model.language_model(input_ids=input_ids).last_hidden_state
        bias = 20 * self.model.visual(torch.ones(1, 1, self.config.vision_dim))  # 눈에 띄게 큰 섞임(작으면 허용 오차 근처라 시험이 약해짐)
        return CausalLMOutput(logits=self.lm_head(h + bias))


def register() -> None:
    from pmodel_ckpt import adapters
    from pmodel_ckpt.engines import classes

    classes.CLASS_REGISTRY.update(
        {
            "TinyVLForConditionalGeneration": TinyVLForConditionalGeneration,
            "TinyVLLeaky": TinyVLLeaky,
            "TinyVLTextOnly": __import__("transformers").Qwen3ForCausalLM,
        }
    )
    import transformers

    transformers.AutoConfig.register("tiny_vl", TinyVLConfig, exist_ok=True)
    base = adapters.Adapter(
        name=ARCH,
        model_types=("tiny_vl",),
        text_config_key="text_config",
        text_class="TinyVLTextOnly",
        reference_class="TinyVLForConditionalGeneration",
        rename=(("model.language_model.", "model."),),
        drop=(r"model\.visual\.",),
    )
    adapters.ADAPTERS[ARCH] = base
    # 음성 대조 대역들
    adapters.ADAPTERS[ARCH_NO_RENAME] = dataclasses.replace(base, name=ARCH_NO_RENAME, rename=())
    adapters.ADAPTERS[ARCH_LEAKY] = dataclasses.replace(
        base, name=ARCH_LEAKY, reference_class="TinyVLLeaky"
    )
