---
name: project-selfrw-sample-check
description: respgen selfrw GPU 표본 20건 검증(2026-12-03) — 불변·수지 독립 일치, 결함은 근거 없는 사용자 턴에 「근거 자료」 언급(혼합의 28%)·facts 검사 무력(자유 글 12%)·외삽 5배 과대
metadata:
  type: project
---

selfrw 표본(그림자 루트 work/rsrw/shadow/out, 기록 7ddcef2e7255·보고 52805c2ba907, 입력 혼합 5cf85edb76c2, 표본 = sha256("rw:0:<id>") 앞 20).

- 수지·사용자 턴 바이트·meta(selfrw·evidence_span 밖)·답 줄 마지막 줄·outcomes·by_kind/by_source 전부 독립 재현 일치. 표본 20 에 meta.exam 기록 0(혼합 전체엔 901 — 전부 answer_line 이고 verifier 표 밖).
- 결함 1: 답 줄 + 조 찾기(lookup) 기록은 사용자 턴에 지문이 없는데 새 풀이가 「제시된/제공된 근거 자료를 살펴보면…」으로 조 글을 인용(표본 8/8). 혼합 전체 answer_line·lookup = 53,811(28.2%). 
- 결함 2: srw-facts-1 은 수치·조문 열쇠가 0 이면 건너뜀 — 표본 자유 글 6 중 2(sftgen 교재), 혼합 전체 자유 글 63,542 중 7,840(12.3%; police_manual 40%·textbook 54%·civil 68%·precedent 32%).
- 결함 3: 삭제 조(제목 없고 본문 삭제)가 근거로 들어가 풀이에 「근거에 '삭제'」 노출(산림보호법 제38조) — 조 열쇠 29,356 중 약 81+.
- 외삽 respgen.extrapolated_full 353h 는 고정비를 30초로 잡은 탓(실제 비생성 약 140초, 생성 23초/20건) — 약 5배 과대.
- verifier 민감도: mcq-1·mrc-1 둘 다 틀린 마지막 줄 14/14 잡음(그러나 모델에게 [정답]을 줘서 틀릴 일이 거의 없음, 본문 결론과 끝 줄 모순은 안 봄).
- 스크립트: /tmp/claude-0/.../scratchpad/de/ (c1 불변, c2 verifier, c3 사실, pop·pop2 모집단)
