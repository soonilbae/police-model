---
name: feedback-run-end-screen-and-record-filters
description: 실행 끝 메시지·레코드 단위 거름(언어 등)·외삽 measure 를 계약할 때 — 문구 정본은 cli_ko [screen.run], spine 은 <도구>.sample 공용 규약으로 채움, ingest 운영 명령은 아직 shim, 거름은 「등록만」 확장이 types 를 안 건드림
metadata:
  type: feedback
---

2026-10-29 ingest 판 10(D2-0251)에서 겪음:

1. **실행 끝 문구는 도구 코드가 아니라 `cli_ko.toml [screen.run]`** 에 둔다(「문구를 코드에 두지 않음」). spine 이 도구 이름에 묶이지 않게 measure 공용 이름 규약(`<도구>.sample`·`<도구>.extrapolated_full`)과 파라미터(register_only)로 채운다. status.json 예약 키 `message` 는 있으나 아무도 안 읽음 — 거기 넣지 마라.
2. **ingest 는 아직 `[run].protocol` 이 없어 `pmodel run register` 가 `tool_protocol_missing`** — 운영자 문서의 완성된 명령은 shim(`uv run --offline python -m pmodel_ingest register --recipe recipes/police --source <키> --sample …`)으로 쓴다. ingest.md 의 `pmodel run …` 예는 미래 꼴.
3. **레코드 단위 거름(언어 등)은 「등록만」의 확장(기록을 내지 않고 장부 사유 + measure)** 이 types.toml(qa_jsonl exclude 닫힌 목록)·prep 계약을 건드리지 않아 싸다. 원천 표기가 다르면 config 값을 원천 표기 그대로 원천 키별로(대응표 금지), 언어 칸은 어댑터 표(모양별)가 정해 spine SOURCE_PASSTHROUGH 변경을 피한다. 대화는 경로 전 발화로 판정(잎만 보면 섞임).
4. **외삽 measure 는 단계별 비용 모델을 적어라**: raw 는 파일 전체 해시라 바이트 배율만, 메모리는 기저(첫 레코드 직전 고수위) + 늘어난 몫 × 배율. 남이 낸 과대 수치는 ㉢ — 산출물 measures.json 에서 직접 재계산해 ㉠ 으로 적었다.
5. dup_group 같은 키 결함을 고칠 때 kind 전부를 KIND_SHAPE 로 훑어 「후보 본문이 answer.* 밖에 있는 kind」(graded — prompt.options)만 고친다. choice 는 보존 누수 쪽 보수로 그대로 두는 판단을 명시.

**How to apply:** 끝 화면·표본·거름·외삽을 다시 계약할 때. 관련 [[feedback-sample-param-and-hf-adapters]], [[v2-tool-contract-bump-mechanics]], [[filter-value-single-home]].
