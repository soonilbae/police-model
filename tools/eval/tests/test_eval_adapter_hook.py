# SPDX-License-Identifier: Apache-2.0
"""hf 우도 훅 = 공용 엔진 LoRA 훅(eval.md §42.3) — torch 가 있는 이미지 인터프리터(envs/train-hf)로 adapter_hook_script.py 를 CPU 에서 돌림.
인터프리터가 없으면 건너뜀(test_hf_batching 과 같은 꼴 — PMODEL_TRAIN_HF_PYTHON 으로 지정 가능)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).with_name("adapter_hook_script.py")
CONFIG_SCRIPT = Path(__file__).with_name("adapter_config_script.py")


def _py() -> Path | None:
    env = os.environ.get("PMODEL_TRAIN_HF_PYTHON")
    for c in (Path(env) if env else None, REPO / "envs" / "train-hf" / "bin" / "python"):
        if c is not None and c.exists():
            return c
    return None


def test_hook_matches_engine_and_negative_controls(tmp_path):
    py = _py()
    if py is None:
        pytest.skip("envs/train-hf 인터프리터가 없음(PMODEL_TRAIN_HF_PYTHON)")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO / "tools" / "eval" / "src"), str(REPO / "packages" / "pmodel-train" / "src")]
    )
    env["CUDA_VISIBLE_DEVICES"] = ""
    r = subprocess.run(
        [str(py), str(SCRIPT), str(tmp_path)], capture_output=True, text=True, env=env, timeout=600
    )
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got == {"same": True, "half_differs": True, "renamed_hooked": 0, "names": True}


def test_config_semantic_compare(tmp_path):
    """edges.adapter_base config 의미 대조(D2-0924): 양성 — 키 순서만 다른 JSON · transformers 가 다시 쓴 config 는 통과,
    음성 — hidden_size 가 다르면 실패 · config.json 이 없으면 실패."""
    py = _py()
    if py is None:
        pytest.skip("envs/train-hf 인터프리터가 없음(PMODEL_TRAIN_HF_PYTHON)")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env["PYTHONPATH"] = str(REPO / "tools" / "eval" / "src")
    env["CUDA_VISIBLE_DEVICES"] = ""
    env["HF_HUB_OFFLINE"] = "1"
    r = subprocess.run(
        [str(py), str(CONFIG_SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
    )
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got == {"same_json": [], "rewritten": [], "real_diff": True, "missing_file": True}
