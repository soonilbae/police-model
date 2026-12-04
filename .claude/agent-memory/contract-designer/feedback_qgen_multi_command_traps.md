---
name: feedback-qgen-multi-command-traps
description: 생성·검증·응답을 한 도구 여러 명령으로 짓는 계약(respgen qgen 판 5, 2026-12-04)에서 확인한 spine·혼합 함정 다섯
metadata:
  type: feedback
---

1. **산출 역할은 명령·어댑터로만 갈린다**(spine `ToolDecl.is_produced` — `when.adapter_in` 뿐). 「용도(mode)마다 다른 산출 타입」은 한 명령으로 못 함 → 명령을 나누거나, 중간 산출을 기존 타입의 자식(`is_a synthetic_jsonl`)으로 두어 받는 쪽 역할이 하위 타입으로 받게.
2. **지역 체크포인트 + 끝점 판정을 한 run 에**: 끝점 env 는 파라미터 `model`(each_model 표)일 때만, 같은 이름의 소비 역할이 덮음 → 체크포인트는 새 역할(`generator`)로, 끝점은 each_model `use: generator`. 기존 도구의 `[[consumes]] model` 이 명령 제한 없이 선언돼 있으면 새 명령에서도 덮으니 명령을 좁혀라.
3. **설정 자리 고를 때 mix `[config_reads] owned` 를 먼저 본다** — `qa` 는 두 잎만 소유라 `qa.gen` 은 안전, `cfg_qa` 보기는 열쇠 밖. 최상위 키는 파일 둘에 걸쳐 합쳐짐(replay·convert 선례), 같은 잎만 거부(cf2).
4. **「대체」 결정이 옛 몫 상한과 부딪힘**: 담금질 문답 「모델 생성 ≤ 30%」(D2-0213)는 질문만 모델이 쓴 꼴도 셈 → 교사 생성으로 대체(D2-1007)하면 갈래를 만들 수 없음 → Q2(Q2-277). 대체·확대 결정을 반영할 때 cpt.qa_type_caps 같은 옛 사람 값을 grep.
5. 감사 표본은 층마다 분모를 나눈다(자연 채택분 = 잔존 오류율 · 탈락분 = 헛경보 · 심은 결함 = 탐지율) — 한 분모로 섞으면 plan-reviewer 가 바로 지적(084019Z ②).

**Why:** 2026-12-04 qgen 계약 회차에서 코드 읽기로 걸러냄 — 문안대로 구현했으면 로더 거부·혼합 몫 미달이 났음.
**How to apply:** 생성 도구에 명령을 더하거나 생성 산출로 기존 학습 자료를 바꾸는 계약에. 관련 [[feedback_teacher_endpoint_wiring_traps]] [[feedback_unread_config_guard_design]] [[feedback_precondition_and_decision_deviation]]

**재검토 090156Z 로 더한 것(같은 날)**: 6. 학습 효과 갈래는 **덧붙임 말고 같은 크기 교체 몫**(공통 id 해시·교체 id 해시를 따로 대조, 기록 수=걸음 수·토큰 ±2%·되새김 분모 같게) 7. 「대조군보다 나쁘지 않음」 확대 판정은 공식 아래 점수에서도 성립 → 기존 「공식 초과」 조건과 함께, 판정식 값은 Q2 선택지로(사전학습 시범 D2-0948 식 재사용 추천) 8. O/X 짝은 한 단위(생성·검증·중복·과제)로 · 함께 보이면 우연 ½(¼ 아님) 9. 같은 청크에서 용도별로 따로 만든 문항은 id 가 달라 용도 표지로 못 막음 → 용도 뺀 사실·질문 열쇠로 RL 쪽에서 제외 10. 새 의미 검사는 첫 파일럿 「보고만」 표를 설정에 채워 두고, 생산자 checks 목록에 요구 이름을 그대로 넣어 폐포 표와 맞출 것.
