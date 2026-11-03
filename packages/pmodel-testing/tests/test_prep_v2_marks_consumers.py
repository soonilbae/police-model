# SPDX-License-Identifier: Apache-2.0
"""Independent negative controls for prep2 consumer marks and immutable views."""

import copy
import importlib
import json

import pytest
import zstandard


@pytest.fixture(params=["derive", "mix"])
def view(request):
    return importlib.import_module(f"pmodel_{request.param}.prepview")


def row(**over):
    return dict(
        {
            "id": "doc:1",
            "source": "synthetic",
            "input": "cid:1",
            "unit": "doc",
            "dup": None,
            "eval": None,
            "flags": [],
            "hygiene": None,
        },
        **over,
    )


def header(**over):
    return dict(
        {
            "rules": {},
            "inputs": [{"content_id": "cid:1"}],
            "counts": {"marked_docs": 1, "marked_records": 0},
        },
        **over,
    )


@pytest.mark.parametrize(
    "change",
    [
        {"unit": "unknown"},
        {"input": "wrong"},
        {"flags": ["unknown"]},
        {"flags": ["hygiene_fail"]},
        {"hygiene": {"space": 1}},
        {"dup": {"kind": "bogus", "rep_id": "doc:1", "cluster": "c", "of_reserved": False}},
        {"eval": {"kind": "passage", "spans": [{"start": -1, "end": 1}], "eval_refs": []}},
    ],
)
def test_malformed_mark_never_silently_ignored(view, change):
    with pytest.raises(ValueError):
        view.Marks(header(), [row(**change)])


def test_required_coverage_and_legacy_compatibility(view):
    view.require_marks({"producer": {"tool": "prep"}, "contract_version": 1}, None, "cid:1")
    with pytest.raises(ValueError, match="requires marks"):
        view.require_marks({"producer": {"tool": "prep"}, "contract_version": 2}, None, "cid:1")
    marks = view.Marks(header(), [row()])
    view.require_marks({"producer": {"tool": "prep"}, "contract_version": 2}, marks, "cid:1")
    with pytest.raises(ValueError, match="absent"):
        view.require_marks({}, marks, "wrong")
    assert marks.get("wrong", "doc", "doc:1") is None


def test_duplicate_and_eval_training_policy(view):
    for kind in ["item", "item_answer"]:
        mark = row(eval={"kind": kind, "spans": [], "eval_refs": []})
        assert view.mark_drop(mark) == "eval_overlap"
        assert view.mark_drop(mark, train=False) is None
    assert view.mark_drop(row(dup={"rep_id": "doc:1", "of_reserved": False})) is None
    assert view.mark_drop(row(dup={"rep_id": "doc:1", "of_reserved": True})) == "reserved_duplicate"
    assert view.mark_drop(row(dup={"rep_id": "other", "of_reserved": False})) == "duplicate"
    with pytest.raises(ValueError, match="order"):
        view.Marks(header(), [row(), row()])


def test_qa_instruction_only_original_coordinates_untouched(view):
    record = {
        "prompt": {"instruction": "labeler", "question": "Q", "context": "original"},
        "answer": {"start": 0, "text": "original"},
    }
    original = copy.deepcopy(record)
    got = view.record_view(record, row(flags=["labeler_instruction"]))
    assert got["prompt"] == {"question": "Q", "context": "original"}
    assert got["answer"] == original["answer"] and record == original
    for flag in ["hygiene_fail", "mask_tag"]:
        assert view.record_view(record, row(flags=[flag])) is None
    assert (
        view.record_view(record, row(eval={"kind": "passage", "spans": [], "eval_refs": []}))
        is None
    )


@pytest.mark.parametrize("span", [(-1, 2), (0, 20), (2, 1), (True, 2)])
def test_bad_span_fail_closed(view, span):
    with pytest.raises(ValueError):
        view.cut_spans("가나다", [span])


def test_union_uses_unicode_character_offsets(view):
    assert view.cut_spans("가나다라마바사", [(1, 3), (2, 4), (4, 5)]) == "가바사"
    assert view.cut_spans("가나다", []) == "가나다"


def test_sidecar_misalignment_rejected(view, tmp_path):
    def write(p, records):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(
            zstandard.ZstdCompressor().compress(
                ("\n".join(json.dumps(r) for r in records) + "\n").encode()
            )
        )

    write(
        tmp_path / "documents/shard_000000.jsonl.zst",
        [{"id": "doc:1", "text": "가나다", "attributes": {}, "page_spans": []}],
    )
    write(
        tmp_path / "attributes/pmodel__prep__table_digit_low/shard_000000.jsonl.zst",
        [{"id": "different", "attributes": {}}],
    )
    with pytest.raises(ValueError, match="sidecar_alignment"):
        list(view.documents(tmp_path, "cid:1", None, train=True))


@pytest.mark.parametrize("bad", [None, "item_key", "unit_id"])
def test_mix_study_record_registry_boundary(tmp_path, bad):
    from pmodel_mix.typechecks import registry_problems  # noqa: PLC0415 — mix 전용 경계 시험

    unit = {
        "unit_id": "record:qa:synthetic:1",
        "kind": "record",
        "source": "synthetic",
        "doc_id": "qa:synthetic:1",
        "item_key": None,
        "group_id": "group:synthetic",
        "reason": "case_reserve",
        "train_policy": "exclude_item",
    }
    if bad == "item_key":
        unit["item_key"] = "unexpected"
    elif bad == "unit_id":
        unit["unit_id"] = "doc:qa:synthetic:1"
    (tmp_path / "units").mkdir()
    (tmp_path / "units/shard_000000.jsonl.zst").write_bytes(
        zstandard.ZstdCompressor().compress((json.dumps(unit) + "\n").encode())
    )
    (tmp_path / "registry.json").write_text(
        json.dumps(
            {
                "version": "v0",
                "purpose": "study",
                "rules_version": 1,
                "seed": 0,
                "regroup_keys": [],
                "sources": ["synthetic"],
                "inputs": [],
                "counts": {"case_reserve": 1},
            }
        )
    )
    problems, _, rows = registry_problems(tmp_path)
    if bad is None:
        assert not problems
        assert rows == [unit]
    else:
        assert any(key == "unit.required_fields" for key, _ in problems)
