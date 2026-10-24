# SPDX-License-Identifier: Apache-2.0
"""회차 4b-5 자기 시험(tool-builder 최소): origin_model 필수·허용은 origin_method 하나로 정하고(D2-0113 ⑤),
origin_parts.context = llm_permitted 인데 origin_method ≠ llm_permitted 이면 precheck 가 거절한다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

FIX = Path(__file__).resolve().parents[1] / "fixtures"
sys.path.insert(0, str(FIX))
import make_synthetic_r4b as S  # noqa: E402


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("r4b_origin")
    S.build(tmp / "corpus")
    return tmp / "corpus"


def _origin_fail(corpus: Path, tmp: Path, **over) -> list:
    from pmodel_ingest import checks  # noqa: PLC0415 — 제품 모듈을 시험 안에서 늦게 import(수집 때 실패하지 않게)

    bundle = S.params("aihub_trustbench", corpus)
    p = bundle["params"]
    for k, v in over.items():
        if v is None:
            p.pop(k, None)
        else:
            p[k] = v
    _params, fail, _info = checks.precheck(
        p,
        corpus,
        tmp / "out",
        raw_name="aihub-trustbench-raw",
        qa_name="aihub-trustbench-qa",
        source_review=bundle["source_review"],
        create_output=False,
    )
    return [f for f in fail if "origin" in f.message]


def test_baseline_passes(corpus, tmp_path):
    assert _origin_fail(corpus, tmp_path) == []


def test_parts_question_llm_does_not_allow_model(corpus, tmp_path):
    fail = _origin_fail(
        corpus,
        tmp_path,
        origin_method="human",
        origin_parts={"question": "llm_permitted"},
        origin_model="가상-모델",
    )
    assert len(fail) == 1
    f = fail[0]
    assert (f.item, f.error) == ("params.adapter_applicability", "param_not_applicable")
    assert "origin_model 은 origin_method 가" in f.message and "sources.toml" in f.message


def test_parts_question_llm_without_model_passes(corpus, tmp_path):
    assert (
        _origin_fail(
            corpus, tmp_path, origin_method="human", origin_parts={"question": "llm_permitted"}
        )
        == []
    )


def test_parts_context_llm_requires_method_llm(corpus, tmp_path):
    fail = _origin_fail(
        corpus, tmp_path, origin_method="human", origin_parts={"context": "llm_permitted"}
    )
    assert len(fail) == 1
    f = fail[0]
    assert (f.item, f.error) == ("params.adapter_applicability", "param_not_applicable")
    assert (
        "origin_parts.context = llm_permitted" in f.message
        and "sources.toml 의 그 원천 항목" in f.message
    )


def test_parts_context_prohibited_not_rejected(corpus, tmp_path):
    assert (
        _origin_fail(
            corpus, tmp_path, origin_method="human", origin_parts={"context": "llm_prohibited"}
        )
        == []
    )


def test_method_llm_context_llm_with_model_passes(corpus, tmp_path):
    assert (
        _origin_fail(
            corpus,
            tmp_path,
            origin_method="llm_permitted",
            origin_parts={"context": "llm_permitted"},
            origin_model="가상-모델",
        )
        == []
    )


def test_method_llm_requires_model(corpus, tmp_path):
    fail = _origin_fail(corpus, tmp_path, origin_method="llm_permitted")
    assert [f.message.split(" — ")[0] for f in fail] == [
        "origin_method = llm_permitted 이면 origin_model(생성 모델 이름)이 필수"
    ]


def test_method_prohibited_model_optional(corpus, tmp_path):
    assert _origin_fail(corpus, tmp_path, origin_method="llm_prohibited") == []
    assert (
        _origin_fail(corpus, tmp_path, origin_method="llm_prohibited", origin_model="가상-모델")
        == []
    )


def test_method_human_model_rejected(corpus, tmp_path):
    fail = _origin_fail(corpus, tmp_path, origin_method="human", origin_model="가상-모델")
    assert len(fail) == 1 and "origin_model 은 origin_method 가" in fail[0].message
