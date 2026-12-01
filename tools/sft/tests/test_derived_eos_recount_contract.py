"""§42.8 파일 없는 출처의 턴 끝을 산출에서 다시 세는 시험."""

import hashlib
import json
from pathlib import Path

import pytest
from pmodel_sft import chat, checks
from pmodel_sft._vendor.pmodel_train import determinism
from pmodel_sft.params import ArtRef, SftParams


GEMMA = "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4"


@pytest.fixture
def export(tmp_path, monkeypatch):
    source, final = tmp_path / "source", tmp_path / "final"
    for root in (source, final):
        (root / "model").mkdir(parents=True)
        (root / "tokenizer").mkdir()
        (root / "model/config.json").write_text('{"eos_token_id":1}')
        vocab = {f"t{i}": i for i in range(106)}
        vocab["<turn|>"] = 106
        vocabulary = {
            "version": "1.0",
            "model": {"type": "WordLevel", "vocab": vocab, "unk_token": "t0"},
            "added_tokens": [{"id": 106, "content": "<turn|>", "special": True,
                              "single_word": False, "lstrip": False, "rstrip": False,
                              "normalized": False}],
        }
        (root / "tokenizer/tokenizer.json").write_text(json.dumps(vocabulary))
        meta = {"declaration": {"chat_template": "from_tokenizer", "thinking": {}}}
        if root == final:
            meta["training"] = {"method": "full", "template": {"official_sha256": GEMMA}}
        (root / "checkpoint.json").write_text(json.dumps(meta))
    ref = ArtRef.model_construct(content_id="f" * 64, path="synthetic", ref="synthetic")
    params = SftParams.model_construct(init=ref, records=ref)
    monkeypatch.setattr(determinism, "finite_problems", lambda *args, **kwargs: [])

    def verify(ids, missing):
        (final / "model/generation_config.json").write_text(json.dumps({"eos_token_id": ids}))
        problems = checks.final_problems(final, params, None, source, source)
        found = any(p.startswith("sft.turn_end_eos:") for p in problems)
        assert found == missing, f"끝 목록 {ids}의 턴 끝 재검사 결과 {found}"

    return verify


@pytest.mark.parametrize("ids,missing", [([1, 106], False), ([1, 50], True)])
def test_recount_after_export_edit(export, ids, missing):
    export(ids, missing)


def test_disabled_recount_is_detected(export, monkeypatch):
    original = checks.final_problems

    def without_recount(*args):
        return [p for p in original(*args) if not p.startswith("sft.turn_end_eos:")]

    monkeypatch.setattr(checks, "final_problems", without_recount)
    with pytest.raises(AssertionError, match=r"끝 목록 \[1, 50\]"):
        export([1, 50], True)


def verify_qwen_golden():
    official = "a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8"
    entry = chat.marks_table()["entries"][official]
    contents = (Path(chat.RULES_DIR) / entry["marked_file"]).read_bytes()
    expected = "822f3d46ed9ae8e37e2f1ae588702aeccf8210f79a5732b0c5e9b3fa907e9267"
    assert hashlib.sha256(contents).hexdigest() == expected, "Qwen 표시 틀 지문 불일치"


def test_qwen_golden_and_changed_byte(tmp_path, monkeypatch):
    verify_qwen_golden()
    files = chat.marks_table()
    filename = next(row["marked_file"] for row in files["entries"].values()
                    if row["turn_end"] == "<|im_end|>")
    (tmp_path / filename).write_bytes((Path(chat.RULES_DIR) / filename).read_bytes() + b" ")
    monkeypatch.setattr(chat, "RULES_DIR", tmp_path)
    monkeypatch.setattr(chat, "marks_table", lambda: files)
    with pytest.raises(AssertionError, match="Qwen 표시 틀 지문 불일치"):
        verify_qwen_golden()
