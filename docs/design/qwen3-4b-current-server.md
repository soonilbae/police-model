# Qwen3-4B 전 과정을 이 서버(A100 80GB PCIe ×2)에서 — 배선 계획 · 장비 프로필 · 일정 어림(판 1 — 2026-11-22, 사람 결정 D2-0635·D2-0636 반영, 계약 문안 · 코드 없음)

> **안내(2026-11-28 — D2-0716 ①)**: 주 모델이 **Gemma-4-12B**(이 서버 A100 80GB ×8 · full)로 바뀌었습니다. 이 문서의 제목·§1~§13 은 옛 주 모델 Qwen3-4B(지금은 비교·재현 줄 — config `base_model.replication`)의 기록이고, 지금 주 모델의 배선·순서·시간 어림은 **§15** 입니다(§14 Gemma LoRA 탐색은 처분 재질문 중). 1차 실패 분석을 첫 실험에 옮긴 방어 장치·학습률 탐침·성공 사례 대조는 **§16**(2026-11-28 V1-fail-design).

> **근거**: 장부 `docs/plan/rebuild-plan.md` §10 **D2-0635**(「qwen3-4b은 모두 현재 서버에서 수행하도록 하고 그 이후에 서버를 이전하도록 하자」 — D2-0594 「세 후보 측정 후 주 모델」·D2-0597 Q2-224 「4B 네 갈래 넣지 않음」을 바꿈) · **D2-0636**(「추천대로 진행해」 — ① 4B 범위 = 시범 2×2 네 갈래(되새김 0 · 시드 둘 · B0 두 벌) → 본 학습 B1(전체 CPT 약 25억 + SFT) + C → 최종 평가, 강화학습은 RL0 뒤 ② 8B·14B 공식 지시 모델 측정(A0 — 추론만)도 이 서버 ③ 시범 시드 둘 유지, 시간 모자라면 다시 사람 확인). 함께 읽는 결정 D2-0579·0584·0588·0590~0598·0600·0603·0608·0625·0628·0634.
> 갈래·응답 꼴·관문의 정본은 그대로 `docs/design/two-lines-post-training.md`(판 7 머리에 이 문서를 가리킴), 도구 계약은 `docs/tools/{cpt,sft,respgen,eval,mix,ckpt}.md`. 이 문서는 **「4B 를 이 서버에서 끝까지」의 순서·배선 자리·장비 셈·일정**만 맡는다.
>
> **값의 정본**: config 한 곳(D2-0049) — `base_model.primary`(= `qwen3-4b-base`, 이번 회차) · `base_model.instruct_pairs`(4B 짝 = `qwen3-4b-instruct`) · `base_model.model_choice`(세 후보 — 이전 뒤 고르기) · `experiments.primary_size_arms`(이번 회차) · `compute.*`(값 그대로 — 이 서버). 이 문서의 수는 ㉠(내가 셈 — 식 명시) · ㉡(원문에서 읽음 — 출처 명시)으로 가르고, 다른 문서의 수를 다시 옮기지 않는다.
>
> **범위**: 계약 문안·설정·열린 결정. 레시피 단계·도구 코드는 §5 회차. 2026 기출 문항 내용은 싣지 않는다. GPU 실측은 `pmodel run` 으로만(이 회차는 GPU·원격 호출 없음 — `nvidia-smi` 장치 조회만).

---

## 0. 결정 → 계약 대응

| 결정 | 계약 자리 | 이번 회차 | 남은 회차(§5) |
|---|---|---|---|
| D2-0635 4B = 첫 전 과정 모델(이 서버), 8B·14B 는 이전 뒤 | config `base_model.primary` | `null` → **`qwen3-4b-base`**(읽는 run 없음 — 낡음 0 ㉠ §7) · `model_choice` 주석(이 서버에서 primary 를 바꾸지 않음) · 설계 판 7 머리 | 배선 회차마다 `primary` 를 읽게(레시피는 산출을 이름으로 받고 도구가 `instruct_pairs[primary]` 를 대조) |
| D2-0636 ① 시범 2×2 + B0 두 벌 | config `experiments.primary_size_arms` | `[sft_only, cpt_then_sft, learning_curve]` → 2×2 넷 + `sft_only` + `learning_curve`(옛 「되새김 약 23% 파일럿 B1」 뺌 — 설계 §9 「primary_size_arms 고침」) | CP-w · S5 |
| D2-0636 ① 본 학습 B1 + C → 최종 평가 | 설계 §1.1·§7.2a | 이 문서 §2 순서표 · §6 질문(봉인 열기·B0 본) | CP-w · S5 · EV-w · VD |
| D2-0636 ② 8B·14B A0 측정 | `baseline.matrix`(세 지시 판 이미 안) · `model_choice.instruct_candidates` | 반입 run 은 이미 있음(레시피 변경 없음 — §2 W1) | A0-w · FW-gen |
| D2-0636 ③ 시드 둘 | `stop_rule.pilot_seeds`(2 — 그대로) | — | CP-w · S5 |
| D2-0635 「GPU 실측 대기 항목도 이 서버에서 먼저」 | cpt·sft `preflight` · 결정성 · 메모리 식 | 장비 프로필 §3(식 다시 셈 ㉠) | G1(실측 — `pmodel run` 만) |

---

## 1. 출발점(㉠ 2026-11-22 — 장부·`pmodel status --json`·tool.toml)

- **구현 끝**: cpt(`train`·`stable`·`pretrain`·`preflight` — C2~C6·C-lora·공용 엔진 tr-7) · sft(`train`·`train-part`·`preflight` — S1~S4b) · respgen R1(`rewrite`) · eval V1·V2·E-fp/E-fp+(`evaluate` 생성 채점 `generate_parse`/`vllm` · `validity` · `probe`) · mix 판 9(`sft`·`sft-instruct-start`·`blend`) · ckpt(봉인 — `fetch`·`import`·`gate`).
- **구현 안 됨(4B 범위에 걸리는 것)**: respgen **R1b**(정답 확인 규칙 `gold-items-1` — D2-0588 ③, 계약 respgen.md §16.7 — 코드에 없음 ㉠ grep) · mix **경찰 출제 법령 몫**(D2-0628 ① `law_statute_qa_police` — 코드·config 에 없음 ㉠ grep) · **망각 감시 생성 채점 묶음의 생산자**(아래 §4 ① — 공백) · verdict **VD**(주 표·성공 기준) · cpt **C-mg**(`chatvec` — 곁가지) · rl(RL0 — 범위 밖).
- **레시피**: cpt·sft·respgen·mix `sft`/`blend`·eval `probe`/`validity` 를 부르는 **실제 단계가 하나도 없음**(tiny_* 배선 사슬만 — ㉠ recipe.yaml 훑음). 곧 4B 임계 경로는 **배선**이다.
- **모델 반입 run**(㉠ status): `fetch_models` 의 `qwen3-4b-base`(후보 목록 `base_model.candidates` 안)·`qwen3-4b-instruct`·`qwen3-8b-instruct`·`qwen3-14b-instruct`(기준점 목록 `baseline.matrix` 안) = 「건너뜀 — `base_model.fetch_enabled` false」, `model_import`·`model_gate` 의 그 run = 「막힘 — 영수증 승인 없음」. `qwen3-8b-base` 는 끝남. `qwen3-14b-base` 는 목록에 없어 run 없음.
- **진행 중**: `qagen_bulk_core_kci`(시도 2 — 11-23 끝 예정 ㉡ D2-0628 ②) — 본 blend 의 문답 재료이자 필요 토큰 다시 셈의 전제(D2-0603 ③). 이 회차는 손대지 않음.

---

## 2. 작업 순서표 — 지금부터 4B 최종 평가까지(임계 경로)

굵은 줄 = 임계 경로. 「배선」은 레시피 단계·config 실키(cf1 선언 동반)·흐름 `research` uses·레시피 시험, 「구현」은 도구 코드. GPU 줄은 모두 `pmodel run`(우회 스크립트 금지). 시간 어림은 §4.

| # | 무엇 | 도구·명령 | 필요한 것(회차 §5) | 선행 | 출발 전 점검 · 사람 확인 |
|---|---|---|---|---|---|
| **W1** | **4B 기반 + 지시 셋 반입**(M-in) | ckpt `fetch`→`import`→`gate`(봉인 도구 — 코드 그대로) | **레시피·설정 변경 없음** — 네 run 이 이미 있음(§1). 사람이 `config.local.yaml` 에 `base_model.fetch_enabled: true` → 캐시에 판이 온전하면 받지 않고 sha256 만(ckpt.md §13 ⑤) | — | 영수증 넷 `pmodel decide` 승인 → import 자동 승격(@gate_passed) → `model_gate --run qwen3-4b-base`(⑤ 장비 — 지금 값 그대로 통과 어림 ㉠ §3). **14B 기반 반입은 이전 뒤**(이 서버는 14B 를 추론만 — D2-0636 ②) |
| **W2** | **A0 측정 — 지시 셋 생성 채점 + 하네스 관문** | eval `evaluate`(`scoring: [generate_parse]`·`engine: vllm`·생각 끔) · `validity` | **A0-w** 배선 · **FW-gen**(망각 감시 열은 그 묶음이 생긴 뒤) | W1 | 4B 먼저(재작성 짝·C 경보 기준 `alarm_reference`), 8B·14B 는 GPU 빈 틈. 하네스 관문 (a)(b)(d) 자동(eval.md §27.3) — 결과는 이전 뒤 주 모델 고르기 재료(D2-0636 ②) |
| **W3** | **응답 재작성**(짝 = Qwen3-4B) — 시범 1,000/원천 → 전체 | respgen `rewrite` | **R1b**(구현) → **R2**(배선 — 원천당 run 10, config `sft.respgen.*` 실키) | W1 · trainset 승인 산출(있음) · 검증기 묶음(있음) | 시범 보고(과제별 통과율·길이·분포 격차) → 사람 → 전체. 017 포함(D2-0588 ②) |
| **W4** | **지시학습 혼합 S · S_C** | mix `sft` · `sft-instruct-start` | **MX-ps**(경찰 출제 법령 몫 — 구현) · **MX-w**(배선) | W3 전체 승인 · 4B 토크나이저(W1) · sftgen 승인 산출 | `mix.sft_total_records` null → 최대를 계산해 보고하고 거부(D2-0522) → 사람이 총 건수 적음 → 다시. casegen 은 넣지 않음(D2-0634) |
| **W5** | **사전학습 자료 blend — 본 · 시범(25%)** · 되새김 0 | mix `blend` | **MX-w**(blend 두 run) | `qagen_bulk_core_kci` 끝·감사·승인(11-23~) · 4B 토크나이저(W1) | 적정성 점검표 + 필요 토큰(`mix.adequacy.required_tokens`) 사람 승인(D2-0562) — 시범 몫 식 cpt.md §15.10 |
| **W6** | **망각 문항(probe)** — 4B 기반(cpt 경보) · 4B 지시(C 조기 신호) | eval `probe` | **A0-w** 안(probe 두 run) | W1 · 감시 벤치 반입(끝남 ㉠ intake_bench) · 개발 기출 묶음(끝남) | 기준 점수 = init(hf·fp32 — eval.md §30) |
| **W7** | **cpt 출발 전 점검** — 전체 · LoRA(시범 자료 1/50) | cpt `preflight` | **CP-w** | W5 시범 · W6 | 메모리·MFU·마스킹 처리량·결정성(G1). 미달 표시면 사람이 원인 확인 뒤 승인 |
| **W8** | **학습률 탐침 3점**(2e-5·5e-5·1e-4, 각 5천만) | cpt `train`(`warmup_stable`) | **CP-w**(점마다 단계·config 잎) | W7 승인 | 사람이 `cpt.training.lr_peak` 를 고름(도메인 이득·망각 — D2-0563 ③) |
| **W9** | **시범 사전학습 2×2** — 전체 2.4벌(첫 시드 `stable` → 바닥 셋 `pretrain` → 둘째 시드) · LoRA 2벌(시드 둘) | cpt `stable`·`pretrain`(`training_method` full·lora) | **CP-w** | W8 · W7 LoRA 승인 | 첫 시드 일정 유지 끝에서 바닥 탐침 → 사람이 `cpt.decay_floor` 를 고름(그 전엔 감쇠 run 이 시작하지 않음). 학습 중 망각·개발 기출 경보(cpt C5) |
| **W10** | **sft 출발 전 점검 셋** — 전체(S) · LoRA(S) · C(S_C · 지시 출발) | sft `preflight` | **S5** | W4 · W1 | 아홉 점검(sft.md §11) 승인 |
| **W11** | **시범 짧은 지시학습 15벌** — 2×2 8 + 짧은 B0 전체·LoRA 4 + 학습 곡선 3 | sft `train`(`short_share` 0.10 · 2바퀴) | **S5** | W9 · W10 | — |
| **W12** | **시범 평가** — 15벌 + A0(4B) 같은 생성 채점(개발 기출 804 · 망각 감시) | eval `evaluate`(`model_native`) | **EV-w** · FW-gen | W11 · W2 | **시범 보고 → 사람**: 되새김 0 확정 규칙(D2-0603 ① — 일반 하락 5%p 안), LoRA 비교는 보고만(D2-0597 Q2-219), 시간 모자라면 다시 확인(D2-0636 ③) |
| W13 | C 갈래 — 학습률 탐침 3점 × 조각 사슬(조각 넷 + 지점 생성 채점 셋) | sft `train-part`·`train` · eval `evaluate` | **S5**(21 단계) · FW-gen | W4 S_C · W2(4B A0 = `alarm_reference`) · W6 지시 probe | 지점마다 정식 멈춤 판정(생성 채점 2%p — D2-0597 Q2-225). 사람이 C 학습률을 고름. **CPT 와 무관 — 시범 사이 GPU 빈 틈** |
| **W14** | **본 CPT**(약 25억 — 정본은 승인된 본 blend) | cpt `preflight` → `pretrain` | **CP-w** | W12 사람 확인 · W5 본 | 본 크기 출발 전 점검 승인 · 경보 시 멈춤·인정 |
| **W15** | **기반 출발 5% 파일럿 → 본 지시학습** B1(·B0 — §6 Q2-233) | sft `train` | **S5** | W14 · W10 | 5% 파일럿 결과 사람 확인 관문(sft.md §8.2) |
| **W16** | **최종 평가** — A0(4B) · B0 · B1 · C(지시학습 뒤 — 강화학습 전) | eval `evaluate` · (verdict 표) | **EV-w** · **VD**(주 표) · 봉인 열기는 §6 Q2-232 | W13 · W15 | 품질 확인(final_qc)·분석 계획 고정(VD) 뒤. 봉인 묶음은 한 번만 열림(D2-0428) |

- **곁가지(임계 경로 밖)**: 병합 진단(D2-0584 ① — cpt `chatvec` 미구현 C-mg, (1) 첫 시드 뒤 아무 때나) · 대리 탐침(1.7B — 되새김 0 이면 확정 규칙의 재료일 뿐, 시범이 5%p 안이면 필요 없음 — D2-0603 ①·D2-0608 Q2-229) · sftgen 추가 생성(원격 끝점 — GPU 줄과 겹치지 않음).
- **흐름**: 위 단계는 흐름 `research` 의 uses 에 넣어야 `pmodel decide`·`show` 에 승인 항목이 뜬다(흐름 밖 단계는 안 뜸 — 배선 회차마다 함께).

---

## 3. 장비 프로필 — 이 서버(A100 80GB PCIe ×2 · NVLink)

**장비 값 = config `compute` 지금 값 그대로**(`gpus` 2 · `gpu_memory_gb` 80 · `gpu_peak_bf16_tflops` 312 · `train_memory_headroom_share` 0.10 · `optimizer_memory_saving` none) — 값을 바꾸지 않으므로 그 값을 읽는 run(`model_gate` 등)이 낡지 않는다(평평한 키 — cpt.md §14.5 안 B 그대로, 새 키 없음). 장치 ㉠(nvidia-smi 2026-11-22): NVIDIA A100 80GB PCIe ×2, 장당 81,920 MiB, 전력 상한 300W, 두 장 NVLink(topo `NV12`), 유휴(0 MiB). bf16 밀집 최대치 312 TFLOPS 는 A100 데이터시트의 80GB PCIe 판 표기(희소 624) ㉡ — PCIe 판은 SXM(400W)보다 전력 상한이 낮아 실측 MFU 가 낮을 수 있으므로 아래 처리량은 MFU 35%(설계 가정 ㉡ cpt.md §15.11a)와 25%(보수 — `mfu_report_below` 문턱)를 함께 적는다.

**분할 경로**: 한 기계 FSDP2 **2 순위**(cpt·sft `num_gpus` ← `compute.gpus` — cpt.md §14.4 배선). 걸음 크기 조건: cpt 걸음당 64 시퀀스(`cpt.training.schedule.grad_accum`·`cpt.lora_arm.grad_accum`) · sft 걸음당 기록 16(`sft.lora_arm.grad_accum`·`sft.training.records_per_step` 제안) 모두 2 로 나누어짐(cpt.md §13.2) — 장마다 32 시퀀스 · 8 기록.

**메모리 — cpt.md §13.4 식 그대로**(체크포인팅 켬 · seq 8,192 · 장당 시퀀스 1): 전체 = `P×16÷N` + `(뿌리 + 층 2)×6` + 로짓 `seq×어휘×12` + 활성 `seq×hidden×(층×2+34)`; LoRA(§15.24 ⑧) = 동결 `P×2÷N` + 어댑터 상태 `A×16÷N` + 모은 몫 `(뿌리 + 층 2)×2` + 로짓 + 활성. 괄호 = 로짓 뺀 값(융합 손실 켬의 하한 — `cpt.training.memory.fused_loss: true`). 판정 문턱 = 80 × (1 − 0.10) = **72GB/장**. 모양 = 고정 판 config.json·safetensors 크기 ㉠(4B: hidden 2,560 · 층 36 · MLP 9,728 · 어휘 151,936 묶임 · P = 8,045,591,552 B ÷ 2 ≈ 4.02B · 층 ≈ 0.101B · 뿌리 ≈ 0.389B · 어댑터 r 256 모든 선형 A ≈ 0.528B).

| 모델 · 방식 | 2장(FSDP2) 장당 GB → 판정 | 1장 GB → 판정 | 쓰임 |
|---|---|---|---|
| **Qwen3-4B 전체**(CPT · SFT 같은 식 — SFT 도 seq 8,192) | **52.9(38.0) → 통과** | 85.1(70.1) → 융합 손실이어야 겨우(여유 1.9GB) — 쓰지 않음 | 시범 (1)(4) CPT · (1)(3) SFT · B0 전체 · B1 · 본 CPT |
| **Qwen3-4B LoRA**(r 256 · 모든 선형) | 26.6(11.7) → 통과 | **34.8(19.9) → 통과** | 시범 (2)(3) CPT · (2)(4) SFT · B0 LoRA · C |
| Qwen3-8B 전체(참고) | 93.8(78.9) → **거부** | — | 이 서버에서 8B 전체 학습 불가 — D2-0635 「8B·14B 는 이전 뒤」의 장비 근거 |
| Qwen3-8B·14B 추론(A0) | — | 가중치 bf16 16.4·29.5GB(㉠ safetensors 크기) → 한 장에 들어감 | W2 생성 채점(vLLM 한 장) |

- **LoRA 4B 는 한 장에 들어가므로** 두 시드를 장마다 하나씩 동시에 돌릴 수 있다(달력은 같고, 작은 걸음의 장 사이 통신 부담만 사라짐 — sft.md §18 「작은 걸음의 처리량 위험」의 처방). 동시 실행은 `CUDA_VISIBLE_DEVICES` 로 장을 나눠 각 run 을 `pmodel run --run <갈래>` 로(실행 열쇠는 장 수와 무관 — cpt.md §13.2). 쓸지는 G1 실측(처리량) 뒤 조율자가 고름(설계 범위).
- 디스크(㉡ cpt.md §15.7·sft.md §18 의 8B 값 ÷ 약 2): 4B 전체 재개 상태 약 65GB · 체크포인트 약 8GB — /DATA 여유 19TB ㉡ D2-0635 로 넉넉함.

**처리량** ㉠(tok/s = MFU × 2 × 312e12 ÷ (6 × 4.02e9)): MFU 35% **약 9,050** · 25% 약 6,460. LoRA 는 전체와 같은 시간으로 어림(보수 — 계산상 가중치 기울기가 없어 약 0.67~0.75 배일 수 있음, 실측 G1).

---

## 4. 일정 어림 — 4B · A100 80GB PCIe ×2(GPU 줄 · 평가·저장 5% 더함 ㉠)

식: 시간 = 토큰 ÷ tok/s × 1.05. 토큰 가정: 본 CPT 약 24.9억(㉡ cpt.md §15.11a 〔D2-0603〕 — 정본은 승인된 본 blend) · 시범 한 벌 = 그 25% 약 6.2억 · 지시학습 S = **17.4만 기록**(㉡ D2-0628 ① 위 끝) × **800 토큰**(㉡ sft.md §18 가정) × 2바퀴 = 2.78억 · S_C = 3만 × 800 × 1바퀴 · 짧은 지시학습 = S 의 10% × 2바퀴.

| 무엇 | 토큰 | MFU 35% | MFU 25% | 비고 |
|---|---|---|---|---|
| A0 생성 채점 — 지시 셋(개발 기출 804 + 일반 묶음 + 망각 감시 묶음) + 관문 | — | 약 2~4시간 | 〃 | 실측 전 어림(4B 한 장 수십 분 · 14B 한 장 1~2시간) — 첫 run 이 정본 |
| 응답 재작성 — 대상 1,478,753 기록(017 포함 ㉡ respgen.md §12) | — | 약 6~10시간 | 〃 | respgen.md §12 의 8B 어림(A100 24~34 GPU-시간)을 4B 계산량(약 0.5배)으로 줄여 2장에 나눔. 시범 분 단위 |
| cpt 출발 전 점검 둘(전체 · LoRA — 시범 자료의 1/50) | 각 약 0.12억 | 각 약 0.4시간 | 각 약 0.6시간 | 본 크기 점검(본 자료 1/50 ≈ 0.5억 · 약 1.6시간)은 아래 본 CPT 줄에 넣음 |
| 학습률 탐침 3점 | 1.5억 | 약 4.8시간 | 약 6.8시간 | |
| **시범 사전학습 2×2** — 전체 2.4벌 + LoRA 2벌 = 4.4벌 | 27.3억 | **약 3.7일** | 약 5.1일 | 바닥 셋 포함(설계 §8 짜임 그대로) |
| sft 출발 전 점검 셋 | — | 합 약 1시간 | 약 1.5시간 | max(20, T÷50) 걸음 |
| 시범 짧은 지시학습 15벌 | 각 0.28억 | 합 약 13.5시간 | 약 19시간 | 2×2 8 + B0 4 + 학습 곡선 3 |
| 시범 평가 16행(15벌 + A0 4B) | — | 약 5시간(2장 나눠 약 2.5시간) | 〃 | 행당 약 0.3시간 어림 |
| C 갈래 — 탐침 3점 × (학습 0.24억 + 지점 생성 채점 셋) | 0.72억 | 약 2.3시간 + 채점 약 3시간 | 약 3.3시간 + 〃 | 시범 사이 빈 틈 |
| **본 CPT** + 본 크기 출발 전 점검 | 24.9억 | **약 3.4일** | 약 4.8일 | |
| 기반 출발 5% 파일럿 | 각 0.14억 | 약 0.5시간 | 약 0.7시간 | 사람 확인 관문 |
| **본 지시학습** — B1 시드 둘 + B0 시드 둘(§6 Q2-233 추천) | 각 2.78억 | 약 36시간(1.5일) | 약 50시간(2.1일) | B1 시드 하나만이면 약 9시간 |
| 최종 평가 | — | 약 0.2일 | 〃 | + 품질 확인·보고(사람 · CPU) |

| 묶음 | GPU 줄 MFU 35% | 25% | D2-0636 어림(㉡) |
|---|---|---|---|
| A0 · 재작성 | 약 0.5일 | 약 0.6일 | 1~2일(사람 확인 포함) |
| 시범(탐침·점검·2×2·짧은 SFT·평가·C) | 약 5.1일 | 약 6.9일 | 6~7일 |
| 본 학습(본 CPT · 5% 파일럿 · 본 SFT 넷) | 약 5.0일 | 약 6.9일 | 4~5일 |
| 최종 평가 | 약 0.2일 | 〃 | 1~2일(보고 포함) |
| **합(GPU 줄)** | **약 10.8일** | **약 14.6일** | — |

- **달력**: GPU 줄 약 11~15일 + 사람 확인 간격(탐침 고르기 · 바닥 고르기 · 시범 보고 · 5% 파일럿 · 총 건수 · blend 승인 — 각 반나절~하루) + 앞쪽 구현·배선(약 7~9 실작업일 — §5, 일부는 GPU 줄과 겹침) → **약 3~4주**. D2-0636 의 「구현 뒤 약 2~3주」는 GPU 쪽 MFU 35% 와 본 SFT 를 B1 만으로 셀 때의 아래 끝이다 — 정본은 출발 전 점검 `plan.json`(cpt.md §15.9 · sft.md §11).
- 시간이 모자라면(D2-0636 ③ 사람 확인 지점): 깎을 수 있는 순서 = 학습 곡선 3벌(약 3시간) → 짧은 B0 LoRA 두 벌 → 시범 둘째 시드(사전학습 두 벌 약 1.7일 — 사람 결정 D2-0592·D2-0636 ③ 을 바꾸는 일이라 사람).

---

## 5. 구현 · 배선 회차(조율자가 순서를 정함 — 담당 · 어림 실작업일)

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **M-in(4B)** | 사람 · 조율자 | 레시피 변경 없음 — `base_model.fetch_enabled` 켬 → 영수증 넷 승인 → import·gate(§2 W1). 14B 기반 반입 run(`base_model.candidates` 넓히기)은 **이전 뒤**(목록을 통째 읽는 run 이 낡을 수 있어 그때 status 전후 대조) | — | 0(실행 반나절) |
| **A0-w** 〔2026-11-22 배선 끝 — 단계·키·실행 순서는 `docs/tools/eval.md` §32〕 | contract-designer(문안) → 조율자 · test-engineer | eval 생성 채점 단계(each_model `base_model.model_choice.instruct_candidates`, use baseline — 개발 기출 tune·pool · 일반 묶음) · `validity` 단계 · `probe` 두 단계(4B 기반·4B 지시) · config 새 잎(레시피 run 에 리터럴 자리가 없어 `scoring`·`engine`·`thinking` 을 config 로 — cf1 선언 동반) · 흐름 uses | W1 | 1 |
| **FW-gen** 〔2026-11-22 구현 끝 — `docs/tools/eval.md` §31 · D2-0638〕 | contract-designer(문안) → tool-builder eval · test-engineer | **망각 감시 생성 채점 묶음**(KMMLU-Redux · KMMLU-Pro 비법률 · HAE-RAE 수능 제외 · MMLU-Pro 법 밖 — eval `probe` 의 `in_alarm_avg` 와 같은 문항)을 `eval_suite` 로 내는 생산자. 지금은 KMMLU-Redux 의 `suite-general-v0` 만 있고(pbench `holdout_dev` — 원천 칸 거름 없음) 나머지 셋이 없음 ㉠. pbench 는 봉인 도구라 eval 새 명령이 후보(문안 회차가 고름) | eval E-fp(있음) | 2 |
| **R1b** | tool-builder respgen · test-engineer | `gold-items-1`(못 읽는 항목이 하나라도 있으면 빼고 셈) · `pmodel-verify` 새 모듈 · 017 건조 셈(respgen.md §16.7) | R1(끝) | 0.5 |
| **R2** 〔2026-11-22 배선 끝 — 단계·키·막힘은 `docs/tools/respgen.md` §17 · 이 문서 §9〕 | contract-designer → 조율자 | respgen 단계(원천당 run 10 — `model` = `model-ckpt.qwen3-4b-instruct@gate_passed`, 도구가 짝 표[primary] 대조) · config `sft.respgen.*` 실키(주석 → 실키, cf1) · 시범 → 전체 | R1b · W1 | 0.5 |
| **MX-ps** | tool-builder mix · data-engineer | 경찰 출제 법령 몫(D2-0628 ① — 목록 work/police-statutes/police_statutes.tsv sha 고정 → 가상 몫 이름 `law_statute_qa_police`, trainset 불변) | MX-rw(끝) | 0.5~1 |
| **MX-w** 〔2026-11-22 배선 끝 — §9(S·S_C·blend 본/시범 · 막힘 Q2-234~236)〕 | contract-designer → 조율자 · data-engineer | mix `sft`(S — 재작성 산출 human 역할 · sftgen generated · 4B 토크나이저 · 차단 입력) · `sft-instruct-start`(S_C) · `blend` 본·시범(되새김 0 — `cpt.replay_ratio` 0.0) · 흐름 uses | R2 · MX-ps · KCI 승인 | 1 |
| **CP-w** 〔2026-11-22 배선 끝 — 단계·키·실행 순서는 §10 · `docs/tools/cpt.md` §15.31〕 | contract-designer → 조율자 · test-engineer | cpt 단계: 출발 전 점검 둘 · 학습률 탐침 셋 · 시범 전체(첫 시드 stable · 바닥 셋 · 둘째 시드) · LoRA 시드 둘 · 본 점검·본 CPT. 장비 값 `params_from_config` 의 `compute.*`(cpt.md §14.3 폐포 시험 ㉮) · 시드·탐침 점·바닥 점의 config 잎(리터럴 자리 없음) · probe·경보 입력 · `primary_size_arms` 시험 | W5 · A0-w(probe) | 2 |
| **S5** 〔2026-11-22 배선 끝 — 단계·키·실행 순서는 §11 · `docs/tools/sft.md` §35〕 | contract-designer → 조율자 · test-engineer | sft.md §19 S5 그대로 — 점검 셋 · 짧은 지시학습 15 · C 조각 사슬 21 · 5% 파일럿 · 본 B0·B1 · config `sft.training` 실키(cf1) · 레시피 시험(점검 승인 · 공식 지시 출발 경보 묶음 · 기반 출발 probe 금지) | MX-w · A0-w · FW-gen | 1.5 |
| **EV-w** 〔2026-11-22 배선 끝 — §11 · `docs/tools/eval.md` §33(사전학습 산출은 우도 — 생성 채점 불가)〕 | contract-designer → 조율자 | 학습 산출 평가 단계(`model_native` 생성 채점 — 시범 15 + 본 · C 지점) · 층 A 보기 우도 표(CPT 지점) | FW-gen · S5 | 1 |
| **VD** | contract-designer → tool-builder verdict | 주 표 셋 비교 · 성공 기준 · `sel-1`(배포 후보 B1 대 C) · 분석 계획 고정 틀(verdict.md §13) — **4B 최종 평가 보고 전**까지 | — | 2.5 |
| G1(GPU 실측) | 조율자(`pmodel run` 만) · data-engineer | cpt·sft 출발 전 점검 실측 · 결정성 두 번 해시 · vLLM 이미지(`containers/infer-vllm`) 첫 실행 · MFU — D2-0635 「이 서버에서 먼저」 | 각 배선 회차 뒤 | — |
| (곁가지) C-mg | tool-builder cpt | `chatvec`(병합 진단 — D2-0584 ①) | (1) 첫 시드 | 1 |
| (범위 밖) RL0 · T-vf | contract-designer · tool-builder | 강화학습 계약 · 검증기 새 판 — 4B 강화학습은 RL0 뒤 이 서버 또는 이전 뒤(D2-0636 ①) | — | — |

- **임계 경로 위 구현·배선 합**: A0-w 1 + FW-gen 2 + R1b 0.5 + R2 0.5 + MX-ps 0.75 + MX-w 1 + CP-w 2 + S5 1.5 + EV-w 1 ≈ **10 실작업일**(VD 2.5 는 시범 중 병렬). 동시 팀 하나 규칙(사람 지시) 아래에서 GPU 가 돌기 시작하면(W2·W3) 뒤 배선은 GPU 줄과 겹친다 — 사전학습 쪽(CP-w)은 KCI 승인(11-23~)과 blend 승인이 앞을 막으므로 A0-w → R1b → R2 → FW-gen → MX-ps·MX-w → CP-w → S5 → EV-w 순을 추천(조율자 결정).
- **영향받는 도구**: eval(FW-gen 새 명령 후보 — 기존 명령·산출 불변) · respgen(R1b) · mix(MX-ps) · verdict(VD) · cpt(C-mg — 곁가지). sft·ckpt·trainset 은 코드 변경 없음(배선만). 봉인 도구(ckpt·pbench)는 고치지 않음.

---

## 6. 사람이 정할 것 → `docs/decisions/open.md` Q2-232 · Q2-233 · 〔배선 회차 R2·MX-w — §9〕 Q2-234 · Q2-235 · Q2-236

| 번호 | 물음 | 추천 |
|---|---|---|
| Q2-232 | 4B 「최종 평가」에서 봉인 최종 묶음(주 결과 기출 등)을 열까? 봉인은 한 번만 열린다(D2-0428) | (가) 열지 않음 — 4B 최종 평가는 열린 묶음(개발 기출 804 · 망각 감시 · 열린 2차 셋)으로 하고, 봉인은 강화학습과 이전 뒤 주 모델까지 끝난 뒤 한 번 |
| Q2-234 | 지시학습 혼합의 「도메인 원천」 닫힌 목록(값 null — 혼합이 시작 전에 멈춤) | (가) 지금 입력에 든 도메인 원천 열셋(민사 포함) |
| Q2-235 | 일반 대화·안전 몫을 채울 지시학습 자료가 없음(변환 미작성 — 일반은 017 뿐, 안전 0) | (가) 일반 일곱·안전 둘 변환을 먼저 계약·구현(2~3일, GPU 줄과 겹쳐 진행) |
| Q2-236 | 본 학습 혼합 넷의 필수 「덧붙는 차단 목록」 생산 단계가 영영 막힘(생성 평가 봉인 입력 없음 · 외부 벤치 차단 명령 미구현) | (가) 외부 벤치 차단 목록(D2-0544 ⑤)을 먼저 구현해 채우고 생성 평가 봉인은 그 묶음을 쓸 때만 요구 |
| Q2-233 | 본 학습에 B0 본(기본 + 같은 S)을 넣고 시드를 몇으로 할까? D2-0636 ① 은 B1 + C 만 적음 | (가) B0 본·B1 본 지시학습 각 시드 둘(사전학습은 한 번) — 연구 질문 B1 − B0(D2-0420)의 짝, 추가 GPU 약 1.1일 |

- 정할 필요 없는 것(이미 결정·규칙): 4B 학습률(탐침 뒤 사람 — D2-0563 ③) · 바닥(D2-0563 ④) · 되새김 확정(D2-0603 ①) · 지시학습 총 건수(mix 보고 뒤 사람 — D2-0522) · C 학습률(D2-0597 Q2-221) — 모두 §2 의 사람 확인 지점에서 기존 규칙대로.

---

## 7. 이번 회차에 바꾼 것 · 낡음 확인

- config: `base_model.primary` null → `qwen3-4b-base` · `base_model.model_choice` 주석(D2-0635 — 이 서버에서 primary 고정, 세 후보 측정은 이전 뒤 고르기) · `compute` 머리 주석(이 서버 프로필 · 데이터시트 출처 · 값 그대로) · `compute.main_training_site` 주석(값 그대로) · `experiments.primary_size_arms` 값. 시험 선언: `test_p1_close_te.py` `CHANGED_VALUES_SINCE_BASE` 에 두 키(`pytest -k cf1` 3 통과 ㉠). 백업 `work/q4b-wiring/backup/`.
- 레시피·도구 코드·봉인 도구·진행 중 단계(qagen KCI) 불변.
- `pmodel status --json` 전후(`work/q4b-wiring/status_{before,after}.json`): 단계별 상태·run 상태·이유 대조 결과는 커밋 메시지에(두 키 모두 읽는 run 이 없음).

## 8. 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값의 생산자 | gates.toml 그대로 — 새 게이트 없음 |
| ② consumes ⊆ 생산자 checks | 새 consumes 없음(배선은 §5). 이음 확인 ㉠: cpt `final`(checkpoint_native) → sft `init`(checkpoint_hf) = is_a 로 받음 · respgen `sft_rewritten_jsonl` → mix `human`(sft_jsonl) = is_a · mix `mixed` → sft `records` · eval `probe` → cpt·sft `probe` · eval `results` → sft `alarm_*` |
| ③ 단계 그래프가 types 로 이어지나 | ckpt import(4B 기반·지시) → mix(토크나이저) · respgen(model) · sft(init·chat_source) · eval(model) → … → eval 최종. **끊긴 곳 하나**: 망각 감시 생성 채점용 `eval_suite`(KMMLU-Pro·HAE-RAE·MMLU-Pro) 생산자 없음 → FW-gen |
| 값 한 곳 | 장비 값은 config `compute` 한 곳(값 그대로) · 모델은 `primary`·`instruct_pairs` · 시범 갈래는 `primary_size_arms` — 이 문서는 키를 가리킴 |

---

## 9. 배선 회차 R2·MX-w 기록(2026-11-22 — contract-designer · W3·W4·W5. respgen 쪽 정본 = `docs/tools/respgen.md` §17)

> 근거: D2-0579 [2] · D2-0584 ③⑥ · D2-0588 ② · D2-0603 ①② · D2-0608 · D2-0622·D2-0625~D2-0628 · D2-0631 · D2-0634 · D2-0639. 레시피·설정·흐름·레시피 시험만 — 도구 코드·tool.toml·봉인 도구·진행 중 단계(qagen KCI) 불변. mix 계약 문서(`docs/tools/mix.md`)는 다른 회차가 같은 시각에 구현 절을 쓰고 있어 이 회차는 손대지 않음(배선 기록은 이 절).

### 9.1 단계(흐름 `research` uses 에 모두 더함)

| 단계 | 명령 | 입력 | 설정 | 산출 |
|---|---|---|---|---|
| `respgen_<원천>` 아홉 | respgen `rewrite` | respgen.md §17 | `sft.respgen.*`(실키) · `base_model.*` · `sft.response_form.*` | `<원천>-sft-rw-qwen3-4b` · `<원천>-rw-report-qwen3-4b` |
| `sft_main`(S) | mix `sft` | `human` = 재작성 산출 아홉 + 민사 원 산출(`aihub-civil-sft`) · `generated` = sftgen 대량 다섯(`sftgen-bulk-{law,admrul,manual,textbook,investigation-textbook}.qwen3-5-122b-a10b@approved`) · `registry` = `id-registry-study-v0@approved`(trainset 의 부모) · `registry_v01` = `id-registry-v01@v2` · `blocklist` = `blocklist-v01@v2`(생산 단계와 같은 판 — GE179) · `blocklist_add` = `blocklist-gen-v01@approved` · `tokenizer` = `model-tokenizer.qwen3-4b-instruct@gate_passed` | mix tool.toml `[config_reads]` 의 `sft:` read 전부 + 보기 여덟 + `response_form ← sft.response_form.form` | `sft-mix-qwen3-4b` |
| `sft_instruct_start`(S_C) | mix `sft-instruct-start` | S 와 **같은 입력**(부분집합 아님 — mix §31.4 ②) | `sft-instruct-start:` read 전부(경찰 하한 = `sft.mix.instruct_start_police_share_min` · 일반 = `sft.mix.instruct_start_general_ratio`) + `sft_total_records ← sft.instruct_start.max_records` + `response_form` + 보기 여덟 | `sft-mix-c-qwen3-4b` |
| `blend_main` | mix `blend` | `corpus` = 도메인 정제 13(`cpt.epochs_group` 의 원천 — 행정규칙 첨부는 반복 0 이라 뺌, 되새김 원천 없음) · `marks` · `rule_qa` = trainset 규칙 문답 승인 12 · `qa` = qagen 재거름 법령·행정규칙·매뉴얼 + 판례 + KCI · `chunks` = 두 문답 생산 단계가 받은 조각 참조 그대로 12 · 보존·차단 = S 와 같음 · `tokenizer` = `model-tokenizer.qwen3-4b-base@gate_passed` | `blend:` read 전부 + 보기 여덟(`cpt.replay_ratio` 0.0 → 되새김 입력 없음 · `cpt.budget_tokens` null = 정상) | `blend-main-qwen3-4b` |
| `blend_pilot` | mix `blend` | 본과 같음 | 본과 같음 + `doc_sample_share ← stop_rule.pilot_budget_share`(0.25) | `blend-pilot-qwen3-4b` |

**config 실키**(cf1 선언 넷 — `test_p1_close_te.NEW_KEYS_SINCE_BASE`): `sft.respgen`(덩이 — batch 256 · seed 0 · sample_per_source 1000 · include_general_mrc true) · `sft.mix.police_share_extra_targets: [law_statute_qa_police]`(덧붙임 목록 — 기존 `police_share_targets` 에는 넣지 않음: 그 목록을 받는 생산 단계 21 이 낡음, MX-ps §33.2 ①; casegen 은 D2-0634 로 뺌) · `sft.mix.police_statute_ids_path: recipes/police/clean_tables/police_statute_ids.tsv` · `sft.mix.police_statute_ids_sha256`(파일 sha ㉠ 일치). 백업 `work/backup-2026-11-22-mx-w/`.

### 9.2 설계 범위 안의 결정(장부 기록 요청)

1. **산출 이름 끝 `-qwen3-4b`**: 재작성·혼합·사전학습 자료는 모델(재작성 모델·토크나이저)에 묶인다. 이전 뒤 8B·14B 판이 같은 이름을 쓰면 `@approved` 별칭이 옮겨 가 4B 학습 단계가 저절로 다른 판을 읽는다 — 이름으로 가른다.
2. **S·S_C 토크나이저 = 4B 지시 모델의 것**: 혼합은 토크나이저를 긴 응답 토큰 셈에만 쓰고, sft 는 기반 출발에서도 짝 지시 모델의 틀·토크나이저로 렌더한다(sft.md §4.1 표) → 실제 학습 렌더와 같은 셈. 사전학습 자료(blend)는 출발 = 4B 기반이라 기반 토크나이저.
3. **시범 blend 의 표집 몫 = `stop_rule.pilot_budget_share` 를 직접 읽음**: cpt.md §15.10 의 식 max(`pilot_tokens` ÷ 필요 토큰, `pilot_budget_share`)는 필요 토큰 ≥ 20억(= 5억 ÷ 0.25)이면 0.25 그대로 — 어림 본 약 24.9억(㉡ cpt.md §15.11a)이라 성립. 레시피는 식을 계산하지 못하고 갈래 덮어쓰기(`experiments.arm_params`)는 mix 에 아직 없음(값을 주면 `param_value_not_implemented`) → 같은 숫자를 두 곳에 두지 않으려고 사람 값 키를 그대로 읽음. 승인된 본 blend 의 필요 토큰이 20억 아래로 나오면 조율자가 사람에게 올림.
4. **blend 입력에서 뺀 것**: 행정규칙 첨부(`admrul-hwp-md-clean` · 그 규칙 문답 — 반복 상한 0 = 학습 제외, D2-0575) · 되새김 원천(되새김 0 — `replay_not_allowed`) · qagen 교재·수사 교재 대량(멈춘 채 승인 없음 — D2-0513). 쓰지 않는 입력은 실행 열쇠에만 들어가 까닭 없는 낡음을 만든다(mix §31.6 ① 과 같은 이유).
5. **`blocklist_add` 는 생성 갈래 봉인 하나**(D2-0448 · mix §18.4): 외부 벤치 차단 목록(eval `trainblock` → `blocklist-ext-v01`, D2-0544 ⑤)은 그 명령이 구현되지 않아 낼 단계가 없음 — 생기면 같은 목록에 더함. 이 둘이 함께 막힘의 원인 → Q2-236.
6. **sftgen 은 승인된 대량 다섯**(D2-0631 교체 규칙은 주석에 — 추가 생성 승인 뒤 네 원천은 bulk → extra, 소관 밖 법령은 더함. 같은 원천 둘을 함께 넣으면 mix `inputs.ids_disjoint` 가 시작 전에 막음).
7. **cf1 시험의 「옛 키 읽음」 검사를 좁힘**(`test_p1_close_te.py` — test-engineer 검토 요청): mix 는 보기 파라미터 여덟(`cfg_cpt ← cpt`·`cfg_synth ← synth` 등 — 실행 열쇠 밖)을 반드시 받고(없으면 `param_invalid` — `configreads.check`), respgen 은 `models ← base_model.models` 를 받는다. 검사는 「지운 옛 키의 부모 덩이를 읽음」도 실패로 셌는데, 이미 설정에서 지운 키는 부모를 읽어도 계획에 들 수 없으므로 **아직 설정에 남은 옛 키**의 부모 읽기만 세게 바꿈(직접 읽기는 그대로 실패).

### 9.3 지시와 다르게 한 것

- **지시학습 총 건수 `mix.sft_total_records` 는 null 그대로**(조율자 지시: 「표본 실행용 초기값과 주석」). 까닭 ㉠(mix 코드 `sftmix.py`): ① null 이 D2-0522(Q2-176 ①)이 정한 「최대와 재료 표를 보고하고 멈춤」 길 자체이고, 그 보고가 사람이 15~19만 사이에서 값을 고르는 재료다(D2-0625 ①) ② 표본 실행(`--limit`)에서 총 건수는 표본 재료로 줄지 않는다 — 17만 같은 값을 넣으면 표본 혼합은 몫 미달(`share_unmet`)로 실패한다 ③ 공유 설정의 사람 값을 바꾸는 일이다. 표본으로 혼합 길을 끝까지 돌려 보려면 표본 실행이 보고한 최대 이하의 작은 값을 `config.local.yaml` 에만 적는다(커밋하지 않음 — 아래 실행 순서 ⑤).

### 9.4 막힘과 푸는 법(㉠ `pmodel status --json` — 이 회차 뒤)

| 단계 | 막는 것 | 푸는 법 |
|---|---|---|
| `respgen_*` 아홉 | 4B 지시 모델 반입 산출 없음 · **도구 결함**: 등록부 통째(`models`)를 respgen 항목 모델이 거부(생성 끝점 항목 칸 — 실행하면 `param_invalid`, respgen.md §17 막힘 ①) | respgen 고침(tool-builder — GPU 전 필수) · W1 — 사람이 `fetch_enabled` 를 켜고 영수증 승인 → import(자동 `@gate_passed`) |
| `sft_main`·`sft_instruct_start` | 재작성 산출 아홉의 승인 · 4B 지시 토크나이저 · `blocklist-gen-v01` 없음 | 재작성 전체 승인(W3) · **Q2-236** |
| 〃 (재료가 다 와도 실행에서) | ① 도메인 원천 목록 `sft.mix.domain_sources` = null → `param_value_missing` ② 일반·안전 원천 지시학습 자료 없음 → 안전 몫 0 건이라 최대 16 건 · 일반 = 017 뿐 ③ 총 건수 null → 최대 보고 후 멈춤(설계대로) | ① **Q2-234** ② **Q2-235** ③ 보고를 보고 사람이 총 건수(D2-0625) |
| `blend_main`·`blend_pilot` | KCI 문답(`qagen_bulk_core_kci` — 진행 중) 승인 · 4B 기반 토크나이저 · `blocklist-gen-v01` 없음 | KCI 끝·감사·승인(11-23~ — D2-0628 ②) · W1 · **Q2-236** |

- 〔2026-11-23 — D2-0647 ⑤⑥⑦〕 Q2-234 는 「지금 입력 열셋」으로, Q2-235·Q2-236 은 (가)로 닫힘. 계약: 일반·안전 원천 변환 = `docs/tools/trainset.md` §21(회차 G1~G3 · 새 사람 값 Q2-237·Q2-238), 외부 벤치 차단 목록 = `docs/tools/eval.md` §34(회차 TB1·TB2 — 혼합 넷의 덧붙는 차단 목록을 `blocklist-ext-v01` 로 바꾸고 생성 갈래 봉인은 생성 평가를 쓸 때만), 받는 쪽 = `docs/tools/mix.md` §34. 위 표의 막힘 ②·`blocklist-gen-v01` 은 그 구현·배선 회차가 푼다.
- **낡음 확인** ㉠(`pmodel status --json` 전후 — `work/mx-w/status_{before,after}.json`, 각 약 9분): 기존 139 단계·455 항목(단계 + run)의 상태·이유 차이 **0**(달라진 것은 「다음에 돌릴 명령」 안내 칸에 새 하류 단계가 붙은 것뿐) · 새 단계 13 모두 「막힘」(respgen 아홉 = 4B 지시 반입 산출 없음 · S·S_C = 재작성 산출 승인 없음 · blend 둘 = KCI 문답 승인 없음 — 첫 미해결 참조만 보임). 그 사이 남의 커밋 둘(mix 기간 계산 몫 · 장부)이 들어왔으나 기존 항목 상태는 그대로.

### 9.5 실행 순서(모두 `pmodel run` — 막힘이 풀리는 대로)

1. W1 반입: `pmodel run fetch_models --run qwen3-4b-instruct` · `--run qwen3-4b-base` → `pmodel decide` → `pmodel run model_import --run qwen3-4b-instruct` · `--run qwen3-4b-base` → `pmodel run model_gate --run qwen3-4b-base`.
2. 재작성 표본: `CUDA_VISIBLE_DEVICES=0 pmodel run respgen_law --limit 1000` ‖ `CUDA_VISIBLE_DEVICES=1 pmodel run respgen_precedent --limit 1000` → 같은 꼴로 나머지 일곱 → 시범 보고 → 사람.
3. 재작성 전체: `pmodel run respgen_<원천>`(장마다 하나) → `pmodel decide`(아홉 산출 승인).
4. Q2-234·235·236 처리 뒤 혼합 표본: `pmodel run sft_main --limit 1000` — 총 건수 null 이므로 표본 재료의 최대와 몫별 재료 표를 알리고 멈춤(mix.sft_capacity).
5. (선택) 표본 길 끝까지: 4 의 최대 이하 값을 `config.local.yaml` 의 `mix.sft_total_records` 에 잠시 적고 `pmodel run sft_main --limit 1000` → 확인 뒤 지움.
6. 전체 보고: `pmodel run sft_main`(null — 전체 재료의 최대 보고) → 사람이 총 건수(15~19만 — D2-0625 ①·D2-0628 ①) → `pmodel run sft_main` → 승인. S_C: `pmodel run sft_instruct_start --limit 5000`(경찰 2.4만이 필요해 표본이 작으면 몫 미달 — 표본은 길 확인용) → `pmodel run sft_instruct_start` → 승인.
7. 사전학습 자료: KCI 문답 승인 뒤 `pmodel run blend_main --limit 1000` → `pmodel run blend_main` → 필요 토큰·점검표 사람 승인(D2-0562) → `pmodel run blend_pilot` → 승인.

### 9.6 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 | 새 게이트 없음(gates.toml 불변) — 새 단계 결과는 `pmodel decide` 승인 |
| ② consumes ⊆ 생산자 checks | respgen `records`(sft_jsonl ← trainset build) · `model`(checkpoint_hf ← ckpt import) · `verifier`(← trainset verifiers) · `evidence`(clean_text_jsonl ← prep) — 모두 기존 이음. mix `human` ← respgen `sft_rewritten_jsonl`(is_a sft_jsonl — spine FL-04 하위 허용) · `generated` ← sftgen `synthetic_sft_jsonl` · `rule_qa` ← trainset `cpt_qa_jsonl` · `qa` ← qagen `synthetic_jsonl` · `chunks` ← chunk `source_chunks` · `tokenizer` ← ckpt `tokenizer_line` |
| ③ 단계 그래프 | trainset build → respgen → mix sft·sft-instruct-start → (S5 sft) · prep·chunk·trainset cpt·qagen → mix blend → (CP-w cpt). 끊긴 곳: `blocklist-gen-v01`(생산 단계의 입력 없음)·`blocklist-ext-v01`(생산 명령 없음) → Q2-236 · 일반·안전 원천 지시학습 자료(변환 없음) → Q2-235 |
| 레시피 시험 | `packages/pmodel-testing/tests/test_recipe_rw_mix_wiring.py` — 재작성 길 하나·근거 입력 · S·S_C 같은 입력·원 산출과 재작성 함께 금지·bulk/extra 겹침 · 설정 읽기 배선 전부 · 경찰 출제 법령 키 · blend 본/시범·되새김 0·조각 폐포 · 보존 판·흐름 — 음성 대조 14 · 혼합 넷 파라미터 = mix 모델 검증 통과 · respgen 파라미터 검증은 도구 결함으로 `xfail(strict)` |

---

## 10. 배선 회차 CP-w 기록(2026-11-22 — contract-designer · W7·W8·W9·W14. 단계·설정·설계 범위 결정의 정본 = `docs/tools/cpt.md` §15.31)

> 근거: D2-0562·D2-0563 ③④⑤·D2-0570·D2-0590·D2-0592·D2-0595·D2-0597·D2-0603 ①·D2-0611·D2-0621·D2-0623·D2-0630·D2-0636·D2-0637·D2-0640. 레시피·설정·흐름·레시피 시험만 — 도구 코드·tool.toml·봉인 도구·진행 중 단계(qagen KCI) 불변.

### 10.1 단계 → 순서표 자리

| 순서표 | 단계(run) | 산출(끝 `-qwen3-4b`) |
|---|---|---|
| W7 | `cpt_preflight_main` · `cpt_preflight_pilot` · `cpt_preflight_pilot_lora` | `cpt-preflight-{main,pilot,pilot-lora}-qwen3-4b` |
| W8 | `cpt_lr_probe`(`lr_probe_1`·`2`·`3` — 2e-5·5e-5·1e-4 = `cpt.lr_peak_candidates`) | `cpt-lr-probe-<n>-qwen3-4b`(+ trace) |
| W9 전체 | `cpt_pilot_full_s1_stable` → `cpt_pilot_full_s1_floor`(`zero`·`hundredth`·`tenth`) · `cpt_pilot_full_s2` | stable: trace·points·`cpt-pilot-full-s1-state-qwen3-4b` · pretrain: final·trace·points·merged |
| W9 LoRA | `cpt_pilot_lora`(`s1`·`s2` — 한 장씩 동시) | `cpt-pilot-lora-s<k>-qwen3-4b`(+ trace·points·merged) |
| W14 | `cpt_main`(+ 점검 = W7 의 `cpt_preflight_main` 그대로) | `cpt-main-qwen3-4b`(+ trace·points·merged) |

- **순서표와 다른 점 하나**: 본 자료 점검(`cpt_preflight_main`)은 W14 가 아니라 **W8 앞**에 돈다 — 학습률 탐침이 본 자료·본 자료의 승인된 점검을 받으므로(cpt.md §15.10). 같은 산출을 본 CPT 가 다시 받아 GPU 합(§4)은 그대로, 다만 W8 이 본 blend 승인(W5 본)을 기다린다(§4 의 「본 크기 점검 약 1.6시간」이 W14 줄에서 W8 앞으로 옮겨 감).
- 갈래 값(탐침 점·바닥 후보·둘째 시드·LoRA 일정)은 config `cpt.training.arms`(사람 값이 아닌 사본 — 정본과 같은지 레시피 시험이 묶음). cf1 선언 추가 없음(`cpt.training` 덩이 선언 안).

### 10.2 실행 순서(모두 `pmodel run` — 막힘이 풀리는 대로)

1. 앞 회차 그대로: W1 반입(§9.5 ①) → `pmodel run forgetting_probe --run qwen3-4b-base`(표본 → 전체 → 승인) → **레시피의 `forgetting-probe.qwen3-4b-base@v1` 11 곳을 승인한 전체 산출의 판 번호로 고침**(표본을 먼저 돌렸으면 v2 이상 — `pmodel show forgetting_probe`) · W5 본 blend 승인.
2. `pmodel run cpt_preflight_main` → `pmodel decide`(점검표 + 필요 토큰 × 장비 시간 — D2-0562).
3. `pmodel run cpt_lr_probe`(셋 차례로 — 각 약 1.6~2.3시간 ㉡ §4) → 개발 평가(EV-w) → 사람이 `cpt.training.lr_peak` 를 적음(도메인 이득·망각 — D2-0563 ③).
4. `pmodel run cpt_preflight_pilot` · `CUDA_VISIBLE_DEVICES=0 pmodel run cpt_preflight_pilot_lora` → `pmodel decide`(둘).
5. `pmodel run cpt_pilot_full_s1_stable` → `pmodel decide`(일정 유지 끝 상태) → `pmodel run cpt_pilot_full_s1_floor`(셋) → 개발 평가 → 사람이 `cpt.decay_floor` 를 적음(D2-0563 ④).
6. `pmodel run cpt_pilot_full_s2` → `CUDA_VISIBLE_DEVICES=0 pmodel run cpt_pilot_lora --run s1` ‖ `CUDA_VISIBLE_DEVICES=1 pmodel run cpt_pilot_lora --run s2`.
7. 시범 지시학습·평가(S5·EV-w) → 시범 보고 → 사람(W12) → `pmodel run cpt_main`.
- 경보로 멈추면: 사람이 보고 `config.local.yaml` 의 `cpt.training.forgetting_alarm`(또는 `domain_alarm`)`.acknowledged_until_tokens` 에 그 지점 토큰 → 같은 명령. **그 run 이 끝나면 지움**(모든 학습 run 이 같은 덩이를 읽음).
- 시간이 모자라면(D2-0636 ③): 깎는 순서는 §4 끝 그대로 — 사전학습 쪽은 둘째 시드(`cpt_pilot_full_s2`·`cpt_pilot_lora --run s2`)가 사람 결정 몫.

### 10.3 막힘과 푸는 법(㉠ `pmodel status --json` — 이 회차 뒤)

- **낡음 확인** ㉠(`pmodel status --json` 전후 — `work/cp-w/status_{before,after}.json`, 약 10·15분): 기존 468 항목(단계 + run)의 상태·이유 차이 **0**(그 사이 남의 커밋 없음 — HEAD 같음) · 새 단계 9 모두 「막힘」(화면의 첫 미해결 참조 = 본/시범 blend 승인).


| 막는 것 | 단계 | 푸는 법 |
|---|---|---|
| 4B 기반 반입 산출 없음(`model-ckpt.qwen3-4b-base@gate_passed`) | 새 9 단계 모두 | W1 — 사람이 `base_model.fetch_enabled` · 영수증 승인 |
| 본·시범 blend 승인 없음 | 모두 | KCI 문답 승인(11-23~) · **Q2-236**(필수 덧붙는 차단 목록) · W5 |
| `forgetting-probe.qwen3-4b-base` 판 없음 | 점검 셋 · stable·pretrain 전부 | 1 의 probe 전체 실행 |
| 정점 학습률 `cpt.training.lr_peak` = null(설계대로 — 탐침 뒤 사람) | stable · 바닥 셋 · 둘째 시드 · 본 CPT(`param_value_missing`) | 3 의 사람 선택 — 점검·탐침·LoRA 는 기다리지 않음 |
| 바닥 `cpt.decay_floor` = probe(설계대로 — 바닥 탐침 뒤 사람) | 둘째 시드 · LoRA 둘 · 본 CPT | 5 의 사람 선택 |

### 10.4 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 | 새 게이트 없음(gates.toml 불변) — 새 단계 결과는 `pmodel decide` 승인 |
| ② consumes ⊆ 생산자 checks | cpt `train` ← mix `blend`(binidx) · `init` ← ckpt import(checkpoint_hf) · `probe` ← eval `probe`(forgetting_probe) · `preflight` ← cpt `preflight`(cpt_preflight) · `resume_from` ← cpt `stable`(cpt_train_state) — 모두 tool.toml 의 같은 타입 이음 |
| ③ 단계 그래프 | ckpt import(4B 기반) · mix blend 본·시범 · eval probe → cpt 점검 셋 → 탐침 · stable → 바닥 셋 · 둘째 시드 · LoRA 둘 · 본 CPT → (S5 sft `init` · EV-w eval). 끊긴 곳: 앞 회차의 Q2-236(blend 의 필수 차단 목록) 그대로 |
| 레시피 시험 | `packages/pmodel-testing/tests/test_recipe_cpt_wiring.py` — 파라미터 = cpt 모델·명령 적합 · 갈래 사본 = 정본 · 2×2 표 · 되새김 0 · probe 원천 = A0-w · 점검 짝(장비 칸) · stable → 바닥 이음 · 장비·이름·흐름 — 음성 대조 포함 |

---

## 11. 배선 회차 S5·EV-w 기록(2026-11-22 — contract-designer · W10·W11·W12·W13·W15·W16. 단계·설정·설계 범위 결정의 정본 = `docs/tools/sft.md` §35 · `docs/tools/eval.md` §33)

> 근거: D2-0563 · D2-0579 [1]·[5] · D2-0590·D2-0592 · D2-0597 · D2-0603 ② · D2-0608 · D2-0635·D2-0636 · D2-0640 · D2-0642 · D2-0644. 레시피·설정·흐름·레시피 시험만 — 도구 코드·tool.toml·봉인 도구·진행 중 단계(qagen KCI) 불변.

### 11.1 단계 → 순서표 자리

| 순서표 | 단계(run) | 산출(끝 `-qwen3-4b`) |
|---|---|---|
| W10 | `sft_pre_full` · `sft_pre_lora` · `sft_pre_c` | `sft-preflight-{full,lora,c}-qwen3-4b` |
| W11 | `sft_short_fullcpt_fullsft` · `sft_short_loracpt_lorasft` · `sft_short_loracpt_fullsft` · `sft_short_fullcpt_lorasft`(2×2 넷 × s1·s2 — 전체 CPT 출발의 s1 둘은 바닥 선택 뒤 주석 풂) · `sft_short_b0_full` · `sft_short_b0_lora`(s1·s2) | `sft-short-<갈래>-s<k>-qwen3-4b`(+ trace) |
| W12 | `ev_cpt_init` · `ev_cpt_lr_probe` · `ev_cpt_floor` · `ev_cpt_pilot` · `ev_cpt_validity`(우도 — 사전학습 산출) · `ev_sft_short` · `ev_sft_validity`(생성 — 지시학습 산출) | `ev-cpt-*` · `ev-sft-*` · `ev-validity-*` |
| W13 | `sft_c_seg1` → `ev_c_seg1` → `sft_c_seg2` → `ev_c_seg2` → `sft_c_seg3` → `ev_c_seg3` → `sft_c_final`(run lr1·lr2·lr3 = `sft.instruct_start.lr_probe`) · `ev_sft_c` | `sft-c-lr<n>-seg<i>-{point,state,trace}-qwen3-4b` · `sft-c-lr<n>-qwen3-4b` |
| W14 뒤 | `ev_cpt_main` | `ev-cpt-main-*` |
| W15 | `sft_b1_pilot5` → `ev_sft_pilot5` → `sft_b1_main`(s1 — s2 는 Q2-233 주석) · (주석) `sft_b0_pilot5`·`sft_b0_main` | `sft-pilot5-b1-qwen3-4b` · `sft-b1-s1-qwen3-4b` |
| W16 | `ev_sft_main` · `ev_sft_c` · A0-w `a0_gen_*` — 열린 묶음 여섯(봉인 묶음은 Q2-232) | — |

- **순서표와 다른 점**: ① W11 의 「학습 곡선 3」은 주석 초안 — 지점 토큰이 시범 자료 크기에 달리고 cpt 평가 지점(토큰 고정)이 시범의 0.25·0.5·0.75 지점을 내보내지 않음(sft.md §35 ④) ② W12 의 사전학습 산출 평가는 생성 채점이 아니라 **보기 문자 우도**(채팅 틀이 없는 체크포인트는 생성 채점을 받지 않음 — eval.md §33 ①) ③ 짧은 지시학습 단계 수 15 → 지금 살아 있는 run 10(2×2 (1)(4) 첫 시드 둘 · 학습 곡선 셋은 사람 값·바닥 선택 대기).

### 11.2 실행 순서(모두 `pmodel run` — 막힘이 풀리는 대로)

1. 앞 회차 그대로: W1 반입 · A0-w(`watch_suite` → `a0_gen_*` → `a0_validity` → `forgetting_probe --run qwen3-4b-instruct`) — **레시피의 `forgetting-probe.qwen3-4b-instruct@v1` 13 곳을 승인한 전체 산출의 판 번호로 고침**(표본을 먼저 돌렸으면 v2 이상) · R2 → MX-w(`sft_main`·`sft_instruct_start` 승인).
2. 점검: `pmodel run sft_pre_full` · `CUDA_VISIBLE_DEVICES=0 pmodel run sft_pre_lora` ‖ `CUDA_VISIBLE_DEVICES=1 pmodel run sft_pre_c` → `pmodel decide`(셋).
3. C 사슬(CPT 와 무관 — GPU 빈 틈, 학습률 셋을 장마다): `CUDA_VISIBLE_DEVICES=0 pmodel run sft_c_seg1 --run lr1` ‖ `…=1 … --run lr2` → 승인(point·train_state) → `pmodel run ev_c_seg1 --run lr1_watch_kmmlu_redux` …(넷) → 승인 → `pmodel run sft_c_seg2 --run lr1`(시작 전 판정) → … → `sft_c_final` → `ev_sft_c` → 사람이 C 학습률을 고름.
4. 사전학습 평가: `cpt_lr_probe` 승인 뒤 `pmodel run ev_cpt_init` · `ev_cpt_lr_probe` → 사람이 `cpt.training.lr_peak` · 바닥 탐침 승인 뒤 `ev_cpt_floor` → 사람이 `cpt.decay_floor` → **2×2 (1)(4) 의 s1 run 과 그 평가 run 의 `<고른 바닥>` 을 그 이름으로 바꿔 주석을 풂**(status 전후 대조).
5. 시범 짧은 지시학습: CPT 시범 산출(merged) 승인 뒤 `pmodel run sft_short_<갈래> --run s<k>`(LoRA 는 장마다 시드 하나) → 승인 → `ev_sft_short` · `ev_cpt_pilot` · 관문 둘 → **시범 보고 → 사람(W12)**.
6. 본: `cpt_main` 승인 → `ev_cpt_main` · `pmodel run sft_b1_pilot5` → 승인 → `ev_sft_pilot5`(둘) → 승인 → `pmodel run sft_b1_main --run s1`(시작 전 파일럿 확인 — 5%p 넘게 낮으면 사람) → 승인 → `ev_sft_main` · `ev_sft_validity --run b1_s1`.
- 경보로 멈추면(C 조각): `config.local.yaml` 의 `sft.alarm.instruct_start.acknowledged_until_share` 에 그 지점 몫 → 같은 명령 → **그 run 이 끝나면 지움**. 파일럿 확인으로 멈추면 `sft.alarm.base_start_pilot.acknowledged_pilot` 에 메시지의 파일럿 id 앞 12자.
- 승인 항목이 많다(C 사슬 하나 = 조각 산출 셋 × 셋 + 지점 채점 넷 × 셋) — 조율자가 `pmodel decide` 를 단계별로 묶어 처리.

### 11.3 막힘과 푸는 법(㉠ `pmodel status --json` — 이 회차 뒤)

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

### 11.4 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 | 새 게이트 없음(gates.toml 불변) — 멈춤(경보·파일럿)은 도구 안 판정 + 사람 인정 키, 결과는 `pmodel decide` 승인 |
| ② consumes ⊆ 생산자 checks | sft `records` ← mix `mixed`(mixed_training_jsonl) · `init` ← ckpt import·cpt `merged`(checkpoint_native is_a checkpoint_hf) · `chat_source` ← ckpt import · `probe` ← eval `probe` · `preflight` ← sft `preflight` · `resume` ← sft `train-part` `train_state`(sft_state) · `alarm_model` ← `point` · `alarm_results`·`alarm_reference`·`pilot_results`·`reference_results` ← eval `evaluate`(eval_results) · eval `model_native` ← sft `final`·`point`·cpt `final`·`merged` · validity `model` ← 같은 체크포인트(is_a) — 모두 tool.toml 의 같은 타입 이음(사본 레시피로 240 run 계획 — 남은 실패는 모두 「입력 승인 없음」) |
| ③ 단계 그래프 | ckpt(4B 기반·지시) · mix S·S_C · cpt 시범·본 merged · eval probe·A0 → sft 점검 셋 → 짧은 지시학습 · C 사슬 · 5% 파일럿 → 본 B1 → eval 생성·우도·관문. 끊긴 곳: 앞 회차의 Q2-234·235·236(혼합) · blend(KCI·Q2-236) 그대로 + 학습 곡선 지점(§11.1 ①) |
| 레시피 시험 | `packages/pmodel-testing/tests/test_recipe_sft_evw_wiring.py` — 파라미터(sft·eval 모델 + 명령 적합·입력 조합) · 2×2 갈래 표·시드 짝·자리표 · 조각 사슬·「공식 지시 출발 train 은 조각 사슬로만」·probe 판 고정 · 점검 짝 · 파일럿 셋 · 평가 덮음·관문·봉인 안 읽음 · 장비·이름·흐름 — 음성 대조 포함 |

## 12. v1 지시학습 분석 후속(사람 결정 D2-0662 — 계약 반영 2026-11-23 · contract-designer). 다음 배선 회차 SG-w 표 · 구현 회차 · GPU 어림

> 계약 정본: `docs/tools/respgen.md` §21(C 일반 몫 자기 생성 `selfgen`) · `docs/tools/mix.md` §36(S_C 받기 · B 거부 · `mix.general_profile`) · `docs/tools/sft.md` §37(파일럿 비교 점 · 스파이크 · 원천별 분포 격차 · 학습률 합 · C 응답 모델 대조 · 정정) · `docs/tools/eval.md` §37(원 출력 20) · `docs/tools/verdict.md` §13.6(보고). 이 회차는 문서·열린 결정만 — 레시피·config·도구 코드 불변.

### 12.1 구현 회차(조율자가 순서를 정함 — 담당 · 어림 실작업일)

| 회차 | 담당 | 내용 | 선행 · 시점 조건 | 어림 |
|---|---|---|---|---|
| **R-sg** | tool-builder respgen · test-engineer | `selfgen` 명령 · 새 타입 둘(`general_selfgen_jsonl`·`selfgen_report`) · `[compat] rewrite` 증거 | trainset G1 · **respgen `rewrite` run 실행 중 아님**(진행 중 재작성 전체 실행이 끝난 뒤 커밋) | 1 |
| **MX-sg** | tool-builder mix · test-engineer | 자기 생성 받기 · S_C 규칙 · B 거부 · `mix.general_profile`·`mix.self_gen` · (Q2-240 (가) 면) S_C 045 먼저 끔 | G1 · R-sg 타입 · G3(같은 회차 가능) | 0.8 |
| **S6 + tr-8** | tool-builder sft · test-engineer | C 응답 모델 대조 · `spike-1`(공용 엔진 tr-8) · `gap-2`·`gap_flag_ratio` · `sft.lr_sum` · sft `contract_version` 2 | 없음(sft 산출 없음 — 낡음 없음) | 0.75 |
| **cpt 몫** | tool-builder cpt | `cpt.spikes`(tr-8 사본) | tr-8 · **첫 진짜 cpt run 전 추천**(뒤면 실행 중 아닐 때 + `[compat]`) | 0.2 |
| **EV-n5** | tool-builder eval · test-engineer | 원 출력 20 logs·끝 화면(산출 바이트 불변 — `[compat] evaluate` 증거) | **eval 생성 채점 run 실행 중 아님** | 0.3 |
| **VD 몫** | (VD 회차 안) | verdict §13.6 | VD | VD 안 |
| **SG-w** | contract-designer → 조율자 · test-engineer | 아래 12.2 | R-sg · MX-sg · S6 · G-w(일반 원천 배선) · Q2-239·Q2-240 | 0.5 |

합 약 3.5 실작업일(VD 몫 제외). 임계 경로 위치: S_C 혼합(`sft_instruct_start`) 전에 R-sg·MX-sg·SG-w 가 끝나야 C 갈래 사슬이 자기 생성 일반 몫으로 돈다. S6 은 sft 첫 GPU run(점검 셋) 전에. B 갈래(S)는 자기 생성과 무관(MX-sg 의 B 거부만).

### 12.2 다음 배선 회차 SG-w 표(문안 — 지금 recipe.yaml·config 는 고치지 않음)

| 단계(run) | 도구 · 명령 | 입력 | 설정(config — 배선) | 산출 |
|---|---|---|---|---|
| `respgen_selfgen_<원천>`(원천당 하나 — Q2-240 (가) 면 oasst2·dolly·aya·magpie·045 다섯, (나) 면 045 하나) | respgen `selfgen` | `records` = `<원천>-general-sft@approved`(G-w 산출) · `model` = `model-ckpt.qwen3-4b-instruct@gate_passed` | `generator`·`generator_entry` ← `base_model.deploy_start` 가 null 이라 짝 표 칸(`rewrite` 의 `rewriter` 와 같은 키) · `deploy_start` · `pair` · `prohibited_models` · `sc_max_records` ← `sft.instruct_start.max_records` · `sc_general_ratio` ← `sft.mix.instruct_start_general_ratio` · `batch` ← `sft.respgen.batch` · `seed` ← `sft.instruct_start.seed` | `<원천 머리>-general-selfgen-qwen3-4b` · `<…>-selfgen-report-qwen3-4b` |
| `sft_instruct_start`(있는 단계 — 입력만 바꿈) | mix `sft-instruct-start` | `human` 의 일반 원천 다섯: trainset general 산출 → 위 자기 생성 산출 · 안전 둘은 trainset general 그대로(Q2-239 (가)) · 017 은 재작성 산출 그대로 | + `self_gen_buckets` ← **`sft.mix.instruct_start_self_gen_buckets: [general]`**(새 잎 — MX-sg 처분과 한 커밋 · cf1) · (Q2-240 (가)) `general_first` ← **`sft.mix.instruct_start_general_first: false`** · `general_source_caps` ← **`sft.mix.instruct_start_general_source_caps`**(영어 셋 0.08 · Magpie 0.5 · 017 0.10) | 그대로 |
| `sft_main`(있는 단계) | mix `sft` | 일반 원천은 trainset general 산출(자기 생성 넣지 않음 — 넣으면 `input_invalid`) | 그대로 | 그대로 |
| `sft_pre_full_r64` | sft `preflight` | `sft_pre_full` 과 같음 | `records_per_step` ← **`sft.training.pilot_alt.records_per_step`(64)** · 나머지 `sft_pre_full` 과 같음 · `gap_flag_ratio` ← **`sft.training.gap_flag_ratio`(1.3)** | `sft-preflight-full-r64-qwen3-4b` |
| `sft_b1_pilot5_alt` | sft `train` | `sft_b1_pilot5` 와 같음 + `preflight` = 위 점검 | `lr` ← **`sft.training.pilot_alt.lr`(1.0e-5)** · `records_per_step` ← `sft.training.pilot_alt.records_per_step` · 나머지 `sft_b1_pilot5` 와 같음(`records_share` ← `sft.alarm.pilot_share` · 같은 시드) | `sft-pilot5-b1-alt-qwen3-4b` · `…-trace-…` |
| `ev_sft_pilot5_alt`(run 둘) | eval `evaluate`(생성) | `ev_sft_pilot5` 와 같은 두 묶음 · `model_native` = 위 `final` | `ev_sft_pilot5` 와 같음 | `ev-pilot5-b1-alt-{tune,tune-pool}-qwen3-4b` |
| 점검 셋(`sft_pre_full`·`sft_pre_lora`·`sft_pre_c`) | (있는 단계) | 그대로 | + `gap_flag_ratio` ← `sft.training.gap_flag_ratio` | 그대로 |

- config 새 잎(배선 회차가 cf1 새 키 선언과 한 커밋): `sft.mix.instruct_start_self_gen_buckets` · (Q2-240 (가)) `sft.mix.instruct_start_general_first`·`sft.mix.instruct_start_general_source_caps` · `sft.training.pilot_alt.{lr, records_per_step}` · `sft.training.gap_flag_ratio`. 값 정본 = D2-0662(앞 셋)·Q2-240.
- 레시피 시험(test-engineer): S_C 의 `human` 에 일반 원천 trainset general 산출이 없음 · `sft_main` 에 자기 생성 산출이 없음 · 자기 생성 단계의 `model` = C 갈래 사슬의 `init` · 파일럿 비교 점의 점검이 64 점검 · 비교 점이 본 run 의 `pilot_*` 로 묶이지 않음.
- 흐름 `research` uses 에 새 단계 다섯(자기 생성 1~5 · 점검 1 · 파일럿 1 · 평가 1)을 더함.

### 12.3 GPU 어림(이 서버 A100 80GB ×2 — 정본은 표본 measure·점검 `plan.json`)

| 무엇 | 어림 | 근거 |
|---|---|---|
| 자기 생성 — 다섯 원천 × 3,000 = 1.5만 기록(Q2-240 (가)) | 약 3~6 GPU-시간(두 장 나눠 벽시계 약 1.5~3 시간) | respgen.md §21.11 ㉠(4B 재작성 표본 1,000 기록당 127~712 초 → 자기 생성은 응답이 길어 1,000 기록당 약 12~25 분 가정) |
| 자기 생성 — 045 하나 × 3,000(Q2-240 (나)) | 약 0.6~1.3 GPU-시간 | 같음 |
| 표본(원천마다 200) | 원천마다 약 5 분 | 같음 |
| 5% 파일럿 비교 점 — 점검 + 학습 + 생성 채점 둘 | 약 1~1.5 GPU-시간 | sft.md §37.3 · §4 「기반 출발 5% 파일럿」 줄 |
| S6·EV-n5·cpt 몫 | GPU 없음(CPU 시험) | — |

GPU 줄 합 약 +2~7.5 시간 — §4 합(약 10.8~14.6 일)에 비해 작음. 자기 생성은 응답 재작성과 같은 엔진·같은 장비라 재작성 전체 실행 뒤 바로 이어 돌릴 수 있음.

### 12.4 사람이 정할 것 → `docs/decisions/open.md` Q2-239 · Q2-240

| 번호 | 물음 | 추천 |
|---|---|---|
| Q2-239 | C 갈래 혼합의 안전 몫(30,000 의 3% = 900 건)도 출발 모델 자기 생성으로 바꿀까? | (가) 아니오 — 안전 응답은 원천 응답(사람 판정·검수 통과) 그대로 |
| Q2-240 | C 갈래 혼합의 일반 몫(안전 제외 약 2,100 건)을 어느 원천의 프롬프트로 채울까? 지금 규칙(045 먼저)이면 전부 045 | (가) C 갈래만 045 먼저를 끄고 영어 원천 셋은 하나에 0.08 상한 — 045·Magpie 각 약 33% · 영어 합 약 24% · 017 약 10%(망각 감시 벤치의 한국어 셋 : 영어 하나와 비슷한 비) |

- 조율자 확인 한 줄: D2-0661 의 N4 「양 계단 30% 한 점」은 D2-0662 ③ 의 반영 목록(보고 셋)에 없어 이 회차에 넣지 않았다 — 넣을지 조율자가 장부와 맞춰 정함.

## 13. 사람 결정 D2-0664 · D2-0671 · D2-0672 · D2-0673 반영(2026-11-24 — contract-designer · 레시피·설정·문서·레시피 시험만, 도구 코드 불변)

> 사람 결정 D2-0673(C 전체 SFT·같은 손실 표 — `docs/tools/sft.md` §39·`docs/tools/verdict.md` §13.7)도 이 절에. 정본: 닫힌 책 문답 = `docs/tools/mix.md` §38 + `docs/tools/cpt.md` §15.33 · 평가 지점·영어 조항·개발 기출 경보 299 = `docs/tools/cpt.md` §15.32 · C 학습률 다섯 점 = `docs/tools/sft.md` §38 · 505 최종 = `docs/tools/eval.md` §38. 이 절은 순서표·일정에 닿는 것만.

| 무엇 | 바뀐 것 | 순서표 자리 |
|---|---|---|
| 개발 기출 299(D2-0664) | 학습 산출 평가 묶음 여섯 → **다섯**(299 + 감시 넷) · 5% 파일럿 관문·학습률·바닥·2×2 비교·cpt 개발 기출 경보 = 299 · 505 는 최종 단계 `ev_final_pool`(B1 본 첫 시드 — C 는 학습률을 고른 뒤) | W12·W16 표의 「개발 기출 804」 → 299 · 「A0 지시 셋 개발 기출 804」는 끝난 측정(505 쪽은 기준점으로 남음) |
| C 학습률 다섯 점(D2-0671 ②) | `lr1`~`lr5`(1e-5·2e-5·5e-5·3e-6·1e-6) — C 사슬 아홉 단계에 run 둘씩 | W13 「탐침 3점」 → 5점 · GPU 어림 §4 의 C 줄 × 5/3(학습 약 3.8시간 · 채점 약 5시간 ㉠ — A100 한 장 합) |
| 초반 평가 지점(D2-0671 ④) | `cpt.training.checkpoints.eval_points_tokens` = 0.1·0.2·0.4·0.8·1.6·3.2억 (+5억 간격) | W9~W11 — 지점 둘 더(시범 run 하나 약 16GB 디스크 더) · 개발 기출 경보 가장 이른 자리 1.0B → 0.5B |
| 되새김 영어 조항(D2-0671 ③) | 시범 보고에서 MMLU-Pro(법 밖) 하락 > 5%p 면 0.05(영어 포함) | W12 시범 보고 → 사람(값 `cpt.replay_ratio`) |
| C 전체 SFT 갈래(D2-0673 ①) | `sft_pre_cf` → `sft_cf_seg1`~`3` ↔ `ev_cf_seg1`~`3` → `sft_cf_final` → `ev_sft_cf` · 관문 `cf_lr1`~`3` — 학습률 1e-6·3e-6·1e-5 · 두 장 FSDP2(학습률 셋을 차례로) | W13 옆 — 학습 셋 약 1.5~2.5시간 + 채점 약 3시간(어림 ㉠ — 정본 `sft_pre_cf` plan.json) · 「같은 학습 손실」 표 = verdict §13.7 |
| 닫힌 책 문답(D2-0671 ①·D2-0672) | 모든 원천의 사전학습 문답 = 원문과 다른 문서 · 학습 순서에서 자기 원문 뒤 — config `cpt.closed_book_qa: true`(읽는 run 없음) | **W5 앞에 구현 회차 MX-cb(mix 약 1일) · C-cb(cpt 약 0.5~1일) · 시험 0.5일 · 배선 0.1일** — 본 blend 를 그 전에 승인하면 배선 뒤 다시 돎(mix.md §38.6) |

- 낡음(㉠ `pmodel status --json` 전후 — 이 회차 커밋 보고): 끝난 a0·watch·trainblock·기준점 산출을 바꾸지 않음(레시피 run 불변) · 지운 run·새 run 은 모두 산출 없음 · 설정 값 변경(평가 지점·C 학습률)을 읽는 run 은 모두 산출 없음.
- 폐포: ① 새 measure(`mix.closed_book`·`cpt.closed_book_order`)는 보고만 — 게이트 없음 ② `ev_final_pool` 의 입력 = 승인된 505(생산자 `holdout_dev`)·B1 본 final(생산자 `sft_b1_main`) ③ 505 를 읽는 단계 ⊆ {생산자, 기준점 둘, 끝난 소수 예시·시트, `ev_final_pool`} — 레시피 시험 `test_d2_0664_*`.


---

## 14. Gemma-4-12B LoRA 탐색 배선(사람 결정 D2-0710 ① — 2026-11-27 · contract-designer · 레시피·설정·흐름·레시피 시험·문서만, 도구 코드 불변)

> 근거: D2-0689 ②③ · D2-0690(G1·G3 — 「Qwen 에서 이긴 설정」) · **D2-0710 ①**(탐색 = LoRA 로 이 서버, A100×8 은 이긴 경로만 full) · D2-0671 ②④(학습률 다섯 점 · 초반 지점) · D2-0563 ⑧(Gemma 사전학습 MFU 하한) · D2-0664(개발 기출 299). 수치의 정본은 각 산출의 measure·점검 `plan.json` — 아래 어림은 그 전의 셈.

### 14.1 단계(흐름 `research` uses 에 모두 더함 · 레시피 절 「Gemma-4-12B LoRA 탐색」)

| 갈래 | 단계(run) | 산출(끝 `-gemma-4-12b`) | 지금 |
|---|---|---|---|
| 자료 | `blend_pilot` 에 run `gemma-4-12b-base`(기반 판 토크나이저) | `blend-pilot-gemma-4-12b-base` | 돌릴 수 있음(CPU) |
| 망각 문항 | `forgetting_probe_gemma`(`base`·`it`) | `forgetting-probe-gemma-4-12b`·`-it` | 돌릴 수 있음(GPU 한 장) |
| 기반→CPT | `cpt_preflight_gemma_lora` → `cpt_pilot_lora_gemma`(`base`) | `cpt-preflight-lora-base-…` · `cpt-pilot-lora-base-{,trace-,points-,merged-}…` | 섞기·문항 승인 뒤 점검 |
| 지시→CPT | 같은 두 단계의 run `it` — **`enabled_by: experiments.gemma_lora.it_start`(false)** | `…-lora-it-…` | 꺼짐(§14.3 ①) |
| 기반→SFT(G1b 꼴) · 기반→CPT→SFT | `sft_pre_gemma_lora` → `sft_short_gemma_lora`(`b0`·`loracpt`) | `sft-short-b0-lora-…` · `sft-short-loracpt-lorasft-…` | 혼합 S 승인 대기 + §14.3 ②③ |
| 지시→SFT(G1 꼴 — LoRA) | `sft_pre_gemma_c` → `sft_gemma_c_seg1`~`3` ↔ `ev_gemma_c_seg1`~`3` → `sft_gemma_c_final`(lr1~lr5) | `sft-c-lr<n>-…`(Qwen C 와 같은 꼴) | 혼합 S_C 승인 대기 + §14.3 ② |
| 지시→CPT→SFT | `sft_short_gemma_cptit`(`cptit` — 스위치·학습률 `sft.gemma_lora.instruct_lineage_lr` null) | `sft-short-cptit-lora-…` | 꺼짐 |
| 측정 | `ev_gemma_cpt`(기반 = 보기 우도 · 지시 = 생성) · `ev_gemma_sft` · `ev_gemma_sft_c` — 묶음 다섯(개발 기출 299 + 감시 넷) | `ev-…-gemma-4-12b` | 앞 산출 대기 |

- 값: 일정·LoRA(r 256)·바닥·경보·학습률은 Qwen 시범 LoRA 갈래와 **같은 키**(`cpt.lora_arm`·`cpt.training`·`cpt.decay_floor`·`sft.lora_arm`·`sft.instruct_start`) — 레시피 시험 `test_recipe_gemma_lora_wiring.py` ② 가 짝 Qwen run 과 같음을 묶음. Gemma 만의 값 = `cpt.gemma_lora.seq_start_bos` · `experiments.gemma_lora.it_start`(사전학습·지시학습·평가 run 이 함께 읽는 스위치라 공용 `config/decision.yaml` — cpt.yaml 에 두면 FX1 「뒷단계 설정 파일은 그 단계와 후손만 움직임」을 어김 ㉠) · `sft.gemma_lora.instruct_lineage_lr`(cf1 선언 셋).
- 지점마다 측정: 사전학습 지점(초반 촘촘 — `cpt.training.checkpoints`)의 학습 중 probe 채점(보기 우도)이 measure `cpt.forgetting_watch`·`cpt.domain_watch` 로 남음. **지점의 생성 채점·지점마다 짧은 SFT 는 주석 초안**(레시피 절 「지점마다 측정」 — 까닭 §14.3 ④·⑤).

### 14.2 설계 범위 안의 결정(장부 기록 요청)

(가) 기반 출발은 **기반 판 토크나이저 섞기를 따로**(`gemma-4-12b-base` run — 입력·규칙은 지시 판 run 과 같음). 지시 판 섞기(445ddb5)는 tokenizer_line(`b51bee…` ≠ 기반 `a791…`)·BOS 접두(`[]` ≠ `[2]`)가 기반 init 과 달라 cpt 시작 전 검사 `edges.tokenizer_line`·`edges.bos_prefix` 에서 막힘 ㉠(두 checkpoint.json·blend.json). 본 섞기의 기반 판은 만들지 않음 — 이긴 경로가 기반이면 A100×8 회차에서.
(나) `cpt.gemma_lora.seq_start_bos` = **`doc_prefix` 잠정** — Gemma 섞기는 접두가 있어 null 이면 점검부터 `param_value_missing`(점검 ⑧ 이 재기 전에 값이 필요 — 계약의 순서 공백). 점검 ⑧ 추천이 `none` 이면 조율자가 고치고 점검을 다시(cpt.md §15.5). Qwen 키(`cpt.training.seq_start_bos`)와 따로 둔 까닭 = 값을 적으면 Qwen 학습 run 의 실행 열쇠가 바뀜.
(다) 지시 출발 사전학습과 그 하류는 **스위치(false)로 배선** — 주석이 아니라 살아 있는 run 이라 레시피 시험이 꼴을 지킴, 돌지는 않음.
(라) 지시→SFT 는 Qwen C 와 **같은 조각 사슬·같은 학습률 다섯 점**(공식 지시 출발 학습은 조각 사슬로만 — sft.md §8.1 ③). 경보 기준 = Gemma 지시 A0m 감시 넷(턴 끝 멈춤 판으로 다시 잰 산출 ㉠ `eval.determinism.turn_end_stop` 있음 — 승인 대기). 실행 순서는 lr5·lr4(1차 Gemma 최적 근처) 먼저.
(마) 지시→CPT→SFT 의 자료·방식 = 지시→SFT 사슬과 같음(S_C · `sft.instruct_start`) — CPT 효과만 견줌. 출발이 학습한 체크포인트라 공식 지시 출발이 아님 → `train` 하나(조각·probe·틀 출처 없음), 점검 = C 점검.
(바) Gemma 사전학습 run 에 MFU 하한 `mfu_min_required ← cpt.training.gemma_compare_mfu_min`(D2-0563 ⑧ — 「Gemma run 에만」 cpt.md §15.11). LoRA MFU 식 = (4 × 매개변수 + 6 × 어댑터) — 점검 ⑥.
(사) SFT 혼합은 Qwen 이름의 S·S_C 그대로(기록 글은 모델 무관 · sft 가 틀 출처 토크나이저로 다시 렌더 — 혼합의 토크나이저는 긴 응답 셈에만 씀).

### 14.3 도구가 Gemma 에서 못 하는 것(코드 회차 — 조율자가 순서)

| # | 막는 것 ㉠ | 영향 | 회차(담당) |
|---|---|---|---|
| ① | **지시 판 BOS**: 지시 토크나이저 후처리기에 BOS 가 없어 반입 `bos.prefix_ids = []`(채팅 틀만 `<bos>` 를 씀). BOS 없는 순전파가 무너짐 — 반입 손실 비율 지시 1.510(균등보다 높음) 대 기반 0.163(BOS 있음) | 지시 출발 사전학습 자료에 BOS 가 없음 · 점검 ①(첫 걸음 손실 = 같은 글의 init 손실)은 둘 다 무너진 값이라 못 잡음 | 반입 BOS 규칙(지시 판 = 채팅 틀 머리 BOS) — **봉인 도구 ckpt 예외라 사람 결정 Q2-241** · eval 이 틀 렌더에 접두를 겹쳐 붙이지 않는지 확인 · 지시 판 섞기 다시 |
| ② | **sft 틀 표**: `TPL_MARKS_V1` 에 Gemma-4 틀(sha256 `ae53464b…`)·턴 끝 `<turn|>` 줄 없음 | Gemma 지시학습 전부 `template.marked_known` | sft 판 올림 — 표시 틀 + 자리표 차분 확인(빈 생각 칸 `<|channel>thought\n<channel|>`) (tool-builder sft) |
| ③ | **기반·지시 병합 규칙 한 줄 다름**: 기반 514,668 줄 · 지시 514,667 줄(첫 다른 줄 413,344 — 기반에만 `partial`+`owner`) · 어휘·id 는 같음 · 검사 글 일곱 인코딩 같음 | 기반→SFT·기반→CPT→SFT 가 `edges.chat_source_vocab` ㉳ 에서 막힘 | sft 계약 질문(㉳ 를 「학습 자료 전부의 id 열이 두 토크나이저에서 같음」으로 넓힐지 · 출발 토크나이저로 토큰화하고 틀 글만 빌릴지) — 조율자 |
| ④ | eval `evaluate` 가 지점 묶음(checkpoint_series)을 받지 않음 | 지시 출발 지점의 바로 생성 채점 불가 | eval 판 올림(지점 묶음 + 지점 토큰) |
| ⑤ | 지점 토큰은 정수 — series.json `tokens_seen` 으로만 앎 | 지점마다 짧은 SFT(이긴 지점) | 배선 회차(산출 뒤 — 도구 변경 없음) |

- 확인한 것(막지 않음 ㉠): 구조 `gemma4_unified` 반입·관문 둘 다 통과(`gate_passed`) · LoRA 대상 이름(q·k·v·o·gate·up·down)이 정규식으로 골라짐 — 전체 주의 층 8개는 `v_proj` 가 없음(`attention_k_eq_v`) → 그 층은 여섯 대상, 어댑터 약 10.5억 매개변수(r 256 — 내 셈) · 턴 끝 멈춤은 eval 이 틀에서 찾음(`<turn|>` id 106 — A0m 산출 기록) · vLLM 0.28 이 Gemma 지시를 띄움(A0m 다섯 묶음 끝남) · 메모리: 12B bf16 약 24GB + 어댑터·옵티마이저 약 17GB + 활성값 — 80GB 한 장 안 어림, 정본은 점검 ⑥.

### 14.4 지금 돌릴 수 있는 것과 차례(모두 `pmodel run` — 막힘이 풀리는 대로)

1. `pmodel run blend_pilot --run gemma-4-12b-base --limit <표본>` → 전체 → `pmodel decide`(지시 판 run 의 승인과 함께).
2. `pmodel run forgetting_probe_gemma --run base`(표본 → 전체 → 승인) — 표본을 먼저 돌렸으면 레시피의 `forgetting-probe-gemma-4-12b@v1` 참조를 전체 판 번호로 한꺼번에 고침(시험이 같은지 봄). `--run it` 도 같게(C 사슬 재료).
3. **출발 전 점검**: `CUDA_VISIBLE_DEVICES=0 pmodel run cpt_preflight_gemma_lora --run base` → `pmodel decide`(점검표 · 학습 계획 · ⑧ 추천 — `none` 이면 §14.2 (나)).
4. 사람이 `cpt.decay_floor` 를 고른 뒤(Qwen 바닥 탐침) `CUDA_VISIBLE_DEVICES=0 pmodel run cpt_pilot_lora_gemma --run base`.
5. §14.3 ②③ 회차 뒤: `sft_pre_gemma_lora`·`sft_pre_gemma_c` → `sft_short_gemma_lora`·C 사슬 → `ev_gemma_*`.

### 14.5 시간 어림(내 셈 ㉠ — 정본은 점검 `plan.json`)

- 시범 섞기 Gemma = **679,972,900 토큰** ㉠(`output/mix/blend-pilot-gemma-4-12b` measure). LoRA 한 장 처리량 = MFU × 312 TFLOPS ÷ (4 × 119억 + 6 × 10.5억) → MFU 35% 약 2,000 · 25% 약 1,450 tok/s → **기반→CPT 한 벌 약 4~6일(한 장)** + 지점 채점 몫.
- 생성 채점 묶음 다섯 한 모델 ≈ **3.1시간**(A0m Gemma 실측 합 11,050초 ㉠) · C 사슬 학습률 한 점 ≈ 학습 약 3시간 + 지점 채점 약 8.7시간 + 끝 채점 3.1시간 ≈ 15시간(한 장) → 다섯 점 약 75 GPU-시간, 둘(lr5·lr4)이면 약 30.
- 기반 짧은 SFT 한 벌(S 의 10% × 2바퀴 ≈ 2,800만 토큰 ㉡ §4 가정) 약 4시간 · 망각 문항 Gemma 한 run 약 4~5시간(Qwen 4B 1.35~1.6시간 ㉠ × 크기) · 기반 섞기 약 15분(지시 판 run 836초 ㉠).
- 두 장 배치: 장 0 = 기반 CPT(4~6일), 장 1 = 문항·점검·C 사슬·짧은 SFT·평가 → **달력 약 5~7일**(SFT 코드 회차 ②③ 이 그 안에 끝나면). 사전학습 길이를 줄일지는 **Q2-242**.

### 14.6 폐포 · 낡음

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 | 새 게이트 없음(gates.toml 불변) |
| ② consumes ⊆ 생산자 checks | cpt `train` ← mix blend · `init` ← ckpt import · `probe` ← eval probe · sft `records` ← mix sft·sft-instruct-start · `init` ← ckpt·cpt `merged` · eval `model_native` ← cpt `merged`·sft `final`·`point` — 모두 Qwen 배선과 같은 타입 이음 |
| ③ 단계 그래프 | blend(기반 판) · probe → cpt 점검 → 사전학습 → (sft 점검 → 짧은 SFT · C 사슬) → eval. 끊긴 곳 = §14.3 ①~④ |
| 레시피 시험 | `test_recipe_gemma_lora_wiring.py` 8(음성 대조 넷 포함) · 섞기 시험 셋(`rw_mix`·`cpt_choice`·`tbw` — 시범 섞기 run 셋 · tbw 는 445ddb5 뒤 깨져 있던 것을 함께 고침) |
| 낡음 | `pmodel status --stage` 전후(`work/gemma-lora/status_*_{before,after}.json`): blend_pilot 의 기존 run 둘 상태 그대로 · 대조 단계 넷 그대로 · 새 단계는 모두 막힘·꺼짐 |

---

## 15. 주 모델 Gemma-4-12B 전환(사람 결정 D2-0716 ① — 2026-11-28 · contract-designer 회차 GP-w · 설정·레시피·흐름·레시피 시험·문서만, 도구 코드 불변)

> 근거: **D2-0716 ①**(주 모델 = Gemma-4-12B · 장비 = 이 서버 A100 80GB ×8 · full) · D2-0715(compute.gpus 8) · D2-0690(G1·G3·G4 — Gemma 는 지시 출발로 한정, G1 실패면 사전학습으로 가지 않음) · D2-0710 ①(「A100×8 은 이긴 경로만 full」 — 2장 전제는 D2-0724 로 대체, 그 LoRA 배선이 첫 실험 §15.0) · D2-0689 ②③ · D2-0127(full) · D2-0563 ③⑧(학습률 탐침 · Gemma MFU 하한) · D2-0579 [1][2]. 지시 판 BOS 고침(D2-0716 ② — Q2-241 (가))은 다른 회차(ckpt·mix·cpt·eval 계약)이고 이 절은 그 뒤를 전제로 배선만 한다. 수의 정본은 각 산출의 measure·점검 `plan.json` — 아래 어림은 그 전의 셈(㉠ 내 셈 · ㉡ 원문에서 읽음).

### 15.0 첫 실험(사람 결정 D2-0724 · D2-0725 — 목표 변경 반영) — 기반 → LoRA 사전학습 → LoRA SFT 가 it 그대로를 넘는가

> D2-0724: 첫 실험 = **gemma-4-12b(기반) → LoRA 추가 사전학습 → SFT** 대 **gemma-4-12b-it 그대로**(A0m — 505 에서 61.6% ㉡ D2-0687), 경찰 기출(개발 299·505) + **일반 벤치(감시 넷) 함께 보고**, 비교 조건에 「기반 → SFT 만」(b0). 장비 = 이 서버 A100 80GB ×8 만(D2-0723 ③). 성공하면 단계적 확장(그때 사람 결정) — 아래 §15.1~§15.8 의 full 경로 단계는 그 확장 후보로 배선만 해 둠.
> D2-0725: ③ **SFT 는 기출꼴 보정(D2-0723) 뒤** ① 1차 자리 `/home/dsm`(읽기 전용). D2-0727(1차 분석 `work/v1-cpt-curve/REPORT.md`) → **D2-0728**: 자료 = 기반 판 시범 섞기 **전부 약 6.8억 한 번 + 지점 평가** · SFT 후보 규칙 · 성공 기준 **상대** 10%/10% · 1차 실패 치밀 분석(V1-fail-evidence → V1-fail-design — 다음 설계 회차). **D2-0729**: 지점마다 개발 기출 생성 채점 필수(§15.0.3 ④). D2-0730 → D2-0731: 「8장 병렬」은 학습용 자료 생성 시간 단축이 사람 뜻 — 채점 장 배정은 조율자 추천으로(§15.0.3 0 · §15.0.6).

#### 15.0.1 실험 꼴과 비교표(D2-0728 — 같은 생성 채점·생각 끔·분모 전체 · 비교 대상 = it 그대로)

- **추가 사전학습 = 기반 판 시범 섞기 전부 한 번**(약 6.8억 — `blend_pilot` run gemma-4-12b-base · `cpt_pilot_lora_gemma` base · 8장 LoRA). 지점 = `cpt.training.checkpoints` 그대로 확인함 ㉠ — `eval_points_tokens` [0.1·0.2·0.4·0.8·1.6·3.2억] + `eval_every_tokens_after` 5억 간격 + 감쇠 시작·끝·병합 → 6.8억이면 **0.1·0.2·0.4·0.8·1.6·3.2억·5억·(감쇠 시작 약 5.4억)·끝** + 병합(`merged`). 레시피 시험 ⑨ 가 이 꼴을 묶음.
- **지점마다 잴 것(D2-0728 ① · D2-0729)**: ⓑ **개발 기출 299 생성 채점(few-shot — it 기준점과 같은 자릿수)** — 지점 묶음 생성 채점 단계 `ev_gemma_cpt_points`(레시피 주석 초안 — §15.0.3 ④ 회차 뒤 풂) · ⓐ 개발 기출 299 보기 우도 — 학습 중 probe(measure `cpt.domain_watch` — 이미 배선) · 감시 넷 보기 우도 — 학습 중 probe(`cpt.forgetting_watch` — 이미 배선)와 ⓑ 단계의 감시 넷 생성 채점 · **도메인 보류 PPL — 지금 아무 도구도 지점마다 재지 않음 ㉠**(cpt measures 에 보류 손실 없음 · eval.bpb 는 정답 이어쓰기 BPB) → §15.0.3 ④b.
- **SFT 후보 규칙**(설정 `cpt.gemma_lora.sft_candidate_rule` {exam_delta_pp_max 1.0 · domain_ppl_rel_max 0.02 · consecutive_doublings 2} — D2-0728 ①): 연속 두 배수 구간(예 0.8→1.6→3.2억)에서 **기출 |Δ| < 1%p(ⓑ 생성 점수 우선, ⓐ 보기 우도 보조 — 둘이 엇갈리면 ⓑ)** 이고 도메인 보류 PPL 상대 |Δ| < 2% 인 **첫 점**, 감시 넷이 성공 기준 하락 상한을 넘은 점은 뺌, 불확실하면 늦은 점도 유지. 고른 점의 토큰(series.json tokens_seen)을 `sft.gemma_lora.candidate_point_tokens` 에 적음(사람).
- **SFT 비교 세 갈래 + 기준**(D2-0728 ① — 같은 자료·학습률·걸음·시드, 기출꼴 보정(D2-0723) 뒤 · D2-0725 ③):

| 조건 | 산출 | 개발 기출 299 · 감시 넷 | 505(최종 비교) |
|---|---|---|---|
| it 그대로(기준) | A0m `a0-gen-tune.gemma-4-12b-it` · `a0-gen-watch-*.gemma-4-12b-it` | `a0m_gen_tune` · `a0m_gen_watch_*`(BOS 고침 뒤 재측정 — D2-0716 ②) | `a0m_gen_tune_pool` |
| 기반 → SFT(b0) | `sft_short_gemma_lora` b0 | `ev_gemma_sft` b0_* | `ev_final_pool_gemma` b0 |
| 후보 지점 → SFT(cand) | `sft_short_gemma_lora` cand(**주석 초안** — 점을 고른 뒤 풂) | `ev_gemma_sft` cand_*(같은 꼴로 더함) | `ev_final_pool_gemma` cand(같은 꼴로 더함) |
| 끝점 → SFT(loracpt) | `sft_short_gemma_lora` loracpt(병합 산출 출발) | `ev_gemma_sft` loracpt_* | `ev_final_pool_gemma` loracpt |
| (보조) 사전학습 곡선 | `cpt_pilot_lora_gemma` base points·merged | `ev_gemma_cpt_points`(지점 × 다섯 묶음 — 생성) · `ev_gemma_cpt` base_*(병합 — 보기 우도) | — |

- **성공 기준**(설정 `experiments.gemma_repro.success` — D2-0728 ② 상대): 개발 기출 **505(주)·299(같은 방향) ≥ it × 1.10**(505: 61.6% ㉡ → **≥ 67.8%**) · 감시 넷 **평균 ≥ it 평균 × 0.90** · 개별 묶음 낙폭과 같은 문항 짝지은 차의 95% 구간을 함께 보고. 성공이면 단계적 확장(그때 사람 결정 — D2-0724 ④).
- 505 는 「기준점과 최종 후보만」(eval.md §38.2 ①) — 세 run 은 실험 전에 정한 조건 전부라 고르기에 505 가 섞이지 않음(후보 지점은 299·감시 넷·PPL 로만 고름). 레시피 시험 `test_recipe_gemma_lora_wiring.py` ⑨·`test_recipe_sft_evw_wiring.py` ⑧(허용 목록에 이 단계 하나).

#### 15.0.2 대체되는 결정과 설정(이 실험 범위)

| 결정 | 이 실험에서 | 설정·레시피 |
|---|---|---|
| D2-0127 「전체 파라미터만」 | 대체 — LoRA | `base_model.training_method: full` 값 그대로(full 경로·Qwen 이 읽음) · 첫 실험 run 은 `cpt.lora_arm.training_method`·`sft.lora_arm.training_method`(lora — r 256·alpha 512·사전학습 정점 1e-4·SFT 2e-5·2바퀴·걸음 16 = 사람 사전 실험 R16-4 ㉡)를 읽음 — 주석에 D2-0724 ③ |
| D2-0690 「Gemma 는 지시 출발만」 | 대체 — 기반 출발이 주 실험 | `experiments.gemma_lora.it_start: false` 값 그대로(첫 실험은 기반 출발이라 무관 — 주석에 D2-0724 ③) |
| D2-0710 ① LoRA 탐색의 2장 전제 · cpt.md §15.31 (라)·sft.md (사) 「LoRA = 한 장」 | 대체 — 8장 | 레시피 단계 넷(`cpt_preflight_gemma_lora`·`cpt_pilot_lora_gemma`·`sft_pre_gemma_lora`·`sft_short_gemma_lora`)에 `num_gpus ← compute.gpus`(8). Qwen LoRA run 과 지시 출발 C 사슬·cptit 은 한 장 그대로 |
| (새) 첫 실험 값 | 사람 값 · 설정 | `experiments.gemma_repro.success`(0.10·0.10 — D2-0728 ②) · `cpt.gemma_lora.sft_candidate_rule`(1.0·0.02·2 — D2-0728 ①) · `sft.gemma_lora.candidate_point_tokens: null`(후보 고른 뒤) · ~~`sft.gemma_lora.records_share: 0.10`(지금 배선의 짧은 몫과 같은 값에서 출발 — 조율자 판단 거리 ⓑ, 추천 1.0)~~ → **1.0**(§16.3 — V1-fail-design) |
| ~~(그대로 막는 사람 값) 감쇠 바닥~~ → Gemma 전용 키 | 설계 범위(조율자 판단 ⓕ) | ~~`cpt.decay_floor: probe` — Qwen 바닥 탐침이 없어 값이 오지 않음 → 조율자 판단 거리 ⓕ(추천 hundredth)~~ → 기반 LoRA 사전학습은 `cpt.gemma_lora.decay_floor: hundredth` 를 읽음(공유 `cpt.decay_floor` 는 probe 그대로 — Qwen·full 경로) · 정점도 Gemma 전용 `cpt.gemma_lora.lr_peak`(탐침 뒤 사람 — §16.3) |

**LoRA × 8장 분할 학습이 함께 되나(계약·코드 확인 ㉠)**: 된다 — cpt `engines/fsdp.py` 는 분할 전에 어댑터를 달고(cpt.md §15.24 ④ — 모든 순위 같은 씨앗) LoRA final 을 모든 순위가 모아 씀, sft `engine.py` 도 같은 꼴(sft.md §6.2 ②④). 파라미터 검사(cpt `TrainParams._num_gpus_fits` — 한 걸음 64 시퀀스 ÷ 8 · sft 걸음 16 ÷ 8)와 짝 검사(`lora_pair_problem`)에 「LoRA 는 한 장」 규칙은 없음 — 「한 장」은 2장 서버에서의 조율자 선택이었음. CPU 시험 `test_cpu_lora_state_optimizer_weight_decay_zero[fsdp]`(cpt)·`test_lora_two_rank_sharded`(sft)가 있으나 **GPU 8장·Gemma 실측은 없음** → 출발 전 점검(⑥ 메모리·처리량·MFU)이 처음 잼. 위험: sft 걸음 16 을 8장에 나누면 장마다 기록 둘이라 통신이 커져 MFU 가 낮을 수 있음(sft.md §18 「작은 걸음의 처리량 위험」 ㉡ — LoRA 는 장을 나눠 run 여럿을 동시에 권함: 세 갈래 SFT 를 장을 나눠 동시에 돌리려면 장 수 키를 따로 두는 배선 한 줄이 더 필요 — 점검 MFU 를 보고 조율자가 고름) · Gemma 사전학습 run 의 MFU 하한 0.25(D2-0563 ⑧ — `mfu_min_required`)를 LoRA 8장이 못 넘으면 학습이 멈춤 → 그때 조율자가 장 수를 사람에게 올림.

#### 15.0.3 코드 회차(순서 = D2-0729 · 담당 · 어림 작업일) — §14.3 판정 포함

| 순서 | 회차 | 왜 · 무엇 | 담당 · 어림 |
|---|---|---|---|
| 0(④ 와 짝) | **spine — run 마다 GPU 한 장 배정**(조율자 추천 — D2-0730 은 D2-0731 로 격하됐으나 지점 채점 벽시계에 유효) | 지금 `pmodel run <단계> --jobs N`(spine.md §5.20 ④ · runner.py — ThreadPool + `compute.jobs_memory_floor_gb`)은 동시 실행만 하고 **장 배정이 없음** ㉠(executor 가 `os.environ` 그대로 넘김 — `CUDA_VISIBLE_DEVICES` 를 run 마다 정하지 않음) → 8 run 이 모두 0번 장에 몰림. 계약 초안: 설정 `compute.gpu_slots`(예 [0,1,…,7] — 기계 값이라 `pmodel.toml` 쪽이 더 맞으면 그쪽) · run 의 필요 장 수 = 파라미터 `num_gpus`(없으면 1) · 비어 있는 장을 그만큼 잡아 `CUDA_VISIBLE_DEVICES` 로 넘기고 끝나면 돌려줌 · 실행 기록에 장 번호(정체 밖 — run_key·content_id 불변) · 장이 모자라면 기다림 · `--jobs` 없이 한 run 이면 지금과 같음 | spine-builder + test-engineer · 약 1일 |
| ① | 지시 판 BOS(진행 중 — 다른 설계자) | 사전학습은 기반 판이라 안 막힘. SFT 틀 출처·기준(A0m) 정체가 바뀌므로 SFT·기준 재측정은 재반입 뒤 | 진행 중 |
| **④** | **eval 지점 묶음(checkpoint_series) 채점 — 재현 실험 앞 필수(D2-0729)** | evaluate 가 `cpt` 지점 묶음 + 지점 토큰을 받아 그 지점을 생성 채점(few-shot — 기반 모델이라 채팅 틀 없음) · run 단위 추천 = **한 지점 × 한 묶음**(지점 10 × 다섯 = 50 run — 8장에 고르게 나뉨; 「한 지점 × 다섯 묶음」은 적재가 적지만 묶음 크기 차이로 장이 놀고, 다섯을 한 run 에 넣으려면 suite 역할을 목록으로 바꾸는 계약이 더 듦) · 몇 개 예시 출처: 지금 기준점 few-shot 선례(`baseline_tune_fs`)는 505 에서 뽑음 — 505 는 최종 비교 묶음이라 **지점 고르기 프롬프트에는 다른 출처**(예: 학습 쪽 기출꼴 규칙판 문항) 추천 — eval 계약 회차가 정함 · vLLM 데이터 병렬·텐서 병렬은 보조(12B bf16 은 한 장에 들어가므로 자료 병렬이 기본) | contract-designer(eval.md) → tool-builder(eval) + test-engineer · 약 1.5일 |
| ④b | (새) **지점마다 도메인 보류 PPL** — 후보 규칙의 둘째 재료 | 지금 재는 도구 없음 ㉠. ④ 와 같은 회차로 eval 에 「보류 문서 손실(PPL·BPB) 채점」을 더하거나 cpt 의 지점 내보내기 때 보류 손실을 measure 로 남김 — 보류 자료(학습·근접 중복 점검을 거친 채널별 문서)의 출처는 그 계약이 정함 | ④ 와 같은 회차 · +0.5일 |
| ② | sft 채팅 틀 표에 Gemma-4 틀 | **필수**(b0·cand·loracpt 모두) | tool-builder(sft) + test-engineer · 약 1~1.5일 |
| ③ | 기반·지시 병합 규칙 한 줄(`edges.chat_source_vocab` ㉳) | **필수**(세 갈래 모두 기반 계보 + 지시 틀 출처) | contract-designer(sft.md) → tool-builder(sft) · ②와 같은 판 올림 추천 · 약 1일 |
| ⑤ | 지점 토큰(series.json) | 「후보 지점 → SFT」에 필요 — **도구 변경 없음**(레시피 주석 초안 run cand 를 풀고 `sft.gemma_lora.candidate_point_tokens` 를 적는 배선 회차) · 지점마다 짧은 SFT 는 선택 | 조율자·contract-designer · 0.1일 |
| ⑥ | LoRA × FSDP2 8장 Gemma 실측 없음 | 출발 전 점검이 잼(위) | 코드 회차 아님(점검 실패 때만) |

#### 15.0.4 실행 순서(모두 `pmodel run` — 조율자 몫)

1. (다른 회차) gemma-4-12b-it 재반입(BOS) → A0m 재측정(`a0m_gen_tune`·`a0m_gen_tune_pool`·`a0m_gen_watch_*` 의 `--run gemma-4-12b-it`).
2. 기반 반입·후보 관문(§15.5 의 1 — 등록부 문서 끝 표지·후보 용도로 `model_import --run gemma-4-12b` 다시 → `model_gate`).
3. 기반 판 시범 섞기 전체: `pmodel run blend_pilot --run gemma-4-12b-base`(표본 → 전체 → decide).
4. 망각 문항: `CUDA_VISIBLE_DEVICES=0 pmodel run forgetting_probe_gemma --run base`(표본 → 전체 → 승인; 표본을 먼저 돌렸으면 `@v1` 참조를 한꺼번에).
5. 출발 전 점검(8장): `pmodel run cpt_preflight_gemma_lora --run base` → decide(⑧ 추천이 none 이면 `cpt.gemma_lora.seq_start_bos` 고치고 다시) · ~~사람이 `cpt.decay_floor`(ⓕ)~~ 〔§16 — 바닥은 `cpt.gemma_lora.decay_floor` hundredth〕.
5a. 〔§16 — V1-fail-design〕 **Gemma LoRA 학습률 탐침**(8장 — 점 넷 차례로): `pmodel run cpt_lr_probe_gemma_lora --run base_lr1`·`base_lr2`·`base_lr3`·`base_lr4` → 승인 → `CUDA_VISIBLE_DEVICES=<n> pmodel run ev_gemma_lora_lr --run base_lr<k>_<묶음>`(스무 run — 장마다) → 사람이 `cpt.gemma_lora.lr_peak`.
6. LoRA 사전학습(8장 — 그동안 채점 없음, 지점 저장만): `pmodel run cpt_pilot_lora_gemma --run base` → `ev_gemma_cpt`(병합 — 보기 우도).
7. **지점 묶음 생성 채점**(④·0 회차 뒤 — 주석 초안 `ev_gemma_cpt_points` 를 풂): `pmodel run ev_gemma_cpt_points --jobs 8`(run 마다 한 장) → 비교표 곡선 → 사람이 후보 규칙으로 점을 고름 → `sft.gemma_lora.candidate_point_tokens`.
8. (②③ 회차·기출꼴 보정 뒤 S 고정 — D2-0725 ③) `pmodel run sft_pre_gemma_lora` → decide → `sft_short_gemma_lora --run b0`·`--run cand`(⑤ 배선 뒤)·`--run loracpt`.
9. 평가: `ev_gemma_sft`(b0_*·cand_*·loracpt_* — 묶음 다섯) · `ev_final_pool_gemma`(505) — `--jobs 8`.
10. 비교표(§15.0.1) — 판정은 `experiments.gemma_repro.success` 로 사람.

#### 15.0.5 시간 어림(8장 LoRA — 정본은 점검 `plan.json`)

- **LoRA 사전학습(6.8억) = 11.8~16.3시간 · 94~130 GPU·시간** ㉡ `work/v1-cpt-curve/REPORT.md` §3(§14.5 의 장당 1,450~2,000 tok/s × 8 근사 — 통신 손실 빼고, 실제는 더 길 수 있음) + 점검(걸음의 2%) 약 15~20분.
- SFT 한 벌: 몫 0.10(약 2,800만 토큰) 약 0.49~0.67시간 ㉡ 같은 §3 · 몫 1.0(S 전부 2바퀴 약 2.8억)이면 약 10배 ㉠ — 세 갈래면 ×3.
- **채점 벽시계(8장 병렬 — 조율자 추천, run 마다 한 장)** ㉠: 생성 채점 다섯 묶음 = 모델당 약 3.1 GPU·시간 ㉡ §14.5(A0m 실측 합). **지점 생성 채점** = 지점 10(출발·0.1·0.2·0.4·0.8·1.6·3.2·5억·끝·병합) × 3.1 ≈ **31 GPU·시간 + 적재 약 50번(몇 GPU·시간)** → 8장이면 **약 4~4.5시간**(한 장이면 약 1.4일). SFT 끝 산출 셋 × (다섯 묶음 + 505) ≈ 12~14 GPU·시간 → 8장 약 2시간.
- **추천: 지점 전부를 생성 채점**(「0.8억 이후만」이면 약 1.5시간 줄 뿐인데, 1차는 변화·망각 정점이 앞 구간에 있었음 — D2-0671 ④·분석 §4 ㉡; 사전학습 12~16시간 대비 작음). 감쇠 시작 지점은 빼도 됨(규칙이 보는 배수 지점이 아님).
- 그 밖: 기반 판 시범 섞기 약 15분 ㉡ · 망각 문항(기반) 약 4~5시간(한 장 — 섞기·반입과 동시) · 기반 반입 다시(CPU).
- 합: 막힘(①②③④·S)이 풀린 뒤 **달력 약 1.5~2일**(사전학습 0.5~0.7일 → 지점 채점 약 0.2일 → SFT 셋·평가 약 0.3일 · 몫 1.0 이면 +0.5~1일).

#### 15.0.6 생성 끝점을 이 서버 서빙으로 바꿀 때(D2-0731 — 학습용 자료 생성 시간 단축)

학습용 자료 생성의 끝점을 외부에서 이 서버 vLLM 서빙으로 옮기는 일은 레시피·설정 설계를 바꾸지 않는다(조율자가 `pmodel.toml [endpoints."<이름>"]` 의 url·동시성을 고침 — 생성 공통 §G5.2: 끝점 주소·동시성은 열쇠 밖). **바뀌지 않는 것**: 요청 열쇠(call_key)·실행 열쇠(run_key)·재생(같은 요청 열쇠는 장부의 응답을 다시 씀) — 등록부 이름(`base_model.models.<이름>`)과 요청 모양이 같으면 끝난 생성 산출은 낡지 않음. **확인할 것**: ① 서빙의 모델 이름(`/v1/models` 의 served_model 이름)이 끝점 선언의 `model` 과 같은지(다르면 요청이 실패하거나 다른 모델로 감) ② 등록부 `chat_template_kwargs`(생각 끄기 등)가 그 서빙의 채팅 틀에서 같은 뜻인지(같은 판 가중치·같은 틀) ③ 동시성은 끝점 쪽 `max_concurrency`(pmodel.toml — 열쇠 밖)로 올리고, 설정의 단계 동시성(`synth.generation.bulk.concurrency` 등 — 생성 도구는 cache_ignore 가 log_level 뿐이라 run params 에 들어 바꾸면 그 run 이 「낡음: 설정 변경」, D2-0503 선례 ㉠)은 끝난 run 이 있으면 그대로 둠 ④ 서빙 판(revision)이 등록부와 같은지 — 끝점으로는 검증 못 하므로 기록에 `revision_verified false` 그대로.

### 15.1 바뀐 설정 키(값의 정본 = config — 읽는 쪽)

| 키 | 옛 값 → 새 값 | 읽는 쪽 |
|---|---|---|
| `base_model.primary` | qwen3-4b-base → **gemma-4-12b** | 레시피 run 없음(학습 사슬은 이름으로 배선 — each_model 은 단계당 모델당 배선 하나라 사슬을 펼칠 수 없음). 옛 읽는 run `forgetting_probe` base 는 아래 replication 으로 |
| `base_model.replication` | [] → **[qwen3-4b-base]**(설계 범위 — Qwen 4B 회차를 돌릴지는 확장 때 사람 결정, D2-0724 ④) | `forgetting_probe` base run(each_model). 펼친 run 의 열쇠 = 등록부 항목 + name·use 라 목록 키를 바꿔도 끝난 Qwen 4B run 그대로 ㉠(status 전후 §15.4) |
| `base_model.instruct_pairs.gemma-4-12b` | (주석 제안) → **gemma-4-12b-it** | 읽는 도구 없음(Gemma 단계는 `model-ckpt.gemma-4-12b-it` 를 이름으로) |
| `base_model.deploy_start` | null → **gemma-4-12b-it** | 읽는 도구 없음 |
| `base_model.model_choice` | method 그대로(같은 답 — 개발 기출 최고 = Gemma-4-12B-it, D2-0687 ㉡ 장부) · `provisional` qwen3-8b-base → null · `instruct_candidates`·`base_candidates`·`reference_upper`·`measure_only` 값 그대로(뜻만 — Qwen = 비교 기준선·재현 후보) | instruct_candidates = A0 단계 여덟·forgetting_probe instruct · measure_only = a0m 단계 아홉·반입 셋(each_model) |
| `base_model.candidates` | + **gemma-4-12b** | fetch_models·model_import·model_gate(each_model) — 후보 관문이 8장 전체 학습 가능·라이선스를 판정 |
| `base_model.models.gemma-4-12b.tokenizer.doc_sep_token` | (없음) → **"<eos>"** | 같은 셋(등록부 항목 통째 = model 파라미터). 후보 용도에서 필수(ckpt declared_for_use). id 1 = 지금까지 기준점 용도로 eos 로 대신했던 값과 같음 ㉠ tokenizer-audit.json |
| `cpt.gemma_full.lr_peak` | 새 키 · **null**(사람 — Gemma 학습률 탐침 뒤) | `cpt_pilot_full_gemma`·`cpt_main_gemma` |
| `sft.gemma_full.instruct_lineage_lr` | 새 키 · **null**(사람 — G1 평가 뒤) | `sft_gemma_itcpt_full` |
| `cpt.gemma_lora.seq_start_bos`·`experiments.gemma_lora.it_start` | 값 그대로 — 주석만(full 경로도 읽음: 「Gemma 자료에 BOS 접두」·「지시 판 BOS 고침 끝남」은 사실 하나씩이라 키 하나씩) | LoRA·full 의 Gemma 사전학습·지시 출발 run |
| `base_model.training_method`·`eval.yaml baseline.matrix` | 값 그대로 — 주석만(D2-0716 ① 역할) | — |

**지시와 다르게 한 것(설계 범위)**: ⓐ `measure_only` 에서 gemma-4-12b-it 를 빼지 않음 — 빼면 끝난 a0m run(감시 넷 `a0-gen-watch-*.gemma-4-12b-it` — Gemma C·CF 사슬의 멈춤 기준 재료)이 레시피에서 사라짐 ㉠(사본에서 빼 보고 `pmodel status --stage a0m_gen_tune` 이 qwen3-5-9b run 하나만 보임을 확인), BOS 고침 뒤 기준점 재측정도 그 단계들로 함. ⓑ `forgetting_probe` 가 primary 를 펼치지 않게 함 — 그대로 두면 Gemma 기반 망각 문항이 `forgetting_probe_gemma` base 와 같은 것으로 한 번 더(약 4~5 GPU-시간 ㉡ §14.5) 생기고 LoRA·full 이 다른 판을 받을 수 있음. ⓒ 학습 단계는 Qwen 단계에 run 을 더하지 않고 **새 단계**로 — 미승인 입력 하나가 단계 전체 계획을 막아(spine plan_stage RefError) Qwen run 의 상태가 가려지므로(섞기만 run 을 더함 — 입력이 모두 승인된 꼴).

### 15.2 단계 영향 표(지금 참조 → 바뀐 뒤 · 다시 돌아야 하나)

| 단계(run) | 지금 참조 | 바뀐 뒤 | 다시 |
|---|---|---|---|
| `fetch_models`·`model_import` (gemma-4-12b) | 기준점 용도(baseline.matrix) | 후보 용도(candidates 와 합쳐짐) + 등록부 문서 끝 표지 | **예** — 낡음(반입 다시, 캐시에 있어 받지 않음) → 그 하류(토큰 셈·smoke·기반 판 섞기 run)는 새 반입 뒤 |
| `model_gate` (gemma-4-12b) | 없음 | 새 run(8장 전체 학습·라이선스) | **예** — 새로(후보 관문 재판정 — Qwen 셋도 D2-0715 로 낡음) |
| `forgetting_probe` base | each_model primary(= qwen3-4b-base) | each_model replication(= qwen3-4b-base) | 아니오 — 같은 run(상태 그대로) |
| `blend_main` | run qwen3-4b·gemma-4-12b | + run **gemma-4-12b-base**(기반 판 토크나이저 — blend_pilot 의 같은 run 꼴) | 새 run 만(CPU) · 기존 둘 그대로 |
| `blend_pilot`·`blend_main` 의 gemma-4-12b(지시 판) | 지시 판 토크나이저(BOS 없음) | 같은 배선 | **예** — BOS 회차의 재반입 뒤(그 회차 몫) |
| 망각 문항 `forgetting_probe_gemma` | (§14 — 아직 안 돎) | LoRA·full 공용 | 처음(지시 run 은 재반입 뒤) |
| 새 단계 21(아래 §15.3 — full 경로 20 + 505 비교 `ev_final_pool_gemma`) | — | Gemma full 경로(확장 후보) · 첫 실험 비교표 | 처음 |
| §14 LoRA 단계 넷(`cpt_preflight_gemma_lora`·`cpt_pilot_lora_gemma`·`sft_pre_gemma_lora`·`sft_short_gemma_lora`) | 한 장 · 몫 `sft.training.short_share` | **8장**(`num_gpus ← compute.gpus`) · 몫 `sft.gemma_lora.records_share` | 아직 안 돈 run(열쇠만 바뀜) |
| respgen 아홉 · `sft_main`·`sft_instruct_start`(S·S_C) | 짝 표 qwen3-4b-base 칸(Qwen3-4B 재작성) | 그대로 — Gemma 학습이 Qwen 이름의 S·S_C 를 받음(§14.2 (사)) | 아니오(Gemma 자기 재작성은 확장 때 다시 물음 — 조율자 판단 거리 ⓑ 알아 둘 점) |
| Qwen 4B 사슬(시범 2×2·B1·C·CF·평가) | qwen3-4b 이름 | 그대로(비교·재현 줄) | 아니오(돌릴지는 확장 때 사람 결정) |
| 기준점·측정(baseline.matrix·a0_*·a0m_*) | gemma-4-12b-it 측정 끝남 | 역할 주석만(주 모델의 짝 A0) | 지시 판은 BOS 고침 뒤 재측정(D2-0716 ②) |

### 15.3 새 단계 21(흐름 `research` uses 에 모두 더함 · 레시피 절 「Gemma-4-12B 주 모델 — full 경로」 — 첫 실험 뒤 단계적 확장 후보 20 + 첫 실험 505 비교 1)

| 갈래 | 단계(run) | 짝 Qwen(설정 읽기 거울) | 지금 |
|---|---|---|---|
| 점검 | `cpt_preflight_pilot_gemma` · `cpt_preflight_main_gemma`(base · it 스위치) | cpt_preflight_pilot · cpt_preflight_main | 섞기·문항 승인 대기 |
| 학습률 탐침 | `cpt_lr_probe_gemma`(base_lr1~3 · it_lr1~3 — 같은 세 점·5천만 토큰) → `ev_gemma_full_lr` | cpt_lr_probe | 본 점검 승인 대기 |
| G3 · G3b | `cpt_pilot_full_gemma`(it 스위치 · base) → `ev_gemma_full_cpt` | cpt_pilot_full_s2(일정만 첫 시드) | 정점 학습률·바닥(사람) 대기 |
| G4 | `cpt_main_gemma`(it 스위치 · base) → `ev_gemma_full_cpt` | cpt_main | 위와 같음 |
| G1 | `sft_pre_gemma_cf` → `sft_gemma_cf_seg1`~`3` ↔ `ev_gemma_cf_seg1`~`3` → `sft_gemma_cf_final`(lr1~3 — full_arm 세 점) → `ev_gemma_sft_cf` | Qwen CF 사슬(이름 사상만) | S_C 승인 + §15.6 ② 대기 |
| G3·G4 의 SFT | `sft_gemma_itcpt_full`(pilot · main — 둘 다 스위치 · 학습률 `sft.gemma_full.instruct_lineage_lr`) → `ev_gemma_full_sft` | sft_short_gemma_cptit(방식만 full · 8장) | 꺼짐 |
| 기반 출발 SFT | `sft_pre_gemma_full` → `sft_short_gemma_full`(b0 = G1b · fullcpt = 기반→시범 CPT→SFT) → `ev_gemma_full_sft` | sft_pre_full · sft_short_b0_full s1 · sft_short_fullcpt_fullsft(시드만 첫 시드) | §15.6 ②③ 대기 · 확장 때 |
| 첫 실험 505 비교(D2-0724) | `ev_final_pool_gemma`(b0 · loracpt — §14 LoRA 단계의 끝 산출) | ev_final_pool(최종 후보 꼴) | SFT 대기 |

- 장비: 전체 학습 run 은 모두 `num_gpus ← compute.gpus`(8 — FSDP2), 학습 방식 `base_model.training_method`(사전학습) · `sft.instruct_start.full_arm.training_method`(지시 출발 SFT) · `base_model.training_method`(기반 SFT). 평가는 장마다(`CUDA_VISIBLE_DEVICES=<n> pmodel run ev_… --run …`).
- 지시 출발 run 은 모두 `enabled_by: experiments.gemma_lora.it_start`(false) — BOS 회차·재반입·지시 판 섞기 다시가 끝나면 사람이 켬. 기반 출발 run 은 살아 있으나 첫 실험이 성공한 뒤 확장 때(D2-0724 ④)만 돌림.
- 기반 출발 본 사전학습 뒤 지시학습(B1 꼴 — 5% 시범 관문 셋)과 최종 평가(505·봉인 — 1회)는 배선하지 않음: 이긴 경로가 정해진 뒤 따로(봉인 열기는 사람 결정 하나 = 단계 하나).
- 레시피 시험 `test_recipe_gemma_full_wiring.py` 10(음성 대조 다섯 묶음): ① 도구 파라미터 모델·명령 적합·사람 값 셋만 빔 · 전체 8장 ② 짝 Qwen run 과 설정 읽기 같음(허용 차이 칸만) · G1 = Qwen CF 이름 사상 ③ 섞기 토크나이저 = init 모델 · 시범/본 자료 · 기반 판 섞기 run 이 지시 판 run 과 토크나이저·이름만 다름 ④ 지시 출발과 하류만 스위치 ⑤ 망각 문항 = forgetting_probe_gemma @v1 ⑥ 점검 짝 ⑦ 평가 묶음 다섯·생성/우도 ⑧ 이름·MFU 하한·흐름·산출 이름 유일 ⑨ 설정(주 모델·짝·배포 출발·후보·문서 끝 표지·Qwen 4B 망각 문항 run·measure_only).

### 15.4 낡음 실측(`pmodel status --json --stage` 단계마다 — 전 = 이 저장소 HEAD, 후 = 같은 HEAD 사본에 이 회차 편집을 얹은 뿌리)

전후 JSON = `work/gemma-primary/status_GP-w_before.json`(258 단계 — 순차 8,058초 ㉠) · `status_GP-w_after.json`(279 단계 — 사본 뿌리·일꾼 8 · 목표 변경 뒤 바뀐 단계 아홉은 다시 재서 덮음). 대조 스크립트 `work/gemma-primary/tmp/GP-w/compare.py`. 결과 ㉠:

| 단계 | 전 → 후 | 까닭 |
|---|---|---|
| `model_import` gemma-4-12b | 끝남(호환) → **낡음** | 기대대로 — 후보 목록에 들어 용도 baseline → candidate · 등록부 문서 끝 표지(펼친 run 의 model 파라미터). 다시 돌면 그 반입을 받는 run(token_census·model_smoke_*·기반 판 섞기 둘·forgetting_probe_gemma base)이 그 뒤 낡음 — 지금은 반입 산출이 옛 판이라 status 에 안 보임 |
| `model_gate` gemma-4-12b | (없음) → 실행 가능 | 새 run(후보 관문) |
| `blend_main` gemma-4-12b-base | (없음) → 실행 가능 | 새 run(기존 qwen3-4b·gemma-4-12b 는 끝남 그대로) |
| `forgetting_probe` qwen3-4b-base | 낡음(코드 판 변경) → 같음 | 목록 키를 primary → replication 으로 바꿔도 같은 run(열쇠 밖) |
| §14 LoRA 단계 넷(8장으로) | 막힘 → 막힘 | 아직 안 돈 run — 열쇠만 바뀜 |
| 새 단계 21 | — | 막힘 20(입력 미승인) · 꺼짐 1(`sft_gemma_itcpt_full` — 스위치) |
| 기존 단계 258 가운데 위 셋 밖 255 | 같음 | — (`prereg`·`prereg_oc` 는 전 스냅숏 끝에서 남의 커밋 뒤 `uv run` 재동기화 실패로 오류 — `--no-sync` 로 다시 보니 꺼짐 그대로) |

- 마지막 편집(D2-0728 설정 키 셋 — 읽는 run 없음 · 레시피 주석 초안 둘)은 정체에 들지 않음 — 주 저장소에서 `blend_main`·`blend_pilot`·`sft_main`·`cpt_pilot_lora_gemma` 를 다시 재 위 표와 같음 ㉠(섞기 run 은 설정 덩이를 통째 보지만 cache_ignore).
- 스냅숏 사이 남의 커밋 8개(D2-0717~0725 — 장부·ckpt 계약·에이전트 설정·README)는 recipes·config·도구 src·tool.toml 을 건드리지 않음(도구 쪽은 README 둘뿐) ㉠(`git diff --stat 40c8620 HEAD`) — 상태 차이에 들지 않음.

### 15.5 실행 순서(모두 `pmodel run` — 막힘이 풀리는 대로 · 조율자 몫)

0. **(다른 회차 — 진행 중)** 지시 판 BOS 고침: `gemma-4-12b-it` 재반입 → 지시 판 섞기 다시(`blend_pilot`·`blend_main` 의 `--run gemma-4-12b`) → 기준점 재측정(`a0m_*` 의 `--run gemma-4-12b-it`).
1. 기반 반입·후보 관문: (config.local `base_model.fetch_enabled: true`) `pmodel run fetch_models --run gemma-4-12b` → decide → `pmodel run model_import --run gemma-4-12b` → `pmodel run model_gate`(Qwen 셋 + Gemma — 8장 기준 재판정, D2-0716 처분 「한 번만」) → decide. **기반 판 섞기보다 먼저**(섞기가 받는 `model-tokenizer.gemma-4-12b` 가 다시 만들어지므로).
2. 망각 문항: `pmodel run forgetting_probe_gemma --run it`(0 뒤) · `--run base`(1 뒤) — 표본을 먼저 돌렸으면 `@v1` 참조를 전체 판 번호로 한꺼번에(시험이 같은지 봄).
3. **G1**(§15.6 ② 코드 회차·S_C 승인 뒤): `pmodel run sft_pre_gemma_cf` → decide → `sft_gemma_cf_seg1` → `ev_gemma_cf_seg1` → … → `sft_gemma_cf_final` → `ev_gemma_sft_cf` → 사람: G1 통과(Gemma-it 그대로보다 유의하게 높음 — D2-0690) · 이긴 학습률을 `sft.gemma_full.instruct_lineage_lr` 에.
4. 사람이 `experiments.gemma_lora.it_start: true`(0 끝) → `pmodel run cpt_preflight_main_gemma --run it` → decide → `cpt_lr_probe_gemma --run it_lr1`·`it_lr2`·`it_lr3` → `ev_gemma_full_lr` → 사람: `cpt.gemma_full.lr_peak` · `cpt.decay_floor`(확장 때 사람).
5. **G3**: `cpt_preflight_pilot_gemma --run it` → decide → `cpt_pilot_full_gemma --run it` → `ev_gemma_full_cpt`(pilot_it_*) → `sft_gemma_itcpt_full --run pilot` → `ev_gemma_full_sft`(itcpt_pilot_*) → 사람: G3(G1 보다 높고 일반 능력 하락 5%p 안).
6. **G4**: `cpt_main_gemma --run it` → `ev_gemma_full_cpt`(main_it_*) → `sft_gemma_itcpt_full --run main` → `ev_gemma_full_sft`(itcpt_main_*) → 최종 평가 배선(봉인 — 별도 회차).
- 기반 출발 full(확장 때 — 첫 실험은 §15.0 의 LoRA): 2 의 base 뒤 `blend_pilot --run gemma-4-12b-base`·`blend_main --run gemma-4-12b-base` → 점검·탐침·시범 base run → `sft_pre_gemma_full`·`sft_short_gemma_full`(§15.6 ③ 뒤).

### 15.6 Gemma 전용 막힘(§14.3)이 full 경로에도 해당하나 · 코드 회차

| # | 막는 것(§14.3) | full 경로(G1 · G3 · G4) | 회차(담당 · 순서 추천 · 어림 작업일) |
|---|---|---|---|
| ① | 지시 판 BOS(반입 `prefix_ids []` — 지시 판 섞기에 BOS 없음) | **해당** — G3·G4 지시 출발 사전학습이 지시 판 섞기를 씀. G1 은 채팅 틀이 BOS 를 붙여 학습 자체는 안 막히나 재반입이 지시 체크포인트 정체를 바꾸므로 G1·망각 문항(it)은 재반입 뒤에 돌림 | **진행 중**(다른 설계자 — ckpt 예외 2 · mix · cpt · eval 계약 → 구현) |
| ② | sft 채팅 틀 표 `TPL_MARKS_V1` 에 Gemma-4 틀 없음(`template.marked_known`) | **해당** — Gemma 지시학습 전부(G1 · G3·G4 의 SFT · 기반 SFT) | tool-builder(sft 판 올림 — 표시 틀 + 자리표 차분 · 턴 끝 `<turn|>` · 빈 생각 칸) + test-engineer · **첫째**(G1 의 임계 경로) · 약 1~1.5일 |
| ③ | 기반·지시 병합 규칙 한 줄 다름(`edges.chat_source_vocab` ㉳) | **기반 출발 SFT 만**(sft_pre_gemma_full·sft_short_gemma_full) — G1·G3·G4(지시 계보)는 해당 없음 | 계약 질문(contract-designer — sft.md) → tool-builder(sft) · 첫 실험(기반 출발 LoRA SFT)에 **필수** — §15.0.3 · 약 1일 |
| ④ | eval 이 지점 묶음(checkpoint_series)을 받지 않음 | **해당 없음**(이 배선은 끝 산출만 잼 — 지점의 보기 우도는 학습 중 probe 가 measure 로 남김). 지시 출발 지점의 생성 채점 곡선이 필요하면 해당 | tool-builder(eval 판 올림) · 필요할 때만 · 약 1일 |
| ⑤ | 지점 토큰은 series.json 으로만 앎 | 해당 없음(지점마다 짧은 SFT 를 하지 않음) | 배선 회차(산출 뒤 — 도구 변경 없음) |
| ⑥ | (새 — 확인 안 됨) cpt·sft 전체 학습 FSDP2 8장이 `gemma4_unified`(시각·음성 탑이 붙은 합성 구조 · 어휘 262,144 · 묶인 임베딩)에서 돈 적 없음 | 해당 — 메모리(약 119억 × 16바이트 ÷ 8 ≈ 장당 24GB + 활성값·로짓 ㉠)·처리량·탑 처리·MFU 하한 0.25(D2-0563 ⑧)를 출발 전 점검(⑥ 메모리·처리량 실측)이 잼 | 코드 회차 아님 — 점검이 실패하면 그때 tool-builder(cpt·sft) |

### 15.7 시간 어림(A100 80GB ×8 · full — 내 셈 ㉠, 정본은 점검 `plan.json`)

- 식(§14.5 를 8장·full 로): 처리량 = MFU × 312 TFLOPS × 8 ÷ (6 × 119억 ㉡ §14.5) → MFU 35% 약 **12,200** · 25% 약 **8,700** tok/s.
- 학습률 탐침 한 점(5천만 토큰 ㉡ `cpt.training.lr_probe_tokens`) ≈ 1.1~1.6시간 → 지시 출발 셋 ≈ 3.4~4.8시간(+ 점마다 생성 채점 다섯 약 3.1 GPU-시간 ㉡ §14.5 — 장마다 나눠 돌림).
- **G3** 시범(지시 판 시범 섞기 **679,972,900** 토큰 ㉠ `output/mix/blend-pilot-gemma-4-12b` measure — BOS 고침 뒤 다시 만들면 거의 같음) ≈ **15~22시간** + 점검(걸음의 2% ㉡ `cpt.training.preflight.share`) 약 0.3~0.4시간 + SFT·평가 → 달력 약 1일(D2-0690 「1~1.5일」과 맞음).
- **G4** 본(지시 판 본 섞기 **2,714,083,386** 토큰 ㉠ `output/mix/blend-main-gemma-4-12b` measure) ≈ **62~86시간(2.6~3.6일)** + 점검 약 1.2~1.7시간 + SFT·평가 → 달력 약 3~4일.
- **G1**(학습률 세 점): 평가가 대부분 — 한 점 ≈ 지점 채점 약 8.7 + 끝 채점 3.1 GPU-시간 ㉡ §14.5 → 세 점 약 35 GPU-시간(8장에 나누면 약 4~5시간) + 학습(S_C 상한 30,000 기록 ㉡ `sft.instruct_start.max_records` · 1바퀴 — 8장 full 이면 점마다 1시간 안 어림) → 달력 약 0.5일.
- 그 밖: 망각 문항 Gemma 두 run 각 약 4~5시간(한 장씩 동시에 ㉡ §14.5) · 지시 판 기준점 재측정 약 3.1시간 · 기반 반입 다시(CPU) · 기반 판 섞기 약 15분(시범 ㉡ §14.5 · 본은 그 약 4배 어림).
- 합: 막힘이 다 풀린 뒤 **G1 → 탐침 → G3 → G4 ≈ 달력 5~6일**(확장 때의 어림 — 첫 실험은 §15.0.5).

### 15.8 폐포 · 영향

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 | 새 게이트 없음(gates.toml 불변) |
| ② consumes ⊆ 생산자 checks | cpt `train` ← mix blend · `init` ← ckpt import · `probe` ← eval probe · `preflight` ← cpt preflight · sft `records` ← mix sft·sft-instruct-start · `init` ← ckpt·cpt `merged` · eval `model_native` ← cpt `final`·`merged`·sft `final`·`point` — 모두 Qwen 전체 학습 배선과 같은 타입 이음(새 타입·새 검사 없음) |
| ③ 단계 그래프 | 반입(후보) · 섞기(기반·지시 판) · 망각 문항 → 점검 → 탐침 → 시범·본 사전학습 → (지시 SFT · 기반 SFT) → 평가. 끊긴 곳 = §15.6 ①②(③ 은 기반 출발만) |
| 레시피 시험 | `test_recipe_gemma_full_wiring.py` 10 · `test_recipe_gemma_lora_wiring.py` 8 → 10(첫 실험 단계 넷 = 8장 · C 사슬 = 한 장 · ⑨ 505 비교표 둘 — 음성 대조 포함) · `test_recipe_sft_evw_wiring.py` ⑧ 505 읽는 자리에 `ev_final_pool_gemma` · Qwen 4B 줄을 primary 로 가정하던 셋(`cpt_wiring`·`rw_mix`·`sft_evw`)은 `base_model.replication` 첫 이름(옛 primary)으로 · 섞기 run 수 가정 둘(`cpt_choice`·`rw_mix` — 본 섞기에도 기반 판 run) · cf1 선언(새 키 셋·바뀐 값 replication·읽는 잎 둘) |
| 영향 문서(이 회차는 안 고침) | `docs/tools/respgen.md` §18 ③ 「짝 표 칸의 기반 이름 = 주 모델」 — 지금은 옛 주 모델(Qwen 4B 줄)의 칸(Gemma 자기 재작성을 정한 뒤 문구) · `docs/design/two-lines-post-training.md` §1.5(모델 후보 — 주 모델이 정해짐) · `docs/design/agent-team-handoff.md` §6(상태 스냅숏) |

---

## 16. 1차 실패 → 이번 실험의 방어(사람 결정 D2-0728 ③ · 조율자 기록 D2-0732 — 2026-11-28 · contract-designer 회차 V1-fail-design · 설정·레시피·흐름·레시피 시험·문서만, 도구 코드 불변)

> 근거: `work/v1-failure/REPORT.md`(실패 28건 §1 · 성공 사례 대조 §2 · **위험 순위 10** §3 — data-engineer V1-fail-evidence) · `work/v1-cpt-curve/REPORT.md` §3 · D2-0724~0743 · 사람 사전 실험 표 `docs/research/2026-11-21_user-pilot-qwen3-4b-lora.md`. 대상 = §15.0 첫 실험(기반 gemma-4-12b → LoRA 사전학습 6.8억 → LoRA SFT 대 gemma-4-12b-it 그대로). 장치 이름은 계약(`docs/tools/{cpt,sft,eval,mix,ckpt}.md`)·설정 키 그대로. 수치 ㉠ 내가 잰 것 · ㉡ 원문에서 읽은 것.

### 16.1 위험 10 × 대응 장치(있음 = 지금 계약·설정에 있음 · 더함 = 이 회차 · 회차 = 계약 질문·코드 회차 — §16.4)

| # | 위험(REPORT §3 · 실패 번호) | 출발 전 점검 | 학습 중 경보 | 설계 값 | 판정 |
|---|---|---|---|---|---|
| 1 | Gemma 학습률 과대(02) | **새 단계 `cpt_lr_probe_gemma_lora`**(cpt `train` · `warmup_stable` 5천만 토큰 · 점 넷 1e-5·2e-5·5e-5·1e-4) → **`ev_gemma_lora_lr`**(개발 기출 299·감시 넷 보기 우도) + 탐침 trace 의 걸음별 `loss`·`grad_norm`·`clipped` · 점검 ①②(첫 걸음 손실·일정) | `cpt.training.forgetting_alarm`(1억 넘는 지점부터 2%p·구간) · `cpt.training.domain_alarm` · trace `grad_norm`·`clipped` | **`cpt.gemma_lora.lr_peak`**(Gemma 전용 — null, 탐침 뒤 사람) · wsd 한 번(재가열 금지 `params.no_rewarm`) | **더함** · 이른 급등 멈춤은 회차(C2 — 선택) |
| 2 | SFT 틀·자료·갱신량(15·16) | `sft_pre_gemma_lora`(sft 점검) · `template.marked_known`(Gemma 틀) · `edges.chat_source_vocab` ㉳ · 응답만 손실(sft §4.3) · `checkpoint.eos_preserved` | sft trace(걸음 손실·기울기) · 출처별 손실·갱신량 기록(D2-0662 계약) | 세 갈래 b0·cand·loracpt **같은 설정 읽기**(S·2e-5·2바퀴·걸음 16·시드) · **`sft.gemma_lora.records_share` 1.0** | 있음 + 회차 ②③(§15.0.3 — 필수) |
| 3 | BOS·토크나이저(04·05) | 반입 관문(구조·왕복·기준 손실 — 지시 0.675 ㉡ D2-0741, 기반 0.163 ㉡ §14.3) · `edges.tokenizer_line`·`edges.bos_prefix` · 점검 ①(첫 걸음 = 기반 같은 글 손실) · ⑧(시퀀스 첫 BOS 측정) | 첫 걸음 손실(trace) | `cpt.gemma_lora.seq_start_bos: doc_prefix`(⑧ 뒤 확정) · 반입 참조 `@gate_passed` · 섞기 토크나이저 = init(레시피 시험 ③) | 있음(재반입 끝 · 기준점 A0m 재측정 여섯 끝 — D2-0756) |
| 4 | 조기 망각을 손실이 가림(12·14) | 점검 ⑤a(지점 꼴)·⑤b(학습 중 채점 = eval 채점 — 〔2026-11-28 PT5-fix〕 **두 겹**: eval 자료형(fp32) 완전 일치 한 번 + 학습 경로(bf16 · 머리 fp32) 건전성 — cpt.md §15.38 · §16.7) | 지점마다 measure `cpt.forgetting_watch`·`cpt.domain_watch`(0.1억부터 — 0 지점 포함) · 두 경보 | 지점 = `cpt.training.checkpoints`(0.1·0.2·0.4·0.8·1.6·3.2억·5억·감쇠 시작·끝·병합) · 후보 규칙 `cpt.gemma_lora.sft_candidate_rule` · 성공 `experiments.gemma_repro.success` | 있음 + 회차 ④(지점 생성 채점)·④b(보류 PPL) · **⑤b 두 겹 구현(PT5-fix — 점검 전 필수)** |
| 5 | 평가 조건 불일치(13·24) | 생성 설정 한 곳 `eval.generation.{scoring, engine, thinking}`(생각 끔) · 계약 상수 상한 2,048·`extract-2`·턴 끝 멈춤 = 틀(eval §40) · **새 레시피 시험** — 기준 it(A0m)와 후보가 같은 잎 | measures `eval.generation.by_task.<과제>.extract_fail_rate`·`truncated_rate` · 5% 넘으면 원 출력 20 개(`RAW20_FLAG_V1`) | A0m 은 `batch_invariant` best_effort 만 다름(지원 모델은 켬 — bundle 로 확인) · 재반입 it 로 A0m 다시 — 끝(D2-0756 — 여섯 모두 옛 판 값과 같음) | 있음 + 시험 더함 |
| 6 | 8장 저장·재개(17~20) | 점검 ④(저장한 상태에서 **새 프로세스로** 재개 → 같은 손실 · 8장 허용 §13.5) · ⑥(메모리·디스크·MFU) · `env.disk_free` | trace `step_seconds`·`save_seconds` · 재개 상태 `cpt.training.resume_every_tokens` 1억마다(최근 둘) · `mfu_min_required` 0.25 | 남은 시간 = 걸음 시간 중앙값(`logs/plan_device_time.json` — 1차 누적÷구간 오산 막음) | 부분 — 죽이고 잇기는 코드·CPU 시험만(8장 Gemma 실측 없음) → 운영 연습 + 회차 C1 |
| 7 | 배합·반복·되새김(07~11) | blend 승인(점검표 `mix.adequacy.sources{unique_tokens, epochs, pass_tokens}`·`repeats`·`forgetting_risk`) · 점검 ③(실현 몫 = blend · 앞 1% 창) · 점검 보고가 점검표를 옮겨 적음 | `edges.anneal_phase` · measure `cpt.phases` | `cpt.epochs_max`(첨부 0·판례 2) · 되새김 0(D2-0603 — `mix.shares.replay {0, 0}` 로 명시) · 6.8억 한 바퀴 | 있음 · 원천별 「제외」 토큰 표는 회차 C4(선택) |
| 8 | softcap 누락 회귀(01) | 점검 ①(융합 대 일반 손실 상대 2e-3 · 기반 손실과 같음) · 단위 시험(소프트캡 뺀 사본 → 잡힘) | 첫 걸음 손실 | `cpt.training.memory.fused_loss: true` — 점검·탐침·학습이 같은 잎(새 시험 ③) | 있음(켜짐 확인) |
| 9 | 공유 K/V 층·LoRA 대상(06) | `params.lora_fit` · measure `cpt.lora{target_layers, trainable_params}` — 기대 **328 층 · 1,049,100,288**(㉠ 기반 config.json: 미끄럼 40층 × 7 + 전체 주의 8층 × 6(v_proj 없음) · r 256) · 점검 ⑨(병합 동일성) | — | 대상 = 이름 규칙(디코더 층만 · 시각·음성 탑 뺌 — `pmodel_train/lora.py`) · `v_proj` 강제 없음 | 있음 · 기대값 자동 대조는 회차 C3(선택) |
| 10 | 지점 예산·일정·키 배선(03·18·19) | 점검 ②(걸음별 학습률 = 식) · `plan.json`(T·예열·감쇠 시작·지점·병합 지점) · 레시피 시험 ⑨(지점 꼴) | series.json `tokens_seen` · `cpt.phases` | **Gemma 전용 정점·바닥 키**(`cpt.gemma_lora.lr_peak`·`decay_floor`) · 공유 키 불변을 시험이 묶음(새 시험 ②) | **더함** |

### 16.2 항목별

1. **학습률 과대.** 1차 Gemma 지시판 LoRA 2e-4 는 MMLU-Pro 6.49%·추출 실패 1,360 건으로 무너졌고 2e-5 는 56.43% 였다 ㉡(REPORT §1-02). 공유 1e-4 는 Qwen3-4B·배치 16(시퀀스 길이 모름)에서 고른 값이라 Gemma 12B·걸음 524,288 토큰으로 옮겨 쓸 근거가 없다. 그래서 정점을 **Gemma 전용 키 `cpt.gemma_lora.lr_peak`(null)** 로 떼고, 점검 승인 바로 뒤에 **탐침 네 점**을 둔다. 점검 안에 넣지 않은 까닭: 점검은 정점 하나(`cpt.training.preflight.lr_peak`)로 1/50 걸음만 돌고 가중치를 내지 않아 점마다 보기 우도를 잴 수 없다(cpt.md §15.9 첫 단락). 계약의 탐침 꼴(§15.10 — `train`·`warmup_stable`·감쇠 없음)이 LoRA 를 받고(§15.24 ②), 승인 점검을 그대로 쓴다(일정 칸은 대조 밖) — **계약 질문 없이 배선만**. 넷째 점 1e-4 는 지시서의 셋 밖이지만 REPORT 10줄 ④ 「공유 1e-4 는 실측을 거쳐 채택」을 따랐다(사람 성공 값이 Gemma 에서 무너지는지 직접 봄). 고르는 일은 사람(§15.10) — 고르는 규칙 추천은 질문 ⓖ.
2. **SFT 틀·자료·갱신량.** 세 갈래가 같은 S·학습률·걸음·시드를 읽는지 새 시험 ⑤ 가 묶고, 몫을 1.0 으로 올려 사람 사례와 같은 분량으로 맞춘다. Gemma 틀 표(②)와 기반·지시 병합 규칙 한 줄(③)은 코드 회차가 끝나야 지시학습이 출발한다 — 둘 다 시작 전 검사가 막으므로 틀이 틀린 채 학습하는 길은 없다.
3. **BOS.** 지시판 재반입으로 기준 손실 비율 1.510 → 0.675 ㉡(D2-0741) — 1차 Gemma 지시판 기준점이 BOS 없는 상태였음이 확인됐다. 재반입 판으로 A0m 여섯을 다시 잰 값이 옛 판과 같았다 ㉡(D2-0756 — 505 0.6158 · 299 0.6187 · 감시 넷 평균 0.7245) — 생성 채점은 채팅 틀이 BOS 를 붙여 와서 옛 결함의 영향이 없었음. 성공 기준 분모는 그대로(505 ≥ 0.6158 × 1.10 ≈ 0.677 ㉠).
4. **조기 망각.** 학습 중 보기 우도 곡선은 0.1억부터 지점마다 남지만 지점의 **생성 채점**(D2-0729 ⓑ)과 **보류 PPL**(후보 규칙의 둘째 재료)은 코드 회차 ④·④b 뒤에야 생긴다. 지점 가중치는 모두 저장되므로 학습을 먼저 돌리고 채점을 뒤에 몰아도 잃는 것이 없다(§15.0.5).
5. **평가 조건.** 생성 상한·추출 규칙·멈춤은 계약 상수라 run 마다 다를 수 없고, 바뀔 수 있는 것은 설정 잎뿐이라 그 잎이 기준·후보에서 같은지 시험으로 묶었다. 추출 실패율·잘림 비율은 결과마다 measure 로 남고 5% 를 넘으면 원 출력 20 개가 끝 화면에 뜬다.
6. **저장·재개.** 점검 ④ 는 같은 점검 안에서 상태를 쓰고 **새 프로세스 묶음**(8 순위 Popen)으로 그 상태를 다시 읽어 같은 손실을 본다 ㉠(`tools/cpt/src/pmodel_cpt/preflight.py` 2 회 호출) — 「디스크 상태로 다시 시작」은 증명된다. 「학습 도중 죽인 뒤 같은 명령으로 부분 산출(`_partial`)을 이어 가는 길」은 코드와 CPU 시험이 있다 ㉠(시험 손잡이 `PMODEL_CPT_BREAK=kill_after_state:<걸음>` — 상태를 쓴 뒤 SIGKILL · `tools/cpt/tests/test_cpt_clora.py::test_cpu_lora_two_ranks_kill_resume`·`test_cpt_c3.py::test_kill_and_resume_equals_uninterrupted`). 증명되지 않은 것은 **8장 Gemma 실물에서 바깥 신호(SIGTERM — 1차 12걸음·10억 선별이 이것으로 끊김)로 끊긴 run** 과 **저장 도중 끊김**. 이번 실험은 **운영 연습**으로 대신하기를 추천: 사전학습이 첫 재개 상태(1억 토큰 — 약 2~2.5시간 ㉠ 아래 처리량)를 쓴 직후 조율자가 그 run 을 SIGTERM → 같은 `pmodel run cpt_pilot_lora_gemma --run base` → trace 의 걸음·학습률·손실이 이어지는지 확인(잃는 시간 = 상태 뒤 몇 분). 계약 쪽은 C1.
7. **배합.** 1차의 「되새김 0.1%」·「0.5 가 총량 배수로」는 혼합 산출 measure(실현 몫·반복 표)와 점검 ③ 이 막는다. 이번 실험은 되새김 0 이고 그것이 measure 에 0 으로 적힌다. 원천별 고유·통과 토큰은 점검표에 있고, 「제외」 토큰은 사유별 합(`mix.blend_ledger`)만 있다.
8. **softcap.** 점검 ① 이 대상 모델·대상 장비에서 융합 손실과 일반 손실을 대조하므로 소프트캡을 빼먹은 손실은 첫 걸음 전에 멈춘다. 점검·탐침·학습이 같은 `fused_loss` 잎을 읽는다(새 시험 ③).
9. **LoRA 대상.** 대상 층은 구조의 이름으로 고르고 전체 주의 층 8 개는 `v_proj` 가 없어 여섯 대상이 된다. 점검·학습 measure 의 `target_layers`·`trainable_params` 를 위 기대값과 승인 화면에서 맞대 본다(조율자).
10. **키 배선.** 1차는 `warmup`/`warmup_steps` 이름 불일치로 예열 0·두 번 감쇠였다 ㉡. v2 는 일정 덩이가 엄한 파라미터 모델을 지나고 점검 ② 가 걸음별 학습률을 식과 대조한다. 이 회차는 Gemma 값이 공유 키를 움직이지 않게(Qwen 시범 LoRA·Gemma full 은 공유 키 그대로) 전용 키를 두고 시험으로 묶었다.

### 16.3 바뀐 설정 키(값의 정본 = config)

| 키 | 옛 → 새 | 읽는 run · 낡음 |
|---|---|---|
| `cpt.gemma_lora.lr_peak` | (없음) → **null**(사람 — 탐침 뒤) | `cpt_pilot_lora_gemma` base·it(옛 `cpt.lora_arm.lr_peak` 1e-4). 아직 안 돈 run — 열쇠만 바뀜. 비면 시작 안 함(`param_value_missing` — 도구 문구는 「config cpt.training.lr_peak」라 적힘, C5) |
| `cpt.gemma_lora.lr_probe.{lr1, lr2, lr3}` | (없음) → **1e-5 · 2e-5 · 5e-5**(조율자 지시 — 사람 확인 질문 ⓖ) | 새 단계 `cpt_lr_probe_gemma_lora` base_lr1~3(base_lr4 는 공유 `cpt.lora_arm.lr_peak` 1e-4 를 그대로 읽음) |
| `cpt.gemma_lora.decay_floor` | (없음) → **hundredth**(조율자 판단 ⓕ — D2-0742 추천, 설계 범위) | `cpt_pilot_lora_gemma` base·it(옛 `cpt.decay_floor` probe). Qwen 시범 LoRA·Gemma full 경로는 공유 키 그대로 — 열쇠 불변 |
| `sft.gemma_lora.records_share` | 0.10 → **1.0**(조율자 판단 ⓑ — D2-0742 추천, 설계 범위) | `sft_short_gemma_lora` b0·loracpt(·주석 초안 cand). 아직 안 돈 run — 열쇠만 바뀜. 한 벌 학습 약 10배(§15.0.5 — 몫 0.10 약 0.49~0.67시간 ㉡ → 약 5~7시간 ㉠) |
| 공유 `cpt.lora_arm.*`·`sft.lora_arm.*`·`cpt.decay_floor` | 그대로 | 사람 성공 사례 꼴(r 256·α 512·CPT 한 바퀴·SFT 두 바퀴·걸음 16·2e-5)은 이미 공유 키 값 — 기본값 후보로 그대로 읽음(학습률만 Gemma 전용) |

- 새 단계 둘(흐름 `research`): **`cpt_lr_probe_gemma_lora`**(cpt train — run 넷, 8장, 자료·init·점검 = 기반 LoRA 사전학습과 같음, 장비 쪽 잎 = 점검과 같음) · **`ev_gemma_lora_lr`**(eval evaluate — 점 넷 × 묶음 다섯 = 스무 run, 보기 우도, 한 장씩). ~~0 지점 비교값 = `forgetting_probe_gemma` base 의 기준 점수.~~ 〔LR-select 2026-11-29 — 고침〕 기준점 = 기반 모델을 **같은 묶음·같은 셈**(`evaluate`)으로 잰 결과 — 개발 기출은 `baseline-tune-zero.gemma-4-12b`(있음), 감시 넷은 기준점 run 넷을 더해야 함(망각 문항은 문항 집합이 감시 묶음과 달라 2%p 경계에 못 씀). 정점 고르기 = 자동(사람 결정 D2-0820 — 규칙 `lrsel-1` · 정본 `docs/tools/cpt.md` §15.41 · 적용 `scripts/ops/select_lr_gemma.py`).
- 시간 어림 ㉠: 탐침 한 점 5천만 토큰 ÷ 8장 LoRA 11,600~16,000 tok/s(6.8억 11.8~16.3시간 ㉡ §15.0.5 에서 거꾸로 셈) ≈ **0.9~1.2시간** → 넷 3.5~4.8시간. 평가 한 점 ≈ 망각 문항 Gemma 한 run 과 같은 계산량 약 4~5 GPU·시간 ㉡ §14.5 → 넷 16~20 GPU·시간, 8장 나눠 약 2~2.5시간. **사전학습 출발이 약 6~7시간 늦어짐**(줄이는 길: 셋만 · 평가를 개발 기출 + MMLU-Pro 둘로 — 질문 ⓖ).

### 16.4 계약 질문 · 코드 회차(담당 · 순서 — 조율자가 정함)

| # | 무엇 | 담당 | 순서 추천 |
|---|---|---|---|
| (기존) 0 · ④ · ④b · ② · ③ · ⑤ | §15.0.3 그대로(spine 장 배정 · eval 지점 묶음 채점 · 보류 PPL · sft Gemma 틀 · 병합 규칙 한 줄 · cand 풀기) | §15.0.3 | §15.0.3(② ③ 은 SFT 전 필수 · ④ 는 지점 채점 전) |
| **C1** | cpt 점검 ④ 넓히기 — 지금 ④ 는 같은 점검 안의 「상태 → 새 프로세스로 재개」. 더할 것: 도구 프로세스를 바깥 신호(SIGTERM)로 끊은 뒤 같은 명령으로 부분 산출에서 이어 가기 · 저장 도중 끊기면 직전 완결 상태로(원자성) — 대상 장비에서 | contract-designer(cpt.md) → tool-builder cpt + test-engineer | 확장 전(이번 실험은 §16.2 6 의 운영 연습) |
| C2(선택) | 이른 구간(0~1억) 손실·기울기 급등 멈춤 — 지금 경보는 1억 넘는 지점부터 | contract-designer(cpt.md) | 낮음 — 탐침이 대신함 |
| C3(선택) | measure `cpt.lora` 에 층별 대상 목록·구조에서 셈한 기대 매개변수와의 대조 | contract-designer(cpt.md) → tool-builder | 낮음 — 지금은 승인 화면에서 사람이 대조 |
| C4(선택) | blend 점검표에 원천 × 사유별 제외 토큰 | contract-designer(mix.md) | 낮음 |
| C5 | cpt `lr_peak` 빔 문구가 설정 키를 「cpt.training.lr_peak」로 고정해 부름 — Gemma 전용 키(`cpt.gemma_lora.lr_peak`·`cpt.gemma_full.lr_peak`)로 읽는 run 에서 틀린 안내 | tool-builder cpt(문구만 — 산출 불변) | 사전학습 전이면 좋음(작음) |

### 16.5 사람 성공 사례와 조건 대조(사람 확인 질문은 `work/gemma-primary/QUESTIONS-DRAFT.md` ⓗ)

| 항목 | 사람 Qwen3-4B(R16-4 ㉡) | 이번 Gemma-4-12B | 같음 · 다름 · 확인 |
|---|---|---|---|
| 출발 · 비교 | 기반 → LoRA CPT → LoRA SFT 대 공식 지시판 | 기반 → LoRA CPT → LoRA SFT 대 gemma-4-12b-it(A0m) · 기반→SFT(b0)도 | 같음(꼴) · b0 는 더함 |
| 모델 | 4B | 12B(약 119억 ㉡ §14.5) · 미끄럼/전체 주의 섞임 · 소프트캡 30 ㉠ config.json | 다름 |
| LoRA r · α · 대상 | 256 · 512 · 대상 기록 없음 | 256 · 512 · all_linear(D2-0597) | 같음 · 대상은 확인 |
| CPT 학습률 | 1e-4 | 탐침 네 점 뒤 사람(1e-4 포함) | 다름(의도) |
| CPT 걸음 | 배치 16(시퀀스 길이 모름 — Q2-218 ①) | 64 × 8,192 = 524,288 토큰(D2-0597) | 확인 |
| CPT 일정 | 기록 없음 | wsd · 예열 1%(최소 20 걸음) · 끝 20% 감쇠 → 정점의 1% | 확인 |
| CPT 분량 · 자료 | 한 바퀴 · 토큰 수·자료 목록 기록 없음 · 민간 자료 없음·전처리 허술(사람 설명) | 한 바퀴 680,406,490 토큰 ㉡ D2-0741 · 기반 판 시범 섞기(되새김 0 · 원천별 반복 상한 · 문답 붙임) | 확인 |
| SFT | 배치 16 · 2바퀴 · 2e-5 | 걸음 16 기록 · 2바퀴 · 2e-5 · S 전부 | 같음(값) · 「배치」가 기록 수인지 확인 |
| SFT 자료 · 틀 | 기록 없음 · Qwen 틀 | S(기출꼴 보정 뒤 · 일반 0.30·경찰 ≥ 0.60 · 응답 재작성 = Qwen3-4B 지시) · Gemma 지시 틀 | 확인 · 틀은 모델 따라 다름 |
| 평가 문항 | 경찰 기출 약 1,800(연도·출처 기록 없음) | 개발 299 · 505(2022~2025 열린 최종) | 다름 · 확인 |
| 채점 | 기록 없음 | 생성 채점 · 생각 끔 · 상한 2,048 · extract-2 · 분모 전체 | 확인 |
| 결과 · 기준 | 49.7%(같은 설정 48.0·48.3) · 상대 약 +15% → 기준 약 0.42~0.43(추정 — 연구 문서 관찰) | 성공 = 505 ≥ it × 1.10(0.6158 ㉡ D2-0752·0756 → 약 0.677 ㉠) | 셈법(상대) 같음 |
| 일반 벤치 | 미측정 | 감시 넷 평균 ≥ it × 0.90(D2-0728 ②) | 다름(새 조건) · 미측정 확인 |
| 시드 | 같은 설정 셋 — 흩어짐 1.7%p ㉡ | 시드 하나(`cpt.training.schedule.seed` 0) | 다름 — 차 2%p 안은 흩어짐 범위로 읽음 |

### 16.6 폐포 · 낡음

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 | 새 게이트 없음(gates.toml 불변) |
| ② consumes ⊆ 생산자 checks | 탐침 `train` ← mix blend · `init` ← ckpt import · `preflight` ← cpt preflight(LoRA 점검 — 일정 칸 대조 밖) · `ev_gemma_lora_lr` `model_native` ← cpt `final`(checkpoint_native) — Gemma full 탐침과 같은 타입 이음(새 타입·새 검사 없음) |
| ③ 단계 그래프 | 점검 → **탐침 → 탐침 평가 → (사람 lr_peak)** → 사전학습 → (SFT 셋) → 평가. 끊긴 곳 = §15.0.3 ②③④ |
| 레시피 시험 | 새 `test_recipe_gemma_v1fail_wiring.py` 10(①~⑤ 각 양성·음성) · `test_recipe_gemma_lora_wiring.py`(탐침 단계·평가를 단계 묶음에 · 거울 허용 칸에 Gemma 정점·바닥 · 사람 값 자리 = `cpt.gemma_lora.lr_peak`) · cf1(`test_p1_close_te.py` — 읽는 새 키 여섯) |
| 낡음 | 바뀐 단계만 `pmodel status --json --stage`(전후 `work/v1-failure/tmp/design/status_{before,after}_*.json`) — 아래 |

| 단계 | 전 → 후 ㉠ | 까닭 |
|---|---|---|
| `cpt_preflight_gemma_lora` | 막힘 → 막힘(같음) | 설정 읽기 불변(정점·바닥을 받지 않음 — cpt.md §15.4 〔PT1〕) — 열쇠 불변 |
| `cpt_lr_probe_gemma_lora` · `ev_gemma_lora_lr` | (없음) → 막힘 | 새 단계 — 점검 승인 대기 |
| `cpt_pilot_lora_gemma` | 막힘 → 막힘 | 아직 안 돈 run — 열쇠만 바뀜(정점·바닥 잎). 막힘 사유가 「섞기 미승인」→「점검 미승인」으로 바뀐 것은 스냅숏 사이 조율자의 섞기 승인(approve-245226f7) 때문(이 편집과 무관) |
| `sft_pre_gemma_lora` · `sft_short_gemma_lora` | 막힘 → 막힘(같음) | S 승인 대기 — 몫 1.0 은 아직 안 돈 run 열쇠만 |
| Qwen `cpt_preflight_pilot_lora` · `cpt_pilot_lora` | 같음 | 공유 키 불변 |

### 16.7 점검 ⑤b 채점 자료형 정정(2026-11-28 · contract-designer 회차 PT5-fix — D2-0770 · D2-0773 ②, 계약 정본 = `docs/tools/cpt.md` §15.38)

- **무엇이 막혔나**: 기반 LoRA 사전학습 점검 2차 시도가 ⑤b 에서 멈춤(일치율 0.939 · 평균 차 −0.31/+0.33%p ㉡ D2-0770). 원인은 학습 경로의 bf16 채점뿐 — 같은 코드를 fp32 로 돌리면 eval 기준 점수와 비트까지 같음 ㉡(cpt.md §15.37). 옛 문턱(0.99 · 0.2%p)은 bf16 로는 닿을 수 없는 값이었다.
- **정정**: 위험 4·5 의 방어 목적(학습 중 채점이 최종 평가와 같은 계산임을 증명)은 **eval 자료형에서 init 한 번 완전 일치**로 지키고(옛 문턱 그대로), 학습 경로(bf16 · 머리 fp32)는 간격 큰 줄의 뒤집힘만 거르는 건전성 점검으로 바꿈. 경보는 같은 자료형끼리의 차라 판정이 흔들리지 않음. 지점마다 fp32 로 재는 길(약 7.1시간 더 — cpt.md §15.38 ②)은 고르지 않음.
- **이 실험에 더해지는 시간**: 점검에 약 40분 한 번 ㉠(학습 run 은 같은 망각 문항이면 건너뜀). 성공 판정(505 · 감시 넷)은 eval 이 재므로 이 정정과 무관. SFT 후보 규칙의 보조 재료(학습 중 개발 기출 곡선)는 bf16 잡음(지점 하나 표준편차 어림 0.4%p)이 섞이므로 보조로만.
- **순서**: 구현 회차(cpt · sft 공용 함수 · 시험) → `cpt_preflight_gemma_lora --run base` 다시. 사람이 정할 값 없음(문턱은 계약 상수 — 설계 범위).
