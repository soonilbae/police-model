# SPDX-License-Identifier: Apache-2.0
"""rephrase 단위 시험 — 도구 src·시험 공용 모듈을 import 경로에 올린다(설치본이 없어도 돎).

시험은 두 환경으로 나뉜다(README 「시험」): 메인 .venv(순수 함수 — test_pure.py) · envs/gen-agent(엔진·하네스·종단 — 나머지).
gen-agent 에는 pytest 가 없어 pytest 순수 파이썬 사본을 PYTHONPATH 로만 빌려 쓴다(설치 아님)."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE.parent / "src", HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
