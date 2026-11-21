---
name: feedback-respgen-merge-contract-traps
description: 새 명령·새 도구 자리를 고를 때와 재작성 도구 계약 때 확인한 함정 — 봉인 단계 도구(ckpt) 피하기, 답 꼴 지시는 과제마다 여럿, vLLM 은 extract-gpu 환경에만, cf1 새 키 아래 값은 자유
metadata:
  type: feedback
---
2026-11-21 D2-0584 반영(respgen R0·병합 진단) 회차에서 확인(다시 쓸 때 코드로 재확인):

1. **새 명령 자리 = 봉인 단계 도구 피함**: ckpt 는 단계 3(봉인) 도구 — 고치면 src 판이 바뀌어 반입·관문·기준점 run 이 「코드 판 변경」 낡음. `[compat] compatible_from + commands`(spine spec.py)로 피할 수는 있으나 사람 규칙(봉인 단계 도구 수정 금지)이 먼저. 지금 구현 중인 도구(cpt)에 새 명령을 더하면 끝난 단계 낡음이 늘지 않음.
2. **답 꼴 지시는 한 글이 아님**: trainset RL 꼬리가 과제 갈래마다 다름(doctasks 일반 · qatasks 쟁점·집합 · calctasks 날짜). 「ans-inst-1 한 글」 전제로 설계하지 말고 과제→꼬리 표로. 실행 중 도구가 남의 소스를 읽게 하지 말고 사본 일치는 계약 시험으로.
3. **vLLM 은 `envs/extract-gpu`(0.28.0)에만**, `train-hf` 에는 없음 — 생성 추론 도구는 새 이미지 잠금이 필요(eval V1 과 공유 추천).
4. **cf1 시험**: NEW_KEYS_SINCE_BASE 에 선언된 키 아래의 값 변경·새 잎은 접혀서 통과(값 null→30000 등 안전). 선언 밖 새 최상위 잎만 선언 추가 필요.
5. trainset 승인 지시학습 수는 문서 수치 대신 `_aliases.json` approved → `records/*.jsonl.zst` 를 zstandard 로 직접 셈(㉠ 1,726,176 — 문서의 174.8만과 다름). 셈 스크립트는 /tmp 에 두고 `python -I`.
6. trainset 일부 과제는 사용자 턴이 빈 `답:` 줄로 끝남(우도 꼴) — 생성 꼴로 바꿀 때 지우는 규칙 필요.

**How to apply:** 새 명령·도구 자리를 추천할 때 1 을 먼저, 재작성·생성 꼴 계약에서 2·6, 엔진 이미지는 3. 관련 [[feedback-sealed-lineage-tool-extension]] [[feedback-config-value-frozen-by-split-test]] [[feedback-shared-type-claims-vs-tool-validators]]
