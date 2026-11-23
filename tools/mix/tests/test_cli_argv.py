# SPDX-License-Identifier: Apache-2.0
"""spine 실행기가 만드는 명령 줄 그대로 모든 mix 실행 명령이 파싱되는가(mix.md §37).

결함: 판 7·9 에 더한 sft·sft-instruct-start·blend·rl 파서가 runner 가 늘 넘기는 `--corpus-dir` 를 몰라
`pmodel run blend_main` 이 argparse 끝 코드 2(`unrecognized arguments`)로 멈췄다. cpt·count 만 받았다.

자는 둘: ① runner.py 의 argv 조립 문장에서 `--` 인자 이름을 읽어(spine 이 인자를 더하면 이 시험이 먼저 깸)
레시피의 mix 단계 명령과 tool.toml commands 전부를 build_parser 로 파싱 ② 실제 `python -m pmodel_mix` 를 띄워
argparse 를 넘어 도구 자신의 분류된 오류(param_invalid)까지 가는지.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pmodel_core.runner as runner_mod
import pytest
import yaml
from pmodel_mix import cli

REPO = Path(__file__).resolve().parents[3]
TOOL_TOML = REPO / "tools" / "mix" / "tool.toml"
RECIPE = REPO / "recipes" / "police" / "recipe.yaml"


def _runner_flags() -> tuple[list[str], str]:
    """runner.py 의 `argv = [py, "-m", ..., plan.command, ...]` 문장과 submit 줄에서 인자 이름을 읽는다."""
    src = Path(runner_mod.__file__).read_text(encoding="utf-8")
    m = re.search(r"argv = \[py, \"-m\".*?\]\n", src, re.S)
    assert m, (
        "runner.py 에서 도구 argv 조립 문장을 찾지 못함 — spine 이 바뀌었으면 이 시험의 자를 고칠 것"
    )
    flags = re.findall(r'"(--[a-z-]+)"', m.group(0))
    assert "--params" in flags and "--out" in flags, flags
    sub = re.search(r'\["(--precheck-only)"\] \* precheck_only', src)
    assert sub, "runner.py 에서 시작 전 검사 인자를 찾지 못함"
    return flags, sub.group(1)


def _spine_argv(command: str, tmp: Path, *, precheck: bool) -> list[str]:
    flags, pre = _runner_flags()
    vals = {
        "--params": str(tmp / "params.json"),
        "--out": str(tmp / "out"),
        "--run-dir": str(tmp / "run"),
        "--corpus-dir": str(tmp / "corpus"),
    }
    argv = [command]
    for f in flags:
        argv += [f, vals.get(f, str(tmp / f.strip("-")))]
    return argv + [pre] * precheck


def _tool_commands() -> list[str]:
    return list(tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))["tool"]["commands"])


def _recipe_commands() -> set[str]:
    stages = (yaml.safe_load(RECIPE.read_text(encoding="utf-8")) or {}).get("stages") or {}
    return {
        str(st.get("command"))
        for st in stages.values()
        if isinstance(st, dict) and st.get("tool") == "mix"
    }


def test_recipe_mix_commands_are_declared_and_registered():
    declared = set(_tool_commands())
    used = _recipe_commands()
    assert used, "레시피에 mix 단계가 없음 — 자가 비었음"
    assert used <= declared, sorted(used - declared)
    assert set(cli.RUN_COMMANDS) == declared, (sorted(cli.RUN_COMMANDS), sorted(declared))


@pytest.mark.parametrize("precheck", [False, True], ids=["run", "precheck_only"])
@pytest.mark.parametrize("command", _tool_commands())
def test_every_command_parses_spine_argv(command: str, precheck: bool, tmp_path: Path):
    a = cli.build_parser().parse_args(_spine_argv(command, tmp_path, precheck=precheck))
    assert a.command == command
    assert a.func is cli.cmd_run
    assert a.corpus_dir == str(tmp_path / "corpus")
    assert a.precheck_only is precheck


def test_negative_control_missing_corpus_dir_is_rejected(tmp_path: Path):
    """음성 대조: 공통 인자에서 --corpus-dir 를 빼면 같은 argv 가 argparse 끝 코드 2 로 거부된다."""
    ap = cli.argparse.ArgumentParser(prog="neg")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("blend")
    for f in ("--params", "--out", "--run-dir"):
        p.add_argument(f, required=True)
    p.add_argument("--precheck-only", action="store_true")
    with pytest.raises(SystemExit) as e:
        ap.parse_args(_spine_argv("blend", tmp_path, precheck=False))
    assert e.value.code == 2


@pytest.mark.parametrize("command", _tool_commands())
def test_module_entry_passes_argparse(command: str, tmp_path: Path):
    """실제 `python -m pmodel_mix <명령> …` — argparse 를 넘어 도구의 분류된 오류(params 파일 없음 → param_invalid)에 닿는다."""
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": ""}
    r = subprocess.run(
        [sys.executable, "-m", "pmodel_mix", *_spine_argv(command, tmp_path, precheck=False)],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    assert "unrecognized arguments" not in r.stderr, r.stderr
    assert "param_invalid" in r.stderr, r.stderr
    assert r.returncode == cli.exit_code("param_invalid")
