# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(S·T·J·O·P)·계약 오류 이름(TextInInput)·판정 표의 원자 이름
"""파라미터(config 값) → 판정식 Spec · config 사본 · 분석 코드 지문 · 판 기록(docs/tools/verdict.md §4·§5).

`analysis_code_sha256` 는 `ANALYSIS_MODULES`(stats.py·table.py·judge.py — 패키지 안 상대 경로 정렬)의 경로와 바이트에서 셈한다.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import os
import platform
import subprocess
from pathlib import Path
from typing import Any

from . import TOOL_VERSION
from . import stats as S
from . import table as T
from .judge import Spec
from .params import CONFIG_PATHS, VerdictParams

PKG_DIR = Path(__file__).resolve().parent
ANALYSIS_MODULES = ("pmodel_verdict/judge.py", "pmodel_verdict/stats.py", "pmodel_verdict/table.py")
REPO_ROOT = Path(__file__).resolve().parents[4]


def spec_from_params(p: VerdictParams) -> Spec:
    if p.trend_rule is None:
        raise ValueError("trend_rule 이 비었음")
    return Spec(
        tasks=tuple(sorted(p.g1_tasks)),
        weight_mode=p.g1_task_weight,
        worse_mode=p.g1_any_task_negative,
        stop_threshold_pp=float(p.pilot_gain_threshold_pp),
        trend_rule=p.trend_rule,
        checkpoints=tuple(float(x) for x in p.learning_curve_checkpoints),
        n_boot=p.bootstrap_n,
        pilot_seeds=p.pilot_seeds,
        polqa_subject_subscores=p.polqa_subject_subscores,
    )


def config_snapshot(p: VerdictParams) -> dict[str, Any]:
    """config 점 경로 → 값(JSON 꼴). 파라미터 한 개가 config 키 한 개."""
    dumped = p.model_dump(mode="json")
    return {path: dumped[name] for name, path in sorted(CONFIG_PATHS.items(), key=lambda kv: kv[1])}


def snapshot_diff(now: dict[str, Any], then: dict[str, Any]) -> list[str]:
    keys = sorted(set(now) | set(then))
    return [
        f"config {k}: 등록 {then.get(k)!r} → 지금 {now.get(k)!r}"
        for k in keys
        if now.get(k) != then.get(k)
    ]


def analysis_modules(base: Path = PKG_DIR.parent) -> list[dict[str, str]]:
    """[{path, sha256}] — 경로 정렬. base = 패키지가 든 디렉터리(src)."""
    out = []
    for rel in sorted(ANALYSIS_MODULES):
        out.append({"path": rel, "sha256": hashlib.sha256((base / rel).read_bytes()).hexdigest()})
    return out


def analysis_code_sha256(mods: list[dict[str, str]]) -> str:
    """모듈 목록(경로 정렬)의 경로와 파일 sha256 에서 셈한 하나의 지문."""
    h = hashlib.sha256()
    for m in sorted(mods, key=lambda x: x["path"]):
        h.update(m["path"].encode() + b"\0" + m["sha256"].encode() + b"\n")
    return h.hexdigest()


def repo_commit() -> str:
    """만든 때의 저장소 커밋(되돌릴 판을 찾는 표지 — 정체 대조는 sha256 이 함). env PMODEL_REPO_COMMIT 이 우선, 없으면 git, 못 읽으면 `unavailable`."""
    env = os.environ.get("PMODEL_REPO_COMMIT")
    if env:
        return env
    try:
        r = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        v = r.stdout.strip()
        return v if r.returncode == 0 and len(v) == 40 else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def versions() -> dict[str, Any]:
    try:
        npv = importlib.metadata.version("numpy")
    except importlib.metadata.PackageNotFoundError:
        npv = "none"
    return {
        **S.VERSIONS,
        "table": T.TABLE_VERSION,
        "numpy": npv,
        "python": platform.python_version(),
        "verdict_tool": TOOL_VERSION,
    }
