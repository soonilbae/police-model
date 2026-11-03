# SPDX-License-Identifier: Apache-2.0
"""정제 제외 사유의 공용 타입·소비자 경계 대조 및 모르는 사유 음성 대조."""

import importlib
import json
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
import zstandard
from pmodel_core import runner

ROOT = Path(__file__).resolve().parents[3]
REASONS = tomllib.loads(
    (ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text()
)["types"]["clean_text_jsonl"]["enums"]["exclude_reason"]


@pytest.mark.parametrize("tool", ["derive", "pbench", "mix"])
@pytest.mark.parametrize("reason", [*REASONS, None, "unknown_reason"])
def test_clean_exclude_reason_boundary(tmp_path, tool, reason):
    module = importlib.import_module(f"pmodel_{tool}.typechecks")
    copied = module.LABEL_EXCLUDE if tool == "mix" else module.CLEAN_EXCLUDE
    assert set(copied) == set(REASONS)
    record = {
        "id": "synthetic:1",
        "source": "synthetic",
        "text": "합성 문서입니다.",
        "metadata": {
            "render": {"dialect": "md-v1", "renderer": "synthetic", "version": "2"},
            "triage": {"flags": [], "exclude_reason": None},
        },
        "labels": {
            "quality_bucket": "unjudged",
            "relevance_tier": "U",
            "exclude_reason": reason,
            "pii": {"rules": "pii-1", "masked": {}},
        },
        "attributes": {},
        "page_spans": [],
    }
    docs = tmp_path / "documents"
    docs.mkdir()
    (docs / "shard_000000.jsonl.zst").write_bytes(
        zstandard.ZstdCompressor().compress((json.dumps(record) + "\n").encode())
    )
    measures = {"prep.tables_by_outcome_tables": {"box_kept": 0}}
    (tmp_path / "measures.json").write_text(json.dumps(measures))
    if tool == "mix":
        errors = {
            key
            for key, _ in module.text_family_problems(
                tmp_path, clean=True, id_fields=[], measures=measures
            )
        }
    else:
        errors = set(module.check("clean_text_jsonl", tmp_path))
    assert ("labels.enums" in errors) == (reason == "unknown_reason")
    if reason != "unknown_reason":
        assert not errors


@pytest.mark.parametrize("tool", ["derive", "pbench", "mix"])
@pytest.mark.parametrize(
    "version,kept,valid",
    [(1, 0, True), (2, 0, True), (2, 1, False), (2, None, False), (2, -1, False), (2, "0", False)],
)
def test_box_measure_versions_and_negative_controls(tmp_path, tool, version, kept, valid):
    test_clean_exclude_reason_boundary(tmp_path, tool, None)
    module = importlib.import_module(f"pmodel_{tool}.typechecks")
    measures = (
        {"prep.box_tables": {"kept": {"config_keep": kept}}}
        if version == 1
        else {"prep.tables_by_outcome_tables": {"box_kept": kept}}
    )
    (tmp_path / "measures.json").write_text(json.dumps(measures))
    if tool == "mix":
        errors = {
            key
            for key, _ in module.text_family_problems(
                tmp_path, clean=True, id_fields=[], measures=measures
            )
        }
    else:
        errors = set(module.check("clean_text_jsonl", tmp_path))
    assert ("table.box_normalized" not in errors) == valid


def test_pbench_compatibility_keeps_existing_contract_four_outputs_valid():
    spec = tomllib.loads((ROOT / "tools/pbench/tool.toml").read_text())
    old = {"contract_version": 4, "source_digest": "before", "params": {"purpose": "study"}}
    new = {**old, "source_digest": "after"}
    decl = SimpleNamespace(compatible_from=spec["compat"]["compatible_from"])
    assert runner._compat_why(decl, old, new)
    assert runner._compat_why(decl, old, {**new, "params": {"purpose": "other"}}) is None
