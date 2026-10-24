# SPDX-License-Identifier: Apache-2.0
"""개발용 최소 시험(tool-builder). 계약·골든·음성 대조 시험은 test-engineer 몫(tools/ingest/tests/*.py, packages/pmodel-testing)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from pmodel_ingest import checks, toolspec
from pmodel_ingest.adapters import boxtable, common
from pmodel_ingest.adapters.common import DocCtx

TOOL_TOML = Path(__file__).resolve().parents[2] / "tool.toml"


def test_dev_parameters_match_declaration():
    assert toolspec.compare(TOOL_TOML) == []


def test_dev_measure_names_match_declaration():
    declared = tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))["measures"]["names"]
    assert list(checks.MEASURE_NAMES) == declared


def test_dev_unescape_once_and_cdata():
    c = DocCtx()
    out = common.clean("<![CDATA[a &amp;lt; b &#56192; &#x41;]]>", c)
    assert out == "a &lt; b &#56192; A"
    assert c.stats["cdata_markers_removed"] == 2


def test_dev_amend_tag_shapes():
    ok = [
        "<개정 2009. 5. 29. 2013. 11. 26.>",
        "<개정 2007.5.17, 2018.12.24>",
        "<2016.12.20>",
        "<개정‘06.4.24>",
    ]
    no = ["<제506호, 2021. 12. 20.>", "<별표1>", "<과세표준>"]
    assert all(common.AMEND_TAG.fullmatch(t) for t in ok)
    assert not any(common.AMEND_TAG.fullmatch(t) for t in no)


def test_dev_escape_lines():
    c = DocCtx()
    assert common.source_line("# a", c) == "\\# a"
    assert common.source_line("|---|---|", c) == "\\|---|---|"
    assert common.source_line("x <!-- y", c) == "x <\\!-- y"
    assert common.source_line("####### c", c) == "####### c"


def test_dev_box_uniform_table_to_gfm_and_merged_fallback():
    ok = ["┌──┬──┐", "│가│나│", "├──┼──┤", "│1 │2 │", "└──┴──┘"]
    c = DocCtx()
    md = boxtable.render_annex_body("\n".join(ok), c, None)
    assert md.startswith("| 가 | 나 |") and "| 1 | 2 |" in md
    merged = ["┌──┬──┐", "│가│나│", "├──┴──┤", "│ 합계 │", "└─────┘"]
    c2 = DocCtx()
    md2 = boxtable.render_annex_body("\n".join(merged), c2, None)
    assert md2.startswith("```text") and c2.annex_table_fallback


def test_dev_whitespace_and_dialect_checkers():
    assert checks.whitespace_problems("# t\n\n본문") == []
    assert checks.whitespace_problems("# t\n\n    코드처럼") != []
    assert checks.dialect_problems("# t\n\n#### 깊음") != []
    assert checks.dialect_problems("```text\n#### 안\n```") == []


def test_dev_json_dumps_deterministic():
    from pmodel_ingest.shards import dumps  # noqa: PLC0415 — 제품 모듈을 시험 안에서 늦게 import(수집 때 실패하지 않게)

    assert dumps({"b": 1, "a": "가"}) == json.dumps(
        {"a": "가", "b": 1}, ensure_ascii=False, separators=(",", ":")
    )


def test_dev_errors_match_declaration():
    from pmodel_ingest.errors import ERRORS  # noqa: PLC0415 — 제품 모듈을 시험 안에서 늦게 import(수집 때 실패하지 않게)

    declared = tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))["errors"]
    assert declared == ERRORS


def test_dev_raw_enums_match_types():
    from pmodel_ingest import rawfiles  # noqa: PLC0415 — 제품 모듈을 시험 안에서 늦게 import(수집 때 실패하지 않게)

    types = (
        Path(__file__).resolve().parents[4] / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
    )
    enums = tomllib.loads(types.read_text(encoding="utf-8"))["types"]["raw_files"]["enums"]
    assert enums["format_by_ext"] == rawfiles.FORMAT_BY_EXT
    assert {k: set(v) for k, v in rawfiles.EXPECTED_MAGIC.items() if v} == {
        k: set(v) for k, v in enums["expected_magic"].items()
    }


def test_dev_measure_sides_match_declaration():
    from pmodel_ingest.register import TEXT_MEASURES  # noqa: PLC0415 — 제품 모듈을 시험 안에서 늦게 import(수집 때 실패하지 않게)

    m = tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))["measures"]
    text_side = (
        set(m["names"]) - set(m["raw_side"]) - set(m["both"]) - set(m.get("qa_side", []))
    )  # 계약 판 5: qa_side
    assert set(TEXT_MEASURES) == text_side
