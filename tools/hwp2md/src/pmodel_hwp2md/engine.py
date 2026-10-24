# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""rhwp 감싸개(docs/tools/hwp2md.md §4.1·§5.1) — 허용 명령만, 인자 목록(셸 없음), 새 세션(프로세스 그룹), 파일 합계 시간 상한.

시간을 넘기면 그룹 전체에 SIGTERM → GRACE_S 뒤 SIGKILL, 파이프를 닫는다. 그룹이 끝내 사라지지 않으면 EngineStuck(실행 전체
internal_error — 떠도는 프로세스를 남기지 않음). 표준 출력·오류는 임시 파일로 받는다(손자가 파이프를 쥐어도 읽기에서 멈추지 않게).
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

VERSION = "v0.8.7"
COMMIT = "1a76570e833917d15817415a53c09ad61ab3203f"
REFERENCE_SHA256 = "0edae2f2ae7a030cfc98f996c7c4b6290e65efed5bee28edeb376c4ba03a5dca"
ALLOWED = frozenset(
    [
        "info",
        "export-text",
        "export-markdown",
        "export-tables",
        "export-structure",
        "dump-pages",
        "headers-footers",
        "export-doclang",
        "batch",
    ]
)
GRACE_S = 2.0  # SIGTERM 뒤 SIGKILL 까지(도구 상수)
REAP_S = 5.0  # SIGKILL 뒤 그룹이 사라지기를 기다리는 시간
_CODE = re.compile(r"오류코드:\s*([A-Z][A-Z0-9_]+)")
#: 엔진이 암호·DRM 보호라고 알리는 표지(닫힌 목록 — rhwp v0.8.7 소스 parser/mod.rs·doclang/error.rs 에서 읽음)
ENCRYPTED_CODES = frozenset(["DRM_PROTECTED"])
ENCRYPTED_TEXTS = (
    "비밀번호가 필요한 암호 문서",
    "encrypted HWP documents are not supported",
    "unsupported input format: DRM-protected document",
)
#: rhwp 가 HWPML 옛 판(예: 2.7)을 거부하는 문구(코드 없음 — parser/hml)
HML_VERSION_TEXT = "지원하지 않는 HWPML 버전"
#: DocLang 이 「이 형식은 지원하지 않음」이라고 답하는 문구(→ 대체 경로 B, §4.3) — 닫힌 목록
DOCLANG_UNSUPPORTED = (
    "unsupported input format: HWP 3.x",
    "unsupported input format: HWPML (HML)",
    "distribution (배포용) HWP documents are not supported",
)


class EngineStuck(RuntimeError):
    """시간 상한 뒤에도 프로세스 그룹이 끝나지 않음."""


class Timeout(Exception):
    pass


@dataclass
class Result:
    cmd: str
    rc: int
    stdout: bytes
    stderr: str
    seconds: float
    stray: bool = False  # 끝난 뒤 그룹에 남은 프로세스를 SIGKILL 함
    timed_out: bool = False  # optional 명령이 상한 시각까지 안 끝나 그 그룹만 끝냄(rc = None)

    @property
    def code(self) -> str | None:
        m = _CODE.search(self.stderr)
        if m:
            return m.group(1)
        if (
            HML_VERSION_TEXT in self.stderr
        ):  # rhwp 는 HWPML 옛 판 거부에 코드를 주지 않음 — 이 코드로 적음(§10 unsupported_version)
            return "HML_UNSUPPORTED_VERSION"
        return None

    def first_error_line(self) -> str:
        for ln in self.stderr.splitlines():
            if ln.startswith("오류") or "panicked" in ln:
                return ln.strip()
        lines = [ln.strip() for ln in self.stderr.splitlines() if ln.strip()]
        return lines[0] if lines else ""

    def warnings(self) -> int:
        return sum(
            1 for ln in self.stderr.splitlines() if ln.strip() and not ln.startswith("오류")
        )  # 끝난 뒤 남은 프로세스 수(stray)는 경합에 달려 레코드에 넣지 않음 — logs 경고 기록에만(감사 H53)

    def encrypted(self) -> bool:
        return self.code in ENCRYPTED_CODES or any(t in self.stderr for t in ENCRYPTED_TEXTS)

    def doclang_unsupported(self) -> bool:
        return self.rc != 0 and any(t in self.stderr for t in DOCLANG_UNSUPPORTED)


def binary(work_dir: Path) -> Path:
    return work_dir / "tools" / "bin" / "rhwp"


def _kill_group(p: subprocess.Popen) -> None:
    for sig, wait in ((signal.SIGTERM, GRACE_S), (signal.SIGKILL, REAP_S)):
        try:
            os.killpg(p.pid, sig)
        except ProcessLookupError:
            return
        t = time.monotonic() + wait
        while time.monotonic() < t:
            if p.poll() is not None and not _group_alive(p.pid):
                return
            time.sleep(0.02)
    if _group_alive(p.pid):
        raise EngineStuck(f"rhwp 프로세스 그룹 {p.pid} 가 SIGKILL 뒤에도 남음")


def _kill_now(pgid: int) -> None:
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return
    t = time.monotonic() + REAP_S
    while time.monotonic() < t and _group_alive(pgid):
        time.sleep(0.02)
    if _group_alive(pgid):
        raise EngineStuck(f"rhwp 프로세스 그룹 {pgid} 가 SIGKILL 뒤에도 남음")


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class Runner:
    """파일 하나의 엔진 호출들 — 경과 시간 합계가 budget 을 넘으면 Timeout(이미 띄운 것은 그룹째 죽임)."""

    def __init__(
        self, exe: Path, cwd: Path, budget_s: float, env: dict[str, str] | None = None
    ) -> None:
        self.exe, self.cwd = exe, cwd
        self.t0 = time.monotonic()
        self.deadline = self.t0 + budget_s
        self.env = env if env is not None else _engine_env()
        self.calls: list[Result] = []

    def dir_of(self, cmd: str) -> Path:
        return self.cwd / cmd

    def elapsed(self) -> float:
        return time.monotonic() - self.t0

    def run_many(
        self, jobs: list[tuple[str, list[str]]], optional: frozenset[str] = frozenset()
    ) -> list[Result]:
        """여러 명령을 함께 띄우고(각자 그룹) 모두 끝나기를 기다림 — 조판 명령을 나란히 돌려 경과 시간을 줄임.

        optional 명령(조판 쪽 — D2-0193 ①)은 상한 시각까지 안 끝나면 그 그룹만 SIGTERM→유예→SIGKILL 하고
        결과를 timed_out = True(rc = None)로 돌려줌. optional 밖 명령이 상한을 넘으면 Timeout(모두 끝냄)."""
        procs = []
        for i, (cmd, args) in enumerate(jobs):
            if cmd not in ALLOWED:
                raise ValueError(f"허용 목록 밖 rhwp 명령: {cmd}")
            wd = self.dir_of(
                cmd
            )  # 명령마다 따로 작업 디렉터리(나란히 도는 명령의 출력이 섞이지 않게) — 입력은 ../<이름>
            wd.mkdir(exist_ok=True)
            out = open(self.cwd / f".rhwp-{len(self.calls) + i}.out", "w+b")  # noqa: SIM115 — 아래에서 닫음
            err = open(self.cwd / f".rhwp-{len(self.calls) + i}.err", "w+b")  # noqa: SIM115
            p = subprocess.Popen(
                [str(self.exe), cmd, *args],
                cwd=wd,
                stdin=subprocess.DEVNULL,
                stdout=out,  # noqa: S603
                stderr=err,
                env=self.env,
                start_new_session=True,
                preexec_fn=die_with_parent,
            )
            procs.append((cmd, p, out, err, time.monotonic()))
        results: list[Result] = []
        timed_out = False
        try:
            for cmd, p, out, err, ts in procs:
                left = self.deadline - time.monotonic()
                try:
                    if left <= 0:
                        raise subprocess.TimeoutExpired(cmd, 0)
                    p.wait(timeout=left)
                except subprocess.TimeoutExpired:
                    if cmd in optional:
                        _kill_group(p)
                        results.append(
                            Result(cmd, None, b"", "", round(time.monotonic() - ts, 3), False, True)
                        )  # type: ignore[arg-type]
                        continue
                    timed_out = True
                    break
                stray = _group_alive(p.pid)
                if stray:  # 정상 종료 뒤에도 그룹에 남은 것(손자·고아) — SIGKILL, 경고로 셈(D2-0182 ⑤ ⑥). 결과는 부모 끝 코드로
                    _kill_now(p.pid)
                out.seek(0)
                err.seek(0)
                results.append(
                    Result(
                        cmd,
                        p.returncode,
                        out.read(),
                        err.read().decode("utf-8", "replace"),
                        round(time.monotonic() - ts, 3),
                        stray,
                    )
                )
        finally:
            for _cmd, p, out, err, _ts in procs:
                if p.poll() is None or _group_alive(p.pid):
                    _kill_group(p)
                out.close()
                err.close()
                for f in (out.name, err.name):
                    Path(f).unlink(missing_ok=True)
        if timed_out:
            raise Timeout()
        self.calls += results
        return results

    def run(self, cmd: str, args: list[str]) -> Result:
        return self.run_many([(cmd, args)])[0]


def _engine_env() -> dict[str, str]:
    """엔진에 넘기는 환경 — 바깥 환경에서 위치·언어만(결과가 바깥 env 에 흔들리지 않게). 글꼴 설정은 그대로 둠(impl-notes ②)."""
    keep = (
        "PATH",
        "TMPDIR",
    )  # 글꼴·언어 환경을 넘기지 않음 — rhwp 조판은 내장 글꼴 수치를 씀(impl-notes ②, 글꼴 환경과 무관함을 실측)
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.setdefault("PATH", "/usr/bin:/bin")
    return env


def version_of(exe: Path) -> tuple[int, str, str]:
    """(끝 코드, 표준 출력 첫 줄, 표준 오류) — 10초 상한."""
    try:
        p = subprocess.run(
            [str(exe), "--version"],
            capture_output=True,
            timeout=10,
            check=False,  # noqa: S603
            stdin=subprocess.DEVNULL,
            env=_engine_env(),
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", f"{type(e).__name__}: {e}"
    return (
        p.returncode,
        p.stdout.decode("utf-8", "replace").strip().splitlines()[0] if p.stdout.strip() else "",
        p.stderr.decode("utf-8", "replace")[:300],
    )


def die_with_parent() -> None:
    """preexec: 부모 프로세스가 죽으면 SIGKILL 을 받게(Linux prctl PR_SET_PDEATHSIG). 다른 OS 에서는 아무것도 안 함."""
    try:
        import ctypes  # noqa: PLC0415

        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL)  # 1 = PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass
