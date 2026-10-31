# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F)
"""`ids` 의 qa 입력 — 평가 전용 원천의 문항 기록을 보존 단위(kind record)로(docs/tools/pbench.md §16, 계약 판 3).

단위 = 입력 기록 전부(exclude_reason 이 있는 것도), `unit_id = "record:<기록 id>"`, 사유 final_reserve | eval_source, train_policy = exclude_item.
묶음 = 같은 원천 안 같은 `group_id`(ingest 가 지음) + 원천이 다른 두 기록의 문항 열쇠 일치(§16.3 r1·r2) + 같은 지문 문서(doc_id 키).
case_key·context_hash 는 기록에 해당 없어 적용하지 않고 measure `pbench.qa_units.keys_not_applied` 에 적는다.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from . import _frame as F

REASON_FINAL = "final_reserve"
REASON_EVAL = "eval_source"
#: 기록에 어떻게 적용하는지 판 3 이 정한 묶음 키 — 나머지 요청 키는 keys_not_applied
QA_KEYS = ("doc_id", "question_near_dup")
Q_SEP = "\x1e"
OPT_SEP = "\x1f"


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def squash(s: str) -> str:
    """N(·) — NFC 한 뒤 유니코드 공백을 전부 지움."""
    return "".join(ch for ch in unicodedata.normalize("NFC", s) if not ch.isspace())


@dataclass
class Rec:
    id: str
    source: str
    input_idx: int
    group_id: str
    doc_ref: str | None
    qkey: str | None
    excluded: bool


def question_key(rec: dict[str, Any]) -> str | None:
    """문항 열쇠(§16.3 r2) = sha256(N(질문 또는 지시) + "\\x1e" + "\\x1f".join(정렬한 N(보기 글))). 질문·지시가 빈 기록은 열쇠 없음."""
    p = rec.get("prompt") or {}
    q = p.get("question")
    if not (isinstance(q, str) and q.strip()):
        q = p.get("instruction")
    if not (isinstance(q, str) and q.strip()):
        return None
    opts = sorted(squash(str(o.get("text") or "")) for o in p.get("options") or [])
    return sha(squash(q) + Q_SEP + OPT_SEP.join(opts))


def summarize(rec: dict[str, Any], input_idx: int) -> Rec:
    dr = rec.get("doc_ref") if isinstance(rec.get("doc_ref"), dict) else None
    return Rec(
        str(rec["id"]),
        str(rec["source"]),
        input_idx,
        str(rec.get("group_id") or ""),
        (dr.get("doc_id") if dr and dr.get("resolved") else None),
        question_key(rec),
        bool((rec.get("triage") or {}).get("exclude_reason")),
    )


def read_inputs(inputs: list[F.Input]) -> list[list[Rec]]:
    return [
        [summarize(r, i) for r in F.iter_shards(inp.dir / "records")]
        for i, inp in enumerate(inputs)
    ]


def link(recs: list[Rec], regroup: tuple[str, ...], uf_cls: Any) -> tuple[Any, dict[str, int]]:
    """기록끼리 잇는다. 반환 = (union-find, {r1_edges, cross_source_edges, doc_edges}) — 간선 수 = 성분을 실제로 합친 횟수."""
    uf = uf_cls(len(recs))
    st = {"r1_edges": 0, "cross_source_edges": 0, "doc_edges": 0}
    if "doc_id" in regroup:
        by_doc: dict[tuple[int, str], int] = {}
        for i, r in enumerate(recs):
            if r.doc_ref is not None:
                k = (r.input_idx, r.doc_ref)
                if k in by_doc:
                    st["doc_edges"] += uf.union(by_doc[k], i)
                else:
                    by_doc[k] = i
    if "question_near_dup" in regroup:
        by_g: dict[tuple[str, str], int] = {}
        for i, r in enumerate(recs):
            if r.group_id:
                k = (r.source, r.group_id)
                if k in by_g:
                    st["r1_edges"] += uf.union(by_g[k], i)
                else:
                    by_g[k] = i
        by_q: dict[str, list[int]] = defaultdict(list)
        for i, r in enumerate(recs):
            if r.qkey is not None:
                by_q[r.qkey].append(i)
        for ids in by_q.values():
            if (
                len({recs[i].source for i in ids}) > 1
            ):  # 원천이 다른 기록이 있는 열쇠만 — 같은 원천 안은 r1 의 몫
                for j in ids[1:]:
                    st["cross_source_edges"] += uf.union(ids[0], j)
    return uf, st


def applied_keys(requested: tuple[str, ...]) -> tuple[list[str], list[str]]:
    """(적용한 키, keys_not_applied) — 요청 순서 그대로."""
    return [k for k in requested if k in QA_KEYS], [k for k in requested if k not in QA_KEYS]


def sample_take(
    per_input: list[list[Rec]], limit: int, uf_cls: Any, regroup: tuple[str, ...]
) -> tuple[set[str], int]:
    """공통 §A3 — 입력마다 sha256("sample:"+기록 id) 앞 N + 묶음 바닥(표본에 단위 둘 이상인 묶음이 없으면, 전체 입력에서 이은 둘 이상인 묶음 가운데
    sha256("sample:"+기록 id) 가 가장 작은 기록과 그 묶음 전체를 더함). 반환 = (고른 기록 id 집합, 바닥으로 더한 기록 수)."""
    taken: set[str] = set()
    for recs in per_input:
        taken |= {r.id for r in sorted(recs, key=lambda r: sha("sample:" + r.id))[:limit]}
    allr = [r for recs in per_input for r in recs]
    uf, _ = link(allr, regroup, uf_cls)
    comps: dict[int, list[Rec]] = defaultdict(list)
    for i, r in enumerate(allr):
        comps[uf.find(i)].append(r)
    multi = [c for c in comps.values() if len(c) > 1]
    if not multi or any(len(c) > 1 and all(r.id in taken for r in c) for c in multi):
        # 표본에 단위 둘 이상인 묶음이 이미 통째로 있으면 바닥 없음(성분 일부만 든 경우는 닫기에서 처리하지 않음 — 표본은 묶음 닫기를 보장하지 않음)
        return taken, 0
    pick = min((r for c in multi for r in c), key=lambda r: sha("sample:" + r.id))
    comp = next(c for c in multi if any(r.id == pick.id for r in c))
    before = len(taken)
    taken |= {r.id for r in comp}
    return taken, len(taken) - before


def build_units(
    per_input: list[list[Rec]], params: Any, uf_cls: Any, taken: set[str] | None
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, dict[str, Any]]]:
    """(단위 목록, measure pbench.qa_units, 입력별 장부). taken = 표본으로 고른 기록 id(None 이면 전부)."""
    regroup_all = tuple(params.regroup_keys)
    applied, not_applied = applied_keys(regroup_all)
    mine = [[r for r in recs if taken is None or r.id in taken] for recs in per_input]
    allr = [r for recs in mine for r in recs]
    uf, edges = link(allr, tuple(applied), uf_cls)
    comps: dict[int, list[int]] = defaultdict(list)
    for i in range(len(allr)):
        comps[uf.find(i)].append(i)
    final = set(params.final_heldout_sources)
    units: list[dict[str, Any]] = []
    sizes: list[int] = []
    multi_src = 0
    for members in comps.values():
        gid = "group:" + min(allr[i].id for i in members)
        sizes.append(len(members))
        multi_src += len({allr[i].source for i in members}) > 1
        for i in members:
            r = allr[i]
            units.append(
                {
                    "unit_id": f"record:{r.id}",
                    "kind": "record",
                    "source": r.source,
                    "doc_id": r.id,
                    "item_key": None,
                    "group_id": gid,
                    "reason": REASON_FINAL if r.source in final else REASON_EVAL,
                    "train_policy": "exclude_item",
                }
            )
    by_source: dict[str, dict[str, int]] = {}
    for r in allr:
        d = by_source.setdefault(r.source, {"records": 0, "excluded": 0})
        d["records"] += 1
        d["excluded"] += r.excluded
    meas = {
        "by_source": dict(sorted(by_source.items())),
        "cross_source_edges": edges["cross_source_edges"],
        "multi_source_components": multi_src,
        "largest_component": max(sizes, default=0),
        "keys_not_applied": not_applied,
    }
    ledger = {
        f"qa[{i}]": {
            "in": len(recs),
            "out": len(recs),
            "dropped": {"not_a_unit_kind": 0, "not_selected": 0},
        }
        for i, recs in enumerate(mine)
    }
    return units, meas, ledger
