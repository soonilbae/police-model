---
name: feedback-tbw-wiring-lookups
description: 차단 목록·벤치 재료 배선(TB-w 2026-11-23)에서 헛디딘 조회 넷 — sources.toml 권리 칸 꼴, @v<N> 판 번호 찾기, 접힌 cf1 키의 새 잎, 영영 막힌 생산자를 blocklist_add 에 남기면 혼합도 막힘
metadata:
  type: feedback
---
1. **sources.toml 권리는 행 바로 아래 행위 이름 키**(`train = "deny"`, `evaluate = "allow"`) — `rights` 하위 표가 아님. 적히지 않은 행위 = deny(D2-0064 ④). 폐포 시험을 처음에 `row["rights"]` 로 써서 빈 집합 → 「하나도 안 잡힘」 단언을 함께 두어 바로 드러남.
2. **승인 판의 @v<N> 번호** = `output/<도구>/<이름>/_versions.jsonl` 에서 `pmodel show --json <도구>/<이름>@approved` 의 content_id 와 같은 줄. content_id 앞머리 `merkle:sha256:` 은 14자(슬라이스 틀리면 전부 0 으로 셈).
3. **cf1 선언에 이미 있는 키 아래 새 잎**(예 `sft.mix.general_source_caps.<원천>`)은 접혀서 시험 수정 없이 통과 — 주석만 갱신. 먼저 `grep` 으로 그 키가 「잎 전부 한 키」인지 확인.
4. **blocklist_add 에 생산 단계가 영영 막힌 산출을 남기면 혼합도 영영 막힘**(holdout_v01_gen → blocklist-gen-v01). 지시가 「기존 항목 유지」여도 계약 처분(eval.md §34.4 ① 「뺀다」)이 이기고, 폐포 시험에 「살아 있는 생산자 없으면 받지 않음」을 넣음.
5. mix 의 13 어절 시작 전 검사(benchov)는 sftmix 에서만 불림 — blend 에 ext 차단 목록을 줘도 bench_qa 요구가 생기지 않음(grep `OVB.findings`).

**How to apply:** 평가·차단 재료를 여러 단계에 같은 판으로 배선할 때. 관련 [[feedback-extra-blocklist-and-open-suites]] [[feedback-general-source-conversion-traps]] [[feedback-config-value-frozen-by-split-test]]
