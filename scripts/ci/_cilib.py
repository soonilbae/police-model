# SPDX-License-Identifier: Apache-2.0
"""scripts/ci 검사 공통 — 저장소 루트·기준값(ci.toml)·대상 파일 목록·알려진 공백·출력 (stdlib 만).

모든 검사는 `python3 -I scripts/ci/check_<이름>.py [--root DIR] [--config FILE] [파일 …]` 로 돈다.
- 파일 인자가 있으면(pre-commit) 그 파일만, 없으면 git 이 추적하거나 화이트리스트를 통과한 파일 전부.
- 끝 코드: 0 통과 · 1 위반 · 2 설정·환경 오류(검사를 못 함 — 통과로 치지 않는다).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_REL = "scripts/ci/ci.toml"
ROOT_MARKERS = ("pmodel.toml.example", "pyproject.toml")


class CheckError(Exception):
    """검사를 할 수 없음(설정 없음·git 없음 등). 끝 코드 2."""


@dataclass(frozen=True)
class Finding:
    path: str
    rule: str
    message: str
    line: int | None = None

    def render(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"{where}: [{self.rule}] {self.message}"


@dataclass
class Result:
    name: str
    findings: list[Finding] = field(default_factory=list)
    known: list[tuple[Finding, str]] = field(default_factory=list)  # (위반, 사유)
    checked: int = 0
    hint: str = ""  # 위반이 있을 때 stderr 에 내는 다음 행동 한 줄(설정값을 넣어 각 검사가 채움)


#: 알려진 공백 줄에 보일 파일 수 — 넘으면 「외 N개」
KNOWN_SHOW = 3


def find_root(start: Path) -> Path:
    here = start.resolve()
    for d in (here, *here.parents):
        if all((d / m).is_file() for m in ROOT_MARKERS):
            return d
    raise CheckError(f"저장소 루트를 찾지 못했다({' + '.join(ROOT_MARKERS)} 가 있는 곳): {here}")


def load_config(path: Path) -> dict:
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError as e:
        raise CheckError(f"기준값 파일이 없다: {path}") from e
    except tomllib.TOMLDecodeError as e:
        raise CheckError(f"기준값 파일 TOML 오류: {path} — {e}") from e


def section(cfg: dict, name: str, required: Sequence[str]) -> dict:
    sec = cfg.get(name)
    if not isinstance(sec, dict):
        raise CheckError(f"ci.toml 에 [{name}] 절이 없다")
    missing = [k for k in required if k not in sec]
    if missing:
        raise CheckError(f"ci.toml [{name}] 에 키가 없다: {', '.join(missing)}")
    return sec


def _bad(sec_name: str, key: str, want: str, v: object) -> CheckError:
    return CheckError(f"ci.toml [{sec_name}].{key} 는 {want} 이어야 한다 (값 {v!r})")


def cfg_int(
    sec: dict, sec_name: str, key: str, *, minimum: int = 1, default: int | None = None
) -> int:
    v = sec.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
        raise _bad(sec_name, key, f"{minimum} 이상의 정수", v)
    return v


def cfg_str(sec: dict, sec_name: str, key: str, *, default: str | None = None) -> str:
    v = sec.get(key, default)
    if not isinstance(v, str) or not v:
        raise _bad(sec_name, key, "빈 칸이 아닌 문자열", v)
    return v


def cfg_bool(sec: dict, sec_name: str, key: str, *, default: bool) -> bool:
    v = sec.get(key, default)
    if not isinstance(v, bool):
        raise _bad(sec_name, key, "true/false", v)
    return v


def cfg_strs(
    sec: dict, sec_name: str, key: str, *, default: list | None = None, nonempty: bool = False
) -> list[str]:
    v = sec.get(key, default if default is not None else [])
    if (
        not isinstance(v, list)
        or not all(isinstance(x, str) and x for x in v)
        or (nonempty and not v)
    ):
        raise _bad(sec_name, key, "문자열 목록" + ("(비지 않음)" if nonempty else ""), v)
    return list(v)


#: 알려진 공백 항목의 키(닫힌 목록). 모르는 키(예: rule 의 오타 rules)를 넘기면 항목이 모든 규칙을 덮는다.
GAP_KEYS = ("glob", "rule", "reason")


def cfg_tables(
    sec: dict, sec_name: str, key: str, *, keys: Sequence[str] | None = None
) -> list[dict]:
    """표 목록. keys 를 주면 닫힌 키 목록 — 그 밖의 키나 문자열이 아닌 값은 설정 오류(끝 코드 2).
    빠진 키(예: reason)는 여기서 막지 않는다 — 각 검사가 위반 한 줄로 보고한다."""
    v = sec.get(key, [])
    if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
        raise _bad(sec_name, key, "표 목록", v)
    if keys is not None:
        for i, item in enumerate(v):
            unknown = sorted(set(item) - set(keys))
            if unknown:
                raise CheckError(
                    f"ci.toml [{sec_name}].{key}[{i}] 에 모르는 키 {unknown} — 쓸 수 있는 키: {', '.join(keys)}"
                )
            bad = {k: x for k, x in item.items() if not isinstance(x, str) or not x}
            if bad:
                raise CheckError(
                    f"ci.toml [{sec_name}].{key}[{i}] 값은 빈 칸이 아닌 문자열이어야 한다: {bad!r}"
                )
    return list(v)


def require_targets(result: Result, files: Sequence[str]) -> None:
    """전체 검사에서 대상이 0개면 검사 불능 — include 오타·화이트리스트 사고가 「통과」로 보이지 않게."""
    if not files and result.checked == 0:
        raise CheckError(
            f"{result.name}: 전체 검사인데 대상 파일이 0개다 — 범위 설정·.gitignore 를 확인"
        )


def repo_files(root: Path, *, include_links: bool = False) -> list[str]:
    """git 이 추적하거나 .gitignore 를 통과한 파일(저장소 기준 POSIX 상대 경로, 정렬). 무시된 디렉터리는 훑지 않는다.

    기본은 보통 파일만(내용을 여는 검사용). `include_links=True` 면 링크 이름도 넣는다 — 이름 규칙을 보는
    구조 검사용이며, 링크가 가리키는 곳은 열지 않는다."""
    try:
        out = subprocess.run(
            [
                "git",
                "-c",
                "core.quotepath=false",
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
            ],
            cwd=root,
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        raise CheckError(f"git ls-files 실패({root}): {e}") from e
    names = {n.decode("utf-8", "surrogateescape") for n in out.split(b"\0") if n}
    if include_links:
        return sorted(n for n in names if (root / n).is_symlink() or is_regular(root / n))
    return sorted(n for n in names if is_regular(root / n))  # 지운 파일·링크는 뺀다


def is_regular(p: Path) -> bool:
    """링크가 아닌 보통 파일. 링크는 따라가지 않는다 — git 은 링크 경로만 담고, 가리키는 곳은 git 밖일 수 있다."""
    return not p.is_symlink() and p.is_file()


def target_files(root: Path, given: Sequence[str]) -> list[str]:
    if not given:
        return repo_files(root)
    out = []
    for g in given:
        a = Path(os.path.abspath(g))
        p = a.parent.resolve() / a.name  # 디렉터리만 풀고 파일 자신의 링크는 따라가지 않는다
        if not is_regular(p):
            continue
        try:
            out.append(p.relative_to(root).as_posix())
        except ValueError:
            out.append(Path(g).as_posix())  # 저장소 밖 — 그대로 보고
    return sorted(set(out))


_GLOB_TOKEN = re.compile(r"\*\*/|\*\*|\*|\?|[^*?]+")


def glob_regex(pattern: str) -> re.Pattern[str]:
    """POSIX 상대 경로용 glob(`**` 는 디렉터리 여러 단, `*` 는 한 단 안). 3.12 에는 Path.full_match 가 없다."""
    parts = []
    for tok in _GLOB_TOKEN.findall(pattern):
        if tok == "**/":
            parts.append(r"(?:.*/)?")
        elif tok == "**":
            parts.append(r".*")
        elif tok == "*":
            parts.append(r"[^/]*")
        elif tok == "?":
            parts.append(r"[^/]")
        else:
            parts.append(re.escape(tok))
    return re.compile("".join(parts) + r"\Z")


def matches_any(path: str, patterns: Iterable[str]) -> bool:
    return any(glob_regex(p).match(path) for p in patterns)


def split_known(
    result: Result, findings: list[Finding], gaps: list[dict], *, full_scan: bool
) -> None:
    """알려진 공백(glob, 선택 rule)에 걸리는 위반은 known 으로, 나머지는 findings 로.
    rule 을 적은 항목은 그 규칙의 위반만 덮는다(같은 경로의 다른 위반은 숨기지 않음).

    저장소 전체를 본 때(full_scan)만 「아무 위반에도 걸리지 않는 공백 항목 = 낡은 목록」을 위반으로 센다
    (pre-commit 처럼 파일 몇 개만 볼 때는 걸리지 않는 것이 정상)."""
    used = [0] * len(gaps)
    for f in findings:
        for i, g in enumerate(gaps):
            if glob_regex(str(g.get("glob", ""))).match(f.path) and g.get("rule", f.rule) == f.rule:
                used[i] += 1
                result.known.append((f, str(g.get("reason", ""))))
                break
        else:
            result.findings.append(f)
    for i, g in enumerate(gaps):
        if not g.get("reason"):
            result.findings.append(
                Finding(CONFIG_REL, "known-gap", f"알려진 공백 {g.get('glob')!r} 에 사유가 없다")
            )
        elif used[i] == 0 and full_scan:
            result.findings.append(
                Finding(
                    CONFIG_REL,
                    "known-gap",
                    f"알려진 공백 {g.get('glob')!r} 에 걸리는 위반이 없다 — 고쳤으면 목록에서 지운다",
                )
            )


def report(result: Result, out=None) -> int:
    out = out or sys.stdout
    for f in result.findings:
        out.write(f.render() + "\n")
    if result.known:
        by_reason: dict[str, list[Finding]] = {}
        for f, reason in result.known:
            by_reason.setdefault(reason, []).append(f)
        for reason, fs in by_reason.items():
            shown = ", ".join(f"{f.path} [{f.rule}]" for f in fs[:KNOWN_SHOW])
            more = f" 외 {len(fs) - KNOWN_SHOW}개" if len(fs) > KNOWN_SHOW else ""
            out.write(f"  알려진 공백 {len(fs)}건 — {reason} ({shown}{more})\n")
    verdict = "통과" if not result.findings else "위반"
    out.write(
        f"{result.name}: {verdict} — 대상 {result.checked}개, 위반 {len(result.findings)}건, "
        f"알려진 공백 {len(result.known)}건\n"
    )
    if result.findings and result.hint:
        out.flush()  # 요약 줄 다음에 보이게
        sys.stderr.write(
            f"다음: {result.hint}\n"
        )  # stdout 은 위반·공백·요약 줄만(기계가 읽는 모양 유지)
    return 0 if not result.findings else 1


def parse_args(argv: Sequence[str] | None, description: str) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument(
        "--root", type=Path, default=None, help="저장소 루트(기본: 현재 디렉터리에서 위로 찾음)"
    )
    ap.add_argument(
        "--config", type=Path, default=None, help=f"기준값 파일(기본: <root>/{CONFIG_REL})"
    )
    ap.add_argument("files", nargs="*", help="이 파일만 검사(pre-commit). 없으면 저장소 전체")
    return ap.parse_args(argv)


def run(argv: Sequence[str] | None, description: str, fn) -> int:
    """공통 진입: 인자 → 루트·설정 → fn(root, cfg, files) → Result 보고."""
    args = parse_args(argv, description)
    try:
        root = args.root.resolve() if args.root else find_root(Path.cwd())
        cfg = load_config(args.config or root / CONFIG_REL)
        result = fn(root, cfg, args.files)
    except CheckError as e:
        sys.stderr.write(f"검사를 하지 못했다: {e}\n")
        return 2
    return report(result)
