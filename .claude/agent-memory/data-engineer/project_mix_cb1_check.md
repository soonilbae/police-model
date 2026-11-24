---
name: mix-cb1-check
description: mix blend 닫힌 책 문답 cb-1 표본 검증 2026-11-24 — 수지·불변 독립 일치, 열린 책 99.3%→19.3%(앞 문항 근거 줄), 거대 문답 문서, 스크립트 위치
metadata:
  type: project
---

켬(그림자 3e6a327e14ae) 대 끔(2dd8eddc82e8) 1,000건 표본. 수지·EOS·문서 수·extra_tokens(1,839=실제 차)·문항 다중집합·구간·원문 토큰 합 전부 독립 일치. 원문 문서 문답 0, 문답 문서는 물음/답/근거 블록만(근거 최대 416자).

**Why:** 계약 §38.8 은 열린 책 0 을 기대했으나 c6 규칙 재측정은 19.3%(대조군 다른 문서 1.9%) — 출처 87% 가 같은 문답 문서 앞 문항의 근거 줄. 문항 위치 0 번은 0%.

**How to apply:** cb 변형 검토 시 같은 문서 문항 사이 근거 줄 공유가 다음 쟁점. 거대 문답 문서(manual731 165,231 토큰·878 문항, 8192 초과 39개)·1문항 문서 34%(판례 55%)도 보고했음. 근거 인용 64토큰 검사 40건은 value_truefalse 물음이 원문 문장을 인용한 것.
스크립트: /home/knpu/.claude/jobs/e23e1d7f/tmp/mxcb/de/ (b1_decode·a2_invariant·a3_text·a5_open·a5b_detail·a7_dist). 복합 heredoc 명령은 격리 환경이 거부 → Write 로 파일 만든 뒤 실행. difflib 큰 문서는 120초 초과.
