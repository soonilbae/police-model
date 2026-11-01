---
name: police-pdf-conv-full-2026-11-01
description: 경찰 문서 3종 pdf2md 전체 판 점검 — 수지·권리·재현 통과, 결함은 kicj_report39(쪽 크기 불일치 275쪽 글자 23% 소실)·표 칸 배정·psi_paper221/222 글자 깨짐 646쪽 제외, 스크립트 work/police-conv/de2/
metadata:
  type: project
---
산출 id: 백서 9bb3f8c3dfe4(7문서/422쪽)·예규 5b11505138cc(8/66)·학술지 9a803ca0572b(60행·58 변환/19,405쪽 of 20,181). 입력 raw 8fffdb3dca9a·61092ea3757d·eb580b7aa213 (sample null). 표본 산출(e9071e1d6ef9·8578d938306e·53c7ee7aaec5)과 본문·page_map·content_sha 9/9 동일.
비자명한 사실:
- 문서 행 60이지만 psi_paper221(262쪽)·222(384쪽)는 md 빈 행(텍스트층 ToUnicode 깨짐, 쪽 646=3.2% 제외) — 장부 converted 58. 쪽 합 보존식은 kept+excluded=total(blank 는 kept 안).
- 숫자 재현율 측정에서 `<[^>]+>` 로 태그를 벗기면 "p<0.001" 같은 본문이 잘려 거짓 손실 — 진짜 태그(table|tr|td|th)와 주석만 벗겨야 함.
- kicj_report39: measure page_size_mismatch 275 = 이 한 문서 전부, 그 쪽 글자 재현 0.77. 문서 플래그는 engine_warning 뿐(차단 없음).
- 표 쪽 숫자 <0.85: 백서 2/422(0.5%)·예규 7/66(10.6%, 죄명표 칸 합쳐져 죄명 문구 소실)·학술지 387/19,405(2.0%, 표쪽의 7.4%).
- 한 글자 어절: psi_paper4 12.2%만 진짜(쪽 6/20이 25%↑, 영어 낱말도 쪼개짐); knpu_paper95·408 은 편집위원 이름 표 쪽 거짓 양성.
- KCI 겹침 3편(psi_paper2 262쪽·psi_paper3 182쪽·knpu_paper56 8쪽=452쪽) 산출에 표시 없음 — kci_overlap.tsv 가 prep 입력으로 이어져야.
**Why:** 승인 근거. **How to apply:** 새 판이 오면 a5.py(쪽별 스윕, 학술지 약 13분)·a6·b2·c1 재실행.
