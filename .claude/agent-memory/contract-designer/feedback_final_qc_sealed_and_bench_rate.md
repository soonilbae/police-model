---
name: feedback-final-qc-sealed-and-bench-rate
description: 최종 평가 품질 확인(두 에이전트) 계약에서 걸린 것 — 봉인 기출은 묶음 대신 열린 반입+gate 목록 measure, 판정 파일에 보기 자리 금지, 표본 80·상한 5% = 결함 0 만 통과
metadata:
  type: feedback
---
2026-11-20 eval.md §24(qcsheet·qcapply·qc_exclusions) 회차에서 확인한 것.

1. **봉인 기출을 확인하려고 봉인 eval_suite 를 consumes 하면 안 됨** — tier 마다 여는 단계는 report 하나뿐이라 최종 평가의 1회를 써 버림. 대신 열린 반입 `polqa-v1-heldout-qa`(2026 전 기록 420)와 `polqa-v1-qa` 가운데 gate 1,000(목록 = 승인 `suite-tune-v0` 의 measure `pbench.dev.exam_split.gate_ids`, sha = config `holdout.final_aux_gate_ids_sha256`) — `params_from_art` 의 `measures.<이름>` 으로 읽힘(resolver.split_field). 묶음 문항 id = 반입 기록 id 라 시트 ⊇ 묶음.
2. **판정 파일(저장소)에 보기 자리·답 글 금지** — 기출은 원 보기 순서가 공개라 「id + 자리」= 정답표. 정답 모르고 푼 결과는 열쇠 공개 뒤 자기 대조 `match/partial/mismatch/abstain` 만. gv-review-1(저작 문항)은 보기 글이 저장소에 없어 자리여도 됐음 → 봉투만 공유, 꼴은 따로.
3. **Wilson 95% 상한 ≤ 5% 는 n=80 이면 결함 0 일 때만 통과** ㉠(결함 k 별 최소 n: 73·110·142·173·202). 진짜 결함률 1% 벤치도 55% 탈락 — 결정 문구만 옮기면 대부분 벤치가 빠짐 → 셈법(합의 결함)·확대 단계를 Q2 로(Q2-203·204).
4. 제외는 「통과 묶음」 새 산출보다 **글 없는 제외 목록 + 채점 명령의 선택 입력 → dropped_items** 가 봉인·열린 묶음 공통이고 selected_ids_sha256·trainblock 폐포를 안 건드림.
5. 2026 글 누출 길: 저장소에 실리는 `.claude/agent-memory/**` 가 판정 세션 메모로 오염될 수 있음 → 지문 검사 대상에 넣음, 대화 기록(저장소 밖)은 Q2-207.
6. Q2 번호: 계획 초안·조사 문서가 Q2-194~202 를 「제안」으로 써 둔 채 열지 않음 — 새 번호는 그 뒤(203~)로 잡아 문서 사이 혼동을 피함.

**How to apply:** 봉인 문항·외부 벤치를 사람/에이전트가 확인하는 계약을 지을 때 위를 먼저. 관련 [[feedback-sealed-inputs-and-self-ref-loops]] [[feedback-agent-authored-eval-intake]] [[feedback-eval-item-marks-without-sealed]]
