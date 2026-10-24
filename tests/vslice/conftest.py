# SPDX-License-Identifier: Apache-2.0
"""세로 한 줄 시험 fixture — 합성 상류(가짜 ingest 산출물). 사용법은 같은 디렉터리 README.md."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import make_upstream  # noqa: E402


@pytest.fixture(scope="session")
def vslice_upstream(tmp_path_factory: pytest.TempPathFactory) -> make_upstream.Upstream:
    """세션에 한 벌(읽기 전용으로 쓸 것 — 고치려면 make_vslice_upstream)."""
    return make_upstream.build(tmp_path_factory.mktemp("vslice_upstream"))


@pytest.fixture
def make_vslice_upstream(tmp_path: Path):
    """새 루트에 한 벌씩 — `make_vslice_upstream(seed=…, sources=(…), denied_rights={…})`."""
    n = [0]

    def _make(**kw):
        n[0] += 1
        return make_upstream.build(tmp_path / f"upstream{n[0]}", **kw)

    return _make
