# SPDX-License-Identifier: Apache-2.0
"""입력 행 고르기(docs/tools/hwp2md.md §2.2)·표본(§11.1)·파일럿 층(§11.2) — 모두 ingest 가 적은 필드만 읽는다(바이트를 보지 않음).

같은 함수를 postcheck `hwp2md.selection_recheck` 가 다시 부른다(규칙이 두 곳에 생기지 않게).
"""

from __future__ import annotations

import hashlib
import math
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

#: D2-0065 의 정본 형식 목록(임시 고르기 ingest_format) — 이 형식만 hwp2md 가 받음
ROUTED_FORMATS = ("hwp", "hwpx", "hml", "docx", "xlsx")


@dataclass
class Selection:
    mode: str
    rows_in: int
    selected: list[dict[str, Any]]
    not_selected: Counter = field(default_factory=Counter)
    obsolete_rows: int = 0  # ingest_format 인데 route·convert 가 적힌 행 수(input_select_obsolete)


def select_rows(rows: list[dict[str, Any]], mode: str) -> Selection:
    sel: list[dict[str, Any]] = []
    why: Counter = Counter()
    obsolete = 0
    for r in rows:
        t = r.get("triage") or {}
        if t.get("route") is not None or t.get("convert") is not None:
            obsolete += 1
        if mode == "route":
            if t.get("convert") is True and t.get("route") == "hwp2md":
                sel.append(r)
            else:
                why["not_routed_here"] += 1
            continue
        if r.get("format") not in ROUTED_FORMATS:
            why["format_not_routed"] += 1
        elif t.get("exclude_reason") is not None:
            why["raw_excluded"] += 1
        elif t.get("canonical") is not True:
            why["noncanonical"] += 1
        else:
            sel.append(r)
    sel.sort(key=lambda r: r["id"])
    return Selection(mode, len(rows), sel, why, obsolete)


def _path_key(r: dict[str, Any]) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", r["path"]).encode("utf-8")).hexdigest()


def _get(node: Any, dotted: list[str]) -> Any:
    for k in dotted:
        if not isinstance(node, dict) or k not in node:
            return None
        node = node[k]
    return node


def _matches(value: Any, values: list[str]) -> bool:
    if isinstance(value, list):
        return any(isinstance(v, str) and v in values for v in value)
    return isinstance(value, str) and value in values


@dataclass
class SampleResult:
    rows: list[dict[str, Any]]
    by_stratum: dict[str, dict[str, int]] | None


def sample_rows(
    selected: list[dict[str, Any]],
    sample: dict[str, Any] | None,
    strata: list[Any] | None,
    text_docs: dict[str, dict[str, Any]] | None,
) -> SampleResult:
    """표본 = None 이면 전체. strata(Pilot.strata)가 있으면 층별, 아니면 NFC path sha256 순 앞 N 개."""
    if sample is None:
        return SampleResult(list(selected), None)
    if not strata:
        n = (
            sample["files"]
            if "files" in sample
            else max(1, math.ceil(sample["fraction"] * len(selected)))
        )
        picked = sorted(selected, key=_path_key)[:n]
        return SampleResult(sorted(picked, key=lambda r: r["id"]), None)
    used: set[str] = set()
    out: list[dict[str, Any]] = []
    rule_idx = (
        prefix_index(text_docs or {})
        if any(w.field.startswith("text_rule.") for s in strata for w in s.where)
        else None
    )
    stats: dict[str, dict[str, int]] = {}
    carry = 0
    for s in strata:
        want = s.count + carry
        pool = [
            r
            for r in selected
            if r["sha256"] not in used and _stratum_ok(r, s.where, text_docs, rule_idx)
        ]
        key = (
            (lambda r: r["sha256"])
            if s.order == "sha256"
            else (lambda r: (-r["size"], r["sha256"]))
        )
        got = 0
        for r in sorted(pool, key=key):
            if got >= want:
                break
            if r["sha256"] in used:
                continue
            used.add(r["sha256"])
            out.append(r)
            got += 1
        carry = want - got
        stats[s.name] = {"count": s.count, "picked": got, "spilled_to_next": carry}
    return SampleResult(sorted(out, key=lambda r: r["id"]), stats)


def prefix_index(text_docs: dict[str, dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """문서 id → 그 문서 자신과 `<id>:` 로 이어 붙은 하위 문서(별표·부칙 — text_rule., §11.2 ③). 부모 문서가 없어도 하위는 셈."""
    idx: dict[str, list[dict[str, Any]]] = {}
    for did in sorted(text_docs):
        d = text_docs[did]
        idx.setdefault(did, []).append(d)
        for i, ch in enumerate(did):
            if ch == ":" and i > 0:
                idx.setdefault(did[:i], []).append(d)
    return idx


def _stratum_ok(
    r: dict[str, Any],
    where: list[Any],
    text_docs: dict[str, dict[str, Any]] | None,
    rule_idx: dict[str, list[dict[str, Any]]] | None = None,
) -> bool:
    """층 조건(AND). raw.<점 경로> = 그 행, text.<점 경로> = attached_to 문서 중 하나라도,
    text_rule.<점 경로> = attached_to 문서와 그 하위 문서 중 하나라도(D2-0184). 값은 원천 문자열 그대로."""
    for w in where:
        head, _, rest = w.field.partition(".")
        path = rest.split(".")
        if head == "raw":
            ok = _matches(_get(r, path), w.values)
        elif head == "text":
            docs = [text_docs.get(a) for a in (r.get("attached_to") or [])] if text_docs else []
            ok = any(d is not None and _matches(_get(d, path), w.values) for d in docs)
        elif head == "text_rule":
            docs = [d for a in (r.get("attached_to") or []) for d in (rule_idx or {}).get(a, [])]
            ok = any(_matches(_get(d, path), w.values) for d in docs)
        else:
            raise ValueError(f"모르는 층 조건 머리: {w.field!r}")
        if not ok:
            return False
    return True
