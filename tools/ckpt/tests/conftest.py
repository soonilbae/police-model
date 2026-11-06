# SPDX-License-Identifier: Apache-2.0
"""ckpt 시험 공용 준비 — 시험용 「원격 저장소」(외우게 학습한 작은 모델 셋)를 train-hf 인터프리터로 한 번 만든다(세션 단위)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as FX  # noqa: E402


@pytest.fixture(scope="session")
def fxm(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`<fxm>/remote/<저장소--이름>/<revision>/…` + `<fxm>/info.json`."""
    if not FX.TRAIN_PY.exists():
        pytest.skip("train-hf 인터프리터 없음")
    out = tmp_path_factory.mktemp("ckpt_fxm") / "fxm"
    env = {**os.environ, "PYTHONPATH": str(FX.ROOT / "tools" / "ckpt" / "src")}
    r = subprocess.run(
        [str(FX.TRAIN_PY), str(HERE / "fx_models.py"), str(out)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return out
