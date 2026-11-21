# SPDX-License-Identifier: Apache-2.0
"""CPU 전 경로 구동기(시험 전용) — train-hf 인터프리터로 `python cpu_cli_driver.py train --params … --out … --run-dir …`.

GPU 없이 cli 의 학습 명령 전 경로(시작 전 검사 → 순서 조립 → 학습 → 산출 쓰기 → 종료 검사 → manifest)를 돌리려고, 엔진 두 자리만 바꾼다:
  ① hf.gpu_status → 「GPU 1장 있음」(시작 전 검사 env.gpu 통과용)
  ② hf.train → fsdp.train_sharded(num_gpus = 1, device = "cpu") — 분할 학습 경로의 CPU gloo 판(이미 시험이 쓰는 길, 작은 가짜 모델).
     env PMODEL_CPT_TEST_ENGINE_PATH = single 이면 한 장 경로 hf.train(device = "cpu"), fsdp_n 이면 파라미터 num_gpus 그대로 CPU 순위 여럿(판 3 C2)
학습률 일정·데이터 순서·기록·검사는 제품 코드 그대로다. 제품 코드에는 이 바꿔치기 손잡이가 없다(시험이 import 해서 바꿈).
src 위치는 PYTHONPATH 로 정한다(옛 판 코드 사본으로도 같은 구동기를 돌려 판 2 호환을 대조).
"""

from __future__ import annotations

import os
import sys


def main() -> int:
    from pmodel_cpt import cli  # noqa: PLC0415
    from pmodel_cpt.engines import fsdp, hf  # noqa: PLC0415

    single = hf.train
    path = os.environ.get("PMODEL_CPT_TEST_ENGINE_PATH", "fsdp")

    def cpu_train(**kw):  # noqa: ANN003, ANN202
        n = kw.pop("num_gpus", None) or 1
        if (
            path == "single"
        ):  # 한 장 경로(hf.train 단일 프로세스)를 CPU 로 — 판 3 C2 에서 더함(옛 판 코드에는 device 칸이 없음)
            return single(num_gpus=1, device="cpu", **kw)
        return fsdp.train_sharded(num_gpus=n if path == "fsdp_n" else 1, device="cpu", **kw)

    n_dev = 8 if path == "fsdp_n" else 1
    hf.gpu_status = lambda: (True, n_dev, "CPU 대역(시험 구동기)")
    hf.train = cpu_train
    probe = getattr(hf, "prefix_probe", None)  # 출발 점검 ⑧ 추론(판 3 C4 — 옛 판 코드에는 없음)
    if probe is not None:
        hf.prefix_probe = lambda **kw: probe(**{**kw, "device": "cpu"})
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
