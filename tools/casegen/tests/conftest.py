# SPDX-License-Identifier: Apache-2.0
"""casegen 시험 공통 — 도구 src 를 경로 앞에(워크트리에서 메인 설치본이 아닌 이 소스를 보게)."""

from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
TESTS = Path(__file__).resolve().parent
for p in (SRC, TESTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
