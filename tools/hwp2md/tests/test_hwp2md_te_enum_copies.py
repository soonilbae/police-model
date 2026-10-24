# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201 — 한글 문자열은 의도, print 는 음성 대조 증거
"""types.toml 열거값 ↔ 제품 코드 사본 대조(test-engineer, 감사 H47). 제품을 import 하지 않고 소스를 ast 로 읽기만 한다.

사본이 정본(types.toml)과 달라지면 제품 검사가 조용히 낡는다(예: 열거값을 늘렸는데 precheck·postcheck 가 옛 목록으로 판정).
기존 시험은 「쓰는 값 ⊆ 열거」만 봐서 사본이 정본보다 넓거나 좁아진 것을 못 잡았다.
"""

from __future__ import annotations

import ast

import hwp2md_te_lib as L
import pytest

# (제품 파일, 상수 이름) → (types.toml 형, 열거 이름). 감사 R2 H47 이 짚은 자리 그대로.
COPIES = [
    ("rawio.py", "RAW_FORMATS", "raw_files", "format"),
    ("rawio.py", "RAW_MAGIC", "raw_files", "magic"),
    ("rawio.py", "RAW_FLAGS", "raw_files", "triage_flags"),
    ("rawio.py", "RAW_EXCLUDE", "raw_files", "exclude_reason"),
    ("rawio.py", "RAW_ROUTE", "raw_files", "route"),
    ("checks.py", "PAGE_BASIS_ENUM", "md_docs", "page_basis"),
    ("checks.py", "EXCLUDE_ENUM", "md_docs", "exclude_reason"),
    ("checks.py", "FLAG_ENUM", "md_docs", "triage_flags"),
    ("checks.py", "PAGE_FLAGS", "md_docs", "page_flags"),
    ("body.py", "PART_ROLES", "md_docs", "part_role"),
]


def literal_strings(src: str, name: str) -> list[str] | None:
    """모듈 최상위 `NAME = (…)` · `[…]` · `frozenset([…])` · `set(…)` 의 문자열 목록. 없으면 None."""
    for node in ast.parse(src).body:
        targets = (
            node.targets
            if isinstance(node, ast.Assign)
            else [node.target]
            if isinstance(node, ast.AnnAssign)
            else []
        )
        if not any(isinstance(t, ast.Name) and t.id == name for t in targets):
            continue
        v = node.value
        if (
            isinstance(v, ast.Call)
            and getattr(v.func, "id", None) in ("frozenset", "set", "tuple")
            and v.args
        ):
            v = v.args[0]
        if isinstance(v, (ast.Tuple, ast.List, ast.Set)):
            return [
                e.value for e in v.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)
            ]
        return None
    return None


def copy_problems(src_dir, types: dict) -> list[str]:
    probs = []
    for fname, const, typ, enum in COPIES:
        p = src_dir / "pmodel_hwp2md" / fname
        got = literal_strings(p.read_text(encoding="utf-8"), const) if p.is_file() else None
        want = types[typ]["enums"][enum]
        if got is None:
            probs.append(
                f"{fname}:{const} 사본을 찾지 못함(이름·꼴이 바뀜 — 이 시험의 COPIES 를 고치거나 사본을 없앤 이유를 보고)"
            )
        elif sorted(got) != sorted(want) or len(got) != len(set(got)):
            probs.append(
                f"{fname}:{const} ≠ types.toml [{typ}.enums].{enum}: 더 있음 {sorted(set(got) - set(want))}, "
                f"빠짐 {sorted(set(want) - set(got))}"
            )
    return probs


def test_enum_copies_equal_types_toml():
    types = L.load_toml(L.TYPES_TOML)["types"]
    assert copy_problems(L.tool_src(), types) == []


@pytest.mark.parametrize(
    ("typ", "enum", "how"),
    [
        ("md_docs", "triage_flags", "add"),
        ("md_docs", "part_role", "drop"),
        ("raw_files", "magic", "add"),
        ("raw_files", "route", "drop"),
    ],
)
def test_enum_copies_negative_control(typ, enum, how):
    """음성 대조: 정본 쪽 열거를 늘리거나 줄인 것처럼 바꾸면(= 사본이 낡음) 잡음."""
    types = L.load_toml(L.TYPES_TOML)["types"]
    vals = list(types[typ]["enums"][enum])
    types[typ]["enums"][enum] = [*vals, "te_new_value"] if how == "add" else vals[:-1]
    got = copy_problems(L.tool_src(), types)
    print(f"[음성 대조] {typ}.{enum} {how} → {got}")
    assert any(f".{enum}" in g for g in got)


def test_literal_reader_shapes():
    src = 'A = frozenset(["x", "y"])\nB = ("p",)\nC: tuple = ("q", "r")\nD = compute()\n'
    assert literal_strings(src, "A") == ["x", "y"] and literal_strings(src, "B") == ["p"]
    assert (
        literal_strings(src, "C") == ["q", "r"]
        and literal_strings(src, "D") is None
        and literal_strings(src, "Z") is None
    )
