---
name: feedback-save-point-command-and-merge-probe
description: 학습 중간 저장점·지점 평가 묶음 넓히기 계약 때 — 선택 산출은 새 명령, 바퀴 단위 파라미터, 지점 평가 시험 두 군데, 병합 보류 가지와의 충돌은 stash create + merge-tree 로 미리 봄, pgrep|kill 도 자기 셸을 죽임
metadata:
  type: feedback
---
2026-12-01 D2-0867(지점마다 경찰 상승 299 함께 · 첫 실험 1바퀴 끝 저장점) 계약 회차에서.

1. **「파라미터가 있을 때만 산출 하나 더」는 선언 불가** — spine `[[produces]].when` 은 `adapter_in` 하나뿐 → 새 명령(`train-keep`)으로 나눔. 조각 사슬(train-part + 이음 train)로 끊는 길은 승인 대기·다시 올림·여러 장 재개 허용오차로 「같은 학습」을 깸. 저장 파라미터는 학습을 정하지 않으므로 `params_digest`·`pilot_digest` 밖(파일럿 `train` 과 대조 성립), run_key 안.
2. **「1바퀴 끝」은 몫(0.5)이 아니라 바퀴 정수로** — 바퀴 수가 바뀌어도 뜻 유지·반올림 없음. 보고 문구에 「1바퀴 끝 가중치 ≠ 1바퀴 학습(학습률 감쇠 중간)」을 꼭 넣음.
3. **새 measure 이름을 더하면 모든 run 의 measures.json 에 null 칸이 생겨 기존 산출 바이트가 바뀜** → 하위 칸(해당 명령·입력일 때만)으로 넣어 「판 안 보강 + [compat] 가능」을 지킴.
4. 지점 평가에 묶음을 더하면 `test_recipe_sft_evw_wiring.p_eval_cover` 두 곳이 걸림: point → watch 고정, 그리고 「다섯 묶음을 잰 모델 = 관문 run 필요」 규칙(조각 지점은 관문 대상에서 빼야 함). Qwen·Gemma 사슬은 거울 시험이 run 순서까지 대조 → 같은 자리에 같은 순서로.
5. 병합 보류 가지(문서 끝에 절을 덧붙인 가지)와의 충돌 확인: `C=$(git stash create)`(작업 트리 안 건드림) → `git merge-tree $(git merge-base $C <가지>) $C <가지>` 로 `<<<<<<<` 셈. 새 절은 그 가지 hunk 에서 10줄 넘게 떨어진 자리(예 §42.20 앞)에 두고 번호 순서가 어긋난 까닭을 절 머리에.
6. **`pgrep -f <패턴> | xargs kill` 도 그 패턴이 든 내 셸을 죽임(exit 144)** — 무한 반복 스크립트는 `timeout 60` 으로 감싸 실행할 것. 텍스트 삽입 스크립트의 「이미 했나」 판정은 덧붙인 주석까지 포함한 줄 머리(startswith)로.

관련 [[feedback-chat-template-multiturn-and-segment-stop]] [[feedback-unmerged-impl-record-review]] [[feedback-eval-wiring-each-model-tricks]] [[feedback-prep-param-before-answer]]
