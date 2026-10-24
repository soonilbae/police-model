# SPDX-License-Identifier: Apache-2.0
"""엔진 환경 점검 — 시작 전 검사 env.*(docs/tools/pdf2md.md §2.4.1·§6.2·§6.3). checks.py(묶음 B)가 부른다.

판 대조 규칙: 다르면 실행하지 않는다(조용히 다른 판으로 돌지 않음 — v1 K5). 엔진 환경의 파이썬은 언제나 `-I` 로, 작업 디렉터리는
저장소 밖이 아니라 엔진 작업 자리(신뢰하지 않는 PDF 디렉터리가 아님)에서 돌린다. 메시지에는 절대경로 대신 `<repo>/…`.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tomllib
from collections import Counter
from importlib import metadata
from pathlib import Path
from typing import Any

from .model import Problem

ENGINE_PY_ENV = "PMODEL_PDF2MD_ENGINE_PYTHON"
ENGINE_ENV_DIR = "envs/extract-gpu"
UV_LOCK = "containers/extract-gpu/uv.lock"
WEIGHTS_LOCK = "containers/extract-gpu/mineru-weights.lock.json"
MINERU_ENV = "containers/extract-gpu/mineru.env"
LICENSE_INDEX = Path(__file__).resolve().parents[2] / "LICENSES" / "INDEX.tsv"
GPU_MIN_FREE_GB = 16  # 도구 상수(계약 §3 표 — setup §6.2: VLM 서버 + 워커 1)
PIN_DISTS = {
    "docvortex": "docvortex",
    "mineru_vl_utils": "mineru-vl-utils",
    "vllm": "vllm",
    "torch": "torch",
    "pypdfium2": "pypdfium2",
}
LICENSED = ("mineru", "docvortex", "mineru-vl-utils")
WEIGHTED_TIERS = {"standard"}  # 가중치를 쓰는 등급(flash 는 모델 없음)
PROBE_TIMEOUT_S = 120

WORKER_FILE = (
    Path(__file__).resolve().parent / "engine" / "worker.py"
)  # 탐침도 워커 파일에(엔진 import 한 곳 — PD54)


def _rel(repo: Path, p: Path | str) -> str:
    """저장소 안이면 <repo>/…, 밖이면 <engine-env>/<마지막 두 조각>(이 기계의 절대경로를 산출물에 남기지 않음 — 감사 PD47)."""
    s = str(p)
    r = str(repo)
    if s == r or s.startswith(r + "/"):
        return "<repo>" + s[len(r) :]
    return "<engine-env>/" + "/".join(Path(s).parts[-2:])


def engine_python(repo: Path) -> Path:
    """엔진 환경 파이썬(env PMODEL_PDF2MD_ENGINE_PYTHON — 실행 문맥, 정체성 밖 — 또는 <repo>/envs/extract-gpu/bin/python)."""
    v = os.environ.get(ENGINE_PY_ENV)
    return Path(v) if v else repo / ENGINE_ENV_DIR / "bin" / "python"


def lock_versions(repo: Path) -> dict[str, str | None]:
    """containers/extract-gpu/uv.lock 의 고정 판(mineru 는 config 판과 따로 대조)."""
    d = tomllib.loads((repo / UV_LOCK).read_text(encoding="utf-8"))
    names = {"mineru", *PIN_DISTS.values()}
    got = {p["name"]: p.get("version") for p in d.get("package", []) if p.get("name") in names}
    return {k: got.get(k) for k in sorted(names)}


def weights_lock_sha256(repo: Path) -> str | None:
    p = repo / WEIGHTS_LOCK
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def load_mineru_env(repo: Path) -> dict[str, str]:
    """containers/extract-gpu/mineru.env 의 닫힌 목록(${REPO} 를 저장소 뿌리로)."""
    env: dict[str, str] = {}
    for line in (repo / MINERU_ENV).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            env[k.strip()] = v.strip().replace("${REPO}", str(repo))
    return env


def probe(
    py: Path,
    *,
    cuda: bool = False,
    cwd: Path | None = None,
    sys_class_net: str | Path = "/sys/class/net",
) -> dict[str, Any]:
    """엔진 환경 파이썬으로 판·라이선스 원문 sha256(·CUDA)를 잼. 실패하면 RuntimeError(메시지에 이유).
    엔진 환경 코드는 루프백만 있는 이름공간 안에서만 돌린다(감사 PD54) — 지금 이름공간이 그렇지 않으면 `unshare -rn` 으로
    감싸고, 그것도 안 되면 CUDA 점검(torch import)은 하지 않고 배포판 메타데이터만 읽음(표준 라이브러리만 — 엔진 코드 실행 없음)."""
    mode = network_mode(sys_class_net)
    if mode is None:
        cuda = False
    argv = [str(py), "-I", str(WORKER_FILE), "--probe"] + (["--cuda"] if cuda else [])
    if mode == "unshare":
        argv = ["unshare", "-rn", "sh", "-c", 'ip link set lo up && exec "$@"', "sh", *argv]
    r = subprocess.run(
        argv,
        capture_output=True,
        text=True,
        timeout=PROBE_TIMEOUT_S,
        cwd=str(cwd) if cwd else None,
        env={k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL")},
    )
    if r.returncode != 0:
        raise RuntimeError((r.stderr.strip().splitlines() or [f"끝 코드 {r.returncode}"])[-1][:300])
    return json.loads(r.stdout.strip().splitlines()[-1])


def engine_versions(probe_result: dict[str, Any]) -> dict[str, str | None]:
    """manifest engine_versions·measure pdf2md.engine.versions 의 키 이름(§2.6)."""
    v = probe_result["versions"]
    return {
        "mineru": v.get("mineru"),
        "docvortex": v.get("docvortex"),
        "mineru_vl_utils": v.get("mineru-vl-utils"),
        "vllm": v.get("vllm"),
        "torch": v.get("torch"),
        "pypdfium2": v.get("pypdfium2"),
    }


def _base(v: str | None) -> str | None:
    return (
        v.split("+", 1)[0] if v else v
    )  # torch 2.13.0+cu130 → 2.13.0(lock 은 로컬 꼬리표 없이 적힘)


def network_mode(sys_class_net: str | Path = "/sys/class/net") -> str | None:
    """엔진 감독을 루프백만 있는 이름공간에서 띄울 방법: "current"(지금 이미 lo 뿐) | "unshare"(unshare -rn 가능) | None."""
    try:
        devs = sorted(os.listdir(sys_class_net))
    except OSError:
        devs = []
    if devs and all(d == "lo" for d in devs):
        return "current"
    if shutil.which("unshare") and shutil.which("ip"):
        try:
            r = subprocess.run(
                ["unshare", "-rn", "sh", "-c", "ip link set lo up && true"],
                capture_output=True,
                timeout=20,
            )
            if r.returncode == 0:
                return "unshare"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def gpu_info() -> list[dict[str, Any]]:
    """보이는 GPU [{index, name, free_mb, total_mb}] (nvidia-smi — 없으면 [])."""
    if not shutil.which("nvidia-smi"):
        return []
    try:
        r = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=index,name,memory.free,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    out = []
    vis = os.environ.get("CUDA_VISIBLE_DEVICES")
    allow = None if vis is None else {x.strip() for x in vis.split(",") if x.strip()}
    for line in r.stdout.strip().splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) != 4 or (allow is not None and parts[0] not in allow):
            continue
        out.append(
            {
                "index": int(parts[0]),
                "name": parts[1],
                "free_mb": int(parts[2]),
                "total_mb": int(parts[3]),
            }
        )
    return out


def check_python_deps(repo: Path) -> list[Problem]:
    """env.python_deps: pypdfium2·zstandard·pydantic import, pypdfium2 판 = 엔진 lock 의 판."""
    probs = []
    for mod in ("pypdfium2", "zstandard", "pydantic"):
        try:
            __import__(mod)
        except ImportError as e:
            probs.append(
                Problem("env.python_deps", "env_missing_dependency", f"{mod} 를 불러오지 못함: {e}")
            )
    if not probs:
        have = metadata.version("pypdfium2")
        want = lock_versions(repo).get("pypdfium2")
        if have != want:
            probs.append(
                Problem(
                    "env.python_deps",
                    "env_missing_dependency",
                    f"도구 환경 pypdfium2 {have} ≠ 엔진 lock({UV_LOCK}) {want} — 같은 pdfium 으로 텍스트층을 읽어야 함",
                )
            )
    return probs


def check_weights(repo: Path) -> list[Problem]:
    """env.engine_weights: mineru-weights.lock.json 의 파일마다 sha256·크기, 묶음마다 `.mineru_complete` 표식."""
    item, err = "env.engine_weights", "engine_weights_mismatch"
    try:
        lock = json.loads((repo / WEIGHTS_LOCK).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [Problem(item, err, f"{WEIGHTS_LOCK} 를 읽지 못함: {type(e).__name__}")]
    base = Path(load_mineru_env(repo).get("MINERU_MODEL_BASE_DIR", str(repo / "models" / "mineru")))
    probs = []
    for r in lock.get("repos", []):
        d = base / r["name"]
        if not any(d.rglob(".mineru_complete")):
            probs.append(
                Problem(
                    item, err, f"{_rel(repo, d)} 에 .mineru_complete 표식 없음(받기가 끝나지 않음)"
                )
            )
        for f in r.get("files", []):
            p = d / f["path"]
            if not p.is_file():
                probs.append(Problem(item, err, f"{_rel(repo, p)} 없음"))
                continue
            if p.stat().st_size != f["size"]:
                probs.append(
                    Problem(
                        item, err, f"{_rel(repo, p)} 크기 {p.stat().st_size} ≠ lock {f['size']}"
                    )
                )
                continue
            h = hashlib.sha256()
            with p.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 22), b""):
                    h.update(chunk)
            if h.hexdigest() != f["sha256"]:
                probs.append(Problem(item, err, f"{_rel(repo, p)} sha256 이 lock 과 다름"))
    return probs


def license_index(path: Path = LICENSE_INDEX) -> dict[tuple[str, str], list[str]]:
    rows: dict[tuple[str, str], list[str]] = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    for ln in lines[1:]:
        if not ln.strip():
            continue
        name, ver, _lic, sha, _file = ln.split("\t")
        rows.setdefault((name, ver), []).append(sha)
    return {k: sorted(v) for k, v in rows.items()}


def check_licenses(probe_result: dict[str, Any], index_path: Path = LICENSE_INDEX) -> list[Problem]:
    """env.engine_license: 설치판의 라이선스 원문 sha256 집합 = INDEX 의 그 판 행."""
    item, err = "env.engine_license", "engine_license_unknown"
    try:
        idx = license_index(index_path)
    except OSError:
        return [Problem(item, err, "tools/pdf2md/LICENSES/INDEX.tsv 를 읽지 못함")]
    probs = []
    for d in LICENSED:
        ver = probe_result["versions"].get(d)
        have = probe_result["licenses"].get(d)
        want = idx.get((d, ver or ""))
        if want is None:
            probs.append(
                Problem(
                    item,
                    err,
                    f"{d} {ver} 의 라이선스 원문이 동봉 목록에 없음(판이 바뀜 — 새 원문 확인 필요)",
                )
            )
        elif Counter(have or []) != Counter(want):
            probs.append(
                Problem(item, err, f"{d} {ver} 의 설치된 라이선스 원문이 동봉 원문과 다름")
            )
    return probs


def check_engine_env(
    params: Any,
    repo_root: str | Path,
    *,
    sys_class_net: str | Path = "/sys/class/net",
    check_weight_files: bool = True,
) -> tuple[list[Problem], dict[str, Any]]:
    """env.python_deps·env.engine_python·env.engine_pins·env.engine_weights·env.engine_license·env.engine_offline·env.gpu.

    params 는 ConvertParams(engine·engine_version·tier 속성). 돌려줌: (문제 목록, 잰 사실 facts). facts =
    {engine, engine_versions{mineru,docvortex,mineru_vl_utils,vllm,torch,pypdfium2}, weights_lock_sha256, network_mode,
     gpus, engine_python(<repo>/… 꼴)} — manifest engine_versions·measure pdf2md.engine·run_context 재료.
    fake 엔진이면 python_deps 만 보고 engine_versions = fake 판."""
    repo = Path(repo_root).resolve()
    probs = check_python_deps(repo)
    facts: dict[str, Any] = {"engine": params.engine}
    if params.engine == "fake":
        from .engine import fake  # noqa: PLC0415 — 엔진 레지스트리와 같은 지연 import

        facts.update(
            engine_versions=fake.versions(),
            weights_lock_sha256=None,
            network_mode="not_needed",
            gpus=[],
        )
        return probs, facts
    py = engine_python(repo)
    facts["engine_python"] = _rel(repo, py)
    if not py.exists():
        probs.append(
            Problem(
                "env.engine_python", "engine_env_missing", f"엔진 환경 파이썬 {_rel(repo, py)} 없음"
            )
        )
        return probs, facts
    standard = params.tier in WEIGHTED_TIERS
    try:
        pr = probe(py, cuda=standard, sys_class_net=sys_class_net)
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as e:
        probs.append(
            Problem(
                "env.engine_python",
                "engine_env_missing",
                f"엔진 환경 파이썬이 -I 로 돌지 않음: {e}",
            )
        )
        return probs, facts
    ev = engine_versions(pr)
    facts["engine_versions"] = ev
    facts["weights_lock_sha256"] = weights_lock_sha256(repo)
    # 판 대조
    if ev["mineru"] != params.engine_version:
        probs.append(
            Problem(
                "env.engine_pins",
                "engine_version_mismatch",
                f"설치된 mineru {ev['mineru']} ≠ 설정 판 {params.engine_version}",
            )
        )
    lock = lock_versions(repo)
    if lock.get("mineru") != ev["mineru"]:
        probs.append(
            Problem(
                "env.engine_pins",
                "engine_version_mismatch",
                f"설치된 mineru {ev['mineru']} ≠ 엔진 lock {lock.get('mineru')}",
            )
        )
    for key, dist in PIN_DISTS.items():
        if _base(ev[key]) != lock.get(dist):
            probs.append(
                Problem(
                    "env.engine_pins",
                    "engine_version_mismatch",
                    f"설치된 {dist} {ev[key]} ≠ 엔진 lock {lock.get(dist)}",
                )
            )
    if standard and check_weight_files:
        probs += check_weights(repo)
    probs += check_licenses(pr)
    # 오프라인
    mode = network_mode(sys_class_net)
    facts["network_mode"] = mode
    if mode is None:
        probs.append(
            Problem(
                "env.engine_offline",
                "engine_network_open",
                "루프백만 있는 네트워크 이름공간을 만들 수 없음(지금 이름공간에 망 장치가 있고 `unshare -rn` 이 안 됨)",
            )
        )
    try:
        menv = load_mineru_env(repo)
        missing = [
            k
            for k in ("MINERU_MODEL_SOURCE", "HF_HUB_OFFLINE", "VLLM_NO_USAGE_STATS")
            if k not in menv
        ]
        if missing:
            probs.append(
                Problem(
                    "env.engine_offline",
                    "engine_network_open",
                    f"{MINERU_ENV} 에 키 없음: {missing}",
                )
            )
    except OSError:
        probs.append(
            Problem("env.engine_offline", "engine_network_open", f"{MINERU_ENV} 를 읽지 못함")
        )
    # GPU
    gpus = gpu_info() if standard else []
    facts["gpus"] = gpus
    if standard:
        low = [g for g in gpus if g["free_mb"] < GPU_MIN_FREE_GB * 1024]
        cuda = pr.get("cuda") or {}
        if not gpus:
            probs.append(Problem("env.gpu", "gpu_unavailable", "보이는 GPU 가 없음(nvidia-smi)"))
        elif low:  # 계약 §2.4.1: 각 카드의 남은 메모리 ≥ GPU_MIN_FREE_GB(감사 PD51)
            probs.append(
                Problem(
                    "env.gpu",
                    "gpu_unavailable",
                    f"남은 메모리가 {GPU_MIN_FREE_GB} GB 미만인 GPU 가 있음(카드마다 필요): "
                    + ", ".join(f"GPU{g['index']} {g['free_mb']} MiB" for g in low),
                )
            )
        if "cuda" not in pr:
            probs.append(
                Problem(
                    "env.gpu",
                    "gpu_unavailable",
                    "엔진 환경의 CUDA 를 점검하지 못함(네트워크 없는 이름공간을 만들 수 없어 엔진 코드를 띄우지 않음)",
                )
            )
        elif not cuda.get("available"):
            probs.append(
                Problem(
                    "env.gpu",
                    "gpu_unavailable",
                    f"엔진 환경 torch 가 CUDA 를 쓰지 못함(torch {ev['torch']}, {cuda.get('error') or cuda})",
                )
            )
    return probs, facts
