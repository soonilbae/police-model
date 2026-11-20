# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(J·SK·T·RV·OT)
"""자리 계획 — 입력(판례 정제·법령 정제·보존 목록·죄명 표 판정·가상 표)에서 자리(판결)를 고르고 뼈대·가상화·꼴 배정까지(docs/tools/casegen.md §4).
`generate` 의 엔진 `prepare` 훅과 사후 검사(`cg.assign_matches_plan`·`units.covers_input` — 입력에서 다시 지음)가 같은 함수를 쓴다.

표본(`limit`)은 자리(뼈대가 지어진 판결) 가운데 sha256(`cg-limit:<seed>:<doc_id>`) 순 앞 N — 법원·연도가 몰리지 않게. 표본이면 장부에는 고른 자리만,
전체 실행이면 입력 판결 전부(건너뜀 포함)가 줄 하나씩.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import cgtypes as T
from . import judgment as J
from . import offense_table as OT
from . import review as RV
from . import skeleton as SK
from .statute import StatuteIndex

#: 조를 읽는 법령(죄명 표 행·소추조건·긴급체포·총칙) — 나머지 법령은 이름만(해당 법조 이름 풀이)
BASE_LAWS = ("형법", "형사소송법")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def wanted_laws() -> set[str]:
    return {J.law_key(str(r["law_doc"])) for r in OT.ROWS} | {J.law_key(x) for x in BASE_LAWS}


@dataclass
class PlanInputs:
    """계획 재료 — 입력에서 한 번 읽음."""

    statute: StatuteIndex
    laws: J.LawNames
    held_docs: frozenset[str]
    held_items: frozenset[tuple[str, str]]  #: (법령 문서 id, 조) — 보존 목록 조 단위
    adoption: SK.Adoption
    tables: SK.SurrogateTables

    @property
    def held_article_keys(self) -> set[str]:
        by_doc = {d.doc_id: law for law, d in self.statute.laws.items()}
        return {f"{by_doc[d]}|{a}" for d, a in self.held_items if d in by_doc}


def load_inputs(
    statute_rows: Iterable[Mapping[str, Any]], held_units: Any, p: Any, root: Path
) -> PlanInputs:
    statute = StatuteIndex.of(statute_rows, want=wanted_laws())
    laws = J.LawNames.of(statute.names_all)
    lines = list(getattr(held_units, "lines", ()) or ())
    held_docs = frozenset(
        str(u["doc_id"]) for u in lines
    )  # 단위가 하나라도 있는 문서 전부(보수 쪽 — 판례는 모두 문서째)
    held_items = frozenset(
        (str(u["doc_id"]), str(u["item_key"])) for u in lines if u.get("item_key") is not None
    )
    g = RV.gate(p.offense_table_review, root)
    names = RV.read_ref("surrogate_names", p.surrogate_names, root)
    regions = RV.read_ref("surrogate_regions", p.surrogate_regions, root)
    blk = RV.read_ref("name_blocklist", p.name_blocklist, root)
    tables = SK.SurrogateTables.parse(names, regions, blk)
    return PlanInputs(statute, laws, held_docs, held_items, SK.Adoption(g.adopted), tables)


@dataclass
class Plan:
    units: list[T.CaseUnit]  #: 장부에 줄이 생기는 자리(표본이면 고른 자리만 — id 순)
    planned: list[T.CaseUnit]  #: 뼈대가 지어진 자리 전부(표본 앞)
    n_input: int
    skipped: Counter[str] = field(default_factory=Counter)  #: 입력 전부의 생성 전 제외 사유
    coverage: dict[str, Any] = field(default_factory=dict)
    no_forms: int = 0
    ids: set[str] = field(default_factory=set)  #: 입력 판결 id 전부(record.lineage)
    texts: dict[str, str] = field(
        default_factory=dict
    )  #: 자리 판결의 글(근거 좌표 대조 — 판례 정제 전부를 메모리에 두지 않음)


def plan_units(ctx: Any, prec_rows: Iterable[Mapping[str, Any]], inp: PlanInputs) -> Plan:
    """`units` 플러그인 `cg.units` — 판결 → 자리(§4.1). 첫 인자는 엔진 꼴 `PluginCtx.for_build(params)`."""
    p = ctx.params
    units: list[T.CaseUnit] = []
    planned: list[T.CaseUnit] = []
    skipped: Counter[str] = Counter()
    cov_names: Counter[str] = Counter()
    cov_unknown: Counter[str] = Counter()
    cand = covered = 0
    n = 0
    no_forms = 0
    ids: set[str] = set()
    texts: dict[str, str] = {}
    for row in prec_rows:
        ids.add(
            str(row["id"])
        )  # 흘려 읽음(판례 정제 전부를 메모리에 두지 않음) — 장부 순서는 끝에서 id 로
        n += 1
        sel = SK.select(
            row,
            held=inp.held_docs,
            laws=inp.laws,
            statute=inp.statute,
            adoption=inp.adoption,
            min_facts_chars=p.min_facts_chars,
        )
        if sel.skip in ("offense_unknown", "offense_not_adopted") or sel.skeleton is not None:
            cand += 1
            covered += sel.covered
            for nm in sel.names:
                (cov_names if nm in OT.by_case_name() else cov_unknown)[nm] += 1
        if sel.skeleton is None:
            skipped[str(sel.skip)] += 1
            units.append(T.skipped_unit(sel.doc_id, str(sel.skip)))
            continue
        u = skeleton_of(ctx, row, sel.skeleton, inp)
        if u is None:
            no_forms += 1
            skipped["old_law_only"] += 1
            units.append(T.skipped_unit(sel.doc_id, "old_law_only"))
            continue
        units.append(u)
        planned.append(u)
        texts[u.id] = J.nfc(str(row.get("text") or ""))
    units.sort(key=lambda u: u.id)
    planned.sort(key=lambda u: u.id)
    if p.limit is not None:
        take = {
            u.id for u in sorted(planned, key=lambda u: sha(f"cg-limit:{p.seed}:{u.id}"))[: p.limit]
        }
        units = [u for u in units if u.id in take]
    coverage = {
        "candidates": cand,
        "covered": covered,
        "by_offense": dict(sorted(cov_names.items())),
        "unknown_top": dict(cov_unknown.most_common(30)),
    }
    return Plan(units, planned, n, skipped, coverage, no_forms, ids, texts)


def skeleton_of(
    ctx: Any, row: Mapping[str, Any], sk: SK.Skeleton, inp: PlanInputs
) -> T.CaseUnit | None:
    """`span` 플러그인 `cg.skeleton` — 뼈대에 가상화·꼴 배정을 붙여 자리 하나로. 배정할 꼴이 없으면 None(죄명 조가 모두 구법·현행에 없음)."""
    p = ctx.params
    view = J.JudgmentView.of(row)
    sk = SK.virtualize(sk, view.text, inp.tables, p.seed)
    forms = SK.assign(
        sk,
        p.seed,
        enabled=p.forms,
        qmin=p.questions_per_case.min,
        qmax=p.questions_per_case.max,
        rmin=p.record_evidence_min.min,
        rof=p.record_evidence_min.of,
    )
    if not forms:
        return None
    import dataclasses  # noqa: PLC0415

    sk = dataclasses.replace(sk, forms=forms)
    limits = {
        "longest_option_max": p.longest_option_max,
        "rmin": p.record_evidence_min.min,
        "rof": p.record_evidence_min.of,
    }
    return T.make_unit(view, sk, inp.statute, inp.held_items, limits)


__all__ = ["Plan", "PlanInputs", "load_inputs", "plan_units", "skeleton_of", "wanted_laws"]
