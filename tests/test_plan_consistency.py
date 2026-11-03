# SPDX-License-Identifier: Apache-2.0
"""장부·설정 참조 점검의 양성·음성 대조."""

import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "plan_consistency", Path(__file__).resolve().parents[1] / "scripts/ci/check_plan_consistency.py"
)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def test_ledger_duplicate_and_order_negative_controls():
    a = "| **D2-0001** | 2026 | 하나 |\n"
    b = "| **D2-0002** | 2026 | 둘 |\n"
    assert CHECK.ledger_problems(a + b) == []
    assert any("중복" in x for x in CHECK.ledger_problems(a + a))
    assert any("역순" in x for x in CHECK.ledger_problems(b + a))


def test_recipe_unknown_key_and_document_warning():
    doc = {"stages": {"s": {"runs": [{"id": "r", "params_from_config": {"n": "c.n"}}]}}}
    assert CHECK.recipe_problems(doc, {"c": {"n": None}}) == []
    assert CHECK.recipe_problems(doc, {"c": {}})
    assert CHECK.document_warnings("config `c.n`", {"c": {"n": 1}}) == []
    assert CHECK.document_warnings("config `c.missing`", {"c": {"n": 1}})


def test_closed_open_overlap_negative_control():
    intro = "> Q2-125 를 닫았습니다.\n"
    assert CHECK.closed_open_problems(intro + "| **Q2-126** | 다른 물음 |") == []
    assert CHECK.closed_open_problems(intro + "| **Q2-125** | 옛 물음 |")
