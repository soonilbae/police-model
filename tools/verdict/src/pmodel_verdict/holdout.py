# SPDX-License-Identifier: Apache-2.0
"""보존 ID 목록(id_registry v0.1)의 판정 쪽 보기 — 문항 글이 없는 id·묶음만 읽는다(docs/tools/verdict.md §4 항목 1·2).

**잠정 규칙(계약 질문 — 보고서 참조)**: id_registry 의 단위 기록에는 과제·tier 칸이 없다. 그래서
- 과제 = 단위의 `source` 가 g1_tasks 의 이름과 같거나 `<과제>_` 로 시작할 때,
- tier = reason 이 final_reserve 이면 final_heldout, 과제에 속하면 gate_once(판정 몫), 그 밖은 other(조정 등 — 개수만).
pbench 가 v0.1 에 과제·tier 칸을 더하면 이 모듈만 바꾸면 된다(분석 코드 고정 대상 아님).

**잠정 규칙의 안전망(D2-0398 감사 V1)**: 접두로 가른 판정 몫의 개수(와 최종 보존 몫 개수 — D2-0407)가 config `holdout.polqa_split` 의 정해진 분할 수와 다르면 거부한다
(`split_count_problems`) — 기출 원천 단위가 분할 없이 통째로 들어와도(eval 원천 사유) 접두 규칙은 전부 판정 몫으로 세기 때문에, 개수 대조가 없으면 조용히 틀린다.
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
#: config `holdout.polqa_split` 이 분할 수를 정하는 과제(기출). g1_tasks 의 이름과 같다.
POLQA_TASK = "polqa"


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
    """{"gate_once": {task: {group_id: [unit_id…]}}, "final_heldout": [id…], "final_by_task": {task: n}, "other": n}.

    `final_by_task` 는 최종 보존 몫 중 과제(접두 규칙)에 속한 개수 — 개수 대조(`split_count_problems`)에만 쓰고 prereg 에는 들어가지 않는다."""
    gate: dict[str, dict[str, list[str]]] = {t: {} for t in sorted(tasks)}
    final: list[str] = []
    final_by_task: dict[str, int] = {t: 0 for t in sorted(tasks)}
    other = 0
    for u in units:
        uid, gid = str(u["unit_id"]), str(u["group_id"])
        if u.get("reason") == "final_reserve":
            final.append(uid)
            ft = task_of(u, tasks)
            if ft is not None:
                final_by_task[ft] += 1
            continue
        t = task_of(u, tasks)
        if t is None:
            other += 1
            continue
        gate[t].setdefault(gid, []).append(uid)
    for t in gate:
        for gid in gate[t]:
            gate[t][gid].sort()
    return {
        "gate_once": gate,
        "final_heldout": sorted(final),
        "final_by_task": final_by_task,
        "other": other,
    }


def split_count_problems(
    view: dict[str, Any],
    tasks: Sequence[str],
    split_gate: int,
    split_reserve: int | None = None,
) -> list[str]:
    """기출 과제의 판정 몫 개수가 정해진 분할 수(`holdout.polqa_split.gate`)와, 최종 보존 몫(reason = final_reserve) 개수가
    `holdout.polqa_split.reserve` 와 같은가 — 다르면 문구 목록(없으면 빈 목록). `split_reserve` 를 주지 않으면 판정 몫만 대조한다(옛 호출).

    기출 과제가 판정 과제(g1_tasks)에 없으면 이 분할 수가 판정에 쓰이지 않으므로 대조할 것이 없다(빈 목록).
    """
    if POLQA_TASK not in tasks:
        return []
    out: list[str] = []
    got = sum(len(ids) for ids in view["gate_once"].get(POLQA_TASK, {}).values())
    if got != split_gate:
        out.append(
            f"보존 ID 목록에서 과제 {POLQA_TASK} 의 판정 몫이 {got}개인데 config holdout.polqa_split.gate 는 {split_gate}개입니다 — "
            "단위의 source 이름 접두로 판정 몫을 가르는 잠정 규칙이 정해진 분할과 다르게 가른 것입니다(기출 원천이 분할 없이 통째로 들어오면 전부 판정 몫으로 셈). "
            "보존 ID 목록이 과제·구분 칸을 갖춰 정해진 수대로 나뉠 때까지는 판정 몫을 믿을 수 없어 쓰지 않습니다"
        )
    if split_reserve is not None:
        got_r = int(view.get("final_by_task", {}).get(POLQA_TASK, 0))
        if got_r != split_reserve:
            out.append(
                f"보존 ID 목록에서 과제 {POLQA_TASK} 의 최종 보존 몫(reason = final_reserve)이 {got_r}개인데 config holdout.polqa_split.reserve 는 {split_reserve}개입니다 — "
                "기출 최종 보존 목록이 정해진 수와 다르면(예: 2026 시행분 일부 누락·중복) 봉인한 문항 집합이 계획과 달라집니다. "
                "보존 ID 목록을 정해진 수대로 다시 만들 때까지 사전 등록·판정을 시작하지 않습니다"
            )
    return out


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
