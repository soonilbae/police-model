#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""라이선스 머리줄 — [license_header].include 에 드는 파일의 앞 within_lines 줄 안에 required 문구가 있어야 한다.

머리줄을 바로 붙일 수 없는 파일(바이트가 계보 키에 들어가는 소스 등)은 [[license_header.known_gap]] 에 사유와 함께 둔다.
"""

from __future__ import annotations

import sys
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CONFIG_REL,
    GAP_KEYS,
    Finding,
    Result,
    cfg_bool,
    cfg_int,
    cfg_str,
    cfg_strs,
    cfg_tables,
    matches_any,
    require_targets,
    run,
    section,
    split_known,
    target_files,
)


def check(root: Path, cfg: dict, files: list[str]) -> Result:
    name = "license_header"
    sec = section(cfg, name, ["required", "within_lines", "include"])
    required = cfg_str(sec, name, "required")
    within = cfg_int(sec, name, "within_lines")
    include = cfg_strs(sec, name, "include", nonempty=True)
    exclude = cfg_strs(sec, name, "exclude")
    skip_empty = cfg_bool(sec, name, "skip_empty", default=True)
    gaps = cfg_tables(sec, name, "known_gap", keys=GAP_KEYS)
    res = Result("check_license_header")
    res.hint = (
        f"앞 {within}줄 안에 `# {required}` 를 넣는다. 계보 키 때문에 못 넣는 파일이면 "
        f"{CONFIG_REL} 의 [[license_header.known_gap]] 에 glob·reason 으로"
    )
    raw: list[Finding] = []
    for rel in target_files(root, files):
        if not matches_any(rel, include) or matches_any(rel, exclude):
            continue
        data = (root / rel).read_bytes()
        if skip_empty and not data.strip():
            continue
        res.checked += 1
        head = data.decode("utf-8", "replace").splitlines()[:within]
        if not any(required in line for line in head):
            raw.append(Finding(rel, "license-header", f"앞 {within}줄 안에 {required!r} 가 없다"))
    require_targets(res, files)
    split_known(res, raw, gaps, full_scan=not files)
    return res


def main(argv: list[str] | None = None) -> int:
    return run(argv, __doc__.splitlines()[0], check)


if __name__ == "__main__":
    sys.exit(main())
