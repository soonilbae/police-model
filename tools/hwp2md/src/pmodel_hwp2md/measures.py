# SPDX-License-Identifier: Apache-2.0
"""measures.json(docs/tools/hwp2md.md §9) — null = 재지 않음(닫힌 경우: sample·extrapolated_full ⇔ 표본 실행이 아님). 판정하지 않음."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

from .checks import InputCtx
from .convert import FAIL_REASONS

#: 실패 코드 → 운영자 묶음(계약 §10 표 — 도구 상수 닫힌 대응표, D2-0187 ⑨). 표에 없는 코드 = other
FAILURE_GROUP = {
    "DRM_PROTECTED": "locked",
    "encrypted": "locked",
    "rhwp_exit_1": "broken",
    "EMPTY_FILE": "broken",
    "BadZipFile": "broken",
    "OSError": "broken",
    "engine_no_output": "broken",
    "UNSUPPORTED_FILE_FORMAT": "unsupported_or_broken",
    "HML_UNSUPPORTED_VERSION": "unsupported_version",
    "timeout": "timeout",
    "layout_mismatch": "tool_mismatch",
}
FAILURE_GROUPS = (
    "locked",
    "broken",
    "unsupported_or_broken",
    "unsupported_version",
    "timeout",
    "tool_mismatch",
    "other",
)


def failure_group(code: str) -> str:
    if code.startswith("worker_signal_"):
        return "tool_mismatch"
    return FAILURE_GROUP.get(code, "other")


REASONS = ("encrypted", "conversion_timeout", "conversion_error", "near_empty")


def _q(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, math.ceil(p * len(s)) - 1))]


def compute(
    records: list[dict[str, Any]],
    rows_by_id: dict[str, dict[str, Any]],
    ctx: InputCtx,
    *,
    params: Any,
    seconds: dict[str, float],
    wall: float,
    peak_rss_mb: float,
) -> dict[str, Any]:
    sel = ctx.selection
    assert sel is not None and ctx.sampled is not None
    fmt_of = {r["id"]: rows_by_id[r["source_id"]]["format"] for r in records}
    by_fmt: dict[str, Counter] = defaultdict(Counter)
    for r in records:
        f = fmt_of[r["id"]]
        by_fmt[f]["selected"] += 1
        by_fmt[f][r["triage"]["exclude_reason"] or "ok"] += 1
    docs_by_format = {
        f: {k: c.get(k, 0) for k in ("selected", "ok", *REASONS[:3], "near_empty")}
        for f, c in sorted(by_fmt.items())
    }
    erc = {k: sum(1 for r in records if r["triage"]["exclude_reason"] == k) for k in REASONS}
    fails = Counter(r["failure"]["code"] for r in records if "failure" in r)
    fm: dict[str, Counter] = defaultdict(Counter)
    for r in records:
        row = rows_by_id[r["source_id"]]
        if "format_mismatch" in (row.get("triage") or {}).get("flags", []):
            k = f"{row['format']}/{row['magic']}"
            fm.setdefault(k, Counter({"selected": 0, "ok": 0, "failed": 0}))
            fm[k]["selected"] += 1
            fm[k]["failed" if r["triage"]["exclude_reason"] in FAIL_REASONS else "ok"] += 1
    ok_docs = [r for r in records if r["triage"]["exclude_reason"] is None]
    bc = [r["quality"]["body_chars"] for r in ok_docs]
    flagged = Counter(f for r in ok_docs for f in r["triage"]["flags"])
    success_doc: dict[str, Any] = {
        f: round(c.get("ok", 0) / c["selected"], 6) for f, c in sorted(by_fmt.items())
    }
    success_doc["flagged"] = dict(sorted(flagged.items()))
    tabs = [t for r in records for t in r.get("tables") or []]
    parts = Counter(p["role"] for r in records for p in r.get("page_parts") or [])
    dropped: Counter = Counter()
    for r in records:
        dropped.update(r["quality"].get("parts_dropped") or {})
    paths = Counter(
        r["quality"].get("engine_path") for r in records if r["quality"].get("engine_path")
    )
    ratios = []
    t_ok = unk = 0
    for r in records:
        q = r["quality"]
        if r["triage"]["exclude_reason"] in FAIL_REASONS:
            continue
        if not q.get("source_chars"):
            unk += 1
            continue
        ratios.append(q["body_chars"] / q["source_chars"])
        if q.get("source_tables") is not None and q.get("source_tables") == q.get("tables"):
            t_ok += 1
    buckets = {"<0.5": 0, "0.5–0.9": 0, "0.9–1.1": 0, "1.1–2": 0, "≥2": 0}
    for x in ratios:
        k = (
            "<0.5"
            if x < 0.5
            else "0.5–0.9"
            if x < 0.9
            else "0.9–1.1"
            if x < 1.1
            else "1.1–2"
            if x < 2
            else "≥2"
        )
        buckets[k] += 1
    ne = [r for r in records if r["triage"]["exclude_reason"] == "near_empty"]
    secs = [seconds.get(r["id"], 0.0) for r in records]
    half = params.timeout_seconds / 2
    rows_in = sel.rows_in
    not_sel = dict(sorted(sel.not_selected.items()))
    sampled_out = len(sel.selected) - len(ctx.sampled.rows)
    ledger = {
        "rows_in": rows_in,
        "rows_not_selected": not_sel,
        "rows_sampled_out": sampled_out,
        "rows_selected": len(records),
        "documents_emitted": len(records),
        "documents_ok": len(ok_docs),
        "documents_excluded": erc,
    }
    sample = None
    extrap = None
    if params.sample is not None:
        b_el = sum(r["size"] for r in sel.selected)
        b_s = sum(rows_by_id[r["source_id"]]["size"] for r in records)
        ratio = (b_s / b_el) if b_el else None
        mode, value = next(iter(params.sample.items()))
        sample = {
            "mode": mode,
            "value": value,
            "rows_eligible": len(sel.selected),
            "bytes_eligible": b_el,
            "rows_sampled": len(records),
            "bytes_sampled": b_s,
            "byte_ratio": round(ratio, 6) if ratio else None,
            "by_stratum": ctx.sampled.by_stratum,
        }
        extrap = {
            "basis": "bytes_linear",
            "wall_seconds": round(wall / ratio, 1) if ratio else None,
            "peak_rss_mb": peak_rss_mb,
        }
    return {
        "hwp2md.selection": {
            "mode": sel.mode,
            "rows_in": rows_in,
            "selected": len(sel.selected),
            "selected_by_format": dict(sorted(Counter(r["format"] for r in sel.selected).items())),
            "not_selected": not_sel,
        },
        "hwp2md.documents_by_format": docs_by_format,
        "hwp2md.exclude_reason_counts": erc,
        "hwp2md.failure_codes": dict(sorted(fails.items())),
        "hwp2md.failure_groups": {
            g: sum(n for c, n in fails.items() if failure_group(c) == g) for g in FAILURE_GROUPS
        },
        "hwp2md.format_mismatch_outcomes": {
            k: {"selected": v["selected"], "ok": v["ok"], "failed": v["failed"]}
            for k, v in sorted(fm.items())
        },
        "hwp2md.near_empty_rate": {
            f: round(c.get("near_empty", 0) / c["selected"], 6) for f, c in sorted(by_fmt.items())
        },
        "hwp2md.success_rate": success_doc,
        "hwp2md.body_chars": {
            "sum": sum(bc),
            "p50": _q(bc, 0.5),
            "p90": _q(bc, 0.9),
            "p99": _q(bc, 0.99),
            "max": max(bc) if bc else None,
        },
        "hwp2md.pages": {
            "total": sum(r["pages_total"] or 0 for r in records),
            "by_basis": dict(sorted(Counter(r["page_basis"] for r in records).items())),
            "docs_with_page_break_inside_paragraph": sum(1 for r in records if _break_inside(r)),
        },
        "hwp2md.tables": {
            "docs_with_tables": sum(1 for r in records if r.get("tables")),
            "tables": len(tabs),
            "cells": sum(t["cells"] for t in tabs),
            "merged_tables": sum(1 for t in tabs if (t.get("merged_cells") or 0) > 0),
            "nested_tables": sum(1 for t in tabs if t["nested"] > 0),
            "multi_page_tables": _known_sum(records, "multi_page_tables"),
        },
        "hwp2md.figures": sum(len(r.get("figures") or []) for r in records),
        "hwp2md.page_parts": dict(sorted(parts.items())),
        "hwp2md.parts_dropped": dict(sorted(dropped.items())),
        "hwp2md.char_issues": {
            "nfc_changed_docs": sum(1 for r in records if r["quality"].get("nfc_changed")),
            "control_removed": sum(r["quality"].get("control_removed", 0) for r in records),
            "pua_chars": sum(r["quality"].get("pua_chars", 0) for r in records),
            "replacement_chars": sum(r["quality"].get("replacement_chars", 0) for r in records),
            "source_comment_escaped": sum(
                r["quality"].get("source_comment_escaped", 0) for r in records
            ),
            "source_table_tag_escaped": sum(
                r["quality"].get("source_table_tag_escaped", 0) for r in records
            ),
        },
        "hwp2md.empty_paragraphs_dropped": sum(
            r["quality"].get("empty_paragraphs_dropped", 0) for r in records
        ),
        "hwp2md.engine_warnings": sum(1 for r in records if r["quality"].get("engine_warnings")),
        "hwp2md.partial_results": dict(
            sorted(
                Counter(
                    fmt_of[r["id"]] for r in records if "partial_result" in r["triage"]["flags"]
                ).items()
            )
        ),
        "hwp2md.engine_paths": {
            "doclang": paths.get("doclang", 0),
            "markdown": paths.get("markdown", 0),
            "pages_unmapped": {
                why: sum(1 for r in records if r["quality"].get("pages_unmapped_reason") == why)
                for why in ("layout_timeout", "layout_mismatch")
            },
            "layout_line_breaks": sum(
                1 for r in records if "layout_line_breaks" in r["triage"]["flags"]
            ),
        },
        "hwp2md.source_ratio": {
            "p1": _r(_q(ratios, 0.01)),
            "p50": _r(_q(ratios, 0.5)),
            "p99": _r(_q(ratios, 0.99)),
            "buckets": buckets,
            "tables_match_docs": t_ok,
            "source_unknown_docs": unk,
        },
        "hwp2md.near_empty_split": {
            "source_short": sum(
                1
                for r in ne
                if r["quality"].get("source_chars") is not None
                and r["quality"]["source_chars"] < params.near_empty_chars
            ),
            "source_long": sum(
                1
                for r in ne
                if r["quality"].get("source_chars") is not None
                and r["quality"]["source_chars"] >= params.near_empty_chars
            ),
            "source_unknown": sum(1 for r in ne if r["quality"].get("source_chars") is None),
        },
        "hwp2md.timing": {
            "p50": _q(secs, 0.5),
            "p90": _q(secs, 0.9),
            "p99": _q(secs, 0.99),
            "max": max(secs) if secs else None,
            "over_half_timeout": sum(1 for s in secs if s > half),
        },
        "hwp2md.ledger": ledger,
        "hwp2md.sample": sample,
        "hwp2md.extrapolated_full": extrap,
        "hwp2md.wall_seconds": round(wall, 3),
        "hwp2md.peak_rss_mb": peak_rss_mb,
    }


def _known_sum(records: list[dict[str, Any]], key: str) -> int | None:
    """문서 quality 칸의 합 — 잰 문서만(null = 재지 않음, 실패 문서는 칸이 없음). 잰 문서가 없으면 null."""
    xs = [r["quality"][key] for r in records if r["quality"].get(key) is not None]
    return sum(xs) if xs else None


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 4)


def _break_inside(r: dict[str, Any]) -> bool:
    """쪽 표식이 문단 한가운데 낀 문서인가(표식 바로 앞이 블록 경계 `\\n\\n`·앞 표식·본문 처음이 아님)."""
    md = r["md"]
    for e in r["page_map"][1:]:
        s = e["start_char"] - (16 + len(str(e["page"])))
        if s > 0 and not (md[:s].endswith("\n\n") or md[:s].endswith("-->\n")):
            return True
    return False
