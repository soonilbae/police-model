# SPDX-License-Identifier: Apache-2.0
"""gc-10 — 보존 목록 줄 넘기기(`HeldUnits`·`GenTool.held_units`, D2-0494). 기본은 꺼짐 — 옛 도구는 문서 id 집합 그대로."""

from __future__ import annotations

import dataclasses

from pmodel_gen import GENCORE_VERSION
from pmodel_gen.gencli import GenTool, HeldUnits, RunCtx

LINES = [
    {"doc_id": "prec:1", "item_key": None, "kind": "doc", "train_policy": "exclude_item"},
    {"doc_id": "qa:x", "item_key": None, "kind": "record", "train_policy": "exclude_doc"},
    {"doc_id": "law:1", "item_key": "제3조", "kind": "item", "train_policy": "exclude_item"},
    {"doc_id": "law:1", "item_key": "제5조의2", "kind": "item", "train_policy": "exclude_item"},
    {"doc_id": "law:2", "item_key": "제1조", "kind": "item", "train_policy": "exclude_item"},
]


def test_held_units_split():
    h = HeldUnits.from_lines(LINES)
    assert h.docs == {"prec:1", "qa:x", "law:1", "law:2"}  # 옛 집합과 같음
    assert h.whole_docs == {"prec:1", "qa:x"}  # item_key null — 정책 무관
    assert h.items == {"law:1": {"제3조", "제5조의2"}, "law:2": {"제1조"}}
    assert HeldUnits().docs == frozenset() and HeldUnits().items == {}


def test_default_off_for_old_tools():
    f = {x.name: x for x in dataclasses.fields(GenTool)}
    assert f["held_units"].default is False
    assert {x.name: x for x in dataclasses.fields(RunCtx)}["held_units"].default is None
    assert int(GENCORE_VERSION.split("-")[1]) >= 10  # gc-10 에서 생긴 칸 — 뒤 판(gc-11 대량 범위)도 그대로
