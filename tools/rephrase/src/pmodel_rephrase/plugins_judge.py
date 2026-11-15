# SPDX-License-Identifier: Apache-2.0
"""다르게쓰기 **문장 맞대기** context 플러그인 등록(엔진 설계 §E9.10 (나) GE68 · (마) 회차 4) — 이름 `rp.align`.

판정 방식 비교(회차 3) 때는 판정 변형 `judge_variants/aligned` 만 쓰는 이름이었고, 판 2.14(D2-0486 ① 채택)부터 묶음 `pack.yaml plugins.context` 에 올라
`generate` 의 요청 쪽 플러그인(요청 지문·`unit_key`)에 든다. 등록 모듈은 그대로 두었다 — 요청 쪽 등록 모듈(`plugins_request`)·구현 모듈(`rpreq`)을 고치면
그 플러그인들의 import 닫힘 지문이 바뀌어 생성 칸 요청과 무관한 열쇠 재료가 흔들린다(생성 칸 요청 바이트는 판 2.13 과 같아야 함 — 재생 대조).
"""

from __future__ import annotations

from . import rpalign
from .pluginreg import REGISTRY as R

R.register("context", "rp.align", version=1)(rpalign.align_context)
