# SPDX-License-Identifier: Apache-2.0
"""계약 기반 사전 생성 CLI 경계와 결정성; 승인 표시는 임시 합성 산출에만 쓴다."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys

import prep_v2_world as W
import pytest
from pmodel_core import manifest as mf


def source(tmp_path, *, source_name="synth_train", rights=None, extra=()):
    (tmp_path / "pmodel.toml").write_text('recipe = "police"\noutput_dir = "output"\n')
    out = tmp_path / "output"
    art = W.text_art(
        out,
        "synthetic",
        source_name,
        [
            W.text_doc("synthetic:keep", "가상낱말 가상낱말 가상낱말 가상낱말 가상낱말"),
            W.text_doc("synthetic:excluded", "제외낱말 제외낱말 제외낱말 제외낱말 제외낱말"),
        ]
        + list(extra),
        rights=rights,
    )
    alias = {
        "aliases": [
            {
                "alias": "approved",
                "revoked": False,
                "content_id": mf.read_manifest(art)["content_id"],
            }
        ]
    }
    (art.parent / "_aliases.json").write_text(json.dumps(alias))
    return art


def build(tmp_path, art, name="dict.tsv"):
    params = tmp_path / (name + ".params.json")
    params.write_text(
        json.dumps(
            {
                "inputs": [str(art)],
                "exclude_ids": ["synthetic:excluded"],
                "min_frequency": W.cfg("page_join")["min_frequency"],
            }
        )
    )
    dest = tmp_path / name
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "pmodel_prep",
            "build-join-dictionary",
            "--params",
            str(params),
            "--destination",
            str(dest),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return proc, dest


def test_cli_dictionary_deterministic_exclusion_and_provenance(tmp_path):
    art = source(tmp_path)
    one, dest = build(tmp_path, art)
    assert one.returncode == 0, one.stderr
    two, dest2 = build(tmp_path, art, "second.tsv")
    assert two.returncode == 0, two.stderr
    assert dest.read_bytes() == dest2.read_bytes()
    body = dest.read_text()
    assert "가상낱말\t5\n" in body and "제외낱말" not in body
    assert body.startswith("# total_tokens=")
    provs = list(tmp_path.glob("*provenance*.json"))
    assert provs, "사전 옆 provenance 필요"
    prov = json.loads(provs[0].read_text())
    encoded = json.dumps(prov)
    assert mf.read_manifest(art)["content_id"] in encoded
    assert hashlib.sha256((art / "manifest.json").read_bytes()).hexdigest() in encoded
    assert hashlib.sha256(dest.read_bytes()).hexdigest() in encoded


def test_cli_same_bytes_reuse_and_different_destination_bytes_preserved(tmp_path):
    art = source(tmp_path)
    first, dest = build(tmp_path, art)
    assert first.returncode == 0, first.stderr
    before = dest.read_bytes()
    modified_time = dest.stat().st_mtime_ns
    second, _ = build(tmp_path, art)
    assert second.returncode == 0, second.stderr
    assert dest.read_bytes() == before
    assert dest.stat().st_mtime_ns == modified_time
    altered = before + b"# synthetic negative control\n"
    dest.write_bytes(altered)
    rejected, _ = build(tmp_path, art)
    assert rejected.returncode == 2 and "input_invalid" in rejected.stdout
    assert dest.read_bytes() == altered


@pytest.mark.parametrize(
    "problem", ["unapproved", "revoked", "deny_train", "eval_source", "tampered", "arbitrary"]
)
def test_cli_rejects_untrusted_input_before_dictionary(tmp_path, problem):
    rights = dict.fromkeys(mf.RIGHT_ACTIONS, "allow")
    if problem == "deny_train":
        rights["train"] = "deny"
    art = source(
        tmp_path,
        source_name="police_exam_2026" if problem == "eval_source" else "synth_train",
        rights=rights,
    )
    aliases = art.parent / "_aliases.json"
    if problem == "unapproved":
        aliases.unlink()
    elif problem == "revoked":
        data = json.loads(aliases.read_text())
        data["aliases"][0]["revoked"] = True
        aliases.write_text(json.dumps(data))
    elif problem == "tampered":
        shard = next((art / "documents").glob("*.zst"))
        shard.write_bytes(shard.read_bytes() + b"tampered")
    elif problem == "arbitrary":
        art = tmp_path / "corpus"
        art.mkdir()
    proc, dest = build(tmp_path, art)
    assert proc.returncode == 2 and "input_invalid" in proc.stdout and not dest.exists()


@pytest.mark.parametrize(
    "mark",
    [
        {"labels": {"exclude_reason": "excluded_from_train"}},
        {"triage": {"exclude_reason": "eval_only"}},
        {"metadata": {"triage": {"exclude_reason": "eval_only"}}},
        {"train_policy": "deny"},
        {"labels": {"train_policy": "exclude_doc"}},
        {"attributes": {"pmodel__prep__reserved_doc": [[0, 4, 1.0]]}},
    ],
)
def test_dictionary_training_excluded_rows_not_counted(tmp_path, mark):
    rec = W.text_doc("synthetic:blocked", "차단낱말 차단낱말 차단낱말 차단낱말 차단낱말")
    rec.update(mark)
    art = source(tmp_path, extra=[rec])
    proc, dest = build(tmp_path, art)
    assert proc.returncode == 0, proc.stderr
    assert "차단낱말" not in dest.read_text()
