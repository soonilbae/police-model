# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""pdf2md 「막힌 곳 고침 회차」(spine.md §5.21 ⑦·⑨) 구현자(tool-builder)의 최소 자기 시험.

PD1 — 엔진 모델 잠금 파일이 가중치 폴더가 아니라 작업 영역에 생김(읽기 전용 가중치 배치 흉내).
PD2 — `show`·`report` 개발 명령은 산출물(output/)을 만들지 않음, `[compat]` 선언은 spine 이 읽는 꼴.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "tools" / "pdf2md"
ENGINE_PY = ROOT / "envs" / "extract-gpu" / "bin" / "python"
WEIGHTS = ROOT / "models" / "mineru" / "MinerU-4_models_torch"
WORKER = TOOL / "src" / "pmodel_pdf2md" / "engine" / "worker.py"


def _tree(root: Path) -> dict[str, int]:
    return {str(p.relative_to(root)): p.stat().st_mtime_ns for p in sorted(root.rglob("*"))}


def test_pd1_base_env_puts_locks_in_work_dir(tmp_path):
    sys.path.insert(0, str(TOOL / "src"))
    from pmodel_pdf2md.engine import mineru as MI  # noqa: PLC0415

    env = MI.base_env(ROOT, tmp_path / "work")
    lock_dir = Path(env["PMODEL_PDF2MD_LOCK_DIR"])
    assert lock_dir == tmp_path / "work" / "locks" / "mineru" and lock_dir.is_dir()
    assert "locks" not in env["MINERU_MODEL_BASE_DIR"]  # 가중치 폴더는 그대로(env 파일 불변)


@pytest.mark.skipif(
    not (ENGINE_PY.is_file() and WEIGHTS.is_dir()),
    reason="엔진 환경·가중치가 이 기계에 없음(envs/extract-gpu, models/mineru)",
)
@pytest.mark.parametrize("patched", [False, True])
def test_pd1_no_lock_file_in_read_only_weights_dir(tmp_path, patched):
    """가중치 폴더(읽기 전용, 안은 진짜 가중치로 가는 링크) 위에서 모델 위치 확인(ensure) — 고치기 전엔 PermissionError, 고친 뒤엔 잠금이 작업 영역."""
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
        textwrap.dedent(
            f"""
            import importlib.util, sys
            spec = importlib.util.spec_from_file_location("w", {str(WORKER)!r})
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            if {patched!r}:
                m.relocate_locks()
            from mineru.model.registry import MINERU_4_MODELS_TORCH as R
            print(R.ensure())
            """
        ),
        encoding="utf-8",
    )
    env = {
        "HOME": os.environ["HOME"],
        "PATH": os.environ["PATH"],
        "MINERU_HOME": str(tmp_path / "mineru_home"),
        "MINERU_MODEL_BASE_DIR": str(base),
        "MINERU_MODEL_SOURCE": "local",
        "HF_HUB_OFFLINE": "1",
        **({"PMODEL_PDF2MD_LOCK_DIR": str(locks)} if patched else {}),
    }
    try:
        r = subprocess.run(
            [str(ENGINE_PY), "-I", str(probe)], env=env, capture_output=True, text=True, timeout=120
        )
        if patched:
            assert r.returncode == 0, r.stderr[-800:]
            assert sorted(p.name for p in base.iterdir()) == [
                WEIGHTS.name
            ]  # 가중치 폴더에 .locks 없음
            assert [p.name for p in locks.iterdir()] == ["MinerU-4_models_torch.lock"]
        else:  # 음성 대조 — 같은 조건에서 고치지 않으면 실패해야 이 시험이 잠금 자리를 재는 것
            assert r.returncode != 0 and "PermissionError" in r.stderr
    finally:
        base.chmod(0o755)


def test_pd2_compat_declared_and_dev_commands_listed():
    from pmodel_core.spec import load_tool  # noqa: PLC0415

    d = load_tool(TOOL / "tool.toml")
    assert d.compatible_from == 2 and d.compatible_from <= d.contract_version
    assert {"show", "report"} <= set(d.dev_commands)


def _run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pmodel_pdf2md", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=300,
    )


def _doc_with_body(listing: str) -> str:
    rows = [ln.split("\t") for ln in listing.splitlines()[1:] if "\t" in ln]
    return max(rows, key=lambda c: int(c[3]))[0]


def test_pd2_show_and_report_write_no_artifact(full_run, tmp_path):
    art = Path(full_run["art"])
    out = art.parents[2]
    before = _tree(out)
    r = _run("show", "--artifact", str(art), cwd=tmp_path)
    assert r.returncode == 0 and "문서" in r.stdout
    doc_id = _doc_with_body(r.stdout)
    r = _run("show", "--artifact", str(art), "--doc", doc_id, "--out", str(out), cwd=tmp_path)
    assert r.returncode == 0 and "<!-- page:" in r.stdout, r.stderr[-400:]
    # 그림 자리가 출력 루트 안이면 거부(산출물 옆에 쓰지 않음)
    bad = _run(
        "show",
        "--artifact",
        str(art),
        "--doc",
        doc_id,
        "--out",
        str(out),
        "--png-dir",
        str(out / "png"),
        cwd=tmp_path,
    )
    assert bad.returncode == 2 and not (out / "png").exists()
    rep = _run("report", "--artifacts", str(art), "--out-dir", str(tmp_path / "rep"), cwd=tmp_path)
    assert rep.returncode == 0, rep.stderr[-500:]
    assert (tmp_path / "rep" / "REPORT.md").is_file() and (
        tmp_path / "rep" / "report.json"
    ).is_file()
    assert _tree(out) == before


def test_pd2_show_renders_pages_outside_output(full_run, tmp_path):
    art = Path(full_run["art"])
    out = art.parents[2]
    r = _run("show", "--artifact", str(art), cwd=tmp_path)
    doc_id = _doc_with_body(r.stdout)
    png_dir, before = tmp_path / "png", _tree(out)
    r = _run(
        "show",
        "--artifact",
        str(art),
        "--doc",
        doc_id,
        "--out",
        str(out),
        "--pages",
        "1",
        "--png-dir",
        str(png_dir),
        "--corpus-dir",
        str(full_run["corpus"]),
        cwd=tmp_path,
    )
    assert r.returncode == 0, r.stderr[-500:]
    pngs = sorted(png_dir.glob("*.png"))
    assert len(pngs) == 1 and pngs[0].read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert _tree(out) == before


def test_pd2_show_reads_corpus_dir_from_config_and_hints_when_missing(full_run, tmp_path):
    """원천 루트 = --corpus-dir > PMODEL_CORPUS > pmodel.toml 의 corpus_dir — 못 찾으면 오류에 `--corpus-dir` 와 설정 위치."""
    art = Path(full_run["art"])
    out = art.parents[2]
    listing = _run("show", "--artifact", str(art), cwd=tmp_path).stdout
    doc_id = _doc_with_body(listing)
    cfg = tmp_path / "cfg" / "pmodel.toml"
    cfg.parent.mkdir()
    rel = os.path.relpath(full_run["corpus"], cfg.parent)
    cfg.write_text(f'corpus_dir = "{rel}"\n', encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PMODEL_CORPUS"} | {
        "PMODEL_CONFIG": str(cfg)
    }
    base = [
        sys.executable,
        "-m",
        "pmodel_pdf2md",
        "show",
        "--artifact",
        str(art),
        "--out",
        str(out),
        "--doc",
        doc_id,
        "--pages",
        "1",
    ]
    ok = subprocess.run(
        [*base, "--png-dir", str(tmp_path / "p1")],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stderr[-400:]
    assert len(list((tmp_path / "p1").glob("*.png"))) == 1
    cfg.write_text('corpus_dir = "nowhere"\n', encoding="utf-8")
    bad = subprocess.run(
        [*base, "--png-dir", str(tmp_path / "p2")],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert (
        bad.returncode == 2
        and "--corpus-dir" in bad.stderr
        and "pmodel.toml" in bad.stderr
        and "corpus_dir" in bad.stderr
    )
