# SPDX-License-Identifier: Apache-2.0
"""표본 승인 대조 — 도구 소스가 바뀐 뒤 다시 돌린 표본이 같은 바이트로 정착한 경우(manifest 는 처음 키, 새 키는 색인 포인터)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pmodel_prep import CONTRACT_VERSION, TOOL, TOOL_VERSION
from pmodel_prep import checks as C

ID12 = "caaa0eff44c9"
PARAMS = {"limit": 9, "mode": "cross"}


class _P:
    full_run_approval = f"D2-0001@{ID12}"

    def model_dump(self, mode: str = "json") -> dict[str, Any]:
        return {"limit": None, "mode": "cross", "full_run_approval": self.full_run_approval}


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    d = tmp_path / TOOL / "clean-marks" / ID12
    d.mkdir(parents=True)
    (d / C.M.MANIFEST_NAME).write_text("{}", encoding="utf-8")
    manifest = {
        "contract_version": CONTRACT_VERSION,
        "producer": {"tool_version": TOOL_VERSION},
        "derivation_key": "sha256:old",
        "parents": [{"role": "cleans", "content_id": "merkle:sha256:x"}],
    }
    body = {"contract_version": CONTRACT_VERSION, "params": dict(PARAMS)}
    monkeypatch.setattr(C.M, "read_manifest", lambda _d: manifest)
    monkeypatch.setattr(C.M, "read_resolved_config", lambda _p: {"body": body})
    pointers: dict[str, Path] = {}
    monkeypatch.setattr(C.K, "lookup", lambda _o, k, tool, name: (pointers.get(k), ""))
    return {"out": tmp_path, "dir": d, "pointers": pointers}


def _probs(w: dict[str, Any], key: str) -> list[str]:
    return C.approval_problems(_P(), w["out"], "clean-marks", "cross", lambda _b, _p: key)  # type: ignore[arg-type]


def test_same_key_passes(world: dict[str, Any]) -> None:
    assert _probs(world, "sha256:old") == []


def test_new_source_without_rerun_is_refused(world: dict[str, Any]) -> None:
    assert any("도구 소스가 다름" in x for x in _probs(world, "sha256:new"))


def test_new_source_rerun_settling_on_same_bytes_passes(world: dict[str, Any]) -> None:
    world["pointers"]["sha256:new"] = world["dir"]
    assert _probs(world, "sha256:new") == []


def test_new_key_pointing_elsewhere_is_refused(world: dict[str, Any], tmp_path: Path) -> None:
    other = tmp_path / TOOL / "clean-marks" / "000000000000"
    other.mkdir()
    world["pointers"]["sha256:new"] = other
    assert any("도구 소스가 다름" in x for x in _probs(world, "sha256:new"))
