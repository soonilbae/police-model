# SPDX-License-Identifier: Apache-2.0
"""pmodel_mix — CPT 학습 데이터 조립(`cpt` → binidx)·토큰 셈(`count` → token_census)·지시학습 혼합(`sft` → mixed_training_jsonl). 도구 설명서: docs/tools/mix.md. spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1)."""

TOOL = "mix"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 11
#: 동결 명령(cpt·count)이 산출 본문·manifest·도구 키에 적는 계약 판 — 두 명령의 출력 규칙이 정해진 판 5(mix.md §19.2 「동결」, tool.toml [compat]).
#: 판 7 코드로 다시 돌려도 판 5 와 같은 바이트·content_id 를 냄(올리면 같은 바이트의 산출 content_id 가 전부 바뀜 — prep tool.toml 주석의 교훈).
FROZEN_CONTRACT_VERSION = 5
__version__ = TOOL_VERSION
