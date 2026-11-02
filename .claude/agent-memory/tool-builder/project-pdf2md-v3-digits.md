---
name: project-pdf2md-v3-digits
description: pdf2md 판 3(digits 명령) 구현에서 부딪힌 것 — 산출 역할과 입력 역할의 이름 충돌, tool.toml 주석의 [compat] 글자, 승인-소스지문 결합, 글자층 정의(보이는 글자·쪽 상자 안)
metadata:
  type: project
---

pdf2md 판 3 = 명령 digits 추가만(convert 출력 불변, compatible_from=2 유지). 다음에 같은 도구에 명령을 더할 때 알아 둘 것.

- **같은 도구에서 산출 역할과 입력 역할 이름이 같으면 spec 이 산출 쪽으로 읽는다**: `[[produces]] md`(convert)가 있으면 digits 의 `parents from="md"` 가 「다른 명령의 역할」로 거부됨 → 입력 역할을 `md_in` 으로. 계약 문안(prep.md §17.21 「입력 역할 md」)과 달라져 보고함. **Why:** `spec._check_lineage` 가 produces 를 먼저 찾음. **How to apply:** 새 명령의 입력 역할 이름은 기존 산출 역할과 겹치지 않게 처음부터 짓는다.
- **tool.toml 머리 주석에 `[compat]` 글자를 쓰지 마라**: v18 시험(선언 지우기 음성 대조)이 `t.index("[compat]")` 로 처음 나온 곳부터 잘라 선언 전체를 날려 깨짐. 설명이 필요하면 「호환 선언」으로.
- **소스·계약 판이 바뀌면 기존 full_run_approval 은 더 이상 통과 안 함**(승인 표본의 derivation_key 를 지금 판·소스 지문으로 다시 셈). 완료한 run 은 `[compat]` 로 「끝남(호환)」이라 영향 없지만 이후 convert 를 다시 돌리면 새 표본→새 승인 필요. 읽기 전용 대조 스크립트로 확인 가능(`C._approval_item_problems`).
- **types.toml 에 없는 postcheck 이름은 도구 접두(`pdf2md.`)를 붙여야** pmodel-testing 의 test_postcheck_covers_type_boundary_checks 가 통과.
- **글자층 정의**: 조사 회차는 pdfium get_text_range 원문, 구현은 변환이 쓰는 `PageLayer.visible_text()`(보이는 글자·쪽 상자 안). 국가보안법 조문별해설(두 쪽 펼침)은 원문 이웃 쪽이 같은 까닭이 쪽 상자 밖 글자라 후자로 읽으면 합치기 없이도 거짓 양성 0(175→0). 실제 데이터에서 합치기가 발동한 적 없음.
- tool_version(0.4.0)은 올리지 않음 — pyproject 버전을 올리면 uv.lock(공유 파일)도 고쳐야 해서. contract_version 만 3.
- 이식 함수 대조는 읽기 전용 in-process 스크립트(승인 md + corpus PDF)로 — output/ 에 안 쓰고 조사 값과 쪽별 비교 가능.
