# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — print 는 음성 대조 출력 증거
"""scripts/ci 검사 — 구현과 다른 손(test-engineer)이 보탠 시험.

구현자 시험(test_ci_checks.py)의 임시 저장소를 그대로 쓰고, 검사기마다 다섯 성질을 본다.
  ① 양성: 위반 없는 입력 → 끝 코드 0
  ② 음성: 위반 입력 → 끝 코드 1 + 위반마다 `경로[:줄]: [규칙] 설명` 한 줄
  ③ 검사 불능: 입력 없음·설정 오류·파싱 불가 → 끝 코드 2 (통과로 세지 않고, 파이썬 추적 출력으로 끝나지 않음)
  ④ 알려진 공백: 건수를 출력하고, 범위 밖 위반을 숨기지 않고, 낡은 항목은 전체 검사 때 실패
  ⑤ 격리: corpus/·output/·work/·dsm/ 안의 파일을 열거나 훑지 않음(감사 훅으로 잰다)

xfail(strict=True) 는 「지금 제품이 기대와 다르다」는 결함 표시다 — 고치면 XPASS 로 빨갛게 되니 그때 표시를 지운다.
기대를 낮춘 것이 아니다(보고: work/team/p0-spine/S3-test-progress.md).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml
from test_ci_checks import (  # 같은 디렉터리(rootdir 삽입) — 임시 저장소·설정을 한 곳에서만 정의
    CI_DIR,
    FAKE,
    GITIGNORE,
    HEADER,
    LAYOUT,
    MODS,
    REPO,
    SCRIPTS,
    put,
    repo,  # noqa: F401 — fixture
    run_check,
    write_ci,
)

REAL_REPO = pytest.mark.skipif(
    not (REPO / ".git").exists(), reason="실제 저장소가 아니다(음성 대조 사본 등)"
)

FINDING = re.compile(
    r"^(?P<path>[^\s:][^:]*?)(?::(?P<line>\d+))?: \[(?P<rule>[a-z][a-z0-9_-]*)\] \S.*$"
)
SUMMARY = re.compile(
    r"^check_[a-z_]+: (통과|위반) — 대상 \d+개, 위반 (\d+)건, 알려진 공백 (\d+)건$"
)
KNOWN = re.compile(r"^  알려진 공백 \d+건 — .+$")
FORBIDDEN = ("corpus", "output", "work", "dsm")


def parse(out: str) -> tuple[list[re.Match], re.Match]:
    """출력 줄을 모두 위반 줄·알려진 공백 줄·요약 줄 중 하나로 읽는다. 어디에도 안 맞는 줄이 있으면 실패."""
    findings, summary = [], None
    for ln in out.splitlines():
        if m := FINDING.match(ln):
            findings.append(m)
        elif m := SUMMARY.match(ln):
            assert summary is None, out
            summary = m
        else:
            assert KNOWN.match(ln), f"모양이 다른 출력 줄: {ln!r}\n{out}"
    assert summary is not None, f"요약 줄이 없다\n{out}"
    assert int(summary.group(2)) == len(findings), out  # 요약의 위반 수 == 위반 줄 수
    return findings, summary


def run_sub(name: str, root: Path, *args: str, flags: tuple[str, ...] = ("-I",)):
    """pre-commit·CI 와 같은 `python3 -I scripts/ci/<검사>.py` 로 따로 띄운다(끝 코드·추적 출력 확인용)."""
    return subprocess.run(
        [sys.executable, *flags, str(CI_DIR / f"{name}.py"), "--root", str(root), *args],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "GIT_CEILING_DIRECTORIES": str(root.parent)},
    )


def assert_unable(r: subprocess.CompletedProcess) -> None:
    assert r.returncode == 2, f"rc={r.returncode}\n{r.stdout}\n{r.stderr}"
    assert "Traceback" not in r.stderr, r.stderr
    assert "통과" not in r.stdout, r.stdout
    assert "검사를 하지 못했다" in r.stderr, r.stderr


def set_cfg(root: Path, old: str, new: str) -> None:
    cfg = root / "scripts/ci/ci.toml"
    text = cfg.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    cfg.write_text(text.replace(old, new), encoding="utf-8")


# ── ① 양성 + ② 음성 모양: 모든 검사기, 같은 출력 규약 ─────────────────────────────────


@pytest.mark.parametrize("name", SCRIPTS)  # P2-TE-1 고침 뒤 portability 도 같은 모양
def test_clean_output_shape(name, repo, capsys):  # noqa: F811
    rc, out = run_check(name, repo, capsys)
    findings, summary = parse(out)
    assert rc == 0 and not findings and summary.group(1) == "통과", out
    assert int(re.search(r"대상 (\d+)개", out).group(1)) > 0, "대상 0개 통과는 통과가 아니다"


NEGATIVE = {
    "check_large_files": (
        lambda r: put(r, "docs/dump.txt", "y" * 20001),
        "docs/dump.txt",
        "large-file",
        None,
    ),
    "check_secrets": (
        lambda r: put(r, "docs/a.md", "x\ny\n" + FAKE["aws_access_key"] + "\n"),
        "docs/a.md",
        "aws_access_key",
        "3",
    ),
    "check_license_header": (
        lambda r: put(r, "tools/demo/src/pmodel_demo/n.py", "x = 1\n"),
        "tools/demo/src/pmodel_demo/n.py",
        "license-header",
        None,
    ),
    "check_types_toml": (
        lambda r: put(r, "tools/demo/tool.toml", "[tool\n"),
        "tools/demo/tool.toml",
        "toml-syntax",
        None,
    ),
    "check_structure": (
        lambda r: put(r, "docs/한글.md", "x\n"),
        "docs/한글.md",
        "non-ascii-name",
        None,
    ),
    "check_portability": (
        lambda r: put(
            r, "tools/demo/src/pmodel_demo/p.py", HEADER + 'SRC = "/raid/Research/dsm/source/etc"\n'
        ),
        "tools/demo/src/pmodel_demo/p.py",
        "archive-path",
        "2",
    ),
}


@pytest.mark.parametrize("name", SCRIPTS)  # P2-TE-1 고침 뒤 portability 도 같은 모양
def test_negative_is_one_line_per_violation(name, repo, capsys):  # noqa: F811
    make, path, rule, line = NEGATIVE[name]
    make(repo)
    rc, out = run_check(name, repo, capsys)
    findings, summary = parse(out)
    assert rc == 1 and summary.group(1) == "위반", out
    assert [(m["path"], m["rule"], m["line"]) for m in findings] == [(path, rule, line)], out


def test_two_violations_two_lines(repo, capsys):  # noqa: F811
    """위반을 하나로 뭉치거나 첫 것에서 멈추지 않는다."""
    put(repo, "docs/a.md", FAKE["aws_access_key"] + "\n" + FAKE["huggingface_token"] + "\n")
    put(repo, "docs/b.md", FAKE["github_token"] + "\n")
    rc, out = run_check("check_secrets", repo, capsys)
    findings, _ = parse(out)
    assert rc == 1
    got = sorted((m["path"], m["line"], m["rule"]) for m in findings)
    assert got == [
        ("docs/a.md", "1", "aws_access_key"),
        ("docs/a.md", "2", "huggingface_token"),
        ("docs/b.md", "1", "github_token"),
    ], out


# ── ③ 검사 불능 = 끝 코드 2 ─────────────────────────────────────────────────────


@pytest.mark.parametrize("name", SCRIPTS)
def test_not_a_git_repo_is_exit_2(name, repo):  # noqa: F811
    shutil.rmtree(repo / ".git")
    assert_unable(run_sub(name, repo))


@pytest.mark.parametrize("name", SCRIPTS)
def test_stdlib_only_without_site_packages(name, repo):  # noqa: F811
    """CI 의 structure·license-header·secrets·large-files·types-toml 잡은 uv sync 없이 돈다 — site 없이도 통과."""
    r = run_sub(name, repo, flags=("-I", "-S"))
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("name", ["check_large_files", "check_secrets", "check_license_header"])
def test_full_scan_with_zero_targets_is_not_pass(name, repo):  # noqa: F811
    """include glob 오타·화이트리스트 사고로 대상이 0개가 되면 「검사 불능」이어야 한다."""
    if name == "check_license_header":
        set_cfg(
            repo,
            'include = ["packages/**/*.py", "tools/**/*.py", "scripts/**/*.py"]',
            'include = ["package/**/*.py"]',
        )
    else:
        put(repo, ".gitignore", "*\n")
    r = run_sub(name, repo)
    assert_unable(r)  # S3-TE-1 고침(2026-10-22 되돌림 1회차)
    assert "대상 파일이 0개" in r.stderr, r.stderr


@pytest.mark.parametrize(
    ("old", "new"),
    [("max_bytes = 20000", "max_bytes = 0"), ("max_bytes = 20000", 'max_bytes = "1MB"')],
)
def test_large_bad_limit_exit_2(repo, old, new):  # noqa: F811
    set_cfg(repo, old, new)
    assert_unable(run_sub("check_large_files", repo))


def test_secrets_empty_or_bad_patterns_exit_2(repo):  # noqa: F811
    cfg = repo / "scripts/ci/ci.toml"
    text = cfg.read_text(encoding="utf-8")
    head, rest = text.split("[secrets.patterns]\n", 1)
    tail = "\n[" + rest.split("\n[", 1)[1]
    cfg.write_text(head + "[secrets.patterns]\n" + tail, encoding="utf-8")
    assert_unable(run_sub("check_secrets", repo))
    cfg.write_text(head + "[secrets.patterns]\nbroken = '(unclosed'\n" + tail, encoding="utf-8")
    assert_unable(run_sub("check_secrets", repo))


def test_license_bad_within_lines_exit_2(repo):  # noqa: F811
    set_cfg(repo, "within_lines = 5", 'within_lines = "five"')
    assert_unable(run_sub("check_license_header", repo))


def test_types_spine_missing_exit_2(repo):  # noqa: F811
    set_cfg(
        repo,
        f'spine_src = "{(REPO / "packages/pmodel-core/src").as_posix()}"',
        'spine_src = "nowhere/src"',
    )
    assert_unable(run_sub("check_types_toml", repo))


def test_types_non_utf8_reported_not_traceback(repo):  # noqa: F811
    (repo / "packages/core/spec/types.toml").write_bytes(b"[types.alpha]\nchecks = ['\xff\xfe']\n")
    r = run_sub("check_types_toml", repo)
    assert "Traceback" not in r.stderr, r.stderr
    findings, _ = parse(r.stdout)  # S3-TE-3 고침: 인코딩 위반 한 줄, spine 로더로 다시 읽지 않음
    assert r.returncode == 1, r.stdout + r.stderr
    assert [(m["path"], m["rule"]) for m in findings] == [
        ("packages/core/spec/types.toml", "toml-encoding")
    ], r.stdout


def test_types_non_utf8_other_toml_is_finding(repo):  # noqa: F811
    (repo / "tools/demo/tool.toml").write_bytes(b"[tool]\nname = '\xff'\n")
    r = run_sub("check_types_toml", repo)
    assert r.returncode == 1 and "tools/demo/tool.toml: [toml-encoding]" in r.stdout, (
        r.stdout + r.stderr
    )


def test_types_two_spine_problems_both_reported(repo, capsys):  # noqa: F811
    put(
        repo,
        "packages/core/spec/types.toml",
        '[types.alpha]\nchecks = []\n\n[types.beta]\nis_a = "gamma"\n\n[types.delta]\nis_a = "omega"\n',
    )
    rc, out = run_check("check_types_toml", repo, capsys)
    findings, _ = parse(out)
    assert rc == 1
    spec = [m.group(0) for m in findings if m["rule"] == "types-spec"]
    assert len(spec) == 2 and any("gamma" in s for s in spec) and any("omega" in s for s in spec), (
        out
    )


@pytest.mark.parametrize("what", ["gitignore", "testing_kit"])
def test_structure_missing_input_exit_2(what, repo):  # noqa: F811
    if what == "gitignore":
        (repo / ".gitignore").unlink()
    else:
        set_cfg(
            repo,
            f'testing_src = "{(REPO / "packages/pmodel-testing/src").as_posix()}"',
            'testing_src = "nowhere"',
        )
    assert_unable(run_sub("check_structure", repo))


def test_structure_member_pyproject_broken_not_traceback(repo):  # noqa: F811
    put(repo, "tools/demo/pyproject.toml", "[project\n")
    r = run_sub("check_structure", repo)
    assert "Traceback" not in r.stderr, r.stderr
    findings, _ = parse(
        r.stdout
    )  # S3-TE-4 고침: 파일당 위반 한 줄(판·라이선스 두 곳에서 읽어도 한 번)
    assert r.returncode == 1, r.stdout + r.stderr
    assert [(m["path"], m["rule"]) for m in findings] == [
        ("tools/demo/pyproject.toml", "pyproject-syntax")
    ], r.stdout


def test_structure_excluded_marker_missing_not_pass(repo):  # noqa: F811
    put(
        repo,
        "docs/layout.md",
        LAYOUT.replace("── 여기부터 git 에서 제외 (.gitignore) ──", "(구분선)"),
    )
    put(
        repo, ".gitignore", GITIGNORE.replace("corpus/\n", "!/corpus/\n")
    )  # 원천을 화이트리스트에 올림
    r = run_sub("check_structure", repo)
    assert_unable(r)  # S3-TE-5 고침: 표시 줄이 없으면 검사 불능
    assert "표시 줄이 없다" in r.stderr, r.stderr


def test_ruff_missing_exit_2(repo, monkeypatch, capsys):  # noqa: F811
    mod = MODS["run_ruff"]
    monkeypatch.setattr(mod.shutil, "which", lambda *_a, **_k: None)
    monkeypatch.setattr(
        mod.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, b"", b"")
    )
    rc = mod.main(["check", "--root", str(repo)])
    assert rc == 2 and "ruff 를 찾지 못했다" in capsys.readouterr().err


def test_ruff_format_violation_caught(repo):  # noqa: F811
    try:
        MODS["run_ruff"].ruff_cmd()
    except MODS["_cilib"].CheckError:
        pytest.skip("ruff 가 없다")
    put(repo, "tools/demo/src/pmodel_demo/ugly.py", HEADER + "x=  1\n")
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), "format", "--root", str(repo)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 1 and "ugly.py" in (r.stdout + r.stderr), r.stdout + r.stderr
    assert (
        repo / "tools/demo/src/pmodel_demo/ugly.py"
    ).read_text() == HEADER + "x=  1\n"  # 고치지 않음


# ── ④ 알려진 공백 ──────────────────────────────────────────────────────────────

GAP = '[[license_header.known_gap]]\nglob = "tools/demo/src/**"\nreason = "계보 키 보호"\n'


def test_gap_without_reason_is_violation(repo, capsys):  # noqa: F811
    put(repo, "tools/demo/src/pmodel_demo/keyed.py", "x = 1\n")
    write_ci(repo, gaps='[[license_header.known_gap]]\nglob = "tools/demo/src/**"\n')
    rc, out = run_check("check_license_header", repo, capsys)
    assert rc == 1 and "scripts/ci/ci.toml: [known-gap]" in out and "사유가 없다" in out, out


def test_gap_does_not_hide_out_of_glob_violation(repo, capsys):  # noqa: F811
    put(repo, "tools/demo/src/pmodel_demo/keyed.py", "x = 1\n")
    put(repo, "packages/core/src/core/plain.py", "x = 1\n")
    write_ci(repo, gaps=GAP)
    rc, out = run_check("check_license_header", repo, capsys)
    findings, summary = parse(out)
    assert rc == 1
    assert [m["path"] for m in findings] == ["packages/core/src/core/plain.py"], out
    assert summary.group(3) == "1" and "알려진 공백 1건 — 계보 키 보호" in out


def test_gap_counted_in_partial_scan(repo, capsys):  # noqa: F811
    """pre-commit(파일 인자) 때도 공백 건수를 보인다 — 조용히 0 으로 만들지 않음."""
    p = put(repo, "tools/demo/src/pmodel_demo/keyed.py", "x = 1\n")
    write_ci(repo, gaps=GAP)
    rc, out = run_check("check_license_header", repo, capsys, str(p))
    _, summary = parse(out)
    assert rc == 0 and summary.group(3) == "1" and "알려진 공백 1건 — 계보 키 보호" in out, out


def test_large_allow_counted_and_listed(repo, capsys):  # noqa: F811
    put(repo, "docs/dump.txt", "y" * 20001)
    put(repo, "docs/dump2.txt", "y" * 20001)
    write_ci(repo, allow='{ path = "docs/dump.txt", reason = "시험" }')
    rc, out = run_check("check_large_files", repo, capsys)
    findings, summary = parse(out)
    assert rc == 1 and [m["path"] for m in findings] == ["docs/dump2.txt"]
    assert summary.group(3) == "1", out


def test_large_stale_allow_fails_full_scan(repo, capsys):  # noqa: F811
    write_ci(repo, allow='{ path = "docs/gone.bin", reason = "옛 허용" }')
    rc, out = run_check("check_large_files", repo, capsys)
    findings, _ = parse(out)  # S3-TE-6 고침
    assert rc == 1 and [(m["path"], m["rule"]) for m in findings] == [
        ("scripts/ci/ci.toml", "allow")
    ], out
    assert "docs/gone.bin" in out
    # 파일 몇 개만 볼 때(pre-commit)는 낡음으로 세지 않는다
    rc, out = run_check("check_large_files", repo, capsys, str(repo / "README.md"))
    assert rc == 0, out


def test_large_allow_shrunk_file_is_stale(repo, capsys):  # noqa: F811
    """허용된 파일이 상한 아래로 줄어도 낡은 허용이다."""
    put(repo, "docs/dump.txt", "y" * 100)
    write_ci(repo, allow='{ path = "docs/dump.txt", reason = "옛 허용" }')
    rc, out = run_check("check_large_files", repo, capsys)
    assert rc == 1 and "scripts/ci/ci.toml: [allow]" in out and "docs/dump.txt" in out, out


# ── ⑤ 격리: corpus/·output/·work/·dsm/ 를 열지 않는다 ─────────────────────────────

_SEEN: list[tuple[str, str]] | None = None
_EVENTS = {
    "open",
    "os.scandir",
    "os.listdir",
    "glob.glob",
    "glob.glob/2",
    "pathlib.Path.glob",
    "pathlib.Path.rglob",
}


def _audit(event: str, args: tuple) -> None:
    if _SEEN is None or event not in _EVENTS or not args:
        return
    p = args[0]
    if isinstance(p, int):
        return
    if isinstance(p, bytes):
        p = os.fsdecode(p)
    _SEEN.append((event, os.path.realpath(str(p))))


sys.addaudithook(_audit)


LISTING = _EVENTS - {"open"}


def output_manifest_access(root: Path, event: str, path: str) -> bool:
    """이식성 검사의 설계된 예외(D2-0154 ④): output/ 안은 훑기와 `manifest.json` 열기만 된다 — 다른 파일 열기는 안 됨."""
    out = str(root / "output")
    if not (path == out or path.startswith(out + os.sep)):
        return False
    return event in LISTING or (event == "open" and os.path.basename(path) == "manifest.json")


def poison(root: Path) -> None:
    """git 밖 네 디렉터리에 모든 검사가 걸릴 것을 넣는다 — 열면 위반이 나오거나 감사 훅에 잡힌다."""
    for d in FORBIDDEN:
        put(root, f"{d}/leak.md", "k " + FAKE["github_token"] + "\n")
        put(root, f"{d}/big.txt", "z" * 30000)
        put(root, f"{d}/bad.toml", "[x\n")
        put(root, f"{d}/nohead.py", "x = 1\n")
        put(root, f"{d}/한글.md", "x\n")
        put(root, f"{d}/sub/deep.py", "y = 2\n")


@pytest.mark.parametrize("name", SCRIPTS)
def test_never_opens_ignored_dirs(name, repo, capsys):  # noqa: F811
    global _SEEN
    poison(repo)
    _SEEN = []
    try:
        rc, out = run_check(name, repo, capsys)
    finally:
        seen, _SEEN = _SEEN, None
    bad = sorted(
        {
            (e, p)
            for e, p in seen
            for d in FORBIDDEN
            if (p == str(repo / d) or p.startswith(str(repo / d) + os.sep))
            and not (name == "check_portability" and output_manifest_access(repo, e, p))
        }
    )
    assert not bad, bad
    assert rc == 0, out
    assert any(e == "open" for e, _ in seen) or name == "check_structure", (
        "감사 훅이 아무것도 못 봤다"
    )


def test_audit_hook_negative_control(repo, capsys):  # noqa: F811
    """감사 훅이 실제로 연 경로를 보는지 — 금지 디렉터리를 직접 열면 잡혀야 한다."""
    global _SEEN
    poison(repo)
    _SEEN = []
    try:
        (repo / "work/leak.md").read_bytes()
        list(os.scandir(repo / "corpus"))
    finally:
        seen, _SEEN = _SEEN, None
    assert ("open", str(repo / "work/leak.md")) in seen
    assert ("os.scandir", str(repo / "corpus")) in seen


@pytest.mark.parametrize("name", SCRIPTS)
def test_symlink_into_ignored_dir_not_followed(name, repo, capsys):  # noqa: F811
    """S3-TE-7 고침: 링크는 따라가지 않는다(git 은 링크 경로 문자열만 담음). 파일 인자로 줘도 같다."""
    global _SEEN
    poison(repo)
    for src in ("leak.md", "big.txt", "bad.toml", "nohead.py"):
        ext = src.rsplit(".", 1)[1]
        (repo / f"tools/demo/src/pmodel_demo/link_{ext}.{ext}").symlink_to(
            f"../../../../work/{src}"
        )
    links = sorted(str(p) for p in (repo / "tools/demo/src/pmodel_demo").glob("link_*"))
    for args in ((), tuple(links)):
        _SEEN = []
        try:
            rc, out = run_check(name, repo, capsys, *args)
        finally:
            seen, _SEEN = _SEEN, None
        assert not [p for _, p in seen if p.startswith(str(repo / "work"))], (args, out)
        assert rc == 0, (args, out)


def test_symlink_name_still_checked(repo, capsys):  # noqa: F811
    """링크를 따라가지 않는 것과 링크 이름을 검사하지 않는 것은 다르다 — git 은 링크 이름을 추적한다."""
    (repo / "docs/한글링크.md").symlink_to("../work/notes.txt")  # 대상은 git 밖 — 열지 않아야 함
    (repo / "docs/readme.md").symlink_to("../README.md")
    put(repo, "docs/README.md", "x\n")
    global _SEEN
    _SEEN = []
    try:
        rc, out = run_check("check_structure", repo, capsys)
    finally:
        seen, _SEEN = _SEEN, None
    findings, _ = parse(out)  # S3-TE-9 고침(되돌림 2회차)
    got = sorted((m["path"], m["rule"]) for m in findings)
    assert rc == 1 and got == [
        ("docs/readme.md", "case-conflict"),
        ("docs/한글링크.md", "non-ascii-name"),
    ], out
    assert not [p for _, p in seen if p.startswith(str(repo / "work"))]


# ── 규칙 이름을 적은 알려진 공백(구조 검사) ─────────────────────────────────────────────

SGAP = '[[structure.known_gap]]\nglob = "{glob}"\nrule = "{rule}"\nreason = "이름 유지 결정"\n'


def _structure_gap(root: Path, glob: str, rule: str) -> None:
    cfg = root / "scripts/ci/ci.toml"
    text = cfg.read_text(encoding="utf-8")
    cfg.write_text(
        text.replace(
            "\n[large_files]", "\n" + SGAP.format(glob=glob, rule=rule) + "\n[large_files]", 1
        ),
        encoding="utf-8",
    )


def test_rule_scoped_gap_covers_only_its_rule(repo, capsys):  # noqa: F811
    """같은 파일에 non-ascii 와 대소문자 충돌이 함께 있으면 non-ascii 만 덮이고 충돌은 위반으로 남는다."""
    put(repo, "docs/한글.MD", "x\n")
    put(repo, "docs/한글.md", "x\n")  # 정렬상 뒤 — 충돌 위반이 이 경로에 붙는다
    _structure_gap(repo, "docs/한글.*", "non-ascii-name")
    rc, out = run_check("check_structure", repo, capsys)
    findings, summary = parse(out)
    assert rc == 1, out
    assert [(m["path"], m["rule"]) for m in findings] == [("docs/한글.md", "case-conflict")], out
    assert summary.group(3) == "2" and "알려진 공백 2건 — 이름 유지 결정" in out, out


def test_rule_scoped_gap_alone_passes_and_is_counted(repo, capsys):  # noqa: F811
    put(repo, "docs/한글.md", "x\n")
    _structure_gap(repo, "docs/한글.md", "non-ascii-name")
    rc, out = run_check("check_structure", repo, capsys)
    _, summary = parse(out)
    assert rc == 0 and summary.group(3) == "1", out


def test_rule_scoped_gap_other_rule_is_stale(repo, capsys):  # noqa: F811
    """경로는 맞지만 그 규칙 위반이 없으면(다른 규칙 위반만 있으면) 덮지 않고 낡은 항목으로도 센다."""
    put(repo, "docs/Readme.md", "x\n")
    put(repo, "docs/README.md", "x\n")
    _structure_gap(repo, "docs/*", "non-ascii-name")
    rc, out = run_check("check_structure", repo, capsys)
    findings, _ = parse(out)
    rules = sorted(m["rule"] for m in findings)
    assert rc == 1 and rules == ["case-conflict", "known-gap"], out


# ── 비밀값: 실제 ci.toml 의 패턴 전부에 표본 하나씩 ──────────────────────────────────────

FAKE_ALL = {
    **FAKE,
    "llm_api_key": "sk-ant-" + "Ab3_" * 9,
    "slack_token": "xoxb-" + "1234567890-abcdef",
    "google_api_key": "AIza" + "B" * 35,
}
NEAR_MISS = [
    "AKIA" + "Q" * 15,  # 한 자 모자람
    'password = "short"',  # 20자 미만
    "hf_" + "x" * 10,
    "sk-" + "a" * 10,
    "-----BEGIN PUBLIC KEY-----",
]


def _real_pattern_names() -> set[str]:
    with open(CI_DIR / "ci.toml", "rb") as f:
        return set(tomllib.load(f)["secrets"]["patterns"])


def test_every_real_secret_pattern_has_a_sample():
    """ci.toml 에서 패턴이 빠지거나 새로 생기면 여기서 드러난다(표본 없는 패턴 = 잰 적 없는 패턴)."""
    assert set(FAKE_ALL) == _real_pattern_names()


@pytest.mark.parametrize("rule", sorted(FAKE_ALL))
def test_every_real_secret_pattern_caught(rule, repo, capsys):  # noqa: F811
    put(repo, "docs/leak.md", f"설명\n{FAKE_ALL[rule]}\n")
    rc, out = run_check("check_secrets", repo, capsys)
    findings, _ = parse(out)
    assert rc == 1 and ("docs/leak.md", "2", rule) in [
        (m["path"], m["line"], m["rule"]) for m in findings
    ], out
    assert FAKE_ALL[rule] not in out and FAKE_ALL[rule][5:] not in out  # 값 본체를 찍지 않음


def test_secret_near_misses_pass(repo, capsys):  # noqa: F811
    put(repo, "docs/near.md", "\n".join(NEAR_MISS) + "\n")
    rc, out = run_check("check_secrets", repo, capsys)
    assert rc == 0, out


def test_allow_marker_only_on_its_own_line(repo, capsys):  # noqa: F811
    put(repo, "docs/leak.md", "# pmodel: allow-secret\n" + FAKE_ALL["slack_token"] + "\n")
    rc, out = run_check("check_secrets", repo, capsys)
    assert rc == 1 and "docs/leak.md:2: [slack_token]" in out, out


# ── 큰 파일: 경계와 실제 상한의 단위 ──────────────────────────────────────────────────


def test_large_boundary_exact_limit_passes(repo, capsys):  # noqa: F811
    put(repo, "docs/edge.txt", "y" * 20000)
    rc, out = run_check("check_large_files", repo, capsys)
    assert rc == 0, out
    put(repo, "docs/edge.txt", "y" * 20001)
    rc, out = run_check("check_large_files", repo, capsys)
    assert rc == 1 and "docs/edge.txt: [large-file] 20,001 바이트" in out, out


def test_large_real_limit_is_about_one_megabyte(repo, capsys):  # noqa: F811
    """layout 「공학 관행」: large-files(≥ 1 MB). 단위 실수(KiB·GiB·비트)를 막는다 — 실제 ci.toml 값으로 잰다."""
    with open(CI_DIR / "ci.toml", "rb") as f:
        limit = tomllib.load(f)["large_files"]["max_bytes"]
    assert 1_000_000 <= limit <= 1_048_576, limit
    set_cfg(repo, "max_bytes = 20000", f"max_bytes = {limit}")
    (repo / "docs/one.bin").write_bytes(b"\1" * limit)
    (repo / "docs/over.bin").write_bytes(b"\1" * (limit + 1))
    rc, out = run_check("check_large_files", repo, capsys)
    findings, _ = parse(out)
    assert rc == 1 and [m["path"] for m in findings] == ["docs/over.bin"], out


# ── 구조: 라이선스 파일 ───────────────────────────────────────────────────────────


def test_structure_license_file_text_mismatch(repo, capsys):  # noqa: F811
    put(repo, "LICENSE", "MIT License\n\nCopyright ...\n")
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "LICENSE: [license]" in out and "Apache License" in out, out


def test_structure_notice_missing(repo, capsys):  # noqa: F811
    (repo / "NOTICE").unlink()
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "NOTICE: [license] NOTICE 파일이 없다" in out, out


def test_structure_template_tool_skipped(repo, capsys):  # noqa: F811
    put(repo, "tools/_template/README.md", "# 틀\n")
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 0, out


# ── pre-commit·CI 가 같은 검사를 부르는지 ──────────────────────────────────────────────


def test_precommit_and_ci_call_every_check():
    checks = {p.name for p in CI_DIR.glob("check_*.py")} | {"run_ruff.py"}
    pc = yaml.safe_load((REPO / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    entries = [h["entry"] for r in pc["repos"] for h in r["hooks"]]
    ci = yaml.safe_load((REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    runs = [s.get("run", "") for j in ci["jobs"].values() for s in j["steps"]]
    for name in sorted(checks):
        assert any(f"scripts/ci/{name}" in e for e in entries), f"pre-commit 에 {name} 가 없다"
        assert any(f"scripts/ci/{name}" in r for r in runs), f"CI 에 {name} 가 없다"
    for cmd in [*entries, *runs]:
        for m in re.finditer(r"scripts/ci/(\S+\.py)", cmd):
            assert (CI_DIR / m.group(1)).is_file(), cmd
        if "scripts/ci/" in cmd and "python" in cmd:
            assert " -I " in f" {cmd} ", f"-I 없이 부름: {cmd}"
    assert any("--disable-socket" in r for r in runs), "CI pytest 가 소켓을 막지 않는다"


# ── 실제 저장소 전체 검사(CI 가 할 일 그대로) ───────────────────────────────────────────


@pytest.mark.parametrize(
    "name",
    [
        "check_large_files",
        "check_secrets",
        "check_types_toml",
        "check_structure",  # S3-TE-8 구조 쪽 해소(되돌림 2회차)
        "check_license_header",  # S3-TE-8 머리줄 쪽 해소(P0 spine 2회차 3번, 위반 0 — 조율자 확인 뒤 표시 지움)
        "check_portability",
    ],
)
@REAL_REPO
def test_real_repository_passes(name):
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / f"{name}.py")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert "Traceback" not in r.stderr, r.stderr
    assert r.returncode == 0, r.stdout[-3000:]


@REAL_REPO
def test_real_known_gaps_not_stale_and_counted():
    """실제 ci.toml 의 알려진 공백이 지금 모두 쓰이고(낡지 않음) 건수가 출력된다."""
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "check_license_header.py")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert "Traceback" not in r.stderr, r.stderr
    assert "[known-gap]" not in r.stdout, r.stdout
    with open(CI_DIR / "ci.toml", "rb") as f:
        gaps = tomllib.load(f)["license_header"].get("known_gap", [])
    for g in gaps:
        assert f"— {g['reason']}" in r.stdout, g
    n = int(re.search(r"알려진 공백 (\d+)건\n?$", r.stdout.strip()).group(1))
    assert n >= len(gaps) > 0


def test_gap_unknown_key_rejected(repo):  # noqa: F811
    put(repo, "docs/한글.MD", "x\n")
    put(repo, "docs/한글.md", "x\n")
    cfg = repo / "scripts/ci/ci.toml"
    cfg.write_text(
        cfg.read_text(encoding="utf-8").replace(
            "\n[large_files]",
            '\n[[structure.known_gap]]\nglob = "docs/한글.*"\nrules = "non-ascii-name"\n'
            'reason = "오타"\n\n[large_files]',
            1,
        ),
        encoding="utf-8",
    )
    r = run_sub("check_structure", repo)
    assert_unable(r)  # S3-TE-10 고침(되돌림 3회차): 닫힌 키 목록
    assert "모르는 키" in r.stderr and "rules" in r.stderr, r.stderr


LIC_GAP = '[[license_header.known_gap]]\nglob = "tools/demo/src/**"\n{body}\n'
CLOSED_KEY_CASES = {
    "license_gap_unknown_key": (
        "check_license_header",
        "gaps",
        LIC_GAP.format(body='reasons = "오타"'),
        "reasons",
    ),
    "license_gap_reason_number": (
        "check_license_header",
        "gaps",
        LIC_GAP.format(body="reason = 3"),
        "reason",
    ),
    "large_allow_unknown_key": (
        "check_large_files",
        "allow",
        '{ path = "docs/dump.txt", reason = "시험", until = "2026-12-31" }',
        "until",
    ),
    "large_allow_reason_number": (
        "check_large_files",
        "allow",
        '{ path = "docs/dump.txt", reason = 7 }',
        "reason",
    ),
}


@pytest.mark.parametrize("case", sorted(CLOSED_KEY_CASES))
def test_closed_keys_in_gap_and_allow_entries(case, repo):  # noqa: F811
    """공백·허용 항목은 닫힌 키(공백 glob·rule·reason, 허용 path·reason)와 빈 칸 아닌 문자열 값만 받는다."""
    name, slot, body, key = CLOSED_KEY_CASES[case]
    put(
        repo, "tools/demo/src/pmodel_demo/keyed.py", "x = 1\n"
    )  # 공백이 덮을 위반(낡음과 섞이지 않게)
    put(repo, "docs/dump.txt", "y" * 20001)  # 허용이 덮을 위반
    write_ci(repo, **{slot: body})
    r = run_sub(name, repo)
    assert_unable(r)
    assert key in r.stderr, r.stderr


def test_missing_reason_is_violation_not_unable(repo, capsys):  # noqa: F811
    """빠진 reason 은 설정 오류(2)가 아니라 위반 한 줄(1) — 위 닫힌 키 시험과 경계를 가른다."""
    put(repo, "docs/dump.txt", "y" * 20001)
    write_ci(repo, allow='{ path = "docs/dump.txt" }')
    rc, out = run_check("check_large_files", repo, capsys)
    findings, _ = parse(out)
    assert rc == 1 and ("scripts/ci/ci.toml", "allow") in [
        (m["path"], m["rule"]) for m in findings
    ], out


# ── 조율자 추가(S4): 「다음:」 한 줄은 위반 때만·stderr 에 / 알려진 공백 줄에 경로·규칙·「외 N개」 ──────────


def next_lines(stderr: str) -> list[str]:
    return [ln for ln in stderr.splitlines() if ln.startswith("다음:")]


def test_next_hint_only_on_violation_on_stderr(repo):  # noqa: F811
    ok = run_sub("check_license_header", repo)
    assert ok.returncode == 0 and next_lines(ok.stderr) == [] and "다음:" not in ok.stdout, (
        ok.stderr
    )
    put(repo, "packages/core/src/core/plain.py", "x = 1\n")
    bad = run_sub("check_license_header", repo)
    assert bad.returncode == 1, bad.stdout
    assert len(next_lines(bad.stderr)) == 1, bad.stderr
    assert "다음:" not in bad.stdout, "stdout 은 위반·공백·요약 줄만(기계가 읽는 모양)"


def test_next_hint_negative_hint_on_pass_is_caught(repo, tmp_path):  # noqa: F811
    """음성 대조: 통과에도 「다음:」 을 내는 검사기 사본(조건에서 위반 여부를 뺌) → 같은 판정(next_lines)이 잡는다."""
    cp = tmp_path / "ci_copy"
    shutil.copytree(CI_DIR, cp, ignore=shutil.ignore_patterns("__pycache__"))
    lib = cp / "_cilib.py"
    src = lib.read_text(encoding="utf-8")
    assert "    if result.findings and result.hint:" in src, "대조 대상 줄이 바뀜 — 시험을 고칠 것"
    lib.write_text(
        src.replace("    if result.findings and result.hint:", "    if result.hint:"),
        encoding="utf-8",
    )
    r = subprocess.run(
        [sys.executable, "-I", str(cp / "check_license_header.py"), "--root", str(repo)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "GIT_CEILING_DIRECTORIES": str(repo.parent)},
    )
    print("음성 대조(통과에도 다음:):", r.returncode, next_lines(r.stderr))
    assert r.returncode == 0 and next_lines(r.stderr)


def _gap_line(out: str) -> str:
    return next(ln for ln in out.splitlines() if KNOWN.match(ln))


@pytest.mark.parametrize("n", [1, 3, 5])
def test_known_gap_line_lists_paths_rules_and_more(repo, capsys, n):  # noqa: F811
    for i in range(n):
        put(repo, f"tools/demo/src/pmodel_demo/k{i}.py", "x = 1\n")
    write_ci(repo, gaps=GAP)
    rc, out = run_check("check_license_header", repo, capsys)
    line = _gap_line(out)
    shown = re.findall(r"tools/demo/src/pmodel_demo/k\d\.py \[license-header\]", line)
    assert rc == 0 and line.startswith(f"  알려진 공백 {n}건 — 계보 키 보호 ("), line
    assert len(shown) == min(n, MODS["_cilib"].KNOWN_SHOW), line
    if n > MODS["_cilib"].KNOWN_SHOW:
        assert line.endswith(f" 외 {n - MODS['_cilib'].KNOWN_SHOW}개)"), line
    else:
        assert " 외 " not in line, line


def test_known_gap_line_negative_without_paths(repo, capsys, monkeypatch):  # noqa: F811
    """음성 대조: 경로 없이 건수만 쓰는 옛 줄 대역 → 위 판정(경로·규칙 수)이 잡는다."""
    for i in range(5):
        put(repo, f"tools/demo/src/pmodel_demo/k{i}.py", "x = 1\n")
    write_ci(repo, gaps=GAP)
    lib = MODS["_cilib"]
    monkeypatch.setattr(lib, "KNOWN_SHOW", 0)
    _, out = run_check("check_license_header", repo, capsys)
    line = _gap_line(out)
    print("음성 대조(경로 없는 공백 줄):", line)
    assert not re.findall(r"\[license-header\]", line)
