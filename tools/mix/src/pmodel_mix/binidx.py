# SPDX-License-Identifier: Apache-2.0
"""Megatron-Core 색인 데이터(MMIDIDX 판 1) 쓰기·읽기 — stdlib 만(numpy 없음).

idx = 머리 `MMIDIDX\\x00\\x00` + `<Q` 판(1) + `<B` dtype 코드 + `<Q` 문서(시퀀스) 수 + `<Q` 문서 색인 수,
그 뒤 int32 길이들 · int64 바이트 포인터들 · int64 문서 색인(0, 1, …, n — 문서 하나 = 시퀀스 하나). 리틀 엔디언.
꼴의 정본은 Megatron-Core `megatron/core/datasets/indexed_dataset.py` 의 `_IndexWriter`(같은 꼴인지는 golden 시험).
v1(s06_assemble)은 bin/idx 를 쓰지 않았다(arrow 로 패킹 시퀀스를 씀) — 그래서 이 판의 golden 은 v1 이 아니라 Megatron 꼴 문안이다.
"""

from __future__ import annotations

import struct
import sys
from array import array
from collections.abc import Iterable
from pathlib import Path

HEADER = b"MMIDIDX\x00\x00"
VERSION = 1
DTYPE = "int32"
DTYPE_CODE = 4  # Megatron DType: uint8 1 · int8 2 · int16 3 · int32 4 · int64 5 · float64 6 · float32 7 · uint16 8
ITEMSIZE = 4


def _le(a: array) -> bytes:
    if sys.byteorder != "little":
        a = array(a.typecode, a)
        a.byteswap()
    return a.tobytes()


def index_bytes(lengths: list[int]) -> bytes:
    n = len(lengths)
    ptrs, acc = [], 0
    for ln in lengths:
        ptrs.append(acc)
        acc += ln * ITEMSIZE
    return (
        HEADER
        + struct.pack("<Q", VERSION)
        + struct.pack("<B", DTYPE_CODE)
        + struct.pack("<Q", n)
        + struct.pack("<Q", n + 1)
        + _le(array("i", lengths))
        + _le(array("q", ptrs))
        + _le(array("q", range(n + 1)))
    )


def doc_tokens(prefix: list[int], ids: Iterable[int], eos: int) -> list[int]:
    """문서 하나의 토큰열 = 문서 머리 BOS 접두 + 본문 토큰 + 문서 구분 토큰(판 5, D2-0419) — 쓰기(cli)·재계산(retokenize)이 같이 쓰는 한 곳."""
    return [*prefix, *ids, eos]


def extra_per_doc(prefix: list[int]) -> int:
    """본문 토큰 밖에 문서마다 더해지는 토큰 수 = 접두 길이 + EOS 하나(census tokens_kept·mix.tokens_per_char 가 같은 정의를 씀)."""
    return len(prefix) + 1


def tokens_bytes(ids: Iterable[int]) -> bytes:
    return _le(array("i", ids))


def read_index(p: Path) -> tuple[list[str], dict]:
    """idx → (문제 목록, {dtype_code, lengths, pointers, doc_index})."""
    b = Path(p).read_bytes()
    probs: list[str] = []
    if b[:9] != HEADER:
        return [f"{p.name}: 머리가 MMIDIDX 가 아님"], {}
    ver = struct.unpack_from("<Q", b, 9)[0]
    code = struct.unpack_from("<B", b, 17)[0]
    n = struct.unpack_from("<Q", b, 18)[0]
    m = struct.unpack_from("<Q", b, 26)[0]
    if ver != VERSION:
        probs.append(f"{p.name}: 판 {ver} ≠ 1")
    if code != DTYPE_CODE:
        probs.append(f"{p.name}: dtype 코드 {code} ≠ {DTYPE_CODE}(int32)")
    need = 34 + n * 4 + n * 8 + m * 8
    if len(b) != need:
        return [*probs, f"{p.name}: 길이 {len(b)} ≠ 머리로 센 {need}"], {}
    off = 34
    lengths = array("i")
    lengths.frombytes(b[off : off + 4 * n])
    off += 4 * n
    ptrs = array("q")
    ptrs.frombytes(b[off : off + 8 * n])
    off += 8 * n
    didx = array("q")
    didx.frombytes(b[off : off + 8 * m])
    if sys.byteorder != "little":
        for a in (lengths, ptrs, didx):
            a.byteswap()
    return probs, {
        "dtype_code": code,
        "lengths": list(lengths),
        "pointers": list(ptrs),
        "doc_index": list(didx),
    }


def read_tokens(p: Path, start: int, count: int) -> list[int]:
    with open(p, "rb") as f:
        f.seek(start * ITEMSIZE)
        a = array("i")
        a.frombytes(f.read(count * ITEMSIZE))
    if sys.byteorder != "little":
        a.byteswap()
    return list(a)
