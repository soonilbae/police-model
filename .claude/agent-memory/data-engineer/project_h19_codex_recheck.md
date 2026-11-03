---
name: project-h19-codex-recheck
description: Codex H19 보고(정제 판 2 표본·숫자·검토 묶음) 독립 재확인 2026-11-03 — 시험 수·승인 산출 불변·표본 수지·175 재현
metadata:
  type: project
---
시험 재실행: 정제 181, PDF 572(18분55초), 공통 1758+1skip(9분), mix·derive·pbench 308 — 실패 0. 승인 별칭 16개 content_id 재계산 일치, mtime 11-02 이전, promotions 11-01 이후 추가 없음.
정제 판 2 표본 새 id: law 359c51d86313(2678), precedent 49bae5820e06(54), admrul 62799e5074a3(273) — 입력 전량(51,584 등) 스트리밍 대조 누락 0, NFC·기호·기출 45자 0.
**Why:** 쪽 번호 줄 거짓 양성 — 별표 표 칸의 홀로 숫자 줄(law 438, 입력 22)은 HS 코드 등 표 잔재라 쪽 번호 아님. 반복 실행 결정성은 캐시 재사용("지난 결과를 다시 씀")이라 새 실행 비교 아님.
175쪽: `pdfium get_text_range` 기준 199쪽 중 175 미달→합침 0 재현, 현재 도구 visible_text 는 141쪽 측정 0 미달(합침 불필요). 6원천 숫자 표본에서 merged_groups 전부 0 — 합침 경로 실자료 미행사.
스크립트: scratchpad verify/v2~v6.py (세션 임시).
