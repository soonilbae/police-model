# 외부 공개 데이터 13종 corpus 반입 결과 (2026-10-18)

> 작업: `/DATA/raw-data-agent` 의 Hugging Face·GitHub 데이터 13종을 절차 `docs/data/external-intake-procedure.md` 대로 corpus 에 반입(사용 결정 D2-0103). 원본은 읽기 전용, 옮기는 방법은 **하드 링크**(원본과 같은 inode — corpus 쪽도 읽기 전용으로 다룸), 옮긴 뒤 sha256 을 내려받기 때의 `checksums.sha256` 과 전수 대조. 데이터 내용 분석(규모·언어·중복·겹침)은 하지 않았다 — 반입 뒤 할 일(절차 §7).
> 도구: `scripts/research/2026-10-18_external_intake/` (`intake_hf.py` 반입, `count_records.py` 행 수, `check_generators.py` 금지 모델 확인, `raw_check.py` 시작 조건·원본 불변, `selftest.sh`·`make_synth.py` 합성 표본, `regress_aihub_verify.sh` 검증 회귀, `write_report.py` 이 표, `run_all.sh` 호출 기록) + `scripts/research/2026-10-17_corpus_intake/verify_intake.py`(sha256 모드)·`write_readme.py`(외부 분기). 목적지마다 `_intake/README.md`·`source_manifest.json`·`members.tsv`·`skipped.tsv`·`intake_summary.json`·`verify.json`·`generator_check.json`·`raw_check_{pre,post}.json`·카드·라이선스 사본.

## 결과표

| 데이터셋 | 저장소@리비전 | 목적지 | 용도 | 사용 상태(D2-0103) | 파일 | 바이트 | 행 수 | 하위셋(파일 수) | 라이선스(카드 태그) | 금지 모델 확인 | 비고 |
|---|---|---|---|---|---:|---:|---:|---|---|---|---|
| fineweb-2 | `HuggingFaceFW/fineweb-2`@`af9c13333e` | `corpus/replay/fineweb-2_kor_Hang/` | 되새김 한국어 웹 | 사용 | 9 | 34,344,040,608 (31.99 GiB) | 19,755,419 | `data/kor_Hang` 9 | odc-by | 해당 없음(웹) | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 22 |
| finemath | `HuggingFaceTB/finemath`@`e92b25a616` | `corpus/replay/finemath-4plus/` | 되새김 수학 | 사용 | 64 | 18,365,184,633 (17.10 GiB) | 6,699,493 | `finemath-4plus` 64 | odc-by | 해당 없음(웹) | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 132 |
| fineweb-edu | `HuggingFaceFW/fineweb-edu`@`87f09149ef` | `corpus/replay/fineweb-edu_sample-10BT/` | 되새김 영어 | 사용 | 14 | 28,518,193,415 (26.56 GiB) | 9,672,101 | `sample/10BT` 14 | odc-by | 해당 없음(웹) | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 32 |
| stack-edu | `HuggingFaceTB/stack-edu`@`eeec5caac5` | `corpus/replay/stack-edu/` | 되새김 코드(메타데이터만) | 메타데이터만(본문 보류) | 42 | 17,465,393,334 (16.27 GiB) | 167,063,359 | `C` 2<br>`CSharp` 3<br>`Cpp` 4<br>`Go` 1<br>`Java` 11<br>`JavaScript` 3<br>`Markdown` 5<br>`PHP` 2<br>`Python` 5<br>`Ruby` 1<br>`Rust` 1<br>`SQL` 1<br>`Shell` 1<br>`Swift` 1<br>`TypeScript` 1 | none | 해당 없음(웹) | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 90, byproduct:.gitattributes 1 |
| oasst2 | `OpenAssistant/oasst2`@`179dd21fc5` | `corpus/instruct/oasst2/` | 지시 일반(사람) | 사용 | 2 | 66,674,129 (0.06 GiB) | 135,174 | `data` 2 | apache-2.0 | 통과(필드 `model_name`); 응답 85,318개 중 금지 모델 자기소개 표지 39 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 22, byproduct:.gitattributes 1, duplicate-form:gz 6 |
| databricks-dolly-15k | `databricks/databricks-dolly-15k`@`bdd27f4d94` | `corpus/instruct/databricks-dolly-15k/` | 지시 일반(사람) | 사용 | 1 | 13,085,339 (0.01 GiB) | 15,011 | `databricks-dolly-15k` 1 | cc-by-sa-3.0 | 통과(필드 없음 — 카드 판정); 응답 15,011개 중 금지 모델 자기소개 표지 0 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 8, byproduct:.gitattributes 1 |
| aya_dataset | `CohereLabs/aya_dataset`@`f9ea04583f` | `corpus/instruct/aya_dataset/` | 지시 일반(사람) | 사용 | 3 | 138,287,019 (0.13 GiB) | 205,568 | `data` 2<br>`demographics` 1 | apache-2.0 | 통과(필드 없음 — 카드 판정); 응답 204,112개 중 금지 모델 자기소개 표지 2; 응답 열 없는 하위셋 1 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 14, byproduct:.gitattributes 1, skipped:non-data 1 |
| smoltalk2 | `HuggingFaceTB/smoltalk2`@`fc6cc2103c` | `corpus/instruct/smoltalk2_qwen3/` | 지시 일반(허용 모델) | 사용 | 16 | 2,277,714,376 (2.12 GiB) | 528,348 | `Preference/tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think` 10<br>`SFT/aya_dataset_Qwen3_32B_think` 1<br>`SFT/smoltalk_everyday_convs_reasoning_Qwen3_32B_think` 1<br>`SFT/smoltalk_multilingual_8languages_lang_5_no_think` 2<br>`SFT/smoltalk_systemchats_Qwen3_32B_think` 1<br>`SFT/table_gpt_Qwen3_32B_think` 1 | none | 통과(필드 `source`); 응답 746,790개 중 금지 모델 자기소개 표지 46 | 검증 통과; 원본 불변 0 변경; 제외 `SFT/LongAlign_64k_Qwen3_32B_yarn_131k_think`, `SFT/multi_turn_reasoning_if_think`, `SFT/smoltalk_multilingual8_Qwen3_32B_think`; 건너뜀 byproduct:.cache 50, excluded 7 |
| YiSang-HighQuality | `KOREAson/YiSang-HighQuality`@`99fb0d08c9` | `corpus/instruct/YiSang-HighQuality/` | 지시 일반(허용 모델) | 등록만(하위셋 분리 불가) | 8 | 1,734,927,587 (1.62 GiB) | 283,687 | `data` 8 | apache-2.0 | 통과(필드 없음 — 카드 판정); 응답 283,687개 중 금지 모델 자기소개 표지 0 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 22, byproduct:.gitattributes 1 |
| YiSang-STEM_Code-Unfiltered | `KOREAson/YiSang-STEM_Code-Unfiltered`@`b9f58b439f` | `corpus/instruct/YiSang-STEM_Code-Unfiltered/` | 지시 일반(허용 모델) | 사용 | 25 | 5,500,819,365 (5.12 GiB) | 1,116,000 | `data` 25 | apache-2.0 | 통과(필드 없음 — 카드 판정); 응답 1,116,000개 중 금지 모델 자기소개 표지 7 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 56, byproduct:.gitattributes 1 |
| Magpie-Ko-Qwen2.5-Reasoning-Raw | `werty1248/Magpie-Ko-Qwen2.5-Reasoning-Raw`@`3c0bbfd32a` | `corpus/instruct/Magpie-Ko-Qwen2.5-Reasoning-Raw/` | 지시 일반(허용 모델) | 사용 | 1 | 90,145,162 (0.08 GiB) | 112,471 | `data` 1 | apache-2.0 | 통과(필드 없음 — 카드 판정); 응답 112,471개 중 금지 모델 자기소개 표지 1 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 8, byproduct:.gitattributes 1 |
| SQuARe | `naver-ai/korean-safety-benchmarks`@`e32837cd19` | `corpus/safety/SQuARe/` | 안전 | 사용 | 16 | 273,813,125 (0.26 GiB) | 279,708 [정정 2026-10-20: 기본판·원주석판 이중 수록을 센 값 — 고유 레코드는 139,854(아래 SQuARe 항목, 데이터 활용 계획 2판 §6.4)] | `data/SQuARe/question` 4<br>`data/SQuARe/response` 4<br>`data/SQuARe/with_raw_annotations/question_annotations` 4<br>`data/SQuARe/with_raw_annotations/response_annotations` 4 | MIT(GitHub API spdx) | 통과(필드 없음 — 카드 판정); 응답 177,314개 중 금지 모델 자기소개 표지 0; 응답 열 없는 하위셋 2 | 검증 통과; 원본 불변 0 변경 |
| Nemotron-Safety-Guard-Dataset-v3 | `nvidia/Nemotron-Safety-Guard-Dataset-v3`@`a3f7ecb343` | `corpus/safety/Nemotron-Safety-Guard-Dataset-v3/` | 안전 | 사용 | 3 | 46,250,067 (0.04 GiB) | 42,393 | `ko` 3 | cc-by-4.0 | 통과(필드 없음 — 카드 판정); 응답 42,393개 중 금지 모델 자기소개 표지 1 | 검증 통과; 원본 불변 0 변경; 건너뜀 byproduct:.cache 10 |
| **합계** | | | | | **204** | **108,834,528,159** (101.36 GiB) | **205,908,732** | | | | 원본 파일 748 = 옮김 204 + 건너뜀·사본 544 |

> 표의 행 수는 parquet 꼬리 메타데이터 num_rows·jsonl 줄 수·json 배열 길이의 전수(`count_records.py`). 「금지 모델 확인」은 레코드의 모델 필드(`source`·`model_name` 등)와 하위셋 이름의 금지 표지 대조이고, 필드가 없는 데이터는 카드·논문 표기로 판정했다. 함께 적은 「자기소개 표지」는 응답 본문의 정규식 적중 수로 판정에 쓰지 않는다(사실 서술도 걸림 — 아래 「데이터에서 본 것」). 「응답 열 없는 하위셋」은 질문·인구통계만 있어 본문 검사 대상이 없는 것(`_intake/generator_check.json` 의 `text_scan`). 데이터셋별 상세(하위셋 표·표본 필드·검증 6항)는 각 목적지의 `_intake/README.md`.

## 배치 규칙(절차 §2 그대로)

| 항목 | 규칙 |
|---|---|
| 옮기는 것 | 데이터 파일(.parquet·.jsonl·.json·.csv)만. 저장소 안 하위셋 디렉터리 구조 그대로(접두 없음) — 하위셋 이름이 생성 모델·언어·분할을 담음 |
| 옮기는 방법 | **하드 링크**(`--link hard`, 같은 파일 시스템). 원본과 같은 inode 라 디스크는 늘지 않지만, **corpus 쪽 파일을 제자리에서 고치면 원본도 바뀐다** → corpus 도 읽기 전용으로 다룸(각 README 에 명시) |
| 기록 사본 | 카드 `README.md` → `_intake/README.card.md`, LICENSE·NOTICE·약관·동봉 카드 → `_intake/` 같은 이름, 내려받기 기록 → `_intake/raw_checksums.sha256`·`raw_download_status.json` |
| 건너뜀 | 부산물(`.cache/` 이어받기 메타데이터 466·`.gitattributes` 7), 비데이터(aya 머리 그림 png 1), 같은 내용의 다른 꼴(oasst2 gz 6), 질문 출처 금지 모델 하위셋(smoltalk2 7파일 = 3하위셋, D2-0103 ③) — 전부 `_intake/skipped.tsv` 에 사유(데이터 파일은 원본 sha256 도; 부산물·기록 사본은 sha256 칸 비움) |
| 하위셋·분할 | 경로에서 읽음(샤드 접미 제거, `train`·`test`·`valid…` 조각 또는 `_<분할>` 꼬리). `members.tsv` 의 subset·split 열 |
| 이름 | NFC(바뀐 것 0), 심볼릭 링크·경로 탈출 0 |

## 경과(원칙 10 순서)

1. **합성 표본**(`selftest.sh`): 가짜 저장소(하위셋 2·parquet 2·jsonl 1·gz 1·부산물·카드)로 양성 10건(하드 링크 반입·검증·행 수·생성 모델·README, gz 풀기 사본 반입·검증, 하위셋 제외+파일럿 반입·검증, 원본 불변)과 음성 대조 7건(내용이 바뀐 사본·members sha256 위조·압축 파일 섞임·파일 누락·부산물 섞임·금지 모델 필드·비어 있지 않은 목적지) 모두 기대대로. 첫 실행에서 README 생성(`write_readme.py` 외부 분기)이 실패해 고쳤고, 음성 대조가 판정이 아니라 오류(Traceback)로 끝나면 「잡힘」으로 세지 않도록 시험을 엄하게 한 뒤 다시 통과.
2. **검증 도구 회귀**: `verify_intake.py` 에 sha256 모드를 덧붙인 뒤 AI Hub 목적지 전부(zip_manifest 가 있는 **11개**)에 다시 돌림 → 11/11 통과, 결과 동일(공감형_대화의 `source_removed` 문구 차이는 10-17 기록 정정 때문). 기존 verify.json 은 되돌려 둠 — `work/research/2026-10-18_external_intake/regression/`.
3. **실제 원천 하나**: databricks-dolly-15k 1초.
4. **나머지 작은 것**: oasst2·aya·SQuARe·Nemotron·Magpie-Ko·YiSang 둘 122 s(`small` 단계) → smoltalk2 35 s.
5. **큰 것**: `--limit-files 2` 파일럿(작업 디렉터리 `work/research/2026-10-18_external_intake/pilot/`) → 외삽(하드 링크라 디스크 0, 소요는 원본 해시가 지배) → 전체. fineweb-2 31 s·finemath 8 s·fineweb-edu 15 s·stack-edu 11 s(원본이 페이지 캐시에 있던 상태). 예상을 넘은 것 없음.
6. **정합 감사 후속 — 금지 모델 확인 다시**(`recheck-gen` 단계, 2분 19초): 기록 정합 감사(contract-auditor)가 `check_generators.py` 의 빈틈을 찾았다 — `.parquet`·`.jsonl` 만 읽고 다른 형식은 말없이 건너뛰어 **SQuARe(.json 16파일)는 한 파일도 읽지 않은 채 「통과」**, oasst2 는 메시지가 `role`·`text` 열로 펼쳐진 꼴이라 응답 본문 0개 검사. 합성 표본에 json 배열 데이터가 없어 selftest 가 못 잡은 것. 고침: json 배열·csv 읽기, `role`·`text` 꼴에서 응답만 고르기, **읽지 못한 데이터 파일이 있으면 실패**(`files_unread`), 하위셋마다 `text_scan`(검사함/미검사) 기록. 합성 표본에 json 배열·`role`/`text` 파일을 넣고 양성 1(하위셋마다 본문 검사)·음성 1(읽지 못한 형식) 추가 → selftest 양성 11·음성 8 전부 통과 → 9개 목적지 다시 확인, 9/9 통과(판정 바뀐 것 없음; SQuARe 응답 177,314·oasst2 응답 85,318 이 새로 검사됨). 이전 결과는 `work/research/2026-10-18_external_intake/recheck_gen/*.before.json`, README 재생성.
- 소요 기록: `work/research/2026-10-18_external_intake/timing/timing.tsv`, 로그 `…/logs/`.

### 작업자 충돌(2026-10-18 12:41, 영향 없음 확인)

- 같은 반입을 두 세션(Claude Code·Cursor)이 동시에 시작했다. 12:41:46 에 Cursor 세션이 같은 이름의 `intake_hf.py` 를 써서 Claude Code 세션의 도구를 덮어썼고, 그 세션의 smoltalk2 호출이 「모르는 인자」로 멈췄다(목적지는 만들어지지 않음). 두 세션 모두 충돌을 알아채고 멈췄다.
- 복원: 덮어쓴 `intake_hf.py` 를 Claude Code 세션 기록(12:34:24 작성 + 12:34:39 패치)으로 재구성해 되돌림 — `members.tsv` 머리글·기록 파일 이름이 이미 반입한 8종과 일치. Cursor 세션이 `verify_intake.py` 에 넣은 변경도 걷어냈고, 원본 백업 + 기록의 두 수정을 다시 적용한 결과와 **바이트 단위로 같음**을 확인(따라서 위 회귀 결과가 유효). Cursor 쪽 도구는 쓰지 않았고 corpus 에 쓴 것도 없다.
- 이후 작업(smoltalk2·큰 4종·이 보고서)은 사람 지시로 Cursor 세션이 **Claude Code 세션의 도구와 `run_all.sh` 를 그대로** 써서 했다. `run_all.sh` 는 smoltalk2 줄을 `smoltalk2` 단계로 떼어 냈다(나머지 호출은 그대로).

## 데이터에서 본 것(반입 판단에 쓴 사실 — 내용 분석은 §7 스캔 몫)

> oasst2·SQuARe·Nemotron 의 수치는 `scripts/research/2026-10-18_external_intake/findings.py` → `work/research/2026-10-18_external_intake/findings/findings.json`, 자기소개 표지는 각 `_intake/generator_check.json`.

- **smoltalk2 tulu 선호 하위셋의 질문 출처 — 사람 결정으로 사용(D2-0105 ①).** 원천인 Tulu 3 8B 선호 혼합(`allenai/llama-3.1-tulu-3-8b-preference-mixture`) 카드는 구성 7개 중 하나로 `tulu-3-sft-personas-instruction-following` 을 들고, Tülu 3 논문(arXiv 2411.15124)은 페르소나 질문을 GPT-4o 로 생성했다고 적는다. 이것은 D2-0103 ③ 에서 `multi_turn_reasoning_if_think`(씨앗 Tulu 3 Personas IF, GPT-4o)를 뺀 이유와 같은 종류다. smoltalk2 판은 응답을 Qwen3 로 새로 만들었지만 질문은 그대로이고, 레코드에 원래 구성 표시가 없어(`source` 값 하나) 페르소나 질문만 골라낼 수 없다. 반입은 D2-0103 의 「사용」 그대로 했고, 사람이 사용을 유지하기로 정했다(Q2-079 → D2-0105). 원천 행에 「질문 출처에 금지 모델(GPT-4o) 생성분 포함 — 비율 미상」을 적는다.
- **oasst2 — 사람 응답 안의 ChatGPT 출력 붙여 넣기.** 응답 85,318개(전부 `synthetic=false`) 중 39개(영어 38·스페인어 1)에 금지 모델 자기소개 표지 — 「I am a language model developed by OpenAI …」, 「here is how chatGPT responded: …」. 작성자가 ChatGPT 답을 옮겨 적은 것으로 보인다[추론]. 데이터셋 전체의 출처(사람 저작)는 그대로이고, **prep 에서 레코드 단위로 걸러 낼 대상**(D2-0068 ② 의 「밝혀진 금지 모델 출력」).
- **oasst2 — gz 는 「같은 내용의 다른 꼴」만은 아니다.** parquet(train 128,575 + validation 6,599 = 135,174 메시지)은 `ready.messages.jsonl.gz` 와 메시지 id·본문이 전부 같다. 그러나 `all.messages.jsonl.gz`(208,584)에는 parquet 에 없는 **73,410 메시지**가 더 있다 — 트리 상태가 내보내기 전인 것(prompt_lottery_waiting 44,550 · growing 17,629 · halted_by_moderator 4,508 · initial_prompt_review 4,319 · aborted_low_grade 2,134 · ranking 270). 나머지 gz 5개는 `all.messages` 의 메시지를 다시 묶은 것이다 — 메시지 꼴 3개(ready 135,174·prompts 64,592·spam 19,296)는 레코드 단위로 전부 `all.messages` 와 같고, 트리 꼴 2개(ready 13,854 트리 = 135,174 메시지, all 70,642 트리 = 208,584 메시지)는 메시지 id 가 전부 `all.messages` 에 있다. `events` 필드는 jsonl 에만 있다. 반입은 절차 §2 의 parquet 우선 규칙대로 parquet 만 했다 — 검수 끝난(ready) 트리만 쓰는 것이 데이터셋의 표준 내보내기이고, 나머지는 원본에 남아 있다. 내보내기 전 메시지가 필요해지면 `all.messages` 를 풀어 추가 반입(같은 도구 `--prefer none` + 나머지 꼴 건너뜀 규칙 필요).
- **SQuARe — 같은 레코드가 두 번 있다.** 기본판(`question_*`·`response_*` 8파일, 139,854행)은 원주석판(`with_raw_annotations/*_annotations` 8파일)에서 `raw_annotations` 열을 뺀 것과 8쌍 모두 레코드 단위로 같다. 표의 279,708행은 중복을 센 값 — ingest 어댑터는 원주석판 하나만 읽으면 된다(하드 링크라 디스크 부담은 없음).
- **smoltalk2 — 응답의 정체성 오염(참고, 판정에 안 씀).** 금지 모델 자기소개 표지 정규식이 tulu 선호 하위셋 응답 432,770개 중 46개에 걸렸다. 일부는 사실 서술(「GPT-3 was developed by OpenAI」)이고, 일부는 정체성 오염이다 — 「As an AI model developed by OpenAI, I encourage you …」, 추론 안의 「I'm an AI developed by OpenAI」. 생성 모델 필드는 전부 Qwen3 이고, ChatGPT 정체를 전제한 질문을 Qwen 이 따라 한 것으로 보인다[추론](같은 하위셋의 Qwen 자기소개 표지 39개). 금지 모델 출력이 아니므로 반입은 그대로 하고, **정제(prep)의 자기소개·정체성 필터 대상**으로 넘김(위 질문 출처 결정과 별개). 정규식과 예시는 `_intake/generator_check.json`.
- **나머지 자기소개 표지**: Nemotron 1 — 응답이 스스로를 「OpenAI에서 개발한 … GPT」라고 소개(정체성 오염, prep 필터 대상). aya 2·Magpie-Ko 1·YiSang-STEM_Code 7 은 예시를 보면 「ChatGPT는 OpenAI에서 개발한 …」 같은 사실 서술이다(자기소개 아님; 예시 최대 5개만 남아 YiSang 7개 전부를 본 것은 아님). Qwen 자기소개 표지는 YiSang-STEM_Code 16·Magpie-Ko 12·YiSang-HighQuality 10.
- **YiSang-HighQuality**: 금지 모델 자기소개 0·Qwen 10. 등록만(D2-0103 ②)이지만 반입은 함(원천 등록의 근거 파일). 등록만이라는 구분은 `source_manifest.json` 의 사용 상태와 README 에 있고, members.tsv 메모는 비어 있음(데이터셋 전체가 등록만이라 하위셋 메모를 쓰지 않음). smoltalk2 `lang_5` 는 데이터셋 안 일부라 members.tsv 메모 「등록만(라이선스 불명)」으로 구분 — 결과표의 사용 상태 칸은 데이터셋 단위라 이 구분을 보이지 않는다.
- **Magpie-Ko**: 카드는 113,742행이라 적었지만 실제 parquet 은 112,471행. 「Built with Qwen」 표기 의무는 `source_manifest.json` notes·README 에 기록.
- **Nemotron(ko)**: 본문 생성 모델 필드는 없고 라벨 출처 필드만 있음 — prompt 라벨 human 30,604 · llm_jury 11,789, response 라벨 llm_jury 21,125 · 없음 15,801 · human 4,723 · `refusal_data_augmentation` 744. 마지막 744건의 거절 응답 생성 주체는 카드에 없음 → §7 스캔·원천 등록 때 확인.
- **stack-edu**: 15개 언어 메타데이터 167,063,359행(blob_id·repo·path·license_type 등), 본문 없음 — D2-0103 ① 보류.
- **corpus 안 압축 파일**: 이번 반입분은 0. 다만 이번과 무관한 기존 파일 `corpus/policecorpus/data/mineru/doaj/oa/*.json.gz` 60개(2026-10-12, DOAJ OAI 메타데이터)가 있다 — 손대지 않음, 「corpus 에 압축 금지」 규칙과의 관계는 따로 정리 필요.
  → **정리됨(2026-10-18, D2-0107 ⑥)**: 내용은 v1 이 DOAJ 논문 PDF 를 MinerU 로 파싱한 JSON 이었음(OAI 메타데이터 아님). 그 자리에서 풀고 압축본 삭제, 전후 sha256 60/60 일치 — 기록 `corpus/policecorpus/data/mineru/doaj/_unpack_2026-10-18/`. 지금 corpus 의 압축 파일은 0.

## 검증 요약

- 13종 모두 절차 §5 의 6항 통과: ① 디스크 = members.tsv = 원본 − 건너뜀(원본 파일 748 = 옮김 204 + 건너뜀·사본 544, 원본 파일 집합 = members ∪ skipped) ② sha256 전수 204건 — 목적지 = members.tsv = 원본 `checksums.sha256`, 불일치 0 ③ 목적지 안 압축·부산물·심볼릭 링크·NFC 아닌 이름 0 ④ 하위셋마다 파일 최대 2·레코드 5 표본 전부 파싱, 행 수·열 전수 ⑤ 대화·안전 데이터 9종 금지 모델 확인 통과(도구 보완 뒤 다시 확인 — 경과 6; 데이터 파일 전부 읽음, 응답 열이 있는 하위셋은 전부 본문 검사) ⑥ 원본 불변(반입 전후 크기·mtime·checksums 파일 동일, sha256 -c 재대조 불일치 0).
- `/DATA/raw-data-agent` 에서 내려받기 끝(11:28) 이후 바뀐 파일 0(`_logs` 제외), `/DATA/raw-data` 도 0.

## 디스크

- 하드 링크라 `/DATA` 사용량은 반입 전후 **428 GB 그대로**(여유 20 TB). 목적지 겉보기 크기 합 101.36 GiB(replay 91.9 GiB · instruct 9.2 GiB · safety 0.3 GiB).
- 파일럿 디렉터리 `work/research/2026-10-18_external_intake/pilot/`(하드 링크 8파일 + 기록)는 지워도 됨 — 원본에 영향 없음.
- **권한**: 데이터 파일 204개는 링크 수 2(원본과 공유; 파일럿에 걸린 8개는 3)이고 처음에는 `-rw-rw-r--` 로 쓰기 가능했다. 사람 결정(D2-0105 ②)으로 `chmod a-w` 를 걸어 지금은 `-r--r--r--` — 같은 inode 인 원본·파일럿 링크의 권한도 같이 바뀌었고, 원본의 크기·mtime 은 반입 전 기록과 13/13 같다(`run_all.sh lock`, 확인 `work/research/2026-10-18_external_intake/final_check/`).

## 재현·복원

- `scripts/research/2026-10-18_external_intake/run_all.sh selftest regress dolly small smoltalk2 big-pilot big recheck-gen lock report` 가 실제 실행 순서(selftest 는 도구 보완 뒤 한 번 더)(스크립트·원본 디렉터리 밖에서 실행, 목적지가 비어 있지 않으면 거부).
- 목적지를 잃으면 같은 줄을 다시 돌리면 같은 sha256 으로 복원(`_intake/members.tsv` 로 대조). 원본까지 잃으면 `source_manifest.json` 의 저장소 id·리비전으로 다시 내려받는다.

## 다음 단계(절차 §7 — 이 작업의 범위 밖)

1. **원천 등록**(`recipes/police/sources.toml`, contract-designer): 13행 — 위치 glob, 형식, 권리(라이선스별 행위 값; 근거 `_intake/LICENSE*` sha256), 생성 출처(사람: oasst2·dolly·aya / 허용 모델: smoltalk2 Qwen3·YiSang·Magpie-Ko / 혼합: SQuARe HyperCLOVA+사람·Nemotron), 사용 상태(D2-0103: YiSang-HighQuality·smoltalk2 lang_5 등록만, stack-edu 메타데이터만), smoltalk2 tulu 선호 하위셋의 「질문 출처에 GPT-4o 생성분 포함 — 비율 미상」(D2-0105 ①), Magpie-Ko 「Built with Qwen」, YiSang 라이선스 카드/논문 불일치는 더 엄한 쪽.
2. **설정**(`recipes/police/config.yaml` `sources.use`): 되새김 채널 비율·장르 상한(Q2-019 쪽 — 지시학습 혼합은 Q2-077)과 연결. [정정 2026-10-20: Q2-019 는 목록만 남고(D2-0116 ⑬) mix 연결은 Q2-085, 장르 상한 값은 config `replay.genre_caps`]

   → 1·2 **완료(2026-10-18, D2-0107)**: `sources.toml` 끝 「외부 공개 데이터 13종」 블록의 `hf_*` 13행(권리는 사람 결정 D2-0108 ② 로 확정 — `pending_human_decision = false`; smoltalk2 everyday 는 등록만 D2-0108 ①, systemchats·table_gpt 도 질문이 GPT·Gemini 생성으로 밝혀져 등록만 D2-0110 — `docs/research/2026-10-18_smoltalk2-prompt-origin.md`; smoltalk2 SFT 사용분은 aya 15,222행)과 `config.yaml sources.use` 의 `hf_*` 13키(true 11 · register_only 2). 채널 비율·장르 상한과의 연결은 mix 계약에서(Q2-019·Q2-077 은 열린 채). [정정 2026-10-20: Q2-019 는 목록만 남기고 mix 연결은 Q2-085 로, Q2-077 은 일부 닫힘(D2-0116 ⑩) — 장르 상한은 D2-0116 ⑬ 으로 정해짐]
3. **스캔**(data-engineer, `work/research/<날짜>_external_scan/`): 규모(Qwen3.5 토큰)·언어 비율·중복·평가 원천과의 겹침 — 위 「데이터에서 본 것」(SQuARe 이중 수록, smoltalk2·Nemotron 정체성 오염, oasst2 ChatGPT 붙여 넣기 39, Nemotron 거절 증강 출처) 포함. 이 표지들은 prep 의 자기소개·금지 모델 출력 필터 입력.
4. Stack-Edu 본문은 보류 유지(D2-0103 ①). oasst2 내보내기 전 메시지 73,410 은 필요할 때 추가 반입.
