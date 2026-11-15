# SPDX-License-Identifier: Apache-2.0
"""장부 재생 동등성 종단(엔진 설계 §E9.2 단계 1 ①②·§E9.5) — 기준 장부를 도구 CLI 의 `replay` 엔진으로 다시 돌려 기준과 같은지.

도구 CLI 를 하위 프로세스로 직접 부른다(spine 의 `pmodel run` 이 아님). 소켓 연결을 막은 채 돌고, 새 산출은 임시 샌드박스에만 쓴다.
output/ 장부가 없는 기계에서는 건너뜀(GE45). 오래 걸려 기본 묶음에서는 빠진다(slow)."""

from __future__ import annotations

import json
import re
import subprocess
import sys

import pytest
from conftest import REPO, baseline_dirs
from pmodel_gen.testing import replay_diff as RD

pytestmark = pytest.mark.slow


def _tool_python() -> str:
    for py in (sys.executable, "/DATA/police-model/envs/gen-engine/bin/python"):
        r = subprocess.run(
            [py, "-c", "import pydantic, yaml, zstandard, httpx"], capture_output=True, check=False
        )
        if r.returncode == 0:
            return py
    pytest.skip("생성 엔진 의존 넷(pydantic·yaml·zstandard·httpx)이 있는 파이썬이 없음")


@pytest.mark.parametrize("tool", ["qagen"])
def test_replaying_the_baseline_ledger_reproduces_it(tool, tmp_path, capsys):
    b = baseline_dirs(tool)
    rc = RD.main(
        [
            "--tool",
            tool,
            "--python",
            _tool_python(),
            "--work",
            str(tmp_path / "w"),
            "--units",
            str(b["units"]),
            "--pieces",
            str(b["pieces"]),
            "--repo",
            str(REPO),
        ]
    )
    assert rc == 0, capsys.readouterr().out[-3000:]
    rep = json.loads((tmp_path / "w" / "report.json").read_text(encoding="utf-8"))
    assert rep["sent_zero"] is True and rep["call_key_same"] == rep["calls_total"] > 1000
    assert rep["call_key_set_same"] and rep["unit_status_same"]
    for k in ("calls_lines", "units_lines", "pieces_lines"):
        assert rep[k]["diff_lines"] == 0, (k, rep[k]["paths"])
    assert rep["units_json"]["extra_allowed"] and set(rep["units_json"]["diff_paths"]) <= {
        "inputs[len]"
    }
    assert rep["measures"]["differing"] == {} and rep["pieces_measures"]["differing"] == {}
    cm = rep["calls_measure"]
    assert cm["new"]["sent"] == 0 and cm["new"]["cached_reuse"] == cm["base"]["sent"]


def test_rephrase_pack_214_breaks_strict_replay_only_at_a_judge_cell(tmp_path, capsys):
    """다르게쓰기 묶음 판 2.14(판정 = 문장 맞대기 — D2-0486 ①, 엔진 설계 §E9.10 (마) 회차 4)는 판정 요청을 바꾸므로 판 2.13 기준 장부의 엄격 재생은
    더 성립하지 않는다(의도된 변화). 대신 멈춤이 **판정·망침 칸**에서 나야 한다 — 생성 칸에서 멈추면 생성 요청까지 바뀐 것(회귀).
    판정 열쇠가 판정 비교 aligned 갈래 기록과 같은지는 관대 재생으로 따로 확인했다(docs/tools/rephrase.md 「판정 방식 비교 회차 4 메모」)."""
    b = baseline_dirs("rephrase")
    rc = RD.main(
        [
            "--tool",
            "rephrase",
            "--python",
            _tool_python(),
            "--work",
            str(tmp_path / "w"),
            "--units",
            str(b["units"]),
            "--pieces",
            str(b["pieces"]),
            "--repo",
            str(REPO),
        ]
    )
    log = (tmp_path / "w" / "run.log").read_text(encoding="utf-8")
    assert rc != 0 and "replay_miss" in log, capsys.readouterr().out[-3000:]
    cells = set(re.findall(r"칸=(\S+)", log))
    assert cells and cells <= {"judge", "probe"}, cells
