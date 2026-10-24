# SPDX-License-Identifier: Apache-2.0
"""`python -m pmodel_ckpt <명령> …` — 네트워크를 쓰지 않는 도구라 HF 오프라인을 import 전에 강제한다(tool.toml network = false)."""

import os

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from .cli import main  # noqa: E402 — 위 env 가 huggingface_hub import 보다 먼저여야 함

raise SystemExit(main())
