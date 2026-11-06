# SPDX-License-Identifier: Apache-2.0
"""`python -m pmodel_ckpt <명령> …` — 네트워크를 쓰는 명령은 `fetch` 하나뿐(tool.toml `[commands.fetch] network = true`).

다른 명령(import·gate·postcheck·toolspec)은 HF 오프라인을 import 전에 강제한다. fetch 는 강제하지 않는다 — spine 이 네트워크 단계
(config compute.network_stages)에서만 오프라인 env 를 빼므로, 단계 밖에서 돌리면 허브 접근이 막혀 `network_unavailable` 로 멈춘다.
"""

import os
import sys

if not (len(sys.argv) > 1 and sys.argv[1] == "fetch"):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

from .cli import main  # noqa: E402 — 위 env 가 huggingface_hub import 보다 먼저여야 함

raise SystemExit(main())
