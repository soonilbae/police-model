# SPDX-License-Identifier: Apache-2.0
"""보존 ID 목록(id_registry v0.1)의 판정 쪽 보기 — 문항 글이 없는 id·묶음만 읽는다(docs/tools/verdict.md §4 항목 1·2).

**잠정 규칙(계약 질문 — 보고서 참조)**: id_registry 의 단위 기록에는 과제·tier 칸이 없다. 그래서
- 과제 = 단위의 `source` 가 g1_tasks 의 이름과 같거나 `<과제>_` 로 시작할 때,
- tier = reason 이 final_reserve 이면 final_heldout, 과제에 속하면 gate_once(판정 몫), 그 밖은 other(조정 등 — 개수만).
pbench 가 v0.1 에 과제·tier 칸을 더하면 이 모듈만 바꾸면 된다(분석 코드 고정 대상 아님).
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .runtime import Fail

ACCEPT_VERSIONS = ("v0.1", "v1")


def read_registry(art: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(registry.json, 단위 기록들). zstandard 가 없으면 Fail(engine_missing)."""
    try:
        reg = json.loads((art / "registry.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Fail("input_invalid", f"보존 ID 목록의 registry.json 을 읽지 못함 — {e}") from e
    try:
        import zstandard  # noqa: PLC0415 — 없으면 오류 이름으로 바꾸려고 함수 안에서
    except ImportError as e:
        raise Fail(
            "engine_missing",
            "zstandard 를 불러오지 못합니다 — 보존 ID 목록 샤드(.jsonl.zst)를 읽을 수 없습니다",
        ) from e
    units: list[dict[str, Any]] = []
    shards = sorted((art / "units").glob("shard_*.jsonl.zst")) if (art / "units").is_dir() else []
    for p in shards:
        with open(p, "rb") as f:
            for line in io.TextIOWrapper(
                zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"
            ):
                if line.strip():
                    units.append(json.loads(line))
    return reg, units


def task_of(unit: dict[str, Any], tasks: Sequence[str]) -> str | None:
    src = str(unit.get("source") or "")
    for t in sorted(tasks, key=lambda x: (-len(x), x)):
        if src == t or src.startswith(t + "_"):
            return t
    return None


def build_view(units: Sequence[dict[str, Any]], tasks: Sequence[str]) -> dict[str, Any]:
    """{"gate_once": {task: {group_id: [unit_id…]}}, "final_heldout": [id…], "other": n}."""
    gate: dict[str, dict[str, list[str]]] = {t: {} for t in sorted(tasks)}
    final: list[str] = []
    other = 0
    for u in units:
        uid, gid = str(u["unit_id"]), str(u["group_id"])
        if u.get("reason") == "final_reserve":
            final.append(uid)
            continue
        t = task_of(u, tasks)
        if t is None:
            other += 1
            continue
        gate[t].setdefault(gid, []).append(uid)
    for t in gate:
        for gid in gate[t]:
            gate[t][gid].sort()
    return {"gate_once": gate, "final_heldout": sorted(final), "other": other}


def group_sizes(view: dict[str, Any]) -> dict[str, list[int]]:
    """과제 → 묶음 크기 목록(묶음 id 정렬 순서)."""
    return {t: [len(v) for _, v in sorted(g.items())] for t, g in sorted(view["gate_once"].items())}


def id_lists(view: dict[str, Any]) -> dict[str, Any]:
    """prereg 에 박는 id 목록(문항 글 없음)과 sha256 — 이 목록이 판정 시점 점수의 id 집합과 대조된다."""
    gate_ids = {
        t: sorted(i for ids in g.values() for i in ids)
        for t, g in sorted(view["gate_once"].items())
    }
    gate_groups = {
        t: {gid: ids for gid, ids in sorted(g.items())}
        for t, g in sorted(view["gate_once"].items())
    }
    return {
        "gate_once": {
            "ids_by_task": gate_ids,
            "groups_by_task": gate_groups,
            "sha256": sha256_ids([i for t in sorted(gate_ids) for i in gate_ids[t]]),
            "items_by_task": {t: len(v) for t, v in gate_ids.items()},
            "groups_count_by_task": {t: len(g) for t, g in gate_groups.items()},
        },
        "final_heldout": {
            "ids": view["final_heldout"],
            "sha256": sha256_ids(view["final_heldout"]),
            "items": len(view["final_heldout"]),
        },
        "other": {"items": view["other"], "note": "조정(tune) 등 — 판정에 쓰지 않음, 개수만"},
    }


def sha256_ids(ids: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()
