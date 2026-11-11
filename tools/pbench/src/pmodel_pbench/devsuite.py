# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·T·U·H)
"""`holdout_dev` — 기준점용 개발 묶음(docs/tools/pbench.md §19): 외부 다지선다 문항을 과목(원천 필드)별 task 로 세분하고,
예시 풀을 따로 떼고, 기출은 봉인 후보(gate)를 먼저 정해 **산출에 싣지 않고** id 목록·sha256 만 남긴다.

`holdout` 과 다른 명령인 까닭: spine 은 레시피 run 의 `outputs` 키 집합이 그 run 에서 생기는 역할 집합과 같아야 한다(R1) —
suite_easy 를 안 내고 suite_pool 을 내는 run 은 명령으로만 가를 수 있다. 기존 `holdout` 은 이 파일을 거치지 않는다(바이트 불변).

묶음(같은 쪽에 가야 하는 문항) = 같은 원천 안 같은 `group_id`(ingest 가 지음) ∪ 같은 원천 안 줄기 + 정렬한 보기 열쇠(§16.3 r2)의 연결 성분.
성분 id = `group:<성분 안 문항 id 의 최솟값>`(§3.3 규칙). 해시 순서는 모두 이 성분 id 로 정한다 — 순서·일꾼 수와 무관하게 같은 입력이면 같은 배정.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from typing import Any

from . import _frame as F
from . import holdout as H
from . import qaunits as Q
from . import units as U

DEV_RULES_VERSION = 1
DEV_PURPOSE = "dev"  # suite.json purpose — 기준점·후보 선별용 개발 묶음(최종 보고·봉인 평가가 아님)
#: 회차 이름(metadata.subset 은 파일 경로에서 확장자를 뗀 것 — 「경찰공채-22-1/…」·「경찰승진-23/…」)의 연도 — 제목·본문 휴리스틱을 쓰지 않는다(§19.4 ③)
_YEAR = re.compile(r"(?:^|/)경찰(?:공채|승진)-(\d{2})(?:-\d+)?(?=/|$)")
LEDGER_DROPS = (
    "external_not_choice",
    "external_not_human",
    "external_excluded",
    "duplicate_id",
    "gate_withheld",
)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def field_value(rec: dict[str, Any], task_by: str) -> str | None:
    """원천이 적어 둔 필드 값(metadata.src.<task_by>) — 비지 않은 문자열(정수는 10진 글자). 비었거나 없으면 None(조용히 묶지 않음)."""
    v = ((rec.get("metadata") or {}).get("src") or {}).get(task_by)
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return str(v)
    return v if isinstance(v, str) and v.strip() else None


def exam_year(rec: dict[str, Any]) -> int | None:
    """시행 연도(4자리) — metadata.subset 의 회차 이름에서. 읽지 못하면 None."""
    sub = (rec.get("metadata") or {}).get("subset")
    m = _YEAR.search(sub) if isinstance(sub, str) else None
    return 2000 + int(m.group(1)) if m else None


def record_problems(rec: dict[str, Any], p: Any) -> list[str]:
    """params.dev_fields — 한 기록의 task_by 필드(그리고 exam_split 이면 시행 연도)를 읽을 수 있나."""
    out = []
    if field_value(rec, p.external_dev.task_by) is None:
        out.append(
            f"{rec.get('id')}: metadata.src.{p.external_dev.task_by} 가 없거나 비어 있음(조용히 기타로 묶지 않음)"
        )
    if p.exam_split is not None and exam_year(rec) is None:
        out.append(
            f"{rec.get('id')}: metadata.subset {(rec.get('metadata') or {}).get('subset')!r} 에서 시행 연도(경찰공채-YY-N·경찰승진-YY)를 읽지 못함"
        )
    return out


def load_items(
    externals: list[tuple[str, list[dict[str, Any]]]], p: Any
) -> tuple[list[dict[str, Any]], dict[str, Counter[str]], dict[str, int]]:
    """외부 기록 → 개발 문항(과제 = external:<원천>:<필드 값>, 비공개 메타 `_qkey`·`_year`·`_ctx` 를 더함) + 입력별 제외 셈 + 입력별 기록 수."""
    items: list[dict[str, Any]] = []
    drops: dict[str, Counter[str]] = {}
    n_in: dict[str, int] = {}
    for role, rows in externals:
        drops[role] = Counter()
        n_in[role] = len(rows)
        for r in rows:
            it, why = H.external_item(r)
            if it is None:
                drops[role][str(why)] += 1
                continue
            bad = record_problems(r, p)
            if bad:
                raise F.Fail("input_invalid", "; ".join(bad), "params.dev_fields")
            val = field_value(r, p.external_dev.task_by)
            it["task"] = f"{H.EXTERNAL_TASK_PREFIX}{r.get('source')}:{val}"
            it["_qkey"] = Q.question_key(r)
            it["_year"] = exam_year(r)
            it["_ctx"] = (r.get("prompt") or {}).get("context_mode") not in (None, "none")
            it["_role"] = role
            items.append(it)
    return items, drops, n_in


def components(items: list[dict[str, Any]]) -> dict[str, str]:
    """문항 id → 묶음(성분) id. 같은 원천 안 같은 group_id ∪ 같은 원천 안 같은 줄기+보기 열쇠."""
    its = sorted(items, key=lambda x: x["id"])
    uf = U.UF(len(its))
    seen: dict[tuple[str, str, str], int] = {}
    for i, it in enumerate(its):
        keys = [("g", str(it["source"]), it["group_id"])]
        if it["_qkey"] is not None:
            keys.append(("q", str(it["source"]), it["_qkey"]))
        for k in keys:
            if k in seen:
                uf.union(seen[k], i)
            else:
                seen[k] = i
    members: dict[int, list[int]] = defaultdict(list)
    for i in range(len(its)):
        members[uf.find(i)].append(i)
    out: dict[str, str] = {}
    for ms in members.values():
        cid = "group:" + min(its[i]["id"] for i in ms)
        for i in ms:
            out[its[i]["id"]] = cid
    return out


def apportion(counts: dict[int, int], total: int) -> dict[int, int]:
    """최대 잔여법 — total 을 counts 에 비례해 정수로(합 = total, 몫 ≤ counts). 잔여가 같으면 작은 연도 먼저."""
    n = sum(counts.values())
    if n == 0:
        return dict.fromkeys(counts, 0)
    base = {y: total * c // n for y, c in counts.items()}
    rem = total - sum(base.values())
    for y in sorted(counts, key=lambda y: (-(total * counts[y] % n), y))[:rem]:
        base[y] += 1
    return base


def assign_exam(
    items: list[dict[str, Any]], comp: dict[str, str], gate: int, tune: int, seed: int
) -> dict[str, Any]:
    """§19.4 ④⑤⑥ — 연도별 gate 몫(비례·최대 잔여법) → 연도 안 해시 순 → 몫에 닿을 때까지 묶음째 담음(마지막 묶음이 넘어도 담음),
    gate 밖 묶음을 한 줄 해시 순에 놓고 tune 에 닿을 때까지, 나머지는 풀. 문항 글은 다루지 않는다(id·수만)."""
    by_comp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        by_comp[comp[it["id"]]].append(it)
    year_of = {c: min(x["_year"] for x in its) for c, its in by_comp.items()}
    n_year: Counter[int] = Counter()
    for c, its in by_comp.items():
        n_year[year_of[c]] += len(its)
    total = sum(n_year.values())
    want = min(gate, total)
    quota = apportion(dict(n_year), want)

    def order(cs: list[str]) -> list[str]:
        return sorted(cs, key=lambda c: (sha(f"exam-split:{seed}:{c}"), c))

    gate_c: set[str] = set()
    got_year: dict[int, int] = {}
    for y in sorted(n_year):
        got = 0
        for c in order([c for c in by_comp if year_of[c] == y]):
            if got >= quota[y]:
                break
            gate_c.add(c)
            got += len(by_comp[c])
        got_year[y] = got
    tune_c: set[str] = set()
    got = 0
    for c in order([c for c in by_comp if c not in gate_c]):
        if got >= tune:
            break
        tune_c.add(c)
        got += len(by_comp[c])
    side = {c: ("gate" if c in gate_c else "main" if c in tune_c else "pool") for c in by_comp}
    gate_ids = sorted(it["id"] for c in gate_c for it in by_comp[c])
    return {
        "side": side,
        "year_of": year_of,
        "quota": quota,
        "got_year": got_year,
        "n_year": dict(n_year),
        "total": total,
        "gate_ids": gate_ids,
        "gate_by_task": dict(Counter(it["task"] for c in gate_c for it in by_comp[c])),
        "tune_items": sum(len(by_comp[c]) for c in tune_c),
        "pool_items": sum(len(by_comp[c]) for c, s_ in side.items() if s_ == "pool"),
        "components": len(by_comp),
    }


def pick_pool(
    items: list[dict[str, Any]], comp: dict[str, str], n: int, seed: int
) -> tuple[set[str], dict[str, dict[str, int]]]:
    """§19.3 — 과제마다 묶음을 sha256("pool:<seed>:<과제>:<묶음 id>") 오름차순으로 놓고 앞 min(n, ⌊묶음 수 ÷ 2⌋) 개를 풀로.
    묶음이 여러 과제에 걸치면 한 과제에서라도 뽑힌 묶음은 문항 전부가 풀(같은 질문이 갈라지지 않게) — 과제별 선택은 서로 독립이라 순서와 무관하다."""
    by_task: dict[str, set[str]] = defaultdict(set)
    for it in items:
        by_task[it["task"]].add(comp[it["id"]])
    pool_c: set[str] = set()
    report: dict[str, dict[str, int]] = {}
    for task in sorted(by_task):
        cs = sorted(by_task[task], key=lambda c: (sha(f"pool:{seed}:{task}:{c}"), c))
        cap = min(n, len(cs) // 2)
        pool_c |= set(cs[:cap])
        report[task] = {"groups": len(cs), "pool_groups": cap}
    return pool_c, report


def ids_sha256(ids: list[str]) -> str:
    """gate 문항 id 목록의 sha256 — 정렬한 id 를 개행으로 이은 글(끝 개행 없음)의 UTF-8."""
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def take_sample(
    items: list[dict[str, Any]], limit: int, inputs_are_sample: bool
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """공통 §A3 — 입력이 표본이면 전부, 아니면 과제마다 묶음(ingest group_id)을 sha256("sample:<group_id>") 순 앞 limit 개."""
    if inputs_are_sample:
        n_groups = len({(it["task"], it["group_id"]) for it in items})
        return items, {"limit": limit, "units_in": n_groups, "units_taken": n_groups}
    groups_by_task: dict[str, set[str]] = defaultdict(set)
    for it in items:
        groups_by_task[it["task"]].add(it["group_id"])
    keep: set[tuple[str, str]] = set()
    for task, gs in groups_by_task.items():
        keep |= {(task, g) for g in sorted(gs, key=lambda g: sha(f"sample:{g}"))[:limit]}
    groups_in = sum(len(gs) for gs in groups_by_task.values())
    taken = [it for it in items if (it["task"], it["group_id"]) in keep]
    return taken, {"limit": limit, "units_in": groups_in, "units_taken": len(keep)}


def build(
    externals: list[tuple[str, list[dict[str, Any]]]],
    units: list[dict[str, Any]],
    params: Any,
    *,
    inputs_are_sample: bool,
    inputs_meta: list[dict[str, str]],
) -> H.Built:
    items, drops, n_in = load_items(externals, params)
    by_input: dict[str, dict[str, Any]] = {
        role: {"in": n_in[role], "out": 0, "dropped": dict(drops[role])} for role, _ in externals
    }
    sample = None
    if params.limit is not None:
        items, sample = take_sample(items, params.limit, inputs_are_sample)
        if not inputs_are_sample:
            for v in by_input.values():
                v["in"], v["dropped"] = 0, {}
            for it in items:
                by_input[it["_role"]]["in"] += 1
    comp = components(items)
    exam = (
        assign_exam(items, comp, params.exam_split.gate, params.exam_split.tune, params.seed)
        if params.exam_split is not None
        else None
    )
    pool_c: set[str] = set()
    pool_report: dict[str, dict[str, int]] | None = None
    if params.external_dev.pool_per_task is not None:
        pool_c, pool_report = pick_pool(items, comp, params.external_dev.pool_per_task, params.seed)

    def side(it: dict[str, Any]) -> str:
        c = comp[it["id"]]
        if exam is not None:
            return str(exam["side"][c])
        return "pool" if c in pool_c else "main"

    kept = [it for it in items if side(it) != "gate"]
    withheld = len(items) - len(kept)
    for it in items:
        if side(it) == "gate":
            by_input[it["_role"]]["dropped"]["gate_withheld"] = (
                by_input[it["_role"]]["dropped"].get("gate_withheld", 0) + 1
            )
    suites: dict[str, list[dict[str, Any]]] = {"main": [], "pool": []}
    for it in sorted(kept, key=lambda x: x["id"]):
        suites["pool" if side(it) == "pool" else "main"].append(it)
    suite_json: dict[str, dict[str, Any]] = {}
    suite_measure: dict[str, Any] = {}
    tasks_n: dict[str, dict[str, int]] = {it["task"]: {"suite": 0, "pool": 0} for it in items}
    for t in ("main", "pool"):
        by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for it in suites[t]:
            by_task[it["task"]].append(it)
        tasks_meta = {}
        for task in sorted(by_task):
            its = by_task[task]
            k = max(len(x["prompt"]["options"]) for x in its)
            counts = [0] * k
            for x in its:
                counts[x["answer"]["choice_index"]] += 1
            tasks_meta[task] = {"n": len(its), "scoring": "choice", "position_counts": counts}
            tasks_n[task]["suite" if t == "main" else "pool"] = len(its)
        for x in suites[t]:
            by_input[x["_role"]]["out"] += 1
        suites[t] = [{k: v for k, v in x.items() if not k.startswith("_")} for x in suites[t]]
        suite_json[t] = {
            "tier": "main",
            "suite_rules_version": H.SUITE_RULES_VERSION,
            "seed": params.seed,
            "purpose": DEV_PURPOSE,
            "tasks": tasks_meta,
            "inputs": inputs_meta,
            "dev": {
                "rules_version": DEV_RULES_VERSION,
                "role": "exam" if t == "main" else "pool",
                "task_by": params.external_dev.task_by,
                "gate_ids_sha256": ids_sha256(exam["gate_ids"]) if exam is not None else None,
            },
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
    derived, collisions, without_title = H.derived_layer(suites["main"] + suites["pool"])
    total_drop: Counter[str] = Counter()
    for v in by_input.values():
        total_drop.update(v["dropped"])
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total_drop.get(n, 0)) for n in LEDGER_DROPS},
        "by_input": by_input,
    }
    exam_measure = None
    if exam is not None:
        want = min(params.exam_split.gate, exam["total"])
        exam_measure = {
            "rules_version": DEV_RULES_VERSION,
            "seed": params.seed,
            "gate_requested": params.exam_split.gate,
            "gate_total": len(exam["gate_ids"]),
            "gate_overshoot": len(exam["gate_ids"]) - want,
            "gate_by_year": {
                str(y): {
                    "items": exam["n_year"][y],
                    "quota": exam["quota"][y],
                    "gate": exam["got_year"][y],
                    "overshoot": exam["got_year"][y] - exam["quota"][y],
                }
                for y in sorted(exam["n_year"])
            },
            "gate_by_task": dict(sorted(exam["gate_by_task"].items())),
            "gate_ids": exam["gate_ids"],
            "gate_ids_sha256": ids_sha256(exam["gate_ids"]),
            "tune_requested": params.exam_split.tune,
            "tune": exam["tune_items"],
            "pool": exam["pool_items"],
            "components": exam["components"],
            "dev_dropped_by_merge": None,
        }
    dev = {
        "task_by": params.external_dev.task_by,
        "tasks": {t: dict(v) for t, v in sorted(tasks_n.items())},
        "exam_split": exam_measure,
        "pool_per_task": (
            None
            if pool_report is None
            else {
                "n": params.external_dev.pool_per_task,
                "by_task": dict(sorted(pool_report.items())),
            }
        ),
        "context_items": sum(1 for it in items if it["_ctx"]),
        "gate_withheld": withheld,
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
        "pbench.dev": dev,
    }
    return H.Built(suites, suite_json, ids, derived, measures, ledger, sample)
