# vendored from: packages/pmodel-train/src/pmodel_train/determinism.py
# sha256: 938f28aa55230153f36254f917d4f3a80c43f597cacbb3617447fd5f504a843b
# SPDX-License-Identifier: Apache-2.0
"""결정 조건·저장 보조 — 공용 학습 엔진 첫 사본(tr-1, docs/tools/sft.md §17).

원본 = tools/cpt/src/pmodel_cpt/engines/hf.py 의 도구 고유가 아닌 조각(결정 조건 ②~⑤ · 주의 구현 · 저장 권한 · 유한 가중치 · 저장될 텐서 이름·모양 ·
엔진 판)을 읽어 옮김. 결정 조건 ①(CUBLAS_WORKSPACE_CONFIG)은 도구의 `__main__` 이 torch import 전에 넣는다. torch 는 함수 안에서만 import 한다.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

ATTN_IMPLEMENTATION = "sdpa"
CUBLAS_WORKSPACE = ":4096:8"
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)


def determinism_setup(deterministic: bool, *, single_device: bool = True) -> dict[str, Any]:
    import torch  # noqa: PLC0415

    if deterministic:
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    flags = {
        "cublas_workspace": os.environ.get("CUBLAS_WORKSPACE_CONFIG") == CUBLAS_WORKSPACE,
        "deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled()),
        "cudnn_deterministic": bool(torch.backends.cudnn.deterministic),
        "cudnn_benchmark_off": not torch.backends.cudnn.benchmark,
        "single_device": single_device,
    }
    flags["ok"] = all(flags.values())
    return flags


def share_mode(d: Path) -> None:
    """save_pretrained 가 가중치를 600 으로 남김 — 다른 산출물 파일과 같은 권한(umask 기준)으로 맞춤(내용·정체성 영향 없음)."""
    mask = os.umask(0)
    os.umask(mask)
    for p in d.iterdir():
        if p.is_file():
            p.chmod(0o666 & ~mask)


def finite_problems(model_dir: Path, *, check: str) -> list[str]:
    """저장한 가중치에 NaN·inf 가 없음."""
    import torch  # noqa: PLC0415
    from safetensors.torch import load_file  # noqa: PLC0415

    bad = []
    for p in sorted(model_dir.glob("*.safetensors")):
        for name, t in load_file(str(p)).items():
            if not bool(torch.isfinite(t.float()).all()):
                bad.append(name)
    return [f"{check}: NaN·inf 가 든 가중치 {bad[:3]}"] if bad else []


def expected_shapes(model_dir: Path) -> dict[str, list[int]]:
    """config.json 으로 meta 장치에 모델을 세워 저장될 텐서 이름·모양(checkpoint.files_present 의 기준 — ckpt verify_hf 와 같은 기준, D2-0417)."""
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415

    cfg = transformers.AutoConfig.from_pretrained(str(model_dir))
    with torch.device("meta"):
        model = transformers.AutoModelForCausalLM.from_config(cfg)
    shapes = {n: list(p.shape) for n, p in model.named_parameters()}
    all_param_names = {n for n, _ in model.named_parameters(remove_duplicate=False)}
    for n, t in model.state_dict().items():
        if n not in all_param_names:
            shapes[n] = list(t.shape)
    return shapes


def versions() -> dict[str, str]:
    import importlib.metadata  # noqa: PLC0415

    return {d: importlib.metadata.version(d) for d in ENGINE_DISTS}
