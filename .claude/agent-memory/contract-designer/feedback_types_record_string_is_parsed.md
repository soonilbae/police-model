---
name: feedback-types-record-string-is-parsed
description: types.toml 의 record 문자열은 주석이 아니라 시험 오라클이 파싱하는 모양 정의다 — 키 하나를 더하면 pmodel-testing 의 QA 시험 수십 개가 즉시 깨진다
metadata:
  type: feedback
---

types.toml `[types.<타입>].record` 의 `{…}` 문자열은 `pmodel_testing/qa_oracle.py` 등이 **파싱해 필수 키 모양으로 쓴다**. 2026-10-16 qa_jsonl metadata 에 `origin_model` 을 더하자 test_contract_qa.py 의 좋은 fixture 가 키 없음으로 52개 실패했다(test-engineer 가 fixture·오라클을 곧바로 맞춤).

**Why:** 선언 한 줄이 계약 판 변경(생산자 contract_version 올림)이면서 시험 fixture 변경이기도 하다. 미리 알면 「선언 결함」이 아니라 「구현·시험 몫」으로 보고를 가를 수 있다.

**How to apply:** record 문자열·enums·kind_shape 를 고치기 전후로 `uv run --offline pytest packages/pmodel-testing -q` 를 돌려 실패를 원인별로 센다. 새 키는 「언제 값이 있나(⇔ 조건)」를 기존 검사 주석(예 qa_record.required_fields)에 적어 새 검사 이름을 만들지 않는다(새 이름은 postcheck ⊇ checks 시험과 구현을 함께 깸). 관련: [[v2-tool-contract-bump-mechanics]], [[feedback-concurrent-implementer-reads-draft]]
