# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F)
"""training_jsonl 타입 검사(sftgen·qagen `reccheck.py` 와 같은 몸 — 도구 사이 import 금지) — 판례 사안 적용 지시학습 산출(case_sft_jsonl, is_a synthetic_sft_jsonl → training_jsonl)의 postcheck.

상속 checks(layout.records_shards·jsonl.parse_utf8·record.required_fields·record.id_unique·record.order_by_id·text.nfc·messages.roles)와
requires(split.no_registered_units·record.lineage). 부모 산출물(판례 정제·보존 ID)은 호출자가 읽어 넘긴다."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from . import _frame as F

_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
META_KEYS = ("source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "qa")
ROLES = ("system", "user", "assistant")


def _f(item: str, msg: str) -> F.Finding:
    return F.Finding(item, "postcheck_failed", msg)


def _all_nfc(node: Any) -> bool:
    if isinstance(node, str):
        return unicodedata.is_normalized("NFC", node)
    if isinstance(node, Mapping):
        return all(_all_nfc(k) and _all_nfc(v) for k, v in node.items())
    if isinstance(node, list):
        return all(_all_nfc(x) for x in node)
    return True


def messages_problem(msgs: Any) -> str | None:
    if not isinstance(msgs, list) or not msgs:
        return "messages 가 비었음"
    roles = [m.get("role") if isinstance(m, dict) else None for m in msgs]
    if any(r not in ROLES for r in roles):
        return f"role 값 {roles}"
    if "system" in roles[1:]:
        return "system 이 맨 앞이 아닌 자리에 있음"
    body = roles[1:] if roles[0] == "system" else roles
    if (
        not body
        or body[-1] != "assistant"
        or any(body[i] == body[i + 1] for i in range(len(body) - 1))
        or body[0] != "user"
    ):
        return f"user·assistant 가 번갈아 나오고 마지막이 assistant 가 아님: {roles}"
    if any(not (isinstance(m.get("content"), str) and m["content"]) for m in msgs):
        return "content 가 빈 메시지"
    return None


def read_records(d: Path, findings: list[F.Finding]) -> list[dict[str, Any]]:
    """records/ 샤드를 읽음 + layout.records_shards·jsonl.parse_utf8."""
    rec = Path(d) / "records"
    names = sorted(x.name for x in rec.iterdir()) if rec.is_dir() else []
    idx: list[int] = []
    for n in names:
        m = _SHARD.match(n)
        if not m:
            findings.append(
                _f("layout.records_shards", f"records/{n}: shard_NNNNNN.jsonl.zst 꼴이 아닙니다")
            )
        else:
            idx.append(int(m.group(1)))
    if idx != list(range(len(idx))):
        findings.append(
            _f("layout.records_shards", f"샤드 번호가 0 부터 연속이 아닙니다: {idx[:10]}")
        )
    rows: list[dict[str, Any]] = []
    for sh in F.shard_paths(rec):
        try:
            lines = list(F.read_lines(sh))
        except Exception as e:  # noqa: BLE001 — zstd·UTF-8 해석 실패를 그대로 셈
            findings.append(
                _f("jsonl.parse_utf8", f"records/{sh.name}: 읽지 못함 — {type(e).__name__}: {e}")
            )
            continue
        for i, line in lines:
            try:
                r = json.loads(line)
            except ValueError as e:
                findings.append(_f("jsonl.parse_utf8", f"records/{sh.name}:{i}: {e}"))
                continue
            if not isinstance(r, dict):
                findings.append(_f("jsonl.parse_utf8", f"records/{sh.name}:{i}: 객체가 아님"))
                continue
            rows.append(r)
    return rows


def record_checks(
    rows: list[dict[str, Any]],
    *,
    held_docs: set[str],
    held_items: set[tuple[str, str]],
    chunk_docs: set[str],
) -> list[F.Finding]:
    """읽은 레코드에 required_fields·id_unique·order_by_id·text.nfc·messages.roles·split.no_registered_units·record.lineage."""
    f: list[F.Finding] = []
    seen: set[str] = set()
    prev: str | None = None
    for r in rows:
        rid = r.get("id")
        meta = r.get("meta")
        if not (
            isinstance(rid, str)
            and rid
            and isinstance(r.get("task_name"), str)
            and r["task_name"]
            and isinstance(r.get("messages"), list)
            and r["messages"]
            and isinstance(meta, dict)
            and set(META_KEYS) <= set(meta)
        ):
            f.append(_f("record.required_fields", f"{rid!r}: id·task_name·messages·meta 꼴이 아님"))
            continue
        if rid in seen:
            f.append(_f("record.id_unique", f"id {rid!r} 가 중복입니다"))
        seen.add(rid)
        if prev is not None and not prev < rid:
            f.append(_f("record.order_by_id", f"순서 어긋남: {prev!r} 다음 {rid!r}"))
        prev = rid
        if not _all_nfc(r):
            f.append(_f("text.nfc", f"{rid}: NFC 가 아닌 글이 있습니다"))
        why = messages_problem(r["messages"])
        if why:
            f.append(_f("messages.roles", f"{rid}: {why}"))
        sd, uk = meta.get("source_doc_id"), meta.get("unit_key")
        if sd in held_docs:
            f.append(_f("split.no_registered_units", f"{rid}: 문서 {sd} 는 exclude_doc 보존 단위"))
        elif (sd, uk) in held_items:
            f.append(
                _f(
                    "split.no_registered_units",
                    f"{rid}: 항목 ({sd}, {uk}) 은 exclude_item 보존 단위",
                )
            )
        if sd not in chunk_docs:
            f.append(
                _f("record.lineage", f"{rid}: source_doc_id {sd!r} 가 조상 판례 정제 산출에 없음")
            )
    return f


def registry_exclusions(
    units: Iterable[Mapping[str, Any]],
) -> tuple[set[str], set[tuple[str, str]]]:
    docs = {u["doc_id"] for u in units if u.get("train_policy") == "exclude_doc"}
    items = {(u["doc_id"], u["item_key"]) for u in units if u.get("train_policy") == "exclude_item"}
    return docs, items
