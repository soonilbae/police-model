# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, SIM115 — 필요한 자리의 늦은 import · 사람용 진행 줄 · 조각 파일은 닫는 자리가 따로 있음
"""`cross` 병렬 실행 바닥 — 작업 조각 나누기 · fork 작업자 풀 · 조각 receipt 이어 하기 · 진행 표시 · 메모리 표본.

병렬로 해도 결과는 한 일꾼으로 돌린 것과 바이트까지 같아야 한다(요구 1). 이 모듈이 지키는 규칙은 셋이다.
  1. **조각은 입력 순서로 이어 붙인다** — 조각 번호 = 문서 순서. 조각 결과 파일은 이름 `<접두>_<분할>.t<조각 번호>.jsonl` 이고 읽는 쪽이 분할마다
     조각 번호 순으로 이어 읽으면 한 일꾼이 한 파일에 쓴 것과 같은 줄 순서가 된다(`part_files`).
  2. **조각 경계는 일꾼 수와 무관** — 조각은 압축 푼 바이트 수(`PIECE_BYTES`)와 입력 순서만으로 정한다.
  3. **순서가 결과를 바꾸는 계산은 부모가 같은 순서로 순차 적용** — 일꾼은 순수 함수만 돌린다(근접 중복의 union·guard 적용은 cross.py 의 `_simulate`).
"""

from __future__ import annotations

import contextlib
import ctypes
import hashlib
import io
import json
import os
import signal
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import zstandard

#: 한 작업 조각의 압축 푼 바이트 목표(원천별 정제 산출 문서·QA 줄의 JSON 바이트). 작을수록 균형은 좋고 조각 파일 수가 늘어난다
#: (일꾼 112개일 때 마지막 조각 하나가 꼬리 시간 — 32 MiB ≈ 한 조각 20~40초). 실측 근거는 docs/tools/prep.md §21.
PIECE_BYTES = 32 * 2**20
#: 진행 줄·progress.json 을 내는 최소 간격(초). 단계가 바뀔 때는 간격과 무관하게 한 줄.
PROGRESS_SECONDS = 30.0
#: 작업자 메모리 표본 간격(초)
MEM_SAMPLE_SECONDS = 10.0
#: 작업자를 기다리는 한 번의 길이(초) — 진행·메모리 표본의 박자
POLL_SECONDS = 2.0


# ───────────────────────────── 시간·크기 표기 ─────────────────────────────


def fmt_dur(sec: float) -> str:
    s = int(max(sec, 0))
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    if h:
        return f"{h}시간 {m:02d}분 {s:02d}초"
    if m:
        return f"{m}분 {s:02d}초"
    return f"{s}초"


def fmt_bytes(n: float) -> str:
    if n >= 2**30:
        return f"{n / 2**30:.2f} GB"
    return f"{n / 2**20:.1f} MB"


def fmt_count(n: float) -> str:
    return f"{int(n):,}"


# ───────────────────────────── 메모리 표본 ─────────────────────────────


def _pss_mb(pid: int) -> float:
    """프로세스의 PSS(공유 쪽을 나눠 센 메모리, MB) — fork 로 공유한 쪽을 두 번 세지 않으려고. 없으면 VmRSS."""
    try:
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


class MemTracker:
    """부모 + 작업자 프로세스 나무의 PSS 합 최댓값(표본). 표본 사이의 짧은 솟음은 놓칠 수 있어 「표본 최대」라고 부른다."""

    def __init__(self) -> None:
        self.peak_mb = 0.0
        self.peak_workers_mb = 0.0
        self.samples = 0
        self._next = 0.0

    def sample(self, pids: Sequence[int], *, force: bool = False) -> None:
        now = time.monotonic()
        if not force and now < self._next:
            return
        parent = _pss_mb(os.getpid())
        kids = sum(_pss_mb(p) for p in pids)
        # 표본 읽기가 부모 시간의 일부 이상을 먹지 않게(작업자가 많고 메모리가 크면 smaps 읽기가 느림) — 걸린 시간의 50배는 쉰다
        self._next = time.monotonic() + max(MEM_SAMPLE_SECONDS, 50 * (time.monotonic() - now))
        self.samples += 1
        self.peak_mb = max(self.peak_mb, parent + kids)
        self.peak_workers_mb = max(self.peak_workers_mb, kids)


# ───────────────────────────── 진행 표시 ─────────────────────────────


class Progress:
    """「단계 이름 · 처리한 양/전체 · 경과」를 일정 간격으로 stderr(= attempt 의 stdout.log)와 `<run_dir>/progress.json` 에 남긴다.

    사건 기록(`attempt_NNN/events.jsonl`)은 spine 이 닫힌 사건 목록(plan·submit·…)으로만 덧붙이는 자리라 도구가 쓰지 않는다 — 도구가 쓰는 자리는
    status.json 과 같은 run 디렉터리의 progress.json(원자적 덮어쓰기)과 표준 오류 줄이다."""

    def __init__(
        self,
        run_dir: Path | None = None,
        *,
        stream: Any = None,
        tool: str = "prep",
        command: str = "cross",
    ) -> None:
        self.run_dir = run_dir
        self.stream = stream
        self.tool, self.command = tool, command
        self.t0 = time.monotonic()
        self.name = ""
        self.total: float | None = None
        self.fmt: Callable[[float], str] = fmt_count
        self.done = 0.0
        self.t_phase = self.t0
        self._last = 0.0
        self.finished: list[dict[str, Any]] = []
        self.workers = 1

    @classmethod
    def quiet(cls) -> Progress:
        return cls(None, stream=None)

    def phase(self, name: str, total: float | None = None, unit: str = "count") -> None:
        self.end()
        self.name, self.total, self.done = name, total, 0.0
        self.fmt = fmt_bytes if unit == "bytes" else fmt_count
        self.t_phase = time.monotonic()
        self._emit("시작", force=True)

    def update(self, done: float) -> None:
        self.done = done
        if time.monotonic() - self._last >= PROGRESS_SECONDS:
            self._emit("진행")

    def end(self) -> None:
        if not self.name:
            return
        secs = time.monotonic() - self.t_phase
        if self.total is not None:
            self.done = self.total
        self._emit("끝", force=True)
        self.finished.append({"name": self.name, "seconds": round(secs, 1)})
        self.name = ""

    def _emit(self, what: str, force: bool = False) -> None:
        now = time.monotonic()
        self._last = now
        el = now - self.t_phase
        tot = self.total
        if tot:
            pct = 100.0 * self.done / tot
            amount = f"{self.fmt(self.done)}/{self.fmt(tot)} ({pct:.1f}%)"
            eta = (
                f" · 남은 시간 약 {fmt_dur(el * (tot - self.done) / self.done)}(추정)"
                if what == "진행" and self.done > 0
                else ""
            )
        else:
            amount = f"{self.fmt(self.done)}"
            eta = ""
        line = (
            f"{self.tool} {self.command}: [{self.name}] {what} · {amount} · 단계 경과 {fmt_dur(el)}"
            f" · 전체 경과 {fmt_dur(now - self.t0)}{eta}"
        )
        if self.stream is not None:
            print(line, file=self.stream, flush=True)
        if self.run_dir is not None:
            self._write(what, el)

    def _write(self, what: str, el: float) -> None:
        doc = {
            "tool": self.tool,
            "command": self.command,
            "phase": self.name,
            "state": what,
            "done": self.done,
            "total": self.total,
            "unit": "bytes" if self.fmt is fmt_bytes else "count",
            "phase_elapsed_seconds": round(el, 1),
            "elapsed_seconds": round(time.monotonic() - self.t0, 1),
            "workers": self.workers,
            "phases_finished": self.finished,
            "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        try:
            assert self.run_dir is not None
            self.run_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.run_dir / "progress.json.tmp"
            tmp.write_text(
                json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            os.replace(tmp, self.run_dir / "progress.json")
        except OSError:  # 진행 표시가 실행을 막지 않음
            pass


# ───────────────────────────── 조각 receipt 이어 하기 ─────────────────────────────


class Resume:
    """조각 하나의 결과를 `<접두>_<번호>` receipt 로 남기고 다시 돌 때 건너뛴다. 결과는 JSON 로 되돌아와도 같아야 하고 `files`(wd 기준 상대 경로)를 가진다.
    sig 에 조각의 내용(조각 목록의 해시)이 들어가 조각 나누기가 바뀐 옛 receipt 는 쓰이지 않는다."""

    def __init__(self, part: Any, key: str, prefix: str, items: Sequence[Any]) -> None:
        self.part, self.key, self.prefix = part, key, prefix
        self._tag = [
            hashlib.sha256(json.dumps(it, sort_keys=True, default=str).encode()).hexdigest()[:16]
            for it in items
        ]

    def name(self, i: int) -> str:
        return f"{self.prefix}_{i:05d}"

    def sig(self, i: int) -> str:
        return f"{self.key}\n{self.name(i)}\n{self._tag[i]}"

    def load(self, i: int) -> Any:
        r = self.part.done(self.name(i), self.sig(i))
        return None if r is None else r["result"]

    def save(self, i: int, res: dict[str, Any]) -> None:
        self.part.complete(self.name(i), self.sig(i), {"result": res}, list(res.get("files") or []))


def sweep_stale(root: Path, keep: set[str], base: Path) -> None:
    """`root` 아래에서 keep(base 기준 상대 경로)에 없는 파일을 지운다 — 앞선 중단 실행이 남긴, receipt 없는 조각 파일이 이번 읽기에 섞이지 않게."""
    if not root.is_dir():
        return
    for p in root.rglob("*"):
        if p.is_file() and p.relative_to(base).as_posix() not in keep:
            p.unlink()


# ───────────────────────────── 작업자 풀 ─────────────────────────────


def _die_with_parent() -> None:
    """부모가 죽으면 작업자도 같이 죽는다(PR_SET_PDEATHSIG) — 일부러 죽인 뒤 고아가 남지 않게."""
    with contextlib.suppress(OSError):  # 리눅스가 아니면 건너뜀
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGKILL))


@dataclass
class Control:
    """단계 함수들이 받는 실행 손잡이 — 일꾼 수 · 진행 표시 · receipt 자리(없으면 이어 하기 없음) · 메모리 표본."""

    workers: int = 1
    prog: Progress = field(default_factory=Progress.quiet)
    part: Any = None
    key: str = ""
    mem: MemTracker = field(default_factory=MemTracker)


class Workers:
    """fork 작업자 풀 한 벌. `workers ≤ 1` 이거나 조각이 하나뿐이면 같은 프로세스에서 순서대로(같은 코드 경로).
    일꾼이 읽는 큰 상태는 부모가 풀을 만들기 **전에** 모듈 전역(`cross._CTX`)에 두면 fork 가 그대로 물려줌(복사 안 함)."""

    def __init__(self, ctl: Control) -> None:
        self.ctl = ctl
        self.pool: ProcessPoolExecutor | None = None
        self.size = 0

    def __enter__(self) -> Workers:
        return self

    def __exit__(self, et: Any, ev: Any, tb: Any) -> None:
        self.close(kill=et is not None)

    def _pids(self) -> list[int]:
        return [p.pid for p in list(getattr(self.pool, "_processes", {}).values()) if p.pid]

    def close(self, *, kill: bool = False) -> None:
        pool, self.pool, self.size = self.pool, None, 0
        if pool is None:
            return
        if kill:
            for proc in list(getattr(pool, "_processes", {}).values()):
                with contextlib.suppress(Exception):  # 이미 끝난 프로세스
                    proc.kill()
        pool.shutdown(wait=True, cancel_futures=True)

    def map(
        self,
        fn: Callable[[Any], Any],
        items: Sequence[Any],
        *,
        label: str,
        weights: Sequence[float] | None = None,
        unit: str = "count",
        resume: Resume | None = None,
    ) -> list[Any]:
        """`fn(item)` 을 모든 조각에 돌려 **입력 순서대로** 결과를 낸다(끝나는 순서와 무관). resume 이 있으면 끝난 조각 receipt 는 건너뜀."""
        import multiprocessing as mp

        ctl = self.ctl
        n = len(items)
        w = list(weights) if weights is not None else [1.0] * n
        ctl.prog.phase(label, float(sum(w)), unit)
        results: list[Any] = [None] * n
        todo: list[int] = []
        done_w = 0.0
        for i in range(n):
            got = resume.load(i) if resume is not None else None
            if got is not None:
                results[i] = got
                done_w += w[i]
            else:
                todo.append(i)
        ctl.prog.update(done_w)
        if ctl.workers <= 1 or len(todo) <= 1:
            for i in todo:
                results[i] = fn(items[i])
                if resume is not None:
                    resume.save(i, results[i])
                done_w += w[i]
                ctl.prog.update(done_w)
                ctl.mem.sample([])
            return results
        need = min(ctl.workers, len(todo))
        if self.pool is not None and self.size < need:
            self.close()  # 앞 단계(조각이 적었던)에서 작게 만든 풀 — 이번 단계에 맞게 다시 만든다(fork 라 부모의 지금 상태를 물려받음)
        if self.pool is None:
            self.pool = ProcessPoolExecutor(
                max_workers=need, mp_context=mp.get_context("fork"), initializer=_die_with_parent
            )
            self.size = need
        futs = {self.pool.submit(fn, items[i]): i for i in todo}
        pending = set(futs)
        try:
            while pending:
                done, pending = wait(pending, timeout=POLL_SECONDS, return_when=FIRST_COMPLETED)
                for f in done:
                    i = futs[f]
                    results[i] = f.result()
                    if resume is not None:
                        resume.save(i, results[i])
                    done_w += w[i]
                ctl.prog.update(done_w)
                ctl.mem.sample(self._pids())
        except BaseException:
            self.close(kill=True)
            raise
        return results


# ───────────────────────────── 조각 나누기 ─────────────────────────────


def count_shard(path_str: str) -> dict[str, Any]:
    """샤드 하나의 빈 줄 아닌 줄 수와, 압축 푼 바이트가 `PIECE_BYTES` 를 넘을 때마다 자른 줄 범위 [(시작, 끝, 바이트)] — 일꾼이 부르는 순수 함수."""
    n = start = acc = 0
    pieces: list[list[int]] = []
    with open(path_str, "rb") as f:
        reader = io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(f))
        for raw in reader:
            if not raw.strip():
                continue
            n += 1
            acc += len(raw)
            if acc >= PIECE_BYTES:
                pieces.append([start, n, acc])
                start, acc = n, 0
    if n > start:
        pieces.append([start, n, acc])
    return {"n": n, "pieces": pieces, "files": []}


def iter_range(path: Path, i0: int, i1: int) -> Iterator[dict[str, Any]]:
    """샤드의 빈 줄 아닌 줄 가운데 [i0, i1) 번째만 JSON 으로 읽는다(앞 줄은 풀기만 하고 파싱하지 않음)."""
    n = -1
    with open(path, "rb") as f:
        reader = io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(f))
        for raw in reader:
            if not raw.strip():
                continue
            n += 1
            if n < i0:
                continue
            if n >= i1:
                break
            yield json.loads(raw)


def group_pieces(
    pieces: Sequence[tuple[Any, ...]], size_of: Callable[[tuple[Any, ...]], int]
) -> list[list[tuple[Any, ...]]]:
    """이웃한 조각들을 합쳐 작업 하나가 `PIECE_BYTES` 이상이 되게(마지막은 모자랄 수 있음). 입력 순서 유지."""
    out: list[list[tuple[Any, ...]]] = []
    cur: list[tuple[Any, ...]] = []
    acc = 0
    for pc in pieces:
        cur.append(pc)
        acc += size_of(pc)
        if acc >= PIECE_BYTES:
            out.append(cur)
            cur, acc = [], 0
    if cur:
        out.append(cur)
    return out


# ───────────────────────────── 조각 파일 ─────────────────────────────


class LazyWriters:
    """분할마다 조각 파일을 **처음 쓸 때** 연다(빈 분할은 파일을 만들지 않음). 닫은 뒤 `files` 가 만든 파일(wd 기준 상대 경로)."""

    def __init__(self, d: Path, prefix: str, t: int, n: int, wd: Path) -> None:
        self.d, self.prefix, self.t, self.n, self.wd = d, prefix, t, n, wd
        self.fs: dict[int, Any] = {}

    def write(self, k: int, line: str) -> None:
        f = self.fs.get(k)
        if f is None:
            self.d.mkdir(parents=True, exist_ok=True)
            f = self.fs[k] = open(
                self.d / part_name(self.prefix, k, self.t), "w", encoding="utf-8", buffering=1 << 16
            )
        f.write(line)

    def close(self) -> list[str]:
        for f in self.fs.values():
            f.flush()
            os.fsync(
                f.fileno()
            )  # 일꾼이 직접 — 부모의 receipt 쓰기가 디스크 대기로 병목이 되지 않게
            f.close()
        return [
            (self.d / part_name(self.prefix, k, self.t)).relative_to(self.wd).as_posix()
            for k in sorted(self.fs)
        ]


def write_synced(path: Path, data: bytes) -> None:
    """바이트를 쓰고 fsync — 일꾼이 조각 끝에 부름(부모가 receipt 를 쓸 때 이미 디스크에 있음)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def part_name(prefix: str, k: int, t: int) -> str:
    return f"{prefix}_{k:03d}.t{t:05d}.jsonl"


def part_files(d: Path, prefix: str, k: int) -> list[Path]:
    """분할 k 의 조각 파일 — 옛 한 파일 이름(`<접두>_<k>.jsonl`)이 있으면 먼저, 그다음 조각 번호 순."""
    legacy = d / f"{prefix}_{k:03d}.jsonl"
    return ([legacy] if legacy.is_file() else []) + sorted(d.glob(f"{prefix}_{k:03d}.t*.jsonl"))


def read_rows_of(files: Sequence[Path]) -> Iterator[Any]:
    for p in files:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)
