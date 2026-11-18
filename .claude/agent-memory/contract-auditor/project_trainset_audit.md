---
name: project-trainset-audit
description: trainset 감사 — 계약 판 1 문안 GE144~GE171(2026-11-15) · 구현 회차 6 배선 GE172~GE185(2026-11-17), 다음 GE186
metadata:
  type: project
---

## 판 1 문안 감사 (2026-11-15) GE144~GE171
- 막음: GE144 금지 어휘 · GE145 역할 verifiers 겹침 · GE146 probes 사본 밖 · GE147 D2-0489 미반영 · GE148 smoke 630>600.
- 고쳐야 함 GE149~GE161, 권고 GE162~GE171. (대부분 회차 1~5 에서 처리 — 계약 §16 처리표)

## 구현 회차 6 배선 감사 (2026-11-17, 커밋 전 작업 트리) GE172~GE185 — 막음 없음
- 고쳐야 함: GE172 해석례 시트 run 이 관문 덩이 통째 → 판정 경로 적으면 시트 반드시 낡음, §5.9 「실행 순서로 피함」·§9.1⑥ 낡음 0 불성립 · GE173 D2-0520① 「일치분만 채택」↔ §5.9 해석례 판정자별 오류율(대응 설명 없음) · GE174 다섯 흐름 uses 에 holdout_v01 없음(spine 은 uses 폐포 검사 안 함 flows.py:75), 그 흐름들은 D2-0461 은퇴 v0 사슬 · GE175 §9 「원천별 단계 까닭」 사실 오류(`pmodel run --run`, D2-0414 run 별 계획 있음) · GE176 회차 6 장부 행 없음, per_rule_max 100·판정 파일 저장소 싣기 Q2 미등록.
- 권고: GE177 config 주석 「§10 추천」→ §11 · GE178 §9.1·§11 수치 복제(64·100·5%) · GE179 경계 재료 @approved vs 생성 도구 @v2 · GE180 규칙표 row_id 시트 독립(관문이 시트 content_id 안 봄) · GE181 늘 빈 산출 9(pref 8·civil rl) · GE182 「단계 3 과 간선 없음」 문구 · GE183 §8.4·§11 smoke 옛 식 · GE184 params 「잠정」·types.toml:663 T2 예외 · GE185 blocklist_gen 미배선 주석.
- ㉠ 확인: 파라미터 모델 12 run 실인스턴스 통과, TASK_SOURCES=config tasks, 판정 파일 sha fec6841b… 일치, 건조 시트 입력 content_id = 지금 승인 판. pmodel status --json 은 300초 안에 안 끝남(쓰지 말 것 — 스크립트로).
**How to apply:** 재감사는 GE172~176 먼저. 다음 번호 GE186.
