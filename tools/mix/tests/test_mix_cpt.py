# SPDX-License-Identifier: Apache-2.0
"""mix cpt 종단·단위 시험(합성 상류 + 시험용 training·blocklist·tokenizer_line) — MX-01~06·재개·golden·음성 대조."""

from __future__ import annotations

import json
import shutil
import struct
from pathlib import Path

import mix_fixture as X
from pmodel_core import manifest as mf
from pmodel_mix import binidx as B
from pmodel_mix import checks, norm
from pmodel_mix.shards import read_jsonl_zst

REPO = Path(__file__).resolve().parents[3]


def _art(w) -> Path:
    rc, st, err = w.result
    assert rc == 0, err
    return w.out / st["binidx"]


def _rows(d: Path) -> list[dict]:
    return list(read_jsonl_zst(d / "docs.jsonl.zst"))


def _meas(d: Path) -> dict:
    return json.loads((d / "measures.json").read_text())


def test_complete_and_standalone_postcheck(world):
    d = _art(world)
    m = mf.read_manifest(d)
    assert (
        m["type"] == "binidx"
        and m["tokenizer_line"] == mf.read_manifest(world.tok)["tokenizer_line"]
    )
    roles = sorted(p["role"] for p in m["parents"])
    assert roles == [
        "blocklist",
        "corpus",
        "corpus",
        "corpus",
        "derived",
        "marks",
        "registry",
        "tokenizer",
    ]
    assert checks.postcheck(d) == []


def test_mx01_exclusions_and_keep_in_cpt(world):
    ids = {r["doc_id"] for r in _rows(_art(world))}
    assert "prec:990001" not in ids  # exclude_doc(시점 분리)
    assert "prec:990006" not in ids  # 상류 제외 라벨(empty_body)
    assert (
        "law:9900012025010199001" in ids
    )  # exclude_item 단위가 있는 법령 본문은 들어감(D2-0125 keep_in_cpt)
    led = _meas(_art(world))["mix.ledger"]
    assert led["dropped"]["exclude_doc"] == 1 and led["dropped"]["excluded_upstream"] >= 2
    assert all(r["doc_role"] == "corpus" for r in _rows(_art(world)))


def test_mx02_blocklist_dropped_and_residual_zero(world):
    meas = _meas(_art(world))
    assert meas["mix.blocklist_dropped"] == 1 and meas["mix.blocklist_residual"] == 0
    assert meas["mix.ledger"]["dropped"]["blocklist"] == 1
    ids = {r["doc_id"] for r in _rows(_art(world))}
    assert X.BLOCKED["id"] not in ids and X.TRAIN_RECORDS[0]["id"] in ids


def test_mx02_negative_empty_blocklist_lets_record_in(fresh):
    w = fresh()
    w.block = X.make_blocklist(w.out, w.reg, w.units, items=[], name="empty-blocklist")
    rc, st, err = w.run(run="empty")
    assert rc == 0, err
    d = w.out / st["binidx"]
    assert (
        X.BLOCKED["id"] in {r["doc_id"] for r in _rows(d)}
        and _meas(d)["mix.blocklist_dropped"] == 0
    )


def test_mx03_index_eos_and_retokenize(world):
    d = _art(world)
    blend = json.loads((d / "blend.json").read_text())
    for ds in blend["datasets"]:
        probs, idx = B.read_index(d / f"{ds['path']}.idx")
        assert (
            probs == []
            and sum(idx["lengths"]) == ds["tokens"]
            and len(idx["lengths"]) == ds["docs"]
        )
        toks = B.read_tokens(d / f"{ds['path']}.bin", 0, ds["tokens"])
        ends = [sum(idx["lengths"][: i + 1]) - 1 for i in range(ds["docs"])]
        assert all(toks[e] == blend["doc_sep_id"] for e in ends)
    assert abs(sum(ds["weight"] for ds in blend["datasets"]) - 1.0) < 1e-9
    assert (
        blend["doc_sep_id"] == 248044 and "eos_id" not in blend
    )  # <|endoftext|>, 대화 끝 <|im_end|> 248046 아님(D2-0189 ⑩)


def test_mx03_negative_bin_byte_changed(world):
    src = _art(world)
    dst = world.out / "mix" / "tamper" / "000000000000"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    (dst / "manifest.json").unlink()
    b = dst / "data" / "law-clean.bin"
    data = bytearray(b.read_bytes())
    data[0] ^= 0xFF
    b.write_bytes(bytes(data))
    names = {n for n, _ in checks.postcheck(dst, out=world.out)}
    assert "mix.retokenize" in names or "binidx.index_consistent" in names


def test_mx04_train_deny_rejected(fresh):
    w = fresh()
    rc, st, _err = w.run(run="deny", corpus=("law", "synth_denied"), derived=False)
    assert rc == 2 and st["error_type"] == "rights_action_denied"
    assert not list((w.out / "mix").glob("*/*/manifest.json")) if (w.out / "mix").exists() else True
    rc2, st2, err2 = w.run(
        run="allow", corpus=("law",), derived=False
    )  # 같은 꾸러미에서 deny 입력만 빼면 통과
    assert rc2 == 0, err2


def test_mx05_deterministic_and_workers(world, fresh):
    a = mf.read_manifest(_art(world))["content_id"]
    w = fresh()
    rc, st, err = w.run(run="again", num_workers=4, log_level="debug")
    assert rc == 0, err
    assert mf.read_manifest(w.out / st["binidx"])["content_id"] == a
    rc2, st2, _ = w.run(run="again2")
    assert st2["cached"] == {"binidx": True}


def test_mx06_tokenizer_probe_mismatch(fresh):
    w = fresh(sources=("law",))
    snap = X.tokenizer_snapshot()
    w.tok = X.make_tokenizer_line(w.out, snap, name="tampered-tokenizer", tamper_probe=True)
    rc, st, _err = w.run(run="tamper", corpus=("law",))
    assert rc == 2 and st["error_type"] == "edges_tokenizer_mismatch"


def test_registry_same_rejects_other_registry(fresh):
    w = fresh(sources=("law",))
    reg2, _ = X.PF.make_registry(w.out, w.texts, name="other-registry", units=())
    rc, st, _err = w.run(run="other", corpus=("law",), registry=X.ref(w.out, reg2, "r"))
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert {f["item"] for f in st["failures"]} >= {"inputs.registry_same"}


def test_unknown_norm_rejected(fresh):
    w = fresh(sources=("law",))
    w.block = X.make_blocklist(
        w.out, w.reg, w.units, items=w.items, name="norm2-blocklist", norm_version="norm-2"
    )
    rc, st, _err = w.run(run="norm2", corpus=("law",))
    assert rc == 2 and "inputs.blocklist_norm" in {f["item"] for f in st["failures"]}


def test_vl03_registered_unit_record_rejected_at_precheck(fresh):
    w = fresh(sources=("law",))
    bad = X.training_record(
        "article_number",
        "law",
        X.LAW_DOC,
        "제3조",
        "「가상치안질서법」에서 「순찰구역의 지정」을(를) 정한 조문은 무엇입니까?",
        "제3조",
        ["제2조", "제5조", "제3조", "제5조의2"],
    )
    w.train = X.make_training(
        w.out, w.clean["law"], w.reg, name="leaky-train", records=(*X.TRAIN_RECORDS, bad)
    )
    rc, st, _err = w.run(run="leak", corpus=("law",))
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert any("split.no_registered_units" in f["message"] for f in st["failures"])


def test_limit_sample_and_kill_resume(fresh, world):
    w = fresh()
    rc, st, err = w.run(run="s", limit=3)
    assert rc == 0, err
    d = w.out / st["binidx"]
    meas = _meas(d)
    assert (
        meas["mix.sample"]["limit"] == 3
        and meas["mix.extrapolated_full"]["basis"]["by"] == "문서"
        and meas["mix.extrapolated_full"]["memory_rule"] == "holds_units"
    )
    assert all(v["in"] <= 3 for v in meas["mix.ledger"]["by_input"].values())
    rc, st, _ = w.run(run="crash", env={"PMODEL_MIX_BREAK": "crash_after_chunks:2"})
    assert rc == 75 and st is None
    rc2, st2, err2 = w.run(run="resume")
    assert rc2 == 0, err2
    m = mf.read_manifest(w.out / st2["binidx"])
    assert (
        m["resumed_from"] is not None
        and m["content_id"] == mf.read_manifest(_art(world))["content_id"]
    )


def test_golden_mmidx_layout():
    """Megatron-Core `_IndexWriter` 꼴(머리·판·dtype·수·길이·포인터·문서 색인) — 손으로 쓴 기대 바이트."""
    want = (
        b"MMIDIDX\x00\x00"
        + struct.pack("<QBQQ", 1, 4, 2, 3)
        + struct.pack("<2i", 3, 2)
        + struct.pack("<2q", 0, 12)
        + struct.pack("<3q", 0, 1, 2)
    )
    assert B.index_bytes([3, 2]) == want
    assert B.tokens_bytes([1, 2, 248046]) == struct.pack("<3i", 1, 2, 248046)


def test_norm1_matches_contract_text_and_pbench_copy():
    assert norm.norm(" 제３조（목적）！ ABC ") == "제３조목적abc"
    k = norm.keys("질문입니다?", "답")
    assert k["question"].startswith("sha256:") and k["question"] != k["question_answer"]
    pb = REPO / "tools/pbench/src/pmodel_pbench/norm.py"
    if pb.is_file():
        import importlib.util  # noqa: PLC0415

        spec = importlib.util.spec_from_file_location("pbench_norm_copy", pb)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        for q, a in (("「가」에서 무엇?", "제3조의2"), ("Ｑ  ： 판단(적극)", "적극"), ("", "")):
            assert (
                mod.key_question(q) == k_of(q, a)["question"]
                and mod.key_question_answer(q, a) == k_of(q, a)["question_answer"]
            )
            assert mod.NORM_VERSION == norm.NORM_VERSION


def k_of(q: str, a: str) -> dict[str, str]:
    return norm.keys(q, a)


def test_copies_identical_to_sources():
    """같은 규칙이 두 곳: ckpt tokline 의 바이트 사본, prep textrules 의 발췌(textcheck — 같은 입력에 같은 답)."""
    a, b = (
        REPO / "tools/ckpt/src/pmodel_ckpt/tokline.py",
        REPO / "tools/mix/src/pmodel_mix/tokline.py",
    )
    if a.is_file():
        assert a.read_bytes() == b.read_bytes(), f"{b} 가 {a} 와 다름 — 다시 복사"
    from pmodel_mix import textcheck as tc  # noqa: PLC0415

    pr = REPO / "tools/prep/src/pmodel_prep/textrules.py"
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("prep_textrules_ref", pr)
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)  # type: ignore[union-attr]
    up = X.PF.load_upstream_module()
    samples = [
        up.FINE_TABLE,
        up.MERGED_TABLE,
        "- 항목\n    ```text\n    ┃a│b┃\n    ```",
        "| a | b |\n| --- | --- |\n| 1 |",
        "```text\n열림",
        "[PII:phone] 와 [PII:email] [PII:phone]",
        "#### 깊은 헤딩\n<!-- x -->",
    ]
    for t in samples:
        assert tc.box_blocks(t) == ref.box_blocks(t)
        assert tc.dialect_problems(t) == ref.dialect_problems(t)
        assert tc.marker_counts(t) == ref.marker_counts(t)
