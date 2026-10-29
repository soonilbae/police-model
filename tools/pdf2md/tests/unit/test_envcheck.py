# SPDX-License-Identifier: Apache-2.0
"""envcheck 단위 시험 — 판·라이선스·가중치·오프라인·GPU 점검(계약 §2.4.1 env.*·§6.2·§6.3). 엔진 환경은 가짜 파이썬 스크립트로."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_pdf2md import envcheck as E

REPO = Path(__file__).resolve().parents[4]


def _fake_python(
    tmp: Path, versions: dict, licenses: dict | None = None, cuda: bool = True
) -> Path:
    lic = (
        licenses
        if licenses is not None
        else {
            k: v
            for k, v in {
                d: sorted(E.license_index().get((d, versions.get(d) or ""), [])) for d in E.LICENSED
            }.items()
        }
    )
    out = {
        "python": "3.12.14",
        "versions": versions,
        "licenses": lic,
        "cuda": {"available": cuda, "count": 2},
    }
    p = tmp / "python"
    p.write_text("#!/bin/sh\ncat <<'EOF'\n" + json.dumps(out) + "\nEOF\n", encoding="utf-8")
    p.chmod(0o755)
    return p


# 엔진 lock(containers/extract-gpu/uv.lock)에서 판을 읽는다 — 시험이 특정 판을 흉내 내지 않게(판이 올라도 시험은 그대로).
LOCK = E.lock_versions(REPO)
GOOD = {
    "mineru": LOCK["mineru"],
    "docvortex": LOCK["docvortex"],
    "mineru-vl-utils": LOCK["mineru-vl-utils"],
    "vllm": LOCK["vllm"],
    "torch": LOCK["torch"] + "+cu130",
    "pypdfium2": LOCK["pypdfium2"],
}
OTHER_VERSION = "4.0.11"  # 잠금과 일부러 다른(옛) 설정 판
assert LOCK["mineru"] != OTHER_VERSION


def _params(**kw):
    return SimpleNamespace(
        **{"engine": "mineru", "engine_version": LOCK["mineru"], "tier": "flash", **kw}
    )


@pytest.fixture
def lo_only(tmp_path: Path) -> Path:
    d = tmp_path / "net"
    (d / "lo").mkdir(parents=True)
    return d


def test_good_engine_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lo_only: Path) -> None:
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, GOOD)))
    probs, facts = E.check_engine_env(_params(), REPO, sys_class_net=lo_only)
    assert probs == []
    assert (
        facts["engine_versions"]["torch"] == "2.13.0+cu130" and facts["network_mode"] == "current"
    )
    assert (
        facts["engine_python"] == "<engine-env>/" + tmp_path.name + "/python"
        and len(facts["weights_lock_sha256"]) == 64
    )


def test_version_mismatch_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lo_only: Path
) -> None:
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, GOOD)))
    probs, _ = E.check_engine_env(
        _params(engine_version=OTHER_VERSION), REPO, sys_class_net=lo_only
    )
    assert [(p.item, p.error) for p in probs] == [("env.engine_pins", "engine_version_mismatch")]
    assert LOCK["mineru"] in probs[0].message and OTHER_VERSION in probs[0].message


def test_dependency_pin_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lo_only: Path
) -> None:
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, dict(GOOD, vllm="0.32.0"))))
    probs, _ = E.check_engine_env(_params(), REPO, sys_class_net=lo_only)
    assert any(p.error == "engine_version_mismatch" and "vllm" in p.message for p in probs)


def test_license_change_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lo_only: Path
) -> None:
    lic = {d: sorted(E.license_index()[(d, GOOD[d])]) for d in E.LICENSED}
    lic["mineru"] = ["0" * 64]
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, GOOD, lic)))
    probs, _ = E.check_engine_env(_params(), REPO, sys_class_net=lo_only)
    assert [(p.item, p.error) for p in probs] == [("env.engine_license", "engine_license_unknown")]


def test_missing_engine_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(tmp_path / "nope" / "python"))
    probs, _ = E.check_engine_env(_params(), REPO)
    assert [(p.item, p.error) for p in probs] == [("env.engine_python", "engine_env_missing")]


def test_network_open(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = tmp_path / "net"
    for n in ("lo", "eth0"):
        (d / n).mkdir(parents=True)
    monkeypatch.setattr(E.shutil, "which", lambda name: None)  # unshare 도 없다고
    assert E.network_mode(d) is None
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, GOOD)))
    probs, _ = E.check_engine_env(_params(), REPO, sys_class_net=d)
    assert [(p.item, p.error) for p in probs] == [("env.engine_offline", "engine_network_open")]


def test_gpu_checks_for_standard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lo_only: Path
) -> None:
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, GOOD, cuda=False)))
    monkeypatch.setattr(
        E, "gpu_info", lambda: [{"index": 0, "name": "x", "free_mb": 1000, "total_mb": 81920}]
    )
    probs, facts = E.check_engine_env(
        _params(tier="standard"), REPO, sys_class_net=lo_only, check_weight_files=False
    )
    assert [p.item for p in probs] == ["env.gpu", "env.gpu"]  # 메모리 부족 + CUDA 못 씀(v1 J4)
    assert all(p.error == "gpu_unavailable" for p in probs) and facts["gpus"][0]["free_mb"] == 1000


def test_weights(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "containers/extract-gpu").mkdir(parents=True)
    (repo / "containers/extract-gpu/mineru.env").write_text(
        "MINERU_MODEL_BASE_DIR=${REPO}/models/mineru\n"
    )
    w = repo / "models/mineru/M"
    w.mkdir(parents=True)
    (w / "a.bin").write_bytes(b"abc")
    lock = {
        "repos": [
            {
                "name": "M",
                "files": [
                    {"path": "a.bin", "size": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
                ],
            }
        ]
    }
    (repo / E.WEIGHTS_LOCK).write_text(json.dumps(lock))
    assert [p.message for p in E.check_weights(repo)] == [
        "<repo>/models/mineru/M 에 .mineru_complete 표식 없음(받기가 끝나지 않음)"
    ]
    (w / ".mineru_complete").touch()
    assert E.check_weights(repo) == []
    (w / "a.bin").write_bytes(b"abd")
    assert [p.error for p in E.check_weights(repo)] == ["engine_weights_mismatch"]


def test_fake_engine_and_deps() -> None:
    probs, facts = E.check_engine_env(_params(engine="fake", engine_version=None), REPO)
    assert probs == [] and facts["engine_versions"]["fake"].startswith("fake-1")
    lv = E.lock_versions(REPO)
    assert lv["pypdfium2"] == "5.14.0" and lv["mineru"]
    assert {"MINERU_MODEL_SOURCE", "HF_HUB_OFFLINE"} <= set(E.load_mineru_env(REPO))


def test_paths_outside_repo_not_absolute(tmp_path: Path) -> None:
    assert (
        E._rel(REPO, REPO / "envs/extract-gpu/bin/python") == "<repo>/envs/extract-gpu/bin/python"
    )
    assert E._rel(REPO, Path("/opt/somewhere/env/bin/python")) == "<engine-env>/bin/python"


def test_gpu_each_card(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lo_only: Path) -> None:
    monkeypatch.setenv(E.ENGINE_PY_ENV, str(_fake_python(tmp_path, GOOD, cuda=True)))
    monkeypatch.setattr(
        E,
        "gpu_info",
        lambda: [
            {"index": 0, "name": "x", "free_mb": 80000, "total_mb": 81920},
            {"index": 1, "name": "x", "free_mb": 1000, "total_mb": 81920},
        ],
    )
    probs, _ = E.check_engine_env(
        _params(tier="standard"), REPO, sys_class_net=lo_only, check_weight_files=False
    )
    assert [(p.item, p.error) for p in probs] == [
        ("env.gpu", "gpu_unavailable")
    ] and "GPU1" in probs[0].message


def test_probe_runs_engine_code_only_in_namespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """이름공간을 만들 수 없으면 CUDA 점검(엔진 코드 import)을 하지 않음(감사 PD54)."""
    seen = {}

    def fake_run(argv, **kw):
        seen["argv"] = argv
        raise RuntimeError("stop")

    monkeypatch.setattr(E, "network_mode", lambda *_a, **_k: None)
    monkeypatch.setattr(E.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError):
        E.probe(Path("/x/python"), cuda=True)
    assert "--cuda" not in seen["argv"]
    monkeypatch.setattr(E, "network_mode", lambda *_a, **_k: "unshare")
    with pytest.raises(RuntimeError):
        E.probe(Path("/x/python"), cuda=True)
    assert seen["argv"][:2] == ["unshare", "-rn"] and "--cuda" in seen["argv"]
