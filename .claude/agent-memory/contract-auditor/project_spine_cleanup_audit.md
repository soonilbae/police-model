---
name: project-spine-cleanup-audit
description: 2026-10-24 spine 정리 회차(D2-0224) 계약 감사 지적 SR1~SR17 — SR1 pbench 판 2 가 content_id 를 바꿈(resolved_config 에 contract_version), SR2 _frame·typechecks 는 pbench↔derive 바이트 사본
metadata:
  type: project
---
2026-10-24 spine.md §5.18·pbench.md 판 2 초안·types blocklist 주석·vslice §A14.1 문단·장부 D2-0224 감사(코드 무변경 회차).

- SR1(높음) pbench 「추가만·같은 content_id」(§4.3.1·PB-19·D2-0224 ⑦) 거짓 — resolved_config.yaml 은 content_id 안이고 본문에 contract_version 1 → 판 2 면 pbench 산출물 4 + 하류 전부 바뀜. §5.18.0 「기존 산출물 그대로」와 충돌
- SR2(높음) `_frame.py`·`typechecks.py` 는 pbench↔derive 바이트 사본(test_shared_modules_identical) — §10 고정 몫·DERIVED_KINDS 를 pbench 만 못 바꿈, derive 소스 digest 영향 누락
- SR3(높음) 두 kind 밖 거부는 mix 만이 아니라 pbench 자기 postcheck(DERIVED_KINDS) 도 — PB-16~18 전체 실행이면 실패
- SR4(높음) SC-00 음성 대조 무력 — run_key·derivation_key 고정값(골든) 단언 시험이 없음
- SR5(중간) §5.18.0 「바뀌는 값 뿐」 과소 — 기존 상황 문제 코드·끝 코드 재배정, show 새 줄의 --json 여부 미정
- SR6(중간) class 표 겹침(error_type precheck vs environment)·여러 failures class 우선순위 없음
- SR7(중간) human class 에 eval sealed_access_denied — 「설정 파일에 적음」 안내가 틀림
- SR8(중간) pilot_pdf(언제나 표본) 도 approval 배선 → 「사람 승인 대기」 영구
- SR9(중간) sample_from_config 의 pdf textbook=2 는 두 run 합(1+1); config.yaml:227 「도구가 읽지 않음」 주석 낡게 됨
- SR10(중간) D2-0224 사람 질문이 open.md Q2 에 없음
- SR11~SR17(낮음) 수치 두 곳(spine §5.18.4↔pbench §10)·pdf2md 16→18·SC-06 음성·pdf2md 는 이미 engine_versions 넘김·장부 행 순서 0223/0222/0224·vslice 「SC-04~10」·precheck-only 승인 판정 미정
**How to apply:** 재감사는 SR 번호로. 다음 번호 SR18.
