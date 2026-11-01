# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""TS1(spine.md §5.21 ⑥ — 시험 기준 TS1) 정적 시험(test-engineer): 건너뜀(skip)마다 **이유 글**이 있다.

외부 자원·고정 경로에 기대는 시험은 자원이 없으면 `pytest.skip("<자원> 없음 — <자리>")` 로 건너뛰는데, 이유가 비면 조용한 통과와 구별되지 않는다.
`pytest.skip(...)`·`pytest.mark.skip(reason=…)`·`pytest.mark.skipif(cond, reason=…)`·`pytest.xfail(...)` 호출을 모든 시험 폴더에서 AST 로 찾아 이유 글이 비어 있지 않은지 본다.
(자원이 없는 깨끗한 사본에서 실제로 실패 0 인지는 조율자의 사본 실행이 본다 — 이 시험은 건너뛰는 쪽의 형식만 고정.)
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
DIRS = [
    *sorted((ROOT / "tools").glob("*/tests")),
    *sorted((ROOT / "packages").glob("*/tests")),
    ROOT / "tests",
]


def _is(node: ast.AST, *names: str) -> bool:
    """`pytest.skip` · `pytest.mark.skipif` 꼴의 점 이름."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts)) in names


def _blank_literal(n: ast.AST | None) -> bool:
    """이유 자리가 없거나 비어 있는 글 상수인가(식·f-string 은 비었다고 보지 않음)."""
    if n is None:
        return True
    return isinstance(n, ast.Constant) and (not isinstance(n.value, str) or not n.value.strip())


def reason_problems(source: str, where: str = "<src>") -> list[str]:
    bad = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        kw = {k.arg: k.value for k in node.keywords if k.arg}
        line = f"{where}:{node.lineno}"
        if _is(node.func, "pytest.skip", "pytest.xfail"):
            arg = node.args[0] if node.args else kw.get("reason") or kw.get("msg")
            if _blank_literal(arg):
                bad.append(f"{line} pytest.skip/xfail 에 이유 글이 없음")
        elif _is(node.func, "pytest.mark.skipif", "pytest.mark.skip", "pytest.mark.xfail"):
            if "reason" in kw:
                if _blank_literal(kw["reason"]):
                    bad.append(f"{line} mark.skip/skipif/xfail 의 reason 이 비었음")
            elif _is(node.func, "pytest.mark.skipif"):
                bad.append(f"{line} skipif 에 reason= 이 없음")
    return bad


def _files():
    for d in DIRS:
        yield from sorted(
            p for p in d.rglob("*.py") if "__pycache__" not in p.parts and "fixtures" not in p.parts
        )


def test_ts1_every_skip_in_the_test_folders_has_a_reason_text():
    probs = []
    n = 0
    for p in _files():
        src = p.read_text(encoding="utf-8")
        if "skip" not in src and "xfail" not in src:
            continue
        n += 1
        probs += reason_problems(src, str(p.relative_to(ROOT)))
    assert n >= 20, f"건너뜀을 쓰는 시험 파일이 {n} 개뿐 — 폴더 목록이 바뀜"
    assert not probs, "\n".join(probs[:20])


@pytest.mark.parametrize(
    ("src", "n_bad"),
    [
        ("import pytest\npytest.skip()\n", 1),
        ('import pytest\npytest.skip("")\n', 1),
        ('import pytest\npytest.skip("자원 없음 — /x")\n', 0),
        ('import pytest\n@pytest.mark.skipif(not X, reason="")\ndef t(): ...\n', 1),
        ("import pytest\n@pytest.mark.skipif(not X)\ndef t(): ...\n", 1),
        ('import pytest\n@pytest.mark.skipif(not X, reason="output 없음")\ndef t(): ...\n', 0),
        ('import pytest\npytest.skip(f"{p} 없음")\n', 0),
    ],
)
def test_ts1_oracle_catches_missing_or_blank_reasons(src, n_bad):
    assert len(reason_problems(src)) == n_bad
