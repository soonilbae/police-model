# SPDX-License-Identifier: Apache-2.0
"""D2-0371: gate-char removals win over the block guard (synthetic text only)."""

from __future__ import annotations

import pytest
from test_normalize_block_guard_r1 import W
from test_normalize_guard_r2 import output
from test_prep_v2_dev import _cx, clean_text


@pytest.mark.parametrize("bad", ["\u00ad", "\u200b", "\ufeff", "\x01", "\ufffd"])
def test_invisible_char_before_date_is_removed_even_if_list_head_appears(bad):
    out = output(bad + "2012. 10. 22. 촬영  Ａ")
    assert out.rec["text"] == "2012. 10. 22. 촬영 A"
    assert not sum(out.gate.chars.values())
    assert out.st["normalize_forced_lines"] == 1
    assert out.st["normalize_reverted_lines"] == 0


def test_forced_removal_counts_lines_once_and_keeps_other_lines_free():
    out = output("앞 줄\n\u00ad#  제목\n\u200b- 항목 \u00ad끝\n보통 \u00ad줄")
    assert out.rec["text"] == "앞 줄\n# 제목\n- 항목 끝\n보통 줄"
    assert not sum(out.gate.chars.values())
    assert out.st["normalize_forced_lines"] == 2


def test_optional_normalization_without_forced_char_is_still_refused():
    out = output("１．  항목", synthetic_map=True)
    assert out.rec["text"] == "１． 항목"
    assert out.st["normalize_reverted_lines"] == 1
    assert out.st["normalize_forced_lines"] == 0


def test_forced_removal_may_expose_earlier_mapping_and_is_counted():
    # Mapping ran while the invisible char was the line head; removal then exposes the list.
    out = output("\u00ad１．  항목", synthetic_map=True)
    assert out.rec["text"] == "1. 항목"
    assert out.st["normalize_forced_lines"] == 1
    assert not sum(out.gate.chars.values())


MD = {"render": {"dialect": "md-v1", "renderer": "synthetic", "version": "1"}}
FENCE = "본문\n```\n닫히지 않은 울타리"


def _run(rate):
    hy = W.cfg("hygiene")
    hy["gate_fail_drop_max_rate"] = rate
    return _cx({"edition": "processed"}, hygiene=hy)[0]


def test_forced_fence_is_not_hidden_and_only_that_document_is_dropped():
    # Removal is applied; the unclosed fence is caught by the md-v1 dialect check.
    out = clean_text(_run(0.001), "``\u200b`", "synthetic:r4f", **MD)
    assert out.dropped == "hygiene_gate_failed"
    assert out.st["gate_dropped_chars.dialect"] == 1


def test_gate_failure_drops_only_that_document_when_rate_configured():
    run = _run(0.001)
    assert clean_text(run, FENCE, "synthetic:r4drop", **MD).dropped == "hygiene_gate_failed"
    assert clean_text(run, "본문 정상", "synthetic:r4ok", **MD).dropped is None
    # Non-md-v1 render is not dialect-checked (same condition as the output typecheck).
    assert clean_text(run, FENCE, "synthetic:r4raw").dropped is None
    assert clean_text(_run(None), FENCE, "synthetic:r4old", **MD).dropped is None
