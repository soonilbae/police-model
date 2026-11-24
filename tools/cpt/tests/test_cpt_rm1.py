# SPDX-License-Identifier: Apache-2.0
"""회차 R-M1 자기 시험(docs/tools/cpt.md §14.7 — D2-0685 · 이전 설계 docs/design/server-migration.md §5.3) — 구현자의 최소 시험.

장비 선언 `gpus`·`gpu_memory_gb` 는 cache_ignore: 두 값만 바꾼 run 의 정체(params_for_identity·resolved_config·derivation_key)·
이어 학습 대조 열쇠(params_digest)·spine 실행 열쇠 성분(key_params)이 같다. 음성 대조: `num_gpus`(분할 경로)는 열쇠를 가른다.
두 값은 사전 검사에는 그대로 쓰인다(장 수 상한 · 메모리 임계) — 측정값(memory_estimate_gb)은 두 값에 기대지 않는다.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import cpt_fx as FX  # noqa: E402
from pmodel_core import recipe as RP  # noqa: E402
from pmodel_core import spec  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt import series as SR  # noqa: E402
from pmodel_cpt._vendor import manifest as VM  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402
from test_cpt import LINE, _real_params, _world  # noqa: E402

DEVICE = ("gpus", "gpu_memory_gb")


def _keys(p: TrainParams) -> dict:
    """정체·대조 열쇠 묶음 — 명령·역할마다 resolved_config 와 derivation_key, 이어 학습 대조 열쇠."""
    out: dict = {
        "ident": checks.params_for_identity(p),
        "digest": SR.resume_digest(checks.params_for_identity(p)),
    }
    for cmd, roles in checks.COMMAND_ROLES.items():
        for r in roles:
            out[f"{cmd}/{r}/body"] = checks.resolved_body(p, r, cmd)
            out[f"{cmd}/{r}/key"] = checks.derivation_key(
                p, r, line=LINE, engine_versions={}, command=cmd
            )
    return out


def test_device_values_outside_identity_and_run_key(tmp_path):
    base = _real_params(tmp_path)
    assert base["gpus"] == 1 and base["gpu_memory_gb"] == 80
    a = TrainParams.model_validate(base)
    b = TrainParams.model_validate({**base, "gpus": 8, "gpu_memory_gb": 141})
    assert _keys(a) == _keys(b)  # 먼저 — 음성 대조(코드 목록에서 빼면) 가 여기서 걸림
    assert set(DEVICE) <= set(checks.CACHE_IGNORE)
    assert not set(DEVICE) & set(checks.params_for_identity(b))
    assert set(DEVICE) <= set(checks.resolved_body(b, "final")["params_hash_excludes"])
    # spine 실행 열쇠 성분(plan_stage 가 쓰는 key_params — 선언 cache_ignore 로 뺌)
    decl = spec.load_tool(REPO / "tools" / "cpt" / "tool.toml")
    ka, kb = (
        RP.key_params(base, decl),
        RP.key_params({**base, "gpus": 8, "gpu_memory_gb": 141}, decl),
    )
    assert ka == kb and not set(DEVICE) & set(ka)
    # 음성 대조: num_gpus 는 분할 경로·축약 순서를 바꿔 정체 안 — 같은 장비 선언에서 장 수만 바꾸면 열쇠가 갈림
    c = TrainParams.model_validate({**base, "gpus": 8, "gpu_memory_gb": 141, "num_gpus": 2})
    kc = _keys(c)
    assert kc["ident"] != _keys(b)["ident"] and kc["digest"] != _keys(b)["digest"]
    assert kc["train/final/key"] != _keys(b)["train/final/key"]
    assert RP.key_params({**base, "gpus": 8, "gpu_memory_gb": 141, "num_gpus": 2}, decl) != kb


def test_device_values_still_gate_precheck(tmp_path):
    """열쇠 밖이어도 사전 검사는 그대로 — 장 수 상한(num_gpus ≤ gpus)·메모리 임계는 이 값으로 판정, 측정값(추정)은 두 값과 무관."""
    base = _real_params(tmp_path)
    with pytest.raises(ValueError, match="장비 선언"):
        TrainParams.model_validate({**base, "gpus": 1, "num_gpus": 2})
    out = tmp_path / "w"
    b, _ = _world(out)
    big = FX.make_fake_checkpoint(out, line=LINE, name="big-init", params=3_000_000_000)

    def run(**dev):
        raw = FX.cpt_bundle(out, b, big)["params"]
        plan = checks.precheck({**raw, **dev}, out)
        return plan, [f for f in plan.failures if f.error == "gpu_memory_insufficient"]

    (pa, ma), (pb, mb) = run(gpus=1, gpu_memory_gb=80), run(gpus=8, gpu_memory_gb=141)
    assert not ma and not mb
    assert (
        pa.memory_estimate_gb == pb.memory_estimate_gb is not None
    )  # 측정값(추정)은 장비 선언에 기대지 않음
    _, small = run(gpu_memory_gb=1)  # 값이 실제로 판정에 쓰임 — 위 같음이 값을 무시해서가 아님
    assert len(small) == 1 and "gpu_memory_gb 1 의 90%" in small[0].message


@pytest.mark.slow
def test_cpu_train_device_values_same_output(tmp_path):
    """CPU 종단(train-hf): 같은 입력을 장비 선언만 바꿔(gpus 1→8 · gpu_memory_gb 80→141) 두 번 학습 → 산출 폴더 이름(content_id 앞)·학습 파일 바이트가 같다."""
    import test_cpt_c1 as C1  # noqa: PLC0415

    if not C1.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    got = []
    for tag, dev in (("a", {}), ("b", {"gpus": 8, "gpu_memory_gb": 141})):
        w = tmp_path / tag
        out, init, b = C1.legacy_world(w)
        bundle = FX.cpt_bundle(out, b, init, budget_tokens=16 * 4 * 12, seq_len=16, micro_batch=4)
        bundle["params"].update(dev)
        r = C1.run_cli(bundle, out, w / "runs" / "x")
        assert r.returncode == 0, r.stderr[-4000:]
        st = C1._read(w / "runs" / "x", "status.json")
        one = {f"{role}/dir": Path(st[role]).name for role in ("final", "trace")}
        # 단독 재검사(dev 명령 postcheck)는 본문에 없는 필수 장비 선언을 run_context 의 params_ignored 로 되살림 — 이 run 의 값 그대로
        for role in ("final", "trace"):
            art = out / st[role]
            body = VM.read_resolved_config(art / VM.RESOLVED_CONFIG_NAME)["body"]
            assert not {"gpus", "gpu_memory_gb"} & set(body["params"])
            raw = checks.params_of_artifact(art, body)
            assert (raw["gpus"], raw["gpu_memory_gb"]) == ((8, 141) if dev else (1, 80))
            pc = subprocess.run(  # 단독 재검사는 torch 가 있는 train-hf 에서(cli dev 명령)
                [str(C1.KF.TRAIN_PY), "-P", "-m", "pmodel_cpt", "postcheck", str(art)],
                env={
                    **os.environ,
                    "PYTHONPATH": str(HERE.parent / "src"),
                    "CUDA_VISIBLE_DEVICES": "",
                },
                capture_output=True,
                text=True,
                check=False,
            )
            assert pc.returncode == 0, (role, pc.stdout[-3000:], pc.stderr[-2000:])
        one |= {
            f"{role}/{rel}": (out / st[role] / rel).read_bytes() for role, rel in C1.LEGACY_FILES
        }
        got.append(one)
    assert got[0] == got[1], [k for k in got[0] if got[0][k] != got[1].get(k)]
