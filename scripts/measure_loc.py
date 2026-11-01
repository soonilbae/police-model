#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""spine 규모 상한 측정(D2-0046) — 넘으면 종료코드 1.

- spine 줄 수: packages/pmodel-core/src/pmodel_core/**/*.py 코드 줄 수(빈 줄·주석 줄 제외) ≤ 7,000 (사람 결정 D2-0147 ④ 의 6,000 을 D2-0289 로 7,000 으로 올림 — 전체 줄은 기록만)
- 도구 중앙값 2배: spine 코드 줄 수 ≤ 2 × median(tools/*/src/**/*.py 코드 줄 수). 코드가 있는 도구가 없으면 「잴 수 없음」
- 런타임 의존: packages/pmodel-core/pyproject.toml [project].dependencies 개수 ≤ 10

저장소 루트는 이 스크립트의 인자 `--root`(기본: 현재 디렉터리에서 위로 pmodel.toml.example 이 있는 곳).
"""

from __future__ import annotations

import argparse
import statistics
import sys
import tomllib
from pathlib import Path

SPINE_MAX_LINES = 7000
SPINE_MAX_DEPS = 10
MEDIAN_FACTOR = 2


def find_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / "pmodel.toml.example").is_file() or (d / "pmodel.toml").is_file():
            return d
    raise SystemExit(f"저장소 루트를 찾지 못했다(pmodel.toml.example 이 있는 곳): {start}")


def count_lines(src: Path) -> tuple[int, int, int]:
    """(파일 수, 물리 줄 수, 빈 줄·주석 줄을 뺀 줄 수)."""
    files = (
        sorted(p for p in src.rglob("*.py") if "__pycache__" not in p.parts) if src.is_dir() else []
    )
    phys = code = 0
    for p in files:
        for line in p.read_text(encoding="utf-8").splitlines():
            phys += 1
            s = line.strip()
            if s and not s.startswith("#"):
                code += 1
    return len(files), phys, code


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None)
    args = ap.parse_args()
    root = (args.root or find_root(Path.cwd().resolve())).resolve()

    failures: list[str] = []
    nf, spine, spine_code = count_lines(root / "packages/pmodel-core/src/pmodel_core")
    print(
        f"spine  pmodel_core: 파일 {nf}  코드 줄 {spine_code}  (전체 줄 {spine})  상한 {SPINE_MAX_LINES}"
    )
    if spine_code > SPINE_MAX_LINES:
        failures.append(f"spine 코드 줄 수 {spine_code} > {SPINE_MAX_LINES}")

    tool_lines: dict[str, int] = {}
    tools_dir = root / "tools"
    for d in (
        sorted(p for p in tools_dir.iterdir() if p.is_dir() and not p.name.startswith("_"))
        if tools_dir.is_dir()
        else []
    ):
        n, phys, code = count_lines(d / "src")
        print(f"tool   {d.name:<10} 파일 {n}  코드 줄 {code}  (전체 줄 {phys})")
        if code > 0:
            tool_lines[d.name] = code
    if tool_lines:
        med = statistics.median(tool_lines.values())
        limit = MEDIAN_FACTOR * med
        print(
            f"도구 중앙값 {med:g} 코드 줄 (코드가 있는 도구 {len(tool_lines)}개) → spine 상한 {limit:g}"
        )
        if spine_code > limit:
            failures.append(
                f"spine 코드 줄 수 {spine_code} > 도구 중앙값 {med:g} × {MEDIAN_FACTOR}"
            )
    else:
        print("도구 중앙값: 잴 수 없음 — 코드가 있는 도구가 아직 없다(통과가 아니라 미측정)")

    pp = root / "packages/pmodel-core/pyproject.toml"
    deps = tomllib.loads(pp.read_text(encoding="utf-8")).get("project", {}).get("dependencies", [])
    print(f"spine 런타임 의존 {len(deps)}개 {deps}  상한 {SPINE_MAX_DEPS}")
    if len(deps) > SPINE_MAX_DEPS:
        failures.append(f"spine 의존 {len(deps)} > {SPINE_MAX_DEPS}")

    if failures:
        print("상한 초과:\n  " + "\n  ".join(failures))
        return 1
    print("상한 안")
    return 0


if __name__ == "__main__":
    sys.exit(main())
