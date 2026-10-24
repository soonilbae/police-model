# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001 — 한글 문장
"""pdf2md smoke(tool.toml [smoke] — 합성 raw_files → convert(engine = fake)를 하위 프로세스로, max_seconds 60).

tiny = 배선 검증이지 품질 주장이 아니다. 네트워크는 이 프로세스(pytest-socket)와 도구(netblock sitecustomize) 둘 다 막힌다.
"""

from __future__ import annotations

import time
import tomllib

import pdf2md_te_lib as L
from pmodel_testing import md_docs_oracle as O

SMOKE = ["two_column", "mixed_10p", "drm"]


def test_smoke_convert_fake_engine(tmp_path):
    t0 = time.monotonic()
    corpus, out, ref, ents = L.make_input(tmp_path, SMOKE)
    run = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    took = time.monotonic() - t0
    assert run.rc == 0 and run.art is not None, str(run)
    rep = O.check_md_docs(run.art, L.TYPES_TOML)
    assert not O.failures(rep), O.failures(rep)
    recs = L.records(run.art)
    assert len(recs) == len(SMOKE)
    assert recs[f"raw:{ents['drm']['rel']}"]["triage"]["exclude_reason"] == "encrypted"
    assert not (tmp_path / "run_netblock.log").exists(), "네트워크 시도가 있었다"
    budget = tomllib.loads((L.TOOL / "tool.toml").read_text(encoding="utf-8"))["smoke"][
        "max_seconds"
    ]
    print(f"smoke {took:.1f}s / 예산 {budget}s")
    assert took <= budget, f"smoke {took:.1f}s > tool.toml [smoke] max_seconds {budget}"
