---
name: feedback-closure-edge-and-wiring-traps
description: 보존 목록에 묶음 간선을 더하거나 run 입력을 배선할 때 — 이음 열쇠와 단위 열쇠를 가르고, 사유 새 이름은 사본 넷을 깨고, 미승인 @approved 하나가 단계 전체 계획을 막는다
metadata:
  type: feedback
---

2026-11-01 pbench 판 4 §17.12(원천 사이 같은 사건 간선·신뢰성 벤치 배선)에서 겪음:

1. **이음 열쇠 ≠ 단위 열쇠**: study 의 단위 열쇠(1차 몫 해시 순 재료)에 법원 문자열이 들어 있음 → 법원 정규화(약칭 풀기)를 단위 열쇠까지 넣으면 「1차 몫 불변」 조건이 깨짐. 정규화는 간선용 열쇠에만.
2. **끌려온 기록에 새 사유 이름을 주지 마라**: types.toml id_registry reason + 사본 넷(pbench·derive·prep·mix) → 하류 세 도구 소스 digest 변경 → 그 단계 산출 전부 낡음. group_closure 재사용 + measure 칸.
3. **재지 않는 칸은 null**(pbench tool.toml [measures] 머리 규칙). 구현이 0 을 박은 칸(cross_source_edges)을 감사가 잡음 — 새 measure 칸 설계 때 「해당 없을 때 null」을 같이 적어라.
4. **승인 잠금은 derivation_key 까지 본다**(pbench checks.approval_problems) — 「계약 판이 같으니 옛 표본 승인이 새 코드 전체 실행을 연다」는 틀린 추론. 코드를 바꾸면 표본부터 다시(표본 먼저).
5. **consumes 에 미승인 @approved 를 하나 더하면** plan_stage 가 그 단계 전체에서 RefError → status 가 단계째 「막힘」, 다른 run(v0·eval)의 줄이 가려짐(--run v0 단독 계획은 됨). 배선 전후 run_key 는 recipe.plan_stage(run_ids=[...]) 로 직접 대조(status 글에는 키가 없음).
6. config 새 키는 test_p1_close_te.py NEW_KEYS_SINCE_HEAD 에 넣어야 cf1 통과 — 시험 담당 몫으로 보고. 사람 결정 대상(원천 이름)을 결정 키 안에 「sources」로 적는 것은 새 기준이 아니라 같은 정본의 기계 판독 꼴.
7. 실측 사실: 019 법원 약칭(서울행법·가법)·원외재판부 표기 셋, 형사법 법원 빈 값 11,605 — 번호만으로 이으면 다른 법원 같은 번호 거짓 양성.

**How to apply:** 묶음·간선·배선 계약 때. 관련 [[feedback-v2-declaration-pitfalls]], [[feedback-approval-lock-and-postcheck-timing]], [[feedback-wiring-new-run-pitfalls]].
