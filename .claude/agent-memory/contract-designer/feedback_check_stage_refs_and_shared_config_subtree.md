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

6. **(2026-11-18 trainset 회차 6 배선)** 도구 파라미터 모델이 관문 덩이(`interp_polarity_gate`·`rule_calc`)를 **모든 원천 build 에 필수**로 받으면, 판정 경로를 적는 순간 무관한 원천 run 까지 전부 「설정 변경」 → 실행 순서(판정 경로 먼저, 전체 build 뒤)로 피하고 「그 과제가 없으면 선택으로」를 구현 안건으로. 덩이를 안 읽는 틀(rule_table 시트)엔 아예 주지 않음.
7. 승인 전 `@approved` 선택 입력(시트)이 있는 run 을 다른 원천 run 과 한 단계에 두면 단계 전체가 막힘 → **원천마다 단계**로 나눔. 판정 파일이 `.gitignore`(`reviews/`) 안이면 경로·sha 는 config.local.yaml(eval judgments_path 선례), 공용 config 는 null.
8. 배선 전후 `pmodel status --json` 비교에서 기존 단계의 차이가 `next`(다음 명령 안내)에 새 단계가 붙는 것뿐이면 정상 — `next` 를 빼고 비교. run_key 는 `git archive --format=tar HEAD recipes tools packages` 를 /tmp 에 풀고 output_dir 절대경로 pmodel.toml + 편집 전 config.local 로 plan_stage 전수(약 3분씩).
