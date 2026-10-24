#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""비밀값 탐지 — 대상 텍스트 파일에서 ci.toml [secrets.patterns] 정규식에 걸리는 줄을 찾는다.

값 자체는 출력하지 않는다(앞 4자와 길이만). 같은 줄에 [secrets].allow_marker 가 있으면 넘긴다.
비밀값은 `.env`(git 밖)에 두고 설정에는 환경변수 이름만 적는다(layout 「공학 관행」 비밀).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CheckError,
    Finding,
    Result,
    cfg_int,
    cfg_str,
    require_targets,
    run,
    section,
    target_files,
)


def _compile(patterns: dict) -> dict[str, re.Pattern[str]]:
    if not isinstance(patterns, dict) or not patterns:
        raise CheckError("[secrets.patterns] 가 비었다")
    out = {}
    for name, rx in patterns.items():
        if not isinstance(rx, str) or not rx:
            raise CheckError(
                f"[secrets.patterns].{name} 는 빈 칸이 아닌 정규식 문자열이어야 한다 (값 {rx!r})"
            )
        try:
            out[name] = re.compile(rx)
        except re.error as e:
            raise CheckError(f"[secrets.patterns].{name} 정규식 오류: {e}") from e
    return out


def _mask(s: str) -> str:
    return f"{s[:4]}…({len(s)}자)"


def check(root: Path, cfg: dict, files: list[str]) -> Result:
    sec = section(cfg, "secrets", ["patterns", "allow_marker", "max_scan_bytes"])
    pats = _compile(sec["patterns"])
    marker = cfg_str(sec, "secrets", "allow_marker")
    cap = cfg_int(sec, "secrets", "max_scan_bytes")
    res = Result("check_secrets")
    res.hint = (
        "값을 지우고 .env(git 밖)로 옮겨 설정에는 환경변수 이름만 적는다. 한 번이라도 커밋했으면 "
        f"그 값은 폐기·재발급한다. 시험용 가짜 값이면 같은 줄에 `{marker}`"
    )
    for rel in target_files(root, files):
        data = (root / rel).read_bytes()[:cap]
        if b"\0" in data[:8192]:
            continue  # 이진 파일(큰 파일 검사가 따로 막는다)
        res.checked += 1
        text = data.decode("utf-8", "replace")
        for n, line in enumerate(text.splitlines(), 1):
            if marker in line:
                continue
            for name, rx in pats.items():
                m = rx.search(line)
                if m:
                    res.findings.append(Finding(rel, name, f"비밀값 의심 {_mask(m.group(0))}", n))
    require_targets(res, files)
    return res


def main(argv: list[str] | None = None) -> int:
    return run(argv, __doc__.splitlines()[0], check)


if __name__ == "__main__":
    sys.exit(main())
