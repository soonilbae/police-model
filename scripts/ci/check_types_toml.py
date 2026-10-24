#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""TOML 파서 검사 — 대상 *.toml 전부를 tomllib 로 읽고, 타입 사전은 spine 로더(strict)로 한 번 더 읽는다.

TOML 문법 오류·중복 키는 tomllib 가, 타입 사전의 없는 타입 참조·is_a 순환·필드 오타 의심은
`pmodel_core.spec.load_types(strict=True)` 가 잡는다(규칙을 여기서 다시 쓰지 않는다).
"""

from __future__ import annotations

import importlib
import sys
import tomllib
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CheckError,
    Finding,
    Result,
    cfg_str,
    matches_any,
    run,
    section,
    target_files,
)


def _spine_problems(root: Path, spine_src: str, types_rel: str) -> list[str]:
    src = (root / spine_src).resolve()
    if not (src / "pmodel_core" / "spec.py").is_file():
        raise CheckError(f"spine 로더가 없다: {src}/pmodel_core/spec.py")
    sys.path.insert(0, str(src))
    try:
        spec = importlib.import_module("pmodel_core.spec")
    except ImportError as e:
        raise CheckError(f"spine 로더를 불러오지 못했다: {e}") from e
    finally:
        sys.path.remove(str(src))
    try:
        reg = spec.load_types(root / types_rel, strict=False)  # 문제 목록을 그대로 받아 줄마다 보고
    except (OSError, UnicodeDecodeError, ValueError, TypeError) as e:
        # 로더가 문제 목록 대신 예외로 끝나는 입력 — 추적 출력 없이 위반 한 줄로 낸다(로더는 여기서 고치지 않음)
        return [f"spine 로더가 읽지 못했다: {type(e).__name__}: {e}"]
    return list(reg.problems)


def check(root: Path, cfg: dict, files: list[str]) -> Result:
    sec = section(cfg, "types_toml", ["types", "spine_src", "toml_glob"])
    types_rel = cfg_str(sec, "types_toml", "types")
    spine_src = cfg_str(sec, "types_toml", "spine_src")
    toml_glob = cfg_str(sec, "types_toml", "toml_glob")
    res = Result("check_types_toml")
    res.hint = (
        "위반 줄의 TOML 문법·인코딩(UTF-8)을 고친다. [types-spec] 은 타입 사전 항목 문제 — "
        f"{types_rel} 머리 주석의 읽는 법을 따른다"
    )
    targets = [r for r in target_files(root, files) if matches_any(r, [toml_glob])]
    broken: set[str] = set()
    if not files and types_rel not in targets:
        res.findings.append(
            Finding(types_rel, "missing", "타입 사전이 대상 파일에 없다(지워졌거나 git 밖)")
        )
    for rel in targets:
        res.checked += 1
        try:
            with open(root / rel, "rb") as f:
                tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            broken.add(rel)
            res.findings.append(Finding(rel, "toml-syntax", str(e)))
        except UnicodeDecodeError as e:
            broken.add(rel)
            res.findings.append(Finding(rel, "toml-encoding", f"UTF-8 이 아니다: {e}"))
    # 문법·인코딩이 깨진 타입 사전은 이미 한 줄로 보고했다 — spine 로더로 다시 읽지 않는다
    if types_rel in targets and types_rel not in broken:
        for prob in _spine_problems(root, spine_src, types_rel):
            res.findings.append(Finding(types_rel, "types-spec", prob))
    return res


def main(argv: list[str] | None = None) -> int:
    return run(argv, __doc__.splitlines()[0], check)


if __name__ == "__main__":
    sys.exit(main())
