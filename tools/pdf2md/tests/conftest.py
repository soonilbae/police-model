# SPDX-License-Identifier: Apache-2.0
"""pdf2md 시험 공통 준비(test-engineer). 도우미(pdf2md_te_lib)·pmodel-testing 을 경로에 넣는다.

빠른 묶음 시간을 아끼려고, 합성 raw_files 전체(fixture 30개)로 convert 를 **한 번** 돌린 산출물을 세션 동안 여러 시험이 읽는다
(`full_run`). 하위 pytest 를 띄우는 음성 대조·종단 반복 실행은 slow 표시(pyproject 의 마커 설명).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for p in (_HERE, _HERE.parents[2] / "packages/pmodel-testing/src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pdf2md_te_lib as L  # noqa: E402

# 기본 실행(빠른 묶음)에 넣는 fixture — long_40p(쪽 40)는 고장 손잡이 시험에서만
FULL_SET = L.FULL_SET


@pytest.fixture(scope="session")
def full_run(tmp_path_factory):
    """FULL_SET 전부를 raw_files 하나로 convert(engine = fake). 돌려줌: dict(run, corpus, ents, records, measures, art)."""
    base = tmp_path_factory.mktemp("pdf2md_full")
    corpus, out, ref, ents = L.make_input(base, FULL_SET)
    run = L.run_convert(base, L.base_params(raw=ref), corpus=corpus, out=out)
    art = run.art
    recs = L.records(art) if art else {}
    meas = L.measures(art) if art else {}
    return {
        "run": run,
        "corpus": corpus,
        "ents": ents,
        "records": recs,
        "measures": meas,
        "art": art,
        "ref": ref,
        "base": base,
    }


@pytest.fixture
def full(full_run):
    if full_run["art"] is None:
        pytest.fail(f"전체 합성 입력 convert 가 산출물을 내지 못함:\n{full_run['run']}")
    return full_run
