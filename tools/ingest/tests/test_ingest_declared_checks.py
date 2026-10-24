# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 정보성 시험이 목록을 출력으로 남김
"""선언 ↔ 구현 대응 — tool.toml 의 precheck·postcheck 항목 이름이 제품 코드에 실제로 나타나는가(정적).

검사 이름이 코드에 없으면 그 검사는 돌지 않는 것이다(선언만 있고 구현이 없는 검사는 조용한 공백).
문자열 존재만 보므로 「구현이 맞다」의 증거는 아니다 — 의미는 음성 대조(test_ingest_negative_artifacts.py)가 본다.
"""

from __future__ import annotations

import re

import ingest_golden_lib as G
import pytest

SRC = "\n".join(
    p.read_text(encoding="utf-8")
    for p in (G.TOOL / "src").rglob("*.py")
    if "_vendor" not in p.parts
)


def _items(tool_doc):
    out = [("precheck", x) for x in tool_doc["precheck"]["items"]]
    for pr in tool_doc["produces"]:
        out += [(f"postcheck:{pr['type']}", x) for x in pr["postcheck"]]
    return out


def _named(name: str) -> bool:
    if re.search(r"[\"']" + re.escape(name) + r"[\"':]", SRC):
        return True
    m = re.match(
        r"^layout\.(\w+)_shards$", name
    )  # check_layout 이 f"layout.{sub}_shards" 로 이름을 짓는다
    return bool(m) and "layout.{sub}_shards" in SRC and f'"{m.group(1)}"' in SRC


def test_declared_postcheck_names_appear_in_code(tool_doc):
    """postcheck 실패는 status.json 에 검사 이름으로 남아야 하므로(설계 §2.4) 이름이 코드에 있어야 한다."""
    missing = sorted(
        {f"{w} {n}" for w, n in _items(tool_doc) if w.startswith("postcheck") and not _named(n)}
    )
    assert not missing, "선언됐지만 코드에 이름이 없는 postcheck:\n" + "\n".join(missing)


def test_report_precheck_items_without_named_code(tool_doc):
    """정보: 이름으로 보고하지 않는 precheck 항목(pydantic·spine 이 대신하거나 해당 없음으로 통과) — 실패 아님."""
    print(
        "이름 없는 precheck:",
        sorted(n for w, n in _items(tool_doc) if w == "precheck" and not _named(n)),
    )


@pytest.mark.parametrize(
    "name", ["ingest.triage_recheck", "ingest.raw_triage_recheck", "ingest.whitespace_rule"]
)
def test_recheck_items_declared(tool_doc, name):
    """되돌림 1회차에 더한 의미 검사가 선언에 있는가."""
    assert name in {x for _, x in _items(tool_doc)}
