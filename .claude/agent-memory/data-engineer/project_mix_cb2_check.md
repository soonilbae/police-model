---
name: mix-cb2-check
description: mix blend 닫힌 책 MX-cb2(문답 문서 하나=문항 하나) 그림자 검증 2026-11-24 — 수지·불변·독립 렌더 전수 일치, 열린 책 0 / 마스크 꺼짐 5.55%(대조 3.5%), 스크립트 위치
metadata:
  type: project
---

켬 1affb1895e77(mxcb2 그림자) 대 끔 2dd8eddc82e8 대 이전 MX-cb 3e6a327e14ae. 수지(idx=bin/4=docs=measures 93,367,655)·extra_tokens 20,605(=EOS 21,824 − 앞 이음 1,219)·문항 열(pos 순서=끔 qa_ids)·구간·원문 토큰 합 전부 독립 일치. 접두(bos_prefix_ids)는 비어 있어 「접두 길이」 검사는 자명.

**Why:** 문답 문서 21,824개 전부 입력 레코드(qagen 5·규칙 문답 12 → resolved_config 의 17 입력, 42 샤드)로 독립 렌더한 글과 바이트 같음(18,850 문항, 근거 줄 없는 673 문항은 근거가 답에 이미 포함). 열린 책 c6: 켬 0/17,860, 끔 99.34%(음성 대조 통과), 이전 MX-cb 19.29%. 마스크 꺼짐 8,192 창 표본 4,000: 켬 5.55%(다른 창 대조 3.5%, 같은 원문 문답 문서 적중 0.2%)·이전 21.9%·끔 91.8%.

**How to apply:** 거대 문답 문서 사라짐(max 550 토큰). 256 토큰 이하 문서 몫 10.7→61.0%(이전 18.2%). 문서 수 14,924→36,748(2.46배), 문답 문서 3,058→21,824(7.1배). 관찰: adequacy.required_tokens.domain_text 가 문답 문서 EOS 21,824 를 품음(이름 오해), 물음줄 안에 정답 글 9.7%(article_number 4지 보기 구조 100%·reverse_question 이 근거 문장을 되풀이 1.3%).
스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/mxcb2/de/ (a1_balance·a2_invariant·a3_text·a5_open·a6_dist·a8_order·a10_measdiff·a11_head). 한글 인자 heredoc 복합 명령은 격리 환경이 거부 → Write 로 파일. pkill -f 는 자기 셸을 죽임.
