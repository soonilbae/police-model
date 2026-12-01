# SPDX-License-Identifier: Apache-2.0
"""점검 ④ fp32 재셈 시험용 구동기(시험 전용) — cpu_cli_driver 에 「bf16 잰 값을 흔드는」·「누설 사본」 손잡이를 더해 부른다.

CPU 에서는 bf16 축약 순서 차이가 2e-5 수준이라 문턱(2e-3)을 못 넘는다(작은 모형 실측). 그래서 **첫 번째(학습 계산 자료형) 재기만** 결과를
흔들어 「12B bf16 8장 실측 0.0084」 꼴을 흉내 내고, 두 번째(fp32 로 init 을 다시 올려 잼)는 진짜 계산을 그대로 둔다 — 도구가 고르는 판정 흐름(재셈 여부·보고 칸·판정 값)을 본다.
  G_PACK_MODE=
    plain        손잡이 없음(진짜 계산)
    noise        첫 재기를 상대 0.0084(> 2e-3)로 흔듦 · 두 번째는 진짜 → fp32 재셈이 일어나고 판정은 fp32 값
    noise_below  첫 재기를 상대 0.0019(< 2e-3)로 흔듦 → 재셈 없음(문턱 그대로)
    leak         모든 재기에서 위치 번호를 다시 세지 않음(경계 누설 사본) → bf16 에서도 fp32 에서도 문턱 초과
제품 코드에는 이 손잡이가 없다(시험이 import 해서 바꿈 — cpu_cli_driver 와 같은 방식).

    python g_pack_driver.py <명령> --params … --out … --run-dir …
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE.parent / "src"))
    from pmodel_sft._vendor.pmodel_train import lossfn as lf  # noqa: PLC0415

    mode = os.environ.get("G_PACK_MODE", "plain")
    real = lf.pack_selfcheck

    def patched(lm, records, dev, *, autocast, restart_positions=True):  # noqa: ANN001, ANN202
        if mode == "leak":
            return real(lm, records, dev, autocast=autocast, restart_positions=False)
        got = real(lm, records, dev, autocast=autocast, restart_positions=restart_positions)
        if mode in ("noise", "noise_below") and autocast and got.get("rel") is not None:
            rel = 0.0084 if mode == "noise" else 0.0019
            sep = got["separate"]
            return {**got, "packed": sep * (1 + rel), "rel": rel, "ok": rel <= 2e-3}
        return got

    lf.pack_selfcheck = patched
    import cpu_cli_driver  # noqa: PLC0415

    return cpu_cli_driver.main()


if __name__ == "__main__":
    raise SystemExit(main())
