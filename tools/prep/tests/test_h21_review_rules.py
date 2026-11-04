# SPDX-License-Identifier: Apache-2.0
"""H21: 구현 역할과 분리한 검증 기준. 실제 보호 문항은 사용하지 않는다."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import prep_v2_world as W
import pytest
from pmodel_derive import prepview as DV
from pmodel_mix import prepview as MV
from pmodel_prep import cross as C
from pmodel_prep import dedup as D
from pmodel_prep import pages as P
from pmodel_prep import qahygiene as Q
from pmodel_prep.cross import qa_fields
from pmodel_prep.params import FigurePolicy, NearGuard, QaPolicy


def policy():
    return QaPolicy.model_validate(W.cfg("qa_policy"))


def count(rec, monkeypatch):
    monkeypatch.setattr(Q.hygiene, "gate", lambda *a, **kw: SimpleNamespace(items={"space": 1}))

    return Q.counts(rec, qa_fields(rec), None, policy())


def test_minor_is_observed_and_legacy_fail_still_drops(monkeypatch):
    rec = {"prompt": {"question": "가상 질문"}, "answer": {"text": "가상 답"}}
    c = count(rec, monkeypatch)
    assert Q.flags(c, policy()) == ["hygiene_mark"]
    for v in (DV, MV):
        assert v.mark_drop({"flags": ["hygiene_mark"], "hygiene": {"space": 1}}) is None
        assert v.mark_drop({"flags": ["hygiene_fail"], "hygiene": {"space": 1}}) == "hygiene_fail"
    assert Q.flags(c, None) == ["hygiene_fail"]


@pytest.mark.parametrize(
    "rec,reason",
    [
        ({"prompt": {"question": "가상 질문"}}, "missing_answer"),
        (
            {
                "prompt": {
                    "question": "\n".join(f"[{i}](https://invalid.test/{i})" for i in range(15))
                },
                "answer": {"text": "목록"},
            },
            "link_list",
        ),
        (
            {
                "prompt": {"question": "FICTION TITLE\nCHAPTER 3"},
                "answer": {"text": "FICTION TITLE\nCHAPTER 3\nfiction"},
            },
            "unpaired_title",
        ),
        (
            {"prompt": {"question": "def sample():\nreturn 1"}, "answer": {"text": "손상된 코드"}},
            "code_damage",
        ),
    ],
)
def test_unusable_has_exclusion_not_just_mark(rec, reason, monkeypatch):
    c = count(rec, monkeypatch)
    assert c[reason] == 1 and "hygiene_fail" in Q.flags(c, policy())


@pytest.mark.parametrize(
    "rec",
    [
        {"prompt": {"question": "def sample():\n    return 1"}, "answer": {"text": "정상 코드"}},
        {"prompt": {"question": "보기 고르기"}, "answer": {"kind": "choice", "option_id": "a"}},
        {"prompt": {"question": "거짓인가?"}, "answer": {"kind": "boolean", "value": False}},
        {"dialogue": {"messages": [{"role": "assistant", "text": "정상 응답"}]}},
        {"preference": {"chosen": "정상 응답"}},
    ],
)
def test_structured_answer_and_correct_code_are_kept(rec, monkeypatch):
    assert not any(count(rec, monkeypatch)[k] for k in Q.UNUSABLE)


def figure_record():
    chunks = [
        ("text", "그림 1을 참고하면 본문이다."),
        ("figure", "<!-- figure: 1 -->"),
        ("caption", "그림 1 설명"),
        ("table", "<table><tr><td>값</td></tr></table>"),
        ("caption", "표 1 수치"),
        ("text", "그림 2를 비교한다."),
    ]
    text = ""
    blocks = []
    for kind, chunk in chunks:
        start = len(text)
        text += chunk + "\n\n"
        blocks.append(
            {"kind": kind, "page": 1, "start_char": start, "end_char": start + len(chunk)}
        )
    return {
        "md": text,
        "blocks": blocks,
        "page_map": [{"page": 1, "label": None, "start_char": 0, "end_char": len(text)}],
        "figures": [dict(blocks[1], n=1)],
    }


def test_figure_and_caption_offsets_survive_marker_removal():
    rec = figure_record()
    pol = FigurePolicy.model_validate(W.cfg("figure_policy"))
    buf, _ = P.build(rec, book=False, near_empty=10, roles_mark=[], figure_policy=pol)
    cut = MV.cut_spans(buf.text, [(a, b) for a, b, _ in buf.spans("figure_excluded") if a < b])
    assert "그림 1 설명" not in cut
    assert "그림 1을 참고" in cut and "표 1 수치" in cut and "그림 2를 비교" in cut
    assert "그림 1 설명" in buf.text
    assert "figure_excluded" in MV.DROP_ATTRS and "figure_excluded" in DV.DROP_ATTRS


def test_hwp_no_blocks_caption_and_no_figure_negative():
    rec = figure_record()
    rec["blocks"] = []
    pol = FigurePolicy.model_validate(W.cfg("figure_policy"))
    assert any(k == "caption_line" for _, _, k in P.figure_spans(rec, pol))
    rec["figures"] = []
    assert P.figure_spans(rec, pol) == []


def test_guard_does_not_confuse_same_case_with_identical_version():
    guard = NearGuard.model_validate(W.cfg("near_dup")["guard"])
    ident = (("2020도123",), "대법원", "20200101")
    text = "가나다라마바사아자차카타파하" * 100
    assert D.guard_pair(text, text, ident, ident, "precedent", "precedent", guard)
    assert not D.guard_pair(
        text, text, ident, (("2020도124",), "대법원", "20200101"), "precedent", "precedent", guard
    )
    assert not D.guard_pair(
        text, text, ident, (ident[0], "고등법원", "20200101"), "precedent", "precedent", guard
    )
    assert not D.guard_pair(text, text + text[:300], ident, ident, "precedent", "precedent", guard)
    changed = text[:500] + "차" * 100 + text[600:]
    assert not D.guard_pair(text, changed, ident, ident, "precedent", "precedent", guard)
    assert D.unmatched_max(text, changed) == D.unmatched_max(changed, text)


def test_consumer_copies_are_identical():
    root = Path(__file__).resolve().parents[3]
    assert (root / "tools/derive/src/pmodel_derive/prepview.py").read_bytes() == (
        root / "tools/mix/src/pmodel_mix/prepview.py"
    ).read_bytes()


def test_rejected_candidate_creates_no_cluster_and_chain_cannot_bridge(tmp_path, monkeypatch):

    policy = SimpleNamespace(
        threshold=0.8, guard=SimpleNamespace(component_max_docs=32), precision_sample_pairs=0
    )
    cp = SimpleNamespace(
        p=SimpleNamespace(near_dup=policy),
        excl_doc_units=set(),
        doc_units=set(),
        rank={},
        cleans=[SimpleNamespace(m={"content_id": "merkle:sha256:" + "0" * 64})],
    )
    folder = tmp_path / "A"
    folder.mkdir()
    (folder / "docinfo_000.jsonl").write_text(
        "".join(
            json.dumps([i, 0, f"doc:{i}", "precedent", 100, [], f"hash{i}"]) + "\n"
            for i in range(3)
        )
    )
    (folder / "bands_000.jsonl").write_text("".join(json.dumps([1, i]) + "\n" for i in range(3)))

    class Store:
        def __init__(self, *a):
            pass

        def shingles(self, i):
            return frozenset([1, 2])

        def guarded(self, a, b):
            return {a, b} != {0, 2}

        def doc_id(self, i):
            return f"doc:{i}"

    monkeypatch.setattr(C, "DocStore", Store)
    monkeypatch.setattr(C.DD, "jaccard", lambda *a: 0.9)
    result = C.phase_dedup(cp, tmp_path, SimpleNamespace(locate=lambda i: (0, "shard", i)), 3)
    rows = [
        json.loads(s)
        for p in (tmp_path / "D").glob("run_*.jsonl")
        for s in p.read_text().splitlines()
    ]
    assert result["st"]["near_verified"] == 1 and result["st"]["near_guard_rejected"] == 2
    assert {r["id"] for r in rows} == {"doc:0", "doc:1"}


def test_new_marks_schema_and_unusable_cannot_be_mark_only():
    cid = "merkle:sha256:" + "0" * 64
    head = {"rules": {}, "inputs": [{"content_id": cid}], "counts": {"marked_docs": 0, "marked_records": 1}}
    row = {
        "id": "fake:qa",
        "unit": "record",
        "source": "fake",
        "input": cid,
        "dup": None,
        "eval": None,
        "flags": ["hygiene_mark"],
        "hygiene": {"space": 1},
    }
    for view in (DV, MV):
        view.Marks(head, [row])
        forged = dict(row, hygiene={"missing_answer": 1})
        with pytest.raises(ValueError, match="unusable"):
            view.Marks(head, [forged])


def test_review_labels_are_ids_and_decisions_only():
    fixture = json.loads((Path(__file__).parent / "fixtures/h21_review_labels.json").read_text())
    assert len(fixture["near"]) == 27 and len(fixture["qa"]) == 100
    assert {
        r["number"]
        for r in fixture["near"]
        if r["number"] in {18, 38, 48, 53, 59, 66, 73, 92, 99} and r["label"] == "다름"
    } == {18, 38, 48, 53, 59, 66, 73, 92, 99}
    assert all(
        set(r) == {"number", "ids", "label", "source"} for rows in fixture.values() for r in rows
    )
