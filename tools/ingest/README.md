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
「메모리」 = 실행 중 프로세스 나무(본 프로세스 + 워커) PSS 합의 최댓값(1초마다 잼 — 측정 스크립트는 `scripts/research/2026-10-16_ingest_regen6/` 로 옮길 예정, 회차 4), 괄호 안은 가장 큰 프로세스 하나의 최대 RSS(`/usr/bin/time -v`).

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
