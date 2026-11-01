# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — N10 표본 전용 잠금(§19.4 (마))을 새 어댑터 셋(`json_qa_records`·`dialogue_records`·`mrc_paragraphs`)의 아홉 원천 모두에서 본다.

승인 값 없음 / 실질 전체 표본 / 틀린 승인 값 / 표본의 한 단계(qa)가 완성되지 않음 → 모두 `full_run_not_approved`, 산출물 없음. 맞는 승인이면 통과(다른 시험 파일이 매번 거치는 길).
"""

from __future__ import annotations

import ingest_golden_lib as G
import pytest
import v16_data as D
import v16_lib as X

CASES = {
    "aihub_civil": (D.build_civil, "files:1"),
    "aihub_mrc151": (D.build_151, "files:1,rows:1"),
    "aihub_rag": (D.build_rag, "files:1,rows:1"),
    "aihub_tech_multisession": (D.build_tech, "files:1"),
    "aihub_assembly": (D.build_assembly, "files:1"),
    "aihub_civil_complaint": (D.build_complaint, "files:1,rows:1"),
    "aihub_summary_report": (D.build_summary, "files:1"),
    "aihub_knowledge_dialog": (D.build_knowledge, "files:1"),
    "aihub_national_archives": (D.build_archives, "files:1,rows:1"),
}


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rlock") / "recipe")


@pytest.fixture(scope="module")
def corpora(recipe, tmp_path_factory):
    return {
        k: X.put(tmp_path_factory.mktemp("v16clock_" + k) / "corpus", b(recipe))
        for k, (b, _p) in CASES.items()
    }


def _refused(r) -> None:
    assert r.proc.returncode == 2 and "full_run_not_approved" in X.text_of(r), (
        r.proc.returncode,
        X.text_of(r)[-1200:],
    )


@pytest.mark.parametrize("key", list(CASES))
def test_full_run_without_approval_is_refused_and_leaves_nothing(recipe, corpora, key):
    r = X.run(recipe, key, corpora[key], tag="lock")
    _refused(r)
    assert G.find_artifacts(r.out) == {}, "승인 없는 전체 실행이 산출물을 남김"


@pytest.mark.parametrize("key", list(CASES))
def test_effectively_full_sample_is_not_a_sample(recipe, corpora, key):
    r = X.run(recipe, key, corpora[key], sample="files:999", tag="full")
    _refused(r)
    assert "원천 전체를 읽음" in X.text_of(r), "실질 전체 표본이라는 이유가 메시지에 없음"


# 승인 값·미완 단계 시험은 어댑터 셋(json_qa_records·dialogue_records·mrc_paragraphs) 마다 원천 하나씩(시간 예산 — 나머지 여섯은 같은 코드 길이고 위 둘과 맨 아래 시험이 아홉 모두 봄)
FAMILY = ["aihub_civil", "aihub_tech_multisession", "aihub_mrc151"]


@pytest.mark.parametrize("key", FAMILY)
def test_wrong_approval_value_is_refused(recipe, corpora, key):
    _b, pre = CASES[key]
    out = X.V.fresh_dir(f"v16lw_{key}") / "out"
    X.ok(X.run(recipe, key, corpora[key], sample=pre, out=out, tag="ws"))
    (recipe / "config.local.yaml").write_text(
        f"sources:\n  full_run_approval:\n    {key}: D2-0276@000000000000\n", encoding="utf-8"
    )
    try:
        r = X.run(recipe, key, corpora[key], out=out, tag="wr")
    finally:
        (recipe / "config.local.yaml").unlink(missing_ok=True)
    _refused(r)
    stem = key.replace("_", "-")
    arts = G.find_artifacts(out)
    assert all(len(arts.get(f"{stem}-{k}", [])) <= 1 for k in ("raw", "text", "qa")), (
        "거부인데 전체 실행 산출물이 더 생김(표본 것만 있어야 함)"
    )


@pytest.mark.parametrize("key", FAMILY)
def test_sample_with_an_unfinished_stage_cannot_be_the_approval_basis(recipe, corpora, key):
    """승인할 표본은 모든 단계(raw·text·qa)가 끝난 것. qa 단계의 manifest 가 없는 표본의 raw id 로 승인해도 거부."""
    _b, pre = CASES[key]
    out = X.V.fresh_dir(f"v16lu_{key}") / "out"
    X.ok(X.run(recipe, key, corpora[key], sample=pre, out=out, tag="us"))
    stem = key.replace("_", "-")
    rid = G.find_artifacts(out)[f"{stem}-raw"][0].name
    for m in (out / "ingest").glob(f"{stem}-qa/*/manifest.json"):
        m.unlink()
    (recipe / "config.local.yaml").write_text(
        f"sources:\n  full_run_approval:\n    {key}: D2-0276@{rid}\n", encoding="utf-8"
    )
    try:
        r = X.run(recipe, key, corpora[key], out=out, tag="ur")
    finally:
        (recipe / "config.local.yaml").unlink(missing_ok=True)
    _refused(r)
    stem = key.replace("_", "-")
    assert len(G.find_artifacts(out).get(f"{stem}-qa", [])) == 0, (
        "미완 표본을 근거로 전체 실행 산출물이 생김"
    )


@pytest.mark.parametrize("key", list(CASES))
def test_correct_approval_unlocks_the_full_run(recipe, corpora, key):
    r = X.run_full(recipe, key, corpora[key], pre=CASES[key][1], tag="ok")
    X.ok(r)
    assert {"raw", "text", "qa"} <= set(r.arts)
