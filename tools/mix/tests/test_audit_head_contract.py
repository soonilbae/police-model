# SPDX-License-Identifier: Apache-2.0
"""mix §15.8 — 합성 audit을 반영한 토큰 수와 독립 재검사를 확인한다."""

import json
from array import array

import census_fixture as CF
import pytest
from pmodel_mix import binidx, census, checks

SOURCE = "chat_template_head"


def world(root, patch, prefix, *, processor=False):
    original_dir = CF.tiny_tokenizer_dir
    original_audit = CF.X.tokline.build_audit

    def tokenizer(dest, **kwargs):
        dest = original_dir(dest, **kwargs)
        config = dest / "tokenizer_config.json"
        config.write_text(
            json.dumps({**json.loads(config.read_bytes()), "bos_token": {"content": "<|pad|>"}})
        )
        return dest

    def audit(*args, **kwargs):
        return {**original_audit(*args, **kwargs), "bos_prefix": prefix}

    patch.setattr(CF, "tiny_tokenizer_dir", tokenizer)
    patch.setattr(CF.X.tokline, "build_audit", audit)
    return CF.World(root, bos=processor)


@pytest.mark.parametrize(
    ("prefix", "processor"),
    [
        ({"source": SOURCE, "prefix_ids": []}, False),
        ({"source": SOURCE, "prefix_ids": [0]}, False),
        ({"source": SOURCE, "prefix_ids": [1]}, True),
        ({"source": "empty_string", "prefix_ids": [1]}, False),
    ],
)
def test_invalid_boundary(tmp_path, monkeypatch, prefix, processor):
    w = world(tmp_path, monkeypatch, prefix, processor=processor)
    rc, status, err = CF.run_count(w.out, tmp_path / "count", w.params(num_workers=1), name="count")
    assert rc == 2, (rc, status, err)
    assert status["error_type"] == "input_invalid"
    assert "inputs.boundary_recheck" in {f["item"] for f in status["failures"]}


@pytest.mark.parametrize("role", ["binidx", "census"])
def test_audit_prefix_and_recount(tmp_path, monkeypatch, role):
    prefix = [1, 1]
    w = world(tmp_path, monkeypatch, {"source": SOURCE, "prefix_ids": prefix})
    if role == "binidx":
        rc, status, err = CF.run_cpt(w, tmp_path / "run")
    else:
        rc, status, err = CF.run_count(w.out, tmp_path / "run", w.params(num_workers=1))
    assert rc == 0, (status, err)
    artifact = w.out / status[role]
    file = artifact / ("blend.json" if role == "binidx" else "census.json")
    record = json.loads(file.read_bytes())
    section = record if role == "binidx" else record["tokenizer"]
    assert section["bos_prefix_ids"] == prefix
    if role == "binidx":
        assert sum(ds["docs"] for ds in record["datasets"]) > 0
        for ds in record["datasets"]:
            _, index = binidx.read_index(artifact / (ds["path"] + ".idx"))
            raw = array("i")
            raw.frombytes((artifact / (ds["path"] + ".bin")).read_bytes())
            for ptr, size in zip(index["pointers"], index["lengths"], strict=True):
                doc = list(raw[ptr // 4 : ptr // 4 + size])
                assert doc[:2] == prefix and doc.count(1) == 2
    else:
        totals = record["totals"]
        assert totals["docs_kept"] > 0
        assert totals["tokens_kept"] == totals["tokens_text"] + 3 * totals["docs_kept"]
    verify = checks.postcheck if role == "binidx" else census.postcheck
    assert verify(artifact, out=w.out) == []
    section["bos_prefix_ids"] = []
    file.write_text(json.dumps(record))
    expected = "binidx.bos_prefixed" if role == "binidx" else "census.tokenizer_line"
    assert expected in {name for name, _ in verify(artifact, out=w.out)}


def stale_output(tmp_path, role):
    """옛 출력 내부의 수와 접두가 서로 맞아도, 입력 audit이 달라지면 탈락한다."""
    w = CF.World(tmp_path)
    if role == "binidx":
        rc, status, err = CF.run_cpt(w, tmp_path / "run")
        verify, expected = checks.postcheck, "binidx.bos_prefixed"
    else:
        rc, status, err = CF.run_count(w.out, tmp_path / "run", w.params(num_workers=1))
        verify, expected = census.postcheck, "census.tokenizer_line"
    assert rc == 0, err
    artifact = w.out / status[role]
    assert verify(artifact, out=w.out) == []
    config = w.tok_art / "tokenizer/tokenizer_config.json"
    config.write_text(json.dumps({**json.loads(config.read_bytes()), "bos_token": "<|pad|>"}))
    audit = w.tok_art / "tokenizer-audit.json"
    audit.write_text(
        json.dumps(
            {
                **json.loads(audit.read_bytes()),
                "bos_prefix": {
                    "source": SOURCE,
                    "prefix_ids": [1, 1],
                },
            }
        )
    )
    return artifact, w.out, verify, expected


@pytest.mark.parametrize("role", ["binidx", "census"])
def test_stale_output_rechecked(tmp_path, role):
    artifact, out, verify, expected = stale_output(tmp_path, role)
    assert expected in {name for name, _ in verify(artifact, out=out)}


def test_rule_disabled(tmp_path, monkeypatch):
    artifact, out, verify, expected = stale_output(tmp_path, "binidx")
    monkeypatch.setattr(checks, "bos_prefix_ids", lambda artifact: [])
    findings = verify(artifact, out=out)
    assert findings == []
    with pytest.raises(AssertionError, match="binidx.bos_prefixed"):
        assert expected in {name for name, _ in findings}
