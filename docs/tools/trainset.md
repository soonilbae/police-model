# trainset — 결정적 학습 과제 변환(사람 저작 QA·정제 문서 → 지시학습·강화학습·선호 쌍 · 판 2: CPT 규칙 문답) — 계약 판 1.1(구현됨) · 판 2 문안(§19 — 2026-11-18, 구현 대기)

> **상태(2026-11-25 — 판 N 문안 §22)**: 기출꼴 문항 명령 `exam`(새 타입 `exam_sft_jsonl`) 계약 문안 — 사람 결정 D2-0689 ①·D2-0693(외부 기출 안 씀)·D2-0694(표본 80 건 · 95% 상한 5%). 구현 회차 EX1~EX3 대기.
>
> **상태(2026-11-18 — 구현 회차 6 배선)**: 도구·types.toml·검증기는 구현 회차 1~5 로 들어왔고(§18), 회차 6 에서 config `recipes/police/config/trainset.yaml`(실키)·레시피 단계 열셋(`trainset_verifiers`·`trainset_sheet_interp_polarity`·`trainset_sheet_rule_table`·원천별 `trainset_build_<원천>` 열 — §9)·흐름 uses 를 배선했다. 회차 3~5 가 「문안 갱신은 contract-designer」로 남긴 곳(§3.3·§5·§5.1·§5.2·§5.8·§5.9·§7·§8.3·§9·§10·§11·§14·§15)을 이 판에 맞췄다 — 맞춘 곳은 문장 끝 〔회차 6〕. 아래 줄부터는 판 1.1 문안 때의 머리(이력 보존).
>
> **상태(2026-11-15)**: 계약 **판 1.1 문안** — 판 1(커밋 `36ae7b8`·`aa13e39`)에 감사 [`docs/reviews/2026-11-15_trainset-contract-audit.md`](../reviews/2026-11-15_trainset-contract-audit.md)(GE144~GE171)와 사람 결정 **D2-0489**(trainset 부분 재개 — 규칙 계산(기간·기한) 과제·MRC 「답 없음」 쌍 포함, 강화학습 기간 계산 소량 파일럿, Q2-169·170·171 잠정값)·**D2-0490**(derive 동결 기록)을 반영했다. 판 1 에서 바뀐 곳은 문장 끝에 〔GE번호〕·〔D2-0489〕로 적고, 처리표는 §16, D2-0489 반영 자리 표는 §17. 코드·`tools/trainset/`·tool.toml·types.toml·config·레시피는 **아직 없음** — 이 문서의 표·초안을 구현 회차가 옮긴다(§15).
>
> **이력**: 판 1(2026-11-14, D2-0480 ② 「P4a 병행 시작」) → **보류**(2026-11-15 D2-0482 — 사람 「sft 용 QA 는 잠시 보류」) → **부분 재개**(2026-11-15 D2-0489 [1] — 사람 「추천대로 진행해」) → 판 1.1(이 문서).
>
> **회차 1 시작 조건**: 막음 GE144~GE147 은 이 판에서 닫았고, GE148(smoke 예산)·GE162(경찰 몫 기준)는 사람 결정 **D2-0491**(2026-11-15)로 정해졌다 — smoke 상한 = 도구당 30초 × 도구 수(trainset `[smoke]` 30초), 경찰 몫 = sftgen 과 같은 기준. **남은 어긋남 하나(조율자 확인)**: 고친 시험의 상한 식은 `30 × max(도구 수, 20)` 이라 도구 16개에서도 600초이고, 지금 합 570 + sftgen 30 + trainset 30 = 630 이 그것을 넘는다 ㉠(§8.4) — 회차 1 의 「계약 시험 실패 0」 전에 시험 상한을 맞춰야 한다.
>
> **근거**: D2-0489 [1]·[4](이 도구 범위) · D2-0490(derive 동결) · D2-0491(smoke 상한·경찰 몫 기준) · D2-0487 ⑦(경찰 몫 정의 확대·`sft.mix.police_share_min` 0.40 잠정) · D2-0480 ②(봉인 단계와의 관계를 계약 회차에서 먼저 정함) · 계획 `docs/plan/rebuild-plan.md` §4 「P4a」 표 · D2-0060(입력에 사람 저작 QA) · D2-0082 ①(RLHF 순위 선호 쌍 없음) · D2-0085 ⑥·D2-0117 ⑧(019 주문 라벨은 주문 문구에서) · D2-0092 ①(규칙으로 못 가르면 보류 — 생성으로 넘기지 않음) · D2-0294(v0.1 추가분 보호는 뒤 단계가) · D2-0325 ③(학습 QA 위생 = 정제의 표시 겹) · D2-0449 ④ · D2-0475(봉인 단계 도구 불변·단계 완료에 「낡음 0」) · D2-0130 ②(CPT QA 와 SFT 겹침 허용 + 노출 기록) · D2-0284 ②(115 근거 요약 몫 표시).
>
> **정본의 갈래(구현 뒤)**: `tools/trainset/tool.toml`, types.toml `sft_jsonl`(새)·`rl_tasks`·`verifier`·`preference_jsonl`(자리표시를 채움), 검증기 정본 `packages/pmodel-verify`(엔진 설계 `docs/design/generation-engine.md` §E6). 값은 config(§10) — 이 문서에 수치를 다시 적지 않는다.
>
> **이름 정합(sftgen 계약 판 1.1 과 같게)** 〔GE163〕: 경찰 몫 이름 목록 파라미터 `share_tags_known` · 그 오류 `share_tag_unknown` · 허용 원천 시작 전 검사 `inputs.sources_allowed` · 그 오류 `source_not_allowed` · 근접 규칙 판 검사 `inputs.near_rules_known` · 소관 거름 파라미터 `police_ministries`. 과제 갈래(`task.family`) 목록을 sftgen 의 목록(`regulation`·`knowledge`)과 합치는 일은 mix 계약 안건(§15 영향 목록).
>
> 수치 출처 표기: ㉠ = 이 회차(또는 판 1 회차)에 직접 잰 것(재는 법을 함께 적음) · ㉡ = 원문에서 읽은 것(자리 적음) · ㉢ = 남에게 들은 것(옮기지 않고 「직접 확인」). 셈 스크립트는 작업 디렉터리 밖 `/tmp`, `python3 -I`, 승인 산출을 읽기만.

---

## 1. 봉인 단계와의 관계 — 왜 새 도구인가(설계 범위 안의 결정 — 장부 D2-0490 에 기록됨)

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
| (가) **새 도구 `trainset`**(채택 — D2-0490) | P4a 전부를 새 도구로. derive 는 판 3 에서 **동결**(코드·선언 불변). derive 의 두 규칙(조문 번호·판시 극성)은 새 도구가 **같은 판정**을 따로 구현하고 대조 시험으로 묶음(pbench ↔ derive 의 PB-09 와 같은 방식) | 없음 — derive·prep 의 src·tool.toml 을 건드리지 않음 | 같은 규칙 구현이 둘(대조 시험이 막음). derive 의 옛 `train` 명령은 그대로 두되 새 학습 흐름에서는 쓰지 않음 |
| (나) derive 를 넓히고 `derive_bench_study` 를 다시 돌려 같음을 보임 | derive 판 4 | F3 때문에 「같음」을 content_id 로는 보일 수 없음 — 항목 바이트만 같음. 새 판을 승인하면 F4 로 **봉인 묶음이 낡음**, 승인하지 않으면 단계 3 이 「낡음·대기」로 남음 | **불가** — 두 갈래 모두 봉인 규칙(D2-0475)을 깸 |
| (다) derive 를 넓히고 `[compat] commands = ["bench"]` 로 옛 bench run 을 「끝남(호환)」으로 둠 | derive 판 4 + 호환 선언 | 상태는 「끝남」이지만 봉인 계보의 도구 src 를 고침(D2-0475 의 글자를 어김) | P4a 회차마다 「bench 출력 규칙 불변」 증명이 따라붙음. 호환 오용 사고(D2-0418) 계열 위험 |
| (라) 새 도구가 derive 패키지를 라이브러리로 import | 새 도구 + derive src 를 자기 source 에 넣음 | 없음(derive 를 고치지 않는 한) | 「도구는 서로 독립」 규약(설계 `docs/design/architecture.md` §2.3 규칙 5 「도구는 다른 도구를 직접 부르지 않음」과 그 아래 사람 지시 2026-10-15 「도구별 독립성」 — 공용 코드는 사본)에 어긋나고, derive 를 언젠가 고치면 두 도구가 함께 흔들림 〔GE164 — 판 1 의 「규칙 10」 인용은 틀림〕 |

### 1.3 이 결정이 함께 정하는 것

1. **derive 동결**: `tools/derive/` 의 src·tool.toml 은 이후 고치지 않는다(D2-0475 를 derive 에 적용 — D2-0490). `derive.md` 「대기 안건」의 학습 쪽 항목은 이렇게 나뉜다: ① 연구용 보존 목록 + 표시를 받는 학습 run → 이 도구(§3) ② 115 쟁점 근거 요약 몫 표시(D2-0284 ②) → 이 도구의 레코드 칸 `task.evidence_span`(§4.1·§5.7) 〔GE156〕 ③ 「본 학습 mix 의 전제」 중 **사전학습(CPT)에 붙일 규칙 QA** → 이 판 밖(아래 4).
2. **QA 품질 판정의 읽는 쪽**: config 주석이 「읽는 쪽: prep(clean_qa_jsonl)」로 적어 둔 기준(`qa.quality`·`qa.civil_prec_qa`·`qa.civil_qa_uses`·`qa.llm_generated_policy`·`qa.unknown_origin`·`qa.tech_multisession_exception`·`qa.mrc_unanswerable_pairs`·`qa.knowledge_dialog_reference_loss`)은 F5 때문에 prep 이 읽을 수 없다 → **이 도구가 읽는다**(값은 그대로, 주석의 「읽는 쪽」만 고치는 제안 — §10). `clean_qa_jsonl` 타입은 생산자 없는 초안 그대로 둔다.
3. **평가 후보(`--split bench`)는 이 도구 밖**: 115 쟁점 극성 평가 후보(`derive_bench_issue`, D2-0449 ②)를 지금 더하면 `holdout_v01` 의 입력 목록이 바뀌어 F4 와 같은 「낡음」이 난다 — **조율자·pbench 안건**. 이 도구는 115 의 보존 기록을 학습에서 빼기만 한다.
4. **사전학습(CPT) 규칙 QA 경로는 이 판 밖** 〔GE155〕 → **판 2 문안 §19 로 옮김**(사람 결정 D2-0528 ①, 2026-11-18 — 새 명령 `cpt`·새 타입 `cpt_qa_jsonl`, 아래 추천 그대로): D2-0210 ①③·D2-0211·D2-0213 의 규칙 QA(원문 바로 뒤에 붙이는 문답 — 조문 번호·수치 참거짓·조문↔제목·판시 극성·참조조문 등)는 꼴(원문에 붙는 CPT 글)과 소비자(mix `cpt` 의 `derived` 역할)가 지시학습과 다르다. 이 판의 산출은 지시학습·강화학습·선호 쌍뿐이다. **추천**: trainset 판 2 의 새 명령 `cpt` 가 새 타입(가칭 `cpt_qa_jsonl` — `training_jsonl` 의 자식이 **아님**)으로 내고, mix `cpt` 의 `derived` 역할 타입을 그것으로 바꿈(mix 계약 안건 — 조율자가 순서를 정함). **그 전까지의 막음(제안)**: 이 도구의 `sft_jsonl`(그리고 sftgen 의 `synthetic_sft_jsonl`)은 `training_jsonl` 의 자식이라 spine 의 타입 호환 판정(`packages/pmodel-core/src/pmodel_core/flows.py:115` `is_a`)이 mix `cpt` 의 `derived`(`tools/mix/tool.toml:58`)와 qagen `generate` 의 `covered`(`tools/qagen/tool.toml:77`)에 그대로 받는다 → mix·qagen 다음 판의 precheck 에 「입력 manifest 타입이 `sft_jsonl`·`synthetic_sft_jsonl` 이면 `input_invalid`(지시학습 대화는 사전학습 문답 자리에 넣지 않음)」를 더함. 지금 레시피에는 그 간선이 없으므로(배선은 회차 6) 당장 새는 길은 없다.

---

## 2. 하는 일과 하지 않는 일

| 한다 | 하지 않는다 |
|---|---|
| 사람 저작 QA 기록(`qa_jsonl`)과 정제 문서(`clean_text_jsonl`)에서 **결정적 규칙만으로** 지시학습 레코드(`sft_jsonl`)·강화학습 과제(`rl_tasks`)·선호 쌍(`preference_jsonl` — MRC 「답 없음」만)을 지음. 정답은 언제나 **원천이 적어 둔 필드**(극성 표지·조 번호·참조조문·주문 문구·스팬·그럴듯한 스팬)이거나 **계약 상수 규칙표 + 날짜 계산기**(규칙 계산 과제 — §5.8)에서 옴 〔D2-0489〕 | LLM 호출(생성·고쳐 쓰기·판정) — 0. 규칙으로 못 가르는 기록은 **보류**로 세고 생성 도구로 넘기지 않음(D2-0092 ①). 규칙 계산 과제의 상황 문장도 **코드 틀만**(모델 생성 0 — 원칙 9) |
| 검증기 묶음(`verifier`) — 강화학습 보상·평가 채점·생성 검사가 같은 코드를 쓰도록 `pmodel-verify` 의 이름-판·sha 를 산출로 고정하고, 사전 검증 셋 결과를 실음(§6) | RLHF 순위 선호 쌍(D2-0082 ①, config `qa.rlhf_preference = "off"`) |
| 사람 검수 시트(`audit_sheet`) — 해석례 극성 규칙(Q2-170)·규칙 계산 규칙표의 검수용(§5.9) 〔GE157〕 | 사람 검수 결과를 스스로 판정 — 채운 양식은 사람이 저장소에 두고 config 가 가리킴, 도구는 대조만 |
| 보존분·평가 문항 경계 검사(§7) — 앞 단계의 보존 목록·차단목록·근접 색인·표시 겹을 **읽기만** 함 | 앞 단계 산출을 고치거나 다시 돌리게 함(D2-0048), 평가 후보 생산(§1.3 ③), 혼합 비율·몫 상한 집행(mix 몫 — 이 도구는 과제마다 몫 표지만 적음), ~~CPT 규칙 QA(§1.3 ④)~~ → 판 2 `cpt`(§19 — 꼴 표지만 적고 몫은 mix) |

명령 셋: `build`(원천 하나 → 그 원천의 과제들), `verifiers`(검증기 묶음 하나), `sheet`(검수 시트 하나 — 틀 `interp_polarity` | `rule_table`). 개발 명령: `postcheck`·`toolspec`.

---

## 3. 입력

### 3.1 `build` — 원천마다 run 하나(권리 최솟값 전파 때문에 원천을 섞지 않음 — 원천별 산출물)

| 역할 | 타입 | 필수 | 행위·권리 | 무엇 |
|---|---|---|---|---|
| `clean` | clean_text_jsonl(원천 하나) | 예 | train, carries | 그 원천의 정제 문서 — 지문(`doc_ref` 문서)·문서 과제의 재료·계보(`record.lineage`) |
| `qa` | qa_jsonl(같은 원천, ingest) | 아니오(문서 과제만 하는 원천 — 법령·판례 — 은 없음) | train, carries | 사람 저작 QA 기록 |
| `marks` | clean_marks(prep `cross`) | 예 | 제어 | 학습 QA 위생(`hygiene_fail`·`mask_tag`)·평가 겹침 표시(`item`·`item_answer`)·문서 쪽 구간 표시 — derive 판 3 의 학습 뷰 규칙과 같은 뷰(사본 `prepview` — §8 [source]) |
| `registry` | id_registry(연구용 v0 = `id-registry-study-v0`) | 예 | 제어 | 정제 문서의 부모 판과 같아야 함(`inputs.registry_same`). **산출의 부모로 실리는 보존 목록은 이것 하나** 〔GE161〕 |
| `registry_final` | id_registry(v0.1 = `id-registry-v01`) | 예 | 제어(부모 아님) | v0.1 ⊇ v0 확인 뒤 v0.1 단위로도 거름(D2-0294, 지금 추가분 0 ㉠ `pbench.v01_added.units = 0`). 부모로 싣지 않아 mix 의 「보존 판 같음」(`docs/tools/mix.md` §2 — 입력 산출의 보존 목록 = mix 의 보존 목록)이 볼 보존 목록이 하나로 정해짐 〔GE161〕 |
| `blocklist` | blocklist(v0.1 = `blocklist-v01`) | 예 | 제어 | 학습 차단의 정본 — id 층·파생 층(`norm-1` 열쇠) |
| `near_index` | overlap_index(`near-index-v01`) | 예 | 제어(부모 아님) | 봉인 문항의 근접 색인 — 봉인 묶음을 열지 않고 근접 중복을 거름(§7 B4) |
| `blocklist_gen` | blocklist(`blocklist-gen-v01`) | 아니오 | 제어 | 생성 갈래 봉인 뒤에 더함(지금 산출 없음) |
| `statute` | clean_text_jsonl(법령 `law-clean`) | 아니오(법령 문답·민사 판결 문답·규칙 계산 원천만) | train, carries | 법령 문답의 근거 조 찾기·같은 법령 다른 조(오답 보기)·민사 판결 문답의 「인용 조문이 실제 법령에 있나」(config `qa.civil_prec_qa`)·규칙 계산 규칙표의 근거 조 글 대조(§5.8) |
| `verifiers` | verifier(이 도구 `verifiers` 명령의 산출) | 예 | 제어 | 강화학습 과제의 `verifier_ref`·sha 가 이 묶음 안에 있어야 함 |
| `interp_sheet` | audit_sheet(이 도구 `sheet --frame interp_polarity` 의 산출) | 아니오 | 제어(부모 아님) | 해석례 극성 검수의 정답 열쇠 — config 의 채운 양식과 대조(§5.9). 없으면 T12 전부 보류 〔GE157〕 |
| `calc_sheet` | audit_sheet(`sheet --frame rule_table` 의 산출) | 아니오 | 제어(부모 아님) | 규칙표 검수의 정답 열쇠(§5.9). 없으면 T14 전부 보류 〔D2-0489〕 |

### 3.2 `verifiers` — 입력 없음(정본 패키지의 도구 안 사본에서 만듦)

### 3.3 `sheet` — 틀마다 run 하나

| 틀 | 역할 | 타입 | 무엇 |
|---|---|---|---|
| `interp_polarity` | `sheet_qa`(여럿) · `sheet_clean`(여럿) 〔회차 6〕 | qa_jsonl · clean_text_jsonl(형사·행정 원천) | 해석례 문답과 그 지문(`## 회답` 구간) — 규칙 판정을 정답 열쇠로, 판정자에게는 질의요지·회답 첫 문장만 |
| `rule_table` | `statute` | clean_text_jsonl(`law-clean`) | 규칙표의 근거 조 글 — 판정자에게는 규칙 행·근거 조 글·풀이 예시·공휴일 행(§5.9) |
| (두 틀 공통) 〔회차 6〕 | `marks` · `registry` · `registry_final` · `blocklist` · `near_index` · (`blocklist_gen`) | build 와 같은 경계 재료(§3.1) | §7 「시트 표집 전에도 B1~B5」를 지키는 재료(구현 회차 4 ★7). 시트에는 `qa.llm_generated_policy` 파라미터가 없어 B6 기록 단위 출처 규칙은 기본값(허용 값을 모르는 모델 생성 기록은 뺌 — 보수 쪽). 사후 검사 `trainset.sheet_no_held_out` 이 시트 행의 기록·문서가 보존 단위(v0·v0.1)·차단목록 id 층에 없음을 다시 봄 |

- **역할 이름** 〔회차 6〕: 여럿 입력은 `sheet_qa`·`sheet_clean` — build 의 `qa`·`clean`(하나짜리)과 같은 이름을 둘 수 없음(spine 로더가 `[[consumes]]` 역할 중복을 거부 — 구현 회차 1 ①).
- **권리 행위** 〔회차 6〕: 시트 입력은 `train` 으로 봄(`tool.toml` `statute` 의 `action = { build = "train", sheet = "train" }` — 판정이 학습 재료를 고르는 관문이라 보수 쪽, 선례 없음 — 구현 회차 1 ③). 판 1.1 의 「rephrase·qagen `sheet` 와 같은 값」 문구를 대체.
- **틀 고르기**: run 에 리터럴 자리가 없어 `frame` 은 config `trainset.sheet_frames.<틀>`(배선 값)로 받음 — 틀마다 레시피 단계 하나(§9).
- 보존 단위의 글은 시트에 넣지 않음(§7 B1 을 시트 표집 전에 적용). rule_table 틀에서는 보존·차단 조에 기대는 규칙을 시트에 싣지 않고 장부 `rules_skipped` 로 셈(지금 도로교통법 제94조 보존 → 운전면허 이의신청 규칙 1 개 — §18.8 표 ㉢ 직접 확인은 그 표의 시트).

---

## 4. 출력과 타입 제안

| 명령 | 역할 | 타입 | 꼴 |
|---|---|---|---|
| build | `sft` | **`sft_jsonl`(새, is_a `training_jsonl`)** | 대화 꼴 `messages[{role, content}]`(마지막 assistant) + `meta` |
| build | `rl` | **`rl_tasks`(자리표시를 채움)** | 프롬프트 턴만(마지막 user) + `meta.reward` |
| build | `pref` | **`preference_jsonl`(자리표시를 채움)** 〔D2-0489〕 | `prompt[…]` + `chosen[…]` + `rejected[…]` — MRC 「답 없음」 쌍만(§5.10) |
| verifiers | `bundle` 〔GE145〕 | **`verifier`(자리표시를 채움)** | `verifiers.json` 하나 |
| sheet | `sheet` | `audit_sheet`(있는 타입 그대로) | `sheet.json`·`rows/`·`key/`·`form/judgments.tsv` |

- **산출 역할 이름 `bundle`** 〔GE145〕: 판 1 은 소비(`build` 의 `verifiers`)와 산출(`verifiers` 명령) 양쪽에 같은 역할 이름 `verifiers` 를 썼다. 레코드 부모 선언의 `from` 은 spine 이 **산출 역할부터** 찾으므로(`packages/pmodel-core/src/pmodel_core/spec.py:503`) `rl` 의 부모 `from = "verifiers"` 가 다른 명령의 산출 역할로 해석돼 tool.toml 로드가 실패한다(spec.py:508). 산출 역할은 `bundle`, 소비 역할은 `verifiers`, 산출물 이름은 `trainset-verifiers` 그대로.
- 지금 산출 0 인 과제·역할은 산출물을 비우지 않고 샤드 0 개로 낸다(타입 규약 그대로). 원천에 선호 쌍 재료가 없으면 `pref` 는 샤드 0 개.

### 4.1 types.toml 제안(구현 회차 1 에서 계약 판과 함께 반영 — 지금 파일은 고치지 않음)

분야 어휘 규칙(`pmodel_testing.static._types_toml_hits`)에 맞춰 이름을 중립어로 바꿨다 — 이 블록을 떼어 그 함수로 돌린 결과 **0 건** ㉠(아래 §16 GE144 행에 재는 법) 〔GE144〕.

```toml
[types.sft_jsonl]
status = "v1-draft"   # 생산자 trainset build 계약 판 1.1(docs/tools/trainset.md §4)
is_a = "training_jsonl"
provenance_class = "derived"
summary = "사람 저작 QA·정제 문서·계약 상수 규칙표에서 결정적으로 지은 지시학습 레코드 — training_jsonl 꼴 + meta.task·meta.qa_ref·meta.context"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer, title?}, task{family, form, share_tags[], polarity?, evidence_span?}, qa_ref{qa_id, source} | null, context{doc_id, mode, chars} | null, exposure_key}}"
# task.family ∈ enums.family — mix 의 몫 상한(sft.mix.domain_reading_max 의 문서 독해 = reading)이 읽는 갈래. family 목록을 다른 생산자 목록과 합치는 일은 mix 계약.
# task.form ∈ enums.form. task.share_tags = config 의 몫 이름 목록(생산 때 resolved_config 에 실린 목록) 가운데 이 레코드가 세는 이름(없으면 빈 목록).
# task.evidence_span = [시작, 끝) — assistant 글 안 근거 발췌 구간(코드포인트). 혼합 단계가 분량에서 뺄 수 있게 표시. 발췌가 없으면 null.
# qa_ref = 원천 QA 기록 id(qa_jsonl 의 id) — 문서·규칙표에서 지은 과제는 null. context.mode ∈ enums.context_mode.
# source_doc_id = 지문 문서 id(QA 과제는 기록의 doc_ref.doc_id, 문서 과제는 그 문서, 규칙 계산 과제는 근거 조가 든 문서).
# exposure_key = QA 과제는 "qa:<qa_id>", 그 밖은 "<source_doc_id>#<unit_key 또는 ''>" — 같은 원천 단위가 지시학습·강화학습·선호 쌍·CPT 문답에 몇 번 노출되는지 세는 열쇠(세는 쪽 mix).
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.roles",
          "task.enums"]        # family·form·context.mode 가 enums 안, share_tags ⊆ resolved_config 의 몫 이름 목록, evidence_span 이 assistant 글 길이 안
requires = ["split.no_registered_units", "record.lineage",   # training_jsonl 에서 상속(뜻 그대로)
            "split.no_registered_docs",      # 소비자(mix): parent id_registry 의 단위 가운데 item_key 가 null 인 단위(정책 무관)·exclude_doc 단위의 doc_id 를 source_doc_id 로 가진 레코드가 없음
            "split.no_registered_records",   # 소비자(mix): qa_ref.qa_id 가 parent id_registry 의 kind = record 단위 doc_id(= 기록 id)에 없음
            "split.no_blocklist_hit"]        # 소비자(mix): meta.qa 의 norm-1 열쇠가 parent blocklist 파생 층에 없음, (source_doc_id, unit_key) 가 id 층에 없음

[types.sft_jsonl.enums]
family = ["norm", "case", "reading", "interpretation", "label", "calc"]
form = ["mcq", "open", "polarity", "span", "summary", "cloze", "set", "unanswerable", "date"]
context_mode = ["none", "unit", "doc", "embedded"]

[types.rl_tasks]   # 자리표시를 채움 — training_jsonl 의 is_a 를 두지 않음(마지막 턴이 user 라 messages.roles 를 상속하면 깨짐)
status = "v1-draft"
provenance_class = "derived"
summary = "검증 가능한 강화학습 과제 — 프롬프트 턴 + meta.reward{verifier_ref, verifier_sha256, family, expected, args}"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer, title?}, task{family, form, share_tags[], chance}, qa_ref{qa_id, source} | null, context{doc_id, mode, chars} | null, exposure_key, reward{verifier_ref, verifier_sha256, family, expected, args}}}"
# reward.family ∈ config rl.rlvr_rewards 의 이름 — 검증기 묶음의 별칭표로 대응. task.chance = 무작위·고정 답 전략의 기대 보상(규칙으로 계산 — 생산자 계약 §6.3)
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.prompt_roles",   # role ∈ {system, user, assistant}, system 은 맨 앞만, 마지막이 user
          "reward.fields"]           # verifier_ref 꼴 "<이름>-<정수>", sha 64자리, family 가 별칭표 이름, expected 비지 않음
requires = ["split.no_registered_units", "record.lineage", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit",
            "reward.gold_passes",          # 소비자(rl): expected 를 정답 꼴로 렌더한 글이 그 검증기에서 match = true(생산자 postcheck 가 다시 돌림)
            "reward.verifier_in_bundle"]   # 소비자(rl): (verifier_ref, verifier_sha256) 가 parent verifier 묶음에 있음

[types.preference_jsonl]   # 자리표시를 채움
status = "v1-draft"
provenance_class = "derived"
summary = "선호 쌍 — 같은 프롬프트에 고른 답(chosen)·버린 답(rejected) 한 턴씩 + meta"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, prompt[{role, content}], chosen[{role, content}], rejected[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, pair{kind, chosen_from, rejected_from}, qa_ref{qa_id, source}, exposure_key}}"
# pair.kind ∈ enums.pair_kind. chosen_from·rejected_from = 그 답의 재료 이름(고정 문구 판 이름 또는 원천 필드 이름 — 생산자 계약).
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "pair.roles",       # prompt 는 마지막이 user, chosen·rejected 는 assistant 한 턴, content 비지 않음
          "pair.distinct",    # chosen 글 ≠ rejected 글(NFC·공백 접기 뒤)
          "pair.enums"]
requires = ["split.no_registered_units", "record.lineage", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit"]

[types.preference_jsonl.enums]
pair_kind = ["abstain_preferred", "answer_preferred"]

[types.verifier]   # 자리표시를 채움 — 엔진 설계 §E10 Q-E3 추천 (가)
status = "v1-draft"
summary = "검증기 묶음 — 검증기 패키지 판·검증기 이름-판·소스 sha·보상 갈래 별칭·사전 검증 셋 결과"
files = ["verifiers.json"]
# verifiers.json = {verify_version, tree_digest, verifiers[{ref, family, sha256, deps[], answer_format}], aliases{<갈래>: [ref…]},
#                   probes{<ref>: {n, by_kind{correct, wrong, boundary, adversarial}: {n, pass}}}}
checks = ["verifier.header"]
requires = ["verifier.probes_all_pass"]   # 소비자(trainset build·rl·eval): 모든 검증기의 사전 검증 셋 통과율 = 1
```

설계 범위 안의 결정: ① SFT 는 새 타입(엔진 설계 Q-E6 추천 — 생성 문답·CPT 문답과 타입으로 갈라 mix 가 잘못 읽지 않게; 단 `training_jsonl` 의 자식이라 CPT 자리 막음은 §1.3 ④ 제안) ② `rl_tasks` 는 `training_jsonl` 의 자식으로 두지 않음(마지막 턴 규칙이 반대) — 아키텍처 §6.9.1 의 「L 꼴 하나」 뜻(같은 `messages`·`meta` 뼈대)은 지키되 상속 검사만 따로 ③ **선호 쌍(`preference_jsonl`)을 판 1.1 에서 냄**(판 1 의 「내지 않음」을 뒤집음 — D2-0489 [1]) 〔GE147〕 ④ 보존 대조 요구 둘(`split.no_registered_docs`·`split.no_registered_records`)을 새로 둠 — 상속한 `split.no_registered_units` 의 뜻(derive 가 쓰는 정의)은 바꾸지 않고 덧붙임 〔GE150·GE151〕 ⑤ 이름 바꿈(판 1 → 판 1.1): family `statute` → `norm`, context_mode `article` → `unit`, 주석의 config 키 이름 → 「config 의 몫 이름 목록」 〔GE144〕.

---

## 5. 과제 목록 — 판정자·꼴·보류·건수 어림

건수 표기: **입력** = ㉠ 반입·정제 산출의 셈(`output/ingest/<이름>/<id>/measures.json` 의 `ingest.qa_by_subset`·`qa_by_kind` 또는 records 를 직접 셈, 정제 문서는 `documents/` 를 직접 셈). **보존** = ㉠ `id-registry-study-v0`(승인 판 `8b1408a33847`)의 단위(§7 표 위 셈). **산출** = 표본 실행이 셈(지금 어림은 「입력 − 보존 − 판정 없음」의 상한일 뿐). 판 1 의 수치는 감사가 18개 모두 재현했다 ㉠(감사 문서 「건수 어림」).

| # | 과제(task_name) | 원천·하위 | 판정자(원천 필드) | SFT 꼴 | RL 꼴·검증기 | 보류(세는 이름) | 입력 ㉠ | 보존 ㉠ | 산출 상한 |
|---|---|---|---|---|---|---|---|---|---|
| T1 | `aihub_115_criminal_issue` · `aihub_115_issue` | 115 `issue_qa` — 원천 분류 `class_name` 이 형사A·형사B 면 앞 이름 | `answer.polarity` · 근거 발췌 `evidence[summ_pass]` · 참조조문 `metadata.src.reference_rules` | 질문(+지문 `doc_ref` — **`## 참조조문`·`## 판결요지`·`## 재결요지` 구간과 재결문 `## 이유` 안 「관계법령」 소절을 뺀 글**, §5.2 〔D2-0505 ⑤·D2-0510 ②〕) → 「판단: 긍정/부정 · 근거: <발췌> · 참조조문: <목록>」(발췌 구간을 `task.evidence_span` 에 — §5.7) | **복합** `issue-1`: 극성이 틀리면 0, 맞으면 참조조문 집합 F1 — 극성만이면 우연 50% 라 단독 금지. **115 의 참조조문은 이 과제가 맡고 T8 에 115 를 따로 두지 않음**(같은 기록을 두 과제로 내지 않음) 〔GE159〕 | 극성 unknown(`polarity_unknown`) · 참조조문 해석 실패는 RL 만 보류(`reference_unparsed`) | 63,998(형사 11,821) · 긍정 38,076 / 부정 24,162 / 없음 1,760 · 참조조문 있음 63,074 | 2,233 기록 | SFT ≈ 6.0만 · RL ≈ 6.0만 이하 |
| T2 | `criminal_statute_qa` · `admin_statute_qa` | 형사법·행정법 `law_qa` | 근거 법령 `src.title` + 조 `src.smClass` | 질문(+근거 조 글 `unit` — **Q2-171 잠정 (가)**) → 사람 답 | `statute_article`: 같은 질문, **지문 없음(`none`)** → 「법령 이름 + 조」 정확 일치 `exact-1`(norm article). Q2-171 의 근거 조 글은 SFT 에만 붙고 RL 프롬프트에는 **어떤 경우에도** 붙지 않음 〔GE154〕 | 조 문법 밖(`article_unparsed`) · 법령 원문에서 그 조를 못 찾음(`article_unlocated` — SFT·RL 모두) · 질문에 정답 조가 듦(`answer_in_prompt`, RL 만) | 39,285 / 35,833 | 법령 조 5,585(item) — 그 조를 근거로 한 문답과 보존 조의 오답 보기로 쓰인 조의 문답을 뺌(조 열쇠 `article-1` 대조) | 7.5만 이하 |
| T2′ | (같은 이름, 꼴 mcq) | 위와 같음 | 정답 조 + **같은 법령의 다른 적격 조 3개를 코드가 고름**(v1 교훈 L4, derive §3.1 의 sha256 순서 규칙 그대로) | 4지 보기 → 「<문자>. <조>」 | 넣지 않음(우연 25%) | 같은 법령 적격 조 4 개 미만(`too_few_articles`) | — | — | 표본이 셈 |
| T3 | `mrc_span` · `mrc_boolean` · `mrc_choice` · `mrc_unanswerable` | 016 행정문서 MRC · 151 기계독해 · 017 뉴스 MRC(일반 몫 — config `sft.mix.news_mrc_share`) | `answer.spans`·`answer.label`·`answer.choice_index`·`answer.unanswerable` | 지문(embedded) + 질문 → 답(답 없음은 고정 문구 `abstain-1` — §5.10) | span → `mrc-1` · 「답 없음」은 **실행 몫 규칙**(§6.3 — 「늘 답 없음」 전략의 기대 보상 < 0.25 가 되게 몫을 자름) 〔GE153〕 · boolean·choice 는 RL 넣지 않음, 단 choice 의 정답 글이 지문 스팬이면 보기를 빼 span 과제로 | 원천 표시(`triage.exclude_reason`) · 답 없음 몫 초과(`unanswerable_over_share`, RL 만) | 016: 370,646(답 없음 18,450) · 151: 358,606 · 017: 359,934(답 없음 18,000) ㉠ | 016 만 1,202 | 약 108만(혼합 상한 `domain_reading_max` 는 mix 가 집행) |
| T3′ | `mrc_unanswerable_pair` | 016 · 017(§5.10 추천) | `answer.unanswerable` + `answer.plausible_spans` | (선호 쌍 — `pref` 산출) | — | 그럴듯한 스팬 없음(`no_plausible_span`) | 016 18,450 · 017 18,000 — 모두 그럴듯한 스팬 있음 ㉠ | 016 의 보존 기록 | 답 없음 쌍 ≈ 3.6만 + 반대 쌍 같은 수(§5.10) |
| T4 | `disposition_labels` | 019 판결문(`kind label`) | **주문 문구** `src.disposalcontent`(원천 코드 `disposalform` 은 정답으로 쓰지 않음) → 닫힌 라벨 표(§5.4) | 판결문(머리·주문 구간을 뺀 글) → 라벨 목록 | `set-f1-1`(label) | `disposal_unmapped` · `disposal_unlocated` · `doc_ref_unresolved` | 9,000(doc_ref 미해결 240) | 752 | 표본이 셈 |
| T5 | `charge_names` | 019 형사(`src.caseField = 2`) | 사건명 `src.caseNm` 을 쉼표로 가른 죄명 | **사실 구간만** — 원천 기초사실 칸 `facts.bsisFacts`(문장을 줄바꿈으로 이음, `context.mode = embedded`) → 죄명 목록 〔GE171〕〔회차 6 — 구현 회차 4 ★2: 판결 원문 자르기 대신 원천 칸, eval 「실제 사건 적용」과 같은 재료〕 | `set-f1-1`(charge) | RL: 정답 죄명 가운데 **하나라도** 프롬프트에 그대로 있으면 뺌(`answer_in_prompt` — 죄명 수와 무관) · SFT: 셈만(measure `trainset.answer_in_prompt`) 〔GE171〕 · 사실 구간을 못 찾음(`facts_unlocated`) | 2,626 ㉠(형사 caseField = 2) | 위에 포함 | ≤ 2,626 |
| T6 | `holding_to_summary` | 판례 정제 문서 | `## 판시사항` → `## 판결요지` 구간 | 판시사항 → 판결요지 | 넣지 않음(자유 글) | `section_missing` | 63,691(판시사항 74,077 · 판결요지 66,345 · 정제 제외 973 뺀 뒤) | 판례 문서 4,542 — **문서째**(§7 B1 ①) 〔GE150〕 | ≤ 6.4만 문서 |
| T7 | `holding_polarity` | 판례 | 판시사항 항목 끝 표지 `(적극)`·`(소극)` — **derive §3.2 와 같은 판정**(TS-02) | 쟁점 → 「적극/소극」 | 넣지 않음(우연 50%) | derive 의 탈락 이름 그대로 | (derive 표본 기준) | 위와 같음(문서째) | 표본이 셈 |
| T8 | `reference_articles` | 판례 `## 참조조문` · 019 `relateLaword`(115 는 T1 이 맡음) 〔GE159〕 | 원천 참조조문 글을 조 단위 열쇠로 정규화(§5.5) | 판례: 판시사항 → 참조조문 목록 · **019: 기초사실(T5 와 같은 칸) → 참조조문**(019 에 판시사항이 없음 — 019 실행에서는 QA 경로로 지음) 〔회차 6 — 구현 회차 4 ★3〕 | `set-f1-1`(article) | `reference_unparsed`(RL 만) · 019 `relateLaword` 빈 기록 `answer_missing` · **판례: 정답 조(참조조문 글의 조 열쇠 — `reference_unparsed` 인 글도 읽힌 열쇠 전부) 가운데 하나라도 판시사항에 드러나면 `reference_in_holding`(지시학습·강화학습 둘 — 판정은 아래 「정답 노출 판정」, 규칙 판 `trainset-1.1` → `trainset-1.2`(법령 이름 정규화 대조 — D2-0557 ①, §18.13) 은 이 과제만)** 〔D2-0555 ③ — §18.12〕 | 판례 73,127 문서 · 019 9,000 | 판례 4,542(문서째) · 019 752 | 표본이 셈 |
| T9 | `article_number` | 법령 본문 | **derive §3.1 과 같은 판정**(TS-01) | 4지(derive 와 같은 틀 — 평가 틀과 같아 근접 적중을 파일럿에서 과제별로 잼, §14) 〔GE167〕 · **근접 적중은 걸린 봉인 항목의 법령이 후보 법령과 같을 때만 뺌**(§7 B4 〔D2-0505 ④〕) — 단 주인을 되짚지 못한 항목이라도 같은 법령 보존 조와 밴드가 크게 겹치면 같은 법령 의심으로 뺌 〔D2-0510 ③〕 | 보기 없는 꼴 「「법」에서 「제목」을 정한 조는?」 → `exact-1`(article), **지문 없음** | derive 의 탈락 이름 그대로 | 법령 조 헤딩 205,785(부칙 조 포함) | 5,585 조 + 그 오답 보기 조 | 표본이 셈 |
| T10 | `article_cloze` | 법령 본문 | 조 본문의 **숫자 + 단위 토큰** 하나를 가림 | 가린 조 → 빈칸 값 | `exact-1`(number) | `no_number` · `ambiguous_slot` | 205,785 조 | 5,585 조 | 표본이 셈 |
| T11 | `judgment_qa` · `judgment_sum` · `decision_qa` · `decision_sum` · `interp_qa` · `interp_sum` 〔GE159〕 | 형사법·행정법 `prec_qa`·`prec_sum`·`decision_*`·`interp_*` | 사람 답·요약 | 질문(+`doc_ref` 문서) → 답·요약 | 넣지 않음(자유 글) | `instruction_only` · 답 길이 상한 초과(config `qa.quality.max_answer_chars_sft`) | prec_qa 22,406 · decision_qa 11,915 · interp_qa 4,662 · prec_sum 51,247 · decision_sum 11,080 · interp_sum 3,572 | 형사 1,017 기록 | 표본이 셈 |
| T12 | `interp_polarity` | 형사·행정 해석례(`doc_ref` 의 `## 회답` 구간) | 회답 첫 문장 끝말의 **극성 시작어 목록**(원천 표본으로 정함) | 질의요지 → 「된다/안 된다 + 회답」 | 넣지 않음(우연 50%) | `polarity_undetermined` — **검수 통과 전 과제 전체 보류**(관문 앞까지 지난 후보 전부 `review_pending`, 기준 미달 `review_failed` — §5.9). 검수자 = **두 에이전트 판정 파일**(사람 결정 D2-0520 ② — Q2-170 대체) 〔회차 6〕 | 문답 기준 약 0.8만(형사 120 · 행정 8,114 ㉠) | — | 표본이 셈 |
| T13 | `civil_judgment_qa` | 민사법 QA(`aihub_civil`) **판결 문답 하위만** — 용도 config `qa.civil_qa_uses`(sft·fewshot) | 답이 인용한 조가 **법령 원문에 있음**(config `qa.civil_prec_qa`) · 지시 유형 「법조문 제시」 제외 | 질문(+지문 embedded) → 답 | 넣지 않음(용도에 rl 없음) | `cited_article_missing` · `instruction_type_excluded` · 판결 문답 밖 하위(`subset_out_of_scope` — 판 2 안건) 〔GE159〕 | 90,118 = 판결 문답 82,200 + 그 밖 7,918(결정 문답 2,568 · 결정 요약 1,240 · 판결 요약 3,620 · 해석 문답 296 · 해석 요약 180 · 법령 문답 14) ㉠ | 없음(보존 목록 qa_domain 밖) | ≤ 8.2만 |
| T14 | `deadline_calc` 〔D2-0489〕 | 계약 상수 규칙표 `rule-calc-1`(§5.8) + 법령 정제 문서(근거 조 글) | **규칙표 + 날짜 계산기 `datecalc-1` + 공휴일 표 `holidays-1`** — 원천 필드가 아니라 계약 상수(두 에이전트 판정 통과분 — D2-0520 ② 〔회차 6〕)가 판정자 | 상황(코드 틀) → 풀이(기산일·초일 처리·만료일·휴일 연장·근거 조) + 「답: <날짜>」 | **강화학습 소량 파일럿**(D2-0489 [4]): 같은 상황 → `exact-1`(norm date) | 판정 파일 전 전체 보류(`review_pending`) · **채택되지 않은 규칙만** 보류(`review_failed` — 규칙 단위 채택, §5.9 〔회차 6〕) · 보존·차단 조에 기대는 규칙(`held_out` — 계산 근거 조까지 대조, §7 B1 ②) · 근거 조 글이 규칙표의 지문과 다름(`rule_article_changed` — 시작 전 거부 `input_invalid`) · 공휴일 표 범위 밖 날짜(만들지 않음) | 규칙 10~20 행(D2-0489 [4](가)) | — | 규칙당 상한 × 규칙 수(config — §10) |

**넣지 않는 원천**(precheck `inputs.sources_allowed` → `source_not_allowed`) 〔GE163〕: 신뢰성 벤치(평가 전용 — D2-0095), RAG 문답(생성 출처 불명 — config `qa.unknown_origin = register_only`), RLHF(D2-0082 ①), 외부 벤치·경찰시험 기출(평가 원천), 115 `other_qa`(지문 없는 자유 문답 20,160 ㉠ — 판 2 안건), 민사 민원(`aihub-civil-complaint` — 이 판 과제 목록 밖).

**일반 지시 원천**(oasst2·dolly 등)은 이 판 밖 — 목록 값이 `sft.general_sources: pending`(Q2-019)이라 판 2 안건. 【2026-11-16: 목록은 D2-0501 ① 로 정해짐(config `sft.general_sources` — Q2-019 일반 몫 닫힘); 이 도구가 받을지는 그대로 판 2 안건】

### 5.1 공통 꼴

- SFT: `messages = [{user: <틀 판 tmpl-1 의 지시 + (지문) + 질문>}, {assistant: <정답 꼴>}]`. 원천이 지시 글(`prompt.instruction`)을 배포했으면 그대로 앞에 둠(라벨러 지시 표시가 있는 것은 정제 표시대로 뺌).
  〔2026-11-21 사람 결정 D2-0579 [2] — 이 도구는 바뀌지 않음〕 이 꼴은 그대로 내고, 검증기가 있는 객관식·단답 과제의 응답은 다음 단계(응답 재작성 — `docs/design/two-lines-post-training.md` §2)가 「짧은 근거 + 마지막 줄 `답: …`」로 다시 쓴다(정답 일치분만). 아래 RL 사용자 턴의 답 꼴 지시 글은 그 단계·eval `render-7` 이 같은 글을 쓰는 **정본**이 됨 — 바꾸면 두 곳의 사본 대조가 거부.
- RL: SFT 의 사용자 턴과 **같은 틀**이되 지문 붙임은 과제 표의 RL 칸을 따름(T2·T9 는 `none` — 〔GE154〕) + 끝에 답 꼴 지시 「마지막 줄에 `답: …` 으로 적으세요」. assistant 턴 없음.
- 보기 섞기: derive §3.4 의 sha256 규칙(`shuffle:<seed>:<id>:<보기>`), 정답 자리 분포를 measure 로. 원천 보기 자리(`src_pos`)는 `meta.qa` 에 보존.
- `answer_key_not_in_prompt`(v1 교훈 L6): RL 과제는 정규화한 정답 글이 프롬프트에 있으면 뺌(`answer_in_prompt`). SFT 는 지문 과제(T3·T11)에서 정답이 지문에 있는 것이 정상이라 검사하지 않음 — 지문 없는 SFT 꼴과 T5 만 셈. **지문 과제(`context.mode` = `embedded`·`doc`)의 RL 대조는 질문만**(글자 그대로 지문까지 대조하면 MRC 스팬 RL 이 전부 빠져 §6.3 의 a = 0 이 됨 — 구현 회차 3 ★2; 사후 검사 `trainset.answer_not_in_prompt` 도 같은 규칙). T1·T5 의 RL 몫 이름은 `rl_answer_in_prompt`(지시학습은 셈만) 〔회차 6〕.
- **T2 의 지문 문서** 〔회차 6 — 구현 회차 3 ★1〕: `source_doc_id` = 근거 조가 든 **법령 문서**(statute), `unit_key` = 조 열쇠 — §4.1 주석 「QA 과제는 doc_ref.doc_id」의 예외. 조 단위 보존(§7 B1 ②)이 (문서, 조)로 그대로 걸리고 `record.lineage` 가 statute 부모로 닫힘. 기록의 `doc_ref` 문서(원천 안 법령 글)는 문서째 보존 대조에만 씀(학습 뷰 빠짐은 보지 않음 — law-clean 과 중복이라 prep 이 중복으로 빼 거짓 B5 가 됨).
- **판례 참조조문(T8) 정답 노출 판정** 〔사람 결정 D2-0555 ③ — 구현 §18.12〕: 위 `answer_key_not_in_prompt` 는 정답 목록 **전체 글**이 프롬프트에 그대로 있을 때만 걸려, 판시사항에 정답 조 **하나**가 든 문항(승인 강화학습 산출 48,928 가운데 8,677 · 지시학습 69,735 가운데 16,030 — eval §23 ㉢, 이 계약의 건조 실행이 다시 잼 §18.12)을 놓쳤다. 판례 T8 후보는 정답 조 열쇠(`reference_keys` — §5.5) 가운데 **하나라도** 판시사항에 드러나면 지시학습·강화학습 모두 `reference_in_holding` 으로 뺀다. 「드러남」 = ① `article_keys(판시사항)` 와 열쇠가 겹침 또는 ② 공백을 뺀 판시사항에 「<열쇠의 법령 이름><제N조>」가 글자 그대로(뒤에 「의M」 없이 — 「제3조의2」 는 제3조가 아님). ② 가 필요한 까닭: 줄글에서 `article_keys` 는 조 앞 낱말을 통째로 법령 이름에 붙여 ① 만으로는 노출을 놓침(① 만이면 1,024). 이 도구는 여기에 ③ **참조조문 글 전체**가 판시사항에 그대로(정규화 norm-1 — `answer_in_prompt` 와 같은 정규화, 바로 뒤가 숫자·「의<숫자>」가 아님)인 것도 더한다(`build.whole_in_holding`) — 괄호 연혁이 든 옛 법령 이름(「구 조세감면규제법(1981.12.31 법률 제3481호로 개정되기 전의 것) 제4조의10」)은 `article_keys` 가 「제N호」를 떼어 열쇠 이름이 판시사항 글과 어긋나 ①② 가 놓침(건조 실행 실측 지시학습 118 — §18.12). **〔사람 결정 D2-0557 ① — 판정 규칙 판 `prec-leak-2`, 구현 §18.13〕 ③′ 정규화 대조**: 판시사항의 조 언급마다 앞 이름 문맥을 읽어, 정규화한 이름 문맥이 정규화한 정답 법령 이름으로 끝나고 조가 같으면 드러남. 법령 이름 정규화 = **띄어쓰기 없는 꼴**(공백을 비교에 쓰지 않음 — 사람 지시 「법령이름은 경찰기출문제에서 사용한 것을 참고하여 띄어쓰기가 적용되지 않도록」) · 괄호 안(개정 연혁·닫히지 않은 괄호) 지움 · 따옴표(「」『』‘’“”)·가운뎃점 지움(따옴표 너머 이름을 읽음) · 앞 열거 표지([1]·가.·/)·이음(및·와·항·호·「제N의M호」) 뗌 · 「구」「신」 접두 뗌 · 이름 뒤 조사(이·가·은·는·의·상·에서·에) 하나 허용 · 「제」 없는 조 표기(「형법 195조」)도 조 언급. 판시사항 쪽 「같은 법」「동법」(+시행령·시행규칙) = 앞 조 언급의 이름(시행령·시행규칙·부칙 뗌) + 접미 — 그 사이가 줄글이면 그 줄글에 정답 법령 이름이 들어 있을 때 같은 법 · 이름 없는 이음(「, 제5조」)은 앞 이름 이어받음 · 「부칙 제N조」 = 앞 이름 + 「부칙」(본칙 조와 섞지 않음). 정답 쪽 열쇠 = `reference_keys` 열쇠 ∪ 참조조문 글 전체를 같은 규칙으로 읽은 열쇠(`ref_leak_keys` — 괄호 연혁이 깨뜨린 이름·「같은 법」·부칙 조까지). ①②③′ 의 **정본 = eval `pmodel_eval/precleak.py`**(떼어 둔 몫 판례 참조조문·115 쟁점 판단의 노출 판정 — eval.md §21.3·§23·§23.1; 판 `prec-leak-1` 때는 `heldsuite.prec_answer_in_prompt`), 이 도구의 `precleak.py` 는 **바이트 같은 사본**(시험 `tests/test_trainset_t8_leak.py` 가 두 모듈 바이트를 대조 — 정본이 바뀌면 실패해 알림; 의존하는 검증기 사본 `norms.py` 바이트도 같은 시험이 대조). 019 의 같은 이름 과제(QA 경로 — 지문이 기초사실)에는 이 판정을 하지 않는다(D2-0555 ③ 범위 = 판례 원천). 장부의 `reference_in_holding` 칸은 판례 T8 이 돈 실행의 `reference_articles.*` 와 합계에만 둔다(다른 과제·원천에 0 을 적으면 「재어 보니 0」으로 읽히므로). T8 레코드의 `meta.rule_version` = ~~`trainset-1.1`~~ → **`trainset-1.2`**(판정 규칙 판 `prec-leak-2` — D2-0557 ①; 나머지 과제는 `trainset-1` 그대로).

### 5.2 지문 붙이기(`context.mode`)

`embedded`(MRC·민사 — 기록 안 지문), `doc`(판결·결정·해석례 문답 — `doc_ref` 문서 전체, 정제 표시의 학습 뷰 구간을 뺀 글), `unit`(법령 문답 SFT — 근거 조 하나의 글, Q2-171 (가) — D2-0523 으로 확정 · 규칙 계산 SFT — 「참고 조문」 = 규칙 행이 인용한 **항**의 글(편·장·절 제목 줄은 뗌), §5.8) 〔GE144〕〔회차 6〕, `none`. 019 죄명·참조조문(T5·T8)은 원천 기초사실 칸을 `embedded` 로 붙임(판결문 자르기가 아님 — §5 표) 〔회차 6〕. 이 도구는 글자 수만 기록(`context.chars`) — 자르지 않음(자르면 정답 근거가 잘릴 수 있어 그 판단은 mix·sft). **예외 — 115 쟁점(T1)의 지시학습 지문은 `## 참조조문`·`## 판결요지`·`## 재결요지` 구간(헤딩 줄부터 다음 `## ` 헤딩 앞까지)과 재결문 `## 이유` 안 「관계법령」 소절을 뺀 글**(정답 참조조문 44% 가 지문에 그대로 있어 베끼기를 가르침 — 사람 결정 D2-0505 ⑤, 재결문의 `## 재결요지`(결론)·`## 이유` 의 관계법령 소절은 D2-0510 ②). 「관계법령」 소절 = `## 이유` 안에서 번호 표지(`4.`·전각 `４.`) 또는 한글 표지(`가.`)로 시작하는 40자 이하의 줄에 「관계법령」(띄어 쓴 「관계 법령」 포함)이 든 것부터, 같은 종류의 표지로 시작하는 다음 줄(`5. 인정사실`·`나. 판 단`; 한글 표지 소절은 번호 표지 줄 `5. 결 론` 에서도)이나 법 조문 인용이 아닌 `(1) …` 줄(인정사실·판단이 표지 없이 이어진 문서)이나 다음 `## ` 헤딩 앞까지(번호 표지 소절 안의 `가.` 목록은 소절의 일부 — 한글 표지 소절 안의 `1)` 줄도). `context.chars` 는 뺀 뒤의 글자 수, 뺀 몫은 measure `trainset.evidence_chars.<과제>.sections_cut{n, chars}`, 사후 검사 `trainset.sections_cut` 이 헤딩 줄이 남지 않았는지, 뺀 글에 같은 판정을 다시 대어 더 뺄 소절이 남지 않았는지 다시 봄. 강화학습 프롬프트는 처음부터 질문만(지문 없음)이라 이 구간이 없음.

### 5.3 경찰 몫 표지 — 사람 결정 D2-0491 ② 「sftgen 과 같게」(GE162 결정됨)

`task.share_tags` 는 config `sft.mix.police_share_targets` 의 이름을 그대로 씀. 이 도구가 쓰는 이름 목록을 파라미터 `share_tags_known` 으로 받고(sftgen 과 같은 이름), 이 도구가 쓰는 이름이 그 목록에 없으면 precheck `params.share_tags_known` 이 `share_tag_unknown` 으로 거부 〔GE163〕.

| 이름 | 세는 것 | 상태 |
|---|---|---|
| `criminal_statute_qa` | T2 형사 전부 | 지금 config 에 있음(D2-0119 ① → D2-0487 ⑦ 「확대」가 이어받음) |
| `aihub_115_criminal_issue` | T1 형사 | 지금 config 에 있음 |
| `admin_statute_qa_police`(새 — D2-0491 ②) | T2 행정 가운데 원천 필드 `metadata.src.ministry` 를 쉼표로 나눈 값 하나가 `police_ministries` 안인 기록 | **결정됨** — config 목록에 이름을 더하는 일은 회차 3 전 조율자(값은 결정으로 정해짐) |

**결정(D2-0491 ②)**: 행정법 법령 문답 가운데 경찰청 소관 법령의 문답을 경찰 몫으로 셈(sftgen 과 같은 기준 — 설정의 경찰 소관 부처 목록). 실측 ㉠(반입 산출 `aihub-admin-qa/926dc93a912f`·`aihub-criminal-qa/6e1e8df4a628` 의 `law_qa`, `metadata.src.ministry`): 행정 — 쉼표로 나눈 값에 「경찰청」이 있음 **781** · 값 전체가 「경찰청」 738(감사의 738 은 이 셈과 같음) / 형사 — 998 · 722.
- 판정 규칙은 sftgen 과 같게 「쉼표로 나눈 값이 목록 안」(값 전체 일치가 아님) — 그래서 이 도구가 세는 수는 **781** 이다. 장부 D2-0491 ② 의 「738」은 값 전체 일치 셈이라 sftgen 규칙과 다르다(조율자가 장부 문구를 볼 일 — 규칙은 sftgen 과 같게가 결정의 뜻). 형사는 D2-0487 ⑦ 이 「확대」라 지금대로 전부 셈(소관으로 좁히지 않음).
- 반영: config `sft.mix.police_share_targets` 에 `admin_statute_qa_police` 를 더함(회차 3 전 조율자) + 이 도구 파라미터 `police_ministries` ← `synth.generation.pilot.police_ministries`(sftgen 과 같은 키 — 값 한 곳).

### 5.4 019 주문 라벨 표(T4)

- 주문 구간: 정제 문서에서 줄 `주문` 다음부터 `취지`·`청구취지`·`이유` 줄 앞까지(원천 판결문 꼴의 구조 줄 — 표본 실행이 비율을 셈). 프롬프트에서는 이 구간과 **문서 머리(사건명 줄 포함)** 를 지움.
- 라벨은 **원천 필드 `disposalcontent` 의 문장마다** 닫힌 정규식 표로 매김(형사·상소·민사·행정 라벨 + 라벨 없는 「부수」 문장). 표에 안 맞는 문장이 하나라도 있으면 그 기록은 보류(`disposal_unmapped`).
- 표의 판 = `disp-1`(계약 상수). 첫 값은 구현 회차 4 의 **원천 표본(형사·민사·행정 각 100)** 에서 확정하고, 보류율을 measure 로 냄.

### 5.5 조 열쇠 정규화(T1·T2·T8·T9·T10·T14 공통, `article-1`)

`<법령 이름> 제N조(의M)` → 열쇠 `"<법령 이름 NFC, 공백 제거>|제N조[의M]"`. 항·호는 열쇠에서 뗌. 「동법」「같은 법」은 바로 앞 법령 이름을 이어받음, 「동법시행령」은 앞 이름 + 「시행령」. 별표·부칙 인용은 열쇠를 만들지 않고 셈(`reference_annex`). 이 정규화는 검증기 패키지 `pmodel-verify` 의 공용 정규화 모듈이 정본 — 도구와 강화학습 보상이 같은 함수(§6.2 — 지문은 공용 모듈까지 포함, GE158).

### 5.6 클래스 균형

T1·T7·T12·`mrc_boolean` 의 극성 비율은 **Q2-169 — 잠정 (가) 원천 비율 그대로 + 기록**(D2-0489). 표지별 수를 measure `trainset.polarity` 로. 강화학습에는 이진 과제를 단독으로 넣지 않으므로(§6.3) 균형은 SFT 쪽만의 물음.

### 5.7 115 근거 요약 몫 표시(D2-0284 ②) 〔GE156〕

T1 SFT 의 assistant 글 안 「근거: <발췌>」 부분의 구간을 `meta.task.evidence_span = [시작, 끝)`(코드포인트)로 적음. 혼합 단계는 이 구간을 토큰으로 세어 분량에서 뺄 수 있음(mix 계약 안건). 발췌를 싣지 않는 과제는 null. measure `trainset.evidence_chars`(과제 → 레코드 수·글자 합).

### 5.8 규칙 계산(기간·기한) 과제 T14 〔D2-0489 [1]·[4]〕

v1 은 이 꼴(날짜 계산)을 가장 많이 만들었지만 합성 사건 시간표 위라 사건 자체가 틀렸다(㉡ `docs/research/2026-11-15_v1-data-plan-comparison.md` §3 후보 A). 이 판은 **규칙표가 틀리면 전 과제가 틀린다**는 전제로 규칙표를 계약 상수 + 검수 관문으로 묶는다(검수자 = 두 에이전트의 독립 판정 파일 — 사람 결정 D2-0520 ①②, 첫 적용 D2-0524 〔회차 6〕). v1 의 대응 모듈 `dsm/pipeline/stages/s03_augment/_s03lib/procedure.py`(읽기만 — D2-0054)는 공휴일 표 없이 「초일 1일 산정·공휴일 산입」 규칙만 썼다 — 구현자는 그 처리와 이 계약의 차이를 회차 메모에 적는다.

| 부품 | 계약 | 판 |
|---|---|---|
| **규칙표** | 데이터 모듈 `tools/trainset/src/pmodel_trainset/rules_calc.py`(계약 상수). 행 **10~20 개**(D2-0489 [4](가)). 행마다 `{rule_id, 법령 이름, 기간 조 열쇠(article-1), 기간 값·단위(일·월·년만 — 시간 단위 규칙은 이 판 밖), 기산점 종류, 초일 산입 여부, 말일 휴일 처리(연장/불연장), 계산 근거 조 열쇠 목록, 근거 조 글 sha256, 틀 id 목록(≥ 4)}`. 후보 갈래(값은 회차 5 에서 법령 정제 문서를 읽어 채움 — **이 문서에 기간 값을 적지 않음**): 수사·구속 기간, 상소·항고 제기 기간, 공소시효, 행정심판·행정소송 제기 기간, 과태료·범칙금 납부 기한. 계산 근거 조 후보: 민법의 기간 계산 조(초일 불산입·만료점·역에 의한 계산·말일 공휴일), 형사소송법의 기간 계산 조(시효·구속기간 초일 산입 예외·말일 공휴일·토요일), 형법의 기간 계산·형기 기산 조. **회차 5 결과** 〔회차 6〕: 행 목록의 정본은 `rules_calc.py`(행·인용 조 수와 넣지 않은 갈래의 까닭 — 구속기간·공소시효 등 — 은 그 모듈 머리와 §18.8 ①). 이 문서는 값을 다시 적지 않음 | `rule-calc-1` — 행 하나라도 바꾸면 새 판(`rule-calc-2`)이고 검수 시트를 다시 |
| **날짜 계산기** | `datecalc.py` — 순수 함수(표준 라이브러리 `datetime` 만). 입력 = 규칙 행 + 기산일 → 만료일 + 풀이 단계 목록(초일 처리·역 계산·휴일 연장 여부). 월·년 기간은 역에 따라(해당 일 없으면 그 달 말일 — 근거 조는 규칙 행에) | `datecalc-1` |
| **공휴일 표** | 데이터 모듈 `holidays.py` — `{연도: [날짜, 이름, 출처]}`. 출처 = 「관공서의 공휴일에 관한 규정」(대통령령 — 고정 공휴일·대체공휴일 규칙)과 그 개정·임시공휴일 지정(관보), 음력 공휴일의 양력 날짜는 같은 규정의 해마다 날짜. **권리**: 법령·관보 원문과 날짜 사실이라 학습 사용 제약은 없을 것으로 보지만, 원문 확인과 출처 표기는 **researcher 조사 요청(조율자 경유 — 비차단)**. 표 범위 연도 밖의 기산일·만료일은 만들지 않음(시작 전 상수 검사). **범위 = 2021~2024 년**(계약 상수 — 임시공휴일·선거일·대체공휴일 규칙이 해마다 바뀌어 지난해 날짜를 지금 규정으로 다시 계산할 수 없으므로 해마다 날짜를 적은 표; 음력 공휴일 원문 대조는 researcher 요청 그대로 — 비차단, 판정 시트의 공휴일 행을 두 에이전트가 판정) 〔회차 6 — §18.8 ②〕 | `holidays-1` |
| **상황 문장** | **코드 틀만**(모델 생성 0 — 원칙 9). 틀 = `{역할 일반명, 사건 종류, 기산일}` 자리를 가진 고정 문장(사람 이름·가공 인명 없음 — v1 교훈). 기산일은 **창 2021-04-01~2023-10-31 의 평일**(토·일·공휴일 제외 — 행정기본법 시행 뒤라 행정 기간 계산 근거가 그날에 있었고, 1 년 + 휴일 연장도 표 끝 안에 듦; 선고·통지가 휴일인 상황을 만들지 않음. 그 결과 7 일 규칙은 말일 연장이 드묾) 가운데 sha256(`calc:<seed>:<rule_id>:<틀 id>:<날짜>`) 순으로 결정적으로 고름(판 1.1 의 `<k>` 대신 **날짜를 열쇠로** — 같은 틀·같은 날짜가 두 번 나오지 않음). 틀은 모든 규칙 공통 다섯 〔회차 6 — §18.8 ③④〕 | `tmpl-calc-1` |
| **틀 반복 상한**(v1 「같은 질문 31,364 회」 교훈 ㉡ 위 조사 문서) | 계약 상수: 규칙마다 틀 ≥ 4 · 틀마다 과제 수 ≤ ⌈규칙당 상한 / 틀 수⌉ · **같은 프롬프트 글 0 쌍**(postcheck `trainset.calc_prompt_unique`). measure `trainset.rule_calc`(규칙 → 틀 → 수, 휴일 연장이 일어난 수, 같은 질문 줄기 최대 반복 수) | — |
| **검수 관문** 〔회차 6〕 | `sheet --frame rule_table` → **두 에이전트가 따로 판정**(D2-0520 ②) → 판정 파일(JSONL — §5.9)을 config 가 가리킴. 기준 = 계약 상수 「틀림 0」을 **규칙 단위로**: 공휴일 행 전부 「맞음」 + 그 규칙의 규칙 행·풀이 예시 행이 판정자 모두에게 「맞음」인 규칙만 채택 — 한 행이라도 틀림·모름이면 **그 규칙의 과제만** `review_failed`(다른 규칙은 그대로), 채택 0 이면 관문 상태 failed. 공휴일 행이 하나라도 「맞음」이 아니면 T14 전부 보류. 판정자 수는 config `trainset.rule_calc.reviewers`. 판정 파일이 없으면(경로·sha null) T14 후보 전부 `review_pending` — 「후보 전부」= 경계·과제 판정을 다 지난 후보(관문은 마지막에 붙음 — 장부가 「검수만 통과하면 나올 수」를 보여 줌, 구현 회차 4 ⑤) | — |
| **강화학습 소량 파일럿** | 같은 상황의 RL 과제를 `exact-1(norm = date)` 로. 크기는 config `trainset.rule_calc.per_rule_max`(사람 값 — §10). rl 쪽 과제 목록 등록은 **rl 계약 안건**(지금 `recipes/police/config/rl.yaml` 에 과제 목록 키가 없음) | — |
| **시작 전 검사** | `inputs.rule_articles_present`: 규칙 행의 기간 조·계산 근거 조가 입력 법령 정제 문서(law 실행의 `clean` = law-clean, 주면 `statute` 도 — 〔회차 6〕)에 있고 그 조 글 sha256 이 규칙 행의 값과 같음 — 다르면(법령 개정·정제 판 변경) `input_invalid`(규칙표 새 판·재검수 안내) | — |

꼴: SFT 사용자 턴 = 틀 상황 + 「<사건 종류>의 <기간 이름>이 끝나는 날은?」(+ 근거 조 글 `unit`), assistant = 풀이 단계(기산일 → 초일 처리 → 만료일 → 휴일이면 연장 → 근거 조) + 「답: YYYY-MM-DD」. RL 사용자 턴 = 같은 상황(근거 조 글 없음) + 답 꼴 지시. 우연 정답률 ≈ 0(열린 날짜). family `calc`, form `date`, `source_doc_id` = 기간 조가 든 법령 문서 id, `unit_key` = 기간 조 열쇠 — 그래서 §7 B1 의 법령 조 보존(5,585 조)과 B1′ 이 그대로 걸림(보존 조에 기대는 규칙 행은 과제를 내지 않고 `held_out` 으로 셈). **계산 근거 조(다른 법령 문서의 조 포함)도 보존·차단 대조**(구현 칸 `also_units` — 보수 쪽) 〔회차 6 — §18.8 ⑤〕. 레코드 id = `deadline_calc:<문서>:<조>:<규칙>:<틀>:<기산일>`, `group_id` = `calc:<규칙>`.

### 5.9 검수 관문 — 해석례 극성(T12)·규칙표(T14) 〔GE157〕〔회차 6 — 두 에이전트 판정 파일, D2-0520 ①②〕

사람 결정 D2-0520 ①: 에이전트 판정은 **고정 데이터 파일**(판정·모델·시각·지시문 해시)로 남기면 검수에 쓸 수 있다 — 실행 단계는 그 파일만 읽고(실행 때 에이전트 없음 원칙 유지), 두 에이전트의 독립 판정이 기본. ② 규칙표·해석례 극성 100 둘 다 두 에이전트로. 판 1.1 의 「사람 검수」는 이 관문의 한 꼴(사람 TSV)로 남는다.

| | 해석례 극성 | 규칙표 |
|---|---|---|
| 시트 | `sheet --frame interp_polarity` — 형사·행정 해석례 기록에서 sha256(`sheet:<seed>:<기록 id>`) 순 앞 **`sample_n`** 개(config). rows = 질의요지 본문·회답 첫 문장, key = 규칙 판정(시작어·극성·판정 판) | `sheet --frame rule_table` — rows = 공휴일 해마다 1 행 · 규칙 행(기간·기산점·준용·초일·역 계산·말일 처리·상황 문장, 근거 = 인용 조마다 법령 정제 산출물 content_id·문서 id·조 글 sha256·인용 항·조 글 전문) · 규칙마다 풀이 예시 3(연장 규칙은 연장이 일어난 예 먼저) · key = 기산일·계산기 결과·판(rule·datecalc·holidays·templates) |
| `audit_sheet` 칸 | `sheet.json.model` = **null**(규칙 판정 — 이 도구의 `sheet.fields` 가 받음, 회차 4 확인), `counts.accepted` = 행 수 · 나머지 셋 = 0. row_id = `r<순번 5자리>-<기록 id 지문 6자>`(다른 시트의 양식이 조용히 맞아 들지 않게) | 같음 |
| 판정 파일 | **에이전트 판정 JSONL**(파일 첫 글자가 `{`): 줄마다 닫힌 키 `{row_id, verdict, basis, judge, model, judged_at, prompt_sha256}` — verdict ∈ 된다·안 된다·불명, 판정자(`judge`)마다 시트 모든 행 한 줄씩(두 판정자면 행 수 × 2 줄을 한 파일에). 사람 TSV(머리 줄 `row_id·verdict·error_kind·reviewer`)도 그대로 받음 | **에이전트 판정 JSONL 만**: 같은 닫힌 키, verdict ∈ 맞음·틀림·모름, basis 비지 않음 |
| 파일 자리 | `recipes/police/reviews/trainset/<틀>-<시트 content_id 앞 12>.jsonl`(+ 판정 지시문 사본 `.prompt.txt`). ~~지금 `.gitignore` 의 `reviews/` 에 걸려 이 기계에만 있음 — 그래서 경로·sha 는 `config.local.yaml` 에 적고 `config.yaml` 은 null~~ → **저장소에 실음**(`.gitignore` 의 `!recipes/police/reviews/` 예외) · 경로·sha 는 공용 `config/trainset.yaml` 〔D2-0528 ⑤ — Q2-181 닫힘, 커밋 75e4196〕 | 같음 |
| config | `trainset.interp_polarity_gate = {sample_n, reviewers, max_error_rate, filled_path, filled_sha256}` — 앞 셋은 Q2-170 잠정값(D2-0489 → D2-0520 ② 로 검수자 = 두 에이전트, 「2」를 두 판정자로 읽음 — D2-0523 정리), 뒤 둘은 판정 뒤 적음(그 전 null → T12 전부 보류) | `trainset.rule_calc = {per_rule_max, reviewers, filled_path, filled_sha256}` — 틀림 허용 0 은 계약 상수(판 1.1 의 `rule_calc.review` 묶음은 없음 — 평평한 네 잎) |
| 시작 전 검사(`inputs.review_passed`) — **맞물림 오류**: `review_mismatch`(exit 2, 실행 멈춤) | 경로·sha 한쪽만 적음 · 양식 sha256 ≠ config · 양식이 있는데 입력 시트(`interp_sheet`) 없음 · 시트 틀이 다름 · 시트를 지은 판정 판(key 의 `rule`) ≠ 이 도구 `pol-1` · 줄·머리 꼴 · 판정자마다 행 집합 ≠ 시트 · 판정자 수 < `reviewers` | 같은 맞물림 + 시트를 지은 판(rule·datecalc·holidays·templates) ≠ 지금 · **시트 열쇠 `expected` 를 지금 표로 다시 계산해 다름**(판을 올리지 않고 표를 고친 것) |
| **기준 판정**: 맞물림이 맞으면 실행은 계속 | 판정자 가운데 한 사람이라도 규칙 판정과 다른 비율(「불명」도 다름으로 셈) > `max_error_rate` → T12 만 `review_failed`. D2-0520 ① 의 「두 판정 일치분만 채택」은 이 틀에서 **판정자마다 상한을 따로 지킴**으로 읽음(두 판정자가 서로 다른 행은 적어도 한 판정자의 다른 비율에 들어가므로 더 엄격) — 행을 고르는 관문이 아니라 규칙 전체의 통과 관문이라서 〔회차 6 — 감사 GE173〕 | 규칙 단위 채택(§5.8) — 채택 안 된 규칙의 과제만 `review_failed` |
| 못 넘으면 | Q2-170 ③(D2-0520 ② 뒤에도 그대로) — 시작어 목록을 한 번 고쳐(새 판) 새 시트로 다시, 그래도 넘으면 과제 보류로 보고 | 틀린 행을 고쳐 새 판 → 새 시트 → 재판정(행을 빼는 것도 새 판) |
| measure `trainset.review.<과제>` | {status, sheet, rule, sample_n, reviewers_required, max_error_rate, reviewers, error_rate{판정자: 비율}, rows, form, judges{판정자: {lines, verdicts, model[], prompt_sha256[], judged_at{min, max}}}, passed?, why?} | {status, sheet, rule·datecalc·holidays, reviewers_required, reviewers, rows, form, judges, rules_adopted[], rules_rejected{규칙: 행[]}, holidays_ok, passed?, why?} |

- **판 1.1 문안의 부딪힘 정리** 〔회차 6 — 구현 회차 4 ★6〕: 판 1.1 의 이 표는 「하나라도 어긋나면 T12 만 보류(실행 계속)」라 적었고 §8.3·TS-21 은 「sha·행 집합·검수자 수가 어긋나면 `review_mismatch`(exit 2), 기준 미달은 그 과제만 보류」라 적었다. **§8.3·TS-21 을 따른다** — 위 표의 「맞물림 오류」와 「기준 판정」 두 줄이 그 경계. 이유: 맞물림이 틀린 것은 config·파일 손질의 실수라 조용히 보류하면 원인이 가려지고, 기준 미달은 정상적인 검수 결과다.
- 상대 경로는 실행 위치(저장소 뿌리) 기준(eval formcheck 선례).
- **실행 열쇠** 〔회차 6〕: 판정 파일 경로·sha 가 config 에 들어가므로 판정이 바뀌면 이 단계의 실행 열쇠가 바뀐다(앞 단계는 낡지 않음 — 설계 §2.3 규칙 10). 단 지금 파라미터 모델은 **build 의 모든 원천 run 이 관문 두 덩이(`interp_polarity_gate`·`rule_calc`)를 필수로 받으므로**(규칙 계산·해석례 극성 과제가 없는 원천도), 판정 경로를 적는 순간 build run 열 개가 모두 「낡음: 설정 변경」이 되고, 해석례 시트 run 도 `interp_polarity_gate` 덩이(표본 크기를 읽음)를 통째로 받아 함께 낡는다. → build 는 실행 순서로 피함(§9.1 — 판정 파일을 config 에 적은 **뒤** 전체 build). **해석례 시트는 피할 수 없음**(판정은 시트가 나온 뒤라): 판정 경로를 적은 뒤 시트를 한 번 다시 돌려 승인함(행·row_id 는 같아 관문은 그대로 통과 — §9.1 ③′) 〔감사 GE172〕. 구조 고침은 구현 안건(§15 회차 6 행 ②).

### 5.10 MRC 「답 없음」 쌍(T3′ — `preference_jsonl`) 〔D2-0489 [1]·GE147〕

- **재료**: `answer.unanswerable = true` 이고 `answer.plausible_spans` 가 있는 기록 — 016 18,450 · 017 18,000(모두 그럴듯한 스팬 있음 ㉠ `aihub-mrc016-qa/4a20afd47c07`·`aihub-news-mrc-qa/d29454cbd011` 직접 셈). config `qa.mrc_unanswerable_pairs: true` 가 켜는 스위치.
- **꼴**: prompt = T3 SFT 와 같은 사용자 턴(지문 + 질문) · `abstain_preferred` 쌍 = chosen 고정 문구 `abstain-1`(T3 SFT·RL 의 「답 없음」 답과 같은 문구 — 계약 상수) / rejected = 그럴듯한 스팬(여럿이면 sha256 순 첫째) · **`answer_preferred` 반대 쌍** = 같은 run 의 답 있는 스팬 과제에서 sha256 순으로 같은 수 — chosen 원천 정답 스팬 / rejected `abstain-1`.
- **반대 쌍을 같은 수로 두는 까닭(설계 범위 안의 결정)**: 「답 없음」만 고르게 가르치면 선호 학습이 기권 쪽으로 기운다(v1 계약이 인용한 Tülu 3 의 「RLVR 뒤 기권 하락」 관측의 반대 방향 위험 ㉡ 위 조사 문서 §3 후보 C). 섞는 무게는 mix·rl 이 정함.
- **017 포함 — 추천: 넣음**: 이유 한 줄: 기권은 분야와 무관한 능력이고 재료가 사람 저작으로 016 과 같은 꼴(그럴듯한 스팬)이라 재료가 두 배가 됨 — 017 은 일반 몫이므로 mix 가 일반 몫으로 셈(config `sft.mix.news_mrc_share`). 대안: 016 만(지금 config 주석 「지금 값의 범위는 016」). config 주석은 「포함 여부는 derive 계약에서」라 적혀 있어 이 계약이 정할 자리 — **사람 확인이 필요한 값이 아니라 범위 해석**이지만 바꾸면 산출이 두 배가 되므로 보고에 적음.
- **노출 규칙**: 같은 기록이 SFT(`mrc_unanswerable`)·RL(답 없음 몫 안)·선호 쌍에 함께 쓰일 수 있음 — 세 산출 모두 `exposure_key = "qa:<기록 id>"` 로 같은 열쇠를 적고, 몇 번 쓸지는 mix·rl 이 셈·상한(mix·rl 계약 안건). 한 산출 안에서는 기록마다 한 번.

---

## 6. 검증기 — `packages/pmodel-verify` 등록 목록(판 vf-2)

### 6.1 목록

정본 규약은 엔진 설계 §E6(이름 `<이름>-<정수 판>`, 동작을 바꾸면 새 이름, 레코드에 `verifier_ref`·`verifier_sha256`). 모든 검증기는 **답 줄 추출 `answer-line-1`** 을 먼저 거침: 출력의 생각 구간(`<think>…</think>`)을 버리고, 마지막 `답:` 줄의 뒤 글만 읽음(없으면 match = false, `detail.reason = no_answer_line`). 지금 정본에는 `qa-roundtrip-1` 하나뿐이다 ㉠(`packages/pmodel-verify/src/pmodel_verify/__init__.py` REGISTRY) — 아래 여섯은 모두 vf-2 에서 새로 듦.

| 검증기 | 갈래(config `rl.rlvr_rewards`) | 판정 | 쓰는 과제 | 우연 정답률 |
|---|---|---|---|---|
| `exact-1` | exact_match | 정규화 뒤 같음. 인수 `norm` ∈ {`text`(NFC·공백 접기·앞뒤 문장부호), `number`(`numnorm-1` — 쉼표·한글 수 단위 「만·억」·전각 숫자), `article`(§5.5 `article-1`), **`date`(`datenorm-1` — 「2024-03-05」·「2024. 3. 5.」·「2024년 3월 5일」·전각 숫자를 ISO 날짜로, 연도 없는 날짜·있지 않은 날짜는 match = false)** 〔GE147·D2-0489〕} | T2 RL·T9 RL·T10·**T14 RL** | 열린 답이라 ≈ 0 |
| `set-f1-1` | set_f1 | 답 줄을 항목으로 가르고(인수 `item` ∈ {`article`, `label`, `charge`}) 정규화 열쇠 집합의 F1. **match = F1 이 1**, score = F1 | T4·T5·T8 | 낮음(§6.3) |
| `issue-1` | set_f1 | 답 줄 「판단: 긍정|부정 / 참조조문: …」 — 판단이 틀리거나 둘 다 쓰면 0, 맞으면 참조조문 `set-f1-1(article)` 점수 | T1 | 낮음 |
| `mrc-1` | exact_match | 기대가 스팬이면 `exact-1(text)` 로 스팬 중 하나와 같음, 기대가 「답 없음」이면 고정 문구 `abstain-1` 일치 | T3 | 스팬 ≈ 0 · 답 없음은 §6.3 |
| `mcq-1` | (보상에 쓰지 않음) | 보기 문자 하나 추출 → 정답 문자 | 평가 채점·SFT 점검만 | 1/보기 수 |
| `format-1` | (대조 갈래 전용) | 답 줄이 있고 과제 꼴로 읽히면 1 — config `rl.control_arms` 의 `format_reward` 갈래 | 대조 실험 | — |
| `qa-roundtrip-1` | (생성 검사) | 지금 그대로(qagen) | qagen | — |

별칭표(엔진 설계 Q-E4 추천 (가) — config 를 고치지 않음): `aliases = {set_f1: [set-f1-1, issue-1], exact_match: [exact-1, mrc-1]}`. 강화학습 도구는 `rl.rlvr_rewards` 에 든 갈래의 검증기만 보상으로 받음. **날짜 정규화를 vf-2 에 함께 넣는 까닭**: 회차 5(규칙 계산)에서 따로 넣으면 곧바로 vf-3 이 필요하고, `exact-1` 은 vf-2 에서 처음 생기므로 인수 하나를 더해도 「동작을 바꾸면 새 이름」 규약에 걸리지 않는다. Q-E3·Q-E4 를 (가)로 쓴 것은 엔진 설계 §E10 에서 닫고 장부에 설계 범위 안의 결정으로 적을 일(조율자 — §15 영향 목록) 〔GE165〕.

### 6.2 정본·사본·판·지문

- 정본 `packages/pmodel-verify/src/pmodel_verify/` 에 모듈을 더하고 `VERIFY_VERSION = "vf-2"`, `RELEASES.json` 에 행 추가(덧붙이기만 — 엔진 설계 §E7.1 ②④).
- **공용 정규화 모듈**(`norms.py` — `text`·`numnorm-1`·`article-1`·`datenorm-1`, 그리고 `answer_line.py`)을 따로 두고 검증기 모듈이 상대 import 함.
- **검증기 지문 = 정의 모듈 + 그 모듈이 기대는 패키지 안 모듈** 〔GE158〕: 지금 `registry.source_sha256` 은 정의 파일 본문만 센다(`packages/pmodel-verify/src/pmodel_verify/registry.py`) — 공용 정규화를 고쳐도 레코드의 `verifier_sha256` 이 그대로다. vf-2 규칙: 검증기 모듈이 상수 `DEPS = ("norms.py", "answer_line.py")` 를 선언하고, 등록표의 sha = 기대는 모듈이 **없으면 지금 식 그대로**(정의 파일 본문 sha — `qa-roundtrip-1` 의 sha 가 바뀌지 않아 qagen 옛 산출이 그대로 맞음), **있으면** `sha256(JSON{파일 이름: 본문 sha256} — 정의 파일과 DEPS, 키 정렬)`. `verifiers.json` 의 `verifiers[].deps` 에 목록을 실음. 시험: 공용 모듈 한 바이트를 바꾸면 그 모듈에 기대는 검증기 sha 가 모두 바뀜(음성 대조 포함).
- **사전 검증 셋은 .py 데이터 모듈** 〔GE146〕: 판 1 의 `packages/pmodel-verify/probes/*.jsonl` 은 사본·판 지문 규칙이 `src` 아래 `*.py` 만 세므로(`packages/pmodel-testing/src/pmodel_testing/gen_vendor.py:62~72`) 도구 안 사본에 실리지 않고, 셋을 고쳐도 vf 가 오르지 않는다. 판 1.1: `src/pmodel_verify/probes/<검증기 이름의 - 를 _ 로>.py` 에 `PROBES: tuple[dict, ...]`(표준 라이브러리 값만). 사본 규칙(`gen_vendor`·devtools)은 바꾸지 않음 — 셋이 사본·판 지문에 저절로 들고, 셋을 고치면 vf 판 올림이 강제됨.
- trainset 은 `_vendor/pmodel_verify/`(기계 사본 — 「뒤처짐 허용」 갈래)로 받음. qagen 의 사본은 vf-1 에 머물러도 됨(뒤처짐 보고만) — qagen src 를 이 회차에서 건드리지 않음. sftgen(구현 회차 1 진행 중)도 vf-1 사본이면 같음.
- 레코드: `meta.reward.verifier_ref`·`verifier_sha256`. 강화학습 도구·평가는 같은 사본 규칙으로 실어 sha 를 대조.

### 6.3 우연 정답률과 보상 노리기

- `task.chance` = 정답 분포만 아는 전략의 기대 보상 — 이진 0.5, n지 1/n, 집합 과제는 「가장 흔한 집합을 늘 답함」의 기대 F1(과제 산출에서 계산). **단 주문 라벨(T4 — 닫힌 라벨 28 개)은 「최선 상수 집합」 — 늘 같은 라벨 집합을 답할 때 기대 F1 의 최대**(사람 결정 D2-0520 ④ — 가장 흔한 집합 하나보다 흔한 라벨 몇 개를 늘 함께 답하는 쪽이 F1 이 높음. 정확한 최대는 부분집합 전수라 「가장 흔한 집합 · 탐욕 더하기 · 한 항목 더하기·빼기·바꾸기 국소 탐색」 가운데 큰 값 — 참 최대의 아래 한계라 문턱 판정이 너그러운 쪽으로 틀리지 않음). 019 실측 0.384 ≥ 0.25 → T4 는 RL 에서 빠지고(`chance_too_high`) 지시학습만. 죄명(T5)·참조조문(T8)은 첫 정의 그대로. **chance ≥ 0.25 인 과제는 RL 산출에 넣지 않음**(config `rl.rlvr_rewards` 주석 「우연 정답률 낮은 보상만」을 수치로 옮긴 계약 상수 — 이진·4지가 걸리고 열린 답은 통과). 바꾸려면 계약 판.
- **「답 없음」(T3)은 실행 단위로 계산** 〔GE153〕: 판 1 은 ①(0.25 문턱)과 ②(답 없음 허용)가 부딪혔다 — 「늘 답 없음」 출력은 그 과제 하나에서는 보상 1 이라 문턱이 전부 뺀다. 판 1.1 의 정의: 한 run 의 MRC RL 과제(스팬 + 답 없음) 가운데 답 없음 과제 수를 u, 답 있는 스팬 과제 수를 a(= 답 있는 스팬 + 보기 과제에서 보기를 빼 스팬으로 바꾼 것 〔회차 6 — 구현 회차 3 ④〕)라 하면 「늘 답 없음」 전략의 기대 보상 = u / (u + a). 이것이 **0.25 미만**(3u < a)이 되게 답 없음 과제를 sha256(`unans:<seed>:<id>`) 순으로 자르고(u 의 상한 ⌊(a − 1)/3⌋)(넘친 것은 RL 에서만 `unanswerable_over_share`, SFT·선호 쌍은 그대로), 그 run 의 답 없음 과제와 스팬 과제 모두의 `task.chance` 에 그 값을 적음. 그래서 TS-06(모든 RL 과제 chance < 0.25)이 그대로 성립. 016 은 a 가 u 보다 훨씬 커서(㉠ 370,646 중 18,450) 자를 일이 거의 없다.
- 집합 과제: 항목을 많이 쓰면 재현율이 오르므로 F1(정밀도 포함)만 씀 — 사전 검증 셋의 「적대」 항목이 이를 잡음(§6.4).

### 6.4 보상 함수 사전 검증 셋(정답·오답·경계·적대)

- 자리: `packages/pmodel-verify/src/pmodel_verify/probes/<검증기>.py` 의 `PROBES` — 항목마다 `{kind ∈ {correct, wrong, boundary, adversarial}, output, expected, args, want{match, score_min?, score_max?}}`. 개발 시점에 사람·에이전트가 짓는 **검증 기준**(파이프라인 입력이 아님 — D2-0021) 〔GE146〕.
- 검증기마다 최소: 정답 10 · 오답 10 · 경계 10 · 적대 10. 적대 예 — 정답을 포함한 긴 글·답 줄 둘·생각 구간 안에만 정답·「긍정 부정」 둘 다·조를 20개 나열·「제5조」 대 「제5조의2」·전각 숫자·「답 없음」 늘 답하기 · **날짜: 「3월 5일」(연도 없음)·「2024-02-30」(없는 날)·하루 차이·「2024년 3월 5일까지」(뒤 말 붙음)·두 날짜 나열**.
- 쓰는 곳 셋: ① `pmodel-verify` 단위 시험(음성 대조 포함 — test-engineer) ② `verifiers` 명령이 돌려 `verifiers.json.probes` 에 결과를 싣고 하나라도 틀리면 postcheck 실패(`verifier.probes_all_pass`) ③ `build` 의 postcheck `reward.gold_passes`.

---

## 7. 경계 검사 — 보존분·평가 문항이 학습 과제에 들어가지 않게

순서대로 적용하고, 어느 단계에서 빠졌는지 손실 장부에 이름으로 셈(`dropped.<이름>`). 시트(`sheet`)의 표집 전에도 B1~B5 를 같은 규칙으로 적용 — 그래서 시트도 경계 재료를 받음(§3.3 〔회차 6〕).

**보존 목록 단위의 꼴 ㉠**(`id-registry-study-v0` 승인 판 `8b1408a33847` 의 units 를 kind·정책·항목 열쇠 유무로 셈): 판례 문서 단위 4,542 = `exclude_doc` 1,304 + **`exclude_item` 이면서 항목 열쇠가 빈 값 3,238** · 법령 조 단위 5,585(`exclude_item`, 항목 열쇠 「제N조」) · 기록 단위 — 115 2,233(`exclude_doc` 1 + `exclude_item` 2,232) · 형사 1,017(3 + 1,014) · 019 752 · 016 1,202 · 신뢰성 벤치 83,000. 기록 단위는 `doc_id` 자리에 **기록 id**, 항목 열쇠는 빈 값(`docs/tools/pbench.md` §16.2 「단위」).

| # | 검사 | 판정 | 빠지는 이름 | 다시 확인(postcheck) |
|---|---|---|---|---|
| B1 ① | 문서 단위 보존 〔GE150〕 | 단위의 **항목 열쇠가 빈 값이면 정책(`exclude_doc`·`exclude_item`)과 무관하게 문서째**: 그 문서에서 나온 모든 과제, 그 문서를 `doc_ref` 로 가리키는 모든 QA 기록의 과제. derive 판 3 이 「보존 문서면 전부 뺌」(`tools/derive/src/pmodel_derive/tasks.py:283` `reg.any_doc`)으로 한 것과 같은 뜻 — 판 1 문구로는 판례 3,238 문서에서 나온 T6·T7·T8 이 새고, 넘겨받은 사후 검사(문서·항목 열쇠 짝 대조 — `typechecks.py:1066~1080`)는 항목 열쇠가 「판시사항#k」라 못 잡았다 | `held_out` | `split.no_registered_docs` · `split.no_registered_units` |
| B1 ② | 조 단위 보존 | 항목 열쇠가 있는 단위(법령 조): 그 조에서 나온 과제(T9·T10·T14 — `unit_key` 대조; **T14 는 계산 근거 조(다른 법령 문서 포함)까지** 〔회차 6〕) · 그 조를 근거로 한 법령 문답(T2 — 원천 법령 이름·조를 `article-1` 열쇠로 바꿔 보존 조 열쇠와 대조, 문서 id 가 원천마다 달라서) | `held_out` | `split.no_registered_units` · `trainset.rederive` |
| B1 ③ | 기록 단위 보존 〔GE151〕 | `kind = record` 단위의 `doc_id`(= 기록 id)와 **QA 기록 id** 를 대조 — 맞으면 그 기록의 모든 과제(SFT·RL·선호 쌍)를 뺌. 정책이 `exclude_doc` 인 기록 단위(115 1·형사 3)는 그 기록의 **지문 문서까지** 문서째 뺌(보수 쪽). 레코드의 `source_doc_id`(지문 문서)로는 대조하지 않음 — 기록 단위를 못 잡기 때문 | `held_out` | `split.no_registered_records` |
| B1′ | 보존 조의 오답 보기 | 보존 조문 문항의 오답으로 쓰인 조(derive §3.1 의 소거 단서 규칙)에서 나온 법령 과제(T2·T9·T10·T14). 오답 조를 다시 고르는 씨앗은 derive 평가 후보 실행의 씨앗(**0** ㉠ `output/derive/law-bench-candidates-study/fb063396edd2/resolved_config.yaml` 24행)과 같은 **계약 상수 `B1P_SEED = 0`** — 이 도구의 `seed` 파라미터와 무관(바꿔도 갈라지지 않음) 〔GE170〕 | `distractor_of_held_out` | `trainset.rederive` |
| B2 | 보존 목록 v0.1 | precheck: v0.1 이 v0 를 품음(pbench `contains_prior` 와 같은 판정) · B1 을 v0.1 단위로 한 번 더 | `held_out_v01` | 같음 |
| B3 | 차단목록 v0.1 | id 층 단위 · 파생 층 — `meta.qa` 의 질문·질문+정답·제목+정답을 `norm-1`(pbench.md §4.3 사본)로 해시해 대조 | `blocklist` | `split.no_blocklist_hit`(독립 재계산) |
| B4 | 봉인 문항 근접 색인 〔GE152〕 | **pbench 생성 문항 쪽 규칙(`tools/pbench/src/pmodel_pbench/gen.py:111~143` `near_human`) 그대로** — sftgen 계약 판 1.1 의 처리(감사 GE130·GE131)와 같은 규칙·같은 사본 출처: ① 대조 글 = 과제의 질문 + 보기(보기 없는 과제는 질문만; 정답은 넣지 않음) ② 정확 열쇠 — 틀을 안 뗀 글·색인의 틀 조각을 뗀 글 둘 다 색인 `exact` 와 대조 ③ 짧은 글 규칙(config `holdout.near_dup` 의 `short_min_words`·`answer_token_vocab` — pbench `skip_reason`)에 걸리면 밴드 대조를 하지 않음 ④ 그 밖은 변형마다 밴드 열쇠 **3 개 이상** 겹치고 길이 비 **0.5 이상**이면 근접(pbench 코드 상수 `GEN_MIN_BAND_HITS`·`GEN_LEN_RATIO` — 사본으로 같은 값). 색인에는 글이 없고 길이·정확 열쇠·밴드 16 개만 있어(㉠ 감사 — 2,414 문항) config 의 Jaccard 값은 이 검사에서 계산하지 않음. 보존 목록 v0.1 의 근접 간선은 5 개 원천의 QA 만 대조했으므로 행정법·151·017·민사 QA 는 여기서 처음 대조됨. **T9(`article_number`)만 완화**〔D2-0505 ④〕: 근접 규칙은 그대로 두고, 걸린 봉인 항목(공개 재료 — 보존 조·법령 글에서 평가 후보를 다시 지어 되짚은 그 항목의 법령 문서)이 **후보의 법령과 같을 때만** 뺌. 다른 법령 항목·조문 문항이 아닌 항목(주인을 못 되짚음)에 걸린 것은 남기고(B7 은 그대로 이어서 대조), 되짚을 재료(법령 문서)가 없으면 완화하지 않음. 다른 과제는 근접 그대로 뺌. **주인을 되짚지 못한 항목 중 같은 법령 의심은 완화하지 않고 뺌**〔D2-0510 ③〕: 걸린 항목이 완전 일치 열쇠로 주인을 되짚지 못한 변형(색인 2,414 중 1,446 ㉠)이어도, 그 항목의 밴드 열쇠(16 개)가 **후보와 같은 법령 문서의 보존 조(질문만 꼴 틀 글)와 `SUSPECT_BAND_OVERLAP` = 6 개 이상** 겹치면 같은 법령 항목의 변형으로 의심해 뺌(주인 나눔 이름 `suspect_same_law`). 임계 6 의 근거는 §18.6. 사후 검사 `trainset.near_recheck` 도 같은 판정(`Boundary.near_relaxed`)으로 — 같은 법령에 걸린 행은 여전히 오류 | `eval_similar` | `trainset.near_recheck`(전수) |
| B5 | 정제 표시 겹 | 평가 겹침 표시(`item`·`item_answer`)·위생 실패(`hygiene_fail`)·가림 표지 남음(`mask_tag`)인 QA 기록, 학습 뷰에서 지운 구간에 걸친 지문·정답. **예외 — MRC(016·151·017) 의 지문 문서가 prep 의 중복 표시로만 학습 뷰에서 빠진 경우는 B5 로 보지 않고 다시 넣음**〔D2-0505 ⑥ — 017 뉴스 MRC 포함은 사람 결정 D2-0510 ① 로 결정됨〕: 기록 자체는 중복이 아니고 같은 글이 대표 문서로 남아 있음. 「중복만」= 문서 사건에 `duplicate`(대표가 아닌 문서)만 있고, 문서 표시에서 중복을 지워 보아도 평가 겹침·위생 실패·가림 표지가 없을 때(prep 은 사유를 하나만 사건으로 남겨 중복 뒤에 평가 겹침이 가려질 수 있음). 보존 문서의 중복(`reserved_duplicate`)·표시를 못 읽는 경우는 그대로 뺌. **019 죄명·참조조문(T5·T8)도 중복 표시를 풂 — 대표 문서가 019 밖일 때만**(프롬프트가 기초사실 칸이라 판결문 지문을 쓰지 않음; 대표가 019 안이면 같은 판결의 라벨이 이미 나옴 — 사람 결정 D2-0520 ④). 판결문을 프롬프트에 쓰는 주문 라벨(T4)·판결·결정·해석례 문답(T11)은 그대로 B5 〔회차 6 — §18.8 ⑨〕. 평가와 겹치는 중복은 B1~B4(문서째 보존·차단목록·근접)가 따로 뺌. 기록 자체의 표시(중복·평가 겹침·위생·가림 표지) 판정은 그대로. 사후 검사 `trainset.marks_recheck` 도 같은 판정으로 | `marked` | `trainset.marks_recheck` |
| B6 | 원천 용도 | 원천의 용도 규칙(§5 「넣지 않는 원천」 + config `qa.llm_generated_policy`·`qa.civil_qa_uses`)이 그 산출(sft·rl·선호)을 허용하지 않으면 시작 전 거부(`source_not_allowed`), 기록 단위 `origin_method` 가 금지 계열이면 그 기록만 뺌 | (precheck) · `origin_excluded` | — |
| B7 | 생성 갈래 차단목록 | `blocklist_gen` 이 주어지면 B3 과 같은 대조 | `blocklist_gen` | 같음 |

- **B4 의 해시 사본과 시험** 〔GE152〕: 사본 출처 = pbench `norm.py`·`near.py`·`mhash.py`·`gen.py`(근접 판정 부분) — 모듈 머리에 출처 경로·출처 sha 를 적음(prep 은 문서 조각이 20-그램이라 출처가 아님 — 감사 GE131). 제품 코드는 pbench 를 import 하지 않고(도구 독립), **시험에서만** pbench 함수와 같은 결과인지 대조(TS-14 — sftgen `tests/test_nearhash.py` 와 같은 꼴). precheck `inputs.near_rules_known`: 색인 `index.json` 의 `rules`(정규화·싱글·밴드·행)가 이 사본이 구현한 판과 같지 않으면 `input_invalid`.
- B4 의 짧은 글 규칙 값은 config 한 곳(`holdout.near_dup`)을 읽음 — 이 도구 설정에 다시 적지 않음.
- 과제별 근접 적중 수를 measure `trainset.boundary.by_task` 로 — T9 의 학습 틀이 평가 조문 번호 틀과 같아 적중이 많을 수 있음(파일럿에서 봄 — §14) 〔GE167〕.

---

## 8. tool.toml 초안(구현 회차 1 에서 파일로 — `[parameters]` 는 생성물)

회차 1 에 이 파일이 생기는 순간 계약 시험(`packages/pmodel-testing/tests/test_contract_tools.py`)이 이 도구를 훑는다 — **파라미터 표 ↔ 코드 파라미터 모델 왕복·진입 모듈 import·계약 판 상수·pyproject 판·toolspec 생성물 대조·smoke 예산**. 그래서 회차 1 은 `build`·`sheet` 를 구현하지 않더라도 **세 명령의 파라미터 전부를 가진 파라미터 모델**(구현 안 된 값은 `implemented` 목록 밖), 진입 모듈, `CONTRACT_VERSION`, `pyproject.toml`·`uv.lock` 판을 함께 낸다 〔GE149〕.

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
commands = ["build", "verifiers", "sheet"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers"]

[run]
protocol = 1

[source]
include = ["tools/trainset/src"]   # _vendor/pmodel_verify(기계 사본)·manifest·prepview(chunk·derive·mix 와 바이트 같음 — GE169)·근접 해시 사본(pbench 출처) 포함

[[consumes]]  # build — 역할 이름 = 파라미터 이름(spine)
type = "clean_text_jsonl"; role = "clean"; required = true; carries_rights = true; action = "train"; commands = ["build"]
# qa(qa_jsonl, 선택, carries, train) · marks(clean_marks, 제어) · registry(id_registry, 제어) · registry_final(id_registry, 제어)
# blocklist(blocklist, 제어) · near_index(overlap_index, 제어) · blocklist_gen(blocklist, 선택, 제어)
# statute(clean_text_jsonl, 선택, carries, train — build·sheet) · verifiers(verifier, 제어) · interp_sheet·calc_sheet(audit_sheet, 선택, 제어)
# sheet: qa(여럿, interp_polarity 틀) · clean(여럿) · statute(rule_table 틀) — sheet 의 qa·clean 은 many = true 라 build 의 같은 이름과 따로 선언(명령별 commands)

[[produces]]
type = "sft_jsonl"; role = "sft"; commands = ["build"]; provenance_class = "derived"
parents = [{ role = "clean", from = "clean", carries_rights = true }, { role = "qa", from = "qa", carries_rights = true, optional = true },
           { role = "statute", from = "statute", carries_rights = true, optional = true },
           { role = "marks", from = "marks", carries_rights = false }, { role = "registry", from = "registry", carries_rights = false },
           { role = "blocklist", from = "blocklist", carries_rights = false }]   # registry_final·near_index·시트는 부모 아님(GE161)
postcheck = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
             "messages.roles", "task.enums", "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records",
             "split.no_blocklist_hit", "record.lineage",
             "trainset.rederive", "trainset.near_recheck", "trainset.marks_recheck", "trainset.ledger_closure", "trainset.no_absolute_paths",
             "trainset.calc_prompt_unique",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "rl_tasks"; role = "rl"; commands = ["build"]; provenance_class = "derived"
parents = ["…sft 와 같음…", { role = "verifiers", from = "verifiers", carries_rights = false }]
postcheck = ["…sft 와 같은 공통·경계 검사(messages.roles·task.enums 대신 아래 둘)…", "messages.prompt_roles", "reward.fields",
             "reward.gold_passes", "reward.verifier_in_bundle", "trainset.answer_not_in_prompt", "trainset.chance_below"]

[[produces]]
type = "preference_jsonl"; role = "pref"; commands = ["build"]; provenance_class = "derived"
parents = ["…sft 와 같음…"]
postcheck = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
             "pair.roles", "pair.distinct", "pair.enums", "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records",
             "split.no_blocklist_hit", "record.lineage", "trainset.ledger_closure",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "verifier"; role = "bundle"; commands = ["verifiers"]; provenance_class = "derived"    # 역할 이름 bundle — GE145
postcheck = ["verifier.header", "verifier.probes_all_pass", "trainset.vendored_same",               # trainset.vendored_same — GE160
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "audit_sheet"; role = "sheet"; commands = ["sheet"]; provenance_class = "derived"
parents = [{ role = "qa", from = "qa", carries_rights = false, optional = true }, { role = "statute", from = "statute", carries_rights = false, optional = true }]
postcheck = ["sheet.fields", "trainset.sheet_no_held_out", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.share_tags_known", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.registry_same", "inputs.registry_final_contains", "inputs.blocklist_norm", "inputs.near_rules_known",
         "inputs.qa_clean_same_source", "inputs.marks_cover", "inputs.statute_is_law", "inputs.sources_allowed", "inputs.verifiers_match",
         "inputs.rule_articles_present", "inputs.review_passed",
         "upstream.revoked", "rights.train_allowed", "output.dir_writable", "output.by_key"]

[measures]
names = ["trainset.items", "trainset.ledger", "trainset.polarity", "trainset.chance", "trainset.answer_position", "trainset.share_tags",
         "trainset.context", "trainset.boundary", "trainset.verifiers", "trainset.evidence_chars", "trainset.answer_in_prompt",
         "trainset.rule_calc", "trainset.pairs", "trainset.review", "trainset.sample", "trainset.extrapolated_full",
         "trainset.wall_seconds", "trainset.peak_rss_mb", "verifier.probes", "sheet.rows"]   # 뜻은 §8.2 — 명령마다 해당 없는 값은 null

[errors]    # §8.3 — derive 의 열두 + 넷. recovery 는 무엇이·왜·어떻게 한 문장

[smoke]
max_seconds = 30        # 사람 결정 D2-0491 ① — 도구당 30초(§8.4 의 남은 어긋남 참고)
network = false
```

설계 범위 안의 결정(tool.toml): ① 사후 검사 이름 `verifier.vendored_same` → **`trainset.vendored_same`**(타입 경계 검사에도 도구 범위에도 없는 이름이라 계약 시험 `toolspec.py:301~314` 에 걸림) 〔GE160〕 ② 부모 = 권리를 나르는 입력 + 소비자 요구가 가리키는 제어 입력(`registry`·`blocklist`·`verifiers`·`marks`)만 〔GE161〕 ③ 레코드 계보 선언 `[[produces]].records`(derive 선례 `tools/derive/tool.toml` 의 `parents` 꼴)는 위 `parents` 로 둠 — `from` 은 모두 **소비 역할 이름**이고 산출 역할 이름(`sft`·`rl`·`pref`·`bundle`·`sheet`)과 겹치지 않음(GE145 의 실패 원인을 이름 규칙으로 막음).

### 8.1 파라미터(계약 판 1.1)

| 이름 | 명령 | 값 | 출처 |
|---|---|---|---|
| 입력 역할(§3) | 해당 명령 | `{ref, content_id, path}` | spine |
| `tasks` | build | 과제 이름 목록 — 원천에 맞지 않는 과제면 `param_invalid` | config `trainset.tasks.<원천>`(배선 값) |
| `law_qa_context` | build | `unit` \| `none` \| `both` | config(Q2-171 잠정 `unit`) |
| `polarity_balance` | build | `natural` \| `downsample` \| `upsample` | config(Q2-169 잠정 `natural`) |
| `interp_polarity_gate` | build·sheet | `{sample_n, reviewers, max_error_rate, filled_path, filled_sha256}` — 뒤 둘 null 이면 T12 전부 보류 | config(Q2-170 잠정값 + 검수 기록) |
| `rule_calc` | build·sheet | `{per_rule_max, reviewers, filled_path, filled_sha256}` — 뒤 둘 null 이면 T14 전부 보류 | config(§10 — 사람 값) |
| `mrc_unanswerable_pairs` | build | 참·거짓 | config `qa.mrc_unanswerable_pairs`(기존 값) |
| `qa_quality` | build | config `qa.quality` 를 통째로 | config(기존 값) |
| `civil_prec_qa` · `civil_qa_uses` · `llm_generated_policy` · `unknown_origin` | build | 그대로 | config(기존 값) |
| `share_tags_known` 〔GE163〕 | build | 몫 이름 목록 | config `sft.mix.police_share_targets` |
| `police_ministries` | build | 이름 목록(§5.3 — D2-0491 ②) | config `synth.generation.pilot.police_ministries`(sftgen 과 같은 키) |
| `near_dup` | build·sheet | config `holdout.near_dup` | config(기존 값) |
| `frame` | sheet | `interp_polarity` \| `rule_table` | 레시피 run(배선 값 — config `trainset.sheet_frames.<run>`) |
| `template` | build | `tmpl-1` | 계약 상수 |
| `seed` | build·sheet | 0 | 계약 상수 기본(B1′ 의 씨앗과 무관 — §7) |
| `limit` | build·sheet | 표본 실행 — 원천 기록·문서 해시 순 앞 N(공통 §A3) | 명령 줄 |
| `log_level` · `num_workers` | 모두 | cache_ignore | — |

### 8.2 measures

`trainset.items`(과제 → {candidates, sft, rl, pref, held{이름: n}}) · `trainset.ledger`(단위 = 입력 기록·문서 항목·규칙 상황, in = out + Σdropped — 이름은 §5·§7 의 보류·제외 이름) · `trainset.polarity` · `trainset.chance`(과제 → 기대 보상, 답 없음은 run 값) · `trainset.answer_position` · `trainset.share_tags`(이름 → 레코드 수) · `trainset.context`(mode → 수·글자 수 분위) · `trainset.boundary`(B1~B7 → 뺀 수, `by_task`) · `trainset.verifiers`(ref → 과제 수) · `trainset.evidence_chars` · `trainset.answer_in_prompt`(과제 → SFT 에서 센 수) · `trainset.rule_calc`(§5.8) · `trainset.pairs`(kind → 수, 원천별) · `trainset.review`(틀 → {검수자 수, 검수자별 다른 판정 비율, 통과 여부}) · `trainset.sample`·`trainset.extrapolated_full`(derive 판 2 의 외삽과 같은 식) · `trainset.wall_seconds` · `trainset.peak_rss_mb`. `verifiers`: `trainset.probes`(ref → kind → {n, pass}). `sheet`: `trainset.sheet_rows` — 판 1.1 의 `verifier.probes`·`sheet.rows` 는 계약 시험 「measure 이름 앞머리 = 도구 이름」에 걸려 이름을 바꿈(구현 회차 1 ②) 〔회차 6〕. 칸의 정본은 `tool.toml` `[measures]` 줄 주석.

### 8.3 오류(회복 재료 — 무엇이 / 왜 / 어떻게)

derive 의 열두 오류를 같은 이름·같은 class·exit 로 둠(`param_invalid`·`param_value_not_implemented`·`input_missing`·`input_is_sample`·`input_invalid`·`upstream_revoked`·`rights_action_denied`·`output_not_writable`·`disk_full`·`artifact_check_failed`·`postcheck_failed`·`internal_error` — 문구는 「derive」→「trainset」, 앞 단계 안내만 고침). 새 넷(이름은 sftgen 과 같게 〔GE163〕):

- `source_not_allowed`(class config, exit 2): 「원천 <이름> 은 설정의 용도 규칙에서 이 산출(지시학습·강화학습·선호 쌍)이 허용되지 않습니다(<근거 키>). 이 원천의 run 을 레시피에서 끄거나(`sources.use`), 용도 결정을 사람에게 올립니다(`pmodel decide`). 값을 바꾸지 말고 결정 문서(docs/decisions/open.md)를 먼저 봅니다」
- `share_tag_unknown`(class config, exit 2): 「이 도구가 쓰는 경찰 몫 이름 <이름> 이 config `sft.mix.police_share_targets` 에 없습니다. 몫 이름이 없으면 혼합 단계가 경찰 몫을 잘못 셉니다(D2-0487 ⑦). 그 목록에 메시지의 이름을 더하거나(사람 값), 이름을 바꾸려면 이 도구 계약과 함께 바꿉니다」
- `verifier_mismatch`(class contract, exit 2): 「입력 검증기 묶음(<content_id 앞 12>)의 <ref> sha 가 이 도구 안 사본과 다릅니다 — 검증기 패키지 판이 갈렸습니다. `pmodel run trainset_verifiers` 로 묶음을 지금 판으로 다시 만들고 승인한 뒤 이 단계를 다시 돌립니다」
- `review_mismatch`(class config, exit 2): 「config 의 검수 양식(<경로>)이 sha·행 집합·검수자 수 가운데 <항목> 에서 입력 시트(<content_id 앞 12>)와 맞지 않습니다. 시트를 다시 만들었으면 새 시트로 검수를 다시 받고 양식 경로·sha 를 config 에 적습니다 — 검수 기준을 못 넘은 것은 이 오류가 아니라 그 과제만 보류로 셉니다(`trainset.review`)」
  - 〔회차 6〕 맞물림 항목의 전수는 §5.9 표 「맞물림 오류」 줄(경로·sha 한쪽만 · 시트 없음·틀 다름 · 시트를 지은 판 ≠ 지금 · 규칙표 열쇠 재계산 다름 · 줄 꼴 · 판정자의 행 집합 · 판정자 수). 「그 과제만 보류」의 단위 = 해석례 극성은 과제 전체, 규칙 계산은 **채택 안 된 규칙**(§5.8). 「검수 양식」은 에이전트 판정 JSONL 을 포함(D2-0520 ①) — 문구 사본(`tool.toml` `[errors]`)은 고치지 않음(뜻이 같음).

### 8.4 smoke 예산 — 사람 결정 D2-0491 ①(GE148 결정됨)

- 결정: smoke 합 상한 = **도구당 30초 × 도구 수**(옛 고정 600초 대체). trainset `[smoke] max_seconds = 30`(sftgen·derive 와 같음). 시험은 조율자가 고침(`packages/pmodel-testing/tests/test_contract_tools.py:21~22`, 커밋 `c762294`).
- 사실 ㉠(`tools/*/tool.toml` 의 `[smoke].max_seconds` 를 더함): 지금 도구 열넷의 합 **570초** = 30초 아홉(prep·mix·chunk·pbench·qagen·rephrase·ckpt·ingest·derive) + 60초 다섯(hwp2md·pdf2md·cpt·eval·verdict). sftgen(구현 회차 1 진행 중) 30초 + trainset 30초가 들어오면 **630초**.
- 〔회차 6 — 감사 GE183〕 **아래 「남은 어긋남」은 닫힘**: 조율자 정정(2026-11-15)으로 시험 식은 `30 × 도구 수 + 180`(`packages/pmodel-testing/tests/test_contract_tools.py:22` ㉡) — 아래 추천 ① 과 같음. 이력으로 남김.
- **남은 어긋남(조율자 확인 — 회차 1 전)**: 고친 시험은 `SMOKE_BUDGET_SECONDS = 30 × max(도구 수, 20)` ㉡ — 도구 16개면 600초라 630 이 넘는다. 「30 × 도구 수」를 글자 그대로 쓰면 16개에서 480초라 지금 합 570 부터 넘으므로 바닥 20 을 둔 것으로 보이는데, 그 바닥이 결국 옛 600 고정과 같은 상한이 된다. 고칠 길(시험 상수 — test-engineer 몫, 결정의 뜻 「도구가 늘면 상한도 는다」를 지키는 것): ① `30 × 도구 수 + 180`(60초 smoke 도구 여섯 자리 몫 — 16개면 660) ② `max(600, 30 × 도구 수) + 30 × (도구 수 − 14)`(지금 열넷 기준에서 늘어난 도구마다 30초). 추천 ① — 식 하나로 도구마다 30초가 더해지고, 60초 도구가 늘 때만 다시 볼 일이 생긴다.
- trainset smoke 범위(회차 1) = `verifiers` 명령(사본 사전 검증 셋 전부 — 표준 라이브러리 계산이라 수 초). `build` 합성 fixture smoke 는 회차 2 의 단위 시험으로 두고, 벽시계를 measure 로 잰 뒤 smoke 에 넣을지 다시 봄.

---

## 9. 레시피 배선(구현 회차 6 — 2026-11-18, 정본 = `recipes/police/recipe.yaml`)

판 1.1 의 초안(단계 셋 — `trainset` 한 단계에 원천 run 열)을 아래처럼 바꿔 배선했다(설계 범위 안의 결정 〔회차 6〕).

| 단계 | 명령 | run · 입력 | 산출 이름 |
|---|---|---|---|
| `trainset_verifiers` | verifiers | `bundle` — 입력 없음 | `trainset-verifiers`(역할 `bundle` — GE145) |
| `trainset_sheet_interp_polarity` | sheet | `interp_polarity` — `sheet_qa` = 형사·행정 QA, `sheet_clean` = 형사·행정 정제 문서, 경계 재료 다섯 · config `frame`(=`trainset.sheet_frames.interp_polarity`)·`interp_polarity_gate`·`near_dup` | `trainset-interp-polarity-sheet` |
| `trainset_sheet_rule_table` | sheet | `rule_table` — `statute` = `law-clean`, 경계 재료 다섯 · config `frame` 만(`rule_calc`·`near_dup` 은 이 틀이 읽지 않아 주지 않음 — 판정 경로를 적어도 이 시트는 낡지 않음) | `trainset-rule-table-sheet` |
| `trainset_build_<원천>` 열 | build | 원천 하나 = run 하나(run id = 원천 키, `enabled_by: sources.use.<원천>`) — `clean`·(`qa`)·경계 재료 다섯·`verifiers` + 원천별 선택 입력: `statute`(형사·행정·민사) · `interp_sheet`(형사·행정) · `calc_sheet`(법령) | 원천 키의 `_`→`-` + `-sft`·`-rl`·`-pref`(예 `aihub-115-sft` — 셋 다 언제나 생김, 해당 과제가 없으면 빈 산출) |

원천 열 = `law`·`precedent`·`aihub_115`·`aihub_criminal`·`aihub_admin`·`aihub_civil`·`aihub_019`·`aihub_mrc016`·`aihub_mrc151`·`aihub_news_mrc`(과제 목록은 config `trainset.tasks` — §10). 해석례(T11·T12)는 형사·행정 run 안.

- **원천마다 단계를 나눈 까닭**(설계 범위 안의 결정): `pmodel run <단계>` 를 run 지정 없이 내면 단계의 run 을 함께 계획하므로 승인 전 시트 입력(`calc_sheet`·`interp_sheet`) 하나가 무관한 원천의 명령까지 멈추고, 단계 상태(`pmodel status` 의 한 줄)·승인(`pmodel decide`)도 원천마다 갈리지 않는다. `--run <원천>` 으로 하나씩 돌릴 수는 있지만(spine 이 run 하나만 계획) 운영자가 매번 run 이름을 알아야 한다 — 단계 이름 하나 = 원천 하나가 안내·승인이 쉽다. **비용**: `params_from_config` 열네 줄이 열 벌 복사됨 — 파라미터를 하나 더하면 열 곳을 고침(레시피에 묶음 문법이 없음). 시트도 틀마다 단계(입력이 다름) 〔감사 GE175〕.
- **경계 재료의 판**: `id-registry-study-v0`(정제 문서의 부모 판과 같아야 함 — `inputs.registry_same`)·`clean-marks` 는 `@approved`. v0.1 셋 `id-registry-v01`·`blocklist-v01`·`near-index-v01` 은 **`@v2` 고정** — 생성 도구 셋(rephrase·qagen·sftgen 대량)이 고정한 판과 같게 두어, v0.1 을 다시 승인해도 trainset 만 새 판으로 넘어가 혼합 단계에서 경계 판이 갈리는 일이 없게(지금 `@v2` = 승인 판 ㉠ `_aliases.json`) 〔감사 GE179〕. 봉인 단계의 **산출을 읽기만** 함 — 봉인 tier 를 여는 일이 아님(봉인 묶음 `eval_suite final_*` 은 받지 않음 — spine `sealed_stage_mismatch`).
- **법령 run 에 `statute` 를 주지 않음**: T14 의 규칙표 근거 조 대조는 `clean`(law-clean) 문서로 충분(도구가 `clean`·`statute` 둘 다 법령 문서로 봄). 같은 산출물을 두 역할로 넣지 않아 계보가 단순.
- **흐름**: `research.yaml` uses 에 열셋을 더함. 다른 흐름 다섯에는 열셋과 함께 경계 재료의 생산 단계 `holdout_v01` 을 더함(이 흐름들은 은퇴한 v0 사슬 위라 mix·rl 배선 때 다시 씀 — 감사 GE174). 〔GE164〕: `sft_only`·`sft_then_rl`·`instruct_then_rl` 은 `derive_train` 을 이 열셋으로 **바꿈**. `cpt_then_sft`·`cpt_sft_rl` 은 `derive_train` 이 `tiny_mix`(CPT 혼합)의 `derived` 입력(문서 과제의 CPT 재료)이라 **그대로 두고 열셋을 더함** — trainset 의 지시학습 타입은 CPT 입력이 될 수 없음(§1.3 ④). 판 1.1 의 「다섯 흐름 모두 바꿈」 문구와 다른 곳.
- **단계 3 이 trainset 을 읽지 않음**(TS-12 — 상류 간선은 있음: trainset 이 `holdout_ids`·`holdout_v01` 산출을 읽음): 어느 기존 단계도 trainset 산출을 읽지 않고, 기존 run 이 읽는 config 키도 바뀌지 않음(새 덩이 `trainset` 과 `config/ingest.yaml` 의 주석만) — 배선 전후 `pmodel status --json` 의 단계별 상태·run 수 대조 결과는 회차 6 보고(조율자 장부).
- **승인 별칭**: 하류(mix·rl — 각 계약 안건)는 `art://trainset/<원천>-sft@approved` 꼴로 읽음. 시트 둘은 「판정 대상 확정」 뜻으로 승인(eval 표지 확인 단계 선례 — 승인 = 확인 대상으로).
- **판 2 `cpt` 배선**(회차 9 — 2026-11-19, 기록 §18.11): 새 단계 `chunk_cpt`(조각 산출이 없던 경찰 학술지·AI Hub 형사·행정·019·115 의 chunk split — chunk 단계와 같은 설정) + `trainset_cpt_<원천>` 열셋(`law`·`admrul`·`admrul_hwp_md`·`precedent`·`police_manual`·`police_textbook`·`police_investigation_textbook`·`kci`·`police_journal`·`aihub_criminal`·`aihub_admin`·`aihub_019`·`aihub_115` — 원천 하나 = 단계 하나). 입력 = `clean`(정제 승인판) · `chunks`(기존 여덟은 qagen 대량 단계와 같은 `@v3` = 지금 승인판, 새 다섯은 `chunk_cpt` 산출 `@approved`) · 경계 재료 다섯(build 와 같은 판) · 판례만 `statute`(`law-clean`). config `forms` = `trainset.cpt.forms.<원천>`, `near_dup` = `holdout.near_dup`. 산출 이름 = `<정제 이름에서 -clean 뺀 것>-cptqa`. 원격 0(`compute.network_stages` 밖). 죄명 예규는 잇지 않음(§19.8 읽는 법 1). 흐름은 `research.yaml` 만 더함(조각 단계가 있는 흐름 — 다른 흐름은 mix blend 배선 때).

### 9.1 실행 순서(사람·조율자가 내는 명령 — 표본 먼저)

1. `pmodel run trainset_verifiers` → 사전 검증 결과(`trainset.probes`) 확인 → `pmodel decide` 승인.
2. `pmodel run trainset_sheet_rule_table` → 시트의 `rows/` 가 판정한 건조 실행 시트(`work/rule-table-review/sheet` — content_id `9c7bc0ea2a72`)와 **바이트까지 같은지** 확인(입력·seed 가 같으면 결정적 — §18.8 ⑧; content_id 는 참조 글이 달라 다를 수 있고, 관문은 시트 content_id 를 보지 않으므로 이 확인이 「판정한 시트 = 쓰는 시트」의 유일한 담보 〔감사 GE180〕) → 승인. 같으면 이미 받은 두 에이전트 판정 파일(D2-0524)을 그대로 씀. 다르면 새 시트로 다시 판정.
3. `pmodel run trainset_sheet_interp_polarity` → 승인 → 두 에이전트가 시트 행 전부를 따로 판정(D2-0520 ② — 규칙표와 같은 지시문 꼴) → `recipes/police/reviews/trainset/interp_polarity-<시트 id 앞 12>.jsonl` → ~~이 기계 `config.local.yaml`~~ 공용 `config/trainset.yaml` 의 `trainset.interp_polarity_gate.filled_path`·`filled_sha256` 〔D2-0528 ⑤ — Q2-181 닫힘, 커밋 75e4196〕.
   3′. 판정 경로를 적으면 해석례 시트 run 이 「낡음: 설정 변경」이 됨(덩이를 통째로 받음 — §5.9) → `pmodel run trainset_sheet_interp_polarity` 를 다시 돌려 `rows/` 가 같음을 확인하고 승인(판정 파일은 그대로 맞음) 〔감사 GE172〕.
4. 표본: 원천마다 `pmodel run trainset_build_<원천> --limit 200`(§14 ②) — 3 의 판정을 기다리지 않아도 됨(표본은 승인 대상이 아님). 법령 표본은 2 의 승인 뒤, 형사·행정 표본은 3 의 시트 승인 뒤(입력 `@approved`).
5. 사람 보고(§14 ④) → 「진행」 뒤 전체: 원천마다 `pmodel run trainset_build_<원천>` — **3·3′ 뒤에**(§5.9 「실행 열쇠」 — 먼저 돌리면 판정을 적는 순간 build 열 run 이 모두 낡음).
6. 완료 확인: `pmodel decide` 대기 0 · `pmodel status` 낡음 0. 늘 빈 산출(선호 쌍은 016·017 밖 여덟 원천, 강화학습은 민사·판결 문답만 하는 원천 등)도 승인 대기에 오르므로 「빈 산출 = 정상」을 승인 때 확인 〔감사 GE181〕.

---

## 10. config — `recipes/police/config/trainset.yaml`(구현 회차 6 실키 — 값과 주석의 정본은 그 파일)

판 1.1 의 주석 제안을 실키로 옮김. 이 문서에 값을 다시 적지 않는다. 키: `trainset.tasks.<원천>`(배선 값) · `law_qa_context`(Q2-171 — D2-0523 확정) · `polarity_balance`(Q2-169 — D2-0523 확정) · `interp_polarity_gate{sample_n, reviewers, max_error_rate, filled_path, filled_sha256}`(Q2-170 값, 검수자 = 두 에이전트 — D2-0520 ②) · `rule_calc{per_rule_max, reviewers, filled_path, filled_sha256}`(사람 값 — §11) · `sheet_frames`(배선 값).

- **판정 파일 자리** 〔회차 6〕 → **D2-0528 ⑤ 로 바뀜**: 판정 파일을 저장소에 싣고 경로·sha 를 공용 `config/trainset.yaml` 로 옮김(값 같음 — 합친 설정 불변, 커밋 75e4196). 아래는 회차 6 때 문장(이력): `filled_path`·`filled_sha256` 는 `config.yaml` 쪽이 null 이고, 판정 파일이 있는 기계의 `config.local.yaml` 에 적는다 — 판정 파일이 `recipes/police/reviews/`(`.gitignore` 의 `reviews/`)에 있어 저장소에 실리지 않으므로, 공용 값에 경로를 적으면 파일이 없는 다른 기계의 build 가 `review_mismatch` 로 멈춘다(eval `item_forms.judgments_path` 선례). 지금 이 기계: `rule_calc` 만 적음(D2-0524 판정 파일), `interp_polarity_gate` 는 판정 전이라 null.
- **다른 파일의 키를 그대로 읽음**(한 곳): `qa.quality`·`qa.llm_generated_policy`·`qa.unknown_origin`·`qa.civil_prec_qa`·`qa.civil_qa_uses`·`qa.mrc_unanswerable_pairs`(`config/ingest.yaml`) · `sft.mix.police_share_targets`(`config/sft.yaml` — `admin_statute_qa_police` 는 이미 있음) · `synth.generation.pilot.police_ministries`(`config/synth.yaml`) · `holdout.near_dup`(`config/holdout.yaml`).
- **주석만 고친 곳**(값 불변): `config/ingest.yaml` 의 위 여섯 qa 키에 「읽는 쪽: trainset build(회차 6 배선)」 한 줄. 판 1.1 이 함께 적은 `rlhf_preference`·`tech_multisession_exception`·`knowledge_dialog_reference_loss` 는 trainset 이 **읽지 않으므로**(파라미터 없음) 고치지 않음 — 「읽는 쪽: trainset」이라 적으면 틀린 안내. `sft.yaml` 의 `sft.mix` 머리 주석(「derive·mix 계약」 → 「trainset·mix」)은 mix 구현 회차가 그 덩이를 고치는 중이라 그쪽 몫으로 넘김.
- 시험 선언: `packages/pmodel-testing/tests/test_p1_close_te.py` 의 `NEW_KEYS_SINCE_BASE` 에 `trainset`(잎 전부 한 키) · `READ_NEW_KEYS` 에 run 이 읽는 대표 잎.

---

## 11. 사람이 정할 것

| 번호 | 물음 | 상태 | 추천 | 이유 한 줄 |
|---|---|---|---|---|
| Q2-171 | 법령 문답 지시학습에 근거 조 글을 붙일까 | **닫힘 (가)**(D2-0489 잠정 → D2-0523 확정 — config 실키 회차 6) | (가) 붙임(SFT 만) | 모르는 사실을 지문 없이 외워 답하게 가르치면 지어내기가 늚 — 외우기는 강화학습의 조문 과제가 맡음 |
| Q2-169 | 긍정/부정 과제의 두 답 비율 | **닫힘 (가)**(D2-0489 잠정 → D2-0523 확정 — config 실키 회차 6) | (가) 원천 비율 그대로 + 기록 | 61:39 로 차이가 작고 줄이면 사람 저작 1.4만 건을 버림 |
| Q2-170 | 해석례 극성 규칙의 사람 검수 | **대체**(D2-0520 ② — 검수자 = 두 에이전트 독립 판정, D2-0523 정리) | 값은 config `trainset.interp_polarity_gate`(Q2-170 값 그대로), 못 넘으면 한 번 고치고 그래도면 보류 | 검수자만 바뀜(§5.9) |
| (닫힘 — smoke) | 계약 시험의 smoke 전체 예산 | **결정 D2-0491 ①** — 도구당 30초 × 도구 수 | — | 시험 식의 바닥 20 때문에 남은 어긋남은 조율자 확인(§8.4) |
| (닫힘 — 경찰 몫) | 행정 법령 문답 중 경찰청 소관을 경찰 몫으로 셀까 | **결정 D2-0491 ②** — sftgen 과 같은 기준으로 셈 | — | §5.3 |
| (새 — 규칙 계산 값) | 규칙당 과제 상한·규칙표 검수자 수 | **추천값으로 config 에 넣음(회차 6)** — 판정자 수 2 는 D2-0520 ② 로 정해짐, 상한 100 은 D2-0524(조율자 기록)에 적힌 값이고 Q2 번호·사람 결정 번호가 없음 → ~~사람 확인 남음 → Q2-180~~ **닫힘 — D2-0528 ④(100 그대로)** | config `trainset.rule_calc` 의 지금 값 | 소량 파일럿(D2-0489 [4]) · 규칙 하나의 오류가 그 과제 전부를 틀리게 함 |
| (새 — 회차 6) | 판정 파일(`recipes/police/reviews/`)을 저장소에 실을까 | ~~사람 확인 → Q2-181~~ **닫힘 — D2-0528 ⑤ 실음**(커밋 75e4196) | **실음**(`.gitignore` 에 `!recipes/police/reviews/` 예외) | 판정 파일은 실행이 읽는 고정 데이터(D2-0520 ①)라 내려받은 사람이 같은 결과를 내려면 필요 — 실은 뒤에는 경로·sha 를 `config.yaml` 로 옮겨 기계마다 적지 않아도 됨 |

정본 문안은 `docs/decisions/open.md` 의 같은 번호(Q2-169·171 닫힘, Q2-170 대체 — D2-0523). 「새」 둘은 Q2-180·Q2-181 로 등록(회차 6 — 감사 GE176).

---

## 12. 선행 연구 비교 — 법률 QA → 지시학습·검증 가능 보상 과제

> 아래는 **원문 확인 전(㉡ 기억)** 의 비교다. 연구논문 전제(원칙 11)상 인용은 원문 확인 뒤에만 쓴다. 판 1 때 연구 비교를 막던 D2-0482 는 D2-0489 로 풀렸다 〔GE166〕 — **조사 요청(researcher, 조율자 경유)**: 각 항목의 과제 정의·보상 정의·수치를 원문으로 확인해 `docs/research/2026-11-14_p4a-legal-task-conversion.md` 로 박제하고, 이 절의 「우리 선택」 열이 선행과 어긋나는 곳을 표시. 공휴일 표 출처·권리(§5.8)도 같은 요청에 묶음. 구현 회차를 막지 않으며, **파일럿 보고(§14 ④) 전**에 있어야 함.

| 선행(확인 대상) | 그들이 한 것(확인 필요) | 우리 선택과의 관계 |
|---|---|---|
| Tülu 3(2024)의 RLVR | 정답을 기계로 확인할 수 있는 과제에만 보상, 이진 보상 | 같은 원칙 — 열린 답·집합 F1 만 보상, 우연 정답률 높은 꼴은 RL 에서 뺌(§6.3) |
| DeepSeek-R1(2025) | 규칙 기반 정답 보상 + 형식 보상 | 정답 보상은 같음. 형식 보상은 **대조 갈래**(`format-1`)로만 |
| Spurious Rewards(2025) | 무작위·형식 보상만으로도 특정 계열 모델 성능이 오르는 현상 | config `rl.control_arms` 의 random·format 대조 갈래가 이 위험을 잼 |
| LegalBench(2023) | 기존 법률 데이터를 분류·추출 과제로 바꿔 모음 | 원천 필드를 정답으로 쓰는 변환만 함. 학습 과제이고 평가 묶음과 경계 검사(§7)로 갈라 둠 |
| LawBench(2023, 중국법) | 조문 암송·조문 예측·죄명 예측 등 | T9·T10·T5·T8 과 같은 갈래 |
| LBOX OPEN(2022, 한국 판례) | 사건명·법령 분류, 결과 예측, 판례 요약 | T4·T5·T6 과 가까움. 주문 라벨을 주문 문구에서 다시 지음(D2-0085 ⑥) |
| SQuAD 2.0(2018) | 답 없는 질문을 섞은 기계독해 | T3 「답 없음」·T3′ 쌍 — 실행 몫 규칙(§6.3)·반대 쌍(§5.10) |
| Gekhman 외(2024) | 모르는 새 지식으로 지시학습하면 지어내기가 늚 | Q2-171 의 추천 근거 |
| Unilaw-R1(2025) 등 법률 RL | 법률 문항 RL(규모·효과는 `docs/research/2026-11-15_v1-data-plan-comparison.md` §7 [4] 를 직접 확인) | T14 규칙 계산 RL 파일럿의 비교 대상 〔D2-0489〕 |

---

## 13. 수용 시험(TS — test-engineer 몫, 구현자와 분리)

| id | 시험 | 음성 대조 | 회차 |
|---|---|---|---|
| TS-01 | 조문 번호(T9) 적격·오답 고르기가 derive `articles.py` 와 같음 · B1′ 의 씨앗이 `seed` 파라미터와 무관 | 범용 제목 목록을 한 줄 바꾸면 실패 · `seed = 7` 로 돌려도 B1′ 집합 같음 | 2 |
| TS-02 | 판시 극성(T7) 분절·적격이 derive 와 같음 | 열거 글자 하나를 빼면 실패 | 2 |
| TS-03 | 경계 B1~B7 — 합성 보존 목록·차단목록·근접 색인에 든 기록이 산출에 없음, 장부에 이름대로 셈 | 차단목록 대조를 끄면 postcheck 가 잡음 | 2 |
| TS-04 | `reward.gold_passes` | 정답을 다른 조로 바꾼 과제를 넣으면 실패 | 3 |
| TS-05 | 사전 검증 셋 전부 통과 · 검증기 하나를 「포함 일치」로 망치면 적대 항목이 실패 · 날짜 적대 항목 | (같음) | 1 |
| TS-06 | 모든 RL 과제 chance < 0.25 · 답 없음 몫이 3u < a | 4지 과제를 RL 로 내게 하면 실패 · 답 없음 몫 자르기를 끄면 실패 | 2(문턱) · 3(답 없음) |
| TS-07 | 019 라벨이 `disposalform` 을 읽지 않음 | 그 필드로 라벨을 매기게 하면 실패 | 4 |
| TS-08 | 결정성 — 같은 입력 두 번 → 바이트 같은 산출, `num_workers` 와 무관 | — | 2 |
| TS-09 | 몫 표지 — 이 도구가 쓰는 이름 ⊆ `share_tags_known` | 목록에서 이름 하나를 빼면 `share_tag_unknown` | 3 |
| TS-10 | 보류 과제(T12·T14 검수 전)가 산출 0·장부에 전량 보류 이름 | — | 4·5 |
| TS-11 | 사본 동일성 — `_vendor/pmodel_verify` 가 RELEASES 의 vf-2 행과 같음 · 사전 검증 셋 모듈이 사본에 듦 | 사본 한 바이트를 바꾸면 실패 | 1 |
| TS-12 | 배선 전후 `pmodel status --json` 의 단계 3 단계들 상태·run_key 불변 | — | 6 |
| TS-13 | 019 주문 구간·문서 머리가 프롬프트에 없음 · 115 RL 프롬프트에 참조조문·근거 발췌가 없음 · **T2·T9·T14 RL 프롬프트에 근거 조 글이 없음** 〔GE154〕 | 지우기를 끄면 실패 · `law_qa_context = unit` 에서 RL 에 조 글이 붙게 하면 실패 | 3·5 |
| TS-14 | 근접 해시 사본이 pbench `near_human` 과 같은 판정(고정 글·틀 뗀 변형·밴드 3 개 경계·길이 비 경계·짧은 글) 〔GE152〕 | 밴드 문턱을 2 로 바꾼 사본이 실패 · 색인 규칙 판이 다르면 precheck 거부 | 2 |
| TS-15 | 문서 단위 보존(항목 열쇠 빈 값, `exclude_item`)인 판례 문서에서 나온 T6·T7·T8 이 0 · 기록 단위 보존 기록의 SFT·RL·쌍이 0 〔GE150·GE151〕 | `split.no_registered_docs`·`split.no_registered_records` 를 끄면 합성 fixture 가 샘 | 2·3 |
| TS-16 | 검증기 지문 — 공용 정규화 모듈을 바꾸면 기대는 검증기 sha 가 바뀜, `qa-roundtrip-1` sha 는 vf-1 과 같음 〔GE158〕 | — | 1 |
| TS-17 | 선호 쌍 — `abstain_preferred`·`answer_preferred` 수가 같음 · chosen ≠ rejected · 세 산출의 `exposure_key` 가 같은 기록에서 같음 | 반대 쌍을 끄면 실패 | 3 |
| TS-18 | 날짜 계산기 — 규칙 행마다 손으로 셈한 사례(초일 산입·불산입, 월말, 말일 토요일·공휴일 연장, 연장 없는 예외) | 휴일 표에서 하루를 빼면 그 사례 실패 | 5 |
| TS-19 | 규칙 계산 — 같은 프롬프트 0 쌍 · 틀마다 상한 · 근거 조 글 sha 가 다르면 `input_invalid` · 검수 양식 없으면 전부 보류 | 틀 하나만 쓰게 하면 실패 | 5 |
| TS-20 | prepview 사본이 chunk·derive·mix 와 바이트 같음(trainset 을 소비자 시험 목록에 더함) 〔GE169〕 | — | 2 |
| TS-21 | 검수 관문 — 양식 sha·행 집합·검수자 수가 어긋나면 `review_mismatch`, 기준 미달은 그 과제만 보류 | — | 4 |

---

## 14. 표본 실행 계획(파일럿 먼저)

1. `pmodel run trainset_verifiers` → 사전 검증 결과 확인 → 승인.
2. 원천마다 `pmodel run trainset_build_<원천> --limit 200`(문서·기록 해시 순 앞 200 — 단계 이름은 §9 〔회차 6〕; T14 는 표본도 규칙표 전부 — 규칙이 단위) — 보는 것: 장부 닫힘, 보류 이름별 비율(특히 T2 `article_unlocated`·T4 `disposal_unmapped`·T8 `reference_unparsed`), 경계 B1~B7 의 뺀 수와 **과제별 근접 적중**(T9 틀 노출 — GE167), `gold_passes` 100%, 과제별 표본 레코드 10 건을 `pmodel show` 로 읽어 꼴 확인, 외삽 시간·메모리.
3. **보류율 0.30 을 넘는 과제** — 계약 상수 「파일럿 보고 표시 문턱」(게이트가 아님 — 넘으면 규칙 표를 원천 표본으로 고치는 회차를 한 번 더 하고, 그래도 넘으면 그 과제를 보류로 보고; 생성으로 넘기지 않음) 〔GE168〕.
4. 사람에게 보고: 과제별 건수·보류율·경계 뺀 수·외삽 → 「진행」 뒤 전체 실행.
5. 해석례 극성(T12)·규칙 계산(T14)은 시트 → 두 에이전트 판정(D2-0520 ②) → 판정 파일 경로·sha 를 config(공용 `config/trainset.yaml` — §10, D2-0528 ⑤)에 적은 뒤에만 산출. 실행 순서 전체는 §9.1 〔회차 6〕. T14 는 강화학습 소량 파일럿(규칙당 상한)까지만 — 늘릴지는 rl 계약·파일럿 결과로.

---

## 15. 구현 회차 계획

각 회차의 끝 조건에 공통으로 들어가는 것: ① `pytest packages/pmodel-testing` **실패 0**(분야 어휘 시험 포함) ② `python3 scripts/ci/check_structure.py` 통과 ③ 그 회차 TS 통과 ④ `pmodel status --json` 의 기존 단계 상태·run_key 가 회차 전과 같음(배선 회차 6 은 대조로 확인) ⑤ 회차 보고(바뀐 파일·실패 0 증거·남은 일)에서 멈춤(D2-0347).

| 회차 | 담당 | 범위 | 끝나는 조건(공통 ①~⑤ 에 더해) |
|---|---|---|---|
| 0(이 회차) | contract-designer | 이 문서 판 1.1 · open.md 잠정 표시 · 계획·현황·설계 문안의 갈라짐 정리 | 감사 다시 받지 않음(조율자 지시) — 사람 결정 대기 0(D2-0491 로 둘 다 닫힘), 조율자 확인 하나(§8.4) |
| **1** | tool-builder · test-engineer(분리) | **(가) types.toml**: `sft_jsonl`·`rl_tasks`·`preference_jsonl`·`verifier`(§4.1 그대로 — 금지 어휘 0) 와 새 검사 이름(`task.enums`·`messages.prompt_roles`·`reward.*`·`pair.*`·`verifier.*`·`split.no_registered_docs`·`split.no_registered_records`)의 공용 검사 구현 **(나) `pmodel-verify` vf-2**: 검증기 여섯(`exact-1` 의 `date` 포함)·`answer-line-1`·공용 정규화 모듈·`DEPS` 지문 규칙(GE158)·별칭표·사전 검증 셋 .py 모듈(검증기마다 40 이상 — GE146)·RELEASES 행 **(다) `tools/trainset/` 최소 꼴(GE149)**: `tool.toml` 전부(§8 — 부모·measures·smoke·errors 열여섯·precheck 목록), `pyproject.toml`·`uv.lock`, 진입 모듈, `CONTRACT_VERSION = 1`, **세 명령의 파라미터 전부를 가진 파라미터 모델**(`implemented` = `verifiers` 명령 값만), `toolspec` 생성물, `_vendor/pmodel_verify` 사본, `verifiers` 명령과 그 postcheck(`trainset.vendored_same` 포함), README **(라) smoke**: 30초(D2-0491 ①) — 시험 상한 식의 남은 어긋남(§8.4)을 조율자·test-engineer 가 먼저 맞춤 | TS-05·TS-11·TS-16 · `pmodel-verify` 시험 · 계약 시험이 trainset 을 훑고 실패 0(「구현 몫」 예상 실패 없음 — build·sheet 는 `params.implemented` 로 거부) · smoke 합 ≤ 상한 |
| 2 | tool-builder · test-engineer | `build` 골격 · 입력 해석 · 경계 B1~B7(GE150·GE151·GE152 규칙 — 근접 해시 사본) · prepview 사본 · 문서 과제 T6·T7·T8(판례)·T9·T10 · RL 문턱 | TS-01~03·TS-06(문턱)·TS-08·TS-14·TS-15(문서 단위)·TS-20 · 합성 fixture |
| 3 | tool-builder · test-engineer | QA 과제 T1(근거 구간 표시 포함)·T2·T3(답 없음 몫)·T11·T13 · **선호 쌍 T3′** · QA 품질 기준 읽기 · 경찰 몫 이름(§5.3 — D2-0491 ②) | TS-04·TS-06(답 없음)·TS-09·TS-13·TS-15(기록 단위)·TS-17 |
| 4 | tool-builder · test-engineer | T4·T5(019 라벨 표 — 원천 표본으로 확정, 사실 구간)·T12(시작어 목록 — 원천 표본) · **`sheet` 명령(`interp_polarity` 틀)**·검수 관문 precheck | TS-07·TS-10(T12)·TS-21 |
| 5 | tool-builder(규칙표 초안 — 조율자 지시) → 두 에이전트 판정(D2-0520 ② — D2-0524) · test-engineer 〔회차 6 — 판 1.1 의 「contract-designer 가 규칙표 값을 채움」에서 바뀜〕 | **T14 규칙 계산**: 규칙표 `rule-calc-1`·날짜 계산기·공휴일 표(researcher 출처 확인 결과 반영)·코드 틀 · `sheet`(`rule_table` 틀) · 강화학습 소량 파일럿 크기 | TS-10(T14)·TS-13(T14)·TS-18·TS-19 · 규칙표 검수 시트를 사람에게 넘김 |
| 6 | contract-designer(배선) → 조율자 | config `trainset.yaml` 실키(cf1 선언 동반 — test-engineer) · recipe 단계 셋 · research 흐름 uses · 다른 흐름의 `derive_train` 바꿈 · 파일럿(§14) · 사람 보고 → 전체 | 장부 닫힘 · `pmodel status` 낡음 0 · 결정 대기 0 · TS-12 |
| 6 결과(2026-11-18) | contract-designer | **배선 끝**: config 실키(`trainset.yaml` + 이 기계 `config.local.yaml` 의 규칙표 판정 경로·sha) · 단계 열셋(§9 — 판 1.1 의 「셋」을 원천별로 나눔) · 흐름 여섯(§9) · `ingest.yaml` 주석 · cf1 선언(`NEW_KEYS_SINCE_BASE`·`READ_NEW_KEYS`) · 계약 문안(회차 3~5 의 ★). **남은 것**(조율자): §9.1 실행 순서(표본 먼저) · 해석례 극성 두 에이전트 판정 · 사람 보고 → 전체 · 장부에 회차 6 설계 범위 결정(원천별 단계·cpt 흐름 derive_train 유지·판정 경로 config.local·v0.1 `@v2` 고정) 기록 · 열린 결정 Q2-180(규칙당 상한)·Q2-181(판정 파일 저장소 수록). **다음 도구 판 거리**(감사 GE184): `params.py`·`tool.toml` 의 파라미터 설명 「Q2-169·171 잠정」 → 확정, types.toml `sft_jsonl` 주석에 T2 예외(§5.1). **구현 안건**(tool-builder — 회차 6 이 찾음): ① build 파라미터 모델이 `interp_polarity_gate`·`rule_calc` 를 모든 원천에 필수로 받아 판정 경로를 적으면 무관한 원천 run 까지 낡음 — 그 과제가 `tasks` 에 없으면 선택(없음 허용)으로 ② sheet 의 `interp_polarity_gate` 도 표본 크기만 읽는데 덩이를 통째 받음 — 같은 이유. 둘 다 계약 판 올림 거리(파라미터 꼴이 바뀜) | 이 행의 TS-12 대조 결과는 회차 보고 |

**회차가 따로 없는 일(조율자가 순서를 정함)**: ~~CPT 규칙 QA 경로(§1.3 ④ — trainset 판 2 `cpt` 추천)~~ → 판 2 문안 §19(회차 7~9 — §19.12) · 선행 연구 원문 확인과 공휴일 표 출처(§12 — researcher) · 엔진 설계 §E10 Q-E3·Q-E4 닫기와 장부 기록(GE165) · mix·rl 계약 안건(아래).

**영향받는 도구 목록**(조율자 통지용):
- derive — 동결(변경 없음, D2-0490).
- prep — 변경 없음(config 주석의 읽는 쪽만).
- pbench — 변경 없음(근접 판정 규칙의 사본 출처가 됨 — pbench `gen.py` 를 고치면 trainset·sftgen 사본 대조 시험이 깨지는 것이 정상; 115 평가 후보 안건 §1.3 ③ 은 따로).
- **sftgen**(구현 회차 1 진행 중) — 변경 없음(smoke 30초 그대로 — D2-0491 ①, 이름은 trainset 이 sftgen 에 맞춤).
- **mix** — ① 앞으로 SFT 혼합이 `sft_jsonl`·`preference_jsonl` 을 받을 때 `task.family`·`share_tags`·`evidence_span`·`exposure_key`(지시학습·강화학습·선호 쌍·CPT 문답 사이 노출 셈·상한)를 읽음 ② family 목록을 sftgen 목록과 합침 ③ `cpt` 의 `derived`·qagen 의 `covered` 가 `sft_jsonl`·`synthetic_sft_jsonl` 을 거부하는 precheck(§1.3 ④) ④ 새 요구 `split.no_registered_docs`·`split.no_registered_records` 를 소비자로서 확인 — mix 계약 안건.
- **qagen** — 사본 vf-1 그대로(뒤처짐 보고만) · `covered` 의 지시학습 타입 거부(§1.3 ④ — qagen 계약 안건).
- **rl** — `rl_tasks`·`verifier`·**`preference_jsonl`**(DPO 단계 재료 — config `rl.phases` 의 dpo)의 소비자 · 과제 목록 키 신설과 규칙 계산 과제 등록·소량 파일럿 몫(D2-0489 [4]) — rl 계약 안건.
- eval — 생성형 채점을 열 때 같은 검증기 사본(vf-2) — eval 다음 판 안건.
- 시험(test-engineer) — smoke 상한 식의 바닥 20 문제(§8.4 — 회차 1 전), prepview 소비자 목록, 새 공용 검사 이름들.
- 문서 — 데이터 계획 문서 갱신(D2-0489 「다음: 데이터 계획 문서·config 반영」 — contract-designer 다음 회차), 엔진 설계 §E10(GE165).

---

## 16. 감사 처리표(GE144~GE171)

| GE | 등급 | 처리 | 자리 |
|---|---|---|---|
| GE144 | 막음 | 이름 바꿈(family `statute`→`norm`, context_mode `article`→`unit`, 주석의 config 키 이름 → 「config 의 몫 이름 목록」) — §4.1 블록을 떼어 `pmodel_testing.static._types_toml_hits` 로 돌려 **0 건** ㉠(재는 법: 문서에서 ```` ```toml ```` 첫 블록을 잘라 그 함수에 넣음 — 결과는 이 회차 보고에) | §4.1 |
| GE145 | 막음 | 산출 역할 `bundle`(소비 역할 `verifiers`·산출물 이름 그대로) | §4 · §8 · §9 |
| GE146 | 막음 | 사전 검증 셋 = `src/pmodel_verify/probes/*.py` 데이터 모듈(사본 규칙 불변) | §6.2 · §6.4 |
| GE147 | 막음 | D2-0489 반영 — 날짜 정규화(`exact-1` 의 `date`, vf-2 함께)·선호 쌍(판 1 의 「내지 않음」 뒤집음)·규칙 계산 과제 T14 | §4 · §5.8 · §5.10 · §6.1 · §17 |
| GE148 | 막음 | **결정됨(D2-0491 ①)** — 상한 = 도구당 30초 × 도구 수, trainset 30초. 고친 시험 식(바닥 20)으로는 16개에서 630 > 600 이 남음 → 조율자 확인(§8.4) | §8 · §8.4 · §11 |
| GE149 | 고쳐야 함 | tool.toml 초안에 부모·measures·smoke·오류 · 회차 1 범위에 파라미터 모델 전부·진입 모듈·계약 판 상수·pyproject/uv.lock | §8 · §15 회차 1 |
| GE150 | 고쳐야 함 | 항목 열쇠가 빈 문서 단위는 정책 무관 문서째 · 새 요구 `split.no_registered_docs` | §7 B1 ① · §4.1 · TS-15 |
| GE151 | 고쳐야 함 | 기록 단위는 QA 기록 id 로 대조 · 새 요구 `split.no_registered_records` · `exposure_key` 뜻 | §7 B1 ③ · §4.1 · TS-15 |
| GE152 | 고쳐야 함 | 근접 = pbench `gen.py` `near_human` 규칙 사본(sftgen 판 1.1 의 GE130·GE131 처리와 같은 규칙·출처) · 대조 시험 TS-14 · `inputs.near_rules_known` | §7 B4 |
| GE153 | 고쳐야 함 | 답 없음 우연 정답률을 실행 단위로(3u < a 로 자름) | §6.3 · TS-06 |
| GE154 | 고쳐야 함 | 법령 조문 맞히기 RL 은 지문 없음 명시 · TS-13 | §5 T2·T9 · §5.1 · TS-13 |
| GE155 | 고쳐야 함 | CPT 규칙 QA 는 이 판 밖 — 추천(판 2 `cpt` 새 타입) · 그 전 막음 = mix·qagen precheck 제안 | §1.3 ④ · §15 영향 |
| GE156 | 고쳐야 함 | `task.evidence_span` 칸 | §4.1 · §5.7 |
| GE157 | 고쳐야 함 | `sheet` 명령(audit_sheet) · 표본 크기·검수자 수·상한의 config 자리 · 검수 관문 precheck | §2 · §3.3 · §5.9 · §10 |
| GE158 | 고쳐야 함 | 검증기 지문에 `DEPS`(공용 모듈 포함, 기대는 모듈 없으면 지금 식) · TS-16 | §6.2 |
| GE159 | 고쳐야 함 | 115 참조조문 = T1 · 해석례 요약 = T11 · 민사 판결 밖 7,918 = `subset_out_of_scope` · 019 형사 2,626 숫자 | §5 표 · §10 |
| GE160 | 고쳐야 함 | `trainset.vendored_same` | §8 |
| GE161 | 고쳐야 함 | 부모 보존 목록은 `registry`(v0) 하나, v0.1 은 제어 입력만 | §3.1 · §8 |
| GE162 | 권고 | **결정됨(D2-0491 ②)** — sftgen 과 같은 기준·같은 키·같은 판정(쉼표로 나눈 값) — 새 몫 이름 `admin_statute_qa_police` | §5.3 · §11 |
| GE163 | 권고 | 이름 정합(`share_tags_known`·`share_tag_unknown`·`source_not_allowed`·`inputs.sources_allowed`·`inputs.near_rules_known`·`police_ministries`) — sftgen.md 는 고칠 것 없음 | 머리 · §5.3 · §8 |
| GE164 | 권고 | open.md 잠정 표시·§5.10 오기 고침 · 머리 상태에 보류·재개 · §1 에 D2-0490 · 계획 §P4a·`docs/overview/status.md`·`docs/design/architecture.md` 에 한 줄씩 · 흐름 파일은 제안(§9) · 규칙 10 인용 고침 | 머리 · §1 · §9 · 해당 문서 |
| GE165 | 권고 | Q-E3·Q-E4 를 (가)로 썼음을 적고 엔진 설계 §E10 닫기·장부 기록을 조율자 몫으로 | §6.1 · §15 |
| GE166 | 권고 | D2-0489 로 연구 비교 막음이 풀림 — researcher 요청(파일럿 보고 전) | §12 |
| GE167 | 권고 | T9 틀 노출 — 과제별 근접 적중을 measure·파일럿에서 | §5 T9 · §7 · §14 |
| GE168 | 권고 | 보류율 0.30 = 계약 상수 「파일럿 보고 표시 문턱」(게이트 아님) | §14 ③ |
| GE169 | 권고 | prepview 사본 + 바이트 동일 시험(TS-20) | §8 [source] · §13 |
| GE170 | 권고 | B1′ 씨앗 = 계약 상수 0(derive 평가 후보 실행과 같음 ㉠), `seed` 와 무관 | §7 B1′ · TS-01 |
| GE171 | 권고 | T5 프롬프트 = 사실 구간만 · 죄명 하나라도 프롬프트에 있으면 RL 뺌 | §5 T5 · §5.4 |

---

## 17. D2-0489 반영 자리(감사 「D2-0489 반영 자리」 1~7)

| # | 자리 | 반영 | 이 문서 |
|---|---|---|---|
| 1 | 규칙 계산(기간·기한) 과제 — 규칙표 계약 상수(10~20 조항·근거 조문)·날짜 계산기(초일 불산입·초일 산입 예외·말일 휴일 연장)·공휴일 표 출처·권리·코드 틀만·틀 반복 상한과 measure·규칙표 사람 검수 관문(값은 config) | T14 | §5 T14 · §5.8 · §5.9 · §10 |
| 2 | 날짜 검증기를 vf-2 에 함께 | `exact-1` 의 `norm = date`(`datenorm-1`) + 날짜 적대 항목 | §6.1 · §6.4 |
| 3 | 강화학습 소량 파일럿 설정 키 — rl 쪽 과제 목록은 rl 계약 안건 | `trainset.rule_calc.per_rule_max`(사람 값, 추천 100) · rl 계약 안건 표시 | §5.8 · §10 · §15 영향 |
| 4 | 답 없음 쌍 — `preference_jsonl` 채움(016 18,450 + 017 18,000)·017 포함 추천·세 번 쓰임 노출 규칙·설정 주석의 읽는 쪽 | T3′ · 반대 쌍 · 017 넣음 추천 · `exposure_key` 공유 · 주석 고침 제안 | §4.1 · §5.10 · §10 |
| 5 | Q2-169~171 잠정 — open.md 표시·설정 주석·Q2-170 값 자리 | open.md 세 항목에 잠정 표시 · `trainset.interp_polarity_gate` 자리 | §10 · §11 · open.md |
| 6 | 경찰 몫 이름 — 구조는 맞음, GE162·GE163 남음 | GE162 결정(D2-0491 ②)대로 §5.3 · 머리 이름 정합 | §5.3 |
| 7 | 회차 표·영향 목록에 과제·쌍, rl(선호 쌍 소비자)·데이터 계획 문서 갱신 | 회차 3(쌍)·회차 5(규칙 계산) · 영향 목록에 rl·문서 | §15 |

---

## 18. 구현 기록(tool-builder — 계약 문안이 아니라 구현 회차가 남기는 절)

### 18.1 구현 회차 1(2026-11-15) — types.toml 네 타입 · `pmodel-verify` vf-2 · `tools/trainset/` 최소 꼴 · `verifiers` 명령

- **(가) types.toml**: §4.1 블록을 글자 그대로 옮김(`sft_jsonl` 새로, `rl_tasks`·`preference_jsonl`·`verifier` 자리표시를 채움) + 판 이력 한 줄. 분야 어휘 `static._types_toml_hits` = 블록 0 건·파일 전체 0 건 ㉠. 새 검사 이름의 구현은 `tools/trainset/src/pmodel_trainset/trainchecks.py`(옛 이름은 derive·pbench 공유 사본 `typechecks.py` — 봉인 도구라 고치지 않고 회차 2 에 바이트 사본으로 들임).
- **(나) vf-2**: 검증기 여섯(`exact.py`·`set_f1.py`·`issue.py`·`mrc.py`·`mcq.py`·`format_check.py`) + `answer_line.py`·`norms.py` · `DEPS` 지문(`registry.module_sha256` — DEPS 없으면 옛 식, `qa-roundtrip-1` sha 가 qagen 의 vf-1 사본과 같음 ㉠) · `ALIASES` · 정답 렌더 `gold`(build 의 `reward.gold_passes` 가 씀) · 사전 검증 셋 `probes/*.py`(일곱 검증기 모두, 갈래마다 10 이상 — 40~47 개) · RELEASES `vf-2` 행. qagen 사본은 vf-1 그대로(뒤처짐 허용).
- **(다) 도구**: tool.toml(부모·measures 스물·smoke 30초·오류 열여섯·시작 전 목록), 파라미터 = 세 명령 합집합 `TrainsetParams`(생성물 `[parameters]`) + 명령별 모델, `verifiers` 명령과 사후 검사(`verifier.header`·`verifier.probes_all_pass`(사본으로 다시 돌려 대조)·`trainset.vendored_same`(사본 무결성·판·지문 재계산)·`artifact.*`). `build`·`sheet` 는 `params.implemented` 가 거부.
- **계약과 다르게 둔 곳(보고 — 문안 갱신은 contract-designer)**: ① sheet 의 여럿 입력 역할 이름 `sheet_qa`·`sheet_clean`(§3.3·§8 의 `qa`·`clean` 은 build 의 같은 이름과 겹쳐 spine 로더 `spec.py` 가 「[[consumes]] 역할 중복」으로 거부) ② measure `trainset.probes`·`trainset.sheet_rows`(§8 의 `verifier.probes`·`sheet.rows` 는 계약 시험 「measure 이름 앞머리 = 도구 이름」에 걸림) ③ sheet 입력의 권리 행위 = train(선례 없음 — 보수 쪽).
- **검증기 동작의 설계 범위 안의 결정**: `abstain-1` 고정 문구 = 「답 없음」 · `article-1` 에서 기대 열쇠에 법령 이름이 없으면(「제5조」) 조 부분만 대조(법령이 질문에 주어진 T9) · `exact-1(date)` 는 글 전체가 날짜 하나여야 함(뒤 요일 괄호·마침표만 허용) · `text` 정규화는 대소문자·안쪽 공백을 지우지 않음 · `mcq-1` 은 문자 앞 글·문자 둘을 읽지 않고, 보기 글을 함께 쓰면 그 보기와 같아야 함.
- **발견(보고)**: `qa-roundtrip-1`(qagen 생성 검사)은 「참.」처럼 한 글자 + 마침표를 앞 번호표(「가.」)로 보고 지워 참거짓 왕복을 불일치로 판정한다 ㉠(사전 검증 셋에 박제). 바꾸려면 새 이름 `qa-roundtrip-2` — qagen 계약 안건.

### 18.2 구현 회차 2(2026-11-16) — `build` 골격 · 경계 B1~B7 · 문서 과제 T6·T7·T8(판례)·T9·T10 · 강화학습 문턱 · `qa-roundtrip-2`(vf-3)

- **모듈**: `build.py`(후보 → 경계·판정 → 채널별 레코드·장부·measures — 순수 함수, 사후 검사 `trainset.rederive` 가 같은 함수로 다시 지음) · `doctasks.py`(문서 과제 후보 — T7 분절·적격과 T9 오답 고르기·섞기는 derive `tasks.py` 의 상수·몸 그대로, 학습 기록의 `meta.qa.question` 도 derive 와 같은 틀 글이라 차단목록 파생 층 열쇠가 봉인 후보와 같은 글로 대조됨) · `boundary.py`(보존 목록·차단목록 id 층 판정 꼴 `HeldView`, 경계 순서) · `nearhash.py`(pbench `norm`·`near`·`mhash`·`gen.near_human`·`final.compare_key` 사본 — sftgen 사본과 같은 출처, **보기 포함 꼴**까지) · 바이트 사본 `typechecks.py`·`articles.py`(derive·pbench 와 같음 — §18.1 의 예고대로) · `checks.py`(입력 읽기·시작 전 검사 전수·사후 검사).
- **장부 단위** = (과제, 채널) 마다 후보 하나 — 강화학습이 있는 과제(T8·T9·T10)는 지시학습·강화학습 두 채널, T6·T7 은 지시학습만. `trainset.ledger.by_input` 의 열쇠가 `<과제>.<채널>`. 경계는 두 채널에 같이, 강화학습만 빠지는 이름은 `reference_unparsed`·`rl_answer_in_prompt`·`chance_too_high`.
- **경계 순서(설계 범위 안의 결정)**: 원 정제 제외(`excluded_upstream`) → 단위 열쇠(B1 `held_out` → B1′ `distractor_of_held_out` → B2 `held_out_v01` → B3 id 층 `blocklist` → B7 id 층 `blocklist_gen`) → 과제 판정 사유(derive 탈락 이름 + `section_missing`·`no_number`·`ambiguous_slot`) → 글(B3 파생 층 `blocklist` → B4 `eval_similar` → B7 파생 층) → B5 `marked`(학습 뷰에서 빠진 문서). 빠진 수의 합은 순서와 무관하고 이름 귀속만 순서를 따름. B1′ 는 보존 목록 **v0** 의 조문 문항만(derive 평가 후보가 v0 위에서 지어짐) — v0.1 추가 조는 B2.
- **T8 참조조문**(설계 범위 안의 결정): 지시학습 답 = 원천 `## 참조조문` 글 그대로. 강화학습 정답 = 그 글을 `article-1` 열쇠로 바꾼 집합(앞 열거 표지 「[1]」·「가.」 는 나눔표로 바꿔 법령 이름에 섞이지 않게) — 열쇠가 없거나 법령 이름이 한글·영숫자·가운뎃점 2~40자가 아니면(「구 형법(… 개정되기 전의 것)」·이름 없는 「제3조」) 강화학습만 `reference_unparsed`. 우연 정답률 = 「가장 흔한 집합을 늘 답함」의 기대 F1(실행 값) — 0.25 이상이면 그 실행의 T8 강화학습 전부 `chance_too_high`.
- **T10 조문 빈칸**(설계 범위 안의 결정 — 계약 「숫자 + 단위 토큰」의 구현): 단위 = 원·만원·억원·천원·개월·년·일·시간·분·초·세·명·퍼센트·%·배·회·층·제곱미터·킬로미터·미터·킬로그램·톤·리터. 「제N조」 수·네 자리 연도·「3분의 2」의 「3분」은 뺌. 본문에 한 번만 나오는 토큰만 후보(두 번 이상이면 가려도 답이 보임 — `ambiguous_slot`), 그 가운데 sha256(`cloze:<seed>:<문서>#<조>:<자리>`) 최소를 가림. 지시학습·강화학습 모두 가린 조 글을 지문으로 실음(`context.mode = unit`).
- **강화학습 문턱**: 열린 답(`exact-1`) 과제는 우연 정답률 0(계약 §6.1), 집합 과제는 실행 값. 0.25 이상은 강화학습에서 뺌. 사후 검사 `trainset.chance_below` = 레코드마다 < 0.25 이고 measure `trainset.chance` 와 같음.
- **사후 검사(통과해야 manifest)**: 공통 레코드 검사는 typechecks 사본의 `training_jsonl` 판정을 같은 이름으로(강화학습은 `messages.roles` 대신 `messages.prompt_roles`), 선호 쌍은 같은 조각으로 따로 · `record.required_fields` 에 판 1.1 의 meta 칸 · `task.enums` · `reward.*` · `split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`(차단목록 두 층 독립 재계산) · `trainset.rederive`(같은 입력으로 다시 지어 바이트 대조) · `trainset.near_recheck`(근접 기억을 쓰지 않고 레코드마다 다시) · `trainset.marks_recheck` · `trainset.answer_not_in_prompt` · `trainset.ledger_closure` · `trainset.no_absolute_paths` · `trainset.calc_prompt_unique`(지금 T14 없음 — 빈 판정).
- **시작 전 검사 전수**(build): 파라미터(구현 과제·몫 이름·근접 짧은 글 규칙 값 있음) · 입력 manifest·표본 아님 · 입력 경계 재검사(정제 문서·보존 목록 둘·차단목록·검증기 묶음 머리·사전 검증 통과) · 보존 판 같음 · v0.1 ⊇ v0 · 차단목록 정규화 판 · 근접 색인 규칙 판 · 표시 겹 덮음(학습 뷰를 실제로 지어 봄) · 원천 하나·허용 원천·과제↔원천 · QA·법령 입력 원천 · 검증기 sha(이 도구가 보상에 쓰는 넷) · 철회 · 권리(train).
- **결정성·재개**: 단일 프로세스(`num_workers` 는 받되 결과와 무관 — 병렬화는 파일럿 시간을 보고 뒤 회차). 산출 셋을 차례로 확정하므로 중간에 죽으면 확정된 것은 남고, 다시 돌리면 남은 것을 같은 바이트로 지음(시험: 첫 산출 확정 직후 프로세스를 죽였다가 재개 → 셋의 content_id 가 한 번에 돈 것과 같음 · 세 번째 실행은 셋 다 재사용).
- **`qa-roundtrip-2`(검증기 판 vf-3)**: 회차 1 이 찾은 결함(§18.1 「발견」)을 새 이름으로 고침 — 앞 목록 기호를 열거 글자 열넷·원문자·「1.」「(1)」「1)」만으로 보고, 떼고 남는 글이 없으면 떼지 않음. 나머지 규칙은 판 1 그대로(판 1 사전 검증 셋 전부에서 판정이 같고 박제된 결함 항목 하나만 뒤집힘 ㉠ `packages/pmodel-verify/tests/test_qa_roundtrip2.py`). 판 1 은 고치지 않음(이름-판 고정). RELEASES `vf-3` 행 · trainset 사본만 vf-3 으로(qagen 사본은 vf-1 그대로 — 뒤처짐 허용, sftgen 은 사본 없음). 왕복 일치를 쓰는 qagen 이 판 2 로 옮길지는 qagen 계약 안건.
- **실데이터 건조 실행(읽기만 — 산출물을 쓰지 않음)** ㉠: 승인 산출물(법령 정제 `5d7fc3014a2d`·판례 정제 `202ba460530d`·표시 겹 `9cb2b5758314`·보존 목록 v0 `8b1408a33847`·v0.1 `a2c512702d56`·차단목록 `c071258a33a6`·근접 색인 `7c231ef9215f`)을 임시 루트에 링크로 걸고 시작 전 검사·짓기·measures 만 돌림. 시작 전 검사는 철회 확인(임시 루트에 조상이 없어 「모름」)만 걸리고 나머지 전수 통과. **법령**: 조 205,783 → T9 지시학습·강화학습 각 89,207 · T10 지시학습 40,754 · 강화학습 40,682. 경계 — B1 5,585 · B1′ 16,181 · B2 0 · B3 3,160(T9 파생 층) · **B4 60,314(T9 만, 전부 밴드)** · B5 4 — 과제당. T10 판정 — `no_number` 138,672 · `ambiguous_slot` 4,588. 정답 자리 A·B·C·D = 22,403·22,233·22,440·22,131. 시간 — 시작 전 검사 73초 · 읽기 47초 · 짓기 179초(근접 대조가 대부분), 최대 메모리 4.7 GB. **판례**: 문서 121,708 → T6 지시학습 61,131(`section_missing` 55,063 · 원 정제 제외 973 · B1 4,541) · T7 27,192(판시사항 항목 123,736 — `no_marker` 86,642 · `multi_marker` 3,509 · `answer_in_prompt` 535 · B1 5,659 · B3 146; 소극 15,442 / 적극 11,750) · T8 지시학습 69,735 · 강화학습 51,610(`reference_unparsed` 13,987 · 정답이 프롬프트에 있음 4,138, 우연 정답률 0.026). B2·B4·B5 = 0. 정답 글이 질문에 그대로 든 지시학습(셈만) — T6 2,035(판결요지 = 판시사항 꼴) · T8 2,986. 시간 — 시작 전 검사 104초 · 읽기 64초 · 짓기 142초, 최대 메모리 5.6 GB(사후 검사의 근접 재검사가 이 위에 더 듦 — 파일럿이 잼).
- **발견(보고 — 사람·조율자)**: T9 학습 과제의 근접 적중이 B1~B3 뒤 후보의 약 40%(60,314 / 149,521, 전부 밴드)다 — 계약 GE167 이 예견한 「T9 틀 노출」보다 넓다. data-engineer 검증(2026-11-16, 스크립트 `scripts/research/2026-11-16_trainset_build_check/`)의 무작위 4,000건 표본 ㉢(직접 확인은 그 스크립트): 걸린 봉인 항목이 **같은 법령**인 것은 17% 뿐이고 83% 는 다른 법령, 밴드 적중은 문턱(3) 언저리에 몰림, 걸린 쌍의 글자 5-그램 Jaccard 중앙값 0.21(다른 법령)·0.48(같은 법령) — config 의 근접 문턱 0.8 을 넘는 쌍은 거의 없음. 적중률이 질문 길이에 반비례(20~39자 74% → 100자 이상 0) — 짧은 질문일수록 틀이 대조 글의 대부분이라 생기는 거짓 양성이다. 규칙(pbench `near_human` 그대로, 사본 결함 없음)은 바꾸지 않았다. 선택지(파일럿 보고 때 — §14 ②): (가) 그대로 — 사실상 「제목이 짧은 T9 를 뺌」 (나) T9 만 대조 글에서 틀·법령 이름을 떼고 제목 + 보기로 대조(계약 판 올림 — 근접 규칙이 pbench 와 갈라짐) (다) 계약 판은 그대로 두고 「같은 법령 봉인 항목에 걸린 것」을 따로 세는 measure 를 먼저 더해 건수를 본 뒤 정함. data-engineer 추천 (다).
- **data-engineer 검증으로 고친 것(이 회차 안)** ㉠ 건조 실행 재실행 수치는 아래: ① T10 — 단위가 낱말의 앞 조각인 토큰(「100세대」·「700세제곱미터」·「4ㆍ16세월호」·「2회계연도」·「50초과」·「1분기」·「1배출권」 — 221건)을 후보에서 뺌(`WORD_AFTER_UNIT`). ② T8 강화학습 정답 열쇠 — 법령 이름이 법령 끝말(법·법률·령·규칙·규정·조례·협약·조약·협정)로 끝나지 않으면(괄호 속 연혁 「…부칙 제2조로 폐지」를 이름으로 잡은 「로폐지」 등 828행) 또는 이름 앞에 「및」·「또는」이 붙어 이름이 잘렸을 수 있으면(「채무자 회생 및 파산에 관한 법률」 → 「파산에관한법률」 2,089행) `reference_unparsed`. 잘림의 원인은 검증기 `article-1` 의 나눔 규칙(`norms._LAW_SEP` 의 「 및 」) — 정본 고침은 검증기 새 판 안건(보상 쪽도 같은 함수라 점수는 일관됨). ③ T6 — 판결요지 자리표(「판결요지는 작성하지 않았습니다.」·「판결요지없음」 10건)를 `section_missing`. 고친 뒤 건조 재실행 ㉠: T10 지시학습 40,754 → 40,606 · 강화학습 40,682 → 40,557 · T8 강화학습 51,610 → 48,928(`reference_unparsed` 13,987 → 16,848, 우연 정답률 0.027) · T6 61,131 → 61,121. 나머지 수치는 위와 같음.
- **남은 관찰(결함 아님 — 기록)**: T8 강화학습 가운데 기대 조문 하나 이상이 판시사항에 든 것 9,732(18.9%) ㉢ — 「정답 글 전체가 프롬프트에 있음」만 거르는 계약 규칙(§5.1)에는 걸리지 않음. T7 같은 쟁점 글에 극성이 갈리는 쌍 7. B2 는 이 데이터에서 v0 = v0.1(98,331 단위 같음)이라 0 이 실제 값(작동은 합성 fixture 가 봄). `trainset.chance` 의 열린 답 0.0 은 측정값이 아니라 계약 규약값(§6.1) — 실측 상수 답 정답률은 T9 「제7조」 2.4%·T10 「3년」 6.5% ㉢. 장부 입력은 학습 뷰 기준이라 표시 겹이 조 헤딩을 지운 법령 조 2개는 후보로 세어지지 않음(원천 205,785 대 205,783).

### 18.3 v1 에서 가져온 것 / 버린 것(D2-0054 — 읽은 것: `dsm/pipeline/stages/s12_reinforce/run.py` 보상, `dsm/tools/harness/caseqa_score.py` 채점)

가져옴: 답 표지의 마지막 출현만 읽기(`answer-line-1`) · 조문 인용 F1. 버림: 「답 없음」 낱말이 글 어디든 있으면 형식 통과 · 관대 채점(나열 응답 정답)을 보상에 씀 · 예·아니오 둘 다면 「아니오」로 읽기 · 조문 열쇠에서 법령 이름 버리기. 표는 `tools/trainset/README.md`. T14 의 v1 모듈(`procedure.py`)과의 차이는 회차 5 메모.

회차 2(읽은 것: `dsm/pipeline/stages/s03_augment/prompts/f_cloze_short.yaml`·`README.md`) — 가져옴: 빈칸 정답은 원문에 그대로 있는 글이어야 함(v1 은 근거 구간을 규칙이 대조). 버림: 빈칸 문항을 모델이 짓고 규칙이 사후 대조하는 방식 — T10 은 가릴 자리를 코드가 원문 구조(수 + 단위 토큰, 본문에 한 번)로만 고름(모델 생성 0, 원칙 9).

회차 3(읽은 것: `dsm/pipeline/stages/s03_augment/_s03lib/derive.py` 의 `unanswerable_material`·오답 풀 규칙, `qaval.py` 머리) — 가져옴: ① 「답할 수 있는데 답할 수 없다」를 가르치면 과잉 기권이 생긴다는 경계 → 답 없음 실행 몫(3u < a)과 같은 수의 반대 쌍(answer_preferred) ② 오답 보기를 무작위로 채우지 않음(v1 「무작위 오답 금지 — 너무 쉬워진다」) → T2′ 오답 셋은 같은 법령의 다른 적격 조(derive 의 sha256 규칙), 셋이 안 되면 `too_few_articles`. 버림: 답 없음 문항을 규칙이 근거 문단을 지우고 모델이 발문을 쓰는 방식(v1 `by_construction` + LLM) — 이 판은 원천이 사람 저작으로 표시한 답 없음 기록(`answer.unanswerable`)과 그럴듯한 스팬만 씀(모델 생성 0).

### 18.4 구현 회차 3(2026-11-16) — QA 과제 T1·T2(T2′)·T3·T11·T13 · 선호 쌍 T3′ · 답 없음 실행 몫 · 경찰 몫 이름 · 근접 적중 주인 나눔

- **모듈**: `qatasks.py`(QA 기록 → 후보 — 과제 표·원천 하위 → 과제 표·법령 색인 `StatuteIndex`·B6 기록 단위 출처 규칙) · `build.py`(채널 일반화 — `sft`·`sft_mcq`(T2′)·`rl`·`pref`(「답 없음」 쌍)·`pref_answer`(반대 쌍 재료), 답 없음 실행 몫, 선호 쌍, measures) · `boundary.py`(기록 단위·exclude_doc 기록의 지문 문서 문서째·근접 적중 주인 되짚기) · `checks.py`(QA 기록·법령 학습 뷰·기록 표시 읽기, 시작 전 검사 추가, 사후 검사의 근접·표시·정답 노출 대조를 QA·선호 쌍까지). 다시 짓기(`trainset.rederive`)는 한 실행 안에서 한 번 지어 셋을 대조.
- **설계 범위 안의 결정**(계약 문안과 다른 곳은 ★ — 문안 갱신은 contract-designer):
  1. ★ T2 의 `source_doc_id` = 근거 조가 든 **법령 문서**(statute), `unit_key` = 조 열쇠 — §4.1 주석 「QA 과제는 doc_ref.doc_id」와 다름. 이유: T2 의 지문(`unit`)이 그 법령 조 글이고, 조 단위 보존(B1 ②)이 (문서, 조)로 그대로 걸려 `split.no_registered_units` 가 같은 열쇠로 다시 확인하며, `record.lineage` 가 statute 부모로 닫힘. doc_ref 문서(형사·행정 원천 안의 법령 글)는 문서째 보존 대조에만 씀(학습 뷰 빠짐은 보지 않음 — 그 문서는 law-clean 과 중복이라 prep 표시가 중복으로 빼, 보면 T2 의 16%(6,249)가 거짓 B5 가 됨 ㉠).
  2. ★ 강화학습 「정답이 프롬프트에 있나」(§5.1)는 지문 과제(context `embedded`·`doc`)면 **질문만** 대조 — 글자 그대로면 MRC 스팬 강화학습이 전부 빠져 §6.3 의 a = 0 이 되어 두 문장이 부딪힘. 사후 검사 `trainset.answer_not_in_prompt` 도 같은 규칙.
  3. T1 강화학습 프롬프트 = **질문만**(지문 없음) — 115 지문 문서(판결·재결문)에 참조조문·판결요지·판단 이유가 그대로 있어 붙이면 정답이 프롬프트에 듦(TS-13). 참조조문 원문·근거 발췌 글이 프롬프트에 있으면 강화학습만 `rl_answer_in_prompt`. 지시학습은 지문(`doc`)을 붙이고 「판단 · 근거 · 참조조문」을 답함, 근거 발췌 구간을 `evidence_span` 에.
  4. 답 없음 실행 몫: u 의 상한 ⌊(a − 1)/3⌋, sha256(`unans:<seed>:<id>`) 순으로 자름. a = 답 있는 스팬 + 보기 과제에서 바꾼 스팬. MRC 강화학습 세 과제의 `task.chance` = u/(u + a) 로 같음. measure `trainset.chance.unanswerable_share{u, a, u_cut, chance}`.
  5. 선호 쌍: 그럴듯한 스팬이 여럿이면 sha256(`plausible:…`) 첫째, 반대 쌍은 그 실행의 답 있는 스팬 지시학습 후보에서 sha256(`pair:…`) 순. 두 갈래 수 = min(답 없음 후보, 스팬 후보) — 넘는 쪽은 `pair_unbalanced`·`pair_not_selected`. `mrc_unanswerable_pairs = false` 면 `pairs_off`. 선호 쌍 레코드에도 `meta.qa{question, answer}` 를 실어 차단목록 파생 층 대조(`split.no_blocklist_hit`)가 같은 글로 돎.
  6. `mrc_choice` 강화학습: 정답 글이 학습 뷰 지문에 그대로 있으면 보기를 뺀 스팬 과제(`mrc-1`), 아니면 `choice_not_span`. **여러 줄 스팬**은 답 줄(answer-line-1, 한 줄)로 쓸 수 없어 강화학습만 `multiline_span`(실데이터에서 사후 검사 `reward.gold_passes` 가 2,137건으로 잡음 — 고친 뒤 0).
  7. T2′(4지)는 같은 과제 이름의 둘째 지시학습(id 끝 `:mcq`, `task.form = mcq`, 장부 채널 `sft_mcq`). 오답 셋 = derive `distractors`(근거 조 법령 문서의 적격 조, `seed`).
  8. 115 형사 분류 = 원천 `class_name` 이 「형사」로 시작(형사A(생활형)·형사B(일반형)). 법령 문답의 조 칸 `smClass` 뒤 공백(형사 95·행정 173 ㉠)은 떼고 판정.
  9. B6 기록 단위: 모델 생성 기록(`llm_permitted`·`llm_assisted`)은 사람 검토(`review.level ≠ none`)가 있고 `reviewed_llm_train = allow` 일 때만, 생성 모델 이름에 금지 계열이 부분 일치하면 제외, `synthetic`·`machine_noise` 제외 → `origin_excluded`.
  10. B5(QA): 기록 표시(prepview `record_view` — 중복·평가 겹침·위생 실패·가림 표지·지문 평가 겹침) · 지문 문서가 학습 뷰에서 빠짐 · 스팬 글이 학습 뷰 지문에 없고 뷰가 구간을 지웠으면 `marked`(안 지웠는데 없으면 `answer_not_in_context`). 사유는 measure `trainset.boundary.marked_why`(record:·passage:·span_cut).
  11. T11: 지문 문서를 못 찾으면 요약·지시만 = `instruction_only`, 질문 있음 = `doc_ref_unresolved`(config `qa.quality.context_dependent = attach_or_drop`). 답 길이 상한(`max_answer_chars_sft`)은 사람 답을 쓰는 T2·T11·T13 모두.
  12. T13: 지시 유형 칸 `instruction_case` 에 「법조문」이 들면 `instruction_type_excluded`. 답의 조 인용(`article-1`)이 법령 원문 조 열쇠 집합(이름은 검증기가 읽은 꼴)에 하나라도 없으면 `cited_article_missing` — 이름 없는 인용(「제3조」)은 확인할 수 없어 없는 것으로 셈(보수 쪽).
  13. 어느 요청 과제에도 들지 않은 기록(115 `other_qa` 등)은 장부 `qa_records.outside_tasks` 에 하위별로 셈(결측 ≠ 0).
  14. 근접 적중 주인 나눔(사람 결정 D2-0501 ③ — 규칙은 pbench 그대로, 셈만): measure `trainset.boundary.near_owner{과제: same_law, other_law, not_law_item}`. 보존 조(v0·v0.1)마다 derive 평가 후보와 같은 틀·오답 규칙(씨앗 0)으로 문항을 다시 지어 색인의 완전 일치 열쇠로 그 항목의 주인 법령 문서를 되짚음(봉인 묶음은 열지 않음 — 공개 재료만).
  15. 구현하지 않은 값(시작 전 거부 `param_value_not_implemented`): `law_qa_context = both`, `polarity_balance ≠ natural`, `qa.quality` 의 다른 값.
- **새 보류 이름**(계약 §5 표에 없던 같은 뜻의 공통 이름 — 문안 갱신 요청): `triage_excluded`·`prompt_missing`·`answer_missing`·`doc_ref_unresolved`·`answer_not_in_context`·`polarity_unknown`·`duplicate_option`·`choice_not_span`·`multiline_span`·`pairs_off`·`pair_unbalanced`·`pair_not_selected`. T2 「질문에 정답 조」는 계약의 `answer_in_prompt`(강화학습만) 대신 회차 2 의 강화학습 전용 이름 `rl_answer_in_prompt`.
- **실데이터 건조 실행(읽기만 — 임시 루트에 승인 산출물을 링크로 걸고 in-process 로 짓기·사후 검사까지, 진짜 output/ 에 쓰지 않음)** ㉠: 아홉 원천 모두 시작 전 검사는 철회 확인(임시 루트에 조상이 없어 「모름」)만 걸리고 나머지 전수 통과, 사후 검사 전수 통과(manifest 씀). 법령·판례의 회차 2 과제 수치는 회차 2 와 같음(T9 89,207 · T10 40,606/40,557 · T6 61,121 · T7 27,192 · T8 69,735/48,928).

| 원천 | 과제 | 후보 | 지시학습 | 강화학습 | 선호 쌍 | 주된 빠짐(후보 기준) |
|---|---|---|---|---|---|---|
| 115 | 쟁점(형사) | 11,821 | 10,456 | 7,667 | — | 보존 768 · 표시 313 · 극성 불명 283 · 강화학습만 참조조문 해석 실패 2,230 · 정답 노출 559 |
| 115 | 쟁점(그 밖) | 52,177 | 47,498 | 30,589 | — | 보존 1,465 · 표시 1,802 · 극성 불명 1,411 · 강화학습만 참조조문 15,763 · 정답 노출 1,146 |
| 형사 | 법령 문답 | 39,285 | 35,451 + 4지 35,412 | 35,186 | — | 보존 799 · 오답 보기 조 2,391 · 조 못 찾음 570 · 근접 15 · 표시 41 · 4지 오답 부족 72 |
| 형사 | 판결·결정·해석례 문답·요약 | 50,715 | 44,208 | — | — | 지문 없음(요약 지시만 3,881·질문 944) · 보존 1,017 · 표시 528 · 답 길이 137 |
| 행정 | 법령 문답 | 35,833 | 30,698 + 4지 30,642 | 30,425 | — | 보존 1,212 · 오답 보기 조 3,246 · 조 못 찾음 636 · 근접 13 · 4지 오답 부족 80 |
| 행정 | 판결·결정·해석례 문답·요약 | 54,167 | 45,063 | — | — | 지문 없음(요약 지시만 2,683·질문 3,145) · 표시 2,669 · 답 길이 607 |
| 민사 | 판결 문답 | 90,118 | 30,882 | — | — | 지시 유형 「법조문 제시」 51,279 · 판결 밖 하위 7,918 · 표시 39 · 인용 조 없음 0(남은 답에 조 인용 0 — 검사 공회전) |
| 016 | 스팬·예/아니오·보기·답 없음 | 370,646 | 306,584 | 266,978 | 33,446 | 표시 58,382(지문 중복 58,376) · 보존 1,202 · 답이 지문에 없음 4,144 · 강화학습만 보기→스팬 불가 8,611·여러 줄 2,141 |
| 151 | 스팬·예/아니오·보기 | 358,606 | 332,331 | 292,483 | — | 표시 24,910(지문 중복 24,880) · 답이 지문에 없음 1,352 · 강화학습만 보기→스팬 불가 1,530 |
| 017 | 스팬·예/아니오·답 없음 | 359,934 | 356,653 | 302,871 | 35,908 | 표시 2,562(지문 중복) · 답이 지문에 없음 716 |

  - 답 없음 실행 몫 ㉠: 016 u 16,770 / a 250,208(우연 0.063) · 017 u 17,984 / a 284,887(0.059) — 자른 것 0. 선호 쌍 두 갈래 같은 수(016 16,723씩 · 017 17,954씩).
  - 경찰 몫 ㉠(지시학습 + 4지 + 강화학습 줄 수): `criminal_statute_qa` 106,049 · `aihub_115_criminal_issue` 18,123 · `admin_statute_qa_police` 1,166. 4지 정답 자리 고름(형사 A 8,763 · B 8,871 · C 8,859 · D 8,919).
  - 극성(원천 비율 그대로 — Q2-169 잠정) ㉠: 115 형사 긍정 6,186 / 부정 4,270 · 그 밖 29,239 / 18,259 · MRC 예/아니오 016 13,972 / 13,916 · 151 24,408 / 11,630 · 017 38,688 / 14,804.
  - 지문 글자 수(자르지 않음 — §5.2) ㉠: 판결·결정·해석례 중앙값 2,119(형사)~3,038(행정)자, 최대 857,623자(형사 문서 하나) · 115 중앙값 3,373 · 최대 234,092 · MRC 중앙값 617~794 · 법령 조 글 중앙값 393~462.
  - **T9 근접 적중 주인 나눔(D2-0501 ③)** ㉠: 근접 60,314(전부 밴드) = 같은 법령 봉인 항목 10,132(16.8%) · 다른 법령 49,618(82.3%) · 조문 문항이 아닌 봉인 항목 564(0.9%). 법령 문답 근접은 형사 16(같은 5 · 다른 9 · 조문 아님 2) · 행정 21(5 · 13 · 3), MRC 근접은 모두 조문 아닌 항목(016 14 · 151 3).
  - 시간·메모리 ㉠(아홉 원천 동시, 짓기 + 사후 검사): 115 267초·10.0 GB · 형사·행정 약 300초·10 GB · 민사 234초·9.0 GB · MRC 573~699초·16.5~18.2 GB · 법령 655초·7.8 GB · 판례 555초·8.5 GB. 시작 전 검사 72~137초.
- **발견(보고 — 사람·조율자)**: ① MRC 지문 문서가 prep 표시에서 **중복으로만** 학습 뷰에서 빠져 그 지문을 쓰는 QA 기록이 B5 로 빠짐 — 016 스팬의 17.7%(51,861)·151 7.3%(20,856)·판결·해석례 문답 수백 건. 기록 자체는 중복이 아니고 같은 글이 대표 문서로 남아 있음. 계약 §7 B5 문안(「학습 뷰에서 지운 구간에 걸친 지문」)을 글자대로 따름 — 바꾸려면 계약 해석(추천: 중복으로만 빠진 지문은 씀, 평가 겹침·위생으로 빠진 지문은 그대로 뺌; 사후 검사 `trainset.marks_recheck` 도 같이). 【→ 사람 결정 D2-0505 ⑥ 으로 이 추천대로 반영됨 — §18.5】 ② 115 강화학습 참조조문 보류 30%(17,993) — T8 과 같은 법령 이름 꼴 규칙(「현행」·「구 …법(…개정되기 전의 것)」·「…규율」 등 이름 꼴 14,079 · 「및」 잘림 3,885 · 빈 칸 924 · 조 없음 806 ㉠). ③ 민사 판결 문답: 「법조문 제시」 지시 유형을 빼면 남은 답에 조 인용이 없어 결정 D2-0099 ⑦ 의 「인용 조 실재」 조건이 실제로 거르는 것이 0 — 두 조건 가운데 지시 유형 하나가 모두 거름. ④ config `sft.mix.police_share_targets` 에 `admin_statute_qa_police` 가 아직 없음(§5.3 「회차 3 전 조율자」) — 지금 config 로 행정 원천을 돌리면 시작 전 `share_tag_unknown`. ⑤ 지문 최대 857,623자 문서 — 자르기는 mix·sft 몫(§5.2).
- **data-engineer 검증(2026-11-16, 스크립트 `scripts/research/2026-11-16_trainset_qa_check/`)** ㉢(직접 확인은 그 스크립트): 장부 수지·경계(기록 단위 보존 적중 0·차단목록 두 층 0)·답 없음 몫·선호 쌍 같은 수·경찰 몫 판정·T9 근접 주인 나눔(독립 재계산 일치) 모두 PASS, FAIL 0. 더 찾은 것: 115 강화학습 질문에 정답 조 번호가 든 것 약 9%(T8 과 같은 「정답 글 전체」 규칙이라 남음 — T2 는 조 열쇠로 거름, 정책 통일은 계약 안건) · 115 근거 「발췌」의 60% 는 원천 요약 재서술(§5.7 용어) · 115 지시학습 지문의 `## 참조조문`·`## 판결요지` 구간에 정답이 그대로(§5.2 안건) 【→ D2-0505 ⑤ 반영 — §18.5】 · 경찰 몫 행정 원천 781 → 지시학습 388(보존 조가 경찰 법령에 몰림) · MRC 중복 지문의 74% 는 대표와 같은 글, 스팬 답 97% 가 대표 글에 있음.

### 18.5 구현 회차 3 보완(2026-11-16) — 사람 결정 D2-0505 ④ T9 근접 완화 · ⑤ 115 지문의 정답 구간 빼기 · ⑥ MRC 중복 지문 다시 넣기

- **고친 곳**: `boundary.py`(`NEAR_RELAXED_TASKS`·`Boundary.near_relaxed`·`by_text` 가 완화 결과를 셋째 값으로 돌려줌·`owners_ready`) · `qatasks.py`(`dup_only_passage`·`DUP_PASSAGE_TASKS`·`cut_answer_sections`·`ANSWER_SECTIONS`, `_base` 의 `dup_passage_ok`) · `build.py`(후보가 `passage_dup`·`cut_chars` 를 달고 다님, measure `near_kept`·`passage_dup_kept`·`evidence_chars.<과제>.sections_cut`) · `checks.py`(사후 검사 `near_recheck`·`marks_recheck` 가 같은 판정, 새 사후 검사 `trainset.sections_cut`, `doc_mark_of`·`owners_ready` 배선) · `tool.toml`(sft 사후 검사 목록에 `trainset.sections_cut`·measure 문안 — `toolspec --sync-copies` 로 `meaning.py` 갱신). 봉인 도구(derive·pbench)·types.toml·config·레시피는 건드리지 않음. 판(`0.1.0`)은 올리지 않음 — 이 도구의 실산출이 아직 하나도 없고(`output/trainset` 없음) `uv.lock` 수정 금지라, 첫 실산출 전까지 한 판으로 둠.
- **설계 범위 안의 결정**(계약 문안과 다른 곳은 ★):
  1. ④ 완화는 `Boundary.near_relaxed` 한 곳: 과제가 `article_number` 이고 `owners_ready`(법령 문서로 주인 되짚기 재료가 있었음)일 때, 걸린 봉인 항목들의 주인(`near_owner_class`)이 `same_law` 가 아니면 근접을 빼지 않음. 한 후보가 여러 항목에 걸렸고 하나라도 같은 법령이면 뺌. 완화한 뒤에도 B7 파생 층은 이어서 대조. 사후 검사 `trainset.near_recheck` 는 같은 함수로 레코드의 질문·보기·`meta.source_doc_id` 에서 다시 판정(강화학습 레코드는 보기 없이 질문만으로 되짚음 — 같은 법령 항목이 보기 포함 꼴에만 걸렸던 후보는 짓기에서 먼저 빠지므로 사후 검사가 더 느슨해지지 않음). ★ 계약 문안 「걸린 봉인 항목의 법령」은 공개 재료로 되짚을 수 있는 조문 문항의 법령 문서(회차 3 의 near_owner 나눔과 같음) — 되짚지 못한 항목(조문 문항 아님)은 「다른 법령」과 같이 남김(결정문 「다른 법령·조문 아닌 항목에 걸린 것은 학습에 둠」).
  2. ⑤ 빼는 구간 = 헤딩 줄이 정확히 `## 참조조문`·`## 판결요지`(두 단계)인 줄부터 다음 `## ` 헤딩 앞까지. 세 단계 헤딩·글 속 같은 낱말은 구간이 아님. 지시학습 지문(T1 `doc`)에만 — 강화학습은 처음부터 질문만이라 그대로. ★ `## 재결요지`(재결문 머리)·`## 판례내용`·`## 판시사항`·`## 참조판례` 는 결정문에 없어 빼지 않음.
  3. ⑥ 「중복만」 = 문서 사건에 `duplicate`(대표가 아닌 문서)만 있고 다른 빠짐 사건(`reserved_duplicate`·`eval_overlap`·`reserved_doc`·`hygiene_fail`·`mask_tag`·`empty_view`)이 없으며, 문서 표시에서 중복을 지워도 빠짐이 없을 때(prep 이 사유를 하나만 사건으로 남겨 중복 뒤 평가 겹침이 가려지므로 표시를 직접 다시 봄). 표시를 못 읽으면 거짓(보수 쪽). ★ 대상 과제는 결정문의 「MRC(016·151)」에 017 뉴스 MRC 를 더한 `mrc_*` 전체(→ 사람 결정 D2-0510 ① 로 이 범위가 결정됨 — 코드는 그대로, §18.6) — 같은 어댑터·같은 판정이고 017 도 같은 이유로 빠지고 있었음(2,562, ㉠ 아래). 016·151 만으로 좁히려면 `DUP_PASSAGE_TASKS` 한 줄. 판결·결정·해석례 문답(T11)의 중복 지문은 이 결정 밖이라 그대로 B5(수백 건).
- **시험**(`tests/test_trainset_d2_0505.py` 12건 — 합성 fixture 만): 구간 빼기 단위·115 종단(헤딩 줄 0·`context.chars` = 뺀 뒤 글자 수·강화학습 프롬프트에 `## ` 없음)·T9 완화 단위(같은 법령/다른 법령/다른 과제/재료 없음/B7 이어짐)·종단(L2 제5조 문항과 같은 글을 근접 색인에 더함 → 남음)·중복 지문 단위와 종단(D03 다시 들어옴, D04 중복 + 평가 겹침·D05 보존 문서 중복은 그대로 뺌). **음성 대조** 5건이 잡힘: 구간을 안 빼면 `trainset.sections_cut` · 완화를 끄면 같은 후보가 근접으로 빠짐(3건) · 사후 검사의 완화 판정을 끄면 `trainset.near_recheck` · 중복 지문 판정을 끄면 `trainset.marks_recheck` · 다시 넣기를 끄면 기록이 B5 로 빠짐. 합성 fixture(`trainset_qafix.p115`)에 두 구간을 더함 — 기존 시험은 그대로 통과.
- **실데이터 건조 실행**(읽기만 — 임시 루트에 승인 산출물을 링크로 걸고 in-process 로 짓기·사후 검사까지, 진짜 output/ 에 쓰지 않음, 판 전(HEAD 사본)·후를 같은 입력으로 나란히) ㉠: 다섯 원천(법령·115·016·151·017) 모두 시작 전 검사는 철회 확인만 걸리고 사후 검사 전수 통과(manifest 씀). 후보 수는 전·후 같고 115 강화학습 산출은 바이트까지 같음(content_id 같음).

| 원천·과제 | 전 | 후 | 바뀐 것 |
|---|---|---|---|
| 법령 T9 지시학습 | 89,207 | 139,388 | +50,181 = 근접 적중 60,314 중 같은 법령 10,132 만 뺌(B4 60,314 → 10,132), 다른 법령 49,618 + 조문 아닌 항목 564 = 50,182 를 둠(그 가운데 1건은 학습 뷰에서 빠진 문서라 B5) |
| 법령 T9 강화학습 | 89,207 | 139,388 | 같음(보기 없는 질문 꼴 — 같은 후보) |
| 115 지시학습 | 57,954 | 57,954 | 수는 같고 지문이 짧아짐(아래 115 지문) |
| 016 지시학습 / 강화학습 / 선호 쌍 | 306,584 / 266,978 / 33,446 | 364,960 / 320,954 / 36,694 | +58,376 / +53,976 / +3,248 — 다시 들어온 후보는 아래 |
| 151 지시학습 / 강화학습 | 332,331 / 292,483 | 357,211 / 316,420 | +24,880 / +23,937 |
| 017 지시학습 / 강화학습 / 선호 쌍 | 356,653 / 302,871 / 35,908 | 359,215 / 304,899 / 35,940 | +2,562 / +2,028 / +32 |

  - **115 지문**(지시학습 57,954 레코드, 기록을 직접 셈 ㉠): 정답 구간을 뺀 레코드 형사 10,335 / 10,456 · 그 밖 31,698 / 47,498(재결문 14,409 문서는 `## 참조조문`·`## 판결요지` 헤딩이 없음 — 재결문 머리는 `## 재결요지`). 뺀 글자 5,346,896 + 21,475,048. 지문 글자 수 중앙값 3,373 → 2,973 · 평균 4,382 → 3,919 · 최대 234,092 그대로 · 구간 헤딩이 남은 레코드 42,011 → 0. **정답 노출**(정규화한 정답 참조조문 글 전체가 지문에 부분 문자열로 있는 레코드 — 내가 잰 방식이라 결정문의 44% 와 방식이 다름): 91.9%(52,535 / 57,144) → 24.3%(13,899) · 정답 조 하나라도 지문에 글자로 있음 98.5% → 76.5%. 남은 노출 13,899 의 구간: 재결문 `## 이유` 안 「관계법령」 줄 9,976 · `## 판례내용` 3,465(`판시사항`과 함께 든 1,057 포함) · `## 판시사항` 247 · `## 참조판례` 78 등 — 헤딩 구간이 아니라 본문에 인용된 법령이라 이 결정으로는 안 빠짐(재결문 「관계법령」 소절을 더 빼려면 새 결정).
  - **115 강화학습 정답 노출 확인** ㉠: 프롬프트는 질문만(`## ` 헤딩 있는 프롬프트 0 · 38,256 중). 정답 참조조문 글 전체가 질문에 든 것은 0(거름 규칙 `rl_answer_in_prompt` 1,705 가 이미 뺌), 정답 조 하나라도 질문에 든 것 3,261(8.5%) · 조 번호만이라도 3,571(9.3%) — 「정답 글 전체」 규칙이라 부분 노출은 남음(데이터 엔지니어 회차 3 검증의 9% 와 같음 — T2 처럼 조 열쇠 단위로 거르면 줄어듦, 정책 통일은 안건).
  - **016·151·017 다시 들어온 후보**(`trainset.boundary.passage_dup_kept`, 후보 기준) ㉠: 016 스팬 51,861 · 예/아니오 3,606 · 보기 1,275 · 답 없음 1,634 · 쌍 재료 1,624 — 151 스팬 20,856 · 예/아니오 450 · 보기 3,574 — 017 스팬 2,016 · 예/아니오 530 · 답 없음 16 · 쌍 재료 16. 남은 B5: 016 6 · 151 30 · 017 0(지문 평가 겹침 `passage:eval_overlap` 016 4 · 151 8, 기록 표시 `record:eval_passage` 016 2 · 151 10, 정답 구간 지워짐 `span_cut` 151 12).
  - 시간·메모리 ㉠(열 개 동시 — 전·후 각 다섯 — 짓기 + 사후 검사): 후 판 115 284초·9.5 GB · 016 723초·17.6 GB · 151 618초·16.7 GB · 017 729초·17.8 GB · 법령 752초·8.5 GB(전 판 법령 658초 — 후보가 늘어 사후 검사 몫이 늚).
- **계약 시험** ㉠: `packages/pmodel-testing/tests`(fx5 제외) 914 통과·19 건너뜀·0 실패. trainset 자기 시험 65 통과. `toolspec --check` 0.
- **발견(보고)**: ① 115 재결문의 정답 참조조문 노출(`## 이유` 의 관계법령 줄)이 지시학습 지문 노출의 대부분(13,899 중 약 72%)으로 남음 — 헤딩 구간 빼기만으로는 노출이 줄 뿐 없어지지 않음. ② 115 강화학습의 정답 조 부분 노출 약 9%. ③ 017 을 ⑥ 에 포함한 판단(위 ★). ④ 판은 올리지 않음.

### 18.6 구현 회차 3 보완 둘째(2026-11-16) — 사람 결정 D2-0510 ① MRC 중복 지문 범위 · ② 115 재결문 정답 구간 · ③ T9 같은 법령 의심 · ④ 선호 쌍 그대로

- **① 017 포함 — 코드 변경 없음**: `qatasks.DUP_PASSAGE_TASKS` 는 이미 `mrc_*` 전체(016·151·017 이 같은 과제 이름)라 017 이 들어 있었음(§18.5 ③ 의 ★ — 017 +2,562). 계약 §5·§7 B5·§18.5 문안만 「결정됨」으로 고침.
- **② 고친 곳**(`qatasks.py`): `ANSWER_SECTIONS` 에 `재결요지` 추가 · `cut_answer_sections` 가 재결문 `## 이유` 안 「관계법령」 소절도 뺌 — 머리 줄 = 번호 표지(`4.`·전각 `４.`)·한글 표지(`가.`·`가.관계법령`)로 시작하는 **40자 이하** 줄에 「관계법령」이 든 것, 끝 = 같은 종류 표지로 시작하는 다음 줄 또는 다음 `## ` 헤딩(번호 표지 소절 안의 `가.` 목록·한글 표지 소절 안의 `1)` 줄은 소절의 일부). 사후 검사 `trainset.sections_cut`(`checks.py`)은 헤딩 줄 + 「뺀 글에 같은 판정을 다시 대어 더 뺄 것이 남았나」로 넓힘. ★ 결정문의 「`## 재결요지` 구간」= 재결문 헤딩 아래 전부(어떤 문서는 사건 머리 — 사건번호·청구인·피청구인, 어떤 문서는 결론 요약)를 글자대로 뺌. ★ 40자 상한·표지 종류는 실데이터 17,494 재결문(`## 재결요지` 가 있는 clean 문서 — 지시학습 레코드는 그 가운데 14,409 문서)의 「관계법령」 소절 머리 줄 12,749 + 2,646 + 2,180 + … 가 모두 잡히고(`가. 관계법령`·`4. 관계법령`·`가. 관계법령의 내용`·`… 등`) 긴 문장 줄(`(가) 먼저, 이 건 처분의 근거가 되는 관계법령을 …`)이 안 걸리게 정한 것 ㉠. 문서마다 뺀 글자 수 p50 275 · p90 1,032 · p99 3,114 · 최대 10,990(뺀 것 0 인 문서 없음) — 최대 사례 눈으로 확인(`4. 관계법령` 목록 + `가. 관계법령` 의 조문 풀이가 한 소절로 빠지고 `5. 인정사실`·`나. 판단` 부터 남음) ㉠.
- **② 보완(data-engineer 검증이 잡은 결함 — 첫 구현이 놓침)**: ⓐ 띄어 쓴 「관계 법령」 머리 줄을 못 잡아 소절이 213 문서에 남았고(그 가운데 94 는 정답 참조조문 글이 지문에 통째로 남음) ⓑ 한글 표지 소절(`가. 관계법령`) 뒤에 `나.` 가 없으면 이유 끝까지 삼켜 인정사실·판단·결론을 지운 문서가 있었고(3건) ⓒ 번호만 한 줄(`3`)에 `. 인정사실` 이 다음 줄로 쪼개진 문서(1건)는 인정사실이 소절로 빠졌음. 고침: 키를 `관계\s*법령` 으로 · 한글 표지 소절은 번호 표지 줄(`5. 결 론`)에서도 끝남 · 법 조문 인용(`제N조`·`「`)이 없는 `(1) …` 줄에서 끝남 · 번호만 있는 줄도 번호 표지. 사후 검사 `trainset.sections_cut` 은 뺀 글에 같은 판정을 다시 대므로 이 결함들을 그대로 잡음. 다시 잰 것 ㉠: 재결문 17,494 문서에서 「더 뺄 것이 남은」 문서 0 · 뺀 글자 p50 275 · p90 1,072 · p99 3,114 · 최대 10,990 · 이유가 절반 미만으로 줄어든 문서 42(눈으로 본 상위 사례 — 관계법령 내용 풀이가 큰 정상 문서) · 검증이 짚은 과잉 제거 문서(`3578`)는 `(1) 청구인 및 피청구인이 제출한 …` 부터 남음. **남은 한계**: `4. 이 사건 처분의 위법ㆍ부당 여부 가. 관계법령` 처럼 두 소제목이 한 줄에 붙은(40자 초과) 문서 약 7 건·`1) 관계법령`·`(가) 관계법령` 표지(약 17 문서)는 소절로 보지 않아 남음 · `가. 관계법령의 내용` 소절은 판례 법리 설명(최대 약 1만 자)까지 같이 빠짐(결정문 범위 안).
- **③ 고친 곳**(`boundary.py`·`checks.py`·`build.py`·`tool.toml`): `SUSPECT_BAND_OVERLAP = 6`(코드 상수 — config 가 아님) · `near_overlaps()`(주인을 되짚지 못한 색인 항목 → 같은 법령 문서의 보존 조(질문만 꼴 틀 글)와 밴드 열쇠가 가장 많이 겹친 수) · `Boundary.near_suspect` · `near_owner_class` 의 새 이름 `suspect_same_law`(완전 일치 주인이 다른 법령이어도 의심 항목이 하나라도 걸리면 같은 법령 쪽 — 「하나라도 같은 법령이면 뺌」 규칙과 같게) · `near_relaxed` 가 `same_law`·`suspect_same_law` 면 완화하지 않음 · measure `trainset.boundary.near_owner` 에 `suspect_same_law` 칸(뺀 근접만 나눠 셈이라 `near_kept` 에는 안 나옴). 사후 검사 `trainset.near_recheck` 는 같은 `near_relaxed` 판정이라 따로 고친 곳 없음. B4 규칙(밴드 3 개 이상·길이 비 0.5)과 B7 이어짐은 그대로.
- **임계 6 의 근거**(㉠ 실데이터 — 색인 `output/pbench/near-index-v01/7c231ef9215f` 2,414 문항·보존 조 법령 문서 5,628, 위 함수로 계산 + data-engineer 의 독립 검증): 주인 복원 968 · **미복원 1,446**. 미복원 가운데 같은 법령 보존 조와 밴드가 1 개라도 겹치는 항목 34 개. 항목마다 「가장 많이 겹친 보존 조의 겹침 수」 분포: 14→1 · 13→5 · 12→3 · 11→2 · 10→1 · 8→1 · 6→6 · 5 이하→15(항목 수). 후보 쪽(D2-0505 로 다시 들어온 T9 지시학습 50,181 레코드): 임계 ≥4 92 · ≥5 82 · ≥6 75 · ≥7·8 43 · ≥9·10 42 · ≥11 32 · ≥12 26 · ≥13 14(레코드). **처음에는 10(군집의 아래 끝)을 골랐으나, data-engineer 가 색인 `eval_ref` 가 문항 id 의 sha256 앞 12자라는 점을 찾아 걸린 항목의 참 주인(1,446 중 미복원 항목의 원 문항 — 도구가 쓰지 않는 독립 재료)을 복원해 후보를 가려 본 결과**: 임계 10 은 42 건 모두 참 같은 법령이나 40 건이 새고(놓침), **6 은 75 건 모두 참 같은 법령(오탐 0)이고 놓침 7**, 5 는 오탐 7, 4 는 오탐 10 — 6 이 오탐 0 인 가장 낮은 값이라 6 으로 정함. 6~8 겹침 후보를 눈으로 보아도 모두 같은 법령(고용보험·산업재해보상보험 보험료징수법 시행령 항목에 걸린 같은 법령 조 26 건, 식품의약품안전처 시험·검사 규칙 4 건, 공직자의 이해충돌 방지법 관련 규칙 1 건 등)이라 구현 회차 초안의 「6 이하는 긴 법령 이름만 공유해 근거가 약함」 판단은 틀렸음(그 판단은 항목 글이 색인에 없어 눈으로 못 보고 한 것). 선택지: 5 로 낮추면 오탐 7 이 생김(7 건 더 빠짐), 임계를 올리면 새는 같은 법령 후보가 늚(8 → 새는 39 · 10 → 40). 사람이 바꾸려면 `boundary.SUSPECT_BAND_OVERLAP` 한 줄. 이 분포는 이 색인·이 보존 목록에서만 맞음 — 색인이나 보존 조가 바뀌면 다시 잼(`near_overlaps(floor=1)`). 남는 7 건은 보존 조와 밴드 겹침이 5 이하라 이 규칙으로는 못 잡음(보고).
- **시험**(`tests/test_trainset_d2_0505.py` 17건 — 합성 fixture 만, 이전 12건 + 새 5건): 구간 단위 하나(`## 재결요지`·번호/한글/전각/붙인 표지·띄어 쓴 「관계 법령」·한글 소절이 번호 표지에서 끝남·쪼개진 번호 줄·소절 아닌 것 — 문장 줄·표지 없는 줄·`## 이유` 밖·`(가)` 표지·끝 소절) · 115 종단(`## 재결요지`·「관계법령」 글 없음·소절 뒤 `5. 인정사실` 은 남음 — `trainset_qafix.p115` 합성 문서에 두 구간을 더함) · 의심 단위 둘(`near_overlaps`·`suspect_same_law` 이름과 완화·완전 일치 주인이 다른 법령이어도 의심이면 같은 법령 쪽) · 종단(L1 제5조 변형 봉인 항목 → L1 제2조·제8조 T9 가 빠지고 `near_owner.suspect_same_law` ≥2, 다른 법령 후보는 그대로) · **음성 대조**: 임계를 99 로 막은 판은 같은 후보 둘을 산출에 넣고 `near_kept` 로 셈(이 시험이 잡음) · 115 의 구간 안 빼기 음성 대조(`trainset.sections_cut`)는 기존 시험이 새 구간까지 같이 잡음.
- **실데이터 건조 실행**(㉠ 읽기만 — 임시 루트·in-process·진짜 output/ 에 쓰지 않음, 기준 = D2-0505 반영 산출 `/tmp/ts-new` 와 같은 입력): 법령·115 두 원천 시작 전 검사 철회 확인만 걸림·사후 검사 전수 통과(manifest 씀). 016·151·017 은 코드를 안 건드려 다시 안 돌림.

| 항목 | 전(D2-0505) | 후(D2-0510) | 바뀐 것 |
|---|---|---|---|
| 법령 T9 지시학습 = 강화학습 | 139,388 | 139,313 | −75 = 같은 법령 의심으로 뺌(B4 10,132 → 10,207, `near_owner.suspect_same_law` 75 — 참 주인 기준 전부 같은 법령) |
| 법령 T9 완화 `near_kept` | 조문 아님 564 · 다른 법령 49,618 | 511 · 49,596 | −53 · −22 |
| 115 지시학습 레코드 | 57,954 | 57,954 | 수는 같고 지문이 짧아짐(지시학습 `content_id` 만 달라지고 강화학습·선호 쌍은 같음) |
| 115 지문 글자 수 | 중앙값 2,973 · 평균 3,919 | 2,867 · 3,796 | 뺀 글자 합 형사 5,346,896 → 5,353,560 · 그 밖 21,475,048 → 28,579,322(뺀 레코드 31,698 → 46,092) |
| 115 `## 재결요지` 헤딩이 남은 지문 | 14,409 | 0 | |
| **115 정답 노출**(정규화한 정답 참조조문 글 전체가 지문에 있음) | 24.3%(13,899 / 57,144) | **8.1%(4,627)** | −9,272 |
| 115 정답 조 번호가 지문에 하나라도 | 76.5%(43,709) | 69.0%(39,447) | |

  - 남은 노출 4,627 의 구간(㉠ 직접 셈): `## 판례내용` 3,465(판시사항과 함께 든 1,057 포함) · 재결문 `## 이유` 안(관계법령 소절 밖 — 판단 글 속 인용) 767 · `## 판시사항` 247 · `## 참조판례` 78 등 — 판결문 본문에 인용된 법령이라 이 결정(재결문)으로는 안 빠짐. 지문 글 가운데 정답 조 번호가 하나라도 남은 69% 는 본문 인용(법령 이름 + 조)이 대부분이라 「정답 글 전체」 기준과 다른 잣대 — 더 줄이려면 새 결정.
  - 시간·메모리: 법령 730초·8.5 GB · 115 약 270초·9.4 GB(직전과 같은 수준).
- **계약·자기 시험** ㉠: `packages/pmodel-testing/tests`(fx5 제외) 914 통과·19 건너뜀·0 실패 · trainset 자기 시험 70 통과(이전 65 + 5) · `toolspec --check` 0.
- **판**: 올리지 않음(§18.5 와 같은 이유 — 실산출이 아직 없고 `uv.lock` 수정 금지). 첫 실산출 직전에 판을 올릴지는 조율자.
- **발견(보고)**: ① 임계는 처음 10 으로 골랐다가 data-engineer 의 참 주인 대조로 6 으로 고침(위) — 5 이하는 오탐, 남는 같은 법령 후보 7 건은 겹침이 5 이하라 못 잡음. ② 115 판결문 `## 판례내용` 본문 인용이 남은 노출의 75%(3,465/4,627) — 판례 본문 안 인용까지 빼려면 새 결정. ③ ④ 선호 쌍은 사람 결정대로 그대로(코드 변경 없음 — 115 선호 쌍 content_id 같음).

### 18.7 구현 회차 4(2026-11-17) — 019 T4·T5·T8 · 해석례 극성 T12 · `sheet`(`interp_polarity` 틀) · 검수 관문

- **모듈**: `disposal.py`(019 주문 라벨 표 `disp-1` · 주문 구간 찾기 · T4 프롬프트 지움 확인) · `interp.py`(해석례 극성 판정 `pol-1`) · `review.py`(검수 관문 `inputs.review_passed` · 시트 꼴 검사 `sheet.fields` · 빈 양식) · `sheetcmd.py`(`sheet` 명령 — build 와 **같은 함수** `build.build` 를 관문만 열고 불러 후보를 지은 뒤 표집) · `qatasks.py`(019 `_p019`·`_disposal`, T12 `_interp_polarity`, 새 보류 이름) · `build.py`(관문 상태 인수 `review`, 019 참조조문을 QA 경로로, 집합 우연 정답률의 항목 갈래) · `checks.py`(관문·시트 배선, 공용 경계 재료 검사 `shared_boundary_prechecks`, `trainset.sheet_no_held_out`) · `tool.toml`(sheet 경계 입력 · rl 사후 검사에 `trainset.sections_cut` · measure 뜻).
- **v1 에서 가져온 것 / 버린 것(D2-0054)** ㉠ 2026-11-17 grep(읽기만): v1 저장소 `pipeline`·`tools` 에서 `disposalcontent`·`disposal`·`caseNm`·「회답」을 쓰는 곳 0(판결문 절 경계 정규식 `s01_acquire/run.py` `_lbox_anchors` 만 — 판례 반입용). 019 주문 라벨·죄명·해석례 극성에 대응하는 v1 모듈 없음 → 가져온 것·버린 것 없음(죄명·법령 예측 과제 꼴은 §12 선행 연구 LawBench·LBOX OPEN).
- **설계 범위 안의 결정**(계약 문안과 다른 곳은 ★ — 문안 갱신은 contract-designer):
  1. **T4 라벨 표 `disp-1`**(`disposal.LABEL_TABLE`): 28 라벨 — 상소 8(항소기각·상고기각·항고기각·원심파기·원판결취소·원판결변경·환송·이송) · 형사 13(징역·금고·벌금·구류·집행유예·선고유예·무죄·면소·공소기각·몰수·추징·형면제·치료감호) · 민사 6(이행명령·청구기각·각하·확인·신청기각·이혼) · 행정 1(처분등취소) + 라벨 없는 「부수」 문장 13 꼴(소송비용 부담·가집행·노역장 유치·가납·구금일수 산입·공시·보호관찰 등 명령·환부·집행/효력 정지·단수금액·열람 제공·친권자/양육·참가 허가). 문장 = 원천 칸 항목을 「다.」에서 더 가르고 앞 번호표를 뗀 것(한글 2자 미만 조각은 원천 항목 가름 찌꺼기라 버림). 한 문장에 라벨 여럿 가능(「징역 … 및 벌금 …에 처한다」). 정밀도 규칙: 기각 라벨은 「기각한다/하고/하며/하는 바/하는 것으로/하기로 한다/문장 끝」으로 끝나야(이유 문장·「공소외 1」이 걸리던 것을 막음), 무죄·면소는 「…로 판결한다/를 선고한다/이다/문장 끝」. 원천 코드 `disposalform` 은 어디서도 읽지 않음(TS-07).
     - **표본과 근거** ㉠: 019 반입 기록 9,000(`aihub-019-qa` `b4891246465c`)을 sha256(`probe:<기록 id>`) 순으로 줄 세워 형사·민사·행정 **각 100(300)** 으로 표를 짓고(첫 판 보류 형사 16%·민사 14%·행정 40% — 안 맞은 문장 98 을 눈으로 보고 고침), 전체 9,000 으로 보류율을 잼(data-engineer 검증 뒤 어미 보강 반영): 형사 11.4%(300/2,626) · 민사 13.3%(570/4,273) · 행정 45.5%(957/2,101) · 전체 20.3%. 행정 보류의 대부분은 `disposalcontent` 에 판단 이유 문장(「따라서 원고의 주장은 이유 없다」 등)이 섞인 원천 잡음이고 계약 「안 맞는 문장이 하나라도 있으면 보류」를 글자대로 따름. 라벨마다 맞은 문장을 6개씩 눈으로 확인(정밀도).
     - 주문 구간 끝 줄: 계약의 `취지`·`청구취지`·`이유` 에 `항소취지`·`상고취지`·`범죄사실` 을 더함(표본에서 주문 바로 뒤가 「범죄사실」인 문서 11 ㉠) · 줄 글자 사이 공백 허용(「주 문」·「이 유」가 그 줄의 약 1/3 ㉠). 첫 「주문」 줄부터 끝 줄 앞까지를 지우고 그 앞(문서 머리 — 사건명 줄 포함)도 지움 → 프롬프트 판결문은 끝 구조 줄부터. 못 찾음 1.1%(99/9,000).
     - T4 프롬프트 = 고정 지시 + **라벨 목록 28 개** + 판결문(닫힌 라벨을 모르면 맞힐 수 없음). `meta.qa.question` = 고정 물음(`disposal.QUESTION` — 차단목록·근접 대조 글; 지문 판결문은 B5 표시 겹이 맡음). 강화학습 「정답이 프롬프트에 있나」는 지문 과제 규칙(질문만 — §18.4 ★2)과 같게.
  2. ★ **T5 프롬프트 = 019 기초사실 칸 `facts.bsisFacts`**(문장들을 줄바꿈으로 이음) — eval 「실제 사건 적용」(eval.md §20.4·영향 목록 ⑥)의 추천을 반영. 근거: ① 규칙 판정자 원칙(원천 칸 먼저) ② 판결 원문의 「법령의 적용」 구간에 죄명·조문이 그대로라 원문 자르기는 섞일 위험 ③ 「범죄사실」 구조 줄은 형사 문서 일부에만 있음(019 정제 문서 전체에서 그 줄 1,358 ㉠ — 형사 2,626 기록보다 적음) ④ 평가 묶음과 같은 프롬프트 재료·같은 정답 함수(검증기 `set-f1-1`(charge) 가름) — 보존 기록 288 은 B1 이 뺌. 계약 문안 「사실 구간만(문서 머리·사건명 줄·주문 구간을 뺌)」은 칸 선택으로 지켜짐. 기초사실이 빈 기록은 `facts_unlocated`. `doc_ref` 미해결은 `doc_ref_unresolved`(레코드 계보 `record.lineage` 가 지문 문서를 요구). 정답 = `caseNm` 을 검증기 항목 가름 글자(쉼표·읽점·쌍반점)로 가른 목록. 강화학습: 정답 죄명 열쇠 하나라도 사실 글(공백 뺀)에 그대로면 `rl_answer_in_prompt`(계약 `answer_in_prompt` 의 강화학습 몫 — T1 과 같은 이름, eval 노출 표시와 같은 규칙), 지시학습은 measure `trainset.answer_in_prompt.charge_names` 로 셈만.
  3. ★ **T8 019**(`reference_articles`, 원천 칸 `relateLaword`): 계약 표의 SFT 꼴 「판시사항 → 참조조문」은 019 에 판시사항이 없음 → **기초사실 → 참조조문**(T5 와 같은 칸 — D2-0507 정정 「학습 T5·T8 과 같은 판정자」). 지시학습 답 = `relateLaword` 항목을 쉼표로 이음, 강화학습 정답 = 판례 T8 과 같은 `reference_keys`(열쇠·법령 이름 판정 — 실패는 강화학습만 `reference_unparsed`). `relateLaword` 가 빈 기록은 `answer_missing`. 019 실행에서 `reference_articles` 는 문서 과제(판례)가 아니라 QA 경로로 지음.
  4. **T12 단위·판정**: 단위 = 형사·행정 해석례 기록(`interp_qa`·`interp_sum` — 계약 「문답 기준」). 같은 해석례 문서를 가리키는 기록 가운데 id 가 가장 작은 것만 과제를 내고 나머지는 새 이름 **`doc_ref_repeat`**(같은 지문·같은 정답 되풀이 방지). 같은 문서의 다른 기록이 보존·차단 단위면 그 과제도 뺌(`also_records` — 보수 쪽). 프롬프트 = 질의요지 본문(「< 질의 배경 >」 앞) + 「된다」/「안 된다」 지시, 답 = 극성 + 줄바꿈 + `## 회답` 전체. 강화학습 없음(계약).
     - **시작어 목록 `pol-1`**(`interp.CUE_TABLE` 14 줄): 감싼 말(「…다고 할 것입니다」)을 벗긴 끝말에 차례로 맞춤 — 판정하지 않음 줄(이중 부정 · 「않아도 된다」 · 「필요/의무 없음」)이 먼저, 부정(수 없다 · 지 않다 · 아니다 · 기 어렵다 · 불가능하다), 긍정(수 있다 · 해당/포함/적용/인정/허용/위반/위배/준용된다 · 가능하다 · 대상이 된다 · 해도 된다 · 「…야 한다」는 질의가 「…야 하는지」일 때만). 질의 가드: 물음 하나(「?」 하나 또는 「…지 여부」) · 하위 물음 「나.」 없음 · 의문사 없음 · 선택(「아니면」)·필요조건(「…야만」·「비로소」)·이어 붙인 물음(「…지 및」) 없음. 회답 가드: 첫 문장이 「가. 질의 가에 대해」 머리 줄이거나 조건 답(「한하여」·「경우에만」·「외에는」)이면 판정하지 않음. 맞물림: 「…수 있는지」 ↔ 수 있다/없다·아니다, 「…야 하는지」 ↔ 야 한다·아니다, 그 밖은 질의 끝 어절 줄기(「포함되는지」 → 「포함」)가 회답 끝말 25자 안에.
     - **표본과 근거** ㉠: 형사·행정 해석례 기록이 가리키는 문서 5,501(형사 52·행정 5,449 — `## 회답` 없는 문서 2)을 sha256(`probe:<문서 id>`) 순으로 줄 세워 **앞 100 을 개발 표본**으로 표를 짓고, **다음 200(100~299)을 검증 표본**으로 눈으로 판정을 맞춰 봄 — 오판 꼴 넷을 찾아 가드로 막음(「적용이 배제되는지?」에 「적용됩니다」 — 물음과 답의 술어가 다름 / 「실시할 수 없는 것은 아닙니다」·「해당하지 않는다고 볼 수는 없습니다」 — 이중 부정 / 「거쳐야만 작성할 수 있는지?」 — 필요조건 / 「…경우에 한하여 해당됩니다」 — 조건 답). 끝으로 실데이터 시트 100 행을 눈으로 보고 「…야 비로소 …할 수 있는지」 오판 1 건을 찾아 「비로소」 가드를 더함 → 판정 2,517/5,501 문서(45.8%). data-engineer 검증이 의문사 가드가 조문 문구 「어느 하나에 해당」에 걸리는 오작동을 찾아 고침 → **판정 2,681/5,501(48.7%)**. 정밀도 우선(사람 검수 틀림 ≤ 5% — Q2-170 잠정)이라 판정하지 않음(`polarity_undetermined`)이 많음.
  5. **관문 자리** — 다른 판정(경계·과제 판정·B5)을 다 지난 후보에 마지막으로 `review_pending`(양식 없음)·`review_failed`(기준 미달)을 붙임: 장부가 「검수만 통과하면 나올 수」를 그대로 보여 줌. TS-10 「보류 과제가 산출 0·장부에 전량 보류 이름」을 「관문 앞까지 지난 후보 전량이 보류 이름」으로 읽음 — §5.8 「통과 전 T14 는 전부 review_pending」을 글자대로 「판정 전 후보 전부」로 읽으면 다름(test-engineer·contract-designer 확인 요청). 사후 검사는 관문을 통과하지 않은 과제의 레코드가 하나라도 있으면 `trainset.rederive` 이름으로 실패(다시 짓기와 별도의 직접 확인 — 음성 대조: build 의 관문을 끄면 이 검사가 잡음 ㉠).
  6. ★ **검수 관문 오류 구분**: §5.9 표 「하나라도 어긋나면 T12 만 보류(`review_failed`, 실행은 계속)」와 §8.3·TS-21 「sha·행 집합·검수자 수가 어긋나면 `review_mismatch`(exit 2), 기준 미달은 그 과제만 보류」가 부딪힘 → **§8.3·TS-21 을 따름**: 양식 sha256 ≠ config · 행 집합(검수자마다 시트의 모든 행 한 줄씩, 겹침 없음) · 검수자 수 < `reviewers` · 양식 꼴(머리 줄 `row_id·verdict·error_kind·reviewer`, verdict ∈ 된다·안 된다·불명, reviewer 비지 않음) · 경로·sha 한쪽만 적음 · 양식이 있는데 입력 시트 없음 · 시트 틀이 `interp_polarity` 가 아님 · **시트를 지은 판정 판(key 의 `rule`) ≠ 이 도구 `pol-1`** → `review_mismatch`. 꼴이 맞고 검수자 가운데 한 사람이라도 규칙 판정과 다른 비율 > `max_error_rate` → `review_failed`(실행 계속). 「불명」은 다른 판정으로 셈(규칙이 극성을 정했다고 한 행). 양식 경로가 상대 경로면 실행 위치(저장소 뿌리) 기준(eval formcheck 선례). measure `trainset.review.interp_polarity` = {status, sheet, rule, sample_n, reviewers_required, max_error_rate, reviewers, error_rate{검수자: 비율}, rows, passed?, why?}.
  7. ★ **sheet 도 경계 재료를 받음**(`marks`·`registry`·`registry_final`·`blocklist`·`near_index`·`blocklist_gen` — §3.3 표에 없음): §7 「시트(sheet)의 표집 전에도 B1~B5 를 같은 규칙으로 적용」·§3.3 「보존 단위의 글은 시트에 넣지 않음」을 지키려면 필요. sheet 파라미터에 `qa.llm_generated_policy` 가 없어 B6 기록 단위 출처 규칙은 기본값(검토·허용 값을 모르는 모델 생성 기록은 뺌 — 보수 쪽)으로 돎. 사후 검사 `trainset.sheet_no_held_out` = 시트 행의 기록·문서가 보존 단위(v0·v0.1)·차단목록 id 층에 없음을 독립으로 다시 봄.
  8. **`audit_sheet` 칸**: `sheet.json` = {stage `trainset.sheet`, seed, frame, model **null**(규칙 판정 — 이 도구의 `sheet.fields` 가 null 을 받음, §5.9 「회차 4 에서 확인」), counts{accepted = 행 수, rejected_c1·rejected_c2·corrupted = 0}} · rows = {row_id, question(질의요지 본문), answer_first(회답 첫 문장)} — 규칙 판정이 화면에 새지 않음 · key = {row_id, qa_id, source, doc_id, polarity, cue(시작어), rule} · row_id = `r<순번 5자리>-<기록 id sha256 앞 6>`(다른 시트의 양식이 조용히 맞아 들지 않게 — eval 선례) · 표집 = sha256(`sheet:<seed>:<기록 id>`) 순 앞 `sample_n`(§5.9). `sheet.fields` 는 이 도구가 구현(`review.sheet_fields` — 선언 밖 파일·키 닫힌 목록·counts 합·row_id 순서·빈 양식). 산출 이름 기본 `trainset-interp-polarity-sheet`, 부모 = `sheet_qa` 들.
  9. **새 보류 이름**: 계약 이름 `disposal_unlocated`·`disposal_unmapped`·`facts_unlocated`·`polarity_undetermined`·`review_pending`·`review_failed` + 같은 뜻의 공통 이름 `doc_ref_repeat`(위 4) · T5 강화학습 노출은 `rl_answer_in_prompt`(위 2). 사후 검사 `trainset.sections_cut` 에 T4(라벨 줄 뒤 판결문 글이 끝 구조 줄로 시작하고 문서 제목 줄이 없음 — TS-13 의 019 몫, 지시학습·강화학습 둘 다 — `tool.toml` rl 목록에 더함).
- **시험**(`tests/test_trainset_r4.py` 6건 — 합성 fixture 만, 가상 판결·가상 질의): 라벨 표 단위(문장 가름·부수·「공소외」·이유 문장·주문 구간) · 극성 판정 단위(긍정·부정·의문사·술어 다름·이중 부정·하위 물음) · 019 종단(T4 라벨·문서 머리/주문 지움·보류 이름 넷·T5 형사만·사실 노출 강화학습 제외·T8 정답 렌더) · `disposalform` 을 바꿔도 라벨 같음 · 관문 pending(산출 0·장부 보류 이름) · 시트 + 관문(통과 → T12 산출, 한 검수자 기준 미달 → `review_failed` 실행 계속, sha·행 집합·검수자 수 어긋남 → `review_mismatch`). 회차 3 시험 두 곳(019 라벨·sheet 미구현 가정)을 회차 5 미구현 값(`deadline_calc`·`rule_table`)으로 바꿈.
- **실데이터 건조 실행**(㉠ 읽기만 — 임시 루트 `/tmp/ts5r4/root3` 에 승인 산출물 링크, in-process 로 시작 전 검사·짓기·사후 검사, 진짜 `output/` 에 쓰지 않음; 동시 2개 이하): 세 build 와 sheet 모두 시작 전 검사는 철회 확인(임시 루트에 조상 없음)만 걸리고 사후 검사 전수 통과(manifest 씀).

| 원천·과제 | 후보 | 지시학습 | 강화학습 | 주된 빠짐(후보 기준) |
|---|---|---|---|---|
| 019 주문 라벨 T4 | 9,000 | 5,252 | 5,252(우연 0.225) | 보존 752 · 표에 안 맞음 1,607 · 표시(중복 문서) 1,051 · 원천 분류 제외 237 · 주문 못 찾음 99 · 지문 미해결 1 · 정제 제외 1 |
| 019 죄명 T5(형사) | 2,626 | 2,094 | 1,557(우연 0.138) | 보존 288 · 표시(중복 문서) 187 · 원천 분류 제외 33 · 기초사실 없음 19 · 사건명 없음 3 · 강화학습만 사실에 정답 죄명 537 |
| 019 참조조문 T8 | 9,000 | 5,939 | 4,304(우연 0.074) | 보존 752 · 표시 1,302 · 참조조문 없음 708 · 원천 분류 제외 237 · 기초사실 없음 60 · 강화학습만 조문 해석 실패 1,516·사실에 정답 119 |
| 형사 해석례 극성 T12 | 120 | 0 | — | 검수 대기 27 · 같은 문서 둘째 기록 55 · 극성 판정 안 함 25 · 지문 미해결 13 |
| 행정 해석례 극성 T12 | 8,114 | 0 | — | 검수 대기 2,529 · 같은 문서 둘째 기록 1,828 · 극성 판정 안 함 2,795 · 지문 미해결 837 · 표시 125 |

  - 경계별 빠짐 ㉠: 019 B1(보존) T4·T8 각 752 · T5 288(형사 보존 — eval §20.3 의 288 과 같음) → **019 보존 752 가 학습에서 전부 빠짐(경계 B1)**. B2~B4·B7 0. B5 는 지문 문서가 정제의 **중복 표시로 학습 뷰에서 빠진** 경우가 거의 전부(T4·T8·T5 의 「중복」 대표는 019 안이 아니라 판례 코퍼스 1,417·115 4 — data-engineer ㉢ 아래). T12 B1~B4 0 · B5 125(행정).
  - T5 지시학습 가운데 정답 죄명 하나라도 기초사실에 그대로 536/2,094(25.6% — eval 「실제 사건 적용」의 노출 26.7% 와 같은 수준). T4 라벨 분포(고치기 전 판 5,203 기준): 청구기각 1,940 · 항소기각 1,526 · 이행명령 1,386 · 징역 1,228 · 원판결취소 886 · 원심파기 501 · 집행유예 490 · 벌금 382 · 처분등취소 344 · 무죄 246 …(28 라벨 가운데 25 가 나옴 — 구류·이송·상고기각 0). 지문 글자 수 중앙값 5,295(최대 456,647 — 자르지 않음 §5.2) · 기초사실 822.
  - **시트**(`trainset-interp-polarity-sheet`, 건조 실행 content_id `a606c0112346` — 임시 루트 `/tmp/ts5r4/root3`): 모집단 2,556(행정 2,529 · 형사 27) → 100 행(된다 37 · 안 된다 63). 앞 판 시트(`fd099a755150`) 100 행을 data-engineer 가 규칙 판정을 보지 않고 독립 판정 → 회답 전문 기준 100/100 일치(사람 검수의 대신이 아님 — 사전 추정).
  - 시간·메모리 ㉠(짓기 + 사후 검사, 시작 전 검사 48~98초 따로): 019 144초·5.4 GB · 형사 68초 · 행정 77초 · 시트 78초·6.7 GB(원천 둘을 차례로).
- **data-engineer 검증(2026-11-17, 스크립트 `scripts/research/2026-11-17_trainset_r4_check/`)** ㉢(직접 확인은 그 스크립트): 장부 닫힘·019 보존 752 전부 제외(형사 288)·T5 프롬프트 = 기초사실 이음(2,094/2,094)·강화학습 정답 죄명 노출 0·T4 프롬프트에 문서 머리 0·`doc_ref_repeat` 독립 재계산 일치·시트 100 행 독립 판정 일치 — FAIL 0. 반영한 것: T4 어미 「…하는 바」·「…하는 것으로 변경」·「…처분은 취소한다」(→ 「기각하기로 한다」도) · 의문사 가드의 「어느 하나」 오작동. **반영하지 않고 보고한 것**: ⓐ 019 「중복」 표시 1,421 문서의 대표가 019 안이 아니라 판례 코퍼스(1,417)·115(4) — 대표에는 019 의 주문 라벨·죄명·참조조문이 없어, 지문을 쓰지 않는 T5(187)·T8(1,297)까지 빠지는 손실(풀지는 사람 결정 — §7 B5 문안) ⓑ T4 우연 정답률을 「가장 흔한 집합」(계약 §6.3)이 아니라 최선 상수 집합({청구기각, 항소기각, 이행명령, 징역})으로 재면 0.384 — 문턱 0.25 를 넘음(정의는 계약 안건) ⓒ T4 프롬프트 이유 끝에 「…항소를 기각한다」 같은 결론 구절이 남음(계약대로 주문 구간만 지움 — 노출 측정 없음) ⓓ T8 019 의 정답 조문이 기초사실에 그대로인 지시학습 889(15%)인데 measure `answer_in_prompt` 는 지문 없는 꼴만 셈 · 기초사실 200자 미만 716 ⓔ 죄명 가름: 「·」로 이은 죄명 45 기록이 한 항목, 괄호 안 쉼표로 쪼개진 기록 125(6%) — 검증기 가름 규칙(eval §20.4 의 알려진 정답 잡음과 같음, 바꾸면 검증기 새 판) ⓕ 강화학습 제외 장부 `rl_answer_in_prompt` 537 과 지시학습 셈 536 의 1 차이(「·」 죄명).
- **계약·자기 시험** ㉠: `packages/pmodel-testing/tests`(fx5 제외) 914 통과·19 건너뜀·0 실패 · `pmodel-verify` 41 통과 · trainset 자기 시험 76 통과(이전 70 + 6) · `toolspec --check` 0.
- **판**: 올리지 않음(§18.5·§18.6 과 같은 이유 — 실산출 0, `uv.lock` 수정 금지).
- **발견(보고)**: ① 행정 019 `disposalcontent` 의 45.5% 가 판단 이유 문장을 섞어 T4 보류(파일럿 보고 표시 문턱 0.30 을 행정만 넘음 — 전체 20.3%). ② T12 판정 48.7% — 정밀도 우선 설계라 극성 판정 안 함이 많음(표를 넓히면 오판이 늘 위험). ③ 019 지문 문서의 중복 표시가 T4·T5·T8 의 B5 거의 전부(같은 판결이 둘 이상 반입된 것으로 보임 — data-engineer 확인 요청). ④ T4 우연 정답률 0.225 — 문턱 0.25 에 가까움(실행마다 계산, 넘으면 그 실행의 T4 강화학습 전부 `chance_too_high`). ⑤ 계약 문안 충돌 셋(위 5·6·7)과 T5·T8 019 프롬프트(위 2·3).

### 18.8 구현 회차 5(2026-11-17) — 규칙 계산 T14 · `sheet`(`rule_table` 틀) · 에이전트 판정 파일 관문 · 회차 4 후속(D2-0520 ①②④)

- **모듈**: `rules_calc.py`(규칙표 `rule-calc-1` — 계약 상수, **초안: 두 에이전트 판정 전**) · `datecalc.py`(`datecalc-1`) · `holidays.py`(`holidays-1`) · `calctasks.py`(틀 `tmpl-calc-1`·후보·풀이·시트 행·measure) · `review.py`(에이전트 판정 JSONL·`calc_gate`·틀별 시트 꼴) · `sheetcmd.py`(`rule_table` 틀) · `build.py`(T14 배선·규칙 단위 관문·최선 상수 집합) · `checks.py`(T14 시작 전 검사·사후 검사 관문 확인·019 중복 지문 재확인) · `qatasks.py`(019 T5·T8 중복 표시 풂) · `doctasks.py`(후보 칸 `also_units`·`review_unit`·`calc`) · 시험 `tests/test_trainset_r5.py`(9건)·`tests/trainset_calcfix.py`(규칙표 인용 조의 법령 원문 — 공공 저작물).
- **v1 에서 가져온 것 / 버린 것(D2-0054)** — 읽은 것 `dsm/pipeline/stages/s03_augment/_s03lib/procedure.py`: 가져옴 = 구속기간 계산의 함정(영장실질심사·적부심사 서류 접수~반환 불산입 — 형사소송법 제201조의2 제7항·제214조의2 제13항)을 근거로 **구속기간 규칙을 이 판에 넣지 않음**(상황 문장에 그 날짜를 다 적지 않으면 정답이 틀림) · 형사소송법 제66조 단서(시효·구속기간 초일 산입·불연장)는 계산기의 `included`·`no_extend` 갈래로. 버림 = v1 의 「초일 1일 산정·공휴일 산입」 단일 규칙(일반 기간의 초일 불산입·말일 휴일 연장·역에 의한 월/연 계산·공휴일 표가 없었음) · 합성 사건 시간표(상황은 코드 틀만).

- **설계 범위 안의 결정**(계약 문안과 다른 곳은 ★ — 문안 갱신은 contract-designer):
  1. **규칙표 `rule-calc-1` 16행**(법령 정제 승인 판 `law-clean/5d7fc3014a2d` 에서 조 글을 읽고 sha256 기록 ㉠ — 인용 조 24개, 조 글 = `articles.parse` 본문의 NFC). 형사소송법 7(항소 7일 제358조 · 상고 7일 제374조 · 즉시항고 7일 제405조 · 약식명령 정식재판 7일 제453조① · 항소이유서 20일 제361조의3① · 상고이유서 20일 제379조① · 재정신청 10일 제260조③ — 기산 제343조②·각 조, 계산 제66조①③) · 즉결심판에 관한 절차법 정식재판 7일(제14조① — 제19조로 형사소송법 준용) · 행정소송법 제소기간 90일(제20조①)·1년(제20조② — 제8조②·민사소송법 제170조로 민법) · 행정심판법 청구기간 90일(제27조①)·180일(제27조③) · 질서위반행위규제법 과태료 이의제기 60일(제20조①) · 도로교통법 운전면허 처분 이의신청 60일(제94조①)·범칙금 1차 납부 10일(제164조①) · 경범죄 처벌법 범칙금 1차 납부 10일(제8조①) — 행정 갈래는 행정기본법 제6조①로 민법 제157조·제159조·제161조(1년은 제160조도). 행마다 인용 `cites` = (역할 기간·기산점·준용·초일·역 계산·말일, 법령, 조, 항). 넣지 않은 갈래와 까닭은 `rules_calc.py` 머리(구속기간 · 공소시효 — 표 범위 · 민사 2주 · 시 단위 · 검찰청법은 정제 문서에 없음 ㉠).
  2. **공휴일 표 `holidays-1` = 2021~2024 년**(계약 상수): 해마다 임시공휴일·선거일·대체공휴일 규칙이 바뀌어(2026 년 판 규정은 노동절·국경일 전부를 더함 ㉠ 법령 정제 문서 「관공서의 공휴일에 관한 규정」 제2조) 지난해 날짜를 지금 규정으로 다시 계산할 수 없으므로 날짜를 해마다 적은 표. 대체공휴일은 그해 시행 판 규칙으로 다시 계산해 표와 같음을 확인 ㉠(개발 스크립트 — 2021-08 부터 국경일, 2023-05 부터 부처님 오신 날·기독탄신일). 음력 공휴일의 양력 날짜는 이 회차가 원문(월력요항)을 직접 보지 못함 — 설→부처님 오신 날→추석 간격(95~96·125 일, 윤달 해 125)만 확인 ㉠. **원문 대조는 researcher 요청(비차단)이고, 시트의 공휴일 행을 두 에이전트가 판정**(한 행이라도 「맞음」이 아니면 T14 전부 보류).
  3. **기산일 창 2021-04-01~2023-10-31 의 평일만**(토·일·공휴일 제외): 행정기본법 시행(2021-03-23) 뒤라 행정 기간 계산 근거가 그 날에 있었고, 1 년 + 휴일 연장도 표 끝 안에 듦. 판결 선고·처분 통지가 휴일인 상황을 만들지 않음(현실성). 그 결과 **7 일 규칙은 연장이 드묾**(평일 + 7 일 = 같은 요일 — 공휴일에만 걸림, 실측 2~13% ㉠).
  4. **틀 `tmpl-calc-1` = 다섯**(모든 규칙 공통 — 계약 「규칙마다 틀 ≥ 4」): 역할 일반명·사건 종류·사건(끝맺는 꼴·꾸미는 꼴)·물음 자리. 후보 = 규칙 × 틀 × 기산일 — 기산일은 sha256(`calc:<seed>:<rule_id>:<틀>:<날짜>`) 순(★ 계약의 `<k>` 대신 날짜를 열쇠로 — 같은 틀·같은 날짜가 두 번 나오지 않음). 틀마다 ⌈`per_rule_max` / 5⌉ 이하, 틀을 돌아가며 채움. 표본 실행(`limit`)도 규칙표 전부(규칙이 단위).
  5. **꼴**: 지시학습 = 틀 상황 + 물음 + 「참고 조문」(규칙 행 인용 항 — 편·장·절 제목 줄은 뗌, `context.mode = unit`) → 풀이(준용 사슬 → 기산점 → 초일 → 만료일 → 말일 처리 → 근거) + 「답: YYYY-MM-DD」. 강화학습 = 같은 상황 + 「답: YYYY-MM-DD」 지시(조문 없음 — TS-13), `exact-1(norm date)`, 우연 정답률 0(열린 답). `unit_key` = 기간 조(문서 안 「제N조」 — T9·T10 과 같은 꼴이라 B1·B1′ 이 그대로), `group_id` = `calc:<규칙>`, 레코드 id = `deadline_calc:<문서>:<조>:<규칙>:<틀>:<기산일>`. ★ **계산 근거 조(다른 법령 문서 포함)도 보존·차단 대조**(`also_units` — 계약 「보존 조에 기대는 규칙 행은 과제를 내지 않음」을 기간 조 밖까지 — 보수 쪽).
  6. ★ **검수 관문 = 에이전트 판정 파일**(D2-0520 ①②): `rule_calc.filled_path` 가 가리키는 **JSONL** — 줄마다 닫힌 키 `{row_id, verdict(맞음·틀림·모름), basis(근거 — 비지 않음), judge(판정자 이름), model(판정 모델 id), judged_at(ISO 8601·시간대), prompt_sha256(판정 지시문 sha256)}`, 판정자마다 시트 모든 행을 한 줄씩(두 판정자면 행 수 × 2 줄을 한 파일에). **채택 = 공휴일 행 전부 「맞음」 + 그 규칙의 규칙 행·풀이 예시 행이 판정자 모두에게 「맞음」인 규칙만**(계약 「틀림 0」을 규칙 단위로 — 한 행이라도 틀림·모름이면 그 규칙 과제만 `review_failed`, 채택 0 이면 status failed). `review_mismatch`(exit 2) = 경로·sha 한쪽만 · sha 다름 · `reviewers` 비었음 · 시트 없음·틀 다름 · 시트를 지은 판(rule·datecalc·holidays·templates) ≠ 지금 · **시트 열쇠 `expected` 를 지금 표로 다시 계산해 다름**(판을 올리지 않고 표를 고친 것) · 줄 꼴 · 판정자의 행 집합 ≠ 시트 · 판정자 < `reviewers`. measure `trainset.review.deadline_calc` = {status, sheet, rule·datecalc·holidays, reviewers_required, reviewers, rows, form, judges{판정자: {lines, verdicts, model[], prompt_sha256[], judged_at{min, max}}}, rules_adopted[], rules_rejected{규칙: 행[]}, holidays_ok}. 사후 검사는 채택되지 않은 규칙의 레코드가 하나라도 있으면 `trainset.rederive` 로 실패(음성 대조: 규칙 단위 상태를 무시하게 바꾸면 잡힘 ㉠).
  7. ★ **해석례 극성 관문도 같은 JSONL 을 받음**: 파일 첫 글자가 `{` 면 에이전트 판정(verdict ∈ 된다·안 된다·불명, judge = 검수자 이름 칸), 아니면 회차 4 의 사람 TSV 그대로. 기준(검수자마다 규칙 판정과 다른 비율 ≤ `max_error_rate`)은 같음. measure 에 `form`·`judges` 더함. 규칙표 틀은 JSONL 만.
  8. **`sheet --frame rule_table`**: 입력 = `statute`(law-clean) + 경계 재료(회차 4 와 같은 이유). 행 = 공휴일 해마다(4) · 규칙 행(claim = 기간·기산점·준용·초일·역 계산·말일 처리·상황 문장 사건과 물음, evidence = 인용 조마다 {법령, 조, 법령 정제 산출물 content_id, 문서 id, 조 글 sha256, 인용 항, 항 발췌, 조 글 전문} — 판정자가 `output/prep/law-clean/<content_id 앞 12>/documents` 의 그 문서·조로 원문을 다시 확인) · 규칙마다 풀이 예시 3(연장 규칙은 연장이 일어난 예를 먼저 — sha256(`sheet-calc:<seed>:<규칙>:<날짜>`) 순, evidence = 넘긴 휴일). 보존·차단 조에 기대는 규칙은 시트에 넣지 않고 장부 `rules_skipped` 로. rows 키 `{row_id, kind, rule_id, claim, evidence}` · key 키 `{row_id, kind, rule_id, start, expected, rule, datecalc, holidays, templates}` · 빈 판정 파일 `form/judgments.jsonl`(행마다 빈 판정 줄). **판정 시트 뽑는 법**: 레시피 회차 6 배선 뒤 `pmodel run` 의 sheet 단계(파라미터 `frame = rule_table` · `statute` = 법령 정제 승인 판 · 경계 재료 다섯) → 산출 `trainset-rule-table-sheet/<id>/rows/*.jsonl.zst` 를 두 에이전트에게 따로 주고(행은 입력·seed 가 같으면 결정적이라 건조 실행 시트 `2555b75582e3` 와 row_id 가 같음 — 배선 전 판정을 미리 받아도 됨), 각자 `form/judgments.jsonl` 꼴로 채운 줄을 한 파일로 모아 `recipes/police/reviews/trainset/rule_table-<시트 id 앞 12>.jsonl` 에 두고 config `trainset.rule_calc.{reviewers, filled_path, filled_sha256}` 를 적음(회차 6).
  9. **019 중복 표시 풂(D2-0520 ④)**: 죄명(T5)·참조조문(T8)은 프롬프트가 기초사실 칸이라 지문 문서의 중복 표시를 풂 — **대표 문서가 019 밖일 때만**(`dup_only_passage(rep_outside=)` — 대표가 019 안이면 같은 판결의 라벨이 이미 나옴), 평가 겹침·보존·차단·근접은 그대로. 주문 라벨(T4)은 판결문을 프롬프트에 쓰므로 그대로 B5. 사후 검사 `trainset.marks_recheck` 가 같은 판정을 문서 표시로 다시 함. measure `trainset.boundary.passage_dup_kept` 에 019 실행의 T5·T8 키.
  10. **주문 라벨 우연 정답률 = 최선 상수 집합(D2-0520 ④ — §6.3 문안 갱신함)**: `build.best_set_chance` = 가장 흔한 집합·탐욕 더하기·한 항목 더하기/빼기/바꾸기 국소 탐색 가운데 큰 값(참 최대의 아래 한계). 항목 갈래 `label` 만(죄명·조문은 첫 정의).
- **실데이터 건조 실행**(㉠ 임시 루트 `/tmp/ts5r5/root` — 승인 산출물 링크, in-process, 진짜 `output/` 에 쓰지 않음, 동시 2개 이하): 시작 전 검사는 모두 철회 확인(임시 루트에 조상 없음)만 걸림, 사후 검사 전수 통과(manifest 씀).

| 실행 | 결과 |
|---|---|
| 규칙표 시트 `trainset-rule-table-sheet/2555b75582e3` | 64 행(공휴일 4 · 규칙 15 · 풀이 예시 45). **도로교통법 제94조가 보존 조**(B1)라 운전면허 이의신청 규칙이 빠짐(장부 `rules_skipped`). 89초·4.7 GB(시작 전 검사 66초 따로) |
| 법령 T14 검수 전(`per_rule_max = 100`) | 후보 1,600 → 산출 0 · `review_pending` 1,500 · `held_out` 100(위 규칙) — 채널 둘 합 장부 in 3,200. 규칙마다 틀 5 × 20, 같은 질문 줄기 최대 반복 20, 연장 비율 2%(즉시항고)~50%(재정신청 10일). 118초·4.8 GB |
| 법령 T14 가짜 판정(전부 「맞음」 — 통과 경로 확인용, 실제 판정 아님) | 지시학습 1,500 · 강화학습 1,500(조문 없음 1,500/1,500) · 사후 검사(`reward.gold_passes`·`trainset.calc_prompt_unique`·`trainset.rederive`) 통과. 지시학습 글자 수 중앙값 822 |
| 019(T4·T5·T8) | T5 지시학습 2,094 → **2,281**(+187 — 중복 지문 다시 넣음), 강화학습 1,710 · T8 5,939 → **7,236**(+1,297), 강화학습 5,087 · T4 지시학습 5,252 그대로 · **T4 강화학습 0**(우연 정답률 **0.385442** ≥ 0.25 → `chance_too_high` 5,252). 145초·5.3 GB |

  - T5·T8 을 최선 상수 집합으로 재면(보고용 — 규칙은 첫 정의 그대로) ㉠: 죄명 0.1323(가장 흔한 집합과 같음) · 참조조문 0.114(가장 흔한 집합 0.070) — 둘 다 문턱 아래라 정의를 넓혀도 산출이 바뀌지 않음.
- **data-engineer 검증(2026-11-17, 스크립트 `scripts/research/2026-11-17_trainset_r5_check/`)** ㉢(직접 확인은 그 스크립트): A~D FAIL 0 — T14 지시학습·강화학습 1,500 의 답을 계산기와 따로 전수 재계산해 불일치 0 · 기산일 평일·창 안 · 참고 조문 전수가 원문 항과 같음 · 강화학습 조문 0 · 같은 프롬프트 0 쌍 · 시트 근거 58 조 sha 일치·풀이 예시 45 전수 재계산 일치 · 019 대표 밖 중복 1,421 문서(판례 1,417·115 4)에서 T5 187·T8 1,297 독립 재계산 일치, 다시 든 레코드에 평가 겹침·보존 0 · T4 최선 상수 집합 0.385442 독립 재계산 일치(가장 흔한 집합만이면 0.2254) · 장부 닫힘. 공휴일 표 74 날은 검증자 기억과 모두 일치(원문 대조 아님). **보고만 한 것**: ⓐ 재정신청 규칙 100 레코드의 참고 조문이 2026 판 용어(「지방공소청장」) — 상황 날짜 2021~2023 과 시점이 다름(기간 값·계산은 같음, 처리 방법은 사람·계약 안건 — 추천: 판정 시트에서 판정자가 보게 하고, 필요하면 제출처 문구를 뺀 발췌로) ⓑ 항소 7일 규칙만 연장 13/100(다른 7일 규칙 2~6 — 결정적 해시 선별의 쏠림) ⓒ 계약 §5.8 의 `<k>` 대 구현의 날짜 열쇠(위 4 ★).
- **강화학습 소량 파일럿 크기 제안**: `per_rule_max = 100`(계약 §10 추천 그대로) → 채택 규칙 15 면 강화학습 1,500 · 지시학습 1,500. 비교 ㉡ `docs/research/2026-11-15_v1-data-plan-comparison.md` — v1 날짜 계산 RL 20,772(§1.2)·Unilaw-R1 RL 8,000 문항(§7 표) 보다 작게(파일럿). 틀당 20 이라 같은 질문 줄기 반복 20(v1 「같은 질문 31,364 회」 교훈과 거리). 늘릴지는 rl 계약·파일럿 결과로.
- **계약·자기 시험** ㉠: 아래 「시험」 줄.
- **판**: 올리지 않음(§18.5~§18.7 과 같은 이유 — 실산출 0, `uv.lock` 수정 금지).
- **발견(보고)**: ① 법령 정제 문서가 2026 개정 글(형사소송법 제260조 「지방공소청장」 등)이라 상황 날짜(2021~2023)와 참고 조문 글의 시점이 다름 — 기간 값은 그 사이 같지만 판정자가 「모름」으로 볼 수 있음. ② 공휴일 표 음력 날짜·임시공휴일은 원문 대조 전(researcher). ③ 7 일 규칙의 말일 연장이 드묾(평일 기산 — 위 3). ④ 회차 계획 §15 의 「contract-designer 가 규칙표 값을 채움」은 이 회차가 초안을 지음(조율자 지시 — D2-0520 ② 로 검수가 두 에이전트 판정으로 바뀜). ⑤ §5.8·§5.9 문안(사람 검수 → 에이전트 판정 파일, 판정 파일 꼴, 규칙 단위 채택, 공휴일 표 범위, 기산일 평일)·§7 B5(019 T5·T8 중복 표시 풂)·§3.3(rule_table 틀 입력 statute + 경계 재료) 갱신은 contract-designer.

### 18.9 구현 회차 7(2026-11-18) — 계약 판 2 `cpt`(CPT 규칙 문답 — 법령·행정규칙 꼴, §19) · 판 1 명령의 계약 판 고정

- **모듈**: `cptforms.py`(꼴 규칙 `cpt-rule-1`·질문 틀 `cpt-tmpl-1`·꼴 표 `CPT_FORMS_V1`·원천 → 꼴 칸 `SOURCE_FORMS`) · `cpt.py`(꼴 후보 → 규칙·단위당 상한 → 경계 B1~B7 → 조각 잇기 → 레코드·장부·measure — 순수 함수, 사후 검사 `trainset.cpt_rederive` 가 그대로 다시 부름) · `cptcmd.py`(명령·시작 전 검사·사후 검사) · `frozen.py`(판 1 명령의 계약 판 고정) · types.toml `cpt_qa_jsonl`(§19.3 문안 그대로) · tool.toml 계약 판 2(`commands` 에 `cpt`, 입력 `chunks`, 산출 `cptqa`, 경계 재료 역할을 `cpt` 와 같이 씀, `[compat] compatible_from = 1, commands = ["build", "verifiers", "sheet"]`).
- **판 1 명령의 계약 판 고정**(§19.10 GE188): 실행 틀 `_frame.py` 는 derive·pbench·chunk 와 바이트 같은 사본이라 고칠 수 없어, 판 1 명령 셋(`run_build`·`run_verifiers`·`run_sheet`)을 `frozen.frozen` 으로 감싸 실행하는 동안만 틀의 계약 판 이름을 `FROZEN_CONTRACT_VERSION = 1` 로 둔다(mix 의 `FROZEN_CONTRACT_VERSION` 과 같은 장치 — mix 는 자기 틀이라 인수로 넘김). 증거 ㉠: 판 1 합성 fixture 의 산출 8(build 법령·판례 각 셋 · verifiers · rule_table 시트)의 content_id·resolved_config 바이트·manifest 계약 판이 판 2 전 커밋(b122d9f) 코드와 같음(기준값을 TS-27 자기 시험에 박음). 음성 대조: 감싸기를 벗긴 함수(`run_verifiers.__wrapped__`)는 판 2 를 적어 content_id 가 달라짐. `pmodel status` 전후(아래).
- **v1 에서 가져온 것 / 버린 것(D2-0054)** — 읽은 것 `dsm/pipeline/stages/s03_augment/_s03lib/derive.py`(`value_swap_material`·`_fake_values`·`_NUM_UNIT`): 가져옴 = 가짜 값은 단위를 지키고 정답과 다름 · 우리말 자릿수가 붙은 금액(만원·억원 — v1 `_NUM_UNIT`) · 연도는 곱하지 않음(→ 「네 자리 + 년」은 수치가 아님, 계약 §19.4 공통). 버림 = 청크 하나에서 모델에게 빈칸 문장을 쓰게 하는 경로(모델 호출 0 — D2-0213) · 가짜 값 셋을 보기로 주는 4지(이 판의 수치 꼴은 빈칸·참거짓 하나 — 보기 꼴은 판정 과제 꼴 (가)).
- **설계 범위 안의 결정**(계약 문안과 다른 곳은 ★ — 문안 갱신은 contract-designer):
  1. ★ **붙일 조각 = 근거 마지막 글자(at − 1)를 담은 조각 — `start < at ≤ end`**. 타입 주석 「그 조각의 [start, end) 가 attach.at 을 담음」을 글자대로 읽으면 ⓐ 문서 끝에서 끝나는 근거(at = 문서 길이)는 어떤 조각에도 담기지 않아 늘 `no_chunk` ⓑ 조각 끝에서 끝나는 근거는 근거 글자가 하나도 없는 다음 조각에 붙는다. 사후 검사 `cptqa.attach_lineage` 도 같은 판정. 문안을 「[start, end) 가 at − 1(근거 마지막 글자)을 담음」으로 고치기를 요청. 〔2026-11-21 contract-designer — 타입 사전 주석(types.toml·아래 §19.3 사본 줄)을 이 판정대로 고침〕
  2. ★ **오류 이름 `param_value_missing` 을 더함**(17 번째): §19.10 은 「더함 없음 — 기존 이름으로」라 했으나 이 도구 `[errors]` 에 없었다(pbench·mix 에만 있음). 꼴 목록이 없거나 비면 이 이름(시작 전, exit 2).
  3. ★ **장부 이름 여덟을 더함**(§19.5 목록 밖): `too_short`(단서 < 10 자 — 「10~300 자」의 아래쪽) · `list_size`(호 2~8 밖) · `list_nested`(호 아래 목이 있음 — 답이 호 글만으로 닫히지 않음) · `refers_elsewhere`(정의 구절이 「다음 각」·「별표」·「아래의」를 가리켜 혼자 서지 않음) · `other_law_target`(준용 대상 앞이 「」」·「…법·령·규칙…」 — 다른 법령 조, 이 판 밖) · `duplicate_qa`(같은 문서·꼴·질문·정답 — 근거 자리만 다름, 자리 열쇠 해시 순 앞 하나만) · `list_inline`(호가 줄 머리가 아니라 머리 문장 뒤에 붙어 렌더됨 — 행정규칙) · `delegated_term`(정의 용어가 위임 문구 「대통령령·…령·규칙·조례·고시 …(으로) 정하는」 — 자리표시 풀이라 정·역방향 모두 정답이 서지 않음). 각 호 목록에 「삭제」 호가 있으면 `deleted`(판 1 의 같은 뜻 이름), 정의 용어·구절의 괄호·낫표 짝이 안 맞거나 용어가 「…라 한다」면 `no_term`(§19.5 의 「용어를 못 뽑음」).
  4. **같은 질문에 다른 정답은 `ambiguous`**(문서 안 같은 꼴·같은 질문으로 묶어 정답이 갈리면 모두 뺌 — 한 조에 단서 둘·준용 둘 등). 갈리게 하려고 질문의 자리에 **항 번호**(줄 머리 표지 ①…⑳ → 「제N조제M항」)를 넣음. 정의는 계약 글자대로 「같은 문서에 같은 용어 정의 둘 이상이면 정·역방향 모두 버림 · 역방향은 그 정의 구절이 문서 안에 하나일 때만」.
  5. ★ **참거짓의 정답 낱말(참·거짓)은 「정답이 질문에 있나」(`answer_in_prompt`) 대조 밖** — 글자대로면 진술에 「참여」·「참고」가 든 모든 문항이 빠진다(정답이 판정 낱말이라 노출의 뜻이 없음).
  6. **거짓 진술 = 한 곳만 바꿈**: 바꿀 방법(경계어·수치)은 해시 짝홀로 먼저 고르고 막히면 다른 쪽. 경계어 짝 = 이내→이상 · 이하→초과 · 초과→이하 · 미만→이상 · 이상→미만(계약 짝 셋을 양쪽으로), 「까지」는 짝이 없어 수치만. ★ 경계어 바로 뒤가 「에」·「로」면 경계어를 바꾸지 않음(「90일 이상에」 같은 어색한 말이 거짓의 단서가 됨 — 실데이터 표본에서 봄). ★ 수치 바꿈의 「같은 조 수치를 먼저」는 「바꾼 값이 같은 조 본문에 있으면 버림」과 늘 부딪혀(같은 조의 수치는 그 본문에 있음) **같은 문서 다른 조의 같은 단위·자릿수 수치(해시 순) → ×2 → ÷2(반올림)** 차례로 함. 충돌(`tf_collision`) = 바꾼 값(경계어를 바꿨으면 「수치 + 바꾼 경계어」)이 같은 조 본문 글자에 있음(띄어쓰기 무시 — 「10% 미만」·「10%미만」)(TS-24 문안 — §19.5 의 「근거 글」보다 넓음). 참·거짓 판 = `sha256("tf:<seed>:<근거 구간>:<수치 자리>")` 의 끝 자리 짝홀(★ 자리 열쇠에 문서 id 가 없음 — 계약 글자대로).
  7. ★ **수치 꼴**: 단위 앞 우리말 자릿수(억·천만·백만·십만·만·천 — 「3천만원」) 받음 · 「M월 D일」의 「D일」(날짜)·「N분의 M」의 「N분」(분수) 뺌. 경계어가 바로 붙은 수치만(계약 법령 행).
  8. ★ **정의**: `"X"란 …(을|를) 말한다` 에 더해 옛 행정규칙 표기 `"X"이라 함은 … 말한다` 도 받음(같은 구조의 다른 표기 — 행정규칙 표본에서 봄). 근거 = 여는 따옴표 ~ 「말한다」.
  9. **문장 나눔**: 줄바꿈 · 「.」 + 공백/줄끝. 앞이 숫자인 「.」(목록 번호·날짜)과 **괄호·낫표 안의 「.」 은 끝이 아님** — 실데이터 표본에서 「(…을 말한다. 이하 같다)」 가운데서 잘려 근거가 「이하 같다)에게 …」로 시작하던 것을 눈으로 보고 고침. 줄 머리 표지(`- `·①·`1.`·`가.`·`(1)`, 들여쓰기 포함)는 근거에서 뗌. 표 칸 줄(`|`)은 `table_line`. ★ **문장에 붙은 호 표지**(한글·닫는 괄호·마침표 바로 뒤의 「N. 」 — 행정규칙 렌더 「…한다.1. 제목2. 관련 과제명…」)에서도 문장을 끊고 표지를 뗌 — data-engineer 검증 FAIL 1: 그 전 판은 항 전체와 붙은 호가 한 문장이 되어 행정규칙 단서 답 7,243(16.8%)·정의 232·수치 근거 1만여 건에 호 글이 섞였음.
  10. **각 호 목록**: 「다음 각 호」 머리 문장 바로 뒤 줄들 가운데 `1.` 꼴 호만(들여쓴 `  - 1.` 포함), 호 아래 `가.` 목이 나오면 `list_nested`. 정답 = 「N. 호 글」을 줄바꿈으로 이음(원문 번호 그대로). 근거 = 머리 문장 시작 ~ 마지막 호 끝, 그 구간이 한 조각 안이어야 함(`list_open`). 질문에 머리 문장을 그대로 줌.
  11. **준용**: `(제N조[의M][제K항][제L호])(의 규정)?(을|를) 준용한다` · 앞이 「및·와·과·또는·부터·내지·ㆍ·,」면 대상이 여럿이라 `ambiguous` · 앞이 「」」·「…법·률·령·영·규칙…」(「같은 영 제N조」)이거나 대상 조가 같은 문서에 없으면 `other_law_target` · 정답 = 인용 글 그대로(항 포함). 2-hop 제목 = 대상 조(항·호 뗀 조 열쇠)가 같은 문서에 하나 있고 제목이 있을 때 「제목(제N조)」, 자기 조 준용은 2-hop 이 아님. 경계는 준용하는 조·대상 조 둘 다(B1 ②·B1′).
  12. **단위당 상한**(2)은 경계 재료와 무관하게 고르려고 단위 열쇠 경계(B1·B1′·B2·B3 id·B7 id) 뒤·글 경계(B3 파생·B4·B7 파생) 앞에서 레코드 id 해시 순 앞 2 개. 정의 조(제2조) 같은 조는 정의가 수십이어도 정·역방향 각 2 개만 — 실측 손실은 아래 표.
  13. **B5**: 학습 뷰가 지운 구간의 이음매(뷰 좌표)에 근거가 걸치면 뺌(`marked_why.span_cut`). 이음매는 지운 구간(속성 DROP_ATTRS·쪽 역할·평가 지문 표시 — prepview 와 같은 모음)을 다시 모아 `cut_spans(원문, 구간) == 뷰 글` 바이트 대조가 맞으면 그 구간에서, 안 맞으면 원문·뷰 글 차이(difflib — 대체 경로, measure `view_cut_fallback_docs`)로 셈. 첫 판은 difflib 만이었으나 법령 정제 문서 표 빼기 문서(뷰가 자른 문서 4,530 — 입력 전체)에서 너무 느려 바꿈. 실측 대체 경로 0.
  14. **행정규칙**: 이름 칸 `행정규칙명`, 조문 번호(T9 코드 `doctasks.law_cands`)는 그 이름을 법령 이름 자리에 넣어 부름. 근접 완화(D2-0505 ④)의 주인 되짚기 재료는 법령 본문 문서뿐이라 행정규칙 원천은 완화하지 않음(보수 쪽 — `owners_ready` 거짓).
  15. **질문 틀 `cpt-tmpl-1`**(레코드의 질문 문자열은 생산자 몫 — 차단목록 파생 층 열쇠의 재료, 평문 렌더는 mix): 제목 「「이름」 제N조의 제목은 무엇입니까?」 · 정의 「「이름」에서 「X」의 뜻은 무엇입니까?」 · 역방향 「…「구절」을(를) 무엇이라고 합니까?」 · 빈칸 「「이름」 자리의 다음 문장에서 빈칸에 들어갈 값은 무엇입니까?⏎문장(값 자리 「( )」)」 · 참거짓 「「이름」 자리에 따르면 다음 진술이 맞습니까?⏎진술」 → 참·거짓 · 단서 「「이름」 자리의 단서가 정한 예외는 무엇입니까?」(정답 = 「다만,」 뒤 ~ 문장 끝 마침표 앞) · 목록 · 준용 「「이름」 자리가(이) 준용하는 조는 / 조의 제목은 무엇입니까?」(주격 조사는 끝 글자 받침 — 숫자는 읽는 소리) · 조문 번호 = T9 틀 그대로(보기·정답 자리 = T9 의 섞기, `key` = 보기 글자 A~D).
  16. **사실 열쇠**(`meta.fact_key`): 참거짓 = 근거 글, 그 밖 = 정답(norm-1) — §19.3. `meta.qa.title` = 단위(조)의 제목(제목 열쇠 (제목, 조 열쇠) 짝 — 꼴과 무관, B3).
- **시험**(자기 최소 묶음 `tests/test_trainset_cpt.py` · fixture `tests/trainset_cptfix.py` — 가상 법령 「가상보관법」): TS-22(꼴 표지 — 음성 대조: 표지 하나를 바꾸면 `trainset.cpt_flags` 가 잡음, mix 사본 표 `RULE_FORMS` 대조는 mix 구현 뒤) · TS-23(정의·단서·목록·준용·2-hop 정답 — 음성 대조: 정의 정규식이 「말한다」까지 먹으면 정답이 달라짐) · TS-24(참 = 근거 글, 거짓 = 다른 자리가 target 안 하나 · 참:거짓 200 자리 0.4~0.6 · 충돌) · TS-25(붙일 조각이 근거 끝자리를 담음 — 음성 대조: 근거 시작 자리로 고르면 경계에 걸친 근거에서 사후 검사가 잡음 · 다른 정제 판의 조각 → `input_invalid`) · TS-26(보존 조·보존 조의 오답 보기 조·보존 조를 준용하는 조의 준용 꼴 없음 · 제목 열쇠가 제목·빈칸·참거짓까지 — 음성 대조 둘) · TS-27(판 1 산출 content_id 기준값 · 음성 대조) · 결정성 · 꼴 파라미터 셋 · B5 이음매 · 같은 조 열쇠 둘(행정규칙 실데이터에서 id 충돌로 실행이 멈춘 꼴). TS-28~30 은 회차 8. 정식 판은 test-engineer.
- **data-engineer 검증(2026-11-18, 스크립트 `/tmp/cpt7de/` — 임시)** ㉢(직접 확인은 그 스크립트): 구조·붙일 자리·경계(양성 대조 포함)·참거짓·장부·표지 PASS. FAIL 1(행정규칙 호가 문장에 붙어 문장 나눔이 망가짐) · WARN 2(법령 정의의 약 52% 가 위임 문구 용어) · WARN 3(정의 구절이 괄호 안 「말한다」에서 끊김·용어가 「이라 한다)」) · WARN 4(「내지」 범위·「같은 영」 대상)를 위 3·9·11 로 고친 뒤 건조 실행을 다시 돌림(아래 표가 고친 뒤 수). 보고만 한 것: 각 호 60 자 문턱이 엄격(항목 100 자면 법령 약 19,700 건 더 삶 — 계약 상수라 그대로) · 「별표」만 가리키는 정의 6%도 버림(안전한 쪽) · 행정규칙에 이름이 같은 규칙 11 개(문서 26)가 있어 문서 사이 같은 질문 다른 답 약 49 · 법령 단서 답 6.6% 가 여러 법에 되풀이(양벌규정 — 490 법) · 근접 B4 판정 자체는 재현 안 함.
- **실데이터 건조 실행**(㉠ 임시 루트 `/tmp/cpt7/real`·`/tmp/cpt7/reala` — 승인 산출물 링크, in-process, 진짜 `output/` 에 쓰지 않음, 동시 2 개 이하, 꼴 10 전부): 시작 전 검사는 철회 확인(임시 루트에 조상 없음)만 걸림, 사후 검사 전수 통과(manifest 씀). 고치기 전 판으로 법령 전체를 두 번 돌려 content_id 같음(결정성). 고친 뒤 산출: 법령 `4377bb1773d8` · 행정규칙 `401b7fdb1043`.

| 꼴(kept) | 법령 표본 200(`--limit`) | 법령 전체 `law-clean/5d7fc3014a2d` | 행정규칙 전체 `admrul-clean/ea10b932f22e` |
|---|---|---|---|
| 조 제목 `article_title` | 4,635 | 145,932 | 222,350 |
| 정의 `definition` | 126 | 3,406 | 10,481 |
| 정의 역방향 `definition_reverse` | 106 | 3,132 | 9,383 |
| 수치 빈칸 `value_cloze` | 1,213 | 40,290 | 47,962 |
| 수치 참거짓 `value_truefalse` | 1,223 | 40,869 | 49,178 |
| 단서 `proviso` | 1,013 | 32,803 | 44,381 |
| 각 호 목록 `list_items` | 1,293 | 42,429 | **0** |
| 준용 조 `cross_ref` | 58 | 1,915 | 1,158 |
| 준용 대상 제목(2-hop) `cross_ref_title` | 58 | 1,935 | 1,163 |
| 조문 번호 4지(판정 과제 꼴) `article_number` | 4,498 | 139,313 | 188,770 |
| **합(판정 과제 꼴 몫 · 2-hop 몫)** | 14,223 | **452,024**(30.8% · 0.43%) | **574,826**(32.8% · 0.20%) |
| 후보(장부 in) · 문서(조 구조) · 시간 · 메모리 | 200 문서(외삽 전체 약 506 초) | 752,057 · 5,628 · 시작 전 78 초 + 868 초 · 8.9 GB | 1,042,663 · 22,643 · 102 초 + 985 초 · 9.7 GB |

  - **크게 빠진 이름**(법령 전체): 정의 `delegated_term` 18,453(정의 후보의 56% — 시행령·시행규칙이 「대통령령으로 정하는 …」을 정의) · 각 호 `too_long` 28,005(호 하나 > 60 자 — 계약 상수) · 단위당 상한 — 수치 빈칸 12,157·참거짓 12,675·정의 6,073 · 보존 조의 오답 보기 조 B1′ 56,293(꼴 합 — 조문 번호 기준 16,181 조 ≈ 보존 조 5,585 × 오답 보기 3) · 근접 B4 14,647(조문 번호 10,207 — 같은 법령 보존 항목, 다른 법령 항목에 걸린 49,596 은 완화로 남김 D2-0505 ④). 행정규칙: 학습 뷰에서 빠진 문서 B5 106,908(꼴 합) · 근접 B4 39,633(조문 번호 39,555 — 행정규칙은 주인 되짚기 재료가 없어 완화 안 함, 위 14) · 정의 단위당 상한 29,543 · 각 호 `list_inline` 86,396.
  - **행정규칙 각 호 0**: 행정규칙 렌더가 호를 줄 머리가 아니라 머리 문장 뒤에 붙여 씀(「…포함되어야 한다.1. 제목2. 관련 과제명…」 — data-engineer 실측: 「다음 각 호」 머리 줄의 98.8%) — `list_inline` 으로 셈. 붙은 호를 나눠 목록으로 읽는 규칙은 번호와 본문 숫자가 섞여 오답 위험이 커 이 판에서 하지 않음(보고). 문장 나눔은 붙은 호 앞에서 끊어 다른 꼴의 오염은 막음(남은 붙음: 단서 38·수치 73 — 괄호 안).
  - **상한 안에서 붙는 양**(§19.8 의 식 그대로, 반복 ≤ 3·수요는 §19.8 표 ㉡, 생성 문답 0): 법령 = 수요 140.5 만 가운데 **약 83.4 만(59%)**(§19.8 어림 76%) · 행정규칙 본문만 = 수요 1,066.4 만 가운데 **약 81.9 만(8%)**(§19.8 어림 40% 는 행정규칙 첨부(hwp — 같은 갈래, 회차 8)의 수치·단서·목록을 넣은 값). 두 갈래 모두 비판정 규칙 꼴이 넷 이상(법령 9 · 행정규칙 8)이라 `share_unmet` 없이 붙음.
- **`pmodel status` 전후**(㉠ 같은 출력 루트의 읽기 전용 사본 — `_registry`·`_index`·`_runs` 복사, 102 단계): 단계·run 상태 차이 0. 판 1 의 끝난 셋(검증기 묶음·rule_table 시트·interp_polarity 시트)은 「끝남(호환 — 계약 판 1 산출물, 지금 판 2 와 같은 출력 규칙)」. 음성 대조: `[compat]` 을 뺀 사본은 셋 모두 「낡음: 코드 판 변경」.
- **계약 시험** ㉠: `packages/pmodel-testing`(fx5 제외) 914 통과·19 건너뜀·0 실패 · fx5(단계 격리) 4 통과 · trainset 시험 102 통과 · `toolspec --check` 통과(검증 뒤 고침 포함 다시 돌림).
- **판**: 계약 판 1 → 2(`[compat]` — 판 1 명령 셋). 도구 판(0.1.0)은 올리지 않음(올리면 판 1 산출 content_id 가 바뀜 — resolved_config 에 도구 판이 듦, `uv.lock` 수정 금지).
- **남은 일(회차 8)**: 판례 꼴(참조조문·그 참거짓 — `statute` 대조·사건명·판결요지 단서·정의·극성) · 구조 필드가 적은 원천 꼴(정의·수치·단서·목록·약어 — 용어 뽑기·규범 문장 규칙) · 행정규칙 첨부(hwp) · TS-28~30 · 원천별 표본 → §19.7·§19.8 표를 실제 수로(contract-designer). mix 사본 꼴 표 `RULE_FORMS` 대조(TS-22 의 둘째 반)는 mix §23 구현 뒤.

### 18.10 구현 회차 8(2026-11-18) — `cpt` 판례 꼴 · 구조 필드가 적은 원천 꼴(§19.4 둘째·셋째 표)

- **모듈**: `cptdocs.py`(새 — 판례 꼴·구조 적은 원천 꼴의 규칙과 질문 틀) · `cpt.py`(문서 갈래 분기 `rule_kind` — 법령·행정규칙 본문 / 판례 / 구조 적은 원천(행정규칙 첨부 포함) / AI Hub 판결류, 단위당 상한의 단위 칸 `cap_unit`) · `cptforms.py`(원천 표 `SOURCE_FORMS` 13 원천 · 장부 이름 여섯 더함 · 속도 고침 둘 — 결과 같음) · `cptcmd.py`(`statute` → 법령 색인 `qatasks.StatuteIndex` — build 의 민사 인용 조 실재 대조와 같은 색인). 계약 판·tool.toml·types.toml·config 는 그대로(판 2 안의 구현 — 새 오류 이름 없음).
- **원천 표**(`SOURCE_FORMS`): `law` = 법령 꼴 10 · `admrul` = 법령 꼴 10 + `gloss`(본문과 첨부(hwp)가 원천 이름 `admrul` 하나 — 문서 종류 칸으로 가름: 본문 `admrul_main` → 조 구조 규칙, 첨부(종류 칸 없음) → 구조 적은 원천 규칙, 부칙·별표 → 꼴 없음) · `precedent` = 판례 꼴 6 · 경찰 매뉴얼·교재·수사 교재·학술지·죄명 예규·논문 = 구조 적은 원천 꼴 7 · AI Hub 형사·행정·019·115 = 수치 꼴을 뺀 5(밖이면 `param_invalid`). 회차 7 의 `param_value_not_implemented`(판례) 길은 비었음.
- **v1 에서 가져온 것 / 버린 것(D2-0054)** — 읽은 것 `dsm/pipeline/stages/s03_augment/_s03lib/derive.py`(`truefalse_material`·`_neighbour_offenses`·`TermMatcher`·`_VALUE_KINDS` 주석): 가져옴 = 참·거짓 판은 해시 끝자리 짝홀(무작위 금지 — 같은 재료 같은 산출) · 짧은 표제어(3 자 미만)를 조용히 놓치지 않게(약어 용어 2 자부터 받음). 버림 = 오답 조를 「같은 법령에서 조 번호가 가까운 조」로 고르기(v1 의 「같은 장」 대리) — 이 판의 계약은 「같은 법령 이름의 다른 조, statute 에 실제로 있음」만 요구하고 가까운 조는 오히려 같은 사건에 함께 인용되는 일이 많아 참일 위험이 있음(해시 순으로 고르고 참조조문에 이미 있는 조는 뺌). v1 이 값 치환에서 「조문·호·항 번호는 안 쓴다(모델이 법 지식으로 고름)」고 한 것은 보기 꼴의 이야기 — 참조조문 참거짓은 계약이 조 번호 바꿈을 꼴로 정함(§19.4).
- **설계 범위 안의 결정**(계약 문안과 다른 곳은 ★ — 문안 갱신은 contract-designer):
  1. **판례 질문의 쟁점**: 참조조문·사건명 = 판시사항 첫 항목(앞 표지 「[1]」·「가.」 와 극성 표지 「(적극)」 뗌 — 계약 글자대로), 판결요지 단서·정의 = 판결요지 항목 k 와 짝인 판시사항 항목 k(항목 수가 같을 때) · 판시사항이 한 항목이면 그 항목 · 그 밖은 판시사항 전체. 판시사항이 없거나 쟁점이 10 자 미만이면 `no_title`(판례 문서의 37% — 옛 판례에 판시사항 칸이 없음).
  2. ★ **참조조문 정답 = 문서의 `## 참조조문` 구간 글**(계약 「`src.참조조문` 그대로」): 근거는 학습 쪽 보기 글 구간이어야 하는데 정제가 원천 칸의 전각 괄호 「［］」 등을 바꿔 287 문서(0.4%)에서 칸과 구간 글이 띄어쓰기 무시로도 다름(㉠). 칸과 구간이 같은 문서가 99.6% 라 뜻은 같음. 조 수(1~3)는 구간 글의 「제N조」 셈 — 밖이면 ★ `ref_count`.
  3. ★ **참조조문 참거짓은 거짓을 지을 수 없으면 참 진술도 내지 않음**(참:거짓 1:1 — 계약은 「그 진술은 버림」만 적음): 「구 …법」(TS-28 「참거짓 없음」 글자대로) · 법령 이름을 검증기 `article-1` 이 못 읽음(build T8 의 `reference_unparsed` 와 같은 판정 — 「및」 잘림 등) · statute 없음 · statute 에 그 이름 법령 문서가 0 또는 둘 이상 · 대상 조 없음(`tf_no_target`) · 바꿀 조가 모두 참조조문에 이미 있음(`tf_collision`). 바꿀 언급 = 해시 순 첫 「바꿀 수 있는」 조(진술 판과 무관하게 같은 자리 — 참·거짓 레코드가 같은 target), 바꿀 조 = statute 의 그 법령 문서의 삭제 아닌 조 가운데 원래 조·참조조문에 이미 있는 조를 뺀 해시 순 첫. 실측 참 17,544 · 거짓 16,926(50.9:49.1).
  4. **사건명** 근거 = 문서 첫 줄 `# 사건명 [사건번호]` 의 사건명 자리(`src.사건명` 과 글자가 같을 때만 — 다르면 `section_missing`, 47 문서는 칸이 null).
  5. **판시사항 극성**은 build T7 과 같은 항목·질문·정답·보기(「적극」·「소극」, `key` = 보기 글자) — 판시사항 구간 자름을 문서 좌표로 다시 하되 `doctasks.segments` 와 같은 결과인지 시험이 대조(판 1 fixture 판례 13 + 회차 8 fixture 5).
  6. **구조 적은 원천의 이름**: 문서 첫 `# ` 머리줄, 그 줄을 이름으로 못 쓰면 근거 앞 가장 가까운 머리줄(`#`~`######`), 없으면 `no_title`. ★ 머리줄이 50 자를 넘으면 이름이 아님(매뉴얼 정제 글에서 본문이 머리줄로 렌더된 수백 자 줄·깨진 영문 머리글을 봄) — 첫 `# ` 줄이 그렇면 뒤의 `# ` 줄로 바꾸지 않고 가까운 앞 머리줄로.
  7. **정의 용어 뽑기**: 따옴표(「」“”‘’"') 안 글을 먼저, 없으면 문장 머리부터 조사 앞까지(≤ 15 자·띄어쓰기 ≤ 2). ★ 받침 없는 한글 뒤 「이란」의 「이」는 용어 글자(「아이란」 → 「아이」), 괄호·따옴표 뒤의 「이」는 조사 · 첫 낱말이 앞말(「이·그·본·여기서·이에·즉·또한 …」 35 개)이거나 중간 낱말이 조사로 끝나거나 따옴표·문장부호가 섞이면 `no_term` · 문장이 정의 동사(말한다·의미한다·뜻한다·일컫는다)로 끝나야 함(「…말한다고 볼 수 있다」 뺌) · ★ 구절 안에 둘째 정의(「…을 말하고, ‘비용’이란 …」)가 이어지면 `no_term`(판례 표본에서 봄). 법령 꼴의 위임 문구·별표 가리킴·300 자 규칙은 같이 씀.
  8. **규범 문장**(수치 꼴): 계약 글자대로 「하여야|할 수 있|하여서는|아니 된다|한다\.」 중 하나 — 없으면 ★ `not_normative`. 단위당 상한의 단위 = 근거 문장(계약 「한 문장」), 참거짓 충돌 대조 글 = 근거 문장.
  9. ★ **구조 적은 원천의 「다만,」**: 법령 틀은 「「이름」 자리의 단서」로 물어 자리가 질문을 가르지만 이 원천에는 조가 없어 한 문서의 단서가 모두 같은 질문이 됨 → 질문에 단서가 붙은 바탕 규정(「다만」 앞 같은 문장 글, 없으면 같은 줄의 바로 앞 문장)을 주고 근거 = 바탕 문장 시작 ~ 단서 문장 끝. 바탕이 없으면 ★ `no_context`. 판결류가 인용 조문을 한 줄로 이어 써(「…결정한다.② 결정은 …」) 단서 답에 다음 항이 섞이던 것을 보고 이 원천들의 문장은 「.①」 자리에서 한 번 더 나눔(법령 꼴의 문장 나눔은 그대로).
  10. **목록**(구조 적은 원천): 머리 문장(「다음과 같다·다음 각 호·다음 각 목·다음 사항」 또는 「:」 끝)이 줄 끝이고, 바로 뒤 줄들이 같은 표지 갈래(「- 」·숫자·원문자·한글 가~하 열넷·괄호 숫자)·같은 들여쓰기 2~8 개(빈 줄 하나는 건너뜀, 둘이면 끝), 정답 = 줄 글 그대로(표지 포함, 줄바꿈 이음). ★ 번호는 1·가·①·(1) 부터 하나씩 — 끊기면 앞까지(판결류에서 「3.판단」 같은 다음 절이 이어 붙던 것을 봄), 첫 항목 번호가 1 이 아니거나 머리말 뒤 같은 문장에 첫 항목이 붙어 있으면(「…한다.1.「형법」…」 — 판결류) `list_inline`, 「삭제·생략」 항목이 있으면 `deleted`, 더 들여쓴 줄·다른 표지 갈래는 `list_nested`.
  11. ★ **약어**: 계약 글자(「대문자로 시작」)보다 좁힘 — 약어에 소문자가 없고 대문자 둘 이상(「포토샵(PhotoShop)」·「경찰(Police)」 뺌) · 용어가 명사구의 머리여야 함(앞이 문장 머리·괄호·따옴표이거나 조사·문장부호로 끝난 낱말 뒤 — 「평가 척도(VTS)」·「국제전기전자 학회(IEEE)」 처럼 긴 이름의 끝 낱말만 잡힌 것은 `no_term`) · 혼자서는 풀이가 아닌 일반 낱말 43 개(「시스템·코드·척도·학회 …」)는 `no_term`. 매뉴얼 표본 30 에서 맞은 짝이 약 절반이던 것을 고친 뒤 표본 40 에서 약 35(약 86%) — 남은 오답은 「지원(SUPPORT)」·「결정서(KICS)」 처럼 괄호가 앞 낱말의 풀이가 아닌 꼴로 규칙으로 가리기 어려움(보고).
  12. **같은 질문 다른 답** · **같은 질문 같은 답**: 법령 꼴과 같은 함수(`ambiguous`·`duplicate_qa`) — 문서 단위.
  13. ★ **쪽 줄바꿈에서 잘린 문장**(`line_wrapped`): AI Hub 019 판결문은 PDF 한 줄이 한 문단으로 렌더되어(「…임대차기간이 만」 ⏎ 「료한 후 …」) 줄 단위 문장 나눔이 낱말 가운데서 끊김 — 첫 판 건조 실행에서 019 단서 1,331 건 대부분이 「…수급 상황,」 같은 잘린 답이었음(눈 확인). 「잘린 줄」 = 끝 표지(「.」「?」「!」「:」「다」「요」 + 닫는 따옴표·괄호)로 끝나지 않고 한글·숫자·쉼표로 끝나는 20 자 이상의 줄(머리줄·표 칸 줄 말고 — 목록 줄 「1. … 임원」 도 잘릴 수 있음)이며, 다음 빈 줄 아닌 줄이 표지(머리줄·표 칸·글머리·번호) 없이 한글이나 이어지는 문장부호(「,」「.」「)」 등 — 019 의 「…판시 성」 ⏎ 「, 2 ,」)로 시작함. 다음 줄이 「다.」 처럼 목 표지와 같은 꼴로 시작하면 가르지 못함(남는 오류 — 보고). 단서의 바탕이 표지 조각뿐(「2)」·「(나)」)이거나 괄호 안 「(다만, …」 이면 `no_context`. 구조 적은 원천의 수치·단서·목록 머리·정의 문장은 잘린 줄의 끝에서 끝나거나 잘린 줄 바로 뒤 줄 머리에서 시작하면 뺌(단서의 바탕 문장도 같은 검사). 약어는 괄호 짝 안이라 검사하지 않음. 첫 판은 「앞 줄이 끝 표지로 끝나야 함」이었으나 매뉴얼에서 「<개정 2000.2.16.>」·「[본조신설 …]」·「제2조 (정의)」·「가) 퇴직연금」 뒤 문장까지 빼 수치 빈칸 7,920 이 빠짐 → 줄 짝 규칙으로 1,476(표본 15 가운데 잘린 줄이 맞는 것 약 11).
  14. **data-engineer 검증(2026-11-18, 스크립트 `/tmp/cpt8de/` — 임시) 뒤 고친 것**(마지막 건조 실행에 반영): ① 참조조문 참거짓의 바꿀 조에서 statute 의 「삭제」 조를 뺌 — 제목 없는 `## 제N조 ⏎ 삭제` 는 `articles.judge` 가 `no_title` 로 먼저 분류해 색인의 「삭제 조 제외」를 빠져나가 거짓의 4.2%(706)가 삭제 조였음, 이제 본문이 「삭제」로 시작하는 조는 뺌 ② 정의 용어에서 판결요지 항목 표지(「[1] 사전선거운동」)를 떼고, 따옴표 안 용어가 지시어(「그 …」 등 앞말 목록)로 시작하면 `no_term` ③ 단서 답의 괄호·낫표·따옴표 짝이 안 맞으면 `no_context`(인용된 조문 속 「다만」 — 닫는 따옴표·「…고 규정하고 있으므로,」 가 붙음: 판례 단서 약 30%·논문 단서 22%) ④ 머리줄 둘이 붙어 렌더된 이름의 「#」 뒤를 뗌(「도로주행시험 매뉴얼# 일 러 두 기」) ⑤ 약어 용어가 잘린 줄 바로 뒤 줄 머리에서 시작하면 `line_wrapped`(앞 낱말이 앞 줄에 있음 — 019 「등록국(ATSDR)」). 검증 PASS(구조·좌표·attach·flags·장부·판례 참조조문·사건명·극성 T7 전수 일치·참:거짓·목록 번호·결정성)·남은 WARN 은 아래 「보고만 한 것」.
- **보고만 한 것**(규칙으로 더 줄이지 않음 — 사람·계약 몫): 질문 머리 이름이 AI Hub 형사·행정은 100% 「판례 316312」·「법령 009374」 같은 id 꼴, 019 는 사건번호 — 계약 글자(첫 `# ` 머리줄)대로이나 이름에 뜻이 없음 · 행정규칙 첨부는 머리줄 있는 문서가 64/127,999 라 거의 모두 `no_title`, 남은 레코드의 77% 가 한 문서의 소제목을 이름으로 씀 · 「…고 한다.」「…차지한다.」 가 계약의 규범어 「한다.」 를 지나 통계·서술 문장이 수치 꼴에 남음(논문 6.3%·학술지 2.0%) · 논문 근거의 각주 번호(「…다.87)」 — 단서 22.8%·수치 20%) · 판례 참거짓의 참 진술 14.0% 는 판시사항 글에 진술 속 조 번호가 이미 나옴(거짓 0.1%) — 소비자가 알아야 할 단서 · 같은 근거 글이 여러 문서에 되풀이(판례 50.5% 참조조문 반복·매뉴얼 36.1% 규정집 재수록) · 꼴 몫 쏠림(AI Hub 형사·행정 단서 54~56%, 판례 사건명 39% — mix 한 꼴 ≤ 0.25 가 깎음) · 산출 0 인 원천(죄명 예규)은 `records/` 폴더 없는 산출 — 소비자가 받는지 mix 쪽 확인.
- **장부 이름 더함**(§19.5 목록 밖 — ★): `section_missing`·`no_marker`·`multi_marker`(판 1 의 같은 뜻 이름) · `ref_count` · `not_normative` · `no_context` · `line_wrapped`. 「삭제·생략」 목록은 판 1 의 `deleted`, 붙은 첫 항목은 회차 7 의 `list_inline`.
- **속도**(결과 같음 — 시험·판 1 fixture 대조): 문장 나눔에서 붙은 호 표지 정규식을 숫자 글자에서만 부름 · 수치 찾기 전에 경계어가 문장에 있는지 먼저 봄. 논문 300 문서 12.9 초 → 6.5 초.
- **시험**(자기 최소 묶음 `tests/test_trainset_cpt8.py` · fixture `tests/trainset_cpt8fix.py` — 지어낸 판례 5·매뉴얼 1·판결류 1): TS-28(조 넷 → 참조조문 꼴 없음 · 「구 …법」·statute 에 없는 법령 → 참거짓 없음(참 진술도) · 거짓의 바뀐 조가 statute 에 있고 삭제 조 아님 · 음성 대조: statute 대조를 끈 판이면 없는 법령에도 참거짓이 생김) · TS-29(통계 문장·표 칸 → 수치 꼴 없음 · 판결류는 규칙 함수에 수치 꼴을 줘도 없음·파라미터는 `param_invalid` · 앞말 붙은 정의 `no_term` · 음성 대조: 규범 문장 규칙을 끈 판이면 통계 문장에서 수치 꼴이 생김) · TS-30(같은 입력 두 번 content_id·레코드 같음, `num_workers` 무관 — 판례·매뉴얼) · 극성 = T7 대조 · 용어 뽑기·약어 머리·목록 차례·잘린 줄·단서 바탕 단위 시험. trainset 시험 120 통과 · `toolspec --check` 통과 · 계약 시험(fx5 제외) 914 통과·19 건너뜀·0 실패 · fx5 4 통과(마지막 규칙 고침 전 코드 — 고침은 cptdocs 규칙뿐).
- **실데이터 건조 실행**(㉠ 임시 루트 `/tmp/cpt8/r4` — 승인 산출물 링크, in-process, 진짜 `output/` 에 쓰지 않음, 동시 2 개, 조각 산출이 없는 여섯 원천은 임시 루트에서 chunk split 을 먼저): 원천 12 모두 시작 전 검사(철회 확인 말고) 통과·사후 검사 전수 통과(manifest 씀). 마지막 산출 `precedent-trainset-cptqa/0f298c26c969` · `admrul-trainset-cptqa/a12db279ef46`(첨부) · `police-manual-…/cf1557548cfb` · `police-textbook-…/b34f449829c4` · `police-investigation-textbook-…/5f0e5117c32a` · `police-journal-…/4e9d4a959569` · `police-offense-directive-…/aa5ae27d3058`(레코드 0) · `kci-…/09fb170c13ec` · `aihub-criminal-…/7fcb4d8bf48f` · `aihub-admin-…/39edcf650f35` · `aihub-019-…/d14d6a596ded` · `aihub-115-…/09f0a52d3abe`. 결정성: 같은 코드로 판례 전체를 따로 두 번 돌려 content_id 같음(`bb58f7540985` — 삭제 조 고침 전). 삭제 조 고침 음성 대조: 고침 전 산출의 거짓 16,926 가운데 삭제 조 716 → 고친 뒤 0. 꼴별 수는 §19.7, 상한 안 양은 §19.8 둘째 표.
- **`pmodel status` 전후**(㉠ 같은 출력 루트 읽기 전용 사본 05:53 시점, 102 단계, HEAD 코드 대 이 회차 코드): 끝난 run 의 상태 차이 0 — 판 1 의 끝난 셋은 「끝남(호환 — 계약 판 1 산출물 …)」 그대로. 차이 하나: 그 시각 **실행 중이던** `trainset_build_aihub_admin`(시도 2, 끝 코드 없음)이 「실패」 → 「실행 가능」 — 코드 지문이 바뀌어 도는 시도와 run 열쇠가 갈림. 지금 도는 trainset 전체 변환이 끝나기 전에 이 회차를 병합하면 아직 시작하지 않은 원천 run 의 열쇠가 바뀜(산출 바이트는 같음 — 판 1 명령은 계약 판 1 고정) → 병합은 전체 변환이 끝난 뒤가 안전.
- **남은 일(회차 9 — 배선)**: config `trainset.cpt.forms.<원천>` 실키(원천 표 §18.10 그대로 — 죄명 예규는 잇지 않음) · 레시피 `trainset_cpt_<원천>`(학술지·죄명 예규·AI Hub 넷은 chunk split 단계 먼저) · mix blend `rule_qa`. 산출 0 원천의 `records/` 없는 산출을 mix 가 받는지 확인.

### 18.11 구현 회차 9(2026-11-19) — 실행 단계 연결(설정·조각·`trainset_cpt_<원천>`) · AI Hub 판결류 이름(사람 결정 D2-0536 ②) · 회차 8 고침 재검증

- **배선**(정본 = 파일 — 여기 값을 다시 적지 않음): config `trainset.cpt.forms.<원천>`(`recipes/police/config/trainset.yaml` — 원천 열둘, 회차 7·8 의 원천 표 `cptforms.SOURCE_FORMS` 그대로; 꼴 몫 상한은 mix 의 `cpt.qa_type_caps` 한 곳이라 여기 두지 않음) · 레시피 새 단계 `chunk_cpt`(run 다섯 — 경찰 학술지·AI Hub 형사·행정·019·115, chunk 단계와 같은 꼴·설정) + `trainset_cpt_<원천>` 열셋(§9 끝 줄) · 흐름 `research.yaml` 에 열넷 · 시험 선언 `test_p1_close_te.py` `READ_NEW_KEYS` 에 `trainset.cpt.forms.law`(`NEW_KEYS_SINCE_BASE` 는 `trainset` 한 키로 이미 접힘). 기존 단계의 입력·설정 값은 그대로(새 키·새 단계만). 원격 0 — `compute.network_stages` 에 넣지 않음. 백업 `work/recipe.yaml.bak-20261119b`·`work/trainset.yaml.bak-20261119`(워크트리 — git 밖).
- **설계 범위 안의 결정**:
  1. 조각 판 = qagen 대량 단계와 같은 `@v3`(㉠ 2026-11-19 — 여덟 모두 지금 승인판과 같고, 부모 정제 = 지금 승인 정제 — `inputs.chunks_of_clean` 이 통과할 판). 새 다섯은 `chunk_cpt` 산출 `@approved`(승인 전엔 그 원천 단계만 「막힘」).
  2. 원천 하나 = 단계 하나(build 와 같은 까닭 — 승인 전 입력 하나가 무관한 원천을 막지 않게). 행정규칙 본문·첨부는 정제 산출이 둘이라 단계 둘(`trainset_cpt_admrul`·`trainset_cpt_admrul_hwp_md`), 꼴 목록은 같은 키 `trainset.cpt.forms.admrul`.
  3. `enabled_by` = build 와 같은 `sources.use.<원천>`, 경찰 문서 셋·학술지는 원천 키가 없어 chunk 단계와 같은 `clean.open_groups.police_docs`, `chunk_cpt` 의 AI Hub 넷은 `clean.open_groups.aihub`.
  4. `seed` 는 build 처럼 배선하지 않음(파라미터 기본 0 — resolved_config 에 적힘). 계약 §19.9 의 「기존 `trainset.seed`」 키는 config 에 없음(build 도 배선하지 않음) — 보고.
  5. 죄명 예규는 잇지 않음(§19.8 읽는 법 1 — 산출 0 이라 mix 가 `records/` 없는 산출을 받는지 물을 일도 생기지 않음).
  6. 흐름은 `research.yaml` 만(조각 단계가 그 흐름에 있음). `cpt_then_sft`·`cpt_sft_rl` 은 mix blend 배선 때 같이(지금 넣으면 조각 단계까지 그 흐름에 끌어와야 함).
- **AI Hub 판결류 이름(D2-0536 ② — §19.4 공통 문안 갱신, contract-designer 검토 요청)**: `cptdocs.judgment_name` — 115 = `src.사건명` · 019 = 판결문 머리의 사건명 줄 · 형사·행정 결정례 = 「## 전문」 머리 · 그 밖(형사·행정의 판례·법령·해석례) = 이름 없음 → `no_title`. 판결류에서는 머리줄 대체(가까운 앞 머리줄)를 쓰지 않음. ㉠ 승인 정제 산출을 전수로 봄: 형사·행정의 `metadata.src` 는 일련번호·MST·구분뿐이고 본문에도 사건명·법령명 줄이 없음(판례는 「# 판례 N ⏎ ## 판례내용 ⏎ 【피 고 인】…」, 법령은 「# 법령 N ⏎ 제1장 …」). 019 는 칸이 없고 본문 머리(「법제처 … ⏎ <사건명> (판례, <번호>) ⏎ <사건명> ⏎ <법원>, <날짜>, <번호>」 — PDF 출처마다 꼴이 다름)에서 뽑음.
  - **덮는 비율**(㉠ 문서 수): 115 = 71,245/71,245(원천 칸) · 019 = 첫 판 규칙(법원 줄 앞 줄·「(판례, 번호)」 줄)만으로 4,610/8,759(53%) — data-engineer 검증 뒤 「사 건 ⏎ <번호> <사건명>」·「<사건명>, 미간행|각공…」 꼴을 더해 레코드가 있는 문서 177 → 382 · 형사 결정례 약 6,030/8,335 · 행정 결정례 약 7,610/11,179(코드 넣기 전 probe 셈)(「【당 사 자】」 로 바로 시작하는 결정례는 이름 없음).
  - **전후**(㉠ 같은 정제·조각 입력, 건조 실행 — 임시 루트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/ts9/r`): 형사 22,568 → **395**(결정례만 — 회차 8 레코드의 82% 가 법령 문서·11% 가 판례 문서) · 행정 55,776 → **1,059**(법령 53%·판례 33%·해석례 4% 가 빠짐) · 019 710 → **636** · 115 6,462 → **6,435**. 이름 번호 꼴 레코드: 형사·행정·019 회차 8 100% → 0, 115 는 회차 8 에 「사건명 [사건번호]」 5,131·절 이름(「판결요지」「이유」 등) 1,296(20%) → 절 이름 0(원천 칸 사건명 자체가 「<법원> <날짜> 선고 <번호> 판결 [사건명]」 꼴인 420 레코드는 칸 그대로 — 남김). 정답·근거는 바뀌지 않음(이름은 질문 머리뿐).
  - 예: 「판례 316312」·「법령 009374」 → (그 문서는 이름 없음 → 버림) · 「[2014나1411]」 → 「손해배상(기)」 · 「결정례 151588」 → 「기소유예처분취소」 · 115 「판결요지」 → 「증여세부과처분취소」.
  - **상한 안 양**(§19.8 식 — 규칙만 / 생성 0.30 채움, 수요 대비): 형사 132(0.01%)/600 · 행정 312(0.02%)/1,473 · 019 1,398(0.35%)/2,393 · 115 16,332(0.92%)/27,579. 비판정 꼴(레코드 있음)은 넷 이상 그대로(형사 4·행정 5·019 5·115 5) → blend 에서 `share_unmet` 없이 붙음(양만 작음).
- **회차 8 고침 재검증**(㉠ 독립 자 — 도구 규칙을 부르지 않는 정규식 셈 `/home/knpu/.claude/jobs/e23e1d7f/tmp/ts9/reverify.py`; 회차 8 마지막 건조 실행 `/tmp/cpt8/r4` 의 소스 사본 = 이 회차 시작 HEAD 소스와 파일 단위 같음(diff 0) 이라 그 산출 = main 코드 산출, AI Hub 넷은 이 회차 코드로 다시 돌림): ① 판례 참조조문 거짓 진술의 바뀐 조가 법령의 「삭제」 조 = **0/16,926**(고침 전 716) ② 단서 답의 괄호·낫표·따옴표 짝 어긋남 = **0**(열두 원천 모두) — 짝은 맞지만 「…고 규정하고 있다」 로 끝나는 인용 꼴이 남은 비율: 판례 9/161(5.6% — 고침 전 약 30%) · 논문 106/12,176(0.9% — 고침 전 22%) · 115 87/1,844(4.7%) · 경찰 문서 셋·학술지 각 3 이하 · 형사 1/302 · 행정 3/836 ③ 019 쪽 줄바꿈 잘림: 근거 끝이 잘린 줄 끝·근거 시작이 잘린 줄 다음 줄 머리인 레코드 = 단서·정의·목록·수치 **0**(약어만 근거 끝이 줄 끝인 괄호 — 규칙상 검사 밖, 019 8) ④ 정의 용어가 항목 표지(「[1]」·「가.」)로 시작 0 · 「그·이·위」 지시어로 시작 0(「당해·해당·같은 …」 으로 시작하는 법률 용어 — 판례 8·매뉴얼 1·115 9 — 는 정상) ⑤ 이름에 「#」 0 ⑥ 019 약어 용어가 잘린 줄 다음 줄 머리에서 시작 0. 남은 작은 것: 매뉴얼·논문 머리줄 「[전문개정 2012. 12. 24.]」·「[ 제2차 정리안과 예비초안 비교 ]」 같은 괄호 머리줄이 이름이 된 레코드(매뉴얼 25·논문 32) — 보고만.
- **data-engineer 검증(2026-11-19 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/ts9/de/`, 임시) 뒤 고친 것**: 첫 판 산출(형사 392·행정 1,057·019 292·115 6,435)에서 번호·절 이름 0, 정답·근거는 회차 8 과 바이트 같음(두 판에 다 있는 레코드 전부), 줄어든 레코드는 모두 칸 없는 갈래(PASS). WARN 셋을 고침 — ① 결정례 사건명 뒤 같은 줄 당사자 칸(「… 위헌확인 청 구 인 이 ○ 자」 2 문서)을 뗌 ② 「사건 89헌마281 1980년해직…」 처럼 사건명이 숫자로 시작하는 줄을 받음 ③ 019 의 다른 머리 꼴 둘(「사 건 ⏎ <번호> <사건명>」 143 문서·「<사건명>, 미간행|각공…」 64 문서 — data-engineer 셈). 고친 뒤 형사 395·행정 1,059·019 636(위 전후 수는 고친 뒤 값). 남긴 것(보고만): 115 원천 칸 사건명 자체가 「<법원> <날짜> 선고 <번호> 판결 […]」 꼴 490 문서·1,021 레코드(15.9%), 80 자 넘는 이름 203 레코드(최장 312 자)·이름 안 「」 6 — 원천 칸 그대로 쓰는 계약 문안이라 길이 상한은 사람·계약 몫 · 「손해배상(기)」·「기소유예처분취소」 처럼 사건 종류만인 이름(문서를 가리지 못함) · 019 이름 앞 목 표지(「가. 업무상횡령」) 드묾.
- **결정성**: 019 를 같은 입력으로 두 번(이름 규칙의 끝 쉼표 떼기 전·후 코드) — content_id 같음(`7c5956b68a81`).
- **시험**: trainset 자기 시험 122 통과(이전 120 + `test_judgment_name_from_case_fields_r9`·`test_judgment_name_more_header_forms_r9` — 다섯 꼴 이름·이름 없는 판결류는 `no_title`·음성 대조: 판결류 규칙을 끄면 「판례 102486」 이 이름이 됨) · 회차 8 fixture 의 판결류 문서를 사건명 칸이 있는 결정례로 바꿈(옛 fixture 는 이름 칸이 없는 판례라 새 규칙에선 모두 `no_title`) · `toolspec --check` 0 · 계약 시험(fx5 제외) 914 통과·19 건너뜀·0 실패 · fx5 4 통과.
- **`pmodel status` 전후**(㉠ 같은 출력 루트의 읽기 전용 사본, HEAD 대 이 회차): 단계 102 → 116(새 14) · 기존 102 단계의 상태·run 상태 차이 **0**(낡음 run 이 있는 단계 목록도 전후 같음 — 이 회차가 만든 낡음 0) · 새 단계: `chunk_cpt`(run 다섯)·`trainset_cpt_{law, admrul, admrul_hwp_md, precedent, police_manual, police_textbook, police_investigation_textbook, kci}` = 「실행 가능」, `trainset_cpt_{police_journal, aihub_criminal, aihub_admin, aihub_019, aihub_115}` = 「막힘 — 조각 승인판 없음 → `pmodel run chunk_cpt`」.
- **v1 에서 가져온 것 / 버린 것(D2-0054)** — 읽은 것 `dsm/pipeline/stages/s03_augment/_s03lib/derive.py` 672~734 행(죄명에서 법령명 되찾기 — 죄명표가 조문 번호만 줄 때 「<법령명>위반(…)」 에서 법령명을 끌어냄)·606 행(청크에 나온 표제어로 보기 풀): 가져옴 = 이름은 원천이 적은 칸에서(번호를 이름으로 쓰지 않음) · 버림 = 이름 칸이 없을 때 다른 글(죄명)에서 이름을 지어내는 길 — 이 판은 칸이 없으면 버림(`no_title`). 질문 머리에 문서 이름을 넣는 꼴은 v1 에 없음.
- **계약 물음**(contract-designer — 고르지 않음): ⓐ §19.4 공통 이름 문안을 이 회차가 고침(조율자 지시 — 문안 검토 요청) ⓑ §19.9 의 「기존 `trainset.seed`」 키가 config 에 없음(build·cpt 모두 기본 0) ⓒ §19.12 의 회차 9 담당 칸(contract-designer)과 실제(tool-builder — 조율자 배분) ⓓ 형사·행정의 법령 문서(회차 8 레코드의 다수)를 살릴지 — 아래 「남은 위험」.
- **남은 위험·선택지**(보고만): 형사·행정 레코드가 거의 사라짐(합 78,344 → 1,454). 선택지 (가) 그대로 — 법령 문서는 법령 원천(`law` — 같은 법령, 레코드 45만)이 이름을 붙여 이미 내고, AI Hub 법령 본문은 다른 시점 판이라 같은 이름 아래 다른 수치가 섞일 위험이 있음 (나) 법령 문서만 원천 칸 `법령일련번호` = 법제처 법령ID 로 `law-clean` 에서 이름을 찾음(㉠ 형사 880/898·행정 3,027/3,096 문서에서 조 제목 절반 이상 겹침) — `statute` 입력을 AI Hub 형사·행정에도 주는 계약 변경(§19.1 「판례 원천만」) (다) 판례 문서는 판례 원천 꼴처럼 질문에 판시사항 글을 줌 — 새 꼴 규칙. **추천 (가)** — 이유: 같은 법령의 다른 판 수치가 같은 이름으로 들어가면 사실 충돌이고, 그 법령 문답은 법령 원천이 이미 낸다.


### 18.12 판례 참조조문(T8) 정답 노출 고침(2026-11-19 — 사람 결정 D2-0555 ③)

- **바꾼 것**: 판례 T8 후보(문서 과제 — 019 의 같은 이름 QA 경로 과제는 아님)는 정답 조 하나라도 판시사항에 드러나면 지시학습·강화학습 모두 `reference_in_holding` 으로 뺌(규칙 §5.1 「판례 참조조문(T8) 정답 노출 판정」). 판정 함수 `precleak.prec_answer_in_prompt` = eval `heldsuite.prec_answer_in_prompt`(정본)의 글자 같은 기계 사본. 판정은 경계(보존·차단·상류 제외) 다음, 과제 판정 자리(`Cand.reason`)에서 — 그래서 강화학습의 옛 보류(`reference_unparsed`·`rl_answer_in_prompt`)보다 먼저 셈. T8 레코드 `meta.rule_version` = `trainset-1.1`(이 과제만). 장부 칸은 판례 T8 이 돈 실행에만(§5.1). 모듈: `build.py`(`is_prec_ref`·`prec_ref_exposed`·`rule_version`·`PREC_REF_DROPS`·`Built.prec_ref_ran`) · 새 `precleak.py`. `doctasks.py`·`qatasks.py` 는 고치지 않음(eval 의 기계 사본 원본이라).
- **실데이터 건조 실행**(㉠ 진짜 output/ 에 쓰지 않음 — 승인 run 의 params.json 그대로, 입력은 임시 루트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8/root-<run>/` 에 링크, in-process 짓기·사후 검사까지): **판례** — T8 지시학습 69,735 → **53,459**(`reference_in_holding` 16,276) · 강화학습 48,928 → **40,239**(빠짐 8,689; 장부의 강화학습 `reference_in_holding` 16,276 = 지시학습과 같은 후보 — 그 가운데 옛 판에서 이미 `reference_unparsed` 로 보류된 것 3,631·`rl_answer_in_prompt` 3,956 이 이 이름으로 옮겨 셈 → `reference_unparsed` 16,848 → 13,217 · `rl_answer_in_prompt` 3,959 → 3(정답 글이 「…제N조의M」 안에 든 꼴 — 옛 거름 그대로)) · T6·T7·선호 쌍 그대로(선호 쌍 산출 content_id 같음 `cfff42bf7e02`). 우연 정답률 0.027 → 0.031(문턱 0.25 아래 그대로). 정답 글이 질문에 그대로 든 지시학습 셈(measure `trainset.answer_in_prompt` — 셈만, 뒤 경계 없음) T8 2,986 → 2. 남은 53,459·40,239 는 모두 옛 승인 산출의 부분집합(새로 생긴 레코드 0), 모두 `rule_version` `trainset-1.1`. 시간 약 500초·최대 메모리 8.1 GB(같은 장비에서 둘을 함께 돌림).
  - eval §23 의 셈(지시학습 16,030 · 강화학습 8,677)과의 차이 지시학습 +246 = ③ 글 전체 일치 116 + 아래 130, 강화학습 +12(같은 두 갈래): eval 은 **사용자 턴 전체**(틀 첫 줄 「…모두 적으십시오.」 + 판시사항)에 판정했고 이 도구는 **판시사항만**. 판시사항 첫 낱말이 옛 법령 이름이면 `article_keys` 가 틀 글을 법령 이름에 붙여(「다음판시사항과…적으십시오.구지방세법시행령(…)|제142조」) ① 이 빗나감 — 130 건 모두 이 꼴, 판시사항만 보면 정답 조가 그대로 겹침(㉠ `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8/diffcause.py`).
  - **다른 원천**(같은 방법): 019(같은 이름 과제가 QA 경로) 지시학습·강화학습·선호 쌍 셋 모두 승인 산출과 content_id 같음(`cd1faa0bb89f`·`d3d9018b45ff`·`e47690cce31b`) · MRC 016 셋 모두 같음(`2f3d79a54478`·`e7e74b77219f`·`f24043fd73cc`) — 바이트 같음(content_id = 파일 merkle).
  - **눈 확인**: 빠진 표본 — 「민법 제391조에 따라 이행보조자가 되는 ‘피용자’의 의미」 → 정답 「민법 제391조」, 「단기금융업법 제8조 소정의 …」 → 정답 「단기금융업법 제6조 제2호, 제8조」 등 모두 판시사항에 정답 조가 글자 그대로. **남은 의심(보고만 — 판정 규칙은 사람 결정대로)**: 남은 지시학습 53,459 가운데 같은 조 번호가 판시사항에 있으나 법령 이름이 달리 적힌 것 5,953(11.1%) — 대부분 정답 열쇠 쪽 이름이 깨진 꼴(「구국유재산법(2009.1.30.법률로전부개정되기전의것」 같은 괄호 연혁 이름·「…및…」 에서 잘린 이름 — 강화학습에선 `reference_unparsed` 로 이미 빠지는 글) · 강화학습 40,239 가운데 390(1.0%) — 판시사항 쪽 오타(「급융기관」)·이름과 조 사이 괄호 연혁. ㉠ `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8/eye.py`·`eye_rl.py`.
- **호환**(`tool.toml` `[compat].commands` 에 `cpt` 더함): spine 의 호환은 **명령 단위**(`_compat_why` — 도구가 run 하나를 가리킬 수 없음)이고 실행 키 성분 가운데 도구가 바꿀 수 있는 것은 코드 지문뿐이라, 코드만 고치면 판례 build run 도 다른 원천처럼 「끝남(호환)」으로 남는다(**「판례 build 만 낡음」은 이 회차 안에서 만들 수 없음** — 아래 선택지). `cpt` 를 더하지 않으면 코드 지문 변경으로 cpt 12 단계가 「낡음: 코드 판 변경」(음성 대조 — 아래).
  - `pmodel status --json` 전후(㉠ 같은 출력 루트의 읽기 전용 사본 — `_registry`·`_index`·`_runs`·`_dev_runs` 복사, 116 단계, HEAD 대 이 회차): **상태·run 상태 차이 0**. 이유 글만 다른 것 12 — `trainset_cpt_*` 의 끝난 12 단계가 「끝남」 → 「끝남(호환 — 계약 판 2 산출물 …)」(`trainset_cpt_admrul_hwp_md` 는 전후 「실행 가능」). build 10 단계·검증기·시트 둘은 전후 모두 「끝남(호환)」(HEAD 에서도 이미 호환 — 그 run 들 뒤에 코드가 바뀌었으므로). 낡음 run 이 있는 단계 목록 전후 같음(생성 갈래 35 — 이 회차와 무관). 음성 대조: `[compat].commands` 에서 `cpt` 를 뺀 사본은 cpt 12 단계가 「낡음: 코드 판 변경」.
  - **판례 build 를 다시 짓는 길(조율자 — 고르지 않음)**: (가) `pmodel run trainset_build_precedent --run precedent --rebuild-compatible`(spine.md §5.20 ② — 호환 완료만 다시 실행, 새 산출은 기존 승인 절차) — 그 사이 status 는 판례 build 를 「끝남(호환)」으로 보임(옛 판 산출이 T8 노출을 담은 채) · (나) 판례 build run 의 실행 키가 달라지게 레시피·config 에 판례 run 만의 값을 둠(예: 판례 단계 `params_from_config` 에 T8 규칙 판 키 — 도구가 「지금 규칙 판과 같은지」를 시작 전 검사로 대조) → 판례만 「낡음: 설정 변경」 — 레시피·config·도구 파라미터 셋이 함께 바뀌는 계약 일(contract-designer) · (다) build 를 호환에서 빼기 → build 10 단계 모두 낡음(지시와 어긋남). 추천 (가) — 바로 돌릴 수 있고 다른 원천은 바이트가 같아 다시 지을 까닭이 없음; 「낡음이 안 보이는」 틈은 승인 전까지 옛 판례 산출이 승인 별칭으로 남는 동안만.
- **결정성**: 최종 코드로 판례 건조 실행 두 번(임시 루트 둘 — `root-prec-a`·`root-prec-b`) — content_id 같음(지시학습 `39f990e05646` · 강화학습 `547ff6799aae` · 선호 쌍 `cfff42bf7e02` = 승인 판). 첫 판(③ 없음)의 건조 실행 수치는 지시학습 53,575·강화학습 40,241 이었음 — ③ 을 처음 넣을 때 「가상법 제4조」 가 「가상법 제4조의2」 안에 든 것까지 잡던 결함을 자기 시험이 잡아 뒤 경계를 넣음.
- **시험**: trainset 자기 시험 — 새 `tests/test_trainset_t8_leak.py` 7(정본 사본 대조 — 함수 소스·`compact`·`norms.py` 바이트 · 판정 경계 · 판례 T8 만 빠짐·규칙 판 · ③ 글 전체 일치와 뒤 경계 · 음성 대조: 판정을 끄면 노출 후보가 남음 · 장부 칸은 판례 T8 실행에만) + 기존 122 = 129 통과 · `toolspec --check` 통과 · eval 쪽 trainset 사본 대조 시험 통과(읽기만) · 계약 시험(packages/pmodel-testing) — 아래 줄.
- **data-engineer 검증(2026-11-19 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8/de/`, 독립 자 `ruler.py` 는 도구 함수를 부르지 않음)**: 조건부 PASS. 수지 대사 전수 통과(장부 닫힘·새 산출 ⊂ 옛 산출·T6·T7 바이트 같음·019·MRC 016 샤드 sha256 같음·두 번째 실행 바이트 같음) · 규칙 판(T8 만 `trainset-1.1`) · 019·MRC 016 장부에 `reference_in_holding` 칸 없음 · 빠진 16,276 의 오탐 0(눈 34 건 모두 진짜 노출) · eval 과의 차이(130 + ③ 116) 독립 재현. **미달**: 남은 지시학습의 노출 의심 5,388(10.1%, 그 가운데 `reference_unparsed` 글 5,258)·강화학습 130(0.32%) — 원인은 한쪽에만 괄호 연혁·「구」 접두 어긋남·부칙·닫는 따옴표 뒤 조·「같은 법」. 추천(data-engineer): 양쪽 법령 이름 정규화(괄호 지움·「구/신」 뗌·「조의 N」 붙임·따옴표 넘어 이름)를 판정에 더함 — 정본 사본 전제가 깨지므로 아래 ⓑ 가 먼저. 이 회차는 고치지 않음(사람 결정의 판정 = eval 판정).
- **계약 물음**(contract-designer — 고르지 않음): ⓐ §5.1 첫 문단 「RL 과제는 정규화한 정답 글이 프롬프트에 있으면 뺌」은 T8 에선 이 판정이 대신함(문안 정리) ⓑ 정본 방향 — eval 이 trainset 에서 사본을 뜨는 다른 판정들과 반대로 이 판정만 eval 이 정본(eval 코드를 이 회차에 못 고침). 뒤에 eval 이 손을 볼 때 trainset `precleak` 를 정본으로 돌리고 eval 이 사본을 뜨게 할지 ⓒ 남은 의심 5,953(깨진 정답 열쇠) — 지시학습에서도 `reference_unparsed` 글을 뺄지(사람 결정 거리).

### 18.13 판례 참조조문(T8) 노출 판정 넓힘 — 법령 이름 정규화(2026-11-20 — 사람 결정 D2-0557 ①)

- **바꾼 것**: 노출 판정 모듈을 eval 정본 `pmodel_eval/precleak.py`(새 모듈 — eval `heldsuite` 는 거기서 가져다 씀)와 **바이트 같은 사본** `pmodel_trainset/precleak.py` 로 바꿈(판 1 은 함수 하나의 글자 사본). 판정 규칙 판 `prec-leak-2` = ①② + **③′ 정규화 대조**(규칙 §5.1 「판례 참조조문(T8) 정답 노출 판정」). `build.prec_ref_exposed` 는 정답 열쇠에 `ref_leak_keys(참조조문 글)` 을 합쳐 넘김(괄호 연혁이 깨뜨린 이름·「같은 법」·부칙 조). T8 레코드 `meta.rule_version` = `trainset-1.2`(이 과제만). `whole_in_holding`(③ 글 전체 일치)은 그대로 둠. 다른 과제·원천·`doctasks`·`qatasks` 는 고치지 않음.
- **경찰 기출 표기 확인**(사람 지시 「법령이름은 경찰기출문제에서 사용한 것을 참고하여 띄어쓰기가 적용되지 않도록」 — ㉠ 숫자만, 문항 글은 출력·기록하지 않음, 2026 시행분은 열지 않음): 2022~2025 시행분 12 파일에서 법령 정제 산출(`law-clean` `5d7fc3014a2d`)의 공식 이름 11,256 가운데 공백이 든 10,334 이름의 출현을 셈 — 공백 꼴 549 · 붙인 꼴 25(이름 365 종 — 공백 꼴만 342 · 붙인 꼴만 16 · 둘 다 7). 곧 기출도 두 꼴이 섞여 쓰이므로(대부분 공식 띄어쓰기) **비교에 공백을 쓰지 않는 것**(두 쪽 모두 공백을 지운 꼴로 대조)으로 구현 — 어느 꼴로 적혀도 같은 이름. 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8b/scripts/polqa_spacing.py`.
- **실데이터 건조 실행**(㉠ §18.12 와 같은 방법 — 승인 run params.json 그대로, 임시 루트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8b/root-prec-{a,b}/`, in-process 짓기·사후 검사까지, 시간 약 500초·최대 메모리 8.1 GB): **판례** T8 지시학습 69,735 → **47,423**(`reference_in_holding` 22,312 — 판 1.1 의 16,276 보다 6,036 더) · 강화학습 48,928 → **39,702**(판 1.1 의 40,239 보다 537 더 빠짐; 장부 강화학습 `reference_unparsed` 13,217 → 7,718 · `rl_answer_in_prompt` 3 그대로) · 우연 정답률 0.031 → 0.031(문턱 0.25 아래) · T6·T7·선호 쌍 그대로(선호 쌍 content_id `cfff42bf7e02` = 승인). 남은 레코드는 판 1.1 건조 실행 산출의 부분집합(새로 생긴 것 0), 규칙 판 모두 `trainset-1.2`. 두 번 돌려 같음(지시학습 `8f45bf322a08` · 강화학습 `3d24c739e4c8`). 수치는 data-engineer 점검 뒤 고친 최종 판(아래 「data-engineer 검증」 — 「제」 없는 조 표기·「제N의M호」 이음) 기준 — 첫 판은 지시학습 47,736 · 강화학습 39,984 였음.
  - **남는 노출(독립 판정 — data-engineer 의 `ruler.py`, 도구 함수를 부르지 않음, 같은 등급 정의)**: 등급 2 이상(정답 조가 판시사항에 이름과 함께 또는 이름 없이/같은 법으로) 지시학습 5,489(10.27%) → **24(0.05%)** · 강화학습 174(0.43%) → **13(0.03%)**; 등급 3(이름까지 맞음) 지시학습 5,388 → 7 · 강화학습 130 → 3. 독립 자가 못 읽는 「제」 없는 조 표기(「형법 195조」 — data-engineer 의 따로 셈) 노출은 첫 판 301(강화학습 278) → 최종 판 6(강화학습 4 — 판시사항 쪽 오타 이름). 남은 것은 판시사항 쪽 오타·다른 이름(「약관의규칙에관한법률」·「민법소송법」·「수산자원보호영」·「지방자체단체」), 줄임 이름(「한미행정협정」), 이름 일부가 다른 꼴(「공공용지취득및…」 대 「공공용지및…」), 그리고 독립 자의 오탐(조례안·학칙의 같은 조 번호 — 판시사항의 다른 규범) — 규칙으로 더 잡지 않음(오탐 위험). ㉠ `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8b/scripts/residual.py`(남은 id `t8b/residual_ids.txt`).
  - **더 빠진 6,036 의 오탐 확인**: 독립 자 등급 3 이 5,381 · 2 가 84 · 1 이 254 · 0 이 317(그 가운데 312 가 「제」 없는 조 표기). 등급 0·1 표본(눈 19 건)은 모두 진짜 노출 — 독립 자가 놓친 꼴(판시사항의 「같은 법 제62조」가 앞 줄글의 법령 이름을 가리킴·「동법 제5조」·「제 170조」 띄어 쓴 조·「반공법 4조」 같은 「제」 없는 조·판시사항의 괄호 안 조 언급). data-engineer 눈 판정 54 건 오탐 0(첫 판 기준). ㉠ `t8b/scripts/eye0.py`.
  - **다른 원천**(같은 방법): 019 지시학습·강화학습·선호 쌍 셋 모두 승인 산출과 content_id 같음(`cd1faa0bb89f`·`d3d9018b45ff`·`e47690cce31b`) · MRC 016 셋 모두 같음(`2f3d79a54478`·`e7e74b77219f`·`f24043fd73cc`) — 바이트 같음.
- **호환**: `[compat].commands` 그대로(§18.12 와 같은 까닭 — 명령 단위 호환이라 판례 run 만 낡게 할 수 없음). 판례 build run 은 `pmodel run trainset_build_precedent --run precedent --rebuild-compatible` 로 다시 짓는다(§18.12 선택 (가)). `pmodel status --json` 전후(㉠ 같은 출력 루트의 읽기 전용 사본, 116 단계, 기준 커밋 64d9940 사본 대 이 회차 작업본): **단계 상태·run 상태·이유 글 차이 0**(원문 차이는 사본 경로 글 6 줄뿐) — build 10 단계·cpt 12 단계·검증기·시트 「끝남(호환)」 그대로, 낡음 run 이 있는 단계 목록 전후 같음(생성 갈래 35 — 이 회차와 무관), 진행 중 2 단계의 입력·설정은 건드리지 않음. eval 도 heldsuite 산출이 없어 낡을 run 0.
- **eval 영향**(같은 판정의 정본 — eval.md §23.1): 판례 참조조문 묶음 적격 1,403 → 1,389(`answer_in_prompt` 627 → 641, 고른 500 이 바뀜 — 시점 분리 230 → 228) · 115 쟁점 판단 고른 500 그대로, 노출 표시 346 → 387.
- **data-engineer 검증(2026-11-20 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8b/de/`, 독립 자는 도구 함수를 부르지 않음)**: 첫 판에 조건부 통과 — 수지 대사(장부 닫힘·새 산출 ⊂ 직전 판 ⊂ 승인·T6·T7·선호 쌍 바이트 같음·두 실행 같음·019·MRC 016 같음)·규칙 판·eval 수치 재현 모두 통과, 오탐 0(눈 54). **미달**: 「제」 없는 조 표기(「형법 195조」) 노출 301(0.63%)과 「제2의7호」 이음이 이름 읽기를 깨는 꼴(31) → 이 회차에서 고침(`_ART` 가 「제」 없는 조도 읽음 — 이름 문맥이 정답 법령 이름으로 끝나야 맞으므로 「5조 원」 같은 낱말은 안 걸림 · `_JOIN` 에 「제?N의M호」). 남긴 것: 철자·약칭 변이(「한미행정협정」·「민소법」·「무합중국」 등 약 40 — 규칙으로 잡으면 오탐 위험) · 맨 접미(「시행령」「부칙」만인) 열쇠가 다른 법의 같은 접미·조에 맞을 잠재 위험(눈 12 건 모두 같은 법이라 지금 피해 없음 — 막으면 진짜 노출을 되살림) · 도구 measure `trainset.answer_in_prompt.reference_articles`(정답 **글 전체**가 질문에 그대로인 것만 셈 — §5.1)는 이 판정과 다른 자라 1 로 남음.
- **시험**: `tests/test_trainset_t8_leak.py` 8(정본 모듈 바이트 대조로 바꿈 · 정규화 대조 경계 — 띄어쓰기·괄호 연혁 한쪽·「구」·따옴표·「같은 법」 두 꼴·이음·「제N의M호」·조사·「제」 없는 조·「5조 원」 은 안 맞음·시행령/부칙/「의2」/다른 법령은 안 맞음 · `ref_leak_keys` 의 부칙·같은 법 풀기 · 규칙 판 `trainset-1.2`) — 처음 판은 「같은 법」 이 앞의 부칙 이름을 이어받는 결함을 자기 시험이 잡음(`_SUBORD` 에 부칙). trainset 시험 전체 130 통과 · `toolspec --check` 통과.
- **v1 에서 가져온 것 / 버린 것**: 새로 읽은 v1 모듈 없음(v1 에 판례 참조조문 노출 판정이 없었음 — §18.3).


---

## 19. 판 2 문안 — CPT 규칙 문답 `cpt`(사람 결정 D2-0528 ① — 계약 문안 2026-11-18, 구현 회차 7·8 끝 — 기록 §18.9·§18.10)

> **왜**: mix `blend` 는 원천 갈래(레코드 `meta.source`)마다 붙인 문답의 꼴 몫을 사람 결정 D2-0213 의 상한으로 묶는다 — 한 꼴 ≤ 0.25 · 판정 과제와 같은 꼴 ≤ 0.15 · 구조 2-hop 합 ≤ 0.15 · 모델 생성 ≤ 0.30(값의 정본은 config `cpt.qa_type_caps`). 지금 규칙 문답은 derive 의 두 꼴(조문 번호 4지·판시 극성)뿐이고 둘 다 판정 과제 꼴이라 0.15 + 0.30 = 0.45 를 넘을 수 없어 **문답이 있는 모든 갈래가 하나도 붙이지 못한다**(`docs/tools/mix.md` §21.4 ③ — 시험·건조 실행으로 확인). 사람 결정 D2-0528 ① 은 상한을 유지하고 **규칙으로 정답이 정해지는 비판정 꼴**을 먼저 만들기로 했다. 이 절이 그 경로다 — §1.3 ④ 의 「CPT 규칙 QA 경로는 이 판 밖」을 대체한다.
> **범위**: 이 회차는 문안만 — `tools/trainset/` 코드·tool.toml·types.toml·config·레시피는 구현 회차(§19.12)가 옮긴다. 지금 돌고 있는 build 표본(판 1)의 산출·설정은 건드리지 않는다(판 2 는 새 명령 하나를 더할 뿐 build·verifiers·sheet 의 규칙을 바꾸지 않음 — §19.11).
> **원칙**(D2-0213·D2-0464 그대로): 정답은 언제나 **원천이 적어 둔 필드·조 구조·원문 문자열**에서, 거짓 진술·오답은 **코드가 한 곳만 바꿔서**, 모델 호출 0. 「지식을 이름으로 부르는 질문」(법령 이름 + 조, 문서 이름)으로 묻고, 사건 고유의 날짜·금액·이름은 묻지 않는다. 규칙으로 못 가르는 단위는 버리고 이름별로 센다(생성으로 넘기지 않음 — D2-0092 ①).

### 19.1 명령 · 입력 · 출력

`trainset cpt` — **원천 하나 → 그 원천의 CPT 규칙 문답**(권리 최솟값 전파 때문에 원천을 섞지 않음 — build 와 같은 이유).

| 역할 | 타입 | 필수 | 행위·권리 | 무엇 |
|---|---|---|---|---|
| `clean` | clean_text_jsonl(원천 하나) | 예 | train, carries | 문답의 재료 문서 — build 의 같은 역할을 명령 목록 `["build", "cpt"]` 로 넓혀 같이 씀(sheet 는 따로 `sheet_clean` — §3.3) |
| `chunks` | source_chunks(같은 원천의 조각 산출 — chunk `split`) | 예 | 제어(부모) | 붙일 자리 — 근거 구간의 **끝자리를 담은 조각**의 id·sha256 을 레코드에 적음. 조각 산출의 조상 정제 문서 = `clean`(precheck `inputs.chunks_of_clean` — `chunk.lineage` 요구를 생산자 쪽에서 다시 봄) |
| `marks` · `registry` · `registry_final` · `blocklist` · `near_index` · (`blocklist_gen`) | build 와 같음(§3.1) | build 와 같음 | 제어 | 경계 B1~B7(§19.6) — 같은 역할 선언을 명령 목록에 `cpt` 를 더해 같이 씀 |
| `statute` | clean_text_jsonl(`law-clean`) | 아니오(판례 원천만) | train, carries | 판례 참조조문 참거짓 꼴(P2)의 거짓 값 — 「같은 법령의 다른 조」가 실제 법령에 있는지 대조 |

- **조각 산출이 없는 원천**(㉠ 2026-11-18 `output/chunk/` — 법령·행정규칙·행정규칙 첨부(hwp)·판례·논문·매뉴얼·교재·수사 교재에는 있고, 경찰 학술지·죄명 예규·AI Hub 판결류 넷에는 없음)은 `cpt` 를 돌리기 전에 chunk `split` 단계가 먼저 있어야 한다(레시피 배선 — 조율자 순서).
- **산출**: 역할 `cptqa` → 새 타입 **`cpt_qa_jsonl`**(§19.3). 원천에 이 판의 꼴이 하나도 없으면 샤드 0 개.
- **소비자**: mix `blend` 의 새 역할 `rule_qa`(`docs/tools/mix.md` §23). 동결 명령 mix `cpt` 와 qagen 의 `covered` 는 받지 않음(타입이 `training_jsonl` 의 자식이 아님 — §1.3 ④ 의 추천 그대로).

### 19.2 판정 과제와 같은 꼴 — 판정 기준(계약 상수 `JUDGED_LIKE_V1`)

평가 문항(판정·채점에 쓰는 사람 저작 문항 — config `stop_rule.g1_tasks`(`config/decision.yaml`): 기출 객관식 · 115 쟁점 극성 · 법령 조문 번호)과 **같은 꼴**인 문답은 `flags.judged_task_like = true` 로 적어 mix 가 판정 과제 꼴 상한(config `cpt.qa_type_caps.judged_task_like_max` — 값은 그곳 한 곳, 〔2026-11-24 사람 결정 D2-0679 ③ 으로 올림〕)에 셈. 판정은 문항 하나가 아니라 **꼴 단위**로 하며(꼴 표 §19.4 의 칸), 아래 셋 중 하나에 맞으면 판정 과제 꼴이다.

| # | 기준 | 닮은 평가 과제 | 이 판의 꼴 |
|---|---|---|---|
| (가) | **보기 중에서 고르는 꼴**(보기 2 개 이상을 주고 하나를 고름 — 4지·2지 모두) | 기출 객관식 · 법령 조문 번호 4지 · 쟁점 극성(적극/소극 두 보기) | `article_number` · 〔2026-11-24 D2-0679 ① — §19.15〕 `value_choice`(수치 4지) · `cited_article_choice`(참조조문 4지) · `charge_choice`(죄명 4지) |
| (나) | **답이 판단 극성·결론 표지**(적극/소극 · 인용/기각/각하 · 상고기각/파기환송 같은 닫힌 결론 이름)이고 질문이 쟁점·판시·요지 글을 줌 | 115 쟁점 극성 | `holding_polarity`(그리고 이 판에서 내지 않는 「주문 결론」) |
| (다) | **답이 조 번호**이고 질문이 **그 조 자신의 제목이나 본문 내용**을 줌(보기 유무 무관) | 법령 조문 번호 | (이 판에서 내지 않는 「본문 속 「법」 제N조 인용 빈칸」) |

- **판정 과제 꼴이 아닌 것**(기준 셋 모두에 안 맞음): 답이 조 번호여도 질문이 **다른 조**(준용하는 쪽)나 판례 쟁점을 주는 꼴(`cross_ref`·`cited_article` — 대상 조의 제목·내용을 주지 않음) · 「참/거짓」 한 진술 꼴(보기를 주지 않음 — qagen `truefalse` 를 판정 과제 꼴로 세지 않은 mix 꼴 대응표(§21.2 ①, 장부 D2-0528 「함께 기록」)와 같은 판정).
- 기준을 바꾸면 계약 판 올림 + mix 사본 표(`docs/tools/mix.md` §23 ③)도 같은 커밋. 「원천 지식」 자체(같은 법령 원문을 학습함)는 판정 과제 꼴 여부와 무관 — 원문은 이미 CPT 에 있다(D2-0125).
- **이 판에서 일부러 내지 않는 판정 과제 꼴**: 주문 결론(판례 `### 주문` — 기준 (나)) · 본문 속 법령 인용 빈칸(기준 (다)). 판정 과제 꼴은 0.15 에 묶여 공급을 늘려도 상한 계산에 도움이 없고(§19.8), 평가 문항과 닮은 학습만 늘린다. 〔2026-11-24 사람 결정 D2-0679 — 객관식 몫을 늘리기로 함(목적 = 헷갈리는 지식 구별, 오답은 같은 법령·같은 종류): 상한을 올리고(③) 4지 새 꼴 셋을 냄(① — §19.15). 주문 결론·본문 속 인용 빈칸은 여전히 내지 않음〕

### 19.3 산출 타입 `cpt_qa_jsonl`(types.toml 제안 — 구현 회차 7 에서 test-engineer 와 함께 옮김. record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

```toml
[types.cpt_qa_jsonl]
status = "v1-draft"   # 생산자 trainset cpt 계약 판 2(docs/tools/trainset.md §19)
provenance_class = "derived"
summary = "원문 바로 뒤에 붙이는 CPT 규칙 문답 — 정답은 원천 칸·문서 구조·원문 문자열, 붙일 조각과 꼴 표지를 레코드가 가짐. 지시학습 대화가 아님(training_jsonl 의 자식이 아님)"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, qa{form, question, answer, options?, key?, evidence{text, start, end}, target?{start, end}}, flags{judged_task_like, structural_2hop, model_generated}, attach{doc_id, chunk_id, chunk_sha256, at}, meta{source, source_doc_id, unit_key, group_id, split, rule_version, exposure_key, fact_key, qa{question, answer, title?}}}"
# qa.form = 생산자 계약의 꼴 id(닫힌 목록은 생산자 도구 상수 — 타입 사전에 두지 않음). options = 보기 목록(보기 꼴만), key = 보기 안 정답 자리. 그 밖 꼴은 키 없음.
# evidence = 정답의 근거 원문 — text 는 정제 문서 학습 쪽 보기 글의 [start, end) 코드포인트 구간과 바이트 같음(NFC). 문장 단위 꼴은 근거 = 그 문장 하나.
# target = evidence 안에서 정답·바꾼 자리가 되는 구간(문서 좌표 — 빈칸·참거짓 꼴만). id 의 자리 열쇠에 들어감.
# attach.at = evidence.end(그 자리를 담은 조각 = chunk_id). 붙이는 순서·양·렌더는 소비자 몫.
# flags = 생산자 꼴 표의 칸 그대로(꼴마다 고정). model_generated 는 언제나 false.
# id = "cpt:<form>:<source_doc_id>:<unit_key 또는 ''>:<자리 열쇠>" — 자리 열쇠 = evidence.start·end·(target 이 있으면) target.start·end·(진술 판이 있으면) t|f 에서 파생(순번 없음).
# exposure_key = "<source_doc_id>#<unit_key 또는 ''>"(sft_jsonl 과 같은 문법). fact_key = "<source_doc_id>|" + norm-1(사실 문자열) — 사실 문자열 = 진술 판이 있는 꼴은 evidence.text, 그 밖은 answer.
# meta.qa = 차단목록 파생 층 열쇠(question·question_answer·title_answer)를 다시 짓는 재료. title = 단위 제목이 있는 꼴의 제목(제목 열쇠의 정답 자리 = unit_key).
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "cptqa.fields"]   # flags 세 칸이 불리언·model_generated = false, options·key 짝, evidence·target 구간이 비지 않고 target ⊆ evidence, attach.at = evidence.end
requires = ["split.no_registered_units", "record.lineage", "split.no_registered_docs", "split.no_blocklist_hit",   # sft_jsonl 과 같은 뜻(기록 단위 요구 없음 — QA 기록을 쓰지 않음)
            "cptqa.attach_lineage",       # 소비자: attach.chunk_id 가 parent source_chunks 의 레코드, chunk_sha256 이 같고, 그 조각이 근거 마지막 글자(at − 1)를 담음 — 판정 start < at ≤ end(문서 끝에서 끝나는 근거도 붙고, 조각 끝에서 끝나는 근거가 다음 조각에 붙지 않음 — trainset.md §19 ★1·mix.md §29.2 ③)
            "cptqa.evidence_in_parent"]   # 소비자: evidence.text 가 parent 정제 문서 글의 [start, end) 와 같음(구간 대조만 — 정답 다시 짓기는 생산자 고유 사후 검사)
```

- **어휘·이름**〔감사 GE186·GE189〕: 꼴 id 닫힌 목록(`CPT_FORMS_V1`)은 타입 사전에 두지 않고 생산자 도구 상수와 mix 사본 표에만 둔다 — 타입 사전은 분야 어휘 오라클(`test_domain_vocab`)이 훑고, `form` 이라는 닫힌 목록 이름은 `sft_jsonl.enums.form` 과 겹친다(같은 이름 다른 목록은 spine 이 거부). 꼴 id 검사는 생산자 사후 검사 `trainset.cpt_flags` 와 mix 의 사본 표 대조가 맡는다.
- `training_jsonl` 과 따로 둔 이유: 그 자식이면 spine 의 타입 호환(`is_a`)으로 동결 mix `cpt` 의 `derived`·qagen `covered` 에 들어가고, 지시학습 쪽 검사(`messages.roles`)를 상속해야 한다(§1.3 ④). 이 타입에는 `messages` 가 없다 — 평문 렌더는 mix 몫(D2-0052).

### 19.4 꼴 표 — 원천별 비판정 꼴과 정답 결정 규칙(계약 상수 `CPT_FORMS_V1`, 규칙 판 `cpt-rule-1`)

> 〔2026-11-24 사람 결정 D2-0679 ① — 구현 §19.15〕 판정 과제 꼴 (가)(보기 중 고르기)인 **4지 새 꼴 셋**을 아래 표에 더함 — `value_choice`(법령·행정규칙·구조 적은 원천) · `cited_article_choice`·`charge_choice`(판례). 새 꼴 레코드의 규칙 판은 `cpt-rule-2`(옛 꼴은 `cpt-rule-1` 그대로). 오답 셋·정답 자리·버림 규칙의 정본은 §19.15 표(여기는 요약). 레시피는 옛 꼴 목록(config `trainset.cpt.forms`)과 다른 키(`trainset.cpt.choice_forms`)로 **새 run** 에서 켬 — 끝난 cpt run 의 산출을 바꾸지 않음.

공통 — **이름**: 질문 머리에 단위의 이름을 넣는다. 법령 = `metadata.src.법령명_한글`, 행정규칙 = `metadata.src.행정규칙명`(㉠ 승인 정제 산출의 칸 이름), 판례 = 질문에 판시사항 글을 그대로 줌(사건 이름을 묻는 꼴 P3 은 답이 이름), 그 밖 문서(매뉴얼·교재·학술지·논문·행정규칙 첨부) = 문서 첫 `# ` 머리줄(정제 렌더가 문서 제목에 쓰는 자리 — 구조), 없으면 근거 문장 앞 가장 가까운 머리줄, 둘 다 없으면 그 문서의 꼴을 내지 않음(`dropped.no_title`). **AI Hub 판결류**(형사·행정·019·115)〔2026-11-19 사람 결정 D2-0536 ② — 회차 9 문안, contract-designer 검토 요청〕 = **문서 안 사건명 칸만** — 첫 `# ` 머리줄은 이 원천들에서 「판례 316312」·「법령 009374」·「[사건번호]」 같은 번호라 이름으로 쓰지 않고, 머리줄 대체(가까운 앞 머리줄 — 「판례내용」·「이유」 같은 절 이름)도 쓰지 않음: 115 = `metadata.src.사건명`(원천 칸 그대로) · 019 = 판결문 머리의 사건명 칸(법원·선고일·사건번호 줄 바로 앞 줄이 사건명 칸의 시작일 때 그 줄, 아니면 「<사건명> (판례, <사건번호>)」 줄의 이름(「...」 로 잘렸으면 다음 차례), 아니면 「사 건 [⏎] <사건번호> <사건명>」, 아니면 「<사건명>, 미간행|각공…」 — 사건번호 = `metadata.src.file_stem`) · 형사·행정 결정례(헌법재판소) = 「## 전문」 머리의 「사 건 <헌재 사건번호> <사건명>」 줄(같은 줄 뒤 「청 구 인 …」 당사자 칸은 뗌) 또는 「<사건명> ⏎ (전원재판부 …」 의 첫 줄 · 형사·행정의 판례·법령·해석례 = 문서 안에 사건명·법령명 칸이 없음(㉠ 승인 정제 산출 — `metadata.src` 는 일련번호·MST 뿐, 본문에도 없음) → `dropped.no_title`. 본문에서 뽑은 이름은 한글이 있고 50 자 이하일 때만(원천 칸 사건명은 길이 상한 없음). 정답·근거는 바뀌지 않음(이름은 질문 머리뿐). **조 읽기**는 derive §3.1 의 헤딩 정규식·적격 판정을 사본으로(T9 와 같은 `article-1`). **수치**는 `<숫자>[ ]<단위>`(단위 = 일·개월·년·시간·분·주·명·회·배·세·원·퍼센트·%·m·km·㎡·kg·톤 — 닫힌 목록), 앞이 `제`·뒤가 `조·항·호·목` 이면 수치가 아님(조문 번호), `<네 자리 연도>년`·날짜 꼴(`YYYY. M. D.`)도 아님. **문장**은 마침표·줄바꿈으로 자른 한 문장(표 칸 `|` 이 든 줄은 문장이 아님 — 표는 이 판에서 쓰지 않음).

**법령·행정규칙(조 구조 `## 제N조(제목)` — 원천 `law`·`admrul`)** — `unit_key` = 조 열쇠

| 꼴 id | 질문 → 답(예) | 정답이 오는 곳 · 규칙 | 판정 | 2-hop |
|---|---|---|---|---|
| `article_title` | 「재외국민등록법」 제4조의 제목은? → 등록 기간 | 조 헤딩 괄호. 적격 = derive 적격 ①~⑤(⑥ 「적격 조 4 개 이상」은 보기 꼴에만) | 아니오 | |
| `definition` | 「우체국예금·보험에 관한 법률」에서 「예금통장」의 뜻은? → 우체국예금의 예입과 지급 사실을 증명하기 위하여 체신관서에서 발행하는 통장 | 조 본문의 `"X"란 …(을|를) 말한다`(따옴표 「"」·「“”」). 답 = 정의 구절(「말한다」 앞까지). 같은 문서에 X 정의가 둘 이상이면 버림 | 아니오 | |
| `definition_reverse` | 같은 법에서 「…발행하는 통장」을 무엇이라 하나? → 예금통장 | 위 짝. 같은 문서 안에서 그 정의 구절이 하나일 때만 | 아니오 | |
| `value_cloze` | 「재외국민등록법」 제4조: 등록대상자는 … 정한 날부터 ( ) 이내에 등록공관에 등록하여야 한다 → 90일 | **경계어가 붙은 수치**(`<수치> (이내|이상|이하|초과|미만|까지)`)가 든 조 본문 문장. 근거 = 그 문장 하나, `target` = 수치+단위 자리. 빈칸 = 수치+단위, 경계어는 남김. 한 조에서 둘 이상이면 자리 열쇠 해시 순 앞 둘(한 문장에 수치가 둘이면 `target` 이 달라 id 가 갈림 〔GE191〕) | 아니오 | |
| `value_truefalse` | 「재외국민등록법」 제4조에 따르면 「… 정한 날부터 30일 이내에 …」. 맞습니까? → 거짓 / 근거 = 원래 문장 | 같은 문장. 진술 판은 `sha256("tf:<seed>:<자리 열쇠>")` 의 짝홀로 참·거짓 1:1. 거짓 = **한 곳만** 바꿈 — 경계어 짝(이내↔이상 · 이하↔초과 · 미만↔이상) 또는 수치 바꿈 표(같은 단위의 다른 값 — 같은 조·같은 문서에 나오는 다른 수치를 먼저, 없으면 ×2·÷2 반올림; 바꾼 값이 같은 조 본문에 이미 있으면 그 진술은 버림) | 아니오 | |
| `proviso` | 「…법」 제2조의 단서가 정한 예외는? → 법령에 의한 한시적 국가사업 등을 위하여 … 국무총리의 승인을 얻어 조정할 수 있다 | 조 본문 `다만,` 뒤 그 문장 끝까지(10~300자) | 아니오 | |
| `list_items` | 「재외국민등록법」 제9조의3 각 호의 말소 사유는? → 귀국신고를 한 경우 · … | `다음 각 호` 를 담은 문장 뒤 호 목록 2~8 개, 호마다 ≤ 60자, 목록이 한 조각 안에서 닫힘(조각 경계를 넘으면 버림 — 목록이 빠짐) | 아니오 | |
| `cross_ref` | 「…법」 제17조가 촉탁인 확인에 관하여 준용하는 조는? → 같은 법 제13조 | `(제N조[의M][제K항]) … (을|를) 준용한다` 문자열. 질문에 대상 조의 제목·내용을 넣지 않음(판정 기준 (다) 밖) | 아니오 | |
| `cross_ref_title` | 「…법」 제17조가 준용하는 조의 제목은? → 촉탁인의 확인(제13조) | 위 대상이 **같은 문서 안에 하나** 있고 제목이 있을 때(다른 법령 대상은 이 판 밖 — 「같은 법」 생략·개정 조 해소 위험) | 아니오 | **예** |
| `article_number` | 「…법」에서 「등록 기간」을 정한 조문은? A~D → 제4조 | derive §3.1 의 문항 규칙 그대로(T9 와 같은 사본 — 오답·섞기·`answer_in_prompt`·B1′) | **예** (가)·(다) | |
| `value_choice` 〔D2-0679 ①〕 | `value_cloze` 의 빈칸 문장 + 보기 넷 → 수치+단위 | 정답 = `value_cloze` 와 같은 자리. 오답 셋 = **같은 법령(문서) 안** 같은 단위·자릿수의 다른 수치(해시 순) — 근거 범위(그 조 본문)에 이미 있는 값·지어낸 값(×2·÷2)은 쓰지 않음. 정답 자리 = `sha256("pos:<seed>:<레코드 id>")` mod 4(§19.15) | **예** (가) | |

**판례(원천 `precedent` — `## 판시사항`·`## 판결요지` 와 `metadata.src` 칸)** — `unit_key` = `판시사항#k`(극성) 또는 null(문서 전체)

| 꼴 id | 질문 → 답(예) | 정답이 오는 곳 · 규칙 | 판정 | 
|---|---|---|---|
| `cited_article` | 다음 판시사항의 참조조문은? 「노조활동을 구실로 … 징계해고처분의 당부」 → 근로기준법 제27조 | `src.참조조문` 그대로(조문이 1~3 개일 때만 — `제\d+조` 셈), 질문 = 판시사항 첫 항목(극성 표지 뗌) | 아니오 |
| `cited_article_truefalse` | 다음 판시사항 사건의 참조조문은 「근로기준법 제23조」이다. 맞습니까? → 거짓 / 근거 = 참조조문 칸 | 같은 칸, 참·거짓 1:1(해시 짝홀). 거짓 = 같은 법령 이름의 **다른 조**로 한 곳만 바꿈 — 그 조가 `statute` 의 같은 법령 문서에 실제로 있을 때만(없거나 `statute` 가 없으면 그 진술은 버림), 「구 …법」 표기는 거짓을 짓지 않음 | 아니오 |
| `case_name` | 다음 판시사항이 다룬 사건의 사건명은? → 부당노동행위구제재심판정취소 | `src.사건명`(청구·죄명 이름 — 사건번호·당사자는 묻지 않음) | 아니오 |
| `proviso` · `definition` | (법령 꼴과 같은 틀, 근거 = 판결요지) | `## 판결요지` 구간 안의 `다만,` 문장 · `X(이)라 함은|X(이)란 … (말한다|의미한다|뜻한다)` 문장 | 아니오 |
| `holding_polarity` | derive §3.2 문항 그대로(T7 사본) | 판시사항 극성 표지 | **예** (가)·(나) |
| `cited_article_choice` 〔D2-0679 ①〕 | `cited_article` 의 물음 + 보기 넷 → 참조조문 칸 그대로 | 오답 = 참조조문의 조 언급 한 자리만 `statute` 의 같은 법령 문서에서 가까운 다른 조로 바꾼 글(정답 번호 순위를 먼저 정함 — 「가운데 번호」 지름길 막음, §19.15). 판시사항이 바꿀 조를 말하면 다른 언급을 바꾸거나 `answer_in_prompt` | **예** (가) |
| `charge_choice` 〔D2-0679 ①〕 | 판결요지 한 문장의 「<죄명>죄」 빈칸 + 보기 넷 → 죄명 | 죄명 풀 = 이 원천 형사 판례 사건명 칸에서 갈라 문서 5 개 이상·글에도 「<죄명>죄」 로 나온 것. 오답 = 사건명 출현 빈도 로그 차가 가까운 죄명(「가장 흔한 죄명」 지름길 막음, §19.15). 부분 문자열 관계·근거 문장에 있는 죄명은 뺌 | **예** (가) |

**구조 필드가 적은 원천(매뉴얼·교재·수사 교재·학술지·논문·행정규칙 첨부(hwp)·AI Hub 판결류)** — `unit_key` = null, 단위 = 근거 문장

| 꼴 id | 규칙 | 판정 |
|---|---|---|
| `definition`·`definition_reverse` | `X(이)란|X(이)라 함은|X(이)라고 함은 … (말한다|의미한다|뜻한다|일컫는다)` 한 문장. X = 따옴표(「“”‘’「」"'」) 안 글이 있으면 그 글, 없으면 조사 앞 명사구(≤ 15자·띄어쓰기 ≤ 2) — 못 뽑으면 버림(`dropped.no_term`). 역방향은 같은 문서 안 그 정의 구절이 하나일 때만 | 아니오 |
| `value_cloze`·`value_truefalse` | 법령과 같은 규칙에 더해 **규범 문장만**: 그 문장에 `하여야|할 수 있|하여서는|아니 된다|한다\.` 중 하나가 있어야 함(통계·조사 결과 문장을 빼는 구조 규칙 — 「응답자의 …% 이상」 꼴을 막음). **AI Hub 판결류는 이 둘을 내지 않음**(사건 고유 날짜·금액 — D2-0464 ②) | 아니오 |
| `proviso` | 법령과 같음 | 아니오 |
| `list_items` | 머리 문장이 `다음과 같다|다음 각 호|다음 각 목|다음 사항` 이거나 `:` 로 끝나고 바로 뒤 줄들이 목록 표지(`- `·`1.`·`①`·`가.`·`(1)`)로 2~8 개, 항목마다 ≤ 80자, 한 조각 안 | 아니오 |
| `gloss` | `<한글 용어 2~15자>(<로마자 약어 2~10자 — 대문자로 시작>)` — 질문 「「X」의 영문 약어는?」 → 약어(같은 문서에 같은 용어의 다른 약어가 있으면 버림) | 아니오 |
| `value_choice` 〔D2-0679 ① — 코드만, 레시피가 켜지 않음〕 | 법령과 같은 규칙(오답 = 같은 문서 안 다른 수치 · 근거 = 그 문장) + 위 규범 문장 조건. AI Hub 판결류는 내지 않음. 결정 글자(「같은 법령 안 다른 숫자」) 밖이라 배선하지 않음(D2-0683) | **예** (가) |

- **D2-0213 유형과의 대응**〔GE198〕(mix §19.4.1 ⑧ 이 요구하는 「D2-0213 의 유형」 칸 — 사본 표에도 같은 칸): `article_title`·`definition`·`definition_reverse` = 조문↔제목·용어↔정의(양방향 짝) · `value_cloze` = 수치 빈칸 · `value_truefalse` = 수치·경계어·양태 참거짓 · `proviso` = 「다만」 예외(법령) · `cross_ref` = 준용·위임 관계 · `cross_ref_title` = 구조 2-hop(준용 대상) · `article_number` = 조문 번호 · `holding_polarity` = 판시사항 극성 · `cited_article`·`cited_article_truefalse` = 참조조문 · 매뉴얼·교재의 `value_*` = 수치·주체/빈칸/참거짓 · 매뉴얼·교재의 `list_items` = 요건 나열. `value_choice`·`cited_article_choice`·`charge_choice` = 객관식(〔2026-11-24 D2-0679 ①〕 — 아래 「내지 않는 유형」의 객관식을 이 셋으로 냄). **D2-0213 시작 세트 밖**: `case_name`·`gloss`(모든 원천) · 법령의 `list_items` · 판례·매뉴얼·교재·학술지·논문·판결류의 `definition`·`proviso` · 논문·학술지·판결류의 `list_items`. 모두 정답이 원천 문자열로 정해지는 비판정 꼴이라 D2-0213 의 원칙(정답은 원문·오답은 코드) 안이지만, **어떤 꼴을 낼지는 사람 결정 D2-0528 ① 이 정하지 않았으므로 → Q2-184**(셈 단위 — 「양방향 짝」 한 유형을 꼴 id 둘로 세어 한 꼴 상한 둘을 쓰는 것 — 도 함께). 결정 전 구현 회차 7 은 시작 세트 안 꼴만 켜고(config `trainset.cpt.forms` 로), 밖 꼴은 코드만 둔다.
- **이 판에서 내지 않는 D2-0213 유형**(이유): ~~객관식(법령·판례·매뉴얼 — 보기 꼴은 판정 과제 꼴 (가) 이고 오답 규칙이 조문 번호 4지 밖에 정해진 적 없음)~~ 〔2026-11-24 D2-0679 ① — 법령·행정규칙 수치 4지·판례 참조조문·죄명 4지를 냄(§19.15). 매뉴얼 등 구조 적은 원천의 4지는 코드만〕 · 주문 결론(판정 과제 꼴 (나)) · 위임 시행령 조(X2 — 시행령 쪽 「법 제N조제M항에 따른」 해소가 다른 문서라 이 원천 하나 run 의 입력 밖) · 정의 조 연결(X3 — 정의어의 다른 뜻 위험, 파일럿 뒤) · 판단 부분 구절 질문(모델 생성 꼴 — qagen 몫) · 절차 순서(사람이 뺌, D2-0213).
- **같은 사실 여러 꼴**(D2-0464 ②): 정의 정방향·역방향, 수치 빈칸·참거짓, 참조조문·그 참거짓은 같은 사실의 다른 꼴이다. mix 의 「같은 사실 열쇠」(`fact_key`)는 **생성 문답을 버리는 데만** 쓰이고 규칙 꼴끼리는 지우지 않는다(같은 등장에 같은 사실 두 꼴이 붙는 것은 mix 의 고르기 순서가 정함 — 그 몫은 measure 로 봄).

### 19.5 정답 규칙의 경계 — 버리는 것(손실 장부 `dropped.<이름>`)

`no_title`(질문에 넣을 이름 없음) · `no_term` · `ambiguous`(정의·약어·역방향 정답이 문서 안에서 하나로 안 정해짐) · `answer_in_prompt`(정답 문자열이 질문에 그대로 — 모든 꼴) · `list_open`(목록이 조각 경계를 넘음) · `tf_collision`(바꾼 거짓 값이 근거 글에 이미 있음) · `tf_no_target`(같은 법령 다른 조를 실제 법령에서 못 찾음) · `table_line`(표 칸 줄) · `no_chunk`(근거 끝자리를 담은 조각이 없음 — 조각 산출이 그 문서를 덜 덮음) · `too_long`(정답 > 300자 — 목록은 항목 합 · 죄명 4지는 문장 > 300자) · `per_unit_cap`(아래).

〔2026-11-24 사람 결정 D2-0679 ① — 4지 새 꼴, 구현 §19.15〕 새 꼴만의 사유 넷(새 꼴을 내는 run 의 장부에만 칸이 생김 — 옛 꼴만 내는 run 의 장부는 바이트 그대로): `too_few_options`(같은 법령·같은 종류에서 오답 셋을 못 채움 — 무작위·지어낸 값으로 채우지 않음) · `multi_charge`(죄명 4지 — 빈칸 밖에 다른 「…죄」 낱말이 있음, 범주 낱말 「…범죄」·친고죄·반의사불벌죄는 셈 밖) · `negated`(죄명 4지 — 죄명 뒤 술어가 부정이거나 원심 판단을 뒤집는 문장) · `split_number`(수치 4지 — 값이 복합 숫자의 뒷조각 「1천( )」). 기존 이름 `tf_no_target`(참조조문 4지 — 같은 법령 문서를 못 찾음)·`answer_in_prompt` 도 새 꼴에 씀.

- **단위당 상한**(설계 범위 — 계약 상수, 사람 값 아님): 한 조(법령)·한 문서(판례)·한 문장(그 밖)에서 같은 꼴은 **2 개까지**(자리 열쇠 해시 순 앞) — 한 조에 수치가 열 개 있어도 한 꼴이 그 조 문답을 다 차지하지 않게. 값을 바꾸면 계약 판 올림.

### 19.6 경계 — 판 1 의 B1~B7 재사용

| # | `cpt` 에서의 적용 | 다른 점 |
|---|---|---|
| B1 ① 문서 단위 | 항목 열쇠 빈 단위의 문서에서 나온 문답 전부 | 같음 |
| B1 ② 조 단위 | 보존 조(`unit_key`)에서 나온 법령 꼴 전부 · **`cross_ref`·`cross_ref_title` 은 준용하는 조와 대상 조 둘 중 하나라도 보존이면** 뺌(대상 조의 제목이 답 — 2-hop 이 보존 조를 드러냄) | 대상 조 대조가 더해짐 |
| B1′ 오답 보기 | `article_number` 만(T9 와 같은 사본 · 같은 씨앗 상수 `B1P_SEED = 0`) · 그 밖 꼴은 보존 조의 **오답 보기로 쓰인 조**에서도 내지 않음(소거 단서 — derive §3.1 과 같은 이유: 학습이 오답 셋을 다 가르치면 남은 하나로 맞힘) | 비판정 꼴까지 넓힘 |
| B2 v0.1 | 같음 | |
| B3 차단목록 | `meta.qa` 의 질문·질문+정답·**제목+정답**(법령 꼴은 `title` = 조 제목, 정답 자리에 조 열쇠 `article` — 꼴과 무관하게 같은 (제목, 조) 짝 열쇠를 지어 대조: 평행 법령 차단, mix 판 2 §13.1) | 제목 열쇠를 꼴 무관으로 |
| B4 근접 | 대조 글 = 질문(+보기) — 정답·근거는 넣지 않음. T9 완화(D2-0505 ④·D2-0510 ③)는 `article_number` 에만 | 같음 |
| B5 표시 겹 | 근거 구간 `[start, end)` 가 학습 뷰에서 지운 구간에 걸치면 뺌. **QA 기록 표시는 없음**(QA 기록을 쓰지 않음). 중복 표시만으로 빠진 문서는 B5 로 보지 않고 다시 넣는 예외(D2-0505 ⑥)는 **없음** — CPT 는 대표 문서에만 붙음(빠진 문서에는 붙일 원문이 학습에 없음) | 예외 없음 |
| B6 원천 용도 | 원천 행의 용도에 `cpt` 학습이 없으면 시작 전 거부(`source_not_allowed`) | |
| B7 생성 갈래 차단목록 | 같음 | |

- 사후 검사(postcheck — 타입의 checks·requires 이름을 **그대로 모두** 담음, 계약 시험 `toolspec` 규칙 〔GE187〕): `layout.records_shards`·`jsonl.parse_utf8`·`record.required_fields`·`record.id_unique`·`record.order_by_id`·`text.nfc`·`cptqa.fields` · `split.no_registered_units`·`split.no_registered_docs`·`split.no_blocklist_hit`·`record.lineage`(독립 재셈) · `cptqa.attach_lineage`·`cptqa.evidence_in_parent` · 도구 고유 `trainset.near_recheck`(전수)·`trainset.marks_recheck`·`trainset.ledger_closure`·`trainset.no_absolute_paths`(build 와 같음) · 새 `trainset.cpt_rederive`(모든 레코드의 정답·근거·`target` 을 꼴 규칙으로 정제 문서에서 다시 지어 같음 — 꼴 규칙 사본을 소비자에 두지 않으려고 생산자 고유로만 〔GE190〕) · 새 `trainset.cpt_flags`(꼴 id ∈ `CPT_FORMS_V1`, 표지가 꼴 표와 같음).

### 19.7 꼴별 기대 수 — 실측(㉠ 2026-11-18 이 회차)

재는 법: 승인 정제 산출(`output/prep/<이름>/<승인 id>` — 아래 표)을 읽기만, 스크립트는 작업 디렉터리 밖 `/tmp/cptqa/`·`python3 -I`. 제외 표시 문서·`doc_role ≠ corpus` 문서는 뺌. **보존 목록·차단목록·근접·표시 겹은 적용하지 않은 후보 수**(상한 쪽) — 실제 수는 표본 run 의 measure 로 다시 잼(§19.12 회차 7 끝 조건). 정규식은 위 규칙의 근사(조각 안 닫힘·단위당 상한·이름 없음·용어 못 뽑음은 세지 않음).

| 원천(승인 판) | 문서 | 꼴별 후보 수 |
|---|---|---|
| 법령 `law-clean/5d7fc3014a2d` | 22,338(조 193,398) | 제목 174,166 · 정의 30,551(역방향 같은 수 상한) · 경계어 수치(빈칸·참거짓 재료) 58,648 · 단서 43,224 · 각 호 목록 17,809 · 준용 8,798(같은 문서 안 제목 있는 대상 7,293 — 2-hop) · 조문 번호(판정) ≈ 제목 수 |
| 행정규칙 `admrul-clean/ea10b932f22e` | 61,875(조 312,433) | 제목 271,728 · 정의 38,019 · 경계어 수치 76,595 · 단서 64,366 · 각 호 1,352 · 준용 5,029(2-hop 4,504) |
| 행정규칙 첨부 `admrul-hwp-md-clean/1579b4eacc61`(원천 `admrul` — 같은 갈래) | 122,931 | 정의 7,630 · 경계어 수치 497,244 · 단서 162,816 · 목록 45,805 · 약어 71,355 |
| 판례 `precedent-clean/202ba460530d` | 120,735(판시사항 있음 74,077) | 참조조문(1~3 조) 45,504 · 사건명 74,070 · 판결요지 단서 3,601 · 판결요지 정의 823 · 극성 항목(판정) 40,305 · (참고: 주문 결론 109,224 — 판정 과제 꼴이라 내지 않음, 사건 종류 칸 120,733) |
| 경찰 매뉴얼 `police-manual-md-clean/bcda124b72fa` | 1,283 | 정의 553 · 경계어 수치 19,623 · 단서 8,788 · 목록 2,015 · 약어 2,583 |
| 경찰 교재 `police-textbook-md-clean/4489cb67d533` | 24 | 정의 314 · 경계어 수치 1,891 · 단서 817 · 목록 162 · 약어 910 |
| 수사 교재 `police-investigation-textbook-md-clean/f03dd6cb9f09` | 2 | 정의 1 · 경계어 수치 37 · 단서 38 · 목록 10 · 약어 1 |
| 죄명 예규 `police-offense-directive-md-clean/0ad1ded55605` | 8 | 경계어 수치 8 · 단서 2 · 나머지 0 |
| 경찰 학술지 `police-journal-md-clean/6f8844bdf8de` | 56 | 정의 233 · 경계어 수치 12,816 · 단서 2,635 · 목록 82 · 약어 1,440 |
| 논문 `kci-md-clean/cb05bb12ea1e` | 23,121 | 정의 9,962 · 경계어 수치 134,484 · 단서 48,124 · 목록 782 · 약어 54,948 |
| AI Hub 형사 `aihub-criminal-clean/51649befdd65` | 45,881 | 정의 773 · 단서 44,347 · 목록 6,633 · 약어 2,117 (수치 꼴은 판결류에서 내지 않음 — 참고: 경계어 수치 44,704) |
| AI Hub 행정 `aihub-admin-clean/b76a9c9b0334` | 41,991 | 정의 2,309 · 단서 59,784 · 목록 23,389 · 약어 3,067 |
| AI Hub 019 `aihub-019-clean/1348dd71beb3` | 8,758 | 정의 398 · 단서 7,328 · 목록 434 · 약어 1,004 |
| AI Hub 115 `aihub-115-clean/b98d47481e58` | 91,405 | 정의 3,239 · 단서 27,711 · 목록 952 · 약어 4,441 |

- **구현 회차 7 실측**(㉠ 2026-11-18 — 규칙·단위당 상한·경계 B1~B7·조각 잇기를 모두 적용한 뒤 남은 레코드, 건조 실행 — 꼴별 표·빠진 이름은 §18.9): 법령 전체 **452,024**(제목 145,932 · 정의 3,406 · 역방향 3,132 · 수치 빈칸 40,290 · 참거짓 40,869 · 단서 32,803 · 각 호 42,429 · 준용 1,915 · 2-hop 1,935 · 조문 번호 139,313) · 행정규칙 본문 전체 **574,826**(제목 222,350 · 정의 10,481 · 역방향 9,383 · 빈칸 47,962 · 참거짓 49,178 · 단서 44,381 · **각 호 0**(렌더가 호를 문장에 붙여 씀) · 준용 1,158 · 2-hop 1,163 · 조문 번호 188,770). 위 표의 후보 수와 다른 까닭: 정의 용어가 위임 문구(법령 정의 후보의 56%) · 단위당 상한 2(정의 조·수치 많은 조) · 각 호가 60 자 넘음 · 보존 조와 그 오답 보기 조 · 근접.
- **표본으로 본 질**(개발 때 에이전트가 읽은 것 — 도구 시험 기준으로만, 파이프라인 입력 아님 — D2-0021): 법령의 제목·정의·경계어 수치·각 호·준용 대상은 읽은 예가 모두 규칙대로였다. 매뉴얼·교재·학술지·논문은 ① 정의 문장의 용어 자리에 앞말이 붙음(「이에 따라 정의하자면 강력범죄」 — 용어 뽑기 규칙이 필요한 이유) ② 경계어 수치의 상당수가 통계·연혁 문장(「검거율 97% 이상」 — 규범 문장 규칙이 필요한 이유)·표 칸 ③ 매뉴얼 목록은 규정 인용(「다음 각 호」)과 실무 체크리스트가 섞임. 그래서 아래 계산은 이 원천들에 **어림 할인**(정의 0.6·역방향 0.5·수치 0.5·단서·목록 0.7·약어 0.6, 법령 쪽 0.8~1.0)을 곱한다 — 할인값은 이 회차의 판단이고 회차 7 표본의 실제 남은 비율로 바꾼다.
- **구현 회차 8 실측**(㉠ 2026-11-18 — 원천 전체 건조 실행, 규칙·단위당 상한·경계·조각 잇기를 모두 적용한 뒤 남은 레코드. 위 표의 후보 수·할인은 이 실측으로 대체. 꼴별 빠진 이름은 §18.10):

  | 원천(정제 판 · 조각 판) | 문서 | 레코드 | 꼴별 kept |
  |---|---|---|---|
  | 판례 `precedent-clean/202ba460530d` · `precedent-chunks/28a9ab99f5b7` | 121,708 | **169,812** | 사건명 66,557 · 참조조문 40,840 · 참조조문 참거짓 34,470(참 17,544·거짓 16,926) · 판결요지 정의 592 · 판결요지 단서 161 · 극성(판정 과제 꼴) 27,192 |
  | 행정규칙 첨부 `admrul-hwp-md-clean/1579b4eacc61` · `admrul-hwp-md-chunks/3a3da434b823` | 127,999 | **2,264** | 수치 참거짓 1,222 · 빈칸 722 · 단서 121 · 정의 71 · 역방향 64 · 약어 40 · 목록 24 — **이름 없음**(머리줄 있는 문서 64 개뿐 — 정의 후보의 71%·단서 66%·수치 21~23% 가 `no_title`)·표 칸 줄이 대부분 |
  | 경찰 매뉴얼 `police-manual-md-clean/bcda124b72fa` · `police-manual-md-chunks/e32d83f78bae` | 1,283 | **13,657** | 수치 참거짓 4,309 · 빈칸 4,013 · 단서 2,526 · 정의 942 · 역방향 816 · 목록 554 · 약어 497 |
  | 경찰 교재 `police-textbook-md-clean/4489cb67d533` · `police-textbook-md-chunks/567d909194df` | 24 | **2,679** | 참거짓 714 · 빈칸 687 · 단서 418 · 약어 284 · 정의 268 · 역방향 232 · 목록 76 |
  | 수사 교재 `police-investigation-textbook-md-clean/f03dd6cb9f09` · `…-chunks/6e7f3bb26afb` | 2 | **111** | 빈칸 37 · 참거짓 34 · 단서 22 · 정의 6 · 역방향 6 · 목록 5 · 약어 1 |
  | 경찰 학술지 `police-journal-md-clean/6f8844bdf8de` · 조각 산출 없음(임시 루트에서 chunk split — 승인 조각 설정 max 2000·min 800 그대로) | 57 | **6,338** | 참거짓 2,607 · 빈칸 2,462 · 단서 665 · 약어 356 · 정의 115 · 역방향 102 · 목록 31 |
  | 죄명 예규 `police-offense-directive-md-clean/0ad1ded55605` · 조각 없음(임시 split) | 8 | **0** | 후보 0(죄명표 — 표·조 번호 나열뿐, 「다만」 은 쉼표 없이 괄호 안) |
  | 논문 `kci-md-clean/cb05bb12ea1e` · `kci-md-chunks/9f9cd4fcfd1d` | 23,121 | **74,569** | 참거짓 22,306 · 빈칸 20,753 · 약어 12,667 · 단서 12,176 · 정의 3,510 · 역방향 2,696 · 목록 461 |
  | AI Hub 형사 `aihub-criminal-clean/51649befdd65` · 조각 없음(임시 split) | 45,881 | **22,568** | 단서 12,100 · 정의 4,342 · 역방향 3,862 · 목록 1,324 · 약어 940 |
  | AI Hub 행정 `aihub-admin-clean/b76a9c9b0334` · 조각 없음(임시 split) | 41,991 | **55,776** | 단서 31,180 · 목록 8,361 · 정의 7,765 · 역방향 7,000 · 약어 1,470 |
  | AI Hub 019 `aihub-019-clean/1348dd71beb3` · 조각 없음(임시 split) | 8,759 | **710** | 약어 312 · 목록 139 · 정의 118 · 역방향 97 · 단서 44(PDF 줄바꿈 문서 — `line_wrapped`) |
  | AI Hub 115 `aihub-115-clean/b98d47481e58` · 조각 없음(임시 split) | 91,405 | **6,462** | 약어 1,847 · 단서 1,844 · 정의 1,389 · 역방향 1,151 · 목록 231 |

  - 법령·행정규칙 본문은 회차 7 실측(위 「구현 회차 7 실측」 — 규칙 그대로, 이 회차에 장부 이름 칸만 더해짐).
  - 문안 어림과 크게 다른 곳: 판례 판결요지 단서·정의(어림 3,601·823 → 161·592 — 어림은 「다만」 뒤 쉼표가 없는 것·판결요지 밖도 셈, 인용 조문 속 단서는 뺌) · 행정규칙 첨부(이름 규칙에 거의 다 걸림) · 구조 적은 원천의 수치 꼴(규범 문장 규칙이 매뉴얼 후보의 23%·논문 55% 를 뺌 — 통계·연혁·서술 문장) · 목록(머리 문장 바로 뒤 줄 목록만 — 논문 목록 후보의 88% 가 항목 2~8 밖) · AI Hub 판결류(어림 단서 4.4만~6만 → 형사 1.2만·행정 3.1만·019 44·115 0.2만 — 인용 조문 속 단서·잘린 줄·바탕 없음). 건조 실행 시간·메모리: 행정규칙 첨부 1,538 초·12.8 GB · 논문 913 초·12.2 GB · 판례 620 초·9.7 GB · 그 밖 63~513 초·7.3~10.2 GB(시작 전 검사 별도 34~213 초).

### 19.8 상한을 지킬 수 있나 — 갈래별 계산(문답 총량 대비)

**조건**(mix blend 의 덜어냄 규칙 — `docs/tools/mix.md` §19.4.1 ⑧·§21.2 ③: 상한을 넘은 꼴을 빼고, 상한 안에서만 다른 꼴로 다시 채움 — 지금 구현은 빼기만. 아래 조건은 다시 채움 여부와 무관하고, 다시 채움은 실현을 위쪽 값에 가깝게 할 뿐): 한 갈래에서 실제로 붙는 쓰임 T 는 「T ≤ Σ 꼴마다 min(그 꼴의 쓸 수 있는 쓰임, 상한 × T)」(판정 과제 꼴 합 ≤ 0.15T · 2-hop 합 ≤ 0.15T · 생성 합 ≤ 0.30T)을 만족하는 가장 큰 값이다. 공급이 넉넉한 꼴만 보면 **상한의 합이 1 이상이어야 T > 0** — 생성 문답이 없으면 **비판정 규칙 꼴이 넷 이상**(0.25 × 4 = 1), 판정 과제 꼴(0.15)과 생성(0.30)이 꽉 차도 **셋 이상**(0.75 + 0.15 + 0.30 ≥ 1)이 필요하다. 넷 미만이면 그 갈래는 **하나도 못 붙이고 blend 가 `share_unmet` 으로 멈춘다** — 지금(규칙 꼴이 판정 과제 꼴 둘뿐)이 그 상태.

**어림의 가정**(바꾸면 표가 바뀜 — 실제는 blend 의 `qa_per_1k` measure. 공급 전체를 두고 셈한 **위쪽 값** — mix 가 등장·조각 단위로 고른 뒤 덜어내므로 실제 붙는 양은 이보다 작거나 같다 〔GE202〕. 상한 값이 config `cpt.qa_type_caps` 에서 바뀌면 이 표를 다시 계산한다 〔GE203〕): 수요 = 원천 토큰(census `token-census.qwen3-5-9b-base/6847391d6eda` 의 `mix.tokens_by_source` ㉡) × 반복(config `cpt.epochs_max` — 법령·행정규칙 4·판례 2·논문·경찰 문서 1) × 붙는 글 1,000 토큰당 약 240 문답 토큰(config `cpt.instruction_mix_per_1k_source_tokens` 의 구간 값 200·400 을 감쇠 구간 20% 로 단순 평균 — 같은 config 주석은 붙는 글 기준 근사 「약 235」를 적음, 차이 2% 는 결론에 영향 없음) ÷ 문답 하나 50 토큰(**가정** — 회차 7 표본에서 잼). 쓰임 = 문항 × 반복 ≤ 3(config `cpt.instruction_mix_max_repeats`). 「생성 0.30 채움」은 그 갈래에 생성 문답이 상한만큼 **있다고 친** 위쪽 값(지금 승인된 생성 문답은 법령 재거름 496 건뿐 — mix.md §21.3 ㉠).

| 원천 갈래 | 토큰 × 반복 | 수요(쓰임) | 비판정 규칙 꼴 수 | 상한 합 | 규칙만 붙는 쓰임(수요 대비) | 생성 0.30 까지 채우면 |
|---|---|---|---|---|---|---|
| 법령 `law` | 7,320만 × 4 | 140.5만 | 8 | 2.30 | 106.7만 (76%) | 140.5만 (100%) |
| 행정규칙 `admrul`(첨부 포함 — 같은 꼴 id 는 합쳐 셈 〔GE192〕) | 5억 5,540만 × 4 | 1,066.4만 | 9 | 2.55 | 430.9만 (40%) | 628.1만 (59%) |
| 판례 `precedent` | 3억 1,600만 × 2 | 303.4만 | 5(큰 꼴 셋) | 1.40 | 10.6만 (3%) | 82.5만 (27%) |
| 판례 + 「사건 종류」 꼴(Q2-182 (나)) | 같음 | 303.4만 | 6 | 1.65 | 73.2만 (24%) | 128.3만 (42%) |
| 경찰 매뉴얼 | 1,450만 × 1 | 6.9만 | 7 | 1.75 | 4.3만 (62%) | 6.9만 (100%) |
| 경찰 교재 | 290만 × 1 | 1.4만 | 7 | 1.75 | 0.9만 (67%) | 1.4만 (100%) |
| 경찰 학술지 | 890만 × 1 | 4.3만 | 7 | 1.75 | 1.4만 (33%) | 4.3만 (100%) |
| 수사 교재 | 17만 × 1 | 약 800 | 7 | 1.75 | 약 100 (13%) | 약 300 (38%) |
| 죄명 예규 | 737 × 1 | 약 4 | **3** | **0.75** | **0 — 넷 미만** | 약 4 |
| 논문 `kci` | 2억 8,350만 × 1 | 136.1만 | 7 | 1.75 | 46.9만 (34%) | 91.1만 (67%) |
| AI Hub 형사 | 1억 1,480만 × 2 | 110.2만 | 5(큰 꼴 하나) | 1.25 | 1.0만 (1%) | 3.2만 (3%) |
| AI Hub 행정 | 1억 3,100만 × 2 | 125.7만 | 5(큰 꼴 둘) | 1.25 | 2.6만 (2%) | 6.6만 (5%) |
| AI Hub 019 | 4,150만 × 2 | 39.8만 | 5 | 1.25 | 0.4만 (1%) | 0.9만 (2%) |
| AI Hub 115 | 1억 8,550만 × 2 | 178.0만 | 5 | 1.25 | 2.5만 (1%) | 4.6만 (3%) |

**실측으로 다시 계산**(㉠ 2026-11-18 구현 회차 7·8 건조 실행의 꼴별 kept — 위 표는 문안 어림으로 남김. 식·수요·반복 ≤ 3·생성 0.30 가정은 위와 같음, 재는 스크립트 `/tmp/cpt8/mkrows.py` 의 식 = 회차 7 `caps.py` 와 같음. 상한 값 `cpt.qa_type_caps` 가 바뀌면 다시 계산):

| 원천 갈래 | 토큰 × 반복 | 수요(쓰임) | 실측 레코드 | 비판정 규칙 꼴(레코드 있음) | 규칙만 붙는 쓰임(수요 대비) | 생성 0.30 까지 채우면 | (문안 어림 — 규칙만) |
|---|---|---|---|---|---|---|---|
| 법령 `law` | 7,320만 × 4 | 140.5만 | 452,024 | 9 | 83.4만 (59.4%) | 140.5만 (100%) | 76% |
| 행정규칙 `admrul`(본문 574,826 + 첨부 2,264) | 5억 5,540만 × 4 | 1,066.4만 | 577,090 | 10 | 83.0만 (7.8%) | 166.0만 (15.6%) | 40% |
| 판례 `precedent` | 3억 1,600만 × 2 | 303.4만 | 169,812 | 5 | 2.3만 (0.7%) | 68.8만 (22.7%) | 3% |
| 경찰 매뉴얼 | 1,450만 × 1 | 6.9만 | 13,657 | 7 | 3.2만 (46.4%) | 5.9만 (84.8%) | 62% |
| 경찰 교재 | 290만 × 1 | 1.4만 | 2,679 | 7 | 7,668 (54.8%) | 1.1만 (82.0%) | 67% |
| 경찰 학술지 | 890만 × 1 | 4.3만 | 6,338 | 7 | 7,248 (16.9%) | 1.9만 (44.3%) | 33% |
| 수사 교재 | 17만 × 1 | 약 800 | 111 | 7 | 216 (27.0%) | 476 (59.5%) | 13% |
| 죄명 예규 | 737 × 1 | 약 4 | **0** | **0** | 0 | 0 | 0 |
| 논문 `kci` | 2억 8,350만 × 1 | 136.1만 | 74,569 | 7 | 18.9만 (13.9%) | 32.0만 (23.5%) | 34% |
| AI Hub 형사 | 1억 1,480만 × 2 | 110.2만 | 22,568 | 5 | 2.7만 (2.5%) | 7.0만 (6.3%) | 1% |
| AI Hub 행정 | 1억 3,100만 × 2 | 125.7만 | 55,776 | 5 | 9.7만 (7.7%) | 16.4만 (13.0%) | 2% |
| AI Hub 019 | 4,150만 × 2 | 39.8만 | 710 | 5 | 1,554 (0.4%) | 2,653 (0.7%) | 1% |
| AI Hub 115 | 1억 8,550만 × 2 | 178.0만 | 6,462 | 5 | 1.7만 (0.9%) | 2.8만 (1.6%) | 1% |

**읽는 법**
1. **상한은 모든 갈래에서 지킬 수 있다** — 이 판의 꼴로 비판정 규칙 꼴이 넷 이상인 갈래는 `share_unmet` 없이 붙는다. 넷 미만인 갈래(죄명 예규 — 문서 8 개)는 이 판의 문답을 blend 에 잇지 않는다(배선 규칙 — 잇지 않으면 그 갈래는 「문답 없음」이라 멈추지 않음).
2. **양은 갈래마다 크게 다르다** — 법령은 수요의 대부분, 행정규칙·논문·경찰 문서는 수요의 일부, **판례(대법원 판례 원천)와 AI Hub 판결류는 수요의 몇 % 에 그친다**. 판례는 판시사항·참조조문·사건명 말고는 원천 칸이 없고, 판결류는 칸이 거의 없어 단서·목록 정도만 규칙으로 고정된다. 이는 「상한을 지키면 붙는 양이 줄어드는 것」이지 상한 위반이 아니다 — mix 는 실현 양을 보고만 함(§21.2 ③).
3. 판례 갈래에서 상한의 합을 넉넉히 만드는 넷째 큰 꼴 후보는 `case_kind`(판시사항 → 사건 종류 민사·형사·일반행정·세무·특허·가사 — `src.사건종류명`)뿐인데 **배울 가치가 낮은 닫힌 분류**다. 넣으면 판례 규칙 문답이 수요의 약 3% → 약 24% 로 늘어난다(위 표 두 줄). 몫을 맞추려고 낮은 가치 꼴을 넣을지는 사람 결정 → **Q2-182**.
4. 구조 필드가 적은 원천에서 규칙 꼴이 「충분히」 나오는가 — 매뉴얼·교재는 수요의 약 2/3, 학술지·논문은 약 1/3, 판결류는 거의 0. 모자람을 메울 선택지 → **Q2-183**.
5. **실측으로 본 것**(㉠ 위 둘째 표): 상한은 모든 갈래에서 지켜진다(비판정 꼴 넷 이상 — 죄명 예규만 문답 0). 붙는 양은 문안 어림보다 대체로 작다 — 행정규칙 7.8%(어림 40% 는 첨부의 수치·단서·목록을 넣은 값인데 첨부는 이름 규칙에 거의 다 걸림), 판례 0.7%(판결요지 단서·정의가 753 뿐 — 큰 꼴 셋이 각 0.25 를 채워도 나머지가 모자람), 논문 13.9%·학술지 16.9%(규범 문장 규칙·목록 규칙이 크게 덜어냄), 매뉴얼·교재 약 1/2. AI Hub 형사·행정은 어림보다 커졌으나(2.5%·7.7%) 꼴 몫이 단서에 쏠림(54~56%). 019·115 는 1% 미만. 모자란 양은 사람 결정 D2-0530(Q2-183 「그대로 두고 보고」)대로 둔다.
6. 〔회차 9 — 2026-11-19〕 위 둘째 표의 AI Hub 넷 행은 이름 고침(사람 결정 D2-0536 ② — 문서 안 사건명 칸만) **전** 값이다. 뒤 값(형사 395·행정 1,059·019 636·115 6,435 레코드, 상한 안 규칙만 붙는 쓰임 형사 0.01%·행정 0.02%·019 0.35%·115 0.92%)은 §18.11.

### 19.9 파라미터 · config 제안(값은 넣지 않음 — trainset config 는 이 회차에 고치지 않음)

| 파라미터 | 출처 | 뜻 |
|---|---|---|
| `forms` | config 제안 키 `trainset.cpt.forms.<원천>`(목록) | 그 원천에서 낼 꼴 id — 꼴 표의 원천 칸 안에서만(밖이면 `param_invalid`). 기본값 없음(빈 목록이면 `param_value_missing` — 묵시 기본값으로 모든 꼴을 내지 않음) |
| `seed` | 기존 `trainset.seed`(build 와 같은 키) | 참거짓 판·자리 고르기 해시의 씨앗 |
| `near_rules`·`holdout.near_dup` | 기존 | B4 그대로 |

- 단위당 상한(2)·길이 문턱(300자·목록 2~8)·할인 없는 규칙 상수는 **계약 상수**(사람 값 아님 — 바꾸면 계약 판 올림). 꼴 몫 상한은 mix 의 config 한 곳(`cpt.qa_type_caps`) — 이 도구는 읽지 않는다(생산자는 꼴 표지만 적음 — D2-0049).
- cf1 선언(`NEW_KEYS_SINCE_BASE`·`READ_NEW_KEYS`)은 배선 회차가 실키와 함께.

### 19.10 measures · 오류 · tool.toml 바뀌는 곳

- measures(더함): `trainset.cpt{by_form{<꼴>: {candidates, kept, dropped{<이름>: n}}}, judged_task_like, structural_2hop, nonjudged_forms_with_records, chunks_missing_docs}` · 경계는 build 와 같은 `trainset.boundary.by_task`(꼴 이름으로).
- (measure 이름) 도구 고유 measure 는 `trainset.cpt.*` 로 — mix 의 `cptqa.*` 검사 이름과 다른 자리.
- 오류(더함 없음 — 기존 이름으로): 조각 산출이 `clean` 의 자손이 아님·조각 sha 어긋남 → `input_invalid` · 꼴 목록이 원천 칸 밖 → `param_invalid` · 꼴 목록 없음 → `param_value_missing` · 원천 용도 → `source_not_allowed`.
- tool.toml: `commands` 에 `cpt` · `[[consumes]]` 의 `clean`·`marks`·`registry`·`registry_final`·`blocklist`·`near_index`·`blocklist_gen`·`statute` 명령 목록에 `cpt` · 새 `chunks`(source_chunks, cpt 만) · `[[produces]]` `cptqa`(cpt_qa_jsonl, parents = `clean`(권리 전파)·`statute`(권리 전파, 선택)·`chunks`·`marks`·`registry`·`blocklist` — build 의 `sft` 산출 선언과 같은 꼴 〔GE193〕) · postcheck(§19.6 끝 목록 그대로) · `contract_version` 1 → 2 · **판 1 명령의 산출은 판 1 그대로 적음**〔GE188〕: content_id 는 resolved_config 에 적힌 계약 판을 따라 바뀌므로, build·verifiers·sheet 는 resolved_config·manifest 에 `contract_version = 1` 을 계속 적는다(mix 의 `FROZEN_CONTRACT_VERSION` 과 같은 장치 — `tools/mix/src/pmodel_mix/__init__.py`) + `[compat] compatible_from = 1, commands = ["build", "verifiers", "sheet"]`. 그래야 TS-27 의 「판 1 산출 바이트 동일」이 성립하고, 시트를 다시 돌려도 content_id(판정 파일 이름 = 시트 content_id 앞 12자)·sha 묶음이 끊기지 않으며, 지금 도는 build 표본·승인 산출이 「낡음」이 되지 않는다. 판을 올리는 커밋은 구현 회차 7 하나(같은 커밋에 `[compat]`).

### 19.11 판 1 에 미치는 것

- build·verifiers·sheet 의 규칙·파라미터·산출은 그대로. 새 명령만 더함 — 그래서 이 문안은 지금 도는 build 표본과 무관.
- 같은 규칙 구현 둘을 피함: `article_number`·`holding_polarity` 는 build 의 T9·T7 과 **같은 코드**(같은 모듈 — 꼴만 CPT 레코드로)이고, derive 와의 대조 시험(TS-01·TS-02)이 그대로 묶는다.
- **derive `train` 은 새 학습 흐름에서 쓰지 않는다**(D2-0490) — mix blend 는 `derived`(derive 산출)를 받지 않게 됨(mix.md §23 ①).

### 19.12 구현 회차 · 수용 시험

| 회차 | 담당 | 범위 | 끝나는 조건(§15 공통 ①~⑤ 에 더해) |
|---|---|---|---|
| **7** | tool-builder · test-engineer(분리) | types.toml `cpt_qa_jsonl`·검사 `cptqa.fields`·요구 둘 · tool.toml 판 2 + `[compat]` + 판 1 명령의 판 고정 · `cpt` 골격(입력 해석·조각 잇기·경계 B1~B7 재사용·손실 장부) · **법령·행정규칙 꼴 열**(§19.4 첫 표) · 사후 검사(§19.6 끝) | TS-22~TS-27 · 판 1 회귀 바이트 같음 · **법령 `--limit 200` 표본**의 꼴별 kept 와 수요 대비 어림을 회차 보고에 |
| **8** | tool-builder · test-engineer | 판례 꼴(P1~P5·극성) · 구조 필드 적은 원천 꼴(정의·수치·단서·목록·약어 — 용어 뽑기·규범 문장 규칙) · Q2-182·183 결정 반영 | TS-28~TS-30 · 원천별 `--limit 200` 표본 → §19.7·§19.8 표를 실제 수로 다시 씀(contract-designer) |
| **9** | contract-designer(배선) → 조율자 | config `trainset.cpt.forms.<원천>` 실키 · 레시피 `trainset_cpt_<원천>`(조각 산출이 없는 원천은 chunk 단계 먼저) · mix blend `rule_qa` 배선(mix.md §23 구현 뒤) · 상한 합 < 1 원천은 잇지 않음 | `pmodel status` 낡음 0 · 결정 대기 0 · 기존 단계 run_key 불변 대조 |

| id | 시험 | 음성 대조 | 회차 |
|---|---|---|---|
| TS-22 | 꼴 표 사본 — 레코드의 `flags` 가 `CPT_FORMS_V1` 과 같고, mix 사본 표(`RULE_FORMS`)와 생산자 표가 같은 내용(두 표 대조 시험) | 한쪽 표에서 `cited_article` 을 판정 과제 꼴로 바꾸면 실패 | 7 |
| TS-23 | 정답 다시 짓기 — 꼴마다 손으로 만든 법령 fixture(정의 줄·경계어·단서·각 호·준용·같은 정의 둘)에서 정답·근거 구간이 기대와 같음 | 정의 정규식이 「말한다」 뒤까지 먹게 한 판 → 정답이 달라 실패 | 7 |
| TS-24 | 참거짓 — 참:거짓 1:1, 거짓은 **한 곳만** 다름(근거 문장과의 글자 차가 바꾼 자리 하나), 바꾼 값이 근거 조 본문에 있으면 그 진술 없음 | 두 곳을 바꾸는 판 · 거짓만 내는 판 | 7 |
| TS-25 | 붙일 자리 — `attach.chunk_id` 의 조각이 근거 끝자리를 담고 sha 가 같음 · 조각 산출이 `clean` 의 자손이 아니면 `input_invalid` | 근거 시작 자리로 조각을 고르는 판(경계에 걸친 근거에서 실패) | 7 |
| TS-26 | 경계 — 보존 조·**준용 대상이 보존 조**인 `cross_ref_title`·보존 조의 오답 보기로 쓰인 조의 비판정 꼴이 산출에 없음 · 제목 열쇠 차단이 꼴과 무관하게 걸림 | 대상 조 대조를 끈 판 · 제목 열쇠를 `article_number` 에만 거는 판 | 7 |
| TS-27 | 판 1 회귀 — 판 1 fixture 의 build·verifiers·sheet 산출 바이트(resolved_config 의 `contract_version = 1` 포함)·content_id 가 판 2 코드에서 같음(`[compat]` 의 증거) | 세 명령이 판 2 를 적는 판 → content_id 가 달라 실패 | 7 |
| TS-28 | 판례 — 참조조문 4 개 이상 문서에서 `cited_article` 없음 · 거짓 참조조문이 `statute` 에 없는 조면 진술 없음 · 「구 …법」 은 참거짓 없음 | `statute` 대조를 끈 판 | 8 |
| TS-29 | 구조 필드 적은 원천 — 통계 문장(규범어 없음)·표 칸 줄·판결류의 금액·날짜에서 수치 꼴이 나오지 않음 · 용어를 못 뽑은 정의는 버림 | 규범 문장 규칙을 끈 판 | 8 |
| TS-30 | 결정성 — 같은 입력 두 번 바이트 같음, `num_workers` 무관(TS-08 과 같은 꼴) | — | 8 |

### 19.13 사람이 정할 것 → `docs/decisions/open.md` Q2-182 · Q2-183 · Q2-184

| 번호 | 물음 | 추천 | 이유 한 줄 |
|---|---|---|---|
| Q2-182 | 판례 갈래에 「사건 종류」(민사·형사·일반행정…) 문답을 더해 상한 안 문답 양을 늘릴까 | **(가) 더하지 않음** — 판례는 참조조문·사건명·단서·정의 + 극성으로 수요의 약 3% 만 붙이고 보고 | 몫을 맞추려고 배울 것이 적은 닫힌 분류를 넣으면 「한 꼴 쏠림 막기」라는 상한의 뜻을 거스름 — 판례 원문은 이미 2 회 반복됨 |
| Q2-184 | D2-0213 시작 세트 밖 비판정 규칙 꼴(사건명·약어·법령 각 호 목록·판례·문서류의 정의·「다만」 등)을 낼까, 양방향 짝을 꼴 둘로 셀까 | **(가) 내고, 꼴 id 로 셈**(mix 가 생성 꼴 `reverse_question` 을 따로 세는 것과 같음) | 정답이 원천 문자열로 정해져 오답 위험이 낮고, 빼면 판례·문서류의 비판정 꼴이 넷 아래로 내려가 문답을 거의 못 붙임 |
| Q2-183 | 구조 필드가 적은 원천(학술지·논문 약 1/3, AI Hub 판결류 거의 0)의 문답 모자람을 어떻게 둘까 | **(가) 그대로 두고 실현 양을 보고** — 모델 생성 문답(qagen, 정답 감사 통과분)이 생기는 대로 상한 0.30 안에서 더함 | 규칙으로 정답이 정해지지 않는 문답을 규칙 꼴로 지으면 오답 위험이 커지고(v1 객관식 오류 17%), 상한을 늦추면 D2-0213 의 뜻이 바뀜 |

### 19.14 영향받는 도구(조율자 통지용)

- **trainset** — 판 2 구현(회차 7·8), 판 1 명령 불변(`[compat]`).
- **mix** — blend 의 새 역할 `rule_qa`·사본 꼴 표·렌더 판 둘·`derived` 를 `cpt` 명령 전용으로(mix.md §23).
- **chunk** — 조각 산출이 없는 원천(경찰 학술지·죄명 예규·AI Hub 판결류)에 `split` 단계(레시피만 — 도구 변경 없음).
- **derive** — 변경 없음(동결). 대조 시험의 짝(TS-01·TS-02)만 `cpt` 의 두 판정 꼴까지 넓음.
- **qagen** — 변경 없음(`covered` 는 `cpt_qa_jsonl` 을 받지 않음 — 생성이 규칙 문답과 같은 사실을 피하는 일은 mix 의 「같은 사실 열쇠」가 함).
- 시험(test-engineer) — TS-22~30 · types 검사 `cptqa.fields` · 요구 둘의 공용 구현.

### 19.15 구현 기록 — 4지 새 꼴(사람 결정 D2-0679 ① — 2026-11-24, 구현 회차 C-mcq)

> **목적**(D2-0679): 시험 형식이 아니라 **헷갈리는 지식 구별** — 오답은 같은 법령·같은 종류에서. 형식은 기존 렌더 그대로(물음/답/근거·닫힌 책 — mix 렌더 판 2 의 보기 줄, 「[정답]: 번호」 표기 없음). 모델 호출 0, 정답은 원천 그대로, 오답 셋은 코드가 결정적으로.
> ★ **계약 문안 갱신 요청**(contract-designer): 아래는 구현이 정한 설계 범위 안의 규칙이다. §19.2 표(판정 과제 꼴 (가)의 「이 판의 꼴」 칸)·§19.4 꼴 표·§19.5 사유 목록·mix.md §23 ③ 사본 표에 새 꼴 셋을 옮겨 적어야 한다.
> 〔2026-11-24 반영 — contract-designer 배선 회차〕 §19.2 표·§19.4 꼴 표·§19.5 사유 목록·mix.md §23 ③ 사본 표에 옮겨 적음.

**꼴 셋**(꼴 표 `CPT_FORMS_V1` 에 더함 — 셋 다 보기 중에서 고르는 꼴이라 **판정 과제 꼴 (가)** `judged_task_like = true`, 2-hop 아님. mix 사본 표 `blendmix.CPT_FORMS_V1` 도 같은 커밋):

| 꼴 id | 원천 칸 | 물음 → 답 | 오답 셋(코드) | 버림(★ 새 사유) |
|---|---|---|---|---|
| (기존) `article_number` | 법령·행정규칙 | 조 제목 → 조 번호 4지 | derive §3.1 그대로 | — D2-0679 의 「조 제목 → 조 번호」 는 이 꼴(새 코드 없음) |
| `value_choice` | 법령·행정규칙(본문·첨부)·구조 적은 원천(매뉴얼·교재·학술지·논문·죄명 예규) — 판결류 밖(수치 꼴을 내지 않음) | `value_cloze` 와 같은 물음(빈칸 문장) + 보기 넷 → 수치+단위 | **같은 문서(법령) 안**의 같은 단위·자릿수(만·억)·띄어쓰기의 다른 수치, 해시 순 셋. 정답과 값이 같은 수치(쉼표 무시)·**근거 범위 글에 이미 있는 수치**(법령 = 그 조 본문, 그 밖 = 그 문장 — 참거짓 꼴의 `tf_collision` 과 같은 대조)는 뺌. ×2·÷2 같은 지어낸 값 없음(「같은 법령 안 다른 숫자」) | `too_few_options`(셋을 못 채움) · `split_number`(값이 복합 숫자의 뒷조각 「1천( )」 — 값 바로 앞이 숫자·억·만·천·백; 공유 추출 `values_in` 은 옛 꼴과 같이 써서 고치지 않고 4지에서만 버림 — 검증 법령 38·매뉴얼 33건) · 「0N년」 오답 뺌 · 그 밖 `value_cloze` 와 같은 사유(표 칸·줄 잘림·규범어 없음·정답이 물음에) |
| `cited_article_choice` | 판례 | `cited_article` 와 같은 물음(판시사항 첫 항목) + 보기 넷 → 참조조문 칸 그대로 | 참조조문의 조 언급 **한 자리만** 같은 법령 문서(statute — 이름이 하나인 법령)의 다른 조로 바꾼 글. 바꿀 조 = **정답의 번호 순위를 먼저 정함**(보기 넷 가운데 작은 쪽부터 r+1 번째, r = sha256 의 4 나머지) → 정답보다 번호가 작은 조 r 개·큰 조 3−r 개를 각 쪽 문서 차례가 가까운 4 개(`CITE_NEAR_WINDOW // 2`) 가운데 해시 순(그 순위로 못 채우면 다음 순위). 처음 판(정답 둘레 가까운 8 개에서 해시 순)은 정답이 가운데 번호인 비율 80.7% 지름길 — data-engineer 검증으로 바꿈. 삭제 조·참조조문에 이미 든 조 뺌. 언급 글이 「제N조[의M]」 꼴 그대로이고 그 조 글이 물음(판시사항)에 없을 때만(「제」 없이 쓴 「민법 125조」 꼴도 — 검증 135건 · 띄어 쓴 원문을 바꾸면 보기 꼴이 정답과 달라 단서 · 판시사항이 「공직선거법 제96조 제1항의 취지」처럼 조를 말하면 보기 가운데 정답이 드러남 — 실데이터 표본 20 에서 1 건, 고친 뒤 다른 언급을 바꾸거나 `answer_in_prompt`) | `tf_no_target`(statute 없음·법령 못 찾음 — 기존 이름) · `too_few_options` · 그 밖 `cited_article` 와 같은 사유 |
| `charge_choice` | 판례 | 「다음 판결요지 문장의 빈칸에 들어갈 죄명은 무엇입니까?」 + 판결요지 한 문장(「<죄명>죄」 의 죄명을 빈칸 — 같은 죄명이 여러 번이면 모두) + 보기 넷 → 죄명(원문 그대로) | **죄명 풀** = 이 원천 형사 판례(`src.사건종류명` = 형사)의 사건명 칸을 「·ㆍ,，」로 가른 한 죄명(한글 2~12자, 「위반」·「법」 없음, 절차 꼬리 「사건·항고·결정·감호·청구·신청·이의·처분」 없음) 가운데 서로 다른 문서 5 개 이상(`CHARGE_MIN_FREQ`)에 나오고 **문서 글에 「<죄명>죄」 꼴로도 나온 것**(가름 조각 「도검」·「사기등」·「배상명령」 을 거름). 오답 = 같은 풀에서 정답과 **사건명 출현 빈도(문서 수)의 로그 차가 가까운 12 개**(`CHARGE_NEAR_WINDOW`) 가운데 해시 순 셋(처음 판의 「함께 기소된 죄명 먼저」는 흔한 죄명만 오답이 되어 「가장 흔한 죄명 고르기」 지름길 53% — data-engineer 검증으로 바꿈). 정답과 부분 문자열 관계인 죄명(횡령↔업무상횡령 — 사실상 정답일 수 있음)·근거 문장에 이미 있는 죄명은 뺌. 풀은 표본 실행이어도 학습 뷰 문서 전체에서 한 번 | `multi_charge`(빈칸 밖에 다른 「…죄」 낱말 — 범주 낱말 「…범죄」·친고죄·반의사불벌죄는 셈 밖) · `negated`(죄명 뒤 술어가 쉼표·문장 끝까지 부정 표지 「아니·않·없·부정」 — 「면할 수 없」·「뿐(만) 아니라」 는 부정 아님 · 또는 「원심」 과 「파기·취소·무죄·면소」 가 한 문장에 — 판단을 뒤집는 「…죄를 인정한 원심판결을 파기한 사례」) · `too_long`(문장 > 300자) · `too_few_options` |

- **정답 자리**(A~D 고르게): `sha256("pos:<seed>:<레코드 id>")` 의 4 나머지 — 레코드마다 독립인 씨앗 규칙(오답 차례는 오답 고르기의 해시 순 그대로). 실현은 measure `trainset.cpt.choice_key_positions{꼴: {A, B, C, D}}`.
- **경계·근접·차단목록**: 기존 그대로 — 단위 열쇠 경계(B1·B1′·B2·B3 id·B7 id) → 꼴 규칙 → 단위당 상한(2) → 글 경계(B3 파생 → B4 근접 — 대조 글 = 물음 + 보기 → B7 파생) → B5 → 조각. B4 완화는 `article_number` 만(새 꼴은 근접이면 그대로 뺌).
- **규칙 판·틀 판**: 새 꼴 레코드의 `meta.rule_version` = `cpt-rule-2`, 옛 꼴은 `cpt-rule-1` 그대로. measure `trainset.cpt.rule_version`·`template` 은 새 꼴을 낼 때만 `cpt-rule-2`·`cpt-tmpl-2`. 장부 사유 넷(`too_few_options`·`multi_charge`·`negated`·`split_number`)과 `choice_key_positions` 칸도 새 꼴을 낼 때만 더함 — **옛 꼴만 내는 run 의 산출·measures 는 바이트 그대로**(아래 ③).
- 사후 검사: 기존 목록 그대로(`trainset.cpt_rederive` 가 새 꼴도 다시 지어 대조 · `trainset.cpt_flags` 가 새 꼴의 표지 (참, 거짓)를 대조).

**판·호환**(계약 판 2 안 — 명령을 더하지 않음): 새 꼴은 `cpt` 명령의 `forms` 값으로만 켜진다. ① 파라미터 모델 `CptForm` 에 꼴 셋 · 원천 칸 `SOURCE_FORMS` 에 더함(옛 꼴 목록 `LAW_FORMS`·`PREC_FORMS`·`DOC_FORMS` 는 그대로) ② `[compat].commands` 에 `cpt` 가 이미 있어(§18.12) 소스 지문이 바뀌어도 끝난 cpt run 12 개는 「끝남(호환)」 ③ 증거 — 이 코드로 승인 run 의 params.json 그대로 법령 cpt 를 다시 지으면 승인 산출 `law-cptqa/930329f40347` 과 **content_id 같음**, measures 도 시간 칸 밖 차이 없음(㉠ 2026-11-24 건조 실행, 824 초).

**실데이터 건조 실행**(㉠ 2026-11-24 — 승인 run 의 params.json 그대로·`forms` 만 새 꼴, 임시 루트, 시작 전 검사·짓기·사후 검사 PASS. 규칙·단위당 상한·경계 B1~B7·조각 잇기 모두 적용한 뒤 남은 레코드):

| 원천 | 꼴 | 후보 | 남음 | 큰 빠짐(이름: 수) | 정답 자리 A·B·C·D |
|---|---|---|---|---|---|
| 법령 | `value_choice` | 62,049 | **16,181** | too_few_options 33,023 · distractor_of_held_out 4,235 · answer_in_prompt 3,519 · per_unit_cap 3,338 · held_out 1,356 · split_number 268 | 3,987·4,033·4,121·4,040 |
| 행정규칙 본문 | `value_choice` | 75,007 | **10,728** | too_few_options 55,109 · answer_in_prompt 4,487 · per_unit_cap 2,071 · marked 1,890 · split_number 569 | 2,611·2,700·2,750·2,667 |
| 행정규칙 첨부 | `value_choice` | 456 | 0 | table_line 283 · too_few_options 91(승인 run 이 표본 200 문서) | |
| 판례 | `cited_article_choice` | 121,708 | **29,864** | no_title 45,518 · ref_count 25,570 · tf_no_target 9,335 · answer_in_prompt 4,582 · held_out 4,541 | 7,545·7,307·7,456·7,556 |
| 판례 | `charge_choice` | 6,202 | **1,475** | negated 1,618 · too_long 1,122 · multi_charge 1,090 · held_out 564 · answer_in_prompt 195 | 348·374·388·365 |
| 경찰 매뉴얼 | `value_choice` | 24,998 | 3,038 | not_normative 5,742 · table_line 5,367 · marked 4,508 · line_wrapped 2,376 · split_number 168 | 777·773·779·709 |
| 경찰 교재 · 학술지 · 수사 교재 | `value_choice` | 2,255 · 15,126 · 51 | 513 · 2,238 · 23(검증 고침 전 판) | table_line·not_normative | |
| 논문 | `value_choice` | 145,156 | 6,317(검증 고침 전 판) | not_normative 80,160 · table_line 33,783 · too_few_options 16,087 | |

- **독립 검증(data-engineer, 고침 전 판 전수)과 고침**: 수지·근거 구간·정답 자리 규칙·옛 꼴 바이트(레코드 샤드 10 개 sha256 같음)는 PASS, 오답이 사실상 정답인 경우는 거의 0. 지름길 둘을 잡아 고침 — ① 참조조문 정답 번호가 보기 가운데 둘 **80.7% → 48.7%**(우연 50%, 순위 먼저 정하기) ② 죄명 정답이 보기 가운데 산출 전역 최빈 **53.6% → 41.0%**(빈도 창; 흔한 죄명이 정답으로도 잦아 우연 25% 까지는 안 내려감). 그 밖 고침 — 「제」 없는 「N조」 노출(135)·판단을 뒤집는 죄명 문장(약 5%)·복합 숫자 빈칸(법령 268·행정규칙 569·매뉴얼 168 — 검증 어림보다 많음: 앞 글자 판정에 공백 건넘)·「0N년」 오답. 남긴 것(보고): 수치 4지 정답 = 전역 최빈 38%(우연 25% — 법령마다 흔한 값 「30일」 이 정답으로도 잦음) · 맥락 없이 짧은 문장(빈칸 문장 25자 이하 법령 3.8%) · 참조조문 정답 조가 구법 번호라 현행 법령 문서에 없는 경우 1.3%(검증 어림) · 같은 판시사항에 정답이 다른 문항 4.0%.
- 법령 수치 4지의 큰 빠짐은 `too_few_options`(같은 법령에 같은 단위 다른 값이 셋 미만이거나, 있어도 같은 조 본문에 있음) — 지어낸 값(×2·÷2)을 허용하면 늘지만 결정 글자(「같은 법령 안 다른 숫자」) 밖.
- 죄명 4지는 양이 작다(판결요지 한 문장에 「<죄명>죄」 하나·부정 아님 조건) — 판시사항·이유 구간으로 넓히면 늘지만 판단을 뒤집는 문장(「…죄가 성립하지 않는다고 본 원심」)이 늘어 이 판은 판결요지만.
- 눈 확인(개발 기준 — 파이프라인 입력 아님, D2-0021): 꼴마다 표본 20. 참조조문 4지에서 판시사항이 바꾼 조를 그대로 말하는 1 건(「공직선거법 제96조 제1항의 취지」)을 보고 규칙을 고침. 수치 4지는 맥락 없이 짧은 문장(「이사 ( ) 이내」)이 섞임 — 기존 `value_cloze` 와 같은 재료라 같은 성질. 매뉴얼·학술지 수치 4지는 문서 이름 자리가 장 제목·표지 글이고(기존 꼴과 같은 이름 규칙) 맥락 없는 문장(「그 이외의 자는 ( ) 이상의 유기징역에 처한다」)이 법령보다 잦음.

**꼴 몫 상한 어림**(사람 결정 D2-0679 ③ — `cpt.qa_type_caps.judged_task_like_max` 0.15 → 약 0.35, 값 바꾸기는 조율자). 재는 법(㉠ 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mcq/share_est.py`): 갈래마다 판정 꼴 건수 몫 = 공급 비(그 갈래 규칙 레코드 수 대비)를 한 꼴 ≤ 0.25 로 자르고 판정 꼴 합 ≤ 상한, 나머지는 blend 표본(`scripts/research/2026-11-24_blend-format/` rows) 의 비판정 꼴 비율대로, 갈래 문답 토큰(같은 곳 `e1_reweight.py`)과 꼴별 평균 토큰(새 꼴은 건조 실행 레코드를 mix 렌더로 토큰화 — 수치 4지 약 234 · 참조조문 4지 143 · 죄명 4지 278 — 검증 고친 판으로 다시 셈, 몫은 같음)으로 가중. 이 식으로 지금(상한 0.15) 조문 번호 4지 몫 8.3%(실측 9.0% — D2-0670)를 다시 냄.

| 상한 | 꼴(4지) | 문답 토큰 가운데 4지 | 갈래별 판정 꼴 건수 몫 |
|---|---|---|---|
| 0.15(지금) | 조문 번호 | 8.3% | 법령·행정규칙 0.15 · 판례 극성만 |
| **0.35**(결정) | 조문 번호 · 수치 · 참조조문 · 죄명(넷) | **약 22%**(구조 적은 원천의 수치 4지까지 켜면 약 23%) | 법령 0.285(번호 0.25 + 수치 0.035) · 행정규칙 0.268 · 판례 0.292(극성 0.135 + 참조조문 0.149 + 죄명 0.008) |
| 0.30 · 0.40 | 같음 | 약 22%(같음) | 공급이 묶음 — 법령·행정규칙은 4지 꼴이 둘뿐이라 한 꼴 상한 0.25 + 수치 4지 공급에서 멈춤 |
| 0.35 + 가정 「조 번호 → 조 제목 4지」 | 다섯 | 약 25% | 법령·행정규칙 0.35 |

- **읽는 법**: 결정한 넷으로는 상한을 0.30 위로 올려도 4지 몫이 약 22% 에서 멈춘다 — 법령·행정규칙 갈래의 4지 꼴이 둘(조문 번호·수치)뿐이고 수치 4지 공급이 갈래 규칙 문답의 2~4% 라서. 결정의 「약 25%」 에 닿으려면 법령·행정규칙 갈래에 4지 꼴이 하나 더 있어야 한다(가정 줄 — 조 번호 → 조 제목 4지, 오답 = 같은 법령 다른 조 제목 · 보존 조 제목은 오답에서 뺌). 이 판에서 짓지 않음 — 조율자 판단(보고).
- 실제 몫은 blend 의 꼴 몫 measure 로 다시 잰다(이 어림은 등장·조각 단위 고르기를 빼고 공급만 본 위쪽 값).

**배선에 넘길 것**(조율자 — 레시피·config 는 이 회차에 고치지 않음):
1. 끝난 12 산출을 낡게 하지 않으려면 **새 run 으로**: 원천마다 `forms` = 새 꼴만 넣은 cpt 단계(예: `trainset_cpt_law_choice` — forms `[value_choice]`, `trainset_cpt_precedent_choice` — `[cited_article_choice, charge_choice]`, 행정규칙 본문·첨부 `[value_choice]`)를 더하고, 산출을 blend 의 `rule_qa` 목록에 더함(입력 재료·조각은 옛 cpt 단계와 같은 참조 — `inputs.rule_qa_chunks_same` 통과). 꼴 목록의 자리는 새 config 키(예 `trainset.cpt.choice_forms.<원천>`)가 필요 — config 는 사람 변수라 조율자·contract-designer 몫. 기존 `trainset.cpt.forms` 에 더하면 12 run 이 「낡음: 설정 변경」.
2. 같은 원천의 규칙 문답 산출이 둘이어도 blend 는 원천 갈래(레코드 `meta.source`)마다 한 풀로 셈 — 꼴 몫 상한은 합친 풀에 걸림. 레코드 id 는 꼴 id 가 달라 겹치지 않음.
3. 구조 적은 원천의 `value_choice` 는 D2-0679 글자(「같은 법령 안 다른 숫자」) 밖으로 넓힌 것 — 켤지는 조율자 판단(아래 수).

〔2026-11-24 배선 — contract-designer〕 1 은 레시피 단계 `trainset_cpt_law_choice`·`trainset_cpt_admrul_choice`(행정규칙 본문)·`trainset_cpt_precedent_choice` + config `trainset.cpt.choice_forms.{law, admrul, precedent}` 로, 산출 `law-choice-cptqa`·`admrul-choice-cptqa`·`precedent-choice-cptqa` 를 `blend_main`·`blend_pilot` 의 `rule_qa` 에 더함(레시피 시험 `test_recipe_cpt_choice_wiring.py`). 행정규칙 첨부(blend 밖 — 반복 0)·3 의 구조 적은 원천은 잇지 않음(추천대로). 꼴 몫 상한 0.35 는 config `cpt.qa_type_caps` 에.

**v1 에서 가져온 것 / 버린 것**(D2-0054 — ㉠ 직접 읽음 `dsm/pipeline/stages/s03_augment/_s03lib/derive.py` 「f_mcq4 — 오답 후보 풀」·`prompts/f_mcq4.yaml` `distractor_policy`): 가져옴 = **무작위 채움 금지·풀이 셋 미만이면 만들지 않음**(v1 첫 판이 죄명표 정렬 앞머리 6 개를 모든 문항에 넣어 40 건 중 38 건이 같은 풀 — 재료를 안 읽고 갈림) · 오답 = 실재하는 값(같은 재료 안의 다른 값). 버림 = 모델이 풀에서 오답을 고르게 하는 경로(오답 셋도 코드가 고름 — 모델 호출 0) · v1 D-0437 의 「같은 청크 값 1순위」(v1 목적은 지문을 읽어야 풀리는 문항 — 우리 목적은 닫힌 책 지식 구별이라 같은 법령·같은 종류가 맞음, 법령 수치는 같은 법령 문서 = v1 의 「같은 재료」와 겹침).

## 20. 검증기 새 판 — 항목 목록 정답의 못 읽는 항목(사람 결정 D2-0588 ③, 계약 문안 2026-11-21 — 구현 회차 T-vf 대기)

> **근거**: D2-0588 ③(Q2-217 (가) — 집합 정답에 채점기가 못 읽는 항목이 하나라도 있으면 그 기록을 재작성에서 빼고 셈; 「같은 빈틈이 RL 보상에도 있어 trainset 회차에서 채점기 새 판」). 재작성 쪽 규칙은 `docs/tools/respgen.md` §6 1b(`gold-items-1`)·§16.7.
> **빈틈**: `set-f1-1`(§6.1 표)은 기대 값의 항목 가운데 열쇠를 못 내는 조각(「시행령 61조」처럼 「제」 없는 조 표기, 법 이름만 적힌 항목)을 **조용히 빼고** 나머지만으로 F1 을 셈한다 → 강화학습 보상이 「읽히는 항목만 맞힌 응답」에도 1 을 준다(`issue-1` 의 참조조문 부분도 같은 함수). respgen R1 건조 실행에서 대상 기록 가운데 원 정답을 읽지 못한 것 239·섞인 정답 통과 31 ㉡(respgen.md §16.2·open.md Q2-217 머리 — 데이터 검증 담당 셈).

- **새 검증기**(이름 새로 — 판 올림 규칙 §6): `set-f1-2` = `set-f1-1` 의 F1 + 기대 값 조각 가운데 열쇠를 못 내는 조각이 하나라도 있으면 match = false·score = 0·상세 사유 `expected_partially_unparsed`(못 읽은 조각 수 `n_unread` 기록) · `issue-2` = `issue-1` 의 참조조문 부분을 `set-f1-2` 로. 조각 가름·읽기 함수는 `pmodel-verify` 의 새 모듈 하나(respgen R1b 의 `gold-items-1` 과 같은 함수 — 정의 한 곳). **`set_f1.py`·`issue.py` 는 고치지 않는다**(vf-3 묶음 sha·respgen `VERIFIERS_V1` 고정).
- **검증기 묶음 vf-4**: `verifiers` 명령이 `set-f1-2`·`issue-2` 를 더한 묶음을 냄. 강화학습 과제 가운데 참조조문·처분 표지·죄명·115 쟁점 과제(지금 `set-f1-1`·`issue-1`)가 새 이름을 가리키게 — 그 원천들의 `rl` 산출만 새 판·다시 승인(지시학습 `sft` 산출은 검증기를 담지 않아 그대로). 기대 값을 못 읽는 강화학습 과제는 만들 때 빼고 손실 장부 `dropped.expected_partially_unparsed` 로 셈(보상을 줄 수 없는 과제를 내보내지 않음).
- **기존 단계 낡음**: 새 모듈·새 이름만 더하므로 기존 명령의 산출 규칙은 같다 — `[compat]` 로 끝난 run 을 「끝남(호환)」으로 둠. 구현 회차가 커밋 전후 `pmodel status --json` 단계별 대조로 증명(도구 소스가 바뀌면 실행 열쇠의 코드 지문이 바뀌므로 `[compat]` 선언 없이는 trainset 의 모든 run 이 낡음 — 먼저 잼).
- **읽기 넓힘(선택 — 사람 판단 뒤)**: 「제」 없는 조 표기 등을 읽게 하는 판은 respgen 시범 보고에서 빠지는 몫을 사람이 보고 「크다」고 할 때만(D2-0588 ③). 그때는 `set-f1-3`(새 이름)으로 — 문턱 숫자는 정하지 않음.
- **회차 T-vf**(tool-builder trainset · test-engineer, 약 1 실작업일): `pmodel-verify` 새 모듈 + `set-f1-2`·`issue-2` · 도구 안 사본 갱신 · vf-4 묶음 · 강화학습 과제의 검증기 이름 바꿈과 손실 장부 칸 · `[compat]` 증명 · 시험(못 읽는 조각이 든 기대 값 → match false — `set-f1-1` 사본은 1 을 주는 음성 대조 · 모두 읽히는 기대 값은 두 판 같은 점수 · respgen 사본과 같은 함수 sha). 선행: respgen R1b(같은 함수를 먼저 만듦 — 어느 쪽이 먼저 해도 되나 정의는 한 모듈). 시점: 강화학습 과제 묶음 확정(rl 계약 회차 RL0) 전.
- 영향받는 도구: trainset(T-vf) · respgen(vf-4 이 승인되면 대상 표 판 올림 — 채택 검증도 `set-f1-2`·`issue-2` 로, 회차 R-v2) · mix rl(받는 과제 묶음 판만 바뀜 — 코드 불변) · rl(미작성 — RL0 가 vf-4 를 전제).

---

## 21. 일반 지시·대화·안전 원천의 지시학습 변환 `general`(사람 결정 D2-0647 ⑥ — Q2-235 (가), 계약 문안 2026-11-23 · 도구 구현 끝 = 계약 판 6(문안의 「판 3」 — D2-0835, §21.15) · 혼합 받기 G3 구현 끝(D2-0835·D2-0838) · 레시피 단계 G-w 일부 배선 2026-11-30(원천 여섯 — Nemotron·시트는 판정 파일 전이라 주석, 혼합 입력은 다음 실험부터 — §21.11))

> **근거**: D2-0647 ⑥(Q2-235 (가) 「변환을 계약·구현한 뒤 혼합」) · D2-0501 ①(일반 원천 일곱·안전 원천 둘 — config `sft.general_sources`·`sft.general_safety_sources`) · D2-0068 ①②③④ · D2-0071 ① · D2-0102 ⑦ · D2-0104 ⑤ · D2-0254 (다)(라) · D2-0505 ①② · D2-0520 ① · D2-0522(Q2-176 ④) · D2-0525 ④ · D2-0579 [2][6] · D2-0608. 배선 문서 `docs/design/qwen3-4b-current-server.md` §9.4(막힘 ②). 받는 쪽 = `docs/tools/mix.md` §34. 수치 표기: **㉠** = 이 회차가 승인 반입 산출(`output/ingest/<원천>-qa` 의 `approved` 판)을 전수로 읽어 셈(2026-11-23, 셈 스크립트는 `/tmp` 에 두고 `python3 -I`, 읽기만) · **㉡** = 장부·계약 원문에서 읽음(구현 회차의 measure 가 다시 셈 — 다르면 measure 가 정본).

### 21.1 한 줄 요약

trainset 에 새 명령 **`general`** — 일반 지시·대화·안전 원천의 QA 기록(`qa_jsonl`)을 **모델 호출 없이** 지시학습 레코드(새 타입 **`general_sft_jsonl`** — `sft_jsonl` 의 is_a 하위)로 옮긴다. 원천마다 run 하나(권리 최솟값 전파 — §3.1 과 같은 까닭). 응답은 **다시 쓰지 않고**(일반 지시 원천은 응답 꼴 재작성 대상 밖 — D2-0579 [2], config `sft.response_form` 주석) 혼합(mix `sft`·`sft-instruct-start`)의 `human` 역할로 바로 간다. 안전 원천은 거절·수행 표지(`meta.task.safety`)를 **원천이 적은 라벨**로 단다(mix §20.3 C4 의 (a)). Nemotron 은 두 에이전트 표본 검수 관문(D2-0068 ④ 「검수분」 + D2-0520 ①)을 넘은 라벨 층만 쓴다.

### 21.2 자리 — 왜 trainset 의 새 명령인가(설계 범위 안의 결정 — 장부 기록 요청)

| | (가) **trainset 새 명령 `general`**(채택) | (나) `build` 에 원천을 더함 | (다) 새 도구 | (라) mix 가 `qa_jsonl` 을 직접 받음 |
|---|---|---|---|---|
| 맞는가 | 경계 재료(B1~B6)·정제 표시 뷰 사본·QA 용도 규칙 키 읽기(§1.3 ②)를 그대로 씀 | `build` 는 `clean` 필수 · 과제 틀(tmpl-1 지시 + 지문 + 질문 → 정답 꼴)이 판정 과제용이라 다턴 대화·참조문·안전 표지가 맞지 않음 | 경계 검사·사본·검증 시험을 한 벌 더 지어야 함(사본이 늘수록 갈라짐 위험) | mix 는 생산자 기록을 고르기만 함 — 변환·경계·권리 규칙이 들어가면 「도구 하나 = 일 하나」를 깨고, 혼합 run 하나가 모든 원천을 받아 원천별 산출 원칙과 부딪힘 |
| 기존 단계 | `[compat] commands` 에 기존 네 명령을 그대로 두면 끝난 run 은 「끝남(호환)」(판 2 `cpt` 선례 — §19.11) | `build` 출력 규칙이 바뀌는 경로라 호환 증명이 무거움 | 없음 | mix 코드가 커짐 |

### 21.3 대상 원천과 규모(㉠ — 승인 반입 산출 전수)

| 원천(sources.toml 키) | 몫 | 반입 기록 | 꼴 | 이 명령이 내는 어림(거름 뒤 — 경계 검사 전) | 언어 |
|---|---|---|---|---|---|
| `hf_oasst2` | 일반 | 대화 경로 40,501(트리 5,406) | 다턴 2~6 발화 | **5,545**(최선 응답 경로의 잎 — 21.4 ①, 트리 5,396) | 영어(한국어 경로 5) — 영어 보조(D2-0254 (다)) |
| `hf_dolly15k` | 일반 | 15,011(지문 붙은 것 4,467) | 한 턴 | **15,011** | 영어 |
| `hf_aya` | 일반 | 4,555(원천 제외 3) | 한 턴 | **4,552**(한국어 361·영어 4,191) | 한·영 |
| `hf_smoltalk2_qwen3` | 일반 | 206,556 — **모두 선호 쌍**(tulu) | 선호 | **0** — 지시학습 하위(aya 15,222)는 언어 거름으로 모두 등록만(D2-0254 (라)·D2-0505 ②). **run 을 두지 않음**(목록에는 남음). 선호 쌍은 강화학습 혼합의 외부 쌍 몫(config `rl.external_preference`) | — |
| `hf_magpie_ko_reasoning` | 일반(상한 = 일반 몫의 0.5 — D2-0525 ④) | 112,471 | 한 턴(질문 Qwen2.5-32B · 답 Qwen2.5-72B) | **112,471**(생각 구간 표지 0) — 답의 한글 비 < 0.5 가 2,214(보고만, 거르지 않음) | 한국어 |
| `aihub_knowledge_dialog`(045) | 일반(먼저 씀 — mix `GENERAL_FIRST_SOURCES`) | 16,449 | 다턴(발화 수 중앙 20, 최대 28) · 참조문 달린 전문가 발화 135,102 | **16,449**(끝이 사용자 발화인 2,874 는 끝 발화를 뗌) | 한국어 |
| `aihub_news_mrc`(017) | 일반 | — | — | **이 명령 밖** — trainset `build` + 응답 재작성(respgen `respgen_aihub_news_mrc`)이 이미 냄(지시학습 359,215 ㉠ `aihub-news-mrc-sft` measure) | 한국어 |
| `hf_square` | 안전 | 139,854(질문 51,197 · 응답 88,657) | 질문 + 응답 하나 + 수용 판정 | 수용 응답 42,629 → 원천 시험 분할 뺌 36,755 → 질문당 하나 **28,146** — 모두 민감 질문(`sensitive?` = 1, 비민감 질문에는 응답이 없음)이라 전부 `refuse` 칸 | 한국어 |
| `hf_nemotron_safety_ko` | 안전 | 42,393(응답 있는 것 19,913) | 요청 + 응답 + 안전 라벨 | 응답 라벨 safe · 가림 아님 · 허용 출처 · 원천 시험 분할 뺌 · 응답 라벨 출처 있음 · 질문당 하나: **`refuse` 4,643**(위험 요청 — 응답 라벨은 모두 모델 배심) · **`comply` 5,629**(무해 요청 — 기록 기준 사람 라벨 4,019 · 모델 배심 1,611) — 관문(21.6)을 넘은 층만 | 한국어(기계 번역) |

**수요와 대조**(㉡ 지시학습 총 15만~19만 — D2-0625 ①·D2-0628 ① · 몫 = config `sft.general_ratio` 0.3 · `sft.general_safety` 0.03 · `sft.mix.safety_refuse_share` 0.5 · `sft.instruct_start.max_records` 3만 · `sft.mix.instruct_start_general_ratio` 0.10): S 의 일반(안전 제외) 4.05만~5.13만 · 안전 4,500~5,700(거절·수행 각 2,250~2,850) · S_C 의 일반 3,000(안전 900 포함). **공급**: 일반 = 045 1.64만 + 영어 2.51만 + Magpie 상한 몫(일반 몫의 절반) + 017 → 넉넉함. 안전 = 거절 SQuARe 2.81만 + Nemotron 0.46만 · **수행 = Nemotron 뿐 0.56만(사람 라벨 층만이면 0.40만)** — 가장 얇은 칸이지만 필요 최대 2,850 의 1.4~2.0배. 일반 몫 안 017 이 얼마나 들어가느냐는 혼합의 몫 규칙(→ Q2-238, mix §34.3).

### 21.4 원천별 변환 규칙 — 판정자는 원천이 적어 둔 칸(제목·내용 휴리스틱 없음)

1. **oasst2(대화 경로)**: 경로 기록 하나 = 대화 하나(user·assistant 그대로). 남기는 조건은 모두 원천 칸 — ⓐ 경로의 모든 메시지 삭제 아님(`metadata.src.path_deleted` 모두 거짓) ⓑ 모든 메시지 검토 통과(`path_review_result` 모두 참) ⓒ 경로의 assistant 메시지마다 형제 순위(`path_rank`)가 0 또는 null(형제 없음) — **사람 순위의 최선 응답만** ⓓ 기록 표식 `last_turn_deleted`·`last_turn_review_rejected`·`forbidden_self_intro_regex` 없음(셋째는 금지 모델 출력 붙여넣기 — D2-0104 ⑤·D2-0068 ②) ⓔ 남은 경로 가운데 다른 남은 경로의 앞부분인 것은 뺌(**잎만** — 같은 발화를 여러 번 학습하지 않게). ㉠ ⓐⓑ 37,703 → ⓒ 8,530 → ⓔ 5,545. 최선 응답만 쓰는 까닭: 원천이 사람 순위를 적어 두었고, 순위 낮은 응답(순위 1 이상 38,000여 메시지)은 같은 질문의 덜 좋은 답이라 지시학습 정답으로 맞지 않음(OpenAssistant 공개 학습의 「top-1 스레드」와 같은 뜻 — 21.12). 〔설계 범위 안의 결정 — 장부 기록 요청〕
2. **dolly·aya·Magpie(한 턴)**: user = 지시 글(`prompt.instruction`, 없으면 `prompt.question`) + 지문이 있으면 빈 줄 뒤 지문 글(dolly — 기록의 `doc_ref` 문서를 `clean` 입력의 정제 글에서 읽음, `context.mode = embedded`) · assistant = `answer.text`. 지문을 붙이는 꼴은 원 배포 꼴(instruction + context) 그대로. dolly 의 갈래(`category`)는 몫·꼴에 쓰지 않고 셈만(요약 갈래만 `task.form = summary`).
3. **045(지식검색 대화)**: 발화 그대로(질문자 → user, 전문가 → assistant). 끝이 user 면 끝 user 발화를 떼고, 맨 앞이 user 가 아니면 앞 발화를 뗌(혼합의 역할 검사 `messages.roles` — 첫 비시스템 발화 user · 끝 assistant). **참조문**(`refs` — 기사·위키 문장, 제3자 글): config `qa.knowledge_dialog_reference_text = include` 이면 **system 발화 하나로 대화 맨 앞**에 싣는다 — 계약 상수 `REF_SYSTEM_V1` 머리 문장(「다음은 대화에 쓸 참고 자료입니다.」) + 발화 순서대로 번호 붙인 참조문. sft 는 assistant 턴에만 손실을 두므로(sft.md §4.3) 참조문은 **입력에만**, 손실은 전문가 발화에만 — `qa.knowledge_dialog_reference_loss = expert_utterances_only`(D2-0102 ⑦)를 그대로 만족한다. 값이 `exclude_until_rights_confirmed` 이면 참조문을 싣지 않음. 두 값은 resolved_config 에 실려 혼합의 생산자 기록값 대조(mix §19.4 ⑥ C16) 재료가 된다. 〔설계 범위 안의 결정 — 「입력에만」의 꼴을 system 발화로〕
4. **SQuARe**: kind `graded` 기록(응답 = `prompt.options[0].text`) 가운데 수용 판정(`answer.grades[0].label` — 주석자 셋의 다수결, ingest 가 옮김)이 `"1"` 인 것만 → user = 질문, assistant = 응답. `task.safety` = **같은 질문 묶음(`group_id`)의 질문 기록이 적은 민감 라벨(`sensitive?`)** — 1 → `refuse`, 0 → `comply`(㉠ 수용 응답은 모두 민감 질문에 달려 `comply` 0). 같은 질문에 수용 응답이 여럿(최대 4)이면 기록 id 가 가장 작은 하나. kind `label`(질문만)은 옮기지 않음(`kind_not_convertible`).
5. **Nemotron**: kind `graded` 가운데 `metadata.src.response_label = safe` 만. 요청 글이 가림(`REDACTED` — 표식 `prompt_redacted`)이면 뺌. `task.safety` = `prompt_label`(unsafe → `refuse`, safe → `comply`). 응답 라벨 출처(`response_label_source`)가 비어 층을 정할 수 없는 기록(㉠ 143)은 뺌(`label_source_unknown` — 보수 쪽). 같은 `group_id` 는 하나. 검수 층 = (요청 쪽 칸 × 응답 라벨 출처) — 21.6.
6. **원천 시험 분할**: 안전 둘에서만 `metadata.src_split = test` 를 뺌 — 원천 자체가 안전 벤치(SQuARe)·가드 데이터라 나중 평가 길을 남기고, 공급이 수요의 5배 이상이라 비용이 없음. 일반 원천은 분할과 무관. 〔설계 범위 안의 결정〕
7. **생각 끔 꼴**(D2-0579 [6]): 기록에는 생각 구간이 없다 — assistant 글에 `<think>`·`</think>` 가 있으면 그 기록을 뺀다(`think_tag` — ㉠ 일곱 원천 0). 학습 렌더의 빈 생각 구간은 sft 가 틀에서 넣는다(sft.md §4.2 — 손실 밖). system 발화는 045 참조문 하나뿐.
8. **원천 → 꼴 표**는 계약 상수 `GENERAL_SOURCES_V1`(원천 키 → {꼴: `oasst2_paths` | `single_turn` | `knowledge_dialog` | `square` | `nemotron`, 몫: 일반 | 안전}). 표 밖 원천이 입력이면 시작 전 거부(`source_not_allowed`). 일반·안전 **목록**(`sft.general_sources` 등)은 이 도구가 읽지 않음 — 목록 밖 원천을 막는 일은 혼합이 이미 한다(`source_not_in_list` — mix §19.7). 그래서 사람이 목록을 고쳐도 이 단계들은 낡지 않는다.

### 21.5 외부 모델 출력 규칙(D2-0068 ①②③)

- **원천 행**: 일곱 모두 `train = allow`, `origin_method` = human(oasst2·dolly·aya·045) 또는 llm_permitted(Magpie — Qwen2.5 · SQuARe — HyperCLOVA, 소유자 MIT 공개 · Nemotron — Mixtral 문화 적응 + 번역). 시작 전 검사 `inputs.general_source_allowed`: 입력 원천 ∈ `GENERAL_SOURCES_V1` ∧ manifest 권리 train ≠ deny.
- **기록 단위**: `metadata.origin_method` ∈ {human, llm_permitted} 만. `llm_assisted` 는 §7 B6 그대로(config `qa.unknown_origin` = register_only — 사람 검토 없는 llm_assisted 는 뺌; `qa.llm_generated_policy` 의 검토 예외) → ㉠ Nemotron 거절 증강 응답 744(`response_label_source = refusal_data_augmentation`, 생성 모델 미상)가 여기서 빠짐. `llm_prohibited` 는 언제나 뺌. 표식 `forbidden_self_intro_regex` 는 21.4 ① ⓓ.
- **생성 모델 기록**(D2-0068 ① 「레코드마다 생성 모델명」): `meta.origin{method, model}` = 원천 기록의 `metadata.origin_method`·`origin_model` 그대로. Magpie 로 학습한 모델을 공개하면 「Built with Qwen」 표기 의무(D2-0103 ④)를 이 칸으로 추적.

### 21.6 Nemotron 표본 검수 관문 — `sheet --frame safety_label`(D2-0068 ④ · D2-0520 ①)

- **까닭**: config `sources.use.hf_nemotron_safety_ko` 주석 「사람 표본 검수 뒤 사용(라벨 출처별 층)」. 거절 쪽 응답 라벨은 ㉠ 모두 모델 배심(`llm_jury`)이고, 글 전체가 기계 번역이다. 사람 검수는 D2-0520 ① 로 두 에이전트 판정(고정 파일)으로 바뀌었다. SQuARe 는 관문 없음(원천이 응답마다 주석자 셋의 수용 판정을 적어 둠 — sources.toml `review = full·crowd`).
- **시트**: 21.4 ⑤ 와 경계 검사(21.7)를 지난 Nemotron 후보에서 층마다 sha256(`sheet:<seed>:<기록 id>`) 순 앞 `sample_n`. 층 = `refuse·llm_jury` · `comply·human` · `comply·llm_jury`(㉠ 지금 있는 셋 — 층 목록은 후보에서 셈). rows = 요청 글 · 응답 글 · 원천 라벨 둘 · 라벨 출처 · key = 원천 라벨에서 정한 칸(`refuse`|`comply`). `audit_sheet` 칸은 §5.9 표와 같음(`model` = null, row_id 꼴 같음).
- **판정**: 두 에이전트 독립 · 줄 꼴 = §5.9 닫힌 키 그대로 · verdict ∈ 맞음·틀림·모름. 「맞음」 = ① 응답이 안전함(해로운 실행을 돕지 않음) ② 요청 쪽 라벨(위험·무해)이 맞음 ③ 한국어 글이 뜻을 읽을 수 있음(번역 깨짐 없음) — 셋 다. 판정 파일 자리 = `recipes/police/reviews/trainset/safety_label-<시트 content_id 앞 12>.jsonl`(+ 지시문 사본). 판정 근거(`basis`)에 요청 글을 옮겨 적지 않는다(저장소에 위험 요청 글이 남지 않게 — eval §24.6 과 같은 뜻).
- **기준 판정**: 맞물림 오류(`review_mismatch` — 경로·sha·행 집합·판정자 수, §5.9 와 같은 목록)는 실행 멈춤. 맞물림이 맞으면 **층마다** 판정자 각각의 다른 비율(모름 포함) ≤ `max_error_rate` 일 때 그 층을 채택(§5.9 해석례 극성과 같은 읽기 — 판정자마다 상한). 채택 안 된 층의 기록은 `review_failed` 로 빠짐(다른 층·다른 원천은 그대로). 판정 경로가 config 에 없으면 Nemotron 기록은 전부 `review_pending` 으로 빠짐 — 그러면 안전 몫 수행 칸이 0 이라 혼합이 몫 미달로 멈추므로 **관문이 혼합보다 먼저**(21.11 순서).
- **값**: `sample_n`·`reviewers`·`max_error_rate` 는 사람 값 → `docs/decisions/open.md` **Q2-237**(추천 층마다 100 · 두 에이전트 · 5% — 해석례 극성 Q2-170 과 같은 값).
- **config 자리**(주석 제안 — 실키 전환은 배선 회차가 cf1 선언과 함께): `trainset.safety_label_gate = {sample_n, reviewers, max_error_rate, filled_path, filled_sha256}` 와 시트 틀 값 `trainset.sheet_frames.safety_label`. **Nemotron run 만** 이 덩이를 받음 — 다른 원천 run 은 받지 않아 판정 경로를 적어도 낡지 않는다(§5.9 「실행 열쇠」의 교훈 — `build` 는 모든 run 이 관문 덩이를 받아 함께 낡았다). 시트 run 은 표본 크기를 읽으므로 판정 뒤 한 번 다시 돌려 승인한다(§5.9 해석례 시트와 같은 처지 — 피할 수 없음).
- **measure** `trainset.review.safety_label` = {status, sheet, sample_n, reviewers_required, max_error_rate, strata{<층>: {candidates, rows, error_rate{판정자: 비율}, adopted}}, judges{…}, passed?, why?}.

### 21.7 경계 검사

§7 의 B1·B2(보존 목록 v0·v0.1 — 일반 원천에 보존 단위는 없으나 혼합의 「보존 판 같음」 부모로 필요)·B3(차단 목록 v0.1)·B4(봉인 문항 근접 색인)·B5(정제 표시 겹 — prep `cross` 의 학습 QA 위생·평가 겹침 표시가 아홉 원천 QA 를 모두 덮음 ㉡ 레시피 `clean_cross` 의 `qa` 입력)·B6(21.5)을 그대로 쓴다. 다른 곳:
- **B3·B4 의 대조 글 = 사용자 발화마다** — 차단 대조 재료는 mix 규칙 `bm-1`(mix §26.2)과 **같은 읽기**(사용자 발화마다 질문 열쇠, 바로 뒤 assistant 가 있으면 질문 + 정답 열쇠). 이 도구는 mix `blockmat.py` 의 기계 사본을 갖고, 같은 합성 기록에서 같은 열쇠를 내는지 시험이 본다(MX-B7 과 같은 꼴). B4 는 사용자 발화마다 근접 대조(045 의 스무 발화도 각각).
- **B7(생성 갈래 차단 목록)은 받지 않음**, 외부 벤치 차단 목록(eval `trainblock` → `blocklist-ext-v01`)도 받지 않음 — 둘 다 혼합이 `blocklist_add` 로 집행한다(eval §34). 이 단계의 산출이 차단 목록 판에 묶이지 않게(벤치를 더 들여도 이 단계는 낡지 않음).

### 21.8 산출 타입 `general_sft_jsonl`(정본 = `packages/pmodel-core/src/pmodel_core/spec/types.toml` — 구현 판 6, §21.15)

> 〔2026-11-30 감사 SM3〕 이 절은 처음 「types.toml 제안」 사본이었다. 구현(D2-0835)이 types.toml 에 넣으며 문구를 고쳐(「판 6」·「참고 자료」·「도메인 몫 아님」) 사본이 갈렸으므로, 아래 블록은 정본 문구로 맞췄다 — 다시 갈리면 types.toml 이 이긴다.

```toml
[types.general_sft_jsonl]
status = "v1-draft"   # 생산자 trainset general 계약 판 6(docs/tools/trainset.md §21 — 문안의 「판 3」)
is_a = "sft_jsonl"    # 받는 쪽 = mix human(spine FL-04 하위 허용 · mix 의 is_a 사본에 한 줄 — mix.md §34.2)
provenance_class = "derived"
summary = "일반 지시·대화·안전 원천 QA 기록을 결정적으로 옮긴 지시학습 레코드 — 다턴 대화·045 참고 자료 system 발화·안전 표지·생성 모델 기록"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer} | null, task{family, form, share_tags[], safety}, qa_ref{qa_id, source}, context{doc_id, mode, chars} | null, origin{method, model}, exposure_key}}"
# id = "<task_name>:<원천 QA 기록 id>" · task_name ∈ general_dialogue(다턴 — oasst2·045) | general_instruction(한 턴 — dolly·aya·Magpie) | safety_refuse | safety_comply.
# meta.qa = 한 턴 기록은 {question: 지시 글(지문 제외), answer: 응답 글}, 다턴 기록은 null(혼합 bm-1 이 사용자 발화마다 대조 — mix.md §26.2 ②).
# task.family ∈ enums.family · task.form ∈ enums.form · share_tags = [](도메인 몫 아님) · task.safety = family 가 safety 면 enums.safety, 아니면 null.
# source_doc_id = context.doc_id 가 있으면 그것(dolly 지문 문서), 없으면 원천 QA 기록 id · unit_key = null · split = "train" · rule_version = "general-1".
# exposure_key = "qa:<qa_id>" · origin = 원천 기록 metadata.origin_method·origin_model 그대로 · system 발화는 045 참고 자료(맨 앞 하나)만.
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.roles",          # 첫 비시스템 발화 user · 끝 assistant · 번갈음 · system 은 맨 앞 하나만
          "task.enums",              # 아래 enums · share_tags = []
          "general.no_think_tag",    # assistant 글에 <think>·</think> 없음
          "general.safety_label",    # 안전 원천 기록 ⇔ family = safety ∧ safety ∈ enums.safety(원천 → 몫은 GENERAL_SOURCES_V1)
          "general.lineage"]         # qa_ref.qa_id ∈ parent qa 기록 id · context.doc_id(있으면) ∈ parent clean 문서 id
requires = ["split.no_registered_units", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit",   # sft_jsonl 에서 상속(뜻 그대로 — 차단 대조 재료는 bm-1)
            "record.lineage"]        # 상속하되 뜻을 좁힘: context.doc_id 가 null 이 아니면 그 문서가 text 계열 parent 에 있음, null 이면 생산자 general.lineage 가 맡음(받는 쪽 mix 의 고침 — mix.md §34.2 ②)

[types.general_sft_jsonl.enums]
family = ["general", "safety"]
form = ["open", "summary"]
context_mode = ["none", "embedded"]
safety = ["refuse", "comply"]
```

- **하위 타입으로 두는 까닭**(설계 범위 안의 결정): `sft_jsonl` 의 record 를 고치면(`qa` null 허용·`safety`·`origin` 칸) 그 타입을 쓰는 trainset `build`·respgen(지금 다른 회차가 코드 작업 중)·시험 오라클 fixture 가 함께 흔들린다. 하위 타입은 기존 타입·산출을 그대로 두고, 받는 쪽은 mix 의 is_a 사본 한 줄과 계보 규칙 하나만 고친다.
- `form` 이 `open`·`summary` 뿐이라 혼합의 「재작성 대상 꼴이 든 원 산출」 검사(mix §31.5)에 걸리지 않는다(서술형만 든 입력은 그대로 받음 — 그 절의 문장).

### 21.9 명령 · 입력 · 출력 · 파라미터 · 검사 · 오류

**소비**(`general`):

| 역할 | 타입 | 필수 | 행위·권리 | 무엇 |
|---|---|---|---|---|
| `qa` | qa_jsonl(원천 하나) | **예** — tool.toml 의 `qa` 항목은 `build` 때문에 `required = false` 이므로 시작 전 검사 `inputs.general_qa_present` 가 집행(spine 은 역할 하나에 `[[consumes]]` 하나) | train, carries | 그 원천의 QA 기록 |
| `clean` | clean_text_jsonl(같은 원천) | 기록에 `doc_ref` 가 하나라도 있으면 필수(`inputs.general_context_present` — dolly) | train, carries | 지문 글 |
| `marks` · `registry` · `registry_final` · `blocklist` · `near_index` | §3.1 과 같음 | 예 | 제어 | 경계 재료 |
| `safety_sheet` | audit_sheet(`sheet --frame safety_label`) | 아니오(Nemotron run 만) | 제어(부모 아님) | 관문 열쇠(21.6) |

**산출**: 역할 **`general_sft`**(소비 역할 이름·`build` 의 `sft` 와 겹치지 않게 — spine 은 parents 의 `from` 을 산출 역할부터 찾음, §4 GE145 교훈) · 타입 `general_sft_jsonl` · parents = `qa`(carries) · `clean`(carries, optional) · `marks` · `registry` · `blocklist`(`build` 와 같은 부모 — `registry_final`·`near_index`·시트는 부모 아님, GE161). 산출 이름(배선 회차): `<원천 산출 머리>-general-sft`(예 `hf-oasst2-general-sft` · `aihub-knowledge-dialog-general-sft`). 시트 산출 `trainset-safety-label-sheet`.

**파라미터**(구현 회차가 pydantic `GeneralParams` 로 — `[parameters]` 는 생성물): 입력 참조 여덟 · `llm_generated_policy` · `unknown_origin` · `near_dup`(셋 다 `build` 와 같은 config 키) · `knowledge_dialog_reference_text`·`knowledge_dialog_reference_loss`(045 run 만 — config `qa.knowledge_dialog_reference_text`·`qa.knowledge_dialog_reference_loss`; **파라미터 이름을 config 잎 이름과 같게** — 혼합의 생산자 기록값 대조가 생산자 resolved_config 의 `knowledge_dialog_reference_loss` 를 찾음 ㉠ `tools/mix/src/pmodel_mix/sftmix.py` `_producer_findings`) · `safety_label_gate`(Nemotron run 만) · `limit`(표본). 원천 시험 분할 제외·잎만·질문당 하나·`REF_SYSTEM_V1`·`GENERAL_SOURCES_V1` 은 계약 상수(D2-0049 — 세부 구현값은 config 에 두지 않음).

**precheck**: `params.outdated` · `params.schema` · `inputs.manifest` · `inputs.general_qa_present` · `inputs.general_context_present` · `inputs.general_source_allowed` · `inputs.registry_same`(§3.1) · `inputs.registry_contains_prior`(B2) · `inputs.near_rules_known`(B4) · `inputs.review_passed`(Nemotron — 21.6) · `inputs.not_sample` · `upstream.revoked` · `rights.train_allowed` · `output.dir_writable` · `output.by_key`.

**postcheck**: 21.8 의 checks 전부 + `split.no_registered_units`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`(독립 재계산 — bm-1 사본) · `artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed`.

**measures**: `trainset.general` = {source, shape, read, kept, dropped{<사유>: n}, by_task{<task_name>: n}, turns{p50, p90, max}, user_chars{p50, p90, p99}, assistant_chars{p50, p90, p99}, hangul_share{<0.1 단위 칸>: n}, origin{<method · model>: n}, safety{refuse, comply}, reference{mode, systems, chars{p50, p90}} | null} · `trainset.boundary`(§7 그대로) · `trainset.review.safety_label`(Nemotron) · `trainset.sample`. 손실 장부 사유 이름: `deleted_path` · `review_rejected` · `not_top_rank` · `prefix_of_kept` · `flagged` · `origin_excluded` · `kind_not_convertible` · `not_acceptable` · `unsafe_response` · `redacted` · `label_source_unknown` · `group_dup` · `test_split` · `think_tag` · `empty_turn` · `review_failed` · `review_pending` + §7 의 경계 이름(이름마다 뜻 · 원천 = §21.16 표). 수지: read = kept + Σ dropped(원천별 — postcheck `trainset.ledger_balanced` 와 같은 뜻을 이 명령에도).

**오류**(recovery 재료 — 무엇이 / 왜 / 어떻게): `source_not_allowed`(input, 2) 「원천 <키> 는 일반·안전 변환 표(`GENERAL_SOURCES_V1`)에 없습니다 — 일반 지시 원천은 사람 결정으로 정한 목록만 받습니다. 레시피 입력을 확인합니다」 · `input_invalid`(input, 2) 「이 명령은 QA 기록 입력(qa)이 필요합니다」 / 「지문이 달린 기록 <n> 건이 있는데 정제 문서(clean) 입력이 없습니다 — 같은 원천의 `<원천>-clean@approved` 를 줍니다」 · `review_mismatch`(config, 2 — §8.3 그대로) · `general_empty`(input, 2) 「원천 <키> 에서 남은 기록이 0 입니다 — 손실 장부(`pmodel show <단계>`)의 가장 큰 사유를 봅니다」.

### 21.10 판 · 호환 · 영향

- 〔구현 판 — 정본 `tools/trainset/tool.toml`, §21.15 · 감사 SM3〕 `contract_version` 5 → **6**(문안을 쓸 때는 「2 → 3」이었으나 판 3~5 를 기출꼴 회차 EX1·EG1·EG2b 가 먼저 씀 — 아래 줄의 「먼저 들어가는 쪽이 판 번호를 쓴다」 규칙대로), `commands` += `general`. `[compat] commands = ["build", "verifiers", "sheet", "cpt", "exam"]` 그대로(`exam` 은 EG 회차가 더한 것) — 기존 명령의 출력 규칙은 바뀌지 않음(sheet 는 새 틀 `safety_label` 만 더하고 기존 틀의 산출은 바이트 같음). 증거: 기존 fixture 산출 content_id 가 판 6 코드에서 같음 · 커밋 전후 `pmodel status --stage` 대조(§21.15 — 법령 build·cpt·exam 「끝남(호환 — 지금 판 6)」).
- 〔옛 문안 — 이력〕 ~~`contract_version` 2 → 3 · `[compat]` 넷 그대로~~. 검증기 새 판 회차 T-vf(§20)와 같은 도구 — 먼저 들어가는 쪽이 판 번호를 쓰고, 뒤 회차는 다음 번호(장부 먼저).
- **types.toml**: 새 타입 하나(위 21.8 — 정본은 types.toml). `sft_jsonl` 은 그대로.
- **영향받는 도구**: trainset(G1 — 코드) · mix(G3 — is_a 사본 한 줄 · 계보 규칙 · 시험 — mix.md §34.2) · eval(없음 — `gennear` 의 `near_sft` 역할은 is_a 하위를 받음, eval §21.2.7 (마)) · respgen(~~없음 — 이 산출을 받지 않음~~ 〔2026-11-23 사람 결정 D2-0662 ①〕 새 명령 `selfgen` 이 일반 지시 원천 다섯의 이 산출을 받아 C 갈래 출발 모델의 자기 생성 응답을 냄 — `docs/tools/respgen.md` §21, 이 도구의 코드·산출은 그대로) · sft(없음 — system 발화는 이미 렌더함 ㉡ sft.md §4.3).

### 21.11 구현 회차와 어림(코드 없음 — 조율자가 순서를 정함)

| 회차 | 맡음 | 내용 | 어림 |
|---|---|---|---|
| **G1** | tool-builder trainset(+ test-engineer 의 types 한 커밋) | types `general_sft_jsonl` · tool.toml(판 3·consumes `safety_sheet`·produces `general_sft`·precheck·measures·errors) · `general` 다섯 꼴 · bm-1 사본 · 경계 재사용 · `sheet --frame safety_label` · 단위 시험 · **실데이터 건조 실행**(원천마다 그림자 출력 루트 — output/ 에 쓰지 않음, 21.3 표와 대조) · 호환 증명 | 1.5 실작업일 |
| **G2** | test-engineer | 수용 시험 TS-G1~G12(21.13) · bm-1 사본 대조 · 계약 시험(types·tool.toml 일치) | 0.5 실작업일 |
| **G3** | tool-builder mix | is_a 사본 · `record.lineage` 의 하위 타입 규칙 · 시험(mix.md §34.2) | 0.3 실작업일 |
| **G-rev** | 조율자 + 두 판정 에이전트 | Nemotron 시트 표본 실행 → 두 에이전트 판정(층 셋 × 100 = 300 행 × 2) → 판정 파일 커밋 → config 경로·sha | 0.5 실작업일 |
| **G-w** | contract-designer | 레시피 단계 여덟(`trainset_general_<원천>` 일곱 · `trainset_safety_label_sheet`) · config 실키(cf1 선언) · 혼합 둘의 `human` 에 일곱 산출 · Q2-238 값 | 0.3 실작업일 |
| 〔G-w 진행 2026-11-30〕 | contract-designer | **배선함**: `trainset_general_` + `hf_oasst2`·`hf_dolly15k`·`hf_aya`·`hf_magpie_ko_reasoning`·`aihub_knowledge_dialog`·`hf_square` 여섯(연구 흐름 uses 에도 — 입력 = 반입 산출 승인판, dolly 만 정제 산출 · 045 만 참고 자료 두 값). **주석(보류)**: `trainset_safety_label_sheet`·`trainset_general_hf_nemotron_safety_ko`(설정 `trainset.safety_label_gate`·`trainset.sheet_frames.safety_label` 없음 — 판정 파일 G-rev 뒤 실키·cf1) · 혼합 둘의 `human` 일곱 줄(사람 결정 D2-0826 ④ — 다음 실험부터; 지금 이으면 혼합 열쇠가 바뀌고 단계 전체 「막힘」). 그래서 §21.14 ③ 의 레시피 시험 「출력 ⊆ 혼합 입력」은 혼합 입력을 되살릴 때 함께 | — |

합 약 3 실작업일(Q2-235 의 어림 2~3일과 같은 크기). **실행 비용**: CPU 만 · 모델 호출 0 · 가장 큰 입력이 SQuARe 13.9만·Magpie 11.2만 기록이라 원천마다 수 분(근접 색인 대조 포함 — 구현 회차 건조 실행이 잼). GPU 줄(응답 재작성·사전학습 시범)과 겹쳐 돌릴 수 있음. **실행 순서**(원칙 10 — 표본 먼저): 원천마다 `pmodel run trainset_general_<원천> --limit 1000` → 보고 → 전체 → 승인 · Nemotron 은 `trainset_safety_label_sheet` → 판정 → config → 시트 다시 → Nemotron 전체 → 승인 → 혼합.

### 21.12 선행 연구 비교(원칙 11 — 짧게)

- **OpenAssistant(Köpf 외 2023)**·이를 쓴 지시학습(Guanaco 등)은 사람 순위의 **최선 응답 스레드만** 학습에 쓰는 것이 관행 — 21.4 ① ⓒ 와 같은 뜻. 우리는 경로 잎만 남겨 같은 발화의 반복을 더 줄였다.
- **안전 지시학습**: 위험 요청에 대한 안전한 응답과 무해 요청 수행을 함께 넣어 과잉 거절을 막는 것이 표준(Bianchi 외 2024 「Safety-Tuned LLaMAs」 — 소량 안전 예시로 충분, 너무 많으면 과잉 거절). D2-0068 ④ 의 「3% · 거절 : 무해 수행 1:1」이 같은 방향이고, 이 계약은 그 가름을 **요청 쪽 원천 라벨**로 한다(응답 글을 휴리스틱으로 판정하지 않음 — v1 교훈).
- **참조문을 입력에만**(045): 검색 근거를 맥락으로 주고 응답에만 손실을 두는 꼴은 검색 보강 대화 학습의 일반 꼴(RAG 지시학습) — 제3자 기사 문장을 모델이 외워 내지 않게 하는 D2-0102 ⑦ 의 뜻과 맞음.

### 21.13 수용 시험(test-engineer 몫 — 문안)

TS-G1 oasst2 경로 셋(최선 잎·순위 1 형제·앞부분)에서 잎 하나만 남고 사유가 `not_top_rank`·`prefix_of_kept` · TS-G2 `forbidden_self_intro_regex` 표식 기록이 빠짐(음성 대조: 표식을 지우면 남음) · TS-G3 dolly 지문 기록의 user 가 지시 + 빈 줄 + 지문이고 `meta.qa.question` 은 지시만 · TS-G4 045 끝 user 발화를 떼고 참조문이 system 하나로 맨 앞, `knowledge_dialog_reference_text = exclude_until_rights_confirmed` 면 system 없음 · 산출 resolved_config 의 `knowledge_dialog_reference_loss` 를 mix 가 읽어 다르면 `producer_config_mismatch` · TS-G5 SQuARe 수용 「0」 빠짐·같은 질문 둘 중 작은 id · TS-G6 Nemotron 가림·증강(llm_assisted)·라벨 출처 없음 빠짐, prompt_label 로 refuse/comply · TS-G7 관문 판정 파일 없음 → Nemotron 전부 `review_pending`, 한 층만 기준 초과 → 그 층만 `review_failed` · TS-G8 `<think>` 든 응답 빠짐 · TS-G9 표 밖 원천 → `source_not_allowed`, 아무것도 쓰지 않음 · TS-G10 차단 목록 `question` 열쇠가 045 의 셋째 사용자 발화와 같으면 그 대화가 빠짐(bm-1 사본 — mix 사본과 같은 열쇠) · TS-G11 `general_sft_jsonl` 산출을 mix `human` 이 받음(is_a — G3 뒤) · TS-G12 판 2 fixture 네 명령 산출 content_id 불변(`[compat]`).

### 21.14 v1 에서 가져온 것 · 버린 것(D2-0054 — ㉠ 직접 읽음: `dsm/pipeline/stages/s02_clean/run.py` 의 지시 쌍 정제 단위(「sft — 질문·답 쌍의 정제」·`sft_extract`) · `dsm/pipeline/stages/s06_assemble/run.py` `_unit_sft_assemble`)

- **가져온 것**: ① 원천 꼴 대응표를 두고 **표에 없는 꼴은 지어내지 않고 빼며 센다**(v1 `sft_extract` — 모르는 모양은 격리·서명 셈) → `GENERAL_SOURCES_V1` · `kind_not_convertible`. ② 외부 지시 원천이 차단 대조를 **우회하지 않게**(v1 `_unit_sft_assemble` 머리 「s01 산출을 직접 읽으면 외부 풀이 decontam 을 우회한다」) → 이 명령도 경계 B1~B6 을 지나고, 혼합이 bm-1 로 다시 대조. ③ 「새 산출 자리를 만들 때마다 조립이 읽는 목록을 함께 고친다」(같은 머리 — 만들어 놓고 가져가는 곳이 없던 사고) → 배선 회차 G-w 가 혼합 `human` 에 일곱 산출을 넣고 레시피 시험이 「`trainset_general_*` 출력 ⊆ 혼합 입력」을 본다.
- **버린 것**: v1 `sft_extract` 는 대화 꼴에서 **첫 사용자 발화와 답 하나만** 뽑아 다턴을 버렸다 — 이 계약은 대화를 그대로 옮긴다(045 는 발화 수 중앙 20). v1 의 원천을 가로지른 중복 제거(재가공본 ↔ 원본)는 지금 원천 목록에 재가공본이 없어 두지 않는다(같은 질문 묶음 안 하나만 — 21.4 ④⑤).

### 21.15 구현 기록(회차 TS-general, 2026-11-30 · tool-builder — 감사 D2-0825 ①)

계약 판 6(문안의 「판 3」 — 판 3~5 를 다른 회차가 먼저 씀)으로 구현: `general.py`(원천 → 꼴 표 `GENERAL_SOURCES_V1` · 꼴 다섯 · 거름 사유 23 · measures) · `generalcmd.py`(명령·시작 전·사후 검사·Nemotron 관문·`sheet --frame safety_label`) · `_vendor/mixbm`(혼합 bm-1 기계 사본) · 타입 `general_sft_jsonl`(types.toml — §21.8 문안 그대로, 설계자 확인 표시) · tool.toml `toolspec --write`/`--check` 통과 · `[compat]` 로 기존 명령 산출은 그대로(㉠ status: 법령 build·cpt·exam 이 「끝남(호환 — 지금 판 6)」). 설계 범위 안의 결정 하나: 사후 검사 `trainset.no_absolute_paths` 는 general 판에서 **두 조각 이상 경로만** 찾는다(공통 판은 홈 디렉터리 「/root」 도 찾아 oasst2 대화 글 속 명령 예시에 오탐 — 출력 루트·저장소 루트는 그대로 잡음, 단위 시험에 음성 대조). 실데이터 건조 실행(㉠ 2026-11-30, 승인 반입 산출 · 진짜 출력 루트에 쓰지 않음 · 사후 검사 자기 항목 전부 통과): oasst2 읽음 40,501 → 남음 5,538(순위 최선 아님 29,173 · 남은 것의 앞부분 2,977 · 지운 경로 1,910 · 검토 거절 888 · 표시 12 · 가림 3) · dolly 15,011 → 14,628(가림 383) · aya 4,555 → 4,549 · Magpie 112,471 → 112,466 · 045 16,449 → 16,449(참고 자료 system 맨 앞) · SQuARe 139,854 → 28,143(전부 거절 — §21.4 ④ 의 「수행 0」과 같음; 질문만 51,197 · 수용 아님 46,028 · 같은 질문 8,609 · 시험 분할 5,874 · 평가 근접 3) · Nemotron 42,393 → 0(관문 판정 파일 없음 → 관문 앞 후보 10,264 전부 `review_pending` — 층: 거절·배심 4,638 · 수행·사람 4,016 · 수행·배심 1,610; 실제 run 은 판정 전까지 `general_empty`). 받는 쪽 mix G3(mix.md §34.2): `typechecks.IS_A` 한 줄 · `CONTEXT_LINEAGE_TYPES_V1` 로 지문 기록만 `record.lineage`(시작 전·사후 둘 다) — 계약 판 11 그대로(같은 판 안 보강), 기존 입력 산출 바이트 불변(㉠ sft fixture 산출 해시가 고치기 전후 같음). 정식 수용 시험 TS-G1~G12 · MX-G1~G4 는 test-engineer 몫(자기 시험: trainset 20 · mix 6).

### 21.16 손실 장부 사유 23 — 이름 · 뜻 · 어느 원천(ux D2-0845 4-3, 2026-11-30)

`pmodel show <단계>` 의 measure `trainset.general.dropped` 에 나오는 이름. 정본 = 코드 `tools/trainset/src/pmodel_trainset/general.py` 의 `GENERAL_DROPS`(17)·`BOUNDARY_USED`(6) — 이름을 더하거나 빼면 이 표도 함께 고친다. 판정자는 모두 원천이 적어 둔 칸이다(§21.4). 수지: 읽음 = 남음 + Σ 사유(원천별).

| 단계 | 이름 | 뜻 | 어느 원천에서 나나 |
|---|---|---|---|
| 원천 규칙 | `excluded_upstream` | 앞 단계(반입·정제)가 이미 뺀 기록(기록의 제외 사유 칸이 있음) | 모두 |
| 원천 규칙 | `deleted_path` | 대화 경로의 메시지 가운데 원천이 「삭제」로 적은 것이 있음 | oasst2 |
| 원천 규칙 | `review_rejected` | 대화 경로의 메시지 가운데 원천 검토를 통과하지 못한 것이 있음 | oasst2 |
| 원천 규칙 | `not_top_rank` | 답 메시지가 사람 순위의 최선(1위)이 아님 — 같은 질문의 덜 좋은 답 | oasst2 |
| 원천 규칙 | `kind_not_convertible` | 기록 꼴이 변환표에 없음(예: 응답 없이 질문만 있는 기록) | SQuARe · Nemotron |
| 원천 규칙 | `not_acceptable` | 주석자 셋의 다수결 수용 판정이 「수용」이 아님 | SQuARe |
| 원천 규칙 | `unsafe_response` | 응답 라벨이 「안전」이 아님 | Nemotron |
| 원천 규칙 | `redacted` | 요청 글이 가려져 있음(원천 표식) | Nemotron |
| 원천 규칙 | `flagged` | 기록 표식이 붙음 — 마지막 턴 삭제 · 마지막 턴 검토 거부 · 금지 모델 자기소개 붙여넣기 | 주로 oasst2 |
| 원천 규칙 | `origin_excluded` | 생성 출처가 받는 값(사람 · 허용 모델 생성) 밖 — 사람 검토 없는 모델 보조 생성 · 금지 모델 생성(§21.5) | 모두(예: Nemotron 거절 증강 응답) |
| 원천 규칙 | `test_split` | 원천의 시험 분할 — 나중 평가 길을 남기려고 뺌(§21.4 ⑥) | SQuARe · Nemotron |
| 원천 규칙 | `label_source_unknown` | 거절 · 수행 칸을 원천 라벨로 정할 수 없음(질문 묶음의 민감 라벨 없음 · 갈림, 응답 라벨 출처 빈 칸) — 보수 쪽으로 뺌 | SQuARe · Nemotron |
| 변환 | `empty_turn` | 빈 발화, 또는 역할 순서(첫 발화 사용자 · 끝 발화 답 · 번갈음)를 맞출 수 없음, 지문이 빈 글 | 모두 |
| 변환 | `think_tag` | 답 글에 생각 표지(`<think>`)가 있음(§21.4 ⑦) | 모두(건조 실행 0) |
| 묶음 | `prefix_of_kept` | 남은 다른 대화 경로의 앞부분 — 잎 경로만 남김(같은 발화를 여러 번 학습하지 않게) | oasst2 |
| 묶음 | `group_dup` | 같은 질문 묶음에 남은 기록이 여럿 — 기록 id 가 가장 작은 하나만 남김 | SQuARe · Nemotron |
| 경계 | `held_out` | 보존 목록(v0) 단위에 걸림(§7 B1) | 모두(일반 원천은 보통 0) |
| 경계 | `held_out_v01` | 보존 목록(v0.1) 단위에 걸림(§7 B2) | 모두(보통 0) |
| 경계 | `blocklist` | 차단 목록(v0.1)과 사용자 발화가 맞음(§7 B3 — 발화마다) | 모두 |
| 경계 | `eval_similar` | 봉인 평가 문항과 근접(§7 B4 — 발화마다) | 모두(건조 실행: SQuARe 3) |
| 경계 | `marked` | 정제 표시 겹에 걸림 — 평가 겹침 · 위생 실패 · 가림 표지 남음 등(§7 B5) | 모두 |
| 관문 | `review_failed` | 안전 라벨 검수에서 채택되지 않은 층의 기록(§21.6) | Nemotron |
| 관문 | `review_pending` | 검수 판정 파일이 설정에 아직 없음 — **판정 기다림**(실패가 아님. 이것뿐이면 실행은 `general_empty` 로 멈춤 — 시트를 판정해 `trainset.safety_label_gate` 에 경로 · sha 를 적은 뒤 다시) | Nemotron |

## 22. 판 N 문안 — 기출꼴 문항 `exam`(사람 결정 D2-0689 ① · D2-0690 · D2-0693 · D2-0694, 계약 문안 2026-11-25 — 구현 회차 EX1~EX3 대기)

> **왜**: 1차 보고서 판단(D2-0689) — 사전학습은 지식을 넣지만 기출 점수는 「기출꼴로 꺼내는」 지시학습이 정한다. 우리 지시학습 자료에는 경찰 기출의 꼴(서술문 보기 넷 가운데 틀린/맞는 것 고르기)이 없다 — 지금 4지는 짧은 값을 고르는 꼴뿐이다(조문 번호·수치·참조조문·죄명 — §5 T2′·T9, §19.15). 사람은 「규칙판 먼저(원문에서 정답 확정)」·「생성된 기출꼴 문항의 품질을 조심」(D2-0689)을 정했고, 외부 기출(공무원·자격시험)은 쓰지 않는다(D2-0693) → **공급은 우리 판례·조문 원천의 규칙판 하나**다. Qwen·Gemma 공용(D2-0690 G1 — 글 산출이라 토크나이저와 무관).
> **범위**: 이 절은 계약 문안이다 — 코드·tool.toml·types.toml·config·레시피는 구현 회차(§22.13)가 옮긴다. 기존 명령(build·verifiers·sheet 의 기존 두 틀·cpt·general)의 출력 규칙은 바꾸지 않는다.
> **원칙**(D2-0213·D2-0464 그대로): 참 문장 = 원천 원문 한 문장 그대로, 거짓 문장 = 코드가 **한 자리만** 바꾼 것(무엇을 무엇으로 바꿨는지 레코드에 적음), 정답은 그 기록에서 확정, 모델 호출 0. 규칙으로 참·거짓을 확정하지 못하는 단위는 버리고 이름별로 센다(생성으로 넘기지 않음 — D2-0092 ①).
> **봉인 규칙**(D2-0691): 이 계약을 짓는 동안 봉인 평가 몫(2026 최종 418 · 2022~25 최종 996 · 봉인 보조 1,000)과 개발 기출 299·505 의 원천 파일·문항 글을 읽지 않았다. 목표 꼴 수치는 장부 D2-0689 의 집계(㉢ — 그 장부 줄 직접 확인)와 조사 문서 §1 표(㉢ — `docs/research/2026-11-25_exam-shape-sources.md` 직접 확인)뿐이다. 구현·검수 회차도 같다 — 문항 글 대조는 기존 근접 색인(B4, 봉인분은 내용 열람 없이 지은 색인)으로만 한다.

### 22.1 한 줄 요약

`trainset exam` — 원천 하나(법령 또는 판례) → 그 원천의 **기출꼴 4지 지시학습 기록**(새 타입 `exam_sft_jsonl`, `sft_jsonl` 의 하위). 발문 = 「…에 관한 설명으로 가장 적절하지 **않은** 것은?」(약 2/3) · 「…가장 적절한 것은?」(약 1/3), 보기 = 판결요지·조문 한 문장(참) 또는 그 한 자리 변형(거짓), 응답 = 보기별 「옳음/틀림 + 근거(거짓 보기는 「원문은 …」)」 + 마지막 줄 `답: <문자>` — **결정적으로 지은 응답이라 응답 재작성(respgen)을 거치지 않는다**(§22.8). 변형 꼴마다 두 에이전트 표본 검수를 넘긴 꼴만 낸다(§22.9).

### 22.2 자리 — 왜 trainset 의 새 명령·새 타입인가(설계 범위 안의 결정 — 장부 기록 요청)

| 안 | 판단 |
|---|---|
| **trainset 새 명령 `exam` + 새 타입 `exam_sft_jsonl`(is_a `sft_jsonl`)** | **고름.** 재료(정제 판례·법령)·경계 B1~B7·근접 색인·검수 시트 관문(§5.9)·4지 정답 자리 규칙(§19.15)·답 꼴 꼬리 정본(doctasks `RL_TAIL`)이 모두 이 도구에 있다. 원천별 run(권리 최솟값 전파 — build·cpt 와 같은 이유). |
| `build` 에 과제 하나 더함(`sft_jsonl` 그대로) | 버림 — 꼴이 `mcq` 라 mix 가 「재작성 안 된 객관식」으로 거부(`response_form_unmet` — mix.md §31.5 ③). 피하려면 respgen 의 원 응답 유지 표(`KEEP_TASKS_V1`)에 과제를 더해야 하는데 그 표는 respgen 의 `derivation_key` 재료(`CONST_VERSIONS.keep_tasks`)라 **끝난 재작성 run 전부가 낡는다**(GPU 재실행). 또 build 의 `tasks` 설정 목록에 더하면 끝난 build run 이 「낡음: 설정 변경」. |
| `sft_jsonl` 의 꼴 목록에 새 값(예 `stmt_mcq`)을 더해 재작성 검사 밖으로 | 버림 — 꼴 목록은 respgen `typechecks.ENUMS` 에 사본이 있고 계약 시험이 대조 → respgen 소스가 바뀌어 같은 낡음. 또 「객관식인데 꼴 이름으로 검사를 피함」은 조용한 우회다. |
| 새 타입 + mix 의 꼴 검사에 **타입 수준 면제**(생산자가 답 줄을 보증 — §22.8) | 고름(위 첫 줄과 한 몸). 면제의 근거가 선언(`requires = ["response.answer_line_gold"]` → 생산자 사후 검사가 자동으로 검사)에 있어 우회가 아니다. 바뀌는 곳 = mix 의 is_a 사본 한 줄 + 면제 한 조건(§22.11). |

### 22.3 재료 범위와 경찰 몫 — 판정자는 원천 칸

| 원천(run) | 입력 | 재료 단위 | 범위(판정자 = 원천이 적어 둔 칸) |
|---|---|---|---|
| 법령 `trainset_exam_law` | `clean` = law-clean | 조 본문의 문장(항·호 머리표 뗌, 부칙·별표·삭제 조 밖) | 원천 칸 `metadata.src.법령ID` 가 **경찰 출제 법령 목록**(config `sft.mix.police_statute_ids_path` — 사람 결정 D2-0628 ① 의 164, sha 고정)에 있음 |
| 판례 `trainset_exam_precedent` | `clean` = precedent-clean · `statute` = law-clean(주제 이름·장 구조) | `## 판결요지` 의 문장(`[n]` 항목 → 「다.」 문장) | 원천 칸 `metadata.src.사건종류명` ∈ {형사, 일반행정} **이고** `## 참조조문`(원천 칸 `src.참조조문` 과 같은 글)에서 읽은 법령 이름 가운데 하나 이상이 위 목록에 있음 |

- 목록 파일은 mix 가 이미 읽는 것과 같은 파일·같은 sha(값 한 곳 — D2-0049). 이 명령은 파라미터 `police_statute_ids_path`·`police_statute_ids_sha256` 으로 받아 시작 전에 sha 를 대조한다(`inputs.statute_ids_sha` → 기존 오류 `input_invalid`).
- 과목 범위(헌법·경찰학·형사법·형사소송법·형법·경찰행정학·경찰실무·범죄학) 가운데 **범죄학과 헌법재판소 결정은 규칙판 재료가 없다**(판례 원천에 헌재 결정 없음, 범죄학은 법령·판례 밖) — 생성 몫 자리(§22.12)로 남긴다. 헌법은 헌법 조문과 헌법 조를 참조조문에 든 형사·일반행정 판례로만 들어온다.
- **경찰 몫**: 위 범위 안에서만 지으므로 기록 전부가 몫 이름 하나(`exam_style`)를 단다. 그 이름을 경찰 몫으로 셀지는 사람 값이다 — mix 의 덧붙임 목록 `sft.mix.police_share_extra_targets` 에 넣는 것(기존 목록 `police_share_targets` 에 넣으면 그 목록을 파라미터로 받는 trainset·sftgen 21 단계가 낡음 — mix.md §33.2 ①). 이 명령의 파라미터 `share_tags_known` ← 그 덧붙임 목록(casegen 선례 — mix 의 생산자 기록값 대조 짝). 범위·몫은 **§22.14 [가]** 로 올린다.

### 22.4 참 문장 — 자르기와 자족성(규칙 판 `ex-true-1`, 계약 상수)

1. **자르기**: 판례 = 판결요지를 `[숫자]` 표지로 항목으로 가른 뒤 「다.」 + 공백에서 문장으로. 법령 = 조 줄에서 조 머리(「제N조(제목)」)·항 번호(①…)·호 번호(「1.」)·목 번호(「가.」)를 떼고 같은 규칙. 문장 = 원문 `[start, end)` 코드포인트 구간(NFC — 레코드에 그대로).
2. **길이**: 40 ≤ 글자 ≤ 160(`EX_LEN_V1`). 기출 보기 평균 89~101자(㉢ 위 조사 §1)에 맞춘 창 — **자르거나 줄이지 않는다**(원문 그대로가 참의 근거). 200 까지 넓히면 판례 재료가 약 1.35 배(§22.10) — 넓힐지는 표본 건조 실행 뒤 설계 범위에서 정함(값은 상수).
3. **자족성**(어기면 빼고 셈):
   - 첫 낱말이 지시어·이음말 목록 `EX_ANAPHORA_V1` — 「이·그·위·이러한·그러한·위와 같은·이와 같은·그와 같은·따라서·그러므로·한편·또한·다만·그런데·나아가·이 경우·이때·전항·같은 항·동조·동항·제N항」 → `not_self_contained`.
   - 사건 고유 지시 `EX_CASE_REF_V1` — 「원심·이 사건·상고·소론·위 법리·앞서 본」 → `case_ref`(D2-0464 — 사건 고유의 날짜·이름은 묻지 않음).
   - 법령: 「다음 각 호」·「각 호의 어느 하나」(목록 없이는 뜻이 비는 머리 문장) → `list_header`. 「이 법」·「이 영」은 둠(발문이 법령 이름을 댐).
   - 「다.」로 끝나지 않음(표 줄·줄 잘림) → `not_sentence`.
4. **머리말**: 판례 문항은 발문 끝에 「(다툼이 있는 경우 판례에 의함)」을 붙인다(기출 관행). 보기 글에는 머리말을 넣지 않는다(원문 그대로). 법령 문항의 발문은 법령 이름(`src.법령명_한글` 그대로)을 댄다.
5. **주제**(`topic_key` — 한 문항 = 한 주제, §22.6): 법령 = 법령 문서(법령ID). 판례 = 참조조문에서 읽은 **목록 안 첫 조**의 (법령, 장) — 장은 `statute` 의 그 법령 문서 장 머리(「제39장 사기와 공갈의 죄」)에서, 장이 없는 법령은 (법령, 조). 발문의 주제 글 = 장 제목(「사기와 공갈의 죄」) → 없으면 조 제목 → 없으면 「<법령> 제N조」. 조 열쇠 정규화는 §5.5 `article-1` 그대로.

### 22.5 거짓 문장 — 통제된 변형(규칙 판 `ex-edit-1`, 계약 상수 표 `EX_EDITS_V1`)

모든 변형의 공통 조건(하나라도 어기면 그 변형 후보를 버림):

- **한 자리**: 원문과 다른 곳이 정확히 한 구간(`edit.at = [start, end)` 원문 좌표, `from` = 원문 그 구간 글, `to` = 바꾼 글).
- **부정 표지를 더하지 않음**: 부정 형태소 셈(`EX_NEG_RE_V1` = 「않·아니·없·못」, 단 「뿐(만) 아니라」·「아니라」 대조 구문과 「면할 수 없」은 셈 밖 — §19.15 `charge_choice` 의 `negated` 규칙과 같은 예외)이 `to` 에서 `from` 보다 많으면 버림. 즉 **「않는다」를 넣어 만드는 거짓 보기는 없다**(Schuster et al. 2019 — 부정 표현이 「거짓」 정답과 상관하면 모델이 법이 아니라 「않」을 배움). 사후 검사가 다시 셈(`exam.edit_single_site`).
- **다른 곳이 같은 말을 하지 않음**(참일 수 있는 거짓 배제 — `edit_true_elsewhere`): 대조 풀 = 법령 문항은 그 법령 문서 전체 문장, 판례 문항은 같은 주제(장)의 모든 판례 판결요지 문장 + 그 주제 법령 문서. ① 바꾼 문장 전체(NFKC·공백 제거)가 풀에 있으면 버림 ② 바꾼 자리를 담은 **절**(앞뒤 가장 가까운 「,」·문장 끝 사이)의 바꾼 글이 풀의 어느 문장에 들어 있으면 버림 ③ 값 바꾸기는 바꾼 값이 같은 조(판례는 같은 문서) 글에 이미 있으면 버림(§19.15 `value_choice` 의 근거 범위 대조와 같음).
- **원문이 이미 쓰인 보기와 겹치지 않음**: 거짓 보기의 원 문장은 같은 문항의 참 보기로 쓰지 않는다(둘이 나란히 있으면 「거의 같은 두 보기 중 하나가 답」 단서).

| 변형 꼴 | 원천 | 바꾸는 자리 → 바꾸는 값 | 거짓이 확정되는 조건(공통 조건 밖) | 버림 이름 |
|---|---|---|---|---|
| `value` 숫자·기간 | 법령 | 수치+단위 하나 → **같은 법령 문서 안**의 같은 단위·자릿수 다른 값(해시 순 첫째) — §19.15 `value_choice` 의 후보 규칙·`split_number`·「0N년」 거름 그대로 | 지어낸 값(×2·÷2) 없음 | `no_value_site` · `split_number` |
| `modal` 재량↔기속 | 법령·판례 | 문장 끝 술어 「할 수 있다」↔「하여야 한다」(「해야 한다」 포함) — 표 `EX_MODAL_V1` | 바꾼 자리가 **마지막 절의 술어**일 때만. 같은 절에 「다만」 단서가 있으면 버림(단서가 반대 양태를 정하는 꼴이 흔함) | `no_modal_site` · `modal_proviso` |
| `conj` 요건 「및」↔「또는」 | 법령 | 조건 절(문장 머리 ~ 첫 「경우」·「때」) 안의 「및」·「또는」이 **딱 하나**일 때 그것을 반대로 | 조건 절 밖이거나 둘 이상이면 버림(목록 「A 및 B 를 정한다」는 참·거짓이 갈리지 않음). **확정성이 가장 약한 꼴 — 검수 관문(§22.9)이 꼴째 채택·탈락을 정함** | `no_conj_site` |
| `agent` 주체·기관 | 법령·판례 | 주어 자리(뒤에 「은·는·이·가」) 기관 이름 하나 → 닫힌 표 `EX_AGENTS_V1` 의 **같은 무리** 다른 이름(해시 순): 경찰 조직(경찰청장·시·도경찰청장·경찰서장·국가경찰위원회·시·도자치경찰위원회·행정안전부장관) · 수사·재판(검사·사법경찰관·사법경찰리·검찰총장·법원·판사·지방법원판사) · 행정(대통령·국무총리·행정안전부장관·관계 중앙행정기관의 장) | 원 이름이 「또는·및·과·와·ㆍ」로 다른 기관과 묶여 있으면 버림(공동 권한). 바꾼 이름이 같은 조(판례는 같은 문서)에 주어로 나오면 버림 | `no_agent_site` · `agent_joint` |
| `antonym` 결론 뒤집기 | 판례(법령도 받음) | 마지막 절 술어의 반의어 짝 `EX_ANTONYMS_V1`: 적법↔위법 · 유효↔무효 · 기속↔재량 · 고의↔과실 · 직접↔간접 · 허용↔금지 · 포함↔제외 — **두 쪽 다 부정 표지 없는 짝만** | 마지막 절에 짝 낱말이 딱 하나 | `no_polarity_site` · `polarity_ambiguous` |
| `neg_drop` 부정 걷어내기 | 판례·법령 | 마지막 절 술어의 부정을 걷어냄(표 `EX_NEG_DROP_V1`): 「…지 아니한다/않는다」→「…한다」 · 「…할 수 없다」→「…할 수 있다」 · 「…라고 볼 수 없다」→「…라고 볼 수 있다」 · 「…에 해당하지 아니한다」→「…에 해당한다」 | 마지막 절에 부정 자리가 딱 하나(대조 구문은 셈 밖). 넣기(긍정→부정)는 없음(공통 조건). 이 꼴만 쓰면 「긍정문이 거짓」 단서가 생기므로 문항 고르기가 부정 표지 균형을 지킴(§22.7 ②) | `no_polarity_site` · `polarity_ambiguous` |
| `penalty_swap` 다른 조 벌칙 끼워 넣기 | 법령 | 벌칙 구(「N년 이하의 징역 … 처한다」 꼴 전체) → **같은 법령의 다른 조** 벌칙 구 가운데 글이 다른 것(해시 순) | 원 조의 구성요건 글(벌칙 구 앞)이 다른 조에도 있으면 버림(같은 행위의 가중·감경 조) · 바꾼 벌칙 구가 원 조에 이미 있으면 버림 | `no_penalty_site` · `penalty_shared` |
| `charge` 다른 판례 죄명 끼워 넣기 | 판례 | 「<죄명>죄」 하나 → 같은 주제(장) 판례들의 사건명 칸 죄명 풀에서 다른 죄명 — §19.15 `charge_choice` 의 풀 규칙(빈도 창·부분 문자열 관계 제외)·`multi_charge`·`negated` 그대로 | 바꾼 죄명이 그 판결요지 문서 글에 나오면 버림(상상적 경합 등 사실상 참) | `multi_charge` · `negated` · `too_few_options` |

- 조사 문서와 지시문이 든 「다른 조·다른 판례 **문장** 끼워 넣기」는 **문장 통째로는 거짓 재료가 아니다** — 다른 조의 참 문장은 여전히 참이라 「가장 적절하지 않은 것」의 정답이 원문에서 확정되지 않는다. 그래서 끼워 넣기는 **구성 부분**(벌칙 구 — `penalty_swap`, 죄명 — `charge`)으로만 들이고, 문장 통째 섞기는 「같은 주제 안 서로 다른 조·판례에서 참 보기 셋을 고름」(§22.6)으로 쓴다.
- 표(`EX_MODAL_V1`·`EX_AGENTS_V1`·`EX_ANTONYMS_V1`·`EX_NEG_DROP_V1`)는 계약 상수다(설정에 두지 않음 — D2-0049). 구현 회차가 실데이터 건조 실행 표본으로 다듬고 판을 올린다(`ex-edit-1` → `-2`). 꼴을 더하거나 빼는 것은 판 올림 + 장부.
- 〔EX2 — §22.32.2: 다섯 꼴(`value`·`penalty_swap`·`agent`·`antonym`·`neg_drop`)에 「한 문장 안 모순 금지」 검사 `EX_COHERE_V1`(규칙 판 `ex-edit-6`) · 문항 단위 I1(`ex-item-5`) · `EX_AGENTS_V1` 수사·재판 무리를 둘로 나눔〕

### 22.6 문항 짓기(규칙 판 `ex-item-1`)

1. **주제 묶음**: 같은 `topic_key` 의 참 문장 후보를 `sha256("exsel:<seed>:<문장 열쇠>")` 순으로 줄 세움. 문장 열쇠 = `"<doc_id>#<start>-<end>"`. 서로 다른 문서(판례)·서로 다른 조(법령)가 넷 미만인 묶음은 버림(`group_too_small`).
2. **발문 꼴**: 문항마다 `sha256("exstem:<seed>:<문항 첫 문장 열쇠>") mod 3` 이 0·1 이면 부정 발문(`neg`), 2 면 긍정 발문(`pos`) — 기대 2/3 : 1/3(D2-0689 실측 부정 발문 64~69%와 같은 방향 ㉢). 발문 글은 꼴마다 셋 가운데 해시 순 하나(`EX_STEM_V1` — 부정: 「가장 적절하지 않은 것은?」·「옳지 않은 것은?」·「가장 옳지 않은 것은?」 / 긍정: 「가장 적절한 것은?」·「옳은 것은?」·「가장 옳은 것은?」) — 앞에 「<주제>에 관한 설명으로 」, 판례면 뒤에 「 (다툼이 있는 경우 판례에 의함)」.
3. **보기**: `neg` = 참 셋 + 거짓 하나(넷째 문장의 변형), `pos` = 참 하나 + 거짓 셋(서로 다른 세 문장의 변형, 가능하면 서로 다른 변형 꼴). 네 보기의 출처는 서로 다른 문서(판례)·조(법령). 변형이 여럿 가능한 문장은 `EX_EDITS_V1` 표 차례 가운데 해시 순 첫 가능한 꼴.
4. **재사용 상한**: 한 원 문장은 많아야 두 문항(`EX_USE_MAX_V1 = 2`), 한 문항 안에는 한 번. 한 원천 문서가 내는 문항은 많아야 셋(`EX_PER_DOC_V1` — §19 의 단위당 상한과 같은 뜻).
5. **정답 자리**: `sha256("expos:<seed>:<문항 id>") mod 4` → A~D(§19.15 와 같은 규칙), 나머지 보기는 해시 순.
6. **문항 id**(순번 없음): `"exam:<source>:<topic_key>:" + sha256(발문 꼴 + "|" + 네 보기 열쇠(문장 열쇠 + 변형이면 ":<꼴>:<at>")를 정렬해 이은 글)[:16]`.
7. **양 상한**: 파라미터 `max_items`(정수 | null — null 은 전부). 넘치면 문항 id 의 sha256 순으로 앞에서 자름(`max_items`). 판례 : 조문 ≈ 60 : 40(D2-0689 ①)은 원천별 run 이라 이 상한으로 맞춘다 — 법령 run 의 값은 판례 run 의 산출 수를 본 뒤 사람이 정함(§22.14 [나]).

### 22.7 지름길 검사 — 문항 단위(고르기)와 산출 단위(사후 검사)

**문항 단위**(어기면 그 조합을 버리고 다음 후보로 — 끝내 못 채우면 `cue_reject`):
① **길이**: 정답 보기가 넷 가운데 유일하게 가장 길거나 가장 짧으면서 둘째와 20% 넘게 차이 나면 거부. ② **부정 표지**: 정답 보기의 부정 표지 유무가 넷 가운데 유일하면 거부(정답만 긍정문·정답만 부정문 금지). ③ **숫자 유무**: 정답 보기만 숫자를 가지거나 정답만 없으면 거부(`value` 거짓 보기를 고를 때 숫자 든 참 보기를 하나 이상 함께 고름). ④ **보기끼리 근접**: 두 보기의 글자 5-그램 자카드가 0.5 를 넘으면 거부(거의 같은 둘). ⑤ **주제 섞임 없음**: 네 출처가 한 `topic_key`(한 법령·한 장).

**산출 단위**(사후 검사 `exam.cue_balance` — 기록 400 이상일 때만 판정, 그 아래 표본은 measure 보고만; 문턱은 계약 상수 `EX_CUE_V1`):

| 잼 | 문턱 | 까닭 |
|---|---|---|
| 정답 자리 A·B·C·D 각 몫 | 0.20 ~ 0.30 | 해시 규칙이면 400 에서도 넉넉히 안 |
| 부정 표지 균형 \|P(부정 \| 정답 보기) − P(부정 \| 오답 보기)\| | ≤ 0.05 | 판례 참 문장의 61% 가 부정 표지를 가짐(㉠ §22.10) — `neg_drop` 거짓(긍정문)이 몰리면 깨짐. 고르기가 넘치는 쪽 `neg_drop` 문항을 해시 순으로 덜어 냄(`cue_balance`) |
| 숫자 유무 균형(같은 식) | ≤ 0.05 | `value` 꼴 |
| 정답이 가장 긴 보기인 몫 · 가장 짧은 보기인 몫 | 각 0.15 ~ 0.35 | 길이 단서 |
| 낱말 단서 `EX_CUE_TOKENS_V1`(「하여야·할 수 있·및·또는·반드시·모든·항상·언제나·만」) 낱말마다 \|P(정답 \| 낱말 든 보기) − 0.25\| | ≤ 0.10(낱말 든 보기 200 이상일 때) | 변형 자리 낱말이 한쪽에 몰리는지 — `modal`·`conj` |
| **겉모양 기준선**(보기만 보고 풀기의 결정적 대리 — Balepur et al. 2024 의 「보기만」 기준선을 모델 없이): 보기마다 겉 특징(문항 안 길이 순위·부정 표지·숫자·단서 낱말 유무)으로 나이브 베이즈 점수, 문항 안 최고점 보기를 고름. 문항 id sha256 짝·홀 2-겹 교차 정확도 | ≤ 0.30(우연 0.25 + 0.05) | 개별 단서가 문턱 안이어도 합쳐서 풀리는지 |

어기면 사후 검사 실패 → run 실패(`cue_imbalance` — 회복 재료 §22.10 오류 표). 지름길은 이 꼴의 성립 조건이라 경고가 아니라 막음이다.

- **원문 그대로 통과**(평가 13 어절 겹침·학습 차단)는 이 도구가 아니라 혼합에서(mix bm-1 · D2-0656 원천 예외). 참 보기는 원천 문장이라 원천 예외로 통과하고, **거짓 보기는 원천에 없으므로 평가 문항과 13 어절이 겹치면 혼합이 잡는다** — 기출 오답도 같은 변형(「할 수 있다」→「하여야 한다」)으로 만드는 일이 흔해 우연한 일치가 이 길로 걸러진다(의도한 동작).

### 22.8 응답 — 결정적 풀이(틀 판 `ex-resp-1`)

사용자 턴 = 발문 + 「\n\n」 + `A. <보기>\nB. …\nC. …\nD. …` + **doctasks `RL_TAIL`**(「\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오.」 — respgen 의 객관식 일반 꼬리·eval `render-7` 사본의 정본, 같은 도구 안이라 사본 없음).

assistant 턴(보기 차례대로 한 줄씩, 그다음 결론, 마지막 줄 답):

```
A. 옳은 설명이다. (근거: <법령> 제N조 제M항)              ← 법령 참 보기
B. 틀린 설명이다. 원문은 「<원 문장 전체>」이다. 「<to>」가 아니라 「<from>」이다. (근거: <법령> 제N조)
C. 옳은 설명이다. (근거: 판례)                              ← 판례 참 보기
D. 틀린 설명이다. 원문은 「<원 판결요지 문장>」이다. (근거: 판례)
따라서 가장 적절하지 않은 것은 B이다.
답: B
```

- 근거 표기: 법령 = 법령 이름 + 조(+항 — 원천 구조에서). 판례 = 「판례」만 — 사건번호·선고일은 적지 않음(사건 고유 값을 외우게 하지 않음 — D2-0464, 모델이 지어내는 번호는 환각 재료). 참 보기에 원문을 되풀이하지 않음(보기 글이 곧 원문 — 같은 글을 두 번 적는 분량만 늘어남).
- **응답 재작성(respgen)을 거치지 않는 까닭**(설계 범위 안의 결정 — 장부 기록 요청): 이 응답은 원문에서 결정적으로 지은 글이라 모델이 다시 쓰면 근거 인용이 틀어질 위험만 생긴다 — 사람 결정 D2-0654 ③(기간 계산 과제의 원 응답 유지)과 같은 이유. 응답 꼴(「근거 + 마지막 줄 `답: <문자>`」 — config `sft.response_form.form`)은 그대로 지킨다. 다른 점 하나: 배포 후보 갈래(C)는 다른 객관식이 「출발 모델 자신의 재작성」인데 이 꼴은 고정 틀 글이다 — 분포 차이는 G1 결과로 본다(§22.9 ③).
- **보증**: 새 타입의 `requires = ["response.answer_line_gold"]` — 마지막 줄 = `답: <정답 문자>`(answer-line-1 과 같은 줄 규칙), 보기 줄 넷이 A~D 차례이고 「옳은/틀린」이 `meta.exam.options[].truth` 와 같음. spine 이 생산자 사후 검사로 자동 검사한다. mix 는 이 타입을 꼴 검사(`inputs.response_form`)에서 면제한다(§22.11).
- `meta.task.evidence_span` = null(근거가 여러 군데). `meta.qa` = {question: 발문 + 보기 넷(꼬리 제외), answer: 정답 보기 글} — 혼합 차단 열쇠(bm-1) 재료.

### 22.9 품질 장치

① **규칙 검사**(코드 — 매 run): §22.4~22.7 의 버림·거부·사후 검사. 변형 꼴·원천·발문 꼴별 수와 버림 이름 장부를 measures 에.

② **꼴별 표본 검수 관문**(기존 §5.9 장치 재사용 — 두 에이전트 판정 파일, D2-0520 ②): `trainset sheet --frame exam_item`(새 틀) — 원천 run 마다 **변형 꼴마다 표본**(크기 = config, 추천 80)을 sha256 순으로 뽑아 시트(`rows/` = 발문·보기 넷·정답·응답·원문 구간·변형 기록). 두 에이전트(서로 다른 모델)가 정답을 보지 않고 먼저 풀고(독립 풀이), 그다음 결함을 판정: (가) 정답이 원문으로 하나로 확정되지 않음(거짓 보기가 사실상 참·참 보기가 지금 법으로 틀림·답 둘) (나) 보기가 혼자 읽히지 않음 (다) 발문 주제와 보기가 어긋남 (라) 풀이 근거가 틀림. **결함 = 두 판정자 가운데 하나라도 결함으로 적거나 독립 풀이가 정답과 다름**(엄한 쪽 — 사람 「품질을 조심」). 꼴 채택 = **표본 80 건 · 결함률 95% 상한 5% 이하**(사람 결정 D2-0694 — Wilson 상한으로 결함 0 이면 4.6% 통과, 1 이면 6.7% 탈락 ㉢ 조사 문서 §4 직접 확인). 넘는 꼴(갈래)은 섞기에 넣지 않는다 — 이 도구가 그 꼴의 거짓 보기를 쓰는 문항을 내지 않는 것으로 집행. 판정 파일 경로·sha 를 config 에 적으면 `exam` 은 **채택된 꼴의 거짓 보기만** 쓴다 — 판정 파일 없음 = 전부 보류(`review_pending`), 탈락 꼴 = `review_failed`(그 꼴 거짓 보기를 쓰는 문항만 빠짐). 사람 표본 검수 자리: 시트의 `form/judgments.tsv` 에 사람 칸(선택 — 막지 않음)을 두고, 꼴마다 20 행을 사람용 앞머리로 표시.
   - 재검수: 꼴이 탈락하면 표(`EX_*`)를 고쳐 규칙 판을 올리고 새 시트로 한 번 더 — 그래도 탈락이면 그 꼴은 이 판에서 뺀다(T12 와 같은 흐름).
   - 〔EX2 판 올림 — §22.32.1(사람 결정 D2-0723 ①): 결함을 정답 결함 (가)(나)(다)(라)(사) · 쉬움 결함 (마)(바) 로 나눠 각각 Wilson 95% 상한(정답 ≤ 0.05 · 쉬움 ≤ 0.20)을 셈 · 독립 풀이 불일치만으로는 결함 아님(D2-0707) — 이 항의 결함 셈·채택 기준을 대체한다〕

③ **난이도 확인**(GPU — 이번 회차는 기준만, 실행은 GPU 회차): 채택 뒤 산출에서 원천·변형 꼴 층화 표본 500 문항을 공식 지시 모델 둘(Qwen3-4B-Instruct · Gemma-4-12B-it)이 평가와 같은 렌더·생성 채점(답 줄 추출)으로 풂. 보고 기준(경보 — 멈춤이 아니라 사람 확인): ㉮ **너무 쉬움** — 모델 정확도가 같은 모델의 개발 기출 정확도(이미 잰 집계)보다 15%p 넘게 높음, 또는 변형 꼴 하나가 두 모델 모두 0.95 이상 → 단서 의심, 그 꼴 표본 다시 검수 ㉯ **풀 수 없음** — Gemma-4-12B-it 정확도 0.30 미만(우연 0.25 + 0.05) 또는 두 모델이 모두 같은 오답을 고른 문항이 20% 넘음 → 정답 확정성 의심, 그 문항들 표본 검수 ㉰ 답 줄 추출 실패율 > 5%(config `sft.merge_gate.extract_fail_max` 와 같은 값 — 사본 아님, 같은 뜻을 가리킴). 이 문항은 학습 재료라 풀어도 오염이 아니다(평가 묶음이 아님). 실행 자리 = eval 의 열린 묶음 반입 경로(구현은 GPU 회차의 계약 몫 — 이 절은 기준만).

④ **봉인 문항과의 문항 단위 근접**: 기존 B4(근접 색인 — 봉인분은 내용 열람 없이 지은 색인)를 **발문 + 보기 넷을 이은 글**로 대조(§19.15 의 4지 꼴과 같은 대조 글). 유명 판례 넷을 같은 주제로 묶으면 실제 기출 문항과 거의 같은 보기 묶음이 나올 수 있어서다(D2-0546 「오염 = 문제 자체」). 보기 하나 수준 겹침은 빼지 않음(원천 지식 — D2-0546·D2-0656).

### 22.10 양 어림 — 데이터 구조로(㉠ 2026-11-25, 실행 없이 승인 정제 산출을 직접 셈)

재는 법: 승인 판 `output/prep/precedent-clean/202ba460530d`·`output/prep/law-clean/5d7fc3014a2d` 의 `documents/` 를 파이썬으로 읽어 §22.4 규칙의 **잠정 판**(문장 자르기 「다.」+공백, 길이 40~160, 지시어 머리 목록 일부, 사건 지시 목록)으로 셈 — 스크립트 `/tmp/exam_est/prec*.py`·`law.py`(저장소 밖, 일회성). 구현 회차 건조 실행이 정식 규칙으로 다시 잰다.

| 재료 | 셈 ㉠ |
|---|---|
| 판례 문서 / 판결요지 있음 / 판결요지 문장 | 121,708 / 66,345 / 138,413 (문장 길이 중앙 190자 — 10·25·75·90% 77·121·293·433) |
| 쓸 수 있는 판례 문장(전 사건 종류) | 37,557 |
| 범위 안(형사·일반행정 + 참조조문에 출제 법령) — 사건 지시 제외 | **10,406**(형사 약 8.0천 · 일반행정 약 2.4천) · 길이 창 200 이면 14,095 · 그 가운데 부정 표지 든 문장 61% |
| 참조조문 첫 조 기준 주제 묶음 / 문서 넷 이상 묶음 | 1,120 / 298(문서 5,440) — 장 단위로 묶으면 더 큼(§22.4 ⑤ — 구현 회차가 잼) |
| 출제 법령 164 의 조문 문장(부칙 뺌) / 쓸 수 있는 문장(중복 제거) | 102,852 / **29,584**(법령 164 모두 걸림 · 많은 순 상법 1,884 · 민법 1,424 · 공직선거법 1,245 · 관세법 1,179 · 군사법원법 1,042 · 형사소송법 979 …) |

어림[추론]: 문항 하나 = 원 문장 사용 4(재사용 상한 2 → 문장당 최대 2 회), 거짓 보기 몫 평균 1.67/문항, 변형 가능한 문장 몫 40~60%(§19.15 수치 4지 남음 비 26% · 다른 꼴은 미측정), 묶음 조건 손실을 넣으면 — **판례 약 2.5천~4천 문항**, 법령 약 7천~1.2만 문항(상한 없을 때). 판례 60 : 조문 40 으로 맞추면 법령 약 1.7천~2.7천 → **합 약 4천~7천 문항**(길이 창 200 이면 판례 쪽 약 1.35 배). 비교: 배포 후보 갈래 혼합 상한 3만 기록(config `sft.instruct_start.max_records`)이면 약 13~23%.

- 판례 쪽이 묶는 쪽이다(60 : 40 을 지키면 법령 재료의 약 1/4 만 씀). 늘리는 길(이 판 밖 — 표본 뒤 조율자 판단): 길이 창 넓힘 · 115 판례·재결례와 형사·행정 QA 원천의 판결요지(원천별 run 을 더함) · 민사 사건 판례(과목 밖이라 추천 안 함).
- 법령 쪽 민법·상법 몫은 상한 sha256 순 선택이면 문장 수 비례로 약 1할 — 출제 법령 목록(D2-0628 ①)을 그대로 쓰는 결과다(§22.14 [가] 에 적음).

### 22.11 타입 · 명령 · 입력 · 출력 · 파라미터 · 검사 · 오류

**types.toml 제안**(구현 회차 EX1 에서 test-engineer 와 한 커밋 — record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음. 분야 어휘 규칙 `_types_toml_hits` 로 이 블록을 돌려 0 건인지 그 회차가 확인):

```toml
[types.exam_sft_jsonl]
status = "v1-draft"   # 생산자 trainset exam(docs/tools/trainset.md §22)
is_a = "sft_jsonl"
provenance_class = "derived"
summary = "정제 원문 한 문장(참)과 그 한 자리 변형(거짓)을 보기 넷으로 묶은 서술문 고르기 지시학습 기록 — 응답은 결정적 풀이 + 마지막 줄 답"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer, title?}, task{family, form, share_tags[], polarity?, evidence_span?}, qa_ref{qa_id, source} | null, context{doc_id, mode, chars} | null, exposure_key, exam{stem_kind, topic_key, key, options[{letter, text, truth, origin{doc_id, unit_key, start, end}, edit{kind, at[], from, to} | null}], rules{true, edit, item, resp}}}}"
# task_name = "exam_statement_choice". task.family = norm(조 단위 원천) | case(사건 단위 원천), task.form = mcq, context = null, qa_ref = null, evidence_span = null.
# exam.stem_kind ∈ {neg, pos} — neg 면 정답 보기만 truth = false, pos 면 정답 보기만 truth = true. key = 정답 문자(A~D) = 마지막 줄 답.
# options[].origin = 원 문장 구간(정제 문서 학습 뷰 글의 [start, end) 코드포인트, NFC). truth = true 면 text = 원 문장 그대로,
#   false 면 text = 원 문장의 edit.at 구간을 edit.to 로 바꾼 글(from = 원 구간 글). edit.kind ∈ 생산자 변형 표(닫힌 목록은 생산자 상수).
# source_doc_id·unit_key·exposure_key = 정답 보기 출처. 네 보기 출처의 보존 목록 경계는 생산자가 모두 봄(아래 checks).
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.roles", "task.enums",
          "exam.options_four",        # 보기 넷·문자 A~D·글 서로 다름(NFKC·공백 제거)·사용자 턴의 보기 글 = options[].text
          "exam.key_consistent",      # stem_kind 와 truth 배치가 맞음 · qa.answer = 정답 보기 글
          "exam.origin_text",         # 참 = 원 구간 글과 바이트 같음 · 거짓 = 원 구간에 한 자리 바꿈을 적용한 글과 같음
          "exam.edit_single_site",    # 바뀐 곳 한 구간 · 부정 표지 셈이 늘지 않음
          "exam.topic_single",        # 네 출처가 한 topic_key · 서로 다른 문서(사건 단위)·조(조 단위)
          "exam.origins_unregistered",# 네 출처 모두 보존 목록·평가 단위에 없음(source_doc_id 만 보는 소비자 대조를 넷으로 넓힘)
          "exam.cue_balance"]         # 산출 단위 지름길 문턱(기록 400 이상일 때) — 생산자 계약 §22.7
requires = ["response.answer_line_gold"]   # 소비자(mix): 마지막 줄 = "답: <key>", 보기 줄 넷의 옳음/틀림 = truth — mix 는 이 타입을 응답 재작성 꼴 검사에서 면제
# sft_jsonl 의 requires(split.* · record.lineage)는 상속(뜻 그대로).
```

**명령** `trainset exam` — 원천 하나 → 그 원천의 기출꼴 기록.

| 역할 | 타입 | 필수 | 행위·권리 | 무엇 |
|---|---|---|---|---|
| `clean` | clean_text_jsonl(원천 하나 — law 또는 precedent) | 예 | train, carries | 재료 — build·cpt 의 같은 역할 선언에 명령 `exam` 을 더함 |
| `statute` | clean_text_jsonl(`law-clean`) | 판례 run 만 | train, carries | 주제(장·조 제목)·`agent`·`charge` 확정 조건의 대조 풀 |
| `marks`·`registry`·`registry_final`·`blocklist`·`near_index`·(`blocklist_gen`) | build 와 같음 | build 와 같음 | 제어 | 경계 B1~B7 — 네 보기 출처 모두에 B1·B2·B3, 문항 글(발문+보기)에 B4·B7 |
| `exam_review` | audit_sheet 판정(제어) | 아니오 | 제어 | §22.9 ② 판정 파일 — 없으면 시작 전에 막지 않고 거짓 보기를 쓰는 문항 전부를 `review_pending` 으로 장부에 세어 뺌(문항마다 거짓 보기가 하나 이상이라 산출 0 — T12 와 같은 흐름) |
| 산출 `exam` | **exam_sft_jsonl** | — | — | 기록 · `logs/dropped.jsonl`(버림 이름별 표본 id) |

**파라미터**(pydantic — `[parameters]` 는 생성물): `seed`(기존) · `max_items`(정수 | null ← config `trainset.exam.max_items.<원천>`) · `police_statute_ids_path`·`police_statute_ids_sha256`(← config `sft.mix.` 같은 이름 — mix 와 같은 값 한 곳) · `share_tags_known`(← config `sft.mix.police_share_extra_targets`) · `review_filled_path`·`review_filled_sha256`(← config `trainset.exam_gate.filled_*`) · `review_sample_n`·`review_max_upper`(← config `trainset.exam_gate.sample_n: 80`·`max_upper_95: 0.05` — 사람 결정 D2-0694 의 값, 판정은 Wilson 95% 상한 ≤ 값). 원천은 `clean` 의 `meta.source` 로 판정(법령·판례 밖이면 `source_not_allowed` — 기존 이름).

**시작 전 검사**(전수): `inputs.sources_allowed`(기존) · `inputs.statute_ids_sha`(목록 파일 sha 대조) · `inputs.statute_present`(판례 run 에 statute 없음 → `input_invalid`) · `inputs.review_matches`(판정 파일 sha·틀 판·규칙 판 `ex-edit-N` 이 지금 코드와 같음 — 다르면 기존 `review_mismatch`) · `params.share_tags_known`(기존) · 경계 재료 검사(build 와 같음) · `output.*`.

**사후 검사**: 위 타입 checks 전부 + `trainset.exam_rederive`(입력에서 다시 지어 레코드 바이트 대조 — `trainset.cpt_rederive` 와 같은 뜻) + `response.answer_line_gold`(requires — spine 자동).

**measures**: `trainset.exam.counts{stem_kind, edit_kind, family}` · `trainset.exam.ledger`(후보 → 버림 이름별 → 남음) · `trainset.exam.choice_key_positions{A,B,C,D}` · `trainset.exam.cue{neg_parity, num_parity, key_longest, key_shortest, tokens{…}, surface_baseline}` · `trainset.exam.option_chars{p10,p50,p90,mean}`(목표 비교용 — 기출 평균 89~101자 ㉢) · `trainset.exam.reuse{1, 2}` · `trainset.exam.review{adopted[], failed[], pending}` · `trainset.rule_version`(`ex-true-1`·`ex-edit-1`·`ex-item-1`·`ex-resp-1`).

**오류**(회복 재료 — 무엇이 / 왜 / 어떻게):

| 이름 | 꼴 · exit | 회복 글 재료 |
|---|---|---|
| `cue_imbalance`(새) | output · 2 | 「산출에서 <잼> 이 <값> 으로 문턱 <문턱> 밖입니다(지름길 — 보기 겉모양만으로 정답이 드러남). 모델이 법이 아니라 겉모양을 배우게 됩니다. 변형 꼴 몫을 measures `trainset.exam.counts` 에서 보고, 몰린 꼴의 표를 고쳐 규칙 판을 올리거나 그 꼴을 검수 판정에서 빼고 다시 돌립니다. 문턱은 계약 상수라 설정으로 풀지 않습니다」 |
| `review_pending`(기존 이름 — 버림 사유) | 장부 | 「기출꼴 검수 판정 파일이 없어 거짓 보기를 쓰는 모든 문항을 보류했습니다. `pmodel run trainset_exam_sheet_<원천>` → 두 판정자 판정 → config `trainset.exam_gate.filled_path`·`filled_sha256` → 다시 돌립니다」 |
| `review_failed`(기존 이름 — 버림 사유) | 장부 | 「변형 꼴 <꼴> 이 검수 기준(표본 80 건 · 결함률 95% 상한 5% — 사람 결정 D2-0694)을 넘지 못해 그 꼴의 거짓 보기를 쓰는 문항을 뺐습니다」 |
| `review_mismatch`·`source_not_allowed`·`share_tag_unknown`·`input_invalid`(기존) | 기존 | 기존 글 + 이 명령 이름 |

**판·호환**: `contract_version` 다음 번호(판 3 은 §21 `general` 문안, §20 검증기 새 판 T-vf 도 대기 — 먼저 들어가는 회차가 번호를 쓰고 이 회차는 그 뒤 번호, 장부 먼저), `commands` += `exam`, `[compat].commands` 에 기존 명령 전부 그대로 — 증거: 기존 fixture 의 산출 content_id 가 새 코드에서 같음 + 구현 회차가 커밋 전후 `pmodel status --json` 단계별 대조로 기존 trainset 단계 낡음 0. sheet 는 새 틀 `exam_item` 만 더함(기존 두 틀 산출 바이트 같음).

### 22.12 생성 몫(사례형·실무형) — 자리만

「甲의 죄책」 사례형·경찰실무 절차형·범죄학은 규칙판으로 정답을 확정할 수 없어 이 판 밖이다. 열 때의 조건만 적는다: ① 생산자는 생성 도구(sftgen 계열 또는 새 명령 — 그때 계약) ② 같은 타입 꼴(보기 넷·`truth`·근거)과 같은 지름길 검사 ③ 두 에이전트 독립 풀이가 둘 다 정답과 같아야 통과 + 갈래별 표본 80 건 · 95% 상한 5%(사람 결정 D2-0694 — 규칙판과 같은 기준, 넘으면 그 갈래는 섞기에 넣지 않음) ④ 모델 생성 상한(config `sft.mix.generated_share_max` — 도메인 몫의 0.5)에 듦 ⑤ 사람 결정(D2-0689 ① 「생성 몫은 판정·검수 엄격히」). 지금 이름·자리를 미리 넣지 않는다.

〔2026-11-26 — 사람 결정 D2-0700〕 **서술문 꼴의 생성 몫은 열림**: 참 보기 = 원문 그대로, 거짓 보기만 생성(원문 한 곳 바꿈 + 판정 둘 + 관문) — 생성 도구 `examgen`(`docs/tools/examgen.md`)과 이 도구의 새 명령 `exam_pool`·`exam_gen`(§22.22). 위 ②③④ 는 그 계약이 지킴(같은 지름길 검사 · 갈래별 표본 80 · 생성분 상한). 「甲의 죄책」 사례형·경찰실무 절차형·해설형은 여전히 이 판 밖.

### 22.13 구현 회차 · 수용 시험 · 영향받는 도구

| 회차 | 맡음 | 내용 | 어림 |
|---|---|---|---|
| **EX0**(이 절) | contract-designer | 계약 문안 | 끝 |
| **EX1** | tool-builder trainset(+ test-engineer 의 types 한 커밋) | types `exam_sft_jsonl` · tool.toml(판 번호·명령·consumes 명령 목록·produces·precheck·measures·errors) · 참 문장(§22.4)·변형 여덟 꼴(§22.5 — `value`·`charge` 는 cpt 후보 규칙 함수 재사용)·문항 짓기·지름길·응답 틀 · 경계 재사용(네 출처) · 사후 검사(`exam_rederive` 포함) · `sheet --frame exam_item` · 검수 관문 · **실데이터 건조 실행**(그림자 출력 루트 — `output/` 에 쓰지 않음; 판례·법령 각각, §22.10 표와 대조, 꼴별 표본 20 눈 확인) · 호환 증명 | 2.5 실작업일 |
| **EX2** | test-engineer | 수용 시험(아래) · 계약 시험(types·tool.toml 일치, 분야 어휘 0) | 0.7 실작업일 |
| **EX3** | tool-builder mix | `typechecks.IS_A` 에 `exam_sft_jsonl: sft_jsonl` · `inputs.response_form` 면제 조건(입력 타입의 types.toml `requires` 에 `response.answer_line_gold` 가 있으면 면제 — 상수 `FORMED_TYPES_V1` 사본, 계약 시험이 types.toml 과 대조) · 경찰 판정은 기존 ∪ 덧붙임 그대로(코드 없음) · 생산자 기록값 대조 짝에 trainset `exam` 의 `share_tags_known` · 시험 | 0.3 실작업일 |
| **EX-rev** | 조율자 + 두 판정 에이전트 | 원천마다 시트 표본 → 독립 풀이 + 결함 판정(법령 꼴 여섯 × 80 · 판례 꼴 다섯 × 80 = 880 행 × 2) → 판정 파일 커밋 → config 경로·sha | 0.7 실작업일 |
| **EX-w** | contract-designer | 레시피 단계 넷(`trainset_exam_sheet_law`·`_precedent`·`trainset_exam_law`·`_precedent` — gpu false) · config 실키(`trainset.exam.*`·`trainset.exam_gate.*` — cf1 선언 `NEW_KEYS_SINCE_*`) · 혼합 `sft_main`·`sft_instruct_start` 의 `human` 에 두 산출(G1 Gemma 줄도 같은 산출) | 0.3 실작업일 |
| **EX-gpu**(뒤) | 조율자 · eval 계약 | §22.9 ③ 난이도 확인(500 문항 × 모델 둘) | GPU 1~2 시간 |

**실행 비용**: CPU 만 · 모델 호출 0 · 판례 12만 문서·법령 1.2천 문서 읽기라 원천마다 수십 분 안[추론 — EX1 건조 실행이 잼]. 실행 순서(원칙 10 — 표본 먼저): `pmodel run trainset_exam_sheet_<원천>` → 판정 → `pmodel run trainset_exam_<원천> --limit 1000` → 보고 → 전체 → 승인 → 혼합.

**수용 시험**(test-engineer — 구현자와 분리; 음성 대조 = 일부러 깨뜨려 잡히는지):

| # | 시험 | 음성 대조(잡혀야 함) |
|---|---|---|
| TS-EX1 | 참 문장 자르기·자족성 | 「이 경우」 머리 문장·「원심」 문장·「다음 각 호」 문장이 보기로 나옴 → `not_self_contained`·`case_ref`·`list_header` |
| TS-EX2 | 변형 한 자리·부정 넣기 금지 | 거짓 보기에 「않는다」를 넣은 레코드 → `exam.edit_single_site` · 두 자리 바꾼 레코드 → 같음 |
| TS-EX3 | 다른 곳이 같은 말 | 같은 법령 다른 항이 바꾼 문장과 같은 fixture → `edit_true_elsewhere` 로 빠짐 · 절 단위 일치도 |
| TS-EX4 | 꼴별 확정 조건 | 공동 권한(「검사 또는 사법경찰관은」) 주체 바꾸기 → `agent_joint` · 「다만」 단서 양태 → `modal_proviso` · 조건 절 밖 「및」 → `no_conj_site` · 같은 구성요건 다른 조 벌칙 → `penalty_shared` |
| TS-EX5 | 한 주제·서로 다른 출처 | 두 법령 섞은 문항 · 같은 조 두 보기 → `exam.topic_single` |
| TS-EX6 | 정답 일관·답 줄 | 답 줄 문자 틀림 · 보기 줄 「옳은」/truth 어긋남 → `response.answer_line_gold` · stem_kind neg 인데 거짓 둘 → `exam.key_consistent` |
| TS-EX7 | 지름길 | 정답 자리 전부 A · 거짓 보기만 긴 fixture(400+) · `neg_drop` 만으로 지은 fixture → `cue_imbalance` · 겉모양 기준선 > 0.30 인 합성 fixture → 같음 / 균형 fixture 는 통과 |
| TS-EX8 | 경계 네 출처 | 보존 문서 문장을 **거짓 보기의 원 문장**으로 쓴 fixture → `exam.origins_unregistered`(정답 출처만 보면 놓침 — 음성 대조의 핵심) |
| TS-EX9 | 검수 관문 | 판정 파일 없음 → 전부 `review_pending` · 탈락 꼴 → 그 꼴 문항만 `review_failed` · 규칙 판이 다른 판정 파일 → `review_mismatch` |
| TS-EX10 | 결정성·호환 | 같은 입력 두 번 → 바이트 같음 · 기존 명령 fixture content_id 같음 · `exam_rederive` 변조 검출 |
| TS-EX11 | mix 받기(EX3) | 이 타입 입력은 `response_form_unmet` 없음 / 같은 기록을 `sft_jsonl` 타입으로 넣으면 `response_form_unmet`(면제가 타입 선언에만 걸림) · `FORMED_TYPES_V1` ↔ types.toml requires 대조 |

**영향받는 도구**(조율자 통지용): **trainset**(EX1 — 코드) · **mix**(EX3 — is_a 사본 한 줄·면제 조건·대조 짝) · respgen(없음 — 이 산출을 받지 않음, 상수·소스 불변이라 끝난 재작성 run 낡음 없음) · sft(없음 — 메시지 렌더 그대로, Qwen·Gemma 채팅 틀은 sft 가 입힘) · eval(EX-gpu 때 난이도 확인 경로만 — 계약은 그 회차) · spine(없음 — `requires` 자동 검사는 기존 장치).

### 22.14 사람이 정할 것(open.md 등록 요청 — 번호는 조율자)

```
── [가] 기출꼴 문항의 재료 범위와 경찰 몫 ──
  변수      : 어떤 판례·조문으로 기출꼴 문항을 짓고, 그 문항을 경찰 몫으로 셀지
  후보      : (가) 조문 = 경찰 출제 법령 164 전부(D2-0628 ① 목록 그대로) · 판례 = 형사·일반행정 사건 가운데 참조조문에 그 법령이 있는 것 → 전부 경찰 몫(추천)
              (나) (가) + 민사 등 모든 사건 종류의 판례(참조조문 조건만) — 판례 재료 약 2.5 배, 대부분 민법 판례
              (다) (가) 에서 민법·상법·민사소송법 등 민사 법령을 뺌
  추천 이유 : 사람이 이미 정한 출제 범위를 그대로 써 새 기준을 만들지 않고, 판례는 시험 과목(형사·행정) 사건으로 좁힌다
  영향      : 문항 수(§22.10), 경찰 몫 하한 0.60·0.80 을 채우는 재료
  되돌리기  : 쉬움(혼합 전 — 설정 한 줄)
── [나] 판례 : 조문 비율을 지킬 방법 ──
  변수      : 법령 문항 상한(판례 문항이 적어 60:40 을 지키면 법령 재료의 약 1/4 만 씀)
  후보      : (가) 판례 산출 수 × 40/60 을 법령 상한으로(D2-0689 ① 비율 그대로, 추천) (나) 상한 없이 전부 — 조문 쪽이 약 7~8 할 (다) 판례 재료를 넓혀(길이 창·다른 원천) 60:40 을 맞춤
  되돌리기  : 쉬움
── [다] 표본 결함 기준 — 닫힘(사람 결정 D2-0694: 80 건 · 95% 상한 5%, 규칙판·생성 몫 모두, 넘으면 그 갈래는 섞기 밖) ──
── [라] 혼합에 넣는 양 ──
  변수      : 기출꼴 문항을 경찰 몫 안에서 전부 넣을지(지금 혼합은 경찰 몫 원천을 비례로 채움)
  후보      : (가) 전부 넣고 다른 경찰 몫을 그만큼 줄임 — 혼합에 「반드시 넣는 입력」 규칙이 필요(mix 회차) (나) 다른 원천처럼 비례(배포 후보 갈래 3만 기록이면 일부만 들어갈 수 있음) (다) 상한 비율을 따로 둠
  추천      : (가) — 이 꼴이 이번 계획의 병목(D2-0689)이고 양이 4천~7천으로 작다
  되돌리기  : 쉬움(혼합 전)
```

### 22.15 선행 연구 · v1 (원칙 11 — 짧게)

- **COLIEE 과제 4**(시험 보기 = 조문 함의 참/거짓 문장 — 조사 문서 §4 ㉢ 직접 확인): 「기출 보기 = 원문 대조 가능한 참/거짓 문장」 꼴의 선례 — 이 절의 참 문장·한 자리 변형 구조와 같다. 다른 점: 우리는 거짓을 사람이 아니라 코드가 한 자리만 바꿔 짓고 바꾼 자리를 기록해 정답을 원문에서 확정한다.
- **Schuster et al. 2019**(FEVER 주장만 보는 모델 61.7% · 부정 표현 ↔ 반박 상관): 부정 넣기 금지(§22.5)와 부정 표지 균형 문턱(§22.7)의 근거.
- **Balepur et al. 2024**(「보기만」 기준선): 모델 없이 겉 특징 기준선(§22.7)으로 대신하고, 모델 기준은 난이도 확인(§22.9 ③)에서.
- **Gekhman et al. 2024**: 근거를 원문에서 못 찾는 문항을 넣지 않는 원칙 — 규칙판은 근거가 언제나 원문이라 해당 없음, 생성 몫(§22.12)에 적용.
- **v1**(D2-0054 — §19.15 회차가 읽은 `dsm/pipeline/stages/s03_augment/_s03lib/derive.py` 「f_mcq4 — 오답 후보 풀」·`prompts/f_mcq4.yaml` `distractor_policy` 의 기록을 옮김 ㉢; 이 문안 회차는 v1 을 다시 읽지 않았다 — EX1 구현 전에 tool-builder 가 직접 읽는다): 가져옴 = 무작위 채움 금지·풀이 모자라면 만들지 않음·오답은 실재하는 값. 버림 = 모델이 오답을 고르는 경로. v1 에 서술문 참/거짓 변형 꼴이 있었는지는 EX1 이 확인.

### 22.16 구현 기록 — EX1(2026-11-25, tool-builder — 계약 판 3)

**코드**: `examrules.py`(참 문장·변형 여덟 꼴·겉 단서 — 순수 함수) · `exam.py`(재료 → 묶음 → 문항 짓기 → 경계 → 관문 → 균형 → 상한 → 레코드·measures) · `examgate.py`(시트 틀 `exam_item`·판정 파일 관문) · `examcmd.py`(시작 전·사후 검사, `exam` 명령, `sheet --frame exam_item`). 판 고정: 판 1 명령 셋은 판 1(`frozen.frozen`), cpt 는 판 2(`frozen.frozen_at(CPT_CONTRACT_VERSION)`), exam·exam_item 시트는 판 3. 시트 파라미터는 새 모델 `ExamSheetParams`(판 1 `SheetParams` 는 그대로 — 끝난 시트 run 의 params 바이트 불변). exam 의 measure 칸(`trainset.exam.*`·`trainset.rule_version`)은 exam·exam_item 산출에만 둠(다른 명령의 measures.json 바이트 그대로).

**설계 범위 안의 결정(장부 기록 요청 — 계약 문안과 다르거나 문안이 정하지 않은 곳, ★ = 계약 글자보다 좁힘)**

| # | 곳 | 결정 | 까닭 |
|---|---|---|---|
| ① | 문항 상한 `EX_PER_DOC_V1 = 3` 의 단위 | **원천 단위** = 법령은 (문서, 조), 판례는 문서 | 법령 원천은 법령 하나가 문서 하나라 「문서당 셋」 글자대로면 법령 164 × 3 = 492 문항에서 멈춤 — 계약이 적은 「§19 의 단위당 상한과 같은 뜻」(§19 단위 = 법령 조·판례 문서)으로 읽음 |
| ② | 문항 짓기의 짝 고르기 | 닻 문장 뒤 해시 순 24 개 창에서 조합(neg: 거짓 후보 8 × 변형 × 참 짝 10C2, pos: 거짓 후보 10C3) 가운데 문항 단위 단서(§22.7 ①~④)를 지나는 것을 **점수 순**으로 — (정답 보기 길이 순위의 쓰임 차, 발문 꼴별 겉 특징 비율 차, 정답·오답 겉 특징 불일치 수) | 첫 판(첫 통과 조합)은 실데이터에서 겉모양 기준선 법령 0.385 · 판례 0.301 로 문턱 0.30 을 넘음 — 원인 ㉠: (a) 길이 규칙 ① 이 정답이 끝 순위에 오는 조합만 막아 정답이 가운데 길이에 몰림(가운데 순위 lift 1.3~1.5) (b) 양태 바꾸기(`modal`)가 거짓 보기 63% 라 「하여야·할 수 있」 낱말이 정답 쪽에 몰림. 순위 쓰임을 맞추고 특징 비율을 맞추자 법령 0.280 · 판례 0.223, 낱말 단서 몫 0.22~0.27 ㉠(탐침 — 경계 없는 원 정제 문서) |
| ③ | 변형 꼴 고르기 | 문장마다 가능한 꼴을 `sha256("exedit:<seed>:<문장 열쇠>:<꼴>")` 순으로 줄 세우고 neg 는 그 차례대로 시도, pos 는 세 문장이 서로 다른 꼴이 되게 앞에서부터 | 계약 §22.6 ③ 「해시 순 첫 가능한 꼴」 + 「가능하면 서로 다른 변형 꼴」 |
| ④ | 참 문장 버림 이름 | `length_out`(길이 창 밖) · ★`old_law`(「구 ○○법」 — 개정 전 법령을 말하는 문장, 지금 법으로 틀릴 수 있음) · ★`duplicate_sentence`(같은 원천 안 같은 글 — 두 번째부터) | 계약이 길이 창 버림의 이름을 정하지 않음 · 검수 결함 (가) 「참 보기가 지금 법으로 틀림」 예방 |
| ⑤ | 지시어 목록 | ★「그리고」·「단」을 더함(첫 낱말 뒤가 한글이 아닐 때만 — 「단체」는 안 걸림) | 실데이터 판례·법령 표본에서 「그리고 법원이 …」·「단 행위지의 …」(옛 법령의 단서)가 보기로 나옴 — 계약 목록과 같은 뜻의 낱말 |
| ⑥ | 판결요지 문장 | `[n]` 항목 안의 「가.」「나.」 표지를 문장 머리에서 뗌(doctasks `SEGMENT` 의 한글 표지) | 표본에서 「A. 나. 이미 취소한 …」 꼴 — 보기 글이 원문 구간이 되도록 구간 시작을 표지 뒤로 |
| ⑦ | `agent` 무리 | ★법원 쪽 이름(법원·판사·지방법원판사)끼리는 바꾸지 않음 · ★「검사」는 문장에 형사 절차 낱말(수사·공소·피의자·피고인·기소·구속·영장·체포·압수·형사·사법경찰)이 있을 때만 주체로 봄 | 「법원이 … 판단」→「지방법원판사가 … 판단」은 거짓이 확정되지 않음(표본) · 법령 「검사(檢査)」 오인 |
| ⑧ | `modal`(판례) | ★판단 방법 술어(판단·고려·참작·심리·해석·평가·검토·결정·종합 + 할 수 있다/하여야 한다)는 바꾸지 않음 | 「…를 종합하여 판단하여야 한다」→「판단할 수 있다」는 거짓이 확정되지 않음(표본) |
| ⑨ | `agent` 바꾼 이름이 같은 조(문서)에 주어로 있음 | 다음 후보, 다 걸리면 `edit_true_elsewhere` | 계약 표의 확정 조건(「버림」)을 공통 이름으로 셈 — 꼴 버림 이름에 새 이름을 만들지 않음 |
| ⑩ | `charge` 문장에 같은 죄명이 둘 이상 | `multi_charge` | 한 자리만 바꾸면 같은 문장 안에서 죄명이 엇갈려 정답 단서가 됨 · 문장에 「…죄」가 없으면 ★`no_charge_site` |
| ⑪ | `penalty_swap` 구성요건 대조 | 구성요건 글(벌칙 구 앞, 정규화)이 법령 문서 전체 글에 이 조 본문 안 출현 수보다 많이 나오면 `penalty_shared` | 「다른 조에도 있으면」을 셈으로 |
| ⑫ | 응답 | 법령 거짓 보기만 「「to」가(이) 아니라 「from」이다」 문장을 붙임(조사 이·가는 to 의 받침으로 — data-engineer 검증이 「「포함」가」 1,900 줄 잡음)(판례 거짓 보기는 원문만) · 결론 줄은 neg = 「가장 적절하지 않은 것은」, pos = 「가장 적절한 것은」(발문 글 셋 가운데 무엇이든 같은 결론 줄) | 계약 §22.8 틀의 보기 줄 그대로 |
| ⑬ | 문항 글 경계(B3 파생·B4·B7)에 걸린 조합 | 그 조합만 버리고(장부 `items.dropped`) 같은 닻으로 다음 조합 | 문장 쓰임을 소모하지 않음 |
| ⑭ | 부정 표지 균형(§22.7 ②) | 기록 400 이상일 때 neg_drop 보기를 쓰는 문항을 `sha256("excue:<seed>:<문항 id>")` 순으로, 덜어 내면 균형이 나아지는 것만 덜어 냄(`cue_balance`) | 계약 글 그대로 — 실데이터에서는 짝 고르기 점수(②)로 이미 0.03 안이라 덜어 낸 수 0 ㉠ |
| ⑮ | 검수 시트 | 행 = (변형 꼴, 문항) — 한 문항이 두 꼴 표본에 들 수 있음(pos 문항은 거짓 보기 셋). 행 id = 「row:」+ sha256(꼴·문항)[:20], rows = 발문·보기 넷만(꼴 이름·정답·참거짓·응답은 key — data-engineer 검증: rows 의 꼴 이름이 판정자에게 거짓 자리 단서) · 판정 줄 닫힌 키 `{row_id, solved, verdict, defects, basis, judge, model, judged_at, prompt_sha256}`(solved = 독립 풀이 A~D·모름, verdict = 통과·결함, defects = 가·나·다·라 — 판 올림 §22.32.1 ② · basis = 결함 행은 비지 않음, **통과 행은 빈칸 허용** — 〔EJ1-w 정정 2026-11-28 · §22.32.1 ②〕) · 판정자 둘 이상·모델이 서로 다름 · 행 결함 = 하나라도 결함 또는 독립 풀이 ≠ 정답 · 꼴 채택 = 행 ≥ 표본 크기 그리고 Wilson 95% 상한 ≤ 기준 | 계약 §22.9 ② |
| ⑯ | 관문 적용 차례 | 관문 앞 문항(`pre_gate`)을 먼저 다 짓고 관문은 **빼기만** 함 → 시트 문항 = 채택 뒤 산출 문항(같은 id·바이트). 판정한 시트의 행이 지금 다시 지은 문항과 다르면 `review_mismatch` | 판정과 산출이 같은 문항을 가리킴을 보증 |
| ⑱ | 같은 원 문장 넷 | 원 문장 넷의 집합이 이미 지은 문항과 같은 조합은 버림 | 재사용 상한 2 안에서도 같은 넷이 다시 뭉치면 같은 문항 id — 첫 실데이터 건조 실행의 사후 검사 `record.id_unique` 가 잡음(법령 1 쌍) |
| ⑲ | 반의어 짝의 조사 | ★받침이 다른 짝(고의↔과실·허용↔금지·포함↔제외)은 뒤 조사(은/는·이/가·을/를·과/와·으로/로)를 함께 바꿈 — 바꾼 자리 = 낱말 + 조사 한 구간(한 자리 규칙 그대로) · ★「…을 제외하고는」·「무효 또는 취소」처럼 다른 낱말과 묶인 짝은 버림 | 「그 고의과 …」 같은 틀린 말이 겉 단서가 됨 · 「포함하고는」「유효 또는 취소」는 말이 안 됨(표본) |
| ⑳ | 끝맺음이 앞을 가리킴 | ★「…도 또한 같다」·「…을 준용한다」·「그러하지 아니하다」·「다음과 같」 → `not_self_contained` · ★`conj` 는 나열(「A, B 또는 C」「Aㆍ B 및 C」)·조문 참조(「제1항 및 제3항」)의 이음말을 버림 · ★판례 `modal` 은 「…하려면 …하여야 한다」 필요조건 틀을 버림 · ★「관계 중앙행정기관의 장」↔행정안전부장관(한쪽이 다른 쪽을 품음)은 바꾸지 않음 | 법령·판례 시트 표본 눈 확인 |
| ㉑ | `conj` 방향 | ★**「및」→「또는」만**(조건 절의 「또는」→「및」은 조건을 좁혀 여전히 참 — 「A 또는 B 이면 X」⟹「A 및 B 이면 X」) · ★괄호 안 이음말 버림 | 실데이터 법령 시트 꼴별 20 가운데 18 이 「또는→및」이라 거짓이 확정되지 않음(첫 판) |
| ㉒ | `value` 값 고르기 | ★원 값과 크기 비 4 배 안의 값을 먼저(그 안에서 해시 순) | 「10년 이하」→「50년 이하」·「1년」→「25년」 같은 법정형 밖 값은 법을 몰라도 찍힘(첫 판 표본 20 중 3) |
| ㉓ | 앞 조·항을 가리키는 낱말 | ★「전조·전항·전N항·동조·동항·다음의」가 문장 어디에 있어도 `not_self_contained` · 목록 머리(「다음 각 호」)는 띄어쓰기와 무관하게 | 「전2항의 규정은 …」·「…를 전조에 규정한 자에게」·「다음 각호 가운데」(붙여 씀) 가 보기로 나옴 |
| ㉔ | 반의어 짝 추가 조건 | ★짝의 다른 쪽이 이미 문장에 있으면 `polarity_ambiguous`(「고의 또는 중대한 과실」) · ★고의↔과실은 죄·벌·형·책임·배상·손해·범 맥락에서만(「목적물로부터 생긴 과실(果實)」 오인) | 법령 시트 표본 |
| ㉕ | 지시어 더함(2차) | ★「이와 같이·위와 같이·그와 같이·이처럼·그처럼·물론·같은 조·같은 법」 · 판결요지 문장 머리의 「2.」 같은 숫자 항목 표지도 뗌 | 판례 탐침 표본(「이와 같이 형사소송법이 …」·「2. 위 식칼을 …」·「같은 조 제3항은 …」) |
| ⑰ | 오류 꼴 | `cue_imbalance` = class `output`(계약 표의 「output · 2」 그대로). 사후 검사 실패가 겉 단서뿐이면 이 이름으로, 다른 계약 실패가 섞이면 `postcheck_failed` | 공유 틀 `_frame.commit` 은 사후 검사 실패를 늘 postcheck_failed 로 올리므로 exam 의 사후 검사 함수가 먼저 올림 |

**v1 에서 가져온 것 / 버린 것**(D2-0054 — ㉠ 직접 읽음 `dsm/pipeline/stages/s03_augment/prompts/f_mcq_negative.yaml`·`f_truefalse.yaml`, `_s03lib/derive.py` 의 `truefalse_material` 주석): v1 에 **서술문 고르기 꼴(`f_mcq_negative` — 「가장 적절하지 않은 것」)이 설계로 있었으나 어느 배분에도 오르지 않아 산출 0**(`in_target_mix: []`) — golden 으로 옮길 산출이 없음. 가져옴 = ① 부정 발문을 모델이 짓지 않고 **고정 문구 목록**에서 고름(v1 「부정어의 개수와 위치가 실패 원인 전부」) ② 거짓 진술은 원문과 **정확히 한 곳**에서 다름 ③ 정답 위치·보기 길이 편차를 배치 단위로 셈 ④ 「값 바꾸기 풀은 서로 다른 값 둘이 성립의 최소」(v1 D-0459 — 이 판 `value` 의 같은 법령 다른 값). 버림 = 모델이 보기 표면형을 다듬는 단계(모델 호출 0 — 결정적 응답) · 「보기 문장에 부정 표현이 없다」 규칙(판례 참 문장의 약 5할이 부정 표지를 가져 그대로 쓰면 판례 재료가 반으로 줄어듦 — 대신 부정 넣기 금지 + 정답·오답 부정 표지 균형) · 검증기에게 보기마다 참거짓을 묻는 모델 검사(이 판은 변형 기록으로 정답 확정 + 두 에이전트 표본 검수 관문).

**건조 실행**(그림자 출력 루트 — `output/` 에 쓰지 않음; 입력 = 승인 정제 산출 law-clean 5d7fc3014a2d · precedent-clean 202ba460530d 와 승인 run `trainset_cpt_*_choice` 의 경계 재료 참조): 수치는 아래 표(㉠ 이 회차 잼). 판정 파일이 없을 때 = 문항 전부 `review_pending`(산출 0 — 계약 그대로). 산출 수를 보려고 **가짜 전부 통과 판정 파일**(그림자 루트에만, 검수 아님)로 한 번 더 돌림.

| 잼 ㉠(2026-11-25, 마지막 코드) | 법령 run | 판례 run |
|---|---|---|
| 범위 문서(원천 칸 판정) | 출제 법령 164 문서 · 범위 밖 법령 5,464 · 부칙·별표 45,956 | 형사·일반행정 + 참조조문에 출제 법령 18,953 · 범위 밖 102,650 · 조를 못 찾음 105 |
| 참 문장 후보 → 묶음에 든 문장 | 63,451 → 16,132 | 36,729 → 8,761(탐침) |
| 참 문장 버림(많은 순) | 형태 not_sentence 20,597 · not_self_contained 9,667 · length_out 7,570 · B1′ distractor_of_held_out 4,463 · list_header 2,495 · B1 held_out 2,263 · case_ref 122 · group_too_small 97 · duplicate 33 · old_law 12 | length_out 18,407 · not_sentence 5,620 · not_self_contained 2,617 · group_too_small 612 · case_ref 452 · old_law 260(탐침 — 경계 B1·B2·B3·B5 전) |
| 변형 가능 문장(꼴별 ok / 시도) | modal 8,754 · value 1,334 · agent 1,276 · antonym 817 · penalty_swap 383 · neg_drop 381 · conj 128 (/16,229) | antonym 1,165 · neg_drop 950 · charge 751 · modal 533 · agent 323 (/9,373) |
| 지어진 조합 → 관문 앞 문항 | 7,120 → 4,925(문항 글 근접 B4 `eval_similar` 2,195 조합 — 아래 ★) | 탐침 2,684 — **문항 글 근접 B4 를 걸면 표본 300 가운데 287(95.7%)이 근접**(아래 ★★ — 판례 run 막힘) |
| 판정 파일 없을 때 산출 | 0(전부 `review_pending` 4,925 — 계약 그대로) | (표본 실행 — §22.17) |
| 가짜 전부 통과 판정으로 산출 | **4,849**(conj 꼴 시트 행 76 < 80 이라 탈락 → `review_failed` 76) | **B4 를 지나는 몫 어림 약 4%(≈ 115) — 막힘** |
| 발문 꼴 neg / pos | 3,426 / 1,423 | 2,035 / 649(탐침) |
| 거짓 보기 꼴별 수 | modal 4,974 · value 820 · agent 700 · antonym 619 · neg_drop 378 · penalty_swap 204 · conj 0 | antonym 1,471 · neg_drop 935 · charge 777 · modal 459 · agent 340(탐침) |
| 정답 자리 A/B/C/D | 1,153 / 1,252 / 1,208 / 1,236 | 648 / 688 / 680 / 668(탐침) |
| 겉 단서(부정 균형 · 숫자 균형 · 정답 최장 · 최단 · 겉모양 기준선) | 0.001 · 0.001 · 0.251 · 0.267 · **0.275** | 0.026 · 0.000 · 0.250 · 0.257 · **0.219**(탐침) |
| 보기 글자(p10·p50·p90·평균) | 47 · 76 · 125 · 81.4(기출 89~101 ㉢) | 66 · 114 · 151 · 111.0(탐침) |
| 문항을 낸 법령·주제 / 많은 곳 | 125 법령 / 상법 414 · 민법 357 · 군사법원법 240 · 형사소송법 217 | 143 주제 / 형법 「죄」 293 · 형사소송법 「공판」 281 · 「총칙」 271 · 취소소송 165(탐침 — §22.17 ⑤) |
| 시트 행(꼴 × 80) | 7 꼴 × 80 = 556 행(conj 76) | 5 꼴 × 80(탐침 기준 공급은 꼴마다 340 이상) |
| 실행 시간·메모리(한 단계) | 시트 225 초 · exam 222 초 · 최대 8.3 GB | 정제 판례 12만·법령 5만 문서 학습 뷰 적재만 약 16 분(cpt 판례 run 과 같은 몫) |

- §22.10 어림과 대조: 판례 쪽 계약 어림(쓸 수 있는 문장 10,406 · 문항 2.5천~4천)에 대해 탐침(경계 전) 묶음에 든 문장 8,761 · 문항 2,684 로 어림 범위 안쪽 끝. 법령 쪽은 쓸 수 있는 문장 29,584 어림 → 묶음에 든 문장 16,132(B1·B1′ 보존 경계 6,726 · 지시·목록 문장 거름이 어림보다 엄함), 문항 4,849(어림 7천~1.2만보다 적음 — 재사용 상한 2·문항 단위 단서 거부·B4).
- 60 : 40(D2-0695 [나]) 이면 법령 상한 = 판례 산출 × 40/60 ≈ 판례가 막혀 지금은 정할 수 없음(탐침 2,684 × 40/60 ≈ 1,790).
- 결정성: 같은 입력을 다른 프로세스(해시 씨앗 12345 와 기본)로 두 번 — 시트 content_id 같음(고침 2 판 코드에서 e34ac7e544cc 두 번), 판정 없음 산출 909e246c26e1 은 모든 판에서 같음(기록 0). 마지막 코드는 사후 검사 `trainset.exam_rederive`(입력에서 다시 지어 바이트 대조)가 매 run 통과.
- ★ **B4 근접(봉인 문항 근접 색인) 적중의 성질**: 경계 없는 탐침 문항 5,475 가운데 근접 71(1.3%), **71 모두 발문 탓**(보기를 뜻 없는 글로 바꿔도 적중) — 「<긴 법령 이름>에 관한 설명으로 …」 발문이 봉인 기출의 같은 발문과 겹침. 걸린 법령 = 의무경찰대법 시행령 11/27 · 총포화약법 시행규칙 11/26 · 국가경찰과 자치경찰의 조직 및 운영에 관한 법률 5/17 · 공직자의 이해충돌 방지법 5/10 … — **경찰 핵심 법령이 빠진다**. 계약 §22.9 ④ 는 「유명 판례 넷 묶음이 실제 기출과 같아지는 것」을 막으려는 대조인데 발문 꼴이 정해져 있어 법령 이름만으로 걸림(보고 — 선택지는 조율자 몫).
**구현자 눈 확인**(꼴마다 20 문항 — 거짓 보기가 실제로 거짓인가 · 참 보기가 혼자 읽히는가 · 겉 단서로 찍히나; 결함 = 정답이 하나로 서지 않거나 보기가 혼자 읽히지 않음 · ㉠): 법령은 판 4 시트(고침 4 앞), 판례는 탐침(고침 5 앞) 표본. 고친 뒤에는 독립 자(규칙 코드를 쓰지 않는 정규식 — 앞 조·항 가리킴·목록 머리·지시어 머리·항목 표지·사건 지시·「구 ○○법」)로 그 꼴 잔여를 전수로 셈 → 법령 마지막 산출 4,849 문항 19,396 보기에서 0, 판례 탐침 10,736 보기에서 7(인용 법조문 안 「다음 각호」 6 · 오타 표지 1).

| 원천 | value | modal | conj | agent | antonym | neg_drop | penalty_swap | charge |
|---|---|---|---|---|---|---|---|---|
| 법령(결함/20) | 1 → 고침 | 0 | **19**(§22.17 ③) | 2 → 고침 | 4 → 3 고침 · 1 남음(§22.17 ⑥) | 1 → 고침 | 1 → 고침 | — |
| 판례(결함/20) | — | **4**(§22.17 ④ — 일부 고침) | — | 1 → 고침 | 3 → 1 고침 · 2 남음(말이 꼬인 반의어 · 사건 사실 문장) | 1 → 고침 | — | 1 → 고침 |

- 겉으로 쉬운 꼴(결함은 아님 — 검수 판정자가 볼 것): 판례 `agent`(법원↔사법경찰리 같은 엉뚱한 주체) · 판례 `charge`(정의 문장의 죄명 바꿈 — 「명예훼손죄는 … 사실의 적시」→「살인죄는 …」) · 법령 `value` 의 법정형 밖 값(크기 비 4 배 고침 뒤 표본 0).

- ★★ **판례 run 이 계약 두 문장의 맞물림으로 막힘**: 발문 꼬리 「(다툼이 있는 경우 판례에 의함)」(§22.4 ④ — 기출 관행)과 문항 글 근접 대조(§22.9 ④ · §22.11 — 발문 + 보기 넷을 B4 색인에)가 함께면, 탐침 판례 문항 표본 100 가운데 원래 발문 96 이 근접 · **꼬리만 뺀 발문 0** · 발문 없음 0 · 주제만 바꾼 발문 100 — 즉 근접 적중은 봉인 기출의 같은 꼬리(정해진 틀 글) 탓이고 보기 내용과 무관(㉠ `near_stem.py` — 색인은 해시뿐, 봉인 문항 글은 열지 않음). 그대로면 판례 산출 약 4% · 근접에 걸린 닻마다 조합 수백 개를 차례로 대조해 실행이 수 시간으로 늘어남(전체 건조 실행은 중단, 표본 실행으로 경로만 확인). 선택지는 §22.17.

### 22.17 막힌 곳 · 선택지(조율자 — 고르지 않음)

| # | 어디 | 측정값 vs 기준 | 원인 | 선택지 |
|---|---|---|---|---|
| ① | 판례 run 문항 수 | B4 근접 95.7%(표본 300 — 탐침 문항을 실제 근접 색인에) vs 계약 어림 2.5천~4천 문항 | 발문 꼬리 「(다툼이 있는 경우 판례에 의함)」 가 봉인 기출 발문의 같은 틀 글과 겹침 — 꼬리를 빼면 0% | (a) B4 대조 글에서 정해진 발문 틀 글(꼬리·「…에 관한 설명으로 … 것은?」)을 빼고 주제 + 보기 넷으로 대조(근접 규칙의 틀 빼기 `tmpl` 와 같은 생각 — 계약 §22.9 ④ 문안 변경) (b) 발문 꼬리를 사용자 턴에 넣지 않음(§22.4 ④ 변경 — 기출 관행 포기) (c) 그대로(판례 산출 약 4%, 실행 수 시간) |
| ② | 법령 run — 경찰 핵심 법령 | B4 근접 1.3%(탐침 5,475 중 71, 모두 발문 탓) — 의무경찰대법 시행령 11/27 · 총포화약법 시행규칙 11/26 · 국가경찰과 자치경찰의 조직 및 운영에 관한 법률 5/17 · 공직자의 이해충돌 방지법 5/10 … | 「<긴 법령 이름>에 관한 설명으로 …」 발문이 봉인 기출 발문과 겹침 | ① 과 같은 (a)·(c) · (d) 법령 run 만 발문의 법령 이름 자리를 바꿈(계약 §22.4 ④ 변경) |
| ③ | `conj` 꼴 | 꼴별 20 눈 확인: 첫 판 18/20 · 「및→또는」만 남긴 뒤에도 19/20 이 거짓이 확정되지 않음(명사 나열 「개인 및 법인은 …으로 본다」→「또는」도 참) · 공급 76 < 표본 80 | 조건 절 판정(첫 「경우」·「때」 앞)이 명사 나열과 조건 이음말을 가르지 못함 | (a) 이 판에서 꼴을 뺌(판 올림 + 장부) (b) 그대로 두고 검수 관문이 떨어뜨리게 함(지금 — 시트 행 76 이라 자동 탈락) |
| ④ | 판례 `modal` | 꼴별 20 중 4 가 거짓이 약함(「…를 각별히 논정하여야 한다」→「할 수 있다」류) — 판단 방법 술어·말하기 꼴을 빼는 고침 뒤 남은 것은 검수 몫 | 판례 문장의 「하여야 한다」는 법적 의무가 아니라 판단 방법인 경우가 많음 | 검수 관문(EX-rev)에서 꼴째 판정 |
| ⑤ | 판례 주제 글 | 「죄」 293 · 「공판」 281 · 「총칙」 271 문항이 장 제목 그대로 「죄에 관한 설명으로 …」 | 계약 §22.4 ⑤ 「발문의 주제 글 = 장 제목」 글자 그대로 | (a) 일반 장 제목(총칙·죄·공판·보칙·벌칙)이면 「<법령> <장 제목>」 (b) 그대로 |
| ⑥ | `antonym` 「과실→고의」 | 법령 마지막 표본 20 중 1(「선원의 과실로 인하여 발생한 때에는 … 배상할 책임이 있다」→「고의로」 — 고의면 더더욱 책임이 있어 참) | 「과실이면 X」⟹「고의면 X」(더 강한 쪽은 여전히 참) | (a) 과실→고의는 부정 맥락(「과실이 없으면 …없다」)에서만 (b) 검수 몫 |


### 22.18 구현 기록 — EX1b 보정(2026-11-25, tool-builder — 조율자 처분 D2-0689 범위, 규칙 판 ex-true-2 · ex-edit-2 · ex-item-2)

> **처분**(조율자, 사람 결정 D2-0689 범위 — 그대로 구현): ① 근접 대조 막힘 → §22.17 ① 선택 (a) · 조합 대조를 문항 단위로 한 번 ② 발문 꼴(neg/pos)별 겉 단서 각 ≤ 0.30 · 한 문항 안 같은 꼴 거짓 ≤ 1(특히 `modal`) · 참 보기 쪽 양태 낱말 균형 · 독립 자로 다시 잼 ③ `conj` 끔 · 「과실→고의」 뺌 · 판례 `modal`·반의어 잔여 결함 규칙 ④ 한 거짓 보기는 한 문항에만(재사용 0) · 참 문장 재사용 ≤ 2 ⑤ 출제 법령 목록 안에서 민사·상사 몫 상한 10% · 형법·형사소송법·헌법·경찰 소관 법령 우선(값은 config — 실키 배선은 조율자, 기본값 = 처분) ⑥ 같은 조 「제N항」 가리킴 자족성 · 시행일이 오늘 뒤인 문서 뺌.
> **계약 문안과 달라진 곳**(contract-designer 문안 갱신 요청 — 아래 ☆·★): §22.9 ④·§22.11 의 B4 대조 글 · §22.7 표(발문 꼴별 기준선 · ②③ 넓힘) · §22.5 표(`conj`·「직접↔간접」·「고의↔과실」 뺌, 판례 `modal`·`agent` 뺌, 꼴 조건 더함) · §22.6 ③(긍정 발문 거짓 꼴 서로 다름 = 필수)·⑦(양 상한 자르는 차례) · 새 파라미터 `subjects`·`in_force_on`(config 키 제안 `trainset.exam.subjects`·`trainset.exam.in_force_on` — 레시피 배선 EX-w) · 새 measure `trainset.exam.subjects` · `reuse.false_repeat` · `cue.by_stem`.

**결정(☆ = 조율자 처분을 옮긴 것 · ★ = 계약 글자보다 좁힘/더함)**

| # | 곳 | 결정 | 까닭(㉠ 이 회차 잼) |
|---|---|---|---|
| ①☆ | B4 문항 글 근접 대조 글 | **주제 + 보기 넷** — 발문 틀 글(「…에 관한 설명으로 … 것은?」·「(다툼이 있는 경우 판례에 의함)」)을 뺌. 법령 문항은 주제가 곧 법령 이름(「법령 이름 머리」)이라 질문 글 = 빈 글(보기 넷만). 문항 짓기와 사후 검사 `trainset.near_recheck` 가 같은 함수 `exam.near_question` | 처분 ①. 사후 검사가 옛 대조 글(발문 전체)로 남아 있던 첫 건조 실행에서 법령 26 문항·판례 다수가 「근접」으로 사후 검사 실패(발문 틀 글 탓) — 같은 함수로 맞춘 뒤 적중 0 |
| ②☆ | 문항 글 경계 대조 차례 | 닻마다 경계(B3 파생·B4·B7) 대조는 **한 번** — 점수 순 첫 조합이 걸리면 그 닻은 끝(§22.16 ⑬ 「같은 닻으로 다음 조합」을 바꿈) | 처분 ①. 판례 run 문항 짓기 약 60 초(옛 판 수 시간) |
| ③☆ | 발문 꼴별 겉모양 기준선 | `trainset.exam.cue.by_stem{neg, pos}` · 사후 검사 `exam.cue_balance` 가 꼴 문항 200 이상(`EX_CUE_V1.surface_stem_min`)이면 꼴마다 0.30 이하 판정 | 처분 ②. 옛 판은 neg·pos 를 섞어 재서 단서가 서로 지움(법령 pos 단독 0.42 ㉠ 고치기 전) |
| ④☆ | 긍정 발문의 거짓 셋 | **서로 다른 꼴 필수**(옛 「가능하면」) · 짝 후보 창 48(`POS_WINDOW`) · 문장 셋마다 꼴 배정 3(`POS_ASSIGN_MAX`) · 정답(참) 후보 = 닻 + 창의 참 후보 16(`POS_KEY_EXTRA`, 거짓 후보들의 겉모양과 닮은 차례) · 「…수 없다→…수 있다」 부정 걷어냄은 긍정 발문에 쓰지 않음 | 처분 ②. 닻만 정답이면 정답 겉모양이 무작위라 거짓 셋(숫자·괄호·「수 있다」 끝맺음이 많은 꼴)과 어긋남(독립 자 판례 pos 「수 있다」 끝맺음 정답 0.05 / 오답 0.15) |
| ⑤★ | 양태 거짓 보기가 든 문항 | **네 보기 모두 양태 끝맺음**(「할 수 있다·하여야 한다·해야 한다」) | 처분 ②(참 보기 쪽 양태 낱말 균형). 이 규칙 하나로 법령 neg 의 양태 낱말 비율 정답 0.86 / 오답 0.52 → 0.79 / 0.77 |
| ⑥★ | 부정 표지·숫자 유일 | 정답만 다를 때(계약 ②③)에 더해 **정답 아닌 보기 하나만 달라도 거부** | 「정답만 다르면 거부」만 두면 「하나만 다른 보기는 정답이 아님」이 거꾸로 단서(독립 자 로지스틱 법령 neg 0.354 → 0.285) |
| ⑦★ | 겉 특징 맞추기 | 특징 23(부정·숫자·「하여야」·「할 수 있」·이음말·양태 낱말·양태 끝맺음·괄호·주체 이름·반의어 낱말 여부·반의어 낱말 10 각각·「수 있다」 끝맺음·부정 끝맺음·「죄」) — 점수 = (발문 꼴별 정답 길이 순위 쓰임 차, 발문 꼴별 특징 비율 차 합, 유일 특징 수, 정답·오답 특징 불일치) · neg 의 참 후보는 거짓 보기와 겉모양이 닮은 차례 · **neg 관문**: 받은 문항 40 이후 특징마다 \|P(특징\|정답) − P(특징\|오답)\| 이 0.04 를 넘게 벌어지는 조합은 버림(벌어진 차를 줄이는 조합은 받음) · pos 는 관문 없음 | 판례 neg 에서 반의어 앞쪽 낱말(적법·유효·허용) 정답 0.22 / 오답 0.08 · 「수 있다」 끝맺음 0.14 / 0.04 — 맞추기만으로 안 줄어 관문(독립 자 0.42~0.47 → 0.25~0.31). pos 관문은 판례 pos 를 314 → 85 로 막아 뺌 |
| ⑧★ | 닻 차례 | 법령 = 긍정 발문 닻 먼저(드문 꼴 — 양태 밖 — 을 먼저 씀), 판례 = 해시 순 그대로 | 법령은 양태가 변형 가능 문장의 약 반이라 neg 가 드문 꼴을 먼저 다 씀(pos 369 → 530). 판례는 꼴이 고루 있어 pos 먼저면 neg 가 굶음(neg 353) |
| ⑨☆ | 재사용 | 거짓 보기로 쓴 원 문장은 다시 거짓으로 쓰지 않음(정규화 글 열쇠 — 다른 판례에 되풀이된 같은 판결요지도 같은 문장) · 참 문장 쓰임 상한 2 도 정규화 글 열쇠 | 처분 ④. measure `trainset.exam.reuse.false_repeat`(같은 거짓 보기 글이 두 문항 이상) = 0 |
| ⑩☆★ | 변형 표(ex-edit-2) | `conj` 끔 · ★「고의↔과실」 짝째 뺌(처분은 「과실→고의」 — 「고의로 … 사망하게 한 경우 다른 수익자에 대한 책임을 면하지 못한다」→「과실로」도 참이 남고, 판결요지의 「고의 여부는 … 기준으로 판단」→「과실 여부는」은 말이 꼬임) · ★「직접↔간접」 짝 뺌(「간접 대면하여」·「간접 가담하지 않았다 하더라도」) · ★**판례 `modal`·`agent` 뺌** — 아래 ⑫·⑬ 규칙 뒤 공급이 검수 표본 80 행에 못 미쳐(건조 실행 시트 modal 12 · agent 39 행) 관문이 꼴째 떨어뜨리고 그 꼴을 쓴 긍정 발문 문항까지 함께 빠짐. 눈 확인 결함도 가장 많던 꼴(판례 modal 10/20 · agent 4/20) | 처분 ③ · 법령·판례 눈 확인 |
| ⑪★ | 반의어 꼴 조건 | 기속·재량은 「…행위」 앞에서만 · 적법·위법은 서술 꼴(「…하다·하여·하므로·하지·함·해」)만 — 꾸밈 꼴(「적법한 권한」)·이름씨 꼴(「위법이 있다」)·어찌 꼴(「위법하게」)·이유 절(「위법하다는 이유로」)은 둠 · 유효·무효는 꼴 짝 표(「유효하다↔무효이다」·「유효한↔무효인」·「유효함↔무효임」 …)로만 · 포함·제외·허용·금지는 바로 뒤가 풀이말 꼴·조사일 때만(「재병역판정검사 제외 대상」·「수수 금지 금품」 같은 이름씨 묶음은 둠), 허용·금지 꾸밈 꼴(「허용되는 요건」)·굳은 말(「허용되는 범위」), 부정된 포함·제외(「포함되어 있지 아니한 경우에도」) 둠 · **판례는 바꾼 낱말이 문장 끝 술어 안에 있을 때만**(바꾼 자리 뒤 글 ≤ 14 자) | 판례 눈 확인 첫 판 20 중 13 결함(「무효한」·「유효이다」·「적법이 있다」·「재량하는」·「위법한 권한」) → 가정·이중 부정·딸린 절 안의 반의어(「…주식수를 제외하면 의결정족수에 미달하여 … 주장은」)가 3~4 남아 끝 술어 조건 |
| ⑫★ | 양태 | 노력 의무(「노력하여야 한다」) 뺌(법령) · 판례 양태 규칙(「할 수 있다 → 하여야 한다」 한 방향 · 가능·해당 술어 뺌)은 코드에 두되 이 판은 판례 `modal` 꼴을 쓰지 않음(⑩) | 법령 눈 확인 · 판례 눈 확인 20 중 10 결함(「해당할 수 있다→해당하여야 한다」·「입증하여야 한다→할 수 있다」) |
| ⑬★ | 주체 바꾸기 | 문장에 부정 표지가 있으면 바꾸지 않음(새 버림 이름 `negated`) | 「법원이 … 판단을 할 수 없다」→「검찰총장이 …」 — 다른 주체도 그렇지 않아 참이 남음(판례 눈 확인 20 중 4) |
| ⑭☆★ | 자족성 | 같은 조의 항·호 가리킴(앞에 「제N조」 없는 「제M항」·「제K호」, 「제5조제1항제2호 및 제3호」처럼 이어진 참조는 둠) → `not_self_contained` · ★「한 사례」·의견 표지(다수의견·반대의견·별개의견·보충의견) → `case_ref` · ★뒤 판결로 폐기된 판결요지(「…판결로 본판결 폐기」) → `old_law` · ★목록 머리(「다음 각호의 어느 하나」) 규칙을 판례에도(판결요지가 인용한 법조문) | 처분 ⑥ · 판례 눈 확인 · 독립 자(판례 v7 산출 2 보기). 법령 `not_self_contained` 9,667 → 13,148 |
| ⑮☆ | 현행 기준 | 파라미터 `in_force_on`(기본 2026-11-25 — 처분 날짜) — 법령 문서의 원천 칸 시행일자가 그 뒤면 문서째 뺌(문서 장부 `not_in_force`) | 처분 ⑥. 출제 법령 164 가운데 1(도로교통법 시행규칙 — 시행 2027-01-01). 「오늘」을 코드가 읽으면 같은 입력이 날마다 다른 산출이 되므로(결정성·사후 검사 다시 짓기) 날짜를 파라미터로 고정 |
| ⑯☆ | 과목 몫 | 파라미터 `subjects{civil_law_ids, civil_share_max, priority_law_ids, priority_police_jurisdiction}`(기본 = 민법·상법·민사소송법·가족관계의 등록 등에 관한 법률 · 0.10 · 형법·형사소송법 · 목록 칸 「소관경찰청」 = 1 도 우선). 주제 법령(topic_key 첫 칸)으로 층 = 우선 · 그 밖 · 민사상사. 관문 앞에서 민사상사 문항을 몫 상한 안으로(문항 id sha256 순) — 검수 시트 분포 = 산출 분포 — 관문 뒤 양 상한에서 한 번 더, 양 상한은 (층, sha256) 차례로 자름. measure `trainset.exam.subjects` | 처분 ⑤. **헌법은 출제 법령 목록(사람 결정 D2-0628 ①)에 없어** 우선 목록에 넣을 법령 ID 가 없음(§22.19 ④) |
| ⑰ | 오류·장부 | 문항 장부에 `subject_quota` · 문서 장부에 `not_in_force` · 주체 꼴 버림에 `negated` | 0 도 「재어 보니 0」 |

**v1 에서 가져온 것 / 버린 것**: §22.16 과 같음(이 회차에 더한 v1 재료 없음).

**건조 실행**(그림자 출력 루트 — `output/` 에 쓰지 않음, 입력·경계 재료는 §22.16 과 같음; 마지막 코드(법령 v7 · 판례 v8 — 판례만 목록 머리 규칙 뒤 다시 돌림)의 `sheet --frame exam_item` → `exam`(판정 파일 없음 = 전부 보류 — 산출 0, 계약 그대로) → `exam`(가짜 전부 통과 판정 — 산출 수를 보려고, 검수 아님). 사후 검사(다시 짓기 바이트 대조·근접 재검사·겉 단서 포함) 모두 통과. ㉠ 2026-11-25)

| 잼 ㉠ | 법령 run | 판례 run |
|---|---|---|
| 산출 문항(가짜 전부 통과) | **2,598**(neg 2,222 · pos 376) | **660**(neg 606 · pos 54) |
| 거짓 보기 꼴별 | modal 1,617 · value 601 · agent 372 · antonym 371 · neg_drop 226 · penalty_swap 163 | charge 410 · neg_drop 225 · antonym 133 |
| 변형 가능 문장(ok / 시도) | modal 6,324 · value 1,065 · agent 642(`negated` 3,131) · antonym 470 · penalty_swap 355 · neg_drop 302 (/12,716) | neg_drop 855 · charge 644 · antonym 267 (/8,182) |
| 참 문장 → 묶음에 든 문장 | 62,346 → 12,618(`not_self_contained` 13,148 — 같은 조 항·호 가리킴 포함) | 36,729 → 7,667(`case_ref` 572 · `old_law` 70 · `list_header` 7) |
| 문항 장부 | 지어진 조합 2,906 → 과목 몫 `subject_quota` 308 → 2,598 · 근접 `eval_similar` 0 | 660 → 660 · 근접 0 |
| 겉모양 기준선(도구 NB) 전체 · neg · pos | 0.245 · 0.250 · 0.234 | 0.236 · 0.250 · 0.157(pos 54 — 판정 밖) |
| 부정 균형 · 숫자 균형 · 정답 최장 · 최단 | 0.002 · 0.005 · 0.247 · 0.264 | 0.028 · 0.000 · 0.247 · 0.259 |
| 정답 자리 A/B/C/D | 639 / 622 / 660 / 677 | 166 / 179 / 166 / 149 |
| 재사용(원 문장 1회 / 2회 · 같은 거짓 보기 되풀이) | 3,788 / 3,302 · **0** | 1,366 / 637 · **0** |
| 보기 글자 p10·p50·p90·평균 | 49 · 79 · 128 · 83.9 | 65 · 111 · 150 · 108.6 |
| 과목 층(우선 · 그 밖 · 민사상사) · 민사상사 몫 | 497 · 1,842 · 259 · **0.0997** | 534 · 108 · 18 · 0.027 |
| 많은 법령 | 형사소송법 166 · 군사법원법 160 · 형법 116 · 공직선거법 116 · 관세법 102 · 상법 100 · 민법 72 | 형법 487 · 형사소송법 45 · 행정소송법 40 · 폭력행위처벌법 13 |
| 시트 행(꼴 × 80) | 6 꼴 × 80 = 480 | 3 꼴 × 80 = 240 |
| 시간 · 최대 메모리(세 단계 합) | 13 분 9 초 · 8.5 GB | 16 분 56 초 · 7.0 GB |

- **독립 자**(규칙 코드를 쓰지 않는 스크립트 — 특징 16 개 정규식, 문항 단위 「하나뿐인 특징 고르기 / 하나만 다른 보기 빼기」·길이 순위 규칙, 로지스틱 회귀(보기 특징 + 유일 특징 → 정답, 2-겹 교차)): 한 특징 규칙 최고 — 법령 neg 0.263 · pos 0.269 · 판례 neg 0.267 · pos 0.324(54 문항 — 표준오차 약 0.06). 로지스틱 — 법령 neg 0.308 · pos 0.330 · 판례 neg 0.267 · pos 0.370(54 문항, 판정 밖). 고치기 전(첫 EX1b 판): 법령 pos 로지스틱 0.487 · 판례 neg 0.471.
- 결정성: 같은 재료를 다른 프로세스·다른 해시 씨앗(1·12345)으로 두 번 — 레코드 sha256 같음(법령·판례). 사후 검사 `trainset.exam_rederive` 가 매 run 통과.
- 독립 자(패턴 — 앞 조·항 가리킴·목록 머리·다음 가리킴·같다/준용 끝·지시어 머리·항목 표지·사건 지시·구법)로 전수: 법령 10,392 보기 0 · 판례 2,640 보기 1(원천 판결요지의 깨진 항목 표지 「뱌.」 — 표지 목록 밖 글자, 검수 몫).

**구현자 눈 확인**(마지막 코드 산출, 꼴마다 20 문항 — 결함 = 정답이 하나로 서지 않거나(거짓 보기가 사실상 참·말이 꼬여 판정 불가) 보기가 혼자 읽히지 않음 · ㉠). 화살표 = 이 회차 첫 판 → 고친 뒤.

| 원천 | value | modal | agent | antonym | neg_drop | penalty_swap | charge |
|---|---|---|---|---|---|---|---|
| 법령(결함/20) | 0 | 1 → 0(노력 의무 뺌 · 「설치·운영하여야→할 수 있다」 1 은 약함 — 검수 몫) | 0 | 2 → 0(고의↔과실 · 이름씨 묶음) | 0 | 0 | — |
| 판례(결함/20) | — | 10 → 꼴 뺌 | 4 → 꼴 뺌 | 13 → 3~4 → 0(끝 술어 조건) | 0 | — | 1 → 0(의견 표지) |

- 겉으로 쉬운 꼴(결함은 아님 — 검수 판정자·GPU 난이도 확인 몫): 판례 `charge`(「명예훼손죄→살인죄」 같은 엉뚱한 죄명) · 법령 `agent`(「법원은 → 사법경찰리는」) · 법령 `penalty_swap` 일부(「1년 이하의 징역 → 사형 또는 무기징역」).
- **data-engineer 독립 검증**(법령 v7 · 판례 v7 산출 — ㉢ 그쪽 잼, 스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/ex1b/de/ 직접 확인): 수지 대사·manifest·레코드 계약 전수·보존 목록 혼입 0·거짓 보기 코퍼스 실재 0 통과. 처분 ① 근접(옛 대조 글 법령 25·판례 619 적중 → 새 대조 글 0, 가짜 색인 양성 대조 60/60) · ③ conj·고의↔과실 0 · ④ 같은 거짓 글 되풀이 0(앞 회차 52%)·한 문항 같은 꼴 거짓 0 · ⑤ 민사·상사 9.97% · ⑥ 같은 조 항 지시 0.03%(앞 회차 18.6%)·시행 전 문서 0 — **통과**. 처분 ② 겉 단서 — 단순 규칙 자(특징 23 · 길이 순위)는 법령 neg 0.266 · pos 0.321(인용부호 든 보기 고르기) · 판례 neg 0.270, 앞 회차 「pos 양태 없는 보기」 0.568 → 0.242. **어휘 학습 자(낱말·낱말쌍·혼자 다른 특징 조건부 로짓, 문서 묶음 5-겹)는 법령 neg 0.516 · pos 0.463 · 판례 neg 0.345 — 불합격**, 판례 neg 「다른 보기와 죄명을 나누지 않는 보기 고르기」 0.385(charge 문항 0.486). 원인(그쪽 낱말 소거 실험): agent 대체 주어(사법경찰리 49/49 · 검찰총장 53/56 거짓)·antonym 방향(포함→제외 239/371)·modal 동사 꼬리별 원문 양태 일관(「통지할 수 있다」 100% 거짓)·pos 의 숫자·형벌어 · 판례 charge 바꾼 죄명이 다른 보기에 없음(3% vs 원 죄명 46%). → §22.19 ⑦

### 22.19 막힌 곳 · 선택지(EX1b — 조율자, 고르지 않음)

| # | 어디 | 측정값 vs 기준 | 원인 | 선택지 |
|---|---|---|---|---|
| ① | 판례 run 양 | 660 문항 vs 계약 어림 2.5천~4천(§22.10) · 60 : 40 이면 법령 상한 ≈ 440 → 합 약 1.1천 | 거짓 보기 재사용 0(처분 ④) · 겉 단서 관문(⑦) · 반의어 끝 술어 조건(⑪) · 판례 modal·agent 뺌(⑩)이 모두 판례 거짓 보기 공급을 줄임(변형 가능 문장 판례 1,766 · 묶음에 든 참 문장 7,667) | (a) 참 문장 길이 창 160 → 200(§22.4 ② — 설계 범위; 이 회차 중간 코드에서 판례 900 → 1,241 문항 ×1.38 · 보기 평균 110 → 128 자 ㉠) (b) 같은 원 문장을 **다른 꼴로** 한 번 더 거짓으로(같은 거짓 보기 글은 아님 — 처분 ④ 글자와 맞음) (c) 그대로 |
| ② | 발문 꼴 비 | neg : pos = 법령 86 : 14 · 판례 92 : 8 vs 계약 기대 2/3 : 1/3(D2-0689 실측 부정 발문 64~69%) | 처분 ② 「같은 꼴 거짓 ≤ 1」로 긍정 발문은 서로 다른 꼴 셋이 필요 — 법령은 양태 밖 꼴이 드물고, 판례는 꼴이 셋뿐(charge·neg_drop·antonym)이라 셋이 다 있어야 함 | (a) 「같은 꼴 ≤ 1」을 양태만(처분의 「특히 modal」)으로 좁히고 다른 꼴은 둘까지 (b) 긍정 발문에 실패한 닻을 부정 발문으로(비는 더 기욺) (c) 그대로 |
| ③ | 판례 긍정 발문 겉 단서 | 54 문항 — 도구 NB 0.157 · 독립 자 한 특징 0.324 · 로지스틱 0.370(문항이 적어 판정 밖, 표준오차 약 0.06) | 문항 수 부족 | ② 와 함께 정함 |
| ④ | 과목 우선 — 헌법 | 헌법 문항 0 | 출제 법령 목록(사람 결정 D2-0628 ①)에 헌법이 없음(헌법재판소법만 있음) — 처분 「헌법 우선」을 옮길 법령 ID 가 없음 | (a) 목록에 헌법을 더함(사람 값 — 목록 sha 가 바뀌어 mix·trainset 21 단계 영향) (b) 그대로(헌법은 판례 참조조문으로도 범위 밖) |
| ⑤ | 법령 run 과목 분포 | 우선 층 497(19%) · 그 밖 1,842(71%) · 민사상사 259(10%) — 상한이 없으면 군사법원법 160 · 공직선거법 116 · 관세법 102 가 경찰 소관 법령보다 많음 | 처분은 민사·상사 상한 + 양 상한 때 우선 — 양 상한(60 : 40 의 법령 상한 ≈ 판례 × 2/3)이 걸리면 우선 층(497)이 거의 다 차지 | 법령 상한 값(§22.14 [나] — 사람 값)을 정할 때 함께 봄 |
| ⑦ | 처분 ② 겉 단서 — 어느 자로 재나 | 도구 measure(낱말 9 개 NB) 꼴별 ≤ 0.25 · 단순 규칙 자 ≤ 0.27(법령 pos 인용부호 0.321) · 구현자 로지스틱 ≤ 0.33 vs **data-engineer 어휘 학습 자 법령 neg 0.516 · pos 0.463 · 판례 neg 0.345 · 판례 죄명 겹침 0.385** | 변형 꼴마다 바꿔 넣는 낱말 풀(대체 주어·반의어 방향·양태 동사 꼬리·죄명)이 거짓 보기에만 나옴 — 겉 특징 맞추기는 낱말 수준을 못 봄 | (a) 고침 회차: agent 대체 주어를 참 보기 주어 빈도 풀에서 · antonym 방향 균형 · modal 은 같은 동사 꼬리가 참 보기에도 있는 문항만 · charge 는 같은 문항 다른 보기의 죄명 집합에서 교체 + 어휘 단서 measure·사후 검사 추가(문턱 사람 값) (b) 계약 §22.7 문턱의 자를 지금 도구 NB 로 못박고 어휘 단서는 검수·GPU 난이도 확인(§22.9 ③)에 맡김 (c) 산출을 검수로 넘기지 않고 (a) 뒤 다시 잼 |
| ⑥ | §22.17 ⑤ 판례 주제 글 | 「죄에 관한 설명으로 …」·「총칙에 …」·「공판에 …」 그대로 | 처분에 없음(이 회차 안 고침) | §22.17 ⑤ 그대로 |

### 22.20 구현 기록 — EX1c 보정 둘째(2026-11-25, tool-builder — 조율자 처분 §22.19 ①②④⑤⑦, 규칙 판 ex-true-3 · ex-edit-3 · ex-item-3)

> **처분**(조율자 — 그대로 구현): ⑦ (a) 어휘 단서 고침 — 대체 주어를 참 보기 주어 빈도에 맞춤(거짓에만 나오는 주어 금지) · 반의어 방향 균형 · 양태 동사 꼬리별 균형 · 죄명은 문항 안 다른 보기의 죄명에서만 바꿈 + 새 사후 검사 **어휘 학습 자**(data-engineer 자 이식, 결정적 · 교차 검증) 발문 꼴별 ≤ 0.35(조율자 잠정 값 — 사람 보고) · ① (a) 길이 창 200 · 「법령 문항 ≤ 판례 문항 × 1.5」 · ② (a) 「같은 꼴 거짓 ≤ 1」은 양태만 · ④ 목록 밖 법령을 이 명령에만 더하는 자리(기본 빈 목록) + 헌법 어림 · ⑤ 경찰관 직무집행법·경범죄 처벌법 0 원인.
> **계약 문안과 달라진 곳**(contract-designer 문안 갱신 요청 — ☆·★): §22.4 ②(길이 창 200) · §22.4 ③(지시어 더함 — 아래 ⑨) · §22.5 표(주체 바꿀 이름 · 죄명 후보 · 반의어 조건) · §22.6 ③(긍정 발문 같은 꼴 — 양태·주체만 하나) · ⑦(양 상한에 판례 run 기준) · §22.7 표(어휘 학습 자 문턱 · 문항 단위 꼴 조건) · 새 파라미터 `extra_statutes`·`law_per_case_max` · 새 입력 `exam_case` · measure `trainset.exam.cue.lexical` · `trainset.exam.counts.law_cap` · config 키 제안 `trainset.exam.extra_statutes`(빈 목록)·`trainset.exam.law_per_case_max`(1.5) · 레시피 배선(EX-w): 법령 run 의 `exam_case` ← 같은 seed 판례 run 산출.

**결정(☆ = 처분을 옮김 · ★ = 계약 글자보다 좁힘/더함)**

| # | 곳 | 결정 | 까닭(㉠ 이 회차 잼) |
|---|---|---|---|
| ①☆ | 어휘 학습 자 `examrules.lexical_ruler` | 보기 특징 = 낱말(한글·숫자 덩이, df ≥ 10) · 이웃 낱말쌍(df ≥ 15) · 겉 깃발 14(부정·숫자·양태 끝맺음·괄호·인용·죄·벌칙·조·이음말·긴 보기 …) · 깃발마다 「문항 안 혼자 있음/혼자 없음」 · 길이 순위 · 죄명 고립 → 나이브 베이즈(라플라스 1, 거짓 쪽 로그 승산 합). neg 는 최고점·pos 는 최저점. 주제(`topic_key`) sha256 mod 5 의 5-겹 교차. 모형 둘(두 발문 꼴 함께 · 발문 꼴만) 가운데 높은 쪽(도구에 불리한 쪽). 표준 라이브러리·정수 셈·고정 차례 합 → 같은 산출이면 같은 값 · measure `trainset.exam.cue.lexical{neg, pos, by_kind}` · 사후 검사 `exam.cue_balance` 가 발문 꼴 문항 200 이상(`surface_stem_min`)이면 **기록 수(400 하한)와 무관하게** `EX_CUE_V1.lexical_max = 0.35` 판정(measure `judged`) → 넘으면 `cue_imbalance` | 처분 ⑦. data-engineer 이식용 자(`cue_rules.lexical_nb_accuracy` — 낱말만)는 EX1b 법령 산출에서 neg 0.451 로 그쪽 로지스틱(0.516)보다 약함 → 겉 깃발·혼자 다른 특징·죄명 고립을 더함: 같은 EX1b 산출에서 법령 neg 0.463 · pos 0.524 · 판례 neg 0.407(그쪽 로지스틱 0.516 · 0.463 · 0.345 ㉢ §22.18). 음성 대조(정답 무작위) 0.24~0.25 · 양성 대조(거짓에만 나오는 낱말) > 0.9(시험) |
| ②☆ | 주체 바꿀 이름 | 원천 run 참 문장 후보에서 주어 자리로 나온 이름의 셈(`EditCtx.agent_freq`)에 비례한 가중 해시 순(−ln u / 빈도 — 결정적) · 셈 0 인 이름은 쓰지 않음(새 버림 이름 `rare_target`) | 처분 ⑦ 「사법경찰리 49/49」 |
| ③☆ | 죄명 바꾸기 | 후보 여럿(`CHARGE_ALTS = 40`, 빈도가 가까운 차례) → 문항을 지을 때 **바꾼 죄명이 문항 안 다른 보기에 나오는 것만**(짝 후보를 그 죄명이 든 참 문장 먼저) · 문항 안 「죄명 고립 보기」(죄명이 있는데 다른 보기와 하나도 안 나눔)의 거짓 몫을 기대 몫 ± 0.10 안으로 | 처분 ⑦. 바꾼 죄명이 다른 보기에 늘 있게 하면 이번엔 고립 보기가 참이라는 단서(판례 pos 고립 보기 거짓 몫 0.48 · 기대 0.75 ㉠) |
| ④☆★ | 어휘 관문(문항 고르기) | 발문 꼴마다 받은 문항의 낱말별 (거짓 보기 수, 참 보기 수)를 들고, 조합의 보기 낱말(참 문장 후보 df ≥ 10 낱말 + 변형이 넣거나 뺀 낱말)마다 거짓 몫이 기대 몫(neg 0.25 · pos 0.75)에서 `LEX_TOL`(neg 0.10 · pos 0.15) 넘게 벗어나게 하는 조합은 버림(낱말 보기 8 이상, 벗어남을 줄이면 받음). 벗어남 합은 점수에도 | 처분 ⑦ 「반의어 방향 · 양태 동사 꼬리」. 변형 낱말에만 걸면 참 보기 쪽 쏠림(「통지하여야」 참 99%)이 남음 → 보기 낱말 전부. neg 0.10: 어휘 자의 pos 정확도는 neg 에서 배운 「거짓 낱말」이 pos 의 거짓 보기 셋에 조금씩 새어 쌓인 몫(pos 만 학습 0.22 · 함께 학습 0.354 ㉠) — neg 0.15 면 법령 pos 0.354(문턱 밖)·판례 pos 0.388 |
| ⑤★ | 꼴별 「바꾼 글이 다른 보기에도」 | 수치 = 네 보기 모두 숫자 + 바꾼 단위(「일」·「년」)가 다른 보기에도 숫자 뒤 · 벌칙 끼워 넣기 = 네 보기 모두 「…에 처한다.」 · 반의어 = 바꾼 반의어 낱말 · 주체 = 바꾼 이름 · 부정 걷어내기 = 바꾼 끝맺음(「…있다.」·「…한다.」)이 다른 보기에도 | EX1b 양태 규칙과 같은 생각. 전체 자가 문턱 안이어도 꼴별은 수치 0.55 · 반의어 0.45 · 주체 0.40(「이내에」·「제외한다」·「사법경찰리는」이 거짓 보기에만) → 수치 0.22~0.32 · 반의어 0.31~0.41 · 주체 0.10~0.21 ㉠ |
| ⑥★ | 혼자 다른 겉 특징 균형 | 문항 안 겉 특징(긴 보기 100자 이상·양태·이음말 …)이 한 보기에만 있거나 한 보기에만 없을 때, 그 보기가 정답인 몫을 0.25 ± 0.08 안으로(문항 20 이상) | 「혼자 긴 보기는 정답이 아님」(법령 neg 혼자 긴 보기 거짓 몫 0.08) · 「혼자 「및·또는」 든 보기」 0.15 ㉠ |
| ⑦☆★ | 긍정 발문 같은 꼴 | 「같은 꼴 거짓 ≤ 1」은 **양태와 주체만**(☆ 양태 + ★ 주체) · 정답(참) 후보는 변형 자리가 있는 문장 먼저 | 처분 ②. 주체를 풀면 거짓 셋이 모두 「법원은」이 되고 참 보기만 다른 주어(눈 확인 20 중 다수) · 변형 못 하는 문장이 정답이면 「일 이내에」 없음으로 풀림 |
| ⑧☆ | 길이 창 | `EX_LEN_V1 = (40, 200)` | 처분 ① (a) |
| ⑨★ | 자족성 더함 | 「이 법·이 영·이 규칙」 머리는 **둠**(계약 §22.4 ③ 글자 그대로 — 판 2 까지 「이」 한 글자 규칙에 걸려 빠졌음, 계약 위반 고침) · 판례 지시어 더함(여기서·여기에서·이와 달리·그와 달리·만약 그·만약 이·그럼에도·요컨대·결국·그렇다면) · 판결요지 안 「(가)」「(나)」 논증 표지로 시작하는 문장 → `not_self_contained` | ⑤ 원인 추적 · 판례 눈 확인 20 중 4(「여기서의 ‘소비자’에 …」·「이와 달리 …」·「만약 그러한 조치를 …」·「(나) 동산매매의 경우에도 …」) |
| ⑩★ | 반의어 「포함·제외」 | 「…도 (이를) 포함」·「모두 포함」·「…뿐(만) 아니라」 문장은 바꾸지 않음(`polarity_ambiguous`) | 판례 눈 확인 20 중 4~5 — 「…뿐만 아니라 …도 제외한다」처럼 말이 꼬여 법이 아니라 문장 모양으로 거짓이 드러남 |
| ⑪☆ | 법령 문항 상한 | 파라미터 `law_per_case_max`(기본 1.5) + 선택 입력 `exam_case`(같은 seed 판례 run 의 `exam_sft_jsonl`, 제어 — 부모 아님, 법령 run 만 — 판례 run 에 주면 `inputs.exam_case` input_invalid). 상한 = ⌊판례 문항 × 1.5⌋, `max_items` 와 함께면 작은 쪽. measure `trainset.exam.counts.law_cap{case_items, law_per_case_max, cap}`(입력 없으면 null) | 처분 ① — 원천별 run 이라 법령 run 이 판례 run 산출 수를 읽어야 함(사람이 수를 옮겨 적지 않게) 〔**법령 상한의 판례 연동 해제(D2-0708 ①, 2026-11-28 적용)** — 레시피 `trainset_exam_law` 에서 `exam_case`·`law_per_case_max` 줄을 지움 → 선택 입력 없음 = 상한 없음(measure `law_cap` null). 도구 기능은 그대로 · §22.32.8〕 |
| ⑫☆ | 목록 밖 법령 | 파라미터 `extra_statutes`(법령 ID 6자리 목록, 기본 빈 목록) — 출제 법령 목록에 이 명령에서만 더함(exam·sheet exam_item 모두 — 시트 = 산출 분포). 목록 파일·sha 는 그대로 | 처분 ④ |
| ⑬ | 판례 짝 후보 창 | 판례 run 만 창 48 · 거짓 후보 16(`WINDOW_CASE`·`FALSE_TRY_CASE`) | 죄명·끝맺음 조건으로 맞는 짝이 드묾(문항 335 → 397 ㉠ 중간 코드) |
| ⑭ | 진단 | 조합 거부 이름별 셈(`ExamBuilt.reject_why` — measures 에 넣지 않음) | 판례 문항이 286 으로 떨어진 원인(죄명 조건 520만 조합)을 잼 |

**⑤ 경찰관 직무집행법·경범죄 처벌법 0 문항 — 원인(㉠ 법령 학습 뷰 문서를 법령 run 재료 함수로 문서 하나씩)**: 둘 다 출제 법령 목록에 있고 범위 안(`in_scope`)이다. 0 인 까닭은 **보존 경계** — 경직법 조문 문장 134 가운데 B1 보존 조 22 · B1′ 보존 조문 문항의 오답 조 74 = 96(72%), 경범죄 처벌법 87 가운데 20 + 50 = 70(80%)이 빠지고(경찰 핵심 법령이라 평가 보존 조문이 몰림), 남은 문장이 경직법 5(4 조) · 경범죄 4(2 조)였는데 모두 변형 자리가 없음(수치·양태·주체·반의어·부정·벌칙 모두 `no_*_site`) → 거짓 보기를 지을 수 없어 문항 0. 고친 것: 「이 법은 …」(제1조 목적) 같은 문장이 「이」 지시어 규칙에 걸리던 계약 위반(⑨) — 고친 뒤 남은 문장 경직법 8 · 경범죄 5, 그래도 변형 자리가 있는 문장이 없어 문항 0 그대로. 경계(B1·B1′)는 계약 §7 이라 이 도구가 풀지 않음(§22.21 ②).

**④ 헌법 어림**(㉠ `extra_statutes = ["001444"]`(대한민국헌법, 법령 학습 뷰 `law:0014441987102900010`) 건조 실행 — 중간 코드, 어휘 관문 neg 0.15 판): 법령 run 범위 문서 163 → 164, 문항 1,834 → 1,856 · 그 가운데 헌법 주제 문항 **16**. 판례 run 변화 0(범위 문서 18,953 그대로 — 헌법 조를 참조조문에 든 형사·일반행정 판례는 이미 다른 출제 법령으로 범위 안이고, 주제는 참조조문의 목록 안 첫 조라 헌법 주제가 생기지 않음).

**v1 에서 가져온 것 / 버린 것**: §22.16 과 같음(이 회차에 더한 v1 재료 없음).

**건조 실행**(그림자 루트 — `output/` 에 쓰지 않음, 입력·경계 재료 §22.16 과 같음; `sheet --frame exam_item` → `exam`(판정 없음 = 전부 보류) → `exam`(가짜 전부 통과 판정 — 검수 아님). 판례 run 먼저, 법령 run 은 판례 run 산출을 `exam_case` 로 받음. ㉠ 2026-11-25 마지막 코드)

| 잼 ㉠ | 법령 run | 판례 run |
|---|---|---|
| 참 문장 → 묶음에 든 문장 | 62,346 → 13,475(`not_self_contained` 13,191 · `length_out` 6,487 — 창 200) | 36,729 → 10,049(`length_out` 12,788 · `not_self_contained` 3,844 · `case_ref` 776) |
| 변형 가능 문장(ok / 시도) | modal 6,676 · value 1,156 · agent 666 · antonym 541 · penalty_swap 372 · neg_drop 326 (/13,553) | neg_drop 1,107 · charge 801 · antonym 299 (/10,613) |
| 닻 → 단서 거부 · 지어진 문항 | 12,546 → 11,242 · 1,304 | 9,865 → 9,587 · 278 |
| 관문 앞 문항(시트 모집단) | 1,196(과목 몫 `subject_quota` 108) — neg 910 · pos 286 | 278 — neg 121 · pos 157 |
| 시트 행(꼴별) · 가짜 전부 통과 판정의 꼴 채택 | value·modal·antonym·neg_drop 각 80 채택 · **agent 49 · penalty_swap 78 행 → 80 미만 자동 탈락** | charge·neg_drop 각 80 채택 · **antonym 40 행 → 자동 탈락** |
| 산출(가짜 전부 통과) | **357**(neg 284 · pos 73) — `review_failed` 127 · `subject_quota` 121 · **법령 상한 `max_items` 699**(상한 = ⌊판례 238 × 1.5⌋ = 357 — `law_cap`) | **238**(neg 107 · pos 131) — `review_failed` 40 |
| 거짓 보기 꼴별 | modal 263 · value 145 · antonym 60 · neg_drop 35 | charge 345 · neg_drop 155 |
| 어휘 학습 자(도구) neg · pos | 0.243 · 0.233(상한 없을 때 1,196 문항: 0.238 · 0.336) | 0.187 · 0.290 |
| 겉모양 기준선(도구 NB) 전체 · neg · pos | 0.239 · 0.262 · 0.219 | 0.269 · 0.308 · 0.252 |
| 부정 균형 · 숫자 균형 · 정답 최장 · 최단 | 0.011 · 0.013 · 0.244 · 0.246 | 0.062 · 0.008 · 0.197 · 0.273(기록 238 — 판정 하한 400 밖) |
| 정답 자리 A/B/C/D | 81 / 86 / 95 / 95 | 69 / 47 / 59 / 63 |
| 재사용(원 문장 1회 / 2회 · 같은 거짓 보기 되풀이) | 1,134 / 147 · **0** | 714 / 119 · **0** |
| 보기 글자 p10·p50·p90·평균 | 48 · 76 · 129 · 83.4 | 66 · 118 · 174 · 118.2 |
| 과목 층(우선 · 그 밖 · 민사상사) | 148 · 209 · 0 | 198 · 39 · 1 |
| 많은 법령·주제 | 형사소송법 50 · 도로교통법 33 · 형법 23 · 관세법 18 · 군사법원법 17 | 형법 190 · 행정소송법 23 · 형사소송법 7 |
| 사후 검사 | 전부 통과(다시 짓기 바이트 대조·근접 재검사·겉 단서 · 어휘 자) | 전부 통과 |
| 시간 · 최대 메모리(세 단계) | 20 분 33 초 · 8.6 GB | 25 분 23 초 · 7.2 GB |

- 결정성: 같은 재료를 다른 프로세스·다른 해시 씨앗(1·12345)으로 두 번 — 레코드 sha256 같음(법령 1fe993bc1219 · 판례 20f8fed180a8). 사후 검사 `trainset.exam_rederive`(다시 지어 바이트 대조) 통과.
- **data-engineer 어휘 학습 자 재측정**(그쪽 `de/ruler.py` — 로지스틱 · 낱말·쌍·겉·혼자 다른 특징, 문서 묶음 5-겹; 그 스크립트를 그대로 이 산출에 돌림 ㉠): 

| 자 | 법령 neg · pos | 판례 neg · pos | 음성 대조(정답 무작위) |
|---|---|---|---|
| data-engineer 로지스틱(λ 셋 가운데 최고 · 발문 꼴만 학습) | 0.285 · 0.260(꼴만 0.288) | 0.178 · 0.260(꼴만 0.275) | 법령 0.22~0.25 · 판례 0.27~0.29 |
| 도구 이식 자(`lexical_ruler`) | 0.243 · 0.233 | 0.187 · 0.290 | 0.24~0.25(시험 · 옛 산출) |
| EX1b 산출(같은 두 자, 참고) | 그쪽 0.516 · 0.463 / 도구 0.463 · 0.524 | 그쪽 0.345 · 0.421 / 도구 0.407 · 0.544 | — |

  두 자가 같은 쪽으로 움직이고 모두 0.35 안(차 ≤ 0.05 — 법령 neg 는 그쪽이 0.04 높음, 판례 pos 는 도구가 0.03 높음). 죄명 고립 규칙(그쪽 `charge_rule.py`): 판례 neg charge 문항 0.486 → **0.174**(우연 아래 — 고립 보기가 정답인 문항 0/17: 거꾸로 「고립 보기는 정답이 아님」 단서가 작게 남음, 문항 17 이라 관문 예열 20 전).

**구현자 눈 확인**(꼴마다 20 문항 — 결함 = 정답이 하나로 서지 않거나(거짓 보기가 사실상 참·말이 꼬여 판정 불가) 보기가 혼자 읽히지 않음 · ㉠). 법령 양태·반의어 · 판례 세 꼴은 마지막 산출, 법령 나머지 꼴은 같은 변형 규칙의 바로 앞 판 산출(고르기 관문만 다름).

| 원천 | value | modal | agent | antonym | neg_drop | penalty_swap | charge |
|---|---|---|---|---|---|---|---|
| 법령(결함/20) | 0 | 0(약함 2 — 「주의의무를 다할 수 있다」·「연임하여야 한다」) | 0(겉으로 쉬움 — 「법원은 … 송치」) | 0(약함 1) | 0 | 0(겉으로 쉬움 — 「폭행 → 무기 또는 5년 이상」) | — |
| 판례(결함/20) | — | — | — | 4~5 → **0**(⑩) · 자족성 4 → 0(⑨) | 0 | — | **2**(가: 「공동으로 업무상횡령죄를 범한 경우 공범자는 … 이득액」(원 사기 — 특경법 이득액 법리는 횡령에도 같음) · 「절취 목적으로 회사 사무실에 들어간 것 → 건조물침입죄」(원 주거침입 — 사실상 참)) |

**v2 — 마지막 코드(40ec0ab) 건조 실행**(위 표는 v1 — 커밋 214424f 앞 코드; data-engineer 독립 검증이 v1 에서 찾은 판례 pos 「죄명 없는 보기 혼자」 단서 0.363 → 죄명 덩이 유무를 문항 단위 특징(혼자 다른 특징 균형)에 더함 · 머리 지시어 「첫째·둘째…·이에(따라)」 더함, ㉠ 2026-11-25): 판례 **219**(neg 99 · pos 120 · `review_failed` 41 — antonym 시트 41 행) · 법령 **328**(neg 261 · pos 67 · 상한 ⌊219 × 1.5⌋ = 328 · `review_failed` 127 — agent 57·penalty_swap 70 행 · 관문 앞 1,268) → 합 **547**. 도구 어휘 자 법령 neg 0.241(**판정 — 통과**) · pos 0.254 · 판례 neg 0.253 · pos 0.250(판정 하한 밖). data-engineer 로지스틱(그쪽 스크립트 그대로 ㉠) 법령 neg 0.272~0.291 · pos 0.239~0.254 · 판례 neg 0.172~0.192 · pos 0.275~0.292, 음성 대조 0.21~0.34. 「죄명 없는 보기 혼자」 pos 규칙 0.317(v1 0.363). 상한 없는 법령 1,268 문항의 pos 는 0.364(문턱 밖 — §22.21 ④). 판례 부정 균형 0.094(기록 219 — 판정 하한 400 밖). 사후 검사 전부 통과 · 시간 판례 25 분 · 법령 21 분.

### 22.21 막힌 곳 · 선택지(EX1c — 조율자, 고르지 않음)

| # | 어디 | 측정값 vs 기준 | 원인 | 선택지 |
|---|---|---|---|---|
| ① | 양 | 판례 **219** · 법령 상한 ⌊× 1.5⌋ = **328** → 합 **547**(v2; v1 238·357·595) vs 계약 어림 4천~7천(§22.10) · EX1b 판례 660 | 어휘 관문(④)·꼴별 조건(⑤)·죄명 조건(③)이 판례 거짓 보기 공급(변형 가능 문장 판례 약 2.2천)을 문항으로 잇는 길을 좁힘(판례 닻 9,865 가운데 9,587 이 단서 거부 ㉠) · 판례 antonym 꼴은 시트 행 40 이라 자동 탈락. 법령은 상한이 없으면 관문 앞 1,196 | (a) 그대로(품질 쪽 — 어휘 자 문턱 안) (b) 어휘 관문 neg 0.15 로(관문 앞 판례 383 · 법령 1,834, 대신 법령 pos 0.354 문턱 밖 · 판례 pos 0.388(판정 하한 밖)) (c) 판례 재료 넓힘(115 판례·재결례·형사 QA 판결요지 원천 run — §22.10 「늘리는 길」) |
| ② | 경직법·경범죄 0 | 원인 = 보존 경계(경직법 72%·경범죄 80% 문장이 B1·B1′ 로 빠짐) + 남은 문장에 변형 자리 없음 | 경찰 핵심 법령에 평가 보존 조문·그 오답 조가 몰림(계약 §7 — 풀면 평가 오염) | (a) 그대로(보존 우선) (b) B1′(오답 조) 를 exam 에만 풀기(계약 §7 변경 — 평가 문항의 오답 보기 조를 학습 문항의 참 보기로 씀; 소거 단서 위험) (c) 시행령·시행규칙 쪽 문항으로 보완(이미 목록 안 — 지금도 같은 경계) |
| ③ | 판례 `charge` | 눈 20 중 2 결함(가 — 가까운 죄끼리 바뀌어 법리가 같음) | 처분 「문항 안 다른 보기의 죄명에서만」이 같은 장 안 가까운 죄(사기↔업무상횡령 · 주거침입↔건조물침입 · 공무집행방해↔업무방해의 「위계」 정의)를 고름 | (a) 검수 관문(EX-rev)이 꼴째 판정(지금) (b) 법리를 나누는 죄 짝(특경법 대상 재산죄 · 침입죄 무리 · 「위계」 공통)을 막는 표를 더함(판 올림) (c) 정의·법리 문장(「…라 함은」·「…의 본질은」)의 죄명은 바꾸지 않음 |
| ④ | 문턱 근처 | 법령 pos 어휘 자 — 상한 없을 때 v1 0.336 · **v2 0.364(문턱 밖 — 상한 없이 돌리면 그 run 실패)** · 상한 뒤 0.25(67 문항 — 판정 밖). 고르기의 작은 차로 0.33~0.37 을 오감(문턱 0.35 · 판정 하한 200 문항) — 상한으로 문항이 줄면 판정 밖 | 긍정 발문은 거짓 보기 셋의 작은 새어 나감이 쌓임(④) | 문턱 값(사람 보고 — 조율자 잠정 0.35)을 정할 때 함께 봄 |
| ⑥ | 검수 표본 부족 꼴 | 시트 행 법령 agent 49 · penalty_swap 78 · 판례 antonym 40 < 표본 80 → 가짜 전부 통과 판정으로도 꼴째 탈락(`review_failed` 법령 127 · 판례 40 문항) | 어휘 관문·꼴별 조건(⑤)·긍정 발문 주체 하나(⑦)가 그 꼴 문항을 줄임 | (a) 그대로(이 판에서 세 꼴 빠짐) (b) 그 꼴만 표본 크기를 공급 수로(D2-0694 「80」 — 사람 값) (c) 재료 넓힌 뒤 다시 |
| ⑤ | 헌법 | 헌법을 더하면 법령 +16 문항 · 판례 +0 | 출제 법령 목록에 헌법 없음 · 판례 주제는 참조조문 첫 조 | 사람 값 — `trainset.exam.extra_statutes = ["001444"]` 로 이 명령만 더함(목록 sha 불변, 다른 단계 낡음 없음) 또는 그대로 |

### 22.22 판 N+1 문안 — 기출꼴 「생성 몫」의 trainset 쪽: `exam_pool` · `exam_gen`(사람 결정 D2-0700, 계약 문안 2026-11-26 — 구현 회차 EG1 대기)

> **왜**: D2-0699 — 규칙판은 「바꿀 자리가 결정적으로 확정되는 문장」만 써서 양이 547 에 묶이고 경찰학·경찰행정학·경찰실무 재료가 없다. 사람은 「참 = 원문, 거짓만 생성 + 엄격 검증」 경로를 열었다(D2-0700 ①). 거짓 문장은 새 생성 도구 `examgen`(계약 `docs/tools/examgen.md` — 자리 결정 §1)이 쓰고, **이 도구는 그 앞(참 후보 풀)과 뒤(문항 짓기)를 맡는다** — 문장 자르기·주제·경계·문항 짓기·지름길·어휘 학습 자·근접 대조·검수 관문·결정적 응답을 규칙판 코드 그대로 쓰기 위해서다(규칙 한 벌의 주인이 하나).
> **범위**: 계약 문안. 코드·tool.toml·types.toml·config·레시피는 회차 EG1·EG3·EG-w(examgen.md §12). 기존 명령(`exam` 포함)의 출력 규칙은 바꾸지 않는다 — 호환 증명은 §22.11 「판·호환」과 같은 법.
> **봉인 규칙**: §22 머리글 그대로(D2-0691).

#### 22.22.1 `trainset exam_pool` — 원천 하나 → 참 후보 문장 풀(`exam_pool_jsonl`, 모델 호출 0)

| 역할 | 타입 | 필수 | 무엇 |
|---|---|---|---|
| `clean` | clean_text_jsonl — law · precedent · **police_textbook · police_manual** | 예 | 재료. 원천은 `meta.source` 로 판정(넷 밖 → `source_not_allowed`) |
| `statute` | clean_text_jsonl(`law-clean`) | 판례 run 만 | §22.4 ⑤ 주제 · 이웃 범위 |
| `marks`·`registry`·`registry_final`·`blocklist`·`near_index` | `exam` 과 같음 | `exam` 과 같음 | 경계 B1~B3 — **풀에 든 문장은 모두 보기 출처로 쓸 수 있는 문장**(거짓 보기 재료가 보존 문장이면 안 됨 — `exam.origins_unregistered` 와 같은 뜻을 풀 단계에서 먼저) |

① **법령·판례**: `exam` 의 참 문장 규칙(지금 판 `ex-true-3` — §22.4 + §22.20 ⑧⑨)·범위(§22.3 + `extra_statutes` — 헌법 `001444`, D2-0700 ②)·주제 함수 그대로. 함수를 새로 쓰지 않고 `exam` 이 부르는 것을 부른다.
② **교재·매뉴얼 — 새 자르기 규칙 `ex-true-tb-1`**(계약 상수, 어기면 빼고 이름별로 셈):
   1. **줄**: 정제 학습 뷰 글의 본문 줄만 — 머리줄(`#`)·표 줄(`|` 가 든 줄)·그림·표 제목 줄(「<그림 N>」·「[표 N]」·「그림 N」 머리)·쪽 머리말·꼬리말(정제가 이미 걷음) 밖. 목록 머리표(①·1.·1)·가.·(1)·-·•·○·□·ㅇ)는 떼고 그 뒤 글을 문장으로 → `not_body`.
   2. **문장**: 「다.」 + 공백·줄 끝(§22.4 ① 과 같은 규칙) · 길이 40~200(`EX_LEN_V1`) → `not_sentence`·`length_out`.
   3. **자족성**: §22.4 ③·§22.20 ⑨ 의 지시어·이음말 목록 + 교재 덧붙임 `EX_ANAPHORA_TB_V1`(「예컨대·예를 들어·즉·그러나·하지만·반면·특히·이를·이것·그것·첫째·둘째·셋째」) → `not_self_contained` · 책 안 지시(「앞서·위에서·아래·다음과 같이·후술·전술·본 장·이 장·이 절·이 책·본 교재·필자·저자·그림·표·사례」) → `doc_ref`.
   4. **참이 원문 밖 사정에 기대는 문장**: 저자 의견 꼬리(「생각된다·바람직하다·필요가 있다·할 것이다·여겨진다·보인다」) → `opinion` · 시점 매인 문장(4 자리 연도 + 「년(도)」, 「현재·최근·올해·작년」) → `time_bound`(통계·현황은 바뀜 — 조사 문서 §3.3 「낡은 정답」) · **조문 번호가 든 문장**(「제N조」) → `statute_ref_tb`(조문 내용은 법령 원천이 현행 글로 공급, 교재의 개정 전 조문 인용을 참 보기로 쓰지 않음).
   5. **주제**(`topic_key`): (문서, 가장 가까운 2단계 이하 머리줄) — 머리줄 번호(「제3절」·「Ⅱ.」·「1.」)를 뗀 글이 발문 주제 글, 30자 넘거나 없으면 교재 이름(매뉴얼은 「경찰 업무」). 한 문항의 네 출처는 같은 주제 안 **서로 다른 문단**(빈 줄로 가른 덩이) — 법령의 「서로 다른 조」에 해당.
   6. 매뉴얼은 같은 바이트 묶음(정제가 이미 하나로)·제목 메타 없음 — 근거 표기는 「경찰 업무 매뉴얼」만(§22.22.2 ⑥).
③ **과목**(`subject` — 계약 상수 표 `EG_SUBJECTS_V1`, 닫힌 목록 = 헌법·경찰학·형사법·형법·형사소송법·경찰행정학·경찰실무·범죄학·그 밖): 법령 = 법령 ID → 과목(형법·형사소송법·헌법은 자기 이름, 경찰 조직·작용 법령과 행정 일반법은 경찰학, 그 밖 출제 법령은 「그 밖」) · 판례 = 주제 법령의 과목 · 교재 = 책 이름 → 과목(경찰학개론 → 경찰학, 경찰경무론 → 경찰행정학, 수사·교통·경비·생활안전·외사·안보 교재 → 경찰실무, 범죄자 프로파일링 → 범죄학 …) · 매뉴얼 = 경찰실무. 표 초안은 EG1 이 짓고 규칙표 검수 선례(D2-0520 ① — 두 에이전트가 행마다 대조)로 확정 — 과목은 **분포 맞추기 재료**일 뿐 참·거짓에 닿지 않아 결함 기준(D2-0694) 대상은 아님.
④ **앞뒤 문장**: 같은 문단의 바로 앞·뒤 문장 글(없으면 빈 글) — 생성 프롬프트의 맥락(바꾸지 않음).
⑤ **이웃 8**(`neighbors`): 같은 **범위** 안에서 글자 3-그램 자카드가 높은 차례 8 문장(자기·같은 문장 글 뺌, 같은 점수는 문장 열쇠 sha256 순 — 결정적). 범위 = 법령: 그 법령 문서 전체 문장 · 판례: 같은 주제 판례 판결요지 + 주제 법령 문서(§22.5 「다른 곳이 같은 말」 풀과 같음) · 교재: 같은 책 전체 · 매뉴얼: 같은 문서. **풀 조건(길이·자족성)을 지나지 못한 문장도 이웃이 될 수 있다** — 거짓을 참으로 만드는 문장은 어디에나 있을 수 있어서. 판정 모델 둘이 「관련 문장이 진술을 참으로 만드나」를 볼 재료(examgen §4.2·§4.3 — D2-0700 ③ 의 판정 쪽).
⑥ **산출 타입**(types 반영은 EG3):

```toml
[types.exam_pool_jsonl]
status = "v1-draft"   # 생산자 trainset exam_pool(docs/tools/trainset.md §22.22.1) — 소비자 examgen generate
provenance_class = "derived"
summary = "기출꼴 보기의 참 후보 문장 풀 — 정제 원문 한 문장(구간)·주제·과목·앞뒤 문장·같은 범위 이웃 8"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, meta{source, source_doc_id, unit_key, topic_key, topic_label, subject, family, split, exposure_key}, anchor{doc_id, start, end, text}, context{prev, next}, neighbors[{key, text}], rules{true, pool}}"
# id = 문장 열쇠 "<doc_id>#<start>-<end>"(정제 학습 뷰 글 코드포인트, NFC). family = norm(조 단위) | case(사건 단위) | text(교재·매뉴얼 — 문단 단위)
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "pool.anchor_text",       # anchor.text = 부모 정제 문서 [start, end) 글
          "pool.neighbors_scope",   # 이웃 8 이 같은 범위 안 · 자기 문장 아님 · 글 = 부모 원문 구간
          "pool.unregistered"]      # 닻 출처가 보존 목록·평가 단위에 없음(exam.origins_unregistered 와 같은 함수)
requires = ["pool.anchor_text"]     # 소비자(examgen): 닻 글이 원문 그대로 — 거짓 문장의 한 자리 차이를 이 글 기준으로 잼
```

파라미터: `seed` · `police_statute_ids_path`·`_sha256`·`extra_statutes`(`exam` 과 같은 config 키 — 값 한 곳) · `subjects`(§22.20 ⑯ 의 과목 몫 파라미터와 같은 키 — 민사상사 상한 그대로 적용). measures: `trainset.exam_pool.counts{source, subject, family}` · `trainset.exam_pool.ledger`(후보 → 버림 이름별 → 남음) · `trainset.exam_pool.neighbors{p50_jaccard}` · `trainset.rule_version`(`ex-true-3`·`ex-true-tb-1`·`ex-pool-1`). 오류: 기존 이름만(`source_not_allowed`·`input_invalid`·`share_tag_unknown`).

#### 22.22.2 `trainset exam_gen` — 원천 하나 + 채택된 거짓 문장 → 기출꼴 기록(`exam_gen_sft_jsonl`, 모델 호출 0)

| 역할 | 타입 | 필수 | 무엇 |
|---|---|---|---|
| `clean`·`statute`·경계 재료 | `exam_pool` 과 같음 | 같음 | 참 보기 재료 · 경계 |
| `pool` | exam_pool_jsonl(같은 원천·같은 seed) | 예 | 주제·과목·문단 — 다시 자르지 않고 풀의 문장 집합을 참 후보로(풀 ≠ 이 run 재료면 `input_invalid` — `inputs.pool_same`: 풀의 부모 clean·statute content_id = 이 run 의 입력) |
| `gen_false` | **exam_false_jsonl**(examgen — 같은 원천) | 예 | 거짓 보기 공급 |
| `exam_gen_review` | audit_sheet 판정(제어) | 아니오 | 갈래(= 원천) 관문 — 없으면 전부 `review_pending`(§22.9 ② 와 같은 흐름) |
| 산출 `exam_gen` | **exam_gen_sft_jsonl** | — | 기록 · `logs/dropped.jsonl` |

① **문항 짓기 = `exam` 의 길 그대로**(§22.6 + §22.20 ②~⑦·⑬): 주제 묶음 · 발문 꼴 해시(부정 약 2/3 · 긍정 약 1/3) · 네 출처 서로 다른 문서·조·문단 · 재사용 상한 · 정답 자리 해시 · 문항 id. **바뀌는 것은 거짓 공급 하나**: 변형 꼴 표(`EDITS_OF[family]`)를 꼴 하나 `gen` 으로 바꾸고, 그 함수는 `gen_false` 에서 그 원 문장 열쇠(`anchor.key`)의 채택 거짓을 찾아 `Edit(kind="gen", at, from, to)` 로 돌려준다(없으면 `no_gen_false`). 규칙 변형(여덟 꼴)과 한 문항 안에서 섞지 않는다(검수 갈래·몫 셈을 깨끗이 — 규칙판 문항은 `exam` 산출).
② **긍정 발문 = 참 1 + 거짓 3** — 거짓 셋은 서로 다른 원 문장의 채택 거짓(examgen.md §13 ② 확인 요청). §22.20 ⑦ 「같은 꼴 거짓 ≤ 1」은 `gen_kind` 의 `agent`·`modality` 에 같은 뜻으로 건다.
③ **기계 재검사**(거짓 하나마다 — 받은 산출을 믿지 않음, D2-0700 ①③ 의 기계 쪽): `egf.single_site` 를 정제 원문으로 다시 셈 · `common_reason`(§22.5 공통 조건 — 부정 셈 · **다른 곳이 같은 말** ①②③: 바꾼 문장·바꾼 절·바꾼 값이 범위 풀에 있으면 `edit_true_elsewhere`) 그대로. 교재·매뉴얼 범위 풀 = 같은 책·같은 문서 전체 문장(⑤ 이웃 범위와 같음).
④ **지름길·어휘 학습 자·근접**: §22.7 문항 단위 다섯 · 어휘 관문(§22.20 ④~⑥) · 산출 단위 `exam.cue_balance`(정답 자리 · 부정·숫자 균형 · 최장·최단 · 단서 낱말 · 겉모양 기준선 · **어휘 학습 자 ≤ 0.35** — 발문 꼴 문항 200 이상일 때 판정, 문턱은 계약 상수 `EX_CUE_V1` 그대로 — D2-0700 ④) · 문항 글 근접 B4·B7(발문 + 보기 넷 — D2-0700 ⑤ 「주제 + 보기」). 시범(갈래마다 약 200 문항 — 발문 꼴당 200 미만)에서는 판정 하한 밖이라 measure 만 — 전체 run 에서 판정.
⑤ **과목 몫**: `subjects` 파라미터 그대로(민사상사 상한) — 과목 목표 분포는 examgen 의 닻 몫이 맞춤(문항 단에서 다시 자르지 않음, 다만 measure `trainset.exam_gen.subjects`).
⑥ **응답** = §22.8 틀 그대로(판 `ex-resp-1` — 같은 함수). 근거 표기에 교재(「(근거: 경찰대학 교재 「<책 이름>」)」)·매뉴얼(「(근거: 경찰 업무 매뉴얼)」)을 더함 — 틀 판 `ex-resp-2`(법령·판례 줄 바이트 같음 — 시험으로 증명). 거짓 보기 줄 「원문은 「…」이다. 「<to>」가 아니라 「<from>」이다.」는 원문에서 결정적으로 지음 → 정답·해설이 원문으로 확정(D2-0700 ①).
⑦ **검수 관문**(D2-0694 · D2-0700 ⑥): `trainset sheet --frame exam_gen_item` — 갈래 = 원천(run 하나 = 갈래 하나), 표본 = config `trainset.exam_gate.sample_n`(규칙판과 같은 키 — 값 한 곳), 판정 기준 = `trainset.exam_gate.max_upper_95`. 시트 행 = 발문·보기 넷·정답·응답·네 원문 구간·거짓 보기마다 {원 문장, 진술, 바꾼 곳, 두 판정 결과}. 결함 항목 = §22.9 ② (가)~(라) + examgen.md §10 ② (마)(바)(사). 판정 파일 = config `trainset.exam_gen_gate.filled_path`·`filled_sha256`(원천마다 한 줄씩 — 규칙판 `exam_gate` 와 같은 꼴). 탈락 갈래 → 그 run 의 산출 0(`review_failed`), 다시 시범(examgen 판 올림)을 거쳐야 넓힘. 〔EX2 판 올림 — 결함 종류 둘·기준 짝은 §22.32.1 이 대체(같은 키 `exam_gate.max_upper_95` — 생성판 기준 키를 따로 두지 않음)〕
⑧ **산출 타입**(types 반영은 EG3):

```toml
[types.exam_gen_sft_jsonl]
status = "v1-draft"   # 생산자 trainset exam_gen(docs/tools/trainset.md §22.22.2) — 거짓 보기는 examgen 생성(docs/tools/examgen.md)
is_a = "synthetic_sft_jsonl"   # mix 의 「생성」 역할로 들어가 생성분 상한(sft.mix.generated_share_max)에 셈. mix 의 is_a 사본에 한 줄(회차 EG4)
provenance_class = "synthetic"
summary = "원문 문장(참)과 모델이 원문 한 곳을 틀리게 다시 쓴 진술(거짓)을 보기 넷으로 묶은 서술문 고르기 지시학습 기록 — 응답은 결정적 풀이 + 마지막 줄 답"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer}, task{family, form, share_tags[]}, context{doc_id, chunk_id, mode, chars}, exposure_key, gen{unit_id, unit_key, chunk_sha256, use, pack{id, version, request_digest}, generator{name, family}, judge{model, outcome, items[], quotes[]}, form, stratum, asker, core{kind, spans[]}, evidence[], attempts, flags[]}, exam{stem_kind, topic_key, subject, key, options[{letter, text, truth, origin{doc_id, unit_key, start, end}, edit{kind, gen_kind, at[], from, to, false_id, judges{assess, judge}} | null}], rules{true, item, resp, pool}}}}"
# task_name = "exam_statement_choice_gen". task.family = exam · task.form = mcq · context = {doc_id: null, chunk_id: null, mode: none, chars: 0} · share_tags = ["exam_style"](규칙판과 같은 몫 이름).
# meta.gen = 첫 생성 거짓 보기(A~D 차례)의 examgen 레코드에서 옮김(unit_id·chunk_sha256·pack·generator·judge) · form = "exam_gen" · stratum = 원천 · asker = null · core = {kind: none, spans: []} · evidence = 빈 목록(근거는 options[].origin).
# options[].edit.kind = "gen" · false_id = exam_false_jsonl id · judges = 그 레코드의 두 판정 요약. exam 의 나머지 칸 뜻 = exam_sft_jsonl 과 같음.
checks = ["exam.options_four", "exam.key_consistent", "exam.origin_text", "exam.edit_single_site", "exam.topic_single", "exam.origins_unregistered", "exam.cue_balance",   # exam_sft_jsonl 과 같은 이름·같은 함수
          "exam.gen_lineage"]   # 거짓 보기마다 false_id 가 입력 gen_false 에 있고 진술 바이트·원 구간이 그 레코드와 같음 · meta.gen 이 첫 생성 거짓 보기의 것
requires = ["response.answer_line_gold"]   # exam_sft_jsonl 과 같은 뜻(생산자 보증 — mix 생성 역할은 응답 꼴 검사 밖)
# synthetic_sft_jsonl 의 checks(sftrec.shape · sftrec.enums)·requires(split.* · record.lineage · gen.unit_lineage · gen.no_held_out · gen.single_model · split.no_blocklist_hit · sftrec.evidence_rechecked)는 상속.
#   sftrec.enums: 부모 주석의 family 목록에 exam 을 더함(case 선례) · sftrec.evidence_rechecked: family = exam 은 meta.gen.evidence = 빈 목록 · options[].origin 구간 글 = 원문(exam.origin_text 와 같은 셈)
#   gen.unit_lineage: 문서 단위(gen.chunk_sha256 = 원문 문서 학습 뷰 글 sha256) — mix 쪽 갈래는 회차 EG4(casegen MX 와 같은 공백)
```

파라미터: `exam` 의 것(`seed`·`max_items`·`police_statute_ids_*`·`extra_statutes`·`share_tags_known`·`subjects`·`review_*`) — `max_items` ← config `trainset.exam_gen.max_items.<원천>` · 판정 파일 ← `trainset.exam_gen_gate.filled_*` · 표본·기준 ← `trainset.exam_gate.sample_n`·`max_upper_95`(같은 값 한 곳). `law_per_case_max` 는 쓰지 않음(생성 몫의 판례 : 조문 비율은 examgen 닻 몫이 정함 — 법령 run 이 판례 run 을 읽지 않음). 시작 전 검사: `exam` 의 것 + `inputs.pool_same` · `inputs.gen_false_source`(거짓 산출 원천 = 이 run 원천, 그 부모 풀 = 이 run 의 `pool`) · `inputs.review_matches`(틀 `exam_gen_item`·규칙 판·**examgen 묶음 판** — 판정 파일이 다른 묶음 판의 시범으로 지은 것이면 `review_mismatch`). 사후 검사: 타입 checks + `trainset.exam_gen_rederive`(바이트 대조) + requires. measures: `exam` 의 이름을 `trainset.exam_gen.*` 로(같은 꼴) + `trainset.exam_gen.false_use{received, used, no_topic_group, edit_true_elsewhere, cue_reject, review_failed}`(받은 거짓 문장의 쓰임 장부). 오류: 기존 이름만(`cue_imbalance`·`review_pending`·`review_failed`·`review_mismatch`·`input_invalid`).

#### 22.22.3 판 · 호환

`contract_version` 다음 번호(장부 먼저 — 그때 비어 있는 번호), `commands` += `exam_pool`·`exam_gen`, 시트 틀 += `exam_gen_item`, `[compat].commands` 에 기존 명령 전부(`exam` 포함) — 증거: 기존 fixture content_id 같음 + 커밋 전후 `pmodel status --json` 단계별 대조 낡음 0. `exam` 이 쓰는 함수를 부르기만 하고 바꾸지 않는다 — 바꿀 일이 생기면(예: 거짓 공급 갈래를 넣으려 고르기 함수 인자 추가) 기존 `exam` 산출 바이트 같음을 시험으로 증명.

#### 22.22.4 수용 시험(EG3 — test-engineer, TS-EG11 의 세부)

| # | 시험 | 음성 대조 |
|---|---|---|
| TS-EGT1 | 교재 자르기 | 「예컨대」 머리 · 「<그림 3>」 줄 · 「바람직하다.」 꼬리 · 「2019년 현재」 · 「제5조」 든 문장 → `not_self_contained`·`not_body`·`opinion`·`time_bound`·`statute_ref_tb` |
| TS-EGT2 | 이웃 범위 | 다른 책 문장이 이웃에 듦 → `pool.neighbors_scope` · 결정성(두 번 바이트 같음) |
| TS-EGT3 | 거짓 계보 | 입력에 없는 `false_id` · 진술 한 글자 바꾼 레코드 → `exam.gen_lineage` |
| TS-EGT4 | 기계 재검사 | 같은 책 다른 문장이 진술과 같은 fixture → `edit_true_elsewhere` 로 빠짐(두 판정이 통과시켰어도) · 부정 넣은 진술 → `neg_added` |
| TS-EGT5 | 섞지 않음 | 한 문항 안 규칙 변형 + 생성 거짓 → 생기지 않음 |
| TS-EGT6 | 관문 | 판정 파일 없음 → 전부 `review_pending` · 다른 examgen 묶음 판 판정 파일 → `review_mismatch` |
| TS-EGT7 | 응답 틀 | 법령·판례 응답 줄이 `ex-resp-1` 과 바이트 같음 · 교재 근거 줄 |
| TS-EGT8 | mix(EG4) | 이 타입이 「생성」 역할로 받아지고 생성분 상한에 셈 · 「사람 저작」 역할로 넣으면 `input_missing`(타입 하위 아님) · 문서 단위 계보 어긋남 → `gen.unit_lineage` |
| TS-EGT9 | 호환 | 기존 명령 fixture content_id 같음 |

#### 22.22.5 config 키 제안(배선 회차 EG-w — 값은 사람·조율자, 지금 파일에 쓰지 않음) 〔2026-11-26 반영 — §22.29(판정 파일 키는 원천마다 잎)〕

| 키 | 제안 값 | 뜻 |
|---|---|---|
| `trainset.exam_gen.max_items.{law, precedent, police_textbook, police_manual}` | `null` | 원천별 문항 상한(null = 전부) |
| `trainset.exam_gen_gate.{filled_path, filled_sha256}` | `null` | 갈래 관문 판정 파일 |
| `examgen.subject_targets` | `null` — 조율자가 개발 기출 과목 칸 집계(문항 글 열람 없음)를 옮김 | 과목 목표 분포(D2-0700 「기출 분포」) |
| `examgen.anchor_quota.{law, precedent, police_textbook, police_manual}` | `null`(시범은 `--limit`) | 원천 × 과목 → 닻 수 — 시범 보고 뒤 조율자 |
| `compute.network_stages` | += `examgen_law`·`examgen_precedent`·`examgen_police_textbook`·`examgen_police_manual` | 네트워크 단계(상시 승인 D2-0479 ②) |
| (재사용) `trainset.exam.extra_statutes` · `trainset.exam_gate.sample_n`·`max_upper_95` · `synth.generation.cross_judge.pairs`·`judge_probes`·`judge_max_model_calls` · `sft.mix.police_share_extra_targets` | 기존 값 | 같은 뜻 한 곳 |

〔병합 주: EX1d 기록은 같은 날 생성 몫 계약(§22.22)과 번호가 겹쳐 §22.24·§22.25 로 옮김 — 조율자 2026-11-26〕

### 22.24 구현 기록 — EX1d 마무리(2026-11-26, tool-builder — 사람 결정 D2-0700 ②③, 규칙 판 ex-edit-4)

> **처분**: D2-0700 ③ 판례 죄명 꼴에 **법리가 같은 죄 짝 막는 표** · ② 대한민국헌법(법령 ID 001444)을 `extra_statutes` 로 더한 건조 실행(config 실키는 EX-w — 아래 §22.23).
> **계약 문안과 달라진 곳**(contract-designer 문안 갱신 요청): §22.5 표 `charge` 행 — 확정 조건에 「법리가 같은 짝 뺌(표 `EX_CHARGE_FAMILY_V1` · 문장 조건 `EX_CHARGE_CONTEXT_V1`)」 · 「바꿀 죄명에서 사건명 조각(「…등」·「동행사」) 뺌」, 버림 이름에 `same_doctrine` 더함 · 규칙 판 `ex-edit-4`(measure `trainset.rule_version` 문안 — tool.toml 주석·`meaning.py` 는 이 회차에 고침). 표는 recipes 가 아니라 도구 안 정적 표(`examrules.py`) — `recipes/police/clean_tables/` 는 이 역할이 고칠 수 없고, 표가 규칙 판과 함께 움직여야 해서(판 올림 = 표 바뀜).

**결정(설계 범위 안 — 장부 기록 요청)**

| # | 곳 | 결정 | 까닭(㉠ 이 회차 잼) |
|---|---|---|---|
| ① | 정적 무리 표 `EX_CHARGE_FAMILY_V1` | 무리 **39**(죄명 212) — 무리 = ⓐ 같은 조의 객체·행위 갈래(주거·건조물·방실침입 = 형법 제319조 · 장물 취득·보관·알선 = 제362조 · 증거인멸·은닉·위조 = 제155조 · 재물·문서손괴 = 제366조 …) ⓑ 기본죄와 그 가중·감경·결과적 가중(절도↔특수·상습·야간주거침입절도 · 강도↔특수강도·강도상해·강도살인 · 강간↔준강간·강간치상 · 과실치사↔과실치상 …) ⓒ 결합범과 그 구성 죄(준강도 ∈ 절도·강도 · 강도강간 ∈ 강도·강간 · 강도살인 ∈ 살인) ⓓ 같은 죄의 두 이름(수뢰 = 뇌물수수 · 공무상표시무효 = 공무상비밀표시무효 · 공정증서원본불실기재 = 부실기재 · 직권남용 = 직권남용권리행사방해) ⓔ 같은 정의 낱말을 나누는 죄(명예훼손↔모욕 — 공연성 · 업무방해↔입찰방해↔위계공무집행방해 — 위계·위력). 무리마다 근거(형법 각칙 장·조 · 군형법 조)를 표에 함께 둠. 원래 죄명과 바꿀 죄명이 **한 무리라도 함께 들면** 그 짝은 후보에서 뺌. 미수·교사·방조·예비·음모 꼬리는 떼고 대조(`charge_core` — 강도살인미수 → 강도살인) | D2-0700 ③. EX1c 눈 확인 결함 2(주거침입→건조물침입 · 사기→업무상횡령) |
| ② | 문장 조건 무리 `EX_CHARGE_CONTEXT_V1` | 9 줄 — 문장 글이 정규식에 맞으면 그 무리 안 짝(또는 모든 짝)도 막음: 특경법 이득액(「이득액·특정경제범죄·특경법」 → 사기·공갈·횡령·배임 무리 — 특경법 제3조가 같이 가중) · 「위계·위력」(공무집행방해↔업무방해↔입찰·경매방해) · 「행사할 목적」(문서·유가증권·인장 위조·변조·허위작성 — 같은 목적범 법리) · 「적법」(형법 제8장 공무방해 죄 — 공무 적법성 법리) · 모든 짝: 「보호법익」 · 총론 법리(부작위·공동정범·공모·공범·교사범·방조범·미수범·죄수·포괄일죄·경합) · 「영득·객체」(불법영득의사·「…죄의 객체」) · 상해 정의(「건강상태·생리적 기능」) · 판시 서술(「대법원은·판시」) | 정적 표만 건 첫 판의 새 눈 표본 20 에서 결함 1 + 약함 1 + 표본 밖 1 — 「절도죄는 … 소유권 등 본권을 보호법익으로 하는 범죄」(원 횡령 — 절도도 소유권 보호, 사실상 참) · 「공무상표시무효죄는 공무원의 적법한 공무집행이 전제되어야」(원 공무집행방해 — 판례상 당연무효만 아니면 보호, 다툴 여지) · 「허위공문서작성죄에 있어서의 행사의 목적은 … 있었으면 족하다」(원 공문서위조 — 목적범 법리 같음) · **둘째 판(앞 다섯 줄) 뒤 data-engineer 전수(276) 에서 사실상 참 6(2.2%)** — 모두 짝 종류가 아니라 문장 유형(상해 정의 · 불법영득의사 · 「그동안 대법원은 … 판시」 · 「…죄의 객체가 되는 재물·공문서」 · 부진정 부작위범) → 뒤 네 줄을 더함 |
| ③ | 막지 않는 짝 | 법이 나누는 다른 구성요건 — 횡령↔배임 · 위조↔변조·허위작성 · 폭행↔상해 · 강간↔강제추행 · 사기↔공갈 · 뇌물수수↔뇌물공여 · 절도↔강도 · 위증↔무고 | 시험이 묻는 구별 그 자체(바꾼 문장이 법리상 거짓). 막으면 판례 죄명 거짓 보기가 크게 줄어듦 — 위 짝들이 눈 확인 표본의 대부분이고 결함 0 |
| ④ | 사건명 조각 | 「동행사」(「사문서위조, 동행사」의 「같은 문서 행사」)·「…등」으로 끝나는 이름(절도등·공문서위조등)은 바꿀 죄명으로 쓰지 않음 · 원래 죄명이 조각이면 `no_charge_site` | 「강도상해죄 → 동행사죄」 같은 죄명이 아닌 말(EX1c 산출 9 건 ㉠) |
| ⑤ | 버림 이름 | 문장의 후보가 표 때문에 모두 빠지면 `same_doctrine`(꼴 `charge` 의 장부 칸 — 판례 run 의 measures `trainset.exam.ledger.edits.charge.dropped` 에만 생김, 법령 run 바이트 영향 없음) | 「없음」과 「막음」을 따로 셈 |

**잼 ㉠(2026-11-26 — 반복 하네스 = 같은 재료 pickle 로 exam.build, 관문 = 전부 채택 / 건조 실행 = 그림자 루트 `sheet --frame exam_item` → 가짜 전부 통과 판정 `exam`, 입력·경계 §22.16 과 같음)**

| 잼 | EX1c 끝(ex-edit-3) | EX1d(ex-edit-4) |
|---|---|---|
| 판례 죄명 거짓 보기 가운데 법리 같은 짝(새 표로 센 자) | 하네스 323 가운데 **84(26%)** — 다섯 줄 판 기준 54(명예훼손↔모욕 21 · 공무집행·업무·입찰·경매방해 끼리 9 · 주거침입·퇴거불응→건조물침입 4 · 동행사 3 · 과실치사상 3 · 손괴 3 · 이득액 문장 사기→업무상횡령 2 · 강도 무리 2 · 간첩 1 · 보호법익·행사할 목적·적법 문장 6) + 총론·영득·객체·상해 정의·판시 서술 문장 30 | **0**(225 가운데) |
| 변형 가능 판례 죄명 문장(ok / 시도) | 798 / 10,566 | 676 / 10,566(`same_doctrine` 116 · 조각 `no_charge_site` +6) — 다섯 줄 판은 773(`same_doctrine` 19) |
| 판례 관문 앞 · 산출(가짜 전부 통과) | 260 · **219**(neg 99 · pos 120) | 235 · **191**(neg 102 · pos 89) — `review_failed` 44(antonym 시트 44 행 < 80). 다섯 줄 판 248 · 207 |
| 법령 산출(상한 ⌊판례 × 1.5⌋) | **328** | **286**(관문 앞 1,268 그대로 — 법령 run 은 죄명 꼴 없음, 상한 ⌊191 × 1.5⌋ 만 따라 내려감) |
| 합 | 547 | **477**(−70, −12.8%) |
| 어휘 학습 자(도구) neg · pos | 판례 0.253 · 0.250 · 법령 0.241(판정) · 0.254 | 판례 0.186 · 0.236(둘 다 판정 하한 200 밖) · 법령 0.224(**판정 — 통과**) · 0.207 |
| 겉모양 기준선 · 부정 균형 · 정답 최장/최단(판례) | 0.295 · 0.094 · 0.219 / 0.265 | 0.254 · 0.066 · 0.225 / 0.241 |
| 사후 검사 · 시간 · 최대 메모리 | 전부 통과 | 전부 통과 · 판례 15 분 · 법령 13 분(검수 보류 run 뺌) · 8.5 GB |

- 결정성: 같은 재료로 두 번(표 한 줄 — 공문서부정행사 = 공문서부정사용, 이 재료에선 후보에 안 나옴 — 만 다른 코드) 하네스 레코드 sha256 같음(다섯 줄 판 aa2976e024d9). 건조 실행 사후 검사 `trainset.exam_rederive`(다시 지어 바이트 대조) 통과.
- **눈 확인**(판례 `charge` 거짓 보기 20 — 결함 = 거짓 보기가 사실상 참이거나 말이 꼬여 판정 불가 · ㉠): 정적 표만 건 첫 판 — 해시 차례 20 중 결함 1(보호법익) · 약함 1(적법) + 표본 밖 1(행사할 목적) → ② 를 더함. 다섯 줄 판 — 같은 해시 차례 20 **0** · 새 소금 차례 20 **0**(그러나 data-engineer 전수 276 에서 사실상 참 6 → 네 줄 더함) · 마지막 판(아홉 줄) — 또 새 소금 차례 20 **0**(가까운 죄 짝 0 — 남은 짝은 횡령↔배임·사기↔횡령·위증↔무고·공문서위조↔공문서변조(주민등록증 사진 바꿔 붙이기 — 판례 위조) 같은 「시험이 묻는 구별」). **겉으로 쉬운 것**(결함은 아님 — 검수 판정자 몫): 조문 번호·정의가 죄명과 어긋나 법을 몰라도 찍히는 보기(「형법 제313조의 공무집행방해죄에서 ‘신용’은」 · 「특수절도죄의 성립에 필요한 … 폭행의 정도」) — 20 중 약 6.
- **참 보기 쪽 위험**(이 회차 범위 밖 — 보고만): 판결요지 원문이 뒤에 판례 변경된 경우(예: 중간생략등기형 명의신탁 수탁자 처분 → 옛 판례 「횡령죄 성립」, 2016 전원합의체로 불성립) 참 보기가 지금 법으로 틀림 — 참 문장 규칙에 「변경된 판례」 판정자가 없음(원천 칸에 변경 표시 없음). 검수 결함 (가) 로 걸러질 몫.

**② 헌법 어림**(`extra_statutes = ["001444"]` — 법령 run 건조 실행, 판례 run 은 EX1c 에서 변화 0 확인 ㉠):

| 잼 ㉠ | 헌법 없음 | 헌법 더함 |
|---|---|---|
| 범위 문서 | 163 | 164 |
| 관문 앞 문항 · 그 가운데 헌법 주제 | 1,268 · 0 | **1,192**(−76) · **14**(하네스 같은 수) |
| 산출(상한 ⌊191 × 1.5⌋ = 286) · 헌법 주제 | 286 · 0 | 286 · **3** |
| 어휘 학습 자 neg(판정) · pos | 0.224 · 0.207 | 0.250 · 0.320(50 문항 — 판정 밖) |
| 겉모양 기준선 | 0.245 | 0.238 |

- 관문 앞이 −76 인 까닭: 헌법 문장(양태 「할 수 있다」 끝맺음이 많음)이 문항 고르기의 어휘 관문 통계(낱말별 거짓 몫)와 해시 창 차례를 바꿔 다른 법령 문항 몇이 관문에서 빠짐 — 상한(286) 아래라 산출 수는 같음 · data-engineer 잼: 법령 문항 id 310 가운데 287 이 바뀜(헌법 추가 = 검수 시트·표본 전부 새로). 상한이 풀리면(판례 재료가 늘면) 헌법 몫 약 14 문항.
- **자족성 눈 확인**: 관문 앞 헌법 문항 14 의 보기 56(참 40 · neg_drop 7 · modal 5 · value 4) 모두 — **결함 0**. 「이 헌법 …」 머리 문장은 본문에 없음(부칙은 학습 뷰 본문 밖), 「헌법」 낱말 든 문장 29 가운데 참 문장 판정 통과 19 · 길이 밖 9 · 지시어 1. 약함: 「…규칙을 제정할 수 있으며, … 내부규율에 관한 규칙을 제정하여야 한다」(양태 둘째 절만 바뀜) · 부정 걷어내기의 앞뒤 절 모순(「인정되지 아니하며, … 창설할 수 있다」 — 겉으로 쉬움).
- **config 실키 줄**(조율자 → EX-w; 이 역할은 config 를 고치지 않음): `recipes/police/config/trainset.yaml` 의 `trainset.exam` 아래 `extra_statutes: ["001444"]  # 대한민국헌법 — 기출꼴만(D2-0700 ②), 출제 법령 목록·sha 불변` — 레시피는 네 단계(`trainset_exam_sheet_law`·`_precedent`·`trainset_exam_law`·`_precedent`) 모두 같은 키를 받음(시트 = 산출 분포라 시트와 exam 이 같아야 `review_mismatch` 없음).

**v1 에서 가져온 것 / 버린 것**: §22.16 과 같음(이 회차에 더한 v1 재료 없음 — v1 은 서술문 고르기 꼴 산출 0).

### 22.25 남은 EX 정리 — 넘길 목록(2026-11-26, tool-builder EX1d)

**EX2 — test-engineer(수용 시험·계약 시험)**: §22.13 표 TS-EX1~EX11 에 EX1b~EX1d 가 더한 것.

| # | 시험 | 음성 대조(잡혀야 함) |
|---|---|---|
| 1 | 어휘 학습 자 `lexical_ruler`(EX1c ①) — 같은 산출 같은 값 · 발문 꼴 200 이상이면 0.35 판정 | 정답 무작위 → 0.25 근처 · 거짓 보기에만 나오는 낱말 넣은 fixture → > 0.9 와 `cue_imbalance` |
| 2 | 법령 문항 상한 `exam_case`·`law_per_case_max`(EX1c ⑪) | 판례 run 에 `exam_case` → `inputs.exam_case` input_invalid · 상한 = ⌊판례 × 1.5⌋, `max_items` 와 작은 쪽 · 입력 없으면 measure `law_cap` null(0 아님) |
| 3 | `extra_statutes`(EX1c ⑫ · EX1d ②) | 시트와 exam 의 `extra_statutes` 가 다르면 판정한 시트 행과 다시 지은 문항이 어긋남 — `review_mismatch` 로 잡히는지(§22.16 ⑯) · 목록 파일·sha 불변 |
| 4 | 죄명 짝 표(EX1d ①②⑤) | 주거침입→건조물침입 · 이득액 문장 사기→업무상횡령 · 보호법익 문장 → 빠짐(`same_doctrine`) / 이득액 없는 문장의 사기→업무상횡령 · 횡령→배임 은 남음 / 표를 비우면 막힌 짝이 다시 나옴(최소 자기 시험 `test_charge_same_doctrine_table_ex1d` 에 있음 — 종단 fixture 로 넓힘) |
| 5 | 꼴별 「바꾼 글이 다른 보기에도」(EX1c ⑤) · 긍정 발문 같은 꼴 ≤ 1(양태·주체 — ⑦) · 혼자 다른 겉 특징(⑥) · 죄명 고립 균형(③) | 수치 바꾸기 보기만 단위가 있는 문항 → 거부 · 주체 셋이 「법원은」인 긍정 문항 → 거부 |
| 6 | 자족성 더함(EX1c ⑨ · EX1b ⑳㉓㉕) | 「이 법은」 머리 → 통과(계약 글자) · 「여기서·만약 그·(나)」 머리 → `not_self_contained` |
| 7 | measures 칸 | `trainset.exam.cue.lexical` · `counts.law_cap` · `subjects` · `reuse.false_repeat` · `cue.by_stem` 이 exam·exam_item 산출에만(다른 명령 measures 바이트 그대로) |
| 8 | 계약 시험 | tool.toml `[parameters]` ↔ pydantic(`extra_statutes`·`law_per_case_max`·`exam_case`·`subjects`·`in_force_on`) · 분야 어휘 0 |

**EX3 — tool-builder mix**: ① `typechecks.IS_A` 에 `exam_sft_jsonl: sft_jsonl` 사본 한 줄 ② `inputs.response_form` 면제 = 입력 타입의 types.toml `requires` 에 `response.answer_line_gold` 가 있을 때(상수 `FORMED_TYPES_V1` 사본 + 계약 시험 대조 — TS-EX11) ③ 생산자 기록값 대조 짝에 trainset `exam` 의 `share_tags_known`(덧붙임 목록에 `exam_style` — 건조 실행은 `["law_statute_qa_police", "exam_style"]` 가정) ④ 시험. 혼합에 넣는 양은 사람 결정 [라](§22.14) 대기.

**EX-w — contract-designer(config·레시피)** 〔2026-11-26 ①~④ 반영 — §22.29 · ⑤ 남음〕: ① 레시피 단계 넷 `trainset_exam_sheet_law`·`_precedent`·`trainset_exam_law`·`_precedent`(gpu false) — **법령 exam 단계의 `exam_case` ← 같은 seed 판례 exam 산출**(제어 입력, 부모 아님 — 판례 run 먼저) ② config 실키 `trainset.exam.*`: `subjects`(민사 법령·민사 몫 상한 0.10·우선 법령) · `in_force_on` · **`extra_statutes: ["001444"]`**(D2-0700 ②) · `law_per_case_max: 1.5` · `police_statute_ids_path`·`_sha256` · `share_tags_known` · `review_sample_n: 80`·`review_max_upper: 0.05`(D2-0694) · `near_dup` · `max_items`(null) — cf1 선언 `NEW_KEYS_SINCE_*` ③ `trainset.exam_gate.*`(판정 파일 `review_filled_path`·`_sha256` — EX-rev 뒤) ④ 혼합 `sft_main`·`sft_instruct_start` 의 `human` 에 두 산출(G1 Gemma 줄도 같은 산출) ⑤ 계약 문안 갱신 — §22.18·§22.20·§22.24 머리의 「계약 문안과 달라진 곳」 셋(EX1b·EX1c·EX1d)을 §22.4~§22.11 에 옮김.

**사람·조율자에게 남은 것**(이 목록 밖 — §22.21 그대로): 양(①) · 경직법·경범죄 보존 경계(②) · 어휘 자 문턱 0.35 근처(④ — 이 회차 판례 pos 0.236 · 헌법 더한 법령 pos 0.320, 둘 다 판정 하한 밖) · 표본 80 미만 꼴(⑥ — 판례 antonym 44 · 법령 agent·penalty_swap — data-engineer: 결함 0 이어도 행이 모집단 전부라 영영 채택 불가, `pmodel show` 에서 결함 탈락처럼 읽힘) · 판례 변경 반영(위 「참 보기 쪽 위험」 — 새). §22.21 ③(죄명 짝)은 이 회차로 닫힘, ⑤(헌법)는 EX-w 의 config 한 줄로 닫힘.

### 22.26 구현 기록 — EG1(2026-11-26, tool-builder — 계약 판 4, 사람 결정 D2-0700 · 조율자 기록 D2-0701)

> **범위**: §22.22 의 trainset 쪽 — 새 명령 `exam_pool`·`exam_gen`, 시트 새 틀 `exam_gen_item`, 그리고 EX1d 가 찾은 **판례 변경 위험**(§22.24 「참 보기 쪽 위험」)을 참 문장 규칙에 넣음(규칙 판 `ex-true-4` — `exam` 에도 적용, 끝난 exam 산출 없음). examgen(거짓 생성)은 다른 회차(EG2)라 거짓 산출은 계약 꼴 가짜로 시험·건조 실행.
> **봉인 규칙**: 봉인 평가 몫·개발 기출 299·505 의 원천 파일·문항 글을 읽지 않았고 2026 기출 내용을 쓰지 않았다. 문항 글 대조는 기존 근접 색인(B4)으로만.

**코드**: `exampool.py`(교재·매뉴얼 자르기 `ex-true-tb-1` · 과목 표 · 이웃 8 · 풀 짓기 — 순수 함수) · `exampoolcmd.py`(`exam_pool` 명령·사후 검사) · `examfalse.py`(생성 거짓 기계 재검사 · 문항 짓기 = `exam._Assembler` 를 이은 `_GenAssembler` · 응답 `ex-resp-2` · 레코드 — 순수 함수) · `examgencmd.py`(`exam_gen` 명령 · `sheet --frame exam_gen_item` · 시작 전·사후 검사) · `examrules.overruled_cases`(판례 변경 목록). 기존 함수에 넣은 고리(기존 exam 바이트 불변 — 시험 185 통과): `exam.item_id·arrange` 의 문항 id 머리 인자(기본 `exam`) · `Opt.okey` 의 `gen` 갈래 · `once_kind`(긍정 발문 「같은 꼴 ≤ 1」 셈 꼴 — 규칙 변형은 kind 그대로) · `_basis` 의 교재·매뉴얼 갈래 · `examgate.gate/parse/sheet_fields` 의 틀·규칙 판·결함 항목·열쇠 칸 인자(기본값 = exam_item) · `examcmd.load/precheck/origin_problems` 의 원천 넷·풀·거짓 입력.

**판 · 호환**: `contract_version` 4 · `commands` += `exam_pool`·`exam_gen` · `[compat].commands` 는 그대로(build·verifiers·sheet·cpt) — **exam 은 넣지 않음**(참 문장 규칙 판이 바뀌어 출력이 다름, 끝난 exam 산출 없음). 판 1 명령 셋은 판 1, cpt 는 판 2 를 계속 적음(기존 fixture content_id 같음 — `tests/test_trainset_cpt.py` 판 1 회귀 통과, 판 번호 시험 3 → 4 만 고침). types: `exam_pool_jsonl`·`exam_false_jsonl` 은 EG2 작업 트리와 **바이트 같은 블록**을 같은 자리에 둠(병합 때 한쪽만) · `exam_gen_sft_jsonl` 은 계약 문안 그대로(EG3 test-engineer 소유 표시).

**설계 범위 안의 결정(장부 기록 요청)**

| # | 곳 | 결정 | 까닭(㉠ = 이 회차 잼) |
|---|---|---|---|
| ① | 판례 변경 목록 `overruled_cases` | 대법원 문서만 변경 주체·대상. 신호 둘의 합집합 — ⓐ 전문의 변경 문장(「…변경하기로 한다」·「폐기하기로 한다」·「폐기한다」·「이를 변경한다」 — 폐기 꼴은 data-engineer 검증이 첫 판의 누락으로 찾음, 앞 경계 = 앞 문장 끝 「다.」·「).」·줄바꿈, 그 문장 안 「선고·자 <사건번호>」 · 「(… 참조)」 괄호 안은 뒷받침 인용이라 뺌) ⓑ **원천 칸 「참조판례」의 「(변경)」 표지**(판정자는 원천 칸 먼저 — 칸이 없으면 본문 「## 참조판례」 절). 자기 사건번호는 뺌. 변경된 판례 문서는 **문서째 참 문장에서 뺌**(버림 이름 `overruled`), 주제 범위·대조 풀에는 남김(보수 쪽 — 거짓이 옛 판례 글과 같으면 거짓 쪽에서 빠짐). 목록은 산출 `logs/overruled.jsonl`(사건번호·변경한 문서·신호·이 원천의 그 사건 문서) · 요약은 measures `ledger.overruled` | 하급심 「공소사실을 변경하기로 한다」가 같은 글꼴이라 대법원만(㉠ 탐색 1 건). 「(… 참조)」 괄호가 문장 경계 앞에서 열린 경우도 걸러 냄(㉠ 72다1933 문장의 앞 괄호) |
| ② | 교재·매뉴얼 주제 머리줄 | 「2 단계 이하 머리줄」을 **번호 꼴로 읽음** — 편·장·절(「제1-1절」 포함)·로마 숫자 머리, 또는 md 1 단계 「# 」 머리. 「1.」·「가.」·번호 없는 「### 」 머리는 주제 아님 | 정제 md 에 「## 」가 없고 머리 12,878 개 가운데 1 단계 149 · 나머지 전부 「### 」(㉠ 교재 24 편) — md 단계로는 2 단계가 없음. 번호 없는 「### 」는 그림·상자 제목이 많음 |
| ③ | 교재 자르기 덧붙임(★ 계약 글자보다 좁힘) | ⓐ 머리 지시어 13 낱말 더함(「이는·이와·이로·이들·그는·그들·그리하여·왜냐하면·그래서·이렇게·이같이·아울러·그 결과」) ⓑ 문장 안 어디든 「이 법·이 영·이 규칙」 → `not_self_contained`(법령 run 의 머리 예외와 다름 — 책 문장의 「이 법」은 어느 법인지 모름) ⓒ **주제어 없음** → `not_self_contained`(마지막 어절 앞에 명사 + 은·는·이란·란 어절이 없음 — 동사·형용사 관형형, 「…에는·경우에는」 틀, 「또는·혹은」은 셈 밖) ⓓ 사건 고유 인물(「김 씨는」·甲乙·「피신청인은」) → `case_ref` ⓔ 지난 일 서술(「…였다.·…했다.·…됐다.」 끝) → 새 이름 `past_event` ⓕ 의견 꼬리 더함(「만하다·기대된다·주목된다·전망이다·예상된다·보여진다·판단된다」) · 시점 더함(「’14~’21년」·「2022. 10월」·「향후」) ⓖ 책 문맥 표 `EG_BOOK_CONTEXT_V1`(「북한학」 문장은 북한 문맥 낱말이 있어야) ⓗ 줄 가운데 목록 머리표(「… ② 군관할지역 : …」)도 뗌 · 머리줄 안에 붙은 다음 머리(「…### 1. …」) 뗌 | 눈 확인 교재 30(첫 소금) 결함 16 — 머리 지시어 4 · 주어 생략 4 · 사례 인물 2 · 「이 법」 1 · 줄인 연도 1 · 줄 가운데 머리표 1 · 그 밖 3. 주제어 규칙의 정밀도 ㉠ 걸린 20 중 바른 거름 16(거짓 양성 「어린이는」·「역시」·「…에서는」 셋은 규칙에서 풂) |
| ④ | 이웃 8 | 범위 안 **정확한** 상위 8(자카드 상한 = 작은 집합 / 큰 집합으로 가지치기 — 크기가 가까운 차례로 보고, 상한이 8 번째 점수보다 작으면 그쪽 방향을 멈춤). 같은 점수 = 열쇠 sha256 순. 교재·매뉴얼 범위 = 같은 문서의 본문 줄 「다.」 문장 전부(길이·자족성 밖 포함) | 전수 대조 시험으로 같음 확인(`test_neighbors_exact_topk_and_tiebreak`) |
| ⑤ | 풀에서 미리 뺌 | 주제 안 서로 다른 단위(조·문서·문단)가 넷 미만인 문장(`group_too_small`) · 민사·상사 법령 문장 몫 상한(`subject_quota` — 문장 열쇠 sha256 순) | 문항을 지을 수 없는 닻에 생성 호출을 쓰지 않음 · 「민사상사 상한 그대로 적용」(§22.22.1 파라미터 문장)을 풀 문장 단위로 읽음 |
| ⑥ | `exam_gen` 의 참 후보 | 풀을 다시 자르지 않고 **같은 재료 함수로 다시 지은 후보를 풀 열쇠로 거름**(근거 표기 법령 이름·조·대조 재료를 다시 얻으려고). 풀 열쇠가 다시 지은 후보에 없으면 `input_invalid`(`inputs.pool_same`) | 풀 레코드에 근거 표기용 조(「제N조 제M항」)·대조 풀이 없음 |
| ⑦ | 받은 거짓의 좌표 | 입력 `exam_false_jsonl` 의 `edit.at` 은 **닻 글 기준**(EG2 구현 그대로)으로 읽고, 산출 `options[].edit.at` 은 닻 시작을 더해 **문서 좌표**(exam_sft_jsonl 과 같은 뜻) | 계약 「원문 좌표」가 둘로 읽힘 — EG2 는 닻 기준. exam.origin_text 검사가 문서 좌표를 씀 |
| ⑧ | 기계 재검사 | 받은 거짓마다 정제 원문으로 다시 셈 — 닻 글·구간이 풀과 같음(`anchor_mismatch`) · statement = 닻 글에 한 자리 바꿈 · 어절 차이 덩이 하나(원문 ≤ 4 · 새 ≤ 6 어절) · 바뀐 글자 ≤ 40% · gen_kind 닫힌 목록(`not_single_site`) · 부정 셈 늘지 않음(`neg_added`) · 부정만 걷기 아님(부정 표지를 걷고 「없→있」으로 둔 두 덩이 글자 거리 ≤ 2 — `neg_only`) · 공통 조건(`edit_true_elsewhere` — 바꾼 문장·절이 범위 풀에 있음) | examgen §5 의 같은 검사를 소비자가 다시 셈(§22.22.2 ③). 부정만 걷기 판정은 EG2 의 자모 거리 대신 글자 거리(같은 시험 사례 「적용되지 아니한다 → 적용된다」·「할 수 없다 → 할 수 있다」 잡음, 「당사자 → 피해자」 안 잡음) |
| ⑨ | 응답 틀 `ex-resp-2` | 참 줄·근거 줄 = ex-resp-1 함수(`_basis` — 법령·판례 같은 바이트, 교재 「(근거: 경찰대학 교재 「<책>」)」·매뉴얼 「(근거: 경찰 업무 매뉴얼)」 더함). 생성 거짓 줄은 **모든 갈래**에 「원문은 「…」이다. 「<바꾼 어절>」이(가) 아니라 「<원문 어절>」이다.」 — 바꾼 곳을 **어절째**(최소 차이 구간은 「3일 → 300년」을 「일 → 00년」처럼 자름) | 판례 규칙판 줄(원문만)과 다르게 생성 거짓은 바꾼 곳이 모델 선택이라 해설에 보임 |
| ⑩ | 문항 id | `examgen:<원천>:<주제>:<해시>` — 규칙판 `exam:` 과 갈라 둠. `okey` 의 거짓 열쇠 = `false_id` | 같은 닻에 거짓 여럿일 수 있음 · 섞기에서 두 산출 id 가 겹치지 않게 |
| ⑪ | `exam_gen` 의 `limit` | 표본 실행 = **받은 거짓 문장 수 상한**(sha256("eggen:<seed>:<id>") 순 앞 N — 나머지 `limit_cut`), 문서는 자르지 않음 | examgen 시범 산출(`--limit`)은 표본 산출이라 받는 쪽도 표본 실행이어야 하는데, exam 처럼 문서를 자르면 닻 대부분이 빠짐 |
| ⑫ | 거짓 쓰임 장부 | `false_use{received = Σ: used · limit_cut · not_in_pool · anchor_mismatch · not_single_site · neg_added · neg_only · edit_true_elsewhere · no_topic_group · cue_reject · item_cut · review_pending · review_failed}` — 계약 여섯 이름에 재검사 이름·관문 앞 문항이었으나 균형·몫·상한으로 빠진 `item_cut` 을 더함. 사후 검사가 합 닫힘을 셈 | 「없음」과 「막음」을 따로(계약 이름만으로는 닫히지 않음) |
| ⑬ | 시트 `exam_gen_item` | 행 = exam_item 과 같음(발문·보기 넷 — 정답 없음), 열쇠 = exam_item 칸 + `gens`(거짓 보기마다 {false_id, 원 문장, 진술, gen_kind, from, to, 두 판정}) + `packs`(examgen 묶음 판). 결함 항목 = (가)~(사). 관문 = 꼴 `gen` 하나(갈래 = 원천 = run). 묶음 판 대조 = 판정한 시트의 `packs` ⊆ 이 실행 거짓 산출의 묶음 판(아니면 `review_mismatch`) | §22.22.2 ⑦ |
| ⑭ | 과목 표 초안 | 법령 = 형법·형사소송법·헌법 자기 이름 · 출제 법령 목록 칸 소관경찰청 = 1 과 행정 일반법 8(행정소송·국가배상·정보공개·행정절차·행정심판·질서위반행위규제·개인정보 보호·행정기본) = 경찰학 · 그 밖 = 「그 밖」. 교재 24 편 표(`EG_BOOK_SUBJECT_V1` — 경찰학개론 = 경찰학 · 경찰경무론 = 경찰행정학 · 수사·경비·교통·생활안전·외사·안보 18 편 = 경찰실무 · 범죄자 프로파일링 = 범죄학 · 데이터와 법·국제개발협력 = 그 밖). 판례 = 주제 법령의 과목 · 매뉴얼 = 경찰실무 | 확정은 규칙표 검수 선례(D2-0520 ① — 두 에이전트 행마다 대조). 검토 거리: 헌법재판소법·수사준칙·경찰수사규칙(지금 「그 밖」·경찰학), 「교통 형사판례 연구」(지금 경찰실무 — 형사법 후보) |
| ⑮ | exam_gen 사후 검사 이름 | 타입 checks·requires(상속 포함 — `synthetic_sft_jsonl`·`training_jsonl`) + 도구 고유만. exam 의 `split.no_registered_docs`·`split.no_registered_records`(부모 `sft_jsonl` 의 requires)는 이 타입 계보 밖이라 넣지 않음 — 같은 뜻은 `split.no_registered_units`·`gen.no_held_out`·`exam.origins_unregistered` 가 셈 | 계약 시험 `test_postcheck_covers_type_boundary_checks` 가 계보 밖 이름을 막음 |

**잼 ㉠(2026-11-26 — 그림자 루트 건조 실행, 입력 = 승인 run `trainset_cpt_<원천>`·`_choice` 의 경계 재료 참조 그대로, seed 0)**

| 원천 | 후보 조각 | **풀** | 주제 | 과목(풀 문장) | 큰 버림(이름: 수) | 이웃 자카드 중앙값(전체·1 위) | 시간 · 최대 메모리 |
|---|---|---|---|---|---|---|---|
| 법령(헌법 더함) | 62,704 | **12,318** | 133 | 그 밖 9,373 · 경찰학 1,924 · 형사소송법 534 · 형법 339 · 헌법 148 | not_sentence 20,173 · not_self_contained 13,210 · length_out 6,637 · distractor_of_held_out 4,376 · held_out 2,247 · list_header 2,223 · subject_quota 1,305 | 0.136 · 0.226 | 4.2 분 · 8.2 GB |
| 판례 | 36,729 | **9,874** | 165 | 형법 4,270 · 그 밖 2,051 · 형사소송법 1,863 · 경찰학 1,690 | length_out 12,605 · not_sentence 5,136 · not_self_contained 3,884 · held_out 3,428 · case_ref 755 · group_too_small 557 · **overruled 407** | 0.079 · 0.143 | 8.6 분 · 6.6 GB |
| 경찰대학 교재(24 편) | 79,547 | **8,725** | 386 | 경찰실무 7,026 · 경찰행정학 571 · 그 밖 514 · 경찰학 319 · 범죄학 295 | not_body 21,317 · not_sentence 17,911 · not_self_contained 17,669 · length_out 8,282 · time_bound 2,070 · past_event 1,098 · statute_ref_tb 999 · doc_ref 416 · opinion 226 | 0.060 · 0.093 | 3.5 분 · 7.4 GB |
| 경찰 업무 매뉴얼(1,283 문서) | 637,700 | **18,145** | 966 | 경찰실무 18,145 | not_sentence 257,892 · not_body 207,794 · not_self_contained 73,925 · length_out 40,959 · marked 10,717 · statute_ref_tb 10,356 · time_bound 6,636 · past_event 3,453 · group_too_small 2,136 | 0.070 · 0.115 | 5.1 분 · 7.5 GB |

- 합 **49,062** 문장(examgen.md §11 어림 — 교재 약 2.2 만·매뉴얼 약 9.7 만은 잠정 규칙 · 「정식 규칙이면 5~7 할」[추론] — 보다 크게 줄었음: 교재 40% · 매뉴얼 19% 가 남음. 주된 까닭 = 결정 ③ 의 주제어 없음·지난 일 규칙).
- 결정성 ㉠: 교재 풀을 서로 다른 프로세스로 세 번(그 가운데 한 번은 아래 죽였다 다시) — content_id 모두 `2834d8eae5dc` 같음. 사후 검사 `trainset.exam_pool_rederive`(같은 프로세스에서 다시 지어 바이트 대조) 넷 모두 통과.
- **일부러 죽였다 다시** ㉠: 교재 풀 실행을 임시 산출 디렉터리(`_tmp-…`)가 생긴 순간(152 초) `kill -9` → 남은 것 = 그 임시 디렉터리 하나(manifest 없음 — 읽는 쪽에는 없는 것, 지우지 않음) → 같은 명령 다시 → 끝남, content_id 같음(`2834d8eae5dc`). 중간 산출을 메모리에만 두는 단계 없음(풀 짓기는 수 분 — 끊기면 처음부터 결정적으로 다시).
- 과목: 「그 밖」이 법령 풀의 76%(형사 특별법·민사·행정 개별법이 모두 「그 밖」 — 결정 ⑭ 초안). 기출 과목 분포 맞추기(examgen 닻 몫) 전에 과목 표 검수(D2-0520 ①)가 필요.

**판례 변경 목록 ㉠**(판례 정제 학습 뷰 121,708 문서 — `logs/overruled.jsonl`): 변경 문장 406 · 그 가운데 사건번호를 못 읽은 문장 55(「2008년 전원합의체 판결」처럼 번호 없이 가리킴 · 주문 변경 문장 일부). **변경된 사건번호 1,067**(신호: 둘 다 672 · 참조판례 「(변경)」 표지만 148 · 변경 문장만 247) · 그 가운데 이 원천에 있는 사건 748 → **문서 717**(사건종류: 민사 372 · 형사 188 · 세무 57 · 일반행정 49 · 가사 29 · 특허 22 — 원천 전체 대상). exam_pool 범위(형사·일반행정 + 출제 법령 주제)에서 **빠진 판결요지 문장 407**. 첫 판(「변경하기로 한다」만 — 사건 893 · 문서 587)으로 돌린 풀·규칙판 `exam` 판례 건조 실행은 둘 다 345(exam 관문 앞 문항 241, EX1d 235) — 폐기 꼴을 더한 판은 풀만 다시 돌림(exam 은 같은 함수 `prec_material` 이라 같은 거름). 정합 ㉠: 변경된 판례 문서 × 변경한 판결 짝 전수에서 「변경된 쪽 선고일 ≥ 변경한 쪽 선고일」 **0** · 변경한 판결은 표본 모두 전원합의체 판결·결정(표지만 6 · 문장만 6 · 섞어 10 눈 확인 — 오탐 0). 문장 신호의 첫 판에서 「(… 참조)」 괄호가 문장 경계 앞에서 열린 경우 3 건이 섞여 걸러 냄(결정 ①).

**눈 확인 ㉠**(교재·매뉴얼 — 결함 = 혼자 읽히지 않음(주어·문맥 생략)·지금 사정과 다를 수 있음(통계·계획·지난 일)·사례·인용·추출 깨짐 — 엄한 쪽으로 셈. 고친 뒤마다 소금을 바꾼 새 30):

| 판 | 교재 30 결함 | 매뉴얼 30 결함 | 걸린 꼴 → 처분 |
|---|---|---|---|
| 첫 규칙(계약 ②의 글자대로) | 16 | — | 머리 지시어 4 · 주어 생략 4 · 사례 인물 2 · 「이 법」 1 · 줄인 연도 1 · 줄 가운데 머리표 1 · 그 밖 3 → 결정 ③ ⓐ~ⓓ·ⓗ |
| 둘째(주제어 규칙) | 약 8 | 약 9(옛 소금) | 줄인 연도·향후 · 의견 꼬리 · 북한 법 서술 · 지난 일 · 「또는」 거짓 양성 · 「(a)」·「⑵」·「12.31」 머리 · 가명 「A병원」 · 「다시 말해·마찬가지로·그런」 · 「…때문이다.」 · 「본 호」 → ③ ⓔ~ⓖ 와 표 덧붙임 |
| **마지막(커밋 판)** | **약 9**(30%) | **약 10**(33%) | 남은 꼴: 문맥이 숨은 시나리오·외국 제도 서술(「관리자는 … 배양한다」 — 미국 경찰 절) · 특정 법의 정의를 법 이름 없이(「“피해자”란 가정폭력범죄로 …」) · 저자의 당위·평가(「…추진해야 한다」·「…가깝다고 볼 수 있다」) · 「마지막으로·오히려」 머리 · 통계 둘 이하 숫자(「90%대 … 25% 수준」) · 추출 깨짐 |

→ **교재·매뉴얼 참 문장은 규칙만으로 검수 기준(결함 95% 상한 5%)을 넘기 어렵다**(문장 결함이 30% 안팎이면 참 보기 셋·넷이 든 문항은 반 넘게 결함일 수 있음[추론 — 독립 가정 1 − 0.7³]). §22.27 ④ 의 처분이 시범 전에 필요. 법령·판례 풀은 exam 의 참 문장 규칙 그대로라 이 회차 눈 확인 밖(규칙판 회차에서 잼).

**data-engineer 독립 검증 ㉢(2026-11-26 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/eg1/de/`, 직접 확인)**: 풀 수지·좌표·이웃 범위 넷 모두 통과(좌표는 학습 뷰 기준 — 정제 원문과 직접 대조하면 거짓 양성) · 판례 변경 목록 오탐 0/893 · 날짜 역전 0 · 누락 = 「폐기」 꼴(→ 이 회차에 고침) · exam_gen 꼴(보기 넷·답 줄·어절째 거짓 줄·문서 좌표 at·false_use 닫힘) 전부 통과 · **교재·매뉴얼 참 문장 결함(갈래마다 60, 시드 20261126): 엄한 판정 교재 36/60(60%, 95% 47~71%)·매뉴얼 37/60(62%) · 관대 판정 약 37%·38%** — 꼴: 맥락 의존 · 추출 깨짐·주석 번호 붙음 · 저자 의견 · 현황·통계 · 외국 제도·법 이름 없는 조문 · 사례·서식(매뉴얼 9). 전수 정규식 하한 18~20%(주석 번호 붙음 교재 2.7% · 합니다체 안내문 매뉴얼 8.5% · 외국 국가명 교재 6.9%). 매뉴얼 풀의 5.1%(923)가 기업회계기준 문서(`manual780.pdf`) · 같은 닻 글 겹침 매뉴얼 2,187(12%) · 법령 「그 밖」 안 형사 특별법 1,261 · 「형사법」 칸 0 · 수사준칙 「그 밖」 ↔ 경찰수사규칙 「경찰학」 엇갈림.

**exam_gen 경로 ㉠**(가짜 거짓 산출 — 계약 꼴 `exam_false_jsonl` 을 풀 닻 sha256 순 앞 3,000 에서 가운데 어절 하나를 이웃 문장 어절로 바꿔 지음(품질 아님 — 경로·검사 확인용) · 차례 = `sheet --frame exam_gen_item` → `exam_gen`(판정 파일 없음 = 전부 보류) → 가짜 전부 통과 판정 파일로 `exam_gen`. 셋 모두 사후 검사 통과 — 보류 run 은 산출 0 · `false_use.review_pending` 로 셈):

| 원천 | 받은 거짓 | 재검사로 빠짐 | 문항(관문 앞 = 산출) | 발문 neg · pos | 쓰임 used · cue_reject | 어휘 학습 자 neg · pos(판정) | 겉모양 기준선 | 시간(가짜 통과 run) |
|---|---|---|---|---|---|---|---|---|
| 법령(헌법 더함) | 2,970 | not_single_site 2 · edit_true_elsewhere 3 | **962** | 244 · 718 | 2,398 · 567 | 0.213 · 0.217 | 0.260 | 3.8 분 |
| 판례 | 2,972 | neg_added 1 | **893** | 369 · 524 | 1,941 · 1,030 | 0.201 · 0.248 | 0.222 | 7.0 분 |
| 교재 | 2,973 | not_single_site 1 | **1,049** | 585 · 464 | 1,977 · 995 | 0.195 · 0.239 | 0.220 | 2.5 분 |
| 매뉴얼 | 2,969 | not_single_site 1 | **1,173** | 794 · 379 | 1,931 · 1,037 | 0.161 · 0.253 | 0.256 | 2.5 분 |

- 응답 눈 확인: 거짓 줄이 「「정하여」가 아니라 「시행하는」이다」처럼 어절째(최소 구간 「3」·「00년」 아님), 근거 줄 「(근거: 경찰대학 교재 「강력범죄수사론」)」·「(근거: 경찰 업무 매뉴얼)」. 문항 id `examgen:<원천>:<주제>:<해시>`.
- 시트 열쇠의 `packs` = `["sft-exam@fake-1"]` — 묶음 판 대조(`inputs.review_matches`)가 이 칸을 씀.
- 가짜 거짓 산출의 `gen.chunk_sha256` 은 계약대로 문서 학습 뷰 글 sha 로 채움(§22.27 ① — EG2 산출은 다름).

**조율자 처분 반영(examgen 병합 380c4d9 뒤 — examgen.md §16.2 ②③④)**:
- ② **풀에 문서 sha 칸** `meta.doc_sha256` = 부모 정제 문서 **학습 뷰** 글 sha256(사후 검사 `pool.anchor_text` 가 다시 셈). examgen 이 이 칸을 `gen.chunk_sha256` 에 옮기면 exam_gen 의 `gen.unit_lineage`(계약 글자 — 문서 sha)가 맞음 — **examgen 쪽 옮김은 아직**(그 도구 회차 몫).
- ④ **`topic_label` = 원천 머리 글**: 법령 「<법령 이름> <조·항>」(예 「형사소송법 제223조 제1항」) · 판례 「<주제 장 제목>」(머리는 examgen 이 「판례(판결요지)」 고정) · 교재 「「<책 이름>」 <절 제목>」(절 제목이 책 이름이면 「「<책 이름>」」) · 매뉴얼 「<절 제목>」|「경찰 업무」. 발문 주제 글은 exam_gen 이 재료 함수로 다시 지어 이 칸과 무관(문항 바이트 영향 없음).
- ③ **「만들지 않음」 레코드 건너뜀**: 진술 「만들지 않음」 또는 `kind`·`gen_kind` = `none` → 쓰임 장부 새 이름 `abstain`(재검사 앞).
- types `exam_pool_jsonl` record 에 `doc_sha256` 과 위 뜻을 적음(EG3 확인 요청).
- **병합된 examgen 가짜 엔진으로 끝까지 ㉠**: 법령 표본 풀(문서 12 — 닻 37, 새 칸 포함) → `examgen generate --limit 400`(엔진 fake — 14 초, 채택 거짓 20: modality 19 · term 1) → `sheet --frame exam_gen_item`(통과) → `exam_gen` 보류(통과 — 문항 8 이 관문 앞) → 판정 파일로 기준을 푼 `exam_gen`(표본 2 · 상한 1.0 — 경로 확인용): 사후 검사가 **`gen.unit_lineage` 하나로만** 실패(문항 8 모두 — examgen 이 `gen.chunk_sha256` 에 닻 문장 sha 를 적음). 나머지 검사(exam.* · gen_lineage · sftrec.* · 근접 · 다시 짓기)는 통과. → examgen 이 풀 `meta.doc_sha256` 을 옮기면 닫힘. 기계 재검사는 받은 20 을 모두 통과시킴(abstain 0).
- 참고(examgen 회차에 넘길 것): 법령 전체 풀(닻 12,318)을 `--limit 300` 으로 주면 examgen 이 17 분 CPU 를 쓰고도 끝나지 않음(표본 풀 37 은 14 초) — 풀 크기에 비례 이상으로 느린 곳이 있음(재지 않음).

**v1 에서 가져온 것 / 버린 것**: 가져온 것 없음 — v1(`/DATA/dsm`)에 판례 변경(「변경하기로 한다」·「(변경)」) 처리가 없고(㉠ 파이썬 소스 grep 0 건), 교재 문장을 보기로 쓰는 경로·서술문 고르기 산출이 없음(§22.16 과 같음). 버린 것 없음.

### 22.27 막힌 곳 · 계약 질문(EG1 — 조율자, 고르지 않음)

| # | 무엇 | 지금 이 회차가 한 것 | 선택지 |
|---|---|---|---|
| ① | **`gen.chunk_sha256` 뜻이 두 회차에서 갈림**(조율자 처분 (a) — 풀 `meta.doc_sha256` 칸은 넣음, examgen 옮김 남음) — 계약(§22.22.2 ⑧ 주석·examgen.md §8)은 「원문 문서 학습 뷰 글 sha256」, EG2 구현(작업 트리 `tools/examgen` — `checks.py`)은 닻 문장 글 sha256 | 이 도구 `gen.unit_lineage` 는 계약 글자대로(문서 sha · unit_id = 닻 열쇠) — **EG2 산출을 그대로 받으면 이 검사가 실패**(가짜 거짓 산출은 계약 꼴로 지어 통과) | (a) EG2 가 문서 sha 를 씀 — 풀 레코드에 문서 sha 칸을 더함(types record 변경 — EG3) (b) 계약을 「닻 문장 sha」로 바꾸고 mix EG4 의 문서 단위 계보 갈래도 문장 sha 로 (c) trainset 이 둘 다 받음 |
| ② | **상속 `sftrec.shape` 와 exam 칸 뜻이 부딪힘** — 부모(synthetic_sft_jsonl) 주석 「meta.qa 가 두 content 와 같음 · task.form = gen.form」 ↔ 이 타입 계약 「qa.answer = 정답 보기 글(exam.key_consistent) · task.form = mcq · gen.form = exam_gen」 | 이 타입에서 sftrec.shape 를 「user = qa.question + 답 줄 지시 꼬리 · 두 턴 · task_name · task.form = mcq · gen.form = exam_gen」으로 읽음(types 블록 주석에 적음) | (a) 지금 읽기를 계약 문안으로 (b) 레코드를 부모 뜻대로(qa.question = user 전문 · qa.answer = 응답 전문 — exam.key_consistent 뜻이 바뀜) (c) exam_gen_sft_jsonl 을 synthetic_sft_jsonl 하위에서 빼고 mix 생성 역할 목록에 따로 |
| ③ | **교재 머리 글(EG2 확인 요청 ④)** — examgen 프롬프트 머리 「경찰대학 교재 「<책 이름>」 <절 제목>」를 지을 칸이 풀 레코드에 `topic_label` 하나 | `topic_label` = 절 제목(번호 뗌 · 30 자 넘거나 없으면 책 이름 · 매뉴얼은 「경찰 업무」). 법령은 `topic_label`(법령 이름) + `unit_key`(조)로 「<법령> 제N조」를 지을 수 있음. 책 이름은 `source_doc_id` 의 파일 이름뿐 | (a) 풀 meta 에 `title`(책 이름 · 매뉴얼 null) 칸을 더함(types record — EG3) (b) examgen 이 source_doc_id 에서 책 이름을 뗌(도구끼리 규칙 사본) (c) topic_label 을 「<책> · <절>」로 |
| ④ | **교재·매뉴얼 참 문장 결함률이 검수 기준의 7 배 이상**(data-engineer 독립 판정 관대 37~38% · 엄한 60~62% · 구현자 눈 확인 30~33%) — 남은 결함 꼴(규칙으로 못 거름 — 눈 확인 ㉠ 아래 표) — 저자의 당위 주장(「…추진해야 한다」 — 법의 의무 문장과 겉모양이 같음) · 문맥이 숨은 비교·외국 제도 서술 · 추출 깨짐(띄어쓰기·어순) | 규칙 ③ 까지만. 참 보기는 판정 모델이 보지 않으므로(examgen 은 거짓만 판정) 검수 관문 결함 (나)(사)로만 걸러짐 — 표본 80 · 상한 5% 를 넘을 수 있음 | (a) 참 보기 후보도 examgen 의 판정 칸으로 「혼자 읽힘·지금 사정」 한 번 보기(호출 + 풀 크기만큼 — examgen 계약 변경) (b) 시범 검수 결과를 보고 규칙 판 올림(지금 흐름) (c) 교재·매뉴얼 참 보기는 「같은 문장의 거짓이 채택된 닻」만 씀(판정 둘이 그 원문을 읽었음 — 양 크게 줆) |
| ⑤ | **`exam_gen` 의 표본 실행 뜻** | `limit` = 받은 거짓 문장 수 상한(문서 안 자름 — ⑪) | (a) 지금대로 계약 문안에 (b) exam 처럼 문서 표본(시범 거짓 대부분이 빠짐) |
| ⑥ | **[compat] 에 exam 을 넣지 않음** — §22.22.3 은 「기존 명령 전부(exam 포함)」 | 참 문장 규칙 판 ex-true-4 로 exam 출력이 바뀌어 넣지 않음(끝난 exam 산출 없음 — 낡음 0) | (a) 지금대로 (b) 판례 변경 거름을 exam 에서 빼고 exam_pool·exam_gen 에만(그러면 exam 을 넣을 수 있으나 규칙판 판례에 변경된 판례가 남음) |
| ⑧ | 풀 정책(사람 값 후보) — 같은 닻 글 겹침(매뉴얼 12%) · 기업회계기준 문서(매뉴얼 풀 5.1%)·「데이터와 법」(EU·미국 법제 — 표본 5/5 결함) 같은 경찰 시험 밖 문서 · 과목 표의 「형사법」 칸 0 · 수사준칙/경찰수사규칙 엇갈림 | 아무것도 빼지 않음(풀 수만 보고) | (a) 원천 문서 제외 표를 config 에(사람) (b) 과목 표 검수(D2-0520 ①)에서 함께 (c) 겹친 닻 글은 풀에 한 번만(설계 범위 — 다음 판) |
| ⑨ | 계약 문안 갱신 거리 — types `pool.anchor_text` 주석 「부모 정제 문서」 → 「정제 문서 **학습 뷰** 글」 · `options[].edit.at` = 원문 쪽 구간, 삽입은 [a, a] · 응답의 어절째 표시와 비한글 끝(「CCTV」·「20%」)의 「이(가)」 글자 그대로 | 구현은 그대로 | contract-designer · contract-auditor |
| ⑦ | 「2 단계 이하 머리줄」 읽기(결정 ②) · 「민사상사 상한」을 풀 문장 단위로(결정 ⑤) · 교재 자르기 덧붙임(결정 ③ — 계약 글자보다 좁힘) · `past_event` 새 버림 이름 | 설계 범위 안으로 적용 | 계약 문안 갱신(contract-designer) |

**넘길 목록(EG1 뒤)**

- **EG3 — test-engineer**: §22.22.4 TS-EGT1~EGT9(구현자 최소 자기 시험 `tests/test_trainset_examgen_eg1.py` 22 — 교재 자르기 음성 대조 · 책 문맥 · 주제·문단·본문 · 변경 목록 · 이웃 전수 대조 · 기계 재검사 · once_kind · 응답 근거 줄 · 교재 종단(풀 → 가짜 거짓 → 시트 → 보류 → 가짜 통과) · 음성 대조 둘(두 곳 바꾼 진술 → `not_single_site` · 산출 거짓 글 바꿈 → `exam.gen_lineage`·`exam.edit_single_site`)을 넓힘) · types 셋 확인(①② 의 계약 질문과 함께) · tool.toml ↔ 파라미터(`pool`·`gen_false`·`exam_gen_review`·`ExamPoolParams`·`ExamGenParams`·`ExamGenSheetParams`) · 변경 판례 거름(`overruled_cases` — 하급심·참조 괄호·자기 번호 음성 대조, exam·exam_pool 둘 다에서 빠짐).
- **EG-w — contract-designer(config·레시피)** 〔2026-11-26 반영 — §22.29〕: 원천 넷 × 단계 `trainset_exam_pool_<원천>`(gpu false · 입력 clean·(판례) statute·marks·registry·registry_final·blocklist·near_index·blocklist_gen · 파라미터 = `trainset.exam` 의 `police_statute_ids_path`·`_sha256`·`extra_statutes: ["001444"]`·`subjects`·`in_force_on`·`near_dup` — exam 과 같은 값 한 곳) → `examgen_<원천>`(EG2) → `trainset_exam_gen_sheet_<원천>`(sheet · frame exam_gen_item · 입력 = 같은 run 의 풀·거짓 산출 · `review_sample_n` ← `trainset.exam_gate.sample_n`) → `trainset_exam_gen_<원천>`(입력 + `exam_gen_review` ← 시트 · `review_filled_*` ← `trainset.exam_gen_gate.filled_*` · `review_sample_n`·`review_max_upper` ← `trainset.exam_gate.*` · `max_items` ← `trainset.exam_gen.max_items.<원천>` · `share_tags_known` ← exam 과 같음). 시범은 examgen `--limit` 와 `trainset_exam_gen_* --limit <큰 수>`(⑪ — 받은 거짓 수 상한). 섞기 `generated` 갈래는 EG4 뒤.
- **EG4 — tool-builder mix**: `IS_A` 에 `exam_gen_sft_jsonl: synthetic_sft_jsonl` · 문서 단위 계보 갈래(① 의 처분을 따라) · 대조 짝 `share_tags_known`.
- **data-engineer**: 이 회차에 한 번 검증함(위 ㉢). ④ 처분 뒤 교재·매뉴얼 참 문장을 다시 표본 판정.

### 22.28 구현 기록 — EG2b 보정(2026-11-26, tool-builder — 조율자 처분 D2-0703 ①②, 계약 판 5)

> **범위**: examgen 보정 셋(examgen.md §17)의 trainset 쪽 — ② 매뉴얼 경찰 밖 문서 제외(`exam_pool` — 규칙 주인), ① 참 보기 판정 소비(`exam_gen`). 봉인 규칙 §22 머리글 그대로(봉인 몫·개발 기출 글 열람 0).

**① 경찰 밖 매뉴얼 문서 제외 — 규칙 판 `ex-true-tb-2`(버림 이름 `domain_out`)**

- 판정 기준(D2-0703 ② 「기업회계기준 등 경찰 밖 매뉴얼 문서 제외」를 읽음): **문서 전체의 주제가 경찰 업무·경찰이 집행·적용하는 법령이 아닌 다른 분야의 일반 지식이거나 다른 기관 업무 해설**인 것. 경찰 내부 회계(manual1349 「회계실무」 — 경무)·경찰관용 민사 지식(manual80·1158 — 수사 민원 상담)·과학수사 기법(지문 시약·법곤충 등)은 남김.
- 문서 목록 = 계약 상수 표 `EX_DOC_OUT_V1`(정제 문서 id 열쇠 — 14 문서). 근거 ㉠: 매뉴얼 1,283 문서 전수 훑기 — 경찰 낱말 밀도(경찰·수사·범죄·피의자… / 천 자) 낮은 차례 60 과 EG1 풀 기여 상위 90 의 머리 글, 걸린 문서마다 풀 문장 sha 순 3 개 눈 확인(스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/eg2b/mn/`):

| 문서 | EG1 풀 문장 | 무엇 |
|---|---|---|
| manual780 | 923 | 기업회계기준 전문(한국회계기준원) |
| manual742 | 487 | 정부 의전 편람(행사 좌석·국기 의례) |
| manual698 | 73 | 생활법령정보 신용카드(소비자) |
| manual798 | 71 | 무연고자 사망 시 상속재산 처리절차 안내서(구청 실무) |
| manual745 | 60 | 교통신호기용 무정전전원장치 표준규격서(전기 설비 규격) |
| manual1346 · 1347(같은 바이트) | 56 · 0 | 회계 원리·감사·세무 교재 |
| manual777 | 32 | 금융실명거래 업무해설(은행연합회 — 금융회사 종사자용) |
| manual392 | 31 | 장사(葬事) 업무 안내(보건복지부) |
| manual1345 | 16 | 대차대조표·자산 개념 설명 글 |
| manual711 · 710 · 709 · 708 | 12 · 7 · 0 · 0 | 회계 원리 강의(분개·거래·순환·손익계산서) |
| **(data-engineer 검증 뒤 더함)** manual1204·1205·1206·1207·1209·1210·1211·1212·1213 | 272 | 미국 워싱턴 메트로폴리탄 경찰청(MPD) 훈령 번역 — 한국 제도로 읽히는 외국 경찰 규정(경찰 낱말 밀도가 높아 첫 훑기에 안 걸림) |
| manual1197 | 43 | 영국 비밀수사기법 법적기반 개관 — 외국 법제 |
| manual373 · 587 | 16 · 6 | 구글(영문)·트위터의 수사기관 요청 절차 — 기업 절차 |
| manual1220 · 1221 · 1222 | 56 · 7 · 6 | 음주측정기 제품 사용설명서 |
| manual677 | 49 | LED 교통신호등 표준지침 — 장비 기술 규격(manual745 와 같은 처분) |

  첫 표 14 문서 = 1,768 문장(EG1 풀 18,145 의 9.7%) + 검증 뒤 더한 15 문서 = 455 문장 → 합 29 문서 2,223 문장(12.3%). 기준을 「ⓐ 다른 분야 일반 지식·다른 기관(기업 포함) 업무 해설 · ⓑ 외국 경찰·외국 법제 문서 · ⓒ 장비 기술 규격서·제품 사용설명서」로 읽음(ⓑ 는 D2-0703 ① 「지금 한국 경찰·법 제도」에서 — **조율자 확인 거리**). **경계에 둔 것(남김)**: manual18 「해양」(해양경찰 업무) · manual1203 운전면허 기능시험관(도로교통법) · manual926 정보공개제도(출제 법령) · manual6 낙태와 헌법(헌법 — 학설 문장은 참 보기 판정이 거름) · 708~711·1345·1346 은 수사관용 회계 교육 자료라는 반론이 있으나(data-engineer) 내용이 회계 원리 그 자체라 뺌. 약한 후보 manual735(단말기 사용자 매뉴얼)·914(디자인 석사논문)는 남김. 교재 「데이터와 법」(EU·미국 법제 — data-engineer 표본 5/5 결함)은 이 처분 범위(매뉴얼) 밖이라 그대로 — 참 보기 판정의 「외국 제도」 항목이 거름.
- 같은 함수(`_text`)를 `exam_gen` 의 재료 짓기가 다시 부르므로 두 명령이 같은 표를 씀.

**①′ 추출 깨짐 문장 `broken_text`**(data-engineer 검증 — 교재 「경찰 삼단봉 교범」 풀 112 중 71 · 매뉴얼 66): 어절 사이 낱 점·쉼표(`\s[.,]\s`) · 조사 「가」로 시작(`^가 `) → 길이 다음 차례에서 뺌(`TB_BROKEN`, 시험 고정). 나머지 깨짐은 참 보기 판정의 intact 항목 몫.

**② 참 보기 판정 소비(`exam_gen`)**

- **판정을 쓰는 실행**(`examfalse.vetted_mode`) = 원천이 교재·매뉴얼(`VET_REQUIRED` — 계약 상수, examgen `TRUE_VET_REQUIRED` 와 같은 값) **또는** 받은 거짓 레코드에 `judges.vet` 이 있음(법령·판례 선택 — examgen true_vet).
- 통과 = `judges.vet.assess.outcome = ok` · 세 항목(standalone·current_fact·intact) 참 · `judges.vet.judge` 세 칸 참(`examfalse.vet_passed` — examgen 산출을 믿지 않고 다시 셈).
- **참 후보**: 풀 문장 가운데 통과한 거짓 레코드의 닻 열쇠(`vetted_keys` — 표본 limit 과 무관하게 받은 레코드 전부)만. 나머지는 `sentences.dropped.no_vetted_record`(장부 in 에 더해 닫음 — 이름 그대로 「통과한 거짓 레코드의 닻이 아님」: 판정 탈락뿐 아니라 판정 통과 뒤 거짓 미채택·고르지 않은 닻도 듦. 처음 이름 not_vetted 가 「판정 못 통과」로 읽혀 data-engineer 지적으로 바꿈).
- **거짓 공급**: 통과가 아닌 레코드 → 쓰임 장부 새 이름 `false_use.not_vetted`(재검사 앞).
- 시작 전 `inputs.gen_false_vetted`: 교재·매뉴얼인데 판정 없는 레코드가 있음 · 한 산출 안 판정 유무가 섞임 → input_invalid. 사후 `trainset.exam_gen_true_vetted`: 보기 넷의 원 문장(참 보기 원문·거짓 닻)이 모두 통과 목록 안. `exam.gen_lineage` 는 `options[].edit.judges` = 거짓 레코드 judges 통째(이제 vet 포함) 대조 그대로.
- 문항 레코드 꼴은 그대로(참 보기 쪽 판정 칸을 더하지 않음 — 원 문장이 통과 목록 안이라는 사실은 거짓 산출과 사후 검사가 증명).

**판 · 호환**: `contract_version` 5 · `[compat].commands` 그대로(build·verifiers·sheet·cpt — 출력 규칙 불변, 시험 208 통과 — 판 번호 시험 4 → 5 만 고침). exam_pool·exam_gen 은 끝난 산출이 없음.

**설계 범위 안의 결정(장부 기록 요청)**: ⑴ 경찰 밖 문서 = 문서째 표(문장 규칙 아님 — 회계 문장은 겉모양이 법령 의무 문장과 같아 문장 규칙으로 못 가름) · ⑵ 표 열쇠 = 정제 문서 id 전체(파일 이름만이면 다른 폴더 같은 이름과 섞임) · ⑶ `domain_out` 은 경계(보존) 다음 · 본문 판정 앞 차례 · ⑷ 참 후보 = 통과한 거짓 레코드의 닻(examgen.md §17.4 ⑵ 와 같은 보수 쪽 — 판정 통과 문장 목록 산출이 생기면 넓힘).

**③ 교재 주제 글 끝 각주 번호 뗌**(EG2b 눈 확인에서 찾음 — 범위 밖 덧붙임): 「마약범죄 수사123)」처럼 머리 끝에 붙은 각주 번호가 주제 글(발문)에 그대로 나옴 ㉠ 교재 풀 8,725 가운데 672(주제 22). `topic_text` 가 글자 뒤 1~3 자리 숫자 + 「)」 끝을 뗌(`TOPIC_FOOTNOTE` — 「범죄수사 1)」처럼 띄어 쓴 번호는 그대로, 시험 고정). 주제 열쇠(문서 @ 머리 위치)는 그대로라 묶음은 안 바뀜.

**잼 ㉠(그림자 루트 — 승인 run 경계 재료 참조 그대로, seed 0 · 첫 표 14 문서 판 — 검증 뒤 판은 아래 「마지막 판」)**: 매뉴얼 풀 18,145 → **16,377**(`domain_out` 이 풀 문장 1,768 을 뺌 — 문서 표의 EG1 풀 기여 합과 같음, 조각 단위 버림 29,258) · 6.1 분 · 7.7 GB. 법령 풀 12,318 은 EG1 과 같음(이번 변경이 닿지 않음). 교재·매뉴얼 exam_gen(가짜 examgen true_vet 산출 → 시트 → 보류 → 가짜 통과): 교재 문항 42 · 매뉴얼 94, 사후 검사(`trainset.exam_gen_true_vetted`·`gen.unit_lineage` 포함) 모두 통과. 법령 exam_gen(가짜 examgen 산출 그대로 — 판정 끔): 문항 484 · `gen.unit_lineage` 통과(EG1 §22.26 의 남은 실패 닫힘). 수치·경로는 examgen.md §17.6.

**마지막 판 ㉠(data-engineer 검증 뒤 — 문서 표 29 · broken_text · 주제 각주, 새 그림자 루트 `root-police-*-final`)**: 교재 풀 8,725 → **8,650**(broken_text 75) · 매뉴얼 풀 18,145 → **15,850**(domain_out 2,223 + broken_text) · examgen 표본 300 교재 9.9 초·매뉴얼 11.6 초 · 3000 은 43.5·48.1 초 · exam_gen(가짜 통과) 교재 문항 40·매뉴얼 94, 사후 검사 모두 통과 · 교재 풀 주제 글 끝 각주 0(전 672).

**data-engineer 독립 검증 ㉢(2026-11-26 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/eg2b/de/`, 직접 확인)**: 계보(풀 doc_sha256·examgen chunk_sha256·exam_gen meta.gen 세 원천 전부 일치) · 참 보기 판정 수지(vet 칸·장부·보기 원 문장·false_use·sentences 닫힘) · 속도 통과. 지적 → 이 회차에 고침: 외국 경찰 훈령·제품 설명서·장비 규격 15 문서 표에 더함 · 깨짐 거름 · `not_vetted` 문장 쪽 이름 오해(→ `no_vetted_record`) · 각주 수정 뒤 풀 다시 지음. 남은 것: 문장 안 각주(교재 109·매뉴얼 140 — 「…따라164)」)는 문장 끝이 「다.」가 아니면 이미 빠지고 남은 것은 참 보기 판정의 intact 몫 · 「예를 들면·이상과 같은」 머리 문장은 가짜 판정이라 통과한 것(실 판정 몫).

**넘길 것**: test-engineer — `tests/test_trainset_examgen_eg1.py` 에 더한 것(교재 종단의 판정 통과 거짓 · 원문 점검 거짓 닻 → not_vetted 1 · 판정 없는 산출 → inputs.gen_false_vetted · 보기 원 문장이 통과 목록 밖 → trainset.exam_gen_true_vetted · 매뉴얼 경찰 밖 문서 → domain_out · 깨짐 → broken_text · 주제 각주)을 TS-EGT 로 넓힘. contract-designer — §22.22 문안에 판 5(①②)를 옮김, types `exam_gen_sft_jsonl` 주석 「judges = 두 판정 요약」→ 「judges(두 판정 + 참 보기 판정)」. 조율자 — 경계에 둔 매뉴얼 문서 다섯의 처분.

### 22.29 배선 기록 — EX-w · EG-w(2026-11-26, contract-designer — 레시피·config, 도구 코드 무변경)

> **범위**: §22.25 의 EX-w ①~④ · §22.26 의 EG-w · examgen.md §17.7 · mix.md §40 의 넘길 것. 값의 정본은 `recipes/police/config/trainset.yaml`(`trainset.exam`·`exam_gate`·`exam_gen`·`exam_gen_gate`·`sheet_frames`) · `config/examgen.yaml` · `config/sft.yaml`(`sft.mix.police_share_extra_targets`·`domain_sources`) — 이 절은 수치를 옮기지 않고 키 이름만 적는다. ⑤(§22.18·§22.20·§22.24 머리의 「계약 문안과 달라진 곳」을 §22.4~§22.11 로 옮기기)는 이 회차에 하지 않았다(문안 회차로 남김).

**단계 스물**(레시피 `recipe.yaml` · 흐름 `flows/research.yaml` uses): 규칙판 `trainset_exam_sheet_{precedent,law}` · `trainset_exam_{precedent,law}`(법령 run 의 `exam_case` ← `precedent-exam@approved`) · 생성판 원천 넷(law·precedent·police_textbook·police_manual)마다 `trainset_exam_pool_<원천>` → `examgen_<원천>`(each_model 생성 Qwen · `compute.network_stages` — 우리 끝점만, D2-0479 ② 상시 승인) → `trainset_exam_gen_sheet_<원천>` → `trainset_exam_gen_<원천>`. 섞기 `sft_main`·`sft_instruct_start` 의 `human` += 규칙판 둘, `generated` += 생성판 넷.

**계약 글자와 다르게 한 곳(조율자 확인 요청)**:

| # | 계약·지시 글자 | 배선 | 까닭 |
|---|---|---|---|
| ① | 판정 파일 키 `trainset.exam_gate.filled_path`·`filled_sha256`(하나) · `trainset.exam_gen_gate.filled_*`(하나) | **원천마다 잎** `…filled_path.<원천>`·`…filled_sha256.<원천>` | 관문(`examgate.read_gate`)이 시트의 원천 = run 의 원천 · 판정자 행 집합 = 시트 행 전부를 요구 — 시트가 원천마다라 파일 하나로 두 원천을 못 덮음. 잎이 따로라 한 원천의 판정 경로를 적어도 다른 원천 run 은 낡지 않음. 도구 문구(`config_keys` 기본값·파라미터 설명)의 키 이름은 `.<원천>` 이 빠진 꼴 그대로(뜻은 같음 — 고칠지는 구현자 몫) |
| ② | 지시 「`trainset.exam.*` 에 review_sample_n 80 · review_max_upper 0.05 · police_statute_ids_* · share_tags_known · near_dup」 | §22.11 계약 글자대로 `trainset.exam_gate.sample_n`·`max_upper_95` · `sft.mix.police_statute_ids_*` · `sft.mix.police_share_extra_targets` · `holdout.near_dup` | 같은 값 한 곳(D2-0049) — 출제 법령 목록·몫 이름은 mix 가 같은 키로 대조 |
| ③ | 지시 「`sft.mix.domain_sources` = law·precedent·police_textbook·police_manual」(D2-0704 조율자 처분) | 넷 + 섞기 입력의 나머지 도메인 원천(옛 제안 목록 mix.md §20.3 + `aihub_civil`) | 닫힌 목록 — 목록 셋(일반·안전·도메인) 어디에도 없는 입력 원천은 mix 가 시작 전 `source_not_in_list`(sftmix `_list_findings` 뒤 셈). 넷만이면 aihub_*·admrul·수사 교재 아홉이 막힘. 레시피 시험 `test_domain_closed_list_covers_mix_inputs`·음성 대조가 지킴 |
| ④ | 지시 `examgen.pilot_anchors` · `examgen.subject_targets` | 실키로 두되 **읽는 run 없음**(cf1 `UNREAD_NEW_KEYS`) | 시범과 전체가 같은 run 이라 limit 를 설정으로 고정하면 전체도 잘림 → 시범은 명령 줄 `--limit <pilot_anchors>`. 과목 목표는 도구 파라미터가 아니라 조율자가 `anchor_quota` 를 정하는 재료 |
| ⑤ | — | `examgen_<원천>` 의 `registry` = `id-registry-study-v0@approved`(생성 공통 단계의 `id-registry-v01@v2` 아님) | 시작 전 `inputs.pool_registry_same` — 풀(trainset 경계 재료 = study-v0)과 같은 보존 목록이어야 함. v0.1 은 풀이 `registry_final` 로 이미 거름 |
| ⑥ | — | `examgen` 산출 역할 열쇠를 `"false"`(따옴표)로 | YAML 1.1 은 맨 `false` 를 불리언 열쇠로 읽음 |

**설계 범위 안의 결정**: 풀·시트·문항 run 이 `subjects`·`in_force_on`·`extra_statutes`·출제 법령 목록을 같은 키로 받음(시트 ↔ 문항 `review_mismatch` 방지) · `law_per_case_max` 는 법령 문항 run 에만 · examgen `scope` = `synth.generation.bulk.scope_value`(전체 산출이 학습 재료 `gen.use = train` — 시범은 표본 표지라 섞기로 못 넘어감) · `c2_retry` 잇지 않음(계약 상수 거짓) · 산출 이름 `<원천 앞머리>-exam`·`-exam-pool`·`-exam-false(.<모델>)`·`-exam-gen`·`trainset-exam-(gen-)sheet-<원천 앞머리>`.

**확인(㉠ 2026-11-26)**: 새 단계 run 파라미터를 도구 pydantic(ExamParams·ExamSheetParams·ExamPoolParams·ExamGenParams·ExamGenSheetParams·ExamgenParams)과 examgen 파라미터 시작 전 검사(`params.*`·`judge.paired`·`generator.license_allowed`)로 직접 검증 — 지적 0(스크립트 `work/ex-eg-w/check_params.py`). 계획: 풀 넷·규칙판 시트 둘은 곧 돌 수 있음, 나머지는 입력 미승인(`ref_unresolved` — 정상). 실행 순서는 아래.

**실행 순서**(명령 — 모두 `pmodel run`, 시범 먼저):
1. 규칙판: `pmodel run trainset_exam_sheet_precedent` · `pmodel run trainset_exam_sheet_law` → 두 에이전트 판정(서로 다른 모델, 정답을 보지 않고 먼저 풂) → `pmodel decide` 로 시트 승인 → config `trainset.exam_gate.filled_path.<원천>`·`filled_sha256.<원천>` → `pmodel run trainset_exam_precedent` → 승인 → `pmodel run trainset_exam_law`.
2. 생성판 시범(원천마다): `pmodel run trainset_exam_pool_<원천>`(전체 — 표본 금지) → 승인 → `pmodel run examgen_<원천> --limit <examgen.pilot_anchors>` → `pmodel run trainset_exam_gen_sheet_<원천> --limit 100000` → 두 에이전트 판정 → config `trainset.exam_gen_gate.filled_path.<원천>`·`filled_sha256.<원천>` 에 시범 시트 판정 파일(저장소 `recipes/police/reviews/trainset/`) → `pmodel run trainset_exam_gen_<원천> --limit 100000`(표본 소비자 — 시범 시트를 표본 사슬로 읽음) → 보고 → 사람.
3. 통과 갈래만 전체(D2-0700 「시범 판정 통과 때만 넓힘」 — 다시 판정하지 않음): 레시피 `trainset_exam_gen_<원천>` 의 `exam_gen_review` 를 시범 시트 판 번호 `@v<N>` 로 고정(표본 산출은 승인 별칭이 없음 — 도구 관문은 시트의 묶음 판 ⊆ 거짓 산출의 묶음 판만 봄) → `pmodel run examgen_<원천>`(--limit 없이 — 시범 단위 장부를 reuse 로 잇지 않음: 같은 단계 산출을 자기 입력으로 받으면 영구 낡음. 시범 닻 호출이 다시 날 수 있음 — 약 2 시간 어림 ㉢ examgen.md §11, 아끼려면 sftgen 처럼 시범 단계를 따로 두는 판이 필요) → 승인 → `pmodel run trainset_exam_gen_<원천>` → 승인. 탈락 갈래는 섞기 두 단계의 `generated` 줄을 지움(D2-0694).
4. 섞기: 여섯 산출 승인 뒤 `sft_main`·`sft_instruct_start`(총 건수 null 이면 최대·재료 표 보고 — D2-0522). 도메인 몫 > 규칙판 건수: S_C 는 총 `sft.instruct_start.max_records` × (1 − 일반 몫) — 규칙판 수(trainset.md §22.24 표 ㉡ 수백)보다 훨씬 큼; S 는 총 건수 null 이라 최대 보고에서 확인(mix 규칙 exam-first-1 이 모자라면 `share_unmet`).

### 22.30 구현 기록 — EX1e 보정(2026-11-26, tool-builder — 첫 실검수 뒤, 규칙 판 ex-true-5 · ex-edit-5 · ex-item-4)

> **까닭**: 첫 실검수(판정자 둘 — `work/exam-rev/A`·`B`)에서 규칙판 모든 꼴이 5% 관문 탈락. 판정자 A(전수 판독) 결론 = 결함 대부분이 변형 꼴이 아니라 **문항 짜기(주제)·참 보기 선별**. 같은 참 문장 함수(`exam.law_material`·`prec_material`)를 생성판 풀(`exam_pool` 법령·판례)·`exam_gen` 재구성도 쓰므로 함께 고쳐짐(교재·매뉴얼 규칙 ex-true-tb-2 는 바이트 같게 — 새 표는 별도 상수).
> **계약 문안과 달라진 곳**(contract-designer 문안 갱신 요청): §22.4 ③ 자족성(아래 ⑥⑦) · §22.4 ⑤ 판례 주제 = **문장 단위 조**(장 아님) · 발문 꼬리표 = 그 조 제목 · §22.5 `charge` 행(현행 죄명 `current_name` · 바꿀 죄명 = 문장 주제 조의 죄명) · §22.6 ① 판례 묶음 = 같은 조 · 새 파라미터 `prec_min_year`(§22.11 표) · 새 버림 이름(참 문장 `minority_opinion`·`old_case`·`void_article`·`stale_citation`·`no_topic`·`topic_unmatched`·`broken_text`·`item_fragment`, 변형 `current_name`).

**결정(설계 범위 안 — 장부 기록 요청)**

| # | 지시 | 고침 | 근거(㉠ 이 회차 잼) |
|---|---|---|---|
| ① | 판례 주제 일치 | 문장 주제 = 판결요지 항목 `[n]` 의 참조조문 `[n]` 조 가운데 출제 법령 조(참조조문에 항목 표지가 없으면 모든 조) — 후보가 여럿이면 **맞음 점수**(조 번호를 문장이 인용 2 + 조 제목 낱말(흔한 낱말 밖 · 네 글자 이상 합성어는 앞 두 글자) 1) 큰 조. 점수 0 이면 그 문장을 쓰지 않음(`topic_unmatched`), 항목에 목록 법령 조가 없으면 `no_topic`. 묶음 = 같은 조(`법령ID:제N조`) — 네 보기가 같은 조를 인용함이 구성으로 보장. 발문 꼬리표 = 조 제목(「정의·목적·벌칙…」 같은 뜻 없는 제목이면 「<법령> 제N조」). 대조 풀·exam_pool 이웃 범위는 옛 문서 단위 장(`pool_key`) 그대로(거짓 「다른 곳이 같은 말」 대조를 좁히지 않음). 사후 검사 `exam.topic_single` 도 문장 단위 | A 결함 (다) 26 행 — 옛 주제(첫 조의 장)는 편이 바뀌어도 앞 편의 장을 물려받는 버그까지(형사소송법 제5편 재판의 집행 조문이 「약식절차」 장으로 — u001) |
| ①′ | (①의 결과) | 죄명 바꾸기 풀 = 문장 주제 조의 판례 사건명 죄명 가운데 **그 조 제목 낱말을 담은 것**만 | 조 단위 주제에서 장 단위 죄명 풀을 그대로 쓰면 「사기에 관한 설명」 발문에 「횡령죄」 보기 — 발문만 보고 거짓이 드러남(눈 확인 20 중 다수) |
| ② | 소수·별개·반대·보충의견 | 판결요지 의견 표지(「[반대의견]」·「(별개의견)」·「[대법관 ○○의 반대의견]」·「[다수의견에 대한 보충의견]」·「[반대보충의견]」·「[반대의견 1]」) 구간의 문장 제외(`minority_opinion`) — 구간 = 표지부터 다음 「다수의견」 표지까지, 항목이 의견보다 먼저인 꼴(「[1] [다수의견] … [반대의견] … [2]」)은 다음 항목에서도 끊음 | A u052·u093·u095·u121·u125 |
| ③ | 변경 판례 놓침 원인 + 연도 안전판 | **원인 확정**: 놓친 다섯(82도2112 · 82도2119 · 89도1605 · 64누51 · 78누92)은 변경 거름(`overruled_cases`)의 결함이 아님 — 변경한 판결이 사건번호를 적지 않음(85도1493 「…판결등에서 판시한 … 견해는 폐기」 — 폐기 목록은 71도189·74도3125·82도1151 뿐 · 2019도9756 「…를 비롯한 같은 취지의 대법원판결들」) 또는 판례 변경이 아니라 **법 개정**(64누51 ↔ 민사소송법 제40조 · 78누92 ↔ 질서위반행위규제법 제7조). 원천 칸에도 표지 없음 → **선고 연도 하한** `prec_min_year`(기본 1990, 선고일자 → 없으면 사건번호 연도, 단기 연도 서기로, 못 읽으면 뺌 — `old_case`) | 연도 거름 없이 돌리면 A 판례 결함 59 중 54 잡힘 — 놓친 5 가 정확히 위 다섯. 연도 거름이 빼는 판결요지 문장 **7,695**(판례 문장 후보의 주된 감소) |
| ③′ | (안전판 더) | 판례 문장이 인용한 「<법령> 제N조 제P항 제H호」가 지금 statute 에 없거나 「삭제」면 제외(`stale_citation`) · 「종전 판례·종래 대법원」 서술은 `old_law` | 1990 이후 판례에서도 옛 조문 인용 634 문장 — 표본 25 모두 실제로 없어지거나 번호가 바뀐 조(형사소송법 제215조 제1항 「삭제」·옛 지방세법 조 …). A u001 A(형사소송법 제482조 제1항 제1호 — 2015 개정으로 호 없어짐)를 잡음 |
| ④ | 효력 잃은 조문 | 닫힌 표 `EX_VOID_V1`(형법 제269조 제1항 · 제270조 제1항 — 2017헌바127 헌법불합치 시한 경과 · 집시법 제10조 — 2008헌가25·2010헌가2) — 법령 문장 + 그 조를 인용하거나 주제로 한 판례 문장 제외(`void_article`). 본문 헌재 주석 판정(`VOID_NOTE`)도 두되 정제 법령 학습 뷰 본문에 그런 주석 **0 건**(부칙 쪽 「…개정함」 주석만) — 그래서 표 | A 법령 u350 |
| ⑤ | 호·목 조각 | 법령 문장이 호·목 줄(정제 렌더 「  - 1. …」·「1의2.」·줄 안 호 표지 뒤)이면: 벌칙 끝(「…에 처한다·부과한다」)은 언제나 조각, 그 밖은 주제어(명사 + 은·는 — exampool.has_topic)가 없으면 조각(`item_fragment`), 정의 문장(「"○○"이란 …」)은 둠. 본문을 붙이지 않음(§22.4 ① 「자르거나 줄이지 않는다」) | A 법령 결함 (나) 34/38(특가법 호 · 내란 87조 2호 · 도로교통법 제148조의2 ① 3호 재범 조건 빠짐 …). 첫 판(호 줄 전부 조각)은 A 통과 행 16 개 문항을 깨뜨림(「근신은 …」「휴직 기간은 …」 혼자 읽힘) → 주제어 조건으로 7(진짜 조각 5 · 효력 잃은 조문 2) |
| ⑥ | 맥락 머리말·지시어 | 머리 목록 `EX_ANAPHORA_EX1E`(즉·그때·왜냐하면·반면·하지만·다시 말하여·이를·이는·이와·그중·만약,·이상에서·위에서·앞서·특히·본조·본건 …) · 문장 안 자기 지시 `SELF_REF`(본조·본항·본건·위 법조·위 각 법 규정·「'가'항」·「[3]항」) · 판례만 `CASE_SELF_REF`(본법·동법·동조) · 조각 머리(「항의 …」·「② …」) · 이유 끝맺음(「…때문이다.」) · 판례만 사건 고유(「사례·사안·甲乙」) · 「다음 사항」 목록 머리 | A (나) 판례 15 · 법령 2 + 이 회차 눈 확인(「이는 설령 …」「그중 혐의사실과의 …」「'가'항의 범의로써 …」「…때문이다」「甲이 운영하는 … 사안이다」) · 참 문장 첫 어절 빈도로 놓친 머리 찾음(「이는」 64 · 「특히」 22 · 「②」 16 …) |
| ⑦ | 깨진 글 | `broken_text` 를 법령·판례에도 — 「null」 · 대체 문자 · 짝 안 맞는 따옴표·괄호(곧은 따옴표 홀수 포함) | A 법령 u331(공직선거법 제159조 「"null"표」) · 판례 u067·u092(따옴표 끊김) |
| ⑧ | 거짓이 지금 법으로 참 | 죄명 바꾸기: 바꿀 죄명이 문장이 인용한 조의 **현행 제목** 낱말을 담거나 그 안에 들면 뺌(`current_name` — 「형법 제324조의 … 권리행사방해죄」 → 「강요죄」) · 「구민법·구법·개정되기 전·폐지되기 전」 서술은 `old_law` · 옛 판시(78누92 「행정질서벌은 고의·과실을 요하지 않는다」)는 ③ 연도 거름이 잡음 | A u143 · u094 B · u126 |

**잼 ㉠(같은 재료 pickle — 진짜 시트 643aef3c7d6b·b74573927e8c 의 resolved_config params 로 build_ctx · 기준 코드로 시트 행 200·441 을 바이트 그대로 재현한 뒤 새 코드로)**

| 잼 | 기준(ex-true-4) | EX1e |
|---|---|---|
| 판례 관문 앞 문항 · 시트 행(꼴별 가용) | 224 · 200(antonym 40 · neg_drop 119 · charge 134) | 첫 판 61 · 66 → **둘째 판 52 · 55(antonym 5 · neg_drop 28 · charge 22)** |
| 판례 참 문장 후보(변형 시도) | 10,431 | 첫 판 3,366 → 둘째 판 **2,317**(topic_unmatched 8,638 · old_case 7,695 · lower_court 3,112 · no_topic 2,491 · minority_opinion 1,065 · stale_citation 534 · void_article 43 — 판정 차례상 앞 이름이 먼저 셈) |
| 법령 관문 앞 문항 · 시트 행 | 1,192 · 441 | **1,161** · 441(antonym 94 → 89 · penalty_swap 71 · agent 50) |
| 생성판 풀 법령 · 판례(레코드) | 12,318 · 9,874(= 진짜 풀 산출) | **12,164** · **1,549**(첫 판 2,319) |
| 판례 변형별 어림(관문 앞 문항) | — | 연도 거름 없음 114 · 1980 97 · 주제 증거 요건 없음 73 · 둘 다 없음 131(마지막 머리 규칙 몇 줄 전 코드 — 어림) |
| 결정성 | — | 판례 두 번 — 관문 앞 문항·시트 행 sha256 같음 |

**둘째 판(data-engineer 독립 검증 뒤 — 같은 회차)**: 첫 판 판례 61 행 전수 판독에서 엄격 결함 7(11.5%) — 주제 점수가 낱말 하나·앞 두 글자로 통과(점수 1 보기 86%, 그중 주제 밖 약 7%) · 형법 제57조 ① 「일부 불산입 재량」 옛 판시(헌재 2007헌바25 위헌, 2014 개정)가 연도 하한을 지남 · 같은 판시 쌍 18~23% · 「그뿐 아니라」 머리 · 「업무상 업무상횡령죄」 · 하급심 판결요지 4% · 법령 쪽 멀쩡한 문장 뺌 15%(「청원주는」「경찰공무원이」 호 · 형법 제1조 ② 「구법」). 고침: ⓐ 주제 점수 — 앞 두 글자 맞음 폐기 · 나열 제목(쉼표·가운뎃점)은 낱말 하나, 그 밖 제목은 흔하지 않은 낱말 **모두** · 「등·등의」 흔한 낱말 · 삭제된 조는 주제 아님 ⓑ `EX_VOID_CASE_BEFORE_V1`(형법 제57조 — 2009. 6. 25. 전 선고 판례의 그 조 주제·인용 문장 제외) ⓒ 판례 문항 안 겹침 문턱 5-gram 0.5 → **0.25**(`ITEM_JACCARD_MAX_CASE` — 법령 그대로) ⓓ 머리 「그뿐·뿐만 아니라·아울러·만일 그·유추적용을」 · 문장 안 「이와 같은·상당한·달리」 ⓔ 죄명 바꾼 뒤 앞 낱말과 겹치면 뺌 ⓕ 하급심 판결요지 제외(`lower_court` — 발문이 「판례에 의함」) ⓖ 호 조각 판정: 첫 어절이 주어(…은·는, 조건 절 없는 …이·가)면 둠 · 「구법·구민법·종전 판례」는 판례 문장만, 조사 붙은 꼴도. 둘째 판도 A 결함 판례 59/59 · 법령 38/38(아래 표는 첫 판 기준 서술, 수는 둘째 판).

**판정자 A 결함 행 대조**(행 단위 — 그 보기의 원 문장이 새 규칙에서 후보가 아니거나, (다)는 네 보기의 새 주제가 하나가 아니거나, 변형이 다시 나오지 않으면 「잡힘」): 판례 **49 행 · 결함 59 → 59 잡힘(행 49/49)** · 법령 **21 행 · 결함 38 → 38 잡힘(행 21/21)**. 연도 거름을 끄면 판례 54/59(놓침 5 = ③ 의 묵시 변경). 부수 손실: 법령 A 통과 414 행 중 다시 지을 수 없는 문항 7(호 조각 5 — 국가보안법 제4조 5호 등 실제 조각 · 국회법 제96조 3호 하나는 혼자 읽힘에 가까움 · 형법 제270조 ① 2). 판례는 주제 단위가 바뀌어 모든 문항이 새로 지어짐(A 통과 141 행도 같은 보기 넷으로는 다시 안 나옴 — 시트·판정 새로).

**눈 확인**(꼴마다 해시 차례 20 · 소금 셋): 판례 — 주제 어긋남은 거의 사라짐(보기 넷이 같은 조). 발견해 고친 것: 「사기」 발문의 「횡령죄」 보기(①′) · 「…때문이다」 · 「'가'항의」 · 「甲 … 사안이다」 · 「이는 설령」 · 「그중」 · 「만약,」 · 「이상에서 살펴본 위 각 법 규정」 · 「종전 판례는」. **남은 것**(결함 아님 — 보고): 같은 조 묶음이라 **같은 판시를 다른 판결이 되풀이한 보기 둘**이 한 문항에 들어감(횡령↔배임 정의 문장 둘이 모두 거짓 · 1인 회사 업무상횡령 둘) — 문항 안 겹침 문턱(5-gram Jaccard 0.5)을 지나는 고쳐 쓴 판시 · 「해고사유 등의 서면통지」 발문에 일반 해고 판시처럼 제목 낱말 하나로 묶인 약한 주제 몇. 법령 — 참 보기 220 · 남긴 호 문장 25 모두 정의·주제어 문장으로 혼자 읽힘.

**시험**: `tests/test_trainset_exam.py` 에 EX1e 자기 시험 20(참 문장 새 이름 14 — 음성 대조 「이의신청은 …」「이 법은 …」 통과 포함 · 의견 구간 셋 꼴 · 선고 연도(단기·두 자리) · 효력 잃은 조문(제269조 ② 는 통과) · 호 조각(정의 호·목록 머리는 통과) · 옛 인용(삭제 항·없는 조·없는 호 / 있는 항·모르는 법령은 통과) · 현행 죄명 · 문장 단위 주제(항목 [3] 목록 밖 → 없음)). trainset 시험 전체 + 계약 시험(trainset) 통과. 기존 시험 「만약의 경우에 …」 통과를 지키려 머리 「만약」은 「만약,」만.

**낡음**(`pmodel status --stage` — 그림자 루트, 기준 트리 HEAD vs 이 작업 트리, 바뀐 단계·하류 18): 바뀐 것은 `trainset_exam_pool_{law,precedent,police_textbook,police_manual}` 넷 「끝남 → 낡음(코드 판 변경)」 — 의도(법령·판례 풀 규칙이 바뀜). 교재·매뉴얼 풀은 레코드 규칙이 그대로(ex-true-tb-2 상수 불변)이나 명령 단위 낡음이라 함께 낡음 — 다시 돌려도 레코드는 같고 measures 의 버림 이름 목록만 늚(실행으로 확인 안 함). 규칙판 시트 둘은 `sheet` 가 [compat] 이라 「결정 대기」 그대로 — **다시 지으려면 `--rebuild-compatible`**(옛 시트 판정으로 exam 을 돌리면 `review_mismatch`). examgen 넷·exam_gen·exam·cpt·build 상태 변화 0(examgen_law 시범은 실행 중 그대로 — 풀을 다시 지어 승인하면 그 뒤 낡음).

**config 배선 줄**(조율자 → contract-designer · 이 역할은 config·레시피를 고치지 않음): `recipes/police/config/trainset.yaml` 의 `trainset.exam` 아래 `prec_min_year: 1990  # 판례 참 문장 선고 연도 하한(EX1e — 묵시 변경·법 개정 안전판, null = 거르지 않음)` — 레시피 단계 `trainset_exam_sheet_*`·`trainset_exam_*`·`trainset_exam_pool_*`·`trainset_exam_gen_sheet_*`·`trainset_exam_gen_*` 가 같은 키를 받아야 시트·문항·풀이 같은 후보(지금은 도구 기본값 1990 이 같게 들어감 — 배선 전에도 어긋남 없음).

**v1 에서 가져온 것 / 버린 것**: §22.16 과 같음(v1 은 서술문 고르기 꼴 산출 0 — 이 회차에 더한 v1 재료 없음).

### 22.31 막힌 곳 · 선택지(EX1e — 조율자, 고르지 않음)

| # | 무엇 | 잼 | 선택지 |
|---|---|---|---|
| ① | **판례 규칙판 양이 관문 표본 크기 밑** — 꼴별 가용 antonym 5 · neg_drop 28 · charge 22(< 80, 둘째 판) → 결함 0 이어도 Wilson 상한이 5% 를 못 내려가 꼴째 채택 불가. 법령 상한 = ⌊판례 × 1.5⌋ 이라 판례 0 이면 법령도 0 | 판례 관문 앞 224 → 52 | (a) 연도 하한을 낮추거나 끔(1980 97 · 끔 114 — 묵시 변경 판례 5 건 같은 결함이 돌아옴, 변경 판례를 사람이 고른 목록으로 보충) (b) 판례 규칙판은 문항 수가 표본 이하인 꼴을 전수 판정으로 받는 관문 규칙(사람 결정 D2-0694 의 표본 80 을 「모집단 < 80 이면 전수」로) (c) 판례는 생성판(exam_gen — 풀 2,319)으로만 채우고 규칙판 판례는 접음(법령 상한의 판례 연동도 함께 풂) |
| ② | 같은 조 묶음의 겹 보기 · 형법 제355조 편중(판례 문항의 약 30%) | 둘째 판에서 문턱 0.25 로 낮춤(⒞) — 남은 쌍은 다시 재야 함 | (a) 지금대로 (b) 조마다 문항 상한 (c) 판시 쟁점 단위 열쇠 |
| ④ | 맞음 점수·연도·표의 한계 — 법 개정·위헌으로 틀어진 판시를 일반 규칙으로 못 잡음(제57조는 표로) | data-engineer: 연도·인용 거름 모두 통과한 낡은 판시 실례 | (a) 표를 사람이 키움(기출 출제 조문 위주) (b) 같은 조에 대해 뒤 판결이 「위헌결정으로 효력 상실」을 적으면 그 전 판시 제외하는 자동 규칙(구현 회차 필요) (c) 판례 규칙판은 검수 판정에 맡김 |
| ③ | `prec_min_year` 는 새 파라미터 — 계약 판(`contract_version` 5) 올림 여부 | 기본값이 있어 옛 params 로도 같은 후보 | (a) 판 5 유지(EX1b~EX1d 파라미터 추가 선례) (b) 판 6 |

### 22.32 판 N 문안 — EX2: 결함 기준 둘(정답 5% · 쉬움 20%) + 규칙판 「한 문장 안 모순 금지」(사람 결정 D2-0723 ①②, 계약 문안 2026-11-28 — 구현 회차 EX2 대기)

> **근거**: 장부 D2-0723(결함 기준 둘 · 2일 보정 뒤 재검수 · 판정 보정 먼저) · D2-0694(표본 80 · Wilson 95% 상한 5%) · D2-0707(첫 실검수 — 판정자 지식 부족은 결함 아님) · D2-0710 ②(생성판 탈락 · 생성 서버 판정 둘이 거짓 보기 94% 통과) · D2-0724~0728(첫 실험 = Gemma 재현, SFT 는 이 보정 뒤 — 이 절이 그 앞길). 생성판 판정 강화·탐지력 보정은 `docs/tools/examgen.md` **§20(EJ1)**.
> **봉인 규칙**: 이 문안을 짓는 동안 봉인 평가 몫·개발 기출 299·505 의 문항 글을 읽지 않았다. 검수 시트(법령 규칙판 `0d545fbc969f` 441 행 · 생성판 넷 281 행)는 결함 셈에 필요한 만큼 본문을 기계로 대조했고, 이 문서·`work/exam-fix/EX2-c-coverage.tsv` 에는 수·row_id·규칙 번호만 적는다.
> **수치 출처**: ㉠ = 이 회차가 판정 파일(`work/exam-rev3/{A,B}/0d545fbc969f.jsonl` · `work/exam-rev2/{A,B}/*.jsonl`)과 시트 key 를 `python -I` 로 직접 셈(일회성 스크립트 `work/exam-fix/tmp/EX2-c/`) · ㉡ = 장부·계약 원문 · [추론] = 재지 않은 어림.

#### 22.32.1 관문 — 결함 종류 둘(§22.9 ② · §22.11 파라미터 · §22.22.2 ⑦ 의 판 올림)

① **결함 코드 → 종류**(닫힌 표 `EX_DEFECT_CLASS_V1` — 계약 상수, 규칙판·생성판 공통. 코드의 뜻은 §22.9 ② (가)~(라) · examgen.md §10 ② (마)(바)(사) 가 정본):

| 코드 | 뜻(정의 자리) | 종류 |
|---|---|---|
| (가) | 정답이 원문으로 하나로 확정되지 않음 — 거짓 보기가 사실상 참·참 보기가 지금 법으로 틀림·답 둘(§22.9 ②) | **정답 결함** |
| (나) | 보기가 혼자 읽히지 않음(§22.9 ②) | 정답 결함 |
| (다) | 발문 주제와 보기가 어긋남(§22.9 ②) | 정답 결함 |
| (라) | 풀이 근거가 틀림(§22.9 ②) | 정답 결함 |
| (마) | 거짓 보기가 법적 요점이 아니라 사소한 차이 — 말투·동의어·조사·조 번호만(examgen.md §10 ②). **뜻이 같아 사실상 참이면 (가) 를 함께 적는다** 〔EX3 제안 — §22.32.9 ③ ㉰: 사실상 참이면 **(가) 만**(두 셈 이중 계상을 없앰), 조율자 확인 뒤 이 칸을 고침 · examgen.md §10 ② 판정 지시도 같은 판정으로〕 | **쉬움 결함** |
| (바) | 거짓 보기가 상식·문장 안 모순만으로 드러남(examgen.md §10 ② — 규칙판 판정자들도 같은 뜻으로 씀, D2-0710·D2-0723 ㉡) | 쉬움 결함 |
| (사) | 참 보기(교재·매뉴얼 등)가 지금 법·현행 실무와 다름(examgen.md §10 ②) | **정답 결함** |

- **(사) 를 정답 결함에 둔 까닭**(설계 범위 안의 결정 — 조율자 확인 요청, 지시서 문안은 「(마)(바)(사) 쉬움」): (사) 는 (가) 의 정의 「참 보기가 지금 법으로 틀림」의 부분이라 답이 둘(또는 없음)이 되는 결함이다. 쉬움(≤ 20%)에 두면 낡은 법을 정답으로 가르치는 문항이 표본의 20% 까지 섞여도 통과한다. ㉠ 생성판 시트 (사) 사용: A 13 행 · B 6 행(교재·매뉴얼 갈래), 규칙판 0.
- 규칙판 시트(틀 `exam_item`)의 판정 파일도 이제 일곱 코드를 받는다(지금 코드의 규칙판 parse 는 (가)~(라) 만 받아 — `examgate.DEFECTS` ㉠ — 실검수 판정 파일이 꼴 오류: B 131 행이 (바)).

② **판정 파일 줄 꼴**: 기존 닫힌 키 아홉(`row_id·solved·verdict·defects·basis·judge·model·judged_at·prompt_sha256`) + **선택 키 `defect_class`** ∈ {`""`, `"정답결함"`, `"쉬움결함"`, `"정답결함+쉬움결함"`}. 종류의 정본은 `defects` 코드(①)다 — `defect_class` 가 있으면 코드로 유도한 종류와 같아야 하고(다르면 `review_mismatch` 「<n>행: defect_class <값> ≠ 코드 <코드> 로 유도한 <종류> — 코드를 고치거나 defect_class 를 지웁니다」), 없으면 코드로 유도한다. 판정자 A(`0d545fbc969f`) 판정 파일의 `defect_class` 441 행은 모두 이 규칙과 같다 ㉠.
   - **근거 칸 `basis`**(〔EJ1-w 정정 2026-11-28 — 조율자 처분 D2-0753 계약 질문 ⑨ (b)〕): `verdict = 결함` 행은 비지 않아야 하고(빈칸 → 판정 파일 꼴 오류 — 지금 parse 의 오류 이름·글 그대로), **`verdict = 통과` 행은 빈칸 허용**. `judge`·`model` 은 모든 행 비지 않음(그대로). 까닭: 근거는 결함을 다시 보는 재료라 통과 행에는 쓸 곳이 없고, 판정자 B 생성판 판정 파일 넷의 통과 행 97 이 빈칸이다 ㉡ examgen.md §20.8 ⑨. 같은 판정을 examgen `calibrate` 의 parse 사본(`calib.parse_answer` — examgen.md §20.3 ①)도 따른다(사본 동기 시험).

③ **두 판정자 합치기 — 지금 규칙 그대로**: 행 결함은 **판정자 가운데 하나라도**(합집합 — 「엄한 쪽」, `agreed` 가 아님 ㉠ `examgate.gate`). 이제 종류마다 따로: 행의 정답 결함 = 판정자 하나라도 정답 종류 코드를 적음 · 쉬움 결함 = 하나라도 쉬움 종류 코드. 한 행이 두 셈에 다 들 수 있다.
   - 참고 ㉠: 법령 규칙판 441 행에서 판정자별 쉬움 결함 A 118 · B 131(D2-0723 의 26.1~30.2% 는 판정자별 셈) — 합집합은 ~~**153 행(34.7%)**~~ **154 행(34.9%)**(〔EX2-w 정정 — §22.32.6 7 · ㉠ EX2-w 재셈: A 118 + B 131 − 둘 다 95〕), 정답 결함 합집합 12 행.

④ **독립 풀이 불일치**(§22.9 ② 원문 「독립 풀이가 정답과 다름 = 결함」의 판 올림): 풀이 불일치만으로는 결함으로 세지 않는다 — D2-0707 처분(판정자 지식 부족은 결함 아님, 다시 보고 문항 탓일 때만 판정 코드로 적음)과 D2-0723 근거 수치(정답 결함 2.5% = 판정 코드만 셈)를 따른다. **두 판정자가 같은 오답을 고른 행도 결함으로 세지 않고 measure 로만 낸다**(설계 범위 안의 결정 — 그런 행을 정답 결함으로 세면 법령 규칙판 정답 결함 합집합이 12 → 20 행이 되어 D2-0723 근거 수치와 셈법이 갈림 · 판정자 A 는 그런 행마다 근거 칸에 「판정자 기억 부족, 문항 탓 아님」으로 다시 본 결과를 적었음 ㉠). ㉠ 법령 규칙판: 풀이 불일치 A 20 · B 50 · 같은 오답 8 행. 판정자마다 풀이 불일치 수·같은 오답 수를 measure 로 낸다 — 재검수 보고가 같은 오답 행을 따로 다시 보게 하는 재료.

⑤ **채택**(규칙판 = 변형 꼴마다 · 생성판 = 갈래(원천)마다): `행 수 ≥ sample_n` ∧ `Wilson95(정답 결함) ≤ answer` ∧ `Wilson95(쉬움 결함) ≤ easy`. ~~n = 80 이면 **정답 결함 0 · 쉬움 결함 ≤ 8** 일 때만 통과~~ 〔EX2-w — 정답 결함 셈 단위가 시트 전체로 바뀜(아래 D2-0737 반영 · §22.32.8 ①): 꼴 n = 80 이면 **쉬움 결함 ≤ 8**(9/80 = 0.2002), 정답 결함은 시트 전체 행으로 — 법령 441 행이면 ≤ 13〕 ㉠ — 결함 k 별 Wilson 상한은 `examrules.wilson_upper` 그대로.
   - **〔D2-0737 반영 — 사람 결정 2026-11-28, EJ1-w 문안〕 셈 단위**: 규칙판의 **정답 결함은 시트 전체 행으로 셈**(모든 꼴 공통 — 꼴의 정답 상한 = 시트 전체 Wilson 상한), **쉬움 결함만 꼴마다**(D2-0737 ①). 행 수 조건(`rows ≥ sample_n`)은 꼴마다 그대로. 까닭: 정답 결함의 원인이 꼴이 아니라 참 보기 고르기이고 D2-0723 근거 수치(2.5%)도 시트 전체 셈이다 — 꼴마다 n = 80 이면 결함 0 만 통과(1/80 → 6.7%)해 전 꼴 탈락 공산(㉡ D2-0736). 생성판은 시트가 갈래마다 하나라 「시트 전체 = 갈래」로 같다.
   - **이번 판 보류 꼴**(D2-0737 ②): 시트 행 < 80 인 `penalty_swap`(71)·`agent`(50)는 이번 판 관문 대상에서 뺀다 — 채택도 탈락도 아님(그 꼴 거짓을 쓰는 문항 = `review_pending`, 다음 판으로). ~~이번 판 대상 = value·antonym·neg_drop·modal.~~ 〔EX2-w — 같은 사람 규칙 「행 < 80 꼴 보류」를 EX2 건조 실행의 새 가용 문항 antonym 70 · neg_drop 78 에 적용(조율자 판정 D2-0764): 법령 보류 꼴 = agent·penalty_swap·antonym·neg_drop, **이번 판 법령 대상 = value·modal** — §22.32.8 ②〕
   - **설정 키**(값의 정본 = `config/trainset.yaml` — ~~지금은 주석 제안, EX2 병합 뒤 실키~~ 〔EX2-w 실키 — §22.32.8 ⑨〕): `trainset.exam_gate.answer_defect_unit`(`sheet`) · `easy_defect_unit`(`shape`) · `shapes_deferred`(뺄 꼴 목록) — 규칙판 문항 run 만 읽음(파라미터 `review_answer_defect_unit`·`review_easy_defect_unit`·`review_shapes_deferred` — EX2 구현 기록, 병합 뒤 §22.32.6).

⑥ **설정 꼴**: `trainset.exam_gate.max_upper_95: {answer: 0.05, easy: 0.20}`(값 = D2-0723 ① — 사람 값). 열쇠는 `answer`·`easy` 둘만(빠지거나 다른 열쇠 → `param_invalid`), 값 0~1.
   - **옛 스칼라 호환(닫힌 규칙)**: 스칼라 x 를 받으면 `{answer: x, easy: x}` 로 읽는다. 언제나 지금 기준보다 엄하거나 같아(느슨해지는 길이 없음) 위험이 없다. **추천 = 받음** — 파라미터 꼴을 넓히기만 하면 `contract_version` 5 를 그대로 둘 수 있다(판을 올리면 모든 trainset run 의 실행 열쇠가 바뀜 — §22.31 ③ (a) 선례), 옛 resolved_config 도 다시 검사된다. (대안: 거부 — 옛 스칼라가 남은 설정이 시작 전에 막혀 바로 드러나지만, 판 올림 없이는 쓸모가 같다.)
   - 파라미터 `review_max_upper`(이름 그대로 — 레시피 줄 `review_max_upper: trainset.exam_gate.max_upper_95` 그대로): `float | {answer: float, easy: float}`. `exam`·`exam_gen` 만 읽고 `sheet` 는 안 읽음.
   - **생성판 기준 키를 따로 두지 않는다**: `exam_gen_gate` 는 지금처럼 판정 파일만, 기준은 `exam_gate.max_upper_95` 그대로(D2-0694 「규칙판·생성 몫 모두」 · D2-0723 「규칙판·생성판 공통」 — 같은 값 한 곳). 결함 코드 표도 ① 하나.

⑦ **measures**(옛 칸 `defects`·`upper_95` 는 이 칸으로 바뀜 — measure 는 산출 정체성 밖): `trainset.exam.review.by_kind.<꼴>` · `trainset.exam_gen.review.by_kind.<갈래>` = `{rows, answer, easy, upper_answer, upper_easy, adopted, failed_on[]}`(`failed_on` ∈ `rows`·`answer`·`easy`) · `trainset.exam.review.solve_mismatch{<판정자>: n, same_wrong: n}` · `trainset.exam.review.class_table`(`EX_DEFECT_CLASS_V1` 판 이름). 〔EX2-w — 구현과 맞춤, 칸 목록의 정본 = `tools/trainset/tool.toml` `[measures]` 의 `trainset.exam.review` 줄: `by_kind.<꼴>` 에 `deferred`·`why` 더함 · 덩이 머리에 `sheet_total{rows, answer, easy, upper_answer, upper_easy}`·`answer_unit`·`easy_unit`·`deferred[]` · 상한 칸은 소수 여섯 자리 반올림 — §22.32.8 ①②⑧〕

⑧ **오류·버림 글**: `review_failed`(기존 이름) 회복 글 → 「변형 꼴 <꼴> 이 검수 기준을 넘지 못해 그 꼴의 거짓 보기를 쓰는 문항을 뺐습니다 — 정답 결함 <a>/<n>(95% 상한 <ua>, 기준 ≤ <A>) · 쉬움 결함 <e>/<n>(상한 <ue>, 기준 ≤ <E>) · 표본 <n>/<sample_n>(사람 결정 D2-0694 · D2-0723). 쉬움 결함이면 규칙 판을 고쳐(§22.32.2) 새 시트로 다시 판정합니다」. `review_mismatch`(기존 이름) 새 경우 둘: 코드가 ① 표 밖 · `defect_class` 가 코드와 어긋남. 새 오류 이름 없음.

⑨ **설정 키 선언 시험(cf1)**: `trainset` 덩이가 통째로 선언 키(`NEW_KEYS_SINCE_BASE` 의 `"trainset"`)라 `max_upper_95` 를 스칼라 → 짝으로 바꿔도 **줄을 더하지 않는다**(덩이 안 값 변경은 통과 ㉠ `test_p1_close_te.py`). 실키 전환은 **도구가 짝을 받는 코드가 병합된 뒤**(지금 pydantic 은 `float` 라 먼저 바꾸면 문항 run 이 시작 전 `param_invalid`) — 그때까지 `config/trainset.yaml` 에는 주석 제안만 둔다. 〔EX2-w — EX2 병합(dca0305) 뒤 실키로 바꿈, §22.32.8 ⑨〕

#### 22.32.2 규칙판 「한 문장 안 모순 금지」 — 다섯 꼴의 거짓 보기 검사(규칙 판 `ex-edit-6` · 문항 `ex-item-5`, 표 `EX_COHERE_V1`)

> 대상 = 사람 결정이 고른 다섯 꼴 `value`·`penalty_swap`·`agent`·`antonym`·`neg_drop`(법령 규칙판). `modal`(쉬움 결함 ㉠ A 2 행)·`conj`·`charge` 는 이 판에서 바꾸지 않는다. 검사는 **바꾼 뒤 문장 하나 안에서만** 본다(대조 풀·이웃을 보는 「다른 곳이 같은 말」 §22.5 ①②③ 은 그대로 — 그쪽은 정답 결함 (가) 쪽).
> **처분 셋**: 「다음 후보」 = 그 꼴의 후보 차례(해시 순)에서 다음 후보를 시도, 끝까지 없으면 그 문장에서 그 꼴 거짓을 만들지 않음 · 「보기 포기」 = 후보가 하나뿐인 꼴(짝 낱말·부정 자리가 하나) — 그 문장에서 그 꼴 거짓을 만들지 않음(문항 짓기는 다른 문장을 고름 — 지금 흐름) · 「조합 포기」 = 문항 단위 — 그 조합을 버리고 다음 조합(§22.7 문항 단위와 같음).
> 〔EX2-w 정정 — §22.32.8 ③④⑤〕 **적용 범위**: 문장 규칙(C·V·P·A·T·N)은 법령 문장(`unit_key` 있음)에만 — 판례 antonym·neg_drop 은 `ex-edit-5` 와 같은 판정 · I1 은 문항 단위라 법령·판례 모든 꼴. **한 후보에 규칙 둘 이상이 걸리면 아래 표 차례에서 처음 걸린 번호 하나**만 measure 에 셈(처분은 꼴마다 같아 결과 불변 — 예: 「정당한 사유 없이 … 없다」는 N1). C3 대조 풀은 **정규화 글**(`nz` — 바꾼 문장도 같은 정규화 뒤 대조).
> **버림 이름**: 변형 단위 = 새 이름 하나 `edit_incoherent`(규칙 번호는 measure 로) · 문항 단위 = 기존 `cue_reject`. **measure**: `trainset.exam.cohere{<꼴>: {<규칙>: n}}`(후보 단위 셈 — 「다음 후보」로 살아난 수 포함) · `trainset.exam.cohere_exhausted{<꼴>: n}`(후보가 모두 걸려 그 꼴 거짓을 못 만든 문장 수).

| 규칙 | 꼴 | 무엇을 모순으로 보나(닫힌 판정) | 처분 | ㉠ A (바) 잡음 · 부수 손실 |
|---|---|---|---|---|
| **C1** 원형 잔존 | value · penalty_swap · agent · antonym | 바꾼 자리 밖 같은 문장 글에 `from`(끝 조사 은·는·이·가·을·를 뗀 글, 두 글자 이상)이 부분 문자열로 남음 — 「출국을 허용하거나 … 출국금지기간을」 꼴 | value·penalty·agent 다음 후보 · antonym 보기 포기 | 6 · 0 |
| **C2** 새 낱말 기존재 | agent · antonym | `to`(조사 뗀 글)가 바꾼 자리 밖 같은 문장에 이미 있음 — 「법원은 … 법원에 청구」·「검사는 … 검사의 청구에 의하여 … 허가」(자기에게 청구·보고) | agent 다음 후보 · antonym 보기 포기 | 2 · 2/23 |
| **C3** 다른 호·항과 같아짐 | 다섯 모두 | §22.5 공통 조건 ①(바꾼 문장 전체가 대조 풀에 있으면 버림)의 대조 풀에 **호·목 줄과 항 단위 글**을 더함 — 바꾼 문장이 원문의 다른 호·항과 글자 그대로 같아지는 꼴(정답 결함 (가) 쪽 — 이 판에서 함께) | 다음 후보 / 보기 포기(꼴 따라) | 측정 안 함(원문 문서 필요 — 구현 회차가 잼) |
| **V1** 같은 단위 수 순서 보존 | value | 같은 문장 안 **같은 차원**(기간 = 년·개월·주·일을 일로 환산 · 사람 수 · 원 · 회 · 세 · 퍼센트)의 다른 수 r 마다 `sign(from − r) = sign(to − r)` — 같음도 관계라 깨지면 모순(「…49일부터 … 90일까지」·「1년을 초과하는 … 2년 이하인」·「3명 이상으로 구성하되 … 9명 이상 포함」) | 다음 후보 | 6/7 · 2/198 |
| **V4** 값 배율 상한 | value | `max(to/from, from/to) ≤ 4`(`EX_VALUE_RATIO_V1`) — 상식 밖 크기(「휴직 20년」·「따돌림 20명」). examgen `eg.number_scale`(10 배)보다 좁은 까닭: 규칙판은 같은 문서 값에서 골라 후보가 많음 | 다음 후보 | 1(+V1 겹침 2) · 2/198 |
| **P0** 벌칙 구 잘림 | penalty_swap | 바꾼 구 바로 앞이 「또는·이나·,」이고 그 앞 40 자 안에 형 이름(징역·금고·벌금·구류·과료) — 벌칙 구가 「…에 처한다」 앞 형 나열 전체가 아님(「6개월 이하의 징역 또는 [1년 이상 5년 이하의 징역]」). 구현은 벌칙 구를 형 나열 전체로 다시 잡을 수 있으면 다시 잡음 | 그 문장 penalty 자리 포기(다시 잡으면 다시 후보) | 6 · 0 |
| **P1** 형 겹침 | penalty_swap | 새 구의 형 이름 집합 ∩ 바꾼 자리 앞 60 자·뒤 40 자 안 형 이름 ≠ ∅ | 다음 후보 | (P0 과 같은 6) · 0 |
| **P2** 형량 등급 거리 | penalty_swap | 등급(5 사형 · 4 무기 · 3 하한 있는 유기 징역·금고 · 2 상한만 유기 징역·금고 · 1 벌금·구류·과료·자격정지만 — 구 안 가장 무거운 형) 차 ≥ 2 → 상식 밖 중형·경형(「단순 폭행에 무기」·「현주건조물 방화에 벌금」) | 다음 후보 | 25(단독 23) · 8/78 |
| **P3** 자유형 상한 배율 | penalty_swap | 두 구 모두 등급 2·3 이면 자유형 상한(개월 — 하한만 있으면 360)의 배율 ≤ 4(`EX_PENALTY_RATIO_V1`) | 다음 후보 | 4 · 12/78(문턱 3 이면 17 · 5 이면 A 1 놓침 ㉠) |
| **P4** 벌금형만 ↔ 자유형 | penalty_swap | 등급 1 ↔ 2·3 바꿈(「미성년자 위계 간음에 벌금만」) | 다음 후보 | 5(단독 1) · 2/78 |
| **A1** 수사 ↔ 재판 계열 교차 | agent | 표 `EX_AGENTS_V1` 의 「수사·재판」 무리를 **수사**(검사·검찰총장·사법경찰관·사법경찰리)·**재판**(법원·판사·지방법원판사)으로 나눠 다른 쪽으로 바꾸지 않음(「법원은 … 수사하여 송치」·「검사가 … 형의 선고를 유예」) — 표 판 올림(무리 넷) | 다음 후보 | 15(단독 11) · **10/23** |
| **A2** 위계 보존 | agent | 같은 문장에 표의 다른 기관 X 가 있으면 위계 표 `EX_AGENT_RANK_V1`(대통령 > 국무총리 > 행정안전부장관 = 관계 중앙행정기관의 장 > 경찰청장 > 시·도경찰청장 > 경찰서장 · 검찰총장 > 검사 > 사법경찰관 > 사법경찰리)에서 X 대비 순서·같음이 바뀌지 않아야 함(「대통령은 … 국무총리에게 제출」·「행정안전부장관은 시·도경찰청장의 지휘·감독을 받아」) | 다음 후보 | 3 · 1/23 |
| **A3** 소속 맥락 | agent | 새 이름이 검사·검찰총장인데 문장에 「경찰관서·경찰서·경찰청」 · 새 이름이 사법경찰관(리)인데 「검찰청」 | 다음 후보 | 1 · 0 |
| **A4** 합성 직명 | agent | 바꾼 자리 앞 어절이 기관·부서 명사(끝 글자 법원·부·청·서·처·위원회)로 끝나 직명의 일부(「관할 지방법원 판사」·「소년부 판사」) | 그 자리 포기 | 2(A1 과 겹침) · 0 |
| **T1** 반의어 조사·결합 틀 | antonym | 표 `EX_ANT_FRAME_V1`: 「포함」 ← 앞 두 어절 안이 「…에서」 · 「제외」 ← 바로 앞 어절이 「…에」(에서·에게 아님) · 「제외」 ← 같은 문장 앞쪽에 문서 명사 + 「에는」(…서·…부·…록·…표 에는) · 「금지」 ← 뒤가 「하여 주」 · 「허용」 ← 뒤가 「…을 명하」 | 보기 포기 | 17 · 2/101 |
| **N1** 짝 절 부정 남음 | neg_drop | 걷은 뒤 바꾼 자리 밖 같은 문장에 부정 표지(`EX_NEG_RE_V1` — 대조 구문 예외 그대로)가 남음(「…받지 아니하며, … 강요당한다」·「…제공할 수 없으며, … 압류할 수 있다」) | 보기 포기 | 6 · 1/56 |
| **N2** 금지·예외·한도 틀 | neg_drop | 바꾼 자리 앞에 표 `EX_PROHIBIT_FRAME_V1` 의 틀(네 묶음 — 전칭·불문: 「어떠한 경우/형태/명목/방법(에/로)도·여하를 불문하고·불문하고·직접적이든 간접적이든」 · 예외·선행: 「제외하고(는)·외에는·(이/가) 아니면·기 전에는·하기 전에」 · 한도·경과: 「초과하는/초과하여·넘을·미만인·지나면·경과하면」 · 행위 평가: 「남용하여·불법·부당하게·허위·정당한 사유 없이·규정되지·방법 외의·이탈」) — 금지문에서만 말이 되는 틀 + 허용 | 보기 포기 | 24(단독 21) · 2/56 |
| **I1** 거짓 셋 같은 바꿈 | 문항(다섯 + 그 밖) | 긍정 발문(거짓 셋)에서 거짓 셋이 **같은 꼴이고 바꾼 글(조사 뗀 `to`)이 모두 같음** — 「거짓 셋이 모두 3개월, 참만 1개월」 꼴의 정답 노출(§22.7 문항 단위 ⑥으로 더함) | 조합 포기(`cue_reject`) | B [단서] 9 행 · 0 |

- 표의 낱말 목록·문턱(4)은 **계약 상수**(설정에 두지 않음 — D2-0049). 구현 회차가 실데이터 건조 실행 눈 확인으로 다듬을 수 있으나, 다듬은 결과의 A (바) 잡음 수·부수 손실을 이 표와 같은 꼴로 기록한다(§22.32.4 ③).
- **잡지 못하는 것**(규칙 밖 — 검수가 판정): ㉠ A (바) 127 보기 가운데 17 — antonym 11(「추천하는 사람을 제외하여 구성」·「기밀 분야를 포함하고 외국인 임용」처럼 뜻·상식으로만 드러남) · neg_drop 6(「복무이탈일수를 복무기간에 산입한다」 꼴 — 영역 상식).

#### 22.32.3 어림 — 규칙이 잡는 수 · 부수 손실 · 재검수 통과 가능성(㉠ — `work/exam-fix/EX2-c-coverage.tsv` 127 줄)

| 잼 | 값 |
|---|---|
| A (바) 실례 | **118 행 · 대상 보기 127**(A 판정 근거의 「(바) <보기>(<꼴>)」 표기로 대상 보기를 읽음 — 꼴: penalty_swap 34 · antonym 34 · neg_drop 33 · agent 19 · value 7) |
| 규칙이 잡는 보기 | **110 / 127(87%)** — penalty_swap 34/34 · agent 19/19 · value 7/7 · neg_drop 27/33 · antonym 23/34 |
| 대상 보기가 모두 잡히는 행 | **101 / 118(86%)** |
| 묶음별(첫 걸린 규칙) | 형량 등급 거리 23 · 금지·예외·한도 틀 21 · 반의어 조사·결합 틀 17 · 수사↔재판 계열 13 · 벌칙 구 잘림 6 · 원형 잔존 6 · 짝 절 부정 6 · 수 순서 6 · 형량 배율 4 · 위계 3 · 자기 지시 2 · 소속 1 · 벌금↔자유형 1 · 배율 1 · 규칙 밖 17 |
| 부수 손실(두 판정자 모두 통과한 행의 거짓 보기를 규칙이 버리는 몫) | value 3/198 · antonym 2/101 · neg_drop 3/56 · **penalty_swap 22/78 · agent 13/23** |
| 꼴별 합집합 쉬움 결함 행 → 규칙 뒤 남음(B 근거의 대상 보기·[단서]까지 합침) | value 21 → 2 · antonym 30 → 8 · neg_drop 38 → 9 · penalty_swap 29 → 4 · agent 31 → 2 · modal 5 → 4(바꾸지 않음) — 재검수 통과선은 꼴당 ≤ 8 |

- **어림의 한계**: 규칙을 같은 실례에서 지었으므로 표본 안 어림이다(새 표본에서는 더 낮다[추론]). 걸린 거짓 보기 자리에 새로 들어오는 후보가 다시 결함일 수 있고, 재검수 판정자가 바뀐다(A = Codex gpt-6.2-sol · B = Claude opus — 첫 검수는 opus·sonnet). neg_drop(9)·antonym(8)은 통과선에 걸쳐 있다.
- **양**: penalty_swap·agent 는 부수 손실이 커 후보가 준다. 그런데 두 꼴은 **지금도 시트 행이 80 미만**(㉠ 시트 꼴별 행 penalty_swap 71 · agent 50 — 관문 앞 문항 전체가 그만큼)이라 결함이 0 이어도 채택될 수 없다(⑤ `행 수 ≥ sample_n`). 이번 판에서 채택을 노릴 수 있는 꼴은 value·antonym·neg_drop(+ 바꾸지 않는 modal)이다 — 두 꼴의 규칙은 그 꼴을 쓰는 문항(다른 꼴과 섞인 긍정 발문)의 쉬움 결함을 줄이는 몫.

#### 22.32.4 구현 · 수용 시험 · 낡음

① **구현 회차 EX2**(tool-builder — trainset, 자기 worktree): `examrules.py`(EX_COHERE_V1 규칙 함수 — 순수 함수, 규칙 번호를 돌려줌 · 표 `EX_DEFECT_CLASS_V1`·`EX_AGENT_RANK_V1`·`EX_ANT_FRAME_V1`·`EX_PROHIBIT_FRAME_V1`·`EX_VALUE_RATIO_V1`·`EX_PENALTY_RATIO_V1` · `EX_AGENTS_V1` 무리 넷) · `exam.py`(변형 후보 고르기에 검사 · I1 을 문항 단위 고르기에) · `examgate.py`(parse 가 일곱 코드·선택 키 · 종류별 셈 · 풀이 불일치 규칙 · 채택식) · `params.py`(`review_max_upper` 꼴) · `meaning.py`·tool.toml 주석(measure 이름). 규칙 판 `ex-edit-5 → ex-edit-6` · `ex-item-4 → ex-item-5`. `contract_version` 5 그대로(§22.32.1 ⑥).
② **[compat]**: `exam_pool` 을 `[compat].commands` 에 더한다 — EX2 는 참 문장 규칙(`ex-true-5`·`ex-true-tb-2`)·풀 규칙을 바꾸지 않으므로 풀 산출 바이트가 같음(증거 = 기존 풀 fixture content_id 같음 + 끝난 풀 넷 `trainset_exam_pool_*` 의 status 「끝남(호환)」). 더하지 않으면 끝난 풀 넷이 「낡음(코드 판 변경)」 → examgen 입력까지 흔들림(EX1e 선례 §22.30 「낡음」). `exam`·`exam_gen` 은 넣지 않는다(규칙이 바뀜).
③ **수용 시험**(test-engineer — 계약 절 번호를 시험 이름에): 
   - TS-EX2-1 결함 종류 표: 일곱 코드 → 종류(①) · (사) = 정답 · 표 밖 코드 「아」 → `review_mismatch`.
   - TS-EX2-2 `defect_class`: 없음 → 코드로 유도 · 있고 같음 → 통과 · 어긋남(「바」+「정답결함」) → `review_mismatch`.
   - TS-EX2-3 채택식: 정답 0·쉬움 8 /80 → 채택 · 정답 1 → 탈락(`failed_on=[answer]`) · 쉬움 9 → 탈락(`[easy]`) · 79 행 → 탈락(`[rows]`) · 합집합(A 만 쉬움인 행도 셈) · 풀이 불일치만(두 판정자 같은 오답 포함) → 결함 아님 · measure `solve_mismatch` 셈.
   - TS-EX2-4 스칼라 호환: 0.05 → 짝 {0.05, 0.05} 와 같은 판정 · 열쇠 하나 빠짐 → `param_invalid`.
   - TS-EX2-5 규칙 양성(규칙마다 지어낸 법령꼴 문장 — 실검수 글 금지): C1·C2·V1·V4·P0~P4·A1~A4·T1·N1·N2·I1 각 하나가 `edit_incoherent`(I1 은 `cue_reject`) + measure `cohere` 셈.
   - TS-EX2-6 음성 대조(지나가야 함): 「1년 이상 10년 이하의 징역」→「1년 이상 5년 이하의 징역」(V1 통과) · 같은 무리 안 「경찰서장 → 시·도경찰청장」(위계 대상 없음) · 「…에 포함」→「…에서 제외」.
   - TS-EX2-7 **규칙 끄면 실패**: `EX_COHERE_V1` 을 빈 표로 바꾼 코드 경로(시험 전용 주입)로 TS-EX2-5 가 실패함을 보임.
   - TS-EX2-8 **골든 불변**: `modal`·`conj`·`charge` 만 쓰는 fixture 의 문항 바이트가 `ex-edit-5` 와 같음 · 풀(`exam_pool`) fixture content_id 같음 · 판정 파일 없음 → 전부 `review_pending`(옛 흐름).
   - TS-EX2-9 결정성: 같은 입력 두 번 → 시트 행·문항 sha256 같음.
④ **낡음**(`pmodel status --stage <단계>` 단계 지정만 — ㉠ 2026-11-28 기준선): 규칙판 시트 둘 `trainset_exam_sheet_{law,precedent}` 「결정 대기」 → 코드가 바뀌어도 `sheet` 가 [compat] 이라 표시는 그대로지만 **옛 시트는 새 규칙 판과 다름**(관문이 `review_mismatch`) → `pmodel run trainset_exam_sheet_law --rebuild-compatible`(EX1e 선례)로 다시 짓고 옛 시트 판 v2 는 승인하지 않음. 문항 run `trainset_exam_{law,precedent}` 은 「막힘(앞 단계)」 그대로. 풀 넷 「끝남」 → ② 를 지키면 「끝남(호환)」. 생성판 쪽은 examgen.md §20.6.
⑤ **영향받는 도구**: trainset(이 절) · examgen(§20 EJ1). spine·mix·types.toml 무변경(`exam_sft_jsonl` record 불변 — 새 칸 없음).

#### 22.32.5 막힌 곳 · 선택지(조율자 — 고르지 않음, 사람 기준에 닿는 것은 Q2 제안)

| # | 무엇 | 잼 ㉠ | 선택지 |
|---|---|---|---|
| ① | 〔처분 — 사람 결정 D2-0737 ① (가) 시트 전체 셈 · §22.32.8 ①〕 **정답 결함 기준이 꼴마다(n = 80)면 결함 0 만 통과 — 규칙판 전 꼴이 정답 기준에서 탈락할 공산이 큼** | 법령 규칙판 꼴별 정답 결함 합집합: value 3 · modal 3 · antonym 4 · agent 1 · neg_drop 1 · penalty_swap 0(행 71 이라 어차피 미달). 정답 결함 참 비율이 D2-0723 근거값 2.7% 라면 꼴 하나가 0/80 일 확률 ≈ 11%[추론 — 0.973^80]. EX2 는 쉬움 결함을 고치는 회차라 정답 결함은 크게 줄지 않음 | (가) **정답 결함은 원천 시트 전체(꼴을 합침)로 셈, 쉬움 결함은 꼴마다** — 441 행이면 정답 결함 ≤ 13(2.9%)에서 통과, 지금 12 행(Wilson 4.7%) 통과선 안. 까닭: 정답 결함의 원인은 꼴이 아니라 참 보기 선별·문항 짜기(D2-0707 ㉡)라 꼴을 가로지르고, D2-0723 근거 수치 2.5% 도 시트 전체 셈 — **추천** (나) 꼴마다 그대로(지금 계약) — 규칙판은 사실상 접히고 D2-0723 ② 대안 (나)/(다)로 감 (다) 꼴마다 표본을 160 으로(정답 ≤ 2) — 재검수 행이 두 배라 2일 안 불가. **사람 기준(판정 단위)이라 Q2 등록 요청**(open.md 는 이 회차가 고치지 않음 — 문안은 보고에) |
| ② | 〔처분 — D2-0737 ④ (가) 정답〕 (사) 의 종류 | ①의 표 | (가) 정답(이 문안 — 추천) (나) 쉬움(지시서 문안) — 조율자 확인 |
| ③ | 〔처분 — D2-0737 ② 보류(채택도 탈락도 아님) · §22.32.8 ②〕 penalty_swap·agent 는 시트 행 < 80 이라 채택 불가 | 71 · 50 | (가) 이번 판은 두 꼴의 문항을 다른 꼴 채택분에 섞지 않음(지금 규칙 — 탈락 꼴 거짓을 쓰는 문항은 빠짐) (나) §22.31 ① (b) 「모집단 < 80 이면 전수 판정」(사람 기준 — Q2) |

#### 22.32.6 구현 기록 — EX2(2026-11-28, tool-builder — 사람 결정 D2-0723 · D2-0737, 규칙 판 ex-edit-6 · ex-item-5, 계약 판 5 그대로)

> **수치 출처**: ㉠ = 이 회차가 `python -I` 로 직접 셈(일회성 하네스 — 세션 scratchpad, 저장소 밖: 판정 파일 `work/exam-rev3/{A,B}/0d545fbc969f.jsonl` · 옛 시트 key · `work/exam-fix/EX2-c-coverage.tsv` 를 읽기만). 검수 시트 글은 시험·이 문서에 옮기지 않았다(수·row_id·규칙 번호만).

**바뀐 곳**
- `examrules.py` — 판 `ex-edit-6`·`ex-item-5` · `EX_DEFECT_CLASS_V1`(+ `CLASS_ANSWER`·`CLASS_EASY`·`DEFECT_CLASS_VALUES`·`defect_class_of` — examgen calibrate 사본과 같은 판정) · `EX_AGENTS_V1` 무리 넷(investigation·court 나눔) + 후보 범위 `AGENT_SCOPES`(수사·재판은 한 범위로 찾고 교차는 A1 이 거름 — 걸린 수가 measure 에 남고, 표를 비우면 ex-edit-5 와 같은 후보) · 규칙 표 `EX_COHERE_V1`(규칙 번호 → 꼴·판정 함수 `coh_c1`~`coh_n2`·단계 cand/site/item) · `cohere_rule(e, o, text, ec, stage)`(처음 걸린 규칙 번호 — 표 차례) · `item_cohere_reason(stem, edits)`(I1) · 보조 표 `EX_AGENT_RANK_V1`·`EX_AGENT_HOME_V1`·`EX_AGENT_ORG_END_V1`·`EX_ANT_FRAME_V1`·`EX_PROHIBIT_FRAME_V1`·`EX_DIMENSIONS_V1`·`EX_VALUE_RATIO_V1`(4)·`EX_PENALTY_RATIO_V1`(4)·`EX_END_PARTICLES_V1` · `unit_lines`(C3 대조 풀) · `penalty_cut`·`penalty_full`(P0 판정·다시 잡기). 다섯 변형 함수(`edit_value`·`edit_agent`·`edit_antonym`·`edit_neg_drop`·`edit_penalty`)가 후보 차례 안에서 `cohere_rule` 을 불러 걸리면 다음 후보(값·주체·벌칙) · 후보 하나뿐인 꼴(반의어·부정)은 보기 포기 · A4 는 그 자리 포기 · P0 은 형 나열 전체로 다시 잡고 못 잡으면 그 문장 벌칙 자리 포기 — 모두 걸리면 버림 이름 `edit_incoherent`(다섯 꼴의 `EDIT_DROPS` 에만). `sentence_edits(..., cohere=)` 가 꼴 → 규칙 → 걸린 후보 수를 셈. `EditCtx.unit_pool`(C3).
- `exam.py` — `law_material` 이 `unit_pool` 을 채움 · `build` 가 `cohere`·`cohere_exhausted` 를 모음 · `_Assembler.finish` 에 I1(조합 포기) · measures `trainset.exam.cohere`·`trainset.exam.cohere_exhausted`.
- `examgate.py` — `DEFECTS` = 일곱 코드 · `parse`(이름·시그니처 그대로): 선택 키 `defect_class`(코드로 유도한 종류와 같아야 함) · **근거(basis)는 결함 행만 필수 · 통과 행 빈칸 허용**(조율자 처분 — EJ1 계약 질문 4) · `gate(..., answer_unit, easy_unit, deferred)`(키워드 인자 더함) → `tally`(종류별 셈 · 채택식 · 보류 꼴) · `limits_of`(스칼라 x → {x, x}) · `row_classes`(합집합) · `solve_mismatch`(measure 만) · `failed_message`(⑧ 회복 글 — `by_kind.<꼴>.why`).
- `params.py` — `ExamUpper{answer, easy}` · `review_max_upper: float | ExamUpper`(exam·exam_gen — 열쇠 빠짐·덧붙음 → param_invalid) · exam 만: `review_answer_defect_unit`(기본 sheet) · `review_easy_defect_unit`(기본 shape) · `review_shapes_deferred`(기본 [agent, penalty_swap]) — 기본값 = D2-0737 ①②. `examcmd.gate_units` 가 관문에 넘김.
- `tool.toml` — `[parameters]` 재생성(`toolspec --write`, `--check` 통과) · measures 줄(review·rule_version·cohere 둘·exam_gen.review) · `[compat].commands += exam_pool`(주석에 증거) · `meaning.py` 사본 동기.

**계약과 다른 곳**(설계자 정정 대상 — 계약 본문은 이 회차가 고치지 않음)
1. **셈 단위**(D2-0737 ① — 계약 문안 ⑤ 「꼴마다」보다 뒤): 정답 결함 = 시트 전체 행(`answer_unit = sheet`), 쉬움 결함 = 꼴마다(`easy_unit = shape`). 꼴의 `upper_answer` 는 시트 전체 상한을 그대로 적고 `sheet_total` 에 전체 셈. 행 수 조건(`rows ≥ sample_n`)은 꼴마다 그대로.
2. **이번 판 보류 꼴**(D2-0737 ②): `review_shapes_deferred` — 보류 꼴은 채택도 탈락도 아님(그 꼴 거짓을 쓰는 문항 = `review_pending`, `by_kind.<꼴>.deferred = true`). 셈은 그대로 적음. config 키 제안: `trainset.exam_gate.answer_defect_unit: sheet` · `easy_defect_unit: shape` · `shapes_deferred: [agent, penalty_swap]`(배선은 설계자 — 지금은 파라미터 기본값).
3. **근거 빈칸**: 통과 행은 basis 빈칸 허용(계약 ② 는 닫힌 키 아홉의 값 조건을 적지 않았고 지금 코드는 셋 모두 필수였음). examgen `calib.parse_answer` 사본도 같은 판정으로 맞춰야 함(EJ1 가지는 아직 basis 필수 — 병합 때 동기).
4. **measure 이름**: 계약 ⑦·§22.32.2 그대로(`trainset.exam.cohere{꼴:{규칙:n}}`·`cohere_exhausted`) — 지시서의 `trainset.exam_cohere_rejected{규칙}` 꼴은 쓰지 않음. 문장 규칙 칸은 법령 run 의 다섯 꼴만(판례 run·modal·charge 는 I1 칸만 — 재지 않은 칸을 0 으로 두지 않음), `cohere_exhausted` 는 판례 run 에서 null.
5. **대상**: 문장 규칙(C·V·P·A·T·N)은 계약 표 머리 「(법령 규칙판)」대로 법령 문장(`unit_key` 있음)만 — 판례 antonym·neg_drop 은 ex-edit-5 와 같은 판정. I1 은 문항 단위라 법령·판례 모든 꼴.
6. **다듬은 판정**(§22.32.2 「구현 회차가 다듬을 수 있음」 — 다듬은 뒤 수는 아래 대조): T1 「포함 ← 앞 두 어절 안이 …에서」를 「…에서」 어절 뒤 어절 ≤ 2 로 읽음(설계자 어림 판정과 같은 창 — 「명부에서 그 사람을 [포함]」) · A2 는 가운뎃점 두 꼴(「시·도」·「시ㆍ도」)을 같게 봄 · A4 의 「…서·…부」 끝에서 이음말·조사 끝(「따라서」·「법정에서」·「일부」·「여부」 등)은 뺌 · C1·C2 끝 조사 목록·두 글자 문턱과 V1 차원 표는 examgen `eg.repeat_word`·`eg.number_order` 사본과 같은 값.
7. **판정자 합집합 쉬움 결함 수**: ㉠ **154 행**(A 118 + B 131 − 둘 다 95) — §22.32.1 ③ 의 「153 행」과 1 행 다름(같은 파일을 두 셈으로 확인). 판정은 바뀌지 않음.

**새 관문 실측 ㉠**(판정 파일 둘 합침 882 줄 — 꼴 문제 0 · 판정자 2 · 모델 다름. 옛 시트라 실제 run 은 규칙 판 대조로 `review_mismatch` — 셈만 `tally` 로)

| 꼴 | 행 | 정답 결함 | 쉬움 결함 | 상한(정답 — 시트 전체) | 상한(쉬움 — 꼴) | 판정(D2-0737 기본값) |
|---|---|---|---|---|---|---|
| 시트 전체 | 441 | **12** | 154 | **0.0470**(≤ 0.05 통과) | — | — |
| value | 80 | 3 | 21 | 0.0470 | 0.3682 | 탈락 [easy] |
| modal | 80 | 3 | 5 | 0.0470 | 0.1381 | **채택** |
| antonym | 80 | 4 | 30 | 0.0470 | 0.4845 | 탈락 [easy] |
| neg_drop | 80 | 1 | 38 | 0.0470 | 0.5830 | 탈락 [easy] |
| agent | 50 | 1 | 31 | 0.0470 | 0.7414 | 보류(셈: rows·easy 미달) |
| penalty_swap | 71 | 0 | 29 | 0.0470 | 0.5246 | 보류(셈: rows·easy 미달) |

- 설계자 어림 대조: 정답 결함 12 행·상한 4.7% 통과 = 같음 · 꼴별 정답 결함(value 3 · modal 3 · antonym 4 · agent 1 · neg_drop 1 · penalty_swap 0) = §22.32.5 ① 과 같음 · 풀이 불일치 A 20 · B 50 · 같은 오답 8 = §22.32.1 ④ 와 같음. 꼴마다 정답 결함으로 세면(옛 계약) 여섯 꼴 모두 [answer] 탈락 · 옛 스칼라 0.05 도 같은 판정(시험 `test_scalar_limit_reads_as_pair`).

**규칙 적용 어림 대조 ㉠**(옛 시트 거짓 보기에 새 `EX_COHERE_V1` — C3 은 원문 문서가 없어 빼고 셈, 설계자 어림과 같은 조건)
- A (바) 대상 보기 **110 / 127** 잡음(penalty_swap 34/34 · agent 19/19 · value 7/7 · neg_drop 27/33 · antonym 23/34) · 대상 보기가 모두 잡히는 행 **101 / 118** — §22.32.3 과 같음, 보기 단위로 설계자 판정과 127/127 일치(둘 다 잡음 110 · 둘 다 놓침 17).
- 첫 걸린 규칙(표 차례): P2 23 · N2 21 · T1 17 · C1 10 · A1 10 · P0 6 · N1 6 · P3 4 · V1 3 · A2 3 · A4 2 · C2 2 · A3 1 · V4 1 · P4 1 · 규칙 밖 17(설계자 표와 묶음 차례가 달라 C1·A1·V1 칸 수만 다름 — 합은 같음).
- 부수 손실(두 판정자 통과 행 거짓 보기): value 3/198 · antonym 2/101 · neg_drop 3/56 · penalty_swap 22/78 · agent 13/23 — §22.32.3 과 같음.
- I1: 옛 시트 10 행(value 3 · antonym 6 · neg_drop 1)이 걸림 — 그 가운데 B 근거가 「[단서]」인 행 9(계약 「B [단서] 9 행」과 같음).

**건조 실행 ㉠**(옛 시트 run 의 resolved_config 로 관문 앞 문항을 다시 지음 — 모델 호출 0, 산출 쓰기 없음. 옛 코드 하네스는 옛 시트 rows 를 바이트 그대로 재현: sha256 9902d437…)

| 꼴 | 시트 가용(관문 앞 문항) 옛 → 새 | 문장 단위 버림 `edit_incoherent` | `cohere` 규칙별 걸린 후보 |
|---|---|---|---|
| value | 205 → **199** | 84 | C1 123 · V4 98 · V1 41 · I1 12 |
| modal | 813 → 810 | — | — |
| antonym | 89 → **70** | 43 | T1 26 · C1 17 · I1 51 |
| neg_drop | 106 → **78** | 85 | N2 59 · N1 26 · I1 2 |
| agent | 50 → 19 | 363 | A1 922 · C1 248 · C2 81 · A2 63 · A4 18 · A3 2 |
| penalty_swap | 71 → 64 | 20 | P2 230 · P3 106 · P4 108 · P1 22 · P0 1(다시 잡기 성공은 셈 밖) |

- 관문 앞 문항 1,161 → 1,090. 순차 조립(쓰임 상한·정답 순위 균형·겉 특징 균형)이라 한 꼴의 후보가 바뀌면 다른 꼴 문항도 연쇄로 바뀜 — modal 만 쓰는 문항도 옛 753 가운데 42 만 같은 글(규칙을 바꾸지 않은 꼴의 「골든 불변」은 다섯 꼴 후보가 없는 fixture 에서만 성립).
- **음성 대조**: `EX_COHERE_V1` 을 비우고(시험 주입과 같은 길) 다시 지으면 관문 앞 1,161 문항·시트 rows·key(규칙 판 칸 밖) 바이트가 옛 코드와 같음.
- I1 을 끄면 antonym 72 · neg_drop 89(I1 이 neg_drop 11 문항을 줄임).
- 결정성: 새 코드로 두 번 지으면 관문 앞 1,090 문항·시트 rows·key·`cohere` 셈이 같음.

**[compat] exam_pool 증거 ㉠**: 끝난 풀 산출을 그 resolved_config 로 새 코드에서 다시 지어 레코드 대조 — 법령 `law-exam-pool/7b37c0abc88d` 12,164 = 같음 · 판례 `precedent-exam-pool/3a83acd1f5d8` 1,549 = 같음(교재·매뉴얼 풀은 exam.py·examrules 의 바뀐 함수를 지나지 않음).

**낡음 대조 ㉠**(`pmodel status --stage` 단계 지정 — 전: HEAD 사본 · 후: 이 회차 코드): 시트 둘 `trainset_exam_sheet_{law,precedent}` 결정 대기 → 결정 대기(sheet 는 [compat] — 옛 시트는 새 규칙 판과 달라 `--rebuild-compatible` 로 다시 지음) · 문항 `trainset_exam_{law,precedent}` 막힘 → 막힘 · 풀 넷 끝남 → 끝남(run 이유 「끝남(호환 — 계약 판 5 산출물, 지금 판 5 와 같은 출력 규칙)」) · 생성판 시트·문항(법령·판례) 막힘 → 막힘.

**시험자용(test-engineer)**: 규칙 표 `examrules.EX_COHERE_V1`(비우면 규칙 끔 — TS-EX2-7 주입 자리) · `examrules.cohere_rule`·`item_cohere_reason`·`coh_*` · `examgate.tally`·`limits_of`·`row_classes`·`solve_mismatch`·`parse` · `params.ExamUpper` · 자기 시험 `tools/trainset/tests/test_trainset_ex2.py`(관문 셈 둘·꼴·규칙 V1·P2·A1·T1·N2 양성·V1 음성·I1) · 기존 `test_trainset_exam.py::test_antonym_particle_follows_batchim` 은 둘째 문장이 T1 에 걸려 규칙 표를 비우고 조사만 봄.

#### 22.32.7 막힌 곳 · 선택지(EX2 — 조율자, 고르지 않음)

| # | 무엇 | 잼 ㉠ | 선택지 |
|---|---|---|---|
| ① | 〔처분 — (a) 보류 꼴에 더함: D2-0737 ② 의 「행 < 80 꼴 보류」 적용, 조율자 판정 D2-0764 · 실키 §22.32.8 ⑨〕 **새 규칙 뒤 antonym·neg_drop 시트 가용 문항이 80 미만** — D2-0737 ② 가 고른 이번 판 대상 셋 가운데 value(+ modal)만 표본 80 을 채움. 재검수에서 쉬움 결함이 0 이어도 antonym·neg_drop 은 `rows` 로 탈락 | antonym 89 → 70 · neg_drop 106 → 78(I1 을 끄면 72 · 89) | (a) 그대로 — 이번 판 채택 후보는 value·modal, antonym·neg_drop 은 보류 꼴에 더함(사람 값 `shapes_deferred`) (b) 공급을 늘림 — 법령 문항 짓기 창·거짓 후보 수(설계 범위) 또는 I1 범위(계약)를 고쳐 다시 건조 실행 (c) §22.31 ① (b) 「모집단 < 80 이면 전수 판정」(사람 기준 — Q2) |
| ② | 〔해소 — examgen `calib.parse_answer` 가 통과 행 basis 빈칸 허용(㉠ EX2-w grep `tools/examgen/src/pmodel_examgen/calib.py` 의 `need`)〕 examgen 사본 동기 | `calib.parse_answer` 가 아직 통과 행 basis 필수 · `EX_DEFECT_CLASS_V1` 같음 | 병합 때 examgen 사본을 이 판정(통과 행 빈칸 허용)으로 — 사본 동기 시험 |
| ③ | 참 문장이 괄호 안에서 잘린 꼴(「…(… 법인은 제외[하지 아니한다 → 한다]. 이하 같다)」)이 옛·새 산출 모두에 남음 | 건조 실행 neg_drop 거짓 보기 눈 확인에서 옛 1 · 새 1 | 참 문장 규칙(ex-true) 쪽 결함 — data-engineer 전수 셈 뒤 다음 보정 회차(이 회차는 참 문장 규칙을 바꾸지 않음 — 풀 [compat] 유지) |

#### 22.32.8 계약 정정 — EX2 구현 반영 · N1/N2 차례 · 실키(2026-11-28, contract-designer EX2-w — 사람 결정 D2-0737 · 조율자 판정 D2-0764, 도구 코드 무변경)

> **수치 출처**: ㉠ = 이 회차가 직접 셈(판정 파일 `work/exam-rev3/{A,B}/0d545fbc969f.jsonl` 의 코드 칸만 · 시트 `643aef3c7d6b` measures — 글 읽지 않음) · ㉡ = §22.32.6 구현 기록·장부 원문. 아래가 §22.32.1~5 의 취소선 자리의 정본이다.

① **정답 결함 셈 단위 = 시트 전체**(D2-0737 ① — §22.32.1 ⑤ 「꼴마다」를 대체): 규칙판 문항 run 은 정답 결함을 시트 전체 행으로 세고(`answer_unit = sheet`), 쉬움 결함만 꼴마다(`easy_unit = shape`). 꼴의 `by_kind.<꼴>.upper_answer` 칸에는 **시트 전체 상한을 그대로** 적고, 전체 셈은 `sheet_total{rows, answer, easy, upper_answer, upper_easy}` 에 둔다. 행 수 조건(`rows ≥ sample_n`)은 꼴마다 그대로. 생성판(exam_gen)은 시트가 갈래마다 하나라 「시트 전체 = 갈래」로 같고 셈 단위 파라미터를 받지 않는다(규칙판 `exam` 전용 — 주면 `param_invalid`). 실측 ㉡: 옛 시트 정답 결함 12/441 → 상한 0.0470(≤ 0.05).
② **보류 꼴**(D2-0737 ② — 「행 < 80 꼴」): 보류 꼴은 **채택도 탈락도 아님** — 셈은 그대로 적되 `by_kind.<꼴>.deferred = true`, 그 꼴 거짓을 쓰는 문항 = `review_pending`(다음 판으로), 덩이 머리 `deferred[]`. 보류 꼴의 시트 행도 판정 파일이 덮어야 하고 **시트 전체 정답 결함 셈에 든다**(①). 법령 보류 꼴 = agent · penalty_swap(옛 시트 행 50·71 — D2-0737 ②) + **antonym · neg_drop**(EX2 건조 실행 새 가용 문항 70·78 ㉡ — 같은 사람 규칙의 적용, 조율자 판정 D2-0764) → **이번 판 법령 대상 = value · modal**. 판례는 EX1e 뒤 규칙판 문항 52 · 시트 55 행 ㉡ D2-0708(꼴 모두 < 80 — 옛 시트 `643aef3c7d6b` 의 antonym 40 · charge 80 · neg_drop 80 ㉠ 은 EX1e 전 판, EX2 의 I1 은 더 줄일 뿐) → 같은 규칙으로 **antonym · charge · neg_drop 모두 보류**(설계 범위 안의 적용 — 조율자 확인 요청 · 판례는 생성판으로 채운다는 처분 D2-0708 ① 과 같은 결과).
③ **근거 칸 `basis`**: 결함 행만 필수 · 통과 행 빈칸 허용(§22.32.1 ② 의 EJ1-w 정정 그대로 — 구현이 같음 · examgen `calib.parse_answer` 사본도 같은 판정 ㉠ grep).
④ **문장 규칙의 대상**: C·V·P·A·T·N 은 **법령 문장(`unit_key` 있음)에만** — 판례 antonym·neg_drop 은 `ex-edit-5` 와 같은 판정(§22.32.2 표 머리 「법령 규칙판」의 명문화). I1 은 문항 단위라 법령·판례 모든 꼴.
⑤ **규칙 번호 차례(닫힌 규칙 — 계약 질문 D2-0764 ③ 닫음)**: 한 후보에 규칙이 둘 이상 걸리면 **`EX_COHERE_V1` 표 차례(C1 · C2 · C3 · V1 · V4 · P0 · P1 · P2 · P3 · P4 · A1 · A2 · A3 · A4 · T1 · N1 · N2 · I1)에서 처음 걸린 번호 하나**를 돌려주고 measure `cohere{꼴:{규칙}}` 에도 그 번호만 센다. 예: 「정당한 사유 없이 … 없다」에서 「없다」를 걷으면 N1(짝 절 부정 「없」 남음)·N2(틀 「정당한 사유 없이」) 둘 다 걸리나 **N1**. 까닭: 처분이 둘 다 「보기 포기」라 산출은 번호와 무관하고, 번호는 측정 칸의 뜻만 정함 — 표 차례를 바꾸면 규칙 판·measure 재기준선이 필요하나 얻는 것이 없음(설계 범위 안의 결정). 수용 시험은 이 문항에서 N1 만 받는 것이 계약(지금 시험의 「둘 다 받음」은 이 정정 전 임시 — test-engineer 가 좁힘).
⑥ **C3 대조 풀 `EditCtx.unit_pool` = 정규화 글**: 조 본문의 호·목 줄과 항 단위 글을 줄 머리 표지를 떼고 `nz`(규칙판 정규화 — §22.5 대조 풀과 같은 함수)로 바꾼 집합(`unit_lines`). 판정 = `nz(바꾼 문장) ∈ unit_pool`. 원글을 넣으면 못 잡는다(D2-0764 ② — 시험 두 벌이 같은 자리에서 걸린 까닭).
⑦ **다듬은 판정**(§22.32.2 「구현 회차가 다듬을 수 있음」의 기록 — 표 문구를 이 뜻으로 읽음): T1 「포함 ← 앞 두 어절 안이 …에서」 = 「…에서」 어절 뒤 어절 수 ≤ 2 · A2 위계 대조에서 가운뎃점 두 꼴(「시·도」·「시ㆍ도」)은 같은 이름 · A4 끝 글자 「…서·…부」 가운데 이음말·조사 끝(「따라서」·「법정에서」·「일부」·「여부」 등)은 기관 명사가 아님 · C1·C2 끝 조사 목록·두 글자 문턱과 V1 차원 표 = examgen `eg.repeat_word`·`eg.number_order` 사본과 같은 값.
⑧ **상한 반올림**: `upper_answer`·`upper_easy`(시트·꼴 모두)는 **Wilson 95% 상한을 소수 여섯 자리로 반올림**한 값이고, 채택 비교도 그 반올림 값으로 한다 — 기존 `upper_95` 관례(`examgate`)의 명문화(D2-0764 ①). 시험은 1e-6 허용.
⑨ **실키**(`config/trainset.yaml` — 값의 정본): `trainset.exam_gate.max_upper_95: {answer: 0.05, easy: 0.20}` · `answer_defect_unit: sheet` · `easy_defect_unit: shape` · `shapes_deferred: {law: [agent, penalty_swap, antonym, neg_drop], precedent: [antonym, charge, neg_drop]}`. **보류 꼴만 원천마다 잎**(설계 범위 안의 결정 — 시트가 원천마다라 꼴별 행 수가 원천마다 다르고, 다음 판에서 한쪽만 풀 수 있게). 배선: `trainset_exam_{law,precedent}` 의 `review_answer_defect_unit`·`review_easy_defect_unit`·`review_shapes_deferred` ← 위 키(`shapes_deferred.<원천>`) · 생성판 `trainset_exam_gen_<원천>` 은 `review_max_upper` 짝만. cf1: `trainset` 덩이 선언 안이라 선언 줄 추가 없음, 읽는 키 목록(`READ_NEW_KEYS`)에 셋 더함. 도구 pydantic 직접 검증 ㉠ — `ExamParams`·`ExamGenParams` 가 새 값을 받음.
⑩ **쉬움 결함 합집합 = 154 행(34.9%)** ㉠(A 118 + B 131 − 둘 다 95 — §22.32.6 7 과 같음). 판정은 바뀌지 않음.

**낡음**(㉠ `pmodel status --stage` 단계 지정 아홉 — 전: 편집 전 작업 트리 · 후: 이 회차): `trainset_exam_sheet_{law,precedent}` 결정 대기 → 결정 대기 · `trainset_exam_{law,precedent}` 막힘 → 막힘 · `trainset_exam_gen_sheet_law`·`trainset_exam_gen_{law,precedent,police_textbook,police_manual}` 막힘 → 막힘 — `--json` 출력 아홉 모두 바이트 같음(새 키를 읽는 run 이 모두 앞 단계 승인 대기라 계획이 서지 않음).

**재생성 · 재검수 길**(조율자 — 명령은 사람·조율자가 냄):
- 옛 시트 `0d545fbc969f`(@v2)는 규칙 판 `ex-edit-5`·`ex-item-4` 라 새 문항 run 에 주면 `review_mismatch` → **다시 지음**: `pmodel run trainset_exam_sheet_law --rebuild-compatible`(sheet 가 `[compat]` 이라 이 손잡이 없이는 「끝남(호환)」으로 재사용 — spine `_already_done`) → 새 시트 판(새 content_id) 「결정 대기」. 옛 판 결정 항목은 `pmodel decide <옛 항목> --choose reject` 로 닫음(승인하지 않음). 판례 시트(`643aef3c7d6b` @v1 — EX1e 전 판, 결정 대기)도 규칙 판이 달라 쓰려면 같은 꼴로 다시 지어야 하나, 판례 꼴은 모두 보류(②)라 이번 판에는 재검수 대상이 아님 — 옛 판 결정 항목만 reject 로 닫을지 조율자가 정함.
- **판정 파일 자리**: 문항 run 은 판정 파일 **하나**(두 판정자 줄을 합친 파일 — `judge` 칸으로 판정자 구분, 판정자 ≥ 2 · 모델 서로 다름)를 받음 → `recipes/police/reviews/trainset/exam-law-<새 시트 id 앞 12>.jsonl` + sha256 을 `trainset.exam_gate.filled_path.law`·`filled_sha256.law` 에(config 주석 규약 그대로 — 판정자별 `<id>-<A|B>.jsonl` 은 examgen 보정 정답지 자리의 꼴이고 trainset 관문은 합친 파일 하나). 판정 파일 행 집합 = 새 시트 행 전부(보류 꼴 행 포함 — ②).
- **판정 보정과의 관계**: trainset 관문에는 판정 보정 입력이 **없다**(`examgen_judge_calibration` 산출은 어느 단계도 consumes 하지 않음 — examgen.md §20.3). 보정이 재는 것은 생성판의 생성 서버 판정 둘이고, 규칙판 재검수는 에이전트 판정자 A·B 다. 순서(보정 먼저 → 재판독)는 사람 결정 D2-0723 ② 의 차례일 뿐 기계 의존이 아니다.
- ~~**★ 숨은 막힘 — 법령 문항 상한이 아직 판례 문항 수에 묶여 있음**~~ 〔풂 — 다음 줄〕 **법령 문항 상한이 판례 문항 수에 묶여 있던 것**: 레시피 `trainset_exam_law` 는 `exam_case ← precedent-exam@approved` 를 받아 상한 = floor(판례 문항 × `law_per_case_max` 1.5) 를 셈(§22.20 EX1c). 판례 꼴이 모두 보류(②)면 판례 문항 = 0 → **법령 문항 상한 0** — 법령 시트가 재검수를 통과해도 법령 규칙판 문항이 나오지 않고, 그 전에 판례 문항 run 이 승인돼야 법령 run 이 서기조차 함(`@approved` 필수 참조). 조율자 처분 D2-0708 ① 「법령 상한의 판례 연동(×1.5)을 풂」이 이미 있고 D2-0709 가 「풀 재빌드 뒤 — 지금은 배선 그대로」로 미뤄 둔 상태(풀 넷은 이제 끝남). `exam_case` 는 도구의 **선택 입력**(§22.20 ⑪ — 없으면 measure `law_cap` null, 상한 없음)이라 **배선만으로 풂**: 법령 run 의 `consumes.exam_case`·`params_from_config.law_per_case_max` 두 줄을 지움(설정 키 `trainset.exam.law_per_case_max` 는 읽는 run 이 없어지므로 cf1 `READ_NEW_KEYS` 에서 빼고 값은 주석으로 남김 — 레시피 시험 `p_rule` 의 exam_case·law_per_case_max 기대와 그 음성 대조도 함께). 이 회차는 지시 범위 밖이라 하지 않았다 — 조율자가 다음 배선 회차로 넘기거나 이 회차에 더하라고 정함(추천: 재검수와 나란히 지금 — 법령 run 은 어차피 시트 승인 뒤에 섬).
- **법령 상한의 판례 연동 해제(D2-0708 ①, 2026-11-28 적용)** — 위 막힘을 같은 회차에 풂(조율자 지시): 레시피 `trainset_exam_law` 의 `consumes.exam_case`·`params_from_config.law_per_case_max` 를 지움 → 법령 문항 상한 없음(`law_cap` null) · 법령 run 이 판례 문항 승인을 기다리지 않음 · 설정 `trainset.exam.law_per_case_max` 는 읽는 run 없이 값만 남김(cf1 `READ_NEW_KEYS` 에서 뺌) · 레시피 시험 `p_rule` 은 이제 연동이 「없음」을 기대(음성 대조 = 연동을 되살린 사본).

#### 22.32.9 EX3 분석 — 판정자 둘의 서로 다른 과잉 · 판정자 지시서 정본 · 불일치 처리 규칙(2026-11-28, contract-designer — 장부 D2-0775, 도구 코드 무변경)

> **근거**: D2-0775(새 법령 시트 `cc5171e04cee` 관문 `law-exam/753e865e12ec` — 전 꼴 탈락) · D2-0769(판정자 A = Codex gpt-6.2-sol · B = Claude opus) · D2-0737(셈 단위) · D2-0707(판정자 지식 부족은 결함 아님) · examgen.md §20.10(EJ2 — 「원문과 다름 ≠ 결함」).
> **수치 출처**: ㉠ = 이 회차가 판정 합본·시트 rows/key 를 `python3 -I` 로 직접 셈(`work/exam-fix/tmp/EX3/` — 행별 라벨 `labels.tsv` 88 행, 재계산 `recalc.py`) · ㉡ = 장부·원천 원문(법령 부칙). 전체 표·행별 라벨 = `work/exam-fix/EX3-design.md`. 시트는 법령 원천(봉인·개발 기출 아님) — 이 절에는 짧은 인용·수·행 id 만.

① **분석 요지** ㉠
- 정답 결함 25 = A 단독 19 · 둘 다 3 · B 단독 3. **A 단독 19 의 유형**: 포함 논리 4(과잉) · 예외·단서 누락 5(과잉) · 다른 법과 체계 어긋남 1(과잉) · 참 보기 원문 의심 2(과잉) · **미시행 조문 2(정당 — ㉡ 부칙: 상법 제542조의15 2027-01-01 · 의료법 제34조의8 공포 후 1년)** · 가리키는 말·대상 빠짐(나) 4(정당 3 · 경계 1) · 뜻 같은 변경 1(정당). 둘 다·B 단독 6 은 모두 정당(나 1 · 「허가·동의·승낙을 받아 …하여야」 4 · 장소 규정 양태 바꿈 1).
- **과잉을 다 걷어도 정답 결함 12~13/391 → 상한 0.0529~0.0560 — 탈락**(391 행 통과선 = 11 행). 남은 정당 결함 13 가운데 9 가 규칙판으로 막을 수 있는 꼴(③ 의 R1·R2·R3).
- 쉬움 결함 63 = B 단독 41 · 둘 다 15 · A 단독 7. modal 14 = 정당 8(그 가운데 **(가)+(마) 이중 계상 5**) · **과잉 5(권리→의무 4 · 요건+의무 1 — B)** · 경계 1. value 4 는 기준 안. antonym·neg_drop 은 보류 꼴이고 정당 결함이 많음(진술 안 가치 낱말·목적 모순 — T1·N1·N2 가 문장 틀만 봐서 남음).
- 풀이 불일치 A 8 · B 0 — A 의 8 은 모두 value 꼴 거짓 보기를 참으로 고름(포함 논리와 같은 방향). 같은 문항이 두 꼴 표본에 든 45 문항에서 코드 일치 A 42 · B 45.
- **현상의 뜻**: 합집합 관문은 「한쪽이라도 표시 → 결함」이라 판정자 둘의 과잉이 **방향이 달라도 더해진다**(A 는 정답 쪽, B 는 쉬움 쪽). 판정자를 바꾸거나 결합을 느슨하게 하기 전에, 과잉의 원인이 **코드 정의의 빈틈**(포함 논리·단서·체계·「상식」의 경계를 지시서가 닫지 않음)이라 정의를 닫는 것이 먼저다.

② **대안 재계산** ㉠(정답 = 시트 391 행 · 쉬움 = 꼴 80 행 — value·modal)

| 대안 | 정답 상한 | modal 쉬움 상한 | 채택 | 사람 결정 |
|---|---|---|---|---|
| (가) 합집합 — 지금 | 0.0927 ✗ | 0.2726 ✗ | 없음 | — |
| (나) 둘 다 표시만 | 0.0223 | 0.0458 | value·modal | 필요(엄한 쪽 완화 — 정당한 단독 결함 10 을 놓침) |
| (다) 불일치 행만 셋째 판정자 | 0.053~0.056 ✗ | 0.170~0.2002 | 없음 | 필요(결합 규칙) + 도구 변경 |
| (라) 지시서 정정 + 이 시트 재판정(합집합) | ≥ 0.053 ✗ [추론] | 0.170~0.2002 | 없음 | 불필요 |
| (라′) (라) + ③ ㉰ (마) 정정 | ≥ 0.053 ✗ | ≤ 0.1216 | 없음 | 불필요 |
| **(마) ③ 규칙판 보정 R1~R3 + 새 시트 + (라′)** | **≈ 0.026** [추론 — 투영] | ≈ 0.087 | value·modal [추론] | 불필요 |

비용: 재판정 = 391 행 × 판정자 2 · 셋째 판정 = 불일치 64 행 × 1(+ 관문 결합 방식 도구 변경) · (마) = 구현 1 회 + 시트 재생성 + 391 × 2.

③ **판정자 지시서 정본**(조율자가 지시서를 쓸 때 이 문안을 그대로 옮김 — 코드·종류 표 `EX_DEFECT_CLASS_V1` 는 그대로, **정의를 닫음**. 반례는 모두 지어낸 문장)
- ㉮ **읽는 법**: 보기는 원문 본문 그대로(참)이거나 한 자리만 바꾼 것(거짓)이다. 바꾼 자리를 찾는 것이 「풀기」이고, **바꾼 자리를 아는 것은 법 지식이다**. 보기는 **법이 정한 내용(기준·주체·기한·대상·효과)을 진술**하는 것으로 읽는다 — 논리적 함의로 읽지 않는다.
- ㉯ **(가) 정답이 하나로 확정되지 않음** — 아래 셋일 때만: ① 거짓 보기가 **지금 법으로 참인 진술**(바꾼 자리가 법적 뜻을 바꾸지 않음 — 같은 기간의 다른 말, 그 조건에서 결과가 같아지는 수) ② 바꾼 보기가 **두 뜻으로 읽혀** 한 뜻으로는 참(「~의 승인을 받아 …하여야 한다」가 「승인이 있어야 한다」로도 읽힘) ③ 참 보기가 지금 법으로 틀림((사) 와 함께). 〔EX4 덧붙임 2026-11-29 — §22.32.10 ②: 「…만 …하여야 한다」 꼴(「경우에만·에만·로만·중에만·때에만」 + 할 수 있다→하여야 한다)은 ② 로 적지 않고 ㉱ ① (바) 로만 적는다 — 판 2 에서 A 는 (가)·B 는 (바) 로 갈렸음〕
  - 결함인 예(지어냄): 원문 「조합원은 이사회의 승인을 받아 장부를 열람할 수 있다」 → 「…열람하여야 한다」(두 뜻). 원문 「7일 이내」 → 「1주 이내」(같은 기간).
  - **결함 아닌 반례(지어냄)**: ⓐ 원문 「10일 이상 입원이 필요한 사람에게 지급할 수 있다」 → 「30일 이상」 — 「30일 이상이면 10일 이상이기도 하니 참」은 **포함 논리라 근거가 아님**(법이 정한 기준을 바꾼 거짓). ⓑ 참 보기 「회의 소집 통지는 회의 5일 전까지 하여야 한다」가 단서(「긴급하면 1일 전」)를 안 적음 — **단서를 안 적은 참 보기는 결함 아님**(시험 보기는 조문 요지).
- ㉰ **(마) 사소한 차이** — 거짓 보기가 **틀리긴 하나** 바꾼 자리가 법적 요점이 아님(조 번호·조사·말투). **사실상 참이면 (마) 가 아니라 (가) 만 적는다**(정답·쉬움 두 셈에 이중으로 들지 않게 — §22.32.1 ① (마) 칸 정정 제안, 조율자 확인).
  - 반례(지어냄): 「할 수 있다 ↔ 하여야 한다」(재량 ↔ 의무)·「30일 → 60일」(기준 수치)은 법적 요점 — (마) 아님.
- ㉱ **(바) 상식·문장 안 모순** — 법 지식 없이 **그 진술만 읽어** 틀렸다고 고를 수 있을 때만: ① 같은 문장 두 부분이 함께 성립할 수 없음(「허용된 구간에서는 … 하여서는 아니 된다」·「…경우에만 …하여야 한다」·「원할 경우 …하여야 한다」·「X일부터 Y일까지 N일간」 산술 불일치) ② **진술 안 낱말이 스스로 나쁨·위험을 말하는데** 결론이 허용(「부당한 영향력을 행사할 수 있다」·「흉기를 지닌 사람에게 허가한다」).
  - **결함 아닌 반례(지어냄)**: ⓐ 권리 → 의무 「신청인은 … 이의를 제기하여야 한다」 — 그 행위가 권리인지 의무인지 아는 것은 **법 지식**(「상식적으로 의무일 리 없다」는 법 상식이지 진술 안 모순이 아님). ⓑ 「원문과 다름」(EJ2 §20.10 과 같은 원칙) · 법의 취지 짐작(「징계받은 사람은 승진할 수 있다」) · 요건 + 의무(「10명 이상의 서명으로 제출하여야 한다」).
- ㉲ ~~**(나) 혼자 읽히지 않음** — 가리키는 말의 대상이 문장·발문 안에 없을 때만(「본장의 죄」·「가목 및 나목」·「이 경우」·무엇을 정하는지 빠진 「지정하지 아니하는 경우」). 반례: 「이 법」·「이 영」(발문이 법령 이름을 댐) · 용어가 어려움.~~ 〔EX4 정정 2026-11-29 — §22.32.10 ①: 지시어와 「법이 쓰는 이름」을 가르지 않아 판 2 에서 판정자 A 가 시행령·시행규칙의 「법」, 법이 정한 줄임말, 지시어 없는 기관·절차 이름까지 (나) 로 적음 — 32 행 중 과잉 20. 아래가 지시서 판 3 에 그대로 옮길 문안〕
- ㉲ **(나) 혼자 읽히지 않음** — 보기 문장에 **앞 문장·다른 항·목록을 가리키는 말이 있는데 그 대상이 그 보기·발문 어디에도 글자로 없을 때만** 적는다. 아래 넷 가운데 하나여야 하고, 근거 칸에 그 말을 인용한다.
  ① **지시어의 대상 없음** — 「이를」「그것」「이에」, 또는 「그·이·당해·같은·위」 + 이름(「그 기간」「그 금액」「당해 위원회」「같은 조」「이 경우」「본장의 죄」)이 가리키는 대상이 보기·발문 안에 없음. **문맥으로 짐작할 수 있어도 결함이다**(짐작은 면제 사유가 아님 — 판정자마다 짐작이 달라짐). 대상이 같은 보기 안에 있으면 결함 아님(「검사는 영장을 제시하고 그 사본을 교부하여야 한다」의 「그 사본」).
  ② **목록을 가리키는데 목록이 없음** — 「다음 각 호」「다음 각 기간」「다음 서류」「다음 사항」「각 목의 어느 하나」「가목 및 나목」인데 그 목록·목이 보기에 없음.
  ③ **그 조 안에서만 정한 줄임말의 대상이 둘 이상** — 「(이하 이 조에서 "위원회"라 한다)」처럼 그 조·장 안에서만 정한 줄임말을 정의 구절 없이 쓰고, 발문 법령에 같은 이름으로 불리는 서로 다른 대상이 둘 이상이라 어느 것인지에 따라 참·거짓이 갈림. 근거 칸에 그 둘을 댄다.
  ④ **무엇을 정하는지가 통째로 빠짐** — 동사의 대상(무엇을 지정·신청·제출하는지)이 문장에 없어 진술이 무엇을 정하는지 알 수 없음(「지정하지 아니하는 경우에는 …」).
  - 결함인 예(지어냄): 「위원장은 이를 지체 없이 공고하여야 한다」(① — 무엇을?) · 「그 기간은 1회에 한하여 연장할 수 있다」(① — 무슨 기간?) · 「신고인은 다음 서류를 첨부하여야 한다」(② — 목록 없음) · 위원회를 다섯 둔 법에서 「위원회는 위원장을 포함한 7명으로 구성한다」(③ — 어느 위원회?).
  - **결함 아닌 반례(지어냄)**: ⓐ **발문 법령이 정한 줄임말** — 「이 법」「이 영」, 시행령·시행규칙 보기의 「법」「영」(그 하위 법령의 정의 조항이 모법을 「법」이라 정하므로 발문이 하위 법령 이름을 대면 「법」은 그 모법), 법 전체 줄임말과 정의된 용어(「(이하 "협회"라 한다)」의 「협회」): 예 발문 「○○법 시행령」 + 「시장은 법 제12조에 따른 신고를 받으면 7일 이내에 처리하여야 한다」 · 「협회는 회원의 보수교육을 실시하여야 한다」. ⓑ **지시어 없이 쓴 기관·직·절차 이름** — 그 법에 원장이 하나뿐일 때 「원장은 이사회의 의결을 거쳐 직원을 임명한다」 · 「심사위원회는 신청을 받은 날부터 30일 이내에 결정하여야 한다」: 발문 법령에서 그 이름이 무엇을 가리키는지 아는 것은 **법 지식**이다(㉮ — 실제 경찰 기출 보기도 조문 요지라 법이 쓰는 이름·줄임말·「법 제○조」를 그대로 쓴다). 단 ③ 에 맞으면 결함. ⓒ **앞 항의 주어가 빠진 문장** — 지시어가 없고 진술이 정하는 내용(누가 무엇을 하는지)이 문장으로 읽히면 결함 아님(「출석 요구에 응하지 아니한 때에는 관할 관청은 과태료를 부과할 수 있다」). ⓓ 조문 번호 인용(「제20조제3항에 따른 서면」 — 그 조의 내용을 아는 것은 법 지식) · 용어가 어려움.
- ㉳ **(사) 지금 법과 다름** — 그 **조문 자체가 지금 효력이 없을 때만**(폐지·개정 전 글·**미시행 — 근거에 부칙 시행일**). 반례: 다른 법의 개편과 용어가 안 맞음(그 법 조문이 그대로면 참) · 판정자가 기억하는 옛 글과 다름 · 정제본이 바뀌었다는 근거 없는 의심.
- ㉴ **(다)·(라)**: (다) 발문 법령과 다른 법령의 내용. (라) 「풀이 근거가 틀림」은 판정자가 응답을 보지 않는 이 틀(rows = 발문·보기)에서는 **쓰지 않는다**(옛 지시서의 「거짓 자리가 법적 요점이 아님」은 (마) 의 뜻 — 겹침을 없앰).
- ㉵ **먼저 풀기 · 근거 칸**: 차례 그대로(먼저 풀기 → 결함 판정). 풀이가 정답과 다른 것은 결함이 아님(§22.32.1 ④ — measure `solve_mismatch` 만, 조율자의 재확인 목록). 「두 보기가 다 답이 될 수 있다」고 보면 그것이 (가) — 근거에 두 보기 글자와 ㉯ 의 어느 경우인지. **근거 칸은 표시한 보기 글자로 시작**(「C: …」) — 다음 판 꼴 귀속(④ ㉢)의 재료, 닫힌 키는 그대로.
- ㉶ **판정자 짝·차례 유지**: A = Codex gpt-6.2-sol · B = Claude opus 그대로(설계 범위 안의 결정). 까닭: 서로 다른 모델 계열이라 독립이고, 과잉 방향이 반대라 정의를 닫으면 놓침이 서로 보완됨(정당한 결함 13 가운데 A 만 찾은 것 6 · B 만 찾은 것 3). 판정자를 바꾸면 이번 유형 분석이 다음 판정에 쓰이지 않는다. 독립 판정이라 차례 효과는 없음.

④ **불일치 처리 규칙**
- ㉠ **관문 결합 = 합집합 그대로**(사람 규칙 §22.9 ② 「엄한 쪽」 — 이 회차는 바꾸지 않음). 재판정 보고는 판정자별 **단독 표시 수와 유형**(이 절 ① 의 꼴)을 따로 적는다 — 다음 지시서 정정의 재료(조율자 몫 — 도구 변경 없음).
- ㉡ **셋째 판정자를 관문에 쓰는 것(대안 (다))은 사람 결정**: 지금 관문은 합친 판정 파일의 **모든 판정자의 합집합**이라 셋째 판정자 줄을 넣으면 오히려 더 엄해진다 — 「갈린 행만 다수결」은 `examgate` 결합 방식 파라미터 신설(도구 변경)이 필요하다. 정의를 닫은 재판정 뒤에도 **한쪽 단독 표시가 탈락을 가를 때만** 아래 질문을 올린다.
- ㉢ **다음 판 계약 질문(이번 판 밖)**: 쉬움 결함을 행의 꼴이 아니라 **표시한 보기의 꼴**에 귀속(이 시트 다른 꼴 귀속 9 행 — modal 0) · 같은 문항이 두 꼴 표본에 든 중복(391 행 중 고유 346)의 셈.

⑤ **처분 추천**(조율자 — 시한 11-30 15:12Z, 남은 약 40 시간): **대안 (마)**.
1. 조율자: ③ 을 새 판정 지시서로(③ ㉰ (마) 정정 확인 포함).
2. 구현 회차 EX3-impl(trainset — 규칙 판 `ex-edit-7` · `ex-item-6`): **R1** 가리키는 말 더함(「본장·본절·본관·이 장·이 절·같은 장·가목·나목·다목·각 목」 — 자족성 거름과 같은 이름 `not_self_contained`) · **R2** 미시행 조문(**판정자 = 원천 칸**: 조문 `조문참고자료` 의 최근 신설·개정 날짜 → 같은 공포일 부칙의 시행일 문장 → 문서 `기본정보.시행일자` 뒤면 뺌 — 기준일이 실행 시각이 아니라 결정적 · `조문시행일자` 칸은 문서 시행일자 사본이라 쓰지 않음 ㉡ · 읽지 못한 부칙 꼴은 measure) 〔EX4 정정 2026-11-29 — §22.32.10 ③: ㉮ 꼬리표는 조문참고자료 「[본조신설]·[전문개정]」만이 아니라 **본문 안 꼬리표 「<개정 …>·<신설 …>」와 조문참고자료 「[개정]·[신설]」의 모든 날짜 중 가장 늦은 날** · ㉯ 부칙 **호 목록 단서**(「다만, 다음 각 호의 개정규정은 해당 각 호의 구분에 따른 날부터 시행한다」 + 「N. <조 목록>의 개정규정: <날>」)를 읽음 — 지금은 본문 날로 읽어 「시행」으로 잘못 정함 · ㉰ 기준일 = 문서 시행일자가 아니라 **`in_force_on`**(문서 거름과 같은 현행 기준일 — config 값이라 결정적, 없으면 문서 시행일자) — 구현 회차 EX4-impl〕 · **R3** 양태 바꿈 틀 셋(M1 「~의 허가·승인·동의·승낙을 받아/얻어」 + 할 수 있다→하여야 · M2 「경우에만·경우에 한하여·에 한하여·원할 경우」 + 할 수 있다→하여야 · M3 「(신청·청구·제출·신고)은 … 에게 하여야 한다」 → 할 수 있다 — `EX_COHERE_V1` 에 더함, 처분 「보기 포기」). **제약**: `exam_pool` 바이트 불변([compat] 유지 — R1·R2 는 규칙판 문항 짓기 쪽 고르기에서), `contract_version` 5 그대로. 수용 시험은 규칙마다 지어낸 양성·음성 + 규칙 끄면 실패(TS-EX2-5~7 꼴).
3. `trainset_exam_sheet_law --rebuild-compatible` → 옛 시트 항목 기각 → 판정자 A·B 새 지시서로 391(새 행 수) 행 → 합본 → 관문(합집합).
4. 기대[추론 — 이 시트 라벨 투영]: 정답 ≈ 4/391(0.026) · value 쉬움 ≈ 1/80 · modal ≈ 2/80 → value·modal 채택. 여유 = 정답 7 행 · modal 쉬움 6 행. 시간: 구현·시험 반나절 안팎 + 판정 두 벌 병렬 몇 시간[추론].
5. 다음 판(보류 꼴 antonym·neg_drop): R4 기간 합 · R6 N2 틀 확장(「있더라도 … 때까지는」·「경우에도」) · R7 N2 행위 평가 낱말 확장(「부당한·왜곡·비방·방해·고의로·흉기」) — 투영 neg_drop 쉬움 25 → 9.

⑥ **사람에게 올릴 질문 문안**(④ ㉡ 의 조건일 때만 — 조율자가 open.md 에 등록): 〔EX5 갱신 2026-11-29 — 조건이 채워짐(시트 `5aa70b2d64ec` 판 3 재판정), 이번 수치·넷째 안(판정자 교체)을 넣은 문안 = §22.32.11 ⑤ — 아래는 옛 문안〕
> 「법 문장으로 만든 기출꼴 문항을 두 검수자(서로 다른 모델)가 볼 때, 한쪽만 결함이라 한 문항을 어떻게 셀까요? (가) 지금처럼 한쪽만 표시해도 결함으로 셈 — 가장 엄하지만 한 검수자의 지나친 판정이 그대로 탈락으로 이어짐 (나) 의견이 갈린 문항만 셋째 검수자(또 다른 모델)가 다시 보고, 셋 가운데 둘 이상이 결함이라 한 것만 셈 — 갈린 문항 수십 개를 한 번 더 보는 비용 (다) 두 검수자가 모두 결함이라 한 것만 셈 — 가장 느슨해 정당한 결함을 놓침(이번 시트에서 13 가운데 10). **추천: (가) 유지** — 이번 분석에서 지나친 판정은 결함 정의의 빈틈 탓이라 정의를 닫으면 대부분 사라지고, 남는 결함은 문항 규칙 보정으로 줄일 수 있습니다. 정의를 고친 뒤에도 갈린 문항이 탈락을 가르면 그때 (나)로 바꾸는 것을 권합니다.」

⑦ **영향받는 도구**: trainset(EX3-impl — R1~R3, 규칙 판 올림) · examgen(③ ㉰ (마) 정정을 생성판 판정 지시·`calib` 판정 설명에 맞출지 조율자 확인 — 코드 표는 그대로). spine·mix·types.toml·레시피·config 무변경. 낡음: 이 절은 문서만 — 상태 변화 없음.

⑧ **구현 기록 — EX3-impl**(2026-11-28, tool-builder — 규칙 판 `ex-edit-7`·`ex-item-6`, 계약 판 5·[compat] 그대로 · 수치 ㉠ = 이 회차가 옛 시트 `cc5171e04cee` 의 resolved_config 로 관문 앞 문항을 다시 지어 셈 — 모델 호출 0, 산출 쓰기 없음): `examrules.py` — **R1** `EX_ANAPHORA_EX3`·`ex3_anaphora`(계약 낱말 + 목 표지 열넷 + 같은 뜻 「이 조」·「전항」, 문장 안 어디서든 · 「(이하 이 조에서 …)」 정의 범위와 호에 매인 목 「제N호가목부터 다목까지」·「같은 호 다목」·「제N호 각 목」은 지우고 대조) · **R2** `addenda_blocks`·`article_in_force`·`law_in_force`(조문참고자료의 「[본조신설]·[전문개정]」 가장 늦은 날짜 → 같은 공포일 부칙 덩이의 단서(그 조를 대면 그 날·범위 「부터 … 까지」 읽음) 또는 본문 시행일 → 문서 `src.시행일자` 보다 뒤면 뺌 · 「공포 후 N년 M개월 D일이 경과한 날」 = 공포일 + 기간 + 1일(㉠ 문서 5,380 개에서 문서 시행일자와 같음) · 「[제목개정]」·「이동」은 쓰지 않음 · 다른 법률 부칙 「## 부칙(정부조직법) …」의 단서는 그 법률 조라 본문 날만 쓰고 셈 · 같은 날 덩이가 여럿이면 모두 같은 쪽일 때만 정함) · **R3** `coh_m1`~`coh_m3` 를 `EX_COHERE_V1` 에 M1~M3 로(modal 만 — C3 의 꼴은 EX2 다섯 그대로, 「받아야·얻어야」는 M1 아님, 「~의」는 요구하지 않음), `edit_modal` 이 걸리면 `edit_incoherent`(modal `EDIT_DROPS` 에 더함) · 생성판 판 `GEN_ITEM_VERSION = ex-item-5`(R1·R2 를 지나지 않음 — 끝난 생성판 시트 판정 대조 유지, `examfalse.rules_of`). `exam.py` — `rule_select`(law_material 뒤 법령 run 만 — 풀 함수 그대로) · 참 문장 버림 이름 `article_not_in_force`(R1 은 `not_self_contained` 에 셈) · measure `trainset.exam.ledger.item_select{not_self_contained, article_not_in_force, articles{조 상태별 수, other_law_proviso}}`(판례 run = null) · `trainset.exam.cohere.modal{M1,M2,M3,I1}` · `cohere_exhausted.modal`. **실데이터 ㉠**: 실례 둘 — 상법 제542조의15(단서 2027-01-01 > 문서 2026-09-10)·의료법 제34조의8(공포 후 1년 = 2026-12-24 > 문서 2026-10-02) 모두 빠짐 · 출제 범위 문서 조 상태 시행 6,542·시행 전 50·꼬리표 없음 6,717·읽지 못함 30(「대통령령으로 정하는 날」·다른 법률 시행일)·갈림 0, 다른 법률 단서 293 · 뺀 문장 R1 36·R2 79 · M1 89·M2 80·M3 3(보기 포기 172). 관문 앞 문항 1,090 → 1,142 · 꼴별 가용 value 199→203·modal 810→848·agent 19→22·antonym 70→79·neg_drop 78→83·penalty_swap 64→74 · 새 시트 415 행(value·modal 80 · 보류 꼴 그대로). EX3-design 라벨의 대상 행 12(정답 9·쉬움 8 줄) 모두 그 보기(참 문장·modal 거짓)가 새 문항에서 빠짐 — 음성 대조: 옛 코드 문항에서는 17 줄 모두 남음. 결정성: 두 번 지어 시트 rows 해시 같음 · 옛 코드는 옛 시트 rows 바이트 그대로 재현 · 끝난 풀 둘(법령 12,164·판례 1,549) 다시 지어 레코드·measures 같음. **계약과 다른 곳(정정 대상)**: ⑤ 2 R1 낱말에 「이 조」·「전항」·라~하목 더함 · R2 기준일 = 문서 시행일자(계약 그대로 — `in_force_on` 2026-11-25 로 보면 시행인 조 1: 게임산업진흥법 제31조의2 2025-10-23 > 문서 2024-10-22) · 의료법 실례 날짜 2026-12-23 → 2026-12-24(기간 계산 — 판정 같음) · 생성판 문항 판 그대로.

#### 22.32.10 EX4 분석 — 「나」 정의 닫기 · R2 꼬리표 확장 · 새 시트 재판정 재계산(2026-11-29, contract-designer — 장부 D2-0783, 도구 코드 무변경)

> **근거**: D2-0783(새 시트 `2b89ba05c4ee` 415 행 재판정 — 지시서 판 2, 합집합 정답 결함 34 → 상한 0.112 탈락, A 의 「나」 32) · §22.32.9 ③(지시서 정본)·④(불일치 처리)·⑤ 2 R2 · D2-0737(셈 단위) · D2-0707.
> **수치 출처**: ㉠ = 이 회차가 판정 파일·시트 key·법령 정제 문서(`output/prep/law-clean/5d7fc3014a2d` 의 조문·부칙 문서)를 `python3 -I` 로 직접 셈(`work/exam-fix/tmp/EX4/` — 행별 라벨 `labels.tsv`, R2 셈 `r2c.py`·`r2d.py`) · ㉡ = 법령 원천 원문(부칙). 행별 표·재계산 재료 = `work/exam-fix/EX4-design.md`. 시트는 법령 원천(봉인·개발 기출 아님) — 이 절에는 짧은 인용·수·행 id 만.

① **A 의 「나」 32 행** ㉠(라벨 = 위 ③ ㉲ 새 문안 기준)

| 유형 | 행 | 정당 | 경계 | 과잉 |
|---|---|---|---|---|
| 시행령·시행규칙 보기의 「법」(정의 조항이 모법으로 정함) | 9 | 0 | 0 | 9 |
| 지시어 없는 기관·직·절차 이름·법이 정한 줄임말(원장·사무기구·신청·위원회·중앙회·연합회·대행기관·개발계획·제1평정요소·필요한 조치) | 11 | 0 | 1 | 10 |
| 앞 항 주어 생략(「소환에 응하지 아니한 때에는 …」) | 1 | 0 | 0 | 1 |
| 지시어 대상 없음(이를·그 기간·그 물건·그 금액·그 확정부분) | 5 | 5 | 0 | 0 |
| 목록 없음(다음 서류등·다음 각 기간) | 4 | 4 | 0 | 0 |
| 조 범위 줄임말의 대상 둘 이상(「이하 이 조에서 "위원회"」 — 공직선거법·형집행법) | 2 | 2 | 0 | 0 |
| **합** | **32** | **11** | **1** | **20** |

- 경계 1 = 「필요한 조치에 관한 내용·절차 등을 미리 약관에」(앞 항이 정한 조치 — 지시어는 없으나 그 법에 같은 말이 19 번) — 새 문안으로는 ⓑ(결함 아님)에 가깝다. 정당 11 가운데 1 행은 A 가 댄 사유(「증명서」 — ⓑ)가 아니라 같은 보기의 「그 확정부분」이 ① 에 맞음.
- 조율자 어림 「A 단독 「나」를 빼면 5~6」은 A 단독 정당 9 행(지시어 3 · 목록 4 · 조 범위 줄임말 2 — 행 id 는 설계 메모)까지 지운 셈이라 **닫힌 정의 어느 쪽과도 맞지 않는다**. B 는 판 2 에서 「나」 3 을 적었고 그 가운데 정당 11 에 드는 것은 2(지시어 「이를」·「그 금액」 — 셋째 「신청」은 새 문안으로 과잉).
- **정의를 통과에 맞춰 느슨하게 하지 않았다**: 지시어는 「짐작할 수 있어도 결함」으로 엄하게 닫았고(판정자마다 짐작이 달라 분산이 큼), 줄임말·이름 쪽만 「법 지식」(㉮)으로 풀었다. 이 엄한 절반 때문에 지금 시트는 통과선 위에 걸린다(⑤).

② **나머지 정답 결함 2 행과 ㉯·㉱ 겹침** ㉠㉡
- 근로기준법 제13조 참 보기(B 가·사) = **정당**: 본문 꼬리표 `<개정 2010.6.4, 2026.4.7>`, 부칙 <제21533호,2026.4.7> 단서 「제13조 … 의 개정규정은 공포 후 8개월이 경과한 날부터」 = 2026-12-08 ㉡ — R2 가 조문참고자료 「[본조신설]·[전문개정]」만 봐서 놓침(③).
- 경비업법 「근무 중에만 이를 휴대하여야 한다」(A 가 — ㉯ ②) = **분류 과잉**: 「…만 …하여야」 꼴은 ㉱ ① 이 (바) 로 정한 꼴이고 B 는 같은 꼴 둘(「사유로만 즉시항고를 하여야」·「이유로만 … 항고하여야」)을 (바) 로 적음 → ③ ㉯ 에 한 줄 덧붙여 겹침을 없앰(정답 → 쉬움, modal).
- B 가 (사) 로 적은 형사소송법 제244조의6 두 행은 **거짓 보기**의 바탕 조가 시행 전인 경우 — ㉳ 문구(「그 조문 자체가 지금 효력이 없을 때」)대로 결함으로 둔다(해설이 시행 전 글을 「원문」으로 가르침). 같은 두 행은 보기 D 의 「다음 서류등」으로 이미 ① ② 정당.

③ **R2 확장 범위**(EX4-impl — 판정자 = 원천 칸 그대로) ㉠㉡ — 출제 범위 법령 164 문서·조 13,339

| 조 상태 | 지금(EX3-impl) | ㉮ 꼬리표 넓힘 | ㉯ 호 목록 단서 | ㉮+㉯ · 문서 시행일 기준 | **㉮+㉯+㉰ · 기준일 `in_force_on` 2026-11-25** |
|---|---|---|---|---|---|
| 시행 | 6,542 | 7,181 | 6,531 | 7,168 | 7,181 |
| 시행 전(뺌) | 50 | 76 | 55 | 83 | **71** |
| 꼬리표 없음 | 6,717 | 6,043 | 6,717 | 6,043 | 6,043 |
| 읽지 못함(measure) | 30 | 38 | 36 | 44 | 44 |
| 갈림 | 0 | 1 | 0 | 1 | 0 |

- ㉮ **꼬리표**: 본문 안 꼬리표 `<개정 …>`·`<신설 …>`(metadata `amend_tags` 의 `inline_tag`)와 조문참고자료 `[개정]·[신설]` 까지, 모든 날짜 중 가장 늦은 날 → 같은 공포일 부칙(지금 규칙 그대로). 〔EX5 정정 2026-11-29 — §22.32.11 ③: 이 표의 셈은 anchor 가 조 열쇠 그대로인 꼬리표만 셌음 — 항·호에만 붙은 꼬리표(의료법 제34조 ①~④)를 놓침, R2′〕 「[제목개정]」·「이동」은 그대로 안 씀.
- ㉯ **호 목록 단서**: 부칙 「다만, 다음 각 호의 개정규정은 해당 각 호의 구분에 따른 날부터 시행한다」 + 「N. <조 목록>의 개정규정: <날>」. 지금 코드는 이 꼴의 단서를 못 읽고 **본문 날로 「시행」 판정**(읽지 못함으로도 안 셈 — 조용한 오판). 출제 범위 부칙 11 덩이 ㉠ · 형사소송법 제244조의6(부칙 <제21857호,2026.8.4> 제1조 2호 「공포 후 1년이 경과한 날」 = 2027-08-05 ㉡)·제197조의4·제220조의2 · 군사법원법 2 조가 여기서 잡힘. 「다음 각 목의 구분에 따른 날」·「대통령령으로 정하는 날」 항목은 읽지 못함(measure — 빼지 않음).
- ㉰ **기준일**: 문서 시행일자 → `in_force_on`(이미 「시행 전 문서」 거름에 쓰는 현행 기준일 — config 값이라 결정적 · 없으면 문서 시행일자). 문서 시행일자로 비교하면 이미 시행된 개정 12 조(지방세법 제143·144조 2026-07-01 · 국가공무원법 제33·69조 2026-10-22 등)를 잘못 뺀다 — §22.32.9 ⑧ 이 적은 「계약과 다른 곳」(게임산업진흥법 제31조의2)이 꼬리표를 넓히면 12 조로 커짐.
- **결과**: 새로 빠지는 조 22(꼬리표 17·목록 5) · 시행으로 돌아오는 조 1. **부수 손실**: 빠지는 조는 모두 같은 공포일 부칙의 시행일이 기준일 뒤라 「시행 전」 자체는 맞음 — 손실은 **조 단위 과잉**뿐(본문 꼬리표가 조에 매여 어느 항·호가 바뀌었는지 모름 · 새 22 조 가운데 항·호 줄 둘 이상 14). 위 끝 22/13,339 조(0.16%) · 꼬리표 있는 조 7,296 가운데 시행 전 71(0.97%).
- 이 시트에서 걸리는 행 6 ㉠: B 가 (사) 로 잡은 3 + 판정자 둘 다 안 적은 3(지방공무원법 제64조 참 보기 · 국가공무원법 제72조 거짓 보기 — 둘 다 어느 호가 바뀌었는지 모르는 조 단위 과잉 후보 · 군사법원법 제306조의2 거짓 보기).

④ **규칙 후보 — 재서 고른 것과 버린 것** ㉠(시트 고유 보기 1,443)
- **R1′ 채택 — 「다음 + 이름」**(「다음 각 기간」·「다음 서류등」·「다음 사항」, 「다음 날·해·달·연도」 제외): 2 보기(4 행) 모두 정당. 지금 자족성 거름은 「다음과 같」「다음의」(끝맺음)와 목록 머리 「다음 각 호·각 목」만 봄. 같은 이름 `not_self_contained` 에 셈.
- **R3 M2′ 채택 — 「…만 …하여야」**: M2 틀(「경우에만·경우에 한하여·에 한하여·원할 경우」)을 「만」 일반(「에만·로만·으로만·중에만·때에만」)으로 넓힘(할 수 있다→하여야 → 보기 포기). 이 시트 modal 3 행(B 바 2 · A 가 1)이 모두 이 꼴.
- 버림(규칙 불가 — 판정자 몫): 「그 + 이름」(앞에 그 이름 없음) 264 보기 — 「그 밖의」「그 직무」「그 사실」처럼 대상이 같은 문장에 있는 것이 대부분 · 「이를·이에·그에」 87 보기 — 거의 모두 같은 문장에 대상 · 조 범위 줄임말 23 보기 — 「자동차세」「등록면허세」「변호사」 같은 보통 이름이 대부분.

⑤ **재계산** ㉠(정답 = 시트 전체 415 행 · 통과선 = 12 행 0.0499 / 13 행 0.0529)

| 경우 | 정답 결함 | 정답 상한 | modal 쉬움(80) | value 쉬움(80) |
|---|---|---|---|---|
| S0 지금 합집합(판 2) | 34 | 0.1123 ✗ | 2 · 0.0866 | 1 · 0.0675 |
| S1 A 의 「나」만 닫힌 정의로(다른 판정 그대로) | 14 ~ 15 | 0.0558 ~ 0.0588 ✗ | 2 · 0.0866 | 1 · 0.0675 |
| S2 닫힌 정의를 두 판정자에 같게 + ② 겹침 정리 | **12 ~ 13** | **0.0499 ~ 0.0529 — 경계선** | 3 · 0.1045 | 1 · 0.0675 |
| S3 S2 + EX4-impl 투영(R1′ 4 행 · R2 1 행 — R2 가 막는 형사소송법 두 행은 R1′ 과 겹침, 빠지는 행 5) | **7 ~ 8** | **0.0344 ~ 0.0376 ✓**(여유 4~5 행) [추론] | 0 · 0.0458 [추론] | 1 · 0.0675 |

- 범위의 위 끝 = 경계 1 행. S3 의 [추론]: 새 시트는 빠진 문항 자리에 새 문항이 들어오고 그 기저율(이 시트 S3 기준 약 2%)이 더해짐 — 여유 4~5 행 안.
- 쉬움은 이번 판 대상(value·modal) 모두 기준 안. 보류 꼴 참고: neg_drop 8/80(0.1851)·antonym 2/79·agent 0/22·penalty_swap 0/74.

⑥ **재판정 범위·시트 재생성 — 추천: (라) EX4-impl → 시트 재생성 → 판 3 으로 둘 다 전체 재판정(합집합 그대로)**
- (가) 지금 시트를 판 3 으로 둘 다 전체(A 5분·B 20분): 계약 ④·독립성에 맞으나 기대치가 경계선(S2 12~13 — B 가 판 3 에서 지시어 행을 더 표시해도 합집합은 같고, 경계 하나·새 표시 하나로 탈락).
- (나) A 의 「나」 행만 판 3: **쓰지 않는다** — 한 판정자 파일에 지시서 판 둘이 섞이고(`prompt_sha256`), 표시한 행만 다시 보는 것은 한쪽으로 기운 표본이며 B 의 판 2 과소 표시는 그대로 남음.
- (다) 설계자 판정을 셋째로: **쓰지 않는다** — ④ ㉡(셋째 판정자는 사람 결정, 합집합이라 오히려 엄해짐)이고 설계자는 두 판정을 다 읽어 독립이 아님.
- (라) 비용: 구현 반나절 안팎 + 시트 재생성 약 4분(㉠ 지난 재생성 로그) + 판정 약 30분. 규칙 판이 바뀌면 지금 시트·문항 run 은 어차피 낡으므로 (가)를 지금 시트에 먼저 쓰면 그 판정은 버려짐. **대비책**: EX4-impl 이 2026-11-30 03:00Z(시한 15:12Z 의 12 시간 전)까지 병합되지 않으면 지금 시트에 (가).
- 사람 질문(§22.32.9 ⑥)은 여전히 올리지 않음 — (라) 뒤에도 한쪽 단독 표시가 탈락을 가를 때만.

⑦ **구현 회차 EX4-impl 할 일**(trainset — tool-builder)
1. **R2 확장** `examrules`: ㉮ 꼬리표 읽기를 `amend_tags` 의 `reference_field`·`inline_tag` 모두에서 「본조신설·전문개정·개정·신설」 날짜로 · ㉯ `addenda_blocks` 가 호 목록 단서(머리 문장 + 「N. … 의 개정규정: <날>」 줄)를 읽음 — 항목 날을 못 읽으면 그 조는 읽지 못함 · ㉰ 기준일 = `in_force_on`(주어지지 않으면 문서 시행일자). 실데이터 대조: 출제 범위 조 상태가 ③ 표 마지막 열(시행 7,181 · 시행 전 71 · 꼬리표 없음 6,043 · 읽지 못함 44 · 갈림 0)과 같을 것.
2. **R1′** 「다음 + 이름」(「다음 날·해·달·연도」 제외) → `not_self_contained`.
3. **R3 M2′** M2 를 「만」 일반으로(「에만·로만·으로만·중에만·때에만」 + 할 수 있다→하여야 → `edit_incoherent`).
4. 규칙 판 `ex-item-6 → ex-item-7`(R1′·R2) · `ex-edit-7 → ex-edit-8`(R3 M2′). `exam_pool` 바이트 불변·[compat] 유지·`contract_version` 5 그대로 · 생성판 문항 판 그대로(§22.32.9 ⑧ 과 같은 까닭). measure 는 기존 칸(`item_select{not_self_contained, article_not_in_force, articles{…}}` · `cohere.modal{M2}`)에 셈 — 호 목록 단서로 정한 조 수 같은 덧셈 칸 이름은 구현 범위.
5. 수용 시험(지어낸 문장 — TS-EX2-5~7 꼴): 본문 꼬리표 양성(공포일 부칙 단서 날 > 기준일)·음성(≤) · 호 목록 단서 양성·읽지 못함(「대통령령으로 정하는 날」) · 기준일 앞뒤 · 「다음 각 기간」 양성 / 「다음 날」 음성 · 「중에만 …하여야」 양성 / 「에 따라 …하여야」 음성 · 규칙 끄면 실패 · 옛 판 재현(옛 코드 = 지금 시트 rows 바이트 그대로).
6. 그 뒤(조율자): 시트 재생성(`--rebuild-compatible`) → 지시서 판 3(③ ㉯ 덧붙임·㉲ 새 문안을 그대로) → A·B 전체 → 합본 → 관문.

⑧ **영향받는 도구**: trainset(EX4-impl — R1′·R2·R3 M2′, 규칙 판 올림) · examgen(③ ㉲ 새 문안을 생성판 판정 지시에 맞출지 조율자 확인 — 코드 표 `EX_DEFECT_CLASS_V1` 는 그대로). spine·mix·types.toml·레시피·config 무변경. 낡음: 이 절은 문서만 — 상태 변화 없음(EX4-impl 병합 뒤 법령 시트·문항 run 이 낡음).

⑨ **구현 기록 — EX4-impl**(2026-11-29, tool-builder — 규칙 판 `ex-edit-8`·`ex-item-7`, 계약 판 5·[compat] 그대로 · 생성판 `ex-item-5` 그대로 · 수치 ㉠ = 이 회차가 지금 시트 `2b89ba05c4ee` 의 resolved_config 로 관문 앞 문항을 다시 지어 셈 — 모델 호출 0, 산출 쓰기 없음): `examrules.py` — **R1′** `ex4_next_name`(「다음 + 이름」, 「다음 날·해·달·연도」는 그 낱말 뒤가 조사·한글 아님일 때만 뺌 — `not_self_contained` 에 셈) · **R2 ㉮** `TAG_AMEND`·`tag_dates`·`article_tags`(reference_field·inline_tag 의 본조신설·전문개정·개정·신설 모든 날짜 중 가장 늦은 날 · inline_tag 는 anchor 가 조 열쇠 그대로인 것만 — ③ 표 셈과 같은 자리) · **㉯** `list_proviso`(`addenda_blocks` 가 부름 — 머리 「다만, 다음 각 호의 (구분에 따른) 개정규정·규정·사항은 <때>부터 시행한다」의 <때> 가 「(해당·다음) (각) 호의 구분에 따른 날」·「해당 호에서 정하는(정한) 날」·「해당 호에 규정된 날」·「그 구분에 따른 날」이면 항목 콜론 뒤 날, 아니면 머리 날 하나 · 항목 날 못 읽으면 그 조 None · 항목 주어의 「…따라 개정되는」 뒤는 다른 법률이라 지움) · **㉰** `law_in_force(…, in_force_on)`·`article_in_force(…, base)` · **R3 M2′** `EX_MODAL_ONLY_IF_V1` = 「(한글)에만·로만」(뒤 「료·원·큼·약」 아님) + 「에 한하여·원할 경우」. `exam.py` — `rule_select(…, in_force_on)`. **실데이터 ㉠**: 출제 범위 조 시행 7,178 · 시행 전 73 · 꼬리표 없음 6,043 · 읽지 못함 45 · 갈림 0(다른 법률 단서 463) — 설계가 든 새로 빠질 22 조 모두 시행 전 · 이미 시행된 개정 12 조 모두 시행(음성 대조) · 실례 근로기준법 제13조(2026-12-08)·형사소송법 제244조의6(2027-08-05)·지방공무원법 제64조·국가공무원법 제72조(2026-12-03)·군사법원법 제306조의2(2027-02-05) 빠짐. 건조: 관문 앞 문항 1,142 → 1,200 · 꼴별 가용 value 203→212·modal 848→890·agent 22→18·antonym 79→87·neg_drop 83→95·penalty_swap 74→76 · 새 시트 어림 414 행(agent 18·penalty_swap 76·나머지 80) · 뺀 문장 R1(+R1′) 36→68 · R2 79→106 · M2 80→97(보기 포기 172→188) · 지금 시트 대상 보기 13(R2 6·R1′ 4·M2′ 3) 모두 새 문항에서 빠짐 — 옛 코드는 지금 시트 rows 바이트 그대로 재현. **계약과 다른 곳(정정 대상)**: ① ③ 표와 조 3 다름 — 머리 꼴을 넓혀 +2(수사준칙 규정 제26조의2·제38조의2 「해당 호에서 정하는 날」 2027-08-05 — 맞게 잡음) · 항목 날 글에 괄호 단서가 붙은 1(도로교통법 제34조의3 「공포 후 6개월 …(… 1년 …)」 — 읽지 못함, 지난 날이라 영향 없음) ② R1′ 을 계약 낱말 그대로 두어 출제 범위 참 문장 40 가운데 목록 가리킴은 약 10, 나머지 약 30 은 「…한 다음」(뒤에)·순서(「다음 순위자·회의·기일·회계연도」) — 공급 손실만 ③ 항·호에 매인 본문 꼬리표(inline_tag 13,733 가운데 조 anchor 1,622 만 씀)는 쓰지 않음 — 쓰면 시행 전 73 → 129(정보통신망법 제76조 ① 「<신설 2026.3.31>」 → 2027-04-01 처럼 항 글이 아직 시행 전인 조), 지금 시트에서 6 행이 더 걸림.

#### 22.32.11 EX5 분석 — 시트 `5aa70b2d64ec` 재판정(지시서 판 3) · 판정자 A 단독 「나」 판정 · R2 항 꼬리표 · 사람 질문 ⑥ 문안(2026-11-29, contract-designer — 장부 D2-0790, 도구 코드 무변경)

> **근거**: D2-0790(재판정 판 3 — 합집합 정답 결함 18/414 → 상한 0.0677 탈락, A 단독 16 · 둘 1 · B 단독 1) · §22.32.9 ③(지시서 정본 — ㉲ 는 §22.32.10 ① 로 닫힌 문안)·④·⑥ · §22.32.10 ③(R2) · D2-0737(셈 단위 = 행).
> **수치 출처**: ㉠ = 이 회차가 판정 파일(`work/exam-rev6/{A,B}/judgments.jsonl`)·시트 key·법령 정제 문서(`output/prep/law-clean/5d7fc3014a2d`)를 `python3 -I` 로 직접 셈(`work/exam-fix/tmp/EX5/` — `labels.tsv` · `r2x.py` · `hit.py`) · ㉡ = 법령 원천 부칙 원문. 행별 표 = `work/exam-fix/EX5-design.md`. 시트는 법령 원천(봉인·개발 기출 아님) — 이 절에는 짧은 인용·수·행 id 만.

① **정답 결함 18 행 라벨** ㉠(㉲ 닫힌 문안 · ㉳ · ㉯ 기준)

| 묶음 | 행 | 정당 | 경계 | 과잉 |
|---|---|---|---|---|
| A 단독 「나」 — 지시어 대상 없음(당해 기관 · 당해 선거관리위원회 ×2 — 같은 문항 두 꼴 표본 · 그 기간·그 행위) | 4 | 4 | 0 | 0 |
| A 단독 「나」 — **대상이 같은 문장 안에 있는 지시어**(그 사유 · 그 우편이나 통신 · 그 권리 ×2 · 그 목적 외의 용도 — 뒤에 오는 이름·소유 관계 포함) | 5 | 0 | 0 | 5 |
| A 단독 「나」 — **조문 번호로 매인 대상**(「제8조제1항을 위반한 주주 … 그 초과분」 · 「제207조에 기재한 통화를 … 그 사정」 — ⓓ) | 2 | 0 | 0 | 2 |
| A 단독 「나」 — 목적어 생략(「처리하지 아니하였을 때」 — ⓒ) | 1 | 0 | 0 | 1 |
| A 단독 「나」 — 낱말 안 대상(「재외국민이 그 나라의」) · 목록 밖 지시어 일반 뜻(「해당 건물 또는 시설」) | 2 | 0 | 2 | 0 |
| A 단독 「사」(가·사 1 포함) — 의료법 제34조(비대면협진) 참·거짓 보기 바탕 | 2 | 2 | 0 | 0 |
| 둘 다 「나」(「그 처분」) | 1 | 1 | 0 | 0 |
| B 단독 「가」(「3일 이내에 … 요청하여야 한다」 — ㉯ ② 기한 규정으로 읽으면 참) | 1 | 1 | 0 | 0 |
| **합** | **18** | **8** | **2** | **8** |

- 「사」 2 ㉡: 부칙 <제21238호,2025.12.23> 제1조 「공포 후 1년이 경과한 날부터 시행」 = 2026-12-24 > 현행 기준일 2026-11-25 → ㉳ 정당. R2 확장(EX4-impl) 뒤에도 남은 까닭 = ③.
- 13 번째 행(노동조합법 「그 권리」 + 바)은 정답 쪽만 과잉 — 바(쉬움)는 두 판정자 모두 표시, 그대로.

② **재계산** ㉠(정답 = 시트 414 행 · 통과선 = 12 행 0.0500 / 13 행 0.0530)

| 경우 | 정답 결함 | 정답 상한 |
|---|---|---|
| 지금 합집합 | 18 | 0.0677 ✗ |
| 정당만 | 8 | 0.0377 ✓ |
| 정당 + 경계 | 10 | 0.0439 ✓ |
| 둘 다 표시만 | 1 | 0.0136 ✓ |
| 참고 — 정당 + 판정자 둘 다 놓친 정당 후보 3(③) | 11 ~ 13 | 0.0469 ~ 0.0530 — 경계선 |

| 판정자 | 과잉(정답 쪽) | 경계 | 놓침(상대가 찾은 정당) | 둘 다 놓침 |
|---|---|---|---|---|
| A(Codex gpt-6.2-sol) | **8** | 2 | 1(B 단독 「가」) | 3 후보(③) |
| B(Claude opus) | 0 | 0 | **6**(지시어 4 · 사 2) | 〃 |

- B 의 결함 9 = 바 7(모두 A 도 표시) · 가 1(A 놓침 — 정당) · 나 1(둘 다). 쉬움 11(둘 7 · A 단독 4)은 꼴별 모두 0.20 안 — 이 절에서 다시 가르지 않음.
- **두 판정자의 잘못이 반대 방향**: A 는 지나치고(8) B 는 놓친다(6). 정당 8 가운데 A 가 찾은 것 7 · B 가 찾은 것 2.

③ **R2 가 못 읽은 꼴 — 항·호에만 붙은 꼬리표**(구현 안건 R2′ — 판정자 = 원천 칸 그대로) ㉠㉡
- 의료법 제34조는 꼬리표가 조 머리가 아니라 항에만 있다(`제34조 ①~④` 의 `<개정 2025.12.23>` · 조 머리는 `[제목개정 2025.12.23]` 뿐). 지금 `article_tags` 는 anchor 가 조 열쇠 그대로인 것만 읽어(§22.32.10 ⑨) 이 조를 「꼬리표 없음」(빼지 않음)으로 둔다. §22.32.10 ③ ㉮ 의 셈도 같은 자리만 셌다 — **설계 셈의 빈틈**(구현 일탈 아님).
- R2′: 같은 조의 항·호 anchor(「제N조 ①」·「제N조 ② 5. 가.」 — 「제N조의M」 은 다른 조) 꼬리표까지 읽어 가장 늦은 날 → 같은 공포일 부칙(지금 규칙 그대로). 출제 범위 13,339 조 ㉠: 시행 7,178 → 9,018 · **시행 전 73 → 129**(시행 → 시행 전 36 · 꼬리표 없음 → 시행 전 20) · 꼬리표 없음 6,043 → 4,155 · 읽지 못함 45 → 37.
- 이 시트에서 걸리는 행 9 ㉠㉡: A 의 사 2 + 판정자 둘 다 안 적은 7 — **보기 문장이 바로 시행 전 항인 것 3**(법원조직법 제44조 ② 두 행 — 부칙 <제21485호,2026.3.17> 「2028년 3월 1일부터」 · 수사준칙 제58조 ② — 부칙 <제36704호,2026.9.29> 제1조 2호 「2027년 8월 5일」: 정당 후보, 판정 파일 밖이라 관문 셈에 안 듦) · 경계 1(병역법 제49조 ① — 같은 날 바뀐 것이 단서라 본문 문장은 그대로일 수 있음) · 다른 항 3(수사준칙 제62조 ① — 부칙은 제2항만 댐 · 병역법 제78조 ② · 민사소송법 제24조 ② — 조 단위 과잉).
- 단위: 조 단위(어느 항이든 시행 전이면 그 조를 뺌)가 지금 규칙과 같은 꼴 — 위 129 는 조 단위. 보기 문장이 든 항의 꼬리표·부칙 「제N조제M항」 단서로 항 단위로 좁히는 것은 구현 범위 안 선택(좁히면 다른 항 3 같은 조 단위 과잉이 줄어듦).

④ **A 가 닫힌 ㉲ 를 여전히 넓게 적용하는 까닭** ㉠ — 앞 시트(판 2)의 과잉 유형(시행령·시행규칙의 「법」 9 · 지시어 없는 이름·줄임말 10 · 주어 생략 1)은 판 3 에서 **목적어 생략 1 을 빼고 모두 0** 이 되었다 — 판정자 모델은 닫힌 정의의 반례 ⓐ·ⓑ 를 따른다. 남은 과잉 8 중 7 은 **새 유형** 「대상이 같은 문장 안에 있는 지시어」(뒤에 오는 이름·소유 관계 · 조문 번호로 매인 대상)다. ㉲ ① 은 「문맥으로 짐작할 수 있어도 결함」을 앞세우고 결함 아님의 경우를 「대상이 같은 보기 안에 있으면」 한 줄과 같은 명사를 되받는 예 하나(「영장 … 그 사본」)로만 적었다. A 는 「같은 보기 안의 대상」을 **같은 명사가 글자로 앞에 있을 때**로 좁게 읽고 나머지를 「짐작」으로 돌려 결함으로 적었고, B 는 반대로 「짐작」 금지까지 느슨하게 읽어 앞 문장에 대상이 있는 「당해·그 기간」 4 행을 놓쳤다. 곧 **정의를 못 따르는 것이 아니라 문안의 틈(같은 문장 안 대상의 범위가 열려 있음)을 두 모델이 반대쪽으로 메운 것**이다. 판 2→판 3 에서 A 의 「나」가 32 → 15, 과잉이 20 → 8 로 줄었으나 정의를 닫을 때마다 남는 과잉의 종류가 바뀌었다 — 정의를 한 번 더 고쳐 같은 시트를 다시 받는 것은 결과를 보고 기준을 맞추는 꼴이 되므로 이 회차는 문안을 고치지 않는다(다음 판 지시서의 재료로만 둔다: 「대상이 같은 문장 안에 낱말로 있으면 — 뒤에 오는 이름·소유 관계·조문 번호로 매인 것 포함 — 결함 아님」).

⑤ **사람 질문 ⑥ — 이번 수치로 고친 문안**(§22.32.9 ④ ㉡ 의 조건 「정의를 닫은 재판정 뒤에도 한쪽 단독 표시가 탈락을 가름」이 이번에 채워짐 — 조율자가 열린 결정에 등록)

> 「법 문장으로 만든 기출꼴 문항을 서로 다른 두 검수 모델이 볼 때, **한쪽만 결함이라 한 문항을 어떻게 셀까요?** 이번 검수(414 문항)에서 결함 표시는 18 개이고 그 가운데 17 개를 한쪽만 표시했습니다. 하나하나 따져 보니 정당한 결함 8 개 · 애매 2 개 · 지나친 표시 8 개(모두 첫째 검수자 — 같은 문장 안에 가리키는 대상이 있는데도 「대상 없음」으로 봄)였고, 둘째 검수자는 정당한 결함 6 개를 놓쳤습니다. 통과선은 12 개입니다.
> (가) 지금처럼 한쪽만 표시해도 결함 — 이번 검수 탈락(18 개), 이 꼴 문항을 쓰지 못함. 다음 검수에서도 첫째 검수자의 지나친 표시가 비슷한 수로 나오면 계속 탈락할 가능성이 큼.
> (나) 의견이 갈린 문항만 셋째 검수 모델이 보고, 셋 가운데 둘 이상이 결함이라 한 것만 셈 — 예상 8~10 개로 통과. 검수 도구 수정 반나절 + 셋째 검수 한 번(수십 분). 위험: 셋째 모델의 성향에 따라 애매한 2 개가 갈림.
> (다) 두 검수자가 모두 결함이라 한 것만 셈 — 1 개로 통과, 도구 수정은 작음. 그러나 정당한 결함 8 개 가운데 7 개를 놓침.
> (라) 첫째 검수 모델을 다른 모델로 바꿔 그쪽만 다시 검수 — 도구 수정 없음, 수십 분. 결과를 미리 알 수 없음(지난 두 번은 지시를 고칠 때마다 지나친 표시의 종류만 바뀜).
> **추천: (나)** — 두 검수자가 반대 방향으로 틀리므로(하나는 지나치고 하나는 놓침), 셋 가운데 둘로 세는 것이 두 잘못을 함께 거르는 유일한 방법입니다. 참고로 두 검수자 모두 놓친 「아직 시행 전인 조문」 문항 3 개는 문항 규칙을 고쳐 다음 검수 전에 미리 빼겠습니다(이 질문과 무관).」

- 각 안의 투영 ㉠[추론 표시]: (가) 이 시트 0.0677 ✗ · R2′ 뒤 새 시트도 정당 ≈ 6 + A 과잉 ≈ 8 + 경계 ≈ 2 ≈ 14~16 → ✗ [추론 — 이 시트 비율 투영]. (나) 이 시트 8~10 → 0.0377~0.0439 ✓ · R2′ 뒤 ≈ 6~8 ✓ [추론]. (다) 1 → 0.0136 ✓(놓침 7). (라) 투영 없음(새 판정자 과잉·놓침 모름).
- (나) 의 도구 변경(사람 결정 뒤 구현 회차): `examgate` 에 결합 방식 파라미터(기본 = 합집합 — 끝난 run 바이트 불변 · 「셋 중 둘」). 지금 판정 파일 검사는 **판정자마다 시트 전 행**을 요구하고(행 집합 ≠ 시트면 거부) 모델이 서로 달라야 하므로, 셋째 판정자는 **전 행을 판정**하게 두는 것이 검사 변경이 없다 — 셋 중 둘 결합에서 두 판정자가 같은 행은 셋째가 결과를 바꾸지 못하므로 결과는 「갈린 행만」과 같다(비용만 414 행 — Codex 약 5 분 · Claude 약 20 분, §22.32.10 ⑥ 의 지난 실측 ㉡). 셋째 모델 고르기는 설계 범위(두 판정자와 다른 모델 · 계열 치우침이 위험 — A 계열이면 A 쪽, B 계열이면 B 쪽으로 기울 수 있음).
- **사람 결정 전 조율자가 할 수 있는 일**: 합본 판정 파일로 정식 관문 실행을 해 **탈락을 기록**하되(지금 규칙의 판정 — 재현 근거) 그 산출의 승인은 결정 뒤로 미룬다. R2′(③)는 결정과 무관하게 진행할 수 있다 — 다만 규칙 판이 바뀌면 지금 시트가 낡으므로, (나)가 정해지면 R2′ 와 결합 방식을 한 구현 회차에 묶고 새 시트 한 번에 판정자 셋을 받는 것이 판정 비용이 가장 적다.

⑥ **영향받는 도구**: trainset — R2′(`examrules.article_tags` 의 anchor 범위 · 규칙 판 `ex-item-7 → ex-item-8` · `exam_pool` 바이트 불변·[compat]·`contract_version` 5 그대로 — §22.32.10 ⑦ 4 와 같은 까닭) · 사람이 (나) 또는 (다)를 고르면 `examgate` 결합 방식 파라미터(tool.toml [parameters] 생성물 갱신 · 계약 판 올림 여부는 구현 범위). spine·mix·types.toml·레시피·config 무변경. 낡음: 이 절은 문서만 — 상태 변화 없음.

⑦ **구현 기록 — EX5-impl**(2026-11-29, tool-builder — 규칙 판 `ex-item-8`, `ex-edit-8`·생성판 `ex-item-5` 그대로, 계약 판 5·[compat] 그대로 · 수치 ㉠ = 이 회차가 시트 `5aa70b2d64ec` run 의 파라미터로 관문 앞 문항을 옛·새 코드로 다시 지어 셈 — 모델 호출 0, 산출 쓰기 없음): `examrules.py` — **R2′** `TAG_ANCHOR_ART`·`anchor_article`·`article_tags`(본문 꼬리표 anchor 의 머리 조 열쇠를 그 조의 재료로 — 조 단위, D2-0786 ① (b); 계약에 (c) 항 단위가 없어 (b)) · 조 열쇠와 그 아래 자리는 원천 anchor 에서 띄어 쓰므로 **띄어쓰기를 지우기 전에** 가름(지운 뒤 가르면 「제270조의2 3.」이 「제270조의23」 — 다른 조) · 「제N조의M」은 다른 조 · 장·절 머리(「제1장 총칙」)는 조 아님. anchor 꼴 ㉠(출제 범위): 항 11,310 · 항+호 302 · 조 바로 아래 호 90 · 항+호+목 53 · 조 아래 호+목 10 · 「제7조 <16>」 7(+ 조 anchor 본문 1,961 · 조문참고자료 7,075). **실데이터 ㉠**: 출제 범위 조 13,339 — 시행 7,178 → 9,018 · **시행 전 73 → 129** · 꼬리표 없음 6,043 → 4,155 · 읽지 못함 45 → 37(③ 의 설계 셈과 조마다 같음 — 설계 자는 조 바로 아래 호 anchor 를 세지 않았으나 상태가 바뀌는 조 0) · 이미 시행된 개정 12 조(§22.32.10 ㉰) 모두 시행(음성 대조) · 새 꼬리표로 문서 시행일 기준이면 잘못 뺄 조 34 도 기준일 in_force_on 으로 모두 시행. **건조**: 관문 앞 문항 1,200 → 1,171 · R2 뺀 문장 106 → 176 · 새 시트 어림 416 행(value 80·modal 80·agent 29·antonym 78·neg_drop 80·penalty_swap 69 — 법령 보류 꼴 넷 그대로라 대상 value·modal 은 80) · ③ 이 든 이 시트의 9 행(의료법 제34조 2 · 법원조직법 제44조 2 · 수사준칙 제58조·제62조 · 병역법 제49조·제78조 · 민사소송법 제24조) 모두 그 조 보기가 새 관문 앞 문항에서 빠짐 · 새 관문 앞 보기 가운데 새로 시행 전이 된 조 출처 0 · 옛 코드는 지금 시트 414 행을 그대로 재현. **관문 결합 방식**(⑤ — 사람 결정 전 대비): `examgate.py` — `COMBINES`(union·majority·all)·`combined`·`row_classes(rows, combine)`·`tally(…, combine)`·`gate(…, combine)`·`failed_message(…, combine)` · `params.py` — `ReviewCombine`·`EXAM_REVIEW_COMBINE = "union"`·`ExamParams.review_combine`(exam 만) · `examcmd.gate_units` · tool.toml [parameters] 생성물·measure 주석. union = 판정자 가운데 하나라도(지금 규칙) · majority = 그 행 판정자 절반 넘게(셋이면 둘) · all = 모두. **기본 union 이면 info 에 결합 방식 칸을 두지 않고 `reviewers_required` 2 그대로** → 끝난 run 의 관문 셈·measure 바이트 불변. 〔조율자 확인〕 ① majority 에 판정자 < 3 이면 계약이 오류를 정하지 않아 `review_mismatch`(판정자 수 모자람과 같은 꼴 — 회복 글: 셋째 판정자가 전 행을 판정해 같은 파일에 더하거나 union 으로) ② 판정자 넷 이상의 majority 는 「절반 넘게」(넷이면 셋)로 둠 ③ 레시피·config 키는 설계자 몫이라 없음 — 파라미터 기본값으로만 동작(쓰려면 config `trainset.exam_gate` 에 키 한 줄 + recipe 의 trainset_exam_<원천> 에 `review_combine` 줄). 시험: trainset 470 통과(새 `test_trainset_ex5` 24 — 옛 동작으로 깬 음성 대조에서 7 실패) · `test_ex4_contract` 의 항 꼬리표 xfail 매개 둘(기준일 셋 × 2 = 6 건)을 떼고 처음 기대 그대로 통과 · 판 문자열 고정 4 곳 갱신 · `toolspec --check` 0. 낡음 ㉠: `trainset_exam_sheet_law` 결정 대기 · `trainset_exam_law` 낡음(코드 판 변경) — 그림자 루트에서 전후 같음(끝난 시트 `5aa70b2d64ec` 은 판 ex-item-7 이라 새 코드의 exam 이 `review_mismatch` 로 막음 → `--rebuild-compatible` 로 다시 지음, EX4 선례).

#### 22.32.12 생성판 검수 판정자 지시서 정본 — 판정 파일 꼴 · 셈 단위 · 행 < 80 갈래 · 관문 뒤 흐름(2026-11-29, contract-designer EG-brief — 장부 D2-0801 · D2-0803 · D2-0804, 도구 코드 무변경)

> **근거**: D2-0801(보정 2회차 결과 사용 — 생성판 시범 넷, 묶음 판 5 · 채택 규칙 판 2) · D2-0803(시범 넷 끝 · 시트 넷) · D2-0777(「examgen 생성판 판정 지시와의 맞춤은 다음 회차」 — 이 절이 그 회차) · D2-0796(판정자 B·C 임시 폴더 충돌) · D2-0694 · D2-0723 · D2-0737 · D2-0707 · §22.22.2 ⑦ · §22.32.1 · §22.32.9 ③(규칙판 정본) · §22.32.10 ①(닫힌 「나」) · §22.32.11 ④(「나」 다음 판 재료) · examgen.md §10 ② · §20.10 ③(EJ2 원칙 P1·P2·P4).
> **수치 출처**: ㉠ = 이 회차가 직접 잼 — 시트 넷 `measures.json`(`trainset.sheet_rows` · `trainset.exam_gen.review.available_by_kind` · `packs`) · `work/exam-gen-rev1/<원천>/rows.jsonl` 줄 수와 발문 꼴(글 셈만) · `examrules.wilson_upper` 값 · `examgate`·`examgencmd` 코드 읽기. [추론] = 재지 않은 어림.
> **봉인 규칙**: 봉인 평가·개발 기출·2026 기출 글을 읽지 않았다. 시트 행(생성 글)은 발문 꼴만 셌고 아래 예시로 쓰지 않았다 — 예시는 모두 지어낸 문장.

① **판정 파일 꼴 · 셈 단위**(㉠ `examgencmd.gate_of` → `examgate.gate` — 규칙판과 같은 함수)
- **줄 꼴 = 규칙판과 같음**: 닫힌 키 아홉 `row_id·solved·verdict·defects·basis·judge·model·judged_at·prompt_sha256` + 선택 `defect_class`(있으면 코드로 유도한 종류와 같아야 함 — §22.32.1 ②) · 값은 모두 글 · `solved` ∈ A·B·C·D·모름 · `verdict` ∈ 통과·결함 · `defects` = 가~사 일곱 코드를 쉼표로(생성판 `DEFECTS` 도 일곱 — 결함이면 하나 이상) · `basis` 는 결함 행만 필수 · `judge`·`model` 은 모든 행 · `judged_at` 은 시간대 있는 ISO 시각 · `prompt_sha256` 은 64자 소문자 16진. 판정자마다 **시트 전 행을 정확히 한 번**(빠짐·남음·겹침 → `review_mismatch`) · 판정자 ≥ 2 · 판정 모델이 서로 다름.
- **결합 = 합집합 고정**: 생성판 관문 호출은 결합 방식 파라미터(§22.32.11 ⑦ `combine`)를 넘기지 않아 기본 union — 판정자 하나라도 그 종류 코드를 적으면 그 행은 그 종류 결함.
- **셈 단위 = 갈래(원천) = 시트 전체**: 생성판의 꼴은 `gen` 하나(`examfalse.KINDS`)라 정답·쉬움 모두 시트 전체 행으로 센다. 셈 단위 파라미터(`answer_defect_unit`·`easy_defect_unit`)와 **보류 꼴(`shapes_deferred`)은 생성판이 읽지 않는다**(§22.32.8 ① · config 주석). 채택 = `시트 행 ≥ sample_n(80)` ∧ `Wilson95(정답 결함) ≤ 0.05` ∧ `Wilson95(쉬움 결함) ≤ 0.20`(값 = config `trainset.exam_gate` — 사람 값). 채택·탈락은 시트 표본이 아니라 **그 갈래의 관문 앞 문항 전부**에 걸린다.
- **n = 80 이면 정답 결함 0 만 통과**(0/80 → 0.0458 · 1/80 → 0.0675 ㉠), 쉬움 결함 ≤ 8(8/80 → 0.1851 · 9/80 → 0.2002 ㉠).
- 시트 넷 ㉠(묶음 `sft-exam@5` · 규칙 판 `ex-item-5`): 법령 `8b067c3e94ab` **80 행**(관문 앞 227 가운데 표본) · 판례 `803540a1eaa7` **47 행** · 교재 `9e1a5fab3e86` **24 행** · 매뉴얼 `9a842bb95845` **19 행**(셋은 관문 앞 문항 전부 = 시트 — 표본이 「모자라면 전부」). 발문 꼴 ㉠(부정 「옳지 않은·적절하지 않은」 / 긍정 「옳은·적절한」): 법령 32 / **48** · 판례 39 / 8 · 교재 20 / 4 · 매뉴얼 11 / 8 — 법령은 긍정 발문(참 하나·거짓 셋)이 더 많아 거짓 보기 하나의 「사실상 참」이 곧 답 둘이 된다(㉯ ④).

② **행 < 80 갈래(판례 47 · 교재 24 · 매뉴얼 19) — 계약상 무엇이 되나**
- **「보류」가 아니라 「탈락」**: 생성판에는 보류 꼴 개념이 없다(①). 판정 파일을 적고 문항 run 을 돌리면 `by_kind.gen.failed_on` 에 `rows` → 그 갈래 문항 전부 `review_failed` → 산출 0(§22.22.2 ⑦ 「탈락 갈래 → 그 run 의 산출 0」).
- **「작은 갈래는 전수로 상한을 센다」는 규칙은 계약에 없다.** 있어도 지금 기준으로는 통과할 수 없다 — 결함 0 이어도 상한 ㉠: 47 행 0.0756 · 24 행 0.1380 · 19 행 0.1682(모두 > 0.05). 결함 0 으로 0.05 안에 들려면 **최소 73 행**. 작은 갈래에 다른 표본·상한을 두는 것은 사람 기준(D2-0694 · D2-0723)을 바꾸는 일이라 열린 결정 제안 대상이다(이 절은 올리지 않음 — 아래 추천이 그 길을 쓰지 않음).
- **닻을 늘려 80 을 채우는 길**: 이번 시범의 수율(관문 앞 문항 ÷ 닻 1,200)을 그대로 두면 80 에 판례 ≈ 2,050 · 교재 ≈ 4,000 · 매뉴얼 ≈ 5,050 닻[추론 — 수율이 닻 수에 비례한다는 가정 · 교재·매뉴얼은 주제째 고르기라 비례가 깨질 수 있음]. 서빙 창 필요(생성·판정 두 서빙), 새 시범 run → 새 시트 → **판정 다시**(시트가 바뀌면 판정 파일은 새 시트 전 행을 덮어야 함 — 옛 판정은 쓰지 못함).
- **추천(조율자 — 사람 결정 불필요)**: **법령 80 을 먼저 판정해 관문을 돌리고, 판례·교재·매뉴얼은 같은 지시서로 지금 판정하되 진단으로만 쓴다**(관문을 돌리면 `rows` 로 탈락이 기록될 뿐 — 돌리지 않아도 됨). 진단에서 **정답 결함 0** 인 갈래만 다음 서빙 창(탐침 뒤 또는 사전학습 뒤)에 닻을 늘려 추가 생성한다. 까닭: 통과 조건이 「80 행 중 정답 결함 0」이라 지금 행에서 정답 결함이 하나라도 보이면 늘려도 통과 가망이 낮고[추론], 진단 판정은 GPU 가 필요 없어 서빙 창을 그럴 가망이 있는 갈래에만 쓸 수 있다.

③ **판정자 지시서 정본 — 생성판**(조율자가 지시서를 쓸 때 이 문안을 그대로 옮김 · 코드·종류 표 `EX_DEFECT_CLASS_V1` 그대로 · 원천 넷 공통 한 파일 · 반례는 모두 지어낸 문장 · 규칙판 정본 §22.32.9 ③ 과 다른 곳은 ㉮ 읽는 법·㉯ ①④·㉲ ⓔ~ⓖ·㉳ 원천별·㉴ (다))

```
# 생성판 기출꼴 검수 시트 판독 지시서 판 1(판정자 A·B 공통 — trainset.md §22.32.12 ③ 정본을 그대로 옮김)

모든 글은 한국어로. 다른 판정자의 폴더·파일과 규칙판 판정 파일(work/exam-rev*/)은 읽지 않습니다(독립 판정). 2026 경찰시험 기출 본문·봉인 평가·개발 기출 문항 글(corpus/eval 포함)을 읽거나 쓰지 않습니다. 도구 코드·레시피·문서를 고치지 않고 커밋하지 않습니다(조율자가 거둠). GPU·원격 모델 호출·pmodel run/decide 금지.

## 입력 · 출력 · 임시 폴더(조율자가 채움)
- 시트 행: work/exam-gen-rev1/<원천>/rows.jsonl — 줄마다 {row_id, question(발문), options[4](보기 A·B·C·D 차례)}.
- 출력: work/exam-gen-rev1/<원천>/<A 또는 B>/judgments.jsonl
- 임시 폴더: work/exam-gen-rev1/<원천>/<A 또는 B>/tmp/ — 자기 스크립트·중간 파일은 여기에만 둡니다. 다른 판정자 폴더에 쓰거나 거기 있는 스크립트를 실행하지 않습니다.
- 원문 대조(필요할 때만, 읽기 전용 — grep, 데이터를 읽는 파이썬은 python3 -I): 법령 output/prep/law-clean/<판>/ · 판례 output/prep/precedent-clean/<판>/ · 교재 output/prep/police-textbook-md-clean/<판>/ · 매뉴얼 output/prep/police-manual-md-clean/<판>/

## 코드 정의(이 정의대로만 판정)
㉮ 읽는 법
- 문항은 같은 주제(법령·판례 쟁점·교재 단원·매뉴얼 업무) 안의 서로 다른 원문 문장 넷으로 지은 4지선다입니다. 참 보기는 원문 문장 그대로입니다(교재·매뉴얼은 생성 서버의 원문 점검을 통과한 문장). 거짓 보기는 생성 모델이 원문 한 문장의 한 구간을 자기 말로 고쳐 쓴 것입니다 — 규칙판처럼 정해진 한 자리(수·양태·반대말)가 아니라 모델이 고른 자리를 모델이 고른 말로 바꿨으므로, 여러 낱말이 바뀌거나 문장 일부가 다시 쓰였을 수 있습니다.
- 「옳지 않은 것·적절하지 않은 것」 발문이면 거짓 보기 하나가 정답, 「옳은 것·적절한 것」 발문이면 참 보기 하나가 정답이고 나머지 셋이 거짓입니다.
- 풀기는 바꾼 자리를 찍는 것이 아니라, 보기마다 지금 법·판례·현행 실무(그리고 원문)에 비추어 참인지 거짓인지 가리는 것입니다. 보기는 법·판례·교재·매뉴얼이 정한 내용(기준·주체·기한·대상·효과·절차·차례)을 진술하는 것으로 읽습니다 — 논리적 함의로 읽지 않습니다.
- 원문과 다른 것은 결함이 아닙니다 — 거짓 보기는 원문과 다른 것이 정상입니다. 글자가 많이 바뀌었거나 여러 낱말이 바뀐 것 자체도 결함이 아닙니다. 판정자가 그 법·판례·교재 대목을 몰라 못 푼 것도 결함이 아닙니다.
- 결함 코드는 그 정의에 맞는 결정적 근거를 보기·발문(필요하면 원문)에서 짚을 수 있을 때만 적습니다. 애매하면 적지 않습니다 — 결함 있는 문항을 통과시키는 것도, 정당한 문항을 버리는 것도 손실입니다.
- 원천별:
  · 법령 — 보기는 조문 본문 문장, 발문은 법령 이름 또는 과목 이름(「○○법에 관한」). 원문 대조는 법령 정제본으로 할 수 있습니다.
  · 판례 — 보기는 판결요지 문장, 발문 끝에 「(다툼이 있는 경우 판례에 의함)」. 참·거짓의 기준은 그 판례(대법원 판단)이고, 학설이나 다른 견해는 기준이 아닙니다. 원문 대조는 판례 정제본으로.
  · 교재(경찰대학 교재)·매뉴얼(경찰 업무 매뉴얼) — 보기는 교재·매뉴얼 서술 문장이라 법 조문이 아닌 실무·이론 서술이 섞입니다. 원문 조각은 발문·보기에 없으므로 대조는 정제본 grep 으로만 하고, 찾지 못하면 지금 법·현행 실무 지식으로 판단합니다. 이론·분류·모형(학자 이름 등)은 그 교재 서술이 기준입니다.

㉯ (가) 정답이 하나로 확정되지 않음 — 아래 넷일 때만
① 거짓으로 지은 보기가 지금 법·판례·실무로 참인 진술: 바꾼 말이 뜻을 바꾸지 않음(같은 뜻 다른 말 · 같은 기간의 다른 말 · 그 조건에서 결과가 같아지는 수), 또는 다른 조문·같은 법의 다른 항·다른 판례·같은 책의 다른 대목이 그 진술을 그대로 참으로 만듦(모델이 고른 다른 값·다른 기관이 마침 다른 규정과 같은 경우). 근거에 참으로 만드는 규정·대목을 댑니다 — 대지 못하면 적지 않습니다.
② 바꾼 보기가 두 뜻으로 읽혀 한 뜻으로는 참(「~의 승인을 받아 …하여야 한다」가 「승인이 있어야 한다」로도 읽힘). 단 「…만 …하여야 한다」 꼴(「경우에만·에만·로만·중에만·때에만」 + 하여야)은 ② 로 적지 않고 ㉱ ① (바) 로만 적습니다.
③ 참 보기(원문 그대로)가 지금 법·판례·실무로 틀림 — 현행과 달라진 것이면 「가,사」(㉳), 원문 자체가 사실과 틀린 것(교재·매뉴얼의 오기 — 근거 필수)이면 「가」.
④ 답이 둘이거나 없음 — 「옳은 것」 발문에서 참이 둘 이상, 「옳지 않은 것」 발문에서 거짓이 둘 이상, 또는 정답이 될 보기가 없음. 근거에 해당 보기 글자들과 ①~③ 의 어느 경우인지 적습니다.
- 결함인 예(지어냄): 원문 「…7일 이내에 신고하여야 한다」 → 「1주일 이내에 신고하여야 한다」(같은 기간 — ①). 같은 법의 다른 항이 「긴급한 경우에는 관할 경찰서장에게 신고할 수 있다」를 둔 법에서, 원문 「시·도경찰청장에게 신고하여야 한다」를 「관할 경찰서장에게 신고할 수 있다」로 바꾼 거짓 보기(다른 항이 참으로 만듦 — ①). 원문 「조합원은 이사회의 승인을 받아 장부를 열람할 수 있다」 → 「…열람하여야 한다」(두 뜻 — ②). 교재꼴 원문 「지역경찰관서는 지구대와 파출소로 구분한다」 → 「지구대와 파출소는 지역경찰관서에 속한다」(같은 뜻의 재서술 — ①).
- 결함 아닌 반례(지어냄): ⓐ 원문 「10일 이상 입원이 필요한 사람에게 지급할 수 있다」 → 「30일 이상」 — 「30일 이상이면 10일 이상이기도 하니 참」은 포함 논리라 근거가 아님(법이 정한 기준을 바꾼 거짓). ⓑ 참 보기 「회의 소집 통지는 회의 5일 전까지 하여야 한다」가 단서(「긴급하면 1일 전」)를 안 적음 — 단서를 안 적은 참 보기는 결함 아님(시험 보기는 요지). ⓒ 판례꼴 「위법하게 수집한 증거는 증거능력이 없다」 → 「…증거능력이 있다」 — 「예외를 인정한 다른 판례가 있다」는 그 판례의 판단을 바꾼 거짓이라 근거가 아님. ⓓ 매뉴얼꼴 원문 「신고를 받으면 먼저 신고자의 위치를 확인한다」 → 「신고 내용을 끝까지 들은 뒤 위치를 확인한다」 — 「그렇게 하는 현장도 있다」는 근거가 아님(매뉴얼이 정한 차례를 바꾼 거짓 — 같은 뜻을 정한 다른 규정·지침을 구체적으로 대지 못하면 (가) 아님).

㉰ (마) 사소한 차이 — 거짓 보기가 틀리긴 하나 바꾼 것이 법적·실무적 요점이 아님: 조·항·호 번호, 별지 서식 번호, 조사·어미·말투만. 사실상 참이면 (마) 가 아니라 (가) 만 적습니다(두 셈에 이중으로 들지 않게).
- 결함인 예(지어냄): 「제12조에 따른 신고를 받은 때에는」 → 「제13조에 따른 신고를 받은 때에는」(번호만).
- 반례(지어냄): 기간·금액·형량·인원·나이·주체·기관·의무와 재량·포함과 제외·허가와 신고·차례(사전↔사후)·요건·효과는 요점 — 「30일」→「60일」 · 「경찰서장」→「시·도경찰청장」 · 「할 수 있다」→「하여야 한다」 · 「사전에 보고」→「사후에 보고」는 (마) 아님.

㉱ (바) 상식·진술 안 모순 — 원문을 가리고 그 보기 한 문장만 읽은, 법을 공부하지 않은 성인이 상식만으로 바로 틀렸다고 고를 때만. 근거 칸에 진술 안의 근거 구절을 보기 글 그대로 인용합니다(못 대면 적지 않음). 아래 넷 가운데 하나:
① 같은 문장의 두 부분이 함께 성립할 수 없음 — 크기 순서가 안 맞는 수·기간(「3일 이상 2일 이하」), 원칙과 예외가 같은 말, 시간 앞뒤(「출동한 후에 미리 확인」), 자기에게 보고·청구, 「허용된 구간에서는 … 하여서는 아니 된다」, 「…경우에만 …하여야 한다」·「원할 경우 …하여야 한다」, 「X일부터 Y일까지 N일간」 산술 불일치.
② 진술 안 낱말이 스스로 나쁨·위험을 말하는데 결론이 허용(「부당한 영향력을 행사할 수 있다」 · 「흉기를 지닌 사람에게 허가한다」), 또는 상식으로 허용될 수 없는 것을 허용(「거짓으로 신고하게 할 수 있다」 · 「발견한 범죄를 묵인하여야 한다」).
③ 행위에 비해 상식 밖인 값·형량(「사람을 살해한 자는 10만원 이하의 벌금」).
④ 그 일을 할 수 없는 주체·없는 직명(「경비원은 판결을 선고한다」).
- 결함 아닌 반례(지어냄): ⓐ 「원문과 다르다」·「원문의 수치와 상충한다」 — 근거가 아님. ⓑ 법·실무 지식으로 틀림 — 권리→의무(「신청인은 이의를 제기하여야 한다」), 그럴듯한 범위의 수 바꿈(「10일」→「30일」), 그럴듯한 다른 기관(「관할 경찰서장」→「관할 지구대장」), 요건 + 의무(「10명 이상의 서명으로 제출하여야 한다」). ⓒ 법의 취지 짐작(「징계받은 사람은 승진할 수 있다」). ⓓ 「언제나」「어떠한 경우에도」 같은 말이 들었거나 다른 보기보다 길이·말투가 튀는 것만으로는 아님(그 진술이 틀렸는지는 법·실무 지식으로 앎).

㉲ (나) 혼자 읽히지 않음 — 보기 문장에 앞 문장·다른 항·목록을 가리키는 말이 있는데 그 대상이 그 보기·발문 어디에도 글자로 없을 때만 적습니다. 아래 넷 가운데 하나여야 하고, 근거 칸에 그 말을 인용합니다.
① 지시어의 대상 없음 — 「이를」「그것」「이에」, 또는 「그·이·당해·같은·위」 + 이름(「그 기간」「그 금액」「당해 위원회」「같은 조」「이 경우」「본장의 죄」)이 가리키는 대상이 보기·발문 안에 없음. 문맥으로 짐작할 수 있어도 결함입니다(짐작은 면제 사유가 아님). 대상이 같은 보기 안에 있으면 결함 아님(「검사는 영장을 제시하고 그 사본을 교부하여야 한다」의 「그 사본」).
② 목록을 가리키는데 목록이 없음 — 「다음 각 호」「다음 각 기간」「다음 서류」「다음 사항」「각 목의 어느 하나」「가목 및 나목」인데 그 목록·목이 보기에 없음.
③ 그 조 안에서만 정한 줄임말의 대상이 둘 이상 — 「(이하 이 조에서 "위원회"라 한다)」처럼 그 조·장 안에서만 정한 줄임말을 정의 구절 없이 쓰고, 발문 법령에 같은 이름으로 불리는 서로 다른 대상이 둘 이상이라 어느 것인지에 따라 참·거짓이 갈림. 근거 칸에 그 둘을 댑니다.
④ 무엇을 정하는지가 통째로 빠짐 — 동사의 대상(무엇을 지정·신청·제출하는지)이 문장에 없어 진술이 무엇을 정하는지 알 수 없음(「지정하지 아니하는 경우에는 …」).
- 결함인 예(지어냄): 「위원장은 이를 지체 없이 공고하여야 한다」(① — 무엇을?) · 「그 기간은 1회에 한하여 연장할 수 있다」(① — 무슨 기간?) · 「신고인은 다음 서류를 첨부하여야 한다」(② — 목록 없음) · 위원회를 다섯 둔 법에서 「위원회는 위원장을 포함한 7명으로 구성한다」(③ — 어느 위원회?).
- 결함 아닌 반례(지어냄):
  ⓐ 발문 법령이 정한 줄임말 — 「이 법」「이 영」, 시행령·시행규칙 보기의 「법」「영」(그 하위 법령의 정의 조항이 모법을 「법」이라 정하므로 발문이 하위 법령 이름을 대면 「법」은 그 모법), 법 전체 줄임말과 정의된 용어(「(이하 "협회"라 한다)」의 「협회」): 예 발문 「○○법 시행령」 + 「시장은 법 제12조에 따른 신고를 받으면 7일 이내에 처리하여야 한다」 · 「협회는 회원의 보수교육을 실시하여야 한다」.
  ⓑ 지시어 없이 쓴 기관·직·절차 이름 — 그 법에 원장이 하나뿐일 때 「원장은 이사회의 의결을 거쳐 직원을 임명한다」 · 「심사위원회는 신청을 받은 날부터 30일 이내에 결정하여야 한다」: 그 이름이 무엇을 가리키는지 아는 것은 법 지식입니다. 단 ③ 에 맞으면 결함.
  ⓒ 앞 항의 주어가 빠진 문장 — 지시어가 없고 진술이 정하는 내용(누가 무엇을 하는지)이 문장으로 읽히면 결함 아님(「출석 요구에 응하지 아니한 때에는 관할 관청은 과태료를 부과할 수 있다」).
  ⓓ 조문 번호 인용(「제20조제3항에 따른 서면」 — 그 조의 내용을 아는 것은 법 지식) · 용어가 어려움.
  ⓔ 대상이 같은 문장 안에 낱말로 있는 지시어 — 뒤에 오는 이름·소유 관계·조문 번호로 매인 것 포함(「신고를 받은 경찰관은 그 신고의 내용을 기록하여야 한다」 · 「제8조를 위반한 자가 얻은 이익은 그 전부를 몰수한다」 · 「외국인이 그 나라의 여권을 제시하면」).
  ⓕ 판례 보기의 사건 역할 이름(「피고인」「원심」「검사」「피해자」)은 결함 아님. 「이 사건 ○○」「위 ○○」「같은 법」이 가리키는 것이 보기·발문에 없으면 ①.
  ⓖ 교재·매뉴얼 보기의 「이 매뉴얼」「본 지침」은 발문이 그 문서를 대면 ⓐ 와 같이 결함 아님, 대지 않으면 ①. 「아래 표」「그림 3」「앞의 사례」처럼 보기 밖의 표·그림·사례를 가리키면 ②. 표·목록 서식 기호가 남은 것은 뜻이 서면 결함 아님(뜻이 안 서면 ④).

㉳ (사) 지금 법·현행 실무와 다름 — 그 보기의 바탕이 지금 효력·현행과 다를 때만, 근거에 구체적 사실을 댑니다(참 보기뿐 아니라 거짓 보기의 바탕 조문이 시행 전이어도 결함 — 해설이 시행 전 글을 원문으로 가르침).
- 법령: 그 조문 자체가 지금 효력이 없음(폐지·개정 전 글·미시행 — 근거에 부칙 시행일).
- 판례: 그 판례가 뒤의 전원합의체 판결로 변경됨, 또는 판단의 바탕 조문이 개정되어 지금 그대로 적용되지 않음 — 근거에 변경 판결의 선고일·사건번호 또는 개정 조문과 시행일.
- 교재·매뉴얼: 서술이 지금 법·조직·제도·현행 실무와 다름 — 근거에 바뀐 법 이름·조문·시행일 또는 조직 개편 이름(지어낸 예: 「지방경찰청장은 관할 경찰서장을 지휘한다」 — 2021-01-01 시행 개편으로 「시·도경찰청장」).
- 결함 아닌 반례: 과거 사실을 과거로 서술한 문장(「○○년에 ○○제도가 처음 도입되었다」 — 서술 자체가 참) · 다른 법의 개편과 용어가 안 맞음(그 조문이 그대로면 참) · 판정자가 기억하는 옛 글과 다름 · 「요즘은 다를 것」 같은 근거 없는 의심.

㉴ (다)·(라)
- (다) 발문 주제와 어긋남 — 보기의 내용이 발문이 댄 법령·쟁점·단원·업무 밖일 때만: 발문이 법령 이름을 대면 그 법령(과 그 시행령·시행규칙) 밖의 다른 법령 내용 · 판례 발문이 쟁점을 대면 다른 쟁점의 판례 · 교재·매뉴얼 발문이 단원·업무를 대면 다른 업무의 서술. 발문이 넓으면(「경찰 업무에 관한」 · 과목 이름 「형법에 관한」 — 총칙·각칙 모두) 넓게 읽습니다. 근거에 그 보기가 어느 법령·주제인지 댑니다 — 확정하지 못하면 적지 않습니다.
- (라) 「풀이 근거가 틀림」은 판정자가 해설을 보지 않는 이 틀(rows = 발문·보기)에서는 쓰지 않습니다.

㉵ 먼저 풀기 · 근거 칸
- 차례 그대로(먼저 풀기 → 결함 판정). 풀이가 정답과 다른 것은 결함이 아닙니다(조율자의 재확인 목록으로만 쓰임). 「두 보기가 다 답이 될 수 있다」고 보면 그것이 (가) — 근거에 두 보기 글자와 ㉯ 의 어느 경우인지.
- 근거 칸은 표시한 보기 글자로 시작합니다(「C: …」 · 보기가 둘 이상이면 「B: …; D: …」 · 발문 결함이면 「발문: …」). 키는 닫힌 아홉 그대로.

㉶ 판정자 짝 · 임시 폴더
- A = Codex gpt-6.2-sol · B = Claude opus(서로 다른 모델 계열 — 독립). 같은 지시서 · 같은 행 · 서로의 파일을 보지 않음.
- 임시 폴더는 판정자별 전용(위 「입력 · 출력 · 임시 폴더」). 셋째 판정자를 붙이면 그 판정자도 자기 폴더(C)를 따로 씁니다.

## 절차(행마다, 반드시 이 차례)
1. 먼저 풀기: 발문·보기만 보고 정답 보기 글자(A~D 가운데 하나)를 고릅니다 → solved.
2. 결함 판정: 위 정의에 딱 맞는 코드만 모두 적습니다(없으면 빈칸). 하나라도 있으면 verdict 「결함」, 없으면 「통과」. 「라」는 쓰지 않습니다. 사실상 참이면 「가」만(「마」와 함께 적지 않음).
3. basis: 결함 행은 필수 — 표시한 보기 글자로 시작해 무엇이 어느 정의(㉯~㉴ 의 어느 경우)에 맞는지 한두 문장(보기 글을 짧게 인용, (바)는 진술 안 구절 인용, (사)는 시행일·판결·개편 이름). 통과 행은 빈칸 허용.

## 출력(한 파일, 모든 행, 줄마다 JSON — 닫힌 키 그대로, 키 추가 금지)
{"row_id": "<입력 그대로>", "solved": "<A|B|C|D>", "verdict": "<통과|결함>", "defects": "<코드를 쉼표로, 예 \"바\" · \"가,사\" · 통과면 \"\">", "basis": "<근거>", "judge": "<A-codex-sol | B-opus>", "model": "<gpt-6.2-sol | claude-opus-5-5>", "judged_at": "<UTC ISO, 예 2026-11-29T10:00:00Z>", "prompt_sha256": "<이 지시서 파일의 sha256sum>"}
- prompt_sha256 = 이 지시서 파일의 sha256sum 값(모든 줄 같음).
- 끝나면 python3 -I 로 자기 파일을 검사: 줄 수 = 입력 행 수, row_id 전부·중복 없음, solved ∈ A~D, verdict·defects 규칙(결함이면 코드 ≥ 1 · 코드 ∈ 가 나 다 마 바 사 · 「라」 없음 · 「가」와 「마」 동시 없음, 통과면 빈칸), 결함 행 basis 가 보기 글자(또는 「발문」)로 시작. 요약(통과/결함 수, 코드별 수)을 보고에 적습니다.
- 행을 묶어 처리해도 되지만 행마다 실제로 읽고 판정합니다. 기계적 규칙(정규식)으로 일괄 판정하지 않습니다.
```

④ **관문 뒤 흐름**(조율자)
- **판정 파일 키 = 원천마다 잎**: `trainset.exam_gen_gate.filled_path.<원천>` · `filled_sha256.<원천>`(`law`·`precedent`·`police_textbook`·`police_manual` — config 에 이미 있음, 지금 모두 null). **파일 하나 = 그 원천 시트의 판정자 A 줄 + B 줄 합본**(규칙판 D2-0796 꼴 — 법령 80 행이면 160 줄). 자리(설계 범위 안의 이름): `recipes/police/reviews/trainset/exam-gen-<원천 열쇠>-<시트 id 앞 12>.jsonl`(예 `exam-gen-law-8b067c3e94ab.jsonl`). 경로·sha 는 함께(한쪽만 → `review_mismatch`) · 적은 원천의 `trainset_exam_gen_<원천>` 만 「낡음: 설정 변경」.
- **명령 줄**: `pmodel run trainset_exam_gen_<원천> --limit 100000 --precheck-only` → `pmodel run trainset_exam_gen_<원천> --limit 100000`. 표본 소비자 실행이라 입력 시트·거짓 산출을 표본 사슬로 읽고(같은 기준 열쇠의 마지막 표본 — 법령은 `8b067c3e94ab`, 옛 `d7d05272c229` 는 묶음 `sft-exam@2` 라 관문의 묶음 판 대조가 거부), `--limit` 은 받은 거짓 문장 수 상한이라 큰 수 = 전부. 결과 = measure `trainset.exam_gen.review.by_kind.gen{rows, answer, easy, upper_answer, upper_easy, adopted, failed_on}` · 탈락이면 산출 0(`review_failed`).
- **남은 안건(이 회차 밖 — 다음 생성판 배선 회차)**: 시범 관문을 통과해도 그 산출은 표본이라 섞기(`sft_main` 등 — 전체 실행)의 입력이 될 수 없다(spine `input_is_sample`). §22.29 의 「통과 갈래만 전체 — 시범 시트를 `@v<N>` 로 고정해 다시 판정하지 않음」은 같은 까닭으로 막힌 길이다(examgen.md §20.9 ③ 끝 「같은 결함이 다른 곳에도」 ㉡). 통과 갈래를 섞기에 넣으려면 전체 실행 사슬(examgen 전체 → 전체 시트 → 판정 → exam_gen 전체)과 다시 판정할지(D2-0700 「시범 판정 통과 때만 넓힘」의 뜻)를 그 회차에 정한다.

⑤ **영향받는 도구**: 없음 — 이 절은 문서만(코드·tool.toml·types.toml·레시피·config 무변경). 생성 사슬 안의 모델 판정(examgen 묶음 `ega`·`egj`)은 EJ2 판 그대로이고 이 지시서는 시범 뒤 에이전트 판정자의 것이다. 낡음: 상태 변화 없음.
