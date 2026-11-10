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
    identifier: str,
    *,
    canonical: bool = False,
    unit: str = "doc",
    kind: str = "passage",
    start: int = 0,
    end: int = 80,
    segment: int | None = 2,
    reserved: bool = False,
    answer: bool = False,
    legacy: bool = False,
) -> list:
    row = [
        0,
        kind,
        start,
        end,
        identifier,
        unit,
        "canon" if canonical else "proc",
        int(canonical),
        int(reserved),
        None if unit == "doc" else "evidence[0].text",
        10,
        10 + end - start,
        end - start,
        int(answer),
        0,
    ]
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
        marks.update(
            (row["id"], row["eval"]) for row in map(json.loads, path.read_text().splitlines())
        )
    return marks, status["st"]


@pytest.mark.parametrize("legacy", [False, True])
def test_canonical_covers_processed_and_qa_in_small_cohort(tmp_path: Path, legacy: bool) -> None:
    rows = [
        match_row("canon", canonical=True, legacy=legacy),
        match_row("processed", legacy=legacy),
        match_row("qa", unit="record", legacy=legacy),
    ]
    marks, stats = classify(tmp_path, rows)
    assert not marks
    assert stats["citation_80_plus"] == 3


@pytest.mark.parametrize("start,end,citation", [(10, 70, True), (80, 120, False), (60, 100, False)])
def test_canonical_requires_containment_not_overlap(
    tmp_path: Path, start: int, end: int, citation: bool
) -> None:
    marks, stats = classify(
        tmp_path, [match_row("canon", canonical=True), match_row("processed", start=start, end=end)]
    )
    assert "canon" not in marks
    assert ("processed" not in marks) == citation
    if not citation:
        assert marks["processed"]["kind"] == "passage"
        assert stats["passage"] == 1


@pytest.mark.parametrize("answer", [False, True])
def test_document_stem_inside_canonical_is_citation_but_qa_stem_is_item(
    tmp_path: Path, answer: bool
) -> None:
    """D2-0421: 비정본 문서의 줄기도 정본이 통째 포함하면 인용(셈만). QA 기록의 줄기는 인용 예외 없음(item 유지)."""
    rows = [
        match_row("canon", canonical=True, kind="stem", answer=answer),
        match_row("processed", kind="stem", answer=answer),
        match_row("qa", kind="stem", unit="record", answer=answer),
    ]
    marks, stats = classify(tmp_path, rows)
    assert set(marks) == {"qa"}
    assert marks["qa"]["kind"] == ("item_answer" if answer else "item")
    assert stats["citation_80_plus"] == 2


def test_reserved_canonical_keeps_existing_citation_exception(tmp_path: Path) -> None:
    marks, stats = classify(
        tmp_path, [match_row("canon", canonical=True, reserved=True), match_row("processed")]
    )
    assert not marks
    assert stats["citation_80_plus"] == 2


@pytest.mark.parametrize(
    "unreserved,reserved,citation", [(10, 0, False), (10, 1, False), (11, 1, True)]
)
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
    rows = [
        match_row("canon", canonical=True, kind=kind, segment=2),
        match_row("processed", kind=kind, segment=3),
        match_row("qa", kind=kind, unit="record", segment=3),
    ]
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
    return {
        "id": "qa:pqa:1",
        "source": "pqa",
        "prompt": {
            "question": "별개 합성 질문",
            "instruction": None,
            "options": [],
            "context_mode": "none",
        },
        "answer": {"text": "별개 합성 답"},
        "evidence": [{"text": text}],
        "metadata": {},
    }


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
        tmp_path,
        canon=[W.text_doc("canon:1", "정본 앞 " + first + " 정본 뒤", "canon")],
        proc=[W.text_doc("proc:1", "가공 앞 " + text + " 가공 뒤", "proc")],
        eval_items=[item],
        train_qa=[training_qa(text)],
    )
    rc, state, error = W.run_prep(
        world["out"], tmp_path / "cross-run", "cross", world["cp"], name="citation-marks"
    )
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


@pytest.mark.parametrize("answer", [False, True])
@pytest.mark.parametrize("reserved", [False, True])
@pytest.mark.parametrize("end,bucket", [(45, "citation_under_80"), (80, "citation_80_plus")])
def test_r3_canonical_stem_count_only_and_no_mark(
    tmp_path: Path, answer: bool, reserved: bool, end: int, bucket: str
) -> None:
    """D2-0370: source documents stay available even when an exam quotes the stem."""
    marks, stats = classify(
        tmp_path,
        [
            match_row(
                "canonical-law",
                canonical=True,
                kind="stem",
                answer=answer,
                reserved=reserved,
                end=end,
            )
        ],
    )
    assert marks == {}
    assert stats[bucket] == 1
    assert stats.get("item", 0) == stats.get("item_answer", 0) == 0


@pytest.mark.parametrize("answer", [False, True])
def test_r3_qa_stem_never_inherits_source_citation(tmp_path: Path, answer: bool) -> None:
    rows = [
        match_row("source-law", canonical=True, kind="stem"),
        match_row("noncanonical-copy", unit="record", kind="stem", answer=answer),
    ]
    # 정본이 통째 포함하고 학습 문서 여럿에 되풀이돼도 QA 기록의 줄기는 인용으로 면제되지 않는다(D2-0421 은 문서에만).
    rows += [match_row(f"copy-{i}", kind="stem") for i in range(11)]
    rows += [match_row(f"qa-copy-{i}", unit="record", kind="stem") for i in range(3)]
    marks, stats = classify(tmp_path, rows)
    assert "source-law" not in marks
    assert marks["noncanonical-copy"]["kind"] == ("item_answer" if answer else "item")
    assert all(f"qa-copy-{i}" in marks for i in range(3))
    assert not any(f"copy-{i}" in marks for i in range(11))
    assert stats["citation_80_plus"] == 12  # 정본 1 + 문서 사본 11(D2-0421: 정본 포함 → 인용)


def test_r3_cross_matcher_and_marks_end_to_end(tmp_path: Path) -> None:
    # Synthetic non-word syllables: no protected evaluation text is copied.
    stem = "".join(chr(0xAC00 + i) for i in range(64))
    unrelated = "".join(chr(0xB098 + i) for i in range(64))
    qa = training_qa(unrelated)
    qa["prompt"]["question"] = stem
    world = DEV._cross_world(
        tmp_path,
        canon=[W.text_doc("canon:stem", stem, "canon")],
        proc=[
            W.text_doc("proc:stem", stem, "proc"),
            W.text_doc("proc:negative", unrelated, "proc"),
        ],
        eval_items=[DEV._eval_item(1, stem)],
        train_qa=[qa],
    )
    rc, state, error = W.run_prep(
        world["out"], tmp_path / "cross-run", "cross", world["cp"], name="r3-marks"
    )
    assert rc == 0, error
    directory = world["out"] / state["marks"]
    marks = DEV._marks(directory)
    assert not (marks.get("canon:stem") or {}).get("eval")
    assert not (marks.get("proc:negative") or {}).get("eval")
    # D2-0421: 비정본 문서(proc:stem)의 줄기는 정본이 통째 포함해 인용(표시 없음) — QA 기록(qa:pqa:1)만 item
    assert not (marks.get("proc:stem") or {}).get("eval")
    assert marks["qa:pqa:1"]["eval"]["kind"] == "item"
    measures = json.loads((directory / "measures.json").read_text())
    assert measures["prep.eval_overlap_spans"]["citation_under_80"] == 2  # 정본 문서 + 비정본 문서
    assert sum(bool(row.get("eval")) for row in marks.values()) == 1
    # 「법조문 인용 문항」 셈 — 평가 원천별(번호만, 평가 글자 없음)
    assert measures["prep.eval_overlap_records"]["citation_stem_by_eval_source"] == {
        "evalsrc": {"spans": 2, "eval_items": 1, "docs": 2, "docs_noncanonical": 1}
    }


def test_r3_negative_control_old_stem_policy_is_detected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """음성 대조: 옛 정책(D2-0370 문안 — 비정본 문서의 줄기는 인용 판정 없이 item)으로 되돌린 사본은 위 기대를 어긴다."""
    rows = [
        match_row("canonical-law", canonical=True, kind="stem"),
        match_row("processed", kind="stem"),
    ]
    (tmp_path / "now").mkdir()
    (tmp_path / "legacy").mkdir()
    marks, _ = classify(tmp_path / "now", rows)
    assert not marks
    monkeypatch.setattr(CX, "stem_doc_class", lambda **_kw: "item")
    legacy, stats = classify(tmp_path / "legacy", rows)
    assert legacy["processed"]["kind"] == "item"
    assert stats["citation_80_plus"] == 1
