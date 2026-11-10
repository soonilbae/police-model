# mix — CPT 학습 데이터 조립(`cpt` → binidx)과 토큰 셈(`count` → token_census)

정제 문서(`clean_text_jsonl`, 여럿) + 파생 학습 과제(`training_jsonl`, 여럿·선택) + 보존 ID·차단목록·tokenizer_line → `binidx`(Megatron 색인 데이터 + `blend.json` + `docs.jsonl.zst`). 계약: [`docs/tools/mix.md`](../../docs/tools/mix.md)(판 1), 공통 규약 [`docs/design/vertical-slice.md`](../../docs/design/vertical-slice.md) §A8(토큰화).

판 1 이 하는 일: 제외 라벨·doc_role·시점 분리 보존 문서(`exclude_doc`) 거름 · 과제 평문화(`plain-1`)와 차단목록 파생 층 대조(`norm-1`, 빼고 셈 — 남은 적중 0 확인) · `tokenizers` 로 토큰화 + EOS · 데이터셋 = 입력 하나, 무게 = 토큰 몫.

```
python -m pmodel_mix cpt --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_mix count --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 판 4 — 토큰 셈(읽기만)
python -m pmodel_mix postcheck <output_dir>/mix/<이름>/<id12> [--out <output_dir>]
python -m pmodel_mix toolspec --check
```

- 의존: `tokenizers==0.23.2`(cpt·eval 의 train-hf 이미지와 같은 판 — precheck `tokenizer.probes_match` 가 판이 갈리면 막음).
- 사본·발췌: `tokline.py`(ckpt `tokline.py` 바이트 사본 — `tokenizer.line_recomputes`), `textcheck.py`(prep `textrules.py` 의 울타리·괘선 블록·PII 표지·방언 부분 발췌 — 입력 경계 검사, PII 탐지 재실행은 하지 않음). 같은지는 단위 시험이 본다.
- 문서 끝 토큰 = tokenizer audit 의 `doc_sep_id`(Qwen 계열 `<|endoftext|>`, 대화 끝 `eos_id` 와 따로 — D2-0189 ⑩), blend.json 에 적힘.
- 시험 손잡이: `PMODEL_MIX_BREAK=crash_after_chunks:<n>`(재개 시험) — 켜진 실행은 `mix.test_knobs` 에 적힘.
- 재개: 데이터셋 조각(문서 10,000)마다 `<output>/_partial/<key>/cpt/` 에 토큰 바이트와 receipt.
- 시험: `uv run --offline pytest -q tools/mix/tests`(이 기계 HF 캐시의 Qwen3.5-9B 토크나이저 파일만 씀 — 없으면 건너뜀, `PMODEL_TEST_TOKENIZER_DIR` 로 지정).

## `count` (판 4, D2-0416)

정제 문서(여럿)·marks·registry·tokenizer_line → `token_census`(`census.json` + `shards.jsonl.zst`). `mix cpt` 와 **같은 거름**(제외 라벨·config 제외 원천·doc_role·보존 문서·교차 정제 표시의 중복 비대표·평가 겹침·표 구간 제외)으로 남긴 글을 입력·원천별로 모델 토크나이저로 셈 — 학습 데이터는 쓰지 않음. 계약 `docs/tools/mix.md` §14.

- 입력 샤드마다 일꾼 프로세스(`num_workers`, 0 = 자동 ≤ 56)로 나눠 돎, 결과·열쇠는 일꾼 수와 무관. 샤드마다 receipt 를 디스크에 써 죽었다 이어서 가능.
- 표본: `--limit N`(입력마다 cpt 와 같은 순위 앞 N 문서) 먼저 → 전체. 레시피 단계 `token_census`(모델마다 한 run).
- 시험: `tests/test_census.py`(작은 가짜 입력·작은 토크나이저만 — 손 구현 정답·`mix cpt` 토큰 합·`checks.dataset_items` 와 대조, 음성 대조 사본은 slow).
