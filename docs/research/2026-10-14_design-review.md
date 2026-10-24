> **용어 정정(2026-10-15, Grok 검토 A6)**: 오염 차단 항목의 번호를 C 에서 **K** 로 바꿨습니다(설계 §2.1 의 C1~C5 「독립 조건」과 겹치지 않게).

# 설계 재검토 — NeMo · OLMo · 외부 솔루션 · 도메인 연구 · 내부 감사 (2026-10-14)

> 사람 요청: 「NeMo/OLMo 의 설계를 다시 심층 분석해 현재 설계와 비교하고 오류·개선점을 도출하라. 다른 솔루션과 연구도 탐색해 교훈을 얻고 설계에 반영하라.」
> 다섯 갈래로 나눠 조사했습니다. 모두 2026-10-14 에 원문(논문, GitHub raw, PyPI, NGC manifest)을 직접 확인했습니다.
>
> ① NeMo 재분석: Nemotron steps 24개 전수, Nano 2·Super3·Nano3·ChipNeMo, Curator·Evaluator·Skills·Gym·Automodel·Bridge·NeMo-RL
> ② OLMo 재분석: Olmo 3·OLMo 2·Tülu 3 보고서, DataDecide, Signal and Noise, OLMES, decon, Delta Learning
> ③ 외부 솔루션: DVC·MLflow·W&B·Dagster·ZenML·Kedro·Flyte·OpenLineage·Inspect AI·lm-eval·Data-Juicer·Hydra·SkyPilot
> ④ 도메인 LLM 연구 2023–2026: CPT 레시피, 합성 CPT, 법률·의료·금융 사례와 재검증 연구, RAG 대 미세조정, 도메인 RL, 평가 방법론
> ⑤ 내부 감사: 문서 4종의 모순·결함·누락·과설계 37건
>
> 이 문서는 발견 사항과 조치를 정리합니다. 조치 결과는 [`docs/design/architecture.md`](../design/architecture.md)(v2.1)와 [`docs/plan/rebuild-plan.md`](../plan/rebuild-plan.md)에 반영했고, 사람이 정할 것은 [`docs/decisions/open.md`](../decisions/open.md) 에 모았습니다.

---

## 0. 한 장 요약

### 0.1 고쳐야 했던 근본 문제 다섯

1. **기준점이 틀렸습니다.**
   - 지금까지는 「베이스 대비」와 「프론티어(Gemini) 격차」만 비교했습니다.
   - 문헌의 결론은 분명합니다. 도메인 CPT 모델은 **같은 크기의 범용 Instruct 모델 + 좋은 프롬프트 + 검색(RAG)** 을 자주 이기지 못합니다(의료 적응 모델 재검증 arXiv:2411.04118, BloombergGPT 대 GPT-4).
   - 이 기준점이 없으면 「도메인 모델이 낫다」는 결론이 성립하지 않습니다. → **기준점 매트릭스와 RAG 조건을 평가의 필수 축으로** 둡니다(④, ⑤ #29).
2. **CPT 를 「원문 계속 학습」 한 번으로 보고 있었습니다.**
   - OLMo 의 midtraining 과 NVIDIA 의 WSD·phase 커리큘럼은 공통적으로 세 가지를 합니다. 감쇠(anneal) 단계, replay, 감쇠 구간에 지시·QA 데이터를 넣는 것입니다. OLMo 2 의 midtraining 은 7B 평균을 +10.6점 올렸습니다.
   - 우리는 이미 감쇠를 마친 Qwen3 Base 위에서 시작합니다. 그래서 「짧은 재가열 → 0까지 선형(※ 2026-10-15: 10% 바닥과 함께 probe 로 고름, Grok B2) 감쇠」 하나로 시작하는 것이 가장 가까운 선례입니다(Olmo 3 의 긴맥락 단계). → **cpt 를 phase 를 가진 도구로** 바꿉니다(①②④).
3. **데이터 결정을 실험으로 내리는 장치가 없었습니다.**
   - 채널 비율, KCI 점수 임계, 산재 판례 감축, 다르게쓰기 투입량을 사람의 판단에 맡기고 있었습니다.
   - OLMo 는 microanneal(10B 토큰을 80회)과 integration test(+SFT)로 결정합니다. Data-Juicer 는 같은 크기 풀과 무작위 대조군을 씁니다. → **`probe`·`integrate` 레시피**를 신설합니다(②③).
4. **오염 차단의 구멍이 셋 있었습니다.**
   - ⓐ sft·rl 이 mix 를 거치지 않은 derive 산출물을 같은 타입으로 받을 수 있었습니다(⑤ #14).
   - ⓑ pbench ↔ derive·synth 사이에 순환이 있었습니다(⑤ #12).
   - ⓒ 「엄격한 쪽」 게이트가 **평가의 원재료인 법령 정본**까지 CPT 에서 지울 위험이 있었습니다(② F3).
   - → mix 만 생산하는 타입, pbench 두 단계(holdout / release), 2층 차단목록(ID 층 + 파생 층)으로 바꿉니다.
5. **spine 의 manifest 가 스스로 모순이었습니다.**
   - 「불변」인데 그 안에 `status: candidate→approved` 라는 바뀌는 상태가 있었습니다. MLflow 가 고정 stage 를 alias 로 바꾼 이유가 바로 이것입니다.
   - 레지스트리 SQLite 를 Lustre 에 두는 것은 SQLite 공식 문서가 손상을 경고하는 구성입니다.
   - → 승인은 **append-only 승격 사건 + alias** 로, 레지스트리는 **manifest 에서 다시 만들 수 있는 파생 색인**으로 내립니다(③).

### 0.2 사실 정정 하나

- **이 기계의 GPU 는 A100 80GB PCIe 2장(NVLink 한 쌍)입니다.** 2026-10-14 에 `nvidia-smi` 로 확인했습니다.
- 계획과 설계에 적힌 「A100 ×8」은 v1 문서의 다른 기계 값이었습니다. 연산 계획과 일정을 다시 짜야 합니다.
- 8B 를 전체 파라미터로 CPT 하는 것은 2장으로도 가능하지만(FSDP + 활성화 체크포인팅) 느립니다. 14B 이상과 다중 시드는 KISTI 나 다른 자원이 필요합니다. → 사람 결정 Q2-001.

### 0.3 그대로 두는 것 (근거가 뒷받침함)

- 3값 판정, frozen 임계값, 결정 장부: NeMo·OLMo·Dagster·MLflow 어디에도 없습니다.
- ID 레지스트리를 먼저 만들고 차단을 정방향으로 집행하는 순서: OLMo 보다 엄격합니다.
- 도구 사이에는 HF 체크포인트만 건너는 교환 형식.
- tokenizer 확장을 하지 않는 것: ChipNeMo 의 효율 이득은 1.6~3.3% 에 그쳤고, 새 임베딩 학습은 위험합니다. (※ 2026-10-15: 「fertility 측정 뒤 결정, 기본은 확장하지 않음」으로 완화, 설계 §9)
- 도구마다 이미지를 분리하는 것: NeMo 안에서도 CUDA 12 와 13, Python 3.12 와 3.13 이 갈립니다.
- Apptainer 를 KISTI 이전 시 기본 실행기로 쓰는 것(지금은 local, 설계 §11).
- spine 을 **직접 만드는 것**(BUILD): 기성 플랫폼은 import 를 전제하거나 K8s·git 을 중심에 둡니다.

---

## 1. 연구 설계 — 무엇과 비교하나

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| R1 | 기준점에 「같은 크기 Instruct + 프롬프트 + RAG」가 없음 | ④ 교훈 1 (2411.04118, 2305.05862, SaulLM 2407.19584) | eval 에 **기준점 매트릭스**: {Qwen3 Instruct 4B/8B/14B, Gemma-4 IT, 한국어 강세 모델 1} × {닫힌 책, 퓨샷, RAG} + Gemini {닫힌 책, RAG}. 보고서의 주 지표는 「같은 크기 Instruct+RAG 대비 이득」, 프론티어 격차 축소율은 보조 지표 | 설계 반영 |
| R2 | 검색(RAG)이 기준점에도, 시스템에도 없음 | ④ 교훈 2 (2312.05934, RAFT 2403.10131, KBL 2410.08731, EntiGraph 2409.07431), ⑤ #29 | eval 에 **`retrieve` 엔진**(BM25 + 한국어 dense)을 둠. 인덱스는 법령·행정규칙·판례 정본에서 보존분을 뺀 것. synth 에 **RAFT 채널**(질문 + 정답 문서 + 방해 문서 → 인용 답). 모든 eval_suite 에 닫힌 책과 RAG 두 조건 | 설계 반영 (새 모듈 없이 엔진으로) |
| R3 | 중단 규칙이 없음 | ④ 교훈 1 | 「P8 파일럿 모델(+SFT)이 같은 크기 Instruct+RAG 를 PolQA·CaseQA 에서 넘지 못하면, 본 CPT 를 줄이고 RAFT·증류로 무게를 옮긴다」를 결정 장부에 사전등록 | 사람 결정 Q2-002 → D2-0015·0025·0026 |
| R4 | 학습 경로가 Base → CPT → 자체 SFT 하나뿐 | ④ 교훈 5 (Chat Vector 2310.04799, AstroSage 2411.09012, 2604.19394), ① A6 | 세 갈래 비교: **A** Base+CPT+SFT / **B** A + (Instruct − Base) chat vector 또는 병합 / **C** Instruct 에 직접 짧은 CPT(낮은 LR, 일반 지시 replay 포함) + 짧은 SFT. `ckpt merge` 를 P11 이 아니라 SFT 단계의 1급 단계로 올림 | 계획 반영 |
| R5 | RL 이득이 「진짜」인지 확인할 통제가 없음 | ④ 교훈 7 (Spurious Rewards 2506.10947: Qwen2.5-Math 는 무작위 보상으로도 +21.4%p), ② F4 (Olmo 3 RL-Zero 의 무작위 보상 대조군) | rl 에 **무작위 보상·형식 보상 통제 갈래**를 의무화하고, Gemma 에서 교차 반복. 통제 대비 이득만 보고 | 계획 반영 |
| R6 | 오염 차단의 「효과」를 측정하지 않음 | ② F4 (Olmo 3: 차단 전후 100B anneal 비교. GSM8K 는 완전히 누출됐는데 이득이 없었음) | report 에 **matched probe**(차단 전후 데이터로 같은 anneal) 실험을 둠. 연구 기여의 근거가 됨 | 계획 반영 |

---

## 2. 학습 레시피

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| T1 | CPT 에 phase·감쇠·replay·지시 데이터가 없음 | ② F1 (OLMo 2·Olmo 3 의 LR 스케줄), ① A5 (Nano 2 WSD, Super3), ④ 교훈 4 (Ibrahim 2403.08763) | cpt phase: `anneal`(기본: 짧은 재워밍 → 0까지 선형(※ 2026-10-15: 10% 바닥과 함께 probe 로 고름, Grok B2)) · `stable`(선택) · `lc`(선택). mix 가 phase 별 blend 를 냄 | 설계 반영 |
| T2 | replay 가 비어 있음 (임계 경로 위험) | ①②④⑤ 모두 지적 (NVIDIA 지침 30~50%, OLMo 상위 10% 웹, 문헌 5~25%) | P1 에 **replay·일반 SFT·reasoning 데이터 확보**를 넣음. 구성 목표는 한국어 고품질 웹 + 영어 고품질 + 수학·코드 + 일반 지시, 합계 20~30%(파일럿으로 확정). **품질 상위**만 씀 | 계획 반영, 출처: 위치 D2-0014, 목록 Q2-019 |
| T3 | LR·epoch 기본값이 없음 | ① A5 (ChipNeMo: 5e-6 상수 > 3e-4 코사인, NVIDIA 1e-5~5e-5), ④ 교훈 4 (2305.16264: 4 epoch 이상은 가치 감소) | 초기값: 정점 LR 1e-5~5e-5 중 2~3점을 probe 로 비교, warmup 약 1%, 0까지 선형(※ 2026-10-15: 10% 바닥과 함께 probe 로 고름, Grok B2) 감쇠. epoch 상한: 법령·행정규칙 ≤4, 판례 1~2, KCI 1, 합성 1. 그 이상의 노출은 재서술로 대체 | 레시피 기본값 |
| T4 | 감쇠 구간에 지시·QA 를 넣으면 이득 — 단, 특수 토큰은 위험 | ② F1 (Olmo 3: base 평가가 모든 항목에서 상승, 그러나 `<|im_start|>` 를 넣으면 GSM8K 49.4→0) | types 에 `training_jsonl → text_jsonl(plain_render)` 변환을 둠(특수 토큰 없는 렌더러). 특수 토큰 있음과 없음을 probe 로 비교 | 설계 반영 |
| T5 | 0.8B 원문을 반복해서는 지식이 들어가지 않음 | ④ 교훈 3 (Physics of LMs, EntiGraph, Active Reading 2508.09494, Finetuner's Fallacy 2603.16177) | synth 의 목표를 「양」에서 「사실당 다양성」으로: 고밀도 원천(법령·행정규칙·경찰 직무 판례)은 서로 다른 형식으로 k=4~8, 대용량 원천은 k=1~2. 조문↔죄명↔절차↔기관의 **개체 관계 합성**. derive 과제 학습 분할의 5~10% 를 CPT 혼합에 넣음 | 설계·레시피 반영 |
| T6 | 재서술의 사실 왜곡이 법률에서는 치명적 | ④ 교훈 3, v1 D-0613 | **사실 보존 검사**(조문번호·법정형·기간 등 숫자 개체 일치)를 CPT 재서술 채널에도 적용 | 설계 반영 |
| T7 | 체크포인트 병합이 흐름의 끝에만 있음 | ② F8 (OLMo 의 단계별 soup 4건), ① A5 (Super3 슬라이딩 윈도 병합: +2~4점, 감쇠 비용 16% 절감) | flow 를 `cpt → [ckpt merge] → sft → [ckpt merge] → rl` 로 바꿈. 「마지막 k개 평균」은 기본값(비용 0), 시드 병합은 probe 로 이득을 확인한 뒤에만 | 설계 반영 |
| T8 | 중간 체크포인트의 정확도로 완료를 판정하는 것은 틀림 | ② F7 (OLMo: LR 이 높은 지점의 성능은 신뢰할 수 없음, 32B 는 4개 평균으로 평가) | track 은 Easy-BPB 와 손실만 봄. 정확도는 last-k 평균 체크포인트에서만. 완료 판정은 승격 게이트로 옮김(감쇠가 끝난 뒤) | 설계 반영 |
| T9 | 체크포인트 선택 기준이 없음 | ② F5 (Olmo 3: Base Main + SFT 시험), F2 (integration test 에 SFT 포함) | cpt 승격 게이트 = 도메인 Easy-BPB 개선 + 일반 망각 상한 + **고정 짧은 SFT 후 점수** + 긴맥락 회귀 상한 | 설계 반영 |
| T10 | 긴맥락 손실 위험 | ① A5 (Nano 2 LC phase, Super3 1M/4K 교대), ② F12 | 별도 단계는 미루고, CPT 혼합에 긴 문서(KCI 원문, 판례 전문)를 일정 비율로 넣음. seq_len·문서 간 마스킹 기록, 긴맥락 회귀 게이트 | 레시피 반영 |
| T11 | 후학습 순서가 없음 | ② F9 (Olmo 3: DPO→RLVR 이 SFT→RLVR 보다 나은 RL 초기값. delta learning 2507.06187) | rl 의 phase 를 `dpo → rlvr` 로 고정. synth 에 **delta-pair 채널**(같은 계열의 큰 모델 응답 = chosen, 작은 모델 응답 = rejected): 심사 모델이 없으므로 v1 의 「판정 9.65% 뒤집힘」 문제를 피함 | 설계 반영 |
| T12 | 증류 단계가 없음 | ④ 교훈 7 (DeepSeek-R1 2501.12948: 소형 모델은 증류가 직접 RL 보다 효율적) | SFT 와 RL 사이에 **증류 + 거절 표집 SFT**: 사내 vLLM 으로 큰 공개 모델의 추론 과정을 생성 → 정답 라벨로 거절 표집 → SFT. 외부 API(Gemini)는 공개 원천 과제에만 | 계획 반영 |
| T13 | RL 보상의 대부분이 이진(50% 우연 정답) | ④ 교훈 7, ② F10 (zero-gradient 필터, active sampling, 도메인·일반 혼합) | 주력 보상을 집합 F1·정확 일치·독해 EM 처럼 우연 정답률이 낮은 과제로. 이진 과제는 「판단 + 근거 조문」 복합 보상이나 다지선다로. derive 가 SFT 모델 기준 통과율을 붙이고 0/8·8/8 은 제외. RL 전에 **보상 함수 검증**(정답·오답·경계·적대 예제, ① B6) | 설계 반영 |
| T14 | SFT 로 모르는 사실을 가르치면 환각이 늘어남 | ④ 교훈 3 (Gekhman 2405.05904) | SFT 는 CPT 이후 모델이 닫힌 책으로 맞히는 사실 위주로 구성하고, 모르는 사실 비율을 measures 로 기록 | 레시피 반영 |
| T15 | 추론 모드(`enable_thinking`) 정책이 없음 | ① A6 (Nano 2·Llama-Nemotron: reasoning on/off, 예산 제어) | D2 결정으로: 추론 모드 혼합 비율, 다턴에서 reasoning 을 버리는 규칙, 교사 모델 | 사람 결정 Q2-004 |

---

## 3. 데이터 결정 · 합성

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| D1 | 혼합·임계를 실험으로 정하는 장치가 없음 | ② F2 (microanneal 10B ×80회, integration test 100B ×5 + SFT, DataDecide 2504.11393), ③ 교훈 10 (Data-Juicer: 같은 크기 풀, 무작위 대조군, 조합은 외삽하지 않음) | **`probe` 레시피**: `mix --variant`(대상 50% + replay 50% 대 replay 만) → 짧은 anneal → eval Easy. 같은 토큰 수·무작위 대조군·같은 계산량, 조합은 별도로 확인, 작은 규모 결론을 큰 규모로 옮길 때는 「전이 확인」 게이트를 기본 INDETERMINATE 로. **`integrate` 레시피**: 후보 혼합으로 전체 anneal → 고정 짧은 SFT → eval | 설계 반영 |
| D2 | 프록시 모델 | ② F2 | Qwen3-1.7B(같은 tokenizer)를 프록시 후보로 두되, 8B 에서 2~3쌍을 교차 확인해 「결정 정확도」를 실측한 뒤에 씀 | 계획 반영 |
| D3 | 품질 필터와 합성이 연결되어 있지 않음 | ① B5 (Nemotron-CC: 분류기 앙상블 + 저품질 재작성, Curator 프롬프트 5종) | prep 의 attributes 에 품질 구간을 남기고, synth 의 입력 선택 규칙을 둠: 저품질(띄어쓰기 복원 뒤에도 품질 구간 low 인 KCI 등, OCR 은 쓰지 않음 D2-0022) → 다르게쓰기, 고품질(법령·판례) → QA·지식 추출 | 설계 반영 |
| D4 | 다르게쓰기 형식은 효과가 크게 다름 | ② F11 (OMR rewrite 9종 중 가벼운 편집이 최고, 형식에 따라 반대 효과) | 스타일 변형 2~3개를 probe 로 비교한 뒤에만 GPU 를 대량으로 씀 | 레시피 반영 |
| D5 | 112 다턴·과잉거절 데이터의 다양성 | ② F15 (Tülu 3 persona) | synth 에 persona 기반 생성(신고자 유형, 경찰 계급·부서) | 설계 반영 |
| D6 | 번역 데이터 활용 | ① A6 (Nemotron translate: FAITH ≥0.7 만) | synth 에 「번역 + 충실도 점수」 채널(일반 SFT·reasoning 데이터의 한국어화) | 설계 반영 |
| D7 | 예산 단위가 후보마다 다름 | ④ 교훈 8 | mix 의 예산 단위를 **문자(바이트)** 로, 토큰 수는 model_line 의 fertility 로 환산해 보고. BPB 비교도 바이트 기준 | 설계 반영 (※ 2026-10-15 예산 단위는 **토큰**으로 대체, D2-0029. 바이트는 BPB 보고에만) |

---

## 4. 평가

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| E1 | 개발용과 보존용이 구분되지 않음 | ② F6 (OlmoBaseEval Easy/Main/Held-out, OLMo 2 GSM* 200문항만 개발에 씀, Tülu 3 unseen) | eval_suite 에 `tier ∈ {easy, main, heldout}`. **spine 이 heldout 접근을 장부에 남김**: screen·select·track·probe 는 easy·main 만, heldout 은 최종 report 에서만 결정으로 엶(※ 2026-10-15 `gate_once`·`final_heldout` 으로 분리, D2-0030). 「평가를 먼저 고른다」를 「평가를 보지 않고 결정한다」까지 넓힘 | 설계 반영 |
| E2 | 과제 선정 근거가 없음 | ② F6 (Signal and Noise 2508.13144: 이진 과제 BoolQ 를 평균에서 뺌) | eval 이 과제별 **SNR** 을 measure 로 냄(신호 = 베이스 후보 5~6개의 분산, 노이즈 = 마지막 n개 체크포인트). 이진 과제는 개발 평균에서 빼거나 BPB 로 | 설계 반영 |
| E3 | 통계 기준이 없음 | ④ 교훈 6 (2406.10229), ① A7 (NeMo Evaluator `nel gate`: McNemar, 95% CI, GO/NO-GO/INCONCLUSIVE) | 모든 표에 부트스트랩 95% CI 와 짝 검정. 생성형은 3시드. 게이트의 INDETERMINATE 를 **「증거 부족」(CI 가 임계에 걸침, 짝지은 문항 수 부족)** 으로 정량화 | 설계 반영 |
| E4 | 비교 대상 모델의 사전학습 오염 | ④ 교훈 6, ② F4 (115 VL 의 98.5% 가 공개 크롤에 있음) | PolQA 를 **연도별로** 보고(비교 모델의 컷오프 전후 차이 = 오염 지표). 베이스마다 완성 시험과 Min-K% 를 measures 로(`contam_canary`) | 설계 반영 |
| E5 | 보존분 크기가 너무 작음 | ④ 교훈 6 (최신 판례 약 210건은 ±7%p) | 최신 판례 보존분은 **시간 분할 갱신분**으로 계속 늘림(「P5 이후 평가셋 고정」의 명시적 예외, 결정 장부에 기록) | 사람 결정 Q2-005 |
| E6 | 외부 한국 법률·한국어 벤치가 없음 | ④ 교훈 6 (KBL, KCL 2512.24572), ① B4 (NeMo Skills 의 kmmlu·kmmlu-pro·koifeval·kosimpleqa 등) | eval_suite 에 KBL·KCL(지식과 추론을 분리 측정) 추가, 한국어 공개 벤치는 데이터 준비·프롬프트만 이식. 모두 오염 점검 후 차단목록에 등록 | 계획 반영 |
| E7 | 실무형 과제가 없음 | ④ 교훈 9 (CPSDBench 4축) | CaseQA 에 **정보추출 하위 과제**(사건기록 → 죄명·적용법조·일시·장소, 정확·퍼지 일치) | 계획 반영 |
| E8 | 서술형 심사의 분산 | ④ 교훈 6 (KCL 인스턴스 단위 채점기준) | 서술형은 문항별 채점기준(rubric)으로 채점. 심사 재현성·판별력 측정은 유지 | 설계 반영 |
| E9 | eval 결과 형식이 재현에 부족 | ③ 교훈 8 (lm-eval 팀 2405.14782, Inspect `eval-retry`), ① A7 (Evaluator results.jsonl) | `eval_results` 필수 필드: 문항 ID(id_registry 와 연결), 프롬프트 렌더 해시, chat_line, 생성 설정, 하네스 판, eval_suite ID, 심사 모델 참조, 시드별 점수. **문항 단위 재개**. Evaluator 결과 형식과 호환 | 설계 반영 |
| E10 | 늦게 들어오는 평가 문항(안전 저작 등)의 오염 | ⑤ #26 | 차단목록 최종 승격 뒤에 들어온 문항은 **역방향 오염 검사**(조립본 대 문항 n-gram) 필수. 신뢰성 벤치는 처음부터 pbench holdout 에 | 설계 반영 |
| E11 | 자문단 저작이 없을 때의 안전 축 | ⑤ #31 | 신뢰성 벤치의 범죄·수사 하위셋(2,215) + 과잉거절률로 도메인 안전 1축을 잼. KoBBQ 확보 | 계획 반영 |
| E12 | 문항 품질 | ① B7 (Nemotron BYOB: 문맥 없이 풀리는 문항 제거, 벤치 내부 의미 dedup) | CaseQA 출고 게이트에 「쉬움·환각 탐지」와 벤치 내부 의미 dedup | 설계 반영 |

---

## 5. 오염 차단

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| K1 | pbench ↔ derive·synth 순환 | ⑤ #12 | **pbench 두 단계**: `pbench holdout`(평가 원천 → id_registry v0, eval_suite, blocklist v0) → derive·synth → `pbench release`(bench_candidates → CaseQA, id_registry v1, blocklist 최종) | 설계 반영 |
| K2 | 「보존분 제외」와 「평가 후보 생산」이 모순 | ⑤ #13 | derive·synth 에 `--split train`(보존분 제외)과 `--split bench`(보존분만) 두 모드. CaseSynth 는 **평가용 골격을 먼저 할당·등록한 뒤** 학습용을 생성 | 설계 반영 |
| K3 | 차단이 타입으로 강제되지 않음 | ⑤ #14, ② F14 | mix 만 생산하는 타입 `mixed_training_jsonl`·`mixed_rl_tasks`·`mixed_preference_jsonl` 을 두고 sft·rl 은 이것만 소비. 추가로 spine 실행 전 검사: 「parents 계보에 승격된 최종 blocklist 와 id_registry 가 있어야 함」 | 설계 반영 |
| K4 | 「엄격한 쪽」 게이트가 원재료를 지움 | ② F3 (decon: 평가에서 파생된 문서와 원재료를 구분, Q/A/P 가중 0.7/0.2/0.1) | **2층 차단목록**: ① ID 층(사건 단위 제거) ② 파생 층(Q/A/P 판정, `reference_corpora` 인 법령·행정규칙 정본에는 질문 + 답이 근접해서 함께 나타날 때만). 조문 지식 축은 「암기 평가」로 이름을 분명히 붙이고 시점 분리로 깨끗하게 함 | 설계 반영 |
| K5 | n-gram 단위가 한국어에 맞지 않음 | ② F3 (decon 기본값 cl100k 5-gram = 한국어 2~4음절) | n-gram 단위를 model_line 의 tokenizer 또는 음절로 고정해 manifest 에 기록. 법률 상투구 IDF 표. 임계값은 한국어 정답쌍(누출·비누출 각 수백 건)으로 정밀도·재현율을 실측해 정함(「엄격한 쪽」 → 「측정한 F1」) | 설계 반영, 임계는 Q2-006 |
| K6 | 다르게쓰기는 n-gram 차단을 피해 감 | ① B3 (NeMo Skills 의 LLM 오염 검사) | mix 에 synth·derive 산출물 대상의 **의미 검색 + 로컬 LLM 판정** 2차 검사 | 설계 반영 |
| K7 | 사후 감사 수단이 없음 | ② F13 (OLMoTrace) | mix 가 `ngram_index`(최종 혼합의 suffix array) 산출물을 냄 → 인용 판례 환각 판별, 사후 오염 감사 | 설계 반영 (우선순위 낮음) |
| K8 | 합성 데이터가 평가 원천 자리에 들어갈 수 있음 | ① A3 | 타입에 `provenance_class ∈ {human, derived, synthetic}`. pbench 의 consumes 에 `forbid = ["synthetic"]` | 설계 반영 |

---

## 6. spine

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| S1 | manifest 의 `status` 가 불변 원칙과 모순 | ③ 교훈 1 (MLflow alias RFC #10336, W&B alias) | `status` 삭제. 승인은 **append-only 승격 사건** `{artifact_id, alias, scope, verdict, gate_eval_ids, decision_id, actor, ts}` + **철회(revoke)** 사건. 소비는 `art://police/clean@approved`, 레시피 pin 은 해석된 content_id 로. alias 에 scope(`@pilot-ok`, `@paper`) | 설계 반영 |
| S2 | SQLite 레지스트리를 공유 파일시스템에 둠 | ③ 교훈 2 (sqlite.org/useovernet) | 계산 노드는 산출물과 manifest 만 씀. `pmodel index` 가 단일 쓰기 주체로 로컬 디스크의 `registry.db` 를 다시 만듦. `rebuild → 같은 결과` CI. 사이트 간에는 파일 동기화 | 설계 반영 |
| S3 | 내용 해시 하나로 캐시와 재현을 함께 판단 | ③ 교훈 3 (DVC·Flyte·ZenML·Dagster 캐시 키), ① B1, ⑤ #35 | 키 둘: `derivation_key`(parents content_id + params + 도구·엔진 판 + 이미지 + tokenizer_line) → 캐시·재개, `content_id`(파일별 해시의 Merkle, 쓰는 동안 스트리밍 계산) → 정체성. `tool.toml#determinism` 으로 verify 규칙을 가름(결정적 도구는 content_id 일치, 비결정적 도구는 measures 허용 오차). `cache_ignore` 목록. 사람용 별칭은 `name:vN` | 설계 반영 |
| S4 | 원자적 커밋 규약이 없음 | ③ 교훈 4 (DVC 대용량 성능 이슈) | `.tmp-<uuid>/` 에 쓰고 manifest 를 마지막에 쓴 뒤 rename. manifest 가 없는 디렉터리는 존재하지 않는 것으로 봄. 작은 파일이 많으면 shard 단위로 해시 | 설계 반영 |
| S5 | 게이트 판정 기록 | ③ 교훈 5 (Dagster asset checks), ① A7 | 불변 `gate_eval` 레코드(gate_version = 임계·판정식의 해시). `blocking | advisory` 구분(관리 부담을 줄임) | 설계 반영 |
| S6 | STALE 의미 | ③ 교훈 6 (Dagster Unsynced 3조건, 비연쇄) | STALE = 코드 판 변경 / 의존 추가·삭제 / 상류 판 변경 / **상류 승인 철회**. 자동 재실행 없음. 시험으로 고정 | 설계 반영 (※ 2026-10-15 철회는 알림이 아니라 해석·승격·report·serve 기본 차단, D2-0031. STALE 자체는 알림만) |
| S7 | 외부 표준과의 연결 | ③ 교훈 7 (OpenLineage 객체 모델) | `pmodel export openlineage`(선택), MLflow 미러(선택) | 설계 반영 (나중) |
| S8 | 설정 체계 | ③ 교훈 9 (Hydra 의 진입점 장악, Fiddle 2024-04 이후 판 없음), ① B1 (`${art:…}`) | pydantic 단일 스키마 → `tool.toml` 표 생성(CI 로 일치 검사), `extra="forbid"`, 상속은 한 단계(`tiny extends default`), 해석기는 `${art:<ref>,<field>}` 하나, **해석이 끝난 설정 전체를 `resolved_config.yaml` 로 저장**하고 params_hash 는 그 정규화본에서 계산 | 설계 반영 |
| S9 | tool.toml 필드 부족 | ① B2 (Nemotron step.toml 24개 전수: consumes.required, models, strategies, errors.recovery, resources, launch) | `required`, `[resources]`, `[run].launch`, `[[models]]`, `errors.recovery`, `[engines.<name>].image`, `determinism`, `cache_ignore` 추가. `[[strategies]]` 를 결정 번호와 연결해 교훈을 기계가 읽게 함 | 설계 반영 |
| S10 | 실행기 경계 | ③ 교훈 11 | 실행기는 「제출·상태·로그 경로」 세 함수만. 커밋과 색인은 spine. SkyPilot 은 KISTI 이전 때 1일 시험으로만 비교 | 설계 반영 |
| S11 | spine 비대화 위험 | ③ 결론 (v1 계약 16,387줄) | 「spine 이 도구보다 커지면 실패」. P0 끝에 `pmodel-core` 줄 수·의존 수를 측정해 기록 | 계획 반영 |
| S12 | 원천 이용 범위가 산출물로 전파되지 않음 | ⑤ #33 | manifest 에 `usage_scope`(상류 범위의 최솟값)를 자동 전파(※ 2026-10-15 행위별 권리로 대체, D2-0034). 모델 카드의 「poc_only 포함」 표기를 자동 생성 | 설계 반영 |

---

## 7. 모듈 · 타입

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| M1 | model_line 이 max_seq_len·chat template 까지 사슬 전체에서 같게 강제함 | ① A1 (NeMo 의 tokenizer-locked 는 생산자와 소비자 사이 규칙. Nano 2 는 8K→512K→128K), ⑤ #16 | 둘로 나눔: **tokenizer_line**(어휘·특수 토큰 ID, 사슬 전체에서 일치) + **chat_line**(template·인자, sft 가 새로 생산). seq_len 같은 값은 **간선 제약**(`packed.pack_size == sft.seq_length`)으로 생산자와 소비자 사이에서만 검사. eval·select 는 예외 | 설계 반영 |
| M2 | model_line 과 외부 베이스를 만드는 도구가 없음 | ⑤ #15 | **`ckpt import`**: HF 저장소+revision → `checkpoint_hf` + tokenizer_line + chat_line + fertility·마크업 오버헤드 measures. 후보마다 생기고, 선정은 그중 하나를 승격하는 것 | 설계 반영 |
| M3 | 타입 이름이 Nemotron 과 충돌 | ① A3 (Nemotron 의 `raw_jsonl`·`synthetic_jsonl` 은 대화 형식) | 텍스트 계열은 `text_jsonl`·`clean_text_jsonl`·`synthetic_text_jsonl`, 대화 계열은 Nemotron 이름(`training_jsonl`·`synthetic_jsonl`). `is_a` 는 형식 호환에만. 대응표를 docs/reference 에 | 설계 반영 |
| M4 | 정의되지 않은 타입과 담당 | ⑤ #17, ① A3 | 타입 추가: `train_trace`·`rollouts`·`preference_jsonl`·`env_spec`·`id_registry`·`gate_eval`·`ngram_index`·`contam_report`. 담당: env_spec 은 synth(시나리오) + rl(도구 정의), preference 는 derive·synth, 장문맥 데이터는 `mix longctx`, 긴맥락 BPB 평가셋은 `pbench holdout`. `model_ref` 는 `checkpoint_hf` 참조로 대체 | 설계 반영 |
| M5 | Curator dedup 은 GPU(RAPIDS) 필수 | ① A2 (minhash.py·identification.py 가 `import cudf`) | 7번째 이미지 **`curate-gpu`**(NGC `nemo-curator:26.07`, arm64·amd64). prep 은 엔진별로 이미지: 규칙·CPU MinHash 엔진은 data-cpu(기본), Curator 엔진은 curate-gpu(선택) | 설계 반영 |
| M6 | cpt 「항상 HF 로 내보냄」이 변환을 학습 도구 안에 숨김 | ① A4 | cpt(megatron)는 원래 형식만 냄. track 은 원래 형식으로 경량 평가. **승격할 때만** `ckpt convert`(logits 대조 포함) 의무 | 설계 반영 |
| M7 | 다중 노드 기본 엔진 | ① A8 (Automodel: Gemma 4·Qwen3.x 지원, HF 형식 그대로, 다중 노드. Bridge 의 Gemma 4 레시피는 E4B 하나뿐) | 다중 노드 dense·Gemma 는 **Automodel 기본**, Bridge 는 MoE(Qwen3-30B-A3B)에만. 9/30·S-4 의 「Bridge 기본」을 고침 | 설계 반영 |
| M8 | derive 에 LLM 이 필요한 일이 섞임 | ⑤ #21 | derive 는 결정적 변환만. 해석례 극성 추출, SFT 다시 쓰기처럼 LLM 이 필요한 것은 synth 로 | 설계 반영 |
| M9 | 심사 재현성 측정기의 담당 | ⑤ #20 | eval 에 둠(`eval judge-repro`). synth 는 심사 결과 산출물만 냄. 도구가 다른 도구를 직접 부르지 않음 | 설계 반영 |
| M10 | verifier 중복 | ① B6 (Gym: 같은 환경을 평가와 학습에 함께 씀) | derive 의 verifier 를 rl 보상과 eval 채점이 함께 쓰는 **Gym 호환 resource server** 로 | 설계 반영 |
| M11 | 이미지와 lock 의 충돌 | ⑤ #23 | lock 은 **이미지 단위**(`containers/<image>/uv.lock`). tool.toml 은 `[engines.<name>].image` | 설계·layout 반영 |
| M12 | hwp2md 분리의 근거 | ⑤ #36 | 유지합니다(D2-0005 사람 결정). 대신 「변환기가 무거움(LibreOffice)·실패 격리·형식별 정본 경로 판정」을 근거로 보충 | 기록 |

---

## 8. 운영

| # | 발견 | 근거 | 조치 | 상태 |
|---|---|---|---|---|
| O1 | **이 기계는 A100 PCIe 2장** | `nvidia-smi` 실측 | 연산 계획을 2장 기준으로 다시 짬. 8장 노드도 PCIe 이면 TP 를 2보다 크게 잡기 어려우므로 FSDP·DP 위주 | 사람 결정 Q2-001 |
| O2 | aarch64(GH200) 지원 근거 확인 | ① C1 (NGC manifest: nemo·automodel·curator·nemo-rl 모두 arm64+amd64) | 「확인 못 함」을 갱신. train-megatron·rl·curate 이미지는 NGC 다중 아키텍처 이미지를 바탕으로, 직접 빌드는 최소화. aarch64 빌드는 KISTI 배정 확정 뒤 | 설계 반영 |
| O3 | 오프라인 검증 | ① C2 | **네트워크를 끊고 tiny 사슬을 돌리는 smoke**, `HF_HUB_OFFLINE` 등 강제. GH200 번들은 `linux/arm64` 별도 | 설계 반영 |
| O4 | 연산 예산이 없음 | ⑤ #28 | P0 에 1쪽짜리 예산표(8B 기준 A100 GPU-h, 14B 이상은 외부 자원). 파일럿 뒤 갱신 | 계획 반영 |

---

## 9. 문서 정리 (⑤ 감사)

반영한 것:

- **설계 문서를 v2.1 로 다시 썼습니다.** 낡은 §9(이행 계획), §10·§11 의 v1 의존 문구, 「열한 곳」, `dsm` 이름, 출고·릴리스 문구를 정리했습니다. NeMo·OLMo 분석은 [`2026-10-14_nemo-olmo-modularity.md`](2026-10-14_nemo-olmo-modularity.md) 로 옮겼습니다.
- **열린 결정 번호를 통일했습니다.** 문서마다 달랐던 S-n·R-n·D-n 을 `docs/decisions/open.md` 의 Q2-NNN 한 체계로 모았습니다. 확정 결정은 D2-NNN 이 정본입니다.
- **판례 정본**: 「HF parquet 텍스트 + data_prec 메타 조인」으로 닫았습니다(D2-0010). 계획의 「data_prec 정본」과 「4중 dedup」은 삭제했습니다.
- **PII**: 「측정 + 고위험 패턴(주민번호·전화·계좌)만 결정적으로 마스킹」으로 닫았습니다(D2-0011). ※ 2026-10-15 범위 확장·serve 출력 필터(D2-0034).
- **v1 의존 완료 기준을 제거했습니다.** v1 대조 테스트는 v1 출력을 한 번 떠서 golden fixture 로 고정하고, v1 기준점 비교는 「선택 보고」로 내렸습니다.
- **일정을 다시 계산했습니다.** 계획 문서 §5 참고.
- **환경변수 이름**: `DSM_*` → `PMODEL_*`.

---

## 10. 과설계 축소 — 미루는 것 (D2-0012)

⑤ #34 와 ③ 결론을 함께 반영했습니다. **지금 만들지 않고, 조건이 생길 때 엽니다.**

| 미루는 것 | 여는 조건 |
|---|---|
| aarch64 이미지, megatron 엔진, slurm 실행기, airgap 번들 | KISTI GH200 배정 확정 |
| rl 엔진 비교 셋 | TRL 하나로 시작. 실측 병목이 생기면 |
| npy_mix 형식, OLMo-core 엔진 | 삭제 |
| Guardrails, 양자화 serve_bundle | 시연 요구가 생길 때. PoC 시연은 vLLM 만 |
| 도구별 SemVer·태그 릴리스·release workflow·문서 사이트·CITATION·SECURITY | 배포 전환 시. 지금은 단일 버전 + git sha |
| 장부 3개 분할 | 하나의 jsonl 에 `scope` 필드 |
| ~~pdf2md 엔진 3종 비교~~ | **무효**: D2-0016(MinerU 확정)·D2-0022(OCR 미사용)로 비교가 필요 없어짐. 한국어 충실도는 P1 수락 시험으로 측정 |
| OpenLineage·MLflow 내보내기, ngram_index | 필요가 생길 때 |
| Curator 엔진 | CPU MinHash 로 부족할 때 |

---

## 부록 — 갈래별 주요 출처

- **NeMo**: github.com/NVIDIA-NeMo/Nemotron (`steps/types.toml`, `steps/*/step.toml`, `steps/patterns/*.md`, `docs/nemo_runspec/artifacts.md`, `docs/runspec/v1/spec.md`, `docs/steps/airgap.md`, `docs/nemotron/super3/pretrain.md`) · Nemotron Nano 2 arXiv:2508.14444 · ChipNeMo arXiv:2311.00176 · Nemotron-CC arXiv:2412.02595 · NeMo Evaluator `docs/tutorials/quality-gate.mdx` · NeMo Skills `docs/pipelines/decontamination.md` · NeMo-RL·Curator·Automodel pyproject · NGC manifest
- **OLMo**: Olmo 3 arXiv:2512.13961 · OLMo 2 arXiv:2501.00656 · Tülu 3 arXiv:2411.15124 · DataDecide arXiv:2504.11393 · Signal and Noise arXiv:2508.13144 · OLMES arXiv:2406.08446 · OLMoTrace arXiv:2504.07096 · Delta Learning arXiv:2507.06187 · github.com/allenai/decon
- **외부 솔루션**: MLflow #10336 · sqlite.org/useovernet · DVC run-cache 문서·#8806 · Flyte·ZenML·Dagster 캐시·검사 문서 · OpenLineage object model · Inspect AI eval logs · lm-eval arXiv:2405.14782 · Data-Juicer Sandbox arXiv:2407.11784 · lakeFS 의 DVC 인수 공지
- **도메인 연구**: 2411.04118 · 2407.19584 · 2604.19394 · 2312.05934 · 2403.10131 · 2410.08731 · 2409.07431 · 2508.09494 · 2603.16177 · 2405.05904 · 2403.08763 · 2305.16264 · 2310.04799 · 2411.09012 · 2506.10947 · 2502.19655 · 2508.12281 · 2501.12948 · 2512.24572 · 2402.07234 · 2510.09426
  - ④ 갈래 보고서가 「기억에 기댐」으로 표시한 수치(Ibrahim 의 5%/25%, Me-LLaMA 혼합비 등)는 레시피 기본값으로만 쓰고, 파일럿으로 확정합니다.
