# SPDX-License-Identifier: Apache-2.0
"""실행 기록 비용 줄 `rg-runcost-1`(respgen.md §35.15 「누적 GPU 초」 ⓒ · §35.17 ⑤ 〔113703Z ②〕 — R-qg 보강 2).

판 5 qgen·qverify·qanswer 가 끝날 때(성공 · 사후 검사 실패 · 실행 중 실패 모두 — 시작 전 검사 실패는 쓴 것이 없어 줄 없음) **그 시도에서 실제로 쓴 비용**을
표준 출력 마지막 줄 JSON 한 줄로 낸다. spine 은 도구의 표준 출력·오류를 `output/_runs/<단계>/<run>/attempt_N/stdout.log` 에 받으므로(도구는
attempt 폴더를 모름) 그 파일의 마지막 줄이 이 시도의 비용 기록이다 — 조율자가 재실행·실패 실행의 GPU 초를 장부 「단계별 실행 목록」에 옮긴다.

줄 꼴: `{"respgen.attempt_cost": {rule, command, state, exit_code, error_type, cached, outputs, attempt{…}, resumed{…}, own}}`
  (〔R-vx · §35.34 ⑤〕 gcp 끝점 run 만 칸 transport{n_429, n_5xx, n_4xx, n_connect, n_exhausted, n_auth_refresh} 을 더함 — bearer run 의 줄은 그대로)
- attempt = 이 시도에서 실제로 쓴 것: gpu_seconds(엔진마다 뜬 때 → 닫힌 때의 합 — qverify 는 0.0) · engines(뜬 엔진 수) ·
  gen_calls·gen_tokens{in, out}(31B — 엔진에 보낸 것만, prompt_too_long 제외) · verify_calls·verify_tokens{in, out, reasoning}(끝점 — 장부 줄) ·
  probe_calls(형식 사전 점검 — 장부 밖) · groups{gen|verify: {dispatched, returned, recorded, resumed}}(덩이 수) ·
  complete(보낸 덩이가 모두 돌아와 부분 산출 장부에 적힘 = 이 줄의 호출 수가 그 시도의 장부 줄 수와 같음 — 아니면 이 줄의 값은 **하한**).
- resumed = 앞 시도가 이미 쓰고 이 시도가 부분 산출에서 이어 받은 호출(이 시도의 비용 아님 — 겹셈 방지용 표시).
- own = 산출 measure `respgen.<명령>.cost.own`(이어 받은 덩이 포함 — 산출 머리 기준, 성공·사후 검사 실패 때만 · 실행 중 실패면 null).
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterable, Mapping
from typing import Any

RULE = "rg-runcost-1"
MARK = "respgen.attempt_cost"
COMMANDS = ("qgen", "qverify", "qanswer")


class _Side:
    def __init__(self) -> None:
        self.dispatched = self.returned = self.recorded = self.resumed = 0
        self.calls = self.calls_resumed = 0
        self.tin = self.tout = 0
        self.reasoning: int | None = None

    def groups(self) -> dict[str, int]:
        return {
            "dispatched": self.dispatched,
            "returned": self.returned,
            "recorded": self.recorded,
            "resumed": self.resumed,
        }


class Attempt:
    """한 프로세스 = 한 시도. 덩이 일꾼(스레드)이 함께 적으므로 자물쇠 하나."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.command: str | None = None
        self.gen, self.verify = _Side(), _Side()
        self.probe_calls = 0
        self.up: list[float] = []  # 엔진이 뜬 시각(monotonic)
        self.down: list[float] = []  # 엔진이 닫힌 시각
        self.engine_seconds: list[float] | None = (
            None  # 일꾼이 직접 더하는 엔진별 초(qanswer — selfrun.run_chunks)
        )
        self.own: dict[str, Any] | None = None
        self.state: str | None = None
        self.error_type: str | None = None
        self.outputs: dict[str, Any] | None = None
        self.cached = False
        self.transport: dict[str, int] | None = None  # 끝점 전송 수(gcp 끝점 run 만 — §35.34 ⑤ · served_auth.GcpClient 가 채움)

    # ── 엔진 ──
    def engine_up(self) -> None:
        with self.lock:
            self.up.append(time.monotonic())

    def engines_down(self) -> None:
        """뜬 엔진을 모두 닫은 때(qgen EnginePool.close_all) — 아직 안 닫힌 엔진 수만큼 닫힌 시각을 적음."""
        with self.lock:
            now = time.monotonic()
            self.down += [now] * (len(self.up) - len(self.down))

    def gpu(self) -> tuple[float, int]:
        with self.lock:
            if self.engine_seconds is not None:
                return round(sum(self.engine_seconds), 3), len(self.engine_seconds)
            now = time.monotonic()
            ends = self.down + [now] * (len(self.up) - len(self.down))
            return round(sum(e - s for s, e in zip(self.up, ends, strict=True)), 3), len(self.up)

    # ── 31B 생성 덩이 ──
    def gen_dispatch(self) -> None:
        with self.lock:
            self.gen.dispatched += 1

    def gen_returned(self, rows: Iterable[Mapping[str, Any]]) -> None:
        sent = [x for x in rows if not x.get("skipped")]
        with self.lock:
            self.gen.returned += 1
            self.gen.calls += len(sent)
            self.gen.tin += sum(int(x.get("prompt_tokens") or 0) for x in sent)
            self.gen.tout += sum(int(x.get("n_tokens") or 0) for x in sent)

    def gen_recorded(self) -> None:
        with self.lock:
            self.gen.recorded += 1

    def gen_resumed(self, rows: Iterable[Mapping[str, Any]]) -> None:
        sent = [x for x in rows if not x.get("skipped")]
        with self.lock:
            self.gen.resumed += 1
            self.gen.calls_resumed += len(sent)

    # ── 끝점 덩이 ──
    def verify_dispatch(self) -> None:
        with self.lock:
            self.verify.dispatched += 1

    def verify_returned(self, rows: Iterable[Mapping[str, Any]]) -> None:
        rows = list(rows)
        us = [x.get("usage") or {} for x in rows]
        rt = [u.get("reasoning_tokens") for u in us if u.get("reasoning_tokens") is not None]
        with self.lock:
            self.verify.returned += 1
            self.verify.calls += len(rows)
            self.verify.tin += sum(int(u.get("prompt_tokens") or 0) for u in us)
            self.verify.tout += sum(int(u.get("completion_tokens") or 0) for u in us)
            if rt:
                self.verify.reasoning = (self.verify.reasoning or 0) + sum(int(x) for x in rt)

    def verify_recorded(self) -> None:
        with self.lock:
            self.verify.recorded += 1

    def verify_resumed(self, rows: Iterable[Mapping[str, Any]]) -> None:
        n = len(list(rows))
        with self.lock:
            self.verify.resumed += 1
            self.verify.calls_resumed += n

    def probe(self) -> None:
        with self.lock:
            self.probe_calls += 1

    # ── 끝 ──
    def line(self, exit_code: int) -> str:
        gpu_s, engines = self.gpu()
        g, v = self.gen, self.verify
        sides = {"gen": g, "verify": v}
        complete = all(s.dispatched == s.returned == s.recorded for s in sides.values())
        doc = {
            "rule": RULE,
            "command": self.command,
            "state": self.state or ("completed" if exit_code == 0 else "failed"),
            "exit_code": int(exit_code),
            "error_type": self.error_type,
            "cached": self.cached,
            "outputs": self.outputs,
            "attempt": {
                "gpu_seconds": gpu_s,
                "engines": engines,
                "gen_calls": g.calls,
                "gen_tokens": {"in": g.tin, "out": g.tout},
                "verify_calls": v.calls,
                "verify_tokens": {"in": v.tin, "out": v.tout, "reasoning": v.reasoning},
                "probe_calls": self.probe_calls,
                "groups": {k: s.groups() for k, s in sides.items()},
                "complete": complete,
            },
            "resumed": {"gen_calls": g.calls_resumed, "verify_calls": v.calls_resumed},
            "own": self.own,
        }
        if self.transport is not None:  # gcp 끝점 run 만(내용 밖 — 동시 상한 32 대 64 비교 재료) · bearer run 의 줄은 그대로
            with self.lock:
                doc["transport"] = dict(self.transport)
        return json.dumps({MARK: doc}, ensure_ascii=False, sort_keys=True)


#: 이 프로세스의 시도 기록(판 5 세 명령만 begin — 다른 명령에서는 갈고리가 적기만 하고 줄을 내지 않음)
ATTEMPT = Attempt()


def begin(command: str) -> Attempt:
    ATTEMPT.command = command
    return ATTEMPT


def set_own(cost_measure: Mapping[str, Any] | None) -> None:
    """measure respgen.<명령>.cost 를 받아 own 칸(그 산출의 own — 이어 받은 덩이 포함)을 적음."""
    if cost_measure is not None:
        ATTEMPT.own = dict(cost_measure.get("own") or {}) or None


def parse(stdout_text: str) -> dict[str, Any] | None:
    """stdout.log 글 → 마지막 비용 줄(없으면 None) — 조율자·시험이 읽는 쪽."""
    for ln in reversed(stdout_text.splitlines()):
        s = ln.strip()
        if s.startswith("{") and MARK in s:
            try:
                d = json.loads(s)
            except ValueError:
                continue
            if isinstance(d, dict) and isinstance(d.get(MARK), dict):
                return d[MARK]
    return None
