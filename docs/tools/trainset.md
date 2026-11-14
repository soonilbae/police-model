# trainset — 결정적 학습 과제 변환(사람 저작 QA·정제 문서 → 지시학습·강화학습 과제) — 계약 판 1(문안)

> **상태(2026-11-14)**: 계약 판 1 **문안만** — 도구·tool.toml·types.toml·config·recipe 는 아직 없음(이 문서의 §8·§9·§10 이 제안). 근거: 사람 결정 **D2-0480 ②**(P4a 를 지금 병행 시작 — 봉인 단계와의 관계를 계약 회차에서 먼저 정함), 계획 `docs/plan/rebuild-plan.md` §4 「P4a. derive」 표, D2-0060(입력에 사람 저작 QA)·D2-0082 ①(RLHF 선호 쌍 없음)·D2-0085 ⑥·D2-0117 ⑧(019 주문 라벨은 주문 문구에서 재생성)·D2-0092 ①(규칙으로 못 가르면 보류 — 생성으로 넘기지 않음)·D2-0294(v0.1 추가분 보호는 뒤 단계가)·D2-0325 ③(학습 QA 위생 = 정제의 표시 겹)·D2-0449 ④·D2-0475(봉인 단계 도구 불변)·D2-0130 ②(CPT QA 와 SFT 겹침 허용 + 노출 기록).
>
> **정본의 갈래(구현 뒤)**: `tools/trainset/tool.toml`, types.toml `sft_jsonl`(새)·`rl_tasks`·`verifier`(자리표시를 채움), 검증기 정본 `packages/pmodel-verify`(엔진 설계 `docs/design/generation-engine.md` §E6). 값은 config(§10) — 이 문서에 수치를 다시 적지 않는다.
>
> 수치 출처 표기: ㉠ = 이 회차에 내가 잰 것(재는 법을 함께 적음) · ㉡ = 원문에서 읽은 것(자리 적음) · ㉢ = 남에게 들은 것(옮기지 않고 「직접 확인」).

---

## 1. 봉인 단계와의 관계 — 왜 새 도구인가(설계 범위 안의 결정, 조율자 기록 대기)

### 1.1 확인한 사실(㉠)

| # | 사실 | 확인한 곳 |
|---|---|---|
| F1 | 단계 3 의 **봉인 시험 묶음 `holdout_v01`(끝남)**·`holdout_overlap`·`holdout_study` 가 `art://derive/law-bench-candidates-study@approved` 를 **입력으로 씀**. 봉인 산출 `id-registry-v01` 의 `registry.json.inputs` 에 그 content_id(`cf32a0b2d6c0…`, 역할 candidates)가 박혀 있음 | `recipes/police/recipe.yaml` holdout_overlap·holdout_v01·holdout_study 의 consumes, `output/pbench/id-registry-v01/a2c512702d56/registry.json` |
| F2 | derive 의 `[source].include = ["tools/derive/src"]` — src 를 한 줄이라도 고치면 소스 지문이 바뀌어 `derive_bench_study` 가 「낡음: 코드 판 변경」(연구 흐름 `research.yaml` 의 uses 에 있음) | `tools/derive/tool.toml`, spine `runner.py` STALE_WHY |
| F3 | derive 산출의 content_id 는 `resolved_config.yaml` 을 포함하고, 그 본문에 `contract_version`·`tool_version`·파라미터 전부(기본값 포함 — 예 `tasks`·`template`·`seed`)가 실림 → 새 입력 역할·새 파라미터·판 올림이 있으면 **항목이 바이트 같아도 다시 돌린 산출의 content_id 가 달라짐** | `output/derive/law-bench-candidates-study/fb063396edd2/resolved_config.yaml` |
| F4 | 하류 run 의 「입력 판」 성분은 입력의 content_id — 다시 돌린 derive 산출을 승인하면 `@approved` 가 옮겨 가 `holdout_v01`(봉인)·`holdout_overlap`·`holdout_study` 가 「낡음: 상류 판 변경」이 됨. 승인하지 않으면 `derive_bench_study` 가 결정 대기·낡음으로 남아 단계 3 완료 조건(「낡음 0」, D2-0475)을 깸 | spine `recipe.py` plan_stage(`inputs[k] = res.content_id`) |
| F5 | prep 도 같은 처지 — 교차 정제 `clean_cross` 의 표시 산출 `clean-marks` 를 `holdout_v01` 이 입력으로 씀. 그런데 계획이 P4a 입력으로 적은 **`clean_qa_jsonl` 은 생산자가 없음**(정제 판 2 가 내지 않기로 함 — `docs/tools/prep.md` §17.7.1, D2-0325 ③; 소비자는 `qa_jsonl` + 표시 겹을 읽음). prep 을 넓혀 그것을 만들면 F2~F4 와 같은 일이 prep 에서 일어남 | `tools/prep/tool.toml` produces(clean_text_jsonl·clean_marks 뿐), prep.md 660·961행 |
| F6 | spine 에는 「호환」 장치가 있음 — tool.toml `[compat] compatible_from`·`commands` 를 적으면 판이 올라도 옛 완료 run 을 「끝남(호환)」으로 둠(파라미터·입력·권리·명령이 같을 때). 단 이 장치로 틀린 결과가 재사용된 사고가 있었음(D2-0418·D2-0421·D2-0422) | spine `runner.py` `_compat_why`, `tools/prep/tool.toml` [compat] 주석 |

### 1.2 선택지 비교

| | 하는 일 | 단계 3 봉인에 미치는 것 | 비용·위험 |
|---|---|---|---|
| (가) **새 도구 `trainset`**(추천) | P4a 전부를 새 도구로. derive 는 판 3 에서 **동결**(코드·선언 불변). derive 의 두 규칙(조문 번호·판시 극성)은 새 도구가 **같은 판정**을 따로 구현하고 대조 시험으로 묶음(pbench ↔ derive 의 PB-09 와 같은 방식) | 없음 — derive·prep 의 src·tool.toml 을 건드리지 않음 | 같은 규칙 구현이 둘(대조 시험이 막음). derive 의 옛 `train` 명령은 그대로 두되 새 학습 흐름에서는 쓰지 않음 |
| (나) derive 를 넓히고 `derive_bench_study` 를 다시 돌려 같음을 보임 | derive 판 4 | F3 때문에 「같음」을 content_id 로는 보일 수 없음 — 항목 바이트만 같음. 새 판을 승인하면 F4 로 **봉인 묶음이 낡음**, 승인하지 않으면 단계 3 이 「낡음·대기」로 남음 | **불가** — 두 갈래 모두 봉인 규칙(D2-0475)을 깸 |
| (다) derive 를 넓히고 `[compat] commands = ["bench"]` 로 옛 bench run 을 「끝남(호환)」으로 둠 | derive 판 4 + 호환 선언 | 상태는 「끝남」이지만 봉인 계보의 도구 src 를 고침(D2-0475 의 글자를 어김) | P4a 회차마다 「bench 출력 규칙 불변」 증명이 따라붙음. 호환 오용 사고(D2-0418) 계열 위험. P4a 는 여러 회차라 부담이 계속 쌓임 |
| (라) 새 도구가 derive 패키지를 라이브러리로 import | 새 도구 + derive src 를 자기 source 에 넣음 | 없음(derive 를 고치지 않는 한) | 「도구는 서로 독립」 규약(설계 §2.3 규칙 10 — 공용 코드는 사본)에 어긋나고, derive 를 언젠가 고치면 두 도구가 함께 흔들림 |

**추천: (가)** — 이유 한 줄: 봉인된 단계 3 의 산출을 건드리지 않는 유일한 길이고, (다)는 같은 결과를 내지만 봉인 계보의 도구를 매 회차 고치게 만든다.

### 1.3 이 결정이 함께 정하는 것

1. **derive 동결**: `tools/derive/` 의 src·tool.toml 은 이후 고치지 않는다(D2-0475 를 derive 에 적용). `derive.md` 「대기 안건」의 학습 쪽 항목(연구용 보존 목록 + 표시를 받는 학습 run, 115 쟁점 근거 요약 몫 표시)은 이 도구로 옮겨 온다(§5).
2. **QA 품질 판정의 읽는 쪽**: config 주석이 「읽는 쪽: prep(clean_qa_jsonl)」로 적어 둔 기준(`qa.quality`·`qa.civil_prec_qa`·`qa.civil_qa_uses`·`qa.llm_generated_policy`·`qa.unknown_origin`·`qa.tech_multisession_exception`·`qa.mrc_unanswerable_pairs`·`qa.knowledge_dialog_reference_loss`)은 F5 때문에 prep 이 읽을 수 없다 → **이 도구가 읽는다**(값은 그대로, 주석의 「읽는 쪽」만 고치는 제안 — §10). `clean_qa_jsonl` 타입은 생산자 없는 초안 그대로 둔다(이 도구는 그 타입을 받지 않고 `qa_jsonl` + `clean_marks` 를 받음).
3. **평가 후보(`--split bench`)는 이 도구 밖**: 계획의 bench 갈래는 봉인 묶음 0.1판이 이미 닫혀 있어 지금 더할 자리가 없다. 115 쟁점 극성 평가 후보(`derive_bench_issue`, D2-0449 ②)를 지금 더하면 `holdout_v01` 의 입력 목록이 바뀌어 F4 와 같은 「낡음」이 난다 — **조율자·pbench 안건으로 넘김**(§13 ⑤). 이 도구는 115 의 보존 기록(사건 보존분)을 학습에서 빼기만 한다.

---

## 2. 하는 일과 하지 않는 일

| 한다 | 하지 않는다 |
|---|---|
| 사람 저작 QA 기록(`qa_jsonl`)과 정제 문서(`clean_text_jsonl`)에서 **결정적 규칙만으로** 지시학습 레코드(`sft_jsonl`)와 강화학습 과제(`rl_tasks`)를 지음. 정답은 언제나 **원천이 적어 둔 필드**(극성 표지·조 번호·참조조문·주문 문구·스팬)에서 옴 | LLM 호출(생성·고쳐 쓰기·판정) — 0. 규칙으로 못 가르는 기록은 **보류**로 세고 생성 도구로 넘기지 않음(D2-0092 ①) |
| 검증기 묶음(`verifier`) — 강화학습 보상·평가 채점·생성 검사가 같은 코드를 쓰도록 `pmodel-verify` 의 이름-판·sha 를 산출로 고정하고, 사전 검증 셋 결과를 실음(§6) | RLHF 순위 선호 쌍(D2-0082 ①, config `qa.rlhf_preference = "off"`) |
| 보존분·평가 문항 경계 검사(§7) — 앞 단계의 보존 목록·차단목록·근접 색인·표시 겹을 **읽기만** 함 | 앞 단계 산출을 고치거나 다시 돌리게 함(D2-0048), 평가 후보 생산(§1.3 ③), 혼합 비율·몫 상한 집행(mix 몫 — 이 도구는 과제마다 몫 표지만 적음) |

명령 둘: `build`(원천 하나 → 그 원천의 과제들), `verifiers`(검증기 묶음 하나). 개발 명령: `postcheck`·`toolspec`.

---

## 3. 입력 — `build`

원천마다 run 하나(권리 최솟값 전파 때문에 원천을 섞지 않음 — 원천별 산출물).

| 역할 | 타입 | 필수 | 행위·권리 | 무엇 |
|---|---|---|---|---|
| `clean` | clean_text_jsonl(원천 하나) | 예 | train, carries | 그 원천의 정제 문서 — 지문(`doc_ref` 문서)·문서 과제의 재료·계보(`record.lineage`) |
| `qa` | qa_jsonl(같은 원천, ingest) | 아니오(문서 과제만 하는 원천 — 법령·판례 — 은 없음) | train, carries | 사람 저작 QA 기록 |
| `marks` | clean_marks(prep `cross`) | 예 | 제어 | 학습 QA 위생(`hygiene_fail`·`mask_tag`)·평가 겹침 표시(`item`·`item_answer`)·문서 쪽 구간 표시 — derive 판 3 의 학습 뷰 규칙(derive.md 「H20 D」·「H21」)과 같은 뷰 |
| `registry` | id_registry(연구용 v0 = `id-registry-study-v0`) | 예 | 제어 | 정제 문서의 부모 판과 같아야 함(`inputs.registry_same`) |
| `registry_final` | id_registry(v0.1 = `id-registry-v01`) | 예 | 제어 | v0.1 ⊇ v0 확인 뒤 v0.1 단위로도 거름(D2-0294 — 추가분 보호를 뒤 단계가 맡음, 지금 추가분 0 ㉠ `pbench.v01_added.units = 0`) |
| `blocklist` | blocklist(v0.1 = `blocklist-v01`) | 예 | 제어 | 학습 차단의 정본 — id 층·파생 층(`norm-1` 열쇠) |
| `near_index` | overlap_index(`near-index-v01`) | 예 | 제어 | 봉인 문항의 근접 색인 — 봉인 묶음을 열지 않고 근접 중복을 거름(pbench.md §20.18 ④ 와 같은 길) |
| `blocklist_gen` | blocklist(`blocklist-gen-v01`) | 아니오 | 제어 | 생성 갈래 봉인 뒤에 더함(지금 산출 없음) |
| `statute` | clean_text_jsonl(법령 `law-clean`) | 아니오(법령 문답·민사 판결 문답 원천만) | train, carries(Q2-171 (가)면 근거 조 글이 레코드에 실리므로 권리를 나름 — 법령 원천 권리는 공개라 최솟값은 바뀌지 않을 것으로 보지만 그 판정은 spine 의 권리 전파가 함) | 법령 문답의 근거 조 찾기·같은 법령 다른 조(오답 보기)·민사 판결 문답의 「인용 조문이 실제 법령에 있나」(config `qa.civil_prec_qa`) |
| `verifiers` | verifier(이 도구 `verifiers` 명령의 산출) | 예 | 제어 | 강화학습 과제의 `verifier_ref`·sha 가 이 묶음 안에 있어야 함 |

`verifiers` 명령은 입력이 없다(정본 패키지의 도구 안 사본에서 만듦).

---

## 4. 출력과 타입 제안

| 명령 | 역할 | 타입 | 꼴 |
|---|---|---|---|
| build | `sft` | **`sft_jsonl`(새, is_a `training_jsonl`)** | 대화 꼴 `messages[{role, content}]`(마지막 assistant) + `meta` |
| build | `rl` | **`rl_tasks`(자리표시를 채움)** | 프롬프트 턴만(마지막 user) + `meta.reward` |
| verifiers | `verifiers` | **`verifier`(자리표시를 채움)** | `verifiers.json` 하나 |

지금 산출 0 인 과제는 산출물을 비우지 않고 샤드 0 개로 낸다(타입 규약 그대로).

### 4.1 types.toml 제안(구현 회차 1 에서 계약 판과 함께 반영 — 지금 파일은 고치지 않음)

```toml
[types.sft_jsonl]
status = "v1-draft"   # 생산자 trainset build 계약 판 1(docs/tools/trainset.md §4)
is_a = "training_jsonl"
provenance_class = "derived"
summary = "사람 저작 QA·정제 문서에서 결정적으로 지은 지시학습 레코드 — training_jsonl 꼴 + meta.task·meta.qa_ref·meta.context"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer, title?}, task{family, form, share_tags[], polarity?}, qa_ref{qa_id, source} | null, context{doc_id, mode, chars} | null, exposure_key}}"
# task.family ∈ enums.family — mix 의 몫 상한(sft.mix.domain_reading_max 의 「문서 독해」 = reading)이 읽는 갈래.
# task.form ∈ enums.form. task.share_tags = config sft.mix.police_share_targets 의 이름 가운데 이 레코드가 세는 것(없으면 빈 목록 — 이름은 config 그대로).
# qa_ref = 원천 QA 기록 id(qa_jsonl 의 id) — 문서에서 지은 과제는 null. context.mode ∈ enums.context_mode.
# exposure_key = "<source_doc_id>#<unit_key 또는 ''>" — CPT QA 와 겹침 노출 수를 세는 열쇠(D2-0130 ②, 세는 쪽 mix).
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.roles", "task.enums"]        # task.enums: family·form·context.mode 가 enums 안, share_tags ⊆ 레코드 생산 때의 config 이름(resolved_config 에 실린 목록)
requires = ["split.no_registered_units", "record.lineage",   # training_jsonl 에서 상속(뜻 그대로)
            "split.no_blocklist_hit"]   # 소비자(mix): meta.qa 의 norm-1 열쇠가 parent blocklist 파생 층에 없음, (source_doc_id, unit_key) 가 id 층에 없음

[types.sft_jsonl.enums]
family = ["statute", "case", "reading", "interpretation", "label"]
form = ["mcq", "open", "polarity", "span", "summary", "cloze", "set", "unanswerable"]
context_mode = ["none", "article", "doc", "embedded"]

[types.rl_tasks]   # 자리표시를 채움 — training_jsonl 의 is_a 를 두지 않음(마지막 턴이 user 라 messages.roles 를 상속하면 깨짐)
status = "v1-draft"
provenance_class = "derived"
summary = "검증 가능한 강화학습 과제 — 프롬프트 턴 + meta.reward{verifier_ref, verifier_sha256, family, expected, args}"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer, title?}, task{family, form, share_tags[], chance}, qa_ref{qa_id, source} | null, context{doc_id, mode, chars} | null, exposure_key, reward{verifier_ref, verifier_sha256, family, expected, args}}}"
# reward.family ∈ config rl.rlvr_rewards 의 이름(set_f1 | exact_match) — 검증기 묶음의 별칭표로 대응(§6.2). task.chance = 무작위로 답할 때 기대 보상(규칙으로 계산, §6.3)
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.prompt_roles",   # role ∈ {system, user, assistant}, system 은 맨 앞만, 마지막이 user
          "reward.fields"]           # verifier_ref 꼴 "<이름>-<정수>", sha 64자리, family ∈ {set_f1, exact_match}, expected 비지 않음
requires = ["split.no_registered_units", "record.lineage", "split.no_blocklist_hit",
            "reward.gold_passes",          # 소비자(rl): expected 를 정답 꼴로 렌더한 글이 그 검증기에서 match = true(생산자 postcheck 가 다시 돌림)
            "reward.verifier_in_bundle"]   # 소비자(rl): (verifier_ref, verifier_sha256) 가 parent verifier 묶음에 있음

[types.verifier]   # 자리표시를 채움 — 엔진 설계 §E10 Q-E3 추천 (가)
status = "v1-draft"
summary = "검증기 묶음 — pmodel-verify 판·검증기 이름-판·소스 sha·보상 갈래 별칭·사전 검증 셋 결과"
files = ["verifiers.json"]
# verifiers.json = {verify_version, tree_digest, verifiers[{ref, family, sha256, answer_format}], aliases{set_f1: [ref…], exact_match: [ref…]},
#                   probes{<ref>: {n, by_kind{correct, wrong, boundary, adversarial}: {n, pass}}}}
checks = ["verifier.header"]
requires = ["verifier.probes_all_pass"]   # 소비자(trainset build·rl·eval): 모든 검증기의 사전 검증 셋 통과율 = 1
```

설계 범위 안의 결정: ① SFT 는 새 타입(엔진 설계 Q-E6 추천 — 생성 문답·CPT 문답과 타입으로 갈라 mix 가 잘못 읽지 않게) ② `rl_tasks` 는 `training_jsonl` 의 자식으로 두지 않음(마지막 턴 규칙이 반대) — 아키텍처 §6.9.1 의 「L 꼴 하나」 뜻(같은 `messages`·`meta` 뼈대)은 지키되 상속 검사만 따로 ③ 선호 쌍(`preference_jsonl`)은 판 1 에서 내지 않음 — MRC 「답 없음」 쌍(config `qa.mrc_unanswerable_pairs: true`)은 회차 4 안건(§11).

---

## 5. 과제 목록 — 판정자·꼴·보류·건수 어림

건수 표기: **입력** = ㉠ 반입·정제 산출의 셈(`output/ingest/<이름>/<id>/measures.json` 의 `ingest.qa_by_subset`·`qa_by_kind`, 정제 문서는 `documents/` 를 직접 읽어 셈 — 셈 스크립트는 작업 디렉터리 밖 `/tmp`, `python3 -I`). **보존** = ㉠ `id-registry-study-v0` 의 `pbench.qa_units`·`pbench.units`. **산출** = 표본 실행이 셈(지금 어림은 「입력 − 보존 − 판정 없음」의 상한일 뿐).

| # | 과제(task_name) | 원천·하위 | 판정자(원천 필드) | SFT 꼴 | RL 꼴·검증기 | 보류(세는 이름) | 입력 ㉠ | 보존 ㉠ | 산출 상한 |
|---|---|---|---|---|---|---|---|---|---|
| T1 | `aihub_115_criminal_issue` · `aihub_115_issue` | 115 `issue_qa` — 원천 분류 `class_name` 이 형사A·형사B 면 앞 이름(config `sft.mix.police_share_targets` 와 같은 이름) | `answer.polarity`(원천 「긍정/부정」 대응) · 근거 발췌 `evidence[summ_pass]` · 참조조문 `metadata.src.reference_rules` | 질문(+지문 `doc_ref`) → 「판단: 긍정/부정 · 근거: <발췌> · 참조조문: <목록>」 | **복합** `issue-1`: 극성이 틀리면 0, 맞으면 참조조문 집합 F1(갈래 set_f1) — 극성만이면 우연 50% 라 단독 금지 | 극성 unknown(`polarity_unknown`) · 참조조문 해석 실패는 RL 만 보류(`reference_unparsed`) | 63,998(형사 11,821) · 극성 긍정 38,076 / 부정 24,162 / 없음 1,760 · 참조조문 있음 63,074 | 2,233 기록(115 전체) | SFT ≈ 6.0만 · RL ≈ 6.0만 이하 |
| T2 | `criminal_statute_qa` · `admin_statute_qa` | 형사법·행정법 `law_qa` | 근거 법령 `src.title` + 조 `src.smClass` | 질문(+근거 조 글 — **Q2-171**) → 사람 답 | `statute_article`: 같은 질문 → 「법령 이름 + 조」 정확 일치 `exact-1`(norm article) | 조 문법 밖(`article_unparsed`) · 법령 원문에서 그 조를 못 찾음(`article_unlocated` — 경계 검사를 못 하므로 SFT·RL 모두) · 질문에 정답 조가 듦(`answer_in_prompt`, RL 만) | 39,285 / 35,833 | 법령 조 단위 5,585(item) — 그 조를 근거로 한 문답과 보존 조의 오답 보기로 쓰인 조의 문답을 뺌 | 7.5만 이하 |
| T2′ | (같은 이름, 꼴 mcq) | 위와 같음 | 정답 조 + **같은 법령의 다른 적격 조 3개를 코드가 고름**(v1 교훈 L4, derive §3.1 의 sha256 순서 규칙 그대로) | 4지 보기 → 「<문자>. <조>」 | 넣지 않음(우연 25%) | 같은 법령 적격 조 4 개 미만(`too_few_articles`) | — | — | 표본이 셈 |
| T3 | `mrc_span` · `mrc_boolean` · `mrc_choice` · `mrc_unanswerable` | 016 행정문서 MRC · 151 기계독해 · 017 뉴스 MRC(일반 몫 — config `sft.mix.news_mrc_share`) | `answer.spans`·`answer.label`·`answer.choice_index`·`answer.unanswerable` | 지문(embedded) + 질문 → 답(답 없음은 고정 문구 하나) | span → `mrc-1`(정규화 정확 일치, 갈래 exact_match) · 「답 없음」은 같은 지문의 답 있는 과제와 같은 run 에 있을 때만(항상 「답 없음」 답하기 보상 노리기 방지 — §6.3) · boolean·choice 는 RL 넣지 않음, 단 choice 의 정답 글이 지문 스팬이면 보기를 빼 span 과제로 | 스팬 위치 재계산 실패 등 원천 표시(`triage.exclude_reason`) | 016: 370,646 · 151: 358,606 · 017: 359,934 | 016 만 1,202 | 약 108만(혼합 상한 `domain_reading_max` 는 mix 가 집행) |
| T4 | `disposition_labels` | 019 판결문(`kind label`) | **주문 문구** `src.disposalcontent`(원천 코드 `disposalform` 은 정답으로 쓰지 않음 — D2-0085 ⑥·D2-0117 ⑧) → 닫힌 라벨 표(§5.4) | 판결문(주문 구간을 뺀 글) → 라벨 목록 | `set-f1-1`(label) | 주문 문장 하나라도 표에 안 맞음(`disposal_unmapped`) · 문서에서 주문 구간을 못 찾음(`disposal_unlocated`) · `doc_ref` 미해결(`doc_ref_unresolved`) | 9,000(doc_ref 미해결 240) | 752 | 표본이 셈 |
| T5 | `charge_names` | 019 형사(`src.caseField = 2`) | 사건명 `src.caseNm` 을 쉼표로 가른 죄명 | 사실 구간 → 죄명 목록 | `set-f1-1`(charge) | 죄명 1개뿐이고 사건명이 문서 머리에 그대로 있음(`answer_in_prompt`) | 9,000 중 형사분(표본이 셈) | 위에 포함 | 표본이 셈 |
| T6 | `holding_to_summary` | 판례 정제 문서 | `## 판시사항` → `## 판결요지` 구간(항목 표지 수가 같으면 항목 짝, 다르면 문서 짝) | 판시사항 → 판결요지 | 넣지 않음(자유 글) | 두 구간 중 하나 없음(`section_missing`) | 두 구간 모두 있는 문서 63,691(판시사항 74,077 · 판결요지 66,345 · 정제 제외 973 뺀 뒤) — 계획의 「9.0만 쌍」(㉡ training-volume.md §4)은 항목 짝 수일 수 있어 표본이 셈 | 판례 문서 4,542(doc) | ≤ 6.4만 문서 |
| T7 | `holding_polarity` | 판례 | 판시사항 항목 끝 표지 `(적극)`·`(소극)` — **derive §3.2 와 같은 판정**(대조 시험 TS-02) | 쟁점 → 「적극/소극」 | 넣지 않음(우연 50%) | derive 의 탈락 이름 그대로 | (derive 표본 기준) | 위와 같음 | 표본이 셈 |
| T8 | `reference_articles` | 판례 `## 참조조문` · 115 `reference_rules` · 019 `relateLaword` | 원천 참조조문 글을 조 단위 열쇠로 정규화(§5.5) | 판시사항(또는 쟁점 질문) → 참조조문 목록 | `set-f1-1`(article) | 정규화 실패 조가 있음(`reference_unparsed`) | 판례 73,127 문서 · 115 63,074 · 019 9,000 | 판례 4,542 · 115 2,233 · 019 752 | 표본이 셈 |
| T9 | `article_number` | 법령 본문 | **derive §3.1 과 같은 판정**(대조 시험 TS-01) | 4지(derive 와 같은 틀) | 보기 없는 꼴 「「법」에서 「제목」을 정한 조는?」 → `exact-1`(article) | derive 의 탈락 이름 그대로 | 법령 조 헤딩 205,785(부칙 조 포함 — 본문만은 표본이 셈) | 5,585 조 + 그 오답 보기 조 | 표본이 셈 |
| T10 | `article_cloze` | 법령 본문 | 조 본문의 **숫자 + 단위 토큰**(기간·금액·나이·횟수 — 숫자 꼴 정규식, 뜻 판정 아님) 하나를 가림 | 가린 조 → 빈칸 값 | `exact-1`(number) | 숫자 없음(`no_number`) · 같은 값이 조 안에 둘 이상(`ambiguous_slot`) | 205,785 조(위와 같음) | 5,585 조 | 표본이 셈 — 계획의 「20.6만」(㉡)은 조 수 |
| T11 | `judgment_qa` · `judgment_sum` · `decision_qa` · `decision_sum` · `interp_qa` | 형사법·행정법 `prec_qa`·`prec_sum`·`decision_*`·`interp_*` | 사람 답·요약 | 질문(+`doc_ref` 문서) → 답·요약 | 넣지 않음(자유 글) | 지문 없는 요약 지시(`instruction_only`) · 답 길이 상한 초과(config `qa.quality.max_answer_chars_sft`) | prec_qa 22,406 · decision_qa 11,915 · interp_qa 4,662 · prec_sum 51,247 · decision_sum 11,080 · interp_sum 3,572 | 형사 1,017(판례 문답) | 표본이 셈 |
| T12 | `interp_polarity` | 형사·행정 해석례(`doc_ref` 의 `## 회답` 구간) | 회답 첫 문장 끝말의 **극성 시작어 목록**(원천 표본으로 정함 — 계획 「새로」 행) | 질의요지 → 「된다/안 된다 + 회답」 | 넣지 않음(우연 50%) | 목록에 안 맞음·둘 다 맞음(`polarity_undetermined`) — **사람 검수 통과 전 과제 전체 보류(Q2-170)** | 해석례 문서 수는 표본이 셈(문답 기준 약 0.8만) | — | 표본이 셈 |
| T13 | `civil_judgment_qa` | 민사법 QA(`aihub_civil`) — 용도 config `qa.civil_qa_uses`(sft·fewshot) | 판결 하위: 답이 인용한 조가 **법령 원문에 있음**(config `qa.civil_prec_qa`) · 지시 유형 필드 「법조문 제시」 제외 | 질문(+지문 embedded) → 답 | 넣지 않음(용도에 rl 없음) | 인용 조 없음(`cited_article_missing`) · 지시 유형 제외(`instruction_type_excluded`) | 90,118(판결 문답 82,200) | 없음(보존 목록 qa_domain 밖) | 표본이 셈 |

**넣지 않는 원천**(precheck `inputs.source_use_allowed` 가 거부): 신뢰성 벤치(평가 전용 — D2-0095, config `qa.trustbench_exception.allowed_uses`), RAG 문답(생성 출처 불명 — config `qa.unknown_origin = register_only`), RLHF(D2-0082 ①), 외부 벤치·경찰시험 기출(평가 원천), 115 `other_qa`(지문 없는 자유 문답 20,160 ㉠ — 이번 과제 목록 밖, 판 2 안건).

**일반 지시 원천**(oasst2·dolly 등의 대화 꼴 변환)은 이 판 밖 — 목록 값이 `sft.general_sources: pending`(Q2-019)이라 판 2 안건.

### 5.1 공통 꼴

- SFT: `messages = [{user: <틀 판 tmpl-1 의 지시 + (지문) + 질문>}, {assistant: <정답 꼴>}]`. 원천이 지시 글(`prompt.instruction`)을 배포했으면 그대로 앞에 둠(라벨러 지시 표시가 있는 것은 정제 표시대로 뺌 — derive「H20 D」의 `labeler_instruction` 규칙).
- RL: 같은 사용자 턴 + 끝에 답 꼴 지시 「마지막 줄에 `답: …` 으로 적으세요」(검증기가 그 줄만 읽음 — §6.1). assistant 턴 없음.
- 보기 섞기: derive §3.4 의 sha256 규칙(`shuffle:<seed>:<id>:<보기>`), 정답 자리 분포를 measure 로. 원천 보기 자리(`src_pos`)는 `meta.qa` 에 보존.
- `answer_key_not_in_prompt`(v1 교훈 L6): RL 과제는 정규화한 정답 글이 프롬프트에 있으면 뺌(`answer_in_prompt`). SFT 는 지문 과제(T3·T11)에서 정답이 지문에 있는 것이 정상이라 검사하지 않음 — 지문 없는 SFT 꼴만 검사.

### 5.2 지문 붙이기(`context.mode`)

`embedded`(MRC·민사 — 기록 안 지문), `doc`(판결·결정·해석례 문답 — `doc_ref` 문서 전체, 정제 표시의 학습 뷰 구간을 뺀 글), `article`(법령 문답 — 근거 조 하나의 글, Q2-171 (가)일 때), `none`. 긴 문서의 길이 상한은 config `sft.mix.long_response_max_tokens`(Q2-088 대기)와 별개로, 이 도구는 글자 수만 기록(`context.chars`) — 자르지 않음(자르면 정답 근거가 잘릴 수 있어 그 판단은 mix·sft).

### 5.3 경찰 몫 표지

`task.share_tags` 는 config `sft.mix.police_share_targets` 의 이름을 그대로 씀: `criminal_statute_qa`(T2 형사 전부), `aihub_115_criminal_issue`(T1 형사). 이름이 config 에서 바뀌면 precheck `params.share_tags_known` 이 「알 수 없는 몫 이름」으로 거부.

### 5.4 019 주문 라벨 표(T4)

- 주문 구간: 정제 문서에서 줄 `주문` 다음부터 `취지`·`청구취지`·`이유` 줄 앞까지(원천 판결문 꼴의 구조 줄 — ㉠ 문서 표본 1건에서 확인, 표본 실행이 비율을 셈). 프롬프트에서는 이 구간을 지움.
- 라벨은 **원천 필드 `disposalcontent` 의 문장마다** 닫힌 정규식 표로 매김: 형사 = 징역·금고·벌금·집행유예·선고유예·무죄·면소·공소기각·형 면제, 상소 = 항소기각·상고기각·원심파기(환송·자판), 민사·행정 = 지급(인용)·청구기각·각하·취소(처분)·인도 — 그리고 **부수 문장**(소송비용 부담·노역장 유치·가집행·압수물·배상명령 신청 각하 등)은 라벨 없이 「부수」로 셈. 표에 안 맞는 문장이 하나라도 있으면 그 기록은 보류(`disposal_unmapped`) — 「대충 가장 가까운 라벨」을 주지 않음.
- 표의 판 = `disp-1`(계약 상수). 표의 첫 값은 구현 회차 4 의 **원천 표본(형사·민사·행정 각 100)** 에서 확정하고, 보류율을 measure 로 냄.

### 5.5 조 열쇠 정규화(T1·T2·T8·T9·T10 공통, `article-1`)

`<법령 이름> 제N조(의M)` → 열쇠 `"<법령 이름 NFC, 공백 제거>|제N조[의M]"`. 항·호는 열쇠에서 뗌(채점은 조 단위). 「동법」「같은 법」은 바로 앞 법령 이름을 이어받음, 「동법시행령」은 앞 이름 + 「시행령」. 별표·부칙 인용은 열쇠를 만들지 않고 셈(`reference_annex`). 이 정규화는 검증기 패키지 `pmodel-verify` 의 함수가 정본 — 도구와 강화학습 보상이 같은 함수(§6).

### 5.6 클래스 균형

T1·T7·T12·`mrc_boolean` 의 극성 비율은 **Q2-169** 결정을 따름. 그 전 기본(추천 (가)) = 원천 비율 그대로, 표지별 수를 measure `trainset.polarity` 로. 강화학습에는 이진 과제를 단독으로 넣지 않으므로(§6.3) 균형은 SFT 쪽만의 물음.

---

## 6. 검증기 — `packages/pmodel-verify` 등록 목록(판 vf-2)

### 6.1 목록

정본 규약은 엔진 설계 §E6(이름 `<이름>-<정수 판>`, 동작을 바꾸면 새 이름, 레코드에 `verifier_ref`·`verifier_sha256`). 모든 검증기는 **답 줄 추출 `answer-line-1`** 을 먼저 거침: 출력의 생각 구간(`<think>…</think>`)을 버리고, 마지막 `답:` 줄의 뒤 글만 읽음(없으면 match = false, `detail.reason = no_answer_line`).

| 검증기 | 갈래(config `rl.rlvr_rewards`) | 판정 | 쓰는 과제 | 우연 정답률 |
|---|---|---|---|---|
| `exact-1` | exact_match | 정규화 뒤 같음. 인수 `norm` ∈ {`text`(NFC·공백 접기·앞뒤 문장부호), `number`(숫자 표기 `numnorm-1` — 쉼표·한글 수 단위 「만·억」·전각 숫자), `article`(§5.5)} | T2 RL·T9 RL·T10 | 열린 답이라 ≈ 0 |
| `set-f1-1` | set_f1 | 답 줄을 항목으로 가르고(인수 `item` ∈ {`article`, `label`, `charge`}) 정규화 열쇠 집합의 F1. **match = F1 이 1**, score = F1 | T4·T5·T8 | 낮음(§6.3 이 과제마다 계산) |
| `issue-1` | set_f1 | 답 줄 「판단: 긍정|부정 / 참조조문: …」 — 판단이 틀리거나 둘 다 쓰면 0, 맞으면 참조조문 `set-f1-1(article)` 점수 | T1 | 참조조문 집합까지 맞혀야 해 낮음 |
| `mrc-1` | exact_match | 기대가 스팬이면 `exact-1(text)` 로 스팬 중 하나와 같음(원천 정답 스팬이 여럿이면 어느 것이든), 기대가 「답 없음」이면 고정 문구 일치 | T3 | 스팬 ≈ 0 · 답 없음은 §6.3 |
| `mcq-1` | (보상에 쓰지 않음) | 보기 문자 하나 추출 → 정답 문자 | 평가 채점·SFT 점검만 | 1/보기 수 |
| `format-1` | (대조 갈래 전용) | 답 줄이 있고 과제 꼴로 읽히면 1 — config `rl.control_arms` 의 `format_reward` 갈래 | 대조 실험 | — |
| `qa-roundtrip-1` | (생성 검사) | 지금 그대로(qagen) | qagen | — |

별칭표(엔진 설계 Q-E4 추천 (가) — config 를 고치지 않음): `aliases = {set_f1: [set-f1-1, issue-1], exact_match: [exact-1, mrc-1]}`. 강화학습 도구는 `rl.rlvr_rewards` 에 든 갈래의 검증기만 보상으로 받음. `random_reward` 대조 갈래는 검증기가 아니라 rl 도구의 일.

### 6.2 정본·사본·판

- 정본 `packages/pmodel-verify/src/pmodel_verify/` 에 모듈을 더하고 `VERIFY_VERSION = "vf-2"`, `RELEASES.json` 에 행 추가(덧붙이기만 — 엔진 설계 §E7.1 ②④).
- trainset 은 `_vendor/pmodel_verify/`(기계 사본 — 「뒤처짐 허용」 갈래)로 받음. qagen 의 사본은 vf-1 에 머물러도 됨(뒤처짐 보고만) — qagen src 를 이 회차에서 건드리지 않음.
- 레코드: `meta.reward.verifier_ref`·`verifier_sha256`(그 검증기 모듈 본문 sha). 강화학습 도구·평가는 같은 사본 규칙으로 실어 sha 를 대조.

### 6.3 우연 정답률과 보상 노리기(계획 「새로」 행 — 「이진 과제는 복합 보상이나 다지선다로 재구성」)

- `task.chance` = 정답 분포만 아는 무작위 답의 기대 보상 — 이진 0.5, n지 1/n, 집합 과제는 「가장 흔한 집합을 늘 답함」의 기대 F1(과제 산출에서 계산). **chance ≥ 0.25 인 꼴은 RL 산출에 넣지 않음**(config `rl.rlvr_rewards` 주석 「우연 정답률 낮은 보상만」을 수치로 옮긴 계약 상수 — 이진·4지가 걸리고 열린 답은 통과). 이 수치는 사람 값이 아니라 그 주석의 해석이며 바꾸려면 계약 판.
- 「답 없음」(T3): 한 run 안 「답 없음」 과제 수 ≤ 같은 run 의 답 있는 스팬 과제 수, 그리고 「늘 답 없음」 출력의 기대 보상을 `task.chance` 로 기록. 더 낮출지는 rl 계약.
- 집합 과제: 항목을 많이 쓰면 재현율이 오르므로 F1(정밀도 포함)만 씀 — 사전 검증 셋의 「적대」 항목이 이를 잡음(§6.4).

### 6.4 보상 함수 사전 검증 셋(정답·오답·경계·적대)

- 자리: `packages/pmodel-verify/probes/<검증기>.jsonl` — 줄마다 `{kind ∈ {correct, wrong, boundary, adversarial}, output, expected, args, want{match, score_min?, score_max?}}`. 개발 시점에 사람·에이전트가 짓는 **검증 기준**(파이프라인 입력이 아님 — D2-0021).
- 검증기마다 최소: 정답 10 · 오답 10 · 경계 10 · 적대 10. 적대 예 — 정답을 포함한 긴 글(포함 일치로 맞히면 안 됨)·답 줄 둘·생각 구간 안에만 정답·「긍정 부정」 둘 다·조를 20개 나열(집합 F1 이 정밀도로 떨어져야 함)·「제5조」 대 「제5조의2」·전각 숫자·「답 없음」 늘 답하기.
- 쓰는 곳 셋: ① `pmodel-verify` 단위 시험(음성 대조 포함 — test-engineer) ② `verifiers` 명령이 돌려 `verifiers.json.probes` 에 결과를 싣고 하나라도 틀리면 postcheck 실패(`verifier.probes_all_pass`) ③ `build` 의 postcheck `reward.gold_passes` — 모든 RL 과제의 정답을 정답 꼴로 렌더해 그 검증기에 넣어 match = true 인지(정답 자기 검증 — 정답이 자기 검증기를 못 넘으면 과제가 틀린 것).

---

## 7. 경계 검사 — 보존분·평가 문항이 학습 과제에 들어가지 않게

순서대로 적용하고, 어느 단계에서 빠졌는지 손실 장부에 이름으로 셈(`dropped.<이름>`).

| # | 검사 | 판정 | 빠지는 이름 | 다시 확인(postcheck) |
|---|---|---|---|---|
| B1 | 연구용 보존 목록(v0) | `exclude_doc` 문서에서 나온 모든 과제, 그 문서를 `doc_ref` 로 가리키는 QA · `exclude_item` 단위(법령 조)에서 나온 과제 · `record` 단위 QA 기록(사건 보존·문서 보존·묶음 닫기·평가 전용) | `held_out` | `split.no_registered_units` |
| B1′ | 보존 조의 오답 보기 | 보존 조문 문항의 오답으로 쓰인 조(derive §3.1 의 소거 단서 규칙)에서 나온 법령 과제(T2·T9·T10) | `distractor_of_held_out` | `trainset.rederive` |
| B2 | 보존 목록 v0.1 | precheck: v0.1 이 v0 를 품음(단위 집합 포함 — pbench `contains_prior` 와 같은 판정) · B1 을 v0.1 단위로 한 번 더 | `held_out_v01` | 같음 |
| B3 | 차단목록 v0.1 | id 층 단위 · 파생 층 — `meta.qa` 의 질문·질문+정답·제목+정답을 `norm-1`(pbench.md §4.3 사본)로 해시해 대조 | `blocklist` | `split.no_blocklist_hit`(독립 재계산) |
| B4 | 봉인 문항 근접 색인 | 질문(+정답) 글을 `near-index-v01` 과 같은 근접 규칙(config `holdout.near_dup` 값 그대로 읽음)으로 대조 — 적중은 뺌. **보존 목록 v0.1 의 근접 간선은 5 개 원천의 QA 만 대조했음**(㉠ id-registry-study-v0 의 qa_domain = 115·016·019·형사·신뢰성) → 행정법·151·017·민사 QA 는 여기서 처음 대조됨 | `eval_similar` | `trainset.near_recheck`(표본 대조 아님 — 전수) |
| B5 | 정제 표시 겹 | 평가 겹침 표시(`item`·`item_answer`)·위생 실패(`hygiene_fail`)·가림 표지 남음(`mask_tag`)인 QA 기록, 학습 뷰에서 지운 구간에 걸친 지문·정답 | `marked` | `trainset.marks_recheck` |
| B6 | 원천 용도 | 원천의 용도 규칙(§5 「넣지 않는 원천」 + config `qa.llm_generated_policy`·`qa.civil_qa_uses`)이 sft·rl 을 허용하지 않으면 시작 전 거부, 기록 단위 `origin_method` 가 금지 계열이면 그 기록만 뺌 | (precheck) · `origin_excluded` | — |
| B7 | 생성 갈래 차단목록 | `blocklist_gen` 이 주어지면 B3 과 같은 대조 | `blocklist_gen` | 같음 |

B4 의 근접 규칙 값은 config 한 곳(`holdout.near_dup`)을 읽음 — 이 도구 설정에 다시 적지 않음. 근접 색인이 요구하는 정규화가 이 도구 사본과 다르면 시작 전 거부(`input_invalid`).

---

## 8. tool.toml 초안(구현 회차 1 에서 파일로 — `[parameters]` 는 생성물)

```toml
[tool]
name = "trainset"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = false                     # 섞기는 sha256 규칙(seed 파라미터는 규칙의 입력)
image = "pmodel/data-cpu"
entry = "pmodel_trainset.cli:main"
precheck = "pmodel_trainset.checks:precheck"
postcheck = "pmodel_trainset.checks:postcheck"
params_model = "pmodel_trainset.params:TrainsetParams"
commands = ["build", "verifiers"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers"]

[run]
protocol = 1

[source]
include = ["tools/trainset/src"]   # _vendor/pmodel_verify·manifest·prepview 사본 포함

[[consumes]]  # build 만 — 역할 이름 = 파라미터 이름(spine)
type = "clean_text_jsonl"; role = "clean"; required = true; carries_rights = true; action = { build = "train" }; commands = ["build"]
# qa(qa_jsonl, 선택, carries, train) · marks(clean_marks, 제어) · registry(id_registry, 제어) · registry_final(id_registry, 제어)
# blocklist(blocklist, 제어) · near_index(overlap_index, 제어) · blocklist_gen(blocklist, 선택, 제어)
# statute(clean_text_jsonl, 선택, carries, train) · verifiers(verifier, 제어)

[[produces]]
type = "sft_jsonl"; role = "sft"; commands = ["build"]; provenance_class = "derived"
postcheck = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
             "messages.roles", "task.enums", "split.no_registered_units", "split.no_blocklist_hit", "record.lineage",
             "trainset.rederive", "trainset.near_recheck", "trainset.marks_recheck", "trainset.ledger_closure", "trainset.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "rl_tasks"; role = "rl"; commands = ["build"]; provenance_class = "derived"
postcheck = ["…sft 와 같은 공통·경계 검사…", "messages.prompt_roles", "reward.fields", "reward.gold_passes", "reward.verifier_in_bundle",
             "trainset.answer_not_in_prompt", "trainset.chance_below"]

[[produces]]
type = "verifier"; role = "verifiers"; commands = ["verifiers"]; provenance_class = "derived"
postcheck = ["verifier.header", "verifier.probes_all_pass", "verifier.vendored_same", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.share_tags_known", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.registry_same", "inputs.registry_final_contains", "inputs.blocklist_norm", "inputs.near_index_norm",
         "inputs.qa_clean_same_source", "inputs.marks_cover", "inputs.statute_is_law", "inputs.source_use_allowed", "inputs.verifiers_match",
         "upstream.revoked", "rights.train_allowed", "output.dir_writable", "output.by_key"]
```

### 8.1 파라미터(계약 판 1)

| 이름 | 값 | 출처 |
|---|---|---|
| 입력 역할 열 개(§3) | `{ref, content_id, path}` | spine |
| `tasks` | 과제 이름 목록 — 원천에 맞지 않는 과제면 `param_invalid` | config `trainset.tasks.<원천>`(배선 값) |
| `law_qa_context` | `article` \| `none` \| `both` | config(Q2-171) |
| `polarity_balance` | `natural` \| `downsample` \| `upsample` | config(Q2-169) |
| `interp_polarity_gate` | `{reviewed_sheet_sha256, max_error_rate}` \| null — null 이면 T12 는 전부 보류로 셈 | config(Q2-170) |
| `qa_quality` | config `qa.quality` 를 통째로 | config(기존 값) |
| `civil_prec_qa` · `civil_qa_uses` · `llm_generated_policy` · `unknown_origin` | 그대로 | config(기존 값) |
| `share_targets` | config `sft.mix.police_share_targets` | config(기존 값) |
| `near_dup` | config `holdout.near_dup` | config(기존 값) |
| `template` | `tmpl-1` | 계약 상수 |
| `seed` | 0 | 계약 상수 기본 |
| `limit` | 표본 실행 — 원천 기록·문서 해시 순 앞 N(공통 §A3) | 명령 줄 |
| `log_level` · `num_workers` | cache_ignore | — |

### 8.2 measures

`trainset.items`(과제 → {candidates, sft, rl, held{이름: n}}) · `trainset.ledger`(단위 = 입력 기록·문서 항목, in = out + Σdropped — 이름은 §5·§7 의 보류·제외 이름) · `trainset.polarity`(과제 → {긍정, 부정}) · `trainset.chance`(과제 → 우연 기대 보상) · `trainset.answer_position`(보기 과제의 정답 자리 분포) · `trainset.share_tags`(이름 → 레코드 수) · `trainset.context`(mode → 수·글자 수 분위) · `trainset.boundary`(B1~B7 → 뺀 수) · `trainset.verifiers`(ref → 과제 수) · `trainset.sample`·`trainset.extrapolated_full`(derive 판 2 의 고정 몫 외삽과 같은 식) · `trainset.wall_seconds` · `trainset.peak_rss_mb`. `verifiers` 명령: `verifier.probes`(ref → kind → {n, pass}).

### 8.3 오류(회복 재료 — 무엇이 / 왜 / 어떻게)

derive 의 열두 오류를 같은 이름·같은 class·exit 로 둠(`param_invalid`·`param_value_not_implemented`·`input_missing`·`input_is_sample`·`input_invalid`·`upstream_revoked`·`rights_action_denied`·`output_not_writable`·`disk_full`·`artifact_check_failed`·`postcheck_failed`·`internal_error` — 문구는 「derive」→「trainset」, 앞 단계 안내만 고침). 새 둘:

- `source_use_denied`(class config, exit 2): 「원천 <이름> 은 설정의 용도 규칙에서 학습(지시학습·강화학습)이 허용되지 않습니다(<근거 키>). 이 원천의 run 을 레시피에서 끄거나(`sources.use`), 용도 결정을 사람에게 올립니다(`pmodel decide`). 값을 바꾸지 말고 결정 문서(docs/decisions/open.md)를 먼저 봅니다」
- `verifier_mismatch`(class contract, exit 2): 「입력 검증기 묶음(<content_id 앞 12>)의 <ref> sha 가 이 도구 안 사본과 다릅니다 — 검증기 패키지 판이 갈렸습니다. `pmodel run trainset_verifiers` 로 묶음을 지금 판으로 다시 만들고 승인한 뒤 이 단계를 다시 돌립니다」

---

## 9. 레시피 배선 초안(구현 회차 5 — 지금 recipe.yaml 은 고치지 않음)

```yaml
  trainset_verifiers:
    tool: trainset
    command: verifiers
    runs:
      - id: vf2
        outputs: { verifiers: trainset-verifiers }

  trainset:                       # P4a — 원천마다 run 하나. 새 산출 이름(기존 승인 별칭을 옮기지 않음)
    tool: trainset
    command: build
    runs:
      - id: aihub_115
        enabled_by: sources.use.aihub_115
        consumes:
          clean: "art://prep/aihub-115-clean@approved"
          qa: "art://ingest/aihub-115-qa@approved"
          marks: "art://prep/clean-marks@approved"
          registry: "art://pbench/id-registry-study-v0@approved"
          registry_final: "art://pbench/id-registry-v01@approved"
          blocklist: "art://pbench/blocklist-v01@approved"
          near_index: "art://pbench/near-index-v01@approved"
          verifiers: "art://trainset/trainset-verifiers@approved"
        params_from_config: { tasks: trainset.tasks.aihub_115, polarity_balance: trainset.polarity_balance, share_targets: sft.mix.police_share_targets, near_dup: holdout.near_dup, qa_quality: qa.quality }
        outputs: { sft: aihub-115-sft, rl: aihub-115-rl }
      # law · precedent · aihub_criminal · aihub_admin(statute: law-clean) · aihub_019 · aihub_mrc016 · aihub_mrc151 · aihub_news_mrc · aihub_civil(statute) — 같은 꼴
```

- 흐름: `research.yaml` 의 uses 에 두 단계를 더함(구현 회차 5). `holdout_*`·`derive_*` 단계와 간선을 잇지 않으므로 단계 3 상태는 바뀌지 않음(배선 전후 `pmodel status --json` 의 단계별 상태 대조를 수용 시험에 넣음 — TS-12).
- `near-index-v01`·`blocklist-v01` 은 봉인 단계의 **산출**을 읽기만 함 — 봉인 tier 를 여는 일이 아님(overlap_index 는 글 없는 색인이고, 차단목록은 학습 차단용 공개 산출). precheck 가 입력 tier 를 확인해 봉인 묶음(eval_suite final_*)을 받으면 거부(spine `sealed_stage_mismatch` 가 이미 막음).

---

## 10. config 제안(값은 사람 — 이 회차는 고치지 않음)

새 파일 `recipes/police/config/trainset.yaml`(구현 회차 5 까지는 주석만 — 실키는 cf1 시험과 함께):

```yaml
# trainset:
#   tasks:                      # 원천 → 과제 목록. 사람 값이 아닌 배선 값(계획 §P4a 의 과제 목록을 원천에 나눈 것)
#     aihub_115: [aihub_115_issue]            # 형사 분류는 도구가 aihub_115_criminal_issue 로 이름을 가름
#     aihub_criminal: [criminal_statute_qa, judgment_qa, judgment_sum, decision_qa, decision_sum, interp_qa, interp_polarity]
#     aihub_admin: [admin_statute_qa, judgment_qa, judgment_sum, decision_qa, decision_sum, interp_qa, interp_polarity]
#     law: [article_number, article_cloze]
#     precedent: [holding_polarity, holding_to_summary, reference_articles]
#     aihub_019: [disposition_labels, charge_names, reference_articles]
#     aihub_mrc016: [mrc_span, mrc_boolean, mrc_choice, mrc_unanswerable]
#     aihub_mrc151: [mrc_span, mrc_boolean, mrc_choice]
#     aihub_news_mrc: [mrc_span, mrc_boolean, mrc_unanswerable]
#     aihub_civil: [civil_judgment_qa]
#   law_qa_context: article      # Q2-171 — 추천 article(근거 조 글을 붙임). 대안 none | both
#   polarity_balance: natural    # Q2-169 — 추천 natural(원천 비율 그대로). 대안 downsample | upsample
#   interp_polarity_gate: null   # Q2-170 — 사람 검수 통과 기록(시트 sha256·틀림 비율 상한). null 이면 해석례 극성 과제는 전부 보류
```

기존 키의 **주석만** 고치는 제안(값 불변): `ingest.yaml` 의 `qa.quality`·`unknown_origin`·`tech_multisession_exception`·`llm_generated_policy`·`civil_prec_qa`·`civil_qa_uses`·`mrc_unanswerable_pairs`·`rlhf_preference`·`knowledge_dialog_reference_loss` 의 「읽는 쪽: prep·derive」 → 「읽는 쪽: trainset(D2-0480 계약 — prep 은 clean_qa_jsonl 을 내지 않음, prep.md §17.7.1)」. `sft.yaml` `sft.mix` 머리의 「과제 이름은 derive·mix 계약을 지을 때 그대로 씀」 → 「trainset·mix」.

---

## 11. 사람이 정할 것

| 번호 | 물음 | 추천 | 이유 한 줄 |
|---|---|---|---|
| Q2-171 | 법령 문답 지시학습에 근거 조 글을 붙일까 | (가) 붙임 | 모르는 사실을 지문 없이 외워 답하게 가르치면 지어내기가 늚 — 외우기는 강화학습의 조문 과제가 맡음 |
| Q2-169 | 긍정/부정 과제의 두 답 비율 | (가) 원천 비율 그대로 + 기록 | 61:39 로 차이가 작고 줄이면 사람 저작 1.4만 건을 버림 |
| Q2-170 | 해석례 극성 규칙의 사람 검수 | 100 문항·2인·틀림 5% 이하, 못 넘으면 한 번 고치고 그래도면 보류 | 과제가 작아 사람 시간 약 2인 × 1시간으로 막음 |

정본 문안은 `docs/decisions/open.md` 의 같은 번호.

---

## 12. 선행 연구 비교 — 법률 QA → 지시학습·검증 가능 보상 과제

> 아래는 **원문 확인 전(㉡ 기억)** 의 비교다. 연구논문 전제(원칙 11)상 인용은 원문 확인 뒤에만 쓴다 — **조사 요청(researcher, 조율자 경유)**: 각 항목의 과제 정의·보상 정의·수치를 원문으로 확인해 `docs/research/2026-11-14_p4a-legal-task-conversion.md` 로 박제하고, 이 절의 「우리 선택」 열이 선행과 어긋나는 곳을 표시.

| 선행(확인 대상) | 그들이 한 것(확인 필요) | 우리 선택과의 관계 |
|---|---|---|
| Tülu 3(2024)의 RLVR | 정답을 기계로 확인할 수 있는 과제(수학 정답·지시 제약)에만 보상, 이진 보상 | 같은 원칙 — 열린 답·집합 F1 만 보상, 우연 정답률 높은 꼴(이진·4지)은 RL 에서 뺌(§6.3) |
| DeepSeek-R1(2025) | 규칙 기반 정답 보상 + 형식 보상, 학습된 보상 모델을 쓰지 않음 | 정답 보상은 같음. 형식 보상은 주 보상이 아니라 **대조 갈래**(`format-1`)로만 — 아래 Spurious Rewards 때문 |
| Spurious Rewards(2025) | 무작위·형식 보상만으로도 특정 계열 모델 성능이 오르는 현상 | config `rl.control_arms` 의 random·format 대조 갈래가 이 위험을 재며, 검증기 묶음이 그 갈래용 `format-1` 을 함께 냄 |
| LegalBench(2023) | 기존 법률 데이터를 분류·추출 과제로 바꿔 모음 | 우리도 원천 필드를 정답으로 쓰는 변환만 함. 차이: 우리는 학습 과제이고 평가 묶음과 경계 검사(§7)로 갈라 둠 |
| LawBench(2023, 중국법) | 조문 암송·조문 예측·죄명 예측 등 | T9(조문 번호)·T10(조문 빈칸)·T5(죄명)·T8(참조조문)과 같은 과제 갈래 — 우리는 정답을 원천 필드에서만 가져오고 집합 과제는 F1 |
| LBOX OPEN(2022, 한국 판례) | 사건명·법령 분류, 형사·민사 결과 예측, 판례 요약 | T4(주문 라벨)·T5·T6(판시→요지)와 가까움. 차이: 우리는 주문 라벨을 원천 코드가 아니라 주문 문구에서 다시 지음(D2-0085 ⑥) |
| SQuAD 2.0(2018) | 답 없는 질문을 섞은 기계독해 | T3 「답 없음」 — 우리는 RL 에서 「늘 답 없음」 노리기를 막는 비율 제한(§6.3) |
| Gekhman 외(2024) | 모르는 새 지식으로 지시학습하면 지어내기가 늘어난다는 결과 | Q2-171 의 추천 근거(근거 조 글을 붙임) |

---

## 13. 수용 시험(TS — test-engineer 몫, 구현자와 분리)

| id | 시험 | 음성 대조 |
|---|---|---|
| TS-01 | 조문 번호(T9) 적격·오답 고르기가 derive `articles.py` 와 같음(같은 입력 → 같은 항목 열쇠·보기) | 범용 제목 목록을 한 줄 바꾸면 실패 |
| TS-02 | 판시 극성(T7) 분절·적격이 derive 와 같음 | 열거 글자 하나를 빼면 실패 |
| TS-03 | 경계 B1~B7 — 합성 보존 목록·차단목록·근접 색인에 든 기록이 산출에 없음, 장부에 이름대로 셈 | 차단목록 대조를 끄면 postcheck 가 잡음 |
| TS-04 | `reward.gold_passes` — 모든 RL 과제의 정답이 자기 검증기를 통과 | 정답을 다른 조로 바꾼 과제를 넣으면 실패 |
| TS-05 | 사전 검증 셋 전부 통과 · 검증기 하나를 「포함 일치」로 망치면 적대 항목이 실패 | (같음) |
| TS-06 | 우연 정답률 ≥ 0.25 인 꼴이 RL 산출에 없음 | 4지 과제를 RL 로 내게 하면 실패 |
| TS-07 | 019 라벨이 `disposalform` 을 읽지 않음(그 필드를 지워도 산출 같음) | 그 필드로 라벨을 매기게 하면 실패 |
| TS-08 | 결정성 — 같은 입력 두 번 → 바이트 같은 산출, `num_workers` 와 무관 | — |
| TS-09 | 몫 표지 — `criminal_statute_qa`·`aihub_115_criminal_issue` 이름이 config 와 같음 | config 이름을 바꾸면 precheck 거부 |
| TS-10 | 보류 과제(T12 검수 전)가 산출 0·장부에 전량 `held` | — |
| TS-11 | 사본 동일성 — `_vendor/pmodel_verify` 가 RELEASES 의 vf-2 행과 같음 | 사본 한 바이트를 바꾸면 실패 |
| TS-12 | 배선 전후 `pmodel status --json` 의 단계 3 단계들 상태·run_key 불변 | — |
| TS-13 | 019 주문 구간이 프롬프트에 없음 · 115 RL 프롬프트에 참조조문·근거 발췌가 없음 | 지우기를 끄면 실패 |

---

## 14. 표본 실행 계획(파일럿 먼저)

1. `pmodel run trainset_verifiers` → 사전 검증 결과 확인 → 승인.
2. 원천마다 `pmodel run trainset --limit 200`(문서·기록 해시 순 앞 200) — 보는 것: 장부 닫힘, 보류 이름별 비율(특히 T2 `article_unlocated`·T4 `disposal_unmapped`·T8 `reference_unparsed`), 경계 B1~B7 의 뺀 수, `gold_passes` 100%, 과제별 표본 레코드 10 건을 `pmodel show` 로 읽어 꼴 확인, 외삽 시간·메모리.
3. 보류율이 30% 를 넘는 과제는 규칙 표(조 정규화·주문 표·시작어)를 원천 표본으로 고치는 회차를 한 번 더 — 그래도 넘으면 그 과제를 보류로 보고(생성으로 넘기지 않음).
4. 사람에게 보고: 과제별 건수·보류율·경계 뺀 수·외삽 → 「진행」 뒤 전체 실행.
5. 해석례 극성(T12)은 Q2-170 결정 뒤 검수 시트를 만들어 사람 검수 → 통과 기록을 config 에 적은 뒤에만 산출.

---

## 15. 구현 회차 계획

| 회차 | 담당 | 범위 | 끝나는 조건 |
|---|---|---|---|
| 0(이 회차) | contract-designer | 이 문서·Q2-169~171 | 감사(contract-auditor) — 위임 없음 규칙(D2-0347)이라 보고에 추천 |
| 1 | contract-designer → tool-builder · test-engineer | types.toml 세 타입 반영 · tool.toml 초안 · `pmodel-verify` vf-2(검증기 여섯·답 줄 추출·조 정규화·숫자 정규화·별칭표·사전 검증 셋) · `verifiers` 명령 | 계약 시험 · pmodel-verify 시험 · TS-05·TS-11 |
| 2 | tool-builder · test-engineer | `build` 골격 · 입력 해석 · 경계 B1~B7 · 문서 과제 T6·T7·T8(판례)·T9·T10 | TS-01~03·TS-06·TS-08·TS-12(합성 fixture) |
| 3 | tool-builder · test-engineer | QA 과제 T1·T2·T3·T11·T13(QA 품질 기준 읽기 포함) | TS-04·TS-09·TS-13 |
| 4 | tool-builder · test-engineer | T4·T5(019 라벨 표 — 원천 표본으로 확정)·T12(시작어 목록 — 원천 표본, 사람 검수 전 보류) · MRC 「답 없음」 선호 쌍 여부 정리 | TS-07·TS-10 |
| 5 | contract-designer(배선) → 조율자 | config 실키 · recipe 단계 둘 · research.yaml uses · 파일럿(§14) · 사람 보고 → 전체 | 장부 닫힘 · `pmodel status` 낡음 0 · 결정 대기 0 |

**영향받는 도구 목록**(조율자 통지용): derive(동결 — 변경 없음), prep(변경 없음, config 주석의 읽는 쪽만), pbench(변경 없음 — 115 평가 후보 안건 §1.3 ③ 은 따로), mix(앞으로 SFT 혼합이 `sft_jsonl` 을 받을 때 `task.family`·`share_tags` 를 읽음 — mix 계약 안건), rl(`rl_tasks`·`verifier` 의 소비자 — rl 계약 안건), eval(생성형 채점을 열 때 같은 검증기 사본 — eval 다음 판 안건), qagen(사본 vf-1 그대로 — 뒤처짐 보고만).
