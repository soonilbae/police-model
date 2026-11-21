# SPDX-License-Identifier: Apache-2.0
"""`python -m pmodel_sft <명령> …` — 결정 조건 ①(cuBLAS 작업 공간)을 torch import 전에 env 에 넣는다(공통 §A6).

시험 손잡이 `PMODEL_SFT_BREAK=nondeterministic` 이면 결정 조건을 켜지 않는다(음성 대조 — knobs.py 한 자리에서 읽음).
"""

import os

from . import knobs

if not knobs.nondeterministic():
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from .cli import main  # noqa: E402 — 위 env 가 torch import 보다 먼저여야 함

raise SystemExit(main())
