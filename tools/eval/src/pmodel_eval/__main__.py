# SPDX-License-Identifier: Apache-2.0
"""`python -m pmodel_eval <명령> …` — 결정 조건 ①(cuBLAS 작업 공간)을 torch import 전에 env 에 넣는다(공통 §A6, eval.md §3 ⑦).

시험 손잡이(knobs.py 한 자리에서 읽음): `PMODEL_EVAL_BREAK=nondeterministic|skip_access`, `PMODEL_EVAL_ENGINE=fake`.
"""

import os

from . import knobs

if knobs.brk() != "nondeterministic":
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from .cli import main  # noqa: E402 — 위 env 가 torch import 보다 먼저여야 함

raise SystemExit(main())
