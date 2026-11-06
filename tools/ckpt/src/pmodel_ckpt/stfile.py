# SPDX-License-Identifier: Apache-2.0
"""safetensors 머리 읽기·텍스트 몸통 나누기·샤드 쓰기 — torch 없이(docs/tools/ckpt.md §13.3 「텍스트 몸통 꺼내기」).

v1 `dsm/tools/chat_vector_check.py:29-45` `shapes_local`(앞 8바이트 = 머리 길이 u64 리틀엔디언, 그다음 JSON 머리)을 고쳐서 가져옴:
파일 목록의 정본은 `model.safetensors.index.json` 의 `weight_map` 이고 디렉터리 glob 결과와 같아야 한다 · 머리 길이 상한 검사 ·
`__metadata__` 건너뜀 · 모양과 함께 dtype 도 읽음 · **「가장 최근 스냅숏」 대체는 가져오지 않음**(호출자가 정확한 revision 디렉터리만 줌).
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapters import Adapter

#: 머리 길이 상한(바이트) — 이보다 큰 머리는 손상으로 본다
HEADER_MAX = 100 * 1024 * 1024
#: 샤드 한 개의 상한(바이트, 도구 상수 — 정체성에 듦)
SHARD_BYTES = 5 * 10**9
INDEX_NAME = "model.safetensors.index.json"
DTYPE_BYTES = {
    "F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I64": 8, "I32": 4, "I16": 2, "I8": 1,
    "U64": 8, "U32": 4, "U16": 2, "U8": 1, "BOOL": 1, "F8_E4M3": 1, "F8_E5M2": 1,
}  # fmt: skip
DTYPE_NAME = {"BF16": "bf16", "F16": "fp16", "F32": "fp32"}
_COPY_CHUNK = 8 << 20


class SnapshotError(Exception):
    """스냅숏의 가중치 파일이 읽을 수 없는 꼴이거나 서로 맞지 않음(오류 이름 model_roundtrip_failed 로 올림)."""


@dataclass(frozen=True)
class TensorRef:
    name: str
    file: Path
    dtype: str
    shape: tuple[int, ...]
    start: int  # 파일 안 절대 바이트 위치
    end: int

    @property
    def numel(self) -> int:
        return math.prod(self.shape)

    @property
    def nbytes(self) -> int:
        return self.end - self.start


def read_header(path: Path) -> dict[str, TensorRef]:
    """safetensors 파일 하나의 머리 → {이름: TensorRef}. 머리가 손상됐으면 SnapshotError."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        raw = f.read(8)
        if len(raw) != 8:
            raise SnapshotError(f"{path.name}: 8 바이트 머리 길이를 읽지 못함")
        n = int.from_bytes(raw, "little")
        if n <= 0 or n > HEADER_MAX or 8 + n > size:
            raise SnapshotError(
                f"{path.name}: 머리 길이 {n} 가 비정상(상한 {HEADER_MAX}, 파일 {size} 바이트)"
            )
        try:
            head = json.loads(f.read(n))
        except ValueError as e:
            raise SnapshotError(f"{path.name}: 머리 JSON 을 읽지 못함 — {e}") from e
    if not isinstance(head, dict):
        raise SnapshotError(f"{path.name}: 머리가 JSON 객체가 아님")
    base = 8 + n
    out: dict[str, TensorRef] = {}
    for name, v in head.items():
        if name == "__metadata__":
            continue
        ok = isinstance(v, dict) and {"dtype", "shape", "data_offsets"} <= set(v)
        if not ok or v["dtype"] not in DTYPE_BYTES:
            raise SnapshotError(
                f"{path.name}: 텐서 {name!r} 의 머리 항목이 꼴이 아님(dtype {v.get('dtype') if isinstance(v, dict) else v!r})"
            )
        shape = tuple(v["shape"])
        a, b = v["data_offsets"]
        want = math.prod(shape) * DTYPE_BYTES[v["dtype"]]
        if (
            not all(isinstance(x, int) and x >= 0 for x in (*shape, a, b))
            or b - a != want
            or base + b > size
        ):
            raise SnapshotError(
                f"{path.name}: 텐서 {name!r} 의 모양·위치가 맞지 않음(shape {shape}, offsets {a}..{b}, 파일 {size} 바이트)"
            )
        out[name] = TensorRef(name, path, v["dtype"], shape, base + a, base + b)
    return out


def snapshot_tensors(snap: Path) -> dict[str, TensorRef]:
    """스냅숏 디렉터리의 모든 텐서. 파일 목록은 index.json 의 weight_map 이 정본이고 디렉터리 glob 와 같아야 한다."""
    on_disk = sorted(p.name for p in snap.glob("*.safetensors") if p.is_file())
    if not on_disk:
        raise SnapshotError("safetensors 가중치 파일이 없음")
    idx_path = snap / INDEX_NAME
    weight_map: dict[str, str] | None = None
    if idx_path.is_file():
        try:
            doc = json.loads(idx_path.read_text(encoding="utf-8"))
            weight_map = dict(doc["weight_map"])
        except (ValueError, KeyError, TypeError) as e:
            raise SnapshotError(f"{INDEX_NAME} 를 읽지 못함 — {e}") from e
        listed = sorted(set(weight_map.values()))
        if listed != on_disk:
            raise SnapshotError(
                f"{INDEX_NAME} 의 weight_map 파일 목록과 디렉터리의 safetensors 가 다름 — index 에만 {sorted(set(listed) - set(on_disk))[:3]}, "
                f"디렉터리에만 {sorted(set(on_disk) - set(listed))[:3]}"
            )
    elif len(on_disk) > 1:
        raise SnapshotError(
            f"{INDEX_NAME} 없이 safetensors 가 {len(on_disk)}개 — 어느 텐서가 어느 파일인지 정할 수 없음"
        )
    out: dict[str, TensorRef] = {}
    for fname in on_disk:
        for name, ref in read_header(snap / fname).items():
            if name in out:
                raise SnapshotError(
                    f"텐서 {name!r} 가 두 파일에 있음({out[name].file.name}·{fname})"
                )
            if weight_map is not None and weight_map.get(name) != fname:
                raise SnapshotError(
                    f"텐서 {name!r} 는 {fname} 에 있는데 weight_map 은 {weight_map.get(name)!r} 라 함"
                )
            out[name] = ref
    if weight_map is not None and set(weight_map) != set(out):
        raise SnapshotError(
            f"weight_map 의 텐서 이름과 파일 머리의 이름이 다름 — 빠짐 {sorted(set(weight_map) - set(out))[:3]}, 남음 {sorted(set(out) - set(weight_map))[:3]}"
        )
    return out


@dataclass(frozen=True)
class Partition:
    kept: dict[str, TensorRef]  # 새 이름(rename 적용) → 텐서
    dropped: list[str]  # 떼어 낸 원래 이름(정렬)


def partition(tensors: Mapping[str, TensorRef], adapter: Adapter) -> Partition:
    kept: dict[str, TensorRef] = {}
    dropped: list[str] = []
    for name in sorted(tensors):
        if adapter.is_dropped(name):
            dropped.append(name)
            continue
        new = adapter.renamed(name)
        if new in kept:
            raise SnapshotError(f"이름 바꾸기 뒤 텐서 이름 {new!r} 가 겹침(원래 {name!r})")
        kept[new] = tensors[name]
    return Partition(kept, dropped)


def counts(tensors: Mapping[str, TensorRef], keep: set[str] | None = None) -> int:
    """저장 텐서의 원소 수 합(조회표 층 포함 — 메모리는 저장 매개변수를 따름). keep 이 있으면 그 이름만."""
    return sum(t.numel for n, t in tensors.items() if keep is None or n in keep)


def single_dtype(tensors: Mapping[str, TensorRef]) -> str:
    """남긴 텐서들의 dtype 하나(checkpoint.json dtype 값). 여럿이면 가장 많은 원소를 가진 쪽 — 섞인 경우는 mixed:<목록>."""
    kinds = sorted({t.dtype for t in tensors.values()})
    if len(kinds) == 1:
        return DTYPE_NAME.get(kinds[0], kinds[0].lower())
    return "mixed:" + "+".join(DTYPE_NAME.get(k, k.lower()) for k in kinds)


def write_shards(
    tensors: Mapping[str, TensorRef], dst: Path, *, shard_bytes: int = SHARD_BYTES
) -> dict[str, Any]:
    """남긴 텐서의 바이트를 그대로(변환 없이) 이름 정렬 순서로 sharded safetensors 로 씀. 머리 JSON 은 이름 정렬·공백 채움(8 바이트 정렬).

    같은 입력 → 같은 바이트. 샤드가 하나면 `model.safetensors`(index 없음), 여럿이면 `model-0000i-of-0000n.safetensors` + index.json.
    """
    dst.mkdir(parents=True, exist_ok=True)
    names = sorted(tensors)
    groups: list[list[str]] = [[]]
    cur = 0
    for n in names:
        nb = tensors[n].nbytes
        if groups[-1] and cur + nb > shard_bytes:
            groups.append([])
            cur = 0
        groups[-1].append(n)
        cur += nb
    total = sum(tensors[n].nbytes for n in names)
    many = len(groups) > 1
    weight_map: dict[str, str] = {}
    files: list[str] = []
    for i, grp in enumerate(groups, start=1):
        fname = f"model-{i:05d}-of-{len(groups):05d}.safetensors" if many else "model.safetensors"
        head: dict[str, Any] = {"__metadata__": {"format": "pt"}}
        off = 0
        for n in grp:
            t = tensors[n]
            head[n] = {
                "dtype": t.dtype,
                "shape": list(t.shape),
                "data_offsets": [off, off + t.nbytes],
            }
            off += t.nbytes
        hb = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        hb += b" " * (-len(hb) % 8)
        with open(dst / fname, "wb") as out:
            out.write(len(hb).to_bytes(8, "little"))
            out.write(hb)
            for n in grp:
                t = tensors[n]
                with open(t.file, "rb") as src:
                    src.seek(t.start)
                    left = t.nbytes
                    while left:
                        buf = src.read(min(_COPY_CHUNK, left))
                        if not buf:
                            raise SnapshotError(
                                f"{t.file.name}: 텐서 {n!r} 의 바이트가 모자람(복사 중 파일이 바뀜?)"
                            )
                        out.write(buf)
                        left -= len(buf)
        files.append(fname)
        weight_map.update(dict.fromkeys(grp, fname))
    if many:
        (dst / INDEX_NAME).write_text(
            json.dumps(
                {"metadata": {"total_size": total}, "weight_map": weight_map},
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
    return {"files": files, "total_size": total, "shards": len(groups)}
