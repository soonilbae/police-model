# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — 재현성(T-23)·재개: 같은 입력·같은 명령 두 번 = 세 산출물의 content_id 가 같고, 같은 out 에서 다시 돌리면 아무것도 새로 만들지 않는다.
아홉 원천 모두 표본 실행으로(승인 값이 필요 없는 길).
"""

from __future__ import annotations

import json

import pytest
import v16_lib as X
from test_v16_lock import CASES


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rrep") / "recipe")


@pytest.mark.parametrize("key", list(CASES))
def test_same_input_twice_gives_same_content_ids_and_rerun_reuses(recipe, tmp_path, key):
    build, pre = CASES[key]
    corpus = X.put(tmp_path / "corpus", build(recipe))
    a = X.ok(X.run(recipe, key, corpus, sample=pre, tag="a"))
    b = X.ok(X.run(recipe, key, corpus, sample=pre, tag="b"))
    assert set(a.arts) == {"raw", "text", "qa"} and X.content_ids(a) == X.content_ids(b), (
        "같은 입력을 두 번 돌렸더니 content_id 가 다름(결정적이지 않음)"
    )
    again = X.ok(X.run(recipe, key, corpus, sample=pre, out=a.out, tag="a2"))
    assert "재사용 3/3(새로 만든 것 없음)" in again.proc.stdout, again.proc.stdout[-600:]
    assert X.content_ids(again) == X.content_ids(a)


@pytest.mark.parametrize(
    "key", ["aihub_civil", "aihub_tech_multisession", "aihub_national_archives"]
)
def test_tiny_sample_says_its_full_run_estimate_is_not_reliable(recipe, tmp_path, key):
    """읽은 행이 1000 에 못 미치는 표본의 전체 실행 예상은 「믿기 어렵습니다」(한 파일 = 한 행인 원천의 `files:N` 표본이 특히 — D2-0276). status.sample.json 의 run_estimate.reliable 도 거짓."""
    build, pre = CASES[key]
    r = X.ok(X.run(recipe, key, X.put(tmp_path / "corpus", build(recipe)), sample=pre))
    st = json.loads(
        (r.out / "_runs" / "register" / key / "status.sample.json").read_text(encoding="utf-8")
    )
    assert (
        st["run_estimate"]["reliable"] is False and st["run_estimate"]["wall_seconds"] is not None
    )
    assert "믿기 어렵습니다" in r.proc.stdout, r.proc.stdout[-500:]
