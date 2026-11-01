# 평가 문항 ↔ 학습 자료 겹침 대조(운영 스크립트)

계약: `docs/tools/ingest.md` §19.5·§22.5 · 하한: 설정 `holdout.eval_overlap_min_chars`(사람 결정 D2-0284 ①, 값 45 — `recipes/police/config/holdout.yaml`).

```
uv run --offline python -I scripts/ops/eval_overlap/overlap.py \
  --registry output/pbench/id-registry-eval-v0/<id 12자> --params <그 목록의 입력 꾸러미.json> \
  --output-root output --recipe recipes/police --out work/overlap/<이름> [--sources aihub_books,aihub_civil] [--workers 8] [--max-mem-gb 96]
```

- 최종 보존 후보(`--final-source`, 기본 `polqa_v1_heldout`) 적중의 겹친 가장 긴 연속 글자가 하한 미만이면 질문 틀로 보고 멈추지 않고 셈만, 하한 이상이면 끝 코드 3(멈춤 — 사람 확인).
- 읽는 것: 승인된 목록(registry 의 units)에 든 평가 문항, `<output>/_runs/register/<원천>/status.json` 이 가리키는 (나) 산출물의 text·qa 샤드(샤드 단위 스트리밍). **출력(`overlap_report.json`·`hits.jsonl`·`REPORT.md`)에는 문항 글·학습 글이 없음** — id·줄기 해시 앞 12자·길이·방법·최장 공통 글자 수만. 같은 입력 두 번이면 같은 바이트.
- 필요: 프로젝트 venv(표준 라이브러리 + zstandard 만 — numpy 없음, 폐쇄망에서 그대로 돎). 작업 디렉터리는 원천 데이터 밖. 자기 시험 `tools/ingest/tests/test_v17_overlap_dev.py`.
