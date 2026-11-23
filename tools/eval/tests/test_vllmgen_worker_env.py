# SPDX-License-Identifier: Apache-2.0
"""eval 생성 채점 vLLM 작업 프로세스 환경(worker_env — respgen engines/vllm.py 와 같은 규칙) — 2026-11-23 첫 GPU 실행 사고(respgen_law·a0_gen_tune 둘 다 엔진 기동 실패).

사고: 작업 프로세스는 envs/infer-vllm/bin/python 으로 뜨지만 PATH 에 그 bin 이 없어(가상환경을 「켜지」 않은 상태)
vLLM 기동 예열의 FlashInfer 표본기 JIT 빌드가 `FileNotFoundError: 'ninja'` 로 죽었다.
고침: ① PATH 맨 앞에 인터프리터 bin(켜기와 같은 효과) ② VLLM_USE_FLASHINFER_SAMPLER=0 — 탐욕 요청에는 원래 안 쓰는 표본기라
결과는 같고 실행 중 빌드 자체를 없앰. GPU 를 쓰지 않는다(실제 환경 인터프리터 확인은 없으면 건너뜀).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from pmodel_eval.engines import vllmgen as V

INFER_PY = Path(
    os.environ.get("PMODEL_INFER_VLLM_PY", "/DATA/police-model/envs/infer-vllm/bin/python")
)
FAKE_PY = "/opt/envs/infer/bin/python"


def test_path_gets_interpreter_bin_first() -> None:
    env = V.worker_env({"PATH": "/usr/bin:/opt/envs/infer/bin:/bin", "HOME": "/h"}, FAKE_PY)
    assert env["PATH"].split(os.pathsep) == [
        "/opt/envs/infer/bin",
        "/usr/bin",
        "/bin",
    ]  # 앞에 하나, 중복 없음


def test_path_missing_falls_back_to_defpath() -> None:
    env = V.worker_env({}, FAKE_PY)
    parts = env["PATH"].split(os.pathsep)
    assert parts[0] == "/opt/envs/infer/bin"
    assert parts[1:] == [d for d in os.defpath.split(os.pathsep) if d]  # unshare·sh 를 찾을 자리


def test_venv_symlink_not_resolved(tmp_path: Path) -> None:
    """가상환경 python 은 기반 파이썬으로의 심볼릭 링크 — 풀면 가상환경 bin(ninja 가 있는 곳)이 아님."""
    base = tmp_path / "base" / "bin"
    venv = tmp_path / "venv" / "bin"
    base.mkdir(parents=True)
    venv.mkdir(parents=True)
    (base / "python3").write_text("", encoding="utf-8")
    (venv / "python").symlink_to(base / "python3")
    env = V.worker_env({"PATH": "/usr/bin"}, str(venv / "python"))
    assert env["PATH"].split(os.pathsep)[0] == str(venv)


def test_engine_and_offline_settings_and_key_filter() -> None:
    env = V.worker_env(
        {"PATH": "/usr/bin", "PMODEL_KEY_QWEN": "secret", "VLLM_USE_FLASHINFER_SAMPLER": "1"},
        FAKE_PY,
    )
    assert env["VLLM_USE_FLASHINFER_SAMPLER"] == "0"  # 바깥 값이 있어도 도구 설정이 이김
    assert all(env[k] == v for k, v in V.OFFLINE_ENV.items())
    assert "PMODEL_KEY_QWEN" not in env  # 키·토큰 변수는 엔진에 새지 않음
    assert env["PYTHONPATH"].split(os.pathsep)[0] == str(Path(V.__file__).resolve().parents[2])


PROBE = (
    "import json, shutil\n"
    "from vllm import envs as e\n"
    "print('@@' + json.dumps({'ninja': shutil.which('ninja'), 'fi_sampler': bool(e.VLLM_USE_FLASHINFER_SAMPLER)}))\n"
)


def _probe(env: dict[str, str]) -> dict:
    r = subprocess.run(
        [str(INFER_PY), "-I", "-c", PROBE],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    lines = [x for x in r.stdout.splitlines() if x.startswith("@@")]
    assert lines, r.stderr[-2000:]
    return json.loads(lines[0][2:])


@pytest.mark.skipif(not INFER_PY.exists(), reason="실행 환경 envs/infer-vllm 없음")
def test_infer_env_finds_ninja_and_sampler_off() -> None:
    """실제 엔진 인터프리터로: 고친 환경이면 ninja 를 찾고 FlashInfer 표본기가 꺼짐. 고치기 전 꼴(PATH 그대로)은 사고 재현."""
    outer = {**os.environ, "CUDA_VISIBLE_DEVICES": ""}
    outer["PATH"] = os.pathsep.join(
        d for d in outer.get("PATH", os.defpath).split(os.pathsep) if d != str(INFER_PY.parent)
    )
    got = _probe(V.worker_env(outer, str(INFER_PY)))
    assert got == {"ninja": str(INFER_PY.parent / "ninja"), "fi_sampler": False}
    before = {k: v for k, v in outer.items() if k in V.KEEP_ENV} | V.OFFLINE_ENV
    old = _probe(before)
    if (INFER_PY.parent / "ninja").exists():
        assert old["ninja"] is None or not old["ninja"].startswith(str(INFER_PY.parent))
    assert old["fi_sampler"] is True  # vLLM 기본값 — 끄지 않으면 예열에서 JIT 빌드를 부름


RESPGEN = (
    Path(__file__).resolve().parents[2]
    / "respgen"
    / "src"
    / "pmodel_respgen"
    / "engines"
    / "vllm.py"
)


def _env_block(p: Path) -> str:
    t = p.read_text(encoding="utf-8")
    i = t.index("#: 엔진 실행 설정")
    return t[i : t.index("    return env\n", i)]


@pytest.mark.skipif(not RESPGEN.exists(), reason="respgen 소스 없음")
def test_same_env_rules_as_respgen() -> None:
    """작업 프로세스 환경 규칙(ENGINE_ENV·worker_env)은 respgen 과 글자 같음(도구끼리 import 하지 않아 사본)."""
    assert _env_block(Path(V.__file__)) == _env_block(RESPGEN)
