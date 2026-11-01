# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 한글 문장
"""ingest 계약 판 13(bench_items, ingest.md §18) 구현자(tool-builder)의 최소 자기 시험 — 합성 fixture 로 9행 끝까지 + 결정성 두 번 + 핵심 대응.

계약 시험 B1~B13 의 본격 판은 test-engineer 몫이다(여기는 구현이 돌고 핵심 칸이 맞는지만).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import ingest_golden_lib as G
import pytest
import zstandard

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "make_v13", HERE / "fixtures" / "v13_dev" / "make_v13.py"
)
MK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MK)


def _rows(art: Path, sub: str) -> list[dict]:
    out = []
    for f in sorted((art / sub).glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


def _recipe_without_exclusions(base: Path) -> Path:
    """판 15: 저장소 sources.toml 의 bench_kbl 행에는 실제 원천에 맞춘 record_exclusions(73줄)가 있어 합성 KBL 과 맞지 않는다 — 이 시험은 그 목록이 없는 사본 레시피로."""
    import re
    import shutil

    dst = base / "recipe_no_excl"
    if not dst.exists():
        shutil.copytree(G.ROOT / "recipes/police", dst)
        st = dst / "sources.toml"
        st.write_text(
            re.sub(
                r"^record_exclusions = \[.*?^\]\n",
                "",
                st.read_text(encoding="utf-8"),
                flags=re.S | re.M,
            ),
            encoding="utf-8",
        )
    return dst


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("v13")
    corpus = base / "corpus"
    MK.build_all(corpus)
    res = {}
    for tag in ("a", "b"):
        out = base / f"out_{tag}"
        for k in MK.SOURCES:
            r = G.run_register(
                corpus,
                out,
                base / f"work_{tag}",
                args=[
                    "--recipe",
                    str(_recipe_without_exclusions(base)),
                    "--out",
                    str(out),
                    "--source",
                    k,
                ],
            )
            assert r.returncode == 0, f"{k} {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-1000:]}"
        res[tag] = (out, G.find_artifacts(out))
    return res


def _qa(runs, key: str, tag: str = "a") -> tuple[list[dict], dict]:
    out, arts = runs[tag]
    d = G.one(arts, f"{key.replace('_', '-')}-qa")
    return _rows(d, "records"), G.measures(d)


def test_nine_rows_run_and_are_deterministic(runs):
    (_oa, aa), (_ob, ab) = runs["a"], runs["b"]
    assert set(aa) == {
        f"{k.replace('_', '-')}-{r}" for k in MK.SOURCES for r in ("raw", "text", "qa")
    }
    ids = lambda arts: {n: G.manifest(v[0])["content_id"] for n, v in arts.items()}  # noqa: E731
    assert ids(aa) == ids(ab), "두 번 돌린 content_id 가 다름"


def test_polqa_triple_quotes_repaired_and_context_doc(runs):
    rows, m = _qa(runs, "polqa_v1")
    assert m["ingest.qa_records"] == 4 and m["ingest.json_repairs"] == {"files": 1, "strings": 1}
    by = {r["metadata"]["src"]["Code"]: r for r in rows}
    assert by[11]["answer"]["choice_index"] == 1 and by[11]["prompt"]["context_mode"] == "embedded"
    assert (
        by[13]["triage"]["exclude_reason"] == "answer_not_in_options"
        and by[13]["answer"]["choice_index"] is None
    )
    assert by[13]["metadata"]["src"]["Answer"] == 0, "옮기지 못한 정답 열은 src 에 남음"
    assert by[11]["id"] == "qa:polqa_v1:경찰공채-22-1/recruit-22-1.json:11"
    out, arts = runs["a"]
    docs = _rows(G.one(arts, "polqa-v1-text"), "documents")
    assert len(docs) == 1 and docs[0]["metadata"]["render"] == {
        "dialect": "raw",
        "renderer": "ingest.bench_items",
        "version": "1",
    }
    assert docs[0]["text"] == "지문 줄 하나\n  들여쓴 줄\n# 제목 모양 줄", (
        "열 하나는 raw 로 앞뒤·들여쓰기 그대로"
    )


def test_heldout_pdf_is_register_only(runs):
    out, arts = runs["a"]
    raw = _rows(G.one(arts, "polqa-v1-heldout-raw"), "index")
    pdfs = [r for r in raw if r["path"].endswith(".pdf")]
    assert len(pdfs) == 2 and all(r["triage"]["exclude_reason"] == "register_only" for r in pdfs)
    _rows_, m = _qa(runs, "polqa_v1_heldout")
    assert m["ingest.qa_records"] == 1 and m["ingest.ledger"]["records_read"] == 1


def test_kbl_shapes_md_v1_context_and_no_answer(runs):
    rows, m = _qa(runs, "bench_kbl")
    assert m["ingest.qa_file_shapes"] == {"choice_letter_columns": {"files": 3, "records": 4}}
    assert m["ingest.qa_exclude_reason_counts"] == {"answer_not_in_options": 1}
    out, arts = runs["a"]
    docs = _rows(G.one(arts, "bench-kbl-text"), "documents")
    assert len(docs) == 1 and docs[0]["metadata"]["render"]["dialect"] == "md-v1"
    heads = [ln for ln in docs[0]["text"].split("\n") if ln.startswith("## ")]
    assert heads == ["## facts_charged", "## defendant_claim", "## cause", "## effect"], (
        "값이 있는 열만, 키 순서"
    )


def test_kobbq_choices_literal_and_ids(runs):
    rows, m = _qa(runs, "bench_kobbq")
    ids = sorted(r["id"] for r in rows)
    assert (
        "qa:bench_kobbq:kobbq-all-test.parquet:k-001" in ids
        and "qa:bench_kobbq:kobbq-evaluation-test.parquet:k-001" in ids
    )
    assert len(set(ids)) == len(ids)
    assert m["ingest.records_parse_error"] == 1, "코드가 든 choices 는 parse error(실행 안 됨)"
    k2 = next(r for r in rows if r["metadata"]["src"]["sample_id"] == "k-002")
    assert k2["triage"]["exclude_reason"] == "answer_not_in_options"
    assert k2["answer"]["labels"] == [{"field": "biased_answer", "value": "을"}]


def test_kcl_evidence_not_unlocated_and_rubrics(runs):
    rows, m = _qa(runs, "bench_kcl")
    assert m["ingest.qa_evidence_located"] == 0 and m["ingest.qa_evidence_unlocated"] == 0
    mc = next(r for r in rows if r["kind"] == "choice")
    assert (
        mc["evidence"][0]["src_field"] == "supporting_precedents"
        and mc["evidence"][0]["start"] is None
    )
    assert "evidence_unlocated" not in mc["triage"]["flags"]
    es = [r for r in rows if r["kind"] == "prompt_only"]
    assert [x["value"] for x in es[0]["answer"]["labels"]] == ["기준 하나", "기준 둘"]
    assert es[1]["triage"]["exclude_reason"] == "answer_missing"


def test_other_shapes(runs):
    rows, _ = _qa(runs, "bench_kosimpleqa")
    assert any(r["triage"]["exclude_reason"] == "answer_missing" for r in rows)
    upd = next(r for r in rows if "updated" in r["id"])
    assert (
        upd["id"].endswith("updated_kosimpleqa_with_trans.json:1")
        and upd["metadata"]["src"]["id"] == 1
    )
    rows, _ = _qa(runs, "bench_kmmlu_redux")
    assert sorted(r["triage"]["exclude_reason"] or "" for r in rows) == [
        "",
        "answer_not_in_options",
    ]
    rows, _ = _qa(runs, "bench_kmmlu_pro")
    assert (
        rows[0]["answer"]["choice_index"] == 0 and rows[0]["metadata"]["src"]["subject"] == "민법"
    )
    rows, _ = _qa(runs, "bench_koifeval")
    assert rows[0]["prompt"]["instruction"] and [
        x["value"] for x in rows[0]["answer"]["labels"]
    ] == ["punctuation:no_comma", "length_constraints:number_words"]
    assert rows[0]["metadata"]["src"]["kwargs"][0] == {"num_words": None, "relation": None}
    assert rows[1]["triage"]["exclude_reason"] == "answer_missing"
    assert rows[0]["review"] == {"level": "none", "by": "unknown", "coverage": []}


def test_sources_toml_locations_match_fixture():
    import tomllib

    st = tomllib.loads((G.ROOT / "recipes/police/sources.toml").read_text(encoding="utf-8"))
    for k, v in MK.SOURCES.items():
        assert st[k]["adapter"] == "bench_items" and st[k]["location"] == v["location"], k
