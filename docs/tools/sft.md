# sft — 지시학습 도구 계약 (판 1 문안 S0 · 2026-11-21 — 구현 대기)

> 근거: 장부 **D2-0579**([1] 두 갈래 · [2] 응답 꼴 「짧은 근거 + 마지막 줄 `답: …`」 · [5] 지시학습 멈춤 기준 · [6] 생각 모드 주 채점 끔 · 그 밖 추천 — 체크포인트 저장 끝 토큰 확인·공식 지시 출발 학습률 탐침 1e-6 포함·분량 수만 행 이하) · **D2-0584**(② B1 도 배포 후보 · ③ 재작성 자료를 B0·B1·C 가 함께 · ⑥ C 분량 상한 30,000) · **D2-0588**(① B1 에도 강화학습) · **D2-0590·D2-0592**(시범 학습 방식 2×2 — 전체/LoRA × 전체/LoRA, 되새김 0, 시드 둘, C 지시학습 LoRA 고정) · **D2-0593**(모델 후보는 config 에서만) · **D2-0594**(2×2 는 주 모델로만) · D2-0045(SFT 템플릿 `{% generation %}` 필수) · D2-0127 ②·D2-0167 ②(전체 매개변수 원칙·옵티마이저 메모리 절감 금지 — LoRA 예외는 D2-0590) · D2-0048(다른 단계 상태 불변) · D2-0049(설정값은 config 한 곳).
> 설계 정본이던 곳: `docs/design/two-lines-post-training.md` §4(멈춤 기준·파일럿·분포 격차)·§5(생각 모드)·§6.2(끝 토큰)·§7.1a(2×2)·§7.1b(LoRA 지시학습 경로) — **이 문서가 그 절들을 도구 계약으로 옮긴다. 겹치면 이 문서가 이긴다.** 사전학습 쪽 대응 계약은 `docs/tools/cpt.md` §15(엔진·preflight·재개·망각 경보)·§15.24(LoRA) — 같은 규칙은 가리키고 다른 점만 적는다.
>
> 이 문서는 **계약 문안**이다. `tools/sft/`(tool.toml·`[parameters]`·코드)·types.toml 새 타입·레시피 단계·config 실키는 구현 회차 S1~S5 가 시험과 한 커밋씩 넣는다(§19 — 구현 전 tool.toml 을 두면 계약 시험이 구현 몫으로 실패한다). 수치 표기: ㉠ = 이 회차가 셈 · ㉡ = 계약·분석 원문에서 읽음 · 어림 = 가정을 밝힌 계산(정본은 preflight `plan.json`). **2026 기출 문항 내용은 이 문서·설정·산출·보고 어디에도 싣지 않는다.**

---

## 0. 한 줄 요약

mix 가 낸 지시학습 혼합(`mixed_training_jsonl` — respgen 재작성 응답이 들어간 채팅 꼴)을 받아, **출발 체크포인트의 채팅 틀(생각 끔 렌더)로 토큰화하고 assistant 응답 토큰(턴 끝 토큰 포함)에만 손실**을 두어 전체 매개변수 또는 LoRA 로 학습하고, 평가·강화학습이 그대로 읽는 체크포인트(`checkpoint_native` — 채팅 틀 선언·끝 토큰 목록 보존)를 낸다. 공식 지시 모델 출발(C)은 학습 중 지점마다 망각 문항(eval `probe` 산출)으로 일반 능력을 재서 2%p 넘게 떨어지면 멈추고, 기반 출발(B0·B1)의 본 학습은 5% 파일럿의 개발 기출 결과가 공식 지시 모델보다 5%p 넘게 낮으면 시작 전에 사람 확인을 요구한다.

## 1. 결정 → 계약 대응

| 결정 | 계약 자리 | config(값의 정본) |
|---|---|---|
| D2-0579 [2] 응답 꼴 | 이 도구는 응답을 고치지 않음 — 재작성은 respgen(`docs/tools/respgen.md`), 혼합은 mix. 이 도구는 받은 응답을 **그대로 학습 표적**으로(§4) | `sft.response_form`(읽는 쪽 respgen) |
| D2-0579 [5] 멈춤 기준 | §8.1(C — 학습 안 망각 경보) · §8.2(기반 출발 파일럿 확인) | `sft.alarm.instruct_start.*` · `sft.alarm.base_start_pilot.*` |
| D2-0579 [6] 생각 끔 | §4.2 — 학습 렌더 = 평가 `render-7` 의 프롬프트 쪽(빈 생각 구간은 프롬프트 쪽, 손실 없음) | 등록부 `thinking` 선언(체크포인트 `declaration`) |
| D2-0579 그 밖 — 끝 토큰 | §10 `checkpoint.eos_preserved` + `sft.turn_end_eos` | — |
| D2-0579 그 밖 — C 학습률 탐침 1e-6 포함 | §7 C 줄(학습률 = run 파라미터 하나, 탐침 점마다 단계 하나) | `sft.instruct_start.lr_probe`(LoRA 로 바뀐 뒤 점은 Q2-221) |
| D2-0584 ⑥ C 분량 30,000 | mix 가 S_C 를 뽑음(MX-rw) — 이 도구는 받은 혼합 전부 | `sft.instruct_start.max_records` |
| D2-0590·D2-0592 2×2 · C LoRA | §6.2 LoRA 경로(설계 §7.1b 를 옮김) · §7 갈래 표 | `sft.lora_arm` · `sft.instruct_start.training_method`·`adapter` |
| D2-0593 모델 후보 config 에서만 | 도구는 모델 이름을 모름 — 입력 체크포인트의 선언·모양만 읽음, 틀 표는 틀 sha256 열쇠(§4.3) | `base_model.*`(레시피 배선만 읽음) |
| D2-0045 `{% generation %}` 필수 | §4.3 표시 틀(공식 틀 + `{% generation %}` 표시) — 손실 가림의 정본, 문자열 차분과 이중 대조 | `sft.generation_template_required`(이 도구가 읽음) |
| D2-0127 ②·D2-0167 ② | 전체 학습이 기본, LoRA 는 2×2 의 (2)(4)·C 만 · 어댑터 Adam fp32 | `base_model.training_method`(full) |

## 2. 하는 일 · 하지 않는 일

- **한다**: 채팅 틀 렌더·토큰화·손실 가림 · 묶음(패킹 — 기록 경계 주의 차단) · 전체/LoRA 학습 · 재개 · 학습 안 망각 경보(C) · 파일럿 확인(기반 출발 본 학습) · 체크포인트 내보내기(끝 토큰·선언·틀 보존) · 출발 전 점검(`preflight`).
- **하지 않는다**: 응답 재작성(respgen) · 혼합·몫·차단 대조(mix — 이 도구는 mix 의 보증을 manifest 로 확인만) · 생성 채점(eval — 지시학습 뒤 모델의 주 채점은 eval `render-7`) · 병합 갈래(chat vector — D2-0581 보류, 진단은 cpt `chatvec`) · 강화학습(rl — RL0) · 다른 단계 산출을 고치거나 다시 돌리는 일(D2-0048) · 설정을 스스로 바꾸거나 학습을 스스로 끝내는 일(경보는 멈추고 사람 확인).

## 3. 명령 · 입력 · 출력

명령 둘 — `train`(모든 지시학습 run: B0·B1 본 학습, 기반 출발 파일럿, 시범 짧은 지시학습, 학습 곡선, C) · `preflight`(출발 전 점검). 둘 다 같은 엔진·같은 파라미터 꼴(점검은 「본 학습과 같은 설정으로 짧게」라야 뜻이 있으므로 — cpt §15.2 와 같은 까닭).

| 명령 | 입력(역할: 타입 · 필수) | 산출(역할: 타입) |
|---|---|---|
| `train` | `records`: mixed_training_jsonl(하나 · 예 · carries) · `init`: checkpoint_hf(is_a 하위 포함 — ckpt import·cpt `final`/`merged`·sft `final`) **또는** `init_points`: checkpoint_series(cpt 평가 지점 묶음 — 학습 곡선, 파라미터 `init_point_tokens` 로 한 지점) — 둘 중 정확히 하나 · `chat_source`: checkpoint_hf(기반 출발이면 예 — 짝 공식 지시 모델의 반입 산출, §4.1) · `probe`: forgetting_probe(공식 지시 출발이면 예 — §8.1) · `preflight`: sft_preflight(선택 — 주면 대조 §11, 본 크기 단계는 배선으로 필수) · `pilot_model`: checkpoint_native · `pilot_results`: eval_results 여럿 · `reference_results`: eval_results 여럿(셋 함께 — 주면 파일럿 확인 §8.2) | `final`: checkpoint_native · `trace`: **sft_trace**(새 — §14) |
| `preflight` | `records` · `init`/`init_points` · `chat_source` · `probe`(선택 — 주면 ⑨) | `report`: **sft_preflight**(새 — §14) |

- **parents·권리**: `final`·`trace` 의 parents = `records`·`init`(또는 `init_points`)·`chat_source`(토크나이저·틀·생성 설정 파일이 산출에 실림 — 권리 최솟값 전파 대상). `probe`·`preflight`·`pilot_*`·`reference_results` 는 **제어 입력**(권리·parents 밖 — cpt 의 `probe`·`preflight` 와 같음). 출력 이름이 `records` 를 쓰지 않아 소비·산출 역할 이름이 겹치지 않는다(spine 은 소비 역할 이름을 파라미터 이름으로 씀).
- **명령별 산출만**(spine 선택 산출은 `when = {adapter_in}` 하나뿐 — cpt §15.2): `train` 은 언제나 `final`·`trace` 둘. **평가 지점 묶음(`points`)은 내지 않는다**(설계 범위 — §8.1 의 경보는 학습 안에서 재고, 지시학습 뒤 모델의 생성 채점은 `final` 로 eval 이 함. 지점을 eval 로 생성 채점해야 하면(Q2-225 (나)) 새 명령으로 역할을 더함).
- **정확히 하나만 받는 입력**: `records` 둘 이상 → `input_invalid`(혼합은 mix 한 곳 — 여러 혼합을 이 도구가 다시 섞지 않음). `records` 타입이 `mixed_training_jsonl` 밖(예 `sft_jsonl`·`sft_rewritten_jsonl` 직접) → `input_invalid`(차단·몫 대조를 거치지 않은 자료로 학습하지 않게).

## 4. 학습 자료를 토큰으로 — 채팅 틀 · 생각 끔 · 손실 가림 · 끝 토큰

### 4.1 틀의 출처

| 출발 | 틀·토크나이저·생성 설정 | 판정자 |
|---|---|---|
| 공식 지시 모델(C — `init` 의 `checkpoint.json.declaration.chat_template = from_tokenizer`) | `init` 의 것 그대로 | 체크포인트 선언 |
| 기반 모델·CPT 체크포인트(B0·B1·2×2·학습 곡선 — 선언 `none` 또는 없음) | **`chat_source`**(짝 공식 지시 모델 반입 산출)의 `tokenizer/`·`model/generation_config.json`·`declaration`(chat_template·thinking)을 바이트 그대로 옮김 | 체크포인트 선언 |

- 기반 출발에 `chat_source` 가 없으면 `chat_source_required`, 지시 출발에 `chat_source` 가 있으면 `input_invalid`(틀이 두 곳에서 오지 않게).
- `chat_source` 는 `init` 과 **어휘가 같아야** 한다(precheck `edges.chat_source_vocab`): 토큰 → id 대응(일반·추가 토큰 모두)과 `config.json.vocab_size` 가 같고, `model_family`·`declaration.arch` 가 같음. 다르면 `chat_source_mismatch`. 같은 계열 기반·지시 짝(Qwen3 4B·8B·14B — 등록부 짝 표 `base_model.instruct_pairs`)은 이 조건을 만족한다고 보며, 실제 판정은 이 검사가 한다(모델 이름으로 판정하지 않음). 「짝 표의 짝인가」는 레시피 배선이 `art://ckpt/<짝 이름>…@approved` 로 묶고 레시피 시험이 확인한다(도구는 config 의 짝 표를 읽지 않음 — 짝 표가 바뀌어도 끝난 sft run 의 파라미터는 그대로).
- 산출의 `tokenizer_line` = 틀 출처의 줄(기반 출발이면 `chat_source` 의 것) — `checkpoint.tokenizer_line_matches` 가 구조상 성립(cpt `chatvec` 가 지시판 토크나이저를 옮기는 것과 같은 규칙 — 설계 §6.1a).

### 4.2 렌더 — 평가 `render-7` 과 같은 프롬프트

- 기록 하나 = `messages`(system 은 맨 앞에만 · user/assistant 번갈아 · 마지막이 assistant — `messages.roles`). 렌더 = 틀 출처 토크나이저의 채팅 틀, **생각 끔**(선언 `thinking.off_method = template_kwarg` 면 그 인자 `off_value` = false — Qwen3 는 `enable_thinking=False`). `system_prompt` 꼴의 끄는 법은 판 1 에서 `param_value_not_implemented`(지금 후보는 모두 template_kwarg ㉡ 등록부).
- **마지막 assistant 턴의 손실 밖 머리**(틀의 assistant 머리 + 생각 끔 때 틀이 넣는 빈 생각 구간)는 **평가 `render-7` 이 생성 직전에 넣는 프롬프트 꼬리와 바이트 같다** — 같은 틀·같은 인자로 `add_generation_prompt` 렌더한 글이 학습 렌더의 접두여야 한다(검사 `template.prefix_consistent` — 기록마다; 어긋나면 `template_not_prefix`). 이것이 「학습 렌더 = 평가 렌더」의 기계 보증이다(설계 §2.1·§5 「빈 생각 구간은 프롬프트 쪽」).
- 기록 안 어떤 글에도 생각 구간 표지(`<think>`·`</think>`)가 있으면 `input_invalid`(설계 §5 — 지시학습 자료에 생각 흔적 없음. respgen 산출은 `messages.no_think` 를 이미 지나지만 일반 원천 변환분도 같은 혼합에 들어오므로 이 도구가 전수 확인 — 판정자는 표지 문자열 둘).

### 4.3 손실 가림 — 응답만(D2-0045 `{% generation %}` 표시 틀)

- **손실 대상** = 모든 assistant 턴의 **응답 글 토큰 + 그 턴을 닫는 턴 끝 토큰**(Qwen3 `<|im_end|>`). 손실 밖 = system·user 턴 전부, 틀 토큰(턴 머리·줄바꿈), 빈 생각 구간, 턴 끝 뒤 틀이 붙이는 줄바꿈, 묶음 채움(패딩). 다턴 기록의 앞 assistant 턴도 손실 대상(D2-0067 의 까닭 — 다턴 형식을 잃지 않게; 일반적 관행).
- **정본 = 표시 틀**: 공식 틀에 `{% generation %}…{% endgeneration %}` 를 응답 글·턴 끝 토큰 둘레에 넣은 사본(D2-0045 「SFT 템플릿은 `{% generation %}` 필수」 — 공식 Qwen3 틀에는 이 표시가 없다). 표시 틀은 **계약 상수 표 `TPL_MARKS_V1`**(도구 규칙 파일 — 열쇠 = 공식 틀 글의 sha256, 값 = 표시 틀 글; 모델 이름을 열쇠로 쓰지 않음)에 둔다. 받은 틀의 sha256 이 표에 없으면 `template_unmarked`(config 의 `sft.generation_template_required: true` 일 때 — false 는 판 1 에서 `param_value_not_implemented`; 회복 = 표에 표시 틀을 더하는 도구 판 올림). 표시 틀을 만드는 일은 구현 회차 S1(고정한 판 Qwen3-8B 틀 ㉠ 2026-11-21 캐시 `b968826…` 에서 — 4B·14B 짝 틀은 반입 때 sha 를 대조해 같으면 같은 줄, 다르면 줄을 더함).
- **이중 대조(독립 자 두 개)** — 기록마다: ① 표시 틀로 렌더한 글에서 표시를 지운 글 = 공식 틀 렌더 글(바이트 같음 — 표시가 글을 바꾸지 않음) ② 표시 구간에서 얻은 손실 대상 토큰 위치 = 접두 차분(턴마다 `add_generation_prompt` 렌더 길이로 자른 응답 구간 + 턴 끝 토큰)으로 얻은 위치. 어느 하나라도 어긋나면 `mask_mismatch`(기록 id 만 — 글 없음).
- 손실 대상 토큰이 0 인 기록 → `input_invalid`(학습 표적 없는 기록이 몫에 섞이지 않게 — mix 의 몫 계산과 어긋남). 응답 토큰 몫 = measure `sft.tokens.response_share`(v1 37.2% ㉡ 분석 §3.3 S9 — 비교 자리).
- **손실 정규화**: 한 걸음의 손실 = 걸음 안 모든 손실 대상 토큰의 음의 로그 우도 **합 ÷ 그 걸음의 손실 대상 토큰 수**(장 사이·누적 사이 전역 토큰 평균 — 장 수·묶음 꼴과 무관한 같은 함수). 기록별 평균을 다시 평균하지 않는다(설계 범위 — 긴 응답이 짧은 답보다 덜 반영되는 쏠림을 피하고, 수식이 장 수에 달리지 않게).

### 4.4 끝 토큰

- 학습 표적에 턴 끝 토큰이 들어가므로 모델은 응답 뒤 턴 끝을 낸다. 생성이 거기서 멈추려면 `generation_config.json` 의 끝 목록에 턴 끝 토큰이 있어야 한다 — 내보내기 검사 §10 ②③.

## 5. 묶음 · 걸음 · 시퀀스 길이 · 순서

- **시퀀스 길이 `seq_len`**: 기록 하나는 한 시퀀스 안에 다 들어가야 한다(잘라 나누지 않음 — 답 줄이 잘린 표적을 만들지 않게). 길이가 넘는 기록은 **빼고 셈**(measure `sft.records.too_long`), 그 몫이 계약 상수 `TOO_LONG_MAX_V1 = 0.005`(0.5%)를 넘으면 `records_too_long`(input · 2 — 회복: `seq_len` 을 늘리거나 mix 의 긴 응답 상한 `sft.mix.long_response_max_tokens` 로 혼합에서 거름). 값 = config 제안 `sft.training.seq_len`(8,192 — 갈래 사이 고정 항목 `max_input_tokens`·cpt `seq_len` 과 같게, §20).
- **걸음 = 기록 수 `records_per_step`(R)**: 사전 파일럿 「배치 16」= 걸음당 기록 16(설계 §7.1b ③). 한 걸음은 정확히 R 개 기록. R 은 장 수 G 의 배수(아니면 `param_invalid` — 배선이 ⌈R ÷ G⌉ × G 로 올려 적음). 장마다 걸음 기록을 R ÷ G 개씩 이어진 묶음으로 받고, 그 기록들을 `seq_len` 까지 **이어 붙여(패킹)** 한두 시퀀스로 계산한다(누적 걸음 = 그 장의 시퀀스 수 — 장마다 다를 수 있음, 전역 토큰 평균이라 수식은 같음).
- **기록 경계 주의 차단**: 이어 붙인 시퀀스 안 다른 기록끼리 주의가 없다(cpt 문서 경계 마스킹 §15.5 와 같은 가변 길이 주의 — 위치 번호도 기록마다 0 부터). 그래서 묶음 꼴은 계산 효율일 뿐 수식에 들지 않는다 — 점검 ④(묶음 손실 = 기록별 손실 합, §11). v1 은 8,192 묶음에서 예제 사이 주의 차단 여부 기록이 없었다(㉡ 분석 §3.3 S10 「확인 못 함」).
- **순서**(결정적): 바퀴 e 의 기록 순서 = `sha256("<seed>:<e>:<id>")` 오름차순. 바퀴마다 앞에서 R 개씩 걸음을 짓고 **끝의 R 미만 나머지는 그 바퀴에서 버림**(바퀴마다 순서가 달라 버려지는 기록도 다름 — 버린 수 measure `sft.records.dropped_tail`). 전체 걸음 T = E × ⌊N′ ÷ R⌋(N′ = 쓰는 기록 수). 끝 걸음이 작은 꼴을 두지 않아 걸음별 크기가 모두 같다(일정·재개·대조가 단순).
- **몫 표집 `records_share`**(기본 1.0): 1 보다 작으면 혼합에서 `sha256("<seed>:pick:<id>")` 순 앞 ⌈share × N⌉ 개만(기반 출발 파일럿 5%·시범 짧은 지시학습 — §7). 같은 seed 면 작은 몫이 큰 몫의 부분집합(5% ⊂ 10%). 표집은 **한 혼합 안에서만** — 혼합의 몫(도메인·일반·안전)은 표집 뒤 기대값으로만 지켜짐을 measure 로 보임(`sft.records.bucket_share` — `meta.mix.bucket` 별 실현 몫). 몫을 정확히 지킨 작은 혼합이 필요하면 mix 가 따로 냄(이 도구는 몫을 다시 맞추지 않음).

## 6. 학습 경로

### 6.1 전체 매개변수(기본 — D2-0127 ②)

- bf16 계산 · 주 가중치·기울기·Adam 상태 fp32 · FSDP2 완전 분할(한 기계 — cpt §13) · 옵티마이저 메모리 절감 없음(D2-0167 ②) · 활성값 재계산·융합 손실 = cpt §15.6 과 같은 정확 계산 절감(동일성 조건 그대로).
- 옵티마이저 계약 상수 `SFT_OPT_V1` = AdamW(β₁ 0.9 · β₂ 0.95 · ε 1e-8 · 가중치 감쇠 0.0) · 기울기 자르기 노름 1.0(설계 범위 — cpt 와 같은 β, 지시학습은 감쇠 없음이 흔한 관행).
- **학습률 일정**: 예열 `warmup_share`(전체 걸음 비 — 최소 걸음 계약 상수 10) 선형 상승 → 정점 `lr` → `decay`(`linear` | `cosine`)로 끝 걸음에 `floor_share × lr`. 값 = config 제안 `sft.training.schedule`(Q2-226). 일정 식은 run 마다 사후 검사 `sft.schedule_recompute` 가 다시 셈(trace 의 걸음별 lr).

### 6.2 LoRA(2×2 의 (2)(4) · C — D2-0590, 설계 §7.1b 를 옮김)

규칙은 cpt §15.24 ①②④⑤⑦⑨ 와 같고, 다른 점(입력 = 지시학습 기록 · 손실 = 응답 토큰만 · 걸음 = 기록 수)만 적는다.

1. **파라미터**: `training_method`(`full` | `lora`) · `lora{r, alpha, targets(all_linear | attention | qv), dropout}` | null · `training_method = lora` ⇔ `lora` 있음(아니면 `param_invalid`). 판 1 은 Q2-218 ② 의 답 값(답 전에는 `all_linear`·dropout 0)을 먼저 구현하고 나머지 대상은 `param_value_not_implemented` 로 둬도 된다.
2. **경로**: 동결 선형마다 ΔW = (alpha ÷ r) · B · A, A = 시드 kaiming 균등(시드는 `seed` 에서 데이터 순서와 다른 흐름으로 파생) · **B = 0**(첫 걸음 전 모델 = 출발 모델) · 학습 대상 A·B 만 · 동결 가중치 bf16, 어댑터 주 가중치·기울기·Adam fp32 · 손실 가림·틀·생각 끔·끝 토큰은 전체 학습과 같음(§4).
3. **걸음 크기**: 걸음당 기록 R = `sft.lora_arm.grad_accum`(이름은 그대로, 뜻 = 걸음당 기록 수 — 사전 파일럿 「배치 16」; 값이 null 이면 시작하지 않음 `param_value_missing`, Q2-218 ①). 사전 파일럿이 기록을 이어 붙여 묶었고 그 길이를 알면 걸음 토큰을 맞추는 길(설계 §7.1b ③ 끝)은 판 1 에서 두지 않는다 — 걸음이 기록 수로 정의되므로 평균 기록 수가 같으면 같은 걸음으로 본다(Q2-218 ① 의 답이 「묶음 길이 L」 꼴이면 그때 R = 16 × L ÷ 평균 기록 토큰 으로 환산 — 배선 회차, 도구 변경 없음). 학습률은 그대로.
4. **저장·내보내기**: 재개 상태 = 어댑터 + 어댑터 옵티마이저 + 난수 + 데이터 위치(출발 가중치는 저장하지 않고 입력 content_id 로 대조). `final` = **병합한 전체 가중치**(fp32 로 W + 배율·B·A → bf16) + `adapter/`(PEFT 꼴 `adapter_config.json`·`adapter_model.safetensors`) + `checkpoint.json.training`(§14). 하류(eval·rl·verdict)가 읽는 꼴 그대로 — C 의 강화학습 출발 = 이 병합 가중치(RL0 이 어댑터를 이을지는 그 회차).
5. **점검**: 첫 걸음 손실 = 출발 손실(B = 0) · 병합 동일성(어댑터 단 모델과 병합 가중치 모델의 같은 묶음 손실 상대 2e-3 안 — preflight ⑧) · 메모리 식 = cpt §15.24 ⑧ 의 LoRA 식(로짓·활성값은 `seq_len` 으로).
6. **멈춤 기준과의 관계**: C 의 경보(§8.1)는 방식과 무관 — 학습 중 채점은 어댑터를 단 현재 모델(cpt §15.24 ⑥ 과 같음).

## 7. 갈래 표 — 배선 자리(배선 회차 S5 가 단계로 풂, 지금 레시피는 고치지 않음)

모든 지시학습 단계는 `train` 하나로 돈다. 갈래 사이 차이는 **입력(어느 init·어느 혼합)과 config 덩이(어느 학습 설정)** 뿐이다 — 레시피 run 에는 리터럴 파라미터 자리가 없으므로(조건은 입력 존재로) 갈래마다 다른 값은 config 덩이로, 시드·몫 같은 단계별 값은 갈래 덩이의 잎으로 둔다.

| 갈래(표 행) | init | records | 방식 · 설정 덩이 | 그 밖 입력 | 시드 | 단계 수(어림) |
|---|---|---|---|---|---|---|
| **B0** 전체 — 기본 + 지시학습(사전학습 효과의 대조군) | 기본 모델 반입(`base_model.primary`) | S(mix sft — 연구 갈래 고정 자료) | 전체 · `sft.training` + `sft.epochs` | `chat_source`(짝 A0) · `preflight` · 파일럿 셋(§8.2) | 데이터 순서 시드 둘(`stop_rule.pilot_seeds`) | 파일럿 1 + 본 2 |
| **B0** LoRA(Q2-220 이 「둘」이면) | 〃 | S(시범 몫 — Q2-227) | LoRA · `sft.lora_arm` | `chat_source` · `preflight`(LoRA 점검) | 둘 | 2 |
| **B1** — 기본 + CPT + 지시학습 | 본 CPT `final`(또는 `merged` — 사람이 고름, cpt §15.7) | S | 전체 · `sft.training` | `chat_source` · `preflight` · 파일럿 셋 | 둘(CPT 시드와 짝) | 파일럿 1 + 본 2 |
| 2×2 **(1)** 전체 CPT + 전체 SFT | 파일럿 전체 CPT `final`(시드 s) | S(시범 몫) | 전체 · `sft.training` | `chat_source` · `preflight` | CPT 시드와 짝 | 2 |
| 2×2 **(2)** LoRA CPT + LoRA SFT(R16-4 재현) | 파일럿 LoRA CPT `final`(시드 s) | S(시범 몫) | LoRA · `sft.lora_arm` | 〃 | 〃 | 2 |
| 2×2 **(3)** LoRA CPT + 전체 SFT | (2) 와 같은 CPT 산출 | S(시범 몫) | 전체 · `sft.training` | 〃 | 〃 | 2 |
| 2×2 **(4)** 전체 CPT + LoRA SFT | (1) 과 같은 CPT 산출 | S(시범 몫) | LoRA · `sft.lora_arm` | 〃 | 〃 | 2 |
| 학습 곡선(`experiments.arms.learning_curve`) | (1) 첫 시드 CPT 의 `points` 한 지점(`init_points` + `init_point_tokens`) — 0.25·0.5·0.75(1.0 은 (1) 자체) | S(시범 몫) | 전체 · `sft.training` | `chat_source` · `preflight` | 하나(첫 시드) | 3 |
| **C** 배포 후보 — 공식 지시 + 가벼운 지시학습 | `base_model.deploy_start`(null = 짝 A0) 반입 | S_C(mix 의 C 갈래 — `max_records` 30,000, MX-rw) | LoRA · `sft.instruct_start`(`adapter`·`epochs` 1, 걸음 R = §20 제안 `records_per_step` 16) | **`probe`**(eval `probe` — model = 같은 출발) · `preflight` | 하나 | 학습률 탐침 점마다 1(3) |

- **같은 S**: B0·B1·2×2 의 지시학습 자료는 같은 혼합 산출(`experiments.fixed_across_arms` 의 `sft_data`) — 시범 몫은 같은 seed 의 같은 부분집합(§5). 지시학습 시드는 그 CPT 시드와 짝(설계 §7.1a — 같은 순서 시드면 기록 순서도 같아 방식 비교가 짝 설계).
- **C 의 학습률 탐침**: run 하나 = 학습률 하나. 레시피는 config 목록을 펼치지 못하므로(run 이 정적) 배선 회차가 탐침 점마다 단계와 잎 하나씩(예: 매핑 꼴 `sft.instruct_start.lr_points: {lo, mid, hi}` — 이름은 배선 회차, 값의 정본은 Q2-221 결정) 둔다. 고르는 일은 사람(도메인 이득·망각 함께 — 설계 §7.2).
- **본 크기 단계는 `preflight@approved` 를 받게 배선**(레시피 시험이 확인 — cpt 「학습률 탐침 단계는 승인된 점검」과 같은 방식). 점검은 (자료, 모델 모양, 방식)마다 하나: 주 모델 기준 전체(S) · LoRA(S) · C(S_C · 지시 출발 · LoRA) 셋.
- 흐름: `sft_only`(B0) · `cpt_then_sft`(B1·2×2·학습 곡선) · `instruct_then_rl`(C) · `cpt_sft_rl`(B1 강화학습 — D2-0588 ①)의 `planned` 의 `sft` 가 이 단계들이 된다.

## 8. 멈춤 기준(D2-0579 [5])

### 8.1 공식 지시 출발(C) — 학습 안 망각 경보

- **재료 = eval `probe` 산출**(`forgetting_probe` — 같은 출발 모델로 eval 이 미리 렌더하고 기준 점수를 잰 문항; 출발 선언이 `from_tokenizer` 라 렌더는 `render-3` 채팅 틀 보기 우도 ㉡ eval.md §30 ⑦). 경보 벤치 묶음은 생산자(eval)가 정한다 — 이 도구는 받은 묶음의 `part = forgetting_watch` 이고 `in_alarm_avg = true` 인 벤치만 셈(벤치 이름을 코드에 두지 않음). `domain_watch`(개발 기출) 부분은 **보고만**.
- **계기**: 진행 몫 `eval_points_share`(10%·25%·50% ㉡ config) 의 걸음 round(share × T) 끝마다 지금 가중치로 문항을 채점(cpt §15.8 과 같은 계산 — 프롬프트 토큰 뒤 보기 토큰의 로그 확률 합 → 가장 큰 값 → 순환 평균 → 벤치 정확도 → 경보 평균). 0 지점(출발)의 점수도 같은 run 안에서 같은 코드로 재고 probe 안 eval 기준 점수와 대조(점검 ⑨ 와 같은 조건 — 어긋나면 첫 걸음 전에 멈춤 `preflight_check_failed` 와 같은 사유 표시). 마지막 걸음(1.0)도 재지만 **판정하지 않고 보고만**(config 목록에 없는 지점 — 1.0 을 판정에 넣으려면 사람이 목록에 더함).
- **판정**: 평균 하락 = 출발 − 지금 > `drop_pp`(2.0) 이고, `ci_excludes_zero = true` 면 문항 짝 bootstrap 95% 구간(벤치 안 문항 재표집 · 반복 1,000 · seed 고정 — cpt 와 같은 계약 상수)이 0 을 덮지 않을 때 **경보**.
- **경보 때**: 그 지점까지의 재개 상태를 부분 산출 폴더에 쓰고 멈춤 → **`sft_forgetting_alarm`**(human · 2). 계속하려면 `sft.alarm.instruct_start.acknowledged_until_share: <그 몫>` 을 config.local.yaml 에 적고 같은 명령 — 그 몫까지는 다시 경보하지 않고 이어 감. 기계가 학습을 끝내거나 설정을 바꾸지 않는다(D2-0420). 경보 파라미터 전체는 **cache_ignore**(산출 바이트 불변 — 인정 뒤 이어 간 학습 = 끊지 않은 학습, 재개 동일성).
- **측정 방법이 설계 §4.1 과 다른 점(Q2-225)**: 설계 §4.1 은 지점마다 eval 이 **생성 채점**(render-7)으로 재는 두 단계 흐름(`train --until <몫>` → eval → 다음 몫)을 적었다. 이 계약은 **학습 안 채팅 틀 보기 우도**(eval probe 재사용 — cpt 경보와 같은 짜임)로 바꿔 쓴다. 까닭: ① 지점마다 단계 셋(학습 조각 · 평가 · 다음 조각)을 이으면 C 한 run(학습 1시간 안쪽 — §18)에 단계가 일곱이 되고 학습률 탐침 셋이면 스물 남짓 ② 경보는 「멈추고 사람이 본다」라 거짓 경보의 비용은 사람의 한 번 봄 ③ 생성 채점 쪽 망각은 어차피 `final` 을 eval 이 같은 생성 채점으로 재고 고르기 규칙(설계 §7.2a 8 — A0 대비 5%p)이 막는다. 위험: 응답 꼴 학습(「짧은 근거 + 답 줄」)이 첫 토큰 보기 우도를 생성 채점과 다르게 움직일 수 있다 → `final` 의 학습 안 점수(1.0 지점)와 eval 생성 채점 망각 점수를 보고에 나란히 싣고 차가 `eval.validity.render_gap_pp`(10%p)를 넘으면 「경보 측정 불일치」로 표시(verdict 보고 — VD 회차). 사람이 생성 채점을 원하면(Q2-225 (나)) 지점 산출 역할을 더하는 새 명령(§3)으로.

### 8.2 기반 출발 본 학습 — 5% 파일럿 확인

- **파일럿 run** = 같은 단계 설정에 `records_share = sft.alarm.base_start_pilot.pilot_share`(0.05)만 바꾼 `train`(같은 lr·바퀴·걸음 — 자료만 5%, §5 표집). 산출 `final` 을 eval 이 개발 기출 804(eval.md §27.5 의 열린 개발 몫 두 묶음 ㉡)를 **생성 채점**(render-7·생각 끔·분모 전체)한다.
- **본 run 의 시작 전 검사**(입력 셋을 주면): `pilot_model`(파일럿 `final`)·`pilot_results`(그 모델의 개발 기출 생성 채점 묶음)·`reference_results`(A0 의 같은 묶음 같은 채점). precheck **`edges.pilot_same`**: 파일럿 `checkpoint.json.training` 의 `records`·`init`·`chat_source` content_id 가 이 run 과 같고, 파라미터 열쇠(`params_digest` — `records_share`·cache_ignore 를 뺀 실행 열쇠 파라미터)가 같음 · `pilot_results` 의 `bundle.model_content_id` = 파일럿 content_id · **`edges.reference_is_pair`**: `reference_results` 의 모델 = 이 run 의 `chat_source`(짝 A0 의 반입 산출 — 같은 content_id) · 두 결과 묶음의 `eval_suite_content_id` 집합·`render.id = render-7`·생각 끔·`extract_ref`·`gen_config` 가 같음 · `dropped_items` 집합이 같음. 어긋나면 **`pilot_mismatch`**(input · 2).
- **판정**: 격차 = A0 정확도 − 파일럿 정확도(두 묶음 문항을 합친 점 추정 — 분모 = 채점 대상 전체)가 `exam_gap_pp`(5.0)를 **넘으면** `sft_pilot_gap`(human · 2 — 멈춤이 아니라 확인: 연구 갈래는 A0 를 넘는 게 목적이 아니라 B1 − B0 을 재는 것, 설계 §4.2). 계속하려면 config.local.yaml 에 `sft.alarm.base_start_pilot.acknowledged_pilot: <파일럿 content_id 앞 12자>`(제안 키 — §20; 그 파일럿에만 묶인 인정이라 다른 파일럿으로 옮겨 가지 않음). 경보 키는 cache_ignore.
- **어느 단계가 확인을 받나**: 도구는 「본 학습인가」를 모른다 — **입력 셋이 있으면 확인**한다(조건은 입력 존재로). B0·B1 의 본 단계에 파일럿 셋을 묶는 것은 배선이고 레시피 시험이 확인한다(시범 짧은 지시학습·학습 곡선은 그 자체가 시범 규모라 묶지 않음).
- 같은 파일럿에서 respgen 의 분포 격차(`respgen.gap`)·추출 실패율·응답 길이를 함께 보고(설계 §4.2 끝 — eval·respgen 측정의 옮김, 보고 회차).

### 8.3 출발 전 기록 — 분포 격차(설계 §4.3)

`preflight` ③ 이 **출발 모델의 응답 손실**(고정 표본 2,000 기록 — `sha256("<seed>:gap:<id>")` 순 앞 — 손실 대상 토큰당 평균 음의 로그 우도)을 잰다. 멈춤 기준이 아니라 보고(v1 공식 지시 위 첫 걸음 1.59 · 재구성판 1.16 ㉡ 분석 §3.3 S3). 기반 출발은 틀 출처를 붙인 기반 모델의 같은 값(비교 자리).

## 9. 재개

- 약 `resume_every_steps`(config 제안 `sft.training.resume_every_steps` — cache_ignore) 걸음마다 모델(또는 어댑터)·옵티마이저·난수·데이터 위치(바퀴·걸음)를 `_partial/<열쇠>/state/` 에 쓰고 최근 둘만 둠(cpt §15.7 과 같은 자리·같은 완료 표지 `state/progress.json`). 같은 명령을 다시 돌리면 마지막 상태에서 이어 감(실행 열쇠가 같아야). 경보 멈춤 지점의 상태도 같은 자리.
- **재개 동일성**: 한 장 경로는 끊고 이은 학습의 가중치가 끊지 않은 학습과 바이트 같음 · 여러 장은 손실 곡선 허용오차(cpt §13.5). 같은 `num_gpus` 로만 이어 감.
- 학습 상태를 산출로 내지 않는다(cpt `stable` 의 `train_state` 같은 이음 자리 없음 — 지시학습은 한 run 이 짧아 둘로 나눌 일이 없음).

## 10. 내보내기 — 체크포인트 꼴

`final`(checkpoint_native, `format = hf`) = `model/`(config.json·safetensors bf16·generation_config.json) + `tokenizer/` + `tokenizer-audit.json` + `checkpoint.json`. 사후 검사:

1. `checkpoint.files_present`·`checkpoint.meta_shape`·`checkpoint.tokenizer_line_matches`(타입 공통).
2. **`checkpoint.eos_preserved`**(타입 requires — 정의 types.toml `checkpoint_series`): `generation_config.json.eos_token_id` 목록 ⊇ 앞 체크포인트(init — 기반 출발이면 `chat_source` 도)의 목록. 공식 Qwen3-8B 지시 모델의 목록 `[151645, 151643]` ㉡ 설계 §6.2.
3. **`sft.turn_end_eos`**(도구 범위): 틀이 assistant 턴을 닫는 토큰(§4.3 의 손실 대상 마지막 토큰 — 렌더에서 다시 셈)이 끝 목록에 있음. 기반 출발이면 init 의 목록에 턴 끝이 없을 수 있어 따로 둠(설계 §6.2).
4. **`sft.config_tokens_unchanged`**: `model/config.json` 의 `eos_token_id`·`bos_token_id`·`pad_token_id`·`vocab_size` 가 init 과 같음(v1 저장이 생성 설정·모델 설정의 토큰 값을 토크나이저 값으로 덮어쓴 경고 ㉡ 분석 §3.5 의 자리).
5. **`sft.template_carried`**: `tokenizer/` 파일 바이트 = 틀 출처(§4.1)의 `tokenizer/` · `checkpoint.json.declaration.chat_template = from_tokenizer` · `thinking` = 틀 출처 선언 · 나머지 선언 칸(`arch`·`released`·`license`)과 `bos` = init 것 그대로.
6. LoRA: `checkpoint.lora_merged`·`sft.lora_adapter_shape`(cpt §15.24 ⑨ 와 같은 뜻 — 이름 앞머리만 도구 범위).
7. `checkpoint.json` = checkpoint_native 꼴(`init.mode = continued` · `init.from_content_id` = init · `step` · `tokens_seen` = 학습한 토큰(채움 제외 · 프롬프트 포함) 합) + `training`(§14).

## 11. 출발 전 점검 `preflight`

대상 장비에서 본 학습과 **같은 파라미터**로 `PREFLIGHT_STEPS_V1 = max(20, ⌈T ÷ 50⌉)` 걸음을 실제로 학습하고(가중치는 산출하지 않음) 아래를 재서 `report`(sft_preflight)를 낸다. 하나라도 실패하면 산출 없이 **`preflight_check_failed`**(human · 2 — 회복은 점검 번호별). 「보고」 항목은 산출을 막지 않는다. 사람이 `pmodel decide` 로 승인해야 본 크기 단계가 읽는다(§7).

| # | 점검 | 통과 조건 |
|---|---|---|
| ① | 틀 자기 점검 — 혼합 **전수**: §4.2 접두 일치 · §4.3 이중 대조 · 생각 표지 없음 · 손실 토큰 > 0 · 길이 초과 몫 | 모두 0 건 · 초과 몫 ≤ 0.5% |
| ② | 첫 걸음 손실 = init(+ 틀 출처)의 같은 묶음 손실(HF 기준 순전파) — LoRA 는 B = 0 이라 같은 값 | 상대 2e-3(bf16) |
| ③ | 출발 모델 응답 손실(분포 격차 — §8.3) | 보고 |
| ④ | 묶음 동일성 — 이어 붙인 시퀀스의 손실 = 기록을 따로 계산한 손실의 합(경계 주의 차단 증명) | 상대 2e-3 |
| ⑤ | 저장 → 재개 → 같은 손실(§9) | 한 장 바이트 같음 · 여러 장 허용오차 |
| ⑥ | 내보내기 꼴 — 작업 폴더에 내보낸 시험 체크포인트가 §10 검사 1~6 을 지남 + 그 토크나이저로 고정 시험 문항 하나를 eval `render-7` 규칙으로 렌더한 프롬프트 = 학습 렌더의 손실 밖 접두 | 모두 통과 |
| ⑦ | 장당 최대 메모리 · tok/s · MFU(전체 6P · LoRA 4P + 6P_a 근사 — cpt §15.24 ⑧) · 디스크 | 메모리는 식과 ±30% · MFU 는 보고(낮으면 「원인 확인 필요」 표시 — 작은 R 에 장이 많을 때 통신이 이김, §18) |
| ⑧ | LoRA 만 — 병합 동일성(cpt §15.24 ⑦ ⑨) | 상대 2e-3 |
| ⑨ | `probe` 를 받으면 — init 채점 = probe 안 eval 기준 점수(cpt §15.9 ⑤b 와 같은 조건: 문항 판정 일치율 ≥ 0.99 · 경보 평균 차 ≤ 0.2%p · eval 배치 구성을 따름) | 위 조건 |

- **학습 계획**(같은 산출 `plan.json`): 쓰는 기록 N′ · 걸음 T · 예열·감쇠 걸음 · 경보 지점 걸음 · 재개 저장 간격 · 예상 장비 시간(= 전체 학습 토큰 ÷ 실측 tok/s × (1 + 실측 평가·저장 몫)) · 기록 토큰 분포(p50·p90·max)·응답 토큰 몫·묶음 채움률.
- **`edges.preflight_same`**(train 이 `preflight` 를 받으면): 점검의 `records` content_id · init 의 `model/config.json` sha256(모델 모양 — CPT 산출끼리 같으면 같은 점검을 씀) · `tokenizer_line`(틀 출처 포함) · 대조 칸 `seq_len`·`records_per_step`·`num_gpus`·`training_method`·`lora`·`fused_loss`·`activation_checkpointing`·`dtype` 이 같음. **일정 칸(`lr`·`warmup_share`·`decay`·`epochs`·`records_share`)은 대조하지 않는다**(점검이 증명하는 것은 일정 꼴에 달리지 않음 — cpt §15.2 와 같은 까닭; 일정은 run 마다 `sft.schedule_recompute`). 다르면 `preflight_mismatch`.

## 12. 파라미터(계약 판 1 — 생성기가 tool.toml `[parameters]` 로 옮김, 구현 회차 S1)

| 이름 | 꼴 | 출처(config — 배선) | 정체 |
|---|---|---|---|
| `training_method` | `full` \| `lora` | 전체 run `base_model.training_method` · LoRA run `sft.lora_arm.training_method`·`sft.instruct_start.training_method` | 안 |
| `lora` | `{r ≥ 1, alpha > 0, targets, dropout ∈ [0,1)}` \| null | `sft.lora_arm.adapter` · `sft.instruct_start.adapter` | 안 |
| `lr` | float > 0 | 전체 `sft.training.lr`(제안 · Q2-226) · LoRA `sft.lora_arm.lr` · C 탐침 점 잎(배선) | 안 |
| `epochs` | int ≥ 1 | 전체 `sft.epochs` · LoRA `sft.lora_arm.epochs` · C `sft.instruct_start.epochs` | 안 |
| `records_per_step` | int ≥ 1, G 의 배수 \| null(null 이면 `param_value_missing`) | 전체 `sft.training.records_per_step`(제안 · Q2-226) · LoRA `sft.lora_arm.grad_accum` · C `sft.instruct_start.records_per_step`(제안) | 안 |
| `schedule` | `{warmup_share ∈ [0, 0.5), decay: linear \| cosine, floor_share ∈ [0,1)}` | `sft.training.schedule`(제안 · Q2-226 — LoRA·C 도 같은 덩이를 읽음) | 안 |
| `seq_len` | int | `sft.training.seq_len`(제안 8,192) | 안 |
| `seed` | int | 갈래 덩이의 시드 잎(배선 — CPT 시드와 짝) | 안 |
| `records_share` | float ∈ (0, 1] · 기본 1.0 | 파일럿 `sft.alarm.base_start_pilot.pilot_share` · 시범 `sft.training.short_share`(제안 · Q2-227) | 안(1.0 이면 칸 없음) |
| `init_point_tokens` | int \| null | 학습 곡선 지점(배선 — cpt `points` 의 tokens_seen) | 안 |
| `generation_template_required` | bool | `sft.generation_template_required`(D2-0045) | 안 |
| `num_gpus`·`gpu_memory_gb`·`train_memory_headroom_share` | — | `compute.*`(cpt §14 와 같은 배선) | 안(cpt 와 같은 규칙) |
| `gpu_peak_tflops` | float | `compute.gpu_peak_bf16_tflops` | cache_ignore(보고용 — preflight 만) |
| `memory` | `{activation_checkpointing, fused_loss}` | `sft.training.memory`(제안) | 안 |
| `resume_every_steps` | int | `sft.training.resume_every_steps`(제안) | cache_ignore |
| `alarm` | `{eval_points_share[], drop_pp, ci_excludes_zero, acknowledged_until_share}` | `sft.alarm.instruct_start` | cache_ignore |
| `pilot_gate` | `{exam_gap_pp, acknowledged_pilot}` | `sft.alarm.base_start_pilot.exam_gap_pp`·`acknowledged_pilot`(제안) | cache_ignore |
| `sample` | 표본 실행(`--limit` — 기록 앞 N 개 · 걸음 상한) | spine | 표본 판 |

- 모델 이름·등록부 항목은 파라미터가 아니다(D2-0593 — 후보를 바꿔도 끝난 sft run 의 열쇠가 그대로; 모델은 입력 산출의 content_id 로 열쇠에 듦).
- 같은 뜻 두 표현 금지: `sft.lora_arm.grad_accum`(뜻 = 걸음당 기록 수)을 새 이름으로 옮기지 않는다 — 이름과 뜻이 갈린 사실을 이 표와 config 주석에 적음.

## 13. 시작 전 검사(precheck — 전수)

| 묶음 | 검사 | 실패 |
|---|---|---|
| 입력 | `inputs.types`(역할 타입·개수 — §3) · `inputs.init_one_of`(init ⊕ init_points) · `init.point_listed`(`init_point_tokens` ∈ series.json) · `inputs.pilot_triplet`(파일럿 셋은 셋 다 또는 없음) | `input_invalid` |
| 입력 보증 | `inputs.records_requires` — mix manifest 의 사후 검사 결과에 `mixed_training_jsonl` requires(`split.no_registered_units`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`·`record.lineage`·`gen.no_held_out`·`mix.shares_recount` — mix.md §19.8)가 모두 통과로 있음 · `mix.shares` 가 모두 ok | `input_invalid` |
| 기록 | `records.roles` · `records.no_think` · `records.response_nonempty` · `records.too_long_share`(§5) · `template.prefix_consistent` · `template.mask_agrees`(§4.3 — preflight ① 과 같은 함수, train 도 시작 전에 전수로 다시 돎: 승인 뒤 틀이 바뀌는 길을 막음) | `input_invalid` · `records_too_long` · `template_not_prefix` · `mask_mismatch` |
| 틀 | `template.marked_known`(`TPL_MARKS_V1`) · `template.thinking_off_supported` · `edges.chat_source_required` · `edges.chat_source_vocab` | `template_unmarked` · `param_value_not_implemented` · `chat_source_required` · `chat_source_mismatch` |
| 체크포인트 | `init.shape`(checkpoint 타입 checks + `checkpoint.tokenizer_line_matches`) · `init.declaration_present`(선언 칸 — 없으면 기반 출발로 봄) | `input_invalid` · `model_declaration_missing` |
| 경보 | `inputs.probe_for_instruct_start`(init 선언 `from_tokenizer` 이고 `init.mode = pretrained` 면 `probe` 필수) · `edges.probe_same`(probe.json `init` = init content_id · `tokenizer_line` = 산출 줄 · `render` = init 선언에 맞는 렌더 · 토큰 id < 어휘 — cpt 의 `probe.tokenizer_line_matches` 와 같은 식) · `params.alarm_shares`(오름차순·(0,1) 안) | `probe_required` · `input_invalid` · `param_invalid` |
| 파일럿 | `edges.pilot_same` · `edges.reference_is_pair` · `pilot.gap`(§8.2) | `pilot_mismatch` · `sft_pilot_gap` |
| 점검 | `edges.preflight_same`(§11) | `preflight_mismatch` |
| 파라미터 | `params.values`(lr·epochs·share 범위 · `records_per_step` null 아님·G 의 배수) · `params.lora_fit`(cpt §15.24 ⑨ 와 같음) · `params.schedule` | `param_invalid` · `param_value_missing` · `param_value_not_implemented` |
| 환경 | `env.gpu`(장 수) · `env.memory_fit`(cpt §13.4 식 — 전체/LoRA, `seq_len`) · `env.disk_free`(내보내기 + 재개 둘 × 1.2) | `gpu_unavailable` · `memory_insufficient` · `disk_insufficient` |
| 권리·철회·출력 | spine 공통(입력 철회 표시 · 출력 자리 · `params.outdated`) | 공통 |

## 14. 사후 검사 · 타입(types.toml 제안 — 구현 회차가 시험과 한 커밋; record 문자열·checks 는 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

- **`final` = 기존 `checkpoint_native`**(새 타입 없음 — eval `model_native`·rl·verdict 가 지금 꼴 그대로 받음). `checkpoint.json` 선택 칸 **`training`** 을 넓힘(cpt C-lora 가 `{method, lora, scale, adapter_sha256}` 로 더하는 칸과 같은 자리): sft 는 `{kind: "sft", method, lora?, scale?, adapter_sha256?, records, records_share, chat_source, template{official_sha256, marks_ref}, params_digest}`(content_id 들 · `params_digest` = 실행 열쇠 파라미터 가운데 `records_share`·cache_ignore 를 뺀 것의 sha256 16진 — §8.2 의 대조 열쇠). 선택 폴더 `adapter/`. 칸이 없는 옛 산출은 그대로 통과(`checkpoint.meta_shape` 의 선택 키 규칙).
- **`sft_trace`(새 · 뿌리)**: files `trace.jsonl`·`data_order.json`. 줄 = `{step, epoch, records, tokens, loss_tokens, loss, lr, grad_norm, clipped, step_seconds}` · `data_order.json` = `{seed, order_rule: "sft-order-1", records_used, records_share, epochs, records_per_step, steps, dropped_tail[], too_long, epoch_order_sha256[]}`. checks `trace.sft_shape`(걸음 1 부터 빈틈없이 · loss 유한 · 줄마다 records = R) · `trace.sft_order`(steps = epochs × ⌊records_used ÷ R⌋ = 마지막 줄 step). requires 없음. (`train_trace` 를 다시 쓰지 않는 까닭: 그 타입의 `sequences = step × 스텝당 시퀀스 수` 검사는 걸음이 시퀀스 수로 고정된 사전학습 꼴이라 기록 걸음과 맞지 않음.)
- **`sft_preflight`(새 · 뿌리)**: files `report.json`·`plan.json` — `cpt_preflight` 와 같은 꼴(`checks{<번호>: pass | report}` · fail 값 없음 · `measures` · `inputs{records, init, chat_source}` · `params_digest` · `equipment{…}`). check `preflight.shape`. requires 없음(대조는 소비자 `edges.preflight_same`).
- **도구 범위 사후 검사**: §10 의 `sft.*` 넷과 LoRA 둘 · `sft.schedule_recompute` · `sft.ledger_balanced`(혼합 기록 수 = 표집 밖 + 길이 초과 + 쓴 기록, 바퀴별 버린 나머지 합 = 장부) · `sft.alarm_points_listed`(measure 의 경보 지점 걸음 = round(share × T)).

## 15. measures

`sft.records{in, picked, too_long, used, dropped_tail[], bucket_share{domain, general, safety}}` · `sft.tokens{total, loss, response_share, per_record{p50, p90, max}, pack_fill}` · `sft.steps{T, warmup, records_per_step}` · `sft.loss{first, last, start_response_nll}` · `sft.forgetting_watch{baseline, points[{share, step, avg, drop_pp, ci, by_bench}]}`(C — 경보 여부와 무관하게 같은 값, 인정 기록은 logs 에만) · `sft.domain_watch{baseline, points[…]}`(C — 보고만) · `sft.pilot_gap{pilot, reference, gap_pp, threshold_pp}`(파일럿 셋을 받은 run) · `sft.lora{r, alpha, targets, dropout, trainable_params, trainable_share}`(전체 학습이면 null) · `sft.engine{torch, flash_attn, num_gpus, dtype, fused_loss, activation_checkpointing}` · `sft.throughput{tok_s, mfu, step_seconds_p50}`.

## 16. 오류(recovery 재료 — tool.toml `[errors]` 는 S1)

| 이름 | class · exit | 회복 문구(재료) |
|---|---|---|
| `chat_source_required` | input · 2 | 「출발 체크포인트에 채팅 틀 선언이 없습니다(기반 모델). 단계에 chat_source 입력으로 짝 공식 지시 모델의 반입 산출을 묶습니다(config base_model.instruct_pairs)」 |
| `chat_source_mismatch` | input · 2 | 「틀 출처 <이름> 의 어휘가 출발 체크포인트와 다릅니다(다른 id <n>개). 같은 계열의 짝 지시 모델을 묶습니다」 |
| `template_unmarked` | config · 2 | 「채팅 틀(sha256 <앞 12자>)의 응답 표시 사본이 도구 표 TPL_MARKS_V1 에 없습니다. 새 모델 틀이면 표에 표시 사본을 더하는 도구 판 올림이 필요합니다」 |
| `template_not_prefix` · `mask_mismatch` | input · 2 | 「기록 <n>건에서 학습 렌더의 손실 밖 머리가 평가 렌더와 다르거나 응답 구간 두 판정이 어긋났습니다(id 목록 logs). 틀 표의 사본이 공식 틀과 같은지 확인합니다」 |
| `records_too_long` | input · 2 | 「seq_len <L> 를 넘는 기록이 <몫>% 로 상한 0.5% 를 넘습니다. config sft.training.seq_len 을 늘리거나 mix 의 sft.mix.long_response_max_tokens 로 혼합에서 거릅니다」 |
| `probe_required` | input · 2 | 「공식 지시 모델에서 출발하는 지시학습은 망각 경보 문항(eval probe — 같은 출발 모델)이 필요합니다(D2-0579 [5])」 |
| `sft_forgetting_alarm` | human · 2 | 「진행 <몫> 지점에서 일반 능력 평균이 출발보다 <x>%p 낮습니다(구간 <lo, hi> · 벤치별 <…>). 계속하려면 config.local.yaml 에 sft.alarm.instruct_start.acknowledged_until_share: <몫> 을 적고 같은 명령을, 멈추려면 학습률 등을 바꿔 새로 돌립니다」 |
| `pilot_mismatch` | input · 2 | 「파일럿 입력이 이 run 과 같은 자료·출발·설정으로 만든 것이 아니거나, 비교 결과가 짝 공식 지시 모델의 같은 채점이 아닙니다(<어긋난 칸>)」 |
| `sft_pilot_gap` | human · 2 | 「5% 파일럿의 개발 기출이 공식 지시 모델보다 <x>%p 낮습니다(기준 5%p). 레시피를 바꿀지 그대로 갈지 정한 뒤, 그대로 가려면 config.local.yaml 에 sft.alarm.base_start_pilot.acknowledged_pilot: <파일럿 id 앞 12자> 를 적습니다」 |
| `preflight_mismatch` | input · 2 | 「승인된 출발 전 점검이 이 run 과 다른 자료·모델 모양·장비 설정으로 만든 것입니다(<칸>). 같은 설정으로 preflight 를 다시 돌려 승인합니다」 |
| `preflight_check_failed` | human · 2 | 점검 번호별(§11) — ① 틀 표·혼합 · ② 손실 계산 경로 · ④ 경계 주의 차단 구현 · ⑤ 재개 · ⑥ 내보내기 · ⑦ 장 수·묶음 · ⑧ 병합 배율·대상 층 · ⑨ probe 의 배치 구성 |
| `param_invalid` · `param_value_missing` · `param_value_not_implemented` · `input_invalid` · `model_declaration_missing` · `gpu_unavailable` · `memory_insufficient` · `disk_insufficient` | 공통 | 공통 문구 + 칸 이름 |

## 17. 엔진 — cpt 와 같은 계열을 쓰나

- **판단: 같은 계열을 쓴다.** 지시학습은 사전학습과 같은 모델·같은 장비·같은 원칙(전체 매개변수·bf16 + fp32 상태·FSDP2·정확 계산 절감·결정성 범위·재개 동일성)이고, 다른 것은 자료 길(binidx → 렌더한 토큰 + 손실 가림)·걸음 단위(토큰 → 기록)·일정(구간·병합 없음)뿐이다. 엔진을 따로 지으면 같은 결정성·메모리 식·재개 규칙을 두 번 검증해야 한다.
- **자리(설계 범위)**: 공용 학습 엔진 패키지 **`packages/pmodel-train`**(새 — `packages/pmodel-gen`·`pmodel-verify` 와 같은 꼴: 도구는 `_vendor/` 기계 사본으로 실음, 머리 sha = 몸, 사본 판 = 정본 판이면 바이트 같음, 뒤처짐은 보고만). 담는 것: FSDP2 감싸기 · 가변 길이 경계 주의 · 가림 손실(융합 조각 포함) · 활성값 재계산 · 재개 상태 · 망각 문항 채점 · 메모리 식 · **LoRA 감싼 선형·병합·어댑터 저장**.
- **cpt 는 지금 고치지 않는다**: 첫 사본은 S1 이 `tools/cpt/src/pmodel_cpt/engines/`(fsdp·lossfn·state)와 cpt 의 망각 채점을 **읽어 복사**해 만든다(cpt src 불변 — cpt 산출 열쇠·진행 중인 cpt 구현 회차에 영향 없음). cpt 가 이 패키지로 옮겨 탈지는 cpt 의 다음 판 올림 때 그 계약이 정한다. **LoRA 모듈은 한 번만 짓는다** — C-lora 와 S-lora(S3) 가운데 먼저 오는 회차가 `pmodel-train` 에 짓고 다른 쪽이 기계 사본으로 실음(설계 §7.1b 7 「공용 코드는 엔진 공유 규칙대로」). 두 도구의 같은 묶음 손실 동일성은 시험(test-engineer).
- 이 도구는 남의 도구 소스를 import 하지 않는다(cpt·eval 의 식은 `pmodel-train` 사본 또는 이 도구 안 사본으로 — probe 토크나이저 대조처럼).

## 18. 규모 · 시간 어림

> 가정(어림 — 정본은 preflight `plan.json`): 처리량 = cpt §15.11a 의 MFU 35% 어림 ㉡(tok/s — A100 ×8: 4B 36,200 · 8B 17,800 · 14B 9,900 / H200 ×2: 4B 28,700 · 8B 14,100 · 14B 7,800 — 14B 는 H200 ×2 에서 전체 학습 불가, LoRA 만) · 평가·저장 5% 더함 · 지시학습 토큰 = 프롬프트 + 응답 전부(손실은 응답만이지만 계산은 전부) · LoRA 는 전체와 같은 시간(보수 — cpt §15.24 ⑧) · **혼합 S 의 크기는 아직 없다**(`mix.sft_total_records` null — 사람이 mix 보고를 보고 적음). 아래 S 는 가정 **100만 기록 × 평균 800 토큰**(프롬프트 약 700 — respgen.md §12 의 가정 ㉡ · 새 응답 약 120 ㉡)이다.

**1억 토큰당 시간** ㉠(위 처리량에서): A100 ×8 — 4B 약 0.8 · 8B 약 1.6 · 14B 약 2.9시간 · H200 ×2 — 4B 약 1.0 · 8B 약 2.1 · 14B(LoRA) 약 3.7시간.

| 무엇 | 토큰(가정) | 8B A100 ×8 | 8B H200 ×2 | 4B / 14B(A100 ×8) |
|---|---|---|---|---|
| B0·B1 본 지시학습 한 벌(S 2바퀴) | 16억 | 약 26시간(1.1일) | 약 34시간(1.4일) | 약 13시간 / 약 46시간 |
| 기반 출발 파일럿(5% · 2바퀴) | 0.8억 | 약 1.3시간 | 약 1.7시간 | 약 0.6 / 2.3시간 |
| 시범 짧은 지시학습 한 벌 — 몫 5% / 10% / 100%(Q2-227) | 0.8 / 1.6 / 16억 | 약 1.3 / 2.6 / 26시간 | 약 1.7 / 3.4 / 34시간 | — |
| 시범 짧은 지시학습 전체 — 2×2 8벌 + B0 전체 2 + B0 LoRA 2(Q2-220) + 학습 곡선 3 ≈ 15벌 | × 15 | 5%: 약 19시간 · 10%: 약 39시간(1.6일) · 100%: 약 16일 | × 약 1.3 | — |
| C 한 벌(S_C 30,000 × 800 = 0.24억 · 1바퀴 · LoRA) + 경보 채점 넷(망각 문항 프롬프트 약 1,060만 토큰 ㉡ eval.md §30 — 순전파만, 학습 걸음의 약 1/3 비용으로 어림) | 0.24억 + 채점 | 약 0.4시간 + 채점 약 15분 ≈ 0.6시간 | 약 0.8시간 | 14B 약 1.1시간 |
| C 학습률 탐침 셋 | × 3 | 약 1.8시간 | 약 2.4시간 | — |
| preflight 한 번(≥ 20걸음 · T 의 1/50) | — | 약 0.5시간(본 학습 기준) | 약 0.7시간 | — |

- **작은 걸음의 처리량 위험**: R = 16 기록을 8장에 나누면 장마다 한 걸음에 기록 둘(약 1,600 토큰)이라 FSDP 모으기·나누기 통신이 계산보다 커져 MFU 가 35% 보다 크게 낮을 수 있다(실측 전). 걸음의 수식은 장 수와 무관하므로(§4.3·§5) **LoRA 갈래·짧은 지시학습은 장을 나눠 여러 run 을 동시에**(예: 8B LoRA 는 2장 한 run 으로 메모리가 들어감 ㉠ cpt §15.24 ⑧ 식 — 4 run 동시) 돌리는 배선을 권한다. 전체 학습은 8B 가 4장 이상(장당 분할 상태 P × 16 ÷ G — 2장이면 65.5GB 만으로 72 에 가까움 ㉠). 실제 tok/s 는 preflight ⑦.
- **결론**: S 크기가 가정과 같다면 본 지시학습(B0·B1 각 시드 둘 = 4벌)은 8B A100 ×8 에서 약 4.3일 GPU 줄, 시범 짧은 지시학습은 몫 10% 면 약 1.6일 · 5% 면 약 0.8일, C 는 탐침 셋 포함 2시간 안쪽. **S 가 크면 본 지시학습이 본 CPT(약 2.2일 ㉡) 보다 길어질 수 있다** — 혼합 총 건수를 정할 때(사람 — mix 보고) 이 표를 함께 본다.
- 디스크: `final` 8B 약 16GB(LoRA + 어댑터 약 1.4GB) · 재개 상태 둘(전체 8B 약 131GB ㉡ cpt §15.7 · LoRA 약 11GB).

## 19. 구현 회차(tool-builder sft · test-engineer 분리 — 이 회차는 코드 없음, 순서는 조율자·사람)

| 회차 | 내용 | 선행 | 어림 |
|---|---|---|---|
| **S1** | `tools/sft/`(tool.toml·생성 `[parameters]`·pyproject·README) · `packages/pmodel-train` 첫 사본(cpt 엔진 읽어 복사) · `train`(전체 경로) — 렌더·`TPL_MARKS_V1`(Qwen3-8B 고정 판 틀)·이중 대조·손실 가림·묶음 경계 주의·걸음·순서·일정·재개·내보내기(§10 1~5·7) · types `sft_trace`·`checkpoint.json.training` 넓힘 · precheck §13(경보·파일럿·점검 줄 빼고) · 가짜/작은 모델 CPU 시험 | — (mix 산출 없이 합성 혼합으로 시작 가능) | 약 2.5 실작업일 |
| **S2** | `preflight` 명령 ①~⑦·⑨ · `sft_preflight` 타입 · `edges.preflight_same` · 학습 계획 | S1 | 약 1.5일 |
| **S3 = S-lora** | LoRA 경로(§6.2) · `pmodel-train` LoRA 모듈(C-lora 가 먼저면 사본만) · preflight ⑧ · §10 6 | S1 · Q2-218 ②(답 전 `all_linear`) | 약 1.5일(C-lora 뒤면 약 1일) |
| **S4** | 경보(§8.1 — probe 채점·판정·멈춤·인정) · 파일럿 확인(§8.2) · `init_points` · measures 나머지 | S2 · eval `probe`(있음 ㉡ eval.md §30) | 약 1.5일 |
| **S5 배선** | contract-designer(문안) → 조율자: §7 표의 단계 · config 실키(cf1 선언 집합과 한 커밋) · 레시피 시험(본 크기 단계의 preflight·파일럿 셋·C 의 probe·짝 묶음) · 흐름 `planned` 정리 | S1~S4 · mix MX-rw(S·S_C 산출) · respgen R2 · Q2-225~227 · Q2-218·220·221 | 약 1일 |
| GPU | 실모델 preflight(주 모델) · 재개·결정성 두 번 해시 · 처리량 | 장비 확정(D2-0580) · GPU 허용 회차 | — |

- 시험(test-engineer — 문안): 표시 틀을 지운 렌더 = 공식 렌더(Qwen3 고정 판) · 표시 하나를 옮긴 사본 → `mask_mismatch` · 빈 생각 구간을 응답 쪽에 넣은 사본 → `template_not_prefix` · 턴 끝 토큰을 손실에서 뺀 사본 → 이중 대조가 잡음 · 묶음 손실 = 기록별 합(경계 차단을 끈 사본 → ④ 실패) · 손실 정규화가 장 수와 무관(1장·2장 같은 걸음 손실 허용오차) · 바퀴 순서·버린 나머지 재계산 · 끝 목록에서 턴 끝을 지운 사본 → `sft.turn_end_eos` · config.json 토큰 값을 바꾼 사본 → `sft.config_tokens_unchanged` · B = 0 첫 손실 = 출발 · 병합 배율 빠진 사본 → ⑧ · 경보 인정 뒤 이어 간 산출 = 끊지 않은 산출 · 파일럿 셋의 짝 아닌 결과 → `pilot_mismatch` · 격차 5.0 정확히 = 통과(넘을 때만) · `records_share` 부분집합 포함 관계.

## 20. 설정(지금은 주석 제안 — 실키는 S5 와 cf1 선언을 한 커밋에)

`recipes/police/config/sft.yaml` 끝에 주석으로 적었다: `sft.training`(lr · records_per_step · schedule · seq_len · resume_every_steps · memory · short_share) · `sft.instruct_start.records_per_step` · `sft.alarm.base_start_pilot.acknowledged_pilot`. 값이 사람 몫인 잎(lr·records_per_step·schedule·short_share)은 열린 결정 번호를 달았다. 세부 구현값(옵티마이저 상수·표시 틀·길이 초과 상한·점검 걸음 수)은 계약 상수(D2-0049 — 설정에 두지 않음).

## 21. 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트가 요구하는 측정값의 생산자 | gates.toml 그대로 — 멈춤 기준(경보·파일럿 확인)은 도구 안 판정 + measure(`sft.forgetting_watch`·`sft.pilot_gap`)이고 사람 확인은 오류 class human 과 config.local 인정 키. 생산자 없는 게이트를 먼저 넣지 않음 |
| ② consumes 요구 ⊆ 생산자 checks | `records`(mixed_training_jsonl) — requires 일곱은 mix §19.8 제안·M1 구현 검사 이름(mix.md §20 13 「임시 선언」 — types.toml 이 아직 자리표시라 S1 이 그 칸을 채울 때 mix 와 맞춤) · `init`(checkpoint_hf 계열) — `checkpoint.tokenizer_line_matches` 는 ckpt·cpt 가 냄 · `init_points`(checkpoint_series) — `checkpoint.eos_preserved` 는 cpt C4 가 냄 ㉡ · `probe` — `probe.tokenizer_line_matches` 는 eval 이 냄 ㉡ eval.md §30 ③ · `pilot_results`·`reference_results`(eval_results) — 생성 채점 칸은 eval V1 이 냄 · 산출 `final`(checkpoint_native) 의 requires `checkpoint.tokenizer_line_matches`·`checkpoint.eos_preserved` 는 §10 이 냄 |
| ③ 단계 그래프가 types 로 이어지나 | trainset `sft_jsonl` → respgen(`sft_rewritten_jsonl`) → mix sft(`mixed_training_jsonl` — MX-rw 뒤) → **sft `train`**(`checkpoint_native`) → eval evaluate `model_native`(render-7) · rl(RL0 — checkpoint_hf is_a) · ckpt import(`checkpoint_hf` — A0) → sft `chat_source`·`init`(C) · cpt `final`/`merged`/`points` → sft `init`/`init_points` · eval `probe`(`forgetting_probe` — model = C 출발) → sft `probe` · sft(파일럿 `final`) → eval → sft 본 run `pilot_*` |
| 짝 | 짝의 정본 `base_model.instruct_pairs` 한 곳 — sft 는 읽지 않고 배선이 묶음(레시피 시험). respgen 의 `pairs`·`primary` 파라미터와 겹치지 않음 |
| 기존 단계 낡음 | 이 회차는 문서·config 주석·열린 결정만 — `pmodel status --json` 전후 단계별 상태 대조(커밋 메시지·보고) |

## 22. 영향받는 도구 · 문서(조율자가 구현자에게 통지)

- **sft**(새 — S1~S4) · **`packages/pmodel-train`**(새 공용 엔진 — S1, LoRA 모듈은 C-lora/S3 가운데 먼저) · **cpt**(코드 변경 없음 — C-lora 가 먼저 오면 LoRA 모듈을 `pmodel-train` 에 짓고 사본으로 싣는 선택지만; `docs/tools/cpt.md` 는 이 회차에 고치지 않음 — 다른 에이전트 구현 중) · **mix**(MX-rw — S·S_C 산출, `mixed_training_jsonl` 타입 채움 때 requires 이름을 §21 ② 와 맞춤, 생각 표지 전수 검사를 mix 쪽 사후 검사로도 둘지 그 회차가 정함) · **eval**(코드 변경 없음 — `model_native` 로 sft `final` 을 받고, `probe` 로 C 출발 문항을 냄 · 보고에 「경보 측정 불일치」 표시는 VD) · **verdict**(VD — 2×2·B0 두 벌·C 행 · 경보 측정 불일치 표시) · **rl**(RL0 — C·B1 강화학습 출발 = sft `final`) · 설계 `docs/design/two-lines-post-training.md`(§4·§7.1b 를 이 문서로 가리킴 — 이 회차가 고침).

## 23. 사람이 정할 것 → `docs/decisions/open.md` Q2-225 ~ Q2-227

| 번호 | 물음 | 추천 |
|---|---|---|
| **Q2-225** | 공식 지시 출발 갈래(C)의 멈춤 기준 「일반 능력 2%p」를 무엇으로 잴까 | (가) 학습 안에서 망각 문항(채팅 틀 보기 우도 — 사전학습 경보와 같은 짜임)으로 재고, 끝난 모델의 생성 채점 망각 점수를 보고에 나란히 실어 차가 10%p 를 넘으면 표시 — §8.1 |
| **Q2-226** | 연구 갈래·시범 전체 지시학습의 학습률·걸음 크기·일정 | 학습률 2e-5 · 걸음당 기록 16 · 예열 3% 뒤 선형 감쇠(바닥 0) — 사람 사전 파일럿 R16-4 의 지시학습 값과 같게 두어 2×2 에서 지시학습 방식만 다르게 — §6.1·§7 |
| **Q2-227** | 시범(2×2 · B0 비교 행 · 학습 곡선)의 「짧은 지시학습」 크기 | 같은 혼합의 10%(같은 순서 표집 — 5% 파일럿을 포함) · 2바퀴 — 8B 큰 장비에서 15벌 남짓 약 1.6일 — §5·§18 |

열린 결정 Q2-218(사전 파일럿 걸음·층)·Q2-220(B0 두 벌)·Q2-221(C 학습률 탐침 점)은 이 계약의 값 자리를 그대로 가리킨다(이 회차가 닫지 않음).

## 24. 설계 범위 안의 결정(장부에 「설계 범위 안의 결정」으로 — 조율자 기록)

① 명령 둘(`train`·`preflight`) — 파일럿·짧은 지시학습·학습 곡선·C 모두 `train` 하나, 차이는 입력과 config 덩이 ② 산출 = 기존 `checkpoint_native`(새 체크포인트 타입 없음) + 새 `sft_trace`·`sft_preflight`, 평가 지점 묶음은 내지 않음 ③ 기반 출발의 틀·토크나이저·생성 설정 = 짝 지시 모델 반입 산출(`chat_source`)에서 바이트 복사, 판정 = 어휘 동일 검사(모델 이름 아님) ④ 손실 = 모든 assistant 턴의 응답 + 턴 끝 토큰, 걸음 전역 토큰 평균 ⑤ D2-0045 집행 = 표시 틀 표 `TPL_MARKS_V1`(공식 틀 sha256 열쇠) + 접두 차분과 이중 대조 ⑥ 학습 렌더 접두 = 평가 `render-7` 프롬프트 꼬리 검사 ⑦ 걸음 = 기록 수(장 수 배수), 장 안 패킹 + 기록 경계 주의 차단, 바퀴 끝 나머지 버림 ⑧ 길이 초과 기록은 빼고 셈 · 상한 0.5% ⑨ 몫 표집 `records_share`(sha256 순 — 작은 몫 ⊂ 큰 몫) ⑩ C 경보 = 학습 안 probe 채점(설계 §4.1 의 생성 채점 두 단계 흐름을 바꿈 — 사람 확인 Q2-225), 1.0 지점은 보고만 ⑪ 파일럿 확인 = 본 run 시작 전 검사 + 파일럿 content_id 에 묶인 인정 키, 확인 여부는 입력 존재로 ⑫ 옵티마이저 상수 `SFT_OPT_V1` ⑬ preflight 걸음 = max(20, T/50), 일정 칸은 점검 대조 밖, 점검은 (자료·모델 모양·방식)마다 ⑭ 공용 엔진 `packages/pmodel-train`(cpt 는 지금 고치지 않음 · LoRA 모듈 한 번) ⑮ `sft.lora_arm.grad_accum` 이름 유지(뜻 = 걸음당 기록 수) ⑯ `seq_len` 제안 8,192(갈래 사이 고정 `max_input_tokens` 와 같게).

## 25. v1 · 선행 연구(D2-0054 — v1 코드 `dsm/pipeline/stages/s11_finetune/run.py`·`dsm/tools/train/data.py` 는 이 회차가 읽음, 구현 회차가 다시 직접 읽음)

- **가져옴**: 고정 묶음 + 바퀴마다 순서만 섞기(`data.py` 「fixed_pack_shuffled_each_epoch」 — 이 계약은 기록 순서를 바퀴마다 sha 로 섞음) · 학습률 탐침 표를 사람이 보고 값을 적는 흐름(`sft_pilot` 의 lr_sweep — 「train.lr 은 사람이 적는다」) · 응답에만 손실(v1 본 지시학습 37.2% ㉡ — 원인 아님으로 판정, 분석 §3.3 S9).
- **버림**: 채팅 틀 없이 `질문\n답` + eos 로 묶은 파일럿 렌더(`_pack_sft`) · 경계 마스킹 없는 묶음(`boundary_masking: false` — 분석 S10 「확인 못 함」) · 저장 때 생성 설정·모델 설정 토큰 값 덮어쓰기(분석 §3.5) · 멈춤 기준 없는 긴 지시학습(공식 지시 위 1e-5·2바퀴 −6~−12%p ㉡ S7) · 기반·지시 출발을 같은 학습률로.
- **선행 연구 비교(원칙 11 — 숫자는 옮기지 않고 관행만)**: Tülu 3 의 지시학습(응답만 손실 · 묶음 · 손실 합 정규화를 장 수 무관하게 — 이 계약의 전역 토큰 평균과 같은 동기) · TRL 의 `assistant_only_loss`(`{% generation %}` 표시 틀로 응답 구간을 얻음 — D2-0045 와 같은 방식, 이 계약은 접두 차분으로 한 번 더 대조) · 「LoRA Without Regret」(LoRA 의 알맞은 학습률은 전체 학습보다 크다 — Q2-221·Q2-226 의 근거 문단에 씀, 수치는 researcher 확인 대상) · SDFT·RL's Razor(출발 분포와의 격차가 클수록 잊음 — 분포 격차 기록 §8.3 의 까닭).
