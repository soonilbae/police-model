---
name: new-parent-role-consumers
description: 생산자가 새 부모 역할(student 등)을 더하거나 기존 역할을 빼면 「받는 쪽 코드 없음」 설계를 믿지 말고 소비 도구의 parent_cid(역할) 사용처를 grep — mix rej31b 사고
metadata:
  type: feedback
---
respgen 교사 모드(R-tch)가 selfrw 산출 부모에 `student` 를 더하고 끝점 교사는 `model` 을 뺐는데, 설계는 「mix 코드 없음」이라 적었다. mix `sft-overlay` 의 `inputs.rewriter_single` 이 swap 부모 `model` 을 되새김 모델과 맞대어 31B 교사 run 이 시작 전 검사에서 막힘(2026-12-03 D2-0978).

**Why:** 부모 역할의 뜻이 바뀌면(재작성 모델 = 학습 모델 → 교사 ≠ 학생) 받는 쪽 대조가 조용히 틀린 상대를 본다.
**How to apply:** 생산자 쪽 회차라도 소비 도구 전부에서 `parent_cid(..., "<역할>")` 사용처를 grep 해 대조 대상의 뜻이 그대로인지 본다. 고칠 때는 학생 없는 갈래 바이트 대조(git archive 옛 코드)·사고 재현(옛 코드 + 실 params, 그림자 루트 precheck-only)·음성 대조를 함께. 하네스는 PYTHONPATH 를 붙인 python 명령·복합 명령을 거부하니 scratchpad 스크립트 파일에 인자로.
관련: [[baseline-from-archive]] [[negative-control]]
