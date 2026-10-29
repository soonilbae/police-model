# SPDX-License-Identifier: Apache-2.0
"""판 규약 — 도구 판은 tool.toml 이 정하고, 저장소 판은 git sha (D2-0012·D2-0046·D2-0239).

`__version__` 이 유일한 원본이다(pyproject 가 hatch 로 읽는다). sha 는
`PMODEL_GIT_SHA` env → 패키지 옆 `.git_sha` 파일(오프라인 번들 생성기가 기록) → `git rev-parse` 순.
"""
from __future__ import annotations

import os
import subprocess
from functools import lru_cache
from pathlib import Path

__version__ = "0.1.0"

MAJOR, MINOR, PATCH = (int(x) for x in __version__.split("."))

GIT_SHA_ENV = "PMODEL_GIT_SHA"
GIT_SHA_FILE = ".git_sha"
UNKNOWN_SHA = "unknown"


def _git(args: list[str], cwd: Path) -> str | None:
    try:
        r = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


@lru_cache(maxsize=1)
def git_sha() -> tuple[str, bool]:
    """(sha, dirty). 알 수 없으면 ("unknown", False) — 지어내지 않는다."""
    env = os.environ.get(GIT_SHA_ENV, "").strip()
    if env:
        return env, env.endswith("-dirty")
    here = Path(__file__).resolve().parent  # 패키지 자기 자료(.git_sha)를 찾는 용도 — 데이터 경로가 아니다
    f = here / GIT_SHA_FILE
    if f.is_file():
        s = f.read_text(encoding="utf-8").strip()
        if s:
            return s, s.endswith("-dirty")
    sha = _git(["rev-parse", "--short=12", "HEAD"], here)
    if not sha:
        return UNKNOWN_SHA, False
    status = _git(["status", "--porcelain", "--untracked-files=no"], here)
    return sha, bool(status)


def full_version() -> str:
    """`0.1.0+<sha>` 또는 `0.1.0+<sha>-dirty`."""
    sha, dirty = git_sha()
    if dirty and not sha.endswith("-dirty"):
        sha += "-dirty"
    return f"{__version__}+{sha}"
