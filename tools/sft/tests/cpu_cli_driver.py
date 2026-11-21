# SPDX-License-Identifier: Apache-2.0
"""CPU 전 경로 구동기(시험 전용) — train-hf 인터프리터로 `python cpu_cli_driver.py train --params … --out … --run-dir …`.

GPU 없이 cli 의 train 전 경로(시작 전 검사 → 학습 → 산출 쓰기 → 종료 검사 → manifest)를 돌리려고 엔진 두 자리만 바꾼다:
  ① engine.gpu_status → 「장 N 개 있음」(시작 전 검사 env.gpu 통과용 — N = env PMODEL_SFT_TEST_GPUS, 기본 1)
  ② engine.train → spec["device"] = "cpu" 로 바꿔 부름(num_gpus ≥ 2 면 CPU gloo 순위 프로세스 — 분할 학습 경로 그대로).
학습률 일정·데이터 순서·가림·기록·검사는 제품 코드 그대로다. 제품 코드에는 이 바꿔치기 손잡이가 없다(시험이 import 해서 바꿈).
결정 조건 ①(CUBLAS)은 CPU 에서 뜻이 없어 넣지 않는다(__main__ 을 거치지 않음).
"""

from __future__ import annotations

import os
import sys


def main() -> int:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    from pmodel_sft import cli  # noqa: PLC0415
    from pmodel_sft import engine as E  # noqa: PLC0415

    real = E.train
    n = int(os.environ.get("PMODEL_SFT_TEST_GPUS", "1"))

    def cpu_train(spec, *, num_gpus, log=print):  # noqa: ANN001, ANN202
        return real({**spec, "device": "cpu"}, num_gpus=num_gpus, log=log)

    E.gpu_status = lambda: (True, n, "CPU 대역(시험 구동기)")
    E.train = cpu_train
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
