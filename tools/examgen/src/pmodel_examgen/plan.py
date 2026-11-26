# SPDX-License-Identifier: Apache-2.0
"""닻 고르기(`eg.units` — 엔진 `prepare` 훅, docs/tools/examgen.md §3) — 풀 레코드 → 단위. 결정적(시각·난수·파일·네트워크 없음).

- 풀의 원천이 네 원천(법령·판례·교재·매뉴얼) 밖이면 단위가 아니라 시작 전 거부(precheck `inputs.pool_source`) — 여기서는 `source_not_allowed` 로 건너뜀(이중 방어).
- 보존 목록(문서째 · 조항 단위 — 엔진 `HeldUnits`)의 문장은 `held_out` 로 건너뜀(풀이 이미 뺐지만 생성 공통 보증을 같은 셈으로 다시 — 계약 §3).
- 과목 몫(`anchor_quota`): 과목 층마다 `sha256("eganc:<seed>:<문장 열쇠>")` 순 앞 n(표에 없는 과목 0, null = 전부). 표본(`limit`): 고른 닻을 같은 순으로 앞 N. 참 보기 판정(true_vet) 켬이면 두 차례 모두 앞에 `sha256("egtop:<seed>:<주제 열쇠>")` 를 둬 주제째 고름(eg-anchor-2 — 계약 §17.4 ⑹).
  고르지 않은 닻은 장부에 줄을 남기지 않는다(엔진 생성 범위 고르기와 같은 규칙). 건너뛴 닻은 줄을 남긴다.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .params import SOURCES_ALLOWED

#: 닻 고르기 판(장부·measure 에 남음 — 고르는 법을 바꾸면 올림)
ANCHOR_RULE = "eg-anchor-2"  # 판 2(EG2b): true_vet 켬이면 주제째 고름 — 참 보기 후보가 채택 닻에 묶여(계약 §17.4 ⑵) 표본이 주제마다 흩어지면 문항(주제 안 서로 다른 단위 넷)을 못 지음


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass
class ExamUnit:
    """단위 = 풀의 문장 하나(닻). `text` = 원문 문장(판정 칸 인용 재대조 원천), `sha256` = 단위 열쇠의 입력 글 지문(원문 문장 sha256)."""

    id: str
    sha256: str
    text: str
    rec: Mapping[str, Any] = field(default_factory=dict)
    skip_reason: str | None = None
    assignment: str | None = None
    stratum: str = ""

    @property
    def source(self) -> str:
        return str((self.rec.get("meta") or {}).get("source") or "")

    @property
    def subject(self) -> str:
        return str((self.rec.get("meta") or {}).get("subject") or "")

    @property
    def doc_id(self) -> str:
        return str((self.rec.get("anchor") or {}).get("doc_id") or "")

    @property
    def neighbors(self) -> list[Mapping[str, Any]]:
        return list(self.rec.get("neighbors") or [])


@dataclass
class Plan:
    units: list[ExamUnit]
    n_input: int
    skipped: dict[str, int]
    by_subject: dict[str, dict[str, int]]  # 과목 → {pool, held_out, chosen}
    ids: set[str]


def anchor_order(seed: int, key: str) -> str:
    return sha(f"eganc:{seed}:{key}")


def unit_order(seed: int, u: ExamUnit, topical: bool) -> tuple[str, ...]:
    """닻 차례 — 기본 sha256(eganc:seed:열쇠). topical(true_vet 켬)이면 앞에 sha256(egtop:seed:주제 열쇠)를 둬 주제째 이어지게."""
    k = (anchor_order(seed, u.id), u.id)
    if not topical:
        return k
    tk = str((u.rec.get("meta") or {}).get("topic_key") or "")
    return (sha(f"egtop:{seed}:{tk}"), *k)


@dataclass(frozen=True)
class HeldIndex:
    """보존 목록의 한 번 지은 색인 — 문서째 보존 문서 id · 문서 id → 항목 열쇠 집합.

    엔진 `HeldUnits.whole_docs`·`items` 는 부를 때마다 줄 전부를 다시 훑는 속성이라(보존 줄 수십만), 닻마다 부르면 풀 크기 × 보존 줄 수가 된다
    (EG2b ㉠: 법령 풀 12,318 에 `--limit 300` 이 닻 고르기에서만 닻 160 개에 41 초 — 다 고르려면 약 53 분). 여기서 한 번만 짓는다."""

    whole_docs: frozenset[str]
    items: Mapping[str, frozenset[str]]
    docs_only: bool = False


def held_index(held: Any) -> HeldIndex:
    """엔진 `HeldUnits`·문서 id 집합·이미 지은 색인 → `HeldIndex`(멱등)."""
    if isinstance(held, HeldIndex):
        return held
    if hasattr(held, "whole_docs"):
        return HeldIndex(frozenset(held.whole_docs), dict(held.items))
    return HeldIndex(frozenset(str(x) for x in (held or ())), {}, docs_only=True)


def is_held(rec: Mapping[str, Any], held: Any) -> bool:
    """닻이 보존 목록에 있나 — 문서째 보존(문서 id) · 조항 단위(문서 id + 풀의 unit_key). `held` = 엔진 HeldUnits·문서 id 집합·`HeldIndex`.
    여러 번 부르는 곳은 `held_index` 로 한 번 지어 넘긴다(엔진 속성은 부를 때마다 다시 셈)."""
    hx = held_index(held)
    doc = str((rec.get("anchor") or {}).get("doc_id") or "")
    if doc in hx.whole_docs:
        return True
    if hx.docs_only:
        return False
    uk = (rec.get("meta") or {}).get("unit_key")
    return uk is not None and str(uk) in hx.items.get(doc, frozenset())


def plan_units(ctx: Any, rows: Iterable[Mapping[str, Any]], held: Any) -> Plan:
    """`eg.units` — 풀 레코드 → 단위(id 순). `ctx.params` 에서 seed·anchor_quota·limit 를 읽음."""
    p = ctx.params
    rows = list(rows)
    held = held_index(held)
    skipped: Counter[str] = Counter()
    by_subject: dict[str, dict[str, int]] = {}
    units: list[ExamUnit] = []
    cands: list[ExamUnit] = []
    for r in rows:
        meta = r.get("meta") or {}
        anc = r.get("anchor") or {}
        text = str(anc.get("text") or "")
        u = ExamUnit(
            id=str(r["id"]),
            sha256=sha(text),
            text=text,
            rec=r,
            stratum=str(meta.get("source") or ""),
        )
        subj = str(meta.get("subject") or "")
        bs = by_subject.setdefault(subj, {"pool": 0, "held_out": 0, "chosen": 0})
        bs["pool"] += 1
        if u.source not in SOURCES_ALLOWED:
            u.skip_reason = "source_not_allowed"
        elif is_held(r, held):
            u.skip_reason = "held_out"
            bs["held_out"] += 1
        if u.skip_reason is not None:
            skipped[u.skip_reason] += 1
            units.append(u)
        else:
            cands.append(u)
    quota = p.anchor_quota
    topical = bool(getattr(p, "true_vet", False))
    chosen: list[ExamUnit] = []
    by_subj: dict[str, list[ExamUnit]] = {}
    for u in cands:
        by_subj.setdefault(u.subject, []).append(u)
    for subj, us in sorted(by_subj.items()):
        us.sort(key=lambda x: unit_order(p.seed, x, topical))
        n = len(us) if quota is None else int(quota.get(subj, 0))
        chosen += us[:n]
    chosen.sort(key=lambda x: unit_order(p.seed, x, topical))
    if p.limit is not None:
        chosen = chosen[: p.limit]
    for u in chosen:
        by_subject[u.subject]["chosen"] += 1
    units += chosen
    units.sort(key=lambda x: x.id)
    return Plan(
        units,
        len(rows),
        dict(sorted(skipped.items())),
        dict(sorted(by_subject.items())),
        {u.id for u in units},
    )


__all__ = [
    "ANCHOR_RULE",
    "ExamUnit",
    "HeldIndex",
    "Plan",
    "anchor_order",
    "held_index",
    "unit_order",
    "is_held",
    "plan_units",
]
