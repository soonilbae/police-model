---
name: vslice-B-prep-mix-check-2026-10-23
description: 세로 한 줄 구현 B prep·mix fixture 검사 — 표 칸 공백 이음의 낱말 안 공백(실측 약 40%), 번호판 대 사건번호 규모, 음성 대조 방법
metadata:
  type: project
---
2026-10-23 게시판 27 구현 B(prep clean 4·mix cpt 2) 합성 fixture 산출 검사. 스크립트 `scripts/research/2026-10-23_vslice_B_check/`(dump·chars·meta·binx·blk·measures_x = fixture, plate_scan*·wrap_scan*·wrap_sample* = 실제 ingest text 읽기만, 각 3분 안팎), 출력 `work/research/2026-10-23_vslice_B_check/`. 음성 대조 사본 `work/vslice/B/de/<case>/`(run_neg.sh — 이미 있으면 건너뜀; rm -rf 변수 경로는 안전 검사가 막으니 새 이름으로).

코드만 봐서는 안 보이는 것:
- 괘선 표 한 행 여러 줄을 「칸마다 공백 하나」로 이으면 실제 법령 별표에서 한글-한글 이음 88,611건 중 표본 60건의 24건(약 40%)이 낱말 안 공백(「시 행령」「보건 복지부」「경우 에는」). 원천 줄바꿈은 HWP 원래 폭에서 생겨 패딩 폭으로는 못 가름 — 어휘 신호가 필요. v1 식 무공백 이음은 나머지 60% 를 붙여 버림.
- 붙여 쓴 번호판 꼴(2~3자리+글자+4자리)은 판례에서 82,945건이 사건번호(구 2자리 연도)·실제 차량은 차량 단서로 약 46건. 판례 「공736호1420」 공보 표기 376건도 같은 꼴(호 = 번호판 글자) — 보호를 먼저 거는 현재 순서가 맞음.
- prep postcheck 의 본문 대조는 이름이 `prep.pii_recheck` 인 검사가 전문 재적용으로 함(표 칸 변조도 이것이 잡음, 메시지는 「가린 자리」). `prep.box_tables_recheck` 는 수만 셈.
- 음성 대조는 manifest sha256·size 를 고쳐 놓아야 의미 검사가 보임(content_id 는 그대로 두면 files_listed 가 같이 뜸).

**Why:** 판 2 prep 표 이음 규칙·PII 규칙을 고칠 때 같은 수치를 다시 재지 않게. **How to apply:** prep 실제 실행 검사 때 wrap_scan 을 다시 돌려 비교. 관련 [[vslice-baseline-2026-10-23]]
