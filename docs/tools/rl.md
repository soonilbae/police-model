# rl — 검증 가능한 보상 강화학습(GRPO) 도구 계약 (판 1 문안 · 2026-12-04 · contract-designer — 구현 전, tool.toml 없음)

> 설계 `docs/design/rl.md`(왜·경계·어긋남) · 사람 결정 **D2-0996** ④ · 재설계 `docs/plan/2026-12-03_redesign-google-pipeline.md` §10.4 S4-1~S4-7 · §10.7 S4-8 · 조사 `docs/research/2026-12-04_gemma-tuning-site-sections.md` §2.2·§6.2. **이 문서가 rl 의 값·검사·오류의 정본** — 설정 키가 생기면(§12 — 다음 회차) 값의 정본은 config 로 옮기고 이 문서는 키를 가리킨다. 수치 출처: ㉠ 이 회차가 코드·설정·산출에서 읽거나 셈 · ㉡ 원문(문서·장부)에서 읽음 · ㉢ 남에게 들음(옮기지 않음).
>
> **판 1.1(2026-12-04 — plan-reviewer 자동 리뷰 `work/codex/plan-review/20261204T075656Z/REPORT.md` 지적 4·5·「빠진 것」 반영)**: 숨긴 몫을 과제 id 가 아니라 **원문·문항 계보 묶음**으로 고정하고 출발 모델 자료와의 겹침을 기록(§5 `hidden-split-2`) · 멈춤 기본 = D2-0035 그대로 **관측 하락 즉시 멈춤**, 유의성 조건은 사람 결정 Q2-266 의 다른 안(§8) · 동기화 점검 ③ 의 0.9·0.2 문턱을 지우고 첫 점검에서 정상 동기화와 교체 누락의 측정 범위를 함께 내는 꼴로(§9) · 다섯 평가 몫 지문 목록의 **소비자 계약**(§3.1). 바뀐 자리마다 〔판 1.1〕.
>
> **판 1.2(2026-12-04 — 재리뷰 `work/codex/plan-review/20261204T080351Z/REPORT.md` 지적 4·5)**: 지문 목록 소비 조건을 「몫마다 항목 수 양수」에서 **몫별 전체 처리 집계 + 판 식별자**로 올리고, 교사 자료 생성·사전학습 담금질·강화학습이 같은 판을 참조하는지 대조(§3.1) · 동기화 점검 ③ 을 **같은 완성끼리 짝지은 비교**로, 상관은 분산이 있을 때만 보고(§9 ③ · §19 일치) · 유의성 안의 신뢰구간 = **계보 묶음 단위**(§8). 바뀐 자리마다 〔판 1.2〕.
>
> **판 1.4(2026-12-04 — 5차 리뷰 `work/codex/plan-review/20261204T082117Z/REPORT.md` · mix §54 정본 확정 D2-1008)**: 같은 목록 대조의 재료를 출발 SFT 혼합(overlay)의 목록 content_id 와 `near-allow` 허용 집합으로 바꾸고 selfrw 의 `null` 전달 기록은 건너뜀(§3.1) · 멈춤은 같은 측정점에서 「보상 상승 **그리고** 숨긴 정답 하락」이 함께일 때만(§8). 바뀐 자리마다 〔판 1.4〕.
>
> **판 1.3(2026-12-04 — 재리뷰 `work/codex/plan-review/20261204T080744Z/REPORT.md` 지적 1)**: 지문 목록 칸 이름을 생산자 eval §48 `leakprint` 의 것(`parts{<몫>: {suite, source_content_id, items, expected}}`)으로 맞추고, 「판」 = 목록 산출 content_id 로 바꿈(§3.1). 오류 `leak_list_version_mismatch` → `leak_list_mismatch`, 검사 `edges.leak_list_version_same` → `edges.leak_list_same` 하나로 합침.
>
> 판 1 범위: 명령 넷(`screen`·`preflight`·`grpo`·`grpo-keep`) · 알고리즘 GRPO(β 0 · 생성 한 번당 갱신 한 번) · LoRA 만 · 엔진 `own`(공용 엔진 + vLLM). 선호 최적화(DPO)·전체 매개변수 RL·μ > 1·TRL 엔진은 판 1 밖(값 이름만 두고 `param_value_not_implemented`).

---

## 0. 한 줄 요약

교사 SFT 병합 체크포인트(`init`)에서 새 LoRA 를 붙여, 혼합된 검증 가능 과제(`tasks` — `mixed_rl_tasks`)를 과제마다 G 번 표집하고 **eval 과 같은 추출 코드**로 정답·형식·파싱 보상을 매겨 GRPO 로 학습한다. 시작 전에 출발 모델로 과제를 선별하고(`screen`), 학습 중 숨긴 과제 몫이 떨어지면 멈춘다.

## 1. 결정 → 계약 대응

| 결정·설계 | 계약 자리 |
|---|---|
| S4-1 GRPO(검증 보상) · D2-0996 ④ | §7 손실 `grpo-1` · 파라미터 `algorithm` = `grpo`(판 1 유일) |
| S4-2 출발 = 교사 SFT **병합** 체크포인트 + 새 LoRA r16·α32·일곱 투영 | §2 `init`(checkpoint_hf 계열 — sft LoRA `final` 은 병합본이라 그대로 받음) · §7 `lora` |
| S4-3 보상 정답 +2.0 · 형식 +0.5 · 파싱 +0.5 · **답 파싱 = eval 추출 함수와 같은 코드** | §6 `rw-1` · 공용 검증기 `mcq-2`(pmodel-verify vf-5) · §13 시작 조건 「차분 대조 통과」 |
| S4-4 하이퍼(LoRA lr 5e-6~1.5e-4 시작 1.5e-4 · β 0 · 생성 4~8 · 완성 512~1,024 · 온도 1.0 · 예열 5~10% · 코사인 · 클립 0.1~0.5 · 1~2바퀴) | §7 · §12 설정 제안(고른 값과 까닭) |
| S4-5 프롬프트 = 교사 생성 기출꼴 + 12B 가 틀린 사람 문답 · 다섯 평가 몫 차단 | §3(과제 출처 — trainset·mix) · §5 선별 `sel-1` · §13 계보 검사 |
| S4-6 생각 켬 학습 · 길이는 보상·상한으로 | §4 표집 `thinking` · §6 형식 보상 · §9 ⑧ 잘림 보고 |
| S4-7 보상 해킹 감시 | §15 `rl.hacking` |
| S4-8 같은 출발 SFT 대 GRPO 를 생각 끔 299·감시로 · 생각 켬 참고는 잘림·추출 실패 병기 | §21 레시피 평가 단계(eval 이 함) |
| D2-0035 「보상↑·숨긴 정답 셋↓이면 즉시 중단」 · config `rl.stop_on_hidden_drop` | §8 `hidden-1`(〔판 1.1〕 기본 = 관측 하락 즉시 · 다른 안은 Q2-266) |
| config `rl.control_arms`(무작위·형식 보상 통제) | §6 파라미터 `reward_mode` |
| 계획 P10 「통과율 0/8·8/8 은 학습에서만 제외」 | §5 `sel-1` |

## 2. 명령 · 입력 · 출력

| 명령 | 하는 일 | 입력(역할: 타입) | 출력(역할: 타입) |
|---|---|---|---|
| `screen` | 출발 모델로 과제마다 G 번 표집 → 과제별 맞힌 수·잘림 수 | `tasks`: mixed_rl_tasks · `init`: checkpoint_hf(is_a 포함) · `verifiers`: verifier | `screened`: **rl_screen**(새) |
| `preflight` | 본 학습과 같은 파라미터로 몇 걸음 실제 학습 → 점검 ①~⑧ + 학습 계획 | 위 셋 + `screen`: rl_screen | `report`: **rl_preflight**(새) |
| `grpo` | GRPO 학습 | 위 넷 + `preflight`: rl_preflight(제어 입력 — 본 크기 필수, 배선으로) | `final`: checkpoint_native(병합 + `adapter/`) · `adapter`: lora_adapter · `trace`: **rl_trace**(새) · `rollouts`: **rollouts**(자리표시를 채움) |
| `grpo-keep` | `grpo` + 바퀴 끝 저장점(`epochs` ≥ 2 · `save_epoch` 필수) | 같음 | 위 넷 + `epoch_point`: checkpoint_native |

- 명령을 둘(`grpo`·`grpo-keep`)로 가르는 까닭: 산출 역할은 명령으로만 정해지고(끝남 판정이 레시피 outputs 의 모든 역할을 찾음 — sft `train-keep` 선례 · sft.md §42.22) 1바퀴 run 에는 저장점이 없다.
- `final` 과 `adapter` 를 함께 내는 까닭: 학습률이 낮은 갈래(1e-5 미만)는 병합본 bf16 반올림에 증분이 잘림(D2-0899·0900 — S3-7) → eval 은 학습률로 길을 고름(≥ 1e-5 병합본 · 미만 비병합 어댑터, sft 와 같은 규칙).
- 산출 역할 이름은 소비 역할 이름과 겹치지 않는다: 선별 산출 역할 = `screened`, 받는 쪽(`preflight`·`grpo`) 역할 = `screen`(spine 이 부모 `from` 을 산출 역할부터 찾는 함정 — trainset `bundle` 선례 GE145). 점검도 같음(산출 `report` · 소비 `preflight`).
- 받는 쪽: `final`·`epoch_point` → eval `evaluate`(생성 채점 — 299·감시 넷·생각 켬 참고) · `adapter` → eval `evaluate`(비병합 경로 `model_base` + `adapter` — eval.md §42) · `trace` → 결과 보고(보상 곡선·숨긴 정답 곡선 — 계획 P10 완료 조건) · `rollouts` → 사후 검사 `rl.reward_recompute`(보상 다시 셈)·data-engineer 표본 검수·보상 해킹 사례 표(논문). 아무도 안 쓰는 산출 없음.

## 3. 과제(입력 `tasks`)

- 타입 = `mixed_rl_tasks`(mix `rl` 명령만 생산 — K3). 기록 = `rl_tasks` 칸 + `meta.mix`. 보상 갈래 `meta.reward.family` ∈ config `rl.rlvr_rewards`(지금 `set_f1`·`exact_match` ㉠) + **`mcq`(새 — Q2-263 결정 뒤에만 혼합을 지남)**.
- **출처**(S4-5 — rl 은 과제를 짓지 않음):
  - (가) **기출꼴 객관식**: trainset 새 명령 `exam_rl`(§21)이 기존 기출꼴 지시학습 기록(`exam_sft_jsonl` — 규칙판 · `exam_gen_sft_jsonl` — examgen 거짓 보기판)과 앞으로의 교사 문제 생성 산출(respgen `qgen` — S1-6, 타입은 그 계약이 정함)을 **새 타입 `exam_rl_tasks`(is_a rl_tasks)** 로 바꿈 — 사용자 턴 = eval `render-7` 사용자 턴(§3 아래), `reward = {verifier_ref: "mcq-2", family: "mcq", expected: <정답 글자>, args: {options: [보기 글 넷]}}`.
  - (나) **사람 문답 열린 답**: trainset `build` 의 기존 `rl` 산출(원천별 — 정확 일치·집합 F1 검증기, 우연 정답률 0.25 미만만 — trainset.md §6.3).
  - 「12B 가 틀린」 거름은 과제를 지을 때가 아니라 **rl `screen` 이 출발 모델로** 함(§5) — 출발은 SFT 를 거친 12B 라 「그 모델이 틀리는 문항」이 GRPO 에 맞는 정의.
- **평가 누출 차단**(S4-5 = S1-7 과 같은 목록 — 개발 299 · 동결 개발 505 · 봉인 418·996·보조 1,000): 과제 생산자(trainset)의 보존 목록 경계(`split.*` 넷) + mix `rl` 의 차단 목록·**근접 지문 차단**(아래 §3.1 — 소비자 계약). 문항 글은 어느 단계에서도 읽지 않고 건수·길이만 셈.

### 3.1 〔판 1.1 · 판 1.3〕 다섯 평가 몫 지문 목록 — rl 이 소비자로서 요구하는 것

〔판 1.3 — 재리뷰 `work/codex/plan-review/20261204T080744Z/REPORT.md` 지적 1〕 생산자 계약 = **eval §48 `leakprint`**(다른 설계 회차 — 산출 역할 `leak_list` · 타입 `eval_leak_fingerprints` · `list.json` 의 `parts{<몫>: {suite, source_content_id, items, expected}}` · 사후 검사 `leak.parts_complete`), 혼합에서 빼는 쪽 = mix §54(판 15). rl 은 소비자라 **생산자의 칸 이름을 그대로** 쓰고 따로 정의하지 않는다(판 1.2 의 `list_version`·`suite_content_id`·`suite_items`·`processed_items` 는 지움 — 이름이 갈려 재현이 끊김). 칸 이름·몫 이름의 정본은 eval §48.

1. **어느 목록을 읽나**: rl 은 지문 목록을 제어 입력 **`leak_list`**(타입 `eval_leak_fingerprints`)로 받는다. 「판」 = **그 목록 산출의 content_id**(별도 판 이름 없음).
   - **전수 집계**(`inputs.leak_list_complete`): `list.json` 의 `parts` 에 다섯 몫(개발 299 · 동결 개발 505 · 봉인 418 · 봉인 996 · 보조 1,000 — 이름은 eval §48)이 모두 있고 몫마다 `items = expected`, 그리고 그 산출이 생산자 사후 검사 `leak.parts_complete` 를 지난 기록이 있어야 함. 「항목 수 > 0」 이 아니라 등식으로 봄(일부 문항이 빠진 목록 거부 — 재리뷰 080351Z 지적 4). 몫의 `source_content_id` 는 그대로 `rl.tasks.leak` 에 옮겨 적어 어느 승인 산출을 처리했는지 남김(봉인 몫 문항·묶음을 rl 이 열지 않음 — 수와 식별자만).
   - **같은 목록 대조**(`edges.leak_list_same` — 〔판 1.4〕 mix §54 확정(D2-1008)에 맞춤: 지문 검사 주체 = mix `near-allow`(허용 기록 집합)·`sft-overlay`(허용 기록만 남김) · respgen `selfrw` 는 검사 주체가 아니고 입력 혼합의 목록 content_id 를 **전달 기록**만 함): 아래가 모두 rl 의 `leak_list` content_id 와 같아야 함 —
     - (가) `tasks`(mix `rl`)의 resolved_config 입력 참조의 지문 목록 content_id(판 고정 검사의 재료 = resolved_config `params.<역할>.content_id` — 제어 입력은 부모가 아님).
     - (나) **출발 SFT 혼합**(`start_data` 의 mix `sft-overlay` 산출): measure `mix.near_block.list_content_id` = rl 의 `leak_list` **그리고** `mix.near_block.allow_content_id` = rl 이 새 제어 입력 **`start_allow`**(타입 `near_allow_ids` — 그 overlay 가 읽은 `near-allow` 산출)로 받은 산출의 content_id **그리고** 그 산출 `allow.json` 의 `list_content_id` = rl 의 `leak_list`. rl 은 `allow.json` 의 `allowed_ids_sha256` 을 `rl.tasks.leak` 에 옮겨 적음(허용 집합 해시 — 두 갈래 비교의 재료). overlay 의 `mix.near_block` 이 없으면(허용 집합 없이 만든 산출) `leak_list_mismatch`.
     - (나′) 그 overlay 의 부모 respgen `selfrw` 산출: **전달 기록**(`leak_list_passthrough`)이 있으면 = rl 의 `leak_list` · **`null` 이면 건너뜀**(입력 혼합에 목록이 없던 것 — 검사 주체가 아니므로 거부 사유가 아님). 판 1.3 의 「respgen resolved_config 에 목록이 없으면 거부」는 지움(정상 검사한 교사 자료까지 막던 결함 — 5차 리뷰 지적 1).
     - (다) 출발이 사전학습 계보(Q2-256 B 갈래 — 이식본)면 그 **사전학습 담금질 혼합**(지금 시범 명령 `blend-relevance` · 본 혼합이 `blend` 로 돌면 그 판에서 둘 다)의 `mix.near_block.list_content_id`.
     - 하나라도 다르거나, (가)(나)(다)에 칸이 없으면 `leak_list_mismatch`(input · 2). 결과: 지문 목록·허용 집합 없이 만든 교사 SFT 는 GRPO 출발이 될 수 없음 — 같은 목록·허용 집합으로 다시 만든 뒤(안전한 쪽으로 막힘).
2. **글 없음**: 목록 줄에 문항 글 칸이 있으면 거부(`inputs.leak_list_no_text` — 생산자 `leak.fields` 와 같은 뜻을 rl 이 다시 봄 · 봉인·개발 기출 글 읽기 금지 D2-0691·0692).
3. **누락 시 중단**: 위 1·2 가운데 하나라도 어기면(목록이 없음 · 몫이 빠짐 · `items ≠ expected` · 생산자 검사 기록 없음 · 글 칸 있음) 시작하지 않고 `leak_list_missing`(input · 2) — content_id 가 갈리면 `leak_list_mismatch`. `screen`·`preflight`·`grpo`·`grpo-keep` 모두.
4. **rl 이 다시 봄**: 숨긴 몫(§5)과 학습 과제의 사용자 턴에 **같은 지문 함수**(목록 `list.json` 의 `rules` 와 같은 규칙 — 공용 자리의 기계 사본, eval §48·mix §54 가 정함)를 돌려 적중이 0 이어야 함 — 아니면 `leak_residual`(human · 2, 산출 없음). 혼합 뒤 사본이 갈린 것을 잡는 이중 확인.
5. **어디에 남기나**: 혼합이 뺀 건수·길이는 **mix 의 measure**(mix §54 소관)에 있고, rl 은 그 값을 옮겨 적지 않고 지목만 함 — measure **`rl.tasks.leak`** = `{leak_list_content_id, parts{<몫>: {source_content_id, items, expected}}(생산자 칸 그대로), seen{tasks, start_overlay, start_allow, selfrw_passthrough(null 허용), blend}(대조한 목록 content_id), start_allow{content_id, allowed_ids_sha256}(〔판 1.4〕), mix_measure_ref(혼합 산출 content_id + measure 이름), residual{hidden, train}(rl 재확인 적중 — 0 이어야 함), checked_tasks, prompt_chars{p50, max}}`. 몫별 겹침 건수·길이의 정본은 mix 산출 하나(두 곳 기재 금지).
- **객관식 프롬프트 = 평가 렌더**(§10.8 「빠진 것」): `family = mcq` 과제의 사용자 턴 바이트 = `GEN_INST_V1` + `"\n\n"` + 질문 + 보기 줄(「A. 보기」 — eval `messages()` 와 같은 이음) + `ANS_INST_V1`(`ans-inst-1`). 지시 두 글의 정본은 eval(`genscore.py` ㉠) · `ans-inst-1` 정본은 trainset `doctasks.RL_TAIL`(eval 주석 ㉠) — rl·trainset 은 **사본 + sha 기록**, 계약 시험이 세 사본을 대조(eval `ANS_INST_SHA256_V1` 선례). 시작 전 검사 `prompt.render_same` 이 전수 대조(어긋나면 `input_invalid`), measure `rl.prompt_form`.

## 4. 표집(생성) — `screen`·`grpo` 공통

- 엔진: vLLM 0.28.0 오프라인(같은 프로세스 — 새 이미지 `rl` = `infer-vllm` 잠금 ∪ `train-hf` 잠금 · 두 잠금의 torch 2.13.0·transformers 5.19.0 이 같음 ㉠). 프롬프트 = 체크포인트 토크나이저의 채팅 틀로 사용자 턴 하나 + 생성 머리(eval `render-7` 과 같은 렌더 함수의 사본 — BOS 한 번 · 틀 인자는 등록부 `thinking.on_method`/`off_method` 선언).
- `thinking`: `on`(기본 — S4-6) | `off`(대조 갈래). 켬이면 시작 전 검사가 토크나이저 선언의 생각 칸 짝(`soc_token`·`eoc_token` — Gemma-4 `<|channel>`·`<channel|>` ㉠ respgen `engines/vllm.py` 239~245줄)을 요구.
- 표집 = 온도 `temperature`(1.0) · top_p 1 · top_k 없음 · 완성 상한 `completion_cap` · 멈춤 토큰 = 틀의 턴 끝(Gemma 106)과 eos(1)(조사 §2.5 「둘 다」) · **완성 토큰 id 를 돌려받아** `think-split-1`(pmodel-verify `think_split` 사본 — eval §47 · respgen 과 같은 규칙)으로 (답 글 A, 생각 칸 목록 T, 닫힘, 칸 수)를 가름.
- **표집 시드 규칙 `gen-seed-1`**: 완성 하나의 vLLM 요청 시드 = `sha256("pmodel-rl-gen-1|<seed>|<명령>|<step>|<task id>|<k>")` 앞 8바이트(부호 없는 정수 mod 2⁶³). 걸음 0 은 `screen`·`preflight` 의 몫 이름으로 갈라 같은 시드를 다시 쓰지 않음. 시드를 줘도 배치 구성·커널에 따라 글이 갈릴 수 있음(§11).
- 생성 배치 = 걸음의 완성 전부를 한 번에(장마다 엔진 하나 — §18).

## 5. 선별 `screen` — 규칙 `sel-1` · 숨긴 몫 `hidden-split-2`(〔판 1.1〕 계보 묶음)

1. **숨긴 몫 먼저 — 원문·문항 계보 묶음 단위**(〔판 1.1〕 지적 4 — 과제 id 로 가르면 같은 원문에서 파생한 다른 문항이 학습 쪽에 남아 숨긴 정답률이 일반화 지표로 약해짐. 다섯 평가 몫 차단(§3.1)과 **별개**의 일):
   - **계보 열쇠**: 과제마다 `meta.source_doc_id` · 객관식이면 보기마다 `meta.exam.options[].origin.doc_id`(규칙판·거짓 보기판 모두 원 문장 출처) · `meta.qa_ref.qa_id`(사람 문답 기록) · `meta.exposure_key` · `meta.group_id`(원천이 묶어 둔 문항 무리). null 은 빼고 셈.
   - **계보 묶음**: 열쇠를 하나라도 공유하는 과제끼리 이어 연결 성분을 만든다(합집합-찾기 — 같은 문서·같은 조문·같은 문답에서 나온 문항은 한 묶음).
   - **출발 모델 자료와의 겹침**: 제어 입력 **`start_data`**(출발 모델을 만든 지시학습 혼합 `mixed_training_jsonl` 과, 출발에 강화학습 이력이 있으면 그 `mixed_rl_tasks` — 여럿)에서 같은 계보 열쇠 집합을 모아, 묶음마다 겹친 열쇠 수를 셈. `start_data` 는 init 계보의 학습 자료 부모를 **빠짐없이** 담아야 함(`edges.start_data_lineage` — init manifest 의 학습 자료 부모 content_id ⊆ `start_data` · 아니면 `input_invalid`).
   - **고르기**: 묶음을 `sha256("pmodel-rl-hidden-2|<묶음 안 가장 작은 열쇠>")` 오름차순으로 세우고, **겹침 0 인 묶음부터** 끝에서 통째로 담아 과제 수가 `hidden_n` 이상이 될 때까지(묶음을 쪼개지 않음 — 그래서 실제 수 ≥ `hidden_n`). 겹침 0 묶음으로 모자라면 겹친 묶음을 같은 순서로 채우고 그 수를 표시. `hidden_n` 의 절반보다 큰 묶음 하나는 숨긴 몫에 넣지 않고 학습 쪽에 둠(한 원문이 숨긴 몫을 독차지하지 않게 — 그 수를 셈).
   - 숨긴 묶음의 과제는 **모두** 학습에서 빠짐(같은 계보가 학습에 남지 않음 — 사후 검사 `rl.hidden_lineage_disjoint`). 선별 결과·시드와 무관하게 정해지므로 같은 `tasks`·`start_data` 면 모든 갈래(본·통제)·모든 시드가 **같은 숨긴 몫**을 씀.
   - 기록: `rl_screen` 머리 `hidden{rule: "hidden-split-2", n, groups, keys_used{doc, qa, exposure, group}, overlap_with_start{groups, tasks, by_key{doc, qa, exposure, group}}, big_groups_skipped}` · measure `rl.hidden.overlap`(같은 값) — 숨긴 정답률은 **겹침 없는 과제 / 겹친 과제**로 나눠서도 냄(§8).
2. 나머지 과제마다 출발 모델로 G(= `generations`) 번 표집(학습과 같은 `thinking`·`completion_cap`·`temperature`) → 정답 수 `n_correct`(§6 정답 항 = 1 인 수 — 집합 F1 은 1.0 만 정답으로 셈) · 잘림 수 · 묶음 보상 표준편차.
3. **학습 과제 = `0 < n_correct < G`**(계획 P10 · v1 교훈 ②). 다 맞힌 과제(정답 신호 0)·다 틀린 과제(정답 신호 0 — 형식 항만 남음)는 학습에서 빼고 **평가에는 남김**(숨긴 몫 채점은 전부). 「12B 가 틀린 문항 우선」(S4-5)은 이 규칙으로 들어감(한 번이라도 틀린 문항만 남음).
4. 산출 `rl_screen` = 과제별 `{task_id, lineage_group, k, n_correct, n_truncated, n_format, reward_mean, reward_std, kept, why(kept | all_right | all_wrong | hidden)}` + 머리 `{init content_id, tasks content_id, start_data content_id[], leak_list content_id, generations, temperature, thinking, completion_cap, rule: "sel-1", hidden{…위 1 의 칸}}`. 완성 글은 싣지 않음(크기 — 글은 `logs/screen_samples.jsonl` 에 표본 32개만, 산출 밖).
5. `grpo`·`preflight` 는 `edges.screen_same`(선별의 init·tasks·start_data·leak_list·G·온도·생각·상한·hidden_n = 이 run 의 값)으로 대조. 다르면 `input_invalid`. 수율이 낮으면(걸음 0 미만) `param_invalid`(쓸 과제 < `prompts_per_step`).

## 6. 보상 `rw-1`

완성 하나에 대해(§4 의 A·T·닫힘·칸 수·잘림):

| 항 | 1 이 되는 조건 | 가중치(config) |
|---|---|---|
| **정답** `correct` | `mcq`: `mcq-2(A, options)` 가 고른 보기 = `expected`(= eval `extract-2` 와 같은 판정 — 답 줄 경로와 되돌림 경로 `extract-1` 둘 다 셈, eval 채점과 같음) · `exact_match`: 그 검증기 match · `set_f1`: F1 값(0~1 실수) | `reward.correct` 2.0 |
| **형식** `format` | 잘리지 않음 ∧ 답 글에 `answer-line-1` 답 줄 있음 ∧ (생각 켬: 생각 칸 **정확히 하나**·닫힘·답 글보다 앞 / 생각 끔: 생각 칸 0) | `reward.format` 0.5 |
| **파싱** `parse` | 검증기가 답을 과제 꼴로 읽음 — `mcq`: `mcq-2` 사유 `ok`(보기 하나 — `multi`·`none`·`abstain` 은 0) · 열린 답: 검증기 정규화 뒤 빈 답 아님 | `reward.parse` 0.5 |

- 총 보상 R = Σ 가중치 × 항. 정답이 되돌림 경로로 맞아도 정답 항은 1(eval 과 같은 채점), 형식 항은 답 줄이 없어 0 — 학습이 답 줄 꼴로 끌림.
- **통제 갈래** `reward_mode`(config `rl.control_arms` 에 이름이 있어야 받음): `verified`(기본 — 위 표) · `random`(R = 같은 분포의 무작위 — 과제·k 마다 `sha256("pmodel-rl-rand-1|<seed>|<step>|<task>|<k>")` 로 정답 항만 베르누이(그 묶음 출발 정답률), 형식·파싱 항 그대로) · `format_only`(정답 항 0, 형식·파싱만). 감시값·숨긴 몫은 모든 갈래가 같은 정의로 잼.
- 검증기 판·sha 는 과제 기록(`reward.verifier_ref`·`verifier_sha256`)과 받은 묶음(`verifiers`)이 같아야 함(`reward.verifier_in_bundle`) · 시작 전에 정답 꼴 글이 만점인지 전수(`reward.gold_passes` — 점검 ①).

## 7. 학습 `grpo-1`

- **이득**: 묶음(같은 과제 G 개) 안에서 Âᵢ = (Rᵢ − mean) ÷ (std + 1e-4)(원 GRPO — `adv_scale = group_std`). 묶음 안 R 이 모두 같으면 Â = 0(그 묶음은 기울기에 기여 없음 — 셈만 `rl.hacking.adv_zero_groups`).
- **손실**: β = 0(기준 모델 없음 — KL 항 없음 · 메모리 절약) · 생성 한 번당 갱신 한 번(μ = 1 — 비율 = 1 이라 자르기 ε 는 쓰이지 않음, `clip_eps` 는 μ > 1 판을 위한 자리) · L = − Σ_{완성 i, 토큰 t} Âᵢ · log π(토큰) ÷ (걸음의 완성 토큰 총수)(`loss_norm = token_global` — 완성마다 평균하면 긴 오답의 벌이 옅어지는 길이 치우침이 생김: Dr. GRPO·DAPO 의 지적 — 원문 확인은 researcher 몫). 생각 칸 안 토큰도 손실에 듦(S4-6). 프롬프트 토큰은 손실 밖.
- **표집·학습 불일치 보고**: vLLM 이 표집 때 낸 토큰 로그 확률과 학습 쪽 순전파 로그 확률의 평균 절대차를 걸음마다 기록(`rl.sync`). 보정(절단 중요도 표집)은 판 1 밖(`tis_cap` null 만 구현).
- **LoRA**: r 16 · α 32 · 일곱 투영(q·k·v·o·gate·up·down — `pmodel_train/lora.py` `TARGETS = all_linear` ㉠) · dropout 0 · B = 0 시작(첫 걸음 전 정책 = 출발 — 점검 ④) · 기반 동결 bf16. 옵티마이저 = AdamW(β₁ 0.9 · β₂ 0.95 · ε 1e-8 — sft `SFT_OPT_V1` 과 같은 계약 상수 `RL_OPT_V1`) · 가중치 감쇠 `weight_decay`(0.01 — 조사 §2.2 RL 열) · fp32 옵티마이저 상태(규칙 D2-0167 ② — 8비트 옵티마이저 안 씀) · 기울기 자르기 `grad_clip`.
- **일정**: 걸음 T = `epochs` × ⌊학습 과제 수 ÷ `prompts_per_step`⌋(바퀴마다 끝 나머지 버림) · 예열 `warmup_share` × T 올림(최소 1) → 코사인 → 바닥 `floor_share` × 정점. 바퀴 순서 = `sha256("pmodel-rl-order-1|<seed>|<epoch>|<task id>")` 오름차순.
- **걸음당 완성 수** = `prompts_per_step` × G — 장 수의 배수(장마다 같은 수를 생성·학습).

## 8. 숨긴 몫 · 멈춤 `hidden-1`(D2-0035)

- 걸음 0(출발)과 진행 몫 `hidden_every_share` 마다(그리고 마지막 걸음) 숨긴 몫 전부를 **생각 끔 · 탐욕 · 출력 상한 = eval `GEN_MAX_V1`(2,048 ㉠)** 으로 생성해 정답 항(§6)만 셈 — 평가 정본 조건과 같게(학습 생각 모드와 무관).
- 판정(점마다 — 〔판 1.1〕 지적 5): ① **보상 오름** = 그 측정점 직전 몫 창(마지막 `hidden_every_share` 몫 걸음)의 평균 보상 > 첫 몫 창의 평균 보상(D2-0035 의 「보상↑」을 재는 법 — 설계 · 첫 측정점은 두 창이 같아 언제나 「오름 아님」) ② **숨긴 정답 내림** — 규칙은 파라미터 `hidden_stop_rule`:
  - **`observed`(기본 — D2-0035 글자 그대로)**: 점 정확도 < 출발 정확도(관측 하락 하나라도). 
  - `significant`(Q2-266 의 다른 안 — 사람이 고르면만): (점 − 출발)의 짝 bootstrap 95% 구간 상한 < 0 — 〔판 1.2〕 다시 뽑는 단위 = **계보 묶음**(§5 1 — 같은 원문 문항은 함께 오르내리므로 과제 단위로 뽑으면 구간이 좁게 나옴) · 1,000 회 · 시드 `sha256("pmodel-rl-boot-1|<seed>|<step>")`. 기록용 구간(어느 규칙에서나)도 같은 단위.
  - 어느 규칙이든 구간·차·겹침 없는 과제만의 정확도는 **언제나 함께 계산해 기록**(판정에 안 쓰는 쪽도 — 사람이 보고 판단할 재료).
- **〔판 1.4〕 같은 측정점에서 ① 과 ② 가 함께 참일 때만 멈춤**(5차 리뷰 지적 3 — D2-0035 「보상↑·숨긴 정답↓」의 결합 조건): 숨긴 정답이 떨어져도 그 점에서 보상이 오르지 않았으면 멈추지 않고(기록·화면 표시만), 보상이 올라도 숨긴 정답이 떨어지지 않았으면 멈추지 않음. 멈출 때: 재개 상태를 쓰고 산출 없이 `rl_hidden_alarm`(human · 2). 판정 재료·결과는 `logs/hidden_judgment.json`(산출 밖), 측정값은 measure `rl.hidden`(`points[{step, acc, acc_no_overlap, acc_overlap, diff, ci}]`).
- **알아 둘 것**(Q2-266 재료 — **실측 전 추정** · 〔판 1.4〕 결합 조건 기준으로 다시 씀): 숨긴 몫 채점은 탐욕이라 같은 가중치면 같은 답이지만, 걸음마다 가중치가 바뀌어 경계 문항 몇 개가 뒤집히면 정확도가 0.5%p(200 문항) 단위로 오르내림. GRPO 가 제대로 돌면 학습 보상은 대개 오르므로(Google 예 ㉡ 조사 §6.2 — 정확도·형식 보상 상승) 결합 조건의 ① 은 첫 측정점 뒤 대부분의 점에서 참일 것으로 보이고, 그러면 멈춤 여부는 사실상 ② 가 정함. `observed` 에서는 진짜 하락이 없어도 출발보다 한 번이라도 낮게 찍히는 점이 나오면 멈추므로 멈출 **가능성이 있다** — 다만 연속 측정점은 서로 상관(가중치가 연속으로 변함)이라 10 점(첫 점 제외)이 독립 시행이 아니고, 보상이 평평한 구간에서는 ① 이 거짓이라 멈추지 않으므로 빈도는 실측 전에는 말할 수 없음. 첫 파일럿의 `rl.hidden.points`·보상 창 기록으로 실제 빈도를 잼(멈춤 = 사람 확인 한 번 — 학습을 버리지 않음, 아래 이어 가기).
- 이어 가기 = 사람이 보고 파라미터 `hidden_ack_until_step`(cache_ignore — 그 걸음까지 경보 무시)을 적고 같은 run 을 다시 돎(재개 상태에서 이어감). 멈춤 규칙(`hidden_stop_rule`)은 사람 결정 값(D2-0035 · Q2-266) — 설계가 고르지 않음. 문턱 수치(%p)는 어느 안에도 없음.

## 9. 출발 전 점검 `preflight` — 산출 `rl_preflight`

본 학습과 같은 파라미터로 `max(5, ⌈T ÷ 50⌉)` 걸음을 실제로 돌리고(가중치는 산출하지 않음) 아래를 잰다. 하나라도 실패면 산출 없이 `preflight_check_failed`(human · 2). 사람이 `pmodel decide` 로 승인해야 본 크기 `grpo` 가 읽는다.

| # | 점검 | 통과 조건 |
|---|---|---|
| ① | 보상 자기 점검 — 과제 **전수**: 정답 꼴 답 글(생각 켬이면 닫힌 빈 생각 칸 + 「답: <정답>」) → R = 만점 · 다른 보기 → 정답 항 0 · 답 줄 없는 글 → 형식 항 0 | 모두 |
| ② | 렌더 일치 — 객관식 과제 전수 사용자 턴 = §3 꼴(사본 상수 sha 대조) · 고정 문항 하나의 채팅 틀 렌더 = eval 렌더 규칙의 바이트 | 모두 같음 |
| ③ | **정책 동기화 `sync-1`**(v1 교훈 ① — 조용한 실패를 잡음 · 〔판 1.1〕 근거 없던 수치 문턱을 지움 · 〔판 1.2〕 짝지은 비교): 고정 완성 32개(출발 모델 표집)마다 토큰 평균 로그 확률을 세 길로 잼 — 학습 쪽 h · vLLM 에 **이번 걸음 어댑터를 끼운** v_swap · vLLM 에 **걸음 0 어댑터(B = 0)를 그대로 둔**(교체 누락을 일부러 만든 음성 대조) v_stale. 완성 i 마다: 잡음 바닥 e₀ᵢ = \|v₀ᵢ − h₀ᵢ\| · 변화량 Δhᵢ = h_Kᵢ − h₀ᵢ, Δswapᵢ, Δstaleᵢ · 오차 aᵢ = \|Δswapᵢ − Δhᵢ\| · bᵢ = \|Δstaleᵢ − Δhᵢ\|(교체 누락이면 Δstale 이 모두 0 에 가까워 bᵢ ≈ \|Δhᵢ\| — 상관 없이 정의됨) | **판 1 판정(§19 와 같은 문장)**: (ⅰ) **판정 가능** — 학습이 정책을 잡음보다 크게 움직였음: \|Δhᵢ\| > e₀ᵢ 인 완성이 과반(아니면 「판정 불가」로 실패 — 점검 걸음을 늘린 새 점검을 사람이 정함) (ⅱ) **같은 완성끼리 짝지은 분리** — 판정 가능한 완성에서 aᵢ < bᵢ 인 수가 부호 검정 한쪽 5% 를 넘음(동률 뺀 n 의 이항 꼬리 ≤ 0.05 — 동률이 없으면 32 가운데 22 이상 ㉠ 셈) 그리고 중앙값(bᵢ − aᵢ) > 0. **상관은 판정에 쓰지 않고**, 두 열 모두 분산이 0 보다 클 때만 보고(아니면 null + 사유 `zero_variance`). **측정 범위를 함께 보고**: 완성별 e₀ᵢ·aᵢ·bᵢ 의 p10·p50·p90 · 짝 이긴 수 · 판정 가능 수 — 첫 점검 값을 보고 설계자가 수치 문턱을 계약 상수로 정함(다음 판 · 그 전에는 점검 승인 때 사람이 범위를 봄) |
| ④ | 첫 걸음 = 출발 — B = 0 이라 걸음 0 의 어댑터 끼운 로그 확률 = 출발 모델 로그 확률 | 바이트 같음(학습 쪽) |
| ⑤ | 저장 → 재개 — 어댑터·옵티마이저 상태·걸음·바퀴 순서 자리가 같음 | 바이트 같음(표집 글은 비교 안 함 — §11) |
| ⑥ | 내보내기 꼴 — 작업 폴더의 병합본이 `checkpoint.lora_merged`·병합 왕복 `merge-rt-1`(sft.md §42.16 — 같은 함수 사본)을 지나고, 내보낸 어댑터가 `lora_adapter` 검사를 지나며 vLLM 이 그 어댑터를 실음 | 모두 |
| ⑦ | 장당 최대 메모리 · 생성 tok/s · 학습 tok/s · 어댑터 바꿔 끼우기 초 · 예상 장비 시간(= 걸음 × 실측 걸음 초 × (1 + 숨긴 몫 채점 몫)) | 메모리는 장 용량 × (1 − `headroom_share`) 안 — 나머지 보고 |
| ⑧ | 출발 분포(입력 `screen` 에서): 수율(학습 과제 몫) · 다 맞힘·다 틀림 몫 · 잘림 몫 · 이득 0 묶음 몫 | 보고 — 잘림 몫 > 0.2 또는 수율 < 0.2 면 `logs/preflight_flags.json` 에 「확인 필요」 표시(계약 상수 — 표시만, 막지 않음) |

- 학습 계획(같은 산출 `plan.json`): 학습 과제 수 · T · 예열 걸음 · 숨긴 몫 채점 걸음 · 걸음당 완성 수 · 완성 토큰 상한 합(= T × 걸음당 완성 × 상한 — 생성량 위 한계).
- `edges.preflight_same`(grpo 가 받으면): 점검의 tasks·init·screen content_id · 대조 칸 `generations`·`completion_cap`·`thinking`·`prompts_per_step`·`lora`·`num_gpus`·`placement`·`dtype` 이 같음. 일정 칸(`lr`·`warmup_share`·`epochs`·`reward_mode`·`seed`)은 대조하지 않음(점검은 장비·경로를 증명 — sft §11 과 같은 가름).

## 10. 산출

- `final`(checkpoint_native): 출발 가중치 + (α ÷ r) · B · A 를 fp32 로 더해 bf16 저장(sft LoRA `final` 과 같은 꼴 · `adapter/` 폴더 동봉) · `checkpoint.json.training = {kind: "rl", method: "lora", algorithm: "grpo", lora, adapter_sha256, reward_mode, thinking}` · 토크나이저·틀·생성 설정 = 출발의 바이트 그대로. 병합 검사 `checkpoint.lora_merged`(타입 requires — 기존).
- `adapter`(lora_adapter): `adapter/`(PEFT 꼴 — sft `train-adapter` 와 같은 꼴) + 기반 지목(= init content_id).
- `epoch_point`(grpo-keep): `save_epoch` 바퀴 끝 걸음의 병합본(final 과 같은 꼴 + `checkpoint.json.step`).
- `trace`(rl_trace): `trace.jsonl` 줄 = 걸음마다 `{step, epoch, prompts, completions, reward{mean, correct, format, parse}, reward_std_mean, adv_zero_groups, completion_tokens{p50, max}, thought_tokens{p50}, truncated, lr, grad_norm(자르기 전), clipped, sync_mismatch}` + 숨긴 점 줄 `{step, hidden{acc, n}}`(같은 파일 — `kind` 칸으로 가름) · `data_order.json` = `{seed, order_rule: "rl-order-1", tasks_in, hidden_n, tasks_train, epochs, prompts_per_step, generations, steps, dropped_tail[], epoch_order_sha256[]}`.
- `rollouts`(rollouts — 아키텍처 「E 꼴」): `rollouts/shard_*.jsonl.zst` 줄 = 완성 하나 `{task_id, step, epoch, k, seed, tokens{prompt, completion, thought}, truncated, channels{n, closed}, answer_text, thought_text, extract{path, reason, pick}, reward{correct, format, parse, total}, advantage, logp{vllm_mean, train_mean}}`. 프롬프트 글은 싣지 않음(과제 id 로 되짚음). 크기 위 한계 ㉠ = T × 걸음당 완성 × 상한 토큰(파일럿 어림 §18).

## 11. 결정성 · 재개

- **비결정이 기본**: 온도 1.0 표집은 시드를 줘도 배치 구성·커널에 따라 갈린다(eval §14.2 「같은 기계·같은 배치」에서만 결정적 — 학습 중에는 정책이 걸음마다 바뀌어 같은 배치를 보장 못 함). 그래서 약속은 「같은 열쇠 = 같은 설정·같은 입력·같은 시드 규칙」이고 **산출 바이트 같음은 약속하지 않음**. 다시 돌린 차이는 보상 곡선·숨긴 정답의 차로 보고(주장용 결과는 시드 둘 — §19).
- 기록: 시드 규칙(`gen-seed-1`·`rl-order-1`·`hidden-split-2`·부트스트랩 시드)·완성마다 시드(rollouts)·엔진 판(measure `rl.engine`)·`kernel_determinism`(`tolerance` 만 — 여러 장·생성 엔진이 있어 비트 고정 불가, sft §42.5 와 같은 값).
- 재개: `resume_every_steps`(cache_ignore — 최근 둘) · 상태 = 어댑터·옵티마이저·걸음·바퀴 순서 자리·난수 상태 · 이어 간 뒤 표집 글은 처음 돌린 것과 다를 수 있음(바이트 약속 없음 — 점검 ⑤ 는 상태 바이트만).

## 12. 파라미터 · 설정 제안(다음 회차 — 지금은 이 표가 값의 자리)

| 파라미터 | 꼴 · 판 1 구현 | 제안 값(config `rl.grpo.*`) · 까닭 |
|---|---|---|
| `tasks`·`init`·`verifiers`·`screen`·`preflight` | 참조 {ref, content_id, path} — spine 이 넣음 | — |
| `algorithm` | `grpo` | S4-1 |
| `engine` | `own`(구현) · `trl`(이름만) | design §2 |
| `thinking` | `on` \| `off` | `on` — D2-0996 ④ · S4-6 |
| `generations` (G) | int ≥ 2 | **8** — S4-4 범위 4~8 의 위 끝. 까닭 ㉠: 출발 정답률 0.6 인 문항에서 묶음 안 정답이 모두 같을(이득 0) 확률 = 0.6ᴳ + 0.4ᴳ → G 4 면 0.155, G 8 면 0.017(셈 ㉠) — 4지 객관식은 정답률이 중간에 몰려 G 를 키우는 값이 큼 |
| `completion_cap` | int | **1,024** — S4-4 범위 512~1,024 의 위 끝(생각 켬 잘림 위험 — design §4) |
| `temperature` | float > 0 | 1.0 — S4-4 |
| `lr` | float | **1.5e-4** — S4-4 시작값(범위 5e-6~1.5e-4) |
| `schedule` | {warmup_share, decay: cosine, floor_share} | {0.05, cosine, 0.0} — S4-4 예열 5~10% 의 아래 끝(Google 예 5% ㉡ 조사 §6.2) |
| `grad_clip` | float > 0 | **0.1** — S4-4 범위 0.1~0.5 의 아래 끝(시작 lr 이 범위 위 끝이라 자르기는 보수적으로) |
| `weight_decay` | float ≥ 0 | 0.01 — 조사 §2.2 RL 열 |
| `epochs` · `save_epoch` | int ≥ 1 · int(grpo-keep 만, 1 ≤ 값 < epochs) | 1(`grpo`) · 2 + `save_epoch` 1(`grpo-keep` — 1·2바퀴를 한 run 에서) — S4-4 1~2 |
| `prompts_per_step` | int(× G 가 장 수 배수) | **8**(걸음당 완성 64) — 조사 §2.2 RL 유효 배치 16~64(완성 수)의 위 끝 |
| `lora` | {r, alpha, targets, dropout} | {16, 32, all_linear, 0.0} — S4-2 |
| `reward` | {correct, format, parse} | {2.0, 0.5, 0.5} — S4-3 |
| `reward_mode` | `verified` \| `random` \| `format_only` | `verified`(통제는 갈래 run 마다) |
| `adv_scale` · `loss_norm` · `clip_eps` · `iterations` · `tis_cap` | `group_std` · `token_global` · 0.2 · 1 · null(판 1 은 이 값만) | §7 |
| `hidden_stop_rule` | `observed` \| `significant` | **`observed`** — D2-0035 그대로(사람 결정 값 · 바꾸려면 Q2-266) |
| `start_data` · `leak_list` · `start_allow` | 참조 목록 · 참조 · 참조(제어 입력 — 권리·parents 밖, 열쇠 안) | §5 1 · §3.1(`start_allow` = 출발 overlay 가 읽은 mix `near-allow` 산출 — 〔판 1.4〕) |
| `hidden_n` · `hidden_every_share` · `hidden_ack_until_step` | int(실제 수는 묶음 통째라 ≥ 값) · float · int?(cache_ignore) | 200 · 0.1 · null — 200 이면 출발 정답률 0.6 근처에서 95% 구간 반폭 약 ±6.8%p(셈 ㉠ 1.96 × √(0.24 ÷ 200)) |
| `seed` | int | 0 |
| `placement` | `colocate` \| `split` | `colocate`(§18) · cache_ignore(산출 뜻 불변 — 측정값에 기록) |
| `num_gpus` · `gpu_memory_gb` · `headroom_share` · `resume_every_steps` · `limit` | sft 와 같은 꼴(뒤 넷 cache_ignore · `limit` = 표본 걸음 상한 — spine `--limit`) | `compute.gpus` · `compute.*` 기존 잎 |
| `max_tasks` | int?(선별 전 학습 후보 상한 — sha 순 앞) | 파일럿 크기 = 사람 값 Q2-265 |
| `allowed_families` · `allowed_controls` | 문자열 목록 | config `rl.rlvr_rewards` · `rl.control_arms` 를 그대로(기존 사람 값 — 새 값 아님 · precheck `inputs.reward_family_allowed`·`params.reward_mode_allowed` 의 재료) |

- 설정 자리: `recipes/police/config/rl.yaml` 의 `rl.grpo`(새 덩이 — cf1 선언 한 줄 + 읽는 잎 `READ_NEW_KEYS`, 다음 회차) + 배선 스위치 `rl.grpo.ready: false`(도구 구현 전 run 을 건너뜀 — 사람 값 아님). 위 값 가운데 **사람 값은 `max_tasks`(파일럿 크기)뿐**이고 나머지는 재설계 §10.4 의 설계 범위(Google 표·예 그대로 또는 범위 안 선택 — 각 줄 까닭).

## 13. 시작 전 검사(precheck — 전수) · 시작 조건(도구 밖)

`inputs.types`(역할마다 타입 — tasks = mixed_rl_tasks 정확 · init = checkpoint_hf 계열 · screen = rl_screen · preflight = rl_preflight) · `inputs.not_sample`(표본 산출 거부) · `inputs.records_requires`(mixed_rl_tasks 의 requires — `reward.gold_passes` 를 rl 이 다시 돌림 · `reward.verifier_in_bundle` · `split.*` · `record.lineage`) · `inputs.reward_family_allowed`(과제 갈래 ⊆ config `rl.rlvr_rewards` — 파라미터 `allowed_families` 로 받음) · `init.declaration_present`(등록부 선언 — 생각 켬/끔 방법) · `init.lora_merged_ok`(init 이 LoRA 병합본이면 병합 검사 통과 기록) · `template.from_tokenizer`(채팅 틀 있음) · `template.channel_pair`(생각 켬이면 짝 선언) · `template.turn_end_eos` · `prompt.render_same`(§3 — 객관식 전수) · `render.consts_same`(지시 사본 sha) · `edges.screen_same` · `edges.preflight_same` · 〔판 1.1〕 `edges.leak_list_same`(〔판 1.4〕 tasks · 출발 overlay 의 `mix.near_block`(목록·허용 집합) · `start_allow` · selfrw 전달 기록(있을 때만 — null 건너뜀) · 담금질 혼합 = `leak_list`) · `inputs.leak_list_complete`(몫마다 `items = expected` · 생산자 `leak.parts_complete` 기록) · `inputs.leak_list_no_text`(§3.1) · `edges.start_data_lineage`(§5 1) · `params.reward_mode_allowed`(config `rl.control_arms` 에 그 갈래 이름 — `verified` 는 언제나) · `params.batch_divisible`(걸음당 완성 수 = 장 수 배수) · `params.steps_positive`(학습 과제 ≥ prompts_per_step) · `params.context_fit`(프롬프트 최대 + 상한 ≤ 엔진 문맥) · `params.save_epoch` · `params.implemented` · `upstream.revoked` · `rights.train_allowed`(tasks·init 의 권리 — carries_rights) · `env.engine_present`(vllm·torch·transformers 판 = 이미지 잠금) · `env.gpu` · `env.memory_fit` · `env.disk_free` · `output.dir_writable` · `output.by_key`.

**시작 조건(도구 밖 — 배선 스위치와 사람 판단)**: ① 공용 `mcq-2` 대 eval `extract-2` 차분 대조 시험 통과(또는 eval 이 같은 사본을 씀) ② Q2-263(객관식 RL 허용) 결정 ③ 출발 = 고른 교사 SFT(sftsel-1 — 그 run 의 `@approved` 지목) ④ §10.6 순서(전체 SFT 뒤) ⑤ 점검 승인. 스위치 `rl.grpo.ready` 를 사람·조율자가 켬.

## 14. 사후 검사 · 타입 문안(types.toml — **문안만**, 다음 회차가 시험과 한 커밋)

```toml
[types.rl_screen]   # 생산자 rl screen(docs/tools/rl.md §5)
status = "v1-draft"
provenance_class = "derived"
summary = "출발 모델로 강화학습 과제를 G 번 풀어 센 과제별 맞힌 수·잘림 수와 선별 결과(sel-1)·계보 묶음 숨긴 몫(hidden-split-2)·출발 자료 겹침"
files = ["screen.json", "tasks.jsonl"]
# screen.json = {init_content_id, tasks_content_id, start_data_content_ids[], leak_list_content_id, generations, temperature, thinking, completion_cap, rule,
#   hidden{rule: "hidden-split-2", n, groups, keys_used, overlap_with_start{groups, tasks, by_key}, big_groups_skipped}, counts{in, hidden, kept, all_right, all_wrong}}
# tasks.jsonl 줄 = {task_id, k, n_correct, n_truncated, n_format, reward_mean, reward_std, kept, why} — task_id 오름차순
checks = ["screen.shape", "screen.counts_balanced",   # 줄 수 = in · kept+all_right+all_wrong+hidden = in · why 닫힌 목록
          "screen.hidden_whole_groups"]                 # 숨긴 과제의 lineage_group 은 모두 통째로 숨김(같은 묶음의 과제가 kept·all_* 에 없음)
requires = []

[types.rl_preflight]   # 생산자 rl preflight(§9)
status = "v1-draft"
provenance_class = "derived"
summary = "강화학습 출발 전 점검 ①~⑧ 판정·측정값 + 학습 계획"
files = ["report.json", "plan.json"]
checks = ["preflight.rl_shape"]   # checks 열쇠·equipment 칸의 정본은 생산자 계약(rl.md §9) — 이 주석에 고정 목록을 적지 않음(sft_preflight 표기 어긋남 교훈)
requires = []

[types.rl_trace]   # 생산자 rl grpo·grpo-keep(§10)
status = "v1-draft"
provenance_class = "derived"
summary = "강화학습 걸음 기록 — 걸음마다 보상(항별)·이득 0 묶음·완성 길이·잘림·학습률·기울기 노름·동기화 차 + 숨긴 몫 점 + 데이터 순서"
files = ["trace.jsonl", "data_order.json"]
checks = ["trace.rl_shape",   # 걸음 줄 step 1 부터 빈틈없이 · 값 유한 · 줄마다 completions = prompts_per_step × generations · 숨긴 점 줄은 kind = hidden
          "trace.rl_order"]   # steps = epochs × ⌊tasks_train ÷ prompts_per_step⌋ · 마지막 걸음 줄 = steps(표본이면 sample_steps) · 바퀴별 칸 수 = epochs
requires = []

[types.rollouts]   # 자리표시를 채움 — 생산자 rl grpo·grpo-keep(§10)
status = "v1-draft"
provenance_class = "derived"
summary = "강화학습 표집 완성 기록 — 완성마다 시드·토큰 수·생각 칸·답 글·추출·보상 항·이득(프롬프트 글 없음)"
files = ["rollouts/shard_{idx:06d}.jsonl.zst"]
checks = ["layout.records_shards", "jsonl.parse_utf8", "rollouts.shape",   # 키 모두 · (task_id, step, k) 유일 · 보상 항 범위
          "rollouts.trace_agrees"]   # 걸음별 평균 보상 = trace 의 같은 걸음 값
requires = []

[types.exam_rl_tasks]   # 생산자 trainset exam_rl(§3 · §21)
status = "v1-draft"
is_a = "rl_tasks"
provenance_class = "derived"   # 입력이 생성분(exam_gen)이면 생산자가 synthetic 으로 적음 — 원천 타입을 따름
summary = "기출꼴 서술문 고르기 객관식 강화학습 과제 — 사용자 턴 = eval render-7 사용자 턴 · reward = mcq-2 · expected = 정답 글자 · args.options = 보기 글 넷"
files = ["records/shard_{idx:06d}.jsonl.zst"]
checks = ["exam.options_four", "exam.key_consistent",   # exam_sft_jsonl 과 같은 이름·같은 함수
          "rltask.render7_prompt",                       # 사용자 턴 바이트 = GEN_INST_V1 + 질문 + 보기 줄 + ANS_INST_V1(사본 sha 대조)
          "rltask.source_lineage"]                       # 기록마다 입력 기출꼴 기록 id 가 있고 보기·정답이 그 기록과 같음
requires = ["prompt.render_same"]   # 소비자(rl): 사용자 턴이 rl 의 렌더 상수 사본으로도 같음(상수 사본이 갈린 것을 잡음)
```

- `rl_tasks` 의 `reward.family` 주석에 `mcq` 추가 · `verifier` 의 `aliases` 에 `mcq: [mcq-2]`(vf-5 묶음) — 둘 다 Q2-263 결정과 같은 커밋.
- `mixed_rl_tasks`(지금 자리표시): mix.md §19.8 제안(뿌리 타입 · rl_tasks 칸 + `meta.mix` · requires `split.*`·`record.lineage`·`reward.verifier_in_bundle`·`mix.shares_recount`)을 그대로 채움 — mix 계약 소관이라 **mix 회차가 함**(§21). rl 쪽 요구는 그 목록 + 객관식이면 `prompt.render_same` 상속.
- rl 도구 범위 사후 검사(`[tool].check_prefixes` = `rl`): `rl.reward_recompute`(rollouts 의 답 글에 사본 검증기를 다시 돌려 보상 항이 같음 — 표본 아닌 **전수**) · `rl.hidden_disjoint`(숨긴 몫 ∩ rollouts 과제 = ∅) · 〔판 1.1〕 `rl.hidden_lineage_disjoint`(rollouts 과제의 계보 열쇠 ∩ 숨긴 묶음 계보 열쇠 = ∅ — 입력에서 묶음을 다시 지어 대조) · `rl.leak_residual_zero`(§3.1 4) · `rl.screen_rule`(학습 과제 = 선별 kept) · `rl.template_carried`(틀·토크나이저 = 출발 바이트) · `rl.no_absolute_paths` · 기존 `checkpoint.lora_merged`·`artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed`.

## 15. measures(모든 산출이 모든 이름을 실음 — 해당 없으면 null)

`rl.tasks`{in, hidden, kept, all_right, all_wrong, yield, by_family, by_source} · `rl.steps`{T, warmup, prompts_per_step, generations, run, save_point?(grpo-keep 만)} · `rl.reward`{start{mean, correct, format, parse}, end{…}, windows[10 몫 창마다 같은 칸]} · **`rl.hacking`**{format_only_wrong[창] · repeat{multi, answer_lines_gt1, ngram4_repeat}[창] · length{completion_p50, thought_p50, empty_thought, truncated}[창] · reward_std_mean[창] · adv_zero_groups[창] · choice_dist{picked{A…D}, expected{A…D}} · abstain[창]} · `rl.hidden`{n, rule(observed | significant), start_acc, start_acc_no_overlap, points[{step, acc, acc_no_overlap, acc_overlap, diff, ci}], overlap{groups, tasks, by_key}}(판정 결과는 logs) · `rl.tasks.leak`(§3.1 5) · `rl.prompt_form`{checked, same} · `rl.sync`{mismatch_mean[창]} · `rl.lora` · `rl.engine`{torch, transformers, vllm, placement, num_gpus, determinism} · `rl.throughput`{gen_tok_s, train_tok_s, step_seconds_p50, swap_seconds_p50} · `rl.screen`(screen 만) · `rl.preflight`·`rl.plan`(preflight 만). 문턱·판정 없음(멈춤은 §8 하나 — 판정은 logs).

## 16. 오류(recovery 재료 — tool.toml `[errors]` 는 구현 회차)

| 이름 | 갈래 · 종료 | 회복 문안 재료 |
|---|---|---|
| `param_invalid` · `param_value_missing` · `param_value_not_implemented` | param · 2 | 어느 칸이 왜 — 판 1 은 `grpo`·`own`·LoRA·μ 1 만, 걸음당 완성 = 장 수 배수, 쓸 과제 ≥ 걸음당 과제 |
| `input_missing` · `input_is_sample` · `input_invalid` | input · 2 | 승인된 전체 산출을 잇기 · 선별·점검이 같은 tasks·init·G·상한으로 만든 것인지 `pmodel show` 로 확인 |
| `reward_family_denied` | human · 2 | 과제 갈래가 config `rl.rlvr_rewards` 밖 — 객관식(`mcq`)은 사람 결정 Q2-263 뒤 그 목록에 더해야 받음 |
| `prompt_form_mismatch` | input · 2 | 객관식 사용자 턴이 평가 렌더와 다름 — 과제를 지은 trainset 판과 지시 사본 sha 를 확인, trainset `exam_rl` 을 같은 판으로 다시 |
| `model_declaration_missing` | human · 2 | 등록부에 생각 켬/끔 방법 선언이 없음 — ckpt 반입 등록부 확인 |
| `upstream_revoked` · `rights_action_denied` | human · 2 | 철회·권리 — 원천 권리 확인 |
| `engine_missing` · `gpu_unavailable` · `memory_insufficient` · `disk_insufficient` · `output_not_writable` | env · 3 | 이미지 `rl` 판 · 장 수 · `placement: split` 로 바꿔 점검을 다시(새 점검 run) |
| `preflight_check_failed` | human · 2 | 점검 번호별: ③ 동기화 실패면 어댑터 바꿔 끼우기 경로부터(조용한 오프폴리시 — 본 학습 금지) · ① 보상 자기 점검 실패면 검증기 판·과제 꼴 |
| `preflight_mismatch` · `resume_mismatch` | input · 2 | 같은 tasks·init·선별·대조 칸으로 만든 점검·재개 상태를 잇기 |
| `leak_list_missing` | input · 2 | 다섯 평가 몫 지문 목록이 없거나 혼합이 쓴 판과 다르거나 몫이 빠졌거나 글 칸이 있음 — 혼합(mix `rl`)을 지문 목록 최신 승인 판으로 다시 돌리고 같은 목록을 `leak_list` 로 잇기 |
| `leak_list_mismatch` | input · 2 | 강화학습 혼합·출발 SFT 혼합(overlay 의 목록·허용 집합)·사전학습 담금질 혼합이 서로 다른 지문 목록(content_id)을 참조하거나 overlay 에 허용 집합 기록이 없음(selfrw 전달 기록은 null 이면 보지 않음) — 같은 목록으로 그 산출부터 다시 만들기(`pmodel show` 로 각 산출의 resolved_config 지문 목록 참조 확인) |
| `leak_residual` | human · 2 | rl 이 다시 본 지문 대조에서 숨긴 몫·학습 과제에 적중이 남음 — 지문 함수 사본 판(mix·rl)을 맞추고 혼합부터 다시 |
| `rl_hidden_alarm` | human · 2 | 보상은 오르는데 숨긴 몫 정확도가 출발보다 떨어짐(규칙 `hidden_stop_rule` — 기본 관측 하락) — `logs/hidden_judgment.json` 과 `rl.hacking` 을 보고, 이어 가려면 `hidden_ack_until_step` 을 적고 같은 run 을 다시(재개 상태에서). 설정을 바꾸려면 새 run |
| `oom` · `nan_loss` | env · 3 / human · 2 | 걸음당 과제·상한 줄이기(새 점검) · 학습률 |
| `postcheck_failed` · `artifact_check_failed` · `internal_error` | — | 검사 이름 · 보상 다시 셈 불일치면 검증기 사본 판 |

## 17. 열쇠 · compat · 낡음

- 실행 열쇠 = 도구 소스 digest + 입력 content_id 전부 + 파라미터(cache_ignore 빼고 — `placement`·`gpu_memory_gb`·`headroom_share`·`resume_every_steps`·`hidden_ack_until_step`). 같은 열쇠면 끝난 산출을 다시 씀 — 다시 돌리려면 `--force`(비결정이라 새 content_id; 하류는 `@approved` 를 따름).
- 새 도구라 `[compat]` 없음(계약 판 1). 선별 산출(`screen`)은 정책 출발이 바뀌면(다른 SFT) 새 열쇠 — 낡음이 아니라 새 run.
- 뒤 단계가 앞 단계를 낡게 하지 않음: rl 은 sft·mix·trainset 산출을 읽기만 함.

## 18. GPU 배치 · 규모 어림

- 기본 `colocate`: 장마다 vLLM 엔진 하나(TP 1)와 학습 순위 하나 — 생성 동안 학습 순위는 대기, 학습 동안 vLLM 은 잠금(`sleep` — KV 버림·가중치 CPU 로)으로 메모리를 내줌(장이 쉬지 않음 — GPU 유휴 금지). 12B bf16 가중치 ㉡ 약 24GB 가 엔진·학습에 한 벌씩(β 0 이라 기준 모델 없음). 점검 ⑦ 이 장당 최대 메모리를 재고, 넘으면 `split`(생성 2장 · 학습 6장 — 걸음당 완성 수는 2·6 의 배수가 되게 다시 고름)으로 새 점검.
- 이 서버 GPU 0~3 은 Qwen3.5-122B 끝점 서빙과 겹침(pmodel.toml 주석 ㉡) — 8장 run 은 끝점을 내린 창에서.
- 생성량 위 한계 ㉠(파일럿 — 학습 과제 500 · 숨긴 200 가정): 선별 = 700 × G 8 × 상한 1,024 ≤ 5.7M 토큰 · 학습 1바퀴 = 수율 r × 500 ÷ 8 걸음 × 64 완성 × 1,024 ≤ 4.1M 토큰(r = 1 일 때) · 숨긴 몫 = 11 점 × 200 × 2,048 ≤ 4.5M 토큰. 시간은 점검 ⑦ 의 실측이 정본(이 문서에 tok/s 를 적지 않음 — 측정 전).

## 19. 실패 처분 · 대조 계획

- 점검 ③ 실패(동기화) → 본 학습 금지 · 구현 회차 재진입(어댑터 바꿔 끼우기 경로) — 엔진 대안(병합본 다시 싣기 · `split` 서버 꼴)은 설계자 재검토.
- 선별 수율 < 0.2 또는 잘림 > 0.2(점검 ⑧ 표시) → 사람 판단: 상한 올림 · 생각 끔 갈래 · 과제 출처 바꿈(어느 것이든 새 run).
- 숨긴 몫 경보(§8 — 기본 관측 하락 즉시, D2-0035) → 멈춤·사람 확인(구간·겹침 없는 과제 정확도를 함께 보고 이어 갈지 판단). 점검 ③(§9 와 같은 조건 — 〔판 1.2〕) 이 (ⅰ) 판정 불가(정책 변화가 잡음 바닥 안)이거나 (ⅱ) 같은 완성끼리 짝지은 분리(aᵢ < bᵢ 부호 검정 한쪽 5% · 중앙값 차 > 0)를 못 넘으면 → 본 학습 금지(상관은 보고만 — 분산 0 이면 null). 보상 해킹 감시값(§15)이 나빠지면 보고에 적고 사람이 판단(자동 처분 없음).
- 결과 해석: S4-8 표(생각 끔 299·감시 넷 — 같은 출발 SFT 대비) · 통제 갈래 대비 이득(`random`·`format_only` 보다 커야 「검증 보상의 효과」라 부름) · 주장용 결과는 시드 둘(파일럿은 하나) — 시드 둘 여부는 첫 파일럿 보고 뒤 사람(Q2-265 [3]).

## 20. 폐포 검사(이 회차 — 선언 사이)

〔판 1.1〕 제어 입력 둘(`start_data`·`leak_list`)의 생산자 = mix(sft·rl 혼합 — 있음) · 〔판 1.3〕 지문 목록 생산자 = eval §48 `leakprint`(문안 있음 — 다른 설계 회차, 구현 대기) · 칸 `parts{<몫>: {suite, source_content_id, items, expected}}` · 사후 검사 `leak.parts_complete` = rl `inputs.leak_list_complete` 의 재료(요구 ⊆ 생산자 검사 성립). 〔판 1.4〕 대조 재료 = mix §54(정본 확정 D2-1008)의 `mix.near_block{list_content_id, allow_content_id, final_ids_sha256}`(overlay·blend-relevance·rl) · `near_allow_ids` 의 `allow.json{list_content_id, allowed_ids_sha256}` · respgen 전달 기록(null 허용) — 요구 ⊆ 생산자 기록 성립. 구현 전에는 rl 이 `leak_list_missing` 으로 시작하지 않음. ① frozen 게이트 새로 없음(숨긴 몫 멈춤은 도구 안 경보 — 관문 아님). 결과 판정 재료(299·감시)의 생산자 = eval 생성 채점(있음) ② 입력 요구 ⊆ 생산자 검사: `mixed_rl_tasks` 의 `reward.gold_passes` = rl 자기 검사(점검 ①·precheck) · `reward.verifier_in_bundle` = mix `rl` 사후 검사(있음 ㉡ mix.md §24 ②) · `prompt.render_same`(새) = 생산자 trainset `exam_rl` 의 `rltask.render7_prompt` + rl precheck · `checkpoint.lora_merged` = rl postcheck · eval 이 받는 `final` 요구 = checkpoint_native 기존 requires(rl 이 postcheck 로 냄) ③ 단계 그래프: trainset `exam_rl`·`build` → mix `rl` → rl `screen` → rl `preflight` → rl `grpo(-keep)` → eval `evaluate` — 끊긴 간선 없음(아직 레시피 없음 — §21).

## 21. 다음 회차 목록(이 회차는 레시피·설정·types·코드를 고치지 않음)

**레시피**(`recipes/police/recipe.yaml` — 다른 설계자 회차 뒤):
- `trainset_verifiers` 새 run(vf-5 묶음 — `mcq-2` 포함) · `trainset_exam_rl_<원천>`(새 단계 · 명령 `exam_rl` · 입력 = 기출꼴 기록 승인 별칭 · 경계 재료 · `verifiers`).
- `mix_rl_grpo`(mix `rl` · tasks = trainset `build` 의 `-rl` 산출(사람 문답) + `exam_rl` 산출 · 차단 넷 · verifier).
- `rl_screen_gemma`(screen) · `rl_pre_gemma`(preflight) · 〔판 1.1〕 세 단계와 `rl_grpo_gemma` 모두 `start_data` = 출발 SFT run 이 받은 혼합 승인 별칭(출발에 강화학습 이력이 있으면 그 과제 혼합도) · `leak_list` = 혼합이 쓴 지문 목록과 같은 문자열 참조(mix §54 폐포 시험 — 레시피의 모든 `leak_list` 참조가 같은 문자열) · 〔판 1.4〕 `start_allow` = 출발 overlay 가 읽은 `near-allow` 산출 · `rl_grpo_gemma`(`grpo` — run `main` · `ctl_random`(Q2-265 [2] 추천) [· `ctl_format` — 켤지는 Q2-265] — `reward_mode` 만 다름 · `enabled_by: rl.grpo.ready`) · `ev_rl_grpo_gemma`(eval — 생각 끔 299 + 감시 넷 · 생각 켬 299 참고 두 줄(`think_max_new` = 1,024 · eval §47 값) · 같은 출발 SFT 의 같은 채점은 이미 있으면 재사용).
- 흐름 `research` uses · 출발 `init` = 고른 교사 SFT 의 승인 별칭(선택 뒤).
**설정**(`config/rl.yaml` — 주석 제안 먼저): `rl.grpo` 덩이(§12 값) · `rl.grpo.ready: false` · Q2-263 뒤 `rl.rlvr_rewards` 에 `mcq` · Q2-264 뒤 `rl.phases`.
**types.toml**: §14 문안 다섯(rl_screen · rl_preflight · rl_trace · rollouts · exam_rl_tasks) + rl_tasks·verifier 주석 + 새 검사 이름(`screen.*`·`preflight.rl_shape`·`trace.rl_*`·`rollouts.*`·`rltask.*`·`prompt.render_same`)의 공용 구현.
**tool-builder 범위(크기 어림)**:
1. pmodel-verify **vf-5**: `mcq-2`(eval `extract-2` 줄 그대로 — `read_marks`·`extract_fallback`·`_FINAL`·`ABSTAIN_WORDS`·표지 상수) · `think_split.py` · RELEASES 행 · 사전 검증 셋(검증기마다 40 이상) — **0.5~1일**.
2. trainset `exam_rl`(새 명령 · `exam_rl_tasks` · render-7 사용자 턴 · 사본 상수) — **1~2일**.
3. mix: `exam_rl_tasks` is_a 사본 한 줄 · `rl` 명령의 우연 정답률 문턱 처리(Q2-263 결과대로) · 근접 지문 차단을 `rl` 에도(mix §54 판 15 — 〔판 1.3〕 rl 쪽 요구 §3.1: 지문 목록(eval §48 `eval_leak_fingerprints`)의 content_id 를 resolved_config 에 · 지문 함수 공용 사본 자리 · 몫별 뺀 건수·길이 measure — respgen 교사 생성·mix `sft-overlay`·`blend` 도 같은 목록 content_id 를 resolved_config 에) — **1일**(다른 설계자 mix.md 소관 — 조율자가 문안 위치를 정함).
4. **rl 도구 판 1**(새 `tools/rl/`): tool.toml·파라미터 모델·precheck/postcheck·`screen`·`preflight`(①~⑧)·GRPO 고리(vLLM colocate·어댑터 바꿔 끼우기·이득·손실·일정)·숨긴 몫·measures·rollouts·내보내기(병합 + 어댑터 — pmodel-train 사본)·재개 · 이미지 `rl`(두 잠금 합집합 — 오프라인 해소 확인) — **2~3주**(재설계 §5 어림과 같음). 첫 GPU 회차 = 점검 ③.
5. eval: 다음 판(EV-think)에서 genscore 의 `extract-2`·생각 칸 분리를 pmodel-verify 사본(`mcq-2`·`think_split`)으로 바꿈 + `[compat]`(바이트 같음 증거) — eval.md 소관(다른 설계자 §47 과 합칠지 조율자).
**test-engineer 시험 목록**:
- `mcq-2` ↔ eval `extract-2` **차분 대조**: (가) 두 함수의 문서 예·적대 표본(표지 둘·기권·답 줄 없음·보기 글 되풀이·원 숫자·가나다) (나) 열린 감시 벤치 생성 채점 결과 줄의 출력 글 전수(봉인·개발 기출 결과는 쓰지 않음 — 글을 읽지 않는 규칙) → 불일치 0.
- `think_split` ↔ respgen `split_channel` 같은 id 열 같은 결과.
- 렌더: 객관식 과제 사용자 턴 = eval `messages()` 결과(세 사본 sha).
- 보상 `rw-1` 표 전 칸(정답·형식·파싱 × 켬/끔 × 잘림) · `random`/`format_only` 정의 · 이득 0 묶음.
- `sel-1`·`hidden-split-2`: 숨긴 몫이 선별·시드와 독립(같은 tasks·start_data → 같은 숨긴 id) · 같은 원문(문서·보기 출처·문답·노출 열쇠)을 공유하는 과제가 학습·숨긴 몫에 갈라 들지 않음 · 겹침 0 묶음 먼저 · 큰 묶음 건너뜀 · 0/G·G/G 제외 · `start_data` 가 init 학습 부모를 빠뜨리면 거부.
- 지문 목록 소비(§3.1): 없음·다른 판·몫 빠짐·글 칸 있음 → `leak_list_missing` 네 갈래 음성 대조 · 사본 갈림 → `leak_residual`.
- 멈춤 규칙 두 안: 같은 숨긴 정확도 열에서 `observed` 는 멈추고 `significant` 는 안 멈추는 경우 하나씩.
- 점검 ③: 정상 경로는 분리 조건 통과 · 교체 누락 손잡이(`PMODEL_RL_BREAK=no_swap`)면 aᵢ ≈ bᵢ 라 짝 분리 실패 · Δstale 이 모두 0 이어도 판정이 정의됨(상관 null + `zero_variance`) · 정책이 안 움직인 경우(lr 0 손잡이) 「판정 불가」로 실패 · 보고에 완성별 e₀·a·b 분위 칸.
- 〔판 1.3·1.4〕 지문 목록: 한 몫이 `items ≠ expected` 이거나 몫이 빠지거나 생산자 `leak.parts_complete` 기록이 없음 → `leak_list_missing` · 목록 content_id 가 tasks·출발 overlay·`start_allow`·담금질 혼합 가운데 하나라도 다름 또는 없음 → `leak_list_mismatch` · **selfrw 전달 기록이 null 이면 통과(음성 대조: 같은 자료에서 null 을 거부하지 않음)**, 값이 있고 다르면 거부 · 생산자 칸 이름(eval §48) 고정물을 그대로 읽음 · 유의성 안의 구간이 계보 묶음 단위로 뽑힘(같은 묶음 과제가 함께 뽑힘).
- `grpo-1` 손실: 작은 가짜 모델에서 손으로 셈한 기울기와 일치 · β 0 에서 기준 모델 안 실음 · 프롬프트 토큰 손실 밖.
- 점검 ③ **음성 대조**: 어댑터를 바꿔 끼우지 않는 손잡이(`PMODEL_RL_BREAK=no_swap`)에서 ③ 이 실패.
- 점검 ④·⑤ 바이트 · `rl.reward_recompute` 음성 대조(보상 한 칸 바꿈 → 실패) · 숨긴 몫 경보(가짜 보상↑·정확도↓ 열 → `rl_hidden_alarm`, ack 로 이어감).
- cf1(`NEW_KEYS_SINCE_BASE` — `rl.grpo` · `READ_NEW_KEYS` 잎) · 레시피 시험(새 단계·스위치·`reward_mode` 갈래가 같은 입력).

## 22. 영향받는 도구(조율자가 구현자에게 통지)

pmodel-verify(vf-5) · trainset(새 명령 `exam_rl`) · mix(`rl` 명령 — is_a·문턱·근접 차단 · 〔판 1.3〕 `sft-overlay`·`blend`·`rl` 이 지문 목록 content_id 를 resolved_config 에) · respgen(〔판 1.4〕 검사 주체 아님 — 입력 혼합의 목록 content_id 를 전달 기록만, 없으면 null — 지문 목록 계약 회차와 함께) · eval(다음 판에 공용 사본 — 그 전까지 차분 대조) · rl(새) · spine 없음 · sft 없음(통제 갈래 `same_data_sft`·`rejection_sampling_sft` 는 기존 sft `train` 을 새 혼합으로 — 배선만).

## 23. 설계 범위 안의 결정(장부 재료 — 조율자 기록)

① 엔진 = 공용 엔진 + vLLM(TRL 아님 — 까닭 다섯, design §2) ② 「12B 가 틀린 문항」 = 출발 모델 G 표집의 `0 < 맞힘 < G`(계획 P10 규칙과 합침) ③ 〔판 1.1〕 숨긴 몫 = 계보 묶음 통째(겹침 0 묶음 먼저 · 선별과 독립) · 출발 자료 겹침 기록 · 생각 끔 탐욕 채점 · 「보상↑」 = 창 평균 비교(멈춤 규칙 자체는 사람 값 — D2-0035 기본, Q2-266) · 동기화 점검은 음성 대조와의 분리 + 측정 범위 보고(수치 문턱은 첫 실측 뒤) ④ 보상 정답 항은 eval 채점과 같게 되돌림 경로 포함, 형식 항은 답 줄 경로만 ⑤ 손실 정규화 = 걸음 전체 토큰 평균 · 이득 = 묶음 표준화 ⑥ G 8·상한 1,024·클립 0.1·걸음당 과제 8·예열 5% 를 범위 안에서 고른 까닭(§12) ⑦ 산출 = 병합본 + 비병합 어댑터 둘(학습률로 eval 길 가름) ⑧ `grpo`/`grpo-keep` 두 명령(역할 고정) ⑨ 바이트 결정성 약속 없음 · 시드 규칙 기록 ⑩ 객관식 과제 타입을 `rl_tasks` 의 하위 타입으로(trainset `build` 산출 바이트 보호) ⑪ 공용 추출 자리 = pmodel-verify `mcq-2`(eval 은 다음 판까지 차분 대조).

## 24. 사람이 정할 것 → `docs/decisions/open.md`

Q2-263(4지 객관식을 강화학습에 넣을지 — D2-0501 ① 「우연 정답률 0.25 이상 제외」와 충돌) · Q2-264(강화학습 단계 순서 — `rl.phases` 대 S4-1) · Q2-265(첫 GRPO 파일럿 크기 · 켤 통제 갈래 · 시드 수) · 〔판 1.1〕 Q2-266(숨긴 몫 멈춤 규칙 — 관측 하락 즉시(D2-0035 그대로·기본) / 유의한 하락에서).
