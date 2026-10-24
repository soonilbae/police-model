# SPDX-License-Identifier: Apache-2.0
"""이식성 검사(check_portability)·ruff 알려진 공백(run_ruff [[ruff.known_gap]]) 시험(test-engineer, P0 spine 2회차 3번).

사람 결정 D2-0154 ④: 단계 1 뒤에는 원본 보관소(/raid/Research/dsm/source·/DATA/raw-data·/DATA/raw-data-agent·
/DATA/manual.tar)가 옮겨지거나 사라져도 이후 단계가 돌아야 한다 — 원천 위치는 corpus 기준 상대 경로, 코드·선언·
산출물 manifest 값에는 보관소 경로가 없어야 한다(주석·basis_note·_intake·docs 는 정보라 뺀다).

기준값은 실제 ci.toml [portability] 절을 그대로 쓴다(test_ci_checks._real_section) — 보관소 목록은 D2-0154 원문과
집합 동일을 따로 단언한다. stdout 은 다른 검사기와 같은 세 모양만(`hits` 가 TE.parse 로 확인 — P2-TE-1 고침 뒤).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import test_ci_checks_te as TE
from test_ci_checks import (
    CI_DIR,
    HEADER,
    REPO,
    put,
    repo,  # noqa: F401 — fixture
    run_check,
)

NAME = "check_portability"
SRC = "recipes/demo/sources.toml"
ARCHIVES_D2_0154 = {
    "/raid/Research/dsm/source",
    "/DATA/raw-data",
    "/DATA/raw-data-agent",
    "/DATA/manual.tar",
}


def hits(out: str) -> list[tuple[str, str, str | None]]:
    """위반 줄 (경로, 규칙, 줄). TE.parse = 모든 stdout 줄이 위반·공백·요약 중 하나이고 요약 위반 수 == 줄 수."""
    findings, _ = TE.parse(out)
    got = [(m["path"], m["rule"], m["line"]) for m in findings]
    return sorted(got, key=lambda t: (t[0], t[1], t[2] or ""))


def port(root: Path, capsys, *files: str) -> tuple[int, str]:
    return run_check(NAME, root, capsys, *files)


def sources(root: Path, body: str) -> None:
    put(root, SRC, body)


ROW = '[demo_x]\nlocation = ["democorpus/x/*.json"]\n'


# ── 양성 ────────────────────────────────────────────────────────────────────────


def test_real_archives_are_the_four_of_d2_0154():
    with open(CI_DIR / "ci.toml", "rb") as f:
        got = set(tomllib.load(f)["portability"]["archives"])
    assert got == ARCHIVES_D2_0154


def test_fixture_clean_passes_with_comment_and_basis_note(repo, capsys):  # noqa: F811
    """기본 fixture: 주석·basis_note 에 보관소 경로가 있어도 통과, 대상 > 0."""
    rc, out = port(repo, capsys)
    assert rc == 0 and hits(out) == [], out
    assert int(re.search(r"대상 (\d+)개", out).group(1)) > 0, out


def _independent_location_count(keys: list[str]) -> int:
    n = 0
    for f in sorted(REPO.glob("recipes/*/sources.toml")):
        doc = tomllib.loads(f.read_text(encoding="utf-8"))
        for entry in doc.values():
            if not isinstance(entry, dict):
                continue
            for key in keys:
                cur = entry
                for part in key.split("."):
                    cur = cur.get(part) if isinstance(cur, dict) else None
                stack = [cur]
                while stack:
                    v = stack.pop()
                    if isinstance(v, str):
                        n += 1
                    elif isinstance(v, list):
                        stack.extend(v)
                    elif isinstance(v, dict):
                        stack.extend(v.values())
    return n


@TE.REAL_REPO
def test_real_repository_passes_and_counts_match():
    """실제 저장소 통과 + 출력한 위치 수·manifest 수가 따로 센 값과 같다(0 이 「없음」으로 숨지 않게)."""
    env = {k: v for k, v in os.environ.items() if k != "PMODEL_OUTPUT"}
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / f"{NAME}.py")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
    )
    assert "Traceback" not in r.stderr, r.stderr
    assert r.returncode == 0, r.stdout[-3000:]
    info = r.stdout + r.stderr  # 안내 줄(위치 수·manifest 수)은 stderr(P2-TE-1 고침)
    with open(CI_DIR / "ci.toml", "rb") as f:
        keys = tomllib.load(f)["portability"]["location_keys"]
    want = _independent_location_count(keys)
    assert want > 0
    assert re.search(rf"sources 위치 {want}개", info), (want, info)
    out_dir = REPO / "output"
    if (REPO / "pmodel.toml").is_file():
        v = tomllib.loads((REPO / "pmodel.toml").read_text(encoding="utf-8")).get("output_dir")
        if v:
            out_dir = REPO / v
    if out_dir.is_dir():
        n = sum(1 for p in out_dir.glob("**/manifest.json") if p.is_file())
        assert f"manifest {n}개" in info, info
    else:
        assert "잴 것 없음" in info, info


# ── 음성: sources 위치 ─────────────────────────────────────────────────────────────

LOCATION_BAD = {
    "abs_archive": ('location = ["/DATA/raw-data/x/*.json"]', [("location-absolute", 1)]),
    "parent": ('location = ["../x/*.json"]', [("location-parent", 1)]),
    "parent_inner": ('location = ["a/../../b/*.json"]', [("location-parent", 1)]),
    "parent_backslash": ('location = ["a\\\\..\\\\b"]', [("location-parent", 1)]),
    "tilde": ('location = ["~/x/*.json"]', [("location-absolute", 1)]),
    "windows_drive": ('location = ["C:\\\\data\\\\x.json"]', [("location-absolute", 1)]),
    "scalar_string_abs": ('location = "/DATA/raw-data-agent/x"', [("location-absolute", 1)]),
    "attachments_base": (
        'location = ["a/*.json"]\nattachments = { base = "/home/u" }',
        [("location-absolute", 1)],
    ),
    "split_index_path": (
        'location = ["a/*.json"]\nsplit_index = { path = "/mnt/x" }',
        [("location-absolute", 1)],
    ),
    "join_index_parent": (
        'location = ["a/*.json"]\njoin = { index = "../idx.parquet" }',
        [("location-parent", 1)],
    ),
    "new_key_abs": ('location = ["a/*.json"]\nextra_dir = "/srv/x"', [("absolute-path", 1)]),
    "new_key_archive_once": (
        'location = ["a/*.json"]\nextra_dir = "/DATA/manual.tar"',
        [("absolute-path", 1)],
    ),
    "type_and_empty": ('location = ["a", 3, ""]', [("location-empty", 1), ("location-type", 1)]),
    "scalar_int": ("location = 3", [("location-type", 1)]),
    "empty_list_item_space": ('location = ["  "]', [("location-empty", 1)]),
}


@pytest.mark.parametrize("case", sorted(LOCATION_BAD))
def test_location_violation_caught_once(case, repo, capsys):  # noqa: F811
    body, want = LOCATION_BAD[case]
    sources(
        repo, f"{ROW}\n[demo_bad]\n{body}\n"
    )  # 깨끗한 행 하나를 앞에 — 위치 0개(검사 불능)와 갈라 본다
    rc, out = port(repo, capsys)
    got = hits(out)
    assert rc == 1, out
    assert [p for p, _, _ in got] == [SRC] * len(got), out
    rules = sorted(r for _, r, _ in got)
    assert rules == sorted(r for r, k in want for _ in range(k)), (
        out
    )  # 같은 값을 두 규칙으로 겹쳐 적지 않음


LOCATION_OK = {
    "dot_prefix": 'location = ["./a/*.json"]',
    "dots_in_name": 'location = ["a..b/*.json", "v1.2..3/x.json"]',
    "korean": 'location = ["lawcorpus/법률_데이터/*.json"]',
    "eol_comment": 'location = ["a/*.json"]   # 원래 /DATA/raw-data/a — 정보',
    "basis_note_archive": 'location = ["a/*.json"]\nbasis_note = "원본 /raid/Research/dsm/source/a.zip"',
    "nested_basis_note": 'location = ["a/*.json"]\n[demo_x.meta]\nbasis_note = "/DATA/raw-data-agent/x"',
}


@pytest.mark.parametrize("case", sorted(LOCATION_OK))
def test_location_near_miss_passes(case, repo, capsys):  # noqa: F811
    sources(repo, f"[demo_x]\n{LOCATION_OK[case]}\n")
    rc, out = port(repo, capsys)
    assert rc == 0 and hits(out) == [], out


def test_only_row_non_string_is_location_type(repo, capsys):  # noqa: F811
    """위치 키는 있는데 값이 문자열이 아니면 위치 0개라도 「키 오타」(검사 불능)가 아니라 location-type 위반(1)."""
    sources(repo, "[demo_x]\nlocation = 3\n")
    rc, out = port(repo, capsys)
    assert rc == 1 and hits(out) == [(SRC, "location-type", None)], out


def test_all_rows_non_string_is_location_type_each(repo, capsys):  # noqa: F811
    """위치 값이 모두 문자열이 아니면(위치 0개) 행마다 location-type 위반, 끝 1 — 검사 불능 2 로 뭉치지 않는다."""
    sources(repo, "[a]\nlocation = 3\n[b]\nlocation = [1, 2]\n[c]\nattachments = { base = 7 }\n")
    rc, out = port(repo, capsys)
    assert rc == 1, out
    assert [r for _, r, _ in hits(out)] == ["location-type"] * 3, out


def test_location_key_absent_everywhere_is_exit_2(repo):  # noqa: F811
    """위치 키가 어느 행에도 없으면 검사 불능(2) — 문구가 키 이름을 가리킨다."""
    sources(repo, '[demo_x]\nplace = ["a/*.json"]\n')
    r = TE.run_sub(NAME, repo)
    TE.assert_unable(r)
    assert "어느 행에도 없다" in r.stderr, r.stderr


def test_two_rows_two_lines(repo, capsys):  # noqa: F811
    """첫 위반에서 멈추지 않는다."""
    sources(repo, '[a]\nlocation = ["/x/a"]\n[b]\nlocation = ["../b"]\n')
    rc, out = port(repo, capsys)
    assert rc == 1 and [r for _, r, _ in hits(out)] == ["location-absolute", "location-parent"], out


# ── 음성: 코드·선언 파일의 보관소 경로 ─────────────────────────────────────────────────

ARCHIVE_BAD = {
    "py_string": (
        "tools/demo/src/pmodel_demo/a.py",
        HEADER + 'SRC = "/raid/Research/dsm/source/etc"\n',
        "2",
        "/raid/Research/dsm/source",
    ),
    "py_fstring": (
        "tools/demo/src/pmodel_demo/a.py",
        HEADER + 'x = 1\nP = f"/DATA/manual.tar/{x}"\n',
        "3",
        "/DATA/manual.tar",
    ),
    "py_hash_inside_string": (
        "packages/core/src/core/a.py",
        HEADER + 'X = "# /DATA/raw-data/y"  # 따옴표 안의 # 은 주석이 아니다\n',
        "2",
        "/DATA/raw-data",
    ),
    "py_syntax_error": (
        "tools/demo/src/pmodel_demo/broken.py",
        HEADER + 'P = "/DATA/raw-data/z\ndef (:\n',
        "2",
        "/DATA/raw-data",
    ),
    "yaml_value_longest_name": (
        "recipes/demo/config.yaml",
        "hf: /DATA/raw-data-agent/hf\n",
        "1",
        "/DATA/raw-data-agent",
    ),
    "yaml_quoted_hash": (
        "recipes/demo/config.yaml",
        'k: "a # /DATA/raw-data/b"\n',
        "1",
        "/DATA/raw-data",
    ),
    "sh_line": ("tools/demo/run.sh", "cp /DATA/raw-data/a corpus/\n", "1", "/DATA/raw-data"),
    "readme_md": (
        "tools/demo/README.md",
        "# demo\n원본: /DATA/raw-data/x\n",
        "2",
        "/DATA/raw-data",
    ),
    "packages_md": (  # D2-0159 ⑤ — packages/ 안 문서도 검사 대상(운영자가 복사하는 명령이 담김)
        "packages/demo/README.md",
        "# demo\n```\ncp /DATA/raw-data/x corpus/\n```\n",
        "3",
        "/DATA/raw-data",
    ),
    "tool_toml_value": (
        "tools/demo/tool.toml",
        '[tool]\nname = "demo"\nroot = "/DATA/raw-data/x"\n',
        None,
        "/DATA/raw-data",
    ),
    "json_value": (
        "packages/core/spec/paths.json",
        json.dumps({"a": {"b": ["ok", "/raid/Research/dsm/source/q"]}}),
        None,
        "/raid/Research/dsm/source",
    ),
    "json_key": (
        "packages/core/spec/keys.json",
        json.dumps({"/DATA/raw-data/k": 1}),
        None,
        "/DATA/raw-data",
    ),
}


@pytest.mark.parametrize("case", sorted(ARCHIVE_BAD))
def test_archive_path_in_code_caught(case, repo, capsys):  # noqa: F811
    rel, text, line, archive = ARCHIVE_BAD[case]
    put(repo, rel, text)
    rc, out = port(repo, capsys)
    assert rc == 1 and hits(out) == [(rel, "archive-path", line)], out
    names = re.findall(r"보관소 경로 '([^']+)'", out)
    assert names == [archive], out  # 긴 이름(raw-data-agent)을 짧은 이름(raw-data)으로 적지 않는다


ARCHIVE_OK = {
    "py_comment": ("tools/demo/src/pmodel_demo/a.py", HEADER + "# 원본 /DATA/raw-data/x\nx = 1\n"),
    "py_eol_comment": (
        "tools/demo/src/pmodel_demo/a.py",
        HEADER + "x = 1  # 예전 /raid/Research/dsm/source\n",
    ),
    "yaml_comment": ("recipes/demo/config.yaml", "k: 1  # /DATA/raw-data-agent/hf\n"),
    "toml_comment": ("tools/demo/tool.toml", '[tool]\nname = "demo"  # /DATA/raw-data/x\n'),
    "toml_basis_note": (
        "tools/demo/tool.toml",
        '[tool]\nname = "demo"\n[tool.src]\nbasis_note = "/DATA/manual.tar 에서"\n',
    ),
    "docs": ("docs/intake.md", "원본 /DATA/raw-data/x 에서 반입\n"),
    "intake_record": ("tools/demo/_intake/log.json", json.dumps({"from": "/DATA/raw-data/x"})),
    "recipes_intake": ("recipes/demo/_intake/n.txt", "/raid/Research/dsm/source/y\n"),
    "outside_scan_include": ("scripts/fetch.py", HEADER + 'P = "/DATA/raw-data/x"\n'),
    "similar_but_other": ("tools/demo/src/pmodel_demo/a.py", HEADER + 'P = "/DATA/raw_data/x"\n'),
}


@pytest.mark.parametrize("case", sorted(ARCHIVE_OK))
def test_archive_path_in_comment_or_excluded_passes(case, repo, capsys):  # noqa: F811
    rel, text = ARCHIVE_OK[case]
    put(repo, rel, text)
    rc, out = port(repo, capsys)
    assert rc == 0 and hits(out) == [], out


def test_file_mode_scans_only_given_and_skips_output(repo, capsys):  # noqa: F811
    bad = put(repo, "tools/demo/src/pmodel_demo/a.py", HEADER + 'P = "/DATA/raw-data/x"\n')
    put(repo, "output/demo/a/manifest.json", json.dumps({"p": "/DATA/raw-data/x"}))
    ok = put(repo, "tools/demo/src/pmodel_demo/b.py", HEADER + "x = 1\n")
    rc, out = port(repo, capsys, str(ok))
    assert rc == 0 and hits(out) == [], out
    rc, out = port(repo, capsys, str(bad))
    assert rc == 1 and hits(out) == [("tools/demo/src/pmodel_demo/a.py", "archive-path", "2")], out


# ── output manifest ─────────────────────────────────────────────────────────────


def port_both(root: Path, capsys) -> tuple[int, str, str]:
    """안내 줄(잴 것 없음 등)은 stderr(P2-TE-1 고침) — stdout·stderr 를 둘 다 돌려준다."""
    rc = TE.MODS[NAME].main(["--root", str(root), "--config", str(root / "scripts/ci/ci.toml")])
    c = capsys.readouterr()
    return rc, c.out, c.err


def test_output_manifest_archive_value_caught(repo, capsys, monkeypatch):  # noqa: F811
    monkeypatch.delenv("PMODEL_OUTPUT", raising=False)
    rel = "output/ingest/law/ab12/manifest.json"
    put(repo, rel, json.dumps({"inputs": [{"path": "/DATA/raw-data/law/a.zip"}]}))
    rc, out = port(repo, capsys)
    assert rc == 1 and hits(out) == [(rel, "archive-path", None)], out


def test_output_manifest_basis_note_and_other_files_pass(repo, capsys, monkeypatch):  # noqa: F811
    monkeypatch.delenv("PMODEL_OUTPUT", raising=False)
    put(
        repo,
        "output/ingest/law/ab12/manifest.json",
        json.dumps({"inputs": [{"path": "law/a.json", "basis_note": "/DATA/raw-data/law"}]}),
    )
    put(repo, "output/ingest/law/ab12/notes.json", json.dumps({"p": "/DATA/raw-data/law"}))
    rc, out = port(repo, capsys)
    assert rc == 0 and hits(out) == [], out


def test_output_missing_says_nothing_to_measure(repo, capsys, monkeypatch):  # noqa: F811
    monkeypatch.delenv("PMODEL_OUTPUT", raising=False)
    assert not (repo / "output").exists()
    rc, out, err = port_both(repo, capsys)
    assert rc == 0 and hits(out) == [] and "잴 것 없음" in out + err, out + err


def test_pmodel_output_empty_dir_says_zero_manifests(repo, capsys, monkeypatch, tmp_path):  # noqa: F811
    put(
        repo, "output/x/manifest.json", json.dumps({"p": "/DATA/raw-data/x"})
    )  # 우선순위가 낮아 보지 않음
    empty = tmp_path / "alt_out"
    empty.mkdir()
    monkeypatch.setenv("PMODEL_OUTPUT", str(empty))
    rc, out, err = port_both(repo, capsys)
    assert rc == 0 and hits(out) == [], out
    assert "manifest 0개" in out + err, out + err


def test_pmodel_toml_output_dir_is_used(repo, capsys, monkeypatch):  # noqa: F811
    monkeypatch.delenv("PMODEL_OUTPUT", raising=False)
    put(repo, "pmodel.toml", 'output_dir = "alt"\n')
    put(repo, "alt/t/a/manifest.json", json.dumps({"p": "/DATA/manual.tar"}))
    rc, out = port(repo, capsys)
    assert rc == 1 and [r for _, r, _ in hits(out)] == ["archive-path"], out


def test_output_opens_only_manifests(repo, capsys, monkeypatch):  # noqa: F811
    """output/ 안에서는 manifest.json 만 연다 — 다른 산출 파일(대용량 parquet 등)은 열지 않는다."""
    monkeypatch.delenv("PMODEL_OUTPUT", raising=False)
    put(repo, "output/ingest/law/ab12/manifest.json", json.dumps({"ok": 1}))
    put(repo, "output/ingest/law/ab12/data.jsonl", '{"p": "/DATA/raw-data/x"}\n')
    put(repo, "output/_partial/x.json", json.dumps({"p": "/DATA/raw-data/x"}))
    TE._SEEN = []
    try:
        rc, out = port(repo, capsys)
    finally:
        seen, TE._SEEN = TE._SEEN, None
    opened = sorted(p for e, p in seen if e == "open" and p.startswith(str(repo / "output")))
    assert opened == [str(repo / "output/ingest/law/ab12/manifest.json")], opened
    assert rc == 0, out


def test_output_symlinked_dir_not_followed(repo, capsys, monkeypatch, tmp_path):  # noqa: F811
    """output 안 링크 디렉터리(예: 보관소로 건 링크)는 따라가지 않는다. 3.12(CI)의 Path.glob("**") 는 링크를 따라간다."""
    monkeypatch.delenv("PMODEL_OUTPUT", raising=False)
    far = tmp_path / "far"
    put(far, "deep/manifest.json", json.dumps({"p": "/DATA/raw-data/x"}))
    (repo / "output").mkdir()
    (repo / "output/linked").symlink_to(far, target_is_directory=True)
    TE._SEEN = []
    try:
        rc, out = port(repo, capsys)
    finally:
        seen, TE._SEEN = TE._SEEN, None
    assert not [p for _, p in seen if p.startswith(str(far))], out
    assert rc == 0, out


# ── 격리·검사 불능 ───────────────────────────────────────────────────────────────


def test_never_opens_corpus_work_dsm_even_with_location(repo, capsys):  # noqa: F811
    """위치 값은 문자열로만 본다 — corpus 의 그 파일을 열어 보지 않는다."""
    TE.poison(repo)
    put(repo, "corpus/democorpus/law/a.json", '{"p": "/DATA/raw-data/x"}')
    TE._SEEN = []
    try:
        rc, out = port(repo, capsys)
    finally:
        seen, TE._SEEN = TE._SEEN, None
    bad = [p for _, p in seen for d in ("corpus", "work", "dsm") if p.startswith(str(repo / d))]
    assert not bad and rc == 0, (bad, out)


UNABLE = {
    "sources_glob_matches_nothing": (
        'sources_glob = ["recipes/*/sources.toml"]',
        'sources_glob = ["recipe/*/sources.toml"]',
        "sources 파일이 없다",
    ),
    "location_keys_typo": (
        'location_keys = ["location", "attachments", "join.index", "split_index.path"]',
        'location_keys = ["locaton"]',
        "위치 값을 하나도 읽지 못했다",
    ),
    "scan_include_matches_nothing": (
        'scan_include = ["recipes/**", "packages/**", "tools/**"]',
        'scan_include = ["recipe/**"]',
        "scan_include",
    ),
    "archives_empty": (
        'archives = ["/raid/Research/dsm/source", "/DATA/raw-data", "/DATA/raw-data-agent", "/DATA/manual.tar"]',
        "archives = []",
        "archives",
    ),
}


@pytest.mark.parametrize("case", sorted(UNABLE))
def test_misconfigured_is_exit_2(case, repo):  # noqa: F811
    old, new, why = UNABLE[case]
    TE.set_cfg(repo, old, new)
    r = TE.run_sub(NAME, repo)
    TE.assert_unable(r)
    assert why in r.stderr, r.stderr


def test_section_missing_is_exit_2(repo):  # noqa: F811
    cfg = repo / "scripts/ci/ci.toml"
    text = cfg.read_text(encoding="utf-8")
    head, tail = text.split("[portability]\n", 1)
    cfg.write_text(head + tail.split("\n[", 1)[1] if "\n[" in tail else head, encoding="utf-8")
    TE.assert_unable(TE.run_sub(NAME, repo))


def test_sources_not_toml_is_finding_not_traceback(repo, capsys):  # noqa: F811
    sources(repo, "[demo_x\nlocation = 1\n")
    rc, out = port(repo, capsys)
    assert rc == 1 and hits(out) == [(SRC, "location-type", None)], out
    r = TE.run_sub(NAME, repo)
    assert r.returncode == 1 and "Traceback" not in r.stderr, r.stdout + r.stderr


# ── run_ruff 알려진 공백 ─────────────────────────────────────────────────────────

UGLY = "tools/demo/src/pmodel_demo/ugly.py"
CLEAN = "tools/demo/src/pmodel_demo/clean.py"


def _ruff_or_skip() -> None:
    try:
        TE.MODS["run_ruff"].ruff_cmd()
    except TE.MODS["_cilib"].CheckError:
        pytest.skip("ruff 가 없다")


def ruff(root: Path, mode: str, *files: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), mode, "--root", str(root), *files],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "GIT_CEILING_DIRECTORIES": str(root.parent)},
    )


def ruff_gaps(root: Path, *entries: tuple[str, str | None, str | None]) -> None:
    cfg = root / "scripts/ci/ci.toml"
    text = cfg.read_text(encoding="utf-8")
    for glob, rule, reason in entries:
        text += f'\n[[ruff.known_gap]]\nglob = "{glob}"\n'
        if rule is not None:
            text += f'rule = "{rule}"\n'
        if reason is not None:
            text += f'reason = "{reason}"\n'
    cfg.write_text(text, encoding="utf-8")


@pytest.fixture
def rrepo(repo):  # noqa: F811 — fixture 이름
    _ruff_or_skip()
    # ruff 가 저장소 밖 pyproject 를 설정으로 집지 않게 — 시험 저장소 설정만
    put(repo, "ruff.toml", 'line-length = 100\n[lint]\nselect = ["F", "E"]\n')
    put(repo, UGLY, HEADER + "x=  1\n")  # format 위반만(check 는 깨끗)
    put(repo, CLEAN, HEADER + "x = 1\n")
    return repo


def test_ruff_baseline_ugly_is_caught_without_gap(rrepo):
    r = ruff(rrepo, "format")
    assert r.returncode == 1 and "ugly.py" in r.stdout + r.stderr, r.stdout + r.stderr
    assert ruff(rrepo, "check").returncode == 0


def test_ruff_format_gap_hides_and_counts(rrepo):
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, "format")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "  알려진 공백 1건 — 형식만 보류 (tools/demo/src/pmodel_demo/ugly.py)" in r.stdout, (
        r.stdout
    )
    assert re.search(r"알려진 공백 범위 1개\(위반 1건", r.stdout), r.stdout


def test_ruff_format_gap_does_not_hide_check(rrepo):
    """format 만 뺀 파일도 lint 는 그대로 잰다."""
    put(rrepo, UGLY, HEADER + "import os\nx=  1\n")  # F401
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, "check")
    assert r.returncode == 1 and "ugly.py" in r.stdout + r.stderr, r.stdout + r.stderr
    assert "형식만 보류" not in r.stdout, r.stdout


def test_ruff_check_gap_does_not_hide_format(rrepo):
    ruff_gaps(rrepo, (UGLY, "check", "lint 만 보류"))
    r = ruff(rrepo, "format")
    assert r.returncode == 1 and "ugly.py" in r.stdout + r.stderr, r.stdout + r.stderr


def test_ruff_gap_does_not_hide_file_outside_glob(rrepo):
    put(rrepo, "tools/demo/src/pmodel_demo/ugly2.py", HEADER + "y=  2\n")
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, "format")
    assert r.returncode == 1 and "ugly2.py" in r.stdout + r.stderr, r.stdout + r.stderr


def test_ruff_stale_format_gap_fails_full_scan(rrepo):
    """format 공백 범위가 이미 형식에 맞으면(낡음) 전체 검사는 실패 — 고친 뒤 목록에서 지우라는 뜻."""
    put(rrepo, UGLY, HEADER + "x = 1\n")
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, "format")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "[known-gap]" in r.stdout and "걸리는 위반이 없다" in r.stdout, r.stdout
    c = ruff(rrepo, "check")  # 그 공백은 format 전용 — check 에서는 낡음으로 세지 않는다
    assert c.returncode == 0 and "[known-gap]" not in c.stdout, c.stdout


def test_ruff_stale_gap_not_reported_in_file_mode(rrepo):
    put(rrepo, UGLY, HEADER + "x = 1\n")
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, "format", str(rrepo / CLEAN))
    assert r.returncode == 0 and "[known-gap]" not in r.stdout, r.stdout


def test_ruff_file_mode_only_gapped_file_passes_with_count(rrepo):
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, "format", str(rrepo / UGLY))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "알려진 공백 1건 — 형식만 보류" in r.stdout, r.stdout


def test_ruff_gap_without_reason_fails(rrepo):
    ruff_gaps(rrepo, (UGLY, "format", None))
    r = ruff(rrepo, "format")
    assert r.returncode == 1 and "사유가 없다" in r.stdout, r.stdout + r.stderr


def test_ruff_gap_bad_rule_is_exit_2(rrepo):
    ruff_gaps(rrepo, (UGLY, "fromat", "오타"))
    r = ruff(rrepo, "format")
    assert r.returncode == 2 and "검사를 하지 못했다" in r.stderr and "Traceback" not in r.stderr, (
        r.stderr
    )


def test_ruff_gap_unknown_key_is_exit_2(rrepo):
    cfg = rrepo / "scripts/ci/ci.toml"
    cfg.write_text(
        cfg.read_text(encoding="utf-8")
        + f'\n[[ruff.known_gap]]\nglob = "{UGLY}"\nrule = "format"\nreason = "x"\nexpires = "2027"\n',
        encoding="utf-8",
    )
    r = ruff(rrepo, "format")
    assert r.returncode == 2 and "Traceback" not in r.stderr, r.stdout + r.stderr


def test_ruff_first_matching_gap_wins(rrepo):
    """좁은 항목이 먼저면 그 항목만 쓰이고, 뒤의 넓은 항목은 걸리는 것이 없어 낡음으로 실패한다."""
    ruff_gaps(
        rrepo,
        (UGLY, "format", "좁은 사유"),
        ("tools/demo/src/**", "format", "넓은 사유"),
    )
    r = ruff(rrepo, "format")
    assert "알려진 공백 1건 — 좁은 사유" in r.stdout, r.stdout
    assert "넓은 사유" not in r.stdout.split("[known-gap]")[0], r.stdout
    assert r.returncode == 1 and "'tools/demo/src/**' (format) 에 걸리는 위반이 없다" in r.stdout, (
        r.stdout
    )


@TE.REAL_REPO
@pytest.mark.parametrize("mode", ["check", "format"])
def test_real_ruff_gaps_not_stale_and_reasons_printed(mode):
    """실제 ci.toml 의 ruff 공백이 낡지 않았고(그 모드 공백마다 사유 출력), 검사 불능(2)이 아니다."""
    _ruff_or_skip()
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), mode],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert r.returncode in (0, 1) and "Traceback" not in r.stderr, r.stderr
    assert "[known-gap]" not in r.stdout, r.stdout
    with open(CI_DIR / "ci.toml", "rb") as f:
        gaps = tomllib.load(f)["ruff"].get("known_gap", [])
    for g in gaps:
        if g.get("rule", mode) == mode:
            assert f"— {g['reason']} (" in r.stdout, (mode, g)


# 저장소 상태 P2-TE-2(옛: check·format 둘 다 xfail strict) — 되돌림 2회차에 lint 정리·packages 시험 쪽 71파일 ruff format 으로
# 둘 다 통과해 표시를 지움(T1 진행 기록). 다시 어기면 이 시험이 빨간불.
@TE.REAL_REPO
@pytest.mark.parametrize("mode", ["check", "format"])
def test_real_ruff_passes(mode):
    _ruff_or_skip()
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), mode],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


FAKE_RUFF = """#!/bin/sh
echo "$*" >> "{log}"
if [ "$1" = "--version" ]; then echo "ruff 0.0.1"; exit 0; fi
echo "가짜 ruff(잠근 판 아님)" >&2
exit 3
"""


# 결함 P2-TE-3 고침(되돌림 1회차): 이 파이썬 -m ruff → .venv → PATH 순, uv.lock 판과 같은 첫 후보
@pytest.mark.parametrize("mode", ["check", "format"])
def test_ruff_uses_locked_ruff_even_if_other_on_path(mode, rrepo, tmp_path):
    """이 파이썬에 잠근 ruff 가 있으면 PATH 의 다른 판 ruff 를 쓰지 않는다(판 조회 `--version` 은 무방)."""
    if subprocess.run([sys.executable, "-m", "ruff", "--version"], capture_output=True).returncode:
        pytest.skip("이 파이썬에 ruff 가 없다(잠근 판 비교 불가)")
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    log = tmp_path / "fake_ruff.log"
    fake = tmp_path / "fakebin" / "ruff"
    fake.parent.mkdir()
    fake.write_text(FAKE_RUFF.format(log=log), encoding="utf-8")
    fake.chmod(0o755)
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), mode, "--root", str(rrepo)],
        cwd=rrepo,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PATH": f"{fake.parent}:{os.environ.get('PATH', '')}"},
    )
    calls = [
        ln for ln in (log.read_text().splitlines() if log.exists() else []) if ln != "--version"
    ]
    assert calls == [], (calls, r.stdout + r.stderr)
    assert r.returncode == 0, r.stdout + r.stderr


def _lock(root: Path, version: str | None) -> None:
    if version is None:
        (root / "uv.lock").unlink(missing_ok=True)
    else:
        put(root, "uv.lock", f'version = 1\n\n[[package]]\nname = "ruff"\nversion = "{version}"\n')


def _here_ruff_version() -> str:
    r = subprocess.run([sys.executable, "-m", "ruff", "--version"], capture_output=True, text=True)
    if r.returncode:
        pytest.skip("이 파이썬에 ruff 가 없다")
    return r.stdout.split()[-1]


NOTICE = re.compile(r"^알림: ruff (\S+)\((.+)\) 로 돈다 — (.+)\. 잠근 판으로", re.M)


@pytest.mark.parametrize("mode", ["check", "format"])
def test_ruff_lock_matches_no_notice(mode, rrepo):
    _lock(rrepo, _here_ruff_version())
    ruff_gaps(rrepo, (UGLY, "format", "형식만 보류"))
    r = ruff(rrepo, mode)
    assert r.returncode == 0 and not NOTICE.search(r.stderr), r.stdout + r.stderr


@pytest.mark.parametrize(
    ("lock", "why"),
    [
        ("9.9.9", "uv.lock 의 판 9.9.9 과 다르다"),
        (None, "uv.lock 에서 ruff 판을 읽지 못해 대조하지 않았다"),
        ("BROKEN", "uv.lock 에서 ruff 판을 읽지 못해 대조하지 않았다"),
        ("NORUFF", "uv.lock 에서 ruff 판을 읽지 못해 대조하지 않았다"),
    ],
)
def test_ruff_lock_mismatch_or_missing_notice(lock, why, rrepo):
    """판이 lock 과 다르거나 lock 을 못 읽으면 stderr 에 알림 한 줄 — 끝 코드는 바꾸지 않는다(검사는 돈다)."""
    here = _here_ruff_version()
    if lock == "BROKEN":
        put(rrepo, "uv.lock", "[[package]\n")
    elif lock == "NORUFF":
        put(rrepo, "uv.lock", 'version = 1\n\n[[package]]\nname = "pyarrow"\nversion = "1.0"\n')
    else:
        _lock(rrepo, lock)
    r = ruff(rrepo, "check")
    m = NOTICE.findall(r.stderr)
    assert len(m) == 1 and m[0][0] == here and m[0][2] == why, r.stderr
    assert sys.executable in m[0][1], r.stderr  # 첫 후보 = 이 파이썬의 -m ruff
    assert r.returncode == 0 and "알림" not in r.stdout, r.stdout + r.stderr


def test_ruff_lock_prefers_matching_candidate_over_first(rrepo, tmp_path):
    """lock 판과 같은 후보가 뒤(PATH)에 있으면 그것을 쓴다 — 판의 정본은 uv.lock."""
    here = _here_ruff_version()
    log = tmp_path / "path_ruff.log"
    fake = tmp_path / "fakebin" / "ruff"
    fake.parent.mkdir()
    fake.write_text(
        f'#!/bin/sh\necho "$*" >> "{log}"\n'
        'if [ "$1" = "--version" ]; then echo "ruff 0.0.7"; exit 0; fi\n'
        f'exec "{sys.executable}" -m ruff "$@"\n',
        encoding="utf-8",
    )
    fake.chmod(0o755)
    _lock(rrepo, "0.0.7")
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), "check", "--root", str(rrepo)],
        cwd=rrepo,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PATH": f"{fake.parent}:{os.environ.get('PATH', '')}"},
    )
    calls = [ln for ln in log.read_text().splitlines() if ln != "--version"]
    assert calls, (here, r.stdout + r.stderr)  # lock 과 같은 판(가짜 0.0.7)으로 실제 검사
    assert r.returncode == 0 and not NOTICE.search(r.stderr), r.stdout + r.stderr
