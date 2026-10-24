#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""ruff 를 ci.toml [ruff] 범위로 부른다 — pre-commit 과 CI 가 같은 범위를 쓰게.

    python3 -I scripts/ci/run_ruff.py check  [파일 …]   # ruff check
    python3 -I scripts/ci/run_ruff.py format [파일 …]   # ruff format --check (고치지 않음)

ruff 규칙 자체는 루트 pyproject.toml [tool.ruff] 가 정본이다. 대상 = paths 아래 .py·.pyi 중 git 이 추적하거나
화이트리스트를 통과한 파일(파일 인자가 있으면 그중 범위 안의 것), exclude 는 뺀다.
[[ruff.known_gap]](glob·rule·reason)에 걸리는 파일은 막지 않고 따로 재어 건수와 사유를 낸다 — rule 은
check 또는 format(그 모드에서만 뺌), 비우면 둘 다. 저장소 전체를 볼 때 위반이 0건인 공백 항목은 낡은 목록이라 실패.
ruff 는 이 파이썬의 `-m ruff` → <root>/.venv/bin/ruff → PATH 순으로 찾고 uv.lock 의 판과 같은 것을 쓴다
(같은 판이 없으면 첫 후보로 돌며 stderr 로 알림). 못 찾으면 끝 코드 2.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CONFIG_REL,
    GAP_KEYS,
    KNOWN_SHOW,
    CheckError,
    cfg_strs,
    cfg_tables,
    find_root,
    glob_regex,
    load_config,
    repo_files,
    section,
    target_files,
)

MODES = ("check", "format")


def _in_scope(rel: str, paths: list[str], exclude: list[str]) -> bool:
    def under(base: str) -> bool:
        return rel == base or rel.startswith(base.rstrip("/") + "/")

    return rel.endswith((".py", ".pyi")) and any(map(under, paths)) and not any(map(under, exclude))


def locked_ruff(root: Path) -> str | None:
    """uv.lock 에 잠근 ruff 판. 판의 정본은 lock 이다(`uv sync --locked` 가 까는 판 — 다른 곳에 베끼면 조용히 낡는다)."""
    try:
        lock = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    pkgs = lock.get("package", [])
    return next(
        (p.get("version") for p in pkgs if isinstance(p, dict) and p.get("name") == "ruff"), None
    )


def ruff_cmd(root: Path | None = None) -> list[str]:
    """ruff 실행 명령. 후보 = 이 파이썬의 `-m ruff` → <root>/.venv/bin/ruff → PATH 의 ruff.
    uv.lock 의 판과 같은 첫 후보를 쓰고, 같은 판이 없으면 첫 후보를 쓰되 stderr 로 알린다."""
    cands = [[sys.executable, "-m", "ruff"]]
    if root is not None and (root / ".venv/bin/ruff").is_file():
        cands.append([str(root / ".venv/bin/ruff")])
    exe = shutil.which("ruff")
    if exe:
        cands.append([exe])
    want = locked_ruff(root) if root is not None else None
    found: list[tuple[list[str], str]] = []
    for c in cands:
        try:
            probe = subprocess.run([*c, "--version"], capture_output=True, check=False)
        except OSError:
            continue
        if probe.returncode != 0:
            continue
        out = (
            probe.stdout.decode("utf-8", "replace")
            if isinstance(probe.stdout, bytes)
            else str(probe.stdout)
        )
        ver = (out.split() or ["?"])[-1]
        if want is not None and ver == want:
            return c
        found.append((c, ver))
    if found:
        c, ver = found[0]
        why = (
            f"uv.lock 의 판 {want} 과 다르다"
            if want
            else "uv.lock 에서 ruff 판을 읽지 못해 대조하지 않았다"
        )
        sys.stderr.write(
            f"알림: ruff {ver}({' '.join(c)}) 로 돈다 — {why}. "
            "잠근 판으로 돌리려면 `uv run --offline python3 -I scripts/ci/run_ruff.py …`\n"
        )
        return c
    raise CheckError(
        "ruff 를 찾지 못했다 — `uv run --offline python3 -I scripts/ci/run_ruff.py …` 로 부른다"
    )


def load_gaps(sec: dict) -> list[dict]:
    gaps = cfg_tables(sec, "ruff", "known_gap", keys=GAP_KEYS)
    for i, g in enumerate(gaps):
        if "glob" not in g:
            raise CheckError(f"ci.toml [ruff].known_gap[{i}] 에 glob 이 없다")
        if g.get("rule", MODES[0]) not in MODES:
            raise CheckError(
                f"ci.toml [ruff].known_gap[{i}].rule 은 {' 또는 '.join(MODES)}(비우면 둘 다) — 값 {g['rule']!r}"
            )
    return gaps


def gap_of(rel: str, gaps: list[dict], mode: str) -> int | None:
    """rel 을 덮는 첫 공백 항목 번호(그 모드에 해당하는 것만). 순서가 곧 우선순위."""
    for i, g in enumerate(gaps):
        if g.get("rule", mode) == mode and glob_regex(g["glob"]).match(rel):
            return i
    return None


def sub_args(mode: str) -> list[str]:
    return (
        ["check", "--force-exclude"]
        if mode == "check"
        else ["format", "--check", "--force-exclude"]
    )


def count_violations(cmd: list[str], mode: str, root: Path, files: list[str]) -> Counter[str]:
    """공백 범위 파일의 위반 수(파일별). check = 진단 수, format = 다시 써야 할 파일(1)."""
    if not files:
        return Counter()
    extra = ["--output-format", "json"] + (["--exit-zero"] if mode == "check" else [])
    r = subprocess.run(
        [*cmd, *sub_args(mode), *extra, *files],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        if r.returncode not in (0, 1):
            raise ValueError(f"끝 코드 {r.returncode}")
        rows = json.loads(r.stdout or "[]")
        return Counter(Path(d["filename"]).resolve().relative_to(root).as_posix() for d in rows)
    except (ValueError, KeyError, TypeError) as e:
        raise CheckError(
            f"알려진 공백 범위를 재지 못했다(ruff {mode} json): {e} {r.stderr[-300:]}"
        ) from e


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=list(MODES))
    ap.add_argument("--root", type=Path, default=None)
    ap.add_argument("--config", type=Path, default=None)
    ap.add_argument("files", nargs="*")
    a = ap.parse_args(argv)
    try:
        root = a.root.resolve() if a.root else find_root(Path.cwd())
        sec = section(load_config(a.config or root / CONFIG_REL), "ruff", ["paths"])
        paths = cfg_strs(sec, "ruff", "paths", nonempty=True)
        exclude = cfg_strs(sec, "ruff", "exclude")
        gaps = load_gaps(sec)
        if a.files:  # pre-commit: 범위 밖 파일만이면 ruff 없이도 넘김(옛 동작 그대로)
            scoped = [r for r in target_files(root, a.files) if _in_scope(r, paths, exclude)]
            if not scoped:
                sys.stdout.write("run_ruff: 범위 안 파일 없음 — 넘김\n")
                return 0
        cmd = ruff_cmd(root)  # 도구가 없으면 대상을 세기 전에 끝 코드 2
        if not a.files:
            scoped = [r for r in repo_files(root) if _in_scope(r, paths, exclude)]
        if not scoped:
            raise CheckError(
                "run_ruff: 전체 검사인데 대상 파일이 0개다 — [ruff] paths·.gitignore 를 확인"
            )
        gapped: dict[str, int] = {}
        targets: list[str] = []
        for rel in scoped:
            i = gap_of(rel, gaps, a.mode)
            if i is None:
                targets.append(rel)
            else:
                gapped[rel] = i
        known = count_violations(cmd, a.mode, root, sorted(gapped))
    except CheckError as e:
        sys.stderr.write(f"검사를 하지 못했다: {e}\n")
        return 2
    ex = ["--config", f"extend-exclude = {json.dumps(exclude)}"] if exclude else []
    rc = 0
    if targets:
        rc = subprocess.run(
            [*cmd, *sub_args(a.mode), *ex, *targets], cwd=root, check=False
        ).returncode
    sys.stdout.flush()
    if rc == 1:
        fix = "ruff check --fix <파일>" if a.mode == "check" else "ruff format <파일>"
        sys.stderr.write(
            f"다음: `uv run --offline {fix}` 로 고친다(규칙은 pyproject.toml [tool.ruff]). 고칠 수 없는 범위면 "
            f"{CONFIG_REL} 의 [[ruff.known_gap]] 에 glob·rule·reason 으로\n"
        )
    stale = []
    for i, g in enumerate(gaps):
        if g.get("rule", a.mode) != a.mode:
            continue
        files = sorted(r for r, j in gapped.items() if j == i and known[r])
        n = sum(known[r] for r in files)
        if not g.get("reason"):
            stale.append(f"{CONFIG_REL}: [known-gap] 알려진 공백 {g['glob']!r} 에 사유가 없다")
        elif n:
            shown = ", ".join(files[:KNOWN_SHOW])
            more = f" 외 {len(files) - KNOWN_SHOW}개" if len(files) > KNOWN_SHOW else ""
            sys.stdout.write(f"  알려진 공백 {n}건 — {g['reason']} ({shown}{more})\n")
        elif not a.files:
            stale.append(
                f"{CONFIG_REL}: [known-gap] 알려진 공백 {g['glob']!r} ({a.mode}) 에 걸리는 위반이 없다"
                " — 고쳤으면 목록에서 지운다"
            )
    for line in stale:
        sys.stdout.write(line + "\n")
    sys.stdout.write(
        f"run_ruff {a.mode}: 대상 {len(targets)}개, 알려진 공백 범위 {len(gapped)}개"
        f"(위반 {sum(known.values())}건 — 막지 않음)\n"
    )
    if stale and rc == 0:
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
