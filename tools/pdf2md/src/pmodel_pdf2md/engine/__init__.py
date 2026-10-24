# SPDX-License-Identifier: Apache-2.0
"""엔진 자리(docs/tools/pdf2md.md §3.3) — 레지스트리·작업자 풀·재시도/쪽 격리·캐시를 엔진 둘(mineru·fake)이 함께 쓴다.

쓰는 법(묶음 B 의 run.py):

    eng = get_engine("fake" | "mineru")
    ctx = EngineContext(tier=..., seed=..., workdir=<work>/pdf2md, repo_root=<저장소>, cache_dir=<work>/pdf2md/engine_cache,
                        engine_version=params.engine_version, redact={"<corpus>": corpus_dir, ...})
    with eng.open(ctx) as s:          # mineru 면 여기서 네트워크 없는 이름공간·VLM 서버·워커가 뜸
        for outcome in s.run_many(jobs):   # 끝나는 차례로(작업 순서와 다를 수 있음 — job_id 로 맞춤)
            ...
        s.run_context  # 실제 구성(워커 수·스레드·GPU·이름공간 방식) → logs/run_context.json

재시도·격리(§3.3.4): 시도 1 = 남은 쪽 전부를 워커 하나에, 시간 상한 = 도구 상수 deadline_s(쪽 수). 실패·초과면 그 워커를 프로세스
그룹째 죽이고 시도 2 = 남은 쪽을 RETRY_RANGE 쪽씩 나눠 **새 워커**에. 실패한 범위의 쪽만 engine_failed. 모든 범위가 실패하면 파일째
실패(engine_error:<종류> | engine_timeout). 자동 재시도는 이것 하나뿐(D2-0043).

엔진 패키지(mineru·torch·vllm)는 이 패키지에서 import 하지 않는다 — mineru 워커는 엔진 환경 파이썬이 `engine/worker.py` 를 단독으로 돌림.
"""

from __future__ import annotations

import contextlib
import importlib
import json
import os
import selectors
import signal
import subprocess
import time
from collections import deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..model import EngineFailure, EngineJob, EngineOutcome, EngineResult
from .cache import EngineCache, cache_key

# ───────────────────────────── 도구 상수(계약 §3 표 — 파일럿 뒤 다시 정함) ─────────────────────────────

DEADLINE_BASE_S = 60.0
DEADLINE_PER_PAGE_S = 2.0
DEADLINE_CAP_S = 3600.0
RETRY_RANGE = 30  # 시도 2 의 쪽 범위
WORKER_START_TIMEOUT_S = (
    900.0  # 워커가 「준비」를 알릴 때까지(모델 적재) — 넘으면 엔진 환경 문제로 멈춤
)
LOG_HEAD, LOG_TAIL = 60, 40  # 실패 기록에 남기는 엔진 출력 앞·뒤 줄 수(v1 I3)

ENGINES = {
    "mineru": "pmodel_pdf2md.engine.mineru:MinerUEngine",
    "fake": "pmodel_pdf2md.engine.fake:FakeEngine",
}


def deadline_s(n_pages: int) -> float:
    """시도 하나의 시간 상한 = 60 초 + 쪽당 2 초, 최대 3,600 초(계약 §3 도구 상수)."""
    return min(DEADLINE_BASE_S + DEADLINE_PER_PAGE_S * n_pages, DEADLINE_CAP_S)


class EngineStartError(RuntimeError):
    """워커·서버가 뜨지 않음(엔진 환경 결함 — 데이터 실패가 아니므로 실행을 멈춤). message 에 절대경로 없음."""


def get_engine(name: str) -> Engine:
    """레지스트리에서 엔진을 지연 import 로(D2-0042)."""
    if name not in ENGINES:
        raise KeyError(f"엔진 {name!r} 없음(있는 것: {sorted(ENGINES)})")
    mod, cls = ENGINES[name].split(":")
    return getattr(importlib.import_module(mod), cls)()


@dataclass
class EngineContext:
    tier: str
    seed: int
    workdir: Path  # 엔진 작업 자리(<work_dir>/pdf2md) — 워커 로그·결과 임시 파일
    repo_root: Path  # 저장소 뿌리(엔진 환경·lock·가중치·mineru.env 자리)
    cache_dir: Path | None = None  # None = 캐시 안 씀
    engine_version: str | None = None  # mineru 판(envcheck 가 먼저 대조)
    engine_python: str | None = (
        None  # None 이면 env PMODEL_PDF2MD_ENGINE_PYTHON 또는 <repo>/envs/extract-gpu/bin/python
    )
    max_workers: int | None = None  # None 이면 엔진이 정함(§3.3.3)
    redact: dict[str, str] = field(default_factory=dict)  # 로그의 절대경로 → 자리 표시(<corpus> 등)


# ───────────────────────────── 작업자 풀 ─────────────────────────────


@dataclass
class WorkerSpec:
    argv: list[str]
    env: dict[str, str]
    cwd: str
    label: str = ""  # 구성 기록용(gpu0 · cpu …)


@dataclass
class Task:
    tid: str
    pdf: str
    file_sha256: str
    pages: list[int]
    attempt: int
    deadline: float
    fresh: bool = False  # 새 워커에서(시도 2)
    out: str = ""


@dataclass
class TaskResult:
    tid: str
    ok: bool
    kind: str  # ok · timeout · crash · oom · error:<예외 이름>
    seconds: float
    out: str = ""
    error: str = ""
    log_lines: list[str] = field(default_factory=list)


class _Worker:
    def __init__(self, spec: WorkerSpec, log_path: Path):
        self.spec = spec
        self.log_path = log_path
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log = log_path.open("ab")
        self.p = subprocess.Popen(
            spec.argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            env=spec.env,
            cwd=spec.cwd,
            start_new_session=True,
        )
        os.set_blocking(self.p.stdout.fileno(), False)  # type: ignore[union-attr]
        self.buf = b""
        self.ready = False
        self.started = time.monotonic()
        self.task: Task | None = None
        self.t0 = 0.0
        self.log_off = 0
        self.ntasks = 0

    def send(self, obj: dict[str, Any]) -> None:
        assert self.p.stdin is not None
        self.p.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def lines(self) -> tuple[list[dict[str, Any]], bool]:
        """읽을 수 있는 줄 전부와 EOF 여부."""
        eof = False
        while True:
            try:
                chunk = os.read(self.p.stdout.fileno(), 1 << 16)  # type: ignore[union-attr]
            except BlockingIOError:
                break
            if not chunk:
                eof = True
                break
            self.buf += chunk
        out = []
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue  # 워커가 stdout 에 흘린 잡문(라이브러리 출력) — 무시
        return out, eof

    def kill(self) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self.p.pid, signal.SIGKILL)
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.p.wait(timeout=10)
        for s in (self.p.stdin, self.p.stdout):
            try:
                if s:
                    s.close()
            except OSError:
                pass
        self.log.close()

    def log_since(self, off: int) -> list[str]:
        try:
            with self.log_path.open("rb") as fh:
                fh.seek(off)
                return fh.read().decode("utf-8", "replace").replace("\r", "\n").splitlines()
        except OSError:
            return []


def head_tail(lines: list[str], head: int = LOG_HEAD, tail: int = LOG_TAIL) -> list[str]:
    lines = [ln for ln in lines if ln.strip()]
    if len(lines) <= head + tail:
        return lines
    return lines[:head] + lines[-tail:]  # 정확히 앞 head 줄 + 뒤 tail 줄(계약 §3.3.4 ③)


class Pool:
    """워커 프로세스 N 개(슬롯마다 WorkerSpec 하나). 줄 단위 JSON 규약:
    워커 → {"ready": true, "versions": {...}} 한 번, 그 뒤 작업마다 {"tid", "ok", "kind"?, "error"?, "log"?: [줄]}.
    작업 → {"tid", "pdf", "file_sha256", "pages": [1부터], "attempt", "out"}(결과 EngineResult JSON 을 out 에 씀)."""

    def __init__(
        self, specs: list[WorkerSpec], log_dir: Path, redact: dict[str, str] | None = None
    ):
        if not specs:
            raise ValueError("워커 0개")
        self.specs = specs
        self.log_dir = log_dir
        self.redact = redact or {}
        self.slots: list[_Worker | None] = [None] * len(specs)
        self.queue: deque[Task] = deque()
        self.done: list[TaskResult] = []
        self.spawned = 0
        self.versions: dict[str, Any] | None = None

    # 공개 ──
    def submit(self, task: Task) -> None:
        self.queue.append(task)

    def busy(self) -> int:
        return sum(1 for w in self.slots if w is not None and w.task is not None) + len(self.queue)

    def poll(self, timeout: float = 0.5) -> list[TaskResult]:
        self._assign()
        live = [w for w in self.slots if w is not None]
        if live:
            sel = selectors.DefaultSelector()
            for w in live:
                with contextlib.suppress(ValueError, KeyError):
                    sel.register(w.p.stdout, selectors.EVENT_READ, w)  # type: ignore[arg-type]
            sel.select(timeout)
            sel.close()
        else:
            time.sleep(min(timeout, 0.05))
        now = time.monotonic()
        for i, w in enumerate(self.slots):
            if w is None:
                continue
            msgs, eof = w.lines()
            for m in msgs:
                if m.get("ready"):
                    w.ready = True
                    if self.versions is None:
                        self.versions = m.get("versions") or {}
                    continue
                if w.task is not None and m.get("tid") == w.task.tid:
                    self._finish(
                        w,
                        ok=bool(m.get("ok")),
                        kind=m.get("kind") or ("ok" if m.get("ok") else "error:?"),
                        error=m.get("error", ""),
                        lines=m.get("log") or [],
                    )
            if eof or w.p.poll() is not None:
                if not w.ready:
                    tail = head_tail(w.log_since(0), 20, 40)
                    w.kill()
                    self.slots[i] = None
                    raise EngineStartError(
                        "엔진 워커가 준비 전에 끝남: " + " | ".join(self._red(tail))[-1500:]
                    )
                if w.task is not None:
                    self._finish(
                        w,
                        ok=False,
                        kind="crash",
                        error=f"워커 종료 코드 {w.p.poll()}",
                        lines=w.log_since(w.log_off),
                    )
                w.kill()
                self.slots[i] = None
                continue
            if not w.ready and now - w.started > WORKER_START_TIMEOUT_S:
                tail = head_tail(w.log_since(0), 20, 40)
                w.kill()
                self.slots[i] = None
                raise EngineStartError(
                    f"엔진 워커가 {WORKER_START_TIMEOUT_S:.0f}초 안에 준비되지 않음: "
                    + " | ".join(self._red(tail))[-1500:]
                )
            if w.task is not None and now - w.t0 > w.task.deadline:
                lines = w.log_since(w.log_off)
                t = w.task
                w.kill()
                self.slots[i] = None
                self.done.append(
                    TaskResult(
                        t.tid,
                        False,
                        "timeout",
                        round(now - w.t0, 3),
                        t.out,
                        f"시간 상한 {t.deadline:.0f}초 초과",
                        self._red(head_tail(lines)),
                    )
                )
        out, self.done = self.done, []
        return out

    def warm(self, timeout: float = WORKER_START_TIMEOUT_S) -> None:
        """모든 슬롯의 워커를 띄우고 준비될 때까지 기다림(판 정보를 먼저 얻으려고)."""
        for i in range(len(self.slots)):
            if self.slots[i] is None:
                self.slots[i] = self._spawn(i)
        t0 = time.monotonic()
        while not all(w is not None and w.ready for w in self.slots):
            self.poll(0.5)
            if time.monotonic() - t0 > timeout:
                raise EngineStartError("엔진 워커 준비 시간 초과")

    def close(self) -> None:
        for i, w in enumerate(self.slots):
            if w is not None:
                try:
                    if w.p.stdin:
                        w.p.stdin.close()
                except OSError:
                    pass
                with contextlib.suppress(subprocess.TimeoutExpired):
                    w.p.wait(timeout=5)
                w.kill()
                self.slots[i] = None

    # 내부 ──
    def _red(self, lines: list[str]) -> list[str]:
        out = []
        for ln in lines:
            for ph, path in sorted(self.redact.items(), key=lambda kv: -len(kv[1])):
                if path:
                    ln = ln.replace(path, ph)
            out.append(ln[:500])
        return out

    def _spawn(self, i: int) -> _Worker:
        self.spawned += 1
        spec = self.specs[i]
        return _Worker(spec, self.log_dir / f"worker{i:02d}-{self.spawned:04d}.log")

    def _assign(self) -> None:
        starting = sum(1 for w in self.slots if w is not None and not w.ready)
        for i in range(len(self.slots)):
            if not self.queue:
                return
            w = self.slots[i]
            if w is not None and (w.task is not None or not w.ready):
                continue
            task = self.queue[0]
            if w is not None and task.fresh and w.ntasks > 0:
                w.kill()
                w = self.slots[i] = None
            if w is None:
                if starting < len(
                    self.queue
                ):  # 기다리는 작업 수만큼만 새로 띄움(작업 1개에 워커 64개를 띄우지 않게)
                    self.slots[i] = self._spawn(i)
                    starting += 1
                continue  # 준비되면 다음 poll 에서 받음
            self.queue.popleft()
            w.task = task
            w.t0 = time.monotonic()
            try:
                w.log.flush()
                w.log_off = w.log_path.stat().st_size
            except OSError:
                w.log_off = 0
            w.ntasks += 1
            with contextlib.suppress(
                BrokenPipeError, OSError
            ):  # 실패하면 다음 poll 이 EOF 로 crash 를 적음
                w.send(
                    {
                        "tid": task.tid,
                        "pdf": task.pdf,
                        "file_sha256": task.file_sha256,
                        "pages": task.pages,
                        "attempt": task.attempt,
                        "out": task.out,
                    }
                )

    def _finish(self, w: _Worker, *, ok: bool, kind: str, error: str, lines: list[str]) -> None:
        t = w.task
        assert t is not None
        if not ok and not lines:
            lines = w.log_since(w.log_off)
        self.done.append(
            TaskResult(
                t.tid,
                ok,
                "ok" if ok else kind,
                round(time.monotonic() - w.t0, 3),
                t.out,
                self._red([error])[0] if error else "",
                [] if ok else self._red(head_tail(lines)),
            )
        )
        w.task = None


# ───────────────────────────── 세션(캐시 + 재시도) ─────────────────────────────


class EngineSession:
    """엔진 하나의 실행 묶음. 하위 클래스(엔진)가 `_start()` 에서 self.pool·self.versions·self.run_context 를 채움."""

    engine_name = "?"

    def __init__(self, ctx: EngineContext):
        ctx.workdir = Path(
            ctx.workdir
        ).resolve()  # 워커는 cwd = workdir 로 돌므로 상대경로를 풀어 둠
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        self.ctx = ctx
        self.cache = EngineCache(ctx.cache_dir)
        self.pool: Any = None
        self.versions: dict[str, Any] = {}
        self.weights_lock_sha256: str | None = None
        self.run_context: dict[str, Any] = {}
        self._seq = 0
        (ctx.workdir / "results").mkdir(parents=True, exist_ok=True)

    # 하위 클래스 ──
    def _start(self) -> None:
        """판 정보·구성만 정함(versions·weights_lock_sha256·run_context) — 워커·VLM 서버는 띄우지 않음."""
        raise NotImplementedError

    def _launch(self) -> None:
        """self.pool 을 띄움(첫 캐시 미적중 작업에서 한 번 — 모두 캐시 적중이면 워커·서버를 띄우지 않음)."""
        raise NotImplementedError

    def identity(self) -> dict[str, Any]:
        """캐시 키·manifest engine_versions 에 드는 값(세션을 연 뒤, 워커 없이)."""
        return {
            "engine": self.engine_name,
            "versions": dict(self.versions),
            "weights_lock_sha256": self.weights_lock_sha256,
            "tier": self.ctx.tier,
            "seed": self.ctx.seed,
        }

    def _stop(self) -> None:
        if self.pool is not None:
            self.pool.close()

    def __enter__(self) -> EngineSession:
        self._start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop()

    # 공개 ──
    def key(self, job: EngineJob, pages: list[int]) -> str:
        return cache_key(
            file_sha256=job.file_sha256,
            pages=pages,
            engine=self.engine_name,
            versions=self.versions,
            weights_lock_sha256=self.weights_lock_sha256,
            tier=self.ctx.tier,
            seed=self.ctx.seed,
        )

    def run(self, job: EngineJob) -> EngineOutcome:
        return next(iter(self.run_many([job])))

    def run_many(self, jobs: Iterable[EngineJob]) -> Iterator[EngineOutcome]:
        """작업들을 풀에 넣고 끝나는 차례로 EngineOutcome 을 돌려줌(작업 수만큼 정확히 하나씩)."""
        state: dict[str, dict[str, Any]] = {}
        pending = 0
        for job in jobs:
            if not job.pages:
                yield EngineOutcome(job_id=job.job_id, result=None, failed_pages=[], failure=None)
                continue
            full = sorted(job.pages)
            hit = self.cache.get(self.key(job, full))
            if hit is not None:
                yield EngineOutcome(
                    job_id=job.job_id,
                    result=hit,
                    cache_hit=True,
                    attempts=[
                        {
                            "attempt": 1,
                            "pages": [full[0], full[-1]],
                            "n": len(full),
                            "ok": True,
                            "kind": "ok",
                            "seconds": 0.0,
                            "cache_hit": True,
                        }
                    ],
                )
                continue
            st = {"job": job, "attempts": [], "ranges": {}, "open": 0}
            state[job.job_id] = st
            step = self._first_range(len(full))
            for i in range(0, len(full), step):
                self._submit(st, full[i : i + step], attempt=1)
            pending += 1
            # 풀이 넘치지 않게 — 새 작업을 넣는 사이에도 끝난 것을 거둠
            yield from self._drain(state, block=False)
        while any(s["open"] for s in state.values()):
            yield from self._drain(state, block=True)

    # 내부 ──
    def _submit(self, st: dict[str, Any], pages: list[int], attempt: int) -> None:
        job: EngineJob = st["job"]
        self._seq += 1
        tid = f"t{self._seq:07d}"
        out = str(self.ctx.workdir / "results" / f"{tid}.json")
        n = len(pages)
        task = Task(
            tid=tid,
            pdf=job.pdf_path,
            file_sha256=job.file_sha256,
            pages=pages,
            attempt=attempt,
            deadline=self._deadline(n),
            fresh=attempt > 1,
            out=out,
        )
        st["ranges"][tid] = {"pages": pages, "attempt": attempt}
        st["open"] += 1
        self._tid_job[tid] = job.job_id
        if self.pool is None:
            self._launch()
            self.run_context["launched"] = True
        self.pool.submit(task)

    @property
    def _tid_job(self) -> dict[str, str]:
        if not hasattr(self, "_tj"):
            self._tj: dict[str, str] = {}
        return self._tj

    def _deadline(self, n_pages: int) -> float:
        return deadline_s(n_pages)

    def _first_range(self, n_pages: int) -> int:
        """시도 1 에서 한 작업에 넣을 쪽 수(기본 = 파일 전부). standard 는 큰 파일을 나눠 여러 워커에(§3.3.3)."""
        return max(n_pages, 1)

    def _drain(self, state: dict[str, dict[str, Any]], block: bool) -> Iterator[EngineOutcome]:
        if self.pool is None:
            return
        results = self.pool.poll(0.5 if block else 0.0)
        for r in results:
            jid = self._tid_job.pop(r.tid, None)
            if jid is None or jid not in state:
                continue
            st = state[jid]
            st["open"] -= 1
            rng = st["ranges"][r.tid]
            pages = rng["pages"]
            res = None
            if r.ok:
                try:
                    res = EngineResult.from_dict(
                        json.loads(Path(r.out).read_text(encoding="utf-8"))
                    )
                except (OSError, ValueError, KeyError, TypeError) as e:
                    r = TaskResult(
                        r.tid,
                        False,
                        "error:result_unreadable",
                        r.seconds,
                        r.out,
                        f"결과 파일 읽기 실패: {e}",
                    )
            with contextlib.suppress(OSError):
                Path(r.out).unlink(missing_ok=True)
            rng.update(
                ok=r.ok, kind=r.kind, result=res, error=r.error, log=r.log_lines, seconds=r.seconds
            )
            st["attempts"].append(
                {
                    "attempt": rng["attempt"],
                    "pages": [pages[0], pages[-1]],
                    "n": len(pages),
                    "ok": r.ok,
                    "kind": r.kind,
                    "seconds": r.seconds,
                    "cache_hit": False,
                }
            )
            job: EngineJob = st["job"]
            if rng["attempt"] == 1:
                if r.ok:
                    self.cache.put(self.key(job, pages), res)
                else:
                    for i in range(0, len(pages), RETRY_RANGE):
                        self._submit(st, pages[i : i + RETRY_RANGE], attempt=2)
                    continue
            elif r.ok:
                self.cache.put(self.key(job, pages), res)
            if st["open"] == 0:
                yield self._outcome(st)
                del state[jid]

    def _outcome(self, st: dict[str, Any]) -> EngineOutcome:
        job: EngineJob = st["job"]
        ranges = list(st["ranges"].values())
        first = [g for g in ranges if g["attempt"] == 1]
        retry = [g for g in ranges if g["attempt"] == 2]
        good = [g for g in ranges if g.get("ok")]
        bad = [g for g in retry if not g.get("ok")]
        if not good:
            kinds = [g["kind"] for g in [*first, *bad]]
            if all(k == "timeout" for k in kinds):
                code = "engine_timeout"
            else:
                code = "engine_error:" + next(k for k in kinds if k != "timeout").replace(
                    "error:", ""
                )
            src = next((g for g in [*bad, *first] if g["kind"] != "timeout"), (bad or first)[0])
            msg = src.get("error") or src["kind"]
            # 계약 §3.3.4 ③: 실패 기록 = 엔진 출력의 앞 60줄 + 뒤 40줄(마지막으로 실패한 시도의 출력 — 감사 PD50).
            # 어느 시도·범위였는지는 attempts 에 있음.
            log = head_tail(list(src.get("log") or first[0].get("log") or []), LOG_HEAD, LOG_TAIL)
            return EngineOutcome(
                job_id=job.job_id,
                result=None,
                failed_pages=sorted(job.pages),
                failure=EngineFailure(code=code, detail=msg.splitlines()[0][:200], log_lines=log),
                attempts=st["attempts"],
            )
        failed_pages = sorted(p for g in bad for p in g["pages"])
        if len(good) == 1 and not failed_pages and good[0]["attempt"] == 1:
            return EngineOutcome(
                job_id=job.job_id, result=good[0]["result"], attempts=st["attempts"]
            )
        good.sort(key=lambda g: g["pages"][0])
        merged = good[0]["result"]
        pages = sorted((p for g in good for p in g["result"].pages), key=lambda p: p.page)
        ev = merged.events
        for g in good[1:]:
            e2 = g["result"].events
            ev.dropped_blocks.update(e2.dropped_blocks)
            ev.post_ocr = (
                None if (ev.post_ocr is None or e2.post_ocr is None) else ev.post_ocr + e2.post_ocr
            )
            ev.warnings = (ev.warnings + e2.warnings)[:50]
            for k, v in e2.unknown_types.items():
                ev.unknown_types[k] = ev.unknown_types.get(k, 0) + v
        result = EngineResult(
            engine=merged.engine, tier=merged.tier, pages=pages, events=ev, versions=merged.versions
        )
        if not failed_pages:
            self.cache.put(self.key(job, sorted(job.pages)), result)
        return EngineOutcome(
            job_id=job.job_id, result=result, failed_pages=failed_pages, attempts=st["attempts"]
        )


def engine_identity(name: str, ctx: EngineContext) -> dict[str, Any]:
    """세션을 열지 않고(워커·VLM 서버 없이) 판 정보 — {engine, versions, weights_lock_sha256, tier, seed}.
    mineru 는 엔진 환경 파이썬으로 판을 잼(하위 프로세스 하나, GPU 안 씀). 캐시 키는 cache.cache_key(**…) 와 같은 값으로."""
    s = get_engine(name).open(ctx)
    s._start()
    return s.identity()


class Engine:
    """엔진 하나(레지스트리 값). open(ctx) → EngineSession(컨텍스트 관리자)."""

    name = "?"

    def open(self, ctx: EngineContext) -> EngineSession:
        raise NotImplementedError
