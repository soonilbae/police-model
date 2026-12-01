"""sft §42.2의 단턴·다턴 접두와 응답 가림을 합성 토크나이저로 검증한다."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


def run_case(script, name, directory):
    root = Path(__file__).resolve().parents[3]
    python = os.environ.get("PMODEL_TRAIN_PYTHON") or next(
        (
            str(p / "envs/train-hf/bin/python")
            for p in (root, *root.parents)
            if (p / "envs/train-hf/bin/python").is_file()
        ),
        sys.executable,
    )
    # 격리된 CPU 환경에는 pytest가 필요 없다. 생성 함수와 상수만 불러온다.
    result = subprocess.run(
        [
            python,
            "-I",
            "-c",
            "import sys,json,runpy; from pathlib import Path; "
            "sys.path.insert(0,sys.argv[1]); "
            "f=runpy.run_path(sys.argv[2]); print(json.dumps(f[sys.argv[4]](Path(sys.argv[3]))))",
            str(root / "tools/sft/src"),
            str(Path(__file__).with_name(script)),
            str(directory),
            name,
        ],
        env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "HF_HUB_OFFLINE": "1"},
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    return run_case(
        "synthetic_prefix_cases.py", "render_cases", tmp_path_factory.mktemp("tokenizer")
    )


def test_merged_weights_on_disk(tmp_path):
    run_case("synthetic_merge_case.py", "merge_case", tmp_path)


@pytest.mark.parametrize("name", ["single", "system", "multi"])
def test_response_ids_and_labels(cases, name):
    assert cases[name] == [None, True, True, True]


@pytest.mark.parametrize("name", ["single", "system", "multi"])
def test_missing_head_rejected(cases, name):
    assert cases[name + "_disabled"][1] == "template_not_prefix"
