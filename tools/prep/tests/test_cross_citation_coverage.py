# SPDX-License-Identifier: Apache-2.0
"""PR-38: citation coverage is global within one evaluation segment only."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import prep_v2_world as W
import pytest
import test_prep_v2_dev as DEV
from pmodel_prep import cross as CX
from pmodel_prep import evalmatch as EM


def match_row(
    identifier: str, *, canonical: bool = False, unit: str = "doc",
    kind: str = "passage", start: int = 0, end: int = 80,
    segment: int | None = 2, reserved: bool = False, answer: bool = False,
    legacy: bool = False,
) -> list:
    row = [0, kind, start, end, identifier, unit, "canon" if canonical else "proc",
           int(canonical), int(reserved), None if unit == "doc" else "evidence[0].text",
           10, 10 + end - start, end - start, int(answer), 0]
    return row if legacy else [*row, segment]


def classify(tmp_path: Path, rows: list[list]) -> tuple[dict, dict]:
    cp = SimpleNamespace(
        ix=SimpleNamespace(refs=["0123456789ab"], sources=["synthetic"]),
        p=SimpleNamespace(eval_overlap=SimpleNamespace(citation_doc_count_over=10)),
        cleans=[SimpleNamespace(m={"content_id": "merkle:sha256:" + "0" * 64})],
        qas=[SimpleNamespace(m={"content_id": "merkle:sha256:" + "1" * 64})],
    )
    folder = tmp_path / "A"
    folder.mkdir()
    (folder / "matches_000.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    status = CX.phase_eval(cp, tmp_path)
    marks = {}
    for path in sorted((tmp_path / "E").glob("run_*.jsonl")):
        marks.update((row["id"], row["eval"]) for row in map(json.loads, path.read_text().splitlines()))
    return marks, status["st"]


@pytest.mark.parametrize("legacy", [False, True])
def test_canonical_covers_processed_and_qa_in_small_cohort(tmp_path: Path, legacy: bool) -> None:
    rows = [match_row("canon", canonical=True, legacy=legacy),
            match_row("processed", legacy=legacy),
            match_row("qa", unit="record", legacy=legacy)]
    marks, stats = classify(tmp_path, rows)
    assert not marks
    assert stats["citation_80_plus"] == 3


@pytest.mark.parametrize("start,end,citation", [(10, 70, True), (80, 120, False), (60, 100, False)])
def test_canonical_requires_containment_not_overlap(
    tmp_path: Path, start: int, end: int, citation: bool
) -> None:
    marks, stats = classify(tmp_path, [match_row("canon", canonical=True),
                                      match_row("processed", start=start, end=end)])
    assert "canon" not in marks
    assert ("processed" not in marks) == citation
    if not citation:
        assert marks["processed"]["kind"] == "passage"
        assert stats["passage"] == 1


@pytest.mark.parametrize("answer", [False, True])
def test_stem_never_uses_citation_exception(tmp_path: Path, answer: bool) -> None:
    rows = [match_row("canon", canonical=True, kind="stem", answer=answer),
            match_row("processed", kind="stem", answer=answer),
            match_row("qa", kind="stem", unit="record", answer=answer)]
    marks, stats = classify(tmp_path, rows)
    assert {row["kind"] for row in marks.values()} == {"item_answer" if answer else "item"}
    assert not any(key.startswith("citation") for key in stats)


def test_reserved_canonical_keeps_existing_citation_exception(tmp_path: Path) -> None:
    marks, stats = classify(tmp_path, [match_row("canon", canonical=True, reserved=True),
                                      match_row("processed")])
    assert not marks
    assert stats["citation_80_plus"] == 2


@pytest.mark.parametrize("unreserved,reserved,citation", [(10, 0, False), (10, 1, False), (11, 1, True)])
def test_frequency_threshold_and_reserved_exclusion_unchanged(
    tmp_path: Path, unreserved: int, reserved: int, citation: bool
) -> None:
    rows = [match_row(f"doc:{i}") for i in range(unreserved)]
    rows += [match_row(f"reserved:{i}", reserved=True) for i in range(reserved)]
    marks, stats = classify(tmp_path, rows)
    assert (not marks) == citation
    if citation:
        assert stats["citation_80_plus"] == len(rows)
    else:
        assert len(marks) == len(rows)
        assert all(row["kind"] == "passage" for row in marks.values())


@pytest.mark.parametrize("kind", ["answer", "passage"])
def test_same_coordinates_in_different_segments_do_not_share_canonical(
    tmp_path: Path, kind: str
) -> None:
    rows = [match_row("canon", canonical=True, kind=kind, segment=2),
            match_row("processed", kind=kind, segment=3),
            match_row("qa", kind=kind, unit="record", segment=3)]
    marks, stats = classify(tmp_path, rows)
    assert set(marks) == {"processed", "qa"}
    assert all(row["kind"] == "passage" for row in marks.values())
    assert stats["citation_80_plus"] == 1


def test_frequency_does_not_accumulate_across_distinct_segments(tmp_path: Path) -> None:
    rows = [match_row(f"doc:{i}", segment=i) for i in range(11)]
    marks, stats = classify(tmp_path, rows)
    assert len(marks) == 11
    assert stats["passage"] == 11


def training_qa(text: str) -> dict:
    return {"id": "qa:pqa:1", "source": "pqa",
            "prompt": {"question": "별개 합성 질문", "instruction": None, "options": [], "context_mode": "none"},
            "answer": {"text": "별개 합성 답"}, "evidence": [{"text": text}], "metadata": {}}


@pytest.mark.parametrize("same_segment", [True, False])
def test_full_cross_global_canonical_and_distinct_evidence_segments(
    tmp_path: Path, same_segment: bool
) -> None:
    # Generated syllables only: never a real evaluation item or source passage.
    first = "".join(chr(0xAC00 + i) for i in range(64))
    second = "".join(chr(0xB098 + i) for i in range(64))
    item = DEV._eval_item(1, "서로 분리한 합성 평가 질문 줄기입니다")
    item["evidence"] = [{"text": first}, {"text": second}]
    text = first if same_segment else second
    world = DEV._cross_world(
        tmp_path, canon=[W.text_doc("canon:1", "정본 앞 " + first + " 정본 뒤", "canon")],
        proc=[W.text_doc("proc:1", "가공 앞 " + text + " 가공 뒤", "proc")],
        eval_items=[item], train_qa=[training_qa(text)],
    )
    rc, state, error = W.run_prep(world["out"], tmp_path / "cross-run", "cross", world["cp"], name="citation-marks")
    assert rc == 0, error
    directory = world["out"] / state["marks"]
    marks = DEV._marks(directory)
    assert not (marks.get("canon:1") or {}).get("eval")
    for identifier in ("proc:1", "qa:pqa:1"):
        value = (marks.get(identifier) or {}).get("eval")
        if same_segment:
            assert value is None
        else:
            assert value and value["kind"] == "passage"
    measures = json.loads((directory / "measures.json").read_text())
    assert measures["prep.eval_overlap_spans"]["passage"] == (0 if same_segment else 2)
    # The real matcher must distinguish two same-kind, equal-coordinate segments.
    index = EM.build_index([world["eval_qa"]], {item["id"]}, 12)
    norm, mapping = EM.norm_with_map(first + " " + second)
    matches = [match for match in EM.find_matches(index, norm, mapping) if match.kind == "passage"]
    assert len(matches) == 2
    assert len({match.segment_id for match in matches}) == 2
    assert {(match.e_start, match.e_end) for match in matches} == {(0, 64)}
    assert EM.Match(0, "passage", 0, 64, 0, 64, 64).segment_id is None
