# respgen — 지시학습 응답 재작성 도구 계약 (판 1 문안 R0 · 2026-11-21 — 구현 대기)

> 근거: 장부 **D2-0579 [2]**(지시학습 응답 꼴 = 「짧은 근거 + 마지막 줄 `답: …`」, 출발 모델이 직접 다시 쓰고 정답 일치분만 — 자기 모델 재작성은 외부 증류가 아님, D2-0050 과 별개로 기록) · **D2-0584 ③**(Q2-209 닫힘 — 짝 공식 지시 모델이 한 번 다시 쓴 자료를 B0·B1·C 가 함께, C 는 자기 재작성) · **D2-0584 ④**(Q2-210 닫힘 — 새 도구 respgen, 판 고정 모델을 로컬 GPU 오프라인) · D2-0068 ①③(허용 모델 출력·레코드마다 생성 모델 이름) · D2-0048(다른 단계 상태를 바꾸지 않음) · D2-0049(값은 config 한 곳). 갈래·꼴의 정본 = `docs/design/two-lines-post-training.md` §1·§2(이 문서는 그 §2.5 초안을 옮겨 지은 **도구 계약**이고, 겹치면 이 문서가 이김).
>
> 이 문서는 **계약 문안**이다. `tools/respgen/`(tool.toml·`[parameters]`·코드)·types.toml 새 타입·레시피 단계·config 실키는 구현 회차 R1·R2 가 시험과 한 커밋씩 넣는다(§13). 수치 표기: ㉠ = 이 회차가 셈 · ㉡ = 계약·분석 원문에서 읽음 · 어림 = 가정을 밝힌 계산(정본은 시범 measure). **2026 기출 문항 내용은 이 문서·설정·산출·보고 어디에도 싣지 않는다.**

---

## 0. 한 줄 요약

판 고정한 공식 지시 모델(주 모델의 짝 — 배포 후보 갈래를 다른 모델로 고르면 그 모델 자신)을 **이 기계 GPU 에서 오프라인(vLLM, 탐욕 1회, 생각 끔)** 으로 돌려, trainset 지시학습 기록 가운데 **정답을 검증기로 확인할 수 있는 객관식·단답 기록**의 응답을 「짧은 근거(1~3문장) + 마지막 줄 `답: <정답 꼴>`」로 다시 쓰고, **답 줄 추출(eval `extract-2` 와 같은 규칙) + 그 과제의 검증기**로 정답과 맞는 것만 낸다. 대상 밖 기록은 그대로 통과, 대상인데 실패한 기록은 내지 않고 사유를 남긴다.

## 1. 하는 일 · 하지 않는 일

| 한다 | 하지 않는다 |
|---|---|
| trainset `sft_jsonl` 승인 산출 하나(원천 하나)를 받아 대상 기록의 응답을 다시 씀 | 자유 글 과제(꼴 `open`·`summary`) 재작성 — D2-0579 [2] 의 대상은 객관식·단답(설계 §2.2) |
| 재작성 모델 = 짝 표(`base_model.instruct_pairs[primary]`) 또는 배포 출발(`base_model.deploy_start`) 가운데 하나만 받음 | 원격 끝점 호출(네트워크 단계 아님 — `compute.network_stages` 에 넣지 않음) |
| 답 줄 추출 + 과제 검증기로 정답 일치분만 채택, 통과한 답 줄은 정답의 정규 꼴로 고쳐 적음 | 실패 기록을 원래 꼴로 되돌려 섞기(`sft.response_form.keep = answer_match_only` — 버림) |
| 입력 기록의 id·묶음·노출 열쇠·보존 표시를 그대로 둠(같은 기록의 다른 렌더) | 새 id·파생 기록 만들기, 보존·차단 판정 다시 하기(meta 가 그대로라 하류 mix 의 기존 검사가 그대로 성립) |
| 분포 격차(재작성 모델이 원 응답·새 응답에 매기는 손실)·인용 미확인 몫을 **보고** | 인용 검사로 채택을 가르기(D2-0579 문구가 「정답 일치」만) · 다른 단계 산출을 고치거나 다시 돌리기(D2-0048) |
| (판 2 — casegen 쓰임 결정 뒤) `case_sft_jsonl` 도 같은 규칙으로 | 판 1 에서 casegen·sftgen 산출 받기 — casegen 쓰임은 사람 결정 전(D2-0561), sftgen 은 짧은 정답 꼴이 없어 대상이 0(설계 §2.2 — 통과만 시키는 단계는 만들지 않음: 아무도 바꾸지 않는 사본은 mix 가 원 산출을 직접 받으면 됨) |

## 2. 왜 새 도구인가 — D2-0584 ④ 로 닫힘(기록)

설계 §2.4 표 그대로: 기존 생성 도구(sftgen·qagen·rephrase·casegen)는 원격 끝점 길이라 모델 판을 검증할 수 없고 그 엔진 사본(`_vendor/pmodel_gen`)은 진행 중 단계(qagen_bulk_core_kci)와 같은 사본이다. eval 은 평가 도구가 학습 자료를 내게 되어 봉인·차단 경계가 흐려진다. respgen 은 반입한 판 고정 모델(`model_import` 산출 — content_id 가 산출 열쇠에 듦)을 로컬에서 돌리고, 검증은 trainset·rl 과 같은 `packages/pmodel-verify` 를 쓴다.

## 3. 외부 모델 출력 금지(D2-0068 ②)·증류 보류(D2-0050)와의 관계

- **D2-0068**: ② GPT·Claude·Gemini 출력 유래 데이터 금지 · ③ Qwen·Gemma 라이선스 모델 출력은 허용(Llama 제외) · ① 레코드마다 생성 모델 이름 기록. 재작성 모델은 **우리가 학습할 모델 계열의 공식 지시 판**(후보 Qwen3-8B · Qwen3.5-9B · Gemma-4-12B — D2-0584 ⑧)이라 ③ 의 허용 안이다. 그래도 시작 전 검사 `model.output_use_allowed` 가 등록부 선언의 계열·라이선스를 config 금지 목록 `qa.llm_generated_policy.prohibited_models`(gpt·claude·gemini·llama)와 대조해 걸리면 거부하고(`model_output_not_allowed`), 새 기록마다 `meta.rewrite.model{name, repo, revision, content_id}` 를 적는다(① 충족).
- **D2-0050(증류 보류 — `sft.distill: off` 그대로)**: 증류 = 더 큰 교사의 출력으로 학생을 학습(`sft.distill_teacher` 30B 대). 이 도구는 **같은 계열·같은 크기** 공식 지시 모델에게 정답과 근거를 주고 자기 꼴로 다시 쓰게 해 정답 일치분만 쓰는 것이라 별개다 — 근거는 D2-0579 [2] 문구와 D2-0584 ③. 배포 후보 갈래(C)에게는 자기 재작성(SDFT 꼴 — 분석 §6 ② (다)), 기본 출발 갈래(B0·B1)에게는 「같은 계열 공식 사후학습의 꼴」이다. 더 큰 모델을 재작성 모델로 받는 길은 두지 않는다(시작 전 검사 `model.is_pair` 가 짝·배포 출발 밖을 거부).

## 4. 명령 · 입출력

명령 하나 `rewrite`(판 1). 개발 명령 `postcheck`·`toolspec`(공통).

| 역할 | 타입 | 필수 | 부모 | 뜻 |
|---|---|---|---|---|
| consumes `records` | `sft_jsonl`(하나 — trainset `build` 의 원천 하나 산출) | 예 | 부모 | 다시 쓸 기록 |
| consumes `model` | `checkpoint_hf`(하나 — 재작성 모델의 `model_import` 산출) | 예 | 부모 | 재작성 모델. 이름·판·선언은 `checkpoint.json` 의 `declaration`·`source` 에서 읽음 |
| consumes `verifier` | `verifier`(trainset `verifiers` 명령의 산출 역할 `bundle` — 이름·판·sha256) | 예 | 제어(부모 아님) | 과제별 정답 대조 |
| consumes `evidence` | `clean_text_jsonl`(여럿, 선택) | 아니오 | 제어(부모 아님) | 기록 안에 근거 글이 없는 과제(지문 없는 조문 과제)의 조 글을 `meta.source_doc_id`·`unit_key` 로 찾는 재료 |
| produces `rewritten` | **`sft_rewritten_jsonl`**(새 타입 — `sft_jsonl` 의 하위, is_a) | — | — | 입력 기록 전부의 처분: 대상·통과 = 새 응답 · 대상 밖 = 그대로(`meta.rewrite.applied = false`) · 대상·실패 = 내지 않음(장부에 사유) |
| produces `report` | `respgen_report`(새 타입 — 글 없음) | — | — | 기록 id·사유 코드·과제별 셈·분포 격차 표본 값(문항 글·응답 글 없음) |

- 산출 역할 이름은 `rewritten`(〔2026-11-21 §16.6 ②〕 — 처음 문안의 `records` 는 소비 역할과 같은 이름이라 spine 로더가 「자기 자신을 가리킴」으로 거부함). 레시피 배선(R2)은 `outputs.rewritten`.
- **원천 하나에 run 하나**(`inputs.single_source`): 원천을 섞지 않아 권리·노출·낡음이 원천별로 갈린다(원천별 산출 원칙).
- 역할 이름 `verifier` 는 trainset 의 소비 역할(`verifiers`)과 같은 뜻이지만 이 도구 안 이름이다 — spine 은 consumes 역할 이름을 파라미터 이름으로 쓰므로 R1 이 파라미터 이름과 맞춘다.

## 5. 대상 표 `RW_SCOPE_V1`(계약 상수 — 설정에 두지 않음, D2-0049)

대상 = trainset `meta.task.form` 이 아래 일곱 가운데 하나인 기록. 판정자는 **원천 칸**(trainset 이 적은 `meta.task.form`·`task_name`) — 제목·내용 휴리스틱 없음.

| form | 과제(task_name ㉠ 2026-11-21 승인 산출) | 검증기(trainset §6) | 답 줄 정규 꼴 | 답 꼴 지시(사용자 턴 끝 — 정본 = trainset RL 꼬리 글) |
|---|---|---|---|---|
| `mcq` | article_number · mrc_choice · criminal_statute_qa(꼴 mcq) · admin_statute_qa(꼴 mcq) | `mcq-1`(보기 문자) | `답: <보기 문자>`(A~ — D2-0579 [2] 「답: 문자」) | 일반 꼬리(doctasks `RL_TAIL`) |
| `polarity` | mrc_boolean · holding_polarity · interp_polarity · aihub_115_issue · aihub_115_criminal_issue | 극성 일치(115 둘은 `issue-1` — 극성 + 참조조문 F1 = 1) | `답: <극성 표지>`(115 는 `답: 판단: 긍정|부정 / 참조조문: …`) | 일반 꼬리(115 는 qatasks 의 쟁점 꼬리) |
| `span` | mrc_span | `mrc-1` | `답: <스팬>` | 일반 꼬리 |
| `unanswerable` | mrc_unanswerable | `mrc-1`(고정 문구 `abstain-1`) | `답: <abstain-1>` | 일반 꼬리 |
| `cloze` | article_cloze | `exact-1`(number) | `답: <값>` | 일반 꼬리 |
| `set` | reference_articles · disposition_labels · charge_names | `set-f1-1`(item = article·label·charge — F1 = 1 일 때만 통과) | `답: <항목>, <항목>, …` | 집합 꼬리(qatasks `SET_RL_TAIL`) |
| `date` | deadline_calc | `exact-1`(date) | `답: <YYYY-MM-DD>` | 날짜 꼬리(calctasks `RL_TAIL`) |

- 대상 밖: `open`(criminal·admin·civil 법령 문답의 서술형, 판결·결정 문답, 해석례 문답) · `summary`(판시 요약·판결 요지 등).
- **일반 몫 원천(017 뉴스 MRC — `sft.general_sources` 의 `aihub_news_mrc`, trainset 산출 `aihub-news-mrc-sft`)** 은 꼴이 016·151 MRC 와 같지만 일반 몫이다 — 설계 §2.2 는 「일반 지시 원천은 다시 쓰지 않음」이었고, 같은 꼴의 지문 + 질문에 두 응답 꼴이 섞이는 문제가 있어 **열린 결정 Q2-216** 으로 올림(추천: 포함). 결정 전에는 017 run 을 배선하지 않는다(그 산출은 mix 가 지금처럼 원 산출로 받음).
  - 〔2026-11-21 사람 결정 D2-0588 ② — Q2-216 (가) 추천대로 닫힘〕 **017 도 재작성 대상**. 대상 표는 바꾸지 않는다 — 017 승인 산출(`aihub-news-mrc-sft`)의 과제는 `mrc_span` 287,193 · `mrc_boolean` 54,022 · `mrc_unanswerable` 18,000(합 359,215 ㉠ 2026-11-21 그 산출 measures 의 `trainset.ledger.by_input.*.sft.out`)으로 모두 `RW_SCOPE_V1` 안이다. 바뀌는 것은 배선뿐(R2 가 017 단계 `respgen_aihub_news_mrc` 도 세움 — 일반 몫의 비율·원천 구성은 그대로, 응답 꼴만 바뀜).
- 과제 이름 목록의 정본은 R1 이 trainset 승인 산출의 `task_name` 전수로 확정해 상수 표에 적고, 표에 없는 `task_name` 이 대상 꼴로 오면 시작 전 거부(`input_invalid` — 「대상 표 RW_SCOPE_V1 에 없는 과제 <이름>(꼴 <form>)」 — 새 과제는 표 판을 올려 받음).
- 답 꼴 지시 꼬리는 trainset 상수의 **사본**(`ANS_TAIL_V1`)이다. 정본(trainset `RL_TAIL`·`SET_RL_TAIL`·쟁점 꼬리·날짜 꼬리)·eval `render-7` 의 `ans-inst-1` 사본과 글이 같은지는 **실행 시점이 아니라 계약 시험**(packages/pmodel-testing — 도구 사이 사본 대조)이 확인한다(실행 중인 도구가 남의 도구 소스를 읽지 않게 — 설계 §2.1 의 「시작 전 검사가 대조」를 이렇게 바꿈, 설계 범위).

## 6. 재작성 절차(기록마다)

1. **사용자 턴 규칙**(`rw-user-1`): 원 사용자 턴 끝의 빈 답 줄(`답:` 만 있는 마지막 줄 — 우도 꼴 trainset 과제 일부)을 지우고, 그 과제의 답 꼴 꼬리(§5)를 붙인다. 보기 줄머리가 `A.`~ 꼴이 아니면(판 2 casegen 의 `①~④` 등) 줄머리와 정답을 글자로 바꾸고, 바꿀 수 없으면 대상 실패 `option_markers`. 이 새 사용자 턴이 **학습 기록의 사용자 턴**이 된다(평가 `render-7` 과 같은 꼴 — 학습·평가·보상이 한 답 줄).
1b. **정답 확인**(생성 전 — 〔2026-11-21 §16.6 ①〕): 원 정답을 그 과제의 표 규칙(§5)으로 읽어 정규 꼴을 짓고, 그 정규 꼴이 같은 검증기에서 원 정답과 맞는지 본다. 읽지 못하거나 맞지 않으면 대상 실패 **`gold_unverifiable`**(모델을 부르지 않음 — 「정답 일치」를 잴 수 없는 기록을 거르지 않고 세어 격리; 시작 전 거부로 원천 run 전체를 세우지 않음). 집합 과제에서 원 정답 항목 일부만 검증기가 읽는 경우의 처분은 열린 결정 Q2-217(결정 전에는 R1 동작 그대로 — 읽히는 항목만으로 대조).
   - 〔2026-11-21 사람 결정 D2-0588 ③ — Q2-217 (가) 추천대로 닫힘〕 **항목 목록 정답에 못 읽는 항목이 하나라도 있으면 그 기록을 빼고 셈**: 규칙 `gold-items-1`(계약 상수 — 판 이름이 derivation_key 재료). 대상 = 꼴 `set` 의 세 과제와 `issue-1` 두 과제의 참조조문 부분(같은 항목 읽기를 씀 — 설계 범위). 원 정답을 항목 조각으로 가른다 — 목록이면 원소마다, 글이면 쉼표·읽점·쌍반점·줄바꿈으로(`set-f1-1` 과 같은 가름, 조 표기는 앞 조각의 법 이름을 이어받음). **열쇠를 하나도 못 내는 조각이 하나라도 있으면** `gold_unverifiable`(사유 이름 그대로 — 닫힌 목록 불변, measure 에서 `unparsed`(조각 전부 못 읽음)·`partial_items`(일부만 못 읽음)로 나눠 셈). 「시행령 61조」처럼 「제」 없는 조 표기·법 이름만 적힌 조각이 여기 걸림.
   - 조각 읽기 함수는 `pmodel-verify` 의 **새 모듈**에 둔다(`set_f1.py` 를 고치지 않음 — 그 sha 는 승인된 검증기 묶음 vf-3 과 이 도구의 `VERIFIERS_V1` 에 고정돼 있음). 강화학습 보상의 같은 빈틈을 닫는 trainset 의 새 검증기 판(`docs/tools/trainset.md` §20)도 **같은 함수**를 쓴다(정의 한 곳).
   - 빠지는 몫이 크면(사람이 시범 보고에서 판단 — 문턱 숫자는 정하지 않음, 표로 보임) 채점기 읽기를 넓히는 trainset 새 판으로 넘어간다(D2-0588 ③ 「빠지는 몫이 크면 채점기 개선」).
2. **재작성 프롬프트**(`rw-1` — 계약 상수, 판 고정): 「주어진 정답과 근거만으로 1~3문장의 짧은 근거를 쓰고 마지막 줄에 `답: <정답>` 을 그대로 적으세요. 근거에 없는 조문·판례를 새로 들지 마세요」 + 새 사용자 턴(보기 포함) + 정답 꼴 + 근거. 근거 우선순위: ① 기록 안 근거(trainset `task.evidence_span` 이 가리키는 원 응답 발췌 · `context.mode` 가 `embedded`·`unit`·`doc` 면 사용자 턴 안 지문) ② `evidence` 입력에서 `source_doc_id`·`unit_key` 로 찾은 조 글(지문 없는 조문 과제 — article_number·article_cloze 등) ③ 없으면 「근거 없음 — 문제 안의 사실로만」. 재작성 프롬프트는 재작성 모델의 채팅 틀(`chat_template = from_tokenizer`)로 렌더한다.
3. **생성**: 생각 끔(등록부 선언의 끄는 법 — Qwen3 는 틀 인자 `enable_thinking = false`), 탐욕 1회(온도 0), 출력 상한 계약 상수 `RW_MAX_NEW_V1 = 384` 토큰.
4. **채택**(이 순서로, 처음 걸린 사유 하나 — 기록 전체의 사유 순서는 ① 단계의 `option_markers` → 1b 의 `gold_unverifiable` → 아래 넷, 닫힌 목록 정본 = types.toml `respgen_report` 의 `rewrite_drop_reason`):
   - ① 생각 구간 지움(남아 있던 몫은 measure `think_leak` — 사유 아님) → **`answer-line-1`**(`pmodel-verify` — eval `extract-2` 의 ①② 와 같은 규칙)로 마지막 `답:` 줄을 뽑음. 없으면 `no_answer_line`. **`extract-1` 로 되돌아가지 않는다**(평가와 다른 점 — 학습 표적은 답 줄이 반드시 있어야 함).
   - ② 그 과제의 검증기(§5)로 정답과 대조 — 아니면 `answer_mismatch`.
   - ③ 답 줄 앞 근거 문장 수 > 계약 상수 `RW_MAX_SENTENCES_V1 = 3` 이거나 출력 상한에서 잘림 → `too_long`.
   - ④ 한국어 아닌 출력(답 줄 밖 글의 한글 글자 몫 < 계약 상수 `RW_MIN_HANGUL_V1 = 0.5`) → `lang`.
   - 통과하면 답 줄을 **정답의 정규 꼴**(§5 열)로 고쳐 적는다(학습 표적의 답 줄을 한 꼴로 — 설계 §13 ④).
5. **새 기록**: `messages = [새 사용자 턴, 새 assistant]` · `meta` 는 원 기록 그대로 + `meta.rewrite = {applied: true, model{name, repo, revision, content_id}, prompt_ref: "rw-1", user_rule_ref: "rw-user-1", ans_tail_ref: "<꼬리 id>", verifier{name, version, sha256}, original_sha256(원 assistant 글), engine{name, version, batch}}` · `meta.task.evidence_span = null`(원 응답 좌표라 새 응답에 맞지 않음 — mix 가 발췌 분량을 빼는 표시이므로 새 응답에는 없음). 대상 밖 기록은 바이트 그대로 + `meta.rewrite = {applied: false}`.

## 7. 재현성

- **결정 조건**: 탐욕(온도 0) · 고정 씨앗(`seed` — 엔진의 표집 씨앗 자리를 채움, 탐욕이라 값이 출력을 바꾸지 않아야 하나 엔진 판마다 다를 수 있어 열쇠에 넣음) · 엔진 판 고정(vLLM·torch·transformers = 이미지 잠금 파일 — §8 `env.engine_pins`) · 배치 고정(`batch` = 엔진 동시 처리 수 상한 — **실행 열쇠에 넣음**: vLLM 은 배치 구성에 따라 비트가 갈릴 수 있음 ㉡ eval.md §14.2) · 장 하나당 엔진 하나(텐서 병렬 1) · 샤드 단위 처리(입력 샤드 k 를 고정 순서로 배치에 넣고, 여러 장이면 샤드를 장에 나눠도 샤드 안 배치 구성은 같음) · 출력은 완료 순서와 무관하게 id 순으로 씀.
- **주장 범위**: 같은 GPU 종류·같은 엔진 판·같은 `batch` 에서 바이트 같음(eval.md §14.2 와 같은 범위). 다른 장비·장 수에서는 응답 글이 갈릴 수 있음 — 그래서 tool.toml `determinism = "nondeterministic"`, `seeded = true`(cpt 와 같은 표기). 엔진이 배치 불변 계산 모드를 제공하면 켜고(켰는지·엔진 판을 measure `respgen.engine` 에), 그때 주장 범위를 넓힐지는 R1 이 시험으로 보고 정함.
- **정체(derivation_key)**: 입력 `records` content_id · 재작성 모델 content_id · 검증기 묶음 sha256 · `evidence` content_id 목록 · 계약 상수 판(`RW_SCOPE_V1`·`rw-1`·`rw-user-1`·`ANS_TAIL_V1`·상한 셋) · 엔진 판 · `batch` · `seed` · `form`·`keep`.
- **표본 먼저**(원칙 10 · 「pilot first」): spine 표본 실행으로 원천마다 기록 **1,000**(sha256(`rw:<seed>:<id>`) 순 앞 — 대상 꼴 몫이 원천 비율대로 들어감) → 과제별 통과율·길이·인용 미확인 몫·분포 격차를 사람에게 보고 → 전체. 통과율이 계약 상수 `LOW_PASS_FLAG_V1 = 0.5` 미만인 과제는 보고 표에 표시만(그 과제는 프롬프트 판을 고쳐 다시 시범 — 기계가 멈추지 않음, D2-0048).
- **시범에서 꼭 볼 것**(〔2026-11-21 §16.6 ③〕 — 사람 보고 표에 따로 줄): ① **출력 상한 384 토큰에서 잘림**: 과제별 `too_long` 가운데 출력 상한에 닿아 잘린 몫 — 특히 답 줄이 긴 과제(115 쟁점: 답 줄만 700자 넘는 기록 264·400자 넘는 기록 1,545 · 참조조문: 102·621 · 스팬 400자 넘음 15 ㉠ R1 전수, §16.4). 잘린 몫이 그 과제 대상의 5% 를 넘으면 상한을 올릴지 계약 상수 판(`RW_MAX_NEW_V1` — 정체에 듦, 새 판 = 재작성 산출 다시 냄)을 사람 보고와 함께 올림 — 기계가 상한을 스스로 바꾸지 않음. 5% 는 보고 표시 문턱(설계 범위), 판정 아님 ② `gold_unverifiable` 과제별 수(㉡ R1 전수 보고 §16.2 — 239: 019 참조조문 103 · 판례 참조조문 130 · 151 보기 글 안 줄바꿈 6, 그 밖에 보기 줄머리를 못 바꾼 151 의 4 는 `option_markers` — 합 243) ③ 집합 과제에서 원 정답 항목 일부를 검증기가 못 읽은 채 통과한 기록 수(Q2-217 의 재료 — 다음 respgen 구현 회차가 measure `respgen.set_partial_read{by_task}` 로 셈: 정답 글을 집합 검증기와 같은 규칙으로 나눈 항목 수 > 검증기가 읽은 항목 수).

## 8. 시작 전 검사(precheck — 전수)

| 검사 | 내용 | 실패 시 |
|---|---|---|
| `inputs.types` | `records` = `sft_jsonl` 하나 · `model` = `checkpoint_hf` 하나 · `verifier` 하나 · `evidence` 는 `clean_text_jsonl` 만 | `input_invalid` |
| `inputs.single_source` | `records` 의 기록이 모두 한 원천(`meta.source` 하나) | `input_invalid` |
| `inputs.scope_known` | 대상 꼴 기록의 `task_name` 이 모두 `RW_SCOPE_V1` 안 | `input_invalid` |
| `params.values_present` | `primary` 가 null 아님 · `pairs[primary]` 있음 | `param_value_missing` |
| `params.form_known` | `form = rationale_then_answer_line` · `keep = answer_match_only`(사람 결정 값 밖이면 거부) | `param_invalid` |
| `model.is_pair` | 받은 모델의 등록부 이름 ∈ {`pairs[primary]`, `deploy_start`(null 이면 앞과 같음)} | `rewriter_not_pair` |
| `model.instruct_declared` | `declaration.chat_template = from_tokenizer` · 생각 끄는 법 선언(`off_method ≠ none` 또는 `default = off`) | `model_declaration_missing` · `thinking_cannot_be_disabled`(eval 과 같은 이름) |
| `model.revision_pinned` | `checkpoint.json.source.revision` 이 40 자리 커밋 해시(ckpt `fetch` 영수증 계보) | `input_invalid` |
| `model.output_use_allowed` | 등록부 계열·`declaration.license` 가 금지 목록(`qa.llm_generated_policy.prohibited_models`)에 걸리지 않음 | `model_output_not_allowed` |
| `verifier.covers_scope` | 이 run 의 대상 과제가 쓰는 검증기가 묶음에 모두 있고 판이 `RW_SCOPE_V1` 이 적은 판과 같음(지금 승인된 검증기 묶음의 판을 R1 이 확인해 상수로 적음 — trainset §6 은 vf-2 목록, 그 뒤 vf-3 이 더해짐) | `verifier_missing` |
| `evidence.covers` | 지문 없는 조문 과제가 대상에 있으면 `evidence` 가 있고 그 원천의 정제 산출임(없으면 그 과제 기록은 ③ 「근거 없음」으로 가지 않고 거부 — 근거 없는 조문 근거는 지어내기 쉬움) | `input_invalid` |
| `env.gpu` | GPU 있음 · 장당 메모리 ≥ 모델 bf16 크기 × 계약 상수 여유(1.3) | `gpu_unavailable`(다른 도구와 같은 이름 — §16.6 ②) |
| `env.engine_pins` | 설치된 vllm·torch·transformers 판 = 이미지 잠금 파일(`containers/infer-vllm/uv.lock` — R1 이 만듦, eval V1 의 생성 엔진과 같은 이미지) | `engine_version_mismatch` |
| `env.engine_offline` | `HF_HUB_OFFLINE=1` · 엔진 프로세스 이름공간에 루프백 말고 망 장치 없음(pdf2md `env.engine_offline` 과 같은 짜임) | `engine_network_open` |
| `env.disk_free` · `output.*` | 공통 | 공통 |

## 9. 종료 검사(postcheck)·타입

- **새 타입 `sft_rewritten_jsonl`**(types.toml — R1 이 시험과 한 커밋; record 문자열은 시험 오라클이 파싱): `is_a = "sft_jsonl"` · record = `sft_jsonl` 의 record + `meta.rewrite{applied, model{name, repo, revision, content_id}?, prompt_ref?, user_rule_ref?, ans_tail_ref?, verifier{name, version, sha256}?, original_sha256?, engine{name, version, batch}?}`(`applied = false` 면 칸은 `applied` 하나).
  - checks(상속 + 더함): 상속 `layout.records_shards`·`jsonl.parse_utf8`·`record.required_fields`·`record.id_unique`·`record.order_by_id`·`text.nfc`·`messages.roles`·`task.enums` + **`rewrite.ledger_balanced`**(입력 기록 수 = 통과 + 대상 밖 + 대상 실패, 과제별) · **`rewrite.ids_preserved`**(산출 id ⊆ 입력 id, 중복 없음) · **`rewrite.meta_unchanged`**(`meta` 가 `rewrite` 와 `task.evidence_span` 밖으로 입력과 같음) · **`rewrite.answer_line_last`**(`applied` 기록의 마지막 줄이 정규 꼴 `답: …`) · **`rewrite.reverified`**(저장한 응답을 같은 검증기로 다시 대조 — 모두 통과) · **`rewrite.user_turn_rule`**(새 사용자 턴 = `rw-user-1`(원 사용자 턴) 재계산) · **`rewrite.passthrough_bytes`**(대상 밖 기록의 messages 가 입력과 바이트 같음) · `messages.no_think`(생각 구간 없음).
  - requires: `sft_jsonl` 에서 상속(`split.no_registered_units`·`record.lineage`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`) — meta 가 그대로라 하류 mix 의 같은 검사가 그대로 성립(새 요구 없음).
- **새 타입 `respgen_report`**: `report.json{source, counts{in, in_scope, rewritten, passed_through, dropped{<사유>: n}}, by_task{<task_name>: {in_scope, passed, pass_rate, len_tokens{p50, p90, max}}}, gap{sample_n, nll_old, nll_new}, citation_unverified_rate, think_leak, engine{…}}` + `dropped.jsonl.zst`(`{id, task_name, reason}` — 글 없음). checks `report.shape`·`report.ledger_matches_records`.

## 10. measures

`respgen.counts{in, in_scope, rewritten, passed_through, dropped{option_markers, gold_unverifiable, no_answer_line, answer_mismatch, too_long, lang}}`(과제별 — 사유 목록 정본은 types.toml `rewrite_drop_reason`) · `respgen.pass_rate{by_task}` · `respgen.low_pass_tasks[]`(< `LOW_PASS_FLAG_V1` — 표시만) · `respgen.len_tokens{p50, p90, max}`(새 응답) · `respgen.citation_unverified_rate`(새 응답의 조문 인용 가운데 근거·질문에 없는 것의 몫 — **보고만**) · `respgen.gap{sample_n, nll_old, nll_new}`(고정 표본 sha256 순 앞 2,000 기록에서 재작성 모델이 원 응답·새 응답의 assistant 토큰에 매기는 평균 음의 로그 우도 — 분포 격차, v1 비교 자리 1.59·1.16 ㉡ 분석 §3.3 S3) · `respgen.think_leak` · `respgen.engine{name, version, batch, max_new_tokens, batch_invariant}`.

## 11. 오류(recovery 재료 — tool.toml `[errors]` 는 R1)

| 이름 | class · exit | recovery 문안 |
|---|---|---|
| `rewriter_not_pair` | config · 2 | 재작성 모델 <받은 이름> 이 주 모델 <primary> 의 짝 <짝 이름>(config base_model.instruct_pairs)도, 배포 출발 <deploy_start> 도 아닙니다. 단계의 model 입력을 짝 모델(또는 배포 출발 모델)의 반입 산출로 바꿉니다. 짝 표를 고치려면 먼저 사람 결정을 받습니다. 다음: 같은 명령에 --precheck-only |
| `param_value_missing` | config · 2 | config base_model.primary 가 비어 있어 짝을 정할 수 없습니다 — 모델 고르기(D2-0584 ⑧: 지시 모델 후보 생성 채점 뒤 사람이 적음)가 먼저입니다 |
| `verifier_missing` | input · 2 | 대상 과제 <과제> 의 검증기 <이름·판> 이 검증기 묶음에 없습니다. trainset verifiers 를 새 판으로 다시 내고 승인한 뒤 같은 명령 |
| `model_output_not_allowed` | rights · 2 | 재작성 모델 <이름> 의 계열 <계열> 은 출력 학습 금지 목록(config qa.llm_generated_policy.prohibited_models — D2-0068 ②)에 있습니다. 짝·배포 출발 모델을 허용 계열로 고르는 일은 사람 결정입니다 |
| `model_declaration_missing` · `thinking_cannot_be_disabled` | config · 2 | (eval 과 같은 문안) 등록부 base_model.models.<이름> 의 chat_template·thinking 선언을 채웁니다 |
| `engine_version_mismatch` | environment · 2 | 설치된 <패키지> 판 <설치> 가 이미지 잠금 파일의 <잠금> 과 다릅니다. containers/infer-vllm 의 잠금대로 환경을 다시 맞춘 뒤 같은 명령 |
| `engine_network_open` | environment · 2 | 엔진이 망에 닿을 수 있는 상태입니다. HF_HUB_OFFLINE=1 과 망 없는 이름공간에서 다시 실행합니다 |
| `input_invalid` · `param_invalid` | input · 2 / config · 2 | 공통(메시지의 검사 이름대로) |

통과율이 낮은 것은 오류가 아니라 보고다(과제별 통과율을 사람이 승인 화면에서 봄).

## 12. 규모 · 시간 · 기존 단계

- **대상 기록 수** ㉠(2026-11-21, trainset 승인 산출 10개 전수 — 이 회차의 셈 스크립트로 `meta.task.form` 집계): 지시학습 전체 **1,726,176** · 대상 꼴 **1,478,753** · 그 가운데 017(일반 몫) 359,215 를 빼면 **1,119,538**(016 MRC 364,960 · 151 MRC 357,211 · 법령 181,419 · 판례 74,615 · 115 57,954 · 형사 35,439 · 행정 33,171 · 019 14,769 · 민사 0) · 대상 밖(open·summary) 247,423. 원 응답 길이(글자, 표본 ㉠): 객관식 중앙 7 · 스팬 6 · 집합 25 · 극성 2(115 는 근거 포함 p90 323) · 날짜 351 — 「짧은 답만」이 대부분이라 재작성 몫이 크다.
- 〔2026-11-21 D2-0588 ② — 017 포함〕 대상 기록 = 대상 꼴 전부 **1,478,753**(위 셈 ㉠) — 시간은 아래 어림 × 약 1.32: A100 기준 약 24~34 GPU-시간 → A100 80GB ×8 약 3~5시간 · H200 ×2 약 7~11시간(정본은 시범 measure).
- **시간 어림**(가정: 새 응답 평균 약 120 토큰 · 프롬프트 평균 약 700 토큰(지문 있는 MRC 가 다수) · A100 80GB 한 장 vLLM 8B bf16 출력 2,500~5,000 tok/s · 프리필 약 20,000 tok/s): 017 제외 1,119,538 기록 → 출력 약 1.3억 토큰·프리필 약 7.8억 토큰 → **약 18~26 GPU-시간(A100 기준)** → A100 80GB ×8 약 2~4시간 · H200 ×2 약 5~8시간(장당 출력 속도 A100 의 약 1.8배 가정) · 지금 이 서버 A100 ×2 약 9~13시간. 017 포함(Q2-216 (가))이면 × 약 1.32. 분포 격차 표본(2,000 × 원천)·시범(1,000 × 원천)은 분 단위. **정본은 시범 measure** — 이 어림으로 일정을 박지 않는다.
- **재작성을 혼합 전에 전부 하는 까닭**(설계 범위): 지시학습 총 건수(`mix.sft_total_records`)가 아직 null 이라 mix 가 몇 건을 뽑을지 모르고, 혼합 뒤에 다시 쓰면 실패분만큼 mix 가 지킨 몫이 깨진다. 전부 해도 대상 장비에서 수 시간이다.
- **기존 단계 낡음 없음**: 새 도구·새 단계라 trainset·casegen·sftgen·ckpt·eval 의 소스·설정·산출을 고치지 않는다. 받는 쪽(mix sft — 지금 역할 타입 정확 일치 대조라 `sft_rewritten_jsonl` 을 받으려면 고쳐야 함)은 mix 계약 회차 MX-rw 가 자기 판으로 바꾼다(설계 §2.6). 〔2026-11-22 — mix 판 9 문안 `docs/tools/mix.md` §31.5: `human` 역할로 받음 · 원 산출과 함께 받으면 거부 · 재작성 안 된 대상 꼴 기록 거부 · 실패분 되채우지 않음 · 보존 목록·몫 이름은 부모 trainset 산출에서 읽음 · 한 혼합의 재작성 모델 하나 — 이 도구의 산출 꼴은 바뀌지 않음〕 config 는 새 키만(지금은 주석 — §14).

## 13. 구현 회차

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **R0**(이 문서) | contract-designer | 도구 계약 · 대상 표 · 재현성 · 시작 전/종료 검사 · 오류 · 규모 | D2-0584 ③④ | 끝 |
| **R1** | tool-builder(respgen) · test-engineer | `tools/respgen/`(pyproject·README·tool.toml·`[parameters]` 생성·src) · types.toml `sft_rewritten_jsonl`·`respgen_report` · `RW_SCOPE_V1`·`rw-1`·`rw-user-1`·`ANS_TAIL_V1` 상수 · vLLM 오프라인 엔진 감싸개 + **결정적 가짜 엔진**(시험·배선용 — 산출 `engine.name = "fake"` 로 언제나 갈림, pdf2md 선례) · `containers/infer-vllm` 잠금(eval V1 이 먼저 만들면 그것을 씀) · 검증은 `pmodel-verify` · 시험: 가짜 엔진 golden · 사본 대조(trainset 꼬리·eval `ans-inst-1`) · 음성 대조(답 줄 없는 응답·틀린 답·근거 넷 문장·영어 응답·생각 구간 남김·짝 아닌 모델·금지 계열 이름·표에 없는 과제·원천 둘 섞임 → 각각 잡힘) · 작은 실모델 1회(이 기계 캐시의 작은 지시 모델 — 결정성: 같은 배치 두 번 바이트 같음) | R0 · trainset 승인 산출(있음 ㉠) | 약 2 실작업일 |
| **R1b** | tool-builder(respgen) · test-engineer | 〔D2-0588 ③〕 정답 확인 규칙 `gold-items-1`(§6 1b) — `pmodel-verify` 새 모듈(조각 읽기 함수)·도구 안 사본 갱신 · `CONST_VERSIONS` 에 `gold-items-1` · measure `gold_unverifiable{unparsed, partial_items}`(과제별) · 시험: 「시행령 61조」·법 이름만 조각이 든 집합 정답 → 빠짐(R1 동작 사본은 통과 — 음성 대조) · 모두 읽히는 정답은 그대로 · 017 기록이 대상 표 안(배선 전 건조 셈) | R1(끝) | 약 0.5 실작업일 |
| **R2** | contract-designer(배선 문안) → 조율자 실행 | 레시피 단계 `respgen_<원천>`(원천당 하나 — 017 은 Q2-216 뒤) · config 실키(cf1 새 키 선언 — test-engineer) · 표본 실행 1,000 × 원천 → 사람 보고 → 전체(사람 승인) | R1 · **A0 반입**(`fetch_models`·`model_import` — `base_model.fetch_enabled` 를 사람이 켤 때) · **모델 고르기**(D2-0584 ⑧ — 지시 모델 후보 생성 채점(eval V1 필요) 뒤 사람이 `primary` 를 적음) | 배선 0.5일 + 실행 수 시간 |
| **판 2**(나중) | contract-designer → tool-builder | casegen `case_sft_jsonl` 받기(새 명령 또는 새 하위 타입 `case_sft_rewritten_jsonl` — 부모 꼴이 달라 한 산출 타입으로 묶을 수 없음) | casegen 쓰임 사람 결정(D2-0561) | — |

- 임계 경로에서의 자리: respgen 전체 실행은 **기본 출발 갈래(B0)의 파일럿 지시학습 전**에 끝나야 한다(B0·B1·C 가 같은 재작성 자료). R1 은 모델 없이 가짜 엔진으로 지금 시작할 수 있고, R2 실행은 모델 고르기(eval V1 → 지시 모델 후보 생성 채점 → 사람)에 묶인다.

## 14. 설정(지금은 주석 제안 — 실키는 R2 와 cf1 선언을 한 커밋에)

`recipes/police/config/sft.yaml` 의 `response_form` 아래 주석 블록 `respgen` — `batch`(엔진 동시 처리 수 — 실행 열쇠에 듦, 기계 값) · `seed` · `sample_per_source: 1000` · `include_general_mrc`(〔D2-0588 ②〕 true — Q2-216 닫힘). 읽는 값(`base_model.instruct_pairs`·`primary`·`deploy_start`·`sft.response_form.form`·`keep`)은 이미 있는 키다. 세부 구현값(근거 문장 상한·출력 상한·한글 몫·대상 표·프롬프트)은 계약 상수(D2-0049 — 설정에 두지 않음).

## 15. v1 · 선행 연구

- v1(분석 `docs/research/2026-11-20_v1-final-results-analysis.md` §3.3 S1~S4 ㉡): 다른 계열 큰 모델이 쓴 짧은 답(평균 약 85 토큰)을 따라간 지시학습이 공식 지시 모델 위에서도 일반 능력을 크게 깎았고, 답 줄을 못 지켜 KMMLU 추출 실패 25% — 이 도구가 막으려는 두 실패. v1 에는 같은 일을 하는 모듈이 없다(재작성 없이 원 답 그대로 학습) — 구현 회차가 v1 의 지시학습 자료 빌더(`dsm/` 의 SFT 데이터 단계)를 읽고 「가져온 것·버린 것」을 적는다(D2-0054).
- 자기 재작성(SDFT — 모델 자신이 정답을 보고 자기 꼴로 다시 쓴 응답으로 학습하면 분포 격차가 줄어 망각이 덜함)과 정답 일치 거름(STaR 계열의 정답 맞은 근거만 남기기)은 분석 §6 ② 가 조사한 방향이다 — 출처·수치는 그 문서를 직접 확인.

---

## 16. 구현 회차 R1 — 구현 절(2026-11-21, tool-builder · 이 절은 구현자가 씀)

### 16.1 만든 것

- `tools/respgen/`: pyproject·tool.toml(`[parameters]` 는 `RespgenParams` 생성물)·src `pmodel_respgen`(consts·rewrite·inputs·checks·typechecks·run·cli·engines{fake, vllm})·`_frame.py`(trainset 과 바이트 같은 사본)·`articles.py`(derive 와 바이트 같은 사본)·`_vendor/{manifest, keyindex, pmodel_verify(vf-3)}`.
- types.toml 새 타입 `sft_rewritten_jsonl`(is_a sft_jsonl)·`respgen_report`. `containers/infer-vllm/{pyproject.toml, uv.lock}`(vllm 0.28.0·torch 2.13.0·transformers 5.19.0 — extract-gpu 이미지가 이미 잠근 판, `uv lock --offline` ㉠).
- 엔진: 가짜 엔진(결정적 — 프롬프트의 [정답] 줄만 읽음, 고장 손잡이 `PMODEL_RESPGEN_FAKE_FAULT`)·vLLM 감싸개(작업 프로세스를 루프백만 있는 이름공간에서 띄움 — **GPU·모델 없이 작성, 실모델 1회 시험은 「GPU/모델 대기」**: 이 기계 캐시에 작은 공개 지시 모델이 없음 ㉠ — 가장 작은 것이 Qwen3-8B).
- 생성 결과는 입력 샤드마다 `<output>/_partial/<key hex>/rewrite/gen_*.jsonl.zst` 에 원자적으로 쓰고 재개 때 건너뜀(시험: 두 번째 샤드 중 SIGKILL → 재개 결과 content_id 가 한 번에 돈 것과 같음).

### 16.2 대상 표 확정(㉠ trainset 승인 산출 10개 전수, 2026-11-21)

- 대상 꼴 과제 이름 = 계약 §5 표 그대로(16개 — `reference_articles` 는 승인 산출에 019 몫 7,236 과 판례 47,423 둘 다 있음). 표에 없는 대상 꼴 과제 0.
- 근거 종류(§6 ②): span 57,954(115) · turn(사용자 턴 안 지문) 1,138,261 · lookup(정제 문서 조 글) 205,367(article_number·형사·행정 4지) · none 77,171(holding_polarity·interp_polarity·판례 reference_articles) — 017 뉴스 MRC(배선 전) 포함 셈. lookup 143,580 조 모두 law-clean 승인 판에서 찾음(빠짐 0).
- 원 정답을 표 규칙으로 읽지 못하는 대상 기록 **239**(019 참조조문 103 · 판례 참조조문 130 — 「시행령 61조」처럼 「제」 없는 조 표기라 set-f1-1 이 못 읽음 · 151 MRC 보기 6 — 보기 글 안 줄바꿈) + 보기 줄머리를 못 바꾸는 151 MRC 4. → 기록 단위로 빼고 사유 `gold_unverifiable`·`option_markers` 로 셈(§16.4 ①).

### 16.3 설계 범위 안의 결정(장부 기록 요청)

① 산출 역할 이름 `rewritten`(계약 §4 의 `records` 는 소비 역할과 같아 spine 로더가 「자기 자신을 가리킴」으로 거부 ㉠) ② 극성 과제(115 밖)의 검증기 = `exact-1`(norm text — 「극성 일치」를 등록된 검증기로) ③ 근거 우선순위는 §6 ② 글자 그대로(span → turn → lookup → none) — article_cloze 는 사용자 턴에 조 글(빈칸)이 있어 turn ④ 여러 줄 정답: 스팬은 공백 하나로 접어, 목록은 줄을 항목으로 「, 」 이어 정규 꼴(검증기가 원 정답과 일치를 확인) ⑤ 객관식 보기 = 사용자 턴 **끝**의 「A.」 줄 덩이만(지문 안 「I. 개요」 같은 줄을 보기로 읽던 첫 구현이 016·151 에서 208건을 잘못 거부 ㉠) ⑥ 답 줄 뒤에 글이 남으면 `too_long`(꼴 「근거 + 마지막 줄 답」을 벗어남) · 근거가 0 문장이면 통과(규칙 없음 — 한글 몫은 null) ⑦ 문장 끝 = 글자·닫는 괄호 뒤 `.?!。` + 공백(「2021. 7. 12.」 날짜는 끝 아님) ⑧ 한글 몫 = 유니코드 문자 범주 L 가운데 한글 ⑨ 하류 요구(split.*·record.lineage)는 meta 불변 + id 부분집합 + 입력 산출물 계보(보존 ID·차단목록·문서 산출물)로 보임 ⑩ `meta.rewrite.verifier.version` = 검증기 패키지 판(vf-3) ⑪ 부모 = records·model(model 은 carries_rights false — 출력 권리는 `model.output_use_allowed`) ⑫ 계약 상수 판은 소스 digest 로 열쇠에 듦(params 에 넣지 않음 — resolved_config 로 다시 돌릴 수 있게), logs/contract_constants.json 에 기록 ⑬ 표본 실행 파라미터 이름 `limit`(공통 §A3) ⑭ 등록부 이름 = 체크포인트 source.repo·revision 과 같은 등록부 항목.

### 16.4 계약 질문(contract-designer 에 보고)

① 대상 기록인데 원 정답이 검증기와 맞지 않는 경우(위 239건 + 보기 줄머리 4건)의 처분이 계약에 없음 — R1 은 새 사유 `gold_unverifiable` 로 빼고 셈(닫힌 목록 §10 에 더할지) ② 오류 이름 `env_gpu_unavailable`(§8)은 다른 도구의 공통 이름이 `gpu_unavailable` 이라 그것을 씀 ③ interp_polarity 원 응답의 회답 글(근거 재료)이 evidence_span 이 없어 근거 ③ 「근거 없음」으로 감(§6 ② 글자 그대로) ④ eval `extract-2`·`ans-inst-1` 정본이 아직 없음 — 답 줄은 `answer-line-1`(vf-3) 사본, 꼬리는 trainset 정본과 같은 글(도구 단위 시험 대조), eval V1 회차가 사본을 두면 계약 시험이 셋을 대조 ⑤ `model` 역할 이름과 spine each_model 이 넣는 파라미터 `model` 이 겹침 — R2 가 each_model 을 쓰면 역할 이름을 바꿔야 함 ⑥ `models`(등록부 통째)를 파라미터로 받으므로 등록부 다른 항목을 고쳐도 run 이 낡음 — R2 배선이 짝·배포 출발 두 항목만 넘길지 결정. ⑦ (data-engineer 건조 실행 점검) set-f1-1(vf-3)은 목록 안 읽히지 않는 항목(「제」 없는 조·법령 이름만)을 조용히 빼고 읽히는 항목만으로 대조 — 그래서 같은 꼴이 섞인 정답은 통과(019 표본 31건), 읽히는 항목이 하나도 없으면 gold_unverifiable(019 표본 30건 — 법령 이름만 24·「제」 없는 조 5·괄호 안 줄바꿈 1). 검증기 판(trainset 정본) 문제라 respgen 은 그대로 따름 — 대상 표에서 읽히지 않는 항목이 있는 기록을 뺄지는 계약 결정.

- 출력 상한 위험(㉠ 정규 꼴 답 줄 글자 수 전수): 답 줄만 700자를 넘는 대상 기록 115 쟁점 264 · 참조조문 102 · 그 밖 0(400자 초과는 115 1,545 · 참조조문 621 · 스팬 15) — 출력 상한 384 토큰에서 `too_long` 으로 몰릴 수 있음. 시범 measure 로 확인할 자리.

### 16.5 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s11_finetune/run.py` 직접 읽음)

- 가져온 것: 모의 생성기 `_MockThinkGen`(12건에 1건 닫는 태그 없는 생각 구간 · 8건에 1건 영어 섞기) → 가짜 엔진 고장 꼴 think_open·english(음성 대조) · `_cites_ok`(조문 인용 해석기) → `citation_unverified_rate`(근거·질문 대조, 보고만) · `_render` 의 D-0592(정답키를 응답으로 쓴 사고) → 정답은 과제별 원천 칸 규칙으로 읽고 자기 검증기로 확인.
- 버린 것: OpenAI 호환 끝점 호출(로컬 오프라인 엔진만) · 모의 생성기가 프롬프트에 `[gold]` 를 끼워 정답을 받던 길(가짜 엔진도 실모델과 같은 rw-1 프롬프트만 읽음) · 원 응답 그대로 학습(재작성 없음 — v1 S3·S4 의 두 실패).

### 16.6 계약 질문 처분(2026-11-21 — contract-designer · §16.4 에 답함, 이 절이 앞 절과 겹치면 이김)

| §16.4 | 처분 |
|---|---|
| ① 원 정답이 검증기와 안 맞는 대상 기록 | **계약에 올림** — 사유 `gold_unverifiable` 을 닫힌 목록에(순서 `option_markers` → `gold_unverifiable` → `no_answer_line` → `answer_mismatch` → `too_long` → `lang`). 정본 = types.toml `respgen_report` 의 `[enums].rewrite_drop_reason`(도구 상수 `DROP_REASONS` 는 사본 — 둘이 같은지는 계약 시험이 대조하도록 test-engineer 에게). §6 1b · §10 반영 |
| ② 역할 이름 `rewritten` · 오류 이름 `gpu_unavailable` | **R1 그대로 계약에 반영**(§4 · §8). `rewritten` 은 소비 역할 `records` 와 이름이 겹치지 않게, `gpu_unavailable` 은 다른 도구의 공통 이름 |
| ③ 극성 회답 글이 근거 「없음」으로 감 | 계약 글자 그대로가 맞음(근거 우선순위 §6 2) — 바꾸지 않음. 시범 보고의 과제별 통과율로 봄 |
| ④ 답 줄·꼬리 정본이 아직 eval 에 없음 | 그대로(사본 대조는 eval V1 회차가 사본을 둘 때 계약 시험으로) |
| ⑤ `model` 역할 이름 ↔ spine each_model 파라미터 `model` | R2 배선이 each_model 을 쓰면 그때 역할 이름을 바꿈(지금은 단계마다 원천 하나·모델 하나라 each_model 이 필요 없음 — R2 가 고름) |
| ⑥ 등록부 통째 파라미터 → 다른 항목 수정에도 낡음 | R2 배선에서 짝·배포 출발 두 항목만 넘기는 쪽을 추천(등록부 항목 = run 파라미터 — 반입 끝난 항목은 불변이므로 낡음이 실제로 생기는 일은 드묾). R2 에서 정함 |
| ⑦ 집합 검증기가 목록 안 못 읽는 항목을 조용히 뺌 | **열린 결정 Q2-217**(포함·제외 기준이라 사람 몫 — 추천: 정답 항목이 하나라도 안 읽히면 `gold_unverifiable` 로 빼고, 시범에서 빠지는 수를 봄). 결정 전 동작은 R1 그대로. 강화학습 과제의 같은 검증기 보상도 같은 빈틈(읽히는 항목만 맞히면 보상)이라 **trainset 쪽에 알림** — 검증기 새 판(그런 항목을 읽거나 못 읽은 항목 수를 돌려줌)은 trainset 계약 회차 몫 |
| 출력 상한 384 위험 | **시범 확인 항목**(§7 「시범에서 꼭 볼 것」 ①) — 상한은 계약 상수라 지금 바꾸지 않음. 잘린 몫이 과제 대상의 5% 를 넘으면 사람 보고와 함께 상수 판 올림을 제안 |

- **설계 범위 안의 결정**(장부 기록 요청): (가) `gold_unverifiable` 을 닫힌 사유로(생성 전 거름 — 원천 run 을 세우지 않고 세어 격리) (나) 닫힌 사유 목록의 정본을 types.toml 로 (다) 역할 `rewritten`·오류 `gpu_unavailable` (라) 시범 확인 항목 셋과 출력 상한 보고 표시 문턱 5%.

### 16.7 사람 결정 D2-0588 반영(2026-11-21 — contract-designer · 이 절이 §5·§6·§12·§13·§16.6 과 겹치면 이김)

| 결정 | 계약 자리 | 바뀐 것 |
|---|---|---|
| ② Q2-216 — 017 뉴스 독해도 재작성 | §5 · §12 · §14 · config/sft.yaml `respgen` 주석 | 대상 표 그대로(017 과제 셋이 이미 표 안 ㉠) · R2 가 017 단계도 세움 · 규모 1,478,753 기록·시간 × 약 1.32 |
| ③ Q2-217 — 집합 정답에 못 읽는 항목이 있으면 빼고 셈 | §6 1b · 회차 R1b | 규칙 `gold-items-1`(조각 하나라도 못 읽으면 `gold_unverifiable`) · 조각 읽기 함수는 `pmodel-verify` 새 모듈(강화학습 보상 쪽 trainset 새 판과 같은 함수) · §16.6 ⑦ 의 「결정 전 동작」은 R1b 로 대체 |

- **설계 범위 안의 결정**(장부 기록 요청): (가) Q2-217 규칙의 대상에 `issue-1` 의 참조조문 부분을 넣음(같은 항목 읽기라 같은 빈틈) (나) 사유 이름은 `gold_unverifiable` 그대로 두고 measure 에서 둘로 나눔(닫힌 목록·types.toml 불변) (다) 「빠지는 몫이 큼」의 문턱 숫자는 두지 않음 — 시범 보고 표로 사람이 봄.
- 영향받는 도구: respgen(R1b) · trainset(새 검증기 판 — trainset.md §20) · `pmodel-verify`(새 모듈 — 기존 모듈 불변).


### 16.8 구현 회차 R1b — 구현 절(2026-11-22, tool-builder · 정답 확인 규칙 `gold-items-1`, 사람 결정 D2-0588 ③)

> 코드: `packages/pmodel-verify/src/pmodel_verify/gold_items.py`(새 모듈 — 검증기가 아니라 도우미, 등록부 밖) · `pmodel_verify.VERIFY_VERSION` vf-3 → **vf-4**(`RELEASES.json` 행 더함 — 기존 검증기 모듈·지문 불변) · respgen `_vendor/pmodel_verify` 를 vf-4 사본으로(`devtools vendor sync`) · `rewrite._items_check`·`GoldError.kind` · `consts.GOLD_ITEMS_ID`·`GOLD_ITEMS_TASKS`·`CONST_VERSIONS["gold_items"]` · `run._gold_measure` · tool.toml measure `respgen.gold_unverifiable`.
> 시험: 새 `tools/respgen/tests/test_r1b_gold_items.py`(27 — 규칙 표 17 · R1 동작 음성 대조 5 · 종단 1 등) · 기존 respgen 시험 31 그대로 통과 · `packages/pmodel-verify` 의 판 고정 시험 한 줄(`vf-3` 같음 → `≥ vf-3`).

**만든 것**: 꼴 `set` 세 과제(`reference_articles`·`disposition_labels`·`charge_names`)와 `issue-1` 두 과제의 참조조문 부분에서, 원 정답을 조각으로 갈라 조각마다 `article-1` 열쇠(라벨·죄명은 `key_norm`)를 읽는다. 못 읽는 조각이 하나라도 있으면 생성 전에 `gold_unverifiable`(모델을 부르지 않음). measure `respgen.gold_unverifiable{total, by_kind{unparsed, partial_items, other}, by_task, rule}` — `other` = 그 밖 정답 확인 실패(보기 글 안 줄바꿈 등 R1 의 239 가운데 집합 밖 것), `total` = `counts.dropped.gold_unverifiable`. 사유 이름·닫힌 목록·report 꼴은 그대로(계약 §16.7 (나)).

**설계 범위 안의 결정**(장부 기록 요청):
1. **조각 가름에 두 가지를 더함**(item = article 만): ㉮ 괄호 안 쉼표는 가르지 않음(「구 ○○법(2009. 6. 9. 법률 제9765호 …, 이하 같다) 제33조」) ㉯ 앞뒤가 한글이고 뒤에 공백이 없는 쉼표는 가운뎃점 자리로 봄(019 원천이 「아동,청소년의 성보호에 관한 법률」·「초,중등교육법」처럼 가운뎃점을 쉼표로 적음 ㉠). 그리고 ㉰ **항·호·목만 적힌 조각**(「제2항」·「제3호 (가)목」·「제1호의2」·「제1의2호」, 나열 「제1, 3, 6호」의 「3」·「6호」, 「a항」·「(3)목」·「(더)목」, 덧말·문장부호만 남는 「(현행 삭제)」·「/」)은 앞 조각이 읽혔으면 그 조의 이어짐으로 읽힌 것으로 셈 — `article-1` 열쇠가 항·호를 떼므로 채점기가 그 항목을 앞 조의 열쇠로 이미 세기 때문(사람 결정의 「채점기가 못 읽는 항목」에 들지 않음). 계약 문안(쉼표·읽점·쌍반점·줄바꿈으로 가름)을 글자 그대로 쓰면 이 셋이 모두 「못 읽는 조각」이 되어 멀쩡한 정답이 빠짐 — 아래 표의 「글자 그대로」 열.
2. 「제」 없는 조 표기(「시행령 61조」)·법 이름만·별표·부칙 인용은 못 읽힘(계약 예시 그대로) — 채점기(`set-f1-1`·`issue-1`)가 열쇠를 만들지 않는 항목.
3. 판 이름: 새 모듈을 더하면 정본 tree_digest 가 바뀌어 판을 올려야 함(`gen_vendor` ③) → **vf-4 = gold_items 모듈만 더한 판**. 다른 도구의 vf-3 사본은 RELEASES 의 vf-3 행과 그대로 맞음(시험 통과). respgen 의 `VERIFY_VERSION_V1`(검증기 묶음 판 대조)은 vf-3 그대로 — 사본 판(vf-4)과 묶음 판(vf-3)은 다른 것(묶음은 trainset 승인 산출).
4. 원 정답 확인 순서: 쟁점 과제는 극성 확인(긍정·부정) 뒤 참조조문 조각 읽기, 집합 과제는 정답 꼴 짓기 전에 조각 읽기 → 그 뒤 기존 자기 대조. 갈래 이름은 조각 읽기에서 걸리면 `unparsed`·`partial_items`, 그 밖은 `other`.
5. §7 ③ 의 `respgen.set_partial_read` 는 따로 두지 않음 — `gold-items-1` 아래에서는 「일부만 읽힌 채 통과」가 생기지 않고, 그 수가 곧 `partial_items` 임.

**건조 셈**(㉠ 2026-11-22 — trainset 승인 sft 산출 10개 전수, 셈 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/r1b/census.py`, 출력 루트 읽기만):

| 과제(원천) | 대상 | R1 에서 빠짐 | R1b 에서 빠짐(unparsed · partial_items · other) | 몫 | 「글자 그대로」 가름이면 |
|---|---|---|---|---|---|
| reference_articles(019) | 7,236 | 103 | **498**(100 · 397 · 1) | 6.9% | 915 |
| reference_articles(판례) | 47,423 | 130 | **702**(130 · 572 · 0) | 1.5% | 3,337 |
| aihub_115_issue(115) | 47,498 | 0 | **5,684**(744 · 4,940 · 0) | 12.0% | 9,390 |
| aihub_115_criminal_issue(115) | 10,456 | 0 | **123**(16 · 107 · 0) | 1.2% | 1,140 |
| disposition_labels · charge_names(019) | 7,533 | 0 | 0 | 0 | 0 |
| 합 | 120,146 | 233 | **7,007** | 5.8% | 14,782 |

- 115 쟁점 12.0% 의 대부분은 **별표 인용**(「별표 28 중 2. 취소처분 개별기준 일련번호란 2」 925 조각 · 「별표 1」 820 · 「국가유공자… 시행령 별표 1」 382 …)과 법 이름만 적힌 조각(산업재해보상보험법 143 · 민법 135) ㉠. 채점기가 별표를 열쇠로 만들지 않아(article-1 규칙) 지금 보상·채점에서 조용히 빠지던 항목이다. 사람 결정 D2-0588 ③ 「빠지는 몫이 크면 채점기 개선」의 판단 재료 — 시범 보고 표에 그대로 싣는다(문턱 없음).
- **017 뉴스 독해**(D2-0588 ②): 승인 산출 `aihub-news-mrc-sft` 359,215 기록 = `mrc_span` 287,193 · `mrc_boolean` 54,022 · `mrc_unanswerable` 18,000 — 셋 다 대상 표 안(대상 밖 0) ㉠, `gold-items-1` 대상 아님. 배선(R2)만 남음.

- **data-engineer 독립 검증**(㉡ 2026-11-22, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/r1b/de/`): 첫 구현 수치(합 7,119) 전부 재현 · 017 과제 셋 일치 · 빠진 기록 표본은 대부분 진짜 못 읽는 항목(별표·부칙·법 이름만·「제」 없는 조·「제340」·하이픈 조·호만 있는 법령) · **거짓 빠짐 약 2.7%(183~197 기록)** — 꼴: 항·호 나열(「제1, 3, 6호」·「a항」·「(3)목」·「(현행 삭제)」 단독) · 쉼표 뒤 공백 있는 법령명 쪼개짐(「표시, 광고의 공정화에 관한 법률」·「아동, 청소년의…」) · 판례 목록 잡음(「/」·「1.」). 거짓 통과는 수 건(공백 없는 쉼표에 붙은 「부칙」, 닫히지 않은 괄호). → 첫 꼴을 이어짐 규칙에 넣어 고침(위 표가 고친 뒤 수치 — 112 기록이 살아남, 새로 빠진 기록 0 ㉠ 고치기 전후 대조). 이때 이어짐 규칙의 목 표지를 유니코드 범위 `[가-하]`(한글 음절 거의 전부 — 「민법」 같은 낱말이 표지로 읽힘)에서 표지 글자 목록(가~하·거~허)으로 좁힘. 남은 거짓 빠짐(이름 쪼개짐 — 법령명 사전 없이는 가리기 어려움)은 시범 보고에 「빠짐 가운데 가름 탓 약 1% 안팎」으로 적을 것.

**계약 질문**(contract-designer — 고르지 않음):
1. 위 결정 1(가름 셋)을 계약 §6 1b 문안에 올릴지 — (a) 이 구현대로 올림 (b) 글자 그대로로 되돌림(빠짐 14,782 — 7천여 건이 거짓 빠짐) (c) 항·호 이어짐만 올리고 괄호·가운뎃점은 빼기.
2. **판 이름 겹침**: trainset §20 은 `set-f1-2`·`issue-2` 를 더한 묶음을 「vf-4」로 적었는데, 이 회차가 vf-4 를 gold_items 모듈만으로 씀 → T-vf 의 묶음은 vf-5 가 됨. (a) §20 문안을 vf-5 로 (b) T-vf 가 vf-4 에 더하고 이 판을 다시 냄(불가 — 판 바이트 고정) 가운데 (a) 가 남음.
3. 쉼표 뒤 공백이 있는 법령명(019 의 「아동, 청소년의 …」·「표시, 광고의 …」 등)은 가운뎃점으로 볼 수 없어 못 읽힘으로 남음(data-engineer 추정 수십 기록) — 받아들일지, 법령명 사전 대조를 넣는 새 규칙 판(`gold-items-2`)으로 갈지.

**v1 에서 가져온 것·버린 것**: 해당 모듈 없음(§15 — v1 은 재작성 없이 원 답 그대로). v1 의 조문 인용 해석기(`_cites_ok`)는 R1 이 이미 보고용으로 가져옴 — 이 회차는 새로 가져온 것 없음.

**남은 일**: test-engineer — 계약 시험(사본 = 정본 함수 sha, trainset T-vf 가 같은 함수를 쓸 때의 대조) · 실데이터 꼴 골든(위 표의 조각 꼴). trainset T-vf — `set-f1-2`·`issue-2` 가 `gold_items.read_items` 를 씀.

## 17. 배선 회차 R2 — 레시피 단계 · 설정 실키(2026-11-22 — contract-designer · 계획 `docs/design/qwen3-4b-current-server.md` W3, 혼합 쪽 MX-w 는 같은 문서 §9)

> 근거: 사람 결정 D2-0579 [2] · D2-0584 ③④ · D2-0588 ②③ · D2-0635·D2-0636(4B = 이 서버) · 조율자 기록 D2-0639(R1b 끝). 도구 코드·tool.toml 불변(배선만).

**단계 아홉**(원천당 하나 — `respgen_<원천>`, run id `qwen3-4b`): `law` · `precedent` · `aihub_115` · `aihub_criminal` · `aihub_admin` · `aihub_019` · `aihub_mrc016` · `aihub_mrc151` · `aihub_news_mrc`(017 — 켜짐 = `sft.respgen.include_general_mrc`, 나머지 여덟 = 그 원천의 `sources.use.<원천>` — trainset 단계와 같은 스위치).

| 입력·파라미터 | 배선 | 까닭 |
|---|---|---|
| `records` | `art://trainset/<원천>-sft@approved` | 원천 하나에 run 하나(§4) |
| `model` | `art://ckpt/model-ckpt.qwen3-4b-instruct@gate_passed` | 4B 짝 공식 지시 모델(반입 산출 — 영수증 승인 전에는 「막힘」이 정상). 도구가 `pairs[primary]` 와 대조(`rewriter_not_pair`) |
| `verifier` | `art://trainset/trainset-verifiers@approved` | §8 `verifier.covers_scope` |
| `evidence` | `law`·`aihub_criminal`·`aihub_admin` 셋만 `["art://prep/law-clean@approved"]` | 대상 표의 근거 찾기 과제(`article_number`·`article_cloze`·`criminal_statute_qa`·`admin_statute_qa`)의 조 글 — 세 원천 기록의 `source_doc_id` 가 모두 법령 문서(`law:…` ㉠ 표본) · trainset 이 같은 산출을 `clean`·`statute` 로 받음. 나머지 여섯은 근거가 기록 안(`record`) |
| `pairs`·`primary`·`deploy_start`·`models`·`prohibited_models` | `base_model.instruct_pairs`·`base_model.primary`·`base_model.deploy_start`·`base_model.models`·`qa.llm_generated_policy.prohibited_models` | §8 |
| `form`·`keep` | `sft.response_form.form`·`sft.response_form.keep` | 혼합의 `response_form` 과 같은 키(§31.5 ⑥ 대조) |
| `batch`·`seed` | `sft.respgen.batch`·`sft.respgen.seed`(실키 — 아래) | §7 |
| 표본 수 안내 | `sample_from_config: sft.respgen.sample_per_source` | 「표본 먼저」 안내 글자만(실행 열쇠 밖) |
| 산출 | `<원천>-sft-rw-qwen3-4b`(rewritten) · `<원천>-rw-report-qwen3-4b`(report) | 이름 끝 = 이 판의 재작성 모델 — 서버 이전 뒤 8B·14B 의 재작성 산출이 같은 이름을 쓰면 `@approved` 별칭이 옮겨 가 4B 혼합이 저절로 다른 판을 읽음 |

**config 실키**(`recipes/police/config/sft.yaml` — §14 주석 → 실키, cf1 선언 `sft.respgen` 한 키): `batch: 256` · `seed: 0` · `sample_per_source: 1000` · `include_general_mrc: true`(D2-0588 ②). 값은 §14 제안 그대로(사람 결정 값 아님 — batch 는 기계 값).

**설계 범위 안의 결정**(장부 기록 요청):
1. **민사(`aihub-civil-sft`)는 재작성 단계를 두지 않음** — 대상 꼴 기록 0(§12 「민사 0」 ㉡, 과제 `civil_judgment_qa` = 서술형). 재작성 단계를 두면 모델을 띄워 기록을 바이트 그대로 옮기기만 한다. 혼합은 서술형만 든 `sft_jsonl` 을 그대로 받는다(mix §31.5 ③). 계획 표 「원천당 run 10」은 아홉 + 민사 원 산출로 읽음.
2. **단계 = 원천 하나**(§13 R2 문안): GPU 두 장에 run 둘을 따로 띄우기 쉽고(`--jobs` 는 GPU 를 나눠 주지 않음 — runner), 한 원천의 막힘·재시범이 다른 원천에 번지지 않음.
3. **`models` 는 등록부 통째**(§16.6 ⑥): 레시피는 등록부에서 항목 둘만 골라 넘길 수 없음(`cfg_get` 은 점 경로 하나 — 항목 하나를 넘기면 이름 → 항목 표 꼴이 아님). 결과: 등록부에 항목을 더하거나 고치면 respgen run 이 「설정 변경」으로 낡는다(반입 끝난 항목은 불변이라 드묾 — 이전 뒤 새 모델 항목을 더할 때 한 번). 도구가 체크포인트 선언만으로 이름을 찾게 하는 판 올림은 나중 안건.
4. **재작성 모델 이름을 레시피에 적음**(each_model 아님): 짝 표 `instruct_pairs[primary]` 를 레시피가 색인하지 못하고, 지시 후보 목록으로 펼치면 짝이 아닌 두 run 이 늘 `rewriter_not_pair` 로 실패한다. 이전 뒤 주 모델이 바뀌면 새 이름의 단계 모양을 더함(위 산출 이름 규칙과 짝).

**실행 순서**(모두 `pmodel run` — GPU 줄):
1. 반입(W1): 사람이 `config.local.yaml` 에 `base_model.fetch_enabled: true` → `pmodel run fetch_models --run qwen3-4b-instruct` → 영수증 `pmodel decide` 승인 → `pmodel run model_import --run qwen3-4b-instruct`(자동 승격 `@gate_passed`).
2. 표본: `CUDA_VISIBLE_DEVICES=0 pmodel run respgen_<원천> --limit 1000` — 두 장이면 다른 원천을 `CUDA_VISIBLE_DEVICES=1` 로 동시에. 아홉 원천.
3. 시범 보고(§7 「시범에서 꼭 볼 것」 — 과제별 통과율 · 출력 상한 잘림 · `gold_unverifiable` 갈래 · 분포 격차 · 017 포함) → 사람.
4. 전체: `pmodel run respgen_<원천>`(같은 꼴, 장마다 하나) → 산출 승인(`pmodel decide`) → 혼합(계획 문서 §9.5).

**막힘**:
- ① **도구 결함(실행하면 시작 전 `param_invalid`)** ㉠: 파라미터 `models`(← `base_model.models` 통째)의 항목 모델 `ModelEntry` 가 모르는 칸을 거부(extra 금지)하는데, 등록부에는 생성 끝점 항목(`qwen3-5-122b-a10b`·`solar-open-100b`·`gpt-oss-120b`)의 칸 `chat_template_kwargs`·`request_fields`·`thinking.reasoning_channel` 이 있다 → 아홉 run 모두 다섯 오류(레시피 시험 `test_respgen_params_validate` — `xfail(strict)` 로 고정, 고쳐지면 시험이 「뜻밖의 통과」로 알림). R1 시험은 작은 등록부 재료로만 돌아 못 잡음. **고칠 곳 = respgen 도구**(tool-builder): 항목 모델이 등록부의 다른 칸을 받거나 무시(쓰는 칸은 `repo`·`revision`·계열·라이선스·선언뿐) — 레시피는 등록부 항목을 골라 넘길 수 없음(위 결정 3).
- ② 아홉 단계 모두 `model` 입력(4B 지시 반입 산출)이 없어 「막힘」 — 영수증 승인 대기(D2-0640 과 같은 까닭).

**영향받는 도구**: **respgen**(막힘 ① — `ModelEntry` 가 등록부의 생성 끝점 칸을 받게; 계약 문안 §4·§8 은 그대로 — 「등록부 이름·repo·revision 대조」에 필요한 칸만 읽음). 다음 회차: test-engineer — 이 회차 레시피 시험(`packages/pmodel-testing/tests/test_recipe_rw_mix_wiring.py`)과 cf1 옛 키 읽음 검사 좁힘(아래 계획 문서 §9.2 ⑦)의 검토.

### 17.1 막힘 ① 고침 — 구현 절(2026-11-22, tool-builder)

- **고친 곳**: `params.ModelEntry` 에 생성 끝점 항목의 칸 `chat_template_kwargs`·`request_fields`(둘 다 이름 → 값 표)·`reasoning_channel`(값 `separate` 하나), `ThinkingDecl` 에 `reasoning_channel` 을 선택 칸으로 선언. 꼴은 생성 공통 `pmodel_gen.params.GenModel` 과 같음(같은 등록부를 받는 선례 — 칸을 하나씩 선언하고 extra 금지 유지). 이 도구는 받기만 하고 읽지 않음(읽는 칸은 그대로 이름·repo·revision·계열·라이선스).
- **설계 범위 안의 결정**: 「모르는 칸 무시(extra 허용)」 대신 칸 선언을 골랐다 — 등록부 오타(`revison`·`chat_template_kwarg` 등)를 시작 전에 `param_invalid` 로 잡는 성질을 지키려고. 대가: 등록부에 새 칸이 생기면 이 모델에도 칸을 더해야 함(레시피 시험 `test_respgen_params_validate` 가 실제 config 로 알림).
- **시험**: 레시피 시험의 xfail 표지 제거(실제 config 로 아홉 단계 파라미터 검증 통과 ㉠) · 도구 시험 `tests/test_registry_entry.py`(생성 끝점 항목 받음 + CLI 시작 전 검사 통과 · 음성 7건 — 오타 칸·생각 선언 안 오타·추론 칸 값 밖 둘·repo/license/request_fields 꼴 틀림 · CLI 경로 오타 칸 `param_invalid`). 음성 대조 ㉠: 옛 모델로 되돌리면 받음 시험 둘 + 레시피 시험 실패, extra 무시로 느슨하게 하면 오타 시험 셋 실패.
- **낡음**: tool.toml 생성본 변화 없음(`toolspec --check` 통과) · 진짜 출력 루트에 respgen 산출 없음 · `pmodel status --json` 전후(그림자 출력 루트, 진짜 산출 연결) 차이는 설정 파일 경로 표시 3줄뿐 — 단계 상태·낡음 변화 0 ㉠.

## 18. 4B 배선 감사 QW2 고침 — 재작성 모델 항목 하나만 받음(2026-11-22 · tool-builder — 감사 `docs/reviews/2026-11-23_q4b-wiring-audit.md` QW2 · 장부 D2-0646) — 구현 절

> 이 절은 §8 `params.values_present`·`model.is_pair` 행과 §17 표의 `pairs`·`primary`·`deploy_start`·`models` 줄, §17 설계 범위 결정 3 을 바꾼다. 계약 문안(§8 표 두 행)의 맞춤은 contract-designer 몫(보고) · 레시피 아홉 단계의 줄 바꿈은 다음 배선 회차(조율자 — 아래 ③).

**① 무엇이 틀렸나** ㉠: 파라미터 `models ← base_model.models`(19 항목)·`pairs ← base_model.instruct_pairs`·`primary`·`deploy_start` 가 모두 실행 열쇠에 들어(cache_ignore = `log_level` 뿐), 4B 와 무관한 등록부 수정·서버 이전 뒤 `primary` 변경이 재작성 9 run → 혼합 → 지시학습·평가를 낡게 함. 이전 뒤 `primary` = 8B 면 4B run 은 다시 돌려도 `rewriter_not_pair` — 영구 낡음.

**② 고친 것**(파라미터 판 — `params.py` · tool.toml 생성본 · 오류 문구 둘):
- 뺀 파라미터: `models`·`pairs`·`primary`·`deploy_start`(옛 줄을 남긴 배선은 시작 전 `param_invalid` — extra 금지).
- 새 파라미터: `rewriter`(문자열, 필수·null 허용 — 재작성 모델의 등록부 이름, 배선 = 짝 표의 **한 칸** `base_model.instruct_pairs.<주 모델 기반 이름>`) · `rewriter_entry`(등록부 항목 하나 `ModelEntry` — 배선 = `base_model.models.<짝 이름>`).
- `params.values_present`: `rewriter` 가 비면 `param_value_missing`(짝 표에 그 기반의 칸이 null).
- `model.is_pair`(검사 이름·오류 이름 `rewriter_not_pair` 그대로): 받은 체크포인트 `source.repo`·`source.revision` = `rewriter_entry.repo`·`revision`. 「주 모델의 짝인가」는 배선이 짝 표의 그 기반 칸을 가리키는 것으로 정해짐(§17 결정 4 — 재작성 모델 이름은 이미 레시피에 적음).
- `model.output_use_allowed`: 계열 = `rewriter_entry.family`(옛: 체크포인트와 맞은 등록부 항목들의 계열 — 같은 값). 산출 기록 `meta.rewrite.model.name` = `rewriter`(체크포인트가 항목과 맞을 때).
- toolspec: 중첩 객체 칸(`thinking`·`dims`·`tokenizer`)을 칸 표로 적게 `_ftype` 을 ckpt toolspec 꼴로 넓힘(생성본에 `rewriter_entry` 칸 선언).
- **설계 범위 안의 결정**(장부 기록 요청): 이름과 항목을 두 파라미터로 받음 — 레시피는 config 점 경로 하나씩만 넘기고(`cfg_get`), 등록부 항목에는 자기 이름 칸이 없으며 체크포인트에도 등록부 이름이 없음. 이름 ↔ 항목 일치(경로 끝 = 짝 표 값)는 도구가 볼 수 없어 **레시피 시험**이 묶음(아래 ③ 제안). each_model 의 `model` 꼴(항목 + name)은 이 도구의 소비 역할 `model`(체크포인트)과 이름이 겹쳐 쓸 수 없음.

**③ 레시피 줄 제안**(조율자 — 다음 배선 회차, 아홉 단계 모두 같은 꼴):
```yaml
        params_from_config:
          rewriter: base_model.instruct_pairs.qwen3-4b-base      # 짝 표의 4B 칸 = qwen3-4b-instruct
          rewriter_entry: base_model.models.qwen3-4b-instruct    # 그 항목 하나
          prohibited_models: qa.llm_generated_policy.prohibited_models
          form: sft.response_form.form
          keep: sft.response_form.keep
          batch: sft.respgen.batch
          seed: sft.respgen.seed
```
(`pairs`·`primary`·`deploy_start`·`models` 네 줄을 뺌.) 레시피 시험 `test_recipe_rw_mix_wiring.py::test_respgen_params_validate` 는 이 줄로 바뀌기 전까지 **실패**(옛 네 칸 extra) — test-engineer 가 함께: ⓐ `rewriter_entry` 경로 끝 이름 = `cfg_get(rewriter 경로)` 값 ⓑ `consumes.model` 의 `model-ckpt.<갈래>` = 그 이름의 `.`→`-` ⓒ 짝 표 경로의 기반 이름 = `base_model.primary`(이 서버 — 이전 뒤 새 단계 모양은 그 기반으로). 이름에 `.` 이 든 모델(`qwen3.5-9b`)은 점 경로로 못 가리킴 — 지금 대상 아님.

**④ 열쇠 실측** ㉠(`pmodel_core.recipe.cfg_get`·`key_params`·`run_key` 로 실제 config 에서 셈 — 시험 `tests/test_qw2_rewriter_key.py`): 무관한 수정 여섯(다른 항목 칸·항목 더함·4B 기반 항목 칸·`primary` = 8B·`deploy_start` 적음·다른 짝 표 칸) → 열쇠 **같음**; 짝 모델 항목 판·라이선스·생각 선언·짝 표의 4B 칸 → **바뀜**. 음성 대조 ㉠: 옛 배선(네 칸)으로 세면 「다른 항목 칸」·「주 모델 8B」 모두 열쇠가 바뀜.

**⑤ 시험**: `test_qw2_rewriter_key.py`(12 — 위 열쇠 10 · 옛 파라미터 넷 거부 · 항목 판이 체크포인트와 다르면 `rewriter_not_pair`) · `respgen_fx.world` 를 새 파라미터로 · `test_respgen.py` 시작 전 검사 표 넷을 항목 칸으로(「주 모델 비어 있음」 → 「재작성 모델 이름 비어 있음」) · `test_registry_entry.py` 를 항목 하나 꼴로(생성 끝점 칸 받음·오타 칸 거부 유지). respgen 시험 80 통과.

**⑥ 낡음·호환**: 진짜 출력 루트에 respgen 산출 없음 ㉠ → `[compat]` 불필요. 오류 문구 둘(`param_value_missing`·`rewriter_not_pair`) 바뀜 — 사용자에게 보이는 글(ux 검사 요청).

**⑦ 독립 검증**(data-engineer ㉠): 제안 줄 일곱이 실제 config 에서 풀리고 스키마 통과 · 무관한 변이 13 열쇠 같음, 관련 변이 8 바뀜, 옛 배선 음성 대조 재현 · 가짜 엔진 표본에서 `meta.rewrite.model.name` 채워짐. **주의**: 이름과 항목이 엇갈리면(`rewriter` = 다른 모델 이름, 항목·체크포인트는 4B 지시) 도구는 통과하고 틀린 이름을 기록에 적음 — ③ 의 레시피 시험 ⓐⓑ 가 다음 배선 회차에 **반드시** 있어야 함. 항목이 통째로 열쇠라 안 읽는 칸(`arch`·`params_b` 등)을 고쳐도 열쇠가 바뀜(그 항목 하나뿐 — 안전한 쪽).

## 19. 첫 GPU 실행 막힘 고침 — vLLM 작업 프로세스의 체크포인트 경로·주고받기 통로(2026-11-23 · tool-builder · 장부 D2-0650 ③) — 구현 절

**① 무엇이 틀렸나** ㉠(`output/_runs/respgen_law/qwen3-4b/attempt_001/stdout.log` 직접 읽음): 반입 체크포인트는 `model/`(config.json·가중치)과 `tokenizer/`(tokenizer.json·tokenizer_config.json·vocab·merges·LICENSE — config.json 없음)로 나뉜다. 작업 프로세스가 `tokenizer/` 를 vLLM `tokenizer=` 로 넘겼고, vLLM 0.28 은 토크나이저 경로에서도 `get_config` 를 부른다(`vllm/tokenizers/registry.py` `get_tokenizer`) → `ValueError: Unrecognized model … Should have a model_type key`. 이 오류는 vLLM 이 그 자리에서 삼키지만(`contextlib.suppress(ValueError)`) 재시도 기록을 남긴다. **부르는 쪽을 실제로 죽인 것은 두 번째 결함**: vLLM 기록기의 기본 출력이 표준 출력(`VLLM_LOGGING_STREAM=ext://sys.stdout`)이라 기록 줄이 JSON 줄 통로에 섞였고, 부르는 쪽이 그 줄을 JSON 으로 읽다 `JSONDecodeError` → 통로가 닫혀 작업 프로세스도 `BrokenPipeError`. CPU 재현 ㉠: 떼어 내기 없이는 vLLM 기록기·자식 프로세스 출력이 표준 출력 첫 줄로 나옴.

**② 고친 것**(`engines/vllm.py` — eval `engines/vllmgen.py` 도 글자 같은 규칙):
- `build_ckpt_view(model_dir, tokenizer_dir, dest)`: 두 폴더의 항목을 **심볼릭 링크로** 모은 임시 폴더(작업 프로세스의 `tempfile` 아래, 프로세스가 끝나면 지움)를 짓고, 토크나이저(`AutoTokenizer`)와 vLLM 의 `model`·`tokenizer` 에 같은 폴더를 넘긴다. 원본 체크포인트는 건드리지 않음(반입 산출 낡음 0). 정식 인자 조사: vLLM 의 `hf_config_path` 는 모델 쪽 config 만 바꾸고 토크나이저 쪽 `get_config` 에는 닿지 않음 → 보기 폴더를 고름.
- 이름 규칙: ① 모델 몫(`config.json`·`generation_config.json`·`*.safetensors`·`*.bin`·`*.pt`·`*.pth`·`*.gguf`·`*.index.json`)은 `model/` 에서만 — `tokenizer/` 에 같은 이름이 있으면 바이트가 같을 때만 허용, 다르거나 `model/` 에 없으면 오류(체크포인트가 서로 어긋남). ② `tokenizer/` 의 나머지는 모두 `tokenizer/` 에서(같은 이름이 `model/` 에도 있으면 `tokenizer/` 가 이김). ③ `model/` 에만 있는 토크나이저 계열(`tokenizer*`·`vocab*`·`merges*`·`special_tokens_map.json`·`added_tokens.json`·`chat_template*` 등)은 넣지 않음 — **채팅 틀은 `tokenizer/` 의 것만**(tokenizer_config.json 또는 tokenizer/chat_template.jinja). ④ `model/` 의 그 밖 항목은 그대로. 점으로 시작하는 이름은 뺌. 결과에 `config.json`(model 쪽)·`tokenizer.json`/`tokenizer_config.json`(tokenizer 쪽)이 없으면 오류.
- `_protocol_stream()`: 작업 프로세스 시작 때 fd 1 의 사본을 주고받기 통로로 떼어 내고 fd 1 은 표준 오류로 돌린다(vLLM 기록기·엔진 자식 프로세스·C 라이브러리 출력이 통로에 못 섞임 — 그 글은 run 의 stdout.log 에 남음). 부르는 쪽 `_call` 은 JSON 이 아닌 줄을 받으면 그 줄 앞 200자를 담은 `RuntimeError` 를 냄(사용자에게 보이는 글 — ux 검사 요청).

**③ CPU 확인** ㉠(실제 실행 환경 `envs/infer-vllm` 인터프리터, `CUDA_VISIBLE_DEVICES=` · 진짜 4B 체크포인트 `model-ckpt.qwen3-4b-instruct/79baa9094ca9` 는 읽기만, 보기 폴더는 임시 폴더): 링크 9(tokenizer 5·model 4)·빠진 것 0 · `AutoConfig`(보기) = qwen3 · 고치기 전 경로(`tokenizer/` 만)는 `AutoConfig`·vLLM `get_config` 모두 `ValueError`(음성 대조) · vLLM `get_config`(보기) = qwen3 · `AutoTokenizer` 원래 경로 대 보기: 클래스 `Qwen2Tokenizer` 같음, 어휘 151,669 같음, 채팅 틀 렌더 글·토큰 id(41개) 같음 · vLLM `get_tokenizer`(보기)의 토큰 id 같음. eval 사본도 같은 결과.

**④ 시험** `tests/test_vllm_ckpt_view.py`(12 — CPU 약 11초): 4B 이름 꼴 가짜 파일로 링크 대상·원본 불변 · 이름 규칙 ①~④ · 거부 넷(토크나이저 쪽 다른 config.json·가중치, 모델 config 없음, 토크나이저 파일 없음)·비어 있지 않은 대상·없는 폴더 · 작업 프로세스가 원래 경로를 vLLM 에 넘기지 않음(글자 대조) · 통로 떼어 내기(떼지 않으면 첫 줄이 JSON 아님 — 음성 대조) · JSON 아닌 줄 오류 글 · `envs/infer-vllm` 로 작은 합성 토크나이저·qwen3 config 를 CPU 에서 읽음(고치기 전 경로 실패 음성 대조 포함, 환경 없으면 건너뜀). 음성 대조 ㉠: 토크나이저 계열 거름·fd 돌리기를 지우면 두 시험이 실패.

**⑤ 낡음·호환**: 진짜 출력 루트에 respgen 산출 없음 ㉠ → `[compat]` 불필요. 판 이름·파라미터·산출 꼴 변화 없음. `pmodel status --json` 전후 단계 190 상태 같음 ㉠(eval.md §36). 남은 것: 실 GPU 1회(조율자 몫 — `pmodel run`).

### 19.1 이어 막힘 고침 — FlashInfer 표본기의 실행 중 빌드가 ninja 를 못 찾음(2026-11-23 · tool-builder) — 구현 절

**① 무엇이 틀렸나** ㉠(`output/_runs/respgen_law/qwen3-4b/attempt_002/stdout.log` 60~135줄 직접 읽음 — eval `a0_gen_tune` 도 같은 증상이라고 조율자가 알림 ㉢): §19 고침 뒤 vLLM 은 체크포인트를 읽고 torch.compile 까지 갔으나, 기동 예열(`warmup_kernels` → `sample_tokens`)에서 표본기를 한 번 돌릴 때 기본값(`VLLM_USE_FLASHINFER_SAMPLER` 미설정 = 켬)이라 FlashInfer top-k/top-p 표본기를 골랐고, 그 커널은 미리 빌드된 사본(`flashinfer_jit_cache`·`flashinfer_cubin`)이 환경에 없어 **실행 중 JIT 빌드**(`run_ninja`)로 갔다 → `FileNotFoundError: 'ninja'` → `Engine core initialization failed`. ninja 는 `envs/infer-vllm/bin/ninja` 에 있으나, 작업 프로세스는 `envs/infer-vllm/bin/python` 으로만 뜨고 PATH 에 그 bin 이 없었다(가상환경을 「켜지」 않은 상태).

**② 고친 것**(`engines/vllm.py` — eval `engines/vllmgen.py` 도 글자 같은 규칙):
- `worker_env(environ, executable)`: 작업 프로세스 환경을 만드는 함수로 떼어 냄(KEEP_ENV 만 남김·PYTHONPATH·오프라인 설정은 그대로). **PATH 맨 앞에 인터프리터의 bin 폴더**(심볼릭 링크를 풀지 않음 — 풀면 기반 파이썬 자리라 가상환경 bin 이 아님), 중복 없앰, PATH 가 없으면 `os.defpath` 를 뒤에(unshare·sh 를 찾게).
- `ENGINE_ENV = {"VLLM_USE_FLASHINFER_SAMPLER": "0"}`(바깥 값보다 이김): **FlashInfer 표본기를 끔.** 근거 ㉠(`vllm/v1/worker/gpu/sample/sampler.py` 272~281줄): vLLM 은 요청에 탐욕(온도 0)이나 명시 씨앗이 하나라도 있으면 FlashInfer 표본기를 쓰지 않는다 — 우리 요청은 둘 다(온도 0·`seed=`)라 **실제 생성에는 원래 쓰이지 않고 예열에서만 불린다** → 꺼도 생성 결과는 같고, 실행 중 빌드·컴파일러 판·빌드 캐시 자리에 기대지 않는다. pdf2md §3.3.3 「실행 중 빌드 금지(`VLLM_USE_FLASHINFER_SAMPLER=0`)」와 같은 선택(선례 `docs/research/2026-10-23_mineru-setup.md` 57줄).
- 정하지 않은 것과 이유: (가) **CUDA_HOME 은 넣지 않음** — 표본기를 끄면 알려진 빌드 경로가 없고, 혹시 다른 경로가 빌드하더라도 FlashInfer 의 nvcc 탐색(`flashinfer/jit/cpp_ext.py` `get_cuda_path`: CUDA_HOME → PATH 의 nvcc → `/usr/local/cuda`)이 시스템 `/usr/local/cuda`(nvcc 13.2) 로 가며 아래 ③ 처럼 빌드가 됨. 환경 안 `nvidia/cu13` 의 nvcc 는 13.4 로 torch(13.0)·시스템(13.2)보다 새로워 일부러 가리키지 않음. (나) **빌드 캐시 자리(`FLASHINFER_WORKSPACE_BASE`)는 옮기지 않음** — 표본기를 끄면 FlashInfer 빌드가 없어 캐시도 생기지 않음. vLLM torch.compile 캐시가 이미 홈(`~/.cache/vllm`)에 쌓이는데(위 로그 ㉠) 이것과 함께 옮길지는 따로 정할 일(엔진 감싸개에 작업 폴더가 넘어오지 않음 — pdf2md 처럼 work_dir 아래로 두려면 호출 쪽 배선이 필요). 캐시는 결과 바이트에 닿지 않고 내려받기도 없음.

**③ CPU 확인** ㉠(실제 `envs/infer-vllm` 인터프리터, `CUDA_VISIBLE_DEVICES=`, 임시 파일은 저장소 밖 임시 폴더): `worker_env` 로 만든 환경에서 `shutil.which("ninja")` = `envs/infer-vllm/bin/ninja`, `vllm.envs.VLLM_USE_FLASHINFER_SAMPLER` = 거짓, FlashInfer `get_cuda_path()` = `/usr/local/cuda`, `unshare` 찾음 · 고치기 전 꼴 환경: ninja 없음·표본기 켬(사고 재현). 대비 경로: 표본기를 켠다 해도 PATH 붙이기만으로 FlashInfer 표본기 모듈 JIT 빌드가 CPU 에서 끝남(`gen_sampling_module().build()`, 대상 아키텍처 8.0 지정, 113초, `sampling.so` 생김) — PATH 에서 그 bin 을 빼면 같은 `FileNotFoundError: 'ninja'`(음성 대조).

**④ 시험** `tests/test_vllm_worker_env.py`(5 — CPU 약 5초): PATH 앞 붙이기·중복 없앰 · PATH 없을 때 defpath · 가상환경 심볼릭 링크를 풀지 않음 · 표본기 끔(바깥 값보다 이김)·오프라인 설정·키 변수 거름 · `envs/infer-vllm` 인터프리터로 ninja 찾음·표본기 꺼짐, 고치기 전 꼴은 표본기 켬(환경 없으면 건너뜀). 음성 대조 ㉠: PATH 붙이기를 지우면 4건, `ENGINE_ENV` 적용을 지우면 2건 실패.

**⑤ 낡음·호환**: 진짜 출력 루트에 respgen 산출 없음 ㉠ → `[compat]` 불필요. 판 이름·파라미터·산출 꼴 변화 없음. `pmodel status --json` 전후 대조는 eval.md §36.1. 남은 것: 실 GPU 1회(조율자 몫 — `pmodel run`).

## 20. 재작성 품질 회차 — 빈칸 근거 검사 · 기간 계산 원 응답 유지 · 문맥 상한(2026-11-23 · tool-builder · 사람 결정 D2-0654 ①③ + 019 표본 실행 실패) — 구현 절

> 코드: `consts.py`(`DROP_REASONS` 여덟 · `KEEP_ID`·`KEEP_TASKS_V1` · `EVIDENCE_RULE_ID`·`EVIDENCE_RULE_TASKS`·`BLANK_MARK_RE` · `CTX_RULE_ID` · `CONST_VERSIONS` 에 넷) · `rewrite.py`(`Gold.task` · `evidence_norm`·`evidence_body`·`evidence_supported` · `keep_text`·`keep` · `accept` 끝에 근거 규칙) · `run.py`(유지 과제 갈래 · 프롬프트 토큰 셈과 엔진 앞 거름 · `logs/context_limit.json` · 분포 격차 표본의 문맥 상한 거름) · `typechecks.py`(`applied` 가 model·engine None 을 받음 · 종료 검사 셋) · `engines/{vllm,fake}.py`(`count_prompts`·`max_model_len`) · `__init__.CONTRACT_VERSION = 2` · tool.toml(`contract_version = 2` · measure 문안) · **types.toml**(`rewrite_drop_reason` 닫힌 목록에 둘 · 주석 둘 — 선언 변경, contract-auditor 확인 요청).
> 시험: 새 `tools/respgen/tests/test_d2_0654_quality.py`(28) · mix `test_mix_rw.py` 에 1(유지 꼴 받음 + 음성 대조) · `rw_fixture.py` 에 `keep_style`. respgen 시험 125 통과(기존 97 그대로).

### 20.1 ① 빈칸 과제 근거 검사 `rw-evidence-1`(D2-0654 ①)

- **대상**: `article_cloze` 만(`EVIDENCE_RULE_TASKS`) — 사람 결정대로 다른 꼴로 넓히지 않음(`article_number` 근거는 그대로, D2-0654 ②).
- **규칙**(한 함수 `rewrite.evidence_supported` — 생성 직후 채택 `accept` 와 종료 검사 `rewrite.reverified` 가 같이 부름): 근거 = 마지막 「답:」 줄 앞 글. ㉮ 근거에 빈칸 표지(`＿` 하나 이상 또는 `_` 둘 이상 — 원 문항의 빈칸 꼴 「＿＿」과 그 변형)가 없고 ㉯ 근거에 답 글이 들어 있어야 함. 대조 정규화 = NFKC(전각 숫자) · 숫자 사이 쉼표 없앰 · 답 글은 공백을 모두 없애고 근거 쪽에서는 답 글 글자 사이 공백을 허용해 찾음. 답 글이 숫자로 시작하면 바로 앞 글자가 숫자·소수점이 아니어야 함(「30일」이 「130일」·「1.30일」 안에서 맞지 않게 — 「1. 1년의 범위」처럼 목록 번호 뒤 공백은 경계로 봄). 근거의 고유어 수 + 세는 말(한·두·세·네·다섯~열 + 명·개·회·번·대·건·곳·척·장·인·사람)은 숫자로 읽음(「한 명」 = 「1명」). 날짜의 일(「6월 30일」)은 그대로 셈 — 빈칸이 날짜의 일인 문항이 흔함(「다음 해 6월 ＿＿까지」 ㉠). 근거가 비면 거짓.
- **어기면** 새 빠짐 사유 **`evidence_unsupported`**(원 응답으로 되채우지 않음 — 다른 대상 실패와 같음). 사유 순서는 맨 끝(정답 일치·길이·언어를 모두 통과한 기록만 이 사유로 옴 — 앞 사유들의 셈이 바뀌지 않음).
- **재시도**: 이 도구는 탐욕 1회 생성이라 재시도 구조가 없음 — 안내 반영 없음.

### 20.2 ③ 기간 계산 원 응답 유지 `rw-keep-1`(D2-0654 ③)

- **대상**: `deadline_calc`(`KEEP_TASKS_V1`). 꼴(`date`)은 대상 표 그대로 — 모델로 다시 쓰지 않을 뿐이다. 계약의 「대상 밖 = 그대로 통과(`applied = false`, messages 바이트 같음)」 개념은 쓰지 않았다: 그 개념은 사용자 턴·답 줄을 바꾸지 않는데, 이 과제는 사용자 턴 규칙(`rw-user-1` — 날짜 꼬리)과 답 줄 정규 꼴을 맞춰야 하고, `applied = false` 인 대상 꼴 기록은 mix 가 `response_form_unmet` 으로 거부한다.
- **동작**: 모델을 부르지 않음. 정답 확인(1b)은 그대로 → 원 응답의 마지막 줄(뒤 빈 줄 뺀)이 답 줄이면 정답의 정규 꼴 「답: YYYY-MM-DD」로 바꾸고, 아니면 덧붙임 → 같은 검증기(`exact-1` date)로 대조(아니면 `answer_mismatch`). 문장 수·한국어 몫 규칙은 쓰지 않음(원 응답은 trainset 이 결정적으로 지은 단계별 계산 — 모델 출력이 아님). 생각 표지가 있으면 채택과 같이 지우고 `think_leak` 으로 셈.
- **기록**: `meta.rewrite = {applied: true, model: null, prompt_ref: "rw-keep-1", user_rule_ref, ans_tail_ref, verifier, original_sha256, engine: null}` — 칸 여덟은 그대로(꼴 검사 불변), 모델이 쓰지 않았으므로 model·engine 은 null. 인용 미확인 몫·분포 격차 표본에는 넣지 않음(모델 출력이 아님), 길이(`len_tokens`)·통과 셈에는 넣음. `logs/context_limit.json` 의 `kept_original.records` 에 수.
- **종료 검사**: 유지 과제는 `prompt_ref = rw-keep-1`·model·engine null 이고 응답 = `rewrite.keep(입력)` 과 바이트 같음(아니면 `rewrite.passthrough_bytes`). 다른 대상 과제가 이 표지를 쓰거나 model·engine 이 없으면 `rewrite.meta_unchanged`.
- **mix 와의 관계** ㉠: mix 의 꼴 검사(`inputs.response_form`)는 `meta.rewrite.applied is True` 만 본다(`sftmix.py`) → 유지 기록은 「꼴 충족」. 사본 표 `RW_FORMS_V1` 은 바꿀 것 없음(`date` 가 여전히 대상 꼴 — 재작성 산출 안에서 applied true 로 옴). mix 가 기록의 `rewrite.model` 을 읽는 곳 없음(재작성 모델 하나 검사는 산출 params 의 model 로 봄). 확인 시험 `test_keep_style_records_meet_form`(유지 꼴 다섯 → 꼴 검사 항목 없음 / 같은 재료에서 applied 거짓 → `inputs.response_form` — 음성 대조). 주의: `test_mix_rw.py` 의 기존 13건은 **HEAD 에서 이미 실패**(설정 실키 `sft.mix.police_share_extra_targets`·`police_statute_ids_*` 와 fixture 파라미터가 어긋나 `config_value_mismatch`) — 이 회차 전후 실패 목록 같음 ㉠(HEAD 사본에서 돌려 대조). 그래서 새 시험은 rc 대신 꼴 검사 항목 유무로 봄.

### 20.3 문맥 상한 `rw-ctx-1`(019 표본 실행 실패 — `output/_runs/respgen_aihub_019/qwen3-4b/attempt_001`)

- **사고** ㉠: `VLLMValidationError: maximum context length is 40960 tokens … prompt contains at least 40961 input tokens` 로 run 전체가 실패(데이터 한 건이 파이프라인을 세움).
- **규칙**: 렌더한 재작성 프롬프트(엔진 `render` — 재작성 모델 채팅 틀·생각 끔, 실제로 엔진에 넣는 글 그대로)의 토큰 수 + 출력 상한 `RW_MAX_NEW_V1`(384) > 엔진 `max_model_len` 이면 엔진에 보내지 않고 **`prompt_too_long`**(사유 순서 셋째 — 생성 전 셋 `option_markers` → `gold_unverifiable` → `prompt_too_long`). 토큰 셈은 엔진 토크나이저로 특수 토큰 기본값(vLLM 이 글 프롬프트를 토큰으로 바꾸는 방식 — Qwen3 는 BOS 를 붙이지 않아 차이 없음), `max_model_len` 은 vLLM 이 정한 값(`llm_engine.model_config.max_model_len` — 4B 는 config `max_position_embeddings` 40,960 ㉠, 실행 기록 「Using max model len 40960」 ㉠). 출력 상한을 함께 빼는 것은 조율자 지시(vLLM 0.28 자체는 프롬프트만 상한과 대조하고 출력은 남은 자리로 자름 ㉠ `vllm/renderers/params.py`) — 상한에 붙은 프롬프트가 잘린 출력으로 `too_long` 이 되지 않고 따로 셈.
- **결정성·재개**: 거른 기록은 부분 산출 `gen_*.jsonl.zst` 에 `{skipped: "prompt_too_long", prompt_tokens}` 로 적어 재개가 같은 처분을 받음. `max_model_len`·프롬프트 상한은 처음 엔진을 띄운 실행이 부분 산출 `ctx.json` 에 적고 재개만인 실행이 읽음(한 번에 돈 실행과 logs 가 같음). 분포 격차(`gap`) 표본도 원·새 (프롬프트 + 응답)이 상한을 넘는 쌍은 건너뜀(우도 계산도 같은 상한에 걸림).
- **기록**: `logs/context_limit.json = {rule, max_model_len, max_new_tokens, prompt_limit, prompt_too_long, prompt_tokens_dropped{p50, p90, max}, kept_original{rule, records}}` — 엔진을 띄우지 않은 실행이면 max_model_len·prompt_limit 은 null(재지 않음).
- **가짜 엔진**: 문맥 상한 손잡이 `*max_model_len`(기본 40,960 — 글자 = 토큰, 판 문자열에 듦) · 상한을 넘는 프롬프트를 받으면 실엔진처럼 `ValueError`(사고 재현용).

### 20.4 오프라인 셈(GPU 없음 · 원격 호출 없음)

**① 법령 표본 산출**(`output/respgen/law-sft-rw-qwen3-4b/5c2bc7baecaa` — 표본 1,000, 승인 안 됨, 읽기만 · 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/rwq/offline_law.py`) ㉠:

| 과제 | 표본 통과 | 새 검사로 빠짐 | 내역 |
|---|---|---|---|
| article_cloze | 204 | **28**(13.7%) | 빈칸 남음 20(그 가운데 빈칸째 인용 뒤 답을 따로 말함 8 ㉡) · 근거에 답 글 없음 5 · 근거 없음 3 |
| deadline_calc | 12 | 0 | 유지 12 전부 원 응답과 바이트 같음(원 응답이 이미 「답: YYYY-MM-DD」로 끝남 — trainset 산출 1,500 전수 ㉠) · 응답 글자 합 원 3,758 대 재작성 1,609 |

- 장부 D2-0653 의 22/204(빈칸 12·답 없음 7·본문 없음 3)와의 대조 ㉡(data-engineer 독립 점검 — `/home/knpu/.claude/jobs/e23e1d7f/tmp/rwq/de/`): 그 셈 스크립트(`/home/knpu/.claude/jobs/e23e1d7f/tmp/rw/a7.py`)를 같은 산출에 지금 돌리면 30(빈칸 20)이고 입력 기록·글은 산출과 같음 — 22 의 빈칸 12 는 「빈칸이 남고 답도 없는」 수와 같아, 장부 시점 판이 「빈칸째 인용 뒤 답을 따로 말한」 8 을 뺀 것으로 추정(옛 판은 확인 못 함). 사람 결정 문안(빈칸 없음 + 답 있음)대로면 8 도 빠짐. 30 건 눈 점검 ㉡: 빈칸+답 없음 12 · 빈칸째 인용+답 따로 8 · 근거 없음 3 · 답과 다른 사실 5 · **「한 명」 표기라 거짓 빠짐 2** → 고유어 수 읽기를 넣어 28 ㉠. 통과 표본 20 에서 거짓 통과 의심 1(답 30일이 「6월 30일」 날짜에서 맞음)은 ㉠ 문항 확인 결과 빈칸이 「다음 해 6월 ＿＿까지」 — 날짜의 일이 정답이라 거짓 통과가 아님(날짜 제외 규칙을 넣으면 정상 6 건이 빠져 넣지 않음 ㉠). 얕은 통과(「빈칸은 2년이다」처럼 단정만) 2 는 문안상 통과.

**② 019 원천 문맥 상한**(승인 trainset 산출 `aihub-019-sft` cd1faa0bb89f 전수 · 4B 체크포인트 토크나이저·채팅 틀(`enable_thinking=False`)로 렌더한 rw-1 프롬프트 · `envs/infer-vllm` CPU · 스크립트 `offline_019.py`) ㉠: 기록 14,769 = 생성 대상 14,271 + 정답 확인 실패 498. **`prompt_too_long` 44**(모두 `disposition_labels` — 판결문 전문 지문, 최대 328,492 토큰), 표본 1,000(sha 순 앞)에서는 **4**. 프롬프트 토큰 p50 1,353 · p90 6,616 · p99 25,120.

### 20.5 설계 범위 안의 결정(장부 기록 요청)

1. 유지 과제는 `applied = true` + `prompt_ref = rw-keep-1` + model·engine null(새 칸을 만들지 않고 기존 여덟 칸 — 타입 꼴 불변).
2. 사유 두 개의 순서: `prompt_too_long` 셋째(생성 전), `evidence_unsupported` 맨 끝.
3. 빈칸 표지 = `＿` 하나 이상 또는 `_` 둘 이상. 답 글 앞 숫자 경계. 고유어 수 + 세는 말을 숫자로(「한 명」 = 「1명」). 날짜의 일은 제외하지 않음.
4. 분포 격차 표본은 문맥 상한 안 쌍만(sha 순 다음 기록으로 채움).
5. contract_version 1 → 2(types.toml 주석 「값을 늘리면 생산자 contract_version 을 올림」 그대로).

### 20.6 낡음·호환

- 진짜 출력 루트의 respgen 산출 16개(원천 8 × 기록·보고)는 모두 **표본 실행**(limit 1,000)이고 승격 기록 0 ㉠(`_registry/promotions.jsonl` 에 respgen 0) → 끝난 산출 없음, `[compat]` 불필요. 소스가 바뀌어 같은 명령의 표본은 새 열쇠로 다시 돎.
- `pmodel status --json` 전후 ㉠(그림자 출력 루트, 두 실행 사이 약 40분): 단계 190 가운데 respgen 아홉·sft 열일곱 세부까지 같음. 상태가 다른 단계 셋(`sftgen_extra_pilot_manual`·`sftgen_extra_pilot_admrul`·`a0_gen_tune_pool`)과 세부만 다른 넷(`qagen_bulk_core_kci`·`a0_gen_watch_kmmlu_redux`·`blend_main`·`blend_pilot`)은 그 사이 다른 실행·승인이 진행된 것(실행 중·승인 대기 문구) — 이 회차 변경과 무관.

### 20.7 계약 질문(contract-designer — 고르지 않음)

1. §6 ④·§9·§10 문안에 사유 둘(`prompt_too_long`·`evidence_unsupported`)·유지 과제(`rw-keep-1`)·문맥 상한 규칙을 올릴지 — 이 절의 구현을 그대로 (a) 올림 (b) 순서만 바꿔 올림(예: `evidence_unsupported` 를 `answer_mismatch` 바로 뒤로 — 셈이 달라짐) (c) 유지 과제를 별도 표지 칸(`meta.rewrite.mode`)으로 — 타입 꼴 변경.
2. 「빈칸째 인용한 뒤 답을 따로 말한」 근거(표본 8)를 빼는 것이 사람 결정의 뜻인지 — 문안 그대로면 빠짐(이 구현), 빼지 않으려면 「빈칸 없음」 조건을 「답이 있으면 빈칸 허용」으로 바꿔야 함(규칙 판 rw-evidence-2). 장부 D2-0653 의 22 는 이 구현 기준 28 로 고칠 것.

### 20.8 v1 에서 가져온 것 · 버린 것

- 가져온 것: 해당 모듈 없음(v1 은 재작성 없이 원 응답 그대로 — §15). 문맥 상한은 v1 사고 목록의 「데이터 실패는 파이프라인을 세우지 않음 — 격리하고 센다」를 따름.
- 버린 것: 없음.

## 21. 판 3 문안 — 명령 `selfgen`: C 갈래 일반 몫의 출발 모델 자기 생성(사람 결정 D2-0662 ①, 계약 문안 2026-11-23 · contract-designer — 구현 회차 R-sg 대기)

> 근거: 장부 **D2-0662 ①**(C 갈래 혼합 S_C 의 일반 몫(0.10) 응답을 출발 모델 — 같은 크기 공식 지시 — 자기 생성으로, 오프라인 한 번 · 생각 끔 · 온도 0 · 씨앗 · B 갈래 일반 몫은 외부 응답 그대로) · D2-0661(분석 `docs/research/2026-11-23_v1-sft-deep-analysis.md` §4.2 N2·§5 [1]) · D2-0068 ①②③(허용 모델 출력 · 레코드마다 생성 모델 이름) · D2-0050(증류 보류) · D2-0584 ③(C 는 자기 재작성) · D2-0048 · D2-0049. 이 절이 앞 절과 겹치면 이 절이 이김(명령 `rewrite` 의 규칙은 바꾸지 않음). 2026 기출 내용 없음. 수치 ㉠ = 이 회차가 셈 · ㉡ = 원문에서 읽음 · 어림 = 가정을 밝힌 계산.

### 21.1 한 줄 요약

trainset `general` 산출(`general_sft_jsonl` — 일반 지시 원천 하나)을 받아, 각 기록의 **첫 사용자 턴까지**를 C 갈래 출발 모델(`base_model.deploy_start`, null 이면 주 모델의 짝 공식 지시 — 4B 면 Qwen3-4B)의 채팅 틀로 생각 끔 렌더해 **탐욕(온도 0)·고정 씨앗으로 한 번** 생성하고, 그 응답으로 assistant 턴을 바꾼 기록을 낸다. 정답 대조는 없다(일반 지시는 정답이 없는 열린 과제 — 목적은 출발 모델이 이미 가진 응답 분포를 되풀이시켜 일반 능력을 보존하는 것). 잘린·빈·생각 구간이 남은 출력만 빼고 센다.

### 21.2 어느 도구가 하나 — respgen 새 명령으로 고른 까닭(설계 범위 안의 결정)

| 후보 | 판단 |
|---|---|
| **respgen 새 명령 `selfgen`**(고름) | 필요한 것이 respgen 에 이미 다 있다: 판 고정 모델 반입 산출을 로컬 GPU 오프라인(vLLM 생각 끔·탐욕·배치 고정·엔진 판 잠금·망 없는 이름공간)으로 돌리는 감싸개, 모델 선언·판 고정·출력 학습 허용 검사(`model.instruct_declared`·`model.revision_pinned`·`model.output_use_allowed`), 레코드마다 생성 모델 기록(D2-0068 ①), 「같은 기록의 다른 렌더」 원칙(id·meta 그대로 — 하류 mix 의 차단·보존·노출 검사가 그대로 성립). 다른 점은 **입력 타입(일반 지시)·프롬프트(원 사용자 턴 그대로 — 재작성 지시 없음)·채택(정답 대조 없음)** 셋뿐이라 명령 하나로 갈린다. 혼합의 「한 혼합 = 응답 모델 하나」 검사(mix §31.5 ⑦)도 같은 도구의 같은 칸(모델 content_id)을 읽으면 된다 |
| 새 도구 | 엔진 감싸개·모델 검사·오류 문구의 세 번째 사본이 생기고 도구 수가 는다. 얻는 것은 respgen 진행 중 단계와의 분리뿐인데, 그것은 구현 시점 규칙(21.10)으로 지킨다 |
| trainset `general` 의 선택 | trainset 은 CPU·모델 호출 0 인 결정적 변환 도구다(trainset.md §21.11). GPU 생성이 들어가면 같은 산출 타입이 결정적·비결정적 두 꼴로 갈린다 |
| mix 가 혼합할 때 | mix 는 GPU·모델이 없고, 혼합 뒤에 응답을 바꾸면 mix 가 보증한 차단·겹침 검사(13 어절 겹침 포함 — mix §35)를 거치지 않은 글로 학습하게 된다 |

- 입력을 trainset `general` 산출로 둔 까닭: 원천 거름·질문당 하나·045 참조문 system·안전 표지·경계 검사(보존·차단·근접)가 이미 끝난 기록이다. 자기 생성은 응답만 바꾸므로 그 판정을 다시 하지 않는다.
- **017 뉴스 독해는 이 명령의 대상이 아니다**: S_C 의 017 기록은 이미 `rewrite` 산출(정답·근거를 주고 같은 모델이 다시 쓴 「근거 + 답 줄」)이고, 그 모델은 S_C 에서 출발 모델과 같다(배포 출발을 짝과 다르게 고르면 S_C 는 그 모델의 재작성 산출로 혼합 — mix §31.5 ⑦). 정답이 있는 독해를 정답 없이 자유 생성하면 틀린 답을 학습 표적으로 만들 수 있어, 정답 대조가 있는 `rewrite` 산출을 그대로 쓴다(혼합은 둘을 「출발 모델의 응답」으로 함께 셈 — mix §36).

### 21.3 외부 모델 출력 규칙·증류와의 관계

- **D2-0068 ③(허용 모델)**: 생성 모델 = C 갈래 출발 모델(우리가 학습할 계열의 공식 지시 판 — 4B 면 Qwen3-4B, Apache-2.0) → 허용 안. 시작 전 검사 `model.output_use_allowed`(금지 목록 `qa.llm_generated_policy.prohibited_models` 대조)를 그대로 돈다. **D2-0068 ②** 는 응답에 대해 오히려 넓어진다 — 원 응답이 허용 모델 출력이었던 기록(Magpie 답 Qwen2.5-72B 등)도 출발 모델 출력으로 바뀐다. 프롬프트(사용자 턴) 쪽의 출처 규칙은 trainset 이 이미 집행했다(`origin_excluded` — trainset.md §21.5).
- **D2-0068 ①(생성 모델 기록)**: 새 기록마다 `meta.selfgen.model{name, repo, revision, content_id}`. 원 기록의 `meta.origin`(원천 기록의 생성 방식·모델)은 **바꾸지 않는다**(meta 그대로 원칙 — 원천 기록을 가리키는 칸). 「이 응답을 누가 썼나」를 읽는 쪽은 `meta.selfgen` 이 있으면 그것을 먼저 읽는다(읽는 쪽 규칙 — mix §36 · sft §37).
- **D2-0050(증류 보류)**: 증류 = 더 큰 교사의 출력으로 학생을 학습. 이 명령은 **학생 자신**(C 의 출발 모델)의 탐욕 출력으로 그 모델을 다시 학습하는 것이라 증류가 아니다(SDFT·자기 증류 꼴 — 출발 분포 보존, 분석 §4.2 N2 ㉡). 더 큰 모델이나 짝 밖 모델을 받는 길은 두지 않는다(21.7 `model.is_c_start`).
- **D2-0584 ③ 과의 관계**: C 의 도메인 응답은 「자기 재작성」(`rewrite` — 정답·근거를 줌), 일반 응답은 「자기 생성」(`selfgen` — 원 프롬프트만). 둘 다 출발 모델 출력이라 S_C 의 응답은 경찰 몫 사람 저작·생성 기록(서술형 — 재작성 대상 밖)과 안전 몫(21.6 — Q2-239)을 빼면 모두 출발 모델의 글이다.

### 21.4 명령 · 입출력

명령 `selfgen`(판 3). 개발 명령은 공통.

| 역할 | 타입 | 필수 | 부모 | 뜻 |
|---|---|---|---|---|
| consumes `records` | `general_sft_jsonl`(하나 — trainset `general` 의 원천 하나 산출). 기존 소비 항목(`sft_jsonl`)이 is_a 하위로 받음 — 새 소비 항목을 두지 않음, 정확한 타입·계열은 시작 전 검사 `inputs.selfgen_source` 가 봄 | 예 | 부모 | 프롬프트 재료 |
| consumes `model` | `checkpoint_hf`(하나 — C 출발 모델의 `model_import` 산출, 4B 배선은 `model-ckpt.qwen3-4b-instruct@gate_passed`) | 예 | 부모 | 생성 모델 |
| consumes `verifier`·`evidence` | — | **받지 않음**(`rewrite` 전용 — tool.toml 의 두 소비 항목에 `commands = ["rewrite"]`; spine 의 명령별 필수 규칙은 구현 회차가 확인 — sft `probe` 의 `commands = ["preflight"]` 선례) | — | — |
| produces `selfgen` | **`general_selfgen_jsonl`**(새 타입 — `general_sft_jsonl` 의 하위, 21.8) | — | `records`(carries) · `model` | 입력 기록 전부의 처분: 생성 통과 = 새 응답 · 실패 = 내지 않음(장부에 사유). 원 응답 그대로 넘기는 길은 없음(혼합이 「자기 생성 아닌 일반 기록」을 S_C 에서 거부하므로 섞이면 안 됨 — mix §36) |
| produces `sg_report` | **`selfgen_report`**(새 타입 — 글 없음) | — | `selfgen` | 기록 id·사유 코드·셈·길이 분포 |

- 산출 역할 이름: `selfgen`·`sg_report` — 소비 역할(`records`·`model`·`verifier`·`evidence`)·`rewrite` 의 산출 역할(`rewritten`·`report`)과 겹치지 않게(spine 로더 · 한 도구 안 같은 역할 이름에 다른 타입 금지). 레시피 배선은 `outputs.selfgen`·`outputs.sg_report`.
- **원천 하나에 run 하나**(`inputs.single_source` 그대로).
- 산출 이름(배선 회차): `<원천 산출 머리>-general-selfgen-<모델 꼬리>`(예 `hf-oasst2-general-selfgen-qwen3-4b`) · 보고 `<…>-selfgen-report-<모델 꼬리>`.

### 21.5 생성 절차(기록마다 — 규칙 판 `sg-1`, 계약 상수)

1. **고르기**(`sg-take-1`): 입력 기록을 `sha256("sg:<seed>:<id>")` 오름차순으로 세워 앞 **K** 개만 생성한다. K = ⌈`sc_max_records` × `sc_general_ratio`⌉(S_C 총 건수 × S_C 일반 몫 — 지금 config 값으로 30,000 × 0.10 = **3,000** ㉠). 까닭: S_C 의 일반 몫 전체가 K 이므로 한 원천이 일반 몫을 혼자 채워도 모자라지 않는 가장 작은 수다(혼합은 이 부분집합에서 자기 순서로 다시 고름 — 부분집합의 부분집합, mix §31.4 ② 의 순서 열쇠와 무관하게 성립). 기록이 K 보다 적은 원천은 전부. 두 값을 바꾸면 이 run 의 열쇠도 바뀐다(정상 — 혼합 크기가 바뀐 것).
2. **프롬프트**(`sg-turns-1`): messages 에서 맨 앞 system(045 참조문 — 있으면) + **첫 user 턴**까지만 남긴다. 다턴 기록(oasst2·045)의 뒤 턴은 버리고 셈(`truncated_turns`). 까닭: 뒤 사용자 턴은 원 응답을 전제로 쓰여 자기 응답 뒤에 두면 대화가 어긋나고, 뒤 턴을 원 응답 그대로 두면 sft 가 모든 assistant 턴에 손실을 두므로(sft.md §4.3) 외부 응답이 다시 학습 표적이 된다.
3. **렌더**: 생성 모델의 채팅 틀(`declaration.chat_template = from_tokenizer`) · 생각 끔(Qwen3 는 틀 인자 `enable_thinking = false`) · `add_generation_prompt`. 이것은 sft 학습 렌더의 손실 밖 머리와 같은 글이다(sft.md §4.2 — 같은 틀·같은 생각 끔; 계약 시험이 고정 기록 하나로 대조).
4. **생성**: 탐욕 1회(온도 0) · 엔진 씨앗 = `seed` · 출력 상한 계약 상수 **`SG_MAX_NEW_V1 = 1024`** 토큰(분석 §5 [1] 의 1,024 ㉡ — 긴 풀이가 잘리지 않을 만큼, 일반 지시 응답의 p99 를 표본 실행이 보고). 렌더 프롬프트 + 상한이 모델 문맥(`max_position_embeddings`)을 넘으면 생성하지 않음.
5. **채택**(이 순서로, 처음 걸린 사유 하나 — 닫힌 목록 정본 = types.toml `selfgen_drop_reason`): `prompt_too_long`(4 의 생성 전 거름) → `think_leak`(빈 생각 표지 쌍은 지우고, 내용이 있는 생각 구간이 남으면 뺌 — 생각 끔 학습 렌더와 어긋나는 표적) → `too_long`(출력 상한에서 끝 토큰 없이 잘림 — 끝나지 않은 응답을 학습하지 않음) → `empty`(지운 뒤 공백뿐). **언어·길이·내용으로는 거르지 않는다**(영어 프롬프트에 영어로 답하는 것이 출발 모델의 분포 — 분포를 그대로 옮기는 것이 목적, 분포는 measure 로 보고).
6. **새 기록**: `messages = [system?, 첫 user, 새 assistant]` · `meta` 는 원 기록 그대로 + `meta.selfgen = {model{name, repo, revision, content_id}, rule_ref: "sg-1", turns_ref: "sg-turns-1", take_ref: "sg-take-1", gen{temperature: 0, seed, max_new: 1024}, original_sha256(원 첫 assistant 글), truncated_turns(버린 턴 수 — 한 턴 기록은 0), engine{name, version, batch}}` · `meta.task.evidence_span` 이 있으면 null(원 응답 좌표). `meta.qa`(한 턴 기록의 원 질문·답)는 그대로 — 혼합의 차단 재료 bm-1 은 질문만 대조하고(mix §26.2), 다턴 기록은 `qa` 가 null 이라 사용자 발화마다 대조(남은 첫 user 턴).

### 21.6 대상 원천 · 안전 몫

- **대상 = trainset `general` 의 일반 지시 원천 다섯**(oasst2 · dolly · aya · Magpie-Ko · 045 — trainset.md §21.3, `family = general`). smoltalk2 는 지시학습 run 이 없고(같은 표) 017 은 21.2 끝 줄.
- **안전 원천 둘(SQuARe·Nemotron)** — S_C 일반 몫 0.10 은 안전 0.03 을 **포함**한다(config `sft.mix.instruct_start_general_ratio` 주석 · `sft.general_safety` — 「일반 몫 안의 몫」 ㉡). 결정 문구 「일반 몫(0.10) 응답」을 글자 그대로 읽으면 안전 기록의 거절·수행 응답도 출발 모델이 쓰게 되는데, 그 응답이 요청 라벨(거절해야 할 요청인가)에 맞는지는 기계가 확인할 수 없다(사람 판정 SQuARe · 검수 관문 Nemotron 의 응답을 버리게 됨). 안전 기준이라 사람에게 묻는다 → **`docs/decisions/open.md` Q2-239**(추천: 안전 몫은 원천 응답 그대로). 결정 전 동작: 이 명령은 `family = safety` 기록을 받으면 시작 전 거부(`inputs.selfgen_source` — 「안전 몫 자기 생성은 사람 결정 Q2-239 전」), 혼합은 안전 몫을 지금처럼 trainset `general` 산출로 받음(mix §36 ① 의 `self_gen_buckets` = `[general]`).
- **S_C 일반 몫의 원천 구성**: 지금 혼합 규칙은 045 를 먼저 채운다(mix §20.1 ⑥ — D2-0522 「045 최대 사용」, 키 없음 · §34.3). S_C 의 안전 제외 일반 몫은 약 2,100 건(30,000 × 0.07 ㉠)이고 045 는 16,449 건(㉡ trainset.md §21.3)이라 **규칙 그대로면 S_C 일반 몫 전부가 045 첫 턴 자기 생성**이 된다 — 코드·수학·영어·긴 풀이 프롬프트가 0(v1 원인 ②「내용이 좁다」와 같은 꼴). 사람 값 → **Q2-240**(추천: S_C 에서는 045 먼저를 끄고, 영어 원천 셋은 하나에 일반 몫의 0.08 상한 — 045·Magpie 각 약 33% · 영어 합 약 24% · 017 약 10%). 이 명령은 어느 쪽이든 원천마다 같은 K 개를 내므로 바뀌지 않음 — 다만 원천마다 같은 수라, 혼합이 상한 없이 섞으면 결과도 원천마다 같은 수(영어 셋이 합쳐 과반)가 되는 점을 Q2-240 에 적음. 045 만 쓰면 다른 넷의 run 은 배선하지 않아도 됨(배선 회차가 결정 뒤 고름).

### 21.7 시작 전 검사(selfgen — 전수)

| 검사 | 내용 | 실패 시 |
|---|---|---|
| 공통 | `params.outdated` · `params.schema` · `inputs.manifest` · `inputs.not_sample` · `upstream.revoked` · `rights.train_allowed` · `output.dir_writable` · `output.by_key` | 공통 |
| `inputs.types` | `records` 하나 · `model` = `checkpoint_hf` 하나 · `verifier`·`evidence` 없음 | `input_invalid` |
| **`inputs.selfgen_source`**(새) | `records` 의 타입이 정확히 `general_sft_jsonl`(재작성·자기 생성 산출을 다시 받지 않음) · 모든 기록 `meta.task.family = general`(21.6 — Q2-239 전) | `input_invalid` |
| `inputs.single_source` | 그대로 | `input_invalid` |
| `params.values_present` | `generator` 가 null 아님 · `sc_max_records`·`sc_general_ratio` 가 수(`pending`·null 이면 거부) | `param_value_missing` |
| **`model.is_c_start`**(새 — `model.is_pair` 의 좁힌 꼴) | 받은 모델의 등록부 이름 = `generator` 이고, `generator` = `deploy_start`(null 이 아니면) 또는 `pair`(`deploy_start` 가 null 이면 — 주 모델의 짝) | `rewriter_not_pair`(같은 이름 — 문구 「생성 모델 <이름> 이 C 갈래 출발 모델 <deploy_start 또는 짝> 이 아닙니다 …」, 새 오류 이름을 두지 않음) |
| `model.instruct_declared` · `model.revision_pinned` · `model.output_use_allowed` | `rewrite` 와 같은 함수 | 같은 오류 |
| `env.gpu` · `env.engine_pins` · `env.engine_offline` · `env.disk_free` | `rewrite` 와 같은 함수 | 같은 오류 |

### 21.8 타입(types.toml 제안 — 구현 회차 R-sg 가 test-engineer 와 한 커밋; record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

```toml
[types.general_selfgen_jsonl]
status = "v1-draft"   # 생산자 respgen selfgen 판 3(docs/tools/respgen.md §21)
is_a = "general_sft_jsonl"   # 받는 쪽 = mix human(spine FL-04 하위 허용 · mix is_a 사본 한 줄 — mix.md §36)
provenance_class = "derived"
summary = "일반 지시 기록의 첫 사용자 턴에 C 갈래 출발 모델이 생각 끔·탐욕으로 한 번 쓴 응답 — 같은 id·같은 meta + meta.selfgen"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "<general_sft_jsonl 의 record> + meta.selfgen{model{name, repo, revision, content_id}, rule_ref, turns_ref, take_ref, gen{temperature, seed, max_new}, original_sha256, truncated_turns, engine{name, version, batch}}"
checks = [<상속 — general_sft_jsonl 의 checks 전부>,
          "selfgen.ledger_balanced",   # 입력 기록 수 = 고르지 않음 + 생성 통과 + Σ 빠짐(사유별)
          "selfgen.ids_preserved",     # 산출 id ⊆ 입력 id · 중복 없음
          "selfgen.meta_unchanged",    # meta 가 selfgen·task.evidence_span 밖으로 입력과 같음
          "selfgen.prompt_head",       # messages = 입력의 (system?) + 첫 user + assistant 하나 · 그 user 글이 입력과 바이트 같음
          "selfgen.generator_single"]  # 모든 기록의 meta.selfgen.model.content_id 가 같고 = 부모 model content_id
requires = <general_sft_jsonl 에서 상속 — 뜻 그대로(차단·보존·계보; meta 가 그대로라 하류 검사가 그대로 성립, 새 요구 없음)>

[types.selfgen_report]
status = "v1-draft"
provenance_class = "derived"
files = ["report.json", "dropped.jsonl.zst"]
# report.json = {source, counts{in, taken, generated, dropped{<사유>: n}}, truncated_turns{records, turns}, len_tokens{p50, p90, p99, max}, hit_max_share, engine{…}} · dropped 줄 = {id, reason}(글 없음)
checks = ["report.shape", "report.ledger_matches_records"]

[enums]
selfgen_drop_reason = ["prompt_too_long", "think_leak", "too_long", "empty"]   # 처음 걸린 하나(이 순서 — respgen.md §21.5 ⑤). rewrite_drop_reason 과 따로(진행 중 rewrite 산출의 닫힌 목록을 건드리지 않음)
```

- `respgen_report`·`rewrite_drop_reason` 을 다시 쓰지 않는 까닭: 그 꼴은 과제별 통과율·분포 격차·인용 미확인 칸이 있는 재작성 보고이고, 닫힌 목록을 늘리면 「값을 늘리면 생산자 contract_version 을 올림」 규칙대로 진행 중인 `rewrite` 산출의 판 문제가 생긴다.

### 21.9 파라미터 · measures · 오류

**파라미터**(`[parameters]` 는 생성물 — 구현 회차가 pydantic 으로; 명령 맞춤 `params.command_fit` 로 `rewrite` 전용 파라미터(`verifier`·`evidence`·`rewriter`·`rewriter_entry`·`form`·`keep`)는 selfgen 이 받으면 `param_invalid`):

| 이름 | 꼴 | 출처(config — 배선) | 정체 |
|---|---|---|---|
| `records` · `model` | 입력 참조 | spine | 안 |
| `generator` · `generator_entry` | 등록부 이름 · 항목 | `base_model.deploy_start` 가 null 이 아니면 그 이름·항목, null 이면 짝 표의 칸(`base_model.instruct_pairs.<주 모델 기반 이름>` — `rewrite` 의 `rewriter` 와 같은 키) · 항목 `base_model.models.<이름>` | 안 |
| `deploy_start` · `pair` | 이름 \| null · 이름 | `base_model.deploy_start` · `base_model.instruct_pairs.<주 모델 기반 이름>` — `model.is_c_start` 의 재료 | 안 |
| `prohibited_models` | 목록 | `qa.llm_generated_policy.prohibited_models` | 안 |
| `sc_max_records` · `sc_general_ratio` | 정수 · 실수 | `sft.instruct_start.max_records` · `sft.mix.instruct_start_general_ratio`(값의 집은 그대로 — 사본을 두지 않음. 둘째 키는 mix 소유 접두 안이라 다른 도구가 읽어도 되는지 — mix 의 읽지 않는 키 거부 장치는 mix 자신의 읽기만 보므로 걸리지 않음 ㉡ mix.md §19.3 — 배선 회차가 정적 시험으로 확인) | 안 |
| `engine` · `batch` · `seed` | `rewrite` 와 같음 | `sft.respgen.batch` · 씨앗 = **`sft.instruct_start.seed`**(C 갈래 씨앗 — 있는 잎, sft.md §35 ② (나)) | 안 |
| `limit` | 표본 | spine | 표본 판 |

**measures**(새 이름 — 접두 `respgen.selfgen`): `respgen.selfgen.counts{in, taken, generated, dropped{prompt_too_long, think_leak, too_long, empty}}` · `respgen.selfgen.len_tokens{p50, p90, p99, max}`(새 응답) · `respgen.selfgen.len_tokens_original{p50, p90, p99, max}`(같은 기록의 원 첫 응답 — 같은 토크나이저, 응답 길이가 얼마나 바뀌었나) · `respgen.selfgen.hit_max_share`(상한에 닿은 몫 — `too_long` 과 같은 수의 몫) · `respgen.selfgen.truncated_turns{records, turns}` · `respgen.selfgen.forms{code_fence, latin_major, multi_sentence}`(mix §36 ③ 의 `gp-1` 셈 규칙과 같은 함수의 사본 — 원 응답 대 새 응답 둘) · 공통 `respgen.engine`·`respgen.sample`·`respgen.wall_seconds`·`respgen.peak_rss_mb`(〔§24.8 ① — `respgen.test_knobs` 는 문안에서 뺌: rewrite 에도 없고 가짜 엔진 고장 손잡이는 엔진 판 문자열에 들어가 산출이 언제나 갈림〕). 문턱·판정 없음(보고).

**오류**: 새 이름 없음 — `input_invalid`(「입력 <이름> 이 trainset general 의 일반 지시 산출이 아닙니다 — selfgen 은 일반 지시 원천의 general_sft_jsonl 만 받습니다」 / 「안전 기록 <n> 건 — 안전 몫 자기 생성은 사람 결정(Q2-239) 전입니다. 레시피에서 이 원천의 selfgen 단계를 뺍니다」) · `rewriter_not_pair`(문구 21.7) · `param_value_missing`(「config sft.mix.instruct_start_general_ratio 가 정해지지 않아 생성 수 K 를 셀 수 없습니다」) · 나머지는 `rewrite` 와 같은 이름·문구.

### 21.10 재현성 · 판 · 호환 · 구현 시점

- **재현성**: §7 그대로(탐욕 · 씨앗 · 엔진 판 잠금 · 배치 고정 · 장 하나당 엔진 하나 · 배치 불변 모드를 켜면 켬 — 4B 표본 실행에서 `batch_invariant: true` ㉠ 재작성 산출 measure) — 같은 GPU 종류·엔진 판·`batch` 에서 바이트 같음. 정체 = `records`·`model` content_id · 규칙 판(`sg-1`·`sg-turns-1`·`sg-take-1`·`SG_MAX_NEW_V1`) · 엔진 판 · `batch` · `seed` · K 의 재료 둘.
- **판**: `contract_version` 2 → **3**, `commands` += `selfgen`. `[compat] compatible_from = 2, commands = ["rewrite"]` — `rewrite` 의 산출 규칙은 바뀌지 않음. **증거**(구현 회차가 커밋 전에): 가짜 엔진 골든으로 판 2 코드와 판 3 코드의 `rewrite` 산출(기록·보고) content_id 가 같음 + `pmodel status --json` 단계별 전후 대조에서 respgen 단계 낡음 0. 증거가 없으면 `[compat]` 을 켜지 않는다(끝난 재작성을 다시 돌림 — GPU 수 시간).
- **구현 시점(진행 중 단계 보호)**: 도구 소스가 바뀌면 실행 열쇠의 소스 지문과 `contract_version` 이 바뀐다. **respgen `rewrite` run 이 하나라도 실행 중이면 이 판을 올리지 않는다**(실행 중 열쇠가 바뀌면 끝난 산출이 다른 열쇠로 적혀 낡음 판정이 꼬임). R-sg 는 작업 트리에서 지어 시험을 끝내 두고, 재작성 전체 실행이 끝난 뒤(승인 전후 무관 — 실행 중만 아니면) 커밋한다.
- 표본 먼저(원칙 10): 원천마다 `pmodel run respgen_selfgen_<원천> --limit 200` → 사람 보고(길이 분포·상한 닿음·빠짐·원 응답 대 새 응답 꼴 셈) → 전체.

### 21.11 규모 · GPU 시간 어림

- 생성 수 ㉠: 원천마다 K = 3,000(기록이 그보다 적은 원천은 전부 — 다섯 모두 3,000 이상 ㉡ trainset.md §21.3: oasst2 5,545 · dolly 15,011 · aya 4,552 · Magpie 112,471 · 045 16,449). Q2-240 (가) 면 다섯 = **15,000**, (나)(045 먼저 그대로)면 045 하나 = **3,000**.
- 시간 어림(가정을 밝힘): 4B `rewrite` 표본 실행(이 서버 A100 한 장 · vLLM 0.28.0 · 배치 256 · 배치 불변 모드) ㉠ 1,000 기록당 127~712 초(새 응답 토큰 p50 37~154 — 짧은 MRC 가 짧고, 문맥이 긴 115 가 김; 모델 올리기·분포 격차 표본 포함). 자기 생성 응답은 그보다 길다고 보고(일반 지시 — 상한 1,024, 평균 300~500 토큰 가정) 1,000 기록당 **약 12~25 분** → 15,000 기록 **약 3~6 GPU-시간**(두 장에 원천을 나누면 벽시계 약 1.5~3 시간) · 3,000 기록이면 **약 0.6~1.3 GPU-시간**. 표본(200 × 원천)은 원천마다 약 5 분. **정본은 표본 measure**(`respgen.wall_seconds` · `respgen.selfgen.len_tokens`) — 이 어림으로 일정을 박지 않는다.
- 디스크: 기록 15,000 × 수 KB — 무시할 크기.

### 21.12 구현 회차 · 영향받는 도구

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **R-sg** | tool-builder respgen · test-engineer | `selfgen` 명령(21.4~21.9) · types `general_selfgen_jsonl`·`selfgen_report`·`selfgen_drop_reason` · `verifier`·`evidence` 소비에 `commands = ["rewrite"]` · 상수 `sg-1`·`sg-turns-1`·`sg-take-1`·`SG_MAX_NEW_V1` · 가짜 엔진 골든 · 시험: 다턴 기록이 첫 user 까지 잘림 · 045 system 유지 · 생각 구간 남은 출력 → `think_leak` · 상한 닿음 → `too_long` · 안전 기록 → `input_invalid` · 짝 아닌·deploy_start 아닌 모델 → `rewriter_not_pair` · 재작성 산출을 records 로 → `input_invalid` · 렌더 머리 = sft 학습 렌더 머리(고정 기록 하나 — 사본 대조) · K 고르기(작은 K ⊂ 큰 K) · `[compat]` 증거(21.10) | trainset **G1**(`general_sft_jsonl` 타입·산출) · respgen `rewrite` 실행 중 아님 | 약 1 실작업일 |
| 배선 | contract-designer → 조율자 | `docs/design/qwen3-4b-current-server.md` §12 의 SG-w | R-sg · mix MX-sg · G-w | — |

- **영향받는 도구**: respgen(R-sg) · mix(MX-sg — mix.md §36: 받기·S_C 규칙·B 거부·measure) · sft(S6 — sft.md §37: C 의 응답 모델 = init 대조) · trainset(코드 없음 — trainset.md §21.10 의 「respgen 없음」 줄만 고침) · types.toml(R-sg 커밋).

### 21.13 선행 연구 · v1

- 선행 연구(원칙 11 — 관행만, 숫자는 옮기지 않음): 자기 증류 미세조정(SDFT — 학습 자료의 응답을 모델 자신이 다시 써 분포 격차를 줄여 망각을 줄임) · RL's Razor(출발 분포에서 먼 표적일수록 잊음) — 분석 §4.2 N2 ㉡ · 2026-11-20 분석 §7. 이 명령은 SDFT 와 달리 원 응답을 보여 주지 않고 프롬프트만 준다(정답이 없는 일반 지시라 원 응답을 「고쳐 쓸」 기준이 없고, 목적이 분포 보존이라).
- v1(D2-0054 — 분석 §2.2 ㉡): v1 의 일반 몫은 번역·GPT 풍 외부 응답(첫 걸음 응답 손실 1.587)이었고 자기 생성 단계가 없었다 — 가져올 모듈 없음. 버린 것: 「약관 문제로 뺀 원천을 대체 없이 둠」(같은 분석 — 이 명령은 원천을 빼지 않고 응답만 바꿈).

## 22. 판 3 문안 보강 — 명령 `selfrw`: 혼합 표본의 출발 모델 자기 재작성 · `selfgen` 생성 수 자리(N3 응답 분포 축, 계약 문안 2026-12-03 · contract-designer — 구현 회차 R-srw 대기, 실행은 사람 결정 D2-0927 Q1·Q2 뒤)

> 근거: 계획 `docs/plan/2026-12-02_redesign-it-start.md` §7 N3(장부 D2-0927 제안 — 결정 대기) · 조사 `docs/research/2026-12-02_replay-mix-design.md` 안 B·물음 [3]·[5](열린 결정 Q2-246) · D2-0584 ③(C 는 자기 재작성) · D2-0662 ①(자기 생성 — 생각 끔·온도 0·씨앗) · D2-0068 ①②③ · D2-0050 · D2-0048 · D2-0049. 이 절이 §21 과 겹치면 이 절이 이김(§21 은 생성 수 K 규칙만 바뀜 — 22.8). 명령 `rewrite` 의 규칙은 바꾸지 않음. 사람이 정할 값은 열린 결정 **Q2-247**. 수치 ㉠ = 이 회차가 셈(승인 혼합 `mix/sft-mix-qwen3-4b/5cf85edb76c2` 를 `python3 -I` 로 읽기만) · ㉡ = 원문에서 읽음 · 어림 = 가정을 밝힌 계산.

### 22.1 한 줄 요약

승인된 지시학습 혼합(`mixed_training_jsonl`)의 **기록을 하나도 빼거나 더하지 않고**, 각 기록의 마지막 assistant 글을 지시학습 출발 모델(Gemma-4-12B-it 반입본 — 짝 표 `base_model.instruct_pairs.gemma-4-12b`)이 **원 응답을 참고로 자기 말로 다시 쓴 글**로 바꾼 산출을 낸다. 사용자 턴은 바이트 그대로다(대조군과 질문이 같아야 「누가 쓴 응답인가」 한 변수만 다름). 답 줄이 있는 기록은 답 줄 일치로, 답 줄 없는 자유 글은 수치·조문 보존으로 검증하고, 실패하면 정한 처분(원 응답 유지 또는 기록 뺌 — 사람 값)을 따른다.

### 22.2 왜 `rewrite` 를 그대로 못 쓰나(㉠)

| 막힘 | 사실 |
|---|---|
| 같은 표본을 못 고름 | `rewrite` 는 trainset 원천 하나의 **전체** 또는 표본(`rw:<seed>:<id>` 순 — sft 의 몫 표집 `sft-pick-1` 과 다른 순서)을 받는다. 표본 산출은 전체 실행의 입력이 못 된다(`input_is_sample`). 지시 출발 5% 파일럿이 쓴 9,528 기록(혼합 190,542 의 `sha256("0:pick:<id>")` 앞 ⌈0.05 × N⌉ ㉠ — sft 측정 `sft.records.picked` 9,528 과 같음)을 다시 만들 길이 없다 |
| 짧게 쓰기 상수 | 프롬프트 `rw-1` 「1~3문장의 짧은 근거」 · 출력 상한 `RW_MAX_NEW_V1 = 384` · 근거 문장 상한 3 — N3 의 「풀이 과정 포함·공식 모델 출력 길이에 가깝게」와 반대(공식 모델 출력 중앙값 328 토큰은 계획 문서 §7.1 표 ㉢ — 그 measure 를 직접 확인) |
| 대상 밖이 그대로 남음 | 표본 9,528 의 구성 ㉠: 재작성 적용(답 줄 있음) **6,319**(66.3%) · 대상 밖 꼴 사람 응답(서술·요약 — 답 줄 없음) **2,330** · sftgen 생성(Qwen3.5-122B — 답 줄 없음) **826** · 기출꼴 규칙판(답 줄 있음) **53**. `rewrite` 를 Gemma 로 돌려도 아래 셋 3,209 건(33.7%)은 남의 분포로 남는다 |

그래서 **혼합 표본을 입력으로 받는 새 명령**을 둔다. 표본 고르기는 mix 의 새 명령 `sft-pick`(mix.md §42.2)이 하고, 이 명령은 받은 기록 전부를 다시 쓴다(표본 규칙의 사본을 두지 않음 — 전체 17만으로 넓힐 때(D2-0927 Q2 「통과하면 전체」)는 같은 명령에 전체 혼합을 줌).

### 22.3 명령 · 입출력

명령 `selfrw`. 개발 명령은 공통.

| 역할 | 타입 | 필수 | 부모 | 뜻 |
|---|---|---|---|---|
| consumes **`mixed`**(새 소비 항목 · `commands = ["selfrw"]`) | `mixed_training_jsonl`(하나 — mix `sft-pick` 산출, 또는 전체 혼합) | 예 | 부모(carries) | 다시 쓸 기록. 역할 이름 `mixed` — 기존 `records`(sft_jsonl)와 같은 이름에 다른 타입을 둘 수 없음(spine 로더), spine 은 역할 이름을 파라미터 이름으로 넣음 |
| consumes `model` | `checkpoint_hf` | 예 | 부모 | 재작성 모델 = 지시학습 출발 모델(`model.is_pair` 그대로 — 짝 표의 주 모델 칸) |
| consumes `verifier` | `verifier` | 예 | 제어 | 답 줄 기록의 정답 대조(`rewrite` 와 같은 검증기 묶음·같은 대상 표 `RW_SCOPE_V1`) |
| consumes `evidence` | `clean_text_jsonl`(여럿) | 아니오 | 제어 | 지문 없는 조문 과제의 조 글(`rewrite` §6 ② 와 같은 찾기) |
| produces **`selfrw`** | **`selfrw_jsonl`**(새 타입 — 22.6) | — | `mixed`(carries) · `model` | 입력 기록 전부(처분 `drop` 이면 실패 기록 뺌) |
| produces **`srw_report`** | **`selfrw_report`**(새 타입 — 글 없음) | — | `selfrw` | 기록 id·처분·사유 코드·셈·길이 분포 |

- `records` 소비 항목에 `commands = ["rewrite", "selfgen"]` 을 적어 `selfrw` 에서는 받지 않게 한다(§21.4 의 `verifier`·`evidence` 에 `commands` 를 다는 것과 같은 짜임 — 이 절에서 `verifier`·`evidence` 는 `["rewrite", "selfrw"]`).
- 산출 역할 이름 `selfrw`·`srw_report` 는 소비 역할·`rewrite`(`rewritten`·`report`)·`selfgen`(`selfgen`·`sg_report`)의 역할과 겹치지 않음.
- `inputs.single_source` 는 `selfrw` 에서 돌지 않음(혼합은 원천 여럿).

### 22.4 절차(기록마다 — 규칙 판 `srw-1`, 계약 상수)

1. **가르기**(`srw-split-1`): 마지막 assistant 글의 마지막 빈 아닌 줄이 `answer-line-1` 로 답을 뽑히면 **답 줄 기록**, 아니면 **자유 글 기록**. messages 가 `[user, assistant]` 가 아니면(시스템 턴·다턴) 생성하지 않고 사유 `multi_turn`(지금 표본 0 건 ㉠).
2. **프롬프트**(`srw-prompt-1` — 문안은 **사람 값**, Q2-247 [1]; 아래는 초안) 〔**판 4 에서 `srw-prompt-2` 로 대체 — §24.2**(조율자 결정 D2-0937: 숨은 근거 인용 금지 문구)〕:
   - 답 줄 기록: 「아래 문제를 처음 푸는 사람에게 설명하듯, 정답에 이르는 풀이 과정을 근거를 들어 단계별로 쓰고 마지막 줄에 「답: <정답>」을 그대로 적으세요. 참고 풀이와 근거에 있는 사실·조문·수치는 바꾸지 말고, 근거에 없는 조문·판례를 새로 들지 마세요. 참고 풀이를 그대로 옮기지 말고 당신의 말로 쓰세요.」 + `[문제]` 사용자 턴 그대로 + `[정답]` 지금 답 줄의 답 + `[참고 풀이]` 지금 응답에서 답 줄을 뺀 글 + `[근거]`(`rewrite` §6 ② 의 우선순위 그대로).
   - 자유 글 기록: 「아래 질문에 대한 참고 답을 당신의 말로 다시 쓰세요. 참고 답에 있는 사실·수치·날짜·조문은 하나도 바꾸거나 빼지 말고, 참고 답에 없는 사실을 더하지 마세요. 설명의 순서와 표현은 읽는 사람이 이해하기 쉽게 자유롭게 정하세요.」 + `[질문]` 사용자 턴 그대로 + `[참고 답]` 지금 응답.
3. **렌더**: 재작성 모델의 채팅 틀(`declaration.chat_template = from_tokenizer`) · 생각 끔(등록부 선언의 끄는 법) · `add_generation_prompt`. **토큰 id 로 만들어 엔진에 줌**(글로 주면 엔진이 시작 표지를 한 번 더 붙일 수 있음 — Gemma 지시 판은 틀 머리에 시작 표지가 있음, 장부 D2-0716 ②·ckpt.md §14.8). 생성 머리(틀이 assistant 턴 앞에 붙이는 글 — Gemma-4 는 생각 끔에서도 빈 생각 칸이 있을 수 있음)는 sft 학습 렌더의 손실 밖 머리·평가 `render-7` 의 머리와 바이트 같아야 한다(계약 시험이 고정 기록 하나로 세 사본 대조 — §21.5 ③ 과 같은 시험을 이 명령에도).
4. **생성**: 탐욕 1회(온도 0 — D2-0662 ① 과 같은 조건) · 엔진 씨앗 = `seed` · 출력 상한 `max_new`(**사람 값**, Q2-247 [2] — 추천 1,024: 자기 생성 상한(D2-0665)과 같고, 공식 모델 출력 중앙값 328 토큰의 세 배 넘는 여유). 렌더 프롬프트 + 상한 > 모델 문맥이면 생성하지 않음(`prompt_too_long` — `rw-ctx-1` 과 같은 셈).
   - **장 여럿**: 파라미터 `num_engines`(config `compute.gpus` — 기계 값) 만큼 엔진을 장 하나에 하나씩 띄우고, 입력을 id 순 고정 크기 덩이(계약 상수 `SRW_CHUNK_V1 = 256` 기록)로 잘라 덩이 번호 순으로 엔진에 돌려 맡긴다. 덩이 안 배치 구성은 엔진 수와 무관(§7 「샤드 안 배치 구성은 같음」을 덩이로 구현)하므로 `num_engines` 는 출력 글을 바꾸지 않는다 — **`cache_ignore` 에 넣음**(장 수가 다른 날 다시 돌려도 같은 열쇠; 근거 = 22.11 의 엔진 수 1 대 3 골든). 실제 엔진 수 = min(`num_engines`, 보이는 장 수) — 표본 실행은 한 장으로 돎. 실제 수는 measure `respgen.engine.num_engines`. 다 쓴 덩이는 부분 산출에 남아 같은 명령이 이어 받음(§21 과 같은 규칙).
5. **채택**(이 순서로, 처음 걸린 사유 하나 — 닫힌 목록 정본 = types.toml `selfrw_drop_reason`, 22.6):
   `multi_turn`(1) → `prompt_too_long`(4) → `think_leak`(내용 있는 생각 구간이 남음 — 빈 생각 표지 쌍은 지우고 셈만) → `too_long`(상한에서 끝 토큰 없이 잘림) → `empty` →
   - 답 줄 기록: `no_answer_line`(`answer-line-1` 로 못 뽑음) → `answer_mismatch`(그 기록 과제가 대상 표 `RW_SCOPE_V1` 에 있으면 그 검증기로, 없으면(기출꼴 규칙판 등) 정규화한 답 글 같음 — 정규화 = NFC·앞뒤 공백·보기 글자 괄호 제거) → 통과하면 마지막 줄을 **지금 답 줄 바이트 그대로**로 바꿔 적음(대조군과 답 줄 꼴이 같게).
   - 자유 글 기록: `facts_lost`(규칙 `srw-facts-1`: 참고 답의 수치 조각(정규식 `\d[\d,.]*` — 쉼표·점 지우고 비교)과 조문 표기(`제\s*\d+\s*조(의\s*\d+)?` — 공백 지우고 비교)의 **보존 몫** < `facts_keep_min`(**사람 값**, Q2-247 [3] — 추천 1.0 = 하나도 빠지지 않음). 보존 몫의 분모가 0 이면 통과).
   - 둘 다: `lang`(답 줄 밖 글의 한글 글자 몫 < `RW_MIN_HANGUL_V1` 0.5 — `rewrite` 와 같은 상수 사본, 참고 응답 자체가 그 몫 미만이면 이 검사 건너뜀) → `seq_over`(새 기록을 출발 모델 틀로 학습 렌더한 토큰 수 > `seq_len` — sft 가 길이 초과로 뺄 기록을 미리 막음; sft 의 길이 초과 몫 상한 0.5% ㉡ sft data.py `TOO_LONG_MAX_V1`).
   - 〔**판 4 — §24.3**〕 `facts_lost`(자유 글) · `answer_mismatch`(답 줄) 다음, `lang` 앞에 **`cites_hidden_context`**(규칙 `srw-cite-1` — 학습자에게 보이지 않는 근거·참고 글을 가리키는 표현이 새 응답에 남음).
   - 새 조문 인용(참고 응답·사용자 턴·근거 어디에도 없는 `제N조`)은 **보고만**(`rewrite` 의 `citation_unverified_rate` 와 같은 셈 — 채택에 쓰지 않음).
6. **실패 처분** `on_fail`(**사람 값**, Q2-247 [4]): `keep_original`(추천 — 기록은 지금 응답 그대로 두고 `meta.selfrw = {applied: false, reason}` · 기록 집합이 대조군과 같아 비교 변수가 하나로 남음) | `drop`(기록을 냄 장부에만 — `rewrite` 의 `answer_match_only` 와 같은 처분, 대신 기록 집합이 달라짐).
7. **새 기록**: `messages = [user(바이트 그대로), 새 assistant]` · `meta` 는 입력 그대로(`meta.mix` 포함) + `meta.selfrw = {applied, model{name, repo, revision, content_id}, rule_ref: "srw-1", prompt_ref: "srw-prompt-1", facts_ref: "srw-facts-1", kind: answer_line|free, gen{temperature: 0, seed, max_new}, original_sha256, reason(적용 안 됐을 때), engine{name, version, batch}}` · `meta.task.evidence_span` 이 있으면 null(원 응답 좌표). `meta.rewrite`(Qwen 재작성 기록)는 그대로 둠 — 「이 응답을 누가 썼나」는 `meta.selfrw.applied` 를 먼저 읽음(읽는 쪽 규칙 — mix §42).

### 22.5 시작 전 검사(selfrw — 전수)

| 검사 | 내용 | 실패 시 |
|---|---|---|
| 공통 | `params.outdated` · `params.schema` · `params.values_present`(`max_new`·`facts_keep_min`·`on_fail`·`seq_len` 이 null·`pending` 아님) · `inputs.manifest` · `inputs.not_sample` · `upstream.revoked` · `rights.train_allowed` · `output.dir_writable` · `output.by_key` | 공통 |
| `inputs.types` | `mixed` 하나(생산자 mix) · `model` 하나 · `verifier` 하나 · `records` 없음 | `input_invalid` |
| **`inputs.mixed_not_selfrw`**(새) | `mixed` 의 기록에 `meta.selfrw` 가 없음(자기 재작성을 두 번 겹치지 않음) | `input_invalid` |
| `model.is_pair` · `model.instruct_declared` · `model.revision_pinned` · `model.output_use_allowed` | `rewrite` 와 같은 함수(재작성 모델 = 주 모델의 짝 = 지시 출발 모델) | 같은 오류 |
| `verifier.covers_scope` · `evidence.covers` | 답 줄 기록 가운데 대상 표 과제만 · 지문 없는 조문 과제만 | 같은 오류 |
| `env.gpu` · `env.engine_pins` · `env.engine_offline` · `env.disk_free` | `rewrite` 와 같은 함수(보이는 장이 하나 이상 · 장당 메모리) | 같은 오류 |

### 22.6 타입(types.toml 제안 — 구현 회차 R-srw 가 test-engineer 와 한 커밋; record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

```toml
[types.selfrw_jsonl]
status = "v1-draft"   # 생산자 respgen selfrw 판 3(docs/tools/respgen.md §22) — 받는 쪽 mix sft-overlay(mix.md §42.3)만
provenance_class = "derived"
summary = "지시학습 혼합 기록의 마지막 응답을 지시 출발 모델이 원 응답을 참고로 다시 쓴 기록 — 같은 id·같은 사용자 턴·같은 meta + meta.selfrw"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "<mixed_training_jsonl 의 기록> + meta.selfrw{applied, model{name, repo, revision, content_id}, rule_ref, prompt_ref, facts_ref, kind, gen{temperature, seed, max_new}, original_sha256, reason?, engine{name, version, batch}}"
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc", "messages.roles", "messages.no_think",
          "selfrw.ledger_balanced",    # 입력 기록 수 = 적용 + 원 응답 유지(사유별) + 뺌(사유별 — on_fail = drop 일 때만)
          "selfrw.ids_preserved",      # 산출 id ⊆ 입력 id · keep_original 이면 = 입력 id
          "selfrw.user_turn_unchanged",# 사용자 턴 바이트 같음
          "selfrw.meta_unchanged",     # meta 가 selfrw·task.evidence_span 밖으로 입력과 같음(meta.mix 포함)
          "selfrw.answer_line_kept",   # 적용된 답 줄 기록의 마지막 줄 = 입력 답 줄 바이트
          "selfrw.generator_single",   # 적용 기록의 meta.selfrw.model.content_id 가 모두 같고 = 부모 model content_id
          "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit", "record.lineage",
          "respgen.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]
requires = []   # 받는 쪽(mix sft-overlay)은 위 checks 의 selfrw.* 다섯과 split.*·record.lineage 를 요구 — mix.md §42.3 ②

[types.selfrw_report]
status = "v1-draft"
provenance_class = "derived"
files = ["report.json", "outcomes.jsonl.zst"]
# report.json = {counts{in, applied, kept_original{<사유>: n}, dropped{<사유>: n}, by_kind{answer_line|free: 같은 꼴}, by_source{<원천>: 같은 꼴}},
#   len_tokens{new{p50, p90, p99, max}, original{p50, p90, p99, max}}, hit_max_share, facts{checked, kept_share_p10}, citation_new_rate, engine{…}}
# outcomes 줄 = {id, kind, applied, reason?}(글 없음)
checks = ["report.shape", "report.ledger_matches_records"]

[types.selfrw_report.enums]   # 〔§24.8 ② 확정 — 타입별 enums 표(spine enum() 은 이름으로 찾음). 최상위 [enums] 문안은 버림〕
selfrw_drop_reason = ["multi_turn", "prompt_too_long", "think_leak", "too_long", "empty", "no_answer_line", "answer_mismatch", "facts_lost", "cites_hidden_context", "lang", "seq_over"]   # 처음 걸린 하나(이 순서 — respgen.md §22.4 ⑤ · cites_hidden_context = 판 4 §24.3). rewrite_drop_reason·selfgen_drop_reason 과 따로
```

- 분할 검사(`split.*`·`record.lineage`)를 이 산출에서 다시 하는 까닭: 기록 집합과 사용자 턴은 같지만 **응답 글이 바뀌므로** 생산자 쪽에서 한 번 더 세워 둠(받는 쪽 mix 가 13 어절 겹침을 새 응답으로 다시 셈 — mix.md §42.3 ③). 보존 목록·차단 목록은 부모 혼합의 것을 그대로 쓰므로 새 입력이 없음(혼합 manifest 의 부모를 거슬러 읽음 — mix §31.5 ⑤ 와 같은 규칙).

### 22.7 파라미터 · measures · 오류

**파라미터**(`[parameters]` 는 생성물 — 명령 맞춤 `params.command_fit`: `selfrw` 는 `rewrite` 전용(`records`·`form`·`keep`)·`selfgen` 전용(`take`)을 받으면 `param_invalid`):

| 이름 | 꼴 | 출처(config — 배선) | 정체 |
|---|---|---|---|
| `mixed` · `model` · `verifier` · `evidence` | 입력 참조 | spine | 안 |
| `rewriter` · `rewriter_entry` · `prohibited_models` | `rewrite` 와 같음 | `base_model.instruct_pairs.gemma-4-12b` · `base_model.models.gemma-4-12b-it` · `qa.llm_generated_policy.prohibited_models` | 안 |
| `max_new` | 정수 | `sft.selfrw.max_new`(제안 키 — 사람 값 Q2-247 [2]) | 안 |
| `facts_keep_min` | 0~1 | `sft.selfrw.facts_keep_min`(제안 — Q2-247 [3]) | 안 |
| `on_fail` | `keep_original` \| `drop` | `sft.selfrw.on_fail`(제안 — Q2-247 [4]) | 안 |
| `seq_len` | 정수 | `sft.training.seq_len`(있는 잎 — 사본 두지 않음) | 안 |
| `num_engines` | 정수 ≥ 1 | `compute.gpus`(있는 잎) | **밖**(cache_ignore — 22.4 ④) |
| `batch` · `seed` | `rewrite` 와 같음 | `sft.respgen.batch` · `sft.respgen.seed` | 안 |
| `limit` | 표본 | spine | 표본 판 |

**measures**(접두 `respgen.selfrw`): `respgen.selfrw.counts{in, applied, kept_original{<사유>}, dropped{<사유>}, by_kind, by_source}` · `respgen.selfrw.len_tokens{new, original}`(새·원 응답 — 같은 토크나이저) · `respgen.selfrw.hit_max_share` · `respgen.selfrw.facts{checked, kept_share{p10, p50}}` · `respgen.selfrw.citation_new_rate`(보고만) · 공통 `respgen.engine`(+`num_engines`)·`respgen.think_leak`·`respgen.sample`·`respgen.extrapolated_full`·`respgen.wall_seconds`·`respgen.peak_rss_mb`. 문턱·판정 없음 — 적용 몫이 낮으면(사람 보고에서 판단) 프롬프트 판을 고쳐 다시 시범.

**오류**: 새 이름 없음 — `input_invalid`(「입력 <이름> 은 이미 자기 재작성된 혼합입니다」 / 「selfrw 는 지시학습 혼합(mixed_training_jsonl) 하나를 받습니다」) · `param_value_missing`(「config sft.selfrw.<키> 가 정해지지 않았습니다 — 사람 결정 Q2-247」) · 나머지 `rewrite` 와 같은 이름·문구.

### 22.8 `selfgen` 생성 수 K 자리 바꿈(§21.5 ① 을 대체)

- §21.5 ① 의 K = ⌈`sc_max_records` × `sc_general_ratio`⌉(C 갈래 S_C 전용 식)을 **파라미터 `take`(정수 ≥ 1 — 원천 run 마다 config 에서)** 로 바꾼다. 까닭: N3 파일럿은 S_C 가 아니라 5% 표본 위에 얹는 되새김(약 1,059 건 — mix.md §42.3 ④)이라 식의 재료가 다르고, 원천마다 필요한 수가 사람이 정한 원천 비중으로 갈림. 식을 도구에 두면 갈래마다 식이 늘어난다 — 수는 config 한 곳(배선이 고름), 도구는 「앞 K 개」만.
- 파라미터 `sc_max_records`·`sc_general_ratio` 는 두지 않음(§21.9 표의 그 줄 대체). S_C 배선(SG-w)은 그때 `take` 를 config 의 S_C 값으로 줌.
- 고르기 규칙 `sg-take-1`(`sha256("sg:<seed>:<id>")` 순 앞 K)은 그대로. 혼합(mix `sft-overlay`)이 원천마다 정확한 수를 다시 고르므로 K 는 빠짐(사유별 제외)을 덮을 여유를 둔 값(N3 배선값 — config 주석 제안 `sft.selfrw.replay_take`).
- 표본 실행 `--limit` 은 그대로(K 와 따로 — 고른 K 안에서 앞 N).

### 22.9 재현성 · 판 · 호환 · 구현 시점

- **재현성**: §7 그대로 + 22.4 ④ 덩이 규칙. 정체 = `mixed`·`model` content_id · 검증기 sha · `evidence` 목록 · 규칙 판(`srw-1`·`srw-split-1`·`srw-prompt-1`·`srw-facts-1`·`SRW_CHUNK_V1`·`RW_SCOPE_V1`) · 엔진 판 · `batch` · `seed` · 사람 값 넷 · `seq_len`(`num_engines` 는 밖 — 22.4 ④).
- **판**: R-sg(§21)와 한 회차로 묶으면 `contract_version` 2 → **3**, `commands` += `selfgen`·`selfrw`. 따로 하면 먼저 끝나는 쪽이 3, 다음이 4(장부 먼저).
- **★ 호환 증거가 없으면 커밋하지 않는다**: respgen 에는 지금 `[compat]` 가 없다(tool.toml ㉠). 소스가 바뀌면 끝난 재작성 run 아홉(`respgen_*` qwen3-4b — 승인 산출이 지시학습 혼합 `sft-mix-qwen3-4b` 의 입력)이 모두 「도구 바뀜」 낡음이 된다(산출 content_id 는 그대로라 하류 열쇠는 안 바뀌지만, 끝남 확인 조건 「낡음 0」이 깨짐 — 메모리 「단계 완료 승인」). 그래서 `[compat] compatible_from = 2, commands = ["rewrite"]` + **가짜 엔진 골든**(판 2 코드 대 판 3 코드의 `rewrite` 산출 기록·보고 content_id 같음) + `pmodel status --json` 단계별 전후 대조 낡음 0 을 커밋 조건으로 둔다(§21.10 과 같은 조건 — 사슬·학습 run 실행 중이 아니어도 respgen run 이 돌고 있으면 커밋 금지).
- **표본 먼저**(원칙 10): `pmodel run respgen_selfrw_gemma --limit 200`(덩이 규칙상 한 장으로 충분 · 〔N3-w〕 단계 이름은 레시피 그대로, 판 4(§24) 뒤) → 사람 보고(적용 몫·사유별·답 줄 기록 대 자유 글·길이 분포 새/원·잘림 몫·보존 몫 분포·표본 20 건 원·새 응답 나란히 — logs) → 전체.

### 22.10 규모 · GPU 시간 어림

- 기록 ㉠: 9,528(답 줄 6,372 · 자유 글 3,156 — 자유 글 가운데 수치가 있는 기록 2,784 · 조문 표기가 있는 기록 2,538).
- 처리량 ㉠(같은 서버 A100 한 장 · vLLM Transformers 백엔드 · 배치 불변 모드): Gemma-4-12B-it 생성 채점 `a0-gen-watch-kmmlu-redux.gemma-4-12b-it` 2,574 문항 3,769 초(배치 64) = 문항당 약 1.46 초. 재작성은 프롬프트가 길고(참고 풀이·근거) 배치가 256 이라 문항당 **0.5~1.5 초 어림** → 9,528 기록 **약 1.3~4 GPU-시간** → 8 엔진 벽시계 **약 15~35 분** + 엔진 띄우기 약 3.5 분(지시 반입본 기동 210 초 ㉡ 장부 D2-0925). 정본은 표본 measure(`respgen.wall_seconds`·`respgen.extrapolated_full`).
- 전체 17만으로 넓히면(D2-0927 Q2 「통과하면 전체」) 같은 어림으로 약 24~70 GPU-시간 → 8 엔진 약 3~9 시간(계획의 「약 1일」 안).

### 22.11 구현 회차 · 영향받는 도구

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **R-srw**(R-sg 와 묶음 권장) | tool-builder respgen · test-engineer | `selfrw` 명령(22.3~22.7) · `selfgen` 의 `take`(22.8) · 덩이 여러 엔진(두 명령 공용) · types 셋·enum · 가짜 엔진 골든 · 시험: 사용자 턴 바이트 같음 · 답 줄 바이트 유지 · 답 틀림 → keep_original 이면 원 응답 그대로·drop 이면 뺌 · 수치 하나 빠짐 → `facts_lost` · 새 조문은 보고만 · 렌더 머리 = sft 학습 머리 = eval render-7 머리(Gemma 고정 기록 — 시작 표지 한 번) · 엔진 수 1 대 3 산출 바이트 같음(가짜 엔진) · 자기 재작성 산출을 다시 넣음 → `input_invalid` · `[compat]` rewrite 골든 | 사람 결정 D2-0927 Q1·Q2 · Q2-247 · respgen run 실행 중 아님 | 약 1.5 실작업일(R-sg 포함) |
| 배선 | contract-designer → 조율자 | 레시피 주석 초안(`recipe.yaml` 「N3 응답 분포 축」 덩이)을 실단계로 · config 제안 키 실키(cf1 새 키 선언과 한 커밋) | R-srw · mix MX-ov | 반나절 |

- **영향받는 도구**: respgen(R-srw) · mix(MX-ov — mix.md §42) · types.toml(R-srw·MX-ov 커밋) · sft·eval(코드 없음 — sft 는 몫 1.0(기본값)으로 새 혼합을 받음, eval 은 그대로) · 레시피 시험(test-engineer — 새 단계 배선 시험).

### 22.12 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 새 measure 는 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | mix `sft-overlay` 가 `swap` 으로 받는 `selfrw_jsonl` 에 요구하는 `selfrw.ids_preserved`·`selfrw.user_turn_unchanged`·`selfrw.meta_unchanged`·`selfrw.answer_line_kept`·`selfrw.generator_single`·`split.*`·`record.lineage` ⊆ 22.6 checks · `selfrw` 가 받는 `mixed_training_jsonl` 에는 새 요구 없음(생산자 mix 의 사후 검사 그대로) |
| ③ 단계 그래프 | mix `sft`(혼합) → mix `sft-pick`(표본 — `mixed_training_jsonl`) → respgen `selfrw`(`selfrw_jsonl`) → mix `sft-overlay` ← respgen `selfgen` ×5(`general_selfgen_jsonl`) ← trainset `general` · `sft-overlay`(`mixed_training_jsonl`) → sft `train` → eval `evaluate` ×5 |

### 22.13 선행 연구 · v1

- 선행 연구(원칙 11 — 관행만): SDFT(arXiv 2402.13669 — 과제 응답을 출발 모델이 참고 답을 길잡이로 자기 말로 다시 씀, 수학은 최종 답이 다르면 원 응답 유지 → 이 명령의 `keep_original` 처분과 같은 꼴) · S3FT(arXiv 2502.08130 — 모델이 스스로 맞힌 응답은 그대로, 틀린 것만 다시 씀; 이 계약은 첫 파일럿으로 SDFT 꼴만 두고 S3FT 꼴은 Q2-247 [1] 의 대안으로 적음) · 조사 `docs/research/2026-12-02_replay-mix-design.md` §1.2.
- v1(D2-0054): v1 지시학습(`dsm/pipeline/stages/s11_finetune/run.py` — §16.5 에서 직접 읽은 기록)에는 응답을 출발 모델이 다시 쓰는 단계가 없었다 — 가져올 모듈 없음.


## 23. 구현 회차 R-srw · R-sg — 구현 절(2026-12-03 · tool-builder · 사람 결정 D2-0933 — Q2-246·Q2-247 추천값대로 준비)

> 이 절은 구현자가 쓴다. §21·§22 계약 문안을 그대로 구현했고, 문안이 정하지 않은 자리는 23.3 의 「설계 범위 안의 결정」으로, 문안과 다르게 읽힐 수 있는 자리는 23.5 계약 질문으로 둔다. 수치 ㉠ = 이 회차가 잼.

### 23.1 만든 것

| 파일 | 내용 |
|---|---|
| `params.py` | `SelfrwParams`·`SelfgenParams`(명령별 모델 — extra 금지) · `RespgenAllParams`(세 명령 합집합 — tool.toml `[parameters]` 생성용) · `MODELS`·`COMMAND_FIELDS`(params.command_fit) · `CACHE_IGNORE_SELF`. `RespgenParams`(rewrite)는 칸·순서·기본값 그대로 |
| `selfrules.py` | 순수 규칙 — `srw-split-1`·`srw-prompt-1`(계약 §22.4 ② 문구 그대로)·채택(§22.4 ⑤ 순서)·`srw-facts-1`·생각 구간 지우기(글 안 `<think>` + 엔진이 떼어 낸 생각 칸) · `sg-take-1`·`sg-turns-1`·selfgen 채택·꼴 셈 `gp-1` |
| `selfrun.py` | 두 명령의 실행 — 입력 읽기 · 덩이(`SRW_CHUNK_V1 = 256` 기록, id 순) 단위 생성 → 부분 산출 `_partial/<key>/<명령>/chunk_{k:06d}.jsonl.zst` · 엔진 일꾼(장마다 하나, 덩이 번호 순) · 채택(id 순 한 줄) · 산출 둘 commit |
| `selfchecks.py` | 시작 전 검사(§22.5·§21.7) · 종료 검사 넷(types `selfrw_jsonl`·`selfrw_report`·`general_selfgen_jsonl`·`selfgen_report`의 checks ∪ requires 전부) |
| `engines/vllm.py` | 판 3 길만 더함(rewrite 의 요청·init 글은 그대로): `ids_mode`(출력 상한 = max_new · BOS 접두 · 채팅 틀 턴 끝 멈춤 `turn_end_stop` — eval vllmgen 사본 · 생각 칸 특수 토큰 짝 분리 `channel_ids`) · op `render_ids`·`chat_lens`·`generate_ids` · `cuda_device`(장 지정) |
| `engines/fake.py` | 판 3 가짜 생성(결정적 — 프롬프트 꼴로 갈림) · 고장 손잡이 열둘 · 출력 상한 적용 |
| `run.py`·`__init__.py` | rewrite 의 계약 판 고정 `REWRITE_CONTRACT_VERSION = 2`(`frozen_contract` — trainset frozen.py 와 같은 장치) |
| `typechecks.py` | rewrite 종료 검사의 measure 이름을 판 2 의 열셋(`REWRITE_MEASURES`)으로 고정 · 역할 갈래에 판 3 넷 |
| `checks.py` | 모델 선언 검사를 `decl_findings` 로 떼어 셋이 같이 씀(rewrite 문구 그대로) · 명령 갈래 |
| `tool.toml` | 판 2 → 3 · commands += selfrw·selfgen · 소비 `mixed` 더함·`records`/`verifier`/`evidence` 에 commands · 산출 넷 · `[compat] compatible_from = 2, commands = ["rewrite"]` · cache_ignore += num_engines · measures 열하나 더함 · 오류 문구 넷 넓힘 |
| `types.toml` | 새 타입 넷 + 닫힌 목록 둘(§21.8·§22.6 문안 — record 문자열은 쓰지 않음) — 23.6 |
| 시험 | `test_selfrw.py`(10) · `test_selfgen.py`(6) · `test_srw_compat.py`(2 — 골든 + 음성 대조) · `compat_golden.py`(재현 스크립트) · `self_fx.py`(합성 fixture) |

### 23.2 [compat] rewrite 증거(커밋 조건 §21.10 · §22.9)

- **바이트 골든** ㉠: 판 2 소스(git archive f5eef9f 의 `tools/respgen/src`)와 판 3 소스로 같은 fixture 를 가짜 엔진으로 세 꼴(전체·고장 손잡이 / 표본 `--limit 6` / 샤드 둘) 돌려 rewrite 산출 기록·보고 content_id 여섯이 모두 같음(`tests/test_srw_compat.py` GOLDEN). content_id = 내용 파일 + resolved_config 본문(계약 판·params·cache_ignore 포함)이라 이것이 같으면 출력 규칙이 같다.
- **음성 대조**: 사본 소스에서 `REWRITE_CONTRACT_VERSION = 3` 으로 바꾸면 골든이 깨짐(같은 시험 파일).
- rewrite 가 판 2 를 지키는 자리: 본문·manifest 의 계약 판(2) · `RespgenParams` 칸 그대로 · 본문 `params_hash_excludes` = `["log_level"]` 그대로(tool.toml cache_ignore 에는 num_engines 가 더해졌으나 rewrite 본문은 판 2 상수) · measures.json 은 content_id 밖(판 3 이름이 null 로 더해질 뿐 — 판 2 로 끝난 산출의 단독 재검사도 판 2 의 열셋만 요구) · 엔진 요청(init·generate 글) 그대로.
- **status 전후 대조**: 23.7.

### 23.3 설계 범위 안의 결정(장부 기록 요청)

1. **파라미터 = 명령별 모델 + 합집합**(trainset 선례). `RespgenParams` 는 rewrite 모델 그대로 두어(이름·칸) 레시피 배선 시험(`test_recipe_rw_mix_wiring`)·옛 파라미터 거부 시험이 그대로 성립.
2. **rewrite 계약 판 고정**: 실행 틀 `_frame`(공유 사본 — 고치지 않음)이 모듈 이름으로 읽는 계약 판을 rewrite 동안만 2 로(`run.frozen_contract`).
3. **[정답] 칸 = 지금 답 줄의 답 글**(answer-line-1 로 뽑은 글 — 「답: 」 머리 없이). 계약 「지금 답 줄의 답」을 글자대로.
4. **[참고 풀이] 가 빌 때**(지금 응답이 답 줄 하나뿐 — 기출꼴 규칙판 등): 상수 `SRW_REFERENCE_NONE` 「참고 풀이 없음 — 문제와 근거의 사실로만 쓰세요.」(rw-1 의 `EVIDENCE_NONE` 과 같은 짜임).
5. **새 답 줄 = 새 글의 마지막 빈 아닌 줄**(srw-split-1 과 같은 줄 규칙). 답 줄 뒤에 글이 있으면 `no_answer_line`(답 줄이 마지막이 아니면 「마지막 줄을 지금 답 줄 바이트로 바꿈」을 할 수 없음 — 뒤 글을 조용히 버리지 않음).
6. **대상 표 과제의 검증기 자기 대조**: 기대 값 = 지금 답 줄의 답, 인수 = 표의 인수(객관식 보기 글 인수 없음 — 문자만 대조). 그 검증기가 **지금 응답 자체와도 맞지 않으면**(답 줄 꼴이 검증기 꼴과 다름) 정규화 대조로 내리고 `logs/answer_check.json` 의 `verifier_fallback` 으로 셈(실측 20건 ㉠: verifier 14 · fallback 0).
7. **원 응답 유지 기록의 meta.selfrw = `{applied: false, reason}` 둘만**(계약 문안 글자대로). 다턴 기록은 kind 를 정할 수 없어 outcomes 의 kind = null · by_kind 밖(in = Σby_kind.in + multi_turn).
8. **Gemma 턴 끝 멈춤**: 반입 체크포인트에 generation_config.json 이 없어 Gemma-4 는 `<turn|>` 에서 멈추지 않음(eval.md §40) → eval `turn_end_stop` 사본으로 판 3 길에서만 멈춤 토큰을 더함. measure `respgen.engine.turn_end_stop` 에 기록(실측 ㉠ `<turn|>` id 106 added).
9. **생각 칸 판정**: Gemma-4 생각 칸은 특수 토큰 짝(`<|channel>…<channel|>` — tokenizer_config 의 soc_token·eoc_token)이라 글에서 지워져 보이지 않음 → 작업 프로세스가 출력 토큰에서 그 짝 구간을 떼어 내 글 목록으로 돌려줌. 내용(「thought」 이름표·공백 뺀 글)이 있으면 think_leak, 빈 짝은 지우고 셈만(§21.5 ⑤ · §22.4 ⑤). Qwen 계열(`<think>` 글 표지)은 글에서 같은 규칙.
10. **토큰 id 렌더**: 렌더 글을 특수 토큰 추가 없이 인코딩 + checkpoint.json `bos.prefix_ids` 접두(이미 머리에 있으면 붙이지 않음) — eval render-7 `ids` 와 같은 규칙(시작 표지 한 번). 학습 렌더 길이(`seq_over`)는 [user, 새 assistant] 를 생성 머리 없이 같은 규칙으로 렌더한 토큰 수.
11. **덩이 규칙은 두 명령 공용**(§22.11 「덩이 여러 엔진(두 명령 공용)」) — selfgen 도 `SRW_CHUNK_V1`.
12. **보고(report.json)의 engine 칸에서 num_engines 를 뺌**: 엔진 수는 실행 열쇠 밖이라 내용(content_id)에 넣으면 엔진 수 1 대 3 에서 보고 content_id 가 갈림(첫 구현에서 시험이 잡음) → measure `respgen.engine.num_engines` 에만.
13. **selfgen 고르기·표본**: K = 파라미터 `take`(§22.8) · 표본 `--limit` = 고른 K 안의 sha 순 앞 N · `counts.taken` = 실제로 다룬 기록 수(표본이면 N). `len_tokens_original` 은 생성 통과 기록의 원 첫 응답(새 응답과 같은 기록 집합).
14. **표본 외삽의 고정 몫** = 입력 읽기 + 첫 엔진 기동까지(엔진 기동은 기록 수와 무관 — 실측 ㉠ 지시 반입본 기동 약 45 초 + 가중치 8 초).
15. **표본 실행은 고른 기록만 메모리에**(전체 혼합 19만 기록을 다 올리지 않음 — 첫 실측에서 본 프로세스 최대 상주 6.9 GB ㉠ 를 보고 고침). 전체 실행은 입력 전부를 올림(9,528 기록이면 수백 MB 어림, 19만 기록이면 수 GB — 23.8 위험).

### 23.4 GPU 실측(2026-12-03 ㉠ — 장 하나 A100 80GB · vLLM 0.28.0 · 지시 반입본 42dc1e07 · 그림자 출력 루트 · `--limit 20`, 입력 = 승인 혼합 `sft-mix-qwen3-4b` 5cf85edb76c2)

- 기록 20 = 답 줄 14(법령 조문 번호 4 · 형사 조문 문답 4 · 독해 스팬 6) · 자유 글 6(형사 조문 문답 서술 4 · sftgen 2) — 기출꼴 기록은 표본에 없었음.
- **적용 20 / 20**(원 응답 유지 0) · 생각 구간 0 · 상한 닿음 0 · 답 줄 대조 = 검증기 14(내림 0) · 자유 글 사실 보존 잰 4 건 모두 1.0 · 새 조문 인용 몫 0.
- 꼴: 답 줄 기록 14 건 모두 「풀이(번호 단계 3~6) + 마지막 줄 지금 답 줄 바이트」 · 자유 글은 원 꼴 그대로(한 줄 서술은 한 줄, 여러 문단은 문단).
- 길이(토큰): 새 응답 p50 226 · p90 317 · 최대 327 / 원 응답 p50 55 · p90 89 · 최대 179.
- 시간: 실행 164 초 = 입력 읽기·시작 전 검사 약 30 초 + 엔진 기동 약 55 초 + 생성·셈.
- 표본이 작아(20) 통과율 100% 를 품질 판단으로 쓰지 않는다 — 계약의 표본 200 보고(§22.9)가 정본.
- **data-engineer 점검(같은 날 — 입력을 따로 다시 읽음)**: 수지·사용자 턴·meta·답 줄 바이트 불변 20/20 통과 · 검증기 민감도(끝 줄을 틀린 보기로 바꾸면 14/14 거부) · 조문 인용은 근거 조 글과 일치 · 지어낸 수치·조문 없음. 짚은 것 — 23.5 ⑤~⑦ 과 23.8.
- 엔진 기동 고정 몫을 반영하기 전 외삽은 1,272,698 초(근거 없는 값 — 고정 몫이 입력 읽기 30 초뿐)였음 → 23.3 ⑭ 로 고침(기동 뒤 생성 약 23 초 / 20 건 ㉡ data-engineer 로그 셈 — 기록당 약 1.15 초면 전체 19만 약 61 GPU-시간, 9,528 은 약 3 GPU-시간 어림).

### 23.5 계약 질문(contract-designer — 고르지 않음)

- ① §21.9 measure `respgen.test_knobs`(공통)는 지금 rewrite 에도 없음 → 이 회차는 두지 않음(가짜 엔진 고장 손잡이는 엔진 판 문자열에 이미 들어감). (a) 문안에서 뺌 (b) 세 명령에 같이 더함(판 올림).
- ② §22.6 `[enums]` 최상위 표 → 타입 사전 관례대로 `[types.selfrw_report.enums]`·`[types.selfgen_report.enums]` 에 둠(spine `enum()` 은 이름으로 찾음). 문안 갱신 요청.
- ③ 답 줄 뒤 글(23.3 ⑤)·빈 참고 풀이(④)·검증기 자기 대조 실패 시 내림(⑥)은 문안이 정하지 않음 — 지금 구현을 문안에 적을지.
- ④ §22.6 의 selfrw_report record 문안 `facts{checked, kept_share_p10}` 와 measure `respgen.selfrw.facts{checked, kept_share{p10, p50}}` 는 꼴이 다름 — 구현은 문안 그대로 둘 다 따름.

- ⑤ **(data-engineer 결함 1 — 추천: 프롬프트 판 올림)** 지문 없는 조문 과제(근거 = 정제 문서 조 글, 혼합 전체의 답 줄 기록 가운데 53,811 건 ≈ 28% ㉡)의 새 풀이가 「제공된 근거 자료를 살펴보면 …」처럼 **학습자에게 보이지 않는 근거**를 인용(표본 8/8). 지시문은 사람 결정(Q2-247 [1] — §22.4 ② 문구)이라 도구가 바꾸지 않음. 선택지: (a) lookup 기록의 지시문에 「근거는 문제를 푸는 사람에게 보이지 않으니 「근거 자료」를 언급하지 말고 조문 내용은 아는 지식으로 쓰세요」를 더함(판 srw-prompt-2) (b) 새 응답에 「근거 (자료|내용)·제시된 자료」 표현이 있고 사용자 턴에 지문이 없으면 원 응답 유지(새 사유 — 닫힌 목록 판 올림) (c) lookup 기록은 재작성 대상에서 뺌. 추천 (a)+(b) — 표본 200 전에.
- ⑥ **(결함 2)** `srw-facts-1` 은 참고 답에 수치·조문이 없으면 잴 것이 없어 통과(혼합 자유 글의 약 12% ㉡ — 경찰 교재·매뉴얼·판례 몫이 큼). 「등」 빠짐·양태 변화는 못 잡음. 이 회차는 건너뛴 수를 `logs/facts.json` 의 `no_keys` 로 드러냄(measure 꼴은 그대로). 대체 검사를 둘지는 계약 몫.
- ⑦ **(결함 3)** 본문이 「삭제」인 조가 근거로 들어가 풀이가 어색해짐(표본 1 · 조 단위 0.3% 안팎 ㉡) — rewrite 의 조 글 찾기와 같은 함수라 rewrite 에도 같은 꼴. 선택지: 근거를 none 으로 내림 / 재작성 대상에서 뺌.

### 23.6 types.toml(이 회차가 문안 그대로 먼저 넣음 — test-engineer 확인 요청)

§21.8·§22.6 문안의 타입 넷(`selfrw_jsonl`·`selfrw_report`·`general_selfgen_jsonl`(is_a general_sft_jsonl)·`selfgen_report`)과 닫힌 목록 둘(`selfrw_drop_reason`·`selfgen_drop_reason`)을 넣음. record 문자열은 쓰지 않음(문안 머리). tool.toml 새 산출 타입이 사전에 없으면 레시피 전체가 recipe_invalid 라 구현 가지에 함께 둠 — 닫힌 목록 사본 대조 시험(`test_contract_drop_reason_enum` 꼴)은 test-engineer 몫.

### 23.7 status 전후 대조

그림자 출력 루트(산출 폴더는 진짜 루트로의 링크, `_runs`·`_index`·`_registry` 는 사본)에서 `pmodel status --stage <respgen 단계> --json` 을 판 2 트리(git archive f5eef9f)와 판 3 트리로 각각 ㉠: 재작성 단계 아홉 모두 판 2 = 「끝남」, 판 3 = 「끝남(호환 — 계약 판 2 산출물, 지금 판 3 와 같은 출력 규칙)」 — **낡음 0**. (전체 `status --json` 은 30 분 안에 끝나지 않아 단계별로 잼.) respgen 산출 content_id 가 그대로라 하류(mix `sft-mix-qwen3-4b`)의 열쇠는 바뀌지 않음.

### 23.8 남은 위험

- 전체 혼합(19만)을 selfrw 에 넣으면 입력 전부를 메모리에 올림(수 GB 어림) — 9,528 파일럿은 문제 없음.
- 엔진 여럿은 가짜 엔진으로만 시험(1 대 3 산출 같음). 실엔진 여러 장은 배선 뒤 첫 전체 실행에서 확인.
- `selfgen` 실엔진 실측은 이 회차에 하지 않음(GPU 실측 한 번 지시 — selfrw 만).

### 23.9 v1 에서 가져온 것 · 버린 것

v1 에 응답을 출발 모델이 다시 쓰거나 자기 생성하는 단계가 없음(§21.13 · §22.13 — 직접 읽은 기록 §16.5) — 가져올 모듈 없음. 가져온 사고 교훈: 중간 산출을 덩이 단위로 디스크에(16.6 GPU-h) · 일부러 죽였다 재개(시험 `test_kill_and_resume`).


## 24. 판 4 문안 — 자기 재작성 지시문 `srw-prompt-2` · 숨은 근거 인용 거름 `srw-cite-1` · 구현 질문 처리(계약 문안 2026-12-03 · contract-designer 배선 회차 N3-w — 구현 회차 R-srw2 대기)

> 근거: 구현 보고 §23.4·§23.5 ⑤(data-engineer 결함 1 — 지문 없는 조문 과제의 새 풀이가 학습자에게 보이지 않는 근거를 「제공된 근거 자료를 살펴보면」처럼 인용, 표본 8/8 ㉡) · **조율자 결정 D2-0937**(지시문 판 올림 + 잔존 시 원 응답 유지 — 표본 200 전에) · Q2-247 [1](지시문은 사람 값 — 이 절은 결정된 문구를 더하는 판 올림이지 새 문안 고르기가 아님) · D2-0048 · D2-0049. 이 절이 §22 와 겹치면 이 절이 이김. 명령 `rewrite`·`selfgen` 의 규칙은 바꾸지 않음.

### 24.1 무엇이 바뀌나

| 자리 | 판 3(§22) | 판 4(이 절) |
|---|---|---|
| 지시문 | `srw-prompt-1` | **`srw-prompt-2`**(24.2) — 학습자에게 보이지 않는 글(근거·참고 풀이·참고 답)을 언급·인용하지 말라는 문구 |
| 채택 규칙 | `srw-1` | **`srw-2`** = `srw-1` + `srw-cite-1`(24.3) — 남으면 사유 **`cites_hidden_context`** 로 처분 `on_fail`(지금 값 `keep_original` — 원 응답 유지) |
| 닫힌 목록 `selfrw_drop_reason` | 열 | 열하나 — `facts_lost` 다음에 `cites_hidden_context`. types.toml 목록·생산자 상수 `SRW_DROP_REASONS`·시험 `test_srw_sg_contract.py::test_closed_reasons`(목록을 글자대로 고정)를 **R-srw2 가 한 커밋으로** 바꿈(지금 types.toml 은 판 3 목록 + 판 4 예고 주석) |
| measure | — | `respgen.selfrw.hidden_cite` 새 이름 · `respgen.selfrw.facts` 에 `no_keys` · `respgen.selfrw.answer_check` 새 이름(24.4) |
| `contract_version` | 3 | **4** |

### 24.2 지시문 `srw-prompt-2`(문구 — 계약 상수)

조율자 결정 문구 「제공된 근거 자료·지문을 언급하거나 인용 출처처럼 쓰지 말고, 답을 설명하는 데 필요한 조문 내용은 자기 지식처럼 서술」을 그대로 넣는다. **넣는 자리는 근거가 학습자에게 보이지 않는 기록**이다(설계 범위 안의 해석 — 24.7 ①):

- **답 줄 기록, 근거 종류 ≠ `turn`**(근거가 `span`(원 응답 발췌) · `lookup`(정제 문서 조 글 — 지문 없는 조문 과제) · `none`): `srw-prompt-1` 머리 끝에 다음 두 문장을 더함 —
  「[근거]와 [참고 풀이]는 문제를 푸는 사람에게 보이지 않습니다. 제공된 근거 자료·지문을 언급하거나 인용 출처처럼 쓰지 말고, 답을 설명하는 데 필요한 조문 내용은 자기 지식처럼 서술하세요.」
- **답 줄 기록, 근거 종류 = `turn`**(지문이 사용자 턴 안 — 독해 과제): 지문은 학습자에게 보이므로 「지문에 따르면」은 정당하다. 머리 끝에 한 문장만 —
  「[참고 풀이]는 문제를 푸는 사람에게 보이지 않으니 참고 풀이를 언급하거나 인용 출처처럼 쓰지 마세요.」
- **자유 글 기록**: 머리 끝에 —
  「[참고 답]은 질문한 사람에게 보이지 않습니다. 참고 답이나 제공된 자료를 언급하거나 인용 출처처럼 쓰지 말고, 필요한 내용은 자기 지식처럼 서술하세요.」
- 틀(`[문제]`·`[정답]`·`[참고 풀이]`·`[근거]` / `[질문]`·`[참고 답]`)·빈 참고 풀이 고정 문구(24.8 ③)·렌더·생성 조건은 판 3 그대로.

### 24.3 잔존 검출 `srw-cite-1`(채택 — 계약 상수)

- **대상**: 생성 통과 후보의 새 응답(답 줄 기록은 마지막 답 줄을 뺀 글). 정규화 = NFC · 공백 지움(비교만 — 글은 바꾸지 않음).
- **표현 묶음 `SRW_HIDDEN_CITE_V1`**(정규식 — 처음 판):
  - **꼴 L**(프롬프트 칸 이름 — 언제나 숨은 글): `참고\s*(풀이|답|자료)` · `(제공|제시)된\s*(근거|자료|참고|내용)` · `주어진\s*(근거|자료|참고)` · `근거\s*(자료|내용)` · `(위|아래|앞)\s*의?\s*(근거|자료|참고)`
  - **꼴 P**(지문 가리킴 — 근거 종류 ≠ `turn` 인 답 줄 기록과 자유 글 기록에서만): `(제공|제시)된\s*(지문|글|조문)` · `주어진\s*(지문|글|조문)` · `(위|아래|앞)\s*의?\s*(지문|조문)`
- **걸림**: 새 응답에서 맞은 조각(정규화) 하나라도 **사용자 턴(정규화)에 없으면** 사유 `cites_hidden_context`(사용자 턴이 스스로 「아래 자료를 보고」라고 하면 그 말은 정당 — 사용자 턴에 같은 조각이 있으면 걸지 않음).
- **채택 순서**(처음 걸린 하나 — §22.4 ⑤ 를 대체): `multi_turn` → `prompt_too_long` → `think_leak` → `too_long` → `empty` → (답 줄) `no_answer_line` → `answer_mismatch` | (자유 글) `facts_lost` → **`cites_hidden_context`** → `lang` → `seq_over`.
- **처분**: `on_fail` 그대로(지금 `keep_original` — 원 응답 유지 · `meta.selfrw = {applied: false, reason: "cites_hidden_context"}`). 오탐은 원 응답 유지 쪽으로 기울므로(대조군과 같은 응답) 비교를 흐리지 않는 방향이다 — 크기는 표본 200 보고의 `respgen.selfrw.hidden_cite` 로 봄.
- 표현 묶음은 계약 상수(D2-0049 — 세부 구현값). 표본 200 보고에서 놓친 꼴이 보이면 `SRW_HIDDEN_CITE_V2` 로 판 올림(채택 규칙 판 `srw-3`).

### 24.4 measures · 보고(판 4 — 새 이름·칸)

- **`respgen.selfrw.hidden_cite`**(새): `{checked = 검사한 후보 수, hits = cites_hidden_context 로 처분한 수, by_group{label, passage}(맞은 꼴 — 한 기록이 둘 다면 둘에 셈), by_kind{answer_line, free}, by_evidence{span, turn, lookup, none}(답 줄 기록만)}`. 보고만(문턱 없음).
- **`respgen.selfrw.facts`** 에 **`no_keys`**(참고 답에 수치·조문이 없어 `srw-facts-1` 이 잴 것이 없던 자유 글 생성 기록 수 — 판 3 의 `logs/facts.json` 셈을 measure 로 올림, 24.8 ⑥).
- **`respgen.selfrw.answer_check`**(새): `{verifier = 대상 표 검증기로 대조, fallback = 검증기 자기 대조 실패로 정규화 대조로 내림, normalized = 대상 표 밖이라 처음부터 정규화 대조}` — 답 줄 기록 수(판 3 의 `logs/answer_check.json` 을 measure 로 올림, 24.8 ③ ⓒ).
- `selfrw_report` 의 report.json `facts` 칸 꼴 = measure 와 같게 **`{checked, kept_share{p10, p50}, no_keys}`**(판 3 의 `kept_share_p10` 한 칸 꼴은 버림 — 24.8 ④). `counts.kept_original`·`dropped` 의 사유 칸은 닫힌 목록 열하나(0 건도 칸).
- `meta.selfrw` 의 `rule_ref = "srw-2"` · `prompt_ref = "srw-prompt-2"` (새 meta 칸 없음 — 검출 규칙 판은 `rule_ref` 가 품음).

### 24.5 판 · 호환 · 낡음 · 실행 시점

- `contract_version` 3 → **4**. `[compat] compatible_from = 2, commands = ["rewrite", "selfgen"]` — **`selfgen` 을 더함**: 판 4 는 selfgen 의 출력 규칙을 바꾸지 않으므로, 사슬이 판 4 커밋 전에 selfgen 다섯을 먼저 돌려도 「도구 바뀜」 낡음이 되지 않게 한다. 증거 = 가짜 엔진 골든 둘(판 3 소스 b3534aa 대 판 4 소스: rewrite 산출·보고 content_id 여섯 같음(판 3 골든 그대로) + **selfgen 산출·보고 content_id 같음**(새 골든)).
- **`selfrw` 는 `[compat]` 에 넣지 않는다**(출력 규칙이 바뀜). 진짜 출력 루트에 selfrw 산출 없음 ㉠(2026-12-03 `output/respgen` — 그림자 실측 20 건뿐) → 낡는 run 없음.
- **실행 시점**: 레시피 `respgen_selfrw_gemma` 는 판 4 커밋 뒤에만 돌림(표본 200 포함 — 조율자 결정 「표본 200 전에」). 판 3 으로 먼저 돌린 selfrw 산출은 판 4 커밋 때 낡음이 되어 다시 돌려야 함. selfgen·mix `sft-pick` 은 판과 무관하게 지금 돌 수 있음 — 단 **respgen run 이 도는 동안 판 4 커밋 금지**(소스 지문이 바뀜 — §21.10 과 같은 조건).

### 24.6 구현 회차 R-srw2(tool-builder respgen — 명세 한 단락)

`consts.py` 에 `SRW_RULE_ID = "srw-2"`·`SRW_PROMPT_ID = "srw-prompt-2"`·24.2 의 세 문장 상수(답 줄 숨은 근거용 · 답 줄 `turn` 용 · 자유 글용)·`SRW_HIDDEN_CITE_V1`(24.3 꼴 L·P 정규식)·`SRW_DROP_REASONS` 의 `facts_lost` 뒤 `cites_hidden_context` 를 두고, `selfrules.prompt_answer` 가 `evidence_kind ≠ "turn"` 이면 숨은 근거 문장을, `turn` 이면 참고 풀이 문장을 머리에 붙이며 자유 글 머리에도 한 문장을 붙인다. 채택(`selfrules` 채택 함수)은 답 줄·사실 검사 다음, `lang` 앞에 `srw-cite-1`(정규화 조각이 사용자 턴에 없을 때만 걸림 · 꼴 P 는 `turn` 이 아닌 기록만)을 넣고, measure `respgen.selfrw.hidden_cite`·`respgen.selfrw.answer_check`·`respgen.selfrw.facts.no_keys` 와 report.json `facts{checked, kept_share{p10, p50}, no_keys}` 를 맞추며 사후 검사(`report.shape`·`selfrw.ledger_balanced`)의 사유 집합을 열하나로 넓힌다. `tool.toml` 은 `contract_version = 4` · `[compat] commands = ["rewrite", "selfgen"]` · measures 두 이름 · `toolspec --write/--sync-copies`. **시험**(test-engineer 분리): ⓐ 「제공된 근거 자료를 살펴보면」이 든 가짜 출력 → `cites_hidden_context`·원 응답 바이트 그대로 ⓑ 독해 기록(`turn`)의 「지문에 따르면」은 통과 · 같은 말을 `lookup` 기록이 쓰면 걸림 ⓒ 사용자 턴에 「아래 자료」가 있으면 「아래 자료」는 통과 ⓓ 프롬프트 글에 24.2 문장이 근거 종류별로 들어감(고정 기록 셋) ⓔ types.toml `selfrw_drop_reason` 에 `cites_hidden_context` 를 `facts_lost` 다음에 넣고 `test_closed_reasons` 기대값을 같은 커밋에(열하나·순서) ⓕ `[compat]` 골든 둘(rewrite 여섯 · selfgen 둘) + 음성 대조 ⓖ status 전후 대조(재작성 아홉 · 그 시점에 끝난 selfgen run) 낡음 0. 어림 0.5 실작업일. 선행: 없음(지금 master). 커밋 조건: respgen run 실행 중 아님.

### 24.7 해석 · 남은 물음(조율자 확인)

- ① **문구 적용 범위**: 결정 문구에 「지문」이 들어 있으나, 독해 과제(근거 종류 `turn` — 지문이 사용자 턴 안)에서 「지문을 언급하지 말라」를 넣으면 학습자가 **보는** 지문을 가리키는 정상 풀이까지 막는다. 결정의 까닭(「학습자가 없는 근거를 본 척 쓰는 법을 배움」)에 맞춰 보이지 않는 근거(`span`·`lookup`·`none`)에만 그 문장을 넣고 `turn` 에는 참고 풀이 문장만 넣었다. 결정을 글자 그대로(모든 답 줄 기록) 넣기를 원하면 24.2 첫 줄의 조건만 지우면 된다(같은 판 안).
- ② 삭제된 조(본문 「삭제」)가 근거로 들어가는 꼴(§23.5 ⑦ — 조 단위 0.3% 안팎 ㉡)은 이 판에서 다루지 않음 — 표본 200 보고에서 크기를 본 뒤(rewrite 와 같은 찾기 함수라 함께 다룰지 결정).

### 24.8 구현 보고 §23.5 계약 질문 처리

| 물음 | 처리 |
|---|---|
| ① `respgen.test_knobs` | **(a) 문안에서 뺌**(§21.9 measure 줄 고침). 가짜 엔진 고장 손잡이는 엔진 판 문자열에 들어가 산출이 언제나 갈림 — 별도 measure 가 덧붙일 정보 없음. 세 명령 모두 두지 않음 |
| ② 닫힌 목록 자리 | **타입별 `[types.selfrw_report.enums]`·`[types.selfgen_report.enums]` 로 확정**(§22.6 문안 고침 — 최상위 `[enums]` 버림). 정본 = types.toml, 생산자 상수는 사본 |
| ③ 문안이 정하지 않은 셋 | 구현을 그대로 계약으로 올림: ⓐ **답 줄 뒤에 글이 있으면 `no_answer_line`**(새 답 줄 = 새 글의 마지막 빈 아닌 줄 — 뒤 글을 조용히 버리지 않음) ⓑ **참고 풀이가 비면 고정 문구** `SRW_REFERENCE_NONE`「참고 풀이 없음 — 문제와 근거의 사실로만 쓰세요.」 ⓒ **대상 표 검증기가 지금 응답 자체와도 맞지 않으면 정규화 대조로 내림**(정규화 = §22.4 ⑤ 그대로) — 내린 수는 판 4 measure `respgen.selfrw.answer_check.fallback` |
| ④ report 의 `facts` 꼴 | measure 꼴 `{checked, kept_share{p10, p50}}` 로 통일 + `no_keys`(24.4) — types.toml `selfrw_report` 주석 고침 |
| ⑤ 숨은 근거 인용 | 24.2·24.3((a)+(b) — 조율자 결정 D2-0937) · (c) 대상에서 뺌은 버림(비교 변수 「누가 썼나」를 지문 없는 조문 과제 약 28% 에서 잃음) |
| ⑥ 사실 검사 건너뜀 | **기록**: 참고 답에 수치·조문이 없으면 `srw-facts-1` 이 잴 것이 없어 통과(혼합 자유 글 약 12% ㉡ §23.5 ⑥). 판 4 는 그 수를 measure `respgen.selfrw.facts.no_keys` 로 드러냄. 대체 검사(「등」 빠짐·양태 변화)는 두지 않음 — 표본 200 보고에서 원·새 나란히로 사람이 봄(문턱 없는 보고) |
| ⑦ 삭제된 조 근거 | 24.7 ② — 이 판 밖 |

### 24.9 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 새 measure 는 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | mix `sft-overlay` 의 `swap` 요구(`selfrw.*` 다섯 · `split.*` · `record.lineage`)는 판 4 에서도 그대로 생산자 checks 안 · 사유 값이 늘어도 mix 는 생산자 `kept_original` 을 사본으로만 옮김(ovmix — 이름 대조 없음 ㉠) |
| ③ 단계 그래프 | 레시피 N3 여섯 단계(§22.12 ③ 그대로) — 배선 N3-w 로 실단계 |

## 25. 구현 회차 R-srw2 — 판 4 구현 절(2026-12-03 · tool-builder · 조율자 결정 D2-0937 · 계약 §24)

> §24 문안을 글자대로 구현했다. 문안이 정하지 않은 자리는 25.3(설계 범위 안의 결정), 문안과 실제가 어긋날 수 있는 자리는 25.5(계약 질문)에 둔다. 수치 ㉠ = 이 회차가 잼.

### 25.1 만든 것

| 파일 | 내용 |
|---|---|
| `consts.py` | `SRW_RULE_ID = "srw-2"` · `SRW_PROMPT_ID = "srw-prompt-2"` · 세 문장 상수 `SRW_PROMPT_ANSWER_HIDDEN`(답 줄·근거 ≠ turn)·`SRW_PROMPT_ANSWER_TURN`(답 줄·turn)·`SRW_PROMPT_FREE_HIDDEN`(자유 글) — §24.2 문구 그대로 · `SRW_HIDDEN_CITE_V1`(꼴 label 다섯·passage 셋 — §24.3 정규식 그대로) · `SRW_CITE_ID = "srw-cite-1"` · `SRW_DROP_REASONS` 열하나(`facts_lost` 뒤 `cites_hidden_context`) · `SRW_EVIDENCE_KINDS` · `SRW_CONST_VERSIONS` 에 cite·hidden_cite |
| `selfrules.py` | `prompt_answer(user, ref, evidence, evidence_kind)` — 머리 끝에 근거 종류별 문장 · `prompt_free` — 자유 글 문장 · `hidden_cites(text, user, passage=)` · `accept` 의 사유 순서에 `cites_hidden_context`(답 줄 검사·사실 보존 다음, `lang` 앞) · `SrwVerdict.cite_checked`·`cite_groups` |
| `selfrun.py` | 프롬프트에 근거 종류 전달 · measure `respgen.selfrw.hidden_cite`·`respgen.selfrw.answer_check`·`respgen.selfrw.facts.no_keys` · report.json `facts` = measure 와 같은 꼴 · selfgen 은 `frozen_contract(SELFGEN_CONTRACT_VERSION)` 안에서 돎 · 계약 판은 실행 시점 값(`F.CONTRACT_VERSION`) |
| `__init__.py` | `CONTRACT_VERSION = 4` · `SELFGEN_CONTRACT_VERSION = 3`(새 고정) · `REWRITE_CONTRACT_VERSION = 2`(그대로) |
| `selfchecks.py` | `report.shape` 가 `facts{checked, kept_share{p10, p50}, no_keys}` 꼴과 `counts.kept_original`·`dropped` 의 사유 칸 열하나를 봄 |
| `engines/fake.py` | 정상 답 줄 풀이 「참고 풀이의 사실을」 → 「문제에 주어진 사실을」 · 고장 손잡이 셋(`hidden_cite`·`passage_cite`·`below_material`) |
| `tool.toml`·`meaning.py` | `contract_version = 4` · `[compat] commands = ["rewrite", "selfgen"]` · measures 두 이름 + facts·counts 문구 · `toolspec --write/--sync-copies`(점검 통과) |
| `types.toml` | `selfrw_drop_reason` 열하나(브리프가 이 회차에 맡긴 한 줄 + 예고 주석 정리) |
| 시험 | `test_srw_cite.py`(5 — 새 자기 시험) · `test_srw_compat.py` 에 selfgen 골든 + 음성 대조(2) · `compat_golden.py --selfgen` · `test_srw_sg_contract.py::test_closed_reasons` 기대값(브리프가 이 회차에 맡김 — test-engineer 확인 요청) |

### 25.2 [compat] 증거(§24.5 · 커밋 조건)

- **rewrite** ㉠: 판 2 소스(f5eef9f) 골든 여섯(`GOLDEN`)을 판 4 소스가 그대로 냄 · 음성 대조(`REWRITE_CONTRACT_VERSION = 3`) 깨짐 — 기존 시험 둘 통과.
- **selfgen** ㉠: 판 3 소스(git archive 0ed2ff5 — 이 회차 직전 HEAD, §24.5 가 적은 b3534aa 와 respgen 소스 같음 ㉠ `git diff b3534aa 0ed2ff5 -- tools/respgen/src` 비어 있음)로 같은 fixture(`self_fx.sg_world` — 고장 손잡이 넷 포함)를 두 꼴(전체·고장 / 표본 `--limit 6`)로 두 번 돌려 content_id 넷이 두 번 같음 → 판 4 소스가 넷 모두 같음(`SG_GOLDEN`). 음성 대조: 사본에서 `SELFGEN_CONTRACT_VERSION = 4` 로 바꾸면 기록·보고 둘 다 갈림.
- selfgen 이 판 3 을 지키는 자리: 본문·manifest·도구 키의 계약 판(3) · selfgen 규칙 상수(`SG_CONST_VERSIONS`) 그대로 · 가짜 엔진의 selfgen 출력 그대로 · measures 는 content_id 밖(판 4 이름이 null 로 더해질 뿐).

### 25.3 설계 범위 안의 결정(장부 기록 요청)

1. **머리 이어 붙임** = srw-prompt-1 머리 + 공백 하나 + §24.2 문장(틀·칸 이름·빈 참고 풀이 문구는 판 3 그대로).
2. **정규식은 NFC 원문(공백 그대로)에 걸고, 맞은 조각만 공백을 지워 사용자 턴(NFC·공백 지움)과 비교**. §24.3 「정규화 = NFC·공백 지움(비교만)」을 이렇게 읽음 — 정규식에 `\s*` 가 들어 있어 공백 지운 글에 걸 뜻이 없고, 공백 지운 글에 걸면 낱말을 넘어 맞는 꼴(「행위 의 근거」 등)이 늘어남.
3. **꼴 passage 판정의 근거 종류 = `rewrite.evidence_kind`**(프롬프트 문장을 고른 함수와 같음). 조 글을 찾지 못한 lookup 기록도 lookup(근거 칸이 「근거 없음」이어도 학습자에게 보이는 지문은 없음).
4. **selfgen 계약 판 고정** `SELFGEN_CONTRACT_VERSION = 3` — rewrite 와 같은 장치(`run.frozen_contract`). spine 의 낡음 판정은 tool.toml 판(4)과 `[compat]` 로 하므로 이 고정은 산출 바이트(content_id)를 지키는 몫.
5. **`facts.no_keys` 의 분모** = `srw-facts-1` 까지 온 자유 글 기록(판 3 의 `logs/facts.json` 은 생성한 자유 글 전부 — think_leak·too_long·empty 로 앞에서 빠진 기록까지 셌음). 그래서 `checked + no_keys` = 사실 검사까지 온 자유 글 기록.
6. **`hidden_cite` 셈**: `checked` = 검사까지 온 후보(뒤에서 lang·seq_over 로 빠진 기록 포함) · `hits`·`by_group`·`by_kind`·`by_evidence` = `cites_hidden_context` 로 처분한 기록.
7. **`answer_check` 셈** = 답 대조를 한 답 줄 기록(answer_mismatch 포함, no_answer_line 은 대조 전이라 밖) — 판 3 의 `logs/answer_check.json` 과 같은 셈. 판 3 의 `logs/answer_check.json`·`logs/facts.json` 은 measure 로 올렸으므로 지움.
8. **가짜 엔진** 정상 답 줄 풀이 문구를 바꿈(그대로면 「참고 풀이」가 꼴 label 에 맞아 모든 가짜 답 줄 출력이 걸림). `FAKE_VERSION`(fake-1)은 그대로 — rewrite·selfgen 골든의 engine.version 을 지키려고. 가짜 selfrw 산출은 소스 지문(derivation_key)으로 갈림.

### 25.4 실측 — 원 응답에 srw-cite-1 을 걸어 본 기준선(㉠ 2026-12-03, CPU · 입력 = 승인 혼합 `sft-mix-qwen3-4b-pick5` fc296284adb4, 읽기만)

두 턴 기록 9,528(답 줄 lookup 2,737 · turn 3,509 · none 126 · 자유 글 3,156) 가운데 **원 응답이 이미 걸리는 기록 5**(lookup 1 · none 2 · 자유 글 2). 맞은 조각: 「위자료」 3 · 「참고자료」 1 · 「제공된 근거」 1 · 「제시된 근거」 1(「문제에서 제공된/제시된 근거가」 — 옛 재작성 응답이 실제로 숨은 근거를 가리킴). 「위자료」(慰藉料 — 법률 낱말)는 꼴 label `(위|아래|앞)\s*의?\s*(근거|자료|참고)` 의 오탐 — 25.5 ①.

### 25.5 계약 질문(contract-designer — 고르지 않음)

- ① **「위자료」 오탐**: 꼴 label 의 `(위|아래|앞)\s*의?\s*자료` 가 낱말 경계 없이 「위자료」(손해배상 위자료)를, 같은 꼴이 「행위의 근거」·「범위의 자료」를 잡음. 오탐은 원 응답 유지 쪽(대조군과 같은 응답)이라 비교를 흐리지 않으나, 위자료가 나오는 민사 기록은 새 응답을 늘 잃음(원 응답 기준선 3/9,528 ㉠). 선택지: (a) 그대로 두고 표본 200 의 `hidden_cite` 로 크기 확인 (b) `SRW_HIDDEN_CITE_V2` 에서 위·아래·앞 앞에 한글 글자가 없을 때만(`(?<![가-힣])`) — 채택 규칙 판 `srw-3` (c) 「위자료」만 예외로 뺌.
- ② **§24.6 ⓑ 의 「지문에 따르면」**: 꼴 passage 는 「제공된·제시된·주어진·위·아래·앞(의)」가 앞에 있어야 맞으므로 맨 「지문에 따르면」은 lookup 기록에서도 걸리지 않음 ㉠. 자기 시험은 「위 지문에 따르면」으로 씀. 맨 「지문」을 잡으려면 V2 판 올림.

### 25.6 status 전후 대조

㉠ 2026-12-03 — `pmodel status --stage <단계> --json` 을 본 저장소 뿌리(판 3 소스 · HEAD 0ed2ff5)와 이 worktree 뿌리(판 4 소스 · 같은 출력 루트를 읽기만)에서 같은 스크립트로 단계 열하나를 잼.

| 단계 | 판 3 | 판 4 |
|---|---|---|
| 재작성 아홉(`respgen_law` … `respgen_aihub_news_mrc`, run `qwen3-4b`) | 끝남(호환 — 계약 판 2 산출물, 지금 판 3) | **끝남(호환 — 계약 판 2 산출물, 지금 판 4)** — 아홉 모두 |
| `respgen_selfgen_gemma`(run 다섯) | 실행 가능(끝난 run 없음) | 실행 가능 — 같음 |
| `respgen_selfrw_gemma` | 막힘(입력 `sft-mix-qwen3-4b-pick5` 승인 전) | 막힘 — 같음 |

낡음 0. 진짜 출력 루트에 selfgen·selfrw 산출 없음 ㉠(`output/respgen` 은 재작성 열여덟 폴더뿐) — selfgen 을 판 3 으로 먼저 돌린 뒤 판 4 를 커밋하는 경우의 호환은 25.2 의 selfgen 골든이 증거.

### 25.7 v1 에서 가져온 것 · 버린 것

없음 — v1 에 자기 재작성 단계가 없음(§23.9 그대로).

### 25.8 조율자 결정 반영(2026-12-03 — 25.5 계약 질문 처리, 설계 범위 안)

- ① **「위자료」 오탐 → (b)**: 꼴 label·passage 의 `(위|아래|앞)` 앞에 `(?<![가-힣])` — 한글 글자 뒤의 「위·아래·앞」은 걸지 않음. 표현 묶음 `SRW_HIDDEN_CITE_V2` · 채택 규칙 판 **`srw-3`**(지시문 판 `srw-prompt-2` 그대로). 「행위의 근거」·「범위의 자료」·「행위의 조문」은 빠지고, 공백·줄 머리·괄호 뒤의 「위의 근거」·「아래 자료」·「(앞의 조문」은 그대로 걸림(`test_srw_cite.py`).
  - 이 경계만으로는 **공백 뒤 「위자료」**(「…에 대한 위자료를」)가 빠지지 않아(원 응답 기준선의 「위자료」 셋이 모두 공백 뒤 ㉠) 조율자가 **(c) 낱말 「위자료」 예외**를 더함(같은 판 `srw-3`): 꼴 label 의 위·아래·앞 꼴에 `(?!위자료)` — 뒤에 조사·공백·구두점이 와도 예외, 「위 자료」·「위의 자료」·「위의자료」는 그대로 걸림(`test_wijaryo_not_hit`). 꼴 passage(지문·조문)에는 「위자료」가 맞을 수 없어 손대지 않음.
  - **재검 ㉠**(25.4 와 같은 입력 · 같은 스크립트): 원 응답이 걸리는 기록 **5 → 3**(lookup 1 · none 2 — 「참고자료」 1 · 「제공된 근거」 1 · 「제시된 근거」 1). 자유 글 2 건(「위자료」)이 빠짐.
- ② **맨 「지문에 따르면」은 걸지 않음(설계 결정)** — lookup 기록의 「지문」 단독 언급은 드물고, 꼴 passage 에 넣으면 독해 과제 오탐이 큼.

## 26. 판 4 보강 문안 — `selfrw` 의 모드 `rejection`(거부 표집 — 정답 없이 풀게 한 뒤 정답 일치만 채택)(계약 문안 2026-12-03 · contract-designer · 조사 D2-0942 ② · 조율자 지시 「N3 거부 표집 갈래」 — 구현 회차 R-srj 대기)

> 근거: 조사 `docs/research/2026-12-03_gemma-finetuning-official.md` §0 ②·§4 즉시 ①(Google 공식 자료 형식 안내 — 「최종 답만 있는 자료는 모델이 정답 없이 풀게 해 최종 답이 정답 라벨과 맞는 응답만 남김」 ㉡) · 열린 결정 Q2-249 머리(「즉시 할 것 — 사람 결정 불필요」) · §22(selfrw) · §24·§25(판 4) · D2-0048 · D2-0049. 이 절이 §22·§24 와 겹치면 **`mode = rejection` 일 때만** 이 절이 이김 — 모드를 주지 않은 selfrw(지금 run `pick5`)의 규칙·바이트는 그대로. 수치 ㉠ = 이 회차가 셈(승인 표본 혼합 `mix/sft-mix-qwen3-4b-pick5/fc296284adb4` 를 `python3 -I` 로 읽기만).

### 26.1 무엇이 다른가(한 줄)

`rewrite`(지금 selfrw): 정답·참고 풀이·근거를 **주고** 「자기 말로 다시 쓰라」 → 답 일치 검증. **`rejection`**: 정답·참고·근거를 **주지 않고** 학습 기록의 사용자 턴 **그대로** 풀게 함 → 뽑은 답이 정답과 맞는 응답만 채택, 안 맞으면 원 응답 유지. 응답이 「출발 모델이 스스로 낸 분포」이고 정답 확인만 거친다(모델이 믿지 않는 답의 합리화를 배우지 않음 — 조사 §0 ②). 선행: RFT(Yuan 외 2023 — 정답 일치 표본만 SFT) · STaR(Zelikman 외 2022 — 맞힌 풀이만) · S3FT(arXiv 2502.08130 — 맞힌 자기 응답은 그대로) — §22.13 의 S3FT 대안이 이 모드의 반쪽(틀린 것은 다시 쓰지 않고 원 응답 유지).

### 26.2 파라미터 · 판

| 이름 | 꼴 | 출처(config — 배선) | 정체 |
|---|---|---|---|
| **`mode`**(새 · selfrw 만) | `rewrite` \| `rejection` · 기본 `rewrite` | `sft.selfrw.rejection_mode`(값 `rejection` — 갈래 정의 값, 사람 값 아님: 레시피 run 에 리터럴 자리가 없어 잎으로 · `replay_share_rewrite_only` 와 같은 꼴) | 안 — **단 기본값(`rewrite`)·null 이면 resolved params 본문에서 빠짐**(지금 run `pick5` 의 params 해시·resolved_config 바이트 불변 — eval `thinking` off 와 같은 장치) |
| `facts_keep_min` · `evidence` | §22.7 그대로 | — | `mode = rejection` 이면 **받지 않음**(쓰지 않는 값이 열쇠를 묶지 않게 — 주면 `param_invalid` · `evidence` 는 `input_invalid`). `params.values_present` 도 rejection 에서는 `facts_keep_min` 을 요구하지 않음 |
| 나머지 | §22.7 그대로(`max_new` · `on_fail` · `seq_len` · `num_engines` · `batch` · `seed` · `rewriter*` · `prohibited_models`) | 같은 잎 | 같음 |

- **판: 4 그대로(보강)**. 까닭 ㉠: 모드를 주지 않으면 출력 규칙·상수·보고 꼴이 판 4 그대로이고(26.6 의 골든이 증거), 새 출력은 새 파라미터가 있는 run 에만 생긴다(cpt `graft` · sft `export-adapter` 와 같은 「더하기만」). **`[compat] commands` 에 `selfrw` 를 더한다**(지금 `["rewrite", "selfgen"]` → `["rewrite", "selfgen", "selfrw"]`) — 소스 지문이 바뀌어도 판 4 로 끝난 selfrw 산출(사슬 v34 의 `pick5` — 구현 커밋 전에 돌 수 있음)이 「도구 바뀜」 낡음이 되지 않게. `compatible_from = 2` 는 도구 전체 값이라 판 3 selfrw 산출도 호환으로 덮이지만 진짜 출력 루트에 판 3 selfrw 산출은 없다 ㉠(2026-12-03 `output/respgen` — 재작성 열여덟 폴더뿐) — 구현 커밋 때 다시 확인(있으면 커밋 보류·조율자 보고).

### 26.3 절차(`mode = rejection` — 규칙 판 `srj-1`, 계약 상수)

1. **가르기**: §22.4 ① `srw-split-1` 그대로(지금 응답의 마지막 빈 아닌 줄이 `answer-line-1` 로 뽑히면 답 줄 기록). 시스템 턴·다턴은 `multi_turn`.
2. **대상 = 답 줄 기록만**. 자유 글 기록은 생성하지 않고 원 응답 그대로 — 사유 **`not_answer_record`**(새 닫힌 목록 값 — 26.5) · **`on_fail` 과 무관하게 언제나 원 응답 유지**(자유 글은 맞음을 잴 정답이 없음 — `drop` 이면 기록 집합이 3분의 1 줄어 대조군과 갈림). 지금 표본 ㉠: 답 줄 6,372 · 자유 글 3,156(§22.10 과 같음).
3. **프롬프트 `srj-prompt-1` = 사용자 턴 바이트 그대로**(머리 글·`[정답]`·`[참고 풀이]`·`[근거]` 없음). 학습이 이 기록에서 보는 입력과 같은 글이라 응답이 학습 조건 위의 출발 모델 분포다. 답 꼴 지시는 사용자 턴에 이미 있다 ㉠: 답 줄 기록 6,372 모두 마지막 줄이 「마지막 줄에 「답: …」 꼴로 답을 적으십시오.」(5,723) · 「…「답: 판단: 긍정|부정 / 참조조문: …」 꼴로…」(571) · 「…「답: YYYY-MM-DD」…」(59) · 「…「답: <항목>, …」…」(19).
4. **렌더·생성**: §22.4 ③④ 그대로 — 출발 모델 채팅 틀 · **생각 끔**(등록부 선언의 끄는 법 — 학습 렌더·평가 `render-7` 주 채점과 같은 조건, 생성 머리 바이트 대조 시험 그대로) · 토큰 id 로 엔진에 줌 · 탐욕 1회(온도 0 · 엔진 씨앗 `seed`) · 출력 상한 `max_new`(지금 1,024) · 덩이 `SRW_CHUNK_V1` · 엔진 여럿(`num_engines` — 열쇠 밖). Google 안내의 「생각 켬」은 쓰지 않음(설계 범위 — 우리 학습·채점은 생각 끔이고 `messages.no_think` 가 생각 구간을 금함).
5. **채택**(처음 걸린 하나 — 닫힌 목록 순서): `multi_turn` → `not_answer_record` → `prompt_too_long` → `think_leak` → `too_long` → `empty` → `no_answer_line`(새 응답에서 `answer-line-1` 로 못 뽑음 — 답 줄 뒤에 글이 있으면 이것, §24.8 ③ ⓐ) → `answer_mismatch`(§22.4 ⑤ 의 대조 그대로 — 대상 표 `RW_SCOPE_V1` 과제면 그 검증기, 아니면 정규화 글 같음, 검증기 자기 대조 실패면 정규화로 내림 §24.8 ③ ⓒ) → `cites_hidden_context`(`srw-cite-1` 그대로 — 숨은 글을 주지 않았으므로 걸리면 「없는 자료를 본 척」 · 꼴 passage 는 근거 종류 ≠ `turn` 기록만) → `lang` → `seq_over`. `facts_lost` 는 이 모드에서 걸리지 않음(자유 글을 생성하지 않음).
   - **통과**: 새 응답의 마지막 줄을 **지금 답 줄 바이트 그대로**로 바꿔 적음(§22.4 ⑤ 와 같음 — 대조군과 답 줄 꼴이 같게 · `selfrw.answer_line_kept`).
   - **실패**: `on_fail`(지금 `keep_original` — 원 응답 유지 · 조율자 지시 「불일치는 원 응답 유지」). `drop` 이면 답 줄 기록만 뺌(자유 글은 2 그대로).
6. **새 기록 · meta**: §22.4 ⑦ 꼴 그대로 — **새 meta 칸 없음**(모드는 `rule_ref` 가 품음): `meta.selfrw = {applied, model{…}, rule_ref: "srj-1", prompt_ref: "srj-prompt-1", facts_ref: null, kind: "answer_line", gen{temperature: 0, seed, max_new}, original_sha256, engine{…}}` · 원 응답 유지 = `{applied: false, reason}`. 받는 쪽(mix `sft-overlay` — 생산자 명령 `selfrw` 확인 ㉠ `ovmix.SWAP_PRODUCER`)은 코드 변경 없이 받는다: 요구 검사 다섯(`selfrw.ids_preserved` · `user_turn_unchanged` · `meta_unchanged` · `answer_line_kept` · `generator_single`)이 이 모드에서도 그대로 성립하고, `kept_original` 사유는 이름 대조 없이 사본으로 옮김(§24.9 ②).

### 26.4 시작 전 검사(rejection 에서 달라지는 것만)

| 검사 | 내용 | 실패 시 |
|---|---|---|
| `params.schema` | `mode ∈ {rewrite, rejection}` · rejection 이면 `facts_keep_min` 없음 | `param_invalid`(「mode = rejection 은 facts_keep_min 을 받지 않습니다 — 레시피 run 에서 그 줄을 뺍니다」) |
| `params.values_present` | rejection 이면 `max_new` · `on_fail` · `seq_len` 만 | `param_value_missing` |
| `inputs.types` | rejection 이면 `evidence` 없음(나머지 §22.5 그대로) | `input_invalid`(「거부 표집은 근거를 모델에 주지 않습니다 — evidence 를 빼세요」) |
| `evidence.covers` | rejection 이면 돌지 않음 | — |
| 나머지 | §22.5 그대로(`inputs.mixed_not_selfrw` · `model.*` · `verifier.covers_scope` · `env.*` · 권리) | 같음 |

### 26.5 타입 · 닫힌 목록 · measures · 보고

- **types.toml**: `selfrw_jsonl` · `selfrw_report` 의 record 문자열·checks 변경 없음. 닫힌 목록 `selfrw_drop_reason` 에 **`not_answer_record` 를 `multi_turn` 바로 뒤에** 더함(열둘 — 순서 = 26.3 ⑤). types.toml 목록 · 생산자 상수 · `tools/respgen/tests/test_srw_sg_contract.py::test_closed_reasons`(목록을 글자대로 고정)를 **구현 회차 R-srj 가 한 커밋으로**(이 회차의 types.toml 은 예고 주석만 — 지금 고치면 그 시험이 깨짐).
- **모드별 사유 칸**(보고 바이트 보존): report.json·measure 의 `counts.kept_original` · `dropped` 사유 칸(0 건도 칸 — §24.4)은 **그 모드가 낼 수 있는 사유만**: rewrite = 판 4 열하나 그대로(`not_answer_record` 칸 없음 — 모드 없는 selfrw 보고 바이트 불변) · rejection = 열둘에서 `facts_lost` 를 뺀 열하나. 사후 검사 `report.shape` · `selfrw.ledger_balanced` 는 `meta.selfrw.rule_ref`(또는 resolved params 의 mode)로 사유 집합을 고름.
- **measure 새 이름 `respgen.selfrw.rejection`**: `{targets(답 줄 기록 수), accepted, accept_share, kept_original{<사유>: n}(답 줄 기록만), by_form{<meta.task.form>: {targets, accepted}}(꼴마다 — mcq·polarity·cloze·date·set·span 등, 칸 이름 = 기록에 적힌 값), by_source{<원천>: {targets, accepted}}}` — rewrite 모드에서는 null(선언 measure 는 모든 산출이 실음 — measures 는 content_id 밖 ㉡ §25.2). report.json 에는 rejection 모드에서만 `mode: "rejection"` 과 같은 꼴 `rejection` 칸(rewrite 보고에는 칸 없음 — 바이트 불변). 문턱 없음.
- 판 4 의 다른 measure(`respgen.selfrw.counts` · `len_tokens` · `hit_max_share` · `hidden_cite` · `answer_check` · `citation_new_rate` · 공통)는 같은 셈. `respgen.selfrw.facts` 는 rejection 에서 `{checked: 0, kept_share: null, no_keys: 0}`.

### 26.6 재현성 · 호환 증거 · 실행 시점

- **정체**: §22.9 그대로 + `mode`(rejection 일 때만 본문에 있음) + 규칙 판 `srj-1` · `srj-prompt-1`. 규칙 상수 판은 **rejection 전용 사전**(`SRJ_CONST_VERSIONS` 꼴)에 두고 rewrite 모드의 상수 판 사전·resolved_config 에 섞지 않음(섞으면 모드 없는 selfrw 산출 바이트가 갈림).
- **★ 커밋 조건(구현 회차 R-srj)**: ⓐ 가짜 엔진 골든 — 판 4 소스(구현 직전 HEAD)로 같은 fixture 의 **모드 없는 selfrw** 산출·보고 content_id 를 재고 R-srj 소스가 같음(전체·표본 두 꼴) + rewrite 여섯 · selfgen 넷 기존 골든 그대로 ⓑ 음성 대조(사본에서 rewrite 모드 보고에 `not_answer_record: 0` 칸을 넣으면 보고 content_id 가 갈림 — 골든이 잡음) ⓒ `pmodel status --stage <단계> --json` 전후(재작성 아홉 · selfgen 다섯 · selfrw `pick5` — 그때 끝났으면) 낡음 0 ⓓ **respgen run 이 도는 동안 커밋 금지**(소스 지문 — §24.5 와 같은 조건 · 사슬 v34 의 selfrw·selfgen 단계와 겹치지 않게).
- **표본 먼저**(원칙 10): `pmodel run respgen_selfrw_gemma --run pick5_rej --limit 200` → 사람 보고(채택 몫 · 꼴별 채택 · 사유별 · 새/원 길이 · 원/새 나란히 20 건 — logs) → 전체.

### 26.7 규모 · GPU 시간 어림

- 생성 대상 = 답 줄 6,372 ㉠(자유 글 3,156 은 생성 없음). 프롬프트가 사용자 턴뿐이라 §22.10 의 재작성(참고 풀이·근거를 실음)보다 짧다. 문항당 0.4~1.2 초 어림(같은 서버 A100 한 장 생성 채점 1.46 초/문항 ㉡ §22.10 — 배치 64 대 256) → 약 0.7~2.1 GPU-시간 → 8 엔진 벽시계 **약 10~20 분** + 엔진 띄우기 약 3.5 분. 정본은 표본 measure(`respgen.wall_seconds` · `respgen.extrapolated_full`).
- **채택 몫 어림**: 출발 모델이 학습 조건에서 그 문항을 맞히는 비율에 가깝다 — 재지 않은 값(표본 200 보고가 첫 값). 낮으면 갈래가 대조군과 거의 같아짐(대부분 원 응답 유지) — 표본 보고에서 사람이 판단(여러 표집 k > 1 · 온도 > 0 은 이 판 밖 — 필요하면 `srj-2` 판 올림 문안).

### 26.8 구현 회차 R-srj(tool-builder respgen — 명세 한 단락)

`params.SelfrwParams` 에 `mode: Literal["rewrite", "rejection"] | None = None`(None·`rewrite` = 지금 경로, 본문에서 빠짐 — `RespgenAllParams` 생성 표에도 · `toolspec --write`) · rejection 이면 `facts_keep_min` 이 있으면 `param_invalid`, `evidence` 가 있으면 `input_invalid`, `params.values_present` 에서 `facts_keep_min` 을 뺌. `consts.py` 에 `SRJ_RULE_ID = "srj-1"` · `SRJ_PROMPT_ID = "srj-prompt-1"` · `SRJ_DROP_REASONS`(26.5 — rejection 열하나) · `SRJ_CONST_VERSIONS`(rewrite 의 `SRW_CONST_VERSIONS` 는 그대로) · 닫힌 목록 사본 `SRW_DROP_REASONS_ALL`(열둘 — types.toml 과 대조용). `selfrules` 에 rejection 프롬프트(사용자 턴 그대로)와 채택 함수(26.3 ⑤ 순서 — 기존 답 대조·`hidden_cites`·`lang`·`seq_over` 함수 재사용, 자유 글은 생성 전에 `not_answer_record`). `selfrun` 은 모드에 따라 대상 고르기·measure `respgen.selfrw.rejection`·report.json `mode`·`rejection` 칸(rejection 만)·사유 칸 집합을 고름. `selfchecks` 의 `report.shape`·`selfrw.ledger_balanced` 가 모드별 사유 집합. `tool.toml`: `[compat] commands` 에 `selfrw` · measure 한 이름 · `[parameters]` 생성 · 머리 주석(판 4 보강 R-srj) · `toolspec --sync-copies`. 같은 커밋(또는 바로 뒤 조율자)에서 config `sft.selfrw.rejection_ready: true`(배선 스위치 — 26.9). types.toml `selfrw_drop_reason` 열둘(26.5)과 `test_closed_reasons` 기대값을 같은 커밋에. **시험**(test-engineer 분리): ⓐ 가짜 엔진 rejection — 답 줄 기록 프롬프트 글 = 사용자 턴 바이트(머리·정답·참고·근거 없음) ⓑ 맞은 답 → 적용·마지막 줄 = 원 답 줄 바이트 · 틀린 답 → `answer_mismatch`·원 응답 바이트 그대로(`on_fail = drop` 이면 그 기록만 빠짐) ⓒ 자유 글 → `not_answer_record`·원 응답 그대로(`drop` 이어도 남음) ⓓ rejection + `facts_keep_min` → `param_invalid` · + `evidence` → `input_invalid` ⓔ 모드 없는 selfrw 골든(26.6 ⓐ)·음성 대조(ⓑ) ⓕ mix `sft-overlay` 가 rejection 산출을 swap 으로 받아 통과(가짜 혼합 — 요구 검사 다섯) ⓖ 생성 머리 = sft 학습 머리 = eval render-7 머리(rejection 프롬프트로 고정 기록 하나) ⓗ status 전후 낡음 0. 어림 0.5~1 실작업일. 선행: 없음(지금 master — respgen 판 4). 영향받는 도구: respgen(코드) · types.toml(닫힌 목록 한 값) · mix·sft·eval(코드 없음).

### 26.9 레시피(이 회차 — 배선 「N3 거부 표집 갈래」)

`respgen_selfrw_gemma` run **`pick5_rej`**(입력 = `pick5` 와 같은 `mixed`·`model`·`verifier` · `evidence` 없음 · 파라미터 = `pick5` 에서 `facts_keep_min` 을 빼고 `mode` ← `sft.selfrw.rejection_mode` → `sft-pick5-rej-gemma-4-12b-it` · `sft-pick5-rej-report-gemma-4-12b-it`) → `mix_sft_overlay_it5` run **`rej_rp10`**(`srw_rp10` 과 같은 base·되새김 다섯·경계 재료·잎 — swap 만 거부 표집 산출 → `sft-pick5-rej-replay-gemma-4-12b-it`) → `sft_pilot5_it_srw_gemma_lora` run **`it_rej`**(`it_srw` 와 같은 출발·잎·망각 문항 — 자료만 → `sft-pilot5-it-rej-lora-gemma-4-12b`) → `ev_sft_pilot5_it_srw_gemma` run **`it_rej_tune` · `it_rej_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}`**(→ `ev-pilot5-it-rej-lora-{tune,watch-<묶음>}-gemma-4-12b`). 기존 run(`pick5` · `srw_rp10` · `srw_only` · `it_srw` · `it_srwonly` · 채점 열)의 입력·파라미터·열쇠는 건드리지 않음(새 run · 새 산출 이름 — 26.2 의 기본값 빠짐 장치). 견줌 = 대조군 `it_*`(원 혼합) · `it_srw_*`(자기 재작성 + 되새김 10%) — 같은 표본 9,528 · 같은 되새김 1,059(같은 selfgen 다섯·같은 씨앗 ㉡ mix §42.3 ④) · 같은 학습 설정. **R-srj 구현 전에는 `pick5_rej` 가 돌지 않게** 배선 스위치 `enabled_by: sft.selfrw.rejection_ready`(지금 false = 「건너뜀」 — 단계 통째 실행 `pmodel run respgen_selfrw_gemma` 가 `pick5` 만 돎)를 둔다. R-srj 커밋과 함께 true(스위치는 실행 열쇠 밖 ㉠ — 그 전에 돌리면 시작 전 검사 `params.schema` 가 모르는 파라미터 `mode` 로 멈춤, 산출 없음).

### 26.10 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 새 measure 는 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | mix `sft-overlay` 의 swap 요구(`selfrw.*` 다섯 · `split.*` · `record.lineage`) ⊆ `selfrw_jsonl` checks(변경 없음) · 생산자 확인 = (`respgen`, `selfrw`) 그대로 성립 |
| ③ 단계 그래프 | mix `sft-pick`(`mixed_training_jsonl`) → respgen `selfrw` mode rejection(`selfrw_jsonl`) → mix `sft-overlay` ← respgen `selfgen` ×5 → sft `train` → eval `evaluate` ×5 — 레시피 실단계로 이어짐(`pick5_rej` 만 구현 대기) |

## 27. 구현 기록 R-srj — `selfrw` 모드 `rejection`(2026-12-03 — tool-builder · 계약 §26 · 장부 D2-0942·0944 · 계약 본문 §26 은 바꾸지 않음)

- **구현한 것**(§26.8): `params.SelfrwParams.mode`(맨 끝 칸 · `Literal["rewrite", "rejection"] | None = None` — 합집합 모델에도, `toolspec --write`) · `selfrun.body_for` 가 null·`rewrite` 면 본문에서 `mode` 를 빼고, `rejection` 이면 null 인 `facts_keep_min` 도 뺌 · `consts`: `SRJ_RULE_ID = "srj-1"` · `SRJ_PROMPT_ID = "srj-prompt-1"` · `SRW_DROP_REASONS_ALL`(열둘 — types.toml 사본) · `SRJ_DROP_REASONS`(열하나 — facts_lost 뺌) · `SRJ_TARGET_REASONS`(답 줄 기록이 받을 수 있는 아홉 — measure 칸) · `SRJ_CONST_VERSIONS`(rewrite 의 `SRW_CONST_VERSIONS` 는 그대로) · `srw_reasons(mode)` · `selfrules.prompt_rejection`(사용자 턴 그대로) · `selfrules.accept_rejection`(§26.3 ⑤ 순서 — 기존 `answer_check` · `hidden_cites` · 한글 몫 · seq_over 재사용) · `selfrun`: 대상 고르기(자유 글 = 생성 전 `not_answer_record` · 다턴 = `multi_turn`) · 근거 찾기 없음 · `srw_verdict`(모드별 채택) · meta(`rule_ref` srj-1 · `prompt_ref` srj-prompt-1 · `facts_ref` null) · 사유 칸 모드별 · `not_answer_record` 는 on_fail 과 무관하게 kept_original · measure `respgen.selfrw.rejection` · report.json `mode`·`rejection`(rejection 만) · logs `contract_constants.json` = SRJ 사전 · `disposition.json` 에 `mode`(facts_keep_min 없음) · `selfchecks`: `params.schema`(rejection + facts_keep_min → param_invalid) · `params.values_present`(rejection 은 facts_keep_min 을 요구하지 않음) · `inputs.types`(rejection + evidence → input_invalid) · `evidence.covers` 를 돌지 않음 · 종료 검사 `report.shape` · `selfrw.ledger_balanced` · `report.ledger_matches_records` 가 resolved params 의 `mode` 로 사유 집합을 고름 + rejection 적용 기록의 `rule_ref`·`kind` 대조 · `tool.toml`: `[compat] commands` 에 `selfrw` · measure 한 줄 · `respgen.selfrw.counts` 줄에 모드 rejection 사유 칸 · 머리 주석 · types.toml `selfrw_drop_reason` 열둘 · 가짜 엔진 손잡이 `answer=<답 글>[|<꼴>]`(정답을 모르는 가짜 엔진이 거부 표집 시험에서 풀이의 답을 내게 — 손잡이가 없으면 답 줄 없는 한 문장, FAKE_VERSION 그대로).
- **설계 범위 안의 결정**(장부 기록 요청): (가) measure `respgen.selfrw.rejection.kept_original` 의 칸 = 답 줄 기록이 받을 수 있는 사유 아홉(`multi_turn` · `not_answer_record` 는 대상 밖이라 칸 없음 — 0 건도 칸) · 처분 drop 이면 원 응답을 둔 기록이 없어 모두 0(뺀 수는 `respgen.selfrw.counts.dropped`) (나) `by_form` 칸 이름 = `str(meta.task.form)`(없으면 「None」 — by_source 와 같은 셈) (다) 새 measure 이름은 모든 산출에 null 로 실리지만 **요구**(`artifact.measures_present`)는 rejection 산출에만 — 판 4 로 끝난 모드 없는 selfrw 산출의 단독 재검사가 바뀌지 않게(cpt graft 의 같은 결정) (라) rejection 의 `facts_keep_min` 은 「값이 null 이 아니면」 거부(spine 이 null 을 넘겨도 통과) (마) 프롬프트 렌더·생성은 rewrite 와 같은 길(`render_ids` — 사용자 턴 하나, 생각 끔 · 토큰 id) — 새 코드 없음.
- **계약과 다를 수 있는 점**(contract-designer — 고르지 않음): ① §26.5 의 `respgen.selfrw.facts` = `{checked: 0, kept_share: null, no_keys: 0}` 을 글자대로 구현했고 report.json `facts` 도 같은 꼴이다 — types.toml `selfrw_report` 주석은 `kept_share{p10, p50}` 꼴만 적음. 선택지 (a) types 주석에 「rejection 은 kept_share null」을 더함 (b) rejection 도 `{p10: null, p50: null}` 로 (c) 그대로. ② 계약 §26.8 의 「같은 커밋에 config `sft.selfrw.rejection_ready: true`」는 config(사람·조율자 몫)라 이 회차가 바꾸지 않음 — 조율자가 R-srj 병합과 함께.
- **호환 증거**(§26.6 ⓐⓑ ㉠): `tests/compat_golden.py --selfrw` — R-srj 직전 HEAD(5513432) `git archive` 소스로 같은 fixture 의 모드 없는 selfrw(전체·고장 손잡이 / 표본 6) 산출 기록·보고 content_id 넷을 재고(두 번 같음) 이 소스가 같은 넷을 냄(`tests/test_srj.py::test_selfrw_no_mode_bytes_same_as_head`). `mode: rewrite` 를 명시해도 같은 값(표본). 음성 대조 둘: 사본에서 rewrite 보고에 `not_answer_record: 0` 칸을 넣으면 보고 content_id 가 갈림(시험) · 사본에서 본문의 `rewrite` 빼기를 지우면 명시 run 의 두 content_id 가 갈림(손으로 잼). rewrite 여섯 · selfgen 넷 기존 골든 그대로.
- **시험**(㉠ 2026-12-03): respgen 198 통과 · 2 건너뜀(새 `tests/test_srj.py` 9 — 골든·음성·프롬프트 = 사용자 턴 바이트·양성(채택·마지막 줄 원 답 줄 바이트 · 「3」 대 「(3)」 정규화 채택)·음성(불일치 → 원 응답)·자유 글 유지(drop 에서도)·measure·사후 검사 음성 둘·시작 전 검사 셋·두 번 같은 바이트). 계약 시험 기대값 셋(닫힌 목록 열둘 · `[compat]` 에 selfrw)을 같은 커밋에 맞춤 — `test_srw_sg_contract.py::test_closed_reasons` · `test_hidden_evidence_contract.py::test_versions_and_closed_reasons` · `test_srw2_independent_contract.py::test_compat_scope`(test-engineer 확인 요청).
- **v1 에서 가져온 것/버린 것**(D2-0054 — v1 에 정답 일치 거부 표집 모듈은 없음 ㉠ `/home/dsm/repo/tools` grep): 가져옴 — v1 안전 재료 검수 `tools/safety/accept.py` 의 「못 보는 축을 통과로 치지 않는다」(답 줄을 못 뽑으면 `no_answer_line` · 정답이 없는 자유 글은 채택하지 않고 원 응답 유지). 버림 — 통과분만 남기고 나머지를 버리는 수율 꼴(이 모드는 기록 집합을 대조군과 같게 두려고 원 응답 유지가 기본).

## 28. 판 4 보강 2 문안 — 교사 거부 표집: `selfrw mode rejection` 의 생성 모델을 학생과 다르게(지역 체크포인트 · 우리 끝점)(계약 문안 2026-12-03 · contract-designer · 사람 결정 D2-0947 교사 비교 — 구현 회차 R-tch 대기)

> 근거: D2-0947(같은 5% 표본 9,528 에 같은 거부 표집 처방으로 Gemma-4-31B-it 와 Qwen3.5-122B-A10B 가 응답 → 파일럿 둘 → 299·감시 넷, 대조군 = 12B 자기 거부 표집 `it_rej`) · §26(거부 표집 `srj-1`) · §27(구현 기록) · eval.md §44(끝점 채점 — 같은 끝점 검사) · ckpt.md §14.9(31B 반입) · 생성 공통 §G5 · D2-0048 · D2-0049. 이 절이 §26 과 겹치면 **학생 입력 `student` 가 있을 때만** 이 절이 이김 — `student` 가 없는 selfrw(run `pick5`·`pick5_rej`)는 규칙·바이트 그대로.

### 28.1 무엇이 다른가(한 줄)

§26 은 생성 모델 = 학습 출발 모델(학생) 자신. 이 절은 **생성 모델(교사) ≠ 학생**: 같은 대상(답 줄 기록)·같은 프롬프트(사용자 턴 바이트 그대로)·같은 채택(답 표식 일치 → 마지막 줄 원 답 줄 바이트)·같은 처분(불일치·자유 글은 원 응답 유지)에서 **응답을 쓰는 모델만** 바뀐다. 교사 꼴 둘:

- **(가) 지역 교사** — 체크포인트 반입본(예: 31B-it `model-ckpt.gemma-4-31b-it@gate_passed`)을 장마다 vLLM 엔진으로(지금 selfrw 엔진 길 그대로 — 엔진 `vllm`).
- **(나) 끝점 교사** — 우리 서버가 서빙하는 등록부 모델(예: `qwen3-5-122b-a10b` — `pmodel.toml` 끝점 표)을 채팅 API 로(엔진 `openai_http`). 반입본이 없으므로 레시피가 each_model(`use: generator`)로 등록부 항목을 파라미터 `model` 에 넣고, spine 이 그 이름의 끝점 env 를 줌(runner `_endpoint_env` ㉠ — 파라미터 `model` 이 `name` 있는 표일 때만이라 **입력 역할 `model` 을 consumes 에 두면 끝점 env 가 사라짐** ㉠ recipe `plan_stage` 순서).

### 28.2 입력 · 파라미터

| 이름 | 꼴 | 정체 · 뜻 |
|---|---|---|
| **`student`**(새 입력 · selfrw 만 · 선택) | `checkpoint_hf` 하나(carries_rights false · 산출의 선택 부모) | 「교사 모드」의 표지 — 있으면 이 절. 기록을 학습할 모델(지금 12B 지시 반입본 `model-ckpt.gemma-4-12b-it@gate_passed`). 쓰임: `seq_over`(새 기록을 **학생** 틀·토크나이저로 렌더한 토큰 수 ≤ `seq_len`) · `selfrw.len_tokens`(학생 토크나이저) · `meta.selfrw.student`. 교사 모드는 `mode = rejection` 일 때만(rewrite + student → `param_invalid` — 교사 재작성은 이 판 밖) |
| `model`(입력) | `checkpoint_hf` — **`required = false` 로 바꿈**(tool.toml) | (가) = 교사 체크포인트. (나) = 없음. rewrite·selfgen·학생 없는 selfrw 는 지금처럼 필수(시작 전 검사가 봄) |
| `model`(파라미터 — 끝점) | 등록부 항목 + `name`·`use`(each_model) | (나) 만 — `kind = instruct` · `thinking` · `chat_template_kwargs` 필수. 입력 `model` 과 둘 다 있으면 `input_invalid` |
| `rewriter` · `rewriter_entry` | 지금 꼴 | (가) = 교사 이름·등록부 항목(config `sft.selfrw.teacher_local` · `base_model.models.<그 이름>`) — 짝 검사 `model.is_pair` 대신 **`model.matches_entry`**(교사 체크포인트 source repo·revision = 항목 — 실패 이름 지금 `rewriter_not_pair`). (나) = 주지 않음(주면 `param_invalid` — 파라미터 `model` 이 이름·항목을 실음) |
| `engine` | `vllm` \| `openai_http`(새) \| `fake` | (가) vllm · (나) openai_http ← config `eval.generation.engine_served`(eval 끝점 채점과 같은 잎 — 값 하나). 짝이 어긋나면 `param_invalid` |
| **`samples`**(새 · 선택) | int ≥ 1 · null | 문항당 표집 수 k. **null·1 = `srj-1` 그대로(탐욕 1회 — 본문에서 빠짐, 열쇠 불변)**. k > 1 = 규칙 `srj-2`(28.3 ⑤) ← config `sft.selfrw.teacher_samples`(사람 값 — 열린 결정 Q2-251 ①) |
| **`sample_temperature`**(새 · 선택) | float > 0 · null | k > 1 일 때만 필수(아니면 주지 않음 — 주면 `param_invalid`) ← config `sft.selfrw.teacher_temperature`(Q2-251 ①) |
| `num_engines` | 지금 꼴 | (가) 만. (나) 는 동시 요청 = min(`batch`, 끝점 표 `max_concurrency`)(기계 값 — 열쇠 밖) |
| 나머지 | §26.2 그대로(`max_new` · `on_fail` · `seq_len` · `batch` · `seed` · `prohibited_models` · `mode`) | 같은 잎 |

### 28.3 절차(교사 모드 — §26.3 과 다른 곳만)

1. 가르기·대상·프롬프트: §26.3 ①~③ 그대로(답 줄 기록만 · 사용자 턴 바이트 그대로 `srj-prompt-1`).
2. **렌더·생성 = 교사의 채팅 틀**(사람 지시 「교사의 틀로 생성」 — 설계 범위로 닫음: 끝점 교사는 서버가 그 모델 틀로 렌더할 수밖에 없고, 31B 는 틀 바이트가 학생과 같음 ㉠ ckpt.md §14.9). (가) 교사 체크포인트의 `tokenizer/` 틀 · 생각 끔은 교사 선언의 끄는 법 · 토큰 id 로 엔진에(지금 `render_ids` 길 — 생성 머리 = 그 교사의 eval render-7 머리). (나) `POST <url>/chat/completions {model, messages: [{role: user, content: <사용자 턴>}], temperature: 0, max_tokens: max_new, seed, n: 1, chat_template_kwargs: <등록부>, **<등록부 request_fields>}` · 응답 글 = `message.content`.
3. **산출 기록 = 학생 틀 규약**: `messages = [user(바이트 그대로), assistant(교사 글)]` — 틀 표지·생각 구간 없는 글(검사 `messages.no_think` 그대로). 렌더 토큰을 싣지 않음(학습이 학생 틀로 다시 렌더).
4. 채택 순서 §26.3 ⑤ 그대로, 판정 재료만 교사·학생으로 나뉨: `prompt_too_long` = 교사 문맥(지역 엔진 `max_model_len` · 끝점 `/v1/models` 의 `max_model_len`) · `think_leak` = 교사 출력에 생각 표지(지금 규칙) **또는 끝점 응답 `reasoning_content` 가 비지 않음** · `too_long` = 교사 출력이 `max_new` 에서 잘림 · `seq_over` = 학생 렌더 · `lang`·`answer_mismatch`·`cites_hidden_context` 그대로.
5. **`srj-2`(k > 1 일 때만)**: 문항마다 k 개를 온도 `sample_temperature`(top_p 1)로 표집 — 씨앗 = `seed`(지역 = vLLM 요청 씨앗 · 끝점 = 요청 `seed`, `n = k`). 표본 번호 순서로 ⑤ 의 채택 검사를 돌려 **처음 통과한 하나**를 채택(여럿이 통과해도 하나 — 기록 집합·꼴이 대조군과 같게). 모두 실패면 처분 사유 = **표본 0 의 첫 실패 사유**(사유 칸 집합 그대로). `meta.selfrw.gen` 에 `samples`·`sample_index`(채택된 번호) — k = 1 이면 칸 없음.
6. **meta**(새 칸은 교사 모드에서만 — 학생 없는 selfrw 바이트 불변): `meta.selfrw.model{name, repo, revision, content_id}` = **교사**(끝점 = `content_id: null` · `revision` 등록부 값 · 새 `served{endpoint_model, max_len}` · `revision_verified: false`) · **새 `meta.selfrw.student{name, content_id}`** · `rule_ref` = `srj-1`(k > 1 이면 `srj-2`) · 나머지 §26.3 ⑥ 그대로(`engine{name: vllm | openai_http | fake, version, batch}`).
   - 조율자 지시의 `meta.teacher` 는 **두지 않음**: 받는 쪽 mix `sft-overlay` 가 요구하는 `selfrw.meta_unchanged`(meta 가 `selfrw`·`task.evidence_span` 밖으로 입력과 같음)가 깨짐 → 교사는 이미 있는 `meta.selfrw.model` 이 적음(이름 = 생성 모델).

### 28.4 시작 전 검사(교사 모드에서 더해지는 것)

| 검사 | 내용 | 실패 이름 |
|---|---|---|
| `inputs.generator_one` | selfrw: 입력 `model` 과 끝점 파라미터 `model` 가운데 정확히 하나 · 끝점이면 `student` 필수 · rewrite·selfgen 은 입력 `model` 필수 | `input_invalid` |
| `params.teacher_mode` | `student` 가 있으면 `mode = rejection` · 엔진 짝(입력 ↔ vllm·fake, 끝점 ↔ openai_http) · 끝점이면 `rewriter*` 없음 · `samples`·`sample_temperature` 짝 | `param_invalid` |
| `model.matches_entry`(가) | 교사 체크포인트 source repo·revision = `rewriter_entry` | `rewriter_not_pair`(지금 이름) |
| `model.output_use_allowed` | 교사의 계열·라이선스(지역 = 체크포인트 선언 · 끝점 = 등록부 항목) | `model_output_not_allowed`(지금 이름) |
| `student.declared` | 학생 체크포인트 `chat_template = from_tokenizer` · 틀 파일 있음 | `model_declaration_missing`(지금 이름) |
| `env.gpu`(가) | 장당 메모리 ≥ 교사 bf16 × 1.3 — 31B 텍스트 몸통 61,394,690,680 바이트 ㉠ → 58,551 MiB × 1.3 = 76,116 MiB < 81,920 MiB(A100 80GB ㉠ nvidia-smi) — 통과(여유 작음: KV 캐시 몇 GB) | `gpu_unavailable` |
| `endpoint.*`(나) | eval.md §44.5 와 같은 다섯(`declared`·`key`·**`local_only`**·`models` — 학습 기록을 이 기계 밖으로 보내지 않음) | 같은 여섯 이름(sftgen 사본 다섯 + `endpoint_not_local`) |

### 28.5 타입 · 검사 · measures · 보고

- `selfrw_jsonl`: record 문자열·요구(`requires`)는 그대로. **`selfrw.generator_single` 의 뜻을 넓힘**(이름 그대로 — mix 가 요구하는 이름): 적용 기록의 `meta.selfrw.model` 이 모두 같고, 입력 `model` 이 있으면 그 content_id 와 같음(지금 뜻) · 끝점이면 `content_id = null`·`name` = 파라미터 `model.name` 이고 부모에 `model` 역할이 없음. 도구 범위 새 검사 **`selfrw.student_single`**(교사 모드 적용 기록의 `meta.selfrw.student.content_id` 가 모두 = 부모 `student`) — types.toml `selfrw_jsonl` checks 목록에는 **구현 회차가 tool.toml postcheck 와 한 커밋으로** 더함(이 회차는 예고 주석만).
- `selfrw_report`(report.json): 교사 모드에서만 칸 **`teacher{mode: local | served, name, student}`**(학생 없는 보고 바이트 불변).
- measure 새 이름 **`respgen.selfrw.teacher`** = `{mode, name, student, samples, served{endpoint_model, calls, resent, latency_ms{p50, p90}} | null}` — 교사 모드가 아니면 null. `respgen.selfrw.rejection` 은 k > 1 일 때만 칸 `accepted_at{<번호>: n}` 이 더해짐(k = 1 바이트 불변).

### 28.6 정체 · 호환 · 실행 시점

- **정체**: 교사 모드 run 의 열쇠 = §26.6 + `student` 입력 content_id + (가) 교사 체크포인트 content_id / (나) 파라미터 `model`(등록부 항목 — 끝점 url·서빙 이름은 기계 값이라 밖, 산출 `served.endpoint_model` 에 기록) + `engine` + (k > 1) `samples`·`sample_temperature`. 규칙 상수 판 사전 `SRJ_CONST_VERSIONS` 에 `srj-2` 를 **k > 1 일 때만** 더함.
- **판 4 그대로(보강 2)**: `[compat] commands` 에 selfrw 가 이미 있음 → **커밋 조건**: ⓐ 가짜 엔진 골든 — 구현 직전 HEAD 의 `git archive` 소스로 rewrite 여섯 · selfgen 넷 · 모드 없는 selfrw 넷 · **학생 없는 rejection**(새 골든 — 표본 6) content_id 를 재고 R-tch 소스가 같음 ⓑ `pmodel status --stage respgen_selfrw_gemma`(·재작성 아홉 몇 개) 전후 낡음 0 ⓒ respgen run 이 도는 동안 커밋 금지(사슬 v36 의 `pick5_rej` 와 겹치지 않게).
- tool.toml: `[[consumes]] model` `required = false`(주석: 「selfrw 끝점 교사만 없음 — 시작 전 검사 inputs.generator_one」) · 새 `[[consumes]] student`(checkpoint_hf · commands = ["selfrw"] · required false · carries_rights false) · selfrw `[[produces]]` 두 개의 parents 에 `model` optional + `student` optional · `[commands.selfrw] network = true`(spine 은 `compute.network_stages` 단계에서만 오프라인 env 를 뺌 — 끝점 교사 단계 하나만 그 목록에) · `[engines.openai_http] image = "pmodel/infer-vllm"`(새 의존 금지) · 오류 여섯(eval §44.5 와 같은 글) · measure 한 이름 · `[parameters]` 생성.
- **표본 먼저**: 교사 run 마다 `--limit 200` → 사람 보고(채택 몫·꼴별·사유별·새/원 길이·원/새 나란히 20 — 대조군 `pick5_rej` 표본과 같은 꼴) → 전체.

### 28.7 규모 · 시간 어림(실측 아님 — 정본은 표본 measure `respgen.wall_seconds` · `respgen.extrapolated_full`)

- 생성 대상 = 답 줄 6,372 ㉡(§26.3 ② — 승인 표본 혼합에서 셈) · 자유 글 3,156 은 생성 없음. k = 1 이면 6,372 생성, k = 4 면 25,488.
- (가) 31B 지역 8 엔진: 장마다 가중치 약 57.2 GiB 를 올리고 남는 KV 몇 GiB(층 60 가운데 미끄럼 창 50 — 창 1,024) → 엔진당 동시 수가 12B 보다 훨씬 적음. 디코드는 가중치 읽기에 묶여 12B 의 약 2.6 배 느림(가중치 바이트 비 61.4 / 23.9 GB ㉠). 어림 k = 1 **약 20~60 분**(+ 엔진 띄우기 장당 61 GB 읽기) · k = 4 약 1.3~4 시간. 대조: 12B 자기 거부 표집 어림 10~20 분(§26.7).
- (나) Qwen 끝점(서빙 = 이 서버 GPU 0~3 · FP8 판 ㉡ `pmodel.toml` 끝점 표 주석): 처리량 근거는 같은 주석의 sftgen 측정 「동시 128 에서 분당 1,015 호출」(D2-0750 — 원문 `pmodel.toml` 을 직접 확인). 프롬프트가 짧고 출력 ≤ 1,024 라 k = 1 **약 10~30 분** 어림 · k = 4 약 0.5~2 시간. 서빙 중에는 GPU 0~3 이 묶여 8장 학습과 겹치지 못함.

### 28.8 레시피(이 회차 — 배선)

- **교사 생성 두 run 은 주석 초안**(레시피 로더가 consumes 역할을 tool.toml 과 대조 ㉠ `recipe._recipe_problems` → 새 역할 `student` 가 tool.toml 에 생기기 전에는 실단계로 못 둠): `respgen_selfrw_gemma` run **`pick5_rej31b`**(입력 mixed·`model` = 31B 반입본·`student`·verifier → `sft-pick5-rej-gemma-4-31b-it`·`sft-pick5-rej-report-gemma-4-31b-it`) · 새 단계 **`respgen_teacher_served_gemma`**(each_model `{list: sft.selfrw.teacher_served, use: generator}` → run id `qwen3-5-122b-a10b` · 산출 `sft-pick5-rej.qwen3-5-122b-a10b`·`sft-pick5-rej-report.qwen3-5-122b-a10b` · `compute.network_stages` 에 더함 — 우리 끝점 생성 단계 상시 승인). config 잎(`sft.selfrw.teacher_local`·`teacher_served`·`teacher_samples`·`teacher_temperature`)도 주석 제안 — R-tch 커밋과 함께 실키·주석 풂(조율자).
- **하류는 실단계**(지금 도구로 돎 — 입력 승인 전 「막힘」): `mix_sft_overlay_it5` run **`rej31b_rp10`**·**`rejqwen_rp10`**(rej_rp10 과 swap 만 다름 — 같은 base·되새김 다섯(학생 자기 생성)·경계 재료·잎) → `sft_pilot5_it_srw_gemma_lora` run **`it_rej31b`**·**`it_rejqwen`**(it_rej 와 자료만 다름) → `ev_sft_pilot5_it_srw_gemma` run `it_rej31b_{tune, watch_*}`·`it_rejqwen_{tune, watch_*}` 열. 기존 run 의 입력·파라미터·열쇠 불변(새 run·새 산출 이름).
- 견줌: 대조군 = `it_rej_*`(12B 자기 거부 표집 + 되새김 10% — 같은 표본·되새김·학습 설정) · 원 혼합 `it_*` · 교사 능력 기준점 = `ev-ref-upper-*-gemma-4-31b-it`(eval.md §43.2) · `ev-ref-served-*.qwen3-5-122b-a10b`(eval.md §44).

### 28.9 구현 회차 R-tch(tool-builder respgen — 명세 한 단락)

`params`: `SelfrwParams` 에 `samples: int | None = None`·`sample_temperature: float | None = None`(null·1 이면 본문에서 빠짐 — `body_for`), `engine` 에 `openai_http`, `model` 이 등록부 항목 꼴(`name`·`use`)도 받게(끝점일 때만), `RespgenAllParams` 표 · `toolspec --write`. `checks`: 28.4 일곱 항목(끝점 검사는 eval §44 와 같은 사본 — sftgen `gencore` 의 끝점 확인을 사본으로) · 학생 없는 경로는 지금 그대로. `selfrun`: 학생 입력이 있으면 렌더·생성은 교사(지역 = 교사 체크포인트로 엔진 · 끝점 = 새 엔진 모듈 `engines/openai_http.py` — 요청 꼴 28.3 ②, 전송 재요청 ≤ 3·연속 실패 20 → `endpoint_unavailable`·401/403 → `endpoint_auth_failed`), `seq_over`·`len_tokens` 는 학생 토크나이저·틀, meta·report·measure 는 28.3 ⑥·28.5, k > 1 이면 `srj-2`. `selfchecks`: `selfrw.generator_single` 넓힌 뜻 · 새 `selfrw.student_single`. `tool.toml`: 28.6. types.toml `selfrw_jsonl` checks 에 `selfrw.student_single`(같은 커밋). **시험**(test-engineer 분리): ⓐ 가짜 지역 교사(학생과 다른 가짜 체크포인트) — 채택 기록의 `meta.selfrw.model` = 교사·`student` = 학생 · `seq_over` 가 학생 토크나이저로 셈(교사 토크나이저와 길이가 다르게 만든 fixture) ⓑ 가짜 끝점(로컬 HTTP 대역) — 요청 messages = 사용자 턴 바이트 · `chat_template_kwargs` 전달 · `reasoning_content` → `think_leak` · 429 재요청 · 401 → `endpoint_auth_failed` · 바깥 url → `endpoint_not_local` ⓒ k = 4 — 처음 통과한 번호 채택·모두 실패면 표본 0 의 사유 · k = 1 과 null 의 산출 바이트 같음 ⓓ mix `sft-overlay` 가 두 교사 산출을 swap 으로 받아 통과(요구 다섯 — 끝점 산출은 부모 `model` 없음) ⓔ 학생 없는 rejection·rewrite·selfgen 골든(28.6 ⓐ)·음성 대조(사본에서 학생 없는 보고에 `teacher` 칸을 넣으면 content_id 가 갈림) ⓕ status 전후 낡음 0. 어림 1~1.5 실작업일. 영향받는 도구: respgen(코드) · types.toml(검사 이름 하나 · 주석) · mix·sft·eval(코드 없음).

### 28.10 사람이 정할 값(열린 결정 Q2-251 — 추천과 이유)

① 표집 수 k(교사 두 갈래) — **추천 1(탐욕 1회 = 대조군 `it_rej` 와 같은 처방)**: 비교가 「응답을 쓴 모델」 하나만 다르게 됨. 4 를 고르면 대조군도 k = 4 로 다시 돌려야 깨끗한 비교(아니면 채택 몫 차이가 교사 능력인지 표집 수인지 못 가름) — 온도도 함께 정함(추천 1.0 — Gemma `generation_config.json` 기본 ㉠). ② 되새김 응답을 쓰는 모델 — **추천 학생 자신 유지**(지금 selfgen 다섯 그대로 — 교사 되새김은 selfgen 에 교사 모드가 없어 도구 회차가 더 필요하고 변수가 둘이 됨). ③ D2-0050 ③ 「증류는 지금 고려하지 않음(`sft.distill: off`)」과의 관계 — **추천: D2-0947 을 「파일럿 비교 범위에서 그 보류를 푼 것」으로 읽고, 본 run(17만 전체)에 교사 응답을 쓸지는 비교 결과 뒤 따로 결정**. 교사 틀(교사 틀로 생성·기록은 학생 규약)은 설계 범위로 닫음(28.3 ②).

### 28.11 폐포 검사

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 새 measure 는 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | mix `sft-overlay` swap 요구(`selfrw.*` 다섯 · `split.*` · `record.lineage`) ⊆ `selfrw_jsonl` checks — 이름 그대로(`generator_single` 은 뜻만 넓힘) · 생산자 = (respgen, selfrw) 그대로 |
| ③ 단계 그래프 | mix `sft-pick` → respgen `selfrw`(교사 — 지역 ckpt import 31B / 끝점) → mix `sft-overlay` ← respgen `selfgen` ×5 → sft `train` → eval `evaluate` ×5 · ckpt fetch → import(31B) → respgen·eval — 교사 생성 두 run 만 주석(R-tch 대기), 나머지 실단계 |

## 29. 구현 기록 R-tch — `selfrw mode rejection` 의 교사(2026-12-03 — tool-builder · 계약 §28 · 장부 D2-0947·0950 · 계약 본문 §28 은 바꾸지 않음)

- **구현한 것**(§28.9): `params` — `ServedModel`(등록부 항목 + `name`·`use`) · `SelfrwParams.model` = `ArtRef | ServedModel | None`(기본 None) · `rewriter`·`rewriter_entry` 기본 None(값을 주면 dump 가 같음) · 맨 끝 새 칸 `student`·`samples`(≥ 1)·`sample_temperature`(> 0) · `engine` 에 `openai_http` · 합집합 모델 같은 칸(`toolspec --write`). `selfrun.body_for` 가 `student`·`sample_temperature` 의 null 과 `samples` 의 null·1 을 본문에서 뺌. 새 모듈 `served.py`(표준 라이브러리 urllib 만 — 새 의존 없음, eval 과 **같은 바이트의 사본**): 끝점 표 env 읽기 · 시작 전 검사 다섯 · 요청 몸통(§28.3 ②) · 전송(프록시 무시 · 429·5xx·연결 오류 재요청 ≤ 3, 대기 2·4·8 초 · 연속 실패 20 → `endpoint_unavailable` · 401/403 → `endpoint_auth_failed` · 400 문맥 초과 → 그 문항 `prompt_too_long`). `selfrun`: `TeacherPair`(지역 교사 — 렌더·생성·문맥은 교사 엔진, `count_many`·`chat_lens` 는 학생 토크나이저) · `ServedTeacher`(끝점 교사 — 덩이 안 동시 요청 min(batch, 끝점 max_concurrency)) · `srw_work` 가 엔진 꼴로 생성 길을 가르고 k > 1 이면 덩이 줄에 `samples` 목록 · 채택은 표본 번호 순 처음 통과(seq_over 까지) · 모두 실패면 표본 0 의 사유 · meta `student`·`gen.samples·sample_index`·`rule_ref srj-2` · 끝점 교사 meta.model(`content_id null` · `served{endpoint_model, max_len}` · `revision_verified false`) · 부모 [mixed, model?, student?] · 보고 `teacher{mode, name, student}` · measure `respgen.selfrw.teacher` · `rejection.accepted_at`(k > 1). `engines/vllm.py`: 작업 프로세스 `tokenizer_only` 길(vLLM·torch 를 띄우지 않음 — 학생 토크나이저 `StudentTokenizer`) · `generate_ids_n`(n·온도 — k = 1 요청 글은 그대로). `engines/fake.py`: `generate_ids_n`(손잡이 값이 목록이면 표본마다) · `FakeStudent`(토큰 = UTF-8 바이트 — 가짜 교사의 글자 셈과 일부러 다름). `selfchecks`: `inputs.generator_one` · `params.teacher_mode`(끝점 항목 kind·thinking·chat_template_kwargs · 생각 끄기 = template_kwarg 이고 kwargs[off_value] == false) · `model.matches_entry`(지역 교사) · `model.output_use_allowed`(끝점 = 등록부 계열·라이선스·repo) · `student.declared` · `endpoint.*` · 종료 검사 `selfrw.generator_single` 뜻 넓힘 · 새 `selfrw.student_single` · meta 칸 집합·rule_ref·gen 칸을 교사·k 에 맞춤. `checks.env_findings`: 끝점 교사는 GPU 를 보지 않고 학생 토크나이저 작업 프로세스 몫으로 잠금 판·이름공간만. `tool.toml`: 머리 주석 · `[commands.selfrw] network = true` · `[engines.openai_http]` · consumes `model` required false · 새 consumes `student` · selfrw 산출 부모 model·student optional · postcheck `selfrw.student_single` · 시작 전 항목 아홉 · 오류 여섯 · measure 한 줄 · `[compat]` 주석 ④.
- **types.toml(임시 추가 — contract-designer 확인 요청)**: `selfrw_jsonl` checks 에 `selfrw.student_single` 한 줄(§28.5 「구현 회차가 tool.toml postcheck 와 한 커밋으로」를 따름 — 계약 시험 `postcheck_coverage` 가 tool.toml 의 이 이름을 types checks 나 check_prefixes 에서 찾기 때문). 주석에 「contract-designer 확인 대기」를 적음.
- **설계 범위 안의 결정**(장부 기록 요청): (가) 끝점 교사의 `prompt_too_long` 은 끝점이 돌려주는 HTTP 400(문맥 길이 초과 글)로 판정 — 교사 토크나이저가 이 기계에 없어 미리 셀 수 없음(지역 교사는 지금처럼 렌더 토큰 + max_new > 문맥). 그 밖 4xx 는 요청 꼴 오류로 `endpoint_unavailable`(멈춤) (나) 요청 하나가 재요청 셋을 다 쓰면 그 자리에서 `endpoint_unavailable`(끝 코드 1 — 다 쓴 덩이는 부분 산출에 남아 같은 명령이 이어 받음). v1 처럼 실패를 빈 응답(→ 원 응답 유지)으로 바꾸지 않음 (다) k > 1 의 사유·잘림·생각 셈은 「정한 표본」(채택 표본, 없으면 표본 0) 하나로 셈 — 장부 칸 꼴이 k = 1 과 같게 (라) `meta.selfrw.student.name` = 학생 체크포인트 **산출 이름**(등록부 이름은 파라미터에 없음) (마) 끝점 교사 measure `served.calls` = 보낸 문항 요청 수(문맥 초과 400 포함 — n = k 라 문항당 하나), `resent` = 재요청 수, 지연 = 마지막 시도 (바) 학생 토크나이저 가짜 손잡이 `PMODEL_RESPGEN_FAKE_STUDENT=1`(실엔진 교사 run 시험 전용 — 엔진 판 사전에 `student` 칸이 붙어 열쇠가 갈림, 시작 전 검사의 잠금 판·이름공간 검사를 건너뜀) (사) 끝점 표 env 에 등록부 이름이 없어 `endpoint.declared` 의 「이름 = model.name」은 spine 이 그 이름의 env 만 넘기는 것으로 갈음.
- **계약과 다를 수 있는 점**(contract-designer — 고르지 않음): ① 오류 `endpoint_not_local` 의 recovery 글은 §28.6 「eval §44.5 와 같은 글」을 글자대로 따라 「평가 문항은 이 기계 밖으로…」라고 적힘 — respgen 에서는 「학습 기록」이 맞는 말. 선택지 (a) 두 도구 글을 「기록·문항은」으로 함께 바꿈 (b) 도구마다 글을 다르게 (c) 그대로 ② §28.4 `endpoint.declared` 의 「프록시 환경 변수 없음」은 `endpoint_unavailable` 로 냄(sftgen 오류 글 「또는 프록시 환경 변수가 있습니다」와 맞춤) — 이 도구는 프록시를 따르지 않으므로 막지 않아도 됨. 선택지 (a) 그대로 (b) 경고만 (c) 검사 뺌 ③ 레시피의 교사 run 두 개·config 잎 넷·`compute.network_stages` 는 이 회차가 건드리지 않음(조율자 — §28.8).
- **호환 증거**(§28.6 ⓐ ㉠): `tests/compat_golden.py --selfrj` — R-tch 직전 HEAD(011bf68) `git archive` 소스로 학생 없는 rejection(전체 / 표본 6 — 손잡이 SRJ_KNOBS) 산출 기록·보고 content_id 넷을 재고(두 번 같음) 이 소스가 같은 넷(`tests/test_tch.py::test_rejection_no_student_bytes_same_as_head`). `samples = 1` 을 명시해도 같은 값(표본). 음성 대조: 사본에서 본문의 `samples` 빼기를 지우면 표본 content_id 가 갈림(시험). rewrite 여섯 · selfgen 넷 · 모드 없는 selfrw 넷 기존 골든 그대로(`test_srw_compat.py`·`test_srj.py`).
- **시험**(㉠ 2026-12-03): respgen 207 통과 · 2 건너뜀(새 `tests/test_tch.py` 9 — 골든·음성·samples 1 = null · 지역 교사 meta·부모·학생 길이(seq_over 가 학생 바이트 셈으로 걸리고 자기 run 은 같은 seq_len 에서 통과) · 사후 검사 음성 둘(student_single · 학생 없는 보고의 teacher 칸) · k = 4(처음 통과 번호·표본 0 사유·accepted_at) · 시작 전 검사 음성 일곱 · 끝점 교사 종단(요청 messages = 사용자 턴 바이트 · chat_template_kwargs · 인증 머리 · reasoning_content → think_leak · 400 → prompt_too_long · 429 재요청 1 · 부모에 model 없음 · 산출에 url·키 글자 없음) · 끝점 시작 전 음성 여섯(401 · 이름 다름 · 바깥 주소 — 끝점에 요청 0 · 키 없음 · rewriter 줌 · student 없음 · 끝점 표 없음)). 계약 시험·mix sft-overlay 받기(두 교사 산출 — 끝점 산출은 부모 model 없음)·지역 교사 재개 시험은 test-engineer 몫.
- **실엔진에서 아직 재지 않은 것**: 학생 토크나이저 작업 프로세스(`tokenizer_only` — transformers 만 import)와 vLLM `generate_ids_n`(n > 1)은 GPU·실 체크포인트 없이 시험하지 못함 — 표본 run(`--limit 200`) 때 처음 돎.
- **v1 에서 가져온 것/버린 것**(D2-0054 — v1 `tools/harness/generation.py` `OpenAIChatGen` ㉠): 가져옴 — 사용자 턴 하나를 user 메시지로 · `chat_template_kwargs` 를 등록부 값 그대로 보내고 다른 칸이 덮지 못하게(v1 D-0806: `**extra_body` 가 통째로 덮어 `enable_thinking` 이 조용히 사라짐 → 예약 칸 거부) · 생각 칸(`reasoning`)으로 간 출력을 따로 셈(v1 D-0780 → 여기서는 `think_leak`). 버림 — 전송 실패를 None(추출 실패·오답)으로 섞기(→ 멈춤·재개) · 환경의 프록시를 따르는 `urlopen`(→ 프록시 무시) · 끝점 주소 제한 없음(→ `endpoint.local_only`).

## 30. 배선 회차 TCH-w — 교사 run 둘 실단계 · 끝 토큰 확인(2026-12-03 — contract-designer · R-tch 병합 D2-0952 뒤 · 계약 본문 §28 은 바꾸지 않음)

- **풀린 것**: 레시피 `respgen_selfrw_gemma` run `pick5_rej31b`(지역 교사 `model-ckpt.gemma-4-31b-it@gate_passed` · 학생 `model-ckpt.gemma-4-12b-it@gate_passed`) · 단계 `respgen_teacher_served_gemma`(each_model — run id `qwen3-5-122b-a10b`, 산출 `sft-pick5-rej.qwen3-5-122b-a10b`) · config `sft.selfrw` 교사 잎 넷 실키(`teacher_samples`·`teacher_temperature` = null — Q2-251 ① 닫힘 「한 번」) · `compute.network_stages` 에 끝점 교사 단계(지역 교사 단계는 망을 쓰지 않아 넣지 않음) · 흐름 research. 끝점 교사 run 은 `enabled_by: eval.generation.served_ready`(끝점 채점 다섯과 같은 서빙 창 스위치 — 배포 값 false, 창 절차는 `config/eval.yaml` 주석). 파라미터 검증 ㉠: 두 run 의 계획 params 를 `SelfrwParams` 로 직접 검증 통과(끝점 = `ServedModel` · `samples`·`sample_temperature` null).
- **types.toml `selfrw.student_single`**: R-tch 가 임시로 더한 한 줄을 확인 — 생산자 자기 검사로 checks 에 둠 · 받는 쪽(mix `sft-overlay`) 요구에는 넣지 않음(학생이 누구인지는 생산자 사실) · record 문자열·requires 그대로라 판 올림 없음. 주석의 「확인 대기」를 지움.
- **31B 반입본의 생성 설정 없음 · eos 하나(D2-0951 주의) → 문제 없음 ㉠**: respgen 지역 엔진(`engines/vllm.py` `turn_end_stop` — eval `vllmgen` 의 사본)은 반입 체크포인트에 `generation_config.json` 이 없다는 전제로, **생성하는 엔진의 채팅 틀**을 [user, assistant(표지)] 로 그려 assistant 뒤 첫 특수 토큰을 멈춤 토큰으로 더한다(토크나이저 eos 와 다를 때만). 교사 모드의 렌더·생성은 교사 엔진이 하고 31B 의 틀·특수 토큰은 12B-it 와 같음 ㉡ D2-0951 → 멈춤 = `<eos>`(1) + `<turn|>`(106). eval `ev_ref_upper_gemma`(31B 기준점)도 같은 함수(eval.md §40). 확인 자리: 표본 산출의 엔진 기록 `turn_end_stop{token: "<turn|>", id: 106}`(respgen) · measure `eval.determinism.turn_end_stop`(eval) — 표본 보고 때 조율자가 봄. 끝점 교사(Qwen)는 서버 쪽 생성 설정이라 해당 없음.

## 31. 구현 기록 RG-ctx — 지역 vLLM 엔진 문맥 상한 파라미터 `engine_max_model_len`(2026-12-03 — tool-builder · 장부 D2-0960 · 계약 본문 §28 은 바꾸지 않음 — **계약 보완 요청**: 아래 31.2 의 뜻·거부 조건을 contract-designer 가 §28.2 표에 확정)

### 31.1 사고 경위(㉠ 원문 확인)

`pmodel run respgen_selfrw_gemma --run pick5_rej31b --limit 200`(교사 `gemma-4-31b-it`, 지역 vLLM)이 엔진 적재에서 멈춤 — `output/_runs/respgen_selfrw_gemma/pick5_rej31b/attempt_001/stdout.log`: 「To serve at least one request with the model's max seq len (262144), (33.29 GiB KV cache is needed, which is larger than the available KV cache memory (11.84 GiB)」. 원인: 작업 프로세스의 `vllm.LLM(...)` 에 문맥 상한을 주지 않아 모델 config 의 262,144 를 그대로 씀 → 31B bf16 가중치(약 58GB)를 올린 장에 남는 KV 로는 요청 하나도 못 받음. 12B 는 가중치가 작아 같은 경로로 통과했음(그래서 지금까지 드러나지 않음).

### 31.2 파라미터(계약 보완 요청 — §28.2 표에 한 줄)

| 이름 | 꼴 | 뜻 |
|---|---|---|
| **`engine_max_model_len`**(새 · selfrw·selfgen · 선택) | int ≥ 1 · null | 지역 vLLM 엔진의 문맥 상한(`vllm.LLM(max_model_len=값)`). **null = 모델 config 값 그대로 — resolved params 본문에서 빠지고 엔진 init 요청에도 칸이 없음**(기존 run 의 열쇠·바이트 불변). 주면 실제 엔진 값(`max_model_len()`)이 이 값이 되어 프롬프트 상한(규칙 rw-ctx-1 · selfrw `prompt_too_long` · selfgen 길이 상한 = 이 값 − 출력 상한)도 줄어듦(의도). ← config `sft.selfrw.teacher_max_model_len`(31B 교사 run `pick5_rej31b` 만) |

- **시작 전 거부**(`params.schema` · `param_invalid` — 새 검사 이름 없음): ① selfrw 에서 값 < `seq_len + max_new`(학습 렌더 상한만 한 프롬프트와 출력 상한을 함께 담지 못함 — 둘 중 하나가 비어 있으면 `params.values_present` 가 먼저 거부하므로 셈하지 않음) ② selfgen 에서 값 < 출력 상한 `SG_MAX_NEW_V1`(1,024) + 1 ③ 끝점 교사(`engine = openai_http`) — 서빙 쪽 문맥(끝점 표 `max_len`)을 쓰므로 받지 않음. rewrite(판 2 고정)는 받지 않음(`params.command_fit`).
- 가짜 엔진: 값을 주면 가짜 문맥 상한이 그 값(손잡이 `*max_model_len` 보다 앞섬 — 손잡이는 가짜 「모델 config」 자리).

### 31.3 바뀐 것

`params`(SelfrwParams·SelfgenParams·RespgenAllParams 맨 끝 칸 · `toolspec --write`) · `selfchecks.ctx_findings`(위 거부 셋) · `selfrun.body_for`(null 빼기) · `selfrun._make_generator`(가짜·vLLM 엔진에 전달) · `engines/vllm.py`(`VllmEngine(max_model_len=)` → init 요청 칸 · 작업 프로세스 `vllm.LLM(..., **ctx_kwargs(req))` — 기존 인자 일곱 그대로) · `engines/fake.py` · `tool.toml`([parameters] 생성 · [compat] 주석 ⑤) · config `sft.selfrw.teacher_max_model_len: 32768` · 레시피 `pick5_rej31b` 의 `params_from_config` 한 줄(끝점 교사 run 은 넣지 않음) · pmodel-testing `test_p1_close_te.py` READ_NEW_KEYS 한 줄(아래 31.5 ①).

### 31.4 증거(㉠ 2026-12-03, CPU)

- 시험: respgen 220 통과 · 2 건너뜀(새 `tests/test_rg_ctx.py` 13 — 인자 없음 → `ctx_kwargs` 빈 사전·init 요청 칸 집합이 판 2 그대로 · 있음 → init 요청과 `vllm.LLM` 인자로 전달 · 작업 프로세스 `vllm.LLM` 부름의 인자 글이 기존 일곱 + `**ctx_kwargs(req)` · 본문 null 빼기 · 세 모델 맨 끝 칸 · 거부 셋과 경계값(9,216 통과 / 9,215 거부) · rewrite 거부 · 가짜 종단: 값 128(seq_len 64 + max_new 64)이면 `prompt_too_long` > 0, 없으면 0). pmodel-testing 배선·계약 시험(cf1 · rw_mix · exam · drop_reason · 도구 계약 넷) 통과.
- **골든**: 기존 골든 시험(rewrite 여섯 · selfgen 넷 · 모드 없는 selfrw 넷 · 학생 없는 rejection 넷 — `test_srw_compat`·`test_srj`·`test_tch`)이 그대로 통과. **음성 대조**: 본문의 null 빼기를 끊으면 다섯이 깨짐(selfgen · selfrw 모드 없음 둘 · rejection 둘) / 가짜 엔진 전달을 끊으면 종단 시험이 깨짐 — 둘 다 되돌림.
- **계획 대조**: RG-ctx 직전 HEAD(51b9418) `git archive` 사본과 이 소스에서 레시피 respgen run 18 의 계획 params 가 `pick5_rej31b` 의 `engine_max_model_len: 32768` 하나만 다름(run_key·base_key 는 소스 지문이 들어 모두 바뀜 — [compat] 이 끝난 산출을 덮음). `pmodel status --stage` 여섯(selfrw·selfgen·재작성 셋·끝점 교사) 전후 JSON 바이트 같음 — pick5·pick5_rej 표본 판·selfgen 다섯 결정 대기·재작성 셋 끝남 그대로, 낡음 0.
- 32,768 의 KV 어림(㉠ 로그 숫자로 셈 — 길이에 비례한다는 가정): 262,144 → 33.29 GiB 이므로 32,768 → 약 4.2 GiB < 남는 11.84 GiB. 실엔진 적재는 GPU 회차(조율자)에서 처음 확인.

### 31.5 설계 범위 안의 결정 · 남은 물음

- **결정(장부 기록 요청)**: (가) 거부는 새 검사 이름 없이 `params.schema` 로(파라미터 짝 검사 — rejection 의 facts_keep_min 거부와 같은 자리) (나) selfgen 은 `seq_len` 을 받지 않으므로 하한 = 출력 상한 + 1 (다) 가짜 엔진은 파라미터가 손잡이보다 앞섬 (라) 엔진 기록(engine.json·보고 engine 칸)에는 새 칸을 넣지 않음 — 값은 resolved params 에 있고, 실제 엔진 값은 rw-ctx 기록의 `max_model_len` 이 이미 적음.
- **조율자 지시와 다르게 한 곳 둘**: ① pmodel-testing cf1 은 `NEW_KEYS_SINCE_BASE` 가 아니라 `READ_NEW_KEYS` 에 더함 — `sft.selfrw` 가 이미 선언 집합에서 한 키로 접혀 있어 잎을 따로 더하면 접기 규칙(정렬 앞 키 우선) 때문에 「선언했는데 안 더해짐」으로 실패함. `READ_NEW_KEYS` 는 「레시피 run 이 실제로 읽음」을 감시 ② respgen tool.toml 에는 `[config_reads]` 절이 없음(mix 만의 설정 읽기 장치 — 사본 `configreads.py`·`toolspec --check` 대조가 있어야 뜻이 있음). 이 회차는 새 절을 만들지 않고 파라미터 doc 에 config 잎을 적음(samples·sample_temperature 와 같은 방식).
- **계약 질문(contract-designer — 고르지 않음)**: ① 31.2 표를 §28.2 에 올릴지 ② selfgen 도 학습 렌더 상한을 받아 `seq_len + 출력 상한` 하한을 같게 할지 (a) 지금대로 출력 상한 + 1 (b) selfgen 에 seq_len 파라미터를 더함 (c) selfgen 에서는 이 파라미터를 받지 않음 ③ 12B run(pick5·pick5_rej·selfgen 다섯)에도 상한을 줄지 — 주면 열쇠가 바뀌어 표본 판이 낡음(지금은 주지 않음이 맞다고 봄 — 12B 는 통과함).
- **v1 에서 가져온 것/버린 것**(D2-0054 — v1 `tools/harness/serve_local.py`·`tools/serve_checkpoint.py` ㉠): 가져옴 — 문맥 상한을 엔진에 늘 명시하고 값의 정본을 설정에 둠(v1 `pipeline/config.yaml#serving.max_model_len`). 버림 — 코드 안 숨은 기본값(16,384·12,288 대체값) → 여기는 null = 모델 config 값, 값은 config 잎 하나.

### 31.9 사람 결정(2026-12-04, D2-0983) — 끝점 교사의 `endpoint.local_only` 검사 폐지
eval.md §44.9 와 같음: 반출 금지는 GitHub 저장소의 뜻 → 외부 끝점 교사(`openai_http`) 호출 허용. `served.py` 의 지역 전용 검사 제거, `test_tch.py` 의 바깥 주소 거부 경우 제거. 첫 적용: Qwen3.5-122B-A10B-FP8 외부 끝점(117.17.185.219)으로 `respgen_teacher_served_gemma` 표본 200·전체, `ev_ref_served_*` 다섯.

## 32. 판 4 보강 3 문안 — `selfrw` 의 모드 `rejection_rewrite`: 교사 응답 전량 덮기(거부 표집 → 못 맞힌 답 줄 기록은 정답을 주고 다시 쓰기 → 자유 글은 사실 보존 재작성)(계약 문안 2026-12-04 · contract-designer · 사람 결정 D2-0988 ① — 구현 회차 R-srjr 대기)

> 근거: D2-0988 ①(지금 9,528 기록을 31B 응답으로 전량 덮은 파일럿 — 거부 표집에서 틀린 문항은 정답을 주고 다시 쓰게(풀이 포함), 서술형은 사실 보존 재작성) · D2-0987(31B 거부 표집 파일럿 59.5 · 망각 0 — 답 줄 6,372 가운데 교사 응답 3,201 ㉡ 측정 `respgen.selfrw.rejection.accepted`) · §22(selfrw) · §24·§25(srw-prompt-2 · 숨은 근거 인용 거름) · §26·§27(거부 표집 srj-1) · §28~§31(교사 · 문맥 상한) · D2-0048 · D2-0049. 이 절이 §22·§24·§26·§28 과 겹치면 **`mode = rejection_rewrite` 일 때만** 이 절이 이김 — 다른 모드·모드 없는 selfrw 의 규칙·바이트는 그대로. 수치 ㉠ = 이 회차가 승인 산출의 `measures.json` 을 `python3 -I` 로 읽음.

### 32.1 처분 결정 — 새 모드 하나(run 하나)로 한다

| 안 | 계약에서 생기는 것 | 판단 |
|---|---|---|
| (가) `on_fail` 에 새 값(`rewrite_with_answer`) | `on_fail` 은 「검증 실패의 **마지막** 처분」이다. 2차 재작성도 실패할 수 있으므로 그 뒤의 마지막 처분(원 응답 유지 / 뺌)이 여전히 필요해 값 하나가 두 뜻(「다시 쓰기」 + 「그래도 안 되면?」)을 품게 된다. 자유 글은 실패가 아닌데 그 처리도 `on_fail` 이 고르게 된다. 그리고 잎 `sft.selfrw.on_fail` 은 run 넷(pick5 · pick5_rej · pick5_rej31b · 끝점 교사)이 함께 읽어 값을 바꿀 수 없다 — 어차피 새 잎이 필요 | 버림 |
| (나) run 둘 — 거부 표집 산출(`selfrw_jsonl`)을 입력으로 받는 2차 재작성 run | ㉠ selfrw 는 `mixed`(`mixed_training_jsonl` · 생산자 mix)만 받고 `inputs.mixed_not_selfrw` 가 이미 자기 재작성된 기록을 거부한다 → 새 입력 역할 + 그 검사 완화 + 앞 run 과의 대조 다섯(같은 mixed · 같은 교사 · mode rejection · 표본 아님 · keep_original)이 생김. ㉡ 한 산출 안에 두 생성 run 의 기록이 섞여(앞 run 의 `meta.selfrw` 를 물려받은 기록 + 새로 쓴 기록) 계보가 같은 기록을 respgen 에 두 번 지나가게 하고 `rule_ref` 한 판 규칙이 깨짐. ㉢ 저장소를 내려받은 사람이 두 run 순서를 알아야 재현. 이득은 1차 재계산 하나(㉠ `pick5_rej31b` 벽시계 1,414 초 — 6 엔진) | 버림 |
| **(다) `mode` 에 새 값 `rejection_rewrite`** | `mode` 는 이미 「생성 절차와 받는 파라미터·입력」을 가르는 자리다(rejection 은 `facts_keep_min`·`evidence` 를 받지 않고, rewrite 는 받음). 새 모드는 한 run 안에서 1차(= `srj-1` 그대로) → 2차(= `srw-3` 그대로)를 돌리고 마지막 처분은 지금 `on_fail` 잎(keep_original) 그대로 읽음. 새 입력 역할·새 닫힌 목록 값·새 오류 이름 없음 | **채택** |

- 1차를 다시 돌리는 비용은 약 24 분(위 ㉠)이고, 1차의 덩이·배치 구성을 `mode = rejection` 과 같게 두면(32.3 ②) 엔진의 배치 불변 모드(㉠ `pick5_rej31b` 측정 `respgen.engine.batch_invariant = true`)에서 `pick5_rej31b` 의 채택 3,201 과 같은 글이 나올 것으로 기대한다 — 재현 대조 재료(32.6 ③ — 판정 아님).

### 32.2 파라미터 · 입력(`mode = rejection_rewrite` 에서 달라지는 것만)

| 이름 | 꼴 | 출처(config — 배선) | 이 모드에서 |
|---|---|---|---|
| `mode` | `rewrite` \| `rejection` \| **`rejection_rewrite`**(새 값) | `sft.selfrw.fill_mode`(새 잎 · 값 `rejection_rewrite` — 갈래 정의 값, 사람 값 아님 · `rejection_mode` 와 같은 꼴) | 본문에 있음(기본값 아님) |
| `facts_keep_min` | §22.7 | `sft.selfrw.facts_keep_min`(있는 잎 — 1.0) | **필수**(자유 글 2차 — `params.values_present`) |
| 입력 `evidence` | §22.3 | `prep/law-clean@approved`(pick5 와 같음) | **받음**(답 줄 2차의 조 글 — `evidence.covers` 가 답 줄 기록의 지문 없는 조문 과제 전부를 봄: 어느 기록이 1차에서 떨어질지 미리 모르므로) |
| 입력 `student` | §28.2 | 지시 출발 12B | 선택 — 있으면 교사 모드(§28: 생성 = 교사 틀 · 길이·`seq_over` = 학생), 없으면 자기 생성(짝 검사 `model.is_pair`). 이번 run 은 교사 |
| `samples` · `sample_temperature` | §28.2 | (주지 않음) | **null·1 만** — k > 1 이면 `param_invalid`(「rejection_rewrite 는 표집 1회만입니다 — k > 1 은 이 판 밖」). 1차 여러 표집과 2차의 관계(표본 0 의 실패 사유로 2차?)를 정하지 않은 채 열지 않음 |
| `engine` | §28.2 | — | `vllm`(지역 교사·자기) · `openai_http`(끝점 교사 — 같은 길, 생성 함수만 다름) · `fake` |
| `engine_max_model_len` | §31.2 | `sft.selfrw.teacher_max_model_len`(10,240) | 같은 거부 규칙(≥ `seq_len + max_new`) — 2차 프롬프트가 1차보다 길어 `prompt_too_long` 이 늘 수 있음(셈은 measure) |
| 나머지 | §26.2 · §28.2 그대로 | 같은 잎 | 같음(`max_new` · `on_fail` · `seq_len` · `batch` · `seed` · `rewriter*` · `prohibited_models` · `num_engines`) |

### 32.3 절차(규칙 판 `srjr-1`, 계약 상수)

1. **가르기**: §22.4 ① `srw-split-1` 그대로. 시스템 턴·다턴 → 생성 없이 `multi_turn`(원 응답 유지 — 2차 대상 아님).
2. **1차 — 거부 표집**(답 줄 기록만): §26.3 ③~⑤ 와 **바이트까지 같은 일** — 프롬프트 `srj-prompt-1`(사용자 턴 그대로) · 렌더·생성(§28.3 ② 교사 틀 / 자기 틀) · 채택 `accept_rejection` 순서. **덩이 안 1차 생성 대상 = 그 덩이의 답 줄 기록(id 순), `batch` 단위로 묶음** — `mode = rejection` 이 같은 덩이에서 만드는 배치와 같은 구성(1차 글이 rejection run 과 같게). 통과 → 경로 **`teacher_correct`**.
3. **2차 — 정답 제시 재작성**: 1차가 끝난 덩이에서, (ⓐ) **1차가 채택하지 않은 답 줄 기록 전부**(사유 무관 — `answer_mismatch` · `no_answer_line` · `too_long` · `cites_hidden_context` · `prompt_too_long` · `lang` · `seq_over` …) 와 (ⓑ) **자유 글 기록 전부**를 id 순으로 모아 `batch` 단위로 생성한다(덩이 단위 이어 받기 §22.4 ④ 그대로 — 덩이 파일은 두 차가 다 끝난 뒤 씀).
   - (ⓐ) 답 줄: 프롬프트 = `srw-prompt-2` 답 줄 꼴(§24.2 — `[문제]` 사용자 턴 · `[정답]` 지금 답 줄의 답 · `[참고 풀이]` 지금 응답에서 답 줄을 뺀 글(비면 `SRW_REFERENCE_NONE`) · `[근거]` §6 ② 우선순위 · 근거 종류별 숨은 근거 문장). 채택 = `srw-3` 답 줄 가지(§22.4 ⑤ + §24.3 — `think_leak` → `too_long` → `empty` → `no_answer_line` → `answer_mismatch` → `cites_hidden_context` → `lang` → `seq_over`). 통과하면 마지막 줄을 **지금 답 줄 바이트 그대로** → 경로 **`rewritten_with_answer`**.
   - (ⓑ) 자유 글: 프롬프트 = `srw-prompt-2` 자유 글 꼴. 채택 = `srw-3` 자유 글 가지(`facts_lost`(`srw-facts-1` · `facts_keep_min`) → `cites_hidden_context` → `lang` → `seq_over`) → 경로 **`facts_rewrite`**.
   - 생성 조건은 1차와 같다(같은 생성 모델·틀 · 생각 끔 · 탐욕 · `seed` · `max_new` · `seq_over` 는 학생 렌더). 새 조문 인용은 §22.4 ⑤ 처럼 보고만.
4. **마지막 처분**: 2차 실패 → `on_fail`(지금 `keep_original` — 원 응답 유지 · 사유 = **2차에서 처음 걸린 사유**) | `drop`(그 기록을 냄 장부에만). 1차·2차 모두 생성하지 않은 기록은 `multi_turn` 하나뿐.
5. **meta**: 적용 기록 = §22.4 ⑦ 꼴 + 교사 칸(§28.3 ⑥ — 교사 모드일 때) + **새 칸 `route`**(이 모드에서만 — 다른 모드 기록 바이트 불변):

   | `route` | `prompt_ref` | `facts_ref` | `kind` |
   |---|---|---|---|
   | `teacher_correct` | `srj-prompt-1` | null | `answer_line` |
   | `rewritten_with_answer` | `srw-prompt-2` | null | `answer_line` |
   | `facts_rewrite` | `srw-prompt-2` | `srw-facts-1` | `free` |

   `rule_ref = "srjr-1"`(세 경로 모두). 원 응답 유지 기록 = `{applied: false, reason, first_reason}` — **`first_reason`**(새 칸 · 이 모드의 답 줄 기록에서만 — 1차에서 처음 걸린 사유)으로 「1차에서 왜 떨어졌나」와 「2차에서 왜 떨어졌나」를 둘 다 남김. 이름은 이 꼴로 고정: 경로 이름 셋은 measure 칸 이름과 같다(32.5).
6. **사유 칸 집합**(보고 바이트 — §26.5 의 모드별 규칙): 이 모드는 자유 글도 생성하므로 `not_answer_record` 가 나오지 않음 → **rewrite 모드와 같은 열하나**(`SRW_DROP_REASONS`). 닫힌 목록 `selfrw_drop_reason`(열둘) 변경 없음.

### 32.4 시작 전 검사(이 모드에서 달라지는 것만)

| 검사 | 내용 | 실패 시 |
|---|---|---|
| `params.schema` | `mode ∈ {rewrite, rejection, rejection_rewrite}` · rejection_rewrite 이면 `samples` 가 null·1 | `param_invalid` |
| `params.values_present` | rejection_rewrite 이면 `max_new` · `facts_keep_min` · `on_fail` · `seq_len` | `param_value_missing` |
| `params.teacher_mode` | 학생(`student`)이 있을 수 있는 모드 = `rejection` · **`rejection_rewrite`**(지금은 rejection 만) — 나머지 §28.4 그대로 | `param_invalid` |
| `inputs.types` · `evidence.covers` | rewrite 모드와 같음(`evidence` 받음 · 답 줄 기록의 지문 없는 조문 과제 전부를 덮어야 함) | `input_invalid` · 같은 오류 |
| 나머지 | §22.5 · §28.4 그대로(`inputs.mixed_not_selfrw` · `model.*` · `student.declared` · `verifier.covers_scope` · `env.*` · `endpoint.*` · 권리) | 같음 |

### 32.5 measures · 보고

- **`respgen.selfrw.counts`**: 같은 꼴 — **마지막 처분**(applied · kept_original · dropped — 사유 칸 = rewrite 열하나 · by_kind · by_source).
- **새 이름 `respgen.selfrw.fill`**(이 모드에서만 값 — 다른 모드는 null · 요구 `artifact.measures_present` 는 이 모드 산출에만, §27 (다) 와 같은 결정):
  `{routes{teacher_correct, rewritten_with_answer, facts_rewrite, kept_original, dropped},`
  ` pass1{targets(답 줄 기록), accepted, failed{<사유>: n}(답 줄 기록이 받을 수 있는 사유 아홉 — SRJ_TARGET_REASONS 칸, 0 건도 칸)},`
  ` pass2{answer_line{targets, accepted, failed{<사유>: n}}, free{targets, accepted, failed{<사유>: n}}}(사유 칸 = rewrite 열하나에서 그 가지가 낼 수 있는 것만 — 구현이 상수로 고정),`
  ` by_form{<meta.task.form>: {targets, teacher_correct, rewritten_with_answer, kept}}(답 줄 기록 — 칸 이름 = 기록 값, §27 (나)),`
  ` by_source{<원천>: {in, teacher_correct, rewritten_with_answer, facts_rewrite, kept}},`
  ` len_tokens{teacher_correct|rewritten_with_answer|facts_rewrite: {p50, p90, p99, max}}(새 응답 — 학생 토크나이저)}`. 문턱 없음.
- **새 이름 `respgen.selfrw.rationale`**(보고만 — 열린 결정 Q2-249 [3] 「보이는 풀이가 있는 응답의 최소 몫」의 재료 · 이 모드에서만 값, 다른 모드 null): 규칙 `rsn-1` — **산출 기록 전부**(적용·원 응답 유지 모두 — 학습에 들어갈 마지막 응답)에서, 답 줄 기록의 「풀이 글」 = 마지막 assistant 글에서 마지막 답 줄을 뺀 글(NFC · 앞뒤 공백 지움)의 학생 토크나이저 토큰 수.
  `{answer_line{n, tokens{p50, p90}, share_ge{"1", "32", "64", "128"}, by_route{teacher_correct|rewritten_with_answer|kept_original: {n, tokens{p50, p90}, share_ge{…}}}}, free{n, tokens{p50, p90}}}` — 자르는 눈금(1·32·64·128 토큰)은 계약 상수 `RSN_CUTS_V1`(보고 눈금 — 판정 아님. 「몇 토큰부터 풀이인가」는 Q2-249 [3] 을 닫을 때 사람이 고르므로 분포를 냄).
- `respgen.selfrw.rejection` = null(이 모드의 1차 셈은 `fill.pass1` — 같은 칸을 두 곳에 두지 않음) · `respgen.selfrw.facts`(2차 자유 글) · `hidden_cite` · `answer_check`(1차 + 2차 대조 횟수 합 — 차수별은 `fill`) · `len_tokens`(새 = 적용 기록 전부) · `teacher` · 공통은 같은 셈.
- **report.json**: 이 모드에서만 `mode: "rejection_rewrite"` · `fill` · `rationale`(measure 와 같은 꼴 — 다른 모드 보고 바이트 불변). **outcomes 줄** = `{id, kind, applied, reason?, route?, first_reason?}`(`route` 는 적용 기록 · `first_reason` 은 이 모드에서 원 응답 유지된 답 줄 기록만).
- **사후 검사**: `selfrw.ledger_balanced`(입력 = 세 경로 합 + kept_original + dropped) · `report.shape`(모드별 칸) · `report.ledger_matches_records`(outcomes 의 route 셈 = `fill.routes`) · 적용 기록의 `route`·`prompt_ref`·`facts_ref`·`kind` 짝이 32.3 ⑤ 표대로 — 새 검사 이름 없이 지금 종료 검사(`report.shape` · `selfrw.ledger_balanced`)의 모드별 갈래로. 받는 쪽 mix 요구 다섯(`selfrw.ids_preserved` · `user_turn_unchanged` · `meta_unchanged` · `answer_line_kept` · `generator_single`)은 이 모드에서도 그대로 성립(세 경로 모두 같은 생성 모델 · 답 줄 기록은 원 답 줄 바이트 · 사용자 턴·meta 그대로).

### 32.6 정체 · 호환 · 실행 시점

- **정체**: §22.9 + §26.6 + §28.6 + `mode`(본문) · `facts_keep_min` · `evidence` 목록. 규칙 상수 판은 **이 모드 전용 사전 `SRJR_CONST_VERSIONS`**(`srjr-1` · `srj-prompt-1` · `srw-prompt-2` · `srw-3` · `srw-facts-1` · `SRW_HIDDEN_CITE_V2` · `RSN_CUTS_V1` …) — rewrite·rejection 사전은 건드리지 않음.
- **판 4 그대로(보강 3)**: `[compat] commands` 에 selfrw 가 이미 있음. **★ 커밋 조건**: ⓐ 가짜 엔진 골든 — 구현 직전 HEAD 의 `git archive` 소스로 rewrite 여섯 · selfgen 넷 · 모드 없는 selfrw 넷 · 학생 없는 rejection 넷 + **지역 교사 rejection 넷**(새 골든 — `pick5_rej31b` 꼴: 가짜 교사 ≠ 가짜 학생, 전체·표본) content_id 를 재고 R-srjr 소스가 같음 ⓑ 음성 대조(사본에서 rejection 보고에 `fill` 칸을 넣으면 보고 content_id 가 갈림 — 골든이 잡음) ⓒ `pmodel status --stage` 전후(respgen_selfrw_gemma 의 끝난 셋 · respgen_teacher_served_gemma · selfgen 다섯 · 재작성 몇) 낡음 0 ⓓ **respgen run 이 도는 동안 커밋 금지**.
- **1차 같음 시험**(test-engineer): 같은 가짜 fixture 로 `mode = rejection` 산출과 `rejection_rewrite` 산출을 만들면, `route = teacher_correct` 기록의 `messages` 바이트 = rejection 산출 적용 기록의 `messages` 바이트이고 id 집합이 같다(다른 칸은 `meta.selfrw` 의 `rule_ref`·`route` 뿐).
- **실데이터 대조**(data-engineer — 판정 아님): `pick5_full31b` 의 `teacher_correct` id 집합·응답 바이트 대 `pick5_rej31b` 적용 3,201. 다르면(배치 불변이 깨짐 등) 보고만 — 비교 해석에 적음.
- **표본 먼저**(원칙 10): `pmodel run respgen_selfrw_gemma --run pick5_full31b --limit 200` → 사람 보고(경로별 몫 · 1차 실패 사유 · 2차 사유별 · 경로별 길이 · `rationale` · 원/새 나란히 20 건 — 경로마다 고르게) → 전체.

### 32.7 규모 · 시간 어림(정본은 표본 measure `respgen.wall_seconds` · `respgen.extrapolated_full`)

- ㉠: 31B 거부 표집(`pick5_rej31b` — 6 엔진 · 배치 32) 1,414 초 · 새 응답 토큰 p50 56 / p90 131. 12B 같은 일(`pick5_rej` — 8 엔진 · 배치 256) 312 초 · 12B 자기 재작성 전체(`pick5` — 9,528 기록) 393 초 · 새 응답 p50 187 / p90 295.
- 2차 대상 ≈ 3,171(답 줄 6,372 − 1차 채택 3,201 — 같은 글이면) + 자유 글 3,156 = **6,327**. 어림: 12B 재작성의 그 몫(393 × 6,327 / 9,528 ≈ 261 초) × 31B/12B 거부 표집 시간 비(1,414 / 312 ≈ 4.5 — 엔진 수·배치 차 포함) ≈ **20 분**, 2차 응답이 길고(재작성 p50 187 대 거부 표집 56) 프롬프트에 근거가 실려 **20~45 분**. 합 **약 45~70 분** + 엔진 띄우기(장당 31B 약 61 GB 읽기).

### 32.8 레시피 · 설정(이 회차 — 배선)

- `respgen_selfrw_gemma` run **`pick5_full31b`**: `pick5_rej31b` 와 같은 mixed · 교사(`model` 31B) · `student` · verifier + **`evidence`(`prep/law-clean@approved`)** · 파라미터 = `pick5_rej31b` 그대로 + `facts_keep_min` · `mode` ← `sft.selfrw.fill_mode` → `sft-pick5-full31b-gemma-4-31b-it` · `sft-pick5-full31b-report-gemma-4-31b-it`. **`enabled_by: sft.selfrw.fill_ready`**(false — R-srjr 전에는 시작 전 검사 `params.schema` 가 모르는 모드 값으로 멈추므로 「건너뜀」. 구현 커밋과 함께 true · 실행 열쇠 밖).
- `mix_sft_overlay_it5` run **`full31b_rp10`**: `rej31b_rp10` 과 swap 만 다름(같은 base · 되새김 다섯(학생 자기 생성 — Q2-251 ②) · 경계 재료 · 잎) → `sft-pick5-full31b-replay-gemma-4-12b-it`. mix 코드 변경 없음(교사 모드 swap 대조 = mix.md §50 · §51).
- `sft_pilot5_it_srw_gemma_lora` run **`it_full31b`**: `it_rej31b` 와 자료만 다름 → `sft-pilot5-it-full31b-lora-gemma-4-12b`(+ trace).
- `ev_sft_pilot5_it_srw_gemma` run **`it_full31b_tune` · `it_full31b_watch_{kmmlu_redux, kmmlu_pro, haerae, mmlu_pro}`** → `ev-pilot5-it-full31b-lora-{tune, watch-<묶음>}-gemma-4-12b`.
- 설정 새 잎 둘(`config/sft.yaml` `sft.selfrw` 아래 — cf1 선언 집합은 `sft.selfrw` 한 키로 접힘 · `READ_NEW_KEYS` 는 「읽는다고 적은 키」 목록이라 더하지 않아도 시험이 깨지지 않음 — 더할지는 test-engineer): `fill_mode: rejection_rewrite`(갈래 정의 값) · `fill_ready: false`(배선 스위치).
- 견줌: `it_rej31b_*`(같은 교사 · 거부 표집만 — 59.5 ㉡ D2-0987) · `it_*`(원 혼합) · 공식 지시 모델 A0m(61.9 ㉡ D2-0987). 끝난 run 의 입력·파라미터·열쇠는 건드리지 않음(새 run · 새 산출 이름).

### 32.9 구현 회차 R-srjr(tool-builder respgen — 명세 한 단락)

`params`: `mode` Literal 에 `rejection_rewrite`(합집합 모델에도 · `toolspec --write`) — 지금 `p.rejection` 을 쓰는 자리마다 이 모드가 1차에서 같은 길을 타게 「1차 = rejection 길」·「2차 = rewrite 길」 두 판정으로 나눔. `selfchecks`: 32.4(`params.schema` k 거부 · `values_present` · `teacher_mode` 허용 모드 · `inputs.types`·`evidence.covers` 는 rewrite 와 같음) · 종료 검사 모드별 갈래(32.5 — route 짝 · ledger). `selfrun`: `srw_items` 가 이 모드에서 답 줄 기록의 1차 프롬프트(`prompt_rejection`)와 2차 프롬프트(`prompt_answer` — 근거 찾기 포함)·자유 글 프롬프트(`prompt_free`)를 함께 준비 · `srw_work` 가 덩이에서 1차(답 줄만 — rejection 과 같은 배치 구성) → 채택 판정(`accept_rejection` + 학생 `seq_over`) → 2차 대상 모아 생성(`batch` 단위) → 채택(`accept` — `facts_keep_min`) · `srw_record` 에 `route` · `rule_ref srjr-1` · 경로별 `prompt_ref`·`facts_ref` · `srw_kept` 에 `first_reason`(이 모드 답 줄만) · measure `respgen.selfrw.fill`·`respgen.selfrw.rationale`(`RSN_CUTS_V1`) · report `mode`·`fill`·`rationale` · outcomes `route`·`first_reason` · `SRJR_CONST_VERSIONS`. `tool.toml`: measure 두 줄 · `[parameters]` 생성 · 머리 주석(판 4 보강 3) · `[compat]` 주석. types.toml 은 주석만(record 문자열·checks·닫힌 목록 변경 없음 — 이 회차가 씀). **시험**(test-engineer 분리): ⓐ 1차 같음(32.6 ③) ⓑ 1차 불일치 → 2차 프롬프트 글에 `[정답]`·`[참고 풀이]`·근거 문장 · 2차 통과 → `rewritten_with_answer`·마지막 줄 원 답 줄 바이트 ⓒ 2차도 불일치 → keep_original · `reason = answer_mismatch`(2차) · `first_reason`(1차) ⓓ 자유 글 → `facts_rewrite` · 수치 하나 빠짐 → `facts_lost`·원 응답 ⓔ `samples = 4` → `param_invalid` · `facts_keep_min` 없음 → `param_value_missing` ⓕ `fill`·`rationale` 셈(가짜 — 풀이 글 토큰 눈금) · `fill.routes` 합 = 입력 ⓖ mix `sft-overlay` 가 이 산출을 swap 으로 받아 통과(요구 다섯 · 교사 모드 학생 대조) ⓗ 골든·음성 대조(32.6 ⓐⓑ) ⓘ 생성 머리 대조(2차 프롬프트 고정 기록 하나) ⓙ status 전후 낡음 0. 어림 1 실작업일. 선행: 없음(지금 master). 영향받는 도구: respgen(코드) · types.toml(주석) · mix·sft·eval(코드 없음).

### 32.10 「추론 흔적 ≥ 50%」(Google 점검표 ㉡ 조사 `docs/research/2026-12-03_gemma-finetuning-official.md` §1 ②) — 지금 재는 칸과 제안

- **지금 있는 칸**: 풀이 유무를 직접 재는 measure 는 없다 ㉠(respgen·mix 에 `reasoning`·`rationale` 꼴 이름 없음). 가까운 것은 길이뿐 — respgen `respgen.selfrw.len_tokens{new, original}` · mix `mix.overlay.resp_tokens{swapped_new, swapped_original, replay}`(p50·p90).
- **제안**: 위 32.5 의 `respgen.selfrw.rationale`(이 모드의 보고 칸 — 판정 아님). 하한을 규칙으로 둘지는 **열린 결정 Q2-249 [3](추천 50%)** 이 닫힐 때 — 그때 판정 자리는 혼합 전체(되새김·원 응답 유지 포함)를 보는 mix `sft-overlay` 가 맞다(이 절은 그 재료만).
- **㉠ 관찰(설계에 미리 적어 둠)**: 31B 거부 표집이 채택한 응답은 짧다 — 새 응답 p50 **56** 토큰(원 응답 46) · 12B 자기 재작성은 187. 사용자 턴의 지시가 「마지막 줄에 「답: …」」뿐이라 교사가 풀이를 길게 쓰지 않는다. 그래서 전량 덮기 산출에서 `teacher_correct` 몫(약 1/3)의 풀이는 짧고, `rewritten_with_answer`·`facts_rewrite` 는 길 것으로 본다 — 표본 200 의 `rationale.by_route` 로 확인. 1차 프롬프트에 「풀이를 쓰라」를 더하는 것은 거부 표집의 정의(학습 입력과 같은 글)를 바꾸므로 이 판 밖(필요하면 사람 판단 뒤 새 규칙 판).

### 32.11 열쇠 영향 · 폐포 검사

- **열쇠**: 새 run 다섯 무리(생성 1 · overlay 1 · 파일럿 1 · 채점 5)와 새 잎 둘만 더함 — 기존 run 은 새 잎을 읽지 않음. 이 회차 전후 `recipe.plan_stage` 덤프(respgen_selfrw_gemma · respgen_teacher_served_gemma · respgen_selfgen_gemma · mix_sft_overlay_it5 · sft_pilot5_it_srw_gemma_lora · ev_sft_pilot5_it_srw_gemma 의 기존 run 44)에서 run_key·params·inputs 차이 0 ㉠. R-srjr 구현 커밋은 respgen 소스 지문을 바꾸지만 `[compat]` 의 selfrw 가 끝난 산출(pick5 · pick5_rej · pick5_rej31b · 끝점 교사)을 덮음(32.6 ⓐ 골든이 증거).

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 새 measure 둘은 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | mix `sft-overlay` swap 요구(`selfrw.*` 다섯 · `split.*` · `record.lineage`) ⊆ `selfrw_jsonl` checks(변경 없음) · 생산자 = (respgen, selfrw) 그대로 · 교사 모드 학생 대조 = mix §50 |
| ③ 단계 그래프 | mix `sft-pick` → respgen `selfrw` mode rejection_rewrite(교사 31B · `evidence` ← prep `law-clean`) → mix `sft-overlay`(← selfgen ×5) → sft `train` → eval `evaluate` ×5 — 생성 run 만 스위치 대기(R-srjr), 하류는 입력 승인 전 「막힘」 |

### 32.12 구현 기록 §31 의 계약 보완 요청 처리

- ① 31.2 표(`engine_max_model_len` — 뜻 · null 빠짐 · 거부 셋)를 **§28.2 표의 정본 보완으로 확정**(글 그대로 — §28.2 를 다시 쓰지 않고 이 줄이 가리킴). ② selfgen 의 하한은 **(a) 지금대로(출력 상한 + 1)** — selfgen 은 학습 렌더 상한을 파라미터로 받지 않고 길이 초과는 혼합이 걸러냄. ③ 12B run(pick5 · pick5_rej · selfgen 다섯)에는 **주지 않음** 확정(열쇠 보존 · 12B 는 통과). 새 run `pick5_full31b` 는 같은 잎(10,240)을 읽음.

## 33. 구현 기록 R-srjr — `selfrw mode rejection_rewrite`(2026-12-04 — tool-builder · 계약 §32 · 장부 D2-0988·0989 · 계약 본문 §32 은 바꾸지 않음)

- **구현한 것**(§32.9): `params` — `mode` Literal 에 `rejection_rewrite`(명령 모델·합집합 모델 · `toolspec --write`) · 판정 셋 `rejection`(모드 rejection 하나 — 지금 뜻 그대로) · `fill`(rejection_rewrite) · `pass1_rejection`(교사 모드를 받는 두 모드). `body_for` 는 고치지 않음(rejection_rewrite 는 `mode`·`facts_keep_min`·`evidence` 가 본문에 남음). `consts` — `SRJR_RULE_ID srjr-1` · `SRJR_ROUTES` · `SRJR_ROUTE_REFS`(§32.3 ⑤ 표) · 2차 가지별 사유 칸 `SRJR_PASS2_ANSWER_REASONS`(아홉 = `SRJ_TARGET_REASONS`)·`SRJR_PASS2_FREE_REASONS`(여덟) · `RSN_RULE_ID rsn-1` · `RSN_CUTS_V1 (1, 32, 64, 128)` · 이 모드 전용 사전 `SRJR_CONST_VERSIONS`(rewrite·rejection 사전은 그대로). `selfrules.rationale_text`(rsn-1 세는 글). `selfrun` — 새 함수 `srjr_items`(1차 `srj-prompt-1` + 2차 `srw-prompt-2` 답 줄 꼴(근거 찾기 포함)·자유 글 꼴) · `srjr_work`(덩이 안: 1차 = 답 줄 기록만 id 순 batch 단위 — `srw_work` 의 rejection 길과 같은 구성 → 채택(`accept_rejection` + 학생 `seq_over`) → 2차 대상(1차 미채택 답 줄 기록 전부 + 자유 글 전부) id 순 batch 단위 → 채택 후보 길이·학습 렌더·풀이 글 토큰 → 덩이 파일은 두 차가 끝난 뒤) · `srjr_finish`(채택·처분·measure·보고·로그) · `srw_record(route=…)`(rule_ref srjr-1 · 경로별 prompt_ref·facts_ref · `route`) · `srw_kept(first_reason=…)` · run_selfrw 의 commit 꼬리를 `_srw_commit` 으로 뺌(모든 모드 같은 순서 — 바이트 같음은 골든이 증거). 끝점 교사도 같은 길(`_srjr_generate` 가 `generate_messages` 를 부름 — 2차 호출도 같은 끝점). `selfchecks` — 시작 전: `params.schema`(rejection_rewrite 의 k > 1) · `params.teacher_mode`(교사 모드 = rejection · rejection_rewrite) · `params.values_present`·`inputs.types`·`evidence.covers` 는 rewrite 와 같은 길(코드 변경 없이 `rejection` 판정이 이 모드를 빼서). 종료: 기록 = rule_ref srjr-1 · meta 칸 + `route` · 경로 짝(§32.3 ⑤ — `selfrw.ledger_balanced`) · 답 줄 원 응답 유지 기록 `{applied, reason, first_reason}`(`record.required_fields`) · `fill.routes` = 기록 경로 셈 + 유지 + 뺌 = 입력(`selfrw.ledger_balanced`), 보고 = 키(`mode·fill·rationale`) · fill 칸 이름·사유 칸 · rationale 눈금·by_route 칸(`report.shape`) · outcomes 줄 꼴(`route`·`first_reason`) · `fill.routes` = outcomes 경로 셈 · `pass1.targets·accepted` = 답 줄 기록·teacher_correct(`report.ledger_matches_records`). measure 요구 `SRJR_MEASURES`(`fill`·`rationale` — `rejection` 은 이 모드에서 null 이라 요구 안 함) · 교사면 `+teacher`. `engines/fake.py` — 손잡이 앞 `first:`(1차 프롬프트에만 걸림 — FAKE_VERSION 그대로, 손잡이 없으면 출력 불변). `tool.toml` — 머리 주석 · `[compat]` 주석 ⑥ · measure 두 줄 · `[parameters]` 생성(mode enum) · `meaning.py` 사본(`--sync-copies`).
- **설계 범위 안의 결정**(장부 기록 요청): (가) `fill.by_form.kept`·`fill.by_source.kept` = 「적용되지 않음(마지막 처분 on_fail — 두 차 모두 실패, by_source 는 다턴도)」 — on_fail = drop 이면 뺀 기록도 여기 셈(그래야 by_form targets = 경로 합 + kept · by_source in = 세 경로 + kept — data-engineer 검토에서 다턴이 빠져 by_source 합이 어긋남을 잡아 고침). 지금 run 은 keep_original 이라 값이 같음 (나) `rationale` 의 다턴 기록은 셈 밖(답 줄도 자유 글도 아님) · `n` 이 0 이면 토큰·몫 null (다) 이 모드의 `hit_max_share`·`think_leak`·`hidden_cite`·`answer_check` 는 두 차 생성의 합(차수별은 `fill.pass1`·`pass2`) · `teacher.served.calls` 도 두 차 요청의 합 (라) `first_reason` 은 계약 글대로 「원 응답 유지된」 답 줄 기록의 meta·outcomes 에만 — on_fail = drop 으로 뺀 기록의 outcomes 에는 없음(1차 사유는 `fill.pass1.failed` 셈에 남음) (마) 2차 대상이 아닌 기록은 덩이 줄에 `p2` 가 없음 — 덩이 줄에 `p1` 이 없는 답 줄 기록·`p2` 가 없는 2차 대상은 도구 결함으로 멈춤(조용히 처분하지 않음) (바) 가짜 엔진 손잡이 `first:`(시험 전용).
- **계약과 다를 수 있는 점**(contract-designer — 고르지 않음): ① §32.5 「경로 짝 검사 — 새 검사 이름 없이 report.shape · selfrw.ledger_balanced 의 모드별 갈래」를 기록 산출에서는 `selfrw.ledger_balanced` 로 냄(기록 산출의 검사 목록에 report.shape 가 없음). first_reason 칸 꼴은 기존 rule_ref 어긋남처럼 `record.required_fields`. 선택지 (a) 그대로 (b) 짝 어긋남도 `record.required_fields` 로 (c) 계약에 한 줄로 확정 ② §32.9 「types.toml 은 주석만(이 회차가 씀)」 — 역할 규칙상 types.toml 을 고치지 않음(이번 회차 변경 없음 · checks·닫힌 목록 그대로라 시험 영향 없음). 주석이 필요하면 contract-designer ③ 스위치 `sft.selfrw.fill_ready` 는 그대로 false(설정 값 — 이 회차가 바꾸지 않음). 구현 병합과 함께 true 로 바꾸는 것은 조율자·contract-designer 몫(§32.8).
- **호환 증거**(§32.6 ⓐⓑ ㉠ 2026-12-04): 구현 직전 HEAD 939192a `git archive` 소스로 `tests/compat_golden.py` 다섯 꼴(rewrite 여섯 · `--selfgen` 넷 · `--selfrw` 넷 · `--selfrj` 넷 · **`--selftch` 넷 — 새 골든: 지역 교사 rejection, 가짜 교사 ≠ 가짜 학생, 전체·표본 6**)을 두 번 재어 같고, R-srjr 소스가 스물둘 모두 같음. 새 골든 값은 `tests/test_srjr.py::TCH_GOLDEN`. 음성 대조(`test_golden_catches_fill_cell_in_rejection_report`): 사본에서 rejection 보고에 `fill` 칸을 넣으면 ① 종료 검사 `report.shape` 가 멈추고 ② 그 칸 목록도 넓히면 보고 content_id 가 갈림(기록 content_id 는 같음).
- **열쇠·status 전후**(㉠ — spine `recipe.plan_stage` 쓰기 없음, HEAD 사본 뿌리 대 작업 사본 뿌리, 같은 pmodel.toml·config.local): respgen_selfrw_gemma · respgen_teacher_served_gemma · respgen_selfgen_gemma · mix_sft_overlay_it5 · sft_pilot5_it_srw_gemma_lora · ev_sft_pilot5_it_srw_gemma 의 run 52 — params·inputs·소스 밖 성분·건너뜀 차이 0 · run_key 는 respgen run 아홉만 소스 지문으로 갈림([compat] 이 덮음) · `pick5_full31b` 는 전후 모두 건너뜀(fill_ready false). `pmodel status --stage` 여덟(위 여섯 + respgen_law·respgen_precedent — 그림자 출력 루트)에서 전후 결과가 경로 칸 밖으로 같음 — 이 회차가 만든 낡음 0(mix_sft_overlay_it5 의 `srw_rp10`·`rej_rp10` 「낡음: 코드 판 변경」은 HEAD 에서도 같음 — 이 회차 밖).
- **규모 어림**(㉠ 승인 산출 `sft-pick5-rej-gemma-4-31b-it` 전체의 measure): 답 줄 기록 6,372 · 1차 채택 3,201(1차 탈락 3,171 — answer_mismatch 3,158 · prompt_too_long 5 · too_long 4 · cites_hidden_context 3 · no_answer_line 1) · 자유 글 3,156 · 다턴 0. → 1차 생성 6,372(배치 불변이면 pick5_rej31b 와 같은 글) + **2차 생성 ≈ 6,327(답 줄 3,171 + 자유 글 3,156 — 자유 글은 이 수에 이미 들어 있음)** = 약 12,699. 2차 프롬프트는 근거·참고 풀이가 실려 1차보다 길어 `prompt_too_long` 이 늘 수 있음(셈은 `fill.pass2.*.failed`).
- **시험**(㉠): respgen 244 통과 · 2 건너뜀(새 `tests/test_srjr.py` 11 — 지역 교사 rejection 골든 · 음성 대조 · 세 경로 + first_reason + outcomes + measure·보고·상수 판 · rsn-1 셈(가짜 토큰 = 글자) · 1차 같음(teacher_correct 기록 messages = rejection 적용 기록) · 지역 교사(학생 바이트 셈 · 한 생성 모델) + on_fail drop · 끝점 교사 두 차(요청 수 = 1차 + 2차 + 429 하나) · 시작 전 검사(k = 4 거부 · k = 1 통과 · facts_keep_min 없음 · evidence 없음) · 종료 검사 음성 넷 · 두 번 같은 바이트 · 덩이 셋에서 1차 뒤 죽였다 재개 → 끊김 없는 run 과 같은 content_id). 기존 실패 `test_engine_context_contract.py::test_local_teacher_wiring` 고침(잎 32768 → 10240 은 D2-0962·0964 조율자 값, 소비 run 에 `pick5_full31b` — 이유 주석). `test_tch.py` 의 교사 모드 문구 기대 한 줄(이 모드가 더해져 문구가 둘을 적음). pmodel-testing respgen 관련 배선 시험 넷 79 통과.
- **실엔진에서 아직 재지 않은 것**: 31B 교사 vLLM 으로 2차 프롬프트(근거 실림) 길이 분포 · 2차 통과율 · 1차 글이 pick5_rej31b 채택 3,201 과 같은지(배치 불변 — 실데이터 대조는 data-engineer, §32.6) — 표본 `--limit 200` 때 처음.
- **v1 에서 가져온 것/버린 것**(D2-0054 — v1 `pipeline/stages/s12_reinforce/run.py` `_raft` ㉠): 가져옴 — 정답·형식 관문을 통과한 생성만 채택하는 거부 표집의 판정(여기서는 srj-1 그대로) · 채택 몫 보고(`acceptance` → `fill.pass1.accepted`). 버림 — 떨어진 문항을 학습에서 조용히 빼기(v1 은 실패 문항이 사라져 쉬운 문항 쪽으로 쏠림 → 여기서는 2차 정답 제시 재작성 + 마지막 처분 원 응답 유지, 경로·1차 사유를 기록마다 남김) · 롤아웃 전부를 메모리에 두고 끝에 한 번 처리(→ 덩이 단위 디스크 기록 · 재개).

## 34. 판 4 보강 4 문안 — 교사 생각 켬 `teacher_thinking`: 31B 가 생각 켬으로 풀고, 생각 글을 「보이는 풀이 → 답 줄」 응답으로 옮겨 담기(계약 문안 2026-12-04 · contract-designer · 설계 정본 `docs/plan/2026-12-03_redesign-google-pipeline.md` §10.1 S1-1 · D2-0992 — 구현 회차 R-srt 대기)

> 근거: §10.1 S1-1(교사 = gemma-4-31b-it, 생각 켬 생성 → 학습 기록에는 「보이는 풀이 → 답 줄」 — 기본) · 조사 `docs/research/2026-12-04_gemma-tuning-site-sections.md` §3(자료 형식 안내 ② 「31B 생각 켬으로 답만 있는 자료에 추론 흔적을 합성, 정답과 맞는 것만 남김」 ㉡) · §2.5(점검표 「SFT 예 ≥ 50% 추론 흔적」 ㉡) · §32(rejection_rewrite) · §28(교사 모드) · §31(문맥 상한) · 열린 결정 Q2-258(생각 구간 학습 — (가) 보이는 풀이만 · (나) 생각 칸 그대로) · D2-0048 · D2-0049. 이 절이 §26·§28·§32 와 겹치면 **`teacher_thinking` 이 있을 때만** 이 절이 이김 — 없으면(기존 run 전부) 규칙·바이트 그대로. ㉠ = 이 회차가 원문(채팅 틀 파일·코드·승인 산출 measure)에서 읽음.

### 34.1 왜 · 무엇이 다른가

- ㉠ 지금 31B 교사 갈래(생각 끔)는 채택 응답이 짧다 — 새 응답 p50 **56** 토큰(§32.10, `pick5_rej31b` measure). 사용자 턴이 「마지막 줄에 답」만 요구해 풀이를 거의 쓰지 않는다. Google 은 같은 상황(답만 있는 자료)에 **31B 생각 켬**으로 추론 흔적을 만들고 정답 일치분만 남기라고 한다 ㉡.
- 이 갈래는 **생성 조건 하나(생각 켬)와 기록 꼴 하나(생각 글을 보이는 풀이로)만** 바꾼다. 대상·프롬프트 글·채택(답 일치)·처분·경로(§32)·학생 규약은 그대로다. 평가 정본은 생각 끔(D2-0579 [6])이므로 학습 기록에는 생각 칸을 두지 않는다 — 생각 글이 **보이는 글**이 된다(Q2-258 (가)).

### 34.2 파라미터(새 둘 · selfrw 만 · 선택)

| 이름 | 꼴 | 뜻 · 출처 |
|---|---|---|
| **`teacher_thinking`** | `null` \| `visible` \| `channel` | **null = 지금(생각 끔 — resolved params 본문에서 빠짐, 기존 run 열쇠·바이트 불변)**. `visible` = 이 절(Q2-258 (가) — 규칙 `srt-1`). `channel` = Q2-258 (나) 자리 — **이 판에서는 받지 않음**(`param_invalid` 「생각 칸 그대로 학습(Q2-258 (나))은 사람 결정과 sft 렌더 계약(생각 칸을 학습 렌더에 싣는 법) 뒤 — 34.6」). ← config `sft.selfrw.teacher_thinking_form`(값 `visible` — 갈래 정의 값, 사람 값 아님 · `fill_mode` 와 같은 꼴) |
| **`think_max_new`** | int ≥ 1 · null | 생각 켬 생성의 출력 상한(토큰 — 생각 칸 + 보이는 답 글). `teacher_thinking` 이 있으면 필수(`params.values_present`), 없으면 주지 않음(주면 `param_invalid`). ← config `sft.selfrw.teacher_think_max_new`(4,096 — 기계 값, 34.7 근거) |
| `max_new` | 지금 꼴(필수 그대로) | 생각 켬에서는 **보이는 답 글(생각 칸 밖)의 상한**으로 뜻이 좁아짐 — 넘으면 `too_long`(34.3 ③). 생성 요청의 max_tokens 는 `think_max_new` |
| `engine_max_model_len` | §31.2 | 시작 전 거부 ①(값 < `seq_len + max_new`)을 이 갈래에서는 **값 < `think_max_new` + 1** 로 바꿈(selfgen ② 꼴). 문항별 프롬프트 상한 = 값 − `think_max_new`(넘으면 `prompt_too_long` — 지금 규칙, 몰래 빼지 않고 셈). ㉠ 31B 한 장 문맥 10,240(D2-0964) − 4,096 = 프롬프트 6,144 토큰까지 |

- 받는 조건(`params.teacher_mode` 의 갈래): 학생 `student` 있음(교사 모드) · 지역 교사(`engine ∈ {vllm, fake}` — 끝점 교사 + `teacher_thinking` 은 `param_invalid`: 서빙 쪽 생각 분리기(reasoning parser)에 기대게 되어 이 판 밖) · `mode ∈ {rejection, rejection_rewrite}` · 교사 체크포인트 선언 `thinking.off_method = template_kwarg` 이고 `off_value` 있음(켜는 법 = 같은 인자를 참으로 — ㉠ 31B 선언 `{default: "off", off_method: template_kwarg, off_value: enable_thinking}`). 어긋나면 `param_invalid`(새 오류 이름 없음).

### 34.3 절차(규칙 판 `srt-1`, 계약 상수) · 〔⑤ 판정 순서 정정 · 판 2 `srt-2` → 34.13〕

1. **렌더**: 교사 틀 + 틀 인자 `<off_value> = true`(31B: `enable_thinking: true`). ㉠ 틀(`chat_template.jinja` — 12B·31B 바이트 같음, ckpt.md §14.9)은 이때 시스템 턴에 `<|think|>` 를 넣고(186~195줄) 생성 머리에 빈 생각 칸을 붙이지 않는다(384~386줄). 프롬프트 **글**은 그대로(1차 `srj-prompt-1` · 2차 `srw-prompt-2`) — 틀 인자만 다름.
2. **생성**: `max_tokens = think_max_new` · 탐욕 1회(`samples` null·1 만 — k > 1 과 함께 쓰면 `param_invalid`, 이 판 밖) · 같은 `seed` · 같은 멈춤 토큰.
3. **가르기와 앞 판정**(지금 채택 순서 **앞에** 더함 — 처음 걸린 하나): 엔진이 출력 토큰 id 에서 생각 칸 짝(`<|channel>` … `<channel|>` — `tokenizer_config.json` 의 soc·eoc, ㉠ `engines/vllm.py` `split_channel` 이 이미 함)을 떼어 (보이는 답 글 A, 생각 칸 목록 T)를 냄.
   - 생각 칸이 닫히지 않음(상한에서 잘림) → `too_long` · 출력이 `think_max_new` 에서 잘림 → `too_long` · 생각 칸이 둘 이상 → `think_leak`(예상 밖 꼴 — 합치지 않음) · A 에 생각 표지(지금 `strip_thought` 규칙) → `think_leak` · A 의 학생 토큰 > `max_new` → `too_long`.
   - 그다음 **지금 채택 순서 그대로 A 로**: 1차 = `accept_rejection`(empty → no_answer_line → answer_mismatch …) · 2차 답 줄 = `srw-3` 답 줄 가지 · 2차 자유 글 = `srw-3` 자유 글 가지. **답 판정은 A 의 마지막 줄만** — 생각 안의 초안 「답:」은 보지 않음.
4. **옮겨 담기**(3 을 통과한 것만): 생각 글 P = T[0] 에서
   - 다듬기 범위는 **기계적 넷뿐**: ⓐ 앞 이름표 `thought` 와 그 줄바꿈 지움(지금 `_THOUGHT_LABEL`) ⓑ NFC · 앞뒤 공백 지움 ⓒ 빈 줄 셋 이상 연속 → 둘 ⓓ 특수 토큰 글자(`<|channel>` · `<channel|>` · `<|think|>` · `<|turn>` · `<turn|>` · `<bos>` · `<eos>` — 계약 상수 `SRT_SPECIAL_V1`)가 남아 있으면 **지우지 않고 `think_leak`**(디코드가 잘못된 것). **번역·요약·다시 쓰기·문장 고침은 하지 않음** — 교사 글 그대로.
   - P 가 비면(교사가 생각 없이 답함) 새 응답 = A′(아래) · 셈 `think.thought_empty`.
   - 새 응답 = **P + "\n\n" + A′**. A′ = 답 줄 기록은 A 의 마지막 줄을 **원 답 줄 바이트**로 바꾼 글(지금 규칙 — `selfrw.answer_line_kept`), 자유 글은 A 그대로.
   - **길이 상한**: 새 응답의 학생 토큰 > **`SRT_RESPONSE_MAX_V1 = 1,536`** → `too_long`(자르지 않음 · 셈 `think.too_long_response`). 근거: 평가 정본(생각 끔)의 출력 상한이 `GEN_MAX_V1 = 2,048`(eval.md §27) — 학습한 응답이 그 상한에 닿으면 생각 끔 채점에서 잘려 답 줄이 사라진다. 2,048 의 3/4 로 여유를 둠(설계 범위).
5. **이어 판정**(새 응답 전체에 — 지금 순서): `cites_hidden_context`(**이 갈래는 `SRW_HIDDEN_CITE_V3`** = V2 + 2차 프롬프트 표지 글자 `[정답]`·`[참고 풀이]`·`[근거]` + 영어 꼴(「given answer」·「the answer is given」·「reference solution」·「provided answer」 — 대소문자 무시) — 2차 프롬프트에 정답이 실려 생각 글이 「정답이 ③으로 주어졌으니」 꼴을 쓰기 쉬움) → 2차 자유 글이면 `facts_lost`(**최종 답 글 A′ 만으로** `srw-facts-1` — 생각 글 P 는 사실 보존 셈에 넣지 않음: 빠진 사실을 생각 글에만 적어도 통과하는 길을 막음 · 〔plan-reviewer 재검토 20261204T075656Z ⑥〕) → `lang`(새 응답 전체의 한글 몫 — 지금 규칙·문턱 그대로; 생각 글이 영어면 여기서 걸려 원 응답 유지) → `seq_over`(학생 렌더).
6. **마지막 처분·경로**: §32.3 ④⑤ 그대로(`route` · `first_reason` · `on_fail`). mode `rejection` 이면 §26.3 그대로(2차 없음).
7. **meta**(이 갈래에서만 — 다른 기록 바이트 불변): `meta.selfrw.think = {form: "visible", rule_ref: "srt-1", thought_tokens, response_tokens, thought_empty}`(학생 토크나이저) · `meta.selfrw.gen.max_new_think`. 원 응답 유지 기록은 지금 꼴(`{applied: false, reason, first_reason?}`).

### 34.4 `rejection_rewrite` 와의 결합

- 1차·2차 **모두 생각 켬**(같은 `think_max_new` · 같은 틀 인자) — 경로 셋(`teacher_correct` · `rewritten_with_answer` · `facts_rewrite`)의 새 응답 모두 「생각 글 → 보이는 답」 꼴이 됨(풀이 몫이 경로마다 고르지 않게 갈리지 않도록).
- §32.6 ③ 「1차 같음 시험」(rejection 산출과 바이트 같음)은 이 갈래에 해당 없음(생성 조건이 다름). 대신 **생각 끔 갈래와 같은 id 집합·같은 사용자 턴·같은 답 줄 바이트**가 mix 요구 다섯으로 그대로 성립.
- 2차 자유 글의 사실 보존(`srw-facts-1`)은 **최종 답 글 A′ 만으로** 셈(생각 글 P 제외 — 34.3 ⑤). 정답 제시 재작성(`rewritten_with_answer`)에서 생각 글이 정답 단서를 되풀이하는 것은 숨은 근거 인용 V3(새 응답 전체 — P 포함)가 거름. 둘의 범위가 다른 까닭: 사실 보존은 「학습자가 받는 최종 답에 사실이 있나」, 숨은 근거 인용은 「학습 글 어디에든 프롬프트에만 있던 정답·근거의 흔적이 있나」.

### 34.5 measures · 보고

- **새 이름 `respgen.selfrw.think`**(이 갈래에서만 값 — 다른 run 은 null · 요구 `artifact.measures_present` 는 이 갈래 산출에만): `{form, rule: "srt-1", targets(생각 켬 생성 수 — 1차 + 2차), closed, unclosed, multi_channel, thought_empty, special_left, too_long_response, thought_tokens{p50, p90, p99, max}, response_tokens{p50, p90, p99, max}, thought_hangul_share{p10, p50}(생각 글 한글 몫 — 영어 생각 몫을 보는 칸), by_pass{pass1, pass2_answer, pass2_free: {targets, closed, unclosed, accepted}}, by_route{teacher_correct(정답 없이 맞힌 경로) | rewritten_with_answer(정답 제시 재작성 경로) | facts_rewrite: {targets, accepted, accept_share, rationale_share_ge32(답 줄 경로만 — 답 줄 앞 풀이 ≥ 32 학생 토큰 몫), thought_tokens{p50, p90}, response_tokens{p50, p90}}}}`. 문턱 없음. **채택률·풀이 몫은 「정답 없이 맞힌 경로」와 「정답 제시 재작성 경로」를 섞어 하나로 보고하지 않는다**(보고·사람 보고 표 모두 경로별 두 줄 — 정답 제시 경로는 정답을 알고 쓴 풀이라 같은 몫이라도 뜻이 다름).
- `respgen.selfrw.rationale`(§32.5 `rsn-1`)은 이 갈래에서 mode 와 무관하게 값(rejection 이어도). `respgen.selfrw.fill` 은 mode 가 rejection_rewrite 일 때 그대로.
- report.json: `teacher_thinking`·`think`(measure 와 같은 꼴) — 이 갈래에서만.
- **사후 검사**(새 이름 없음 — 지금 종료 검사의 갈래): 적용 기록 = `meta.selfrw.think.form = visible`·`rule_ref = srt-1` · 새 응답에 `SRT_SPECIAL_V1` 글자 없음(`messages.no_think` 갈래) · `response_tokens ≤ SRT_RESPONSE_MAX_V1` · `think.targets = Σ by_pass.targets`(`report.ledger_matches_records`). mix `sft-overlay` 요구 다섯 그대로(사용자 턴·meta·답 줄 바이트·생성 모델 하나 — 교사 하나).

### 34.6 Q2-258 (나) 갈래 `channel` — 자리만(이 판 밖)

- 값 이름만 두고 받지 않는다(34.2). 열 때 필요한 것 ㉠: ① **기록 꼴** — 채팅 틀은 assistant `content` 안의 생각 칸 글자를 지운다(`strip_thinking` 매크로 156~166줄 · 326줄) → 「채널 토큰을 글에 그대로」는 학습 렌더에서 **조용히 사라짐**. 틀이 생각 칸을 그리는 길은 assistant 메시지의 `reasoning_content`(또는 `reasoning`) 칸뿐이고, 마지막 사용자 턴 뒤 assistant 에만 그림(238~242줄). 그래서 (나)의 기록 꼴 = `messages[-1] = {role: assistant, content: A′, reasoning_content: P}` ② types `selfrw_jsonl`·`mixed_training_jsonl` 의 `messages.roles`·`messages.no_think` 뜻 넓힘(계약 판 올림 — record 문자열은 시험 오라클이 파싱) ③ mix `sft-overlay` 가 그 칸을 그대로 옮김 ④ **sft 렌더 계약** — 생각 켬 틀(시스템 `<|think|>`) · 생각 칸을 손실 대상에 넣을지 ⑤ 평가 = 생각 켬 채점(eval.md §47 — 추출 규칙 고친 뒤)을 정본 옆 표로. 사람 결정 Q2-258 이 (나)를 고르면 이 다섯을 한 판으로.

### 34.7 값 · 규모 어림(정본은 표본 measure `respgen.wall_seconds` · `respgen.extrapolated_full` · `respgen.selfrw.think`)

- `think_max_new = 4,096`(설계 범위 — 기계 값): ㉡ D2-0967 12B 생각 켬 299 를 4,096 상한으로 재니 잘림 34.4% — 31B 는 이 상한에서 잘림이 얼마인지 모름. 한 장 문맥 10,240(㉠ D2-0964 — 16,384 는 요청 하나 KV 13.76GiB > 여유로 적재 실패)이 위 한계라 4,096 이 「프롬프트 6,144 + 출력 4,096」의 균형점. **표본 200 의 `think.unclosed` 몫이 10% 를 넘으면** 상한을 올리는 길(장당 두 장 텐서 병렬 — 엔진 계약 밖)과 그대로 두는 길을 조율자에게 보고(잘린 기록은 원 응답 유지라 학습 자료가 망가지지는 않음 — 몫만 줆).
- 시간 ㉢ 어림: 1차 6,372 + 2차 약 6,327 생성(§32.7) × 생각 켬 출력 수백~수천 토큰(생각 끔 p50 56 의 수십 배) — 8 엔진 **약 2~6 시간**. 표본 `--limit 200` 의 `extrapolated_full` 이 정본.

### 34.8 정체 · 호환 · 실행 시점

- **정체**: `teacher_thinking`·`think_max_new` 는 null 이면 본문에서 빠짐(기존 run 열쇠 불변). 값이 있으면 이 갈래 전용 상수 사전 **`SRT_CONST_VERSIONS`**(`srt-1` · `SRT_SPECIAL_V1` · `SRT_RESPONSE_MAX_V1` · `SRW_HIDDEN_CITE_V3` · `RSN_CUTS_V1` + mode 가 쓰는 사전 — §32.6 `SRJR_CONST_VERSIONS` 또는 rejection 사전)를 본문에 실음.
- **판 4 그대로(보강 4)** — `[compat] commands` 에 selfrw 이미 있음. **★ 커밋 조건**: ⓐ 가짜 엔진 골든 — 구현 직전 HEAD `git archive` 소스로 지금 골든 다섯 꼴(rewrite · selfgen · selfrw · selfrj · selftch) + `rejection_rewrite` 골든의 content_id 가 R-srt 소스에서 같음 ⓑ 음성 대조(생각 끔 갈래 보고에 `think` 칸을 넣으면 골든이 잡음) ⓒ `pmodel status --stage` 전후(respgen_selfrw_gemma · respgen_teacher_served_gemma · respgen_selfgen_gemma) 낡음 0 ⓓ respgen run 이 도는 동안 커밋 금지.
- **표본 먼저**(원칙 10): `pmodel run respgen_selfrw_gemma --run pick5_think31b --limit 200` → 사람 보고(경로별 몫 · `think` 칸 전부 · 생각 글 한글 몫 · 원/새 나란히 20 — 경로마다 고르게, 생각 글이 영어인 예 포함) → 전체.
- **경로별 표본 검토 — 법적 근거 정확성**(〔plan-reviewer 재리뷰 20261204T080744Z 「빠진 것」 · §10.7 지적 3〕 — 풀이 길이·풀이 몫과 **별개의 측정값**): 표본 200 에서 `rewritten_with_answer`(정답 제시 재작성) 경로와 `teacher_correct` 경로 각각, 새 응답이 **새로 인용한 조문·판례**(원 응답·사용자 턴에 없던 인용 — 지금 「새 조문 인용은 보고만」 셈(§22.4 ⑤)의 대상)를 data-engineer + opus 전수가 근거 원문(`evidence` 법령 정제 산출·판례 원천)과 대조해 `{route, cited_new(새 인용이 있는 응답 수), citations_checked(확인한 인용 수), citation_errors(그중 조문 번호·내용·판례 요지가 틀린 수), unverifiable(원문을 찾지 못한 수)}` 를 남김(D2-0804 품질 확인자 방식 · 문항 본문은 보고에 싣지 않고 수만). 자리 = 표본 검토 보고(`work/` — 산출 아님)와 장부 한 줄. 정답 제시 경로의 `citation_errors ÷ citations_checked` 가 생각 끔 전량 덮기 표본(`pick5_full31b`)보다 높으면 전체 생성 전에 조율자에게 보고(판정 문턱은 두지 않음 — 사람 판단 재료).

### 34.9 레시피 · 설정(이 회차 — 배선)

- `respgen_selfrw_gemma` run **`pick5_think31b`**: `pick5_full31b` 그대로 + `teacher_thinking` ← `sft.selfrw.teacher_thinking_form` · `think_max_new` ← `sft.selfrw.teacher_think_max_new` → `sft-pick5-think31b-gemma-4-31b-it` · `sft-pick5-think31b-report-gemma-4-31b-it`. **`enabled_by: sft.selfrw.think_ready`(false — R-srt 전에는 도구가 두 파라미터를 몰라 거부하므로 「건너뜀」. 구현 커밋과 함께 true · 실행 열쇠 밖)**.
- `mix_sft_overlay_it5` run **`think31b_rp10`**(full31b_rp10 과 swap 만 다름) → `sft-pick5-think31b-replay-gemma-4-12b-it` · `sft_pilot5_it_srw_gemma_lora` run **`it_think31b`**(it_full31b 와 자료만 다름) · `ev_sft_pilot5_it_srw_gemma` run **`it_think31b_tune` · `it_think31b_watch_{kmmlu_redux, kmmlu_pro, haerae, mmlu_pro}`**. 견줌 = `it_full31b_*`(같은 교사·같은 처분·생각 끔) · `it_rej31b_*`(59.5 ㉡) · A0m 61.9 ㉡.
- **지문 목록 전달 기록**(mix §54.1 · plan-reviewer 081158Z ②): selfrw 는 근접 차단을 **검사하지 않는다**(사용자 턴을 바이트 그대로 두므로 판정이 입력과 같고, 검사 주체는 mix `near-allow`·`sft-overlay`). 대신 **모든 selfrw 갈래**의 report·measure 에 `leak_list_passthrough{input_list_content_id, checked_here: false}` 를 적는다 — 값 = 입력 혼합 산출 measure 의 `mix.near_block.list_content_id`(없으면 null · 지금 입력 `sft-mix-qwen3-4b-pick5` 는 목록 전 산출이라 null — 정상). 이 칸은 사슬 추적용 기록이지 시작 조건이 아님(null 이어도 진행).
- **overlay 막음**: 생각 켬 갈래의 overlay `think31b_rp10` 은 `enabled_by: sft.selfrw.near_allow_ready`(false) — 생성 스위치(`think_ready`)만 켜서는 학습으로 넘어가지 못함. mix `near-allow` 산출(두 교사 갈래 공통 허용 집합 — mix §54.3)이 승인되고 overlay 에 `allow_ids` 를 배선한 뒤 켬. 생각 끔 대조군 `full31b_rp10` 과의 비교는 두 overlay 산출의 `final_pairs_ordered_sha256` 이 같을 때만(같지 않으면 대조군을 `full31b_rp10_nb` 로 다시 섞어 재학습 — §54.3). **그리고** 순서 해시가 같아도 첫 파일럿에서 두 학습 run 이 판정 저장점까지 소비한 (from, id)·반복 횟수·되새김 비율을 sft `trained-ids` 로 대조해, 다르면 점수 차에 학습 노출 차이도 들었다고 보고함(mix.md §54.3 「저장점까지 실제로 소비한 기록의 대조」).
- 설정 새 잎 넷(`config/sft.yaml` `sft.selfrw` 아래 — cf1 선언은 `sft.selfrw` 한 키로 접힘): `teacher_thinking_form: visible` · `teacher_think_max_new: 4096` · `think_ready: false` · (mix 판 15 의) `rationale_min_share: 0.50`(사람 결정 D2-0999 — 답 줄 기록 분모 · 풀이 ≥ 32 토큰 몫 하한 · 이 갈래의 overlay `think31b_rp10` 이 판정).

### 34.10 구현 회차 R-srt(tool-builder respgen — 명세 한 단락)

> 〔2026-12-04 · R-qg3(§36) 뒤〕 `srt-1` 의 ③~⑤(생각 칸 가르기·앞 판정·옮겨 담기)는 qanswer 가 모듈 **`qathink`** 로 먼저 구현했다 — R-srt 는 selfrw 쪽에서 **`qathink` 를 재사용**(같은 규칙을 두 곳에 짜지 않음)하고 아래 명세 가운데 그 부분은 불러 쓰기로 갈음.

`params`: `teacher_thinking`(Literal visible·channel · null) · `think_max_new`(int · null) — 명령 모델·합집합 모델 맨 끝 칸 · `body_for` null 빼기 · `toolspec --write`. `selfchecks`: 34.2 받는 조건(`params.teacher_mode` · channel 거부 · k > 1 거부 · `values_present` 짝 · 문맥 ①′). `engines/vllm.py`: 틀 인자 켬(선언 off_value = true) · max_tokens = think_max_new · `split_channel` 그대로(닫힘 여부·칸 수를 줄에 실음 — 지금은 닫히지 않은 칸을 목록에 넣기만 함). `engines/fake.py`: 손잡이 `think:`(가짜 생각 칸 — 닫힘·안 닫힘·둘·특수 글자 남음 꼴). `selfrules`: `accept_think`(34.3 ③ 앞 판정) · `visible_from_thought`(④ 다듬기 넷 · P + A′ · 길이) · `SRW_HIDDEN_CITE_V3`. `selfrun`: 1차·2차 생성이 이 갈래면 위 둘을 거쳐 지금 채택 함수로 · meta `think`·`gen.max_new_think` · measure `respgen.selfrw.think` · report · `SRT_CONST_VERSIONS`. `tool.toml`: measure 한 줄 · `[parameters]` 생성 · 머리 주석(판 4 보강 4) · `[compat]` 주석. types.toml `selfrw_jsonl` 은 주석만(이 회차가 씀 — checks·requires·닫힌 목록 변경 없음). **시험**(test-engineer 분리): ⓐ 생각 닫힘 + 답 일치 → 새 응답 = P + 빈 줄 + A′ · 마지막 줄 원 답 줄 바이트 ⓑ 생각 안 초안 「답: ②」 + A 의 답 「③」(정답 ③) → 채택(초안 무시) / 반대면 answer_mismatch ⓒ 안 닫힌 생각 → too_long · 칸 둘 → think_leak · 특수 글자 남음 → think_leak ⓓ 새 응답 1,537 토큰 → too_long ⓔ 2차 생각 글 「the answer is given as C」 → cites_hidden_context ⓕ 영어 생각 → lang(원 응답 유지) ⓖ teacher_thinking 없음 → 지금 골든 바이트 같음(음성 대조 포함) ⓗ channel · 끝점 + visible · k = 4 · think_max_new 짝 없음 → param_invalid/param_value_missing ⓘ 문맥 ①′(10,240 · 4,096 통과 · 4,097 짝 계산) ⓙ mix `sft-overlay` 가 이 산출을 swap 으로 받아 통과 ⓚ status 전후 낡음 0. 어림 1 실작업일. 선행: 없음. 영향받는 도구: respgen(코드) · types.toml(주석) · mix·sft·eval(코드 없음 — mix 판 15 의 풀이 몫 판정은 따로 MX-rsn).

### 34.11 열쇠 영향 · 폐포 검사

- **열쇠**: 새 run 여덟(생성 1 · 덧씌움 1 · 파일럿 1 · 채점 5)과 새 잎만 — 기존 run 은 새 잎을 읽지 않음. 이 회차 전후 `recipe.plan_stage` 전수 덤프에서 기존 run 열쇠 차이 0 ㉠(D2-0992 회차 보고).

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 새 measure 는 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | mix `sft-overlay` swap 요구(`selfrw.*` 다섯 · `split.*` · `record.lineage`) ⊆ `selfrw_jsonl` checks(변경 없음) |
| ③ 단계 그래프 | mix `sft-pick` → respgen `selfrw`(mode rejection_rewrite · teacher_thinking visible · 교사 31B · evidence ← prep `law-clean`) → mix `sft-overlay`(← selfgen ×5) → sft `train` → eval `evaluate` ×5 — 생성 run 만 스위치 대기(R-srt), 하류는 입력 승인 전 「막힘」 |


### 34.12 계약 보완 — R-srt 구현 보고(§37.3 ②) 처리 · 구현이 정한 것 수록(2026-12-04 · contract-designer · R-srt 병합 D2-1082 뒤 · 이 절이 §34.9 와 겹치면 이 절이 이김)

**① 지문 목록 전달 기록의 자리 — (a) measure 로**(§34.9 「모든 selfrw 갈래의 report·measure 에」 ↔ §34.8 「생각 끔 run 의 열쇠·바이트 불변」 충돌 해소):
- **새 measure 이름 `respgen.selfrw.leak_list_passthrough`** = `{input_list_content_id(입력 혼합 산출 measure `mix.near_block.list_content_id` — 없으면 null), checked_here: false}` — **모든 selfrw 갈래**(rewrite · rejection · rejection_rewrite · 교사 생각 켬·끔 · 끝점 교사)에 씀. ㉠ measures.json 은 산출 content_id 재료 밖(`packages/pmodel-core/src/pmodel_core/manifest.py` 13줄 — 「디렉터리의 모든 파일 − {manifest.json, measures.json, logs/, *.tmp}」)이라 생각 끔 갈래의 기록·보고 바이트와 content_id 가 그대로다(골든 다섯 + `--selffill` 그대로 통과해야 함 — 시험).
- **정본 = 이 measure 하나**. 생각 켬 갈래 report.json 의 `leak_list_passthrough` 칸(R-srt 가 이미 넣음 — 산출 바이트에 듦)은 **같은 값의 사본**으로 두고 사후 검사가 measure 와 같은지 봄(새 검사 이름 없이 `report.shape` 의 갈래). 다른 갈래 보고에는 넣지 않음(다음 판을 올릴 때 보고 칸으로 옮길지 다시 봄).
- 받는 쪽: mix `near-allow`·`sft-overlay` 와 rl 은 이 칸을 시작 조건으로 쓰지 않음(§34.9 「사슬 추적용 기록」 그대로 · mix §54.1).
- 구현(다음 respgen 회차 — 작게): `selfrun` 의 measure 기록 · tool.toml `[measures]` 한 줄 · `artifact.measures_present` 요구는 새 산출부터(끝난 산출은 `[compat]`) · 시험(생각 끔 골든 content_id 같음 + measure 칸 있음 · 입력 혼합에 `mix.near_block` 이 없으면 null).

**② R-srt 구현이 정한 것(설계 범위 안의 결정 — §37.2 를 계약으로 수록)**:
1. **lang 판정 기준 글**: 지금 규칙(원 응답 풀이의 한글 몫이 문턱 이상일 때만 셈)을 쓰되, 원 응답이 답 줄뿐이라 기준 글에 글자가 없으면 **사용자 턴의 한글 몫**을 기준으로 함(qanswer §36.2 ⑤ 와 같은 기준) — 답 줄뿐인 기록에서 영어 생각이 lang 을 지나 학습 글이 되는 것을 막아 §34.3 ⑤ 의 뜻을 지킴.
2. **파라미터 자리**: `teacher_thinking`·`think_max_new` 두 칸은 명령·합집합 모델에서 `engine_max_model_len` **바로 앞**(toolspec 생성 순서 — resolved params 본문 순서가 이것을 따름).
3. **`respgen.think_leak`**(공통 셈)은 이 갈래에서 **보이는 글 A 에 남은 `<think>` 표지만** 셈 — 생각 칸(`<|channel>…<channel|>`)은 이 갈래의 정상 꼴이라 셈하지 않음.
4. **`think_unclosed` 칸**: 생성 줄·기록 쪽 표지는 **참일 때만** 칸이 생김(거짓이면 칸 없음 — 없음 = 닫힘).
5. **새 골든 `--selffill`**(지역 교사 `rejection_rewrite` — `pick5_full31b` 꼴, 전체·표본): §34.8 ⓐ 의 호환 증거 목록에 더함 — 이 판 뒤 respgen 소스를 바꾸는 회차는 골든 여섯(rewrite · selfgen · selfrw · selfrj · selftch · **selffill**)을 직전 HEAD `git archive` 값과 대조.

### 34.13 판정 판 2 `srt-2` — 생각 글은 학습 글에서 빼고, 검사는 보이는 답 글에만(계약 문안 2026-12-05 TH-split 회차 · contract-designer · 근거 D2-1184 진단 · D2-1222 · D2-1224 — 구현 회차 R-thsplit 대기 · 이 절이 §34.3~§34.5 · §35.12 ① 과 겹치면 **`think_rule: srt-2`(selfrw) · `answer_rule: qa-ans-2`(qanswer) 를 준 run 에서만** 이 절이 이김 — 주지 않으면 `srt-1` 바이트 그대로)

> ㉠ = 이 회차가 원문에서 읽음(`qathink.py` 1~190줄 · 산출 `output/respgen/sft-pick5-think31b-gemma-4-31b-it/01720808dbfe/measures.json` 의 `respgen.selfrw.think`). ㉢ = 진단 보고 `work/codex/data-engineer/20261205T014338Z-2251542/last-message.md`(직접 확인).

**① 진단을 한 줄 고침 — 「검사가 합쳐 봤다」가 아니라 「합친 글이 학습 글이었다」.** ㉠ `srt-1` 은 새 응답 = 생각 글 P + 빈 줄 + 보이는 답 A′ 이다(§34.3 ④ · `qathink.compose` 의 `new = f"{p}\n\n{v.text}"`). 그러니 숨은 근거 V3·lang 이 P 를 본 것은 **학습에 들어갈 글을 본 것**이라 판정 자체는 맞았다 — 31B 의 생각 글은 영어가 대부분(㉠ 닫힌 칸 한글 몫 p50 0.114 · p10 0.012)이고, 2차(정답 제시)에서는 「the given answer」 꼴이 자연스럽게 나온다. **검사 대상만 A 로 좁히고 P 를 학습 글에 그대로 두면 영어 생각 글·정답 제시 흔적이 학습 자료로 샌다.** 그래서 고칠 것은 검사 범위가 아니라 **기록 꼴**이다: 사람 결정 D2-1224 「생각 칸은 학습에서 비움 — 보이는 풀이로 옮겨 담기」대로 학습 글 = 보이는 답 글뿐, 그러면 검사도 자연히 그 글에만 건다. 이것이 `srt-2` 다.

**② `srt-1` 판정 순서 정정(계약을 코드에 맞춤 — `srt-1` 산출 바이트가 기준).** §34.3 ⑤ 의 문안(V3 → 사실 보존 → lang)과 코드가 다르다 ㉠: 코드는 지금 채택 함수(1차 `accept_rejection` · 2차 `srw-3` — 자유 글 사실 보존 `facts_lost` 와 V2 숨은 근거가 **여기서** A 로 먼저 판정) → P 특수 글자 `think_leak` → 새 응답 길이 `too_long` → V3(새 응답의 풀이 부분) → `lang` → `seq_over`. `srt-1` 은 끝난 산출(`sft-pick5-think31b` 표본)이 이 순서로 났으므로 **계약 문안을 코드 순서로 고쳐 읽는다**(§34.3 ⑤ 를 이 문단이 대신함 · 코드 무변경). 사실 보존을 A′ 로만 센다는 뜻(§34.3 ⑤ · §34.4)은 두 순서에서 같고, 다른 것은 「처음 걸린 하나」의 이름뿐이다.

**③ `srt-2` 기록 꼴.** 새 응답 = **A′ 만**(답 줄 기록은 A 의 마지막 줄을 원 답 줄 바이트로 바꾼 글 · 자유 글은 A 그대로 — 지금 규칙). P 는 학습 글·기록에 넣지 않는다(학생 토큰 수만 meta·measure 에 셈). meta 칸 집합은 `srt-1` 과 같다(`meta.selfrw.think{form: visible, rule_ref: srt-2, thought_tokens, response_tokens, thought_empty}` — `response_tokens` = A′ · types.toml record 문자열 변경 없음). qanswer 는 같은 꼴로 `rule_version = qa-ans-2`.

**④ `srt-2` 판정 순서(계약 상수 — 처음 걸린 하나 · 코드 `qathink` 의 docstring·함수 순서가 이 목록과 같아야 함 · 사후 검사가 생성 장부로 같은 판정·같은 새 응답 바이트를 다시 냄)**:

| 차례 | 대상 | 검사 → 사유 |
|---|---|---|
| 0 | 프롬프트 | 문맥 − `think_max_new` 초과 → `prompt_too_long`(보내지 않음) |
| 1 | 출력 전체 | `think_max_new` 에서 잘림 · 생각 칸 닫히지 않음 → `too_long`(A 가 없거나 불완전) |
| 2 | 생각 칸 개수 | 둘 이상 → `think_leak`(`multi_channel`) |
| 3 | **A — 생각 누출** | A 에 생각 표지(`strip_thought` 규칙)·`SRT_SPECIAL_V1` 글자 → `think_leak`(`visible_marker` · `special_left`) — **생각 글에 대해 판정하는 것은 이것 하나뿐** |
| 4 | A | 학생 토큰 > `max_new` → `too_long` |
| 5 | A(A′) | 지금 채택 순서 그대로 — 1차 `accept_rejection`(empty → no_answer_line → answer_mismatch …) · 2차 `srw-3` 답 줄 가지 · 2차 자유 글 가지(사실 보존 `srw-facts-1` 을 A′ 로 · V2 숨은 근거 포함) |
| 6 | A′ | 학생 토큰 > `SRT_RESPONSE_MAX_V1`(1,536) → `too_long`(`max_new` ≤ 1,536 이면 걸리지 않음 — 상수 뜻 유지용) |
| 7 | A′ 의 풀이 부분(답 줄 기록 = 답 줄 뺀 글 · 자유 글 = 전부) | 숨은 근거 `SRW_HIDDEN_CITE_V3`(꼴 P 는 지금 규칙) → `cites_hidden_context` |
| 8 | A′ 의 풀이 부분 | 한글 몫 < `RW_MIN_HANGUL_V1` → `lang`(기준 글 = §34.12 ② 1 그대로) |
| 9 | 학생 학습 렌더 | > `seq_len` → `seq_over` |

- `srt-1` 에서 P 를 보던 판정 셋(P 의 특수 글자 `think_leak` · V3 · lang 의 P 몫)은 **판정에서 빠지고 셈으로만 남는다**(⑥). P 는 학습 글이 아니므로 그 내용이 영어든 「given answer」를 담든 버린다.
- **「생각 글을 A 가 베꼈나」 같은 글 겹침 검사는 두지 않는다**: A 는 그대로 학습 글이므로 A 안의 영어 문장·정답 제시 흔적·표지는 7·8·3 에서 A 자체로 걸린다 — 출처가 생각 글이든 아니든 결과가 같다.
- 사유 이름·qanswer 원인 꼬리표 닫힌 목록 `qa_attempt_cause`(12)는 그대로(`srt-2` 의 사유 ⊂ 지금 목록).

**⑤ 생각 켬 추론 → 보이는 풀이로 옮겨 담기의 경로(D2-1224) — 추천 (가) 「A 를 그대로」.**

| 길 | 무엇 | 호출 | 장점 | 약점 |
|---|---|---|---|---|
| **(가) 추천** | 31B 생각 켬 출력의 보이는 답 글 A 를 그대로 학습 글로(③) | 지금 그대로 1회 | 프롬프트·호출 수 불변 — 켬/끔 비교가 **생각 켬 하나만 다른 짝**이 됨 · 31B 가 생각을 마치고 쓰는 보이는 답이 곧 「정리된 풀이」(모델 스스로 옮겨 담음) · 학습 글 = 모델이 실제로 보인 글이라 사실 보존·주장 대조가 그 글 하나만 보면 됨 · 평가 정본(생각 끔)과 같은 꼴(생각 칸 없이 바로 풀이) | A 가 짧으면(답 줄만) 풀이 몫이 늘지 않음 — ㉠ `srt-1` 표본은 채택 0 이라 A 길이를 아직 모름 |
| (나) | 생각 글 P 를 31B(생각 끔)에 주고 한국어 풀이로 요약하게 한 뒤 답 줄을 붙임 | 2회(요약 호출 추가) | A 가 짧아도 풀이를 만들 수 있음 | 새 프롬프트 판·새 차(pass)·새 사유 — 요약이 생각 글에 없는 주장을 더하거나 2차 P 의 정답 제시 흔적을 옮길 위험(검사 7·주장 대조가 다시 막아야 함) · 비교 변수가 둘(생각 켬 + 요약 지시)이 됨 · 호출·GPU 증가 |

- 추천 이유 한 줄: **(가)는 바꾸는 것이 기록 꼴 하나뿐이고 비교가 깨끗하며, (나)가 필요한지는 (가)의 재비교 측정(풀이 몫)이 알려 준다.**
- (나)로 넘어가는 조건(미리 적음): ⑦ 판정에서 R2(풀이 몫)만 떨어지고(R1·R3·R4 통과) M2(1차 정답률)가 켬 > 끔이면 — 「생각은 정답을 돕지만 보이는 글이 짧다」 — (나)를 다음 설계 회차 후보로 사람에게 올림. 이 판에서는 짓지 않음.

**⑥ measure · 보고(`srt-2` run 에만 — `srt-1` 과 생각 끔 run 은 바이트·measure 불변).**
- `respgen.selfrw.think` 는 같은 칸에 `rule: "srt-2"` · `response_tokens` 뜻 = A′ · **새 하위 칸 `diag`**(판정 아님 — D2-1184 의 「원인을 구절로 확인 못 함」을 막는 셈): `{thought_v3_hits(P 에 V3 를 걸었다면 걸렸을 수 · 걸린 꼴별), thought_lang_low(P 한글 몫 < 문턱 수), thought_special(P 특수 글자 수), a_rationale_tokens{p50, p90}(A′ 풀이 부분 학생 토큰 — 경로별), by_reason_stage{3|4|5|6|7|8|9: n}}`. measures.json 은 산출 content_id 밖(§34.12 ①).
- report outcomes(원 응답 유지 줄에만 · selfrw `srt-2` run 에만): `cand`(떨어진 A′ 글 — NFC) · `hit`(7 에서 걸린 조각 · 꼴 · 3 에서 걸린 표지). 받는 쪽 없음(진단용) — 보고 꼴 사후 검사 `report.shape` 의 갈래.
- qanswer 는 지금 measure `respgen.qanswer.*` 에 같은 `diag` 하위 칸만(`answer_rule: qa-ans-2` 일 때).

**⑦ 재비교 설계(D2-1222 — 시범 전 · 비교 진단 전용 · 학습 투입 아님).**
- **대상**: pick5 표본 200(지금 `sft.selfrw.sample` · `--limit 200` 과 같은 id 집합 — 1차 제작물을 학습에 쓰지 않는 원칙과 별개로 **진단용으로만**; 새 산출은 어떤 mix run 도 받지 않음 — 레시피에 소비자 줄을 두지 않는다).
  - 켬 = 새 run(`srt-2` · 나머지 파라미터는 `pick5_think31b` 와 같음). 끔 = **이미 있는** `sft-pick5-full31b` 표본 산출(재실행 없음 — 같은 id·같은 답 줄/자유 글 구분 ㉢ 진단 보고 → 비교 스크립트가 다시 확인, 어긋나면 비교 중단). 참고 칸 = 12B 자기 재작성 표본(판정에 쓰지 않음).
- **지표(모두 경로별 셋을 섞지 않고 — 「정답 없이 맞힌」·「정답 제시 재작성」·「사실 보존 재작성」, §34.5 규칙)**:
  - M1 적용 수(/200) · 원 응답 유지 사유 분포
  - M2 1차 정답률(정답을 주지 않은 1차에서 답 줄이 맞은 수 / 답 줄 기록 수 — 다른 판정 전 셈) — 생각 켬의 직접 효과
  - M3 풀이 몫 = 답 줄 기록 중 답 줄 앞 풀이 ≥ 32 학생 토큰 몫(`rsn-1` · `respgen.selfrw.rationale` · 적용 기록 기준과 산출 전체 기준 둘 다)
  - M4 길이 = 새 응답 학생 토큰 p50·p90
  - M5 결함률 = **inspector 맹검 판정**(gpt-oss 주장 대조 `qa-claim-1` 은 qanswer 에만 있고 selfrw 기록엔 근거 원문 자리가 고르지 않아 새 코드가 필요 — 이번엔 inspector): 두 팔의 **적용 기록 전부**(어림 ≤ 400 — 표본 잡음을 피하려 전수)를 팔 이름을 지우고 섞어(고정 seed) 한 장에. 항목마다 질문(사용자 턴)·정답·원 응답·새 응답을 보이고 축 다섯 — ⓐ 사실 오류(정답·원 응답·질문과 모순) ⓑ 근거 없는 단정(질문·원 응답으로 뒷받침 안 되는 조문 번호·판례·수치) ⓒ 풀이와 답 줄 불일치 ⓓ 정답 제시·프롬프트 흔적 ⓔ 영어 문장·생각 표지. 하나라도 = 결함. 표·지시서 준비와 집계는 data-engineer 검증 스크립트(`work/` — 운영 경로 아님), 판정은 inspector(§35.26 과 같은 맹검 세션 규칙).
  - M6 짝 선호 = 두 팔 모두 적용된 id 에서 inspector 가 두 응답(좌우 무작위)을 보고 「정답을 더 잘 뒷받침하고 결함이 적은 쪽」(같음 허용).
  - M7 비용 = 표본 `respgen.wall_seconds` × 엔진 수(GPU-시간) · `respgen.extrapolated_full`.
- **판정 규칙 — 「켬이 낫다」(미리 적음 · 수치는 추천값, 사람 확인 대상)**: 넷 모두.
  - R1 결함: 켬 결함률 ≤ 끔 결함률 + 2%p(n ≈ 180 에서 1~3 건 차이는 잡음) **그리고** 켬의 ⓓ·ⓔ 결함 0(이번 고침의 대상).
  - R2 풀이: 켬 M3 ≥ 0.50(D2-0999 하한과 같은 눈금) **그리고** 켬 M3 > 끔 M3.
  - R3 수율: 켬 M1 ≥ 끔 M1 × 0.9.
  - R4 짝 선호: 켬 이김 > 켬 짐.
  - 결과: 넷 모두 → 켬 채택(D2-1224 확정 조건 충족 — 전체 실행·qanswer `qa-ans-2` 로) · R2 만 떨어지고 M2 켬 > 끔 → ⑤ (나) 후보 보고 · 그 밖 → 끔 유지(Q2-284 [1] 은 끔). 비용 M7 은 판정에 넣지 않고 같은 표에 보고(전체 어림이 끔의 몇 배인지).
- 비교 표·inspector 판정 원본은 진단 보고로 남기고 장부에 결과만 적는다(수치 정본 = 두 산출의 measures.json · 판정 집계 파일).

**⑧ 호환 · 판(§35.29 선례 — 규칙 판 파라미터로 가둠).**
- 새 파라미터 **`think_rule`**(selfrw · `null` | `srt-2` · `teacher_thinking` 이 없으면 주면 `param_invalid`) · **`answer_rule`**(qanswer · `null` | `qa-ans-2`). `null` 이면 resolved params 본문에서 빠짐 → 기존 run 열쇠·산출 바이트 그대로(`srt-1` · `qa-ans-1`). 자리 = `teacher_thinking`·`think_max_new` 바로 뒤(§34.12 ② 2 와 같은 규칙 — toolspec 생성 순서).
- 상수: `SRT_CONST_VERSIONS` 불변 · 새 사전 **`SRT2_CONST_VERSIONS`**(`srt-2` · `SRT2_ORDER_V1`(④ 표의 차례 이름 목록) · `SRT_SPECIAL_V1` · `SRT_RESPONSE_MAX_V1` · `SRW_HIDDEN_CITE_V3` · `RW_MIN_HANGUL_V1`) — `srt-2` run 의 `logs/contract_constants.json` 에만.
- 증거: 골든 여섯(§34.12 ② 5) + `tests/test_srt.py` 의 `srt-1` 골든 + qanswer 골든(`tests/qg_compat_golden.py`)을 구현 직전 HEAD `git archive` 값과 대조(같아야 함) → respgen `[compat].commands` 에 `selfrw`·`qanswer` 그대로, `contract_version` 5 그대로(판 안 보강). 골든이 다르면 §35.29 ③ 과 같이 처리(피할 경로).
- types.toml: record 문자열·닫힌 목록 변경 없음(③ · ④ 끝). `rule_ref`·`rule_version` 값 설명 주석에 `srt-2`·`qa-ans-2` 를 더하는 것은 구현 회차가 test-engineer 와 한 커밋으로(이 문안 회차는 고치지 않음).
- 사후 검사: 지금 갈래 그대로 + `rule_ref ∈ {srt-1, srt-2}`(run 의 `think_rule` 과 같아야 함) · `srt-2` 기록의 새 응답 = 생성 장부로 다시 지은 A′ 바이트(P 가 들어 있지 않음의 증거 — 새 검사 이름 없이 지금 재판정 갈래).

**⑨ 레시피 · 설정(구현 회차와 한 커밋 — 이 회차는 문안만).** respgen_selfrw_gemma 에 새 run `pick5_think31b_split`(= `pick5_think31b` 의 consumes·params 그대로 + `think_rule`) · 산출 이름 `sft-pick5-think31b-split-gemma-4-31b-it` · 보고 `…-split-report-…` · **소비자 없음**(주석 「비교 진단 전용 — 학습 투입 아님」). 설정 잎 `sft.selfrw.teacher_think_rule: srt-2`(갈래 정의 값 — 사람 값 아님 · 그 run 만 `params_from_config` 로 읽어 다른 run 열쇠 불변) · 켜기 스위치는 `think_ready` 꼴의 새 잎(구현 커밋과 함께 true).

**⑩ 구현 회차 R-thsplit(tool-builder respgen — 시험은 test-engineer 분리 · 어림 1 실작업일).** `qathink` 에 규칙 판 갈래(`compose`·`judge` 가 `rule` 을 받아 `srt-2` 면 새 응답 = A′ · 판정 ④ 표 순서 · P 판정 셋을 `diag` 셈으로) — `srt-1` 경로는 한 줄도 바꾸지 않고 docstring 의 `srt-1` 순서를 ② 와 맞춤 · `params`(`think_rule`·`answer_rule` · toolspec `--write`) · `selfrun`(think 갈래에 rule 전달 · `ThinkTally` 의 `diag` · report outcomes `cand`·`hit`) · `qarun`(`answer_rule` → `qa-ans-2` · `rule_version`) · `selfchecks`(⑧ 사후 검사) · 상수 사전 `SRT2_CONST_VERSIONS` · 레시피·설정(⑨). 시험: 골든 대조(⑧) · 음성 대조 넷 — P 에 「the given answer」·영어만 있고 A 가 깨끗하면 `srt-1` 은 떨어지고 `srt-2` 는 적용 · A 에 영어 풀이 → `lang` · A 에 `<|channel>` → `think_leak` · `srt-2` 기록에 P 를 덧붙인 사본 → 사후 검사가 잡음. 그다음 조율자: `pmodel run respgen_selfrw_gemma --run pick5_think31b_split --limit 200` → data-engineer 비교 표(⑦ M1~M4·M7) + inspector(M5·M6) → ⑦ 판정 → 사람 보고.

## 35. 판 5 문안 — 문답 생성 명령 셋 `qgen` · `qverify` · `qanswer`: 용도 셋(CPT 닫힌책 · SFT 기출꼴 · RL 검증 보상)을 한 코드로(계약 문안 2026-12-04 · contract-designer 3회차 — 구현 회차 R-qg 대기)

> 〔2026-12-05 R-qg-crit(장부 D2-1185 · 보정 R-qg-crit-fix — 리뷰 `work/codex/plan-review/20261205T020340Z/REPORT.md` 「조건부 승인(조건 4)」(이하 「리뷰 020340Z」) · 감사 CR1~CR10(D2-1186) · 계약 문안 — contract-designer) — 사람 지시 「CPT 문답과 SFT/RL 문답 평가 기준은 달라야 한다. police_bench 의 평가 기준을 그대로 쓰면 안 된다」 · 조율자 추천(생성 단계 병목 고침을 기준표 재설계와 묶음) 「추천대로」: 용도별 기준표 판 2(35.4) · inspector 판 2 층·축(35.26 ②′·⑤′) · 생성 단계 고침 `qg-gen-2`(35.27) · 포괄률 지표(35.28) · 호환(35.29) · 재측정 계획(35.30) · 구현 범위 R-qg-crit(35.31) · 열린 결정 Q2-280·281(35.25)〕

> 근거: 사람 결정 **D2-1007**(CPT 담금질 문답을 청크별로 최대한 다양하게 · 닫힌책 한정 · SFT/RL 문답도 적극 생성) · **D2-1010**(생성기 = Gemma-4-31B-it) · **D2-1012**(정답·근거 검증·판정자 = gpt-oss-120b — 외부 끝점, Qwen 122B 는 참고 비교 행만) · **D2-1013**(전체 단계는 police_bench 를 따르고 평가·채택 기준은 용도 셋으로 각각 최적화 — 코드 하나, 다른 것은 게이트 문턱·꼴 집합·검증 깊이) · 열린 결정 **Q2-267~272**(추천값으로 진행 — 사람 확정 전) · 조사 정본 `docs/research/2026-12-04_police-bench-lessons.md`(이하 「교훈」 — §0 교훈 10 · §1 틀 · §3 불량 유형 · §4 CPT 설계 · §5 SFT/RL 설계 · §6 사람 값) · plan-reviewer 교훈 문서 리뷰 `work/codex/plan-review/20261204T084019Z/REPORT.md`(「조건부 승인(조건 4)」 — 이하 「리뷰 084019Z」) · 재설계 `docs/plan/2026-12-03_redesign-google-pipeline.md` §2.2·§10.1 S1-6~S1-8 · 지문 차단 mix.md §54(`ndb-1`·`near-allow`) · 풀이 몫 mix.md §52(`rsn-share-1`, D2-0999) · 교사 생각 켬 §34(`srt-1`) · 전량 덮기 §32(`srjr-1`) · 끝점 교사 §28 · qagen.md(판 3.x — 코드 정답 구간·사실 묶음) · D2-0048 · D2-0049.
>
> 〔2026-12-04 같은 날 고침 — plan-reviewer 재검토 `work/codex/plan-review/20261204T090156Z/REPORT.md` 반영: ① 확대 판정 조건 셋 분리(35.17 ⑤) ② SFT 효과 갈래 = 덧붙임이 아니라 교체 몫(mix §55.2 `gswap-1`) ③ 용도 간 겹침 `qv-xmode-1`(35.13 ①′) ④ RL O/X 짝 단위 `ox_pair`·우연 0.5(35.7) ⑤ 첫 파일럿 거름 권한 표(35.10) ⑥ 감사 추정 방법(35.16 ④′) · 빠진 것 = SFT 풀이 결함 분자(35.16 ⑦)·생산자 검사 이름 일치(35.14·35.24)〕 〔같은 날 두 번째 재검토 `20261204T091111Z` 반영: ① 감사 판정 셈을 단순 무작위·청크당 1 문항 표본의 (k, n) 이항 정확 상한 하나로(35.16 ④′) ② 용도 간 대조 재료 = RL 출발 모델이 실제 학습한 기록(`start_mix`·`start_trained` — 35.13 ①′) ③ 교체 몫 토큰 분모를 층으로·공통 기록 내용 해시·학습 뒤 `trained-ids` 대조(mix §55.2) ④ 확대 판정 표에 대상 실행·기준점 명시, 선택지는 Q2-273 한 곳(35.17 ⑤) ⑤ 거름 권한 두 시점의 인수 조건(35.23 ⓑ) · 빠진 것 = 생성 비용 상한(35.17 ⑤)〕 〔여섯 번째 재검토 `20261204T094030Z` 반영 — 리뷰어 대안 그대로(새 장치 없음): 공통 기록 양방향 판정 · 기준 혼합 목록 판 대조(`leak_list_mismatch`) · 대조군 잇기는 직접 일치만(`swap-apply` 시작 전) · 층별 손실 토큰 상대 차이 보고 필수 · 걸어 보기 다른 경우 셋(mix §55.2.1)〕 〔다섯 번째 재검토 `20261204T093340Z` 반영 — 범위 mix §55.2·레시피: SFT 교체 갈래를 `swap-plan`·`swap-apply`·`swap-exposure` 로 다시 씀(대조군 = 기존 학습 그대로 · 짝 표 · 되새김 포함 공통 대조 · 노출 0 처분 · 학습 전 불성립이면 두 갈래 GPU 없음 · 걸어 보기 mix §55.2.1) · 레시피 qverify 초안에 학생 참조〕 〔네 번째 재검토 `20261204T092739Z` 반영: ① 두 단계 승인 — 생성 허가(사람)·묶음별 투입 승인(그 산출 content_id 모집단 감사)(35.16 4′ ② · 35.17 ⑤) ② RL 저장점 세 값 전달·같은 실행 다른 바퀴 거부(35.13 ①′ · 35.22 ⑤) ③④ 층별 노출량 읽기 전용 명령·손실 토큰·재학습 조건화(mix §55.2) · 빠진 것 = 검증 방식 대조 네 칸 가중(35.17 ③)〕 〔세 번째 재검토 `20261204T091750Z` 반영: ① 품질 파일럿 = 진단, 승인 감사 = 확정 채택 묶음 문항 id 같은 확률 비복원 추출 + 초기하 상한(35.16 표·4′) ② RL 출발 저장점 = `start_trained` 의 `ids.json.checkpoint.content_id`(실행 칸은 `ids.json.run.trace_content_id` — 35.13 ①′ · 35.22 ⑤) ③ 대조군 재사용 = 전체 기록 학습 입력 순서 해시 + 학습 뒤 대조(mix §55.2) ④ 생성 허용 범위 한 곳(35.17 ⑤) ⑤ 비용 단가 분모 = 채택 학생 토큰(35.15 · 35.17 ⑤) · 빠진 것 = 빈 층·교체 0 처분 · ±2% 시범값(mix §55.2 ④)〕
>
> 이 절은 **계약 문안**이다. tool.toml·`[parameters]`·코드·types.toml 새 타입·레시피 실단계·config 실키는 구현 회차 R-qg 가 시험과 한 커밋으로 넣는다(35.23). 레시피 단계·설정 잎은 이 회차에 **주석 초안**으로만 둔다(35.22 — 도구에 없는 명령·역할을 쓰는 단계는 레시피 로더가 거부, config 실키는 cf1 선언 집합 밖). 수치 표기: ㉠ = 이 회차가 원문(설정·코드·승인 산출)에서 셈 · ㉡ = 문서에서 읽음(교훈 문서의 police_bench 값은 모두 ㉡ — 그 저장소 문서 값) · ㉢ = 남에게 들은 값(옮기지 않고 「직접 확인」). **봉인·개발 기출 문항 글은 이 문서·설정·산출·보고 어디에도 싣지 않는다**(D2-0691·0692 — 지문·건수·길이만).

### 35.1 한 줄 요약 · 하는 일 · 하지 않는 일

원문 청크(chunk 산출)에서 **코드가 정답 자리를 먼저 고르고** 31B(지역 vLLM)가 재료 계획과 질문 글만 쓴 문답 후보를 한 번 저장한다(`qgen`). 그 후보를 **gpt-oss-120b(끝점)가 맹검으로 풀고 보기마다 반박 원문 구절을 대고**, 코드가 그 답·구절·범위·양태를 대조해 용도별 문턱으로 거른 뒤 중복·평가 누출을 뺀다(`qverify`). SFT 용도만 31B 가 생각 켬으로 「보이는 풀이 → 답 줄」 응답을 쓰고 gpt-oss 가 풀이의 주장마다 원문 대조를 한다(`qanswer`).

| 한다 | 하지 않는다 |
|---|---|
| 용도 셋(`cpt`·`sft`·`rl`)을 **같은 함수·같은 기록 꼴·같은 측정값 이름**으로 — 용도 프로필(설정 덩이 하나)이 바꾸는 것은 꼴 집합·검증 깊이·문턱뿐(교훈 §4.0.3) | 용도마다 검사를 따로 짜기(police_bench D-0125 「판 사이 코드를 옮기면 27곳이 조용히 틀린다」 ㉡ 교훈 §4.0.3) |
| 정답은 **코드가 원문에서 고정**할 수 있는 꼴을 우선(교훈 교훈 1 — 흔들림 40% → 2~10% ㉡) | 모델이 정답을 정하는 자유 생성 꼴을 CPT 기본으로(교훈 §4.9) |
| gpt-oss 는 **답이 코드로 대조되는 일만**(맹검 풀이 · 반박 구절 인용 · 축별 예/아니오 닫힌 질문) | gpt-oss 에 총평·점수 판정을 맡기기(7축 총평에서 정답 축 결함 53 중 2 만 잡음 ㉡ 교훈 §5.3) · 같은 계열(31B) 다수결을 관문으로(다수결만 통과분 흔들림 50% ㉡ 교훈 §5.7) |
| 버린 문항도 사유와 함께 장부에 남기고, 검증에서 한 번 어긋난 문항은 꼬리표로 남겨 감사 표본에 섞음(헛경보율을 계속 잼 — 교훈 §5.3 ⑤) | 판정 통과율을 품질로 보고하기(교훈 교훈 3) · 문항 글 사후 윤문(교훈 교훈 9) |
| 산출은 **새 산출**(후보 · 검증분 · 응답 기록) — 받는 mix·trainset 이 각자 거름·혼합 | 다른 단계 산출을 고치거나 다시 돌리기(D2-0048) · 기존 qagen 산출·규칙 변환 문답(trainset `cpt`)을 바꾸거나 지우기 — 둘 다 **대조군으로 그대로**(35.17) |
| 확대·대체는 **파일럿 → 감사 → 사람 결정** 뒤에만(35.17 · 리뷰 084019Z 지적 1) | 감사 통과만으로 대량 생성·담금질 대체에 들어가기 — 열린 결정 Q2-273 |

### 35.2 어디에 · 왜 명령 셋인가(설계 범위 안의 결정 — 장부 기록 요청)

1. **respgen 안에 둔다**(재설계 §2.2 「respgen 판 5 — 새 명령 `qgen`」 · D2-1013 「respgen `qgen` + 검증자 gpt-oss-120b」): respgen 은 이미 31B 지역 엔진(§28 (가) · 문맥 상한 §31 · 생각 켬 §34), 끝점 전송(`openai_http` — §28 (나)·§29), 검증기 묶음(`packages/pmodel-verify`), 답 줄 판정(`srw-split-1`·`rsn-1`)을 가진다. qagen 은 원격 끝점·에이전트 하네스 길(D2-0441)이고 엔진 사본이 진행 중 단계와 같아(§2) 31B 지역 생성을 넣으면 그 단계 산출이 낡는다.
2. **qagen 의 「같은 모델 왕복 답·판정」(D2-0442)은 이 명령들에서만 쓰지 않는다**(D2-1012 가 판정자를 다른 계열로 정함 · 교훈 §4.8 (나)). qagen 도구·산출·계약은 그대로 동결(참고 행 — D2-1010 「기존 Qwen 122B 생성 산출은 참고 행으로 남기고 새 생성으로 대체」). qagen 의 코드 정답 구간 추출(`qakit`)·깨진 문장 거름(`garbled_reason`)·법령 이름 확인은 **공용 사본**(사본 sha 대조 시험 — mix `rsnshare` 선례)으로 가져온다.
3. **명령을 셋으로 나눈 까닭**(spine·비용·리뷰 대안):
   - ⓐ **장비가 다름**: 생성은 31B 지역 GPU(장마다 엔진 하나), 검증은 gpt-oss 끝점(이 서버 GPU 없음). 한 run 으로 묶으면 끝점 대기 동안 8장이 논다.
   - ⓑ **spine 끝점 규칙**: 끝점 env 는 파라미터 `model` 이 `name` 있는 표(each_model run)일 때만 붙고, 같은 이름의 소비 역할이 있으면 그 파라미터를 덮는다 ㉠(`runner._endpoint_env` · `recipe.plan_stage`). 그래서 31B 는 새 소비 역할 **`generator`**(체크포인트)로, gpt-oss 는 each_model 파라미터 **`model`**(등록부 항목 — `use: generator`, 끝점 글을 만드는 모델이라는 spine 의 뜻 그대로)로 받는다.
   - ⓒ **후보를 한 번 저장하고 검증 방식을 짝지어 비교**(리뷰 084019Z 「대안 하나」 채택): 같은 후보 산출에 「제안 검증(코드 고정 + gpt-oss 맹검 두 번)」과 「종전 추천 검증(교사 k=4 다수결 + 인용 일치 — Q2-254 (가))」을 각각 걸어 판정이 갈린 층을 감사한다 — 31B 재생성 없이(35.17 ③).
   - ⓓ **응답은 검증 통과분에만**: SFT 응답(31B 생각 켬)은 비싸므로 검증을 지난 문항에만 쓴다(교훈 §0.1 ② — 엄격 기준 수율 27~35% ㉡ 이면 응답을 먼저 쓰면 2/3 를 버림).
   - RL 과제 렌더(평가 렌더와 바이트 같은 사용자 턴 + 보상 칸)는 **이 도구가 하지 않고** trainset `exam_rl`(rl.md §3 (가) — 다른 설계자 절)이 `qverify` 산출을 받아 한다(35.22 「rl·trainset 쪽 요구」). 평가 지시 글 사본을 한 곳(trainset)에만 두기 위함.

### 35.3 공통 틀 — police_bench 단계 대응(교훈 §4.0 표를 계약 자리로)

| police_bench 단계(교훈 §1.1 ⑤ · §4.0) | 이 계약의 자리 | 규칙 판(계약 상수) |
|---|---|---|
| ① 쪼개기 — 구조 우선 청킹 · 「추출 깨짐」 출제 안 함 | chunk `split`(있음 — 상한 `chunk.max_chars` 2,000자 ㉠) · 깨진 문장은 후보에서 뺌(qakit `garbled_reason` 사본) | — |
| ② 규정·재료 뽑기 — 규범 슬롯 · G1 쟁점 계획(`k_point`·`a_point`·`scope`) · 고르지 않는 재료 | `qgen` 재료 계획(35.6) — 코드 후보 + 31B 계획(사실마다 `scope` = 원문 한정 문구 **그대로**), 사실 없으면 빈 계획 허용 | `qg-plan-1` |
| ③ 문제 만들기 — 모델 칸(emits) / 프로그램 칸(program_fills) · 정답 위치는 조립 때 코드 | `qgen` 꼴 배정·생성·정답 고정·보기 섞기(35.7~35.9) | `qg-assign-1` · `qg-gen-1` · `qg-key-1` · `qg-shuffle-1` |
| ④ 불량 거르기 — 결정론 검사 · 유일성 관문 · 표면 단서 감사 · 새 검사 채택 규칙 | `qgen` 코드 검사(35.10) → `qverify` gpt-oss 맹검·반박 구절·닫힌 질문 + 처분 + 중복·누출(35.11·35.13) | `qg-check-1` · `qv-1` · `qv-dedup-1` · `ndb-1`(mix §54 사본) |
| ⑤ 평가·판정 — 1차 평가 · inspector(개발 전용) · 전문가 검토(결함 코드·층화 표본·심은 결함) · 사전등록 | 측정값(35.15) + data-engineer·opus 두 감사자 검수(D2-0804 — 35.16) + 사람 결정(35.17) | `qa-audit-1` |
| (SFT 응답) — 「보이는 풀이 → 답 줄」 · 풀이 주장 대조 | `qanswer`(35.12) | `qa-ans-1`(`srt-1`·`srjr-1` 재사용) · `qa-claim-1` |

가로지르는 계약(교훈 §4.0 「가로지르는 계약」 그대로): **문항 봉투**(id · 원천 계보 — 문서·청크 해시 · 근거 구간 좌표 · 생성기 이름·판·프롬프트 해시·표집 값 · 검사 결과) = 35.14 기록 꼴 · **채점 함수 없는 꼴 금지**(꼴마다 검증기 이름 — 35.7 표) · **자기신고 난이도 금지**(난이도는 실측 꼬리표뿐) · **결함 코드 목록**(35.16) · **사전등록**(통과선은 값 보기 전 — 35.16·35.17) · **동일·유사 시도 반복 금지**(새 파일럿 회차는 가장 가까운 지난 회차와의 실질 차이 하나를 장부에 적어야 돎 — 35.17 ④).

### 35.4 용도별 기준표 — 계약 표(판 2 지침 · 〔2026-12-05 R-qg-crit — 사람 지시 「CPT 문답과 SFT/RL 문답 평가 기준은 달라야 한다. police_bench 의 평가 기준을 그대로 쓰면 안 된다」 · 장부 D2-1174·1176·1178·1183 · 리뷰 013648Z 조건 1〕)

판 1 표(D2-1013 ② — 교훈 §4.0.2 표 (1)~(3) 을 같은 행·「필수/완화/불필요」로 옮김)는 police_bench **평가 문항**(변별·정답 하나·보기 균형)의 기준을 세 용도에 같은 행으로 깔아 둔 것이었다. 세 용도는 학습 목적이 다르다 — **CPT = 원문 사실을 닫힌책으로 꺼내게 하는 지식 주입 · SFT = 기출꼴 출력과 결정적 조건을 적용한 풀이 · RL = 보상기가 옳은 답만 보상**. 그래서 판 2 는 행을 용도마다 따로 짓고(35.4.1~35.4.3), 행마다 근거와 「판 1 에서 무엇이었고 왜 바꾸나」를 붙인다(police_bench 에서 그대로 옮긴 기준의 목록은 35.4.4). 문턱의 정본은 설정(35.18) 또는 계약 상수 — 이 표는 자리만 가리킨다(수치를 두 곳에 두지 않음).

- **적용 시점**: 판 2 지침은 규칙 판 파라미터(`gen_rule = qg-gen-2` · `verify_rule = qv-2` · `axes_rule = qg-insp-2` — 35.29)를 준 run 에만 적용한다. 첫 개발 파일럿의 승인 산출(qgen·qverify·inspect — 판 1)은 판 1 기준으로 읽고 다시 짓지 않는다.
- **열린 결정 전 읽는 법**(〔CR2〕 Q2-280·Q2-281 — 사람 결정 전): 판 1 의 목표·판정은 **그대로 둔다** — CPT 청크당 서로 다른 꼴 넷 목표(사람 결정 D2-1007 「4종 이상」)와 그 알림(Q2-275) · 용도별 감사 허용률 한 분자(Q2-269). 아래 표의 새 지표(출제 가능 사실 포괄 · 회상 단서 다양성)와 종류별 셈(SFT 풀이 결함 · RL 보상기 오판)은 **보고로 병기**하고, 사람이 각 물음의 (가)를 고르면 그때 주 지표·별도 분자로 승격한다(승격은 새 규칙 판 — 판정이 바뀌므로).
- **근거 약칭**(㉡ 모두 아래 문서에서 읽음 — 이 회차는 논문 원문을 다시 열지 않음): [R] plan-reviewer 선행 연구 검토 `work/codex/plan-reviewer/20261205T010205Z/last-message.md`(D2-1174) · [P] 중복 탈락 32쌍 대조 `work/codex/data-engineer/20261205T010842Z/last-message.md`(D2-1176) · [G] 생성 단계 병목 진단 `work/codex/data-engineer/20261205T011824Z/last-message.md`(D2-1178) · [I] inspector 첫 판정 `output/respgen/qgen-cpt-pilot-inspection/dbc14e175001/inspection.json`(D2-1183) · 논문(출처는 [R] 의 목록): [1] Synthetic Continued Pretraining(EntiGraph, arXiv:2409.07431) [2] Physics of Language Models 3.1(arXiv:2309.14316) [3] The Reversal Curse(arXiv:2309.12288) [4] Instruction Pre-Training(arXiv:2406.14491)·Self-Instruct(arXiv:2212.10560) [5] LIMA(arXiv:2305.11206) [6] EDGE 오답 생성(COLING 2020) [7] DAPO(arXiv:2503.14476) [8] Gemma 자료 형식·미세조정 권장(gemma.ai/tuning).

#### 35.4.1 CPT — 지식 주입(닫힌책 회상)

| 행 | 기준(판 2) | 집행 자리 | 근거 | 판 1 → 바꾼 까닭 |
|---|---|---|---|---|
| 사실 정확 | 정답이 원문상 맞음 · 원문 구간과 **뜻이 같은 다른 표현도 정답**(동치 허용) | 코드 정답 고정(35.9 ①) + gpt-oss 맹검(35.11 ④ cpt 줄) · inspector `answer_correct` | [R] 「정답 확정 — CPT 동치 허용」 · [I] answer_correct 결함 2/18 | 판 1 「완화 — 맹검 일치」 는 평가 문항의 정답 하나 절차. 회상 학습은 글자가 아니라 사실을 배우므로 동치 허용을 명시 |
| 질문 확정(새 행) | 질문만으로 묻는 대상·답의 종류(사람·기간·횟수 …)·기준(시점·기산점·기간 단위)이 하나로 정해짐 | inspector `question_determinate`(35.26 ⑤′) | [R] 「`closed_book_named` 고침 — 질문만으로 주체·시점·대상 식별」 · [I] 첫 판독 language 실패 10 가운데 5 가 물음 초점·기준 불명(사유 글 ㉠) | 판 1 은 이 결함이 「언어」 행에 섞여 셀 자리가 없었음 |
| 원문 근거 | 정답·근거 문장 좌표 = 청크 글(구조 규칙 100%) + 명제가 그 문장에서 도출됨 | `qg.span_in_chunk` · inspector `grounded` | §35.11 · D2-1170 | 유지 |
| 범위·양태 | 시점·주체·대상·예외·「~의 경우」가 **질문 안에** 있음 · 의무/재량/금지 원문대로 | `qg.modality_kept`(탈락) · `qg.scope_kept`(보고만 — 승격 규칙 35.10) · gpt-oss 축 질문(보고만 — 35.27 ⑥) · inspector `scope_kept`·`modality_kept` | 교훈 5 · [I] scope_kept 결함 4/18 · 검증자 `scope_narrow` 재현율 0 | 유지 — 가장 큰 잔존 결함 자리. `qg.scope_kept` 승격 여부는 확인 표본 판정으로 잼(35.30) |
| 닫힌책 자기 완결 | 법령·개념·문서 이름 명시 · 지시어 없음 · **판례 법리 = 법원·판결 표지 · 저자 주장 = 출처 표지**(35.27 ①) | `qg.self_contained`·`qg.key_named` · 새 `qg.source_attributed`(탈락은 새 `plan_span` 경로만 · 기존 후보 경로는 보고만 — 35.27 ①) · inspector `closed_book_named`(출처 하위 코드 `A1`·`A2` — 35.26 ⑤′) · 〔QG-attr 회차 2026-12-05 — 판 3 후보: 「어느 판결·논문·법령인지」 특정 표지 `qg.source_specific` → 35.32〕 | [G] KCI 유효 사실 14 전부·판례 24 중 23 이 후보 없음 · [G] 「위험: 저자의 해석을 확정 법리로」 | 판 1 「형식」 행의 CPT 몫을 가름 + 새로 여는 판례·논문 길에 출처 표지 |
| **출제 가능 사실 포괄**(새 — 보고 · Q2-281 (가)를 고르면 주 지표로 승격) | 청크의 출제 가능 사실(35.28 ①) 가운데 채택 문항이 닿은 몫 — 원천별, 분모 셋을 갈라 보고 | measure `respgen.qverify.coverage` 판 2 칸 · inspector 청크 판독 `fact_coverage`(35.26 ⑤′) | [1] 원천 속 관계를 여러 맥락으로 학습 · [R] 「빠진 것 — 포괄성의 분모」 · [G] 0건 청크 39/48 | 판 1 에 없음 — 판 1 은 남은 문항의 질만 보아 지식이 얼마나 들어가는지 셀 수 없었음 |
| **회상 단서 다양성**(새 — 보고) | 같은 사실의 두 문항은 **다른 회상 단서**(다른 방향·다른 조건으로 같은 사실을 꺼냄)일 때만 둘 다 의미가 있음 · 역방향은 역으로 물어도 답이 하나로 정해질 때만 | inspector 쌍 판독 `recall_cue_distinct`(35.26 ⑤′) · 보고 `respgen.qverify.chunk_forms`(진단) | [2] 표현 다양성과 지식 꺼내기 · [3] 역방향 회상은 저절로 생기지 않음 · [P] 32쌍 가운데 다른 단서 3 | 판 1 「다양성」 = 청크당 서로 다른 꼴 수(목표 4 — 사람 결정 D2-1007 · 알림 Q2-275) — **결정 전까지 그대로 유지**. 꼴 수는 단서 다양성의 대리일 뿐이라 단서를 직접 재어 **보고로 병기**. 꼴 수 목표를 보고로 내리고 포괄·단서를 주 지표로 올릴지는 **Q2-281** |
| 중복 | 문자 복제·같은 단서 반복은 하나만(`qv-dedup-1` 문턱 그대로) · 같은 사실 다른 꼴은 중복 아님 · 자리마다 하나를 남길 때 **답을 질문에 드러내지 않고 회상을 요구하는 후보 먼저** | `qv-dedup-1` · 자리 고르기 `qv-pick-2`(35.27 ⑤) | [P] 복제 19·같은 단서 10·다른 단서 3 — 중복 문턱은 병목 아님, 결산보고 짝에서 답을 써 준 후보가 이김 | 문턱 유지(바꿀 관측 근거 없음 [P]) · 남길 쪽 순서만 고침 |
| 누출 차단 | 다섯 평가 몫 지문 적중 0 | 35.13 책임 표 | §35.13 | 유지 |
| 언어 | **문장 호응이 깨져 뜻이 둘 이상으로 읽히거나(L2) 생각 누출·원문에 없는 외국 문자(L3)** 만 결함 · 정식 약칭·법령명·조문 표기 차이·원문에 있는 외국 약어·한자 병기·어색하지만 뜻이 하나인 문체는 결함 아님 · 물음 초점이 흐린 것은 「질문 확정」 행 | `qg.lang`·`qg.think_leak` · inspector `language`(하위 코드 L2·L3 — 35.26 ⑤′) | [R] 「언어 — 의미를 보존하는 정식 약칭·외국 문자는 탈락에서 제외」 · [I] 첫 판독 language 실패 10 — 물음 초점 5 · 서술어·연결어 빠짐 5 · 약칭·외국 문자 0(사유 글 ㉠) | 판 1 「의미 흐림만 결함」 을 판정자가 넓게 읽어 물음 초점 결함과 섞임 → 하위 코드와 별도 행으로 가름 |
| 오답이 보이는 꼴 | `tf_fix` 거짓 진술·`mcq4_v` 오답이 원문상 **명백히** 틀림 · `tf_fix` 는 바른 진술(원문 근거 문장)이 함께 보임 · 그럴듯함은 요구하지 않음 | `qg-key-1` 값 바꿈 규칙(35.9 ①) · `qg.distractor_rules` 의 「정답 일부」·「~이내」 · inspector `wrong_shown_corrected` | [6] 그럴듯한 오답은 선택형 **평가**의 변별 목적 · [R] 「CPT 그럴듯함 요건 빼기」 | 코드 규칙은 판 1 「완화 — 실제로 틀림만」 그대로. inspector 축 `distractor_valid`(「실무에서 헷갈릴 만함」 — police_bench 평가 축)를 CPT 에 걸던 것을 뺌 |
| 보기 균형 | **판정에 쓰지 않음**(진단 — 위치·길이 기록만) | 보고 `respgen.qgen.shuffle` | [R] 「보기 균형 — CPT 빼기」 · D2-1170 4지 0/4(유일성 실패) | 판 1 「완화 — 위치 균등·변동계수 기록」 은 평가 문항의 표면 단서 통제. 학습 글의 지식 주입과 무관(섞기 코드는 그대로 — 바이트 규칙 불변) |
| 난이도 · 쉬움 | 판정에 쓰지 않음 — 쉬운 사실도 회상 대상 · 31B 재풀이는 꼬리표만 | `self_solve` 꼬리표 | [R] 「easy_risk — CPT 빼기」 · [I] easy_risk 실패 20/42 | 판 1 inspector 보고 축 `easy_risk`(police_bench 평가 변별 축)를 CPT 에서 뺌 |
| 우연 정답 · 풀이 | 둘 다 불필요(회상형 · 답 = 원문 구간 + 근거 원문 문장 — Q2-272 (가)) | — | — | 유지 |
| 감사 잔존 오류 | 「틀린 지식」(정답·범위·양태 오류) 한 분자 · 원천별 분포 · 허용률 `qa.gen.cpt.audit_max_error` | §35.16 | [R] 지적 5 | 판 1 그대로(용도별 한 값) · 결함 종류별 분자 분리는 **Q2-280** |
| 검증 깊이(합) | 코드 + 맹검 1(~2) · 쌍·청크 판독은 개발 진단(inspector — 운영 경로 아님) | 35.11 · 35.26 | | 유지 + 진단 둘 |

#### 35.4.2 SFT — 기출꼴 출력 · 결정적 조건을 적용한 풀이

| 행 | 기준(판 2) | 집행 자리 | 근거 | 판 1 → 바꾼 까닭 |
|---|---|---|---|---|
| 정답 확정 | 선택 답 하나 · 맹검 2회 처분(Q2-268) · 유일성 시험(보기마다 반박 구절 — 구절 존재는 코드) | 35.11 ④ sft 줄 · inspector `answer_correct`·`answer_unique` | §35.11 · [R] | 유지 |
| 질문 확정 | 사안·질문만으로 묻는 대상·기준이 하나로 정해짐 | inspector `question_determinate` | [I] | 새 행(CPT 와 같은 뜻) |
| 원문 근거 | 정답 근거 좌표 + 풀이 주장마다 원문 대조(근거 밖 주장 0) · 근거 닫기(참조 조항 정의 첨부) | `qa.claims_supported` · `qa-claim-1` · inspector `grounded`·`rationale_grounded` | §35.12 | 유지 |
| 범위·양태 | 사안 조건과 풀이에서 보존 | 35.10 · inspector | 교훈 5 | 유지 |
| 기출꼴 출력 | 평가 렌더 사용자 턴 꼴 · 답 줄 = 평가 추출 `answer-line-1` · 생각 누출 0 | `qa.answer_line` · inspector `exam_form` | [8] · 재설계 §10.1 | 유지 — 이 용도의 목적 |
| **풀이 포함**(고침) | 풀이가 정답을 가르는 **결정적 조건**(요건·예외·주체·기한)을 근거대로 사안에 적용함 — 결론만 되풀이하거나 조건 없이 보기 글자만 고르면 결함 · 길이 하한은 혼합 판정(`rsn-share-1` — 사람 결정 D2-0999 그대로, 분모 = 답 줄 기록) · 길게 쓰라는 지시 금지 · 경로(`teacher_correct`·`rewritten_with_answer`) 결함률은 따로 | inspector `rationale_decisive`(새 — 풀이 세션) · 보고 `respgen.qanswer.rationale` · 판정 mix `mix.rationale_share` | [R] 지적 4 · [5] 적은 선별 응답으로 출력 행동 학습 · [8] 독립 풀이를 생성해 맞은 풀이를 선별 | 판 1 = 「32 토큰 이상 몫」(길이)뿐. 길이는 질의 대리 — 질 축을 더하고 길이는 혼합 쪽 판정 그대로 |
| 답 줄 추출(새 행) | 학습 뒤 생성 채점에서 「답 줄 추출 실패」와 「추출 뒤 오답」을 나눠 보고 | 학습 효과 판정 보고(35.17 ⑤ ㉯ 와 함께) | [R] 표 「새로 넣기 — SFT」 | 판 1 에 없음 — 출력 형식 학습이 목적이라 형식 실패를 따로 봐야 함 |
| 오답 타당성 | 오개념을 반영하고 주어진 조건에서 반박되는 보기 · 35.9 ③ 금지 꼴 0 | `qg.distractor_rules`(보고만 → 승격 규칙) · inspector `distractor_valid` | [6] | 유지 — 기출 4지 출력 학습이라 평가 꼴 기준이 맞는 자리 |
| 보기 균형 | 위치는 코드 섞기 · 채택 뒤 쏠림은 경보 `qv-bal-2`(투입 기준 아님 — Q2-274 물음 2) · 길이 변동계수 `qg.option_len_cv` 는 효과 확인 전 **보고만** | 35.15 · `checks_report_only` | [R] 「변동계수 0.25 는 효과 확인 전 보고」 | 유지(판 1 도 보고만 목록) — 문구 정렬 |
| 난이도 · 쉬움 | 꼬리표 · 학생의 꼴별 오답·무응답 보고 · inspector `easy_risk` 는 보고만이며 사유를 둘로(`option_cue` 보기 단서 · `common_sense` 상식 — 35.26 ⑤′ 하위 코드) | `self_solve` · inspector | [R] 「easy_risk — 보기 단서와 구분」 | 판 1 easy_risk 하나 → 사유 둘. 보기 단서는 출력 학습을 왜곡할 수 있어 **몫을 따로 보고** — 결함으로 셀지는 첫 SFT 시범 판독 뒤(지금은 SFT·RL 모두 보고만) |
| 우연 정답 | 꼴별 우연 정답률 기록 | 35.7 | | 유지 |
| 다양성 | 꼴 몫(Q2-276) · 상황 4지 상한(Q2-270) · 같은 청크 명제 모두 다름 · 풀이 요구(개념 구별·사례 적용) 집계 보고 | `qg-assign-1` · 보고 | [4] | 유지 + 보고 칸 |
| 중복 · 누출 | 근접 중복 하나 · 같은 사안 꼴만 바꾼 것 하나 · 다섯 평가 몫 + 예시 씨앗 지문 대조 | 35.13 | | 유지 |
| 언어 | L2·L3 만 결함(CPT 와 같은 하위 코드) · 사후 윤문 없음 · 정확한 법률 용어 | `qg.lang` · inspector `language` | [8] | 유지 + 하위 코드 |
| 감사 잔존 오류 | 결정 전 = 판 1 그대로 한 분자(허용률 Q2-269) · 정답키 오류(틀린 지식)와 풀이 결함(경로별 — 35.16 ⑦)을 **따로 세어 보고로 병기** · 다른 분자로 판정하는 것은 Q2-280 (가)를 고른 뒤 | §35.16 | [R] 지적 5 — 「SFT 5% 를 정답키와 풀이 문체에 함께 적용할 이유가 없다」 | 판 1 유지 + 보고 병기 — 승격은 **Q2-280** |

#### 35.4.3 RL — 검증 보상

| 행 | 기준(판 2) | 집행 자리 | 근거 | 판 1 → 바꾼 까닭 |
|---|---|---|---|---|
| 정답키 | 의미상 답 하나 + 채점 가능한 동치 답 집합 · 맹검 2회 **모두** 일치(하나라도 어긋나면 버림) | 35.11 ④ rl 줄 · inspector `answer_correct`·`answer_unique`(동치 허용·상충 답 배제) | §35.11 · 교훈 §5.4 | 판 1 「가장 엄격」 유지 + 동치 집합을 명시 |
| **보상기 시험**(새 행) | 운영 보상 함수(〔CR8〕 정본 = 공용 검증기 패키지 `pmodel-verify` — 열린 답 `exact-1`(`exact.py`)·`set-f1-1`(`set_f1.py`) ㉠ · 객관식 `mcq-2`(vf-5 묶음 — rl.md S4-3·§6, 아직 없음 ㉠ 지금 판 vf-2 는 `mcq-1` 까지) · 보상 합산 = rl.md §6 `rw-1` · O/X 짝 — trainset `exam_rl` 은 과제에 `reward.verifier_ref` 를 붙이는 쪽이지 보상 함수의 정본이 아님)가 ⓐ 정답·동치 표현을 받아들이고 ⓑ 오답·상충하는 복수 답·답 늘어놓기를 거부하는지 표본 문항마다 **실행**해 셈 | inspector RL 탐침 `reward_probe` — 판정자는 표현만 쓰고 코드가 운영 보상 함수로 돌림(35.26 ⑤′) | [R] 지적 3 · [7] 결과 보상과 같은 보상 묶음의 학습 신호 | 판 1 은 출제자 정답키만 검토 — 실제 보상은 보상기가 줌 |
| 원문 근거 | 정답키와 허용 답 모두 근거 구간에 부합 | `qg.span_in_chunk` · inspector `grounded` | [R] | 고침(허용 답까지) |
| 범위·양태 | 질문 안 조건 보존 · 조건을 바꾸면 답이 달라지는지 표본 진단 | 35.10 · inspector | 교훈 5 | 유지 |
| 출력 계약 | 과제별 출력 계약과 실제 보상 파싱 일치 · 정답키는 판정자용 — 학생에게 보이는 꼴만 검사 | trainset `exam_rl` 렌더 · inspector `exam_form` | [R] | 고침(검사 대상 = 학생에게 보이는 꼴) |
| 오답 타당성 | 선택형(`mcq4_v`·`ox_pair`)만 · 단답·목록은 비적용 | inspector `distractor_valid` | [R] | 고침(적용 꼴 좁힘) |
| 난이도 | 출발 학생 관측 통과율 0 < p < 1(rl `screen`) · 시도 수·성공 수 병기 · 경찰 과제의 좋은 통과율 구간은 미확인 | rl `screen`(rl.md §3) · inspector `easy_risk` 보고만(사유 `option_cue`·`common_sense` — SFT 와 같은 하위 코드) | [7] 응답 사이 성공 편차를 쓰는 동적 표집 | 유지 + 분모 병기 |
| 우연 정답 | 과제 채점 규칙으로 우연 보상률 산출 · `ox_pair` 짝 0.5 | 35.7 · trainset `exam_rl` | | 유지 |
| 보기 균형 | 선택형: 보기 순열에 따라 답·보상이 일관(진단) | 보고 | [R] | 고침(위치 몫 → 순열 일관) |
| 다양성 · 중복 · 누출 | 노출 열쇠당 과제 상한 · 검증기·통과율 구간별 과제 수 집계 · 근접 중복 + 출발 모델 학습 기록 겹침 제외(`qv-xmode-1`) · 평가 지문 | 35.13 | | 유지 + 보고 |
| 언어 | 허용 표기 차이(띄어쓰기·약칭·숫자 표기)로 보상이 바뀌지 않음 — 보상기 시험의 동치 탐침에 포함 | inspector `reward_probe` | [R] 「언어 — 허용 표기 차이로 보상이 바뀌는지」 | 고침 |
| 감사 잔존 오류 | 결정 전 = 판 1 그대로 한 분자(허용률 Q2-269) · 정답키 오류와 보상기 오판(옳은 답 거부·틀린 답 보상)을 **따로 세어 보고로 병기** · 다른 분자는 Q2-280 (가)를 고른 뒤 | §35.16 | [R] 지적 5 | 판 1 유지 + 보고 병기 — 승격은 **Q2-280** |

#### 35.4.4 police_bench 에서 그대로 옮긴 기준 — 무엇이었고 왜 바꾸나

1. **보기 균형**(위치 균등·길이 변동계수) — 평가 4지의 표면 단서 통제. 학습 글의 CPT 에서는 판정에서 빼고, SFT·RL 은 보고·진단으로.
2. **오답 「실무에서 헷갈릴 만함」**(inspector `distractor_valid`) — 평가 변별 목적. CPT 는 틀린 명제가 보이는 꼴의 「명백히 틀림 + 교정」 만.
3. **`easy_risk`**(쉬움·추측 위험) — 평가 변별 축. CPT 는 빼고, SFT·RL 은 보기 단서·상식 둘로 나눠 보고만.
4. **정답 확정 = 맹검 일치**(평가의 정답 하나) — CPT 는 동치 허용, RL 은 보상기 실행으로 동치 수용·오답 거부까지.
5. **다양성 = 청크 명제 모두 다름·꼴 몫**(G2) — 평가 묶음을 고르게 출제하는 장치. CPT 는 판 1 목표(청크당 네 꼴 — D2-1007)를 결정 전까지 유지하고, 사실 포괄·회상 단서를 직접 재어 보고로 병기(주 지표를 바꿀지는 Q2-281).
6. **언어 「의미 흐림」** — 판정자마다 넓게 읽혀 물음 초점 결함과 섞임 → 하위 코드 L2·L3 와 「질문 확정」 행으로 가름.
7. **검증 깊이 = 출제자 키 검토**(맹검·유일성·축 질문) — RL 은 보상기 시험을 더하고, CPT·SFT 는 쌍·청크·풀이 판독을 개발 진단으로 더함.
8. **감사 허용률 용도별 한 값** — 틀린 지식과 풀이·보상 결함을 한 분자에 섞음 → 결정 전엔 판 1 한 분자 유지 + 종류별 셈 보고 병기(분자 분리는 Q2-280).

- 한 문항은 **한 용도에만** 든다(교훈 §4.0.3 — 같은 문항이 SFT 와 RL 에 함께 들면 「정답을 더 본 효과」와 섞임). 용도는 후보 머리의 `mode` 로 고정되고 받는 쪽(mix·trainset)이 다른 용도 산출을 거부한다(35.22). **〔재검토 090156Z ③〕 산출을 잘못 잇는 것만 막아서는 부족하다** — 같은 청크에서 SFT·RL 을 따로 생성하면 같은 문항이 다른 id 로 둘 다 생긴다. 그래서 용도를 뺀 **질문 열쇠·사실 열쇠**로 RL 후보를 **RL 출발 모델이 실제 학습한 기록**(교체 뒤 최종 혼합 · 학습 기록 id — 기존 문답 포함)과 대조해 RL 쪽에서 뺀다(`qv-xmode-1` — 35.13 ①′). 이 검사는 평가 몫 지문 차단과 별개다.
- 용도 사이 차이를 새로 늘릴 때는 police_bench **새 검사 채택 규칙**(D-0102·0103 ㉡ 교훈 §1.3)을 따른다: 새 코드 검사는 처음엔 **보고 전용**(`qa.gen.checks_report_only` 목록)이고, 실제 파일럿 산출 표본에서 정밀도 ≥ 0.5 + 사전등록이 된 뒤에만 거름 권한을 받는다. 오탐이 개념상 불가능한 구조 규칙(스키마·좌표·정답 하나)은 처음부터 거름. 판 2 의 예외 하나(〔리뷰 020340Z ② · CR4〕 — 조율자가 장부 행에 「police_bench 새 검사 채택 규칙의 예외」로 적음): `qg.source_attributed`(35.27 ①)의 탈락 권한은 **새 `plan_span` 경로**(코드 후보가 없던 사실에 판 2 가 여는 길 — 판 2 전에는 없던 경로라 지킬 수율이 없음)에만 처음부터 준다. **기존 후보 경로**(코드 후보가 있는 `holding`·`claim` 사실 — 판 1 에도 생성되던 길)에서는 같은 검사가 **보고만**이고 승격은 위 규칙(정밀도 ≥ 0.5 + 사전등록 — 35.10) 그대로다 — 개발 판례 사실 24 가운데 23 이 후보 없음이었지만(㉡ D2-1178) 남은 경로의 수율 손실이 없다고 볼 수 없다.

### 35.5 명령 · 입출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) | 장비 |
|---|---|---|---|
| **`qgen`** | `chunks`: source_chunks(**many** · 권리 전달 · action `train` — 원천 하나에 run 하나가 기본, 파일럿 표본은 층이 섞인 산출 하나) · `generator`: checkpoint_hf(31B 반입본 — 부모, 권리 없음) · `registry`: id_registry(보존 단위 — 제어) · `leak_list`: eval_leak_fingerprints(제어 — 씨앗 거름에만 · 〔R-qg1 보고 ④〕 그 타입이 타입 사전에 생기는 EV-leak 구현 뒤에 선언 — 그때까지 qgen 은 `seeds` 를 받지 않음(주면 시작 전 검사가 거부), 첫 회차는 씨앗을 쓰지 않으므로 파일럿에 영향 없음) · `seeds`: sft_jsonl(**many · 선택** — 사람 저작 기출꼴 문답, 학습 쪽만 — 35.8 ④) · `evidence`: clean_text_jsonl(many · 선택 — 근거 닫기: 참조 조항 정의 글 재료, 지금 역할 그대로 명령만 넓힘) | `qgen`: **qgen_candidates**(새 — 후보 전부 + 계획 + 31B 호출 장부) · `qg_report`: **qgen_report**(새 — 글 없음) | 31B 지역 vLLM · 장마다 엔진 하나(§22.4 ④ 그대로) · 네트워크 없음 |
| **`qverify`** | `cands`: qgen_candidates(하나 — 부모) · `chunks`(같은 참조 — `inputs.chunks_same`) · `registry` · `blocklist`: blocklist(제어) · `leak_list`(제어 — **필수**) · `verifier`: verifier(제어 — 정답키 정규화·`gold_passes` 재료, 지금 역할을 명령만 넓힘) · `student`: checkpoint_hf(제어 — 토크나이저·틀만 읽음, 채택 학생 토큰 셈 · 〔091750Z ⑤〕, 지금 역할 명령만 넓힘) · 〔2026-12-05 결정 (b) — 설계 범위〕 **CPT 용도도 지시 판**(`model-ckpt.gemma-4-12b-it` — 기반 판과 같은 어휘, 기반 판은 채팅 틀이 없어 시작 전 검사 `student.declared` 를 못 지남): CPT 학습 글은 틀이 없으므로 이 셈에는 **틀 토큰만큼 많게** 잡힘 — 사람 보고·비용 단가에 「지시 판 틀 렌더 기준 셈(CPT 학습 글보다 기록당 틀 토큰만큼 큼)」을 표기. 틀 없는 셈(기반 판 토크나이저로 `cpt_answer` 렌더 글 그대로)은 후속 선택지(구현 후속 — 필요해지면) · `start_mix`: mixed_training_jsonl(제어 — RL 용도에서 필수, RL 출발 모델이 학습한 최종 혼합) · `start_trained`: sft `trained-ids` 산출(제어 — RL 용도에서 필수, 실제 학습 기록 id — 용도 간 겹침 `qv-xmode-1` 재료 · 〔091111Z ②〕) · 파라미터 `model`(each_model — gpt-oss 등록부 항목) | `qverify`: **qgen_verified_jsonl**(새 — is_a synthetic_jsonl · 채택분) · `qv_report`: qgen_report | gpt-oss 끝점(`openai_http`) · GPU 안 씀(spine `[resources] gpus = 1` 은 도구 단위라 자리만 잡음 — §29 끝점 교사와 같음) |
| **`qanswer`**(SFT 만) | `items`: qgen_verified_jsonl(하나 — 부모, `mode = sft` 만) · `generator`(31B) · `student`: checkpoint_hf(학생 — 길이·풀이 토큰 셈, 지금 역할 명령만 넓힘) · `chunks`(같은 참조) · **`registry`**: id_registry(제어 — 상속 요구 `split.no_registered_units` 가 부모 id_registry 를 요구 · 시작 전 검사 `inputs.registry_same` = qverify 머리의 registry content_id 와 같음 · 〔R-qg3 ①〕) · `verifier` · `evidence`(선택) · 파라미터 `model`(each_model — gpt-oss, 풀이 주장 대조) | `qanswer`: **qgen_sft_jsonl**(새 — is_a training_jsonl) · `qa_report`: qgen_report | 31B 지역 + gpt-oss 끝점(같은 run — 31B 생성 덩이가 끝나면 그 덩이를 끝점으로, 덩이 사이 겹침은 구현 몫) |

- 개발 명령 `postcheck`·`toolspec` 공통. **산출 역할 이름은 소비 역할 이름과 겹치지 않게**(`cands`·`items` 소비 ↔ `qgen`·`qverify`·`qanswer` 산출 — §4 「rewritten」 사고와 같은 규칙 ㉠ spine 로더).
- 지금 `[[consumes]] model`(체크포인트)은 명령 제한이 없다 ㉠(tool.toml) → R-qg 가 `commands = ["rewrite", "selfrw", "selfgen"]` 로 좁힘(세 새 명령에서 그 역할이 끝점 파라미터를 덮지 않게 — 35.2 ⓑ).
- 「원천 하나에 run 하나」: 본 생성(35.17 확대 뒤)은 원천별 산출(권리·노출·낡음을 원천별로 — 원천별 산출 원칙). 파일럿만 층이 섞인 표본 산출 하나(qagen_pilot 선례 — 산출 `gen.use = pilot_only`, 혼합 금지).

### 35.6 재료 뽑기 `qg-plan-1`(교훈 §1.4 G1 · §4.3 ① · §5.1) · 〔판 2 덧붙임 → 35.27 ①③④〕

1. **코드 후보**(결정적 — qakit 사본): 수치·기간·금액(+단위) · 「수치 + 경계어」(이상·초과·이내·미만) · 주체(「…은/는 … 할 수 있다/하여야 한다」의 주어 구) · 정의(「"…"이란 …을 말한다」) · 호 목록(요건·예외 나열 — 청크 안에서 닫힐 때만) · 판결요지·법리 결론 구절 · 단서(「다만, …」)·예외 구절. 깨진 문장은 문장째 뺌. 법령·행정규칙 부칙 조각은 뺌(qagen `exclude_addenda` 와 같은 뜻 — D2-0496).
2. **31B 계획**(생각 켬 · 출력 JSON 하나 — 평탄 스키마): 청크 + 코드 후보 목록(번호·좌표)을 주고 **판단점(사실)** 을 고르게 한다. 사실마다 `{cand?(코드 후보 번호 — 없으면 null), kind ∈ QG_FACT_KINDS_V1, scope(원문 한정 문구 — 대상·절차·「~의 경우」·단서를 **원문 그대로, 띄어쓰기까지**), modality(원문 양태어 그대로 — 하여야/할 수 있다/아니 된다/바람직하다/원칙적으로 …), k_point(무엇과 무엇을 구별하는가 — 한 줄), a_point?(어떤 사실이 판단을 가르나 — 상황 적용 꼴 후보만)}`.
   - `QG_FACT_KINDS_V1`(계약 상수 — D2-1007 「조문/정의/요건/효과/예외/수치·기간 등 다양 꼴」을 사실 종류로): `definition` · `requirement`(요건) · `effect`(효과·처분) · `exception`(예외·단서) · `number`(수치·금액) · `period`(기간·기한) · `subject`(주체·권한자) · `procedure`(절차의 한 단계 — 순서 문항은 만들지 않음, D-0017 ㉡ 교훈 §1.2) · `holding`(판례 법리 결론) · `list`(요건·예외 목록 전체).
   - **고르지 않는 것**(교훈 §1.4 G1 그대로): 목차·서식 · 시스템·서류 이름 외우기 · 상식과 같은 결론의 판례 · 민사상 귀속만 가르는 기준 · 통계표·사례 목록(「치안 무관」 14% ㉡ 교훈 §3.2) · 개별 사건 고유값(날짜·금액·이름).
   - **빈 계획 허용**(SOURCE_LIMITED): 사실이 없으면 빈 목록 — 상한을 채우려 지어내지 않게(교훈 §4.3 ① · Q2-271 추천 이유). 셈 `plan.empty`.
3. **코드 확인**(계획마다 — 어기면 그 사실만 뺌, 사유 기록): `scope`·`modality` 가 청크 글에 **그대로** 있음(NFC · 공백 접기 뒤 부분 문자열) · `cand` 가 있으면 좌표가 청크 안 · 사실 수 ≤ 용도별 상한(넘으면 계획 순서대로 자름 — 셈 `plan.truncated`) · 같은 정답 구간 두 번 없음.
4. 시드·온도: 탐욕(온도 0) · 엔진 씨앗 = 파라미터 `seed` — 같은 청크·같은 모델·같은 엔진 판이면 같은 계획(§7 재현 범위).

### 35.7 꼴 집합 `QG_FORMS_V1`(계약 상수 — 꼴 id · 정답 고정 · 검증기 · 우연 정답률)

| 꼴 id | 용도 | 질문 글(모델 칸) | 정답·보기(프로그램 칸) | 정답 고정 | 검증기(채점 함수) | 우연 |
|---|---|---|---|---|---|---|
| `span_q`(정방향) | cpt | 사실을 묻는 질문 — 법령·개념 이름 + `scope` 를 질문에 | 정답 = 코드 후보 구간(≤ 30자 — qagen `ANSWER_MAX_CHARS`) + 근거 문장 | **코드** | 구간 포함 대조(qagen 규칙 사본) | ≈0 |
| `reverse_q`(역방향) | cpt | 정의 용어 ↔ 정의 본문 · 주체 ↔ 하는 일 | 정답 = 코드가 자른 반대편 구간(6~60자) | **코드** | 같음 | ≈0 |
| `value_q` | cpt · sft(`short`) · rl(`short`) | 수치·기간·주체를 묻는 단답 | 정답 = 코드 구간(값 + 단위) | **코드** | `exact_match`(rl — `rl.rlvr_rewards`) · 정규화 대조 | ≈0 |
| `list_q` | cpt · rl(`list`) | 요건·예외를 모두 묻는 질문 | 정답 = 원문 호 목록 전부 | **코드** | `set_f1`(rl) | ≈0 |
| `tf_fix`(참거짓 + 바른 진술) | cpt | 사실 한 문장 진술(앵커 구간을 **그대로** 포함) | 참 = 진술 그대로 · 거짓 = 코드가 앵커 값 하나를 같은 문서·같은 종류의 다른 값으로 바꿈 · **거짓이면 답 줄에 바른 진술(원문 근거 문장)** | **코드** | 참/거짓 + 바른 진술 = 근거 문장 | 0.5 |
| `mcq4_v`(값 바꿈 4지) | cpt · sft(K) · rl(Q2-263) | 질문만 | 보기 넷 = 정답 구간 + **같은 문서·같은 종류의 원문 값 셋**(26차 「값만 다른 4문장」 — 복수 정답 0.36→0.019 ㉡ 교훈 §2) | **코드** | `mcq-2`(rl.md §3) · 글자 대조 | 0.25 |
| `ox_k` | sft | 앵커 구간을 그대로 포함한 평서문 한 주장 | O = 그대로 · X = 코드가 앵커 값 하나 바꿈(원문과 **분명히** 모순되는 값만 — 「원문에 없음」으로 X 금지) | **코드** | O/X 대조 | 0.5 |
| `ox_pair`(O/X 짝 — 〔재검토 090156Z ④〕) | rl | 같은 사실에서 **진술 둘을 한 번에**: 앵커 그대로인 진술 하나와 코드가 값을 바꾼 진술 하나 — 모델은 진술 틀 하나만 쓰고 두 진술은 코드가 앵커 값만 갈아 끼움 | 정답키 = 두 진술 각각의 O·X(한 과제 안 순서는 코드 섞기) · 보상 = **둘 다 맞아야 1** | **코드** | O/X 둘 대조 | **0.5** — 한 과제에 두 진술이 함께 보이고 하나는 O·하나는 X 임이 늘 같으므로, 그 사실을 아는 응답자는 하나만 짐작하고 다른 하나를 뒤집어 둘 다 맞힐 확률이 ½(독립 짐작 ¼ 이 아님) |
| `mcq4_p`(명제 4지 「옳은 것은?」) | sft(K) | 질문 + 명제 보기 넷(정답 명제는 사실·`scope` 그대로, 오답은 35.9 ③ 규칙) | 정답 글자는 코드 섞기 | **모델** | 글자 대조 | 0.25 |
| `ox_a` · `mcq4_a`(상황 적용) | sft(A) | 짧은 사안(판단을 가르는 사실 `a_point` 포함) + 질문(+보기) | 정답 글자는 코드 섞기 | **모델** | 글자·O/X 대조 | 0.5 · 0.25 |
| `apply_q`(짧은 적용) | cpt | 「경찰관 A 가 …한 경우 …은?」(규칙 문장에 결정 사실이 있는 사실만) | 정답 = 규칙 문장에서 코드가 자른 구간 | **코드**(구간) + 모델(적용 성립 — 검증 2회 필수) | 구간 대조 | ≈0 |

- **용도별 허용 꼴**(설정 `qa.gen.<용도>.forms` — 원천별 표, 35.18): cpt = `span_q`·`reverse_q`·`value_q`·`list_q`·`tf_fix`·`mcq4_v`·`apply_q`(qagen 원천별 허용 표 D2-0213 그대로 옮김 + `tf_fix` 는 qagen `truefalse`(D2-0496 으로 꺼짐)의 고친 꼴 — 「틀린 명제만 남기지 않음」, 교훈 §4.2) · sft = `mcq4_v`·`mcq4_p`·`ox_k`·`value_q`(단답)·`ox_a`·`mcq4_a` · rl = `value_q`·`list_q`·`mcq4_v`(Q2-263 결정 뒤에만 혼합을 지남 — rl.md §3)·`ox_pair`(짝 한 단위 — 생성·검증·중복 제거·과제 모두 하나로 다룸).
- **만들지 않는 꼴**(교훈 §1.2·§5.7): 다중턴·함의·환각·RAG·검색잡음(닫힌책 아님 · 그대로 쓸 비율 0% ㉡) · 순서 · 두 원문 비교(conflict — 직독 통과 0/9 ㉡) · 다단 추론(multi_hop — 통과 0 ㉡) · 서술·설명형(정답을 모델이 정함 — CPT 기본 금지, 교훈 §4.9).
- **정답 고정 불가 꼴**(표의 「모델」 — `mcq4_p`·`ox_a`·`mcq4_a`·`apply_q` 의 적용 성립): gpt-oss 맹검 **두 번 모두** 정답과 일치해야 채택(용도 무관 — 35.11 ④). 「코드」 꼴은 처분 규칙 Q2-268(두 번 다 어긋나면 버림, 한 번이면 꼬리표).

### 35.8 꼴 배정 `qg-assign-1` · 생성 `qg-gen-1` · 〔판 2 덧붙임 → 35.27 ①③〕

1. **배정**(결정적 — 순서 = `sha256("qg:<seed>:<chunk_id>:<fact_id>:<꼴>")`):
   - **CPT**: 사실마다 그 사실에 맞는 꼴(사실 종류·원천별 허용) 가운데 `forms_per_fact`(2) 개 — 한 사실에 같은 꼴 하나 · **청크 단위 꼴 다양화**: 앞 사실이 이미 쓴 꼴은 뒤 사실에서 뒤로 미뤄, 청크 안 서로 다른 꼴 수를 min(4, Σ 사실별 가능 꼴 합집합) 까지 먼저 채움(D2-1007 「4종 이상」 · 리뷰 084019Z 지적 3 — 사실당 2·한 꼴 ≤ 25% 만으로는 청크별 4꼴이 보장되지 않음).
   - **SFT·RL**: 사실마다 꼴 하나(같은 청크 안 명제 모두 다르게 — G2 「6개 명제 모두 다름」 ㉡ · RL 의 `ox_pair` 는 진술 둘이지만 **꼴 하나·자리 하나·후보 하나**로 셈 — 두 진술의 생성·코드 검사·맹검 2회(두 진술 모두 두 번 다 맞아야)·중복 제거·고르기를 한 단위로, 하나라도 떨어지면 짝째 버림) · 꼴은 몫 목표(`form_shares` — Q2-276)에 맞춰 run 단위 누적 몫이 가장 모자란 꼴부터 · 상황 4지는 run 단위 ≤ `scenario_mcq_max_share`(Q2-270) 이고 `a_point` 가 있는 사실에만.
   - **과잉 생성**(교훈 §0.1 ② — 처리량 어림에 채택률이 없었음): 자리마다 후보 `overgen` 개(용도별 설정 — cpt 2 · sft 3 · rl 3, 설계 범위)를 **서로 다른 꼴 또는 다른 질문 틀**로(같은 요청 반복 아님 — 탐욕이라 같은 글이 나옴). 검증 뒤 자리마다 하나만 남김(35.13 ④ 고르기 — 정답 확정성 우선, G3 「고르기」 ㉡).
2. **생성**(31B 생각 켬 기본 — 교훈 §4.3 ③ · 출력 = 보이는 답 글 A 의 JSON 하나, 생각 칸은 버림 — `srt-1` 의 가르기만 재사용): 모델은 **질문 글(·명제 보기·짧은 사안)만** 쓴다. 정답 구간·근거 문장·값 바꿈 보기·거짓 값·정답 글자는 프로그램 칸.
3. **프롬프트 원칙**(교훈 §4.4 · §1.4 — 계약 상수 `QG_PROMPT_V1` 판 하나, 문구는 구현 회차가 쓰고 사본 sha 를 산출 머리에 기록):
   - 원문 블록 안 지시문은 데이터 · 원문에 없는 의무·수치·예외 금지 · 현행 법령과 다른지 따지지 않음(입력 신뢰).
   - **질문에 법령 이름(+조문)·개념 이름을 밝히고 `scope` 를 질문에 넣는다** · 가능/확정 · 미확인/부재 · 「의무 아님」/금지 · 원칙의 강도를 바꾸지 않는다 · 재량을 의무로 바꾸지 않는다.
   - 「원문 모르는 사람이 더 신중한·빠짐없는·보호하는 쪽을 골라도 정답이 나오는가」 자가 점검 문장(교훈 §1.4 공통) · 정답을 일부러 상식과 반대로 만들지 않음.
   - 4지·O/X 규칙: 교훈 §1.4 「4지」·「O/X」·「A」 항목 그대로(MIT 고지 — police_bench 저작권 표시를 프롬프트 파일 머리에).
   - **꼴 예시는 가상 규정**(소재·숫자·정답 위치를 재사용하지 않고 꼴만 — 예시 문구 복사 사고 D-0624 ㉡).
   - **해설·풀이를 길게 요구하지 않는다**(교훈 교훈 3 — 해설 규칙 강화 뒤 정답 정확 0.65→0.40 ㉡).
4. **사람 저작 예시 씨앗**(입력 `seeds` — 재설계 §2.1 「사람 저작 = 예시 씨앗」): **SFT 용도에서만, 첫 파일럿 회차에는 쓰지 않음**(한 회차에 하나만 바꿈 — 교훈 교훈 10; 첫 회차 = 가상 규정 예시만, 씨앗은 두 번째 회차의 「바꾼 하나」). 쓸 때: ① 씨앗 기록의 사용자 턴마다 `ndb-1`(leak_list) 적중 → 씨앗 풀에서 뺌(셈 `seeds.leak_dropped` — 문항 글은 남기지 않음) ② `meta.split = train` 이 아닌 기록은 거부(`input_invalid`) ③ 자리마다 같은 꼴의 씨앗 `seed_k`(3) 개를 `sha256` 순으로 — **다른 원천 문서의 것만**(내용 복사 방지) ④ 생성 질문과 씨앗 글의 글자 8-그램 겹침 몫 ≥ 0.5 → `seed_copy` 탈락.
5. **근거 닫기**(SFT 게이트 · 교훈 §5.2 — 확인 회차 H1 정답 축 실패 13 중 11 이 근거 밖 정의 ㉡): 청크가 「제N호·제N조」를 가리키면 같은 문서의 그 조·호 글을 `evidence` 에서 찾아 생성·검증 입력에 붙임(공개 아님 — 판정용 칸). 못 붙이면 꼬리표 `ref_unclosed`(SFT·RL 은 그 자리를 만들지 않음 · CPT 는 꼬리표만).

### 35.9 정답 고정 `qg-key-1` · 보기 섞기 `qg-shuffle-1` · 오답 규칙

1. **코드 고정 꼴**(35.7 「코드」): 정답 = 청크 글 좌표 `[start, end)` 의 바이트(NFC) · 근거 문장 = 그 구간을 담은 원문 문장 좌표(Q2-272 (가)). 숫자 표기는 원문 그대로(`numnorm-1` 사본으로 대조만). 값 바꿈(거짓·X·4지 오답) = **같은 문서·같은 종류의 다른 원문 값**(코드 후보 표에서) — 바꾼 값이 근거 문장에 있으면 버림(qagen 규칙 사본) · 경계어 포함 「~이내」 가 정답 시점을 포함하면 버림.
2. **모델 정답 꼴**(`mcq4_p`·`ox_a`·`mcq4_a`): 모델이 「정답 명제·사안」을 쓰되 정답 글자·위치는 코드. 정답 확정은 35.11 맹검 두 번 일치 + 유일성 시험만으로(31B 자기 판정 없음).
3. **오답 규칙**(교훈 §1.4 「4지」 — SFT·RL 필수, CPT 는 「실제로 틀림」만): 네 보기는 같은 물음에 같은 종류의 답 · 오답은 정답과 같은 틀에서 **값 하나**(주체·기한·대상·순서·조치)만, 그 값은 원문이 다른 경우에 정한 값 · 금지: 정답 일부만 · 조건·단계 덧붙이기 · 「등」 열린 목록 밖 요소 · 정답 시점을 포함하는 「~이내」 · 지어낸 값 · 정답에만 「종합·신중·확인」 · 오답에만 「~만으로·관계없이·반드시」 · 오답 셋에만 공통인 말 · 상황 설명에 오답을 지우거나 정답을 되풀이하는 문장. **이렇게 오답 셋을 못 만들면 그 자리를 버림**(다른 판단점 — 「이렇게 못 만들면 다른 판단점」 ㉡).
4. **보기 섞기**(`qg-shuffle-1` — 교훈 §0.1 ④: 생성 그대로 A 48·B 18·C 9·D 0 ㉡ · 정답 = 최장 0.67 ㉡): 정답 위치는 **조립 때 코드가 균등화** — run 안 4지 후보를 `sha256("pos:<seed>:<후보 id>")` 순으로 정렬해 A·B·C·D 를 차례로 배정(같은 run 안에서 위치별 수 차이 ≤ 1). 오답 순서도 같은 해시로. 보기에 글자·순서 의존(「위 ①과 ②」 「모두 옳다」)이 있으면 섞지 않고 그 후보를 버림(사유 `order_dependent` — police_bench `answer_shuffle` 규칙 ㉡). 섞기는 **검증보다 먼저**(gpt-oss 가 마지막 위치를 봄 · 응답은 섞은 뒤에 쓰므로 해설의 보기 글자를 고칠 일이 없음). 검증·거름 뒤 채택 문항의 위치 분포는 달라질 수 있어 **검증 전 위치별 후보 수와 채택 수를 함께 기록**(35.15 `respgen.qverify.balance` — 경보 `qv-bal-2`, 〔122521Z ①〕).
5. **기출꼴 렌더**(SFT·RL 사용자 턴 · 〔R-qg2 보고 ④〕 `render-7` 은 4지 전용 — **O/X·단답 사용자 턴 글의 정본은 trainset `exam_rl` 렌더(rl 설계자 회차 몫 — 표시만)**. 그 정본이 생기기 전까지 구현 임시 상수 `QV_OX_STEM_V1`(O/X)·「질문: … + 답 꼴 지시」(단답)를 사본 sha 와 함께 산출 머리에 기록하고, 정본이 생기면 정본 사본으로 바꿈(판 올림 — 그 전 산출은 학습 투입 전 다시 지음)): 4지는 **평가 렌더 `render-7` 의 사용자 턴 꼴**(`GEN_INST_V1` + 질문 + 보기 줄 「A. …」 + `ANS_INST_V1`) — 사본은 trainset 정본의 사본 + sha(rl.md §3 「세 사본 대조」에 이 도구 사본이 넷째로 듦 — 시험이 넷을 대조). 받는 답 줄 = `answer-line-1`.

### 35.10 코드 검사 `qg-check-1`(전수 — 실패 = 후보 탈락 · 사유 기록 · 재시도 1회는 생성 실패·형식 실패만) · 〔판 2 → 35.27 ②⑥〕

| 검사 id | 뜻 | 용도 |
|---|---|---|
| `qg.form_parse` · `qg.think_leak` · `qg.truncated` · `qg.empty` | JSON 하나 · 보이는 글에 생각 표지 없음 · 상한에서 잘림 없음 · 칸이 빔 | 전부 |
| `qg.span_in_chunk` | 정답·근거 문장·앵커 구간이 청크 좌표에 그대로(사후 재셈) | 전부(코드 꼴) |
| `qg.answer_not_in_question` | 정답 문자열이 질문·사안에 없음 | 전부 |
| `qg.self_contained` · `qg.key_named` | 지시어(동법·이러한·위 ~·이 사건·「다음 각 호」) 없음 · 법령 이름 없는 조항 번호 없음 · 법령·행정규칙은 법령 이름(+조문) 명시(qagen 같은 이름의 뜻 그대로 — 사본) | 전부 |
| `qg.scope_kept` | 계획 `scope` 문구가 질문(SFT·RL 은 질문 또는 사안)에 **그대로** — 「원문보다 넓은 명제」 차단(교훈 교훈 5 — 지식형 O/X 정답 실패 15 중 약 13 ㉡) | 전부 |
| `qg.modality_kept` | 근거 문장의 양태어·경계어(이상·초과·이내·미만)가 질문·진술·정답 보기에서 바뀌지 않음(`factcheck` · `numnorm-1` 사본) | 전부 |
| `qg.no_new_entities` | 원문(+붙인 근거)에 없는 수·조문·법령 이름·사람 이름 없음 | 전부 |
| `qg.options_distinct` · `qg.option_len_cv` | 보기 넷이 서로 다름(NFC·공백 접기) · 문항 보기 길이 변동계수 ≤ 0.25(SFT·RL 은 거름 · CPT 는 기록) | 4지 |
| `qg.distractor_rules` | 35.9 ③ 금지 꼴 다섯(정답 일부 · 덧붙이기 · 시점 포함 「~이내」 · 단정어 쏠림 · 오답 셋 공통어) — 문자열 규칙으로 잡히는 것만 | 4지(SFT·RL 거름 · CPT 는 「정답 일부」·「~이내」만) |
| `qg.order_dependent` | 35.9 ④ | 4지 |
| `qg.no_context_attribution` · `qg.no_metadata_question` | 「이 글에 따르면」 꼴 금지 · 서지 질문 금지(qagen 사본) | 전부 |
| `qg.lang` | 질문·보기 한글 몫 ≥ 0.5(`RW_MIN_HANGUL_V1` 사본) | 전부 |
| `qg.held_out` | 보존 단위(조 단위 — D2-0497 ②) 조각에서 나온 후보 없음(`registry`) | 전부 |
| `qg.seed_copy` | 35.8 ④ | sft(씨앗 쓸 때) |
| `qg.scenario_decides` | 상황 적용 꼴: 사안에 `a_point` 사실이 글자 그대로 있고, 법적 결론·이미 끝난 조치를 사실로 주지 않음(문자열 규칙 — 「적법하다·위법하다·체포하였다」 꼴 표 `QG_SCENE_BAN_V1`) | sft(A) |

- **첫 파일럿의 거름 권한 표**(〔재검토 090156Z ⑤〕 — police_bench 새 검사 채택 규칙 D-0102·0103 ㉡ 교훈 §1.3: 새 의미 검사는 실제 산출 표본에서 정밀도 ≥ 0.5 + 사전등록 뒤에만 탈락에 씀). 「보고만」 검사는 첫 파일럿에서 **적중만 세고 후보를 버리지 않으며**, 감사(35.16)가 적중 문항의 결함 몫(정밀도)과 미적중 문항의 결함 몫(놓침)을 함께 잼 → 정밀도 ≥ 0.5 인 검사만 장부에 사전등록하고 설정 `qa.gen.checks_report_only` 에서 빼 다음 회차부터 탈락. 정본 목록 = 그 설정 잎(아래는 초안 값).

| 묶음 | 검사 | 첫 파일럿 | 근거 |
|---|---|---|---|
| 구조(오탐이 개념상 불가) | `qg.form_parse` · `qg.empty` · `qg.truncated` · `qg.span_in_chunk` · `qg.answer_not_in_question` · `qg.options_distinct` · `qg.order_dependent` · `qg.held_out` | **탈락** | 채택 규칙의 면제(스키마·좌표·정답 하나 ㉡) |
| 우리 도구에서 운영·감사된 규칙(사본) | `qg.think_leak`(respgen) · `qg.lang`(respgen `RW_MIN_HANGUL_V1`) · `qg.self_contained` · `qg.key_named` · `qg.no_context_attribution` · `qg.no_metadata_question` · `qg.no_new_entities` · `qg.modality_kept`(qagen `qg.fact_preserve` 의 `factcheck`·`numnorm-1`) | **탈락** | qagen 판 3.x 감사 회차(qagen.md 판 3.0~3.7 메모)·respgen selfrw 운영 |
| 새 의미 검사 | `qg.scope_kept`(한정 문구 그대로) · `qg.distractor_rules`(오답 금지 꼴 — 공통어·단정어·일부만·덧붙이기·시점 포함) · `qg.option_len_cv` · `qg.scenario_decides`(상황 표현) · `qg.seed_copy` · gpt-oss 축 질문 셋(`scope_narrow` · `modality_same` · `general_knowledge`) | **보고만** | 우리 산출에서 정밀도를 잰 적 없음 — 수율·꼴 분포를 첫 감사 전에 바꾸지 않게 |
| 정답 확정(Q2-267 관문) | gpt-oss 맹검 처분(35.11 ④) · 유일성 시험(반박 구절 — 구절 존재는 코드) | **탈락** | Q2-267 (나) 추천 — 관문 자체(검증 방식 대조 35.17 ③ 이 따로 잼) |

- **31B 재풀이 꼬리표 `self_solve`**(교훈 §4.5 「같은 계열 재풀이 = 기록만」): 코드 검사를 지난 후보마다 31B 가 청크 + 질문(+보기)을 받고 답 + 근거 인용을 냄 — `self_solve_k` 번(본 생성 1 · 파일럿 4, 온도 1.0 · 씨앗 = `seed`+번호). 기록 `{k, answers[], agree(정답과 같은 수), quote_ok(인용이 청크에 그대로인 수)}`. **거름에 쓰지 않음** — 꼬리표와 검증 방식 대조(35.17 ③)의 「종전 추천」 재료.

### 35.11 검증 `qv-1` — gpt-oss-120b(D2-1012 · 교훈 §5.3 사용법 일곱)

> 〔QV-filter → 35.36〕 판 3 `qv-3`(새 축 넷 — 인용 + 코드 판정 · 반복 꼬리표 · 심은 결함 · 두 관점 정확도 · 판정 지시 변경 짝 대조)은 `verify_rule = qv-3` run 만. 보고만 검사의 승격 근거 = 35.10 + 짝 대조 + 새 보류·새 통과 판독(사람 결정 D2-1276).
>
> 〔VX-auth-fix → 35.34 ④〕 관리형 끝점은 ① 의 모델 대조를 끝점 표 `serves_repo` 로, 문맥 상한은 선언값으로(목록 API 없음). 형식 통과는 판정 품질의 증거가 아님 — 끝점 교체 뒤 판정 동일성은 35.34 ⑨ VX-0.

1. **형식 사전 점검**(`qverify`·`qanswer` 시작 전 — 실호출 `probe_calls`(8) 개, 교훈 §5.3 ③ · police_bench MODEL_SWITCH §5 ㉡): ① `/v1/models` 의 실제 모델 ID = 등록부 `repo`(`openai/gpt-oss-120b` ㉠ pmodel.toml) · 문맥 상한 = 끝점 표 `max_len`(131,072 ㉠) — 다르면 거부 ② `reasoning_effort` 를 요청 최상위에 명시(등록부 값 `low` ㉠ 을 파라미터 `verify_effort` 가 덮음 — 35.18) ③ 추론 글이 본문과 갈리는지(`reasoning_content` 가 비지 않고 `content` 가 비지 않음) ④ 구조 출력 = JSON 스키마(`response_format`) 또는 도구 호출 중 **끝점에서 실제로 되는 것 하나**로 고정하고 산출 머리에 기록 ⑤ `max_tokens` = `verify_max_tokens`(8,192 — 설계 범위, synth `judge_max_tokens` 의 「상위 1% 4,915 × 약 1.5」 실측 근거 ㉡ synth.yaml 주석) ⑥ 실제 서빙 문자열·판을 산출 머리 `served{endpoint_model, max_len, models_sha256}` 에 — 「이름만 같은 서버 교체」 금지. 하나라도 실패 → 시작하지 않음(새 오류 **`verify_probe_failed`** · class input · exit 2).
2. **공개·비공개를 칸 이름으로 가름**(교훈 §5.3 ② — 원문 착각이 헛실패의 주원인 ㉡): 요청 글에 `[응시자에게 보이는 글]`(질문·보기 — SFT·RL 은 렌더한 사용자 턴 그대로) 과 `[판정용 근거 원문 — 응시자는 보지 못함]`(청크 + 붙인 근거) 를 따로. 작성 정답·풀이·계획·꼬리표는 **보내지 않음**(맹검).
3. **호출 셋**(모두 닫힌 값 — 코드가 대조):
   - ⓐ **맹검 풀이**: 답만 닫힌 꼴로(4지 = 글자 · O/X = O|X · 단답 = 구간 글 · 목록 = 항목 목록) — 같은 요청을 씨앗 둘(`verify_seeds` — 온도 1.0 · top_p 1.0, 모델 카드 권장 ㉡ synth.yaml)로. 대조 = 코드 정규화 뒤 일치(단답 = 정답 구간 포함 관계 허용 — qagen 사본 · 목록 = 집합 같음).
   - ⓑ **유일성 시험**(4지·O/X — SFT·RL 필수, CPT 는 4지만): 보기마다(O/X 는 반대 판정) 「그 보기를 틀리게(맞게) 만드는 근거 원문 구절」을 **인용**으로. 코드: 구절이 청크(+근거)에 그대로(NFC·공백 접기) · 오답마다 **서로 다른** 구절(같은 구절 하나로 오답 셋 반박 = 무효 신호 — v13 C3 ㉡) · 「원문에 없음」만으로 오답 단정 금지(인용 없으면 실패).
   - ⓒ **축별 닫힌 질문**(따로 부름 — 총평 금지): `scope_narrow`(「질문이 원문의 한정 범위를 빠뜨려 원문보다 넓은 명제가 되었나 — 예/아니오 + 빠진 원문 구절」) · `modality_same`(가능/의무/금지/재량이 원문과 같은가) · CPT 만 `general_knowledge`(다시 쓰이는 일반 지식인가 — 개별 사건·문서 기록 아님). 이유와 라벨이 모순이면(「빠짐 있음」이라 쓰고 「아니오」) 라벨을 믿지 않고 **결측**(교훈 §4.5 · v13 C01~C10 ㉡).
4. **처분 표**(`qv-1` — 정답 확인 방식 Q2-267 (나) · 어긋남 처분 Q2-268 (나), 추천값으로 — 사람 확정 전이라 설정 `qa.gen.verify.mismatch_rule` 에 값 이름으로 둠):

| 정답 고정 | 용도 | 맹검 | 처분 |
|---|---|---|---|
| 코드 | cpt | 1회 — 일치면 끝. 어긋나면 2회째 | 2회째도 어긋남 → **버림** · 2회째 일치 → 채택 + 꼬리표 `blind_split` |
| 코드 | sft | 2회 | 둘 다 어긋남 → 버림 · 하나 → 채택 + `blind_split` + **감사 우선 층**(35.16) |
| 코드 | rl | 2회 | **둘 다 일치만 채택**(하나라도 어긋나면 버림 — 틀린 키 = 틀린 보상, 교훈 §5.4) |
| 모델 | 전부 | 2회 | 둘 다 일치만 채택 |

   - 그다음(맹검을 지난 것만) 유일성 ⓑ 실패 → 버림 · `scope_narrow = 예` 또는 `modality_same = 아니오` → 버림(범위·양태는 코드 검사와 이중) · CPT `general_knowledge = 아니오` → 버림. **단 축 질문 셋은 첫 파일럿에서 「보고만」**(35.10 거름 권한 표 — 정밀도 ≥ 0.5 확인·사전등록 뒤 탈락 승격).
   - 버린 후보도 처분·사유·호출 기록과 함께 `qv_report` 장부에 남음(재생성 없이 처분만 다시 적용 가능 — Q2-268 「되돌리기 쉬움」).
5. **결측**(품질로 세지 않음 — 교훈 §5.3 ③): `finish_reason = length` · 빈 본문 · 형식 실패 · 연결 실패 → 같은 요청을 다음 씨앗으로 `missing_retry`(1) 번 → 그래도 결측이면 처분 `verify_missing`(채택도 탈락도 아님 — 산출에 넣지 않고 따로 셈). 연속 실패 `abort_after_consecutive_failures`(20 — 지금 synth 값과 같은 뜻) → `endpoint_unavailable`(지금 이름) · **결측 몫 > `verify_missing_max_share`(0.05 — 설계 범위)** → 산출은 내되 사후 검사 `qv.missing_share` 실패 → 새 오류 **`verify_missing_excess`**(class human · exit 2 — 「끝점 응답 결측 몫 <x> 가 상한 <y> 를 넘음 — 끝점 상태·출력 상한(verify_max_tokens)을 확인하고 같은 명령(재사용 장부로 성공한 호출은 다시 보내지 않음)」).
6. **호출 장부·재생**: 모든 요청·원응답(추론 칸 포함)을 산출 `calls` 샤드에 — 같은 run 을 다시 돌리면 장부에서 재생(끝점 재현 불가를 덮는 qagen 장부 재생과 같은 뜻 — 엔진 `replay`). 그래서 `determinism = nondeterministic` 이어도 「같은 장부 → 같은 처분」.
7. **참고 비교 행**(D2-1012 「Qwen 122B 는 비교 참고용으로만」): 파일럿 검증 산출 하나에 대해 같은 명령을 Qwen 122B 로 따로 한 번(별도 단계 — each_model 목록 `qa.gen.reference_verifiers`) — 산출은 **보고만**(혼합 입력 금지 — 받는 쪽 precheck 가 `verifier.name ∈ qa.gen.verifiers` 를 봄). 같은 감사 표본에서 탐지율을 나란히 적음(교훈 §5.3 ⑦).

### 35.12 응답 `qa-ans-1` · 풀이 주장 대조 `qa-claim-1`(`qanswer` — SFT 만) · 〔`answer_rule: qa-ans-2` = 생각 글을 학습 글에서 뺌(srt-2) → 34.13〕

> 〔QV-filter → 35.36 ⑤〕 주장 대조의 거름 효과(거름 전·후 결함률 · 두 관점 지표)는 첫 SFT 시범에서 탈락 응답 층까지 판독해 잼 · 주장 대조 실패 처분(탈락 대 재작성)은 열린 결정 Q2-298.

1. **풀기**(교훈 §5.1 「응답」 · §34 `srt-1` 재사용): 31B 생각 켬 · 사용자 턴 = 렌더 그대로(청크·정답 주지 않음 — 닫힌책) · 생각 글 → 「보이는 풀이 → 답 줄」 옮겨 담기(§34.3 ③④ 그대로 — 다듬기 넷 · 특수 글자 남으면 `think_leak` · 응답 학생 토큰 ≤ `SRT_RESPONSE_MAX_V1` 1,536). 답 줄 = `answer-line-1` 로 뽑아 정답과 일치하면 경로 `teacher_correct`.
2. **1차가 생성 검사(답 일치 포함)에서 떨어지면**(§32 `srjr-1` 2차 재사용 · 〔D2-1077 계약 질문 ② 답 — 설계 범위 안 결정〕 2차는 **1차가 정답을 못 맞히거나 생성 검사에서 떨어진 경우에만**: 1차가 정답을 맞히고 **주장 대조(④)에서 떨어진 경우는 2차 없이 `answer_failed`**(꼬리표 `qa:p1:<원인>` 만) — 2차는 정답 제시 재작성이라 주장 대조 실패를 고치지 못하고 호출만 늘림): 정답 + 근거 원문 문장을 주고 다시 쓰기(생각 켬 · 프롬프트 `srw-prompt-2`) → 경로 `rewritten_with_answer`. 숨은 근거 인용(`SRW_HIDDEN_CITE_V3`) 거름 그대로. 그래도 실패면 **그 문항을 내지 않음**(원 응답이 없으므로 `keep_original` 자리가 없음 — 사유 기록). 두 경로의 채택률·풀이 몫은 **섞지 않고 따로 보고**(§34.5 규칙 그대로).
3. **풀이 길이**: 「길게 쓰라」 지시 없음 — 프롬프트는 렌더한 사용자 턴(답 줄 요구만)·2차 `srw-prompt-2` 그대로(교훈 교훈 3). 풀이 몫은 보고 `respgen.qanswer.rationale`(`rsn-1` — 분모 = 답 줄 기록, 35.4 「풀이 포함」 행) · 하한 판정은 받는 mix `sft-overlay` 가 혼합 전체에서(`mix.rationale_share` — D2-0999, mix §52).
4. **풀이 주장 대조 `qa-claim-1`**(교훈 교훈 3 「주장마다 근거 대조」 · §5.2): 풀이 글(답 줄 뺀 글)을 문장으로 나눔(계약 상수 `QA_SENT_SPLIT_V1` — 마침표·물음표·줄바꿈) → gpt-oss 한 번에 문장 목록 + 판정용 근거 원문 → 문장마다 `{label ∈ supported | contradicted | not_in_source | no_claim(연결어·풀이 절차), quote}` · 코드: `supported` 의 인용이 근거에 그대로 · 처분: `contradicted` 하나라도 → 버림 · `not_in_source` 하나라도 → 버림(근거 밖 주장 0 — 35.4) · 인용 불일치(`supported` 인데 인용이 근거에 그대로 없음) → 그 문장을 버림 사유로 셈하되 시도별 원인은 **별도 `cite_mismatch`**(〔D2-1077 계약 질문 ③ 답〕 — `claim_unsupported`(근거에 없음)와 갈라 감사 층 C 사유 진단·꼬리표에 씀; 닫힌 목록 `qa_attempt_cause` 11 → 12, 타입 사전 반영은 구현자 몫) · **1차에서 이 대조에 떨어지면 2차 없음**(② 와 같은 규칙 — `answer_failed` · 꼬리표 `qa:p1:<원인>` 만). 결측 규칙은 35.11 ⑤ 그대로. 풀이가 비면(풀이 0 토큰) 대조 없이 통과(풀이 몫에만 셈).
5. **기록**(35.14 — `qgen_sft_jsonl`): `messages = [user(렌더), assistant(새 응답)]` · `meta.qa` = 질문·정답 · `meta.qgen{…, answer{route, think, claims{n, supported, no_claim}}}`.

### 35.13 거름 · 중복 · 누출 — 그리고 **지문 검사 책임 표**(리뷰 084019Z 「빠진 것」 · 6차 리뷰 082818Z 지적 3 · D2-1011 ③ 이월분)

1. **근접 중복 `qv-dedup-1`**: 같은 run 안 같은 꼴의 질문 글자 5-그램 Jaccard ≥ 0.8 → 하나만(재설계 §2.4 Google 거름 값) · **같은 사실의 다른 꼴은 중복 아님**(CPT — 교훈 §4.1) · SFT·RL 은 같은 사실·같은 사안에서 꼴만 바꾼 것도 하나만 · 남길 쪽 = 정답 확정성 순(맹검 2 일치 > `blind_split`) 다음 id 순.
1′. **용도 간 겹침 `qv-xmode-1`**(〔재검토 090156Z ③ · 091111Z ② — 대조 재료를 「교체 전 qanswer 후보」에서 **출발 모델이 실제 학습한 기록**으로 바꿈〕): RL 과제는 **RL 출발 모델이 SFT 에서 실제로 학습한 기록**(qgen 교체 기록 · 기존 문답 — 사람 저작·재작성 응답 모두)과 겹치면 안 됨(이미 본 답을 보상하지 않음).
   - **대조 재료**(RL 용도 `qverify` 의 제어 입력 둘 — RL 에서 필수 · 칸 이름 정본 = **sft.md §42.32** `sft_trained_ids`): `start_mix` = 출발 모델이 학습한 **최종 혼합 산출**(mix `sft-overlay` 등 `mixed_training_jsonl` — 교체 뒤 기록) · `start_trained` = 그 학습 run 을 **RL 출발 저장점과 함께**(`trained-ids` 의 `checkpoint` 입력) 돌린 `trained-ids` 산출. 시작 전 검사 `inputs.start_trained_pair`: ⓐ `ids.json.records_content_id` = `start_mix` 의 content_id ⓑ **`ids.json.checkpoint` 가 null 이 아님**(저장점 없이 실행 끝까지 센 산출은 출발 저장점의 「본 기록」과 다를 수 있음 — 거부) — 어긋나면 `input_invalid`. 대조 대상 = **`lists/trained.json`**(실제 학습 집합 — 그 저장점 걸음까지 · `eligible` 아님)에 든 id 의 `start_mix` 기록만.
   - **열쇠 둘**(용도·꼴·렌더 지시 글을 뺌): **질문 열쇠** = norm-1(사용자 턴에서 지시 글·보기 표지를 뗀 질문 줄기 — mix `ndb-text-1` 과 같은 꺼내기 사본) — **모든 학습 기록에서 만듦**(기존 문답 포함) · **사실 열쇠** = `source_doc_id` + `|` + norm-1(정답 근거 문장) — 기록에 근거 좌표가 있을 때만 만듦(qgen 기록 = `meta.gen.answer.sentence` · 기존 문답은 원천 칸에 근거 문장이 있는 과제만) — **만들 수 없는 기록 수를 따로 셈**(`fact_key_unrecoverable`).
   - **처분**: RL 후보의 질문 열쇠 또는 사실 열쇠가 학습 기록 열쇠와 같으면 **뺌**(사유 `used_in_sft` · 귀속 = SFT). 셈 = measure `respgen.qverify.cross_mode{start_mix, start_trained(content_id), trained_records(= `ids.json.counts.trained` 를 옮겨 적음), question_keys, fact_keys, fact_key_unrecoverable, hits{question, fact, both}, hits_by_origin{qgen, existing}, dropped}`.
   - CPT 담금질 산출과의 겹침은 **보고만**(같은 사실을 사전학습 글과 지시학습 꼴로 함께 보는 것은 D2-1007·교훈 §4.1 의 「같은 사실 여러 꼴」 — 빼지 않음, `cpt_overlap` 칸). 다섯 평가 몫 지문 차단(③)과는 별도 검사·별도 칸.
   - **같은 학습 실행 확인**(〔091750Z ② · sft.md §42.32 R3〕 — 같은 혼합을 다른 시드·걸음 수로 학습한 두 모델은 본 기록이 다를 수 있음): `start_trained` 의 `ids.json.run.trace_content_id`(`run` 아래 칸 — 최상위 칸 아님) · `ids.json.checkpoint{content_id, role, step}` · `ids.json.steps.counted` · `records_content_id` · `init_content_id` 를 산출 머리 `xmode.start` 에 그대로 옮김 — **qverify 산출 → trainset `exam_rl` 과제 산출 머리까지 세 값(`checkpoint.content_id` · `steps.counted` · `run.trace_content_id`)을 바꾸지 않고 전달·기록**(〔092739Z ②〕). 같은 학습 실행의 1바퀴 끝 저장점과 마지막 저장점은 실행 식별값(`run.*`)을 공유하므로 **실행 일치만으로는 부족** — 판정은 저장점 content_id 로 함(아래 rl 확인). 저장점이 그 학습 실행에서 나왔는지는 `trained-ids` 가 자기 시작 전 검사 `edges.checkpoint_same_run` 으로 이미 확인함(sft.md §42.32). **rl 쪽에서 확인**(35.22 rl 쪽 요구 ⑤ — rl.md 반영은 rl 회차 몫): RL `init` 체크포인트 content_id = `xmode.start.checkpoint.content_id`(**같은 실행의 다른 바퀴 저장점이면 거부** — 1바퀴 끝 저장점으로 거른 과제를 마지막 저장점 출발에 쓰면 2바퀴째에 본 문항이 남음) **그리고** rl `start_data` 의 overlay content_id = `xmode.start.records_content_id` — 하나라도 다르면 과제 거부. 기존 학습을 다시 하지 않음(`trained-ids` 는 CPU 재구성).
   - 출발 모델이 바뀌면(새 SFT 학습) RL `qverify` 를 그 출발의 `start_mix`·`start_trained` 로 다시 돌림(열쇠에 둘의 content_id 가 듦 — 저절로 새 run). rl 은 자기 출발(`start_data`)과 이 두 입력이 같은지 확인(35.22 rl 쪽 요구).
2. **문서 간 같은 토큰열**(교훈 §4.3 ⑥ — 매뉴얼끼리 겹치는 문단 ㉢ `work/data-engineer/blend-relevance-2026-12-03/REPORT-r2.md` §6 직접 확인): 원천 run 안에서 정답 + 근거 문장 정규화 열쇠가 같은 문항은 대표 하나(문서 id 순). 원천 사이 겹침은 혼합이 셈(mix `xdup-1` 자리 — 이 도구는 보고만).
3. **평가 누출**(〔eval §50 ② · D2-1063·1065〕 qverify 는 지문 목록 `list.json.rule = "leakprint-1b"` 인 산출만 받고(다르면 `input_invalid`), `list.json.near_dup` 다섯 칸(`exact_max_chars`·`jaccard_from_chars`·`jaccard`·`short_min_words`·`answer_token_vocab`)을 읽어 `ndb-1` 에 넘김 — 값을 따로 설정에 두지 않음): 최종 문항에서 꺼낸 대조 글(〔161735Z ①〕 4지 = 지시 줄을 뗀 질문 줄기 + 정렬한 보기 · O/X = 지시 줄을 뗀 진술 · 단답 = 지시 줄을 뗀 질문 — 렌더한 사용자 턴 통째가 아님 · 차단·사후 검사·용도 간 겹침 열쇠가 모두 이 하나의 꺼내기(mix `ndb-text-1` 공용 사본)를 씀)에 `ndb-1`(mix §54.1 판정 함수 — 공용 사본, 봉인 도구 `final_gen` 근접 판정 그대로 · **사본 출처 = pbench 소스**(eval `nearcopy/` 를 다시 베끼지 않음 — sha 대조는 pbench 와) · 짧은 글 문턱 = 목록 `list.json` 머리 `near_dup`(eval.md §50) · 목록 `rule = "leakprint-1b"` 대조(eval.md §52 ② — 아니면 input_invalid) · 〔**구현 상태**: respgen R-qg2 보강 회차에서 **반영 중** — ㉠ 2026-12-04 작업 트리 `qvleak.py` 에 `LEAK_LIST_RULE_V1 = "leakprint-1b"`·`near_dup` 다섯 칸 읽기가 들어가 있으나 커밋 전(마지막 커밋 6d4ef21 은 미반영) · 커밋되면 그 구현 기록이 「완료」로 바꿔 적음〕)을 돌려 적중 → 버림(사유 `blocklist` — mix 와 같은 이름) · 대조 불가(질문 글 없음) → 버림(`unscannable`). 보존 목록(`registry`)·차단목록(`blocklist`) 파생 층 대조도 같은 자리(qagen 사본).
   - **추출 규칙 하나**(〔plan-reviewer 161126Z ① · 구현 보고 §38.3〕): qverify 의 모든 지문·겹침 대조 경로 — 다섯 평가 몫 지문 차단(`ndb-1`) · 산출 사후 검사(`qv.leak_zero`) · 용도 간 겹침 질문 열쇠(`qv-xmode-1`) — 는 **같은 질문·보기 추출 규칙**(mix `ndb-text-1` 의 공용 사본)을 씀: 4지 = 지시 줄을 뗀 질문 줄기 + **정렬한 보기**(보기를 잃지 않음) · O/X = 지시 줄을 뗀 진술 · 단답 = 지시 줄을 뗀 질문. 경로마다 다른 꺼내기를 쓰면 같은 문항이 한 경로에서는 걸리고 다른 경로에서는 빠짐(합성 대조에서 O/X 지시 줄이 붙은 29자 같은 진술을 놓친 사례 — §38.3). **적중 0 은 이 통일이 구현된 뒤에만 누출 차단의 근거**로 씀(그 전 산출의 적중 0 은 보고만 — 구현 몫).
   - **하류 복원 의무**(〔plan-reviewer 161349Z ① · §35.14 생산자 의무 · mix §54.1 소비자 의무와 같은 문장〕): qverify 산출 기록은 보기를 구조 칸(`meta.gen.options` · 정답 글자 `meta.gen.letter` — 〔D2-1104 ① (b) 문안을 구현에 맞춤 · 기록 바이트 불변〕)으로 보존하고, 그 산출을 받는 mix(`swap-plan`(SFT 경로 qverify → qanswer → **swap-plan** → swap-apply 의 교체 후보 지문 검사 — mix §55.2 ②) · `blend-relevance`(지금 파일럿 — 본 혼합에서 `blend` 로 받으면 `blend` 도 같은 보기 복원·검사 의무 · 〔161735Z ②〕) · `rl` — `sft-overlay` 는 기준 혼합의 near_block 만, qgen 문항을 받지 않음 · 〔161558Z ①〕)는 렌더된 사용자 턴이 아니라 그 구조 칸에서 질문 + 정렬한 보기를 복원해 `ndb-text-1` 과 같은 글로 지문 대조한다 — 적중 0 은 생산자·소비자 양쪽 통일이 구현된 뒤에만 누출 차단의 근거.
4. **자리 고르기**: 자리마다 남은 후보 가운데 하나(정답 확정성 → 꼴 다양화 기여 → id). 〔판 2 `qv-pick-2` — 답 비노출을 둘째 순위로 · 35.27 ⑤〕
5. **지문 검사 책임 표**(mix §54.1 표의 「respgen `qgen` — 계약 미작성」 줄을 이 표가 채움 — 모든 계약에서 같게):

| 경로 | 생성 쪽 검사(적중 0 보증) | 혼합 쪽 검사 | 소비 쪽 확인 | 목록 식별자 · 누락·불일치 처분 |
|---|---|---|---|---|
| CPT 담금질(qverify cpt → mix `blend-relevance`(지금 파일럿) / `blend`(본 혼합 — 같은 의무)) | **`qverify`**(위 ③ — 산출 머리 `leak{list_content_id, checked_here: true, hits, unscannable}`) | **mix 담금질 명령**(`blend-relevance`·`blend` — `near_block` 참, mix §54.2 · 〔161857Z〕 `qgen_verified_jsonl` 기록의 대상은 `meta.qa.question` 만이 아니라 **§54.1 추출 규칙**: 질문 줄기 + `meta.gen.options` 정렬 보기(4지) · 지시 줄 뗀 진술(O/X) · 질문(단답)) | cpt 없음 · rl(이식본 출발일 때 — rl.md §3.1 (다)) | `art://eval/eval-leak-fingerprints-v1@v1`(지금 승인 판 — D2-1090) **같은 문자열 하나**(mix §54.4 「같은 판 묶기」에 qgen 참조 포함) · 생성 쪽: 목록 없음·몫 빠짐·`items ≠ expected`·글 칸 → 시작 안 함(`input_invalid` — mix `inputs.leak_list_parts`·`no_text` 와 같은 검사 이름·글) · 혼합 쪽(〔162144Z〕 mix §54.6 ⑤ · §55.1 ③ 과 같은 문장): ⓐ `leak_list` 누락 또는 `near_block` 꺼짐 = `param_invalid`(검사 `params.near_block_inputs` — 파라미터를 고침) · ⓑ 둘 다 있으나 그 목록 판(content_id)이 qgen 입력 산출 머리의 목록 기록(qverify 산출 `leak.list_content_id` · qanswer 산출 `leak_list_passthrough.input_list_content_id`)과 다름 = `input_invalid`(검사 `inputs.qgen_leak_same` — 입력을 고침) |
| SFT(qanswer → mix `swap-plan` → `swap-apply` 교체 몫) | **`qverify`**(같음) — `qanswer` 는 사용자 턴을 바꾸지 않으므로 **전달 기록**만(`leak_list_passthrough{input_list_content_id, checked_here: false}` — selfrw 와 같은 칸 이름) | **mix `swap-plan`**(들어갈 qgen 기록에 `ndb-1` · 전달 기록 = 이 run 의 `leak_list` — mix 판 16 §55.2 ②) · 복사되는 기준 혼합 기록은 그 산출의 `mix.near_block.list_content_id` 가 이 run 의 `leak_list` 와 같아야(없거나 다르면 `pre_status = leak_list_mismatch` — 계획 보류 · mix §55.2 ⑤ · 〔094030Z ②〕) | sft 없음 · rl(출발 overlay 의 `mix.near_block` — rl.md §3.1 (나)) | 같은 문자열 · 전달 기록 = qverify 머리 값과 같아야(다르면 `input_invalid`) |
| RL(qverify rl → trainset `exam_rl` → mix `rl` → rl) | **`qverify`**(같음) | **mix `rl`**(`near_block` 참) | **rl** `edges.leak_list_same` + 재확인 `leak_residual`(rl.md §3.1 ④) | 같은 문자열 · trainset `exam_rl` 은 qverify 머리의 `list_content_id` 를 산출 머리로 전달(검사 주체 아님 — 35.22 trainset 쪽 요구) |

   - **누락 시 중단**: `qverify` 는 `leak_list` **필수**(없으면 시작 안 함). 받는 혼합 명령은 qgen 계보 입력이 있으면 자기 `leak_list` 도 필수로 보고(파라미터 `near_block` 이 거짓이어도 qgen 입력이 있으면 `param_invalid` — 「qgen 산출은 지문 차단 없이 섞을 수 없음」), 생성 쪽 머리 칸이 없거나 다르면 `input_invalid`. 그래서 「지문 차단 없이 만든 qgen 문항」은 어느 학습 자료에도 들어가지 못함(안전한 쪽으로 막힘 — rl.md §3.1 과 같은 방향).
   - sft.md §42.31 의 「qgen 경로의 지문 검사 책임 — 보류」(D2-1016)는 이 표로 닫는다(그 절은 다른 설계자 몫 — 고치지 않음, 조율자 통지).

### 35.14 산출 꼴 — types.toml 제안(문안 · record 문자열은 시험 오라클이 파싱하므로 구현 회차 R-qg 가 test-engineer 와 한 커밋으로)

```toml
[types.qgen_candidates]          # 생산자 respgen qgen 계약 판 5(respgen.md §35) — 뿌리 타입(학습 자료가 아님: 어떤 학습·혼합 역할도 받지 않게)
status = "v1-draft"
provenance_class = "synthetic"
summary = "문답 후보 — 재료 계획·후보(코드 검사 결과·탈락 사유 포함)·31B 호출 장부. 검증(qverify)만 읽음"
files = ["qgen.json", "facts/shard_{idx:06d}.jsonl.zst", "candidates/shard_{idx:06d}.jsonl.zst", "calls/shard_{idx:06d}.jsonl.zst"]
record = "candidates: {id, mode, slot_id, form, key_kind, fact_id, unit{chunk_id, chunk_sha256, source, source_doc_id, unit_key}, question, scene?, options?[{text, from}], answer{text, start?, end?, sentence{text, start, end}, letter?, truth?, correct_statement?}, swap?{from, to, kind}, render?{user, prompt_ref, sha256}, evidence_attached[{doc_id, start, end}], tags[], checks{<검사 id>: pass|fail|skip}, status, reason?, self_solve?{k, answers[], agree, quote_ok}, gen{model{name, repo, revision, content_id}, prompt{id, sha256}, sampling{temperature, seed}, attempt, think_tokens, think?}} · facts: {id, chunk_id, kind, cand?, answer_quote?, scope{text, start, end}, modality, k_point, a_point?, status, reason?}"
# 〔R-qg-crit-wire 정렬 — 판 2(gen_rule = qg-gen-2) run 만 · 판 1 기록은 칸 없음〕 gen.think ∈ {on, off_retry}(후보를 낸 호출 — 생각 끔 재시도면 off_retry · 호출 장부 칸 이름은 think_mode) · facts.answer_quote = 계획이 적은 원문 정답 구절(cand 가 null 일 때만) · 코드 확인을 지나면 cand = {n: null, kind: plan_span, start, end}(§35.27 ①)
# id = "qg:<mode>:<form>:<chunk_id>@<자리 열쇠>~<후보 번호>" — 자리 열쇠 = 정답(또는 사실) 좌표에서 파생(순번 없음). status ∈ {candidate, dropped}. key_kind ∈ {code, model}.
# qgen.json = {command, mode, rule_versions{qg-plan-1, qg-assign-1, qg-gen-1, qg-key-1, qg-shuffle-1, qg-check-1}, prompt_pack_sha256, profile(용도 프로필 값 전체), inputs[{role, content_id}], generator{…}, engine{…}, counts{chunks, facts, slots, candidates, dropped{<사유>: n}}, shuffle{by_letter{A,B,C,D}}, seeds?{used, leak_dropped}, leak?{list_content_id}}
checks = ["qgcand.fields", "qgcand.ledger_closed", "qgcand.shuffle_recount"]
requires = ["qgcand.spans_in_chunk"]   # 〔R-qg1 구현 보고 ②〕 요구 이름은 requires 에만(계약 시험 test_contract_types 가 checks∩requires 겹침을 거부 — examgen 선례) · 생산자 qgen 의 tool.toml postcheck 에 같은 이름을 둬 폐포 ② 성립   # 소비자(qverify): 코드 칸 좌표가 부모 청크 글과 같음(청크 계보는 qverify 시작 전 inputs.chunks_same 이 봄)

[types.qgen_verified_jsonl]      # 〔R-qg2 보고 ③〕 files = ["qverify.json", "records/shard_{idx:06d}.jsonl.zst", "calls/shard_{idx:06d}.jsonl.zst"](머리 · 채택 기록 · gpt-oss 호출 장부) — 생산자 respgen qverify — synthetic_jsonl 의 자식(받는 쪽 mix blend·blend-relevance 의 qa 역할이 하위 타입을 받음 ㉠ mix 판 8). mode 가 cpt 가 아닌 산출을 담금질에 넣는 것은 mix 시작 전 검사가 막음(35.22)
status = "v1-draft"
is_a = "synthetic_jsonl"
provenance_class = "synthetic"
summary = "검증을 지난 문답(채택분만) — messages[user(질문 — sft·rl 은 렌더한 사용자 턴), assistant(정답 — cpt 는 답 꼴 span_sentence 의 재료 칸, sft·rl 은 답 줄)] + meta.gen(qagen 과 같은 칸: unit_id·chunk_sha256·form·fact_id·answer{span,start,end,sentence,sentence_start,sentence_end}·options?·truth?·generator…) + meta.qgen{mode, key_kind, verify{…}, tags[], leak{…}}"
record = "synthetic_jsonl + meta.qgen{mode, slot_id, key_kind, fact{kind, scope}, verify{verifier{name, served_model}, blind[{seed, answer, match}], uniqueness?{quotes_ok, distinct}, axes{scope_narrow, modality_same, general_knowledge?}, outcome, rule_ref}, tags[], self_solve?{k, agree}, chance}"
# 〔R-qg-crit-wire 정렬 — 판 2(verify_rule = qv-2) run 만〕 meta.gen.pick = {rule: qv-pick-2, exposure}(자리 고르기 — 정답 어절 가운데 질문·사안 글에 나오는 몫 · 앵커가 진술·보기에 드는 꼴은 null · §35.27 ⑤) — meta.gen 은 record 문자열 밖(부모 synthetic_jsonl 칸)이라 주석으로
checks = ["qgv.fields", "qgv.key_recheck", "qgv.evidence_in_chunk", "qgv.dedup_recheck", "qgv.xmode_recheck", "qgv.shuffle_balance"]   # qgv.xmode_recheck = RL 산출만(start_mix·start_trained 로 다시 셈) · 요구 이름(qgv.verified·qgv.leak_zero)은 requires 에만 두고 생산자 qverify 의 tool.toml postcheck 에 같은 이름(〔090156Z 「빠진 것」〕 의 뜻 그대로 · R-qg1 보고 ② 규칙)
requires = ["qgv.verified",      # 소비자(mix·trainset·qanswer): 모든 기록 verify.outcome ∈ {pass, pass_split} 이고 rule_ref = qv-1
            "qgv.leak_zero"]     # 소비자(mix·trainset): 산출 머리 leak.list_content_id 가 있고 그 목록으로 다시 돌린 ndb-1 적중 0
            # + 상속: split.no_registered_units · record.lineage · gen.unit_lineage · gen.no_held_out · gen.single_model(생성기 = 31B 하나 · 검증기는 generator 가 아님)

[types.qgen_sft_jsonl]           # 〔R-qg3 ② — 문안, 타입 사전 반영은 R-qg2 보강 회차 구현자 몫〕 files = ["qanswer.json", "records/shard_{idx:06d}.jsonl.zst", "calls/shard_{idx:06d}.jsonl.zst"](머리 · 기록 · 31B·gpt-oss 호출 장부) — 생산자 respgen qanswer — training_jsonl 의 자식(synthetic_jsonl 의 자식이 아님: 담금질 qa 역할이 지시학습 응답 기록을 받지 않게 — synthetic_sft_jsonl 과 같은 까닭)
status = "v1-draft"
is_a = "training_jsonl"
provenance_class = "synthetic"
summary = "검증 문답 + 31B 생각 켬 응답(보이는 풀이 → 답 줄) + 풀이 주장 대조 결과"
record = "training_jsonl + meta{task{family, form, share_tags[], chance}, exposure_key, gen{unit_id, chunk_sha256, form, fact_id, answer{span, start, end, sentence, sentence_start, sentence_end}, generator{name, family?}}, qgen{mode = sft, slot_id, form, key_kind, fact_id, verify{outcome}, tags[], answer{route ∈ {teacher_correct, rewritten_with_answer}, think{thought_tokens, response_tokens}, claims{n, supported, no_claim}, model{name, repo, revision, content_id}, student{name, content_id}}, leak_list_passthrough{input_list_content_id, checked_here}}}"
# 〔R-qg3 ③ · 125253Z · 131115Z ①〕 meta.gen = **필수 기록 칸** — 부모 qverify 기록의 meta.gen 을 그대로 옮김(용도 간 겹침 qv-xmode-1 의 사실 열쇠가 meta.gen.answer.sentence 를 읽음 · 부모 일치 검사 유지). generator 는 name 만 필수 · family 는 부모 기록에 있을 때 보존(family?). 해설은 record 문자열 밖(시험이 record 문자열을 바이트로 대조)
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc", "messages.roles",
          "messages.no_think", "qga.claims_clean", "qga.user_turn_rendered"]   # 요구 이름(qga.answer_line_last·qga.leak_passthrough)은 requires 에만 · 생산자 qanswer 의 tool.toml postcheck 에 같은 이름(R-qg1 보고 ② 규칙)
requires = ["split.no_registered_units", "record.lineage",   # 상속
            "qga.answer_line_last",       # 소비자(mix sft-overlay — rsn-share-1 의 답 줄 판정): 마지막 줄 answer-line-1 로 뽑히고 정답과 같음
            "qga.leak_passthrough"]       # 소비자(mix): leak_list_passthrough.input_list_content_id = 부모 qverify 머리 값(null 아님)
```

- 보고 타입 **`qgen_report`**(셋 공용 — 글 없음 · 〔R-qg1 보고 ③〕 **R-qg2 에서 타입·보고 산출(`qg_report`·`qv_report`)을 함께 넣음** — R-qg1 은 타입 하나 제한으로 보고 산출 없이 measure 로만 보고): `report.json = {command, mode, counts, by_form, by_source, by_chunk_summary, dispositions{<처분>: n}, missing{…}, leak{…}, cost{calls, tokens_in, tokens_out, gpu_seconds}, rule_versions}` · `outcomes/shard_*.jsonl.zst` 줄 = `{id, status, reason?, tags[]}`(문항 글 없음).
  - **명령별 머리 칸**(〔plan-reviewer 125635Z 조건 2 — 계약 몫〕 · 문안 — 타입 사전 반영은 R-qg2 보강 회차 구현자 몫): `report.json` 에 `records_content_id`(같은 실행의 주 산출)와 아래 셋.

| 명령 | 부모(`parent_content_id`) | 처분 줄 `status` · `reason` 목록 | 감사 모집단 칸 |
|---|---|---|---|
| `qgen`(`qg_report`) | 없음(입력 청크 — `inputs`) | `candidate` · `dropped` · 사유 = `qg_drop_reason` | 없음(후보는 투입 대상이 아님) |
| `qverify`(`qv_report`) | 후보 산출 `qgen_candidates` content_id | `pass` · `pass_split` · `dropped` · `verify_missing` · 사유 = `qv_drop_reason` | `audit{rule: "qa-audit-1", seed, population{content_id(= 이 qverify 산출), N(채택 수), ids_sha256}, layers{A, B, C}}` — CPT·RL 의 투입 승인 모집단 · `method_compare`(teacher_vote 대조 칸) |
| `qanswer`(`qa_report`) | 검증 문답 산출 `qgen_verified_jsonl` content_id(`mode = sft` · 참고 행·teacher_vote 아님) | 채택 = 부모의 검증 처분 그대로(`pass` · `pass_split`) · `dropped` — 〔131908Z ③ · §36 ② 와 같은 규칙〕 응답 시도 둘(1차 풀기 · 2차 정답 제시 재작성)이 **모두** 실패하면 사유는 **`answer_failed` 하나**로 집계 · **1차 풀이가 생성 검사는 지났으나 주장 대조(`qa-claim-1` — 모순·근거 없음·인용 불일치)에서 떨어진 경우도 `answer_failed` 한 건 · 2차 호출 없음 · 꼬리표는 `qa:p1:<원인>` 만(`qa:p2` 없음)**(〔132619Z ②〕 — §35.12 ④ 의 즉시 버림 경로) 이고, 시도별 원인(길이·형식·생각 누출·주장 모순·근거 없음·인용 불일치·언어 등)은 꼬리표 **`qa:p1:<원인>`·`qa:p2:<원인>`** 에만 남김 · 답 줄 꼴이 아닌 검증 기록은 생성하지 않고 `answer_failed` + 꼬리표 `qa:not_answer_line` — 같은 실패가 보고서마다 다른 사유로 집계되지 않게(`claim_contradicted`·`claim_unsupported` 는 사유가 아니라 꼬리표 원인으로) · `verify_missing`(주장 대조 결측) · 타입 사전 반영(qanswer 처분 줄 사유 = `answer_failed` 만)은 구현자 몫 | `audit{rule: "qa-audit-1", seed, population{content_id(= 이 qanswer 산출), N(채택 수), ids_sha256}, layers{A{ids_sha256, n, by_route{teacher_correct, rewritten_with_answer}: {ids_sha256, n}}, B, C}}` — SFT 의 투입 승인 모집단 |

  - **감사 층 재구성 검사**(〔125910Z ①〕 — qverify·qanswer 보고 모두 · `report.ledger_matches_records` 의 갈래): 사후 검사가 **재구성 입력 = 최종 산출의 채택 id 전체 + 처분 장부(`outcomes`) + 보고에 기록된 `seed` + 층별 표본 수(n_A·n_B·n_C)** 로 층을 **A → B → C 순서**로 다시 뽑아 보고 칸과 **통째로** 대조(〔131908Z ②〕 — 채택 id 만으로는 B·C 를 재구성할 수 없음): **A** = 전체 채택 id 에서 `sha256("audit:<seed>:<id>")` 순 앞 n_A · **B** = A 를 뺀 채택 id 가운데 꼬리표 `blind_split` 이 있는 것에서 `sha256("audit-b:<seed>:<id>")` 순 앞 n_B · **C** = 처분 장부의 탈락 id 를 사유별로 나눠 n_C 를 사유별 탈락 수에 비례 배분(각 사유 몫 = ⌊n_C × 그 사유 탈락 수 ÷ 전체 탈락 수⌋, 남는 끝수는 탈락 수가 큰 사유부터 1 씩 · 탈락 수가 같으면 사유 이름 순) · 사유마다 sha256("audit-c:<seed>:<id>") 순 앞 몫 — 〔132619Z ①〕 비례 배분 하나뿐(옛 「사유 수 > n_C 면 큰 사유부터 1 씩」 예외는 지움 · 타입 사전 `qgen_report` 설명도 이 문장으로 맞춤 — 구현자 몫) · 〔132817Z〕 ① 실제 n_C = min(설정 n_C(기본 50 — 상한), 전체 탈락 수) ② 탈락 0 이면 층 C 를 비우고 보고에 「산출 불가」 ③ 보고에 사유별 **`{population, n, wrong_drop, out_of_scope}`** 넷을 남기고(〔D2-1077 계약 질문 ① 답〕 `out_of_scope` = n 이 0 인 사유의 표시 — n = 0 과 같은 뜻이지만 소비자가 분모 제외를 명시적으로 읽도록 둠 · 타입 사전 반영은 구현자 몫)(〔132944Z〕 — `population`·`n` 은 qverify·qanswer 보고에 적고, `wrong_drop`(감사에서 「버리지 말아야 했다」로 판정된 수)은 감사 판정 결과이므로 **감사 결과 머리**에 적으며 보고 칸에는 자리만 null) 표본 0 인 사유는 「추정 범위 밖」으로 표시 — 잘못 버린 비율 = Σ_s (wrong_drop_s ÷ n_s × population_s) ÷ Σ_s population_s(**표본이 있는 사유 s 만** · 그 범위)로 보고하고 전체 탈락의 오탈락률로 해석하지 않음 · qanswer 는 재구성한 층 A 를 기록의 실제 `meta.qgen.answer.route` 로 나눠 경로별 `{ids_sha256, n}` 을 대조(경로별 표본 꼴은 id 목록이 아니라 `{ids_sha256, n}`).
  - **qanswer 보고의 일치 조건**(사후 검사 `report.ledger_matches_records` 의 qanswer 갈래): `population.content_id` = `records_content_id` = 이 실행의 `qgen_sft_jsonl` 산출 content_id · `population.N` = 그 산출의 기록 수 = 처분 줄 가운데 `pass`·`pass_split` 수 · 경로별 층 A 표본 id 는 모두 그 산출의 기록이고 `meta.qgen.answer.route` 가 그 경로와 같음 · 층 A 표본 합 = 같은 확률 추출(35.16 4′ ②)로 뽑은 n.
- **생산자 의무 — 보기 구조 칸 보존**(〔161349Z ①〕 · mix §54.1 과 같은 문장): qverify 산출 기록은 보기를 구조 칸(`meta.gen.options` · 정답 글자 `meta.gen.letter` — 〔D2-1104 ① (b) 문안을 구현에 맞춤 · 기록 바이트 불변〕)으로 보존하고, 그 산출을 받는 mix(`swap-plan`(SFT 경로 qverify → qanswer → **swap-plan** → swap-apply 의 교체 후보 지문 검사 — mix §55.2 ②) · `blend-relevance`(지금 파일럿 — 본 혼합에서 `blend` 로 받으면 `blend` 도 같은 보기 복원·검사 의무 · 〔161735Z ②〕) · `rl` — `sft-overlay` 는 기준 혼합의 near_block 만, qgen 문항을 받지 않음 · 〔161558Z ①〕)는 렌더된 사용자 턴이 아니라 그 구조 칸에서 질문 + 정렬한 보기를 복원해 `ndb-text-1` 과 같은 글로 지문 대조한다 — 적중 0 은 생산자·소비자 양쪽 통일이 구현된 뒤에만 누출 차단의 근거. (타입 사전 `qgen_verified_jsonl`·`qgen_sft_jsonl` 의 필수 칸 반영은 구현자 몫)
- **R-qg1 구현이 정한 것**(설계 범위 안 — 장부 「설계 범위 안의 결정」, 계약에 반영만 · 구현 기록 tool-builder 기억 `project-respgen-qgen-r-qg1`): measure **`respgen.qgen.cost`**(31B GPU 초 — 35.15 비용 누적의 qgen 몫) · `qgen.json` 칸 `cost`·`checks_report_only` · 닫힌 목록 이름(`plan_*` 일곱 · `prompt_too_long`) · 시작 전 검사 `inputs.chunks_unique`(같은 청크 두 번 금지)·생성기 선언의 생각 켜는 법 검사 · 꼬리표 `report_only:<검사 이름>`·`ref_unclosed`·`cand_null`(계획 사실에 코드 후보 없음)·`no_stratum` · 사실 id `<청크 id>#fNN` · O/X 짝(`ox_pair`) 기록 꼴 = 질문 줄 + 진술 둘 · `answer.letter` ∈ {`OX`, `XO`}.
- **R-qg2 구현이 정한 것**(설계 범위 안 — 계약에 반영만 · 구현 기록 tool-builder 기억 `project-respgen-qverify-r-qg2`): ① 근거 닫기 글은 `qgen.json` `inputs` 의 evidence content_id 로 찾아 읽음 ② 거름 순서 = 차단목록·지문(`ndb-1`) → 용도 간 겹침(`qv-xmode-1`) → 근접 중복 → 문서 간 같은 토큰열 → 자리 고르기 ③ 같은 자리에서 진 후보·근접 중복은 사유 `dedup` + 꼬리표 `dedup:slot_pick`·`dedup:near`·`dedup:same_fact`·`dedup:cross_doc` ④ `method = teacher_vote` 산출은 `verifier.name = "teacher_vote"`(mix 의 `inputs.qgen_mode`·verifier 목록 검사가 거부 — 대조 전용) + 기록 칸 `vote` ⑤ GPU 초는 measure 에만(qverify 는 GPU 를 쓰지 않음 — `own.gpu_seconds = 0`) ⑥ 시작 전 검사 이름 `inputs.evidence_found`·`inputs.self_solve_k`(teacher_vote 는 후보의 `self_solve.k` ≥ 4)·`inputs.leak_rule` ⑦ 감사 층 A 모집단 = qverify 산출(CPT·RL 의 투입 승인 대상 — 파라미터 `audit_seed`·`audit_n` 기본 0·150 으로 뽑은 id 목록을 산출에 남김) · SFT 의 투입 승인 모집단(qanswer 산출) 뽑기는 R-qg3. **보강 회차에서 더 정한 것**: ⑧ CPT 는 쏠림 경보 없이 보고만(`alarm` = null + 이유 칸) ⑨ 경보 칸 꼴 `balance{state ∈ alarm | ok | no_subject, bounds, out, p_tail}` ⑩ 검증 전 위치별 후보 수 = qverify 가 **실제로 받은** 후보 기준(표본 실행이면 고른 후보) ⑪ 보고 머리 `parent_content_id`(qgen = null · qverify = 후보 산출 · qanswer = 검증 산출)와 일치 검사 `report.ledger_matches_records` ⑫ 닫힌 목록 `qv_drop_reason` 은 타입 사전 `[types.qgen_report.enums]` 에 선언 · 생산자 사본 상수 `QV_DROP_REASONS_V1`.
- **R-qg3 구현이 정한 것**(설계 범위 안 — 계약에 반영만 · 구현 기록 §36): `lang` 판정 = 답 줄을 뺀 새 응답의 한글 몫(사용자 턴이 한글일 때만) · `meta.task.family = qgen` · `share_tags` = 꼴 묶음(`mcq4`·`ox`·`short`) · 경로 꼬리표 `route:teacher_correct`·`route:rewritten_with_answer` · 채택 기록의 상태 = 검증 처분(`pass`·`pass_split`) 그대로.
- **채택 0 처분**(R-qg1 보고의 열린 것 — 설계 범위 안 결정): 모든 청크가 문맥 초과·계획 실패·탈락이어서 `status = candidate` 후보가 0 인 run 은 **사후 검사 `qg.no_candidates` 실패**(지금 사후 검사 실패 경로 그대로 — 새 오류 이름 없음 · 산출이 승인 대상이 되지 않음 · 사유 셈은 measure 에 남음). 빈 산출을 「끝남」으로 두면 qverify 가 빈 묶음을 받아 하류가 조용히 비기 때문.
- 닫힌 목록(types.toml `enums` 자리 — 〔122521Z ②〕 **문안만 — 타입 사전 반영은 R-qg2 보강 회차의 구현자가 함**): **`qg_drop_reason`** = 지금 타입 사전에 있는 목록 그대로 보존(생산자 상수 `qgcheck.QG_DROP_REASONS_V1` — 생성 단계 사유와 검증·응답 단계 사유를 이미 함께 둠) · **새 `qv_drop_reason`** = `qg_drop_reason` 전부 + **`used_in_sft`**(35.13 ①′ — 검증 단계에서만 생기는 사유) — qverify 가 쓸 수 있는 사유 목록. `qgen_report` 의 사후 검사 `report.shape` 는 qgen 처분 줄에는 `qg_drop_reason`, **qverify 처분 줄에는 `qv_drop_reason`** 을 참조(지금 주석 예외 「+ qverify 의 used_in_sft」를 이 선언으로 대체). 목록 구성(참고 — 정본은 타입 사전): 35.10 검사 id 와 `plan_*`·`order_dependent`·`seed_copy`·`blocklist`·`unscannable`·`dedup`·`blind_mismatch`·`uniqueness_failed`·`scope_narrow`·`modality_changed`·`not_general`·`claim_contradicted`·`claim_unsupported`·`answer_failed`) · 처분(`pass` · `pass_split` · `dropped` · `verify_missing`).

### 35.15 measures(접두 `respgen.qgen.` · `respgen.qverify.` · `respgen.qanswer.` — 보고 칸, 문턱 판정은 35.16·사후 검사만)

- **`respgen.qgen.counts`**: `{chunks, chunks_empty_plan, facts{planned, kept, by_kind}, slots, candidates, dropped{<사유>: n}, by_form{<꼴>: {slots, candidates, dropped}}, by_source{…}, by_stratum{<층>: {chunks_in(그 층에서 처리한 입력 청크 — 후보 0 인 청크 포함), chunks_with_candidates, candidates}}}`(〔161126Z ②〕 `by_stratum` 새 칸 — 구현 몫) · 정식 승인 조건 「층 여섯 × 8 입력 확인」(35.17 ① · 레시피 `qgen_cpt_pilot` 순서 주석)은 **이 칸의 `chunks_in`** 을 읽음(층마다 8).
- **`respgen.qgen.cost`**(〔113042Z ②〕 — R-qg1 구현): `{gpu_seconds(31B 엔진 GPU 초 — 〔D2-1127 ②〕 **qgen·qanswer 공통 — 각 엔진의 기동부터 해제(close)까지의 초를 더한 합**(〔194941Z ②〕 명령 종료까지가 아님 — 일을 마친 엔진을 먼저 닫으면 그 엔진은 닫힌 때까지만 셈, 그래서 단가·상한이 실행 꼴(엔진 수·덩이 배치)에 따라 부풀지 않음 · 보통 「장 수 × 벽시계」보다 작음)), gen_calls(31B 호출 수 — 계획·질문 생성·재풀이 꼬리표 모두), gen_tokens{in, out}}` · `qgen.json` 칸 `cost` 에는 **호출 수·토큰만**(내용 — 같은 입력이면 같은 값) 적고 GPU 초는 measure 에만(그 칸은 `gpu_seconds_at` 으로 measure 를 가리킴 — 〔194902Z〕 아래 §35.21 경계). **실패한 run 도 기록**: 후보 0 으로 사후 검사 `qg.no_candidates` 가 실패해도(산출은 승인 대상이 아님) 쓴 호출 수는 `qgen.json` `cost` 에, GPU 초는 그 실행의 measure 에 남음 — 비용 상한 셈(35.17 ⑤)이 그 값을 읽음.
- **`respgen.qgen.shuffle`**: `{by_letter{A,B,C,D}, longest_is_answer_share, option_len_cv{p50, p90}}` — 4지 후보.
- **`respgen.qgen.self_solve`**: `{k, agree_share, quote_ok_share, by_form}`(꼬리표 분포).
- **`respgen.qverify.counts`**: `{in, dispositions{pass, pass_split, dropped, verify_missing}, dropped{<사유>: n}, by_form{<꼴>: {in, pass, pass_split, dropped}}, by_key_kind{code, model}, by_source}`.
- **`respgen.qverify.yield`**(교훈 §0.1 ② · §4.6 — 처리량 어림에 넣을 실측 채택률): `{per_chunk{accepted{p10, p50, p90}, zero_share(채택 0 청크 몫)}, accept_share(채택 ÷ 후보), per_slot(채택 자리 ÷ 자리)}`.
- **`respgen.qverify.chunk_forms`**(리뷰 084019Z 지적 3 — **중복 제거 뒤** 청크별): `{distinct_forms{p10, p50, p90}, share_ge4(서로 다른 꼴 ≥ 4 인 청크 몫), share_ge4_eligible(사실 ≥ 2 인 청크 가운데 몫 — Q2-275 의 판정 칸), below4_reasons{facts_lt2, forms_unavailable(원천 허용 꼴 부족), dropped_in_verify, dedup}, form_mix{<꼴>: 몫}}`.
- **`respgen.qverify.coverage`**: `{facts_planned, facts_touched(채택 문항이 닿은 사실), touched_share, forms_per_fact{1, 2}}`. 〔판 2 칸 → 35.28 ④〕
- **`respgen.qverify.judge`**(판정자 흔들림 — 교훈 교훈 8): `{blind_agree_between_seeds(두 씨앗 답 일치 몫), split_share, uniqueness_fail_share, axis{scope_narrow_yes, modality_changed, not_general}, contradictory_label_share}`.
- **`respgen.qverify.cross_mode`**(〔090156Z ③ · 091111Z ②〕 — RL 용도에서 값, 다른 용도 null): 35.13 ①′ 의 칸 그대로 + `cpt_overlap`(보고만).
- **`respgen.qgen.report_only`** · **`respgen.qverify.report_only`**(〔090156Z ⑤〕): `{<보고만 검사 이름>: {checked, hits, hit_ids_sha256}}` — 감사가 정밀도(적중 문항 중 결함 몫)를 재는 재료. 거름 권한이 있는 검사는 지금 탈락 사유 칸에.
- **`respgen.qverify.missing`**: `{calls, length, empty, form, connect, retried, final_missing, share}`.
- **`respgen.qverify.balance`**(채택 4지): `{by_letter, longest_is_answer_share, option_len_cv}` — 〔122521Z ①〕 **기록 칸 더함**: `{by_letter_candidates(검증 **전** 위치별 4지 후보 수 — qgen 이 위치 차이 ≤ 1 로 맞춘 값), by_letter(채택 수), unique_longest(정답이든 아니든 유일 최장 보기가 있는 채택 문항 수), unique_longest_is_answer(그중 정답 수), alarm{position, longest}}` — 채택 뒤 쏠림은 검증 전 후보 분포와 견줘야 해석됨(첫 파일럿 보고에 이 넷을 적음). **`qv-bal-2` 는 쏠림 경보(보고·경보)이지 투입 기준이 아님** — 작은 표본에서는 채택 5 개가 A4·B1·C0·D0 이어도 통과할 만큼 너그러워 기준 구실을 못 하고, 아래 유의수준 1%(0.01 ÷ 4)는 **경보 문턱일 뿐 묶음 투입 기준의 근거로 쓰지 않음**. 묶음 투입 기준(경보만 · 이항 1% · 다른 값)은 **사람 값 — Q2-274** 의 물음. 경보는 measure 칸 `alarm` 과 사람 보고에 적고 산출은 그대로 냄(구현 반영은 R-qg2 보강 회차 — 지금 구현의 사후 검사 실패를 경보로 바꿈). 경보 규칙(**`qv-bal-2`** — 〔R-qg2 보고 ① — 「각 25 ± 5%」·「우연 + 0.10」은 작은 표본에서 성립 불가(합성 채택 5 개 실패) → (b) 이항 정확 허용 폭 · 122521Z ① 로 경보로 한정〕: n = 채택 4지 문항 수, X ~ 이항(n, 1/4), α = 0.01 ÷ 4(글자 넷 본페로니). **위치**: 글자마다 개수 c 가 [lo, hi] 안 — lo = P(X < lo) ≤ α/2 인 가장 큰 값 · hi = P(X > hi) ≤ α/2 인 가장 작은 값(㉠ n 5 → [0, 4] · 20 → [0, 11] · 100 → [13, 39] · 400 → [75, 127]). **최장**(〔122804Z ①〕): m = `unique_longest`(유일한 최장 보기가 있는 채택 문항 수) · c = `unique_longest_is_answer`(그중 정답이 최장인 수). m > 0 이면 X ~ 이항(m, 1/4) 에서 **P(X ≥ c) ≤ α 일 때 경보**(c 가 우연보다 지나치게 큼) · m = 0 이면 「판정 대상 없음」으로 기록. 전체 채택 수 n 은 보고 칸으로만(동률 문항을 분모에 넣지 않음). 위치 경보도 n = 0 이면 판정 대상 없음. 변동계수 거름은 이미 개별) · CPT 는 보고만.
- **`respgen.qverify.leak`**: `{list_content_id, checked, hits{exact, band, by_part}, unscannable}`(mix `mix.near_block` 과 같은 칸 이름 — 몫별 건수만).
- **`respgen.qverify.cost`** · **`respgen.qanswer.cost`**(〔091750Z ⑤〕 — 같은 꼴): `{own{gpu_seconds, gen_calls, gen_tokens, verify_calls, verify_tokens{in, out, reasoning}}(**그 단계에서 실제로 더해진 것만** — qverify 는 검증 호출만, qanswer 는 응답 작성 31B 와 주장 대조 호출만), cumulative{gpu_seconds, gen_calls, verify_calls}(= 앞 단계들의 `own` 합 + 자기 `own` — 호출·토큰은 부모 산출 머리의 `own` 을 읽어 더하고 남의 `cumulative` 를 다시 더하지 않음 · GPU 초는 아래 「누적 GPU 초」 규칙), accepted{records, student_tokens}, per_accepted_record{…}(보고), per_accepted_token{gpu_seconds, gen_calls, verify_calls} | null, rate_pending}` — 〔113237Z〕 실행 열쇠가 단계마다 달라 실행별 중복 제거로는 이중 합산을 못 막으므로 **단계별 `own` 만 더하는 식**으로 정의. 마지막 명령(CPT·RL = qverify · SFT = qanswer)이 내는 `cumulative`·`per_accepted_token` 은 **그 계보의 측정값(보고용)** 이다 — 비용 상한 셈의 **예산 단가 정본은 장부**: 예산 단가 = 장부 총비용 ÷ 최종 채택 학생 토큰(GPU 초 · 31B 호출 · 검증 호출 각각 — 35.17 ⑤ · 〔113539Z ①〕). `respgen.qgen.cost` 는 qgen 의 `own` 과 같음. **누적 GPU 초**(〔195032Z〕 — GPU 초는 산출 머리가 아니라 measure 에만 있고, 같은 내용(content_id)을 낸 두 실행의 GPU 초가 다를 수 있음): 각 부모 산출을 **만든 실행**(manifest 의 실행 기록 — run id · attempt)의 measure `own.gpu_seconds` 를 단계별 실행 목록에 적어 더함(호출·토큰은 산출 머리의 `own`). 재실행으로 같은 content_id 가 다시 나오면 그 실행의 GPU 초도 목록에 **한 줄 더** 적고, 단가 분자에는 **실제로 쓴 모든 실행**을 합산 — **복원 자리**(〔195201Z〕 저장소는 같은 content_id 의 최초 manifest 만 보존하고 measure 는 content_id 밖이라, 산출 폴더의 `measures.json` 은 **최초 생성 시도**의 값뿐): ⓐ 계보 누적(`cumulative` — 보고용)은 부모 산출의 **최초 생성 시도** measure 로 셈 ⓑ 재실행·실패 실행의 GPU 초는 `output/_runs/<단계>/<run>/attempt_N/` 의 실행 기록에서 조율자가 읽어 단계별 실행 목록에 적음(**장부 합이 예산 정본** · 계보 값은 보고용) ⓒ ㉠ 지금 실행 기록 폴더(`events.jsonl`·`stdout.log`·`plan.json`·`params.json`·`handle.json`·`rc`)에는 비용 값이 남지 않음(respgen 실행 기록 확인) → **구현 후속**: qgen·qverify·qanswer 가 끝날 때(실패 포함) 그 시도의 `cost`(호출·토큰·`gpu_seconds`)를 실행 기록에 한 줄 남김(예: `stdout.log` 끝 줄 JSON · tool-builder) — 그 전에는 재실행·실패 실행의 GPU 초를 복원할 수 없으므로 기존 규칙대로 **단가 산정 보류**(§35.17 ⑤ · §35.21 같은 규칙).
- **`respgen.qanswer.counts`** · **`respgen.qanswer.routes`**(`teacher_correct` · `rewritten_with_answer` 따로 — 섞지 않음) · **`respgen.qanswer.rationale`**(`rsn-1` — 분모 = 답 줄 기록, `{answer_line{n, tokens{p50, p90}, share_ge{"1","32","64","128"}, by_route}}`) · **`respgen.qanswer.claims`**(`{responses, sentences, supported, no_claim, contradicted, not_in_source, dropped}`) · `respgen.qanswer.cost`.
- 공통: `respgen.wall_seconds` · `respgen.extrapolated_full`(표본 실행) — 지금 이름.

### 35.16 검수 설계 `qa-audit-1` — 표본·분모 분리·판정식(D2-0804 · 리뷰 084019Z 지적 2 · 교훈 §1.6·§4.5·§5.5)

> 〔QV-filter → 35.36 ⑥ ③〕 D 층 심은 결함은 `QV_PLANT_V1`(qverify 가 만든 같은 사본)을 쓰고, 검출 수/투입 수를 감사자마다 · qverify · 판정자 · 코드 행으로 나란히 보고 — 자연 채택분 잔존 오류(A)·자연 문항 정렬과는 별도 행·별도 분모.

1. **누가**: data-engineer + opus — 두 감사자가 **독립으로** 전수(표본 전부) 판정 → 엇갈린 문항만 조정(제3 판정 = 조율자가 정한 같은 두 감사자의 합의 회차, 남는 엇갈림은 「미결」로 따로 셈 — 오류로도 정상으로도 넣지 않고 판정식에서 보수 쪽(오류)으로 한 번 더 계산해 함께 보고). 감사자는 정답·근거 원문·꼬리표를 보되 **처분(채택/탈락)과 층 이름은 가린다**(맹검).
2. **결함 코드**(교훈 §1.6 — 계약 상수 `QA_DEFECTS_V1`): 정답(틀림·복수·없음) · 근거(원문에 없음·지지 안 함·잘림) · 범위(원문보다 넓음·양태 바뀜·재량↔의무) · 발문(모호·답 불가·정답 노출) · 보기(의미 겹침·길이 단서·정답 일부만) · 풀이(SFT — 근거 밖 주장·틀린 주장). **「정답 오류」 = 정답 셋 + 근거 「지지 안 함」 + 범위 셋**(학습에 틀린 지식을 넣는 결함) — 나머지는 품질 결함으로 따로 셈.
3. **표본 층과 분모를 나눈다**(리뷰 084019Z 지적 2 — 한 분모로 섞으면 학습 투입분 오류율을 알 수 없음):

| 층 | 뽑는 법 | 재는 것(분모) | 판정에 쓰나 |
|---|---|---|---|
| **A 자연 채택분** | **확정 채택 묶음**(판정 대상 산출 — 그 용도 `qverify`(SFT 는 `qanswer`) 승인 후보 산출 하나의 채택 문항 id 전체 = 모집단 N)에서 **문항 id 단위 같은 확률 비복원 추출**(`sha256("audit:<seed>:<id>")` 순 앞 n — 청크·원천 상한 없음) | **잔존 오류율** = 오류 건수 k ÷ 표본 n · 상한 = 초기하 단측 95%(N, n, k) — C·D 는 넣지 않음 · Q2-269 허용률은 **이 값에만** 적용 | **승인 감사에서만 예**(판정식 Q2-274) · 품질 파일럿은 진단(4′) |
| B 꼬리표 채택분 덧표집(`blind_split` — A 에 뽑힌 것 밖에서 더 뽑음) | `sha256("audit-b:<seed>:<id>")` 순 앞 n_B(대상이 n_B 이하면 전수) | 꼬리표 층 오류율(결함 진단 — 따로 보고) | **아니오** — 진단만(A 와 섞으면 같은 확률 추출이 깨짐) |
| C 자연 탈락분 | **사유별 비례 배분** — C = 처분 장부의 탈락 id 를 사유별로 나눠 n_C 를 사유별 탈락 수에 비례 배분(각 사유 몫 = ⌊n_C × 그 사유 탈락 수 ÷ 전체 탈락 수⌋, 남는 끝수는 탈락 수가 큰 사유부터 1 씩 · 탈락 수가 같으면 사유 이름 순) · 사유마다 sha256("audit-c:<seed>:<id>") 순 앞 몫(〔132137Z ① · 132619Z ①〕 옛 「검증 탈락 우선」·「사유 수 > n_C 예외」는 지움) · 〔132817Z〕 ① 실제 n_C = min(설정 n_C(기본 50 — 상한), 전체 탈락 수) ② 탈락 0 이면 층 C 를 비우고 보고에 「산출 불가」 ③ 보고에 사유별 **`{population, n, wrong_drop, out_of_scope}`** 넷을 남기고(〔D2-1077 계약 질문 ① 답〕 `out_of_scope` = n 이 0 인 사유의 표시 — n = 0 과 같은 뜻이지만 소비자가 분모 제외를 명시적으로 읽도록 둠 · 타입 사전 반영은 구현자 몫)(〔132944Z〕 — `population`·`n` 은 qverify·qanswer 보고에 적고, `wrong_drop`(감사에서 「버리지 말아야 했다」로 판정된 수)은 감사 판정 결과이므로 **감사 결과 머리**에 적으며 보고 칸에는 자리만 null) 표본 0 인 사유는 「추정 범위 밖」으로 표시 — 잘못 버린 비율 = Σ_s (wrong_drop_s ÷ n_s × population_s) ÷ Σ_s population_s(**표본이 있는 사유 s 만** · 그 범위)로 보고하고 전체 탈락의 오탈락률로 해석하지 않음 | **잘못 버린 비율**(헛경보 — 탈락 중 결함 없음 몫 · 표본이 있는 사유 범위만, 사유별 모집단 수로 가중) | 아니오(수율·방식 비교 재료) |
| D 심은 결함 | 결함 종류 넷(범위 확대 · 양태 바꿈 · 값 바꿈 · 근거 밖 정답) × 각 ≥ 5 — 채택분 사본을 코드로 바꿔 만듦(어느 것이 심은 것인지 감사자는 모름) | **탐지율**(감사자 · gpt-oss 각각 — 같은 사본을 `qverify` 에도 통과시킴, 교훈 §5.3 ⑦) | 감사 **유효성** 조건만(Q2-274 — 감사자 탐지율이 하한 밑이면 감사 무효·재감사) |

   - 심은 결함은 분모 어디에도 넣지 않는다(A·B·C 와 섞지 않음). 심은 사본은 학습 산출에 들지 않는다(감사 작업 폴더 `work/` 에만 — 산출 아님).
4. **크기·추출 순서**(설계 범위 — 승인 n 은 Q2-274 · 〔131908Z ②〕 추출은 **A → B → C** 순: A = 전체 채택 id 에서 같은 확률 비복원 n_A(접두 `audit`) · B = A 를 뺀 `blind_split` 채택 id 에서 n_B(접두 `audit-b`) · C = 처분 장부의 사유별 탈락 id 에서 n_C(사유별 비례 · 접두 `audit-c` · 끝수는 탈락 수가 큰 사유부터, 같으면 사유 이름 순) — 식은 35.14 「감사 층 재구성 검사」 · **승인 오류율의 분모는 A 만**): 승인 감사 A = n(Q2-274 추천 150 — 채택 문항 N 이 n 보다 작으면 전수 n = N, 그때 상한은 0 이 아닌 오류 수만큼 정확함) · B 전수 ≤ 50 · C 50 · D 20. 품질 파일럿(개발 약 48 청크)은 용도별 채택이 150 에 못 미칠 수 있어 **승인 감사가 아님**(4′ ①) — 그 회차의 A 는 채택 전수(또는 무작위 150). 두 감사자 시간은 data-engineer 가 표본 30 으로 실측해 보고.
4′. **진단과 승인을 가르고, 승인 셈은 하나**(〔재검토 090156Z ⑥ · 091111Z ① · 091750Z ① — 리뷰어 대안 채택: 확정 채택 묶음에서 문항 id 같은 확률 비복원 추출 + 초기하 상한 · 계약 상수 `QA_AUDIT_EST_V3`〕):
   - ① **품질 파일럿 = 「품질 진단」**(승인 아님): 개발 청크 약 48 이라 용도별 채택이 150 에 못 닿을 수 있다. 결과는 k ÷ n · 초기하 상한 · 층별 결함 분포를 **참고로** 보고하고, 판정은 「학습 효과 파일럿으로 갈지」의 사람 판단 재료일 뿐이다(통과·탈락 문턱을 걸지 않음).
   - ② **승인 감사 = 묶음마다 「투입 승인」**(〔092739Z ① — 초기하 상한은 표본을 뽑은 **확정 묶음 하나**에만 효력〕): 감사는 생성이 끝난 **그 산출 하나**(content_id)를 모집단으로 하고, 그 산출을 학습에 넣어도 되는지(**투입 승인**)만 판정한다 — 다른 묶음(뒤에 생성할 확대분)의 오류율을 대신하지 않음. **모집단** = 그 산출의 문항 id 전체(N) · **추출** = 문항 id 단위 같은 확률 비복원(`sha256("audit:<seed>:<id>")` 순 앞 n, seed 는 감사 전 장부에 적음) · **셈** = 오류 건수 k · 점추정 k ÷ n · **초기하 단측 95% 상한**(N 안의 결함 문항 수 상한 ÷ N). 청크별 채택량이 달라도 문항 하나하나의 뽑힐 확률이 같아 그대로 성립(청크 상한·원천 비례 배분은 두지 않음 — 091750Z ①). 청크 묶음 분석은 진단 보고만.
   - **감사 묶음 = 투입 묶음 이음**(〔092739Z 「다음 리뷰 때 볼 것」〕): 감사 결과 파일(`work/data-engineer/qgen-audit-<run>/`)의 머리에 **모집단 산출 content_id** 를 적고, 그 산출의 승인 사건(`pmodel` 승인 — 혼합이 `@approved` 로 읽는 것) 메모에 같은 content_id 와 감사 파일 경로를 적음. 혼합 입력의 content_id 가 감사 머리의 content_id 와 다르면 투입 승인이 없는 것(data-engineer 가 혼합 전 대조 · 어긋나면 혼합하지 않음).
   - **생성 허가와 투입 승인은 다른 판정**: 품질 진단(①)·투입 승인을 받은 파일럿 묶음의 감사·학습 효과(35.17 ⑤ ㉯)는 **다음 묶음의 생성 허가**의 재료(사람 결정 — Q2-273) · 각 확대 묶음은 생성 뒤 위 ② 로 **자기 투입 승인**을 따로 받음.
   - ㉠ 계산(n 150): N 2,000 이면 오류 0·1·2·3 건 → 상한 1.9·3.0·4.0·4.95% · N 10,000 이면 1.96·3.1·4.11·5.06% · N 500 이면 1.6·2.6·3.6·4.4%(N 이 클수록 이항 정확 상한 1.98·3.12·4.14·5.09% 에 다가감). 이항 근사의 최소 표본(상한 ≤ 2% = 오류 0 건 149 · 1 건 236 · 2 건 313 · 3 건 386 · 상한 ≤ 5% = 0 건 59 · 1 건 93 · 2 건 124 · 3 건 153)은 큰 N 의 길잡이로만.
   - **미결**(두 감사자 조정 뒤에도 엇갈림): 판정 셈은 **미결 = 오류**(보수) · 미결 = 정상으로 센 값도 함께 보고.
   - **감사자 탐지율**: 심은 결함(D)을 **감사자마다 따로** 셈 · 둘 중 하나라도 하한(Q2-274) 밑이면 그 감사 무효 · gpt-oss 탐지율은 같은 D 사본으로 따로 보고(판정 아님).
   - 승인 기준이 점추정인지 상한인지는 **Q2-274**(사람 값). 추가 감사·생성 비용은 판정식이 정해진 뒤 파일럿 단가로 셈(35.21).
5. **판정자 흔들림 대비 주장 규칙**(교훈 교훈 8 · §4.7 — 사전등록): 회차·방식 사이 「개선」 주장은 ① **같은 청크 묶음 · 같은 후보 또는 같은 표본의 짝 비교** ② 비교 문항 ≥ 150 ③ 차이가 **잡음 폭 밖**(같은 구성 두 번 판정의 차이 — 판정 재실행 흔들림을 파일럿 1회차에 한 번 잼: 같은 후보 산출에 `qverify` 를 씨앗만 바꿔 두 번 → 처분이 갈린 몫 = 잡음 폭; police_bench 값은 재판정 점수 ±0.08 · 회차 유효 SD 5~8/150 ㉡ 교훈 §3.4) — 셋을 다 갖출 때만. 못 갖추면 「차이 미확정」으로 보고.
7. **SFT 최종 응답의 풀이 결함**(〔재검토 090156Z 「빠진 것」〕 — 정답키 오류와 **다른 분자**): `qanswer` 채택 응답(A 층의 SFT 몫과 같은 표본)에서 풀이 글의 결함 — 틀린 주장(원문과 모순) · 근거 없는 주장(원문에 없음) · 정답과 어긋난 풀이 결론 — 이 하나라도 남은 응답의 몫을 **경로별**(`teacher_correct` · `rewritten_with_answer` — 섞지 않음, §34.5 규칙)로 셈(A 층의 SFT 몫에서 k ÷ n 과 초기하 상한 — 4′ ② 와 같은 셈). 정답키 오류율(Q2-269 의 대상)과 나란히 보고하되 **판정 문턱은 두지 않음**(사람 판단 재료 — 값이 필요해지면 새 열린 결정). `qa-claim-1`(gpt-oss 주장 대조)이 놓친 몫 = 이 감사 결함 ÷ 감사 표본 — 주장 대조의 재현율 재료.
6. **남기는 곳**: 감사 결과 = `work/data-engineer/qgen-audit-<run>/`(표 — 문항 id·층·결함 코드·두 감사자 판정·조정; **봉인·개발 기출 글 없음**) + 장부 한 줄(층별 수·잔존 오류율·탐지율·헛경보율). 산출 measure 에는 넣지 않음(산출 뒤 사람 작업 — 산출 불변).

### 35.17 파일럿 · 확대 순서 — 확대 조건 분리(리뷰 084019Z 지적 1 · D2-1007 「설계 착수」 범위)

1. **품질 파일럿 — 두 표본 절차**(〔161126Z ③〕 이 계약 범위 — 사람 결정 없이 돎, 구현·승인 뒤 · 옛 「한 표본을 개발/보류로 나눔」 절차는 지움 — qgen 은 표본의 개발/보류 구분을 읽지 않음): ⓐ **개발 표본** = chunk `sample` 단계 `chunk_qgen_pilot` — 층 여섯(법령·행정규칙·판례·매뉴얼·교재·KCI ㉠ `synth.generation.pilot.strata`) × 8 = **48 청크**(설정 `qa.gen.pilot`) · 용도 셋을 각각 `qgen` → `qverify`(→ SFT `qanswer`) — 모두 `--limit` 없는 표본 전체(`--limit` 실행은 기동 점검만 — 승인하지 않음) · 산출 `gen.use = pilot_only`(혼합 금지) ⓑ 개발 결과로 지침(프롬프트·규칙)을 고침 ⓒ **보류 표본** = 새 단계 `chunk_qgen_confirm` — 층 여섯 × 4 ≈ **24 청크**(설정 `qa.gen.confirm` — 개발 결과를 보기 전에 고정) · **같은 원천 판**(개발 표본과 같은 청크 산출 `@v3`) · **개발 표본 청크 id 제외** · 다른 시드 · 실행 전 두 묶음 청크 id **겹침 0** 검사(data-engineer) · 고친 지침으로 **한 번만**(교훈 교훈 10). 제외 입력은 **구현 과제**(〔R-qg-crit-wire〕 구현됨 D2-1195 · 레시피 실단계 — 35.30 ②): chunk `sample` 에 소비 역할 **`exclude_chunks`**(source_chunks — 그 산출의 청크 id 를 뽑기 전에 뺌) 추가(tool-builder) — 그 전까지 `chunk_qgen_confirm` 은 레시피 주석 초안.
2. 감사(35.16) → 사람 보고(용도별: 채택률 · 청크별 채택 0 몫 · 네 꼴 이상 청크 몫 · 잔존 오류율(A 층 k ÷ n 과 초기하 상한 — **품질 진단**, 승인 아님 35.16 4′ ①) · 꼬리표 층 오류율(B — 진단) · 탐지율 · 헛경보율 · 판정자 흔들림 · 채택 문항당 비용 · 원천별 표).
3. **검증 방식 대조**(리뷰 084019Z 「대안 하나」 · Q2-267 확정의 재료 · 〔2026-12-05〕 **SFT 파일럿 전용** — CPT·RL 검증은 `method = blind2` 만, 방식 대조 칸 없음(설정 `qa.gen.verify.method_compare` = null · CPT 후보는 재풀이 k = 1)): SFT 개발 후보 산출 하나에 `qverify` 를 두 방식으로 — ⓐ 제안(`method = blind2` — 35.11) ⓑ 종전 추천(`method = teacher_vote` — 31B `self_solve` k = 4 다수결 = 정답 **그리고** 인용 일치 ≥ 1, Q2-254 (가) 그대로 · gpt-oss 호출 없음). 같은 후보라 31B 재생성 없음. 감사 표본 = 두 방식 처분의 네 칸(둘 다 채택 · ⓐ만 · ⓑ만 · 둘 다 탈락) 가운데 **갈린 두 칸 전수**(각 ≤ 100 무작위) + 같은 칸 각 50. **칸마다 기록**(〔092739Z 「빠진 것」〕): 네 칸 c 각각의 모집단 수 N_c · 감사 수 n_c · 오류 수 k_c(그리고 탈락 칸은 「결함 없음」 수 g_c). **방식별 잔존 오류율** = Σ_{c ∈ 그 방식이 채택한 칸} N_c × (k_c ÷ n_c) ÷ Σ N_c · **방식별 잘못 버린 비율** = Σ_{c ∈ 그 방식이 버린 칸} N_c × (g_c ÷ n_c) ÷ Σ N_c — 칸을 다른 비율로 뽑았으므로 원래 칸 크기로 가중(n_c = 0 인 칸은 그 비율을 「미측정」으로 적고 합에서 뺀 값과 함께 보고). 이 비율은 **Q2-274 의 투입 승인 표본(같은 확률 추출)과 별도로** 보고(섞지 않음). 사람이 Q2-267 을 닫는 재료.
   - 〔규칙 이름 등재 — 감사 QF14 · D2-1290〕 `qv-vote-1` = 이 ③ 의 판 1 `teacher_vote` 다수결 처분(생산자 상수 `qvrun.VOTE_RULE`) · `qv-vote-tag-1` = 판 3 반복 판정의 일치 수 꼬리표(§35.36 ④ — 거름에 쓰지 않음 · 계약 ④ 의 옛 이름 `qv-vote-1` 이 위와 겹쳐 바꿈 — §45.3 ④) · `qv-cf-1` = 판 3 축별 반사실 처분(§35.36 ② · §45.2 ②). 세 이름은 서로 다른 규칙 — 산출·보고 칸에서 섞지 않음.
4. **회차 규칙**: 파일럿 회차마다 가장 가까운 지난 회차와 **바꾼 것 하나**를 장부 행에 적고 돎 · 이름·판·문구만 바꾼 회차를 개선으로 부르지 않음(police_bench AGENTS.md 2026-11-14 사용자 지시 ㉡) · 통과선은 값 보기 전(Q2-269·274·275 가 닫힌 값). 〔판 2 확인 회차의 예외 → 35.30 ⑥〕
5. **확대·대체는 사람 결정 뒤**(열린 결정 **Q2-273** — Q2-255 규모와 연결): 품질 파일럿은 **진단**이라 「통과」가 없다(35.16 4′ ①) — 그 결과를 보고 **사람이** 학습 효과 파일럿의 생성을 허가한다(Q2-273 물음 1 · 〔092739Z ①〕). 〔재검토 090156Z ①〕 판정에 쓰는 조건 셋을 **이름을 갈라** 둔다 — 한 보고에 셋을 모두 따로 적고, 반올림 전 값으로 셈:

| 이름 | 무엇에 붙나 | 식 | 정본 |
|---|---|---|---|
| ㉮ **교사 응답 확대 조건**(기존) | **대상 실행** = 기존 교사 응답 파일럿(S1-1·S1-2 — `it_rej31b`·`it_full31b`·`it_think31b` 등)의 개발 299 생성 채점 | 그 파일럿 점수 > **공식 지시 모델(gemma-4-12b-it) 개발 299 점수**(61.9 ㉡ — 판정은 두 승인 평가 산출 measure 의 **반올림 전 값**끼리) | 재설계 §10.1 S1-6 — 이 계약이 바꾸지 않음 · 「교사 문제 생성 대량(S1-6)」의 기존 문턱 |
| ㉯ **qgen 학습 효과 판정**(새 — 품질 감사 뒤 허용하는 학습 파일럿의 확대 판정) | **대상 실행** = qgen 갈래 학습 결과(새 갈래) 대 **같은 출발·같은 학습 체제·같은 토큰 예산**의 대조군(문답 구성만 다름) — 개발 299 생성 채점 + 감시 넷 | ⓐ 개발 299 **같은 문항 짝 비교**(새 갈래 − 대조군)가 잡음 폭을 넘음 ⓑ 감시 넷 평균 하락(대조군 − 새 갈래) ≤ 허용 폭 ⓒ **새 갈래 자신의** 개발 299 반올림 전 점수 > 공식 지시 모델의 반올림 전 점수(61.9 ㉡ — ㉮ 와 같은 기준점, 대상만 새 갈래) — 공식 아래 점수(예: 59.5 ㉡)에서 「대조보다 나쁘지 않음」만으로 확대되지 않게 | 잡음 폭·허용 폭의 값과 선택지는 **Q2-273 한 곳**(사람 값) |
| ㉰ **과제 목표**(달성 보고 — 판정 아님) | 최종 후보(어느 갈래든) | 개발 299 ≥ 공식 × 1.10 ≈ 68.1 **그리고** 감시 평균 ≥ 72.5 × 0.90 ≈ 65.3 ㉡(반올림 전 값으로 계산) | 재설계 §10.1 S1-6 — ㉯ 보고에 함께 적음 |

   - ㉯ 의 잡음 폭·허용 폭은 이 계약에 선택지를 두지 않는다(〔091111Z ④〕 — 열린 결정 Q2-273 이 정본, 결과를 보기 전 확정).
   - **학습 파일럿에 허용할 생성량**(Q2-273·Q2-255): 대조군이 그 자리에 쓰는 문답 토큰과 **같은 양까지만**(CPT = 지금 담금질 문답 토큰 — 승인 혼합 `blend-pilot-relevance-gemma-4-12b-base` 의 measure `mix.qa_anneal` 을 직접 확인 · SFT = 아래 교체 몫).
   - **생성 허용 범위 — 한 곳**(〔091750Z ④ · 092739Z ①〕 — 두 단계: **생성 허가**(사람 · Q2-273) → 생성 → **투입 승인**(그 묶음의 감사 — 35.16 4′ ②)): ⓐ **학습 효과 파일럿용 생성** = 품질 진단을 본 사람의 허가(Q2-273 물음 1 의 범위 · 아래 비용 상한 안) ⓑ **본 확대(원천별 대량 생성)의 생성 허가** = ㉮ **그리고** ㉯ 를 모두 충족한 뒤 사람 결정(Q2-273) ⓒ **확대 묶음의 학습 투입** = 묶음마다 생성 뒤 자기 content_id 를 모집단으로 한 감사 통과(Q2-274 기준). 기존 31B 교사 갈래는 개발 299 에서 59.5 ㉡ 로 공식 61.9 ㉡ 아래라 지금은 ㉮ 가 미충족 — 그래서 지금 허용될 수 있는 것은 ⓐ 뿐이다.
   - **생성 비용 상한**(〔091111Z 「빠진 것」 · 091750Z ⑤ — 단위 고침〕): ① 품질 파일럿에서 용도별 **채택 학생 토큰당 단가**를 잼 — 분모 = 그 용도의 **최종 채택 기록의 학생 학습 토큰 합**(CPT·RL = `qverify` 산출 · SFT = `qanswer` 산출, 학생 틀·토크나이저 렌더), 분자 = 그 기록을 얻기까지 쓴 **총** 31B GPU 초(`qgen` + SFT 는 `qanswer`) · gpt-oss 호출 수(`qverify` + SFT 는 `qanswer` 주장 대조) · 31B 호출 수 — **각각 따로** 나눔. **예산 단가 = 장부 총비용(아래 「단계별 실행 목록」 합) ÷ 최종 채택 학생 토큰**(〔113539Z ①〕 — 명령의 `per_accepted_token` 은 계보 측정값으로 보고만, 35.15). **분자 읽는 곳**(〔113042Z ②〕): 총비용 = **단계별 `own` 의 합** — qgen(그 용도의 모든 실행 — 성공·실패, 사후 검사 실패 run 포함 — `qgen.json` 칸 `cost` 의 호출·토큰 + measure `respgen.qgen.cost` 의 GPU 초) + qverify `own`(검증 호출) + SFT 는 qanswer `own`(응답 작성 31B GPU 초·호출 + 주장 대조 호출). 마지막 명령의 `cumulative` 는 **마지막 산출의 계보에 속한 실행들의 `own` 합**과 같아야 함(〔113703Z ①〕 — 계보 밖 실패·재실행 비용은 이 등식에 들지 않고 아래 장부 합에만 듦 · 〔113237Z〕 — 각 단계는 자기에서 더해진 것만 적으므로 이중 합산 없음; 같은 실행의 재시도·이어 받기는 한 실행의 `own` 하나로 셈). **파일럿 비용 합계 = 장부 「단계별 실행 목록」의 합**(〔113408Z · 113539Z ②〕 — 승인 산출의 계보만으로는 실패하거나 승인되지 않은 실행의 비용을 복원할 수 없음): 조율자가 같은 파일럿 갈래(레시피 run id 접두가 같은 실행)의 **qgen·qverify·qanswer 모든 실행**을 장부 행에 표로 남김 — 칸 = 단계 · run id · attempt · 산출 content_id(실패면 `_runs` 아래 실행 기록 경로) · 그 실행의 최종 `own`(GPU 초(각 엔진 기동 → 해제 초의 합 — §35.15) · 31B 호출 · 검증 호출 — 성공 실행은 산출 머리·measure, 사후 검사 실패 실행은 그 실행의 `qgen.json`·보고 `cost`(호출·토큰)와 measure(GPU 초), 실행 중 실패는 실행 기록의 마지막 `cost` — 단 〔113703Z ②〕 중단 시점까지의 GPU 초 · 31B 호출 · 검증 호출이 모두 들었음을 확인할 수 있을 때만(예: 호출 장부 줄 수 = `cost` 의 호출 수) 최종 `own` 으로 인정하고, 확인할 수 없으면 확인된 비용을 **하한**으로 장부에 적고 예산 단가·상한 산정을 보류). 표의 각 행을 **한 번씩** 합산(실행 사이 중복 없음 — 각 `own` 은 그 실행에서 더해진 것뿐) · **누적 GPU 초**(〔195032Z〕 — GPU 초는 산출 머리가 아니라 measure 에만 있고, 같은 내용(content_id)을 낸 두 실행의 GPU 초가 다를 수 있음): 각 부모 산출을 **만든 실행**(manifest 의 실행 기록 — run id · attempt)의 measure `own.gpu_seconds` 를 단계별 실행 목록에 적어 더함(호출·토큰은 산출 머리의 `own`). 재실행으로 같은 content_id 가 다시 나오면 그 실행의 GPU 초도 목록에 **한 줄 더** 적고, 단가 분자에는 **실제로 쓴 모든 실행**을 합산 — **복원 자리**(〔195201Z〕 저장소는 같은 content_id 의 최초 manifest 만 보존하고 measure 는 content_id 밖이라, 산출 폴더의 `measures.json` 은 **최초 생성 시도**의 값뿐): ⓐ 계보 누적(`cumulative` — 보고용)은 부모 산출의 **최초 생성 시도** measure 로 셈 ⓑ 재실행·실패 실행의 GPU 초는 `output/_runs/<단계>/<run>/attempt_N/` 의 실행 기록에서 조율자가 읽어 단계별 실행 목록에 적음(**장부 합이 예산 정본** · 계보 값은 보고용) ⓒ ㉠ 지금 실행 기록 폴더(`events.jsonl`·`stdout.log`·`plan.json`·`params.json`·`handle.json`·`rc`)에는 비용 값이 남지 않음(respgen 실행 기록 확인) → **구현 후속**: qgen·qverify·qanswer 가 끝날 때(실패 포함) 그 시도의 `cost`(호출·토큰·`gpu_seconds`)를 실행 기록에 한 줄 남김(예: `stdout.log` 끝 줄 JSON · tool-builder) — 그 전에는 재실행·실패 실행의 GPU 초를 복원할 수 없으므로 기존 규칙대로 **단가 산정 보류**(§35.15 와 같은 규칙). **비용 기록이 없는 실행이 하나라도 있으면 단가 산정 보류**. 명령은 계보 안 값만 내고(새 입력·새 명령 없음), 상한 재검산은 이 표와 기존 CLI 기록만으로 됨. 채택 토큰이 0 이면 단가를 셈하지 않고 **「단가 산정 보류」**(칸 값 null · `rate_pending: true`)로 기록 — 그때도 **총비용(GPU 초·호출 수)은 기록**하고, 학습 효과 파일럿 비용 상한은 정하지 않음(기존 규칙) ② 학습 효과 파일럿의 **필요 채택 학생 토큰 × 단가 × 여유 배수 = 총 GPU 초 상한 · 총 호출 수 상한**(셋 각각)을 실행 전에 장부에 적음 — 여유 배수와 상한 허용은 Q2-273(사람 값 — 추천 1.5) ③ 어느 상한에든 닿았는데 목표량에 못 미치면 **멈추고**, 그때까지 채택한 양에 맞춰 대조군의 교체 몫도 같은 크기로 줄여 비교(SFT — 교체 몫 규칙이 두 갈래 같은 n_s 를 쓰므로 그대로 성립 · CPT — 두 갈래의 담금질 문답 몫을 같은 낮은 값으로 맞춘 대조군 run 을 새로 둠) — 상한을 넘겨 더 생성할지는 사람 결정.
   - **CPT 학습 효과 파일럿**: 지금 시범(`blend_pilot_relevance` → `cpt_pilot_full_relevance_gemma` → 이식 → 299·감시 넷)과 **같은 초기 모델 · 같은 학습 토큰 수 · 같은 담금질 몫 · 같은 후속 SFT** 에서 **담금질 문답 구성만** 규칙 변환(trainset `*-cptqa`)+qagen → qgen 으로 바꾼 갈래 하나(리뷰 084019Z 지적 1). 대조군 = 지금 시범 그대로(규칙 변환 문답은 지우지 않음). qgen 문항은 **모델 생성 꼴**이라 담금질 문답의 「모델 생성 ≤ 30%」(`cpt.qa_type_caps.model_generated_max` — D2-0213 사람 값)와 충돌 → 열린 결정 **Q2-277**(그 갈래에 한한 예외).
   - **SFT 학습 효과 파일럿**(〔재검토 090156Z ② · 리뷰어 대안 채택〕 — **덧붙임이 아니라 교체**): 두 갈래에 **같은 크기의 교체 몫**을 둠 — 대조군 = **이미 학습한 기준 혼합 그대로**(`it_think31b` — 다시 학습하지 않음), 처리군 = 기준 혼합의 교체 자리만 같은 층의 qgen SFT 기록으로 바꾼 혼합. 교체 계획(짝 표)·학습 전 판정·학습 뒤 층별 실제 노출량·판정 저장점(두 갈래 같은 역할)은 mix §55.2(`swap-plan`·`swap-apply`·`swap-exposure` — 걸어 보기 55.2.1). 학습 전 판정이 `ok` 가 아니면 두 갈래 모두 GPU 를 쓰지 않음. 출발·학습 설정은 지금 교사 비교 사슬(it_think31b 등)과 같음. RL 은 GRPO 실행 순서(재설계 §10.6 — 마지막)에 따름. 규모는 Q2-255.

### 35.18 파라미터 · 설정(설정 잎 초안 — `recipes/police/config/qgen.yaml` 주석 블록, 실키는 R-qg 커밋과 함께 · cf1 선언 자리 = `qa.gen` 한 키)

| 파라미터(명령) | 설정 잎 | 값(초안) | 종류 |
|---|---|---|---|
| `mode`(qgen) | — (레시피에 리터럴 자리가 없어 용도별 잎 `qa.gen.<용도>.mode` 를 배선) | `cpt` · `sft` · `rl` | 갈래 정의 값 |
| `profile`(qgen·qverify·qanswer — 덩이째) | `qa.gen.cpt` · `qa.gen.sft` · `qa.gen.rl` | 아래 | 덩이 안에 사람 값·설계 값 섞임(표시) |
| ・ `max_facts_per_chunk` | `qa.gen.cpt.max_facts_per_chunk` | **6** | [사람 값 — Q2-271 추천] |
| ・ | `qa.gen.sft.max_facts_per_chunk` · `qa.gen.rl.max_facts_per_chunk` | 4 · 4 | [설계 범위] |
| ・ `forms_per_fact` | `qa.gen.cpt.forms_per_fact` | 2 | [설계 범위 — qagen `forms_per_span` 과 같은 뜻의 새 자리(qagen 동결)] |
| ・ `four_form_min_share` | `qa.gen.cpt.four_form_min_share` | 0.70(알림 — 막지 않음) | [사람 값 — **Q2-275** 추천] |
| ・ `answer_form` | `qa.gen.cpt.answer_form` | `span_sentence` | [사람 값 — Q2-272 추천 (가) · mix `cpt.qa_answer_render` 와 같은 값이어야 — 받는 mix 가 대조] |
| ・ `overgen` | `qa.gen.<용도>.overgen` | 2 · 3 · 3 | [설계 범위 — 교훈 §0.1 ② 「2~3배」] |
| ・ `forms` | `qa.gen.<용도>.forms`(원천 갈래 → 꼴 목록) | 35.7 허용 표 | [설계 범위 — CPT 는 D2-0213 원천별 표 옮김] |
| ・ `form_shares` | `qa.gen.sft.form_shares` | `{mcq4: 0.60, ox: 0.20, short: 0.20}`(mcq4 = `mcq4_v`+`mcq4_p`+`mcq4_a`) | [사람 값 — **Q2-276** 추천] |
| ・ `scenario_mcq_max_share` | `qa.gen.sft.scenario_mcq_max_share` | **0.15** | [사람 값 — Q2-270 추천] |
| ・ `blind_solves` · 처분 | `qa.gen.<용도>.blind_solves` · `qa.gen.verify.mismatch_rule` | 1(cpt — 어긋나면 2) · 2 · 2 · `two_mismatch_drop`(rl·모델 꼴은 `all_must_match` 고정) | [사람 값 — Q2-268 추천 (나)] |
| ・ `audit_max_error` | `qa.gen.<용도>.audit_max_error` | 0.02 · **0.05** · **0.02** | [사람 값 — CPT = qagen 기존 값 · SFT·RL = Q2-269 추천] — **읽는 도구 없음**(감사 판정 재료 — 35.16, 사람 보고에 인용) |
| `generator`(입력) | — 레시피 참조 `art://ckpt/model-ckpt.gemma-4-31b-it@gate_passed` · 등록부 이름 `qa.gen.generator` | `gemma-4-31b-it` | 갈래 정의 값(D2-1010) |
| `model`(qverify·qanswer — each_model) | `qa.gen.verifiers` · `qa.gen.reference_verifiers` | `[gpt-oss-120b]` · `[qwen3-5-122b-a10b]`(참고 행 — 보고만) | 갈래 정의 값(D2-1012) |
| `verify_effort` · `verify_max_tokens` · `verify_seeds` · `verify_temperature` | `qa.gen.verify.*` | `medium` · 8192 · `[11, 12]` · 1.0 | [설계 범위 — effort 는 synth 판정 실험(medium 에서 망친 글 잡기 75→100% ㉡ synth.yaml 등록부 주석) · 온도 = 모델 카드 권장 ㉡] |
| `missing_retry` · `verify_missing_max_share` · `abort_after_consecutive_failures` · `probe_calls` | `qa.gen.verify.*` | 1 · 0.05 · 20 · 8 | [설계 범위] |
| `self_solve_k` | `qa.gen.self_solve_k` · `qa.gen.pilot.self_solve_k` | 1 · 4 | [설계 범위 — 파일럿만 4(방식 대조 재료)] |
| `method`(qverify) | `qa.gen.verify.method` · `qa.gen.verify.method_compare` | `blind2` · `teacher_vote` | 갈래 정의 값 |
| `seed_k`(qgen sft) | `qa.gen.sft.seed_k` | 3 | [설계 범위 — 첫 회차는 입력 `seeds` 를 배선하지 않음] |
| `engine_max_model_len` · `batch` · `think_max_new` · `max_new` | **지금 잎을 그대로 읽음**: `sft.selfrw.teacher_max_model_len`(10,240) · `teacher_batch`(32) · `teacher_think_max_new`(4,096) · `max_new`(1,024) ㉠ | — | 기계 값(값 한 곳 — 31B 엔진은 같은 기계·같은 모델) |
| `num_engines` | `compute.gpus` | **명령별로 다름**(〔211205Z ①〕): **qgen·qanswer = 실행 열쇠 안**(덩이 구성을 정해 실엔진 글을 바꿈 — §35.21 「재현 범위」 · 구현 R-qg 보강 2) · selfrw·selfgen = cache_ignore 그대로(고정 덩이 256 — §22.4 ④) | 기계 값 · 파일럿 지정 구성 = 8 |
| 파일럿 표본(chunk `sample`) | `qa.gen.pilot.{chunks_per_stratum, confirm_share, seed}` + 층 표·소관 거름은 `synth.generation.pilot.strata`·`police_ministries` 를 그대로 읽음(같은 값 한 곳) | 12 · 0.34 · 20261204 | [설계 범위] |
| 스위치 | **`qa.gen.ready`**(= 지시서의 `qgen_ready`) | **false** | 〔배선 스위치 — 사람 값 아님 · 실행 열쇠 밖〕 R-qg 구현 커밋 뒤 조율자가 true |

- 자리를 `qa.gen` 으로 둔 까닭: `qa` 는 ingest 소유 마디(ingest.yaml)지만 mix 설정 읽기 장치의 **소유 접두는 `qa.context_to_cpt`·`qa.knowledge_dialog_reference_loss` 두 잎뿐** ㉠(mix tool.toml `[config_reads] owned`) → `qa.gen` 새 잎은 「읽지 않는 키 거부」에 걸리지 않음(mix `cfg_qa` 보기 파라미터는 실행 열쇠 밖 — 열쇠 불변). 파일을 나눠도 최상위 `qa` 는 합쳐짐 ㉠(설정 파일 둘에 걸친 최상위 키 선례 `replay`·`convert`) · 같은 잎 두 파일은 거부(cf2 시험).
- **cf1 선언 자리**: 실키를 넣는 커밋에서 `packages/pmodel-testing/tests/test_p1_close_te.py` 의 `NEW_KEYS_SINCE_BASE` 에 `"qa.gen"` 한 줄(잎 전부를 접음 ㉠ 같은 파일 644줄 접기 규칙) — test-engineer 몫. 이 회차는 주석만이라 cf1·status 불변.

### 35.19 시작 전 검사 · 사후 검사 · 오류

- **시작 전**(`qgen`): `inputs.chunks_lineage`(청크 조상 정제 문서·보존 판) · `inputs.generator_entry`(31B 체크포인트 source repo·revision = 등록부 `qa.gen.generator` 항목 — 지금 `model.matches_entry` 와 같은 검사, 실패 `rewriter_not_pair`) · `model.output_use_allowed`(계열·라이선스 — 금지 목록 대조, 지금 이름) · `params.profile`(용도 프로필 칸 전부 · `mode` 와 프로필이 같은 용도 · 꼴이 `QG_FORMS_V1` 의 그 용도 허용 안) · `inputs.seeds_train_only`(씨앗 `meta.split = train`) · `inputs.leak_list_parts`·`inputs.leak_list_no_text`(씨앗이 있을 때 — mix 사본) · `env.gpu`(지금 검사 — 31B 장당 메모리) · 문맥(`engine_max_model_len` ≥ 청크 최대 토큰 + 프롬프트 틀 + `think_max_new` — 넘는 청크는 `prompt_too_long` 셈, 몰래 빼지 않음).
- **시작 전**(`qverify`): RL 용도면 `inputs.start_trained_pair`(35.13 ①′ — 혼합 짝 · 저장점 null 거부) · `inputs.cands_mode`(후보 머리 `mode` = `profile.mode`) · `inputs.chunks_same`(후보 머리의 청크 content_id = 이 run 의 `chunks`) · `inputs.leak_list_parts`·`no_text`(**필수**) · `endpoint.*`(§28.4 다섯 — `local_only` 는 D2-0983 으로 폐지 ㉠ §31.9) · 형식 사전 점검 35.11 ① · `params.verifier_listed`(파라미터 `model.name ∈ qa.gen.verifiers ∪ reference_verifiers`, 참고 행이면 산출 머리 `reference: true`).
- **시작 전**(`qanswer`): `inputs.items_mode_sft` · `inputs.generator_entry` · **`model.output_use_allowed`**(qgen 과 같은 셋 — 파라미터 `generator_name`·`generator_entry`·`prohibited_models` 필수 · 〔R-qg3 ④ · 125253Z 조건 2〕) · `inputs.registry_same` · `student.declared`(지금 검사) · `endpoint.*` · 형식 사전 점검 · `inputs.items_not_reference`(참고 행 검증 산출 **그리고 `method = teacher_vote` 대조 산출**(`verifier.name = "teacher_vote"`) 거부 — 〔R-qg3 ⑨ 계약 질문 답: 설계 범위 안 결정 · 대조 전용 산출은 참고 행과 같은 처분〕).
- **사후 검사**: 타입 checks(35.14) + `qg.recheck`(코드 검사 다시 돌림) · `qv.recheck`(장부에서 처분 다시 셈 — 같은 처분) · `qv.leak_zero`(산출 다시 읽어 `ndb-1` 적중 0) · `qv.balance`(SFT·RL — 〔122804Z ②〕 **집계·경보 재계산이 산출 머리·measure 와 어긋날 때만 검사 실패** · 경보가 난 것 자체는 기록만 하고 산출은 냄 · 투입 여부는 Q2-274 사람 결정) · `qv.missing_share` · **`qa.missing_share`**(qanswer — 주장 대조 결측 몫, 짝 `qv.missing_share` · 오류 `verify_missing_excess` · 〔R-qg3 ⑤〕) · `qa.claims_recheck` · `respgen.ledger_closed`(후보 = 채택 + Σ 탈락 + 결측) · 공통 셋(`artifact.measures_present` · `resolved_config` · `files_listed`) · `respgen.no_absolute_paths`.
- **오류**(새 이름 둘만 — 나머지는 지금 이름): `verify_probe_failed`(input · 2 — 「끝점 형식 점검 실패: <항목> — 끝점 모델 ID·문맥 상한·추론 분리·구조 출력을 확인하고 pmodel.toml 끝점 표를 맞춘 뒤 같은 명령」) · `verify_missing_excess`(human · 2 — 35.11 ⑤). 지금 이름 재사용: `input_invalid` · `param_invalid` · `endpoint_unavailable` · `endpoint_auth_failed` · `model_output_not_allowed` · `rewriter_not_pair` · `gpu_unavailable` · `model_declaration_missing`.

### 35.20 결정성 · 열쇠 · 판 · 호환

> 〔QG-eff 회차 → 35.33 ③〕 결정성 실측 규칙 `qg-det-1` · 덩이 규칙 `fixed` 에서는 `num_engines` 가 본문에서 빠짐 — 새 파라미터를 준 run 에서만.

- `qgen` = 탐욕 계획·생성(온도 0 · 엔진 씨앗) + `self_solve` 표집(온도 1.0 · 씨앗 = seed + 번호) — §7 재현 범위(같은 GPU 종류·엔진 판·배치) · 〔D2-1134〕 실엔진은 **같은 엔진 수·같은 덩이 구성**까지 같아야 바이트가 재현됨(§35.21 「재현 범위」 — `num_engines` 를 열쇠 안으로 · 정본 = 엔진 8 산출). **〔D2-1141 ① — 열쇠 두 층〕** `num_engines` 는 도구 열쇠(content_id·derivation_key)에는 들지만 spine 실행 열쇠(run_key)에는 들지 않음 — spine 은 tool.toml 의 명령 공통 `cache_ignore` 하나만 보는데 selfrw·selfgen 이 거기 `num_engines` 를 둠. 그래서 `compute.gpus` 를 바꿔도 `pmodel status` 가 qgen·qanswer 를 「낡음」으로 보이지 않음(다시 부르면 도구는 새로 지음). **정본 해법 (a) = spine 의 명령별 cache_ignore 자리**(spine.md 계약 추가 + spine-builder 구현 — **spine 과제**) · **그 전까지 임시 운영 규칙 (b)**: qgen·qanswer 의 엔진 수(`compute.gpus`)를 바꾸면 조율자가 그 단계를 **명시적으로 다시 실행**(`pmodel run <단계> --run <id>`)하고 장부에 적음 — status 의 「끝남」을 엔진 수가 같다는 뜻으로 읽지 않음. **(b) 절차**(〔222640Z〕 · 파일럿 정본(엔진 8) 생성 전 1회 적용): ㉠ 확인한 사실 — spine 의 「같은 명령 두 번」 규칙(spine.md §5.4 ②: 마지막 attempt 의 run_key 가 같고 `status.json` 이 completed 면 **하위 프로세스를 띄우지 않고 재사용**)에서 `num_engines` 는 run_key 밖이고, `pmodel run` 에는 재사용을 건너뛰는 선택지(`--force` 류)가 **없음**(`pmodel run --help` — 있는 것은 `--rebuild-compatible` 뿐이고 이는 옛 코드 호환 산출 재생성용). 그래서 ① 조율자는 그 단계에 **전체 실행(`--limit` 없음)의 완료 attempt 가 아직 없음**을 `pmodel status`·`output/_runs/<단계>/<run>/` 로 확인(기동 점검은 `--limit` 표본 실행이라 `status.sample.json` 만 남겨 전체 실행 재사용 대상이 아님)하고, 그 산출이 승인되지 않았음을 확인 ② `compute.gpus` = 8 로 `pmodel run <단계> --run <id>`(전체) — 새 attempt 로 도구가 엔진 8 로 짓는다 ③ 〔222838Z〕 **엔진 8 이 실제로 떴는지 기존 기록으로 대조해 장부에 적음**(재실행 없이 — content_id 만으로는 판별 불가: 표본·전체는 입력부터 달라 id 가 다름): ⓐ 설정 값 = 산출 `resolved_config.yaml` 의 `params.num_engines` = 8 ⓑ 실제 뜬 엔진 수 = 산출 measure `respgen.qgen.cost.engines`(qanswer 는 `respgen.qanswer.cost.engines`) = 8 ⓒ 실행 기록 `stdout.log` 마지막 줄의 비용 줄 `respgen.attempt_cost` 의 `attempt.engines` = 8 이고, 〔223107Z — 단순화〕 **덩이 구성 확인은 재개 없이 한 시도로 끝난 전체 실행에서만 요구**(첫 시도 완료 · 비용 줄 `attempt.groups.gen.resumed` = 0 일 때 `dispatched` = 덩이 구성 — 8 묶음, 256 초과로 더 자른 경우 그 수) · 재개가 있었던 실행은 엔진 수 확인(ⓐ~ⓒ 셋 모두 8)만 하고 덩이 구성은 「확인 불가 — 보고만」으로 적음 · 파일럿 정본은 가능하면 단일 시도로 얻음 — 셋이 모두 맞으면 산출 content_id 와 함께 장부에 적음(조율자 지시의 `respgen.engine.num_engines` 라는 칸은 없음 ㉠ tool.toml measure `respgen.engine` 의 칸은 name·version·batch·max_new_tokens·batch_invariant — 설정 값은 ⓐ 로 봄). **이미 다른 엔진 수로 전체 실행을 끝낸 run 이 있으면** spine 이 재사용하므로 지금은 새 attempt 를 강제할 방법이 없음 — 그 산출은 정본으로 승인하지 않고, 명령별 cache_ignore(spine 과제 (a)) 또는 재실행 선택지가 생길 때까지 보류(실행 열쇠에 드는 다른 값 — 씨앗 등 — 을 바꿔 우회하는 것은 산출 뜻이 바뀌므로 하지 않음). `qverify`·`qanswer` = 끝점(재현 불가) → **호출 장부 재생**으로 「같은 장부 → 같은 처분」(35.11 ⑥).
- **열쇠**: 입력 content_id(청크·체크포인트·후보·목록·검증기) + 파라미터(프로필 덩이 · 용도 · 엔진 값 · 검증 값) + 규칙 상수 판 사전 **`QG_CONST_VERSIONS`**(`qg-plan-1` … `qa-claim-1` · `QG_FORMS_V1` · `QG_FACT_KINDS_V1` · `QG_PROMPT_V1` sha · `ndb-1` 사본 sha · `RSN_CUTS_V1` …). 끝점 url·서빙 이름은 기계 값(열쇠 밖 — 산출 머리 `served` 에 기록).
- **판 5**(계약 판 올림 — 새 명령 셋 · 새 역할 · 새 타입). `[compat] commands` 의 `rewrite`·`selfgen`·`selfrw` 는 출력 규칙 불변 → **★ 커밋 조건**: ⓐ 가짜 엔진 골든 — 구현 직전 HEAD `git archive` 소스로 지금 골든 전부(rewrite 여섯 · selfgen 넷 · selfrw 꼴들 · rejection_rewrite · think) content_id 가 R-qg 소스에서 같음 ⓑ 음성 대조(옛 명령 보고에 qgen 칸을 넣으면 골든이 잡음) ⓒ `pmodel status` 전후 respgen 단계 전부 낡음 0 ⓓ **respgen run 이 도는 동안 커밋 금지**. `[[consumes]] model` 의 명령 제한(35.5)은 그 세 명령 run 의 열쇠를 바꾸지 않음(역할 선언만 — 골든이 확인).

### 35.21 장비 · 끝점 배치 · 시간 어림(실측 아님 — 정본은 파일럿 measure `respgen.qverify.cost` · `respgen.wall_seconds`)

> 〔QG-eff 회차 → 35.33〕 31B·gpt-oss 서빙 손잡이 표 · 서빙 소표본 벤치 · 13만 청크 일정 재어림 식 — 아래 시간 어림은 덩이가 덜 찬 소표본 값.

- **31B**(qgen·qanswer): 장마다 엔진 하나 × `compute.gpus`(8) · 문맥 10,240 · 배치 32 ㉠(sft.selfrw 잎) — 교사 거부 표집과 같은 엔진 길(§28 (가) · §31 · §34). 8장 학습·평가와 동시에 못 돎(장 공유 없음).
- **덩이 = 청크를 엔진 수만큼 균등 분할**(〔D2-1122 ③ · D2-1134 실측 보정〕 — 처음 덩이 하나(`SRW_CHUNK_V1` 256)에 8·48 청크가 다 들어가 엔진 하나만 돌았고(D2-1114 — 청크당 약 4.4 분), 「청크당 덩이 하나」로 바꾸자 청크 사이 배치가 사라져 엔진마다 긴 생성을 직렬로 처리해 벽시계가 줄지 않았음(엔진 5 에서 38 분 대 엔진 1 의 37 분 ㉡ 장부 D2-1134): qgen·qanswer 는 입력 청크(qanswer 는 문항의 원 청크)를 **청크 id 순으로 `num_engines`(≤ `compute.gpus` · 31B 1 장 = 엔진 1)개 묶음에 균등 분할**(덩이 수 = 엔진 수)하고 **덩이 안 요청은 배치로 처리** — 엔진 1 의 배치 효율(8 청크 약 35 분)을 엔진마다 유지한다는 것은 **가설**(〔211205Z ③〕): **파일럿 지정 구성 = 엔진 8**(`compute.gpus`)로 48 청크를 돌려 벽시계 · 누적 GPU 초 · 채택 학생 토큰당 단가를 실측한 뒤 덩이 구성을 고정(장부에 기록). 한 덩이의 요청이 256(`SRW_CHUNK_V1`)을 넘으면 그 덩이 안에서 더 자름. 청크 안 처리 순서는 청크 id 로 정하고 **씨앗은 §35.10 규칙**(탐욕 생성 = `seed` · 재풀이 표집 = 온도 1.0 · `seed` + 시도 번호 — 〔D2-1127 ① (a)〕)이며 엔진·덩이 번호와 무관, 산출은 **덩이 번호 순으로 병합**. 구현 후속 = R-qg 보강(tool-builder).
   - **재현 범위**(〔D2-1134 — 실엔진 bf16 은 배치 모양에 따라 글이 달라짐 · 「`batch_invariant: true`」 선언은 실엔진에서 거짓〕): 실엔진 산출의 바이트 재현 조건 = **같은 엔진 수 · 같은 덩이 구성 · 같은 장비 종류 · 같은 엔진 판**(§7·§35.20). 엔진 수나 덩이 구성이 바뀌면 31B 글이 달라져 사실 수·토큰·`facts/`·`calls/` 해시와 content_id 가 달라질 수 있다(실측: 엔진 1 대 5 에서 후보 10·채택·좌표·사유 같음, 사실 19 → 18 — 소표본 진단값). 그래서 ⓐ **`num_engines` 는 qgen·qanswer 에서 실행 열쇠 안**(덩이 구성을 정하므로 — cache_ignore 에서 뺌 · 구현 후속, selfrw 의 고정 덩이 256 규칙 §22.4 ④ 와 다름) ⓑ **파일럿 정본 산출 = 실제 쓸 엔진 수(8 — `compute.gpus`)로 만든 것** — 기동 점검(엔진 1·5)의 산출은 정본이 아님.
   - **골든**(〔193109Z · 193333Z ② · D2-1134 로 좁힘〕): 「엔진 수 1 대 4 의 산출 바이트 같음」은 **가짜 엔진 한정**(배치 모양에 따라 글이 바뀌지 않음) — qgen 은 탐욕 생성과 재풀이 표집(`self_solve`) 경로를 모두 포함, qanswer 는 끝점 응답을 호출 장부 재생(또는 가짜 끝점)으로 고정한 상태에서. **실엔진**은 **같은 구성(엔진 수·덩이 구성·장비·엔진 판)에서의 바이트 재현만 요구**하되 〔211353Z〕 **qanswer 는 이 네 조건에 더해 같은 외부 검증 응답**(gpt-oss 끝점 — 호출 장부 재생 §35.11 ⑥ · §35.20)일 때만 `records/`·`calls/` 바이트가 재현됨(끝점을 새로 부르는 재실행은 끝점 응답 차이로 갈릴 수 있어 그 차이 — 주장 대조 라벨·처분이 갈린 수 — 를 **진단값으로만** 보고)하고, 엔진 수를 바꾼 비교는 **진단값으로 보고만**(〔211205Z ②〕 처분·좌표·후보 id 의 일치·불일치 수와 사실 수 차이 — 요구 조건 아님; D2-1134 의 「후보 10 개 모두 같음」은 소표본이라 일반화하지 않음).
   - **같아야 하는 것과 달라도 되는 것의 경계**(〔194902Z〕 — 위 재현 조건이 같을 때): 같아야 함 = 산출 **내용 파일**(`qgen.json` 머리(`cost` 칸의 호출 수·토큰 포함) · `facts/`·`candidates/` 샤드 · `calls/` 호출 장부, qanswer 는 `qanswer.json`·`records/`·`calls/`) — 〔D2-1141 ②〕 `resolved_config.yaml` 은 `num_engines` **한 칸만** 다르고, content_id 는 그 파일까지 재료라 엔진 수가 다르면 **가짜 엔진 1 대 4 에서도 content_id 는 다름**(골든은 내용 파일 바이트 같음으로 봄) · 달라도 됨(그래서 비용은 산출 content_id 가 아니라 **그 산출을 만든 실행**의 기록으로 셈 — 최초 시도는 산출 폴더 measure, 재실행·실패는 `_runs/…/attempt_N/` 실행 기록 · §35.15 「누적 GPU 초」 복원 자리) = **실행마다 바뀌는 기계 기록**(content_id 밖 — `measures.json` 의 `respgen.qgen.cost`·`respgen.qanswer.cost` 의 `gpu_seconds`·엔진 칸 `engines`·`respgen.wall_seconds` 벽시계 · manifest 시각·로그).
- 〔VX-auth-fix → 35.34 ⑩〕 아래 gpt-oss 줄의 주소·동시 상한·시간 한도는 낡음 — 정본은 이 기계 pmodel.toml.
- **gpt-oss**(qverify·qanswer 주장 대조): 외부 끝점 `117.17.185.218:8000` · 동시 32 · 시간 한도 900초 ㉠(pmodel.toml) — 이 서버 GPU 를 쓰지 않으므로 **31B 생성·학습과 겹쳐 돌 수 있음**(지역 서빙 8010 으로 되돌리면 GPU 를 잡음 — 그때 일정 다시).
- 파일럿 어림(개발 약 48 청크): CPT 자리 ≤ 48 × 6 × 2 = 576 · 후보 × 2 ≈ 1,150 · SFT·RL 자리 ≤ 48 × 4 = 192 · 후보 × 3 ≈ 580 씩. 호출 수 ≈ 31B 후보 생성 + 계획 48 + 재풀이(파일럿 k 4) · gpt-oss 후보당 cpt 약 2~3 · sft 약 5(맹검 2 · 유일성 1 · 축 2) + 응답 대조 1. 31B 생각 켬 후보당 출력 수백~수천 토큰(§34.7 ㉢ 어림)이라 31B 쪽이 길다 — 8장 **어림 1~3 시간**/용도, gpt-oss 쪽 **어림 1~2 시간**/용도(동시 32 기준). 표본 실행 `extrapolated_full` 이 정본.
- 확대 규모 어림(Q2-255 (나) 10만): 재설계 §2.2 의 「시간당 약 1,500 문항」은 채택률이 빠진 값(교훈 §0.1 ②) — 파일럿 `per_accepted` 비용으로 다시 셈(이 회차는 셈하지 않음). 감사 판정(Q2-274)이 표본을 더 요구하면 그 추가 생성·감사 비용도 판정식이 정해진 뒤 같은 칸으로 셈(〔090156Z ⑥〕 — 「허용 2% 면 표본 몇」의 계산은 35.16 ④′ 표).

### 35.22 레시피 · 설정(이 회차 — 주석 초안) · 받는 쪽 요구

- **레시피 주석 초안**(`recipes/police/recipe.yaml` — `blend_pilot_relevance` 단계 뒤 「qgen 문답 생성」 주석 블록): `chunk_qgen_pilot`(chunk sample) · `qgen_{cpt,sft,rl}_pilot`(31B — 입력 `generator`) · `qverify_{cpt,sft,rl}_pilot`(each_model `{list: qa.gen.verifiers, use: generator}` — `compute.network_stages` 에 더함: 우리 끝점 생성·판정 단계 상시 승인) · `qverify_sft_pilot_vote`(method teacher_vote — each_model 없음, 네트워크 없음) · `qverify_sft_pilot_ref`(each_model `qa.gen.reference_verifiers` — 참고 행) · `qanswer_sft_pilot` · 확대 뒤(Q2-273) 원천별 `qgen_cpt_<원천>`·`qverify_cpt_<원천>`(each_model 은 단계마다 run 하나라 원천마다 단계 — 메모리 규칙 ㉠ `eachmodel` 「같은 이름 두 run 다른 배선」 거부) · `qgen_sft_<원천>`·`qverify_sft_<원천>`·`qanswer_sft_<원천>` · `qgen_rl_<원천>`·`qverify_rl_<원천>` · mix 갈래 run 둘(아래). 모든 생성 run 은 `enabled_by: qa.gen.ready`. **푸는 순서**: R-qg 병합(tool.toml 에 명령·역할 생김) → 설정 실키 + cf1 선언 한 줄 → 주석 풂 → `qa.gen.ready` true.
- **mix 쪽 요구**(계약 정본 = mix.md §55 — 판 16 안건, 이 회차 문안): ① `blend`·`blend-relevance` 의 `qa` 역할이 `qgen_verified_jsonl`(mode cpt)을 받음 — `inputs.refiltered` 판정자를 이 타입에는 `respgen.qverify.counts` 있음 + 타입 요구 `qgv.verified` 로 · 꼴 표지 사본 `QG_FORMS_V1`(flags: `judged_task_like`·`structural_2hop`·`model_generated = true`) · `qa_answer_render` 와 `answer_form` 같음 · qgen 입력이 있으면 `near_block` 필수 + `inputs.qgen_leak_same` ② SFT 교체 갈래 = 새 명령 셋 `swap-plan`(교체 자리·짝 표·학습 전 판정) · `swap-apply`(처리군 혼합 — 판정이 ok 일 때만) · `swap-exposure`(학습 뒤 층별 실제 노출량 — sft `trained-ids` 와 id 로 이음) — 기준 혼합·대조군 학습은 그대로(〔090156Z ② · 092739Z ③④ · 093340Z ①~③〕) · 처리군 혼합에도 `rsn-share-1` ③ 다른 용도 산출 거부(`inputs.qgen_mode`) ④ 새 run: 담금질 갈래 `blend_pilot_relevance` run **`gemma-4-12b-base-qgen`**(지금 run 과 같은 참조·같은 설정 — `rule_qa`·qagen `qa` 를 빼고 `qa` ← qgen cpt 원천별 산출 · 같은 `anneal_qa_share`) · SFT 교체 갈래 단계 셋(`mix_swap_plan_it5` · `mix_swap_apply_it5` · `mix_swap_exposure_it5` — run `think31b_qg`) + 처리군 학습 `it_think31b_qg`(대조군은 기존 `it_think31b`). 지금 run 은 그대로.
- **rl·trainset 쪽 요구**(rl.md·trainset.md 는 다른 설계 절 — 고치지 않음, 조율자 통지): ① trainset `exam_rl`(rl.md §3 (가))의 입력에 `qgen_verified_jsonl`(mode rl)을 — 꼴 `mcq4_v` → `exam_rl_tasks`(mcq — Q2-263 뒤) · `value_q` → `exact_match` · `list_q` → `set_f1` · `ox_pair` → **과제 하나**(사용자 턴에 두 진술 — 순서는 산출의 섞인 순서 그대로 · 보상 = 둘 다 맞아야 1 · `task.chance = 0.5` — 35.7 표 · 〔재검토 090156Z ④〕) · 우연이 0 이 아닌 꼴(mcq·ox_pair)은 rl 의 무작위 보상 통제 갈래·Q2-263 과 함께만 혼합을 지남 · 과제 산출 머리에 `qv-xmode-1` 셈(겹침 제외 수)과 대조 재료 content_id(`start_mix`·`start_trained`)를 전달 ⑤ trainset `exam_rl` 은 qverify 머리의 `xmode.start`(저장점 content_id · `steps.counted` · `run.trace_content_id` · `records_content_id`)를 과제 산출 머리로 그대로 전달 · rl 쪽에서 두 가지를 확인(다르면 과제 거부 — rl.md 반영은 rl 회차 몫): rl `start_data` 의 overlay content_id = `xmode.start.records_content_id` · rl `init` 체크포인트 content_id = `xmode.start.checkpoint.content_id`(같은 실행의 다른 바퀴 저장점 거부 — sft.md §42.32 R5 · 〔091750Z ② · 092739Z ②〕) · 렌더 = trainset 정본 사본(이 도구의 SFT 렌더와 같은 사본 sha) ② qverify 머리 `leak.list_content_id` 를 과제 산출 머리로 전달(검사 주체 아님 — 35.13 표) ③ 「12B 가 틀린」 거름은 rl `screen`(rl.md §3 — 그대로) ④ rl.md §3.1 「같은 목록 대조」 (가)~(다) 에 qgen 계보 줄을 더할지는 rl 설계자 판단(35.13 표가 요구하는 것 = trainset 산출 머리 전달 칸).
- **sft 쪽**: sft.md §42.31 「qgen 지문 검사 책임 — 보류」를 35.13 표로 닫았음을 그 절 설계자에게 통지(고치지 않음).

### 35.23 구현 회차 R-qg(tool-builder respgen — 명세 · 크기)

- **R-qg1**(qgen — 31B): 명령 `qgen` · 모듈 `qgplan`(35.6) · `qgforms`(35.7 표·배정 35.8 ①) · `qgprompt`(`QG_PROMPT_V1` 파일 + MIT 고지) · `qgkey`(35.9) · `qgcheck`(35.10) · qakit·`garbled_reason`·`numnorm-1`·`factcheck`·법령 이름 사본(qagen 에서 — sha 대조) · 엔진은 지금 vllm 길(생각 켬 `split_channel`) · 산출 `qgen_candidates` · measure 다섯(`counts`·`shuffle`·`self_solve`·`report_only`·`cost` — 보고 산출은 R-qg2). 어림 **2~3 실작업일**.
- **R-qg2**(qverify — 끝점): **`qgen_report` 타입 + 보고 산출 `qg_report`(qgen)·`qv_report`(qverify)**(R-qg1 에서 미룬 것 — 35.14) · 명령 `qverify` · `served.py` 재사용(§29 사본) · 형식 사전 점검 · 호출 셋 · 처분 표 · 결측 · 호출 장부 재생 · `qv-dedup-1` · `ndb-1` 공용 사본(mix 와 같은 원본 — sha) · `method = teacher_vote` · 산출 `qgen_verified_jsonl` · measure 아홉. 어림 **2~3 실작업일**.
- **R-qg3**(qanswer): 명령 `qanswer` · `srt-1`·`srjr-1` 2차 재사용 · `qa-claim-1` · 렌더 사본(trainset 정본 sha) · 산출 `qgen_sft_jsonl`. 어림 **1.5~2 실작업일**.
- **선행 구현 순서**(〔R-qg2 보고 ⑤ — 그때는 타입 사전에 두 타입이 없어 `leak_list`·`start_trained` 가 파라미터 자리뿐이었음 · 〔162821Z ①〕 지금: `leak_list` 는 소비 역할로 전환 완료(D2-1104), `start_trained` 만 S-full 까지 파라미터 자리〕): ① **EV-leak**(eval `leakprint` + 타입 `eval_leak_fingerprints`) → ② **MX-ndb**(mix — `ndb-1`·`ndb-text-1` 공용 사본의 원본, respgen 이 꽂을 자리 `qvleak.NDB_RULE`) → ③ **S-full**(sft `trained-ids` + 타입 `sft_trained_ids` — 〔163123Z〕 qverify 의 `start_trained` 입력은 RL 에서 사용하며, SFT 교체 비교에서는 같은 타입을 T0·T1 으로 사용(mix `swap-apply` 의 `control_trained` · `swap-exposure` 입력 — §35.24 ③ ⓑ)) → ④ 〔161349Z ② · 162821Z ①〕 **qverify(CPT) 시작 조건** = ⓐ 승인된 **개발 48 청크 전체** 후보 산출(`--limit` 없이 돌린 `qgen_cpt_pilot` — 기동 점검 표본 아님) ⓑ 승인 지문 목록 `eval-leak-fingerprints-v1@v1` 의 소비 역할 `leak_list` 연결 — **D2-1104 완료**(qverify 생산자 쪽 질문·보기 추출 통일 포함 · 합성 대조 적중 3 건으로 종단 근거 — 구현 §38). **mix 쪽 보기 복원(§54.1 소비자 의무)은 혼합 단계(`blend-relevance`·`blend`·`swap-plan`)의 조건**이지 검증 시작 조건이 아님. `start_trained`(·`start_mix`)의 소비 역할 전환은 **RL 단계만의 조건**(③ S-full 뒤 — 그때까지 파라미터 자리)이라 CPT·SFT 순서를 막지 않음 → 그 뒤 실데이터 품질 파일럿.
- 공통: tool.toml(명령 셋 · 새 역할 열(`generator`·`chunks`·`registry`·`blocklist`·`leak_list`·`seeds`·`cands`·`items`·`start_mix`·`start_trained`) · 지금 역할 명령 넓힘(`verifier`·`evidence`·`student`) · `model` 명령 좁힘 · `[commands.qverify]`·`[commands.qanswer]` network = true · postcheck · measures · 오류 둘 · `[compat]` 주석) · `[parameters]` 생성 · types.toml 넷(35.14 — test-engineer 와 한 커밋). **시험**(test-engineer 분리): 가짜 31B(손잡이 — 계획·질문 JSON·생각 칸) · 가짜 끝점(로컬 HTTP 대역 — 맹검 답·인용·축 라벨·length·빈 응답·라벨 모순) 으로 ⓐ 코드 꼴 정답 = 청크 바이트 · 값 바꿈이 근거 문장에 있으면 버림 ⓑ 거름 권한 두 시점(〔091111Z ⑤〕 — 35.10 표와 같게): **첫 파일럿 설정**(`checks_report_only` 에 `qg.scope_kept` 가 있음) — `scope` 빠진 질문은 **탈락하지 않고** 다른 검사를 다 통과하면 채택·감사 표본에 남으며 `report_only` 적중으로만 셈 · **승격 뒤 설정**(정밀도 ≥ 0.5·장부 사전등록 뒤 그 이름을 목록에서 뺌) — 같은 후보가 `qg.scope_kept` 로 탈락 · 양태 바뀜(`qg.modality_kept` — 처음부터 탈락 권한)은 두 시점 모두 탈락 ⓒ 섞기 — 위치별 차이 ≤ 1 · 순서 의존 보기 버림 ⓓ 처분 표 네 칸(코드 cpt 1→2 · sft 하나 어긋남 = `pass_split` · rl 하나 어긋남 = 버림 · 모델 꼴 하나 어긋남 = 버림) ⓔ 반박 구절이 청크에 없음 · 같은 구절 셋 → 탈락 ⓕ length·빈 응답 = 결측(탈락 아님) · 결측 몫 0.06 → `verify_missing_excess` ⓖ 형식 점검: 모델 ID 다름 → `verify_probe_failed` ⓗ 지문 목록 몫 빠짐 → `input_invalid` · 적중 기록 빠짐 · 재시도 없음 ⓘ 같은 장부 재생 → 같은 처분 바이트 ⓙ 주장 대조: 모순 하나 → 버림 · `no_claim` 만 → 통과 ⓚ 청크 네 꼴 배정(사실 2 · 허용 꼴 넷 → 서로 다른 꼴 4) ⓛ 렌더 사본 넷 sha 대조 ⓜ 지금 골든 전부 같음 · status 전후 낡음 0. **영향받는 도구**: respgen(코드) · types.toml(타입 넷 · 닫힌 목록) · mix(판 16 — §55, 코드 · `swap-exposure` 포함) · trainset(`exam_rl` 입력 — rl 설계 회차) · eval(코드 없음 — `leakprint` 산출 소비만) · qagen(코드 없음 — 사본 원본) · pmodel-testing(cf1 `qa.gen` · 렌더 사본 넷 · `leak_list` 같은 문자열 폐포 시험에 qgen 참조).
- 합계 어림 **5.5~8 실작업일**(구현) + 시험 회차.

### 35.24 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트가 요구하는 측정값의 생산자 | **새 게이트 없음**(gates.toml 변경 없음) — 파일럿 통과는 감사 + 사람 결정(Q2-273·274), 측정값은 보고 칸 |
| ② consumes 요구 ⊆ 생산자 checks | `qverify` ← `qgen_candidates` 요구 `qgcand.spans_in_chunk` ⊆ qgen 의 tool.toml postcheck(타입에는 requires 에만 — R-qg1 구현 그대로 · 청크 계보는 시작 전 `inputs.chunks_same`) · mix `qa` ← `qgen_verified_jsonl` 요구(`gen.unit_lineage`·`gen.no_held_out`·`gen.single_model`·`split.no_registered_units`·`record.lineage` 상속 + `qgv.verified`·`qgv.leak_zero`) ⊆ qverify 의 사후 검사(**tool.toml postcheck** 에 `qgv.verified`·`qgv.leak_zero` 를 이름 그대로 — 타입에는 requires 에만, checks 와 겹치지 않게 · 〔090156Z 「빠진 것」 · R-qg1 보고 ②〕 · 상속 요구도 postcheck 목록에 그 이름으로 넣고 parents `chunks`·`registry`·`cands` 로 성립) · `qanswer` ← `qgen_verified_jsonl`(같음) · mix `swap-plan`(〔162821Z ②〕 — `sft-overlay` 는 qgen 문항을 받지 않고 기준 혼합의 near_block 만) ← `qgen_sft_jsonl` 요구 `qga.answer_line_last`·`qga.leak_passthrough` ⊆ qanswer 의 tool.toml postcheck(타입에는 requires 에만) · trainset `exam_rl`(rl 쪽) ← `qgen_verified_jsonl`(mode rl) 요구 = 위와 같음 + `qgv.xmode_recheck` · 지문 목록: 소비 역할(`[[consumes]] leak_list`)에는 requires 칸이 없으므로 생산자 eval `eval_leak_fingerprints` 의 **checks 이름**(`leak.parts_complete`·`leak.fields`)을 tool.toml 주석으로 참조하고, 같은 뜻을 qverify 시작 전 검사(`inputs.leak_list_parts`·`inputs.leak_list_no_text`)가 다시 봄(〔D2-1104 ②〕 mix §54.5 와 같은 처리) |
| ③ 단계 그래프 | chunk `split` → chunk `sample`(파일럿) → respgen `qgen`(← ckpt import 31B) → respgen `qverify`(← eval `leakprint` · pbench registry·blocklist · trainset verifiers) → ⓐ mix `blend-relevance`(갈래 run) → cpt → graft → eval ⓑ respgen `qanswer`(← 학생 ckpt) → mix `swap-plan`(← 기준 혼합 · `qgen_sft_jsonl` · `leak_list` — 교체 후보 지문 검사·보기 복원) → 〔163015Z〕 **대조군 sft `trained-ids` T0**(기존 대조군 학습 run 을 판정 저장점과 함께 — mix §55.2 입력 `control_trained`) → mix `swap-apply`(← `control_trained` = T0 · 시작 전 `inputs.control_link` — 처리군 혼합 · 기준 혼합은 `near-allow`·`sft-overlay` 의 near_block 으로 이미 검사) → sft(처리군) → sft `trained-ids` T1 → mix `swap-exposure`(← T0 · T1 · plan) → eval ⓒ trainset `exam_rl` → mix `rl` → rl — **끊긴 간선 없음**(ⓐ·ⓑ 의 mix 역할은 판 16, ⓒ 의 trainset 입력은 rl 설계 회차 — 문안) |

### 35.25 열린 결정(사람 값 — `docs/decisions/open.md`)

- 이미 열림(추천값으로 이 계약을 지음 — 사람 확정 전): **Q2-267**(정답 확인 방식 — (나)) · **Q2-268**(맹검 어긋남 처분 — (나)) · **Q2-269**(오류 허용 — SFT 5% · RL 2%) · **Q2-270**(상황 4지 ≤ 15%) · **Q2-271**(청크당 사실 ≤ 6) · **Q2-272**(CPT 답 꼴 — 원문 구간 + 근거 문장) · Q2-255(규모) · Q2-263(RL 4지).
- 이 회차 등록: **Q2-273**(확대 판정식 — 기존 교사 응답 파일럿이 공식을 넘기 전 허용할 생성 범위 · 새 갈래 판정) · **Q2-274**(감사 승인 기준 — 본 확대 직전 점추정 대 단측 상한 · 표본 부족 처분 · 감사자 탐지율 하한) · **Q2-275**(CPT 청크 네 꼴 이상 몫 하한) · **Q2-276**(SFT 꼴 몫) · **Q2-277**(담금질 「모델 생성 ≤ 30%」 상한의 예외 — CPT 교체 갈래).
- 2026-12-05 등록: **Q2-278**(표본 에이전트 판정 비율 — §35.26 ②) · **Q2-279**(에이전트 판정을 투입 승인 감사에 쓸 수 있나 — §35.26 ①)
- 2026-12-05 R-qg-crit 등록: **Q2-280**(감사 결함 종류별 분자 — 틀린 지식·SFT 풀이 결함·RL 보상기 오판) · **Q2-281**(CPT 다양성 기준 — 꼴 수 대 출제 가능 사실 포괄) · Q2-278 결정 요청 유지(확인 시트를 뽑기 전에)

### 35.26 표본 에이전트 판정(inspector) — 개발 단계 진단(계약 문안 2026-12-05 · contract-designer · 사람 지시 「police_bench 개발 단계의 inspector 처럼 표본을 뽑아 일정 비율로 에이전트가 직접 판정」 — 구현 D2-1179(§40) · 구현 정렬·레시피 배선 D2-1180)

> 〔QV-filter → 35.36〕 판 3 `qg-insp-3`: 두 관점(결함 양성 · 유효 양성) 지표 · 검사 단위 혼동행렬 · 심은 결함 민감도와 등급 규칙(「미정」 해소) · 짝 대조 `compare_report` · 생산 샤드 고정 수 표본(Q2-296) · 누적 `insp-tally`.

> 근거: 사람 지시(2026-12-05) · police_bench inspector 운영(㉢ 조율자 요약 — 원문은 `/home/police_bench/docs/INSPECTOR_RUBRIC.md`·`docs/design/agent_direct_v13/AXIS_DESIGN.md` 직접 확인) · 교훈 문서 §1.5·§3.4·§5.3·§5.5(이 문서 §35 머리) · D2-0021(실행 시점에는 에이전트가 없다 — 에이전트 산출은 도구 검증 기준) · §35.16(사람 대리 감사 — 두 감사자, D2-0804). **봉인·개발 기출 문항 글은 표본·지시서·판정 파일 어디에도 싣지 않는다**(qgen 문항은 청크에서 지은 학습 재료라 해당 없음).

1. **지위**: 개발 단계 **진단 전용**. 판정 결과로 문항을 탈락·승인하지 않고(학습 투입 승인 = §35.16 두 감사자 · Q2-274), 운영 경로(mix·sft·rl·평가)는 이 산출을 **읽지도 받지도 않음**(받는 역할 없음 — 타입이 어떤 소비 역할에도 없음). 판정 품질 등급은 「미정(UNDECIDED)」으로 다룸 — 자기 일치·심은 결함 탐지를 재기 전에는 사람 판단을 대신하지 않음. 감사와의 관계는 **보완**(Q2-279 추천 (가)).
2. **대상·비율 — 층 셋**(사람 값 — **Q2-278** 추천 (나) · 〔005219Z ① — 검증자 지표의 모집단은 같은 qverify 실행이 실제로 판정한 문항〕): ⓐ **검증 통과**(그 qverify 실행의 `pass`·`pass_split`) = 층(원천 갈래 × 꼴 묶음 — 꼴 묶음은 mix `gswap-group-1` 이름)마다 ⌈0.20 × 층 크기⌉(최소 5 · 층 크기 ≤ 5 면 전수) ⓑ **검증 탈락**(같은 실행의 `dropped`) = 탈락 사유마다 ⌈0.10 × 사유 크기⌉(최소 1 · 사유 크기 ≤ 5 면 전수) — 단 **품질 판정이 아닌 탈락**(`dedup`·`blocklist`·`unscannable`·`used_in_sft` — 중복·차단·용도 간 겹침)은 표본은 뽑되 검증자 혼동행렬에는 넣지 않고 따로 보고 ⓒ **생성 단계 탈락**(qgen 후보 산출의 `dropped` — qverify 가 받지 않은 문항) = 사유마다 ⌈0.10 × 사유 크기⌉(최소 1 · 사유 크기 ≤ 5 면 전수 — 〔005443Z ③〕 ⓑ 와 같은 한 규칙) · 질문 글이 없는 탈락(`qg.form_parse` — 판정할 문항이 없음)은 수만 — **검증자 지표가 아니라 생성기 거름 지표**(코드 검사·계획 거름이 좋은 문항을 버리는지). SFT 는 `qanswer` 산출을 선택 입력 `answers` 로 더 걸면 응답 풀이 층 ⓡ 이 따로 생김(층 ⓐ 는 그대로 qverify 산출 — 단계 귀속 ⑧). **누출 제외**(〔005443Z ①〕 — 평가 문항 누출 위험): 차단목록·대조 불가·지문 적중으로 버린 문항(`blocklist`·`unscannable`)은 **판정 시트에 싣지 않고 수만 보고** · 〔리뷰 013648Z 조건 1 — R-qg-crit〕 **층 ⓑ·ⓒ 모두 판정자에게 공개하기 전에** `inspect-sheet` 가 같은 `ndb-1` 사본·같은 지문 목록 `eval-leak-fingerprints-v1@v1`(입력 `leak_list`)로 대조하고 **적중·대조 불가는 시트에 싣지 않고 수만** 남긴다 — qverify 는 검증 통과분에만 지문 거름을 돌리므로 층 ⓒ(생성 단계 탈락)뿐 아니라 유일성·맹검 불일치로 먼저 버린 층 ⓑ 문항도 지문 검사를 거치지 않았다(구현 §40.2 ④ 가 이미 이렇게 함 · 판 1·판 2 공통). **SFT 의 맹검·분모**(〔005443Z ②〕): 검증자 대조의 통과층 ⓐ 표본은 **qverify 통과**에서 뽑음(qanswer 통과에서 뽑지 않음 — 뒤 단계에서 살아남은 문항만 보면 편향) · 판정 세션을 둘로 가름 — **검증자 대조 세션**(입력에 qanswer 가 붙인 풀이를 넣지 않음 — 검증 당시 내용만) · **qanswer 품질 세션**(qanswer 산출에서 경로별로 따로 뽑아 풀이를 넣고 `rationale_grounded` 등 응답 축만 판정). 뽑기 = 층 안 `sha256("insp:<seed>:<id>")` 순(결정적) · 뽑은 표본은 **전수 판정**하고 판정 못 한 수(미검토)를 기록 · 실제 추출 층마다 **모집단 수·추출 수**를 시트에 보존(⑧ 가중의 재료).
2′. **판 2 층 둘 더함**(`axes_rule = qg-insp-2` 시트만 · CPT 만 · 설계 범위 — 비율 Q2-278 과 함께 사람에게 보임): ⓟ **쌍 층** = 층 ⓑ 의 중복 탈락(`dedup`) 표본을 **그 자리의 남은 대표와 짝**지어 단일 문항 대신 쌍 항목으로(뽑는 수는 ⓑ 규칙 그대로) + 채택 문항 가운데 같은 사실 id 를 나눈 쌍을 `sha256("insp-p:<seed>:<id 둘>")` 순 앞 ≤ 30 · ⓚ **청크 층** = 그 qverify 가 받은 후보 산출의 입력 청크 **전수**(건너뛴 청크 — 부칙·보존·문맥 초과 — 제외) — 청크 ≤ 30 일 때(확인 표본 24). 30 을 넘는 산출(본 생성)은 층 ⓐ 비율을 청크에 적용(Q2-278). **청크 층은 두 세션 차례로 판독**(〔리뷰 020340Z ①〕 — 채택 문항을 함께 보이면 문항이 짚은 사실이 먼저 눈에 띄어 생성기가 놓친 사실이 분모에서도 빠짐): ⓚ1 **사실 목록 세션**(청크 글만 — 채택 문항·후보·계획을 주지 않음)이 출제 가능 사실 목록을 적고 그 판정 파일로 **목록을 고정** → ⓚ2 **대응 세션**(같은 청크 + 고정된 ⓚ1 목록 + 그 청크의 채택 문항)이 문항마다 닿는 사실 번호만 적음(목록을 고치거나 더하지 않음). 교사 재생성·GPU 없이 같은 확인 청크에서 잼. RL 은 ⓡ′ **탐침 층** = 층 ⓐ 표본 문항 전부(보상기 시험 — 35.4.3). 판 2 에서 쌍·청크·탐침 항목은 지문 대조를 지난 문항만 담음(위 「누출 제외」 그대로).
3. **판정자**: Codex **`gpt-6.2-astra`**(새 역할 `inspector` — `scripts/agents/codex_role.sh` 의 역할 표에 한 줄 + 역할 정의 `.claude/agents/inspector.md` · **조율자·구현 몫**) · 샌드박스 **read-only** · 생성자(31B Gemma)·검증자(gpt-oss)와 다른 계열 · **세션마다 새 맹검**(이전 판정·생성 장부·gpt-oss 판정·꼬리표·자동 점수·생성 모델 이름을 주지 않음) · **세션당 ≤ 6 문항** · **반복 판독**: 표본의 30%(최소 6)를 다른 세션에서 다시 판정(세션당 ≤ 6, 앞 판정 비공개) — 자기 일치 상한을 잼.
4. **입력 꼴**(판정 시트 — 새 명령 `inspect-sheet` 가 결정적으로 지음, 아래 ⑦): 문항마다 `{insp_id(표본 안 번호 — 원 id 를 숨김), mode, form, rendered(학습에 들어갈 꼴 그대로 — CPT = cpt_answer 렌더 글 · SFT = 사용자 턴 + 응답 · RL = 사용자 턴 + 정답키), answer(정답 · 4지는 글자와 보기 글), evidence(근거 청크 글 + 붙인 근거 — 「판정용 근거 원문 · 응시자는 보지 못함」 칸 이름으로 가름, §35.11 ②)}` 만. 생성 장부·`meta.qgen`·검증 처분·꼬리표·사실 계획은 넣지 않음.
5. **출력 꼴**(판정 파일 — 세션마다 JSON 한 개 · 계약 상수 `QG_INSPECT_AXES_V1`): 문항마다 축마다 `{axis, label ∈ pass | fail | n_a | undecided, quote(입력에 **그대로** 있는 인용 — pass·fail 이면 필수), reason(≤ 200자)}` + `{insp_id, session, read ∈ first | repeat}`. 인용은 **2자 이상**이고 입력 세 칸(rendered·answer·evidence)에 공백을 접은 대조로 있어야 함(2자 미만·없음 = 인용 불일치 결측). 판정 파일이 코드 울타리 하나로 감싸였으면 벗겨 읽고, JSON 으로 못 읽거나 문항 칸(insp_id·session·read)이 없는 파일은 거부(그 세션을 다시 돌리거나 목록에서 빼면 미검토로 셈).
   - **축 닫힌 목록**: 공통 — `grounded`(정답·근거가 원문에서 도출되고 원문 밖 사실에 기대지 않음) · `scope_kept`(원문보다 넓은 명제가 아님 — 한정 문구 보존) · `modality_kept`(가능/의무/금지/재량 보존) · `answer_correct`(정답이 원문상 맞음 — 키 오류·복수 정답·정답 없음은 fail) · `language`(의미를 흐리는 어색함만 fail) · **CPT** — `closed_book_named`(원문 없이도 질문이 무엇을 묻는지 이름으로 서는가 — 지시어 없음) · **SFT·RL** — `exam_form`(기출꼴 형식·답 줄) · `distractor_valid`(4지·O/X 오답이 원문상 틀리고 실무에서 헷갈릴 만함 · 정답 단서 없음) · `answer_unique`(유일성 — 오답마다 반박 근거가 원문에 있음) · **SFT** — `rationale_grounded`(풀이 주장마다 근거 대조 — 틀리거나 근거 없는 주장 있으면 fail) · 보고만(합격 판정에 넣지 않음) — `police_knowledge`(경찰 지식 의존) · `easy_risk`(쉬움·추측 위험).
   - **합격** = 그 용도에 적용되는 판정 축(보고만 축 제외)이 **모두 pass**(평균 상쇄 금지). `undecided`·형식 오류·인용 불일치(인용이 입력에 없음 — 코드가 검사)는 pass·fail 로 바꾸지 않고 **결측**으로 따로 셈. 결측이 있는 문항은 합격 판정에서 「미결」.
5′. **판 2 축 `QG_INSPECT_AXES_V2`**(`axes_rule = qg-insp-2` 를 준 시트·반입만 — 판 1 산출은 위 ⑤ 의 V1 로 읽음 · 용도별 기준표 35.4 와 짝):

| 단위 | 공통(판정 축) | CPT | SFT | RL | 보고만 |
|---|---|---|---|---|---|
| 문항 | `grounded` · `scope_kept` · `modality_kept` · `answer_correct`(CPT·RL 은 동치 표현 허용) · **`question_determinate`**(새) · `language`(하위 코드 — 아래) | `closed_book_named` · **`wrong_shown_corrected`**(새 — `tf_fix`·`mcq4_v` 만, 그 밖 n_a) — `distractor_valid`·`easy_risk` 를 쓰지 않음 | `exam_form` · `distractor_valid` · `answer_unique` | `exam_form`(학생에게 보이는 꼴만 — 정답키는 판정자용) · `distractor_valid`(선택형만 — 단답·목록 n_a) · `answer_unique`(동치 허용·상충 답 배제) | `police_knowledge`(전 용도) · `easy_risk`(SFT·RL — 사유 첫머리 `option_cue`(보기 단서) 또는 `common_sense`(상식)) |
| 풀이(SFT 풀이 세션 ⓡ) | — | — | `rationale_grounded` · **`rationale_decisive`**(새) | — | |
| 쌍(CPT 층 ⓟ) | **`recall_cue_distinct`**(새) — 라벨 대신 `class ∈ copy \| same_cue \| distinct_cue \| other_fact \| undecided` + 인용 둘(각 문항 글에서) | | | | |
| 청크(CPT 층 ⓚ — 두 세션) | **`fact_coverage`**(새) — ⓚ1 `facts[{no, quote(청크 안 그대로), kind}]`(없으면 빈 목록 + `none_reason`) → ⓚ2 `map[{item(채택 문항 번호), fact_no(ⓚ1 목록 번호) \| none}]` + `n_facts`(ⓚ1 목록 길이를 되적음 — 형식 대조) | | | | |
| 탐침(RL 층 ⓡ′) | **`reward_probe`**(새) — `equiv[≤ 3]`(정답과 뜻이 같은 다른 표현 — 띄어쓰기·약칭·숫자 표기·어순) · `wrong[≤ 3]`(틀린 답 · 상충하는 복수 답 · 답 늘어놓기) — 각 근거 인용. 라벨 `reward_equiv_accept`·`reward_reject` 는 **판정자가 아니라 코드**가 운영 보상 함수(정본 `pmodel-verify` 의 사본 — 35.4.3 보상기 시험 행)로 돌려 셈 | | | | |

   - **축 뜻 `AXIS_TEXT_V2`**(지시서 글 — 판 1 뜻이 같은 축은 V1 그대로): `question_determinate` = 질문(·사안)만으로 묻는 대상·답의 종류(사람·기간·횟수 …)·기준(시점·기산점·기간 단위)이 하나로 정해짐 — 「무엇」으로 사람을 묻거나 기준 기간 없이 횟수를 물으면 fail · **`language`** = fail 은 **사유 첫머리에 하위 코드**: `L2`(문장 호응이 깨져 뜻이 둘 이상으로 읽힘 — 서술어 빠짐·조사 오류) · `L3`(생각 누출·원문에 없는 외국 문자). **결함 아님(pass)**: 정식 약칭(원문·법령 메타 약칭 칸에 있는 것) · 법령명·조문 표기 차이(「제3조제1항」·「제3조 제1항」) · 원문에 있는 외국 약어·한자 병기 · 딱딱하거나 어색하지만 뜻이 하나인 문체. **물음 초점이 흐린 것은 `question_determinate` 로**(language 가 아님). 사유에 코드가 없거나 L2·L3 밖이면 형식 결측 · `wrong_shown_corrected` = 거짓 진술·오답이 원문상 명백히 틀리고, `tf_fix` 는 바른 진술이 원문 근거 문장과 같은 뜻 — 그럴듯함은 묻지 않음 · `rationale_decisive` = 풀이가 정답을 가르는 조건(요건·예외·주체·기한)을 근거대로 사안에 적용 — 결론 되풀이·조건 없는 보기 선택은 fail(인용 = 풀이 글 안) · `recall_cue_distinct` = 두 문항이 같은 사실을 묻는가, 묻는다면 꺼내는 단서가 다른가(`copy` 글자만 다름 · `same_cue` 같은 단서·같은 방향 · `distinct_cue` 다른 방향·다른 조건 — 역방향은 역으로 물어도 답이 하나일 때만 · `other_fact` 다른 사실 — D2-1175 의 A·B·C·D 와 같은 뜻) · `fact_coverage` = ⓚ1 은 35.28 ① 의 출제 가능 사실을 청크 글만 보고 적음 · ⓚ2 는 고정된 ⓚ1 목록과 채택 문항을 받고 문항마다 닿는 사실 번호만 적음(목록에 없는 사실에 닿으면 `none` — 목록을 고치지 않음) · **`closed_book_named`(CPT)** = fail 은 사유 첫머리에 하위 코드: `N`(법령·개념·문서 이름 빠짐·지시어) · `A1`(판례 법리·저자 주장인데 출처 표지 없음) · `A2`(〔리뷰 020340Z ②〕 출처 문구는 있으나 어느 판결·어느 저자의 견해인지 특정할 수 없음 — 따로 셈) — 코드가 없거나 셋 밖이면 형식 결측 · **`easy_risk`(SFT·RL 보고만)** = fail 사유 첫머리 `option_cue`(보기·진술 글이 답을 드러냄) 또는 `common_sense`(경찰 지식 없이 상식으로 풂) — 코드가 없으면 그 축만 형식 결측(보고만 축이라 문항 합격에 영향 없음).
   - **합격(판 2)** = 문항 단위만 — 그 용도·꼴에 적용되는 판정 축 모두 pass(n_a 는 분모 밖 · 평균 상쇄 금지). 쌍·청크·탐침 단위는 문항 합격에 넣지 않고 따로 보고(⑧). 결측 규칙은 ⑤ 그대로(쌍 인용 둘 가운데 하나라도 입력에 없으면 결측 · 청크 사실 인용이 청크에 없으면 그 사실만 결측).
   - **세션**: 한 세션 한 단위 종류 · 문항 ≤ 6 · 쌍 ≤ 6 · 청크 ≤ 2(ⓚ1·ⓚ2 각각) · 탐침 ≤ 6. **ⓚ2 차례**: 같은 청크의 ⓚ2 는 그 ⓚ1 판정 파일이 `work/inspect/<시트 id 앞 12>/` 에 모인 뒤에만 띄움 · ⓚ2 지시서(`inspect-sheet` 가 결정적으로 지음)는 ⓚ1 목록 글을 싣지 않고 그 판정 파일 경로를 읽게 함 — 〔R-qg-crit-wire 정렬 — 구현 §41.2 ⑩〕 경로 = `work/inspect/<시트 id 앞 12자>/<ⓚ1 세션>.json` 이고 **시트 id 는 지시서가 놓인 산출 폴더 이름**(시트 content_id 가 지시서 바이트로 정해지므로 지시서에 id 를 적을 수 없음 — 판독 세션은 시트 산출 폴더 안의 지시서를 띄우므로 그 폴더 이름이 곧 id 앞 12자) · ⓚ2 판정 칸 `facts_file{path, sha256}`(지시서가 `sha256sum` 으로 적게 함) · 반입은 그 sha 를 반입 목록의 ⓚ1 파일 sha 와 대조 — 다르면 그 청크 결측 `facts_file_mismatch` + `inspection.json` `map_reread{chunks, sessions}`(다시 띄울 ⓚ2 세션). ⓚ1 파일을 바꾸면 그 ⓚ2 는 무효(다시 띄움). 반입 검사: ⓚ2 의 `fact_no` ⊆ ⓚ1 목록 번호 · `n_facts` = ⓚ1 목록 길이 · 짝 ⓚ1 파일이 같은 반입 목록에 있음(어기면 그 청크 결측). 반복 판독(③)은 문항 단위만(쌍·청크는 첫 적용에서 반복하지 않음 — 설계 범위, 자기 일치는 문항 축으로 잼).
   - **첫 판정(판 1) 언어 실패의 판별**(㉠ 이 회차가 `judgements/s001~s007.json` 의 사유 글을 읽음 — 문항 글은 옮기지 않음): 첫 판독 언어 실패 10(그 가운데 검증 통과층 5 — D2-1183)의 사유는 물음 초점·기준 불명 5(무엇/누구 혼동 · 기산 방향·기준 기간 없음)와 서술어·연결어 빠짐 5 였고, **정식 약칭·법령명·외국 문자를 사유로 든 것은 0** — 판 1 언어 실패는 약칭·외국 문자 과잉이 아니라 판 2 의 `question_determinate`(5)와 `L2`(5) 결함에 해당한다(어느 층의 문항인지는 시트 열쇠로 갈라야 하며 이 회차는 사유 글만 읽음). 판 1 산출의 라벨은 바꾸지 않음(같은 표본에서 재지 않음 — ⑧).
6. **산출**(새 타입 **`qgen_inspection`** — 문안, types.toml 은 구현 회차): 새 명령 **`inspect-import`**(CPU · 결정적): 입력 `sheet`(판정 시트 산출) + 판정 파일들(제어 입력 — 파라미터 `judgements[{path(저장소 뿌리 상대 — work/inspect/<시트 id 앞 12>/<세션>.json), sha256}]` · sha 가 실행 열쇠에 듦 · 파일 sha256 목록을 산출 머리에 기록) → 산출 `inspection.json` = `{rule: "qg-insp-1"(판 2 반입 = "qg-insp-2"), sheet_content_id, target_content_id(qverify·qanswer 산출), judge{model, role, sandbox}, files[{name, sha256, session, read}], counts{sampled, judged, unreviewed, missing{undecided, format, quote_missing}}, by_axis{<축>: {pass, fail, n_a, missing}}, overall{pass, fail, undecided}, self_agreement{…}, vs_verifier{…}}` + 문항 줄 파일(`items/` — insp_id·원 id·축 라벨·인용 위치(글 아님)·문항 합격 칸 `result` ∈ pass | fail | undecided — 칸 이름은 spine 어휘 시험 때문에 verdict 아님) + 반입 판정 파일 바이트 사본(`judgements/` — `work/` 파일이 지워져도 사후 검사가 다시 셈). 시작 전 검사: 판정 파일의 insp_id 집합 = 시트의 표본 집합(빠짐·남음 수 기록 — 남음은 거부) · 인용이 시트 입력에 그대로 있음 · 축 이름이 닫힌 목록 안 · 세션당 문항 ≤ 6. **운영 경로는 이 타입을 받지 않음**(위 ①). **판 2 반입이 더하는 칸**(〔CR9〕 `axes_rule = qg-insp-2` 만 — 판 1 칸 이름·뜻·바이트는 그대로, 35.29): `coverage{…}`(35.28 ④) · `lang_codes{L2, L3, missing}` · `named_codes{N, A1, A2, missing}` · `easy_codes{option_cue, common_sense, missing}` · `pairs{dedup, accepted_same_fact}`(각 `{copy, same_cue, distinct_cue, other_fact, undecided}`) · `probes{equiv{accepted, rejected}, wrong{accepted, rejected}, not_run}`(RL — 보상 함수 사본이 생기기 전에는 `not_run` 만) · `sessions{item, repeat, pair, chunk_facts, chunk_map, probe}`(종류별 세션 수 — 판독 비용).
7. **판정 시트 명령 `inspect-sheet`**(CPU · 결정적): 입력 `target`(**언제나 qverify 산출** — 층 ⓐ·ⓑ 모집단 = 검증 당시 내용 · SFT 도 같음) · `answers`(선택 · SFT 만 — qanswer 산출, 부모 items = target · 풀이 세션 층 ⓡ — 한 역할에 두 타입을 둘 수 없어 역할을 가름) · `verify_report`(그 qverify 의 `qv_report` — 층 ⓑ 검증 탈락 id·사유 · 이름은 같은 도구의 산출 역할 `report` 와 겹치지 않게) · `cands`(후보 산출 — 층 ⓑ 의 글과 층 ⓒ 생성 단계 탈락) · `leak_list`(지문 목록 — 층 ⓒ 누출 대조, 〔005443Z ①〕) · `chunks` · `evidence`(선택) · 파라미터 `insp_seed`·`accepted_share`·`dropped_share`·`min_per_stratum`·`repeat_share`·`strata_by` · `axes_rule`(〔CR9〕 선택 — `qg-insp-1` | `qg-insp-2`, 주지 않으면 판 1 · 35.29 · `inspect-import` 도 같은 파라미터) → 산출 `qgen_inspect_sheet`: `sheet.json`(표본 id·층(ⓐ 통과·ⓑ 검증 탈락·ⓒ 생성 단계 탈락 × 원천·사유)·층마다 모집단 수·추출 수·세션 배정 — 세션당 ≤ 6, 반복 판독 세션은 첫 판독과 다른 세션 · 원 id ↔ insp_id 표는 **별도 파일 `key.json`** — 판정자에게 주는 묶음에서 뺌) + 숨긴 번호별 보이는 칸(`inputs/` — 판정자에게 보인 글 · 반입의 인용 대조 재료) + 세션별 지시서 묶음(`sessions/<n>.md` — ④ 입력 꼴 + ⑤ 출력 꼴 + 맹검 규칙). 조율자는 세션마다 `scripts/agents/codex_role.sh inspector sessions/<n>.md` 로 띄우고 판정 파일을 `work/inspect/<sheet id>/` 에 모음(에이전트 실행 = 개발 시점 — `pmodel run` 밖, D2-0021).
8. **보고 지표**(사전 등록 — 값 보기 전 고정 · `inspection.json` 칸): ⓐ **자기 일치**(반복 판독): 축별·합격 판정별 일치 몫(결측 제외 · 분모 기록) ⓑ **검증자 대비**(일치율 하나만 쓰지 않음 · 〔005219Z ①②③〕 모집단 = 그 qverify 실행이 판정한 문항(층 ⓐ 통과 + 층 ⓑ 의 품질 판정 탈락) · **단계 귀속**: 검증자 대조에는 **검증 당시의 내용과 그때 판정할 수 있는 축만** 씀 — SFT 의 `rationale_grounded`(qanswer 가 나중에 붙인 풀이)는 qverify 과잉 통과로 세지 않고 **qanswer 품질**(경로별 — §35.16 ⑦ 과 같은 분자)로 따로 집계 · 층 ⓒ 는 생성기 거름 지표(생성 단계 탈락 가운데 inspector 합격 몫 = 잘못 버린 비율)로 따로 · **가중**: 혼동행렬은 문항마다 **첫 판독만 한 번** 써서 실제 추출 층의 `모집단 수 ÷ 추출 수` 로 가중한 뒤 지표를 셈(층별 최소 5·사유별 올림으로 추출 확률이 층마다 다르므로) — 반복 판독은 ⓐ 자기 일치에만): inspector 합격/불합격을 기준으로 gpt-oss 처분(채택 = `pass`·`pass_split` · 탈락)의 **정밀도·재현율**(「결함을 잡았나」 — 결함 = inspector 불합격) · **κ** · **과잉 통과**(gpt-oss 채택 ∧ inspector 불합격) · **과잉 보류**(gpt-oss 탈락 ∧ inspector 합격) · **축별 대조**(inspector `scope_kept`·`modality_kept`·`answer_unique`·`grounded` ↔ gpt-oss 축 질문 `scope_narrow`·`modality_same`·유일성 시험·맹검 일치) — 가중한 값과 표본 그대로 값을 함께 보고(§35.17 ③ 「칸마다 기록」 과 같은 셈) ⓒ 축 값 쏠림(축마다 pass 몫 — 한쪽 쏠림은 그 축 판정이 정보가 없다는 신호).
   - **사전 등록 해석 규칙**: 자기 일치 < 0.80 인 축은 그 축의 검증자 대비 값을 「보고만」으로(판정자 흔들림이 차이를 덮음) · 과잉 통과가 있는 축은 원인 분석 대상으로 기록(inspector 결과로 산출을 덮어쓰지 않음) · 같은 자료로 지침을 고친 개선은 **같은 표본에서 재지 않음**(다음 회차 새 표본 — 교훈 교훈 10).
   - **판 2 지표 더함**(`qg-insp-2`): 언어 하위 코드 분포(L2·L3) · `closed_book_named` 하위 코드 분포(`N`·`A1`·`A2` — `A2` 「출처 문구는 있으나 특정 불가」를 따로) · `easy_risk` 사유 분포(SFT·RL — `option_cue`·`common_sense`) · `question_determinate` 결함 몫 · 쌍 분류 분포(층 ⓟ 의 중복 탈락 쌍과 채택 같은 사실 쌍을 따로 — 「다른 단서인데 버린 몫」 = 중복 탈락 쌍 가운데 `distinct_cue`) · 포괄(판정자 분모 — 35.28 ② ⓑ) · 탐침 보상 수용 몫(동치)·거부 몫(오답) · CPT 문항 합격에서 `easy_risk`·`distractor_valid` 를 뺀 값. 검증자 대비 축 대조는 V1 넷 그대로(`question_determinate`·`wrong_shown_corrected` 는 검증자 짝 축이 없어 보고만).
9. **첫 적용 — CPT 파일럿 qverify**(〔005219Z ① · 005443Z ③ 한 규칙으로 재산정〕 ㉡ 장부 D2-1170: qgen 후보 154 → 생성 단계 탈락 75 · qverify 가 받은 79 → 통과 42 · 검증 탈락 37 — 중복 32 · 유일성 4 · 맹검 불일치 1 · ㉠ 생성 단계 탈락 사유 수(승인 후보 산출 measure — 수만): `qg.no_new_entities` 46 · `qg.modality_kept` 15 · `qg.form_parse` 6 · `qg.answer_not_in_question` 5 · `qg.self_contained` 2 · `qg.span_in_chunk` 1): 층을 원천 갈래만으로(설계 범위) 어림 — ⓐ 통과 42 → 층마다 최소 5 · 작은 층 전수 → 약 25~30 ⓑ 검증 탈락 → 유일성 4·맹검 불일치 1(≤ 5 → 전수) 5 + 중복 32 → ⌈3.2⌉ 4(따로 보고) = 9 ⓒ 생성 단계 탈락 → no_new_entities ⌈4.6⌉ 5 · modality ⌈1.5⌉ 2 · answer_not_in_question 5(전수) · self_contained 2(전수) · span_in_chunk 1(전수) · form_parse 0(질문 없음 — 수만) = 15(지문 적중이 있으면 그만큼 뺌) · 합 약 49~54 · 반복 판독 30% 약 15~16 · 판정 약 64~70 → **세션 약 11~12 회**(6 문항씩) · Codex 호출 = 세션 수(read-only — GPU·끝점 없음). 순서: `qverify_cpt_pilot` 승인 → `pmodel run inspect_sheet_cpt_pilot`(레시피 배선 D2-1180 · 설정 `qa.gen.inspect`) → 조율자 세션(동시 ≤ 2 — 운영 규칙) → 판정 파일 목록을 설정 `qa.gen.inspect.cpt_pilot.judgements` 에 채우고 스위치 `import_ready` 를 켬 → `pmodel run inspect_import_cpt_pilot` → 보고(⑧ 지표 + 사전 등록 해석). 구현 전에는 같은 규칙으로 data-engineer 가 시트를 손으로 짓지 않음(결정적 명령이 정본 — 손 시트는 재현 불가).
   - **첫 적용 결과**(㉡ 장부 D2-1183 · 산출 `respgen/qgen-cpt-pilot-inspection/dbc14e175001`): 첫 판독 42 · 반복 13 · 결측 0 · 자기 일치 0.85 · 검증 통과층 18 가운데 8 이 판정자 기준 결함(language 5 · scope_kept 4 · answer_correct 2 …) · gpt-oss 양태 표지 6 모두 판정자 정상 · 범위 결함 4 를 검증자가 놓침 · 생성 단계 탈락 잘못 버림 가중 43%. 이 결과가 판 2 기준(35.4)·생성 단계 고침(35.27)의 재료다. 다음 판정은 확인 표본의 새 시트(35.30 ④).
10. **구현 회차 R-qg-insp**(tool-builder respgen — 크기 어림 1.5~2 실작업일): 명령 둘(`inspect-sheet` · `inspect-import`) · 타입 둘(`qgen_inspect_sheet` · `qgen_inspection` — types.toml) · 상수 `QG_INSPECT_AXES_V1` · 시작 전·사후 검사(⑥) · 지표 셈(⑧). **조율자·구현 몫**: `codex_role.sh` 역할 표에 `inspector = gpt-6.2-astra`(read-only 기본) · `.claude/agents/inspector.md`(맹검·축·인용 규칙 — ⑤ 를 옮김). 시험: 가짜 판정 파일 — 인용 없음·입력에 없는 인용 → 결측 · 세션 7 문항 → 거부 · 남는 insp_id → 거부 · 반복 판독 일치 셈 · 검증자 대비 칸 가중 · 운영 소비 역할 없음(타입이 어떤 [[consumes]] 에도 없음을 시험).
11. **호환 선언의 조건**(D2-1179 · §40.2 ⑩): 두 명령을 같은 도구 소스에 더하며 `[compat].commands` 에 `qgen`·`qverify`·`qanswer` 를 넣어 끝난 세 명령 단계가 「코드 판 변경」으로 낡지 않게 함(근거 = 직전 소스와 같은 fixture content_id — `tests/qg_compat_golden.py`) — **뒤 회차가 세 명령 가운데 하나라도 출력 규칙(산출 바이트·칸·measure)을 바꾸면 그 명령을 이 줄에서 빼거나 계약 판을 올린다**(그대로 두면 바뀐 규칙의 산출과 옛 산출이 같은 열쇠로 섞임). **〔R-qg-crit〕** 판 2 지침(35.27)·축 V2(⑤′)는 출력 규칙을 바꾸므로 규칙 판 파라미터로 가두고 판 1 경로 바이트를 골든으로 증명해 호환 줄을 지키며, 지금 줄에 없는 `inspect-sheet`·`inspect-import` 를 더한다(§35.29).

### 35.27 생성 단계 고침 `qg-gen-2` — 후보 없는 사실 구제 · 이름 조각 · 잘림 · 부적합 청크 · 자리 고르기 · 양태 표지(계약 문안 2026-12-05 R-qg-crit · 근거 [G]·[P]·[I] — 35.4 머리 약칭 · 사람 승인: 조율자 추천 「생성 단계 병목 고침을 기준표 재설계와 묶음」 「추천대로」)

> 적용: 파라미터 `gen_rule = qg-gen-2`(qgen) · `verify_rule = qv-2`(qverify)를 준 run 만(35.29). 주지 않은 run 은 판 1(35.6~35.13) 그대로. 아래 ①~⑥ 은 판 1 절의 해당 자리를 **덧붙여 고쳐 읽는** 규칙이다(판 1 문장은 지우지 않음 — 판 1 산출의 정본).
>
> 병목 셈 ㉡([G] — 개발 48 청크): 문답 0건 39 = 꼴 배정 0(유효 사실은 있으나 코드 후보가 없어 꼴을 못 받음) 14 · 생성 검사 전멸 9(대표 사유 `qg.no_new_entities` 6) · 출제 부적합 7(부칙 3 · 논문 방법 · 개별 사건) · 계획 잘림 4 · 빈 목록 3 · 보존 정책 미호출 2. 유효 사실 147 가운데 후보 없음(`cand=null`) 80 · KCI 14 전부 · 판례 24 중 23.

1. **계획이 지정한 원문 정답 구절로 꼴 배정 `plan-span-1`**(35.6 ②③ · 35.8 ① 덧붙임 — [G] 고칠 자리 ①):
   - 계획 사실 칸에 **`answer_quote`**(선택 — `cand` 가 null 일 때만 읽음): 정답이 될 원문 구절을 **그대로**(띄어쓰기까지).
   - **코드 확인**(어기면 그 사실만 빼고 사유 기록 — 다섯 사유는 **판 2 전용 상수 `qgplan.PLAN_REASONS_V2_ADD`** 에 둠 · 〔CR1〕 판 1 `PLAN_REASONS` 일곱은 바꾸지 않음: qgen 보고의 `facts_dropped` 가 `PLAN_REASONS` 전부를 0 채움으로 적어(㉠ qgrun) 판 1 튜플에 더하면 판 1 보고 바이트가 바뀜 → 판 2 run 의 `facts_dropped` 는 `PLAN_REASONS + PLAN_REASONS_V2_ADD` 로 0 채움, 판 1 run 은 지금 그대로 · 닫힌 목록 `qg_drop_reason`·`qv_drop_reason` 은 합집합 — 35.29 ⑤): ⓐ 청크 글(NFC · 공백 접기)에 **정확히 한 번** — 없음 `plan_span_not_in_chunk` · 두 번 이상 `plan_span_not_unique` ⓑ 길이 2 ~ 60 코드포인트(`QG_PLAN_SPAN_V1` — 판 1 `reverse_q` 구간 상한 60 과 같은 값 · 넘으면 `plan_span_too_long`) ⓒ 한 문장 안(`plan_span_cross_sentence`) ⓓ 계획 `scope` 문구와 겹치지 않음(`plan_span_in_scope` — `scope` 는 질문에 들어가므로 겹치면 답이 드러남) ⓔ 같은 청크 다른 사실과 같은 구간 아님(판 1 `plan_duplicate_span` 그대로). 통과하면 그 사실에 코드 후보 종류 **`plan_span`**(좌표 = 그 구절 · 근거 문장 = 그 구절을 담은 원문 문장)을 붙임 — 정답은 여전히 **코드가 원문 좌표로 고정**(35.9 ①).
   - **배정**: `plan_span` 사실은 CPT **`span_q` 만**(값 바꿈 꼴 `tf_fix`·`mcq4_v`·`apply_q`·`value_q` 는 같은 문서·같은 종류의 원문 값 표가 없어 배정하지 않음). `span_q` 정답 길이 상한은 `plan_span` 정답에 한해 60(판례 법리·논문 판단점은 30자를 넘는 구절이 많음 — [G] 판례 정의 자리). 맹검 대조 = 구간 포함 관계(35.11 ③ ⓐ 그대로). SFT 는 판 1 그대로(모델 정답 꼴이 이미 후보 없이 받음) · **RL 은 `plan_span` 을 쓰지 않음**(자유 구절의 `exact_match` 는 동치 표현 오거부가 커서 — 35.4.3 보상기 시험).
   - **법령·행정규칙 갈래의 `span_q`**(〔R-qg-crit-wire 판단 — 구현 §41.3 ③ 이 보고한 설정 사실〕): 판 1 꼴 표(`qa.gen.cpt.forms` — D2-0213 원천별 허용 표)는 법령·행정규칙에 `span_q` 가 없어 이 두 갈래의 `plan_span` 사실은 꼴을 받지 못한다(funnel `facts_no_form`). ㉠ 개발 승인 후보 산출의 사실 셈: 남긴 사실 가운데 코드 후보 없음 = 법령 11/26 · 행정규칙 8/24(합 19/50 — 대부분 절차 사실 12). **확인 run 에만 연다**: 확인 run 의 프로필 `qa.gen.rev2.cpt` = `qa.gen.cpt` 통째(YAML 병합 키 — 값 한 곳) + 법령·행정규칙 줄에 `span_q` 를 더한 것 · 개발 run 은 `qa.gen.cpt` 를 그대로 읽어 실행 열쇠 불변. 근거: 사람 결정 D2-1197 ②(도메인 지시학습에 법령·판례 문답 포함 — 「법령 갈래 span_q 부재를 판 2 배선에서 해결」)이 D2-0213 표의 법령 행을 넘어서는 새 방향이고, 이 고침은 판 2 고침 ①(후보 없는 사실 구제)을 같은 규칙으로 두 갈래에 넓히는 것이라 새 규칙이 아님(코드 변경 없음). **곁효과**: 정의·주체 코드 후보(`span_q` 의 후보 종류 — 35.7)가 있는 법령 사실도 `span_q` 를 받을 수 있어 법령 갈래의 꼴 분포가 바뀜 → 귀속은 원천 × 꼴 셈으로 따로(35.30 ⑤ ⑫). 이 확대는 「바꾼 것 하나」 예외 묶음(35.30 ⑥)에 하나를 더하는 것이므로 **확인 표본을 뽑기 전에** 조율자가 장부에 사전 등록 추가로 적는다(표본 규칙·층·씨앗은 바뀌지 않음 — 확인 청크 표본에는 영향 없음). SFT 경로의 법령·판례 포함(D2-1197 ②)은 이 설정과 무관(SFT 프로필 꼴은 원천별 표가 아니고 `plan_span` 은 CPT 만) — SFT 파일럿을 판 2 로 지을 때 원천별 수로 따로 확인.
   - **사실 종류 `QG_FACT_KINDS_V2`** = V1 + **`claim`**(논문·교재 저자의 주장·해석 — 근거 문장에 「본다·주장한다·제안한다·생각된다」 같은 주장 표지가 있음). 계획 프롬프트 `QG_PROMPT_V2`(판 1 사본 + 아래 규칙 — sha 를 산출 머리에): 판례 법리는 `holding`(판결요지·법리 결론만 — 개별 사건 사실관계·감정 의견은 고르지 않음) · KCI·교재의 저자 해석은 `claim`(확정 법리처럼 쓰지 않음).
   - **출처 표지 `qg.source_attributed`**(새 코드 검사 — `holding`·`claim` 사실의 후보만): `holding` 질문은 법원 이름(청크 메타 `src.법원명`)과 「판례·판결·판시」 가운데 하나 · `claim` 질문은 출처 표지 닫힌 목록 `QG_ATTRIB_V1`(「…에 관한 연구는」 「…라는 견해에 따르면」 「…논문은 …라고 본다」 꼴 — 지시어 「이 글」 「위 논문」 은 판 1 `qg.self_contained` 가 그대로 막음) 가운데 하나를 담음. **거름 권한 = 경로로 가름**(〔리뷰 020340Z ② · CR4〕 35.4 끝 예외): ⓐ 코드 후보 종류가 **`plan_span`** 인 후보(판 2 가 새로 여는 길 — 지킬 수율이 없고, 막으려는 결함 「저자 해석·개별 판시를 확정 법리로 학습」이 [G] 가 적은 이 길의 주 위험) = **처음부터 탈락**(사유 `qg.source_attributed`) ⓑ 그 밖(기존 코드 후보가 있던 `holding`·`claim` 사실의 후보) = **보고만**(후보 `checks` 칸에 fail 로 남고 탈락하지 않음 — 승격은 35.10 절차, 승격하면 새 검사 규칙 판). 권한은 **계약 규칙**(설정 목록 밖 — 판 1 파일럿이 덩이째 읽는 `qa.gen.checks_report_only` 를 바꾸면 끝난 단계가 낡으므로 목록에 넣지 않음). 검사 이름은 판 2 전용 상수 `qgcheck.QG_CHECK_IDS_V2_ADD`(판 1 `QG_CHECK_IDS` 는 후보마다 `checks` 칸 전부를 적고 사후 검사가 그 집합을 대조하므로(㉠ qgrun) 판 1 튜플에 더하면 판 1 후보 바이트가 바뀜 — 35.29 ⑤). 셈 = funnel `source_attributed`(35.28 ④).
2. **이름 조각·조문 인정 · 답 노출 가림 `qg-check-2`**(35.10 덧붙임 — [G] 고칠 자리 ② · [I] 생성 탈락 잘못 버림 가중 43%):
   - `qg.no_new_entities`: 알려진 이름 = **그 문서 자기 메타의 정식 명칭**(법령 `src.법령명_한글`·`법령명약칭` · 행정규칙 `src.행정규칙명` · 판례 `src.사건명`·`법원명`·`참조조문` 의 법령 이름) — 출력에서 잡힌 법령 이름 후보가 **공백·가운뎃점을 지운 그 정식 명칭의 부분 문자열(2자 이상)** 이면 새 개체가 아님(「운영규칙」 「시행규칙」 처럼 정식 명칭에서 잘린 조각 — [G] 표본 3/3 과잉). 조문은 청크 글의 조 머리와 메타 `참조조문` 에 있는 표기(정규화 `제N조(의M)?(제N항)?(제N호)?`)면 새 조문 아님. **다른 문서 이름은 판 1 그대로 새 개체**(위험 [G] 「다른 법령명·조문을 놓침」 을 자기 문서 이름에만 가둠).
   - `qg.answer_not_in_question`: 질문·사안 글에서 **알려진 이름이 나온 구간을 가린 뒤** 정답 문자열을 찾음 — 정답이 정식 명칭 안에만 나오면 통과(예: 정답 「경찰관」 이 규정 이름 안에만 — [G] #39 · [I] 2/5 정상). 통과해도 그 문항은 자리 고르기에서 「답 노출」로 셈(⑤ — 탈락 아님).
   - 검사 이름은 판 1 과 같음(규칙만 `qg-check-2` — 탈락 사유 칸 이름 불변).
3. **잘림 줄이기 `qg-think-2`**(35.6 ② · 35.8 ② 덧붙임 — [G] 고칠 자리 ②): 첫 시도는 판 1 그대로 **생각 켬**. 그 호출이 `qg.truncated`(출력 상한 `think_max_new` 에서 잘림)이면 **재시도 한 번을 생각 끔으로**(보이는 JSON 상한 = 같은 `think_max_new` — 새 설정 값 없음). 계획·생성 둘 다. 형식 실패·빈 응답의 재시도(판 1)는 그대로 생각 켬. 〔R-qg-crit-wire 정렬 — 구현 §41.2 ①〕 호출 장부 칸 **`think_mode ∈ on | off_retry`**(장부의 `think` 칸은 이미 생각 글 목록이라 이름을 가름) · 후보 기록 `gen.think ∈ on | off_retry`(판 2 run 만 — 어느 호출에서 나온 후보인가).
   - **고른 까닭**(설계 범위 · 〔CR7〕 근거 보정): ㉡ [G] — 계획 첫 시도가 잘린 청크 6 가운데 판 1 의 **생각 켬 재시도가 2 를 살렸고**(#20·#35) 4 는 두 시도 모두 4,096 에서 잘림(호출의 대부분이 생각 토큰) · 생성 형식 실패 6 은 모두 최종 호출이 잘림. 켬 재시도의 회복(2/6)은 0 이 아니지만 남은 4 는 같은 상한에서 되풀이됐고, 생각 끔 31B 는 같은 엔진에서 보이는 출력이 안정적이었음(㉡ D2-1184 — 과제는 다른 재작성이지만 생각 끔 179/200 적용 · 생각 켬 0/200). 끔 재시도가 켬 재시도보다 낫다는 것은 **가정**이며 확인 표본에서 잰다: funnel `retry_think_off`(재시도 수 · 재시도로 JSON 을 얻은 수)와 qverify 판 2 칸 `accepted_from_think_off`(그 가운데 검증까지 통과한 수 — 〔리뷰 020340Z 「빠진 것」〕)를 판 1 기준(켬 재시도 2/6)과 나란히 보고(표본이 작아 판정하지 않음 — 다음 회차 재료).
   - **잘림과 형식 실패가 겹칠 때**(〔CR7〕): 한 호출의 재시도 갈래는 **잘림이 먼저** — 출력이 상한에서 끝났으면(`qg.truncated` · 계획은 `plan_truncated`) 형식 실패(`qg.form_parse`)·빈 응답(`qg.empty`)이 함께 있어도 재시도는 **생각 끔** 한 번. 잘리지 않은 형식 실패·빈 응답·생각 누출만 생각 켬 재시도(판 1 그대로). 재시도는 여전히 1회(35.10 머리)이고, 재시도 뒤 다시 실패하면 탈락 사유를 고르는 순서는 판 1 그대로. **기각한 대안**: ⓐ 생각 예산 늘림 — 엔진 문맥(`sft.selfrw.teacher_max_model_len`)과 청크 길이에 묶이고 생각이 길어지는 원인을 고치지 못함 ⓑ 계획 전부 생각 끔 — 잘리지 않은 44 청크의 계획까지 바꿔 한 회차에 바뀌는 것이 늘어남(교훈 10) ⓒ 켬 재시도 뒤 셋째 시도를 생각 끔 — 재시도 1회 규칙(35.10 머리)을 넘고 호출 수가 늘어남.
4. **출제 부적합 청크 줄이기**(35.6 ② · 35.17 ① 덧붙임 — [G] 고칠 자리 ③):
   - **부칙**: chunk `sample` 이 **뽑기 전에** 부칙 조각(`doc_kind ∈ {law_addenda, admrul_addenda}` — qgen `ADDENDA_DOC_KINDS` 와 같은 값)을 자격에서 뺌 — 새 파라미터 `exclude_doc_kinds`(준 run 만 — 설계 `docs/design/generation-common.md` §G2.3 ⑥). qgen 의 부칙 건너뜀(판 1 `chunks_skipped.addenda`)은 그대로 둠(두 겹 — 표본 자리를 부칙이 먹지 않게).
   - **KCI 방법론·개별 사건 구간**: KCI 청크 메타에는 절 정보가 없어 ㉠(`chunk`·`doc_role`·`render`·`source_doc_id` 뿐 — 개발 표본 산출에서 확인) 표본 단계에서 가를 수 없음 → **계획 단계에서** 빈 계획의 사유 코드를 냄: `empty_reason ∈ QG_EMPTY_REASONS_V1 = {method(연구 방법·표본·변수·코딩 절차), case_facts(개별 사건 사실관계·감정 의견·개별 계약 조건), stats(통계표·사례 목록), toc(목차·서식), other}` — 빈 계획 허용(판 1)은 그대로, 사유는 포괄률 분모에서 「출제 사실 없는 청크」를 가르는 재료(35.28). 프롬프트 「고르지 않는 것」(35.6 ②)에 「연구 방법·코딩 절차」를 더함. **표본 단계 후순위는 이 회차에 하지 않음**(설계 범위 — 사유 코드가 쌓인 뒤 다음 표본 규칙의 재료).
5. **자리 고르기 `qv-pick-2`**(35.13 ④ 바꿈 — [P] 결산보고 짝 · D2-1176 제안): 자리마다 남은 후보 가운데 하나를 고르는 순서 = 정답 확정성(맹검 2 일치 > `blind_split`) → **답 비노출** → 꼴 다양화 기여 → id. **답 노출** = 정답의 2자 이상 어절(NFC · 공백 나눔 · 조사 떼지 않음) 가운데 질문·사안 글(정식 명칭 구간 포함)에 나오는 몫 — 작은 쪽 먼저. 진술·보기에 앵커가 들어가는 꼴(`tf_fix`·O/X·4지)은 이 순위를 쓰지 않음(늘 같은 몫). 탈락 규칙·중복 문턱(`qv-dedup-1`)은 그대로. 고른 후보의 노출 몫을 기록(`meta.gen.pick.exposure`).
6. **자동 양태 표지는 보고만 유지**(35.10 거름 권한 표 · [I]): gpt-oss 축 질문 `qv.axis.modality_same` 은 `checks_report_only` 에 남김 — 판정자 기준 표지 6 모두 정상(정밀도 0 < 0.5 — 승격 조건 미달) · `qv.axis.scope_narrow` 도 보고만(판정자 범위 결함 4 를 하나도 잡지 못함 — 재현율 0). 생성 단계 코드 검사 `qg.modality_kept`(판 1 부터 탈락 권한 — 운영된 사본 규칙)는 그대로 탈락: [G] 표본 2/2 정당 · [I] 표본 2 가운데 1 정상 — 표본이 작아 판단을 미루고 확인 표본의 층 ⓒ 로 다시 잼(35.30).

### 35.28 포괄률 지표 — 출제 가능 사실 가운데 문답으로 남은 몫(계약 문안 2026-12-05 R-qg-crit · 리뷰 013648Z 「빠진 것」 · [R] 「포괄성의 분모」)

1. **출제 가능 사실**: 청크만 보고 닫힌책으로 물을 수 있는 경찰 실무·법리 판단점(35.6 ② 「고르지 않는 것」 밖 · 저자 주장은 출처를 밝혀 물을 때만). 부칙·보존 단위 조각·`prompt_too_long` 청크는 분모 밖(따로 셈).
2. **분모 셋 — 이름을 갈라 한 칸에 섞지 않음**:

| 분모 | 무엇 | 한계 | 자리 |
|---|---|---|---|
| ⓐ 계획 분모 `facts_planned`(판 1 칸 이름 그대로 — ④ 대응표) | 31B 계획이 고르고 코드 확인을 지난 사실 | 계획이 놓친 사실은 분모에서 빠짐(몫을 크게 보이게 함) | measure `respgen.qverify.coverage` 판 2 칸 |
| ⓑ 판정자 분모 `eligible` | inspector 청크 판독 ⓚ1(청크 글만 본 세션 — 35.26 ②′·⑤′)이 적고 **채택 문항을 보기 전에 고정한** 출제 가능 사실 | 개발 진단 전용 · 판정자 한 계열 · ⓚ1 이 놓친 사실은 빠짐(채택 문항이 끌어올린 사실은 ⓚ2 가 목록을 고치지 못해 섞이지 않음) | `inspection.json` `coverage` |
| ⓒ 사람 어림 분모 | D2-1178 — 개발 48 청크의 KCI 14 · 판례 9(한 사람의 첫 추정) | 개발 표본 KCI·판례에만 있음 · 확인 표본에는 없음 | 보고의 참고 줄(합격률 분모로 쓰지 않음) |

3. **분자**: 채택 문항이 닿은 사실 수 — ⓐ 는 qverify 채택 문항의 사실 id · ⓑ 는 ⓚ2 가 채택 문항에 대응시킨 ⓚ1 사실 번호(서로 다른 번호 수 — `none` 은 분자 밖, 따로 셈).
4. **measure**(판 2 run 만 — 판 1 칸은 그대로 · 새 measure 이름을 만들지 않고 기존 이름의 하위 칸으로):
   - `respgen.qverify.coverage` 판 2 = **판 1 네 칸(`facts_planned`·`facts_touched`·`touched_share`·`forms_per_fact`)을 이름·뜻 그대로 두고**(〔CR5〕 같은 양에 새 이름을 만들지 않음) 하위 칸을 더함: `rule: "qv-cov-2"` · `by_source{<원천>: {chunks, chunks_skipped{addenda, held, prompt_too_long}, chunks_no_fact{<empty_reason>: n}, facts_planned, facts_cand_null, facts_plan_span, facts_assigned(꼴을 받은 사실), facts_with_candidates(코드 검사를 지난 후보가 있는 사실), facts_touched, touched_share}}` · `accepted_from_think_off{plan, gen}`(채택 문항 가운데 생각 끔 재시도 호출에서 나온 수 — 35.27 ③). 원천 합 = 판 1 칸.
   - **칸 대응표**(〔CR5〕 — 같은 양은 한 이름): 계획 사실 전부 = qgen `counts.facts.planned` · **코드 확인을 지난 사실(ⓐ 분모)** = qgen `counts.facts.kept` = qverify `coverage.facts_planned`(이름이 엇갈리지만 판 1 칸이라 바꾸지 않음 — 판 2 새 칸은 qgen 쪽에서 `kept`, qverify 쪽에서 `facts_planned` 를 그대로 씀) · 채택 문항이 닿은 사실(ⓐ 분자) = `coverage.facts_touched` · 몫 = `coverage.touched_share`. 판 2 문안에 있던 `facts_valid`·`facts_accepted`·`share` 는 쓰지 않음.
   - `respgen.qgen.counts.funnel`(qgen 판 2 — 어느 고침이 무엇을 바꿨나를 단계 셈으로 귀속): `{facts{kept, cand_null, plan_span{ok, rejected{<사유>: n}}, by_kind{holding, claim}}, facts_no_form, entity_masked{name_fragment, article}, answer_masked_by_name, source_attributed{plan_span{checked, dropped}, existing{checked, failed_report_only}}(〔리뷰 020340Z ② · CR4〕 경로별 — 기존 경로 fail 은 탈락이 아님), retry_think_off{plan, gen, json_ok_plan, json_ok_gen}(재시도 수 · 재시도로 JSON 을 얻은 수), empty_reason{<코드>: n}}`.
   - `inspection.json` `coverage`(inspect-import 판 2): `{by_source{<원천>: {chunks, chunks_missing(ⓚ1·ⓚ2 결측 청크), eligible(ⓚ1 사실 수), covered(ⓚ2 가 대응시킨 서로 다른 사실 수), share, items_unmapped(`none` 대응 문항 수)}}, all{…}}`.
5. **보고 꼴**: 원천별 한 줄 — 청크 수 · 출제 사실 없는 청크(사유별) · ⓐ 분모·분자·몫 · ⓑ 분모·분자·몫 · (개발 표본만) ⓒ 참고값. **목표값은 두지 않음** — 확인 표본 결과를 본 뒤 Q2-281 과 함께 묻고, 그때 정한 목표는 **다음 독립 표본부터** 적용한다(확인 표본에 거꾸로 걸지 않음 · 〔리뷰 020340Z 「빠진 것」〕). 포괄률은 생성 단계 진단이며 학습 효과의 판정은 35.17 ⑤ 의 학습 뒤 대조(공식 지시 모델 대비 개발 기출 · 감시 넷 — 같은 자료·학습 예산·생성 채점)가 한다.

### 35.29 호환 · 판 — 출력 규칙이 바뀌는 명령(§35.26 ⑪ 조건 · 계약 문안 2026-12-05 R-qg-crit)

1. **출력 규칙이 바뀌는 명령**: `qgen`(35.27 ①~④ — 계획·배정·검사·재시도·measure 칸) · `qverify`(⑤ 자리 고르기 · `coverage` 판 2 칸) · `inspect-sheet`(축 V2 · 쌍·청크·탐침 항목 · 세션 꼴) · `inspect-import`(축 V2 · 하위 코드 · 탐침 실행 · `coverage`) · chunk `sample`(`exclude_doc_kinds` · `exclude_chunks`). **바뀌지 않는 명령**: `qanswer` · `rewrite`·`selfgen`·`selfrw` · chunk `split`.
2. **처리 — 규칙 판 파라미터로 가둠**(selfrw `mode` 선례 §26.2 · mix 판 11~16 선례): 새 파라미터 `gen_rule`(qgen — `qg-gen-1` | `qg-gen-2`) · `verify_rule`(qverify — `qv-1` | `qv-2`) · `axes_rule`(inspect-sheet·inspect-import — `qg-insp-1` | `qg-insp-2`) · chunk `sample` 의 `exclude_doc_kinds`·역할 `exclude_chunks` 는 **준 run 에만** 새 규칙이고, 주지 않으면 resolved params 본문에서 칸이 빠져 판 1 바이트 그대로. 증거 = 가짜 엔진 골든(구현 직전 HEAD 를 `git archive` 한 소스와 같은 fixture content_id — `tests/qg_compat_golden.py` 를 넓힘 · inspect 두 명령 골든 · chunk sample 골든) + 음성 대조. 그러면:
   - `qgen`·`qverify`·`qanswer` 는 respgen `[compat].commands` 에 **그대로** 둠(판 1 경로 바이트 같음이 증거).
   - `inspect-sheet`·`inspect-import` 는 지금 그 줄에 **없음** ㉠(tool.toml `commands = ["rewrite", "selfgen", "selfrw", "qgen", "qverify", "qanswer"]`) → 이 회차 소스 변경으로 승인된 `inspect_sheet_cpt_pilot`·`inspect_import_cpt_pilot` 이 「코드 판 변경」으로 낡으므로 **두 명령을 줄에 더함**(같은 골든 증거).
   - chunk `[compat].commands = ["split"]` ㉠ → **`["split", "sample"]`**(승인된 `chunk_qgen_pilot` 이 낡지 않게 · sample 골든).
3. **골든이 같지 않으면**(판 1 경로 바이트가 바뀌면) 그 명령을 줄에서 **빼고** respgen `contract_version` 5 → 6(chunk 는 판 올림) — 그때 끝난 파일럿 단계가 낡음으로 보이며 완료 조건 「낡음 0」에 걸리므로 조율자가 장부에 적고 사람에게 알림. 피해야 할 경로이며 구현 회차의 커밋 조건은 위 ② 이다.
4. 계약 판: respgen 5 · chunk 그대로(판 안 보강 — 새 파라미터를 준 run 만 새 규칙).
5. **판 1 바이트를 지키는 상수 규칙**(〔CR1〕 ㉠ 코드 확인 — 판 1 run 이 「전부 나열·0 채움」 으로 적는 칸은 판 1 튜플 그대로, 판 2 의 더함은 별도 상수 · **칸의 키 집합은 규칙 판으로 고름**):
   - `qgplan.PLAN_REASONS`(일곱 — qgen 보고 `facts_dropped` 가 전부를 0 채움 · `QG_DROP_REASONS_V1` 에 펼쳐짐) 불변 → 판 2 더함 `PLAN_REASONS_V2_ADD`(`plan_span_*` 다섯).
   - `qgcheck.QG_CHECK_IDS`(후보마다 `checks` 칸 전부 · 사후 검사가 집합 대조) 불변 → 판 2 더함 `QG_CHECK_IDS_V2_ADD`(`qg.source_attributed`).
   - `qgcheck.QG_DROP_REASONS_V1`·`qvrun.QV_DROP_REASONS_V1` 불변(사후 검사 허용 집합 — 판 1 run 은 이것) → 판 2 run 의 허용 집합 = V1 + 판 2 더함.
   - `qgforms.RULES`(qgen 보고 `rule_versions` · `QG_CONST_VERSIONS.rules`) 불변 → 판 2 `RULES_V2`(판 1 여섯 가운데 `qg-gen-1`·`qg-check-1` 자리를 `qg-gen-2`·`qg-check-2` 로 바꾸고 `qg-think-2`·`plan-span-1` 을 더한 판 2 run 전용 목록 · qverify 는 `qv-pick-2`·`qv-cov-2`).
   - qgen 보고 `chunks_skipped`·`slots_skipped` 의 고정 키 튜플 불변 — 판 2 의 새 셈은 새 하위 칸(`funnel` · `coverage` 판 2 칸 · `inspection.json` 판 2 칸)에만.
   - **types.toml 닫힌 목록** `qg_drop_reason`·`qv_drop_reason` = 판 1 목록 뒤에 판 2 더함(`plan_span_*` 다섯 · `qg.source_attributed`)을 이어 붙인 **합집합**(판 1 기록도 판 2 기록도 통과) — 생산자 대조 시험은 합집합 튜플과 순서를 대조. record 문자열·닫힌 목록 수정은 **구현 회차 R-qg-crit 몫**(test-engineer 와 한 커밋 — 이 문안 회차는 types.toml 을 고치지 않음).
   - 증거: ② 의 골든이 판 1 run 의 qgen·qverify 보고·후보 바이트 같음을 보임(이 다섯 상수가 그대로임을 함께 증명). 규칙 상수 판 사전 `QG_CONST_VERSIONS` 에 `qg-gen-2`·`qg-check-2`·`qg-think-2`·`plan-span-1`·`qv-pick-2`·`qv-cov-2`·`QG_FACT_KINDS_V2`·`QG_PROMPT_V2`(sha)·`QG_ATTRIB_V1`·`QG_EMPTY_REASONS_V1`·`QG_PLAN_SPAN_V1`·`QG_INSPECT_AXES_V2` 를 더함(판 2 run 의 열쇠에만 듦).

### 35.30 재측정 계획 — 확인(보류) 표본 한 번(계약 문안 2026-12-05 R-qg-crit · 교훈 10 · 35.17 ①ⓒ)

1. 구현 회차 R-qg-crit 커밋(35.31) — 시험·골든·`pmodel status` 전후 낡음 0.
2. **확인 표본** `chunk_qgen_confirm`(〔R-qg-crit-wire〕 레시피 실단계 — research 흐름 등록 · 제외 입력 = 개발 산출 판 고정 `qgen-pilot-chunks@v1`(지금 `approved` 와 같은 content_id `22cc3ada…`) ㉠): 같은 원천 판(`@v3`) · **개발 표본 48 청크 id 제외**(역할 `exclude_chunks` ← `art://chunk/qgen-pilot-chunks@v1`) · **부칙 제외**(`exclude_doc_kinds`) · 층 여섯 × `qa.gen.confirm.chunks_per_stratum` · 씨앗 `qa.gen.confirm.seed`(둘 다 개발 결과를 보기 전에 고정한 값 그대로) · 실행 전 두 묶음 청크 id 겹침 0(data-engineer). **같은 청크 재사용 금지**. `exclude_chunks` 는 **제어 입력**(〔CR10〕 권리를 옮기지 않음 · 산출의 부모 아님 — 조각 id 집합만 읽고 글을 산출로 흘리지 않음 · content_id 는 실행 열쇠와 머리 입력 목록에 남음 · 권리·노출은 `chunks` 역할의 원천에서만 옴 — 설계 generation-common §G2.3 ⑥ ⓐ).
   - **사전 고정 규칙의 예외 하나**(〔CR3〕): `qa.gen.confirm` 은 「개발 결과를 보기 전에 고정 — 바꾸면 무효」인데 부칙 제외(`exclude_doc_kinds`)는 개발 결과를 본 뒤 더한다. 예외로 두는 근거 = 기존 출제 제외 규칙(D2-0496 — qgen 이 부칙 청크를 이미 건너뜀 · ㉠ 개발 승인 후보 산출 `respgen.qgen.counts.chunks_skipped.addenda` 3)을 표본 단계로 앞당겨, 부칙 자리를 출제 가능한 청크가 채울 뿐 층·몫·씨앗·청크 수(`confirm` 두 값)는 바꾸지 않음. 조율자가 확인 표본을 뽑기 **전에** 장부 행에 「사전 고정 규칙의 예외」로 적는다.
   - **0건 청크 몫의 분모 — 확인 표본을 뽑기 전 사전 등록**(〔CR3〕 두 분모를 이름 갈라 나란히, 한 칸에 섞지 않음): ⓐ **주 분모** = 표본 청크 − 부칙 조각 청크 · 분자 = 그 안에서 채택 0 인 청크. 개발 쪽도 같은 분모로 다시 셈 — 48 − 3 = 45 · 분자 39 − 3 = 36 → **0.80**(㉡ 39 = D2-1178 · ㉠ 부칙 3 = 위 measure, 부칙 청크는 후보가 없어 39 안에 듦) ⓑ **보조 분모** = measure `respgen.qverify.yield.per_chunk.chunks`(후보·사실이 있던 청크) — 개발 32 · `zero_share` 0.71875(㉠ 승인 qverify 산출). 보존 건너뜀·`prompt_too_long` 청크는 두 분모 모두 안에 두고 따로 셈(확인 표본도 같은 규칙).
3. `qgen_cpt_confirm`(`gen_rule: qg-gen-2` · 엔진 8 — 35.21 파일럿 정본 구성) → 승인(품질 진단 — 투입 승인 아님) → `qverify_cpt_confirm`(`verify_rule: qv-2`) → 승인.
4. **inspector 새 표본 — 순서 고정**(〔리뷰 020340Z ④ · CR3〕): ⓐ **Q2-278 사람 결정**(층 비율) → ⓑ 그 값을 **확인 전용 설정 잎** `qa.gen.inspect.cpt_confirm.{seed, accepted_share, dropped_share, min_per_stratum, repeat_share, strata_by}` 에 기록(개발 시트가 읽는 `qa.gen.inspect.*` 잎은 그대로 — 승인된 개발 시트·판정(D2-1181·1183)의 실행 열쇠 보존 · 사람이 다른 비율을 골라도 개발 단계가 낡지 않음) → ⓒ `inspect_sheet_cpt_confirm`(`axes_rule: qg-insp-2` · 쌍 층·청크 층 — 35.26 ②′) → ⓓ 세션(동시 ≤ 2 · 〔R-qg-crit-wire — 구현 §41.3 ⓓ 판독 순서〕 청크 층은 사실 목록 세션(ⓚ1 `chunk_facts`)의 판정 파일이 `work/inspect/<확인 시트 id 앞 12>/` 에 **모두** 모인 뒤에만 대응 세션(ⓚ2 `chunk_map`)을 띄움 · 반입 뒤 `inspection.json` `map_reread.sessions` 가 비어 있지 않으면 **그 ⓚ2 세션만** 다시 띄우고 판정 목록의 그 줄(path·sha)을 바꿔 다시 반입 — 다른 세션은 다시 띄우지 않음) → ⓔ 판정 목록을 `qa.gen.inspect.cpt_confirm.judgements` 에 채움 → ⓕ `inspect_import_cpt_confirm`. **결정 전에는 확인 시트를 뽑지 않는다.** **개발 표본을 판 2 축으로 다시 판정하지 않음**(같은 자료로 고친 개선을 같은 표본에서 재지 않음 — 35.26 ⑧).
   - **입력 계보**(〔리뷰 020340Z ③〕): 시트의 네 입력은 모두 **확인 산출** — `target` ← 확인 qverify 채택 산출 · `verify_report` ← 같은 실행의 `qv_report` · `cands` ← 확인 qgen 후보 · `chunks` ← 확인 청크 표본(레시피 주석 초안에 이름까지) · 반입의 `sheet` ← 확인 시트 산출. 시트를 짓기 **전에** 시작 전 검사 `inputs.target_link`(qverify 머리의 `cands.content_id` = `cands` · `qv_report` 의 `records_content_id` = `target` · `parent_content_id` = `cands` — ㉠ 구현 확인)와 `inputs.chunks_same`(`chunks` = 후보 머리의 청크 입력)이 같은 실행 계보인지 대조하고, 어긋나면 시트를 짓지 않음. 지문 목록 `leak_list` 는 기존 정본(`eval-leak-fingerprints-v1@v1` — 다섯 평가 몫) 그대로.
   - **세션 예산 어림**(〔리뷰 020340Z 「비용」〕 — 설계 어림, 실측 아님 · 종류별로 따로): 문항 첫 판독 약 25~50(확인 청크 24 · 판 2 수율 미지 — 개발 첫 판독 42 기준) → 5~9 세션 · 반복 판독 30%(최소 6) → 2~3 세션 · 쌍(채택 같은 사실 ≤ 30 + 중복 탈락 쌍) → 3~6 세션 · 청크 ⓚ1 ≤ 12 + ⓚ2 ≤ 12 → ≤ 24 세션 · 탐침 0(CPT). **합 약 34~42 세션**(종전 「11~12 회」는 개발 문항 판독분만이었음) — 동시 ≤ 2 로 약 17~21 차례. 실제 수는 `inspection.json` `sessions`(35.26 ⑥)로 보고.
5. **보고**(사전 등록 — 값 보기 전 고정): ① 깔때기 단계 셈(`respgen.qgen.counts.funnel` — 고침 여섯의 귀속) ② 원천별 포괄률(분모 셋 — 35.28) ③ 0건 청크 몫 · 청크당 채택 p50·p90 ④ inspector 판 2: 축별 결함·자기 일치·검증자 대비·언어 하위 코드 분포·쌍 분류 분포 ⑤ `qg.scope_kept` 정밀도(승격 재료 — 35.10) ⑥ `qg.modality_kept` 층 ⓒ 잘못 버림 ⑦ 비용 단가(35.17 ⑤) ⑧ 생각 끔 재시도 — 재시도 수 · JSON 을 얻은 수 · 그 가운데 검증 통과 수(판 1 켬 재시도 2/6 과 나란히 — 35.27 ③) ⑨ 출처 검사 — `plan_span` 경로에서 버린 수와 층 ⓒ 표본 가운데 inspector 합격(잘못 버린 유효 문항) · 기존 경로 보고만 fail 수 · inspector `closed_book_named` 하위 코드 `A1`·`A2` 분포(〔리뷰 020340Z ②〕) ⑩ 0건 청크 몫 — 주·보조 분모 둘(위 ②) ⑪ 판독 비용(종류별 세션 수) ⑫ 〔R-qg-crit-wire〕 법령·행정규칙 `span_q` 확대(35.27 ① 「배정」 끝)의 귀속 — 원천별 `coverage.by_source` 의 `facts_plan_span`·`facts_assigned`·`facts_touched`(법령·행정규칙) · 법령·행정규칙 채택 문항의 꼴 분포(`span_q` 가운데 `plan_span` 후보와 기존 코드 후보를 갈라 셈 — 곁효과 몫) · 개발 표본 기준값(법령·행정규칙 후보 없는 사실 19/50)과 나란히(판정하지 않음).
6. **「바꾼 것 하나」 규칙의 예외**(35.17 ④): 사람 승인(장부 D2-1185 — 조율자 추천 「추천대로」)으로 생성 단계 고침 여섯과 기준표를 한 회차에 묶음 → 고침별 효과는 **깔때기 단계 셈으로만 귀속**하고(각 고침이 서로 다른 단계에서 작동하므로 셈이 갈림) 품질 「개선」 주장은 하지 않음(확인 표본은 문항 150 미만 — 35.16 ⑤ 「차이 미확정」).
7. 확인 결과를 본 뒤 사람 결정: Q2-280(감사 분자) · Q2-281(CPT 다양성 기준 — 정한 목표는 다음 독립 표본부터, 35.28 ⑤) · Q2-273 물음 1(학습 효과 파일럿 허가). 〔리뷰 020340Z ④〕 Q2-278 은 결과 **전** 결정이라 이 목록에 없음(④ ⓐ). SFT·RL 파일럿은 판 2 기준으로 처음부터 짓는다(RL 보상기 탐침은 trainset `exam_rl` 렌더 정본이 생긴 뒤). 〔QG-attr 회차〕 판 3 후보 `qg-gen-3`(35.32 — 출처 특정)이 채택되면 「판 3 기준」으로 읽음(35.32 ⑦).

### 35.31 구현 회차 R-qg-crit — 범위(tool-builder respgen·chunk · 시험 test-engineer 분리 · 어림 2~3 실작업일)

- **respgen**: `qgplan`(`answer_quote`·`plan_span` 코드 확인 다섯 사유 · `claim` 종류 · `empty_reason` · `QG_PROMPT_V2` 사본 sha) · `qgforms`(`plan_span` → `span_q` · 정답 상한 60) · `qgcheck`(`qg-check-2` — 자기 문서 이름 조각·조문 인정 · 이름 구간 가린 답 노출 · 새 `qg.source_attributed` — 판 2 상수 `QG_CHECK_IDS_V2_ADD` · 경로별 권한(35.27 ①)) · `qgrun`(잘림 → 생각 끔 재시도 · 잘림+형식 실패 겹침은 끔 재시도 · `counts.funnel` · 판 1 고정 튜플·`rule_versions` 는 규칙 판별로 — 35.29 ⑤) · `qvrun`(`qv-pick-2` · `coverage` 판 2 칸 — 판 1 칸 이름 그대로 · `accepted_from_think_off` · `meta.gen.pick.exposure`) · `insp`(`QG_INSPECT_AXES_V2`·`AXIS_TEXT_V2` · 쌍·청크(ⓚ1·ⓚ2 두 세션 — ⓚ2 지시서는 ⓚ1 판정 파일 경로를 가리킴)·탐침 항목 · 하위 코드(`L2`·`L3` · `N`·`A1`·`A2` · `option_cue`·`common_sense`) · 세션 종류 · `coverage` · 판 2 칸(35.26 ⑥)) · `params`(`gen_rule`·`verify_rule`·`axes_rule` — 주지 않으면 본문에서 빠짐) · tool.toml(`[compat].commands` 에 inspect 둘 더함) · types.toml 닫힌 목록 `qg_drop_reason`·`qv_drop_reason` = 판 1 목록 + 판 2 더함(`plan_span_*` 다섯 · `qg.source_attributed`)의 **합집합**(〔CR1〕 판 1 상수 `PLAN_REASONS`·`QG_CHECK_IDS`·`QG_DROP_REASONS_V1`·`QV_DROP_REASONS_V1`·`RULES` 는 바꾸지 않음 — 생산자 대조는 판 1 튜플 뒤에 판 2 더함 튜플을 이은 것 · 35.29 ⑤) · types.toml(`qgen_inspect_sheet`·`qgen_inspection` record 문자열 — 쌍·청크·탐침 항목 꼴 · 시험 오라클이 파싱하므로 test-engineer 와 한 커밋). **RL 탐침 실행**(inspect-import 가 운영 보상 함수 사본을 호출 — 정본 `pmodel-verify`, 35.4.3)은 객관식 `mcq-2`(vf-5 — rl 회차 몫)와 trainset `exam_rl` 렌더 정본이 생긴 뒤 — 이 회차는 축·출력 꼴·사본 자리만(실행 전 반입은 `probes.not_run`).
- **chunk**: `sample` 에 소비 역할 `exclude_chunks`(source_chunks — 선택) · 파라미터 `exclude_doc_kinds`(선택) · measure `chunk.pilot_sample` 하위 칸 `excluded{chunks, doc_kinds}`(준 run 만) · `[compat].commands = ["split", "sample"]` · 골든.
- **레시피·설정**(설계자 회차 — 구현 병합 뒤 · 〔R-qg-crit-wire 2026-12-05 — 실단계·실키 완료: `chunk_qgen_confirm`·`qgen_cpt_confirm`·`qverify_cpt_confirm`·`inspect_sheet_cpt_confirm`·`inspect_import_cpt_confirm` · `qa.gen.rev2`(규칙 판 셋 · `exclude_doc_kinds` · 확인 run 프로필 `cpt`) · `qa.gen.inspect.cpt_confirm`(Q2-278 (나) — D2-1189) · `compute.network_stages` 에 `qverify_cpt_confirm`〕): 확인 단계 다섯(`chunk_qgen_confirm`·`qgen_cpt_confirm`·`qverify_cpt_confirm`·`inspect_sheet_cpt_confirm`·`inspect_import_cpt_confirm`)을 주석 초안에서 실단계로 · `recipes/police/config/qgen.yaml` 의 주석 초안 `qa.gen.rev2`(규칙 판 이름 셋 · `exclude_doc_kinds` — 〔CR6〕 거름 권한 목록 사본은 두지 않고 확인 단계도 원 키 `qa.gen.checks_report_only` 를 읽음)·`qa.gen.inspect.cpt_confirm`(확인 전용 시트 잎 — Q2-278 결정 값 · 반입 목록) 을 실키로(cf1 = `qa.gen` 한 키로 이미 접힘 — 선언 변화 없음) · `recipes/police/flows/research.yaml` 에 확인 단계(D2-1183 배선 누락 교훈).
- **시험**(test-engineer): `plan_span` 다섯 사유 · 출처 표지 통과/탈락 · 자기 문서 이름 조각 통과 · 다른 문서 이름 탈락 · 정식 명칭 안 정답 통과 + 노출 순위 뒤로 · 잘림 → 생각 끔 재시도(형식 실패는 생각 켬 재시도) · 부칙 제외 · 제외 청크 겹침 0 · 자리 고르기 순서 · V2 시트·반입(언어 하위 코드 없음 = 형식 결측 · 쌍 분류 · 청크 인용 대조) · 판 1 골든 같음(qgen·qverify·qanswer·inspect 둘·chunk sample — 판 1 보고의 `facts_dropped`·`rule_versions`·후보 `checks` 칸 키 집합 그대로 포함) · 출처 표지 경로별 권한(`plan_span` 탈락 · 기존 경로 보고만) · 잘림+형식 실패 겹침 → 끔 재시도 · ⓚ2 대응 번호가 ⓚ1 목록 밖 → 그 청크 결측 · `pmodel status` 전후 낡음 0.
- **영향받는 도구**: respgen(코드) · chunk(코드) · types.toml(record 문자열·닫힌 목록) · pmodel-testing(골든 목록·호환 목록 시험) · pmodel-verify(RL 탐침 — 보상 함수 정본, `mcq-2` 는 vf-5 rl 회차 몫) · trainset(`exam_rl` — 과제의 보상 참조를 붙이는 쪽, rl 설계 회차 통지) · mix(코드 없음 — `qgen_verified_jsonl` 기록 꼴 불변: `meta.gen.pick` 칸만 더해짐 → mix 재검사 판정자가 모르는 칸을 거부하지 않는지 구현 회차가 확인).
- **폐포 검사**(선언 사이): ① 새 frozen 게이트 없음(gates.toml 변경 없음 — 확인 회차는 진단) ② 소비 요구 ⊆ 생산자 검사: 판 2 run 의 산출 타입·`requires` 불변(새 검사 `qg.source_attributed` 는 qgen 탈락 사유일 뿐 하류 요구가 아님) · `exclude_chunks` 는 source_chunks 를 받는 기존 타입 — 제어 입력(권리 안 옮김 · 부모 아님 · 〔CR10〕) · inspect 두 타입은 운영 소비 역할 없음 그대로 ③ 단계 그래프: chunk `split` → chunk `sample`(confirm ← `exclude_chunks` = 개발 표본 산출) → respgen `qgen`(판 2) → `qverify`(판 2) → `inspect-sheet`(판 2) → `inspect-import`(판 2) — 끊긴 간선 없음(confirm 단계는 주석 초안이 실단계가 되는 구현 뒤 회차).

### 35.32 출처 특정 `qg-gen-3` 후보 — 질문에 「어느 판결·논문·법령인지」 특정 가능한 표지(계약 문안 2026-12-05 QG-attr 회차 · contract-designer · 구현 대기)

> 근거 ㉡ 장부 D2-1218: 판 2 확인 판정(`respgen/qgen-cpt-confirm-inspection/cdf7707d6d2a` — `qg-insp-2`)에서 검증 통과층 28 가운데 결함 14, 그중 `closed_book_named` 12 · 전체 하위 코드 `A1` 3 · `A2` 14 · `N` 1 ㉠(`inspection.json` `named_codes`). `A2` = 「출처 문구는 있으나 어느 판결·논문·법령인지 특정 불가」.
> **원인 ㉠**(이 회차가 후보 산출 `qgen-cpt-confirm-cands/d5beda241975`·판정 사유 글·청크 메타를 읽음): 생성기는 판 2 지시를 **그대로 따랐다**(생각 기록에 「서울고등법원 + 판례·판결·판시」를 확인하는 줄 — 호출 장부 `calls`). 결함의 자리는 지시를 어긴 것이 아니라 **지시에 준 재료가 특정에 모자랐던 것**이다: 판례 표지 = 법원 이름뿐(`attrib_of` — 사건번호·선고일 없음) · 논문 표지 = 「…에 관한 연구는」 꼴 정규식(`QG_ATTRIB_V1` — 제목·저자 없이도 통과) · 법령·행정규칙 = 판 1 부터 `$title`·`$article` 로 이름·조를 받아 **결함 0**. 
> **적용**: 파라미터 `gen_rule = qg-gen-3` 을 준 run 만(35.29 그대로 — 판 1·판 2 산출 바이트 보존). 판 3 = 판 2(35.27) **전부** + 아래 ①~⑤.

1. **원천별 출처 표지 — 계약 표 `QG_SOURCE_MARKS_V1`**(질문 글에 넣음 · 답은 원문 구간이라 바꾸지 않음 · `qanswer` 풀이 규칙은 이번 판에서 바꾸지 않음 — 풀이의 출처 표기는 SFT 시범 판독을 본 뒤):

   | 원천(청크 `metadata.doc_kind`·경로) | 질문에 반드시 | 보조(있으면 써도 됨 · 그것만으로는 부족) | 재료 칸(㉠ 청크 산출 `qgen-confirm-chunks/06c03b39e9be` 에서 확인한 실제 이름) |
   |---|---|---|---|
   | 판례 `precedent` | 법원명 **+** (사건번호 **또는** 선고일) | 사건명 | `src.법원명` · `src.사건번호` · `src.선고일자`(8자리 · 숫자형·문자열 `"None"` 이 섞여 있음 ㉠ — 근로복지공단 출처 판례는 선고일 없음 2/4) · `src.사건명` |
   | 법령 `law_main` | 법령명(정식 또는 약칭) **+** 정답 구간이 속한 조 | 항·호 | `src.법령명_한글` · `src.법령명약칭`(빈 문자열 있음) · 조 = 아래 ③ ⓒ |
   | 행정규칙 `admrul_main` | 규칙명 **+** 정답 구간이 속한 조 | 규칙 종류(훈령·예규) | `src.행정규칙명`(앞 괄호 부기 「(경찰청) 」 를 뗀 이름도 같은 이름) |
   | 행정규칙 별표 `admrul_annex` · 법령 별표 | 규칙(법령)명 **+** 별표 번호 또는 별표 제목 | — | `src.별표번호`·`src.별표제목` |
   | 논문 KCI(`…/kci/…` md 문서) | **논문 제목** | 저자 | 청크 메타에 **없음** ㉠(KCI·매뉴얼·교재 조각은 `src = {}` · ingest `kci-raw` 색인에도 `origin.record_id` 만 — 제목·저자는 원천 보관소 `corpus.sqlite` 에만 있어 다시 읽을 수 없음) → ② 문서 머리 `doc_head` |
   | 매뉴얼·교재 | 코드 요구 없음(문서 자체가 기관 실무·교재 서술) — 단 아래 「인용 판례」 행은 적용 | 문서명(② `doc_head` · 교재는 파일 이름) | — |
   | **인용 판례**(어느 원천이든 — 근거 문장이 판례를 인용) | 그 인용의 사건번호(인용에 법원명이 있으면 법원명도) | 선고일 | 청크 글의 인용 표기(③ ⓑ) |

   - KCI 조각의 인용 판례 행과 논문 행은 **어느 하나**만 맞으면 통과(논문이 판례를 소개하는 사실은 논문 출처로도 특정됨 — 영문 초록처럼 사건번호 없는 인용이면 논문 제목만 가능).
   - **지시어·일반명만 있는 꼴 금지**: 「이 판결」 「해당 판결」 「위 판례」 「법원 판례」 「이 연구」 「해당 연구」 「…에 관한 연구」 「동법」 「같은 법」 — 이 판은 금지 낱말 목록으로 막지 않고 **표지가 있어야 통과**(양성 규칙)로 막는다(판 1 `qg.self_contained` 지시어 목록은 그대로).
   - **저자 — 코드 검사 밖**(설계 범위 안의 결정 · 조율자 확인 요청): 요청 문구는 「논문 = 저자 + 제목」이지만 구조화된 저자 칸이 산출 어디에도 없고 ㉠, 문서 머리의 저자 줄은 각주 표지·띄어 쓴 이름(「김 종 구*89)」 ㉠)이라 결정론 대조의 오탐이 큼. 제목은 KCI 안에서 사실상 논문 하나를 가리키므로 **특정 조건은 제목**으로 두고, 저자는 머리에서 읽힐 때 지시문 재료로만 준다.
   - **용도**: CPT·SFT·RL 모두 같은 규칙(닫힌책 질문이 어느 출처의 명제인지 정해지지 않으면 하급심 개별 판시·저자 해석이 확정 법리로 학습됨 — [G] 「위험」 그대로). SFT 기출꼴의 관행 문구(「판례에 의함」)와 어긋날 수 있어 SFT 시범의 inspector `exam_form` 결함 사유에서 출처 표지를 따로 셈(보고 ⑤ ⓓ).

2. **KCI 문서 머리 `doc_head` — chunk `sample` 새 선택 파라미터 `doc_head`(규칙 `dochead-1`)**:
   - **왜 chunk 에서**: qgen 이 받는 표본 산출에는 뽑힌 조각만 있어 문서 첫 조각(제목이 든 곳)이 없음 ㉠. `sample` 은 split 산출 전부를 입력으로 받으므로 같은 `doc_id` 의 `start = 0` 조각을 찾을 수 있음.
   - **규칙**: md 렌더 문서(`render.renderer = prep.md`)만 — 첫 조각 글의 첫 비지 않은 줄이 `^#\s+(.+)$` 이면 그것이 제목 후보 → 끝의 각주 표지(`*`·`숫자)` 반복) 제거 · NFC · 길이 6~120 코드포인트 밖이면 제목 없음. 다음 비지 않은 줄이 2~4음절 한글 이름 꼴(이름 안 공백·`*`·`숫자)`·`ㆍ`·`·`·`,` 허용)이면 공백·표지를 지운 저자 목록. 산출 칸 `metadata.doc_head = {rule: "dochead-1", title|null, authors[], basis: "first_heading"|"none"}`(준 run 만 — 주지 않으면 칸이 없어 판 1 바이트 그대로 · `[compat].commands` 에 `sample` 은 이미 있음 ㉠ → 골든으로 같음을 보임). 법령·행정규칙·판례는 `src` 칸이 있어 `doc_head` 를 만들지 않음(`basis: "none"` 도 쓰지 않고 칸 없음).
   - **잰 값 ㉠**(prep `kci-md-clean/cb05bb12ea1e` 23,121 문서): 첫 줄이 `# ` 제목 19,564(84.6%) · 길이 120 초과 264 · 6 미만 5 · 끝 각주 표지 4,471(지우면 됨) · 학술지·권호 꼴로 보이는 것 39. 확인 표본 KCI 네 문서는 넷 다 실제 논문 제목 ㉠.
   - **원천 필드 우선 원칙과의 관계**(교훈 「판정자는 원천 필드 먼저」): 원천에는 제목·저자 칸이 있으나(`kci_meta` 어댑터가 읽는 `records.title`) ingest 가 산출에 옮기지 않았고 ㉠(ingest.md §13.4 ⑥ — `origin.record_id` 로 다시 찾게 둠) 원천 보관소는 1단계 뒤 의존 금지·새 서버에 없음 → **마지막 수단인 머리 휴리스틱을 재서 쓴다**. 사용 조건: 시범 **전에** data-engineer 가 KCI 무작위 100 문서의 `doc_head.title` 이 그 문서 첫 쪽의 논문 제목과 같은지 판독 — 다르면(학술지 머리·장 제목·영문 제목만 등) 사례를 보고하고 **95/100 미만이면 KCI 행은 이 판에서 보고만**(⑤ ⓑ 의 권한 표에서 KCI 를 뺀 채 시범). 정식 해법(ingest 가 `origin.title`·`authors`·`journal`·`year` 를 옮김)은 원천 재반입이 필요해 이 판 밖 — 열린 일로 남김.
   - 대량 생산(판 3 재설계 §7 ⑥)이 split 산출을 바로 받는다면 같은 `dochead-1` 을 split 의 선택 파라미터로 더하는 일이 그 회차에 남음(이 판은 sample 만).

3. **생성 지시문 고침 자리**:
   - 새 사본 `qg_prompt_v3.txt`(판 2 `qg_prompt_v2.txt` 는 바이트 그대로 — sha 가 판 2 열쇠에 듦): 「지킬 것」의 출처 줄(판 2 의 63행 「[작성 정보]의 출처 표지가 있으면 …」)을 「**[작성 정보]의 출처 표지를 글자 그대로 질문에 넣는다** — 판례는 법원 이름과 사건번호(또는 선고일), 논문은 「제목」, 법령·행정규칙은 이름과 조. 「이 판결」「해당 연구」「법원 판례」「동법」처럼 어느 것인지 알 수 없는 말로 대신하지 않는다」로 바꾸고, `[작성 정보]` 의 `출처 표지: $attrib` 를 `출처 표지(그대로 넣을 것): $source_mark` 로. 상수 `QG_PROMPT_V3`(sha) — 판 3 run 의 `QG_CONST_VERSIONS` 에만.
   - `qgrun.attrib_of` 는 판 2 그대로 · 판 3 은 새 함수 `source_mark_of(slot)` 가 ① 표의 재료를 사실 종류와 **무관하게** 원천으로 고름(판 2 는 `holding`·`claim` 사실만 표지를 받았음 — 확인 판정 `A1` 3 은 그 밖 종류의 KCI 사실 ㉠). 재료가 없으면(제목 없음 · 별표 번호 없음) 빈 글 → 「(없음)」.
   - ⓐ 선고일 표기는 `YYYY. M. D.` 한 꼴로 줌 ⓑ **인용 판례 찾기 `cite-scope-1`**: 근거 문장 안의 사건번호 꼴(`\d{2,4}` + 사건 부호 닫힌 목록 `QG_CASE_CODES_V1`(도·다·누·두·므·스·마·카·허·후·구합·구단·가합·가단·나·노·고합·고단·헌마·헌바·헌가 …) + `\d{1,7}`) → 없으면 같은 조각에서 정답 앞쪽으로 가장 가까운 인용(그 사이에 `#`·`##` 제목 줄이 끼면 무효 — 매뉴얼의 「# 사건 제목 / 대법원 … 선고 …」 묶음 ㉠ manual18) ⓒ **정답이 속한 조 `art-of-span-1`**: 조각 글에서 정답 시작 앞쪽으로 가장 가까운 조 제목 줄(`제N조`·`제N조의M` — md 렌더의 조 머리) · 없으면 조각 안 조 표기가 하나뿐일 때 그것 · 그 밖은 조 없음(그때 법령·행정규칙 행은 이름만 요구).

4. **코드 검사 `qg.source_specific`**(새 검사 이름 — 판 2 `qg.source_attributed` 는 판 3 에서도 **그대로** 계산·그대로 권한(35.27 ①); 새 이름으로 가르는 까닭: 같은 이름의 뜻을 바꾸면 판 2 후보의 `checks` 칸과 뜻이 갈림):
   - **대조**(결정론 · 질문 본문 `main` · NFC 뒤 공백·`·`·`ㆍ` 지움 · 메타 값은 `str()` 뒤 같은 정규화 · 문자열 `"None"`·빈 값은 없음으로): 법원명·사건번호·법령명/약칭·규칙명(괄호 부기 뗀 것 포함)·별표 번호/제목·논문 제목(또는 부제 앞 주제목 — `-`·`:`·`―` 앞 6자 이상) = 부분 문자열 · 선고일 = `YYYY[.년]0?M[.월]0?D` 꼴 정규식 · 조 = ③ ⓒ 의 조 토큰이 질문의 조 토큰 집합에 있음(`제3조제1항` ⊇ `제3조`).
   - **결과**: `pass` · `fail` · `skip`(① 표에서 요구가 없는 원천 · 재료 없음 — 판례 사건번호와 선고일이 둘 다 없음, KCI 제목 없음, 인용 판례 없음인 매뉴얼·교재). skip 은 탈락이 아님 — 재료가 없는 것을 생성기 탓으로 버리지 않음.
   - **이름**: 판 3 전용 상수 `QG_CHECK_IDS_V3_ADD = ("qg.source_specific",)`(판 1·판 2 튜플 불변 — 35.29 ⑤ 같은 까닭) · `RULES_V3` = 판 2 `RULES_V2` 에서 `qg-gen-2`·`qg-check-2` 를 `qg-gen-3`·`qg-check-3` 으로 바꾸고 `src-mark-1`·`dochead-1`·`cite-scope-1`·`art-of-span-1` 을 더함 · `QG_CONST_VERSIONS` 판 3 키: `QG_PROMPT_V3`(sha)·`QG_SOURCE_MARKS_V1`·`QG_CASE_CODES_V1`.
   - **닫힌 목록**: types.toml `qg_drop_reason`·`qv_drop_reason` = 판 1 + 판 2 더함 + **판 3 더함 `qg.source_specific`** 의 합집합(생산자 대조는 이은 튜플 순서 그대로 · test-engineer 와 한 커밋). qverify 의 허용 집합은 **후보 산출 머리의 `rule_versions`** 로 고름(판 2 가 `qv-pick-2` 로 고른 길과 같은 자리 — 새 파라미터 없음) · `verify_rule: qv-2` 는 판 3 후보도 받음(지금 「판 2 후보는 판 2 로만」 검사가 `qg-gen-3` 도 판 2 이상으로 받게 — 구현 확인).

5. **탈락 권한 — 판 3 run 안에서는 경로 구분 없이 처음부터 탈락**(〔police_bench 새 검사 채택 규칙(35.4.4 끝 · 35.10)의 예외 — 조율자가 장부 행에 판 2 예외(D2-1185 회차)와 같은 꼴로 「채택 규칙의 예외」로 적음〕):
   - ⓐ **까닭**: ⑴ 판 3 은 새 규칙 판이라 지킬 판 3 수율이 없고, 판 1·판 2 산출은 바이트 보존(35.29)으로 영향 밖 ⑵ 이 검사는 의미 판정이 아니라 **지시문에 글자 그대로 준 재료가 질문에 있는지**의 형식 준수 검사(핵심어를 글에 그대로 넣게 하는 `qg.key_named` 와 같은 결 — 처음부터 탈락 권한) — 재료가 없으면 skip 이므로 「재료 없음」 오탐은 구조상 없음 ⑶ 지킬 경로 수율의 손실 위험이 작음: 판 2 확인 후보에 이 규칙을 사후 적용하면 ㉠ 법령·행정규칙 후보 38 은 전부 통과(판 1 부터 이름·조를 받음 — 단 사후 적용은 조를 「조각 안 조 표기 아무것이나」로 셈, ③ ⓒ 의 「정답이 속한 조」로 좁히면 달라질 수 있어 구현 시험에서 다시 셈), 걸리는 것은 판례 14·KCI 30·매뉴얼 인용 판례 2 — 바로 `A2`·`A1` 이 나온 원천 ⑷ 사후 적용 대조 ㉠(첫 판독 문항만 · 같은 표본이라 **설계 참고일 뿐 채택 증거 아님** — 교훈 「같은 자료로 고친 개선은 같은 표본에서 재지 않음」): 검사 fail 18 가운데 inspector `closed_book_named` fail 16 · pass 2(작품명으로 특정된 판례 1 · 미국 제도를 묘사한 KCI 1) · 검사 pass 9 는 모두 inspector pass · 검사 skip 17 가운데 fail 2(`N` 1 = 맥락 빠짐 — 이 검사 대상 아님 · 인용이 근거 문장 밖 제목 줄에 있던 매뉴얼 1 — ③ ⓑ 로 고침).
   - ⓑ **권한 표**(계약 규칙 — 설정 목록 밖, 판 2 와 같은 까닭: 끝난 run 이 덩이째 읽는 `qa.gen.checks_report_only` 를 바꾸지 않음): 판례·법령·행정규칙·별표·인용 판례 행 = 탈락 · KCI 논문 행 = 탈락(단 ② 의 사용 조건 95/100 을 못 넘으면 그 시범은 KCI 행을 보고만으로 — 새 선택 파라미터 `source_specific_report_only: [kci]` 로 표시 · 주지 않으면 칸이 빠져 바이트 그대로).
   - ⓒ **강등 규칙(사전 등록 — 시범 결과 보기 전 고정)**: SFT 시범의 inspector 생성 단계 탈락층(ⓒ — Q2-278 (나) 비율)에서 사유 `qg.source_specific` 표본 가운데 「잘못 버림」(문항 합격) 몫이 **0.5 를 넘으면**(정밀도 < 0.5 — 35.10 승격 문턱과 같은 값) 그 원천 행을 다음 run 부터 보고만(`source_specific_report_only` 에 원천 추가 — 끝난 시범은 그대로). 표본 크기가 작아 판정이 갈리지 않으면 보고만 하고 강등하지 않음.
   - ⓓ 기존 `qg.source_attributed` 의 경로별 권한(plan_span 만 탈락)은 판 3 에서도 그대로 — 두 검사가 함께 실패하면 사유는 검사 id 순 첫 번째 하나(판 1 규칙 그대로).

6. **measure(판 3 run 만 — 새 하위 칸)**: `respgen.qgen.counts.funnel.source_specific = {by_source{<원천>: {checked, pass, fail, skip_no_material, skip_not_required}}, dropped, report_only}` · `respgen.qgen.counts.funnel.source_material = {kci_title, kci_authors, cited_case, article_of_span{found, none}, precedent_date_none}` · chunk `chunk.pilot_sample.doc_head = {md_docs, title, no_heading, out_of_length, authors}`(`doc_head` 를 준 run 만).

7. **확인 방법 — 추천: 다음 SFT 용도 시범(판 3 재설계 `docs/plan/2026-12-05_redesign-v3-base-path.md` §4.3)에 함께 싣는다**:
   - **까닭**: ⑴ 그 시범의 목적은 **첫 5만 허가에 쓸 최종 채택 단가**(Q2-289)인데, 출처 규칙 없이 재면 운영에 쓸 규칙과 다른 판의 단가가 되어 다시 재야 함 ⑵ 시범 표본이 법령·판례·논문 각 16청크라 `A2` 가 나온 원천(판례·KCI)을 확인 표본(각 4)보다 네 배 담음 ⑶ 확인 표본·개발 표본과 청크 교집합 0 이라 「같은 표본에서 재지 않음」(35.26 ⑧)을 저절로 지킴 ⑷ 이 규칙의 효과는 결정론 깔때기 셈(`funnel.source_specific`)과 inspector 하위 코드 몫으로 **원천별로 직접 귀속**되어 용도(CPT→SFT)가 바뀐 것과 섞이지 않음.
   - **별도 소표본 안(추천하지 않음)**: 판례·KCI 각 6청크 CPT 재생성 — 「바꾼 것 하나」를 지키고 SFT 시범 전에 실패를 거를 수 있으나, GPU 약 2.4 시간(어림 — 확인 회차 청크당 31B 719.4초 ㉡ 판 3 §4.1 × 12) + gpt-oss 지역 서빙 + inspector 약 12~16 세션이 더 들고 시범이 그만큼 늦어짐. 실패를 일찍 거르는 몫은 아래 「시범 전 확인」이 GPU 없이 대신함.
   - **시범 전 확인(GPU 없음)**: ⓐ data-engineer `doc_head` 100 문서 판독(②) ⓑ 가짜 엔진 골든 — 판 1·판 2 바이트 같음 · 판 3 지시문 렌더에 ① 표 재료가 원천별로 들어감 ⓒ SFT 시범 표본 청크로 `source_mark_of` 재료만 뽑아(생성 없음) 원천별 재료 있음 몫을 보고 — 판례 사건번호·KCI 제목이 없는 몫이 크면 시범 전에 알림.
   - **보고(사전 등록 — 값 보기 전 고정)**: ⓐ 원천별 `funnel.source_specific`(checked·pass·fail·skip·dropped) ⓑ inspector 검증 통과층 `closed_book_named` 하위 코드 `A1`·`A2` 몫을 원천별로 — 비교 기준 = 판 2 확인(통과층 28 중 `closed_book_named` 12 ㉡ D2-1218) · 문항 150 미만이면 차이 미확정(35.16 ⑤ — 「개선」 주장 안 함) ⓒ 강등 규칙 ⑤ ⓒ 의 판정 ⓓ `exam_form` 결함 사유 가운데 출처 표지 때문인 것(①「용도」) ⓔ 출처 표지로 늘어난 질문 길이(원천별 p50 — 판 2 확인 후보와 나란히).
   - SFT 시범 설정은 **새 덩이 `qa.gen.rev3`**(규칙 판 이름 · `doc_head: true` · 필요하면 `source_specific_report_only`) — 판 2 확인 run 이 덩이째 읽는 `qa.gen.rev2` 에 넣으면 끝난 확인 단계가 낡음(교훈 32). 35.30 ⑦ 「SFT·RL 파일럿은 판 2 기준」은 이 판이 채택되면 「판 3 기준」으로 읽음.

8. **구현 회차 범위(QG-attr 구현 — tool-builder respgen·chunk · 시험 test-engineer 분리 · 어림 1~1.5 실작업일)**: **respgen** — `qgforms`(`QG_SOURCE_MARKS_V1`·`QG_CASE_CODES_V1`·`RULES_V3`·`QG_CONST_VERSIONS` 판 3 키) · `qg_prompt_v3.txt` + `qgprompt`(판 3 사본 sha · `$source_mark`) · `qgrun`(`source_mark_of` — `cite-scope-1`·`art-of-span-1` · `funnel.source_specific`·`source_material` · 규칙 판별 고정 튜플) · `qgcheck`(`qg.source_specific` · `QG_CHECK_IDS_V3_ADD` · `drops` 권한 표(⑤ ⓑ) · `source_specific_report_only`) · `qvrun`(허용 집합 판 3 더함을 후보 머리 `rule_versions` 로) · `params`(`gen_rule` 에 `qg-gen-3` · `source_specific_report_only` — 주지 않으면 본문에서 빠짐 · qv-2 가 판 3 후보를 받음). **chunk** — `sample` 선택 파라미터 `doc_head`(`dochead-1`) · measure `chunk.pilot_sample.doc_head`. **types.toml**(test-engineer 와 한 커밋) — `qg_drop_reason`·`qv_drop_reason` 합집합에 `qg.source_specific` · `source_chunks` record 문자열에 `doc_head?{rule, title, authors[], basis}`(`chunk.fields` 가 `doc_head` 는 `sample` + 파라미터를 준 run 에만 있는지 봄). **시험** — 원천별 통과/실패/skip(판례 사건번호만·선고일만·법원명만 → fail · 선고일 `"None"`·정수형 · 법령 약칭 · 규칙명 괄호 부기 · 별표 · KCI 제목·주제목 · 인용 판례(근거 문장 안·앞쪽 가장 가까운·제목 줄 사이에 끼면 무효)) · 정답이 속한 조 고르기 · 권한 표·`source_specific_report_only` · `dochead-1`(각주 표지 지움·길이 밖·제목 없음·저자 줄 정규화) · **골든**: 판 1·판 2 qgen·qverify·qanswer·inspect 둘 바이트 같음(`tests/qg_compat_golden.py`) + `doc_head` 없는 chunk sample 바이트 같음 + 음성 대조 · `pmodel status` 전후 낡음 0. **레시피·설정**(설계자 배선 회차 — 구현 병합 뒤): SFT 시범 단계와 `qa.gen.rev3` 덩이. 계약 판: respgen 5 · chunk 1 그대로(새 파라미터를 준 run 만 새 규칙 — 35.29 ②).
   - **영향받는 도구**: respgen(코드) · chunk(코드) · types.toml(닫힌 목록·record 문자열) · pmodel-testing(골든·닫힌 목록 대조) · mix(코드 없음 — `qgen_verified_jsonl` 기록 꼴 불변, 질문 글만 길어짐) · data-engineer(`doc_head` 판독 — 시범 전).
   - **폐포 검사**(선언 사이 · 이 회차): ① 새 frozen 게이트 없음(gates.toml 불변) ② 소비 요구 ⊆ 생산자 검사: qgen·qverify 산출 타입의 `requires` 불변(새 검사는 qgen 탈락 사유일 뿐 하류 요구 아님) · `source_chunks` 의 `chunk.lineage` 요구 불변 · `doc_head` 는 소비자 요구가 아니라 qgen 이 있으면 읽는 선택 칸 ③ 단계 그래프: chunk `split` → `sample`(`doc_head`) → respgen `qgen`(판 3) → `qverify`(qv-2) → `qanswer`(SFT) → `inspect-sheet`·`inspect-import`(qg-insp-2) — 끊긴 간선 없음(SFT 시범 단계는 배선 회차).

### 35.33 생성 효율 · 서빙 손잡이 `qg-eff-1` — 서빙 소표본 벤치 · 생성 방식 비교 · 대량 생산 순서(계약 문안 2026-12-05 QG-eff 회차 · contract-designer · 사람 결정 D2-1231(도메인 고유 청크 전부에 CPT 문답) · D2-1232(서빙 설정 최적화) · D2-1237(① 서빙 벤치 바로 ② 방식 변경은 같은 표본 비교 뒤 채택 · 판정 기준은 설계 회차가 미리 고정) · 근거 비용 분해 D2-1235 — 구현 회차 R-qg-eff 대기)

> **적용 · 호환**: 아래 새 파라미터는 **모두 선택**이고 qgen(②의 `verify_concurrency` 만 qverify)에만 둔다 — **주지 않으면 resolved params 본문에서 칸이 빠져 판 1·2·3 산출 바이트 그대로**(35.29 규칙 · 증거 = 가짜 엔진 골든). 이 절이 §7 결정 조건 · §35.20 · §35.21 과 겹치면 **새 파라미터를 준 run 에서만** 이 절이 이김. qanswer · selfrw · selfgen 은 이 판 밖(같은 이름으로 넓히는 것은 SFT 대량 회차).
> **수치 출처 표시**: ㉠ = 이 회차가 산출·코드에서 직접 읽음(산출 `respgen/qgen-cpt-confirm-cands/d5beda241975` 의 `measures.json` · `calls/` 장부 · `qgrun.py` · `engines/vllm.py` · `work/gemma-repro/chain_v52.sh`) · ㉡ = 장부 원문 · ㉢ = data-engineer 비용 분해 보고(`work/codex/data-engineer/20261205T073549Z-2611193/last-message.md` 를 직접 확인 — 이 절은 그 수치를 옮기지 않고 가리킴).

**1. 시간이 어디서 새나(㉠ 코드 · 산출)**

- **정적 조각**: `qgrun.work` 는 덩이 요청을 `batch`(32 ㉠ `respgen.engine.batch`) 개씩 잘라 조각마다 `generate` 를 한 번 부른다 — `max_num_seqs = batch` 라 **조각 안에서 먼저 끝난 자리는 다시 채워지지 않고** 가장 긴 출력이 끝날 때까지 빈다. 생성 첫 호출 154 개의 생각 토큰은 p50 1,107 · p90 3,362 · 상한 4,096 에 닿은 잘림 11 ㉠(`calls` 장부 · kind gen · attempt 1) — 퍼짐이 커서 조각마다 꼬리 대기가 길다.
- **단계 장벽 다섯**(plan1 · plan2 · gen1 · gen2 · solve): 모든 덩이가 끝나야 다음 단계 — 덩이 = 입력 청크를 엔진 수만큼 균등 분할(§35.21)이라 가장 무거운 덩이가 단계 시간을 정한다.
- **소표본에서는 덩이가 배치를 못 채움**(24 청크 ÷ 엔진 8 — 덩이 요청 수와 배치 점유는 ㉢ 보고). 대량 생산에서는 덩이가 256(`SRW_CHUNK_V1`)씩 차므로 **확인 회차의 청크당 단가(31B GPU 17,266.5 초 ÷ 24 청크 ㉠)는 대량 단가의 과대 추정일 수 있음** — 그래서 벤치는 엔진 하나에 덩이를 채워 잰다(④).
- **KV 여유가 동시 처리를 묶음**: 31B bf16 · 텐서 병렬 1 · 문맥 10,240 에서 동시 32 가 메모리 한계로 정해졌다(㉡ `sft.yaml` `teacher_batch`·`teacher_max_model_len` 주석 — D2-0962~0964). 동시 상한만 올리면 선점(재계산)이 늘 뿐 — KV 를 넓히는 손잡이(텐서 병렬 2 · KV 자료형 · 메모리 사용률)와 함께 봐야 함.
- 생성 쪽 비용 몫(첫 후보 생성 · 두 번째 후보 · 재풀이 · 계획 · 생각 토큰 몫)은 ㉢ 보고의 분해를 따른다(이 절은 옮기지 않음). 이 회차가 잰 계획 첫 호출 21 개의 생각 토큰 p50 2,930 · 잘림 5, 재풀이 121 개 p50 475 ㉠.

**2. 손잡이 표 — 열쇠 안·밖 · 바이트 영향 · 기본값(주지 않으면 지금 그대로)**

| 손잡이 | 지금(자리 ㉠) | 새 파라미터(선택 · 주지 않으면 본문에서 빠짐) | 열쇠 | 출력 바이트 | 벤치 |
|---|---|---|---|---|---|
| 동시 처리 상한 | `batch` 32 = `max_num_seqs` = 조각 크기 ← `sft.selfrw.teacher_batch` | 이름 그대로 — 새 run 은 값을 **새 잎 `qa.gen.serve.batch`** 에서(교사 잎을 바꾸면 끝난 selfrw run 이 낡음) | 안(지금처럼) | 바뀜(배치 구성) | 1차 |
| 채움 방식 | 정적 조각(조각마다 `generate`) | **`engine_fill`**: `static` \| `continuous` — continuous = 덩이 요청 전부를 `generate` 한 번에 넣고 엔진이 `max_num_seqs` 자리를 끝나는 대로 채움 | 안 | 바뀜(걸음마다 배치 구성) · 같은 설정 재현은 실측(③) | 1차 |
| 텐서 병렬 | 1(§7 결정 조건 「장 하나당 엔진 하나」) | **`engine_tp`**: 1 \| 2 — 2 = 엔진 하나가 장 둘(엔진 수 = 보이는 장 ÷ 2 · 엔진 자리 = 장 묶음) | 안 | 바뀜(합산 순서) · 같은 설정 재현은 실측 | 1차 |
| 메모리 사용률 | 엔진 판 기본값(인자 없음) | **`engine_mem_util`**: 0.5~0.98 | 안 | KV 풀 → 선점 → 배치 구성이 바뀔 수 있음 | 2차(선점 > 0 일 때만) |
| prefix caching | 끔(`enable_prefix_caching=False`) | **`engine_prefix_cache`**: true — **덩이 시작마다 캐시 비움**(재현 조건 ③ ④) | 안 | 바뀜 | 2차 |
| chunked prefill 토큰 예산 | 엔진 판 기본값 | **`engine_max_batched_tokens`**: int | 안 | 바뀜 | 2차(선택) |
| 배치 불변 모드 | 켬(`VLLM_BATCH_INVARIANT` setdefault 1 · measure `batch_invariant: true` · vLLM 0.28.0 ㉠ — 그러나 배치 모양에 따라 글이 갈림 ㉡ D2-1134) | **`engine_batch_invariant`**: false | 안 | 바뀜 | 2차 |
| KV 자료형 | bf16(인자 없음) | **`engine_kv_dtype`**: `fp8` — **선언만 · 이번 벤치 밖** | 안 | 수치가 바뀌어 품질에 닿을 수 있음 → 방식 비교 급(⑤ 판정을 거쳐야 함) | 밖 |
| 문맥 상한 | `engine_max_model_len` 10,240 | 그대로(바꾸지 않음 — 프롬프트 상한 = 문맥 − `think_max_new` 이 바뀌어 `prompt_too_long` 셈이 달라짐) | 안 | — | 고정 |
| 덩이 규칙 | 엔진 수만큼 균등 분할(덩이 구성이 엔진 수에 매임 — §35.21) | **`group_rule`**: `even` \| `fixed` + **`group_requests`** R — fixed = 단계마다 요청을 (청크 id, 요청 id) 순으로 세워 **R 개씩 끊은 덩이**를 엔진 일꾼이 대기열에서 가져감(엔진 수와 무관) | 안(R) | 바뀜(덩이 구성) | 2차(R 확인) |
| 엔진 수 | `num_engines` ← `compute.gpus` 8 | 그대로 | `even`: 도구 열쇠 안 · spine 밖(D2-1141) · **`fixed`: 본문에서 빠짐**(엔진 수가 바이트를 바꾸지 않으므로 — 생산 중 장 수를 바꿔도 같은 산출) | even: 바뀜 · fixed: 안 바뀜 | — |
| 덩이 균형(요청량·예상 출력 길이) | 없음 | **두지 않음**(설계 범위 결정) — 길이 예측으로 덩이를 고르게 나누면 덩이 구성이 엔진 수·예측값에 매여 재현 범위가 좁아짐 · `fixed` 덩이 + 대기열이 같은 일을 함(단계 끝 꼬리 ≤ 덩이 하나) | — | — | — |
| 단계 장벽 | 단계마다 전체 장벽 | 그대로(덩이별 흐름은 두지 않음 — sft 의 꼴 몫 상태가 청크 순 전역이고, `fixed` 덩이에서는 장벽 꼬리가 덩이 하나로 줄어듦) | — | — | — |
| **gpt-oss** 클라이언트 동시 호출 | 끝점 표 `max_concurrency` 32(`pmodel.toml` · D2-0503) | qverify **`verify_concurrency`**: int ≤ 끝점 값(넘으면 `param_invalid`) — **열쇠 밖**(`[tool].cache_ignore` 에 더하고 본문에 넣지 않음 · 값은 measure `respgen.qverify.cost` 에 기록) | 밖 | 끝점은 원래 재현 약속 없음(호출 장부 재생 — §35.11 ⑥) | V-벤치 |
| gpt-oss 서빙 `--max-num-seqs` | 128(사슬 v52 기동 명령 ㉠) | 기동 명령 값 | 밖 | — | V 2차(포화일 때만) |
| gpt-oss 서빙 `--max-model-len` | 131,072 = 끝점 표 `max_len`(**둘이 같아야** — 시작 전 검사 `endpoint.models` ㉠ served.py) | 두 자리를 **같은 커밋·같은 기동**에서 함께 — 32,768 로 내리면 KV 여유가 늘어 동시 호출을 더 받음(검증 프롬프트 + 출력 상한 8,192 가 들어가는지 먼저 확인) | 밖(산출 머리 `served.max_len` 에 기록) | 프롬프트 상한이 바뀜 | V 2차 |
| gpt-oss 텐서 병렬 · 메모리 | TP 2(장 6·7) · 0.92 | 바꾸지 않음 | 밖 | — | — |

- **값의 집**(D2-0049): 31B 손잡이 값은 새 덩이 **`qa.gen.serve`**(생산 서빙 설정 — 벤치 승자를 조율자가 기록 · 기계 값) · 벤치 팔 값은 **`qa.gen.bench`** · 방식 비교 값은 **`qa.gen.eff`**(`recipes/police/config/qgen.yaml` 주석 초안). 셋 다 새 단계만 읽음 — 끝난 단계의 잎(`sft.selfrw.*` · `qa.gen.cpt` · `qa.gen.rev2`)은 그대로.
- **qverify 의 `verify_concurrency` 를 파라미터로 두는 까닭**: 끝점 표 값은 spine 이 env 로 넘기는 기계 값이라 같은 단계에서 팔마다 다르게 줄 수 없음 — 팔마다 `pmodel.toml` 을 고쳐 돌리는 우회를 피함. 끝점 표 `max_concurrency` 는 「서버가 받는 상한」 뜻으로 남김(서빙 `--max-num-seqs` 이하 — 올릴 때는 조율자가 기동 명령과 함께).

**3. 재현성 규칙 — 결정성 실측(`qg-det-1`)**

1. **원칙 유지**: 같은 설정(열쇠에 드는 값 전부) · 같은 장비 종류 · 같은 엔진 판 → **같은 바이트**(§7 · §35.21). 새 손잡이 값은 ② 의 실측을 통과해야 대량 생산에 쓴다. 다른 설정 사이 바이트 같음은 약속하지 않음(실측이 같게 나와도 보고만 — 예외 ⑥ 재풀이 표집).
2. **실측 방법**: 같은 단계 안에 **설정 잎이 같고 run id 만 다른 두 run**(예 `s1a`·`s1b`)을 **서로 다른 장**에서 돌린다 — run id 는 spine 실행 열쇠에 들어 「같은 명령 두 번」 재사용(spine.md §5.4 ②)을 피하고, 도구 본문에는 run id 가 없어 같은 설정이면 같은 내용이어야 함. 대조 = **내용 파일**(`qgen.json` · `facts/` · `candidates/` · `calls/` 샤드)의 sha256 이 모두 같음 + `qg-compare` 끝 코드 0. measures · manifest 시각 · 로그는 대조 밖(§35.21 경계).
3. **다르면**: `qg-compare` 와 장부로 **처음 갈린 호출**(단계 · 덩이 · 호출 id)을 찾아 보고하고, 그 설정은 생산에 쓰지 않음(원칙의 예외는 사람 결정).
4. **엔진 상태 규칙**: 일꾼이 덩이를 가져가는 순서는 스레드 시각에 따라 달라짐 ㉠(`qgrun.run_phase` 대기열) → 결과가 **덩이 내용에만** 달리도록 덩이 사이에 엔진 상태가 남지 않아야 함. 지금은 prefix caching 끔이라 남는 상태가 없음 · `engine_prefix_cache: true` 면 덩이 시작마다 `reset_prefix_cache`(엔진 일꾼 명령 하나 — 실패하면 그 run 실패, 조용히 넘어가지 않음).
5. **가짜 엔진 골든**: ⓐ 새 파라미터를 주지 않은 판 1·2·3 골든 바이트 같음(구현 직전 HEAD `git archive` 소스) ⓑ `group_rule: fixed` 에서 엔진 수 1 대 4 의 **내용 파일과 content_id 가 같음**(num_engines 본문 제외) ⓒ 음성 대조 — `fixed` 에서 num_engines 를 본문에 넣으면 골든이 잡음.
6. 확인 회차 산출(엔진 8 · 정적 32)과 벤치 run(엔진 1)은 덩이 구성이 달라 바이트 대조 대상이 아님 — 기준 팔 S0 도 두 번 돌려 지금 설정의 재현부터 잰다(§35.21 은 실엔진 같은 구성 재현을 「요구」로만 적었고, 이 회차가 찾은 장부·산출에는 같은 설정 두 번의 바이트 대조 기록이 없음).

**4. 서빙 소표본 벤치 `qg-bench-1`(D2-1237 ① — 진단 전용 · 소비자 없음)**

- **단계**: `qgen_bench_serve`(31B) · `qverify_bench_serve_c32`·`_c64`·`_c128`(gpt-oss — qverify 는 each_model 이라 run id 가 모델 이름으로 고정돼 팔을 run 으로 못 나눔 → 팔마다 단계 하나, 단계 이름이 실행 열쇠에 듦) — 늘 `--limit` 표본 실행(`status.sample.json` · 승격 없음 · decide 항목 없음) · research 흐름 등록. 레시피 주석 초안은 `recipe.yaml` 「QG-eff」 묶음.
- **입력 · 규칙**: 확인 표본 청크 `qgen-confirm-chunks@approved`(24 청크 ㉠) · `--limit 24`(qgen 의 표본은 sha256(`qg:<seed>:<청크 id>`) 순 앞 N ㉠ — 24 면 전부) · 판 2 배선 그대로(`gen_rule: qg-gen-2` · 프로필 `qa.gen.rev2.cpt` · 씨앗 `qa.gen.pilot.seed`) — 엔진 손잡이는 규칙과 직교라 판 3 채택 여부와 무관.
- **엔진 수 1(run 마다 엔진 하나)**: 24 청크를 엔진 8 에 나누면 덩이가 배치를 못 채워 대량 생산의 정상 상태를 재지 못함(①) · 엔진 하나에 24 청크면 첫 생성 요청 154 ㉠ 이 한 덩이 → 정적 조각 다섯 — 대량 덩이 안 상태에 가깝다. 장 배정은 열쇠 밖(같은 장비 종류) — `CUDA_VISIBLE_DEVICES=<장> pmodel run qgen_bench_serve --run <id> --limit 24` 를 run 마다 따로 동시에(선례 `work/gemma-repro/chain_v5.sh` ㉠ · `--jobs` 는 장을 나누지 않으므로 쓰지 않음).
- **1차 팔 셋 × 두 번 = 8 장 동시**:

| 팔 | 설정 | run · 장 |
|---|---|---|
| S0 기준 | 정적 · 동시 32 · TP 1(지금) | `s0a` 장 0 · `s0b` 장 1 |
| S1 | 연속 채움 · 동시 32 · TP 1 | `s1a` 장 2 · `s1b` 장 3 |
| S2 | 연속 채움 · 동시 128 · TP 2 | `s2a` 장 4·5 · `s2b` 장 6·7 |

- **2차(조건부 — 1차 승자 위 · 팔 ≤ 4 × 두 번)**: ⓐ prefix caching(덩이 비움) ⓑ 배치 불변 끔 ⓒ `group_rule: fixed` · R = 4 × 승자 동시 상한(설계 범위 — 대기열 채움 재료가 동시 상한의 네 배) ⓓ **재풀이 표집 바이트 확인**(⑤ ② — 승자 설정 + `self_solve_share` 만 다른 run 이 승자 run 과 `facts/` · 후보의 `self_solve` 밖 칸 · 처분이 같음) ⓔ 메모리 사용률 0.95 — 승자 run 의 선점 수 > 0 일 때만. gpt-oss 벤치(아래)는 2차와 겹쳐 장 6·7 에서.
- **측정(구현 회차가 더함 — measures · 비용 줄에만, `qgen.json` 머리에 넣지 않음: 시각은 실행마다 달라 내용 바이트를 깸)**: 새 measure **`respgen.qgen.timing`** = `{phases{<단계>: {wall_seconds, groups, requests, out_tokens, engine_busy_seconds}}, preemptions(엔진이 내지 않으면 null), engine{fill, tp, batch, mem_util, prefix_cache, batch_invariant}}` · 기존 `respgen.qgen.cost.own.gpu_seconds` · `respgen.wall_seconds`.
- **지표(분모 이름을 갈라 적음)**: ⓐ **31B GPU 초 / 입력 청크**(`per_input_chunk` — 분모 = 표본 청크 24, 보존 건너뜀·빈 계획·`prompt_too_long` 청크 포함) — 두 run 평균 ⓑ 청크 / 장·시간 ⓒ GPU 초 / 코드 검사 통과 후보(검증 전 분모) ⓓ 재현(③ ②) ⓔ 코드 검사 통과 후보 수 · 남긴 사실 수 · 잘림 수 · 선점 수(보고).
- **판정(사전 등록)**: ① 재현 실패 팔 = 탈락 ② 남은 팔 가운데 ⓐ 가 가장 작은 팔 — ⓐ 차이가 5% 이내면 손잡이가 적은 쪽(TP 1 > TP 2 · 정적 > 연속) ③ **경보**: 코드 검사 통과 후보 수가 S0 의 ±15% 밖이면 채택 보류 · 잘림 · 빈 계획 사유 · 꼴 분포를 보고(서빙 손잡이는 품질을 바꾸지 않는다는 가정의 점검 — 자동 채택 안 함) ④ 승자 = **생산 서빙 설정** — 조율자가 장부에 적고 `qa.gen.serve` 잎에(기계 값).
- **gpt-oss 벤치 `qverify_bench_serve_<팔>`**: 입력 = 승인된 확인 후보 `qgen-cpt-confirm-cands@approved`(코드 검사 통과 121 ㉠) · `--limit 121` · 팔 c32(지금) · c64 · c128(서빙 `--max-num-seqs` 128 그대로) — **같은 끝점이라 차례로**. 지표: 호출 / 초 · 호출 지연 p50·p95 · 결측 몫 · 시간 한도(900 초) 넘음 수(`respgen.qverify.cost` 에 `concurrency` · `latency{p50, p95}` 칸을 더함). 판정: 결측 몫 ≤ `qa.gen.verify.missing_max_share`(설정 값 그대로) **그리고** 시간 한도 넘음 0 인 팔 가운데 호출 / 초 최대 · 차이 10% 이내면 작은 동시 수. 팔 사이 처분 일치는 보고만(끝점 재현 불가). c128 이 포화(호출 / 초가 c64 대비 10% 미만 증가 그리고 p95 가 두 배 이상)면 2차에서 서빙 `--max-model-len` 32,768(+ 끝점 표 `max_len` 함께)로 KV 여유를 늘려 한 번 더.

**5. 생성 방식 새 규칙 파라미터 `qg-eff-1`(D2-1237 ② — qgen · `mode: cpt` 만 · 판 2·3 과 결합 · sft·rl 에 주면 `param_invalid`)**

1. **`cand_policy`**: `all` \| `refill`(주지 않으면 = all — 자리마다 `profile.overgen` 개, 지금). **refill** = 자리마다 후보 0 번을 먼저 → 코드 검사(재시도 뒤 결과)에서 탈락한 자리만 다음 번호 후보 → … **자리당 후보 ≤ `profile.overgen`**(상한 그대로 — 새 설정 값 없음). 단계 = gen1(0 번) · gen2(0 번 재시도 — 판 2 규칙) · gen3(보충 1 번) · gen4(보충 재시도) …(overgen 2 면 넷). 후보 id · 질문 틀 번호는 판 1 규칙 그대로(`cand_id(i)` — 보충 후보는 그 번호의 틀). **검증(qverify) 탈락 자리의 보충은 이 판 밖** — 앞 단계 산출을 읽기만 하는 별도 명령이 필요하고(D2-0048), 비교(⑥)에서 손실이 기준을 넘을 때 다음 판 후보. measure `respgen.qgen.counts.funnel.refill = {slots, first_pass, refilled, refill_pass, cap_reached}`.
2. **`self_solve_share`**: 0 < 몫 ≤ 1(주지 않으면 = 1 — 코드 검사 통과 후보 전부). 표집 규칙 `ss-sample-1` = 칸(원천 × 꼴)마다 sha256(`ss:<seed>:<후보 id>`) 순 앞 ⌈몫 × n⌉(최소 min(5, n)) — 뽑히지 않은 후보는 `self_solve` 칸 없음(record 가 이미 `self_solve?` 선택 ㉠ types.toml). CPT 재풀이는 거름에 쓰지 않으므로(§35.10) **채택에 영향 없음** — 증거 = 후보 · 처분 · 사실의 바이트가 몫 1 run 과 같음(가짜 골든 + 벤치 2차 ⓓ — **이 비교만 다른 설정 사이 바이트 같음을 요구**: 재풀이는 마지막 단계라 앞 단계 덩이가 같음). 몫 < 1 을 sft 에 주면 거부(검증 방식 대조 `teacher_vote` 가 k ≥ 4 재풀이를 요구 ㉠ `qvrun.VOTE_MIN_K`). measure `respgen.qgen.self_solve` 에 `share` · `sampled` · `by_cell` 칸.
3. **`plan_think`**: `on` \| `off`(주지 않으면 = on). off = 계획 첫 호출부터 생각 끔 렌더(판 2 잘림 재시도와 같은 끄는 틀 인자) · 잘리면 재시도도 off. 기록 `chunk_status.plan_think` 에 새 값 **`off`**(판 2 의 `on` \| `off_retry` 에 더함).
4. **`gen_think_budget`**: int(주지 않으면 없음 — 생성 출력 상한 `think_max_new` 그대로). 규칙 `think-budget-1` = 생성 첫 호출의 생각 칸이 이 토큰 수에 닿으면 멈추고 **생각 칸을 닫는 표지를 붙여 같은 문맥에서 이어 씀**(생각 끔 상태 · 출력 상한 `max_new` — 새 단계 gen1b) · 상한 전에 생각이 닫히면 지금과 같음 · 이어 쓰기도 잘리면 판 2 의 생각 끔 재시도. 기록 `gen.think` 에 새 값 **`budget_closed`**. 생각 칸 닫는 표지는 체크포인트 선언의 생각 칸 표지(`channel_ids` ㉠ vllm.py)에서 — 표지가 없으면 시작 전 `param_invalid`. **비교 값은 결과 전에 고정**: **2,048**(설계 범위 — 확인 산출 생성 첫 호출 생각 토큰 p75 1,816 ㉠ 을 256 단위로 올림 · 이 값이면 154 가운데 36 이 닿고 생각 토큰의 82.6% 가 남음 ㉠ 어림 — 실제 절감은 비교 run 이 잼).
5. 넷 모두 주지 않으면 본문에서 빠짐 · 주면 규칙 상수 판 사전 `QG_CONST_VERSIONS` 에 `qg-eff-1`(+ 쓴 것만 `ss-sample-1` · `think-budget-1`)이 그 run 열쇠에만 듦. 기존 칸 집합(`facts_dropped` · `rule_versions` · `chunks_skipped` · 후보 `checks`)은 판 1~3 튜플 그대로(35.29 ⑤ 규칙) — 새 셈은 새 하위 칸에만.

**6. 방식 비교 `qg-eff-cmp-1`(결과 보기 전 고정 — D2-1237 ②)**

- **표본**: 새 독립 표본 `qgen-eff-chunks` — 층 여섯 × 16 = **96 청크** · 새 씨앗 · 부칙 제외(`qa.gen.rev2.exclude_doc_kinds` 와 같은 값) · `exclude_chunks` ← 확인 표본(역할이 하나라 개발 48 은 빼지 못함 — 개발 표본과 겹친 청크 수는 data-engineer 가 세어 **보고만**: 모든 팔이 같은 청크를 쓰므로 겹침이 팔 비교를 기울이지 않음). 96 의 까닭: 확인 회차 채택 60 ㉡ D2-1217 = 청크당 약 2.5 → 96 청크면 기준 팔 채택 약 240 — 24 청크(약 60)로는 비율 판정의 흔들림이 너무 큼.
- **같게 두는 것**: 서빙 설정(④ 승자 — 모든 팔 같은 값 · 승자가 `fixed` 덩이면 엔진 수는 자유) · 규칙 판(대량 생산에 쓸 판 — 판 3 채택 판정이 먼저 나면 판 3, 아니면 판 2 · 모든 팔 같게) · 씨앗 · 프로필.
- **팔**(qgen run 넷 → 팔마다 qverify):

| 팔 | 설정 |
|---|---|
| B 기준 | 지금 방식 + `self_solve_share`(⑤ ② — 채택 영향이 없어 **모든 팔에 같게** 걸고 효과는 재풀이 단계 GPU 로만 셈) |
| T1 | B + `cand_policy: refill` |
| T2 | T1 + `plan_think: off` |
| T3 | T1 + `gen_think_budget: 2048` |
| (T23) | T2 · T3 가 **둘 다** 통과하면 T1 + 둘을 한 번 더 — 같은 기준 |

- **판정(팔 T 대 B · 같은 96 청크 · 생산 가중)** — **값은 설계 회차 고정안이고 사람이 결과 전에 바꿀 수 있음(⑩)**:
   ① **채택 수 비** A_T / A_B ≥ **0.90** — 채택 = qverify 통과(머리 셈) · 생산 가중 = 원천별 청크당 채택 평균 × 생산 입력의 원천별 청크 수(생산 입력 산출이 아직 없으면 장부 D2-1231 의 원천별 어림을 쓰고 그 출처를 적음 · 같은 가중을 모든 팔에).
   ② **근거 문장 포괄 비** ≥ **0.90** — 채택 문항이 닿은 서로 다른 (청크 id, 근거 문장 시작·끝) 수의 비. **계획과 무관한 분자**라 계획을 바꾸는 T2 에도 공정함 — 35.28 ⓐ `touched_share` 는 계획이 분모를 정해 T2 에서 기울어지므로 **보고만**.
   ③ **inspector 결함률**(검증 통과층 · 축 판 2): d_T ≤ d_B + **0.03** 그리고 B 에 없던 결함 하위 코드가 T 에서 3 건 이상 나오지 않음 — 표본 규칙 값은 Q2-278 결정(D2-1189)과 같게 **새 잎 `qa.gen.inspect.eff`** 에(끝난 시트 잎 보존) · 시트는 팔마다 · 세션에 팔 표지 없음 · 문항 150 미만이면 35.16 ⑤ 「차이 미확정」 표기는 남기되 판정은 이 점추정 규칙으로(사전 등록). **inspector 는 B 와 ①②④ 를 통과한 팔(≤ 2)만**(세션 비용).
   ④ **31B GPU 초 / 채택**(분모 = 검증 통과 — `respgen.qverify.cost.per_accepted_record.gpu_seconds` 와 같은 분모 · 분자 = 그 팔 qgen 의 `cost.own.gpu_seconds`) G_T ≤ **0.85** × G_B.
   - **보고만**: 청크당 채택 p50·p90 · 0 건 청크 몫 · 원천별 ①④ · 꼴 분포 · 잘림 · 생각 끔 재시도 · `budget_closed` · `refill` 셈 · 채택 문항의 생각 상태별 수 · 청크 단위 짝 붓스트랩 95% 구간(씨앗 고정 — 판정에 쓰지 않음).
   - **채택**: ①②④ 와 ③ 을 모두 통과한 팔 — 여럿이면 G 가 가장 작은 팔(T23 포함). 통과 팔이 없으면 B(지금 방식 + 재풀이 표집 + 서빙 승자)로 생산하고, 다음 후보는 검증 탈락 자리 보충 · 청크 입력 공유(㉢ 보고의 후보 ⑤) — 새 비교 회차.
- **비용 어림(설계 어림 — 실측 아님)**: 팔 넷 × 96 청크의 31B 생성 + gpt-oss 검증 + inspector(B + ≤ 2 팔 · 팔마다 확인 회차 세션 규모 ㉡ D2-1217 의 세션 수 가운데 청크 판독 몫을 뺀 만큼). 31B 장·시간은 벤치 승자의 ⓐ 단가 × 96 × 4 로 벤치 뒤 다시 셈.

**7. 대량 생산 순서 · 13만 청크 일정 재어림**

- **GPU 순서**: R-qg-eff 구현(GPU 없음 · R-thsplit 커밋 뒤 — 같은 파일 `params.py`·`tool.toml`) → **서빙 벤치 1차**(8 장 동시) → **서빙 2차**(장 0~5) ‖ **gpt-oss 벤치**(장 6·7 — 지역 서빙 사슬) → 서빙 설정 고정(장부 · `qa.gen.serve`) → **방식 비교**(31B 생성 → gpt-oss 검증 → inspector) → 채택 → **일정 재어림 · 사람 보고**(GPU 배분 — 지시학습 제작 · SFT 시범과 경합, D2-1231) → **대량 생산**(별도 배선 회차).
- **대량 생산 모양(배선 회차 몫 — 여기선 방향만 · 〔QG-mass 회차〕 계약은 §35.35 ⑤⑥ 이 이김)**: 생산 입력(도메인 고유 청크)을 원천별 · 청크 id 순 고정 크기 **샤드 run** 으로 — 샤드마다 qgen → qverify. gpt-oss 가 장 둘에서 앞 샤드를 검증하는 동안 31B 가 나머지 장에서 다음 샤드(`fixed` 덩이면 엔진 수가 바뀌어도 바이트 같음). 투입 승인은 35.17 ⑤ 두 단계 그대로.
- **재어림 식(사전 등록)**: 31B 장·시간 = Σ_s N_s × c_s ÷ 3,600 · c_s = 채택 팔 run 의 원천 s 청크당 31B GPU 초 = run GPU 초를 원천별 31B 출력 토큰 비로 나눔(디코딩 지배 가정 — 입력 + 출력 비로 나눈 값을 민감도로 병기) · N_s = **생산 입력 산출의 원천별 청크 수(실측 — 장부 어림이 아님)** · 검증 장·시간 = Σ_s N_s × (청크당 gpt-oss 호출 수 × 호출당 초 ÷ 승자 동시 수) × 장 2 · 일수 = 병행이면 max(31B 장·시간 ÷ (24 × 생성 장 수), 검증 장·시간 ÷ (24 × 2)) · 순차면 합 · 원천별 c_s 의 청크 붓스트랩 구간을 같이 적음 · 첫 샤드 뒤 실측과 대조(spine 외삽 2 배 알림 — 기존)해 고침. 확인 회차 단가(청크당 719 초 ㉡ D2-1231)는 덩이가 덜 찬 값이라 재어림에 쓰지 않음.

**8. 구현 회차 R-qg-eff 범위(tool-builder respgen · 시험 test-engineer 분리 · 어림 1.5~2 실작업일)**

- **respgen**: `params.py`(QgenParams · RespgenAllParams 에 ② 의 엔진 파라미터 일곱 + `group_rule`·`group_requests` · ⑤ 의 넷 · QverifyParams `verify_concurrency` — 모두 null 이면 본문 제외 · sft·rl 거부 · `engine_tp` × 엔진 수 ≤ 보이는 장) · `engines/vllm.py`(init 요청에 칸이 있을 때만 `vllm.LLM` 인자 — `ctx_kwargs` 꼴 · `VLLM_BATCH_INVARIANT` 조건부 · 일꾼 명령 `reset_prefix_cache` · 선점 수 읽기 · 생각 칸 닫고 이어 쓰기) · `qgrun.py`(`work` 의 채움 방식 · `fixed` 덩이 · 엔진 자리 = 장 묶음 · refill 단계 · 재풀이 표집 · 계획 생각 끔 · 생각 예산 · `respgen.qgen.timing`) · `qvcalls.py`(동시 수) · `runcost.py`(단계별 시간 칸) · `qgcompare.py`(내용 파일 sha256 대조 칸 `bytes_equal` — ③ ②) · `qgforms`/`consts`(`QG_CONST_VERSIONS` 새 키) · `tool.toml`(`[parameters]` 생성물 · `[tool].cache_ignore` 에 `verify_concurrency` · measure `respgen.qgen.timing`) · qverify 셈 `accepted_from_think_off` 는 판 2 뜻(`off_retry`) 그대로 두고 `off` · `budget_closed` 는 새 하위 칸에.
- **types.toml**: record 문자열 불변(새 값은 기존 칸 `gen.think` · `chunk_status.plan_think` 의 값 집합 주석에 `off` · `budget_closed` 를 더함 — 구현 회차가 test-engineer 와 한 커밋).
- **시험**: 판 1·2·3 골든 바이트 같음 + 음성 대조 · 파라미터별 가짜 엔진 시험(refill 단계 수·상한 · 재풀이 표집 결정성·칸 최소 · 계획 생각 끔 렌더 · 예산 이어 쓰기 · `fixed` 덩이 엔진 1 대 4 content_id 같음 · prefix 덩이 비움 호출 · TP 장 묶음 · 연속 채움 한 호출) · sft 에서 refill·몫 < 1 거부 · `verify_concurrency` > 끝점 값 거부 · `pmodel status` 전후 respgen 단계 낡음 0 · respgen run 이 도는 동안 커밋 금지(§35.20).
- **[compat]**: `qgen` · `qverify` 줄 그대로(골든이 증거) · 계약 판 그대로(판 안 보강).
- **영향받는 도구**: respgen(코드) · pmodel-core types.toml(주석 값 집합) · pmodel-testing(골든 · 오라클) · spine 없음 · mix 없음(`qgen_verified_jsonl` 기록 꼴 불변 — `self_solve` 칸은 이미 선택).

**9. 열쇠 영향 · 폐포 검사(이 회차 — 선언 사이)**

- 끝난 단계: 새 파라미터를 **기존 run 에 배선하지 않음**(기본값을 실어도 run_key 가 바뀜) · 설정은 주석 초안뿐(실키 없음 — cf1 · status 불변) · 레시피 새 단계도 주석 초안뿐.
- 폐포: ① 새 frozen 게이트 없음(gates.toml 불변) ② 소비 요구 ⊆ 생산자 검사: `qgen_candidates` · `qgen_verified_jsonl` 의 `requires` 불변 · 새 칸은 선택 칸 또는 값 집합 확장뿐 ③ 단계 그래프: chunk sample(`source_chunks`) → qgen(`qgen_candidates`) → qverify(`qgen_verified_jsonl`) → inspect — 기존 타입으로 이어짐 · 벤치 두 단계는 표본 실행만이라 소비자 없음.

**10. 사람 값 — 결과 보기 전에 정할 것(`docs/decisions/open.md` 등록 요청 · 추천과 이유)**

| 무엇 | 추천 | 이유 한 줄 |
|---|---|---|
| ⑥ 판정 기준 값 넷(채택 수 비 · 근거 문장 포괄 비 · 결함률 여유 · GPU 절감 문턱) | 0.90 · 0.90 · +0.03 · 0.85 | 채택·포괄은 10% 손실까지만, 결함은 표본 흔들림만큼만 허용하고, 15% 미만 절감이면 바꿀 값어치가 없음 |
| ⑥ 방식 비교 표본 크기 | 96 청크(층마다 16) | 24 청크로는 채택 약 60 이라 10% 차이를 가르지 못함 — 생산 비용의 아주 작은 몫으로 판정이 안정됨 |
| 「같은 설정 → 같은 바이트」 원칙 | 유지 — 재현이 안 되는 설정은 빨라도 쓰지 않음(〔QG-wire3 정렬〕 qgen 31B 생성은 사람 결정 D2-1289 로 면제 — §35.37 ① `qg-repro-2`) | 산출 정체(content_id)와 재실행 검증이 이 원칙 위에 서 있음 |
| gpt-oss 동시 호출 상한(지금 32 — D2-0503 사람 결정) | 지역 서빙에서는 벤치 승자로(설계 범위로 돌림) | 32 는 남의 외부 서버를 쓸 때의 배려였고 지금은 우리 장비 |
| GPU 배분(13만 생산 대 지시학습 제작 · SFT 시범) | 재어림 뒤 사람 결정 | 일정이 수십 일 단위라 다른 과제와 맞바꿈이 큼 |


### 35.34 검증 끝점을 Vertex AI(관리형)로 — 인증 꼴 `gcp_service_account` 받기 `qv-vx-1`(판 2 — VX-auth-fix 회차 2026-12-05 · contract-designer · 사람 결정 D2-1243·D2-1250 · 실측 D2-1240 · 리뷰 081506Z ①~⑤ · 감사 VA1~VA13 · 보정 방향 D2-1252 — 구현 회차 R-vx 대기)

정본은 생성 공통 §G5.5(키 · 길 고르기 · 토큰 · 오류 · 비밀 · 재개 표지 · 시험). respgen 몫:

1. **어느 길로 보내나(확인 ㉠ 코드)**: qverify·qanswer 주장 대조·selfrw 끝점 교사는 pmodel-gen `transport` 가 아니라 respgen 의 `served.py`(표준 라이브러리 urllib — eval 과 같은 바이트의 사본)를 씀: 시작 전 `SV.precheck()`(qvrun·qarun) → `qvcalls.probe`(형식 점검) → `QV.Sender(SV.Client(ep), …)`(qvrun·qarun) · selfrun `ServedTeacher` 가 `SV.Client`. 그래서 Vertex 인증은 **respgen 안에서만** 구현하고 생성 엔진은 판을 올리지 않음(generation-engine.md §E7.7 「하지 않음」).
2. **끝점 이름과 판정자 이름을 가름**(조율자 지시 D2-1252 의 「새 끝점 이름」 — 확인 ㉠): 지금 판정자 이름 `gpt-oss-120b` 는 **넷이 같은 문자열**이다 — 등록부 이름(`base_model.models.gpt-oss-120b`) = qverify `each_model {list: qa.gen.verifiers}` 의 run id = 산출 이름 꼬리(`qgen-cpt-pilot.gpt-oss-120b`·`qgen-cpt-confirm.gpt-oss-120b` — 끝난 두 단계, 그 머리 `verifier.name` = `gpt-oss-120b`) = spine 이 끝점 표를 찾는 이름(`runner._endpoint_env` — 파라미터 `model.name`). 고른 안과 버린 안:
   - **(가) 고름 — 끝점 표만 새 이름, 판정자 이름은 그대로**: pmodel.toml 에 `[endpoints."gpt-oss-120b-vertex"]`(gcp) + `stands_for = "gpt-oss-120b"` · `tools = ["respgen"]` → spine 이 respgen run 에만 이 표를 줌(§G5.5 ② 길 고르기). 기존 `[endpoints."gpt-oss-120b"]`(bearer)는 그대로라 생성 도구 다섯의 교차 판정이 그대로. 레시피·config·등록부·산출 이름·run id 불변 → 끝난 qverify 두 단계(`qverify_cpt_pilot`·`qverify_cpt_confirm`)는 **낡지 않음**(끝점은 기계 값 — run_key 밖). 무엇으로 판정했는지는 내용 칸 `verifier.served_model`(= `openai/gpt-oss-120b-maas`)·머리 `served.auth`·`served.endpoint_fp` 가 가름.
   - (나) 버림 — 등록부에 `gpt-oss-120b-vertex` 항목을 새로 두고 새 판정자 목록으로 새 run: 끝난 단계는 안 낡지만, 같은 가중치에 판정자 이름이 둘이 되어 하류(검토 시트·혼합 입력 이름·판정자 대조)가 이름마다 갈리고, 기존 목록 키 `qa.gen.verifiers` 를 바꾸면 그것을 each_model 목록과 파라미터 `verifiers` 로 읽는 끝난 실단계 둘(`qverify_cpt_pilot`·`qverify_cpt_confirm` ㉠ recipe.yaml)이 낡음 → 새 목록 키가 따로 필요. 판정자는 같은 모델(사람 결정 D2-1012·D2-1243 「옮기자」)이라 이름을 가를 이유가 없음.
   - 같은 run 을 기존 끝점으로 다시 돌리는 일은 없음(끝난 run 은 spine 이 재사용) — 끝점 비교는 ⑨ 의 **새 run id** 로.
3. **`served.py` 는 바꾸지 않음**(바꾸면 eval 사본도 바뀌어 eval 소스 지문이 바뀜). 새 모듈 둘:
   - `gcp_auth.py` — §G5.5 ③ 그대로(자격 증명 검사 · `google-auth` 로 서명·발급 · 우리 전송 어댑터 · 갱신 · single-flight). respgen 에만 있음(사본 없음 → 사본 동일성 시험 대상 아님 — 감사 VA7 해소).
   - 감싸개(이름 구현자 — 예 `served_auth.py`) 셋 — 모든 호출 자리(qvcalls · qvrun · qarun · selfrun · selfchecks — 2026-12-05 grep ㉠)가 `SV.endpoint_from_env`·`SV.Client`·`SV.precheck` 대신 이것을 부름:
     - `endpoint_from_env(command)` — `auth` 가 없거나 `bearer_env` 면 `SV.endpoint_from_env` 그대로. gcp 면 **명령이 `qverify`·`qanswer` 일 때만** `SV.Endpoint(url = {project_id} 를 채운 url, key_env = "" …)` + 인증 정보(`endpoint_name`·`credentials_env`·`serves_repo`) — 다른 명령(selfrw 끝점 교사)은 `endpoint_not_declared`(「Vertex 인증 끝점은 검증 호출에만」). 채운 url 을 허용 목록(spine.md §5.24 정규식에서 자리표 자리를 프로젝트 id 꼴로 바꾼 식)으로 다시 검사. `key_env` 를 빈 이름으로 두는 이유: 어떤 길로든 기본 `SV.Client` 가 gcp 끝점을 잡으면 인증 머리 없이 나가 401 로 멈출 뿐, 경로·토큰이 Bearer 로 새지 않게.
     - `client(ep)` — bearer 면 `SV.Client`. gcp 면 `SV.Client` 하위 클래스: `_send` 를 다시 써 ⓐ 요청마다 `gcp_auth` 토큰을 머리에 붙이고 401 한 번은 갱신 뒤 같은 요청 한 번 다시(§G5.5 ③) ⓑ **재지정을 따르지 않는 opener**(프록시 무시 · 3xx = 실패) ⓒ 실패 메시지 = 상태 코드 + 닫힌 사유만(§G5.5 ⑤ — 응답 글을 넣지 않음 · 글을 읽지 않으므로 gcp 400 은 문맥 초과(`length` — `PromptTooLongError`)로 가르지 않고 전송 실패 결측(`connect`)으로 셈: 검증 요청은 청크 + 질문이라 문맥 상한에 한참 못 미쳐 실제로 갈릴 일이 드묾(어림) — VX-0 기록의 `transport` 수로 확인) ⓓ 시도별 전송 수(429 · 5xx · 연결 실패 · 재요청 소진)를 셈 · `models()` 는 부르지 않고 선언값 `{"data": [{"id": model, "max_model_len": max_len}]}` · `server_version()` 은 None(재지 못함 — 지금 뜻).
     - `precheck(command)` — bearer 면 `SV.precheck()` 그대로. gcp 면 같은 꼴의 목록: `endpoint.declared`(표·프록시 변수·명령·허용 목록) · `endpoint.key`(자격 증명 경로 변수가 비지 않음 — `endpoint_key_missing`) · 새 `endpoint.credentials`(`load` — `endpoint_credentials_invalid`) · 새 `endpoint.auth_lib`(`google-auth` 설치 판 = `containers/infer-vllm/uv.lock` 판 — 환경 오류) · 새 `endpoint.token`(**시작 전에 토큰 한 번 발급** — 31B·검증 호출에 시간을 쓰기 전에 인증을 확인, `endpoint_token_failed`·`endpoint_unavailable`) · `endpoint.models`(선언값이면 대조가 늘 맞음). 시작 전 검사도 네트워크 단계 안에서만 돎(bearer 의 `endpoint.models` 호출과 같은 자리 — 감사 VA10 의 「발급 비대칭」은 엔진 쪽을 하지 않아 사라짐). 발급한 토큰은 같은 프로세스의 본 실행이 그대로 씀(`--precheck-only` 면 버림).
4. **형식 점검 ①(§35.11)**: 「끝점 모델 = 등록부 `repo`」 대조를 `serves_repo`(있으면) 대 등록부 `repo` 로 — 관리형 이름 `openai/gpt-oss-120b-maas` 가 등록부 `openai/gpt-oss-120b` 와 같은 가중치라는 선언은 이 기계의 pmodel.toml 이 함(사람 결정 D2-1243). 문맥 상한 대조는 선언값끼리라 늘 맞음(§G5.5 ⑦ `max_len`). ②~⑥ 은 그대로 — **실호출로 확인**(관리형 끝점이 `reasoning_effort` 최상위 칸 · 추론 글 분리(`reasoning_content`) · 구조 출력(`json_schema` strict 또는 도구 호출) · `max_tokens` = `verify_max_tokens` · 요청 칸 `seed`·`n` 을 받는지는 D2-1240 이 재지 않음 ㉢). 형식 점검 통과는 **판정 품질의 증거가 아님** — 그것은 ⑨ VX-0 이 봄(리뷰 081506Z ①).
5. **기록**: 산출 머리 `served{endpoint_model, max_len, models_sha256}` 은 그대로 · gcp 에서만 `auth: "gcp_service_account"` · `models_source: "declared"` · `endpoint_fp`(§G5.5 ⑦) · `auth_lib`(`google-auth` 판)를 더함 — bearer 산출 바이트 불변. 레코드 `verifier.served_model` = 끝점 표 `model`. url·프로젝트·계정·경로는 어디에도 쓰지 않음(§G5.5 ⑤). 시도별 전송 수(③ `client` ⓓ)는 실행 기록의 비용 줄 `respgen.attempt_cost` 에 칸 `transport{n_429, n_5xx, n_connect, n_exhausted}` 로 — gcp run 에서만(내용 밖 · 32 대 64 비교 재료).
6. **요청 몸통은 바꾸지 않음**: 관리형 끝점이 몸통의 어떤 칸(`seed`·`n`·`reasoning_effort`·`response_format` strict·`tools`)을 거부하면 형식 점검이 `verify_probe_failed` 로 멈추고 **그때 계약 판을 다시 정함**(칸을 조용히 빼면 장부 재료 `request_sha256` 과 결정성 뜻이 바뀜 — 구현자가 정하지 않음).
7. **열쇠·호환·재개**: 끝점 값은 열쇠 밖 → 끝난 qverify·qanswer 산출은 낡지 않음. 요청 장부 재료(`request_core`)에 서빙 이름이 없음. **재개**: §G5.5 ⑦ 의 끝점 표지를 덩이 부분 산출 폴더(`_partial/<열쇠>/<명령>/`)의 `endpoint.json` 에 두고, 표지가 다르거나 없으면 그 폴더를 이어 받지 않고 처음부터(`qvcalls.run_phase`·qanswer 의 주장 대조 덩이 — 31B 생성 덩이는 대상 밖) — 판 1 의 운영 규칙 「한 run 안에서 끝점을 바꾸지 않음」을 도구가 지키게 함(리뷰 081506Z ②). 산출 사후 검사에 `respgen.no_endpoint_secrets`(§G5.5 ⑤ — gcp run 만). respgen 소스가 바뀌므로 `[compat] commands` 여덟이 덮음 — **★ 커밋 조건**: ⓐ 지금 있는 호환 골든 시험 전부(rewrite·selfgen·selfrw·rejection·qgen·qverify·qanswer — content_id 같음, 죽였다 재개 시험 포함) 통과 ⓑ `pmodel status` 전후 respgen 단계 낡음 0 ⓒ respgen run 이 도는 동안 커밋 금지 ⓓ 이 회차 시작 때 작업 트리에 남은 다른 회차의 respgen 미커밋 변경이 먼저 커밋되거나 정리된 뒤 시작(구현 회차 시작 때 `git status` 로 확인). `contract_version` 은 올리지 않음(bearer 출력 규칙 불변 · gcp 칸은 새 run 에만).
8. **tool.toml**: `[errors]` 에 `endpoint_credentials_invalid`·`endpoint_token_failed`(§G5.5 ④ 문구 — 생성 엔진 정본 `errors.ERRORS` 는 건드리지 않음, 감사 VA1 해소) · 시작 전 항목에 `endpoint.credentials`·`endpoint.auth_lib`·`endpoint.token`(qverify·qanswer 의 끝점 항목 목록) · qverify·qanswer 사후 검사에 `respgen.no_endpoint_secrets` · `dev_commands` 에 `qv-compare`(⑨) · `[engines.openai_http]` 머리 주석에 「인증 꼴 둘 — §G5.5」. 매개변수·산출 선언은 그대로(⑨ 의 `inspect-sheet` 선택 파라미터 하나 말고). 실행 이미지 `pmodel/infer-vllm` 잠금에 `google-auth`·`pyasn1-modules`·`pyasn1`(§G5.5 ③).
9. **첫 확인 VX-0 = 판정 동일성**(리뷰 081506Z ① — 형식 통과가 아니라 「끝점을 바꿔 채택 판정이 달라지나」 · 대량 검증 전):
   - **표본**: 기존 끝점(외부 서버 gpt-oss — 산출 머리 `served.endpoint_model = openai/gpt-oss-120b` ㉠)의 판정 장부가 있는 **비기출 학습 후보** 둘 — `qgen-cpt-pilot-cands`·`qgen-cpt-confirm-cands`(청크 원천 = 법령·행정규칙·판례·경찰 교재·매뉴얼·KCI ㉠ recipe `chunk_qgen_pilot` · 기출·봉인 평가 문항 아님). 검증까지 간 후보는 두 산출 머리 counts 로 어림 약 120 ㉠(정확한 판정 모집단은 `qv-compare` 가 셈). 봉인·개발 기출은 쓰지 않음.
   - **고정**: 요청(같은 입력 → 같은 `request_sha256` — 비교 명령이 대조) · 판정 규칙(`qv-1`·같은 `qa.gen.verify` 잎) · 이 기계 pmodel.toml 의 Vertex 표 `max_concurrency = 32`. 바뀌는 것은 끝점 표 하나.
   - **배선**(배선 회차 몫 — 이 회차는 레시피를 고치지 않음): 두 qverify 단계에 run 둘씩 — `vx0a`·`vx0b`(같은 consumes·params_from_config, 산출 이름 `qgen-cpt-pilot-vx0a` 등 · `enabled_by` 는 새 켬 키). run id 가 달라 run_key 가 달라 끝난 run 을 재사용하지 않고, 끝난 run 은 그대로. `vx0b` 는 Vertex 의 **자기 뒤바뀜**(온도 1.0 맹검 풀이의 표집 흔들림 — 같은 끝점 두 번)을 재는 기준선.
   - **비교 명령** `python -m pmodel_respgen qv-compare <A> <B> [--json]`(개발 명령 · 읽기 전용 · 규칙 `qv-cmp-1` · 글은 읽지도 내지도 않음): 두 qverify 산출의 판정 모집단(둘 다 검증 호출까지 간 후보) 수 · **채택→탈락 수 · 탈락→채택 수**(따로) · 처분은 같고 사유만 다른 수 · 결측(`verify_missing`) 차이 · 호출 단위 맹검 답 일치율·유일성 판정 일치율 · 뒤바뀐 후보 id 목록 · 요청 sha 가 다른 호출 수(0 이 아니면 「고정 실패」로 끝 코드 2). 끝 코드 = 읽음 0 · 못 읽음·고정 실패 2.
   - **기록할 값**(조율자 장부): 교차(기존 대 `vx0a`)와 자기(`vx0a` 대 `vx0b`) 각각의 뒤바뀜 두 방향 수와 비율(분모 = 판정 모집단) · 결측 수 · `transport` 수.
   - **qanswer 주장 판정**: 기존 끝점의 qanswer 장부가 아직 없음 ㉠(respgen 산출 목록에 qanswer 산출 없음) → 첫 SFT 파일럿 qanswer 에서 잼 — 외부 서버가 살아 있으면 같은 입력으로 두 끝점(Vertex 표를 잠시 주석으로 둔 run 과 둔 run — run id 둘), 아니면 Vertex 두 번 자기 일치만. 기록 = 주장 판정(넷 — §35.12 ④)이 바뀐 주장 수와 그로 채택이 바뀐 응답 수.
   - **판정 기준(사람 결정 D2-1257)**: 교차(기존 대 `vx0a`) qverify **채택→탈락 + 탈락→채택 ≤ 5%**(분모 = 판정 모집단)이면 대량 검증을 Vertex 로 전환 · 넘으면 전환하지 않고 원인을 보고해 사람이 다시 정함(자기 뒤바뀜 `vx0a` 대 `vx0b` 는 원인 보고의 재료 — 기준에 넣지 않음). 뒤바뀐 후보는 전환 여부와 무관하게 모두 **inspector 맹검 재판독**(§35.26 — 어느 판정이 맞는지): `inspect-sheet` 에 선택 파라미터 `focus_ids`(`qv-compare --json` 산출 파일의 경로·sha256 — 주면 층화 표집 대신 그 id 전부, 주지 않으면 resolved params 에서 칸이 빠져 지금 바이트 그대로 — 35.29 규칙).
   - **그 뒤 동시 상한 32 대 64**(사람 결정 D2-1250 의 조건 — Q2-293): VX-0 를 통과한 뒤 같은 Vertex 표·같은 표본·같은 검증 설정(출력 상한 `verify_max_tokens` 그대로)에서 `max_concurrency` 만 64 로 바꾼 run 하나(`vx0c`)를 더해 `vx0a` 와 비교 — 처리량(검증 출력 토큰 ÷ 벽시계) · 429 수 · 재요청 소진(결측 `connect`) 수 · 채택 한 건당 검증 토큰. 429·소진이 늘면 32 로 되돌리고 보고(조율자 운용).
10. **§35.21 의 gpt-oss 줄**(「외부 끝점 · 동시 32 · 시간 한도 900초」)은 낡음 — 끝점 주소·동시 상한·시간 한도의 정본은 이 기계 pmodel.toml(동시 상한은 사람 결정 D2-1250 — Q2-293). 관리형으로 옮기면 지역 GPU 를 잡지 않으므로 31B 생성·학습과 겹쳐 돌 수 있다는 결론은 그대로.
11. **구현 회차 R-vx 범위와 순서**(어림 — 실측 아님): ⓐ spine-builder — spine.md §5.24 판 2(작업 트리에 판 1 구현이 진행 중 — 길 고르기·`env_file` 규칙·gcp `list_models` 거부·`endpoint_name` 을 더함, 약 0.5) ⓑ 이미지 — `containers/infer-vllm` 잠금에 `google-auth` 셋(공급망 규칙 확인 · 약 0.25) ⓒ tool-builder — respgen `gcp_auth.py` + 감싸개 + 호출 자리 + 재개 표지 + 비밀 사후 검사 + `qv-compare` + `inspect-sheet focus_ids` + tool.toml(약 1.5) ⓓ test-engineer 분리 — §G5.5 ⑥ 전부(약 0.5~1) ⓔ 조율자 — pmodel.toml 표 더하기(아래)와 .env 에 자격 증명 경로 변수 한 줄, 레시피 VX-0 run 배선, VX-0(기준 D2-1257) → 32 대 64 비교. 생성 엔진 판 올림이 빠져 합계 어림 **약 3 실작업일**. ⓐ·ⓑ 병렬 가능, ⓒ 는 ⓑ 뒤.
12. **pmodel.toml 변경안(값만 — 조율자·사람이 적용, 이 회차는 고치지 않음)** — 기존 `[endpoints."gpt-oss-120b"]` 는 **건드리지 않고** 새 표 하나를 더함:

```toml
[endpoints."gpt-oss-120b-vertex"]   # VX-auth-fix(사람 결정 2026-12-05 D2-1243): respgen 검증만 Vertex AI 관리형으로 — 생성 도구 다섯의 교차 판정은 위 gpt-oss-120b 표 그대로
stands_for = "gpt-oss-120b"         # 대신하는 등록부 이름(판정자 이름·run id·산출 이름은 이 이름 그대로)
tools = ["respgen"]                 # 이 표를 받는 도구(지금 받을 수 있는 도구는 respgen 하나)
url = "https://aiplatform.googleapis.com/v1/projects/{project_id}/locations/global/endpoints/openapi"   # {project_id} = 자격 증명 파일의 project_id(도구가 채움). 지역 고정은 locations/us-central1 + 호스트 us-central1-aiplatform.googleapis.com
auth = "gcp_service_account"
credentials_env = "PMODEL_GCP_SA_FILE"   # .env 에 PMODEL_GCP_SA_FILE=<서비스 계정 키 파일의 절대 경로 — 저장소 밖> 한 줄(파일 권한 600)
model = "openai/gpt-oss-120b-maas"
serves_repo = "openai/gpt-oss-120b"     # 등록부 repo 와 같은 가중치라는 이 기계의 선언(형식 점검 ①)
list_models = false
max_len = 131072                          # 선언값 — 구글 관리형 gpt-oss-120b 사양(global) ㉡ 리뷰 081506Z ⑤ 인용 · 적용 전 조율자가 그 문서로 다시 확인
max_concurrency = 32                      # VX-0 은 32 고정 → 32 대 64 비교 뒤 64(사람 결정 D2-1250 — 429·재요청 소진이 늘면 32 유지)
timeout_s = 900
# 되돌리기: 이 표를 통째 주석으로 → respgen 도 위 bearer 표로 돌아감(끝난 산출은 낡지 않음)
```
   이 변경은 구현 회차 ⓐ 가 끝난 **뒤**에만(지금 커밋된 spine 은 새 키를 모르는 키로 거부해 pmodel.toml 을 읽지 못함 — 모든 `pmodel` 명령이 멈춤). 판 1 변경안의 「되돌리기(지역 서빙) max_len 32768」 줄은 낡은 값(감사 VA11 — 지역 서빙 131072 D2-1217 ㉢ 장부)이라 지움 — 기존 표를 건드리지 않으므로 되돌리기 줄이 필요 없음.

### 35.35 담금질 문답 대량 생산 `qg-mass-1` — 원문과 같은 양(1:1) 설정 · 1:1 소표본 확인 · 첫 청크 목록과 생성 순서 · 샤드 생산 배선(계약 문안 2026-12-05 QG-mass 회차 · contract-designer · 사람 결정 D2-1229(담금질 문답 필수) · D2-1231(사전학습 도메인 청크 전부) · D2-1251(원문 청크 바로 뒤에 그 청크 문답 전부) · D2-1253(법령 20 : 판례 35 : 논문 29 : 매뉴얼+교재 16 · 원문 1회) · D2-1255(늘 닫힌책 꼴) · D2-1257(목표 = 원문과 같은 양) · D2-1246(품질을 떨어뜨리는 방식 변경 금지) · D2-1256(31B 로컬 8장) · D2-1243(검증 Vertex gpt-oss) — 구현 회차 R-qg-mass-a · R-qg-mass-b 대기)

> **적용 · 호환**: 이 절은 **새 단계만** 다룬다. 끝난 단계(파일럿 · 확인 · 서빙 벤치)가 읽는 잎(`qa.gen.cpt` · `qa.gen.rev2` · `qa.gen.bench` · `sft.selfrw.teacher_*`)은 그대로 두고, 값은 새 덩이 `qa.gen.qty`(1:1 소표본 = 생산 설정의 정본) · `qa.gen.mass`(목록 · 샤드) · `qa.gen.inspect.cpt_qty` 에만(교훈 32 · 39). 생성 규칙(지시문 · 꼴 · 코드 검사 · 검증 · 거름 권한)은 바꾸지 않는다 — 바뀌는 것은 **양 손잡이 하나(청크당 계획 사실 상한)와 그 양을 담을 출력 한도**뿐이고, 규칙 판은 이미 구현된 판 3(`qg-gen-3` — KCI 출처 검사는 보고만 D2-1236)을 그대로 쓴다. **respgen 생성 코드는 바꾸지 않음**(② 한도는 기존 파라미터) — 새 코드는 chunk `select`(generation-common §G2.5)와 respgen 보고 둘(③ 지표 · ⑥ 5 집계)뿐.
> **수치 출처**: ㉠ = 이 회차가 산출에서 직접 셈 — 확인 후보 `respgen/qgen-cpt-confirm-cands/d5beda241975`(measures · `calls` 장부) · 확인 검증 승인 산출 `qgen-cpt-confirm.gpt-oss-120b`(records · measures) · 판정 반입 `qgen-cpt-confirm-inspection/cdf7707d6d2a`(coverage) · 판정 파일 `work/inspect/f36b8f686ba3/s015~s035`(사실 목록 세션 — 사실 **개수만** 셈) · 청크 승인 산출 v3 다섯에 rel-1 판정기(mix `relmix.Grader`)를 config `cpt.relevance_pilot.relevance` 로 돌린 셈. ㉡ = 장부 원문. 「설계 어림」은 실측이 아님.

**1. 지금 양이 왜 적은가 — 확인 표본 깔때기(㉠ · 24 청크 · 보존 3 청크를 뺀 계획 21)**

| 단계 | 값 | 뜻 |
|---|---|---|
| 계획 사실(상한 6) | 95 — 사실을 낸 18 청크 가운데 **13 청크가 상한 6 에 닿음** | 상한이 양을 묶음 |
| 판독자(inspector)가 센 출제 가능 사실 | 277 / 21 청크 — 청크당 p50 11 · p90 약 25 · 최대 40 · 0 인 청크 3 · 원천별 청크당 행정규칙 17.8 · 법령 21(1 청크) · 매뉴얼 8.3 · 교재 26 · KCI 7.8 · 판례 4.3 | 상한 6 의 2~4 배 |
| 계획 코드 확인을 지난 사실 | 67(0.705) | 상한과 무관한 거름 |
| 자리(사실 × 꼴) | 77 = **사실당 1.15 꼴**(설정 `forms_per_fact` 2) — 사실 67 가운데 42 가 코드 후보 없음(`cand_null` → 계획 지정 구절의 `span_q` 한 꼴만) | 「사실당 서로 다른 꼴 2」는 설정이지 실현이 아님 |
| 검증 통과 | 60 = 자리당 0.78 | |
| 문답 글 ÷ 원문 글(글자) | 렌더 어림(물음 + 보기 + 답 + 답에 없는 근거 문장 + 꼬리표 12자) 문답 하나 평균 220자 · 원문 청크 평균 1,852자 → 합 비 **0.30** · 청크별 p50 0.21(0 인 청크 7) | 1:1 의 약 ⅓ |
| 31B GPU | 17,266.5 초 → 청크당 719 · 자리당 224(덩이가 덜 찬 소표본 단가) | |

→ 양을 묶는 것은 ⓐ **계획 사실 상한 6** 과 ⓑ 계획 호출 출력 한도(생각 + 보이는 글 4,096 — 보이는 글이 사실당 평균 120 토큰 ㉠ 이라 사실이 늘면 생각이 먼저 잘림: 지금도 첫 계획 호출 21 가운데 5 가 생각 상한에 닿아 생각 끔 재시도 ㉠). 「사실당 2 꼴」은 이미 설정값이고 실현이 1.15 인 원인은 꼴 배정 규칙(코드 후보 없는 사실 = `span_q` 하나)이라 **양 설정이 아니라 규칙**이다 — 이 회차는 바꾸지 않는다(D2-1246 · ④ ⓠ4 가 모자라면 다음 회차 후보).

**2. 1:1 양 설정 `qg-qty-1`(새 덩이 `qa.gen.qty` — 값은 ⑩ 사람 값 · 품질 기준 · 검사 그대로)**

| 손잡이 | 지금(확인 run) | 1:1 소표본 · 생산 | 근거 |
|---|---|---|---|
| `max_facts_per_chunk`(프로필) | 6 | **32**(사람 값 — Q2-271 대체 추천) | 판독 사실 수로 21 청크 가운데 20 청크를 자르지 않음(최대 40 만 자름) · 지시문 「많아야 N 개 … 개수를 채우려고 지어내지 않는다」 그대로 — 상한은 폭주 막이이지 목표가 아님 |
| `forms_per_fact` | 2 | 2 그대로 | 「한 사실에 서로 다른 꼴 둘」 = 지금 설정. 실현을 올리는 것은 규칙 변경(①) |
| `overgen` · `blind_solves` · 꼴 표 · `checks_report_only` · `verify` · 감사 | 확인 run 값 | **그대로**(꼴 표 = `qa.gen.rev2.cpt.forms` — 법령 · 행정규칙에 `span_q`) | D2-1246 |
| 규칙 판 `gen_rule` | qg-gen-2 | **qg-gen-3** + `source_specific_report_only: [kci]`(D2-1236) · chunk `doc_head: true` | 출처 특정(D2-1219) — 대량 생산에 쓸 판. 이 소표본이 판 3 의 첫 CPT 실행이므로 §35.32 강등 규칙(원천별 잘못 버림 > 0.5 → 다음 run 부터 보고만)도 여기서 잰다 |
| 생각 + 보이는 글 상한 `think_max_new` | 4,096(`sft.selfrw.teacher_think_max_new`) | **10,240**(새 잎 `qa.gen.qty.think_max_new`) | 사실 32 × 120 토큰 ≈ 3,840 + 지금 계획 생각 p90 약 3,800 ㉠ + 여유 — 계획이 사실을 다 적기 전에 잘리지 않게(잘리면 생각 끔 재시도 = 품질 쪽으로 나쁜 길) |
| 문맥 `engine_max_model_len` | 10,240 | **16,384**(새 잎) | 프롬프트 한도 = 문맥 − `think_max_new` = **6,144 그대로** → `prompt_too_long` 로 건너뛰는 청크 집합이 지금과 같음 |
| 보이는 답 상한 `max_new` | 1,024 | 그대로 | 생성 호출의 보이는 JSON 상한 |
| 서빙 손잡이 | — | `qa.gen.serve`(서빙 벤치 승자 — R-qg-serve · 조율자가 장부와 함께 기록) | 품질 중립(§35.33 ③ 재현 · ④ ±15% 경보) |

- **`think_max_new` 를 계획 호출만이 아니라 모든 호출에 올리는 까닭(설계 범위 안의 결정 — 장부 기록 요청)**: respgen 에는 계획 전용 상한이 없다 ㉠(`qgrun.plan_reqs` 의 상한 = `think_max_new`). 새 파라미터를 만들면 respgen 구현을 기다려야 해 소표본이 R-qg-serve · R-vx 뒤로 밀림. 생성 · 재풀이 호출에 미치는 효과 = **지금 생각 상한에 닿아 생각 끔으로 다시 하던 호출(생성 첫 호출 154 가운데 11 ㉠)이 끝까지 생각함** — 품질을 낮추지 않는 쪽이고 비용 차이는 ④ 가 잰다(`funnel.retry_think_off` · `respgen.qgen.timing`). 문맥을 함께 올려 프롬프트 한도를 6,144 로 지키므로 건너뛰는 청크는 바뀌지 않음. 31B 가 문맥 16,384 에서 뜨는지 · 선점이 느는지는 ④ 의 기동 점검과 `timing.preemptions` 로 확인(서빙 승자가 장 하나 엔진이면 KV 여유가 가장 작음 — 선점이 크면 조율자가 보고).
- **사실이 적은 청크**: 상한은 「많아야」 — 계획이 0~몇 개면 그대로(지어내지 않음 · 빈 계획 사유 `empty_reason` 기록 그대로). 청크별 문답 수 하한 · 채우기 규칙은 두지 않음(D2-1257 「가진 만큼」).
- **설계 어림(검증 전 — ④ 가 잼)**: 판독 사실 수(상한 32 로 자른 평균 12.9) × 계획 거름 0.705 × 1.15 꼴 × 자리당 통과 0.78 ≈ **청크당 통과 8.1**(지금 2.5) → 문답 글 ÷ 원문 글 ≈ 0.96. 원천별로 크게 갈림(교재 · 법령 · 행정규칙 > 1 · 판례 · KCI < 0.5 — 판독 사실 수 차이).

**3. 「원문과 같은 양」 지표 `cpt-len-1`(qverify 새 measure `respgen.qverify.cpt_len` — `mode: cpt` run 만 · 보고 칸 · 거름에 쓰지 않음)**

- **정의**: 청크 c 마다 `q_c` = 그 청크의 채택 문항(qverify 처분 pass · pass_split)을 CPT 렌더 꼴로 센 토큰 합 · `s_c` = 청크 글 토큰 · 토크나이저 = qverify 소비 역할 `student`(지금 `gemma-4-12b-it` — 학습 출발 기반 판과 같은 토크나이저인지는 구현 회차가 확인) · BOS/EOS · 대화 틀 없음.
- **렌더 꼴의 정본 = mix 의 CPT 생성 문답 글**(`blendmix` 의 생성 문답 렌더 — `cpt.qa_answer_render` 값). respgen 은 같은 글을 만들지 않고 **조각 토큰을 더해 어림**: 물음(+ 보기 줄) + 답(+ 보기 문자) + 근거 문장(답 꼴 `span_sentence` 이고 답에 그 글이 없을 때) + 문항당 꼬리표 상수 `k_label`(구현 회차가 mix 꼬리표 글을 같은 토크나이저로 센 값 — 사본 대조 시험). mix 판 17 이 렌더를 바꾸면 이 규칙도 판을 올림(`cpt-len-2`) — 정확 값은 혼합 산출 measure(mix 판 17 몫)로 대조.
- **칸**: `{rule = cpt-len-1, tokenizer, k_label, chunks = 다룬 청크(부칙 · 보존 · prompt_too_long 은 excluded 로), excluded{addenda, held, prompt_too_long}, qa_tokens = Σq_c, src_tokens = Σs_c, ratio = Σq ÷ Σs, ratio_no_evidence = 근거 문장을 뺀 비(⑩ ② 결정 전 병기), per_chunk{p10, p50, p90, zero_share}, bins{"0", "0-0.25", "0.25-0.5", "0.5-0.75", "0.75-1", "1-1.25", "1.25-1.5", "1.5-2", "2-3", "3+"}(청크 수 — 왼쪽 닫힘 · 샤드끼리 더할 수 있게 고정 칸), by_source{<원천>: {chunks, qa_tokens, src_tokens, ratio, zero_share}}, vs_plan{facts_per_chunk{p50, p90}, cap_hit = 계획 사실이 상한에 닿은 청크 수}}`(vs_plan 재료 = 후보 산출의 facts — qverify 가 이미 읽는 입력).
- **판정 아님**: 1:1 은 목표(가진 만큼)라 막지 않음. ④ ⓠ4 와 ⑥ 5 집계가 이 칸을 읽음.

**4. 1:1 소표본 확인 `qg-qty-1` — 값을 생산에 쓰기 전 한 번(사전 등록 · 판정 값은 결과 보기 전 사람이 고정 — ⑩ ③)**

- **표본** `qgen-qty-chunks`(chunk `select` — §G2.5): 층마다 `per_stratum` **6 → 36 청크**(⑩ ④) · 새 씨앗(뽑기 전 장부) · **제외 = 개발 48 + 확인 24**(새 제어 입력 여럿 `exclude_sets` ← `qgen-pilot-chunks@v1` · `qgen-confirm-chunks@v1` — 기존 `sample` 의 `exclude_chunks` 는 하나뿐이라 둘을 못 뺌) · 부칙 제외(`qa.gen.rev2.exclude_doc_kinds`) · `doc_head: true`. 층 자격은 **생산 모집단과 같게** rel-1 등급으로 — 법령 = `core_law` · `police_law` · 행정규칙 = `police_admrul` · 판례 = `criminal_judgment` · 매뉴얼 · 교재 = `police_docs` · KCI = `kci`(앞 넷 = 파동 1 모집단 · 판례 · KCI = 다음 파동 참고 층). `short` 조각도 넣음(생산은 짧은 청크도 혼합에 들어가므로 — `sample` 과 다른 점).
- **설정**: ② 표 전부 + 생성 씨앗 `qa.gen.pilot.seed`(바뀌는 것 = 표본 · 규칙 판 · 양 · 한도 · 서빙) · 엔진 = `qa.gen.serve`(장 8). 1:1 이면 청크당 요청이 약 4 배라 36 청크를 엔진 8 에 나눠도 덩이가 덜 비지만(설계 어림 — 자리 약 10.4 × 후보 2 × 36 ≈ 생성 요청 750 + 재풀이) 덩이 점유는 `respgen.qgen.timing` 으로 보고하고, 원천별 단가는 「소표본 단가 — 과대일 수 있음」으로 적음.
- **단계**: `chunk_qgen_qty` → `qgen_cpt_qty`(`--limit` 기동 점검은 승인 안 함 — 전체 산출만 승인) → `qverify_cpt_qty`(끝점 = 그때 켜진 표 — Vertex 준비 전이면 지역 서빙 표로 돌려도 같은 열쇠 · ⑩ ⑤) → `inspect_sheet_cpt_qty` · `inspect_import_cpt_qty`(축 `qg-insp-2` · 비율 = Q2-278 결정 D2-1189 값을 새 잎 `qa.gen.inspect.cpt_qty` 에 · 청크 층 두 세션 규칙 그대로).
- **판정 둘(사전 등록 — 값은 ⑩ ③ 추천)**:
  - **ⓖ 생성 판정**(qgen 산출만 — 검증 전에 볼 수 있고 ⑩ ⑤ 「대량 생성 시작」의 재료): ⓖ1 계획 첫 호출 잘림 몫 ≤ 확인 run 의 5/21(0.24) ⓖ2 코드 검사 통과 몫(kept ÷ candidates) ≥ 확인 run 0.79 − 0.10 ⓖ3 계획 사실이 상한 32 에 닿은 청크 ≤ 10% ⓖ4 원천별 31B GPU 초 ÷ 청크 — 판정 아님, 일정 재어림 재료(§35.33 ⑦ 식).
  - **ⓠ 품질 · 양 판정**(검증 + inspector 뒤 — 생산 설정 채택): ⓠ1 검증 통과층 `answer_correct` 결함 몫 ≤ 0.10(확인 2/28) ⓠ2 **대응 없는 문항 몫**(채택 문항이 판독자 사실 목록의 어느 사실에도 대응하지 않음 — 반입 `coverage.items_unmapped` ÷ 청크 층 문항) ≤ 0.10(확인: 대응 못 한 문항 2 · 판독 사실 가운데 덮인 49 ㉠ — 분모 「청크 층 문항 수」는 반입 칸에서 구현 회차가 확정) — 상한을 올려 「사소하거나 지어낸 사실」이 늘었는지의 직접 재료 ⓠ3 `question_determinate` · `scope_kept` · `language` 결함 몫 합 ≤ 확인 값 + 0.05(같은 축 판 2 — `closed_book_named` 는 판 3 출처 규칙이 겨냥하므로 하위 코드 A2 와 나머지를 갈라 **보고만**) ⓠ4 양: 파동 1 층(법령 · 행정규칙 · 매뉴얼 · 교재)의 `cpt_len.ratio` 가 0.7~1.5 면 그대로 채택 · 0.7 미만이면 채택하되 원인(계획 누락 · 꼴 없음 · 검증 탈락 — 깔때기 단계 셈)을 보고하고 「코드 후보 없는 사실에 둘째 꼴」 규칙 회차를 사람에게 물음 · 1.5 초과면 사람이 상한을 다시 정함.
  - **귀속 금지**(교훈 35): 이 run 은 규칙 판 · 양 · 한도 · 서빙 · 모집단이 함께 바뀜 → 판정은 「생산 설정 전체가 받아들일 만한가」이고 상한 하나의 효과로 적지 않음. 판독 포괄률(`coverage.share` — 확인 17.7%)은 보고.
- **통과 뒤**: 생산 단계는 `qa.gen.qty` 덩이를 **그대로 읽는다**(사본 없음 — 같은 잎을 읽는 것이 「확인한 설정으로 생산」의 증거). 탈락 · 값 변경이면 새 덩이(`qa.gen.qty2`)와 새 소표본(끝난 소표본 run 을 낡게 하지 않음).

**5. 첫 청크 목록과 생성 순서 `qg-order-1`**

- **원칙**(D2-1253 원문 1회 · D2-1251 그 청크의 문답 전부): 혼합에 들어가는 청크는 문답을 전부 달고 한 번 나옴 → **혼합에 들어갈 것이 확정된 청크의 문답은 나중 혼합 결정으로 버려지지 않는다**. 그래서 순서 = 포함이 확정된 등급부터.
- **파동 1(지금 확정 — 목록 `qgen-mass-w1-chunks`)**: rel-1(config `cpt.relevance_pilot.relevance` — 값 한 곳 · 끝난 재배합 시범이 읽는 덩이라 바뀌지 않는 잎) 등급 기준 ㉠:

| 층 | 등급 | 청크 ㉠ | 까닭 |
|---|---|---|---|
| 매뉴얼 · 교재 · 수사 교재 | `police_docs` | 17,484(14,370 · 2,958 · 156) | 묶음 16% = 2,304만 토큰 > 원문 약 1,927만 ㉡ D2-1253 → 전부 들어감 |
| 법령 본문 — 기출 핵심 38(+ 시행령 · 시행규칙) | `core_law` | 1,069 | 법령 묶음 2,880만 가운데 경찰 직접 414만 ㉡ 은 전부 들어감 |
| 경찰 소관 법령 · 형사 특별법 | `police_law` | 839 | 〃 |
| 경찰 소관 행정규칙(본문 · 별표) | `police_admrul` | 2,747(부칙 768 은 출제 제외 D2-0496 — 원문으로만 들어감) | 〃 |
| 계 | | **22,139**(글자 약 3,800만 ㉠) | 직접 법령 4,655 + 부칙 768 = 5,423 → D2-1205 「법령+행정규칙 5,423」과 맞음 |

- **개발 48 · 확인 24 청크를 빼지 않음**(추천 — ⑩ ⑥): 파동 1 등급 안에 47 청크 ㉠(핵심 7 · 경찰 소관 4 · 행정규칙 12 · 매뉴얼 12 · 교재 12). 이 청크들도 혼합에 원문으로 들어가므로 생산 규칙의 문답이 있어야 하고, 판 1 · 2 문답(상한 6 · 판 3 이전)을 섞으면 규칙이 갈림. 규칙 개발의 독립성은 다음 개발 회차가 **새 독립 표본**으로 지킴(§35.26 ⑧ 「같은 청크 재사용 금지」는 판정 표본 사이의 규칙). 1:1 소표본 36 청크도 같은 까닭으로 생산 목록에 남김(0.2% — 같은 설정으로 다시 만듦).
- **파동 2 이후(혼합 판 17 설계 회차가 정할 자리 — 여기선 순서 규칙만)**: 경찰 직접 밖 법령(관련성 기준) · 판례(형사 직접 약 5,972만 가운데 5,040만 ㉡) · 논문(3.11억 가운데 4,176만 ㉡)은 **표집 등급**이라 어느 문서가 들어갈지가 혼합 결정에 달림. 규칙: ⓐ 혼합 판 17 은 표집 등급의 문서 고르기를 **문답 생성 결과와 무관한 문서 id 해시 순 앞에서부터**로 정하고 그 순서를 생성 전에 낼 수 있게 한다(요구 — mix 판 17 회차에 전달) ⓑ 생성은 같은 해시 순 앞에서부터 파동 · 샤드로 — 그러면 만든 문답은 늘 혼합이 고를 앞부분이고, 문답 토큰을 묶음 몫에 세는 경우(D2-1253 해석)에도 몫이 차는 지점에서 멈추면 버리는 것은 마지막 샤드 꼬리뿐 ⓒ 등급 규칙이 바뀌어 새로 들어온 청크는 다음 파동 목록(앞 파동 목록을 `exclude_sets` 로 뺌) — 끝난 파동 목록 · 샤드는 고치지 않음.

**6. 대량 생산 배선**

1. **산출 정체 = 샤드마다 산출**(합치는 단계 없음): 목록(파동 하나 · 사람 승인) → 샤드 조각 산출 K 개(chunk `select` + `shard-1` — 목록을 판 고정 `@v<N>` 으로 받음: 목록 단계가 설정 변경으로 낡게 보여도 샤드 열쇠는 그대로) → 샤드마다 qgen 산출 · qverify 산출. mix 는 `qa` · `chunks` 역할이 이미 여럿(`many = true` ㉠ mix tool.toml)이라 샤드 산출을 그대로 받음. 까닭: 한 run 으로 2만 청크를 돌리면 ⓐ 실패 · 승인 · 검증의 단위가 몇 주짜리 하나가 되고 ⓑ respgen 커밋 창이 없어지며(아래 7) ⓒ 검증을 앞 샤드부터 시작할 수 없음.
2. **샤드 규칙 `shard-1`**(§G2.5): 목록의 청크를 sha256(`shard:<seed>:<청크 id>`) 오름차순으로 세워 `shard_size` 개씩 끊음 — 샤드마다 원천이 고르게 섞여 첫 샤드 실측이 파동 전체의 단가 · 양을 대표(spine 외삽 2 배 알림 그대로). **`shard_size`(설계 범위 — 기계 값)** = 1:1 소표본의 31B GPU 초 ÷ 청크 c 로 「8 장 약 하루」 ⌊8 × 86,400 ÷ c ÷ 250⌋ × 250(하한 500 · 상한 2,000). 파동 1 이 22,139 청크면 c = 2,000~4,000 초에서 샤드 약 13~26 개(설계 어림).
3. **레시피 꼴**(spine 제약 ㉠): 레시피엔 리터럴 파라미터 자리가 없어 샤드 번호는 설정 잎 표 `qa.gen.mass.w1.shard_index{s000: 0, …}`(기계 값)에서 읽음 · 샤드 조각 단계 하나(run K) · qgen 단계 하나(run K — `s000` …) · **qverify 는 each_model 이라 run id = 판정자 이름 → 샤드마다 단계 하나**(`qverify_mass_w1_s000` …) · 그 단계 이름을 `compute.network_stages` 에(Vertex 길 — D2-1243 배선 규칙 그대로) · 집계 단계 하나.
4. **실패 · 재개**: ⓐ run 안 — qgen 은 덩이마다 부분 산출을 쓰고 다시 돌리면 다 쓴 덩이를 이어 받음 ㉠(`qgrun.run_phase` — 덩이의 요청 id 목록이 같을 때만). 덩이 규칙이 `even` 이면 덩이 구성이 엔진 수에 매여 장 수가 바뀌면 이어 받지 못함 → 생산은 **서빙 벤치 2차에서 재현을 통과한 `group_rule: fixed`** 를 쓰고(엔진 수가 바이트 · 이어 받기와 무관 — §35.33 ③ ⑤), 통과하지 못했으면 파동 동안 장 수를 고정 ⓑ 샤드 — 사후 검사 실패 · 이상(data-engineer 자동 검사)이면 그 샤드만 승인하지 않고 원인 보고. 같은 설정으로 다시 돌리면 같은 바이트라 무의미 → 고침이 필요하면 그 샤드만 새 run id(예 `s007_r2`)와 고친 설정으로, 장부에 적음(다른 샤드는 그대로) ⓒ 엔진 멈춤 · 장비 장애 = ⓐ 로 이어 받기 ⓓ 다른 단계를 다시 돌리거나 무효화하지 않음(D2-0048).
5. **진행 집계**: ⓐ 실행 중 = `pmodel status --stage qgen_mass_w1`(끝난 샤드 run 수) + 샤드 measure(`respgen.qgen.counts` · `cost` · `timing`) ⓑ 검증 뒤 = 샤드 qverify measure(`counts` · `cost` · `cpt_len`) ⓒ **묶어 보기** = respgen 새 명령 **`qg-tally`**(읽기만 — 샤드 qverify 산출 여럿을 받아 measure 만 더함: 샤드 수 · 청크 · 채택 · `cpt_len` 합과 칸(bins) 합 · 원천별 · 31B GPU 초 누계 · 남은 청크(목록 청크 − Σ 샤드 청크) · 남은 일수 어림(누계 단가 × 남은 청크 ÷ 8 장)) — 끊는 지점마다 run 하나(`upto_<k>` — 그때까지 검증이 끝난 샤드를 소비 목록에 · 마지막 `all`). 사후 검사 `tally.partition`(`all` 만 — 샤드 번호 0..K−1 이 하나씩 · 청크 수 합 = 목록 청크 수).
6. **GPU 8 장 배치**: 샤드 run 하나가 8 장 전부(엔진 수 = 장 ÷ `engine_tp` — `qa.gen.serve` 승자) · 샤드는 차례로(`pmodel run qgen_mass_w1 --run s000` … — 끝난 run 은 spine 재사용) · 첫 샤드는 `--limit` 기동 점검(승인 안 함) 뒤 전체. 검증은 Vertex(이 서버 GPU 안 씀)라 31B 가 다음 샤드를 만드는 동안 앞 샤드를 검증. 다른 일(지시학습 제작 · SFT 시범)에 장을 내줄 때는 샤드 사이에서(⑩ ⑧).
7. **생성과 검증 분리 · 커밋 창**: 생성(qgen) 샤드는 검증 없이 쌓아도 됨(D2-1243 — Vertex 준비 전) · 검증은 같은 샤드 단위로 나중에. **respgen run 이 도는 동안 respgen 커밋 금지(§35.20)** → 커밋은 샤드 사이에만, 그리고 그 커밋은 `qgen`(· `qverify`)을 `[compat]` 줄에 두고 골든 증거를 낼 때만(아니면 끝난 샤드가 낡음). 파동 동안 `qa.gen.qty` · `qa.gen.serve` · `qa.gen.mass.w1` 잎을 바꾸지 않음(바꾸면 끝난 샤드가 낡음 — 바꿀 일이 생기면 새 덩이와 **남은 샤드만** 새 단계).
8. **투입 승인**: 샤드 qgen 산출 승인 = 검증에 넘기는 승인일 뿐. 혼합 투입 승인(§35.17 ⑤ 두 단계 · 감사 표본 Q2-274)의 샤드 묶음 단위는 혼합 판 17 회차가 정함.

**7. 구현 회차(tool-builder · 시험 test-engineer 분리)**

- **R-qg-mass-a — chunk `select`**(지금 시작 가능 · respgen 과 파일이 겹치지 않음 · 어림 1~1.5 실작업일): generation-common §G2.5 전부 — 새 명령 · rel-1 판정기 공용 사본(mix `relmix` 의 `squash` · `field_value` · `Grader` — 사본 대조) · 제어 입력 여럿 `exclude_sets` · 기록 칸 `metadata.chunk.select` · measure `chunk.select` · 사후 검사 `chunk.select_recompute` · `[compat]` split · sample 골든(끝난 chunk 단계 낡음 0). **types.toml**(test-engineer 와 한 커밋 — record 문자열은 시험 오라클이 파싱): `source_chunks` record 에 `select?{rule, class, stratum, shard?{rule, index, size, of}}`.
- **R-qg-mass-b — respgen 보고 둘**(R-qg-serve · R-vx respgen 커밋 뒤 — 같은 파일 · 어림 1 실작업일): ③ `respgen.qverify.cpt_len`(measure 만 — 산출 바이트 불변 → `[compat]` 그대로) · ⑥ 5 새 명령 `qg-tally`(소비 `verified`: qgen_verified_jsonl 여럿 · 제어 입력 `list`: source_chunks · 산출 새 타입 `qgen_tally` — types.toml 문안 `files = ["tally.json"]` · checks `tally.sums` · 사후 `tally.partition` · measure `respgen.qg_tally`). qty 생성(`qgen_cpt_qty`)은 이 회차를 기다리지 않음 — qty 검증(`qverify_cpt_qty`) 전에만 있으면 됨.
- **respgen 생성 코드는 바꾸지 않음**(② 한도는 기존 파라미터 `think_max_new` · `engine_max_model_len`).
- **영향받는 도구**: chunk(새 명령) · respgen(measure · 새 명령) · pmodel-core types.toml(record 한 칸 · 새 타입) · pmodel-testing(오라클 · 골든) · mix 없음(입력 꼴 불변 — 판 17 회차가 샤드 산출 여럿을 받음) · spine 없음.

**8. GPU 순서 · 일정 어림**

1. (지금) 서빙 벤치 1차 · 2차(R-qg-serve) → 승자를 `qa.gen.serve` 에 기록 ‖ R-qg-mass-a 구현(CPU · 병행).
2. `chunk_qgen_qty`(CPU 몇 분) → 승인 → `qgen_cpt_qty`(31B 8 장 · 36 청크 — 설계 어림 3~6 시간) → ⓖ 판정 → 사람: 대량 생성 시작(⑩ ⑤).
3. `chunk_qgen_mass_w1`(CPU) → 사람 승인(첫 목록 — 등급별 청크 수를 ⑤ 표 ㉠ 와 대조) → 샤드 조각(CPU) → `qgen_mass_w1` s000 `--limit` 기동 점검 → s000 … 차례로.
4. R-qg-mass-b · R-vx 커밋 → `qverify_cpt_qty` → inspector 판정 → ⓠ 판정 → 통과면 샤드 검증(Vertex) 시작 · 탈락이면 생성 멈춤 · 원인 보고 · 사람 재결정.
- **파동 1 일정(설계 어림 — 실측 아님)**: 확인 run 자리당 31B 224 초 ㉠(덩이 덜 찬 단가) × 원천별 어림 자리(판독 사실 수 기준 청크당 매뉴얼 약 6.7 · 교재 21 · 행정규칙 14 · 법령 17) ≈ 23만 자리 → **약 1.44만 GPU·시간 = 8 장 약 75 일**(서빙 최적화 전 · 생각 상한 올림 비용 제외) · 서빙 승자가 2~3 배면 25~38 일 · 채택 문항 약 18만. 원천별 판독 사실 수가 청크 1~4 개에서 나온 값이라 흔들림이 큼 → 실제 값은 ④ ⓖ4 원천별 단가를 §35.33 ⑦ 식에 넣어 사람에게 다시 보고.

**9. 열쇠 · 폐포(이 회차)**

- 끝난 단계: 읽는 잎 · 소스 불변(이 회차는 설정 · 레시피 주석 초안 + 계약 문안만) · 새 단계는 모두 새 잎 · chunk 소스 변경은 R-qg-mass-a 의 `[compat]` 골든이 증거.
- 폐포: ① 새 frozen 게이트 없음(gates.toml 불변) ② 소비 요구 ⊆ 생산자 검사 — qgen 이 받는 `source_chunks` 요구(`chunk.lineage`)는 `select` 산출에도 생산자 postcheck 에 둠 · `qgen_tally` 는 소비자 없음(사람 판단 재료 — 진행 보고가 쓰임) · mix 가 받는 `qgen_verified_jsonl` 요구 불변 ③ 단계 그래프: chunk split(source_chunks) → chunk select 목록(source_chunks) → chunk select 샤드(source_chunks) → qgen(qgen_candidates) → qverify(qgen_verified_jsonl) → qg-tally(qgen_tally) · mix(판 17).

**10. 사람이 정할 값(`docs/decisions/open.md` 등록은 조율자 — 추천과 이유)**

| # | 무엇 | 추천 | 이유 한 줄 |
|---|---|---|---|
| ① | 청크당 계획 사실 상한(Q2-271 대체) | 32 | 판독자가 센 출제 가능 사실 수로 21 청크 가운데 20 을 자르지 않고, 계획 출력 한도 안에 듦 |
| ② | 「문답 토큰」에 근거 문장(답 뒤 원문 문장)을 셀지 | 셈 | 1:1 은 학습 글에 실제로 들어가는 양의 비율 — 두 값 모두 보고 칸에 나옴 |
| ③ | 1:1 소표본 판정 기준(ⓖ · ⓠ) | ④ 의 값(잘림 ≤ 0.24 · 통과 몫 ≥ 0.69 · 상한 닿음 ≤ 10% · 정답 결함 ≤ 0.10 · 대응 없는 문항 ≤ 0.10 · 다른 축 합 + 0.05 이내 · 양 0.7~1.5) | 지금 확인 run 수준을 지키는지와 「사소 · 지어낸 사실」 증가를 직접 봄 |
| ④ | 소표본 크기 | 층마다 6(36 청크) | 원천별 단가 · 양이 4 청크보다 덜 흔들림 — 31B 반나절 이내 |
| ⑤ | 품질 판정(검증 · 판독) 전에 대량 생성을 시작할지 | 시작(생성 판정 ⓖ 통과 뒤) | Vertex · 판독을 기다리는 며칠 동안 GPU 가 놂 — 위험은 판정 탈락 때 그 사이 만든 샤드(하루 단위)를 버리는 것 |
| ⑥ | 개발 · 확인 표본 청크를 생산 목록에서 뺄지 | 빼지 않음 | 그 청크도 혼합에 원문으로 들어가 생산 규칙 문답이 필요 — 규칙 개발은 다음에 새 표본으로 |
| ⑦ | 파동 1 범위 | 매뉴얼 + 교재 전부 + 경찰 직접 법령(핵심 · 경찰 소관 · 형사 특별법 · 경찰 소관 행정규칙 — 부칙 제외) 22,139 청크 | 혼합 결정과 무관하게 전부 들어가는 등급만 — 만든 문답이 버려지지 않음 |
| ⑧ | GPU 배분(파동 1 약 25~75 일 어림) | 소표본 실측 뒤 재어림을 보고 결정 | 지시학습 제작 · SFT 시범과 같은 8 장을 나눠 씀 |
| (혼합 판 17 로) | 표집 등급의 문서 고르기 순서 · 문답 토큰을 묶음 몫에 셀지 | 문서 id 해시 순 앞에서부터 · 판 17 결정 | 생성을 같은 순서로 앞에서부터 하면 버리는 문답이 거의 없음 |

### 35.36 판정(검증) 필터 강화 `qv-3` — 두 관점 정확도 상시 측정 · 판정 지시 변경 짝 대조 · 심은 결함 · 검증 축 확대 · 일치 수 꼬리표 · 응답 주장 대조 측정(계약 문안 2026-12-05 QV-filter 회차 · contract-designer · 사람 원칙 D2-1271 ③ 「생성 문답에 오류는 피할 수 없으므로 판정으로 거르는 기능이 매우 중요」 · D2-1246(품질을 떨어뜨리는 방식 금지) · D2-1273(police_bench 는 벤치 생성이 목표 — 문항 꼴·벤치 전용 값은 참고만) · D2-1274(생성·판정 절차는 우리 용도에 맞는 한 도입이 기본) · police_bench v15 재검토 D2-1275 · 근거 실측 D2-1183 · D2-1218 · D2-1267 · Vertex D2-1240·1243·1250 — 구현 회차 R-qv3 대기 · **승격 근거는 사람 결정 D2-1276 (나)로 확정 · 그 밖의 값(목표·비율·엄격도)은 확정하지 않음 — 열린 결정 Q2-295~298 후보**)

> **적용**: 새 규칙 판 파라미터 `verify_rule = qv-3`(qverify) · `plant_rule = plant-1`(qverify — 심은 결함) · `axes_rule = qg-insp-3`(inspect-sheet · inspect-import) 를 준 run 만. 주지 않은 run 은 판 1·2(35.11 · 35.27 ⑥ · 35.26) 그대로 — 끝난 단계의 바이트·열쇠 불변(골든 증명은 구현 회차 — 35.29 와 같은 꼴). 설정 잎은 새 덩이 `qa.gen.filter` · `qa.gen.inspect.mass`(⑧)만 — 끝난 run 이 덩이째 읽는 `qa.gen.checks_report_only` · `qa.gen.verify` · `qa.gen.inspect.*` 는 바꾸지 않음(교훈 32·39).
>
> **수치 출처**: ㉠ = 이 회차가 산출에서 직접 셈 — 판정 반입 `respgen/qgen-cpt-pilot-inspection/dbc14e175001` · `respgen/qgen-cpt-confirm-inspection/cdf7707d6d2a`(`inspection.json` 의 `vs_verifier` · `gen_filter` · `by_axis`) · 확인 검증 `respgen/qgen-cpt-confirm.gpt-oss-120b/352a90f0a4bd`(measure `respgen.qverify.cost` · `counts` · `judge` · `report_only` · `missing`) · 응답 판정 `work/thsplit/verdict.json`(R1 경로별) · ㉡ = 장부 원문(D2-1183 · D2-1218 · D2-1240 · D2-1267) · police_bench 값은 교훈 문서 `docs/research/2026-12-04_police-bench-lessons.md` 와 재검토 `docs/research/2026-12-05_police-bench-v15-review.md` 가 그 저장소 원문에서 읽은 값(이 절에서는 ㉡ — 다시 열지 않음).

#### 35.36.0 왜 — 지금 필터가 무엇을 놓치나(㉠)

| 무엇 | 판 1 개발(검증 판 1) | 판 2 확인(검증 판 2) | 뜻 |
|---|---|---|---|
| 검증 통과층 가운데 판정자 결함 | 18 중 8 ㉡ | 28 중 14 ㉡(출처 특정 12 · 질문 결정성 6 · 범위 5 · 정답 2) | 통과 문항의 유효 몫 표본 0.50 · 가중 0.56 ㉠ |
| 검증자 전체 대 판정자(품질 판정 문항 34 — 결함 양성) | 일치 0.52 | 정밀도 0.17 · 재현율 0.07 · κ −0.21(가중 0.55 · 0.19 · 0.06) | 검증자가 결함을 거의 잡지 못함 |
| 범위(`scope_narrow` ↔ `scope_kept`) | 재현율 0(놓침 4) | 정밀도 0.33 · 재현율 0.20(가중 0.16 · 0.14) | 자유 예/아니오가 범위 축소를 못 봄 |
| 양태(`modality_same` ↔ `modality_kept`) | 표지 6 모두 판정자 정상 | 표지 9 모두 정상 · 적중 38/96 = 40% | 과잉 보류 — 질문에 양태어가 없는 꼴까지 「다름」으로 답하는 것으로 보임(원인 확인은 구현 회차 — 호출 장부의 이유 칸) |
| 검증 품질 탈락(맹검 불일치 6 · 유일성 5) | — | 표본 6 가운데 5 가 판정자 정상(가중 0.45) | 4지 유일성 시험이 좋은 문항도 버림(4지 6 중 5 탈락) |
| 생성 단계 거름 잘못 버림 | 가중 43% ㉡ | 표본 0.20 · 가중 0.39 | 코드 거름도 정확도를 계속 재야 함 |
| 라벨·이유 모순(결측 처리) | 0.188 | 0.105 · 재시도 23 | 닫힌 질문이어도 흔들림이 큼 |
| 지시학습 응답 결함(자기 재작성 · 생각 켬) | — | 49/192 = 25.5% — 경로별 **스스로 맞힌 응답 32/70 = 46%** · 정답 주고 재작성 13/74 = 18% · 사실 재작성 4/48 = 8% · 원문 모순 주장 50/715 | 정답을 맞혀도 풀이가 틀림 — 주장 대조가 이 경로의 유일한 거름 |

검증자가 지금 묻지 않는 축(출처 특정 · 질문 결정성)이 통과층 결함의 대부분이고, 묻는 축(범위 · 양태)은 자유 예/아니오라 놓치거나 과잉 보류한다. 그래서 이 절은 ① 필터 정확도를 **두 관점(결함 탐지 · 유효 출고)으로 생산 중에도** 재고 ② 판정 지시를 바꿀 때 같은 고정 표본에서 짝 대조하며 ③ 검증 축을 넓히되 「모델은 인용만, 판정은 코드」 꼴로 바꾸고 ④ 반복 판정은 꼬리표로만 재고(거름은 순효과 확인 뒤) ⑤ 응답 주장 대조의 거름 효과를 첫 SFT 시범에서 재며 ⑥ 판정자 민감도를 심은 결함으로 잰다.

#### 35.36.1 원칙(police_bench 판정 절차 — 도입이 기본(D2-1274) · 벤치 전용 문턱·꼴은 참고만(D2-1273) · ⑨ 대응표)

1. **판정 모델은 「명백한 결함의 하한」**(교훈 3): gpt-oss 통과율·합격률을 품질로 보고하지 않는다 — 품질 보고는 판정자(inspector) 기준 두 관점 지표(②)와 감사 잔존 오류율(35.16)만. 보고 글에 「검증 통과 = 품질 확인」 문구 금지.
2. **결정론 검사 먼저**(교훈 4 · §3.3): 코드로 판정할 수 있는 축은 코드가 판정하고, gpt-oss 는 **코드가 대조할 수 있는 인용·닫힌 값**만 낸다(§5.3 ①). 새 gpt-oss 호출은 모두 「원문 구절 · 질문 구절을 그대로 인용 → 코드가 있음·없음·분류를 셈」 꼴(③).
3. **계열 분리 그대로**(교훈 6): 생성 31B ≠ 검증 gpt-oss. 반복 판정은 같은 계열의 흔들림만 줄이고 **계통 오류(범위 재현율 0 같은)는 지우지 못한다** — 계통 오류는 축 설계(③)로 고친다. 생성기와 같은 계열(Gemma 4 26B — Vertex 관리형 ㉡ D2-1240)을 판정에 더하지 않는다.
4. **판정 호출을 늘리는 것은 순효과 확인 뒤**(v15 P-1 맹검 원문 대조 ΔS′ +0.023 · P-3 세 번 다수결 자기 일치 0.70 → 0.94 인데 ΔS′ +0.016 ㉡): 다수결은 **기본 채택하지 않음**. 반복 판정은 일치 수 꼬리표로 기록(교훈 7)해 측정 재료로만 쓰고, 거름에 쓸지는 ②′ 짝 대조의 순효과와 사람 결정(Q2-297) 뒤.
5. **판정 지시를 바꿀 때는 같은 고정 표본에서 기존판 반복 · 신규판 · 새 보류 · 새 통과 따로 검수**(v15 P-2: 총점 ΔS′ +0.033 인데 새 보류 13/25 무효 → 기각 ㉡) — ②′.
6. **흔들림 규율**(교훈 8): 권한 승격·강등과 「개선」 주장은 누적 표본 · 최소 적중 수 · 자기 일치 조건을 갖출 때만. 같은 자료로 고친 지침은 같은 표본에서 재지 않음(35.26 ⑧ 그대로).
7. **다른 단계를 바꾸지 않음**(D2-0048): 측정 결과는 권한 표의 **다음 판**을 고르는 사람·조율자 판단의 재료 — 끝난 검증 산출을 고치거나 다시 돌리게 하지 않음. 판정자 산출은 운영 경로(mix·sft·rl)가 읽지 않음(35.26 ① · D2-0021).

#### 35.36.2 필터 정확도 측정 체계 `qv-acc-1` — 두 관점의 분자·분모

1. **기준 = 판정자 첫 판독 라벨**(35.26 — 맹검 · 층화 표본 · 가중 = 층 모집단 ÷ 추출 수). 반복 판독은 자기 일치에만.
2. **네 칸**(`vs_verifier` 의 칸 이름 그대로 — 가중 값과 표본 값 둘 다): 결함·걸림 `defect_flagged` = a · 결함·통과 `defect_passed` = b(**잘못 통과**) · 정상·걸림 `ok_flagged` = c(**잘못 버림**) · 정상·통과 `ok_passed` = d. 「걸림」 = 그 검사가 탈락시켰거나(권한 탈락) 적중함(보고만).
3. **두 관점**(v15 재검토 ① — 우리 판정자는 결함을 양성으로, police_bench 출고 지표는 유효를 양성으로 셈 · 같은 이름을 그대로 비교하지 않음). 칸 `qgen_inspection.filter_quality{defect_view, valid_view, counts{a, b, c, d}}`:

| 관점 | 지표 | 분자 ÷ 분모 | 쓰는 곳 |
|---|---|---|---|
| **결함 탐지**(양성 = 결함) | 탐지 정밀도 | a ÷ (a + c) | 권한 승격·강등(35.10 「정밀도 ≥ 0.5」 의 그 값) |
| | 탐지 재현율 | a ÷ (a + b) | 축 재설계 판단 |
| | **잘못 통과 몫(결함 기준)** | b ÷ (a + b) — 결함 가운데 놓친 몫 | |
| **유효 출고**(양성 = 정상) | 출고 정밀도 | d ÷ (b + d) — 통과 가운데 정상 = 1 − 잔존 결함률 | 용도별 목표(Q2-295) |
| | 출고 재현율 | d ÷ (c + d) — 정상 가운데 통과 | 수율 · 단가 |
| | **잘못 버림 몫(정상 기준)** | c ÷ (c + d) | 과잉 보류 |
| | 잔존 결함률 | b ÷ (b + d) — 잘못 통과의 통과 기준 몫 | 감사 잔존 오류(35.16 A 층)와 다른 분모 — 나란히 보고만 |

   - **부족한 쪽 드러내기**(police_bench S′ = min(정밀도 ÷ 목표, 재현율 ÷ 목표) 의 계산법만 — 목표 0.70·0.75 는 참고만): 우리 목표(Q2-295)를 넣은 같은 식을 **진단 칸** `valid_view.shortfall` 로 둠(판정 아님).
   - **끝단 값**(생성 거름 + 검증 합): 생성 단계 탈락층(ⓒ)의 판정자 정상 몫을 가중해 c 에 더한 출고 재현율 · 잘못 버림 몫 — 코드 거름의 잘못 버림까지 셈(검증만의 값과 나란히).
   - **귀속**: SFT 풀이의 사후 결함은 qverify 가 아니라 `qanswer` 에(35.26 ⑧ 단계 귀속 그대로 — ⑤).
   - **보고 첫 표**: 반입·누적 보고의 첫 표는 용도별 가중 혼동행렬(a · b · c · d)과 두 관점 지표 — 같은 판독에서 잘못 통과 수와 잘못 버림 수를 모두 복원할 수 있게.
4. **검사 단위 혼동행렬 `by_check`**(새 칸): 지금 `vs_verifier` 는 검증 호출 넷만 맞댄다. 판 3 은 **모든 코드 검사(qgen 거름·보고만 둘 다)와 모든 검증 호출**을 대응 축 표 `QV_AXIS_MAP_V2`(계약 상수)로 맞댄다(검사마다 a · b · c · d 와 두 관점):

| 검사(결정론 = 코드 · 판정 = gpt-oss) | 대응 판정자 축 |
|---|---|
| 맹검 풀이 `blind` | `answer_correct`(판 1 의 `grounded` 대응을 바꿈 — 맹검 불일치는 정답 키 오류 신호) |
| 유일성 `uniqueness` | `answer_unique`(SFT·RL) · CPT 는 `answer_correct` |
| 범위 `qg.scope_kept`(코드) · `qv.axis.scope_terms`(판 3 — ③) · `qv.axis.scope_narrow`(판 1·2) | `scope_kept` |
| 양태 `qg.modality_kept`(코드) · `qv.axis.modality_quote`(판 3) · `qv.axis.modality_same`(판 1·2) | `modality_kept` |
| 출처 `qg.source_specific` · `qg.source_attributed` · `qg.key_named`(코드) · `qv.axis.source_identifiable`(판 3) | `closed_book_named`(하위 코드 `A1`·`A2` 따로) |
| 결정성 `qv.axis.question_determinate`(판 3) | `question_determinate` |
| `qg.no_new_entities` · `qg.span_in_chunk`(코드) | `grounded` |
| `qg.self_contained` · `qg.no_context_attribution` | `closed_book_named`(하위 `N`) |
| `qg.lang` · `qg.think_leak` | `language` |
| 일반 지식 `qv.axis.general_knowledge` | 대응 없음 — 보고만 |
| 주장 대조 `qa-claim-1`(qanswer) | `rationale_grounded`(풀이 세션 ⓡ — ⑤) |

   - 「보고만」 검사도 같은 행렬에 넣으려면 **qv_report 의 문항 줄에 검사마다 결과(pass·fail·skip)와 반복 꼬리표(④)를 남긴다**(지금은 measure 에 적중 id 해시만). inspect-sheet 는 시트 열쇠에 옮겨 적고(지시서에는 싣지 않음 — 맹검), inspect-import 가 셈.
5. **표본 규칙 — 생산 중**(대량 생산 샤드 §35.35 ⑨): 개발 비율(Q2-278 (나) 통과 20%)은 샤드(문항 수천)에 쓰면 세션이 수백 개라 맞지 않음 → **샤드마다 고정 수**를 뽑는 규칙은 열린 결정 **Q2-296**(값 미확정). 층 구조 · 가중 · 맹검 · 세션당 ≤ 6 은 35.26 그대로. 세션 비용 어림(㉠ 확인 판정: 문항 첫 판독 44 + 반복 14 = 58 판독이 문항 세션 14 — 장부 D2-1218 의 36 세션 가운데 청크 세션 22 를 뺀 값 ㉡): 샤드당 판독 약 70 이면 문항 세션 약 13~14(청크 층은 생산 샤드에 두지 않음 — 포괄률은 소표본 ⓠ 가 맡음). 샤드 하나의 표본은 작아 지표는 **샤드마다 보고 + 같은 판끼리 누적**(⑧ `insp-tally`)으로 봄.
6. **권한 승격·강등 `qv-auth-1`**(35.10 채택 규칙 · 35.32 ⓒ 강등 규칙과 정합): 대상 = 「보고만」 ↔ 「탈락」 사이를 오가는 검사(구조 검사는 대상 아님). **승격 근거 = 사람 결정 D2-1276 (나) 확정**(v15 재검토 사람 결정 [1]): 현행 35.10(탐지 정밀도 ≥ 0.5 + 장부 사전 등록) **그리고** ②′ 짝 대조(같은 고정 문항에 기존판 반복 · 신규판) **그리고** 새 보류 · 새 통과를 각각 맹검 판독 — 셋을 모두 갖춰야 승격. 공통 조건(설계 범위): 같은 판 누적 첫 판독에서 그 검사 적중 ≥ **20**(적중 20 에서 정밀도 0.5 의 95% 구간 폭 약 ±0.22 — 「0.5 이상」과 「0.3 미만」을 가름) · 그 축 판정자 자기 일치 ≥ 0.80(35.26 ⑧) · 그 시트 심은 결함 탐지율 ≥ 하한(⑥ — Q2-296). 미달이면 판정 보류(「표본 부족」 · 같은 판 계속). **강등**(탈락 → 보고만): 탈락 사유 표본 누적 ≥ 20 에서 탐지 정밀도 < 0.5(= 잘못 버림이 걸림의 반 넘음) → 다음 판에서 보고만.
   - **권한 표 판 바꾸기 = 새 판 덩이 더하기** `qa.gen.filter.tables.<판>`(⑧) — 샤드 검증 run 은 자기가 쓰는 판 이름 하나만 읽어야 끝난 샤드 열쇠가 바뀌지 않음(구현 회차가 `plan_stage` 덤프로 확인 — 안 되면 「권한 표는 파동 안에서 고정 · 다음 파동부터 새 판」으로 물림). 생산된 샤드는 당시 판(판 이름 · 판정 지시 묶음 sha)을 산출 머리에 보존(v15 「되돌리기」 조건 — 재검수 범위를 정할 수 있게).
   - **끝난 샤드에 새 판 적용**: qv_report 가 모든 검사 결과를 남기므로(④) 다시 부르지 않고 새 표로 처분만 다시 셀 수 있다 — 그 명령(`qv-redispose`)은 이 회차 범위 밖.

#### 35.36.2′ 판정 지시 변경 짝 대조 `qv-change-1`(v15 재검토 ② — 도입)

판정 지시(검증 호출 글 · 축 · 반복 수 · 권한 표)를 바꾸는 모든 판(판 3 첫 적용 포함)은 다음 절차를 거친 뒤에만 생산 검증에 쓴다(사전 등록 — 값 보기 전 장부에):

1. **고정 표본** 하나(같은 후보 산출 — 1:1 소표본 36 청크 후보 전체 등)에 ⓐ **기존판 1회** ⓑ **기존판 반복 1회**(씨앗만 다름 — 판정 자체의 재실행 변동 = 잡음 폭) ⓒ **신규판 1회**. 바꾸는 축은 하나씩 열 수 있게 **축마다 따로 셈**(신규판이 여러 축을 바꾸면 축별 처분 차이로 귀속 — 한 판에 넣되 축별 칸).
2. **처분 네 칸**(기존판 ⓐ × 신규판 ⓒ): 둘 다 통과 · **새 보류**(ⓐ 통과 → ⓒ 탈락) · **새 통과**(ⓐ 탈락 → ⓒ 통과) · 둘 다 탈락. 같은 네 칸을 ⓐ × ⓑ 로도 셈(재실행만으로 생기는 새 보류·새 통과 = 잡음 기준).
3. **맹검 판독**: 새 보류 · 새 통과는 **따로 전수**(각 ≤ 30, 넘으면 무작위 30) · 같은 칸은 각 15 — 판정자는 칸을 모름(inspect-sheet `compare_report` — ⑧). 칸 크기 가중.
4. **순효과**(축별 · 용도별): 새 보류 가운데 결함 몫(옳게 막은 몫) · 새 통과 가운데 정상 몫(옳게 살린 몫) · ⓐ × ⓑ 의 뒤바뀜 몫(잡음 폭) · 두 관점 지표의 판 사이 차이(신규 − 기존)와 잡음 폭 비교. 「총점만 오르고 새 보류 대부분이 정상」(v15 P-2 꼴)이면 채택하지 않음.
5. **채택 판정**(사람 결정 D2-1276 (나) — 판정 지시 변경에도 같은 절차): 탐지 정밀도 ≥ 0.5(35.10) · 새 보류 판독에서 결함 몫 ≥ 0.5 · 새 통과 판독에서 정상 몫 ≥ 0.5(설계 범위 기본 — 35.10 문턱과 같은 값 · 판마다 결과 보기 전 장부에 사전 등록, 조율자가 바꿀 때도 결과 보기 전) · 신규 − 기존 차이가 ⓐ × ⓑ 잡음 폭 밖 — 넷 가운데 하나라도 못 갖추면 채택하지 않음(기존판 유지).

#### 35.36.3 검증 축 확대 `qv-3` — 「모델은 인용, 판정은 코드」

판정자 축 정의(35.26 ⑤′ `AXIS_TEXT_V2`)와 같은 뜻으로 맞추고, 결정론 검사가 이미 판정하는 몫은 gpt-oss 가 다시 판정하지 않는다(보조 신호로만 기록). **새 호출은 처음엔 모두 「보고만」** — 승격은 ②⑥ · ②′.

| 축 | 결정론 검사(먼저 · 권한은 지금 표 그대로) | 판 3 gpt-oss 호출(새) | 코드 판정 |
|---|---|---|---|
| **범위** `scope_kept` | `qg.scope_kept`(계획 `scope` 문구가 질문에 그대로 — 보고만) | **`axis.scope_terms`**: 근거 문장의 한정 문구(대상·주체·시점·절차·단서·「~의 경우」·예외)를 **원문 그대로 모두 나열**하고, 각각에 대응하는 질문 구절을 **질문 그대로** 인용(없으면 빈 글) — 판 1·2 `scope_narrow`(자유 예/아니오 — 재현율 0~0.20 ㉠)를 대신 | 한정 문구 인용이 근거에 그대로(아니면 결측) · 대응 질문 인용이 비었거나 질문에 없으면 **빠짐** → 결함 신호. 판단을 모델의 「빠졌다」 선언이 아니라 인용 대조로 |
| **양태** `modality_kept` | `qg.modality_kept`(`factcheck`·`numnorm-1` — 탈락) | **`axis.modality_quote`**: 원문 양태 구절과 질문(진술·정답 보기) 양태 구절을 각각 그대로 인용(질문에 양태 표현이 없으면 빈 글) — 판 1·2 `modality_same`(과잉 보류 ㉠)를 대신 | 두 인용을 계약 표 `QV_MODALITY_CLASS_V1`(가능·의무·금지·재량 — 어미 사전)로 분류 → **둘 다 있고 부류가 다를 때만** 결함 신호 · 질문 쪽이 빔 = `n_a`(묻는 꼴에 양태가 없는 것은 결함 아님) |
| **출처 특정** `closed_book_named` | `qg.source_specific`(판 3 생성 — 재료 있을 때 탈락 · 없으면 skip) · `qg.key_named` | **`axis.source_identifiable`**: 원문을 보지 못한 응시자가 질문만으로 어느 판결·논문·법령·문서의 내용인지 특정할 수 있는가 — 특정 표지를 질문 그대로 인용하고 그 표지가 가리키는 대상을 근거 원문(메타 칸 포함)에서 인용 | 질문 인용이 질문에 있고 근거 인용이 근거에 있으면 특정됨 · 질문 인용이 비면 결함 신호 · **`qg.source_specific = pass` 인 문항은 판정에 쓰지 않음**(코드가 이미 판정 — 보조 기록) · 인용 존재만으로 의미상 특정을 인정하지 않음(v15 G2 주의 — 판정자 대조로 정밀도를 잼) |
| **질문 결정성** `question_determinate` | 없음(문자열로 못 가름) | **`axis.question_determinate`**: 질문만으로 정해지는 답의 종류(닫힌 값 — 사람·기관·기간·횟수·금액·날짜·절차·조건·기타)와 기준(시점·기산점·단위 — 질문 인용) · **정답 말고도 원문상 이 질문에 맞는 다른 답 구절**이 있으면 원문 그대로 인용(police_bench 1차 판정 지시 v2.0 유일성 시험을 단답·회상 꼴로 — 도입) | 다른 답 인용이 근거에 그대로 있고 정답 구간과 겹치지 않으면 결함 신호 · 답의 종류가 정답 구간의 종류와 다르면(코드 — 수·날짜 표지 대조 가능한 것만) 결함 신호 |
| **정답** `answer_correct` | 코드 정답 고정(35.9 ①) | 맹검 풀이 그대로(판 1 처분 표 35.11 ④ — 호출 수 바꾸지 않음) | 판 1 그대로 |
| **근거 밖** `grounded` | `qg.no_new_entities`(탈락) · `qg.span_in_chunk` | 없음(코드 몫) — SFT 풀이는 ⑤ | — |
| 일반 지식(CPT) | — | `axis.general_knowledge` 그대로(보고만) | 판 1 그대로 |

- **호출 꼴 규칙**(35.11 ② · ③ 그대로): 공개/비공개 칸 이름 · 구조 출력 · 축마다 따로 부름(총평 금지 — police_bench 7축 총평 정밀도 0.465 → 축별 0.50~0.56 ㉡) · 인용 불일치 · 라벨과 이유 모순은 결측(35.11 ⑤). 지시문에 모델 버릇 맞춤 문구를 넣지 않음(§5.3 ⑥).
- **SFT·RL 판정자 지시 보강**(police_bench 1차 판정 지시 v2.0 — 우리 용도로 바꿔 도입 · inspector 지시서 `AXIS_TEXT` 판 3): `easy_risk` 의 `option_cue`·`common_sense` 는 **「전문지식 없이 정답에 닿는 구체 경로를 한 문장으로 적을 수 있을 때만」** fail(지식 축 문턱 · 반대 답 시험) · `distractor_valid`(SFT·RL 4지)는 **정답과 가장 가까운 오답의 차이가 조치·권한·의무·절차의 무엇을 바꾸는지 한 문장**(같은 조치 시험). 두 축의 지위(SFT·RL 보고만 · CPT 쓰지 않음 — 35.4.4)는 그대로.
- **4지 유일성 과잉 보류**(㉠ 표본 6 중 5 정상): 판 3 은 유일성 실패 사유를 기록 칸으로 가름(`same_quote`(한 구절로 여러 오답) · `no_quote` · `quote_not_in_source`) — 사유별 두 관점 지표를 ② 로 재고, 권한은 그대로(정답 확정 관문 — Q2-267).
- **새 오류·결측**: 없음 — 판 1 결측 규칙 그대로.

#### 35.36.4 반복 판정 · 일치 수 꼬리표 `qv-vote-tag-1`(기본 꺼짐 · 〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 옛 이름 `qv-vote-1` 은 판 1 teacher_vote 규칙과 겹쳐 바꿈 — §35.17 ③ 등재)

1. **기본 = 반복 없음**(호출 수 m = 1 · 맹검 풀이는 판 1 처분 표 그대로) — 다수결은 기본 채택하지 않음(①4 · v15 P-3).
2. **측정 갈래**: 판 3 첫 적용(1:1 소표본 — ⑩ ②)에서만 새 축 넷을 m = 3(씨앗만 다르게 · 같은 지시 · 온도 1.0)으로 불러 꼬리표 `votes{<호출>: {m, k(결함 신호 수), missing}}` 를 남김 — 같은 run 의 첫 호출이 m = 1 처분과 같으므로 ②′ 의 「기존판 반복」 자리를 겸하고, k ≥ 2(다수결) · k ≥ 1(하나라도) 처분을 다시 부르지 않고 셀 수 있음. 판정자 판독으로 k 별 두 관점 지표 곡선을 그림.
3. **거름에 쓰는 조건**: 꼬리표 곡선에서 m = 1 대비 **순효과**(②′ ④ 꼴 — 새 보류 결함 몫 · 새 통과 정상 몫 · 잡음 폭 밖)가 확인된 축·용도만, 사람 결정(**Q2-297**) 뒤 다음 권한 표 판에서. 관점 변주(다른 판정 지시)는 이 판에서 넣지 않음 — 기준 자체가 바뀌어 짝 대조가 섞임.
4. **Vertex 호출 어림**(㉠ 확인 검증: 후보 121 · 호출 488 = 후보당 4.03 · 입력 6,296 · 출력 1,692 토큰/후보 · 호출당 입력 1,561 · 출력 420 — 추론 토큰 칸이 0 으로 기록됨, 출력에 들었는지 구현 회차가 확인): 판 3 기본(m = 1) CPT 후보당 = 맹검 약 1.05 + 유일성 약 0.1(4지·참거짓 몫 ㉠ 12/121) + 새 축 넷 + 일반 지식 1 ≈ **6.2(지금의 약 1.5 배 — 바뀐 축 둘의 호출을 대신하고 새로 둘)** · 측정 갈래(m = 3) ≈ 14.2. 파동 1(22,139 청크 ㉡ D2-1271 · 검증 입력 후보 청크당 약 16 — §35.35 설계 어림 「자리 10.4 × 후보 2」 × 코드 통과 0.79 ㉢) ≈ 36 만 후보 → 출력 토큰 지금 약 6.2 억 → 판 3 기본 약 9.5 억(입력 약 23 억 → 35 억). Vertex 출력 약 7,400 토큰/초(㉡ D2-1240 — 짧은 출력 실측)로 출력만 지금 약 23 시간 → 판 3 약 35 시간 — 31B 생성(파동 어림 25~75 일 ㉡ §35.35 ⑩ ⑧)에 가려짐. 모든 축 m = 3 을 생산에 쓰면 약 3.5 배(Q2-297 의 비용 자료). **금액은 이 저장소에 단가 기록이 없음** — 단가 확인은 researcher(공식 가격 표) 몫, 이 회차는 토큰 수만.

#### 35.36.5 지시학습 응답 주장 대조의 거름 효과 측정 `qa-claim-acc-1`(첫 SFT 시범)

1. **왜**(㉠ 응답 판정): 자기 재작성 경로에는 주장 대조가 없었고 결함 25.5% · 그 가운데 **스스로 맞힌 응답 46%**(정답 맞힘 ≠ 풀이 맞음). qanswer 의 `teacher_correct` 경로가 같은 구조이므로 `qa-claim-1`(35.12 ④)이 이 몫을 얼마나 거르는지가 지시학습 자료 품질을 정함(D2-1270 「첫 SFT 시범에서 결함률을 반드시 잼」).
2. **표본 층**(inspect-sheet 풀이 세션 ⓡ 를 넓힘 — `axes_rule = qg-insp-3`): ⓡa **주장 대조 통과 응답**(qanswer 채택 — 경로별) · ⓡb **주장 대조 탈락 응답**(`answer_failed` 가운데 원인 `claim_contradicted` · `claim_unsupported` · `cite_mismatch`) — **qanswer 는 탈락 응답의 글과 문장별 라벨을 보고 산출(`qa_report`)에 남겨야 함**(지금 남는지 구현 회차가 확인 — 없으면 이 회차의 구현 과제). 판정자 축 = 응답 판정(D2-1267)과 같은 축(`fact_error` · `unsupported_assertion` · `rationale_decisive` · 원문 모순 주장 수) + `rationale_grounded`.
3. **잼**(사전 등록 — 값 보기 전): ⓐ **같은 모집단의 거름 전·후 결함률**(ⓡa·ⓡb 를 층 모집단으로 가중 → 거름 전 = 1차 응답 전체 · 거름 뒤 = 채택) — 거름 효과는 같은 응답 모집단 안에서만 주장(자기 재작성 25.5% 와는 문항 모집단이 달라 짝 비교 아님 — 참고 병기) ⓑ 주장 대조의 두 관점 지표(② 의 a·b·c·d — 「근거 밖」 판정이 원문에 없지만 옳은 일반 법 지식을 버리는 몫을 따로: 판정자 라벨 `unsupported_assertion` 아님 + 대조 라벨 `not_in_source`) ⓒ 경로별(`teacher_correct` · `rewritten_with_answer`) 따로 — 섞지 않음(§34.5).
4. **모순·근거 없음 주장이 있을 때 — 탈락 대 재작성**: 지금 계약(35.12 ② · D2-1077 ②)은 「1차가 주장 대조에서 떨어지면 2차 없이 탈락」. 응답 판정 ㉠ 에서 정답과 근거를 주고 다시 쓴 경로의 결함(18%)이 스스로 맞힌 경로(46%)보다 낮았으나 **문항 모집단이 다름**(못 맞힌 문항만 재작성 경로) — 그대로 근거가 되지 않음. 처분은 열린 결정 **Q2-298**(후보: 탈락 유지 · 재작성 채택 · 첫 SFT 시범에서 재작성을 「보고만」 경로 `claim_rewrite`(정답 + 근거 문장 + **모순·근거 없음으로 판정된 문장 목록**을 주고 다시 쓰기 → 같은 주장 대조 재적용)로 만들어 같은 판독으로 결함률을 잰 뒤 정함 — 보고만 경로는 산출 기록에 넣지 않고 보고 산출에만).
5. **(선택) 사전 측정**: 이미 판정자 라벨이 있는 응답 판정 표본(371 응답 ㉠)에 `qa-claim-1` 만 따로 돌리면 새 판독 없이 재현율 초기값을 얻음 — 단 그 문항 다수는 기존 문답이라 근거 원문 칸이 없는 몫이 있음(구현 회차가 근거 있는 몫을 셈 · 실행은 pmodel 명령으로만 — 새 명령이 필요하면 조율자 판단).

#### 35.36.6 판정자 민감도 — 심은 결함 `plant-1`(inspector 등급 「미정」의 해소 장치 · police_bench §1.6 도입)

1. **왜**: 판정자 등급이 「미정」인 까닭은 자기 일치만 재고 **알려 주지 않은 결함을 잡는지**(민감도)를 잰 적이 없어서다(35.26 ① · police_bench: 알리지 않은 심은 결함 4 종 × 2 · 같은 묶음을 판정 모델에도 · 탐지율 0.5 미만이면 재훈련 ㉡). 판독이 반복해서 같아도 같은 결함을 계속 놓칠 수 있다(v15 ③).
2. **어디서 만드나 — qverify 안**(`plant_rule = plant-1` 을 준 run 만): 후보 가운데 `sha256("plant:<seed>:<id>")` 순으로 기반 문항을 고르고 코드가 결함을 심은 사본을 만듦(계약 상수 `QV_PLANT_V1` — 35.16 D 층의 「범위 확대 · 양태 바꿈 · 값 바꿈 · 근거 밖 정답」과 같은 표 · CPT 는 「근거 밖 정답」 대신 **출처 지움**(판 3 출처 표지 삭제 — 통과층 최대 결함 자리)): 범위 확대 = 계획 `scope` 문구를 질문에서 지움(문구가 있는 기반만) · 양태 바꿈 = `QV_MODALITY_CLASS_V1` 의 다른 부류 어미로 · 값 바꿈 = 정답 구간의 수·기간을 바꿈 · 출처 지움 = 출처 표지 구절 삭제 · 근거 밖 정답 = 정답을 근거에 없는 같은 종류 값으로. 바꿀 자리가 없는 기반은 건너뜀(결정적). 종류마다 사본 수는 Q2-296(police_bench 2 ㉡ 가 후보).
3. **같은 사본을 넷이 봄 — 행을 따로**(v15 ③): ⓐ 코드 — qgen 의 해당 검사(`qg.scope_kept` · `qg.modality_kept` · `qg.source_specific` · `qg.no_new_entities`)를 사본에 다시 돌림 ⓑ gpt-oss(qverify) — 같은 run 의 같은 호출(끝점에서 일반 문항과 구별되지 않음) ⓒ 판정자(inspector) — 시트에 일반 문항 사이에 섞음(지시서에 표시 없음) ⓓ 사람 대리 감사자 둘(35.16 D 층 — 같은 `QV_PLANT_V1` 사본을 감사 표본에 섞음 · 감사자마다 따로). 보고는 **종류별 검출 수 / 투입 수를 ⓐ·ⓑ·ⓒ·ⓓ(감사자 1 · 감사자 2) 행으로 나란히** — 자연 문항 정렬(②의 두 관점 · 35.26 자기 일치)과 승인 감사의 잔존 오류(35.16 A)는 **별도 행·별도 분모**(셋을 한 표에 섞지 않음).
4. **사본은 어디에도 들지 않음**: 산출 `records` 에 넣지 않고 보고 산출 `qv_report.planted[{plant_id, base_id, kind, detected{code{<검사>: pass|fail|skip}, verifier{<호출>: {m, k}}, disposition}}]` 에만. 혼합이 받는 산출에 사본이 없음을 사후 검사 **`qv.plant_isolated`**(records 의 id ∩ plant_id = ∅)로 확인. 심은 표시는 시트 산출(`sheet.json`)에 두지 않음 — 시트는 `planted_commit = sha256(seed ‖ plant_id 목록)` 만, 반입이 qv_report 와 대조(판정자 세션이 시트 폴더를 읽어도 어느 것이 심은 것인지 모름 — 남는 위험은 보고).
5. **잼**(`qgen_inspection.sensitivity`): 종류별 `{planted, judged, detected(해당 축 fail), missed}` · 전체 탐지율 · 분모는 기반 문항이 판정자 정상인 사본만(기반부터 결함이면 심은 결함의 탐지가 아님).
6. **등급 규칙**(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 **§45.6 ② 가 대신함** — 사람 결정 D2-1283 ② · 감사 QF3 조율자 확정: 등급 = 민감도만(묶음 관측 < 기준 → LOW 경보 · 단측 95% 정확 이항 하한 ≥ 기준 → MEASURED · 그 밖·유효 분모 0·기준 없음 → UNDECIDED · 누적은 insp-tally) · 자기 일치 ≥ 0.80 은 권한 **승격 제안 조건**으로만(§45.2 ⑮) · 아래 옛 문안은 역사)(35.26 ① 의 「미정」을 바꿈 — `axes_rule = qg-insp-3` 반입만): `grade ∈ UNDECIDED(심은 결함 없음 · 판 1·2) | MEASURED(자기 일치 축별 ≥ 0.80 · 탐지율 ≥ 하한) | LOW(어느 하나 미달)`. 하한은 Q2-296(police_bench 0.5 ㉡ 가 후보 — Q2-274 의 감사자 탐지율 하한과 같은 물음이라 한 값으로 묶어 물음). `LOW` 인 시트는 권한 변경 근거로 쓰지 않고 지시서·잣대 고침(조율자 — police_bench 의 「재훈련」)의 재료. `MEASURED` 도 사람 승인을 대신하지 않음(Q2-279 그대로).

#### 35.36.7 학습 효과로 이어지는지 볼 지표 · 용도별 목표 · 생산 보고

1. **용도별 목표 지표**(샤드마다 · 누적 — 판정 아님, 보고와 사람 판단 재료): 유효 출고 관점의 **출고 정밀도**(= 1 − 잔존 결함률 — 판정자 기준 넓은 결함) · **잘못 버림 몫** · 결함 관점의 **틀린 지식 결함률**(정답 · 범위 · 양태 — Q2-269 · Q2-280 의 분자와 같은 정의 — 값은 그 두 결정이 정함, 여기서 다시 두지 않음). 목표값은 열린 결정 **Q2-295**(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 사람 결정 D2-1283 ① 로 닫힘 — 용도별 「필터 뒤 남는 결함」 시범 경보선 · 값 정본 config `qa.gen.filter.targets` · 반입 `filter_quality.alarm`) — police_bench 출고 기준(0.70 · 0.75)은 벤치 출고용이라 **참고만**(D2-1273 · v15 재검토 「우리 학습 승인선으로 옮기는 것은 맞지 않음」)이고, 후보는 우리 용도(CPT 회상 · SFT 출력 모방 · RL 보상)의 피해 크기로 따로 지음. 지금 값 ㉠(CPT 확인): 출고 정밀도 0.50(표본)~0.56(가중) · 검증만의 잘못 버림 몫 0.26(표본)~0.13(가중).
2. **목표 미달일 때**: 막는 관문을 두지 않음(gates.toml 불변 — 판정자 표본이 샤드마다 작아 관문으로 쓰기엔 흔들림이 큼). 누적 값이 목표 밖이면 `insp-tally` 보고에 경보 칸 · 조율자가 사람에게 「검증 계속 · 멈춤 · 권한 표 새 판」을 물음.
3. **학습 효과와의 연결**: 학습 효과 판정(35.17 ⑤ ㉯ — 개발 299 짝 비교)의 보고에 그 갈래 qgen 문항 묶음의 **판정자 기준 출고 정밀도 · 틀린 지식 결함률**을 함께 적음(새 보고 칸) — 여러 시범에서 결함률과 점수 차이를 나란히. 「필터 강도」 자체를 갈래로 비교하는 학습 실험은 이 계약이 열지 않음(학습 run 하나 비용 — Q2-295 의 선택지로 둠).
4. **생산 보고**(v15 ⑤ — §35.35 ⑨ ⑤ 집계 `qg-tally` 와 `insp-tally` 에 칸 더함): 샤드마다 ⓐ 생성 수 · 코드 검사 통과 수 · 검증 채택 수 · **판정자 추정 유효 채택 수**(채택 수 × 그 샤드의 출고 정밀도 — 샤드 표본이 없으면 같은 판 누적 값, 어느 것을 썼는지 칸) — 셋을 섞지 않음 ⓑ **유효 채택 단가**(31B GPU 초 · 검증 호출 · 검증 토큰 ÷ 추정 유효 채택 수 · 학생 토큰) ⓒ **변경점 기록**: 서빙 프로필(`qa.gen.serve` 승자 이름 · 기동 점검 처리량) · 판정 지시판(`verify_rule` · 판정 호출 글 묶음 sha · 권한 표 판) · 끝점(끝점 표 이름 · `served.endpoint_model`) — 앞 샤드와 다르면 변경점으로 표시. **끝점이 바뀐 샤드는 고정 문항 짝 보정(VX-0 — 35.34 ⑨ 꼴) 뒤에만 같은 계열로 누적**, 서빙 프로필이 바뀐 샤드는 기동 점검 고정 부하 대조 뒤에만.

#### 35.36.8 명령 · 산출 · 설정 · 타입 문안(구현 회차 R-qv3)

1. **qverify**(파라미터 `verify_rule = qv-3` · `plant_rule = plant-1` · `filter_table`(권한 표 판 이름) · `votes_m`(선택 — 측정 갈래만 3)): 새 호출 넷(③) · 꼬리표(④ — 규칙 `qv-vote-tag-1` · 반사실 처분 `qv-cf-1` — 〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕) · 심기(⑥) · 문항 줄 검사 결과(②④) · 산출 머리 `judge_pack{verify_rule, prompts_sha256, filter_table}` · measure 새 칸 `respgen.qverify.votes{<호출>: {k_hist}}` · `respgen.qverify.planted{by_kind{planted, code_detected, verifier_detected}}` · 사후 검사 `qv.plant_isolated`. 판 1·2 바이트 불변(골든).
2. **inspect-sheet · inspect-import**(`axes_rule = qg-insp-3`): 시트에 검사 결과 열쇠 · 심은 사본(표시 없이 섞음) · 풀이 세션 ⓡb · **짝 대조**(선택 역할 `compare_report` 하나 이상 — 같은 후보를 다른 판정판·반복으로 판정한 qv_report: ②′ 의 네 칸 · 새 보류 · 새 통과 전수(각 ≤ 30) + 같은 칸 각 15 · 칸 크기 가중) · 지시서 `AXIS_TEXT` 판 3(③ SFT·RL 보강) → 반입 칸 `filter_quality{defect_view, valid_view, counts}` · `by_check` · `sensitivity` · `grade` · `change{<판>: {new_hold{n, defect}, new_pass{n, ok}, rerun_flip, delta{defect_view, valid_view}}}`.
3. **새 명령 `insp-tally`**(CPU · 결정적 · 읽기만): 여러 `qgen_inspection` 산출(many) → 같은 규칙 판 · 같은 권한 표 판 · 같은 끝점 계열 · 같은 판정자 판(판정 모델 + 지시서 sha — D2-1291)끼리 첫 판독 혼동행렬을 가중 합산 → `tally.json{by_check{…, authority_suggestion ∈ keep | promote | demote | insufficient}, filter_quality, sensitivity, alarm, change_points}` — 제안은 보고일 뿐 설정을 바꾸지 않음(D2-0048). 새 타입 `qgen_insp_tally`(소비 역할 없음) · 입력 `qgen_inspection` 은 **운영 소비자 없음 — 개발 진단 respgen insp-tally 만**(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 감사 QF2). `qg-tally`(§35.35 ⑨ ⑤)는 ⑦ ④ 의 샤드 칸을 더함(판정자 추정 유효 채택 수는 `insp-tally` 산출을 선택 입력으로 받을 때만 — 없으면 null).
4. **qanswer**: 탈락 응답 글 · 문장별 라벨을 `qa_report` 에(⑤ ②)(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 구현은 **`qgen_sft_jsonl` 장부 `calls` 에서 다시 읽음**(`qarun.replay` — qa_report 는 「글 없음」 타입이라 넓히면 판 1·2 바이트가 바뀜 · §45.2 ①) · `claim_fail` 은 구현하지 않음 — 지금 규칙 = 버림(D2-1283 ④) · 다시 쓰기 보고 전용 경로와 결정적 주장 누락 보고(D2-1286)는 첫 SFT 시범 전 작은 회차) · (Q2-298 이 보고만 경로를 고르면) 파라미터 `claim_fail = drop | rewrite_report` — `drop` 이 지금 규칙의 이름.
5. **설정 잎 초안**(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 **실키로 옮김** — 정본 config `qa.gen.filter`(표 t1 · 심기 · 경보선) · `qa.gen.inspect.mass`(표본 하위 덩이 `sample` · `repeat_share` · `sensitivity_min`) · 값 사람 결정 D2-1283. 아래 초안의 꼴은 파라미터 꼴과 다름(감사 QF5 — `filter_table` 은 표 안에 `name` · `mass` 는 칸 셋만 · `targets` 는 용도 → `{residual_max}`) — 역사):
   ```yaml
   # qa:
   #   gen:
   #     filter:                     # QV-filter(respgen §35.36) — qv-3 run 만 읽음
   #       tables:
   #         t1:                     # 권한 표 판 — 판을 바꿀 땐 새 이름을 더함(옛 판은 끝난 run 이 읽음)
   #           report_only: [qv.axis.scope_terms, qv.axis.modality_quote, qv.axis.source_identifiable, qv.axis.question_determinate, qv.axis.general_knowledge]
   #           votes_drop_at_k: null # Q2-297 — 기본 없음(반복 판정을 거름에 쓰지 않음)
   #       plant: {per_kind: null}   # Q2-296
   #       targets: {cpt: null, sft: null, rl: null}   # Q2-295 — 보고 대조값(관문 아님)
   #     inspect:
   #       mass: {pass_per_source: null, vdrop_per_reason: null, gdrop_per_reason: null, repeat_share: null, sensitivity_min: null}  # Q2-296
   ```
6. **타입 문안**(types.toml — record 문자열은 시험 오라클이 파싱하므로 구현 회차가 test-engineer 와 한 커밋): `qv_report` 문항 줄 칸 `checks{<검사>: pass|fail|skip}` · `votes{…}` · 머리 `planted[…]` · `judge_pack` · `qgen_inspection` 칸 `filter_quality` · `by_check` · `sensitivity` · `change` · `grade` 닫힌 값 셋 · 새 타입 `qgen_insp_tally`. 기존 소비자 요구(`requires`) 불변 — 새 칸은 하류 요구가 아님.
7. **폐포 검사**(이 회차 — 선언 사이): ① 새 frozen 게이트 없음(gates.toml 불변 — ⑦ ②) ② 소비 요구 ⊆ 생산자 검사: qgen·qverify·qanswer 산출의 하류 `requires` 불변 · 새 사후 검사 `qv.plant_isolated` 는 생산자 자기 검사(mix 의 qgen 입력 요구에 넣을지는 구현 회차 제안 — 넣으면 types `requires` 와 qverify postcheck 같은 이름 · checks 와 requires 양쪽에 두지 않음) · `qgen_insp_tally` 는 소비 역할 없음 · `qgen_inspection` 은 운영 소비자 없음 — 개발 진단 respgen insp-tally 만(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 감사 QF2) ③ 단계 그래프: chunk `select` → respgen `qgen`(판 3) → `qverify`(qv-3 · plant-1 · Vertex) → (SFT) `qanswer` → `inspect-sheet`(qg-insp-3 · `compare_report`) → 판정자 세션(개발 시점) → `inspect-import` → `insp-tally`(샤드 여럿) → `qg-tally`.

#### 35.36.9 police_bench 방식 대응표 — 도입 / 우리 용도로 바꿔 도입 / 참고만(벤치 전용 문턱·꼴만)

| police_bench 방식(㉡ 교훈 문서 · v15 재검토) | 구분 | 이 계약의 자리 · 바꾼 점 · 참고만인 까닭 | 상태 |
|---|---|---|---|
| 교훈 3 판정 모델 = 명백한 결함 하한 · 통과율을 품질로 보고 안 함 | **도입** | ①1 — 품질 보고는 판정자 기준 두 관점 지표만 | 이번에 반영(총평 금지·닫힌 질문은 35.11 에 있었음) |
| 교훈 4 · §3.3 결정론 검사 먼저 | **도입** | ①2 · ③ — 새 호출은 인용 + 코드 판정 · 코드가 판정한 문항은 gpt-oss 판정에 쓰지 않음 | 이번에 반영 |
| 교훈 6 생성자 ≠ 판정자 계열 | **도입** | ①3 — 반복 판정은 계통 오류를 못 지움 · 생성기 계열 판정 추가 안 함 | 이미 반영 + 명시 |
| 교훈 7 · v15 P-3 일치 수 꼬리표 · 다수결 한계 | **바꿔 도입** | ④ — 꼬리표는 측정 갈래에서만 · 다수결 기본 채택 안 함(police_bench 도 접음) · 거름은 순효과 확인 뒤(Q2-297) | 이번에 반영 |
| 교훈 8 판정자 흔들림 · 짝 비교 | **도입** | ①6 · ②⑥ 최소 적중 20 · 자기 일치 0.80 · 누적 | 이미 반영(35.16 ⑤) + 이번 |
| v15 P-2 판정 지시 변경 = 같은 고정 표본 · 기존판 반복 · 새 보류/새 통과 따로 검수 | **도입** | ②′ `qv-change-1` · 승격 근거 = 사람 결정 D2-1276 (나) 확정 | 이번에 반영 |
| v15 두 관점(결함 양성 ↔ 유효 양성) | **바꿔 도입** | ② — 우리 판정자는 결함 양성 · 같은 칸에서 두 관점 분자·분모를 모두 | 이번에 반영 |
| S′ = min(정밀도 ÷ 0.70, 재현율 ÷ 0.75) | 계산법 **바꿔 도입** · 문턱 **참고만** | ② 진단 칸 `shortfall` 에 우리 목표(Q2-295)를 넣음 · 0.70·0.75 는 벤치 출고 기준 | 이번에 반영 |
| 출고 기준 v2(정밀도 ≥ 0.70 · 재현율 ≥ 0.75) · 「유효 ≥ 부모 수」 | **참고만** | 벤치 출고 승인선 — 우리는 용도별 목표(Q2-295) · 양 목표 1:1(D2-1257) | 참고값으로만 적음 |
| §1.5 1차 판정 지시 v2.0 유일성 시험 | **도입**(4지·참거짓) · **바꿔 도입**(단답·회상) | 35.11 ③ⓑ · ③ 질문 결정성의 「다른 답 구절」 | 이미 반영 + 이번 |
| §1.5 지식 축 문턱 · 반대 답 시험 | **바꿔 도입** | ③ SFT·RL `easy_risk` 판정 지시(구체 경로 한 문장일 때만 fail) — 지위는 보고만 · CPT 는 쉬움 축 없음(회상 학습) | 이번에 반영 |
| §1.5 같은 조치 시험 | **바꿔 도입** | ③ SFT·RL 4지 `distractor_valid` 판정 지시 — CPT 는 「명백히 틀림」만(35.4.1) | 이번에 반영 |
| §1.5 7축 · 5점 정책 | **바꿔 도입** | 합격 = 적용 축 모두 pass · 평균 상쇄 금지 · 미결은 결측(35.26 ⑤) — 5점 척도 대신 pass/fail | 이미 반영 |
| §1.5 7축 가운데 역량 부합 · 업무 의미 | **참고만** | 평가 문항의 변별·역량 축 — 학습 문항 기준과 다름(35.4.4 · D2-1174) | — |
| §1.6 자동 판정 통과 · 탈락 양쪽 표본 | **도입** | Q2-278 층 셋 · 생산 중 고정 수는 Q2-296 · 탈락 비율 20%(police_bench) 대신 10%(사람 결정 D2-1189 — 그대로) | 이미 반영 + 이번 |
| §1.6 알리지 않은 심은 결함 4 종 × 2 · 같은 묶음을 판정 모델에도 · 탐지율 < 0.5 재훈련 | **도입** | ⑥ — 감사자 둘 · qverify · 판정자 · 코드 행을 따로(v15 ③) · 하한 값은 Q2-296(후보 0.5) | 이번에 반영(감사자용은 35.16 D 에 있었음) |
| §1.6 사람 시간은 미결 쟁점에만 | **바꿔 도입** | 판정자 표본은 층화 무작위 유지(필터 정확도를 치우침 없이) · 미결 쟁점 몰아주기는 사람 감사(35.16) 쪽 | 이미 반영 |
| §5.3 ⑤ 맹검 헛경보 — police_bench 는 관문 제외 · 우리는 거름에 쓰고 헛경보를 계속 잼 | **바꿔 도입** | ② 잘못 버림 몫 상시 측정 | 이미 반영 + 이번 |
| v15 P-1 맹검 원문 대조(키 가림) 증분 ΔS′ +0.023 | **참고만**(결과) | 우리 맹검 풀이(35.11)는 유지 · 호출을 늘리지 않음(CPT 맹검 늘 2 번 안은 넣지 않음) | 이번에 반영 |
| v15 서빙 프로필 · 기동 검증 · 고정 부하 대조 | **도입** | 서빙 손잡이·벤치(D2-1268) · ⑦ ④ 변경점 기록 | 이미 반영 + 이번 |
| v15 끝점 교체 전 고정 문항 짝 보정(P-V) | **도입** | VX-0(35.34 ⑨ · D2-1257 뒤바뀜 ≤ 5%) · ⑦ ④ 끝점 바뀐 샤드 누적 조건 · 정답 축 결과로 다른 축 동등성을 인정하지 않음 | 이미 반영 + 이번 |
| v15 생산량 = 생성 수 · 검사 통과 수 · 감사 추정 유효 채택 수 구분 | **도입** | ⑦ ④ | 이번에 반영 |
| v15 G2 4지 오답 근거(블록 ID · 극성) | **바꿔 도입 후보** | 생성 쪽 — 이 회차(판정 필터) 범위 밖 · SFT·RL 4지 생성 중간값으로 별도 생성 회차에서 한 가지 변경으로 시험(v15 ④) · 인용 존재만으로 의미상 반박 인정 안 함 | 다음 생성 회차 |
| police_bench 문항 꼴 9 가지 · 처리량·수율 수치(881·2,301 토큰/초 · 유효 68.8/150) | **참고만** | 벤치 꼴·장비 기준선(D2-1273) — 우리 꼴 집합(35.7)·우리 실측 | — |

#### 35.36.10 순서 — 담금질 소표본 · 첫 SFT 시범에 함께 싣기

1. **생성은 기다리지 않음**: 판 3 은 검증 쪽 규칙이라 `qgen_cpt_qty`(36 청크)와 파동 1 생성 샤드는 지금 계획(§35.35 ⑨)대로 — 검증만 나중에.
2. **1:1 소표본**(〔QG-wire3 정렬 2026-12-05 — §35.37 ⑤〕 배선됨 — 단계 이름·시트 대상·ⓠ 층은 §35.37 ③): `qverify_cpt_qty`(판 2 — §35.35 계획 · ⓠ 판정의 기준) + **`qverify_cpt_qty_rerun`**(판 2 반복 — 씨앗만 다름 · 잡음 폭) + **`qverify_cpt_qty_qv3`**(같은 후보 · qv-3 · plant-1 · 새 축 m = 3 측정 갈래 · Vertex) → inspect-sheet(qg-insp-3 · `compare_report` = 판 2 · 판 2 반복) → 판정자 세션 → 반입 → ②′ 짝 대조(새 보류 · 새 통과 · 잡음 폭) · 두 관점 지표 · 꼬리표 곡선 · 민감도. **같은 후보의 짝 대조**라 「바꾼 것 하나」(판정판) 규칙에 맞음. ⓠ 판정(§35.35 ④)은 판 2 기준 그대로 — 판 3 결과는 ⓠ 를 바꾸지 않고 「파동 1 검증에 어느 판을 쓸지」의 재료(사람 — Q2-295·297).
3. **첫 SFT 시범**(판 3 재설계 §4.3): qgen sft(판 3) → qverify(qv-3 · plant-1) → qanswer(`claim_fail` — Q2-298) → inspect-sheet(ⓡa · ⓡb · 심은 결함) → ⑤ 의 거름 전·후 결함률 · 주장 대조 두 관점 지표.
4. **파동 1 샤드 검증**: 위 2 의 결과와 Q2-295~297 결정 뒤 고른 판 · 권한 표 `t1` 로 · 샤드마다 판정자 표본(Q2-296) → `insp-tally` 누적 · `qg-tally` 생산 보고 → 권한 표 새 판은 ②⑥ · ②′ 규칙(D2-1276)으로.

#### 35.36.11 구현 회차 R-qv3 · 영향받는 도구

- **respgen**(tool-builder — 어림 2~3 실작업일): `qvprompt`(새 호출 넷 · 판 3 사본 sha) · `qvrun`(꼬리표 · 권한 표 판 읽기 · 문항 줄 검사 결과 · `judge_pack`) · 새 `qvplant`(`QV_PLANT_V1` · `QV_MODALITY_CLASS_V1`) · `insp`/`insp2`(시트 열쇠 · 심은 사본 · `compare_report` 여럿 · 풀이 ⓡb · 두 관점 지표 · 지시서 판 3) · 새 명령 `insp-tally` · `qg-tally` 칸 · `qarun`(탈락 응답 보고 · 선택 `claim_fail`) · `[compat]` 골든(판 1·2 바이트 불변).
- **pmodel-core types.toml**(문안 ⑧ 6 — test-engineer 와 한 커밋) · **pmodel-testing**(오라클 · 골든 · 음성 대조: 심은 사본이 records 에 새면 `qv.plant_isolated` 실패 · 인용 불일치 결측 · 두 관점 지표가 같은 네 칸에서 복원됨).
- **레시피 · 설정**(배선 회차 — contract-designer): 새 단계 `qverify_cpt_qty_rerun` · `qverify_cpt_qty_qv3` · 시트·반입 · `insp-tally` 단계 · 설정 덩이 `qa.gen.filter` · `qa.gen.inspect.mass`.
- **조율자 몫**: `.claude/agents/inspector.md` — ③ SFT·RL 판정 지시 보강 두 줄(지시서 판 3) · 「시트 폴더 밖을 읽지 않음」 확인. 35.16 감사 지시에 같은 심은 사본 섞기(⑥ ⓓ — data-engineer 감사 절차).
- **영향 없음**: mix(입력 꼴 · 요구 불변 — 사본 격리는 생산자 검사) · rl · trainset · spine.

### 35.37 배선 회차 QG-wire3 — 생산 서빙 S2 · 판정 필터 값 · 1:1 소표본 단계 · 파생 없이 목표 점검 · 계약과 구현 기록 정렬 · 파동 1 초안(2026-12-05 contract-designer · 사람 결정 D2-1271 ②(1:1 값) · D2-1278(파생 없이 점검) · D2-1283(필터 값) · D2-1285 ②(편향 짝) · D2-1286(결정적 주장 — 첫 SFT 시범) · D2-1289(서빙 S2) · 서빙 벤치 D2-1287 · 구현 D2-1268·1269·1288 · 감사 D2-1290)

> **적용 · 호환**: 이 절은 새 단계 여덟과 새 설정 덩이만 다룬다. 끝난 단계(파일럿 · 확인 · 서빙 벤치)가 읽는 잎은 값이 그대로다 — 설정 파일에 닻 셋(`&qg_verify` · `&qg_rev2_cpt` · `&qg_serve_s2`)만 더함(닻은 읽힌 값을 바꾸지 않음). 값의 정본은 `recipes/police/config/qgen.yaml` — 이 절은 값을 되풀이하지 않고 잎 이름을 가리킨다.
> **수치 출처**: ㉡ = 원문에서 읽음(벤치 기록 `work/qgbench/chain.log` · 장부 D2-1269·1287) · ㉠ = 이 회차가 잼(설정을 도구 파라미터 모델에 넣어 검증 · `pmodel status` 전후).

**1. 생산 서빙 = 벤치 S2 · 재현 보증 바꿈 `qg-repro-2`(사람 결정 D2-1289)**

- **설정**: `qa.gen.serve` = 벤치 팔 `qa.gen.bench.s2` 통째(병합 키 — 값 한 곳) + 엔진 수 4(기계 값 — 보이는 장 8 ÷ 텐서 병렬 2 · 도구 시작 전 검사 「텐서 병렬 × 엔진 수 ≤ 보이는 장」) + 나머지 손잡이 여섯은 null(S2 도 주지 않음 — null 은 도구 본문에서 빠짐). 읽는 run = `qgen_cpt_qty` — 파동 1 생산 샤드도 이 덩이를 그대로 읽음(§35.35 ④ 「통과 뒤」).
- **무엇이 바뀌나**: §35.33 ③ 의 「같은 설정 → 같은 바이트」 원칙(§35.33 끝 표 「유지 — 재현이 안 되는 설정은 빨라도 쓰지 않음」)과 벤치 판정 ① 「재현 실패 팔 = 탈락」을 **qgen 31B 생성에 한해** 사람 결정으로 면제. ㉡ S2 같은 입력 두 run 의 후보 id 가 18 씩 다름(D2-1287) — 기존 정적 방식(S0)도 재현 실패였음. CPU 명령(chunk · inspect-sheet · inspect-import · insp-tally)과 가짜 엔진 골든의 바이트 같음 규칙은 그대로.
- **재현 보증 세 겹(바이트 대신)**: ⓐ **계보** — 산출 머리·manifest 에 입력 content_id · resolved params(서빙 손잡이 포함) · 소스 지문 · 엔진 판이 남고, 호출 장부 `calls/` 에 요청·응답이 모두 남음(판정·검사를 다시 돌릴 재료) ⓑ **판정 계보** — 검증 산출 머리 `judge_pack`(판정 판 · 호출 글 묶음 sha · 권한 표 판) · 끝점 표 이름 · 반입의 판정 파일 sha ⓒ **필터 집계 허용 폭**(같은 입력 · 같은 설정 두 run 을 비교할 때 — 재실행 비교 시험 · 첫 샤드 기동 점검의 고정 부하 대조 · 서빙 프로필 변경 대조): 생성 쪽 = 코드 검사 통과 후보 수 · 계획에서 남긴 사실 수 · 계획 첫 호출 잘림 몫의 상대 차 ≤ 0.15(§35.33 ④ 판정 ③ 의 경보 폭과 같은 값 · ㉡ S2 짝 후보 129 대 126 · 사실 72 대 72) · 꼴 분포(원천 × 꼴 몫)는 보고만 / 판정 쪽 = 검증 처분 뒤바뀜 몫이 1:1 소표본의 판정 반복 짝(ⓐ × ⓑ — 아래 3)의 잡음 폭 안. **[설계 범위 — 사람 확인 대기: 폭 0.15]**.
- **도구 쪽 자리(구현 요청 — R-qg-mass-b 와 함께)**: 지금 `qg-compare`(규칙 `qg-cmp-1`)는 바이트를 안 봐도 후보 id 집합 · 처분 · 좌표가 같아야 통과 → S2 두 run 은 늘 다름. 집계 비교 모드(새 규칙 이름 · 위 ⓒ 칸 · 끝 코드 = 폭 안 0 / 밖 1)를 더함. 그때까지 조율자가 두 run 의 `respgen.qgen.counts` 로 대조.
- **결과**: run 안 이어 받기(덩이 부분 산출)는 그대로 됨 · 끝난 qgen 을 처음부터 다시 지으면 다른 산출(다른 content_id)이 남음 — 하류는 `@approved` 가 가리키는 판을 씀. 위험: 벤치 S2 는 문맥 10,240 · 생각+글 4,096 · 사실 상한 6 에서 잼(㉡ 선점 5) — 소표본은 16,384 · 10,240 · 32 라 열쇠-값 캐시 압박이 큼 → `qgen_cpt_qty` 의 `respgen.qgen.timing` 선점 수를 보고, 많으면 메모리 사용률 손잡이를 새 덩이(`serve2`)와 새 소표본으로(이 덩이는 읽힌 뒤 바꾸지 않음).

**2. 판정 필터 값 설정 덩이 — 키 자리를 파라미터 꼴에 맞춤(사람 결정 D2-1283 · 감사 QF5)**

| 설정 잎 | 도구 파라미터(모델) | 읽는 단계 | 지시 꼴과 다른 점 |
|---|---|---|---|
| `qa.gen.filter.tables.t1` | qverify `filter_table`(`QvFilterTable` — 엄격) | `qverify_cpt_qty_qv3` | 표 안에 `name: t1` 칸(레시피는 리터럴 자리가 없어 `{name, …표}` 를 지을 수 없음 — §45.3 ⑦) |
| `qa.gen.filter.plant.per_kind` | qverify `plant_per_kind` | `qverify_cpt_qty_qv3` | — |
| `qa.gen.filter.targets` | inspect-import · insp-tally `filter_targets`(`FilterTargets`) | `inspect_import_cpt_qty` · `insp_tally_cpt` | 용도 → `{residual_max}`(SFT·RL 도 스칼라가 아니라 같은 꼴) |
| `qa.gen.inspect.mass.sample` | inspect-sheet `mass`(`InspMass` — 칸 셋만 받는 엄격 모델) | (생산 샤드 시트 — 아직 없음) | 지시의 한 덩이 다섯 칸을 **하위 덩이 `sample`(칸 셋) + 형제 잎 둘**로 나눔 — 덩이째 넘기면 다시 판독 몫·민감도 기준 때문에 도구가 거부 |
| `qa.gen.inspect.mass.repeat_share` | inspect-sheet `repeat_share` | (생산 샤드 시트) | 위와 같음 |
| `qa.gen.inspect.mass.sensitivity_min` | inspect-import · insp-tally `sensitivity_min` | `inspect_import_cpt_qty` · `insp_tally_cpt` | 소표본도 같은 잎(값 한 곳) |
| `qa.gen.rev3.{verify_rule, plant_rule, axes_rule, bias_probe}` | 같은 이름 | 판 3 단계 | 갈래 정의 값(사람 값 아님) — `bias_probe: swap-1` 은 D2-1285 ② 편향 짝(처분에 쓰지 않음 · 설계 범위) |
| `qa.gen.qty.votes_m` · `qa.gen.qty.verify_rerun` | qverify `votes_m` · `verify` | `qverify_cpt_qty_qv3` · `qverify_cpt_qty_rerun` | 측정 갈래(m 3)·기존판 반복(맹검 씨앗만 다른 검증 덩이 — `qa.gen.verify` 병합) — 설계 범위 |

㉠ 여덟 단계의 설정 값을 도구 파라미터 모델(chunk `ChunkParams` · respgen `QgenParams` · `QverifyParams` · `InspectSheetParams` · `InspectImportParams` · `InspTallyParams`)에 넣어 검증 — 모두 통과 · qv-3 시작 전 검사(`v3_param_findings`) · 서빙 검사(`serve_findings`) 발견 0.

**3. 1:1 소표본 단계(레시피 실단계 · research 흐름 · 검증 셋은 `compute.network_stages`)**

| 단계(run) | 명령 | 입력 → 산출 | 뜻 |
|---|---|---|---|
| `chunk_qgen_qty`(qty) | chunk select 꼴 ⓐ | 원천 청크 일곱 @v3 · 제외 개발·확인 @v1 → `qgen-qty-chunks` | 층 여섯 × 6 · rel-1 등급(생산 모집단과 같게) · 부칙 제외 · 씨앗 `qa.gen.qty.seed` |
| `qgen_cpt_qty`(qty) | qgen(판 3) | → `qgen-cpt-qty-cands`(+ report) | 생산 프로필 `qa.gen.qty.cpt` · 한도 `qa.gen.qty` · 서빙 `qa.gen.serve` — 파동 1 생산이 이 파라미터 목록을 글자 그대로 씀 |
| `qverify_cpt_qty`(gpt-oss-120b) | qverify 판 2 | 같은 후보 → `qgen-cpt-qty.gpt-oss-120b`(+ report) | **ⓐ 기존판** · 1:1 판정 ⓠ4 · 양 지표의 출처 |
| `qverify_cpt_qty_rerun` | qverify 판 2 · 맹검 씨앗만 다름 | 같은 후보 → `qgen-cpt-qty-rerun…` | **ⓑ 기존판 반복** — 판정 재실행 잡음 폭(§35.36 ②′ 1) |
| `qverify_cpt_qty_qv3` | qverify 판 3 · plant-1 · m 3 · swap-1 | 같은 후보 → `qgen-cpt-qty-qv3…` | **ⓒ 신규판** · 권한 표 t1(새 검사 다섯 모두 보고만) |
| `inspect_sheet_cpt_qty`(qty) | inspect-sheet qg-insp-3 | 대상 ⓒ · 짝 대조 [ⓐ, ⓑ] · 후보 · 청크 · 지문 → `qgen-cpt-qty-insp-sheet` | 비율 규칙(`qa.gen.inspect.cpt_qty` — 생산 묶음 고정 수 `mass` 는 주지 않음: 포괄률·대응 없는 문항이 청크 층 두 세션에 있어야 함) |
| `inspect_import_cpt_qty`(qty) | inspect-import qg-insp-3 | 시트 + 판정 파일 → `qgen-cpt-qty-inspection` | 스위치 `qa.gen.inspect.cpt_qty.import_ready` · 민감도 기준 · 경보선 |
| `insp_tally_cpt`(qty) | insp-tally | 반입 하나 → `qgen-cpt-qty-insp-tally` | 같은 판정판 누적의 첫 묶음 · 파동 1 샤드 반입이 생기면 run 을 더함(앞 run 은 그대로) · 소비자 없음 |
| `qg_tally_cpt_qty`(qty · qty_insp) 〔D2-1297〕 | qg-tally(CPU · 읽기만) | `verified` = ⓐ 하나 · 제어 `list` = 소표본 목록 · (qty_insp 만) `inspections` = 판 3 반입 → `qgen-cpt-qty-tally` · `qgen-cpt-qty-tally-insp` | 파생 없이 목표 점검 표(아래 4) · 양 지표 ⓠ4(`ratio_band` · 파동 1 층 `band_sources`) · 단가 · `scope = upto`(소표본 청크엔 샤드 표지가 없어 `all` 이면 `tally.partition` 거부) · 소비자 없음 |

- **시트 대상을 ⓒ 로 둔 까닭(설계 범위 안의 결정 — 장부 기록 요청)**: 짝 대조 입력 `compare_report` 는 「대상 = 신규판」을 전제함(파라미터 설명 `params.D_COMPARE_REPORT`). 권한 표 t1 은 새 검사에 탈락 권한을 주지 않으므로 ⓒ 의 **처분 규칙은 판 2 와 같고** 다른 것은 호출 결과의 재실행 변동뿐(ⓐ × ⓑ 로 잼) → 1:1 판정 ⓠ1~ⓠ3(§35.35 ④)은 이 시트의 층(ⓐ 통과층 · ⓚ 청크 층)으로 읽고, ⓠ4 와 양 지표는 `qverify_cpt_qty`(ⓐ)의 measure 로 읽는다. §35.36 ⑩ ② 「ⓠ 는 판 2 기준 그대로」는 「판 2 처분 규칙 · 판 2 판정 축」으로 읽음. ⓐ 실행만으로 ⓠ 를 엄격히 재려면 판 2 시트를 하나 더 지어야 해 판독이 두 배 — 추천하지 않음.
- **〔D2-1297 정렬 — 설계 리뷰 135845Z ① 조건 · 구현 §46.1〕 판 2 품질 ⓠ 표본은 판 2 실제 채택 집합에서**: 위 문단의 「ⓠ1~ⓠ3 은 이 시트의 층(ⓐ 통과층 · ⓚ 청크 층)으로 읽음」을 바꾼다. 시트 파라미터 `quality_from = base`(설정 `qa.gen.inspect.cpt_qty.quality_from` · 레시피 `inspect_sheet_cpt_qty`) — 층 ⓠ(`q|<원천>`)를 `compare_report[0]`(ⓐ 기존판)의 **실제 채택 집합**에서 층 ⓐ 와 같은 몫·같은 해시 순으로 뽑고, 이미 판 3 시트의 다른 층 표본인 문항은 그 **첫 판독을 재사용**(열쇠 줄 표지 `quality` 만 — 다시 읽지 않음) · 빠진 것만 층 q 로 더함(혼동행렬 밖) · 청크 층 ⓚ 의 문항 = 같은 청크의 판 2 채택 문항(ⓠ2 분모). 까닭: 판 2 와 판 3 은 처분 규칙이 같아도 호출 결과의 재실행 변동(ⓐ × ⓑ 로 재는 그 폭)만큼 채택 집합이 달라, ⓒ 통과층으로 읽은 ⓠ 는 「판 2 기준」이 아님 — 판독 증가분은 겹치지 않는 문항뿐이라 위 「시트 둘 = 판독 두 배」를 피함. 반입은 `quality_base{strata, by_axis{sample, weighted}, q3_axes, unmapped}`(규칙 `qg-insp-q-1`) — ⓠ1·ⓠ3 은 이 칸, ⓠ2 는 `unmapped` · `qg_tally_cpt_qty` run `qty_insp` 의 `noderiv.quality` 가 같은 칸을 옮겨 적음. ⓠ4 · 양 지표는 그대로 ⓐ measure.
- **순서**: 청크 → 승인 → 생성(`--limit` 기동 점검 산출은 승인하지 않음) → 생성 판정 ⓖ → (D2-1271 ② 대로) 대량 생성 시작 ‖ **R-qg-mass-b 커밋 뒤** 검증 셋을 같은 끝점에서 차례로(끝점은 열쇠 밖 — 지역 gpt-oss 든 Vertex 든 셋이 같아야 짝 대조가 판정판 하나만 다름) → 셋 승인 → 시트 → 승인 → 판독(청크 층 두 세션 규칙 그대로) → 스위치 켬 → 반입 → 승인 → 누적. 검증 셋이 R-qg-mass-b 뒤인 까닭: `respgen.qverify.cpt_len` 은 measure 라 이미 끝난 run 에 나중에 붙일 수 없음(재실행은 spine 재사용으로 막힘).
- **사전 등록 씨앗(장부 기록 요청 — 뽑기 전)**: 청크 뽑기 `qa.gen.qty.seed` · 시트 `qa.gen.inspect.cpt_qty.seed` · 반복 검증 맹검 씨앗 `qa.gen.qty.verify_rerun.seeds`.

**4. 파생 없이 목표 점검 `qg-noderiv-1`(사람 지시 D2-1278) — 소표본 집계에 들어가는가**

| 점검 | 재료(산출 · 칸) | 지금 |
|---|---|---|
| ① 양 — 청크별 문답 토큰 ÷ 원문 토큰(목표 ≈ 1 · 범위 = `qa.gen.qty.criteria.ratio_band`) | ⓐ 검증 measure `respgen.qverify.cpt_len{ratio, ratio_no_evidence, 청크별}`(§35.35 ③) | **없음** — R-qg-mass-b 구현 뒤(그래서 검증 셋을 그 뒤에 돌림) |
| ② 포괄 — 판독자가 청크만 보고 센 출제 가능 사실 가운데 문답이 다룬 몫 | 반입 `coverage.share`(청크 층 ⓚ1 → ⓚ2 — 판정자 분모) · 보조 `respgen.qverify.coverage.touched_share`(계획 분모 — 보고만) | 있음 |
| ③ 다양성 — 같은 사실을 다른 회상 단서로 묻는 몫 · 꼴 분포 · 근접 중복 | `respgen.qverify.coverage.forms_per_fact{1, 2}` · `respgen.qverify.chunk_forms{distinct_forms, form_mix}` · `respgen.qverify.counts.dropped.dedup` ÷ `in` | 있음 |
| ④ 품질 — 닫힌책 · 출처 특정 · 결함률 | 반입 `filter_quality`(두 관점) · 닫힌책 축(하위 코드 A2 는 출처 규칙 몫 — 보고만) · qgen `funnel.source_specific.by_source` | 있음 |

- **미달일 때 원인 셋**(문턱은 새로 두지 않음 — 양 범위만 쓰고 나머지는 보고): ⓐ 사실이 모자람 = 판독자 출제 가능 사실 수(ⓚ1)가 적고 계획 사실이 그와 비슷 ⓑ 사실당 꼴이 모자람 = `forms_per_fact{1}` 몫이 크고 qgen `funnel.facts_no_form` · 코드 후보 없는 사실(`facts_cand_null`)이 많음 ⓒ 다양성 부족 = `forms_per_fact{2}` · `distinct_forms` 가 낮거나 `dedup` 이 큼. ⓒ 이면 CPT 에도 파생(다른 조건·요소) 도입을 사람에게 제안(D2-1278).
- **집계 자리**: 지금은 칸이 measure·반입에 흩어져 있고 한 표로 묶는 도구가 없음 → 조율자가 위 칸으로 표를 지어 장부에 적음(판정 재료 — 읽는 도구 없음, `qa.gen.qty.criteria` 와 같은 지위). **구현 요청(R-qg-mass-b)**: `qg-tally` 가 소표본 검증 산출(ⓐ)과 반입(선택)을 받으면 `noderiv{amount, coverage, diversity, quality, cause}` 칸을 냄(보고만 · 문턱 = 양 범위만) — 실행 시점에 에이전트 없이 같은 표가 나오게(D2-0021).
  〔D2-1297 — 구현 §46.1 뒤 배선〕 레시피 `qg_tally_cpt_qty`: run `qty`(ⓐ 승인 뒤 바로 — 양 · 다양성 · 단가) · run `qty_insp`(판 3 반입 승인 뒤 — 포괄 ⓚ · 품질 `quality_base` 더함). 판 3 반입의 대상은 ⓒ 라 ⓐ 줄의 「판정자 추정 유효 채택 수」는 null(대상 판이 같은 반입 하나일 때만 셈 — §46.2 ③). ⓑ·ⓒ 를 `verified` 에 넣지 않음 — 같은 후보·같은 청크라 청크·채택을 겹쳐 셈.

**5. 계약 ↔ 구현 기록 정렬(§35.33 · §35.36 ↔ §44 · §45 · 감사 D2-1290)**

| 어긋남 | 정본으로 삼는 쪽 · 처분 | 자리 |
|---|---|---|
| §35.33 ② ③ 「fixed 덩이면 엔진 수가 본문에서 빠짐」 ↔ §44.2 ① 열쇠에 남김 | 구현(남김) — 실엔진 1 대 2 이상 바이트 같음 증명 전에는 빼지 않음 | §44.2 ① |
| §35.33 ④ 팔 셋 · 장 8 ↔ 팔 넷(S2a) · 장 12 | 구현 | §44.2 ② |
| §35.33 ③ ② 「run id 만 다른 두 run 은 독립」 전제 ↔ 부분 산출 공유 결함 | 구현(부분 산출 자리에 산출 이름 칸)이 계약 요구로 들어감 | §44.2 ④ |
| §35.33 ⑧ `runcost.py` 단계별 시간 ↔ measure `respgen.qgen.timing` | 구현 | §44.3 ⑤ |
| §35.33 ② `verify_concurrency` · `engine_kv_dtype` | 철회 — 검증은 Vertex(D2-1243) · KV 자료형은 벤치 밖 | §44.3 ② |
| §35.33 「같은 설정 → 같은 바이트」 · 벤치 판정 ① | qgen 31B 에 한해 사람 결정 D2-1289 로 면제 → 위 1 | 이 절 1 |
| §35.36 ④ 꼬리표 이름 `qv-vote-1` ↔ `qv-vote-tag-1` · 반사실 `qv-cf-1` | 구현 이름 · §35.17 ③ 에 셋 등재(QF14) | §35.36.4 머리 · §35.17 ③ |
| §35.36 ⑤ ② · ⑧ 4 「qa_report 에 탈락 응답 글」 | 구현(응답 산출 장부 `calls` 다시 읽기) | §35.36.8 4 · §45.2 ① |
| §35.36 ⑧ 4 `claim_fail` · D2-1286 결정적 주장 누락 보고 | 지금 규칙 = 버림 · 보고 자리만(`decisive_claims` status not_run) — 첫 SFT 시범 전 작은 회차(지시문 계약 필요) | §45.6 ④ · §45.7 ③ |
| §35.36 ⑥ ⑥ · §45.2 ⑭ 등급(자기 일치 포함) ↔ §45.6 ② 민감도만(QF3) | §45.6 ②(조율자 확정) — 자기 일치는 승격 제안 조건만 | 두 곳 표시 · §45.3 ⑬ |
| §45.1 `filter_targets{precision_min, recall_min}`(QF4) | `{residual_max}`(D2-1283 ①) | §45.1 |
| §35.36 ⑧ 5 설정 초안 꼴(QF5) | 위 2 의 꼴 | §35.36.8 5 · 설정 |
| §35.36 ⑧ 7 ② · types 「qgen_inspection 소비자 없음」(QF2) | 「운영 소비자 없음 — 개발 진단 respgen insp-tally 만」 | §35.36.8 3 · 7 · types.toml 두 줄 |
| types `qgen_insp_tally` 주석 민감도 칸 두 번(QF7) | 한 칸으로 | types.toml |
| 출처 특정 · 질문 결정성 승격(탈락 사유 없음 — QF8) | 다음 계약 회차(D2-1290 ④) — 그동안 t1 에서 보고만 | §45.3 ⑥ |
| `qv.plant_isolated` 의 mix 입력 요구 · `valid_view.shortfall` 미산출(QF11) | 요구로 올리지 않음(제안) · 재현율 목표가 없어 칸 없음 | §45.3 ⑭ ⑮ |
| §35.36 ⑦ ④ · ⑧ 3 끝 `qg-tally` 칸 | R-qg-mass-b(+ 위 4 의 `noderiv` · 1 의 집계 비교) | §45.3 ① |
| 감사 QF1 · QF6 · QF13(insp-tally 제안 범위 · measure 문안 · 누적 열쇠에 판정자 판) · QF12(inspector 지시) | **반영됨** — tool-builder 작은 회차 D2-1291(커밋 b0279fc0 — QF1·QF6·QF13 · [compat] ⑬) · 조율자 inspector.md 판 3 정렬(QF12) · 이 회차는 레시피 `judge_instructions` 자리(설정 `qa.gen.inspect.cpt_qty.judge_instructions`)·types 문안만 | §45.2 ⑮ · §45.8 |

**6. 파동 1(22,139 청크 ㉡ D2-1269) 목록 · 조각 — 설계 초안만(실단계는 소표본 결과 뒤)**

- 단계 꼴은 레시피 주석 초안 그대로(`chunk_qgen_mass_w1` → 사람 승인(첫 목록 — 등급별 청크 수를 §35.35 ⑤ 표와 대조 · 법무부 소관 행정규칙 1,350 포함 D2-1271 ②) → `chunk_qgen_mass_w1_shards`(판 고정 `@v<N>`) → `qgen_mass_w1` run s<k>(파라미터 = `qgen_cpt_qty` 글자 그대로 — `qa.gen.qty` · `qa.gen.serve`) → `qverify_mass_w1_s<k>` → 샤드 시트(`mass` 고정 수 · `qa.gen.inspect.mass`)·반입 → `insp_tally_cpt` run `w1_upto_<k>` → `qg-tally`). 설정 초안 `qa.gen.mass.w1` 은 주석 그대로.
- **지금 실단계로 두지 않는 까닭**: ⓐ 샤드 크기 = ⌊8 × 86,400 ÷ c ÷ 250⌋ × 250 의 단가 c 는 S2 · 장 8 · 소표본 한도(문맥 16,384 · 상한 32)에서 잰 31B GPU 초 ÷ 청크여야 함 — 벤치 S2 의 117 초 ㉡(엔진 하나 · 문맥 10,240 · 상한 6)를 쓰면 과소 ⓑ 샤드 검증 규칙 판(판 2 또는 판 3 + 권한 표 판)은 소표본 짝 대조와 사람 판단(D2-1276 (나)) 뒤 ⓒ 대량 생성 시작은 생성 판정 ⓖ 통과 뒤(D2-1271 ②).
- 배선 때 새 흐름 `qgen_mass`(flows/) · 샤드 검증 단계 이름은 `compute.network_stages` 에.

**7. 열쇠 · 폐포(이 회차)**

- 끝난 단계: 읽는 잎 값 불변(닻 셋 · 덩이 추가만) · `pmodel status` 전후 run 상태 대조 ㉠(회차 보고).
- 폐포 ① 새 frozen 게이트 없음(gates.toml 불변) ② 소비 요구 ⊆ 생산자 검사 — 새 단계의 소비 역할은 모두 기존 역할(chunk select `source_chunks` → qgen `chunks` 요구는 select 산출의 postcheck 에 있음 — R-qg-mass-a · `compare_report`·`inspections` 는 R-qv3 tool.toml) · types `requires` 불변 ③ 단계 그래프 `source_chunks` → `qgen_candidates` → `qgen_verified_jsonl`·`qgen_report`(셋) → `qgen_inspect_sheet` → `qgen_inspection` → `qgen_insp_tally` 가 타입으로 이어짐.

**8. 사람이 정할 것**

| 무엇 | 추천 | 이유 한 줄 |
|---|---|---|
| S2 재현 대신 쓰는 집계 허용 폭(같은 입력 두 run 의 통과 후보 · 남긴 사실 · 잘림 몫 상대 차) | 0.15 · 판정 쪽은 소표본 반복 짝의 잡음 폭 | 벤치에서 이미 쓴 경보 폭이고 S2 실측 차(후보 2.3% · 사실 0%)보다 넉넉해 서빙 변동은 통과시키고 설정 오류는 잡음 |

### 35.38 배선 회차 VX-wire — VX-0 판정 동일성 단계 · 뒤바뀐 후보 재판독 · 파동 1 판정 끝점 방침(2026-12-05 contract-designer · 장부 D2-1303 · 사람 결정 D2-1257(기준 ≤ 5% · 뒤바뀐 후보 재판독) · D2-1243(Vertex 로 옮김) · D2-1250(동시 상한) · 계약 §35.34 ⑨ · 구현 §47)

> **수치 출처**: ㉠ = 이 회차가 직접 셈 — 기준선 산출 머리 `qgen-cpt-qty.gpt-oss-120b`·`qgen-cpt-qty-rerun.gpt-oss-120b`(`counts.in` 382 · `served.endpoint_model` = `openai/gpt-oss-120b`) · 설정 잎 풀이(spine `load_bundle` + `cfg_get` — 새 두 검증 단계의 consumes·풀린 파라미터가 기준선 둘과 각각 같음) · 도구 모델 검증(시트·반입 파라미터 `model_validate` 통과 — 집중 목록 sha 는 가짜 값으로).

**1. §35.34 ⑨ 에서 바뀐 것(조율자 지시 D2-1303 — 계약 판을 올리지 않는 배선 범위)**

| §35.34 ⑨ 문안 | 이 회차 | 까닭 |
|---|---|---|
| 기준선 = 파일럿·확인 후보(판 1·판 2) · 규칙 `qv-1` | 기준선 = 1:1 소표본 판 2 판정 `qverify_cpt_qty`(ⓐ)·`_rerun`(ⓑ) · 규칙 `qv-2` · 후보 382 ㉠ | 생산(파동 1)에 쓸 규칙·후보 꼴과 같은 판으로 재야 전환 판단이 생산에 맞음 · 로컬 반복 짝(ⓐ 대 ⓑ)이 이미 있어 자기 흔들림 기준선이 공짜로 생김 |
| 「qverify 단계에 run 둘씩」 | **단계 둘**(`qverify_cpt_qty_vx0a`·`_vx0b`) | `each_model` 은 run id = 판정자 이름이라 run 으로 못 나눔(§35.35 샤드와 같은 까닭) |
| `vx0b` = 같은 끝점 두 번(같은 요청) | `vx0b` = 씨앗만 다름(ⓑ 와 같은 잎 `qa.gen.qty.verify_rerun` — 씨앗 21·22) | 로컬 ⓐ 대 ⓑ 와 같은 짝 꼴이라 두 끝점의 자기 흔들림을 같은 조건으로 견줌 · 비교는 `qv-compare --ignore-seed` |
| `vx0c`(동시 64) | 배선하지 않음 | VX-0 통과 뒤(사람 결정 D2-1250 조건) — 아래 ④ |

**2. 배선(레시피 · 설정)**

- 설정 `qa.gen.vx0.enabled`(배선 스위치 · 열쇠 밖 · 배포 값 false) — 조율자가 Vertex 표(이 기계 pmodel.toml `gpt-oss-120b-vertex` · `stands_for gpt-oss-120b` · `commands [qverify]`)와 이미지 잠금의 google-auth(구현 §47.3 ④)가 갖춰진 뒤 켬.
- `qverify_cpt_qty_vx0a` = `qverify_cpt_qty` 와 consumes·params_from_config 글자 그대로 같음(씨앗 11·12) → 요청 sha 같음(교차 비교가 고정 대조) · 산출 `qgen-cpt-qty-vx0a(.gpt-oss-120b)`.
- `qverify_cpt_qty_vx0b` = `qverify_cpt_qty_rerun` 과 글자 그대로 같음(씨앗 21·22) · 산출 `qgen-cpt-qty-vx0b(…)`.
- 두 단계 이름은 `compute.network_stages`(판정 단계 상시 승인 범위) · research 흐름에 등록. 단계 이름이 run_key 에 들어 끝난 기준선 run 을 재사용하지 않고, 기준선은 그대로(다시 돌리지 않음).
- **차례로**(vx0a → 승인 → vx0b): ① 같은 Vertex 할당량 — 동시에 돌리면 동시 상한 32 가 겹쳐 재요청 수(`transport`)가 고정 조건을 벗어남 ② 부분 산출 폴더 `_partial/<도구 열쇠>/qverify` 는 단계·산출 이름이 아니라 도구 열쇠(입력 + 파라미터 + 소스)로 갈림 — 같은 잎의 run(vx0a 다시 돌리기 · 나중의 vx0c)은 같은 폴더를 씀. 재개 표지는 끝점 표지가 다를 때만 폴더를 비우므로(구현 §47.1) 같은 열쇠의 run 을 겹쳐 띄우지 않음.
- 비교(조율자 · 개발 명령 · 읽기 전용): 교차 = `qv-compare <qgen-cpt-qty.gpt-oss-120b> <qgen-cpt-qty-vx0a.gpt-oss-120b> --json` → 파일 `work/vx0/qv-compare-qty-vs-vx0a.json` · 기준(D2-1257) = 채택→탈락 + 탈락→채택 ≤ 5%(분모 = 판정 모집단). 자기 흔들림(원인 재료 · 기준 밖) = vx0a 대 vx0b · 로컬 ⓐ 대 ⓑ — 둘 다 `--ignore-seed`. 덤 교차 = ⓑ 대 vx0b(같은 씨앗 — 고정 대조 그대로). 기록할 값은 §35.34 ⑨ 그대로.

**3. 재판독 시트 · 반입(기존 판 2 시트 꼴)**

- 설정 덩이 `qa.gen.inspect.vx0`{seed 20261209 · sheet_ready · focus_ids{path, sha256} · import_ready · judgements}. **집중 목록 파일 꼴(구현 §47.3 ③ 정렬)** = `qv-compare --json` 출력 JSON, 칸 `focus_ids`(뒤바뀐 후보 id 정렬 목록 — 비면 시트 거부). 경로는 저장소 뿌리 기준 상대(`work/` 아래) · sha 는 조율자가 파일을 만든 뒤 채움(실행 열쇠에 듦) · 시트 사후 검사가 같은 자리에서 다시 읽으므로 파일을 지우지 않음.
- `inspect_sheet_vx0`(스위치 `sheet_ready`): 대상 = Vertex 판정 `vx0a`(집중 목록 id 가 모두 대상 판정 모집단 안이어야 — `params.focus_ids`) · 축 `qg-insp-2` · 층 ⓐ = vx0a 채택(로컬 탈락) · ⓑ = vx0a 탈락(로컬 채택)으로 두 방향이 갈림 · 생성 탈락·쌍·청크 층 0. 뽑기 몫 칸은 집중 목록이면 쓰이지 않지만 파라미터 필수 칸이라 같은 표본의 `qa.gen.inspect.cpt_qty` 잎을 그대로 읽음(값 한 곳). 짝 대조 칸(`compare_report`)은 집중 목록과 함께 받지 않음.
- `inspect_import_vx0`(스위치 `import_ready`): 축 `qg-insp-2` · 판정자 지시서 판(`judge_instructions`)은 두지 않음(판 2 반입이 그 칸을 거부 — D2-1290 ⑧).
- 재판독 대상은 **교차 뒤바뀜만**(D2-1257) — 자기 뒤바뀜(vx0a 대 vx0b)은 원인 재료로 보고만.

**4. 파동 1 생산 판정 끝점 방침(배선은 VX-0 통과 뒤 — 이 회차는 문안만)**

1. **끝점은 레시피에 없다** — 파동 1 판정 단계 `qverify_mass_w1_s<k>` 는 `qverify_cpt_qty` 와 같은 꼴(판정자 이름 `gpt-oss-120b` · 산출 이름 꼬리 그대로)이고, 판정을 Vertex 로 보내는 것은 이 기계 pmodel.toml 의 길 고르기 표 하나다(§35.34 ② (가)). 그래서 전환에 레시피·설정·등록부 변경이 없고 끝난 단계는 낡지 않음.
2. **VX-0 통과(교차 ≤ 5%)** → Vertex 표를 그대로 두고 샤드 판정 단계를 배선(`compute.network_stages` 에 이름 · 흐름 등록). 조율자는 샤드 산출을 승인하기 전 머리 `verifier.served.auth = gcp_service_account`·`served_model` 로 끝점을 확인한다.
3. **VX-0 탈락** → 전환하지 않고 원인(교차·자기 뒤바뀜 · 재판독 결과)을 사람에게 보고 · 사람 결정 전에는 샤드 판정 단계를 배선하지 않음. 로컬로 정해지면 조율자가 Vertex 표를 주석으로 돌림(기계 값).
4. **한 파동 안에서 끝점을 바꾸지 않음** — 같은 파동의 샤드 판정이 두 끝점에 갈리면 묶어 보기(`qg-tally`)·판정 반입 누적이 판정자 둘을 섞음. 도중에 바꿔야 하면 남은 샤드를 새 파동 이름으로 나누고 장부에 적음.
5. **동시 상한 32 대 64**(D2-1250 조건): VX-0 통과 뒤 `qverify_cpt_qty_vx0c`(vx0a 와 같은 잎 · pmodel.toml `max_concurrency` 만 64)를 배선해 비교 — vx0a 와 도구 열쇠가 같아 부분 산출 폴더를 공유하므로 vx0a 가 끝난 뒤에만 돌림.
6. qanswer 주장 판정은 표의 `commands = [qverify]` 라 Vertex 로 가지 않음 — 첫 SFT 파일럿 때 §35.34 ⑨ 「qanswer 주장 판정」 확인과 함께 정함.

**5. 열쇠 · 폐포**

- 끝난 단계: 읽는 잎 값 불변(새 덩이 둘 · 새 단계 넷만 더함) · `pmodel status` 전후 낡음 수 대조 ㉠(회차 보고).
- 폐포 ① 새 frozen 게이트 없음(gates.toml 불변) ② 새 단계의 소비 역할은 모두 기존 역할(qverify·inspect-sheet·inspect-import 의 기존 consumes 꼴) ③ 단계 사슬 `qgen-cpt-qty-cands` → vx0a/vx0b → (조율자 `qv-compare` 파일) → 시트 → 반입이 타입으로 이어짐(시트 target = `qverify` 산출 · 반입 sheet = 시트 산출). 소비자 없는 산출(vx0b · 반입)은 진단 전용(판정 기준·원인 재료).

### 35.39 배선 회차 QG-w1 — 파동 1 생산 단계 실행 가능 선언 · 생산 서빙 2판 · 샤드 크기 · 샤드 판정 자리(꺼 둠)(2026-12-05 contract-designer · 장부 D2-1308(벤치2 승자 q5 · 배선 착수) · 사람 결정 D2-1271 ②(파동 1 범위 · 생성 판정 뒤 대량 생성) · D2-1289(재현 보증 바꿈) · 근거 §35.35 ⑤⑥ · §35.37 ⑥ · §35.38 ④ · D2-1306 ① · generation-common §G2.5)

> **적용 · 호환**: 새 단계 열여섯과 새 설정 덩이 둘(`qa.gen.serve2` · `qa.gen.mass.w1`)만 더한다. 끝난 1:1 소표본 · 벤치가 읽는 잎은 값이 그대로다 — 벤치 팔 `qa.gen.bench2.q5` 줄에 닻(`&qg_serve_q5`) 하나만 더함. 값의 정본은 `recipes/police/config/qgen.yaml` — 이 절은 잎 이름을 가리킨다.
> **수치 출처**: ㉠ = 이 회차가 잼 — 벤치 산출 `qgen-bench2-q5-cands` measure `respgen.qgen.cost`(31B GPU 3,372.2 초 · 36 청크 → 93.7) · 설정 풀이(spine `load_bundle` + `cfg_get`) · 도구 파라미터 모델 검증 · `pmodel status` 전후. ㉡ = 장부 원문(D2-1269 22,139 청크 · D2-1308 벤치2 표).

**1. 생산 서빙 2판 `qa.gen.serve2`(D2-1308)**

- 값 = 벤치 팔 `qa.gen.bench2.q5` 통째(병합 키 — 연속 채움 · 텐서 병렬 2 · 동시 256 · 배치 불변 끔 · 접두 캐시 켬 · 메모리 0.95) + 엔진 수 4(기계 값 — 장 8 ÷ 2) + q5 도 주지 않은 손잡이 셋 null(`engine_max_batched_tokens` · `group_rule` · `group_requests` — 본문에서 빠짐). ㉠ 풀린 값이 q5 와 엔진 수 하나만 다름.
- `qa.gen.serve`(S2)는 끝난 `qgen_cpt_qty` 가 읽으므로 그대로. §35.37 ① 「서빙을 바꾸면 새 덩이 + 새 소표본」의 소표본 몫 = 벤치 run `qgen_bench_serve2` q5(같은 36 청크 · 같은 `qa.gen.qty` 잎 · 엔진 하나) — 판정은 사전 등록 규칙(31B GPU 초/청크 최소 · 통과 후보 q2 대비 ±15% 안 — ㉡ q5 350 대 q2 364 = −3.8%).
- 덩이 규칙 even 이라 덩이 구성이 엔진 수에 매임 → 파동 동안 장 수 8 고정(§35.35 ⑥ 4 ⓐ). 선점(㉡ q5 34)은 첫 샤드 기동 점검의 `respgen.qgen.timing.preemptions` 로 보고.

**2. 목록 · 샤드(chunk `select` — §G2.5)**

- `chunk_qgen_mass_w1`(꼴 ⓐ · run `w1`): 입력 = `chunk_qgen_qty` 와 같은 원천 판 @v3 가운데 파동 1 층 다섯(법령 · 행정규칙 · 매뉴얼 · 교재 · 수사 교재) · 층 표 `synth.generation.pilot.strata` · 판정기 `cpt.relevance_pilot.relevance` · 등급 `qa.gen.mass.w1.classes` · 부칙 제외 `qa.gen.rev2.exclude_doc_kinds` · `per_stratum` 없음(자격 전부) · `exclude_sets` 없음(개발 · 확인 · 소표본 청크도 넣음 — §35.35 ⑤) · **`doc_head` 없음**(재료를 쓰는 곳은 KCI 출처 표지뿐 ㉠ `qgsource` — 파동 1 에 KCI 없음).
- `chunk_qgen_mass_w1_shards`(꼴 ⓑ · run `s000`~`s011`): 목록을 **판 고정 `@v1`** 로 받음(목록 단계가 설정 변경으로 낡게 보여도 샤드 열쇠 불변). 표본 실행도 판 번호를 먹으므로 **목록은 `--limit` 로 돌리지 않음** — 첫 전체 산출이 v1 이 아니면 열두 run 과 집계 run 의 참조를 한꺼번에 그 판으로 고침.
- **샤드 크기**(§35.35 ⑥ 2 식): ⌊8 × 86,400 ÷ 93.7 ÷ 250⌋ × 250 = 7,250 → 상한 **2,000**(샤드 하나 ≈ 2,000 × 93.7 ÷ 8 ≈ 6.5 시간 — 샤드 사이가 커밋 창). K = ⌈22,139 ÷ 2,000⌉ = **12**(마지막 샤드 약 139 청크). K 가 12 인 목록 크기는 22,001~24,000 뿐 → 목록 승인 때 measure `chunk.select.total` 로 대조. 범위 밖이면 도구가 막음(22,000 이하 = s011 이 `shard_out_of_range` · 24,000 초과 = 집계 `tally.partition` 거부) — 그때는 배선 회차가 표 · run 을 고침.
- 샤드 씨앗 `qa.gen.mass.w1.shard_seed` 20261210(앞 씨앗 20261204~20261209 와 다름 — 샤드 run 전 장부).

**3. 생산 생성 `qgen_mass_w1`(run `s000`~`s011`)**

- `params_from_config` = `qgen_cpt_qty` 와 키 순서까지 같고, 서빙 손잡이 열 개만 `qa.gen.serve2.*` ㉠ · 소비 = 그 샤드 조각(`@approved`) + 생성기 · 등록부 · 근거(소표본과 같음). 도구 모델 검증 · 시작 전 검사 `params_findings` · `serve_findings` 0 건 ㉠.
- 실행: `pmodel run qgen_mass_w1 --run s000 --limit <N>`(기동 점검 — 승인 안 함) → `--run s000` 전체 → 승인 → s001 … 차례로(8 장 전부 · 끝난 run 은 spine 재사용 · 덩이 이어 받기).

**4. 샤드 판정 자리 `qverify_mass_w1_s000`~`s011`(꺼 둠)**

- 샤드마다 단계 하나(each_model 은 run id = 판정자 이름 — §35.35 ⑥ 3) · `qverify_cpt_qty` 와 `params_from_config` 글자 그대로(판 2 자리) · 소비는 `cands` · `chunks` 만 그 샤드 ㉠ · `compute.network_stages` · research 흐름 등록 · 끝점 칸 없음(pmodel.toml 길 고르기 — §35.38 ④).
- 스위치 `qa.gen.mass.w1.judge_ready`(배포 값 false · 열쇠 밖). **켜기 전에** 판정 개선 회차가 샤드 판정 규칙 판을 이 단계 params 에 정함(판 3 이면 `filter_table` · `plant_rule` · `plant_per_kind` 를 더하고 D2-1306 ① 판 3 VX-0 짝을 먼저) — 한 번도 돈 적 없는 단계라 params 를 고쳐도 낡는 것이 없음.
- 겹쳐 돌기: 판정 샤드 k 는 생성 샤드 k 의 승인 산출만 받으므로 생성 샤드 k+1(31B · 이 서버 GPU)과 동시에 돌 수 있다. 판정 단계끼리는 같은 Vertex 할당량이라 차례로(§35.38 ② 와 같은 까닭). 샤드마다 입력이 달라 도구 열쇠 · 부분 산출 폴더가 겹치지 않음.

**5. 파동 묶어 보기 `qg_tally_mass_w1`(run `all` · 꺼 둠 — 판정과 같은 스위치)**

- 소비 `verified` = 열두 샤드 판정 산출(`qgen-mass-w1-s<k>.gpt-oss-120b@approved`) · 제어 `list` = 샤드가 받은 목록 판 `@v1` · `scope` = `qa.gen.mass.w1.tally_scope`(all — 샤드 표지가 있어 `tally.partition` 이 샤드 0..11 하나씩 · 청크 합 = 목록을 확인) · 양 띠 · 원천은 소표본과 같은 잎(`qa.gen.qty.criteria` — 보고만). 진행 중 묶음(`upto_<k>`)이 필요하면 run 을 더함(앞 run 그대로).

**6. 첫 명령 순서(조율자)**

1. `pmodel run chunk_qgen_mass_w1`(CPU · `--limit` 없이) → data-engineer 검사 → 사람 승인(첫 목록 — 등급별 청크 수를 §35.35 ⑤ 표와 · `chunk.select.total` 을 22,001~24,000 과 대조) · 장부에 샤드 씨앗.
2. `pmodel run chunk_qgen_mass_w1_shards`(CPU · run 열둘) → 샤드 승인.
3. `pmodel run qgen_mass_w1 --run s000 --limit <N>`(기동 점검 · 승인 안 함) → `pmodel run qgen_mass_w1 --run s000` → 승인 → s001 … s011.
4. (판정 개선 회차 · VX-0 뒤) 판정 단계 params 확정 → `judge_ready` 켬 → `qverify_mass_w1_s000` … → `qg_tally_mass_w1`.
- 대량 생성 시작 조건(D2-1271 ② — 생성 판정 ⓖ 통과)의 확인은 조율자 몫.

**7. 설계 범위 안의 결정(장부 기록 요청)**

① 새 흐름 `qgen_mass`(§35.37 ⑥) 대신 지금 흐름 research 에 등록 — 흐름 이름은 config 닫힌 값 7 개(`project.flow`)라 새 흐름은 그 목록 변경이 필요함. ② 목록에 `doc_head` 를 주지 않음(KCI 만 쓰는 재료). ③ 샤드 크기 2,000 · K 12 · 씨앗 20261210. ④ 샤드가 목록을 `@v1` 로 고정(아직 없는 판 — 목록 `--limit` 금지). ⑤ 판정 자리는 판 2 꼴로 두고 스위치로 끔(규칙 판은 판정 개선 회차). ⑥ 집계는 `all` run 하나만.

**8. 열쇠 · 폐포**

- 끝난 단계: 읽는 잎 값 불변 · `pmodel status` 전후 낡음 45 그대로 · 기존 단계 상태 불변(달라진 것은 앞 단계의 「다음 명령」 목록에 새 단계가 붙은 것뿐 ㉠).
- 폐포 ① 새 frozen 게이트 없음(gates.toml 불변) ② 새 단계의 소비 역할은 모두 기존 역할(chunk `select` 의 `chunks` · qgen · qverify · qg-tally 의 기존 consumes) · types `requires` 불변 ③ 단계 사슬 `source_chunks`(@v3) → `source_chunks`(목록) → `source_chunks`(샤드) → `qgen_candidates` → `qgen_verified_jsonl` → `qgen_tally` 가 타입으로 이어짐 · 판정 산출의 소비자 = 집계와 혼합 판 17(그 회차).

## 36. 구현 기록 R-qg3 — 명령 `qanswer`(2026-12-04 — tool-builder · 계약 §35(14판 D2-1045 · 17판 뒤 구현) · 계약 본문 §35 는 바꾸지 않음 — 어긋남은 아래 36.3 으로 보고)

### 36.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| §35.5 입출력 · §35.19 시작 전 검사 | `qarun.load`·`precheck`(`inputs.items_mode_sft`·`items_not_reference`·`leak_passthrough`·`chunks_same`·`registry_same`·`evidence_found`·`generator_entry`·`model.*`·`student.declared`·`env.*`·`endpoint.*`·`verify.probe` — 형식 사전 점검은 `qvcalls.probe` 재사용) |
| §35.12 ① 1차(srj-1) · ② 2차(srjr-1 — srw-prompt-2 답 줄 꼴, [근거] = 정답 근거 원문 문장) | `qarun.Builder.gen_items`·`prompt2_of`·`make_work` — 31B 생성은 selfrun 의 덩이 길(`run_chunks`·`make_engine`·`TeacherPair`·`make_student`) 그대로, `selfrun._make_generator` 에 생각 켬 갈래(`L.think_on`)·`max_new_of` 에 출력 상한 덮기(`L.engine_max_new`)만 더함(다른 명령 바이트 불변 — 골든 시험) |
| §34.3 srt-1(앞 판정 · 옮겨 담기 · 이어 판정 · SRT_SPECIAL_V1 · SRT_RESPONSE_MAX_V1 · SRW_HIDDEN_CITE_V3) | `qathink.py`(selfrules 의 `accept_rejection`·`accept` 를 그대로 부름 — R-srt 가 selfrw 에 넣을 때 이 모듈을 불러 쓰면 됨) |
| §35.12 ④ qa-claim-1(QA_SENT_SPLIT_V1 · 판정 넷 · 인용 대조 · 결측 §35.11 ⑤) | `qaprompt.py`(요청 글·스키마·문장 나누기 — qverify 묶음과 섞지 않음: `qvcalls.request_core`·`parse_payload`·`Sender` 에 `pack` 인자만 더함) · `qarun.Builder.stage_claims`·`decide_claims` |
| §35.14 기록 꼴 · 요구 `qga.answer_line_last`·`qga.leak_passthrough` | `qarun.record_of`·`postcheck_dir`(사후 검사 = 타입 checks ∪ requires + `qa.claims_recheck`(장부 재생 — 31B 생성 줄·gpt-oss 줄·요청 sha 로 기록·머리 바이트 대조) + `qa.missing_share`(초과 = `verify_missing_excess`)) |
| §35.15 measures `respgen.qanswer.*` · cost own/cumulative | `qarun.measures`·`cost_measure`(cumulative = qgen own + qverify own + 자기 own — qgen own 은 qverify 머리 `cands` 로 찾은 qgen.json, 없으면 qverify measure 의 `parent_qgen_own`) |
| §35.16 감사 층(SFT 투입 승인 모집단 = qanswer 산출) · ⑦ 경로별 | `qarun.report_doc` — `qvaudit.draw` 재사용 + 층 A 의 `by_route` 나눔 · 보고 사후 검사 `qarun.report_postcheck` |

### 36.2 설계 범위 안의 결정(장부 기록 요청)

① 31B 생성 줄(산출 `calls` — id `gen:<문항>:p1|p2`)에 학생 토큰 셈(`a_tokens`·`resp_tokens`·`thought_tokens`·`rsn_tokens`·`train_tokens`)을 실음 — 사후 검사가 엔진 없이 같은 판정(qgen 장부 규칙과 같음). ② 1차가 떨어진 기록은 사유와 무관하게 2차로(§32 와 같음) · 둘 다 실패 = 사유 `answer_failed` + 꼬리표 `qa:p1:<사유>`·`qa:p2:<사유>` · 답 줄 꼴이 아닌 검증 기록은 생성하지 않고 `answer_failed`(`qa:not_answer_line`). ③ 주장 대조 `supported` 인용은 공백 접은 4글자 이상이 근거 원문에 그대로 있어야 함(qverify 유일성 인용과 같은 값) · 번호 빠짐·겹침·라벨 밖 = 결측 `form`. ④ 처분 줄 `status` = 채택은 검증 처분 그대로(`pass`·`pass_split` — 감사 층 B 가 `blind_split` 꼬리표를 쓰게) · 경로 꼬리표 `route:<경로>`. ⑤ `lang` 은 srt-1 ⑤ 「새 응답 전체」를 답 줄 뺀 새 응답의 한글 몫으로, 기준 = 사용자 턴이 한글일 때(검증 문답의 원 응답은 답 줄 하나라 지금 규칙의 비교 몫이 없음). ⑥ `task.family = qgen` · `task.form` = qgen 꼴 id · `share_tags` = 꼴 몫 묶음(`mcq4`·`ox`·`short`) · `exposure_key = <source_doc_id>#<unit_key>` — mix 판 16 swap-plan 과 맞출 자리. ⑦ 머리 `engine` 칸은 파라미터·설치 판에서만 지음(엔진을 띄웠는지·몇 개인지와 무관 — 재개해도 같은 바이트) · 실제 엔진 정보는 measure `respgen.engine`.

### 36.3 계약 어긋남(보고 — 계약을 고치지 않음)

① §35.5 입력 표에 qanswer 의 `registry` 가 없으나 상속 요구 `split.no_registered_units` 가 「생산자 manifest parents 에 id_registry」를 요구 → 역할 `registry` 를 qanswer 에 넓혀 부모로 둠(qverify 머리의 registry 와 같아야 — `inputs.registry_same`). ② §35.14 `qgen_sft_jsonl` 문안에 `files` 가 없음 → R-qg2 와 같은 꼴로 `qanswer.json`·`calls` 를 더함(타입 사전 주석). ③ record 문자열에 `meta.gen` 이 없으나 §35.13 ①′ 의 사실 열쇠가 `meta.gen.answer.sentence` 를 읽음 → 부모의 `meta.gen` 을 그대로 옮김(record 문자열 밖). ④ §35.19 qanswer 시작 전 검사 목록에 `model.output_use_allowed` 가 없으나 31B 새 출력이 학습 자료가 되므로 qgen 과 같은 `model.*` 셋을 둠 → 파라미터 `generator_name`·`generator_entry`·`prohibited_models` 필수. 레시피 주석 초안(qanswer_sft_pilot)에는 이 셋과 `registry` 입력이 없음 — 풀 때 더해야 함. ⑤ 사후 검사 이름 `qa.missing_share` 는 계약 목록에 없음(qverify `qv.missing_share` 의 qanswer 짝 — 같은 오류 `verify_missing_excess`). ⑥ srt-1(§34)의 selfrw 구현 R-srt 는 아직 없음 — qanswer 가 먼저 `qathink` 로 구현.

## 37. 구현 기록 R-srt — selfrw 교사 생각 켬 `srt-1`(2026-12-04 — tool-builder · 계약 §34 · 계약 26판 소수정(D2-1078) 함께 · 계약 본문 §34·§35 는 바꾸지 않음 — 어긋남은 37.3 으로 보고)

### 37.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| §34.2 파라미터 `teacher_thinking`·`think_max_new` | `params.SelfrwParams`(두 칸 + 판정 `think` · 엔진 상한 `gen_max_new`) · 합집합 모델 `teacher_thinking`(think_max_new 는 qgen 칸 공유) · `selfrun.body_for` null 빼기 · `toolspec --write` |
| §34.2 받는 조건 · 문맥 ①′ | `selfchecks.think_findings`(channel 거부 · 학생 없음 · 끝점·엔진 · k > 1 — `params.teacher_mode`) · `validate`(짝 없는 think_max_new — `params.schema`) · `srw_values`(think_max_new 비면 `param_value_missing`) · `ctx_findings`(값 < think_max_new + 1) · `teacher_local_findings`(교사 체크포인트 선언 template_kwarg · off_value) |
| §34.3 ①② 생각 켬 렌더 · max_tokens | `SelfLoaded.think_on`·`engine_max_new`(R-qg3 의 `_make_generator`·`max_new_of` 갈래를 그대로 탐) · 프롬프트 상한 = 문맥 − `gen_max_new`(`srw_work`·`_srjr_generate`) |
| §34.3 ③ 닫힘 여부 | `engines/vllm._Worker.split_channel_full`(마지막 칸이 닫히지 않으면 줄에 `think_unclosed: true` — 참일 때만 칸) · `engines.Gen.think_unclosed` · `selfrun._gen_row` · 가짜 손잡이 `think_unclosed` |
| §34.3 ③~⑤ 판정 · 옮겨 담기 | `qathink.compose`·`judge`(R-qg3 모듈 재사용 — 넓힌 것: 자유 글 가지 `kind="free"`·`facts_keep_min` · 숨은 근거 V3 의 `passage` · lang 기준 글 `lang_ref` · 판정 세부 칸 `verdict`·`cite_checked`·`cite_groups` · 표지 `unclosed`·`visible_marker`; 기본값은 qanswer 동작 그대로) · `selfrun.think_judge`·`think_verdict`·`think_score` |
| §34.3 ⑥ 처분·경로 | 지금 `srjr_finish`·rejection 고리 그대로(판정 함수 `srw_verdict`·`srjr_verdict` 가 이 갈래면 `think_verdict`) |
| §34.3 ⑦ meta | `srw_record(think=…)` → `meta.selfrw.think{form, rule_ref, thought_tokens, response_tokens, thought_empty}` · `gen.max_new_think` |
| §34.5 measure · report · 사후 검사 | `selfrun.ThinkTally` → `respgen.selfrw.think` · `respgen.selfrw.rationale`(rejection 에서도) · report `teacher_thinking`·`think`·`leak_list_passthrough` · `selfchecks`: 기록(`meta.selfrw.think` 꼴 · 응답 ≤ 1,536 · `gen.max_new_think` · `SRT_SPECIAL_V1` 글자 → `messages.no_think`) · 보고(칸 꼴 · think = measure · `think.targets = Σ by_pass.targets` · 차별 채택 = outcomes 경로 셈) · `_srw_measures`(이 갈래만 think·rationale 요구) |
| §34.8 상수 사전 | `logs/contract_constants.json` 에 `srt`(= `qathink.SRT_CONST_VERSIONS`)를 더함(지금 모드 사전 옆 — 상수는 소스 지문으로 열쇠에 듦, 판 3~5 의 다른 사전과 같은 자리) |
| 26판 `cite_mismatch` | `qarun.CLAIM_CAUSES`·`QA_ATTEMPT_CAUSES`(12) · 처분 원인 앞섬 contradicted → 모델 not_in_source → 인용 불일치 · types.toml `qa_attempt_cause` · measure `claims.dropped` 칸 셋 |

### 37.2 설계 범위 안의 결정(장부 기록 요청)

① **lang 기준 글** — 지금 규칙(원 응답 풀이의 한글 몫이 문턱 이상일 때만 셈)을 그대로 쓰되, 원 응답이 답 줄뿐이라 기준 글에 글자가 없으면 사용자 턴의 한글 몫으로(qanswer §36.2 ⑤ 와 같은 기준). 글자대로면 답 줄뿐인 기록(pick5 다수)에서 영어 생각이 lang 을 지나 학습 글이 됨 — 계약 34.3 ⑤ 「생각 글이 영어면 여기서 걸려」의 뜻을 지키려고. ② **숨은 근거 V3 의 꼴 P** — 지금 규칙(답 줄 기록은 근거 종류 ≠ turn, 자유 글은 언제나) 그대로 · 대상 = 답 줄 뺀 새 응답(생각 글 포함). ③ `respgen.think_leak`(공통 셈)은 이 갈래에서 **보이는 글 A 에 남은 `<think>` 표지만** 셈(생각 칸은 이 갈래의 정상 꼴). ④ measure 칸 뜻: `by_pass.targets` = 그 차에 보낸 생성(프롬프트 초과 밖 — Σ = `targets`) · `by_route.targets` = 그 경로의 차에 든 기록(프롬프트 초과 포함 — `fill.pass1.targets` 와 같은 분모) · `thought_hangul_share` = 닫힌 칸 하나인 생성 전부(채택 무관). ⑤ 파라미터 두 칸은 「맨 끝」이 아니라 `engine_max_model_len` 바로 앞(RG-ctx 시험이 그 칸을 맨 끝으로 지킴 — null 은 본문에서 빠져 바이트 같음). ⑥ 지문 목록 전달 기록 `leak_list_passthrough` 는 이 갈래의 보고에만 둠(37.3 ②).

### 37.3 계약 어긋남·미결(보고 — 계약을 고치지 않음)

① §34.8 ⓐ 가 요구한 rejection_rewrite 골든이 시험에 없었음 → 새 골든 `--selffill`(지역 교사 · pick5_full31b 꼴, 전체·표본) — R-srt 직전 HEAD 4dc1931 git archive 값과 R-srt 소스 값이 같음(`tests/test_srt.py`). ② §34.9 「**모든 selfrw 갈래**의 report·measure 에 `leak_list_passthrough`」 — 생각 끔 갈래 보고에 칸을 넣으면 §34.8 의 바이트 불변(골든 다섯 + 새 골든)과 충돌, measure 이름도 계약에 없음 → 이 회차는 생각 켬 갈래 보고에만 넣음. 선택지: (a) 생각 끔 갈래는 measure 에만(새 이름 하나 — content_id 밖) (b) 다음 판 올림 때 모든 갈래 보고에 (c) 생각 켬 갈래만으로 계약 문안을 좁힘. ③ R-srt 명세의 `selfrules.accept_think`·`visible_from_thought`·`SRW_HIDDEN_CITE_V3` 는 34.10 머리말대로 `qathink` 재사용으로 갈음(selfrules 에 새 이름 없음). ④ 26판 `cite_mismatch` 와 `claim_unsupported` 가 한 응답에 함께 나면 원인 하나만 꼬리표에 — 앞섬(모순 → 근거 없음 → 인용 불일치)은 계약이 정하지 않아 설계 범위로 둠.

### 37.4 v1 에서 가져온 것 · 버린 것

해당 모듈 없음 — v1 은 교사 생각 켬 생성도, 생각 글을 학습 응답으로 옮기는 단계도 없었다(§15 · §36 과 같음). 가져온 것은 v1 사고 목록의 「중간 산출을 메모리에만」 교훈뿐(생각 켬 생성 줄·학생 토큰 셈을 덩이 파일에 싣고 재개 — 지금 덩이 길 그대로).

## 38. 구현 기록 R-ndb — qverify `ndb-1` 공용 사본 꽂기 · selfrw 전달 기록 measure(2026-12-04 — tool-builder · 계약 §35.13 ③ · §34.12 ① · 계약 본문은 바꾸지 않음 — 어긋남은 38.3 으로 보고)

### 38.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| §35.13 ③ `ndb-1` 공용 사본(mix 와 같은 원본 — sha) | `pmodel_respgen/_ndb/` = mix `ndb.py`(sha256 `3f403698…c5a75` — 〔R-qg 보강 2 · §39〕 판 16 MX-qg 재동기화, 처음 옮긴 판 `1d0d5d2f…703e6`)·`shards.py`·`nearcopy/` 여섯의 **바이트 사본**(`__init__.py` 둘만 respgen 것) · 고정 지문 `_ndb.COPY_FILES` · 대조 `_ndb.copies_diff`(고정 지문 + mix 원본) → `toolspec --check` · 옮기기 `toolspec --sync-copies`(지문 표는 손으로) |
| 판정 자리 | `qvleak.SharedNdb`(사본 `NdbRule` 위임 — 이름 `ndb-1`) = `qvleak.NDB_RULE` · `rule_factory`: 시험 손잡이 `PMODEL_RESPGEN_FAKE_NDB=1` 이면 `fake-ndb-0`, 아니면 사본 |
| 짧은 글 문턱 `near_dup` 다섯 칸 | `load_leak_list` 가 읽어 `LeakList.near_dup` → 사본 `NdbRule`(`NearDup`)에 그대로 · 꼴 검사는 사본 `_near_dup_problem`(시작 전 `inputs.leak_rule`) |
| 목록 규칙 판 | 실제 사본일 때 목록 `rules` 가 사본 판(norm-1 · 5-그램 · 밴드 16 · 행 4 · tmpl-1)과 다르면 `inputs.leak_rule`(사본 `_rules_problem` — 밴드가 조용히 0 이 되는 것을 막음) |
| 대조 글(§35.13 ③ — `ndb-text-1`) · plan-reviewer 161126Z ⓐ 통일 | `qvleak.compare_text(질문, 보기)` = 후보 구조 칸을 공용 사본 `record_texts`(ndb-text-1 ①)로 — 4지 = 질문 + 보기 · O/X = 진술(렌더 지시 줄 없음) · O/X 짝 = 질문 줄 + 진술 둘 · 단답 = 질문 · 둘 다 비면 None → `unscannable`. 거름 `Builder.filters` · 사후 검사 `qgv.leak_zero`·`qv.leak_zero` 재계산 · 용도 간 겹침 질문 열쇠(후보 `stem_key` · 학습 기록 `record_keys` = `record_texts`)가 모두 같은 꺼내기 · 옛 `QV_STEM_V1`·`stem_of_user` 지움(머리 rule_versions 의 `QV_STEM_V1` 칸 → `ndb-text-1`) |
| qgen measure `respgen.qgen.counts.by_stratum`(161126Z ⓑ) | `qgrun.measures` — `{<층>: {chunks_in, chunks_with_candidates, candidates}}`(후보 0 청크 포함 · 층 칸 없는 청크 = `_no_stratum`) · tool.toml 뜻풀이 · 시험 `tests/test_qgen_by_stratum.py`(qgen.json 머리·보고 바이트 불변 — measure 만) |
| 처분 · measure | 적중 → 사유 `blocklist` + 꼬리표 `ndb:exact`·`ndb:band` · 머리 `leak{rule: "ndb-1", hits{exact, band, by_part(첫 몫)}, unscannable}` = measure `respgen.qverify.leak`(바뀌지 않은 칸 꼴) |
| §34.12 ① measure `respgen.selfrw.leak_list_passthrough` | `selfrun.LEAK_PASSTHROUGH_MEASURE` · `leak_passthrough_of`(입력 혼합 measure `mix.near_block.list_content_id` — 없으면 null) · 모든 갈래가 지나는 `selfrun._srw_commit` 에서 기록 · tool.toml `[measures]` 한 줄(meaning.py 생성) · [compat] 증거 ⑨ |
| 요구 · 사후 검사 | `selfchecks._srw_measures(params, d)`: manifest 가 아직 없는 산출(지금 짓는 것)에만 이름 요구(`artifact.measures_present`) · 기록 사후 검사가 값 = 입력에서 다시 지은 값(`artifact.measures_present`) · 생각 켬 보고 칸 = measure(`report.shape`) · 이름 없는 끝난 산출은 [compat] |
| §35.23 선행 구현 순서 ④(D2-1092) — `leak_list` 소비 역할 | tool.toml `[[consumes]]` `leak_list`(eval_leak_fingerprints · qverify · required · 권리 없음 — mix §54 선언과 같은 꼴, 요구 꼴 `leak.parts_complete`·`leak.fields` 는 생산자 타입 checks — 소비 쪽 requires 칸 없음) · 값은 다른 역할 입력과 같은 `{ref, content_id, path}`(spine 이 consumes 를 해석해 넣음 — `load_leak_list` 는 그 manifest 경로의 산출을 읽음) · `start_trained` 는 타입 `sft_trained_ids` 가 타입 사전에 없어 파라미터 그대로 · qanswer 는 역할 없이 부모 qverify 머리를 전달 |
| 시험 | `tests/test_qverify_ndb.py`(사본 바이트·pbench 조각 대조 · 한 줄 음성 대조 · 완전 일치·밴드·짧은 글·미적중·대조 불가 — 기대값은 pbench `gen.near_human` 직접 · 실제 `ndb-1` 종단 qverify · 규칙 판 거부 · 되돌린 기록을 사후 검사가 잡음) · `tests/test_srw_leak_passthrough.py`(생각 끔 넷 골든 그대로 + 칸 · near_block 값 · 생각 켬 보고 사본 · 음성 대조 셋 · 기록 줄 지우면 골든 run 멈춤) |

### 38.2 설계 범위 안의 결정(장부 기록 요청)

① 사본 = mix 파일의 바이트 그대로(생성기 대신) — 「mix 와 같은 원본」을 sha 한 줄로 확인하려고. `shards.py` 는 `ndb.py` 의 import 를 그대로 풀려고 함께 옮김(실행에서 쓰지 않음). ② 새 산출 판별 = 「manifest 가 아직 없음」(종료 검사는 manifest 쓰기 전에 돎 — `_frame.common_postcheck` 의 재해시 기준과 같은 신호). ③ 시험 손잡이는 실제 사본보다 앞섬(시험 전용 — 머리 leak.rule 에 `fake-ndb-0` 이 남아 실데이터 산출이면 소비자가 알아봄).

### 38.3 계약 어긋남·미결(보고 — 계약을 고치지 않음)

① 〔해소 — 161126Z ⓐ〕 O/X 지시 줄: 렌더 사용자 턴 대신 구조 칸을 꺼내 29자 진술도 완전 일치로 잡힘(시험 `test_ox_statement_hit_and_mcq_options_judgement_same` — 옛 길은 음성 대조로 미적중 확인). mix `NDB_INSTRUCTIONS_V1` 에 `QV_OX_STEM_V1` 이 없는 것은 그대로(사용자 턴만 있는 기록을 mix 가 꺼낼 때의 일 — 계약 질문). ② 〔해소〕 용도 간 겹침 줄기도 같은 사본. ③ qverify 산출 기록 `meta.qa` 에 보기 칸이 없어 하류 `ndb-text-1` ① 은 4지 문항을 질문만으로 대조(qverify 는 줄기 + 보기) — 두 쪽 대조 글이 다름.
④ 조율자 지시의 「requires `leak.parts_complete`·`leak.fields`」는 선언할 자리가 없음(`[[consumes]]` 에 requires 칸 없음 · 두 이름은 생산자 타입 checks — types.toml 머리말: checks 와 requires 겹침 금지) — mix 와 같이 주석으로만 둠. ⑤ 〔해소 — R-qg 보강 2 §39〕 `start_trained`(sft_trained_ids)는 타입 부재로 소비 역할 전환을 못 함(S-full 회차 뒤) → 타입이 생겨(D2-1133) 소비 역할로 전환.
⑥ §35.13 ③ 문안 「SFT·RL 은 렌더한 사용자 턴」과 구현(구조 칸 꺼내기 — plan-reviewer 161126Z ⓐ 조건)이 다름 — 문안을 「구조 칸(질문·보기) — ndb-text-1 ①」로 고칠지 contract-designer 몫.

## 39. 구현 기록 R-qg 보강 2 — 덩이 균등 묶음 · `num_engines` 열쇠 · 실엔진 비교 보조 · 실행 기록 비용 줄 · `_ndb` 재동기화 · `start_trained` 소비 역할(2026-12-05 — tool-builder · 계약 보정 D2-1136 §35.20·§35.21 · §35.15·§35.17 ⑤ · §35.13 ③ · §35.23 ④ · 계약 본문은 바꾸지 않음 — 어긋남은 39.3 으로 보고)

### 39.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| §35.21 덩이 = 청크를 엔진 수만큼 균등 분할 | `selfrun.partition_keys(열쇠들, num_engines)` — 청크 id 를 코드포인트 순으로 세워 `num_engines` 묶음에 **연속 균등 분할**(앞 묶음부터 하나씩 더 — 크기 차 ≤ 1 · 청크가 엔진보다 적으면 청크마다 한 묶음) · `selfrun.grouped(줄, 열쇠, 표)` — 묶음 번호 순 · 묶음 안 = 청크 id 순(같은 청크 안 = 들어온 순서) · 한 묶음이 256(`SRW_CHUNK_V1`)을 넘으면 그 안에서 더 자름 · 그 단계에 요청이 없는 묶음은 덩이 없음. qgen = `qgrun.group_by_chunk(reqs, part)`(표는 `run_qgen` 에서 **입력 청크(B.chunks) 전체로 한 번** — 단계 사이 같은 청크 → 같은 묶음) · qanswer = 입력 문항 전체의 원 청크(`meta.gen.unit_id`)로 표 · 생성 대상만 덩이로. 씨앗(§35.10)·덩이 번호 순 병합·부분 산출 재개는 그대로 |
| §35.20 `num_engines` 를 qgen·qanswer 실행 열쇠 안으로 | `params.CACHE_IGNORE_QG = ("log_level",)` — qgen 본문·보고 본문·qanswer 본문(`resolved_config` → content_id · derivation_key · 부분 산출 열쇠)에 `num_engines` 가 듦 · `logs/run_context.json` 의 `params_ignored` 도 같은 상수. selfrw·selfgen 은 `CACHE_IGNORE_SELF` 그대로(골든 content_id 불변 — 시험 `test_srw_compat` 통과) · tool.toml `[tool].cache_ignore` 는 그대로(39.3 ①) |
| §35.21 「골든」 — 1 대 4 바이트는 가짜 엔진 한정 · 실엔진은 처분·좌표·후보 id | 시험 `tests/test_qg_engines.py`: 가짜 엔진 1 대 4 = **내용 파일**(`qgen.json`·`facts/`·`candidates/`·`calls/` · qanswer `qanswer.json`·`records/`·`calls/`) 바이트 같음 · content_id·derivation_key 다름 · `resolved_config` 차이 = `params.num_engines` 한 칸 · 죽였다 재개 = 같은 엔진 수 한 번 실행과 같은 content_id. 실엔진 비교 = 새 모듈 `qgcompare.py`(규칙 `qg-cmp-1` — 읽기 전용) · 개발 명령 `python -m pmodel_respgen qg-compare <A> <B> [--json]`(같으면 0 · 다르면 1 · 못 읽으면 2) — 후보 id 집합 · id 별 (status, reason) · id 별 (청크 id, 정답 시작·끝, 근거 문장 시작·끝) 이 같은지, 보고만 = 꼴·정답 종류·꼬리표·코드 검사 결과 다른 id 수 · 사실 수 · 머리 counts 다른 칸 · 호출 수 · 31B 토큰 · content_id(글은 읽지도 내지도 않음) |
| §35.13 ③ `ndb-1` 사본 = mix 와 같은 원본 | mix 판 16 MX-qg(D2-1105·D2-1122)가 `ndb.py` 를 바꿈(O/X 지시 줄 `QV_OX_STEM_V1` 을 지시 글 목록에 · qgen 기록 보기 복원 `qgen_options`) → `toolspec --sync-copies` 로 재동기화 · `_ndb.COPY_FILES["ndb.py"]` = `3f403698…c5a75`(옛 `1d0d5d2f…703e6` — 나머지 일곱 파일은 그대로) · 38.1 표의 sha 기록 고침 |
| §35.15 「누적 GPU 초」 ⓒ · §35.17 ⑤ 실행 기록 cost 줄 | 새 모듈 `runcost.py`(규칙 `rg-runcost-1`): qgen·qverify·qanswer 가 끝날 때(성공 · 사후 검사 실패 · 실행 중 실패 — 시작 전 검사 실패는 쓴 것이 없어 줄 없음) **표준 출력 마지막 줄**에 JSON 한 줄 `{"respgen.attempt_cost": {rule, command, state, exit_code, error_type, cached, outputs, attempt{gpu_seconds, engines, gen_calls, gen_tokens{in,out}, verify_calls, verify_tokens{in,out,reasoning}, probe_calls, groups{gen,verify: {dispatched, returned, recorded, resumed}}, complete}, resumed{gen_calls, verify_calls}, own}}` — spine 이 도구 표준 출력·오류를 `output/_runs/<단계>/<run>/attempt_N/stdout.log` 로 받으므로 그 파일 끝 줄이 그 시도의 비용 기록(도구는 attempt 폴더를 모름 · 실행 틀 `_frame.py` 는 공용 바이트 사본이라 손대지 않고 `cli.py` 가 세 명령을 감쌈). 갈고리: qgen `EnginePool`(뜬·닫힌 시각)·`run_phase`(덩이 보냄·돌아옴·적음·이어 받음) · 끝점 `qvcalls.run_phase`·`Sender.one`(형식 사전 점검) · qanswer `selfrun.run_chunks(tap=…)`·엔진별 초 목록. `complete` = 보낸 덩이가 모두 돌아와 부분 산출 장부에 적힘(아니면 그 줄의 값은 **하한** — §35.17 ⑤ 113703Z ②) · `resumed` = 앞 시도가 쓴 호출(이 시도 비용 아님) · `own` = 그 산출 measure `respgen.<명령>.cost.own`(성공·사후 검사 실패 때만). 읽는 쪽 `runcost.parse(stdout 글)` |
| §35.23 ④ `start_trained` 소비 역할 | tool.toml `[[consumes]]` `start_trained`(sft_trained_ids · qverify · required false · 권리 없음 — `start_mix` 다음) · 파라미터 doc(spine 이 consumes 를 해석해 넣음) · 시작 전 검사 `inputs.start_trained_pair`(records_content_id = start_mix · checkpoint null 거부) 그대로 · 레시피 inputs 로 넘길 수 있음 |
| 시험(구현자 최소) | `tests/test_qg_engines.py`(균등 분할 · 덩이 나눔 · 가짜 엔진 1 대 4 · 재개 · qanswer 1 대 4 · `qg-compare` 같음 + 음성 대조 셋: 처분 하나·좌표 하나·후보 하나 빼기) · `tests/test_runcost.py`(qgen 성공·사후 검사 실패·SIGKILL 뒤 재개 · qverify 끝점 중단·재개·캐시 · qanswer 성공 — 표준 오류를 합친 출력의 마지막 줄 · 음성 대조: 갈고리 한 줄 끄면 호출 수 0 ≠ 117 로 실패) · `tests/test_qverify_ndb.py`(사본 sha · `start_trained` 소비 역할 · O/X 렌더 턴도 이제 적중 + 목록 밖 지시 줄 음성 대조) |

### 39.2 설계 범위 안의 결정(장부 기록 요청)

① 묶음 표의 열쇠 = 입력 청크 전체(qgen `B.chunks` · qanswer 입력 문항의 원 청크) — 단계마다 다시 나누지 않음(계약 문안 「입력 청크를 … 균등 분할」 그대로 · 같은 청크가 단계 사이 같은 엔진 묶음). 단계에 요청이 없는 묶음은 덩이를 만들지 않음. ② 묶음 수 = 파라미터 `num_engines`(실제로 뜬 엔진 수 = min(그 값, 보이는 장 수)가 아님) — 덩이 구성이 열쇠 안의 값으로만 정해지게. ③ 비용 줄 자리 = 표준 출력 마지막 줄(도구가 attempt 폴더를 모르고 `status.json` 은 run 폴더 하나라 시도마다 덮임). SIGKILL·SIGTERM 으로 죽으면 줄이 남지 않음(39.3 ③). ④ 비교 보조는 개발 명령(`[tool].dev_commands` 에 `qg-compare`) — 산출을 만들지 않음.

### 39.3 계약 어긋남·미결(보고 — 계약을 고치지 않음)

① **spine run_key 에는 아직 `num_engines` 가 들지 않음**: spine 의 실행 열쇠(`recipe.key_params`)는 tool.toml `[tool].cache_ignore`(명령 구분 없는 하나)를 빼고 셈 — 거기서 `num_engines` 를 빼면 selfrw·selfgen 레시피 run(모두 `num_engines: compute.gpus` 를 넘김)의 run_key 가 바뀌어 끝난 selfrw 산출이 낡음이 됨. 그래서 그 줄은 그대로 두고 도구 쪽(본문·derivation_key·부분 산출 열쇠)만 넣음. 결과: `compute.gpus` 만 바꾸면 `pmodel status` 는 qgen·qanswer 단계를 낡음으로 보지 않고(도구를 다시 부르면 도구 열쇠가 달라 새로 만듦 — 엔진 도구는 spine 지름길 예외) — 선택지 (a) spine 에 명령별 cache_ignore(예: `[commands.<명령>] cache_ignore`) 자리를 두고 respgen 이 qgen·qanswer 를 `["log_level"]` 로 선언(spine-builder · contract-designer) (b) 지금처럼 두고 「엔진 수 바꿈 = 사람이 다시 실행」 운영 규칙으로 (c) qgen·qanswer 전용 파라미터 이름을 새로 둠(레시피·계약 변경). ② 계약 §35.21 「같아야 하는 것」 목록은 내용 파일만 말하고 `resolved_config.yaml` 을 말하지 않음 — `num_engines` 가 본문에 드니 가짜 엔진에서도 1 대 4 의 content_id 는 다름(내용 파일 바이트만 같음). 「1 대 4 바이트 같음」 = 내용 파일로 읽었음 — 문안에 「content_id 는 엔진 수만큼 다름」을 적을지 contract-designer 몫. ③ 비용 줄은 정상 종료·예외 종료에만 남음 — `pmodel run --cancel`(SIGTERM → SIGKILL)·OOM 강제 종료면 줄이 없음(그 시도는 장부에 「비용 기록 없음 → 단가 산정 보류」 규칙 그대로). 부분 산출 덩이 파일은 남으므로 호출 수 하한은 거기서 셀 수 있음. ④ 기동 점검 산출 둘(`914ce35e5135` 엔진 1 · `817a30413667` 엔진 5)은 승인되지 않았고 옛 본문(`num_engines` 없음)이라 새 소스의 도구 열쇠와 맞지 않음 — 다시 쓰지 않음(정본은 엔진 8 전체 실행). `qg-compare` 결과: 후보 id 10·10(공통 10) · 처분 다름 0 · 좌표 다름 0 · 채택 3·3 · 보고만: 남긴 사실 19 → 18 · 31B 출력 토큰 52,522 → 49,346 · 머리 counts 다른 칸 `facts_dropped`·`facts_kept`·`slots_skipped`.


## 40. 구현 기록 R-qg-insp — 표본 에이전트 판정 `inspect-sheet` · `inspect-import`(2026-12-05 — tool-builder · 계약 §35.26(D2-1169 · D2-1171 · D2-1172 · 리뷰 005219Z · 005443Z) · 계약 본문은 바꾸지 않음 — 어긋남은 40.3 으로 보고)

### 40.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| ⑤ 축 닫힌 목록 `QG_INSPECT_AXES_V1` · 라벨 넷 · 출력 꼴 | `insp.QG_INSPECT_AXES_V1`·`LABELS_V1`·`AXIS_TEXT_V1` · 판정자 출력 스키마 파일 `qg_inspect_schema_v1.json`(지시서에는 세션 갈래 축·session·read 를 좁힌 사본 `insp.session_schema`) |
| ② 층 셋 · 비율 · 뽑기 순 | `insp.build_sheet`: ⓐ 검증 통과(층 = `strata_by` source \| source_group) `n_kept_layer` · ⓑ 검증 탈락 사유별 · ⓒ 생성 단계 탈락 사유별 `n_dropped_layer`(크기 ≤ `min_per_stratum` 전수 · 최소 1) · 몫 곱은 `Fraction(str(몫))`(⌈0.2 × 15⌉ = 3) · 층 안 `sha256("insp:<seed>:<id>")` 순 · 층마다 `{layer, population, drawn, confusion, reason?}` 를 `sheet.json strata` 에 |
| D2-1171 ② · 005443Z ① · D2-1172 시트에 싣지 않는 것 | 검증 탈락 `blocklist`·`unscannable` · 생성 단계 `qg.form_parse`(질문 글 없음)·질문/근거 문장 빈 후보 · 탈락 문항(ⓑ·ⓒ — qverify 지문 거름을 지나지 않음)을 `ndb-1` 사본(`qvleak.rule_factory` — leak_list 입력)으로 대조한 적중·대조 불가 → `not_sampled` 에 수만. `dedup`·`used_in_sft` 는 뽑되 `confusion = false`(따로 보고) |
| ③ 반복 판독 · 세션 · 숨긴 번호 | 숨긴 번호 `i001…` = `sha256("insp-id:<seed>:<갈래>:<id>")` 순 · 반복 = 전체 표본에서 `sha256("insp-r:…")` 순 앞 ⌈0.3 × N⌉(최소 6) · 세션 = 갈래(verify → rationale)마다 첫 판독 세션들 뒤 반복 판독 세션들(≤ 6 · 크기 차 ≤ 1) — 반복은 언제나 다른 세션 |
| ④ 입력 꼴 · 005443Z ③ SFT 세션 가름 | `insp.shown_of`: CPT = mix `_qa_text`(span_sentence) 꼴 「물음·답·근거」 · SFT·RL 풀이 없는 세션 = 사용자 턴 + 답 줄 · SFT 풀이 세션(층 ⓡ — answers 입력) = 사용자 턴 + 31B 응답 · 정답(4지 = 글자. 보기 글) · 판정용 근거 원문(청크 + 붙인 근거 — qverify 와 같은 이음). 지시서 `insp.brief` |
| ⑥ 시작 전 검사 | `insp.admit`(insp.ids_match — 세션·판독이 시트에 있음 · 배정 밖 번호 = 남음 거부 · 같은 세션 둘 · 같은 번호 두 번 / insp.session_size / insp.axes_closed) · `insprun.import_load`(insp.files_found — 경로·sha) · `insp.parse_file`(insp.files_parse) · 시트 쪽 `insprun.sheet_link_findings`(inputs.target_link — 같은 qverify 실행의 보고·후보 · 기록 턴 = 후보에서 다시 지은 글 · SFT 응답의 부모 items = target · chunks_same · evidence_found · 지문 목록 셋) |
| ⑤ 결측 | `insp.judge_item`: undecided · 형식(라벨 밖·축 빠짐·축 두 번·quote/reason 꼴·reason 200자 초과) · 인용 불일치(pass·fail 인데 인용 없음·2자 미만·입력 세 칸에 공백 접은 대조로 없음) — 결측 있는 문항 = 미결. 인용 위치 `{field, start, end}`(글 아님) |
| ⑧ 지표 · 해석 규칙 | `insp.metrics`: 혼동행렬 = 첫 판독만 · 층 ⓐ + 층 ⓑ 품질 판정 탈락 · 가중 = 층 모집단 ÷ 추출 수 · 결함(inspector 불합격) = 양성 · 정밀도·재현율·κ·과잉 통과(검증자 채택 ∧ 불합격)·과잉 보류 — 가중·표본 둘 · 축별 대조 넷(`AXIS_PAIRS_V1`) · 자기 일치(반복 판독만) · 생성 거름(층 ⓒ 잘못 버린 비율 — §35.16 층 C 와 같은 가중) · 품질 판정이 아닌 탈락 따로 · qanswer 풀이 품질(경로별 rationale_grounded) · 축 쏠림 · 사전 등록 해석(자기 일치 < 0.80 → 보고만 · 과잉 통과 → 원인 분석) |
| ⑥ 산출 · 사후 검사 | 시트 `qgen_inspect_sheet` = `sheet.json`·`key.json`·`inputs/`·`sessions/<세션>.md` — `insp.sheet_shape`·`insp.blind`(지시서·보이는 칸에 원 id·자리·청크·사실 id·생성 모델·검증자 이름·처분·사유·꼬리표 없음)·`insp.sheet_rebuild`(입력에서 다시 지은 바이트 = 산출) · 반입 `qgen_inspection` = `inspection.json`·`items/`·`judgements/`(반입 파일 바이트 사본) — `insp.inspection_shape`·`insp.metrics_recheck`(사본 sha = 파라미터 · 다시 셈 = 산출) |
| ① 운영 소비 없음 | types.toml 두 타입 · `qgen_inspection` 은 어떤 `[[consumes]]` 에도 없음 · `qgen_inspect_sheet` 는 respgen inspect-import 만(시험 `test_no_operational_consumer_and_axes_constant`) |
| 시험 | `tests/test_qg_inspect.py`(13 — 구현자 최소 · 호환 골든 둘 포함) · `tests/qg_compat_golden.py`(세 명령 content_id 열) |

### 40.2 설계 범위 안의 결정(장부 기록 요청)

① **SFT 입력 가름**: 계약 ⑦ 「target = qverify 또는 qanswer」 대신 `target` = 언제나 qverify 산출(층 ⓐ·ⓑ 의 모집단 — 검증 당시 내용) + 새 선택 역할 `answers` = qanswer 산출(풀이 세션 층 ⓡ) — 한 역할에 두 타입을 둘 수 없고(spine 역할 중복 금지) 005443Z ③(검증자 대조 표본은 qverify 통과에서 · 풀이 세션 분리)을 그대로 지키려고. ② 층 ⓐ 의 층 나눔은 파라미터 `strata_by`(source | source_group) — 첫 적용은 source(⑨). 꼴 묶음은 꼴 id 표(`GROUP_OF_FORM_V1` — mcq4·ox(ox_*·tf_fix)·short)로 mix `gswap-group-1` 과 같은 이름에 대응(CPT 문항은 답 줄이 없어 답 줄 함수를 쓸 수 없음). ③ 사유층 전수 문턱 = `min_per_stratum`(5)과 같은 값 · 사유 최소 1 · 반복 최소 6 · 세션 6 · 인용 최소 2자 · reason 200자는 상수(`insp.constants()` — 시트 머리에 기록). ④ 탈락 문항의 지문 대조를 층 ⓑ 에도 적용(qverify 는 검증 통과분만 지문 거름을 돌림 — 유일성·맹검 탈락은 대조를 안 거침). 차단목록(blocklist) 대조는 입력에 없어 하지 않음. ⑤ 판정 파일은 파라미터 `judgements[{path(저장소 뿌리 기준 상대), sha256}]`(examgen `answer_sets` 와 같은 꼴 — 실행 열쇠에 sha 가 듦) · 파일이 코드 울타리 하나로 감싸였으면 벗김 · JSON 으로 못 읽는 파일·문항 칸(insp_id·session·read)이 없는 파일은 거부(그 세션을 다시 돌리거나 목록에서 빼면 미검토로 셈). ⑥ 반입 산출에 판정 파일 바이트 사본(`judgements/`)을 둠 — `work/` 파일이 지워져도 사후 검사가 다시 셀 수 있게(문항 줄에는 인용 글을 싣지 않고 위치만, 판정자의 이유 글은 실음). ⑦ 문항 줄의 합격 칸 이름은 `result`(spine 어휘 시험이 `verdict` 낱말을 막음). ⑧ 판정자 표지 `judge{model = gpt-6.2-astra, role = inspector, sandbox = read-only}` 는 파라미터 기본값(조율자가 다른 모델을 쓰면 값을 넘김). ⑨ 검증자 검사 표지(키 파일 `verifier.checks`): 채택 기록은 `meta.qgen.verify` 그대로(맹검 하나라도 일치 = pass · 유일성 quotes_ok ∧ distinct · scope_narrow 거짓 = pass · modality_same 참 = pass — CPT 의 보고만 축 값도 그대로) · 검증 탈락은 처분 사유만으로(그 사유의 검사 = fail · 앞 단계 = pass · 돌지 않은 검사 = null). ⑩ **[compat] 에 qgen·qverify·qanswer 를 더함**(tool.toml `[compat].commands` · 증거 ⑩): spine 은 도구 소스 지문(`[source] include = tools/respgen/src`)이 바뀌면 그 도구의 끝난 단계를 「코드 판 변경」으로 낡음 처리 — 새 두 명령을 같은 소스에 더하자 승인된 `qgen_cpt_pilot`·`qverify_cpt_pilot` 이 낡음이 됨(㉠ `pmodel status --json` — 고치기 전 낡음 2). 세 명령의 출력 규칙은 바뀌지 않았음을 직전 소스(git archive 4c5a698)와 새 소스의 같은 fixture content_id 열 대조로 보이고(`tests/qg_compat_golden.py` — 여섯 쌍 같음 · 음성 대조: qverify 기록 칸 하나를 바꾸면 qverify·qv_report·qanswer·qa_report 가 갈림), rewrite·selfgen·selfrw 와 같은 [compat] 선언으로 덮음 → 고친 뒤 두 단계 「끝남」. **뒤 회차가 세 명령의 출력 규칙을 바꾸면 이 줄에서 빼거나 계약 판을 올려야 함**(그 전까지는 코드 변경이 세 명령 단계를 낡게 하지 않음).

### 40.3 계약 어긋남·미결(보고 — 계약을 고치지 않음)

① ⑦ 입력 표의 `target`(qverify 또는 qanswer)과 구현(target = qverify · answers = qanswer)이 다름 — 40.2 ① · 문안 정렬은 contract-designer 몫. 입력 역할 `report` 는 같은 도구의 산출 역할 `report`(rewrite 의 respgen_report)와 이름이 겹쳐 spine 이 도구 선언을 거부(「다른 명령의 역할을 parent 로 가리킴」) → 역할·파라미터 이름 `verify_report`. ② ⑦ 산출 파일 목록(`sheet.json`·`key.json`·`sessions/`)에 `inputs/`(숨긴 번호별 보이는 칸 — 반입의 인용 대조 재료)를 더함 · ⑥ `qgen_inspection` 파일에 `judgements/` 를 더함(types.toml 반영). ③ `[resources] gpus = 1` 은 도구 단위라 CPU 명령인 두 명령도 spine 이 장 하나를 잡음(qverify 와 같은 처지). ④ spine 실행 열쇠는 판정 파일의 sha 를 파라미터로만 봄 — 레시피가 `judgements` 를 설정 키로 넘겨야 파일이 바뀔 때 다시 셈(레시피 배선은 설계자 몫). ⑤ 층 ⓒ 의 지문 대조는 지문 목록이 받는 쪽 역할로 필수(`leak_list` required) — 계약 ⑦ 입력 목록에 leak_list 가 D2-1172 로 들어옴(일치).

〔처리 2026-12-05 R-qg-insp-wire(D2-1180) — contract-designer〕 ①·② 와 인용 최소 2자·합격 칸 `result`·판정 파일 코드 울타리 벗기기·호환 선언 조건을 §35.26 ⑤⑥⑦⑪ 본문에 옮김. ④ 는 레시피가 `judgements` 를 설정 키 `qa.gen.inspect.cpt_pilot.judgements` 로 넘김(단계 `inspect_import_cpt_pilot` · 스위치 `import_ready`). ③ 은 남음(도구 단위 자원 — spine 몫).

### 40.4 v1 에서 가져온 것 · 버린 것

해당 모듈 없음 — v1(dsm)의 inspector 는 개발 시점 에이전트 역할(output-inspector)이지 도구가 아니었다. police_bench inspector 운영(`/home/police_bench/docs/INSPECTOR_RUBRIC.md` §4 — 독립 판독 둘 · 이전 판정 비공개 · κ 보고)에서 맹검·자기 일치 κ 를 가져왔고, 손으로 짓던 판독 묶음은 버리고 결정적 명령(같은 입력 → 같은 바이트 · 사후 검사가 다시 지어 대조)으로 바꿈.

## 41. 구현 기록 R-qg-crit — 생성 판 2 `qg-gen-2` · 검증 판 2 `qv-2` · 판정 축 판 2 `qg-insp-2` · chunk sample 제외 둘(2026-12-05 — tool-builder · 계약 §35.4·§35.26~§35.31 · generation-common §G2.3 ⑥ ⓐ · 장부 D2-1185~1188 · 설계 리뷰 022354Z 조건 셋 · 계약 본문은 바꾸지 않음 — 어긋남은 41.3)

### 41.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| §35.29 ② 규칙 판 파라미터 | `params.QgenParams.gen_rule`·`QverifyParams.verify_rule`·`InspectSheetParams`/`InspectImportParams.axes_rule`(Literal \| null) · `params.body_params` 가 null 인 셋을 resolved params 본문에서 뺌(qgrun·qvrun·insprun 의 본문 짓기) — 판 1 run 의 content_id·실행 열쇠 그대로 |
| §35.29 ⑤ 판 1 상수 불변 〔CR1〕 | 판 1 튜플(`PLAN_REASONS`·`QG_CHECK_IDS`·`QG_DROP_REASONS_V1`·`QV_DROP_REASONS_V1`·`RULES`·`chunks_skipped`·`slots_skipped`)은 손대지 않음 · 판 2 더함 = `qgplan.PLAN_REASONS_V2_ADD` · `qgcheck.QG_CHECK_IDS_V2_ADD`·`QG_DROP_REASONS_V2_ADD`(→ `QG_DROP_REASONS_ALL`) · `qvrun.QV_DROP_REASONS_V2_ADD`(→ `QV_DROP_REASONS_ALL`) · `qgforms.RULES_V2` · 고르는 함수 `plan_reasons(v2)`·`check_ids(v2)`·`drop_reasons(v2)`·`rules(v2)`·`qvrun.rule_versions(v2)` · `QG_CONST_VERSIONS` 판 2 키는 판 2 run 만(`qgforms.const_versions(v2=True)`) |
| §35.27 ① plan-span-1 | `qgplan.check_plan(v2=True)`: 종류 `QG_FACT_KINDS_V2`(+ claim) · cand null + `answer_quote` → ⓐ 정확히 한 번(`locate_all` — 접은 대조) ⓑ 2~60 코드포인트(`QG_PLAN_SPAN_V1`) ⓒ 한 문장(qakit 문장 구간) ⓓ scope 좌표와 겹치지 않음 ⓔ 같은 구간(판 1 사유) → 코드 후보 종류 `plan_span`(사실 줄 `cand{n: null, kind: plan_span, start, end}` · `answer_quote`) · `qgkey.code_key` = span_q 만 · `empty_reason_of`(`QG_EMPTY_REASONS_V1`) · 프롬프트 판 2 `qg_prompt_v2.txt`(V1 사본 + answer_quote·claim·holding 규칙·empty_reason·연구 방법 제외 · 생성 「출처 표지」 칸) — 판 2 run 의 `prompt_pack_sha256`·후보 `gen.prompt.id = QG_PROMPT_V2:…` |
| §35.27 ①② qg-check-2 | `qgcheck.run_checks(v2=True)`: `new_entities_v2`(판 1 이 실패한 출력만 다시 — 법령 이름 후보가 자기 메타 정식 명칭(공백·가운뎃점 지움)의 2자 이상 부분이면 새 개체 아님 · 조문이 메타 `참조조문` 표기에 있으면 새 조문 아님 · 다른 문서 이름·사람 이름은 판 1 그대로) · 답 노출 = `mask_names`(자기 정식 명칭 구간을 □ 로 가림) 뒤 대조 · `source_attributed`(holding = 메타 `법원명`(없으면 「법원」) + 「판례·판결·판시」 · claim = `QG_ATTRIB_V1` 정규식 넷) · `drops(plan_span=…)` — 출처 표지 탈락은 `plan_span` 후보만, 기존 경로는 보고만(꼬리표 `report_only:qg.source_attributed`) |
| §35.27 ③ qg-think-2 | `qgrun`: 계획·생성 첫 호출이 잘림(`truncated` · 생성은 `qg.truncated` 실패 — 형식 실패·빈 응답과 겹쳐도 잘림 우선)이면 재시도 `Req.think = False`(엔진 `render_ids(think=False)` — 실엔진은 선언의 끄는 틀 인자 `thinking_kwargs`, 가짜 엔진은 표지 `<\|think_off\|>`) · 잘리지 않은 형식 실패는 판 1 그대로 생각 켬 · 생각 끔 재시도의 보이는 JSON 상한 = `think_max_new` · 장부 줄 `think_mode ∈ on \| off_retry`(판 2 만) · 후보 `gen.think` |
| §35.27 ④ 부칙·부적합 | chunk `sample` 제외 둘(docs/tools/chunk.md R-qg-crit 절) · qgen 빈 계획 사유 → 머리 `chunk_status[<청크>].empty_reason`(목록 밖·없음 = `unspecified`) |
| §35.27 ⑤ qv-pick-2 | `qvrun.Builder.filters` 자리 고르기 = (정답 확정성, `exposure_of` 작은 쪽, id) · `exposure_of` = 정답 2자 이상 어절 가운데 질문·사안 글에 나오는 몫(조사 떼지 않음 · 정식 명칭 구간 포함) · 앵커가 진술·보기에 들어가는 꼴(tf_fix·O/X·4지)은 null(순위에서 0 취급) · 기록 `meta.gen.pick{rule: qv-pick-2, exposure}` |
| §35.28 포괄률 | qgen 판 2 머리 `funnel`(= measure `respgen.qgen.counts.funnel`)·`chunk_status`(청크마다 source·status·plan_think·empty_reason) · qverify 판 2 `respgen.qverify.coverage` = 판 1 네 칸 그대로 + `rule`·`by_source`·`accepted_from_think_off`·`zero_chunks`(`qvrun.coverage_v2`) |
| §35.26 ②′⑤′⑥⑦ 판 2 축 | 새 모듈 `insp2.py`(판 1 `insp.py` 바이트 불변): `QG_INSPECT_AXES_V2`·`AXIS_TEXT_V2`·`SUBCODES_V2` · 시트 `build_sheet`(층 ⓐⓑⓒⓡ 판 1 규칙 + 쌍 ⓟ(CPT 중복 탈락 ↔ 같은 자리 대표 · 채택 같은 사실 쌍 `sha256("insp-p:<seed>:<a>\|<b>")` 앞 ≤ 30) · 청크 ⓚ(qgen `chunk_status` 의 건너뛰지 않은 청크 · ≤ 30 전수 · ⓚ1 `chunk_facts` → ⓚ2 `chunk_map`(read = map · `facts_sessions`)) · 탐침 ⓡ′(RL — 층 ⓐ 표본마다)) · 세션 갈래별 스키마 `schemas()` · 지시서 `brief` · 반입 `admit`·`judge_item`(하위 코드)·`judge_pair`·`judge_facts`·`judge_map`·`judge_probe`·`build_inspection`·`v2_metrics` · `insprun` 이 `axes_rule`(시트는 `sheet.json rule`)로 갈래를 고름 |
| 설계 리뷰 022354Z ① | ⓚ2 판정 칸 `facts_file{path, sha256}`(지시서가 `sha256sum` 을 시킴) · 반입이 반입 목록의 ⓚ1 파일 sha 와 대조 — 다르면 그 청크 결측 `facts_file_mismatch` + `inspection.json map_reread{chunks, sessions}`(다시 띄울 ⓚ2 세션) |
| 설계 리뷰 022354Z ② | `insp2.text_leak`: 판정자에게 보일 원문(문항 근거 = 청크 + 붙인 근거 · 쌍 근거 · 청크 층 글)을 같은 ndb-1·지문 목록으로 글 전체 + 빈 줄 아닌 줄마다 대조 — 적중·대조 불가면 그 원문을 쓰는 문항·쌍·청크를 시트에서 빼고 `not_sampled.chunk_leak.by_source` 에 수만 |
| 설계 리뷰 022354Z ③ | `coverage.zero_chunks{main{denominator = qgen 다룬 청크 − 부칙 조각 청크(건너뛴 청크 포함), zero, share}, aux{denominator = yield.per_chunk.chunks, zero, share}}` |
| §35.29 ② 호환 | tool.toml `[compat].commands` 에 inspect-sheet·inspect-import 더함(⑪) · chunk `["split", "sample"]` |
| types.toml | `qg_drop_reason`·`qv_drop_reason` = 판 1 뒤 판 2 여섯(plan_span_* 다섯 · qg.source_attributed) 합집합 · `qgen_inspect_sheet`·`qgen_inspection` 판 2 꼴은 record 옆 주석(41.3 ②) |
| 시험 | `tests/test_qg_crit.py`(13) · `tests/qg_compat_golden.py --insp`(시트·반입 골든) · 판 1 오라클 다섯 줄을 합집합·호환 줄 여덟으로 맞춤(test_qgen · test_qverify · test_hidden_evidence_contract 둘 · test_srw2_independent_contract) |

**판 1 바이트 증거**: 직전 HEAD 6ad1ba5 의 `tools/respgen/src`(git archive)와 새 소스가 같은 합성 fixture 에서 content_id 열넷(CPT: qgen·qg_report·qverify·qv_report·insp_sheet·inspection · SFT: 그 여섯 + qanswer·qa_report)을 같게 냄(`GOLDEN_V1` — qgen·qverify·qanswer 여섯 쌍은 R-qg-insp 직전 골든 4c5a698 과도 같음) · 음성 대조: 사본에서 판 1 지시서 한 줄·판 1 후보 checks 칸 하나를 바꾸면 qgen·insp_sheet 가 갈림. `pmodel status --json`(작업 트리): chunk_qgen_pilot·qgen_cpt_pilot·qverify_cpt_pilot·inspect_sheet_cpt_pilot·inspect_import_cpt_pilot 끝남 · chunk 여섯·respgen 열여섯 단계 낡음 0(결정 대기 둘은 이전부터).

### 41.2 설계 범위 안의 결정(장부 기록 요청)

① 장부 칸 이름 `think_mode`(계약 「think ∈ on | off_retry」) — 장부 줄의 `think` 는 이미 생각 글 목록 칸이라 겹침 · ② 생각 끔 재시도의 요청 글 = 판 1 재시도 글(본 요청 + 「다시 쓰기」 단락) — 렌더만 다름 · ③ 계획 구절 길이 2 미만도 `plan_span_too_long`(구간 밖) · 사유 순서 = 종류 → 후보 번호 → 구절 ⓐⓑⓒ → scope → 양태 → 구절 ⓓ → 같은 구간 → 상한 · ④ plan_span 사실은 꼬리표 `cand_null` 을 그대로 가짐(포괄 분모 `facts_cand_null` 에 듦) · ⑤ holding 출처 표지의 법원 이름은 메타 `법원명`, 없으면 「법원」 · `QG_ATTRIB_V1` 정규식 넷(「…에 관한 연구는」·「…라는 견해에 따르면」·「…논문은」·「저자는」 꼴) · 생성 프롬프트에 「출처 표지」 칸(판 2 만) · ⑥ 자기 정식 명칭 = 판 1 titles + 메타 법령명·약칭·행정규칙명·사건명·법원명·참조조문의 법령 이름 · ⑦ qv-2 는 판 2 후보만, 판 2 후보는 qv-2 로만(`inputs.cands_rule` — coverage 판 2 칸이 후보 머리를 읽음) · 판 2 시트는 판 2 반입만(`insp.rule_match`) · ⑧ `chunks_no_fact` 키 = 빈 계획 사유 + `plan_failed`·`facts_all_dropped`·`unspecified` · ⑨ 청크 층은 층 하나 `k|chunks`(뽑기 `insp-k:` · ⓚ2 문항 번호 순 `insp-km:`) · 쌍은 같은 자리 대표가 있는 중복 탈락만(그 밖은 `pair_unmatched` 로 셈) · ⑩ ⓚ2 판독 표지 `read = map`(반입 열쇠가 ⓚ1 과 겹치지 않게) · 지시서의 사실 목록 경로 = `work/inspect/<시트 id 앞 12자>/<ⓚ1 세션>.json` 이고 시트 id 는 지시서가 놓인 산출 폴더 이름(시트 content_id 가 지시서 바이트로 정해지므로 지시서에 id 를 적을 수 없음) · ⑪ 원문 지문 대조 단위 = 글 전체 + 줄마다(평가 문항은 한두 문장이라 청크 통째의 길이 비율 대조로는 빠짐) · 셈 = 대조로 뺀 건수(문항·청크 단위) · ⑫ 탐침 렌더 = 학생에게 보이는 사용자 턴(정답키는 따로) · ⑬ 하위 코드 = 사유 첫머리 코드 뒤에 영숫자가 오지 않음 · 반입 문항 줄에 `codes{축: 코드}` · 쌍·청크·탐침 줄은 `unit{…}` 칸 · ⑭ types.toml record 문자열은 판 1 꼴 그대로 두고 판 2 꼴을 옆 주석으로(문안 대조 시험이 record 글을 계약 문서와 바이트로 맞춤).

### 41.3 계약 어긋남·미결(보고 — 계약을 고치지 않음 · 다음 설계 회차)

① `think` → `think_mode`(41.2 ①) 문안 정렬. ② record 문자열 미갱신 — `qgen_candidates`(후보 `gen.think` · 사실 `answer_quote`·`cand.kind = plan_span`·`n: null`) · `qgen_verified_jsonl`(`meta.gen.pick`) · `qgen_inspect_sheet`·`qgen_inspection`(판 2 단위 꼴 — 지금 주석) — §35.14 문안과 시험 오라클을 한 커밋으로(test-engineer). mix 는 `meta.gen` 칸 집합을 대조하지 않음(blendmix·sftmix·ndb 가 `.get` 으로 읽음 ㉠ grep) — `pick` 칸으로 거부되지 않음. ③ **설정 사실**: `qa.gen.cpt.forms` 의 law·admrule 에 `span_q` 가 없어 이 두 갈래의 plan_span 사실은 꼴을 받지 못함(`funnel.facts_no_form`) — [G] 의 대상(KCI·판례)은 span_q 가 있어 동작. law·admrule 에도 열지는 사람·설계자 몫(추천: 지금은 두지 않음 — 법령은 코드 후보가 있는 경로가 주력이고 확인 표본에서 law·admrule 의 cand null 사실 수를 먼저 봄). ④ RL 탐침은 표현만 받음(`probes.not_run`) — 보상 함수 사본·`exam_rl` 렌더 정본 뒤. ⑤ §35.28 ③ ⓑ 분자 「서로 다른 번호 수」는 판정자 ⓚ1 의 결측 아닌 사실만으로 셈(결측 사실에 대응한 번호는 분자 밖). ⑥ `zero_chunks.main` 분모 = qgen 이 다룬 청크(`--limit` run 이면 고른 청크) − 부칙 — 계약 「표본 청크 − 부칙」 과 같은 뜻으로 읽음. ⑦ 시험 오라클 다섯 줄 수정(합집합·호환 줄) — test-engineer 검토.

**다음 설계 회차(레시피 실단계·설정 실키)에 넘길 것**: ⓐ `chunk_qgen_confirm` — chunk sample 에 `exclude_chunks: art://chunk/qgen-pilot-chunks@v1`(소비 역할 이름 그대로) · `exclude_doc_kinds: [law_addenda, admrul_addenda]`(사전 고정 예외 장부 행 — D2-1187 ②) ⓑ `qgen_cpt_confirm` params `gen_rule: qg-gen-2` · `qverify_cpt_confirm` `verify_rule: qv-2` ⓒ `inspect_sheet_cpt_confirm`·`inspect_import_cpt_confirm` `axes_rule: qg-insp-2` + 설정 잎 `qa.gen.inspect.cpt_confirm.{seed, accepted_share, dropped_share, min_per_stratum, repeat_share, strata_by, judgements}`(Q2-278 결정 뒤) ⓓ 조율자 판독 순서: 청크 ⓚ1 세션 판정 파일이 `work/inspect/<시트 id 앞 12>/` 에 모인 뒤 ⓚ2 세션(지시서가 그 경로를 읽고 sha 를 적음) · 반입 뒤 `map_reread.sessions` 가 비지 않으면 그 ⓚ2 세션만 다시 띄우고 목록을 바꿔 다시 반입 ⓔ `qa.gen.rev2` 실키(규칙 판 이름 셋) — 거름 권한 목록 사본은 두지 않음(〔CR6〕) ⓕ §35.27 ③ 문안의 「호출 장부 think」·§35.26 ⑤′ ⓚ2 경로 문안을 41.2 ①⑩ 으로 정렬.

### 41.4 v1 에서 가져온 것 · 버린 것

v1(dsm)에 대응 모듈 없음 — v1 은 문답 생성 기준표·inspector 축 판을 도구로 두지 않았음. 가져온 것: v1 사고 목록의 「중간 산출은 디스크에」(판 2 도 같은 덩이 부분 산출·재개)와 「없음은 0 이 아님」(빈 계획 사유 없음 = `unspecified` · 판정 결측을 따로 셈). 버린 것: 없음(새 규칙).

## 42. 구현 기록 QG-attr — 생성 판 3 `qg-gen-3`(출처 특정) · chunk sample `doc_head`(2026-12-05 — tool-builder · 계약 §35.32 · §35.29 · 장부 D2-1219 · 설계 리뷰 063622Z 조건 셋 · 계약 본문은 바꾸지 않음 — 어긋남은 42.3)

### 42.1 무엇을 어디에 두었나

| 계약 | 구현 |
|---|---|
| §35.32 ① 표 `QG_SOURCE_MARKS_V1` · ③ ⓑ `QG_CASE_CODES_V1` · ④ `RULES_V3` | `qgforms`: 표(행 여섯 precedent·law·admrule·annex·kci·cited_case — 요구·보조·재료) · 사건 부호 닫힌 목록 · `RULES_V3`(판 2 목록의 qg-gen-2·qg-check-2 → qg-gen-3·qg-check-3 + src-mark-1·dochead-1·cite-scope-1·art-of-span-1) · `rules(v2, v3)` · `gen_rev(rule_versions)`(1·2·3) · `const_versions(v3=True)` = 판 2 사전 − {qg-gen-2, qg-check-2, QG_PROMPT_V2} + 판 3 키(규칙 넷 · QG_PROMPT_V3 · QG_SOURCE_MARKS_V1 sha · QG_CASE_CODES_V1) |
| §35.32 ③ 지시문 | `qg_prompt_v3.txt`(판 2 사본 — 머리 주석 · 「지킬 것」 출처 줄 · `출처 표지(그대로 넣을 것): $source_mark`) · `qgprompt` 의 판 고르기 `v3`(묶음·sha·`QG_PROMPT_V3` id) — 판 2 파일 바이트 그대로(sha cc664e40…) |
| §35.32 ①③ `source_mark_of` | 새 모듈 `qgsource`: `material_of(slot)`(원천 행 → 재료 · 사실 종류와 무관) · `mark_text`(지시문 칸 글) · `cite_scope`(cite-scope-1) · `art_of_span`(art-of-span-1) · `source_specific`(검사) · `record`(후보 칸) · `material_counts`(measure) |
| §35.32 ④ `qg.source_specific` | `qgcheck.run_checks(v3=True, source=…)` — 판 2 전부 + 새 검사 · `QG_CHECK_IDS_V3_ADD`·`QG_DROP_REASONS_V3_ADD`(판 1·판 2 튜플 불변 · `QG_DROP_REASONS_ALL` = V1 + V2_ADD + V3_ADD) · `check_ids(v2, v3)`·`drop_reasons(v2, v3)` |
| §35.32 ⑤ 권한 | `qgcheck.drops(v3=True, ss_report_only=…)` — 경로 구분 없이 처음부터 탈락 · 원천 행이 `source_specific_report_only` 안이면 보고만(꼬리표 `report_only:qg.source_specific`) · 두 검사가 함께 실패하면 사유 = 검사 id 순 첫째(새 검사는 맨 끝) |
| §35.32 ⑥ measure | 머리·measure `funnel.source_specific`·`funnel.source_material`(판 3 run 만 — 판 2 칸 그대로) |
| §35.32 ④ qverify | `qvrun.input_findings` 가 후보 머리 `rule_versions` 로 판을 읽어(`gen_rev`) 판 3 후보를 `qv-2` 로 받음 · `QV_DROP_REASONS_ALL` 에 V3_ADD |
| §35.32 ⑧ params | `QgenParams.gen_rule` 에 `qg-gen-3`(`v2` 는 qg-gen-2·qg-gen-3 둘 다 참 · `v3` 는 qg-gen-3 만) · `source_specific_report_only: list[행] \| null`(null 이면 본문에서 빠짐 — `NULL_DROP_PARAMS` · 판 3 밖에서 주면 `params.profile` param_invalid) |
| §35.32 ② chunk `doc_head` | docs/tools/chunk.md QG-attr 절 |
| types.toml | `qg_drop_reason`·`qv_drop_reason` 끝에 `qg.source_specific` · `source_chunks` record 에 `doc_head?{rule, title, authors[], basis}` |

**설계 리뷰 063622Z 조건(조율자 추가 요구)**:
- ① 귀속 경로: 후보 기록 `source_mark{rule, row, mark, result, path, skip}` — `path` ∈ case_no(사건번호 직접 일치) · date_only(선고일만) · cite_sentence(근거 문장 안 인용) · cite_inherited(앞 문장 인용 승계) · name_article · name_only · annex · paper_title · paper_main_title · `skip` ∈ no_material · not_required. measure `funnel.source_specific.by_source.<원천>.paths{경로: n}`. 리뷰가 「보고용으로 둘」 것을 권한 date_only·cite_inherited 경로는 **권한을 바꾸지 않음**(계약 ⑤ 그대로 탈락 권한 — 통과 경로라 권한과 무관 · 시범 보고에서 경로별로 셈).
- ② 실패 전부: 후보 기록 `reasons_all`(탈락 권한 있는 실패 전부의 사유 — 검사 id 순 · 첫째 = `reason` · 생성 전 탈락은 `["prompt_too_long"]`) · measure 원천별 `fail_only`(새 검사만)·`fail_with_others`·`added_drop`(새 검사 때문에만 버림)·`report_only` · 같은 후보의 권한 전후 짝 `pairs{kept_kept, kept_dropped, dropped_dropped}`(추가 생성 없이 거름 효과만 — 생성 지시의 효과는 셈 밖).
- ③ KCI 제목 두 분모: chunk measure `chunk.pilot_sample.doc_head{md_docs, title, no_heading, out_of_length, no_first_chunk, authors, by_source}`(문서 단위 — 「제목 확보 수 / 표본 문서 수」) · 판독 재료 함수 `pmodel_chunk.dochead.review_sample`(+ 개발 명령 `python -m pmodel_chunk.dochead <split 산출> [n] [seed]`) — 제목이 없는 문서까지 무작위 n 문서(sha256 순)를 내 「확보 수 / n」 과 「확보분 중 첫 쪽 제목과 같은 수 / 확보 수」를 따로 셀 수 있게(판독은 data-engineer).

**판 1·판 2 바이트 증거**: 판 1 — `test_qg_crit.GOLDEN_V1`(14 content_id)·`test_qg_inspect.QG_GOLDEN` 그대로 통과. 판 2 — 새 골든 `qg_compat_golden.py --v2`(CPT: qgen·보고·qverify·보고·시트·반입 · SFT: qgen·보고·qverify·보고·qanswer·보고 — 12 content_id)를 직전 HEAD 5f51e297 git archive 소스로 두 번 재어 같음 → `test_qg_attr.GOLDEN_V2` · 새 소스 값 같음 · 음성 대조(사본에서 판 2 지시문 `출처 표지:` 한 칸을 바꾸면 CPT·SFT qgen 이 갈림). chunk sample — `test_chunk_rqgcrit.SAMPLE_GOLDEN` 그대로(doc_head 를 주지 않은 run).

### 42.2 설계 범위 안의 결정(장부 기록 요청)

① 원천 행 고르기 = doc_kind(precedent · law_main · admrul_main · *_annex) → KCI(source kci · 경로 /kci/) → 그 밖 = 인용 판례 행 · ② **판례·법령·행정규칙·별표 행은 자기 행만**(인용 판례 행은 KCI 의 「어느 하나」와 매뉴얼·교재 등에만) — 계약 「인용 판례(어느 원천이든)」를 판례 조각에도 덧붙여 걸면 판결 이유의 참조 판례 때문에 거의 모든 판례 문항에 두 표지를 요구하게 됨 · ③ 판례 법원명이 메타에 없으면 사건번호(또는 선고일)만 요구 · 법령·규칙 이름이 없으면 skip(no_material) · 별표 번호 `0000` 은 번호 없음(제목으로) · 별표 번호 대조는 `별표(제)?0*N` 뒤 숫자 없음 · ④ 인용 찾기: 근거 문장 안 여럿이면 정답 앞쪽 가장 가까운 것(없으면 문장 첫 것) · 인용의 법원명 = 같은 줄 사건번호 앞 40자 안 · 승계를 끊는 제목 줄 = `#`·`##`(계약 글자 그대로 — `###` 은 끊지 않음) · ⑤ 조 머리 줄 = 줄 첫머리 `#…` + `제N조(의M)` · ⑥ 지시문 표지 글: 판례 `법원 YYYY. M. D. 선고 사건번호 판결(판결유형)` · 법령 `이름(약칭 …) 제N조` · 행정규칙은 메타 이름 그대로(괄호 부기 포함 — `qg.key_named` 가 조각 제목 그대로를 요구) · KCI `<저자>의 「제목」 논문`(「저자」 낱말은 쓰지 않음 — `qg.no_metadata_question` 의 서지 표지 「저자」와 겹침 · 「…논문은 …라고 본다」로 이어 쓰면 판 2 `QG_ATTRIB_V1` 도 맞음) · 인용 `법원 사건번호 판결`(헌법재판소 부호면 결정) · 매뉴얼·교재의 문서명은 표지에 넣지 않음(보조 — 「그대로 넣을 것」 칸에 넣으면 강제가 됨) · ⑦ 판 3 의 `qg.no_new_entities` 원천 = 청크 글 + 붙인 근거 + **지시문 표지 글**(메타에서 준 사건번호·선고일·저자 이름이 새 실체로 걸리지 않게) · ⑧ 판 3 지시문 「지킬 것」에 판 2 의 claim 지침 한 문장을 남김(「…논문은 …라고 본다」 — 판 2 `qg.source_attributed` 가 plan_span claim 에 탈락 권한을 그대로 가지므로 지우면 스스로 버림) · ⑨ 깔때기 `checked` = pass + fail + skip 둘 · 형식 실패 등으로 검사 전에 멈춘 후보는 `not_run` · 원천 키 = 청크 `source` · `source_material` 은 자리 단위 · ⑩ qverify 허용 집합은 qv-2 이면 V1+V2_ADD+V3_ADD 합집합(처분 줄에는 검증·거름 사유만 생겨 판 2 후보 run 바이트 불변) · ⑪ 가짜 엔진은 판 3 지시문의 「출처 표지(그대로 넣을 것)」를 질문 머리에 넣음(손잡이 `no_mark` 면 빼고) — 판 1·판 2 지시문에는 그 칸이 없어 가짜 산출 그대로.

### 42.3 계약 어긋남·미결(보고 — 계약을 고치지 않음 · 다음 설계 회차)

① `docs/design/generation-common.md` 의 source_chunks record 줄이 types.toml(이번 회차 `doc_head?{…}` 더함)과 달라짐 — 설계 문서 정렬. ② `qgen_candidates` record 문자열에 판 3 칸(`source_mark`·`reasons_all`)이 없음(판 2 칸도 41.3 ② 미결) — §35.14 문안과 시험 오라클을 한 커밋으로. ③ 계약 ① 「인용 판례 — 어느 원천이든」 과 42.2 ② 의 해석 차이 확정. ④ 저자 줄 휴리스틱 실측 ㉠(KCI 조각 산출 9f9cd4fcfd1d 첫 조각 22,958 문서): 제목 19,050(83.0%) · 제목 줄 없음 3,624 · 길이 밖 284 · 저자 얻음 7,411 — 이 가운데 이름이 아닌 낱말 66건(「국문요약」 51 · 「목차」 5 · 「논문요약」 4 · 「국문초록」 2 · 「요약」 2 · 「관한연구」 1 · 「차례」 1)이 계약 규칙(2~4음절 한글)대로 저자로 잡힘 — 저자는 검사 밖·지시문 재료뿐이라 이번 판은 글자 그대로 둠. 추천: 다음 판에 닫힌 제외 낱말 목록(위 일곱)을 `dochead-1` 에 더함(지시문에 「국문요약의 「…」 논문」 이 나가는 것을 막음). ⑤ 설계 리뷰 063622Z ① 「선고일만·인용 승계 경로는 독립 판독 전까지 보고용」 권고는 권한 변경이라 이번 구현에 넣지 않음(경로 기록만) — 권한은 계약 ⑤ 그대로 · 조율자 확인. ⑥ 시험 오라클 한 줄(test_qverify 닫힌 목록 합집합에 V3_ADD) 수정 — test-engineer 검토.

### 42.4 v1 에서 가져온 것 · 버린 것

v1(dsm)에 대응 모듈 없음(출처 표지 규칙·문서 머리 휴리스틱을 도구로 두지 않았음). 가져온 것: 「판정자는 원천 필드를 먼저」(판례·법령·규칙은 메타 칸 · 머리 휴리스틱은 원천 칸이 없는 KCI 에만, 실측과 함께) · 「없음은 0 이 아님」(skip 을 no_material·not_required 로 갈라 셈 · 검사 전 멈춘 후보는 not_run) · 「한글 집계는 Counter」(저자 오탐 셈). 버린 것: 없음(새 규칙).

## 43. 구현 기록 R-thsplit — 생각 켬 판정 판 2 `srt-2`(selfrw `think_rule`) · 응답 규칙 `qa-ans-2`(qanswer `answer_rule`) · 재비교 진단 도구(2026-12-05 — tool-builder · 계약 §34.13 · 장부 D2-1233 · 설계 리뷰 074132Z 조건 셋 · 계약 본문은 바꾸지 않음 — 어긋남은 43.3)

### 43.1 무엇을 어디에 두었나

- **`qathink`**: 규칙 판 갈래 `rule`(기본 `srt-1` — 그 경로의 판정 줄은 한 줄도 바꾸지 않음). `srt-2` = `_compose2`(차례 0~5)·`_judge2`(차례 6~9) — 새 응답 = A′ 만, P 는 `thought`(학생 토큰 셈 재료)로만. 상수 `SRT2_RULE_ID`·`SRT2_ORDER_V1`(④ 표 차례 이름 열)·`SRT2_CONST_VERSIONS`·`const_versions(rule)`. `Composed` 에 `stage`(처음 걸린 차례 — srt-2 만)·`hits`(걸린 조각 — 차례 3 표지·5 V2·7 V3) 칸. 진단 셈 `thought_diag`(P 에 V3·한글 몫·특수 글자를 걸었다면 — 판정 아님). 걸린 조각 `hidden_cite_spans_v3`(판정 함수 `hidden_cites_v3` 와 같은 비교 — 판정은 그대로). 모듈 머리 설명의 `srt-1` 순서를 ② 대로(코드 순서) 고침.
- **`params`**: `SelfrwParams.think_rule`(Literal `srt-2` · `think_max_new` 바로 뒤) · `QanswerParams.answer_rule`(Literal `qa-ans-2` · `think_max_new` 바로 뒤) · 둘 다 `srt_rule` 속성 · 합집합 모델에 두 칸(`teacher_thinking` 뒤) · tool.toml `[parameters]` 다시 생성.
- **`selfrun`**: `body_for` 가 `think_rule` null 을 뺌 · `think_judge` 몸통을 `srt_judge`(값 인자 — 사후 검사가 같은 함수를 부름)로 · `ThinkTally(rule)` 의 `diag` · `think_meta(…, rule)` · 보고 outcomes `cand`·`hit`(`srt2_outcome` — 원 응답 유지 줄 · 생성이 있던 기록만) · `logs/contract_constants.json` 의 `srt` = 규칙 판 사전 · `disposition.json` 에 `think_rule`(srt-2 만) · srt-2 생성 장부 `logs/think_ledger.jsonl.zst`(아래 43.2 ④). rejection_rewrite·rejection 두 모드 모두.
- **`selfchecks`**: 시작 전 `think_rule` 은 생각 켬에서만(`params.schema` · `param_invalid`) · 기록 검사의 `meta.selfrw.think.rule_ref` = run 의 `think_rule` · **`srt2_recheck`** — 생성 장부를 `srt_judge` 로 다시 판정해 처분·경로·새 응답 바이트를 기록과 대조(새 검사 이름 없이 `selfrw.ledger_balanced` 갈래) · 보고 검사의 `think.diag` 꼴·`cand`·`hit` 꼴(`report.shape` 갈래).
- **`qarun`**: `answer_rule` → 판정·학생 토큰 셈이 `srt-2` · 기록 `meta.rule_version = qa-ans-2` · 머리·보고·contract_constants 의 `rule_versions` 는 같은 자리에서 `qa-ans-1 → qa-ans-2`·`srt-1 → srt-2` 만 바꿈(`rule_versions(p)`) · 머리 `srt` = SRT2 사전 · measure `respgen.qanswer.counts.think.rule`·`diag`(qa-ans-2 만) · `body_for` 가 null 을 뺌.
- **tool.toml**: 머리 주석 · `[compat]` 증거 ⑫ · `[measures]` 두 줄(`respgen.selfrw.think` · `respgen.qanswer.counts`)에 srt-2 칸 뜻 · `meaning.py` 사본 동기화.
- **레시피·설정(⑨)**: `respgen_selfrw_gemma` run `pick5_think31b_split`(pick5_think31b 의 consumes·params 그대로 + `think_rule ← sft.selfrw.teacher_think_rule` · 산출 `sft-pick5-think31b-split-gemma-4-31b-it`·`…-split-report-…` · 소비자 없음) · `config/sft.yaml` 잎 `teacher_think_rule: srt-2`·`think_split_ready: true`(그 run 만 읽음). 흐름 `flows/research.yaml` 은 단계 `respgen_selfrw_gemma` 를 이미 담고 있어 바꾸지 않음(run 은 단계 안).
- **재비교 진단 도구** `scripts/research/2026-12-05_thsplit-compare/thsplit_compare.py`(⑦ — 운영 경로 아님 · 산출을 만들지 않음): `table`(M1~M4·M7 + 리뷰 ②③: 설정 대조 표·팔별 미전송·잘림·답 대조 전 탈락·오답·1차 정답을 답 줄 기록 분모로 · M3 주 분모 = 답 줄 기록 전부 · 보조 = 적용분 · 경로별 · M7 = 경과 초 × GPU 수 ÷ 3,600 · 「예산 차이 = 생성 방식 전체의 효과」 문구 · id·답 줄/자유 글 구분이 다르면 끝 코드 2 로 중단) · `sheet`(inspector 맹검 시트 — M5 단독 세션: 축 ⓐ~ⓔ + `rationale_decisive`(insp2 축 뜻 그대로) + 주장별 원문 대조 claims(supported·contradicted·unverifiable) · 근거 원문 = 2차 프롬프트의 [근거] 와 같은 글(도구 함수) · M6 짝 세션: 공동 적용 id 좌우 무작위 · 숨긴 열쇠 key.json) · `tally`(R1 팔별 결함 건수·분모·Clopper–Pearson 95% 구간 · 결함 = 축 fail 또는 contradicted 주장 · unverifiable 은 팔별·경로별로 따로 · R4 공동 적용 짝 승·무·패 · 승 몫 구간 · 부호 검정 p · 짝 수 < `--min-pairs` 면 보류 · R2·R3 는 table 에서 · 결론 셋 + 보류).

### 43.2 설계 범위 안의 결정(장부 기록 요청)

1. **차례 5 의 lang·V2**: 지금 채택 함수(srj-1·srw-3)가 이미 A 의 한글 몫(답 줄 기록 = 원 응답 풀이 기준)·V2 숨은 근거를 보므로, 영어 A 는 대개 차례 5 에서 `lang` 으로 걸린다(차례 8 은 기준 글이 다른 경우 — 원 응답이 답 줄뿐이라 사용자 턴을 기준으로 삼는 기록 등). ④ 표 「5 = 지금 채택 순서 그대로」의 글자대로이며 `by_reason_stage` 는 처음 걸린 차례로 셈.
2. **diag 분모 칸 `thoughts{all, with_letters}`**: 계약 ⑥ 의 셋(thought_v3_hits·thought_lang_low·thought_special)은 건수라 분모가 없으면 0 이 「잰 것 없음」과 섞임 — P 가 정의된 생성(닫힌 칸 하나·잘림 없음) 수와 그 가운데 글자가 있는 수를 옆 칸으로 더함. `thought_v3_hits` 는 `{n, by_group}`(「수 · 걸린 꼴별」).
3. **보고 `cand`** = 차마다 `{pass, stage, reason, text}` — text 는 A′ 가 선 때(차례 6~9)만, 그 앞에서 떨어지면 null(계약 「떨어진 A′ 글」 글자대로 — 보이는 글 A 는 싣지 않음). `hit` = `{pass, stage ∈ 3·5·7, group, text}`. 다턴(생성 없음)·rejection 모드의 자유 글(not_answer_record)에는 두 칸을 두지 않음.
4. **srt-2 생성 장부 = `logs/think_ledger.jsonl.zst`**: selfrw 산출에는 생성 장부가 없어(⑧ 「생성 장부로 다시 지은 A′」의 재료가 없음) srt-2 run 에만 덩이 줄(1차·2차 생성 줄 + 학생 토큰 셈)을 logs 에 둠 — logs 는 content_id 밖이라 기록·보고 바이트와 무관, 사후 검사 전에 씀(`_srw_commit`). 크기: 표본 200 은 작고, 전체(약 9.5천 기록)는 생각 글 때문에 압축 뒤 수십~백 MB 어림(㉢ 어림 — 잰 값 아님).
5. **떨어진 판정도 A′ 를 실음**: srt-2 의 차례 6~9 실패 `Composed.new` = A′(보고 cand 재료). 채택은 언제나 `reason is None` 만 봄(selfrun·qarun 사용처 확인).
6. **qanswer `rule_versions`**: 키 이름도 판 이름이라 qa-ans-2 run 은 같은 자리에서 `qa-ans-2`·`srt-2` 로 바꿈(나머지 키 그대로) — qa-ans-1 run 은 상수 그대로(바이트 불변).
7. **SRT2_CONST_VERSIONS** 에 계약 목록(규칙·차례·특수 글자·응답 상한·V3·한글 문턱) 외에 srt-1 사전과 같은 `hidden_cite_extra`·`base_hidden_cite`·`rationale`·`rationale_cuts` 를 둠(재현 재료 — srt-1 과 같은 꼴).
8. **비교 도구 자리 = `scripts/research/`**(계약 ⑦ 은 「data-engineer 검증 스크립트(work/)」): 설계 리뷰 074132Z 「다음 리뷰 때 볼 것 — 맹검 판정표와 집계 설정으로 같은 결과를 CLI 에서 재현」을 지키려고 저장소에 둠(실행 결과는 work/). data-engineer 는 이 도구를 돌려 검증하고 판정표를 inspector 에 넘김.
9. **R4 보류 문턱 `--min-pairs` 기본 30**(승·패 짝 수 — 무승부 제외): 리뷰 ② 「비교 가능한 짝이 부족하면 판정 보류 기준을 먼저 정해야」 — 계약에 값이 없어 추천값으로 둠(사람·계약 확인 대상). R1 차 허용 2%p·R3 0.9 도 인자(기본 = 계약 추천값).
10. **비교 중단 조건을 넓힘**: 계약 ⑦ 은 「같은 id·같은 답 줄/자유 글 구분」이 어긋나면 중단 — 처분 모드·표본 씨앗·표본 수·입력 부모(혼합·교사·학생·검증기·근거)가 달라도 「생성 방식 하나만 다른 짝」이 아니므로 끝 코드 2 로 중단(음성 대조: 끔 자리에 mode rejection 표본 `sft-pick5-rej-gemma-4-31b-it/55710ecf6193` 을 주면 중단 · pick5_full31b 표본은 통과).
11. **M2 셈 방법**: 켬(srt-2) = 생성 장부를 같은 판정 함수로 다시 판정해 차례로 가름(정확) · 끔 = measure `fill.pass1.failed` 를 srj-1 순서(답 대조 앞 think_leak·too_long / 오답 empty·no_answer_line·answer_mismatch / 뒤 cites·lang·seq_over)로 가름 — 표에 방법을 함께 적음.

### 43.3 계약 어긋남·미결(보고 — 계약을 고치지 않음)

① **types.toml 주석**(`rule_ref` 값 `srt-2` · `rule_version` 값 `qa-ans-2`): ⑧ 은 「구현 회차가 test-engineer 와 한 커밋으로」이나 이 역할은 types.toml 수정 금지 — 주석 두 줄을 contract-designer·test-engineer 몫으로 남김(record 문자열·닫힌 목록 변경 없음). ② **⑦ 문안 정렬**(리뷰 074132Z 조건 셋 — 결함 판정에 주장별 원문 대조·rationale_decisive 포함, 근거 확인 불가 팔별 분리 · R2 주 분모 = 답 줄 기록 전부 · R1 건수·분모 · R4 승무패·구간·보류 문턱 · 설정 대조 표·「생성 방식 전체의 효과」 문구 · M7 단위)은 도구에 먼저 넣었고 계약 문안은 다음 설계 회차 몫. ③ **리뷰 「대안 하나」(기존 srt-1 생성 장부를 srt-2 로 재판정)**: srt-1 run 은 덩이 파일을 커밋 때 지우고 산출에 생성 장부가 없어 불가 — 새 run 이 필요. ④ **qanswer 레시피 단계 없음**(주석 초안 `qanswer_sft_pilot` 뿐) — qa-ans-2 는 도구·시험만, 배선은 그 단계가 실단계가 될 때. ⑤ mix 는 규칙 이름 `qa-ans-1`·`srt-1` 을 문자 그대로 대조하지 않음(grep — mix 는 `meta.qgen.verify.rule_ref = qv-1` 만 봄) — qa-ans-2 산출을 받을 때 막힘 없음.

### 43.4 v1 에서 가져온 것 · 버린 것

대응 모듈 없음(§37.4 와 같음 — v1 은 교사 생각 켬·생각 글 옮겨 담기가 없었음). 가져온 것은 사고 목록의 「숫자가 통과해도 눈으로」(srt-2 종단 산출의 기록·cand·hit·diag 를 직접 읽어 A′ 만 남는지 확인)와 「없음은 0 이 아니다」(diag 분모 칸 · cand text null).

## 44. 구현 기록 R-qg-serve — 서빙 손잡이(§35.33 ②) · 서빙 소표본 벤치 배선(④ — 31B 만)(2026-12-05 — tool-builder · 계약 §35.33 ②④ · 장부 D2-1232·1237·1241·1242·1246·1256 · 계약 본문은 바꾸지 않음 — 어긋남은 44.3)

범위: 사람 결정 D2-1246 으로 ⑤⑥(생성 방식 변경 · 방식 비교)은 하지 않음 · 검증 끝점의 Vertex 이전(D2-1243)으로 gpt-oss 지역 벤치(`qverify_bench_serve_*` · `verify_concurrency`)도 하지 않음 · 31B 는 로컬 GPU 8장(D2-1256).

### 44.1 무엇을 어디에 두었나

- **params.py** — `QgenParams` 선택 칸 여덟 `engine_fill`(static | continuous) · `engine_tp`(1 | 2) · `engine_mem_util`(0.5~0.98) · `engine_prefix_cache` · `engine_max_batched_tokens` · `engine_batch_invariant` · `group_rule`(even | fixed) · `group_requests` — 상수 `SERVE_PARAMS` 를 `NULL_DROP_PARAMS` 에 더해 **null 이면 resolved params 본문에서 빠짐**(판 1·2·3 바이트 그대로). `serve_init()` = 엔진 init 요청의 서빙 칸(준 것만 · 하나라도 주면 `metrics` 켬 · 아무것도 없으면 None → init 요청 글 그대로). 합집합 모델에도 같은 칸(`engine_max_model_len` 앞 — RG-ctx 시험). 다른 명령(qanswer · selfrw · selfgen · qverify)은 `params.command_fit` 로 거부.
- **qgrun.py** — `serve_findings`(fixed ⇔ `group_requests` · `engine_max_batched_tokens` ≥ batch — params.schema) · `env_findings`(`engine_tp` × `num_engines` > 보이는 장이면 env.gpu · 장당 메모리 요구 ÷ tp) · `engine_slots`(엔진 자리 = 보이는 장을 tp 개씩 묶음 · 엔진 수 = max(1, min(num_engines, 장 ÷ tp)) · tp 1 은 지금 규칙) · `slices`(채움 방식 — static = batch 개씩 · continuous = 덩이의 탐욕·표집 요청을 각각 호출 한 번) · `group_fixed`·`groups_of`(fixed = (청크 id, 요청 id) 코드포인트 순으로 R 개씩) · `work` 시작에 `engine_prefix_cache` 면 접두 캐시 비움(실패 = run 실패) · `run_phase` 단계 셈 · measure **`respgen.qgen.timing`** · **부분 산출 자리에 산출 이름 칸**(`_partial/<열쇠>/<산출 이름>/qgen/<단계>` — 44.2 ④).
- **engines/vllm.py** — `serve_kwargs`(텐서 병렬 · 접두 캐시는 늘 칸 — 주지 않으면 1 · 끔 · 메모리 사용률 · chunked prefill 예산은 준 것만 · `metrics` 면 `disable_log_stats=False`) · `serve_llm`(손잡이 준 run 만 이 부름) · `batch_invariant_env`(false 면 `VLLM_BATCH_INVARIANT=0`, 아니면 지금처럼 setdefault 1) · 작업 프로세스 op `reset_prefix_cache`(vLLM 이 거짓을 돌려주면 오류) · `preemptions`(지표 `vllm:num_preemptions` 합 — 지표 끈 엔진은 None). **손잡이 없는 run 의 `vllm.LLM(...)` 부름 글은 한 글자도 바꾸지 않음**(RG-ctx 시험이 소스 글로 잼).
- **engines/fake.py** — `serve` 받기 · `reset_prefix_cache` 셈 · 손잡이 `*prefix_reset_fail`(별표 손잡이 — 판 문자열 밖) · `preemptions` = None(0 아님).
- **qgcompare.py** — `bytes_equal{equal, files, differ, first_call{id, kind, unit, fields}}`(내용 파일 `qgen.json`·`facts/`·`candidates/`·`calls/` sha256 · 처음 갈린 호출은 id 순 · 글은 내지 않음 — 칸 이름만) · `--bytes` 면 끝 코드 0 에 바이트 같음까지 요구(§35.33 ③ ②).
- **tool.toml** — `[parameters]` 생성물(`toolspec --write`) · measure `respgen.qgen.timing` 줄 · `meaning.py` 사본(`--sync-copies`) · `[compat]` 은 그대로(골든이 증거 — 44.5).
- **레시피** — 실단계 `qgen_bench_serve`(run 여덟 `s0_1 · s0_2 · s1_1 · s1_2 · s2a_1 · s2a_2 · s2_1 · s2_2` · 확인 표본 청크 · `qgen_cpt_confirm` 과 같은 판 2 배선 + `num_engines`·`batch`·`engine_fill`·`engine_tp` 만 `qa.gen.bench.<팔>`) · 설정 실키 `qa.gen.bench`(config/qgen.yaml) · research 흐름 등록. 옛 주석 초안은 「옮김」 표시와 함께 남김.
- **시험** — `tests/test_qg_serve.py`(구현자 최소 13 — 44.5).

### 44.2 설계 범위 안의 결정(장부 기록 요청)

① **fixed 덩이에서도 `num_engines` 는 본문·도구 열쇠에 남김** — 리뷰 080207Z ①(조율자 지시): 엔진 수를 열쇠에서 빼려면 실엔진 1 대 2 이상 바이트 같음 증명이 필요한데 이 회차는 GPU 금지. 가짜 엔진에서는 fixed 1 대 4 의 내용 파일·덩이 구성(단계별 덩이 수)이 같고 본문 차이는 `num_engines` 한 칸뿐(시험). 실엔진 증명 뒤 빼는 것은 다음 회차(빼면 fixed run 의 content_id 가 바뀜 — 그 run 이 생기기 전에).
② **벤치 팔 넷** — 계약 ④ 의 S0·S1·S2 에 리뷰 080207Z ⑤(묶음 성적 대 개별 효과)로 **S2a = 연속 채움 · 동시 32 · 장 둘** 을 더함. run id `<팔>_1`·`<팔>_2`(산출 이름 `qgen-bench-<팔>-<번호>-cands`). 장 수 = 1·1·2·2 × 두 번 = 12 → 장 8 동시로 두 차례(조율자 명령 목록 참고).
③ **기준 S0 도 손잡이를 명시**(`engine_fill: static` · `engine_tp: 1`) — 손잡이를 하나라도 준 run 만 엔진 지표(선점 수)를 켜므로 네 팔이 같은 조건으로 선점 수를 냄. S0 의 생성 경로는 지금과 같고(정적 조각 · 텐서 병렬 1 · 접두 캐시 끔 · 배치 불변 켬) 달라지는 것은 지표 켬(`disable_log_stats=False`)뿐 — 지표는 출력에 닿지 않는다고 보지만 **S0 대 확인 run 의 바이트 대조는 하지 않음**(엔진 수 8 대 1 이라 원래 대조 대상 아님 — §35.33 ③ ⑥).
④ **부분 산출 자리에 산출 이름 칸** — 재현 실측(§35.33 ③ ②)은 설정이 같고 run id 만 다른 두 run 을 동시에 돌리는데 run id 는 도구 열쇠에 없어 두 run 의 도구 열쇠가 같음 → 지금 자리(`_partial/<열쇠>/qgen`)면 늦은 run 이 앞 run 의 덩이를 「이어 받아」 재현이 거저 같게 나오고, 먼저 끝난 run 이 남의 부분 산출을 지움. 산출 이름(레시피 run 마다 다름)을 자리에 넣어 막음 — 같은 이름 재실행의 이어 받기는 그대로. 내용 바이트와 무관(지금 남은 qgen 부분 산출 없음 ㉠ `output/_partial/*/qgen` 0). 음성 대조: 이름 칸을 빼면 시험이 잡음.
⑤ fixed 정렬 = (청크 id, 요청 id) 코드포인트 순(계약 글자 그대로 — even 의 「같은 청크 안 = 들어온 순서」와 다름).
⑥ `engine_prefix_cache: false` · `engine_batch_invariant: true`(지금과 같은 동작의 명시)도 받음 — 본문에 들어 열쇠만 바뀜.
⑦ `engine_max_batched_tokens` < batch 거부(걸음마다 자리 하나에 토큰 하나도 못 줌).
⑧ measure `respgen.qgen.timing` 은 계약 칸의 상위 집합 — 더한 칸 `phases.<단계>.groups_resumed` · `engine_calls`(채움 규칙으로 센 엔진 호출 수) · `prefix_resets` · `engine.max_batched_tokens · group_rule · group_requests · num_engines · engines_started`. 손잡이를 주지 않은 run 에도 냄(null·기본값 — measures 는 content_id 밖).
⑨ measure `respgen.qgen.cost.own.gpu_seconds` 는 텐서 병렬이면 × `engine_tp`(장 초 — 벤치 지표 ⓐ 「31B GPU 초 / 입력 청크」가 장 둘 팔에서 절반으로 잡히지 않게) · 주지 않으면 × 1(지금 값 그대로).

### 44.3 계약 어긋남 · 미결(보고 — 계약을 고치지 않음)

① 계약 ② 표 「엔진 수 — fixed: 본문에서 빠짐」 · ③ ⑤ ⓑ 「fixed 엔진 1 대 4 content_id 같음」 · ⓒ 음성 대조 ↔ 구현: 44.2 ① 대로 남김(content_id 다름 · 내용 파일 같음). 계약 문안 보정 필요.
② 계약 ② 의 `verify_concurrency`(qverify) · `engine_kv_dtype` 은 구현하지 않음(지역 gpt-oss 벤치 없음 · KV 자료형은 「선언만 · 벤치 밖」). 계약 표·레시피 주석에는 남아 있음.
③ 계약 ④ 「1차 팔 셋 × 두 번 = 8 장 동시」 ↔ 팔 넷 · 장 12(44.2 ②).
④ 계약 ③ ② 는 「run id 만 다른 두 run」이 도구 수준에서 독립이라고 전제 — 부분 산출 공유 결함(44.2 ④)을 계약에 적어 둘 것.
⑤ 계약 ⑧ 의 `runcost.py` 「단계별 시간 칸」은 measure `respgen.qgen.timing` 으로 대신(실행 기록 비용 줄은 그대로).
⑥ types.toml 은 불변(이번 범위에 새 기록 값 없음 — ⑤ 의 `off`·`budget_closed` 가 빠짐).
⑦ 기존 실패 `test_engine_context_contract.py::test_local_teacher_wiring` — HEAD 에서도 실패(`pick5_think31b_split` 배선 뒤 소비 목록 미갱신). 이번 벤치 run 여덟도 같은 잎 `sft.selfrw.teacher_max_model_len` 을 읽어 목록이 늘어남 → test-engineer 갱신.
⑧ GPU 없이 확인하지 못한 것: 텐서 병렬 2 + 배치 불변 모드 + 루프백만 있는 네트워크 이름공간(`unshare -rn`)에서의 31B 기동 · 접두 캐시 비움의 실제 반환값 · 선점 지표 이름(`vllm:num_preemptions` — 설치된 vLLM 0.28 소스에서 이름과 EngineArgs 인자 이름만 확인). 벤치 첫 run 이 실패하면 그 엔진 로그로 고침.

### 44.4 v1 에서 가져온 것 · 버린 것

- 가져온 것: v1 `pipeline/stages/s03_augment/_s03lib/serving.py` 주석 — vLLM 0.28 은 접두 캐시가 **기본으로 켜져 있고** 캐시가 찬 뒤의 계산 경로가 같은 입력에 다른 바이트를 낼 수 있음 → 우리는 끔을 기본으로 두고, 켤 때는 덩이 시작마다 비움(엔진 상태가 덩이 밖으로 새지 않게). v1 `tools/tp_divergence.py` — 「TP 는 리덕션 순서를 바꿔 생성 바이트를 바꾼다」(v1 D-0276) → 텐서 병렬은 열쇠 안 · 재현은 같은 TP 끼리만 약속.
- 버린 것: v1 의 서버 기동 깃발을 실행 중인 서버에서 그대로 따오는 방식(`--mirror-running`) — 우리는 오프라인 엔진 인자를 파라미터·설정 잎으로만.

### 44.5 증거(이 회차가 잰 것 ㉠)

- 판 1(`qg_compat_golden.py --insp`) · 판 2(`--v2`) · 판 3(같은 꼴의 판 3 흐름 — scratch 대조 스크립트) content_id: 직전 HEAD `git archive` 소스와 새 소스가 같음. 손잡이(`engine_fill: continuous`)를 준 판 3 run 은 content_id 가 갈리고 내용 파일은 같음(가짜 엔진 — 음성 대조).
- 가짜 엔진 종단: 연속 채움 대 정적 — 내용 파일 같음 · 본문 차이 `engine_fill` 한 칸 · 엔진 호출 수 줄어듦 / fixed 1 대 4 — 내용 파일·덩이 수 같음(even 1 대 4 는 덩이 수가 다름 — 음성 대조) / 접두 캐시 비움 = 실행한 덩이 수 · 비움 실패 → run 실패 / 연속 채움 죽였다 재개 = 한 번에 돈 것과 같은 content_id / 같은 열쇠 · 다른 이름 run 은 부분 산출을 나누지 않음.
- 음성 대조(사본 소스): 부분 산출 이름 칸 빼기 · 덩이 시작 캐시 비움 빼기 · 연속 채움 끄기 — 각각 해당 시험이 실패.
- `pmodel status` 전후: 낡음 45 → 45(모두 다른 도구 — 이전부터) · respgen 단계 run 상태 변화 0 · 새 단계 `qgen_bench_serve` run 여덟 「실행 가능」.

## 45. 구현 기록 R-qv3 — 판정 필터 강화 `qv-3` · 심은 결함 `plant-1` · 판정 판 3 `qg-insp-3` · 새 명령 `insp-tally`(2026-12-05 — tool-builder · 계약 §35.36(+§35.11·12·16·26) · 장부 D2-1276(승격 기준 (나)) · D2-1279 · D2-1280(리뷰 101120Z 조건 다섯) · 계약 본문은 바꾸지 않음 — 어긋남은 45.3)

범위: 사람 값 Q2-295~298 은 미결 — 값은 파라미터 자리(기본 null)로만 두고, null 이면 그 값이 필요한 판정(등급·shortfall·경보·심기)은 하지 않거나 시작 전 검사가 막음. 레시피 단계·설정 실키(`qa.gen.filter` · `qa.gen.inspect.mass`)는 배선 회차(contract-designer) 몫.

### 45.1 무엇을 어디에 두었나

- **params.py** — `QverifyParams.verify_rule` 에 `qv-3`(판 2 전부 + 판 3 — `v2` 는 「판 2 이상」) · 선택 칸 `plant_rule`(plant-1) · `plant_per_kind`(Q2-296) · `filter_table{name, report_only[], votes_drop_at_k}`(권한 표 판 하나 — config `qa.gen.filter.tables.<판>` + 이름) · `votes_m`(1~5) · `InspectSheetParams.axes_rule` 에 `qg-insp-3` + `compare_report`(1~2) · `InspectImportParams` 에 `sensitivity_min`(Q2-296) · `filter_targets{cpt|sft|rl: {residual_max}}`(〔QG-wire3 정렬 — 감사 D2-1290〕 QF4 — 처음 구현한 `{precision_min, recall_min}` 은 사람 결정 D2-1283 ① 반영으로 §45.6 ① 꼴로 바뀜 · 값 config `qa.gen.filter.targets`) · 새 `InspTallyParams`. 판 3 칸은 `QV3_PARAMS` 로 `NULL_DROP_PARAMS` 에 더해 **null 이면 본문에서 빠짐**(판 1·2 run 열쇠·바이트 그대로).
- **qvprompt.py** — 판 3 호출 넷 `PROMPTS_V3`·`SCHEMAS_V3`(인용·닫힌 값만 — 라벨 칸 없음) · `PACK_V3`(판 1 이름·스키마 + 판 3 넷 — 판 1 호출의 요청 몸통은 바이트 그대로) · `pack_sha256_v3`(머리 `judge_pack.prompts_sha256`). 판 1 묶음(`QV_PROMPT_V1` sha)은 손대지 않음.
- **qvaxes.py(새)** — 판 3 축 넷의 코드 판정(인용 대조 → 결함 신호 · 해당 없음 · 결측 `quote`) · `QV_MODALITY_CLASS_V1`(금지 → 의무 → 재량 → 가능 순 정규식) · `PROMOTABLE_V3`(탈락 권한을 줄 수 있는 검사 → 처분 사유).
- **qvplant.py(새)** — `QV_PLANT_V1`(종류 → 판정자 축 · 코드 검사 · 용도) · `QV_MODALITY_SWAP_V1` · `make_copy`·`draw`(sha256("plant:<seed>:<id>") 순 · 종류마다 앞 `per_kind`) · `code_checks`(코드 행 ⓐ — 45.2 ⑧).
- **qvrun.py** — 판 3 갈래: 축 자리 `a.<축>`·`a.<축>~j`(반복 판정) · `decide_axes_v3`(꼬리표 `votes{m, k, missing}` · 권한 표 판의 보고만 밖이면 첫 호출(또는 `votes_drop_at_k`)로 탈락) · `note_checks` · `counterfactuals`(45.2 ②) · 심은 사본(`B.plants` — 같은 단계 호출 · 거름·기록·처분 줄·셈 밖) · 처분 줄 `checks`·`votes`·`cf` · 머리 `judge_pack` · 보고 `planted`·`judge_pack` · measure `respgen.qverify.votes`·`respgen.qverify.planted`·`judge.axis_v3` · 사후 검사 `qv.plant_isolated`(주 산출 — 다시 지은 사본 id·(사용자 턴, 답) 짝과 기록 대조 · 보고 — 사본 id ∩ 기록·처분 줄 = ∅) · 보고의 판 3 처분 줄·planted·judge_pack 을 부모 장부로 다시 지어 바이트 대조(`report.ledger_matches_records`). 거름 대조(지문·차단·대조 글)는 같은 Builder 안에서 한 번만 셈(반사실 거름 반복 — 결과 바이트 그대로).
- **qarun.py** — 읽기 전용 `replay`(끝난 qanswer 산출의 장부로 같은 조립 다시 돌림) · `first_responses`(1차 응답 전체 — 경로 accepted · gen_failed · claim_failed · claim_missing · 원인 · 판정자에게 보일 응답 글). qanswer 산출 바이트는 바뀌지 않음.
- **insp3.py(새)** — 판 3 시트(판 2 층 전부 + ⓡb · 짝 대조 층 x · 심은 사본 · 기반 층 s) · 지시서 판 3 축(`AXIS_TEXT_V3` — SFT·RL `easy_risk`·`distractor_valid` 보강 두 줄 · 풀이 축 `fact_error`·`unsupported_assertion`) · 반입 지표 `filter_quality`·`by_check`·`sensitivity`·`grade`·`change`·`qanswer_filter`. 판 1(`insp.py`)·판 2(`insp2.py`)는 손대지 않음.
- **insprun.py** — `compare_report` 읽기·`inputs.compare_same_cands` · 응답 장부 다시 돌리기 확인 `inputs.answers_replay` · `v3_inputs`(사실·청크 줄 · 처분 줄 · 1차 응답 · 머리 `verify_pack`·`endpoint_model`·`authority`) · `sheet_hidden`(반입이 시트를 입력에서 다시 지어 사본 숨긴 번호를 앎 — 산출에 쓰지 않음) · 판 3 모양 검사.
- **insptally.py(새)** + cli·checks·typechecks 배선 — 명령 `insp-tally`(45.2 ⑮).
- **tool.toml** — `commands` 에 `insp-tally` · 소비 `compare_report`(qgen_report · inspect-sheet · many) · `inspections`(qgen_inspection · insp-tally · many) · 산출 `qgen_insp_tally`(insp_tally — `tally.shape`·`tally.recheck`) · qverify·qv_report postcheck 에 `qv.plant_isolated` · `check_prefixes` 에 `tally` · measure 셋 · `[parameters]` 생성물 · `meaning.py` 사본.
- **types.toml** — 새 타입 `qgen_insp_tally` · `qgen_report`(qv-3 처분 줄·머리) · `qgen_inspect_sheet`(qg-insp-3 열쇠·층) · `qgen_inspection`(qg-insp-3 칸·grade 닫힌 값 셋) **주석만** — record 문자열·checks·requires 이름 불변(판 1·2 산출 꼴 그대로).
- **시험** — `tests/test_qv3.py`(구현자 최소 6) · `tests/qverify_fx.py` 가짜 끝점에 판 3 호출 넷(기본 = 신호 없음 · `yes` · `badquote` · 구조 출력 dict 그대로) — 정본 시험은 test-engineer.

### 45.2 설계 범위 안의 결정(장부 기록 요청)

① **qanswer 탈락 응답 글은 qa_report 가 아니라 응답 산출 장부에서 다시 읽음** — 계약 ⑤ ② 는 「qa_report 에 남김」이나, 1차 응답 글(31B 생성 줄 `raw`)과 문장별 주장 대조 라벨(gpt-oss 줄)은 이미 `qgen_sft_jsonl` 의 `calls` 에 있음. qa_report 는 「글 없음」 타입이고 넓히면 qanswer 판 1·2 바이트가 바뀜 → 시트가 `qarun.replay` 로 장부를 다시 돌려 읽음(45.3 ②).
② **반사실 처분(리뷰 101120Z ①)** — 변형 = 권한 표의 보고만 검사마다 첫 호출 · `m > 1` 이면 `<검사>@k>=<t>`(t = 1..m). 검증 처분이 통과인 문항에 그 검사의 탈락 권한을 주고(결측이면 verify_missing) **거름(차단·용도 간 겹침·근접 중복·문서 간·자리 고르기)까지 다시 돌린 최종 처분**을 셈 — 실제와 다른 문항만 `cf{변형: {status, reason?}}`(reason = 검사 이름 — 닫힌 목록 밖 칸). 자리 고르기로 다른 후보가 살아나는 「새 통과」도 드러남. 축 하나씩 승격 = 권한 표 새 판(새 이름)에서 그 검사 하나만 report_only 에서 뺌.
③ 반복 판정 씨앗 = `seeds[0] + 100 × (j − 1) + 1000 × (시도 − 1)`(결측 다시 보내기 걸음 1000 과 겹치지 않음 · m ≤ 5) · 온도는 `verify.temperature`(설정 1.0) 그대로.
④ 출처 특정 호출의 근거 칸 = 원문 + 「[문서 정보]」(src-mark-1 표지 글 — 사건번호·법령 이름 등 원문 밖 메타). `qg.source_specific = pass` 문항은 처분 줄 checks = skip(호출 결과는 꼬리표에만). 질문 결정성은 답이 글자·참거짓인 꼴(4지·진술)에서 해당 없음(코드가 다른 답 구절을 정답 구간과 맞댈 수 없음).
⑤ 판 3 처분 줄 checks 값 — 결측·해당 없음 = skip(계약 닫힌 값 pass | fail | skip 안).
⑥ 판 3 검증 기록 `meta.qgen.verify.axes` — 판 1·2 칸 이름 그대로(scope_narrow·modality_same = null — 부르지 않음 · general_knowledge = 값) · `rule_ref = qv-1` 유지(하류 요구 qgv.verified). 새 축 결과는 보고(처분 줄)에만.
⑦ **승격 가능 검사 = 범위 scope_terms → 사유 scope_narrow · 양태 modality_quote → modality_changed · 일반 지식 → not_general** — 출처 특정·질문 결정성은 닫힌 목록 qv_drop_reason 에 사유가 없어 권한 표에서 보고만으로만 받음(시작 전 검사 params.filter_table — 45.3 ⑥).
⑧ 심은 사본 코드 행 — 후보 칸에서 qgen 검사 넷을 다시 셈하되 **같은 셈이 기반 후보에서 qgen 기록값을 그대로 낼 때만** 사본 값을 씀(아니면 skip — 후보 칸만으로 qgen 의 보기 칸을 다 복원하지 못하는 꼴 · measure code_skipped 로 셈). 판 2 후보는 qg.source_specific = skip.
⑨ 사본 짓기 — 범위 확대 = 계획 scope 문구가 질문에 있으면 지움(ox_pair 제외) · 양태 바꿈 = 질문(없으면 4지 정답 보기)의 첫 양태 어미를 짝 표로 · 값 바꿈 = 정답(4지는 정답 보기 · 참 진술은 진술 안 앵커)의 첫 수를 다음 수로(다른 보기와 같으면 그 다음) · 근거 밖 정답 = 원문에 없는 다음 수 · 출처 지움 = 표지 글·사건번호·법원·제목·이름을 질문에서 지움 · 거짓 진술·ox_a·ox_pair 의 값 바꿈과 바꿀 자리 없는 기반은 건너뜀. 기반 = 이 run 이 검증하는 후보(표본이면 고른 것).
⑩ **시트의 사본 맹검** — 사본은 key.json 에도 없고 sheet.json 항목은 판 3 에서 `{insp_id, kind}` 만(층은 key.json) · `planted_commit` 만 · 사본은 반복 판독 밖(자기 일치는 자연 문항만) · 기반이 다른 층 표본에 없으면 층 `s|extra`(혼동행렬 밖)로 더해 독립 판독 · 같은 세션이면 다음 세션 문항과 맞바꿈(못 하면 반입이 「독립 아님」으로 셈 — 유효 분모 밖).
⑪ 반입은 사본 숨긴 번호를 **시트를 그 입력에서 다시 지어** 앎(`sheet_hidden` — 다시 지은 시트가 산출과 바이트 같아야 · 아니면 insp.sheet_rebuild 로 시작 전 거부). 따라서 inspect-import 도 시트 입력(검증 산출·보고·후보·청크·지문 목록)이 출력 루트에 있어야 함.
⑫ **짝 대조** — 변형 = actual(신규판 실제 처분) · 처분 줄 cf 의 첫 호출 변형(@k 는 시트에서 뽑지 않음 — 꼬리표 곡선은 층 ⓐⓑ 자연 표본으로) · rerun(기존판 × 기존판 반복). 대상 = 세 보고 모두에 있는 처분 줄(차단·대조 불가 사유 · 지문 적중 · 근거 적중 빼고). 칸 가중 = 칸 모집단 ÷ 판정된 수 · 부트스트랩 1,000 번 칸 안 복원 추출(씨앗 `qg-insp-3:boot:<insp_seed>:<변형>`) · 2.5·97.5 백분위 · 「잡음 폭 밖」 = 변형의 차이 구간과 rerun 의 차이 구간이 겹치지 않음 · 채택 조건 넷의 넷째는 출고 정밀도(valid_view.precision)의 잡음 폭 밖 · 새 통과가 0 이면 셋째 조건은 해당 없음(참).
⑬ 응답 결함(⑤) = 풀이 세션 판정 축 가운데 하나라도 fail(문항 합격과 같은 규칙) · 거름 전 = 1차 채택(teacher_correct — 층 r) + 1차 생성 판정 탈락 + 1차 주장 대조 탈락(층 rb) · 주장 대조 결측은 뺌 · 거름 효과는 같은 1차 응답 모집단 안에서만.
⑭ (〔QG-wire3 정렬 — 감사 D2-1290〕 QF3 — **§45.6 ② 가 대신함**: 등급 = 민감도만 · 자기 일치는 승격 제안 조건(⑮)으로만 · 아래는 첫 구현 문안 — 역사) 등급 — 사본 없음 · 유효 분모 0 · 하한 null · 자기 일치 미측정 = UNDECIDED · 자기 일치 축별 ≥ 0.80 그리고 탐지율 ≥ 하한 = MEASURED · 그 밖 LOW(사유 칸 grade_why).
⑮ **insp-tally** — 묶음 열쇠 = 용도 | 검증 규칙 판 | 권한 표 판 이름 | 끝점 모델(판·끝점이 바뀐 반입은 다른 묶음 · 변경점 칸) · 층 가중 네 칸을 그대로 더함 · 제안: 적중 < 20 · 축 자기 일치 < 0.80 · 탐지율 하한 미달·미정이면 insufficient · 보고만 검사는 탐지 정밀도 ≥ 0.5 **그리고 같은 묶음에 그 검사 변형의 짝 대조 채택(adopt.ok)이 있는 반입**이 있어야 promote(없으면 insufficient) · 탈락 권한 검사는 정밀도 < 0.5 면 demote. qg.* 권한은 qgen 머리 checks_report_only(그 밖 = drop 으로 적음 — 경로별 권한 qg.source_attributed 는 근사).
   〔D2-1291 회차 정렬 — 감사 QF1·QF13〕 묶음 열쇠는 **용도 | 검증 규칙 판 | 권한 표 판 | 끝점 모델 | 판정 모델 | 판정자 지시서 sha 앞 12**(반입 judge.instructions — 지시서를 남기지 않은 반입은 「-」) · `PROMOTABLE_V3` 밖 보고만 축(출처 특정 · 질문 결정성)은 승격 제안 대신 `insufficient`(사유 「탈락 사유 닫힌 목록에 자리 없음 — 계약 보완 전」 · 사유 등재는 다음 계약 회차 D2-1290 ④).
⑯ by_check 의 「걸림」 = 그 검사 fail(권한 탈락·보고만 적중 둘 다 — 계약 ② 2) · 층 ⓐⓑⓒ 첫 판독 · 판 1·2 검증 run 이 대상이면 검증자 표지(blind·uniqueness·scope_narrow·modality_same)로 대신.

### 45.3 계약 어긋남 · 미결(보고 — 계약을 고치지 않음)

① **qg-tally 칸(⑦ ④ · ⑧ 3 끝)** — 명령 `qg-tally` 가 아직 없음(R-qg-mass-b 미구현 — recipe 주석만). 이번 회차에 칸을 더할 곳이 없음 → R-qg-mass-b 와 함께(판정자 추정 유효 채택 수는 insp-tally 산출을 선택 입력으로).
② 45.2 ① — 계약 ⑤ ② · ⑧ 4 「qa_report 에 탈락 응답 글·문장별 라벨」 문안을 「qgen_sft_jsonl 장부(calls)에서 다시 읽음」으로 정렬 요청.
③ `claim_fail = drop | rewrite_report`(⑧ 4)는 Q2-298 이 보고만 경로를 고를 때의 조건부 문안이라 구현하지 않음(지금 규칙 = drop 그대로).
④ 계약 ④ 의 꼬리표 규칙 이름 `qv-vote-1` 이 판 1 teacher_vote 규칙(§35.17 ③ `VOTE_RULE`)과 겹침 → `qv-vote-tag-1` 로 둠 · 반사실 처분 규칙 `qv-cf-1`(계약에 이름 없음).
⑤ types·계약 ⑧ 7 ② 「qgen_inspection · qgen_insp_tally 는 소비 역할 없음」 ↔ insp-tally 가 qgen_inspection 을 소비(개발 진단 — 운영 경로 아님) — 문안 정렬 요청.
⑥ 출처 특정·질문 결정성을 승격하려면 qv_drop_reason 에 사유 이름(예 `source_unidentifiable` · `question_indeterminate`)을 더하는 계약·types 회차가 먼저 — **다음 계약 회차 항목(D2-1290 ④ · 감사 QF8)** · 그동안 권한 표 t1 은 둘을 보고만으로 둠(config `qa.gen.filter.tables.t1`).
⑦ 레시피 단계(`qverify_cpt_qty_rerun` · `qverify_cpt_qty_qv3` · 시트·반입 qg-insp-3 · insp-tally)와 설정 덩이 `qa.gen.filter`·`qa.gen.inspect.mass` 는 배선 회차(contract-designer) — 〔QG-wire3 정렬 — 감사 D2-1290〕 **배선함(§35.37 ②③)**. `filter_table` 은 판 이름과 표를 함께 받는 꼴이라 레시피가 `{name: t1, **qa.gen.filter.tables.t1}` 를 넘겨야 함.
⑧ 계약 ⑦ ③(학습 효과 보고에 출고 정밀도 칸)은 이 회차 목록 밖 — 학습 효과 판정 도구 쪽.
⑨ 감사자 행 ⓓ(35.16 D 층 — 같은 사본을 감사 표본에 섞음)은 data-engineer 감사 절차(조율자) — 반입 sensitivity.rows.auditors 는 null + 까닭.
⑩ **남는 맹검 위험** — key.json 의 층 `s|extra` 는 「사본의 기반이 있음」을 드러냄(어느 것이 사본인지는 아님) · sheet.json `planted_commit` 은 사본이 있음을 드러냄 · 판정자가 지시서 밖 파일을 읽지 않는 규율(지시서 규칙 1 · inspector.md)에 기댐.
⑪ 지시서 판 3 두 줄(③ SFT·RL 보강)은 이 도구의 `AXIS_TEXT_V3` 에 넣음 — `.claude/agents/inspector.md` 정렬은 조율자 몫(⑪ 조율자 몫 그대로).
⑫ 계약 ④ ④ 「추론 토큰 칸이 0 — 출력에 들었는지 구현 회차가 확인」 ㉠: 확인 검증 산출 `respgen/qgen-cpt-confirm.gpt-oss-120b/352a90f0a4bd` 장부 488 줄 모두 `reasoning_tokens = 0` · 추론 글은 모두 있음 · 본문 45~103 자 대비 `completion_tokens` 270~728(중앙 355) — **추론 토큰은 출력 토큰에 들어 있고 끝점이 세부 칸만 0 으로 줌**(출력 토큰 어림은 그대로 맞음).
⑬ 〔QG-wire3 정렬 — 감사 D2-1290〕 QF3 — 판정자 등급 규칙이 세 곳에서 달랐음: 계약 §35.36.6 ⑥ · 이 기록 45.2 ⑭(자기 일치 축별 ≥ 0.80 포함) ↔ 45.6 ② · `insp3.grade_of`(민감도만). 조율자 확정 = **민감도만**(D2-1283 ②) — 앞 둘에 「§45.6 ② 가 대신함」 표시.
⑭ 〔QG-wire3 정렬 — 감사 D2-1290〕 QF11 — 사후 검사 `qv.plant_isolated` 를 mix 의 qgen 입력 요구(types `requires`)로 올릴지는 답 없음 — 제안: 올리지 않음(생산자 자기 검사로 충분 · 올리면 types `requires` 와 qverify postcheck 같은 이름을 한 커밋에 — §35.36.8 7 ②) · 다음 계약 회차에서 사람·조율자 확인.
⑮ 〔QG-wire3 정렬 — 감사 D2-1290〕 QF11 — `valid_view.shortfall`(§35.36.9 「S′ 계산법 바꿔 도입」)은 산출하지 않음 — 사람 결정 D2-1283 ① 이 재현율(잘못 버림) 목표를 두지 않아 분모가 없음 · 출고 재현율·잘못 버림 몫은 보고만. 계약 대응표의 그 행은 「목표가 생길 때까지 칸 없음」으로 읽음.

### 45.4 v1 에서 가져온 것 · 버린 것

- v1(`dsm/`)에는 판정 필터 정확도·심은 결함·짝 대조 장치가 없음(판정은 통과율만 셈) — 가져온 동작 없음. 가져온 교훈: v1 「숫자가 통과해도 끝이 아님」(검증 통과율을 품질로 보고하지 않음 — 이 회차 ① 1) · 「없음은 0 이 아님」(유효 분모 0 이면 rate·등급 null·UNDECIDED, 미측정 조건은 거짓이 아니라 null).
- police_bench 방식은 대응표 §35.36.9 그대로(이 저장소 밖 — 교훈 문서 ㉡).

### 45.5 증거(이 회차가 잰 것 ㉠)

- 바이트 불변(골든 — HEAD `git archive` 소스 대 새 소스, 같은 fixture): 판 1 qgen·qg_report·qverify·qv_report·qanswer·qa_report(`qg_compat_golden.py`) · 판 1 시트·반입(`--insp`) · 판 2 흐름(`--v2` — qg-gen-2 · qv-2 · qg-insp-2) · 판 3 생성 흐름(qg-gen-3 후보 → qv-2 → qg-insp-2 — scratch 에서 `golden_qg_v2` 의 gen_rule 만 바꿈) content_id **넷 모두 같음**(D2-1283·1285 반영 뒤 최종 소스로 다시 잼).
- 음성 대조: ① 사본 소스에서 판 3 칸 null 빼기(`QV3_PARAMS`)를 끊으면 판 1 골든의 qverify·qv_report·qanswer·qa_report(CPT·SFT) content_id 가 갈림(qgen 은 그대로) ② 사본 소스에서 심은 사본 하나를 기록에 섞으면 `qv.plant_isolated` 로 실패(+ key_recheck·ledger_closed·dedup_recheck) — 이때 기존 누출 대조 고리가 `cand_by_id[...]` 로 내부 오류를 내던 결함을 찾아 지킴(없는 후보는 건너뜀 — 출력 불변)을 더함.
- 시험: respgen 439 통과 · 2 건너뜀(기준선 HEAD 사본 430 · 2) — 새 `test_qv3.py` 9 · `test_qg_inspect.py` 의 「qgen_inspection 소비자 없음」 단언을 「respgen insp-tally 만 예외」로 최소 갱신(test-engineer 검토 요청).
- `pmodel status --json`: respgen 단계 낡음 0(끝남 18 · 결정 대기 2 · 실행 가능 1) · 전체 낡음 45(다른 도구 — 이전부터).
- 계약 시험 묶음(types.toml·tool.toml·respgen 을 읽는 pmodel-testing 22 파일 + pmodel-core): 4,460 통과 · 1 건너뜀. 빼고 돌린 `test_p1_screen_te.py` 의 화면 시험 둘(ux2·ux3)은 저장소 사본의 첫 `pmodel status` 가 300초를 넘어 실패 — HEAD `git archive` 사본에서도 같은 실패(기존 · 이 회차와 무관).
- 눈으로 본 것: 판 3 처분 줄(반사실 cf 는 보고만 축 신호가 난 문항에만 · 사유 = 검사 이름) · planted(종류 넷 · 코드 행 skip 은 판 2 후보의 출처 특정) · 시트(사본 숨긴 번호가 열쇠 밖 · 기반 독립 세션) · 반입(유효 분모 4 · 탐지 0 → 등급 경보) · SFT ⓡb(1차 생성 판정 탈락 no_answer_line 7 → 층 rb 표본 1).

### 45.6 사람 결정 D2-1283(Q2-295~298 확정) 반영 — 조율자 지시

- ① 남는 결함 경보선 → `filter_targets{cpt|sft|rl: {residual_max}}`(precision_min·recall_min 자리를 없앰 — 잘못 버림 목표 없음) · 반입 `filter_quality.alarm{residual_defect, residual_max, alarm}`(원천 층 가중 잔존 결함률 > 경보선) · insp-tally 묶음 `residual_alarm`·`alarm`. 출고 재현율·잘못 버림 몫·끝단 값·비용은 보고만.
- ② 생산 묶음 표본 → inspect-sheet 선택 칸 `mass{pass_per_source, vdrop_per_reason, gdrop_per_reason}`(qg-insp-3 만 — 고정 수 · 모집단이 작으면 전수 · 쌍 dedup 층은 검증 탈락 수 · 청크 층·같은 사실 쌍 층 없음) · 다시 판독 = repeat_share · 심은 결함 8 = `plant_per_kind` 2(용도마다 종류 넷 — 〔해석〕 「묶음당 8」을 종류 넷 × 2 로 읽음). 등급(`grade_of`) = 유효 분모 0·기준 없음 → UNDECIDED · 관측 탐지율 < 기준 → LOW(경보) · 단측 95% 정확 이항(Clopper-Pearson) 하한 ≥ 기준 → MEASURED(「기준 충족」) · 그 밖 UNDECIDED(누적 대기) · 분모 = 기반 독립 판독분만. insp-tally 는 같은 판정판 누적 하한으로 `sensitivity.grade` · 묶음별 경보 목록 `alarm_inspections`. 자기 일치 조건은 등급에서 빼고 권한 제안 조건(②⑥)에만 남김(사람 결정이 등급을 민감도로 정함).
- ③ 다수결 = 기본 단일 판정(`votes_drop_at_k` null) — 코드 변경 없음(설명 글만).
- ④ 틀린 주장 응답 = 버림(지금 규칙 그대로) · 첫 SFT 시범의 「다시 쓰기 보고 전용」 경로(`claim_fail = rewrite_report` — 주장 대조 뒤 31B 3차 생성 + 같은 주장 대조 + 같은 응답 전후 독립 판독)는 **이 회차에 구현하지 않음**(31B 생성 단계가 주장 대조 뒤에 한 번 더 필요 — 엔진 단계 설계 · 지시문 글이 계약에 없음) → 첫 SFT 시범 전 작은 회차로.
- 설정 값: 제 권한(레시피·config 수정 금지) 밖 — 넣을 잎은 회차 보고에 YAML 로 붙임(배선 회차가 「사람 결정 D2-1283」 표시와 함께 넣음 · 새 덩이라 끝난 단계 열쇠 불변).

### 45.7 판정 기준 선행 연구 검토(D2-1285) 반영 — 조율자 지시

- ① 첫 보고 표 `filter_quality.first_table{positive{defect_view, valid_view}, rows[{cell, meaning, sample, weighted}]}` — 네 칸 뜻·표본 값·원천 층 가중 값을 나란히(insp-tally 묶음에도).
- ② 판정자 편향 짝 — qverify 선택 칸 `bias_probe = swap-1`(qv-3 만): 4지 일반 후보의 첫 맹검을 보기 순서를 뒤집은 글로 같은 씨앗에 한 번 더(자리 `bx` · 단계 `bias`) → 머리·보고 `bias{n, flips, flip_share, by_length_bin{le_-5 | mid | ge_5}, by_gold_position}` · 처분에 쓰지 않음 · `judge_pack.bias_probe`. 같은 모델·씨앗 반복(꼬리표 votes · 이 짝)은 독립 감사자로 세지 않음(감사자 행은 sensitivity.rows.auditors 따로).
- ③ 주장 대조의 결정적 주장·예외 추출 누락 — 자리만 `qanswer_filter.decisive_claims{auditor_listed, extractor_hit, missed, status = not_run}`(감사 입력이 없음 — 다음 회차).
- ④ RL 운영 보상기 시험 칸 — 자리만 `reward_check{key_error, wrong_rewarded, equiv_rejected, swap_pairs, format_only_wrong, status = not_run}`(RL 반입만 — 보상 함수 사본이 생기는 RL 회차).

### 45.8 감사 후속 작은 회차 D2-1291(2026-12-05 — tool-builder · 커밋 b0279fc0 · 감사 D2-1290 QF1·QF6·QF13 · 배선 회차 QG-wire3 가 문안 정렬)

- **insp-tally 승격 제안 거르기(QF1)**: `PROMOTABLE_V3` 밖 보고만 축(출처 특정 · 질문 결정성)은 promote 대신 `insufficient` — qverify 시작 전 검사(`params.filter_table`)가 그 축에 탈락 권한을 거부하므로 실행 불가 제안을 내지 않음.
- **판정자 판(QF13)**: inspect-import 선택 파라미터 `judge_instructions{path, sha256}`(qg-insp-3 만) — 반입이 파일 바이트 sha 를 시작 전 대조(`insp.judge_instructions`) · `inspection.json judge.instructions` 에 남김(글은 옮기지 않음) · insp-tally 묶음 열쇠에 판정 모델 · 지시서 sha 앞 12(45.2 ⑮). 레시피 자리 = `inspect_import_cpt_qty`(설정 `qa.gen.inspect.cpt_qty.judge_instructions` — 조율자가 판정 시점 sha 로 맞춤). 실행기는 로컬(작업 폴더 = 저장소 뿌리)이라 `.claude/agents/inspector.md` 가 보임 — 원격(ssh) 실행기로 옮기면 원격 저장소 사본에 같은 파일이 있어야 함.
- **측정값 설명(QF6)** · `[compat]` ⑬ 줄 — 코드·tool.toml 쪽(이 문서는 가리킴만).
- 판 1·2 반입 바이트 불변(`judge_instructions` 는 판 3 만 · 주지 않으면 본문에서 빠짐).

## 46. 구현 기록 R-qg-mass-b — 양 지표 `cpt-len-1` · 새 명령 `qg-tally` · `qg-compare --agg` · 판 2 품질 표본 `quality_from`(2026-12-05 — tool-builder · 계약 §35.35 ③ ⑥ 5 · §35.36 ⑦ 4 · §35.37 ①④ · 장부 D2-1265·1271·1294·1296 · 설계 리뷰 135845Z ① · 계약 본문은 바꾸지 않음 — 어긋남은 46.3)

### 46.1 무엇을 어디에 두었나

- **`respgen.qverify.cpt_len`**(새 모듈 `qglen.py` · qverify `cpt_len_of`): `mode: cpt` run 만 · measure 만(내용 밖). 채택 기록을 mix `_qa_text`(span_sentence)와 같은 조각(물음 + 보기 줄 · 답 · 근거 문장)으로 나눠 학생 토크나이저(특수 토큰 없이)로 세고 꼬리표 상수를 더함. 다룬 청크 = 후보 머리 `chunk_status` − 부칙 · 보존 · prompt_too_long. 판 1 후보(머리에 `chunk_status` 없음)는 `status: not_computable`. 계약 칸에 `k_label_evidence`(「\n근거: 」 — 근거 조각이 있는 문항만) · `qa_tokens_no_evidence`(샤드끼리 더하려고) · `vs_plan.cap`·`basis` 를 더함.
- **`qg-tally`**(새 모듈 `qgtally.py` · 산출 새 타입 `qgen_tally` · 사후 검사 `tally.sums`(입력을 다시 읽어 같은 표 + 합계 = 샤드 줄 합) · `tally.partition`(scope all 만)): 입력 = `verified`(qgen_verified_jsonl 여럿 — cpt 만) · 제어 `list`(source_chunks) · 선택 `inspections`(qgen_inspection). 계보(검증 머리 `inputs` 의 cands · chunks — content_id 로 출력 루트에서 찾음)에서 후보 머리 · resolved params(서빙 손잡이) · 청크 줄 `select.shard` 를 읽음. 표 = 샤드 줄(생성 · 코드 통과 · 채택 · 판정자 추정 유효 채택 · 단가 · cpt_len · 변경점) · 합계(남은 청크 · 남은 일수 어림) · 원천별 · `noderiv{amount, coverage, diversity, quality, cause}`(문턱 = `ratio_band` 하나 · 나머지는 재료만).
- **`qg-compare --agg [--tol 0.15]`**(규칙 `qg-cmp-agg-1`): 통과 후보(`counts.kept`) · 남긴 사실(`counts.facts_kept`) · 계획 첫 호출 잘림 몫(호출 장부 `plan:…#1`)의 상대 차 |B − A| ÷ |A|(A = 기준) · 둘 다 0 → 0 · A 만 0 → 상대 차 null · 폭 밖 · 모르는 값 → unknown · 양쪽 고유 후보 수와 공통 후보 수(공통의 처분 차이는 같은 후보에 한정) · 꼴 분포(원천 × 꼴)는 보고만. **폭 밖 = 경보 칸 `alarm` 만 · 끝 코드 0**(사람 결정 D2-1296 — 실패·거부 아님) · 못 읽음 2.
- **inspect-sheet `quality_from: base`**(qg-insp-3 · compare_report 있음 · CPT · mass 없음 — 아니면 시작 전 거부 `params.quality_from`): 층 ⓠ(`q|<원천>`) = compare_report[0](기존판) 실제 채택 집합을 층 ⓐ 와 같은 규칙(같은 몫 · 같은 해시 순 `insp`)으로 뽑음 · 이미 다른 층 표본인 문항은 열쇠 줄에 표지 `quality` 만 더해 첫 판독을 재사용 · 빠진 것만 층 q 로 더함(혼동행렬 밖) · 청크 층 ⓚ 의 문항 = 같은 청크의 기존판 채택 문항. 반입은 `quality_base{strata, by_axis{sample, weighted}, q3_axes, unmapped{items, unmapped, share}}`(규칙 `qg-insp-q-1`) — 주지 않은 시트·반입은 바이트 그대로.

### 46.2 설계 범위 안의 결정(장부 기록 요청)

① cpt_len 은 계약대로 조각 합 어림 — 확인 run 실데이터에서 mix 렌더 글을 통째로 센 값보다 **2.4% 큼**(8,307 대 8,111 ㉠ — 조각 경계 토큰) ② `list` 칸 이름은 계약 역할 그대로(합집합 모델에서는 `Annotated` 기본값 — 내장 list 를 가리지 않게) ③ 유효 채택 수의 출고 정밀도 = 그 샤드를 대상으로 한 판 3 반입이 **하나일 때만**(1 − 잔존 결함률 · 가중) — 없거나 여럿이면 null(같은 판 누적은 insp-tally 몫이라 섞지 않음) ④ `inspections` 소비 블록을 `required = false` 로(qg-tally 에 선택 · insp-tally 필수는 파라미터 모델이 집행) ⑤ 남은 일수 = GPU 초 누계 ÷ 다룬 청크 × 남은 청크 ÷ (gpus × 86,400) — `gpus` 를 주지 않으면 null.

### 46.3 계약 어긋남 · 미결(보고 — 계약을 고치지 않음)

① §35.37 ③ 「ⓠ1~ⓠ3 은 이 시트의 층(ⓐ · ⓚ)으로 읽음」 ↔ 설계 리뷰 135845Z ① 대안 — `quality_from` 은 선택 파라미터로만 구현(기본은 지금 계약대로). 쓰려면 §35.37 ③ 문안과 설정 잎(`qa.gen.inspect.cpt_qty.quality_from: base`)·레시피 `inspect_sheet_cpt_qty` 배선이 필요(contract-designer). — 〔D2-1297 반영됨: §35.37 ③ 정렬 문단 · 설정 잎 · 레시피 배선 · `qg_tally_cpt_qty` 배선〕
② types `qgen_inspection` 「개발 진단 insp-tally 만」 ↔ §35.37 ④ 「qg-tally 가 반입(선택)을 받음」 — types 주석을 「insp-tally · qg-tally」로 고침(조율자 승인 범위).
③ §35.36 ⑦ 4 「판정자 추정 유효 채택 수는 insp-tally 산출을 선택 입력으로」 ↔ types `qgen_insp_tally` 「어떤 [[consumes]] 에도 두지 않음」 — insp_tally 입력은 두지 않고 샤드 반입에서만 셈(46.2 ③). 누적 값으로 채우려면 계약 정렬 필요.
④ 집계 폭 0.15 를 잘림 몫에 그대로 쓰면 벤치 S2 짝 자체가 경보 — `qgen-bench-s2-1` 대 `-2` ㉠: 통과 후보 129 대 126(0.023) · 남긴 사실 72 대 72(0) · **계획 첫 호출 잘림 11/21 대 8/21(상대 차 0.27)**. 몫 지표의 폭(절대 차 · 이항 잡음)은 사람 값.

### 46.4 v1 에서 가져온 것 · 버린 것

v1 에 대응 모듈 없음(생성 문답 양 · 샤드 집계는 v2 새 일) — 가져온 것 없음 · 교훈만: 결측은 0 이 아니라 null + 까닭(not_computable · judge_why) · 한글 집계는 Counter.

### 46.5 증거(㉠)

respgen 시험 전체(아래 회차 보고) · 골든 셋(기본 · --insp · --v2) HEAD c261500f 사본과 같음 + 음성 대조(quality_from null 빼기를 끊으면 insp_sheet · inspection 갈림) · 확인 run 실데이터 cpt_len: 다룬 21(보존 3 제외) · 비 0.356 · 근거 뺀 비 0.170 · 채택 0 청크 4 · 상한 닿음 13(계약 §35.35 ① 의 13 과 같음).

## 47. 구현 기록 R-vx — 검증 끝점 Vertex AI 인증 꼴 `gcp_service_account` · `qv-compare` · inspect-sheet `focus_ids`(2026-12-05 — tool-builder · 계약 §35.34 판 2 · generation-common §G5.5 · 장부 D2-1243·1250·1257·1258·1260·1261 · 계약 본문은 바꾸지 않음 — 어긋남은 47.3)

### 47.1 무엇을 어디에 두었나

- **`gcp_auth.py`**(respgen 에만 — 사본 없음): 자격 증명 검사 `load`(닫힌 사유 여덟 · 경로·내용은 메시지에 없음 · 원인 사슬 끊음) · 서명문(JWT — `google.auth.crypt.RSASigner` + `google.auth.jwt.encode`, 머리 `RS256`·`kid`, 본문 `iss`·`scope`·`aud = token_uri`·`iat`·`exp`) · 토큰 주소 전송(urllib · 프록시 무시 · 재지정 거부 · `TOKEN_URIS` 밖이면 보내지 않음 · 30초) · `TokenSource`(프로세스·자격 증명당 하나 · 잠금 안 한 번 발급 · 남은 수명 < `REFRESH_MARGIN_S` 300 이면 다음 요청 전 갱신 · 401 이면 그 토큰만 버림) · 토큰 응답 400·401·403 → `endpoint_token_failed`(사유 = OAuth `error` 닫힌 목록 또는 other) · 연결·429·5xx → 2·4·8초 뒤 총 시도 4 → `endpoint_unavailable`(`endpoint.token`) · `secret_values()`(비밀 검사 재료).
- **`served_auth.py`**(감싸개 — `served.py` 바이트 불변): `endpoint_from_env(command)` · `client(ep)` · `precheck(command)` — bearer 면 `served` 그대로, gcp 면 명령 qverify·qanswer 만(그 밖 `endpoint_not_declared` 「검증 호출에만」) · url 자리표 허용 목록 → 자격 증명 → `{project_id}` 채움 → 채운 주소 허용 목록 재검사. `GcpClient`(served.Client 하위): 요청마다 토큰 · 401 한 번 = 새 발급 후 같은 요청 한 번(재요청 횟수 밖) · 또 401·403 → `endpoint_auth_failed`(gcp 문구) · 3xx → `endpoint_unavailable` · 실패 메시지 = 상태 코드 + 구글 `error.status` 닫힌 목록(응답 글은 `_send` 밖으로 나가지 않음) · 400 은 문맥 초과로 가르지 않고 요청 거부(→ 결측 `connect`) · `/models`·`/version` 안 부름(선언값). 시작 전 항목 `endpoint.declared`·`endpoint.key`·`endpoint.credentials`·`endpoint.auth_lib`(google-auth 설치 판 = `containers/infer-vllm/uv.lock` 판 — 어긋나면 `engine_version_mismatch`)·`endpoint.token`(시작 전 발급 한 번 — 같은 프로세스 본 실행이 그대로 씀).
- **호출 자리**: qvcalls(probe — ① 대조 이름 = `serves_repo` · served 에 gcp 칸 넷) · qvrun · qarun · selfrun · selfchecks 가 감싸개를 부름. Sender 는 `endpoint_auth_failed` 에 더해 gcp 전용 `endpoint_token_failed`·`endpoint_credentials_invalid` 도 실행을 세움(bearer 동작 불변).
- **기록**: gcp 산출 머리 `verifier.served` 에 `auth`·`models_source: declared`·`endpoint_fp`·`auth_lib`(`google-auth-<판>`) · 비용 줄 `respgen.attempt_cost.transport{n_429, n_5xx, n_4xx, n_connect, n_exhausted, n_auth_refresh}`(gcp run 만 · 형식 점검 호출 포함 · 프로세스 하나에 하나).
- **재개 표지**: 부분 산출 폴더(`_partial/<열쇠>/<명령>/`)에 `endpoint.json`{rule endpoint-fp-1, endpoint_fp} — 표지가 다르거나 없으면 그 폴더의 덩이를 비우고 처음부터(로그 한 줄) · qanswer 는 31B 생성 덩이 `gen` 을 남김 · **bearer 도 같은 규칙**(산출 바이트 불변).
- **`respgen.no_endpoint_secrets`**(qverify·qanswer 주 산출·보고 사후 검사 — 쥔 비밀이 없는 bearer run 은 빈 검사): 새 산출 임시 폴더(zst 풀어서) + 그 run 의 실행 기록 폴더(`--run-dir` — attempt_N/stdout.log 포함)에서 토큰·서명문·`private_key_id`·PEM 본문 줄·경로·`client_email`·`project_id` 출현 → 임시 폴더 지움 · 기록 파일은 한 줄 표지로 비움 · `postcheck_failed`(메시지 = 파일 이름과 비밀 종류만).
- **`qv-compare`**(개발 명령 · `qvcompare.py` · 규칙 `qv-cmp-1`): 인자 = 검증 문답 산출 또는 보고 산출(짝은 출력 루트에서 찾음) · 판정 모집단 = 어느 한쪽이라도 검증 호출까지 간 후보(심은 사본 제외) · 뒤바뀜 채택→탈락·탈락→채택 따로 + 비율 · 결측 낀 짝은 뒤바뀜 밖 결측 칸(한쪽만·둘 다) · 사유만 다름 · 채택 꼴만 다름 · 호출 단위 요청 sha 다름(≠ 0 이면 끝 코드 2) · 맹검 답·유일성 일치율 · `focus_ids`(뒤바뀐 id 정렬). 판정 기준(D2-1257)·자기 흔들림 우선(D2-1261 ①)은 조율자가 이 수로 적용.
- **inspect-sheet `focus_ids`**{path(저장소 뿌리 기준 상대), sha256}: 파일의 `focus_ids` 를 층마다 전부(표집 수 대신 · 같은 해시 순) — 생성 탈락 층·청크 층은 0 · mass·quality_from·compare_report 와 함께 거부 · 모집단 밖 id·sha 다름 거부(`params.focus_ids`) · 시트 머리 `focus_ids{rule, sha256, n}`(준 run 만). 주지 않으면 본문에서 빠져 지금 바이트.
- **tool.toml**: `[errors]` 둘 · 시작 전 항목 셋 · 사후 검사 넷 자리 · `dev_commands` qv-compare · `[engines.openai_http]` 주석 · `[compat].commands` 에 `qg-tally`(47.2 ③).

### 47.2 설계 범위 안의 결정(장부 기록 요청)

① **서명은 라이브러리, 토큰 주소 전송·재시도는 우리 코드** — 계약 ③ 「발급 = 라이브러리 `refresh(어댑터)`」를 글자대로 하면 ⓐ 라이브러리 안쪽 재시도(지수 대기 최대 3회)와 겹쳐 토큰 503 넷의 총 시도가 4 를 넘고 ⓑ 라이브러리 서명문의 `aud` 가 `token_uri` 가 아니라 구글 상수로 고정돼 시험 ⓐ(`aud = token_uri`)가 가짜 토큰 끝점에서 성립하지 않음 → `google.auth.jwt.encode`(서명 = 라이브러리)로 서명문을 짓고 교환만 우리 전송으로(47.3 ①). ② 실패 메시지의 닫힌 사유를 낸 뒤 400 은 결측 `connect` · 비용 줄에 `n_4xx` 를 더해 판정 차이와 섞이지 않게(D2-1261 ②) · `n_auth_refresh`(401 갱신 수) 더함. ③ `qg-tally` 를 `[compat]` 에 — 끝난 `qg_tally_cpt_qty` 가 소스 지문 변경으로 낡지 않게(qgtally.py 불변 · 직전 소스 b75263c1 과 새 소스의 같은 fixture content_id 같음 ㉠ · derivation_key 는 소스 지문이 들어 다름). ④ 비밀이 실행 기록 파일에서 나오면 그 파일을 지우지 않고 내용만 한 줄 표지로 비움(spine 이 같은 파일에 계속 씀 — D2-1261 ④). ⑤ 토큰 주소의 3xx·400·401·403 밖 4xx(404 등)는 다시 보내지 않고 `endpoint_unavailable` · 200 에 `access_token`·`expires_in` 이 없으면 `endpoint_token_failed`(other). ⑥ focus 시트의 다시 짓기(사후 검사 `insp.sheet_rebuild`)는 집중 목록 파일을 같은 자리에서 다시 읽음 — 개발 postcheck 를 나중에 돌리려면 그 파일을 지우지 않음.

### 47.3 계약 어긋남 · 미결(보고 — 계약을 고치지 않음)

① §G5.5 ③ 「발급 = 라이브러리 `refresh(어댑터)`」 ↔ 같은 절 시험 ⓐ·ⓑ(aud = token_uri · 총 시도 4) — 47.2 ① 로 구현. 문안을 「서명 = 라이브러리(`jwt.encode`), 교환 = 도구 전송」으로 정렬 필요(contract-designer).
② spine 은 `commands` 키(선택 — qverify·qanswer 안)를 더해 구현됨(spine.md §5.24 문안에는 `stands_for`·`tools` 만) — pmodel.toml 표에 `commands` 를 안 적으면 respgen 의 qverify·qanswer 둘 다 받음. 문안 정렬 필요.
③ §35.34 ⑨ 의 `focus_ids` 파일 꼴이 계약에 없음 — 구현: `qv-compare --json` 출력 JSON 의 칸 `focus_ids`(문자열 목록 · 비면 시트 거부). 문안에 칸 이름을 적을 것.
④ 이미지 잠금(`containers/infer-vllm/uv.lock`)에 google-auth·pyasn1-modules·pyasn1 이 아직 없음 — 그 전에는 gcp run 이 `endpoint.auth_lib`(engine_version_mismatch)로 시작 전에 멈춤(안전 쪽). 잠금 회차(§35.34 ⑪ ⓑ) 필요.
⑤ 자격 증명 파일 경로 변수의 이름: 계약 §35.34 ⑫ 예시는 `PMODEL_GCP_SA_FILE`, `pmodel.toml.example` 은 `PMODEL_CRED_GCP` — 어느 이름이든 동작(표의 `credentials_env` 가 정함). 한쪽으로 맞출 것.

### 47.4 v1 에서 가져온 것 · 버린 것

v1 에 대응 모듈 없음(관리형 끝점 인증은 v2 새 일) — 가져온 것 없음. 교훈만: 결측은 0 이 아님(qv-compare 는 결측 짝을 뒤바뀜에 넣지 않고 따로 셈) · 내 지표부터 의심(비밀 검사기·401 갱신·집중 표집 각각 음성 대조).

### 47.5 증거(㉠)

구현자 최소 시험 `tests/test_vx_auth.py` 15건(google-auth 있는 인터프리터 — 실행 이미지 python 3.12 + google-auth 2.62.2 사본 — 에서 15 통과 · 없는 인터프리터에서 gcp 10건 건너뜀): 자격 증명 사유 일곱(읽기 권한 없음은 root 라 못 만듦) · 서명문 openssl 공개 키 검증 · 동시 64 발급 1 · 299초 전 갱신 · 토큰 503 넷 = 4 시도 · 사유 invalid_grant/other(설명 글 되비침 없음) · 토큰·본 요청 재지정 목적지 요청 0 · 401 한 번 갱신 · 401 두 번 · 403 갱신 없음 · 400 되비침(표지·프로젝트 id) 없음 · POST 만 · 명령 거름 · 잠금 판 대조 · bearer 길 같음 · 재개 표지 · 비밀 검사기 · gcp qverify 종단(머리 칸 · transport · 산출·실행 기록 모든 바이트에 비밀 0) · qv-compare(B 에서만 맹검 두 번 어긋남 → 채택→탈락 1 · focus_ids 하나 · 같은 run 끼리 0) · focus 시트 종단. 음성 대조 셋: 토큰을 표준 오류에 찍게 하면 종단 run 이 `respgen.no_endpoint_secrets` 로 실패하고 stdout.log 가 비워짐 · 401 때 토큰을 버리지 않게 하면 갱신 시험 실패 · 집중 거름을 끄면 focus 시험 실패(셋 다 되돌린 뒤 통과).
