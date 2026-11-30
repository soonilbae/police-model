# SPDX-License-Identifier: Apache-2.0
"""공용 엔진 판 9의 구조 목록과 실제 손실·기울기 계약."""

import ast
import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
FILES = [
    ROOT / path / "lossfn.py"
    for path in (
        "packages/pmodel-train/src/pmodel_train",
        "tools/cpt/src/pmodel_cpt/engines",
        "tools/cpt/src/pmodel_cpt/_vendor/pmodel_train",
        "tools/sft/src/pmodel_sft/_vendor/pmodel_train",
    )
]


def model_types(source):
    tree = ast.parse(source)
    (value,) = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "FUSED_LOSS_MODEL_TYPES" for t in node.targets)
    ]
    return set(ast.literal_eval(value))


def test_lists():
    sources = [path.read_text() for path in FILES]

    def compare(rows):
        expected, *copies = map(model_types, rows)
        for copy in copies:
            assert copy == expected, "융합 손실 구조 목록 불일치"

    compare(sources)
    original = FILES[0].read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    for vendor in FILES[2:]:
        header, checksum, body = vendor.read_bytes().split(b"\n", 2)
        assert header == b"# vendored from: packages/pmodel-train/src/pmodel_train/lossfn.py"
        assert checksum == f"# sha256: {digest}".encode() and body == original

    for i, source in enumerate(sources):
        names = model_types(source)
        names.remove("gemma4_unified_text")
        changed = sources.copy()
        changed[i] = f"FUSED_LOSS_MODEL_TYPES = {sorted(names)!r}"
        with pytest.raises(AssertionError, match="구조 목록 불일치"):
            compare(changed)


ARCHES = sorted(model_types(FILES[0].read_text()))
MODULES = ["pmodel_train", "pmodel_sft._vendor.pmodel_train", "pmodel_cpt._vendor.pmodel_train"]


@pytest.fixture(scope="module")
def measurements():
    # 격리 작업 사본은 본 저장소 아래(.claude/worktrees/…)에 있어 envs/ 가 위쪽 — 뿌리와 그 위 폴더에서 찾음
    python = os.environ.get("PMODEL_TRAIN_HF_PYTHON") or next(
        (
            d / "envs/train-hf/bin/python"
            for d in (ROOT, *ROOT.parents)
            if (d / "envs/train-hf/bin/python").is_file()
        ),
        ROOT / "envs/train-hf/bin/python",
    )
    if not Path(python).is_file():
        pytest.skip("학습 시험 환경 없음")
    result = subprocess.run(
        [
            str(python),
            "-I",
            str(Path(__file__).with_name("tr9_identity.py")),
            json.dumps(MODULES),
            json.dumps(ARCHES),
        ],
        text=True,
        capture_output=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize("arch", ARCHES)
@pytest.mark.parametrize("module", MODULES)
def test_identity(arch, module, measurements, record_property):
    row = measurements[module][arch]
    record_property("측정", json.dumps(row, ensure_ascii=False))
    clean, broken = row["정상"], row["손상"]
    for key in ("loss_rel_fused", "grad_rel_fused", "loss_rel_hf_vs_sum", "grad_rel_hf_vs_sum"):
        assert clean[key] <= 1e-5, (key, clean)
    assert min(broken["loss_rel_fused"], broken["grad_rel_fused"]) > 1e-5, broken
