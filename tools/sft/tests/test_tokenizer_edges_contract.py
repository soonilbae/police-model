"""sft §42.3·4의 접두와 병합 순서를 작은 기반·지시 짝에 대조한다."""

import json

import pytest
import sft_fx
from pmodel_sft import checks


@pytest.mark.parametrize("prefix", [[2], []], ids=["same", "old"])
def test_base_and_chat_bos_edge(tmp_path, prefix):
    model = tmp_path / "model"
    tokenizer = tmp_path / "tokenizer"
    model.mkdir()
    tokenizer.mkdir()
    vocab = {"<bos>": 2}
    (model / "config.json").write_text(json.dumps({"model_type": "qwen3", "vocab_size": 8}))
    (tokenizer / "tokenizer.json").write_text(
        json.dumps({"model": {"type": "BPE", "vocab": vocab, "merges": []}})
    )
    (tokenizer / "vocab.json").write_text(json.dumps(vocab))
    (tokenizer / "merges.txt").write_text("")
    (tokenizer / "tokenizer_config.json").write_text("{}")
    (tokenizer / "chat_template.jinja").write_text("{{ bos_token }}")
    declaration = {"chat_template": "from_tokenizer", "thinking": {"off_method": "template_kwarg"}}
    artifacts = []
    for name, ids, decl in (("init", [2], None), ("source", prefix, declaration)):
        artifact = sft_fx.make_ckpt(
            tmp_path, name=name, model_src=model, tok_src=tokenizer, declaration=decl
        )
        metadata = artifact / "checkpoint.json"
        doc = json.loads(metadata.read_bytes())
        doc["bos"] = {"prefix_ids": ids, "source": name}
        metadata.write_text(json.dumps(doc))
        artifacts.append(artifact)
    records = sft_fx.make_records(tmp_path, [sft_fx.record(1)])
    params = sft_fx.bundle(tmp_path, records, *artifacts)["params"]
    plan = checks.precheck(params, tmp_path)
    assert plan.init_meta["bos"]["prefix_ids"] == [2]
    assert plan.src_meta["bos"]["prefix_ids"] == prefix
    findings = [f.error for f in plan.failures if f.item == "edges.bos_same"]
    assert findings == ([] if prefix == [2] else ["chat_source_mismatch"])


def test_merge_order(tmp_path):
    init, source = tmp_path / "init", tmp_path / "source"
    merges = [["a", "b"], ["b", "c"]]
    for root in (init, source):
        root.mkdir()
        (root / "tokenizer.json").write_text(
            json.dumps(
                {
                    "model": {
                        "type": "BPE",
                        "merges": merges,
                        "vocab": {"a": 0, "b": 1, "c": 2, "ab": 3, "bc": 4},
                    }
                }
            )
        )
    assert not checks.tokenizer_rule_problems(init, source)
    path = source / "tokenizer.json"
    doc = json.loads(path.read_bytes())
    doc["model"]["merges"].reverse()
    path.write_text(json.dumps(doc))
    assert checks.tokenizer_rule_problems(init, source)
