---
name: vslice-implA-check-2026-10-23
description: 세로 한 줄 구현 A(pbench ids·holdout, derive bench·train) 합성 fixture 산출 검증 — 독립 재계산 스크립트 위치, 기대 수치, 남은 결함
metadata:
  type: project
---
2026-10-23 게시판 27 구현 A 산출(스크래치 full/·samp/ 사슬)을 계약 문안만으로 독립 재계산해 대조. 스크립트 `scripts/research/2026-10-23_vslice_implA_check/`(recompute.py = 조문 적격·항목 표집, check_chain.py = 서로소·보기·tier·위치·차단목록 해시 재계산; 인자 = output 루트). 출력 `work/research/2026-10-23_vslice_implA_check/`.

fixture 기대값(전체 사슬): registry 14 단위(time_split 2·group_closure 1·item_sample 11), 법령 조문 후보 625 → bench 11·train 525, 판시사항 후보 11 → bench 4·train 2, suite easy 10·main 5, 차단목록 derived 30·ids 14. 전부 일치.

코드만 봐서는 안 보이는 것:
- 조문 맞히기는 **소거 단서**가 구조적으로 남음: 보존 항목의 오답 셋이 같은 틀의 학습 레코드 정답(법령 990004 는 5문항 모두 3/3). exclude_item 은 그 문항 쌍만 막음 — 설계 질문(contract-auditor·사람).
- fixture 긴 법령(990004) 제목 527/528 이 「… 196」처럼 조 번호 숫자를 품음 → answer_in_prompt(「제N조」 문자열)로 안 걸려 정답 노출. fixture 몫.
- 표본 사슬은 group_closure 0(바닥이 time_split·item_sample·경찰만 보장) — A3 「묶음 닫기 한 번 지남」 미충족.
- pbench case_links 는 `### 원판결` 구간을 세지 않음(unparsed 에도 안 듦).

**Why:** 다음 회차(실데이터 파일럿) 검사 때 같은 재계산을 다시 쓰고 남은 결함이 고쳐졌는지 보려고. **How to apply:** 구현 A 재산출 시 check_chain.py 를 두 사슬에 돌려 위 수치와 대조. 관련 [[vslice-baseline-2026-10-23]]
