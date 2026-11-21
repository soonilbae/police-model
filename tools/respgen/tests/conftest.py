# SPDX-License-Identifier: Apache-2.0
"""respgen 시험 — 설치 전(uv sync 전)에도 돌게 src 를 경로에 둔다."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
