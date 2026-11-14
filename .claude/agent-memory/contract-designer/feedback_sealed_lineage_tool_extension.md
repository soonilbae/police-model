---
name: feedback-sealed-lineage-tool-extension
description: 봉인 단계가 입력으로 쓰는 도구(derive·prep)를 넓히자는 안이 오면 — 「다시 돌려 같음을 보임」은 content_id 로 불가, 새 도구가 기본 답; open.md append 는 남의 커밋에 쓸려 들어감
metadata:
  type: feedback
---
2026-11-14 P4a(trainset) 계약 회차에서 확인(코드로 다시 확인할 것):

1. 산출 content_id 는 resolved_config.yaml 을 포함하고 그 본문에 contract_version·tool_version·파라미터 전부(기본값 포함)가 실림 → 새 역할·파라미터·판 올림 뒤 다시 돌리면 **항목 바이트가 같아도 content_id 가 다름**. 승인하면 @approved 이동 → 하류 봉인 run 이 「낡음: 상류 판 변경」, 승인 안 하면 그 단계가 낡음·대기로 남음. 그래서 「다시 돌려 같음을 보임」 안은 성립하지 않음.
2. 하류가 실제로 쓰는지는 recipe consumes 와 **봉인 산출의 registry.json·blocklist.json `inputs`**(content_id 박힘)로 확인 — derive_bench_study 산출이 holdout_v01 의 id-registry-v01 inputs 에 있었음. prep(clean-marks)도 같은 처지.
3. 우회 장치 `[compat] compatible_from + commands`(spine `_compat_why`, 성분 중 contract_version·tool_version·source_digest 만 무시)가 있으나 D2-0475 글자를 어기고 D2-0418 계열 위험 → 추천은 새 도구 + 같은 판정 대조 시험(PB-09 방식).
4. 계획이 적은 입력 타입이 생산자 없는 초안일 수 있음(clean_qa_jsonl — prep 판 2 가 안 냄). config 주석의 「읽는 쪽」이 봉인 계보 도구를 가리키면 새 도구로 옮기는 제안이 필요.
5. open.md 에 Q2 를 append 하고 커밋 전에 동시 회차가 같은 파일을 커밋하면 **내 미커밋 줄이 남의 커밋에 쓸려 들어가고**, 그쪽이 같은 번호를 씀(Q2-168 충돌). 커밋 직전 `^## Q2-` 번호 중복을 세고 내 것만 max+1.

**How to apply:** 「봉인 단계 도구를 넓혀도 되나」 질문엔 먼저 1·2 를 실측해 답하고, append 한 공유 파일은 곧바로 커밋한다. 관련: [[feedback-parallel-teams-shared-files]], [[feedback-key-impact-analysis]], [[feedback-same-name-alias-is-wiring]]
