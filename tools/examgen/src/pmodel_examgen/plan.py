# SPDX-License-Identifier: Apache-2.0
"""닻 고르기(`eg.units` — 엔진 `prepare` 훅, docs/tools/examgen.md §3) — 풀 레코드 → 단위. 결정적(시각·난수·파일·네트워크 없음).

- 풀의 원천이 네 원천(법령·판례·교재·매뉴얼) 밖이면 단위가 아니라 시작 전 거부(precheck `inputs.pool_source`) — 여기서는 `source_not_allowed` 로 건너뜀(이중 방어).
- 보존 목록(문서째 · 조항 단위 — 엔진 `HeldUnits`)의 문장은 `held_out` 로 건너뜀(풀이 이미 뺐지만 생성 공통 보증을 같은 셈으로 다시 — 계약 §3).
- 과목 몫(`anchor_quota`): 과목 층마다 `sha256("eganc:<seed>:<문장 열쇠>")` 순 앞 n(표에 없는 과목 0, null = 전부). 표본(`limit`): 고른 닻을 같은 순으로 앞 N.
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
ANCHOR_RULE = "eg-anchor-1"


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


def is_held(rec: Mapping[str, Any], held: Any) -> bool:
    """닻이 보존 목록에 있나 — 문서째 보존(문서 id) · 조항 단위(문서 id + 풀의 unit_key). `held` = 엔진 HeldUnits 또는 문서 id 집합."""
    doc = str((rec.get("anchor") or {}).get("doc_id") or "")
    if hasattr(held, "whole_docs"):
        if doc in held.whole_docs:
            return True
        uk = (rec.get("meta") or {}).get("unit_key")
        return uk is not None and str(uk) in held.items.get(doc, frozenset())
    return doc in set(held or ())


def plan_units(ctx: Any, rows: Iterable[Mapping[str, Any]], held: Any) -> Plan:
    """`eg.units` — 풀 레코드 → 단위(id 순). `ctx.params` 에서 seed·anchor_quota·limit 를 읽음."""
    p = ctx.params
    rows = list(rows)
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
    chosen: list[ExamUnit] = []
    by_subj: dict[str, list[ExamUnit]] = {}
    for u in cands:
        by_subj.setdefault(u.subject, []).append(u)
    for subj, us in sorted(by_subj.items()):
        us.sort(key=lambda x: (anchor_order(p.seed, x.id), x.id))
        n = len(us) if quota is None else int(quota.get(subj, 0))
        chosen += us[:n]
    chosen.sort(key=lambda x: (anchor_order(p.seed, x.id), x.id))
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


__all__ = ["ANCHOR_RULE", "ExamUnit", "Plan", "anchor_order", "is_held", "plan_units"]
