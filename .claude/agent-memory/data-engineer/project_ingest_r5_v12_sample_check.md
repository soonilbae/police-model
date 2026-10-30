---
name: ingest-r5-v12-sample-check
description: ingest 계약 판 12 표본 점검 2026-10-29 — 판 11 대비 회귀 통과, 표식 독립 대조 일치, 글자 기준 9,829 재현, YiSang 잘림 파일별 편중(표본 대표성 없음), 승인 초안·precheck 통과
metadata:
  type: project
---

스크립트 work/ingest-r4/de2/ (regress12·nemo_check·oasst_check·think_check·script_check/full·fm_dup·ystem_all·draft·est/est2). 초안 work/ingest-r4/approval_draft.yaml(레시피 사본은 scratchpad r4/de2_recipe).
- 판 12 회귀: 바이트 바뀐 곳 = Nemotron 2467·oasst2 152·smoltalk2 54(+225 등록만 탈락)·YiSang-STEM 1 (모두 triage.flags 만). id 불변. ② dup_group 변화는 표본에 안 나타남(표본 dup 0) → 샤드 전수(FineMath 0·1·41) 로 v11 규칙 3·2·3 묶음 → v12 규칙 0 확인.
- YiSang-STEM 잘림 7,062 은 파일마다 2~2206 으로 편중(20~22번 파일 51%) → 표본(12번 파일 5건) 비율로 전체 외삽 금지.
- 승인 판정은 raw id 12자 + 같은 단계들 + 도구 소스; precheck-only 는 레시피 사본 config.local.yaml 에 `D2-0000@<id>` 로 확인(가짜 id 는 「출력 루트에 없다」로 거부).
- 큰 원천 시간 외삽 판 12: FW2 27,354s(직접 13,900) FW-Edu 17,550(8,400) FineMath 12,700(7,900~9,300) STEM 2,718(2,000) — 모두 상한 쪽 1.4~2.1배.
**Why:** 전체 실행 승인 직전 표본 점검. **How to apply:** 다음 판에서 같은 대조 재실행, 외삽은 판 12 이후도 상한으로 취급.
