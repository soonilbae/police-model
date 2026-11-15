# vendored from: packages/pmodel-gen/src/pmodel_gen/ledger.py
# sha256: 19c7c5372369a8922bdfa78135796ad906d54f0e3bcad5aa58467f134ee5c321
# SPDX-License-Identifier: Apache-2.0
"""호출 장부 — 열쇠·시드·캐시 조회·원응답 기록(생성 공통 §G4.3). 칸 실행기가 모델에 닿는 유일한 통로(§E2.2 `ledger`)."""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .canon import canonical, sha_hex
from .errors import AuthFailure, GenError, TransportFailure
from .request import call_key, http_body
from .transport import Engine


def seed_for(
    tool: str,
    base_seed: int,
    unit_id: str | None,
    assignment: str,
    attempt: int,
    cell: str,
    turn: int,
) -> int:
    """생성 공통 §G4.2 — 호출마다 시드(vLLM 요청별 seed)."""
    raw = f"gen:{tool}:{base_seed}:{unit_id}:{assignment}:{attempt}:{cell}:{turn}"
    return int(sha_hex(raw)[:8], 16)


@dataclass
class CallCtx:
    unit_id: str | None
    unit_key: str | None
    attempt: int
    cell: str
    assignment: str = ""


@dataclass
class CallResult:
    raw: dict[str, Any]
    record: dict[str, Any]
    source: str  # sent | partial | reuse


class CallLedger:
    """모델 호출 한 번이 단위 — 열쇠·시드·캐시 조회·원응답 기록(생성 공통 §G4.3). 에이전트 칸과 단일 호출 칸이 같은 `call()` 을 지남."""

    def __init__(
        self,
        engine: Engine,
        *,
        tool: str,
        base_seed: int,
        served_model: str,
        model_name: str,
        partial_dir: Path | None = None,
        reuse_calls: Mapping[str, Mapping[str, Any]] | None = None,
        abort_after: int = 20,
    ) -> None:
        self.engine, self.tool, self.base_seed = engine, tool, base_seed
        self.served_model, self.model_name = served_model, model_name
        self.partial_dir = partial_dir
        self.reuse = dict(reuse_calls or {})
        self.abort_after = abort_after
        self.records: list[dict[str, Any]] = []
        self.counts = Counter()  # sent · cached_partial · cached_reuse
        self.by_unit: dict[str | None, list[str]] = {}
        self._consec_fail = 0
        self._inflight: dict[str, asyncio.Future[CallResult]] = {}
        if partial_dir is not None:
            partial_dir.mkdir(parents=True, exist_ok=True)

    def _partial_path(self, key: str) -> Path | None:
        return (
            None
            if self.partial_dir is None
            else self.partial_dir / (key.split(":", 1)[-1] + ".json")
        )

    async def call(self, request: dict[str, Any], ctx: CallCtx, turn: int) -> CallResult:
        req = dict(request)
        req["seed"] = seed_for(
            self.tool, self.base_seed, ctx.unit_id, ctx.assignment, ctx.attempt, ctx.cell, turn
        )
        key = call_key(self.served_model, self.model_name, req)
        fut = self._inflight.get(key)
        if fut is not None:  # 같은 열쇠 호출이 동시에 날아가는 경우 — 한 번만 보냄
            return await fut
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self._inflight[key] = fut
        try:
            res = await self._call_uncached(key, req, ctx, turn)
            fut.set_result(res)
            return res
        except BaseException as e:
            fut.set_exception(e)
            fut.exception()  # 아무도 안 기다려도 경고 없이
            raise
        finally:
            self._inflight.pop(key, None)

    async def _call_uncached(
        self, key: str, req: dict[str, Any], ctx: CallCtx, turn: int
    ) -> CallResult:
        pp = self._partial_path(key)
        for src, rec in (("partial", self._read_partial(pp)), ("reuse", self.reuse.get(key))):
            if rec is not None:
                self.counts["cached_" + src] += 1
                return self._finish(
                    CallResult(rec["response"]["raw"], dict(rec), src),
                    ctx,
                    turn,
                    key,
                    remember=False,
                )
        if (
            self.engine.replay_only
        ):  # 장부 재생(§E2.5) — 캐시에 없으면 보내지 않고 첫 차이를 바로 가리키며 멈춤
            raise GenError(
                "replay_miss",
                f"기준 장부에 없는 호출입니다 — call_key={key} 칸={ctx.cell} 단위={ctx.unit_id} 시도={ctx.attempt} 차례={turn}",
                "replay.sent_zero",
            )
        t_start = round(time.time(), 3)
        try:
            res = await self.engine.chat(http_body(req))
        except (TransportFailure, AuthFailure):
            self._consec_fail += 1
            if self._consec_fail >= self.abort_after:
                raise GenError(
                    "endpoint_unavailable",
                    f"연속 전송 실패가 {self._consec_fail} 회 — 끝점에 닿지 못합니다",
                    "endpoint.reachable",
                ) from None
            raise
        self._consec_fail = 0
        self.counts["sent"] += 1
        rec = {
            "call_key": key,
            "unit_key": ctx.unit_key,
            "unit_id": ctx.unit_id,
            "attempt": ctx.attempt,
            "cell": ctx.cell,
            "turn": turn,
            "request": req,
            "response": {"raw": res.raw},
            "http": {"status": res.status, "tries": res.tries, "latency_ms": res.latency_ms},
            "t_start": t_start,
            "cached": False,
        }
        if pp is not None:
            tmp = pp.with_name(pp.name + f".{uuid.uuid4().hex}.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(canonical(rec))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, pp)
        return self._finish(CallResult(res.raw, rec, "sent"), ctx, turn, key, remember=True)

    @staticmethod
    def _read_partial(pp: Path | None) -> dict[str, Any] | None:
        if pp is None or not pp.is_file():
            return None
        try:
            return json.loads(pp.read_text(encoding="utf-8"))
        except ValueError:
            return None  # 깨진 기록은 없는 것으로(다시 보냄)

    def _finish(
        self, r: CallResult, ctx: CallCtx, turn: int, key: str, *, remember: bool
    ) -> CallResult:
        rec = dict(r.record)
        # 장부에 남는 줄 = 원래 호출의 기록(캐시로 재생해도 같은 바이트 — GN-04). 이번 실행의 맥락만 덮음.
        rec["unit_key"], rec["unit_id"], rec["attempt"], rec["cell"], rec["turn"] = (
            ctx.unit_key,
            ctx.unit_id,
            ctx.attempt,
            ctx.cell,
            turn,
        )
        rec["cached"] = False
        self.records.append(rec)
        self.by_unit.setdefault(ctx.unit_id, []).append(key)
        return CallResult(r.raw, rec, r.source)
