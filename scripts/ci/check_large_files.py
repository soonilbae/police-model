#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""큰 파일 차단 — 대상 파일이 ci.toml [large_files].max_bytes 를 넘으면 위반.

허용은 [large_files].allow 에 { path, reason } 로 하나씩(사유 필수). 원천·산출물·체크포인트가 저장소에 들어오는 것을 막는다.
"""

from __future__ import annotations

import sys
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CONFIG_REL,
    Finding,
    Result,
    cfg_int,
    cfg_tables,
    require_targets,
    run,
    section,
    target_files,
)


def check(root: Path, cfg: dict, files: list[str]) -> Result:
    sec = section(cfg, "large_files", ["max_bytes"])
    limit = cfg_int(sec, "large_files", "max_bytes")
    allow: dict[str, str] = {}
    res = Result("check_large_files")
    res.hint = (
        f"원천·산출물·체크포인트는 git 밖(corpus/·output/·work/)에 둔다. 꼭 저장소에 둘 파일이면 "
        f"{CONFIG_REL} [large_files].allow 에 path·reason 으로 (상한 {limit:,} 바이트)"
    )
    for a in cfg_tables(sec, "large_files", "allow", keys=("path", "reason")):
        if not a.get("path") or not a.get("reason"):
            res.findings.append(
                Finding(CONFIG_REL, "allow", f"허용 항목에 path·reason 이 다 있지 않다: {a!r}")
            )
            continue
        allow[str(a["path"])] = str(a["reason"])
    used: set[str] = set()
    for rel in target_files(root, files):
        res.checked += 1
        size = (root / rel).stat().st_size
        if size <= limit:
            continue
        f = Finding(rel, "large-file", f"{size:,} 바이트 > 상한 {limit:,}")
        if rel in allow:
            used.add(rel)
            res.known.append((f, allow[rel]))
        else:
            res.findings.append(f)
    require_targets(res, files)
    if not files:  # 낡은 허용(파일이 없거나 상한 아래로 줄었음)은 전체 검사 때만 센다
        for rel in sorted(set(allow) - used):
            res.findings.append(
                Finding(
                    CONFIG_REL,
                    "allow",
                    f"허용 {rel!r} 가 상한을 넘는 대상이 아니다 — 목록에서 지운다",
                )
            )
    return res


def main(argv: list[str] | None = None) -> int:
    return run(argv, __doc__.splitlines()[0], check)


if __name__ == "__main__":
    sys.exit(main())
