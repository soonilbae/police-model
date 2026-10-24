#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""저장소 구조 — .gitignore 화이트리스트·layout 문서·파일 이름·모듈 모양·라이선스 선언이 서로 맞는지.

규칙(이름은 출력의 [괄호] 안):
- whitelist-undocumented: .gitignore 가 허용한 최상위 항목이 layout 문서 §2 트리에 없다
- excluded-whitelisted / excluded-not-listed: 트리의 「git 에서 제외」 항목이 화이트리스트에 있거나 명시 제외 줄이 없다
- tracked-ignored: .gitignore 에 걸리는데 git 이 추적 중(강제 add)
- non-ascii-name / case-conflict: 파일 이름 규칙(layout 한 장 요약 6)
- member-shape / tool-shape / tool-version: workspace member·tools/<이름>/ 모양, 도구 판 단일
- license: member pyproject [project].license == ci.toml license_spdx, LICENSE·NOTICE 존재와 문구
"""

from __future__ import annotations

import importlib
import re
import subprocess
import sys
import tomllib
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CONFIG_REL,
    GAP_KEYS,
    CheckError,
    Finding,
    Result,
    cfg_str,
    cfg_strs,
    cfg_tables,
    repo_files,
    run,
    section,
    split_known,
)

_TREE_ITEM = re.compile(r"^[├└]── (.*)$")


def layout_entries(doc: Path, heading: str, marker: str) -> tuple[set[str], set[str]]:
    """layout 문서 heading 절 첫 코드 블록에서 (최상위 항목, git 제외 항목) 이름 집합."""
    if not doc.is_file():
        raise CheckError(f"layout 문서가 없다: {doc}")
    lines = doc.read_text(encoding="utf-8").splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == heading)
    except StopIteration:
        raise CheckError(f"layout 문서에 절 {heading!r} 가 없다: {doc}") from None
    top: set[str] = set()
    excluded: set[str] = set()
    in_block = seen_block = after_marker = False
    for ln in lines[start + 1 :]:
        if ln.startswith("```"):
            if in_block:
                break
            in_block = seen_block = True
            continue
        if not in_block:
            if seen_block or ln.startswith("## "):
                break
            continue
        if marker in ln:
            after_marker = True
            continue
        m = _TREE_ITEM.match(ln)
        if not m:
            continue
        body = re.split(r"\s#\s|\s+#", m.group(1), maxsplit=1)[0]
        for tok in re.split(r"\s{2,}", body.strip()):
            name = tok.strip().strip("()").split("/")[0].split(" ")[0]
            if name:
                (excluded if after_marker else top).add(name)
    if not top:
        raise CheckError(f"layout 문서 {heading!r} 트리에서 최상위 항목을 읽지 못했다")
    if not after_marker:
        # 표시 줄이 사라지면 「git 제외」 검사가 조용히 빠진다 — 통과가 아니라 검사 불능
        raise CheckError(f"layout 문서 {heading!r} 트리에 {marker!r} 표시 줄이 없다: {doc}")
    if not excluded:
        raise CheckError(f"layout 문서 {heading!r} 트리의 {marker!r} 아래에 항목이 없다: {doc}")
    return top, excluded


def gitignore_rules(path: Path) -> tuple[set[str], set[str]]:
    """(화이트리스트 `!/이름` 의 이름, 명시 제외 줄의 이름(앞뒤 / 뗌))."""
    if not path.is_file():
        raise CheckError(f".gitignore 가 없다: {path}")
    allow, deny = set(), set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("!"):
            name = ln[1:].strip("/")
            if "/" not in name:
                allow.add(name)
        elif ln not in ("/*", "*"):
            deny.add(ln.strip("/"))
    return allow, deny


def _testing_repo(root: Path, rel: str):
    src = (root / rel).resolve()
    if not (src / "pmodel_testing" / "repo.py").is_file():
        raise CheckError(f"계약 시험 키트가 없다: {src}/pmodel_testing/repo.py")
    sys.path.insert(0, str(src))
    try:
        return importlib.import_module("pmodel_testing.repo")
    finally:
        sys.path.remove(str(src))


def _tracked_ignored(root: Path) -> list[str]:
    out = subprocess.run(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "ls-files",
            "-z",
            "--cached",
            "--ignored",
            "--exclude-standard",
        ],
        cwd=root,
        capture_output=True,
        check=False,
    ).stdout
    return sorted(n.decode("utf-8", "surrogateescape") for n in out.split(b"\0") if n)


def check(root: Path, cfg: dict, files: list[str]) -> Result:  # noqa: ARG001 — 구조는 늘 저장소 전체
    n = "structure"
    sec = section(
        cfg,
        n,
        [
            "layout_doc",
            "layout_heading",
            "layout_excluded_marker",
            "gitignore",
            "testing_src",
            "license_file",
            "license_spdx",
            "tool_required",
        ],
    )
    gi_rel, doc_rel = cfg_str(sec, n, "gitignore"), cfg_str(sec, n, "layout_doc")
    heading, marker = cfg_str(sec, n, "layout_heading"), cfg_str(sec, n, "layout_excluded_marker")
    testing_src = cfg_str(sec, n, "testing_src")
    lic_rel, spdx = cfg_str(sec, n, "license_file"), cfg_str(sec, n, "license_spdx")
    lic_markers = cfg_strs(sec, n, "license_file_markers")
    notice = sec.get("notice_file")
    if notice is not None:
        notice = cfg_str(sec, n, "notice_file")
    tool_required = cfg_strs(sec, n, "tool_required", nonempty=True)
    member_required = cfg_strs(sec, n, "member_required", default=["pyproject.toml"])
    skip = set(cfg_strs(sec, n, "tool_dir_skip"))
    version_glob = cfg_str(sec, n, "same_version_glob", default="tools/*/pyproject.toml")
    gaps = cfg_tables(sec, n, "known_gap", keys=GAP_KEYS)
    res = Result("check_structure")
    res.hint = (
        f"화이트리스트({gi_rel})와 {doc_rel} §2 트리는 함께 고치고, 파일 이름은 ASCII 로 바꾼다. "
        f"바꿀 수 없는 결정이 있으면 {CONFIG_REL} 의 [[structure.known_gap]] 에 glob·rule·reason 으로"
    )
    found: list[Finding] = []
    add = found.append

    # 1. 화이트리스트 ↔ layout 문서
    top, excluded = layout_entries(root / doc_rel, heading, marker)
    allow, deny = gitignore_rules(root / gi_rel)
    for name in sorted(allow - top):
        add(
            Finding(
                gi_rel, "whitelist-undocumented", f"화이트리스트 {name!r} 가 {doc_rel} 트리에 없다"
            )
        )
    for name in sorted(excluded):
        if name in allow:
            add(
                Finding(
                    gi_rel,
                    "excluded-whitelisted",
                    f"git 에서 빠져야 할 {name!r} 가 화이트리스트에 있다",
                )
            )
        if name not in deny:
            add(
                Finding(
                    gi_rel, "excluded-not-listed", f"git 제외 항목 {name!r} 의 명시 제외 줄이 없다"
                )
            )
    for rel in _tracked_ignored(root):
        add(
            Finding(
                rel,
                "tracked-ignored",
                ".gitignore 에 걸리는데 git 이 추적 중(강제 add) — git rm --cached",
            )
        )

    # 2. 파일 이름
    listed = repo_files(root, include_links=True)  # 링크도 이름 규칙 대상(대상은 열지 않음)
    res.checked = len(listed)
    seen: dict[str, str] = {}
    for rel in listed:
        if not rel.isascii():
            add(Finding(rel, "non-ascii-name", "파일·디렉터리 이름은 ASCII(영문 kebab/snake)"))
        for i in range(1, rel.count("/") + 2):
            prefix = "/".join(rel.split("/")[:i])
            key = prefix.casefold()
            if seen.setdefault(key, prefix) != prefix:
                add(Finding(rel, "case-conflict", f"대소문자만 다른 경로 {seen[key]!r} 가 있다"))
                break

    # 3. workspace member·도구 모양 (목록은 계약 시험 키트가 정본)
    repo = _testing_repo(root, testing_src)
    try:
        members = repo.workspace_members(root)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise CheckError(f"루트 pyproject.toml 을 읽지 못했다: {e}") from e
    projects: dict[Path, dict | None] = {}

    def project(pp: Path) -> dict | None:
        """member pyproject 의 [project] 표. 깨졌으면 위반 한 줄(파일당 한 번)을 남기고 None."""
        if pp not in projects:
            try:
                projects[pp] = repo.load_toml(pp).get("project", {})
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
                projects[pp] = None
                add(
                    Finding(
                        pp.relative_to(root).as_posix(),
                        "pyproject-syntax",
                        f"TOML 로 읽지 못했다: {e}",
                    )
                )
        return projects[pp]

    for m in members:
        for req in member_required:
            if not (m / req).exists():
                add(
                    Finding(
                        m.relative_to(root).as_posix(),
                        "member-shape",
                        f"workspace member 에 {req} 가 없다",
                    )
                )
    tool_dirs = sorted(
        {rel.split("/")[1] for rel in listed if rel.startswith("tools/") and rel.count("/") >= 2}
    )
    for name in tool_dirs:
        if name in skip:
            continue
        for req in tool_required:
            req = req.format(name=name)
            if not (root / "tools" / name / req).exists():
                add(Finding(f"tools/{name}", "tool-shape", f"도구 디렉터리에 {req} 가 없다"))
    versions: dict[str, list[str]] = {}
    for pp in sorted(root.glob(version_glob)):
        proj = project(pp)
        if proj is not None:
            versions.setdefault(str(proj.get("version", "(dynamic)")), []).append(
                pp.relative_to(root).as_posix()
            )
    if len(versions) > 1:
        add(Finding("tools", "tool-version", f"도구 판이 하나가 아니다: {versions}"))

    # 4. 라이선스 선언 ↔ LICENSE·NOTICE
    lic = root / lic_rel
    if not lic.is_file():
        add(Finding(lic_rel, "license", "LICENSE 파일이 없다"))
    else:
        head = lic.read_text(encoding="utf-8", errors="replace")[:600]
        for mk in lic_markers:
            if mk not in head:
                add(Finding(lic_rel, "license", f"LICENSE 머리에 {mk!r} 가 없다(선언 {spdx})"))
    if notice and not (root / notice).is_file():
        add(Finding(notice, "license", "NOTICE 파일이 없다"))
    for m in members:
        pp = m / "pyproject.toml"
        proj = project(pp) if pp.is_file() else None
        if proj is not None and proj.get("license") != spdx:
            add(
                Finding(
                    pp.relative_to(root).as_posix(),
                    "license",
                    f"[project].license = {proj.get('license')!r} ≠ {spdx!r}",
                )
            )
    split_known(res, found, gaps, full_scan=True)  # 구조는 늘 저장소 전체 — 낡은 공백도 센다
    return res


def main(argv: list[str] | None = None) -> int:
    return run(argv, __doc__.splitlines()[0], check)


if __name__ == "__main__":
    sys.exit(main())
