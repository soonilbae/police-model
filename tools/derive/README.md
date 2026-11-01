# derive — 규칙 파생: 평가 후보(`bench`)·학습 과제(`train`)

계약: [docs/tools/derive.md](../../docs/tools/derive.md)(판 1), 공통 규약 [docs/design/vertical-slice.md](../../docs/design/vertical-slice.md).

```
python -m pmodel_derive {bench|train} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_derive postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_derive toolspec [--check|--write|--sync-copies]   # --sync-copies 직후 `uv run --offline ruff format tools/derive/src` 한 번 더(생성 사본 포맷)
```

## 구현 메모(구현 A, 2026-10-23)

- 모듈: `tasks.py`(조문 번호 맞히기·판시사항 극성), `articles.py`·`typechecks.py`·`_frame.py`(pbench 와 바이트 같은 사본), `checks.py`, `cli.py`.
- 설계 범위 안의 결정: ① 판시사항 분절은 표지를 단 조각을 그대로 항목으로 셈(「[2] 가. …」의 「[2]」도 k 를 차지 — 표지만 남은 조각은 too_short) ② 판정 순서 multi_marker → (빈 조각) too_short → no_marker → too_short → answer_in_prompt ③ 조문 적격 사유 순서 no_title → deleted(빈 본문 포함) → duplicate_key → duplicate_title → generic_title → too_few_articles ④ bench 장부는 보존 단위가 아닌 항목을 먼저 not_held_out 으로, train 은 보존 단위를 먼저 held_out 으로 셈 ⑤ train 의 극성 보기도 같은 sha256 섞기 규칙 ⑥ `answer_not_in_prompt` 의 공백 정규화 = 공백 전부 지움 ⑦ 산출 이름 기본값 `<원천>-bench-candidates`·`<원천>-train`(레시피 outputs 가 우선).

## v1 에서 가져온 것 / 버린 것(D2-0054 — 읽은 것: dsm/pipeline/stages/s03_augment/_s03lib/derive.py)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 오답 보기를 코드가 고름(같은 문서의 다른 적격 조), 정답이 오답 풀에 들지 않게 | v1 실측: 규칙 오답이 LLM 오답보다 단서가 적음 |
| 가져옴 | 오답을 못 지으면 그 문항을 만들지 않음(적격 조 4 개 미만 → too_few_articles 로 셈) | 무작위 오답 금지(너무 쉬워짐) |
| 버림 | LLM 재서술·「사실은 프로그램이, 문장은 LLM 이」 갈래, 제목·내용 휴리스틱 정답, 계약 파일을 실행 때 읽기 | 판 1 은 원천 구조(헤딩·원천 표지)가 정답을 고정(원칙 9) |
