"""cpt §15.42의 네 목록을 설치 환경의 모듈을 가져오지 않고 대조한다."""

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


def registry(path):
    for node in ast.parse(path.read_bytes()).body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(isinstance(t, ast.Name) and t.id == "FUSED_LOSS_MODEL_TYPES" for t in targets):
            return set(ast.literal_eval(node.value))
    pytest.fail(f"{path.name}에 FUSED_LOSS_MODEL_TYPES 선언이 없습니다")


@pytest.mark.parametrize("name", FILES)
def test_registry_matches_engine(name):
    engine = registry(ROOT / FILES[1])
    assert engine >= REQUIRED
    assert registry(ROOT / name) == engine


def test_registry_detects_removed_name(monkeypatch):
    path = ROOT / FILES[1]
    remaining = registry(path) - {"gemma4_unified_text"}
    read_bytes = Path.read_bytes

    def removed_name(self):
        if self == ROOT / FILES[2]:
            return f"FUSED_LOSS_MODEL_TYPES = {sorted(remaining)!r}".encode()
        return read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", removed_name)
    with pytest.raises(AssertionError, match="gemma4_unified_text"):
        test_registry_matches_engine(FILES[2])
