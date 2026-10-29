# SPDX-License-Identifier: Apache-2.0
"""scripts/ci 검사 시험 — 검사마다 양성(깨끗한 임시 저장소 통과)과 음성 대조(일부러 위반을 넣어 잡히는지).

임시 저장소는 git init 만 한 작은 저장소다(커밋 없음 — 검사는 `git ls-files --cached --others` 를 본다).
spine 로더·계약 시험 키트는 진짜 저장소의 src 를 절대 경로로 가리킨다(규칙을 시험용으로 다시 쓰지 않게).
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CI_DIR = REPO / "scripts/ci"
SCRIPTS = (
    "check_large_files",
    "check_secrets",
    "check_license_header",
    "check_types_toml",
    "check_structure",
    "check_portability",  # 이식성(D2-0154 ④) — 같은 출력·끝 코드 규약을 진다(조율자 결정)
)
HEADER = "# SPDX-License-Identifier: Apache-2.0\n"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git 이 없다")


def _load(name: str):
    """스크립트를 파일 경로로 불러온다. 스크립트가 스스로 scripts/ci 를 sys.path 에 넣고 `_cilib` 을 import 한다."""
    if name == "_cilib":
        return importlib.import_module("_cilib")
    spec = importlib.util.spec_from_file_location(f"ci_{name}", CI_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclass 등이 모듈을 sys.modules 에서 찾는다
    spec.loader.exec_module(mod)
    return mod


MODS = {n: _load(n) for n in (*SCRIPTS, "run_ruff", "_cilib")}

LAYOUT = """# 구성

## 2. 제안 트리

```
/repo/
├── README.md                # 소개
├── LICENSE  NOTICE
├── pyproject.toml  pmodel.toml.example
├── .gitignore
├── docs/
├── packages/
├── tools/
├── tests/
├── scripts/
├── recipes/
│
│   ── 여기부터 git 에서 제외 (.gitignore) ──
├── corpus/                  # 원천
└── work/
```

## 3. 다음 절
"""

GITIGNORE = """/*
!/docs/
!/packages/
!/tools/
!/tests/
!/scripts/
!/recipes/
!/pyproject.toml
!/pmodel.toml.example
!/README.md
!/LICENSE
!/NOTICE
!/.gitignore
corpus/
work/
__pycache__/
"""

CI_TOML = """
[structure]
layout_doc = "docs/layout.md"
layout_heading = "## 2. 제안 트리"
layout_excluded_marker = "여기부터 git 에서 제외"
gitignore = ".gitignore"
testing_src = "{testing}"
license_file = "LICENSE"
license_spdx = "Apache-2.0"
license_file_markers = ["Apache License", "Version 2.0"]
notice_file = "NOTICE"
tool_required = ["pyproject.toml", "README.md", "tool.toml", "src/pmodel_{{name}}/__init__.py", "tests"]
tool_dir_skip = ["_template"]
member_required = ["pyproject.toml"]

[large_files]
max_bytes = 20000
allow = [{allow}]

[secrets]
allow_marker = "pmodel: allow-secret"
max_scan_bytes = 100000
[secrets.patterns]
{patterns}

[license_header]
required = "SPDX-License-Identifier: Apache-2.0"
within_lines = 5
skip_empty = true
include = ["packages/**/*.py", "tools/**/*.py", "scripts/**/*.py"]
exclude = ["scripts/research/**"]
{gaps}

[types_toml]
types = "packages/core/spec/types.toml"
spine_src = "{spine}"
toml_glob = "**/*.toml"

[ruff]
paths = ["packages", "tools", "scripts"]
exclude = ["scripts/research"]

{portability}
"""


def _real_section(name: str) -> str:
    """진짜 ci.toml 의 [name] 절(다음 최상위 표 머리 앞까지)을 그대로 옮긴다 — 시험이 실제 기준값을 잰다."""
    text = (CI_DIR / "ci.toml").read_text(encoding="utf-8")
    body = text.split(f"\n[{name}]\n", 1)[1]
    return f"[{name}]\n" + body.split("\n[", 1)[0].strip() + "\n"


def _real_patterns() -> str:
    """진짜 ci.toml 의 [secrets.patterns] 절을 그대로 옮긴다 — 시험이 실제 패턴을 잰다."""
    text = (CI_DIR / "ci.toml").read_text(encoding="utf-8")
    body = text.split("[secrets.patterns]\n", 1)[1]
    return body.split("\n[", 1)[0].strip()


def write_ci(root: Path, *, allow: str = "", gaps: str = "") -> Path:
    cfg = root / "scripts/ci/ci.toml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        CI_TOML.format(
            testing=(REPO / "packages/pmodel-testing/src").as_posix(),
            spine=(REPO / "packages/pmodel-core/src").as_posix(),
            patterns=_real_patterns(),
            allow=allow,
            gaps=gaps,
            portability=_real_section("portability"),
        ),
        encoding="utf-8",
    )
    return cfg


DEMO_SOURCES = """# 원천 선언(시험용). 원본은 /DATA/raw-data/demo 에서 반입 — 주석의 보관소 경로는 정보일 뿐
[demo_law]
location = ["democorpus/law/*.json"]   # 예전 위치 /raid/Research/dsm/source/law
attachments = { base = "democorpus/law_att" }
basis_note = "원본 /DATA/raw-data/demo/law.zip 을 corpus 에 풀어 둠(D2-0154 ③)"
"""


def put(root: Path, rel: str, text: str = "") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    put(root, "pmodel.toml.example", "corpus_dir = 'corpus'\n")
    put(root, "pyproject.toml", '[tool.uv.workspace]\nmembers = ["packages/*", "tools/demo"]\n')
    shutil.copyfile(REPO / "LICENSE", root / "LICENSE")
    put(root, "NOTICE", "demo\n")
    put(root, "README.md", "# demo\n")
    put(root, ".gitignore", GITIGNORE)
    put(root, "docs/layout.md", LAYOUT)
    put(root, "packages/core/pyproject.toml", '[project]\nname = "core"\nlicense = "Apache-2.0"\n')
    put(root, "packages/core/src/core/__init__.py", HEADER + '"""core."""\n')
    put(root, "packages/core/src/core/empty.py", "")
    put(
        root,
        "packages/core/spec/types.toml",
        '[types.alpha]\nchecks = ["alpha.ok"]\n\n[types.beta]\nis_a = "alpha"\n',
    )
    put(
        root,
        "tools/demo/pyproject.toml",
        '[project]\nname = "pmodel-demo"\nversion = "0.1.0"\nlicense = "Apache-2.0"\n',
    )
    put(root, "tools/demo/README.md", "# demo\n")
    put(root, "tools/demo/tool.toml", '[tool]\nname = "demo"\n')
    put(root, "tools/demo/src/pmodel_demo/__init__.py", HEADER)
    put(root, "scripts/tool.py", "#!/usr/bin/env python3\n" + HEADER).chmod(
        0o755
    )  # shebang 다음 줄 머리줄
    put(root, "tools/demo/tests/test_demo.py", HEADER + "def test_x():\n    pass\n")
    put(root, "scripts/research/old.py", "x = 1\n")  # 범위 밖(머리줄 없어도 됨)
    put(root, "corpus/big.bin", "x" * 50000)  # git 밖 — 어떤 검사도 보지 않아야 함
    put(
        root, "work/notes.txt", "aws " + "AKIA" + "ABCDEFGHIJKLMNOP\n"
    )  # git 밖 비밀값 — 잡히면 안 됨
    put(
        root, "recipes/demo/sources.toml", DEMO_SOURCES
    )  # 원천 위치(corpus 상대) + 보관소는 basis_note·주석에만
    write_ci(root)
    return root


def run_check(name: str, root: Path, capsys, *files: str) -> tuple[int, str]:
    rc = MODS[name].main(
        ["--root", str(root), "--config", str(root / "scripts/ci/ci.toml"), *files]
    )
    return rc, capsys.readouterr().out


# ── 설정 파일 ──────────────────────────────────────────────────────────────


def test_real_config_has_every_section_and_valid_patterns():
    lib = MODS["_cilib"]
    cfg = lib.load_config(CI_DIR / "ci.toml")
    lib.section(
        cfg,
        "structure",
        ["layout_doc", "layout_heading", "gitignore", "testing_src", "tool_required"],
    )
    lib.section(cfg, "large_files", ["max_bytes"])
    lib.section(cfg, "secrets", ["patterns", "allow_marker", "max_scan_bytes"])
    lib.section(cfg, "license_header", ["required", "within_lines", "include"])
    lib.section(cfg, "types_toml", ["types", "spine_src", "toml_glob"])
    lib.section(cfg, "ruff", ["paths"])
    assert MODS["check_secrets"]._compile(cfg["secrets"]["patterns"])
    for gap in cfg["license_header"].get("known_gap", []):
        assert gap.get("glob") and gap.get("reason"), gap


def test_missing_config_is_exit_2_not_pass(repo, capsys):
    (repo / "scripts/ci/ci.toml").unlink()
    rc = MODS["check_large_files"].main(["--root", str(repo)])
    assert rc == 2
    assert "기준값 파일이 없다" in capsys.readouterr().err


def test_glob_regex():
    g = MODS["_cilib"].glob_regex
    assert g("scripts/**/*.py").match("scripts/a.py")
    assert g("scripts/**/*.py").match("scripts/x/y/z.py")
    assert not g("scripts/*.py").match("scripts/x/y.py")
    assert g("tools/ingest/src/**").match("tools/ingest/src/a/b.py")
    assert not g("tools/ingest/src/**").match("tools/ingest/tests/a.py")


# ── 양성: 깨끗한 저장소는 다섯 검사 모두 통과, git 밖(corpus·work)은 보지 않음 ─────────────


@pytest.mark.parametrize("name", SCRIPTS)
def test_clean_repo_passes(name, repo, capsys):
    rc, out = run_check(name, repo, capsys)
    assert rc == 0, out
    assert "corpus/" not in out and "work/" not in out


@pytest.mark.parametrize("name", SCRIPTS)
def test_runs_under_isolated_python(name, repo):
    """pre-commit·CI 와 같은 `python3 -I` 로 돈다(스크립트 디렉터리가 sys.path 에 없어도)."""
    r = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / f"{name}.py"), "--root", str(repo)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "통과" in r.stdout


# ── large_files ───────────────────────────────────────────────────────────


def test_large_file_caught(repo, capsys):
    put(repo, "docs/dump.txt", "y" * 20001)
    rc, out = run_check("check_large_files", repo, capsys)
    assert rc == 1
    assert "docs/dump.txt: [large-file] 20,001 바이트 > 상한 20,000" in out


def test_large_file_allowed_with_reason_is_known_gap(repo, capsys):
    put(repo, "docs/dump.txt", "y" * 20001)
    write_ci(repo, allow='{ path = "docs/dump.txt", reason = "시험" }')
    rc, out = run_check("check_large_files", repo, capsys)
    assert rc == 0
    assert "알려진 공백 1건 — 시험" in out


def test_large_file_allow_without_reason_rejected(repo, capsys):
    write_ci(repo, allow='{ path = "docs/dump.txt" }')
    rc, out = run_check("check_large_files", repo, capsys)
    assert rc == 1 and "[allow]" in out


# ── secrets ───────────────────────────────────────────────────────────────

FAKE = {
    "private_key": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "aws_access_key": "AKIA" + "Q" * 16,
    "github_token": "ghp_" + "a1B2" * 9,
    "huggingface_token": "hf_" + "x" * 34,
    "assigned_secret": 'api_key = "' + "Zx9" * 8 + '"',
}


@pytest.mark.parametrize("rule", sorted(FAKE))
def test_secret_caught_without_printing_value(rule, repo, capsys):
    put(repo, "docs/leak.md", f"설명\n{FAKE[rule]}\n")
    rc, out = run_check("check_secrets", repo, capsys)
    assert rc == 1
    assert f"docs/leak.md:2: [{rule}]" in out
    assert FAKE[rule] not in out  # 값 전체를 찍지 않는다


def test_secret_allow_marker(repo, capsys):
    put(repo, "docs/leak.md", FAKE["aws_access_key"] + "  # pmodel: allow-secret\n")
    rc, out = run_check("check_secrets", repo, capsys)
    assert rc == 0, out


def test_secret_in_ignored_dir_not_scanned(repo, capsys):
    """git 밖(work/·corpus/)은 훑지 않는다 — fixture 의 work/notes.txt 에 비밀값이 있어도 통과."""
    rc, out = run_check("check_secrets", repo, capsys)
    assert rc == 0 and "work/notes.txt" not in out


# ── license_header ────────────────────────────────────────────────────────


def test_license_header_missing_caught(repo, capsys):
    put(repo, "packages/core/src/core/new.py", '"""머리줄 없음."""\n')
    rc, out = run_check("check_license_header", repo, capsys)
    assert rc == 1
    assert "packages/core/src/core/new.py: [license-header]" in out


def test_license_header_too_late_caught(repo, capsys):
    put(repo, "packages/core/src/core/late.py", "\n" * 5 + HEADER)
    rc, out = run_check("check_license_header", repo, capsys)
    assert rc == 1 and "late.py: [license-header]" in out


def test_license_header_known_gap(repo, capsys):
    put(repo, "tools/demo/src/pmodel_demo/keyed.py", "x = 1\n")
    write_ci(
        repo,
        gaps='[[license_header.known_gap]]\nglob = "tools/demo/src/**"\nreason = "계보 키 보호"\n',
    )
    rc, out = run_check("check_license_header", repo, capsys)
    assert rc == 0, out
    assert "알려진 공백 1건 — 계보 키 보호" in out


def test_license_header_stale_known_gap_caught(repo, capsys):
    write_ci(
        repo,
        gaps='[[license_header.known_gap]]\nglob = "tools/demo/src/**"\nreason = "계보 키 보호"\n',
    )
    rc, out = run_check("check_license_header", repo, capsys)
    assert rc == 1 and "[known-gap]" in out and "걸리는 위반이 없다" in out
    # pre-commit 처럼 파일 몇 개만 볼 때는 낡음으로 세지 않는다
    rc, out = run_check(
        "check_license_header", repo, capsys, str(repo / "packages/core/src/core/__init__.py")
    )
    assert rc == 0, out


# ── types_toml ────────────────────────────────────────────────────────────


def test_toml_syntax_error_caught(repo, capsys):
    put(repo, "tools/demo/tool.toml", '[tool]\nname = "demo"\nname = "again"\n')  # 중복 키
    rc, out = run_check("check_types_toml", repo, capsys)
    assert rc == 1 and "tools/demo/tool.toml: [toml-syntax]" in out


def test_types_unknown_parent_caught_by_spine_loader(repo, capsys):
    put(
        repo,
        "packages/core/spec/types.toml",
        '[types.alpha]\nchecks = []\n\n[types.beta]\nis_a = "gamma"\n',
    )
    rc, out = run_check("check_types_toml", repo, capsys)
    assert rc == 1 and "[types-spec]" in out and "gamma" in out


def test_types_missing_caught(repo, capsys):
    (repo / "packages/core/spec/types.toml").unlink()
    rc, out = run_check("check_types_toml", repo, capsys)
    assert rc == 1 and "[missing]" in out


# ── structure ─────────────────────────────────────────────────────────────


def test_structure_non_ascii_name(repo, capsys):
    put(repo, "docs/설명.md", "x\n")
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "docs/설명.md: [non-ascii-name]" in out


def test_structure_case_conflict(repo, capsys):
    put(repo, "docs/Readme.md", "x\n")
    put(repo, "docs/README.md", "x\n")
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "[case-conflict]" in out


def test_structure_whitelist_not_in_layout(repo, capsys):
    put(repo, ".gitignore", GITIGNORE + "!/extra/\n")
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "[whitelist-undocumented]" in out and "'extra'" in out


def test_structure_excluded_dir_whitelisted(repo, capsys):
    put(repo, ".gitignore", GITIGNORE.replace("corpus/\n", "!/corpus/\n"))
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1
    assert "[excluded-whitelisted]" in out and "[excluded-not-listed]" in out


def test_structure_force_tracked_ignored(repo, capsys):
    subprocess.run(["git", "add", "-f", "corpus/big.bin"], cwd=repo, check=True)
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "corpus/big.bin: [tracked-ignored]" in out


def test_structure_tool_shape(repo, capsys):
    (repo / "tools/demo/README.md").unlink()
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "tools/demo: [tool-shape] 도구 디렉터리에 README.md 가 없다" in out


def test_structure_tool_versions_may_differ(repo, capsys):
    """D2-0239 ②: 도구 판은 도구마다 tool.toml 이 정함 — 도구끼리 판이 달라도 구조 검사는 통과(옛 tool-version 규칙 없음).
    도구 안 일관(tool.toml ↔ pyproject ↔ __init__ ↔ uv.lock)은 pmodel-testing test_contract_tools 가 잡음(음성 대조 그쪽)."""
    put(
        repo,
        "tools/other/pyproject.toml",
        '[project]\nname = "pmodel-other"\nversion = "0.2.0"\nlicense = "Apache-2.0"\n',
    )
    for rel in ("README.md", "tool.toml", "src/pmodel_other/__init__.py", "tests/test_o.py"):
        put(repo, f"tools/other/{rel}", HEADER)
    put(repo, "pyproject.toml", '[tool.uv.workspace]\nmembers = ["packages/*", "tools/*"]\n')
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 0 and "tool-version" not in out, out


def test_structure_still_catches_other_rule_with_split_versions(repo, capsys):
    """대조: 판이 갈린 상태에서도 다른 구조 위반(도구 모양)은 그대로 잡힘 — 위 통과가 검사 전체를 끈 결과가 아님."""
    put(
        repo,
        "tools/other/pyproject.toml",
        '[project]\nname = "pmodel-other"\nversion = "0.2.0"\nlicense = "Apache-2.0"\n',
    )
    for rel in ("tool.toml", "src/pmodel_other/__init__.py", "tests/test_o.py"):
        put(repo, f"tools/other/{rel}", HEADER)
    put(repo, "pyproject.toml", '[tool.uv.workspace]\nmembers = ["packages/*", "tools/*"]\n')
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "tools/other: [tool-shape] 도구 디렉터리에 README.md 가 없다" in out, out


def test_structure_member_without_pyproject(repo, capsys):
    put(repo, "packages/loose/src/x.py", HEADER)
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "packages/loose: [member-shape]" in out


def test_structure_license_mismatch(repo, capsys):
    put(repo, "packages/core/pyproject.toml", '[project]\nname = "core"\nlicense = "MIT"\n')
    rc, out = run_check("check_structure", repo, capsys)
    assert rc == 1 and "packages/core/pyproject.toml: [license]" in out


def test_structure_layout_heading_missing_is_exit_2(repo, capsys):
    put(repo, "docs/layout.md", "# 구성\n")
    rc, _ = run_check("check_structure", repo, capsys)
    assert rc == 2


# ── run_ruff ──────────────────────────────────────────────────────────────


def test_ruff_scope_filter():
    f = MODS["run_ruff"]._in_scope
    assert f("tools/a.py", ["tools"], [])
    assert not f("scripts/research/a.py", ["scripts"], ["scripts/research"])
    assert not f("docs/a.py", ["tools"], [])
    assert not f("tools/a.toml", ["tools"], [])


def test_ruff_out_of_scope_files_skipped(repo, capsys):
    put(repo, "scripts/research/bad.py", "import os\n")
    rc = MODS["run_ruff"].main(
        ["check", "--root", str(repo), str(repo / "scripts/research/bad.py")]
    )
    assert rc == 0 and "넘김" in capsys.readouterr().out


def test_ruff_violation_caught(repo):
    try:
        MODS["run_ruff"].ruff_cmd()
    except MODS["_cilib"].CheckError:
        pytest.skip("ruff 가 없다")
    put(repo, "tools/demo/src/pmodel_demo/bad.py", HEADER + "import os\n")
    bad = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), "check", "--root", str(repo)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert bad.returncode == 1 and "F401" in bad.stdout, bad.stdout + bad.stderr
    (repo / "tools/demo/src/pmodel_demo/bad.py").unlink()
    ok = subprocess.run(
        [sys.executable, "-I", str(CI_DIR / "run_ruff.py"), "check", "--root", str(repo)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr
