# SPDX-License-Identifier: Apache-2.0
"""정제 산출(clean_text_jsonl)을 문서 + 속성(사이드카)으로 읽기 — postcheck·cross·개발 명령이 같이 씀. 샤드마다 사이드카를 읽어 줄별로 맞춤."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .shards import read_jsonl_zst, shard_paths

ATTR_PREFIX = "pmodel__prep__"


def attr_names(d: Path) -> list[str]:
    return sorted({p.parent.name for p in (Path(d) / "attributes").glob("*/shard_*.jsonl.zst")})


def iter_out(d: Path) -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    """(문서, 그 문서의 속성들 {pmodel__prep__<이름>: [[s, e, 1.0]…]})."""
    d = Path(d)
    names = attr_names(d)
    for sf in shard_paths(d / "documents"):
        side: dict[str, dict[str, Any]] = {}
        for nm in names:
            sp = d / "attributes" / nm / sf.name
            if sp.is_file():
                side[nm] = {r["id"]: r["attributes"] for r in read_jsonl_zst(sp)}
        for rec in read_jsonl_zst(sf):
            attrs: dict[str, Any] = {}
            for mp in side.values():
                attrs.update(mp.get(rec["id"]) or {})
            yield rec, attrs


def iter_out_shard(d: Path, shard_name: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """한 샤드(이름 `shard_000000.jsonl.zst`)의 (문서, 속성) 목록 — 무작위 접근용."""
    d = Path(d)
    side: dict[str, dict[str, Any]] = {}
    for nm in attr_names(d):
        sp = d / "attributes" / nm / shard_name
        if sp.is_file():
            side[nm] = {r["id"]: r["attributes"] for r in read_jsonl_zst(sp)}
    out = []
    for rec in read_jsonl_zst(d / "documents" / shard_name):
        attrs: dict[str, Any] = {}
        for mp in side.values():
            attrs.update(mp.get(rec["id"]) or {})
        out.append((rec, attrs))
    return out
