# SPDX-License-Identifier: Apache-2.0
"""문답 **대조 표** context 플러그인 등록(판 3.5 — D2-0492 ② (나)) — 이름 `qg.align`.

다르게쓰기 `rp.align`(묶음 2.14) 과 같은 자리(`aligned_pairs`·`pair_count`)를 판정·망침 칸에 준다. 등록을 요청 쪽 등록 모듈(`plugins_request`)과 가른 것은
그 모듈의 import 닫힘 지문(생성 칸 요청의 열쇠 재료)이 판정 쪽 변경으로 흔들리지 않게 하려는 것(GE68 — 다르게쓰기 `plugins_judge` 와 같은 이유).
"""

from __future__ import annotations

from . import qgalign
from .pluginreg import REGISTRY as R

R.register("context", "qg.align", version=1)(qgalign.align_context)
