# SPDX-License-Identifier: Apache-2.0
"""사본 동기화 명령(`pmodel_gen.devtools`, 엔진 설계 §E7.2)과 공통 검사 범위 정본(`scope.py`, GE29) — 임시 저장소에서."""

from __future__ import annotations

import ast
import shutil
import tomllib
from pathlib import Path

import pytest
from pmodel_gen import devtools as D
from pmodel_gen import scope

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "packages/pmodel-gen/src/pmodel_gen"


@pytest.fixture
def mini(tmp_path):
    root = tmp_path / "repo"
    (root / "packages/pmodel-gen/src").mkdir(parents=True)
    shutil.copytree(SRC, root / D.ORIGIN_REL, ignore=shutil.ignore_patterns("__pycache__"))
    (root / "pmodel.toml.example").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    (root / "tools/x/src/pmodel_x/_vendor").mkdir(parents=True)
    return root


def test_sync_copies_everything_but_devtools_and_testing_with_two_header_lines(mini):
    D.sync(mini, "x")
    dst = D.vendor_dir(mini, "x")
    names = {p.relative_to(dst).as_posix() for p in dst.rglob("*") if p.is_file()}
    assert "devtools.py" not in names and not any(n.startswith("testing/") for n in names)
    assert {"__init__.py", "transport.py", "cells/tool_loop.py", "VENDORED.json"} <= names
    head = (dst / "canon.py").read_text(encoding="utf-8").splitlines()[:2]
    assert head[0] == "# vendored from: packages/pmodel-gen/src/pmodel_gen/canon.py"
    assert head[1].startswith("# sha256: ") and len(head[1]) == len("# sha256: ") + 64
    body = (dst / "canon.py").read_bytes().split(b"\n", 2)[2]
    assert body == (mini / D.ORIGIN_REL / "canon.py").read_bytes(), (
        "머리 두 줄 + 원본 바이트 그대로"
    )


def test_check_needs_release_row_then_passes_and_second_sync_is_a_noop(mini):
    D.sync(mini, "x")
    assert any("RELEASES.json 에 판" in p for p in D.check(mini, "x"))
    D.release(mini)
    assert D.check(mini, "x") == []
    assert D.sync(mini, "x") == [], "같은 정본이면 두 번째 동기화는 바뀐 파일 0"
    assert "이미 기록됨" in D.release(mini)


@pytest.mark.parametrize("how", ["edit", "add", "drop", "tree"])
def test_check_catches_tampered_copies(mini, how):
    D.sync(mini, "x")
    D.release(mini)
    dst = D.vendor_dir(mini, "x")
    if how == "edit":
        (dst / "canon.py").write_bytes((dst / "canon.py").read_bytes() + b"\n# x\n")
    elif how == "add":
        (dst / "extra.py").write_text("x=1\n", encoding="utf-8")
    elif how == "drop":
        (dst / "quotes.py").unlink()
    else:
        mp = dst / "VENDORED.json"
        mp.write_text(
            mp.read_text(encoding="utf-8").replace('"tree_digest": "', '"tree_digest": "0', 1),
            encoding="utf-8",
        )
    assert D.check(mini, "x"), how


def test_release_refuses_a_changed_source_under_the_same_version(mini):
    D.release(mini)
    p = mini / D.ORIGIN_REL / "canon.py"
    p.write_bytes(p.read_bytes() + "\n# 정본만 고침\n".encode())
    with pytest.raises(SystemExit):
        D.release(mini)


def test_releases_append_only_shape():
    assert D.check_releases({"gc-3": "a" * 64, "gc-4": "b" * 64}) == []
    assert D.check_releases({"gc-3": "a" * 64, "gc-5": "b" * 64})  # 빈틈
    assert D.check_releases({"v3": "a" * 64})
    assert D.check_releases({"gc-3": "xyz"})


def test_scope_lists_the_names_the_two_tools_declare_and_is_stdlib_only():
    tree = ast.parse((SRC / "scope.py").read_text(encoding="utf-8"))
    imps = [n for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom)]
    assert [getattr(n, "module", None) for n in imps] == ["__future__"], (
        "scope.py 는 표준 라이브러리 import 조차 없다(경로로 읽는 오라클용)"
    )
    for t in ("rephrase", "qagen"):
        doc = tomllib.loads((REPO / f"tools/{t}/tool.toml").read_text(encoding="utf-8"))
        assert doc["tool"]["generation_engine"] is True
        used = {
            c
            for p in doc["produces"]
            for c in p["postcheck"]
            if c.split(".")[0] in ("gen", "calls", "replay", "compare")
        }
        boundary_free = used - {"compare.fields"}
        # 타입 경계 검사가 아닌 공통 이름은 모두 정본 범위 안이어야 한다(경계 검사 이름은 types.toml 정본이라 범위 밖일 수 있음)
        assert boundary_free & set(scope.COMMON_POSTCHECK), t
    assert (
        "replay.sent_zero" in scope.COMMON_POSTCHECK
        and "replay.reuse_present" in scope.COMMON_PRECHECK_REPLAY
    )
