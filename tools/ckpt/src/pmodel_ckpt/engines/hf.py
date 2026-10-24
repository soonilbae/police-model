# SPDX-License-Identifier: Apache-2.0
"""엔진 hf — transformers 로 무작위 초기화·저장·구조 대조(docs/tools/ckpt.md §3 ③).

torch·transformers·safetensors 는 **함수 안에서만** import 한다(공통 §A2 — 이 모듈을 import 해도 엔진이 불리지 않음).
무작위 초기화는 CPU 에서 `torch.manual_seed(init_seed)` 뒤 만든다(공통 §A6 — GPU 를 쓰지 않아 같은 시드 → 같은 바이트).
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

#: 등록 구조 이름 → (transformers config 클래스, 모델 클래스) 이름. 판 1 은 qwen3 하나.
ARCHS = {"qwen3": ("Qwen3Config", "Qwen3ForCausalLM")}
#: 주의(attention) 구현 — 결정 조건 실측(work/research/2026-10-23_vslice_env/probe_sdpa)과 같은 값. 도구 상수.
ATTN_IMPLEMENTATION = "sdpa"


def _classes(arch: str) -> tuple[Any, Any]:
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cfg_name, model_name = ARCHS[arch]
    return getattr(transformers, cfg_name), getattr(transformers, model_name)


def make_config(arch: str, dims: Any, *, vocab_size: int, eos_id: int | None) -> Any:
    """등록부 dims → transformers config. head_dim = hidden / heads(나눠떨어져야 함 — precheck 가 봄)."""
    cfg_cls, _ = _classes(arch)
    return cfg_cls(
        vocab_size=vocab_size,
        hidden_size=dims.hidden,
        intermediate_size=dims.intermediate,
        num_hidden_layers=dims.layers,
        num_attention_heads=dims.heads,
        num_key_value_heads=dims.kv_heads,
        head_dim=dims.hidden // dims.heads,
        max_position_embeddings=dims.max_seq,
        tie_word_embeddings=True,
        bos_token_id=None,
        pad_token_id=None,
        eos_token_id=eos_id,
    )


def build_random(arch: str, dims: Any, *, vocab_size: int, eos_id: int | None, seed: int) -> Any:
    """CPU·fp32 로 시드 무작위 초기화한 모델(bf16 변환은 save 에서)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    _, model_cls = _classes(arch)
    cfg = make_config(arch, dims, vocab_size=vocab_size, eos_id=eos_id)
    torch.manual_seed(seed)
    with torch.device("cpu"):
        model = model_cls._from_config(
            cfg, attn_implementation=ATTN_IMPLEMENTATION, dtype=torch.float32
        )
    model.eval()
    return model


def save_bf16(model: Any, model_dir: Path) -> None:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    model.to(torch.bfloat16)
    model.config.dtype = "bfloat16"
    model.save_pretrained(str(model_dir), safe_serialization=True)
    mask = os.umask(
        0
    )  # save_pretrained 가 가중치를 600 으로 남김 — 다른 파일과 같은 권한으로(내용·정체성 영향 없음)
    os.umask(mask)
    for f in Path(model_dir).iterdir():
        if f.is_file():
            f.chmod(0o666 & ~mask)


def counts(model: Any) -> dict[str, int]:
    """매개변수 수(묶인 임베딩은 한 번만)와 임베딩 매개변수 수."""
    total = sum(p.numel() for p in model.parameters())
    emb = model.get_input_embeddings().weight.numel()
    return {"params": int(total), "embedding": int(emb)}


def tensor_digest(state: dict[str, Any]) -> str:
    """이름 정렬 순서로 (이름 · dtype · 모양 · 바이트) 를 이은 sha256 — 가중치 동일성 대조용."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    h = hashlib.sha256()
    for name in sorted(state):
        t = state[name].detach().to("cpu").contiguous()
        h.update(f"{name}|{t.dtype}|{list(t.shape)}\n".encode())
        h.update(t.view(torch.uint8).numpy().tobytes() if t.numel() else b"")
    return h.hexdigest()


def saved_state(model_dir: Path) -> dict[str, Any]:
    from safetensors.torch import load_file  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    out: dict[str, Any] = {}
    for p in sorted(model_dir.glob("*.safetensors")):
        out.update(load_file(str(p)))
    return out


def model_state(model: Any) -> dict[str, Any]:
    """저장되는 이름 → 텐서(묶인 lm_head 는 빠짐 — save_pretrained 와 같은 규칙)."""
    return {n: p for n, p in model.named_parameters()}


def expected_shapes(model_dir: Path) -> dict[str, list[int]]:
    """config.json 으로 meta 장치에 모델을 세워 저장될 텐서 이름·모양(checkpoint.files_present 의 기준)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cfg = transformers.AutoConfig.from_pretrained(str(model_dir))
    with torch.device("meta"):
        model = transformers.AutoModelForCausalLM.from_config(cfg)
    return {n: list(p.shape) for n, p in model.named_parameters()}


def reinit_digest(arch: str, dims: Any, *, vocab_size: int, eos_id: int | None, seed: int) -> str:
    """같은 시드로 다시 만들어 bf16 으로 바꾼 가중치의 digest(ckpt.reinit_matches)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    m = build_random(arch, dims, vocab_size=vocab_size, eos_id=eos_id, seed=seed)
    m.to(torch.bfloat16)
    d = tensor_digest(model_state(m))
    del m
    return d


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
