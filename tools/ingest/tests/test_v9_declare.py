# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415 — 한글 문장, 제품 모듈 늦게 import
"""ingest 계약 판 9(ingest.md §14) 선언 시험 — 실행 없이 tool.toml·sources.toml·구현 사본 상수의 일치(test-engineer).

「안 될 때 잡힌다」: 선언(정본)과 구현 사본·fixture 가 어긋나면 어느 쪽이 어긋났는지 이름으로 실패한다.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import ingest_golden_lib as G
import pytest
import v9_lib as V

TOOL = G.TOOL
SIX = ("replay", "oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety")
QA_FIVE = ("oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety")
NO_ID_ADAPTERS = (
    "hf_sft_pairs",
    "hf_sft_chat",
    "square",
)  # §14.2 ③ — 원천 ID 없음 → qa_id_fields = []
ID_ADAPTERS = ("oasst2", "nemotron_safety")
HF_KEYS = list(V.MK.SOURCES)


def _tool() -> dict:
    return tomllib.loads((TOOL / "tool.toml").read_text(encoding="utf-8"))


def _sources() -> dict:
    return G.sources_toml()


def test_tool_declares_contract_at_least_9():
    """판 9(어댑터 여섯)의 선언은 판 10 이후에도 유지된다 — 선언된 판은 9 이상(판 10 = ingest.md §15: 언어 허용 목록 등)."""
    assert _tool()["tool"]["contract_version"] >= 9


def test_code_constant_equals_declared_version():
    """구현 상수(register.CONTRACT_VERSION)가 **선언된 판**과 같다 — 선언만 올리고 구현을 안 올린(또는 반대) 쪽이 여기서 잡힌다."""
    from pmodel_testing.toolspec import code_contract_versions

    declared = _tool()["tool"]["contract_version"]
    got = [(Path(p).name, v) for p, _l, v in code_contract_versions(TOOL / "src")]
    assert got and all(v == declared for _p, v in got), (
        f"구현의 CONTRACT_VERSION {got} ≠ 선언 {declared}"
    )


def test_six_adapters_implemented_and_not_reserved():
    ad = _tool()["adapters"]
    miss = [a for a in SIX if a not in ad["implemented"]]
    assert not miss, f"[adapters].implemented 에 없음 {miss}"
    both = [a for a in SIX if a in ad["reserved"]]
    assert not both, f"reserved 에도 남음 {both}"


def test_produces_lists_match_14_5():
    ad = _tool()["adapters"]
    assert "replay" in ad["produces_text"] and "hf_sft_pairs" in ad["produces_text"]
    # §14.1 표: raw+qa 만 내는 어댑터는 text 목록에 없다
    wrong = [
        a
        for a in ("oasst2", "hf_sft_chat", "square", "nemotron_safety")
        if a in ad["produces_text"]
    ]
    assert not wrong, f"text 를 내지 않는 어댑터가 produces_text 에: {wrong}"
    miss = [a for a in QA_FIVE if a not in ad["produces_qa"]]
    assert not miss, f"produces_qa 에 없음 {miss}"
    assert "replay" not in ad["produces_qa"]


def test_hf_rows_use_implemented_adapters_and_fixture_mirrors_them():
    """sources.toml 13행: 어댑터가 구현 목록 안이고, 시험 fixture(SOURCES)가 같은 어댑터·doc_kind·qa_id_fields 를 가진다."""
    src = _sources()
    ad = _tool()["adapters"]
    problems = []
    for k in HF_KEYS:
        if k not in src:
            problems.append(f"{k}: sources.toml 에 없음")
            continue
        row, fx = src[k], V.MK.SOURCES[k]
        if row["adapter"] not in ad["implemented"]:
            problems.append(f"{k}: adapter {row['adapter']} 가 implemented 밖")
        if row["adapter"] != fx["adapter"]:
            problems.append(f"{k}: fixture adapter {fx['adapter']} ≠ sources.toml {row['adapter']}")
        if sorted({i["doc_kind"] for i in row.get("id_fields", [])}) != sorted(
            {i["doc_kind"] for i in fx["id_fields"]}
        ):
            problems.append(f"{k}: id_fields doc_kind fixture≠sources.toml")
        if [i["field"] for i in row.get("id_fields", [])] != [
            i["field"] for i in fx["id_fields"]
        ] and row["adapter"] == "replay":
            problems.append(f"{k}: replay id_fields 의 field 순서가 fixture 와 다름")
        if ("qa_id_fields" in row or "qa_id_fields" in fx) and row.get("qa_id_fields") != fx.get(
            "qa_id_fields"
        ):
            problems.append(
                f"{k}: qa_id_fields fixture {fx.get('qa_id_fields')} ≠ sources.toml {row.get('qa_id_fields')}"
            )
        # 위치의 마지막 요소(파일 이름 규칙)는 같아야 함 — 디렉터리 이름만 fixture 에서 짧게 했다
        a = [g.rsplit("/", 1)[-1] for g in row["location"]]
        b = [g.rsplit("/", 1)[-1] for g in fx["location"]]
        if a != b:
            problems.append(f"{k}: location 파일 이름 규칙 fixture {b} ≠ sources.toml {a}")
        if len(row["location"]) != len(fx["location"]):
            problems.append(f"{k}: glob 수 다름")
    assert not problems, problems


@pytest.mark.parametrize(
    "key", [k for k in HF_KEYS if V.MK.SOURCES[k]["adapter"] in NO_ID_ADAPTERS]
)
def test_no_source_id_adapters_declare_empty_qa_id_fields(key):
    """§14.2 ③: 원천 ID 없는 어댑터의 행은 qa_id_fields = [] 를 명시한다(키가 없는 것과 구분 — 「없음」≠ 빈 목록)."""
    row = _sources()[key]
    assert "qa_id_fields" in row, f"{key}: qa_id_fields 키 자체가 없음(= [] 의 명시가 아님)"
    assert row["qa_id_fields"] == [], row["qa_id_fields"]


@pytest.mark.parametrize("key", [k for k in HF_KEYS if V.MK.SOURCES[k]["adapter"] in ID_ADAPTERS])
def test_id_adapters_declare_nonempty_qa_id_fields(key):
    assert _sources()[key].get("qa_id_fields"), (
        f"{key}: 원천 ID 가 있는 어댑터인데 qa_id_fields 가 비어 있음"
    )


def test_replay_rows_have_one_doc_kind():
    src = _sources()
    for k in HF_KEYS:
        if src[k]["adapter"] == "replay":
            kinds = {i["doc_kind"] for i in src[k]["id_fields"]}
            assert len(kinds) == 1, f"{k}: replay 의 id_fields doc_kind 가 {kinds}"


def test_smoltalk_register_only_subsets_declared():
    row = _sources()["hf_smoltalk2_qwen3"]
    assert len(row["register_only_subsets"]) == 4
    assert "out_of_scope_subsets" not in row, (
        "옛 이름(out_of_scope_subsets)이 남음 — §14.5 가 register_only_subsets 로 옮김"
    )


def test_parameters_declare_rows_per_file_and_qa_param_adapters():
    p = _tool()["parameters"]
    assert "rows_per_file" in str(p["sample"]), "[parameters].sample 에 rows_per_file 문안이 없음"
    for name in ("qa_extract", "review", "origin_parts", "third_party_excerpt", "qa_id_fields"):
        miss = [a for a in QA_FIVE if a not in p[name].get("adapters", [])]
        assert not miss, f"[parameters].{name}.adapters 에 {miss} 없음"


def test_parameters_adapter_enum_matches_adapters_table():
    t = _tool()
    enum = t["parameters"]["adapter"]
    assert list(enum["implemented"]) == list(t["adapters"]["implemented"])


def test_error_and_check_names_used_by_v9_tests_exist_in_declaration():
    """v9 시험이 단언하는 오류·검사 이름은 지어낸 것이 아니라 tool.toml 에 선언된 것이다."""
    t = _tool()
    errs = set(t["errors"])
    for e in (
        "input_schema_mismatch",
        "param_not_applicable",
        "param_invalid",
        "postcheck_failed",
        "artifact_check_failed",
    ):
        assert e in errs, e
    pre = set(t["precheck"]["items"])
    for i in (
        "params.adapter_applicability",
        "params.sample_shape",
        "params.subsets_known",
        "inputs.schema_probe",
        "params.register_only_by_spine",
    ):
        assert i in pre, i
    produces = {p["role"]: set(p["postcheck"]) for p in t["produces"]}
    for role, names in {
        "raw": ("ingest.ledger_closure",),
        "text": (
            "text.nonempty",
            "record.id_unique",
            "ingest.ledger_closure",
            "ingest.render_identity",
        ),
        "qa": (
            "qa_record.id_unique",
            "ingest.ledger_closure",
            "ingest.qa_id_rule",
            "qa.kind_shape",
        ),
    }.items():
        for n in names:
            assert n in produces[role], f"{role} postcheck 에 {n} 없음"
    meas = set(t["measures"]["names"])
    for m in (
        "ingest.sample",
        "ingest.ledger",
        "ingest.records_parse_error",
        "ingest.qa_records_without_output",
        "ingest.doc_id_collisions_resolved",
        "ingest.qa_id_collisions_resolved",
    ):
        assert m in meas, m
