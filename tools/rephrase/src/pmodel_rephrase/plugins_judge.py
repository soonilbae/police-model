# SPDX-License-Identifier: Apache-2.0
"""다르게쓰기 **판정 변형** 플러그인 등록(엔진 설계 §E9.10 (나) GE68) — 판정 방식 비교(`rejudge`)의 갈래만 쓰는 이름.

묶음 `pack.yaml plugins` 에 적지 않으므로 `generate` 의 요청 쪽 플러그인(요청 지문·`unit_key`)에 들지 않는다. 판정 변형 `judge_variants/<이름>/context.yaml` 이 이름으로 가리킨다.
요청 쪽 등록 모듈(`plugins_request`)과 구현 모듈(`rpreq`)을 고치지 않으려고 따로 둔다 — 채택되면(회차 4) 요청 쪽 등록으로 옮기는 것이 묶음 판 올림이다.
"""

from __future__ import annotations

from . import rpalign
from .pluginreg import REGISTRY as R

R.register("context", "rp.align", version=1)(rpalign.align_context)
