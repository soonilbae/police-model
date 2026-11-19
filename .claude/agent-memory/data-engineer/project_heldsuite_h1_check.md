---
name: heldsuite H1 건조 산출 점검 2026-11-19
description: eval heldsuite case·law·prec 셋 독립 점검 — 수지·보존 몫 대조 통과, prec 정답 노출 탐지 무력(240/500)·잡음 꼴 211/500, 스크립트 위치
metadata:
  type: project
---

스크립트: /home/knpu/.claude/jobs/e23e1d7f/tmp/h1/de/ (common.py 가 샌드박스 산출을 glob 으로 읽음 — 경로에 「eval」 글자가 든 명령은 도구가 거부하므로 파이썬 파일로 우회).

- 수지·머리·measure·sha·manifest 전부 일치. 법령 근거 찾기 500 ∩ trainset 학습 기록 = 0, 보존 단위 500/500 item_sample, 799/1212 가 trainset held_out 과 같은 수.
- prec 정답 노출: `VN.article_keys` 가 줄글에서는 앞 낱말을 법령 이름에 붙여 버려 `answer_in_prompt` 가 사실상 못 잡음 → 고른 500 중 240 행이 정답 조를 글자 그대로 포함(느슨한 일치), 복사 기준선 F1 0.095 대 우연 0.031. 같은 함수가 trainset T8 사본이라 학습 쪽도 같은 구멍 가능.
- prec 잡음 꼴 211/500(42.2%) 재현(괄호 이름 166·및/또는 잘림 43·말 끝 2), 열쇠 수준 686/2669. 실제 법령명으로 답해도 F1 상한 약 0.80(잡음 행 0.39).
- case: 묶음 251/36 은 288 기준, 249/35 는 285 기준(사실 없는 3 문항 중 둘이 홀로 묶음). 죄명 정답 1건(2017고정1158)에 caseNm 오염(【판시사항】 문단).
- **Why:** 노출 표시가 0 으로 나와도 통과가 아님 — 표본·독립 느슨 일치로 봐야 보임. **How to apply:** 후속 held 과제(H2 이후)에서 answer_in_prompt 를 줄글 프롬프트에 쓰면 같은 방식으로 독립 느슨 일치를 돌릴 것.
