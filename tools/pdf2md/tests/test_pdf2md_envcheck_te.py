# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력, 한글 문장
"""엔진 환경 점검(§2.4.1 env.*, §10 S-version·S-offline) — 묶음 A 의 `envcheck.check_engine_env`·`network_mode` 를 직접 부름.

실엔진 없이: 엔진 파이썬 자리에 판 탐침 꼴 JSON 만 내는 가짜 스크립트, 망 장치 목록은 가짜 `/sys/class/net` 디렉터리.
"""

from __future__ import annotations

import json
import sys

import pdf2md_te_lib as L
import pytest

if str(L.SRC) not in sys.path:
    sys.path.insert(0, str(L.SRC))


def _fake_py(d, mineru=None):
    mineru = mineru or L.lock_mineru()  # 설치 판 = 엔진 lock 판
    d.mkdir(parents=True, exist_ok=True)
    doc = {
        "python": "3.12.0",
        "versions": {
            "mineru": mineru,
            "docvortex": "0",
            "mineru-vl-utils": "0",
            "vllm": "0",
            "torch": "0",
            "pypdfium2": "5.14.0",
        },
        "licenses": {},
    }
    p = d / "python"
    p.write_text(f"#!/bin/sh\necho '{json.dumps(doc)}'\n", encoding="utf-8")
    p.chmod(0o755)
    return p


def _sysnet(d, devs):
    d.mkdir(parents=True, exist_ok=True)
    for x in devs:
        (d / x).mkdir()
    return d


def _params(**over):
    from pmodel_pdf2md.params import ConvertParams

    p = L.base_params(**{"engine": "mineru", "engine_version": L.lock_mineru(), **over})
    p["raw"] = {
        "ref": "art://ingest/x@v1",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/ingest/x/000000000000",
    }
    return ConvertParams.model_validate(p)


def _errors(probs):
    return sorted({p.error for p in probs})


def test_version_mismatch_detected(tmp_path, monkeypatch):
    """S-version: 설치 판 = 잠금 판(4.0.12) ≠ 설정 판 4.0.11 → 「설정 판」 문장의 engine_version_mismatch(두 판이 메시지에).
    설치 판이 잠금과 같아 잠금 대조로는 안 잡히므로 설정 판 대조를 끄면 이 시험이 실패한다(음성 대조 S-version)."""
    from pmodel_pdf2md import envcheck

    lock = L.lock_mineru()
    monkeypatch.setenv(L.ENGINE_PY_ENV, str(_fake_py(tmp_path / "env")))
    probs, facts = envcheck.check_engine_env(
        _params(engine_version="4.0.11"), L.ROOT, sys_class_net=_sysnet(tmp_path / "net", ["lo"])
    )
    hit = [
        p
        for p in probs
        if p.error == "engine_version_mismatch"
        and "설정 판" in p.message
        and "4.0.11" in p.message
        and lock in p.message
    ]
    assert hit, [(p.error, p.message) for p in probs]
    assert facts["engine_versions"]["mineru"] == lock


def test_lock_mismatch_detected(tmp_path, monkeypatch):
    """S-version(잠금): 설치 판 = 설정 판인데 엔진 lock 과 다르면 「엔진 lock」 문장의 engine_version_mismatch — 설정 판 대조와 별개의 검사."""
    from pmodel_pdf2md import envcheck

    monkeypatch.setenv(L.ENGINE_PY_ENV, str(_fake_py(tmp_path / "env", mineru="4.0.11")))
    probs, _ = envcheck.check_engine_env(
        _params(engine_version="4.0.11"), L.ROOT, sys_class_net=_sysnet(tmp_path / "net", ["lo"])
    )
    assert not [p for p in probs if "설정 판" in p.message], [p.message for p in probs]
    hit = [
        p
        for p in probs
        if p.error == "engine_version_mismatch"
        and p.message.startswith("설치된 mineru 4.0.11")
        and f"엔진 lock {L.lock_mineru()}" in p.message
    ]
    assert hit, [(p.error, p.message) for p in probs]


def test_version_match_has_no_mineru_mismatch(tmp_path, monkeypatch):
    """대조(양성): 설치 판 = 설정 판 = 잠금 판이면 mineru 판 불일치가 하나도 없다(다른 꾸러미 lock 불일치는 가짜 탐침이라 있을 수 있음)."""
    from pmodel_pdf2md import envcheck

    monkeypatch.setenv(L.ENGINE_PY_ENV, str(_fake_py(tmp_path / "env")))
    probs, _ = envcheck.check_engine_env(
        _params(), L.ROOT, sys_class_net=_sysnet(tmp_path / "net", ["lo"])
    )
    assert not [
        p
        for p in probs
        if p.error == "engine_version_mismatch"
        and ("설정 판" in p.message or "설치된 mineru " in p.message)
    ], [p.message for p in probs]


def test_network_mode_loopback_only_is_current(tmp_path):
    from pmodel_pdf2md import envcheck

    assert envcheck.network_mode(_sysnet(tmp_path / "net", ["lo"])) == "current"


def test_offline_network_open_when_devices_and_no_unshare(tmp_path, monkeypatch):
    """S-offline: 망 장치(eth0)가 보이고 `unshare` 를 쓸 수 없으면 engine_network_open — 문서가 밖으로 나갈 길을 남기지 않음."""
    from pmodel_pdf2md import envcheck

    empty = tmp_path / "bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))  # unshare·ip 를 찾지 못하게
    monkeypatch.setenv(L.ENGINE_PY_ENV, str(_fake_py(tmp_path / "env")))
    net = _sysnet(tmp_path / "net", ["eth0", "lo"])
    assert envcheck.network_mode(net) is None
    probs, _ = envcheck.check_engine_env(_params(), L.ROOT, sys_class_net=net)
    assert "engine_network_open" in _errors(probs), _errors(probs)


def test_engine_python_missing(tmp_path, monkeypatch):
    from pmodel_pdf2md import envcheck

    monkeypatch.setenv(L.ENGINE_PY_ENV, str(tmp_path / "nope/python"))
    probs, _ = envcheck.check_engine_env(
        _params(), L.ROOT, sys_class_net=_sysnet(tmp_path / "net", ["lo"])
    )
    assert "engine_env_missing" in _errors(probs)


@pytest.mark.parametrize("tier", ["standard"])
def test_standard_without_gpu_or_weights_reports(tmp_path, monkeypatch, tier):
    """standard 등급: 가짜 탐침에는 CUDA 가 없음 → gpu_unavailable(조용히 CPU 로 떨어지지 않게 — v1 J4)."""
    from pmodel_pdf2md import envcheck

    monkeypatch.setenv(L.ENGINE_PY_ENV, str(_fake_py(tmp_path / "env")))
    probs, _ = envcheck.check_engine_env(
        _params(tier=tier),
        L.ROOT,
        sys_class_net=_sysnet(tmp_path / "net", ["lo"]),
        check_weight_files=False,
    )
    assert "gpu_unavailable" in _errors(probs), _errors(probs)
