# SPDX-License-Identifier: Apache-2.0
"""chunk 단위 시험 — 도구 src·시험 공용 모듈을 import 경로에 올린다(설치본이 없어도 돎)."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE.parent / "src", HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
