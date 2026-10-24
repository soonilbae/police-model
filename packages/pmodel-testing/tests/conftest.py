# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""계약 테스트 공통 준비. workspace 가 아직 sync 되지 않아 pmodel_testing 이 설치돼 있지 않아도 돌게
src 를 경로에 넣는다(설치돼 있으면 설치본이 이긴다 — 같은 파일이다)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[1] / "src"
try:
    import pmodel_testing  # noqa: F401
except ImportError:
    sys.path.insert(0, str(_SRC))

from pmodel_testing import repo  # noqa: E402


@pytest.fixture(scope="session")
def root() -> Path:
    return repo.find_root(Path(__file__))


@pytest.fixture(scope="session")
def registry(root):
    from pmodel_core.spec import load_types

    return load_types(repo.types_toml(root), strict=True)
