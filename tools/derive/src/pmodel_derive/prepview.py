# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — local manifest copy alias
"""prep v2 consumer view. Byte-identical local copy in derive/mix; no tool imports.

Input artifacts are immutable. Coordinates are Unicode character offsets in the
received artifact, never byte offsets or offsets in a rewritten QA context.
"""

from __future__ import annotations

import copy
import io
import json
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

import zstandard

from ._vendor import manifest as M

FLAGS = {"labeler_instruction", "hygiene_fail", "hygiene_mark", "mask_tag"}
HYGIENE = {
    "char",
    "symbol",
    "jamo",
    "markup",
    "space",
    "missing_answer",
    "link_list",
    "unpaired_title",
    "code_damage",
}
# Existing prep contract classifies these as training exclusion spans.
DROP_ATTRS = {
    "table_digit_low",
    "form_table",
    "table_excluded",
    "table_cpt_excluded",
    "figure_excluded",
    "overlap_page",
    "spacing_fail_page",
}
PREFIX = "pmodel__prep__"


def rows(path: Path) -> Iterator[dict[str, Any]]:
    with (
        path.open("rb") as raw,
        zstandard.ZstdDecompressor().stream_reader(raw) as stream,
        io.TextIOWrapper(stream, encoding="utf-8") as text,
    ):
        for line in text:
            yield json.loads(line)


def interval(start: Any, end: Any, length: int | None = None) -> tuple[int, int]:
    if (
        type(start) is not int
        or type(end) is not int
        or not 0 <= start < end
        or (length is not None and end > length)
    ):
        raise ValueError("invalid Unicode character span")
    return start, end


def cut_spans(text: str, spans: Iterable[tuple[int, int]]) -> str:
    merged: list[list[int]] = []
    for start, end in sorted(interval(a, b, len(text)) for a, b in spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    cursor = 0
    parts = []
    for start, end in merged:
        parts.append(text[cursor:start])
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


class Marks:
    def __init__(self, header: Mapping[str, Any], entries: list[dict[str, Any]]) -> None:
        if (
            not isinstance(header, Mapping)
            or not all(k in header for k in ("rules", "inputs", "counts"))
            or not isinstance(header["inputs"], list)
            or not all(
                isinstance(x, dict) and isinstance(x.get("content_id"), str)
                for x in header["inputs"]
            )
        ):
            raise ValueError("marks.header: invalid header")
        self.inputs = {x["content_id"] for x in header["inputs"]}
        self.entries: dict[tuple[str, str, str], dict[str, Any]] = {}
        prev = None
        counts: Counter[str] = Counter()
        for row in entries:
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("id"), str)
                or not row["id"]
                or row.get("unit") not in ("doc", "record")
                or not isinstance(row.get("source"), str)
                or not isinstance(row.get("input"), str)
                or row["input"] not in self.inputs
                or not all(k in row for k in ("dup", "eval", "flags", "hygiene"))
            ):
                raise ValueError("entry.required_fields: invalid marks entry or input")
            if prev is not None and row["id"] <= prev:
                raise ValueError("entry.order_by_id: duplicate or unordered id")
            prev = row["id"]
            flags = row["flags"]
            hygiene = row["hygiene"]
            if (
                not isinstance(flags, list)
                or any(x not in FLAGS for x in flags)
                or len(flags) != len(set(flags))
            ):
                raise ValueError("entry.required_fields: invalid flags")
            if hygiene is not None and (
                not isinstance(hygiene, dict)
                or row["unit"] != "record"
                or any(k not in HYGIENE or type(v) is not int or v < 0 for k, v in hygiene.items())
            ):
                raise ValueError("marks.hygiene_on_records: invalid hygiene")
            if (
                any(
                    (hygiene or {}).get(k)
                    for k in ("missing_answer", "link_list", "unpaired_title", "code_damage")
                )
                and "hygiene_fail" not in flags
            ):
                raise ValueError("marks.hygiene_on_records: unusable reason without exclusion")
            if bool({"hygiene_fail", "hygiene_mark"} & set(flags)) != bool(hygiene):
                raise ValueError("marks.hygiene_on_records: flag and counts disagree")
            dup = row["dup"]
            if dup is not None and (
                not isinstance(dup, dict)
                or dup.get("kind") not in ("exact", "near")
                or not isinstance(dup.get("cluster"), str)
                or not isinstance(dup.get("rep_id"), str)
                or type(dup.get("of_reserved")) is not bool
                or (
                    dup.get("jaccard") is not None
                    and (type(dup["jaccard"]) not in (int, float) or not 0 <= dup["jaccard"] <= 1)
                )
            ):
                raise ValueError("entry.required_fields: invalid duplicate")
            ev = row["eval"]
            if ev is not None:
                if (
                    not isinstance(ev, dict)
                    or ev.get("kind") not in ("item", "item_answer", "passage")
                    or not isinstance(ev.get("spans"), list)
                    or not isinstance(ev.get("eval_refs"), list)
                ):
                    raise ValueError("entry.required_fields: invalid eval")
                for span in ev["spans"]:
                    if not isinstance(span, dict):
                        raise ValueError("entry.required_fields: invalid span")
                    interval(span.get("start"), span.get("end"))
                    if "field" in span and not isinstance(span["field"], str):
                        raise ValueError("entry.required_fields: invalid field")
            self.entries[(row["input"], row["unit"], row["id"])] = row
            counts[row["unit"]] += 1
        if not isinstance(header["counts"], Mapping) or any(
            type(header["counts"].get(key)) is not int or header["counts"][key] != counts[unit]
            for key, unit in [("marked_docs", "doc"), ("marked_records", "record")]
        ):
            raise ValueError("marks.header: counts disagree")

    @classmethod
    def read(cls, directory: Path) -> Marks:
        files = sorted((directory / "marks").glob("shard_*.jsonl.zst"))
        if [p.name for p in files] != [f"shard_{i:06d}.jsonl.zst" for i in range(len(files))]:
            raise ValueError("layout.marks_shards: noncontiguous shards")
        return cls(
            json.loads((directory / "marks.json").read_text()), [r for p in files for r in rows(p)]
        )

    def get(self, cid: str, unit: str, ident: str) -> dict[str, Any] | None:
        return self.entries.get((cid, unit, ident))


def require_marks(manifest: Mapping[str, Any], marks: Marks | None, cid: str) -> None:
    producer = manifest.get("producer") or {}
    prep2 = producer.get("tool") == "prep" and manifest.get("contract_version", 1) >= 2
    if prep2 and marks is None:
        raise ValueError("marks.inputs_cover: prep contract 2 clean requires marks")
    if marks is not None and cid not in marks.inputs:
        raise ValueError("marks.inputs_cover: received content_id absent from header.inputs")


def mark_drop(mark: Mapping[str, Any] | None, *, train: bool = True) -> str | None:
    if mark is None or not train:
        return None
    dup = mark.get("dup")
    if dup and (dup["of_reserved"] or dup["rep_id"] != mark["id"]):
        return "reserved_duplicate" if dup["of_reserved"] else "duplicate"
    ev = mark.get("eval")
    if ev and ev["kind"] in ("item", "item_answer"):
        return "eval_overlap"
    for flag in ("hygiene_fail", "mask_tag"):
        if flag in mark.get("flags", []):
            return flag
    return None


def record_view(record: Mapping[str, Any], mark: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """QA policy helper; current derive has no raw QA input. No replacement guessed."""
    if mark_drop(mark):
        return None
    view = copy.deepcopy(dict(record))
    if mark and "labeler_instruction" in mark["flags"]:
        view.get("prompt", {}).pop("instruction", None)
    ev = (mark or {}).get("eval")
    if ev and ev["kind"] == "passage":
        # QA answer coordinates are in original ingest context. Never rewrite it
        # and then apply the old answer offsets: fail closed for training instead.
        return None
    return view


def documents(
    directory: Path, cid: str, marks: Marks | None, *, train: bool, exclude_surrogate: bool = False
) -> Iterator[dict[str, Any]]:
    expected = (
        {ident for (input_id, unit, ident) in marks.entries if input_id == cid and unit == "doc"}
        if marks
        else set()
    )
    if marks and any(input_id == cid and unit != "doc" for input_id, unit, _ in marks.entries):
        raise ValueError("marks record entry refers to clean document input")
    seen = set()
    params = {}
    config = directory / "resolved_config.yaml"
    if config.exists():
        params = M.read_resolved_config(config)["body"].get("params") or {}
    roles = set(params.get("page_roles_mark") or [])
    attrs_dir = directory / "attributes"
    names = sorted(p.name for p in attrs_dir.iterdir() if p.is_dir()) if attrs_dir.exists() else []
    for shard in sorted((directory / "documents").glob("shard_*.jsonl.zst")):
        recs = list(rows(shard))
        ids = [r["id"] for r in recs]
        sides: dict[str, dict[str, Any]] = {}
        for name in names:
            side = attrs_dir / name / shard.name
            if not side.is_file():
                raise ValueError("attributes.sidecar_alignment: missing shard")
            entries = list(rows(side))
            if [r.get("id") for r in entries] != ids:
                raise ValueError("attributes.sidecar_alignment: ids differ")
            sides[name] = {r["id"]: r.get("attributes") or {} for r in entries}
        for original in recs:
            seen.add(original["id"])
            rec = copy.deepcopy(original)
            attrs = dict(rec.get("attributes") or {})
            for side in sides.values():
                for name, spans in side[rec["id"]].items():
                    attrs.setdefault(name, []).extend(spans)
            mark = marks.get(cid, "doc", rec["id"]) if marks else None
            if mark is not None and mark["source"] != rec.get("source"):
                raise ValueError("marks source differs from received document")
            if mark and mark.get("eval"):
                for span in mark["eval"]["spans"]:
                    if span.get("field", "text") != "text":
                        raise ValueError("eval span field is not document text")
                    interval(span["start"], span["end"], len(rec["text"]))
            reason = mark_drop(mark, train=train)
            spans = []
            events: Counter[str] = Counter()
            if reason:
                events[reason] += 1
            for name, values in attrs.items():
                short = name.removeprefix(PREFIX)
                if not name.startswith(PREFIX):
                    continue
                if train and short == "reserved_doc" and values:
                    reason = reason or "reserved_doc"
                    events["reserved_doc"] += 1
                if exclude_surrogate and short == "surrogate" and values:
                    reason = reason or "surrogate_comparison"
                    events["surrogate_comparison"] += 1
                if (
                    short
                    in {
                        "ad",
                        "ad_strong",
                        "page_digit_low",
                        "think",
                        "court_masked",
                        "context_dependent",
                        "short_paragraph",
                    }
                    and values
                ):
                    events["observed:" + short] += 1
                modern_table = (params.get("table_rules") or {}).get("cpt_by_outcome") is not None
                if (
                    short in DROP_ATTRS
                    and (train or short != "table_cpt_excluded")
                    and not (modern_table and short in {"form_table", "table_excluded"})
                ):
                    for value in values:
                        if value[0] != value[1]:
                            spans.append(interval(value[0], value[1], len(rec["text"])))
                    if values:
                        events["attribute:" + short] += 1
            for page in rec.get("page_spans") or []:
                if page.get("page_role") in roles:
                    if page["start"] != page["end"]:
                        spans.append(interval(page["start"], page["end"], len(rec["text"])))
                    events["page_role:" + page["page_role"]] += 1
            ev = (mark or {}).get("eval")
            if train and ev and ev["kind"] == "passage":
                for span in ev["spans"]:
                    if span.get("field", "text") != "text":
                        raise ValueError("eval span field is not document text")
                    spans.append(interval(span["start"], span["end"], len(rec["text"])))
                events["eval_passage"] += 1
            if spans:
                rec["text"] = cut_spans(rec["text"], spans)
                if not rec["text"].strip():
                    reason = reason or "empty_view"
                    events["empty_view"] += 1
            if reason:
                labels = dict(rec.get("labels") or {})
                labels["exclude_reason"] = labels.get("exclude_reason") or "excluded_from_train"
                rec["labels"] = labels
            if events:
                rec["_prep_events"] = dict(events)
            yield rec
    if expected - seen:
        raise ValueError("marks entry refers to missing clean document id")


def diagnostics(docs: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    result: Counter[str] = Counter()
    for row in docs:
        result.update(row.get("_prep_events") or {})
    return dict(sorted(result.items()))
