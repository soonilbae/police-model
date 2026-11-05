# SPDX-License-Identifier: Apache-2.0
"""H23-R1 독립 시험을 H23-R2의 문법 글자만 보존 계약으로 갱신했다."""

from __future__ import annotations

import prep_v2_world as W
import pytest
from pmodel_prep import checks
from pmodel_prep import textrules as T
from pmodel_prep.hygiene import normalize_block_kinds
from test_prep_v2_dev import _cx, clean_text

# 계약 API 확인 뒤 설정 helper를 연결했다. 구현과 독립적으로 시험 기대값을 먼저 작성했다.
GUARD_KEY = "normalize_block_guard"


def configured_run(enabled=True, synthetic_map=False):
    hy = W.cfg("hygiene")
    if not enabled:
        hy[GUARD_KEY]["enabled"] = False
    run = _cx({"edition": "processed"}, hygiene=hy)[0]
    if synthetic_map:
        # 저장소 대응표는 수정하지 않고 시험 문맥만 확장한다.
        run.cx.ts.char_map.update(
            {c: (v, "fullwidth") for c, v in [("＃", "#"), ("＊", "*"), ("｜", "|")]}
        )
        run.cx._charmap_rx = None
    return run


def result(text, enabled=True, synthetic_map=False):
    return clean_text(configured_run(enabled, synthetic_map), text, "synthetic:r1")


@pytest.mark.parametrize(
    "line",
    [
        "～" * 35,
        "｀｀｀text",
        "＃ 제목 Ａ",
        "｜－－－｜",
        "＞ 인용 Ａ",
        "－ 목록 Ａ",
        "＊ 목록 Ａ",
        "１． 목록 Ａ",
        "１） 목록 Ａ",
        "－－－",
    ],
)
def test_new_block_syntax_retains_grammar_tokens(line):
    out = result(line, synthetic_map=True)
    assert out.rec["text"] == line.replace("Ａ", "A")
    assert out.st["normalize_reverted_lines"] == 1
    assert not T.dialect_problems(out.rec["text"])


def test_fence_guard_disabled_is_effective_negative_control():
    out = result("～" * 35, enabled=False)
    assert out.rec["text"] == "~" * 35
    assert T.dialect_problems(out.rec["text"])
    assert out.st["normalize_reverted_lines"] == 0


def test_regular_sentence_normalizes_and_no_revert():
    out = result("범위 1～3 Ａ")
    assert out.rec["text"] == "범위 1~3 A"
    assert out.st["normalize_reverted_lines"] == 0


@pytest.mark.parametrize(
    "line,expected",
    [
        ("# 제목 Ａ", "# 제목 A"),
        ("> 인용 Ａ", "> 인용 A"),
        ("- 목록 Ａ", "- 목록 A"),
        ("1. 목록 Ａ", "1. 목록 A"),
    ],
)
def test_existing_block_syntax_does_not_prevent_normalization(line, expected):
    out = result(line)
    assert out.rec["text"] == expected
    assert out.st["normalize_reverted_lines"] == 0


def test_only_new_syntax_line_is_reverted_and_fixed_point():
    text = "앞 1～3\n" + "～" * 35 + "\n뒤 Ａ"
    expected = "앞 1~3\n" + "～" * 35 + "\n뒤 A"
    out = result(text)
    assert out.rec["text"] == expected
    assert out.st["normalize_reverted_lines"] == 1
    assert result(expected).rec["text"] == expected


def test_existing_fence_content_stays_protected():
    text = "```text\n＃ 제목 ～ Ａ\n```"
    assert result(text).rec["text"] == text


def test_unknown_block_kind_rejected():
    hy = W.cfg("hygiene")
    hy[GUARD_KEY]["blocks"] = ["fictional_block"]
    params, failures = checks.validate("clean", W.clean_raw({"edition": "processed"}, hygiene=hy))
    assert params is None and failures


def test_numeric_entity_cannot_create_new_fence():
    text = "&#126;" * 35
    out = result(text)
    assert out.rec["text"] == text
    assert out.st["normalize_reverted_lines"] == 1
    assert not T.dialect_problems(out.rec["text"])


@pytest.mark.parametrize(
    "line,kinds",
    [
        ("~~~text", {"fence"}),
        ("```", {"fence"}),
        ("# 제목", {"heading"}),
        ("|---|", {"table_separator"}),
        ("> 인용", {"blockquote"}),
        ("- 목록", {"unordered_list"}),
        ("* 목록", {"unordered_list"}),
        ("1. 목록", {"ordered_list"}),
        ("1) 목록", {"ordered_list"}),
        ("---", {"thematic_break", "table_separator"}),
        ("문장 1~3", set()),
        ("#붙임", set()),
        ("-붙임", set()),
    ],
)
def test_closed_block_classifier_contract(line, kinds):
    assert normalize_block_kinds(line) == kinds


def test_restored_entity_line_does_not_whitelist_unknown_entity():
    out = result("&#126;" * 35 + " &notKnownSynthetic;")
    assert out.gate.chars.get("markup", 0) > 0


def test_mixed_reverted_lines_count_once_each():
    text = "～" * 35 + "\n일반 Ａ\n" + "&#126;" * 35
    out = result(text)
    assert out.rec["text"] == "～" * 35 + "\n일반 A\n" + "&#126;" * 35
    assert out.st["normalize_reverted_lines"] == 2
    assert out.gate.chars.get("markup", 0) == 0


def test_later_symbol_guard_preserves_only_grammar_cause():
    text = "☃# 제목 Ａ"
    out = result(text)
    assert out.rec["text"] == "☃# 제목 A"
    assert out.st["normalize_reverted_lines"] == 1


@pytest.mark.parametrize(
    "guard",
    [
        {"enabled": True, "blocks": ["fence", "fence"]},
        {"enabled": True, "blocks": ["future_kind"]},
        {"enabled": True, "blocks": "fence"},
    ],
)
def test_invalid_guard_configuration_fails_before_cleaning(guard):
    hy = W.cfg("hygiene")
    hy[GUARD_KEY] = guard
    params, failures = checks.validate("clean", W.clean_raw({"edition": "processed"}, hygiene=hy))
    assert params is None and failures
