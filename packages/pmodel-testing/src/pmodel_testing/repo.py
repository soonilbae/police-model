# SPDX-License-Identifier: Apache-2.0
"""저장소 위치와 workspace 구성 — 계약 테스트가 공통으로 쓴다(stdlib 만)."""

from __future__ import annotations

import os
import tomllib
from functools import cache
from pathlib import Path


def find_root(start: Path | None = None) -> Path:
    """`PMODEL_REPO_ROOT` → 위로 올라가며 `pmodel.toml.example`(저장소 표지)이 있는 곳."""
    env = os.environ.get("PMODEL_REPO_ROOT")
    if env:
        return Path(env).resolve()
    here = (start or Path(__file__)).resolve()
    for d in (here, *here.parents):
        if (d / "pmodel.toml.example").is_file() and (d / "pyproject.toml").is_file():
            return d
    raise RuntimeError(f"저장소 루트를 찾지 못했다(pmodel.toml.example): {here}")


@cache
def load_toml(path: Path) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def workspace_members(root: Path) -> list[Path]:
    """루트 pyproject 의 `[tool.uv.workspace].members` glob 을 펼친 디렉터리(정렬)."""
    doc = load_toml(root / "pyproject.toml")
    pats = doc.get("tool", {}).get("uv", {}).get("workspace", {}).get("members", [])
    out: set[Path] = set()
    for pat in pats:
        hits = [p for p in root.glob(pat) if p.is_dir()]
        if not hits and not any(ch in pat for ch in "*?["):
            out.add(
                root / pat
            )  # 글롭이 아닌 이름이 없으면 그대로 넣어 「pyproject 없음」으로 잡히게
        out.update(hits)
    return sorted(out)


def tool_dirs(root: Path) -> list[Path]:
    """`tools/<이름>/tool.toml` 이 있는 도구 디렉터리."""
    return sorted(p.parent for p in (root / "tools").glob("*/tool.toml"))


def types_toml(root: Path) -> Path:
    return root / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
