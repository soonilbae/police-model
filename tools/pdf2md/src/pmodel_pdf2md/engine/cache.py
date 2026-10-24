# SPDX-License-Identifier: Apache-2.0
"""엔진 결과 캐시(middle JSON 에서 옮긴 EngineResult) — docs/tools/pdf2md.md §3.3.6, v1 I1·I2.

- 자리: `<work_dir>/pdf2md/engine_cache/<키 앞 2자>/<키>.json.zst` + `<키>.meta.json`(키·sha256·크기).
- 원자적 쓰기(임시 → fsync → os.replace), 읽을 때 meta 의 sha256 과 대조 — 다르면 미적중(다시 계산, `corrupt` 로 셈).
- **키 = 결과를 정하는 입력만**(계약 판·병합 규칙은 넣지 않음 — 규칙을 고쳐도 GPU 를 다시 쓰지 않고 CPU 로 다시 렌더).
  빈 값은 빼지 않고 null 로 둔다(v1 I1 — 「빈 접미사도 키를 바꿈」 사고).
- 캐시는 산출물이 아니다(지워도 다시 계산). env `PMODEL_PDF2MD_NO_ENGINE_CACHE=1` 이면 읽지도 쓰지도 않음(재현 확인 전용, §6.1).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import zstandard

from ..model import EngineResult

ENGINE_REQUEST_VERSION = 1  # 엔진에 넘기는 요청 꼴(ocr_mode·image_analysis·쪽 범위 문법·결과를 옮기는 규칙)이 바뀔 때만 올림
OCR_MODE = "txt"  # 언제나 txt(auto 금지 — D2-0163 ⑥)
IMAGE_ANALYSIS = False
NO_CACHE_ENV = "PMODEL_PDF2MD_NO_ENGINE_CACHE"


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def key_components(
    *,
    file_sha256: str,
    pages: list[int] | tuple[int, ...],
    engine: str,
    versions: dict[str, Any],
    weights_lock_sha256: str | None,
    tier: str,
    seed: int,
) -> dict[str, Any]:
    """키를 이루는 값(문서·시험용으로 따로 냄). versions 는 §2.6 판 전부(값이 없으면 null 그대로)."""
    return {
        "file_sha256": file_sha256,
        "pages": sorted(int(p) for p in pages),
        "engine": engine,
        "engine_versions": {
            **{k: versions.get(k) for k in sorted(versions)},
            "weights_lock_sha256": weights_lock_sha256,
        },
        "tier": tier,
        "ocr_mode": OCR_MODE,
        "image_analysis": IMAGE_ANALYSIS,
        "seed": seed,
        "engine_request_version": ENGINE_REQUEST_VERSION,
    }


def cache_key(**kw: Any) -> str:
    return hashlib.sha256(canonical(key_components(**kw))).hexdigest()


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with tmp.open("wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


class EngineCache:
    """root = `<work_dir>/pdf2md/engine_cache`(None 이거나 env 로 끄면 언제나 미적중·쓰기 안 함)."""

    def __init__(self, root: str | Path | None):
        off = os.environ.get(NO_CACHE_ENV, "") not in ("", "0")
        self.root = None if (root is None or off) else Path(root)
        self.hits = self.misses = self.corrupt = self.writes = 0

    @property
    def enabled(self) -> bool:
        return self.root is not None

    def _paths(self, key: str) -> tuple[Path, Path]:
        assert self.root is not None
        d = self.root / key[:2]
        return d / f"{key}.json.zst", d / f"{key}.meta.json"

    def get(self, key: str) -> EngineResult | None:
        if self.root is None:
            self.misses += 1
            return None
        blob_p, meta_p = self._paths(key)
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            blob = blob_p.read_bytes()
        except (OSError, ValueError):
            self.misses += 1
            return None
        if (
            meta.get("key") != key
            or meta.get("sha256") != hashlib.sha256(blob).hexdigest()
            or meta.get("size") != len(blob)
        ):
            self.corrupt += 1
            self.misses += 1
            return None
        try:
            res = EngineResult.from_dict(json.loads(zstandard.ZstdDecompressor().decompress(blob)))
        except Exception:
            self.corrupt += 1
            self.misses += 1
            return None
        self.hits += 1
        return res

    def put(self, key: str, result: EngineResult) -> None:
        if self.root is None:
            return
        blob = zstandard.ZstdCompressor(level=6).compress(canonical(result.to_dict()))
        blob_p, meta_p = self._paths(key)
        _atomic_write(blob_p, blob)  # 본체 먼저, meta 가 마지막(meta 가 있으면 본체가 다 쓰였음)
        _atomic_write(
            meta_p,
            canonical({"key": key, "sha256": hashlib.sha256(blob).hexdigest(), "size": len(blob)}),
        )
        self.writes += 1

    def stats(self) -> dict[str, int]:
        return {
            "hits": self.hits,
            "misses": self.misses,
            "corrupt": self.corrupt,
            "writes": self.writes,
        }
