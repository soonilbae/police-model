# pmodel-ingest

원천 등록·해시·NFC·방언 v1 렌더·census·최소 triage. 설명·계약·근거는 [`docs/tools/ingest.md`](../../docs/tools/ingest.md).

**지금 저장소(P0)의 명령**(저장소 루트에서 그대로). `uv sync` 로 환경을 만들고 `cp pmodel.toml.example pmodel.toml` 로 경로 파일을
두었으면 `--corpus-dir`·`--out` 은 빼도 됩니다(pmodel.toml 의 `corpus_dir`·`output_dir`). 환경 `.venv/` 는 `uv sync` 가 만드므로
uv 가 필요합니다 — 만든 뒤에는 `uv run --offline python` 대신 `.venv/bin/python` 을 써도 같습니다. 첫 `uv sync` 는 네트워크가
필요하고(`uv sync --offline` 은 uv 캐시에 패키지가 이미 있을 때만), 폐쇄망용 오프라인 번들은 아직 없습니다.
이 문서에서 「판」은 꾸밈말을 붙여 씁니다 — 산출물 판 `v<N>`(한 이름 아래 순번), 계약 판 N(도구 출력 모양 판, manifest `contract_version`), 규칙 판 N(산출물 쓰기 규칙 판).

```bash
uv sync                                   # 저장소 루트에서(workspace member). 네트워크가 필요한 유일한 단계(캐시가 없으면)
# 레시피대로 등록(개발 shim — spine 실행기의 대역). --source 를 빼면 recipe.yaml register 의 run 중
#   config sources.use.<원천> 이 true 인 것 전부(지금 law·precedent·admrul·aihub_115·aihub_mrc016 — QA 원천은 qa_jsonl 도 냄). 꺼진 run 은 이유와 함께 건너뜀
uv run --offline python -m pmodel_ingest register --recipe recipes/police --source law
uv run --offline python -m pmodel_ingest register --recipe recipes/police --precheck-only   # 시작 전 검사만(status.json 안 바꿈)
# 같은 실행 다시 — 산출물의 resolved_config.yaml 을 그대로 준다(같은 내용이면 같은 content_id).
#   resolved_config.yaml 머리의 `# re-run: pmodel tool ingest register -c resolved_config.yaml` 은 spine 이 생긴 뒤의 명령이고
#   (지금은 없음), 지금 같은 일을 하는 명령이 바로 아래 줄입니다. 그 산출물의 logs/run_context.json 의 `re_run` 에도 이 명령이 있습니다.
uv run --offline python -m pmodel_ingest register --params output/ingest/law-text/<id>/resolved_config.yaml
uv run --offline python -m pmodel_ingest postcheck --artifact output/ingest/law-text/<id>   # 산출물 단독 재검사
uv run --offline python -m pmodel_ingest toolspec --check   # RegisterParams·errors.py·measures 뜻 사본 ↔ tool.toml
```

**정본 운영 명령은 `pmodel run register`**(판 17 — spine 이 레시피를 해석해 `register --params <꾸러미> --out --run-dir` 로 도구를 띄움). 위 도구 단독 명령(`python -m pmodel_ingest register …`)은 개발·검사용이고
같은 params 면 같은 `content_id`·`derivation_key` 를 냅니다(shim).

## 표본으로 먼저 돌리기(일반 분야 공개 데이터 13종)

큰 원천은 **전체를 돌리기 전에 언제나 표본으로 같은 명령을 끝까지** 돌려 봅니다(설계 원칙 10). 표본 실행은 원천 파일의 일부(`files:`·`fraction:`)
또는 파일마다 앞 몇 행(`rows:`)만 읽고, 검사는 전체 실행과 똑같이 합니다. 아래 값으로 원천마다 수 초~수십 초에 끝납니다(2026-10-29 이 기계 실측).
전체 실행은 표본 결과 보고를 사람이 보고 「진행」한 뒤에만 합니다. **운영 정본은 `pmodel run register --run <원천 키> --sample <꼴>`**, 아래 표는 같은 표본을 도구 단독 명령(shim)으로 돌리는 줄입니다(같은 params 면 같은 결과).

| 원천 키 | 이름 | 권하는 `--sample` | 명령(저장소 루트에서 그대로) |
|---|---|---|---|
| `hf_fineweb2_kor` | FineWeb-2 한국어 웹 문서 | `files:1,rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_fineweb2_kor --sample files:1,rows:2000` |
| `hf_finemath_4plus` | FineMath 4+ 수학 웹 문서 | `files:1,rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_finemath_4plus --sample files:1,rows:2000` |
| `hf_fineweb_edu_10bt` | FineWeb-Edu 영어 교육 웹 문서 | `files:1,rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_fineweb_edu_10bt --sample files:1,rows:2000` |
| `hf_stack_edu` | Stack-Edu 코드 메타데이터(등록만) | `files:1` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_stack_edu --sample files:1` |
| `hf_oasst2` | OpenAssistant 사람 대화 | `files:1` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_oasst2 --sample files:1` |
| `hf_dolly15k` | Dolly 15k 영어 지시 | `rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_dolly15k --sample rows:2000` |
| `hf_aya` | Aya 다국어 지시 | `rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_aya --sample rows:2000` |
| `hf_smoltalk2_qwen3` | SmolTalk2 대화·선호 쌍 | `rows:500` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_smoltalk2_qwen3 --sample rows:500` |
| `hf_yisang_hq` | YiSang 고품질(등록만) | `files:1` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_yisang_hq --sample files:1` |
| `hf_yisang_stem_code` | YiSang STEM·코드 한국어 추론 | `files:1,rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_yisang_stem_code --sample files:1,rows:2000` |
| `hf_magpie_ko_reasoning` | Magpie-Ko 한국어 추론 | `rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_magpie_ko_reasoning --sample rows:2000` |
| `hf_square` | SQuARe 민감 질문·응답 | `rows:500` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_square --sample rows:500` |
| `hf_nemotron_safety_ko` | Nemotron 안전 라벨 한국어 | `rows:2000` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source hf_nemotron_safety_ko --sample rows:2000` |

- **「이 예상은 표본이 작아 믿기 어렵습니다」(판 15, D2-0276)**: 표본에서 읽은 행이 1,000 미만이거나 변하는 몫(단계 시간 − 고정 몫)이 1초 미만이면 끝 화면 예상 줄 아래에 이 한 줄이 붙고 상태 파일 `run_estimate.reliable` 이 `false` 입니다(값은 숨기지 않음). 평가 자료 9행은 전체가 1분 안팎이라 늘 이 표시가 붙는 것이 정상입니다.
- 환산 실측 대조(2026-10-30, 이 기계, 권장 표본 → 끝 화면 예상 ÷ 전체 실측; **전체 실측은 13원천을 한꺼번에 돌린 시간이라 부하가 섞임**): oasst2 0.89 · smoltalk2 0.76 · yisang_stem_code 0.88 · KoBBQ(평가) 0.81 — ±30% 안. 
  **이 원천의 예상은 믿기 어려움 — 실측**: FineWeb-2 1.35(환산 19,513초 대 14,481초) · FineMath 1.50(10,353 대 6,908) · FineWeb-Edu 1.51(14,034 대 9,286) — 권장 표본에서 +35~51% 과대; magpie 0.69(47.8초 대 69.1초) · square 0.64(55.2 대 86.5) — 표본을 6배 키워도 환산이 약 50초로 같아 표본 크기가 아니라 부하가 섞인 전체 실측 쪽 문제로 보임(부하 없는 전체 실측 없음). 이 다섯은 끝 화면 예상을 참고로만 보세요(결정 D2-0276: 식을 더 고치지 않고 고정 표시).
- `--sample` 꼴: `files:<N>`(파일 N 개) · `fraction:<p>`(파일 비율, 0 초과 1 이하) · `rows:<M>`(모든 파일에서 앞 M 행) · `files:<N>,rows:<M>` · `fraction:<p>,rows:<M>`. oasst2 는 대화 나무가 끊기므로 `rows:` 를 받지 않습니다(`files:` 만).
- **표본 산출물은 다음 단계의 전체 실행의 입력이 될 수 없습니다**(같은 표본 꼴로 돌리는 다음 단계 표본의 입력은 됨 — [표본 잇기 규칙](../../docs/guides/사용자시나리오.md#표본으로-먼저--표본-잇기-규칙이-절이-정본-2026-10-31-d2-0290)) — 정제(prep) 같은 다음 단계를 전체로 돌리면 「입력이 표본」으로 멈춥니다. 표본과 전체 결과는 내용이 달라 서로 재사용되지 않습니다.
- 표본 실행의 기록은 `<output>/_runs/register/<원천 키>/status.sample.json`(전체 실행의 `status.json` 을 덮지 않음). 산출물은 같은 `<output>/ingest/<이름>/` 아래 따로 생깁니다.
- 실행 끝에 「표본 실행(꼴): 읽은 N / 전체 M 행 — 다음 단계 입력으로 못 씀」, 등록만 원천은 「등록만 — 문서·기록 0건」이 나옵니다(꼴은 정규형 — `rows:7,files:2` 로 쳐도 `files:2,rows:7`).
- 전체 실행 시간의 예상은 산출물 `measures.json` 의 `ingest.extrapolated_full`(시간만 — 계약 판 12 에서 메모리 예상을 뺌: 배율 × 단계 시간, 행 길이 보정)입니다.
  후검사·기동·사전 점검을 포함한 **실행 전체** 시간 예상은 표본 실행의 `status.sample.json` 에 `run_estimate`(wall_seconds)와 `timings`(`outside_stage_seconds` 등) 로 있고, 실행 끝에 「전체 실행 예상(표본에서 환산)」 한 줄로 나옵니다.
  시간은 청크 병렬 이득을 넣지 않은 선형 추정이라 상한 쪽입니다. 메모리는 예상하지 않습니다 — 실측은 산출물 measures 의 `ingest.peak_rss_mb`(한 프로세스 최대 RSS)입니다. 아래 「자원·시간」 표의 메모리는 2026-10-16 옛 원천을 따로 잰 프로세스 나무 PSS 합이라 자가 다르고, 일반 분야 13원천 행은 없습니다.
- **이 13개 원천은 「표본 전용」으로 잠겨 있습니다**(계약 판 11 — 사람 결정 D2-0254). 같은 명령에서 `--sample` 을 빼면 승인 값이 없는 한 `full_run_not_approved` 로 시작 전에 멈춥니다(종료코드 2).
  전체 실행은 ① 위 표본 실행 ② 끝 화면과 산출물을 사람에게 보고 ③ 사람이 「진행」을 정하면 결정 번호와 **그 표본의 원본 목록(raw) 산출물 id 앞 12자**를 이 기계의
  `recipes/police/config.local.yaml` 에 `sources.full_run_approval.<원천 키>: D2-NNNN@<id 12자>` 로 적고(예시: `recipes/police/config.local.yaml.example`, 배포 `config.yaml` 의 값은 null 그대로)
  ④ `--sample` 없이 다시 돌립니다. 승인한 뒤에 도구 코드·계약 판·그 원천의 설정(권리·언어 목록·색인)이 바뀌면 승인이 맞지 않으므로 표본부터 다시 돌립니다. 승인 값은 산출물 정체(캐시 키)에 들지 않습니다.
  승인할 표본은 두 조건을 만족해야 합니다(계약 판 12): ⓐ 부분만 본 표본이어야 합니다 — 고른 파일이 원천의 모든 파일이고 읽지 않은 행이 없는 「실질 전체 표본」(`fraction:1`, 모든 파일보다 큰 `rows:` 등)은 승인 근거가 아니고, 그런 꼴로 돌리는 것 자체가 전체 실행으로 보여 승인 값이 필요합니다.
  ⓑ 그 실행의 모든 단계(원본 목록·문서·기록)가 후검사를 통과해 산출물이 있어야 합니다 — 한 단계라도 후검사에서 실패했으면 표본을 다시 돌려 끝까지 통과시킵니다.
- 묶음(청크) 하나가 실패하면(원천 읽기 오류 `input_read_failed`, 쓰기 오류 `disk_full`·`output_not_writable`, id 모호함 `record_id_ambiguous`, 그 밖 `internal_error`) 아직 시작하지 않은 묶음은 취소하고 돌던 묶음은 끝내 영수증을 남긴 뒤 멈춥니다.
  어느 묶음인지는 `status.json`(표본 실행이면 `status.sample.json`) 의 `failed_chunk`(단계·묶음·원천 파일·레코드 위치·오류)와 `chunks`(전체·재사용·완료·취소 수)에 있고, 고친 뒤 같은 명령을 다시 돌리면 끝난 묶음은 건너뜁니다. 후검사에서 처음 난 읽기 오류는 묶음 밖이라 `failed_chunk` 없이 `message`·`traceback` 만 적힙니다.
- QA 기록의 표식(`triage.flags`) 아홉이 더해졌습니다: `prompt_redacted`·`think_truncated`·`last_turn_deleted`·`last_turn_review_rejected`·`forbidden_self_intro_regex`(oasst2 의 자기소개 정규식 적중 — 사실 서술도 걸림, 거를지는 정제 몫)와
  Nemotron 라벨 출처 `prompt_label_by_model`·`response_label_by_model`·`response_label_augmented`·`label_source_unknown`. 건수는 qa 산출물 `measures.json` 의 `ingest.qa_flag_counts`.
- 선호 쌍 글자 기준(`hf_smoltalk2_qwen3` 의 tulu 하위, 계약 판 12 §17.5): 언어 칸이 없어 프롬프트의 글자 중 한글·라틴(허용 언어 `kor`·`eng` 에서 유도)이 절반 이상일 때만 기록을 내고, 그 밖(글자 없음 포함)은 등록만 합니다.
  끝 화면의 「언어 거름 … 등록만」에 합쳐지고 자세한 셈은 `ingest.qa_language_script`(판정·글자 없음·기준 미달·낸 수)입니다. 라틴 글자를 쓰는 다른 언어는 가르지 못합니다.
- 언어 물려받기(`hf_smoltalk2_qwen3`): 언어 칸이 없는 하위(aya)는 첫 사용자 발화가 Aya 질문과 글자 그대로(NFC) 같으면 Aya 의 언어를 물려받아, 그 값 전부가 허용 언어 안일 때만 기록을 냅니다(일치가 없으면 등록만).
  끝 화면의 「언어 거름 — 허용 언어 밖이라 등록만: N건」이 그 수이고, 자세한 셈은 qa 산출물 `measures.json` 의 `ingest.qa_language_index` 입니다.

## AI Hub 문서 원천 넷·등록만 원천 둘·경찰 문서 셋(계약 판 14 묶음 A, ingest.md §19)

어댑터 `json_records`(문서 모양 셋 — 파일의 최상위 꼴과 첫 레코드 키로 `info_list_contents`·`array_text`·`paragraph_sentences` 를 고름, 표 밖이면 `input_schema_mismatch` 로 멈춤 —
표본 실행에서도 location 의 **모든 파일**의 머리를 훑음)·`register_files`(raw 만 — RLHF·114)는 원천 이름 없이 모양·파라미터로만 가릅니다. 문서는 방언 raw(원문 NFC 그대로)로 `text` 만 냅니다.
**`json_records` 는 표본 전용으로 잠겨 있습니다**(판 11 과 같은 장치, 사람 확인 대기 Q2-134 (마)): 표본 → 사람이 보고 → 「진행」(승인 값) 뒤에만 전체 실행. `register_files`(RLHF·114)는 잠금 밖입니다(D2-0275 ⑧ — 읽지 않고 등록만).
표본의 `files:`·`fraction:` 은 **location 의 glob 마다 따로** 적용합니다(glob 마다 경로 해시 순 앞 N, 최소 1 — 실제 고른 수는 raw 산출물 `ingest.sample.by_glob`). `rows:M` 은 고른 파일마다 앞 M 레코드(JSON 은 파일 전체를 파싱하므로 읽기 시간은 파일 크기에 비례 — 끝 화면의 「전체 실행 예상」은 읽기 몫을 바이트 비로, 문서 짓기 몫을 행 비로 따로 환산합니다).

| 원천 키 | 어댑터·모양 | 권하는 `--sample` | 명령(저장소 루트에서 그대로) |
|---|---|---|---|
| `aihub_121_corpus` | `json_records` · `info_list_contents` | `files:20,rows:150` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source aihub_121_corpus --sample files:20,rows:150` |
| `aihub_pes2o` | `json_records` · `array_text` | `files:2,rows:500` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source aihub_pes2o --sample files:2,rows:500` |
| `aihub_gutenberg` | `json_records` · `array_text` | `files:3,rows:20` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source aihub_gutenberg --sample files:3,rows:20` |
| `aihub_books` | `json_records` · `paragraph_sentences` | `files:12,rows:100` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source aihub_books --sample files:12,rows:100` |
| `aihub_rlhf` | `register_files`(등록만) | `files:1` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source aihub_rlhf --sample files:1` |
| `aihub_114` | `register_files`(등록만) | `files:200` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source aihub_114 --sample files:200` |
| `police_whitepaper` | `police_pdf`(등록만) | `files:3` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source police_whitepaper --sample files:3` |
| `police_offense_directive` | `police_pdf`(등록만) | `files:3` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source police_offense_directive --sample files:3` |
| `police_journal` | `police_pdf`(등록만) | `files:10` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source police_journal --sample files:10` |

- RLHF 는 location 이 단일 파일 glob 넷 + 디렉터리 glob 둘이라 glob 마다 N 개를 고르면 `files:4` 는 10/10 파일(실질 전체 표본 → 승인 값 필요)입니다. `files:1`(6/10) 또는 `files:2`(8/10)를 쓰세요.
- 121: 증강 유형(`config replay.augmentation_types_allowed`, 추천 `["None"]`) 밖 파일은 **등록만**(raw `register_only`) — 표본에 원본이 적게 잡히는 것이 정상입니다. 파일 이름 증강 번호(`XXnn-AA-BB.json` 의 AA)와 `dataset_info.augmentation_type` 이 다르면 그 파일은 읽지 못한 것으로 셉니다.
  위키문헌 판결 제목(사건번호 꼴) 문서는 문서로 내지 않고(`records_without_output`, 셈은 text 산출물 `logs/render_stats.json` 의 `title_case_excluded`).
- 구매도서: 번호 묶음 문단 중 **이 실행이 등록한** `unscramble` 파일에 같은 글이 있는 문단은 문서로 내지 않고 장부 `ingest.ledger.records_excluded.duplicate_record` 로 셉니다(표본이면 고른 파일·읽은 행끼리만 맞춰 봄).
- 같은 id 가 겹치는 말뭉치(구텐베르크 등)는 원천 순서로 둘째부터 `:2`… 접미사(`ingest.doc_id_collisions_resolved`).

## AI Hub QA·RAG·기록물·대화·MRC 열한 원천(계약 판 16 묶음 B, ingest.md §19)

어댑터 셋: `json_qa_records`(QA 모양 여덟 — 민사·회의록·민원 상담·요약·RAG 청크·국가기록물 말뭉치/QA/유해질의, 회의 메타와 초안 txt 는 등록만)·`dialogue_records`(기술과학 멀티세션·지식검색·공감형 대화)·
`mrc_paragraphs`(금융·법률 MRC 151 — `mrc016`·`news_mrc` 와 같은 읽기, 표 문항은 `context` + `tbs[].table` 기준). 원천 이름을 코드에 두지 않고 파일의 최상위 꼴 + 레코드 키 + 경로·파일 이름 규칙 + 파라미터로만 가릅니다.
셋 모두 raw·text·qa 를 내고(지문이 없는 원천의 text 는 빈 산출물), **표본 전용으로 잠겨 있습니다**(판 11 과 같은 장치 — 표본 → 사람이 보고 → 「진행」 승인 값 뒤에만 전체 실행).
표본의 `files:`·`fraction:` 은 location 의 glob 마다 따로 적용하고, 표본 실행에서도 location 의 **모든 파일**의 머리를 훑어 모양이 표 밖이면 `input_schema_mismatch` 로 멈춥니다.

이 열한 run 은 진짜 `recipes/police` 에 풀려 있습니다(계약 D2-0277 — 승인 대기: 표본 → 사람이 보고 → 「진행」).

| 원천 키 | 어댑터·모양 | 권하는 `--sample` | 실표본 결과(2026-10-30, 이 기계) |
|---|---|---|---|
| `aihub_civil` | `json_qa_records` · 민사(instruction_sentences) | `files:200` | 200파일/90,118 → 기록 200·지문 200 |
| `aihub_mrc151` | `mrc_paragraphs` | `files:3,rows:300` | 6파일/10, 1,800행/59,186 → 기록 6,364·지문 1,800 (표 문항 3,000 모두 구간 확인) |
| `aihub_rag` | `json_qa_records` · RAG 청크(chunk_qa) | `files:3,rows:200` | 3파일/119, 600행 → 기록 49,224·청크 12,306 |
| `aihub_tech_multisession` | `dialogue_records` · session_dialog | `files:200` | 200파일/54,049 → 대화 200·참조 문서 941(출현 962 — 같은 문서 한 벌로 접음 21) |
| `aihub_assembly` | `json_qa_records` · 회의록(meeting_qa) | `files:200` | LAB 200 + SLAB 200(등록만) /51,460 → 기록 200·지문 200 |
| `aihub_civil_complaint` | `json_qa_records` · 상담(consultation_instructions) | `files:200` | 600파일(glob 셋 × 200)/119,182 → 기록 600·상담 문서 580 |
| `aihub_public_complaint` | 같음 | `files:200` | 600파일/112,234 → 기록 600·상담 문서 583 |
| `aihub_summary_report` | `json_qa_records` · 요약(report_summaries) | `files:200` | 200파일/165,071 → 기록 400(summary1 200·summary2 105·summary3 95)·지문 200 |
| `aihub_knowledge_dialog` | `dialogue_records` · flat_utterances | `files:200` | 400파일(TL·VL × 200)/16,449 → 대화 400 |
| `aihub_empathy_dialog` | 같음 | `files:200` | 400파일/28,638 → 대화 400 |
| `aihub_national_archives` | `json_qa_records` · 말뭉치·QA·유해질의 | `files:5,rows:200` | 19파일/51,731(glob 다섯 × ≤5) → 기록 805·문서 805, 초안 txt 5 등록만 |

- 명령: `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source <키> --sample <표본>`.
- 한 파일이 한 레코드인 원천(민사·멀티세션·회의록·요약·지식·공감 대화)은 읽은 행이 1,000 개를 넘어야 끝 화면 시간 예상을 믿을 수 있습니다(위 권장 표본은 200~600행이라 「믿기 어렵습니다」가 붙음).
  시간 예상이 필요하면 `files:600`(지식·공감은 `files:600` = 1,200행)처럼 키우세요. 정확성 확인용이면 위 권장 표본으로 충분합니다.
- 문서 id 의 주인: 같은 키(상담 `기관:상담번호`·판결문 `doc_id`·기술 참조 `documentID` …)를 여러 행이 가리키면 **본문이 같으면 한 벌**(첫 출현 행이 씀), 본문이 다르면 둘째부터 `:2`… 접미사.
- 민사 법령 14파일은 `info.doc_id` 가 없고 문장 목록이 글 하나라서 법령 이름(`statute_name`)을 문서 키로, 글 하나를 그대로 문서로 냅니다.
- 상담 본문의 `_x000D_` 는 줄바꿈으로, 마스킹 태그 오타(`<NANE>` 등 여섯)는 바른 태그로 바꾸고 바꾼 횟수는 text 산출물 `logs/render_stats.json` 에 셉니다.
- 지식검색 대화의 참조문은 config `qa.knowledge_dialog_reference_text`(`include` | `exclude_until_rights_confirmed`)를 `reference_text` 로 받아 `include` 일 때만 발화의 `refs[].text` 로 싣습니다(문서로 내지 않음). `reference_date`(엑셀 일련번호)는 ISO 날짜로 바꿔 `metadata.src.reference_dates` 에.
- 국가기록물: 예/아니오 과제 파일의 답에서 지시가 건 출력 접두(「답변 : 」 류)와 「정답 :」·「답변 :」 꼬리표를 뗀 첫 말이 긍정(네·예·응·그래·그럼·물론·그렇다·맞아 …)이면 `boolean`(yes), 부정(아니·아뇨·아닙니다·그렇지 않 …)이면 no,
  못 정하면 `free` 로 싣고 원래 과제 이름을 `metadata.src.task` 에 남깁니다(전 원천 18,000 중 못 정한 것 107 ㉠ — 스캔의 옛 규칙은 1,859). 출력 조건이 따옴표 접두를 걸었는데 답이 그 접두(첫 따옴표)로 시작하지 않으면 표식 `output_prefix_unmet`(표시만 —
  45,000 중 1,853 ㉠ = 스캔 기준선과 같음). 초안 txt 는 하위 `harmful_draft` 로 등록만(`out_of_scope_subsets`).
- 요약·레포트: 원천에 지시 글이 없어 `prompt.instruction` 은 비어 있고(하위 summary1~3 이 과제 종류), 지문이 풀린 요약은 질문·지시가 없어도 `prompt_missing` 이 아닙니다.
- 회의록: `context_summary`·`context_learn` 은 기록으로도 `metadata.src` 로도 옮기지 않고 글자 수만 text 산출물 `ingest.unrendered_source_chars` 에 셉니다.
- 151: 표 문항(`tableqa`)의 `answer_start` 는 `context` 뒤에 표 HTML 을 이어 붙인 문자열 기준이라(§4.5 ⑥) 지문 문서 본문도 그 문자열을 렌더한 것입니다. 표본에서 `span_relocate_failed` 가 0 건인지 보세요.
- RAG 전체(점검 로그 `work/ingest-n/de/prof_aihub_rag.json`(저장소 밖 — 이 기계만) ㉡ 의 248,032행 → QA 3,276,232건)는 qa 병합이 기록을 메모리에 모읍니다(표본 49,224건에서 qa 단계 최대 RSS 0.85 GB ㉠, 이 기계 503 GB).

## 법령·판례·AI Hub 라벨형·학술·경찰 문서 열네 원천의 권장 표본과 걸리는 시간(2026-10-31)

위 표에 없던 원천입니다. 전체 실행 전에 이 표본을 먼저 돌려 끝 화면과 산출물을 보세요(원칙 10).
정본 명령은 `pmodel run register --run <원천 키> --sample <꼴>` 입니다(shim 줄도 같은 결과: `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source <키> --sample <꼴>`).

| 원천 키 | 무엇 | 어댑터 | 권하는 `--sample` | 걸린 시간(초) |
|---|---|---|---|---|
| `law` | 국가법령 현행 법령(파일당 1 법령, 5,628파일) | `law` | `files:20` | 5 |
| `admrul` | 행정규칙 현행+연혁(+첨부 파일 색인) | `admrul` | `files:20` | 138 |
| `precedent` | 판례(HF parquet) | `precedent` | `files:1` | 85 |
| `aihub_115` | 판례 분석 상황별(쟁점·질의회신 QA, SbL 원문) | `p115` | `files:200` | 81 |
| `aihub_criminal` | 형사법 사전학습·지시 | `aihub_criminal` | `files:200` | 80 |
| `aihub_admin` | 행정법 사전학습·지시 | `aihub_admin` | `files:200` | 78 |
| `aihub_019` | 법률·규정 텍스트 분석(판결서·약관) | `p019` | `files:200` | 23 |
| `aihub_trustbench` | 언어모델 신뢰성 벤치마크 | `trustbench` | `files:200` | 88 |
| `aihub_mrc016` | 행정 문서 기계독해 | `mrc016` | `files:1` | 592 |
| `aihub_news_mrc` | 뉴스 기사 기계독해 | `news_mrc` | `files:1` | 27 |
| `kci` | 학술논문 PDF 메타(등록·메타 조인) | `kci_meta` | `files:20` | 90 |
| `police_manual` | 경찰 업무 매뉴얼 PDF(등록만) | `police_pdf` | `files:20` | 3 |
| `police_textbook` | 경찰대학 교재 PDF(등록만) | `police_pdf` | `files:3` | 3 |
| `police_investigation_textbook` | 수사 교재 PDF(등록만) | `police_pdf` | `files:1` | 2 |

- 시간 = `pmodel run register --run <키> --sample <꼴>` 한 번의 **벽시계 전체**(uv 기동·사전 점검·후검사 포함, 네트워크 차단 `unshare -rn`, 이 기계 2026-10-31, 한 번 잼). 출처: law 는 ㉠ 이번에 직접 잼(별도 출력 `work/ad1_law/output`(저장소 밖 — 이 기계만) — 20/5,628파일, 읽은 20행),
  나머지 13개는 ㉡ 재현 담당이 깨끗한 사본에서 잰 값을 읽은 것 — 직접 확인 `work/repro-p1/compare/batch_results3.txt`(저장소 밖 — 이 기계만). 부하에 따라 달라지므로 대략의 감으로만 쓰세요(같은 기계에서도 ±수십 %).
- 이 표에서 `aihub_mrc016 files:1` 이 가장 오래 걸립니다(592초, 약 10분). 그 이유는 재 보지 않았습니다.
- 끝 화면의 「전체 실행 예상」은 읽은 행이 1,000 미만이면 「믿기 어렵습니다」가 붙습니다(법령 20파일 표본은 읽은 20행이라 늘 그렇고, 예상 값 약 545초는 참고만 — 전체 실측 없음).
- PDF 원천 넷(`kci`·경찰 셋)의 변환은 이 단계가 아니라 `convert_pdf`(pdf2md)입니다 — 여기서는 PDF 를 등록하고 메타를 붙입니다(`police_pdf`·`kci_meta`).

## 실행 규약·승인 기록·설정 파일(계약 판 17, ingest.md §22)

- 정본 명령은 `pmodel run register`(spine 이 `register --params <꾸러미> --out --run-dir` 로 띄움 — `[run].protocol = 1`). `--recipe … --source …` shim 도 남아 있고 같은 params 면 같은 산출물(`content_id`·`derivation_key`)입니다.
- run 디렉터리(shim 은 `output/_runs/register/<원천>/`)에 `status.json`(표본은 `status.sample.json`)과 덧붙이기 전용 `by_key.jsonl` 이 있습니다. 같은 내용의 표본을 코드가 바뀐 뒤 다시 돌리면 산출물·manifest 는 그대로(옛 캐시 키)이고 `by_key.jsonl` 에 새 키 줄이 붙어, 사람이 적은 승인 값(`D2-NNNN@<표본 raw id 12자>`)이 그대로 통과합니다.
- 설정은 `config.yaml`(공통) + `config/*.yaml`(단계별, 이름 순) + `config.local.yaml`(덮음)을 합쳐 읽습니다. 같은 키가 두 파일에 있으면 시작하지 않습니다(`config_duplicate_key`).
- 켜지 않은 채 두는 새 파라미터 셋(기본값 = 지금 동작): `empty_message = drop`(기술 멀티세션의 빈 발화만 건너뜀), `title_case_scope = court_only`(위키문헌 판결 제목 거름에서 헌재 결정 제외), `drop_duplicate_records = true`(151 의 내용이 같은 둘째 이후 레코드를 `duplicate_record` 로 뺌) — 켜는 것은 사람 결정입니다.
- 평가 문항 ↔ 학습 자료 겹침 대조는 `scripts/ops/eval_overlap/`(하한 = 설정 `holdout.eval_overlap_min_chars`, 프로젝트 venv 로 돎 — numpy 불필요)입니다.

## 평가 자료 9행(경찰시험 기출 두 행 + 외부 벤치 7) — 어댑터 `bench_items`(계약 판 13)

시험 문항을 반입한 원천입니다(학습 재료가 아님 — 권리 train = deny). 어댑터가 원천 이름 없이 **파일의 열 집합**으로 모양(일곱 가지)을 고르고, 문항 파일은 json·jsonl·parquet 입니다.
기출 JSON 은 파이썬식 삼중 따옴표가 섞여 엄밀한 JSON 이 아니라 이 어댑터만 그 한 가지를 고쳐 읽고(원본은 그대로, 고친 파일·글 수는 `ingest.json_repairs`), 시험지·정답 PDF 는 원본 목록에만 등록합니다(문항 0).
**표본 전용 잠금은 걸지 않았습니다**(전체가 수 초~수십 초 — 그래도 표본 → 사람이 보고 → 「진행」). **경찰시험 2026 시행분(`polqa_v1_heldout`)은 최종 보존 후보라 문항 글을 화면·보고서에 싣지 않고 수·id·해시만 봅니다.**

| 원천 키 | 권하는 `--sample` | 명령(저장소 루트에서 그대로) |
|---|---|---|
| `polqa_v1` | `files:2,rows:20` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source polqa_v1 --sample files:2,rows:20` |
| `polqa_v1_heldout` | `files:2,rows:20` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source polqa_v1_heldout --sample files:2,rows:20` |
| `bench_kbl` | `files:4,rows:20` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_kbl --sample files:4,rows:20` |
| `bench_kcl` | `rows:50` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_kcl --sample rows:50` |
| `bench_kobbq` | `rows:50` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_kobbq --sample rows:50` |
| `bench_kosimpleqa` | `rows:50` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_kosimpleqa --sample rows:50` |
| `bench_kmmlu_redux` | `rows:50` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_kmmlu_redux --sample rows:50` |
| `bench_kmmlu_pro` | `rows:50` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_kmmlu_pro --sample rows:50` |
| `bench_koifeval` | `rows:50` | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source bench_koifeval --sample rows:50` |

- 산출물은 raw(원본 목록)·text(지문 문서 — 지문 열이 없는 원천은 빈 산출물)·qa(문항 기록). 문항 하나 = 기록 하나(보기 고르기는 `kind = choice`, 정답 위치가 보기 글자에 없으면 `answer_not_in_options` 로 제외 표시).
- 전체 크기(㉠ 2026-10-30 이 기계 실측, 임시 폴더 전체 실행): 문항 92,675·지문 문서 기출 342+82·KBL 288·KoBBQ 78,848. KoBBQ 가 가장 커서 약 70초·상주 메모리 약 2.2 GB(사후 검사가 원천을 독립 사본으로 다시 읽음).
- 평가용 목록(보존 ID)은 pbench `ids` 가 이 기록을 받아 `id-registry-eval-v0` 로 고정합니다(`docs/tools/pbench.md` §16).

## 결과를 볼 곳

| 무엇 | 어디 |
|---|---|
| 산출물 | `<output>/ingest/<이름>/<content_id 앞 12자>/` — 이름은 recipe `outputs`(예 `law-raw`·`law-text`) |
| 마지막 실행이 쓰거나 재사용한 산출물 | `<output>/_runs/register/<원천>/status.json` 의 `raw`·`text`·`qa` 경로(그 run 에서 생기는 역할만 — `qa` 는 QA 원천만, 계약 판 5) |
| 산출물 판 번호 | 그 이름 디렉터리의 `_versions.jsonl`. 가장 큰 `version` = **가장 나중에 처음 생긴 내용**(마지막 실행과 다를 수 있음 — 값을 바꿨다 되돌려 다시 돌리면 옛 산출물을 재사용). 번호는 다시 쓰지 않음(은퇴한 판의 번호도 남음) |
| 건수·글자 수·제외 사유 | 산출물의 `measures.json`(이름의 뜻은 `logs/measures_meaning.json` — tool.toml `[measures]` 주석의 사본). `null` = 재지 않음, `0` = 쟀더니 0 |
| 성공·실패 | `<output>/_runs/register/<원천>/status.json` — `state`·`error_type`·`failures`·`recovery`. 마지막 **실제 실행**의 기록(`--precheck-only` 는 바꾸지 않음) |
| 무엇으로 어떻게 돌았나 | 산출물의 `resolved_config.yaml`(해석된 값 — 정체성에 듦)·`logs/run_context.json`(실제 명령 줄·레시피 sha·경로와 출처·재실행 명령 — 정체성 밖) |
| 렌더 세부 계수 | text 산출물의 `logs/render_stats.json` |

종료코드: precheck 실패 2, 실행·postcheck 실패 1, 성공 0. 같은 명령을 다시 돌리면 같은 결과가 있으면 재사용하고
(precheck 가 「재사용될 것」으로 미리 알림), 중단된 실행은 끝난 청크(`<output>/_partial/<derivation_key>/`)부터 이어서 합니다.

## 낡은 산출물 은퇴(옮기기)

은퇴 = `<id>/` 를 `output/_retired/ingest/<이름>/` 로 **옮기는** 것이고 최종 삭제는 사람이 따로 합니다(설계 §6.3·§7, D2-0071 ⑤).

1. `status.json`(지금 쓰는 것)과 `_versions.jsonl`(번호)로 은퇴할 판의 `<id>` 디렉터리를 고릅니다.
2. 점검: `uv run --offline python -m pmodel_core.retire output/ingest/<이름>/<id>` — 끝 코드 0 = 옮겨도 계보가 안 끊김(통과) · 1 = 막힘(자식 있음 — 자식부터 은퇴. 대상 없음·manifest 를 읽지 못함도 1, 화면의 「막힘 —」 뒤 사유를 봄) · 2 = 입력 오류(인자·output 위치) · 3 = 이미 은퇴됨(옮길 것 없음 — 장부 줄만 남았거나 `_retired/` 안의 경로를 줌) · 4 = 지금 쓰는 산출물(`status.json` 이 가리킴 — 옮기지 않음. 사람이 정말 빼기로 했을 때만 `--allow-current` 를 붙여 다시 점검). `--allow-current` 로 다시 점검해 끝 코드 0 이면 ③ 처럼 옮기고, 그 원천을 다시 쓸 때는 같은 register 를 다시 돌려 새로 만듭니다(그대로 두면 `status.json` 이 옮긴 자리를 가리킨 채 남음).
   그래서 **qa → text → raw 순서**(자식부터, 부모를 나중에)로 점검·이동합니다.
3. 점검이 통과(끝 코드 0)한 `<id>/` 만 옮깁니다: `mkdir -p output/_retired/ingest/<이름> && mv output/ingest/<이름>/<id> output/_retired/ingest/<이름>/`.
   `_versions.jsonl` 의 줄은 지우지 않습니다.

## 자원·시간(2026-10-16 이 기계에서 잰 것 — 계약 판 6·규칙 판 6 재생성)

CPU 전용(GPU 없음), 네트워크 없음, 기본 워커 16(= min(16, CPU 수)). 디스크는 텍스트 원천 크기의 약 3배 여유를 precheck 가 요구합니다(첨부는 복사하지 않음).
「메모리」 = 실행 중 프로세스 나무(본 프로세스 + 워커) PSS 합의 최댓값 — 산출물 measure `ingest.peak_rss_mb`(한 프로세스 최대)와 다른 자이고 이 표에 일반 분야 13원천 행은 없습니다(1초마다 잼 — 측정 스크립트는 `scripts/research/2026-10-16_ingest_regen6/` 로 옮길 예정, 회차 4), 괄호 안은 가장 큰 프로세스 하나의 최대 RSS(`/usr/bin/time -v`).

| 원천 | 새로 만들 때 시간 | 메모리(워커 16) | 워커 4 로 줄이면 | 캐시 재사용 실행 |
|---|---|---|---|---|
| law | 1분 53초 | 1.9 GB (1.2 GB) | — | 0.6초 |
| precedent | 3분 15초 | 18.9 GB (0.8 GB) | 6.0 GB, 3분 46초 | 0.8초 |
| admrul(+첨부) | 6분 38초 | 3.4 GB (3.3 GB) | — | 2.1초 |
| aihub_115 | 8분 46초 | 5.8 GB (5.7 GB) | — | 11초 |
| aihub_mrc016 | 12분 57초 | 16.5 GB (16.2 GB) | 16.5 GB, 12분 56초(줄지 않음) | 0.4초 |

**메모리가 모자랄 때**: 판례(precedent)는 워커마다 parquet 묶음을 들고 있어 메모리가 워커 수에 비례합니다 — 메모리 20 GB 미만이면
`--workers 4` 로 줄입니다(결과 content_id 는 같음, 위 표에서 확인 — 예: `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source precedent --workers 4`). **016(aihub_mrc016)은 워커를 줄여도 줄지 않습니다** — QA 37만 기록의
id 겹침·중복 판정을 본 프로세스 메모리에서 한 번에 하므로, 메모리 20 GB 이상(잰 최댓값 16.5 GB + OS 여유) 기계에서 돌립니다. 그보다 작은 기계에서는 이 원천을 뺄 수 있습니다 — 끄는 자리는 `recipes/police/config.yaml` 의 `sources.use.aihub_mrc016`(바꾸려면 config.local.yaml 에 적음), 빼면 016 의 QA 기록과 지문 문서가 없습니다(빼는 것은 사람 결정).
캐시 재사용 실행(같은 키)은 위 표의 마지막 칸 — aihub_115 는 시작 전 검사가 원천 파일 형식 머리를 읽느라 10초 남짓 걸립니다.
도구 코드가 바뀐 뒤 다시 만든 산출물이 이미 있던 같은 내용 자리에 정착해도 새 키가 키 포인터
(`output/_index/by-key`, 설계 §6.3·§7)에 적히므로 다음 같은 키 실행은 재사용합니다(ingest 회차 3 에서 적용). 완료 줄은
`완료 <원천>: 재사용 3/3(새로 만든 것 없음) (0.4초)` 처럼 재사용·새로 만든 수를 먼저 보이고, 그 아래 역할마다 캐시를 어떻게 찾았는지
(「키 색인(output/_index)에서 찾음」 등)를 적습니다.

원천을 다른 기계에서 옮겨 왔다면(오류 `input_missing` 의 안내) 등록한 raw 산출물의 content_id 를 원래 기계의 값과 대조합니다 —
이 저장소가 확정한 값은 [`docs/tools/ingest.md`](../../docs/tools/ingest.md) §11 머리의 「계약 판 N 확정 산출」 문단 중 **내 산출물 manifest 의 `contract_version` 과 같은 판의 문단**에 있습니다.
