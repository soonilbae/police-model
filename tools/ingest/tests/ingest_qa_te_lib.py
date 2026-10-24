# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 제품 모듈은 늦게 import
"""QA 어댑터 독립 시험(test-engineer) 공통 — 합성 corpus 를 `register --params`(정식 진입)로 subprocess 실행.

제품 소스 사본(src=)으로도 돌린다: 음성 대조·소스 digest 시험. 사본은 `<root>/tools/ingest/src` 모양으로 두어야 소스 digest 의
상대경로가 저장소와 같아진다(register.source_digest 의 기준 = src 의 세 단계 위).
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import ingest_golden_lib as G

FIX = G.FIXTURES


def te_module():
    spec = importlib.util.spec_from_file_location(
        "make_synthetic_qa_te", FIX / "make_synthetic_qa_te.py"
    )
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    return mk


def run_qa(
    adapter: str,
    corpus: Path,
    out: Path,
    *,
    src: Path | None = None,
    timeout: int = 300,
    extra: tuple[str, ...] = (),
    params: dict[str, Any] | None = None,
) -> subprocess.CompletedProcess:
    """params = `register --params` 꾸러미를 직접 줌(없으면 fixture 의 params(adapter))."""
    mk = te_module()
    work = out.parent / f"_run_{adapter}"
    work.mkdir(parents=True, exist_ok=True)
    pf = work / "params.json"
    pf.write_text(json.dumps(params or mk.params(adapter), ensure_ascii=False), encoding="utf-8")
    site = work / "_offline_site"
    site.mkdir(exist_ok=True)
    (site / "sitecustomize.py").write_text(G._OFFLINE_SITE, encoding="utf-8")
    env = dict(os.environ)
    for k in ("PMODEL_CONFIG", "PMODEL_CORPUS", "PMODEL_OUTPUT", "PMODEL_WORK"):
        env.pop(k, None)
    env["PYTHONPATH"] = os.pathsep.join([str(site), str(src or G.TOOL / "src")])
    cmd = [
        sys.executable,
        "-m",
        "pmodel_ingest",
        "register",
        "--params",
        str(pf),
        "--corpus-dir",
        str(corpus),
        "--out",
        str(out),
        "--workers",
        "1",
        *extra,
    ]
    return subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)


def stem(adapter: str) -> str:
    return {"p115": "aihub-115", "mrc016": "aihub-mrc016"}[adapter]


def arts(out: Path, adapter: str) -> dict[str, Path]:
    a = G.find_artifacts(out)
    s = stem(adapter)
    return {k: G.one(a, f"{s}-{k}") for k in ("raw", "text", "qa") if f"{s}-{k}" in a}


def status(out: Path, adapter: str) -> dict[str, Any]:
    mk = te_module()
    return G.status_json(out, mk.params(adapter)["params"]["source"]) or {}


def src_base() -> Path:
    """시험이 「저장소 소스」로 쓰는 디렉터리. 음성 대조 때만 환경변수 PMODEL_TE_SRC_BASE 로 망가뜨린 사본을 준다
    (그 사본도 `<어딘가>/tools/ingest/src` 모양이어야 소스 digest 가 같은 상대경로로 계산됨)."""
    return Path(os.environ.get("PMODEL_TE_SRC_BASE") or G.TOOL / "src")


def copy_src(root: Path) -> Path:
    """제품 소스 사본 — `<root>/tools/ingest/src`(소스 digest 상대경로가 저장소와 같음)."""
    dst = root / "tools" / "ingest" / "src"
    shutil.copytree(src_base(), dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def product_postcheck_qa(
    qa_dir: Path, *, adapter: str, corpus: Path, raw_dir: Path, text_dir: Path | None
) -> list[str]:
    from pmodel_ingest import qachecks
    from pmodel_ingest._vendor import manifest as M
    from pmodel_ingest.params import RegisterParams

    params = RegisterParams.model_validate(te_module().params(adapter)["params"])
    mf = M.read_manifest(qa_dir) or json.loads(
        (qa_dir / "manifest.json").read_text(encoding="utf-8")
    )
    return qachecks.postcheck_qa(
        qa_dir,
        params=params,
        corpus=corpus,
        raw_dir=raw_dir,
        text_dir=text_dir,
        expected_params_hash=mf.get("params_hash"),
    )
