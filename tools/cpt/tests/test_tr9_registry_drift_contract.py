# SPDX-License-Identifier: Apache-2.0
"""cpt §15.42 — 네 손실 경로를 가져오기 없이 대조한다."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PATHS = (
    "packages/pmodel-train/src/pmodel_train/lossfn.py",
    "tools/cpt/src/pmodel_cpt/engines/lossfn.py",
    "tools/cpt/src/pmodel_cpt/_vendor/pmodel_train/lossfn.py",
    "tools/sft/src/pmodel_sft/_vendor/pmodel_train/lossfn.py",
)
REQUIRED = {"qwen3", "gemma4", "gemma4_text", "gemma4_unified_text"}


def registry(path):
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "FUSED_LOSS_MODEL_TYPES" for t in targets):
                value = node.value
                if isinstance(value, ast.Call):
                    assert isinstance(value.func, ast.Name) and value.func.id in {
                        "set",
                        "frozenset",
                    }
                    value = value.args[0]
                return set(ast.literal_eval(value))
    pytest.fail("융합 손실 목록 없음")


def check(paths):
    origin = registry(paths[0])
    assert REQUIRED <= origin, REQUIRED - origin
    for path in paths[1:]:
        assert registry(path) == origin, path


def test_registered_paths():
    check([ROOT / path for path in PATHS])


@pytest.mark.parametrize("index", range(4))
def test_removed_member(tmp_path, monkeypatch, index):
    paths = [tmp_path / str(i) for i in range(4)]
    for path in paths:
        path.write_text(f"FUSED_LOSS_MODEL_TYPES = {sorted(REQUIRED)!r}")
    check(paths)
    read = Path.read_bytes

    def missing(path):
        if path == paths[index]:
            return b"FUSED_LOSS_MODEL_TYPES = ['qwen3', 'gemma4', 'gemma4_text']"
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", missing)
    with pytest.raises(AssertionError):
        check(paths)
