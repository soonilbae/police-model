# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 독립 시험의 늦은 import와 음성 대조 증거 출력
"""등록은 유지하고 정제·혼합의 한국어웹 학습 유입을 막는 계약."""

from __future__ import annotations

import prep_v2_world as W
import pytest
import yaml
from pmodel_mix import rules as MR
from pmodel_prep import checks
from pmodel_prep import docclean as DC
from test_prep_v2_dev import _cx


def test_registered_web_is_kept_and_clean_disabled():
    recipe = yaml.safe_load((W.REPO / "recipes/police/recipe.yaml").read_text())
    cfg = yaml.safe_load((W.REPO / "recipes/police/config.yaml").read_text())
    assert cfg["sources"]["use"]["hf_fineweb2_kor"] is True
    assert W.cfg("source_enabled")["hf_fineweb2_kor"] is False
    register = next(r for r in recipe["stages"]["register"]["runs"] if r["id"] == "hf_fineweb2_kor")
    assert register["enabled_by"] == "sources.use.hf_fineweb2_kor"
    clean = next(r for r in recipe["stages"]["clean"]["runs"] if r["id"] == "hf_fineweb2_kor")
    assert clean["enabled_by"] == "clean.source_enabled.hf_fineweb2_kor"
    assert clean["params_from_config"]["train_enabled"] == "clean.source_enabled.hf_fineweb2_kor"
    assert clean["params_from_config"]["group_enabled"] == "clean.open_groups.public_web"


def test_direct_clean_retains_text_with_train_exclusion():
    run = _cx(source="hf_fineweb2_kor", train_enabled=False)[0]
    out = DC.process(
        W.text_doc("synthetic:web", "가상 웹 문서 원문 보존", source="hf_fineweb2_kor"), run
    )
    assert out.rec["text"] == "가상 웹 문서 원문 보존"
    assert out.rec["labels"]["exclude_reason"] == "excluded_from_train"


def excluded_sources():
    return yaml.safe_load((W.REPO / "recipes/police/config/mix.yaml").read_text())["mix"][
        "excluded_sources"
    ]


@pytest.mark.parametrize(
    "source,blocked", [("hf_fineweb2_kor", True), ("hf_fineweb_edu_10bt", False), ("law", False)]
)
def test_old_corpus_and_derived_cannot_bypass_source_exclusion(source, blocked):
    rec = {
        "id": "synthetic:old",
        "source": source,
        "text": "가상 보존문",
        "metadata": {"doc_role": "corpus"},
    }
    reason = MR.corpus_drop(rec, ("corpus",), set(), excluded_sources=excluded_sources())
    assert bool(reason) is blocked
    derived = {
        "id": "synthetic:derived",
        "meta": {"source": source, "source_doc_id": "synthetic:old", "unit_key": None},
    }
    reason, _ = MR.derived_drop_kind(
        derived,
        block=set(),
        exclude_doc=set(),
        exclude_item=set(),
        src_role="corpus",
        allowed=("corpus",),
        excluded_sources=excluded_sources(),
    )
    assert bool(reason) is blocked


def test_negative_missing_mix_source_exclusion_detected():
    rec = {"id": "synthetic:old", "source": "hf_fineweb2_kor", "metadata": {"doc_role": "corpus"}}
    with pytest.raises(AssertionError) as caught:
        assert MR.corpus_drop(rec, ("corpus",), set(), excluded_sources=()), (
            "설정 누락시 기존웹 유입 검출"
        )
    print("negative_missing_source_exclusion: AssertionError detected", type(caught.value).__name__)


def test_group_disabled_rejected_even_when_source_enabled(tmp_path):
    params = W.clean_raw({"edition": "processed"}, train_enabled=True, group_enabled=False)
    findings, _ = checks.precheck(params, tmp_path)
    assert any(f.error == "input_invalid" and f.item == "params.group_enabled" for f in findings)


def test_direct_pmodel_plan_cannot_override_disabled_web_run():
    from pmodel_core import config, recipe

    bundle = recipe.load_bundle(config.load_settings(W.REPO))
    plans = recipe.plan_stage(
        bundle, "clean", sample=None, limit=2, run_ids=["hf_fineweb2_kor"], accept_risk=None
    )
    assert len(plans) == 1 and plans[0].skipped
    assert "clean.source_enabled.hf_fineweb2_kor" in plans[0].skipped
