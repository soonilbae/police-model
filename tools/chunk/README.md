# chunk — 조각(정제 문서의 학습 쪽 보기를 조각으로) · 파일럿 층화 표본

계약: [docs/design/generation-common.md](../../docs/design/generation-common.md) §G2 · 구현 메모 [docs/tools/chunk.md](../../docs/tools/chunk.md).

```
python -m pmodel_chunk {split|sample} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_chunk postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_chunk toolspec [--check|--write|--sync-copies]
```

- `split`: 정제 문서(+ marks) → 조각 `chunk-1`(법령·행정규칙 = 조 → 항 → 문단 → 줄 → 문장, 그 밖 = 문단 → 줄 → 문장. 표·코드 블록은 안 쪼갬). 조각이 문서 글을 빈틈·겹침 없이 덮음.
- `sample`: 원천마다 낸 조각들 → 층(원천 갈래)마다 `chunks_per_stratum` 개를 `sha256("pilot:<seed>:<id>")` 순으로 뽑고 opt/confirm 으로 나눔. 법령·행정규칙은 `metadata.src.소관부처명` 이 목록 안인 문서만.
- 시험: `python -m pytest tools/chunk/tests`(메인 .venv). 공용 사본(`_frame.py`·`prepview.py`·`_vendor/`)은 derive 와 바이트 같아야 함(`test_shared_modules_identical`).
