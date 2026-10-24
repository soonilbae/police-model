# prep — 정제(`clean`)

ingest `text_jsonl` 한 원천 + 보존 ID(`id_registry`, 필수 parent) → `clean_text_jsonl`. 계약: [`docs/tools/prep.md`](../../docs/tools/prep.md)(판 1), 공통 규약 [`docs/design/vertical-slice.md`](../../docs/design/vertical-slice.md).

판 1 이 하는 일: 상류 제외 사유 옮기기 · 괘선 표 정규화(규칙 판 `box-1`, 열 위치는 표시 폭) · PII 결정적 마스킹(규칙 판 `pii-1`, 표지 `[PII:<범주>]`) · 「미판정」 라벨(`U`·`unjudged`) · `page_spans = []`. 문서는 지우지 않는다(입력 = 출력).

```
python -m pmodel_prep clean --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_prep postcheck <output_dir>/prep/<이름>/<id12> [--out <output_dir>]   # 단독 재검사(개발용)
python -m pmodel_prep toolspec --check                                                   # [parameters]·사본 대조(개발용)
```

- `params.json` 은 spine 꾸러미 꼴 `{params, outputs: {clean: <이름>}, origin, recipe}`. 값은 config `clean.*`(도구는 config 를 읽지 않음).
- 여러 줄 칸 괘선 표는 바꾸지 않고 `kept.multiline_cell` 로 셈(D2-0189 ⑫ — 칸 안 줄 잇기는 판 2).
- 시험 손잡이: `PMODEL_PREP_BREAK=crash_after_shards:<n>`(재개 시험) — 켜진 실행은 `prep.test_knobs` 에 적힘.
- 재개: 샤드(문서 10,000)마다 `<output>/_partial/<key>/clean/` 에 쓰고 receipt 를 남김 — 같은 명령을 다시 돌리면 끝난 샤드를 건너뜀.
- 시험: `uv run --offline pytest -q tools/prep/tests`(합성 상류 `tests/vslice/make_upstream.py`).
