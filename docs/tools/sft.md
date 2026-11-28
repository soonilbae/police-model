# sft — 지시학습 도구 계약 (판 1 문안 S0 · 2026-11-21 · 판 2 문안 S0b · 2026-11-21 — 감사 TC1~TC16·D2-0597·D2-0598 반영 · 판 3 문안 S1b · 2026-11-21 — D2-0604 계약 질문·D2-0603 ② 반영 · 판 4 문안 S4c · 2026-11-22 — S2~S4·cpt C-lora 계약 질문 처분, S1~S4 구현됨·S4b·S5 대기)

> **판 2(S0b — 2026-11-21)**: 감사 `docs/reviews/2026-11-21_training-contracts-audit.md`(TC1~TC17)와 사람 결정 **D2-0597**(「모두 추천대로 진행해」 — Q2-218~227 닫힘, **Q2-225 는 생성 채점이 정식 멈춤 기준 · 학습 안 probe 는 조기 신호(보조)**, LoRA 모듈은 공용 `packages/pmodel-train` 에 한 번만)·**D2-0598**(4B 짝 지시 모델 = Qwen3-4B, 2507 은 짝 아님)을 옮김. 바뀐 자리: §3(새 명령 `train-part`·새 타입 `sft_state`) · §4.3 ②(다턴 대조 규칙 — 고정 판 틀 실측) · §6.2 · §7(짧은 B0 행·B0 LoRA 확정·학습 곡선 읽기) · §8.1(지점 조각 + eval 생성 채점 + 다음 조각 시작 전 판정) · §8.2(파일럿 대조 열쇠에서 시드 뺌 · 문턱은 logs) · §9·§12~§16 · §17(LoRA 자리 확정) · §18~§24. 바뀐 자리마다 〔판 2〕.
>
> **판 3(S1b — 2026-11-21)**: S1 구현(5d29d47)이 올린 계약 질문 다섯과 그 처리(장부 **D2-0604** — 조율자 선택)·구현 절 §26.2 의 설계 범위 결정 가운데 계약 본문에 들어갈 다섯, 그리고 사람 결정 **D2-0603** ②(C 갈래 경찰 몫 0.80 이상)를 옮김. 바뀐 자리: §3(C 조각의 학습 상태 산출 역할 이름 `state` → **`train_state`** — spine `status.json` 예약 키) · §4.1(어휘 **같음** → **포함** 검사) · §6.1(마지막 걸음 학습률) · §7 C 줄(S_C 경찰 몫) · §12(`headroom_share`·`limit`) · §13(시작 전 검사 둘 · `records_requires` 판정) · §14(`step_seconds` 는 trace 밖 logs) · §15(공통 measure 다섯) · §16 · §19(음성 대조 문안) · §24 ③. 바뀐 자리마다 〔판 3〕. **코드 영향**: §4.1 포함 검사·§3 역할 이름은 sft 도구 판 올림(S1 코드는 같음 검사 — 구현자 몫, 이 회차는 코드를 고치지 않음). 나머지는 S1 구현을 계약이 따라간 것(코드 변경 없음).
>
> **판 4(S4c — 2026-11-22)**: 구현 회차 S2(D2-0607)·S3(D2-0614)·S4(D2-0616)의 계약 질문 22개와 cpt C-lora(D2-0611)의 질문 1·2·4·5 를 처분함 — 처분 표·새 작은 회차는 **§30**. 바뀐 본문 자리: §4.1(㉲ 설정 어휘 크기 · ㉳ 토크나이저 규칙 대조 · 한계) · §8.1 ③(조기 신호 기준점 · 끊지 않은 train 의 지점) · §8.2(인정 값 = id 16진 앞 12자) · §9·§12·§14(대조 열쇠 = 학습을 정하는 파라미터) · §10 6(LoRA 검사 이름 — 타입 사전 `checkpoint.lora_merged`·`checkpoint.lora_adapter_shape`) · §11(① 실패 경로 · ⑦ 문턱 · ⑧ 뜻 · ⑨ 셋째 조건 · probe 는 공식 지시 출발만) · §13(probe 줄) · §14(`training` 두 꼴) · §15(칸 범위·`step`·`sft.lora` 칸) · §16 · §19. 바뀐 자리마다 〔판 4〕. 사람에게 새로 묻는 값 없음.
>
> **판 6(2026-11-23 — 사람 결정 D2-0662, v1 지시학습 심층 분석 후속)**: §37 이 정본 — C 의 응답 모델 = 출발 모델 대조 · B1 5% 파일럿 갱신량 비교 점(학습률 1e-5·걸음당 64) · 스파이크 셈 `spike-1`(공용 엔진 tr-8) · 원천별 분포 격차 `gap-2` · 학습률 합 `sft.lr_sum` · §26.1 「버림 ③」 정정. 바뀐 본문 자리: §7(비교 점 줄) · §8.2 · §8.3 · §11 ③ · §15 · §26.1. 사람에게 새로 묻는 값 없음(C 일반 몫 자기 생성의 안전 몫·원천 구성은 respgen.md §21.6 — Q2-239·Q2-240).
>
> 근거: 장부 **D2-0579**([1] 두 갈래 · [2] 응답 꼴 「짧은 근거 + 마지막 줄 `답: …`」 · [5] 지시학습 멈춤 기준 · [6] 생각 모드 주 채점 끔 · 그 밖 추천 — 체크포인트 저장 끝 토큰 확인·공식 지시 출발 학습률 탐침 1e-6 포함·분량 수만 행 이하) · **D2-0584**(② B1 도 배포 후보 · ③ 재작성 자료를 B0·B1·C 가 함께 · ⑥ C 분량 상한 30,000) · **D2-0588**(① B1 에도 강화학습) · **D2-0590·D2-0592**(시범 학습 방식 2×2 — 전체/LoRA × 전체/LoRA, 되새김 0, 시드 둘, C 지시학습 LoRA 고정) · **D2-0593**(모델 후보는 config 에서만) · **D2-0594**(2×2 는 주 모델로만) · D2-0045(SFT 템플릿 `{% generation %}` 필수) · D2-0127 ②·D2-0167 ②(전체 매개변수 원칙·옵티마이저 메모리 절감 금지 — LoRA 예외는 D2-0590) · D2-0048(다른 단계 상태 불변) · D2-0049(설정값은 config 한 곳).
> 설계 정본이던 곳: `docs/design/two-lines-post-training.md` §4(멈춤 기준·파일럿·분포 격차)·§5(생각 모드)·§6.2(끝 토큰)·§7.1a(2×2)·§7.1b(LoRA 지시학습 경로) — **이 문서가 그 절들을 도구 계약으로 옮긴다. 겹치면 이 문서가 이긴다.** 사전학습 쪽 대응 계약은 `docs/tools/cpt.md` §15(엔진·preflight·재개·망각 경보)·§15.24(LoRA) — 같은 규칙은 가리키고 다른 점만 적는다.
>
> 이 문서는 **계약 문안**이다. `tools/sft/`(tool.toml·`[parameters]`·코드)·types.toml 새 타입·레시피 단계·config 실키는 구현 회차 S1~S5 가 시험과 한 커밋씩 넣는다(§19 — 구현 전 tool.toml 을 두면 계약 시험이 구현 몫으로 실패한다). 수치 표기: ㉠ = 이 회차가 셈 · ㉡ = 계약·분석 원문에서 읽음 · 어림 = 가정을 밝힌 계산(정본은 preflight `plan.json`). **2026 기출 문항 내용은 이 문서·설정·산출·보고 어디에도 싣지 않는다.**

---

## 0. 한 줄 요약

mix 가 낸 지시학습 혼합(`mixed_training_jsonl` — respgen 재작성 응답이 들어간 채팅 꼴)을 받아, **출발 체크포인트의 채팅 틀(생각 끔 렌더)로 토큰화하고 assistant 응답 토큰(턴 끝 토큰 포함)에만 손실**을 두어 전체 매개변수 또는 LoRA 로 학습하고, 평가·강화학습이 그대로 읽는 체크포인트(`checkpoint_native` — 채팅 틀 선언·끝 토큰 목록 보존)를 낸다. 공식 지시 모델 출발(C)은 〔판 2 — D2-0597 Q2-225〕 학습을 지점(진행 10%·25%·50%)마다 조각으로 끊어 그 지점 가중치를 eval 이 **생성 채점**(render-7)으로 재고, 다음 조각이 시작 전 검사에서 일반 능력이 출발보다 2%p 넘게 떨어졌으면 멈추며(정식 멈춤 기준) — 학습 안 망각 문항(eval `probe`) 보기 우도는 조기 신호로 보고만 하고 —, 기반 출발(B0·B1)의 본 학습은 5% 파일럿의 개발 기출 결과가 공식 지시 모델보다 5%p 넘게 낮으면 시작 전에 사람 확인을 요구한다.

## 1. 결정 → 계약 대응

| 결정 | 계약 자리 | config(값의 정본) |
|---|---|---|
| D2-0579 [2] 응답 꼴 | 이 도구는 응답을 고치지 않음 — 재작성은 respgen(`docs/tools/respgen.md`), 혼합은 mix. 이 도구는 받은 응답을 **그대로 학습 표적**으로(§4) | `sft.response_form`(읽는 쪽 respgen) |
| D2-0579 [5] 멈춤 기준 · 〔판 2〕 D2-0597 Q2-225(생성 채점 정식 · probe 보조) | §8.1(C — 지점 조각 `train-part` → eval 생성 채점 → 다음 조각의 시작 전 판정 · 학습 안 probe 는 조기 신호 보고) · §8.2(기반 출발 파일럿 확인) | `sft.alarm.instruct_start.*` · `sft.alarm.base_start_pilot.*` |
| D2-0579 [6] 생각 끔 | §4.2 — 학습 렌더 = 평가 `render-7` 의 프롬프트 쪽(빈 생각 구간은 프롬프트 쪽, 손실 없음) | 등록부 `thinking` 선언(체크포인트 `declaration`) |
| D2-0579 그 밖 — 끝 토큰 | §10 `checkpoint.eos_preserved` + `sft.turn_end_eos` | — |
| D2-0579 그 밖 — C 학습률 탐침 1e-6 포함 | §7 C 줄(학습률 = run 파라미터 하나, 탐침 점마다 단계 하나) | `sft.instruct_start.lr_probe` — 〔판 2〕 D2-0597 Q2-221 로 1e-5·2e-5·5e-5(LoRA 라 1e-6 포함 조건은 대체) |
| D2-0584 ⑥ C 분량 30,000 | mix 가 S_C 를 뽑음(MX-rw) — 이 도구는 받은 혼합 전부 | `sft.instruct_start.max_records` |
| D2-0590·D2-0592 2×2 · C LoRA | §6.2 LoRA 경로(설계 §7.1b 를 옮김) · §7 갈래 표 | `sft.lora_arm` · `sft.instruct_start.training_method`·`adapter` |
| D2-0593 모델 후보 config 에서만 | 도구는 모델 이름을 모름 — 입력 체크포인트의 선언·모양만 읽음, 틀 표는 틀 sha256 열쇠(§4.3) | `base_model.*`(레시피 배선만 읽음) |
| D2-0045 `{% generation %}` 필수 | §4.3 표시 틀(공식 틀 + `{% generation %}` 표시) — 손실 가림의 정본, 문자열 차분과 이중 대조 | `sft.generation_template_required`(이 도구가 읽음) |
| D2-0127 ②·D2-0167 ② | 전체 학습이 기본, LoRA 는 2×2 의 (2)(4)·B0 LoRA·C 만 · 어댑터 Adam fp32 | `base_model.training_method`(full) |
| 〔판 2〕 D2-0597 Q2-218·220·226·227 | §6.2(LoRA 대상 = 주의·MLP 모든 선형 · dropout 0 · 걸음 기록 16) · §7(B0 를 방식별 둘) · §6.1(전체 학습률 2e-5 · 걸음 16 · 예열 3% 뒤 선형 감쇠) · §5·§7(시범 짧은 지시학습 = 같은 혼합 10% · 2바퀴) | `sft.lora_arm.*` · `sft.training.*`(주석 — 실키는 S5) |
| 〔판 2〕 D2-0597 TC5(조율자) | §17 — LoRA 모듈은 공용 `packages/pmodel-train` 에 한 번만(cpt·sft 함께) | — |
| 〔판 3〕 D2-0603 ② 경찰 몫 — S 0.60 이상(B 갈래 = 연구 갈래 B0·B1·2×2) · S_C 0.80 이상 | 이 도구는 몫을 다시 맞추지 않음(§5 — mix 가 집행, 이 도구는 `mix.shares` 가 모두 ok 인지만 §13 `inputs.records_requires`) · §7 C 줄 | `sft.mix.police_share_min`(0.60) · 제안 `sft.mix.instruct_start_police_share_min`(0.80 — 주석, MX-rw) |
| 〔판 3〕 D2-0604 ①~⑤(조율자 — S1 계약 질문) | ① §4.1 어휘 포함 검사 · ② §14 `step_seconds` 는 logs · ③ §19 음성 대조 문안 · ④ §3 역할 `train_state` · ⑤ §6.1 마지막 걸음 학습률 = 바닥(0) · §26.2 의 다섯을 본문에(§12·§13·§15) | — |
| 〔판 2〕 D2-0598 | 4B 짝 = Qwen3-4B(생각 끄기 `enable_thinking` — 8B·14B 와 같은 틀 ㉠ §4.3) · Qwen3-4B-Instruct-2507 은 짝 아님 | `base_model.instruct_pairs` |

## 2. 하는 일 · 하지 않는 일

- **한다**: 채팅 틀 렌더·토큰화·손실 가림 · 묶음(패킹 — 기록 경계 주의 차단) · 전체/LoRA 학습 · 재개 · 학습 안 망각 경보(C) · 파일럿 확인(기반 출발 본 학습) · 체크포인트 내보내기(끝 토큰·선언·틀 보존) · 출발 전 점검(`preflight`).
- **하지 않는다**: 응답 재작성(respgen) · 혼합·몫·차단 대조(mix — 이 도구는 mix 의 보증을 manifest 로 확인만) · 생성 채점(eval — 지시학습 뒤 모델의 주 채점은 eval `render-7`) · 병합 갈래(chat vector — D2-0581 보류, 진단은 cpt `chatvec`) · 강화학습(rl — RL0) · 다른 단계 산출을 고치거나 다시 돌리는 일(D2-0048) · 설정을 스스로 바꾸거나 학습을 스스로 끝내는 일(경보는 멈추고 사람 확인).

## 3. 명령 · 입력 · 출력

명령 셋 — `train`(모든 지시학습 run: B0·B1 본 학습, 기반 출발 파일럿, 시범 짧은 지시학습, 학습 곡선, C 의 마지막 조각) · **`train-part`**(〔판 2 — D2-0597 Q2-225〕 C 의 지점 조각: 학습을 다음 경보 지점까지만 하고 그 지점 가중치·재개 상태를 냄 — §8.1) · `preflight`(출발 전 점검). 셋 다 같은 엔진·같은 파라미터 꼴(점검은 「본 학습과 같은 설정으로 짧게」라야 뜻이 있으므로 — cpt §15.2 와 같은 까닭).

| 명령 | 입력(역할: 타입 · 필수) | 산출(역할: 타입) |
|---|---|---|
| `train` | `records`: mixed_training_jsonl(하나 · 예 · carries) · `init`: checkpoint_hf(is_a 하위 포함 — ckpt import·cpt `final`/`merged`·sft `final`) **또는** `init_points`: checkpoint_series(cpt 평가 지점 묶음 — 학습 곡선, 파라미터 `init_point_tokens` 로 한 지점) — 둘 중 정확히 하나 · `chat_source`: checkpoint_hf(기반 출발이면 예 — 짝 공식 지시 모델의 반입 산출, §4.1) · `probe`: forgetting_probe(공식 지시 출발이면 예 — §8.1) · `preflight`: sft_preflight(선택 — 주면 대조 §11, 본 크기 단계는 배선으로 필수) · `pilot_model`: checkpoint_native · `pilot_results`: eval_results 여럿 · `reference_results`: eval_results 여럿(셋 함께 — 주면 파일럿 확인 §8.2) | `final`: checkpoint_native · `trace`: **sft_trace**(새 — §14) |
| `train-part` 〔판 2〕 | `train` 과 같은 `records`·`init`·`probe`(필수 — 지시 출발만)·`preflight` + **이음 넷**(함께 — 첫 조각은 없음): `resume`: **sft_state**(새 — 앞 조각의 재개 상태) · `alarm_model`: checkpoint_native(앞 조각의 `point`) · `alarm_results`: eval_results 여럿(그 지점의 생성 채점 — 망각 감시 벤치마다 하나) · `alarm_reference`: eval_results 여럿(출발 모델의 같은 묶음 같은 채점) | `point`: checkpoint_native(그 지점 가중치 — eval 생성 채점용) · `train_state`: **sft_state**(새 — 〔판 3 — D2-0604 ④〕 역할 이름 `state` 는 spine `status.json` 예약 키라 거부됨 → `train_state`, cpt `stable` 의 같은 자리 이름과 같음) · `trace`: sft_trace(그 조각까지) |
| `preflight` | `records` · `init`/`init_points` · `chat_source` · `probe`(선택 — 주면 ⑨) | `report`: **sft_preflight**(새 — §14) |

- 〔판 2〕 `train` 도 이음 넷을 받는다(C 의 마지막 조각 — 마지막 경보 지점부터 끝까지, 산출 `final`·`trace`). 이음 넷은 셋 다 또는 넷 다 없음(`inputs.alarm_quad` — 넷이 함께 와야 함). `train-part` 는 공식 지시 출발(선언 `from_tokenizer` · `init.mode = pretrained`)에서만 받음(기반 출발이 부르면 `input_invalid` — 기반 출발은 파일럿 확인 §8.2 로).

- **parents·권리**: `final`·`point`·`train_state`·`trace` 의 parents = `records`·`init`(또는 `init_points`)·`chat_source`(토크나이저·틀·생성 설정 파일이 산출에 실림 — 권리 최솟값 전파 대상) — 〔판 2〕 이음 조각은 여기에 `resume` 을 더함(앞 조각의 가중치가 이어지므로 — cpt `anneal` 이 `train_state` 를 부모로 두는 것과 같음). `probe`·`preflight`·`pilot_*`·`reference_results`·`alarm_model`·`alarm_results`·`alarm_reference` 는 **제어 입력**(권리·parents 밖 — cpt 의 `probe`·`preflight` 와 같음; `alarm_model` 의 가중치는 읽지 않고 선언·대조 칸만 읽음). 출력 이름이 `records` 를 쓰지 않아 소비·산출 역할 이름이 겹치지 않는다(spine 은 소비 역할 이름을 파라미터 이름으로 씀 — 〔판 2〕 새 역할 `resume`·`alarm_*`·`point`·`train_state` 도 서로 겹치지 않음).
- **명령별 산출만**(spine 선택 산출은 `when = {adapter_in}` 하나뿐 — cpt §15.2): `train` 은 언제나 `final`·`trace` 둘, `train-part` 는 언제나 `point`·`train_state`·`trace` 셋. **평가 지점 묶음(`points` — checkpoint_series)은 내지 않는다**: 〔판 2〕 C 의 지점은 조각마다 `point` 하나(eval 이 그 하나를 생성 채점하고, 다음 조각이 그 결과로 판정 — §8.1), 학습 곡선 출발 지점은 cpt `points`.
- **정확히 하나만 받는 입력**: `records` 둘 이상 → `input_invalid`(혼합은 mix 한 곳 — 여러 혼합을 이 도구가 다시 섞지 않음). `records` 타입이 `mixed_training_jsonl` 밖(예 `sft_jsonl`·`sft_rewritten_jsonl` 직접) → `input_invalid`(차단·몫 대조를 거치지 않은 자료로 학습하지 않게).

## 4. 학습 자료를 토큰으로 — 채팅 틀 · 생각 끔 · 손실 가림 · 끝 토큰

### 4.1 틀의 출처

| 출발 | 틀·토크나이저·생성 설정 | 판정자 |
|---|---|---|
| 공식 지시 모델(C — `init` 의 `checkpoint.json.declaration.chat_template = from_tokenizer`) | `init` 의 것 그대로 | 체크포인트 선언 |
| 기반 모델·CPT 체크포인트(B0·B1·2×2·학습 곡선 — 선언 `none` 또는 없음) | **`chat_source`**(짝 공식 지시 모델 반입 산출)의 `tokenizer/`·`model/generation_config.json`·`declaration`(chat_template·thinking)을 바이트 그대로 옮김 | 체크포인트 선언 |

- 기반 출발에 `chat_source` 가 없으면 `chat_source_required`, 지시 출발에 `chat_source` 가 있으면 `input_invalid`(틀이 두 곳에서 오지 않게).
- ~~`chat_source` 는 `init` 과 **어휘가 같아야** 한다~~ → 〔판 3 — D2-0604 ① (a)〕 `chat_source` 의 어휘는 `init` 의 어휘를 **포함해야** 한다(precheck `edges.chat_source_vocab`): **㉮** 틀 출처 어휘 ⊇ 출발 어휘 — `init` 의 모든 토큰(일반·추가 토큰 모두)이 `chat_source` 에 있음 · **㉯** 공통 토큰은 **같은 id** · **㉰** `chat_source` 에만 있는 토큰(더한 토큰)의 id 는 모두 **출발 `model/config.json.vocab_size` 보다 작음**(임베딩·출력 행이 출발 모델에 이미 있음 — 가중치 모양을 바꾸지 않음) · **㉱** `model_family`·`declaration.arch` 가 같음 · **㉲**〔판 4 — S2 질문 3〕 두 쪽 `model/config.json` 의 `vocab_size` 가 같음(S2 구현 그대로 — 임베딩·출력 행 수) · **㉳**〔판 4 — S2 질문 6, 구현 S4b〕 두 쪽 `tokenizer/tokenizer.json` 의 토큰화 규칙 — `model.type`·`model.merges`·`pre_tokenizer`·`normalizer` — 이 같음(〔D2-0620 (a) — 구현 C6·LN 회차 §32〕 **`model.merges` 는 병합 규칙을 `[왼, 오]` 두 칸 목록으로 정규화해 순서까지 같음** — 문자열 꼴 「a b」 는 첫 공백에서 가르고 목록 꼴 [a, b] 는 그대로(tokenizers 판마다 같은 규칙을 두 꼴로 저장함 — Qwen3 기반 판 = 문자열 · 지시 판 = 목록, §31.1) · **`model.ignore_merges` 도 비교하되 칸이 없으면 기본값 false 로 읽음**(지시 판에만 `false` 가 적혀 있음) · `model.type`·`pre_tokenizer`·`normalizer` 는 JSON 값 그대로. ㉮~㉲ 는 토큰 → id 만 보아, 같은 글을 다른 조각으로 자르는 사본도 지난다. 출발 모델이 배운 조각과 산출 토크나이저의 조각이 갈리면 학습 렌더가 출발 모델에 낯선 id 열이 됨). 실제 세 짝은 `vocab.json`·`merges.txt` 바이트와 한국어 20만 자 인코딩 id 열이 같다(㉡ data-engineer 측정 — S2 보고 · S4b 가 실제 세 짝 통과를 먼저 확인하고, 하나라도 다르면 이 줄을 계약 질문으로 되돌림). 하나라도 어기면 `chat_source_mismatch`. 까닭(㉠ 2026-11-21 실측 §26.3): Qwen3 4B·8B·14B 세 짝 모두 지시 판에만 추가 토큰 넷(151665~151668 — `<tool_response>`·`</tool_response>`·`<think>`·`</think>`)이 있고 `vocab_size` 는 둘 다 151,936 — 판 2 의 「같음」 조건이면 실제 기반 출발 갈래가 모두 멈춘다. 포함 조건은 기반 판에서 지시 판을 만든 길(같은 행렬에 토큰 이름만 더함)과 같다. 더한 토큰은 지시학습 자료 안에 글자로 나오지 않는다(`records.no_think`·`records.no_special_tokens`) — 생각 끔 렌더의 빈 생각 구간(`<think>`·`</think>`)은 손실 밖 프롬프트 쪽에만 들어가 지시학습이 그 행을 **입력으로** 배운다(평가 `render-7` 의 프롬프트와 같은 자리). 같은 계열 기반·지시 짝(Qwen3 4B·8B·14B — 등록부 짝 표 `base_model.instruct_pairs`)은 이 조건을 만족하며(㉠ 세 짝 모두), 실제 판정은 이 검사가 한다(모델 이름으로 판정하지 않음). 「짝 표의 짝인가」는 레시피 배선이 `art://ckpt/<짝 이름>…@approved` 로 묶고 레시피 시험이 확인한다(도구는 config 의 짝 표를 읽지 않음 — 짝 표가 바뀌어도 끝난 sft run 의 파라미터는 그대로). 산출 `final` 의 `model/config.json` 은 출발 것 그대로(§10 ④ — `vocab_size` 불변)이고 `tokenizer/` 는 틀 출처 것(§10 ⑤)이라, 산출 토크나이저의 모든 id 가 산출 모델 어휘 크기 안에 든다(㉰ 가 그 보증).
- 〔판 4 — S2 질문 6〕 **알려진 한계**: 기반 판의 더한 id 행(Qwen3 151665~151668)은 기반 학습에서 쓰이지 않은 상수 행이다(㉡ 같은 측정). 기반 출발에서는 생각 끔 렌더의 빈 생각 구간이 그 행을 **입력으로만** 넣는다(손실 밖). 그래서 첫 걸음의 응답 손실·분포 격차(점검 ③ · §8.3)가 지시 출발보다 클 수 있다 — 막지 않고 보고(③ 은 원래 보고 항목). 지시학습이 그 행을 입력 쪽에서 배우는 것은 의도한 동작(평가 `render-7` 프롬프트와 같은 자리).
- 산출의 `tokenizer_line` = 틀 출처의 줄(기반 출발이면 `chat_source` 의 것) — `checkpoint.tokenizer_line_matches` 가 구조상 성립(cpt `chatvec` 가 지시판 토크나이저를 옮기는 것과 같은 규칙 — 설계 §6.1a).

### 4.2 렌더 — 평가 `render-7` 과 같은 프롬프트

- 기록 하나 = `messages`(system 은 맨 앞에만 · user/assistant 번갈아 · 마지막이 assistant — `messages.roles`). 렌더 = 틀 출처 토크나이저의 채팅 틀, **생각 끔**(선언 `thinking.off_method = template_kwarg` 면 그 인자 `off_value` = false — Qwen3 는 `enable_thinking=False`). `system_prompt` 꼴의 끄는 법은 판 1 에서 `param_value_not_implemented`(지금 후보는 모두 template_kwarg — 〔판 2〕 4B·8B·14B 지시 판 셋 모두 등록부에 `template_kwarg`·`enable_thinking` 선언 ㉡ config, 틀에 그 인자가 있음 ㉠ 2026-11-21 캐시).
- **마지막 assistant 턴의 손실 밖 머리**(틀의 assistant 머리 + 생각 끔 때 틀이 넣는 빈 생각 구간)는 **평가 `render-7` 이 생성 직전에 넣는 프롬프트 꼬리와 바이트 같다** — 같은 틀·같은 인자로 `add_generation_prompt` 렌더한 글이 학습 렌더의 접두여야 한다(검사 `template.prefix_consistent` — 기록마다; 어긋나면 `template_not_prefix`). 이것이 「학습 렌더 = 평가 렌더」의 기계 보증이다(설계 §2.1·§5 「빈 생각 구간은 프롬프트 쪽」).
- 기록 안 어떤 글에도 생각 구간 표지(`<think>`·`</think>`)가 있으면 `input_invalid`(설계 §5 — 지시학습 자료에 생각 흔적 없음. respgen 산출은 `messages.no_think` 를 이미 지나지만 일반 원천 변환분도 같은 혼합에 들어오므로 이 도구가 전수 확인 — 판정자는 표지 문자열 둘).

### 4.3 손실 가림 — 응답만(D2-0045 `{% generation %}` 표시 틀)

- **손실 대상** = 모든 assistant 턴의 **응답 글 토큰 + 그 턴을 닫는 턴 끝 토큰**(Qwen3 `<|im_end|>`). 손실 밖 = system·user 턴 전부, 틀 토큰(턴 머리·줄바꿈), 빈 생각 구간, 턴 끝 뒤 틀이 붙이는 줄바꿈, 묶음 채움(패딩). 다턴 기록의 앞 assistant 턴도 손실 대상(D2-0067 의 까닭 — 다턴 형식을 잃지 않게; 일반적 관행).
- **정본 = 표시 틀**: 공식 틀에 `{% generation %}…{% endgeneration %}` 를 응답 글·턴 끝 토큰 둘레에 넣은 사본(D2-0045 「SFT 템플릿은 `{% generation %}` 필수」 — 공식 Qwen3 틀에는 이 표시가 없다). 표시 틀은 **계약 상수 표 `TPL_MARKS_V1`**(도구 규칙 파일 — 열쇠 = 공식 틀 글의 sha256, 값 = 표시 틀 글; 모델 이름을 열쇠로 쓰지 않음)에 둔다. 받은 틀의 sha256 이 표에 없으면 `template_unmarked`(config 의 `sft.generation_template_required: true` 일 때 — false 는 판 1 에서 `param_value_not_implemented`; 회복 = 표에 표시 틀을 더하는 도구 판 올림). 표시 틀을 만드는 일은 구현 회차 S1(고정한 판 Qwen3-8B 틀 ㉠ 2026-11-21 캐시 `b968826…` 에서). 〔판 2〕 4B(`1cfa9a72…`)·14B(`40c06982…`) 지시 판의 틀은 8B 와 **바이트 같다** — `tokenizer_config.json` 의 `chat_template` sha256 `a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8` 셋 모두 ㉠ 2026-11-21 → 표 한 줄이 세 크기를 덮는다. 표시는 틀이 assistant 턴을 내는 **세 가지 모두**(빈 생각 구간을 붙이는 가지 · 붙이지 않는 가지 · 도구 호출 가지)에서 응답 글과 턴 끝 토큰 둘레에 넣는다(빈 생각 구간은 표시 밖). 참고: 기반 판 셋의 토크나이저에도 틀이 있으나(sha256 `87a2728c…` — 지시 판과 다름 ㉠) 기반 출발은 `chat_source` 의 틀을 쓰므로(§4.1) 표에 넣지 않는다. Qwen3-4B-Instruct-2507(생각 모드 없는 다른 틀 `64f85b19…` ㉠)은 짝이 아니라(D2-0598) 표에 없다.
- **이중 대조(독립 자 두 개)** — 기록마다: ① 표시 틀로 렌더한 글에서 표시를 지운 글 = 공식 틀 렌더 글(바이트 같음 — 표시가 글을 바꾸지 않음) ② 표시 구간에서 얻은 응답 **문자 구간** = **자리표 차분**(아래 — 공식 틀만 씀)으로 얻은 문자 구간. 어느 하나라도 어긋나면 `mask_mismatch`(기록 id 만 — 글 없음).
- 〔판 2 — 감사 TC2〕 **자리표 차분(② 의 자 — 공식 틀만, 표시 틀을 쓰지 않음)**: 공식 렌더 R = 기록 전체를 같은 틀·같은 인자(생각 끔 · `add_generation_prompt` 거짓)로 렌더한 글. assistant 턴 i 마다 그 턴의 응답 글만 자리표 Z_i(사용 영역 밖 표지 문자 U+E000 · 턴 번호 · U+E001 — 기록 글에 U+E000·U+E001 이 있으면 `input_invalid`)로 바꾼 기록을 **같은 틀·같은 인자로 전체 렌더**해 Z_i 의 위치 p_i 와 Z_i 뒤 글 F_i 를 얻는다. 조건: R 의 앞 p_i 글 = 자리표 렌더의 앞 p_i 글 · R 이 F_i 로 끝남 · 응답 구간 = R[p_i, len(R) − len(F_i)) · 그 바로 뒤 글이 턴 끝 토큰 글(Qwen3 `<|im_end|>`). 하나라도 어기면 `mask_mismatch`. 손실 토큰 = 오프셋 대응에서 응답 문자 구간과 한 글자라도 겹치는 토큰 + 그 뒤 턴 끝 토큰(**두 자가 함께 쓰는 한 함수** — 대조는 토큰화 전 문자 구간에서 하고, 같은 구간이면 같은 토큰). 구간 경계를 걸친 토큰 수 = measure `sft.tokens.boundary_straddle`(보고 — 응답이 줄바꿈으로 시작하면 머리 줄바꿈과 한 토큰으로 묶일 수 있음).
  - **판 1 의 ② 가 틀렸던 까닭**(㉠ 2026-11-21 — 캐시 판 `Qwen/Qwen3-8B@b968826…` 의 틀을 판 고정 jinja 샌드박스로 렌더, system·user·assistant·user·assistant 다섯 턴 기록): 판 1 의 ② 「턴마다 `add_generation_prompt` 렌더 길이로 자른 응답 구간」은 **마지막 사용자 질문 앞의 assistant 턴마다 반드시 어긋난다**. 그 틀은 마지막 사용자 질문 **뒤** assistant 턴에만 빈 생각 구간을 붙이고(`<|im_start|>assistant\n<think>\n\n</think>\n\n` + 응답) 앞 턴은 `<|im_start|>assistant\n` + 응답으로 렌더하는데, 생성 직전 머리(생각 끔)는 `<|im_start|>assistant\n<think>\n\n</think>\n\n` 이라 앞 턴 렌더의 접두가 아니다(마지막 턴은 접두 성립 — §4.2 검사는 맞음). 앞 턴까지만 자른 기록을 렌더해도 그 턴이 「마지막」이 되어 빈 생각 구간이 붙으므로 역시 어긋난다. 자리표 차분은 언제나 **기록 전체**를 렌더하므로 이 「마지막 질문」 분기에 흔들리지 않는다 — 앞 턴이 빈 생각 구간 없이 학습되는 것은 공식 틀이 다턴 추론에서 이전 턴을 렌더하는 꼴과 같다(학습 렌더 = 추론 렌더).
  - 같은 틀의 다른 꼴(설계 범위 — 대조가 렌더 결과 위에서 하므로 저절로 맞음): 마지막 턴 응답의 앞 줄바꿈은 틀이 지움(`lstrip`) — 손실 표적은 렌더된 글(기록 글과 다른 기록 수 = measure `sft.records.render_trimmed`, 보고) · 사용자 글이 `<tool_response>` 로 시작하고 끝나면 틀이 그 턴을 「질문」으로 세지 않음(빈 생각 구간 자리가 바뀜 — 자리표 차분과 §4.2 접두 검사가 그대로 판정).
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
- **학습률 일정**: 예열 `warmup_share`(전체 걸음 비 — 최소 걸음 계약 상수 10) 선형 상승 → 정점 `lr` → `decay`(`linear` | `cosine`)로 끝 걸음에 `floor_share × lr`. 값 = config 제안 `sft.training.schedule`(D2-0597 — Q2-226 확정: 예열 3% 뒤 선형 감쇠, 바닥 0). 일정 식은 run 마다 사후 검사 `sft.schedule_recompute` 가 다시 셈(trace 의 걸음별 lr).
- 〔판 3 — D2-0604 ⑤〕 **걸음별 학습률 식(정본)**: 걸음 s = 1…T, 예열 걸음 W = 0(`warmup_share` = 0) 또는 min(T, max(10, ⌈`warmup_share` × T⌉)). s ≤ W 이면 lr × s ÷ W(첫 걸음도 0 이 아님), 그 뒤 진행 p = (s − W) ÷ (T − W) 로 linear 는 lr − (lr − 바닥) × p, cosine 은 바닥 + (lr − 바닥) × ½(1 + cos πp) — 바닥 = `floor_share` × lr. **마지막 걸음 s = T 의 학습률은 정확히 바닥**이고, 지금 확정값(D2-0597 Q2-226 — 바닥 0)이면 **0** 이다: 그 걸음은 순전파·역전파·기울기 자르기를 하고 trace 줄(lr 0)·걸음 수 T·데이터 순서에 들지만 가중치를 바꾸지 않는다(AdamW 갱신 × 0 · 가중치 감쇠 0). 그 걸음의 기록 R 개는 학습에 기여하지 않는 셈이고(전체 걸음의 1/T — 버린 나머지와 같은 크기), 이를 피하려고 바닥을 끝 걸음 다음(T + 1)에 두는 꼴은 쓰지 않는다(설계 범위 — 흔한 「선형으로 0 까지」 일정과 같은 꼴, 사후 검사가 마지막 줄 lr = 바닥을 확인). C 의 조각(`train-part`)도 일정은 전체 T 하나라(§8.1) 마지막 조각(`train`)의 끝 걸음만 바닥이다.

### 6.2 LoRA(2×2 의 (2)(4) · C — D2-0590, 설계 §7.1b 를 옮김)

규칙은 cpt §15.24 ①②④⑤⑦⑨ 와 같고, 다른 점(입력 = 지시학습 기록 · 손실 = 응답 토큰만 · 걸음 = 기록 수)만 적는다.

1. **파라미터**: `training_method`(`full` | `lora`) · `lora{r, alpha, targets(all_linear | attention | qv), dropout}` | null · `training_method = lora` ⇔ `lora` 있음(아니면 `param_invalid`). 판 1 은 `all_linear`·dropout 0(〔판 2〕 사람 결정 D2-0597 — Q2-218 ② (나) 닫힘: 주의·MLP 모든 선형 층 · dropout 0)을 먼저 구현하고 나머지 대상은 `param_value_not_implemented` 로 둬도 된다.
2. **경로**: 동결 선형마다 ΔW = (alpha ÷ r) · B · A, A = 시드 kaiming 균등(시드는 `seed` 에서 데이터 순서와 다른 흐름으로 파생) · **B = 0**(첫 걸음 전 모델 = 출발 모델) · 학습 대상 A·B 만 · 동결 가중치 bf16, 어댑터 주 가중치·기울기·Adam fp32 · 손실 가림·틀·생각 끔·끝 토큰은 전체 학습과 같음(§4).
3. **걸음 크기**: 걸음당 기록 R = `sft.lora_arm.grad_accum`(이름은 그대로, 뜻 = 걸음당 기록 수 — 사전 파일럿 「배치 16」; 값이 null 이면 시작하지 않음 `param_value_missing`). 〔판 2〕 사람 결정 D2-0597(Q2-218 ① (나) 닫힘 — 「걸음 기본값」)로 **R = 16**(config 값 16) — 전체 지시학습의 R(`sft.training.records_per_step` 16 — Q2-226)과 같아 2×2 에서 업데이트 수가 갈래 사이 같다. 사전 파일럿의 묶음 길이로 걸음 토큰을 맞추는 길(설계 §7.1b ③ 끝)은 두지 않는다(그 길이를 모름). 학습률은 그대로.
4. **저장·내보내기**: 재개 상태 = 어댑터 + 어댑터 옵티마이저 + 난수 + 데이터 위치(출발 가중치는 저장하지 않고 입력 content_id 로 대조). `final` = **병합한 전체 가중치**(fp32 로 W + 배율·B·A → bf16) + `adapter/`(PEFT 꼴 `adapter_config.json`·`adapter_model.safetensors`) + `checkpoint.json.training`(§14). 하류(eval·rl·verdict)가 읽는 꼴 그대로 — C 의 강화학습 출발 = 이 병합 가중치(RL0 이 어댑터를 이을지는 그 회차).
5. **점검**: 첫 걸음 손실 = 출발 손실(B = 0) · 병합 동일성(어댑터 단 모델과 병합 가중치 모델의 같은 묶음 손실 상대 2e-3 안 — preflight ⑧) · 메모리 식 = cpt §15.24 ⑧ 의 LoRA 식(로짓·활성값은 `seq_len` 으로).
6. **멈춤 기준과의 관계**: C 의 경보(§8.1)는 방식과 무관 — 학습 중 채점은 어댑터를 단 현재 모델(cpt §15.24 ⑥ 과 같음).

## 7. 갈래 표 — 배선 자리(배선 회차 S5 가 단계로 풂, 지금 레시피는 고치지 않음)

모든 지시학습 단계는 `train` 하나로 돈다. 갈래 사이 차이는 **입력(어느 init·어느 혼합)과 config 덩이(어느 학습 설정)** 뿐이다 — 레시피 run 에는 리터럴 파라미터 자리가 없으므로(조건은 입력 존재로) 갈래마다 다른 값은 config 덩이로, 시드·몫 같은 단계별 값은 갈래 덩이의 잎으로 둔다.

| 갈래(표 행) | init | records | 방식 · 설정 덩이 | 그 밖 입력 | 시드 | 단계 수(어림) |
|---|---|---|---|---|---|---|
| **B0** 전체 — 기본 + 지시학습(사전학습 효과의 대조군) | 기본 모델 반입(`base_model.primary`) | S(mix sft — 연구 갈래 고정 자료) | 전체 · `sft.training` + `sft.epochs` | `chat_source`(짝 A0) · `preflight` · 파일럿 셋(§8.2) | 데이터 순서 시드 둘(`stop_rule.pilot_seeds`) | 파일럿 1 + 본 2 |
| 〔판 2 — 감사 TC7〕 **B0 전체 짧은**(2×2 의 비교 행 — 사전학습 효과를 같은 자료 양으로) | 〃 | S(시범 몫 — `sft.training.short_share` 0.10 · 2바퀴, D2-0597 Q2-227) | 전체 · `sft.training` | `chat_source` · `preflight` | 둘(2×2 의 CPT 시드와 같은 값) | 2 |
| **B0 LoRA 짧은**(〔판 2〕 사람 결정 D2-0597 — Q2-220 (가) 닫힘: B0 를 지시학습 방식별 둘) | 〃 | S(시범 몫 — 위와 같은 부분집합) | LoRA · `sft.lora_arm` | `chat_source` · `preflight`(LoRA 점검) | 둘 | 2 |
| **B1** — 기본 + CPT + 지시학습 | 본 CPT `final`(또는 `merged` — 사람이 고름, cpt §15.7) | S | 전체 · `sft.training` | `chat_source` · `preflight` · 파일럿 셋 | 둘(CPT 시드와 짝) | 파일럿 1 + 본 2 |
| 〔판 6 — D2-0662 ②〕 **B1 5% 파일럿 갱신량 비교 점**(보고 전용 — 본 run 의 파일럿 아님, §37.3) | B1 파일럿과 같음 | S × `sft.alarm.pilot_share` | 전체 · `sft.training` + `lr`·`records_per_step` 만 `sft.training.pilot_alt`(1e-5 · 64 — 제안 잎) | `chat_source` · `preflight`(걸음당 64 점검 — 따로) | B1 파일럿과 같음 | 1 + 점검 1 |
| 2×2 **(1)** 전체 CPT + 전체 SFT | 파일럿 전체 CPT `final`(시드 s) | S(시범 몫) | 전체 · `sft.training` | `chat_source` · `preflight` | CPT 시드와 짝 | 2 |
| 2×2 **(2)** LoRA CPT + LoRA SFT(R16-4 재현) | 파일럿 LoRA CPT `final`(시드 s) | S(시범 몫) | LoRA · `sft.lora_arm` | 〃 | 〃 | 2 |
| 2×2 **(3)** LoRA CPT + 전체 SFT | (2) 와 같은 CPT 산출 | S(시범 몫) | 전체 · `sft.training` | 〃 | 〃 | 2 |
| 2×2 **(4)** 전체 CPT + LoRA SFT | (1) 과 같은 CPT 산출 | S(시범 몫) | LoRA · `sft.lora_arm` | 〃 | 〃 | 2 |
| 학습 곡선(`experiments.arms.learning_curve`) | (1) 첫 시드 CPT 의 `points` 한 지점(`init_points` + `init_point_tokens`) — 0.25·0.5·0.75(1.0 은 (1) 자체) | S(시범 몫) | 전체 · `sft.training` | `chat_source` · `preflight` | 하나(첫 시드) | 3 |
| **C** 배포 후보 — 공식 지시 + 가벼운 지시학습 | `base_model.deploy_start`(null = 짝 A0) 반입 | S_C(mix 의 C 갈래 — `max_records` 30,000, MX-rw · 〔판 3 — D2-0603 ②〕 ~~도메인 안~~ 〔감사 TT11 — D2-0608 Q2-228 (나)〕 **전체 기준**(분모 = 지시학습 전체 건수) 경찰 몫 **0.80 이상** — S 의 0.60 과 다른 값, 집행은 mix(config 제안 `sft.mix.instruct_start_police_share_min` — 주석, 실키는 MX-rw)) | LoRA · `sft.instruct_start`(`adapter`·`epochs` 1, 걸음 R = §20 제안 `records_per_step` 16) | **`probe`**(eval `probe` — model = 같은 출발 · 조기 신호) · `preflight` · 〔판 2〕 조각 사이 이음 넷(§8.1) | 하나 | 〔판 2〕 학습률 탐침 점(1e-5·2e-5·5e-5 — D2-0597 Q2-221)마다 조각 넷(`train-part` 셋 + `train` 하나) + 지점 eval 셋 = 7 → 21 |

- **같은 S**: B0·B1·2×2 의 지시학습 자료는 같은 혼합 산출(`experiments.fixed_across_arms` 의 `sft_data`) — 시범 몫은 같은 seed 의 같은 부분집합(§5). 지시학습 시드는 그 CPT 시드와 짝(설계 §7.1a — 같은 순서 시드면 기록 순서도 같아 방식 비교가 짝 설계).
- 〔판 2 — 감사 TC7〕 **2×2 의 사전학습 효과는 짧은 B0 와 견준다**: (1)·(3) − B0 전체 짧은 · (2)·(4) − B0 LoRA 짧은 — 자료 양(시범 몫 10%)·바퀴·걸음·시드가 같아 차이가 사전학습에서만 난다. 본 크기 B0(S 전체)는 연구 갈래 B1 − B0 의 짝이고 2×2 와 견주지 않는다(자료 양이 섞임).
- 〔판 2 — 감사 TC11〕 **학습 곡선의 뜻**: 출발 지점이 2×2 의 (1)(전체 CPT · 되새김 0) 첫 시드라 보고되는 곡선은 「되새김 0 레시피」의 곡선이다. 사람 결정 D2-0597(Q2-222 (가))로 시범 망각이 허용 폭(5%p) 안이고 도메인 이득이 대리 순위와 같은 방향이면 0 이 본 레시피의 확인된 값이 되어 이 곡선이 곧 본 레시피의 곡선이고, 아니면 보고에 「되새김 0 조건의 곡선(본 레시피 아님)」을 붙인다(verdict VD). 견줌 짝 = B0 전체 짧은(같은 짧은 지시학습 — config `experiments.arm_changes.learning_curve`).
- **C 의 학습률 탐침**: run 하나 = 학습률 하나. 레시피는 config 목록을 펼치지 못하므로(run 이 정적) 배선 회차가 탐침 점마다 단계와 잎 하나씩(예: 매핑 꼴 `sft.instruct_start.lr_points: {lo, mid, hi}` — 이름은 배선 회차, 값의 정본은 `sft.instruct_start.lr_probe` — D2-0597 Q2-221) 둔다. 고르는 일은 사람(도메인 이득·망각 함께 — 설계 §7.2). 〔판 2〕 탐침 점마다 조각 사슬(§8.1)이 하나씩 — 단계 21 은 배선 회차 S5 가 이름 규칙으로 짓고 레시피 시험이 사슬(조각 i 의 `train_state`·`point` → 지점 eval → 조각 i+1)을 확인.
- **본 크기 단계는 `preflight@approved` 를 받게 배선**(레시피 시험이 확인 — cpt 「학습률 탐침 단계는 승인된 점검」과 같은 방식). 점검은 (자료, 모델 모양, 방식)마다 하나: 주 모델 기준 전체(S) · LoRA(S) · C(S_C · 지시 출발 · LoRA) 셋.
- 흐름: `sft_only`(B0) · `cpt_then_sft`(B1·2×2·학습 곡선) · `instruct_then_rl`(C) · `cpt_sft_rl`(B1 강화학습 — D2-0588 ①, 〔판 2〕 갈래 이름 `experiments.arms.cpt_then_sft_rl` — 배포 후보 고르기의 B1 쪽)의 `planned` 의 `sft` 가 이 단계들이 된다.

## 8. 멈춤 기준(D2-0579 [5])

### 8.1 공식 지시 출발(C) — 지점별 생성 채점 멈춤 기준(정식) · 학습 안 probe(조기 신호)

> 〔판 2 — 사람 결정 D2-0597, Q2-225 닫힘〕 판 1 은 이 멈춤 기준을 학습 안 채팅 틀 보기 우도로 바꿔 적었다(Q2-225 추천 (가)). 사람은 **D2-0579 [5] 대로 생성 채점이 정식 멈춤 기준, 학습 중 보기 우도 probe 는 조기 신호(보조)** 로 정했다 — 설계 §4.1 의 두 단계 흐름(지점마다 학습을 끊고 eval 이 생성 채점 → 다음 조각)으로 되돌린다. 아래가 그 명령 꼴이다.

**① 조각 사슬**(C run 하나 = 학습률 하나):

| 순서 | 단계 | 명령 · 입력 | 끝 지점 |
|---|---|---|---|
| 1 | 조각 1 | `train-part`(이음 없음) | 진행 몫 s₁ = `alarm_points[0]`(0.10) |
| 2 | 지점 평가 1 | eval `evaluate` — `point`(조각 1) 를 망각 감시 벤치 묶음으로 **생성 채점**(render-7 · 생각 끔 · 탐욕 1회 · `extract-2` · 분모 전체 — eval.md §27) | — |
| 3 | 조각 2 | `train-part` + 이음 넷(`resume` = 조각 1 `train_state` · `alarm_model` = 조각 1 `point` · `alarm_results` = 지점 평가 1 · `alarm_reference` = 출발 모델의 같은 묶음 같은 채점) — **시작 전 검사에서 s₁ 판정** | s₂(0.25) |
| 4·5 | 지점 평가 2 → 조각 3(s₂ 판정) | 위와 같음 | s₃(0.50) |
| 6·7 | 지점 평가 3 → 마지막 조각 `train`(s₃ 판정) + 이음 넷 | `train` | 1.0 — 산출 `final` |

- 조각 끝은 입력으로 정해진다(레시피에 리터럴 자리가 없으므로 — 조건은 입력 존재로): 이음이 없으면 첫 지점, 있으면 `resume` 의 `state.json.until_share` 다음 지점, 마지막 지점에서 받은 `train-part` 는 `param_invalid`(「마지막 경보 지점 뒤는 train 으로」). 일정(예열·감쇠)은 **전체 걸음 T 기준 하나** — 조각으로 끊어도 각 지점 가중치는 끊지 않은 학습의 같은 걸음 가중치와 같다(재개 동일성 §9 — 한 장 바이트 같음 · 여러 장 허용오차). 그래서 조각 사슬의 `final` 은 끊지 않은 학습과 같은 학습이다.
- 출발 모델의 같은 채점(`alarm_reference`) = A0 기준점 평가의 그 묶음(같은 모델 — 짝이면 기준점 단계 산출을 그대로 묶음, `deploy_start` 가 다른 모델이면 그 모델의 기준점 평가). 망각 감시 벤치 묶음 = cpt 경보와 같은 집합(cpt.md §15.8 — 벤치 이름은 코드에 두지 않고 배선이 묶음, 레시피 시험이 eval `probe` 의 `in_alarm_avg` 벤치와 같은 집합인지 확인).

**② 판정**(조각 2 이후의 시작 전 검사 `alarm.drop` — 정식 멈춤 기준):
- 지점 평균 = 받은 `alarm_results` 묶음(벤치마다 하나)의 **정확도 단순 평균**(분모 = 채점 대상 전체 — 추출 실패 = 오답), 출발 평균 = `alarm_reference` 의 같은 평균. 하락 = 출발 − 지점 > `drop_pp`(2.0) 이고 `ci_excludes_zero = true` 면 **문항 짝 bootstrap 95% 구간**(벤치 안 같은 `item_id` 끼리 짝 · 벤치별 재표집 · 반복 1,000 · seed 고정 — cpt §15.8 과 같은 계약 상수)이 0 을 덮지 않을 때 **경보**.
- **경보 때**: 이 조각은 시작하지 않는다(산출 없음 — 앞 조각의 `point`·`train_state` 는 그대로) → **`sft_forgetting_alarm`**(human · 2). 계속하려면 `sft.alarm.instruct_start.acknowledged_until_share: <그 몫>` 을 config.local.yaml 에 적고 같은 단계를 다시 — 그 몫까지는 판정하지 않음. 멈추려면 학습률 등을 바꿔 새로 돌림. 기계가 학습을 끝내거나 설정을 바꾸거나 다른 단계를 다시 돌리지 않는다(D2-0420 · D2-0048).
- 1.0 지점(`final`)은 판정하지 않고 보고만(config 목록에 없는 지점 — 끝난 모델의 망각은 eval 이 같은 생성 채점으로 재고 배포 후보 고르기 규칙 — A0 대비 5%p, 설계 §7.2a — 이 막음).

**③ 조기 신호 — 학습 안 probe(보조 · 보고만)**:
- 재료 = eval `probe` 산출(`forgetting_probe` — 출발 선언이 `from_tokenizer` 라 `render-3` 채팅 틀 보기 우도 ㉡ eval.md §30 ⑦). 조각마다 시작(첫 조각은 0 지점 — 점검 ⑨ 와 같은 조건으로 eval 기준 점수와 대조, 어긋나면 첫 걸음 전에 `preflight_check_failed`)과 끝 지점에서 채점(cpt §15.8 과 같은 계산). 벤치는 `part = forgetting_watch` · `in_alarm_avg = true`, `domain_watch`(개발 기출)는 보고만.
- 〔판 4 — S4 질문 2·3〕 **기준점** = probe 안 **eval 기준 점수**(`ref_logprobs` 로 고른 보기 — 모든 조각이 같은 기준, 조각 2 부터 init 을 다시 올리지 않음). 「cpt §15.8 과 같은 계산」은 하락·구간 식이 같다는 뜻이고, cpt 처럼 init 을 직접 채점한 값을 기준으로 쓰지 않는다. 대신 첫 조각의 걸음 0 에서 init 채점을 그 기준과 대조한다(점검 ⑨ 와 같은 함수 · 같은 세 조건 — §11 ⑨). **채점 지점**: 조각(`train-part`·이음 넷을 받은 `train`)은 그 조각의 시작·끝, **이음 없는 `train`**(사슬 대조 시험·끊지 않은 학습)은 0 · 받은 경보 지점들 · T(학습 곡선의 같은 값 — 조각 사슬의 시작·끝 값과 같은 걸음이면 같은 값).
- 〔판 4 — S4 질문 3〕 이음 없는 공식 지시 출발 `train` 은 `alarm_points` 를 받아도 정식 판정 없이 끝까지 간다(판정 재료인 지점 평가가 없으므로). **도구는 막지 않는다**(막으면 「조각 사슬 = 끊지 않은 학습」 대조 시험이 그 run 을 못 씀) — C 갈래 본 단계를 조각 사슬로만 배선하는지는 **배선 회차 S5 의 레시피 시험**이 확인한다(§19 S5 줄).
- **멈추지 않는다** — 값은 measure `sft.forgetting_probe` 와 `state.json` 에 싣고, 하락이 `drop_pp` 를 넘으면 logs 에 「조기 신호」 한 줄(사람이 지점 평가를 기다리지 않고 볼 수 있게). 다음 조각의 판정은 생성 채점으로만.
- **두 측정의 차**: 조각 i+1 은 지점 s_i 의 probe 하락(`state.json`)과 생성 채점 하락(`alarm_results`)을 함께 가지므로 measure `sft.alarm_check` 에 둘을 나란히 싣는다. 차가 `eval.validity.render_gap_pp`(10%p)를 넘는지의 표시는 보고(verdict VD — 「조기 신호 측정 불일치」), 이 도구는 판정에 쓰지 않음.

**④ 정체**(감사 TC3 — D2-0595 의 교훈: 실행 열쇠 밖 설정이 측정값을 바꾸지 않게): 경보 파라미터를 둘로 가름 — `alarm_points`(= `eval_points_share` — 조각 끝·지점 걸음을 정하므로 **실행 열쇠 안**) · `alarm_judge`(`drop_pp`·`ci_excludes_zero`·`acknowledged_until_share` — 판정·인정만이라 **cache_ignore**). 판정 결과(경보 여부·문턱·인정)는 **logs 에만**, measure 에는 입력에서 정해지는 측정값(지점 평균·출발 평균·하락·구간·probe 값)만 싣는다 — 같은 실행 열쇠면 measures 바이트가 같다.

### 8.2 기반 출발 본 학습 — 5% 파일럿 확인

- **파일럿 run** = 같은 단계 설정에 `records_share = sft.alarm.pilot_share`(0.05 — 〔S5 §35 ②〕 옛 자리 `sft.alarm.base_start_pilot.pilot_share`)만 바꾼 `train`(같은 lr·바퀴·걸음 — 자료만 5%, §5 표집). 산출 `final` 을 eval 이 개발 기출 804(eval.md §27.5 의 열린 개발 몫 두 묶음 ㉡)를 **생성 채점**(render-7·생각 끔·분모 전체)한다.
- **본 run 의 시작 전 검사**(입력 셋을 주면): `pilot_model`(파일럿 `final`)·`pilot_results`(그 모델의 개발 기출 생성 채점 묶음)·`reference_results`(A0 의 같은 묶음 같은 채점). precheck **`edges.pilot_same`**: 파일럿 `checkpoint.json.training` 의 `records`·`init`·`chat_source` content_id 가 이 run 과 같고, 파일럿 대조 열쇠(**`pilot_digest`** — 〔판 4〕 `params_digest` 의 재료(§12 — 학습을 정하는 파라미터)에서 `records_share`·**`seed`** 를 더 뺀 것)가 같음(〔판 2 — 감사 TC4〕 판 1 은 시드를 빼지 않아 둘째 시드 본 run 이 언제나 `pilot_mismatch` 였음 — 파일럿 하나가 시드 둘의 본 학습을 함께 확인한다. 파일럿의 5% 표집·기록 순서는 파일럿 시드의 것이고, 확인하는 것은 「이 레시피(자료·출발·학습 설정)가 A0 에 크게 못 미치지 않는가」라 시드에 달리지 않음) · `pilot_results` 의 `bundle.model_content_id` = 파일럿 content_id · **`edges.reference_is_pair`**: `reference_results` 의 모델 = 이 run 의 `chat_source`(짝 A0 의 반입 산출 — 같은 content_id) · 두 결과 묶음의 `eval_suite_content_id` 집합·`render.id = render-7`·생각 끔·`extract_ref`·`gen_config` 가 같음 · `dropped_items` 집합이 같음. 어긋나면 **`pilot_mismatch`**(input · 2).
- **판정**: 격차 = A0 정확도 − 파일럿 정확도(두 묶음 문항을 합친 점 추정 — 분모 = 채점 대상 전체)가 `exam_gap_pp`(5.0)를 **넘으면** `sft_pilot_gap`(human · 2 — 멈춤이 아니라 확인: 연구 갈래는 A0 를 넘는 게 목적이 아니라 B1 − B0 을 재는 것, 설계 §4.2). 계속하려면 config.local.yaml 에 `sft.alarm.base_start_pilot.acknowledged_pilot: <파일럿 content_id 의 16진 부분 앞 12자>`(〔판 4 — S4 질문 5〕 머리 `merkle:sha256:` 를 뺀 16진 — 오류 문구가 적을 값을 그대로 보여 줌 · 제안 키 — §20; 그 파일럿에만 묶인 인정이라 다른 파일럿으로 옮겨 가지 않음). 경보 키는 cache_ignore. 〔판 2 — 감사 TC3〕 measure 에는 측정값(파일럿·A0 정확도·격차)만 싣고 문턱(`exam_gap_pp`)·판정·인정은 logs 에만(같은 실행 열쇠면 measures 바이트가 같게 — D2-0595 의 교훈).
- **어느 단계가 확인을 받나**: 도구는 「본 학습인가」를 모른다 — **입력 셋이 있으면 확인**한다(조건은 입력 존재로). B0·B1 의 본 단계에 파일럿 셋을 묶는 것은 배선이고 레시피 시험이 확인한다(시범 짧은 지시학습·학습 곡선은 그 자체가 시범 규모라 묶지 않음).
- 같은 파일럿에서 respgen 의 분포 격차(`respgen.gap`)·추출 실패율·응답 길이를 함께 보고(설계 §4.2 끝 — eval·respgen 측정의 옮김, 보고 회차).
- 〔판 6 — D2-0662 ②〕 **갱신량 비교 점**: 같은 파일럿 설정에 학습률 1e-5·걸음당 64 만 바꾼 run 하나를 더 돌려(개발 기출 같은 채점) 갱신량(손실 토큰 합·걸음·학습률 합)과 결과를 한 줄로 견준다 — 파일럿 대조 열쇠가 달라 본 run 의 확인에는 쓰이지 않는 보고 전용 점(§37.3).

### 8.3 출발 전 기록 — 분포 격차(설계 §4.3)

`preflight` ③ 이 **출발 모델의 응답 손실**(고정 표본 2,000 기록 — `sha256("<seed>:gap:<id>")` 순 앞 — 손실 대상 토큰당 평균 음의 로그 우도)을 잰다. 〔판 6 — D2-0662 ③ N2〕 표본·보고를 **원천별**로(`gap-2` — 원천마다 200 이상 · 원천별 평균과 중앙 원천 대비 배율, 1.3 배 넘는 원천은 logs 에 재작성·감량 후보 표시 — §37.5). 멈춤 기준이 아니라 보고(v1 공식 지시 위 첫 걸음 1.59 · 재구성판 1.16 ㉡ 분석 §3.3 S3). 기반 출발은 틀 출처를 붙인 기반 모델의 같은 값(비교 자리).

## 9. 재개

- 약 `resume_every_steps`(config 제안 `sft.training.resume_every_steps` — cache_ignore) 걸음마다 모델(또는 어댑터)·옵티마이저·난수·데이터 위치(바퀴·걸음)를 `_partial/<열쇠>/state/` 에 쓰고 최근 둘만 둠(cpt §15.7 과 같은 자리·같은 완료 표지 `state/progress.json`). 같은 명령을 다시 돌리면 마지막 상태에서 이어 감(실행 열쇠가 같아야). 경보 멈춤 지점의 상태도 같은 자리.
- **재개 동일성**: 한 장 경로는 끊고 이은 학습의 가중치가 끊지 않은 학습과 바이트 같음 · 여러 장은 손실 곡선 허용오차(cpt §13.5). 같은 `num_gpus` 로만 이어 감.
- ~~학습 상태를 산출로 내지 않는다~~ → 〔판 2〕 **C 의 조각만** 학습 상태를 산출로 낸다 — `train-part` 의 `train_state`(sft_state — cpt `stable` 의 `train_state` 와 같은 꼴·같은 완료 표지, §14). 다음 조각은 `resume` 으로 받아 이어 감(precheck `edges.resume_same` — `state.json` 의 `records`·`init`·`chat_source` content_id · `params_digest`(~~실행 열쇠 파라미터 전부 — cache_ignore 만 뺌~~ 〔판 4 — S4 질문 1〕 **학습을 정하는 파라미터** — §12 의 정의) · `num_gpus` 가 이 run 과 같음, 어긋나면 `resume_mismatch`). 다른 갈래는 그대로 한 run(나눌 까닭이 없음).

## 10. 내보내기 — 체크포인트 꼴

`final`(checkpoint_native, `format = hf`) = `model/`(config.json·safetensors bf16·generation_config.json) + `tokenizer/` + `tokenizer-audit.json` + `checkpoint.json`. 사후 검사:

1. `checkpoint.files_present`·`checkpoint.meta_shape`·`checkpoint.tokenizer_line_matches`(타입 공통).
2. **`checkpoint.eos_preserved`**(타입 requires — 정의 types.toml `checkpoint_series`): `generation_config.json.eos_token_id` 목록 ⊇ 앞 체크포인트(init — 기반 출발이면 `chat_source` 도)의 목록. 공식 Qwen3-8B 지시 모델의 목록 `[151645, 151643]` ㉡ 설계 §6.2.
3. **`sft.turn_end_eos`**(도구 범위): 틀이 assistant 턴을 닫는 토큰(§4.3 의 손실 대상 마지막 토큰 — 렌더에서 다시 셈)이 끝 목록에 있음. 기반 출발이면 init 의 목록에 턴 끝이 없을 수 있어 따로 둠(설계 §6.2).
4. **`sft.config_tokens_unchanged`**: `model/config.json` 의 `eos_token_id`·`bos_token_id`·`pad_token_id`·`vocab_size` 가 init 과 같음(v1 저장이 생성 설정·모델 설정의 토큰 값을 토크나이저 값으로 덮어쓴 경고 ㉡ 분석 §3.5 의 자리).
5. **`sft.template_carried`**: `tokenizer/` 파일 바이트 = 틀 출처(§4.1)의 `tokenizer/` · `checkpoint.json.declaration.chat_template = from_tokenizer` · `thinking` = 틀 출처 선언 · 나머지 선언 칸(`arch`·`released`·`license`)과 `bos` = init 것 그대로.
6. LoRA: 〔판 4 — S3 질문 1·cpt C-lora 질문 ①〕 타입 사전 이름 **`checkpoint.lora_merged`**·**`checkpoint.lora_adapter_shape`**(`checkpoint_native`·`checkpoint_series` 의 requires — 뜻의 정본은 types.toml 주석, cpt 와 같은 이름). 지금 구현은 도구 범위 `sft.lora_merged`·`sft.lora_adapter_shape` — 이름 옮김은 cpt 와 한 커밋(§30 회차 LN). 받은 `lora` 파라미터와 `training` 칸의 대조(파라미터 함수)는 도구 범위 **`sft.lora_meta`** 로 남김. **방어선**: 가중치 대조는 이 사후 검사(~~표본 층 셋을~~ 〔§34 — 감사 TT4〕 **대상 층 전부를** init + 배율 · B · A 로 다시 셈 + **대상 밖 텐서 = init 바이트**)이고, 점검 ⑧ 은 손실 경로 대조다(§11).
7. `checkpoint.json` = checkpoint_native 꼴(`init.mode = continued` · `init.from_content_id` = init · `step` · `tokens_seen` = 학습한 토큰(채움 제외 · 프롬프트 포함) 합) + `training`(§14).

## 11. 출발 전 점검 `preflight`

대상 장비에서 본 학습과 **같은 파라미터**로 `PREFLIGHT_STEPS_V1 = max(20, ⌈T ÷ 50⌉)` 걸음을 실제로 학습하고(가중치는 산출하지 않음) 아래를 재서 `report`(sft_preflight)를 낸다. 하나라도 실패하면 산출 없이 **`preflight_check_failed`**(human · 2 — 회복은 점검 번호별). 「보고」 항목은 산출을 막지 않는다. 사람이 `pmodel decide` 로 승인해야 본 크기 단계가 읽는다(§7). 〔판 4 — S2 질문 4〕 ① 의 재료(혼합 전수 틀 점검)는 **시작 전 검사**(`records.*`·`template.*` — §13)가 먼저 돌아, 어긋나면 그 검사의 더 구체적인 오류(`input_invalid`·`template_not_prefix`·`mask_mismatch`·`records_too_long`)로 산출 없이 멈춘다. 그래서 산출된 점검표의 ① 은 늘 pass 이고 ① 때문에 `preflight_check_failed` 가 나는 일은 없다(멈추는 자리와 오류 이름만 다르고 「산출 없음」은 같음).

| # | 점검 | 통과 조건 |
|---|---|---|
| ① | 틀 자기 점검 — 혼합 **전수**: §4.2 접두 일치 · §4.3 이중 대조 · 생각 표지 없음 · 손실 토큰 > 0 · 길이 초과 몫 | 모두 0 건 · 초과 몫 ≤ 0.5% |
| ② | 첫 걸음 손실 = init(+ 틀 출처)의 같은 묶음 손실(HF 기준 순전파) — LoRA 는 B = 0 이라 같은 값 | 상대 2e-3(bf16) |
| ③ | 출발 모델 응답 손실(분포 격차 — §8.3) · 〔판 6〕 원천별(`gap-2` — §37.5) | 보고(배율 표시는 logs — `gap_flag_ratio`) |
| ④ | 묶음 동일성 — 이어 붙인 시퀀스의 손실 = 기록을 따로 계산한 손실의 합(경계 주의 차단 증명) | 상대 2e-3 |
| ⑤ | 저장 → 재개 → 같은 손실(§9) | 한 장 바이트 같음 · 여러 장 허용오차 |
| ⑥ | 내보내기 꼴 — 작업 폴더에 내보낸 시험 체크포인트가 §10 검사 1~6 을 지남 + 그 토크나이저로 고정 시험 문항 하나를 eval `render-7` 규칙으로 렌더한 프롬프트 = 학습 렌더의 손실 밖 접두 | 모두 통과 |
| ⑦ | 장당 최대 메모리 · tok/s · MFU(전체 6P · LoRA 4P + 6P_a 근사 — cpt §15.24 ⑧) · 디스크 | 메모리는 식과 ±30% · MFU 는 보고(낮으면 「원인 확인 필요」 표시 — 작은 R 에 장이 많을 때 통신이 이김, §18). 〔판 4 — S2 질문 1〕 문턱 = 파라미터 `mfu_report_below`(config **`cpt.training.preflight.mfu_report_below`** 를 그대로 — 같은 장비·같은 엔진이라 사람 값 하나 · preflight 만 · cache_ignore · 없으면 표시 없음). 표시는 `logs/preflight_flags.json` 과 끝 화면 한 줄에만, `report.json`·measure 에는 MFU 값만(문턱이 산출 바이트를 바꾸지 않음 — cpt 는 문턱이 점검 덩이 안(정체 안)이고 표시를 점검표에 실음, 끝난 cpt 점검 정체를 지키려 그대로 둠) |
| ⑧ | LoRA 만 — 병합 동일성(cpt §15.24 ⑦ ⑨). 〔판 4 — S3 질문 4〕 **손실 경로 대조**다: 덜 배운 어댑터에서는 배율을 빠뜨린 병합도 2e-3 안에 들 수 있다(㉠ §28.3 — 6.5e-4). 가중치 대조는 ⑥ 이 지나는 §10 6 의 `checkpoint.lora_merged`(~~표본 층~~ 〔§34〕 대상 층 전부 다시 셈 + 대상 밖 텐서 = init) | 상대 2e-3 |
| ⑨ | `probe` 를 받으면 — init 채점 = probe 안 eval 기준 점수(cpt §15.9 ⑤b 와 같은 조건: 문항 판정 일치율 ≥ 0.99 · 경보 평균 차 ≤ 0.2%p · eval 배치 구성을 따름). 〔판 4 — S2 질문 5·7〕 cpt §15.25 (가) 와 같은 함수 — 일치율은 **부분마다**, 셋째 조건 **개발 기출(`domain_watch`) 정확도 차 ≤ 0.2%p**(그 부분이 있을 때). 경보 평균에 드는 벤치가 없는 probe 는 시작 전에 거부하므로(§13) 「일치율만으로 통과」는 생기지 않음 〔2026-11-28 PT5-fix — cpt §15.38 이 이김〕 같은 공용 함수라 **두 겹**을 그대로 따름: (ⅰ) init 을 `probe.json.batch` 가 적은 자료형(지금 float32 — eval 이 기준 점수를 잰 꼴)으로 따로 채점해 위 조건(값 그대로) · (ⅱ) 학습 경로 채점(bf16 몸통 · 머리 fp32 — 걸음 0 기준점과 같은 채점)은 부분별 일치율 ≥ 0.90 · 기준 1·2 위 간격 ≥ 1.0 nat 인 줄의 뒤집힘 ≤ max(1 줄, 0.1%), 평균 차는 보고만. 학습 run 은 받은 점검이 같은 probe 로 (ⅰ) 을 통과했으면 (ⅰ) 을 건너뜀. bf16 채점에 옛 조건을 걸면 Gemma 에서 닿지 않음(cpt §15.37) | 위 조건 |

- **학습 계획**(같은 산출 `plan.json` — 〔판 5 — §34 ②〕 재개 저장 간격·저장 수·예상 장비 시간·⑦ 디스크 어림은 실행 열쇠 밖 `resume_every_steps` 에 기대므로 plan.json·measure 가 아니라 `logs/plan_device_time.json`): 쓰는 기록 N′ · 걸음 T · 예열·감쇠 걸음 · 경보 지점 걸음 · 재개 저장 간격 · 예상 장비 시간(= 전체 학습 토큰 ÷ 실측 tok/s × (1 + 실측 평가·저장 몫)) · 기록 토큰 분포(p50·p90·max)·응답 토큰 몫·묶음 채움률.
- 〔판 4 — S2 질문 2〕 **`probe` 는 공식 지시 출발에서만 받는다**(`preflight`·`train`·`train-part` 모두). eval 이 기반 모델로 낸 probe 는 기반 토크나이저 줄·`render-1` 이라 산출 줄(틀 출처 — 지시 판)과 늘 달라 `edges.probe_same` 이 성립하지 않는다. 기반 출발이 probe 를 받으면 `input_invalid`(`inputs.probe_for_instruct_start` — 공식 지시 출발이면 필수 · 그 밖이면 거부). 기반 출발의 일반 능력 확인은 파일럿(§8.2)이 맡는다.
- **`edges.preflight_same`**(train 이 `preflight` 를 받으면): 점검의 `records` content_id · init 의 `model/config.json` sha256(모델 모양 — CPT 산출끼리 같으면 같은 점검을 씀) · `tokenizer_line`(틀 출처 포함) · 대조 칸 `seq_len`·`records_per_step`·`num_gpus`·`training_method`·`lora`·`fused_loss`·`activation_checkpointing`·`dtype` 이 같음. **일정 칸(`lr`·`warmup_share`·`decay`·`epochs`·`records_share`)은 대조하지 않는다**(점검이 증명하는 것은 일정 꼴에 달리지 않음 — cpt §15.2 와 같은 까닭; 일정은 run 마다 `sft.schedule_recompute`). 다르면 `preflight_mismatch`.

## 12. 파라미터(계약 판 1 — 생성기가 tool.toml `[parameters]` 로 옮김, 구현 회차 S1)

| 이름 | 꼴 | 출처(config — 배선) | 정체 |
|---|---|---|---|
| `training_method` | `full` \| `lora` | 전체 run `base_model.training_method` · LoRA run `sft.lora_arm.training_method`·`sft.instruct_start.training_method` | 안 |
| `lora` | `{r ≥ 1, alpha > 0, targets, dropout ∈ [0,1)}` \| null | `sft.lora_arm.adapter` · `sft.instruct_start.adapter` | 안 |
| `lr` | float > 0 | 전체 `sft.training.lr`(제안 — 값은 D2-0597 Q2-226 확정) · LoRA `sft.lora_arm.lr` · C 탐침 점 잎(배선) | 안 |
| `epochs` | int ≥ 1 | 전체 `sft.epochs` · LoRA `sft.lora_arm.epochs` · C `sft.instruct_start.epochs` | 안 |
| `records_per_step` | int ≥ 1, G 의 배수 \| null(null 이면 `param_value_missing`) | 전체 `sft.training.records_per_step`(제안 — 값은 D2-0597 Q2-226 확정) · LoRA `sft.lora_arm.grad_accum` · C `sft.instruct_start.records_per_step`(제안) | 안 |
| `schedule` | `{warmup_share ∈ [0, 0.5), decay: linear \| cosine, floor_share ∈ [0,1)}` | `sft.training.schedule`(제안 — 값은 D2-0597 Q2-226 확정 · LoRA·C 도 같은 덩이를 읽음) | 안 |
| `seq_len` | int | `sft.training.seq_len`(제안 8,192) | 안 |
| `seed` | int | 갈래 덩이의 시드 잎(배선 — CPT 시드와 짝) | 안 |
| `records_share` | float ∈ (0, 1] · 기본 1.0 | 파일럿 `sft.alarm.pilot_share`(〔S5 §35 ②〕 옛 자리 `sft.alarm.base_start_pilot.pilot_share`) · 시범 `sft.training.short_share`(제안 — 값은 D2-0597 Q2-227 확정) | 안(1.0 이면 칸 없음) |
| `init_point_tokens` | int \| null | 학습 곡선 지점(배선 — cpt `points` 의 tokens_seen) | 안 |
| `generation_template_required` | bool | `sft.generation_template_required`(D2-0045) | 안 |
| `num_gpus`·`gpu_memory_gb`·~~`train_memory_headroom_share`~~ 〔판 3〕 **`headroom_share`** | — | `compute.*`(cpt §14 와 같은 배선 — `headroom_share` ← `compute.train_memory_headroom_share`, cpt 와 같은 파라미터 이름 · S1 구현 §26.2 11) | `num_gpus` 안 · ~~`gpu_memory_gb` 안~~ 〔R-M1 — §40〕 `gpu_memory_gb` cache_ignore · `headroom_share` cache_ignore(사전 메모리 검사에만 — 산출 바이트 불변, cpt 와 같은 규칙) |
| `gpu_peak_tflops` | float | `compute.gpu_peak_bf16_tflops` | ~~cache_ignore(보고용 — preflight 만)~~ 〔판 5 — §34 ② 감사 TT3〕 **실행 열쇠 안**(preflight 만 · 기본 null 이면 params 해시에서 빠짐 — 점검 ⑦ MFU 측정값이 이 값에 기댐, cpt 와 같은 규칙) |
| `mfu_report_below` 〔판 4 — S2 질문 1, 구현 S4b〕 | float ∈ [0, 1] \| null(기본 null — 표시 없음 · 정체에서 빠짐) | `cpt.training.preflight.mfu_report_below`(cpt 와 같은 잎 — sft 키를 따로 두지 않음) | cache_ignore(preflight 만 — 다른 명령이 받으면 `param_invalid` · 표시는 logs 에만, §11 ⑦) |
| `memory` | `{activation_checkpointing, fused_loss}` | `sft.training.memory`(제안) | 안 |
| `resume_every_steps` | int | `sft.training.resume_every_steps`(제안) | cache_ignore |
| `alarm_points` 〔판 2〕 | float[] — 오름차순·(0,1) 안(C 만 — 다른 갈래가 받으면 무시하지 않고 `param_invalid`) | `sft.alarm.eval_points_share`(〔S5 §35 ②〕 옛 자리 `sft.alarm.instruct_start.eval_points_share`) | **안**(조각 끝·지점 걸음을 정함 — 감사 TC3) |
| `alarm_judge` 〔판 2〕 | `{drop_pp, ci_excludes_zero, acknowledged_until_share}` | 덩이 `sft.alarm.instruct_start` 통째(〔S5 §35 ②〕 세 칸만 — 레시피는 덩이 하나를 파라미터 하나로 실음) | cache_ignore(판정·인정만 — 결과는 logs) |
| `pilot_gate` | `{exam_gap_pp, acknowledged_pilot}` | 덩이 `sft.alarm.base_start_pilot` 통째(`exam_gap_pp`·`acknowledged_pilot` — 〔S5 §35 ②〕 실키, 파일럿 몫은 덩이 밖 `sft.alarm.pilot_share`) | cache_ignore(판정·인정만 — 〔판 2〕 문턱은 measure 에 싣지 않음) |
| `sample` | 표본 실행(`--limit` — 기록 앞 N 개 · 걸음 상한) 〔판 3 — S1 §26.2 7·11〕 `limit` = **걸음 상한**: 일정·예열·바닥은 전체 T 로 셈하고 앞 `limit` 걸음만 학습(같은 학습의 앞부분 — 표본 산출의 trace 는 전체 run trace 의 앞 줄과 같음) | spine | 표본 판 · `params_digest`·`pilot_digest` 에서 뺌 |

- 〔판 2〕 판 1 의 `alarm` 한 덩이(전체 cache_ignore)는 위 둘로 갈랐다 — 지점 목록은 산출(조각 끝·measure 의 지점 걸음)을 정하므로 정체 안이어야 한다(감사 TC3). 대조 열쇠 둘: `params_digest`(이음 대조) · `pilot_digest`(`records_share`·`seed` 를 더 뺌 — 파일럿 대조, §8.2). 〔판 4 — S4 질문 1〕 **`params_digest` 의 재료 = 학습을 정하는 파라미터** — 실행 열쇠 파라미터에서 ⓐ cache_ignore ⓑ 표본(`sample`) ⓒ **제어·이음 입력**(`preflight`·`probe`·이음 넷 `resume`·`alarm_model`·`alarm_results`·`alarm_reference`·파일럿 셋 `pilot_model`·`pilot_results`·`reference_results`)을 뺀 것. 판 2 문안 「실행 열쇠 파라미터 전부(cache_ignore 만 뺌)」를 글자 그대로 두면 둘째 조각부터 `resume` 을 받아 앞뒤 조각의 열쇠가 늘 달라 `edges.resume_same` 이 성립하지 않고, 파일럿과 본 run 도 제어 입력이 달라 `edges.pilot_same` 이 성립하지 않는다(S4 구현 §29.2 2 그대로). 뺀 입력은 각자의 대조(`edges.*`)가 따로 보고, 실행 열쇠(derivation_key)에는 그대로 든다. 입력 산출 `records`·`init`(또는 `init_points`)·`chat_source` 는 대조 열쇠 밖에서 content_id 로 따로 대조한다(§9·§8.2).
- 모델 이름·등록부 항목은 파라미터가 아니다(D2-0593 — 후보를 바꿔도 끝난 sft run 의 열쇠가 그대로; 모델은 입력 산출의 content_id 로 열쇠에 듦).
- 같은 뜻 두 표현 금지: `sft.lora_arm.grad_accum`(뜻 = 걸음당 기록 수)을 새 이름으로 옮기지 않는다 — 이름과 뜻이 갈린 사실을 이 표와 config 주석에 적음.

## 13. 시작 전 검사(precheck — 전수)

| 묶음 | 검사 | 실패 |
|---|---|---|
| 입력 | `inputs.types`(역할 타입·개수 — §3) · `inputs.init_one_of`(init ⊕ init_points) · `init.point_listed`(`init_point_tokens` ∈ series.json) · `inputs.pilot_triplet`(파일럿 셋은 셋 다 또는 없음) | `input_invalid` |
| 입력 보증 | `inputs.records_requires` — mix manifest 의 사후 검사 결과에 `mixed_training_jsonl` requires(`split.no_registered_units`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`·`record.lineage`·`gen.no_held_out`·`mix.shares_recount` — mix.md §19.8)가 모두 통과로 있음 · `mix.shares` 가 모두 ok — 〔판 3 — S1 §26.2 6〕 **판정법**: manifest 에는 사후 검사 결과 목록이 없다(사후 검사가 모두 통과해야만 manifest 를 씀 — D2-0048). 그래서 「`records` 의 생산 도구 = mix(그 requires 일곱을 `[[produces]]` postcheck 로 선언한 도구 — tool.toml 대조)이고 measure `mix.shares` 의 모든 몫이 ok」로 확인한다(manifest 가 있다는 것 = 그 사후 검사 통과) | `input_invalid` |
| 기록 | `records.roles`(〔판 3〕 messages 의 칸은 role·content 만 — `reasoning_content`·`tool_calls` 같은 칸은 렌더를 바꾸므로 거부) · `records.no_think` · 〔판 3 — S1 §26.2 13〕 **`records.no_special_tokens`**(기록 글(모든 턴)에 틀 출처 토크나이저의 특수 토큰 글 — special 추가 토큰 `<\|im_end\|>`·`<\|im_start\|>`·`<\|endoftext\|>` … — 이 있으면 `input_invalid`: 글자 그대로 두면 진짜 특수 토큰으로 토큰화돼 응답 중간 턴 끝을 손실로 가르치거나 사용자 글이 턴을 주입함 — 가림 대조는 문자 구간 위라 이 길을 못 봄. 생각 표지는 `records.no_think`, 비특수 추가 토큰 `<tool_response>` 는 틀이 따로 다룸 §4.3) · `records.response_nonempty` · `records.too_long_share`(§5) · `template.prefix_consistent` · `template.mask_agrees`(§4.3 — preflight ① 과 같은 함수, train 도 시작 전에 전수로 다시 돎: 승인 뒤 틀이 바뀌는 길을 막음) | `input_invalid` · `records_too_long` · `template_not_prefix` · `mask_mismatch` |
| 틀 | `template.marked_known`(`TPL_MARKS_V1`) · `template.thinking_off_supported` · 〔판 3 — S1 §26.2 5〕 **`template.turn_end_eos`**(틀 출처 `model/generation_config.json` 끝 목록에 턴 끝 토큰이 없으면 시작 전에 `input_invalid` — 사후 검사 `sft.turn_end_eos` 와 같은 조건을 긴 학습 뒤가 아니라 앞에서) · `edges.chat_source_required` · `edges.chat_source_vocab`(〔판 3〕 포함 검사 §4.1) | `template_unmarked` · `param_value_not_implemented` · `input_invalid` · `chat_source_required` · `chat_source_mismatch` |
| 체크포인트 | `init.shape`(checkpoint 타입 checks + `checkpoint.tokenizer_line_matches`) · `init.declaration_present`(선언 칸 — 없으면 기반 출발로 봄) | `input_invalid` · `model_declaration_missing` |
| 경보 — 조기 신호 | `inputs.probe_for_instruct_start`(init 선언 `from_tokenizer` 이고 `init.mode = pretrained` 면 `probe` 필수 · 〔판 4 — S2 질문 2〕 그 밖(기반 출발·학습 곡선 출발)이 `probe` 를 받으면 `input_invalid` — §11) · `edges.probe_same`(probe.json `init` = init content_id · `tokenizer_line` = 산출 줄 · `render` = init 선언에 맞는 렌더 · 토큰 id < 어휘 — cpt 의 `probe.tokenizer_line_matches` 와 같은 식 · 〔판 4 — S2 질문 7, 구현 S4b〕 경보 평균에 드는 벤치(`part = forgetting_watch` · `in_alarm_avg = true`)가 하나 이상 — cpt §15.25 (차) 와 같은 짜임) · `params.alarm_shares`(오름차순·(0,1) 안) | `probe_required` · `input_invalid` · `param_invalid` |
| 〔판 2〕 경보 — 정식(조각 사이) | `inputs.alarm_quad`(이음 넷은 함께 · `train-part` 는 지시 출발만 · 마지막 지점 뒤 `train-part` 거부) · **`edges.resume_same`**(§9) · **`edges.alarm_same`**: `alarm_model` 의 `checkpoint.json.training.segment_key` = `state.json.segment_key`(같은 조각이 쓴 열쇠 — 조각의 `params_digest`·`until_share`·입력 content_id 들의 sha256) 이고 `step` 같음 · `alarm_results` 마다 `bundle.model_content_id` = `alarm_model` content_id · `alarm_reference` 마다 모델 = `init` content_id · 두 쪽 `eval_suite_content_id` 집합 같음 · `render.id = render-7`·생각 끔·`extract_ref`·`gen_config` 같음 · `dropped_items` 집합 같음 · 〔판 4 — S4 질문 6〕 두 쪽에 짝지을 문항(같은 `item_id`)이 하나 이상(없으면 판정 불가 — `alarm_mismatch`; 같은 묶음이면 `dropped_items` 대조가 먼저 잡고, eval 쪽 결함이면 여기로 옴) · **`alarm.drop`**(§8.1 ② — 판정, 인정 몫까지는 건너뜀) | `input_invalid` · `param_invalid` · `resume_mismatch` · `alarm_mismatch` · `sft_forgetting_alarm` |
| 파일럿 | `edges.pilot_same` · `edges.reference_is_pair` · `pilot.gap`(§8.2) | `pilot_mismatch` · `sft_pilot_gap` |
| 점검 | `edges.preflight_same`(§11) | `preflight_mismatch` |
| 파라미터 | `params.values`(lr·epochs·share 범위 · `records_per_step` null 아님·G 의 배수) · `params.lora_fit`(cpt §15.24 ⑨ 와 같음) · `params.schedule` | `param_invalid` · `param_value_missing` · `param_value_not_implemented` |
| 환경 | `env.gpu`(장 수) · `env.memory_fit`(cpt §13.4 식 — 전체/LoRA, `seq_len`) · `env.disk_free`(내보내기 + 재개 둘 × 1.2) | `gpu_unavailable` · `memory_insufficient` · `disk_insufficient` |
| 권리·철회·출력 | spine 공통(입력 철회 표시 · 출력 자리 · `params.outdated`) | 공통 |

## 14. 사후 검사 · 타입(types.toml 제안 — 구현 회차가 시험과 한 커밋; record 문자열·checks 는 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

- **`final` = 기존 `checkpoint_native`**(새 타입 없음 — eval `model_native`·rl·verdict 가 지금 꼴 그대로 받음). `checkpoint.json` 선택 칸 **`training`** 을 넓힘(cpt C-lora 가 `{method, lora, scale, adapter_sha256}` 로 더하는 칸과 같은 자리): sft 는 `{kind: "sft", method, lora?, scale?, adapter_sha256?, records, records_share, chat_source, template{official_sha256, marks_ref}, params_digest, pilot_digest, segment_key?, until_share?}`(content_id 들 · 〔판 2〕 `params_digest` = ~~실행 열쇠 파라미터 전부(cache_ignore 만 뺌)~~ 〔판 4〕 학습을 정하는 파라미터(§12)의 sha256 16진 — 이음 대조 · `pilot_digest` = 거기서 `records_share`·`seed` 를 더 뺀 것 — §8.2 의 파일럿 대조 · `segment_key`·`until_share` = `train-part` 의 `point` 만 — §8.1). 선택 폴더 `adapter/`. 칸이 없는 옛 산출은 그대로 통과(`checkpoint.meta_shape` 의 선택 키 규칙). 〔판 4 — S3 질문 2·cpt C-lora 질문 ②〕 **`training` 은 두 꼴을 그대로 둔다**: sft 꼴(위 — `kind: "sft"` · 배율 `scale` 이 `lora` 밖 · 전체 학습도 칸이 있음 `method: full`)과 cpt 꼴(`{method, lora{r, alpha, targets, dropout, scale}, adapter_sha256}` + 병합 평균 `merged_from_adapters` — `kind` 없음 · 전체 학습은 칸 자체가 없음). 끝난 산출 꼴을 바꾸지 않고 지금 `training` 을 읽는 하류가 없어서다. 대신 **하류가 읽어도 되는 공통 칸**을 정한다(types.toml `checkpoint_hf` 주석이 정본): `training` 없음 또는 `method = full` → 전체 학습(`adapter/` 없음) · `method = lora` → `lora{r, alpha, targets, dropout}`·`adapter_sha256`(병합 평균이면 null) · **배율은 칸을 읽지 않고 `alpha ÷ r` 로 다시 셈**(자리가 두 꼴에서 다름). `kind`·`scale`·`merged_from_adapters` 와 도구 고유 칸(`records`·`params_digest`·`segment_key` …)은 생산자 고유 — 타입 검사(`checkpoint.lora_merged`·`checkpoint.lora_adapter_shape`)도 공통 칸만 읽는다. 새 학습 도구가 `training` 을 쓰면 sft 꼴(`kind` 칸)을 따른다. 〔판 2 — 감사 TC13〕 LoRA 산출은 이 꼴(병합 가중치 + `adapter/`)이고 types.toml 의 자리표시 `checkpoint_lora`(convert_to checkpoint_hf)는 쓰지 않는다 — S1 이 types.toml 을 고칠 때 그 항목에 「쓰지 않음(LoRA 산출 = checkpoint_native + adapter/ — sft.md §6.2·cpt.md §15.24 ⑤)」 주석을 같은 커밋에(이 회차는 types.toml 을 고치지 않음 — spine 자료 파일).
- **`sft_trace`(새 · 뿌리)**: files `trace.jsonl`·`data_order.json`. 줄 = `{step, epoch, records, tokens, loss_tokens, loss, lr, grad_norm, clipped}`(〔판 3 — D2-0604 ②〕 판 2 의 `step_seconds` 칸은 뺌 — 실행마다 달라 trace 바이트 결정성·끊고 이은 학습의 바이트 같음을 깸. 걸음 시간은 **`logs/step_seconds.json`**(산출 밖 — D2-0576 ② 와 같은 규칙), 중앙값만 measure `sft.throughput.step_seconds_p50`) · `data_order.json` = `{seed, order_rule: "sft-order-1", records_used, records_share, epochs, records_per_step, steps, dropped_tail[], too_long, epoch_order_sha256[]}`. checks `trace.sft_shape`(걸음 1 부터 빈틈없이 · loss 유한 · 줄마다 records = R) · `trace.sft_order`(steps = epochs × ⌊records_used ÷ R⌋ · 마지막 줄 step = steps(`train`) 또는 round(`until_share` × steps)(〔판 2〕 `train-part` — `data_order.json` 에 `until_share` 칸, 이어 간 조각의 trace 는 앞 조각 줄을 이어 실음)). requires 없음. (`train_trace` 를 다시 쓰지 않는 까닭: 그 타입의 `sequences = step × 스텝당 시퀀스 수` 검사는 걸음이 시퀀스 수로 고정된 사전학습 꼴이라 기록 걸음과 맞지 않음.)
- 〔판 2〕 **`sft_state`(새 · 뿌리)**: files `state.json`·`state/`(cpt `train_state` 와 같은 자리 꼴 — 모델(또는 어댑터)·옵티마이저·난수·데이터 위치, 완료 표지 `state/progress.json`). `state.json = {records, init, chat_source, params_digest, segment_key, until_share, step, steps, num_gpus, format, probe{share, avg, drop_pp, by_bench}}`(probe 칸 = 그 지점의 조기 신호 값 — 다음 조각의 `sft.alarm_check` 가 나란히 싣는 재료). check `state.sft_shape`(키 · `until_share` ∈ (0,1) · step = round(until_share × steps) · progress.json step 같음). requires 없음(이음 대조는 소비자 `edges.resume_same`·`edges.alarm_same`). `train_state` 를 다시 쓰지 않는 까닭: 그 타입의 `phase_at_end`·토큰 걸음 칸은 사전학습 일정 꼴.
- **`sft_preflight`(새 · 뿌리)**: files `report.json`·`plan.json` — `cpt_preflight` 와 같은 꼴(`checks{<번호>: pass | report}` · fail 값 없음 · `measures` · `inputs{records, init, chat_source}` · `params_digest` · `equipment{…}`). check `preflight.shape`. requires 없음(대조는 소비자 `edges.preflight_same`).
- 〔판 5 — 감사 TT7〕 **산출 정체와 소스 지문**: 실행 열쇠(derivation_key)에 도구 소스 지문(`tools/sft/src` 트리 — 공용 엔진 사본 `_vendor/` 포함)이 든다. 그 열쇠가 trace 의 `sig`·학습 상태 `state/progress.json` 의 `sig` 로 산출 안에 들어가고 `resolved_config.yaml` 도 산출 파일이므로, **소스를 한 글자라도 고치면 모든 sft 산출의 content_id 가 바뀐다**(이음 입력을 받는 다음 조각·그 지점 평가가 모두 낡음 — §9 재개·§8.1 조각 사슬). 운용(cpt 와 같음): **첫 GPU sft run 뒤** 소스를 고치는 회차는 ① 고치기 전·뒤 소스로 같은 fixture 의 골든을 떠 학습·가중치·trace·checkpoint.json·data_order 바이트가 같고 차이가 시간·logs·manifest 뿐임을 보이고 ② 그 증거를 `tools/sft/tool.toml` 의 `[compat]` 주석에 적어 `compatible_from` 으로 선언한다(spine §5.21 ⑦ — 명령 단위). 증거가 없으면 선언하지 않는다(끝난 run 을 다시 돌림). 지금은 끝난 sft run 이 없어 `[compat]` 은 **주석 자리만** 둔다 — 증거 없이 켜 두면 다음 소스 고침에서 낡아야 할 run 이 호환으로 읽힌다.
- **도구 범위 사후 검사**: §10 의 `sft.*` 넷과 〔판 4〕 `sft.lora_meta`(받은 `lora` 파라미터 ↔ `training` 칸 — LoRA 둘은 타입 사전 이름 `checkpoint.lora_merged`·`checkpoint.lora_adapter_shape` 로 옮김, 회차 LN) · `sft.schedule_recompute` · `sft.ledger_balanced`(혼합 기록 수 = 표집 밖 + 길이 초과 + 쓴 기록, 바퀴별 버린 나머지 합 = 장부) · `sft.alarm_points_listed`(〔판 2〕 measure `sft.forgetting_probe` 의 지점 걸음 = round(share × T) · `train-part` 의 마지막 걸음 = round(`until_share` × T) — 지점 목록 `alarm_points` 는 정체 안이라 같은 열쇠면 같은 값).

## 15. measures

`sft.records{in, picked, too_long, used, dropped_tail[], bucket_share{domain, general, safety}}` · `sft.tokens{total, loss, response_share, per_record{p50, p90, max}, pack_fill}` · `sft.steps{T, warmup, records_per_step}` · `sft.loss{first, last, start_response_nll}` · 〔판 2〕 `sft.alarm_check{share, 〔판 4 — S4 질문 4〕step, start_avg, point_avg, drop_pp, ci, by_bench, probe_drop_pp}`(`step` = 지점 걸음 round(share × T) — 읽는 쪽이 지점을 걸음으로도 맞추게)(이음 넷을 받은 조각 — 정식 판정의 재료 측정값: 생성 채점 지점·출발 평균과 앞 조각의 조기 신호 하락을 나란히. 경보 여부·문턱·인정은 logs 에만) · `sft.forgetting_probe{baseline, points[{share, step, avg, drop_pp, ci, by_bench}], domain{baseline, points[…]}}`(C — 조기 신호, 조각마다 그 조각의 시작·끝 지점 · 〔판 4 — S4 질문 4〕 경보 목록의 지점은 `share` = 목록 값·`step` = round(share × T), 목록 밖 지점(시작 0 · 끝 T · 표본 끝)은 `share` = 걸음 ÷ T 소수 6자리) · `sft.pilot_gap{pilot, reference, gap_pp}`(파일럿 셋을 받은 run — 〔판 2〕 판 1 의 `threshold_pp` 는 뺌, 문턱은 logs) · `sft.tokens.boundary_straddle` · `sft.records.render_trimmed`(§4.3) · `sft.lora{r, alpha, targets, dropout, 〔판 4 — S3 질문 3, 구현 S4b〕scale, target_layers, trainable_params, trainable_share}`(전체 학습이면 null · `scale` = alpha ÷ r · `target_layers` = 대상 선형 층 수 — cpt `cpt.lora` 와 같은 여덟 칸) · `sft.engine{torch, flash_attn, num_gpus, dtype, fused_loss, activation_checkpointing}` · `sft.throughput{tok_s, mfu, step_seconds_p50}`. 〔판 3 — S1 §26.2 12〕 **공통 measure 다섯**(spine 이 읽는 공통 이름 — 다른 도구와 같은 뜻): `sft.sample`(표본 실행 `{limit, units_in = 전체 걸음, units_taken = 돈 걸음, no_extrapolation?}` — 표본 아니면 null) · `sft.extrapolated_full`(표본에서 걸음 비로 외삽한 전체 — 표본 아니면 null) · `sft.test_knobs`(켜진 시험 손잡이 — 보통 null, null 아니면 spine 이 승격·하류 해석 거부) · `sft.wall_seconds` · `sft.peak_rss_mb`. 〔판 3〕 `sft.steps` 에는 `run`(이번 실행 걸음 — 표본이면 `limit` 까지) 칸이 있다.

〔판 4 — S4 질문 9〕 **이어 받은 조각의 measure 범위**(cpt §15.22 ③ 과 같은 짜임 — 「누적」은 같은 학습의 걸음 1…끝, 「이번 실행」은 이 run 이 맡은 걸음 범위; 같은 run 이 끊겼다 같은 명령으로 이어 간 것은 한 실행):

| 묶음 | measures | 까닭 |
|---|---|---|
| 누적(1…조각 끝) | `sft.tokens` · `sft.loss{first, last}` · `sft.records` · trace 파일·`data_order.json` | trace 가 앞 조각 줄을 이어 실음 — `final` 의 `tokens_seen` 과 같은 누적이라 하류 대조에 맞음 |
| 계획 값 | `sft.steps{T, warmup, records_per_step}` · `sft.lora` · `sft.engine` | 실행과 무관 |
| 이번 실행 | `sft.steps.run` · `sft.throughput`(이번 run 걸음만 — S4 데이터 검증 결함 고침) · `sft.wall_seconds` · `sft.peak_rss_mb` · `sft.sample` · `sft.extrapolated_full` · `sft.test_knobs` · `sft.alarm_check`(이 조각 시작 전 판정의 재료) · `sft.forgetting_probe`(이 조각의 지점) | 이번 실행이 잰 값 |

〔판 4 — S4 질문 10〕 벤치 표시 이름은 두 벌이다 — `sft.alarm_check.by_bench` 는 eval 결과 묶음의 과제 이름 + 묶음 id 앞 8자, `sft.forgetting_probe.by_bench` 는 probe.json 의 벤치 이름. 지금 그대로 두고, 읽는 쪽(verdict)은 묶음 content_id 로 맞춘다. eval 결과 묶음이 probe 와 같은 벤치 이름 칸을 싣게 되면 그 회차에 맞춤(eval 계약 몫 — §30 ⑤).

〔판 6 — D2-0662 ③〕 더하는 measure: `sft.spikes`(스파이크 — 누적 묶음, §37.4) · `sft.lr_sum{cumulative, planned}`(학습률 합 — §37.6, 손실 토큰 합·걸음은 있는 칸 `sft.tokens.loss`·`sft.steps`) · preflight 의 `sft.preflight.gap`(원천별 — §37.5).

## 16. 오류(recovery 재료 — tool.toml `[errors]` 는 S1)

| 이름 | class · exit | 회복 문구(재료) |
|---|---|---|
| `chat_source_required` | input · 2 | 「출발 체크포인트에 채팅 틀 선언이 없습니다(기반 모델). 단계에 chat_source 입력으로 짝 공식 지시 모델의 반입 산출을 묶습니다(config base_model.instruct_pairs)」 |
| `chat_source_mismatch` | input · 2 | 〔판 3〕 「틀 출처 <이름> 의 어휘가 출발 체크포인트의 어휘를 포함하지 않습니다(<빠진 토큰 n개 · id 가 다른 토큰 n개 · 출발 어휘 크기 <V> 이상인 더한 id n개 · 계열·구조 다름 — 해당 칸>). 같은 계열의 짝 공식 지시 모델 반입 산출을 묶습니다(config base_model.instruct_pairs)」 |
| `template_unmarked` | config · 2 | 「채팅 틀(sha256 <앞 12자>)의 응답 표시 사본이 도구 표 TPL_MARKS_V1 에 없습니다. 새 모델 틀이면 표에 표시 사본을 더하는 도구 판 올림이 필요합니다」 |
| `template_not_prefix` · `mask_mismatch` | input · 2 | 「기록 <n>건에서 학습 렌더의 손실 밖 머리가 평가 렌더와 다르거나 응답 구간 두 판정이 어긋났습니다(id 목록 logs). 틀 표의 사본이 공식 틀과 같은지 확인합니다」 |
| `records_too_long` | input · 2 | 「seq_len <L> 를 넘는 기록이 <몫>% 로 상한 0.5% 를 넘습니다. config sft.training.seq_len 을 늘리거나 mix 의 sft.mix.long_response_max_tokens 로 혼합에서 거릅니다」 |
| `probe_required` | input · 2 | 「공식 지시 모델에서 출발하는 지시학습은 망각 경보 문항(eval probe — 같은 출발 모델)이 필요합니다(D2-0579 [5])」 |
| `sft_forgetting_alarm` | human · 2 | 〔판 2〕 「진행 <몫> 지점 모델의 일반 능력(생성 채점 평균)이 출발보다 <x>%p 낮습니다(구간 <lo, hi> · 벤치별 <…> · 학습 안 조기 신호 <y>%p). 다음 조각을 시작하지 않았습니다. 계속하려면 config.local.yaml 에 sft.alarm.instruct_start.acknowledged_until_share: <몫> 을 적고 같은 단계를, 멈추려면 학습률 등을 바꿔 새로 돌립니다」 |
| `resume_mismatch` 〔판 2〕 | input · 2 | 「이어 받은 학습 상태가 이 단계와 다른 자료·출발·설정·장 수로 만든 것입니다(<칸>). 같은 사슬의 앞 조각 상태를 묶습니다」 |
| `alarm_mismatch` 〔판 2〕 | input · 2 | 「지점 평가 결과가 앞 조각의 지점 모델을 잰 것이 아니거나, 출발 모델의 같은 묶음·같은 채점(생성 채점·생각 끔)이 아닙니다(<어긋난 칸>)」 · 〔판 4 — S4 질문 6〕 짝지을 문항이 없을 때: 「두 결과에 같은 문항(item_id)이 하나도 없어 판정할 수 없습니다 — 두 결과가 같은 평가 묶음을 잰 것인지 확인합니다」 |
| `pilot_mismatch` | input · 2 | 「파일럿 입력이 이 run 과 같은 자료·출발·설정으로 만든 것이 아니거나, 비교 결과가 짝 공식 지시 모델의 같은 채점이 아닙니다(<어긋난 칸>)」 |
| `sft_pilot_gap` | human · 2 | 「5% 파일럿의 개발 기출이 공식 지시 모델보다 <x>%p 낮습니다(기준 5%p). 레시피를 바꿀지 그대로 갈지 정한 뒤, 그대로 가려면 config.local.yaml 에 sft.alarm.base_start_pilot.acknowledged_pilot: <파일럿 id 앞 12자> 를 적습니다」(〔판 4〕 문구에 넣는 값 = content_id 의 16진 부분 앞 12자 — §8.2) |
| `preflight_mismatch` | input · 2 | 「승인된 출발 전 점검이 이 run 과 다른 자료·모델 모양·장비 설정으로 만든 것입니다(<칸>). 같은 설정으로 preflight 를 다시 돌려 승인합니다」 |
| `preflight_check_failed` | human · 2 | 점검 번호별(§11 — 〔판 4〕 ① 은 시작 전 검사의 오류로 먼저 멈춤) — ① 틀 표·혼합 · ② 손실 계산 경로 · ④ 경계 주의 차단 구현 · ⑤ 재개 · ⑥ 내보내기 · ⑦ 장 수·묶음 · ⑧ 병합 배율·대상 층 · ⑨ probe 의 배치 구성 |
| `param_invalid` · `param_value_missing` · `param_value_not_implemented` · `input_invalid` · `model_declaration_missing` · `gpu_unavailable` · `memory_insufficient` · `disk_insufficient` | 공통 | 공통 문구 + 칸 이름 |

## 17. 엔진 — cpt 와 같은 계열을 쓰나

- **판단: 같은 계열을 쓴다.** 지시학습은 사전학습과 같은 모델·같은 장비·같은 원칙(전체 매개변수·bf16 + fp32 상태·FSDP2·정확 계산 절감·결정성 범위·재개 동일성)이고, 다른 것은 자료 길(binidx → 렌더한 토큰 + 손실 가림)·걸음 단위(토큰 → 기록)·일정(구간·병합 없음)뿐이다. 엔진을 따로 지으면 같은 결정성·메모리 식·재개 규칙을 두 번 검증해야 한다.
- **자리(설계 범위)**: 공용 학습 엔진 패키지 **`packages/pmodel-train`**(새 — `packages/pmodel-gen`·`pmodel-verify` 와 같은 꼴: 도구는 `_vendor/` 기계 사본으로 실음, 머리 sha = 몸, 사본 판 = 정본 판이면 바이트 같음, 뒤처짐은 보고만). 담는 것: FSDP2 감싸기 · 가변 길이 경계 주의 · 가림 손실(융합 조각 포함) · 활성값 재계산 · 재개 상태 · 망각 문항 채점 · 메모리 식 · **LoRA 감싼 선형·병합·어댑터 저장**.
- **cpt 는 지금 고치지 않는다**: 첫 사본은 S1 이 `tools/cpt/src/pmodel_cpt/engines/`(fsdp·lossfn·state)와 cpt 의 망각 채점을 **읽어 복사**해 만든다(cpt src 불변 — cpt 산출 열쇠·진행 중인 cpt 구현 회차에 영향 없음). cpt 가 이 패키지로 옮겨 탈지는 cpt 의 다음 판 올림 때 그 계약이 정한다. **LoRA 모듈은 한 번만 짓는다** — C-lora 와 S-lora(S3) 가운데 먼저 오는 회차가 `pmodel-train` 에 짓고 다른 쪽이 기계 사본으로 실음(설계 §7.1b 7 「공용 코드는 엔진 공유 규칙대로」). 〔판 2〕 **확정 — 사람 결정 D2-0597 의 조율자 선택(감사 TC5)**: LoRA 모듈(감싼 선형 · 병합 · 어댑터 저장)의 자리는 공용 엔진 `packages/pmodel-train` 한 곳, cpt·sft 가 함께 씀. cpt.md §15.24 ④·⑪ 도 같은 문장으로 고쳤다(판 1 의 「이 도구 안의 감싼 선형(추천)」 대체). cpt 가 사본을 실으면 cpt 소스 sha 가 바뀌므로 C-lora 는 끝난 cpt run 이 있으면 `[compat]` 선언으로 「끝남(호환)」을 지킨다(그 회차 몫). 두 도구의 같은 묶음 손실 동일성은 시험(test-engineer).
- 이 도구는 남의 도구 소스를 import 하지 않는다(cpt·eval 의 식은 `pmodel-train` 사본 또는 이 도구 안 사본으로 — probe 토크나이저 대조처럼).
- 〔판 4 — S3 질문 5〕 **cpt 가 공용 `Checkpointer` 로 옮겨 타는 시점 = cpt 회차 C6**(§30 회차 표 · cpt.md §15.27). 지금은 같은 규칙이 두 벌(tr-4 의 `state.Checkpointer` LoRA 칸 ↔ cpt `engines/state.py`)이다. 옮겨 탈 때 cpt 소스 지문이 바뀌므로 C6 은 전체 학습 경로 바이트 그대로(C1 판 2·C2 판 3 골든)를 증명하고 `[compat]` 로 끝난 cpt 산출(`output/cpt` 의 `cpt-tiny`·`cpt-tiny-trace` — `train` 명령 산출 넷 ㉠ 2026-11-22, `train_state` 산출 없음)의 「끝남(호환)」을 지킨다. 그 전에 공용 엔진을 고치는 회차(tr-5)는 cpt 사본을 건드리지 않는다(뒤처짐은 보고만).

## 18. 규모 · 시간 어림

> 가정(어림 — 정본은 preflight `plan.json`): 〔판 2〕 4B·14B 모양 = 고정 판 config.json ㉠(D2-0597 — cpt §15.11a 의 공개 카드 값과 같음, 표 수 그대로) · 처리량 = cpt §15.11a 의 MFU 35% 어림 ㉡(tok/s — A100 ×8: 4B 36,200 · 8B 17,800 · 14B 9,900 / H200 ×2: 4B 28,700 · 8B 14,100 · 14B 7,800 — 14B 는 H200 ×2 에서 전체 학습 불가, LoRA 만) · 평가·저장 5% 더함 · 지시학습 토큰 = 프롬프트 + 응답 전부(손실은 응답만이지만 계산은 전부) · LoRA 는 전체와 같은 시간(보수 — cpt §15.24 ⑧) · **혼합 S 의 크기는 아직 없다**(`mix.sft_total_records` null — 사람이 mix 보고를 보고 적음). 아래 S 는 가정 **100만 기록 × 평균 800 토큰**(프롬프트 약 700 — respgen.md §12 의 가정 ㉡ · 새 응답 약 120 ㉡)이다.

> 〔사람 결정 D2-0635·D2-0636(2026-11-22)〕 4B 를 이 서버(A100 80GB PCIe ×2)에서 — 4B 전체(2장 FSDP2)·LoRA(1장) 메모리, 처리량, 시범·본 지시학습 시간은 `docs/design/qwen3-4b-current-server.md` §3·§4 가 정본 — 아래 표는 장비 후보 둘의 기록.

**1억 토큰당 시간** ㉠(위 처리량에서): A100 ×8 — 4B 약 0.8 · 8B 약 1.6 · 14B 약 2.9시간 · H200 ×2 — 4B 약 1.0 · 8B 약 2.1 · 14B(LoRA) 약 3.7시간.

| 무엇 | 토큰(가정) | 8B A100 ×8 | 8B H200 ×2 | 4B / 14B(A100 ×8) |
|---|---|---|---|---|
| B0·B1 본 지시학습 한 벌(S 2바퀴) | 16억 | 약 26시간(1.1일) | 약 34시간(1.4일) | 약 13시간 / 약 46시간 |
| 기반 출발 파일럿(5% · 2바퀴) | 0.8억 | 약 1.3시간 | 약 1.7시간 | 약 0.6 / 2.3시간 |
| 시범 짧은 지시학습 한 벌 — 몫 5% / 10% / 100%(Q2-227) | 0.8 / 1.6 / 16억 | 약 1.3 / 2.6 / 26시간 | 약 1.7 / 3.4 / 34시간 | — |
| 시범 짧은 지시학습 전체 — 2×2 8벌 + B0 전체 2 + B0 LoRA 2(Q2-220) + 학습 곡선 3 ≈ 15벌 | × 15 | 5%: 약 19시간 · 10%: 약 39시간(1.6일) · 100%: 약 16일 | × 약 1.3 | — |
| C 한 벌(S_C 30,000 × 800 = 0.24억 · 1바퀴 · LoRA) + 조기 신호 채점(망각 문항 프롬프트 약 1,060만 토큰 ㉡ eval.md §30 — 순전파만, 학습 걸음의 약 1/3 비용으로 어림 · 〔판 2〕 조각마다 시작·끝 — 지점 넷 남짓) | 0.24억 + 채점 | 약 0.4시간 + 채점 약 15분 ≈ 0.6시간 | 약 0.8시간 | 14B 약 1.1시간 |
| 〔판 2〕 C 의 지점 생성 채점 셋(eval — 망각 감시 벤치 묶음 생성 채점 · 생각 끔) + 조각 이음(재개 상태 쓰기·읽기 셋) | 지점 셋 | 실측 전 — 기준점 생성 채점(같은 묶음, eval V1)의 시간 × 3 · 이음은 어댑터 상태라 작음(LoRA 약 11GB ×3) | 〃 | 〃 |
| C 학습률 탐침 셋 | × 3 | 약 1.8시간 + 지점 생성 채점 아홉 | 약 2.4시간 + 〃 | — |
| preflight 한 번(≥ 20걸음 · T 의 1/50) | — | 약 0.5시간(본 학습 기준) | 약 0.7시간 | — |

- **작은 걸음의 처리량 위험**: R = 16 기록을 8장에 나누면 장마다 한 걸음에 기록 둘(약 1,600 토큰)이라 FSDP 모으기·나누기 통신이 계산보다 커져 MFU 가 35% 보다 크게 낮을 수 있다(실측 전). 걸음의 수식은 장 수와 무관하므로(§4.3·§5) **LoRA 갈래·짧은 지시학습은 장을 나눠 여러 run 을 동시에**(예: 8B LoRA 는 2장 한 run 으로 메모리가 들어감 ㉠ cpt §15.24 ⑧ 식 — 4 run 동시) 돌리는 배선을 권한다. 전체 학습은 8B 가 4장 이상(장당 분할 상태 P × 16 ÷ G — 2장이면 65.5GB 만으로 72 에 가까움 ㉠). 실제 tok/s 는 preflight ⑦.
- **결론**: S 크기가 가정과 같다면 본 지시학습(B0·B1 각 시드 둘 = 4벌)은 8B A100 ×8 에서 약 4.3일 GPU 줄, 시범 짧은 지시학습은 몫 10% 면 약 1.6일 · 5% 면 약 0.8일, C 는 학습만 탐침 셋 포함 2시간 안쪽(〔판 2〕 + 지점 생성 채점 아홉 — 기준점 측정 실측 뒤 셈; 단계는 21). **S 가 크면 본 지시학습이 본 CPT(약 2.2일 ㉡) 보다 길어질 수 있다** — 혼합 총 건수를 정할 때(사람 — mix 보고) 이 표를 함께 본다.
- 디스크: `final` 8B 약 16GB(LoRA + 어댑터 약 1.4GB) · 재개 상태 둘(전체 8B 약 131GB ㉡ cpt §15.7 · LoRA 약 11GB).

## 19. 구현 회차(tool-builder sft · test-engineer 분리 — 이 회차는 코드 없음, 순서는 조율자·사람)

| 회차 | 내용 | 선행 | 어림 |
|---|---|---|---|
| **S1** | `tools/sft/`(tool.toml·생성 `[parameters]`·pyproject·README) · `packages/pmodel-train` 첫 사본(cpt 엔진 읽어 복사) · `train`(전체 경로) — 렌더·`TPL_MARKS_V1`(Qwen3-8B 고정 판 틀 — 〔판 2〕 4B·14B 지시 틀과 같은 sha 한 줄)·이중 대조(〔판 2〕 ② = 자리표 차분 §4.3)·손실 가림·묶음 경계 주의·걸음·순서·일정·재개·내보내기(§10 1~5·7) · types `sft_trace`·`checkpoint.json.training` 넓힘 · precheck §13(경보·파일럿·점검 줄 빼고) · 가짜/작은 모델 CPU 시험 | — (mix 산출 없이 합성 혼합으로 시작 가능) | 약 2.5 실작업일 |
| **S2** | `preflight` 명령 ①~⑦·⑨ · `sft_preflight` 타입 · `edges.preflight_same` · 학습 계획 | S1 | 약 1.5일 |
| **S3 = S-lora** | LoRA 경로(§6.2) · `pmodel-train` LoRA 모듈(C-lora 가 먼저면 사본만) · preflight ⑧ · §10 6 | S1 · (D2-0597 — `all_linear`·dropout 0 확정) | 약 1.5일(C-lora 뒤면 약 1일) |
| **S4** | 〔판 2〕 경보(§8.1 — `train-part` 명령 · `sft_state` 타입 · `train` 의 이음 넷 · `edges.resume_same`·`edges.alarm_same`·`alarm.drop`(생성 채점 결과로 판정·멈춤·인정) · 조기 신호 probe 채점(보고만)) · 파일럿 확인(§8.2 — `pilot_digest`) · `init_points` · measures 나머지 · 파라미터 `alarm_points`·`alarm_judge` | S2 · eval `probe`(있음 ㉡ eval.md §30) · eval 생성 채점 `model_native`(V1) | 약 2일(판 1 어림 1.5일 + 조각 이음) |
| **S5 배선** | contract-designer(문안) → 조율자: §7 표의 단계(〔판 2〕 짧은 B0 둘 · C 의 조각 사슬 21 단계) · config 실키(cf1 선언 집합과 한 커밋 — `sft.training`·`sft.instruct_start.records_per_step`·`acknowledged_pilot`) · 레시피 시험(본 크기 단계의 preflight·파일럿 셋·C 의 probe·조각 사슬·지점 eval 묶음 = cpt 경보 묶음·짝 묶음 · 〔판 4 — S4 질문 3〕 **공식 지시 출발에 `alarm_points` 를 묶은 단계는 `train-part` 이거나 이음 넷을 받은 `train` 뿐** — 이음 없는 공식 지시 출발 `train` 이 정식 판정 없이 끝까지 도는 배선을 막음 · 〔판 4 — S2 질문 2〕 기반 출발 단계에 `probe` 를 묶지 않음) · 흐름 `planned` 정리 | S1~S4 · mix MX-rw(S·S_C 산출) · respgen R2 · eval V1(지점 생성 채점) · (Q2-218·220·221·225~227 은 D2-0597 로 닫힘) | 약 1.5일 |
| **S4b** 〔판 4 — §30〕 | 작은 정리 회차: 공용 엔진 **tr-5**(아래 줄) 사본 · 파라미터 `mfu_report_below`(§11 ⑦ — logs 표시) · 기반 출발 `probe` 거부 문구(§11·§13) · 경보 평균 벤치 없는 probe 거부(§13) · ㉳ 토큰화 규칙 대조(§4.1 — 실제 세 짝 통과를 먼저 확인) · `sft.lora` 두 칸(§15) · `alarm_mismatch` 「짝지을 문항 없음」 문구(§16). 끝난 sft run 없음 — 소스 지문 변경 영향 없음, `contract_version` 1 그대로(새 파라미터 기본 null = 정체 불변) | S4 | 약 0.5일 |
| **tr-5**(`packages/pmodel-train` — S4b 가 함께) | ① `state.Checkpointer` 의 완료 표지 `progress.json` 에서 걸음 시간 칸을 뺌(부분 산출 logs 쪽으로 — 학습 상태 산출 바이트가 실행마다 같게) ② 엔진 시드에 파이썬 `random` 을 더함(학습 계산은 쓰지 않음 — rng 파일만 결정적, 학습 바이트 불변) ③ 문턱 비교 `over`(부동소수 여유 1e-9 %p — sft `segment.over` 를 옮김)를 `forget` 에. sft 사본 = 정본, cpt 사본은 tr-3 그대로(C6 이 맞춤) | S4 | S4b 안 |
| **LN**(이름 옮김 — cpt·sft·types.toml **한 커밋**) | types.toml `checkpoint_native`·`checkpoint_series` 의 주석 확정 줄 `checkpoint.lora_merged`·`checkpoint.lora_adapter_shape` 를 풀고, 같은 커밋에 cpt(`final`·`points`·`merged`)·sft(`final`·`point`) 의 postcheck 이름을 옮김 — 파라미터 ↔ `training` 대조는 `cpt.lora_meta`·`sft.lora_meta` 로 남김. 따로 하면 계약 시험(requires ⊆ 모든 생산자 postcheck · 타입에 없는 이름 거부)이 둘 중 하나로 깨짐 | S4b·C6 가운데 **나중 회차가 함께**(앞 회차는 도구 범위 이름 그대로) | 0.2일 |
| GPU | 실모델 preflight(주 모델) · 재개·결정성 두 번 해시 · 처리량 | 장비 확정(D2-0580) · GPU 허용 회차 | — |

- 시험(test-engineer — 문안): 표시 틀을 지운 렌더 = 공식 렌더(Qwen3 고정 판) · 〔판 2〕 다턴 기록(앞 assistant 턴 둘 이상 · 마지막 응답이 줄바꿈으로 시작)에서 자리표 차분 = 표시 구간 · 판 1 규칙(접두 길이로 자름)의 사본은 앞 턴에서 실패함(음성 대조) · 기록 글에 U+E000 → `input_invalid` · 조각 셋으로 끊은 C 의 `final` = 끊지 않은 학습(한 장 바이트 같음) · 다른 조각의 `point` 를 `alarm_model` 로 → `alarm_mismatch` · 지점 생성 채점 하락 2.0 정확히 = 통과 · 경보 인정 뒤 같은 단계가 이어 감 · 같은 실행 열쇠에서 `drop_pp` 만 바꾼 두 run 의 measures 바이트 같음(감사 TC3) · 시드만 다른 파일럿으로 본 run → 통과(감사 TC4) · ~~표시 하나를 옮긴 사본 → `mask_mismatch`~~ 〔판 3 — D2-0604 ③, 검사 순서 S1 §26.2 3〕 표시 **끝**을 턴 끝 토큰 앞으로 옮긴 사본 → `mask_mismatch` · 표시 **시작**을 옮긴 사본 → `template_not_prefix`(접두 검사가 먼저 잡음) · 빈 생각 구간을 응답 쪽(표시 안)에 넣은 사본 → `template_not_prefix` · 실제 기반·지시 짝(지시 판에만 추가 토큰 넷) → 통과(〔판 3〕 포함 검사) · 공통 토큰 하나의 id 를 바꾼 틀 출처 → `chat_source_mismatch` · 출발 어휘 크기 이상 id 를 더한 틀 출처 → `chat_source_mismatch` · 기록 글에 `<|im_end|>` → `input_invalid`(`records.no_special_tokens`) · 끝 목록에 턴 끝이 없는 틀 출처 → 시작 전 `input_invalid`(`template.turn_end_eos`) · 바닥 0 일정의 trace 마지막 줄 lr = 0 이고 그 걸음 전후 가중치 같음 · 턴 끝 토큰을 손실에서 뺀 사본 → 이중 대조가 잡음 · 묶음 손실 = 기록별 합(경계 차단을 끈 사본 → ④ 실패) · 손실 정규화가 장 수와 무관(1장·2장 같은 걸음 손실 허용오차) · 바퀴 순서·버린 나머지 재계산 · 끝 목록에서 턴 끝을 지운 사본 → `sft.turn_end_eos` · config.json 토큰 값을 바꾼 사본 → `sft.config_tokens_unchanged` · B = 0 첫 손실 = 출발 · 병합 배율 빠진 사본 → ⑧ · 경보 인정 뒤 이어 간 산출 = 끊지 않은 산출 · 파일럿 셋의 짝 아닌 결과 → `pilot_mismatch` · 격차 5.0 정확히 = 통과(넘을 때만) · `records_share` 부분집합 포함 관계.

## 20. 설정(지금은 주석 제안 — 실키는 S5 와 cf1 선언을 한 커밋에)

`recipes/police/config/sft.yaml` 끝에 주석으로 적었다: `sft.training`(lr · records_per_step · schedule · seq_len · resume_every_steps · memory · short_share) · `sft.instruct_start.records_per_step` · `sft.alarm.base_start_pilot.acknowledged_pilot`. 값이 사람 몫인 잎(lr·records_per_step·schedule·short_share)은 열린 결정 번호를 달았다 — 〔판 2〕 D2-0597 로 모두 추천값 그대로 확정(주석 표시를 「사람 결정 D2-0597」로 바꿈 · 실키는 그대로 S5). 실키로 바뀐 값(cf1 선언 덩이 안 — 읽는 run 없음): `sft.instruct_start.lr_probe` → [1e-5, 2e-5, 5e-5] · `sft.lora_arm.grad_accum` → 16 · `cpt.lora_arm.grad_accum` → 64(Q2-218 ① 「걸음 기본값」). `sft.alarm.instruct_start` 의 읽는 쪽 주석은 생성 채점 정식으로 고침(감사 TC1). 세부 구현값(옵티마이저 상수·표시 틀·길이 초과 상한·점검 걸음 수)은 계약 상수(D2-0049 — 설정에 두지 않음).

## 21. 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트가 요구하는 측정값의 생산자 | gates.toml 그대로 — 멈춤 기준(경보·파일럿 확인)은 도구 안 판정 + measure(〔판 2〕 `sft.alarm_check`·`sft.forgetting_probe`·`sft.pilot_gap`)이고 사람 확인은 오류 class human 과 config.local 인정 키. 생산자 없는 게이트를 먼저 넣지 않음 |
| ② consumes 요구 ⊆ 생산자 checks | `records`(mixed_training_jsonl) — requires 일곱은 mix §19.8 제안·M1 구현 검사 이름(mix.md §20 13 「임시 선언」 — types.toml 이 아직 자리표시라 S1 이 그 칸을 채울 때 mix 와 맞춤) · `init`(checkpoint_hf 계열) — `checkpoint.tokenizer_line_matches` 는 ckpt·cpt 가 냄 · `init_points`(checkpoint_series) — `checkpoint.eos_preserved` 는 cpt C4 가 냄 ㉡ · `probe` — `probe.tokenizer_line_matches` 는 eval 이 냄 ㉡ eval.md §30 ③ · `pilot_results`·`reference_results`(eval_results) — 생성 채점 칸은 eval V1 이 냄 · 〔판 2〕 `alarm_results`·`alarm_reference`(eval_results — 같은 생성 채점 칸) · `alarm_model`(checkpoint_native — `training.segment_key` 는 이 도구의 `train-part` 가 냄) · `resume`(sft_state — 이 도구가 냄, `state.sft_shape`) · 산출 `final`(checkpoint_native) 의 requires `checkpoint.tokenizer_line_matches`·`checkpoint.eos_preserved` 는 §10 이 냄 |
| ③ 단계 그래프가 types 로 이어지나 | trainset `sft_jsonl` → respgen(`sft_rewritten_jsonl`) → mix sft(`mixed_training_jsonl` — MX-rw 뒤) → **sft `train`**(`checkpoint_native`) → eval evaluate `model_native`(render-7) · rl(RL0 — checkpoint_hf is_a) · ckpt import(`checkpoint_hf` — A0) → sft `chat_source`·`init`(C) · cpt `final`/`merged`/`points` → sft `init`/`init_points` · eval `probe`(`forgetting_probe` — model = C 출발) → sft `probe` · sft(파일럿 `final`) → eval → sft 본 run `pilot_*` · 〔판 2〕 sft `train-part`(`point`·`state`) → eval evaluate(`model_native` — render-7) → sft 다음 조각(`alarm_*`·`resume`) |
| 짝 | 짝의 정본 `base_model.instruct_pairs` 한 곳 — sft 는 읽지 않고 배선이 묶음(레시피 시험). respgen 의 `pairs`·`primary` 파라미터와 겹치지 않음 |
| 기존 단계 낡음 | 이 회차는 문서·config 주석·열린 결정만 — `pmodel status --json` 전후 단계별 상태 대조(커밋 메시지·보고) |

## 22. 영향받는 도구 · 문서(조율자가 구현자에게 통지)

- **sft**(새 — S1~S4) · **`packages/pmodel-train`**(새 공용 엔진 — S1, LoRA 모듈은 C-lora/S3 가운데 먼저 — 〔판 2〕 자리 확정 D2-0597) · **cpt**(S0b 로는 코드 변경 없음 — C-lora 가 LoRA 모듈을 `pmodel-train` 에 짓거나 사본으로 실음, 〔판 2〕 `docs/tools/cpt.md` §15.24 ④·⑪ 를 같은 문장으로 고침 · 다음 cpt 회차 몫: D2-0595 처분(b) — `cpt.domain_watch` 판정 칸을 measure 에서 빼고 logs 로, cpt.md §15.8a·§15.12) · **mix**(MX-rw — S·S_C 산출, `mixed_training_jsonl` 타입 채움 때 requires 이름을 §21 ② 와 맞춤, 생각 표지 전수 검사를 mix 쪽 사후 검사로도 둘지 그 회차가 정함) · **eval**(코드 변경 없음 — `model_native` 로 sft `final` 을 받고, `probe` 로 C 출발 문항을 냄 · 보고에 「경보 측정 불일치」 표시는 VD) · **verdict**(VD — 2×2·B0 두 벌·C 행 · 경보 측정 불일치 표시) · **rl**(RL0 — C·B1 강화학습 출발 = sft `final`) · 설계 `docs/design/two-lines-post-training.md`(§4·§7.1b 를 이 문서로 가리킴 — 이 회차가 고침).

- 〔판 3 — S1b〕 **sft**(다음 구현 회차 — ① `edges.chat_source_vocab` 를 포함 검사로(§4.1 · 오류 문구 §16) · ② S4 의 `train-part` 산출 역할 이름 `train_state`(§3) · ③ 나머지(§6.1·§12~§15·§19)는 S1 코드가 이미 그대로라 문서만) · **mix**(MX-rw — C 의 S_C 경찰 몫 하한을 S 와 따로 집행: config 제안 `sft.mix.instruct_start_police_share_min`(0.80) — mix 소유 접두 `sft.mix` 안이라 실키는 mix 가 처분(`[config_reads.leaves]`)을 둔 회차에만, 아니면 mix 의 읽지 않는 키 거부에 걸림).

## 23. 사람이 정할 것 → `docs/decisions/open.md` Q2-225 ~ Q2-227 — 〔판 2〕 모두 닫힘(사람 결정 D2-0597, 2026-11-21)

| 번호 | 물음 | 결정 |
|---|---|---|
| ~~Q2-225~~ | 공식 지시 출발 갈래(C)의 멈춤 기준 「일반 능력 2%p」를 무엇으로 잴까 | **(나) 쪽 — 생성 채점이 정식**(D2-0579 [5] 그대로), 학습 안 probe 보기 우도는 조기 신호(보조) — 판 1 의 추천 (가) 를 사람이 고쳐 정함. 반영 §3·§8.1 |
| ~~Q2-226~~ | 연구 갈래·시범 전체 지시학습의 학습률·걸음 크기·일정 | (가) 학습률 2e-5 · 걸음당 기록 16 · 예열 3% 뒤 선형 감쇠(바닥 0) — §6.1·§7·§20 |
| ~~Q2-227~~ | 시범의 「짧은 지시학습」 크기 | (가) 같은 혼합의 10% · 2바퀴 — §5·§7·§18 |

함께 닫힘(D2-0597): Q2-218(LoRA 층 = 주의·MLP 모든 선형 · dropout 0 · 걸음 기본값 — §6.2) · Q2-220(B0 를 방식별 둘 — §7) · Q2-221(C 학습률 탐침 1e-5·2e-5·5e-5 — §7). 이 계약에서 새로 연 물음 없음.

## 24. 설계 범위 안의 결정(장부에 「설계 범위 안의 결정」으로 — 조율자 기록)

① 명령 둘(`train`·`preflight` — 〔판 2〕 C 조각용 `train-part` 를 더해 셋, ⑱) — 파일럿·짧은 지시학습·학습 곡선·C 모두 `train` 하나, 차이는 입력과 config 덩이 ② 산출 = 기존 `checkpoint_native`(새 체크포인트 타입 없음) + 새 `sft_trace`·`sft_preflight`, 평가 지점 묶음은 내지 않음 ③ 기반 출발의 틀·토크나이저·생성 설정 = 짝 지시 모델 반입 산출(`chat_source`)에서 바이트 복사, 판정 = ~~어휘 동일 검사~~ 〔판 3 — D2-0604 ①〕 어휘 포함 검사(틀 출처 ⊇ 출발 · 공통 같은 id · 더한 id < 출발 vocab_size — 모델 이름 아님) ④ 손실 = 모든 assistant 턴의 응답 + 턴 끝 토큰, 걸음 전역 토큰 평균 ⑤ D2-0045 집행 = 표시 틀 표 `TPL_MARKS_V1`(공식 틀 sha256 열쇠) + 접두 차분과 이중 대조 ⑥ 학습 렌더 접두 = 평가 `render-7` 프롬프트 꼬리 검사 ⑦ 걸음 = 기록 수(장 수 배수), 장 안 패킹 + 기록 경계 주의 차단, 바퀴 끝 나머지 버림 ⑧ 길이 초과 기록은 빼고 셈 · 상한 0.5% ⑨ 몫 표집 `records_share`(sha256 순 — 작은 몫 ⊂ 큰 몫) ⑩ C 경보 = 학습 안 probe 채점(설계 §4.1 의 생성 채점 두 단계 흐름을 바꿈 — 사람 확인 Q2-225), 1.0 지점은 보고만 ⑪ 파일럿 확인 = 본 run 시작 전 검사 + 파일럿 content_id 에 묶인 인정 키, 확인 여부는 입력 존재로 ⑫ 옵티마이저 상수 `SFT_OPT_V1` ⑬ preflight 걸음 = max(20, T/50), 일정 칸은 점검 대조 밖, 점검은 (자료·모델 모양·방식)마다 ⑭ 공용 엔진 `packages/pmodel-train`(cpt 는 지금 고치지 않음 · LoRA 모듈 한 번) ⑮ `sft.lora_arm.grad_accum` 이름 유지(뜻 = 걸음당 기록 수) ⑯ `seq_len` 제안 8,192(갈래 사이 고정 `max_input_tokens` 와 같게). 〔판 2 — S0b〕 ⑩ 은 대체(사람 결정 D2-0597 — 생성 채점 정식) ⑰ 다턴 손실 가림의 둘째 자 = 자리표 차분(기록 전체 렌더 · 사용 영역 밖 표지 · 대조는 문자 구간, 토큰 변환은 두 자가 함께 쓰는 한 함수 — 감사 TC2) ⑱ C 의 정식 멈춤 기준 = 조각 사슬(`train-part` → eval 생성 채점 → 다음 조각 시작 전 판정 · 조각 끝은 입력으로 · 일정은 전체 T 하나) · 새 타입 `sft_state` · 판정 결과는 logs, measure 는 측정값만 · 학습 안 probe 는 보고만 ⑲ 경보 파라미터를 `alarm_points`(정체 안)·`alarm_judge`(cache_ignore)로 가름 — 감사 TC3 ⑳ 파일럿 대조 열쇠 `pilot_digest` 에서 시드를 뺌(파일럿 하나가 시드 둘 확인) — 감사 TC4 ㉑ 짧은 B0 두 벌(전체·LoRA)이 2×2 의 비교 행 · 학습 곡선 짝 = 짧은 B0 전체 — 감사 TC7·TC11 ㉒ LoRA 모듈 자리 = `packages/pmodel-train`(조율자 선택 D2-0597).

## 25. v1 · 선행 연구(D2-0054 — v1 코드 `dsm/pipeline/stages/s11_finetune/run.py`·`dsm/tools/train/data.py` 는 이 회차가 읽음, 구현 회차가 다시 직접 읽음)

- **가져옴**: 고정 묶음 + 바퀴마다 순서만 섞기(`data.py` 「fixed_pack_shuffled_each_epoch」 — 이 계약은 기록 순서를 바퀴마다 sha 로 섞음) · 학습률 탐침 표를 사람이 보고 값을 적는 흐름(`sft_pilot` 의 lr_sweep — 「train.lr 은 사람이 적는다」) · 응답에만 손실(v1 본 지시학습 37.2% ㉡ — 원인 아님으로 판정, 분석 §3.3 S9).
- **버림**: 채팅 틀 없이 `질문\n답` + eos 로 묶은 파일럿 렌더(`_pack_sft`) · 경계 마스킹 없는 묶음(`boundary_masking: false` — 분석 S10 「확인 못 함」) · 저장 때 생성 설정·모델 설정 토큰 값 덮어쓰기(분석 §3.5) · 멈춤 기준 없는 긴 지시학습(공식 지시 위 1e-5·2바퀴 −6~−12%p ㉡ S7) · 기반·지시 출발을 같은 학습률로.
- **선행 연구 비교(원칙 11 — 숫자는 옮기지 않고 관행만)**: Tülu 3 의 지시학습(응답만 손실 · 묶음 · 손실 합 정규화를 장 수 무관하게 — 이 계약의 전역 토큰 평균과 같은 동기) · TRL 의 `assistant_only_loss`(`{% generation %}` 표시 틀로 응답 구간을 얻음 — D2-0045 와 같은 방식, 이 계약은 접두 차분으로 한 번 더 대조) · 「LoRA Without Regret」(LoRA 의 알맞은 학습률은 전체 학습보다 크다 — Q2-221·Q2-226 의 근거 문단에 씀, 수치는 researcher 확인 대상) · SDFT·RL's Razor(출발 분포와의 격차가 클수록 잊음 — 분포 격차 기록 §8.3 의 까닭).


## 26. 구현 회차 S1(2026-11-21 · tool-builder) — 구현 절

> 범위: `tools/sft/`(tool.toml·생성 `[parameters]`·pyproject·README) · 공용 엔진 `packages/pmodel-train` 첫 사본(판 tr-1 — cpt 엔진을 읽어 복사, **cpt 소스 불변**) · `train` 전체 학습 경로 · 틀 옮기기 · 생각 끔 렌더 · 손실 가림(표 `TPL_MARKS_V1` + 자리표 차분 이중 대조) · 기록 경계 주의 차단 패킹 · 넘는 기록 빼고 셈 · 재개 · 내보내기(§10 1~5·7) · types.toml `sft_trace`·`training` 칸 주석·`checkpoint_lora` 「쓰지 않음」. 경보·파일럿·점검·LoRA·`train-part`·`init_points` 는 S2~S4.

### 26.1 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s11_finetune/run.py`·`dsm/tools/train/{data,run}.py` 직접 읽음)

| 갈래 | v1 의 것 | 이 도구 |
|---|---|---|
| 가져옴 ① | 고정 묶음 + 바퀴마다 순서만 섞기(`data.py` fixed_pack_shuffled_each_epoch — `random.Random(f"{seed}:{epoch}")`) | 바퀴 순서 `sha256("<seed>:<e>:<id>")`(규칙 sft-order-1 — 파이썬 난수 구현에 달리지 않게) |
| 가져옴 ② | 학습률은 사람이 적음(`lr is None` → 멈춤 — D-0525) | `lr`·`records_per_step` null → `param_value_missing`(기본값으로 대신하지 않음) |
| 가져옴 ③ | 토큰 회계 = 실제 input_ids 길이 합(시퀀스 × seq_len 아님) | `sft.tokens.total`·`tokens_seen` = 학습한 걸음 기록 토큰 합(채움 제외) |
| 버림 ① 〔사고〕 | `_pack_sft`: 채팅 틀 없이 `f"{q}\n{a}" + eos` | 틀 출처의 공식 틀 렌더(생각 끔) — 평가 render-7 과 같은 프롬프트(§4.2 검사) |
| 버림 ② 〔사고〕 | `ids = ids[:seq_len]` — 넘는 기록을 **말없이 잘라** 답 줄 없는 표적 | 넘는 기록은 빼고 셈(`sft.records.too_long`) · 몫 0.5% 넘으면 `records_too_long` |
| 버림 ③ 〔10월 판 코드 — 〔판 6 — D2-0662 ④ N6〕 v1 실행 판의 사고 아님〕 | 저장소 안 10월 판(`dsm/tools/train/` — 2026-10-01~07) 코드: `labels = input_ids` 전부(응답만 손실 아님) · `tok.pad_token = tok.eos_token` 뒤 `attention_mask = (ids != pad_id)` — 문서 끝 eos 자리를 패딩으로 가림. **v1 실행 판(2026-11-17~20 로그)은 응답에만 손실**(「손실 가림막 37.2%」·「손실 답에만 건다 22.4%」 ㉡ 분석 `docs/research/2026-11-23_v1-sft-deep-analysis.md` §1.1)이었으므로 v1 교훈(실행 결함)으로 세지 않음 · 패딩 eos 가림은 실행 판에서 확인 못 함 | 손실 = 표시 구간(응답 + 턴 끝)만 · 가림·주의를 패딩 id 비교로 만들지 않음(시퀀스 하나씩, 채움 없음 — 위치 번호로 기록 경계) |
| 버림 ④ 〔사고〕 | `boundary_masking: false`(묶음 안 예제 사이 주의 차단 없음 — 분석 S10 「확인 못 함」) | 기록 경계 주의 차단 + 학습 전 자기 점검 둘(어긋나면 학습하지 않음 — `param_value_not_implemented`): **경계 차단 비율**(앞 기록 토큰을 바꿨을 때 뒤 기록 은닉 상태 변화 ≤ 1e-3 × 경계 없음 변화 — 크기와 무관한 자) · **패킹 동일성**(이어 붙인 손실 = 기록별 합, 상대 2e-3). 손실 비교만 두면 무작위 작은 모델에서 위치 번호를 다시 세지 않는 누수 사본이 통과함(음성 대조로 확인 — 로짓이 평평해 차가 문턱 아래) |
| 버림 ⑤ | `trainer.save_model` + `tok.save_pretrained`(생성 설정·모델 설정 토큰 값을 토크나이저 값으로 덮어쓴 경고 — 분석 §3.5) | 틀 출처의 `generation_config.json`·`tokenizer/` 바이트 복사 · 사후 검사 `checkpoint.eos_preserved`·`sft.turn_end_eos`·`sft.config_tokens_unchanged` |
| 버림 ⑥ | 공용 계약·상태 전이·`Path(__file__)` 기준 실제 루트·모래상자 lr 덮어쓰기 env | 입력은 파라미터 참조만 · 시험 손잡이는 knobs.py 한 자리(`sft.test_knobs` 표지) |

v1 교훈(한 줄씩): 「정지 규칙의 판정 재료가 하류에 있으면 기계가 판정할 수 없다」(`dsm/.claude/agent-memory/stage-designer/feedback_stop_rule_design.md` — §8.1 조각 사슬이 판정 재료를 입력으로 받는 까닭과 같음) · gemma4 래퍼를 Causal LM 으로 열면 **오류 없이 난수 초기화**(`dsm/tools/train/run.py` 주석 — 이 도구는 `output_loading_info` 의 빠진 가중치를 크게 알림, cpt 와 같음).

### 26.2 설계 범위 안의 결정(S1 — 장부 「설계 범위 안의 결정」 재료)

> 〔판 3 — S1b〕 아래 3(검사 순서 → §19 음성 대조 문안)·5(`template.turn_end_eos` → §13)·6(`records_requires` 판정 → §13)·7·11(`limit`·`headroom_share` → §12)·10(`step_seconds` → §14)·12(공통 measure → §15)·13(`records.no_special_tokens` → §13)은 계약 본문으로 옮겼다 — 겹치면 본문이 정본.

1. **표시 틀 만드는 법**: 공식 틀의 assistant 가지에서 머리만 내고 응답 글을 `gen_content` 로 옮겨 **한 생성 표시 구간**(응답 글 + 도구 호출 + `<|im_end|>`) 안에서 냄 — jinja 표시는 제어문 경계를 넘지 못하므로. 첫 가지(마지막 질문 뒤 빈 생각 구간)는 공식 틀처럼 `lstrip('\n')`. 글이 바뀌지 않음은 기록마다 이중 대조 ① 이 확인. 파일 `rules/tpl_marks_v1-a55ee1b1.jinja`(sha 822f3d46…) · 표 `rules/tpl_marks_v1.json`(열쇠 a55ee1b1…, 턴 끝 글 `<|im_end|>`).
2. **렌더 둘**: 공식 렌더 = transformers `apply_chat_template`(평가 eval 과 같은 함수) · 표시 틀 렌더 = 이 도구 안의 판 고정 jinja 샌드박스(transformers 와 같은 설정 — trim_blocks·lstrip_blocks·loopcontrols·tojson·raise_exception, 표시 구간 기록 확장은 이 도구의 사본). 두 렌더가 갈라지면 ① 이 잡음.
3. **검사 순서(기록마다)**: 꼴(roles·생각 표지·자리표 표지·빈 응답) → ① 표시 글 = 공식 글 · 구간 수 = assistant 턴 수 · 구간 끝 = 턴 끝 글 → §4.2 접두(G ⊑ R 이고 **표시 틀의** 마지막 응답 시작 = len(G)) → ② 자리표 차분 = 표시 구간 → 토큰 가림. 그래서 표시 **시작**을 옮긴 사본·빈 생각 구간을 표시 안에 넣은 사본은 `template_not_prefix`, 표시 **끝**을 턴 끝 앞으로 옮긴 사본은 `mask_mismatch`(§19 시험 문안 「표시 하나를 옮긴 사본 → mask_mismatch」는 끝 표시를 옮긴 경우에 해당 — 시작 표시를 옮기면 접두 검사가 먼저 잡음).
4. **기록 꼴 넓힘**: messages 의 칸은 role·content 만(그 밖 칸 — `reasoning_content`·`tool_calls` — 은 렌더를 바꾸므로 `records.roles` 로 거부). 자리표 표지(U+E000·U+E001)는 `template.mask_agrees` 줄의 `input_invalid`.
5. **시작 전 검사 한 줄 더함 `template.turn_end_eos`**: 틀 출처 `model/generation_config.json` 끝 목록에 턴 끝 토큰이 없으면 시작 전에 `input_invalid`(사후 검사 `sft.turn_end_eos` 와 같은 조건 — 긴 학습 뒤에 발견하지 않게).
6. **`inputs.records_requires` 의 판정**: manifest 에 사후 검사 결과 목록이 없으므로(사후 검사가 모두 통과해야만 manifest 를 씀 — D2-0048) 「생산자 = mix(그 requires 일곱을 postcheck 로 선언한 도구)이고 measure `mix.shares` 가 모두 ok」로 확인.
7. **길이 초과 몫의 분모 = 몫 표집 안 기록**(표집 밖은 학습 대상이 아님). `limit` = 걸음 상한(일정은 전체 T 기준).
8. **토큰 캐시**: 시작 전 검사의 전수 렌더·가림이 쓰는 기록의 토큰·가림을 부분 산출 폴더 `_partial/sft-tok/<서명 16자>/`(ids.i32 · mask.u8 · index.json, 완료 표지)에 씀 — 학습(순위마다)은 mmap 으로 읽음. commit 뒤 지움.
9. **분할 경로**: 한 루프(`engine._loop`)를 한 장·순위 프로세스가 같이 부름. 장마다 시퀀스 수가 다르면 모자란 장은 표지 없는 채움 순전파(집합 연산 수를 맞춤 — 기울기 0). 걸음 손실·기울기 = 걸음 손실 대상 토큰 수로 나눔(× world — FSDP 가 장 사이 평균).
10. **걸음 시간은 trace 밖**(`logs/step_seconds.json`) — §14 의 trace 줄 칸 목록에 `step_seconds` 가 있으나 실행마다 달라 trace 바이트 결정성·재개 바이트 같음을 깸(D2-0576 ② 와 같은 규칙, 계약 질문 ②).
11. **장비 파라미터 이름 `headroom_share`**(cpt 와 같은 이름·같은 배선 — config `compute.train_memory_headroom_share`). `params_digest` 는 `limit` 도 뺌(같은 학습의 앞부분).
13. **기록 검사 한 줄 더함 `records.no_special_tokens`**(data-engineer 독립 검증 지적 — 2026-11-21): 기록 글(모든 턴)에 틀 출처 토크나이저의 특수 토큰 글(special 추가 토큰 — `<|im_end|>`·`<|im_start|>`·`<|endoftext|>` …)이 있으면 `input_invalid`. 글자 그대로 두면 진짜 특수 토큰으로 토큰화돼 응답 중간 턴 끝을 손실로 가르치거나 사용자 글이 턴을 주입함(가림 대조는 문자 구간 위라 이 길을 못 봄). 생각 표지 `<think>` 는 `records.no_think`, 비특수 추가 토큰 `<tool_response>` 는 틀이 따로 다룸(§4.3 — 접두 검사).
12. **공통 measure 다섯**(`sft.sample`·`sft.extrapolated_full`·`sft.test_knobs`·`sft.wall_seconds`·`sft.peak_rss_mb` — spine 이 읽는 공통 이름, §15 목록 밖).

### 26.3 실측(㉠ 2026-11-21 — HF 캐시 판 고정 토크나이저 파일)

- **기반·지시 짝의 어휘가 같지 않다**: Qwen3 4B·8B·14B 세 짝 모두 지시 판 `tokenizer.json` 에 추가 토큰 넷(`<tool_response>` 151665 · `</tool_response>` 151666 · `<think>` 151667 · `</think>` 151668)이 더 있고 기반 판에는 없다(`config.json` vocab_size 는 둘 다 151,936 — 그 id 의 임베딩 행은 기반에도 있음). §4.1 「짝은 이 조건을 만족한다」는 사실과 다르고, `edges.chat_source_vocab` 를 글자 그대로 구현하면 실제 B0·B1·2×2·학습 곡선이 모두 `chat_source_mismatch`(다른 id 4개)로 멈춘다 — 계약 질문 ①(시험 `test_real_pair_vocab_differs` 가 이 사실을 고정). S1 의 종단 시험은 기반 fixture 의 `tokenizer.json` 을 지시 판 바이트로 맞춘 합성본으로 돈다. → 〔S2〕 D2-0604 ① (a) 포함 검사로 해소 — 시험을 `test_real_pair_vocab_inclusion_passes` 로 뒤집고 종단 시험도 실제 기반 판 토크나이저로(§27.2 1).
- 렌더(지시 8B 틀): 다섯 턴 기록에서 앞 assistant 턴 응답 + `<|im_end|>` 가 손실, 사용자·시스템 턴의 `<|im_end|>` 는 손실 밖 · 마지막 응답 앞 줄바꿈은 틀이 지움(`render_trimmed`) · 앞 턴 응답이 줄바꿈으로 시작하면 머리 줄바꿈과 한 토큰(`\n\n`)으로 묶여 경계 걸친 토큰 1 · 마지막 사용자 글이 `<tool_response>…</tool_response>` 면 `template_not_prefix` · 판 1 ② 규칙 사본은 한 턴에서 맞고 다턴에서 어긋남.
- CPU 작은 모델(어휘 151,936 · hidden 16 · 층 2, 기록 40 · R 4 · 2바퀴 = 20걸음): 첫 손실 11.930(= ln 151,936) · 패킹 동일성 상대 4.7e-7 · 경계 차단 비율 점검 켬 0.0 · 끔 0.164(누수 사본은 켬 = 끔 0.164 → 거부) · 응답 토큰 몫 0.382 · 채움률 0.706(seq_len 256) · 벽시계 약 20초.

### 26.4 GPU 시험 대기(장비 확정·GPU 허용 회차)

실모델(Qwen3 8B) 한 장 bf16 학습 몇 걸음 · 두 번 돌려 가중치 sha 같음(CUBLAS 결정 조건 포함 — CPU 시험은 결정 조건 ① 이 뜻 없음) · 재개 바이트 같음(한 장) · 분할 8장 손실 곡선 허용오차 · 패킹 동일성 점검이 실제 Qwen3 의 sdpa·flash 경로에서 통과하는지 · 처리량(작은 R 에서 MFU — §18) · 메모리 식 ±30%(preflight ⑦ 은 S2).


## 27. 구현 회차 S2(2026-11-21 · tool-builder) — 구현 절 + S1 계약 질문 처리분(D2-0604 ①②)

> 범위: 명령 `preflight`(산출 report — 새 타입 `sft_preflight`, 점검 ①~⑨ · 학습 계획 `plan.json`) · train 의 선택 제어 입력 `preflight`(`edges.preflight_same`) · preflight 의 선택 제어 입력 `probe`(`edges.probe_same` — 점검 ⑨) · 공용 엔진 `packages/pmodel-train` 판 tr-2(망각 문항 채점 `forget`·`probescore` — cpt `forget.py`·`engines/watch.Watcher._score` 를 읽어 복사, **cpt 소스 불변**) · `edges.chat_source_vocab` 를 어휘 포함 검사로(D2-0604 ① (a)). LoRA 경로(⑧ 의 실제 점검)는 S3, train 의 조기 신호 채점·경보·파일럿은 S4.

### 27.1 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s11_finetune/run.py`·`stage.yaml` 다시 읽음)

| 갈래 | v1 의 것 | 이 도구 |
|---|---|---|
| 가져옴 | 없음 — v1 지시학습에는 출발 전 점검이 없었다(`sft_pilot` 의 학습률 3점 탐침이 본 학습 전 유일한 시범 — S1 표 「가져옴 ②」) | — |
| 버림 〔사고〕 | 점검 없이 바로 본 학습: 묶음 경계 주의 차단 여부를 끝내 확인하지 못함(분석 S10) · 저장이 생성·모델 설정 토큰 값을 덮어쓴 것을 학습 뒤에야 경고로 봄(분석 §3.5) · 채팅 틀 없는 렌더(`_pack_sft`)가 평가 렌더와 갈렸음 | 본 학습과 같은 설정으로 20걸음 남짓 학습해 ④(경계)·⑥(내보내기 꼴 + 평가 render-7 프롬프트 = 학습 렌더 접두)를 **학습 전에** 확인, 하나라도 실패하면 산출 없음 → 본 크기 단계는 승인된 점검만 받음 |

### 27.2 설계 범위 안의 결정(S2 — 장부 「설계 범위 안의 결정」 재료)

1. **어휘 포함 검사(D2-0604 ① (a))** — `checks.vocab_inclusion`: 출발 어휘의 모든 토큰이 틀 출처에 같은 id 로 있고, 틀 출처에만 있는 토큰(더한 토큰)의 id 는 출발 `config.json` vocab_size 미만이며 출발 어휘의 어떤 id 와도 겹치지 않음(다른 토큰의 임베딩 행을 빌리지 않음). `config vocab_size 같음`·`model_family`·`declaration.arch` 같음은 그대로 둠(§4.1 의 다른 조건 — 포함은 토큰 대응 조건만 대체). 더한 토큰이 있으면 시작 전 검사 알림에 수와 id 범위를 적음. 실측 ㉠: Qwen3 4B·8B·14B 세 짝 모두 문제 0 · 더한 토큰 넷 `<tool_response>`·`</tool_response>`·`<think>`·`</think>`(id 151665~151668) · 반대 방향(지시 → 기반 틀)은 「출발 어휘의 토큰 4개가 틀 출처에 없음」.
2. **step_seconds 는 logs 로(D2-0604 ②)** — S1 이 이미 `trace` 산출의 `logs/step_seconds.json` 으로 옮겨 둔 것을 확인(trace 줄 칸에 없음 · types.toml `sft_trace` 주석 같음). preflight 도 같은 자리(`logs/step_seconds.json`).
3. **점검 걸음** `PREFLIGHT_STEPS_V1 = min(T, max(20, ⌈T ÷ 50⌉))`(표본이면 `limit` 까지) · 2 걸음 미만이면 `param_invalid`(⑤ 가 걸음 둘 이상 필요).
4. **⑤ 재개 걸음 k** = n ≥ 6 이면 n − 3, 아니면 ⌈n ÷ 2⌉(저장 간격 k 의 배수가 마지막 걸음 전에 k 하나만 오게 — 최근 둘만 두는 정리에 지워지지 않게). 1 회는 걸음 k 에 재개 상태를 쓰고, 2 회가 그 상태에서 k+1…n 을 다시 돌려 trace 줄(손실·기울기 노름·학습률)을 대조 — 한 장 · 결정 조건 켬이면 바이트 같음, 아니면 손실 상대 2e-3.
5. **② 의 기준** = 걸음 1 의 기록을 **하나씩 따로** transformers 순전파 + labels(공용 엔진 감싼 모듈의 `ref` 경로 — 융합 손실·합 경로를 거치지 않음)로 잰 손실 합 ÷ 손실 대상 토큰 수. 학습 경로의 걸음 1 손실(이어 붙인 시퀀스 · 학습 손실 경로)과 상대 2e-3. 분할이면 기록을 순위마다 나눠 모두 같은 횟수 순전파(모자란 순위는 버리는 순전파) 뒤 합침.
6. **③ 분포 격차 표본** = 쓰는 기록(몫 표집 안 · 길이 안)을 `sha256("<seed>:gap:<id>")` 순 앞 2,000 — ② 와 같은 기준 함수로 손실 대상 토큰당 평균 NLL. 판정 없이 「보고」.
7. **④** = 엔진의 학습 전 자기 점검 둘(패킹 동일성 상대 2e-3 · 경계 차단 비율 ≤ 1e-3 — S1)의 결과를 옮겨 적음. 엔진이 그 점검에서 멈추면 preflight 는 `preflight_check_failed`(항목 `preflight.④`)로 알림(학습 명령은 S1 그대로 `param_value_not_implemented`). 묶음에 기록이 둘 미만이라 잴 수 없으면 「보고」.
8. **⑥** = 걸음 n 가중치를 작업 자리(부분 산출 폴더 `export/`)에 내보내고 학습 명령과 같은 함수로 틀 출처 바이트·`checkpoint.json` 을 실은 뒤 §10 검사(`final_problems` — 1~5·7, LoRA 6 은 S3)를 돌림 + 내보낸 토크나이저로 고정 시험 문항 하나(지어낸 글)를 `Renderer.analyze` — render-7 프롬프트(생각 끔 · `add_generation_prompt`) ⊑ 학습 렌더이고 마지막 응답 시작 = 그 길이.
9. **⑦** = 메모리 실측은 GPU 장치에서만(CPU 시험은 「보고 — 메모리 실측 없음」) · tok/s = 둘째 걸음부터 토큰 합 ÷ 걸음 시간 합 · MFU = 6P × tok/s ÷ (G × `gpu_peak_tflops` × 10¹²) · 디스크 = 본 학습 어림(보고만). **MFU 「낮음」 표시는 문턱이 계약에 없어 값만 보고**(`mfu_low_flag` = null — 계약 질문 ①).
10. **⑧** = 전체 학습은 「해당 없음 → pass」, LoRA 는 시작 전 검사가 `param_value_not_implemented` 로 거부(S3 대기 — 상세 칸에 「S3 대기」).
11. **⑨** = probe 를 받으면 1 회 첫 걸음 전 init 가중치로 채점(공용 엔진 `probescore.score` — 학습 뿌리 모듈·autocast bf16·캐시 끈 호출) → `forget.check_5b`(cpt ⑤b 와 같은 함수 — 일치율 ≥ 0.99 · 경보 평균 차 ≤ 0.2%p · **개발 기출 차 ≤ 0.2%p** 포함). 받지 않으면 「보고」.
12. **report.json** = `{checks{①…⑨}, measures{sft.preflight, sft.throughput, sft.loss, memory_estimate_gb}, inputs{records, init, chat_source}, params_digest, equipment}` — `equipment` = `edges.preflight_same` 의 대조 칸 전부(init `model/config.json` sha256 · 틀 출처 `tokenizer_line` · seq_len·records_per_step·num_gpus·training_method·lora·fused_loss·activation_checkpointing·dtype). 계약 §11 의 「모델 모양·줄」 두 칸을 equipment 안에 둠(따로 칸을 늘리지 않음). 일정 칸은 대조하지 않음.
13. **판정 한 곳** `preflight.judge` — 사후 검사 `sft.preflight_recompute` 가 measure `sft.preflight.detail` 에서 같은 함수로 다시 내 report·measure 의 checks 와 같은지 · fail 없음 · inputs·params_digest·equipment 를 파라미터·입력에서 다시 셈 · plan.json = measure `sft.plan`.
14. **명령 맞춤 `params.command_fit`** — preflight: `gpu_peak_tflops` 필수(`param_invalid`) · `preflight` 입력 안 받음. train: `gpu_peak_tflops` 안 받음(`param_invalid`) · `probe` 는 `param_value_not_implemented`(S4). tool.toml `[[consumes]] probe` 의 commands = `["preflight"]`.
15. **새 파라미터** `preflight`·`probe`(기본 null 이면 params 해시에서 빠짐 — 받지 않은 train 의 열쇠는 S1 과 같음) · `gpu_peak_tflops`(cache_ignore). **새 measure** `sft.preflight`·`sft.plan`(학습 명령은 null — cpt 와 같은 자리, §15 목록 밖 더함). 시험 손잡이 `loss_scale:<배율>`(② 음성 대조) · `probe_rotate`(⑨ 음성 대조).
16. **공용 엔진 tr-2** — `forget.py` = cpt `forget.py` 에서 `read_probe`(도구 runtime 의 샤드 읽기에 기댐) 와 쓰지 않게 된 `import json` 만 뺀 사본(시험이 본문 바이트 대조) · `probescore.py` = cpt `Watcher._score` 를 함수 하나로. `read_probe` 는 sft `probe.py` 가 같은 읽기로 둠.

17. **data-engineer 독립 검증 뒤 고침(2026-11-21)**: ① 판정은 길이 초과 몫 칸이 없으면 통과로 읽지 않음(없음 ≠ 0) · `edges.preflight_same` 은 승인 점검의 equipment 칸이 빠지면 null 과 같다고 보지 않고 「다른 칸」으로 셈(빠진 `lora` 칸이 이 run 의 null 과 같아 통과하던 문) · 엔진 실패 문구의 단계 표시를 「1 회 — init 측정·걸음 1…n 학습」「2 회 — 상태 k 에서 재개」로.

### 27.3 실측(㉠ 2026-11-21 — CPU 작은 무작위 Qwen3 · 기록 40 · R 4 · 2바퀴 = T 20 = 점검 걸음 20)

- 점검표: ① pass · ② pass(첫 걸음 11.93019 대 기준 11.93018, 상대 4.8e-7) · ③ report(출발 응답 NLL 11.931 = ln 151,936 — 무작위 모델) · ④ pass(패킹 상대 4.7e-7 · 경계 차단 켬 0.0 대 끔 0.164) · ⑤ pass(k = 17, 바이트) · ⑥ pass(문제 0 · 고정 문항 접두 102자) · ⑦ report(CPU — 메모리 실측 없음, tok/s 530.8) · ⑧ pass(전체 학습) · ⑨ report(probe 없음). 학습 계획: 토큰 6,504 · 응답 몫 0.382 · 채움률 0.706 · 저장 몫 0.0011. 벽시계 약 30초.
- 지시 출발 + 망각 문항(합성 72줄 — 일반 감시 48·개발 감시 24, 기준 = 묶음·채움 없는 독립 구현 `tests/probe_ref.py`): ⑨ 일치율 1.0 · 경보 평균 차 0.0 · 개발 기출 차 0.0 · 채점 0.2초.
- 음성 대조(모두 산출 없음 · `preflight_check_failed`): 손실 배율 1.01 → ②(상대 1.0e-2) · 위치 번호를 다시 세지 않는 사본 → ④(경계 차단 켬 = 끔 0.201) · 옵티마이저 상태를 빼고 재개 → ⑤(걸음 5·6 손실 다름) · 끝 토큰 지움 → ⑥(`checkpoint.eos_preserved`·`sft.turn_end_eos`) · 보기 로그 확률 한 칸 돌림 → ⑨(일치율 0.0). 승인 점검 대조: 같은 설정 통과 · 일정 칸(lr·epochs)만 다름 통과 · seq_len 다름 → `preflight_mismatch`. probe 대조: 다른 init · 다른 토크나이저 계보 · render-1 → `edges.probe_same` 의 `input_invalid`.

### 27.4 계약 질문(contract-designer 몫 — 이 회차는 고치지 않음)

1. **⑦ MFU 「낮음」 표시 문턱이 없다** — §11 ⑦ 「낮으면 원인 확인 필요 표시」의 문턱 값이 계약·config 어디에도 없음. 선택지 (a) cpt 와 같은 값(config `cpt.training.preflight.mfu_report_below`)을 sft 도 파라미터로 읽음 (b) sft 전용 config 키 (c) 표시 없이 값만(지금 구현). 추천 (a) — 같은 장비·같은 엔진이라 같은 문턱이 자연스럽고 사람 변수 하나로 끝남.
2. **`edges.probe_same` 의 「tokenizer_line = 산출 줄」은 기반 출발 probe 를 늘 거부한다** — eval 이 기반 모델로 낸 probe 는 기반 토크나이저 줄·render-1 인데 산출 줄은 틀 출처(지시) 줄. 선택지 (a) 계약에 「probe 는 공식 지시 출발만」 명시 (b) 기반 출발이면 init 줄과 대조. 추천 (a) — 조기 신호·⑨ 는 C 갈래만 쓰고(§8.1) 기반 출발은 파일럿 확인(§8.2)이 맡음.
3. **§4.1 문안 갱신** — D2-0604 ① (a) 포함 검사(이 회차 구현)로 「어휘가 같아야」·「이 조건을 만족한다고 보며」 문장과 §16 `chat_source_mismatch` 회복 문구(「다른 id <n>개」)를 고쳐야 함. config vocab_size·계열·구조 같음은 그대로 둔 것을 문안에 함께.
4. **① 의 실패 경로** — 혼합 전수 틀 점검은 시작 전 검사(`records.*`·`template.*`)가 먼저 돌아 실패하면 `input_invalid`·`template_not_prefix`·`mask_mismatch`·`records_too_long` 으로 멈춘다(산출 없음은 같음). 그래서 report 의 ① 은 늘 pass 이고 `preflight_check_failed ①` 은 나오지 않음 — §11 「하나라도 실패하면 preflight_check_failed」 와 오류 이름이 다름. 선택지 (a) 지금대로(더 구체적 오류 이름) 문안에 적음 (b) preflight 명령만 ① 실패를 `preflight_check_failed` 로 바꿔 냄. 추천 (a).
5. **⑨ 조건에 개발 기출 차 ≤ 0.2%p 포함** — §11 ⑨ 문안은 일치율·경보 평균 차 둘이지만 「cpt §15.9 ⑤b 와 같은 조건」이고 cpt C5 가 개발 기출 차를 설계 범위로 더했으므로 같은 함수를 씀. 문안에 셋째 조건을 적을지.

6. **어휘 포함 검사는 토큰 → id 만 본다**(data-engineer 지적) — merges·pre_tokenizer·normalizer 가 다른 사본도 통과. 실제 세 짝은 `vocab.json`·`merges.txt` 바이트가 같고 한국어 20만 자 인코딩 id 열이 같음(㉡ data-engineer 측정 — 보고서 /home/knpu/.claude/jobs/e23e1d7f/tmp/de/ 스크립트로 직접 확인). §4.1 에 한계로 적을지 · 토크나이저 바이트 대조를 더할지. 그리고 기반 판의 더한 id(151665~151668) 행은 학습되지 않은 상수 행(같은 곳 측정)이라 기반 출발에서 생각 끔 틀의 빈 생각 구간이 입력으로만 들어감 — 손실 밖이지만 첫 걸음 분포 격차(③)에 보일 수 있음을 §4.1 에 적을지.
7. **⑨ 에서 경보 평균 차·개발 기출 차가 둘 다 없으면(평균에 드는 벤치·개발 부분 없음) 일치율만으로 통과** — cpt `check_5b_pass` 와 같은 식(공용 사본이라 sft 만 바꾸지 않음). 막을지는 cpt·sft 함께 정함.

### 27.5 GPU 시험 대기

실모델(주 모델 Qwen3 8B — 기반 출발 + 짝 지시 틀) preflight 한 번: ⑦ 장당 최대 메모리 실측 대 식 ±30% · tok/s·MFU(작은 R 에서 통신 몫 — §18) · ⑤ 한 장 바이트 같음(CUBLAS 결정 조건 포함) · 분할 8장 ⑤ 허용오차 · ② 가 실제 sdpa·flash 경로·융합 손실에서 상대 2e-3 안 · ⑨ 를 eval 이 낸 실제 forgetting_probe(render-3)와 대조 · 학습 계획의 예상 장비 시간 대 실제 본 학습.


## 28. 구현 회차 S3 = S-lora(2026-11-21 · tool-builder) — 구현 절

> 범위: `training_method = lora`(§6.2) · 파라미터 `lora`(S1 부터 있던 칸 — 기본 null, 정체 불변) · `final` = 병합 가중치 `model/` + `adapter/`(PEFT 꼴) · 재개 = 어댑터·옵티마이저·난수만 · 시작 전 `params.lora_fit`·LoRA 메모리·디스크 식 · 종료 `sft.lora_merged`·`sft.lora_adapter_shape`(§10 ⑥) · measure `sft.lora` · preflight ⑧ 병합 동일성(「S3 대기」 풂)·⑦ LoRA 근사 MFU · 공용 엔진 사본 tr-2 → **tr-4**. 계약 본문은 고치지 않았다.

### 28.1 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s11_finetune/run.py`·`dsm/tools/train/` 와 `s08_select/stage.yaml` 다시 읽음)

| 갈래 | v1 의 것 | 이 도구 |
|---|---|---|
| 가져옴 | 없음 — v1 지시학습에는 LoRA 경로가 없었다(`s11_finetune`·`tools/train` 에 lora·peft 없음 ㉠ grep). 사전학습 쪽 G-lora 갈래도 D-0259[7]·D-0265 로 뺐다(`s08_select/stage.yaml`) | 출발 설정은 사람 사전 파일럿(docs/research/2026-11-21_user-pilot-qwen3-4b-lora.md)·D2-0597 |
| 버림 | 없음 | — |

### 28.2 설계 범위 안의 결정(S3 — 장부 「설계 범위 안의 결정」 재료)

1. **LoRA 모듈은 다시 짓지 않음(D2-0611)** — `lora.py` 는 cpt C-lora 가 지은 tr-3 본문 그대로(시험 `test_lora_module_is_the_shared_copy` — sft 사본 = cpt 사본 = 정본 바이트). 대상 층 규칙·A 초기값 흐름·B = 0·PEFT 꼴·병합 허용식·메모리 몫 식 모두 그 모듈.
2. **공용 엔진 tr-4 = 재개 상태·내보내기(`state.Checkpointer`)에 LoRA 칸** — sft 는 S1 부터 공용 `Checkpointer` 를 쓰는데 tr-3 의 그것에는 LoRA 칸이 없었다(cpt 는 자기 `engines/state.py` 에 같은 규칙을 둠). cpt C-lora 의 `engines/state.py` LoRA 부분(한 장 model.pt 에 A·B 만 · DCP `ignore_frozen_params` + A·B 열쇠만 다시 거름 · 불러올 때 strict 끔 · `write_lora` 병합 + 어댑터 · 지점 내보내기 LoRA 갈래)을 읽어 옮김(cpt 소스 불변). `lora` 칸이 없으면 tr-3 와 같은 동작. 시험 손잡이(배율 빠짐)는 도구 env 를 읽지 않게 `lora.break_no_scale` 칸으로 받음. **cpt 사본은 tr-3 그대로**(cpt 는 이 `Checkpointer` 를 쓰지 않음 — 뒤처짐은 보고만).
3. **동결 기반 = bf16 고정**(§6.2 ② 글자 그대로 — sft 는 계산 자료형 파라미터가 없음). 그래서 한 장 경로에서도 임베딩·정규화가 bf16 저장이라 **LoRA 의 첫 걸음 손실은 같은 run 의 기반 손실과 같지만(점검 ② 상대 2.1e-8 ㉠) 전체 학습 run(fp32 주 가중치)의 첫 손실과는 bf16 저장 반올림만큼 다름**(상대 7.2e-6 ㉠ — cpt C-lora (다) 와 같은 현상).
4. **옵티마이저 상수** = `SFT_OPT_V1` 그대로 — 가중치 감쇠가 이미 0.0 이라 D2-0611 조율자 선택(LoRA 어댑터 감쇠 0)을 바꿀 것 없이 만족. 옵티마이저·기울기 자르기 대상 = 어댑터 매개변수만(전체 학습은 이전과 같은 목록 — 바이트 그대로).
5. **분할 경로** — 어댑터는 `fully_shard` 전에 닮(모든 순위 같은 A). 층 묶음 하나에 동결 bf16·어댑터 fp32 가 섞여 분할됨(cpt 와 같음 — FSDP2 는 학습 매개변수 자료형만 맞으면 됨).
6. **점검 ⑧ 의 묶음 = 걸음 n(마지막 걸음)의 기록 R 개, 기록마다 따로** — (가) 학습 엔진의 어댑터 단 모델 · (나) 내보낸 병합 가중치를 새로 올린 모델(매개변수 bf16 + autocast — 학습 쪽 동결 bf16 + autocast 와 같은 꼴), 둘 다 ② 와 같은 기준 함수(transformers 순전파 + labels — 응답 토큰만). 상대 `LORA_MERGE_REL_TOL = 2e-3`. 전체 학습은 「해당 없음 → pass」, LoRA 인데 잰 값이 없으면 **fail**(없음 ≠ 통과 — S2 의 「S3 대기 → report」 를 풂). checks 열쇠는 ①~⑨ 그대로(cpt 는 LoRA 만 ⑨ 를 더하지만 sft 는 계약 표에 ⑧ 이 처음부터 있음).
7. **params.lora_fit** = 짝(이전 `params.values` 줄을 이 이름으로 옮김 — 계약 §13 표의 자리) · dropout 0 만(`param_value_not_implemented`) · init 가중치 머리에서 고른 대상 층이 있음(없으면 `param_value_not_implemented`) · r ≤ min(in, out)(`param_invalid`). 대상 셋(all_linear·attention·qv) 모두 받음(공용 모듈이 셋 다 구현 — cpt 와 같음). 엔진이 단 어댑터 매개변수 수 ≠ 시작 전 검사가 센 P_a 면 `internal_error`(대상 층 고르기가 두 자리에서 같은지).
8. **산출 꼴** — `checkpoint.json.training` 에 `lora{r, alpha, targets, dropout}` · `scale`(alpha ÷ r) · `adapter_sha256`(어댑터 파일 sha256) — §14·types.toml 주석 글자대로(cpt 는 scale 을 lora 안에 둠 — 계약 질문 ②). 전체 학습 산출에는 세 칸이 없음(바이트 그대로). `adapter_config.json.base_model_name_or_path` = init content_id(절대 경로 없음).
9. **measure `sft.lora`** = 계약 §15 의 여섯 칸 `{r, alpha, targets, dropout, trainable_params, trainable_share}`(분모 = init `checkpoint.json params` — 0 이면 null). cpt 의 `scale`·`target_layers` 는 더하지 않음(계약 질문 ③).
10. **메모리 식** = cpt §15.24 ⑧ 의 LoRA 식(공용 `lora.memory_bytes` — 동결 바이트 2, 로짓·활성값은 `seq_len`) · **디스크** = (P + P_a) × 2 내보내기 + P_a × 16 × 재개 상태 둘(preflight 는 하나). 8B 모양 r 256 all_linear 의 P_a = 698,351,616(cpt 시험 0.698B 와 같음 ㉠).
11. **시험 손잡이** `lora_break:no_scale`(병합만 배율 1 — 어댑터 파일·설정 그대로) · `lora_break:adapter_sha`(training.adapter_sha256 을 틀리게) — cpt 와 같은 이름.
12. **기존 시험 두 줄 갱신**(구현이 뜻을 바꾼 자리): S1 `test_precheck_rejections[lora]` 는 「LoRA 미구현」 대신 dropout 0.1(남은 미구현 값)로 · S2 판정 시험의 「⑧ 적용 + 값 없음 → report」 를 「→ fail」 로(정확히 2e-3 통과 · 2.1e-3 실패 줄 더함).

### 28.3 실측(㉠ 2026-11-21 — CPU 작은 무작위 Qwen3 · 기록 40 · R 4 · 2바퀴 = T 20 · LoRA r 8 · alpha 32 · all_linear · lr 1e-2)

- 어댑터 매개변수 4,096(층 2 × 대상 7 — 몫 0.0016) · 병합 가중치의 대상 밖 텐서 = init 바이트 그대로, 대상 14 텐서는 바뀜 · 어댑터 텐서 28.
- preflight 점검표 ① pass · ② pass(상대 2.1e-8) · ③ report · ④ pass · ⑤ pass(바이트) · ⑥ pass · ⑦ report(CPU) · **⑧ pass(어댑터 11.730480 대 병합 11.730484, 상대 4.1e-7)** · ⑨ report.
- 음성 대조: `lora_break:no_scale` → train `postcheck_failed`(`sft.lora_merged` 표본 층 셋 최대 차 0.13~0.19) · preflight ⑥(같은 검사)·**⑧(상대 8.8e-3 > 2e-3)** 실패 산출 없음 · `lora_break:adapter_sha` → `sft.lora_merged`. 모듈 단위(train-hf): B = 0 로짓 바이트 같음 · 전역 난수 안 씀 · 기울기 28 개 모두 어댑터 · 동결 bf16 · 어댑터 fp32 · 병합 손실 상대 2.0e-6 · 배율 빠진 병합 6.5e-4. **⑧ 의 감도는 어댑터가 배운 크기에 달림**(위 단위 시험의 덜 배운 B 는 6.5e-4 < 2e-3 — cpt C-lora 의 ⑨ 와 같은 한계) → 실제 방어선은 ⑥·종료 검사의 가중치 다시 셈(`sft.lora_merged`).
- 손실 가림·패킹·순서 = 전체 학습 경로: trace 의 걸음별 기록·토큰·손실 토큰·lr · `data_order.json` 바이트 · measure `sft.records`·`sft.tokens`·`sft.steps` 같음. 끊고 재개(걸음 9 에서 죽임 → 다시) = 끊지 않음(병합 가중치·어댑터·trace 바이트 · content_id 같음) · 재개 상태 model.pt = 어댑터 28 텐서 fp32 만. 분할 2 순위(CPU gloo): 한 장과 손실 상대 2e-3 안 · 끊고 재개(DCP 어댑터만) = 끊지 않은 분할 run 허용오차 안.
- **전체 학습 경로 바이트 그대로**: 구현 전(HEAD git archive 트리)·후 같은 fixture 로 train + preflight — final 가중치·config·generation_config·checkpoint.json·trace.jsonl·data_order.json sha 와 preflight 점검표·equipment·손실 모두 같음.
- 시험: S3 16 통과(4분 28초) · S1·S2 기존 시험 53 통과(7분 59초) · 계약 시험(도구·타입·구조·사본) 192 통과 · 공용 엔진 사본 검사 2건 문제 0 · `pmodel status --json` 구현 전후(git archive HEAD 트리 대 작업 트리, 같은 그림자 출력 루트) 단계 120 상태 차이 0(다른 칸은 paths.origin 글자 셋) — 끝난 sft run 없음(output/sft 없음)이라 소스 지문 변경의 호환 영향 없음.
- **데이터 검증**(data-engineer — 제품 코드 import 없는 독립 구현 ㉡ 그 보고): 8 항 통과·결함 0. 어댑터 달린 final 셋의 대상 층 **전부**(14·14·8)를 init + 배율 · B · A 로 다시 셈 — 허용 위반 0(최대 차 1.2e-3·1.8e-3·5.6e-4) · 대상 밖 텐서 바이트 같음 · 어댑터 열쇠·모양·sha·adapter_config 일치 · 전체 학습 산출에 LoRA 칸·adapter/ 없음 · 기록 순서·손실 가림을 따로 구현해 20걸음 tokens·loss_tokens 일치 · 분할 대 한 장 손실 최대 상대 6.4e-5 · ⑧ loss_merged 를 산출 병합 가중치로 상대 1e-8 재현 · MFU 식 값 일치. 남긴 것: 어댑터 파일은 bf16(학습 상태 fp32 — 하류가 어댑터를 이어 쓸 땐 병합본이 정본) · fixture 의 선언 params(2,500,000)가 실제 원소 수(2,435,696)와 달라 trainable_share 가 fixture 에서만 2.6% 어긋남 · peft 로더로 실제로 읽어 보지 못함(열쇠 꼴만).

### 28.4 계약 질문(contract-designer 몫 — 이 회차는 고치지 않음)

1. **`checkpoint.lora_merged` 가 types.toml 에 없다**(cpt C-lora 질문 ① 과 같음) — `postcheck_coverage` 를 지나려고 도구 범위 `sft.lora_merged` 로 둠. 선택지 (a) 지금대로 (b) types.toml `checkpoint_native` 선택 검사로 올려 cpt·sft 가 같은 이름 (c) `[tool].check_prefixes`. 추천 (b) — 같은 뜻을 두 도구가 다른 이름으로 내지 않게.
2. **`checkpoint.json.training` 꼴이 두 도구에서 다르다** — sft 는 §14 글자대로 `{kind: "sft", method, lora{r, alpha, targets, dropout}, scale, adapter_sha256, …}`, cpt 는 `{method, lora{…, scale}, adapter_sha256}`(kind 없음). 하류가 어댑터 배율을 읽을 때 자리가 갈림. 선택지 (a) 그대로 두고 types.toml 주석에 두 꼴 (b) cpt 를 sft 꼴로(산출 꼴 변경 — cpt 판 올림) (c) sft 를 cpt 꼴로. 추천 (a) — 지금 읽는 하류가 없고, 끝난 산출 꼴을 바꾸지 않음.
3. **measure `sft.lora` 는 여섯 칸**(§15 글자) — cpt `cpt.lora` 는 `scale`·`target_layers` 둘이 더 있음. 맞출지(sft 에 더함 / cpt 에서 뺌 / 그대로). 추천: sft 에 더함(값이 이미 있고 보고에 쓸모).
4. **⑧ 감도**(§28.3) — 덜 배운 어댑터에서는 배율 빠진 병합도 2e-3 안에 들 수 있음. 실제 방어선은 ⑥(종료 검사 가중치 다시 셈)이라 계약 문안에 「⑧ 은 손실 경로 대조, 가중치 대조는 ⑥」 이라고 적을지.
5. **공용 엔진 tr-4 의 `Checkpointer` LoRA 칸과 cpt `engines/state.py` 가 같은 규칙의 두 벌** — cpt 가 공용 `Checkpointer` 로 옮겨 탈 시점(cpt 다음 판 올림)을 계약에 적을지.

### 28.5 GPU 시험 대기

실모델(Qwen3 8B 기반 출발 + 짝 지시 틀 · r 256 · alpha 512 · all_linear — 사람 사전 파일럿 R16-4 설정): 장당 최대 메모리 실측 대 LoRA 식 ±30%(⑦) · tok/s·MFU(4P + 6P_a 근사의 실제) · ⑧ 실측 차(bf16 실모델 — 감도 포함) · nccl 분할에서 동결 bf16 + 어댑터 fp32 한 묶음(CPU gloo 로만 봄) · DCP `ignore_frozen_params` 재개 · 한 장 끊고 재개 바이트 같음(CUBLAS 결정 조건 포함) · 14B LoRA 의 H200 ×2 메모리(§18 — 전체 학습 불가, LoRA 만).


## 29. 구현 회차 S4(2026-11-22 · tool-builder) — 구현 절

> 범위: 명령 **`train-part`**(C 의 지점 조각 — 산출 `point`·`train_state`·`trace`) · 새 타입 **`sft_state`**(types.toml — 이 커밋) · `train`·`train-part` 의 이음 넷(`resume`·`alarm_model`·`alarm_results`·`alarm_reference` — `edges.resume_same`·`edges.alarm_same`·`alarm.drop` 정식 멈춤 판정·인정) · 학습 안 조기 신호 probe 채점(보고만 — `train`·`train-part`, 공식 지시 출발이면 `probe_required`) · 파일럿 확인(`pilot_model`·`pilot_results`·`reference_results` — `edges.pilot_same`·`edges.reference_is_pair`·`pilot.gap`) · 학습 곡선 출발 자리(`init_points` + `init_point_tokens`) · 파라미터 `alarm_points`(정체 안)·`alarm_judge`·`pilot_gate`(cache_ignore) · measures `sft.alarm_check`·`sft.forgetting_probe`·`sft.pilot_gap` · preflight `plan.json.alarm_points`. 판정 계산은 새 모듈 `segment.py`(torch 없음). 계약 본문은 고치지 않았다.

### 29.1 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s11_finetune/{run.py, stage.yaml}`·`dsm/tools/train/run.py` 다시 읽음)

| 갈래 | v1 의 것 | 이 도구 |
|---|---|---|
| 가져옴 | `sft_pilot` 단위(D-0529) — 「파일럿 프롬프트 구성이 본 실행과 다르면 잰 곡선이 본 실행 것이 아니다 — 같은 선별 규칙의 앞 2만 건」 | 파일럿 = 같은 혼합의 sha256 순 부분집합(`records_share` — 작은 몫 ⊂ 큰 몫, §5) + 대조 열쇠 `pilot_digest`(자료·출발·학습 설정이 같아야 확인이 성립) |
| 가져옴 | 「사람이 비어 있는 값을 적을 때까지 main_sft 가 멈춘다」(파일럿은 멈추지 않음) | 확인은 본 run 의 시작 전 검사(`pilot.gap` — `sft_pilot_gap`, human · 2). 파일럿 run 자체는 언제나 끝까지 |
| 버림 | 파일럿 결과를 `pilot.json` 표로만 두고 본 학습과 묶지 않음(어느 파일럿이 어느 본 run 을 확인했는지 기록 없음) | 인정 키가 파일럿 content_id 앞 12자에 묶임(다른 파일럿으로 옮겨 가지 않음) |
| 버림 | HF Trainer `save_steps` 체크포인트(학습 중 망각 감시·조각 이음 없음 — v1 지시학습에는 학습 안 경보가 없었다 ㉠ grep `forget\|alarm`) | 조각 끝 상태 = 공용 `Checkpointer`(cpt 와 같은 완료 표지) · 정식 판정은 eval 생성 채점 |

### 29.2 설계 범위 안의 결정(S4 — 장부 「설계 범위 안의 결정」 재료)

1. **조각 끝 = 입력으로**(§8.1 ①): 이음 없음 → 첫 경보 지점, 있음 → `resume` 의 `until_share` 다음 지점. 지점 걸음 = `round(몫 × T)`(Python round — 문안 그대로). `alarm_points` 는 오름차순·(0,1) 안이고 지점 걸음이 1 이상·T 미만·서로 달라야(`params.alarm_shares` — 조각마다 걸음 하나 이상). **이음 넷을 받은 `train` 은 `resume` 이 마지막 경보 지점일 때만**(남은 지점이 있으면 `param_invalid` — 정식 판정을 건너뛰는 길을 막음). 마지막 지점 뒤 `train-part` 는 `param_invalid`(계약 문안). 표본(`limit`)이면 시작에서 `limit` 걸음까지(state.json·data_order 에 `sample_steps`).
2. **대조 열쇠에서 제어·이음 입력을 뺌**(`params.CONTROL_PARAMS` — preflight·probe·이음 넷·파일럿 셋): 문안 「실행 열쇠 파라미터 전부(cache_ignore 만 뺌)」를 글자 그대로 두면 둘째 조각부터 `resume` 을 받아 앞뒤 조각의 `params_digest` 가 늘 달라 `edges.resume_same` 이 성립하지 않음(계약 질문 ①). 실행 열쇠(derivation_key)에는 그대로 듦. S1~S3 에서 preflight·probe 를 받은 run 의 `checkpoint.json training.params_digest` 값이 바뀜 — 끝난 sft run 없음(output/sft 없음).
3. **조각 이음 = 공용 `Checkpointer` 그대로**: `train-part` 는 `save_last`(마지막 걸음 상태 — 최근 둘 정리에서 보호) → `train_state/state/` 로 하드 링크, 다음 조각은 `init_state` 로 받아 trace 줄·걸음 시간을 이어 받음(cpt stable → pretrain 과 같은 길). 같은 조각 안에서 끊긴 run 은 부분 산출 폴더의 같은 서명 상태가 먼저. 일정은 전체 T 하나 — 조각 사슬의 `final` = 끊지 않은 학습.
4. **조각 열쇠 `segment_key`** = sha256(규칙 `sft-seg-1` · params_digest · until_share · records·init·chat_source content_id). `point` 의 `checkpoint.json training` 과 `state.json` 에 같은 값 — 다음 조각의 `edges.alarm_same` 이 「alarm_model 이 이어 받은 상태와 같은 조각의 지점」인지 봄(step 도 같아야).
5. **정식 판정 계산**(`segment.drop_point`): 벤치 = 결과 묶음 하나(`eval_suite_content_id`) · 벤치 정확도 = results.jsonl `reward` 평균(분모 = 줄 수 — 추출 실패는 이미 reward 0) · 짝 = 같은 item_id · 구간 = 공용 엔진 사본 `forget.forgetting_point`(cpt §15.8 과 같은 재표집·씨앗 규칙 — 지점 열쇠 = 지점 걸음). 벤치 표시 이름 = 과제 이름 + 묶음 id 앞 8자(벤치 이름을 코드에 두지 않음). 짝 대조(`segment.pair_problems`): 모델 content_id · 묶음 집합 같음(목록 안 중복 없음) · 묶음마다 `render.id = render-7` · `render.thinking.mode = off` · `extract_ref`·`gen_config`·뺀 문항 집합 같음. 짝지을 문항이 하나도 없으면 `alarm_mismatch`.
6. **문턱 비교 = 「넘을 때만」 + 부동소수 여유 1e-9 %p**(`segment.over`): 0.50 − 0.48 = 0.020000000000000018 이라 하락 2.0 정확히가 경보로 읽히던 것을 막음(§19 「하락 2.0 정확히 = 통과」·「격차 5.0 정확히 = 통과」). 조기 신호 logs 의 문턱 넘음 표시도 같은 함수.
7. **인정**: `alarm_judge.acknowledged_until_share ≥ 지점 몫` 이면 그 지점 판정을 건너뜀(경보여도 이어 감 — logs 에 `acknowledged: true`). `pilot_gate.acknowledged_pilot` = 파일럿 content_id **16진 부분** 앞 12자(`merkle:sha256:` 머리 뺌 — 오류 문구가 적을 값을 그대로 보여 줌).
8. **측정값과 판정의 자리**(감사 TC3): measure 는 `sft.alarm_check{share, step, start_avg, point_avg, drop_pp, ci, by_bench, probe_drop_pp}`·`sft.pilot_gap{pilot, reference, gap_pp}`·`sft.forgetting_probe` — 판정 결과·문턱·인정은 trace 산출의 `logs/alarm_judgment.json`·`logs/pilot_judgment.json`·`logs/early_signal.json`(content_id 밖). `alarm_judge`·`pilot_gate` 는 cache_ignore 이고 `run_context.params_ignored` 에 기록. `sft.alarm_check` 에 `step` 칸을 더함(계약 칸 + 지점 걸음 — 읽는 쪽이 지점을 걸음으로도 맞출 수 있게).
9. **조기 신호 지점**(§8.1 ③): 이번 run 의 시작 − 1 · 구간 안 경보 지점 · 마지막 걸음. 조각이면 시작·끝 둘(계약 문안), 끊지 않은 `train` 이면 0·지점들·T(학습 곡선의 같은 값). **기준 = probe 의 eval 기준 점수**(`ref_logprobs` 로 고른 보기 — 조각마다 같은 기준이라 사슬과 끊지 않은 학습의 값이 같음, 조각 2 부터는 init 을 다시 올리지 않음). 걸음 0 은 init 채점을 eval 기준과 대조(`forget.check_5b` — 점검 ⑨ 와 같은 함수 · 어긋나면 첫 걸음 전 `preflight_check_failed`, 항목 `probe.start_check`). 지점 결과는 부분 산출 폴더 `probe_points/step-<걸음>.json` 에 그 걸음의 재개 상태 저장보다 먼저 씀(끊고 이어도 다시 채점하지 않음 — cpt C5 교훈) · 재개 직후 불러온 걸음이 지점인데 결과가 없으면 그 자리에서. 채점은 eval 모드·기울기 없음·난수 안 씀 — 학습 바이트에 영향 없음.
10. **`state.json.probe`** = 끝 지점의 `{share, avg, drop_pp, by_bench}`(계약 넷 그대로 — probe 를 받지 않은 조각은 null). 다음 조각의 `sft.alarm_check.probe_drop_pp` 재료.
11. **파일럿 대조**(`edges.pilot_same`): 파일럿 `checkpoint.json` 의 `training.records`·`training.chat_source`·`init.from_content_id`(출발)·`training.pilot_digest` 가 이 run 과 같음 · `pilot_results` 모델 = 파일럿 content_id · `reference_results` 모델 = 이 run 의 `chat_source`(짝 A0 — 없으면 거부) · 짝 대조는 5 와 같은 함수. 격차 = 두 묶음 문항을 합친 점 추정(reward 합 ÷ 줄 수). 오류 이름은 한 항목 `edges.pilot_same` 아래 `pilot_mismatch` 하나(계약 표의 `edges.reference_is_pair` 는 같은 항목 안에서 셈 — tool.toml items 에는 이름만).
12. **입력 조합**(`inputs.alarm_quad`·`inputs.pilot_triplet`·`inputs.probe_for_instruct_start`): 공식 지시 출발 = 선언 `from_tokenizer` · `init.mode = pretrained` · `init_points` 아님. 그 밖이 `train-part`·`alarm_points` 를 받으면 거부. 이음 넷을 받았는데 `alarm_judge` 가 없거나 파일럿 셋을 받았는데 `pilot_gate` 가 없으면 `param_value_missing`. `train-part` 는 파일럿 셋을, `preflight` 는 이음·파일럿을 받지 않음(`params.command_fit`).
13. **`init_points`**(학습 곡선 출발 자리): `init` ⊕ `init_points`(`inputs.init_one_of`) · `init_point_tokens` ∈ `series.json` 지점(`init.point_listed`) · 출발 디렉터리 = `points/<tokens_seen>/`(같은 checkpoint 꼴 — 줄은 묶음 manifest 의 것). 산출 `checkpoint.json init = {mode: continued, from_content_id: 묶음 content_id, from_point_tokens}`(새 칸 — 학습 곡선 run 만). parents 역할 `init_points`. `init` 은 이제 선택 입력(tool.toml `required = false` · parents `optional = true` — spine `parents_for` 가 없는 필수 parent 로 멈추지 않게).
14. **새 산출 역할**: `point`(checkpoint_native — final 과 같은 사후 검사 + `sft.alarm_points_listed`) · `train_state`(sft_state — `state.sft_shape` + state.json 칸을 파라미터·입력에서 다시 셈). `sft.alarm_points_listed`(도구 범위): point 의 `segment_key`·`until_share`·step = round(until_share × T) · final 에는 조각 칸이 없음 · measure `sft.forgetting_probe` 지점 걸음(목록 지점 = round(몫 × T), 그 밖 몫 = 걸음 ÷ T 소수 6자리) · probe 를 받지 않은 run 은 그 measure 가 null.
15. **기존 시험 한 줄 갱신**: S1 `test_instruct_start_no_chat_source` 는 공식 지시 출발이라 이제 probe 를 받아야 함(`probe_required`) → 같은 init 으로 잰 망각 문항을 묶음.

### 29.3 실측(㉠ 2026-11-22 — CPU 작은 무작위 Qwen3 · 기록 40 · R 4 · 2바퀴 = T 20 · 경보 지점 0.10·0.25·0.50 → 걸음 2·5·10 · 망각 문항 합성 72줄)

- **조각 사슬 = 끊지 않은 학습**: train-part 셋(→ 2·5·10) + 이음 넷을 받은 train(→ 20)의 `final` 이 끊지 않은 train 과 `model/`(전체 학습·LoRA 둘 다)·`adapter/`·`checkpoint.json`·`trace.jsonl`·`data_order.json` 바이트 같음. 조각 trace 는 앞 조각 줄을 이어 실음(마지막 줄 = round(until_share × T)).
- **조기 신호**(LoRA r 4 · lr 3e-3): 끊지 않은 run 지점 0·2·5·10·20 의 경보 평균 0.3125·0.3125·0.2917·0.2708·0.2292(하락 0·0·2.08·4.17·8.33%p) — 조각의 시작·끝 지점 값이 같은 걸음의 끊지 않은 값과 같음. 걸음 0 대조(`check_5b`) 일치율 1.0. `probe_rotate` → 첫 걸음 전 `preflight_check_failed`(항목 `probe.start_check`).
- **정식 판정**: 조각 2 의 앞 지점(0.10) 평가를 정확히 2.0%p 낮춤 → 통과(구간 0.0~5.0). 마지막 조각의 앞 지점(0.50) 평가를 50% → 20% 로 → `sft_forgetting_alarm`(30.00%p · 구간 22.00~40.00 · 조기 신호 4.17%p 를 문구에 나란히) · 산출 없음 · 같은 단계 다시 → 다시 멈춤 · `acknowledged_until_share: 0.5` → 이어 감(`logs/alarm_judgment.json` 에 alarm·acknowledged). 판정 설정만 바꾼 두 run(문턱 2.0·구간 조건 켬 대 40.0·끔·인정 0.25)의 `sft.alarm_check`·`sft.forgetting_probe`·`sft.steps`·`sft.loss`·`sft.tokens` 바이트·실행 열쇠 같음, logs 만 다름(음성 시험).
- **이음 거부**: 우도 채점(render-3) 결과 · 기준 결과의 모델이 init 이 아님 → `alarm_mismatch` · lr 다름 → `resume_mismatch` · 이음 셋만 → `input_invalid` · 남은 지점이 있는데 train → `param_invalid` · 마지막 지점 뒤 train-part → `param_invalid` · 판정 설정 없음 → `param_value_missing` · 공식 지시 출발 train 에 probe 없음 → `probe_required` · 기반 출발 train-part·alarm_points → `input_invalid`·`param_invalid`.
- **조각 안 끊고 재개**(걸음 1 상태 뒤 죽임 → 같은 명령) = 끊지 않은 조각: point 가중치·checkpoint.json · train_state `state/`(model.pt·optim.pt·rng·progress.json)·state.json 바이트 같음. **처음엔 rng_rank0.pt 의 파이썬 전역 난수 상태가 달랐다**(시드 없이 프로세스마다 다름 — 학습 계산은 쓰지 않음) → 엔진이 파이썬 `random` 도 시드로(학습 산출 바이트 불변 — 구현 전후 골든 같음). progress.json 의 걸음 시간 칸도 실행마다 달라 산출 사본에서 비움.
- **파일럿 확인**(기반 출발 · 파일럿 = 몫 0.5 · 시드 1 / 본 run = 몫 1.0 · 시드 0): 격차 4%p 통과 · 34%p → `sft_pilot_gap`(문구에 인정 값 — 파일럿 id 16진 앞 12자) → 그 값으로 인정하면 통과 · 기준 결과의 모델이 init(짝 아님) → `pilot_mismatch`. measure `sft.pilot_gap{pilot 0.40, reference 0.44, gap_pp 4.0}` · 문턱은 logs 에만.
- 분할 2 순위(CPU gloo · 상태 dcp): 조각 1 → 조각 2(이음) 통과 · 한 장 조각과 손실 상대 2e-3 안 · 조기 신호 지점 2·5.
- **전체 학습 경로 바이트 그대로**: 구현 전(HEAD git archive)·후 같은 fixture train + preflight — final 가중치·config·generation_config·checkpoint.json·trace.jsonl·data_order.json sha · preflight 점검표·equipment·손실 같음. 다른 것은 measure 이름 셋(`sft.alarm_check`·`sft.forgetting_probe`·`sft.pilot_gap` — 값 null)뿐.
- **데이터 검증**(data-engineer — 제품 코드 import 없는 독립 구현 ㉡ 그 보고): 사슬 final = 끊지 않은 final(가중치·어댑터·checkpoint.json·trace·data_order 바이트) · 조각 trace 접두·마지막 걸음 · state.json 11칸·progress.json·segment_key(point 와 같음·조각마다 다름)·params_digest(조각·one 같음) · `sft.alarm_check` 를 eval 결과 원 줄에서 재계산(0.50→0.48 = 2.0000000000000018 통과 · 0.50→0.20 = 30, 독립 bootstrap ≈[21, 39]) · 판정 낱말이 measure 에 없음 · 조기 신호 avg 를 병합 가중치로 직접 채점해 재현(0.3125·0.2917·0.2708·0.2292) · `state.json.probe` = 다음 조각 `probe_drop_pp` · `sft.pilot_gap` 재계산 · `pilot_digest` 같음. **결함 1 — 고침**: 이어 받은 조각의 `sft.throughput.tok_s` 가 앞 조각 trace 줄 토큰까지 세어 2~2.7배 과대(seg2 1,095 대 정답 552) → 걸음 시간과 같은 이번 run 줄만(단위 시험 `test_throughput_counts_this_run_only`). 지적 반영: 2.0%p 경계 시험이 구간 조건으로도 통과해 over 여유를 따로 못 봄 → 문항마다 같은 차(구간 [2, 2])의 경계 시험 더함. 남긴 것(보고): 한 measure 파일 안에서 `sft.tokens`·`sft.loss.last` 는 누적, `sft.steps.run`·`sft.throughput` 은 이번 run(계약 질문 9) · 벤치 표시 이름이 `sft.alarm_check`(과제@묶음 id)와 `sft.forgetting_probe`(probe 벤치 이름)에서 다름(계약 질문 10).
- **시험**: S4 17 통과(빠른 7 · CPU 종단 10 — 6분 28초, 고친 뒤 다시) · S1~S4 전체 84 통과(19분 30초 — 처리량 고침 전 소스) · 빠른 묶음 33 통과(고친 뒤) · 계약 시험(도구·타입·구조·사본·도메인 낱말·P1 닫힘) 361 통과 · `spec.load_tool(strict=True)` 문제 0 · `pmodel status --json` 구현 전후(git archive HEAD 트리 대 작업 트리, 같은 그림자 출력 루트) 단계 120 상태 차이 0 — 끝난 sft run 없음.
- 벽시계(CPU): 끊지 않은 train 20걸음 20.4초 · 조각 2·3·5·10걸음 8.3·9.5·10.1·13.3초(조각마다 시작 전 검사·모델 올림이 되풀이 — 실규모는 §18 의 걸음 시간이 지배).

### 29.4 계약 질문(contract-designer 몫 — 이 회차는 고치지 않음)

1. **`params_digest` 문안**(§9·§12·§14 「실행 열쇠 파라미터 전부(cache_ignore 만 뺌)」) — 글자 그대로면 둘째 조각부터 `resume` 을 받아 열쇠가 늘 달라 `edges.resume_same` 이 성립하지 않음. 구현은 제어·이음 입력(preflight·probe·이음 넷·파일럿 셋)을 뺌(§29.2 2). 선택지 (a) 문안을 「학습을 정하는 파라미터 — 제어·이음 입력과 cache_ignore 를 뺌」으로 (b) 이음 입력만 빼고 preflight·probe 는 넣음 (c) 그대로(사슬 불가). 추천 (a) — 파일럿 대조(`pilot_digest`)도 파일럿과 본 run 의 제어 입력이 달라 같은 문제.
2. **조기 신호 기준점** — §8.1 ③ 「cpt §15.8 과 같은 계산」인데 cpt 는 init 을 직접 채점한 고른 보기를 기준으로 씀. sft 는 조각 2 부터 init 이 메모리에 없어 **probe 의 eval 기준 점수(ref_logprobs)** 를 모든 조각의 기준으로 씀(걸음 0 은 그 기준과 init 채점을 대조해 0.99 이상 일치를 확인). 문안에 적을지.
3. **끊지 않은 `train` 의 조기 신호 지점** — 문안은 「조각마다 시작과 끝」. 이음 없이 공식 지시 출발 train 을 돌리면(시험·사슬 대조용) 0·경보 지점들·T 를 채점함. 그리고 **이음 없는 공식 지시 출발 train(경보 지점을 받았는데 조각으로 끊지 않음)** 은 정식 판정 없이 끝까지 돌 수 있음 — 레시피 시험(S5)이 C 단계를 조각 사슬로만 배선하는지 확인하게 할지, 도구가 막을지(예: alarm_points 를 받은 train 은 이음 넷 필수). 추천: 레시피 시험(도구가 막으면 사슬 대조 시험이 불가).
4. **`sft.alarm_check` 에 `step` 칸을 더함**(계약 일곱 칸 + 지점 걸음) · `sft.forgetting_probe.points` 의 목록 밖 지점(시작 0·끝 T·표본 끝)의 `share` = 걸음 ÷ T(소수 6자리). 문안에 적을지.
5. **`acknowledged_pilot` 「content_id 앞 12자」** — content_id 는 `merkle:sha256:` 로 시작해 글자 그대로면 머리 글자가 됨. 구현은 16진 부분 앞 12자(오류 문구가 값을 보여 줌). 문안 정정.
6. **`alarm_mismatch` 의 「짝지을 문항 없음」** — 두 결과의 item_id 가 하나도 겹치지 않으면 판정 불가라 `alarm_mismatch` 로 둠(같은 묶음이면 `dropped_items` 대조가 먼저 잡지만 eval 쪽 결함이면 여기로 옴). 오류 표에 적을지.
7. **문턱 비교 부동소수 여유 1e-9 %p**(§29.2 6) — cpt `forgetting_alarmed` 는 여유 없이 `>` 라 같은 2.0 경계에서 cpt 와 sft 가 다르게 읽을 수 있음. cpt 도 같은 여유를 둘지(cpt 다음 판).
8. **`train_state` 산출의 progress.json** — cpt `stable` 의 train_state 는 걸음 시간 칸을 그대로 실어 산출 바이트가 실행마다 다름(같은 결함 — cpt 다음 판). 파이썬 전역 난수 시드도 cpt 엔진에 없음(rng 파일이 실행마다 다름). 공용 `Checkpointer`(tr-5)에서 걸음 시간을 완료 표지 밖으로 옮길지.

9. **조각 measure 의 범위가 칸마다 다름**(data-engineer) — 이어 받은 조각에서 `sft.tokens`·`sft.loss{first, last}`·`sft.records` 는 trace 전체(누적 — trace 가 앞 줄을 이어 싣으므로), `sft.steps.run`·`sft.throughput` 은 이번 run. 선택지 (a) 지금대로 두고 §15 에 칸마다 범위를 적음 (b) 조각 measure 를 모두 이번 run 으로. 추천 (a) — final 의 `tokens_seen` 과 같은 누적이 하류 대조에 맞음.
10. **벤치 표시 이름 두 벌** — 정식 판정은 eval 결과의 과제 이름 + 묶음 id 앞 8자, 조기 신호는 probe.json 벤치 이름. eval 이 두 산출에 같은 벤치 이름을 싣는 칸이 있으면 그것으로 맞출지(eval 계약 몫).

### 29.5 GPU 시험 대기

실모델(Qwen3 8B 공식 지시 출발 · LoRA r 256 · S_C 규모): 조각 사슬 한 번(한 장 바이트 · 여러 장 허용오차) · 조기 신호 채점 시간(지점당 — cpt C5 실측 0.9초는 CPU 작은 모델) · 조각마다 되풀이되는 시작 전 전수 렌더·모델 올림 시간(3만 기록 · 조각 넷) · DCP 상태 산출 크기(어댑터만이라 작음) · eval 실제 생성 채점 결과(render-7)를 받은 이음 대조(합성 대역이 아닌 진짜 eval_results 꼴 — 특히 `render.thinking.mode` 칸 이름).

## 30. 계약 정리 S4c(2026-11-22 — contract-designer · S2·S3·S4 계약 질문과 cpt C-lora 질문 1·2·4·5 의 처분 — 이 절이 앞 절과 겹치면 이김)

원칙 셋으로 가렸다: ⓐ 실행 열쇠 밖 설정이 측정값·산출 바이트를 바꾸지 않음(감사 TC3 · D2-0595) ⓑ 끝난 단계를 낡게 하지 않음(끝난 sft run 없음 · 끝난 cpt 산출은 `train` 명령 넷 — `[compat]`) ⓒ cpt·sft 같은 뜻 같은 이름. 구현자 추천과 다르게 정한 것은 **굵게**.

**① 처분 표**

| 질문 | 처분 | 본문 자리 | 구현 |
|---|---|---|---|
| S2-1 MFU 「낮음」 문턱 | 추천 (a) — cpt 와 같은 config 잎 `cpt.training.preflight.mfu_report_below` 를 sft 파라미터 `mfu_report_below` 로. **정체는 cache_ignore · 표시는 logs 에만**(cpt 는 정체 안 · 점검표에 실음 — 문턱만 바꾼 재점검을 부르지 않게 sft 는 ⓐ 쪽) | §11 ⑦ · §12 | S4b |
| S2-2 기반 출발 probe | 추천 (a) — probe 는 공식 지시 출발만, 그 밖이 받으면 `input_invalid` | §11 · §13 · §19 S5 | S4b(문구) |
| S2-3 §4.1 문안 | 판 3 이 이미 고침 — 남은 것 `vocab_size` 같음을 ㉲ 로 | §4.1 | 없음(이미 구현) |
| S2-4 ① 의 실패 경로 | 추천 (a) — 구체적 오류 이름 그대로, 문안에 적음 | §11 · §16 | 없음 |
| S2-5 ⑨ 셋째 조건 | 적음 — 개발 기출 차 ≤ 0.2%p(부분이 있을 때) · 일치율 부분마다 | §11 ⑨ | 없음(이미 구현) |
| S2-6 어휘 포함 검사 한계 | **한계를 적고 토큰화 규칙 대조 ㉳ 를 더함**(실제 세 짝 통과를 S4b 가 먼저 확인) · 기반 판 더한 id 행 = 학습 안 된 상수 행이라는 사실을 한계로 | §4.1 | S4b |
| S2-7 ⑨ 의 「일치율만으로 통과」 | **공용 판정 함수는 그대로 두고 입력에서 막음** — 경보 평균 벤치 없는 probe 를 시작 전에 거부(cpt §15.25 (차) 와 같은 짜임). 개발 기출 부분은 없어도 됨(보고만) | §11 ⑨ · §13 | S4b · C6 ④(cpt preflight 경로 확인) |
| S3-1 · C-lora ① `checkpoint.lora_merged` | 추천 (b) — 타입 사전 이름 `checkpoint.lora_merged`·**`checkpoint.lora_adapter_shape` 도**(둘 다 init 가중치와 대조하는 검사라 requires). types.toml 에 **주석으로 확정**, 이름 옮김은 회차 LN 한 커밋 | §10 6 · §14 · types.toml | LN |
| S3-2 · C-lora ② `training` 두 꼴 | 추천 (a) — 두 꼴 그대로, types.toml 주석에 두 꼴과 **하류가 읽어도 되는 공통 칸**(배율은 `alpha ÷ r` 로 다시 셈) | §14 · types.toml `checkpoint_hf` | 없음 |
| S3-3 · C-lora ④(뒤) measure 칸 | 추천 — `sft.lora` 에 `scale`·`target_layers` 를 더해 cpt 와 같은 여덟 칸 | §15 | S4b |
| S3-4 · C-lora ⑤ ⑧(⑨) 감도 · B = 0 손실 | 적음 — 점검 ⑧(cpt ⑨)은 손실 경로 대조, 가중치 대조는 `checkpoint.lora_merged`. 「B = 0 첫 걸음 손실 = 전체 학습 사본과 같은 값」은 fp32 에서만 바이트 같음(bf16 은 동결 저장 반올림만큼 다름 — 같은 run 의 기반 손실과는 같음) | §11 ⑧ · cpt.md §15.27 | 없음(시험 문안) |
| S3-5 cpt 의 공용 `Checkpointer` | cpt 회차 C6 에서 옮겨 탐 | §17 · cpt.md §15.27 | C6 |
| C-lora ④(앞) `domain_watch` 의 `part_present`·`boot_reps` · `cpt.lora` 의 `scale`·`target_layers` | 계약 꼴에 적음(빼지 않음 — 판정과 무관한 측정 칸, 끝난 산출 꼴 보존) | cpt.md §15.27 | 없음 |
| S4-1 `params_digest` 재료 | 추천 (a) — 학습을 정하는 파라미터(제어·이음 입력·cache_ignore·표본 뺌) | §9 · §12 · §14 | 없음(이미 구현) |
| S4-2 조기 신호 기준점 | 적음 — probe 의 eval 기준 점수, 걸음 0 에서 init 채점과 대조 | §8.1 ③ | 없음 |
| S4-3 끊지 않은 train · 판정 없는 지시 출발 train | 적음 + 추천대로 **레시피 시험**(S5)이 막음 — 도구는 막지 않음 | §8.1 ③ · §19 S5 | S5 |
| S4-4 `step` 칸 · 목록 밖 지점 몫 | 적음 | §15 | 없음 |
| S4-5 인정 값 | 정정 — content_id 의 16진 부분 앞 12자 | §8.2 · §16 | 없음 |
| S4-6 짝지을 문항 없음 | 오류 표·검사 표에 적음(`alarm_mismatch`) | §13 · §16 | S4b(문구 — 이미 같은 오류) |
| S4-7 부동소수 여유 1e-9 %p | cpt 도 같은 여유 — 함수를 공용 엔진 `forget` 으로(tr-5), cpt 는 C6 에서 씀 | §19 tr-5 · cpt.md §15.27 | tr-5 · C6 |
| S4-8 학습 상태 산출의 비결정 | 공용 엔진 tr-5 에서 고침(걸음 시간을 완료 표지 밖 · 파이썬 난수 시드) — cpt 는 C6 에서 함께(끝난 `stable` 산출 없음) | §19 tr-5 | tr-5 · C6 |
| S4-9 조각 measure 범위 | 추천 (a) — 칸마다 범위를 표로 | §15 | 없음 |
| S4-10 벤치 표시 이름 두 벌 | 지금 그대로 · 읽는 쪽은 묶음 content_id 로 맞춤 · eval 이 같은 이름 칸을 싣게 되면 그때 맞춤 — **eval 계약 질문으로 넘김**(eval.md 다음 계약 회차) | §15 | (eval) |

**② 새 작은 회차** — §19 표의 S4b · tr-5 · LN 줄과 cpt.md §15.27 의 C6. 순서: S4b(+ tr-5) → C6 → LN(나중 회차가 함께 — C6 이 LN 을 함께 하는 것이 자연스러움). 모두 GPU 없이 CPU 작은 모델 시험으로 닫힘.

**③ 영향받는 도구**(조율자가 구현자에게 통지): **sft**(S4b · LN) · **cpt**(C6 · LN — 소스 지문 변경, `[compat]` 유지) · **`packages/pmodel-train`**(tr-5) · **eval**(S4-10 — 계약 질문만, 코드 변경 없음) · spine·mix·레시피 변경 없음(S5 레시피 시험 줄만 더함).

**④ 사람에게 묻는 값**: 없음 — MFU 보고 문턱은 이미 있는 사람 값(cpt 의 같은 잎)을 함께 씀, 나머지는 문안·검사 이름·결정성 고침(설계 범위).

**⑤ 설계 범위 안의 결정**(장부 기록 요청): (가) sft MFU 문턱 = cpt 잎 공유 · cache_ignore · logs 표시 (나) probe 는 공식 지시 출발만 (다) 토큰화 규칙 대조 ㉳ (라) 경보 평균 벤치 없는 probe 는 입력에서 거부(공용 판정 함수 불변) (마) LoRA 두 검사를 타입 사전 requires 로 — 이름 옮김은 한 커밋(LN) (바) `training` 두 꼴 유지 + 공통 칸 정의(배율은 다시 셈) (사) `params_digest` = 학습을 정하는 파라미터 (아) 공식 지시 출발 단계의 조각 사슬 배선은 레시피 시험이 확인 (자) 문턱 비교 여유 1e-9 %p 를 공용 엔진으로 — cpt 도 (차) 학습 상태 산출 결정성 고침을 공용 엔진 tr-5 → cpt C6.

## 31. 구현 회차 S4b + 공용 엔진 tr-5(2026-11-22 · tool-builder) — 구현 절

> 범위(§30 처분 표의 「S4b」·「tr-5」 줄): 파라미터 **`mfu_report_below`**(preflight 만 · cache_ignore · 표시는 `logs/preflight_flags.json`·끝 화면) · **probe 는 공식 지시 출발만**(기반·학습 곡선 출발이 받으면 `inputs.probe_for_instruct_start` → `input_invalid`, preflight·train·train-part 모두) · **경보 평균 벤치 없는 probe 거부**(`edges.probe_same` → `input_invalid`) · **`sft.lora` 여덟 칸**(`scale`·`target_layers` 더함) · **짝지을 문항 없음** = `edges.alarm_same` 의 `alarm_mismatch`(계약 문구) · 공용 엔진 **tr-5**(`packages/pmodel-train` — ① 완료 표지에서 걸음 시간 뺌 ② `determinism.seed_all` ③ `forget.over`) 와 sft 사본 tr-5. **㉳ 토큰화 규칙 대조는 구현하지 않음** — 실제 세 짝이 계약 문안 그대로의 대조를 통과하지 못함(§31.1, 계약 질문 1). 계약 본문·types.toml·레시피·cpt 소스는 고치지 않았다.

### 31.1 ㉳ 실제 세 짝 확인(먼저 — 조율자 지시 「하나라도 다르면 구현을 멈추고 보고」)

㉠ 2026-11-22 HF 캐시 판 고정 짝(`test_sft_s2.PAIRS` 와 같은 스냅숏 — 4B@906bfd4b/1cfa9a72 · 8B@49e3418f/b968826d · 14B@0b0bd373/40c06982), `tokenizer.json` JSON 값 비교:

| 칸(§4.1 ㉳ 문안) | 4B | 8B | 14B |
|---|---|---|---|
| `model.type` | 같음(BPE) | 같음 | 같음 |
| **`model.merges`** | **다름** | **다름** | **다름** |
| `pre_tokenizer` | 같음 | 같음 | 같음 |
| `normalizer` | 같음 | 같음 | 같음 |

- 차이의 정체: **직렬화 꼴** — 기반 판은 merges 를 `"Ġ Ġ"`(공백으로 이은 문자열) 꼴, 지시 판은 `["Ġ", "Ġ"]`(두 칸 목록) 꼴로 싣는다(tokenizers 라이브러리 판의 저장 꼴 차이). 둘 다 151,387 줄이고 목록 꼴로 정규화하면 순서까지 같음 · 목록 꼴 안에 공백 든 조각 0 · 지시 판에만 `model.ignore_merges: false` 칸(기반 판은 칸 없음 — 기본값 false 와 같은 뜻, ㉳ 문안의 칸이 아님) · `merges.txt` 바이트 같음 · `model.vocab` 같음 · `decoder`·`post_processor` 같음.
- 실제 토큰화: 한국어 문서 20만 자(저장소 docs — 한글 52,706자)를 세 짝 모두 기반·지시 판으로 인코딩 → 추가 토큰 넷의 글자(`<think>` 등)를 지운 뒤 **id 열 같음**(111,370 토큰). 지우지 않으면 다름(지시 판은 그 글자를 추가 토큰 하나로 자름 — 학습 기록에는 `records.no_think`·`records.no_special_tokens` 가 그 글자를 막음).
- 결론: 「토큰화 규칙」의 뜻으로는 세 짝이 같지만, 문안 「`model.merges` 가 같음」을 JSON 값 그대로 구현하면 **실제 기반 출발 갈래(B0·B1·2×2·학습 곡선)가 모두 `chat_source_mismatch` 로 멈춘다**. 조율자 지시대로 ㉳ 는 구현하지 않고 계약 질문으로 되돌림(§31.5 1). S2 의 「`vocab.json`·`merges.txt` 바이트와 한국어 20만 자 id 열이 같다」(㉡ data-engineer)는 다시 재어 맞음 — 다만 `tokenizer.json` 안의 merges 는 파일이 달라 그 측정이 이 칸을 보지 않았다.

### 31.2 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s11_finetune/run.py`·`dsm/tools/train/{run,data}.py` 다시 읽음)

| 갈래 | v1 의 것 | 이 도구 |
|---|---|---|
| 가져옴 | HF Trainer `seed`(내부 `set_seed` — 파이썬 `random`·numpy·torch 를 함께 시드) | 공용 `determinism.seed_all`(torch + 파이썬 `random` — numpy 는 쓰지 않음). 재개 상태의 난수 파일까지 결정적 |
| 버림 | 지시학습 토크나이저 = 기반 토크나이저 그대로(`_tokenizer(base_key)` — 채팅 틀 없음 · `f"{q}\n{a}"`) — 틀 출처와 출발의 토큰화 규칙을 대조할 일이 없었음 | 틀 출처(지시 판) 토크나이저로 렌더 · 어휘 포함 ㉮~㉲(㉳ 는 계약 질문) |
| 버림 | MFU·처리량 보고 없음(HF Trainer 로그만) | 점검 ⑦ MFU 값 + 표시 문턱(logs) |

### 31.3 설계 범위 안의 결정(S4b — 장부 「설계 범위 안의 결정」 재료)

1. **걸음 시간 자리**(tr-5 ①): 재개 상태 뿌리의 형제 `logs/step_seconds/step-<걸음 9자리>.json`(부분 산출 폴더 안 — 산출 아님). 순위 0 이 **상태보다 먼저** 원자적으로 씀(상태가 다 써졌으면 기록도 있음) · `prune` 이 지운 상태의 기록도 지움 · 같은 run 이 끊겼다 이어 갈 때만 읽음(없으면 빈 목록 — 처리량 재료일 뿐). `init_state` 로 이어 받는 다음 run 은 걸음 시간을 이어 받지 않음(sft 는 S4 부터 그랬음 — 산출 사본에서 비웠던 것을 엔진이 처음부터 싣지 않게). sft `cli` 의 산출 사본 progress.json 다시 쓰기는 지움(하드 링크 그대로). **cpt 영향**: cpt `stable → pretrain` 은 지금 자기 `engines/state.py` 로 앞 run 걸음 시간을 이어 받음 — C6 에서 이 판으로 옮기면 이어 받은 run 의 걸음 시간이 이번 run 것만 됨(처리량 measure 범위가 바뀜 — C6 확인 거리).
2. **시드 함수**(tr-5 ②): `determinism.seed_all(seed, cuda=)` = torch CPU → 파이썬 `random` → CUDA 순(S4 엔진 줄과 같은 순서 — 학습 바이트 불변, 골든 확인).
3. **`forget.over`**(tr-5 ③): `OVER_EPS_PP = 1e-9`·`over` 를 공용 forget 으로 옮기고 sft `segment.over` 는 그 이름(같은 함수 객체). **공용 `forgetting_alarmed` 의 하락 비교도 `over` 로 바꿈** — cpt.md §15.27 C6 ③ 이 고칠 그 함수(cpt 는 tr-3 사본·자기 forget.py 를 써서 지금 영향 없음, C6 이 옮겨 타면 그대로 맞음). 그래서 S2 시험 `test_forget_copy_matches_cpt`(공용 forget 본문 = cpt forget.py 본문)를 「tr-5 차이만 허용」으로 갱신(빠진 줄 = 그 함수의 설명 첫 줄·비교 줄 둘, 더한 줄에 `over` 정의·`over` 비교).
4. **MFU 표시**: 문턱 비교는 「작을 때만」(`mfu < 문턱`) · MFU 를 못 쟀으면 표시하지 않음(⑦ 의 「MFU 를 재지 못함」 보고가 따로) · `logs/preflight_flags.json = {mfu, mfu_report_below, flags[{check, kind: mfu_low, message}], note}`(문턱이 null 이어도 파일은 씀 — 비어 있는 표시도 기록) · 끝 화면 `sft: 알림 — 점검 ⑦ MFU … — 원인 확인 필요` 한 줄. **같은 실행 열쇠의 끝난 점검을 재사용할 때도** 지금 문턱으로 화면 표시만 다시 셈(산출·logs 는 그대로 — 문턱은 cache_ignore). S2 의 점검표 칸 `mfu_low_flag`·`mfu_low_flag_why`(「문턱이 계약에 없음」)는 뺌 — report.json·measure 에는 MFU 값만(§11 ⑦). 학습 명령이 문턱을 받으면 `params.command_fit` → `param_invalid`.
5. **probe 거부 자리**: `inputs.probe_for_instruct_start` 를 명령 갈래 앞으로 옮겨 preflight 도 봄 · 그 거부가 있으면 `edges.probe_same` 대조는 돌리지 않음(받지 않을 입력의 둘째 거부 줄을 막음). 경보 평균 벤치(part = `forgetting_watch` · `in_alarm_avg = true` — `forget.forgetting_point` 의 평균 재료와 같은 조건) 없음 = `edges.probe_same` 의 `input_invalid` 한 줄(꼴·줄·렌더 검사 뒤 — 통과한 probe 만 계획에 실림). 공용 `check_5b` 는 그대로.
6. **짝지을 문항 없음**: 항목 이름을 `alarm.drop` → **`edges.alarm_same`**(§13 의 그 줄) · 문구는 §16 그대로.
7. **`sft.lora` 칸 순서** = cpt `cpt.lora` 와 같은 `{r, alpha, targets, dropout, scale, target_layers, trainable_params, trainable_share}` · `target_layers` = 시작 전 검사가 init 가중치 머리에서 고른 대상 선형 층 수(`params.lora_fit` 의 `plan.lora_shapes`).
8. **산출 정체**: 새 파라미터는 cache_ignore 라 params 정체 불변이지만, `resolved_config.yaml` 의 `params_hash_excludes` 목록에 `mfu_report_below` 가 더해지고 소스 지문이 바뀌어 **모든 sft 산출의 content_id 가 바뀐다**(S2~S4 가 cache_ignore 칸을 더할 때와 같음). 끝난 sft run 없음(output/sft 없음 ㉠) — 낡는 단계 없음.

### 31.4 실측(㉠ 2026-11-22 — CPU 작은 무작위 Qwen3 · 기록 40 · R 4 · 2바퀴 = T 20)

- **골든(구현 전후)**: 기준 = `git archive HEAD`(364293d) 의 tools/sft·packages, 작업 = 이 회차 트리, 같은 fixture 로 ① 기반 출발 전체 학습 train ② 기반 출발 LoRA train(r 4 · alpha 8 · all_linear) ③ 공식 지시 출발 train-part 조각 1(probe · 경보 지점 0.10·0.25·0.50) ④ 공식 지시 출발 preflight(probe). **가중치(`model/`)·`adapter/`·`checkpoint.json`·`trace.jsonl`·`data_order.json`·generation_config·토크나이저 파일 바이트 같음**(①②③ 모두). 다른 것 = 예정된 차이뿐: manifest(소스 지문)·`resolved_config.yaml`(`params_hash_excludes` 한 줄)·measures(시간 칸 · LoRA 의 `sft.lora` 두 칸 `scale 2.0`·`target_layers 14`)·③ `train_state/state/progress.json`(`step_seconds` 칸 없음 · `sig` 는 소스 지문이 들어 바뀜 — 나머지 칸 같음)·④ report.json(`mfu_low_flag_why` 칸 없음 · 시간 칸)·plan.json(시간 칸).
- **조각 상태 바이트 반복**: 같은 조각을 다른 프로세스로 다시(재개 간격 1 — 중간 상태도 씀) → `train_state/state/` 바이트 같음 · progress.json 에 걸음 시간 칸 없음 · 걸음 시간 기록은 부분 산출 `logs/step_seconds/` 에만.
- **MFU 표시**: 문턱 1.0 → `logs/preflight_flags.json` 표시 하나 · 끝 화면 「원인 확인 필요」 · report.json·measures 에 문턱·표시 글자 없음 · `run_context.params_ignored.mfu_report_below = 1.0`. 문턱만 0.0 으로 다시 → 같은 산출 재사용(`cached: report`)·화면 표시 없음. train-part 가 문턱을 받으면 `params.command_fit`.
- **probe 거부**: 기반 출발 train·preflight 에 probe → `inputs.probe_for_instruct_start` `input_invalid`(그 run 의 `edges.probe_same` 줄 없음) · 일반 능력 벤치를 모두 평균 밖으로 둔 probe → `edges.probe_same` `input_invalid`(「경보 평균」 문구).
- **짝지을 문항 없음**: 지점 결과 item_id `p…` · 출발 결과 `r…`(같은 묶음) → `edges.alarm_same` `alarm_mismatch`, 계약 문구.
- **`over`**: 0.50 − 0.48 → 하락 2.0000000000000018%p 가 문턱 2.0 을 넘지 않음(공용 `forgetting_alarmed` 도 — 여유 없는 `>` 면 경보로 읽히는 경계).
- **음성 대조**(sft 사본 tr-5 를 일부러 되돌림 → 조각 상태 반복 시험): ① 완료 표지에 걸음 시간을 다시 실음 → `state/progress.json` 바이트 다름으로 실패 ② `seed_all` 에서 파이썬 `random` 시드를 뺌 → `state/rng_rank0.pt` 바이트 다름으로 실패(가중치·옵티마이저는 같음). 되돌린 뒤 사본 검사 문제 0.
- **시험**: S4b 자기 시험 10(빠른 6 · CPU 종단 4 — 1분 37초) · S1~S4b 전체 96 통과(20분 51초 — 기존 시험 갱신 셋: S3 `sft.lora` 여덟 칸·사본 판 tr-5, S2 공용 forget = cpt forget 본문 대조를 「tr-5 차이만 허용」으로) · `pmodel status --json` 구현 전후(그림자 출력 루트 · 기준 = HEAD archive, 작업 = 바뀐 두 폴더 덮어씀) 단계 120 가운데 다른 것은 `casegen_first_look` 하나(두 실행 사이에 다른 작업의 실제 실행이 시작됨 — 실행 가능 → 실행 중, sft·cpt 와 무관) · 낡음 35 전후 같음 · 계약 시험(도구·타입·구조·사본·gen 사본·도메인 낱말·P1 닫힘·sc00 열쇠 골든) 396 통과(건너뜀 18) · 사본 검사(`vendor check --package train` — sft tr-5 · cpt tr-3) 문제 0 · `toolspec --check` 일치 · `spec.load_tool(strict=True)` 통과.

### 31.5 계약 질문(contract-designer 몫 — 이 회차는 고치지 않음)

1. **㉳ 「`model.merges` 가 같음」의 비교 방법**(§4.1 — §31.1): 실제 세 짝은 JSON 값으로 다름(직렬화 꼴 `"a b"` 대 `["a","b"]`), 뜻(병합 규칙 목록·순서)과 실제 인코딩은 같음. 선택지 (a) 「병합 규칙을 `[왼, 오]` 두 칸 목록으로 정규화해 순서까지 같음」으로 문안을 바꿈(문자열 꼴은 첫 공백에서 가름 — 조각 안 공백 0 확인) — 세 짝 통과, 같은 글을 다른 조각으로 자르는 사본은 여전히 잡음 (b) `merges.txt`·`vocab.json` 파일 바이트 대조로 바꿈(지금 반입 산출 `tokenizer/` 에 두 파일이 있음 — 없는 토크나이저도 있을 수 있어 조건부) (c) 대조를 「같은 글 묶음(고정 시험 글)의 id 열이 같음」으로(직접 재지만 고정 글이 계약 자료가 됨) (d) ㉳ 를 뺌(㉮~㉲ 만). 그리고 지시 판에만 있는 `model.ignore_merges: false`(기반 판은 칸 없음 — 기본값)를 「칸 없음 = 기본값」으로 볼지도 함께. 추천 (a) — 문안의 의도(규칙 대조)를 그대로 두고 실제 짝이 통과하며 구현이 작음.
2. **`forgetting_alarmed` 를 tr-5 에서 이미 `over` 로 바꿈**(§31.3 3) — §19 tr-5 ③ 문안은 「`over` 를 forget 에」뿐이고 cpt.md §15.27 C6 ③ 이 그 함수를 고친다고 적음. 공용 판에서 미리 바꿨으니 C6 은 사본만 맞추면 됨 — C6 문안에 적을지.
3. **cpt `stable → pretrain` 의 걸음 시간 이어 받기**(§31.3 1) — tr-5 공용 `Checkpointer` 는 `init_state` 에서 걸음 시간을 이어 받지 않는다. C6 이 옮겨 타면 cpt 이은 run 의 `cpt.throughput` 범위가 「이번 run」으로 바뀜(sft §15 의 「이번 실행」 범위와 같아짐) — cpt.md §15.22 ③ 범위 표와 맞는지 C6 이 확인.

### 31.6 GPU 시험 대기

실장비 preflight 의 MFU 표시(문턱 = config `cpt.training.preflight.mfu_report_below` 값 — 실값이 걸리는지는 장비·R·장 수에 달림, §18) · 나머지는 §29.5 그대로.

- 〔S4b 데이터 검증 — data-engineer, ㉡ 그 보고〕 주장 여섯 항목 독립 재현과 일치(㉳ 세 짝: 새 한국어 글 370편·한글 80만 자에서도 기반·지시 id 열 같음, `tokenizer.json` 차이는 merges 직렬화 꼴·`ignore_merges`·`added_tokens` 뿐 · 골든 8 산출 53 파일 바이트 같음, 차이는 예정된 칸 + `logs/run_context.json` 의 경로·`params_ignored` · `sft.lora` 두 칸을 어댑터 텐서에서 다시 셈 · 바이트 대조 음성 대조 9종 모두 잡음). **지적 반영**: MFU 표시 문구가 `.3f` 라 작은 MFU 가 「0.000」으로 보이던 것 → 유효숫자 3자리(`7.67e-05`). 남긴 것(보고): `trainable_share` 분모는 선언 매개변수 수(실제 텐서 합과 약 3% 차 — S2 부터 같음).

## 32. 구현 회차 LN + ㉳(a)(2026-11-22 · tool-builder — cpt C6 과 한 커밋) — 구현 절

> 범위: §30 회차 **LN**(sft 몫 — postcheck 이름 옮김)과 §31.5 질문 1 의 조율자 선택 **(a)**(D2-0620 — ㉳ 토큰화 규칙 대조를 병합 규칙 정규화로 구현). 공용 엔진 사본은 tr-5 그대로. 계약 본문은 §4.1 ㉳ 줄에 비교 방법 한 구절(〔D2-0620 (a)〕)만 더했다.

- **구현한 것**: ① **㉳**(precheck `edges.chat_source_vocab` 안 — 어긋나면 `chat_source_mismatch`): `checks.tokenizer_rule_problems(출발 tokenizer/, 틀 출처 tokenizer/)` — `model.type` · **`model.merges` 를 `[왼, 오]` 두 칸 목록으로 정규화**(문자열 「a b」 = 첫 공백에서 가름 · 목록 [a, b] 그대로 · 칸 없음 = None) 해 순서까지 · **`model.ignore_merges`(칸 없음 = false)** · `pre_tokenizer` · `normalizer`(JSON 값 그대로)가 같음. 다르면 칸마다 한 줄(병합 규칙은 줄 수와 첫 다른 줄 번호·두 값). 어휘 포함 ㉮~㉰ 가 문제없이 읽혔을 때만 봄(토크나이저를 못 읽으면 그 문제 한 줄) ② **LN**: `final`·`point` postcheck `sft.lora_merged`·`sft.lora_adapter_shape` → 타입 사전 **`checkpoint.lora_merged`·`checkpoint.lora_adapter_shape`**(`training` 의 공통 칸만 읽음 — `method`·`lora{r, alpha, targets, dropout}`·`adapter_sha256`, 배율은 alpha ÷ r 로 다시 셈, sft 의 `scale`·`kind` 는 읽지 않음) + 도구 범위 **`sft.lora_meta`**(받은 `lora` 파라미터 ↔ `training.lora`·`scale`·`adapter_sha256` · 전체 학습 산출은 LoRA 칸 없음). cpt 와 같은 본문(cpt.md §15.28 (라) 의 이름 나눔).
- **설계 범위 안의 결정**(장부 재료): (가) 꼴에 맞지 않는 병합 줄(공백 없는 문자열 · 두 칸이 아닌 목록)은 그 값 그대로 한 칸 목록 — 다른 쪽과 같지 않으면 다름으로 읽힘(거부를 「꼴 오류」와 따로 두지 않음) (나) `ignore_merges` 를 비교 칸에 넣음 — 토큰화 결과를 바꾸는 규칙이고(true 면 어휘에 있는 낱말을 병합 없이 통째로) 기본값으로 읽으면 실제 세 짝이 통과 (다) 출발·틀 출처 tokenizer.json 을 이 검사가 한 번 더 읽음(어휘 읽기와 따로 — 짝당 JSON 두 번, ㉠ 8B 짝 시험 묶음 18초 안).
- **실측**(㉠ 2026-11-22 — HF 캐시 판 고정 짝 `test_sft_s2.PAIRS`): 4B·8B·14B 세 짝 모두 정규화 전 `model.merges` 다름(기반 문자열 · 지시 목록) · 기반 판 `ignore_merges` 칸 없음 · 지시 판 false → 정규화·기본값 읽기 뒤 **문제 0**(두 방향 모두). 어긋난 사본 일곱(지시 판 8B 를 고침 — 병합 두 줄 순서 바꿈 · 한 줄을 같은 글의 다른 자리에서 가름 · 마지막 줄 뺌 · `pre_tokenizer` · `normalizer` · `model.type` · `ignore_merges = true`)은 **각각 그 칸 한 줄로 거부**, 지시 판 병합을 문자열 꼴로 다시 쓴 사본은 통과. S1 의 실제 짝 시작 전 검사(`test_real_pair_vocab_inclusion_passes` — Qwen3-8B 기반 출발 · 지시 판 틀)는 ㉳ 를 더한 뒤에도 통과.
- **시험**: S2 에 빠른 넷(실제 세 짝 · 어긋난 사본) · S2 `test_forget_copy_matches_cpt` 를 「cpt 사본 = sft 사본 = 정본 · cpt forget.py 없음」으로(cpt C6 이 cpt forget.py 를 지움) · S3 음성 손잡이 기대 이름(`no_scale` → `checkpoint.lora_merged` · `adapter_sha` → `checkpoint.lora_adapter_shape` + `sft.lora_meta`). 전체 sft 100 통과(21분 58초) · 계약 시험 결과·status 전후는 cpt.md §15.28 시험 줄.
- **산출 정체**: 소스 지문이 바뀌어 모든 sft 산출의 content_id 가 바뀜 — 끝난 sft run 없음(`output/sft` 없음 ㉠) · 새 파라미터 없음 · `contract_version` 1 그대로.
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1 `dsm/tools/train/run.py`): v1 지시학습은 기반 토크나이저 그대로 렌더해(틀 출처 없음) 출발과 틀 출처의 토큰화 규칙을 대조할 일이 없었음 — 가져올 동작·골든 없음. 버림 — 토크나이저 동일성을 모델 이름으로 믿던 짜임 → 파일의 규칙 칸을 직접 대조.

## 33. 구현 회차 공용 엔진 tr-6(2026-11-22 · tool-builder — cpt 와 한 커밋, D2-0621 조율자 선택 ①②) — 구현 절

> 범위: 공용 엔진 사본 tr-5 → **tr-6**. 무엇을 바꿨는지·설계 범위 안의 결정·비용 어림·음성 대조의 정본은 `docs/tools/cpt.md` §15.29(같은 공용 코드) — 여기는 sft 몫만.

- **sft 에 닿는 것**: ① `final`·`point` 의 `checkpoint.lora_merged` 가 **대상 층 전부**를 다시 셈(sft `checks.lora_type_problems` 는 그대로 — 공용 `lora.merged_problems` 가 바뀜) ② 분할 `train-part`(num_gpus ≥ 2)의 `train_state` DCP `state/.metadata` 에 무작위 `save_id`·부분 산출 절대 경로가 들지 않음 — 같은 조각을 두 번 돌리면 분할 상태도 같은 content_id. 한 장 경로는 tr-5 에서 이미 같은 바이트(S4b).
- **골든 전후**(㉠ 2026-11-22, 기준 = `git archive HEAD`(159219e) · CPU 작은 무작위 Qwen3 · 기록 40): 8 run(지시 출발 전체 train · LoRA train · train-part 조각 1 전체·LoRA 한 장 · 전체 분할 2 순위 · 기반 출발(틀 출처) 전체·LoRA train · preflight) 220 파일 — 상태 같음, **가중치·adapter/·checkpoint.json·trace.jsonl·data_order.json·rng 바이트 같음**, 다른 71 파일 = 시간 칸·logs·manifest·`progress.json` `sig`(소스 지문)·분할 `.metadata` 하나(`storage_meta` 만 — 상태 사전·저장 자료 칸 같음). LoRA run 셋 모두 대상 층 전부 다시 셈에서 통과.
- **반복 결정성**(㉠): 분할 2 순위(CPU gloo) `train-part` 조각 1 을 두 번(다른 출력 뿌리) → `train_state` 의 `state/` 전 파일 바이트·**content_id 같음** — 전체(`42b067f6…`)·LoRA(`99d1839f…`) 모두(다른 파일은 manifest `created`·measures 시간·run_context 뿐). 음성 대조 — 기준 트리(tr-5)로 같은 반복은 전체·LoRA 모두 `state/.metadata` 가 달라 content_id 다름.
- **시험**: S3 판 고정 줄 `tr-5` → `tr-6`. 새 시험은 cpt `tests/test_cpt_tr6.py`(같은 공용 코드 — sft 사본은 정본과 같은 바이트임을 S3 `test_lora_module_is_the_shared_copy` 와 `vendor check` 가 봄). 전체 sft 100 통과(22분 10초) · 계약 시험은 cpt.md §15.29 시험 줄.
- **산출 정체**: 소스 지문이 바뀌어 모든 sft 산출의 content_id 가 바뀜 — 끝난 sft run 없음(`output/sft` 없음 ㉠) · 새 파라미터 없음 · `contract_version` 1 그대로.
- **v1 에서 가져온 것/버린 것**: cpt.md §15.29 와 같음(v1 지시학습도 같은 `dsm/tools/train/run.py` — LoRA·재개 상태 바이트 대조 없음).

## 34. 학습 도구 감사 고침(2026-11-22 · tool-builder — cpt.md §15.30 과 한 커밋, 감사 TT3·TT4·TT7 · D2-0624) — ①②③ 은 계약 문안, 나머지는 구현 기록

**① 산출 정체와 소스 지문**(TT7): §14 에 한 문단을 더함 — 소스를 한 글자라도 고치면 모든 sft 산출의 content_id 가 바뀌는 까닭(실행 열쇠의 소스 지문이 trace·학습 상태의 `sig` 와 `resolved_config.yaml` 로 산출 안에 듦)과, **첫 GPU sft run 뒤** 소스를 고치는 회차의 운용(고치기 전·뒤 같은 fixture 골든 바이트 대조 → `tools/sft/tool.toml` `[compat]` 주석에 증거 → `compatible_from` 선언). tool.toml 에는 **주석 자리만**(끝난 run 없음 — 증거 없이 켜 두면 다음 소스 고침에서 낡아야 할 run 이 호환으로 읽힘).

**② 실행 열쇠 밖 값과 출발 점검**(TT3 — §30 원칙 ⓐ): `gpu_peak_tflops` 는 **실행 열쇠 안**(preflight 만 · 기본 null 이면 params 해시에서 빠짐 — 점검 ⑦ MFU 측정값이 이 값에 기댐, cpt §15.30 ② 와 같은 규칙 — 관문을 가진 cpt 와 같은 뜻 같은 이름, §30 ⓒ). `resume_every_steps` 는 cache_ignore 그대로 · 출발 점검의 재개 간격에 기대는 칸(plan.json·measure `sft.plan` 의 `resume_every_steps`·`resume_saves`·`device_time`, ⑦ 의 `disk`)을 **`logs/plan_device_time.json`** 으로. `mfu_report_below`(표시 문턱)는 §30 S2-1 그대로(cache_ignore · logs 표시).

**③ 「표본 층 셋」 → 「대상 층 전부」 · 대상 밖 텐서**(TT4): §10 6·§11 ⑧ 의 문안을 구현(tr-6 — 대상 층 전부)에 맞추고, 같은 사후 검사 `checkpoint.lora_merged` 에 **병합본의 대상 밖 텐서 = init 을 병합본 자료형으로 바꾼 값과 바이트 같음**을 더함(공용 엔진 tr-7 — cpt.md §15.30 ③).

- **구현한 것**: `checks.CACHE_IGNORE` 에서 `gpu_peak_tflops` 를 빼고 `params.ADDED_PARAMS_OMIT_IF_DEFAULT` 에 더함(tool.toml `cache_ignore`·`[parameters]` 는 `toolspec --write`) · `preflight.py` 의 `PLAN_LOG_KEYS`(`{scope, resume_every_steps, resume_saves, device_time, disk}`) · 사본 tr-7 · tool.toml 머리 주석과 `[compat]` 주석 자리.
- **시험**: S2 계획 칸 자리(logs 파일에서 읽음 · plan.json 에 없음 · ⑦ 에 disk 없음) · S3 판 고정 줄 `tr-6` → `tr-7`.
- **산출 정체**: 소스 지문이 바뀌어 모든 sft 산출의 content_id 가 바뀜 — 끝난 sft run 없음(`output/sft` 없음 ㉠ 2026-11-22).
- **호환·검증**(㉠): 같은 fixture 골든(8 run — 전체·LoRA·조각·점검) 데이터 파일 차이 0(LoRA 는 원래 감쇠 0 이라 바이트 같음) · 점검은 plan.json·report.json·measures 가 바뀌고 logs 파일이 새로 생김 · status 전후 다른 단계 0 · 시험 sft 100 통과 · data-engineer 독립 검증 sft 97/97 같음·점검 칸 이동 확인(cpt.md §15.30).

## 35. 배선 기록 S5(2026-11-22 — contract-designer · 4B 배선 계획 `docs/design/qwen3-4b-current-server.md` §11 W10·W11·W13·W15 · 레시피·설정·흐름·레시피 시험만, 도구 코드·tool.toml 불변 — 이 절이 §7·§19 S5 줄의 「배선 회차가 정함」 자리를 채움)

> 근거: D2-0579 [1]·[5] · D2-0563(감쇠 구간 체크포인트 3개 평균) · D2-0590·D2-0592 · D2-0597(Q2-218·220·221·225~227) · D2-0603 ② · D2-0608 · D2-0635·D2-0636 · D2-0640(A0-w) · D2-0642(MX-w) · D2-0644(CP-w). 2026 기출 내용 없음. 실행(`pmodel run`)·GPU·원격 호출 없음.

**① 단계**(흐름 `research` uses 에 모두 · 산출 이름 끝 `-qwen3-4b` · 자료 S = `sft-mix-qwen3-4b@approved`(mix `sft_main`) · S_C = `sft-mix-c-qwen3-4b@approved`(`sft_instruct_start`) · 틀 출처 = `model-ckpt.qwen3-4b-instruct@gate_passed`)

| 단계(run) | 명령 | 출발(init) · 자료 | 점검 · 그 밖 입력 | 갈래 값(config) |
|---|---|---|---|---|
| `sft_pre_full` | `preflight` | 4B 기반 · S | chat_source | `sft.training.*` · `base_model.training_method` · 두 장 |
| `sft_pre_lora` | `preflight` | 4B 기반 · S | chat_source | `sft.lora_arm.*` · 한 장 |
| `sft_pre_c` | `preflight` | 4B 지시 · S_C | probe(점검 ⑨) | `sft.instruct_start.*` · `lr_points.p2` · `sft.alarm.eval_points_share` · 한 장 |
| `sft_short_fullcpt_fullsft`(s1 주석 · s2) | `train` | 시범 전체 CPT merged · S × `sft.training.short_share` | `sft_pre_full` · chat_source | 전체 |
| `sft_short_loracpt_lorasft`(s1 · s2) | `train` | 시범 LoRA CPT merged · 〃 | `sft_pre_lora` · chat_source | `sft.lora_arm` · 한 장 |
| `sft_short_loracpt_fullsft`(s1 · s2) | `train` | 시범 LoRA CPT merged · 〃 | `sft_pre_full` | 전체 |
| `sft_short_fullcpt_lorasft`(s1 주석 · s2) | `train` | 시범 전체 CPT merged · 〃 | `sft_pre_lora` | `sft.lora_arm` · 한 장 |
| `sft_short_b0_full`(s1 · s2) · `sft_short_b0_lora`(s1 · s2) | `train` | 4B 기반 · 〃 | `sft_pre_full` · `sft_pre_lora` | 전체 · LoRA |
| `sft_c_seg1`(lr1·lr2·lr3) | `train-part` | 4B 지시 · S_C | `sft_pre_c` · probe | `sft.instruct_start.*` · `lr_points.p<n>` · `alarm_points` |
| `sft_c_seg2` · `sft_c_seg3`(lr1~3) | `train-part` | 〃 | + 이음 넷(앞 조각 `train_state`·`point` · `ev_c_seg<i−1>` 감시 넷 · A0-w `a0-gen-watch-*.qwen3-4b-instruct`) | + `alarm_judge` ← 덩이 `sft.alarm.instruct_start` |
| `sft_c_final`(lr1~3) | `train` | 〃 | 이음 넷(조각 3) | 〃 |
| `sft_b1_pilot5` | `train` | 본 CPT merged · S × `sft.alarm.pilot_share` | `sft_pre_full` · chat_source | 전체 |
| `sft_b1_main`(s1 · s2 주석) | `train` | 본 CPT merged · S 전부 | `sft_pre_full` · 파일럿 셋(`sft_b1_pilot5` final · `ev_sft_pilot5` 둘 · A0-w `a0-gen-tune(-pool).qwen3-4b-instruct`) | 전체 + `pilot_gate` ← 덩이 `sft.alarm.base_start_pilot` |
| (주석) `sft_b0_pilot5` · `sft_b0_main`(s1·s2) | `train` | 4B 기반 · S | B1 과 같은 꼴 | 열린 결정 Q2-233 |
| (주석) `sft_short_learning_curve` | `train` | 시범 전체 CPT 첫 시드 `stable` 의 `points` 한 지점 | `sft_pre_full` | 지점 토큰 잎(아래 ④) |

공통 실음: `schedule` ← `sft.training.schedule` · `seq_len` ← `sft.training.seq_len` · `memory` ← `sft.training.memory` · `resume_every_steps` ← `sft.training.resume_every_steps` · `generation_template_required` ← `sft.generation_template_required` · `gpu_memory_gb`·`headroom_share` ← `compute.*` · (전체만) `num_gpus` ← `compute.gpus` · (점검만) `gpu_peak_tflops` ← `compute.gpu_peak_bf16_tflops` · `mfu_report_below` ← `cpt.training.preflight.mfu_report_below`(§11 ⑦ — cpt 와 같은 잎).

**② 설계 범위 안의 결정**(장부 기록 요청)

- (가) **CPT 출발 = 그 사전학습 run 의 `merged`**: D2-0563 「감쇠 구간 체크포인트 3개 평균」이 그 run 의 모델(cpt.md §15.7 · §15.31 ④). §7 표의 「CPT `final`(또는 `merged` — 사람이 고름)」을 `merged` 로 고정 — 2×2 · 5% 파일럿 · 본 B1 모두 같은 꼴(갈래 사이 비교가 같은 「모델」 정의).
- (나) **시드 = 출발 CPT 일정의 시드 잎을 그대로 읽음**(`cpt.training.schedule.seed` · `cpt.training.arms.full_seed_2_schedule.seed` · `cpt.training.arms.lora_seed_<k>_schedule.seed`): 「지시학습 시드는 그 CPT 시드와 짝」(§7)을 사본 없이 구조로. 짧은 B0 는 전체 CPT 시드 두 값(2×2 와 같은 값). C 는 `sft.instruct_start.seed`(0 — 새 잎).
- (다) **경보·파일럿 판정 덩이와 파라미터 꼴 맞춤 — 지점 몫·파일럿 몫을 덩이 밖으로**: 레시피는 덩이 하나를 파라미터 하나로 싣고(spine `params_from_config`) `alarm_judge`·`pilot_gate` 는 각각 세 칸·두 칸만 받는다(extra 거부). 옛 덩이 `sft.alarm.instruct_start` 에 `eval_points_share`, `sft.alarm.base_start_pilot` 에 `pilot_share` 가 함께 있어 덩이를 그대로 실으면 `param_invalid` → 두 잎을 **`sft.alarm.eval_points_share`·`sft.alarm.pilot_share`** 로 옮김(값·뜻 그대로 — `sft.alarm` 은 cf1 덩이 선언이라 선언 추가 없음, 읽던 run 없음). 사람이 적는 인정 키의 자리(`sft.alarm.instruct_start.acknowledged_until_share` · `sft.alarm.base_start_pilot.acknowledged_pilot`)는 그대로라 도구 오류 안내(`sft_forgetting_alarm`·`sft_pilot_gap` recovery)가 맞다. 도구 문서 줄 셋(tool.toml `alarm_points` doc · `records_share` 출처 · checks.py `params.alarm_shares` 문구)이 옛 자리를 적고 있음 — 아래 ⑥.
- (라) **C 학습률 탐침 = 단계 안 run 셋**(`lr1`·`lr2`·`lr3` — cpt §15.31 (나) 와 같은 까닭: 입력이 같아 막힘도 같음). 조각 사슬 21 단계(§7)는 **조각 넷 + 지점 평가 셋 = 일곱 단계 × run 셋**. 학습률 점은 config `sft.instruct_start.lr_points`(정본 `lr_probe` 의 사본 — 레시피 시험이 묶음). 점검 `sft_pre_c` 는 가운데 점(일정 칸은 대조 밖).
- (마) **경보 판정 덩이는 이음 조각만**(`sft_c_seg2`·`seg3`·`final`) — 첫 조각은 판정할 지점이 없음(받아도 거부는 안 하지만 실을 까닭이 없음).
- (바) **본 크기·시범 모두 점검을 받음**(§7 「그 밖 입력」 그대로): 점검 하나가 (자료, 모델 모양, 방식)마다 — 기반·CPT 출발은 4B 기반 모양 점검 하나를 함께 씀(`edges.preflight_same` 의 모양 칸 = init `model/config.json` sha256). **위험**: cpt 내보내기의 `config.json` 이 기반과 바이트가 다르면(HF 저장의 버전 칸 등) CPT 출발 run 이 시작 전 `preflight_mismatch` — GPU 를 쓰기 전에 걸리므로 그때 CPT 산출마다 점검 단계를 더함(조율자 — G1 에서 첫 CPT merged 의 `config.json` 을 기반과 대조).
- (사) **LoRA 지시학습·C = 한 장**(`num_gpus` 를 싣지 않음 — 시드 둘·탐침 점 둘을 장마다 동시에, cpt §15.31 (라) 와 같음). 전체 지시학습 = 두 장.
- (아) **5% 파일럿은 B1 만 살림**: B0 본·B1 둘째 시드는 열린 결정 Q2-233(추천 (가)) — 사람 확인 대기라 주석(단계 `sft_b0_pilot5`·`sft_b0_main` · run `sft_b1_main` s2 · 평가 run 함께).
- (자) **시범 전체 CPT 첫 시드의 출발은 주석**: 사람이 바닥을 고르기 전엔 어느 바닥 탐침 run 의 `merged` 인지 정해지지 않고 레시피는 입력을 설정으로 고르지 못한다 → 2×2 (1)·(4) 의 s1 run 과 그 평가 run 을 자리표 `<고른 바닥>` 으로 주석. 사람이 `cpt.decay_floor` 를 적는 회차에 그 이름으로 바꿔 풂(레시피 시험이 「자리표 + 주석」 또는 「바닥 merged 하나를 두 갈래가 함께」를 확인).

**④ 잇지 못한 것**
- **학습 곡선**(`experiments.arms.learning_curve` — 지점 셋의 짧은 지시학습): 주석 초안. ⓐ `init_point_tokens` 는 정수 값이라 몫(`experiments.learning_curve_checkpoints` 0.25·0.5·0.75)을 레시피가 셈하지 못하고 시범 자료 토큰 수가 정해져야 값이 나옴 ⓑ cpt 평가 지점(`cpt.training.checkpoints` — 2,500만·5,000만·1억·2.5억 뒤 5억 간격)은 토큰 고정이라 시범(약 6억)의 0.25·0.5·0.75 지점이 내보내지지 않음. 푸는 순서: 시범 blend 승인 → 지점 토큰 셈 → `eval_points_tokens` 에 더할지 사람 확인(사전학습 run 의 열쇠가 바뀌므로 돈 cpt run 이 없을 때) → 지점 잎 실키 + 단계 풂.
- **CPT 평가 지점의 생성 채점**: 지점 묶음(`checkpoint_series`)은 eval `evaluate` 가 받지 않음 — 지점마다의 망각·개발 기출은 학습 중 probe 채점(cpt trace)이 잼(eval.md §33).

**⑤ 막힘과 푸는 법**(㉠ `pmodel status --json` — 이 회차 뒤)

| 막는 것 | 단계 | 푸는 법 |
|---|---|---|
| 혼합 S·S_C 승인 없음(`sft-mix-qwen3-4b`·`sft-mix-c-qwen3-4b`) | 점검 셋 · 짧은 지시학습 여섯 · C 사슬 · 5% 파일럿 · 본 B1 | 앞 회차 막힘 그대로 — 재작성 전체 승인(W3) · Q2-234·235·236 · 총 건수(D2-0625) → `sft_main`·`sft_instruct_start` 승인 |
| 4B 기반·지시 반입 산출 없음 | 모두(`ev_cpt_init` 은 화면 첫 줄이 이것) | W1 — 사람이 `base_model.fetch_enabled` · 영수증 승인 |
| `forgetting-probe.qwen3-4b-instruct` 판 없음 | `sft_pre_c` · C 사슬 | A0-w probe instruct run 전체 실행 → 승인 → 참조 13 곳을 그 판 번호로 |
| A0-w 결과 승인 없음(`a0-gen-watch-*`·`a0-gen-tune(-pool)` 의 4B 지시) | `sft_c_seg2`~`final` · `sft_b1_main` | A0-w 실행 순서 ③ |
| CPT 시범·탐침·본 산출 승인 없음 | 2×2 넷 · `ev_cpt_*` · 5% 파일럿 · 본 B1 | CP-w 실행 순서(blend 승인 → 점검 → 탐침 → 사람 학습률 → 시범 → 사람 바닥 → 본) |
| 바닥 미정(`cpt.decay_floor` = probe) | 2×2 (1)(4) 의 s1(주석) | 사람이 바닥을 고른 뒤 `<고른 바닥>` 을 바꿔 주석 풂(§35 ② (자)) |
| 앞 단계 산출 승인 없음(사슬 안) | `ev_*` · 다음 조각 · 본 B1 · 관문 | 차례대로 실행·`pmodel decide` |
| 열린 결정 Q2-233 | B0 본 · B1 둘째 시드(주석) | 사람 결정 뒤 주석 풂 |
| 학습 곡선 지점 값(§35 ④) | 학습 곡선(주석 초안) | 시범 blend 승인 뒤 지점 토큰 셈 · 사람 확인 |

- **낡음 확인** ㉠(`pmodel status --json` 전후 — `work/s5-evw/status_{before,after}.json`, 각 약 15분): 기존 485 항목(단계 + run)의 상태·이유 차이 **0**(그 사이 남의 커밋 없음 — HEAD de72b23 같음) · 새 단계 29 모두 「막힘」(화면의 첫 미해결 참조 = 혼합 S·S_C 승인 · 사전학습 산출 승인 · 앞 조각 산출 승인). 혼합·사전학습 자료 단계가 `cfg_sft ← sft` 덩이 통째(보기 — 실행 열쇠 밖)를 읽지만 상태 변화 없음.

**⑥ 영향받는 도구**: 코드 변경 없음. 문서 줄 셋(도구 관리자 다음 회차 — 동작 무관): sft `tool.toml`·`params.py` 의 `alarm_points` doc 「config sft.alarm.instruct_start.eval_points_share」 → `sft.alarm.eval_points_share` · `checks.py` `params.alarm_shares` 문구 같은 자리 · `pilot_gate` 문구 「config sft.alarm.base_start_pilot.exam_gap_pp·acknowledged_pilot」 은 그대로 맞음. 레시피 시험 `packages/pmodel-testing/tests/test_recipe_sft_evw_wiring.py`(test-engineer 검토 요청) · `tools/eval/tests/test_eval_a0_wiring.py` 의 A0 단계 모으기를 each_model 단계로 좁힘.

## 36. 4B 배선 감사 QW1 고침 — 출발 전 점검의 「모델 모양」 칸(2026-11-22 · tool-builder — 감사 `docs/reviews/2026-11-23_q4b-wiring-audit.md` QW1 · 장부 D2-0646) — 구현 절

> 이 절은 §11 `edges.preflight_same`·§27 12번·§35 ② (바)의 「init `model/config.json` sha256」을 **바이트 sha256 이 아니라 뜻 있는 모양의 정규화 sha256** 으로 읽게 바꾼다(칸 이름 `model_config_sha256`·report.json `equipment` 키 목록은 그대로 — 타입 `sft_preflight` 의 키 불변). 계약 문안(§11 문장·`types.toml` `sft_preflight` 주석 1490~1491 줄)의 맞춤은 contract-designer 몫(보고).

**① 무엇이 틀렸나** — 점검 `sft_pre_full`·`sft_pre_lora` 의 init = 4B 기반 반입본(HF 파일 그대로, transformers 4.51.0 저장), 받는 쪽 CPT 출발 run 의 init = cpt `merged`(학습 이미지 transformers 5.19.0 의 `save_pretrained` 로 다시 씀). 바이트 sha 는 저장 흔적만으로 어긋나 시작 전 `preflight_mismatch`. tiny 사슬은 같은 저장기라 시험이 숨김.

**② 실측 ㉠**(GPU 없이 config 만 — `AutoConfig` → meta 장치 `from_config(dtype=float32, attn_implementation=sdpa)` → `gradient_checkpointing_enable` → `config.dtype = "bfloat16"` → `config.save_pretrained`, cpt `engines/hf.py` 저장 경로와 같은 순서, `envs/train-hf` transformers 5.19.0):

| 반입본 | 다시 저장했을 때 달라진 칸 |
|---|---|
| `qwen3-8b-base`(4.51.0 저장) | `transformers_version` 4.51.0 → 5.19.0 · `torch_dtype` 빠짐(`dtype` 은 남음) · `rope_theta`·`rope_scaling`(null) → `rope_parameters{rope_theta, rope_type: default}` · `layer_types`(36 개 모두 `full_attention`) 새로 · `pad_token_id: null` 새로 |
| `qwen3.5-9b-base`(5 꼴 저장) | `transformers_version` 새로 · `bos_token_id`·`pad_token_id: null` 새로 · `partial_rotary_factor: 0.25` 맨 위에 베낌(덩이 안 값과 같음) · `tie_word_embeddings: false` 새로 |
| `gemma-4-12b` | `transformers_version` 새로 · `global_head_dim`·`num_global_key_value_heads` → `per_layer_config{층: {head_dim, num_key_value_heads}}` 로 바꿔 씀 |

**4B 직접 실측** ㉠: 사람이 받아 둔 HF 캐시의 고정 판(`Qwen/Qwen3-4B-Base` 906bfd4b… · `Qwen/Qwen3-4B` 1cfa9a72…, 둘 다 4.51.0 저장) config 를 같은 경로로 다시 저장 — 차이 칸은 8B 와 같은 꼴(+ `dtype` 새로), 정규화 뒤 모양 **같음**(둘 다). 8B 반입본과 재저장본도 모양 **같음** ㉠(시험 재료로 두 파일을 그대로 둠: `tools/sft/tests/data_qw1/`).

**③ 모양 정의**(`checks.model_shape` — 빼는 칸 목록 방식):
- 뺌: `transformers_version`·`_name_or_path`·`_commit_hash`·`_attn_implementation_autoset`(저장 흔적) · `use_cache`(생성 때 KV 캐시 손잡이 — 학습 순전파는 늘 `use_cache=False`).
- 한 꼴로: `torch_dtype`(4)·`dtype`(5) → `dtype` · `rope_theta`·`rope_scaling`·`rope_parameters`·맨 위 `partial_rotary_factor` → `rope{rope_theta, rope_type(없으면 default), …}`(`type` → `rope_type`) · 값 null = 칸 없음은 5 저장기가 null 로 적는 칸(`pad_token_id`·`bos_token_id`·`eos_token_id`)과 미닫이 창을 끈 구조(`use_sliding_window: false`)의 `sliding_window` 만(다른 칸의 null 은 클래스 기본값과 달라 남김) · `layer_types` 가 모두 `full_attention` 이고 미닫이 창이 꺼졌으면(`use_sliding_window: false` 또는 `sliding_window: null`) 뺌 · 정수 값 실수(1000000.0) → 정수 · `text_config` 같은 안쪽 덩이도 같은 규칙.
- 남김: 나머지 전부 — `architectures`·`model_type`·`hidden_size`·`num_hidden_layers`·`num_attention_heads`·`num_key_value_heads`·`head_dim`·`intermediate_size`·`vocab_size`·`max_position_embeddings`·`tie_word_embeddings`·`hidden_act`·`rms_norm_eps`·`attention_bias`·`attention_dropout`·미닫이 창 칸·`bos/eos_token_id` 등.
- **설계 범위 안의 결정**(장부 기록 요청): 「넣는 칸 목록」 대신 「빼는 칸 목록」 — 모르는 새 칸(새 구조의 `linear_*`·`mtp_*` 등)이 모양에 남아 **어긋남 쪽으로** 틀림. 어긋남의 값 = 점검을 한 번 더 돌림(GPU 점검 run + 승인), 다른 모양을 같다고 받는 쪽의 값 = 메모리·처리량·재개를 증명하지 않은 run. 그래서 Qwen3.5(`tie_word_embeddings` 칸 없음 ↔ false)·Gemma(`per_layer_config`) 재저장본은 지금 정의로 **어긋남**(안전한 쪽) — 4B·8B·14B Qwen3 사슬은 통과. 그 둘을 학습할 때 필요하면 정규화 규칙을 더함(구조 표 판 올림).
- 해시 = 모양의 정규 JSON(`sort_keys`·`(",", ":")`·`ensure_ascii=False`) sha256, 값 꼴 `sha256:<64>` 그대로.

**④ cpt 쪽** — 결함 없음 ㉠: cpt `edges.preflight_same`(`tools/cpt/src/pmodel_cpt/checks.py` `preflight_same_problems`)은 모델 모양이 아니라 **init content_id** 를 대조하고, 4B 배선의 cpt 점검과 받는 run 은 같은 반입 기반을 init 으로 받음. 그래서 공용 함수(`packages/pmodel-train`)로 옮기지 않음 — cpt 가 CPT 산출에서 다시 출발하는 사슬이 생기면 그때 같은 정의를 공용으로.

**⑤ 시험**: `tests/test_sft_qw1.py`(26) — 실제 반입본 ↔ 5.19 재저장본 바이트 다름·모양 같음 · 저장 흔적 칸 넷 무시 · 모양 칸 14 가지 바꿈 거부(층 수·어휘·hidden·head·kv head·FFN·위치 길이·묶음·head_dim·구조 이름·rope_theta·dtype·yarn 확장·미닫이 창) · 재저장 꼴에서 바꾼 층 수·어휘·rope·미닫이 층 거부 · 4/5 rope 꼴 같음 · 안쪽 덩이 · null·칸 없음 반례 셋(아래 ⑦) · `edges.preflight_same` 통합(반입 기반으로 만든 점검 + cpt 재저장 init → 통과, 층 28·어휘 다른 init → `model_config_sha256` 칸 어긋남). `test_sft_s2.py` 의 점검 report 대조 한 줄을 새 정의로. 음성 대조 ㉠: 바이트 sha 로 되돌리면 통과 시험 둘 실패 · 모양을 빈 표로 만들면 거부 시험 16 실패.

**⑥ 낡음·호환**: 진짜 출력 루트에 sft 산출 없음 ㉠(`output/sft` 없음) → `[compat]` 불필요. 실행 열쇠의 `source_digest` 는 바뀌나 끝난 run 이 없어 낡는 것 없음 — `pmodel status --json` 전후는 아래 respgen.md §18 ⑥ 과 함께 잼.

**⑦ 독립 검증**(data-engineer ㉠ — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/qw1-de/`): 받아들임 — 4B 기반·4B 지시·8B 반입본을 실제 가중치로 cpt 저장 경로(`engines/hf.py`)·참조 모델 경로(`pmodel-train` `state.py` — LoRA 병합·분할 학습 저장·지점)·meta 경로로 다시 저장해 셋 모두 모양 같음, 놓친 저장 경로 없음. 거부 — 실제 모델 넷(4B·4B 기반·4B-2507·8B) 해시 모두 다름, 4B 한 칸 변이 24 모두 다름. **반례 셋**(합성 config — 처음 정의에서 같은 해시인데 5.19 가 다른 모델을 세움): ⓐ `num_key_value_heads` null ↔ 칸 없음(kv 16 ↔ 클래스 기본 32) ⓑ 미닫이 창을 켠 구조의 `sliding_window` null ↔ 칸 없음(0층 ↔ 18층) ⓒ 같은 구조의 `layer_types` 전부 full 명시 ↔ 칸 없음 → ③ 의 null 규칙·`layer_types` 규칙을 좁혀 닫음(시험 `test_null_vs_absent_not_folded_where_defaults_differ`), 실제 4B·8B 재저장본은 그대로 같음 ㉠. 남은 것(안전한 쪽이거나 실제로 안 생김): `rope_parameters` 와 맨 위 `rope_scaling` 이 함께 있고 다르면 덩이를 택함(5 저장기는 덩이만 씀) · 칸 이름 `model_config_sha256` 이 이제 모양 해시(이름 유지 — 타입 키 불변, ux 확인 요청).

## 37. 판 6 문안 — v1 지시학습 분석 후속: 갱신량 비교 파일럿 · 스파이크 · 원천별 분포 격차 · 갱신량 보고 · C 응답 모델 대조 · 문서 정정(사람 결정 D2-0662, 계약 문안 2026-11-23 · contract-designer — 구현 회차 S6 대기)

> 근거: 장부 **D2-0662**(① C 갈래 일반 몫 자기 생성 — 생산은 respgen `selfgen`(`docs/tools/respgen.md` §21)·받기는 mix(`docs/tools/mix.md` §36), 이 도구는 C 의 응답 모델 대조만 ② 연구 갈래 전체 지시학습 5% 파일럿에 학습률 1e-5·걸음당 64 기록 한 점 ③ N1·N2·N4(이 도구) · N3(mix) · N5(eval §37) ④ N6 문서 정정) · D2-0661(분석 `docs/research/2026-11-23_v1-sft-deep-analysis.md` §4.2) · D2-0595(실행 열쇠 밖 설정이 측정값을 바꾸지 않게 — 문턱 판정은 logs). 이 절이 앞 절과 겹치면 이 절이 이김. 바뀐 본문 자리에는 〔판 6〕 표시. 2026 기출 내용 없음. 수치 ㉠ = 이 회차가 셈 · ㉡ = 원문에서 읽음 · 어림 = 가정을 밝힌 계산.

### 37.1 무엇이 바뀌나

| | 자리 | 무엇 | 코드 |
|---|---|---|---|
| ① | 시작 전 검사 | C 의 혼합 안 출발 모델 응답(자기 생성·자기 재작성)의 모델 = `init` · 기반 출발 혼합에 자기 생성 기록 거부 | S6 |
| ② | §7 갈래 표 · 배선 | B1 5% 파일럿 **갱신량 비교 점**(학습률 1e-5 · 걸음당 64) — 새 명령·파라미터 없음, config 잎 둘과 단계 셋 | 배선만(SG-w) |
| ③ N1 | 공용 엔진 · measure | 스파이크 셈 `spike-1` → `sft.spikes`(cpt 는 `cpt.spikes`) | S6 · tr-8 · cpt 몫 |
| ③ N2 | preflight ③ | 분포 격차를 원천별로(`gap-2`) · 중앙 원천의 1.3 배 넘는 원천 표시(logs) | S6 |
| ③ N4 | measure | `sft.lr_sum`(학습률 합) — 손실 토큰 합·걸음은 있는 칸(`sft.tokens.loss`·`sft.steps.T`) | S6 |
| ④ N6 | §26.1 버림 ③ | v1 「응답만 손실 아님」은 10월 판 코드의 기술 — 실행 판은 응답만 손실 | 문서(이 회차) |

### 37.2 ① C 의 응답 모델 = 출발 모델(시작 전 검사 `inputs.self_responses_match_init` — 새)

- **공식 지시 출발**(init 선언 `from_tokenizer` · `init.mode = pretrained` — `train`·`train-part`·`preflight`): `records` 안 기록의 `meta.selfgen.model.content_id`(있으면)와 `meta.rewrite.model.content_id`(`applied = true` 이고 model 이 null 이 아닌 것 — 원 응답 유지 과제 `rw-keep-1` 은 null ㉡ respgen.md §20.5 ①)가 **모두 `init` content_id 와 같아야** 한다. 다르면 `input_invalid`(「C 갈래 혼합에 출발 모델 <init 이름> 이 아닌 모델 <이름·content_id 앞 12자> 의 응답이 <n> 건 있습니다 — 배포 출발(config base_model.deploy_start)을 바꿨다면 그 모델로 다시 쓴 재작성·자기 생성 산출로 혼합을 다시 냅니다」). 까닭: D2-0584 ③(C 는 자기 재작성)·D2-0662 ①(C 일반 몫 자기 생성)의 「자기」를 학습 직전에 기록 칸으로 확인한다(혼합의 `inputs.rewriter_single` 은 같은지만 보고 출발 모델을 모름 — mix §36.3 ③). 4B 배선은 셋 다 `model-ckpt.qwen3-4b-instruct@gate_passed` 라 통과 ㉡(sft.md §35 ① · respgen.md §17).
- **기반 출발**(그 밖 모든 갈래): `meta.selfgen` 이 있는 기록이 하나라도 있으면 `input_invalid`(「연구 갈래 혼합에 C 갈래 출발 모델의 자기 생성 기록이 있습니다(D2-0662 ① — B 는 외부 응답 그대로)」) — mix `inputs.self_gen_line` 과 같은 규칙을 소비자가 기록 칸으로 한 번 더(혼합 보증은 manifest 로 확인하는 것이 원칙이나(§13 `inputs.records_requires`) 이 규칙은 혼합 판 10 전에 만든 혼합 산출에는 없으므로).
- 판정은 기록 칸 셈이라 GPU 를 쓰기 전 수 초.

### 37.3 ② 5% 파일럿 갱신량 비교 점(D2-0662 ② — 닫힌 2e-5·16 은 그대로)

- **갈래 표 한 줄**(§7 〔판 6〕 줄): B1 5% 파일럿과 **같은 자료·같은 출발·같은 시드·같은 바퀴·같은 일정 꼴**에 `lr` = 1e-5 · `records_per_step` = 64 만 바꾼 `train` 하나. 배선(다음 회차 SG-w — `docs/design/qwen3-4b-current-server.md` §12): 단계 `sft_b1_pilot5_alt`(init 본 CPT merged · records S × `sft.alarm.pilot_share` · `lr` ← **`sft.training.pilot_alt.lr`** · `records_per_step` ← **`sft.training.pilot_alt.records_per_step`** — 제안 잎 둘, 값 1.0e-5·64 는 D2-0662 ②; 레시피 run 에 리터럴 자리가 없어 config 잎으로) + 평가 `ev_sft_pilot5_alt`(`ev_sft_pilot5` 와 같은 개발 기출 두 묶음 · 같은 생성 채점).
- **점검이 따로 필요**: `edges.preflight_same` 은 `records_per_step` 를 대조한다(§11) — 걸음당 16 으로 만든 `sft-preflight-full-qwen3-4b` 를 64 run 이 받으면 `preflight_mismatch`. 그래서 점검 단계 `sft_pre_full_r64`(같은 자료·모양·방식, `records_per_step` 만 64)를 함께 둔다. 점검 걸음 = max(20, ⌈T ÷ 50⌉) — 64 기록 × 20 걸음이라 분 단위.
- **본 run 의 파일럿이 아니다**: 파일럿 대조 열쇠(`pilot_digest`)는 학습을 정하는 파라미터(lr·걸음 크기 포함)로 지어(§8.2·§12) 이 점은 본 B1(2e-5·16)의 `edges.pilot_same` 을 지나지 못한다 — **비교 전용 한 줄**(보고). 사람이 이 결과를 보고 본 학습을 1e-5·64 로 바꾸면 그때는 이 점이 그 본 run 의 파일럿이 된다(같은 `pilot_digest` — 점검은 `sft_pre_full_r64` 를 받게 배선을 바꿈).
- **갱신량 관계**(어림 ㉠ — 지시학습 총 17.4만 기록 가정 ㉡ `docs/design/qwen3-4b-current-server.md` §4, 정본은 두 trace): 파일럿 기록 약 8,700(17.4만 × 0.05) · 2바퀴 → 걸음 16 이면 T = 2 × ⌊8,700 ÷ 16⌋ = 1,086 · 64 면 T = 2 × ⌊8,700 ÷ 64⌋ = 270. 예열 3% + 선형 감쇠(바닥 0)의 평균 배율 약 0.5 로 학습률 합 ≈ 2e-5 × 1,086 × 0.5 ≈ 1.1e-2 · 1e-5 × 270 × 0.5 ≈ 1.35e-3 → **약 8 분의 1**(걸음 ¼ × 학습률 ½). 손실 토큰 합은 거의 같음(같은 기록 · 바퀴 끝 나머지만 다름). v1 두 실행의 같은 세 값(분석 §4.2 N4 ㉡ — 그 문서를 직접 볼 것)과 한 표에 놓는 것은 보고(VD — verdict.md §13.6).
- 시간 어림: 학습 0.14억 토큰 ≈ 0.5 시간(4B 두 장 — `docs/design/qwen3-4b-current-server.md` §4 「기반 출발 5% 파일럿」 줄과 같은 토큰) + 점검 분 단위 + 생성 채점 두 묶음(`ev_sft_pilot5` 와 같은 크기) ≈ **합 약 1~1.5 GPU-시간**.

### 37.4 ③ N1 스파이크 — 공용 엔진 `spike-1`(보고만 · 멈춤 아님)

- **셈 규칙 `spike-1`**(계약 상수 — `packages/pmodel-train` 새 모듈 `spikes.py`, 판 **tr-8**; cpt·sft 가 같은 함수의 기계 사본): trace 의 걸음 g(g > 20)에서 `grad_ratio` = `grad_norm`_g ÷ 중앙값(`grad_norm`_{g−20…g−1}) · `loss_ratio` = `loss`_g ÷ 중앙값(`loss`_{g−20…g−1}). **`grad_ratio` > 20 또는 `loss_ratio` > 1.5** 면 스파이크 한 번(분석 §4.2 N1 ㉡ — 사람 결정 D2-0662 ③). 처음 20 걸음은 판정하지 않음(창이 차지 않음). `grad_norm` = 자르기 **전** 전체 노름(㉠ `tools/sft/src/pmodel_sft/engine.py` — `clip_grad_norm_` 의 반환값을 trace 에 실음 · cpt trace 의 같은 칸도 자르기 전 ㉡ cpt.md §15 trace 판 3 칸). 자른 뒤 값이면 모든 비가 1 근처로 눌려 뜻이 없으므로 구현 회차가 시험으로 못 박음.
- **measure `sft.spikes`** = `{rule: "spike-1", window: 20, judged_from_step: 21, count, grad_count, loss_count, max_grad_ratio{step, ratio}, max_loss_ratio{step, ratio}, after_peak_count, steps[{step, kind: grad|loss, value, median, ratio}], truncated}` — `after_peak_count` = 예열 끝 걸음(정점 학습률) 뒤의 스파이크 수 · `steps` 는 앞에서 50 줄까지(넘으면 `truncated: true`). 「누적」 묶음(§15 〔판 4〕 표 — 같은 학습의 걸음 1…끝, 이어 받은 조각은 앞 조각 줄 포함). 규칙·창·배율이 계약 상수(소스 지문 안)라 같은 실행 열쇠면 measure 바이트 같음.
- **안내(logs 만)**: `after_peak_count` > 계약 상수 `SPIKE_NOTICE_V1 = 3` 이면 끝 화면 한 줄·`logs/spike_notice.json` 「정점 학습률 뒤 학습 불안정 스파이크 <n> 회(최대 기울기 비 <x> · 걸음 <g>) — 손실 곡선을 사람이 확인합니다」(분석 §4.2 N1 ㉡). **멈추지 않고 설정을 바꾸지 않는다**(D2-0048·D2-0420). 안내 문턱이 measure 에 들지 않음(D2-0595).
- **cpt**: 같은 함수로 `cpt.spikes`(같은 꼴). cpt 소스가 바뀌므로 **진짜 cpt run 이 하나도 없을 때**(㉠ 지금 `output/cpt` 는 `cpt-tiny`·`cpt-tiny-trace` 뿐) tr-8 과 같은 회차에 넣는 것을 추천 — 첫 cpt GPU run 뒤로 밀리면 cpt 의 다음 코드 회차에, 실행 중인 cpt run 이 없을 때 `[compat]` 증거(trace·checkpoint·data_order 바이트 그대로 · manifest 의 measure 만 더함)와 함께. 그 사이 끝난 cpt run 도 trace 에 칸이 있어 같은 셈을 보고 쪽이 다시 할 수 있다(값이 사라지지 않음).

### 37.5 ③ N2 원천별 출발 모델 응답 손실 — preflight ③ 규칙 `gap-1` → `gap-2`

- **표본**(`gap-2` — 계약 상수): 쓰는 기록(몫 표집 안 · 길이 안)을 원천(`meta.source`)마다 나눠, 원천 s(쓰는 기록 N_s · 전체 N)에서 `sha256("<seed>:gap:<id>")` 순 앞 n_s = min(N_s, max(200, ⌈2,000 × N_s ÷ N⌉)) 기록. 작은 원천도 200 건(분석 §4.2 N2 「원천당 ≥ 200」 ㉡). 재는 값은 §27.2 6 그대로(같은 기준 함수 — 손실 대상 토큰당 평균 NLL).
- **measure**(report.json 의 `measures.sft.preflight` 안 — 타입 `sft_preflight` 의 키 불변): `gap{rule: "gap-2", overall{n, loss_tokens, nll}, by_source{<원천>: {bucket, n, loss_tokens, nll, ratio_to_median}}, median_source_nll}` — `bucket` = 혼합의 `meta.mix.bucket`(domain·general·safety), `median_source_nll` = 원천별 nll 의 단순 중앙값, `ratio_to_median` = nll ÷ 그 중앙값. `overall` 은 표본 전체의 토큰 가중 평균(`gap-1` 의 2,000 표본 값과 표본이 달라 그대로 견주지 않음 — 규칙 이름이 다름).
- **표시**(logs 만 — D2-0595): `ratio_to_median` > 파라미터 **`gap_flag_ratio`** 인 원천을 `logs/preflight_flags.json` 과 끝 화면 한 줄에 「원천 <이름>(몫 <bucket>) 의 출발 모델 응답 손실이 중앙 원천의 <x> 배 — 응답 재작성(respgen)·감량 후보」. 파라미터 `gap_flag_ratio`(실수 > 1 \| null — null 이면 표시 없음 · **cache_ignore** · preflight 만, 다른 명령이 받으면 `param_invalid`) ← 제안 잎 **`sft.training.gap_flag_ratio: 1.3`**(값 = D2-0662 ③ — 첫 실측 뒤 조정할 수 있게 계약 상수가 아니라 실행 열쇠 밖 잎; `mfu_report_below` 와 같은 짜임 §11 ⑦). 판정·멈춤 없음(보고).
- C 의 점검(`sft_pre_c`)에서는 이 표가 자기 생성 일반 몫(출발 모델 자신의 응답)의 손실이 다른 원천보다 낮게 나오는지 — 곧 D2-0662 ① 이 뜻대로 됐는지 — 를 보이는 자리다(보고 회차가 한 줄로).

### 37.6 ③ N4 갱신량 보고 — measure `sft.lr_sum`(새)

- `sft.lr_sum = {cumulative, planned}` — `cumulative` = trace 에서 학습한 걸음 1…끝의 `lr` 합(「누적」 묶음 — 조각이면 그 조각 끝까지) · `planned` = 일정이 전체 걸음 T 에 매기는 학습률의 합(「계획 값」 묶음 — 같은 일정 함수로 셈). 사후 검사 `sft.schedule_recompute` 가 trace 의 lr 을 이미 다시 셈하므로 같은 함수로 함께 대조.
- 갱신량 표의 다른 두 값은 **있는 칸을 가리킨다**(같은 양 두 표현 금지): 손실 토큰 합 = `sft.tokens.loss` · 걸음 = `sft.steps.T`(계획)·`sft.steps.run`(이번 실행). 보고(VD)가 세 칸을 한 줄로 묶음(verdict.md §13.6).
- 문턱 없음. Adam 계열에서 걸음당 이동량이 학습률에 비례한다는 「학습률 합 = 거친 갱신량 대용」은 분석의 어림이다(배치 크기가 다르면 방향 잡음이 다름 ㉡ 분석 §4.2 N4) — 보고 문장에 이 단서를 붙임.

### 37.7 정체 — 무엇이 실행 열쇠 안이고 무엇이 logs 인가(D2-0595)

| 값 | 자리 | 까닭 |
|---|---|---|
| `spike-1`(창 20 · 배율 20 · 1.5) · `gap-2`(원천당 ≥ 200 · 총 2,000) | 계약 상수(소스 지문 안) → measure | 무엇을 세는지를 정함 — 측정의 정의 |
| `SPIKE_NOTICE_V1`(3) · `gap_flag_ratio`(1.3) | 상수(logs 문구만) · cache_ignore 파라미터 | 표시·안내만 — measure 바이트를 바꾸지 않음 |
| `sft.lr_sum` | measure | trace·일정에서 정해짐 |
| 파일럿 비교 점의 `lr`·`records_per_step` | 실행 열쇠 안(있는 파라미터) | 학습을 정함 |

### 37.8 ④ N6 문서 정정

- **§26.1 「버림 ③」**: 「`labels = input_ids` 전부(응답만 손실 아님)」는 저장소 안 v1 코드 **10월 판**(`dsm/tools/train/` · 2026-10-01~07 파일 날짜 ㉡ 분석 §0.1)의 기술이고, v1 **실행 판**(2026-11-17~20 로그)은 응답에만 손실을 걸었다(로그 「손실 가림막 37.2%」·「손실 답에만 건다 22.4%」 ㉡ 분석 §1.1). 그래서 그 줄을 v1 사고(실행 결함)에서 빼고 「10월 판 코드 — 실행 판 아님」으로 고쳤다(〔판 6〕 표시). §25 「가져옴: 응답에만 손실(v1 본 지시학습 37.2%)」은 원래 맞음. 같은 줄의 「패딩으로 eos 가림」은 10월 판 코드의 사실로 남기되 실행 판에서는 확인 못 함으로 적음.
- **「닫힌 책 객관식 29%」**(v1 재구성판): 같은 문항 2벌 복사 포함 값 — 고유 기준 **17.1%**(9,868 ÷ 57,868 ㉡ 분석 §3.3). 그 값을 적은 박제 문서 `docs/research/2026-11-20_v1-final-results-analysis.md` 에 정정 문단을 더했다(박제 문서는 본문 숫자를 지우지 않고 정정 표시). 계약 문서·설계 문서에는 그 값을 옮긴 곳이 없음 ㉠(`grep` — docs/tools·docs/design).

### 37.9 파라미터 · 검사 · measure · 오류(판 6 더함)

- 파라미터 더함: `gap_flag_ratio`(preflight 만 · cache_ignore · 기본 null — params 해시에서 빠짐). 다른 둘(파일럿 비교 점)은 있는 파라미터 `lr`·`records_per_step` 에 다른 config 잎을 배선.
- 시작 전 검사 더함: `inputs.self_responses_match_init`(§13 「입력 보증」 묶음 — `input_invalid`).
- measure 더함: `sft.spikes`(누적) · `sft.lr_sum`(누적 + 계획) · preflight `sft.preflight.gap`(`gap-2` — 옛 2,000 표본 한 값을 대체).
- 오류: 새 이름 없음(`input_invalid` 문구 둘 — §37.2).
- types.toml: 바뀜 없음(`sft_trace` 줄 칸 그대로 — 스파이크는 trace 에서 셈 · `sft_preflight` report.json 의 최상위 키 그대로).

### 37.10 판 · 호환 · 낡음

- `contract_version` 1 → **2**(preflight ③ 의 뜻이 바뀜 — `gap-2`). 진짜 출력 루트에 sft 산출 없음 ㉠(`output/sft` 없음) → `[compat]` 불필요, 소스 지문이 바뀌어도 낡을 산출 없음. 레시피의 sft 단계 29 는 모두 「막힘」(혼합 승인 전 — §35 ⑤)이라 상태 변화 없음 — 구현 회차가 `pmodel status --json` 전후 대조.
- 공용 엔진 tr-7 → **tr-8**(`spikes.py` 더함 — 기존 모듈 바이트 그대로). sft 사본 = 정본, cpt 사본은 §37.4 의 시점에.

### 37.11 구현 회차

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **S6** | tool-builder sft · test-engineer | §37.2 시작 전 검사 · `spike-1` 사본·`sft.spikes`·안내 · `gap-2`·`gap_flag_ratio`·표시 · `sft.lr_sum` · `contract_version` 2 · 시험: 합성 trace(걸음 30 에 노름 ×25 · 걸음 40 에 손실 ×1.6 · 걸음 15 의 큰 값은 판정 안 함) 골든 · 자른 뒤 노름을 실은 사본 → 스파이크 0(음성 대조) · 같은 열쇠에서 `gap_flag_ratio` 만 바꾼 두 점검의 report·measure 바이트 같음 · 원천 셋(크기 10:1:1)에서 작은 원천도 200 · C 에 다른 모델의 재작성 기록 → `input_invalid` · 기반 출발에 자기 생성 기록 → `input_invalid` · `rw-keep-1`(model null) 기록은 대조 밖 | — (S4b 끝) | 약 0.75 실작업일 |
| **tr-8** | tool-builder(S6 가 함께) | `packages/pmodel-train/spikes.py` · `TRAIN_VERSION = "tr-8"` · 사본 대조 시험 | — | S6 안 |
| **cpt 몫** | tool-builder cpt | `cpt.spikes`(tr-8 사본) — §37.4 의 시점(추천: 첫 진짜 cpt run 전, tr-8 과 같은 회차) | tr-8 | 약 0.2 실작업일 |
| **SG-w** | contract-designer → 조율자 | 파일럿 비교 점 단계 셋(`sft_pre_full_r64`·`sft_b1_pilot5_alt`·`ev_sft_pilot5_alt`) · config 잎 셋(`sft.training.pilot_alt.{lr, records_per_step}` · `sft.training.gap_flag_ratio`) cf1 · `docs/design/qwen3-4b-current-server.md` §12 | S6(`gap_flag_ratio` 파라미터) | 0.3 실작업일(자기 생성 배선과 한 회차) |

- **영향받는 도구**: sft(S6) · `packages/pmodel-train`(tr-8) · cpt(cpt 몫 — 시점 조건) · mix(MX-sg — mix.md §36) · respgen(R-sg — respgen.md §21) · eval(EV-n5 — eval.md §37) · verdict(VD — verdict.md §13.6).

## 38. 배선 기록 — C 갈래 학습률 탐침 다섯 점 · 개발 기출 299(사람 결정 D2-0671 ② · D2-0664, 2026-11-24 — contract-designer · 레시피·설정·레시피 시험만, 도구 코드·tool.toml 불변 — 이 절이 §7 C 줄·§35 ② (라) 와 겹치면 이김)

> 근거: 장부 **D2-0671 ②**(C 갈래 — 공식 지시 출발 — 지시학습 학습률 탐침에 **3e-6·1e-6** 추가: 1차 Gemma 최적 1e-6, 지시 모델 출발은 학습률에 매우 민감, 표준 학습률은 답 번호를 안 쓰게 무너뜨림) · **D2-0664**(개발 기출 = `suite-tune-v0` 299 만).

**① 학습률 점 — 셋 → 다섯**: 정본 `sft.instruct_start.lr_probe` = `[1.0e-5, 2.0e-5, 5.0e-5, 3.0e-6, 1.0e-6]` · 사본 `sft.instruct_start.lr_points` = `{p1: 1e-5, p2: 2e-5, p3: 5e-5, p4: 3e-6, p5: 1e-6}`(레시피 시험 `p_chain` 이 둘이 같은지 묶음 — 그대로). **목록 순서 = 더한 순서**(크기 순 아님 — 설계 범위): 크기 순으로 다시 늘어놓으면 `p1`~`p3` 의 값이 바뀌어 run `lr1`~`lr3` 과 점검 `sft_pre_c`(가운데 점 `p2` = 2e-5 — 점검의 일정 칸은 대조 밖이지만 실행 열쇠 안)의 실행 열쇠·산출 이름의 뜻이 함께 바뀐다. 더한 순서면 옛 세 run 의 열쇠가 그대로(㉠ 끝난 sft run 0 이라 낡음은 어느 쪽이든 0 — 그래도 이름 `sft-c-lr2-…` 의 뜻을 지킴).
- 레시피: C 사슬 아홉 단계(`sft_c_seg1`·`ev_c_seg1`·`sft_c_seg2`·`ev_c_seg2`·`sft_c_seg3`·`ev_c_seg3`·`sft_c_final`·`ev_sft_c`·`ev_sft_validity`)에 run `lr4`·`lr5`(그리고 평가 run `lr4_*`·`lr5_*`)를 `lr3` 과 같은 꼴로 더함 — 학습률 ← `sft.instruct_start.lr_points.p4`·`.p5`, 산출 이름 `sft-c-lr4-…`·`sft-c-lr5-…`, 이음(조각 i 의 `train_state`·`point` → 지점 평가 → 조각 i+1)은 같은 점 안에서만(레시피 시험 `p_chain` 이 run id 목록 = `lr1…lr<점 수>` 를 확인).
- 장비: LoRA 한 장 — `lr4` = `CUDA_VISIBLE_DEVICES=1`, `lr5` = `0`(장마다 번갈아 — 주석).
- GPU 어림 ㉠(설계 `docs/design/qwen3-4b-current-server.md` §4 의 C 줄 ㉡ × 5/3): 학습 약 2.3 → **약 3.8시간**, 지점·final 생성 채점 약 3 → **약 5시간**(A100 한 장 기준 합 — 장 둘에 나누면 반쯤). 시범 사이 빈 틈에 들어가는 크기 그대로.
- 고르는 일은 그대로 사람(도메인 이득·망각 함께 — 설계 `docs/design/two-lines-post-training.md` §7.2). 멈춤 기준(`sft.alarm.instruct_start`)은 점마다 같음.

**② 개발 기출 299(D2-0664)**: 지시학습 산출의 개발 평가·5% 파일럿 확인에서 `suite-tune-pool-v0` 505 를 뺌 — `ev_sft_pilot5`(run `b1_tune` 하나) · `sft_b1_main` 의 `pilot_results`·`reference_results` = 299 채점 하나씩(A0 기준 = `a0-gen-tune.<4B 지시>` — 이미 승인된 산출 ㉠) · `ev_sft_short`·`ev_sft_c`·`ev_sft_main` 의 `*_tune_pool` run 을 지움(산출 없음 ㉠). 지시학습 final 의 개발 평가 묶음 = **다섯**(개발 기출 299 + 망각 감시 넷 — 옛 여섯). 파일럿 판정 규칙(sft.md §8.2 — A0 대비 5%p)은 그대로, 재료만 299(구간이 넓어짐 — 한 모델 95% 반폭 약 ±5.6%p ㉡ D2-0664). 본 B1 final 의 505 채점은 **최종 평가 단계**로(eval.md §38 — 개발 단계가 아님).

**③ 영향받는 도구**: 없음(sft 는 `pilot_results`·`reference_results` 를 목록으로 받음 — 원소 하나도 받음 ㉠ `tools/sft/tool.toml` `many = true`). 레시피 시험 `packages/pmodel-testing/tests/test_recipe_sft_evw_wiring.py` 갱신(개발 묶음 하나 · 평가 묶음 다섯 · 505 를 읽는 개발 단계 없음 — 음성 대조 하나 더).

## 39. 배선 기록 — C 갈래 전체 SFT 사슬(사람 결정 D2-0673 ①③, 2026-11-24 — contract-designer · 레시피·설정·레시피 시험만, 도구 코드·tool.toml 불변 — 이 절이 §7 C 줄과 겹치면 이김)

> 근거: 장부 **D2-0673**(1차 Gemma-4-12B — 공식 지시 출발 · 사전학습 0.2B · r 256 — 에서 학습 손실이 같을 때(1.548 대 1.545) 전체 학습이 경찰 +3.8·KMMLU +3.0·MMLU-Pro +6.6%p 덜 잊음 ㉡ — 여섯 비교 한 방향, 선행 연구 arXiv 2405.09673 과 반대, 실험 1 회·학습률 다름) → ① C 갈래에 **전체 SFT 갈래**(학습률 탐침 1e-6·3e-6·1e-5) — 기존 LoRA C(다섯 점, §38)와 나란히 ② 비교 보고에 「같은 학습 손실 지점」 표(정본 `docs/tools/verdict.md` §13.7) ③ B 갈래 본 학습은 전체 그대로.

**① 갈래 표 한 줄 더함(§7 C 줄 아래)**

| 갈래 | 출발 | 자료 | 방식 · 값 | 그 밖 입력 | 시드 | 학습률 run |
|---|---|---|---|---|---|---|
| **C-전체**(D2-0673 ①) | 4B 공식 지시(C 와 같음) | S_C(C 와 같은 혼합 산출) | **전체** · `sft.instruct_start.full_arm.training_method`(full) · 두 장 FSDP2(`num_gpus` ← `compute.gpus`) · 바퀴·걸음·시드 = C 와 같은 잎(`sft.instruct_start.epochs`·`records_per_step`·`seed`) | `probe`(C 와 같은 판 고정) · `preflight` = **`sft_pre_cf`**(방식·장 수가 점검 대조 칸이라 LoRA 점검을 함께 못 씀) · 조각 사이 이음 넷(같은 멈춤 기준 `sft.alarm.instruct_start` · 지점 `sft.alarm.eval_points_share`) | 하나 | `lr1`~`lr3` = `sft.instruct_start.full_arm.lr_probe` [1e-6, 3e-6, 1e-5](사본 `lr_points` p1~p3 · 점검은 p2) |

- **레시피**(이름 cf = C full): `sft_pre_cf` → `sft_cf_seg1` → `ev_cf_seg1` → `sft_cf_seg2` → `ev_cf_seg2` → `sft_cf_seg3` → `ev_cf_seg3` → `sft_cf_final` → `ev_sft_cf`(개발 기출 299 + 감시 넷 = 다섯) · 관문 `ev_sft_validity` 의 run `cf_lr1`~`cf_lr3`. 산출 이름 `sft-cf-lr<n>-…-qwen3-4b`·`ev-cf-lr<n>-…`·`ev-sft-cf-lr<n>-…`. LoRA C 사슬(`sft_c_*`)은 그대로(run·열쇠 불변). 흐름 `research` uses 에 모두.
- **장비·순서**: 전체 학습은 두 장을 함께 쓰므로 학습률 셋을 **차례로**(`pmodel run sft_cf_seg1 --run lr1` → `lr2` → `lr3`) — LoRA C 의 「장마다 동시에」와 다름. 지점 채점(eval)은 한 장 vLLM 이라 LoRA 사슬과 장을 나눠 겹칠 수 있음.
- **GPU 어림 ㉠**(설계 `docs/design/qwen3-4b-current-server.md` §4 의 C 줄 ㉡ — 점 하나 학습 약 0.24억 토큰): 전체 4B 두 장의 처리량은 LoRA 한 장과 다르므로 정본은 **점검 `sft_pre_cf` 의 학습 계획(plan.json)**. 자리 어림: 학습 셋 ≈ C LoRA 셋과 같은 토큰(0.72억) — 두 장 FSDP2 처리량이 LoRA 한 장의 약 1~1.5배라 하면 약 1.5~2.5시간 · 지점·final 채점 셋 약 3시간(한 장).
- **사람 값**: 없음(학습률 점·방식은 결정 그대로). 고르는 일은 LoRA C 와 같음 — 도메인 이득·망각(설계 `docs/design/two-lines-post-training.md` §7.2) + 「같은 학습 손실 지점」 표(verdict §13.7)를 함께 봄. **C 의 배포 후보는 두 방식 가운데 사람이 하나**(LoRA 다섯 점 · 전체 셋 — 최종 묶음 `ev_final_pool` 의 C 줄 자리표 `<고른 C>` — 예 `cf-lr1`).
- **원칙 예외의 범위**: C 의 LoRA 는 D2-0590·D2-0592 의 예외(D2-0127 전체 학습 원칙)였다 — 전체 갈래가 더해져 C 에서도 원칙 쪽 비교가 생김. 원칙 자체는 바뀌지 않음.

**② B 갈래(D2-0673 ③) — 확인만**: 본 학습 `sft_b1_main`·5% 파일럿 `sft_b1_pilot5` 는 `training_method` ← `base_model.training_method`(= full — D2-0127) ㉠ 레시피·config 그대로. 2×2(기본 출발 — 전체/LoRA SFT × 전체/LoRA CPT) 결과로 최종 확정한다는 결정 문구는 지금 배선(2×2 넷 + 짧은 B0 둘 — §35)과 같음 — 바꿀 것 없음.

**③ 영향받는 도구**: 없음 — 레시피 시험 `test_recipe_sft_evw_wiring.py` 의 파라미터 검사(sft 파라미터 모델·명령 적합·입력 조합)가 전체 방식 + 공식 지시 출발 + 조각 사슬 조합을 받음 ㉠(그림자 트리 시험 통과). 보고 쪽 「같은 손실」 표는 verdict 재정의 회차 VD(§13.7).

## 40. 구현 기록 R-M1 — `gpu_memory_gb` 를 cache_ignore 로(2026-11-24 · tool-builder — 이전 설계 `docs/design/server-migration.md` §5.3·§6 R-M1 · 장부 D2-0685 · 감사 QW3 · cpt.md §14.7 과 한 커밋 — 계약 본문은 바꾸지 않음)

1. **옮긴 것**: `gpu_memory_gb`(한 장 메모리 — 사전 메모리 검사 `memory_insufficient` 에만)를 `checks.CACHE_IGNORE`·`tool.toml` `[tool].cache_ignore` 에. params 해시·`resolved_config`·`derivation_key`·spine `run_key`·대조 열쇠 `params_digest`·`pilot_digest`(점검 `report.json`·`checkpoint.json training`·학습 상태)에서 빠지고 `run_context.params_ignored` 에 실림. sft 에는 장 수 선언 `gpus` 파라미터가 없다(장 수는 `num_gpus` 하나 — §12 표).
2. **열쇠 안에 남긴 것**: `num_gpus`(분할 경로 — `edges.preflight_same`·`edges.resume_same` 대조 칸이기도 함) · `gpu_peak_tflops`(preflight 만 · 점검 ⑦ MFU 측정값이 기댐 — §34 ②).
3. **측정값이 기대지 않음 ㉠**: 소스에서 `gpu_memory_gb` 를 읽는 곳은 `checks` 의 메모리 사전 검사 한 줄과 그 문구뿐 — measure(`sft.plan`·`sft.preflight` — 메모리 추정은 모델·자료에서 셈)·`report.json`(대조 칸 `PREFLIGHT_EQUIPMENT` 에 없음)·`plan.json` 에 들지 않음.
3a. **단독 재검사**: `postcheck` 가 resolved_config 본문만으로 파라미터를 세우면 필수 `gpu_memory_gb` 가 없어 거부 → `checks.params_of_artifact`(본문 + `logs/run_context.json` 의 `params_ignored` 중 cache_ignore 이름 — cpt.md §14.7 4a 와 같은 함수).
4. **바이트·낡음**: 끝난 sft 산출 없음(`output/sft` 없음 ㉠ 2026-11-24) — 낡음 0. 구현 전후 CPU 골든(전체·LoRA·조각·분할·preflight 8 run)은 보고에. `[compat]` 자리는 그대로 끔(끝난 run 이 없음).
5. **시험**: `tests/test_sft_rm1.py`(값만 바꾼 run 의 정체·resolved_config·derivation_key(명령·역할 전부)·대조 열쇠 둘·spine `key_params` 같음 · 음성 대조 `num_gpus` · 단독 재검사 파라미터 되살리기와 그 음성 대조 — 실행 문맥이 없으면 거부).

## 41. 배선 기록 — Gemma-4-12B LoRA 탐색(사람 결정 D2-0710 ① · 2026-11-27 contract-designer — 레시피·설정만, 도구 코드·tool.toml 불변)

- 단계·값·막힘의 정본 = 설계 `docs/design/qwen3-4b-current-server.md` §14. 이 도구 쪽: `sft_pre_gemma_lora`·`sft_pre_gemma_c` · `sft_short_gemma_lora`(`b0` 기반→SFT · `loracpt` 기반→CPT→SFT) · `sft_gemma_c_seg1`~`3`·`sft_gemma_c_final`(Qwen C 사슬과 같은 꼴 · 학습률 다섯 점) · `sft_short_gemma_cptit`(지시→CPT→SFT — 학습한 출발이라 `train` 하나, 학습률 `sft.gemma_lora.instruct_lineage_lr` null · 스위치).
- **막는 것 둘(코드·계약 — 설계 §14.3 ②③)**: ① `TPL_MARKS_V1`(§4.3)에 Gemma-4 틀(sha256 `ae53464bf3be…` — 반입 `tokenizer/chat_template.jinja`)·턴 끝 `<turn|>` 줄이 없어 모든 Gemma run 이 `template.marked_known` 에서 멈춤 — 표에 줄을 더하는 일 = 도구 판 올림 ② 기반·지시 `tokenizer.json` 의 병합 규칙이 한 줄 다름 ㉠(기반 514,668 · 지시 514,667 — `tokenizer_rule_problems` 그대로 불러 확인) → 기반 출발 run 이 `edges.chat_source_vocab` ㉳ 에서 멈춤. 어휘·id 는 같음(㉮~㉰ 통과 ㉠). 계약 질문: ㉳ 를 「그 run 의 학습 기록 전부가 두 토크나이저에서 같은 id 열」로 넓힐지(추천 — 실제 결과로 판정), 아니면 출발 토크나이저로 토큰화하고 틀 글만 빌릴지.
- 영향받는 도구: sft(위 ①② — 회차 대기).
