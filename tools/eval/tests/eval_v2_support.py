# SPDX-License-Identifier: Apache-2.0
"""eval 판 2 시험 재료(EV-09~EV-13) — 음성 대조용 임시 사본·지연을 꽂는 실행기(가짜 엔진 경로, GPU 없이).

- 음성 대조 = `mutant_src` 가 `tools/eval/src` 를 임시 폴더에 복사해 한 곳을 일부러 깬 사본을 만들고(원본은 건드리지 않음),
  `mutant_env(src)` 의 PYTHONPATH 로 도구를 돌린다. 깨뜨린 자리가 이미 없어졌으면 바로 실패해 알림.
- 지연 꽂기: 도구 소스를 고치지 않고 하위 프로세스 시작 코드(`BOOT`)가 가짜 엔진 적재(`FakeScorer()`)·채점(`scoring.score`)·
  문항 읽기(`suitecheck.boundary_problems`)에 잠을 넣음(제품의 시험 손잡이가 아님 — env `TE_LOAD`·`TE_SCORE`·`TE_READ`).
  `python=` 자리에 `delay_python(tmp)` 가 만든 얇은 실행 파일을 넘긴다(V.run_tool 이 `-m pmodel_eval …` 을 붙여 부름).
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
EVAL_SRC = REPO / "tools/eval/src"

BOOT = r"""
import os, runpy, sys, time
from pmodel_eval import scoring, suitecheck
from pmodel_eval.engines import fake
_Fake, _score, _read = fake.FakeScorer, scoring.score, suitecheck.boundary_problems
class SlowFake(_Fake):
    def __init__(self, *a, **k):
        time.sleep(float(os.environ.get("TE_LOAD", "0")))
        super().__init__(*a, **k)
def score(*a, **k):
    time.sleep(float(os.environ.get("TE_SCORE", "0")))
    return _score(*a, **k)
def boundary_problems(*a, **k):
    time.sleep(float(os.environ.get("TE_READ", "0")))
    return _read(*a, **k)
fake.FakeScorer, scoring.score, suitecheck.boundary_problems = SlowFake, score, boundary_problems
sys.argv = ["pmodel_eval", *sys.argv[1:]]
runpy.run_module("pmodel_eval", run_name="__main__", alter_sys=True)
"""


def delay_python(tmp: Path) -> Path:
    """`V.run_tool(python=…)` 에 넘길 얇은 실행 파일 — 앞의 `-m pmodel_eval` 을 떼고 BOOT 로 도구를 띄움."""
    boot = tmp / "te_boot.py"
    boot.write_text(BOOT, encoding="utf-8")
    sh = tmp / "te_python"
    sh.write_text(f'#!/bin/sh\nshift 2\nexec "{sys.executable}" "{boot}" "$@"\n', encoding="utf-8")
    sh.chmod(sh.stat().st_mode | stat.S_IEXEC)
    return sh


def mutant_src(tmp: Path, edits: dict[str, list[tuple[str, str]]], *, name: str = "mutant") -> Path:
    """`tools/eval/src` 를 tmp/<name>/src 로 복사하고 `edits = {pmodel_eval 안 파일: [(옛 글, 새 글)]}` 를 적용. 옛 글은 정확히 한 번 있어야 함."""
    dst = tmp / name / "src"
    shutil.copytree(EVAL_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, pairs in edits.items():
        f = dst / "pmodel_eval" / rel
        text = f.read_text(encoding="utf-8")
        for old, new in pairs:
            assert text.count(old) == 1, (
                f"{rel}: 깨뜨릴 자리가 {text.count(old)}번 — 구현이 바뀜, 시험의 사본 편집을 고칠 것: {old!r}"
            )
            text = text.replace(old, new)
        f.write_text(text, encoding="utf-8")
    return dst


def mutant_env(src: Path, netblock: Path) -> dict[str, str]:
    """사본을 앞세운 PYTHONPATH(원래 harness 의 [도구 src, netblock, 기존] 순서를 따름)."""
    return {
        "PYTHONPATH": os.pathsep.join(
            [str(src), str(netblock), *filter(None, [os.environ.get("PYTHONPATH")])]
        )
    }
