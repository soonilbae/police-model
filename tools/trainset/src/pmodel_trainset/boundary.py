# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(NH)
"""경계 검사 B1~B7 의 판정 재료 — 보존 목록·차단목록·근접 색인을 **읽기만** 해서 「이 단위·이 과제는 학습에서 빠지는가」를 가른다(docs/tools/trainset.md §7).

순서(빠진 이름 — 장부 `dropped.<이름>`): 단위 열쇠로 가르는 것이 먼저(B1 `held_out` → B1′ `distractor_of_held_out` → B2 `held_out_v01` →
B3 id 층 `blocklist` → B7 id 층 `blocklist_gen`), 과제를 지은 뒤 글로 가르는 것이 다음(B3 파생 층 `blocklist` → B4 `eval_similar` →
B5 `marked` → B7 파생 층 `blocklist_gen`). B6(원천 용도)은 시작 전 검사(`source_not_allowed`).
판정 함수는 순수 함수 — 사후 검사(`trainset.rederive`·`trainset.near_recheck`)가 같은 입력으로 다시 부른다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import nearhash as NH

#: 보존 조의 오답 보기를 다시 고르는 씨앗 — derive 평가 후보 실행의 씨앗과 같은 계약 상수(seed 파라미터와 무관 — GE170)
B1P_SEED = 0
#: 빠진 이름(경계 — §7). 과제 판정 이름은 doctasks 가 따로 둠
BOUNDARY_DROPS = (
    "excluded_upstream",
    "held_out",
    "distractor_of_held_out",
    "held_out_v01",
    "blocklist",
    "blocklist_gen",
    "eval_similar",
    "marked",
    "origin_excluded",
)
#: measure trainset.boundary 의 칸(B1~B7 → 뺀 수)
BOUNDARY_OF = {
    "held_out": "B1",
    "distractor_of_held_out": "B1p",
    "held_out_v01": "B2",
    "blocklist": "B3",
    "eval_similar": "B4",
    "marked": "B5",
    "origin_excluded": "B6",
    "blocklist_gen": "B7",
}


@dataclass
class HeldView:
    """보존 단위의 판정 꼴(GE150·GE151). 항목 열쇠가 빈 단위(정책 무관)·exclude_doc 단위 = 문서째, 항목 단위 = (문서, 항목 열쇠), 기록 단위 = 기록 id.
    exclude_doc 기록 단위는 그 기록의 지문 문서까지 문서째(보수 쪽) — 기록의 지문 문서는 QA 과제(회차 3)가 기록을 읽을 때 정함."""

    whole_docs: set[str] = field(default_factory=set)
    items: set[tuple[str, str]] = field(default_factory=set)
    records: set[str] = field(default_factory=set)
    records_doc_policy: set[str] = field(default_factory=set)

    @classmethod
    def of_units(cls, units: Iterable[Mapping[str, Any]]) -> HeldView:
        v = cls()
        for u in units:
            kind, did, ik = u.get("kind"), str(u.get("doc_id")), u.get("item_key")
            pol = u.get("train_policy")
            if kind == "record":
                v.records.add(did)
                if pol == "exclude_doc":
                    v.records_doc_policy.add(did)
            elif not ik or pol == "exclude_doc":
                v.whole_docs.add(did)
            else:
                v.items.add((did, str(ik)))
        return v

    @classmethod
    def of_blocklist_ids(cls, rows: Iterable[Mapping[str, Any]]) -> HeldView:
        """차단목록 id 층(`{unit_id, doc_id, item_key, train_policy}`) — 단위와 같은 규칙(기록 단위 id 는 `record:` 접두)."""
        v = cls()
        for r in rows:
            did, ik, pol = str(r.get("doc_id")), r.get("item_key"), r.get("train_policy")
            if str(r.get("unit_id", "")).startswith("record:"):
                v.records.add(did)
                if pol == "exclude_doc":
                    v.records_doc_policy.add(did)
            elif not ik or pol == "exclude_doc":
                v.whole_docs.add(did)
            else:
                v.items.add((did, str(ik)))
        return v

    def unit_held(self, doc_id: str, unit_key: str | None) -> bool:
        """문서 과제의 단위(문서, 항목 열쇠)가 보존인가 — 문서째이거나 그 항목."""
        return doc_id in self.whole_docs or (
            unit_key is not None and (doc_id, unit_key) in self.items
        )

    def held_items_of(self, doc_id: str) -> set[str]:
        return {k for d, k in self.items if d == doc_id}


@dataclass
class Boundary:
    """한 실행의 경계 재료 전부."""

    held: HeldView
    held_final: HeldView
    block_ids: HeldView
    block_keys: set[str]
    gen_ids: HeldView | None
    gen_keys: set[str] | None
    near: NH.NearIndex
    short_min_words: int
    answer_token_vocab: Sequence[str]
    #: 근접 판정 기억(같은 질문·보기 → 같은 결과). 사후 검사 trainset.rederive 가 같은 Boundary 로 다시 지을 때 근접 셈을 되풀이하지 않게 —
    #: 근접 독립 재검사는 trainset.near_recheck 가 이 기억을 쓰지 않고 nearhash 를 직접 부름
    near_memo: dict[tuple[str, tuple[str, ...]], NH.NearResult] = field(
        default_factory=dict, repr=False
    )

    def by_unit(self, doc_id: str, unit_key: str | None, held_wrong: set[str]) -> str | None:
        """단위 열쇠로 가르는 경계(B1 → B1′ → B2 → B3 id → B7 id) — 빠지면 이름, 아니면 None."""
        if self.held.unit_held(doc_id, unit_key):
            return "held_out"
        if unit_key is not None and unit_key in held_wrong:
            return "distractor_of_held_out"
        if self.held_final.unit_held(doc_id, unit_key):
            return "held_out_v01"
        if self.block_ids.unit_held(doc_id, unit_key):
            return "blocklist"
        if self.gen_ids is not None and self.gen_ids.unit_held(doc_id, unit_key):
            return "blocklist_gen"
        return None

    def by_text(
        self, question: str, answer: str, title: str | None, options: Sequence[str]
    ) -> tuple[str | None, str | None]:
        """글로 가르는 경계(B3 파생 → B4 근접 → B7 파생) — (빠진 이름 | None, 근접 판정 방법 | None). B5 는 호출자가 문서 뷰로."""
        keys = NH.derived_keys(question, answer, title)
        if any(k in self.block_keys for k in keys):
            return "blocklist", None
        mk = (question, tuple(options))
        r = self.near_memo.get(mk)
        if r is None:
            r = self.near_memo[mk] = NH.near_check(
                question,
                options,
                self.near,
                short_min_words=self.short_min_words,
                answer_token_vocab=self.answer_token_vocab,
            )
        if r.near:
            return "eval_similar", r.how
        if self.gen_keys is not None and any(k in self.gen_keys for k in keys):
            return "blocklist_gen", None
        return None, None


def contains_problems(
    prior: Iterable[Mapping[str, Any]], new: Iterable[Mapping[str, Any]]
) -> list[str]:
    """inputs.registry_final_contains — 옛 판(v0)의 단위마다 새 판(v0.1)에 같은 unit_id·reason·train_policy 가 있음(pbench contains_prior 와 같은 판정)."""
    have = {u["unit_id"]: u for u in new}
    bad = []
    for u in prior:
        n = have.get(u["unit_id"])
        if n is None:
            bad.append(f"{u['unit_id']}: v0.1 에 없음")
        elif (n.get("reason"), n.get("train_policy")) != (u.get("reason"), u.get("train_policy")):
            bad.append(f"{u['unit_id']}: 사유·정책이 v0.1 에서 다름")
    return bad
