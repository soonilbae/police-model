"""§42.2 표시 틀의 출력 바이트와 응답 범위를 합성 다턴 기록으로 대조한다."""

import json
import os
import subprocess
from pathlib import Path


RULES = Path(__file__).resolve().parents[1] / "src/pmodel_sft/rules"
GEMMA = "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4"
HEAD = b"<|channel>thought\n<channel|>"


def marks():
    table = json.loads((RULES / "tpl_marks_v2.json").read_bytes())

    return table["entries"]


def test_generation_heads(monkeypatch):
    import pytest

    rows = marks()
    (qwen,) = (row for key, row in rows.items() if key.startswith("a55ee1b1"))
    assert qwen.get("gen_head_extra", "").encode() == b""
    row = rows[GEMMA]
    assert row["turn_end"] == "<turn|>"

    def check():
        assert row.get("gen_head_extra", "").encode() == HEAD, "생성 머리 바이트 불일치"

    check()
    monkeypatch.delitem(row, "gen_head_extra")
    with pytest.raises(AssertionError, match="생성 머리 바이트 불일치"):
        check()


def render(template):
    from transformers.utils.chat_template_utils import render_jinja_template

    messages = [
        {"role": role, "content": content}
        for role, content in zip(
            ("user", "assistant", "user", "assistant"), ("갑", "을", "병", "정"), strict=True
        )
    ]
    rendered, spans = render_jinja_template(
        conversations=[messages],
        chat_template=template,
        return_assistant_tokens_mask=True,
        bos_token="<bos>",
        enable_thinking=False,
    )
    return rendered, spans


def assert_spans(result):
    rendered, spans = result
    (full,) = rendered
    (marked,) = spans
    assert [full[a:b].encode() for a, b in marked] == ["을<turn|>".encode(), "정<turn|>".encode()]
    assert full.endswith("정<turn|>\n")


def train_python():
    if path := os.environ.get("PMODEL_TRAIN_HF_PYTHON"):
        return path
    return next(
        parent / "envs/train-hf/bin/python"
        for parent in RULES.parents
        if (parent / "envs/train-hf/bin/python").is_file()
    )


def test_marked_turns(monkeypatch):
    import pytest

    template = (RULES / "tpl_marks-ae53464b.jinja").read_text()

    def evaluate(source):
        result = subprocess.run(
            [
                str(train_python()),
                "-I",
                "-c",
                "import runpy,sys,json; f=runpy.run_path(sys.argv[1]); "
                "print(json.dumps(f['render'](sys.stdin.read())))",
                __file__,
            ],
            input=source,
            text=True,
            capture_output=True,
            timeout=45,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    fixtures = {"template": template}
    assert_spans(evaluate(fixtures["template"]))
    import re

    monkeypatch.setitem(
        fixtures, "template", re.sub(r"{%-?\s*(?:end)?generation\s*-?%}", "", template)
    )
    with pytest.raises(AssertionError):
        assert_spans(evaluate(fixtures["template"]))


def recount(tmp_path):
    """성공 측정값을 고정하고 디스크의 끝 목록만 훼손한다."""
    import sys

    sys.path[:0] = [str(RULES.parents[1]), str(RULES.parents[4] / "packages/pmodel-core/src")]
    from pmodel_sft import checks
    from pmodel_sft.params import SftParams

    params = SftParams.model_validate(
        {
            "records": {
                "ref": "x",
                "path": "<output>/x",
                "content_id": "merkle:sha256:" + "a" * 64,
            },
            "init": {"ref": "y", "path": "<output>/y", "content_id": "merkle:sha256:" + "b" * 64},
            "lr": 2e-5,
            "epochs": 2,
            "records_per_step": 16,
            "seq_len": 128,
            "seed": 0,
            "gpu_memory_gb": 80,
            "schedule": {"warmup_share": 0.03, "decay": "linear", "floor_share": 0},
        }
    )

    def write(path, obj):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj))

    source = tmp_path / "source"
    artifact = tmp_path / "final"
    for directory in (source, artifact):
        write(directory / "model/config.json", {"eos_token_id": 1, "bos_token_id": 2})
        from tokenizers import Tokenizer
        from tokenizers.models import WordLevel
        from transformers import PreTrainedTokenizerFast

        backend = Tokenizer(
            WordLevel(
                {"<unk>": 0, **{f"t{i}": i for i in range(1, 106)}, "<turn|>": 106},
                unk_token="<unk>",
            )
        )
        PreTrainedTokenizerFast(
            tokenizer_object=backend, additional_special_tokens=["<turn|>"]
        ).save_pretrained(directory / "tokenizer")
        write(
            directory / "checkpoint.json",
            {
                "bos": {"prefix_ids": [2]},
                "training": {
                    "method": "full",
                    "template": {"official_sha256": GEMMA, "marks_ref": "tpl-marks-2"},
                },
            },
        )
    write(artifact / "logs/template_source.json", {"turn_end_id": 106, "turn_end": "<turn|>"})
    write(artifact / "measures.json", {"sft.merge_roundtrip": {"eos_ok": True}})
    config = artifact / "model/generation_config.json"

    def eos_problems():
        return [
            p
            for p in checks.final_problems(artifact, params, None, source, source)
            if "sft.turn_end_eos" in p
        ]

    write(config, {"eos_token_id": [1, 106]})
    original = eos_problems()
    write(config, {"eos_token_id": [1]})
    corrupted = eos_problems()
    assert original == [], original
    assert corrupted, "끝 목록에서 106을 지웠으나 사후 검사가 통과함"


def test_exported_eos_recount(tmp_path):
    result = subprocess.run(
        [
            str(train_python()),
            "-I",
            "-c",
            "import runpy,sys,pathlib; runpy.run_path(sys.argv[1])['recount'](pathlib.Path(sys.argv[2]))",
            __file__,
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stderr.splitlines()[-1]
