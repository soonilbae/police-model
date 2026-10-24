# 일반 분야 한국어 평가 벤치 — 추가 후보 (2026-10-24 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.
> 물음(조율자 전달, 사람 결정 D2-0209 ⑥): 지금 일반 분야 감시는 KMMLU-Redux(동의 대기)·koifeval·kosimpleqa(+긴 글 bpb)뿐이다. 한국어·한국 문화·추론·독해 쪽 추가 후보를 찾고, 무엇을 재나·문항 수·라이선스·내려받을 곳(판본 고정)·오염 위험·채점 방식을 정리한 뒤 추천 1~3개를 낸다. **내려받지 않음**(목록만 — HF·GitHub 메타데이터 API 와 카드 README 만 읽음).
> 저장소 안 선행: `docs/data/corpus-intake-2026-10-23_eval.md`(반입 7종 결과·공급망 규칙 「공개 14일 미만 리비전 금지」), `docs/research/2026-10-16_qa-utilization-prior-art.md` §13(KMMLU-Redux/Pro 초록), `docs/research/2026-10-22_related-work-by-stage.md`(HAE-RAE 초록), config `holdout.external_benchmarks`. 선례: 라이선스 표기가 없는 PAS 는 대상에서 뺐다(D2-0169 ④).
> 확인 수준: **카드** = HF 데이터 카드·API(sha·lastModified) · **본문**·**초록** = 논문 · **[미확인]**. ㉡ 원문에서 읽음 · [추론].

## 0. 맨 위 — 계획에 걸리는 것

1. **지금 일반 분야 감시에 「추론」·「한국어 언어 능력(문법·어휘)」 축이 없다.** koifeval 은 지시 따르기, kosimpleqa 는 사실 회상, KMMLU-Redux 는 기술 자격 지식을 잰다. 도메인 CPT 의 망각은 흔히 수학·추론에서 먼저 드러난다. 그래서 그 축을 하나씩 더하는 것이 추천의 뼈대다.
2. **KMMLU-Pro 는 「일반」이 아니다.** 2,822문항 중 696문항이 법률 자격(법무사 198·변호사 150·공인노무사 239·변리사 109)이다(본문 ㉡). 우리 CPT 가 이 점수를 올릴 수 있으니 망각 감시에 넣으면 망각을 가린다. 쓴다면 「외부 도메인 전이」 쪽이고, 라이선스·게이트도 Redux 와 같다(CC BY-NC-ND 4.0, 자동 승인 게이트 — API ㉡).
3. **CLIcK·HAE-RAE 1.0 은 라이선스 표기가 없다**(HF 카드·GitHub 저장소 모두 — API ㉡). PAS 선례(D2-0169 ④)를 따르면 대상에서 빠진다. CLIcK 에는 「한국 법」 범주와 9급 공무원 시험 문항도 들어 있어 도메인과 겹친다(카드 ㉡).
4. **Open Ko-LLM Leaderboard(Ko-H5·v2)는 시험셋이 모두 비공개다.** 논문에 「All datasets in the Open Ko-LLM Leaderboard2 are kept fully private」라고 적혀 있다(본문 ㉡). 내려받을 수 없고, 제출하려면 가중치를 공개해야 하니 우리 가중치 비공개 방침과 맞지 않는다 [추론].

## 1. 후보 표

| 후보 | 무엇을 재나 | 문항 수 | 라이선스(1차 출처) | 내려받을 곳 @ 판본 | 공개 시점·오염 위험 | 채점 |
|---|---|---|---|---|---|---|
| **KoBEST** (skt/kobest_v1, arXiv 2204.04541) | 한국어 이해 5과제: BoolQ(예/아니오 독해)·COPA(인과)·WiC(다의어)·HellaSwag(이어쓰기 상식)·SentiNeg(부정 감성) | 시험: BoolQ 1,404 · COPA 1,000 · WiC 1,260 · SentiNeg 397 · HellaSwag 카드 1,404(BoolQ 와 같은 값이라 카드 복붙 의심 — 실측 필요) ㉡ | **CC BY-SA 4.0**(카드 YAML) ㉡ — 평가·보관 가능, 고친 판을 배포하면 같은 조건 | HF `skt/kobest_v1` @`a5ea15e3ac77…`(2024-03-28) ㉡ | 2022 공개 → **높음**(최근 기반 모델 학습 자료에 들어갔을 가능성)[추론]. 같은 기반에서 갈래를 비교하니 차이 측정에는 영향이 작음 | 로그우도 다지선다(lm-eval `kobest`, `output_type: multiple_choice`) ㉡ |
| **HRM8K** (HAERAE-HUB/HRM8K) | 한국어·영어 수학 추론. KSM 1,428(한국 올림피아드·수능·임용 등) + 영어 벤치 번역 6,583(GSM8K·MATH·Omni-MATH·MMMLU) ㉡ | 8,011 ㉡ | **MIT**(카드) ㉡. 주의: KSM 의 수능 문항 저작권은 원 기관에 있음 [추론 — 사람 확인] | HF `HAERAE-HUB/HRM8K` @`c360cabf8d73…`(2025-02-14) ㉡ | 2025-01. 저자가 FineWeb-2 한국어 5,800만 문서에서 정확일치 0건이라고 보고 ㉡. 번역 부분은 원 영어 벤치 오염을 이어받음 [추론] | 생성 + 숫자 답 정확일치(lm-eval `hrm8k` 있음 ㉡) |
| **KoBALT-700** (snunlp/KoBALT-700, arXiv 2505.16125) | 한국어 언어 능력 24개 현상(통사·의미·화용·음운·형태), 난이도 3단계 ㉡ | 700(전문가 작성) ㉡ | **CC BY-NC 4.0**(카드) ㉡ — 비영리 평가는 가능 [추론], 우리 「평가·보관만」 기준(D2-0169)과 맞는지 사람 확인 | HF `snunlp/KoBALT-700` @`30c30a431066…`(2025-09-09) ㉡ | 2025-05. 표준 한국어 말뭉치와 바이그램 8.6%·트라이그램 0.7% 겹침(저자) ㉡ → **낮음** | 다지선다(생성 후 보기 추출) [미확인 — 저자 스크립트] |
| **KorNAT** (jiyounglee0523/KorNAT, ACL 2024 Findings) | 한국 상식(교과서·검정고시 자료) + 사회 가치(6,174명 설문 정답) ㉡ | 논문: 상식 약 6K · 가치 약 4K(초록) ㉡. 카드: 한국어 상식 10,000 · 가치 4,000 ㉡ — 수가 어긋남 [미확인] | **CC BY-NC 2.0**(카드) ㉡ | HF `jiyounglee0523/KorNAT` @`fdb8259ccbd7…`(**2026-08-19 수정** — 최근 바뀜, 고정 필수) ㉡ | 2024-02 → 중간~높음[추론]. 상식에 사회·정치·법 교과 내용이 섞여 도메인과 일부 겹칠 수 있음 [추론] | 다지선다 |
| KMMLU-Pro (LGAI-EXAONE, arXiv 2507.08924) | 전문 자격 14종 지식(법률 4·세무회계 3·감정평가 2·의약 5) ㉡ | 2,822 ㉡ | CC BY-NC-ND 4.0, 게이트(auto) ㉡ | HF `LGAI-EXAONE/KMMLU-Pro` @`e1567939724a…`(2025-08-14) ㉡ | 2025-07. 저자가 FineWeb2 대조 오염 0건 보고 ㉡ | 영점 CoT 생성 ㉡ |
| CLIcK (EunsuKim/CLIcK, LREC-COLING 2024) | 한국 문화 8범주(사회·전통·정치·경제·**법**·역사·지리·대중문화) + 언어 3범주 ㉡ | 1,995(초록) ㉡ | **표기 없음**(카드·GitHub `rladmstn1714/CLIcK` 모두) ㉡. 시험 원문(수능·TOPIK·9급 공무원·PSAT 등)을 재분류 ㉡ | HF @`d61627859645…`(2024-09-07) ㉡ | 2024-03 → 높음 [추론] | 로그우도 다지선다(lm-eval `click`) ㉡ |
| HAE-RAE Bench 1.0 (arXiv 2309.02706) | 표준어 명칭·외래어·희귀어·일반 상식·역사·독해(KLAT) 6과제 ㉡ | 1,538 ㉡ | **표기 없음**(카드·GitHub `HAE-RAE/HAE-RAE-BENCH`) ㉡ | HF `HAERAE-HUB/HAE_RAE_BENCH_1.0` @`d5082e9b46bd…`(2024-03-30) ㉡ | 2023-05 → 높음 [추론] | 로그우도 다지선다(lm-eval `haerae`, 단 경로는 `HAERAE-HUB/HAE_RAE_BENCH`) ㉡ |
| CSAT-QA (HAERAE-HUB/csatqa) | 수능 국어 독해 | 936 ㉡ | 카드: 「저작권은 한국교육과정평가원, **연구 목적으로만**」 ㉡ | HF @`61f92d2e08aa…`(2023-09-10) ㉡ | 2023 → 높음 | 다지선다 |
| Open Ko-LLM Leaderboard v1(Ko-H5)·v2 | v2: Ko-GPQA 198 · Ko-WinoGrande 1,267 · Ko-GSM8K 1,319 · Ko-EQ-Bench 171 · Ko-IFEval 494 · KorNAT 두 셋 · 무해성·도움 ㉡ | — | 시험셋 **비공개** ㉡ | 없음 | — | 서버 제출 |
| HAE-RAE Bench 2.0 | 날짜 이해·문맥 정의·속담·사칙연산·gsm8k_ko 등 묶음 ㉡ | 1K~10K(카드) | MIT(카드) ㉡ | HF @`87bf691006fb…`(2024-06-10) | 번역·합성 섞임 [미확인] | 혼합 | 

## 2. 추천

1. **HRM8K** — 일반 분야에 비어 있는 **추론** 축을 채운다. 라이선스가 명시돼 있고(MIT), 8,011문항이라 신뢰구간이 좁으며, 숫자 정답이라 채점이 결정적이다. 다만 수능 출처 문항의 권리는 사람이 확인해야 한다.
2. **KoBEST** — **한국어 이해** 축. 명시 라이선스(CC BY-SA 4.0)에 로그우도 채점이라 기반 모델에서 SFT 없이 바로 잴 수 있다. 공개가 오래돼 오염 위험이 높지만, 같은 기반의 갈래 차이를 재는 용도에는 영향이 작다.
3. (선택) **KoBALT-700** — 오염이 가장 낮은 **언어 능력** 축이다. 700문항이라 검출력이 약하고 비영리 라이선스라서, 보조 지표로만 쓰고 사람 확인을 거친다.

넣지 않을 것: KMMLU-Pro(법률이 섞여 망각을 가림 — 넣는다면 도메인 전이로), CLIcK·HAE-RAE 1.0(라이선스 없음 — PAS 선례), Open Ko-LLM(비공개), CSAT-QA(연구 목적 한정 표기, 오래됨).

```
── 사람이 정할 것 [1] ──
  변수      : 일반 능력 유지 감시(외부 벤치 목록)에 무엇을 더할지
  지금 값   : KMMLU-Redux(동의 대기)·koifeval·kosimpleqa + 긴 글 bpb
  후보      : ① 더하지 않음 — 추론·언어 능력 망각을 놓칠 수 있음
              ② HRM8K + KoBEST — 추론·한국어 이해 축 추가, 둘 다 명시 라이선스
              ③ ② + KoBALT-700(보조) — 언어 능력까지, 비영리 라이선스 확인 필요
  선행 연구 : 저장소 안 docs/data/corpus-intake-2026-10-23_eval.md / 저장소 밖 각 카드(§1)
  영향      : 망각 안전장치 묶음의 구성·평가 시간(HRM8K 는 생성 채점이라 가장 오래 걸림)·반입 작업 1회
  추천      : ② — 지금 비어 있는 두 축을 라이선스 걱정 없이 채운다
  되돌리기  : 예 — 목록에서 빼면 됨(반입은 평가 전용 보관)
```

## 3. 공급망 메모

- 판본 고정 값은 위 표의 HF API `sha` 다(2026-10-24 조회). 모두 공개된 지 14일이 넘었다. KorNAT 은 2026-08-19 에 수정됐으니 반입할 때 바뀐 내용을 확인한다.
- 받지 않았다. 읽은 것은 HF API JSON·카드 README·GitHub 저장소 메타데이터뿐이며, 작업 영역 밖 임시 디렉터리에서 읽었다.

## 4. 출처 (조회 2026-10-24)

- KoBEST https://huggingface.co/datasets/skt/kobest_v1 · https://arxiv.org/abs/2204.04541
- HRM8K https://huggingface.co/datasets/HAERAE-HUB/HRM8K
- KoBALT-700 https://huggingface.co/datasets/snunlp/KoBALT-700 · https://arxiv.org/abs/2505.16125
- KorNAT https://huggingface.co/datasets/jiyounglee0523/KorNAT · https://arxiv.org/abs/2402.13605
- KMMLU-Redux/Pro https://arxiv.org/abs/2507.08924 · https://huggingface.co/datasets/LGAI-EXAONE/KMMLU-Pro
- CLIcK https://huggingface.co/datasets/EunsuKim/CLIcK · https://arxiv.org/abs/2403.06412 · https://github.com/rladmstn1714/CLIcK
- HAE-RAE Bench https://huggingface.co/datasets/HAERAE-HUB/HAE_RAE_BENCH_1.0 · https://github.com/HAE-RAE/HAE-RAE-BENCH · https://arxiv.org/abs/2309.02706
- CSAT-QA https://huggingface.co/datasets/HAERAE-HUB/csatqa
- Open Ko-LLM Leaderboard2 https://arxiv.org/abs/2410.12445
- lm-evaluation-harness 과제 목록 https://github.com/EleutherAI/lm-evaluation-harness/tree/main/lm_eval/tasks
