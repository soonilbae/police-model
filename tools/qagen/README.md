# qagen — CPT 재료용 문답 생성(모델은 질문 문장만, 정답·오답은 코드) · 파일럿

계약: [docs/tools/qagen.md](../../docs/tools/qagen.md)(판 2) · [docs/design/generation-common.md](../../docs/design/generation-common.md). 구현 메모는 qagen.md 「구현 회차 메모」. 구조는 `tools/rephrase/` 를 그대로 따름([rephrase README](../rephrase/README.md)).

```
python -m pmodel_qagen generate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_qagen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_qagen toolspec [--check|--write|--sync-copies]
```

- 이미지 `pmodel/gen-agent` = `envs/gen-agent`(python 3.12, 엔진 의존 넷 httpx·zstandard·pyyaml·pydantic — deepagents·langchain 은 gc-3 에서 뺌). spine 이 `PYTHONPATH=tools/qagen/src` 로 이 인터프리터에서 도구를 띄움. 끝점 표는 env `PMODEL_ENDPOINT`(JSON, 키 값 없음)·키는 그 안 `key_env` 가 가리키는 env.
- `generate`(scope = pilot): 코드가 조각마다 **문항 자리**(정답 구절·그 구절이 든 원문 문장·꼴)를 정하고 → 생성 에이전트가 질문(참거짓은 참 진술) 한 문장만 씀 → 1차 결정적 검사(C1) → 탈락분 재시도 1회 → **같은 모델 왕복 답**(코드 정답과 대조) → **같은 모델 판정 에이전트**(인용을 코드가 재대조) → 근접 중복 묶음 단계 → 망침 표본 · 산출 둘(문항 `synthetic_jsonl` · 단위 장부+호출 기록 `generation_units`).
- 산출 문항 = `records/shard_{idx:06d}.jsonl.zst`(training_jsonl 꼴 — `id`·`task_name`·`messages[user, assistant]`·`meta{…, qa{question, answer}, gen{…}}`). 대화 틀이 아니라 질문·정답 칸이고, CPT 글 렌더는 mix 몫.
- 단위 장부 두 층: 조각 줄(`kind = unit`, 조각마다 정확히 하나 — 상태는 자리들의 상태에서 정해짐) + 문항 자리 줄(`kind = slot`, id = `<조각 id>@<시작>-<끝>`, 상태 기계·시도·판정이 여기). measure `qagen.ledger`(자리 층)·`qagen.chunk_ledger`(조각 층) 둘 다 보존식 `in = out + Σ dropped`.
- 용도(purpose): 엔진은 용도 **어휘**(`cpt`·`sft`·`rl`·`bench`)만 알고, 이 도구가 하는 용도는 생성기 묶음 `pack/pack.yaml` 의 `purpose`(= `cpt`)와 `tool.toml produces` 가 정한다(「열림」 상수 없음 — 엔진 설계 §E4.2). **이 도구의 용도 = `cpt` 뿐.**
- **생성기 묶음 `pack/`**(`cpt-qa`, 선언 `pack.yaml` `pack-1`): `skills/<이름>/SKILL.md`(skill — 폴더 이름 그대로) · `prompts/{gen,roundtrip,judge}.user.txt`·`roundtrip.system.txt` · `schemas/{question,statement,roundtrip,judge}.schema.json`(구조 출력 스키마 정본 — 속성 순서가 뜻을 가지므로 정렬하지 않음) · `tools/<이름>.json`(LLM 도구 정의 일곱) · `checklists/judge.yaml`(판정 점검표 V4·이유 코드) · `forms.yaml`(꼴 일곱) · `checks.yaml`(결정 검사 목록 — `qg.*` 이름 그대로) · `record.yaml`. **사람이 정하는 값은 묶음에 없다**(파라미터 이름 참조뿐). 요청 쪽 파일을 고치면 `pack.yaml` 의 `version` 을 올린다. 코드: `packdata.py`(묶음 읽기)·`plugins{,_request,_check}.py`(이름 등록 — `qakit` 은 등록 없이 두고 감쌈).
- **사본 두 갈래**(정의: `docs/tools/spine.md` §3): `_frame.py`·`_vendor/manifest.py`·`keyindex.py` 는 **파일 사본**(rephrase·chunk·derive 와 바이트 같음 — 시험 `test_shared_modules_identical`). `_vendor/pmodel_gen/`(생성 엔진 — 공용 사실 검사 `factcheck.py` 도 이 정본 안)·`_vendor/pmodel_verify/`(검증기 정본 — 왕복 일치 규칙 `qa-roundtrip-1`)는 **판 고정 패키지 사본**(자기 판의 `RELEASES.json` 행과 같음 — `python -m pmodel_gen.devtools vendor sync --tool qagen [--package verify]`). `gencore.py` 는 옛 이름을 엔진 사본에서 다시 내보내는 호환 껍데기. `qakit.py`(구간·문장·후보·거짓 값·보기·BM25)는 이 도구가 정본이고 왕복 대조는 검증기 사본을 부르는 얇은 함수, derive 사본은 다음 판. `compare` 코드는 이제 엔진 `pmodel_gen/compare.py`(gc-6)에 있고 qagen 은 이 명령을 열지 않음 — 레시피는 rephrase 의 `compare` 를 쓰고, 그것이

## 판 2.3 문답 생성 성공률 최적화(2026-11-12 — 설계 `generation-common.md` 「판 2.3」)

- `qakit.py`(`qk-2`): 답 후보 거름 — `subject_phrase_ok`(조각난 주체 구 거절)·`definition_term_span`(정의 용어는 따옴표 용어/문장 맨 앞만)·`number_noise`(서지·각주·사건번호·인용 연도·전화번호 숫자 거절).
- `feedback.py`(`fb-1`): 재시도 피드백·`check_question` 출력을 쉬운 한국어(위치·이유·고치는 법·지난 글)로. `units.py`: 빈칸 문장(`<빈칸 문장>`·`BLANK_MARK`)·판정 인용 맞춤(`snap_quote` — 공백·따옴표·부호만 다른 인용을 원문 실제 글로, 낱말·숫자가 다르면 그대로 탈락)·생각 샘 도구 인수 보정(`think_leak_tool_aware`)·거짓 라벨 후보 문안.
- 시험 `tests/test_tuning.py`(순수 20여 건 — 규칙마다 음성 대조) + `test_generate.py` 종단 1건(재시도 피드백이 2번째 호출에 쉬운 말로 들어감).

## 시험(두 환경으로 나뉨)

- 메인 `.venv`(3.14): `python -m pytest tools/qagen/tests/test_pure.py` — 후보 추출·슬롯 배정·거짓 값·보기·BM25·왕복 규칙·C1 검사·근접 중복·파라미터·tool.toml 생성물·skill·용도 등록표·공용 사본 바이트 같음(langchain 불필요).
- `envs/gen-agent`(3.12, fake 엔진 — 네트워크·소켓 없음): gen-agent 에는 pytest 가 없으므로 pytest 순수 파이썬 사본 디렉터리를 `PYTHONPATH` 로만 빌려 돌림(설치 아님, rephrase 와 같은 방법):
  `PYTHONPATH=<pytest 사본 디렉터리> envs/gen-agent/bin/python -m pytest tools/qagen/tests` — 종단·상태 기계·재개·재사용·왕복·판정 에이전트·덮음·rephrase compare 연결(전체 ≈ 100초).
- 음성 대조(일부러 망가뜨려 잡히는지): 모델이 정한 정답(레코드 정답 변조) · 문맥 귀속 표현 · 서지 질문 · 중국어 간체 · 새 개체 · 정답 노출 · 규칙 끈 설정 · 가짜 인용(재대조 끈 대역) · 왕복을 다른 모델로 · 보기 중복 · 조각 줄 상태 변조 · 키를 호출 기록에 남김 · 덮음을 끈 대역.

## v1 에서 가져온 것 / 버린 것(D2-0054 — dsm/pipeline/stages/s03_augment/_s03lib 의 qaval.py·qarecheck.py·derive.py 를 읽음)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 근접 중복 = 8-그램 자카드 0.8, 같은 조각 안은 질문만·다른 조각끼리는 질문 + 정답으로 봄(`qg.dedup`) | v1 `near_duplicates` 사고 — 정형 발문이 정답이 달라도 전부 중복으로 잡힌 것(D-0476·0588) |
| 가져옴 | 언어 순도: 간체자(`제几条`)·U+FFFD 가 섞이면 탈락, 「한글(漢字)」 병기는 정상(`qg.language_purity`) | v1 채택분 0.6% 가 간체자 — 계약 §5 목록에는 없는 검사(아래 「계약과 다르게 한 곳」) |
| 가져옴 | 참거짓: 진술이 질문 꼴이면 안 됨 · 바꾼 값이 근거에 있으면 버림(진술이 근거와 같으면 「거짓」이 아님 — 6건 1.6% 사고) · 바꾼 값은 코드가 만든 풀에서 | v1 `_check_truefalse`. 「못 잡는 것」(대용어를 지시대상으로 바꾼 진술)은 판정 에이전트·사람 감사 몫 |
| 가져옴 | 숫자 표기를 원문 표기로 맞춤(`1.35e+06원`·`1980년년대` 사고) | `qakit.normalize_number_format` |
| 버림 | 모델이 정답·보기·라벨을 내고 검증기가 사후 확인하던 구조 | 이 판은 정답·오답을 코드가 정함(D2-0437 ⑥) — 검증이 아니라 구성 |
| 버림 | 판 1 의 다른 계열 왕복·`crosscheck_share` 표본 | 한 run = 한 모델(D2-0442), 왕복은 같은 모델 전수 |

## 계약과 다르게 한 곳(이유) — 조율자가 판단할 것

1. **레코드는 `meta.gen`(types.toml `training_jsonl` 의 `meta`)** — 지시문에는 `metadata.gen.purpose` 라 적혀 있으나 문항 타입은 `meta{…, gen{…}}` 이므로(조각 산출 `synthetic_text_jsonl` 은 `metadata.gen`) 그대로 `meta.gen.purpose = cpt`.
2. **참거짓의 assistant 칸 = 「참」/「거짓」**, 정답 구절(`gen.answer.span`)은 진술 안의 바꾼 값 자리. 객관식 assistant = 정답 구절 글(번호 아님), 보기는 `gen.options[{text, key=①~④}]`. 목록 꼴의 답은 ≤ 30자 상한 대신 `LIST_ANSWER_MAX_CHARS`(240, 목록 전부 — 계약 문안의 30자와 「원문 호 목록 전부」가 충돌).
3. **`meta.unit_key` = 문항 자리 id**(문서 안 항목 열쇠 — training_jsonl 주석의 뜻), 시도 열쇠(sha256)는 `gen.unit_key`. `gen.unit_id` = 조각 id(조상 조각과의 계보 열쇠 — `gen.unit_lineage`), 자리 id 는 `gen.slot_id`. 계약 §3 의 키에 더한 것: `gen.slot_id`·`gen.template`(질문 틀 번호) · `flags ⊆ {eval_similar, covered_overlap}`.
4. **`qg.language_purity` 를 C1 에 더함**(계약 표에 없음 — v1 사고). **덮음**: derive 답과 *같은 구간* 후보는 내지 않고(`skipped(covered)` 의 근거), *겹치는* 후보는 뒤로 미룸 — 계약 문안(「뒤로 미룸·버리지 않음」과 「같은 (원천 문서, 답 구간)은 내지 않음」)을 둘 다 지키는 읽기. 규칙 이름은 `qagen.coverage{dropped_identical, deferred_overlap}`.
5. **열린 자리 매핑**: 원천 갈래 → `synth.open_slots` 이름은 law·admrule·precedent → `police_statute_qa`, manual·textbook·kci → `domain_doc_qa`(판례의 자리가 config 에 따로 없음 — 조율자 확인). 파라미터 `open_slots` 기본값 = 지금 config 값.
6. 생성 샘플링의 `max_tokens` 는 조각 길이 비례를 600자로 자름(질문 한 문장이라 조각이 길수록 한도가 커지면 폭주 위험). **왕복 일치 규칙**(계약 상수): 정규화 뒤 같음, 한쪽이 다른 쪽에 들어 있되 정답 + 덧붙임 20자 이내 / 짧은 쪽이 긴 쪽의 60% 이상. **BM25 색인** = 입력 조각 전체의 문장(글자 2-그램), 목록 꼴은 도입 줄이 색인 문장.
7. 이 회차 범위: `sheet`·`audit`·`compare`·`scope all` 은 없음(compare 는 rephrase 의 것이 qagen 장부도 읽음). 판정 감도 표본은 질문(진술)의 숫자·경계어·극성을 `break_fact` 로 바꾸고, 바꿀 자리가 없으면 정답을 오답 보기로.
8. 판정·왕복 호출에서 전송 오류가 나면(rephrase 는 run 오류로 올림) `c2.judge_incomplete` 로 내려 그 자리만 탈락시킴(「판정 못 한 것을 통과시키지 않음」 — 계약은 이 갈래를 정하지 않음).

## 용도 확장 메모 — bench 를 열 때 필요한 것(D2-0446; 이 판은 구현하지 않음)

새 용도(sft·rl·bench)는 이 도구에 끼우지 않고 **새 생성기 묶음 + 새 도구 폴더**로 낸다(엔진 설계 §E4.6 — 엔진 「열림」 상수·`PurposeSpec` 은 없어짐). bench 용도는 추가로:
1. **`item_origin = generated` 표지**를 문항 레코드(`meta`)에 — 사람이 쓴 평가 문항과 섞이지 않게(보존 ID·차단목록이 생성 문항을 사람 문항으로 오인하지 않게).
2. **사람 전수 검수 표지**(`review{status, reviewer}`) — 생성 문항은 모델 판정(C2)만으로 벤치에 들어가지 않고 사람이 전수 확인(CPT 용 감사 200 표본과 다름).
3. **문항 단위 차단목록 연결** — bench 문항은 학습 쪽 어디에도 같은 질문이 없도록 질문의 파생 층 열쇠를 차단목록(`blocklist.derived`)에 올리는 길(지금은 학습 쪽 출력 대조만 함 — `qg.eval_match`).
4. 대화 틀(`dialogue = True`) 여부·정답 꼴(`exact_answer`)은 용도 등록 때 정함. SFT·RL 은 모델 추론형 꼴(Q2-122)과 검증 가능 보상이 별도 계약.

## 판 2.5 교차 판정·점검 목록 판정·문답 새 C1(2026-11-12 — 설계 `generation-common.md` 「판 2.5」)

- **교차 판정**: `paired_models`·`paired_model_specs`(rephrase 와 같은 꼴). 이 run 의 모델이 열쇠이면 **왕복 답·2차 판정·망침 표본 칸 전부**가 판정 모델 끝점(env `PMODEL_PAIRED_ENDPOINT`)으로, 생성·C1 재시도는 생성 모델에 남음. 판정 쪽 호출 장부·동시성 분리, 호출 열쇠·`unit_key` 에 판정 모델, 단위 줄 `c2.judge_model`(왕복 불일치로 판정 에이전트를 안 부른 줄에도), units.json `judge_model`, measure `qagen.judge_model`. 모델 항목 `request_fields`·`reasoning_channel`(따로 칸 모델은 왕복 답의 생각 샘 검사에서도 추론 칸을 샘으로 세지 않음).
- **판정**: `qj-base` 5(일곱 항목 점검 목록)·`qj-src-*` 2·`qj-form-*` 2(참거짓 3)·프롬프트 `qj-3`. 인용 맞춤은 공용 `G.check_judge_snapped`(옛 `U.snap_quote`·`U.snap_judge_quotes` 는 위임으로 남김 — 행동 그대로, 판 2.3 시험이 그대로 통과).
- **새 C1·후보 거르기(`qakit qk-3`)**: `K.unresolved_deixis`(→ `qg.self_contained`) · `K.format_problem`(→ `qg.language_purity`) · `K.low_value_reason`(→ `extract_candidates`).

**실측(㉠ 내가 잰 것 — 독립 blind 감사 라벨 60건·저장된 파일럿 산출, 원격 호출 없음)**

| 대상 | 잡은 것(TP) | 새로 버린 좋은 것(FP) |
|---|---|---|
| 감사 라벨 문답 중 **판정이 통과시킨 31건**(감사 결함 20 · 정상 11) — `qg.self_contained` 지시어 + `qg.language_purity` 형식 | 8 / 20 | 0 / 11 |
| 같은 31건 — 후보 거르기(`low_value_reason`: 변론종결일·판독일·익명 사례 날짜·「본법」 정답) | 4 / 20 | 0 / 11 |
| 두 층 합계(겹침 없음) | **12 / 20** | **0 / 11** |
| 60건 전체 — C1 텍스트 검사 | 18 / 39 | 0 / 21 |

저장된 채택 문항(판정 통과)에 새 C1 텍스트 검사를 돌리면 Qwen 39/316·39/323(12%), Solar 41/280·20/178(11~15%)이 걸림 — 눈으로 본 사례는 「이 사건의 변론종결일」「동법에 대해」「위 별표/휴대폰」「제3항에 따라」 류의 진짜 결함이 대부분(글 안에서 풀린 「위 대학」「국가보안법 … 동법」은 풀린 것으로 보아 통과). **후보 거르기의 부작용**: 저장된 Qwen 파일럿 조각 198개에서 후보가 판례 277 → 171(−38%, 판례의 날짜·연도 81 · 익명 날짜 25), 매뉴얼 251 → 234, 교재 336 → 327, 논문 264 → 263, 법령 45 → 44. 판례 쪽 문항 수가 크게 줄므로(판례의 날짜는 사건 사실이라 뺌) 조율자가 판례 몫을 보고 결정할 것 — 끄려면 `qakit.low_value_reason` 의 판례 날짜 갈래(`case_date`)만 지우면 됨. (한글이 바로 붙은 숫자 — 「112타격대」의 「112」 — 는 「110점」·「128비트」 같은 진짜 값과 가를 수 없어 거르지 않음: 라벨 표본의 T089 한 건은 못 잡음.)
- 새 판정(점검 목록·교차)의 통과율·감도는 **오프라인으로 못 잼** — 파일럿 회차에서 확인.

## 판 2.6 문항 대상 고르기(2026-11-13 — 설계 `generation-common.md` 「판 2.6」)

독립 blind 감사 판 3(감사자 둘 합의 34/38)에서 gpt-oss 판정 통과 문답의 약 70% 가 결함이었고, 그 원인이 판정 앞단(대상 고르기·혼자 서기·값 바꾸기)이라 코드로 앞단을 고친다.

- **후보 거르기(`qakit qk-4`)**: `K.sentence_low_value`(사건 처리 결과·공문 번호·이용허락·그림표 이름 문장째 거름) · `K.number_noise` 의 `citation_page`·`doc_number` · `K.low_value_reason` 의 `year_list`·`year_range`·`case_amount`·`generic_role_answer` · 판례 결론은 당사자·원심·상고를 말하면 거름(`conclusion:case_specific`) · `K.cand_penalty`(순위만 낮춤: 풀리지 않은 지시어·이름 없는 조항·검사/판사/법원·법령 갈래의 일반 역할어) · `extract_candidates(drops=…)` 로 거른 이유별 개수를 셈.
- **값 바꾸기**: `K.alt_plausible`(달 1~12·일수·퍼센트·시·나이·연도 ±10·같은 자릿수) · `K.year_sentence_guard`(문장에 다른 연도·「N년간」이 있으면 연도를 안 바꿈) — `alt_numbers`·`pick_alt`(+ `sentence=`)가 씀.
- **혼자 서기**: `K.article_without_law`(`qg.self_contained` — 법령 이름 없는 조·항·호) · `K.unresolved_deixis` 표 확장 · `K.format_problem`(닫히지 않은 괄호·개조식 진술·의문형이 아닌 질문·두 문장) · 생성 프롬프트 `note` 에 조항 안내(`U._article_note`, `K.law_names_in`) · 피드백 문구.
- **skill**: 생성 `qg-base` 3 외 5 · 판정 `qj-base` 6 외 5(판정 skill 의 효과는 오프라인으로 못 잼 — 파일럿에서 확인).
- **시험**: `tests/test_target_selection.py`(거름마다 음성 대조 — 거름을 끄면 후보·문항이 돌아옴) + 감사 파일이 있는 장비에서만 도는 재생 시험. 옛 시험의 판례 fixture(`PREC_TEXT`)는 사건 결과 문장 몇 개를 지식 문장으로 바꿈(옛 문장이 새 거름 대상이라).

**실측(㉠ 내가 잰 것 — 감사 파일 재생·파일럿 조각 370 개에 옛 `qk-3`(master 057dd51)·새 `qk-4` 를 돌림, 원격 호출 없음; 스크립트는 일회용이라 저장소에 없음)**

| 재생 대상 | 새 규칙이 잡은 결함 | 새로 버린 좋은 것 |
|---|---|---|
| 감사 판 3 qagen 38건 중 **판정 통과·감사 둘 다 결함** 19건 | **16 / 19** (못 잡은 3건 = 조건을 지운 일반화(성폭력 사건 맥락 누락 등) — skill 몫) | — |
| 판정 통과·감사 둘 다 정상 8건 | — | **0 / 8** |
| 감사자 의견이 갈린 4건 | 2 / 4 | (참고) |
| 판정이 이미 탈락시킨 감사 둘 다 결함 7건 | 7 / 7 | — |
| 감사 판 2(옛 판 생성, 감사자 1명 라벨) 판정 통과 결함 20건 | 옛 규칙 13 + 새 규칙 추가 → 합 16 (새로 5, 겹침 2) | — |
| 같은 감사 판 2 판정 통과 정상 10건 | — | 1 / 10 (「법 제200조의2 제1항 단서…」 — 법령 이름이 질문에 없음, 규칙대로) |

잡은 갈래(판 3, 판정 통과·결함 19건 중 16건): 후보 거름 11(사건 처리 결과·법리 아닌 결론 5 · 일반 역할어 3 · 인용 쪽수 1 · 그림표 1 · 이용허락 1) · 법령 이름 없는 조항 2 · 풀리지 않은 지시어 1 · 값 개연성(21월·36월·1→11년) 3 · 잘린 진술 1. 한 문항이 둘 이상에 걸리기도 한다.

후보 수(파일럿 조각 370 개 중 500자 이상, 시드 0·조각당 3문항·설정의 꼴):

| 층 | 조각 | 후보 옛→새 | 문항 자리 옛→새 | 문항이 서는 조각 옛→새 |
|---|---|---|---|---|
| 판례 | 64 | 172→116 (−33%) | 64→42 | 37→23 |
| 논문(kci) | 64 | 263→228 (−13%) | 78→71 | 39→36 |
| 매뉴얼 | 64 | 234→219 (−6%) | 93→88 | 36→36 |
| 교재 | 50 | 327→310 (−5%) | 111→108 | 41→41 |
| 법령 | 64 | 168→168 (0%) | 73→73 | 35→35 |
| 행정규칙(파일럿 설정은 꼴 없음 — 법령과 같은 꼴로 비교) | 64 | 159→159 (0%) | 82→82 | 37→37 |

판례의 「결론」 후보가 24→3 으로, 숫자 후보가 132→99 로 줄었다(사건 처리 결과·사건 날짜·금액·인용). 새 텍스트 검사(`article_without_law`·지시어·형식)를 저장된 파일럿 qagen 산출 문항 전부(모델 셋 × 판, 중복 제거 1280건)에 돌리면 옛 규칙이 걸던 120건이 278건이 된다(새로 158건 = 12%; 법령 갈래는 조각 법령 이름이 글에 있으면 풀린 것인데 이 재생은 이름을 모르고 돌려 법령 조항 몫이 과대 — 상한).

## 판 2.8 판례 사실 제외·거짓 값 타당성(2026-11-13 — 설계 `generation-common.md` 「판 2.8」)

독립 blind 감사 판 5(감사자 둘)에서 판정 통과 문답의 60~69% 가 결함이었고, 놓친 결함은 개별 사건의 사실·그럴듯하지 않은 거짓 값·조각 정답/갈리는 답·풀리지 않은 「다음 각 목」이라 판정 앞단을 코드로 더 조인다.

- **개별 사건 사실 거름(`qakit qk-5`)**: `K.precedent_sections`(판례를 법리·사실·이유 구간으로) · `K.case_fact_reason`(문장이 당사자·익명·「이 사건」·원심·사실 인정·사건 날짜·과거 서술·연구 참여자면 이유; 법령·행정규칙 제외) · `K.low_value_reason` 의 `event_date`(판례 밖 갈래의 선고·보도·회신 날짜와 제목·인용 줄 날짜)·`study_specific_value`·`worked_example_value`·`number_enumeration`·`fragment_answer:*`·`definition_by_list` · `K.sentence_low_value` 의 `bibliographic` · `K.number_noise` 의 `short_year_fragment`·`conditional_word` · `extract_candidates(drops=…)` 가 거른 이유별로 셈.
- **조각 정답·갈리는 답**: `K.answer_fragment` · `K.ambiguous_values`(구절·값 질문 꼴만, 참거짓은 영향 없음) · 객관식 오답은 자릿수가 같은 값만.
- **거짓 값 타당성**: `K.slot_swap_blocked`(비율 쌍·나눈 개수) · `K.alt_inconsistent`(범위 뒤집힘·경계 순서·「A 중 B」·다른 수와 같아짐·알려진 사건 시작 연도 하한) · `K.sibling_boundary` · `alt_values` 의 경계어 표(「이내→미만」 제거, 법령 밖은 방향이 반대인 바꿈만) · `year_sentence_guard` 가 「’20」 줄임 연도도 셈 — `alt_numbers`·`alt_values`·`pick_alt` 가 `at=`·`legal=` 을 받음(안 주면 옛 호출 모양 그대로).
- **질문·진술 검사**: `K.individual_case_reference`·`K.list_reference`(C1 `qg.self_contained`, 법령·행정규칙 제외)·`unresolved_deixis` 에 「이 중에서·이 가운데」 · `cand_penalty` 에 「다음 각 호·목」 · 피드백 문구.
- **skill**: 생성 `qg-base` 4·`qg-src-precedent` 4 · 판정 `qj-base` 7·`qj-src-{precedent,kci,manual}` 4·`qj-src-textbook` 3·`qj-form-truefalse` 5·`qj-form-value-question` 4·`qj-form-span-question` 3(판정 skill 의 효과는 오프라인으로 못 잼 — 파일럿에서 확인).
- **시험**: `tests/test_case_facts.py`(거름마다 양성·음성 대조 — 거름을 끄면 결함이 돌아옴 · 감사 판 5 재생) + 옛 시험의 판 번호·판례 fixture 문안 갱신.

**실측(㉠ 내가 잰 것 — 감사 판 5 시트·파일럿 조각 370 개에 옛 `qk-4`·새 `qk-5` 를 돌림, 원격 호출 없음; 스크립트는 일회용이라 저장소에 없음)**

| 재생 대상(감사 판 5 qagen 60건) | 새 규칙이 막은 것 | 새로 버린 정상 |
|---|---|---|
| 판정 통과·감사 둘 다 결함 18건 | **15 / 18** (못 막은 3 = 역할 혼동·질문이 하나로 안 좁혀짐·기간 맥락 누락 — skill 몫) | — |
| 판정 탈락·감사 둘 다 결함 27건 | 24 / 27 | — |
| 감사 둘 다 정상 12건 | — | **0 / 12** |
| 감사 갈림 3건 | 2 / 3 | (참고) |
| 보류 감사 판 3 (둘 다 결함 26 / 둘 다 정상 8) | 20 / 26 | 0 / 8 |
| 보류 감사 판 4 (둘 다 결함 38 / 둘 다 정상 18) | 27 / 38 | 2 / 18 (판 2.6 연도 규칙 1·판례 속 라벨 줄 「2.전문기술석사학위과정: 2년 이상」 1) |

규칙은 판 5 시트를 보며 다듬었으므로 15/18 은 상한에 가깝다. 판 3·4 는 규칙을 다듬을 때 쓰지 않은 보류 재생이다(판 4 의 정상 3건 중 하나는 이 회차 중 고침 — 서술 문장 끝의 각주 번호 「…선언하였다.85)」를 문장 끝으로 인정).

후보 수(파일럿 조각 370 개 중 500자 이상, 시드 0·조각당 3문항·`DEFAULT_FORMS` 꼴 — 행정규칙은 법령 꼴):

| 층 | 조각 | 후보 옛→새 | 문항 자리 옛→새 | 자리가 서는 조각 옛→새 |
|---|---|---|---|---|
| 판례 | 64 | 164→23 (−86%) | 70→20 | 36→15 |
| 논문(kci) | 64 | 178→150 (−16%) | 75→67 | 40→37 |
| 매뉴얼 | 64 | 359→252 (−30%) | 115→99 | 48→43 |
| 교재 | 50 | 271→198 (−27%) | 105→89 | 44→41 |
| 법령 | 64 | 184→181 (−2%) | 88→88 | 38→38 |
| 행정규칙 | 64 | 186→185 (−1%) | 94→94 | 40→40 |

판례 후보 종류: 숫자 126→9·주체 22→10·결론 4→2·경계 짝 10→1. 거른 이유(판례, 문장 수): 사실 구간 118·「이 사건」·원심 85·당사자·익명 83·서술어로 안 끝남 70·민사 당사자 36·사실 인정 29·사건 연도·날짜 28·역할어 + 과거 서술 27·과거 서술 12·사건 판단 5·닫히지 않은 따옴표 5(+ 판 2.6 의 사건 처리 결과 54).

## 판 3.0 — CPT 문답 기준(D2-0464) 구현 메모

- **기준**: 정확성은 엄격(틀린 정답·도출 불가·왜곡·표지 오류·성립 불가 거짓 값·깨진 글), 「혼자 서는 질문」→ **지식을 이름으로 부르는 질문**(`qg.key_named` · 판정 `key_named`), 「배울 가치」→ **일반 지식**(`general_knowledge`), **모호함은 기록만**(판정 `ambiguous` 칸 · `qagen.ambiguous_recorded`). 판정 점검 목록 V3 = `units.QJ_CHECKLIST_V3`(`key_named`·`general_knowledge`·`answer_correct`·`answer_whole`·`grounded`·`natural_form`·`conditions_kept`), 이유 코드 `multiple_answers` 는 qagen 목록(`QJ_REASONS_V3`)에서 뺌(공용 `gencore` 목록은 그대로).
- **꼴 묶음**: `forms_per_span`(기본 2) — 사실 하나(정답 구간)에 정방향 + 동반(역방향 `reverse_question`·참거짓·응용 `application`). `qakit.assign_slots` 가 결정적으로 배정하고 postcheck 가 같은 함수로 다시 셈(`gen.fact_id`·`gen.bundle` 대조). 자리 id: 첫 문항 `<조각>@<시작>-<끝>`, 동반 `…~<꼴>`. 같은 사실의 꼴은 `qg.dedup` 이 서로 보지 않음.
- **추가 거름(감사 판 6)**: `qakit.garbled_reason`(원문 추출이 깨진 문장 — 후보 추출에서 문장째 뺌) · `qakit.merge_value_sets`(범위·나열 수치를 한 정답 `value_set` 으로, 30자 초과면 구성원 전부 뺌) · `qakit.statement_source_ok`(참거짓 근거 문장은 끝맺은 글). 센 값은 measure `qagen.candidate_drops`.
- **시험**: `tests/test_cpt_criteria.py`(묶음·역방향·응용·열쇠·지표·추가 거름·거짓 값 재확인 + fake 종단) — 음성 대조는 「검사를 끄는 대역」·「묶음 1」·「일부러 바꾼 사실 id」. 새 꼴의 대역 동작(응용 상황 한 문장)은 `fakeqa.QagenFakeEngine`(공용 `gencore.FakeEngine` 를 건드리지 않음). 시험 보조 `qagen_testlib.params` 는 옛 시험이 한 사실 한 문항 기준이라 `forms_per_span = 1` 을 기본으로 줌.
- **오프라인 재생**(원격 호출 없음, 스크립트는 저장소 밖): 파일럿 조각 `output/chunk/pilot-chunks` 승인본과 감사 `work/p3-baseline/audit{4,5,6}` 에 옛(`qk-5`)·새(`qk-6`) 코드를 돌려 층별 후보·문항 자리 수와 합의 라벨 항목의 막힘을 셈 — 수치는 [`generation-common.md` 판 3.0](../../docs/design/generation-common.md).

## 판 3.2 — 응용을 「적용 판단」으로(감사 판 9 · D2-0464 응용 꼴) 구현 메모

- **발단**: 판 3.1 파일럿(Qwen 문답 판정 통과 40개)의 독립 감사 판 9(두 감사자, `work/p3-baseline/audit9`) — 엄격 결함은 일치 2(Q022 독일어 질문 · Q024 이웃 조각 이름으로 바꾼 거짓), 한쪽만 2(Q008 다른 규칙 별표 내용 · Q030 한정 조건 빠짐), **응용 12 중 10 이 두 감사자 일치 「상황만 씌운 조문 회상」**. 원인: 코드가 정한 정답이 규칙의 값 그대로라 상황 문장을 빼도 질문이 성립했음.
- **응용 = 상황 값과 규칙 값의 비교 판단**(`qakit.compare_spec`·`pick_situation`·`compare_holds`): 규칙 문장에 정수 값 + 단위(일·시간·분·초·주·개월·년·세·명·회·건·개·배·%·원·km 등)와 경계어(이내·이하·이상·미만·초과·까지·전까지·전에)가 있고 규범 문장(법령·행정규칙은 전부, 그 밖에는 「…하여야 한다」·「…할 수 있다」·「…로 한다」류)이면 응용 자리가 섬. 코드가 규칙 문장에 없는 **상황 값 x** 를 정하고(`sha256("app:<시드>:<자리 id>")` — 충족·위반 절반씩) 정답 「예」(기준 충족)/「아니오」를 `compare_holds` 로 정함. 모델은 x 가 든 짧은 상황 + 「…기준을 충족합니까?」 질문만 쓰고 **규칙의 값 N 은 질문에 쓰지 않음**. 레코드 정답 글은 「예. 규칙이 정한 기준은 「N일 이내」인데 상황의 값은 x일이므로 이 기준을 충족합니다.」(코드가 씀 — 규칙의 값을 꺼내 쓰는 연습). 버리는 경우(방향이 모호): 날짜·연도·경계어 없는 값(「임기는 2년」)·「전 N일 이내」·경계 값이 둘·단서(「다만」).
- **주체·정의 용어·결론·값 묶음을 정답으로 하는 응용은 폐지**(`FORM_KINDS["application"] = (number, boundary_pair)`) — 상황 속에서 그 값을 그대로 묻는 꼴은 결정적으로 회상 여부를 가릴 수 없고 감사에서도 회상이었음. 판례 「법리 → 사실 적용」 응용도 이 설계로는 만들 수 없음(판례 응용 6 → 0). 동반 꼴 고르기에서 응용이 설 수 있으면 먼저 고름(드문 꼴).
- **C1 `qg.application_ok` 확장**(`qakit.application_judgment_problem`): ① 적용 판단이 없는 응용(옛 꼴) ② 코드가 정한 상황 값이 질문에 없음 ③ 규칙의 값이 질문에 있음 ④ 값·무엇·누구·언제를 묻거나 의문형이 아님 ⑤ 충족 여부를 묻는 낱말이 없거나 위반·미달 등 반대 방향. 상황 값은 규칙 문장에 없는 값이라 `qg.fact_preserve`·상황 검사에는 근거 문장에 보태 줌. 왕복 답은 「예」/「아니오」(`roundtrip_match` 응용 분기·프롬프트 `qx-5`), 판정 후보에는 규칙의 기준·상황 값·코드 정답을 보임.
- **판정 점검 목록 V4**(`units.QJ_CHECKLIST_V4` = V3 + `application_judgment` — 응용 문항에 적용 판단이 있는가, 상황 문장을 지워도 성립하면 false): skill `qj-base` 9(여덟 항목)·`qj-form-application` 2 · 프롬프트 `qj-5`. 응용 아닌 꼴은 해당 없음(ok=true).
- **질문은 한국어**(`qakit.korean_problem`, C1 `qg.language_purity` 안): 글자 중 한글이 50% 미만이면 탈락(참거짓 진술은 정답 구절을 뺀 나머지로 봄). 정답 문장이 외국어면 프롬프트에 한국어 안내(`units._LANG_NOTE`)·`qg-base` 6.
- **거짓 진술의 바꾼 주체·용어는 같은 조각 안에서만**(`qakit.distractors(within=)`·`name_swap_supported`·`verify_item` 의 정답 구간 점검 `qg.span_in_source`): 옛 코드는 「근거 글에 없는 값」을 같은 문서 **다른 조각**에서 끌어와 이 맥락에서 성립 불가인 진술이 됐음(Q024). 새 코드는 이 조각에 낱말로 있는 같은 종류 이름만 쓰고, 다른 문장이 같은 내용을 그 이름에 대해 말하면(정답 문장 나머지와 글자 2-그램 절반 이상 겹침) 거짓이 아니므로 쓰지 않음. 숫자 값(`pick_alt`)은 이전처럼 근거에 없는 값(`reject_swap_value_in_evidence`). **주의: 같은 조각에서는 후보가 늘어 파일럿 조각 기준 주체·정의 용어 참거짓 자리가 10 → 약 45 로 늘어남 — 작은 감사 권고**.
- **값싸게 잡은 Q008·Q030**: Q008 은 `제N조(다른 규칙의 개정)` 아래 개정 문안(다른 규칙의 별표 내용)을 이 규칙의 값으로 묻은 것 → 후보 문장 거름 `amends_other_law`(법령·행정규칙만, 이유 `sentence:amends_other_law`). Q030 은 「2. 제1호에 따른 시험을 제외한 시험」 처럼 형제 호를 가리키는 목록 항목이라 한정(「제16조제4항제2호에 따른」)이 질문에서 빠짐 → `sibling_item_reference`(전체 경로 「제3조제1항제2호·제3호」는 아님, 이유 `sentence:sibling_item_reference`). 판정 skill 에도 두 줄 보탬.
- **시험**: `tests/test_v32_application.py`(38 — 비교 기준 읽기·상황 값 고르기·적용 판단 점검·한국어·거를 문장·감사 판 9 재생·방향 안내) + 옛 시험 갱신(응용 자리·참거짓 동반·skill 핀). 음성 대조는 옛 검사가 통과시키던 꼴(`application_problem`·`language_purity`·`foreign_script`·`sentence_low_value`)을 새 검사가 거름.
- **오프라인 재생(원격 호출 없음, 스크립트는 저장소 밖)**: 감사 판 9 시트에 새 검사를 돌려 응용 12 전부(적용 판단 없음)·한국어 아님 Q022·바꾼 이름 조각 밖 Q024·다른 법령 개정 Q008·형제 호 Q030 이 걸리고, 감사자 둘 다 정상으로 본 응용 아닌 문항은 하나도 안 걸림. 파일럿 조각(370, 500자 이상, 시드 0·조각당 3·사실당 2꼴)의 문항 자리: 응용 123 → 31, 전체 747 → 723.

## 판 3.3 — 감사 판 11 결함 여섯 가지·식별형 응용·주제 이름 구현 메모

> 판 3.4(D2-0469)에서 사건 수치 바꿈·질문-답 종류·주제 이름 탈락은 기록만, 식별형 응용·「또는」 갈래는 되돌림 — 아래 「판 3.4」가 현재 동작. 법령명 키 고침·주제 이름 재료·명사구 규칙은 그대로.

- **발단**: 판 3.2 파일럿(통과 326/607)의 독립 감사 판 11(두 감사자, `work/p3-baseline/audit11`, 40개) — 엄격 결함 일치 Q021 · 한쪽만 Q031·Q017·Q002 · 두 감사자 일치 key_not_named 13. 코드: `qakit` `qk-9` · 프롬프트 `qg-6`·`qx-6`·`qj-6` · skill 판 올림(자세한 목록과 설계는 [`docs/tools/qagen.md` 판 3.3 회차 메모](../../docs/tools/qagen.md)). 공용 `gencore.py`·`factcheck.py` 는 손대지 않음(두 도구 사본 바이트 같음).
- **오프라인 재생**(원격 호출 없음, 스크립트는 저장소 밖 — `/tmp`): 감사 시트의 조각 원문 + `unit_key` 로 옛(`git archive HEAD` 의 `qk-8`)·새(`qk-9`) `assign_slots`·`text_checks`(C1)를 돌려 비교. 결과:
  - Q021 자리 소멸(바꿔 넣는 이름 규칙) · Q017 사건 인용 문장의 수치 거짓 바꿈이 서지 않음(참거짓 자리가 값 묻기로 바뀜) · Q031 `qg.answer_not_in_question`(질문-답 종류 불일치) 걸림 · Q002 같은 규칙의 응용이 「19세 미만」 갈래를 「예」(9세)로만 만듦 — 「아니오」(38세)는 안 나옴.
  - 감사자 둘 다 엄격 정상 36문항: 새로 걸리는 것은 11 이고 **전부 `qg.key_named`**(엄격 사유로 새로 걸린 정상 0). 11 중 8 은 두 감사자가 key_not_named 로 표시한 문항(Q015·Q023·Q026·Q027·Q032·Q035·Q036·Q039), 2 는 한쪽만 표시(Q029·Q037), **1 은 표시 없는 정상(Q003 — 「관련법이 정한 …」 로 법령 이름을 가리키기만 함)**. 즉 새 `key_named` 는 key_not_named 표시 문항의 다수를 겨누지만 표시 없는 정상 문항 1/20 을 오탐함(감사 라벨 자체가 soft 항목이라 둘이 어긋남 — 걸리면 재시도 피드백에 주제 이름을 주므로 문항이 곧바로 죽지는 않음).
  - key_not_named 13개: 새 지시(주제 이름·법령 이름·별표 안내)가 붙는 것 12, 새 C1 이 걸리는 것 8(Q015·Q023·Q026·Q027·Q032·Q035·Q036·Q039), 자리 자체가 사라지는 것 1(Q021), 안내만 붙고 질문이 이미 글머리 낱말을 가져 통과하는 것 4(Q002·Q016·Q018·Q024).
  - 판 3.2 에서 잡던 것(audit9)은 `tests/test_v32_application.py` 재생이 그대로 통과(응용 12 전부·Q022·Q024·Q008·Q030 걸림, 정상 0 거름).
- **꼴별 자리 수**(조각 370, 시드 0, 조각당 3, 사실당 2꼴): 옛 723 → 새 699 — 응용 31 → 39(식별형 6 + 값 비교 33), 참거짓 312 → 294, 구절 94 → 87, 역방향 44 → 39, 값 234 → 233, 객관식 8 → 7. 정의 용어 후보 6 개가 「부사어 조사로 끝남」 으로 빠짐(`qagen.candidate_drops` 의 `definition:adverbial_particle`).
- **판정 skill 효과는 미측정**(원격 호출 금지). 새 판정 지시(`qj-base` 10 의 질문-답 종류·주제 이름, `qj-form-truefalse` 8 의 사건 고유 값 거짓 바꿈, `qj-form-application` 3 의 식별형·「또는」)는 파일럿 재실행에서만 잼.
- **시험**: `tests/test_v33_fixes.py`(명사구·사건 인용 수치·질문-답 종류·「또는」 갈래·식별형 나누기/자리/점검/종단·주제 이름·법령 이름 키·별표·피드백·감사 판 11 재생, 시험마다 음성 대조) + 옛 시험의 판 번호 핀·응용 주체 종류·판례 fixture(`PREC_TEXT` 에 경계어 문장 하나 추가) 갱신.

## 판 3.4 — 규칙 정리(D2-0468 ⑤·D2-0469) 구현 메모

- 정리안: [docs/research/2026-11-14_qagen-rule-consolidation.md](../../docs/research/2026-11-14_qagen-rule-consolidation.md) · 자세한 변경·재생 표는 [`docs/tools/qagen.md` 판 3.4 회차 메모](../../docs/tools/qagen.md). 코드 `qakit` `qk-10` · 프롬프트 `qg-7`·`qx-7`·`qj-7` · skill 판 올림. 공용 `gencore.py`·`factcheck.py` 는 손대지 않음(rephrase 와 바이트 같음).
- **되돌림**: 식별형 응용·「또는」 갈래(자리·C1·프롬프트·skill·시험) → 판 3.2 값 비교 응용. **기록만**: 판례 사건 수치 거짓 바꿈(`case_value_swap`)·질문-답 종류(`answer_kind`)·일반 역할어 정답(`generic_role_answer`)·주제 이름 없음(`topic_name_missing`) — 탈락·자리 막기 없음, `measures.json` 의 `qagen.rules_recorded` 와 채택 문항 `meta.gen.recorded` 에 남음. **삭제**: 익명·사건 금액 3종·결론 사건 한정(0발동, 삭제 전후 자리 집합 동일 확인). **통합**: 거름 이유 이름 50 → 35(문서 번호·사건 사실 4묶음·숫자 4묶음·날짜·조각 이름·문맥 귀속+지시어 한 호출).
- **주제 이름 고침**: 안내에서 조항 제목·숫자 머리글·정답과 겹치는 이름을 뺌 · `qg.fact_preserve` 비교 전에 질문 속 법령 이름·별표 표지·주제 이름을 가림(`units.mask_names`). **서지 질문 오탐 고침**: 조건 문맥의 `결정일부터`·`발행하는`.
- **오프라인 재생**(저장소 밖 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/ruleqa/v34/`): 판 3.3 파일럿 저장 기록 첫 C1 통과 70.8%(413/583, 재생이 정확히 재현) → 새 코드 79.7%(443/556, 새로 걸리는 정상 0). 개발 묶음(낙관적): 결함 18 중 13 막음·정상 152 중 45 막음(판 3.3 코드 14·73, 판 3.2 코드 12·44).
- **자리 수가 달라짐**: 조각 370·시드 0·조각당 3·사실당 2꼴 — 판 3.3 699 → 새 705(응용 39 → 31, 참거짓 294 → 304 …, 판 3.2 는 723; 차이 18 은 판 3.3 에서 남긴 명사구 규칙 — 문장 머리 부사 목록 55 → 83 + 정의 용어·바꿔 넣는 이름 검사 — 이 둘을 끄면 총 723 으로 판 3.2 와 같음).
- 설정 배선 필요 없음(config 키 추가 없음). 시험: `tests/test_v34_cleanup.py` 신규(음성 대조 포함).


## 판 3.5(묶음 version 3.6) — D2-0492 ② 「A」 한 번만 고침 구현 메모

- 자세한 변경·재생 수치는 [`docs/tools/qagen.md` 판 3.5 회차 메모](../../docs/tools/qagen.md). 공용 엔진 사본(`_vendor`)·`qakit`(`qk-10`)·생성 칸 프롬프트(`qg-7`)·생성 skill 은 그대로.
- **주제 이름 안내 끔**: 새 파라미터 `topic_name_hint`(기본 false). 끄면 `attach_topics` 를 부르지 않아 생성 안내의 주제 이름 부분·기록만 규칙 `topic_name_missing`·이름 가리기가 함께 빠진다(법령·별표 이름 안내는 그대로).
- **판정 대조 표**: context 플러그인 `qg.align`(`qgalign.py`·`plugins_judge.py`) — 근거 문장 ↔ 질문, 정답(거짓 값을 넣은 근거 문장·응용 기준 ↔ 상황 값), 출처 위치(본칙/부칙·조문·별표·바로 앞/뒤 머리글). 판정 프롬프트 `qj-8`·스키마 `pairs`·점검표 V5(`position_kept`·`false_value_false`). 판정은 도구 반복 그대로.
- 시험: `tests/test_v35_align_topic.py` 신규, 옛 시험의 판·skill 판·점검표 핀 갱신.
