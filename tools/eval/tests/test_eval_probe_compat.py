# SPDX-License-Identifier: Apache-2.0
"""망각 문항 명령 probe 의 호환 골든(eval.md §34.5 · 감사 SM1 · D2-0833) — 구현자 최소 자기 시험.

EV-fix(d8237f0 — checks.py results.bundle 기대 줄 수)는 probe 경로가 부르지 않는 함수만 고쳤다. 그런데 eval 소스 지문이 바뀌어
끝난 run 둘(forgetting_probe_gemma base·it)이 「낡음: 코드 판 변경」이 됐다. 그래서 tool.toml 호환 선언 commands 에 probe 를 더하고,
그 조건(산출이 고치기 전 코드와 바이트 같음)을 이 골든으로 보인다.

합성 재료만(probe_support — 실제 기출·벤치 글 없음), 가짜 엔진(PMODEL_EVAL_ENGINE=fake — CPU, GPU 없음).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import probe_support as PS  # noqa: E402

#: 망각 문항 둘(base = 기반 render-1, it = 채팅 틀 선언 render-3)의 (content_id, 내용 지문 + measure eval.probe).
#: EV-fix **전** 코드(a3b4b75^1 = f8032d0 — 끝난 run 둘의 실행 기록 source_digest sha256:736fd294… 와 같은 소스)에서
#: probe_support.probe_chain 으로 잼(이 probe_support 를 기준 트리에 복사). 두 번 재서 같음, probeflow 를 한 글자 바꾼 사본은 다름(음성 대조).
#: 깨지면 tool.toml 호환 선언 commands 에서 probe 를 빼고 forgetting_probe_gemma 가 낡는 것을 조율자에게 보고한다.
GOLD_PROBE = {
    "base": (
        "merkle:sha256:a01fd70c2036c926114f40715962d7f051bf1bd32d685e706b42f711a840f61c",
        "9594ceac1eb1ce03d00de4d5a55b29c666a27e2bfa49d93137eda66f0b6320d0",
    ),
    "it": (
        "merkle:sha256:382b2b56c97852ba73b46644c0020b0cf9012b2d7f2ed9bbefda43ce5041a412",
        "4fc411a60326c41392c7e0f45745e97f15f94e5d0e58664515af9e619b5b1263",
    ),
}


def test_probe_bytes_unchanged_since_before_ev_fix(tmp_path):
    got = {k: tuple(v) for k, v in PS.probe_chain(tmp_path).items()}
    assert got == GOLD_PROBE, json.dumps(got, ensure_ascii=False, indent=1)
