# vendored from: packages/pmodel-gen/src/pmodel_gen/transport.py
# sha256: d19a9573501426f13c55a455dc87cc609892b6b035a6e81261073a8051e50672
# SPDX-License-Identifier: Apache-2.0
"""실행 엔진 — `openai_http`(HttpEngine)·`replay`(ReplayEngine, §E2.5). 네트워크를 쓰는 곳은 HttpEngine 뿐(§E2.2 `transport`)."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .canon import canonical, sha_hex
from .endpoint import EndpointInfo
from .errors import AuthFailure, GenError, TransportFailure


@dataclass
class EngineResult:
    raw: dict[str, Any]
    status: int
    tries: int
    latency_ms: list[float]


class Engine:
    name = "engine"
    version = "0"
    #: 참이면 이 엔진은 모델에 아무것도 보내지 않는다 — 호출 장부가 캐시에 없는 열쇠를 만나면 보내기 전에 `replay_miss` 로 멈춤(§E2.5)
    replay_only = False

    async def chat(self, body: dict[str, Any]) -> EngineResult:  # pragma: no cover - 인터페이스
        raise NotImplementedError

    async def get_json(self, path: str) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError

    def models_fingerprint(self, models: Mapping[str, Any]) -> str:
        """끝점 0번 검사의 `models_sha256` — 실제 끝점은 `/v1/models` 본문의 지문. 장부 재생 엔진은 기준 장부가 적은 값을 그대로 돌려준다."""
        return sha_hex(canonical(models))

    async def close(self) -> None:
        return None


class Transport(Protocol):
    """전송 추상(엔진 설계 §E2.3) — 호출 장부가 모델에 닿는 유일한 길. `Engine` 의 하위 클래스(http·fake·replay)가 이 꼴을 채우고, 시험·새 구현은 이 꼴만 채우면 된다.

    `name`·`version` 은 레코드 `gen.engine{name, version}` 에 든다. `replay_only` 가 참이면 호출 장부가 캐시에 없는 열쇠를 보내기 전에 `replay_miss` 로 멈춘다."""

    name: str
    version: str
    replay_only: bool

    async def chat(self, body: dict[str, Any]) -> EngineResult: ...

    async def get_json(self, path: str) -> dict[str, Any]: ...

    def models_fingerprint(self, models: Mapping[str, Any]) -> str: ...

    async def close(self) -> None: ...


class ReplayEngine(Engine):
    """장부 재생 엔진(§E2.5) — 네트워크 연결 0, 모델 호출 0. 호출은 전부 `reuse`(기준 장부)에서 열쇠로 돌려받고, 열쇠가 맞지 않으면 즉시 `replay_miss`.

    끝점 사실은 기준 장부 `units.json` 이 적은 값(`endpoint`·`judge_model.endpoint`)을 그대로 돌려준다 — env 의 끝점 표·`/v1/models`·`/version` 은 읽지 않는다.
    서빙 이름·최대 길이도 그 값이라 호출 열쇠(서빙 이름 포함)가 기준 장부와 같다."""

    name = "replay"
    version = "replay-1"
    replay_only = True

    def __init__(self, facts: Mapping[str, Any], *, served_model: str) -> None:
        self.facts = dict(facts)
        self.served_model = served_model

    async def get_json(self, path: str) -> dict[str, Any]:
        if path.rstrip("/").endswith("models"):
            return {
                "data": [
                    {"id": self.served_model, "max_model_len": self.facts.get("max_model_len")}
                ]
            }
        return {"version": "replay"}

    def models_fingerprint(self, models: Mapping[str, Any]) -> str:
        v = self.facts.get("models_sha256")
        return str(v) if v else super().models_fingerprint(models)

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        raise GenError(
            "replay_miss",
            "장부 재생 엔진은 모델에 보내지 않습니다 — 기준 장부에 없는 호출입니다",
            "replay.sent_zero",
        )


@dataclass(frozen=True)
class ReplaySetup:
    """기준 장부(`reuse`)에서 읽은 재생 설정 — 생성 역할 끝점·엔진, 있으면 판정 역할 끝점·엔진, 기준 장부의 동시성(측정값 대조용)."""

    endpoint: EndpointInfo
    engine: ReplayEngine
    judge_endpoint: EndpointInfo | None
    judge_engine: ReplayEngine | None
    replayed_from: str | None


def replay_setup(
    reuse_dir: Path, *, want_judge: bool, replayed_from: str | None = None
) -> ReplaySetup:
    """기준 장부 폴더의 `units.json`(끝점 사실·서빙 이름)과 `measures.json`(동시성)을 읽어 재생 엔진을 짓는다(§E2.5 — env 는 읽지 않음).

    기준 장부에 끝점 사실이 없으면(옛 판) `replay_needs_reuse`."""

    def need(why: str) -> GenError:
        return GenError(
            "replay_needs_reuse",
            f"기준 장부({reuse_dir.name})의 units.json 에 {why} — 재생할 수 없는 옛 판 장부입니다",
            "replay.reuse_present",
        )

    try:
        uj = json.loads((reuse_dir / "units.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise need("읽을 수 있는 units.json 이 없습니다") from e
    gen = uj.get("endpoint")
    served = (uj.get("model") or {}).get("served_model")
    if not isinstance(gen, dict) or not served or gen.get("max_model_len") is None:
        raise need("endpoint 사실(served_model·max_model_len)이 없습니다")
    conc = 8
    try:
        ms = json.loads((reuse_dir / "measures.json").read_text(encoding="utf-8"))
        conc = int(next(v for k, v in ms.items() if k.endswith(".throughput"))["max_concurrency"])
    except (OSError, ValueError, StopIteration, KeyError, TypeError):
        pass
    ep = EndpointInfo("replay://", "", str(served), int(gen["max_model_len"]), max(conc, 1))
    jep: EndpointInfo | None = None
    jeng: ReplayEngine | None = None
    if want_judge:
        jm = uj.get("judge_model") or {}
        jf, jserved = jm.get("endpoint"), jm.get("served_model")
        if not isinstance(jf, dict) or not jserved or jf.get("max_model_len") is None:
            raise need("judge_model.endpoint 사실(served_model·max_model_len)이 없습니다")
        jep = EndpointInfo("replay://", "", str(jserved), int(jf["max_model_len"]), max(conc, 1))
        jeng = ReplayEngine(jf, served_model=jep.model)
    return ReplaySetup(ep, ReplayEngine(gen, served_model=ep.model), jep, jeng, replayed_from)


class HttpEngine(Engine):
    """원격 OpenAI 호환 끝점(`/v1/chat/completions`) — 끝점마다 세마포어·시간 초과·같은 호출 그대로 재요청(대기 2·4·8초)."""

    name = "openai_http"

    def __init__(
        self,
        endpoint: EndpointInfo,
        *,
        http_retries: int = 3,
        transport: Any = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        import httpx  # noqa: PLC0415 — 쓰는 곳에서만

        self.endpoint = endpoint
        self.http_retries = http_retries
        self._sem = asyncio.Semaphore(endpoint.max_concurrency)
        self._sleep = sleep or asyncio.sleep
        self.version = f"httpx-{httpx.__version__}"
        headers = {"Content-Type": "application/json"}
        if endpoint.key:
            headers["Authorization"] = f"Bearer {endpoint.key}"
        self._client = httpx.AsyncClient(
            base_url=endpoint.url.rstrip("/") + "/",
            headers=headers,
            timeout=endpoint.timeout_s,
            transport=transport,
            trust_env=False,  # 끝점 하나만 — 환경의 HTTP(S)_PROXY 를 따르지 않음(network.endpoint_only)
        )

    async def get_json(self, path: str) -> dict[str, Any]:
        r = await self._client.get(path.lstrip("/"))
        r.raise_for_status()
        return r.json()

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        import httpx  # noqa: PLC0415

        lat: list[float] = []
        last = ""
        for k in range(self.http_retries + 1):
            t0 = time.monotonic()
            try:
                async with self._sem:
                    r = await self._client.post("chat/completions", json=body)
                lat.append(round((time.monotonic() - t0) * 1000, 1))
            except (httpx.TimeoutException, httpx.TransportError) as e:
                lat.append(round((time.monotonic() - t0) * 1000, 1))
                last = f"{type(e).__name__}"
            else:
                if r.status_code == 200:
                    return EngineResult(raw=r.json(), status=200, tries=k + 1, latency_ms=lat)
                if r.status_code in (401, 403):
                    raise AuthFailure(f"HTTP {r.status_code}")
                if r.status_code in (400, 404, 422):
                    raise TransportFailure("http_4xx", f"HTTP {r.status_code}", r.status_code)
                last = f"HTTP {r.status_code}"
                if not (r.status_code == 429 or 500 <= r.status_code <= 504):
                    raise TransportFailure("http_4xx", last, r.status_code)
            if k < self.http_retries:
                await self._sleep(2 ** (k + 1))
        raise TransportFailure("transport", f"전송 재요청 소진({last})")

    async def close(self) -> None:
        await self._client.aclose()
