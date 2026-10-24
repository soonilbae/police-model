# SPDX-License-Identifier: Apache-2.0
"""시험 묶음 나누기(기본 = slow 제외 · 전체 = 한 명령) 구조 시험(test-engineer, P0 spine 2회차 4번).

지키는 것:
  ① pyproject addopts 의 -m 이 gpu·network·slow 를 뺀다(기본 `pytest -q` 가 빠른 묶음).
  ② CI 에 pytest 잡이 둘(기본 · 전체) 있고, 둘 다 PR 마다 돈다(잡에 `if:` 없음, on 에 pull_request).
  ③ 두 명령의 실제 뜻 — 실제 addopts·마커와 CI 의 실제 인자로 작은 사본 프로젝트를 돌려 본다(-m 은 마지막 것만 이김):
     기본 = 표식 없는 시험만, 전체 = 표식 없음 + slow, gpu·network 는 어느 쪽에도 없음.
  ④ 개수 보존: 저장소 실제 수집에서 기본 ∪ slow = 전체, 기본 ∩ slow = ∅.
음성 대조는 같은 검사 함수에 깨뜨린 사본(전체 잡을 지운 ci.yml · `and not slow` 를 뺀 addopts · `slow or not slow`)을
넣어 문제를 보고하는지 본다.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github/workflows/ci.yml"
PYPROJECT = ROOT / "pyproject.toml"
FULL_M = "not gpu and not network"


# ── 읽기 ──────────────────────────────────────────────────────────────────────
def pytest_conf(text: str) -> dict:
    return tomllib.loads(text)["tool"]["pytest"]["ini_options"]


def last_m(args: list[str]) -> str | None:
    """-m 은 마지막 것만 이긴다 — 마지막 값을 돌려준다."""
    out = None
    for i, a in enumerate(args):
        if a == "-m" and i + 1 < len(args):
            out = args[i + 1]
        elif a.startswith("-m") and len(a) > 2 and not a.startswith("--"):
            out = a[2:]
    return out


def ci_jobs(text: str) -> dict[str, list[str]]:
    """jobs 아래 잡마다 줄 목록(들여쓰기 2칸 = 잡 이름). yaml 의존 없이 줄 단위로."""
    jobs: dict[str, list[str]] = {}
    in_jobs, cur = False, None
    for ln in text.splitlines():
        if re.match(r"^jobs:\s*$", ln):
            in_jobs = True
            continue
        if in_jobs and re.match(r"^\S", ln):
            in_jobs = False
        if not in_jobs:
            continue
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", ln)
        if m:
            cur = m.group(1)
            jobs[cur] = []
        elif cur is not None:
            jobs[cur].append(ln)
    return jobs


def pytest_runs(text: str) -> dict[str, list[list[str]]]:
    """잡 → `pytest` 를 부르는 run 명령의 인자 목록(pytest 뒤만)."""
    out: dict[str, list[list[str]]] = {}
    for job, lines in ci_jobs(text).items():
        for ln in lines:
            m = re.match(r"^\s+(?:-\s+)?run:\s*(.+?)\s*$", ln)
            if not m:
                continue
            toks = shlex.split(m.group(1))
            if "pytest" in toks:
                out.setdefault(job, []).append(toks[toks.index("pytest") + 1 :])
    return out


def ci_problems(ci_text: str) -> list[str]:
    """② CI 에 기본·전체 pytest 명령이 다 있고 PR 마다 도는가."""
    probs = []
    if not re.search(r"(?m)^on:\s*$[\s\S]*?^\s+pull_request:", ci_text):
        probs.append("on 에 pull_request 가 없다")
    runs = pytest_runs(ci_text)
    default = [j for j, rs in runs.items() for r in rs if last_m(r) is None]
    full = [j for j, rs in runs.items() for r in rs if last_m(r) == FULL_M]
    if not default:
        probs.append("기본 pytest 명령(-m 없음 = addopts)이 CI 에 없다")
    if not full:
        probs.append(f'전체 pytest 명령(-m "{FULL_M}")이 CI 에 없다')
    if default and full and set(default) & set(full):
        probs.append(
            f"기본·전체가 같은 잡에 있다(잡 timeout 이 섞임): {sorted(set(default) & set(full))}"
        )
    jobs = ci_jobs(ci_text)
    for j in set(default) | set(full):
        if any(re.match(r"^    if:", ln) for ln in jobs[j]):
            probs.append(f"잡 {j} 에 if: 가 있다 — PR 마다 돈다는 보장이 없다")
    for j, rs in runs.items():
        for r in rs:
            if "--disable-socket" not in r:
                probs.append(f"잡 {j} 의 pytest 에 --disable-socket 이 없다")
    return probs


def addopts_problems(conf: dict) -> list[str]:
    """① addopts 의 -m 이 gpu·network·slow 를 뺀다."""
    m = last_m(shlex.split(conf.get("addopts", "")))
    if m is None:
        return ["addopts 에 -m 이 없다"]
    need = {"not gpu", "not network", "not slow"}
    parts = {p.strip() for p in m.split(" and ")}
    return (
        []
        if need <= parts and " or " not in m
        else [f"addopts -m {m!r} 가 {sorted(need)} 를 다 빼지 않는다"]
    )


# ── ③ 사본 프로젝트에서 두 명령의 실제 뜻 ─────────────────────────────────────
MINI_TESTS = """import pytest
def test_plain(): pass
@pytest.mark.slow
def test_slow(): pass
@pytest.mark.gpu
def test_gpu(): pass
@pytest.mark.network
def test_net(): pass
@pytest.mark.gpu
@pytest.mark.slow
def test_gpu_slow(): pass
@pytest.mark.network
@pytest.mark.slow
def test_net_slow(): pass
"""


def selected(tmp: Path, conf: dict, args: list[str]) -> set[str]:
    d = tmp / f"mini{len(list(tmp.iterdir()))}"
    d.mkdir()
    (d / "pytest.ini").write_text(
        f"[pytest]\naddopts = {conf['addopts']}\nmarkers =\n"
        + "".join(f"    {m}\n" for m in conf["markers"]),
        encoding="utf-8",
    )
    (d / "test_mini.py").write_text(MINI_TESTS, encoding="utf-8")
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--collect-only",
            "--rootdir",
            str(d),
            "-c",
            str(d / "pytest.ini"),
            *args,
            str(d / "test_mini.py"),
        ],
        cwd=d,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode in (0, 5), r.stdout[-1500:] + r.stderr[-1500:]
    return {ln.split("::")[1] for ln in r.stdout.splitlines() if "::" in ln}


def semantics_problems(tmp: Path, conf: dict, ci_text: str) -> list[str]:
    runs = pytest_runs(ci_text)
    probs = []
    want = {"default": {"test_plain"}, "full": {"test_plain", "test_slow"}}
    for kind, pick in (
        ("default", lambda r: last_m(r) is None),
        ("full", lambda r: last_m(r) is not None),
    ):
        for job, rs in runs.items():
            for r in rs:
                if not pick(r):
                    continue
                args = [a for a in r if a not in ("-q",)]
                got = selected(tmp, conf, args)
                if got != want[kind]:
                    probs.append(
                        f"잡 {job} ({kind}) 이 고르는 시험 {sorted(got)} ≠ 기대 {sorted(want[kind])}"
                    )
    return probs


# ── ④ 저장소 실제 수집 ────────────────────────────────────────────────────────
def collect(*args: str) -> set[str]:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--collect-only", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    return {ln for ln in r.stdout.splitlines() if "::" in ln}


# ── 양성 ──────────────────────────────────────────────────────────────────────
def test_addopts_default_excludes_gpu_network_slow():
    assert addopts_problems(pytest_conf(PYPROJECT.read_text(encoding="utf-8"))) == []


def test_ci_runs_default_and_full_on_every_pr():
    assert ci_problems(CI.read_text(encoding="utf-8")) == []


def test_commands_select_what_they_say(tmp_path):
    conf = pytest_conf(PYPROJECT.read_text(encoding="utf-8"))
    assert semantics_problems(tmp_path, conf, CI.read_text(encoding="utf-8")) == []


def test_full_is_default_union_slow():
    full = collect("-m", FULL_M)
    default = collect()
    slow = collect("-m", f"slow and {FULL_M}")
    print(f"전체 {len(full)} = 기본 {len(default)} + slow {len(slow)}")  # noqa: T201
    assert default and slow, "기본 또는 slow 수집이 0 — 나누기가 한쪽을 비움"
    assert not (default & slow), f"기본·slow 겹침 {len(default & slow)}"
    assert default | slow == full, (
        f"빠진 시험 {sorted(full - default - slow)[:5]} · 남는 시험 {sorted((default | slow) - full)[:5]}"
    )


# ── 음성 대조(같은 검사 함수에 깨뜨린 사본) ───────────────────────────────────
def _drop_job(text: str, job: str) -> str:
    out, skip = [], False
    for ln in text.splitlines(keepends=True):
        if re.match(rf"^  {re.escape(job)}:\s*$", ln):
            skip = True
            continue
        if skip and re.match(r"^  \S", ln):
            skip = False
        if not skip:
            out.append(ln)
    s = "".join(out)
    assert s != text, f"잡 {job} 을 찾지 못함 — 대조를 다시 지을 것"
    return s


def test_negative_ci_without_full_job_is_caught():
    probs = ci_problems(_drop_job(CI.read_text(encoding="utf-8"), "pytest-full"))
    print(probs)  # noqa: T201
    assert any("전체 pytest 명령" in p for p in probs), probs


def test_negative_ci_job_with_if_is_caught():
    t = CI.read_text(encoding="utf-8")
    t2 = t.replace(
        "  pytest-full:\n", "  pytest-full:\n    if: github.event_name == 'workflow_dispatch'\n", 1
    )
    assert t2 != t
    probs = ci_problems(t2)
    assert any("if:" in p for p in probs), probs


def test_negative_addopts_without_not_slow_is_caught(tmp_path):
    conf = pytest_conf(PYPROJECT.read_text(encoding="utf-8"))
    bad = {**conf, "addopts": conf["addopts"].replace(" and not slow", "")}
    assert bad["addopts"] != conf["addopts"]
    assert addopts_problems(bad), "addopts 에서 not slow 를 뺐는데 잡지 못함"
    probs = semantics_problems(tmp_path, bad, CI.read_text(encoding="utf-8"))
    print(probs)  # noqa: T201
    assert any("(default)" in p and "test_slow" in p for p in probs), probs


def test_negative_full_slow_or_not_slow_pulls_gpu(tmp_path):
    conf = pytest_conf(PYPROJECT.read_text(encoding="utf-8"))
    t = CI.read_text(encoding="utf-8")
    t2 = t.replace(f'-m "{FULL_M}"', '-m "slow or not slow"', 1)
    assert t2 != t
    probs = semantics_problems(tmp_path, conf, t2) + ci_problems(t2)
    print(probs)  # noqa: T201
    assert any("test_gpu" in p for p in probs), probs


@pytest.mark.parametrize(
    "args, want", [((), "addopts"), (("-m", "a", "-m", "b"), "b"), (("-mx",), "x")]
)
def test_last_m_reader(args, want):
    got = last_m(list(args))
    assert got == (None if want == "addopts" else want)
