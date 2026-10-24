# SPDX-License-Identifier: Apache-2.0
# 사본: packages/pmodel-core/src/pmodel_core/partial.py 의 규칙(spine.md §5.4 ③) — 도구는 spine 을 import 하지 않으므로 같은 규칙을 둔다.
"""부분 산출물 `<output>/_partial/<key hex>/<단계>/`(spine.md §5.4 ③) — stdlib 만(사본 가능). 순서가 규약: 청크 `.tmp` → fsync →
`os.replace` → **그 뒤에** receipt. 건너뛴 이름이 `resumed_from()` 재료(ingest `register.Partial` 과 같은 규칙)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

#: 다른 프로세스의 started receipt 를 「아직 잡고 있음」으로 보는 시간(D2-0044 「30분 claim」, 설계 고정값).
CLAIM_TIMEOUT_S = 1800
PARTIAL_DIR = "_partial"


class ClaimedElsewhere(RuntimeError):  # noqa: N818 — 이름은 계약(spine.md §5.1)
    """다른 살아 있는 프로세스가 그 청크를 잡고 있다(도구가 끝 코드를 정함)."""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _alive(pid: Any) -> bool:
    try:
        return type(pid) is int and pid > 0 and os.kill(pid, 0) is None
    except ProcessLookupError:
        return False
    except PermissionError:  # 살아 있는데 남의 것
        return True


def _atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class Partial:
    def __init__(self, output_dir: Path, derivation_key: str, stage: str) -> None:
        hexkey = derivation_key.split(":", 1)[-1]
        if (
            not hexkey
            or any(c not in "0123456789abcdef" for c in hexkey)
            or not stage
            or "/" in stage
        ):
            raise ValueError(
                f"부분 산출물 자리를 만들 수 없다: key={derivation_key!r}, stage={stage!r}"
            )
        self.root = Path(output_dir) / PARTIAL_DIR / hexkey
        self.dir = self.root / stage
        self.dir.mkdir(parents=True, exist_ok=True)
        self.resumed: list[str] = []

    def receipt_path(self, name: str) -> Path:
        return self.dir / f"{name}.receipt.json"

    def _read(self, name: str) -> dict[str, Any] | None:
        try:
            r = json.loads(self.receipt_path(name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return r if isinstance(r, dict) else None

    def _write(
        self, name: str, status: str, sig: str, files: list[str], **extra: Any
    ) -> dict[str, Any]:
        prev = self._read(name) or {}
        r = {
            "status": status,
            "sig": sig,
            "claim_owner": os.getpid(),
            "started_at": prev.get("started_at") if status != "started" else _now(),
            "finished_at": None if status == "started" else _now(),
            "files": files,
            **extra,
        }
        _atomic(
            self.receipt_path(name),
            json.dumps(r, ensure_ascii=False, sort_keys=True).encode("utf-8"),
        )
        return r

    def write_file(self, fname: str, data: bytes) -> Path:
        """청크 파일 하나를 `<이름>.tmp` → fsync → rename 으로 쓴다(receipt 보다 먼저)."""
        p = self.dir / fname
        _atomic(p, data)
        return p

    def claim(self, name: str, sig: str) -> None:
        r = self._read(name)
        if (
            r is not None
            and r.get("status") == "started"
            and r.get("claim_owner") != os.getpid()
            and _alive(r.get("claim_owner"))
            and time.time() - float(r.get("claimed_epoch", 0)) < CLAIM_TIMEOUT_S
        ):
            raise ClaimedElsewhere(
                f"청크 {name} 를 프로세스 {r['claim_owner']} 가 잡고 있다({r.get('started_at')}부터, "
                f"{CLAIM_TIMEOUT_S}초 안) — 그 실행이 끝나기를 기다린다"
            )
        self._write(name, "started", sig, [], claimed_epoch=time.time())

    def done(
        self, name: str, sig: str, verify: Callable[[dict[str, Any]], bool] | None = None
    ) -> dict[str, Any] | None:
        r = self._read(name)
        if r is None or r.get("status") != "completed" or r.get("sig") != sig:
            return None
        files = r.get("files")
        if not isinstance(files, list) or not all(
            isinstance(f, str) and (self.dir / f).is_file() for f in files
        ):
            return None
        if verify is not None and not verify(r):
            return None
        self.resumed.append(name)
        return r

    def complete(
        self, name: str, sig: str, body: dict[str, Any], files: list[str]
    ) -> dict[str, Any]:
        for f in files:
            p = self.dir / f
            with open(
                p, "rb"
            ) as fh:  # 없으면 여기서 멈춘다 — files 가 빠진 completed receipt 를 쓰지 않음
                os.fsync(fh.fileno())
        if clash := sorted(
            set(body) & {"status", "sig", "claim_owner", "started_at", "finished_at", "files"}
        ):
            raise ValueError(f"receipt body 가 예약 키를 덮는다: {clash}")
        return self._write(name, "completed", sig, list(files), **body)

    def fail(self, name: str, sig: str, error: str) -> None:
        self._write(name, "failed", sig, [], error=str(error))


def resumed_from(p: Partial) -> str | None:
    """이번 실행에서 건너뛴 receipt 이름의 정렬 목록 `\\n` 이음의 sha256 — 없으면 None(manifest resumed_from, 정체성 밖)."""
    if not p.resumed:
        return None
    return "sha256:" + hashlib.sha256("\n".join(sorted(p.resumed)).encode("utf-8")).hexdigest()


def cleanup(output_dir: Path, derivation_key: str) -> bool:
    """그 키의 산출물을 모두 commit(·keyindex.record)한 **뒤에** 도구가 부른다 — `_partial/<key hex>/` 를 지움(실패·중단 실행은 남김).
    지우지 못하면 False(경고 한 줄은 호출자 — 산출물은 이미 완성)."""
    if not (h := derivation_key.split(":", 1)[-1]) or set(h) - set("0123456789abcdef"):
        raise ValueError(f"derivation_key 가 아니다: {derivation_key!r}")
    try:
        d = Path(output_dir) / PARTIAL_DIR / h
        shutil.rmtree(d)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return True
