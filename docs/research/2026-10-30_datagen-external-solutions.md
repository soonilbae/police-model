# 데이터 만들기 다섯 도구 — 외부 해법 조사와 「가져다 쓸까, 생각만 빌릴까」 (2026-10-30 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 작성: 2026-10-30 · 조사 역할(횡단). 조율자 요청: 플랫폼의 독립 도구 다섯 — ① 정제 ② 다르게 쓰기(CPT 재서술) ③ CPT 용 문답 ④ SFT·RL 용 데이터(지시·선호·검증 보상) ⑤ 최종 평가 문항(봉인) — 각각 외부 해법을 조사하고 「의존성으로 채택 / 생각만 빌려 직접 구현 / 1차 버전 개선」을 판단.
- 사람이 붙여 준 앞선 조사 두 건(재서술·문답)은 **검증 대상 주장**으로 다뤘다. 판정은 §8.
- 먼저 본 저장소 문서(다시 검색하지 않음): `docs/research/2026-10-22_related-work-by-stage.md`(정제·오염·합성 선행 — WRAP·EntiGraph·Dolma·FineWeb 등), `2026-10-24_cpt-qa-type-design.md`·`2026-10-24_pretraining-qa-types.md`(CPT 문답 유형·NVIDIA 사례), `2026-10-16_qa-utilization-prior-art.md`(평가 전환·RLVR 선례·KMMLU-Redux), `2026-10-15_spacing.md`(띄어쓰기 — kiwi), `2026-10-24_general-korean-benchmarks.md`, `docs/data/2026-10-22_domain-doc-qa-generation.md`, `docs/tools/prep.md`, `recipes/police/config.yaml` §synth(생성 규칙·감사·보정 값의 정본). 1차 버전은 `dsm/pipeline/stages/s02_clean/run.py`(자체 MinHash)·`s03_augment/run.py`(생성·감사)를 읽기만 했다.
- **수치 표기**: ㉠ = 이번에 내가 잰·조회한 값(PyPI·GitHub·Hugging Face API, 2026-10-30), ㉡ = 원문에서 읽은 값, ㉢ = 남에게 들은 값(옮기지 않고 「확인 안 됨」으로 둠). 확인 수준: 「본문」 = 논문 본문·소스 코드 확인, 「초록」 = 초록·카드·문서 페이지만, 「미확인」.
- **공급망 기준일**: 2주 규칙(공개 14일 미만 판 금지)의 경계 = 2026-10-16. 표의 「쓸 수 있는 판」은 그 날 이전 판이다(㉠).

---

## 0. 맨 위 — 우리 계획을 바꿔야 할 것

1. **생성 모델을 한 계열로만 쓰면 안 된다는 반증이 나왔다.** KORMo(arXiv 2510.09426, 10.8B 처음부터 학습, 본문)는 2단계에서 한국어 합성 데이터를 **Qwen3-30B-A3B 한 모델 생성분만** 쓴 실행이 한국어·영어 모두 무너졌다고(「model collapse」로 해석) 보고하고, 원인 첫째로 단일 생성 모델을 꼽았다 ㉡. 우리 조건(9B 이어 학습, 생성분은 도메인 몫의 일부 ≤30%)과 다르므로 「우리도 무너진다」는 뜻은 아니다. 하지만 지금 config 는 학습 데이터 생성 모델이 하나(`synth.generator_model` = qwen3-30b-a3b-instruct)다. 그리고 **생성 평가 문항은 그 문항을 만든 모델에게 유리하다**(arXiv 2509.26600, EMNLP 2026 — 각 모델이 스스로를 1위로 매김 ㉡초록). 이 둘을 함께 보면 이렇게 바뀌어야 한다. **재서술·문답 생성은 두 계열에 나눠 맡기고, 평가 문항 생성 모델은 학습 데이터를 만든 모든 계열과 달라야 한다.** 지금 규칙 `bench_generator_family_differs` 는 생성 모델 하나와만 다르면 된다 → §9 [1].
2. **1차 버전의 「seed 를 고정하면 산출이 같다」는 vLLM 에서는 보장되지 않는다.** 1차 `s03_augment` 는 「요청마다 seed 가 고정이고 서로 독립이라 산출 바이트가 안 바뀐다」고 적었다(D-0284 주석). 그런데 vLLM 기본 모드는 배치 구성에 따라 수치가 달라진다. 배치와 무관한 결정성은 `VLLM_BATCH_INVARIANT=1` 을 켜야 하고, 이 기능은 **베타**다. A100(연산 능력 8.0)을 지원하고 Qwen3 MoE 로 검증됐다고 되어 있으며, 속도 손해가 있다고 적혀 있다 ㉡문서 2026-10-12판. 「같은 입력 → 같은 바이트」를 생성 도구의 기준으로 둘지는 사람이 정할 값이다 → §9 [3].
3. **「물음으로 이끄는 재서술(FAQ 꼴)」은 모델이 쓴 답이 문답 정답 감사를 건너뛰는 뒷문이다.** FinePhrase(HF, COLM 2026)가 FAQ·튜토리얼 꼴이 좋다고 보고했고, 우리 config 의 재서술 문체에도 `question_led` 가 있다. 그런데 FAQ 꼴 재서술의 「답」은 모델이 쓴 글이다. 이 글이 재서술 검사(숫자·극성·양태·단서)만 거치면, 「문답의 답은 원문 구간」이라는 결정(정답 감사·코드 오답)을 비켜 간다 → §9 [2].
4. **외부 프레임워크는 다섯 도구 어디에도 실행 시 의존성으로 들이지 않는다(생각·프롬프트·공식만 빌림).** 이유는 다음과 같다(§1~§6 표).
   - **원격 수집이 기본으로 켜져 있다.** NeMo Data Designer 는 NVIDIA 수집 서버로, Ragas 는 자체 서버로, DeepEval 은 PostHog 로 보낸다(소스 확인 ㉠). 우리 프로그램은 오프라인이 원칙이다.
   - **의존성이 무겁다.** NeMo Curator 의 기본 의존에 Ray·torch·mecab·jieba 가 들어 있다 ㉠.
   - **정체됐다.** distilabel 은 원저자가 떠나 커뮤니티가 맡았고 마지막 판이 2025-01이다. Ragas 는 저장소가 옮겨졌고 마지막 판이 2026-01이다 ㉠.
   - **비결정적이다.** Curator 의 DiverseQA 후처리는 seed 없는 `random` 을 쓴다 ㉠소스.
   - **실패해도 통과시킨다.** DeepEval 은 품질 문턱을 못 넘어도 가장 높은 점수의 문항을 남긴다 ㉡문서.
5. **페르소나로 질문을 다양화하려면 Persona Hub 는 쓸 수 없다**(CC-BY-NC-SA-4.0 ㉠). 한국 통계로 만든 **Nemotron-Personas-Korea**(CC-BY-4.0, Gemma-4-31B-it 생성, 2026-04-20 ㉡카드)가 대안이다. 다만 새 외부 자료이므로 반입 결정이 먼저다 → §9 [5].
6. **금지 모델 목록의 「gpt」를 부분 일치로 대조하면 오픈 가중치 gpt-oss(Apache-2.0 ㉠)까지 걸린다.** 평가 문항 생성 계열 후보(§9 [1])와 엮인 해석 문제다 → §9 [4].

## 0.1 가장 중요한 발견 셋

1. **다섯 도구 모두 「직접 구현 + 외부 프롬프트·공식 차용」이 맞다.** 근거는 §0 ④ 다섯 가지다. 프레임워크가 해 주는 일(배치 추론·재개·병렬)은 우리가 이미 가진 vLLM 오프라인 배치와 spine 재개 규약으로 충분하다. 정작 가치가 있는 프롬프트 문구·필터 공식은 대부분 Apache-2.0 이라 출처를 표기하고 가져올 수 있다.
2. **우리의 「문답은 모델이 질문만, 답은 원문 구간」 설계는 조사한 공개 도구 어디에도 없다.** Curator DiverseQA·SDG Hub·Ragas·DeepEval 은 모두 모델이 답을 쓰고, 맞는지는 LLM 판정(SDG Hub 는 「부분적으로라도 뒷받침되면 YES」 ㉡프롬프트)으로 거른다. 그래서 외부 도구를 들이면 오히려 기준이 낮아진다. 논문에서는 이 점을 차이로 적을 수 있다(「새 방법」이라고 주장하지는 않는다 — AdaptLLM 이 이미 규칙 파생을 했다).
3. **한국어로 들어간 근거는 얇고 조건이 다르다.** 근거는 다음 셋뿐이다.
   - Nemotron Nano 2(§2.2) 1B 제거 실험 — 한국어 Global-MMLU: Common Crawl 38.8, FineWeb-2 35.3, DiverseQA-wiki 40.3, DiverseQA-crawl(영어 문답 번역) 42.0 ㉡본문. 조건은 1B 체크포인트(350B 토큰)를 100B 토큰 더 학습하고 그 절반을 다국어로 둔 것이다.
   - KORMo — 생성기를 섞으면 좋고 하나만 쓰면 붕괴했다.
   - FinePhrase — 영어 웹, 생성기 SmolLM2-1.7B. 「생성기를 1B 보다 키워도 이득 없음」 ㉡초록.

   한국어 **법률 원문**을 재서술한 공개 실험은 찾지 못했다 → **선행 연구 없음 — 우리가 처음 정하는 값**(문체별 사실 보존 실패율·채택률).

---

## 1. 정제(prep clean)

현재 v2 prep 판 1 = 표 정규화·PII 마스킹·미판정 라벨. 뒤로 미룬 것 = 띄어쓰기(kiwi)·줄끝 이음·exact/MinHash 중복 제거(보존 문서 대표 제외)·품질·관련성 판정(`docs/tools/prep.md` §1).

| 후보 | 하는 일 | 라이선스 ㉠ | 유지 ㉠ | 의존 무게 ㉠(기본 의존 수) | 한국어 | 결정성 | 판단 |
|---|---|---|---|---|---|---|---|
| **DataTrove** (HF) | Gopher 품질·반복, C4, FineWeb 품질 필터, MinHash·정확·문장 중복 제거, n-gram 오염 제거, ftfy·PII 서식기, vLLM 추론 | Apache-2.0 | 활발(push 10-27), 0.10.1 = 09-30 → **쓸 수 있음** | 가벼움(8: dill·fsspec·huggingface-hub≥1.6 등) | 단어 분절기에 `KiwiTokenizer`(kiwipiepy) 있음 ㉠소스 | 파일 샤드·결정적 해시 | **생각 빌림**. 필터 공식은 영어 웹 기준(불용어 비율·문장 끝 부호·글머리표 비율)이라 조문·별표·판례에 그대로 쓰면 오탐한다. 의존으로 들이면 우리 JSONL·manifest 계약이 그들의 Document/Reader 틀에 묶인다 |
| **NeMo Curator** (NVIDIA) | 휴리스틱 필터(문자열·반복·코드), 유니코드 재서식, C4 줄 제거, GPU 퍼지·의미 중복 제거, HTML 추출기 3종 | Apache-2.0 | 활발, 1.4.0 = 10-09 → 쓸 수 있음 | **무거움**(17: ray[data]≥2.57·torch·transformers·mecab·jieba·cosmos-xenna) | 일본어·중국어·태국어 불용어는 있고 한국어 전용은 없음 ㉠트리 | Ray 실행 | **채택 안 함**(무게·런타임 틀) |
| **Dolma toolkit** (AI2) | 태거·중복 제거(Rust BFF)·혼합 | Apache-2.0 | 정체(PyPI 마지막 1.2.1 = 2025-07-07) | numpy<2, tokenizers≤0.19.1, python<3.13 고정 → **vLLM 판과 충돌** | — | — | **채택 안 함**(고정 충돌). 사이드카 속성 꼴은 이미 prep 이 빌렸다(prep.md §13) |
| **data-juicer** (Alibaba) | 연산자 수백 개 | Apache-2.0 | 활발, 1.6.0 = 09-09 → 쓸 수 있음 | 무거움(29: streamlit·uv·gitpython·emoji 고정 등, 추가 포함 202) | 한국어 전용 연산 없음 | — | **채택 안 함**. 연산자 목록은 점검표로만 |
| **ftfy** | 모지바케 복원 | Apache-2.0 | 안정(6.3.1 = 2024-10) | 1 | **한국어 다바이트(CP949·EUC-KR) 모지바케는 못 고침** — 복원 대상이 단일바이트 문자표(latin-1·windows-125x·macroman·cp437)뿐 ㉠소스 | 결정적 | 한국어 원천에는 이득이 적다. 영어 replay 에서 깨진 글자가 실측될 때만 |
| trafilatura / resiliparse / selectolax | HTML 본문 추출·잔재 제거 | Apache-2.0(trafilatura 는 1.8 부터 — 옛 판 GPL) / Apache-2.0 / MIT | 활발. resiliparse 1.1.0(10-26)·selectolax 1.0.2(10-22)는 2주 미만 → 1.0.9·1.0.0 고정 | 41 / 14 / 1 | 언어 무관 | 결정적 | 우리 원천은 HTML 이 거의 없다(법령 API·PDF·HWP). **HTML 잔재가 실측될 때만 selectolax**(의존 1). 지금은 표준 라이브러리 `html.unescape` + 정규식 |
| **kiwipiepy** | 띄어쓰기·형태소 | Apache-2.0 ㉠(GitHub·PyPI 메타데이터) | 활발. 0.24.1(10-20)은 2주 미만 → **0.24.0(09-25) 고정** | 3 | 한국어 전용 | 모델 고정 시 결정적 | **채택**(이미 결정 — spacing 문서) |
| datasketch | MinHash LSH | MIT | 2.0.0 = 2026-07-05 | 34(추가 포함) | 언어 무관 | 순열 seed 고정 시 결정적 | **시험 대조용(개발 의존)만**. 실행 경로는 1차 방식의 자체 MinHash(고정 소금 + 일련번호 순열, 난수 없음 — `s02_clean/run.py` minhash) |

**추천: 직접 구현(1차 개선) + 공식 차용.**
- Gopher 반복 필터(중복 줄·문단 비율, 상위 n-gram 비중)와 C4 줄 규칙을 **글자 단위로 다시 정의**한다. 한국어는 어절 공백이 불안정하므로 단어 수 대신 글자·kiwi 형태소로 센다. 법령·판례에 맞는 문턱은 파일럿에서 정한다.
- Apache-2.0 코드 문구를 옮길 때는 NOTICE 에 출처를 적는다.
- MinHash 는 1차의 결정적 구현을 옮긴다. datasketch 를 개발 의존으로 두어 같은 문서쌍의 Jaccard 추정이 맞는지 시험에서 대조한다.
- 한국어 정규화: NFC(이미 함) + 한글 호환 자모(ㄱ U+3131 대 U+1100) 정규화 여부 실측 + 전각 영숫자·기호(NFKC 는 법령 기호 「①」 등을 바꾸므로 **전체 NFKC 금지**, 범위만 골라 바꿈).

**파일럿으로 정할 것**(prep 판 2 이후): ① 원천별로 영어 웹 필터 공식을 켰을 때의 오탐률. 원천마다 무작위 200건 중 「버려졌지만 멀쩡한」 비율을 사람이 읽는다. ② 글자 n-gram 크기(5·7·9)와 MinHash 밴드·행에 따른 판례 정본 ↔ AI Hub 판결서 겹침 재현율. 기준은 손으로 확인한 겹침쌍 100개다.

## 2. 다르게 쓰기(CPT 재서술 — `synth.rephrase`)

결정된 것: 원문 반복분의 절반을 재서술로 바꿈(B1, D2-0210), 문체 갈래 넷, 사실 보존 검사(숫자·극성·양태·단서 + 법률 경계어), 보정(정상 200 + 망친 40, 감도 ≥0.95, 헛경보 ≤0.15), 감사 오류율 ≤2%(config 정본).

| 후보 | 무엇 | 라이선스 ㉠ | 유지 ㉠ | 무게 ㉠ | 한국어 | 결정성 | 판단 |
|---|---|---|---|---|---|---|---|
| **DataTrove inference** | vLLM·SGLang 서버를 띄워 대량 생성, 체크포인트 재개(FinePhrase 가 이것으로 만듦 ㉡카드) | Apache-2.0 | 활발 | 가벼움 + vLLM | 프롬프트에 달림 | 서버 모드라 배치 비결정 | **생각 빌림**(체크포인트·재개 꼴). 우리는 vLLM 오프라인 배치 + spine 재개로 같은 일을 한다 |
| **NeMo Curator nemotron_cc 단계** | WikipediaParaphrasing·Distill·ExtractKnowledge·KnowledgeList·DiverseQA 프롬프트 ㉠소스 | Apache-2.0 | 활발 | 무거움(§1) | 프롬프트가 영어 | 후처리에 seed 없는 `random` | **프롬프트만 빌림**(번역·수정, 출처 표기) |
| **NeMo Data Designer** | 열 단위 합성 설계·검증기 | Apache-2.0 | 매우 빠르게 바뀜(10월에만 0.9.4→0.9.7 + 1.0.0rc1) → 쓸 수 있는 판 0.9.5(10-13) | 15(opentelemetry·prometheus 등) | — | — | **채택 안 함.** 원격 수집이 **기본 켜짐**(`NEMO_TELEMETRY_ENABLED` 기본 true, 보내는 곳 events.telemetry.data.nvidia.com ㉠소스) |
| distilabel (+Argilla) | 생성·AI 피드백 파이프라인, 사람 검토 UI | Apache-2.0 | **정체** — README 에 「원저자들은 다른 일로 옮김, 커뮤니티가 유지」 ㉠. PyPI 마지막 1.5.3 = 2025-01-28, Argilla 2.8.0 = 2025-03-10 | 16 | — | — | **채택 안 함** |
| Red Hat SDG Hub | 블록·흐름 YAML. 지식 주입 흐름(상세 요약·추출 요약·핵심 사실·문서 직접 문답 + 충실성 판정) | Apache-2.0 | push 10-29, PyPI 마지막 0.9.4 = 2026-06-11 | 13(litellm·mlflow-tracing·mcp) | 일본어·스페인어 흐름은 있고 한국어는 없음 ㉠트리 | LLM 판정 | **생각 빌림**(요약 → 그 요약에서 물음 갈래) |
| NAVER CLOVA Studio | API | 약관 **미확인** | — | — | 강함 | — | **채택 안 함**: 외부 API(오프라인 원칙 — 기본 꺼짐 선택지로도 권리 미확인). 오픈 가중치 HyperCLOVA X SEED 는 그 출력으로 학습한 모델 이름이 「HyperCLOVA X」로 시작해야 하고, 금지 용도에 「허가 없는 법률 자문」「불법 감시」가 있다 ㉡LICENSE |

**생성 모델 후보(2×A100 80GB, vLLM, 출력 학습 사용 가능 여부)** ㉠HF API·카드:

| 모델 | 라이선스 | 크기(BF16 가중치 근사) | 출력으로 학습 | 비고 |
|---|---|---|---|---|
| Qwen3-30B-A3B-Instruct-2507 | Apache-2.0 | 30B MoE 활성 3B(약 61GB) | 가능 | 비추론 전용 ㉡카드. 지금 config 값 |
| Qwen3.5-35B-A3B | Apache-2.0 | 36B MoE(약 72GB) | 가능 | 2026-02-24, 이미지-텍스트 모델(텍스트로 사용). 같은 Qwen 계열 |
| Gemma-4-26B-A4B-it / Gemma-4-31B-it | **Apache-2.0**(Gemma 4 부터 바뀜) | 26B MoE(약 52GB) / 31B(약 62GB) | 가능 | 2026-03-11. config 의 금지 목록(gpt·claude·gemini·llama)에 걸리지 않음(D2-0068 ③) |
| gpt-oss-120b | Apache-2.0 | MXFP4 약 61GB(㉢ — 직접 재지 않음) | 가능(라이선스상). 사용 정책 원문 **미확인** | 금지 목록의 「gpt」 부분 일치에 걸림 → §9 [4] |
| A.X-4.0-Light (SKT) / kanana-1.5-8b-instruct-2505 (Kakao) | Apache-2.0 / Apache-2.0 | 7B / 8B | 가능 | 한국어 강세 소형. A.X 4.0 이 Qwen2.5 기반인지 **미확인**(계열 판단에 필요) |
| ~~EXAONE 4.5 33B~~ | EXAONE 1.2-NC | — | **불가**(비상업) | 시각-언어 모델 |
| ~~K-EXAONE 2.0~~ | Apache-2.0 | 750B MoE 활성 37B | 가능 | **이 서버에서 못 돌림** — 예시가 H200 16장, vLLM 은 포크 ㉡README |
| ~~kanana-2-30b-a3b~~ | Kanana License | — | 조건부 — 출력으로 학습한 모델 이름에 「Kanana」 접두 의무 ㉡LICENSE | 배포 이름 제약 → 제외 |

**추천: 직접 구현(1차 개선).** 얇은 생성기를 둔다. vLLM 오프라인 배치를 쓰고, 프롬프트는 판 붙은 파일로 두며, 입력·모델 해시·샘플링·엔진 판을 manifest 에 남긴다. 검사는 이미 설계된 코드 검사를 쓰고, 검사기 보정을 통과해야 대량 생성을 연다. 이 생성기는 ③④⑤ 와 같은 생성 층을 공유한다.
- 프롬프트는 Nemotron-CC 의 Distill·ExtractKnowledge 문구와 FinePhrase 의 튜토리얼 꼴을 한국어 법률체로 옮겨 우리 문체 넷에 대응시킨다. Apache-2.0 / ODC-BY 출처를 표기한다.
- 1차 대비 바꿀 것: 문체 지정(1차는 낱말 바꾸기 수준, 새 글자 2-gram 중앙값 0.32 — config 주석), 생성 계열 둘(§0 ①), 결정성 모드 기록(§0 ②).

**파일럿으로 정할 것**: 문서 조각 600개(법령·행정규칙·판례 각 200, 길이 층화) × 생성 모델 2(Qwen3-30B-A3B-Instruct-2507, Gemma-4-26B-A4B-it) × 문체 4. 잴 값과 판단은 다음과 같다.
- 잴 값: ① 문체별·모델별 사실 보존 실패율(상한 2% 대비) ② 새 글자 2-gram 중앙값(다양성 하한 정할 재료 — config `diversity_min_median` 은 지금 null) ③ 거절·빈 양식 비율 ④ **통과 토큰 100만 개당 GPU 시간** ⑤ 사람 감사 200(뜻 보존).
- 판단: 실패율이 상한을 넘는 문체·모델 조합은 끈다. 두 모델이 모두 상한 안이면 둘 다 쓴다(§9 [1]).
- 「같은 토큰 예산 학습 비교」는 대리 모델 탐침(config `experiments`)의 일이고, 이 파일럿은 데이터 품질만 본다.

## 3. CPT 용 문답(`synth.qa_generation_rules`·`domain_doc_qa`)

결정된 것: 모델은 질문만 쓰고, 답은 원문 구간이다. 오답·거짓 진술은 코드가 값을 바꿔 만든다. 자기 완결 질문, 메타데이터 질문 금지, 조각당 최대 3, 정답 감사 200·오류 ≤2%, 생성 몫 상한(설명형 ≤30%) — config 정본.

| 후보 | 무엇 | 라이선스·유지 ㉠ | 우리 기준과 맞나 | 판단 |
|---|---|---|---|---|
| Curator `DiverseQAStage` + `DiverseQAPostProcessingStage` | 문서당 최대 8 문답(예·아니오·열린·객관식·비교·독해·문제 풀이), 후처리가 문답을 섞어 1~N 개를 원문 뒤에 붙임 ㉠소스 | Apache-2.0, 활발 | **어긋남**: 답을 모델이 씀, 근거 구간 없음, 후처리 `random.shuffle`·`random.randint` 에 seed 없음 → 비결정적 | **질문 유형 목록만 빌림**(우리 유형표 D2-0213 과 대조). 「원문 뒤에 붙임」은 이미 우리 결정(D2-0211) |
| SDG Hub `knowledge_infusion/enhanced_multi_summary_qa` | 상세 요약·추출 요약·핵심 사실·문서 직접 문답, 각각 「질문 목록 → 답 → 충실성 판정」 ㉠트리 | Apache-2.0, PyPI 06-11 이후 판 없음 | **어긋남**: 답을 모델이 씀, 충실성은 LLM 판정이고 「부분적으로라도 뒷받침되면 YES」 ㉡프롬프트 → 느슨함 | **생각 빌림**: 「요약을 먼저 만들고 그 요약에서 질문」은 질문 다양화 재료로 쓸 만하다(답은 여전히 원문 구간) |
| Ragas testset | 지식 그래프(분할·추출·관계) → 단일 홉·다중 홉(구체·추상) 질문, 참조 문맥 저장 ㉡문서 | Apache-2.0. **저장소가 vibrantlabsai 로 옮겨짐**, push 2026-02-24, PyPI 마지막 0.4.3 = 2026-01-13 | RAG 평가용 셋 생성. 기본 의존에 langchain 3종·openai·instructor. 원격 수집 기본 켜짐(`RAGAS_DO_NOT_TRACK` 로 끔 ㉠소스) | **채택 안 함.** 다중 홉은 CPT 시작 몫 0(D2-0213) |
| DeepEval Synthesizer | 문서·문맥에서 「골든」 생성, 진화 7종, 자기 완결·명료성 0~1 점수로 거름 ㉡문서 | Apache-2.0, 활발 | **실패해도 통과**: 3회 재시도 뒤 모두 미달이면 최고점을 남긴다 ㉡문서. 원격 수집 PostHog 기본 켜짐(`DEEPEVAL_TELEMETRY_OPT_OUT=1` ㉠소스). 기본 의존에 pytest 일가 | **채택 안 함.** 「자기 완결성」을 점수로 거르는 생각은 우리 정규식 검사 뒤 보조 신호로만 |

**추천: 직접 구현(1차 개선).** 순서는 다음과 같다.
1. 원문 조각을 고른다.
2. 모델이 질문과 「답이 들어 있는 원문 문장 인용」을 함께 낸다.
3. 코드가 인용을 원문에서 **정확히 찾는다**(정규화 뒤 부분 문자열). 못 찾으면 버린다.
4. 코드가 답 구간을 자른다(값·조문·요건).
5. 자기 완결 검사(정규식 — config 목록), 메타데이터 질문을 막는다.
6. 코드가 오답을 만든다(값 바꿈 — 근거에 이미 있는 값은 버림).
7. 같은 사실을 묻는 문항의 중복을 없앤다. 열쇠 = (원천 id, 답 구간 위치) + 질문 글자 MinHash.
8. 정답 감사 표본을 뽑는다.

외부 도구에서 빌리는 것은 질문 유형 문구(DiverseQA)와 「요약 → 질문」 변형(SDG Hub) 둘이다.

**파일럿으로 정할 것**(Q2-122 와 겹치지 않게 — 그 문항은 사람이 추후 확정): 조각 300 × 생성 모델 2. 잴 값은 ① 인용 정확 일치율(구간 고정이 몇 %에서 실패하나) ② 자기 완결 위반율 ③ 같은 사실 중복률 ④ 감사 오류율이다. 인용 일치율이 낮으면(예: 70% 미만 — 문턱은 파일럿 뒤 조율자 제안) 질문당 인용 길이·프롬프트를 고친다.

## 4. SFT·RL 용 데이터(지시·선호·검증 보상)

| 후보 | 무엇 | 라이선스·유지 ㉠ | 판단 |
|---|---|---|---|
| **Magpie**(arXiv 2406.08464, 학회판 미확인) | 정렬 모델에 대화 틀의 사용자 자리 직전까지만 넣어 모델이 질문을 스스로 쓰게 함. Llama-3-Instruct 로 400만 → 30만 선별 ㉡초록 | 코드 MIT, push 2025-03(정체) | **생각 빌림**(vLLM 으로 몇 줄). 한국어로 묻게 하려면 시스템 문장으로 언어를 고정해야 한다(한국어 실험은 **미확인**). Llama 생성 공개 Magpie 셋은 금지 목록(llama)에 걸려 **사용 불가** |
| Self-Instruct(ACL 2023) / Evol-Instruct(WizardLM) | 씨앗 지시에서 늘리기 / 깊이·폭 진화 | Apache-2.0 / **저장소 라이선스 없음** ㉠ | Evol 은 생각만(코드 복사 금지). 우리 도메인 지시는 원천 근거형이 중심이라 우선순위 낮음 |
| **Tülu 3 파이프라인 + RLVR**(arXiv 2411.15124, 본문) | 페르소나 약 25만으로 지시 합성, **8-gram 오염 검사**(시험 문항 토큰의 50% 넘게 한 학습 문항과 8-gram 이 겹치면 겹침, 학습셋이 어떤 평가의 2% 넘게 겹치면 오염), RLVR = 검증기가 맞다고 하면 고정 보상, GSM8K·MATH·IFEval 에서 오름 ㉡ | open-instruct Apache-2.0, 활발 | **생각 빌림**: 오염 판정 공식(§6), RLVR 보상 꼴. 학습 쪽 참고는 rl 도구 계약에서 |
| Persona Hub(Chan et al. 2024) | 페르소나 10억 | 데이터 **CC-BY-NC-SA-4.0** ㉠, 코드 저장소 라이선스 없음 | **사용 불가**(비상업·동일 조건) |
| **Nemotron-Personas-Korea** | 100만 레코드 × 페르소나 7종, 시·도 17·시군구 약 252, 성인만. KOSIS·대법원·NHIS 등 통계를 씨앗으로 Data Designer + **Gemma-4-31B-it** 로 생성 ㉡카드 | **CC-BY-4.0**, 2026-04-20 | **반입 후보**(§9 [5]). 112 신고·민원 상황 질문을 다양화하는 재료가 된다. 카드 안에 이름 처리 서술이 서로 어긋나므로(대법원 이름 자료 사용 대 「이름 제외」) 반입 전에 실물을 확인한다 |
| Nemotron-Post-Training-Dataset-v2 | NVIDIA 사후 학습 데이터 | CC-BY-4.0, 게이트 auto | 한국어 포함 여부 **미확인**. 생성 모델에 금지 계열이 섞였는지 행별로 확인해야 함 → 지금은 보류(일반 SFT 재료는 이미 D2-0103 으로 정함) |
| 선호 쌍 | 참고: Tülu 3 는 판정 모델로 고른 on-policy 선호(판정에 GPT-4o 계열 — 금지 계열) ㉡ | — | **직접 구현**: 채택 = 원문 근거 답, 거절 = **코드 섭동**(수치·극성·조문·경계어 바꿈 — 오답 생성기와 같은 코드). LLM 판정 없이 선호 쌍을 만든다. 사실성 선호의 선행(FactTune 등)은 이번에 **다시 확인하지 않음** |
| 검증 보상 | 우리 규칙 파생 과제(span·cloze·참거짓·4지·값·순서 — config `verifiable_forms`) | — | **직접 구현**(derive 가 이미 정답을 코드로 고정). 보상 해킹 대조는 기존 결정(같은 데이터 SFT 갈래 — related-work §0 ⑤) |

**추천: 직접 구현.** 생성 층은 ②와 공유한다. 지시는 원천 근거형 우선이고, Magpie 식 자유 질문은 일반 몫에 한정하며 금지 계열 모델로는 만들지 않는다. 선호 쌍은 코드 섭동으로 만들고, 보상은 derive 검증기를 쓴다.

**파일럿으로 정할 것**: ① 코드 섭동 거절 답이 너무 쉬운지 본다. 기준 모델이 섭동 답을 고르는 비율(0%에 가까우면 선호 신호가 약함). ② Magpie 식 한국어 질문의 언어 일탈률·중복률(500건). ③ (반입이 승인되면) 페르소나를 붙였을 때와 안 붙였을 때 질문 다양성(새 글자 2-gram·주제 군집 수).

## 5. 최종 평가 문항(봉인)

결정된 것(D2-0232 ③): 시범 50 → 본 약 800(매뉴얼 500·교재 300), 경찰 전문가 1명 전수 검토, 생성 모델은 로컬 최대, 백서는 생성 재료로만. 평가 생성 모델은 학습 생성 모델과 다른 계열(D2-0035). 생성분은 final_heldout 금지, main 만(D2-0091 ①).

| 후보·선행 | 무엇 | 판단 |
|---|---|---|
| Ragas·DeepEval·SDG Hub `rag_evaluation` | 모델이 쓴 참조 답 + LLM 근거성 판정 | **채택 안 함**(§3 이유 + 원격 수집) |
| 자기 편향 — *When LLMs Benchmark Themselves*(arXiv 2509.26600, EMNLP 2026, 초록) | 기계번역(+Chatbot Arena)에서 시험 생성자·판정자 역할이 각각 자기 점수를 올리고, 둘을 겹치면 커짐. 원문 다양성을 높이면 일부 줄어듦 ㉡ | **채택(규칙으로)**: 평가 생성 계열 ≠ 모든 학습 데이터 생성 계열(§9 [1]). 판정은 LLM 이 아니라 원문 구간 일치로 한다 |
| SILENCER(arXiv 2505.20738, 초록) | 여러 생성자 벤치에 가중을 줘 생성자 편향 완화 ㉡ | 참고만(800문항 규모에서 여러 생성자는 과함) |
| GSM1k(arXiv 2405.00332, 초록) | GSM8K 꼴을 본뜬 새 문항에서 최대 8% 하락, 여러 계열이 거의 모든 크기에서 과적합 ㉡(최신판 초록 — 옛 판 수치와 다를 수 있음) | 「공개 안 한 새 문항」의 근거. 우리 봉인 = 해시만 등록부에 두고 원문은 학습 경로 밖 |
| tinyBenchmarks(ICML 2024, 초록) | MMLU 1.4만 → 100문항으로 성능 추정 ㉡ | 문항 분석의 근거. 다만 **우리 기준 모델이 8개 안팎이라 IRT 모수 추정은 불안정**(선행 연구 없음 — 우리 조건). 고전 문항 분석(정답률·변별도 점이연)으로 대신하고 IRT 는 보류 |
| KMMLU(arXiv 2402.11548)·KMMLU-Redux(2507.08924) | 한국 시험 원문 35,030 문항, 사람 평균 62.6% ㉡초록. Redux 는 원판 오류를 고침(저장소 10-16 문서) | 「시험 원문 + 사람 정정」이 한국어 평가 구축의 표준 꼴. 우리 생성 문항은 이보다 신뢰가 낮으므로 판정 밖 보조(이미 결정) |
| KoSimpleQA(arXiv 2510.18368, 초록) | 1,000 문항, 크라우드(셀렉트스타·플리토) 작성, 근거 필수 + 2단계 검증, 최고 33.7% ㉡ | 「근거 필수 + 2단계 검증」 꼴을 따른다(우리는 전문가 1명 전수 + 원문 구간 자동 검증) |
| 오답(distractor) 생성 | 우리는 코드 생성(결정) | 그대로. 오답이 너무 쉬운지는 문항 분석 변별도로 본다 |

**추천: 직접 구현**(③ 의 문답 생성기를 평가 설정으로 다시 씀 — 같은 코드, 다른 생성 계열·다른 문서 묶음). 봉인 절차는 다음과 같다.
1. **생성 전에** 평가용 문서를 문서 단위로 분리한다(이미 결정).
2. 생성분 ∩ 보존 = 0 검사, 그리고 평가 문항 ↔ 학습 전체의 n-gram 겹침 검사(§6).
3. 문항 원문은 학습 경로 밖에 두고 해시만 등록부에 둔다. 카나리 문자열을 넣는다.
4. 외부 API 로 보내지 않는다.
5. 첫 기준 모델 평가 뒤 고전 문항 분석으로 「모두 맞힘·모두 틀림·변별도 음수」 문항을 전문가에게 되돌린다.

**파일럿으로 정할 것**(시범 50): 생성 계열 후보 둘로 각각 50을 만들어, 전문가 수정률과 원문 구간 자동 검증 통과율을 견준다. 수정률이 낮은 쪽을 본 생성에 쓴다.

## 6. 가로지르는 것 — 중복 제거·오염 검사

| 후보 | 무엇 | 판단 |
|---|---|---|
| lm-eval 오염 제거 | GPT-3 부록 C 를 따라 **13-gram** 하나라도 겹치면 오염 ㉡문서 | 단독 사용은 이미 기각(Q2-013 「13-gram 단독 방식은 쓰지 않음」). 한국어는 공백 토큰 13-gram 이 매우 길어 재현율이 낮다 |
| DataTrove `decont/n_grams.py` | 기본 n=12. 답(label) n-gram, 선택적으로 질문 n-gram, 질문·답 경계를 걸친 n-gram 까지 색인 ㉠소스 | **생각 빌림**: 「답 + 경계 n-gram」 색인 꼴을 우리 파생 층 차단에 쓴다. 단위는 kiwi 형태소 또는 글자 |
| Tülu 3 | 8-gram, 시험 토큰 50% 넘게 겹침 → 문항 겹침, 2% 넘으면 셋 오염 ㉡본문 | 기준값 **참고 후보**(Q2-006 파생 층 임계 실측 때 비교 행으로) |
| 오염 탐침(Oren·Golchin·Min-K% 등) | 저장소 10-22 문서에 있음 | 다시 조사하지 않음 |

**추천**: 차단 층은 이미 결정된 2층(ID 층 + 파생 층)을 그대로 두고, 파생 층의 n-gram 단위·n·문턱은 Q2-006 실측에서 Tülu 3 값과 13-gram 을 비교 행으로 넣는다.

## 7. 도구별 요약

| 도구 | 추천 | 외부에서 빌리는 것(출처 표기) | 의존성으로 들이는 것 |
|---|---|---|---|
| ① 정제 | 직접 구현(1차 MinHash 이식) | Gopher 반복·C4 줄 규칙(DataTrove/Curator, Apache-2.0)을 글자·형태소 단위로 재정의 | kiwipiepy 0.24.0(이미 결정). 개발 의존: datasketch(대조 시험) |
| ② 재서술 | 직접 구현(1차 개선 — 문체·두 계열·결정성 모드) | Nemotron-CC Distill/ExtractKnowledge 프롬프트, FinePhrase 튜토리얼 꼴 | vLLM(이미 있음) |
| ③ CPT 문답 | 직접 구현(인용 정확 일치로 답 구간 고정) | DiverseQA 질문 유형 문구, SDG Hub 「요약 → 질문」 | 없음 |
| ④ SFT·RL | 직접 구현(코드 섭동 선호·derive 보상) | Magpie 틀 비우기, Tülu 3 오염 공식·RLVR 보상 꼴 | 없음(페르소나 데이터는 반입 결정 뒤) |
| ⑤ 평가 문항 | 직접 구현(③ 재사용, 다른 계열·봉인) | KoSimpleQA 근거 필수 + 2단계 검증, 문항 분석 | 없음 |

## 8. 붙여 준 앞선 조사의 주장 — 판정

| 주장 | 판정 | 근거 |
|---|---|---|
| InstructLab SDG 는 2026-04-30 보관 처리, SDG Hub 로 이전 | **맞음** | GitHub 「archived by the owner on Apr 30, 2026」, README 가 sdg_hub 로 안내 ㉠ |
| SDG Hub 에 문서 기반 지식 흐름(충실성 판정·필터, 추출 요약, 상세 요약, 핵심 사실) | **맞음**(보충) | `knowledge_infusion/enhanced_multi_summary_qa/{detailed_summary, extractive_summary, key_facts, doc_direct_qa}` 각각 `evaluate_faithfulness` ㉠. 다만 판정이 느슨함(§3), PyPI 06-11 뒤 새 판 없음 |
| NeMo Curator DiverseQAStage + 후처리로 원문에 붙임 | **맞음**(보충) | 소스 확인 ㉠. 답을 모델이 쓰고, 후처리가 seed 없는 난수라 비결정적 |
| NVIDIA 가 재서술에 Qwen3-30B-A3B 사용, Nemotron Nano 2 보고서 §2.2 에 한국어 Diverse QA 포함 | **맞음, 단 한정** | §2.2.1: 「합성 재서술은 대부분 Qwen3-30B-A3B 로 바꿈(Mistral NeMo 12B 에서)」 ㉡. 다국어 Diverse QA 15개 언어(한국어 포함) = 영어 문답을 Qwen3-30B-A3B 로 번역한 것 + 위키백과에서 생성한 것 ㉡. **「Instruct-2507」이라고는 적혀 있지 않음** |
| Qwen3-30B-A3B-Instruct-2507: Apache-2.0, 비추론 | **맞음** | 카드 ㉡ |
| EXAONE 4.5 는 비상업 | **맞음** | 「EXAONE AI Model License Agreement 1.2 - NC」, 33B 시각-언어 모델 ㉡카드 |
| K-EXAONE 2.0 은 Apache-2.0, 750B | **맞음, 그러나 우리와 무관** | README: Apache-2.0, 750B·활성 37B, 2026-07-31 ㉡. H200 16장 예시, vLLM 포크 → 이 서버에서 못 돌림 |
| distilabel(+Argilla)은 이제 커뮤니티 유지 | **맞음** | README 첫 줄 ㉠. PyPI 마지막 2025-01-28(distilabel)·2025-03-10(Argilla) — 「정체」로 읽어야 함 |
| FinePhrase: FAQ·튜토리얼 꼴이 단순 재서술보다 낫다 | **부분 확인** | 초록: 표·수학·FAQ·튜토리얼 같은 구조화 꼴이 큐레이션 웹과 기존 합성법보다 일관되게 나음, 생성기를 1B 넘게 키워도 이득 없음, 섞는 원문 선택이 성능을 크게 좌우 ㉡. 「FAQ 대 단순 재서술」의 직접 수치는 **확인 못 함**. 조건: 영어 FineWeb-Edu, 생성기 SmolLM2-1.7B, ODC-BY. 공개 셋의 충실성 문제를 지적한 커뮤니티 점검이 있으나 미러에서만 봄(**미확인**) |
| WRAP | **맞음** | ACL 2024, C4 에서 약 3배 빠름, 13과제 0-shot +2점 이상 ㉡ |
| NAVER CLOVA Studio(API, 약관 확인 필요) | **약관 미확인** | 출력 학습 사용 조항을 찾지 못함. 외부 API 라 기본 꺼짐 선택지로만 가능. 오픈 가중치 SEED 는 이름 의무·법률 자문 금지(§2) |
| Ragas testset(지식 그래프, 다중 홉) | **맞음**(보충) | 문서 ㉡. 저장소 이전, 2026-01 뒤 새 판 없음, 원격 수집 기본 켜짐 |
| DeepEval Synthesizer | **맞음**(보충) | 진화 7종·품질 거름 ㉡. 실패해도 통과·원격 수집 기본 켜짐 |
| NeMo Curator 또는 DataTrove(+Data Designer)를 재서술 틀로 | **추천 기각** | Curator 무게, Data Designer 원격 수집 기본 켜짐·잦은 판 변경, DataTrove 는 공식만 빌림(§2) |
| 변형 셋(뜻 보존 재진술 / 설명 재구성 / 근거 FAQ), 파일럿 500~1,000 문서 · 2 모델 × 3 변형 · 통과 100만 토큰당 비용 · 같은 토큰 예산 비교 | **대체로 맞음** | 우리 config 는 문체 넷. 「근거 FAQ」는 §9 [2] 의 조건이 필요. 같은 토큰 예산 비교는 대리 모델 탐침의 일(§2) |
| 문답 일반 원칙(자기 완결, 근거 구간 저장, 유형 다양성, 같은 사실 중복 제거, 생성 전 문서 단위 평가 분리) | **맞음 — 이미 결정에 있음** | config `qa_generation_rules`·D2-0207 ③ |

## 9. 사람이 정할 것(open.md Q2 등록 제안 — 번호는 조율자가)

```
── 사람이 정할 것 [1] ──
  변수      : 「학습 데이터를 만드는 생성 모델을 몇 계열로 둘지」와 「평가 문항을 만드는 모델이 어느 계열과 달라야 하는지」
              (config synth.generator_model · synth.bench_generator_family_differs)
  지금 값   : 학습 생성 = qwen3-30b-a3b-instruct 하나 · 평가 생성 = 그것과 다른 계열(이름 미정)
  후보      : (가) 지금대로 — 학습 한 계열, 평가는 다른 한 계열(Gemma 4 등). 가장 단순하지만 단일 생성기 위험을 그대로 진다
              (나) 학습 = 두 계열(Qwen3-30B-A3B-Instruct-2507 + Gemma-4-26B-A4B-it, 문서 단위 고정 seed 배정),
                   평가 = 그 둘과 다른 세 번째 계열(gpt-oss-120b — [4] 해석이 필요 — 또는 국산 Apache 소형)
              (다) 학습 = 두 계열, 평가 = 둘 중 하나 + 전문가 전수 검토로 보완. 생성 계열 편향이 평가에 남는다
  선행 연구 : 저장소 안 config 주석(D2-0035 계열 분리) / 저장소 밖 KORMo arXiv 2510.09426(10.8B 처음부터 학습, Qwen3-30B-A3B 단일 생성 한국어 합성만 쓴 2단계가
              붕괴 — 우리와 조건 다름) · arXiv 2509.26600(생성 벤치는 생성 모델을 1위로 — 기계번역 과제)
  영향      : 재서술·문답 파일럿이 모델 2개가 됨(이미 파일럿 안에 있음), 생성 GPU 시간은 같은 양을 나눠 맡으므로 크게 늘지 않음(모델 교체 적재 시간만).
              평가 생성 후보가 좁아짐
  추천      : (나) — 단일 생성기 붕괴 보고와 생성 벤치 자기 편향을 함께 피하는 유일한 안이고, 파일럿 비용이 이미 잡혀 있다
  되돌리기  : 가능(생성은 산출물 단위라 계열을 바꿔 다시 만들면 됨). 평가 문항을 봉인한 뒤에는 바꾸기 어렵다
```

```
── 사람이 정할 것 [2] ──
  변수      : 「물음으로 이끄는(FAQ 꼴) 재서술」을 허용할지와 어떤 검사를 거치게 할지 (config synth.rephrase.styles 의 question_led)
  지금 값   : question_led 가 문체 넷 가운데 하나 · 검사는 재서술 사실 보존 검사만
  후보      : (가) 뺀다 — 문체 셋. 문답의 「답 = 원문 구간」 원칙이 깨끗이 지켜진다. FinePhrase 의 FAQ 꼴 이득을 포기한다
              (나) 허용하되 답 문장마다 원문 문장 대응(인용 정확 일치 또는 사실 보존 검사 통과)을 요구 — 문답과 같은 기준
              (다) 허용, 지금처럼 재서술 검사만
  선행 연구 : 저장소 안 config qa_generation_rules · D2-0210 / 저장소 밖 FinePhrase arXiv 2604.13977(영어 웹, SmolLM2-1.7B 생성 — 구조화 꼴 우위, 직접 수치 미확인)
  영향      : (나)는 검사 코드 하나가 늘어 채택률이 떨어질 수 있다(파일럿에서 잼). (다)는 모델이 쓴 답이 감사 없이 CPT 에 들어간다
  추천      : (나) — 꼴의 이득은 살리고, 이미 정한 「답은 원문에서」 기준을 같은 높이로 지킨다
  되돌리기  : 가능(문체 목록·검사 설정)
```

```
── 사람이 정할 것 [3] ──
  변수      : 「생성 도구의 재현 기준」 — 같은 입력·모델·설정이면 바이트까지 같아야 하나
  지금 값   : 정한 값 없음(1차는 seed 고정으로 같다고 적었으나 vLLM 기본 모드에서는 보장 안 됨)
  후보      : (가) 바이트 동일 요구 — vLLM 배치 불변 모드를 켬(베타, A100 지원, 속도 손해 미측정)
              (나) 산출물을 불변으로 보관하고 입력·모델 해시·샘플링·엔진 판·모드를 manifest 에 남김. 다시 돌리면 채택률·검사 통과율이 허용 폭 안이면 같다고 봄
              (다) (나)를 기본으로 하고, 파일럿에서 배치 불변 모드의 속도 손해를 재어 작으면(예: 25% 이하) (가)로 올림
  선행 연구 : 저장소 밖 vLLM 문서 「Batch Invariance」(2026-10-12판, 베타, 연산 능력 8.0 이상, Qwen3 MoE 검증) / 우리 측정 없음 — 선행 연구 없음
  영향      : 논문 재현성 서술과 「배포 전 깨끗한 폴더에서 다시 만들어 산출물 번호가 같은지 확인」(D2-0232 ②)의 범위가 달라진다 — 생성물은 (나)면 그 확인에서 빠진다
  추천      : (다) — 재현 약속을 실측 없이 걸지 않고, 비용이 작으면 더 강한 쪽을 택한다
  되돌리기  : 가능(모드 스위치). 이미 만든 산출물의 바이트는 바뀌지 않음
```

```
── 사람이 정할 것 [4] ──
  변수      : 「금지 모델 목록의 gpt 가 오픈 가중치 gpt-oss 도 뜻하는가」 (config qa.llm_generated_policy.prohibited_models 의 대조 방식)
  지금 값   : [gpt, claude, gemini, llama], 부분 일치 — 계약 판 7 에서 대조 방식 확정 예정
  후보      : (가) 포함 — gpt-oss 출력도 금지(이름 기준, 단순)
              (나) 제외 — 금지 이유가 API 약관(출력으로 경쟁 모델 개발 금지)이라면 Apache-2.0 가중치인 gpt-oss 는 해당 없음. 단 gpt-oss 사용 정책 원문 확인 뒤
              (다) 보류 — 지금은 쓰지 않고, [1] 에서 세 번째 계열이 꼭 필요할 때 다시 묻는다
  선행 연구 : 저장소 안 D2-0068 ②③·D2-0089 ③(금지 근거) / 저장소 밖 gpt-oss-120b HF 라이선스 태그 Apache-2.0(사용 정책 원문 미확인).
              KORMo 가 GPT-oss(120B)로 한국어 합성 데이터를 만들어 공개
  영향      : [1] (나)의 평가 생성 후보, 일반 SFT 재료 가운데 gpt-oss 생성분의 사용 가능 여부
  추천      : (다) — 사용 정책 원문을 확인하기 전에 금지 근거를 넓히거나 좁히지 않는다. [1] 은 국산 Apache 소형으로도 성립한다
  되돌리기  : 가능
```

```
── 사람이 정할 것 [5] ──
  변수      : 「Nemotron-Personas-Korea 를 SFT 질문 다양화 재료로 반입할지」
  지금 값   : 반입 안 됨(이번 조사에서 처음 발견)
  후보      : (가) 반입(등록 + 질문 생성의 조건 문맥으로만, 페르소나 글 자체는 학습하지 않음)
              (나) 반입하지 않음 — 질문 다양화는 원천 문서·Magpie 식 틀 비우기로만
              (다) 표본 1만 건만 반입해 ④ 파일럿에서 효과(질문 다양성)를 본 뒤 결정
  선행 연구 : 저장소 밖 Tülu 3(페르소나 약 25만으로 지시 합성 — 영어) · 데이터 카드: CC-BY-4.0, Gemma-4-31B-it 생성, KOSIS·대법원 등 통계 씨앗 /
              저장소 안 docs/data/external-intake-procedure.md(반입 절차)
  영향      : 권리 = CC-BY-4.0(출처 표기 의무), 생성 계열 = Gemma — [1] 에서 Gemma 를 학습 생성 계열로 쓰면 평가 생성에서 Gemma 를 피해야 하는 이유가 하나 더 생김.
              카드의 이름 처리 서술이 서로 어긋남 → 반입 전 실물 확인
  추천      : (다) — 효과가 확인되지 않은 100만 건을 들이기 전에 작은 표본으로 잰다(파일럿 우선)
  되돌리기  : 가능(등록만 지우면 됨, 학습 투입 전)
```

## 10. 채택하지 않은 것(이유)

- **NeMo Curator 를 의존성으로**: 기본 의존에 Ray·torch·transformers·mecab·jieba·cosmos-xenna ㉠. 경찰관이 내려받는 프로그램의 무게 원칙에 어긋난다.
- **NeMo Data Designer**: 원격 수집 기본 켜짐(NVIDIA 서버) ㉠, 한 달에 판 다섯.
- **Dolma toolkit**: numpy<2·tokenizers≤0.19.1·python<3.13 고정 → vLLM 판과 충돌 ㉠.
- **data-juicer**: 기본 의존 29(streamlit·uv·gitpython 포함) ㉠. 한국어 전용 연산이 없다.
- **distilabel·Argilla**: 원저자 이탈, 마지막 판 2025 상반기 ㉠.
- **Ragas·DeepEval**: 원격 수집 기본 켜짐, 모델이 쓴 정답 + LLM 판정, DeepEval 은 실패해도 통과 ㉠㉡. Ragas 는 2026-01 뒤 판이 없다.
- **SDG Hub 를 의존성으로**: litellm·mlflow-tracing·mcp 의존, LLM 충실성 판정이 「부분 뒷받침이면 YES」로 느슨하다.
- **ftfy 를 기본 정제에**: 한국어 다바이트 모지바케를 못 고친다 ㉠소스.
- **Persona Hub**: CC-BY-NC-SA-4.0.
- **EXAONE 4.5 / Kanana-2 / HyperCLOVA X SEED 를 생성 모델로**: 비상업 / 파생 모델 이름 접두 의무 / 이름 의무 + 금지 용도(법률 자문·감시).
- **K-EXAONE 2.0**: 750B — 이 서버에서 못 돌린다.
- **IRT 모수 추정**: 응답자(모델)가 8개 안팎이라 불안정하다. 고전 문항 분석으로 대신한다(선행 연구 없음 — 우리 조건).
- **13-gram 단독 오염 판정**: 이미 기각(Q2-013).

## 11. 공급망·라이선스 메모(2026-10-30 조회 ㉠)

- 2주 규칙 때문에 지금 막히는 최신 판(이전 판으로 고정): kiwipiepy 0.24.1(10-20) → 0.24.0 · resiliparse 1.1.0(10-26) → 1.0.9 · selectolax 1.0.2(10-22) → 1.0.0 · vllm 0.32.0(10-18) → 0.31.0 · deepeval 4.3.2 · data-designer 0.9.6/0.9.7 · py-data-juicer 1.6.1.
- 원격 수집을 끄는 스위치(혹시 개발 시점에 쓸 때): `NEMO_TELEMETRY_ENABLED=false`(Data Designer), `RAGAS_DO_NOT_TRACK=true`, `DEEPEVAL_TELEMETRY_OPT_OUT=1`.
- 프롬프트·공식을 옮길 때: Curator·DataTrove·SDG Hub = Apache-2.0(NOTICE 에 출처), FinePhrase 데이터 = ODC-BY(프롬프트 문구는 논문·카드 인용), Evol-Instruct·Persona Hub 코드 = 저장소 라이선스 없음(코드 복사 금지, 생각만).
- 생성 모델 권리: Qwen3·Qwen3.5·Gemma 4·gpt-oss·A.X-4.0-Light·kanana-1.5 = Apache-2.0(출력 학습 사용 가능). EXAONE 4.x = NC. Kanana-2·HyperCLOVA X SEED = 출력으로 학습한 모델에 이름 의무.

## 12. 출처(조회 2026-10-30)

- Nemotron Nano 2 보고서 arXiv 2508.14444(본문 v4 HTML): https://arxiv.org/abs/2508.14444
- KORMo arXiv 2510.09426(본문 v1 HTML): https://arxiv.org/abs/2510.09426
- FinePhrase 논문 arXiv 2604.13977(초록): https://arxiv.org/abs/2604.13977 · 데이터 카드 https://huggingface.co/datasets/HuggingFaceFW/finephrase
- WRAP, ACL 2024: https://aclanthology.org/2024.acl-long.757/
- Tülu 3 arXiv 2411.15124(본문 v5 HTML): https://arxiv.org/abs/2411.15124
- Magpie arXiv 2406.08464(초록): https://arxiv.org/abs/2406.08464
- When LLMs Benchmark Themselves arXiv 2509.26600(초록): https://arxiv.org/abs/2509.26600 · SILENCER arXiv 2505.20738: https://arxiv.org/abs/2505.20738
- GSM1k arXiv 2405.00332(초록): https://arxiv.org/abs/2405.00332 · tinyBenchmarks arXiv 2402.14992(초록): https://arxiv.org/abs/2402.14992
- KMMLU arXiv 2402.11548(초록): https://arxiv.org/abs/2402.11548 · KoSimpleQA arXiv 2510.18368(초록): https://arxiv.org/abs/2510.18368
- NeMo Curator: https://github.com/NVIDIA-NeMo/Curator (소스 `nemo_curator/stages/synthetic/nemotron_cc/{nemotron_cc,prompts}.py`)
- NeMo Data Designer: https://github.com/NVIDIA-NeMo/DataDesigner (소스 `packages/data-designer-engine/src/data_designer/engine/models/telemetry.py`)
- DataTrove: https://github.com/huggingface/datatrove (소스 `utils/word_tokenizers.py`, `pipeline/decont/n_grams.py`)
- SDG Hub: https://github.com/Red-Hat-AI-Innovation-Team/sdg_hub · InstructLab SDG(보관): https://github.com/instructlab/sdg
- distilabel: https://github.com/argilla-io/distilabel · Ragas: https://github.com/vibrantlabsai/ragas · 문서 https://docs.ragas.io/en/stable/concepts/test_data_generation/rag/
- DeepEval: https://github.com/confident-ai/deepeval · 문서 https://deepeval.com/docs/synthesizer-introduction
- lm-eval 오염 제거 문서: https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/decontamination.md
- ftfy 소스 `ftfy/chardata.py`: https://github.com/rspeer/python-ftfy
- vLLM 배치 불변: https://docs.vllm.ai/en/stable/features/batch_invariance/
- 모델 카드: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507 · https://huggingface.co/LGAI-EXAONE/EXAONE-4.5-33B · https://raw.githubusercontent.com/LG-AI-EXAONE/K-EXAONE-2.0/main/README.md · https://huggingface.co/kakaocorp/kanana-2-30b-a3b-instruct-2601/blob/main/LICENSE · https://huggingface.co/naver-hyperclovax/HyperCLOVAX-SEED-Think-14B/blob/main/LICENSE · https://huggingface.co/google/gemma-4-31B-it · https://huggingface.co/openai/gpt-oss-120b
- 데이터 카드: https://huggingface.co/datasets/nvidia/Nemotron-Personas-Korea · https://huggingface.co/datasets/proj-persona/PersonaHub
- PyPI JSON API(판·날짜·의존 — https://pypi.org/pypi/<이름>/json), GitHub API(라이선스·보관·push), Hugging Face API(라이선스 태그) — 2026-10-30 조회
