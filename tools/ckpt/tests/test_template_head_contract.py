# SPDX-License-Identifier: Apache-2.0
"""ckpt §14.8 — 가짜 허브에서 반입한 두 산출을 파일 경계에서 확인한다."""

import hashlib
import json
import os
import shutil
import subprocess

import ckpt_fx as FX
import gate_fx as GX
import pytest
from test_ckpt_chain import Chain

BOS = "<|endoftext|>"
PREFIX = [256, 256]
SOURCE = "chat_template_head"
HEAD = "{{ bos_token ~ bos_token if messages == [{'role':'user','content':''}] and not add_generation_prompt else '' }}x{{ bos_token }}"


def read(path):
    return json.loads(path.read_bytes())


@pytest.fixture
def import_tiny(tmp_path, fxm, monkeypatch):
    chain = Chain(tmp_path, tmp_path / "out", tmp_path / "cache", tmp_path, monkeypatch)
    chain.out.mkdir()
    relative = GX.REPO_QWEN.replace("/", "--") + "/" + GX.REV_QWEN
    snap = tmp_path / "remote" / relative
    shutil.copytree(fxm / "remote" / relative, snap)

    def run(template, kind="instruct", pre=None):
        config = snap / "tokenizer_config.json"
        config.write_text(
            json.dumps(
                {
                    **read(config),
                    "bos_token": BOS,
                    "tokenizer_class": "PreTrainedTokenizerFast",
                    "chat_template": template,
                }
            )
        )
        rc, status = chain.fetch(
            "sample", GX.REPO_QWEN, GX.REV_QWEN, kind=kind, chat_template="from_tokenizer"
        )
        assert rc == 0, status
        run_dir = tmp_path / "import"
        result = GX.run_ckpt(
            "import",
            chain.params("sample"),
            chain.out,
            run_dir,
            chain.cache,
            outputs={"checkpoint": "ck", "tokenizer": "tok"},
            pre=pre,
        )
        return result, FX.status(run_dir), chain.out

    return run


def assert_head(status, out):
    checkpoint = out / status["checkpoint"]
    assert read(checkpoint / "checkpoint.json")["bos"] == {
        "prefix_ids": PREFIX,
        "source": SOURCE,
        "conflict": False,
        "add_bos_token": False,
    }
    for role in ("checkpoint", "tokenizer"):
        assert read(out / status[role] / "tokenizer-audit.json")["bos_prefix"] == {
            "prefix_ids": PREFIX,
            "source": SOURCE,
        }


def test_rendered_head(import_tiny):
    result, status, out = import_tiny(HEAD)
    assert result.returncode == 0, status
    assert_head(status, out)


def test_renderer_disabled(import_tiny):
    pre = (
        "from transformers import PreTrainedTokenizerBase; "
        "PreTrainedTokenizerBase.apply_chat_template = lambda *a, **kw: 'x'"
    )
    result, status, out = import_tiny(HEAD, pre=pre)
    assert result.returncode == 0, status
    with pytest.raises(AssertionError):
        assert_head(status, out)


@pytest.mark.parametrize(
    ("kind", "template"),
    [
        ("instruct", "x{{ bos_token }}"),
        ("base", "{{ raise_exception('호출 금지') }}"),
    ],
)
def test_legacy_record(import_tiny, kind, template):
    result, status, out = import_tiny(template, kind)
    assert result.returncode == 0, status
    checkpoint = (out / status["checkpoint"] / "checkpoint.json").read_bytes()
    assert (
        b'  "bos": {\n    "add_bos_token": false,\n    "conflict": false,'
        b'\n    "prefix_ids": []\n  },'
    ) in checkpoint
    audit_sha = {
        "base": "66e9dddd658cb2422903a185a26034844041ecf6e7ff876ad3d9f728c92c6adf",
        "instruct": "f2f312854ad34e84968cbc797f3006145f2570fac1f7ac5d3d8771e678d22378",
    }
    for role in ("checkpoint", "tokenizer"):
        audit = out / status[role] / "tokenizer-audit.json"
        assert hashlib.sha256(audit.read_bytes()).hexdigest() == audit_sha[kind]


def test_broken_template(import_tiny):
    result, status, _ = import_tiny("{{ raise_exception('합성 오류') }}")
    assert result.returncode != 0
    assert status["error_type"] == "model_roundtrip_failed"
    assert "채팅 틀 머리 렌더 실패" in json.dumps(status, ensure_ascii=False) + result.stderr


@pytest.mark.parametrize("role", ["checkpoint", "tokenizer"])
def test_postcheck_spurious_audit(import_tiny, role, tmp_path):
    result, status, out = import_tiny("x{{ bos_token }}")
    assert result.returncode == 0, status
    artifact = out / status[role]

    def verify():
        return subprocess.run(
            [str(FX.TRAIN_PY), "-m", "pmodel_ckpt", "postcheck", str(artifact)],
            env={
                **os.environ,
                "HF_HUB_CACHE": str(tmp_path / "cache"),
                "HF_HUB_OFFLINE": "1",
                "CUDA_VISIBLE_DEVICES": "",
                "PYTHONPATH": str(FX.ROOT / "tools/ckpt/src"),
            },
            capture_output=True,
            text=True,
            timeout=60,
        )

    clean = verify()
    assert clean.returncode == 0, clean.stderr
    audit = artifact / "tokenizer-audit.json"
    audit.write_text(
        json.dumps(
            {
                **read(audit),
                "bos_prefix": {
                    "prefix_ids": PREFIX,
                    "source": SOURCE,
                },
            }
        )
    )
    bad = verify()
    assert bad.returncode != 0
    diagnostic = bad.stdout + bad.stderr
    if role == "checkpoint":
        assert "ckpt.forward_recomputes" in diagnostic
    else:
        assert "bos_prefix" in diagnostic or "BOS" in diagnostic
