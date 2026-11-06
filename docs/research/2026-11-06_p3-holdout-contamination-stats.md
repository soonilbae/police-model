# P3 평가 보존·오염 통제·판정 통계 — 선행 연구 심층 분석 (2026-11-06 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 작성: 2026-11-06 · 조사 역할(횡단) · 두 조사 가운데 **A(보존·오염·통계)**. 평가 하네스·기준점·후보 선별은 다른 조사가 맡는다(겹치지 않게 그쪽 주제는 뺐다).
- 물음: 단계 3(평가 보존 v0.1·평가 묶음·차단목록·판정용 시험·1차 사전 등록)을 설계하기 전에, 보존 분할·오염 탐지/차단·판정 통계·봉인 시험 운영에서 선행 연구가 무엇을 했고 우리 계획 어디를 바꾸거나 보강해야 하나.
- 먼저 본 저장소 문서(다시 검색하지 않음): `docs/plan/rebuild-plan.md` P3·P7.5 · `docs/tools/pbench.md`(§1·§3·§4·§14·§16·§17) · `docs/research/2026-10-22_related-work-by-stage.md` §2·§6·§13~16 · `2026-10-22_source-knowledge-vs-contamination.md` · `2026-10-24_general-korean-benchmarks.md` · `2026-10-14_stop-rule.md` §4·§5·§8·§9 · `2026-10-17_stop-rule-plan.md` · `2026-11-01_cleaning-prior-art.md` §4·§5(n-gram·decon·45자 하한 — **여기서 다시 다루지 않고 가리킨다**) · `docs/design/architecture.md` §8 · config `recipes/police/config/holdout.yaml`·`decision.yaml`·`clean.yaml`(`near_dup`·`eval_overlap`).
- **표기**: ㉠ 이번에 내가 잰 것 · ㉡ 원문(초록·본문)에서 읽은 것 · ㉢ 남에게 들은 것(옮기지 않고 「<경로> 직접 확인」). 확인 수준 = 「본문」(본문 일부를 읽음) · 「초록」(arXiv/학회 초록 페이지) · 「검색 요약」(검색 결과 요약만 — 인용 전에 원문 대조 필요). 근거 없는 판단은 **[추론]**.
- 문항 글: 경찰시험 기출·2026 보존분 문항은 한 글자도 싣지 않았다. ㉠ 측정은 길이·빈도 셈만 냈다(§1.4).

---

## 0. 맨 위 — 지금 계획(P3·pbench)을 바꾸거나 보강해야 할 것 (우선순위 순)

1. **오염 탐침(`contam_canary` — 완성 시험·Min-K%)을 오염 「증거」로 쓰지 말 것.** 사전학습 자료 회원 추론(MIA)은 대규모 모델에서 거의 무작위 수준이고(Duan et al., COLM 2024 — Pile 학습 160M~12B ㉡ 초록; AUC 대부분 0.6 미만은 검색 요약), 잘 되는 것처럼 보인 사례는 회원/비회원의 **분포 차이**(시기 차이 등) 때문이었다(같은 논문 ㉡ 초록; Das et al. 2024 — 모델을 보지 않는 「눈먼」 분류기가 8개 평가 셋에서 최신 MIA 를 이김 ㉡ 초록; Fu et al., Findings NAACL 2025 — 사전학습 데이터에서 탐지기가 무작위에 가까움 ㉡ 초록). 우리 설계의 「기출을 연도별로 나눠 탐침 결과 비교」(architecture §8-7)는 정확히 이 함정이다 — 연도가 바뀌면 법령 개정·출제 경향이 바뀌어 분포가 다르다 [추론]. 회원 추론으로는 거짓 양성률을 묶을 수 없다는 입장(Zhang et al., SaTML 2025 position — 귀무가설 「학습하지 않음」을 표집할 수 없음 ㉡ 초록)도 같다. → **탐침은 참고 진단으로 내리고**, 「탐침 양성 제외」 민감도(config `holdout.contamination_probe_policy = sensitivity_report`)의 「양성」 정의를 **겹침 대조·시점 분리**로 바꾸는 안을 사람 결정으로 올린다(§6 [5]).
2. **질문 근접 중복의 「Jaccard 0.8」 은 길이에 따라 다르게 작동한다 — 고정 문턱 대신 길이 적응형으로.** ㉠ 글자 5-그램에서 한 글자 치환의 Jaccard 는 (L−9)/(L+1) 이라 **L < 50 자면 한 글자만 바꿔도 0.8 아래**다. ㉠ 실측(§1.4): 115 쟁점 질문은 공백 뺀 길이 중앙값 73자·**24.1% 가 50자 미만**, 경찰시험 기출 줄기는 중앙값 36자·**91.7% 가 50자 미만**(보기를 붙이면 중앙값 329자). 계획은 「틀 문구 제거 뒤」 잰다고 해서 더 짧아진다. 선례 decon(Olmo 3)은 **합친 길이 20토큰 이하는 완전 일치만, 50토큰 이상 0.8, 사이는 선형**(저장소 `2026-11-01_cleaning-prior-art.md` §5.1 ㉢ — 그 문서 직접 확인). → 기출은 **줄기 + 보기**로 묶고(pbench 판 3 의 r2 열쇠와 같은 재료), 짧은 질문은 길이 적응 문턱(§6 [1]).
3. **의도적 누출 통제 실험(A/B/C/D)을 무작위 배정 실험으로 등록하고, 재서술 갈래는 「n-gram·MinHash 가 놓칠 것」을 전제로 의미 층의 재현율을 재는 데 쓴다.** 선례: GPT-2 를 처음부터 학습하며 문항 글만/문항+정답을 섞은 Jiang et al. 2024(반복 횟수에 U자 — 약 10회부터 하락 ㉡ 본문, n-gram 정의는 부적절 ㉡ 초록) · BERT 의 암기 대 활용(Magar & Schwartz, ACL 2022) · 재서술·번역 문항으로 13B 가 GPT-4 급 점수(Yang et al. 2023 ㉡ 초록) · 번역 누출은 겹침·우도 탐지가 못 잡음(Yao et al. 2024 ㉡ 검색 요약) · 깨끗한 학습량이 커지면 누출 효과가 잊힘(Bordt et al., ICML 2025 ㉡ 검색 요약). 보강할 것: ① 문항을 갈래에 **무작위로** 나눔(알려진 회원 → 탐지기의 거짓 양성률·재현율을 정당하게 잴 수 있는 유일한 설정 — Zhang et al. 2025 의 카나리아 논리) ② 주입 위치를 mix 의 실제 배치와 같게(전 구간 + 감쇠 구간 — Bordt: 시점에 따라 효과가 다름) ③ 반복 1회와 k회 ④ **같은 분포의 비문항 글을 넣는 sham 갈래**(Palavalli et al. 2024 — 도메인 글만으로도 시험 글만큼 이득이 날 수 있음 ㉡ 검색 요약; 설계 §8-6 의 sham 차단목록과 같은 뜻) ⑤ 파생 층 임계(Q2-006)의 라벨 쌍을 이 실험에서 얻음.
4. **시점 분리의 기준점을 「모델 공개일」로, 그리고 2026 최종 보존분이 기준점 모델들의 공개일보다 뒤인지 확인.** 모델이 밝힌 컷오프와 실제 지식이 몰린 시점(실효 컷오프)은 다르다(Cheng et al., COLM 2024 ㉡ 검색 요약 — CommonCrawl 의 옛 글·중복 제거 문제). 컷오프 전에도 누출이 있다(AntiLeak-Bench, ACL 2025 ㉡ 검색 요약). 컷오프 뒤 문항에서 점수가 급락한 사례(LiveCodeBench ㉡ 검색 요약). → 「모델별 공개 컷오프 등록」(D2-0040)은 **보고 컷오프가 아니라 공개일(보수적)** 로 자르고, 기준점 매트릭스에 2026 시행일 이후 공개 모델이 있으면 그 모델의 `final_heldout` 결과에 「노출 가능」 표지를 단다(§6 [4]).
5. **판정 통계 두 곳의 작동특성을 사전 등록 문서에 숫자로 넣는다.** ① 「어느 과제든 CI 상한 < 0 이면 악화」(`stop_rule.g1_any_task_negative`)는 합집합 규칙이라, 세 과제가 모두 효과 0 이어도 하나 이상 「악화」가 날 확률이 ㉠ 약 7.3%(단측 2.5% × 3, 독립 가정 — 양의 상관이면 더 낮음). GO 는 모든 조건을 요구하는 교집합-합집합 검정이라 보정이 필요 없다(Berger 1982 ㉡ 검색 요약) — 두 규칙의 성격이 다름을 적는다(§6 [2]). ② 표본 감사 「100문항 중 관측 오류 > 10% 면 강등」은 ㉠ 참 오류율 7% → 9%, 10% → 42%, 12% → 67%, 15% → 90% 확률로 강등한다. 선례 오류율은 평균 3.3%(Northcutt et al. 2021)·MMLU 6.49%(Gema et al.)·GSM8K 5%(Vendrow et al. 2025) ㉡ — 10% 문턱은 「흔한 수준보다 확실히 나쁜 과제」를 거르는 값으로 맞다. 다만 **정답 열쇠 오류는 더 많이 아는 모델을 깎는다** [추론] — 특히 법령 개정 전 열쇠는 개정 법령을 학습한 B1 에 불리 → 법령 문항에 기준 시점 필드(§1.3 ⑤, §6 [3]).
6. **작은 표본 점수에는 CLT·bootstrap 구간을 쓰지 않는다.** 수백 문항 아래에서는 CLT·bootstrap 구간의 실제 포함률이 명목보다 낮고, Wilson·베타 사후 구간이 낫다(Bowyer et al., ICML 2025 position ㉡ 본문). 우리 판정 과제(유효 1,000)는 괜찮지만 **기출 과목별 하위 점수**(config `holdout.polqa_subject_subscores`, 교재 지식 효과는 이것으로만 주장 — D2-0162 ⑦)·감사 100·회차별 점수는 해당된다.
7. **묶음 표준오차의 「묶음」을 분할 묶음(연결 성분)과 같은 정의로 등록하고, McNemar mid-p 와 묶음 bootstrap 이 갈릴 때 어느 쪽이 주인지 적는다.** 묶음을 무시하면 표준오차가 크게 작아진다 — DROP 에서 묶음 SE/단순 SE = 3.05(Miller 2024, Anthropic 모델 실측 ㉡ 본문). McNemar mid-p 는 짝 이진 자료에서 명목 수준을 9,595 시나리오 모두에서 지켰다(Fagerland et al. 2013 ㉡ 초록) — 단 **문항 독립**을 가정한다. 115 쟁점(같은 사건)·법령 조문(같은 법령 최대 5)·기출(회차)은 묶음이 있다(§6 [6]).
8. **개발 평가(main)의 적응적 과적합을 gate 를 연 뒤 진단으로 보고.** screen·probe·학습 곡선·안전장치가 main 을 거듭 쓴다. gate 를 연 뒤 「main 의 B1−B0 − gate 의 B1−B0」 를 함께 보고한다(ARC Prize 의 공개/반비공개 ±10%p 점검, Kaggle 공개/비공개 리더보드 120 대회 메타분석 — Roelofs et al., NeurIPS 2019 — 선례). 비용 ≈ 0.
9. **봉인 문항은 평문으로 어디에도 두지 않는다 — 논문·프롬프트 예시 포함**(Jacovi et al., EMNLP 2023 ㉡ 검색 요약: 시험 자료는 암호화 + 변경금지(ND) 라이선스, 자료가 든 프롬프트도 시험 자료로 취급, 논문 안에도 평문 금지). 지금 「2026 문항 글을 보고서에 싣지 않음」 규칙과 같은 방향 — 논문 부록·공개 시 규칙으로 넓힌다.
10. **거대 연결 성분 경보 문턱(Q2-097)·전원합의체 층은 선행 연구 없음 — 우리가 처음 정하는 값.** 찾은 선례가 없다(§1.3·§5).

새 사람 결정 제안 6건(§6). 모두 1차 사전 등록 전에 닫으면 된다.

### 0.1 가장 중요한 발견 셋

1. **회원 추론(Min-K% 류)은 우리 연도별 비교에서 오염을 증명하지도 부정하지도 못한다** — 연도 = 분포 이동이다. 알려진 회원을 만드는 우리 자신의 통제 실험(A/B/C/D)만이 탐지기의 오경보율을 정당하게 잴 수 있다.
2. **고정 Jaccard 0.8 은 짧은 한국어 질문에서 한 글자 차이도 놓친다** — ㉠ 115 질문 4개 중 1개, 기출 줄기 10개 중 9개가 그 길이다. 기출은 보기까지 붙여 대조해야 뜻이 있다.
3. **우리 판정 규칙 두 곳(「악화」, 감사 강등)의 오경보·놓침 확률이 아직 숫자로 등록돼 있지 않다** — ㉠ 7.3%(악화, 효과 0일 때), 감사는 참 오류 12% 과제를 33% 확률로 통과시킨다.

---

## 1. 평가 보존 분할 설계

### 1.1 선행 연구

| 선행 연구 | 무엇을 했나(모델·데이터·조건) | 확인 |
|---|---|---|
| Kapoor & Narayanan, *Leakage and the reproducibility crisis in ML-based science*, Patterns 2023 ([PMC10499856](https://pmc.ncbi.nlm.nih.gov/articles/PMC10499856/)) | 17개 분야 294편에서 누출. 분류: L1.2 학습·시험을 함께 전처리 · L1.4 중복 · L3.1 시점 누출(「시험 셋에 학습 셋보다 이른 날짜의 자료가 있으면 안 됨」) · L3.2 학습·시험 표본의 비독립(같은 사람·단위) | 본문(분류 이름) |
| Elangovan et al., EACL 2021 ([ACL](https://aclanthology.org/2021.eacl-main.113)) | NER·관계 추출 등 공개 셋의 학습↔시험 겹침과 성능 과대평가 | 검색 요약 |
| Lewis et al., EACL 2021 | 오픈 QA 시험 질문의 학습 근접 패러프레이즈 겹침 | 저장소 related-work §2 ㉢ — 그 문서 직접 확인 |
| KBL (Kim et al., Findings EMNLP 2024, [arXiv 2410.08731](https://arxiv.org/html/2410.08731)) | 한국 변호사시험 2012–2024(연 150문항) 중 **2024 년분을 주 결과**로 — 「학습에 쓰였을 가능성이 가장 낮다」. KMMLU 법률 문항과 퍼지 매칭(점수 60 이상 목록)으로 겹침 없음 확인. 분할(학습/시험)은 없음 — 전부 평가 셋. 기출 원천 KOGL 1유형, 공개 계획 CC BY-NC | 본문 |
| KCL (Oh et al., EACL 2026, [arXiv 2512.24572](https://arxiv.org/html/2512.24572)) | MCQA 283 = 2024·2025 변호사시험, Essay 169 = 2021–2025. 문항마다 근거 판례 — 지식과 추론 분리. **오염 검사·시점 분할 서술 없음**. CC BY-NC 4.0 | 본문 |
| KoBLEX (Lee et al., EMNLP 2025, [arXiv 2509.01324](https://arxiv.org/html/2509.01324v1)) | 법령 근거 다단계 서술형 226건, **LLM 생성 + 전문가 수정** | 초록 |
| LexEval (Li et al., NeurIPS 2024 D&B, [arXiv 2409.20288](https://arxiv.org/abs/2409.20288)) | 중국 법률 23과제 14,150문항(기존 셋·국가 법률시험·신규 전문가 주석). 오염 처리 서술은 검색에서 찾지 못함 | 검색 요약(오염 부분 미확인) |
| LEXam ([arXiv 2505.12864](https://arxiv.org/html/2505.12864v4)) | 취리히대 법학 시험 340개(2016–2023), 서술형 dev 300·test 2,541(판마다 수 다름). 오염 분석은 검색에서 찾지 못함 | 검색 요약 |
| LiveCodeBench (Jain et al. 2024, [arXiv 2403.07974](https://arxiv.org/html/2403.07974v2)) | 문항마다 공개일 → 모델 컷오프 뒤 문항으로만 채점. 일부 모델이 컷오프 뒤 LeetCode 문항에서 급락 | 검색 요약 |
| Cheng et al., *Dated Data*, COLM 2024 ([arXiv 2403.12958](https://arxiv.org/abs/2403.12958)) | 실효 컷오프(지식이 가장 몰린 시점)는 보고 컷오프와 다름. 원인: CommonCrawl 새 덤프 속 옛 글, 중복 제거의 한계 | 검색 요약 |
| AntiLeak-Bench (Wu et al., ACL 2025, [arXiv 2412.13670](https://arxiv.org/abs/2412.13670)) | 컷오프 뒤 바뀐 사실로 문항 자동 생성. 「컷오프 전에도 오염이 있을 가능성」 | 검색 요약 |
| Prior et al., *Asking For An Old Friend*, ICAIL 2026 ([arXiv 2605.23497](https://arxiv.org/abs/2605.23497)) | 독일 법령 QA 312(전문가 검증): 컷오프 뒤 개정·개정 전 조문 적용·다조문. 5개 모델 × {그대로·웹 검색·판본 거름 RAG 둘}. 그대로는 컷오프 뒤 개정에서 크게 떨어지고, 웹 검색은 최신 조문 편향 | 초록 |
| (보조) 태국 법률 QA 개정 고정(NeurIPS 2026 포스터, [링크](https://neurips.cc/virtual/2026/162622)) | 개정 넷 × 가상 사례 60 | 검색 요약만 — 인용 전 원문 대조 |

### 1.2 우리 설계와 비교

| 우리(정본) | 선행 | 판단 |
|---|---|---|
| 묶음 = 문서 id ∪ 사건 키 ∪ 지문 해시 ∪ 질문 근접 중복의 연결 성분(config `holdout.regroup_unit`, D2-0099 ②) — 성분 단위로 한쪽 | Kapoor L3.2(같은 단위가 양쪽), L1.4(중복) | **같음.** 선행은 원칙만 주고 법률 문항의 「사건·지문·근접 중복」 연결 성분 같은 구체 규칙은 없다 — 우리 쪽이 더 구체적 |
| split-aware 정제(보존 문서를 IDF·빈도표·대표 선택에서 뺌, D2-0031) | Kapoor L1.2(학습·시험 함께 전처리) | **같음** — 논문에 L1.2 대응으로 적을 수 있다 |
| 시점 분리 판례(2025-07 이후, 모델별 재절단 D2-0040) | LiveCodeBench(공개일 태그), KBL(2024 시험), Kapoor L3.1 | 같음. **보강**: 절단 기준 = 보고 컷오프가 아니라 공개일(Dated Data) |
| 원천 문서는 학습, 문항만 보존(D2-0125) | KBL·KCL 은 원천(법령·판례)을 막지 않음 — 평가만 | 같음 |
| 기출 gate 1,000 = 2022–2025 층화, final 420 = 2026 전부(D2-0116 ③·D2-0208) | KBL: 가장 최근 회차를 주 결과로 | 같음. **보강**: gate 안에서 기준 모델 공개일 뒤 회차를 「시점 분리」 하위셋으로 미리 등록(D2-0128 ③ 의 「시점 분리」 민감도를 문항 ID 목록으로 고정) |
| 본문 의존 tier: 전원합의체 층·조문 지식 겹침·법령 시점 | 법령 시점 = Prior et al.(ICAIL 2026)·KoLEG(저장소 related-work §15 ㉢). 전원합의체 층·조문 지식 겹침 층의 선례는 찾지 못함 | 법령 시점은 선례 있음. **전원합의체 층은 선행 연구 없음 — 우리가 처음 정하는 규칙** |
| 거대 성분 경보(Q2-097, 출발점 「과제 문항의 5%」) | 찾지 못함 | **선행 연구 없음 — 우리가 처음 정하는 값** |

### 1.3 설계 방향 — 채택·보강·기각

- **채택(그대로)**: 연결 성분 묶음, 원천 학습·문항 보존, split-aware, 시점 분리, 최근 회차 최종 보존.
- **보강 ① — 질문 근접 중복의 재료와 문턱**(§0-2): 기출(보기 있는 문항)은 **줄기 + 정렬한 보기**를 한 글로 잇고 MinHash, 지문 없는 짧은 질문은 길이 적응 문턱(사람 값 §6 [1]). 틀 문구 제거는 그대로 하되, 제거 뒤 길이를 measure 로 내서 문턱이 어느 길이 구간에 걸리는지 보고.
- **보강 ② — 정확 Jaccard 재확인**: 짧은 글은 MinHash 추정 분산이 크다 [추론]. 정제(`clean.near_dup.verify = exact_jaccard`)와 같이 LSH 는 후보만 내고 **정확 Jaccard 로 다시 잼**(같은 규칙을 pbench 에도).
- **보강 ③ — 시점 분리 기준점 = 공개일**(§6 [4]). 기준점 매트릭스의 모델마다 공개일을 등록하고, 문항의 시행일(기출)·선고일(판례)이 그 뒤인 것만 그 모델의 「시점 분리」로 센다.
- **보강 ④ — 최종 보존분의 노출 점검**: 2026 시행분(420)의 시행일보다 늦게 공개된 모델이 기준점 매트릭스에 있으면, 그 모델에 대해 final 문항은 「노출 가능」(문항 카드 표지). 주 모델(B0·B1 의 출발점)이 그런 모델이면 사람에게 알림 [추론 — 후보 모델의 공개일은 이번에 확인하지 않음].
- **보강 ⑤ — 법령 문항의 기준 시점**: 조문번호 과제·법령 QA 문항마다 「정답이 기대는 법령 판의 시행일」을 필드로(derive 가 원천 법령 판에서 적음 — 원천 필드에서, 휴리스틱 금지). 법령 시점 tier = 기준 모델 공개일 이후 개정된 조문의 문항. Prior et al. 의 「컷오프 뒤 개정 / 개정 전 조문 적용」 두 갈래를 우리 tier 정의의 비교 대상으로 둔다.
- **기각**: 원천 공식 분할(AI Hub train/valid)을 그대로 쓰기 — 이미 D2-0061 ② 로 기각, 선행(Kapoor L3.2)도 같은 이유.

### 1.4 ㉠ 실측 — 질문 길이(2026-11-06, 읽기만, 문항 글 출력 없음)

측정: `output/ingest/aihub-115-qa/2369d81d2adc`, `output/ingest/polqa-v1-qa/1305b40a97ad`(승인판, **2026 보존분은 열지 않음**). 길이 = NFC 후 공백 전부 지운 글자 수. 스크립트 `/tmp/claude-1000/-DATA-police-model/94f2029d-8d22-4d8d-b5b4-0475e1deb92a/scratchpad/p3a/qlen.py`·`/tmp/claude-1000/-DATA-police-model/94f2029d-8d22-4d8d-b5b4-0475e1deb92a/scratchpad/p3a/qlen2.py`(작업 영역 밖 임시 자리 — 저장소에 두지 않음, `python3 -I`).

| 원천 | 문항 수 | 줄기 길이 p10 / p25 / p50 / p75 / p90 | 50자 미만 | 30자 미만 |
|---|---|---|---|---|
| 115 쟁점 QA | 84,158 | 36 / 50 / 73 / 102 / 133 | 24.1% | 5.4% |
| 경찰시험 기출(2022–2025 등 승인판) | 1,810 | 25 / 32 / 36 / 41 / 47 | 91.7% | 19.1% |
| 기출 줄기 + 보기 | 1,810 | p10 59 · p50 329 · p90 526 | — | — |

- 기출 줄기(공백 제거) 서로 다른 값 1,550, 가장 많이 반복된 줄기 5회 — 줄기가 틀 문장만은 아니지만 짧다.
- 글자 5-그램 Jaccard(한 글자 치환, 겹치는 조각 없음 가정 ㉠): L = 30 → 0.68, 40 → 0.76, 50 → 0.80, 73 → 0.86, 100 → 0.90. 두 글자 치환이면 L = 73 에서 (L−14)/(L+6) = 0.75.

---

## 2. 오염 탐지·차단

n-gram·부분 문자열·decon(Q/A/P 가중·길이 적응)·45자 하한·원천 인용 갈래는 저장소 `docs/research/2026-11-01_cleaning-prior-art.md` §5 가 정본이다(다시 적지 않음). 여기서는 그 밖을 본다.

### 2.1 선행 연구

| 선행 연구 | 무엇을 했나 | 확인 |
|---|---|---|
| Yang et al., *Rethinking Benchmark and Contamination … Rephrased Samples*, 2023 ([arXiv 2311.04850](https://arxiv.org/abs/2311.04850)) | 재서술·번역한 시험 문항은 n-gram 을 피함. 이것으로 학습한 13B 가 MMLU·GSM8K·HumanEval 에서 GPT-4 급. 임베딩 top-k + 강한 LLM 판정의 2단계 탐지기(LLM decontaminator). RedPajama·StarCoder 에서 HumanEval 8–18% 겹침 | 초록 |
| Yao et al., *Data Contamination Can Cross Language Barriers*, 2024 ([arXiv 2406.13236](https://arxiv.org/abs/2406.13236)) | LLaMA3-8B·Qwen1.5-7B 를 7개 언어로 번역한 MMLU·ARC 등으로 과적합 → 원 벤치 점수 부풀림. 겹침·우도 탐지는 번역 누출을 못 잡음. 오답 보기를 다른 문항의 정답으로 바꾸는 「일반화 기반」 탐지 | 검색 요약(학회판 미확인) |
| Jiang et al., *Investigating Data Contamination for Pre-training LMs*, 2024 ([arXiv 2401.06059](https://arxiv.org/abs/2401.06059)) | GPT-2 small(124M, Pile 3.3B 토큰)·large(774M, 19.8B)를 처음부터 학습하며 **문항 글만(text)** 과 **문항+정답(ground-truth)** 을 섞음. 반복 횟수에 U자(약 10회부터 하락). PaLM·Llama 2 의 n-gram 정의는 부적절 | 본문 일부 |
| Magar & Schwartz, ACL 2022 ([ACL](https://aclanthology.org/2022.acl-short.18)) | BERT 를 위키 + 하류 라벨 셋으로 사전학습 → 본 문항/안 본 문항 차이로 **암기**와 **활용**을 나눔. 암기해도 활용하지 않는 경우가 있고, 중복 횟수·모델 크기에 따라 다름 | 초록 |
| Palavalli et al., CONDA@ACL 2024 ([arXiv 2407.08716](https://arxiv.org/abs/2407.08716)) | 오염 유형 분류(글자 그대로·잡음·가림 등). GPT-2 Large 요약·QA. 「도메인 안 자료가 시험 자료만큼 이득인 경우가 많다」 | 초록(뒤 문장은 검색 요약) |
| Bordt et al., *How Much Can We Forget about Data Contamination?*, ICML 2025 ([arXiv 2410.03249](https://arxiv.org/html/2410.03249v4)) | 친칠라 규모에서는 누출이 과적합을 내지만 깨끗한 자료가 5× 친칠라를 넘으면 144회 누출도 잊힘. AdamW 가중 감쇠로 망각 상한. OLMo-7B 에서도 | 검색 요약 |
| Duan et al., *Do MIAs Work on LLMs?*, COLM 2024 ([arXiv 2402.07841](https://arxiv.org/abs/2402.07841)) | Pile 로 학습한 160M–12B. MIA 는 대부분 무작위 수준. 잘 된 경우는 회원/비회원의 시기 등 분포 차이 | 초록 |
| Das, Zhang, Tramèr, *Blind Baselines Beat MIAs*, 2024 ([arXiv 2406.16201](https://arxiv.org/abs/2406.16201)) | 모델을 보지 않는 날짜·단어 주머니 분류기가 8개 MIA 평가 셋에서 최신 공격을 이김 | 초록 |
| Zhang, Das, Kamath, Tramèr, SaTML 2025 position ([arXiv 2409.19798](https://arxiv.org/abs/2409.19798)) | MIA 로는 「학습에 썼다」를 증명 못함(거짓 양성률을 묶을 수 없음). 대안: 무작위 카나리아, 워터마크, 추출 | 초록 |
| Fu et al., Findings NAACL 2025 ([arXiv 2410.18966](https://arxiv.org/abs/2410.18966)) | 오염 탐지 47~50편의 가정 8종. 사전학습 데이터에서 탐지기가 무작위에 가까움 | 초록 |
| Zhang et al., Min-K%++, ICLR 2025 ([proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/a2e3b4132ab2e0b7a21e6e75da7f91a9-Abstract-Conference.html)) | WikiMIA 에서 이전 최고보다 AUROC 6–10점, MIMIR 에서 참조 없는 방법 중 최고 | 초록 |
| Oren et al., ICLR 2024 | 교환가능성 가정 아래 원 순서 대 섞은 순서 우도 — 순서 암기만 잡음, 낮은 중복 횟수는 미해결 | 저장소 related-work §2 ㉢ + 검색 요약 |
| Dekoninck et al., ConStat, NeurIPS 2024 ([mlanthology](https://mlanthology.org/neurips/2024/dekoninck2024neurips-constat)) | 「원 벤치 대 참조 벤치」 성능을 참조 모델들에 견주어 오염을 정량. 같은 저자들: 기존 탐지는 쉽게 회피됨(EAL) | 검색 요약 |
| Zhang et al., GSM1k, NeurIPS 2024 D&B ([arXiv 2405.00332](https://arxiv.org/abs/2405.00332)) | GSM8K 와 맞춘 새 1,250문항 → 일부 계열 최대 8%(NeurIPS 초록)·13%(arXiv 판) 하락, GSM8K 생성 가능도와 격차 상관. 셋은 공개하지 않음 | 검색 요약 |
| Jacovi et al., EMNLP 2023 ([arXiv 2305.10160](https://arxiv.org/abs/2305.10160)) | 시험 자료는 암호화 + ND 라이선스로, 자료가 든 프롬프트도 시험 자료, 논문 안에도 평문 금지 | 검색 요약 |
| BIG-bench 카나리아 문자열 재현 보고(Alignment Forum, [링크](https://www.alignmentforum.org/posts/kSmHMoaLKGcGgyWzs/big-bench-canary-contamination-in-gpt-4)) | 여러 상용 모델이 카나리아를 재현했다는 비공식 보고 — 문서를 학습했는지 논의 글을 학습했는지 가릴 수 없음 | 비공식 — 논문 근거로 쓰지 않음 |
| Dominguez-Olmedo, Dorner, Hardt, *Training on the Test Task …*, 2024–25 ([arXiv 2407.07890](https://arxiv.org/abs/2407.07890)) | 「시험 과제에 대한 학습」이 모델 비교를 흐림 → 비교 전 모든 모델을 같은 양의 과제 자료로 미세조정하면 차이가 사라짐 | 검색 요약(학회 미확인) |

### 2.2 우리 설계와 비교

| 우리(정본) | 선행 | 판단 |
|---|---|---|
| 2층 차단목록: ID 층 + 파생 층(정규화 문자열 해시 → v0.1 에서 n-gram·근접) (Q2-013) | GPT-3·Tülu 3·decon 등 문자 겹침 기반(저장소 정제 조사 §5) + 재서술·번역은 못 잡음(Yang, Yao) | 같음 + **보강**: 파생 층은 「글자 겹침」만으로는 재서술을 놓친다는 것이 선행의 공통 결론 — 생성 산출(재서술·생성 QA)과 판정·최종 문항 사이에는 의미 층(임베딩 top-k → 판정)을 두고 그 재현율을 A/B/C/D 의 B 갈래로 잰다 |
| mix 의 2차 의미 검사(설계 §8-4, 로컬 LLM 판정) | Yang 의 2단계 decontaminator | 같은 꼴. **보강**: 판정기의 재현율·거짓 양성률을 통제 실험으로 등록(그 전에는 「검사했다」만 말함) |
| 「생성 산출 ∩ 평가 보존 단위 = 0」 게이트 없음(계획 P4b 머리 — synth 계약·mix 다음 판 안건) | Yang: GPT-3.5/4 생성 자료에서도 오염 발견 | **보강 — P3 에서 정의**: 생성 원료가 된 원천 단위가 보존 단위면 생성 금지(단위 층) + 생성 결과 ↔ 판정·최종 문항 의미 대조(파생 층). 계약은 synth·mix 몫이지만 판정 문항 쪽 입력(id·열쇠)은 pbench 가 냄 |
| `contam_canary`(완성 시험·Min-K%) + 기출 연도별 비교(설계 §8-7) | Duan·Das·Fu·Zhang(SaTML) | **기각(증거로서)** — §0-1. 참고 진단으로만 남기려면 「눈먼 기준선」(모델 없이 문항 글만으로 연도를 맞히는 분류기)을 같이 돌려, 눈먼 기준선이 탐침만큼 연도를 가르면 탐침 결과를 해석하지 않음 |
| 문항 카드 「오염 탐침 양성 제외」 민감도(D2-0128 ③) | 위와 같음 | **보강**: 「양성」을 ① 학습 쪽 겹침 대조 적중(우리 학습 자료 — 정제 cross 결과) ② 기준 모델 공개일 이전 시행/선고 로 정의(관측 가능한 것만). 탐침은 표에 참고 열로 |
| 의도적 누출 통제 실험 A/B/C/D(문항 원문·재서술·사실 패턴·무관 문서, tiny anneal) | Jiang 2024 · Magar 2022 · Palavalli 2024 · Bordt 2025 · Yang 2023 | **같은 계열 — 선례 있음**(신규성 아님). 보강은 §0-3 ①~⑤ |
| matched-probe 의 sham 차단목록(설계 §8-6) | Palavalli: 도메인 글만으로 시험 글만큼 이득 | 같음 — sham 이 왜 필요한지의 근거로 인용 |
| B0·B1 에 같은 SFT(D2-0204 등) | Dominguez-Olmedo: 같은 과제 자료로 맞춘 뒤 비교 | 같음 — 「시험 과제 학습」 혼동을 줄이는 설계로 인용 |
| 문항 글을 보고서에 싣지 않음(Q2-133 ② 추천) | Jacovi | 같음 — 논문·공개로 넓힘(§0-9) |

### 2.3 설계 방향

- **채택**: 2층 차단목록, 원천 학습·문항 차단, 통제 실험, sham 대조, 같은 SFT 비교.
- **보강**: 의미 층과 그 재현율 측정 · 생성 산출 단위 게이트 정의 · 탐침의 「양성」 정의를 관측 가능한 것으로 · 통제 실험의 무작위 배정·위치·반복·sham.
- **통제 실험의 기대 결과를 미리 적어 둔다(사전 등록)** [추론, 선행 근거]: A(문항 원문) — 문자 겹침이 잡고 점수 상승이 가장 큼(Jiang ground-truth) · B(재서술) — 문자 겹침 재현율 낮음(Yang·Yao), 의미 층이 잡아야 함 · C(사실 패턴) — 원천 지식과 구별이 안 되며 D2-0125 상 「오염 아님」, 점수 상승은 지식 습득으로 해석 · D(무관 문서) — 0 기대(sham). 결과가 이 예상과 다르면 그 자체가 보고 대상.
- **기각**: §5.

---

## 3. 판정 통계

### 3.1 선행 연구

| 선행 연구 | 무엇을 했나 | 확인 |
|---|---|---|
| Miller, *Adding Error Bars to Evals*, 2024 ([arXiv 2411.00640](https://arxiv.org/abs/2411.00640)) | 권고 다섯: CLT 표준오차 · 묶음 문항이면 묶음 표준오차 · 답 재표집·다음 토큰 확률로 분산 줄이기 · 두 모델은 **문항 단위 짝 차이**로 · 검정력 분석. 실측: 묶음 SE/단순 SE = DROP 3.05(9,622문항·588묶음) · MGSM 1.88 · RACE-H 1.10. 묶음 수를 문항 수와 함께 보고 | 본문 |
| Bowyer, Aitchison, Ivanova, ICML 2025 position ([arXiv 2503.01747](https://arxiv.org/abs/2503.01747)) | 수백 문항 미만에서 CLT·bootstrap 구간은 포함률 미달·비효율. 단일 모델은 Wilson(Clopper-Pearson 은 너무 넓음)·베타-베르누이 사후, 작은 표본의 두 모델 비교는 베이즈 구간 권고. 묶음 자료는 베이즈가 확장 쉬움 | 본문 |
| Fagerland, Lydersen, Laake, BMC MRM 2013 ([PMC3716987](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3716987/)) | 짝 이진 자료 McNemar: mid-p 가 9,595 시나리오 모두에서 명목 수준을 넘지 않고 점근 검정에 가까운 검정력. 정확 조건부·연속성 보정은 나쁨 | 초록 |
| Card et al., EMNLP 2020 ([ACL](https://aclanthology.org/2020.emnlp-main.745)) | NLP 실험 대부분이 검정력 부족. 사후 검정력 계산은 권하지 않음 — 사전 시뮬레이션 | 검색 요약 |
| Dror et al., TACL 2017 ([arXiv 1709.09500](https://arxiv.org/abs/1709.09500)) · Dror et al., ACL 2018 ([ACL](https://aclanthology.org/P18-1128)) | 여러 데이터셋 비교의 다중 비교 → 반복성 분석(부분 결합 검정). 유의성 검정 선택 절차 | 초록 |
| Berger, Technometrics 1982(24(4):295–300) | 교집합-합집합 검정: 모든 조건이 각각 α 수준이면 전체도 α 이하 — 보정 불필요(보수적) | 검색 요약 |
| van Miltenburg et al., *Preregistering NLP Research*, NAACL 2021 ([ACL](https://aclanthology.org/2021.naacl-main.51)) | NLP 사전 등록 질문지 제안, registered report | 초록 |
| Northcutt et al., NeurIPS D&B 2021 ([arXiv 2103.14749](https://arxiv.org/abs/2103.14749)) | 10개 널리 쓰는 셋의 시험 라벨 오류 평균 ≥ 3.3%, 순위가 뒤집힐 수 있음 | 초록 |
| Gema et al., *Are We Done with MMLU?* ([arXiv 2406.04127](https://arxiv.org/abs/2406.04127)) | MMLU 문항 6.49% 오류 추정, Virology 표본 57%. 고친 셋에서 순위 바뀜 | 초록 |
| Vendrow et al., *Do LLM Benchmarks Test Reliability?*, 2025 ([arXiv 2502.03461](https://arxiv.org/abs/2502.03461)) | 15개 벤치 정제(「platinum」). GSM8K 의 5% 오류, 대부분 벤치에서 모델 실패의 절반 넘게가 라벨 잡음 | 초록 |
| Balepur et al., ACL 2024 ([ACL](https://aclanthology.org/2024.acl-long.555)) | 보기만 준 MCQA: 3셋 × 4모델 12경우 중 11에서 다수 클래스 기준선을 넘음, 최대 +0.33 | 초록 |
| Heineman et al. *Signal and Noise* · Sälevä et al. · Madaan et al. | 저장소 related-work §6·stop-rule 부록 ㉢ — 그 문서 직접 확인 | — |

### 3.2 ㉠ 계산(이 문서 작성자, 파이썬 `math.comb` — 스크립트 없이 한 번 계산)

- **표본 감사 강등 규칙**(과제당 100문항, 관측 오류 11건 이상 = > 10% 이면 강등): 참 오류율 3% → 0.000 · 5% → 0.011 · 7% → 0.091 · 10% → 0.417 · 12% → 0.666 · 15% → 0.901 · 20% → 0.994.
- **Wilson 95%**(n = 100): 0건 [0.0, 3.7]% · 3건 [1.0, 8.5] · 5건 [2.2, 11.2] · 10건 [5.5, 17.4] · 15건 [9.3, 23.3]. 관측 5% 의 상한이 10% 아래로 내려오려면 n ≈ 300(상한 8.1%).
- **「악화」 합집합 오경보**(각 과제 단측 2.5%, 과제 수 k, 독립): k = 2 → 4.9% · 3 → 7.3% · 4 → 9.6%. 과제 사이 양의 상관(B1 공유)이면 이보다 낮다.
- **5-그램 Jaccard 한 글자 치환** = (L−9)/(L+1) — §1.4.

### 3.3 우리 설계와 비교

| 우리(정본) | 선행 | 판단 |
|---|---|---|
| 묶음 단위 짝 bootstrap, 유효 n 1,000(군집 보정 뒤 — D2-0096·0101) | Miller(묶음 SE, 짝 차이) | 같음. **보강**: 묶음 정의 = 분할 연결 성분(같은 사건·지문·근접 중복) + 기출 회차. 설계 효과(ICC)를 tune 분할에서 미리 재서 「유효 n」 환산식을 등록. 묶음 수를 문항 수와 함께 보고(Miller 표 3) |
| Tango CI + McNemar mid-p(주), 짝 bootstrap·짝 베이즈(민감도) — stop-rule §5 | Fagerland(mid-p 좋음) · Miller(묶음 무시하면 SE 과소) | mid-p 는 좋은 선택. **보강**: mid-p 는 문항 독립 가정 — 묶음이 있는 과제(115 쟁점·법령)는 묶음 bootstrap 이 주, 기출은 회차 ICC 가 작으면 mid-p 가 주. 둘이 갈리면 어느 쪽인지 등록(§6 [6]) |
| 과목별 하위 점수(D2-0162 ⑦) | Bowyer(소표본 CLT·bootstrap 미달) | **보강**: 하위 점수 구간 = Wilson(단일)·베타 사후 또는 짝 정확 검정(차이). 판정에는 안 씀 |
| GO = 모든 조건 충족 | Berger(교집합-합집합) | 같음 — 보정 없음의 근거로 인용 |
| 「어느 과제든 CI 상한 < 0 → 악화」(D2-0128) | Dror 2017(여러 셋의 다중 비교) | **보강**: 효과 0 에서 오경보 ≈ 7.3%(k = 3) 를 등록 문서에 적고, Holm 보정 여부를 사람이 정함(§6 [2]) |
| 표본 감사 300(2과제 × 100 + 신뢰성 벤치 100), 오류 > 10% 강등, Wilson 구간을 문항 카드에 | Northcutt·Gema·Vendrow(오류율 3~6%대, 순위 영향) | 문턱 10% 는 선례 오류율의 약 2~3배 — 맞다. **보강**: 강등 규칙의 작동특성(§3.2)을 등록 · 오류 유형(열쇠 틀림/문항 모호/답 여럿/시점 지남)을 나눠 셈 — 「시점 지남」은 법령 시점 tier 로 보냄 |
| 정답 열쇠 오류 처리: 「결과를 보기 전에, 양쪽에 똑같이」(stop-rule §9) | Vendrow(실패의 절반 이상이 라벨 잡음) | 같음. **추가 [추론]**: 열쇠가 틀린 문항은 「진짜 답을 아는 모델」을 깎는다 → 짝 차이 B1−B0 을 0 쪽(또는 음수 쪽)으로 끈다. 감사 결과로 고친 열쇠는 gate 를 열기 전에만 반영 |
| 문항 카드: 우연 정답률·선택지만 기준선(D2-0128 ③) | Balepur(보기만으로 다수 기준선 초과 11/12) | 같음. **보강 [추론]**: 선택지만 점수를 B0·B1 둘 다 재서, CPT 가 「보기 그럴듯함」만 올렸는지 본다(진단) |
| 사전 등록 두 벌·사람 서명·가짜 예측으로 돌려 본 결과(stop-rule §9) | van Miltenburg 2021 | 같음 — NLP 에서 드문 실천으로 인용 가능(신규성 주장은 아님) |
| 검정력: 등록 검정 코드로 작동특성 재계산(T-12) | Card 2020(사전 시뮬레이션, 사후 검정력 금지) | 같음. 판정 뒤 「사후 검정력」을 보고하지 않는다는 문장을 등록 문서에 |

### 3.4 설계 방향

- **채택**: 짝 차이, 묶음 bootstrap, mid-p, 교집합 GO, Wilson 감사 구간, 선택지만 기준선, 사전 등록·시뮬레이션 작동특성.
- **보강**: 묶음 정의 통일·설계 효과 사전 추정 · 소표본 하위 점수의 구간 방법 · 「악화」 오경보율 명시 · 감사 강등의 작동특성 명시 · 열쇠 오류의 방향성(아는 모델을 깎음)을 보고서 한계 절에.
- **기각**: 소표본(수백 미만)에서 CLT·단순 bootstrap 구간(Bowyer) · 사후 검정력(Card).

---

## 4. 봉인 시험(gate_once·final_heldout) 운영

### 4.1 선행

| 선례 | 무엇을 했나 | 확인 |
|---|---|---|
| Dwork et al., *The Reusable Holdout*, Science 2015(349(6248):636–638, [arXiv 1506.02629](https://arxiv.org/abs/1506.02629)) | 보존 셋을 거듭 물으면 적응적 과적합 → Thresholdout(잡음 섞은 답) | 검색 요약 |
| Roelofs et al., NeurIPS 2019 ([proceedings](https://papers.nips.cc/paper/9117-a-meta-analysis-of-overfitting-in-machine-learning)) | Kaggle 120 대회의 공개/비공개 리더보드 차이 → 적응적 과적합 거의 없음(분류·정확도 대회 위주, 예외 있음) | 검색 요약 |
| ARC Prize 2024 기술 보고([arXiv 2412.04604](https://arxiv.org/html/2412.04604v2)) | 공개 · 반비공개(상용 API 노출 위험) · 비공개 셋 셋. 반비공개와 공개 점수 차가 ±10%p 를 넘으면 과적합으로 봄 | 검색 요약 |
| GSM1k(§2.1) | 새 셋을 공개하지 않고 보관 | 검색 요약 |
| Humanity's Last Exam 의 비공개 보존 셋 | 과적합 점검용 비공개 셋을 둔다는 2차 자료만 | **미확인**(공식 출처 못 봄) — 인용하지 않음 |

### 4.2 우리와 비교·방향

- 우리: `gate_once` = 결정 번호로 1회용 토큰({B0, B1×2}), `final_heldout` = report 단계만, spine 장부 기록, 결과를 보고 바꾼 모델은 같은 gate 로 다시 평가 안 함(계획 P7.5·`docs/design/architecture.md` 「봉인 평가 접근 장부」 행 — 직접 확인). 선례보다 **엄격**하다(Kaggle 은 공개 셋을 여러 번 봄, ARC 는 반비공개를 여러 번 봄).
- **보강 ① — main 과적합 진단**(§0-8): gate 를 연 뒤 main 대 gate 차이(B1−B0 의 두 값)를 보고. ARC 의 ±10%p 같은 문턱은 우리에게 근거가 없으므로 **문턱 없이 보고만**(선행 연구 없음 — 우리 값이 아님).
- **보강 ② — 접근 기록의 범위**: 기준점 매트릭스·프론티어 API(선택 보고)는 gate·final 을 보지 않음(계획 P3 완료 행). 외부 API 로 봉인 문항을 보내면 상용 API 노출(ARC 의 반비공개 논리) → **봉인 문항은 외부 API 에 보내지 않는다**를 등록 문서에 명시 [추론 — 지금 계획은 프론티어를 「공개 벤치에만」으로 이미 제한].
- **보강 ③ — 평문 금지 범위**(Jacovi): 논문 본문·부록·발표 자료·공개 저장소·프롬프트 예시. 공개가 필요하면 암호화 + ND 라이선스 + 카나리아 문자열(카나리아는 「막는 장치」가 아니라 「흔적」일 뿐 — 비공식 재현 보고).
- **기각**: Thresholdout 식 잡음 응답 — 우리는 1회 개봉이라 필요 없음.

---

## 5. 채택하지 않은 것

- **Min-K%·Min-K%++ 를 오염 판정·가중에 쓰기**: 회원 추론의 한계(Duan·Das·Fu·Zhang SaTML). Min-K%++ 의 개선(WikiMIA AUROC +6~10)은 WikiMIA 처럼 분포가 갈린 평가 셋에서 잰 값이다(Das 의 비판 대상과 같은 종류 [추론]).
- **ConStat 식 참조 모델 정규화**: 「오염 없는 참조 모델」이 필요한데 우리 기준점 모델은 모두 기출 공개 뒤 공개된 것이라 참조로 못 쓴다 [추론]. 다음 판에 2022 이전 공개 모델이 있으면 재검토.
- **Yao 의 「일반화 기반」 탐지(오답 보기를 다른 문항 정답으로 교체)**: 우리 판정은 같은 출발점의 B1−B0 이라 출발 모델 오염은 상쇄된다. 우리 학습 쪽 누출은 통제 실험과 겹침 대조로 본다. 진단 후보로만 남김.
- **LLM decontaminator 를 그대로(GPT-4 판정)**: 외부 API 로 봉인 문항을 보내야 함(§4.2 ②) — 로컬 판정 모델로 같은 2단계 꼴만 씀.
- **Thresholdout**: 1회 개봉이라 불필요.
- **HLE 의 비공개 보존 셋 운영을 선례로 인용**: 공식 출처 미확인.
- **ARC 의 ±10%p 과적합 문턱을 가져오기**: 과제·규모가 달라 우리 값이 아님.
- **LegalBench·LawBench 의 분할 방식 비교**: 이번에 분할 서술을 확인하지 못함(LegalBench 는 검색에 분할·라이선스 정보가 없었음) — 관련 연구에는 과제 꼴만 인용.

---

## 6. 사람이 정할 것(제안 — 등록은 조율자가 `docs/decisions/open.md` 의 Q2 로)

```
── 사람이 정할 것 [1] ──
  변수      : 평가 문항끼리 「거의 같은 질문」으로 묶는 기준 — 질문이 짧을 때도 같은 문턱을 쓸지
              (계획 P3 「근접 문턱은 사람 값 — 추천 Jaccard 0.8」, config holdout.regroup_unit 의 question_near_dup)
  지금 값   : 정하지 않음(계획 추천 0.8 고정, 글자 5-그램, 틀 문구 제거 뒤)
  후보      : ① 0.8 고정 — 단순. 50자 미만 질문(115 의 24%)은 한 글자만 달라도 못 묶음
              ② 길이 적응 — 짧은 질문(예: 틀 제거 뒤 30자 이하)은 완전 일치만, 긴 질문(80자 이상)은 0.8, 사이는 선형; 기출은 줄기+보기로
              ③ 0.7 고정 — 짧은 질문도 묶지만 긴 질문에서 거짓 묶음이 늘고 거대 성분 경보가 잦아질 수 있음
  선행 연구 : 저장소 안 docs/research/2026-11-01_cleaning-prior-art.md §5.1(decon 길이 적응: 20토큰 이하 완전일치·50토큰 이상 0.8) ·
              이 문서 §1.4(㉠ 115 중앙 73자·기출 줄기 중앙 36자) / 저장소 밖 Lee et al. 문서 단위 0.8(문서 길이에서 잰 값 — 짧은 질문 값이 아님)
  영향      : 보존 v0.1 의 묶음 크기·거대 성분 경보 빈도·판정 과제의 유효 문항 수
  추천      : ② — 짧은 질문에서 0.8 고정이 한 글자 차이를 놓치는 것을 ㉠ 길이 분포가 보여 줌. 구간 끝값은 pbench 계약 회차가 표본 정밀도로 맞춤
  되돌리기  : 예 — v0.1 은 P3 자기 산출물, 1차 사전 등록 전이면 다시 냄(등록 뒤에는 바꾸지 않음)
```

```
── 사람이 정할 것 [2] ──
  변수      : 「어느 과제든 나빠졌다」 판정을 과제 여러 개에서 할 때 우연한 오경보를 어떻게 다룰지
              (decision.stop_rule.g1_any_task_negative = worsened)
  지금 값   : 과제마다 95% 구간 상한 < 0 이면 악화(보정 없음)
  후보      : ① 그대로 + 등록 문서에 「효과가 모두 0 이어도 약 7%(과제 3개) 오경보」를 적음 — 민감, 오경보 감수
              ② Holm 보정 — 오경보 ≤ 2.5%, 대신 실제 악화를 덜 잡음
              ③ 악화는 「경보」로만 두고 판정 문장에는 넣지 않음
  선행 연구 : 저장소 안 docs/research/2026-10-14_stop-rule.md §8(α 설계) / 저장소 밖 Dror et al. TACL 2017(여러 셋 다중 비교) · Berger 1982(GO 쪽은 보정 불필요)
  영향      : 판정 결과에 「악화」가 붙을 확률, 행동은 기본 행동 그대로라 일정 영향은 작음
  추천      : ① — 악화의 행동이 기본 행동과 같아 오경보 비용이 작고, 놓치는 비용(망가진 과제를 모름)이 더 큼. 숫자만 등록
  되돌리기  : 예 — 1차 사전 등록 전까지
```

```
── 사람이 정할 것 [3] ──
  변수      : 표본 감사로 판정 과제를 진단용으로 내리는 기준(holdout.audit_sample_per_task = 100, audit_max_error_rate = 0.10)
  지금 값   : 100문항 감사에서 관측 오류율 > 10% 면 강등
  후보      : ① 그대로 + 작동특성(참 10% → 42%, 12% → 67% 강등)을 등록 — 사람 시간 그대로
              ② Wilson 95% 하한 > 10% 일 때만 강등 — 확실히 나쁜 과제만 내림, 참 12~15% 과제가 대부분 남음
              ③ 감사를 과제당 200 으로 — 판정이 날카로워짐, 사람 시간 약 +1인일(예산 3인일 안 넘는지 확인 필요)
  선행 연구 : 저장소 안 config holdout.yaml 주석(D2-0096) / 저장소 밖 Northcutt 2021(평균 ≥ 3.3%) · Gema(MMLU 6.49%) · Vendrow 2025(GSM8K 5%) — 모두 영어·다른 벤치에서 잰 값
  영향      : 판정 과제 구성(최소 기출 + 1과제), 사람 시간 예산
  추천      : ① — 문턱 근처에서 대칭으로 작동하고 사람 시간이 그대로. 오류 유형(특히 「시점 지남」)을 나눠 세는 것만 더함
  되돌리기  : 예 — 감사 전까지
```

```
── 사람이 정할 것 [4] ──
  변수      : 「모델이 보지 못한 시기」를 자르는 기준점(holdout.recent_precedent_after 의 모델별 재절단 — D2-0040, 기출 시점 분리 하위셋)
  지금 값   : 「모델별 공개 컷오프」(정의가 보고 컷오프인지 공개일인지 적혀 있지 않음)
  후보      : ① 모델이 밝힌 학습 컷오프 — 시점 분리 문항이 많음, 실효 컷오프와 다를 위험
              ② 모델 공개일(보수) — 문항이 줄지만 「못 봤다」는 주장이 단단함
              ③ 실효 컷오프 추정(시기별 글의 혼란도 최소점) — 근거는 가장 좋으나 측정 작업이 생김
  선행 연구 : 저장소 안 architecture §8-7·D2-0040 / 저장소 밖 Cheng et al. COLM 2024(실효 ≠ 보고) · AntiLeak-Bench ACL 2025 · LiveCodeBench
  영향      : 시점 분리 판례 수·기출 시점 분리 하위셋 크기, 「보지 않은 사건」 주장의 강도, 2026 최종 보존분의 「노출 가능」 표지
  추천      : ② — 우리 주장(보지 않은 사건)을 가장 적은 가정으로 지킴. 문항이 너무 줄면 ①을 민감도로 함께 보고
  되돌리기  : 예 — 1차 사전 등록 전까지(목록은 그때 고정)
```

```
── 사람이 정할 것 [5] ──
  변수      : 출발 모델이 문항을 이미 봤는지 재는 탐침(완성 시험·Min-K%)의 지위와, 「탐침 양성 제외」 민감도의 「양성」 정의
              (holdout.contamination_probe_policy = sensitivity_report, D2-0128 ③)
  지금 값   : 탐침 양성 문항을 뺀 결과를 민감도로 함께 보고
  후보      : ① 그대로 — 탐침이 분포 차이(연도)에 반응해도 구별 못 함
              ② 탐침은 참고 열로 내리고, 「양성」 = 우리 학습 자료와의 겹침 대조 적중 ∪ 기준 모델 공개일 이전 시행·선고 — 관측 가능한 것만
              ③ 탐침을 빼고 시점 분리만
  선행 연구 : 저장소 안 architecture §8-7, related-work §2(Oren 의 가정) / 저장소 밖 Duan COLM 2024 · Das 2024 · Fu Findings NAACL 2025 · Zhang SaTML 2025(모두 영어 사전학습 데이터에서 잰 값)
  영향      : 문항 카드·판정 보고의 민감도 열, 논문의 오염 서술 범위
  추천      : ② — 회원 추론은 연도 비교에서 증거가 못 된다는 것이 선행의 공통 결론이고, 겹침 대조·시점은 우리가 직접 확인할 수 있음
  되돌리기  : 예 — 1차 사전 등록 전까지
```

```
── 사람이 정할 것 [6] ──
  변수      : 판정 차이(B1 − B0)의 주 검정 — 문항이 묶음(같은 사건·같은 법령·같은 회차)으로 얽힐 때 무엇을 주로 볼지
  지금 값   : Tango 구간 + McNemar mid-p 주, 묶음 bootstrap·짝 베이즈 민감도(stop-rule §5) — 계획 P3 고정 전 측정 행은 「묶음 단위 짝 bootstrap」을 T-12 가 갖출 것으로 적음
  후보      : ① 과제마다 하나로 — 묶음 있는 과제(115·법령)는 묶음 bootstrap 주, 기출은 tune 에서 잰 회차 ICC 가 작으면 mid-p 주(문턱 등록)
              ② 모든 과제 묶음 bootstrap 주, mid-p 는 민감도
              ③ 지금대로(mid-p 주)
  선행 연구 : 저장소 안 docs/research/2026-10-14_stop-rule.md §5 / 저장소 밖 Miller 2024(묶음 SE 최대 3.05배) · Fagerland 2013(mid-p, 독립 짝 자료) · Bowyer 2025
  영향      : 판정 구간 폭, 판단 불가 확률(작동특성 재계산 필요)
  추천      : ② — 한 규칙으로 단순하고, 묶음이 작으면 결과가 mid-p 와 거의 같아져 손해가 적음
  되돌리기  : 예 — 1차 사전 등록 전까지
```

새 사람 결정과 겹치는 열린 결정: Q2-097(거대 성분 문턱 — [1] 의 값에 따라 성분 크기 분포가 바뀌므로 [1] 먼저) · Q2-006(파생 층 임계 — 통제 실험 라벨로) · Q2-013(오염 판정식 — 의미 층 추가는 그 범위 안) · Q2-092(묶음 키 추가 — 기출은 보기가 이미 열쇠 재료라 일부 답함).

---

## 7. 논문 관련 연구 절 — 비교 포인트와 피할 주장

**비교 포인트(쓸 수 있는 것)**
1. 보존 분할: Kapoor & Narayanan 의 누출 분류(L1.2·L1.4·L3.1·L3.2)에 우리 장치(split-aware 정제·근접 중복 묶음·시점 분리·연결 성분 묶음)를 한 줄씩 대응.
2. 한국 법률 벤치(KBL·KCL·KoBLEX)는 평가 셋만 내고 학습 쪽 차단을 다루지 않는다 — 우리는 **같은 원천을 학습하면서** 문항을 막는 쪽이다(D2-0125).
3. 오염 통제 실험: Jiang 2024·Magar 2022·Palavalli 2024·Bordt 2025 와 같은 계열이며, 차이는 **한국어 법률 CPT 레시피 안에서**(재서술·사실 패턴 갈래와 sham 포함) 탐지기의 재현율·오경보율을 같이 잰다는 것.
4. 법령 시점: Prior et al.(ICAIL 2026, 독일)·KoLEG 와 나란히 — 우리는 RAG 가 아니라 CPT 아래 닫힌 책에서 시점 tier 를 나눠 잰다.
5. 통계: Miller(묶음·짝)·Bowyer(소표본)·Fagerland(mid-p)·Card(검정력)·van Miltenburg(사전 등록)의 권고를 따르고 작동특성을 사전 등록.

**피할 주장**
- 「오염 없음」·「출발 모델이 보지 않았음」을 탐침(Min-K% 등)으로 증명했다는 문장.
- 의도적 누출 실험·sham 대조·시점 분리·2층 차단목록 각각을 새 방법이라 부르는 것(모두 선례 있음).
- 「재서술 누출까지 막았다」 — 의미 층의 재현율을 통제 실험으로 재기 전에는 쓰지 않음.
- 「가장 최근 회차라 오염 없음」(KBL 식 문장) — 공개일 대조와 노출 표지를 함께 쓸 때만, 그것도 「가능성이 낮다」 수준으로.
- 과목별·회차별 소표본 점수의 차이를 유의하다고 쓰는 것(Wilson·베이즈 구간 없이).

---

## 8. 미확인·한계

- 「검색 요약」 표시 항목(Bordt·Cheng·AntiLeak·Yao·GSM1k·Jacovi·Palavalli 의 뒤 문장·Dwork·Roelofs·ARC·Berger)은 인용 전에 원문 대조가 필요하다.
- 후보 모델(Qwen3·Qwen3.5·Gemma 4 등)의 공개일과 2026 기출 시행일의 앞뒤는 이번에 확인하지 않았다(§1.3 ④ 는 확인 절차만 제안).
- §1.4 는 승인판 두 산출물만 쟀다. 법령 QA(파생)·형사법 판례 QA 의 길이는 재지 않았다.

## URL 목록 (조회 2026-11-06)

- https://pmc.ncbi.nlm.nih.gov/articles/PMC10499856/ (Kapoor & Narayanan)
- https://aclanthology.org/2021.eacl-main.113 (Elangovan)
- https://arxiv.org/html/2410.08731 (KBL)
- https://arxiv.org/html/2512.24572 (KCL)
- https://arxiv.org/html/2509.01324v1 · https://aclanthology.org/2025.emnlp-main.200.bib (KoBLEX)
- https://arxiv.org/abs/2409.20288 · https://nips.cc/virtual/2024/poster/97832 (LexEval)
- https://arxiv.org/html/2505.12864v4 (LEXam)
- https://arxiv.org/html/2403.07974v2 (LiveCodeBench)
- https://arxiv.org/abs/2403.12958 (Dated Data)
- https://arxiv.org/abs/2412.13670 · https://preview.aclanthology.org/setup/2025.acl-long.901 (AntiLeak-Bench)
- https://arxiv.org/abs/2605.23497 (Prior et al. ICAIL 2026)
- https://neurips.cc/virtual/2026/162622 (태국 법률 QA — 검색 요약만)
- https://arxiv.org/abs/2311.04850 · https://github.com/lm-sys/llm-decontaminator (Yang — LLM decontaminator)
- https://arxiv.org/abs/2406.13236 (Yao — 언어를 넘는 오염)
- https://arxiv.org/abs/2401.06059 (Jiang — GPT-2 통제 오염)
- https://aclanthology.org/2022.acl-short.18 (Magar & Schwartz)
- https://arxiv.org/abs/2407.08716 (Palavalli)
- https://arxiv.org/html/2410.03249v4 · https://icml.cc/virtual/2025/poster/45377 (Bordt)
- https://arxiv.org/abs/2402.07841 (Duan — MIMIR)
- https://arxiv.org/abs/2406.16201 (Das — blind baselines)
- https://arxiv.org/abs/2409.19798 (Zhang — MIA 는 증명 못함)
- https://arxiv.org/abs/2410.18966 (Fu — 탐지 가정)
- https://proceedings.iclr.cc/paper_files/paper/2025/hash/a2e3b4132ab2e0b7a21e6e75da7f91a9-Abstract-Conference.html (Min-K%++)
- https://proceedings.iclr.cc/paper_files/paper/2024/hash/46e624c244cff669223d488defd4e835-Abstract-Conference.html (Oren)
- https://mlanthology.org/neurips/2024/dekoninck2024neurips-constat · https://arxiv.org/abs/2405.16281 (ConStat)
- https://arxiv.org/abs/2405.00332 (GSM1k)
- https://arxiv.org/abs/2305.10160 (Jacovi)
- https://www.alignmentforum.org/posts/kSmHMoaLKGcGgyWzs/big-bench-canary-contamination-in-gpt-4 (카나리아 재현 — 비공식)
- https://arxiv.org/abs/2407.07890 (Training on the test task)
- https://arxiv.org/abs/2411.00640 · https://arxiv.org/html/2411.00640v1 (Miller)
- https://arxiv.org/abs/2503.01747 · https://arxiv.org/html/2503.01747v3 (Bowyer)
- https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3716987/ (Fagerland mid-p)
- https://aclanthology.org/2020.emnlp-main.745 (Card)
- https://arxiv.org/abs/1709.09500 (Dror TACL 2017) · https://aclanthology.org/P18-1128 (Dror ACL 2018)
- https://projecteuclid.org/euclid.ss/1032280304 (교집합-합집합 검정 해설 — Berger 1982 원문은 Technometrics 24(4))
- https://aclanthology.org/2021.naacl-main.51 (van Miltenburg — 사전 등록)
- https://arxiv.org/abs/2103.14749 (Northcutt)
- https://arxiv.org/abs/2406.04127 (Gema — MMLU-Redux)
- https://arxiv.org/abs/2502.03461 (Vendrow — platinum)
- https://aclanthology.org/2024.acl-long.555 (Balepur — 선택지만)
- https://arxiv.org/abs/1506.02629 (Dwork — reusable holdout)
- https://papers.nips.cc/paper/9117-a-meta-analysis-of-overfitting-in-machine-learning (Roelofs)
- https://arxiv.org/html/2412.04604v2 (ARC Prize 2024)
