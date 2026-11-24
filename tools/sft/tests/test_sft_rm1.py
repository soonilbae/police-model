# SPDX-License-Identifier: Apache-2.0
"""회차 R-M1 자기 시험(docs/tools/sft.md §40 — D2-0685 · 이전 설계 docs/design/server-migration.md §5.3) — 구현자의 최소 시험.

장비 선언 `gpu_memory_gb`(한 장 메모리 — 사전 메모리 검사만)는 cache_ignore: 값만 바꾼 run 의 정체(params_for_identity·resolved_config·
derivation_key)·대조 열쇠(params_digest·pilot_digest)·spine 실행 열쇠 성분(key_params)이 같다. 음성 대조: `num_gpus` 는 열쇠를 가른다.
sft 에는 장 수 선언 `gpus` 파라미터가 없다(장 수는 num_gpus 하나 — sft.md §12 표).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "src"))

from pmodel_core import recipe as RP  # noqa: E402
from pmodel_core import spec  # noqa: E402
from pmodel_sft import checks  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402

LINE = "sha256:" + "ab" * 32


def _raw(**over) -> dict:
    cid = "merkle:sha256:" + "a" * 64
    base = {
        "records": {"ref": "art://mix/x@1", "content_id": cid, "path": "<output>/mix/x/aaaa"},
        "init": {
            "ref": "art://ckpt/y@1",
            "content_id": "merkle:sha256:" + "b" * 64,
            "path": "<output>/ckpt/y/bbbb",
        },
        "lr": 2e-5,
        "epochs": 2,
        "records_per_step": 4,
        "schedule": {"warmup_share": 0.1, "decay": "linear", "floor_share": 0.0},
        "seq_len": 256,
        "seed": 0,
        "gpu_memory_gb": 80,
    }
    base.update(over)
    return base


def _keys(p: SftParams) -> dict:
    out: dict = {
        "ident": checks.params_for_identity(p),
        "digest": checks.params_digest(p),
        "pilot": checks.pilot_digest(p),
    }
    for cmd, roles in checks.COMMAND_ROLES.items():
        for r in roles:
            out[f"{cmd}/{r}/body"] = checks.resolved_body(p, r, cmd)
            out[f"{cmd}/{r}/key"] = checks.derivation_key(
                p, r, line=LINE, engine_versions={}, command=cmd
            )
    return out


def test_gpu_memory_outside_identity_and_run_key():
    assert "gpus" not in SftParams.model_fields  # sft 는 장 수 선언 칸이 없음
    a, b = SftParams.model_validate(_raw()), SftParams.model_validate(_raw(gpu_memory_gb=141.0))
    assert _keys(a) == _keys(b)  # 먼저 — 음성 대조(코드 목록에서 빼면) 가 여기서 걸림
    assert "gpu_memory_gb" in checks.CACHE_IGNORE
    assert "gpu_memory_gb" not in checks.params_for_identity(b)
    assert "gpu_memory_gb" in checks.resolved_body(b, "final")["params_hash_excludes"]
    decl = spec.load_tool(REPO / "tools" / "sft" / "tool.toml")
    ka, kb = RP.key_params(_raw(), decl), RP.key_params(_raw(gpu_memory_gb=141.0), decl)
    assert ka == kb and "gpu_memory_gb" not in ka
    # 음성 대조: num_gpus(분할 경로)는 정체 안 — 장 수만 바꾸면 열쇠가 갈림
    c = SftParams.model_validate(_raw(gpu_memory_gb=141.0, num_gpus=2))
    kc = _keys(c)
    assert kc["ident"] != _keys(b)["ident"] and kc["digest"] != _keys(b)["digest"]
    assert kc["train/final/key"] != _keys(b)["train/final/key"]
    assert RP.key_params(_raw(gpu_memory_gb=141.0, num_gpus=2), decl) != kb


def test_params_of_artifact_restores_ignored(tmp_path):
    """단독 재검사: 본문에 없는 필수 gpu_memory_gb 를 logs/run_context.json 의 params_ignored 로 되살림(본문 이름·cache_ignore 밖 이름은 건드리지 않음)."""
    p = SftParams.model_validate(_raw(gpu_memory_gb=141.0))
    body = checks.resolved_body(p, "final", "train")
    (tmp_path / "logs").mkdir()
    ctx = {"params_ignored": {"gpu_memory_gb": 141.0, "seed": 99, "headroom_share": 0.1}}
    (tmp_path / "logs" / "run_context.json").write_text(json.dumps(ctx), encoding="utf-8")
    raw = checks.params_of_artifact(tmp_path, body)
    assert (
        raw["gpu_memory_gb"] == 141.0 and raw["seed"] == 0
    )  # seed 는 본문 값(cache_ignore 밖 이름은 무시)
    assert SftParams.model_validate(raw) == p
    # 음성 대조: 실행 문맥이 없으면 본문만 — 필수 칸이 없어 모델 검사가 거부
    (tmp_path / "logs" / "run_context.json").unlink()
    with pytest.raises(ValueError):
        SftParams.model_validate(checks.params_of_artifact(tmp_path, body))
