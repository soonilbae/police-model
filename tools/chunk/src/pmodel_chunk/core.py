# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K)
"""조각 만들기(`split`)·파일럿 층화 표본(`sample`) — 결정적 순수 함수(docs/design/generation-common.md §G2.2·§G2.3)."""

from __future__ import annotations

import hashlib
import math
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import chunking as K
from .params import MAX_CHUNKS_PER_DOC

#: 조각 레코드의 metadata 로 그대로 옮기는 문서 쪽 칸
CARRY = ("render", "doc_kind", "doc_role", "src", "origin_method", "origin_model")


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def doc_excluded(rec: Mapping[str, Any]) -> str | None:
    """조각이 없는 문서의 이유(없으면 None). 정제 쪽 제외 라벨·QA 지문 문서·빈 보기."""
    reason = (rec.get("labels") or {}).get("exclude_reason")
    if reason:
        return reason if str(reason).startswith("excluded") else f"excluded_{reason}"
    meta = rec.get("metadata") or {}
    if meta.get("doc_role") == "qa_context":
        return "qa_context"
    if not str(rec.get("text") or "").strip():
        return "empty_view"
    return None


@dataclass
class SplitResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    counts: dict[str, Any] = field(default_factory=dict)
    ledger: dict[str, Any] = field(default_factory=dict)
    chars: list[int] = field(default_factory=list)


def split_docs(docs: Iterable[Mapping[str, Any]], *, min_chars: int, max_chars: int) -> SplitResult:
    digest = K.rule_digest(min_chars, max_chars)
    res = SplitResult()
    dropped: Counter[str] = Counter()
    by_boundary: Counter[str] = Counter()
    n_in = n_docs = short = oversize = 0
    for rec in docs:
        n_in += 1
        why = doc_excluded(rec)
        if why:
            dropped[why] += 1
            continue
        text = unicodedata.normalize("NFC", rec["text"])
        meta = rec.get("metadata") or {}
        legal = K.is_legal(meta.get("doc_kind"), rec.get("source"))
        pieces = K.chunk_text(text, legal=legal, min_chars=min_chars, max_chars=max_chars)
        n_docs += 1
        for n, p in enumerate(pieces, 1):
            body = text[p.start : p.end]
            cm = {k: meta[k] for k in CARRY if k in meta}
            cm["source_doc_id"] = rec["id"]
            cm["chunk"] = {
                "rule": K.RULE,
                "rule_digest": digest,
                "doc_id": rec["id"],
                "n": n,
                "start": p.start,
                "end": p.end,
                "sha256": sha256_text(body),
                "chars": len(body),
                "boundary": p.boundary,
                "short": p.short,
            }
            res.rows.append(
                {
                    "id": f"{rec['id']}#k{digest}-{n:05d}",
                    "text": body,
                    "source": rec["source"],
                    "metadata": cm,
                }
            )
            res.chars.append(len(body))
            by_boundary[p.boundary] += 1
            short += p.short
            oversize += p.oversize
    res.rows.sort(key=lambda r: r["id"])
    res.counts = {
        "docs": n_docs,
        "chunks": len(res.rows),
        "short": short,
        "oversize_block": oversize,
        "by_boundary": {b: by_boundary.get(b, 0) for b in K.BOUNDARIES},
    }
    res.ledger = {"in": n_in, "out": n_docs, "dropped": dict(sorted(dropped.items()))}
    return res


def percentile(values: list[int], q: float) -> int | None:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


def chars_measure(chars: list[int]) -> dict[str, Any]:
    return {
        "p50": percentile(chars, 0.5),
        "p90": percentile(chars, 0.9),
        "max": max(chars) if chars else None,
    }


# ───────────────────────────── 표본 ─────────────────────────────


def pick_key(seed: int, cid: str) -> str:
    return hashlib.sha256(f"pilot:{seed}:{cid}".encode()).hexdigest()


def split_of(seed: int, cid: str, confirm_share: float) -> str:
    first = hashlib.sha256(f"split:{seed}:{cid}".encode()).digest()[0]
    return "confirm" if first < 256 * confirm_share else "opt"


def ministry_of(rec: Mapping[str, Any]) -> str | None:
    # 행정규칙 원천은 「소관부처명」, 법령 원천은 「소관부처」에 담는다
    src = (rec.get("metadata") or {}).get("src")
    if not isinstance(src, Mapping):
        return None
    v = src.get("소관부처명", src.get("소관부처"))
    return v if isinstance(v, str) else None


def is_legal_chunk(rec: Mapping[str, Any]) -> bool:
    meta = rec.get("metadata") or {}
    return K.is_legal(meta.get("doc_kind"), rec.get("source"))


@dataclass
class SampleResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    per_stratum: dict[str, Any] = field(default_factory=dict)
    unmapped: int = 0
    short_strata: dict[str, int] = field(default_factory=dict)
    ledger: dict[str, Any] = field(default_factory=dict)
    #: 제외 셈(§G2.3 ⑥ — 준 run 만 칸이 있음, 주지 않으면 None) {chunks = 제외 조각 id 에 걸려 뺀 입력 조각, doc_kinds = doc_kind 로 뺀 입력 조각}
    excluded: dict[str, int] | None = None


def sample_chunks(
    rows: Iterable[Mapping[str, Any]],
    *,
    strata: Mapping[str, list[str]],
    police_ministries: list[str],
    chunks_per_stratum: int,
    confirm_share: float,
    seed: int,
    exclude_ids: frozenset[str] | None = None,
    exclude_doc_kinds: frozenset[str] | None = None,
) -> SampleResult:
    """층화 표본(§G2.3). exclude_ids·exclude_doc_kinds(§G2.3 ⑥ — 준 run 만): 층 대응(unmapped) 다음, 다른 자격 검사보다 먼저 뺌 —
    손실 장부 dropped 의 excluded_chunk·excluded_doc_kind 칸은 준 run 에만 생김(주지 않은 run 은 장부·셈 바이트 그대로)."""
    src_to_stratum: dict[str, str] = {}
    for name in sorted(strata):
        for s in strata[name]:
            src_to_stratum.setdefault(s, name)
    pool: dict[str, list[Mapping[str, Any]]] = {name: [] for name in sorted(strata)}
    dropped: Counter[str] = Counter()
    n_in = 0
    for r in rows:
        n_in += 1
        st = src_to_stratum.get(r["source"])
        if st is None:
            dropped["unmapped"] += 1
            continue
        if exclude_ids is not None and r["id"] in exclude_ids:
            dropped["excluded_chunk"] += 1
            continue
        if (
            exclude_doc_kinds is not None
            and (r.get("metadata") or {}).get("doc_kind") in exclude_doc_kinds
        ):
            dropped["excluded_doc_kind"] += 1
            continue
        if r["metadata"]["chunk"]["short"]:
            dropped["short"] += 1
            continue
        if is_legal_chunk(r) and ministry_of(r) not in police_ministries:
            dropped["ministry"] += 1
            continue
        pool[st].append(r)
    out = SampleResult()
    picked_rows: list[dict[str, Any]] = []
    for name in sorted(pool):
        cands = sorted(pool[name], key=lambda r: (pick_key(seed, r["id"]), r["id"]))
        per_doc: Counter[str] = Counter()
        picked: list[Mapping[str, Any]] = []
        for r in cands:
            if len(picked) >= chunks_per_stratum:
                break
            doc = r["metadata"]["chunk"]["doc_id"]
            if per_doc[doc] >= MAX_CHUNKS_PER_DOC:
                continue
            per_doc[doc] += 1
            picked.append(r)
        opt = confirm = 0
        for r in picked:
            sp = split_of(seed, r["id"], confirm_share)
            opt += sp == "opt"
            confirm += sp == "confirm"
            row = _with_pilot(r, name, sp)
            picked_rows.append(row)
        out.per_stratum[name] = {
            "eligible": len(cands),
            "picked": len(picked),
            "opt": opt,
            "confirm": confirm,
        }
        if len(picked) < chunks_per_stratum:
            out.short_strata[name] = len(picked)
    picked_rows.sort(key=lambda r: r["id"])
    out.rows = picked_rows
    out.unmapped = dropped.get("unmapped", 0)
    # 자격은 있으나 층 몫·문서당 상한 때문에 안 뽑힌 몫 = 입력 − 뽑힘 − 앞에서 센 이유들(보존식 in = out + Σdropped)
    kept = len(picked_rows)
    d = dict(dropped)
    rest = n_in - kept - sum(d.values())
    if rest:
        d["not_picked"] = rest
    out.ledger = {"in": n_in, "out": kept, "dropped": dict(sorted(d.items()))}
    if exclude_ids is not None or exclude_doc_kinds is not None:
        out.excluded = {
            "chunks": dropped.get("excluded_chunk", 0) if exclude_ids is not None else None,
            "doc_kinds": dropped.get("excluded_doc_kind", 0)
            if exclude_doc_kinds is not None
            else None,
        }
    return out


def _with_pilot(r: Mapping[str, Any], stratum: str, split: str) -> dict[str, Any]:
    row = {k: r[k] for k in r}
    meta = dict(r["metadata"])
    chunk = dict(meta["chunk"])
    chunk["pilot"] = {"stratum": stratum, "split": split}
    meta["chunk"] = chunk
    row["metadata"] = meta
    return row
