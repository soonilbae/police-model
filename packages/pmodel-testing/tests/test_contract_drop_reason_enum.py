# SPDX-License-Identifier: Apache-2.0
"""닫힌 목록 사본 대조(D2-0585): types.toml 의 `[types.respgen_report.enums].rewrite_drop_reason` = tools/respgen 상수 `DROP_REASONS`(이 순서, 중복 없음).

생산자 상수는 선언의 사본이다(types.toml 주석). 어느 한쪽만 바뀌면 이 시험이 잡는다.
respgen 은 설치되지 않을 수 있어 consts.py 를 파일 경로로 따로 읽는다(표준 라이브러리만 import 하는 파일).
"""

from __future__ import annotations

import importlib.util
import tomllib
from pathlib import Path

from pmodel_testing import repo

ROOT = repo.find_root(Path(__file__))
CONSTS = ROOT / "tools/respgen/src/pmodel_respgen/consts.py"


def _declared(path: Path) -> list:
    with open(path, "rb") as f:
        return tomllib.load(f)["types"]["respgen_report"]["enums"]["rewrite_drop_reason"]


def _product(path: Path) -> tuple:
    spec = importlib.util.spec_from_file_location("_te_respgen_consts", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return tuple(mod.DROP_REASONS)


def _same(declared: list, product: tuple) -> str | None:
    """None = 일치. 다르면 무엇이 어긋났는지 한 줄."""
    if list(product) == list(declared):
        return None
    return f"types.toml 쪽만 {sorted(set(declared) - set(product))} · 상수 쪽만 {sorted(set(product) - set(declared))} · 순서/중복 {list(declared)} vs {list(product)}"


def test_rewrite_drop_reason_enum_equals_respgen_drop_reasons():
    declared, product = _declared(repo.types_toml(ROOT)), _product(CONSTS)
    assert len(declared) == len(set(declared)) > 0, "닫힌 목록이 비었거나 중복"
    assert _same(declared, product) is None, _same(declared, product)


def test_drop_reason_comparison_catches_drift():
    """음성 대조: 한쪽에 값이 더해지거나 빠지거나 순서가 바뀌면 비교가 어긋남을 보고한다."""
    decl = _declared(repo.types_toml(ROOT))
    prod = _product(CONSTS)
    assert _same(decl, prod) is None
    assert "new_reason" in (_same([*decl, "new_reason"], prod) or "")  # 선언만 늘림
    assert "lang" in (_same(decl, prod[:-1]) or "")  # 상수에서 빠짐
    assert _same(decl, (*prod[1:], prod[0])) is not None  # 순서만 다름
    assert _same(decl, (*prod, prod[0])) is not None  # 중복
