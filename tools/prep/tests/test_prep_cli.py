# SPDX-License-Identifier: Apache-2.0
"""prep clean 종단 시험(합성 상류) — PR-03~07·재개·음성 대조(산출물을 일부러 망가뜨려 postcheck 가 잡는지)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import prep_fixture as F
import pytest
from pmodel_core import manifest as mf
from pmodel_prep import post
from pmodel_prep.rules import exclude_reason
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
        by_role = {p["role"]: p["content_id"] for p in m["parents"]}
        assert by_role == {"text": world.texts[s][1], "registry": world.reg_cid}
        # 권리는 text 입력의 권리 그대로(정제가 권리를 넓히거나 줄이지 않음)
        assert m["rights"] == mf.read_manifest(world.texts[s][0])["rights"]
        assert post.postcheck(d) == [], s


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
            assert o["labels"]["exclude_reason"] == exclude_reason(i["metadata"])
    led = json.loads((_art(world, world.results["law"][1]) / "measures.json").read_text())[
        "prep.ledger"
    ]
    assert led["in"] == led["out"] and led["dropped"] == {
        "empty_input_body": 0,
        "empty_body_after_clean": 0,
        "hygiene_gate_failed": 0,
    }  # 세 키는 0 이어도 언제나 적음(§17.15)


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
    # 판 1 의 수치를 판 2 규칙(PR-26)으로 옮긴 값: 판 1 의 normalized 1 + 여러 줄 칸 2 → 이제 모두 GFM(box_gfm 3),
    # 칸 수가 들쭉날쭉한 표 1 → 괘선만 지우고 칸 글 줄로(box_flattened 1). 코드 블록으로 남긴 표(box_kept)는 0.
    law_t = m["law"]["prep.tables_by_outcome_tables"]
    assert (law_t["box_gfm"], law_t["box_flattened"], law_t["box_kept"]) == (3, 1, 0)
    assert sum(law_t.values()) == 4  # 판 1 후보 4 = 표 4 개 모두 어느 갈래로든 셈
    adm_t = m["admrul"]["prep.tables_by_outcome_tables"]
    assert (adm_t["box_gfm"], adm_t["box_flattened"], adm_t["box_kept"]) == (3, 1, 0)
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


def test_registry_without_this_source_passes_with_zero_reserved(fresh):
    """PR-30: 연구용 목록에 이 원천이 없으면 보존 0 으로 통과(판 1 의 `inputs.registry_covers_source` 거부는 없어짐, prep.md §17.1.4)."""
    w = fresh(sources=("law", "precedent"))
    reg2, _ = F.make_registry(w.out, {"precedent": w.texts["precedent"]}, name="other-registry")
    rc, st, err = w.run("law", registry=F.ref(w.out, reg2, "art://pbench/other-registry@v1"))
    assert rc == 0, err
    meas = json.loads((w.out / st["clean"] / "measures.json").read_text())
    assert meas["prep.registry_has_source"] is False
    assert meas["prep.reserved_docs"] == {"reserved_doc": 0, "reserved_item": 0}


def test_registry_of_other_lineage_is_input_invalid(fresh):
    """원천 목록에 law 가 적혀 있는데 그 목록의 입력 산출물이 이 입력(또는 같은 raw 부모)이 아니면 `inputs.registry_lineage` → input_invalid."""
    w = fresh(sources=("law", "precedent"))
    reg2, _ = F.make_registry(
        w.out,
        {"precedent": w.texts["precedent"]},
        sources=["law", "precedent"],
        name="other-lineage",
    )
    rc, st, _err = w.run(
        "law", limit=100000, registry=F.ref(w.out, reg2, "art://pbench/other-lineage@v1")
    )
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert {f["item"] for f in st["failures"]} == {"inputs.registry_lineage"}


def test_rights_store_and_train_denied(fresh):
    """PR-30: store 가 deny 이거나 train 이 deny 면 `rights_action_denied`(정제는 학습 경로라 학습 금지 원천을 받지 않음, §17.1.1). 둘 다 allow 면 통과."""
    w = fresh(sources=("synth_denied",), denied_rights={"download": "allow"})
    rc, st, _err = w.run("synth_denied")
    assert rc == 2 and st["error_type"] == "rights_action_denied"
    w1 = fresh(sources=("synth_denied",), denied_rights={"download": "allow", "store": "allow"})
    rc1, st1, _ = w1.run("synth_denied")  # store 는 되지만 train 이 적히지 않음 = deny
    assert rc1 == 2 and st1["error_type"] == "rights_action_denied"
    assert any(f["item"] == "rights.train_allowed" for f in st1["failures"])
    w2 = fresh(
        sources=("synth_denied",),
        denied_rights={"download": "allow", "store": "allow", "train": "allow"},
    )
    rc2, st2, err2 = w2.run("synth_denied")  # 같은 입력에 train = allow → 통과(원인 확인)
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


def test_pr07_sample_units_are_first_n_by_unit_key_hash(fresh):
    """PR-07/§9: 전체 registry 면 단위 열쇠(법령키·판례정보일련번호) 해시 순 앞 N 단위의 문서만 — 해시는 sha256("sample:" + 열쇠)."""
    import hashlib  # noqa: PLC0415

    w = fresh(sources=("law", "precedent"))
    key_of = {
        "law": lambda d: d["metadata"]["src"]["법령키"],
        "precedent": lambda d: str(d["metadata"]["src"]["판례정보일련번호"]),
    }
    for src in ("law", "precedent"):
        in_docs = [
            r
            for p in sorted((w.texts[src][0] / "documents").glob("*.zst"))
            for r in read_jsonl_zst(p)
        ]
        first = sorted(
            {key_of[src](d) for d in in_docs},
            key=lambda k: hashlib.sha256(f"sample:{k}".encode()).hexdigest(),
        )[0]
        want = {d["id"] for d in in_docs if key_of[src](d) == first}
        rc, st, err = w.run(src, limit=1, run=f"s-{src}")
        assert rc == 0, err
        got = {r["id"] for r in _docs(w.out / st["clean"])}
        # registry 단위(판 1 표본 registry 가 아닌 전체)는 더하지 않으므로 앞 1 단위만
        assert got == want, (src, sorted(got ^ want))


def test_kill_and_resume(fresh, world):
    w = fresh()
    rcs, sst, errs = w.run("law", limit=100000)  # 표본(전체 실행 승인의 근거)
    assert rcs == 0, errs
    appr = {"approve": False, "full_run_approval": f"D2-0001@{(w.out / sst['clean']).name}"}
    before = set((w.out / "prep").glob("*/*/manifest.json"))
    rc, st, _err = w.run(
        "law", run="crash", env={"PMODEL_PREP_BREAK": "crash_after_shards:1"}, **appr
    )
    assert rc == 75 and st is None
    assert (
        set((w.out / "prep").glob("*/*/manifest.json")) == before
    )  # 죽은 실행은 manifest 를 남기지 않음
    assert list((w.out / "_partial").glob("*/clean/shard_000000.receipt.json"))
    rc2, st2, err2 = w.run("law", run="resume", **appr)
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
    return post.postcheck(dst, out=world.out)


def _names(probs) -> set[str]:
    return {n for n, _ in probs}


def test_negative_deleted_doc(world):
    probs = _tampered(world, "law", lambda rs: rs[1:])
    assert "prep.docs_accounted" in _names(probs)


def test_negative_merged_table_converted(world):
    """칸 수가 들쭉날쭉한 괘선 표(조건 밖)는 칸 글 줄로 평평해져야 한다(PR-26) — GFM 으로 바꿔 낸 산출물을 postcheck 가 잡는다."""

    def edit(rs):
        n = 0
        for r in rs:
            if r["id"] == "law:9900022025020199002:annex:별표:000200E":
                assert "구분 대상 기간" in r["text"]
                r["text"] = r["text"].replace(
                    "구분 대상 기간\n정기 점검(전 시설) 매년",
                    "| 구분 | 대상 | 기간 |\n| --- | --- | --- |\n| 정기 점검(전 시설) |  | 매년 |",
                )
                n += 1
        assert n == 1
        return rs

    probs = _tampered(world, "law", edit)
    # 다시 정제한 글과 다르면 잡힘 — 어느 이름으로 붙이는지는 구현이 문서의 pii 칸 유무로 가림(source_rules_recheck | pii_recheck)
    assert _names(probs) & {"prep.source_rules_recheck", "prep.pii_recheck"}


def test_negative_pr01b_multiline_joined_with_space(world):
    """PR-01b(판 2): 여러 줄 칸은 구분 기호 「 / 」로 이어 GFM 한 줄로 — 공백으로 이어 낸 산출물을 postcheck 가 잡는다."""

    def edit(rs):
        n = 0
        for r in rs:
            if r["id"] == "law:9900012025010199001:annex:별표:000100E":
                assert "기록 누락 / (반복)" in r["text"]
                r["text"] = r["text"].replace("기록 누락 / (반복)", "기록 누락 (반복)")
                n += 1
        assert n == 1
        return rs

    probs = _tampered(world, "law", edit)
    # 다시 정제한 글과 다르면 잡힘 — 어느 이름으로 붙이는지는 구현이 문서의 pii 칸 유무로 가림(source_rules_recheck | pii_recheck)
    assert _names(probs) & {"prep.source_rules_recheck", "prep.pii_recheck"}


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
    probs = post.postcheck(src, measures=meas)
    assert "prep.ledger_closure" in _names(probs)
