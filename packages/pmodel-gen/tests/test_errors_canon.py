# SPDX-License-Identifier: Apache-2.0
"""공통 오류 회복 문구 정본(엔진 설계 §E9.9 ⑨) — 엔진 `errors.ERRORS` 의 이름은 두 생성 도구 `tool.toml [errors]`·도구 `errors.py` 사본에 바이트 같은 값으로 있다."""

from __future__ import annotations

import importlib.util
import tomllib

import pytest
from conftest import REPO
from pmodel_gen import errors as E

TOOLS = ("rephrase", "qagen")
#: 판정 방식 비교 명령 셋(§E9.10)의 새 오류 일곱 — 정본에 반드시 있어야 함
NEW_SEVEN = {
    "audit_source_unreadable",
    "audit_join_failed",
    "audit_source_changed",
    "rejudge_base_mismatch",
    "rejudge_params_mismatch",
    "judge_self_judging",
    "judge_compare_setup_mismatch",
}


def test_canon_has_the_new_seven_and_well_formed_entries():
    assert set(E.ERRORS) >= NEW_SEVEN
    for name, v in E.ERRORS.items():
        assert set(v) == {"class", "exit", "recovery"}, name
        assert v["exit"] in (1, 2), name
        assert str(v["recovery"]).strip(), name


@pytest.mark.parametrize("tool", TOOLS)
def test_tool_toml_errors_equal_the_canon(tool):
    doc = tomllib.loads((REPO / "tools" / tool / "tool.toml").read_text(encoding="utf-8"))
    got = doc["errors"]
    diff = sorted(n for n in E.ERRORS if got.get(n) != E.ERRORS[n])
    assert diff == [], f"{tool}/tool.toml [errors] 가 엔진 정본과 다름: {diff}"


@pytest.mark.parametrize("tool", TOOLS)
def test_tool_errors_copy_equals_the_canon(tool):
    path = REPO / "tools" / tool / "src" / f"pmodel_{tool}" / "errors.py"
    spec = importlib.util.spec_from_file_location(f"_errors_{tool}", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    diff = sorted(n for n in E.ERRORS if mod.ERRORS.get(n) != E.ERRORS[n])
    assert diff == [], f"{tool} errors.py 사본이 엔진 정본과 다름: {diff}"
