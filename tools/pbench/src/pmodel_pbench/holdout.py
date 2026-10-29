# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
"""`holdout` — 평가 후보를 tier easy·main 두 묶음으로 나누고 정답 위치를 균형 배치, 차단목록 v0(docs/tools/pbench.md §4).

pbench 는 문항을 짓지 않는다(규칙 파생은 derive 하나 — 같은 규칙이 두 곳이 되지 않게). 묶고·나누고·표시하고·차단목록만 만든다.
"""

from __future__ import annotations

import hashlib
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from . import _frame as F
from . import norm as N
from . import typechecks as T

SUITE_RULES_VERSION = 1
PURPOSE = "wiring"
EXTERNAL_TASK_PREFIX = "external:"


def tier_of(group_id: str, seed: int, easy_share: float, tiers: list[str]) -> str:
    if tiers == ["main"]:
        return "main"
    if tiers == ["easy"]:
        return "easy"
    b = hashlib.sha256(f"tier:{seed}:{group_id}".encode()).digest()[0]
    return "easy" if b < 256 * easy_share else "main"


def place(item: dict[str, Any], target: int) -> dict[str, Any]:
    """정답 보기를 target 자리로 옮기고 나머지 보기는 상대 순서를 지킨다(key 는 그대로)."""
    opts = list(item["prompt"]["options"])
    ans = opts.pop(item["answer"]["choice_index"])
    opts.insert(target, ans)
    return {
        **item,
        "prompt": {**item["prompt"], "options": opts},
        "answer": {**item["answer"], "choice_index": target},
    }


def exposure_for(
    item: dict[str, Any],
    items_reg: dict[tuple[str, str], dict[str, Any]],
    docs_reg: dict[str, dict[str, Any]],
) -> dict[str, str]:
    u = items_reg.get((item.get("source_doc_id"), item.get("unit_key"))) or docs_reg.get(
        item.get("source_doc_id")
    )
    pol = (u or {}).get("train_policy")
    return {
        "question": "blocked",
        "source_text": "held_out" if pol == "exclude_doc" else "in_training",
    }


def external_item(r: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """qa_jsonl 레코드 → 문항(또는 None, 제외 사유). §4.1: kind = choice · exclude_reason = null · origin_method = human 만."""
    if r.get("kind") != "choice":
        return None, "external_not_choice"
    meta = r.get("metadata") or {}
    if meta.get("origin_method") != "human":
        return None, "external_not_human"
    if (r.get("triage") or {}).get("exclude_reason") is not None:
        return None, "external_excluded"
    opts = [{"text": o["text"], "key": o["src_pos"]} for o in (r["prompt"].get("options") or [])]
    ans = r.get("answer") or {}
    ci = ans.get("choice_index")
    q = r["prompt"].get("question") or ""
    texts = [o["text"] for o in opts]
    if (
        not isinstance(ci, int)
        or not 0 <= ci < len(opts)
        or texts[ci] != ans.get("text")
        or len(set(texts)) != len(texts)
        or T.ws_norm(ans.get("text") or "") in T.ws_norm(q)
        or len(opts) < 2
    ):
        return None, "external_excluded"
    item = {
        "id": r["id"],
        "task": EXTERNAL_TASK_PREFIX + str(meta.get("subset") or r.get("source")),
        "item_origin": "human",
        "record_source": "human",
        "reviewed_by": None,
        "source": r.get("source"),
        "source_doc_id": None,
        "unit_key": None,
        "group_id": r.get("group_id") or ("group:" + r["id"]),
        "prompt": {"question": q, "options": opts},
        "answer": {"choice_index": ci, "text": ans.get("text")},
        "scoring": "choice",
        "exposure": {"question": "unknown", "source_text": "external"},
    }
    return item, None


@dataclass
class Built:
    suites: dict[str, list[dict[str, Any]]]
    suite_json: dict[str, dict[str, Any]]
    ids: list[dict[str, Any]]
    derived: list[dict[str, Any]]
    measures: dict[str, Any]
    ledger: dict[str, Any]
    sample: dict[str, Any] | None
    fixed_at: float | None = None
    fixed_rss_mb: float | None = None


def build(
    cands: list[tuple[str, list[dict[str, Any]]]],
    externals: list[tuple[str, list[dict[str, Any]]]],
    units: list[dict[str, Any]],
    params: Any,
    *,
    inputs_are_sample: bool,
    inputs_meta: list[dict[str, str]],
) -> Built:
    items_reg = {(u["doc_id"], u["item_key"]): u for u in units if u["kind"] == "item"}
    docs_reg = {u["doc_id"]: u for u in units if u["kind"] == "doc"}
    by_input: dict[str, dict[str, Any]] = {}
    pool: list[dict[str, Any]] = []
    for role, rows in cands:
        by_input[role] = {"in": len(rows), "out": 0, "dropped": {}}
        for r in rows:
            row = {k: r[k] for k in T.CAND_KEYS}
            title = r.get("title")
            if isinstance(title, str) and title.strip():
                row["title"] = title
            pool.append(
                {
                    **row,
                    "reviewed_by": None,
                    "exposure": exposure_for(r, items_reg, docs_reg),
                    "_role": role,
                }
            )
    for role, rows in externals:
        drop: Counter[str] = Counter()
        for r in rows:
            it, why = external_item(r)
            if it is None:
                drop[str(why)] += 1
            else:
                pool.append({**it, "_role": role})
        by_input[role] = {"in": len(rows), "out": 0, "dropped": dict(drop)}
    sample = None
    if params.limit is not None and not inputs_are_sample:
        groups_by_task: dict[str, set[str]] = defaultdict(set)
        for it in pool:
            groups_by_task[it["task"]].add(it["group_id"])
        keep: set[tuple[str, str]] = set()
        for task, gs in groups_by_task.items():
            keep |= {
                (task, g)
                for g in sorted(
                    gs, key=lambda g: hashlib.sha256(f"sample:{g}".encode()).hexdigest()
                )[: params.limit]
            }
        groups_in = sum(len(gs) for gs in groups_by_task.values())
        pool = [it for it in pool if (it["task"], it["group_id"]) in keep]
        for it_role in by_input.values():
            it_role["in"] = 0
        for it in pool:
            by_input[it["_role"]]["in"] += 1
        for role, _rows in externals:
            by_input[role]["dropped"] = {}
        sample = {"limit": params.limit, "units_in": groups_in, "units_taken": len(keep)}
    elif params.limit is not None:
        n_groups = len({(it["task"], it["group_id"]) for it in pool})
        sample = {"limit": params.limit, "units_in": n_groups, "units_taken": n_groups}
    tiers = [t for t in ("easy", "main") if t in params.tiers]
    split: dict[str, list[dict[str, Any]]] = {"easy": [], "main": []}
    for it in sorted(pool, key=lambda x: x["id"]):
        t = (
            "main"
            if it["task"].startswith(EXTERNAL_TASK_PREFIX)
            else tier_of(it["group_id"], params.seed, params.easy_share, tiers)
        )
        split[t].append(it)
    suites: dict[str, list[dict[str, Any]]] = {}
    suite_json: dict[str, dict[str, Any]] = {}
    suite_measure: dict[str, Any] = {}
    for t in ("easy", "main"):
        by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for it in split[t]:
            by_task[it["task"]].append(it)
        rows = []
        tasks_meta = {}
        for task in sorted(by_task):
            its = by_task[task]
            k = max(len(x["prompt"]["options"]) for x in its)
            placed = (
                its
                if task.startswith(EXTERNAL_TASK_PREFIX)
                else [place(x, i % len(x["prompt"]["options"])) for i, x in enumerate(its)]
            )
            counts = [0] * k
            for x in placed:
                counts[x["answer"]["choice_index"]] += 1
            tasks_meta[task] = {"n": len(placed), "scoring": "choice", "position_counts": counts}
            rows += placed
        for x in rows:
            by_input[x["_role"]]["out"] += 1
        rows = [
            {k: v for k, v in x.items() if k != "_role"}
            for x in sorted(rows, key=lambda x: x["id"])
        ]
        suites[t] = rows
        suite_json[t] = {
            "tier": t,
            "suite_rules_version": SUITE_RULES_VERSION,
            "seed": params.seed,
            "purpose": PURPOSE,
            "tasks": tasks_meta,
            "inputs": inputs_meta,
        }
        suite_measure[t] = {
            task: {"n": m["n"], "position_counts": m["position_counts"]}
            for task, m in tasks_meta.items()
        }
    ids = sorted(
        (
            {
                "unit_id": u["unit_id"],
                "doc_id": u["doc_id"],
                "item_key": u["item_key"],
                "train_policy": u["train_policy"],
            }
            for u in units
        ),
        key=lambda x: x["unit_id"],
    )
    derived, collisions, without_title = derived_layer(suites["easy"] + suites["main"])
    total_drop: Counter[str] = Counter()
    for v in by_input.values():
        total_drop.update(v["dropped"])
    names = ("external_not_choice", "external_not_human", "external_excluded", "duplicate_id")
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total_drop.get(n, 0)) for n in names},
        "by_input": by_input,
    }
    measures = {
        "pbench.suite": suite_measure,
        "pbench.blocklist": {
            "ids": len(ids),
            "derived": len(derived),
            "key_collisions": collisions,
            "by_kind": {
                k: sum(1 for r in derived if r["kind"] == k)
                for k in ("question", "question_answer", "title_answer")
            },
            "without_title": without_title,
        },
    }
    return Built(suites, suite_json, ids, derived, measures, ledger, sample)


def derived_layer(
    items: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int, dict[str, int]]:
    """파생 층 — 문항마다 question·question_answer, 제목이 있으면 title_answer. 같은 열쇠는 한 줄, 겹친 수를 셈."""
    seen: dict[str, dict[str, Any]] = {}
    collisions = 0
    without: Counter[str] = Counter()
    for it in sorted(items, key=lambda x: x["id"]):
        q, a = it["prompt"]["question"], it["answer"]["text"]
        pairs = [
            ("question", N.key_question(q)),
            ("question_answer", N.key_question_answer(q, a)),
        ]
        title = it.get("title")
        if isinstance(title, str) and title.strip():
            pairs.append(("title_answer", N.key_title_answer(title, a)))
        else:
            without[str(it.get("task") or "")] += 1
        for kind, key in pairs:
            if key in seen:
                collisions += 1
                continue
            seen[key] = {"key": key, "kind": kind, "item_id": it["id"]}
    return sorted(seen.values(), key=lambda x: x["key"]), collisions, dict(without)


def stamp() -> tuple[float, float]:
    """지금 시각과 프로세스 최대 메모리. 고정 몫을 재는 자리."""
    return time.monotonic(), F.peak_rss_mb()
