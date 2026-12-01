"""§15.42 네 목록을 가져오기 없이 대조한다."""

import ast
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
FILES = (
    "packages/pmodel-train/src/pmodel_train/lossfn.py",
    "tools/cpt/src/pmodel_cpt/engines/lossfn.py",
    "tools/cpt/src/pmodel_cpt/_vendor/pmodel_train/lossfn.py",
    "tools/sft/src/pmodel_sft/_vendor/pmodel_train/lossfn.py",
)
REQUIRED = {"qwen3", "gemma4", "gemma4_text", "gemma4_unified_text"}


def members(path):
    for stmt in ast.parse(path.read_bytes()).body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            if any(isinstance(t, ast.Name) and t.id == "FUSED_LOSS_MODEL_TYPES" for t in targets):
                value = stmt.value
                if isinstance(value, ast.Call):
                    value = value.args[0]
                return set(ast.literal_eval(value))
    pytest.fail(f"{path.name}에 구조 목록이 없습니다")


def verify(paths):
    reference = members(paths[0])
    assert REQUIRED <= reference, f"정본에서 빠진 이름 {sorted(REQUIRED - reference)}"
    for path in paths[1:]:
        assert members(path) == reference, f"{path} 구조 목록 불일치"


def test_shipped_registries():
    verify([ROOT / name for name in FILES])


@pytest.mark.parametrize("changed", range(4))
def test_removed_name_is_detected(tmp_path, changed, monkeypatch):
    paths = [tmp_path / str(i) for i in range(4)]
    for path in paths:
        path.write_text(f"FUSED_LOSS_MODEL_TYPES = {sorted(REQUIRED)!r}")
    verify(paths)
    original = Path.read_bytes
    mutant = b"FUSED_LOSS_MODEL_TYPES = ['qwen3', 'gemma4', 'gemma4_text']"
    monkeypatch.setattr(Path, "read_bytes", lambda p: mutant if p == paths[changed] else original(p))
    with pytest.raises(AssertionError, match="빠진 이름|목록 불일치"):
        verify(paths)
