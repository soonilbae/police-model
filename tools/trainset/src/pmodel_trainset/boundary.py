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

from . import articles
from . import doctasks as D
from . import nearhash as NH

#: 보존 조의 오답 보기를 다시 고르는 씨앗 — derive 평가 후보 실행의 씨앗과 같은 계약 상수(seed 파라미터와 무관 — GE170)
B1P_SEED = 0
#: 근접 적중을 「걸린 봉인 항목의 법령 = 후보 법령」일 때만 빼는 과제(사람 결정 D2-0505 ④ — 다른 과제는 근접 그대로 뺌)
NEAR_RELAXED_TASKS = frozenset({"article_number"})
#: 걸린 봉인 항목의 주인을 되짚지 못해도 같은 법령 보존 조와 밴드 열쇠(16 개 중)가 이만큼 이상 겹치면 「같은 법령 의심」으로 보아 완화하지 않고 뺌(사람 결정 D2-0510 ③ —
#: 실데이터로 잰 근거는 docs/tools/trainset.md §18.6). 걸림 규칙(B4)의 `GEN_MIN_BAND_HITS`(3)와 다른 값 — 그것은 「근접」, 이것은 「그 보존 조의 변형」
SUSPECT_BAND_OVERLAP = 6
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
    #: exclude_doc 기록 단위의 지문 문서(구현 회차 3 — QA 기록을 읽어 `with_record_docs` 가 채움). 문서째와 같게 다룸(보수 쪽 — 계약 §7 B1 ③)
    record_docs: set[str] = field(default_factory=set)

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
        """문서 과제의 단위(문서, 항목 열쇠)가 보존인가 — 문서째(exclude_doc 기록 단위의 지문 문서 포함)이거나 그 항목."""
        return (
            doc_id in self.whole_docs
            or doc_id in self.record_docs
            or (unit_key is not None and (doc_id, unit_key) in self.items)
        )

    def qa_held(self, qa_id: str | None, docs: Iterable[str]) -> bool:
        """QA 기록이 보존인가 — 기록 단위(QA 기록 id 대조 — GE151) 또는 그 기록이 기대는 문서(지문·doc_ref)가 문서째 보존."""
        if qa_id is not None and qa_id in self.records:
            return True
        return any(d in self.whole_docs or d in self.record_docs for d in docs)

    def with_record_docs(self, doc_of: Mapping[str, str | None]) -> HeldView:
        """exclude_doc 기록 단위(115 1·형사 3 ㉠)의 지문 문서를 문서째로 더한 사본 — doc_of = QA 기록 id → doc_ref 문서 id."""
        extra = {str(doc_of[r]) for r in self.records_doc_policy if doc_of.get(r)}
        return HeldView(
            self.whole_docs,
            self.items,
            self.records,
            self.records_doc_policy,
            self.record_docs | extra,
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
    #: 색인 항목 번호 → 그 항목을 지은 보존 조문의 법령 문서 id(공개 재료 — 보존 목록의 조 단위·법령 글 — 에서 derive 평가 후보의 문항을 다시 지어
    #: 완전 일치 열쇠로 되짚음; 봉인 묶음은 열지 않음). measure trainset.boundary.near_owner 만 씀
    near_owner: dict[int, str] = field(default_factory=dict, repr=False)
    #: near_owner 를 지을 재료(법령 문서)가 있었나 — 없으면 T9 완화를 하지 않음(주인을 못 되짚는 것을 「다른 법령」으로 오인해 통째로 풀리는 것을 막음)
    owners_ready: bool = False
    #: 주인을 되짚지 못한 색인 항목 번호 → 그 항목과 밴드 열쇠가 `SUSPECT_BAND_OVERLAP` 개 이상 겹치는 보존 조의 법령 문서 id(D2-0510 ③ — 변형이라 완전 일치 열쇠로 못 되짚은 항목)
    near_suspect: dict[int, frozenset[str]] = field(default_factory=dict, repr=False)

    def by_unit(
        self,
        doc_id: str,
        unit_key: str | None,
        held_wrong: set[str],
        qa_id: str | None = None,
        also_docs: Sequence[str] = (),
    ) -> str | None:
        """단위 열쇠로 가르는 경계(B1 → B1′ → B2 → B3 id → B7 id) — 빠지면 이름, 아니면 None.
        QA 과제(구현 회차 3)는 qa_id(기록 단위)와 also_docs(지문·doc_ref 문서 — 문서째 대조)도 같은 순서로 봄."""
        docs = (doc_id, *also_docs)

        def hit(v: HeldView) -> bool:
            return v.unit_held(doc_id, unit_key) or v.qa_held(qa_id, docs)

        if hit(self.held):
            return "held_out"
        if unit_key is not None and unit_key in held_wrong:
            return "distractor_of_held_out"
        if hit(self.held_final):
            return "held_out_v01"
        if hit(self.block_ids):
            return "blocklist"
        if self.gen_ids is not None and hit(self.gen_ids):
            return "blocklist_gen"
        return None

    def near_owner_class(self, question: str, options: Sequence[str], owner_doc: str) -> str:
        """근접 적중(B4)을 걸린 봉인 항목의 주인으로 나눔(measure 만 — 판정 규칙은 그대로, 사람 결정 D2-0501 ③).
        same_law = 걸린 항목 가운데 이 과제와 같은 법령 문서의 보존 조문 문항이 있음 · other_law = 걸린 항목이 다른 법령의 보존 조문 문항뿐 ·
        suspect_same_law = 주인을 되짚지 못한 걸린 항목이 이 과제와 같은 법령 문서의 보존 조와 밴드가 크게 겹침(D2-0510 ③ — 같은 법령 항목의 변형으로 의심) ·
        not_law_item = 걸린 항목의 주인을 조문 문항으로 되짚지 못함(조문 문항이 아닌 봉인 묶음 — 기출·다른 원천)."""
        es = NH.near_entries(question, options, self.near)
        owners = {self.near_owner[e] for e in es if e in self.near_owner}
        if owner_doc in owners:
            return "same_law"
        # 주인을 되짚지 못한 항목 가운데 같은 법령 보존 조의 변형으로 보이는 것(D2-0510 ③) — 완전 일치 주인이 다른 법령이어도 하나라도 의심이면 같은 법령 쪽
        if any(owner_doc in self.near_suspect.get(e, ()) for e in es if e not in self.near_owner):
            return "suspect_same_law"
        if owners:
            return "other_law"
        return "not_law_item"

    def near_relaxed(
        self, task: str, question: str, options: Sequence[str], owner_doc: str
    ) -> str | None:
        """T9 근접 완화(사람 결정 D2-0505 ④) — 이 과제가 완화 대상이고 걸린 봉인 항목의 법령이 후보 법령과 **같지 않으면** 그 주인 나눔 이름(other_law·not_law_item),
        빼야 하면(같은 법령 · 같은 법령 의심 `suspect_same_law`) 또는 완화 대상이 아니면 None. 근접 규칙(B4 — pbench near_human 사본) 자체는 그대로: 근접 여부는 `near_check` 가 먼저 가른다."""
        if task not in NEAR_RELAXED_TASKS or not self.owners_ready:
            return None
        cls = self.near_owner_class(question, options, owner_doc)
        return None if cls in ("same_law", "suspect_same_law") else cls

    def by_text(
        self,
        question: str,
        answer: str,
        title: str | None,
        options: Sequence[str],
        *,
        task: str | None = None,
        owner_doc: str = "",
    ) -> tuple[str | None, str | None, str | None]:
        """글로 가르는 경계(B3 파생 → B4 근접 → B7 파생) — (빠진 이름 | None, 근접 판정 방법 | None, 근접을 완화해 둔 주인 나눔 | None).
        B5 는 호출자가 문서 뷰로. task·owner_doc 은 근접 완화(T9 — `near_relaxed`)에만 씀: 완화하면 근접 적중이어도 빼지 않고 B7 파생 층으로 넘어감."""
        keys = NH.derived_keys(question, answer, title)
        if any(k in self.block_keys for k in keys):
            return "blocklist", None, None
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
        relaxed = None
        if r.near:
            relaxed = self.near_relaxed(task or "", question, options, owner_doc)
            if relaxed is None:
                return "eval_similar", r.how, None
        if self.gen_keys is not None and any(k in self.gen_keys for k in keys):
            return "blocklist_gen", None, relaxed
        return None, None, relaxed


def near_owners(
    idx: NH.NearIndex,
    law_docs: Iterable[tuple[str, str, str]],
    views: Sequence[HeldView],
) -> dict[int, str]:
    """색인 항목 → 보존 조문의 법령 문서 id. law_docs = (문서 id, 법령 이름, 본문). 보존 조(views 의 항목 단위)마다 derive 평가 후보와 같은 규칙
    (틀 `ARTICLE_TMPL`·오답 셋 씨앗 B1P_SEED)으로 문항을 다시 지어, 보기 포함 꼴·질문만 꼴의 완전 일치 열쇠가 같은 항목을 그 문서의 것으로 봄."""
    by_key = idx.entries_of_key()
    if not by_key:
        return {}
    out: dict[int, str] = {}
    held_of: dict[str, set[str]] = {}
    for v in views:
        for d, k in v.items:
            held_of.setdefault(d, set()).add(k)
    for did, law, text in law_docs:
        held = held_of.get(did)
        if not held:
            continue
        arts = articles.judge(text)
        elig = [a.key for a in arts if a.reason is None]
        for a in arts:
            if a.key not in held or a.reason is not None:
                continue
            q = D.ARTICLE_TMPL.format(law=law, title=a.title)
            opts = [a.key, *D.distractors(did, a.key, elig, B1P_SEED)]
            for o in (opts, []):
                for e in by_key.get(NH.compare_key(q, o, exam=bool(o)), ()):
                    out[e] = did
    return out


def near_overlaps(
    idx: NH.NearIndex,
    law_docs: Iterable[tuple[str, str, str]],
    views: Sequence[HeldView],
    resolved: Iterable[int],
    floor: int,
) -> dict[int, dict[str, int]]:
    """주인을 되짚지 못한 색인 항목(`resolved` 밖) → 보존 조의 법령 문서 id → 그 문서의 보존 조 가운데 밴드 열쇠가 가장 많이 겹친 수(`floor` 이상만).
    보존 조는 질문만 꼴(법령 이름·조 제목으로 지은 틀 글 — `near_owners` 와 같은 틀)의 밴드 16 개를 항목의 밴드와 맞춤. 판정이 아니라 재료 — 임계는 `SUSPECT_BAND_OVERLAP`."""
    done = set(resolved)
    held_of: dict[str, set[str]] = {}
    for v in views:
        for d, k in v.items:
            held_of.setdefault(d, set()).add(k)
    out: dict[int, dict[str, int]] = {}
    for did, law, text in law_docs:
        held = held_of.get(did)
        if not held:
            continue
        for a in articles.judge(text):
            if a.key not in held or a.reason is not None:
                continue
            bands = NH.bands_of(
                NH.compose(NH.norm(D.ARTICLE_TMPL.format(law=law, title=a.title)), [])[0]
            )
            hits: dict[int, int] = {}
            for b in bands or ():
                for e in idx.by_band.get(b, ()):
                    if e not in done:
                        hits[e] = hits.get(e, 0) + 1
            for e, n in hits.items():
                if n >= floor and n > out.get(e, {}).get(did, 0):
                    out.setdefault(e, {})[did] = n
    return out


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
