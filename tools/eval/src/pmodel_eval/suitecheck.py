# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""eval_suite 읽기와 경계 검사 — types eval_suite 의 checks ∪ requires(소비자 precheck inputs.boundary_recheck).

생산자(pbench holdout)와 같은 이름의 검사를 소비자 쪽에서 다시 돈다. 닫힌 값은 types.toml 주석(bench_candidates·eval_suite)의 사본.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

from ._vendor import access as A
from .runtime import iter_jsonl_zst, shard_files

ITEM_KEYS = (
    "id",
    "task",
    "item_origin",
    "record_source",
    "reviewed_by",
    "source",
    "source_doc_id",
    "unit_key",
    "group_id",
    "prompt",
    "answer",
    "scoring",
    "exposure",
)
ENUMS = {
    "item_origin": ("human", "derived", "generated"),
    "record_source": ("human", "synthetic"),
    "scoring": ("choice",),
}
EXPOSURE = {
    "question": ("blocked", "unknown"),
    "source_text": ("in_training", "held_out", "external"),
}
SUITE_KEYS = ("tier", "suite_rules_version", "seed", "tasks", "inputs")
ALLOWED_TOP = {
    "access.json",
    "suite.json",
    "manifest.json",
    "measures.json",
    "resolved_config.yaml",
}


def load_items(d: Path) -> list[dict[str, Any]]:
    files, _ = shard_files(d, "items")
    out: list[dict[str, Any]] = []
    for f in files:
        out.extend(iter_jsonl_zst(f))
    return out


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return []


def boundary_problems(d: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """(문항 목록, 문제 목록). 문항은 파일 순서 그대로(= id 순이어야 함)."""
    probs: list[str] = []
    files, sp = shard_files(d, "items")
    probs += [f"layout.item_shards: {s}" for s in sp]
    from ._vendor import manifest as M  # noqa: PLC0415 — 같은 패키지

    stray = [
        rel
        for rel, _ in M.content_files(d)
        if rel not in ALLOWED_TOP and not rel.startswith("items/")
    ]
    if stray:
        probs.append(f"layout.item_shards: 선언 밖 파일 {stray[:3]}")
    items: list[dict[str, Any]] = []
    try:
        for f in files:
            items.extend(iter_jsonl_zst(f))
    except (UnicodeDecodeError, ValueError) as e:
        return [], [*probs, f"jsonl.parse_utf8: {e}"]
    ids = []
    for it in items:
        if not isinstance(it, dict) or any(k not in it for k in ITEM_KEYS):
            probs.append(f"item.required_fields: 키가 빠진 문항 {str(it)[:80]}")
            break
        opts = (it.get("prompt") or {}).get("options")
        ci = (it.get("answer") or {}).get("choice_index")
        if not (
            isinstance(opts, list)
            and len(opts) >= 2
            and all(isinstance(o, dict) and "text" in o for o in opts)
            and isinstance(ci, int)
            and 0 <= ci < len(opts)
            and isinstance(it["prompt"].get("question"), str)
        ):
            probs.append(f"item.required_fields: {it.get('id')} 의 prompt·answer 꼴이 틀림")
            break
        ids.append(it["id"])
        for k, vals in ENUMS.items():
            if it.get(k) not in vals:
                probs.append(f"item.enums: {it['id']} 의 {k} = {it.get(k)!r}")
        for k, vals in EXPOSURE.items():
            if (it.get("exposure") or {}).get(k) not in vals:
                probs.append(
                    f"item.enums: {it['id']} 의 exposure.{k} = {(it.get('exposure') or {}).get(k)!r}"
                )
        texts = [o["text"] for o in opts]
        if texts[ci] != it["answer"].get("text") or len(set(texts)) != len(texts):
            probs.append(
                f"item.answer_in_options: {it['id']} 의 정답 문자열이 보기와 맞지 않거나 같은 보기가 둘"
            )
        ans = " ".join(str(it["answer"].get("text", "")).split())
        if ans and ans in " ".join(it["prompt"]["question"].split()):
            probs.append(f"item.answer_not_in_prompt: {it['id']} 의 정답이 질문 안에 있음")
        bad = [s for s in _strings(it) if unicodedata.normalize("NFC", s) != s]
        if bad:
            probs.append(f"text.nfc: {it['id']} 에 NFC 가 아닌 문자열")
        if len(probs) > 20:
            break
    if len(set(ids)) != len(ids):
        probs.append("item.id_unique: 같은 id 가 둘 이상")
    if ids != sorted(ids):
        probs.append("item.order_by_id: 문항 순서가 id 코드포인트 오름차순이 아님")
    try:
        tier = A.read_tier(d)
    except A.AccessDenied as e:
        tier = None
        probs.append(f"access.tier_present: {e}")
    if tier not in A.TIERS:
        probs.append(f"access.tier_present: access.json 의 tier = {tier!r}(∈ {A.TIERS} 이어야 함)")
    try:
        suite = json.loads((d / "suite.json").read_text(encoding="utf-8"))
        miss = [k for k in SUITE_KEYS if k not in suite]
        if miss:
            probs.append(f"suite.header: suite.json 키 없음 {miss}")
        elif (
            sum(int(v.get("n", 0)) for v in (suite.get("tasks") or {}).values()) != len(items)
            or suite["tier"] != tier
        ):
            probs.append("suite.header: tasks 의 n 합 ≠ 문항 수 또는 tier ≠ access.json")
    except (OSError, ValueError) as e:
        probs.append(f"suite.header: suite.json 을 읽지 못함 — {e}")
    return items, probs
