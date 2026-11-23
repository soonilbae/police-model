# SPDX-License-Identifier: Apache-2.0
"""실행기 다섯(`submit·status·log_path·cancel·detect`), local·ssh(spine.md §5.4). 도구는 하위 프로세스, 끝 코드는 감싸개가
`attempt_NNN/rc` 에 남겨 spine 이 죽어도 남는다. 완료 판정은 runner(manifest). v1 `retry.pid_status` 교훈: 명령줄로 찾지 않고
pid + 시작 시각으로만(pid 재사용 구별). 새 세션으로 띄워 pid = 프로세스 그룹 — 취소가 자손까지."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import shlex
import signal
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import manifest as mf
from .config import HostEntry
from .errors import EnvironmentError, PmodelError, Problem, ProblemsMixin
from .spec import STATUS_RESERVED

ATTEMPT_PREFIX = "attempt_"
LOCK_NAME = ".lock"
CANCEL_GRACE_S = 30          # SIGTERM 뒤 SIGKILL 까지(§5.4 local 실행기)
SSH_TIMEOUT_S = 60
STATES = ("running", "finished", "interrupted", "unsubmitted")


class ExecutorUnavailable(ProblemsMixin, EnvironmentError):  # noqa: N818 — 이름은 계약(spine.md §5.1)
    """끝 코드 3 `executor_unavailable`."""


class RunRecordUnreadable(ProblemsMixin, PmodelError):  # noqa: N818 — 이름은 계약(spine.md §5.1)
    """실행 기록(plan.json·status*.json)을 읽지 못함 — `run_record_invalid`(끝 2, 그 파일). 끝났다고도 안 끝났다고도 치지 않음."""


class AlreadyRunning(ProblemsMixin, PmodelError):  # noqa: N818 — 이름은 계약(spine.md §5.1)
    """끝 코드 4 `already_running`."""


@dataclass
class Job:
    argv: list[str]
    env: Mapping[str, str]       # spine 이 더하는 env(바깥 env 위에 얹음 — ssh 는 이것만 넘김)
    cwd: Path
    run_dir: Path
    attempt_dir: Path


@dataclass
class Handle:
    kind: str
    attempt_dir: Path
    pid: int | None = None
    start_time: int | None = None
    host: str | None = None
    ssh: str | None = None
    remote_attempt_dir: str | None = None
    _proc: Any = field(default=None, repr=False, compare=False)

    def as_dict(self) -> dict[str, Any]:
        if self.kind == "local":
            return {"kind": "local", "pid": self.pid, "start_time": self.start_time}
        return {"kind": "ssh", "host": self.host, "ssh": self.ssh, "remote_pid": self.pid, "remote_attempt_dir": self.remote_attempt_dir}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], attempt_dir: Path) -> Handle:
        if d.get("kind") == "ssh":
            return cls("ssh", attempt_dir, d.get("remote_pid"), None, d.get("host"), d.get("ssh"), d.get("remote_attempt_dir"))
        return cls("local", attempt_dir, d.get("pid"), d.get("start_time"))


@dataclass
class AttemptInfo:
    n: int
    dir: Path
    plan: dict[str, Any] | None
    handle: Handle | None
    rc: int | None
    state: str


@dataclass
class Detected:
    attempts: list[AttemptInfo]

    @property
    def running(self) -> AttemptInfo | None:
        return next((a for a in reversed(self.attempts) if a.state == "running"), None)


def _wrapper(attempt_dir: str) -> str:
    a = shlex.quote(attempt_dir)
    return f'"$@"; echo $? > {a}/rc.tmp && mv {a}/rc.tmp {a}/rc'


def proc_start_time(pid: int) -> int | None:
    """`/proc/<pid>/stat` 22번째 칸(부팅 뒤 시작 시각, 클럭 틱). 없으면 None."""
    return _read(Path(f"/proc/{pid}/stat"), lambda t: int(t[t.rindex(")") + 2:].split()[19]))


def _read(p: Path, conv: Any) -> Any:
    try:
        return conv(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_rc(attempt_dir: Path) -> int | None:
    return _read(Path(attempt_dir) / "rc", lambda t: int(t.strip()))


def read_record(p: Path) -> dict[str, Any] | None:
    """실행 기록 JSON — 없으면 None, 있는데 못 읽으면 RunRecordUnreadable(잡는 예외는 OSError·ValueError 만, D2-0146 ③)."""
    if not Path(p).is_file():
        return None
    try:
        if isinstance(d := json.loads(Path(p).read_text(encoding="utf-8")), dict):
            return d
    except (OSError, ValueError) as e:
        d = e
    raise RunRecordUnreadable(Problem("run_record_invalid", f"실행 기록을 읽지 못함 — {d}", str(p), "같은 명령"))


def _is_full_valid(d: Path) -> bool:
    try:
        return (m := mf.read_manifest(d)) is not None and not mf.validate_manifest(m, d)
    except mf.ManifestError:
        return False


def is_sample_plan(plan: Mapping | None) -> bool:
    return bool(plan) and (plan.get("sample") is not None or plan.get("limit") is not None)


def attempt_complete(output_dir: Path, attempt_dir: Path, *, include_retired: bool = False) -> bool:
    """완료 판정 하나(§5.4, D2-0146 ①): 그 attempt 가 그 status 파일의 주인(파일보다 먼저 시작한 같은 종류의 마지막 attempt)이고
    status 가 completed 이며 산출 경로마다 manifest 유효(끝 코드 0 만으로는 아님). precheck-only 는 False. 은퇴 판은 include_retired 일 때만."""
    a, kind = Path(attempt_dir), is_sample_plan
    if not (plan := read_record(a / "plan.json")) or plan.get("precheck_only") or not (a / "handle.json").is_file():
        return False
    st = a.parent / ("status.sample.json" if kind(plan) else "status.json")
    if not st.is_file():
        return False
    own = [b for b in sorted(a.parent.glob(f"{ATTEMPT_PREFIX}[0-9][0-9][0-9]")) if (b / "handle.json").is_file()
           and (pb := read_record(b / "plan.json")) and not pb.get("precheck_only") and kind(pb) == kind(plan)
           and (b / "handle.json").stat().st_mtime <= st.stat().st_mtime]
    doc = read_record(st) or {}
    outs = [v for k, v in doc.items() if k not in STATUS_RESERVED and isinstance(v, str) and len(Path(v).parts) >= 3]
    roots = [Path(output_dir), *([Path(output_dir) / "_retired"] if include_retired else [])]
    return bool(own) and own[-1] == a and doc.get("state") == "completed" and bool(outs) and all(
        any(_is_full_valid(r.joinpath(*Path(v).parts[-3:])) for r in roots) for v in outs)


def write_json_once(p: Path, doc: Mapping[str, Any]) -> None:
    with open(p, "x", encoding="utf-8") as f:
        f.write(json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=1) + "\n")
        f.flush()
        os.fsync(f.fileno())


class Executor:
    """인터페이스 다섯: submit·status·log_path·cancel·detect(정적)."""

    kind = ""
    python: str | None = None     # 도구 이미지의 인터프리터(S3) — None 이면 spine 과 같은 인터프리터
    where = ""

    def interpreter(self) -> str:
        """도구를 띄울 인터프리터. local 은 등록된 파일이 없거나 실행할 수 없으면 실행 전 executor_unavailable(S3)."""
        if self.kind == "local" and self.python and not (os.path.isfile(self.python) and os.access(self.python, os.X_OK)):
            raise ExecutorUnavailable([Problem("executor_unavailable", f"도구 이미지의 인터프리터가 없거나 실행할 수 없음: {self.python}",
                                               self.where, "같은 명령", "interpreter")])
        return self.python or sys.executable

    def submit(self, job: Job) -> Handle:
        raise NotImplementedError

    def status(self, h: Handle) -> dict[str, Any]:
        rc = read_rc(h.attempt_dir)
        if rc is not None:
            return {"state": "finished", "rc": rc}
        return {"state": "running" if self._alive(h) else "interrupted", "rc": None}

    def log_path(self, h: Handle) -> Path:
        return Path(h.attempt_dir) / "stdout.log"

    def cancel(self, h: Handle) -> None:
        raise NotImplementedError

    def _alive(self, h: Handle) -> bool:
        raise NotImplementedError

    @staticmethod
    def detect(run_dir: Path) -> Detected:
        out = []
        for d in sorted(Path(run_dir).glob(f"{ATTEMPT_PREFIX}[0-9][0-9][0-9]")):
            hd, rc = read_record(d / "handle.json"), read_rc(d)
            h = Handle.from_dict(hd, d) if hd else None
            alive = h is not None and rc is None and (LocalExecutor() if h.kind == "local" else SshExecutor(None))._alive(h)
            state = "finished" if rc is not None else "unsubmitted" if h is None else "running" if alive else "interrupted"
            out.append(AttemptInfo(int(d.name[len(ATTEMPT_PREFIX):]), d, read_record(d / "plan.json"), h, rc, state))
        return Detected(out)


class LocalExecutor(Executor):
    kind = "local"

    def __init__(self, python: str | None = None, where: str = ""):
        self.python, self.where = python, where

    def submit(self, job: Job) -> Handle:
        a = Path(job.attempt_dir)
        with open(a / "stdout.log", "ab") as log:
            proc = subprocess.Popen(["sh", "-c", _wrapper(str(a)), "sh", *job.argv], cwd=job.cwd,
                                    env={**os.environ, **job.env}, stdout=log, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, start_new_session=True)
        h = Handle("local", a, proc.pid, proc_start_time(proc.pid), _proc=proc)
        write_json_once(a / "handle.json", h.as_dict())
        return h

    def _alive(self, h: Handle) -> bool:
        if h._proc is not None:
            return h._proc.poll() is None
        return type(h.pid) is int and h.pid > 0 and proc_start_time(h.pid) == h.start_time is not None

    def cancel(self, h: Handle) -> None:
        """프로세스 그룹에 SIGTERM, CANCEL_GRACE_S 뒤에도 살아 있으면 SIGKILL."""
        deadline = time.monotonic() + CANCEL_GRACE_S
        for sig in (signal.SIGTERM, signal.SIGKILL):
            if self._alive(h):
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(h.pid, sig)
            while sig == signal.SIGTERM and self._alive(h) and time.monotonic() < deadline:
                time.sleep(0.2)
        if h._proc is not None:
            h._proc.wait()


def _unavailable(msg: str, where: str) -> ExecutorUnavailable:
    return ExecutorUnavailable([Problem("executor_unavailable", msg, where, "같은 명령")])


class SshExecutor(Executor):
    """원격이 **같은 출력 디스크**를 볼 때만(Q2-102 잠정). rc·stdout·status.json 은 공유 디스크에서 바로 읽는다."""

    kind = "ssh"

    def __init__(self, host: HostEntry | None, *, local_output: Path | None = None, local_root: Path | None = None,
                 local_python: str | None = None, local_corpus: Path | None = None, local_work: Path | None = None,
                 image: str | None = None):
        self.host, self.python = host, (host.images.get(image) if host is not None and image else None)
        self.where = f"pmodel.toml [hosts.{host.name if host else '<이름>'}].images"
        pairs = [(local_output, "output_dir"), (local_corpus, "corpus_dir"), (local_work, "work_dir"), (local_root, "root"),
                 (local_python, "python")] if host is not None else []
        self.maps = sorted(((str(a), getattr(host, b)) for a, b in pairs if a is not None and getattr(host, b)), key=lambda x: -len(x[0]))

    def _ssh(self, dest: str, cmd: str) -> subprocess.CompletedProcess:
        return subprocess.run(["ssh", dest, "--", cmd], capture_output=True, text=True, timeout=SSH_TIMEOUT_S, stdin=subprocess.DEVNULL)

    def remote(self, s: str) -> str:
        """로컬 경로 접두(출력·원천·작업 루트, 저장소 루트, 인터프리터)를 원격 것으로 바꾼다."""
        for a, b in self.maps:
            s = s.replace(a, b)
        return s

    def probe(self, attempt_dir: Path) -> None:
        f = Path(attempt_dir) / f".probe-{uuid.uuid4().hex}"
        f.write_text("probe\n")
        try:
            r = self._ssh(self.host.ssh, f"test -f {shlex.quote(self.remote(str(f)))} || exit 1; test -x {shlex.quote(self.remote(self.interpreter()))} || exit 9")
        except (OSError, subprocess.TimeoutExpired) as e:
            raise _unavailable(f"ssh {self.host.ssh} 에 닿지 못함 — {e}", f"pmodel.toml [hosts.{self.host.name}]") from e
        finally:
            f.unlink(missing_ok=True)
        if r.returncode == 9:
            raise ExecutorUnavailable([Problem("executor_unavailable", f"원격({self.host.name})에 도구 인터프리터가 없거나 실행할 수 없음: "
                                               f"{self.remote(self.interpreter())}", self.where, "같은 명령", "interpreter")])
        if r.returncode != 0:
            raise _unavailable(f"원격({self.host.name})이 이 기계의 출력 디스크를 보지 못함 — 공유 마운트를 확인함"
                               f"(원격 output_dir {self.host.output_dir})", f"pmodel.toml [hosts.{self.host.name}].output_dir")

    def submit(self, job: Job) -> Handle:
        self.probe(a := Path(job.attempt_dir))
        ra = self.remote(str(a))
        envs = " ".join(f"{k}={shlex.quote(self.remote(v))}" for k, v in sorted(job.env.items()))
        argv = " ".join(shlex.quote(self.remote(x)) for x in job.argv)
        cmd = (f"cd {shlex.quote(self.host.root)} && env {envs} setsid sh -c {shlex.quote(_wrapper(ra))} sh {argv}"
               f" > {shlex.quote(ra)}/stdout.log 2>&1 < /dev/null & echo $!")
        try:
            r = self._ssh(self.host.ssh, cmd)
            pid = int(r.stdout.strip().splitlines()[-1])
        except (OSError, subprocess.TimeoutExpired, ValueError, IndexError) as e:
            raise _unavailable(f"원격 제출 실패(ssh {self.host.ssh}) — {e}", f"pmodel.toml [hosts.{self.host.name}]") from e
        h = Handle("ssh", a, pid, None, self.host.name, self.host.ssh, ra)
        write_json_once(a / "handle.json", h.as_dict())
        return h

    def _alive(self, h: Handle) -> bool:
        try:
            return bool(h.ssh) and type(h.pid) is int and self._ssh(h.ssh, f"kill -0 {h.pid}").returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return True   # 모른다 — 「죽었다」고 말하지 않는다(v1 pid_status 의 unknown)

    def cancel(self, h: Handle) -> None:
        if h.ssh and type(h.pid) is int:
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                self._ssh(h.ssh, f"kill -TERM -{h.pid}")


def choose(bundle: Any, stage: str, image: str | None = None, *, must_register: bool = False) -> Executor:
    """config compute.external_gpu 가 켜져 있고 단계가 그 stages 에 있으면 ssh, 아니면 local. `image` = 실행 이미지(S3 — 도구 [tool].image,
    엔진이 따로 이미지를 선언하면 그것). `must_register` = 엔진이 고른 이미지 — pmodel.toml 에 없으면 spine 인터프리터로 조용히 돌리지 않고 멈춘다."""
    ext = ((bundle.config.get("compute") or {}).get("external_gpu")) or {}
    if ext.get("enabled") is not True or stage not in (ext.get("stages") or []):
        py = (getattr(bundle.settings, "images", None) or {}).get(image) if image else None
        if must_register and not py:
            raise _unavailable(f'엔진이 고른 실행 이미지 "{image}" 의 인터프리터가 pmodel.toml 에 없음', f'pmodel.toml [images."{image}"] python = "<인터프리터 경로>"')
        return LocalExecutor(str(py) if py else None, f'pmodel.toml [images."{image}"].python')
    where = "config.local.yaml compute.external_gpu"
    if ext.get("executor") != "ssh":
        raise _unavailable(f"compute.external_gpu.executor = {ext.get('executor')!r} — 지금 실행기는 ssh 뿐", where)
    name = ext.get("host")
    s = bundle.settings
    if not name or name not in s.hosts:
        raise ExecutorUnavailable([Problem("executor_unavailable", f"외부 실행 호스트 {name!r} 가 pmodel.toml 에 없음",
            f"pmodel.toml [hosts.{name or '<이름>'}] 또는 {where}.enabled",
            f"pmodel.toml 에 [hosts.{name or '<이름>'}] 를 적거나 config.local.yaml 에서 compute.external_gpu.enabled 를 false 로")])
    if must_register and not s.hosts[name].images.get(image):
        raise _unavailable(f'엔진이 고른 실행 이미지 "{image}" 의 인터프리터가 pmodel.toml [hosts.{name}].images 에 없음', f'pmodel.toml [hosts.{name}].images')
    return SshExecutor(s.hosts[name], local_output=s.output_dir, local_root=bundle.root, local_python=sys.executable,
                       local_corpus=s.corpus_dir, local_work=s.work_dir, image=image)


def choose_for(bundle: Any, stage: str, decl: Any, params: Any) -> Executor:
    """도구 선언·이 실행의 파라미터로 실행기를 고른다. 실행 이미지는 run_key 에 따로 들지 않는다 — 고르는 값(engine)이 이미 params 에 있다."""
    img = decl.image_for(params)
    return choose(bundle, stage, img, must_register=img != decl.image)


def new_attempt(run_dir: Path) -> Path:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    while True:
        ns = [int(d.name[len(ATTEMPT_PREFIX):]) for d in run_dir.glob(f"{ATTEMPT_PREFIX}[0-9][0-9][0-9]")]
        d = run_dir / f"{ATTEMPT_PREFIX}{max(ns, default=0) + 1:03d}"
        try:
            d.mkdir()
            return d
        except FileExistsError:
            continue


@contextlib.contextmanager
def run_lock(run_dir: Path) -> Iterator[None]:
    """같은 run 을 두 spine 이 동시에 돌리지 않게(flock, 비차단). 잡혀 있으면 already_running."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(run_dir / LOCK_NAME, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise AlreadyRunning([Problem("already_running", f"같은 run 을 다른 spine 이 돌리는 중: {run_dir}", str(run_dir),
                                          f"기다리거나 `pmodel run {run_dir.parent.name} --cancel`")]) from e
        yield
    finally:
        os.close(fd)
