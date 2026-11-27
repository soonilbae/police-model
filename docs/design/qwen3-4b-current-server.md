# Qwen3-4B 전 과정을 이 서버(A100 80GB PCIe ×2)에서 — 배선 계획 · 장비 프로필 · 일정 어림(판 1 — 2026-11-22, 사람 결정 D2-0635·D2-0636 반영, 계약 문안 · 코드 없음)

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
