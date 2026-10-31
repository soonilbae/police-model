---
name: project-ingest-v16-qa-dialogue-mrc
description: ingest 판 16 묶음 B(json_qa_records·dialogue_records·mrc_paragraphs) — 실표본이 합성 fixture 가 못 본 것(민사 법령 14파일·151 표 ⑥)을 잡음, 행당 문서 여럿이면 text 부등식 깨짐, 지문 단위 셈은 기록이 아니라 단위, 합성 표본이 문서를 안 고르면 source_identity 가림
metadata:
  type: project
---

- 실제 corpus 가 `corpus/` 에 있다(읽기 전용) — 합성 fixture 로 통과시킨 뒤 곧바로 실표본을 돌려라. 민사 90,118 파일 중 14 는 `info.doc_id` 가 없고 `sentences` 가 목록이 아닌 글 하나(법령), 151 표 문항은 `answer_start` 가 `context + tbs[].table` 기준(§4.5 ⑥ — 016 기계에는 없던 것, 구현 전에는 tableqa 83% 가 span_relocate_failed).
- text 후검사의 QA 어댑터 부등식 「문서를 낸 레코드 + … ≤ 원천 레코드」는 행 하나가 문서를 여럿 내면(RAG 청크·대화 참조) 거짓으로 실패한다 — 새 어댑터는 이 부등식을 건너뛰고 census 의 「문서를 낸 행 수」 등식으로.
- measure `embedded_context_occurrences` 는 **지문 단위** 출현(문서 한 벌 = 1, 한 행에서 같은 문서는 한 번)이지 기록 수가 아니다 — `qa_context` 문서 수와의 차 = 접힌 사본 수.
- 합성 표본 `files:N` 이 문서가 없는 파일만 고르면 text 쪽 `metadata.source_identity` 같은 검사가 안 돌아 통과처럼 보인다 — 샘플에 드는 모든 파일이 문서를 내도록 fixture 를 짜고, 빈 지문 경로는 순수 함수 시험으로.
- 「실질 전체 표본」 거부 때문에 합성 시험은 미끼 파일을 하나 더 두거나(files:N<전체) 일부 파일을 지워 glob 당 파일이 둘 이상이 되게. glob 마다 파일이 하나 이상이어야 precheck 통과.
- sources.toml B 행은 점·배열 식별 경로·151 빈 id_fields·review/origin_parts 누락·run 주석 때문에 진짜 recipes/police 로 못 돌린다 → `tests/fixtures/v16_dev/recipe_b.py` 복사본 생성기가 고친다(공유 파일은 보고만).
- 한 파일=한 레코드 원천 `files:200` 은 읽은 행 <1000 이라 시간 예상이 항상 「믿기 어렵습니다」 — 예상이 필요하면 files:600.
- 후속(D2-0277): 국가기록물 접두 지시 규칙 = 출력 조건 글의 **첫 따옴표 접두**를 답(앞 공백 뗌)과 대조 — 전 원천 45,000 중 1,853 으로 스캔 기준선과 정확히 일치(조건 형태 8가지가 모두 따옴표 접두 11,435). 독립 재검사에서 「지시 줄에 따옴표가 있으면」 로 넓히면 민원 질문의 따옴표를 오탐 — 기록에 src.label_id 가 있는 국가기록물 QA 로 한정.
- 예/아니오 극성은 답이 「정답 : 그렇다」·「맞아요」·「응」 등 구어 어미로 시작해 네/예/아니 만으로는 절반이 free — 접두·꼬리표를 떼고 어휘(긍정 네·예·응·그래·그럼·그렇다·맞…, 부정 아니·아뇨·그렇지 않…)로 가르면 18,000 중 못 정한 227(스캔 옛 규칙 1,859).
- 합성 fixture 의 모든 갈래(따옴표 든 비-기록물 지시 등)를 실표본 전에 못 본다 — 실표본 후검사가 다시 잡으면 fixture 에 그 사례를 더하고 고친다.
