---
name: feedback-general-source-conversion-traps
description: 일반·안전 원천 변환·외부 벤치 차단 계약(2026-11-23 trainset §21·eval §34·mix §34)에서 확인한 숨은 함정 — mix 채우기 비례·대조 키 이름·계보 검사·eval compat·반입 실태
metadata:
  type: feedback
---

2026-11-23 D2-0647 ⑥⑦ 계약 회차에서 코드·실산출을 읽어 확인한 것.

1. **mix 일반 몫 채우기 = 045 먼저, 나머지는 해시 순서로 크기 비례**(`sftmix.py` take/levels, `GENERAL_FIRST_SOURCES`). 큰 원천(017 뉴스 독해 35.9만)이 상한 없으면 일반 몫 절반 가까이 먹음 → 공급 구성을 말하기 전에 채우기 코드를 읽고, 비율 상한이 필요하면 사람 값(Q2-238)으로.
2. **생산자 기록값 대조는 생산자 resolved_config 의 파라미터 이름 그대로 찾음**(`_producer_findings` pairs — 예 `knowledge_dialog_reference_loss`). 새 생산자 파라미터 이름을 config 잎 이름과 같게 지어야 대조가 걸림(다르면 조용히 건너뜀).
3. **mix `record.lineage` 는 text 계열 부모가 하나라도 있으면 모든 기록의 source_doc_id 를 그 부모에서 찾음** — 일부 기록만 지문을 가진 생산자(dolly)는 받는 쪽 규칙 고침이 필요(하위 타입에만).
4. **eval 에 명령을 더하면 소스 지문이 바뀌어 끝난 다른 명령 run(watchsuite 넷)이 낡음** — `[compat].commands` 에 그 명령을 더하면 contract_version 그대로도 호환(runner `_COMPAT_SKIP` 에 source_digest). 계약에 「끝난 run 이 있는 명령 전부 + 바이트 골든」을 적음.
5. **반입 실태(㉠ 2026-11-23)**: smoltalk2 승인 qa 는 전부 tulu 선호 쌍(지시학습 0) · SQuARe 수용 응답은 모두 민감 질문(비민감 질문엔 응답 없음) · Nemotron 위험 요청의 응답 라벨은 전부 모델 배심 · oasst2 최선 순위 잎 5,545 · dolly 지문은 qa 가 아니라 `-text` 문서(doc_ref). SQuARe·Nemotron graded 응답 글은 `prompt.options[0].text`, 라벨은 `answer.grades`.
6. sft_jsonl record 를 고치지 말고 **is_a 하위 타입**으로 — 같은 타입을 다른 회차(respgen)가 코드 작업 중이면 오라클·fixture 가 함께 흔들림. 받는 쪽은 mix `typechecks.IS_A` 사본 한 줄.

**How to apply:** 새 생산자를 mix 에 붙이는 계약 전에 ① 채우기 순서 ② 대조 pairs 이름 ③ 계보 검사 ④ 생산 도구의 끝난 명령 run(compat)을 차례로 grep. 관련 [[feedback-shared-type-claims-vs-tool-validators]] [[feedback-mix-respgen-wiring-hidden-blockers]] [[feedback-block-material-and-near-keys]]
