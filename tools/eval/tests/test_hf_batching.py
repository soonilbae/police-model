# SPDX-License-Identifier: Apache-2.0
"""hf 엔진 줄 묶음(같은 프롬프트의 한 토큰 이어쓰기를 한 번에) — 줄 계획은 torch 없이, 수치 동등은 GPU 합성 모델로.

평가 문항 본문은 쓰지 않는다(토큰 id 만 합성).
"""

from __future__ import annotations

import os
import random
import subprocess
from pathlib import Path

import pytest
from pmodel_eval.engines import hf

REPO = Path(__file__).resolve().parents[3]
SRC = Path(__file__).resolve().parents[1] / "src"
SCRIPT = Path(__file__).with_name("hf_batching_gpu_script.py")


def _py() -> Path | None:
    env = os.environ.get("PMODEL_TRAIN_HF_PYTHON")
    for c in (Path(env) if env else None, REPO / "envs" / "train-hf" / "bin" / "python"):
        if c is not None and c.exists():
            return c
    return None


def test_plan_merges_same_prompt_single_token_and_covers_every_request_once() -> None:
    p, q = [1, 2, 3], [9, 8, 7, 6, 5]
    reqs = [(p, [11]), (q, [12]), (p, [13]), (p, [14, 15]), (q, []), (p, [11]), (q, [16])]
    rows = hf.plan_rows(reqs)
    seen = sorted(i for r in rows for i in r.index)
    assert seen == list(range(len(reqs)))  # 한 요청이 정확히 한 줄에
    merged = [r for r in rows if r.targets is not None]
    assert sorted((r.seq, r.index) for r in merged) == [
        ([1, 2, 3], [0, 2, 5]),
        ([9, 8, 7, 6, 5], [1, 6]),
    ]
    for r in merged:  # 프롬프트 줄: seq = 프롬프트, 대상 = 요청의 이어쓰기 한 토큰(요청 번호 순)
        assert r.prompt_len == len(r.seq) and r.targets == [reqs[i][1][0] for i in r.index]
    full = [r for r in rows if r.targets is None]  # 여러 토큰·빈 이어쓰기는 요청마다 전체 줄
    assert sorted(r.index[0] for r in full) == [3, 4]
    assert [r.seq for r in full if r.index == [3]] == [[1, 2, 3, 14, 15]]
    assert [(r.seq, r.prompt_len) for r in full if r.index == [4]] == [(q, 5)]


def test_plan_four_letters_become_one_row_and_rows_are_length_sorted_deterministic() -> None:
    rng = random.Random(0)
    reqs: list[tuple[list[int], list[int]]] = []
    for _ in range(30):
        p = [rng.randrange(10, 99) for _ in range(rng.randrange(3, 50))]
        reqs += [(p, [t]) for t in (21, 22, 23, 24)]
    rows = hf.plan_rows(reqs)
    assert len(rows) == 30  # 줄 120 → 30
    lens = [len(r.seq) for r in rows]
    assert lens == sorted(lens)  # 길이순
    assert hf.plan_rows(reqs) == rows  # 같은 입력 → 같은 계획
    ties = [r for r in rows if len(r.seq) == lens[0]]
    assert [r.index[0] for r in ties] == sorted(r.index[0] for r in ties)  # 같은 길이는 요청 순


def test_plan_same_prompt_apart_in_order_is_still_merged() -> None:
    a, b = [1, 2], [3, 4, 5]
    rows = hf.plan_rows([(a, [7]), (b, [7]), (a, [8]), (b, [8])])
    assert sorted(r.index for r in rows) == [[0, 2], [1, 3]]


@pytest.mark.gpu
def test_gpu_numeric_equivalence_with_frozen_old_algorithm(tmp_path: Path) -> None:
    """옛(이 판 전 master) 알고리즘과 상대 1e-5 안·토큰 수·greedy 같음·고른 답 불변·두 번 돌려 바이트 같음."""
    py = _py()
    if py is None:
        pytest.skip("train-hf 파이썬 없음")
    r = subprocess.run(
        [str(py), "-I", str(SCRIPT), str(SRC), str(tmp_path / "m")],
        capture_output=True,
        text=True,
        env={**os.environ, "CUBLAS_WORKSPACE_CONFIG": ":4096:8"},
        timeout=600,
    )
    if r.returncode == 77:
        pytest.skip("GPU 없음")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert "ok worst_rel=" in r.stdout
