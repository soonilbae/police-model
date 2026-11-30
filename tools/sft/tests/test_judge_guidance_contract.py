# SPDX-License-Identifier: Apache-2.0
"""§42.11 합성 승인 산출로 실제 표준 출력과 끝 코드를 대조한다."""

import subprocess
import sys

import pytest
import yaml
from test_gemma_judge_contract import SCRIPT


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    # 자기 시험의 첫 합성 자료를 보존한다. 실제 출력 루트는 열지 않는다.
    target = tmp_path_factory.mktemp("judge") / "fixture"
    program = """
import runpy, shutil, sys, tempfile
from pathlib import Path
script, target = sys.argv[1:]
cleanup = tempfile.TemporaryDirectory.cleanup
def preserve(self):
    root = Path(self.name)
    if (root / 'recipe.yaml').is_file() and not Path(target).exists():
        shutil.copytree(root, target)
    cleanup(self)
tempfile.TemporaryDirectory.cleanup = preserve
sys.argv = [script, '--selftest']
runpy.run_path(script, run_name='__main__')
"""
    subprocess.run(
        [sys.executable, "-I", "-c", program, SCRIPT, target],
        cwd=target.parent,
        check=True,
        capture_output=True,
        timeout=30,
    )
    return target


def run_judge(synthetic, tmp_path, code):
    config = yaml.safe_load((synthetic / "decision.yaml").read_bytes())
    if code == 2:
        config["experiments"]["gemma_repro"]["success"]["exam_rel_gain_min"] = 0.5
    decision = tmp_path / "decision.yaml"
    decision.write_text(yaml.safe_dump(config))
    output = synthetic / "output" if code != 3 else tmp_path / "empty"
    output.mkdir(exist_ok=True)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            SCRIPT,
            "--arms",
            "b0",
            "--recipe",
            synthetic / "recipe.yaml",
            "--config",
            decision,
            "--output-root",
            output,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == code, result.stderr
    return result.stdout + result.stderr


@pytest.mark.parametrize("code", [0, 2, 3])
def test_next_action(synthetic, tmp_path, code):
    report = run_judge(synthetic, tmp_path, code)
    if code == 3:
        assert any(word in report for word in ("pmodel ", "python3 ", "uv run ")), report
    else:
        assert any("다음" in line and len(line.split()) > 2 for line in report.splitlines()), report


def test_table_legend(synthetic, tmp_path):
    report = run_judge(synthetic, tmp_path, 0)
    assert "상대" in report and "%p" in report and ("퍼센트포인트" in report or "차이" in report), (
        report
    )


def test_boundary_result(synthetic, tmp_path, monkeypatch):
    def require_scores():
        report = run_judge(synthetic, tmp_path, 0)
        assert "66.00%" in report and "63.00%" in report and "b0 성공" in report

    require_scores()
    with monkeypatch.context() as patch:
        original = subprocess.run

        def omit_scores(*args, **kwargs):
            result = original(*args, **kwargs)
            result.stdout = result.stdout.replace("66.00%", "")
            return result

        patch.setattr(subprocess, "run", omit_scores)
        with pytest.raises(AssertionError):
            require_scores()
