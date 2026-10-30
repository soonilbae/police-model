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

spine 이 생기면 운영 명령은 `pmodel run register` 가 됩니다(레시피를 해석해 `{params, source_review}` 를 `--params` 로 넘김).
지금은 그 명령이 없습니다.

## 표본으로 먼저 돌리기(일반 분야 공개 데이터 13종)

큰 원천은 **전체를 돌리기 전에 언제나 표본으로 같은 명령을 끝까지** 돌려 봅니다(설계 원칙 10). 표본 실행은 원천 파일의 일부(`files:`·`fraction:`)
또는 파일마다 앞 몇 행(`rows:`)만 읽고, 검사는 전체 실행과 똑같이 합니다. 아래 값으로 원천마다 수 초~수십 초에 끝납니다(2026-10-29 이 기계 실측).
전체 실행은 표본 결과 보고를 사람이 보고 「진행」한 뒤에만 합니다. **지금 쓰는 정본 명령은 아래 표의 도구 단독 명령**(`python -m pmodel_ingest register …`)입니다 — `pmodel run register` 는 ingest 가 spine 실행 규약을 받은 뒤의 명령(지금은 멈춤). 규칙과 근거는 [`docs/tools/ingest.md`](../../docs/tools/ingest.md) 의 「표본 실행 — 행 단위」 절.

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

- `--sample` 꼴: `files:<N>`(파일 N 개) · `fraction:<p>`(파일 비율, 0 초과 1 이하) · `rows:<M>`(모든 파일에서 앞 M 행) · `files:<N>,rows:<M>` · `fraction:<p>,rows:<M>`. oasst2 는 대화 나무가 끊기므로 `rows:` 를 받지 않습니다(`files:` 만).
- **표본 산출물은 다음 단계의 입력이 될 수 없습니다** — 정제(prep) 같은 다음 단계를 전체로 돌리면 「입력이 표본」으로 멈춥니다. 표본과 전체 결과는 내용이 달라 서로 재사용되지 않습니다.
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
