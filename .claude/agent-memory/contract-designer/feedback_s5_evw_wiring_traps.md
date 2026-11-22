---
name: feedback-s5-evw-wiring-traps
description: sft·학습 산출 평가 배선(S5·EV-w)에서 걸린 것 — 판정 덩이 = 파라미터 꼴(extra 거부), 산출 이름 밑줄 금지, CPT 산출은 생성 채점 불가, 바닥 미정 출발은 주석, 사본 루트로 빠른 계획 점검
metadata:
  type: feedback
---
2026-11-22 배선 회차 S5·EV-w(sft.md §35 · eval.md §33)에서 배운 것.

1. **config 덩이를 파라미터 하나로 실을 때 덩이 꼴 = 파라미터 꼴**: sft `alarm_judge`(세 칸)·`pilot_gate`(두 칸)는 extra 거부인데 `sft.alarm.instruct_start` 에 `eval_points_share`, `base_start_pilot` 에 `pilot_share` 가 섞여 있어 그대로 실으면 param_invalid. 계약 문서가 「잎 여럿 → 파라미터 하나」로 적어도 spine 은 못 모음 → 섞인 잎을 덩이 밖으로 옮김(값 그대로 · cf1 덩이 선언 안이면 선언 불필요). 사람이 적는 인정 키 자리를 도구 recovery 문구와 맞게 남기는 쪽을 고름.
2. **산출 이름에 밑줄 금지**(`art://…/a_b-…` → ref_invalid). 생성기로 이름을 지을 때 하이픈으로.
3. **사전학습 산출(채팅 틀 없음)은 생성 채점 불가**(eval genflow `render.fits_model`) — 조율자가 「cpt 의 생성 채점」을 지시해도 우도(evaluate 기본 — scoring·engine 을 싣지 않음)로. cpt `points`(checkpoint_series)는 evaluate 가 아예 못 받음.
4. **사람 선택이 정하는 입력**(고른 바닥 run 의 merged)은 레시피가 설정으로 고르지 못함 → 그 run 을 자리표(`<고른 바닥>`)와 주석으로 두고, 시험이 「자리표+주석」 또는 「후보 하나를 갈래들이 함께」를 둘 다 받게.
5. **빠른 계획 점검**(status 9~15분 대신): work/ 아래 사본 루트(recipes 사본 + tools·packages rsync + pmodel.toml 경로만 sed — **.env 복사는 거부됨, 하지 말 것**)에서 `load_bundle` + run 마다 `plan_stage` → 남은 실패가 모두 RefError(입력 승인 없음)면 구조·역할·출력 이름은 통과.
6. 같은 감시 묶음을 읽는 새 evaluate 단계가 생기면 A0-w 시험 `test_eval_a0_wiring` 의 모으기가 깨짐 → each_model 단계로 좁힘. FX1 `OWNER_STAGES` 에 sft.yaml·cpt.yaml(시드 잎)·eval.yaml(ev_*) 소유 넓히기는 test-engineer 몫.
7. 학습 곡선 몫(0.25·0.5·0.75)은 cpt 평가 지점(토큰 고정)에 없고 `init_point_tokens` 는 정수 — 시범 자료 크기가 정해진 뒤에야 배선 가능.

**How to apply:** 학습·평가 단계를 대량 배선할 때 생성기(work/)로 YAML 을 짓고, 위 1~3 을 먼저 grep·파라미터 모델로 확인. 관련 [[feedback-cpt-wiring-version-pin-and-arm-copies]] [[feedback-eval-wiring-each-model-tricks]] [[feedback-recipe-literal-params-each-model-split]]
