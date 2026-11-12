# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·H·N·T)
"""`final_gen` — 생성 갈래 봉인 묶음과 문항 단위 차단목록(docs/tools/pbench.md §20.3 ⑩, D2-0446).

받는 것 = `item_origin = generated` · `gen.purpose = bench` · `gen.review.status = passed`(사람 전수 검수 통과) 문항만 — 하나라도 아니면 입력째 거부.
사람 저작 봉인 문항과 가까운 문항은 싣지 않고 센다(S1 = 정규화 글 완전 일치만 — 봉인 묶음을 열지 않고 `near_index` 의 열쇠와 `blocklist_human` 의 열쇠로 대조).
차단목록은 파생 층만(문항마다 question·question_answer·title_answer) — id 층 0줄(원문 단위를 막지 않음).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from . import final as FN
from . import holdout as H
from . import norm as N
from . import typechecks as T

GEN_DROPS = ("near_human_sealed", "sample_not_taken")


def review_problems(rows: list[dict[str, Any]]) -> list[str]:
    """§20.6 inputs.gen_reviewed — 모든 문항이 generated·bench·passed. 문항 글은 담지 않고 id 만."""
    bad: list[str] = []
    for r in rows:
        g = r.get("gen")
        why = None
        if r.get("item_origin") != "generated":
            why = f"item_origin = {r.get('item_origin')!r}(generated 아님)"
        elif not isinstance(g, dict):
            why = "gen 칸이 없음"
        elif g.get("purpose") != "bench":
            why = f"gen.purpose = {g.get('purpose')!r}(bench 아님)"
        elif (g.get("review") or {}).get("status") != "passed":
            why = f"gen.review.status = {(g.get('review') or {}).get('status')!r}(사람 전수 검수 통과 표지 없음)"
        if why:
            bad.append(f"{r.get('id')}: {why}")
    return bad


def derived_keys(it: dict[str, Any]) -> list[str]:
    q, a = it["prompt"]["question"], it["answer"]["text"]
    keys = [N.key_question(q), N.key_question_answer(q, a)]
    t = it.get("title")
    if isinstance(t, str) and t.strip():
        keys.append(N.key_title_answer(t, a))
    return keys


def near_human(it: dict[str, Any], exact_keys: set[str], human_keys: set[str]) -> bool:
    """사람 저작 봉인 문항과 한 성분이 되는가(S1 = 정확 일치 — 줄기+정렬 보기·질문 글 정규화 해시가 near_index 에 있음, 또는 열쇠가 blocklist_human 에 있음)."""
    opts = [o["text"] for o in it["prompt"]["options"]]
    q = it["prompt"]["question"]
    if (
        FN.compare_key(q, opts, exam=True) in exact_keys
        or FN.compare_key(q, opts, exam=False) in exact_keys
    ):
        return True
    return any(k in human_keys for k in derived_keys(it))


@dataclass
class GenBuilt:
    rows: list[dict[str, Any]]
    suite_json: dict[str, Any]
    derived: list[dict[str, Any]]
    blocklist_json: dict[str, Any]
    measures: dict[str, Any]
    ledger: dict[str, Any]
    sample: dict[str, Any] | None
    fixed_at: float | None = None
    fixed_rss_mb: float | None = None


def build(
    *,
    gen: list[tuple[str, list[dict[str, Any]]]],
    units: list[dict[str, Any]],
    near_keys: set[str],
    human_keys: set[str],
    p: Any,
    inputs_meta: list[dict[str, str]],
    inputs_are_sample: bool,
) -> GenBuilt:
    items_reg = {(u["doc_id"], u["item_key"]): u for u in units if u["kind"] == "item"}
    docs_reg = {u["doc_id"]: u for u in units if u["kind"] == "doc"}
    by_input: dict[str, dict[str, Any]] = {}
    pool: list[dict[str, Any]] = []
    for role, rows in gen:
        by_input[role] = {"in": len(rows), "out": 0, "dropped": Counter()}
        for r in rows:
            if near_human(r, near_keys, human_keys):
                by_input[role]["dropped"]["near_human_sealed"] += 1
                continue
            row = {k: r[k] for k in T.CAND_KEYS}
            if isinstance(r.get("title"), str) and r["title"].strip():
                row["title"] = r["title"]
            row["gen"] = r["gen"]
            row["reviewed_by"] = None
            row["exposure"] = H.exposure_for(r, items_reg, docs_reg)
            row["_role"] = role
            pool.append(row)
    # 생성 문항끼리의 묶음 = 입력 group_id ∪ 같은 줄기+정렬 보기 열쇠의 연결 성분(묶음 bootstrap 의 단위)
    uf = FN._UF()
    first: dict[tuple[str, str], str] = {}
    for it in sorted(pool, key=lambda x: x["id"]):
        uf.add(it["id"])
        opts = [o["text"] for o in it["prompt"]["options"]]
        for k in (
            ("g", it["group_id"]),
            ("q", FN.compare_key(it["prompt"]["question"], opts, exam=True)),
        ):
            if k in first:
                uf.union(first[k], it["id"])
            else:
                first[k] = it["id"]
    comps: dict[str, list[str]] = defaultdict(list)
    for it in pool:
        comps[uf.find(it["id"])].append(it["id"])
    comp_of: dict[str, str] = {}
    for ids in comps.values():
        cid = "group:" + min(ids)
        for i in ids:
            comp_of[i] = cid
    for it in pool:
        it["group_id"] = comp_of[it["id"]]
    sample = None
    if p.limit is not None and inputs_are_sample:
        n = len(set(comp_of.values()))
        sample = {"limit": p.limit, "units_in": n, "units_taken": n}
    elif p.limit is not None:
        keep = FN.sample_take(pool, comp_of, p.limit)
        n_in = len(set(comp_of.values()))
        for it in pool:
            if it["id"] not in keep:
                by_input[it["_role"]]["dropped"]["sample_not_taken"] += 1
        pool = [it for it in pool if it["id"] in keep]
        sample = {
            "limit": p.limit,
            "units_in": n_in,
            "units_taken": len({it["group_id"] for it in pool}),
        }
    rows = FN.positions(pool)
    for it in rows:
        by_input[it["_role"]]["out"] += 1
    clean = [FN._clean(it) for it in rows]
    derived, collisions, without_title = H.derived_layer(clean)
    suite_json = FN.suite_header(
        "final_heldout",
        clean,
        p,
        inputs_meta,
        note={"branch": "generated", "gate_ids_sha256": None, "near_dup_applied": False},
    )
    total: Counter[str] = Counter()
    for v in by_input.values():
        total.update(v["dropped"])
        v["dropped"] = dict(v["dropped"])
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total.get(n, 0)) for n in GEN_DROPS},
        "by_input": by_input,
    }
    by_model = Counter(str((x.get("gen") or {}).get("model")) for x in clean)
    by_area = Counter(
        str((x.get("gen") or {}).get("area"))
        for x in clean
        if (x.get("gen") or {}).get("area") is not None
    )
    has_title = any(r["kind"] == "title_answer" for r in derived)
    measures = {
        "pbench.gen": {
            "items": len(clean),
            "dropped": {
                "near_human_sealed": int(total.get("near_human_sealed", 0)),
                "key_collision": collisions,
            },
            "origins": {
                "by_model": dict(sorted(by_model.items())),
                "by_area": dict(sorted(by_area.items())),
            },
        },
        "pbench.blocklist": {
            "ids": 0,
            "derived": len(derived),
            "key_collisions": collisions,
            "by_kind": {
                k: sum(1 for r in derived if r["kind"] == k)
                for k in ("question", "question_answer", "title_answer")
            },
            "without_title": without_title,
            "from_other": None,
            "other_collisions": None,
        },
    }
    blocklist_json = {
        "norm_version": N.NORM_VERSION,
        "key_rule": N.KEY_RULE + (N.TITLE_KEY_RULE if has_title else ""),
        "layers": {"ids": 0, "derived": len(derived)},
        "inputs": inputs_meta,
    }
    return GenBuilt(clean, suite_json, derived, blocklist_json, measures, ledger, sample)
