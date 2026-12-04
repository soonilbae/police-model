# SPDX-License-Identifier: Apache-2.0
"""pmodel_mix — CPT 학습 데이터 조립(`cpt` → binidx)·토큰 셈(`count` → token_census)·지시학습 혼합(`sft` → mixed_training_jsonl). 도구 설명서: docs/tools/mix.md. spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1)."""

TOOL = "mix"
TOOL_VERSION = "0.1.0"
#: 판 16(mix.md §55 — qgen 산출 받기 · 교체 갈래 swap-plan·swap-apply·swap-exposure · 구현 회차 MX-qg). 새 명령 셋(swapmix.SWAP_CONTRACT_VERSION)과
#: qgen 문답을 받은 blend 계열(blendmix.QG_CONTRACT_VERSION)만 이 판을 적고, 나머지 명령은 아래 RULES_V* 그대로([compat] — tests/test_mix_qg.py 골든).
CONTRACT_VERSION = 16
#: 판 15(mix.md §52 — sft-overlay 풀이 몫 규칙 rsn-share-1 · 구현 회차 MX-rsn · §54 allow_ids). sft-overlay 는 rationale_min_share·allow_ids 를 준 run 만
#: 이 판을 적고(ovmix.contract_of), 안 준 run 은 RULES_V13 그대로([compat] 골든 tests/test_mix_rsn.py). 판 16 은 sft-overlay 출력 규칙을 바꾸지 않음.
RULES_V15_CONTRACT_VERSION = 15
#: 판 15 가 출력 규칙을 바꾸지 않은 blend-relevance·판 14 파라미터를 준 blend(§46 — blendmix.contract_of)가 산출 본문·manifest·도구 키에 적는 계약 판.
#: blend-relevance 의 출력 규칙을 바꾸는 판에서 이 값을 그 판으로 올린다(RULES_V13 과 같은 짜임).
RULES_V14_CONTRACT_VERSION = 14
#: 판 14 가 출력 규칙을 바꾸지 않은 sft-overlay(판 13 §44 의 ov-2)가 산출 본문·manifest·도구 키에 적는 계약 판(RULES_V12 와 같은 짜임).
RULES_V13_CONTRACT_VERSION = 13
#: 판 12(mix.md §42 — sft-pick·sft-overlay 를 더함)가 출력 규칙을 바꾸지 않은 명령(sft·sft-instruct-start·blend·rl)이 산출 본문·manifest·도구 키에
#: 적는 계약 판 — 그 명령들의 출력 규칙이 정해진 판 11. 올리면 같은 출력 규칙의 산출 바이트(resolved_config)·content_id 가 바뀌어 [compat] 바이트
#: 골든(tests/test_mix_ovl.py — 승인된 sft 혼합)이 깨짐. 그 명령의 출력 규칙을 바꾸는 판에서 이 값을 그 판으로 올린다(FROZEN_CONTRACT_VERSION 과 같은 짜임).
RULES_V11_CONTRACT_VERSION = 11
#: 판 13(mix.md §44 — sft-overlay 재검 규칙 ov-2)이 출력 규칙을 바꾸지 않은 sft-pick(판 12 §42 에서 생김)이 산출 본문·manifest·도구 키에 적는 계약 판.
#: tool.toml [compat] commands 의 sft-pick 이 기대는 값 — 올리면 판 12 로 먼저 돌려 승인한 pick 산출의 content_id 가 달라져 낡음(§44.2).
#: sft-pick 의 출력 규칙을 바꾸는 판에서 이 값을 그 판으로 올린다(RULES_V11_CONTRACT_VERSION 과 같은 짜임).
RULES_V12_CONTRACT_VERSION = 12
#: 동결 명령(cpt·count)이 산출 본문·manifest·도구 키에 적는 계약 판 — 두 명령의 출력 규칙이 정해진 판 5(mix.md §19.2 「동결」, tool.toml [compat]).
#: 판 7 코드로 다시 돌려도 판 5 와 같은 바이트·content_id 를 냄(올리면 같은 바이트의 산출 content_id 가 전부 바뀜 — prep tool.toml 주석의 교훈).
FROZEN_CONTRACT_VERSION = 5
__version__ = TOOL_VERSION
