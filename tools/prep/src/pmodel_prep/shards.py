# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, SIM115 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""jsonl.zst 샤드 읽기·쓰기 — 결정적 설정(단일 스레드·고정 수준·한 프레임)과 원자적 쓰기.

같은 줄들 → 같은 바이트. 줄 = `json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`.
"""

from __future__ import annotations

import io
import json
import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import zstandard

ZSTD_LEVEL = 10
#: 샤드 경계 상수(문서 순서 + 이 값만으로 정함 — 워커 수·기계와 무관, docs/tools/ingest.md §2.2)
DOCS_PER_SHARD = 10_000
ROWS_PER_SHARD = 50_000


def dumps(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def write_jsonl_zst(path: Path, rows: Iterable[Any]) -> int:
    """줄들을 한 zstd 프레임으로 원자적으로 쓴다(.tmp → fsync → rename). 반환: 줄 수."""
    buf = io.StringIO()
    n = 0
    for r in rows:
        buf.write(dumps(r))
        buf.write("\n")
        n += 1
    data = zstandard.ZstdCompressor(
        level=ZSTD_LEVEL, threads=0, write_checksum=True, write_content_size=True
    ).compress(buf.getvalue().encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return n


def read_jsonl_zst(path: Path) -> Iterator[dict[str, Any]]:
    with open(path, "rb") as f:
        reader = zstandard.ZstdDecompressor().stream_reader(f)
        text = io.TextIOWrapper(reader, encoding="utf-8", newline="\n")
        for line in text:
            if line.strip():
                yield json.loads(line)


def write_sharded(
    dir_: Path, rows: Iterable[Any], per_shard: int, *, allow_empty: bool = False
) -> list[int]:
    """`<dir>/shard_{idx:06d}.jsonl.zst` 로 나눠 쓴다. 반환: 샤드별 줄 수.
    allow_empty = 줄이 0 이면 샤드 0 개(디렉터리도 만들지 않음 — types.toml text_jsonl·qa_jsonl 「레코드 0 개면 샤드 0 개」)."""
    counts: list[int] = []
    batch: list[Any] = []
    for r in rows:
        batch.append(r)
        if len(batch) == per_shard:
            counts.append(write_jsonl_zst(dir_ / f"shard_{len(counts):06d}.jsonl.zst", batch))
            batch = []
    if batch or (not counts and not allow_empty):
        counts.append(write_jsonl_zst(dir_ / f"shard_{len(counts):06d}.jsonl.zst", batch))
    return counts


def shard_paths(dir_: Path) -> list[Path]:
    return sorted(dir_.glob("shard_*.jsonl.zst"))


def iter_shards(dir_: Path) -> Iterator[dict[str, Any]]:
    for p in shard_paths(dir_):
        yield from read_jsonl_zst(p)


class ShardWriter:
    """줄 단위로 흘려 쓰는 jsonl.zst 한 파일(문서를 목록으로 들지 않음) — `.tmp` → fsync → rename. 같은 줄들 → 같은 바이트."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.tmp = path.with_name(path.name + ".tmp")
        self._f = open(self.tmp, "wb")
        self._w = zstandard.ZstdCompressor(
            level=ZSTD_LEVEL, threads=0, write_checksum=True
        ).stream_writer(self._f, closefd=False)
        self.n = 0

    def write(self, obj: Any) -> None:
        self._w.write((dumps(obj) + "\n").encode("utf-8"))
        self.n += 1

    def close(self) -> int:
        self._w.close()
        self._f.flush()
        os.fsync(self._f.fileno())
        self._f.close()
        os.replace(self.tmp, self.path)
        return self.n

    def abort(self) -> None:
        import contextlib

        with contextlib.suppress(Exception):
            self._w.close()
            self._f.close()
        self.tmp.unlink(missing_ok=True)


def iter_jsonl_lines(path: Path) -> Iterator[bytes]:
    """샤드의 줄 바이트(빈 줄 건너뜀) — 통째로 읽지 않고 흘려 읽음. zstd 오류는 호출자가 잡음."""
    with open(path, "rb") as f:
        reader = io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(f))
        for raw in reader:
            if raw.strip():
                yield raw
