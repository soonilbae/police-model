# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 제품·무거운 모듈은 시험 안에서 늦게 import(구현 전에도 수집이 깨지지 않게)
"""hwp2md 시험 공통 준비(test-engineer). 합성 fixture 는 세션마다 임시 디렉터리에 만든다(ingest 관례 — 생성기만 커밋)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[2]
for p in (_HERE, _ROOT / "packages/pmodel-testing/src", _HERE.parent / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import hwp2md_te_lib as L  # noqa: E402


@pytest.fixture(scope="session")
def rhwp() -> Path | None:
    return L.real_rhwp()


@pytest.fixture(scope="session")
def need_rhwp(rhwp: Path | None) -> Path:
    if rhwp is None:
        pytest.skip(
            "진짜 rhwp 가 없는 기계(work/tools/bin/rhwp — scripts/tools/build_rhwp.sh) — 엔진 시험은 건너뜀"
        )
    return rhwp


@pytest.fixture(scope="session")
def synth(tmp_path_factory: pytest.TempPathFactory, rhwp: Path | None) -> Path:
    """합성 fixture 한 벌(rhwp 가 있으면 hwp/ — rhwp convert 로 만든 HWP 5.0 — 까지)."""
    return L.build_synth(tmp_path_factory.mktemp("hwp2md_synth"), rhwp)


@pytest.fixture(scope="session")
def tool_installed() -> None:
    """제품(pmodel_hwp2md)이 아직 없으면 그 시험은 **실패**로 남긴다(xfail 로 숨기지 않음 — 조율자 지시)."""
    src = L.tool_src() / "pmodel_hwp2md" / "__main__.py"
    assert src.is_file(), f"제품이 아직 없음: {src} — 구현 전 실패(구현 결함 아님)"
