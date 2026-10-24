# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""ingest 시험 공통 준비(test-engineer). workspace 가 sync 되지 않아도 돌게 경로를 넣는다."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[2]
for p in (_HERE, _ROOT / "packages/pmodel-testing/src", _HERE.parent / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ingest_golden_lib as G  # noqa: E402

# 기대값(expected/)·fixture corpus·그 생성기 make_fixtures.py 는 git 밖(실제 원천 발췌, D2-0059 ③)이라 없는 기계가 있다. 시험 모듈이 수집 시점에
# 기대값을 읽어 매개변수를 만들므로, 수집 전에 한 번 낡음·없음을 확인해 다시 만든다(세션 도중에는 만들지 않음).
G.ensure_fixture_corpus()


@pytest.fixture(scope="session")
def fixture_corpus() -> Path:
    c = G.ensure_fixture_corpus()
    if c is None:
        pytest.skip(
            "실제 원천 발췌 fixture 를 만들 수 없는 기계(생성기·원천은 git 제외, D2-0059 ③) — 합성 시험만 돈다"
        )
    return c


@pytest.fixture(scope="session")
def types_toml() -> Path:
    return _ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"


@pytest.fixture(scope="session")
def tool_doc() -> dict:
    import tomllib

    with open(_HERE.parent / "tool.toml", "rb") as f:
        return tomllib.load(f)


@pytest.fixture(scope="session")
def full_run(tmp_path_factory, fixture_corpus):
    """fixture corpus 전체로 register 한 번(세 원천). 여러 시험이 같은 산출물을 읽는다."""
    base = tmp_path_factory.mktemp("full")
    r = G.run_register(fixture_corpus, base / "out", base / "work")
    return {"proc": r, "out": base / "out", "work": base / "work", "corpus": fixture_corpus}


# ── 순수 합성 fixture(계약 판 3, D2-0059 ③ — 커밋 대상은 생성기 fixtures/make_synthetic.py 뿐) ─────────────────


@pytest.fixture(scope="session")
def synth_corpus(tmp_path_factory) -> Path:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "make_synthetic", _HERE / "fixtures" / "make_synthetic.py"
    )
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    return mk.build(tmp_path_factory.mktemp("synthetic") / "corpus")


@pytest.fixture(scope="session")
def synth_expect() -> dict:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "make_synthetic", _HERE / "fixtures" / "make_synthetic.py"
    )
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    return mk.EXPECT


@pytest.fixture(scope="session")
def synth_base(tmp_path_factory, synth_corpus):
    """합성 corpus 를 저장소 레시피(recipes/police) 그대로 한 번 등록(세 원천). 기준 산출물."""
    base = tmp_path_factory.mktemp("synth_base")
    r = G.run_register(synth_corpus, base / "out", base / "work")
    return {"proc": r, "out": base / "out", "work": base / "work", "corpus": synth_corpus}
