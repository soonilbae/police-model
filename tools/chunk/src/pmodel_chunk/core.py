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


# ───────────────────────────── 목록 고르기 select(§G2.5) ─────────────────────────────

SELECT_RULE = "chunk-select-1"
SHARD_RULE = "shard-1"
#: 손실 장부 select 사유(§G2.5 — 꼴 ⓐ 앞 다섯 · 꼴 ⓑ other_shard). 그 run 에 해당하는 사유만 칸이 있음(값 0 = 재어 보니 0)
SELECT_REASONS = (
    "unmapped",
    "not_in_class",
    "excluded_chunk",
    "excluded_doc_kind",
    "not_picked",
    "other_shard",
)


def shard_key(seed: int, cid: str) -> str:
    return hashlib.sha256(f"shard:{seed}:{cid}".encode()).hexdigest()


@dataclass
class SelectResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    #: 층마다 {eligible, picked, by_class{<등급>: n}, short}
    per_stratum: dict[str, Any] = field(default_factory=dict)
    ledger: dict[str, Any] = field(default_factory=dict)
    #: {set, doc_kind} — 주지 않은 쪽은 None(재지 않음)
    excluded: dict[str, int | None] = field(default_factory=dict)
    #: 뽑힌 조각의 원천 → 등급 → 수(계약 어림 대조용 — 등급 이름은 rel-1 판정값)
    by_source: dict[str, dict[str, int]] = field(default_factory=dict)
    #: 목록 크기(꼴 ⓐ = 산출 조각 수 · 꼴 ⓑ = 입력 목록 전체)
    total: int = 0
    shard: dict[str, int] | None = None


def _with_select(r: Mapping[str, Any], sel: Mapping[str, Any]) -> dict[str, Any]:
    row = {k: r[k] for k in r}
    meta = dict(r["metadata"])
    chunk = dict(meta["chunk"])
    chunk["select"] = dict(sel)
    meta["chunk"] = chunk
    row["metadata"] = meta
    return row


def _stratum_measure(
    names: Iterable[str], eligible: Counter[str], picked: list[Mapping[str, Any]],
    class_names: Mapping[str, list[str]],
) -> dict[str, Any]:  # fmt: skip
    out: dict[str, Any] = {}
    for name in sorted(set(names)):
        mine = [r for r in picked if r["metadata"]["chunk"]["select"]["stratum"] == name]
        by_class = dict.fromkeys(sorted(class_names.get(name) or []), 0)
        for r in mine:
            c = r["metadata"]["chunk"]["select"]["class"]
            by_class[c] = by_class.get(c, 0) + 1
        out[name] = {
            "eligible": eligible.get(name, 0),
            "picked": len(mine),
            "by_class": dict(sorted(by_class.items())),
            "short": sum(1 for r in mine if r["metadata"]["chunk"]["short"]),
        }
    return out


def _by_source(rows: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    c: dict[str, Counter[str]] = {}
    for r in rows:
        c.setdefault(str(r["source"]), Counter())[r["metadata"]["chunk"]["select"]["class"]] += 1
    return {s: dict(sorted(v.items())) for s, v in sorted(c.items())}


def select_chunks(
    rows: Iterable[Mapping[str, Any]],
    *,
    strata: Mapping[str, list[str]],
    grade: Any,
    classes: Mapping[str, list[str]],
    per_stratum: int | None,
    seed: int,
    exclude_ids: frozenset[str] | None = None,
    exclude_doc_kinds: frozenset[str] | None = None,
) -> SelectResult:
    """꼴 ⓐ 고르기(§G2.5): ① 층(strata — 밖 = unmapped) ② 등급 = grade(레코드, source)(rel-1 판정기 relgrade.Grader.grade) 가 그 층의 classes 안
    (아니면 not_in_class — 등급 없음(원천이 판정 표에 없음)도 여기) ③ exclude_ids(excluded_chunk) ④ exclude_doc_kinds(excluded_doc_kind)
    ⑤ per_stratum null = 자격 전부 · 수 = 층마다 sha256(pilot:<seed>:<id>) 오름차순 앞 N · 문서당 MAX_CHUNKS_PER_DOC(not_picked).
    short 는 빼지 않음(표시는 그대로). 산출 레코드 = 입력 바이트 + metadata.chunk.select{rule, stratum, class, shard: null}, id 순."""
    src_to_stratum: dict[str, str] = {}
    for name in sorted(strata):
        for s in strata[name]:
            src_to_stratum.setdefault(s, name)
    allowed = {k: frozenset(v) for k, v in classes.items()}
    pool: dict[str, list[tuple[Mapping[str, Any], str]]] = {name: [] for name in sorted(strata)}
    dropped: Counter[str] = Counter()
    n_in = 0
    for r in rows:
        n_in += 1
        st = src_to_stratum.get(r["source"])
        if st is None:
            dropped["unmapped"] += 1
            continue
        cls = grade(r, r["source"])[0]
        if cls is None or cls not in allowed.get(st, frozenset()):
            dropped["not_in_class"] += 1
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
        pool[st].append((r, cls))
    out = SelectResult()
    picked_rows: list[dict[str, Any]] = []
    eligible: Counter[str] = Counter()
    for name in sorted(pool):
        eligible[name] = len(pool[name])
        cands = sorted(pool[name], key=lambda x: (pick_key(seed, x[0]["id"]), x[0]["id"]))
        if per_stratum is None:
            chosen = cands
        else:
            per_doc: Counter[str] = Counter()
            chosen = []
            for r, cls in cands:
                if len(chosen) >= per_stratum:
                    break
                doc = r["metadata"]["chunk"]["doc_id"]
                if per_doc[doc] >= MAX_CHUNKS_PER_DOC:
                    continue
                per_doc[doc] += 1
                chosen.append((r, cls))
        for r, cls in chosen:
            sel = {"rule": SELECT_RULE, "stratum": name, "class": cls, "shard": None}
            picked_rows.append(_with_select(r, sel))
    picked_rows.sort(key=lambda r: r["id"])
    out.rows = picked_rows
    out.per_stratum = _stratum_measure(strata, eligible, picked_rows, classes)
    kept = len(picked_rows)
    d: dict[str, int] = {"unmapped": dropped["unmapped"], "not_in_class": dropped["not_in_class"]}
    if exclude_ids is not None:
        d["excluded_chunk"] = dropped["excluded_chunk"]
    if exclude_doc_kinds is not None:
        d["excluded_doc_kind"] = dropped["excluded_doc_kind"]
    if per_stratum is not None:
        d["not_picked"] = n_in - kept - sum(d.values())
    out.ledger = {"in": n_in, "out": kept, "dropped": dict(sorted(d.items()))}
    out.excluded = {
        "set": dropped["excluded_chunk"] if exclude_ids is not None else None,
        "doc_kind": dropped["excluded_doc_kind"] if exclude_doc_kinds is not None else None,
    }
    out.by_source = _by_source(picked_rows)
    out.total = kept
    return out


def shard_of(n: int, size: int) -> int:
    """샤드 수 of = ⌈n ÷ size⌉(빈 목록은 0)."""
    return -(-n // size)


def shard_chunks(
    rows: list[Mapping[str, Any]], *, seed: int, size: int, index: int
) -> SelectResult:
    """꼴 ⓑ 샤드(shard-1 — §G2.5): 목록 조각을 sha256(shard:<seed>:<id>) 오름차순으로 세워 [index·size, (index+1)·size).
    레코드 바이트는 그대로 두고 select.shard = {rule, index, size, of} 만 채움(층·등급은 목록 값 그대로 — 다시 판정하지 않음)."""
    order = sorted(rows, key=lambda r: (shard_key(seed, r["id"]), r["id"]))
    of = shard_of(len(order), size)
    mine = order[index * size : (index + 1) * size]
    sh = {"rule": SHARD_RULE, "index": index, "size": size, "of": of}
    picked = sorted(
        (_with_select(r, {**r["metadata"]["chunk"]["select"], "shard": dict(sh)}) for r in mine),
        key=lambda r: r["id"],
    )
    out = SelectResult(rows=picked)
    names = sorted({r["metadata"]["chunk"]["select"]["stratum"] for r in rows})
    eligible = Counter(r["metadata"]["chunk"]["select"]["stratum"] for r in rows)
    in_list: dict[str, set[str]] = {}
    for r in rows:
        s = r["metadata"]["chunk"]["select"]
        in_list.setdefault(s["stratum"], set()).add(s["class"])
    out.per_stratum = _stratum_measure(
        names, eligible, picked, {k: sorted(v) for k, v in in_list.items()}
    )
    out.ledger = {
        "in": len(rows),
        "out": len(picked),
        "dropped": {"other_shard": len(rows) - len(picked)},
    }
    out.excluded = {"set": None, "doc_kind": None}
    out.by_source = _by_source(picked)
    out.total = len(rows)
    out.shard = {"index": index, "size": size, "of": of, "chunks": len(picked)}
    return out
