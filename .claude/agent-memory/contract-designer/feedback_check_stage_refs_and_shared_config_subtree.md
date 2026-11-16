---
name: feedback-check-stage-refs-and-shared-config-subtree
description: 확인(check) 단계를 앞 산출에 이을 때 — v<N> 고정은 표본 먼저와 부딪히고, 두 명령이 config 한 덩이를 받으면 사람이 적는 칸이 앞 단계를 「설정 변경」으로 만든다; 019 사실 칸 실측
metadata:
  type: feedback
---

2026-11-16 eval 표지 배선(eval.md §20.1)·실제 사건 적용 계약(§20.2~)에서 겪음:

1. **확인 단계의 입력 별칭**: spine 별칭은 `approved`·`gate_passed`·`v<N>` 뿐(범위 승인은 decide 가 못 씀 — decisions.py scope 는 run 고정). `v<N>` 은 **표본 실행도 번호를 받아**(ingest/police-whitepaper-raw v4 가 표본) 표본 먼저 규칙과 부딪힘. gate_passed 는 gates.toml·역할마다 게이트가 필요. → 확인 단계는 `@approved` 로 받고 「앞 산출 승인 = 확인 대상으로」 뜻을 문서에 적고, 하위 사용 배선은 확인 승인 뒤로 미룸.
2. **params_from_config 는 키 덩이 통째**(recipe.py — 파라미터 이름 → config 점 경로 하나). 두 명령이 같은 덩이(`eval.item_forms`)를 받으면, 뒤 명령용 사람 칸(judgments_path)을 적는 순간 앞 단계 run 파라미터가 바뀌어 「낡음: 설정 변경」(도구 content_id 는 역할별 칸만이라 같음). spine `cache_ignore` 는 최상위 이름만 → 구현 안건으로 보고.
3. **배선 전후 확인**: `pmodel status --json` 두 번(각 ~4분, 백그라운드) + HEAD 대조, 단계별 (state, runs) 비교 스크립트. 새 단계만 달라야 함. 주석만 바꾼 config 는 영향 없음.
4. **019 판결 실측**: 형사 사실 프롬프트는 원천 칸 `metadata.src.facts.bsisFacts`(기초사실)가 있음 — 판결 원문을 자르면 「법령의 적용」 구간에 조문이 그대로. 보존 기록의 원문은 prep `aihub-019-clean` 이 `pmodel__prep__reserved_item` 으로 문서째 가림(287/287). 죄명 가름(`set-f1-1` charge)은 괄호 안 쉼표도 가름(22건)·「부착명령」 등 비죄명 섞임 — 고치면 검증기 새 판(학습 보상도 바뀜).
5. 봉인 판정은 입력 폴더의 `access.json`(recipe.py `access.read_tier`) — id_registry·qa_jsonl 은 없음 → 봉인 열기 무관.

**How to apply:** 확인·검수 단계를 레시피에 이을 때, 그리고 019·판결 사실 과제를 설계할 때. 관련 [[feedback-wiring-new-run-pitfalls]] [[feedback-closure-edge-and-wiring-traps]] [[feedback-eval-item-marks-without-sealed]]
