# SPDX-License-Identifier: Apache-2.0
"""지정한 엔진과 HF의 CPU 손실·기울기 차이를 정상 경로와 손상 경로에서 잰다."""

import importlib
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [
    str(ROOT / p)
    for p in ("tools/cpt/tests", "packages/pmodel-train/src", "tools/sft/src", "tools/cpt/src")
]
from c2_driver import identity  # noqa: E402

# 바깥 설정의 구조에 맞춰 래퍼와 글자 모델을 각각 짓는다.
BUILDERS = {
    "qwen3": "qwen3",
    "gemma4": "gemma4_wrap",
    "gemma4_text": "gemma4",
    "gemma4_unified_text": "gemma4_unified_text",
}


def measure(module, arch):
    start = time.monotonic()
    lossfn = importlib.import_module(module + ".lossfn")
    args = {"arch": BUILDERS[arch]}
    clean = identity(args, lossfn)
    if arch.startswith("gemma"):
        broken = identity({**args, "break_softcap": True}, lossfn)
    else:
        original = lossfn.loss_sum

        def wrong_scale(*args, **kwargs):
            loss = original(*args, **kwargs)
            return loss * 0.99 if kwargs["fused"] else loss

        with patch.object(lossfn, "loss_sum", wrong_scale):
            broken = identity(args, lossfn)
    return {"정상": clean, "손상": broken, "초": time.monotonic() - start}


if __name__ == "__main__":
    modules, arches = map(json.loads, sys.argv[1:])
    rows = {module: {arch: measure(module, arch) for arch in arches} for module in modules}
    print(json.dumps(rows))  # noqa: T201 — 측정값을 상위 시험에 전달
