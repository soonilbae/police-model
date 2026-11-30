# SPDX-License-Identifier: Apache-2.0
"""지시학습 §42.11·§42.17 합성 자기 시험과 입력 경계의 음성 대조."""

import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[3] / "scripts/ops/judge_gemma_repro.py"


def run_selftest(tmp_path, change):
    # 격리된 자식에서만 합성 JSON 역직렬화를 바꾼다.
    return subprocess.run(
        [sys.executable, "-I", __file__, str(SCRIPT), change],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("change", ["original", "policy", "missing", "ignore_stop"])
def test_evcond_selftest(tmp_path, change):
    assert SCRIPT.is_file(), SCRIPT.name
    result = run_selftest(tmp_path, change)
    if change != "original":
        assert "합성 조건 변경" in result.stderr, result.stderr
    if change in {"missing", "ignore_stop"}:
        assert result.returncode != 0, "변경된 조건에서도 자기 시험이 통과함"
    else:
        assert result.returncode == 0, result.stderr + result.stdout


if __name__ == "__main__":
    script, mode = sys.argv[1:]
    original = json.loads

    def decode(*args, **kwargs):
        document = original(*args, **kwargs)
        if isinstance(document, dict):
            conditions = document.get("eval.determinism")
            if isinstance(conditions, dict) and "batch_invariant" in conditions:
                if mode == "policy":
                    conditions.pop("batch_invariant_policy", None)
                    conditions.pop("batch_invariant_reason", None)
                elif mode == "ignore_stop":
                    if "turn_end_stop" not in conditions:
                        return document
                    del conditions["turn_end_stop"]
                elif mode == "missing":
                    del conditions["batch_invariant"]
                if mode != "original":
                    print("합성 조건 변경", file=sys.stderr)
        return document

    json.loads = decode
    sys.argv = [script, "--selftest"]
    runpy.run_path(script, run_name="__main__")
