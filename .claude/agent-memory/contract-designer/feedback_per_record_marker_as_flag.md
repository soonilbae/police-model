---
name: per-record-marker-as-flag
description: 기록마다 새 표시(라벨 출처·잘림·가림 등)를 더할 때 — record 문자열에 칸을 더하지 말고 닫힌 triage_flags 목록을 넓힌다; 판정자 집합을 점검 id 목록과 맞대 본다
metadata:
  type: feedback
---
ingest 판 12(2026-10-29)에서 Nemotron 라벨 출처를 「metadata 칸」으로 더하려다 멈춤: qa_oracle 의 record 파서는 `?` 선택 키를 모르고 `| null` 만 알아, 칸을 더하면 **모든** qa_jsonl 의 필수 키가 되고 이미 승인돼 그대로 쓰이는 판 7·8 산출물이 소비 도구(pbench)의 모양 검사에 걸린다. 닫힌 `enums.triage_flags` 확장은 옛 산출물도 통과 → 표식 아홉으로 처리.

**Why:** 선언 한 줄이 옛 승인 산출물 전부를 무효로 만드는 일을 막는다. 원천 원래 값은 metadata.src 에 이미 있음.
**How to apply:** 레코드 단위 표시는 먼저 flags 로. 표식 판정자는 원천 칸(예 reconstruction_id_if_redacted)을 먼저 찾고, 데이터 점검이 남긴 id 목록과 집합 동일을 스트리밍으로 확인(정규식은 원 스크립트에서 가져와 재현 — oasst2 39 = 반입 점검 SELF_FORBIDDEN). 내용 정규식 표식은 이름에 `_regex` 를 붙여 판정이 아님을 드러낸다. 관련 [[feedback-types-record-string-is-parsed]], [[feedback-rule-criteria-from-source-fields]].
