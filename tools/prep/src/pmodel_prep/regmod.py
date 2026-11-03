# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""연구용 보존 목록(`id-registry-study-v0`) 수용과 보존 표시(docs/tools/prep.md §17.1.4).

연구용 판인지 가르는 법(감사 CL3): 평가 사유(`eval_source`·`final_reserve`)가 `registry.json.counts` 에 하나도 없으면 연구용,
평가 사유만 있고 합 > 0 이며 `inputs` 의 역할이 모두 qa 면 평가 목록, 그 밖(배선 판·섞인 판)은 둘 다 아님.
표시: doc 단위 → 정책이 `exclude_doc` 면 `reserved_doc`, `exclude_item` 이면 `reserved_item` · item 단위 → `reserved_item` ·
record 단위 → ① 그 기록에서 만든 해설 문서 `reserved_doc` ② qa 입력에서 그 기록의 `doc_ref.doc_id`·`dialogue.messages[].refs[].doc_id` 가 가리키는
지문 문서에 그 단위의 정책대로.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from . import artifacts as A
from ._vendor import manifest as M
from .shards import iter_shards

EVAL_REASONS = ("eval_source", "final_reserve")


def registry_kind(head: dict[str, Any] | None) -> str:
    """'study'(연구용) · 'eval'(평가 목록) · 'other'(배선 판·섞인 판)."""
    if not head or head.get("purpose") != "study":
        return "other"
    counts = head.get("counts") or {}
    ev = {r: int(counts.get(r) or 0) for r in EVAL_REASONS}
    non_eval = sum(int(v) for k, v in counts.items() if k not in EVAL_REASONS)
    if sum(ev.values()) == 0:
        return "study"
    if (
        non_eval == 0
        and sum(ev.values()) > 0
        and all(x.get("role") == "qa" for x in head.get("inputs") or [])
    ):
        return "eval"
    return "other"


def commentary_id(qa_id: str) -> str:
    return "cmt:" + qa_id.split("qa:", 1)[1] if qa_id.startswith("qa:") else "cmt:" + qa_id


class Marks:
    """한 원천의 보존 표시 — 문서 id → {reserved_doc, reserved_item} 집합."""

    def __init__(self) -> None:
        self.doc: dict[str, set[str]] = defaultdict(set)
        self.counts = {"reserved_doc": 0, "reserved_item": 0}
        self.units = {"doc": 0, "item": 0, "record": 0}
        self.record_ids: dict[str, str] = {}  # qa 기록 id → 정책(그 원천의 record 단위)
        self.has_source = False

    def add(self, doc_id: str, attr: str) -> None:
        if attr not in self.doc[doc_id]:
            self.doc[doc_id].add(attr)


def build(head: dict[str, Any], units: list[dict[str, Any]], source: str) -> Marks:
    mk = Marks()
    mk.has_source = source in set(head.get("sources") or [])
    for u in units:
        if u["source"] != source:
            continue
        mk.units[u["kind"]] += 1
        if u["kind"] == "doc":
            mk.add(
                u["doc_id"],
                "reserved_doc" if u["train_policy"] == "exclude_doc" else "reserved_item",
            )
        elif u["kind"] == "item":
            mk.add(u["doc_id"], "reserved_item")
        else:
            mk.record_ids[u["doc_id"]] = u["train_policy"]
            mk.add(commentary_id(u["doc_id"]), "reserved_doc")
    return mk


def add_record_refs(mk: Marks, qa_dirs: list[Path]) -> int:
    """qa 입력에서 record 단위 기록이 가리키는 지문 문서에 그 단위의 정책대로 표시(스트리밍 — 목록 크기에 비례). 처리한 기록 수."""
    if not mk.record_ids:
        return 0
    n = 0
    for d in qa_dirs:
        for r in iter_shards(Path(d) / "records"):
            pol = mk.record_ids.get(r.get("id"))
            if pol is None:
                continue
            n += 1
            docs = set()
            ref = r.get("doc_ref")
            if isinstance(ref, dict) and ref.get("doc_id"):
                docs.add(ref["doc_id"])
            dlg = r.get("dialogue")
            if isinstance(dlg, dict):
                for msg in dlg.get("messages") or []:
                    for rf in msg.get("refs") or []:
                        if isinstance(rf, dict) and rf.get("doc_id"):
                            docs.add(rf["doc_id"])
            for did in docs:
                mk.add(did, "reserved_doc" if pol == "exclude_doc" else "reserved_item")
    return n


def lineage_ok(out: Path, head: dict[str, Any], own_cid: str, own_manifest: dict[str, Any]) -> bool:
    """입력 자신/같은 raw의 QA, 또는 변환 MD와 같은 raw의 text인지 확인한다."""
    ids = [x.get("content_id") for x in head.get("inputs") or []]
    if own_cid in ids:
        return True
    raws = {
        p.get("content_id") for p in own_manifest.get("parents") or [] if p.get("role") == "raw"
    }
    if not raws:
        return False
    for cid in ids:
        if not isinstance(cid, str):
            continue
        d = A.find_dir(out, cid)
        if d is None:
            continue
        m = M.read_manifest(d) or {}
        converted_md = own_manifest.get("type") == "md_docs" and (
            own_manifest.get("producer") or {}
        ).get("tool") in {"hwp2md", "pdf2md"}
        if m.get("type") != "qa_jsonl" and not (
            converted_md and m.get("type") == "text_jsonl"
        ):
            continue
        if raws & {p.get("content_id") for p in m.get("parents") or [] if p.get("role") == "raw"}:
            return True
    return False
