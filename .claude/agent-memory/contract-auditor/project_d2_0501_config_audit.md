---
name: d2-0501-config-audit
description: 2026-11-16 D2-0489·D2-0500·D2-0501 선언 반영(커밋 전 작업트리) 감사 지적 DC1~DC9·권고 R1~R8, 다음 번호 DC10
metadata:
  type: project
---

2026-11-16 감사 — sft/rl/holdout/eval/decision.yaml·data-plan §10·open.md·eval.md §18.10/18.12 반영분.

결함
- DC1 기출 먼저(polqa_first) 1판에서 「세 원천 묶음 Wilson 하한 ≥0.90」이 기출 50행만이면 오류 0 개 요구(49/50 → 0.895). 사람은 150행 중 7 이하로 승인(open.md Q2-173). eval.md §18.12 문단이 원인.
- DC2 「합 325행」은 과제 전체 case 5과제만 셀 때. eval.md §18.4(약 528줄) 「과제 전체 표지는 하위 과제마다 한 층」은 other 6과제 포함 → 355행.
- DC3 D2-0489 [5] 되새김 탐침 0.15·0.25·0.30·0.50 미반영(cpt.yaml:7 「0.15·0.30」).
- DC4 D2-0489 [2] 생성 벤치 사례 적용 꼴 30% — 선언 자리 없음, 값은 data-plan §10.3 에만.
- DC5 목록 밖 원천(yisang_stem_code·046·022·023·009·민원)의 「SFT 일반」 서술이 config.yaml:137~160·200, ingest.yaml tech_multisession_exception, data-plan §2·§3 에 남음.
- DC6 「general_sources: pending」 낡음: trainset.md:208, config-summary.md:814(자동 생성 재생성).
- DC7 data-plan §10.3 「현행」에 D2-0502(019 보존 몫 실제 사건 적용) 빠짐.
- DC8 이 반영 회차의 설계 범위 결정 장부 행 없음.
- DC9 magpie 「확인 뒤」 조건의 기록 자리 없음(sources.toml 은 이미 D2-0108 확정).

권고 R1 값 숫자 사본(rl.yaml 0.25 주석·data-plan §10·시험 주석 0.5) R2 polqa_subject_subscores 주석 뜻 덧붙임 R3 기권률 보고 키 자리(eval.required_report) R4 judgments_path 단일 쌍 vs 두 시트 R5 Q2-131 닫기 R6 D2-0118 ③ 잔재 R7 §10.2 mrc_boolean·choice R8 시험 파일 담당.

**How to apply:** 재감사가 DC 번호로 오면 바뀐 축만 본다. 새 지적은 DC10 부터.
