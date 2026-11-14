# rephrase — 다르게쓰기(조각마다 뜻을 지킨 다른 글) · 파일럿 비교표

계약: [docs/tools/rephrase.md](../../docs/tools/rephrase.md)(판 2) · [docs/design/generation-common.md](../../docs/design/generation-common.md). 구현 메모는 rephrase.md 「구현 회차 메모」.

```
python -m pmodel_rephrase {generate|compare} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_rephrase postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_rephrase toolspec [--check|--write|--sync-copies]
```

- 이미지 `pmodel/gen-agent` = `envs/gen-agent`(python 3.12, 엔진 의존 넷 httpx·zstandard·pyyaml·pydantic — deepagents·langchain 은 gc-3 에서 뺌, 잠금 containers/gen-agent/requirements.lock · 옛 잠금 requirements.deepagents.lock). spine 이 `PYTHONPATH=tools/rephrase/src` 로 이 인터프리터에서 도구를 띄움(train-hf 이미지 도구와 같은 방식). 끝점 표는 env `PMODEL_ENDPOINT`(JSON, 키 값 없음)·키는 그 안 `key_env` 가 가리키는 env.
- `generate`(scope = pilot): 생성(LLM 도구 반복 — 엔진 `own` 반복) → 1차 결정적 검사 → 탈락분 재시도 1회 → 같은 모델 판정 에이전트(인용을 코드가 재대조) · 망침 표본 · 산출 둘(조각·단위 장부+호출 기록). `compare`: 갈래 장부 여럿 → `compare.json/md/tsv`(추천 없음, 장부에서 다시 셈).
- 용도(purpose): 엔진은 용도 **어휘**(`cpt`·`sft`·`rl`·`bench`)만 알고, 이 도구가 하는 용도는 생성기 묶음 `pack/pack.yaml` 의 `purpose`(= `cpt`)와 `tool.toml produces` 가 정한다(「열림」 상수 없음 — 엔진 설계 §E4.2).
- **생성기 묶음 `pack/`**(`cpt-rephrase`, 선언 `pack.yaml` `pack-1`): `skills/<이름>/SKILL.md`(skill — 폴더 이름 그대로) · `prompts/{gen,judge}.user.txt` · `schemas/{rephrase,judge}.schema.json`(구조 출력 스키마 정본 — 속성 순서가 뜻을 가지므로 정렬하지 않음) · `tools/<이름>.json`(LLM 도구 정의 다섯) · `checklists/judge.yaml`(판정 점검표·이유 코드) · `checks.yaml`(결정 검사 목록 — 검사 id 는 지금 이름 그대로) · `record.yaml`. **사람이 정하는 값은 묶음에 없다**(파라미터 이름 참조 `{param: …}` 뿐). 요청 쪽 파일을 고치면 `pack.yaml` 의 `version` 을 올린다(`pack.version_bumped`). 코드는 이름만 안다: 요청 쪽 `rpreq.py`·검사 쪽 `rpchk.py`·공용 `rptypes.py`, 등록 `plugins{,_request,_check}.py`, 묶음 읽기 `packdata.py`.

## 시험(두 환경으로 나뉨)

- 메인 `.venv`(3.14): `python -m pytest tools/rephrase/tests/test_pure.py` — 사실 보존 검사·정리·인용·열쇠·시드·용도 등록표(langchain 불필요).
- `envs/gen-agent`(3.12, fake 엔진·MockTransport — 네트워크 없음): gen-agent 에는 pytest 가 없으므로 pytest 순수 파이썬 사본 디렉터리를 `PYTHONPATH` 로만 빌려 돌림(설치 아님):
  `PYTHONPATH=<pytest 사본 디렉터리> envs/gen-agent/bin/python -m pytest tools/rephrase/tests` (전체 78건 ≈ 80초). 종단·상태 기계·재개·재사용·판정 에이전트·compare 는 이쪽 전용.
- **사본 두 갈래**(정의: `docs/tools/spine.md` §3): `_frame.py`·`_vendor/manifest.py`·`keyindex.py` 는 **파일 사본**(chunk·derive 와 바이트 같음). `_vendor/pmodel_gen/`(생성 엔진 — 공용 사실 검사 `factcheck.py` 도 이 정본 안)은 **판 고정 패키지 사본**(자기 판의 `packages/pmodel-gen/RELEASES.json` 행과 같음 — 손으로 고치지 않고 `PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor sync --tool rephrase`). `gencore.py` 는 옛 이름을 엔진 사본에서 다시 내보내는 호환 껍데기(qagen 과 바이트 같음).

## v1 에서 가져온 것 / 버린 것(D2-0054 — dsm/pipeline/stages/s03_augment/_s03lib 의 metrics.py·serving.py 를 읽음)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 슬롯마다 검증기를 붙여 유령 슬롯(`, 원`을 금액으로 집음 — v1 표본 33%)을 막는 구조, 다중집합 비교(Counter), 「원문에 슬롯이 없으면 보존율은 정의되지 않음(1.0 이 아님)」 | numnorm-1·`rp.numbers` 가 같은 원칙(skip 으로 기록) |
| 가져옴 | 「년」을 사건부호로 보지 않는 식의 단위 오인 방지 | 한 글자 수사 + 회·조(「사회」「일조」) 오인 방지 |
| 가져옴 | 거절·빈 양식 탐지(v1 97% 사고) | `c1.refusal`·`c1.empty_form`(재시도 대상) |
| 버림 | 모든 모델에 `enable_thinking: False` 만 넣던 serving | 등록부 `chat_template_kwargs`(Solar 는 reasoning_effort·default_system_prompt 도) 를 그대로 전달 |
| 버림 | 보존율 점수·사건번호·시각 슬롯 | 이 판은 통과/탈락 판정과 값 다중집합 하나 |

## 계약과 다르게 한 곳(이유)

1. **`ChatOpenAI` 대신 `GenChatModel`**(호출 장부를 지나는 얇은 LangChain 모델) — ChatOpenAI 는 `reasoning_content` 를 버려 원응답 기록·생각 샘 탐지가 안 되고, 캐시·시드·기록을 한 자리에 두려면 전송을 직접 쥐어야 함.
2. **`compare` 는 엔진 `pmodel_gen/compare.py`(gc-6)** — 도구 안 `compare.py` 는 없다. qagen 은 이 명령을 열지 않음(레시피는 rephrase 의 compare 가 두 도구 장부를 읽음). 단위 장부가 두 층(qagen: 조각 줄 `kind = unit` + 문항 자리 줄 `kind = slot`)이면 맨 아래 층 줄만 비교 단위로 셈하고, 2차 통과는 `c2.outcome == pass` 로, 판정 호출 수는 판정 칸을 부른 자리만 셈.
3. **호출 기록 줄의 `cached`/`t_start`는 원래 호출의 값** — 캐시 재생 때 바뀌면 재생 산출의 바이트가 달라져(GN-04) 재생 여부는 measure `calls{sent, cached_*}` 로만 셈. `reuse` 는 resolved_config 에 들어 content_id 가 달라지므로 GN-04 는 「calls·units·documents 샤드 바이트 같음 + 보낸 호출 0」으로 시험.
4. **끝점 0번 검사 중 호출형(생각 끄기·도구 호출·구조 출력)은 precheck 가 아니라 실행 시작에서** 호출 장부를 지남(기록·캐시되게). 호출 없는 몫(declared·key·reachable·model_matches)은 precheck.
5. 이 회차 범위: `sheet`·`audit`·`scope all`·`variants > 1`·법령 규칙 변종(name_expand·frame)은 `param_value_not_implemented`. 판정 감도 표본은 `units.json.probes` 에 항목별로 둠(compare 가 장부에서 셈). 법령 약칭 표(`law_full_name`)는 입력 조각 `metadata.src.법령약칭명` 에서만 — 없으면 null.
6. `rp.polarity` 는 부정 표지 수가 같아야 통과(허용 차 0, 계약 상수), `rp.numbers` 는 줄머리 목록 번호를 값에서 뺌.
7. `chunk_tokens` 는 틀 토큰을 빼지 않은 첫 생성 호출 prompt_tokens(basis 칸에 밝힘).
8. **판 2.3 성공률 최적화(2026-11-12, 검사기 `fc-5`·프롬프트 `rp-3`)** — 사실 보존 기준은 그대로, 오탐·지시·피드백만 고침(생성 공통 §G7 판 2.3): 금지·간주·사람 이름 꼴 정밀화 · 구조 요약 길이 하한 0.35(`LENGTH_RATIO_BY_STYLE`) · 표 몫 > 50% 조각 `skipped(table_heavy)`(상수 `units.TABLE_HEAVY_SHARE`, config 키 없음) · 되돌림 피드백·`check_draft` 를 위치 있는 쉬운 말로(+ 지난 초안) · 사용자 메시지의 `<보존 목록>` · skill 판 올림. 시험 `tests/test_success_pure.py`·`test_success_gen.py`.

## 판 2.5 교차 판정·점검 목록 판정·새 C1 검사(2026-11-12 — 설계 `generation-common.md` 「판 2.5」)

- **교차 판정**: 파라미터 `paired_models`·`paired_model_specs`(둘 다 선택, 없으면 옛 동작). 이 run 의 모델이 열쇠이면 2차 판정 에이전트·망침 표본 칸이 판정 모델 끝점(env `PMODEL_PAIRED_ENDPOINT` — 도구는 키 값을 안 받고 그 끝점의 `key_env` 변수만 읽음)으로 감. 판정 쪽은 자기 호출 장부·동시성(`RunEnv.judge_ledger`)이고 호출 열쇠·`unit_key` 에 판정 모델이 들어 같은 모델 판정과 캐시를 나눔. 기록: 단위 줄 `c2.judge_model`, units.json `judge_model`, measure `rephrase.judge_model`(항상, 같은 모델이면 `paired=false`). 시작 전 `endpoint.paired_*` 검사, 끝점 0번 검사도 판정 모델에 같이 돎.
- **모델 항목의 새 칸**: `request_fields`(요청 몸통 최상위로)·`reasoning_channel`(`separate` — gpt-oss). 따로 칸 모델은 `c1.think_leak` 가 추론 칸을 샘으로 세지 않고 추론 토큰을 빼 잼. 비 규칙은 도구 호출 인지(공용).
- **판정**: `rj-base` 5(열 항목 점검 목록, `checklist` 가 verdict 앞) · 프롬프트 `rj-4` · `check_judge` 가 점검 목록 빠짐(`c2.parse`)·`ok=false` + pass(→ fail, `c2.checklist_override`)를 강제 · 인용 맞춤 공용(`G.check_judge_snapped`).
- **C1(`fc-6`)**: `rp.conditions`·`rp.table_rows`(config `fact_checks` 에 `conditions`·`table_rows` 를 넣어야 탈락 판정, 끄면 판정 요약의 「기록만」)·`rp.format_artifacts`(항상 켬).

**실측(㉠ 내가 잰 것 — 독립 blind 감사 라벨 `work/p3-baseline/audit2` 와 저장된 파일럿 산출 리플레이, 원격 호출 없음)**

| 대상 | 새 검사가 잡은 것(TP) | 새로 버린 좋은 것(FP) |
|---|---|---|
| 감사 라벨 다르게쓰기 60건 중 **판정이 통과시킨 30건**(감사 결함 12 · 정상 18) — `rp.conditions` | 4 / 12 (T007·T009·T031·T038 — 조건·전제·제외 구절이 빠짐) | 0 / 18 |
| 같은 30건 — `rp.format_artifacts` | 1 / 12 (T043 글자 그대로의 `\n`) | 0 / 18 |
| 같은 30건 — `rp.table_rows` | 0 / 12(라벨 표본에 표 있는 건이 없음) | 0 / 18 |
| 세 검사 합계(판정 통과 30건) | **5 / 12** | **0 / 18** |
| 60건 전체(판정이 탈락시킨 것 포함) | 9 / 26 | 2 / 34 (T026·T048 — 둘 다 판정이 이미 탈락) |

두 감사 라벨 파일(`labels_auditor1_full`·`labels`)의 결과는 같음. 표본이 작아 규칙을 이 표본에 맞췄을 위험이 있으니(조건 갈래·허용 감소 `원문 수 // 5` 를 이 표본으로 정함) 채택 산출 전수에서도 쟀다: 저장된 채택 산출(판정 통과)에 `rp.conditions` 를 돌리면 Qwen 첫 전체 42/122(34%)·중간 35/136(26%)·최적화 35/175(20%), Solar 9/32·17/80 가 걸림 — 눈으로 본 걸린 사례는 문장·항목이 통째로 빠진 곳(원문 「경우」 13 → 7, 10 → 6, 9 → 3)이 대부분이라 결함 쪽이 많지만 정밀도는 감사 표본(4/4)보다 낮을 수 있음. `rp.format_artifacts`: 채택분에서 Solar 1/32·3/80(글자 그대로의 `\n` 16~78개), Qwen 0. `rp.table_rows`: 채택분 1~3건(표가 통째로 사라지거나 한 줄 차이). **그래서 `conditions`·`table_rows` 는 기본 목록에 넣지 않았고(`fact_checks` 기본값 그대로), 켤지는 조율자·사람이 위 수치를 보고 정함.** 같은 저장 산출의 `c2.quote_missing` 탈락 중 인용 맞춤으로 풀리는 몫: Qwen 22/23(첫 전체)·26/29(최적화), Solar 13/48(나머지는 지어낸 인용) — 이 풀린 항목에는 감사 결함도 섞여 있어(T021·T023) 점검 목록 판정과 새 C1 이 함께 일해야 함.
- 새 판정(점검 목록·교차)의 통과율·감도는 **오프라인으로 못 잼**(원격 호출 없음) — 파일럿 회차에서 `rephrase.judge_probe`·`c2.checklist_override` 수·감사 재표본으로 확인.

## 판 2.7 판정 보강 — 얼버무림·법령 용어·구조 덧붙임·깨진 글자(2026-11-13 — 설계 `generation-common.md` 「판 2.7」)

- **C1(`fc-7`)**: `rp.hedges`·`rp.legal_terms`(config `rephrase.fact_checks` 에 `hedges`·`legal_terms` 를 넣어야 탈락 판정, 끄면 판정 요약의 「기록만」) · `rp.structure_added`·`rp.broken_chars`(항상 켬, 구조 요약 문체는 structure_added 건너뜀). 문턱: 얼버무림 갈래 수는 줄면 탈락(「~ㄹ 수 있다」 는 절반 미만) · 개정 어간 수 줄면 탈락 · 법률 용어(`LEGAL_TERMS`) 공백 뺀 글에서 수 줄면 탈락 · 정의어 출력에 없으면 탈락 · 새 `#` 제목(원문 줄과 글자 2-그램 0.5 미만) · 글머리표는 원문에 0개일 때만 · 희귀 음절은 corpus 조각 20개 미만(`BROKEN_MIN_DOCF`).
- **판정**: `rj-base` 6(열세 항목 — `hedges_kept`·`legal_terms_kept`·`no_added_structure` 추가) · 프롬프트 `rj-5` · `RJ_CHECKLIST_V2`(`gencore.py` 공용, qagen 은 V1 그대로).
- **되돌림 피드백**: 네 검사 모두 어디가 어떻게 다른지 쉬운 말 문장(`explain_failure`) — 재시도가 같은 탈락을 되풀이하지 않게.
- **희귀 음절 표**: 승인된 chunk 산출 9종(1,260,967 조각)에서 조각 수 ≥ 20 인 음절 1,733개를 `factcheck.py` 의 `_COMMON_SYLLABLES` 에 박아 둠(다시 만들 때: 조각마다 글자 집합으로 세어 문턱 이상을 정렬).

**실측(㉠ 내가 잰 것 — 감사 라벨 `work/p3-baseline/audit{2,3,4}` + 저장된 `output/rephrase/*units*` 판정 입력 리플레이, 원격 호출 없음)**

| 대상(감사자 일치분) | hedges | legal_terms | structure_added | broken_chars | 합집합 |
|---|---|---|---|---|---|
| 감사4 일치 결함 36건 — TP | 14 | 8 | 6 | 1 | **24 / 36** |
| 감사4 일치 통과 17건 — FP | 0 | 0 | 0 | 0 | **0 / 17** |
| 감사3 일치 통과 23건 — FP | 0 | 0 | 0 | 0 | 0 / 23 |
| 감사2(단일 감사자) 일치 결함 26건 — TP | 4 | 4 | 10 | 0 | 15 / 26 |
| 감사2 일치 통과 34건 — FP | 3 | 2 | 1 | 0 | 6 / 34 |

감사2 의 6건(T002·T006·T028 정도어·완곡 탈락, T016·T051 개정 문언 줄어듦, T040 새 소제목·글머리표)은 눈으로 보니 모두 실제 결함(감사2 는 한 사람의 라벨 — `labels` 와 `labels_auditor1_full` 이 같음). 새 검사가 건 것 가운데 감사자가 갈린 14건 중 5건. 대조: 원문 그대로 출력 636회 탈락 0 · 다른 글 출력 477회 중 337회 탈락. 저장된 판정 입력 1,483 쌍 중 탈락 비율 hedges 19% · legal_terms 8% · structure_added 11% · broken_chars 0.1% · 하나라도 33%. **못 잡는 것**: 글자는 정상인 오타(「수사심지관」·「물가가 오라」)·따옴표 인용 속 글자 바뀜(비법령 — 시험해 보니 일치 통과 5건을 탈락시켜(다중 줄 인용·고쳐 쓴 말줄임) 넣지 않음)·낱말이 아닌 뜻으로 바뀐 완곡 표현 — 판정 점검 몫.

## 판 2.9 통과율 개선(2026-11-13 — 설계 `generation-common.md` 「판 2.9」)

- **판정이 문체를 앎**: 판정 사용자 메시지 `문체:` 줄(프롬프트 `rj-6`) + `rj-base` 7 「문체별 허용」(구조 요약의 글머리표·짧은 소제목, 인용 뒤 풀이는 덧붙임 아님 — 새 해석·결론·조건은 그대로 탈락) · `rj-law-verbatim` 2.
- **법령 변종 틀**: `rp-law-quoted-explain` 4 — 「…라고 정한다. 풀이:」 기계 틀 대신 「제N조(제목) 「인용」 쉽게 말하면 …」.
- **`c2_retry`(기본 false)**: 판정 탈락(`fail`)을 점검 항목·이유·근거 인용의 쉬운 말 피드백으로 단위당 한 번 다시 생성(생성 합쳐 ≤ 2, 새 판정). 장부 `retry_trigger`·첫 시도 줄 `c2`, measure `rephrase.c2_retry`. 켜는 배선 = config `synth.generation.c2_retry: true`(조율자).
- **보존 목록 더하기**·생성 프롬프트 `rp-4`·`rp-base` 5.
- **`fc-8`**: 법령 인용+풀이의 값·조건 되풀이 허용(새 값·빠진 값은 탈락) · 날짜(`9.8%`·`?` 공백)·개정 이력 주석·동그라미 수(⑩ 이상)·목록/대괄호 번호 탐지기 오탐 고침.
- 시험: `tests/test_pass_rate_pure.py`(검사·피드백·상태 기계, 음성 대조 포함) · `tests/test_pass_rate_gen.py`(fake 엔진 종단·postcheck 변조 음성 대조). 오프라인 재생 수치는 설계 문단.


## 판 2.10 다르게쓰기 품질 보정(2026-11-13 — 설계 `generation-common.md` 「판 2.10」)

- **`fc-9`**: 새 C1 `rp.structured_keep`(항상 켬 — 구조 요약 문체만: 원문 글자 4-gram 94% 보존·소제목 낱말은 원문 것·단계 표지 안 깨짐·개정 이력 표지/항 번호 안 지움) · `rp.hedges` 에 「많은 경우에」·「급작스럽게/점차」·「아무런」 · `rp.legal_terms` 에 낱말 갈래(위촉≠임명·발령≠공포·경찰청장≠시·도경찰청장≠청장·지체 없이≠즉시)·풀이의 기간 단위·단서 인용 안·이력 표지·항 번호·따옴표/전문 용어.
- skill: `rj-base` 8 · `rj-law-verbatim` 3 · `rp-style-structured-summary` 4 · `rp-law-quoted-explain` 5. 프롬프트 `rp-4`·`rj-6` 그대로. config 변경 없음(새 검사는 항상 켬).
- 시험: `tests/test_fc9.py`(합성 fixture 탈락 + 고친 글 통과 음성 대조). 오프라인 재생 수치(감사 40건·저장 파일럿 185건)는 설계 문단.

## 판 2.11 다르게쓰기 다양성(2026-11-13 — 설계 `generation-common.md` 「판 2.11」, 사람 결정 D2-0466)

- C1 `rp.diversity`(`diversity.py`, `fact_checks` 에 `diversity` 로 켬): 자유 글(「」 인용·표·제목·값 어절 제외)의 새 2-그램 몫 ≥ 문체별 `diversity_floor`(0.10·0.10·0.08·인용 풀이 0.15)·어절 5-그램 자카드 ≤ `jaccard_max`(0.5)·완전 복사 탈락·자유 글 80자 미만은 `not_applicable`. 재시도 되먹임이 20자 이상 복사 구간을 보임.
- 프롬프트 `rp-5`(독자 = 목적 문장 `units.AUDIENCE_PURPOSE`)·skill `rp-base` 6 등(문체를 하는 일로 정의, 예시가 하한 통과 — 시험이 고정).
- n-best `n_candidates`(기본 1 = 옛 동작): 첫 생성 바퀴에서 독립 시드 n 개 후보 → C1 전부 → 통과한 것 중 다양성 최고 하나만 C2. 장부 `nbest`·`diversity`·`below_floor`, measure `rephrase.effective_accept_rate`·`rephrase.nbest`.
- 검사기 `fc-10`(검사 오탐 보정 — 감사 `audit8`): `rp.numbers`·`rp.fluency`·`rp.structure_added`·`rp.hedges`. `factcheck.py`·`gencore.py` 는 qagen 에 바이트 같은 사본.
- 시험: `tests/test_diversity.py`(지표·하한·skill 예시·종단 n-best·재시도 되먹임) · `tests/test_fc10.py`(오탐 갈래 합성 fixture + 진짜 결함 음성 대조).

## 판 2.12 (D2-0467 — 결함 검사·판정 점검표 강화)

- 새 모듈 `sentcheck.py`(`sc-1`) — C1 `rp.truncation`(끊긴 문장)·`rp.joined_words`(붙여 쓰기 비문)·`rp.qualifiers`(한정어·권장어 탈락, 인용 풀이는 인용마다 대조, 「<단서 생략>」 표지 풀이 탈락). `fact_checks` 에 `truncation`·`joined_words`·`qualifiers` 를 넣어야 켜짐(끄면 c1 표에 안 나오고 옛 열쇠·옛 장부 모양 그대로). 공용 `factcheck.py`·`gencore.py` 는 건드리지 않음(qagen 사본과 바이트 같음).
- 프롬프트 `rp-6`·`rj-7`, skill `rj-base` 9 · `rj-law-verbatim` 4 · `rp-base` 7 · `rp-style-plain-language` 4 · `rp-style-explanatory` 4 · `rp-law-quoted-explain` 7.
- audit10 재생: 일치 결함 11개 중 새 C1 이 6개, 한쪽만 5개 중 2개, 정상 24개 새 오탐 0 — 판정 skill 변경 효과는 **미측정**(원격 호출 금지). 자세한 표는 `docs/tools/rephrase.md` 판 2.12 회차 메모.
- 시험: `tests/test_v212.py`.

## 판 2.13 규칙 정리(2026-11-14 — D2-0468·D2-0469, 정리안 `docs/research/2026-11-14_rephrase-rule-consolidation.md`)
- 새 모듈 `rpcheck.py`(`rc-1`) — C1 정리 층: 검사 5쌍 통합(boundary_pairs→numbers·proviso→conditions·truncation/joined_words→fluency·qualifiers→hedges, c1 표 28→23)·약한 하위 규칙 기록만(기대 어체·새 사람 이름·한정어 W2~W7·개정 이력 표지)·0발동 규칙 삭제(조건 인근·구조 요약 소제목 낱말·끝맺지 못한 글). 공용 `factcheck.py`·`gencore.py`(qagen 과 바이트 같은 사본)는 **안 바꿈**. `fact_checks` 의 옛 이름은 별칭이라 config 를 안 고쳐도 돈다.
- 새 파라미터 `diversity_mode`(`enforce` 기본 = 옛 동작 | `record` = 완전 복사만 탈락·하한 미달은 기록만, 단위 줄 `below_floor`·measure `floor_mode`).
- 판정: 점검 목록 13→7항목(`units.RJ_CHECKLIST_V3`)·프롬프트 `rj-8`·skill `rj-base` 10·`rj-law-verbatim` 5(8줄→3줄)·`rj-src-law/admrule/manual/textbook` 삭제. 판정 효과는 **미측정**.
- 법령 약칭 표가 실제 키 `법령명_한글`·`법령명약칭` 도 읽음(옛 키도 받음).
- 재생(개발 묶음은 낙관적): 적중·오탐 옛 69·53 → enforce 67·52 → record 62·26, 파일럿 판 2.12 C1 탈락 149 → 145 → 82. 표는 `docs/tools/rephrase.md` 판 2.13 회차 메모.
- 시험: `tests/test_v213.py`.

