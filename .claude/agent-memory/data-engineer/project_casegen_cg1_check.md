---
name: casegen-cg1-dry-check
description: casegen CG1 건조 실행(자리 200·가짜 레코드 77) 검증 — 누범 기준일·인용형 거름 누락·구법 부풀림·합계 금액·원천 토큰 오탐, 스크립트 위치
metadata:
  type: project
---

2026-11-20 casegen CG1 점검. 스크립트·후보 규칙: `scripts/research/2026-11-20_casegen_cg1/` (cg1_rules.py 순수 함수, test_rules.py 실측), 원문 사본 work/research/2026-11-20_casegen_cg1/docs.json.

- 통과: 입력 121,708 = 제외 합 121,508 + 자리 200, revised_since 200/200 독립 일치, 해당법조 절·조 집합 대조(진짜 오류 0), 근거 좌표 judgment 77/77·record 77/77(문서 안 좌표)·law 11/11, 날짜 752 전부 이동 집합 안, 원천 이름·토큰 사용자 쪽 노출 0.
- 어긋남: 누범 prior_end 3/17 틀림(선고일을 집은 것 2·구속취소 출소 1)·인용형(`by_reference` 첫 400자) 11/200 누락·구법 표지 6/10 부풀림(구 형법 제42조만 구법인데 형법 전체)·amount_total 66 중 42 가 앞 문단 부분합과 안 맞음(amount_calc 31 중 21)·금액 놓침 4(「N원인 것처럼」·1조 7천억원)·source_tokens 일반 낱말 110/783 종류(73/200 자리)·광역 약칭 137/200 자리 미포함·source_names 비이름 4·2음절 이름 놓침.
- 함정: 독립 재계산 때 `(?:...\s*)+` 중첩 정규식이 백트래킹으로 120초 걸림 → `[ ]?` 와 {1,6}? 로 바꿈. `pkill -f` 에 스크립트 이름을 쓰면 자기 셸이 죽음. heredoc 한 줄 파이썬은 샌드박스가 거부하는 때가 있어 파일로 씀.

**Why:** 다음 회차(CG2) 에서 재검증할 때 같은 기준·스크립트를 재사용.
**How to apply:** 도구 수정 뒤 같은 200 자리로 art_cmp·rev_cmp·repeat·toks2·test_rules 를 다시 돌려 수치 비교.
