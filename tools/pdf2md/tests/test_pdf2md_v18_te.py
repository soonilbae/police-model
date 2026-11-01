# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415 — 한글 문장, 늦은 import
"""pdf2md 「막힌 곳 고침 회차」(spine.md §5.21 ⑦·⑨, 시험 기준 PD1·PD2) 독립 시험(test-engineer).

PD1: 엔진 모델 잠금 파일은 읽기 전용 가중치 폴더가 아니라 **작업 영역(`<work_dir>/locks/mineru/`)** 에만 생기고, 가중치 폴더의 위치는 `containers/extract-gpu/mineru.env` 그대로(그 파일은 바뀌지 않음).
PD2: `show`·`report` 는 산출물(output/)을 만들거나 바꾸지 않고(`report` 의 결과는 work/ 에만), `[compat]` 선언 덕에 기존 md 산출물은 소스 지문이 달라도 spine 상태가 「끝남(호환)」이다 — 선언을 지우면 호환이 아니다(음성 대조).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path

import pdf2md_te_lib as L
import pytest

ROOT = L.ROOT
TOOL = ROOT / "tools" / "pdf2md"
ENV_FILE = ROOT / "containers" / "extract-gpu" / "mineru.env"
ENGINE_PY = ROOT / "envs" / "extract-gpu" / "bin" / "python"
WEIGHTS = ROOT / "models" / "mineru" / "MinerU-4_models_torch"
WORKER = TOOL / "src" / "pmodel_pdf2md" / "engine" / "worker.py"


def env_file_value(key: str) -> str:
    for ln in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if ln.startswith(f"{key}="):
            return ln.split("=", 1)[1].strip().strip("'\"").replace("${REPO}", str(ROOT))
    raise KeyError(key)


def tree_hash(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


# ═══════════════════ PD1 ═══════════════════
def test_pd1_lock_dir_is_under_work_dir_and_weights_location_is_the_env_file_value(tmp_path):
    sys.path.insert(0, str(TOOL / "src"))
    from pmodel_pdf2md.engine import mineru as MI

    env = MI.base_env(ROOT, tmp_path / "work")
    lock = Path(env["PMODEL_PDF2MD_LOCK_DIR"])
    assert lock == tmp_path / "work" / "locks" / "mineru" and lock.is_dir(), lock
    assert env["MINERU_MODEL_BASE_DIR"] == env_file_value("MINERU_MODEL_BASE_DIR"), (
        "가중치 폴더 위치가 mineru.env 의 값과 다름"
    )
    assert tmp_path.as_posix() not in env["MINERU_MODEL_BASE_DIR"]


def test_pd1_engine_env_file_is_byte_identical_to_the_previous_commit():
    g = subprocess.run(
        ["git", "-C", str(ROOT), "show", "HEAD:containers/extract-gpu/mineru.env"],
        capture_output=True,
    )
    if g.returncode != 0:
        pytest.skip("기준 커밋에 mineru.env 가 없음")
    assert g.stdout == ENV_FILE.read_bytes(), (
        "잠금 자리를 옮기려고 엔진 환경 파일(정체 밖이지만 가중치 위치)을 고침 — 변수로만 옮겨야 함"
    )


@pytest.mark.skipif(
    os.geteuid() == 0,
    reason="실행자가 root(uid 0) — 읽기 전용 폴더에도 써서 읽기 전용 배치를 흉내 낼 수 없음",
)
@pytest.mark.skipif(
    not (ENGINE_PY.is_file() and WEIGHTS.is_dir()),
    reason="엔진 환경·가중치가 이 기계에 없음(envs/extract-gpu, models/mineru)",
)
def test_pd1_read_only_weights_dir_gets_no_lock_file_and_the_lock_lands_in_work(tmp_path):
    base, locks = tmp_path / "weights_ro", tmp_path / "work" / "locks" / "mineru"
    base.mkdir()
    (base / WEIGHTS.name).symlink_to(WEIGHTS)
    base.chmod(0o555)
    if os.access(base, os.W_OK):
        base.chmod(0o755)
        pytest.skip(
            "읽기 전용 폴더에도 쓸 수 있는 실행자(root·unshare 의 root 매핑 등) — 읽기 전용 가중치 배치를 흉내 낼 수 없어 음성 대조가 성립하지 않음"
        )
    probe = tmp_path / "probe.py"
    probe.write_text(
        textwrap.dedent(f"""
            import importlib.util
            spec = importlib.util.spec_from_file_location("w", {str(WORKER)!r})
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            m.relocate_locks()
            from mineru.model.registry import MINERU_4_MODELS_TORCH as R
            print(R.ensure())
        """),
        encoding="utf-8",
    )
    env = {
        "HOME": os.environ["HOME"],
        "PATH": os.environ["PATH"],
        "MINERU_HOME": str(tmp_path / "mh"),
        "MINERU_MODEL_BASE_DIR": str(base),
        "MINERU_MODEL_SOURCE": "local",
        "HF_HUB_OFFLINE": "1",
        "PMODEL_PDF2MD_LOCK_DIR": str(locks),
    }
    try:
        r = subprocess.run(
            [str(ENGINE_PY), "-I", str(probe)], env=env, capture_output=True, text=True, timeout=120
        )
        assert r.returncode == 0, r.stderr[-600:]
        stray = [p.name for p in base.iterdir() if p.name != WEIGHTS.name]
        assert not stray, f"가중치 폴더에 잠금·부산물이 생김: {stray}"
        assert any(p.suffix == ".lock" for p in locks.iterdir()), "잠금 파일이 작업 영역에 안 생김"
        # 음성 대조 — 자리를 안 주면(옛 동작) 읽기 전용 폴더라 실패해야 이 시험이 자리를 재고 있는 것
        env.pop("PMODEL_PDF2MD_LOCK_DIR")
        probe.write_text(
            probe.read_text(encoding="utf-8").replace("m.relocate_locks()\n", ""), encoding="utf-8"
        )
        r2 = subprocess.run(
            [str(ENGINE_PY), "-I", str(probe)], env=env, capture_output=True, text=True, timeout=120
        )
        assert r2.returncode != 0 and "PermissionError" in r2.stderr
    finally:
        base.chmod(0o755)


# ═══════════════════ PD2 ═══════════════════
def test_pd2_compat_is_declared_for_a_contract_version_that_exists():
    t = tomllib.loads((TOOL / "tool.toml").read_text(encoding="utf-8"))
    cf, cv = t["compat"]["compatible_from"], t["tool"]["contract_version"]
    assert isinstance(cf, int) and 1 <= cf <= cv
    assert {"show", "report"} <= set(t["tool"]["dev_commands"]) and not (
        {"show", "report"} & set(t["tool"]["commands"])
    ), "개발 명령은 spine 이 띄우는 commands 가 아님"
    h = subprocess.run(
        [sys.executable, "-m", "pmodel_pdf2md", "--help"],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(TOOL / "src")},
        cwd="/tmp",
    )
    assert h.returncode == 0 and "show" in h.stdout and "report" in h.stdout


REAL_OUT = ROOT / "output"


def _status_runs(root: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", "status", "--stage", "convert_pdf", "--json"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    doc = json.loads(p.stdout)
    return {r["run_id"]: r["reason"] for st in doc["result"]["stages"] for r in st["runs"]}


def _current_components() -> dict[str, object]:
    """지금 소스의 (계약 판·도구 판·소스 digest) — spine 이 run_key 에 넣는 성분과 같은 정의(manifest.tree_digest)."""
    from pmodel_core.manifest import tree_digest

    t = tomllib.loads((ROOT / "tools" / "pdf2md" / "tool.toml").read_text(encoding="utf-8"))["tool"]
    return {
        "contract_version": t["contract_version"],
        "tool_version": t["version"],
        "source_digest": tree_digest([ROOT / "tools" / "pdf2md" / "src"], ROOT),
    }


def _last_done_components(run_id: str) -> dict[str, object] | None:
    """convert_pdf run 의 마지막 완료(rc=0) attempt 가 낸 산출의 (계약 판·도구 판·소스 digest). 없으면 None(「없음」을 값으로 세지 않음).
    승인 산출 manifest 의 contract_version 은 이 구분에 못 씀 — 옛 판·지금 판 산출이 같은 2 이고 갈리는 건 소스 digest·도구 판."""
    d = REAL_OUT / "_runs" / "convert_pdf" / run_id
    for a in sorted(d.glob("attempt_*"), reverse=True):
        if (
            (a / "rc").is_file()
            and (a / "rc").read_text().strip() == "0"
            and (a / "plan.json").is_file()
        ):
            c = json.loads((a / "plan.json").read_text(encoding="utf-8")).get("components") or {}
            return {k: c.get(k) for k in ("contract_version", "tool_version", "source_digest")}
    return None


@pytest.mark.skipif(
    not any(REAL_OUT.glob("pdf2md/*/*/manifest.json")),
    reason="실제 pdf2md 산출물 없음 — <repo>/output/pdf2md (깨끗한 사본·다른 기계)",
)
def test_pd2_existing_md_outputs_are_finished_compatible_and_without_the_declaration_they_are_not(
    tmp_path,
):
    tools = tmp_path / "tools"
    shutil.copytree(
        ROOT / "tools", tools, ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc")
    )
    root = tmp_path / "r"
    shutil.copytree(
        ROOT / "recipes" / "police",
        root / "recipes" / "police",
        ignore=shutil.ignore_patterns("config.local.yaml"),
    )
    shutil.copytree(tools, root / "tools")
    cfg = (
        tomllib.loads((ROOT / "pmodel.toml").read_text(encoding="utf-8"))
        if (ROOT / "pmodel.toml").is_file()
        else {}
    )
    corpus = cfg.get("corpus_dir", "corpus")
    corpus = corpus if os.path.isabs(corpus) else str(ROOT / corpus)
    (root / "pmodel.toml").write_text(
        f'recipe = "police"\ncorpus_dir = "{corpus}"\noutput_dir = "{REAL_OUT}"\nwork_dir = "{tmp_path / "work"}"\n',
        encoding="utf-8",
    )
    before = max(
        (p.stat().st_mtime_ns for p in (REAL_OUT / "_runs").rglob("*") if p.is_file()), default=0
    )
    got = _status_runs(root)
    if not got:
        pytest.skip(
            "이 기계에 convert_pdf 의 실제 실행 기록이 없음 — 단계가 막혀 run 목록이 빔(깨끗한 사본·승인 전)"
        )
    # run 이름을 박지 않음 — 각 run 의 마지막 완료 산출이 지금 소스(계약 판·도구 판·소스 digest)로 만든 것인지로 가른다:
    # 지금 판 산출 = 정확히 "끝남"(호환 아님·낡음 아님), 옛 판 산출 = "끝남(호환 …"
    cur = _current_components()
    vers = {rid: _last_done_components(rid) for rid in got}
    assert None not in vers.values(), f"완료 attempt 가 없는 run: {vers}"
    now = {rid for rid, v in vers.items() if v == cur}
    old = set(got) - now
    bad = {rid: got[rid] for rid in now if got[rid] != "끝남"}
    assert not bad, f"지금 판 산출이 『끝남』이 아님(낡음 등): {bad}"
    bad = {rid: got[rid] for rid in old if not got[rid].startswith("끝남(호환")}
    assert not bad, f"옛 판 산출이 『끝남(호환』이 아님: {bad}"
    after = max(
        (p.stat().st_mtime_ns for p in (REAL_OUT / "_runs").rglob("*") if p.is_file()), default=0
    )
    assert before == after, "status 가 실제 output 의 실행 기록을 건드림"
    if not old:
        pytest.skip(
            f"옛 판 산출 run 이 없음 — 호환 갈래·음성 대조를 이 기계에서 시험할 수 없음({vers})"
        )
    # 음성 대조: 선언을 지운 도구 사본 — 옛 판 산출만 호환으로 안 읽힘(지금 판 산출은 그대로 『끝남』)
    tp = root / "tools" / "pdf2md" / "tool.toml"
    t = tp.read_text(encoding="utf-8")
    start = t.index("[compat]")
    end = t.index("\n[source]", start)
    tp.write_text(t[:start] + t[end + 1 :], encoding="utf-8")
    got2 = _status_runs(root)
    assert set(got2) == set(got), got2
    assert not any(got2[rid].startswith("끝남(호환") for rid in old), (
        f"[compat] 를 지웠는데도 옛 판 산출이 호환으로 읽힘: { {r: got2[r] for r in old} }"
    )
    assert all(got2[rid] == "끝남" for rid in now), (
        f"[compat] 를 지웠더니 지금 판 산출의 상태가 바뀜: { {r: got2[r] for r in now} }"
    )
    after = max(
        (p.stat().st_mtime_ns for p in (REAL_OUT / "_runs").rglob("*") if p.is_file()), default=0
    )
    assert before == after, "status 가 실제 output 의 실행 기록을 건드림"


@pytest.mark.slow
def test_pd2_show_and_report_leave_the_output_tree_byte_identical_and_write_only_under_work(
    tmp_path,
):
    import test_pdf2md_report_te as RT

    repo, src, corpus, p = RT._setup(tmp_path)
    art = RT._run(tmp_path, repo, src, corpus, p, "a")
    out_root = art.parents[2]
    before = tree_hash(out_root)
    env = {**os.environ, "PYTHONPATH": str(repo / "tools/pdf2md/src")}

    def tool(*args: str):
        return subprocess.run(
            [sys.executable, "-m", "pmodel_pdf2md", *args],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
        )

    listing = tool("show", "--artifact", str(art))
    assert listing.returncode == 0, listing.stderr[-500:]
    rep = tool(
        "report",
        "--repo",
        str(repo),
        "--artifacts",
        str(art),
        "--selection",
        RT.SEL_REL,
        "--date",
        "2026-10-31",
    )
    assert rep.returncode == 0, rep.stderr[-600:]
    assert (repo / "work/pdf2md-pilot/2026-10-31/REPORT.md").is_file() and (
        repo / "work/pdf2md-pilot/2026-10-31/report.json"
    ).is_file(), "보고 결과가 work/pdf2md-pilot/<날짜>/ 에 없음"
    assert tree_hash(out_root) == before, "show·report 가 출력 루트의 파일을 만들거나 바꿈"
    # 음성 대조: 같은 해시 도구가 실제로 변화를 잡는지(산출물 옆에 파일 하나를 두면 다름)
    (art / "stray.txt").write_text("x", encoding="utf-8")
    assert tree_hash(out_root) != before
