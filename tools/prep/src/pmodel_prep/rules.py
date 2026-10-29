# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·A·P·T·S)·계약 예외 이름(Fail)
"""문서 하나의 정제(판 1, docs/tools/prep.md §3)와 표본 단위 고르기(§9·공통 §A3) — 순수 함수.

순서: ① 제외 사유(상류 옮기기 + 별표 서식 D2-0247) ② 괘선 표 정규화(box-1) ③ PII 결정적 마스킹(pii-1 — 정규화한 본문에) ④ 「미판정」 라벨.
②를 ③보다 먼저 두는 까닭: 표지 `[PII:…]` 가 칸 글자 폭을 바꿔 정규화할 수 있던 표의 열이 어긋나지 않게(설계 범위 안의 결정).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from typing import Any

from . import textrules as T

#: 판 1 라벨(prep.md §3.4) — 판정 규칙이 없는 판이 거짓 등급을 적지 않음
QUALITY_UNJUDGED = "unjudged"
TIER_UNJUDGED = "U"
#: 표본 단위 열쇠 필드(공통 §A7 — doc_kind → metadata.src 필드). 표에 없는 doc_kind 는 문서 id 가 단위
UNIT_FIELDS = {
    "law_main": "법령키",
    "law_addenda": "법령키",
    "law_annex": "법령키",
    "precedent": "판례정보일련번호",
    "admrul_main": "행정규칙일련번호",
    "admrul_addenda": "행정규칙일련번호",
    "admrul_annex": "행정규칙일련번호",
}
SAMPLE_PREFIX = "sample:"
#: 법령·행정규칙 별표 문서(D2-0247). 학습에 넣는 `별표구분` = ANNEX_TRAIN_KEEP. config `clean.annex_train_keep` 과 값이 같아야 함
ANNEX_DOC_KINDS = frozenset({"law_annex", "admrul_annex"})
ANNEX_TRAIN_KEEP = frozenset({"별표"})
ANNEX_FORM_REASON = "annex_form"


def annex_exclude(meta: Mapping[str, Any]) -> str | None:
    """별표 문서인데 학습에 넣을 구분이 아니면 annex_form. 조문·부칙은 None."""
    if meta.get("doc_kind") not in ANNEX_DOC_KINDS:
        return None
    gu = str((meta.get("src") or {}).get("별표구분") or "").strip() or "별표"
    return None if gu in ANNEX_TRAIN_KEEP else ANNEX_FORM_REASON


def exclude_reason(meta: Mapping[str, Any]) -> str | None:
    """labels.exclude_reason — 상류 triage 가 있으면 그대로, 없으면 별표 서식 규칙."""
    excl = (meta.get("triage") or {}).get("exclude_reason")
    return excl if excl else annex_exclude(meta)


def clean_doc(
    rec: Mapping[str, Any], *, pii_mask: Iterable[str], pii_keep: Iterable[str], box_convert: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    """입력 text_jsonl 레코드 → (clean_text_jsonl 레코드, 문서 통계).

    통계 = {normalized, kept{사유: n}, masked{범주: n}, protected{꼴: n}, chars_in, chars_out}."""
    meta = rec["metadata"]
    text = rec["text"]
    excl = exclude_reason(meta)
    boxed, n_norm, kept = T.normalize_boxes(text, convert=box_convert)
    masked_text, masked, prot = T.mask(boxed, pii_mask, pii_keep)
    out = {
        "id": rec["id"],
        "text": masked_text,
        "source": rec["source"],
        "metadata": meta,
        "attributes": {},
        "labels": {
            "quality_bucket": QUALITY_UNJUDGED,
            "relevance_tier": TIER_UNJUDGED,
            "exclude_reason": excl,
            "page_basis": None,
            "pii": {"rules": T.PII_RULES, "masked": masked},
        },
        "page_spans": [],
    }
    stats = {
        "normalized": n_norm,
        "kept": kept,
        "masked": masked,
        "protected": prot,
        "chars_in": len(text),
        "chars_out": len(masked_text),
        "exclude_reason": excl,
    }
    return out, stats


def unit_key(rec: Mapping[str, Any]) -> str:
    meta = rec.get("metadata") or {}
    field = UNIT_FIELDS.get(str(meta.get("doc_kind")))
    v = (meta.get("src") or {}).get(field) if field else None
    return (
        str(v) if v not in (None, "") else str(rec["id"])
    )  # pbench ids 의 표본 열쇠와 같은 규칙(빈 값 = 문서 id)


def sample_rank(key: str) -> str:
    return hashlib.sha256((SAMPLE_PREFIX + key).encode("utf-8")).hexdigest()


def choose_units(
    unit_of: Mapping[str, str], limit: int, registry_doc_ids: set[str] | None
) -> tuple[set[str], dict[str, int]]:
    """문서 id → 단위 열쇠 표에서 표본 단위를 고른다: 단위 해시 순 앞 limit ∪ (registry 가 표본이면) 그 단위 문서가 속한 단위.
    → (고른 단위 집합, {units_in, units_taken, registry_units_added})."""
    units = sorted(set(unit_of.values()), key=lambda k: (sample_rank(k), k))
    taken = set(units[:limit])
    added = 0
    if registry_doc_ids is not None:
        for doc_id in sorted(registry_doc_ids):
            u = unit_of.get(doc_id)
            if u is not None and u not in taken:
                taken.add(u)
                added += 1
    return taken, {"units_in": len(units), "units_taken": len(taken), "registry_units_added": added}


def empty_totals() -> dict[str, Any]:
    return {
        "docs_in": 0,
        "excluded": {r: 0 for r in ("empty_body", "body_in_attachment", ANNEX_FORM_REASON)},
        "candidates": 0,
        "normalized": 0,
        "kept": dict.fromkeys(T.KEEP_REASONS, 0),
        "masked": {},
        "protected": dict.fromkeys(T.KEEP_CATEGORIES, 0),
        "chars_in": 0,
        "chars_out": 0,
        "relevance_tier": {},
        "quality_bucket": {},
        "docs_in_registry": 0,
    }


def add_stats(tot: dict[str, Any], st: Mapping[str, Any], *, in_registry: bool) -> None:
    tot["docs_in"] += 1
    if st["exclude_reason"]:
        tot["excluded"][st["exclude_reason"]] = tot["excluded"].get(st["exclude_reason"], 0) + 1
    tot["normalized"] += st["normalized"]
    tot["candidates"] += st["normalized"] + sum(st["kept"].values())
    for k, v in st["kept"].items():
        tot["kept"][k] += v
    for k, v in st["masked"].items():
        tot["masked"][k] = tot["masked"].get(k, 0) + v
    for k, v in st["protected"].items():
        tot["protected"][k] += v
    tot["chars_in"] += st["chars_in"]
    tot["chars_out"] += st["chars_out"]
    tot["relevance_tier"][TIER_UNJUDGED] = tot["relevance_tier"].get(TIER_UNJUDGED, 0) + 1
    tot["quality_bucket"][QUALITY_UNJUDGED] = tot["quality_bucket"].get(QUALITY_UNJUDGED, 0) + 1
    tot["docs_in_registry"] += int(in_registry)


def merge_totals(parts: Iterable[Mapping[str, Any]], pii_mask: Iterable[str]) -> dict[str, Any]:
    tot = empty_totals()
    tot["masked"] = dict.fromkeys(pii_mask, 0)
    for p in parts:
        for k in (
            "docs_in",
            "candidates",
            "normalized",
            "chars_in",
            "chars_out",
            "docs_in_registry",
        ):
            tot[k] += p[k]
        for k in ("excluded", "kept", "masked", "protected", "relevance_tier", "quality_bucket"):
            for kk, v in p[k].items():
                tot[k][kk] = tot[k].get(kk, 0) + v
    return tot
