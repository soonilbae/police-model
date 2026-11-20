---
name: project-casegen-cg1
description: casegen CG1(새 생성 도구) — 엔진 gencli 가 chunks 입력에 묶여 gc-13 main_input·text_json 을 더함, toolspec 중첩 객체 불가, 형제 장부 이름 규칙, 실데이터 그림자 루트, law-clean 개정 꼬리표 위치
metadata:
  type: project
---

casegen 구현 회차 CG1(2026-11-20)에서 부딪힌 것.

- **엔진 `gencli.run_generate`·`gencheck.generate_precheck` 는 주 입력이 `p.chunks`(source_chunks)로 박혀 있었음** → 문서 입력 생성기는 엔진 변경 필요. gc-13 으로 `GenTool.main_input=(역할, 타입)`·`main_lineage`·`input_label`(기본값 = 옛 동작) + `steps[].text_json`(구조 출력 글 칸이 목록이면 JSON 글). 정본만 판 올리고 `vendor release` 뒤 **새 도구만** sync — 다른 도구 사본은 뒤처짐(실패 아님).
  **How to apply:** 엔진 고칠 땐 정본 포맷까지 끝낸 뒤 release(이미 있는 판은 바이트 다르면 거부). 시험 `test_secrets_gc12` 가 판 글자를 박고 있었음(→ 이상 비교로).
- 엔진 C1 `empty_form` 이 30자 이하 「[…]」 한 덩이를 자리표시로 봄 — 짧은 JSON 목록 글이 걸림(시험 자료는 길게).
- 엔진이 `frame`·manifest 를 import 안 함 → 껍데기(gencore.py) 없는 새 도구는 `_core.bind(frame=F, manifest=M)` 를 직접(packdata 에 둠). 안 하면 「frame 이 묶이지 않음」.
- KEY_SIDE 는 상속 칸(strata·boundary_terms·min_chars)까지 전부 — 없으면 시작 전 param_invalid.
- 공용 `toolspec` 생성기는 **객체 안 객체** 파라미터를 못 씀(`_ftype` KeyError) → 칸을 펼침(surrogate_names·surrogate_regions).
- 단독 postcheck 가 형제 단위 장부를 **`<산출 이름>-units`** 로 찾음(gencheck.units_dir) — 이름 규칙 어기면 cg.ledger_matches 실패.
- 실데이터 건조 실행: 그림자 출력 루트에 **도구 폴더만 심볼릭 링크 + `_registry` 복사**(철회 확인이 조상까지 걸음). `_index`·`_partial`·`_runs` 는 링크 금지(쓰기가 진짜 루트로 샘).
- law-clean 은 본문 `<개정 …>` 꼬리표를 떼어 `metadata.amend_tags[{anchor, tag}]` 로 옮김(본문엔 0). 같은 법령 이름의 **부칙 문서**(`doc_kind *_addenda`, id 끝 `:addenda`)가 따로 있어 id 큰 쪽을 고르면 부칙이 잡힘.
- 정규식 함정: `(\d{1,2})?(?![가-힣])` 는 「공소외 2에게」에서 번호를 버리고 되돌아감 → 번호 뒤 lookahead 는 숫자만.
- 스크래치 스크립트 이름 `inspect.py` 가 표준 라이브러리를 가로챔([[feedback-abs-path-check-roots]] 의 profile.py 와 같은 사고). CI 스크립트는 저장소 뿌리에서 돌아야 함(cd /tmp 실행기로는 「루트를 찾지 못함」).
- 사용자(조율자) 지시: 실존 인물 이름을 시험·fixture 에 넣지 말 것 → 판결 fixture 는 지어낸 사건·이름(차단 목록 대역도 지어낸 이름).
