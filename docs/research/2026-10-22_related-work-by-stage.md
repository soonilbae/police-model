# 단계별 선행 연구 비교 — 논문 관련 연구 절 대비 (2026-10-22 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 작성: 2026-10-22 · 조사 역할(횡단)
- 물음: 「공개 한국어 경찰·법률 자료가 제한된 환경에서, 9B 급 모델의 CPT 는 같은 모델에 SFT·RAG 를 적용한 경우보다 어떤 능력·예산 조건에서 추가 이득을 주는가」(검토 `review-1021.md` §1, 대응 `docs/reviews/2026-10-22_research-review-response.md` H1). 하위 질문 셋: ① 같은 SFT 아래 CPT 의 증분 효과 ② 이득이 나타나는 곳(원천 지식 습득 · 시점 분리 미지 사건 · 제공 근거 활용 — D2-0125) ③ 비용·망각·모델 간 재현.
- 먼저 본 저장소 문서: `docs/research/2026-10-22_source-knowledge-vs-contamination.md`(오염 단위 근거), `2026-10-16_qa-utilization-prior-art.md`(평가·RLVR·안전 선행), `2026-10-16_open-corpora-survey.md`(말뭉치·라이선스), `2026-10-14_stop-rule.md`·`2026-10-17_stop-rule-plan.md`(파일럿 판정), `2026-10-14_design-review.md`(설계 근거). 거기 있는 것은 다시 검색하지 않고, 이 문서에서 쓰는 것만 확인 수준을 다시 적었다.
- **확인 수준**: 「본문 확인」 = 이번에 본문(대개 arXiv HTML 판)을 읽음 · 「초록 확인」 = 초록·학회 목록만 · 「미확인」 = 확인 못 함. 학회판과 arXiv 판이 다를 수 있다(예: DCLM 은 학회판 MMLU 63%·2T, arXiv 최신판 64%·2.6T). 수치는 모두 ㉡(원문에서 읽은 값)이고, 우리 수치는 정본(config·계획서)을 가리킨다.

---

## 0. 맨 위 — 우리 계획을 바꿔야 할 것

1. **「CPT + 되새김 + 감쇠 구간 지시 혼합 + SFT + 선호학습」 결합은 신규성이 아니다.** SaulLM-54B/141B(NeurIPS 2024)가 법률 CPT 에 일반 되새김 약 2%·수학 약 5%·Super-NaturalInstructions·FLAN 을 섞고 법률 지시학습·선호 정렬까지 했다(본문 확인). Mix-CPT(ICLR 2025)는 지시·정렬 데이터를 CPT 에 섞고 「같은 SFT·DPO」 대조를 뒀다(본문 확인). 한국어 법률에는 LegalMidm(KT Mi:dm 2.0 11.5B, ICLR 2026 DATA-FM 워크숍)이 이미 있다. 이 셋을 관련 연구에 반드시 놓고 차이를 적어야 한다.
2. **이번 조사에서 실제로 비어 있던 칸은 하나다.** 한국어 법률에서 「같은 출발점 M0 / M0→SFT / M0→CPT→같은 SFT」 × 「닫힌 책 / 같은 RAG / 정답 근거 제공」을 다 채운 연구는 찾지 못했다. Chen et al.(ACML 2025, 대만 법률)은 CPT 없는 대조도 RAG 도 없다(본문 확인). KBL 은 RAG 를 쟀지만 학습은 하지 않았다. 따라서 **이 표가 논문의 중심 기여**이고, H4 ①(평가 칸 전부 + 학습 갈래는 9B 한 번)을 사실상 필수로 만든다.
3. **감쇠 구간 지시 7%(config `cpt.instruction_mix_ratio`)가 있으면 「도메인 원문 효과」라고 부를 수 없다.** Mix-CPT·AdaptLLM·Instruction Pre-Training·Physics of LMs 3.1 이 모두 「CPT 중 지시·QA 형식 노출이 지식을 꺼내는 능력을 올린다」고 보고한다. 순수 CPT 갈래를 9B 에서 한 번 돌리거나, 주장을 「CPT 기반 혼합 레시피의 효과」로 낮춘다(H4).
4. **규칙 파생(P4a)은 「합성 대신」이 아니라 「합성 없이」로만 주장할 수 있다.** 합성 갈래(P4b)가 보류라 「규칙 파생이 LLM 합성보다 낫다」는 비교가 없다. 원문에서 규칙(정규식)으로 과제를 캐는 방법은 AdaptLLM(ICLR 2024, 법률 포함)이 이미 했다.
5. **RLVR 은 같은 문항·정답의 추가 SFT 갈래 없이는 주장할 수 없다**(Spurious Rewards ICML 2026, SFT Memorizes RL Generalizes ICML 2025). 지금 통제 갈래(config `rl.control_arms`: 무작위·형식 보상·Gemma 교차)에 「같은 데이터 SFT」를 더해야 한다(H9 와 같은 방향).
6. **12B·31B 를 LoRA 로 돌리면 크기 효과와 학습 방식 효과가 섞인다**(LoRA Learns Less and Forgets Less, TMLR 2024). H2 ① 의 「핵심 비교만 재확인」도 학습 방식을 맞추거나 「방식이 다름」을 결론 문장에 적어야 한다.

새 사람 결정은 없다. 위 여섯 가지는 이미 열린 H1·H2·H4·H9 의 근거를 보강한다(§7).

## 0.1 가장 중요한 발견 셋

1. **빈 칸이 진짜 있다** — 「같은 SFT·같은 RAG 아래 남는 CPT 이득」을 한국어 법률에서 잰 연구는 없었다. 가장 가까운 정량 근거는 영어 단일 데이터(QuALITY)의 EntiGraph: Base+RAG 60.35% 대 EntiGraph CPT+RAG 62.60%(+2.25%p, Llama 3 8B, 원천 1.3M 토큰 → 합성 455M 토큰)이다. 우리 조건(한국어·법령·판례·9B·합성 없음)은 다르므로 이 값은 우리 기대치가 아니다.
2. **「CPT 가 안 듣는다」는 결과도 선행 연구와 맞는 결과다** — 의료 특화 LLM 7종 재검증(Jeong et al., EMNLP 2024)에서 3-shot 기준 기반 모델보다 낫던 경우는 12.1%, 비김 49.8%, 유의하게 나쁨 38.2% 였다. 같은 프롬프트 최적화와 불확실성 계산을 넣으면 결론이 바뀐다. Chen et al.(ACML 2025)도 「도메인 지식은 오르지만 과제별 이득은 고르지 않다」고 했다. 따라서 결론이 0 이거나 음수여도 논문이 된다. 단 공정 비교 장치를 다 보고해야 한다.
3. **한국어 법률 RAG 이득 자체가 작다** — KBL(EMNLP Findings 2024): GPT-4 닫힌 책 지식 평균 72.0 → 판례+법령 BM25 RAG 75.3(+3.3), 2024 변호사시험 48.1 → 49.7(+1.6), 공법은 모든 색인에서 하락. Claude 계열은 RAG 이득이 없거나 음수였다(-2.1~+0.1). 「RAG 로 따라잡힌다」는 일반 결론(Ovadia EMNLP 2024)이 한국어 법률에서는 그대로 성립하지 않을 수 있다. 이 차이를 재는 것이 우리 질문의 값어치다.

---

## 1. 데이터 정제·중복 제거 (P1–P2)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Lee et al., *Deduplicating Training Data Makes Language Models Better*, ACL 2022 ([arXiv 2107.06499](https://arxiv.org/abs/2107.06499)) | C4 등에 근접 중복이 많고(61단어 문장 하나가 6만 회 이상), dedup 하면 암기 출력이 약 10배 줄고 같은 정확도에 더 적은 스텝. 평가셋의 4% 이상이 학습과 겹침 | 초록 |
| Penedo et al., *The FineWeb Datasets*, NeurIPS 2024 D&B ([proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/370df50ccfdf8bde18f8f9c2d9151bda-Abstract-Datasets_and_Benchmarks_Track.html), [arXiv 2406.17557](https://arxiv.org/abs/2406.17557)) | CC 96 스냅숏 15T 토큰, 교육성 분류기로 고른 FineWeb-Edu 1.3T. dedup·필터 선택을 소규모 학습으로 하나씩 제거 실험 | 초록 |
| Soldaini et al., *Dolma*, ACL 2024 ([arXiv 2402.00159](https://arxiv.org/abs/2402.00159)) | 3T 토큰 영어 말뭉치 + 정제 도구 공개, 중간 단계 말뭉치로 실험 | 초록 |
| Li et al., *DataComp-LM*, NeurIPS 2024 D&B ([proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/19e4ea30dded58259665db375885e412-Abstract.html)) | 240T 토큰 풀, 412M~7B 통제 실험. 모델 기반 필터가 핵심 | 초록 |
| Gururangan et al., *Don't Stop Pretraining*, ACL 2020 ([arXiv 2004.10964](https://arxiv.org/abs/2004.10964)) | 4개 도메인·8과제에서 도메인 적응 사전학습(DAPT)과 과제 적응(TAPT)이 모두 이득 | 초록 |
| Hwang et al., *LBOX OPEN*, NeurIPS 2022 D&B ([arXiv 2206.05224](https://arxiv.org/abs/2206.05224)) | 한국 판례 147k(약 259M 토큰) 말뭉치와 분류·판결 예측·요약 과제 | 초록 |

**비교.** 같음 — 근사 중복 제거(MinHash), 원천별 필터, 손실 장부. 다름 — 대규모 웹 필터가 아니라 **작은 도메인 말뭉치**(법령·판례·행정규칙·KCI)의 원천 간 겹침 측정(판례 정본 ↔ AI Hub 판결서)과 별표·서식 정리가 중심이다. 빈 곳 — 한국어 행정규칙·별표 정제의 공개 선례는 찾지 못했다. **선행 연구 없음 — 우리가 처음 정하는 값**(별표 처리 규칙·판례 감축 비율).
**논문 함의.** 정제 방법 자체는 기여로 내세우지 않는다. 보고할 것: 원천별 raw → 적격 → dedup → 선택 토큰(손실 장부), dedup 매개변수(밴드·행·임계), 원천 간 겹침 비율. 주장 가능: 「한국어 경찰·법률 공개 원천의 구성과 겹침을 처음 정량 보고」(데이터 카드 수준). 주장 불가: 새 dedup·필터 방법.

## 2. 오염 통제·보존 평가 설계 (P3·P5)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Sainz et al., *NLP Evaluation in trouble*, Findings EMNLP 2023 ([arXiv 2310.18018](https://arxiv.org/abs/2310.18018)) | 오염을 지침·원문·주석 오염으로 나눔. 평가 라벨의 주석 오염이 가장 해로움 | 본문(저장소 10-22 문서) |
| Lewis et al., *Question and Answer Test-Train Overlap*, EACL 2021 ([ACL](https://aclanthology.org/2021.eacl-main.86/)) | 오픈 도메인 QA 3종에서 시험 질문 약 30%가 학습에 근접 패러프레이즈, 답 60~70% 겹침, 반복·비반복 문항 성능 차 평균 61% | 초록 |
| Oren et al., *Proving Test Set Contamination in Black-Box LMs*, ICLR 2024 ([proceedings](https://proceedings.iclr.cc/paper_files/paper/2024/hash/46e624c244cff669223d488defd4e835-Abstract-Conference.html)) | 교환가능성 가정 아래 정본 순서 대 섞은 순서 우도 비교. 약 1,000 문항 셋에서 검출, 위양성 보장 | 초록 |
| Golchin & Surdeanu, *Time Travel in LLMs*, ICLR 2024 ([arXiv 2308.08493](https://arxiv.org/abs/2308.08493)) | 데이터셋명·분할명을 준 「유도 지시」로 이어쓰기 → 문항·분할 단위 오염 판정, 전문가 판정과 92~100% 일치 | 초록 |
| White et al., *LiveBench*, ICLR 2025 ([arXiv 2406.19314](https://arxiv.org/abs/2406.19314)) | 매월 최신 출처로 문항을 갱신해 시점으로 오염을 줄임 | 초록 |
| Oh et al., *KCL*, EACL 2026 short ([ACL](https://aclanthology.org/2026.eacl-short.17/)) | 문항마다 근거 판례를 붙여 지식과 추론을 분리. MCQA 283(판례 1,103)·Essay 169(판례 550, 루브릭 2,739) | 초록 |
| Medvedeva & McBride, NLLP 2023 ([ACL](https://aclanthology.org/2023.nllp-1.9/)) | 판결 예측 논문 150여 편 중 약 7%만 실제로 「결정 전 정보로 예측」을 함 | 초록 |

**비교.** 같음 — 통제 단위를 「원천 문서」가 아니라 「평가 문항과 그 변형」으로(D2-0125, Sainz·Lewis 와 맞음). 시점 분리(LiveBench, KBL 의 2024 변호사시험)와 근거 제공(KCL)도 선례가 있다. 다름 — 세 종류 평가(원천 지식 습득 / 시점 분리 미지 사건 / 근거 활용)를 **한 학습 비교 안에서** 나란히 재는 구성. 빈 곳 — 한국 경찰시험 기출의 오염 검사 선례는 없다.
**논문 함의.** 돌릴 것: 세 종류 각각에서 M0·SFT·CPT+SFT 비교, 오염 탐침 양성분을 뺀 민감도(H6 ①). 보고할 것: 문항별 노출 표지(질문 노출·근거 노출), 시점 분리 기준일과 각 출발 모델의 공개 컷오프, 탐침의 가정(Oren 의 교환가능성). 주장 가능: 「원천은 학습하고 문항만 막는 설계에서 지식 습득과 미지 사건을 분리 측정」. 주장 불가: 탐침 결과를 「오염 없음」의 증명으로 쓰는 것, 115 쟁점 과제를 「추론」으로 부르는 것.

## 3. 규칙 파생 학습 데이터 (P4a — 합성 보류)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Cheng et al., *Adapting LLMs to Domains via Reading Comprehension* (AdaptLLM), ICLR 2024 ([arXiv 2309.09530](https://arxiv.org/abs/2309.09530)) | 원문에 **정규식 규칙**으로 요약·단어→문장·NLI·상식·패러프레이즈·이어쓰기 과제를 붙여 CPT. 법률(FreeLaw 16.7B 토큰, LLaMA-7B): 기반 34.2 → 원문 DAPT 35.0 → AdaptLLM 38.5. 원문만 학습하면 질의응답 능력이 떨어짐. 일반 지시 1:1 혼합 | 본문 |
| Niklaus et al., *LawInstruct*, Findings NAACL 2025 ([ACL](https://aclanthology.org/2025.findings-naacl.7/)) | 기존 법률 데이터셋 58종(17개 관할·24개 언어·약 1,200만 예)에 지시문을 손으로 붙임. Flan-T5 → LegalBench 전 크기에서 상승, base 크기 약 +15점(상대 50%), MMLU 하락 없음 | 초록 |
| Longpre et al., *The Flan Collection*, ICML 2023 ([arXiv 2301.13688](https://arxiv.org/abs/2301.13688)) | 템플릿·과제 균형, 0-shot·few-shot·CoT 혼합이 2%+ 이득 | 초록 |
| Hwang et al., LBOX OPEN(§1) | 판결문에서 라벨을 결정적으로 추출한 한국 법률 과제 | 초록 |

**비교.** 같음 — 사람 저작 원천에서 코드로 과제를 만듦(AdaptLLM·LawInstruct·LBOX). 다름 — 정답을 코드가 검증한다(조문 ID+조·항·호 정규화, 극성 균형, 주문 재생성 라벨). 그리고 AdaptLLM 은 파생 과제를 **CPT** 에, 우리는 주로 **SFT·RL·선호**에 넣는다. 빈 곳 — 한국 법령 조문번호·쟁점 극성 같은 「검증기 붙은 법률 파생 과제」의 선례는 찾지 못했다.
**논문 함의.** 돌릴 것: 파생 과제 포함·제외 SFT(같은 업데이트 예산). 보고할 것: 과제별 정답 추출 검증률, 감사 오류율(Wilson 구간). 주장 가능: 「LLM 생성 없이 만든 검증 가능한 한국 법률 학습 과제와 그 효과」. 주장 불가: 「합성보다 낫다」(합성 갈래 없음), 「규칙 파생이 새 방법」(AdaptLLM).

## 4. 합성·지식 증강 (P4b — 보류)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Yang et al., *Synthetic continued pretraining* (EntiGraph), ICLR 2025 oral ([arXiv 2409.07431](https://arxiv.org/abs/2409.07431)) | QuALITY 원천 1.3M 토큰 → GPT-4-turbo 로 455M 토큰 생성, Llama 3 8B CPT(2 epoch, RedPajama 되새김). 닫힌 책 39.49% → 56.22%. 원문 CPT 는 기반보다 나쁨. RAG: 60.35 → 62.60 | 본문(일부) |
| Allen-Zhu & Li, *Physics of LMs 3.1*, ICML 2024 ([PMLR](https://proceedings.mlr.press/v235/allen-zhu24a.html)) | 합성 전기 데이터. 표현 다양화 없이 학습하면 지식이 저장돼도 꺼내지 못함(지시학습 뒤에도 0% 가능). 사전학습에 지시 데이터를 섞으라고 권함 | 초록 |
| Ovadia et al., *Fine-Tuning or Retrieval?*, EMNLP 2024 ([ACL](https://aclanthology.org/2024.emnlp-main.15/)) | 비지도 미세조정(CPT 꼴) 대 RAG: RAG 가 일관되게 우세, 같은 사실의 여러 표현이 도움 | 초록 |
| Jiang et al., *Instruction-tuned LMs are Better Knowledge Learners* (PIT), ACL 2024 ([ACL](https://aclanthology.org/2024.acl-long.296/)) | 문서 perplexity 가 낮아도 질문에 답 못함. 질문 형식을 먼저 익히는 순서로 +17.8% | 초록 |
| Maini et al., *Rephrasing the Web* (WRAP), arXiv 2024 ([arXiv 2401.16380](https://arxiv.org/abs/2401.16380)) | 웹 문서를 지시 모델로 재서술해 섞음. 약 3배 빠른 학습 | 초록(학회판 미확인) |
| Lin et al., *Learning Facts at Scale with Active Reading*, arXiv 2025 ([arXiv 2508.09494](https://arxiv.org/abs/2508.09494)) | 자기 생성 학습 전략으로 8B 전문 모델. SimpleQA 위키 하위셋 66%(일반 미세조정 대비 상대 +313%) | 초록 |

**비교.** 우리는 합성을 보류했다(D2-0050). 이 문헌들이 말하는 것은 「원문을 한 번 읽히는 CPT 는 지식을 잘 꺼내지 못한다」이다. 그래서 **합성 없는 CPT 이득이 작거나 0 일 위험**이 선행 연구로 예견돼 있다. 우리 쪽 완화책은 법령·행정규칙 반복(epoch ×2 대 ×4 probe)과 감쇠 구간 지시 혼합이다.
**논문 함의.** 보고할 것: 합성이 없다는 사실과 그 이유(검증 불가·권리·v1 교훈). 주장 가능: 「합성 없이 공개 원문만으로 얻는 CPT 이득의 크기」(하한 성격). 주장 불가: 「합성은 필요 없다」. 결과가 작으면 「합성·재서술이 다음 변수」라고 적는다.

## 5. 혼합·되새김·탐색 실험 (P6)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Ibrahim et al., *Simple and Scalable Strategies to Continually Pre-train LLMs*, TMLR 2024 ([arXiv 2403.08763](https://arxiv.org/abs/2403.08763)) | LR 재가열 + 재감쇠 + 이전 데이터 되새김으로 처음부터 재학습과 같은 손실. 405M(영→영, 영→독), 10B(약한 이동) | 초록 |
| Que et al., *D-CPT Law*, NeurIPS 2024 ([arXiv 2406.01375](https://arxiv.org/abs/2406.01375)) | 혼합 비율·모델 크기·데이터 크기로 일반·도메인 성능을 예측하는 CPT 스케일링 법칙, 6개 도메인 | 초록 |
| Blakeney et al., *Does your data spark joy?*, arXiv 2024 ([arXiv 2406.03476](https://arxiv.org/abs/2406.03476)) | 7B·1T 토큰 학습 말미 도메인 업샘플링. 학습의 10~20% 구간이 균형점. MMLU +6.90 등. 말미 구간 제거 실험으로 데이터별 기여 추정 | 초록 |
| OLMo et al., *2 OLMo 2 Furious*, COLM 2025 ([arXiv 2501.00656](https://arxiv.org/abs/2501.00656)) | 감쇠 구간 전용 혼합(Dolmino Mix 1124)이 여러 벤치를 올림 | 초록 |
| Magnusson et al., *DataDecide*, ICML 2025 ([arXiv 2504.11393](https://arxiv.org/abs/2504.11393)) | 25개 말뭉치·최대 1B·100B 토큰. 150M 한 크기 순위가 1B 승자를 약 80% 맞힘 | 초록 |
| Baek et al., *The Finetuner's Fallacy*, arXiv 2026 ([arXiv 2603.16177](https://arxiv.org/abs/2603.16177)) | 작은 도메인 데이터를 미세조정용으로 아끼지 말고 사전학습에 반복해 섞으면 최대 1.75배 토큰 절약, 망각 감소(ChemPile 등, 처음부터 학습) | 초록 |

**비교.** 같음 — 되새김 비율 probe(config `cpt.replay_ratio` 와 probe 15%·30%), 감쇠 구간 지시 혼합, 짧은 anneal 로 데이터 효과 보기. 다름 — 이 연구들은 대부분 처음부터 학습하거나 영어·코드·수학이다. 한국어 법률 9B 에서 되새김 비율을 잰 선례는 없다. 빈 곳 — 탐색 실험(짧은 학습)의 순위가 9B 본 학습 순위를 맞히는지는 DataDecide(≤1B, 처음부터) 밖의 조건이다.
**논문 함의.** 돌릴 것: 갈래 비교는 **총 학습 토큰 고정**(검토 대응 W7), 무작위 대조 갈래 포함. 보고할 것: 실현 되새김 비율(빈 코드 몫 때문에 명목과 다름 — 데이터 계획 2판 §4.7), probe 결과표 전체(진 갈래 포함). 주장 가능: 「한국어 법률 CPT 의 되새김·반복·KCI 대체 효과(H7)」를 고정 예산에서 잼. 주장 불가: 스케일링 법칙(점이 너무 적음).

## 6. 파일럿·중단 규칙·통계 (P7.5)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Guo et al., *Efficient Domain Continual Pretraining by Mitigating the Stability Gap*, ACL 2025 ([ACL](https://aclanthology.org/2025.acl-long.1578/)) | 의료·법률 CPT 초반 성능 하락 후 회복(안정성 격차). OpenLlama-3B 의료 평균 36.2 → 40.7(원래 예산의 40%) | 초록 |
| Heineman et al., *Signal and Noise*, arXiv 2025 ([arXiv 2508.13144](https://arxiv.org/abs/2508.13144)) | 30 벤치·375 모델. 신호 대 잡음 비가 높은 벤치가 소규모 결정에 믿을 만함. 체크포인트 평균이 잡음을 줄임 | 초록 |
| Bowyer et al., *Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints*, ICML 2025 position ([arXiv 2503.01747](https://arxiv.org/abs/2503.01747)) | 작은 벤치에서 CLT 신뢰구간이 불확실성을 크게 과소추정 | 초록 |
| Miller, *Adding Error Bars to Evals*, arXiv 2024 ([arXiv 2411.00640](https://arxiv.org/abs/2411.00640)) | 평가 문항을 모집단 표본으로 보는 통계 공식(두 모델 차이·실험 계획) | 초록 |
| Sälevä et al., *Beyond statistical significance*, IJCNLP-AACL 2025 ([ACL](https://aclanthology.org/2025.ijcnlp-long.125/)) | 모델 쪽·데이터 쪽 변동 중 하나만 보면 반복 실험 변동을 크게 과소추정 | 초록 |
| DataDecide(§5) | 작은 실험으로 큰 실험 결정을 예측 | 초록 |

**비교.** 같음 — 묶음 단위 짝 bootstrap, 시드별 결과, 작은 표본 경고. 다름 — **파일럿 결과로 본 CPT 를 계속할지 사전 등록 규칙으로 판정**하는 구성. 빈 곳 — 「CPT 파일럿 이득이 최종 이득의 몇 %인가」는 **선행 연구 없음**. 60% 환산(옛 ρ)은 근거가 없고, 안정성 격차 때문에 초기 체크포인트는 이득을 과소평가할 수 있다(H3 ① 과 같은 결론).
**논문 함의.** 보고할 것: 사전 지정 체크포인트의 학습 곡선(초기 하락 포함), 최소 검출 효과 표(기출 300 의 반폭 약 5.1%p — 검토 대응 §1 검산), 「악화」 판정. 주장 가능: 「사전 등록한 중단 규칙과 그 작동특성」(방법론 기여, 작음). 주장 불가: 파일럿 비율로 최종 이득을 예측했다는 것.

## 7. CPT 레시피 — 지시 혼합·안정성 격차 (P8)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Jiang et al., *Mix-CPT*, ICLR 2025 ([proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/cc721384c26c0bdff3ec31a7de31d8d5-Abstract-Conference.html)) | LLaMA3-8B. 도메인 원문(위키 약 4B·수학 0.7B·코드 1B 토큰)에 TULU-V2 전체(약 32.6만)·UltraFeedback(6.4만 쌍)을 템플릿 없이 섞어 CPT + logit swap 자기증류. 뒤에 소량(약 3%) SFT·DPO. 대조: 같은 SFT·DPO 만 / 도메인 CPT 후 같은 SFT·DPO | 본문(arXiv 판) |
| Colombo et al., *SaulLM-54B & SaulLM-141B*, NeurIPS 2024 ([proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/ea3f85a33f9ba072058e3df233cf6cca-Abstract.html)) | Mixtral 기반 법률 CPT(표 합 520B 토큰, 웹 법률 400B 포함), 일반 되새김 약 2%·수학 약 5%·SNI·FLAN 혼합, text-dedup(임계 0.5), 이후 합성 법률 지시학습·선호 정렬 | 본문(arXiv 판) |
| Colombo et al., *SaulLM-7B*, arXiv 2024 ([arXiv 2403.03883](https://arxiv.org/abs/2403.03883)) | Mistral 7B, 영어 법률 30B+ 토큰 CPT + 법률 지시학습 | 초록 |
| Chen et al., *Continual Pre-Training is (not) What You Need in Domain Adaptation*, ACML 2025 ([PMLR](https://proceedings.mlr.press/v304/chen26a.html)) | 대만 법률 약 107B 토큰(대만법 56B·독일법 41B·자체 10B) 1 epoch, Llama-3-8B 계열 TAIDE 출발. CPT 없는 대조 없음, RAG 없음. 지시 모델은 기반보다 기출 A +3.6, DPO·ORPO 는 과제 C 를 9~10점 깎음 | 본문(arXiv 판) |
| Jang et al., *LegalMidm*, ICLR 2026 DATA-FM 워크숍 ([arXiv 2604.25297](https://arxiv.org/abs/2604.25297)) | 한국어 법률. Mi:dm 2.0 Base 11.5B. CPT·지시학습 모두에 일반 데이터를 넣으면 법률 성능↑·망각↓, 지시 데이터는 법률 전문가 + GPT-4o 조문 근거 합성 QA. KMMLU·HAERAE 유지 보고. CPT 유무·RAG 대조는 보고 안 된 것으로 보임 | 초록(세부는 제3자 요약 — 본문 미확인) |
| Biderman et al., *LoRA Learns Less and Forgets Less*, TMLR 2024 ([arXiv 2405.09673](https://arxiv.org/abs/2405.09673)) | 코드·수학, CPT 20B 토큰·IFT 약 10만. LoRA 는 전체 학습보다 덜 배우고 덜 잊음 | 초록 |
| Ibrahim et al.(§5), Guo et al.(§6) | LR 재가열·재감쇠·되새김, 초기 하락 후 회복 | 초록 |

**비교.** 같음 — 되새김 + 감쇠 구간 지시 혼합 + 이후 SFT(SaulLM-54B·Mix-CPT 와 같은 골격). 다름 — 한국어, 공개 원문만, 9B, 합성 없음, 원천 지식 습득·시점 분리·근거 활용을 나눠 잼. 빈 곳 — 한국어 법률에서 「같은 SFT 아래 CPT 유무」 대조를 보고한 연구는 찾지 못함(LegalMidm 본문은 미확인이라 단정하지 않는다).
**논문 함의.** 돌릴 것: 9B 에서 **순수 CPT 갈래**(지시 혼합 없음) 1회, CPT 없는 동일 SFT 대조(B0, 이미 계획). 보고할 것: 체크포인트 학습 곡선(안정성 격차), 일반 망각(KMMLU·HAE-RAE 등 — config 의 외부 벤치 목록), 학습 방식(전체/LoRA)·LR 일정·파일럿에서 이어 학습했는지. 주장 가능: 「한국어 경찰·법률 공개 자료에서 CPT 증분 효과의 크기와 그것이 RAG·근거 제공 뒤에도 남는지」. 주장 불가: Mix-CPT 의 재현(자기증류 없음), 「모델 크기가 효과를 바꾼다」(학습 방식이 다르면).

## 8. SFT 설계 — 일반 비율·손실 마스킹 (P9)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Gekhman et al., *Does Fine-Tuning LLMs on New Knowledge Encourage Hallucinations?*, EMNLP 2024 ([ACL](https://aclanthology.org/2024.emnlp-main.444/)) | 닫힌 책 QA 로 새 사실을 SFT 하면 느리게 배우고, 배운 만큼 환각이 선형 증가. 지식은 사전학습에서 옴 | 초록 |
| Dong et al., *How Abilities in LLMs are Affected by SFT Data Composition*, ACL 2024 ([ACL](https://aclanthology.org/2024.acl-long.12/)) | 수학·코드·일반 혼합. 일반 능력은 약 1,000건에서 포화, 데이터가 많으면 혼합 충돌, 비율보다 총량이 중요 | 초록 |
| Huerta-Enochian & Ko, *Instruction Fine-Tuning: Does Prompt Loss Matter?*, EMNLP 2024 ([arXiv 2401.13586](https://arxiv.org/abs/2401.13586)) | 짧은 응답 데이터에서 프롬프트 손실 가중 0.01~0.5 가 0 보다 나음, 긴 생성은 1.0 근처가 나음 | 초록 |
| Shi et al., *Instruction Tuning With Loss Over Instructions*, NeurIPS 2024 ([arXiv 2405.14394](https://arxiv.org/abs/2405.14394)) | 지시가 길고 응답이 짧거나 예가 적을 때 지시에도 손실을 주면 이득 | 초록 |
| Niklaus et al., LawInstruct(§3) | 법률 지시학습이 LegalBench 를 올리고 MMLU 를 떨어뜨리지 않음(Flan-T5) | 초록 |
| Lambert et al., *Tülu 3*, arXiv 2024 ([arXiv 2411.15124](https://arxiv.org/abs/2411.15124)) | 공개 SFT→DPO→RLVR 레시피, 평가 대비 학습 데이터 오염 제거 | 초록(학회판 미확인) |

**비교.** 같음 — 「아는 사실」 위주 SFT(Gekhman), 일반 데이터 혼합(config `sft.general_ratio`), 안전 3%. 다름 — 우리 도메인 SFT 는 짧은 답(조문번호·극성·스팬)과 긴 답(판결 요약)이 섞여 있어 Huerta-Enochian 의 「짧은/긴 응답」 구분이 그대로 걸린다. 빈 곳 — 한국어 법률 SFT 의 일반 비율을 잰 선례 없음(LegalMidm 은 포함 유무만 — 본문 미확인).
**논문 함의.** 돌릴 것: 핵심 비교에서 SFT 데이터·업데이트 예산·손실 마스킹·평가 프롬프트를 고정(검토 §2). 일반 비율은 진단 실험으로만. 보고할 것: 원천별 건수·입력 토큰·손실 응답 토큰·반복·잘림률(W7). 주장 가능: 없음(설계 통제 장치). 주장 불가: 「최적 일반 비율」.

## 9. 선호·RLVR 과 통제 (P10)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Shao et al., *Spurious Rewards: Rethinking Training Signals in RLVR*, ICML 2026 ([PMLR](https://proceedings.mlr.press/v306/shao26d.html)) | Qwen2.5-Math-7B, GRPO: 무작위 보상 MATH-500 +21.4, 정답 보상 +29.1. Llama3·OLMo2 에서는 효과 없음. 원인은 클리핑 편향이 기존 행동(코드 추론 65% → 90%+)을 키우는 것 | 초록 |
| Chu et al., *SFT Memorizes, RL Generalizes*, ICML 2025 ([PMLR](https://proceedings.mlr.press/v267/chu25c.html)) | 같은 과제에서 결과 보상 RL 은 규칙·시각 변형으로 일반화, SFT 는 암기. SFT 가 형식을 잡아야 RL 이 듦 | 초록 |
| *Reasoning or Memorization*(저자 미확인), arXiv 2025 ([arXiv 2507.10532](https://arxiv.org/abs/2507.10532)) | Qwen2.5 의 무작위 보상 이득 일부가 벤치 오염. 깨끗한 과제에서는 무효 | 초록(저장소 10-16 문서 경유) |
| Tülu 3(§8) | 검증 가능한 보상 RL(수학·지시 제약), 학습 프롬프트 오염 제거 | 초록 |
| Chen et al., ACML 2025(§7) | 대만 법률에서 DPO·ORPO 가 판결 예측 과제를 9~10점 깎음 | 본문 |

**비교.** 같음 — 무작위·형식 보상 통제, 다른 계열(Gemma) 교차, 숨긴 정답 셋 중단 조건. 다름 — 보상이 법률 정답(조문 집합 F1·극성·스팬)이다. 빈 곳 — **같은 문항·정답의 추가 SFT 갈래**가 지금 config 통제 갈래에 없다.
**논문 함의.** 돌릴 것: 9B 에서 RLVR 대 같은 데이터 SFT(같은 문항·업데이트 예산), 학습하지 않은 형식으로의 전이(H9 ①). 보고할 것: 통제 갈래 전부, 계열별 결과, 선호학습 뒤 과제별 하락(Chen 의 DPO 하락 선례). 주장 가능: 「법률 검증 보상 RLVR 이 같은 데이터 SFT 를 넘는지」(넘지 않아도 보고). 주장 불가: 「추론 능력 향상」(조문번호·극성은 회상·형식 과제).

## 10. 안전·과잉 거절 평가 (P11)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Röttger et al., *XSTest*, NAACL 2024 ([ACL](https://aclanthology.org/2024.naacl-long.301/)) | 안전한데 위험해 보이는 질문 250(10유형) + 대조 위험 질문 200 | 초록 |
| Cui et al., *OR-Bench*, ICML 2025 ([arXiv 2405.20947](https://arxiv.org/abs/2405.20947)) | 과잉 거절 프롬프트 약 8만 + hard 약 1천 + 독성 600, 32개 모델 | 초록 |
| Bianchi et al., *Safety-Tuned LLaMAs*, ICLR 2024 ([arXiv 2309.07875](https://arxiv.org/abs/2309.07875)) | LLaMA 미세조정에 안전 예시 3%(수백 건)로 안전성 크게 향상, 과하면 무해 질문 거절 | 초록 |
| Qi et al., *Fine-tuning Aligned LMs Compromises Safety*, ICLR 2024 oral ([arXiv 2310.03693](https://arxiv.org/abs/2310.03693)) | 적대 예시 10개로 GPT-3.5 Turbo 안전 해제, 무해 데이터 미세조정도 안전성 저하 | 초록 |
| Jin et al., *KoBBQ*, TACL 2024 ([arXiv 2307.16778](https://arxiv.org/abs/2307.16778)) | 한국 문화 맞춤 편향 QA, 268 템플릿·76,048 표본·12 범주 | 초록 |
| *SQuARe*(+KoSBi, NAVER), arXiv 2023 — 학회판 미확인 ([arXiv 2305.17696](https://arxiv.org/abs/2305.17696)) | 한국어 민감 질문 49k·수용/불가 응답 | 초록(저장소 10-16 문서 경유) |

**비교.** 같음 — 안전 3%(Bianchi), 과잉 거절과 유해 거절을 두 축으로(OR-Bench). 다름 — Qi 는 정렬된 모델을 미세조정해 안전이 깨지는 경우다. 우리는 Base 에서 출발하므로 맞는 비교는 「B0 대 B1(같은 SFT)의 안전·과잉 거절 차이」, 곧 CPT 가 안전 행동을 바꾸는가이다. 빈 곳 — **한국어 경찰 맥락 과잉 거절 벤치의 공개 선례 없음**.
**논문 함의.** 돌릴 것: 안전 지표를 B0·B1·최종 시스템 모두에. 보고할 것: 회피형 거절률 정의(신뢰성 벤치 ans3, 하위셋 한정), 거절 판정기 검증 결과. 주장 가능: 「경찰 맥락 과잉 거절셋」(사람 저작 — 공개하려면 권리 확인). 주장 불가: 「안전하다」(벤치 범위 밖).

## 11. 보고·재현 — 가중치 비공개·코드 공개 (P12)

| 선행 연구 | 한 일 | 확인 |
|---|---|---|
| Gebru et al., *Datasheets for Datasets*, CACM 2021 ([arXiv 1803.09010](https://arxiv.org/abs/1803.09010)) | 데이터셋 문서화 질문 목록 | 초록 |
| Mitchell et al., *Model Cards for Model Reporting*, FAT* 2019 ([arXiv 1810.03993](https://arxiv.org/abs/1810.03993)) | 모델 보고 양식 | 초록 |
| Biderman et al., *Lessons from the Trenches on Reproducible Evaluation of LMs*, arXiv 2024 ([arXiv 2405.14782](https://arxiv.org/abs/2405.14782)) | 평가 설정 민감도·재현성 문제와 권고(lm-eval 경험) | 초록 |
| Gu et al., *OLMES*, Findings NAACL 2025 ([arXiv 2406.08446](https://arxiv.org/abs/2406.08446)) | 프롬프트 형식·few-shot·정규화·과제 형식을 고정하는 평가 표준 | 초록 |
| Jeong et al., *Medical Adaptation of LLMs and VLMs: Are We Making Progress?*, EMNLP 2024 ([arXiv 2411.04118](https://arxiv.org/abs/2411.04118)) | 의료 LLM 7종 대 기반 모델 맞대결. 3-shot 우세 12.1%·비김 49.8%·열세 38.2%. 모델별 프롬프트 최적화·불확실성 계산이 결론을 바꿈 | 초록 |

**비교.** 같음 — 데이터 카드·모델 카드, 평가 설정 고정, 결과 장부. 다름 — 가중치 비공개 + AI Hub(재배포 금지)·KBL·KCL(비상업)·KMMLU-Redux(변형 금지) 문항 본문 공개 불가. 그래서 재현은 「코드 + 문항 ID + 예측 + 채점」까지다(검토 대응 W10). 빈 곳 — 가중치 비공개 도메인 모델의 재현 범위를 층으로 나눠 보고한 선례는 찾지 못했다.
**논문 함의.** 보고할 것: 세 층 재현 범위, 출발 모델 정확한 ID·revision, 접근 장부(gate_once·final_heldout 개봉 횟수), 시드 수와 측정하지 않은 분산. 주장 가능: 「절차 재현 가능」. 주장 불가: 「완전 재현 가능」, 「공개 모델」.

---

## 12. 요약표

| 단계 | 가장 가까운 연구 | 우리의 차이 | 필요한 기준선·보고 |
|---|---|---|---|
| P1–P2 정제 | Lee 2022 · FineWeb · LBOX OPEN | 작은 한국어 법률 원천 간 겹침·별표 정리 | 손실 장부, dedup 매개변수, 원천 간 겹침 |
| P3·P5 보존 평가 | Sainz 2023 · Lewis 2021 · KCL · LiveBench | 원천은 학습, 문항만 차단 + 세 종류 평가를 한 비교 안에 | 세 종류별 M0·SFT·CPT+SFT, 탐침 양성 제외 민감도, 시점 기준일 |
| P4a 규칙 파생 | AdaptLLM · LawInstruct | 정답을 코드가 검증, SFT·RL 에 투입 | 파생 포함/제외 SFT, 검증률·감사 오류 |
| P4b 합성(보류) | EntiGraph · Physics 3.1 · Ovadia | 합성 없음 | 「합성 없음」 명시, 결과는 하한으로 |
| P6 혼합 | Ibrahim · D-CPT · Blakeney · DataDecide | 한국어 법률 9B 되새김·반복·KCI 대체 | 총 토큰 고정 갈래 비교, 실현 비율, probe 전체표 |
| P7.5 파일럿 | Guo(안정성 격차) · Signal and Noise · Bowyer | 사전 등록 중단 규칙 | 학습 곡선, 최소 검출 효과, 악화 판정 |
| P8 CPT | SaulLM-54B · Mix-CPT · Chen ACML · LegalMidm | 같은 SFT·같은 RAG·근거 제공 대조 | 순수 CPT 갈래, B0, 망각, 학습 방식 |
| P9 SFT | Gekhman · Dong · Huerta-Enochian | 짧은·긴 답 혼합 도메인 SFT | SFT 고정 조건, 손실 토큰 명세 |
| P10 RL | Spurious Rewards · Chu · Tülu 3 | 법률 검증 보상 | 같은 데이터 SFT 갈래, 계열 교차, 선호학습 후 과제별 하락 |
| P11 안전 | XSTest · OR-Bench · Bianchi · Qi · KoBBQ | Base 출발, 경찰 맥락 과잉 거절 | B0 대 B1 안전 차이, 판정기 검증 |
| P12 보고 | Datasheets · Model Cards · OLMES · Jeong | 가중치·문항 본문 비공개 | 재현 세 층, 모델 ID·revision, 접근 장부 |

## 13. 주장할 수 있는 기여 / 피할 주장

**주장할 수 있는 것**
1. 한국어 경찰·법률 공개 자료에서 **같은 출발점·같은 SFT** 아래 CPT 증분 효과를 **닫힌 책 / 같은 RAG / 정답 근거 제공** 세 조건에서 잰 첫 비교(이번 조사 범위에서). 효과가 0 이어도 기여다.
2. 그 이득을 **원천 지식 습득 · 시점 분리 미지 사건 · 근거 활용**으로 나눈 평가 설계.
3. 합성 없이 공개 원문과 **코드 검증 파생 과제**만으로 얻는 이득의 크기(하한 성격).
4. 사전 등록 중단 규칙과 그 작동특성, 같은 GPU 시간 추가 SFT 와의 비용 비교(9B 한 번).
5. 경찰 맥락 과잉 거절셋과 한국 경찰·법률 원천 데이터 카드(공개 범위는 권리 확인 뒤).

**피할 주장**
- 「CPT→SFT→선호 파이프라인」, 「지시 혼합 CPT」, 「되새김」의 신규성(SaulLM-54B·Mix-CPT).
- 「규칙 파생이 LLM 합성보다 낫다」(비교 없음), 「규칙 파생이 새 방법」(AdaptLLM).
- 감쇠 구간 지시가 섞인 상태에서 「도메인 원문의 효과」.
- 「추론 능력 향상」(조문번호·쟁점 극성은 회상·형식 과제), 「경찰 현장 대응 능력」.
- 크기별 결과 차이를 「모델 크기 효과」로(LoRA·전체 학습이 섞이면).
- RLVR 이득을 같은 데이터 SFT·계열 교차 없이 보고하는 것.
- 「오염 없음」(탐침은 진단일 뿐), 「완전 재현 가능」.

## 14. 선행 연구가 이미 답한 위험 — 신규성으로 주장하면 안 되는 것

| 우리 물음 | 이미 나온 답 | 우리에게 남는 것 |
|---|---|---|
| 원문만 CPT 하면 지식이 들어가나 | 대체로 잘 꺼내지 못함, 다양한 표현·질문 형식 노출이 필요(Physics 3.1, PIT, EntiGraph, AdaptLLM: 원문 DAPT 는 질의응답 능력 저하) | 한국어 법률·합성 없음 조건에서의 크기 |
| RAG 가 CPT 를 이기나 | 일반 지식에서는 RAG 우세(Ovadia), CPT+RAG 가 소폭 더 나음(EntiGraph +2.25%p) | 한국어 법률에서 RAG 이득이 작다는 KBL 결과 아래 CPT 가 남는지 |
| 도메인 CPT 가 모든 법률 과제를 올리나 | 아님 — 지식은 오르나 과제별로 고르지 않음(Chen ACML 2025) | 어느 종류(지식/미지 사건/근거)에서 오르는지 |
| 도메인 모델이 기반 모델을 이기나 | 공정 비교 시 대부분 못 이김(Jeong EMNLP 2024, 의료) | 같은 프롬프트 예산 비교(중단 규칙 문서에 이미 반영) |
| CPT 초반 하락 | 안정성 격차로 설명됨(Guo ACL 2025) | 초기 체크포인트로 판정하지 않는 규칙 |
| 무작위 보상 이득 | 모델 계열에 따라 거짓 이득(Spurious Rewards) | 통제 갈래 결과 보고만 |
| 안전 예시 몇 %면 되나 | 약 3%(Bianchi, LLaMA 영어) | 한국어·Base 출발 조건에서 확인 |

## 15. 채택하지 않은 것

- **DISC-LawLLM**([arXiv 2309.11325](https://arxiv.org/abs/2309.11325), 중국 법률, 초록): LLM 재작성 SFT 라 우리 합성 보류와 맞지 않고, 학회판을 확인하지 못했다. 관련 연구에 한 줄로만 둔다.
- **LawBench**(EMNLP 2024, [ACL](https://aclanthology.org/2024.emnlp-main.452/), 초록): 중국 법률 20과제 평가. 우리 단계 비교의 직접 선례가 아니라 평가 관행 참고로만 쓴다.
- **Instruction Pre-Training**(Cheng et al., EMNLP 2024, [arXiv 2406.14491](https://arxiv.org/abs/2406.14491), 초록): 지시 합성기(LLM)로 2억 쌍을 만들어 CPT 한다. 「CPT 중 지시 형식 노출」 근거로는 쓰지만 합성이라 우리 방법의 선례가 아니다.
- **KoLEG**(Findings EMNLP 2025, [ACL](https://aclanthology.org/2025.findings-emnlp.489/), 초록): 한국 법령 개정 지식 편집. 법령 시점 문제의 근거로만 쓰고 단계 비교에서는 뺐다.
- **KMMLU**(NAACL 2025, [ACL](https://aclanthology.org/2025.naacl-long.206)) · **HAE-RAE Bench**(LREC-COLING 2024, [arXiv 2309.02706](https://arxiv.org/abs/2309.02706)), 초록: 단계 비교의 선례가 아니라 P8 망각 측정 도구라 표에 넣지 않았다.
- **LegalMidm 을 기준선 모델로 쓰기**: 가중치 공개 여부와 라이선스를 확인하지 못했다(본문 미확인). 쓰자는 제안이 나오면 반입 전에 라이선스·배포 조건부터 본다. SaulLM 계열은 MIT(초록)이지만 영어 모델이라 기준선 가치가 낮다.
- 검토가 인용한 **Medvedeva & McBride** 외의 판결 예측 비판 논문, Signal and Noise 의 학회판: 확인하지 못해 arXiv 로만 적었다.

## 16. 사람이 정할 것

**새로 열 결정은 없다.** 이 조사는 열린 결정의 근거만 보강한다(등록은 조율자 몫).

- H1(논문화) — §13 의 기여 목록이 「프로그램 목표 유지 + 핵심 실험을 논문 질문으로」(① 추천)와 맞다.
- H2(모델 수) — §7 Biderman: 12B·31B 를 LoRA 로 돌리면 결론 문장에 학습 방식 차이를 적는 조건을 붙여야 한다.
- H4(대조 갈래) — §0 2·3번: 평가 칸(SFT+RAG·근거 제공)이 논문 중심 표이고, 순수 CPT 갈래가 없으면 주장을 낮춰야 한다. ① 추천을 강하게 뒷받침한다.
- H9(RLVR 범위) — §9: 「같은 데이터 SFT 갈래」를 통제 갈래에 더하는 것을 ① 의 조건에 넣을 것을 제안한다.

---

## URL 목록 (조회 2026-10-22)

- https://proceedings.iclr.cc/paper_files/paper/2025/hash/cc721384c26c0bdff3ec31a7de31d8d5-Abstract-Conference.html · https://arxiv.org/html/2407.10804 (Mix-CPT)
- https://aclanthology.org/2025.findings-naacl.7/ (LawInstruct)
- https://proceedings.mlr.press/v304/chen26a.html · https://arxiv.org/html/2504.13603 (Chen ACML 2025)
- https://aclanthology.org/2025.acl-long.1578/ (Guo stability gap)
- https://aclanthology.org/2026.eacl-short.17/ (KCL)
- https://proceedings.mlr.press/v306/shao26d.html (Spurious Rewards)
- https://aclanthology.org/2024.findings-emnlp.319/ · https://arxiv.org/html/2410.08731 (KBL)
- https://arxiv.org/abs/2206.05224 (LBOX OPEN)
- https://arxiv.org/abs/2403.03883 (SaulLM-7B)
- https://proceedings.neurips.cc/paper_files/paper/2024/hash/ea3f85a33f9ba072058e3df233cf6cca-Abstract.html · https://arxiv.org/html/2407.19584 (SaulLM-54B/141B)
- https://arxiv.org/abs/2604.25297 · https://www.emergentmind.com/papers/2604.25297 (LegalMidm — 후자는 제3자 요약)
- https://arxiv.org/abs/2107.06499 (Lee dedup)
- https://proceedings.neurips.cc/paper_files/paper/2024/hash/370df50ccfdf8bde18f8f9c2d9151bda-Abstract-Datasets_and_Benchmarks_Track.html · https://arxiv.org/abs/2406.17557 (FineWeb)
- https://arxiv.org/abs/2402.00159 (Dolma)
- https://proceedings.neurips.cc/paper_files/paper/2024/hash/19e4ea30dded58259665db375885e412-Abstract.html · https://arxiv.org/abs/2406.11794 (DCLM)
- https://arxiv.org/abs/2004.10964 (Don't Stop Pretraining)
- https://arxiv.org/abs/2310.18018 (Sainz)
- https://aclanthology.org/2021.eacl-main.86/ (Lewis)
- https://proceedings.iclr.cc/paper_files/paper/2024/hash/46e624c244cff669223d488defd4e835-Abstract-Conference.html (Oren)
- https://arxiv.org/abs/2308.08493 (Golchin)
- https://arxiv.org/abs/2406.19314 (LiveBench)
- https://aclanthology.org/2023.nllp-1.9/ (Medvedeva & McBride)
- https://arxiv.org/abs/2309.09530 · https://arxiv.org/html/2309.09530 (AdaptLLM)
- https://arxiv.org/abs/2301.13688 (Flan Collection)
- https://arxiv.org/abs/2406.14491 (Instruction Pre-Training)
- https://arxiv.org/abs/2409.07431 · https://arxiv.org/html/2409.07431v2 · https://iclr.cc/virtual/2025/oral/31934 (EntiGraph)
- https://proceedings.mlr.press/v235/allen-zhu24a.html (Physics of LMs 3.1)
- https://aclanthology.org/2024.emnlp-main.15/ (Ovadia)
- https://aclanthology.org/2024.acl-long.296/ (PIT)
- https://arxiv.org/abs/2401.16380 (WRAP)
- https://arxiv.org/abs/2508.09494 (Active Reading)
- https://arxiv.org/abs/2403.08763 · https://mlanthology.org/tmlr/2024/ibrahim2024tmlr-simple (Ibrahim)
- https://arxiv.org/abs/2406.01375 · https://www.proceedings.com/079017-2867.html (D-CPT Law)
- https://arxiv.org/abs/2406.03476 (Blakeney)
- https://arxiv.org/abs/2501.00656 (OLMo 2)
- https://arxiv.org/abs/2504.11393 (DataDecide)
- https://arxiv.org/abs/2603.16177 (Finetuner's Fallacy)
- https://arxiv.org/abs/2508.13144 (Signal and Noise)
- https://arxiv.org/abs/2503.01747 (Bowyer)
- https://arxiv.org/abs/2411.00640 (Miller)
- https://aclanthology.org/2025.ijcnlp-long.125/ (Sälevä)
- https://arxiv.org/abs/2405.09673 (LoRA Learns Less)
- https://aclanthology.org/2024.emnlp-main.444/ (Gekhman)
- https://aclanthology.org/2024.acl-long.12/ (Dong)
- https://arxiv.org/abs/2401.13586 (Huerta-Enochian & Ko)
- https://arxiv.org/abs/2405.14394 (Shi)
- https://arxiv.org/abs/2411.15124 (Tülu 3)
- https://proceedings.mlr.press/v267/chu25c.html · https://arxiv.org/abs/2501.17161 (Chu)
- https://arxiv.org/abs/2507.10532 (Reasoning or Memorization)
- https://aclanthology.org/2024.naacl-long.301/ (XSTest)
- https://arxiv.org/abs/2405.20947 (OR-Bench)
- https://arxiv.org/abs/2309.07875 · https://www.iclr.cc/virtual/2024/poster/18143 (Safety-Tuned LLaMAs)
- https://arxiv.org/abs/2310.03693 · https://iclr.cc/virtual/2024/oral/19735 (Qi)
- https://arxiv.org/abs/2307.16778 (KoBBQ)
- https://arxiv.org/abs/2305.17696 (SQuARe)
- https://aclanthology.org/2025.naacl-long.206 · https://arxiv.org/abs/2402.11548 (KMMLU)
- https://arxiv.org/abs/2309.02706 (HAE-RAE Bench)
- https://arxiv.org/abs/1803.09010 (Datasheets)
- https://arxiv.org/abs/1810.03993 (Model Cards)
- https://arxiv.org/abs/2405.14782 (Lessons from the Trenches)
- https://arxiv.org/abs/2406.08446 (OLMES)
- https://arxiv.org/abs/2411.04118 (Jeong 의료 적응 재검증)
- https://arxiv.org/abs/2309.11325 (DISC-LawLLM)
- https://aclanthology.org/2024.emnlp-main.452/ (LawBench)
- https://aclanthology.org/2025.findings-emnlp.489/ (KoLEG)
