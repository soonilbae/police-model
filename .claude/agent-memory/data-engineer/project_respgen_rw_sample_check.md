---
name: respgen 재작성 표본 검증 2026-11-23 (법령 조문 1,000건)
description: law-sft-rw-qwen3-4b/5c2bc7baecaa 독립 재계산 — 수지·답 줄·메타 전부 일치, 결함은 cloze 근거 10.8% 무관/빈칸 남음·deadline_calc 단계 축약·article_number 근거=질문 되풀이
metadata:
  type: project
---
㉠ 2026-11-23 내가 쟀음. 입력 1,000=재작성 1,000(빠짐 0, dropped 0바이트), 답 줄·정답·원 정답 sha·메타 불변 전부 일치, 인용 916건 중 1 미확인(measures 0.0022 와 거의 같음), 생각·영어·마크다운 0.
- 결함: cloze 204 중 근거가 답을 뒷받침 못함 22(빈칸 ＿＿ 남음 12·답 없음 7·본문 없음 3), 빈칸 남되 답 있음 8. 근거가 다른 문장 복사(10일↔15일 모순 1). article_number 784 는 전부 1문장 「제N조는 제목을 규정」(질문 되풀이, 보기 구별 없음), 맨 조문번호만 9, 말투 습니다 74% 대 이다 26%. deadline_calc 원 6단계 294자→138자 1~2문장(계산 단계 축약).
- 스크립트: /home/knpu/.claude/jobs/e23e1d7f/tmp/rw/a1~a13.py (p.pkl 은 out·inp, docs.pkl 은 law-clean 782문서)
