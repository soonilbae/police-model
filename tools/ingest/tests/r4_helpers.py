# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 워커 프로세스에서 늦게 import
"""계약 판 12 자기 시험(unit/test_r4_impl_selfcheck.py)이 워커 프로세스에서 부르는 묶음 함수 — 워커가 이름으로 불러야 해서 시험 모듈 밖에 둔다."""

from __future__ import annotations

import errno
from typing import Any


def chunk_fn(job: dict[str, Any]) -> dict[str, Any]:
    """job['mode'] 에 따라 성공하거나 실패하는 묶음 — 성공하면 빈 집계(영수증 본문)를 돌려준다. 파일은 job['out'] 에 쓴다."""
    mode = job.get("mode", "ok")
    if mode == "boom":
        raise RuntimeError("일부러 실패")
    if mode == "read":
        from pmodel_ingest.chunkerr import InputReadError

        raise InputReadError("원천을 읽지 못함")
    if mode == "enospc":
        raise OSError(errno.ENOSPC, "No space left on device")
    if mode == "eacces":
        raise OSError(errno.EACCES, "Permission denied")
    if mode == "amb":
        from pmodel_ingest.chunkerr import IdAmbiguous

        raise IdAmbiguous("모호")
    from pathlib import Path

    Path(job["out"]).write_bytes(b"x")
    return {"records": 1}
