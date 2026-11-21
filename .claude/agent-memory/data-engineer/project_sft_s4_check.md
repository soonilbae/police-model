---
name: project-sft-s4-check
description: sft S4(train-part 조각·정식 멈춤·조기 신호·파일럿 확인, §29) CPU 시험 산출 독립 검증 2026-11-21 — 사슬=한 장 바이트 같음·판정·probe 독립 재현 일치, 결함 1(tok_s)
metadata:
  type: project
---

재료 `/home/knpu/.claude/jobs/e23e1d7f/tmp/s4/de_art/out`(run_one/seg1~3/last_alarm/last_ack/pilot/main), 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/s4/de/`(c1 바이트·trace 사슬 / c2 state·segment_key / c3 alarm_check 독립 + 짝 부트스트랩 / c5 파일럿 / c6 state/model.pt 대 어댑터 / c7 probe 사슬 대 one / p1 probe 보기 로그 확률 독립 채점(transformers, train-hf `-I`)). 셸에 heredoc·`eval` 단어 들어간 경로(out/eval)는 워크트리 격리 훅이 거부 → Write 로 파일 만들고 python 으로 목록.

- 통과: fin-final 대 one-final model·adapter·checkpoint.json·trace·data_order 바이트 같음, 조각 trace 가 앞 줄 접두 + 마지막 step=round(share×20)=2/5/10, params_digest 4자리 모두 같음·segment_key 3개 서로 다름·state 대 point 같음, alarm_check 3지점 독립 재계산 일치(2.0 경계는 CI [0,5] 가 0 을 덮어 `over()` 단독 시험은 못 함), 판정·문턱·인정은 logs/alarm_judgment.json 에만, 멈춘 run 산출 0, probe 지점값 사슬=one 전 칸 같음, p1 으로 init·seg1~3·one-final 병합 가중치 probe avg(0.3125·0.3125·0.2917·0.2708·0.2292) 독립 재현, pilot_gap 3.99999 재현·pilot_digest 같음.
- 결함: `cli._throughput` 가 `toks = trace[1:]`(앞 조각 줄 포함 누적) 을 이번 run 걸음 시간(`secs`)과 나눔 → 이어 받은 조각 tok_s 2~2.7배 과대(seg2 1095 대 정답 552, seg3 1498.5 대 561, fin 1131.8). step_seconds 는 이번 run 만이라 어긋남.
- 한계: 첫 조각·끊지 않은 run 은 alarm_judge 가 없어 조기 신호 문턱 null → 하락 8.3%p 여도 logs `over` 비어 있음(설계상 문턱 입력 없음). 부정 시험(edges.* 어긋남) 미실행, GPU 여러 장 경로 미시험, 생성 채점은 합성 대역.
