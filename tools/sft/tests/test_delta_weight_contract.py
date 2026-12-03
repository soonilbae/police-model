# SPDX-License-Identifier: Apache-2.0
"""§15.48 공용 엔진의 반올림 골든을 sft 사본에도 적용한다."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
# 차례대로 짝수 쪽 내림·올림, 상쇄, 작은 차이 보존, 변화 없음.
PROBE = """
import sys
sys.path.insert(0, sys.argv[1])
import torch
from pmodel_sft._vendor.pmodel_train.lora import delta_weight
def vector(values):
    return torch.tensor(values, dtype=torch.bfloat16)
init = vector([256, 258, -256, -256, 7])
trained = vector([2, 2, 256, 256, 1])
base = vector([1, 1, 0, 0.5, 1])
value = delta_weight(init, trained, base)
assert value.dtype == torch.bfloat16
assert value.view(torch.int16).tolist() == [17280, 17282, 0, -16640, 16608], value
"""


def test_sft_delta_round_once():
    python = Path(os.getenv("PMODEL_TRAIN_HF_PYTHON") or ROOT / "envs/train-hf/bin/python")
    if not python.exists():
        pytest.skip("학습 환경의 인터프리터가 없음")
    subprocess.run([python, "-I", "-c", PROBE, str(ROOT / "tools/sft/src")], check=True)
