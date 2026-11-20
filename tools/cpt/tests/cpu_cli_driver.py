# SPDX-License-Identifier: Apache-2.0
"""CPU 전 경로 구동기(시험 전용) — train-hf 인터프리터로 `python cpu_cli_driver.py train --params … --out … --run-dir …`.

GPU 없이 cli 의 학습 명령 전 경로(시작 전 검사 → 순서 조립 → 학습 → 산출 쓰기 → 종료 검사 → manifest)를 돌리려고, 엔진 두 자리만 바꾼다:
  ① hf.gpu_status → 「GPU 1장 있음」(시작 전 검사 env.gpu 통과용)
  ② hf.train → fsdp.train_sharded(num_gpus = 1, device = "cpu") — 분할 학습 경로의 CPU gloo 판(이미 시험이 쓰는 길, 작은 가짜 모델)
학습률 일정·데이터 순서·기록·검사는 제품 코드 그대로다. 제품 코드에는 이 바꿔치기 손잡이가 없다(시험이 import 해서 바꿈).
src 위치는 PYTHONPATH 로 정한다(옛 판 코드 사본으로도 같은 구동기를 돌려 판 2 호환을 대조).
"""

from __future__ import annotations

import sys


def main() -> int:
    from pmodel_cpt import cli  # noqa: PLC0415
    from pmodel_cpt.engines import fsdp, hf  # noqa: PLC0415

    def cpu_train(**kw):  # noqa: ANN003, ANN202
        kw.pop("num_gpus", None)
        return fsdp.train_sharded(num_gpus=1, device="cpu", **kw)

    hf.gpu_status = lambda: (True, 1, "CPU 대역(시험 구동기)")
    hf.train = cpu_train
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
