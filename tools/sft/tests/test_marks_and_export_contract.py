"""sft §42.2·5·8의 틀 표, 결정 조건 정체, 내보낸 끝 토큰 계약."""

import hashlib
import json
from pathlib import Path

import pytest
from pmodel_sft import chat, checks
from pmodel_sft._vendor.pmodel_train import determinism
from pmodel_sft.params import ArtRef, SftParams

QWEN = "a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8"
GEMMA = "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4"
QWEN_MARKED = "822f3d46ed9ae8e37e2f1ae588702aeccf8210f79a5732b0c5e9b3fa907e9267"


def test_qwen_marked_bytes():
    entry = chat.marks_table()["entries"][QWEN]
    marked = Path(chat.RULES_DIR, entry["marked_file"]).read_bytes()
    assert hashlib.sha256(marked).hexdigest() == QWEN_MARKED, "Qwen 표시 틀 바이트 변경"
    assert entry.get("gen_head_extra", "") == ""
    assert entry["turn_end"] == "<|im_end|>"


def test_gemma_generation_head():
    entries = chat.marks_table()["entries"]
    assert GEMMA in entries
    assert entries[GEMMA]["gen_head_extra"] == "<|channel>thought\n<channel|>"
    assert entries[GEMMA]["turn_end"] == "<turn|>"
    assert chat.marks_ref().split(":")[0] == "tpl-marks-2"


def test_qwen_detects_changed_template(tmp_path, monkeypatch):
    entry = chat.marks_table()["entries"][QWEN]
    filename = entry["marked_file"]
    original = Path(chat.RULES_DIR, filename).read_bytes()
    (tmp_path / filename).write_bytes(original + b"\n")
    monkeypatch.setattr(chat, "RULES_DIR", tmp_path)
    monkeypatch.setattr(chat, "marks_table", lambda: {"entries": {QWEN: entry}})
    with pytest.raises(AssertionError, match="Qwen 표시 틀 바이트 변경"):
        test_qwen_marked_bytes()


def parameter_input():
    ref = {
        "content_id": "merkle:sha256:" + "a" * 64,
        "ref": "synthetic",
        "path": "<output>/synthetic",
    }
    return dict(
        records=ref,
        init=ref,
        lr=0.0001,
        epochs=1,
        records_per_step=2,
        schedule=dict(warmup_share=0.1, decay="cosine", floor_share=0.0),
        seq_len=64,
        seed=1,
        gpu_memory_gb=8,
    )


@pytest.mark.parametrize("command", ["preflight", "train", "train-part"])
@pytest.mark.parametrize(
    ("devices", "mode", "valid"),
    [
        (1, "bitwise", True),
        (1, "tolerance", False),
        (2, "tolerance", True),
    ],
)
def test_kernel_mode_precheck(tmp_path, command, devices, mode, valid):
    params = dict(parameter_input(), kernel_determinism=mode, num_gpus=devices)
    if command == "preflight":
        params["gpu_peak_tflops"] = 312.0
    plan = checks.precheck(params, tmp_path, command=command)
    invalid = [f for f in plan.failures if f.error == "param_invalid"]
    assert bool(invalid) == (not valid), invalid
    if valid:
        assert plan.params is not None
    else:
        assert any("kernel_determinism" in f.message for f in invalid)


def test_kernel_identity():
    defaults = SftParams.model_validate(dict(parameter_input(), num_gpus=2))
    strict = defaults.model_copy(update={"kernel_determinism": "bitwise"})
    relaxed = defaults.model_copy(update={"kernel_determinism": "tolerance"})
    for digest in (checks.params_digest, checks.pilot_digest):
        assert digest(defaults) == digest(strict)
        assert digest(relaxed) != digest(strict)
    assert checks.resolved_body(defaults, "final") == checks.resolved_body(strict, "final")


def test_export_recounts_eos(tmp_path, monkeypatch):
    source = tmp_path / "source"
    artifact = tmp_path / "final"
    for root in (source, artifact):
        (root / "model").mkdir(parents=True)
        (root / "tokenizer").mkdir()
        for filename, data in {
            "checkpoint.json": {"training": {"method": "full"}},
            "model/config.json": {"eos_token_id": 1},
            "model/generation_config.json": {"eos_token_id": [1, 106]},
        }.items():
            (root / filename).write_text(json.dumps(data))

    # 이 시험의 관찰 대상은 생성 설정이다. 가중치 유한성 검사는 별도 대역으로 둔다.
    monkeypatch.setattr(determinism, "finite_problems", lambda *args, **kwargs: [])
    ref = ArtRef.model_construct(content_id="f" * 64, path="synthetic", ref="synthetic")
    params = SftParams.model_construct(init=ref, records=ref)

    def eos_problems():
        problems = checks.final_problems(artifact, params, None, source, source)
        return [p for p in problems if p.startswith("checkpoint.eos_preserved:")]

    assert eos_problems() == []
    (artifact / "model/generation_config.json").write_text('{"eos_token_id":[1]}')
    assert eos_problems(), "사후 검사가 디스크에서 사라진 끝 토큰 106을 잡아야 합니다"


@pytest.mark.parametrize("origin", ["source", "init"])
def test_export_bos_matches_template_source(tmp_path, monkeypatch, origin):
    ref = ArtRef.model_construct(content_id="f" * 64, path="synthetic", ref="synthetic")
    params = SftParams.model_construct(init=ref, chat_source=ref, records=ref)
    monkeypatch.setattr(determinism, "finite_problems", lambda *args, **kwargs: [])
    for folder, tag in (("source", "source"), ("init", "init"), ("final", origin)):
        root = tmp_path / folder
        (root / "model").mkdir(parents=True)
        (root / "tokenizer").mkdir()
        (root / "checkpoint.json").write_text(
            json.dumps(
                {
                    "bos": {"prefix_ids": [2], "source": tag},
                    "declaration": {"chat_template": "from_tokenizer", "thinking": {}},
                    "training": {"method": "full"},
                }
            )
        )
        (root / "model/config.json").write_text("{}")
        (root / "model/generation_config.json").write_text('{"eos_token_id":[1,106]}')
    problems = checks.final_problems(
        tmp_path / "final", params, None, tmp_path / "init", tmp_path / "source"
    )
    carry = [p for p in problems if p.startswith("sft.template_carried:")]
    assert bool(carry) == (origin != "source"), carry
