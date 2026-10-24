# SPDX-License-Identifier: Apache-2.0
"""prep clean 종단 시험(합성 상류) — PR-03~07·재개·음성 대조(산출물을 일부러 망가뜨려 postcheck 가 잡는지)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import prep_fixture as F
import pytest
from pmodel_core import manifest as mf
from pmodel_prep import checks
from pmodel_prep.shards import read_jsonl_zst, write_jsonl_zst


def _art(w, status) -> Path:
    return w.out / status["clean"]


def _docs(d: Path) -> list[dict]:
    return [
        r for p in sorted((d / "documents").glob("shard_*.jsonl.zst")) for r in read_jsonl_zst(p)
    ]


def test_three_sources_complete_and_postcheck_standalone(world):
    for s, (rc, st, err) in world.results.items():
        assert rc == 0, (s, err)
        assert st["state"] == "completed" and st["cached"] == {"clean": False}
        d = _art(world, st)
        m = mf.read_manifest(d)
        assert m["type"] == "clean_text_jsonl" and m["provenance_class"] == "human"
        assert {p["role"] for p in m["parents"]} == {"text", "registry"}
        assert checks.postcheck(d) == [], s


def test_pr03_docs_ids_order_metadata_and_exclusions(world):
    for s in ("law", "precedent", "admrul"):
        out_docs = _docs(_art(world, world.results[s][1]))
        in_docs = [
            r
            for p in sorted((world.texts[s][0] / "documents").glob("*.zst"))
            for r in read_jsonl_zst(p)
        ]
        assert [r["id"] for r in out_docs] == [r["id"] for r in in_docs]
        assert all(o["metadata"] == i["metadata"] for o, i in zip(out_docs, in_docs, strict=True))
        for o, i in zip(out_docs, in_docs, strict=True):
            assert o["labels"]["exclude_reason"] == (i["metadata"].get("triage") or {}).get(
                "exclude_reason"
            )
    led = json.loads((_art(world, world.results["law"][1]) / "measures.json").read_text())[
        "prep.ledger"
    ]
    assert led["in"] == led["out"] and led["dropped"] == {}


def test_pr04_labels_unjudged(world):
    for s in ("law", "precedent", "admrul"):
        for r in _docs(_art(world, world.results[s][1])):
            assert (
                r["labels"]["relevance_tier"] == "U" and r["labels"]["quality_bucket"] == "unjudged"
            )
            assert r["page_spans"] == [] and r["attributes"] == {}


def test_fixture_numbers(world):
    """합성 fixture 수치 — 보고용으로 고정(표·마스킹 수가 바뀌면 이유를 적고 고친다)."""
    m = {
        s: json.loads((_art(world, world.results[s][1]) / "measures.json").read_text())
        for s in world.results
    }
    assert m["law"]["prep.box_tables"] == {
        "candidates": 4,
        "normalized": 1,
        "kept": {
            "irregular_columns": 1,
            "single_column": 0,
            "no_row_border": 0,
            "nested_box": 0,
            "multiline_cell": 2,
            "config_keep": 0,
        },
    }
    assert (
        m["admrul"]["prep.box_tables"]["normalized"] == 3
        and m["admrul"]["prep.box_tables"]["kept"]["irregular_columns"] == 1
    )
    pii = m["precedent"]["prep.pii"]
    assert (pii["resident_id"], pii["phone"], pii["email"]) == (1, 1, 1)
    assert (
        m["admrul"]["prep.pii"]["vehicle_plate"] == 0
        and m["admrul"]["prep.pii"]["protected"]["case_number"] == 1
    )
    p5 = next(
        r for r in _docs(_art(world, world.results["precedent"][1])) if r["id"] == "prec:990005"
    )
    assert (
        "[PII:resident_id]" in p5["text"]
        and "[PII:phone]" in p5["text"]
        and "2019구단99005" in p5["text"]
    )
    assert "제5조의2" in p5["text"]


def test_pr05_registry_missing_is_input_missing(fresh):
    w = fresh(sources=("law",))
    p = w.params("law")
    del p["registry"]
    rc, st, err = F.run_prep(w.out, w.root / "runs/x", p, name="law-clean")
    assert rc == 2 and st["error_type"] == "input_missing", err
    assert (
        not list((w.out / "prep").glob("*/*/manifest.json")) if (w.out / "prep").exists() else True
    )


def test_registry_of_other_source_or_version_is_input_invalid(fresh):
    w = fresh(sources=("law", "precedent"))
    reg2, _ = F.make_registry(w.out, {"precedent": w.texts["precedent"]}, name="other-registry")
    p = w.params("law", registry=F.ref(w.out, reg2, "art://pbench/other-registry@v1"))
    rc, st, _err = F.run_prep(w.out, w.root / "runs/x", p, name="law-clean")
    assert rc == 2 and st["error_type"] == "input_invalid"
    items = {f["item"] for f in st["failures"]}
    assert items == {"inputs.registry_covers_source"}


def test_rights_store_denied(fresh):
    w = fresh(sources=("synth_denied",), denied_rights={"download": "allow"})
    rc, st, _err = w.run("synth_denied")
    assert rc == 2 and st["error_type"] == "rights_action_denied"
    w2 = fresh(sources=("synth_denied",))  # 같은 입력에 store = allow → 통과(원인 확인)
    rc2, st2, err2 = w2.run("synth_denied")
    assert rc2 == 0, err2


def test_pr06_deterministic_across_roots_and_workers(world, fresh):
    w = fresh()  # 같은 씨앗·같은 원천 → 같은 입력(다른 출력 루트)
    a = mf.read_manifest(_art(world, world.results["law"][1]))["content_id"]
    rc, st, err = w.run("law", num_workers=3, log_level="debug")
    assert rc == 0, err
    assert mf.read_manifest(w.out / st["clean"])["content_id"] == a
    rc2, st2, _ = w.run("law", run="law-again")
    assert st2["cached"] == {"clean": True} and st2["clean"] == st["clean"]


def test_pr07_limit_includes_registry_units_of_sample_registry(fresh):
    w = fresh(sources=("law", "precedent"))
    sreg, _ = F.make_registry(w.out, w.texts, name="sample-registry", limit=1)
    rc, st, err = w.run(
        "precedent", limit=1, registry=F.ref(w.out, sreg, "art://pbench/sample-registry@v1")
    )
    assert rc == 0, err
    d = w.out / st["clean"]
    ids = [r["id"] for r in _docs(d)]
    assert "prec:990001" in ids and len(ids) <= 3
    meas = json.loads((d / "measures.json").read_text())
    assert (
        meas["prep.sample"]["limit"] == 1
        and meas["prep.extrapolated_full"]["basis"]["by"] == "문서"
    )
    assert meas["prep.extrapolated_full"]["memory_rule"] == "streaming"
    assert meas["prep.extrapolated_full"]["peak_rss_mb"] == meas["prep.peak_rss_mb"]
    assert (w.root / "runs/precedent/status.sample.json").is_file()
    rc2, st2, _ = w.run("precedent", run="full")  # 표본 registry 를 전체 실행에 → 거부
    assert rc2 == 0  # 전체 registry 로는 통과
    rc3, st3, _ = w.run(
        "precedent", run="full2", registry=F.ref(w.out, sreg, "art://pbench/sample-registry@v1")
    )
    assert rc3 == 2 and st3["error_type"] == "input_is_sample"


def test_kill_and_resume(fresh, world):
    w = fresh()
    rc, st, _err = w.run("law", env={"PMODEL_PREP_BREAK": "crash_after_shards:1"})
    assert rc == 75 and st is None
    assert not (w.out / "prep").exists() or not list((w.out / "prep").glob("*/*/manifest.json"))
    assert list((w.out / "_partial").glob("*/clean/shard_000000.receipt.json"))
    rc2, st2, err2 = w.run("law", run="resume")
    assert rc2 == 0, err2
    m = mf.read_manifest(w.out / st2["clean"])
    assert m["resumed_from"] is not None
    assert m["content_id"] == mf.read_manifest(_art(world, world.results["law"][1]))["content_id"]
    assert not (w.out / "_partial").exists() or not list((w.out / "_partial").iterdir())


def test_precheck_only_writes_no_status(fresh):
    w = fresh(sources=("law",))
    rc, st, _err = w.run("law", precheck_only=True)
    assert rc == 0 and st is None
    p = w.params("law")
    del p["registry"]
    rc2, st2, err2 = F.run_prep(w.out, w.root / "runs/pre", p, name="law-clean", precheck_only=True)
    assert rc2 == 2 and st2 is None and "input_missing" in err2
    pj = json.loads((w.root / "runs/pre/precheck.json").read_text())
    assert (
        pj["error_type"] == "input_missing"
        and pj["exit_code"] == 2
        and pj["failures"][0]["recovery"]
    )


# ── 음성 대조: 망가뜨린 산출물 사본을 postcheck 가 잡는다 ─────────────────────────────


def _tampered(world, source: str, edit) -> list[tuple[str, str]]:
    src = _art(world, world.results[source][1])
    dst = world.out / "prep" / f"{source}-tamper" / "000000000000"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    (
        dst / "manifest.json"
    ).unlink()  # 내용을 고치면 manifest 대조는 당연히 깨짐 — 의미 검사만 보려고 뺌
    shard = dst / "documents" / "shard_000000.jsonl.zst"
    recs = list(read_jsonl_zst(shard))
    recs = edit(recs)
    write_jsonl_zst(shard, recs)
    return checks.postcheck(dst, out=world.out)


def _names(probs) -> set[str]:
    return {n for n, _ in probs}


def test_negative_deleted_doc(world):
    probs = _tampered(world, "law", lambda rs: rs[1:])
    assert "prep.docs_preserved" in _names(probs)


def test_negative_merged_table_converted(world):
    def edit(rs):
        for r in rs:
            if r["id"] == "law:9900022025020199002:annex:별표:000200E":
                o, c, _ = __import__("pmodel_prep.textrules", fromlist=["x"]).box_blocks(r["text"])[
                    0
                ]
                lines = r["text"].split("\n")
                r["text"] = "\n".join(
                    lines[:o]
                    + [
                        "| 구분 | 대상 | 기간 |",
                        "| --- | --- | --- |",
                        "| 정기 점검(전 시설) |  | 매년 |",
                    ]
                    + lines[c + 1 :]
                )
        return rs

    probs = _tampered(world, "law", edit)
    assert "prep.box_tables_recheck" in _names(probs)


def test_negative_pr01b_multiline_joined_with_space(world):
    """PR-01b 음성 대조: 여러 줄 칸 표를 공백으로 이어 GFM 으로 바꾼 산출물 → prep.box_tables_recheck."""
    from pmodel_prep import textrules as tr  # noqa: PLC0415

    def edit(rs):
        for r in rs:
            if r["id"] == "law:9900012025010199001:annex:별표:000100E":
                o, c, _ = tr.box_blocks(r["text"])[0]
                lines = r["text"].split("\n")
                r["text"] = "\n".join(
                    lines[:o]
                    + [
                        "| 위반행위 | 과태료 |",
                        "| --- | --- |",
                        "| 신고 지연 | 10만원 |",
                        "| 기록 누락 (반복) | 20만원 |",
                    ]
                    + lines[c + 1 :]
                )
        return rs

    probs = _tampered(world, "law", edit)
    assert "prep.box_tables_recheck" in _names(probs)


def test_negative_case_number_masked(world):
    def edit(rs):
        for r in rs:
            if r["id"] == "prec:990005":
                r["text"] = r["text"].replace("2019구단99005", "[PII:account]")
                r["labels"]["pii"]["masked"]["account"] += r["text"].count("[PII:account]")
        return rs

    probs = _tampered(world, "precedent", edit)
    assert "prep.pii_recheck" in _names(probs)


def test_negative_tier_a_passes_types_but_fails_labels_rule(world):
    def edit(rs):
        rs[0]["labels"]["relevance_tier"] = "A"
        return rs

    probs = _tampered(world, "law", edit)
    names = _names(probs)
    assert (
        "prep.labels_rule" in names
        and "labels.enums" not in names
        and "labels.relevance_tier" not in names
    )


def test_negative_absolute_path_in_record(world):
    def edit(rs):
        rs[0]["metadata"] = {**rs[0]["metadata"], "where": str(world.out)}
        return rs

    probs = _tampered(world, "law", edit)
    assert {"prep.no_absolute_paths", "prep.metadata_unchanged"} <= _names(probs)


@pytest.mark.parametrize("key", ["prep.ledger"])
def test_negative_ledger_cell_changed(world, key):
    src = _art(world, world.results["law"][1])
    meas = json.loads((src / "measures.json").read_text())
    meas[key]["out"] -= 1
    probs = checks.postcheck(src, measures=meas)
    assert "prep.ledger_closure" in _names(probs)
