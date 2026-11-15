---
name: project-gen-bulk-gc11
description: 엔진 gc-11 대량 범위(D2-0498) 회차 — each_model 이 단계당 run 하나로 합침(원천마다 단계)·흐름 파일에 단계 넣어야 status 에 보임·sg.dedup 은 run 전체 판정·e948 은 관대 재생(HEAD 대 작업본)·sftgen exclude_addenda USED 누락
metadata:
  type: project
---

2026-11-16 엔진 gc-11(scope all·해시 몫·소관 거름 공통·concurrency) 회차에서 배운 것.

- **each_model 은 한 단계 안 run 들을 모델 이름(갈래) 하나로 합친다** — run id 가 갈래 이름으로 바뀌어 원천별 run 여럿이면 「같은 모델 이름을 다른 배선으로 펼침」 거부. **How to apply:** 원천마다 단계 하나(`<도구>_bulk_<phase>_<원천>`), 상류 펼친 산출을 이름만으로 가리키면 spine 이 같은 갈래 접미를 붙여 줌(`reuse: art://…-units@approved`).
- **레시피에 단계를 더해도 `recipes/police/flows/research.yaml` 에 없으면 `pmodel status` 에 안 나온다**(단계 수 그대로). 계약 시험 `test_p1_close_te.py` READ_NEW_KEYS 에 새 config 잎을 적으면 「실제로 읽힘」까지 확인됨.
- **시범 ⊂ 전체의 조건**: 단위 열쇠·시드에 run 쪽 칸이 안 들어 요청 바이트는 같지만, run 전체에 걸친 결정(sftgen 설명형 몫 상한·heldmap by_end 색인·rephrase 이웃 조각 색인)은 몫으로 거르기 **전** 입력 전부로 지어야 한다. 예외: sftgen run 끝 `sg.dedup`(id 순 첫 질문만 남김)은 몫에 따라 판정이 갈림 — 요청은 같고 전체 run 판정이 정본. 가짜 끝점 시험에서 처음 이것이 실패로 잡혔다.
- **rephrase 기준 장부 재생**: e948c598febc 는 묶음 2.13 이라 엄격 재생 불가 → 관대 재생(캐시 = 기준 ∪ aligned 재판정 1cd4a63014f5, ReplayEngine.replay_only=False·chat 은 TransportFailure, abort_after 10**9, `_call_uncached` 감싸 기록)을 **HEAD 소스(git archive tools/rephrase — pack 포함 필수)와 작업본으로 둘 다** 돌려 열쇠 집합 맞대기가 깔끔(2,375 같음, 판정 249/249·생성 1,901+156 = 회차 4 기록). 같은 묶음 최신 장부 rephrase_confirm 8cdd1b4dbd6e(+e2ac66580302)는 엄격 재생 2,637/2,637. 스크립트는 워크트리 work/a28/(gitignore).
- **기본값을 옛 동작으로**: rephrase `exclude_addenda=False`·`held_granularity="doc"` 로 두고 대량 단계만 config 로 켬 — rejudge 가 기준 장부 파라미터로 재생하므로 기본이 바뀌면 지난 판정 비교 단계가 `rejudge_base_mismatch`. params_for 에서 기본값 키를 지워 params_hash 보존.
- **status 영향**: rephrase 코드가 바뀌면 HEAD 에서 「결정 대기」이던 rephrase_confirm 이 「낡음: 코드 판 변경」으로 바뀜(결정 대기 1 → 낡음 +1). 보고 대상.
- **보고만 한 결함**: sftgen `cli.USED["generate"]` 에 `exclude_addenda` 가 없어 params_hash 에 안 든다(켜고 끈 run 이 같은 열쇠).
- 계획 건조 실행(work/a28/plan_dry.py — 레시피 params_from_config 를 config 로 풀어 단위 나누기만)이 제안서 수치(다르게쓰기 14,376)와 정확히 맞아 배선 검증으로 좋았다.
