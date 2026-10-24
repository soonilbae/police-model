# SPDX-License-Identifier: Apache-2.0
"""저장소 구조 점검: workspace members·spine 도메인 어휘 0·규모 상한·ASCII 파일명·license."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from pmodel_testing import repo, static

ROOT = repo.find_root(Path(__file__))


def test_workspace_members_have_pyproject():
    members = repo.workspace_members(ROOT)
    assert members, "workspace members 가 비었다"
    missing = [str(m.relative_to(ROOT)) for m in members if not (m / "pyproject.toml").is_file()]
    assert not missing, f"pyproject.toml 없는 workspace member: {missing}"


def test_tools_are_workspace_members():
    members = set(repo.workspace_members(ROOT))
    missing = [td.name for td in repo.tool_dirs(ROOT) if td not in members]
    assert not missing, f"workspace 에 없는 도구: {missing}"


def test_spine_has_no_domain_vocabulary():
    """spine(pmodel-core src) 은 분야 중립 — 주석과 spec/types.toml 까지 포함해 어휘 0."""
    hits = static.domain_vocab_hits(ROOT / "packages/pmodel-core/src")
    assert not hits, "spine 에 도메인 어휘:\n" + "\n".join(hits)


def test_measure_loc_exit_zero():
    r = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts/measure_loc.py"), "--root", str(ROOT)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, f"measure_loc.py 종료코드 {r.returncode}\n{r.stdout}\n{r.stderr}"


def test_ascii_filenames_in_code_trees():
    bad = []
    for top in ("packages", "tools", "recipes", "scripts"):
        for p in (ROOT / top).rglob("*"):
            if "__pycache__" in p.parts or "fixtures" in p.parts:
                continue
            if not p.name.isascii():
                bad.append(str(p.relative_to(ROOT)))
    assert not bad, f"ASCII 아닌 파일명: {bad[:20]}"


def test_license_file_matches_pyprojects():
    lic = ROOT / "LICENSE"
    assert lic.is_file(), "저장소 루트에 LICENSE 파일이 없다(pyproject 들은 license 를 선언함)"
    head = lic.read_text(encoding="utf-8")[:400]
    probs = []
    for m in repo.workspace_members(ROOT):
        pp = m / "pyproject.toml"
        if not pp.is_file():
            continue
        decl = repo.load_toml(pp).get("project", {}).get("license")
        if decl == "Apache-2.0" and "Apache License" not in head:
            probs.append(f"{m.name}: license=Apache-2.0 인데 LICENSE 가 Apache 가 아님")
        elif decl is None:
            probs.append(f"{m.name}: [project].license 없음")
    assert not probs, "\n".join(probs)
