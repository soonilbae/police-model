---
name: d2-0506-wiring-audit
description: 2026-11-16 eval §20(표지 배선·실제 사건 적용 계약 문안, 커밋 전 작업트리 HEAD 7acd031) 감사 지적 EW1~EW16, 다음 EW17
metadata:
  type: project
---

2026-11-16 감사 — eval.md §18 고침·§20, recipe.yaml eval_item_forms·_check, flows research, config 주석, open.md Q2-131.

- EW1 높음: judgments_path·sha256 값 하나를 판마다 바꿔 적는 규칙 → 1판 formcheck·forms 단계가 「낡음: 설정 변경」, 1판 재실행은 judgments_mismatch(row_id 에 문항 지문) — 판별 키로 갈라야 함
- EW2 [compat].commands = evaluate 만 → C1·C2 코드 변경이 표지 두 단계를 낡게 함
- EW3 §20.8 cases 의 qa 역할이 기존 qa(many, forms 전용)와 겹침(spec 중복 금지) — §20.9 단일 참조는 consume_problems 거부
- EW4 「pmodel-verify 를 부름 — 사본 아님」 ↔ 설계 §2.3 규칙 1·trainset/qagen _vendor 사본, verifier_sha256 미기록
- EW5 requires case.verifier_known ↔ precheck cases.verifier_known, inputs.registry_purpose 이름≠뜻
- EW6 §20 설계 범위 결정 장부 행 없음(D2-0507 없음)
- EW7 실제 사건 묶음 「개발 중 반복 조회 가능」 — 선택에 쓰지 않음 문안 필요(사람 물음)
- EW8 50·50·100행 config 값 사본(§20.1·recipe 주석)
- EW9 우연 수준 0.128·0.228 은 288·281 분모 — 채점 분모면 0.129·0.229
- EW10 정답 잡음에 배상명령신청 7(+3) 빠짐
- EW11 §18 머리·§18.12 「읽는 도구 아직 없음」·§19 compat 문구 낡음
- EW12 §18.4 ↔ types.toml(sheet.json rows, key basis·layer, row_id 주석)
- EW13 Q2-131 닫힘 전파 안 됨(open.md 행 안 「열어 둠」, status.md:147, data-plan 905·956)
- EW14 장부 D2-0502 「T4·T5」(맞는 것 T5·T8), D2-0506 ② 「모두 사실」(빈 기초사실 3)
- EW15 시트 후보에서 contam dev_conflicts 5 제외 규칙 없음(1판 seed 0 실제 0건)
- EW16 승인 두 뜻 — evaluate 가 form_check 통과를 기계로 확인 안 함

재계산 스크립트는 /tmp/aud_e20(휘발). 수치 ㉠ 모두 일치(EW9·EW10 제외).
