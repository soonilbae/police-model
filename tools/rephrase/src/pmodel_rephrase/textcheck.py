# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812
"""text_jsonl 타입 검사(chunk 의 사본에서 방언 검사만 raw 전용으로 바꿈) — 조각 산출(synthetic_text_jsonl)의 postcheck."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from . import _frame as F

_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
DIALECTS = ("md-v1", "raw")
DOC_ROLES = ("corpus", "qa_context")
ORIGIN_METHODS = (
    "human",
    "llm_permitted",
    "llm_prohibited",
    "rule",
    "template",
    "human_annotated",
    "unknown",
)


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


def text_checks(d: Path) -> list[F.Finding]:
    """is_a text_jsonl 의 postcheck(layout.documents_shards … dialect.md_v1_syntax). 이 도구는 raw 만 냄 — 다른 방언을 선언하면 실패."""
    f: list[F.Finding] = []
    docs = d / "documents"
    names = sorted(x.name for x in docs.iterdir()) if docs.is_dir() else []
    idx = []
    for n in names:
        m = _SHARD.match(n)
        if not m:
            f.append(
                _f(
                    "layout.documents_shards",
                    f"documents/{n}: shard_NNNNNN.jsonl.zst 꼴이 아닙니다",
                )
            )
        else:
            idx.append(int(m.group(1)))
    if idx != list(range(len(idx))):
        f.append(_f("layout.documents_shards", f"샤드 번호가 0 부터 연속이 아닙니다: {idx[:10]}"))
    prev: str | None = None
    seen: set[str] = set()
    for sh in F.shard_paths(docs):
        try:
            lines = list(F.read_lines(sh))
        except Exception as e:  # noqa: BLE001
            f.append(
                _f("jsonl.parse_utf8", f"documents/{sh.name}: 읽지 못함 — {type(e).__name__}: {e}")
            )
            continue
        for i, line in lines:
            where = f"documents/{sh.name}:{i}"
            try:
                r = json.loads(line)
            except ValueError as e:
                f.append(_f("jsonl.parse_utf8", f"{where}: {e}"))
                continue
            rid, text, src, meta = r.get("id"), r.get("text"), r.get("source"), r.get("metadata")
            if not (
                isinstance(rid, str)
                and rid
                and isinstance(text, str)
                and isinstance(src, str)
                and src
                and isinstance(meta, dict)
            ):
                f.append(
                    _f("record.required_fields", f"{where}: id·text·source·metadata 꼴이 아닙니다")
                )
                continue
            if rid in seen:
                f.append(_f("record.id_unique", f"{where}: id {rid!r} 가 중복입니다"))
            seen.add(rid)
            if prev is not None and not prev < rid:
                f.append(_f("record.order_by_id", f"{where}: 순서 어긋남 {prev!r} 다음 {rid!r}"))
            prev = rid
            if not _all_nfc(r):
                f.append(_f("text.nfc", f"{where}: NFC 가 아닌 글이 있습니다"))
            if not text.strip():
                f.append(_f("text.nonempty", f"{where}: text 가 비었습니다"))
            rd = meta.get("render")
            if not (
                isinstance(rd, dict)
                and rd.get("dialect") in DIALECTS
                and isinstance(rd.get("renderer"), str)
                and isinstance(rd.get("version"), str)
            ):
                f.append(_f("metadata.render", f"{where}: metadata.render 꼴이 아닙니다: {rd!r}"))
            role = meta.get("doc_role")
            if role is not None and role not in DOC_ROLES:
                f.append(_f("metadata.doc_role_enum", f"{where}: doc_role {role!r}"))
            om, omodel = meta.get("origin_method"), meta.get("origin_model")
            if om is not None and om not in ORIGIN_METHODS:
                f.append(_f("metadata.origin_if_present", f"{where}: origin_method {om!r}"))
            if om is None and omodel is not None:
                f.append(
                    _f("metadata.origin_if_present", f"{where}: origin_method 없이 origin_model")
                )
            if (rd or {}).get("dialect") != "raw":
                f.append(
                    _f(
                        "dialect.md_v1_syntax",
                        f"{where}: 이 도구는 raw 글만 냅니다(dialect {(rd or {}).get('dialect')!r})",
                    )
                )
    return f


def _all_nfc(node: Any) -> bool:
    if isinstance(node, str):
        return unicodedata.is_normalized("NFC", node)
    if isinstance(node, dict):
        return all(_all_nfc(k) and _all_nfc(v) for k, v in node.items())
    if isinstance(node, list):
        return all(_all_nfc(x) for x in node)
    return True
