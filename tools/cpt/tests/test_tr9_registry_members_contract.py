"""§15.42 네 목록을 읽어서 필수 이름과 사본 사이의 갈림을 확인한다."""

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
    for statement in ast.parse((ROOT / path).read_bytes()).body:
        if isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            if any(isinstance(t, ast.Name) and t.id == "FUSED_LOSS_MODEL_TYPES" for t in targets):
                value = statement.value
                if (
                    isinstance(value, ast.Call)
                    and isinstance(value.func, ast.Name)
                    and value.func.id in {"frozenset", "set"}
                ):
                    (value,) = value.args
                return set(ast.literal_eval(value))
    pytest.fail(f"{path} 구조 목록 없음")


def check(registries):
    for path, names in registries.items():
        assert REQUIRED <= names, f"{path} 필수 이름 누락 {sorted(REQUIRED - names)}"
        assert names == registries[FILES[0]], f"{path} 정본과 갈림"


def test_shipped_registries():
    check({path: registry(path) for path in FILES})


@pytest.mark.parametrize("path", FILES)
def test_missing_member(monkeypatch, path):
    registries = dict.fromkeys(FILES, frozenset(REQUIRED))
    check(registries)
    monkeypatch.setitem(registries, path, REQUIRED - {"qwen3"})
    with pytest.raises(AssertionError, match="필수 이름 누락"):
        check(registries)
