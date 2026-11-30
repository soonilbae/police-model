# SPDX-License-Identifier: Apache-2.0
"""sft §42.2·§42.8 — 합성 산출의 턴 끝을 디스크에서 다시 센다."""

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_sft import chat, checks
from pmodel_sft.params import SftParams

GEMMA = "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4"
QWEN = "a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8"


@pytest.mark.parametrize(
    ("key", "ending", "head"),
    [(QWEN, "<|im_end|>", b""), (GEMMA, "<turn|>", b"<|channel>thought\n<channel|>")],
)
def test_template_bytes(key, ending, head):
    entry = chat.marks_table()["entries"][key]
    assert entry["turn_end"] == ending
    assert entry.get("gen_head_extra", "").encode() == head


def test_exported_turn_end_recount(tmp_path, monkeypatch):
    # 가중치 유한성은 별도 검사다. 이 고정물은 토크나이저와 생성 설정만 내보낸다.
    monkeypatch.setattr(
        "pmodel_sft._vendor.pmodel_train.determinism.finite_problems", lambda *args, **kwargs: []
    )
    model = tmp_path / "model"
    tokenizer = tmp_path / "tokenizer"
    model.mkdir()
    tokenizer.mkdir()
    (tmp_path / "checkpoint.json").write_text(
        json.dumps(
            {
                "training": {
                    "kind": "sft",
                    "method": "full",
                    "template": {
                        "official_sha256": GEMMA,
                        "marks_ref": chat.marks_ref(),
                    },
                },
            }
        )
    )
    (tokenizer / "tokenizer.json").write_text(
        json.dumps(
            {
                "model": {"vocab": {"<turn|>": 106}},
                "added_tokens": [{"id": 106, "content": "<turn|>", "special": True}],
            }
        )
    )
    (tokenizer / "tokenizer_config.json").write_text(
        json.dumps({"added_tokens_decoder": {"106": {"content": "<turn|>", "special": True}}})
    )
    (model / "config.json").write_text('{"eos_token_id": 1}')
    source = tmp_path / "source"
    shutil.copytree(model, source / "model")
    shutil.copytree(tokenizer, source / "tokenizer")
    (source / "checkpoint.json").write_text("{}")
    params = SftParams.model_construct()
    config = model / "generation_config.json"
    for eos, expected in [([1, 106], False), ([1], True), ([106, 1], False)]:
        config.write_text(json.dumps({"eos_token_id": eos}))
        problems = checks.final_problems(tmp_path, params, None, source, source)
        assert any("sft.turn_end_eos" in problem for problem in problems) == expected, problems


def test_qwen_changed_head_rejected(monkeypatch):
    entries = {QWEN: {"turn_end": "<|im_end|>", "gen_head_extra": " "}}
    monkeypatch.setattr(chat, "marks_table", lambda: {"entries": entries})
    with pytest.raises(AssertionError):
        test_template_bytes(QWEN, "<|im_end|>", b"")
