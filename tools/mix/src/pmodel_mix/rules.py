# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(N)
"""mix 규칙(docs/tools/mix.md §3, 판 2 차단 §13.1) — 문서 거름·과제 평문화(plain-1)·차단목록 대조·표본 고르기. 순수 함수."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping
from typing import Any

from . import norm as N

PLAIN_RULES = "plain-1"
DROP_REASONS = ("excluded_upstream", "doc_role", "exclude_doc", "blocklist", "registered_unit")
#: `count` 명령(판 4, §14)의 문서 거름 사유 — DROP_REASONS 의 앞 셋. 과제 전용 둘(blocklist·registered_unit)은 count 가 과제를 받지 않아 없음
CORPUS_DROP_REASONS = DROP_REASONS[:3]
#: 차단 열쇠의 셈 순서 — 한 기록은 가장 먼저 걸린 열쇠 하나로만 셈(mix.md §13.1-4)
BLOCK_KIND_ORDER = ("question_answer", "question", "title_answer")
#: 문서 표집(`doc_sample_share` < 1)으로 뺀 문서의 사유 이름 — 표집이 꺼져 있으면 장부의 닫힌 목록에 없음(기본 산출물 바이트 불변)
DOC_SAMPLE = "doc_sample"
DOC_SAMPLE_SEED = "mix-sample-1"
SAMPLE_PREFIX = "sample:"
_DATASET = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def drop_reasons(sampling: bool) -> tuple[str, ...]:
    """cpt 장부 `dropped` 의 닫힌 사유 목록 — 문서 표집이 켜졌을 때만 `doc_sample` 이 더해짐."""
    return (*DROP_REASONS, DOC_SAMPLE) if sampling else DROP_REASONS


def doc_sample_value(seed: str, doc_id: str) -> float:
    """문서 표집 값 — sha256(f"{seed}:{문서 id}") 앞 8바이트(빅엔디언 정수) ÷ 2^64, [0, 1). 토크나이저·순서·일꾼 수와 무관."""
    h = hashlib.sha256(f"{seed}:{doc_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def doc_sampled_out(share: float, seed: str, doc_id: str) -> bool:
    """표집으로 빼는 문서인가 — 값 < share 면 남김. share ≥ 1 은 표집 없음(값이 1.0 으로 반올림되는 경계도 안전)."""
    return share < 1.0 and not doc_sample_value(seed, doc_id) < share


def allowed_roles(context_to_cpt: bool) -> list[str]:
    return ["corpus", "qa_context"] if context_to_cpt else ["corpus"]


def plain_render(rec: Mapping[str, Any]) -> str:
    """plain-1: messages 의 content 를 차례로 `\\n` 으로 이음(역할 표지·특수 토큰 없음 — 설계 §6.4 plain_render)."""
    return "\n".join(str(m["content"]) for m in rec["messages"])


def corpus_drop(
    rec: Mapping[str, Any],
    allowed: Iterable[str],
    exclude_doc: set[str],
    *,
    excluded_sources: Iterable[str] = (),
) -> str | None:
    """문서 하나의 거름 사유(넣으면 None) — 순서: 제외 라벨 → doc_role → 시점 분리 보존 문서(exclude_doc)."""
    if rec.get("source") in set(excluded_sources):
        return "excluded_upstream"
    if (rec.get("labels") or {}).get("exclude_reason") is not None:
        return "excluded_upstream"
    if (rec.get("metadata") or {}).get("doc_role", "corpus") not in set(allowed):
        return "doc_role"
    if rec["id"] in exclude_doc:
        return "exclude_doc"
    return None


def corpus_reason(
    rec: Mapping[str, Any],
    original_reason: str | None,
    allowed: Iterable[str],
    exclude_doc: set[str],
    *,
    excluded_sources: Iterable[str] = (),
) -> str | None:
    """문서 하나의 최종 거름 사유 — 표시 뷰 이전(원본 문서)의 사유가 있으면 그것이 이기고, 없으면 뷰 문서의 `corpus_drop`.
    cpt(`checks.dataset_items`)와 count(`census`)가 같은 줄을 부름 — 표시 뷰가 추가한 제외 라벨보다 기존 원천·보존 목록의 사유가 먼저."""
    return original_reason or corpus_drop(
        rec, allowed, exclude_doc, excluded_sources=excluded_sources
    )


def corpus_drop_cause(rec: Mapping[str, Any], excluded_sources: Iterable[str] = ()) -> str | None:
    """`corpus_drop` 이 `excluded_upstream` 으로 거른 문서의 원인 이름(count 의 `excluded_upstream_causes` — mix.md §14.3).

    `excluded_source`(config 제외 원천) 먼저, 아니면 `label:<labels.exclude_reason>`. 둘 다 아니면 None(표시 뷰가 더한 제외 — 호출자가 뷰 원인을 붙임)."""
    if rec.get("source") in set(excluded_sources):
        return "excluded_source"
    reason = (rec.get("labels") or {}).get("exclude_reason")
    return None if reason is None else f"label:{reason}"


def derived_drop_kind(
    rec: Mapping[str, Any],
    *,
    block: set[str],
    exclude_doc: set[str],
    exclude_item: set[tuple[str, Any]],
    src_role: str,
    allowed: Iterable[str],
    excluded_sources: Iterable[str] = (),
) -> tuple[str | None, str | None]:
    """과제 레코드 하나의 (거름 사유, 차단 적중 종류) — 순서: 원천 문서 doc_role → 보존 단위(registered_unit) → 차단목록(blocklist).

    적중 종류는 사유가 `blocklist` 일 때만(`BLOCK_KIND_ORDER` 안), 아니면 None."""
    meta = rec["meta"]
    if rec.get("source") in set(excluded_sources) or meta.get("source") in set(excluded_sources):
        return "excluded_upstream", None
    if src_role not in set(allowed):
        return "doc_role", None
    if (
        meta["source_doc_id"] in exclude_doc
        or (meta["source_doc_id"], meta["unit_key"]) in exclude_item
    ):
        return "registered_unit", None
    kind = block_hit_kind(rec, block)
    if kind is not None:
        return "blocklist", kind
    return None, None


def derived_drop(
    rec: Mapping[str, Any],
    *,
    block: set[str],
    exclude_doc: set[str],
    exclude_item: set[tuple[str, Any]],
    src_role: str,
    allowed: Iterable[str],
    excluded_sources: Iterable[str] = (),
) -> str | None:
    """과제 레코드 하나의 거름 사유(넣으면 None) — 적중 종류가 필요하면 `derived_drop_kind`."""
    return derived_drop_kind(
        rec,
        block=block,
        exclude_doc=exclude_doc,
        exclude_item=exclude_item,
        src_role=src_role,
        allowed=allowed,
        excluded_sources=excluded_sources,
    )[0]


def block_hit_kind(rec: Mapping[str, Any], block: set[str]) -> str | None:
    """학습 기록의 meta.qa.{question, answer, title} 로 만든 열쇠가 차단목록에 있으면 먼저 걸린 종류(없으면 None).

    `title` 이 없거나 비면 title_answer 열쇠가 없어 앞 둘만 대조(판 1 과 같음)."""
    qa = rec["meta"].get("qa") or {}
    k = N.keys(str(qa.get("question") or ""), str(qa.get("answer") or ""), qa.get("title"))
    for kind in BLOCK_KIND_ORDER:
        if kind in k and k[kind] in block:
            return kind
    return None


def has_title(rec: Mapping[str, Any]) -> bool:
    """학습 기록의 meta.qa.title 이 (공백 제거 뒤) 비지 않은 문자열인가 — mix.title_coverage 의 with_title."""
    t = (rec["meta"].get("qa") or {}).get("title")
    return isinstance(t, str) and bool(t.strip())


def block_hit(rec: Mapping[str, Any], block: set[str]) -> bool:
    return block_hit_kind(rec, block) is not None


def sample_rank(doc_id: str) -> str:
    return hashlib.sha256((SAMPLE_PREFIX + doc_id).encode("utf-8")).hexdigest()


def take_sample(ids: list[str], limit: int) -> set[str]:
    return set(sorted(ids, key=lambda i: (sample_rank(i), i))[:limit])


def dataset_ok(name: str) -> bool:
    return bool(_DATASET.match(name))
