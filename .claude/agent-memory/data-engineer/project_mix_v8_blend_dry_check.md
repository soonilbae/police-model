---
name: mix-v8-blend-dry-check
description: mix 판 8 blend 건조(표본 2,000) 검증 2026-11-20 — 수지·경계·첨부 가름 일치, qa 풀 도달성 결함·표본 편중·전체 37.3억 어림 검산
metadata:
  type: project
---

mix 판 8 blend 건조 산출(b5e896225381, /home/knpu/.claude/jobs/e23e1d7f/tmp/m4) 검증. 스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/m4/de/ (a1 수지, a2 원천 줄, d1 첨부 가름 전수, e1 경계, b1 문답 풀 도달, l1 표 칸 반복).

- 일치: required_tokens·sources 21줄·repeats·long_doc 전부 docs.jsonl/idx 로 재셈 일치. docs.jsonl 의 occurrence 는 0 기반(1 기반으로 세면 거짓 DIFF). 첨부 가름은 전수(본문 125,100 칸 없음·첨부 127,999 hwp2md, 겹침 0).
- 경계: 모든 문서 마지막=248044, 중간 248044 0건, 텍스트 안 `<|start|>` 는 특수 토큰 아님.
- 결함 후보: `qa.sources_below_nominal` 이 admrul(풀 0 의 공허한 참)만 잡고 law(0.39 대 243)·manual(45.7 대 239) 은 놓침 — 문항이 조각 예산(1k당 값×조각)보다 길면 도달 불가인데 pool_exhausted 가 못 봄. manual 1,102/8,509 문항 미부착은 qa_attach 에 사유 없음.
- 빈 채널(code) 이 forgetting_risk.channels 에 planned=lost 5.56M, replay_nominal 0.25 (축소 후 실제 0.2258).
- 표본 한계: 문답 원천 풀은 law 496·admrul 368(73문서) 뿐 — 표본에서 law 5/65·admrul 0/73 문서만 걸림. 전체 qa 실현 ≈ 1.6/1k(명목 200)·qa 토큰 ≤ 1M. 저관련 판례 상한은 표본에서 안 걸림(6.6%).
- fullcalc 37.29억 산술·census 대조 일치(경찰 문서 5종은 census 와 토큰 정확 일치). 빠진 항: 장르 상한(그림자가 비움)·exclude_doc_v01·qa 위끝 약 100만 과대. 첨부 477.7M 은 표 칸 반복 약 21% 글자.
