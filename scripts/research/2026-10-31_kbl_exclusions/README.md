# KBL 형법 변호사시험 2019·2020 중복 문항 제외 목록 (결정 근거 스크립트)

선언한 기록 제외 `record_exclusions`(ingest 계약 판 15 — `docs/tools/ingest.md` §21.1, 사람 결정 D2-0273)의 목록을 **만든 계산**입니다.
`recipes/police/sources.toml` 의 `bench_kbl` 원천 블록이 이 스크립트 출력(`record_exclusions.srcid.toml`)과 같은 글입니다(㉠ 2026-10-31 직접 대조 — 같음).

| 항목 | 내용 |
|---|---|
| 입력 | `corpus/eval/KBL/bar_exam/criminal/criminal{2019,2020}.json` (읽기만), `output/ingest/bench-kbl-qa/<id>/records/*.zst` (읽기만 — 실제 기록 id 대조) |
| 규칙 | 같은 위치의 두 문항이 질문·보기 글(공백 제거·NFC)이 같으면 한 쌍 — 정답이 다르면 `answer_conflict`(두 해 모두 제외), 같으면 `duplicate_item`(2020 쪽만 제외). 건수가 40쌍·33·7 이 아니면 멈춤(종료 3) |
| 산출 | `work/ingest-ga/excl/record_exclusions.toml`(id = 기록 id `qa:bench_kbl:<src_item_id>`) · `work/ingest-ga/excl/record_exclusions.srcid.toml`(id·pair = `src_item_id` 꼴 — 계약 문안·sources.toml 과 같은 꼴). `work/` 는 git 제외 |
| 결정성 | 입력이 같으면 출력 바이트가 같음(㉠ 2026-10-31 재실행 — 두 파일 바이트 같음) |
| 산출물 선택 | `output/ingest/bench-kbl-qa/` 에 산출물이 여럿이면 만든 시각 최신부터 보며 두 해 문항 80개가 다 있는 첫 것을 씀. 직접 고르려면 디렉터리를 인자로 줌 |

## 다시 만드는 명령 (저장소 뿌리에서)

```
ulimit -v 4000000; python3 -I scripts/research/2026-10-31_kbl_exclusions/build_exclusions.py [output/ingest/bench-kbl-qa/<id>]
```

원천이 바뀌지 않았다면 `work/ingest-ga/excl/record_exclusions.srcid.toml` 이 `sources.toml` 의 `record_exclusions = [ … ]` 블록과 글자 그대로 같아야 합니다.
