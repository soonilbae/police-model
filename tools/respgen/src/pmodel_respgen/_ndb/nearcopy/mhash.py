# SPDX-License-Identifier: Apache-2.0
# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)
"""pbench `mhash.py` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/mhash.py 의 _FULL, oph_signature, band_keys.
다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).
"""

from __future__ import annotations

import hashlib

_FULL = (1 << 32) - 1


def oph_signature(hs: set[int], slots: int) -> list[int] | None:
    """한 번 훑기 MinHash — `slots` 칸(= 설정 `near_dup.bands × near_dup.rows`, 코드 상수가 아님). 빈 칸은 다음 칸(원형) 값에 칸 거리를 더해 채움(회전 densification)."""
    if not hs or slots < 1:
        return None
    sig = [_FULL + 1] * slots
    for h in hs:
        b = h % slots
        v = h // slots
        if v < sig[b]:
            sig[b] = v
    if min(sig) > _FULL:
        return None
    for b in range(slots):
        if sig[b] > _FULL:
            k = 1
            while sig[(b + k) % slots] > _FULL:
                k += 1
            sig[b] = sig[(b + k) % slots] + k * 0x9E3779B1
    return sig


def band_keys(sig: list[int], bands: int, rows: int) -> list[int]:
    """밴드마다 `rows` 개 값을 묶은 64비트 키(밴드 번호를 섞어 서로 다른 밴드 키가 겹치지 않게)."""
    out = []
    for b in range(bands):
        h = hashlib.blake2b(digest_size=8)
        h.update(b.to_bytes(2, "big"))
        for v in sig[b * rows : (b + 1) * rows]:
            h.update(int(v).to_bytes(8, "big"))
        out.append(int.from_bytes(h.digest(), "big"))
    return out
