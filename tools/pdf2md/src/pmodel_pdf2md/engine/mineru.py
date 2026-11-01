# SPDX-License-Identifier: Apache-2.0
"""MinerU 엔진 감독(docs/tools/pdf2md.md §3.3) — 네트워크 없는 이름공간·VLM 서버·워커 풀·시간 상한·재시도·쪽 격리.

- 감독 프로세스 하나(VLM 서버와 워커들의 부모)를 **루프백만 있는 네트워크 이름공간**에서 띄운다: 지금 이름공간이 이미 그렇으면
  이 프로세스 안에서, 아니면 `unshare -rn` 으로 띄운 하위 감독(`python -m pmodel_pdf2md.engine.mineru --supervise`)이 풀을 돌리고
  도구 프로세스와는 표준 입출력 JSON 줄로 주고받는다(§3.3.2 — VLM 서버와 워커가 같은 이름공간이어야 127.0.0.1 이 통함).
- 워커 = 엔진 환경 파이썬 `-I engine/worker.py`(mineru import 는 거기만). 환경 = mineru.env + 스레드 상한 + 캐시·임시 자리(work_dir 아래).
- 구성(§3.3.3 — 도구가 정하고 run_context 에 기록, 결과에 영향 없음):
  flash = CPU 워커 min(64, ⌊nproc/2⌋)·스레드 1 · standard = 카드마다 VLM 서버 1(메모리 몫 VLM_GPU_UTIL)·워커 WORKERS_PER_GPU
  (남은 메모리에 맞춰 줄임)·스레드 min(4, ⌊nproc/전체 워커⌋), 300쪽 넘는 파일은 시도 1 에서도 50쪽 범위로 나눔.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import selectors
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .. import envcheck
from . import (
    Engine,
    EngineContext,
    EngineSession,
    EngineStartError,
    Pool,
    Task,
    TaskResult,
    WorkerSpec,
)

FLASH_MAX_WORKERS = 64  # setup §6.1·§7(64 워커 ≈ 235~247 쪽/초, 그 이상은 늘지 않음)
VLM_GPU_UTIL = (
    0.20  # 카드마다 VLM 서버 메모리 몫(setup §7 「GPU 를 비운 경우」 0.15~0.25 범위의 도구 상수)
)
VLM_MAX_SEQS = 64
VLM_PORT_BASE = 30000
VLM_START_TIMEOUT_S = 900.0
VLM_DIR = "MinerU2.5-Pro-2605-1.2B"
WORKERS_PER_GPU = 8  # 시작 값(파일럿에서 8/12 를 재고 정함 — §3.3.3)
WORKER_GPU_GB = 2.5  # 워커당 GPU 메모리 [추정](setup §6.2)
GPU_MARGIN_GB = 2.0
STANDARD_SPLIT_OVER = 300  # standard: 이 쪽 수를 넘는 파일은
STANDARD_SPLIT = 50  #   시도 1 에서도 이 쪽 수씩 나눠 여러 워커에(쪽 번호는 원본 그대로)
WORKER_FILE = Path(__file__).resolve().parent / "worker.py"
SRC_DIR = Path(__file__).resolve().parents[2]
SHORT_TMP_MAX = 48  # TMPDIR 길이 상한(유닉스 소켓 경로 107자 − vLLM 이 붙이는 이름 ≈ 45자 − 여유)
_KEEP_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "USER", "TERM")


def base_env(repo: Path, workdir: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in _KEEP_ENV}
    env.update(envcheck.load_mineru_env(repo))
    tmp = workdir / "engine_tmp"
    for k, sub in (
        ("XDG_CACHE_HOME", "cache"),
        ("VLLM_CACHE_ROOT", "cache/vllm"),
        ("TRITON_CACHE_DIR", "cache/triton"),
        ("TORCHINDUCTOR_CACHE_DIR", "cache/inductor"),
        ("FLASHINFER_WORKSPACE_BASE", "cache/flashinfer"),
        ("CUDA_CACHE_PATH", "cache/nv"),
    ):
        p = tmp / sub
        p.mkdir(parents=True, exist_ok=True)
        env[k] = str(p)
    # 엔진의 모델 잠금 파일 자리 — 가중치 폴더가 아니라 작업 영역(읽기 전용 가중치 배치 지원). worker.relocate_locks 가 읽음
    locks = workdir / "locks" / "mineru"
    locks.mkdir(parents=True, exist_ok=True)
    env["PMODEL_PDF2MD_LOCK_DIR"] = str(locks)
    t = tmp / "tmp"
    if len(str(t)) > SHORT_TMP_MAX:
        # vLLM 이 TMPDIR 아래에 유닉스 소켓을 만든다 — 경로가 107자를 넘으면 서버가 뜨지 않음(㉠ 2026-10-23 smoke).
        # work_dir 이 깊으면 임시 파일만 /tmp 아래 짧은 자리(work_dir 경로의 해시)로 — 실행 문맥이라 정체성 밖.
        t = Path("/tmp") / (
            "pmodel-pdf2md-" + hashlib.sha256(str(workdir).encode()).hexdigest()[:12]
        )
    t.mkdir(parents=True, exist_ok=True)
    env["TMPDIR"] = str(t)
    env["PYTHONUNBUFFERED"] = "1"
    return env


def cleanup_short_tmp(workdir: Path) -> None:
    """base_env 가 /tmp 아래 짧은 임시 자리를 썼으면 지움(work_dir 아래 자리는 work_dir 정리에 맡김)."""
    t = Path("/tmp") / ("pmodel-pdf2md-" + hashlib.sha256(str(workdir).encode()).hexdigest()[:12])
    shutil.rmtree(t, ignore_errors=True)


def plan(
    tier: str, nproc: int, gpus: list[dict[str, Any]], max_workers: int | None
) -> dict[str, Any]:
    """워커·서버 구성(결정적 — 입력이 같으면 같은 구성)."""
    if tier == "flash":
        n = max(1, min(FLASH_MAX_WORKERS, nproc // 2))
        if max_workers:
            n = min(n, max_workers)
        return {
            "tier": tier,
            "servers": [],
            "workers": [{"gpu": None, "label": "cpu"}] * n,
            "threads": 1,
        }
    servers, workers = [], []
    for g in gpus:
        free_gb, total_gb = g["free_mb"] / 1024, g["total_mb"] / 1024
        k = int((free_gb - VLM_GPU_UTIL * total_gb - GPU_MARGIN_GB) // WORKER_GPU_GB)
        k = min(WORKERS_PER_GPU, k)
        if k < 1:
            continue
        servers.append({"gpu": g["index"], "port": VLM_PORT_BASE + g["index"]})
        workers += [{"gpu": g["index"], "label": f"gpu{g['index']}"}] * k
    if max_workers:
        # 카드마다 고르게 줄임
        keep: list[dict[str, Any]] = []
        by: dict[int, list[dict[str, Any]]] = {}
        for w in workers:
            by.setdefault(w["gpu"], []).append(w)
        while len(keep) < max_workers and any(by.values()):
            for gpu in sorted(by):
                if by[gpu] and len(keep) < max_workers:
                    keep.append(by[gpu].pop())
        workers = keep
        used = {w["gpu"] for w in workers}
        servers = [s for s in servers if s["gpu"] in used]
    if not workers:
        raise EngineStartError("standard 등급을 돌릴 GPU 메모리가 없음(VLM 서버 + 워커 1)")
    threads = max(1, min(4, nproc // len(workers)))
    return {"tier": tier, "servers": servers, "workers": workers, "threads": threads}


def worker_specs(
    cfg: dict[str, Any], repo: Path, workdir: Path, py: str, seed: int
) -> list[WorkerSpec]:
    env0 = base_env(repo, workdir)
    th = str(cfg["threads"])
    env0.update(
        OMP_NUM_THREADS=th,
        MKL_NUM_THREADS=th,
        OPENBLAS_NUM_THREADS=th,
        RAYON_NUM_THREADS=th,
        MINERU_INTRA_OP_NUM_THREADS=th,
        MINERU_INTER_OP_NUM_THREADS="1",
        MINERU_PDF_RENDER_THREADS="1",
        PMODEL_PDF2MD_THREADS=th,
        PMODEL_PDF2MD_TIER=cfg["tier"],
        PMODEL_PDF2MD_SEED=str(seed),
    )
    ports = {s["gpu"]: s["port"] for s in cfg["servers"]}
    specs = []
    for w in cfg["workers"]:
        env = dict(env0)
        if w["gpu"] is None:
            env.update(
                CUDA_VISIBLE_DEVICES="", MINERU_DEVICE_MODE="cpu", PMODEL_PDF2MD_SERVER_URL=""
            )
        else:
            env.update(
                CUDA_VISIBLE_DEVICES=str(w["gpu"]),
                PMODEL_PDF2MD_SERVER_URL=f"http://127.0.0.1:{ports[w['gpu']]}",
            )
        specs.append(
            WorkerSpec(
                argv=[py, "-I", str(WORKER_FILE)], env=env, cwd=str(workdir), label=w["label"]
            )
        )
    return specs


class Servers:
    """카드마다 VLM 서버(`mineru-kit vlm-server --engine vllm`, 127.0.0.1)."""

    def __init__(self, cfg: dict[str, Any], repo: Path, workdir: Path, py: str):
        self.procs: list[subprocess.Popen] = []
        self.logs = []
        if not cfg["servers"]:
            return
        kit = str(Path(py).parent / "mineru-kit")
        model = (
            Path(
                envcheck.load_mineru_env(repo).get(
                    "MINERU_MODEL_BASE_DIR", str(repo / "models/mineru")
                )
            )
            / VLM_DIR
        )
        env0 = base_env(repo, workdir)
        (workdir / "logs").mkdir(parents=True, exist_ok=True)
        for s in cfg["servers"]:
            env = dict(env0, CUDA_VISIBLE_DEVICES=str(s["gpu"]), OMP_NUM_THREADS="1")
            log = (workdir / "logs" / f"vlm-gpu{s['gpu']}.log").open("ab")
            self.logs.append(log)
            argv = [
                kit,
                "vlm-server",
                "--engine",
                "vllm",
                "--model",
                str(model),
                "--host",
                "127.0.0.1",
                "--port",
                str(s["port"]),
                "--gpu-memory-utilization",
                str(VLM_GPU_UTIL),
                "--max-num-seqs",
                str(VLM_MAX_SEQS),
                "--served-model-name",
                "mineru-vlm",
            ]
            self.procs.append(
                subprocess.Popen(
                    argv,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    env=env,
                    cwd=str(workdir),
                    start_new_session=True,
                )
            )
        t0 = time.monotonic()
        for s, p in zip(cfg["servers"], self.procs, strict=True):
            url = f"http://127.0.0.1:{s['port']}/v1/models"
            while True:
                if p.poll() is not None:
                    self.stop()
                    raise EngineStartError(
                        f"VLM 서버(GPU{s['gpu']})가 시작 중 끝남 — <work>/pdf2md/logs/vlm-gpu{s['gpu']}.log"
                    )
                try:
                    with urllib.request.urlopen(url, timeout=5) as r:  # noqa: S310 — 127.0.0.1 고정
                        if r.status == 200:
                            break
                except OSError:
                    pass
                if time.monotonic() - t0 > VLM_START_TIMEOUT_S:
                    self.stop()
                    raise EngineStartError(
                        f"VLM 서버(GPU{s['gpu']})가 {VLM_START_TIMEOUT_S:.0f}초 안에 뜨지 않음"
                    )
                time.sleep(2)

    def stop(self) -> None:
        for p in self.procs:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(p.pid, signal.SIGTERM)
        for p in self.procs:
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(p.pid, signal.SIGKILL)
        for log in self.logs:
            log.close()
        self.procs = []


class RemotePool:
    """`unshare -rn` 안의 하위 감독에 풀을 맡김 — Pool 과 같은 submit/poll/close."""

    def __init__(self, conf: dict[str, Any], workdir: Path):
        env = {k: v for k, v in os.environ.items() if k in _KEEP_ENV}
        env.update(PYTHONPATH=str(SRC_DIR), PYTHONUNBUFFERED="1")
        (workdir / "logs").mkdir(parents=True, exist_ok=True)
        self.log_path = workdir / "logs" / "supervisor.log"
        self.log = self.log_path.open("ab")
        argv = [
            "unshare",
            "-rn",
            "sh",
            "-c",
            'ip link set lo up && exec "$@"',
            "sh",
            sys.executable,
            "-m",
            "pmodel_pdf2md.engine.mineru",
            "--supervise",
        ]
        self.p = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            env=env,
            cwd=str(workdir),
            start_new_session=True,
        )
        os.set_blocking(self.p.stdout.fileno(), False)  # type: ignore[union-attr]
        self.buf = b""
        self._send(conf)
        t0 = time.monotonic()
        while True:
            msgs = self._read(1.0)
            if any(m.get("ready") for m in msgs):
                break
            err = next((m.get("error") for m in msgs if m.get("error")), None)
            if err or self.p.poll() is not None:
                self.close()
                raise EngineStartError(
                    err
                    or "엔진 감독(네트워크 없는 이름공간)이 시작 중 끝남 — <work>/pdf2md/logs/supervisor.log"
                )
            if time.monotonic() - t0 > VLM_START_TIMEOUT_S + 60:
                self.close()
                raise EngineStartError("엔진 감독 준비 시간 초과")

    def _send(self, obj: dict[str, Any]) -> None:
        assert self.p.stdin is not None
        self.p.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def _read(self, timeout: float) -> list[dict[str, Any]]:
        sel = selectors.DefaultSelector()
        sel.register(self.p.stdout, selectors.EVENT_READ)  # type: ignore[arg-type]
        sel.select(timeout)
        sel.close()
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
            if line.strip():
                with contextlib.suppress(ValueError):
                    out.append(json.loads(line))
        if eof and not out and self.p.poll() is not None:
            out.append({"error": "엔진 감독이 끝남 — <work>/pdf2md/logs/supervisor.log"})
        return out

    def submit(self, task: Task) -> None:
        self._send({"task": asdict(task)})

    def poll(self, timeout: float = 0.5) -> list[TaskResult]:
        res = []
        for m in self._read(timeout):
            if "result" in m:
                res.append(TaskResult(**m["result"]))
            elif m.get("error"):
                raise EngineStartError(m["error"])
        return res

    def close(self) -> None:
        try:
            if self.p.stdin:
                self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.p.pid, signal.SIGKILL)
        self.log.close()


def supervise() -> int:
    """하위 감독(이름공간 안): 첫 줄 = 구성, 그 뒤 {"task": …} 를 받아 {"result": …} 를 냄. 표준 입력이 닫히면 끝."""
    conf = json.loads(sys.stdin.readline())
    repo, workdir = Path(conf["repo"]), Path(conf["workdir"])
    try:
        servers = Servers(conf["plan"], repo, workdir, conf["engine_python"])
    except EngineStartError as e:
        sys.stdout.write(json.dumps({"error": str(e)}, ensure_ascii=False) + "\n")
        sys.stdout.flush()
        return 2
    pool = Pool(
        worker_specs(conf["plan"], repo, workdir, conf["engine_python"], conf["seed"]),
        workdir / "logs",
        conf.get("redact") or {},
    )
    sys.stdout.write(json.dumps({"ready": True}) + "\n")
    sys.stdout.flush()
    os.set_blocking(sys.stdin.fileno(), False)
    buf = b""
    closed = False
    try:
        while not closed or pool.busy():
            try:
                chunk = os.read(sys.stdin.fileno(), 1 << 16)
                if chunk == b"":
                    closed = True
                buf += chunk
            except BlockingIOError:
                pass
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if line.strip():
                    m = json.loads(line)
                    if "task" in m:
                        pool.submit(Task(**m["task"]))
            try:
                done = pool.poll(0.2)
            except EngineStartError as e:
                sys.stdout.write(json.dumps({"error": str(e)}, ensure_ascii=False) + "\n")
                sys.stdout.flush()
                return 2
            for r in done:
                sys.stdout.write(json.dumps({"result": asdict(r)}, ensure_ascii=False) + "\n")
            if done:
                sys.stdout.flush()
            if closed and not pool.busy():
                break
    finally:
        pool.close()
        servers.stop()
        cleanup_short_tmp(workdir)
    return 0


class MinerUSession(EngineSession):
    engine_name = "mineru"

    def _first_range(self, n_pages: int) -> int:
        if self.ctx.tier == "standard" and n_pages > STANDARD_SPLIT_OVER:
            return STANDARD_SPLIT
        return max(n_pages, 1)

    def _start(self) -> None:
        if self.ctx.tier not in ("flash", "standard"):
            raise EngineStartError(f"등급 {self.ctx.tier!r} 는 구현되지 않음")
        repo = Path(self.ctx.repo_root).resolve()
        py = (
            Path(self.ctx.engine_python) if self.ctx.engine_python else envcheck.engine_python(repo)
        )
        if not py.exists():
            raise EngineStartError(
                "엔진 환경 파이썬 없음(<repo>/envs/extract-gpu 또는 PMODEL_PDF2MD_ENGINE_PYTHON)"
            )
        pr = envcheck.probe(py, cwd=self.ctx.workdir)
        self.versions = envcheck.engine_versions(pr)
        if (
            self.ctx.engine_version is not None
            and self.versions["mineru"] != self.ctx.engine_version
        ):
            raise EngineStartError(
                f"설치된 mineru {self.versions['mineru']} ≠ 요청 판 {self.ctx.engine_version}"
            )
        self.weights_lock_sha256 = envcheck.weights_lock_sha256(repo)
        mode = envcheck.network_mode()
        if mode is None:
            raise EngineStartError("루프백만 있는 네트워크 이름공간을 만들 수 없음")
        gpus = envcheck.gpu_info() if self.ctx.tier == "standard" else []
        cfg = plan(self.ctx.tier, os.cpu_count() or 1, gpus, self.ctx.max_workers)
        self.run_context = {
            "engine": "mineru",
            "tier": self.ctx.tier,
            "network_namespace": mode,
            "workers": len(cfg["workers"]),
            "threads_per_worker": cfg["threads"],
            "workers_by_device": _count(w["label"] for w in cfg["workers"]),
            "vlm_servers": [
                {
                    "gpu": s["gpu"],
                    "gpu_memory_utilization": VLM_GPU_UTIL,
                    "max_num_seqs": VLM_MAX_SEQS,
                }
                for s in cfg["servers"]
            ],
            "gpus": [
                {"index": g["index"], "name": g["name"], "free_mb": g["free_mb"]} for g in gpus
            ],
            "engine_python": envcheck._rel(repo, py),
            "processing_window": 64,
            "first_range_split": {"over": STANDARD_SPLIT_OVER, "size": STANDARD_SPLIT}
            if self.ctx.tier == "standard"
            else None,
        }
        self._servers: Servers | None = None
        self._launch_args = (repo, py, mode, cfg)

    def _launch(self) -> None:
        repo, py, mode, cfg = self._launch_args
        if mode == "current":
            self._servers = Servers(cfg, repo, self.ctx.workdir, str(py))
            self.pool = Pool(
                worker_specs(cfg, repo, self.ctx.workdir, str(py), self.ctx.seed),
                self.ctx.workdir / "logs",
                self.ctx.redact,
            )
        else:
            conf = {
                "repo": str(repo),
                "workdir": str(self.ctx.workdir),
                "engine_python": str(py),
                "plan": cfg,
                "seed": self.ctx.seed,
                "redact": self.ctx.redact,
            }
            self.pool = RemotePool(conf, self.ctx.workdir)

    def _stop(self) -> None:
        super()._stop()
        if getattr(self, "_servers", None) is not None:
            self._servers.stop()
        cleanup_short_tmp(self.ctx.workdir)


def _count(it: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return out


class MinerUEngine(Engine):
    name = "mineru"

    def open(self, ctx: EngineContext) -> MinerUSession:
        return MinerUSession(ctx)


if __name__ == "__main__":
    if "--supervise" in sys.argv:
        sys.exit(supervise())
