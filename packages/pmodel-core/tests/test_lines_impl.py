# SPDX-License-Identifier: Apache-2.0
"""lines 단위 시험(S2-A) — A20 수용 시험은 test-engineer 몫."""

import pytest
from pmodel_core import lines as L

TJ = {
    "model": {"type": "BPE", "vocab": {"a": 0}},
    "added_tokens": [{"id": 5, "content": "<s>", "special": True}],
    "version": "1.0",
    "truncation": {"max_length": 9},
}


def enc_cp(s):
    return [ord(c) for c in s]


def enc_kr_split(s):
    """한글 음절만 다르게 자르는 가짜 토크나이저(ASCII·한자·구두점·이모지는 같음)."""
    return [ord(c) + 1 if 0xAC00 <= ord(c) <= 0xD7A3 else ord(c) for c in s]


def test_probe_categories_cover_scripts():
    cats = set(L.PROBE_CATEGORIES)
    assert {"hangul", "hanja", "fullwidth_punct", "emoji"} <= cats
    assert any(ord(c) > 0xFFFF for c in L.PROBE_CATEGORIES["emoji"])


def test_tokenizer_line_rules():
    a = L.tokenizer_line(tokenizer_json=TJ, special_token_ids={"bos": 1, "eos": 2}, encode=enc_cp)
    assert a == L.tokenizer_line(
        tokenizer_json={**TJ, "version": "2", "truncation": None},
        special_token_ids={"eos": 2, "bos": 1},
        encode=enc_cp,
    )
    assert a != L.tokenizer_line(
        tokenizer_json=TJ, special_token_ids={"bos": 1, "eos": 2}, encode=enc_kr_split
    )
    assert a != L.tokenizer_line(
        tokenizer_json=TJ, special_token_ids={"bos": 1, "eos": 3}, encode=enc_cp
    )
    with pytest.raises(ValueError):
        L.tokenizer_line(tokenizer_json=TJ, special_token_ids={}, encode=lambda s: ["x"])


def test_chat_line():
    a = L.chat_line(template="{{x}}", kwargs={"enable_thinking": False}, render_rules_version=1)
    assert a != L.chat_line(
        template="{{x}}", kwargs={"enable_thinking": True}, render_rules_version=1
    )
    assert a.startswith("sha256:")
    with pytest.raises(ValueError):
        L.chat_line(template="", kwargs={}, render_rules_version=1)
