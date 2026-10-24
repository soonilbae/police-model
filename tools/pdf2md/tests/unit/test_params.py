# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""params — 스키마(extra=forbid·frozen), 방식·구현·적용 검사, 생성 표 = tool.toml."""

from __future__ import annotations

import pytest
from pmodel_pdf2md import params as P
from pmodel_pdf2md import toolspec
from pydantic import ValidationError

BASE = {
    "tier": "flash",
    "non_text_layer_chars": "strip",
    "respace": "auto",
    "spacing_detect_word_len": 4.5,
    "spacing_fail_word_len": 4.5,
    "page_min_chars": 30,
    "garbled_page_share": 0.1,
    "garbled_file_share": 0.5,
    "hangul_missing_char_ratio": 0.75,
    "invisible_ocr_layer": "exclude_and_count",
    "vector_path_segments": 15000,
    "engine": "fake",
    "raw": {"ref": "art://x", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/a/b/c"},
}


def test_schema_forbid_and_values():
    p = P.ConvertParams.model_validate(BASE)
    assert p.engine == "fake" and not p.is_pilot and not p.is_sample
    for bad in (
        {"nope": 1},
        {"tier": "fast"},
        {"sample": {"files": 0}},
        {"spacing_detect_word_len": 0},
        {"raw": {**BASE["raw"], "x": 1}},
        {"garbled_page_share": 1.0},
    ):
        with pytest.raises(ValidationError):
            P.ConvertParams.model_validate({**BASE, **bad})


def test_mode_and_applicability():
    p = P.ConvertParams.model_validate(BASE)
    assert P.input_mode_problems(p) == [] and P.applicability_problems(p) == []
    both = P.ConvertParams.model_validate({**BASE, "source": "kci"})
    assert P.input_mode_problems(both)
    pilot = P.ConvertParams.model_validate(
        {
            **{k: v for k, v in BASE.items() if k != "raw"},
            "source": "kci",
            "inputs": ["a/*.pdf"],
            "id_fields": [],
            "rights": {"store": "allow"},
            "pilot_selection": {"path": "x.tsv", "sha256": "0" * 64},
        }
    )
    assert pilot.is_pilot and P.input_mode_problems(pilot) == []
    assert P.applicability_problems(P.ConvertParams.model_validate({**BASE, "engine": "mineru"}))
    assert P.implemented_problems(P.ConvertParams.model_validate({**BASE, "tier": "basic"}))


def test_generated_table_matches_tool_toml():
    assert toolspec.compare() == [] and toolspec.copies_diff() == []


def test_approval_cap_and_engine_override(tmp_path):
    """D2-0190 ② 승인 없는 표본은 sample_cap 이하만, PD42 전체 실행은 엔진 판 덮기를 받지 않음."""
    from pathlib import Path  # noqa: PLC0415

    from pmodel_pdf2md import checks as C  # noqa: PLC0415

    ctx = C.Ctx(corpus_dir=None, output_dir=tmp_path, work_dir=tmp_path, repo_root=Path("."))
    kw = {
        "tool": "pdf2md",
        "tool_version": "0.1.0",
        "contract_version": 1,
        "source_digest": "sha256:" + "0" * 64,
    }

    def probs(over, n=2, origin=None):
        p = P.ConvertParams.model_validate({**BASE, **over})
        return C.approval_problems(p, ctx, {}, sample_files=n, origin=origin, **kw)

    assert probs({"sample": {"files": 2}, "sample_cap": 5}) == []
    assert probs({"sample": {"files": 2}})[0]["error"] == "full_run_not_approved"  # cap 없음
    assert (
        probs({"sample": {"files": 9}, "sample_cap": 5}, n=9)[0]["error"] == "full_run_not_approved"
    )
    over = probs(
        {"engine": "mineru", "engine_version": "4.0.11"}, origin={"engine_version": "config_local"}
    )
    assert over and "덮음" in over[0]["message"] and over[0]["error"] == "engine_version_mismatch"
    assert "비었음" in probs({})[0]["message"]
