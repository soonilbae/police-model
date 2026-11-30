# SPDX-License-Identifier: Apache-2.0
"""판정기 §42.11의 합성 전용 명령."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/ops/judge_gemma_repro.py"


def test_judge_selftest(tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--selftest"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_missing_approved_inputs(tmp_path):
    """가짜 저장소에서 기본 명령을 호출한다. 결측을 실패 점수 0으로 처리하면 안 된다."""
    import shutil

    assert SCRIPT.is_file(), SCRIPT.name
    script = tmp_path / "scripts/ops" / SCRIPT.name
    script.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, script)
    (tmp_path / "output").mkdir()
    recipe = tmp_path / "recipes/police"
    (recipe / "config").mkdir(parents=True)
    (recipe / "config/decision.yaml").write_text(
        "experiments:\n  gemma_repro:\n    success:\n"
        "      exam_rel_gain_min: 0.125\n      general_rel_drop_max: 0.0625\n"
    )
    report = tmp_path / "report.json"
    result = subprocess.run(
        [sys.executable, "-I", str(script), "--json", str(report)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 3, result.stderr or result.stdout
