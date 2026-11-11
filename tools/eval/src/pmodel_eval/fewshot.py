# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(S)
"""few-shot 예시 고르기 — 규칙 `fs-1`(docs/tools/eval.md §16.3·§16.4). 순수 파이썬(난수 상태 없음 — 같은 입력이면 같은 프롬프트).

- 과제(task)마다 예시 덩어리(prefix) 하나 — 그 과제의 모든 시험 문항·모든 순환이 같은 prefix 를 본다.
- 후보 = 예시 묶음에서 같은 task 이고 **정규화 질문**(NFC → 유니코드 공백 전부 지움)이 시험 묶음의 같은 task 의 어느 질문과도
  같지 않은 문항(빼는 수는 센다 — measure `eval.fewshot.overlap.questions_excluded`), 묶음(group_id)마다 문항 id 가 가장 작은 것 하나.
- 고르기 = 묶음을 sha256("fewshot-1:<seed>:<task>:<group_id>") 16진 오름차순으로 놓고 앞 k. 묶음 수 < k 이면 PoolTooSmall(완화 없음).
- 순서 = sha256("fewshot-1-order:<seed>:<task>:<item_id>") 오름차순.
- 예시 보기 자리(main 꼴): j 번째(0부터) 예시의 정답 자리를 (j + seed) mod K 로 옮김 — 보기 순환 `rotate` 에 r = (목표 − c) mod K.
- 블록 꼴 = 시험 문항 렌더와 같은 함수(main = render-1 + " " + 정답 글자, easy = render-2 + " " + 정답 문장), 블록마다 뒤에 `\\n\\n`.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import scoring as S

FORM = "fs-1"
SEP = "\n\n"


class PoolTooSmall(Exception):  # noqa: N818 — 계약 오류 이름 fewshot_pool_too_small 의 내부 신호
    """과제의 (질문 일치를 뺀) 서로 다른 묶음이 k 개 미만 — 조용히 줄이거나 다른 과제에서 채우지 않는다."""

    def __init__(self, short: Mapping[str, tuple[int, int]], k: int) -> None:
        self.short = dict(short)
        self.k = k
        parts = [
            f"{t}: 묶음 {after}개(질문 일치로 뺀 뒤 — 빼기 전 {before}개)"
            for t, (after, before) in sorted(self.short.items())
        ]
        super().__init__(f"예시 묶음이 k = {k} 보다 작은 과제 — " + "; ".join(parts))


def normalize_question(text: str) -> str:
    """NFC → 유니코드 공백 전부 지움(pbench.md §16.3 r2 의 N)."""
    return "".join(unicodedata.normalize("NFC", text).split())


def group_of(item: Mapping[str, Any]) -> str:
    g = item.get("group_id")
    return str(item["id"] if g is None else g)


def overlap_counts(
    suite_items: Iterable[Mapping[str, Any]], shots_items: Iterable[Mapping[str, Any]]
) -> tuple[int, int]:
    """(문항 id 겹침 수, group_id 겹침 수) — 전체 묶음 사이. 수만 돌려줌."""
    s_items, p_items = list(suite_items), list(shots_items)
    ids = {it["id"] for it in s_items} & {it["id"] for it in p_items}
    gs = {group_of(it) for it in s_items} & {group_of(it) for it in p_items}
    return len(ids), len(gs)


def rank_hash(seed: int, task: str, group_id: str) -> str:
    return hashlib.sha256(f"fewshot-1:{seed}:{task}:{group_id}".encode()).hexdigest()


def order_hash(seed: int, task: str, item_id: str) -> str:
    return hashlib.sha256(f"fewshot-1-order:{seed}:{task}:{item_id}".encode()).hexdigest()


def block(item: Mapping[str, Any], tier: str, j: int, seed: int) -> tuple[str, int]:
    """예시 블록 하나(뒤 구분 `\\n\\n` 은 안 붙음)와 그 보기 순환 r. easy 는 보기가 없어 r = 0."""
    q = item["prompt"]["question"]
    if tier == "easy":
        return S.render_easy(q) + " " + item["answer"]["text"], 0
    opts = [o["text"] for o in item["prompt"]["options"]]
    k = len(opts)
    c = int(item["answer"]["choice_index"])
    target = (j + seed) % k
    r = (target - c) % k
    return S.render(q, S.rotate(opts, r)) + " " + S.LETTERS[target], r


@dataclass
class Selection:
    """과제마다 고른 예시 — `examples` 는 bundle.condition.examples 꼴, `prefixes` 는 과제별 예시 덩어리 글."""

    k: int
    seed: int
    shots_content_id: str = ""
    examples: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    prefixes: dict[str, str] = field(default_factory=dict)
    excluded: int = 0  # 질문 일치로 후보에서 뺀 예시 풀 문항 수(평가한 과제 안에서)

    def example_ids(self) -> set[str]:
        return {e["item_id"] for es in self.examples.values() for e in es}


def candidates(
    shots_items: Sequence[Mapping[str, Any]],
    suite_items: Sequence[Mapping[str, Any]],
    task: str,
) -> tuple[dict[str, Mapping[str, Any]], int, int]:
    """(묶음 → 대표 문항, 빼기 전 묶음 수, 질문 일치로 뺀 문항 수) — 한 과제."""
    tq = {normalize_question(it["prompt"]["question"]) for it in suite_items if it["task"] == task}
    pool = [it for it in shots_items if it["task"] == task]
    before = len({group_of(it) for it in pool})
    keep = [it for it in pool if normalize_question(it["prompt"]["question"]) not in tq]
    reps: dict[str, Mapping[str, Any]] = {}
    for it in keep:
        g = group_of(it)
        if g not in reps or it["id"] < reps[g]["id"]:
            reps[g] = it
    return reps, before, len(pool) - len(keep)


def shortfalls(
    shots_items: Sequence[Mapping[str, Any]],
    suite_items: Sequence[Mapping[str, Any]],
    tasks: Iterable[str],
    k: int,
) -> dict[str, tuple[int, int]]:
    """k 개 미만인 과제 → (빼고 난 묶음 수, 빼기 전 묶음 수)."""
    out = {}
    for t in sorted(set(tasks)):
        reps, before, _ex = candidates(shots_items, suite_items, t)
        if len(reps) < k:
            out[t] = (len(reps), before)
    return out


def select(
    shots_items: Sequence[Mapping[str, Any]],
    suite_items: Sequence[Mapping[str, Any]],
    tasks: Iterable[str],
    *,
    k: int,
    seed: int,
    tier: str,
    shots_content_id: str = "",
) -> Selection:
    """`tasks` 의 과제마다 예시 k 개를 고르고 덩어리 글을 지음. 모자라는 과제가 있으면 PoolTooSmall.

    `suite_items` 는 시험 묶음 **전체**(limit 와 무관 — 질문 일치 제외가 limit 에 따라 달라지지 않게).
    """
    tasks = sorted(set(tasks))
    short = shortfalls(shots_items, suite_items, tasks, k)
    if short:
        raise PoolTooSmall(short, k)
    sel = Selection(k=k, seed=seed, shots_content_id=shots_content_id)
    for t in tasks:
        reps, _before, excluded = candidates(shots_items, suite_items, t)
        sel.excluded += excluded
        ranked = sorted(reps, key=lambda g, t=t: (rank_hash(seed, t, g), g))[:k]
        chosen = sorted(
            (reps[g] for g in ranked), key=lambda it, t=t: (order_hash(seed, t, it["id"]), it["id"])
        )
        entries, parts = [], []
        for j, it in enumerate(chosen):
            text, r = block(it, tier, j, seed)
            entries.append({"item_id": it["id"], "group_id": group_of(it), "rotation": r})
            parts.append(text + SEP)
        sel.examples[t] = entries
        sel.prefixes[t] = "".join(parts)
    return sel


def condition_doc(sel: Selection) -> dict[str, Any]:
    """bundle.json `condition` 칸(few-shot 일 때만 생김)."""
    return {
        "mode": "fewshot",
        "k": sel.k,
        "seed": sel.seed,
        "form": FORM,
        "shots_content_id": sel.shots_content_id,
        "examples": sel.examples,
    }


def row_condition(k: int, seed: int) -> dict[str, Any]:
    """results 줄 `condition` — 예시 id 는 줄마다 반복하지 않음(bundle 에 한 번)."""
    return {"mode": "fewshot", "k": k, "seed": seed, "form": FORM}
