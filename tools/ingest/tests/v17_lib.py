# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 17(ingest.md §22 — 실행 규약·by_key·설정 나누기·작은 결함·겹침 대조) 독립 시험 공통(test-engineer).

저장소 사본(도구 소스는 한 번만 복사해 모든 사본이 같은 바이트 = 같은 소스 지문)에서 spine(`pmodel`)을 하위 프로세스로 돌리고, 같은 입력으로 shim(`python -m pmodel_ingest register --recipe …`)도 돌려 대조한다.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import ingest_golden_lib as G

ROOT = G.ROOT
REAL = ROOT / "recipes" / "police"
TOML = 'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "out"\nwork_dir = "work"\n'


def copy_tools(dst: Path) -> Path:
    """도구 소스 한 번 복사. 음성 대조(env PMODEL_TE_SRC_BASE)면 ingest 소스만 그 사본으로 바꿔 spine·shim 이 같은(망가진) 소스를 쓴다."""
    shutil.copytree(
        ROOT / "tools", dst, ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc")
    )
    if os.environ.get("PMODEL_TE_SRC_BASE"):
        shutil.rmtree(dst / "ingest" / "src")
        shutil.copytree(
            Path(os.environ["PMODEL_TE_SRC_BASE"]),
            dst / "ingest" / "src",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return dst


def repo_copy(base: Path, name: str, shared_tools: Path) -> Path:
    """recipes/police(config.local 뺀 것) + 도구 소스 + pmodel.toml 의 저장소 사본(spine 이 돌 수 있는 꼴)."""
    root = base / name
    shutil.copytree(
        REAL, root / "recipes" / "police", ignore=shutil.ignore_patterns("config.local.yaml")
    )
    shutil.copytree(shared_tools, root / "tools")
    (root / "pmodel.toml").write_text(TOML, encoding="utf-8")
    return root


def spine(root: Path, *args: str, timeout: float = 300):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    doc = None
    if "--json" in args:
        try:
            doc = json.loads(p.stdout)
        except ValueError:
            doc = None
    return p, doc


def tree_digest(d: Path) -> dict[str, str]:
    """디렉터리 안 모든 파일의 {상대경로: sha256} — 산출물 바이트 불변 대조."""
    return {
        str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def arts_of(out: Path, key: str) -> dict[str, Path]:
    a = G.find_artifacts(out)
    stem = key.replace("_", "-")
    res: dict[str, Path] = {}
    for k in ("raw", "text", "qa"):
        lst = a.get(f"{stem}-{k}", [])
        if lst:
            res[k] = sorted(lst, key=lambda d: (d / "manifest.json").stat().st_mtime)[-1]
    return res


def ids_of(arts: dict[str, Path]) -> dict[str, tuple[str, str]]:
    return {
        k: (G.manifest(v)["content_id"], G.manifest(v)["derivation_key"]) for k, v in arts.items()
    }


def by_key_lines(out: Path, key: str) -> list[dict[str, Any]]:
    p = out / "_runs" / "register" / key / "by_key.jsonl"
    return (
        [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        if p.is_file()
        else []
    )
