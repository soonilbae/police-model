# SPDX-License-Identifier: Apache-2.0
"""공용 엔진 tr-6 자기 시험(D2-0621 ①② — docs/tools/cpt.md §15.29) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

① checkpoint.lora_merged 의 병합 가중치 다시 셈이 **대상 층 전부**(tr-5 까지 표본 층 셋): 대상 14 층을 하나씩 오염시키면 모두 그 층 이름으로 잡힘
   (옛 표본 셋 밖 11 층 포함) · 여러 층 오염은 앞 다섯 줄 + 「그 밖」 한 줄 · 층이 빠진 병합본도 잡힘.
② 분할 재개 상태(FSDP2 · gloo 1 순위 · DCP)를 같은 학습에서 두 뿌리에 저장하면 상태 디렉터리 전 파일 바이트 같음 · `.metadata` 에 경로 조각·storage_meta 없음 ·
   불러온 가중치·옵티마이저 상태 같음. 음성 대조로 torch 기본 쓰개가 `.metadata` 를 실행마다 다르게(경로 포함) 쓰는 것을 함께 보임.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))

import ckpt_fx as KF  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402

needs_hf = C3.needs_hf
SRC = HERE.parent / "src" / "pmodel_cpt"


def _hf(*args: str, cwd: Path) -> dict:
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", str(HERE / "tr6_probe.py"), *args],
        env={
            **os.environ,
            "PYTHONPATH": str(HERE.parent / "src"),
            "CUDA_VISIBLE_DEVICES": "",
            "OMP_NUM_THREADS": "2",
        },
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )
    assert r.returncode == 0, r.stderr[-4000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_shared_engine_copy_tr6():
    v = json.loads((SRC / "_vendor" / "pmodel_train" / "VENDORED.json").read_text(encoding="utf-8"))
    assert (
        v["version"] == "tr-10"
    )  # tr-10(C-delta — lora.delta_weight, cpt.md §15.48) · tr-9(SFT-impl-A — 융합 손실 구조 목록 gemma4_unified_text, cpt.md §15.42) · tr-8(PT5-impl — 점검 ⑤b 두 겹) · tr-7(감사 TT4) — tr-6 위에 병합본 대상 밖 텐서 검사
    canon = HERE.parents[2] / "packages" / "pmodel-train" / "src" / "pmodel_train"
    for f in ("lora.py", "state.py"):  # 사본 = 머리 두 줄(출처·sha256) + 정본 바이트
        head, body = (
            (SRC / "_vendor" / "pmodel_train" / f).read_text(encoding="utf-8").split("\n", 2)[:2],
            (SRC / "_vendor" / "pmodel_train" / f).read_text(encoding="utf-8").split("\n", 2)[2],
        )
        assert head[0].startswith("# vendored from:") and body == (canon / f).read_text(
            encoding="utf-8"
        ), f


@needs_hf
def test_lora_merged_counts_every_target_layer(tmp_path):
    res = _hf("merged", str(tmp_path), cwd=tmp_path)
    assert res["targets"] == 14 and res["clean"] == [], res["clean"]
    one = res["one"]
    assert all(v["n"] == 1 and v["named"] for v in one.values()), one
    assert sum(not v["in_old_sample"] for v in one.values()) == 11  # 옛 표본 셋이 놓치던 층도 잡힘
    k = res["report_max"]
    assert (
        len(res["many"]) == k + 1 and "그 밖 2 층도 다름(대상 층 14 가운데 7 층)" in res["many"][-1]
    ), res["many"]
    assert len(res["missing"]) == 1 and "대상 층 1 개가 없음" in res["missing"][0], res["missing"]


@needs_hf
def test_sharded_state_bytes_repeat_and_load(tmp_path):
    res = _hf("dcp", str(tmp_path), cwd=tmp_path)
    assert ".metadata" in res["files"] and res["same"] and res["diff"] == [], res
    assert not res["path_in_meta"] and res["storage_meta"] == "None", res
    assert res["load_model_equal"] and res["load_optim_equal"], res
    # 음성 대조 — 기본 쓰개는 같은 상태라도 .metadata 가 다르고 경로 조각을 담음(이 시험이 그 차이를 잴 수 있음)
    assert not res["neg_meta_same"] and res["neg_path_in_meta"], res
