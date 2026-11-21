# vendored from: packages/pmodel-train/src/pmodel_train/fsdp.py
# sha256: 4d63b8ececcc289b2a2dda6fc081b5ef0552fe99954a544a42673e2097ce3f47
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N818 — 순위 0 의 진행 출력·계약 오류 이름(WorkerFailure)
"""분할 학습(FSDP2) 공용 조각 — 공용 학습 엔진 첫 사본(tr-1, docs/tools/sft.md §17).

원본 = tools/cpt/src/pmodel_cpt/engines/fsdp.py(cpt.md §13)에서 **도구 고유 학습 루프(`_worker`)를 뺀** 보조 함수를 읽어 옮김:
순위 프로세스 띄우기(PR_SET_PDEATHSIG — 부모가 죽으면 같이 죽음) · 정리 · 로그 꼬리 · FSDP 묶음 단위 · 분할 · 분할 상태를 bf16 으로 모으기 ·
순위 실패를 계약 오류 이름으로 옮기기. 학습 루프(자료 길·손실 정의)는 도구마다 다르므로 도구가 짓고, 이 모듈은 그 루프가 쓰는 조각만 둔다.
torch 는 함수 안에서만 import 한다.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any

#: 순위 프로세스가 서로를 기다리는 한도(분) — 한 순위가 멎으면 이 시간 뒤 모두 실패(부모는 죽은 순위를 먼저 알아채 정리)
DIST_TIMEOUT_MIN = 30
SPEC_NAME = "spec.json"
RESULT_NAME = "result.json"
#: 한 순위가 죽으면 나머지가 내는 「상대가 끊김」류 오류 — 원인이 앞에 오게 뒤로 보냄
_SECONDARY = ("Connection closed by peer", "NCCL", "ProcessGroup", "Timed out", "watchdog")


class WorkerFailure(Exception):
    """순위 프로세스 실패 — kind 는 계약 오류 이름(옮길 수 있을 때) 또는 None."""

    def __init__(self, kind: str | None, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message


def pdeathsig() -> None:  # pragma: no cover — 자식 프로세스에서만
    """부모가 죽으면 SIGKILL (리눅스 prctl PR_SET_PDEATHSIG)."""
    try:
        import ctypes  # noqa: PLC0415

        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)
    except OSError:
        pass


def kill_all(procs: list[subprocess.Popen]) -> None:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    t_end = time.monotonic() + 10
    for p in procs:
        try:
            p.wait(timeout=max(0.1, t_end - time.monotonic()))
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def tail(path: Path, n: int = 12) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError:
        return ""


def launch_ranks(
    *,
    module: str,
    spec: dict[str, Any],
    scratch: Path,
    num_ranks: int,
    env_extra: dict[str, str] | None = None,
    log: Callable[[str], None] = print,
) -> list[int]:
    """순위 프로세스 num_ranks 개를 `python -P -m <module> <scratch>/spec.json` 로 띄우고 모두 끝날 때까지 기다림. 반환 = 종료 코드 목록.
    하나라도 실패하면 나머지(집합 연산에서 멎은 것)를 정리. 순위 0 은 부모 표준 출력, 나머지는 scratch/rank<r>.log."""
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / SPEC_NAME).write_text(json.dumps(spec), encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)  # 부모가 본 import 경로 그대로
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["TOKENIZERS_PARALLELISM"] = "false"
    env.update(env_extra or {})
    procs: list[subprocess.Popen] = []
    try:
        for r in range(num_ranks):
            logf = scratch / f"rank{r}.log"
            procs.append(
                subprocess.Popen(  # noqa: S603 — 같은 인터프리터·같은 모듈
                    [sys.executable, "-P", "-m", module, str(scratch / SPEC_NAME)],
                    env={**env, "RANK": str(r), "WORLD_SIZE": str(num_ranks), "LOCAL_RANK": str(r)},
                    stdout=None if r == 0 else open(logf, "w", encoding="utf-8"),  # noqa: SIM115
                    stderr=subprocess.STDOUT if r != 0 else None,
                    preexec_fn=pdeathsig,  # noqa: PLW1509
                )
            )
        while True:
            codes = [p.poll() for p in procs]
            if all(c == 0 for c in codes):
                break
            if any(c not in (None, 0) for c in codes):
                kill_all(procs)
                break
            time.sleep(0.2)
        return [p.returncode for p in procs]
    finally:
        kill_all(procs)


def raise_worker_failure(
    scratch: Path,
    codes: list[int],
    *,
    kinds: Sequence[str],
    human_kinds: Sequence[str] = (),
) -> None:
    """순위 실패를 옮김 — 순위가 남긴 err_rank<r>.json 의 kind 가 kinds 안이면 WorkerFailure(kind), 아니면 WorkerFailure(None, 자세한 이유).
    human_kinds = 모든 순위가 같은 판정인 멈춤(점검·경보)이라 순위 이름을 붙이지 않는 것."""
    errs = []
    for r in range(len(codes)):
        p = scratch / f"err_rank{r}.json"
        if p.is_file():
            errs.append((r, json.loads(p.read_text(encoding="utf-8"))))
    for kind in kinds:
        for r, e in errs:
            if e.get("kind") == kind:
                msg = str(e.get("message"))
                raise WorkerFailure(kind, msg if kind in human_kinds else f"순위 {r}: {msg}")
    errs.sort(key=lambda re: any(w in str(re[1].get("message")) for w in _SECONDARY))
    detail = "".join(f"\n[순위 {r}] {e.get('traceback') or e.get('message')}" for r, e in errs)
    if not detail:
        bad = [r for r, c in enumerate(codes) if c != 0]
        detail = "\n" + "\n".join(
            f"[순위 {r} 로그]\n{tail(scratch / f'rank{r}.log')}" for r in bad if r
        )
    raise WorkerFailure(None, f"분할 학습 순위 프로세스 실패(종료 코드 {codes}){detail}")


def init_dist(scratch: Path, device_type: str) -> tuple[int, int, Any]:
    """순위 프로세스 안: 프로세스 묶음 시작(파일 랑데부). 반환 (rank, world, device)."""
    import torch  # noqa: PLC0415
    import torch.distributed as dist  # noqa: PLC0415

    rank, world = int(os.environ["RANK"]), int(os.environ["WORLD_SIZE"])
    if device_type == "cuda":
        torch.cuda.set_device(rank)
        dev = torch.device("cuda", rank)
        backend = "nccl"
    else:
        dev = torch.device("cpu")
        backend = "gloo"
    kw: dict[str, Any] = {
        "backend": backend,
        "init_method": f"file://{scratch / 'rendezvous'}",
        "rank": rank,
        "world_size": world,
        "timeout": timedelta(minutes=DIST_TIMEOUT_MIN),
    }
    if device_type == "cuda":
        kw["device_id"] = dev
    dist.init_process_group(**kw)
    return rank, world, dev


def write_error(scratch: Path, rank: int, kind: str | None, message: str, tb: str) -> None:
    (scratch / f"err_rank{rank}.json").write_text(
        json.dumps({"kind": kind, "message": message, "traceback": tb}), encoding="utf-8"
    )


def wrap_blocks(model: Any) -> list[Any]:
    """FSDP 묶음 단위 = HF 가 「쪼개지 않는 모듈」로 선언한 층(`_no_split_modules`). 없으면 가장 긴 ModuleList 의 원소."""
    import torch  # noqa: PLC0415

    names = set(getattr(model, "_no_split_modules", None) or ())
    blocks = [m for m in model.modules() if type(m).__name__ in names]
    if blocks:
        return blocks
    lists = [m for m in model.modules() if isinstance(m, torch.nn.ModuleList) and len(m) > 1]
    return list(max(lists, key=len)) if lists else []


def shard_model(model: Any, device_type: str, world: int, bf16: bool, root: Any = None) -> None:
    """층 묶음은 model 안에서 찾고, 뿌리 묶음은 root(감싼 손실 모듈 — lossfn.make_lm) 또는 model.
    bf16 이면 MixedPrecisionPolicy(param_dtype=bf16, reduce_dtype=fp32) — 주 가중치·기울기 몫·Adam 은 fp32."""
    import torch  # noqa: PLC0415
    from torch.distributed.device_mesh import init_device_mesh  # noqa: PLC0415
    from torch.distributed.fsdp import MixedPrecisionPolicy, fully_shard  # noqa: PLC0415

    mesh = init_device_mesh(device_type, (world,))
    kw: dict[str, Any] = {"mesh": mesh}
    if bf16:
        kw["mp_policy"] = MixedPrecisionPolicy(
            param_dtype=torch.bfloat16, reduce_dtype=torch.float32
        )
    for b in reversed(wrap_blocks(model)):  # 안쪽부터
        fully_shard(b, **kw)
    fully_shard(model if root is None else root, **kw)


def full_bf16_state(model: Any, rank: int) -> dict[str, Any]:
    """분할 상태를 bf16 으로 낮춰 모은다(모든 순위가 같은 순서로 집합 연산에 참여, 순위 0 만 CPU 로 받음). 묶인 가중치는 한 번만 모음."""
    import torch  # noqa: PLC0415
    from torch.distributed.tensor import DTensor  # noqa: PLC0415

    out: dict[str, Any] = {}
    seen: dict[int, Any] = {}
    for k, v in model.state_dict(keep_vars=True).items():
        key = id(v)
        if key not in seen:
            t = v.detach()
            if t.is_floating_point():
                t = t.to(torch.bfloat16)
            if isinstance(t, DTensor):
                t = t.full_tensor()
            seen[key] = t.cpu() if rank == 0 else None
        if rank == 0:
            out[k] = seen[key]
    return out


# state.py 의 내보내기가 이 이름으로 부름(원본 cpt 의 사적 이름 그대로)
_full_bf16_state = full_bf16_state
