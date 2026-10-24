---
name: vslice-pilot-2026-10-23
description: 세로 한 줄 실제 원천 표본 파일럿(limit 50·500·2000) — 드라이버·독립 재계산 스크립트 위치, 잡은 결함(PII 거짓 양성·외삽·평행 법령 누출), 기대 수치
metadata:
  type: project
---
2026-10-23 게시판 27 파일럿. 드라이버 `scripts/research/2026-10-23_vslice_pilot/pilot.py <root> --tag t [--limit N] [--resume]`(도구를 protocol 1 로, config 값 그대로), 산출 `work/vslice/pilot/{root1,root2,scale/l500,scale/l2000}`, 원자료 `work/research/2026-10-23_vslice_pilot/`.
- 입력은 ingest text **와 raw** 둘 다 심볼릭 링크해야 함(없으면 upstream.revoked 「모름 ≠ 철회 없음」으로 멈춤 — 도구가 맞음).
- 기대값(limit 50, 구현 2회차 소스): registry 53(항목 50·시점 2·닫기 1, 바닥 4), suite easy 20·main 31, train 1,086+10, binidx 1,761 문서·1,334,325 토큰, 16 산출 content_id 두 루트 같음.
- 오염 재계산 check_contam.py: limit 50 은 전부 0. limit 2000 에서 **평행 법령 누출** — 「경찰수사규칙」 평가 5문항이 「해양경찰수사규칙」 학습 레코드와 제목·정답 같음(norm-1 정확 일치 차단목록이 못 잡음). sibling_leak.py: 제목+정답 같은 다른 법령 학습 레코드 8.9%.
- PII pii-1: 차량 번호·계좌 꼴이 문맥 없이 걸려 「내규 제129호2013.」「소외 19가 1994.」·서식 자리표시를 가림(표본 전부 거짓). 이식 후보 pii_context_rule.py.
- 외삽: pbench ids·prep 이 고정비(원천 전체 읽기)까지 비율로 곱함(ids 36 h·480 GB 대 실제 3 분). 하류는 비율 1.0. scale_fit.py 가 세 점 직선.
- 쉘 함정: `pkill -f <이름>` 은 그 명령을 품은 자기 쉘도 죽임(exit 144). difflib 은 큰 법령 문서에서 10 분 넘음 → pii_spans.py(문맥 정렬) 사용.

**Why:** 다음 구현 회차 산출 재검사 때 같은 수치·스크립트로 고쳐졌는지 보려고. **How to apply:** 새 소스로 pilot.py 를 새 루트에 돌리고 check_contam·sibling_leak·pii_spans·scale_fit 을 다시. 관련 [[vslice-baseline-2026-10-23]] [[vslice-implA-check-2026-10-23]] [[vslice-B-prep-mix-check-2026-10-23]] [[vslice-implC-check]]
