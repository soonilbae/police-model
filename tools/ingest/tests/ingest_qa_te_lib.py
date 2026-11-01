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


# 계약 판 11(ingest.md §16.2): 표본 전용 잠금이 걸리는 어댑터 여섯 — 표본 없이 끝까지 돌리려면 같은 output_dir 에 같은 설정의 표본 실행 산출물이 있고
# 그 raw id 12자를 `full_run_approval` 로 줘야 한다. 판 9·10 시험은 「표본 없이 돌리는」 것이 본뜻이 아니므로 run_qa 가 표본을 먼저 돌려 승인 값을 채운다.
LOCKED_ADAPTERS = (
    "replay",
    "oasst2",
    "hf_sft_pairs",
    "hf_sft_chat",
    "square",
    "nemotron_safety",
    "json_records",
    "json_qa_records",
    "dialogue_records",
    "mrc_paragraphs",
)  # json_records = 판 14(§19.4). register_files 는 raw 만 내는 값싼 등록이라 잠그지 않기로 함
APPROVAL_DECISION = "D2-0254"


def _exec(
    adapter: str,
    corpus: Path,
    out: Path,
    *,
    params: dict[str, Any],
    extra: tuple[str, ...],
    src: Path | None,
    timeout: int,
    name: str = "params.json",
    site_extra: str = "",
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    work = out.parent / f"_run_{adapter}"
    work.mkdir(parents=True, exist_ok=True)
    pf = work / name
    pf.write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
    site = work / "_offline_site"
    site.mkdir(exist_ok=True)
    (site / "sitecustomize.py").write_text(
        G._OFFLINE_SITE + site_extra, encoding="utf-8"
    )  # site_extra: 시험이 실행 중 함수를 바꿔 끼우는 코드(판 12 묶음 실패 시험)
    env = dict(os.environ)
    for k in ("PMODEL_CONFIG", "PMODEL_CORPUS", "PMODEL_OUTPUT", "PMODEL_WORK"):
        env.pop(k, None)
    env.update(env_extra or {})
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


def sample_raw_id(out: Path, source: str) -> str | None:
    """out 의 그 원천 raw 산출물 중 표본 실행(resolved_config params.sample ≠ null)의 디렉터리 이름(id 12자) — 없으면 None."""
    import ingest_v3_lib as V3

    for d in G.find_artifacts(out).get(source.replace("_", "-") + "-raw", []):
        if (V3.read_resolved(d)[1].get("params") or {}).get("sample"):
            return d.name
    return None


def run_qa(
    adapter: str,
    corpus: Path,
    out: Path,
    *,
    src: Path | None = None,
    timeout: int = 300,
    extra: tuple[str, ...] = (),
    params: dict[str, Any] | None = None,
    approve: bool = True,
    force_approve: bool = False,
) -> subprocess.CompletedProcess:
    """params = `register --params` 꾸러미를 직접 줌(없으면 fixture 의 params(adapter)).

    approve(판 11): 표본 전용 잠금 어댑터를 표본 없이(params.sample·`--sample` 둘 다 없음) 돌리고 승인 값도 안 줬으면, 같은 out 에 같은 설정의
    표본(파일 하나·행 1)을 먼저 돌려 그 raw id 로 승인 값을 채운다 — 잠금을 시험하는 시험은 approve=False."""
    mk = te_module()
    pk = params or mk.params(adapter)
    p = pk["params"]
    if (
        approve
        and p.get("adapter") in LOCKED_ADAPTERS
        and (
            force_approve or (not p.get("sample") and "--sample" not in extra)
        )  # force_approve: 실질 전체 표본(판 12 ⑥)도 승인 값이 필요
        and not p.get("full_run_approval")
    ):
        # 판 12 ⑥: 고른 파일이 전부이고 행 상한도 없으면 「실질 전체 표본」이라 승인이 필요하다 → 표본은 파일 하나 + 행 1(oasst2 는 행 상한이 없어 파일 하나만)
        pre_sample = (
            {"files": 1}
            if p.get("adapter") in ("oasst2", "register_files")
            else {"files": 1, "rows_per_file": 1}
        )
        pre = {**pk, "params": {**p, "sample": pre_sample}}
        pr = _exec(
            adapter,
            corpus,
            out,
            params=pre,
            extra=(),
            src=src,
            timeout=timeout,
            name="params_pre.json",
        )
        rid = sample_raw_id(out, p["source"]) if pr.returncode == 0 else None
        if rid:
            pk = {**pk, "params": {**p, "full_run_approval": f"{APPROVAL_DECISION}@{rid}"}}
    return _exec(adapter, corpus, out, params=pk, extra=extra, src=src, timeout=timeout)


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
