# smoltalk2 systemchats·table_gpt 하위셋의 질문 생성 출처 (2026-10-18 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.
> 대상: `HuggingFaceTB/smoltalk2` @ `fc6cc2103c066455aade5d7fbb346039ae36ca5e`, SFT 하위셋 2개(응답은 둘 다 Qwen3-32B).
> 판정 기준: 사람 결정 D2-0068 ③·D2-0103 ③ — 금지 모델(GPT·Claude·Gemini·Llama) 출력이 **질문 형태로** 들어 있으면 그 하위셋은 등록만. Qwen·Gemma·Mistral/Mixtral(Apache) 출력과 사람 저작은 허용.
> 근거 등급: ㉠ 내가 잰 것(실측) · ㉡ 원문에서 읽은 것(인용) · ㉢ 기억·추론.
> 내려받은 데이터·코드는 읽기만 했다(코드 실행 없음 — Table-GPT 지시문 목록은 `ast` 로 문자열만 뽑음). 작업 사본은 `/tmp/sc2/`(저장소 밖, 보존하지 않음).

---

## 0. 결론 먼저

| 하위셋 | 행 | 판정 | 핵심 근거 | 등급 |
|---|---|---|---|---|
| `smoltalk_systemchats_Qwen3_32B_think` | 27,436 | **금지(등록만)** | 사용자 발화 27,436/27,436 이 SystemChat-2.0 대화의 첫 사용자 턴과 같다. SystemChat-2.0 의 사용자 턴은 저자 스크립트에서 **Azure OpenAI 배포(GPT 계열)** 또는 **Gemini 1.5 Pro** 가 「Sam」 역할로 지어낸 것이다. 시스템 프롬프트도 93.3%(25,605행)가 Azure OpenAI 로 만든 풀에서 왔다 | 연결 ㉠ · 생성 스크립트 ㉡ · 「Azure 배포 = OpenAI GPT」 ㉢(강) |
| `table_gpt_Qwen3_32B_think` | 13,201 | **금지(등록만)** | 프롬프트 13,201/13,201 이 Table-GPT 공개 train 세트의 prompt 와 같다. 논문은 지시문을 「GPT 같은 생성 모델로 바꿔 썼다」고 밝힌다. 행의 96.5%(12,734행)가 사람이 쓴 정형 지시문이 아닌 변형 지시문을 쓴다. 또 1,008행에는 GPT 가 만든 추론 답이 few-shot 예시로 들어 있고, 2,068행의 열 이름 바꿔 쓰기는 GPT 매핑이다 | 연결·비율 ㉠ · 「GPT 로 바꿔 씀」 ㉡ · 「코드의 변형 목록 = 그 GPT 변형」 ㉢(강) |

**질문 3(생성 방식)** — 두 하위셋 모두 원 데이터의 **첫 사용자 턴만** 가져와 Qwen3-32B 로 **한 번 답한** 단일 문답이다. 행 전부가 `(user, assistant)` 두 턴이다 ㉠. 원 데이터의 assistant 턴은 버렸고, 다턴을 Qwen 으로 다시 이어 만든 행은 없다 ㉠. systemchats 의 시스템 프롬프트는 `chat_template_kwargs.custom_instructions` 로 옮겼다(27,436/27,436) ㉠. SmolLM3 블로그는 "prompting Qwen3-32B in reasoning mode with prompts from existing non-reasoning datasets" 라고만 적었다 ㉡. smoltalk2 생성 코드는 공개돼 있지 않다(아래 §3).

**우리 계획을 바꿔야 할 것**
1. D2-0103 ③·D2-0108 ① 이 「사용 유지 + 추가 조사」로 둔 두 하위셋은 같은 기준(D2-0103 ③)에 걸린다. 그러면 `hf_smoltalk2_qwen3.out_of_scope_subsets` 에 둘을 더해야 한다(사람 결정 필요, §4).
2. 그러면 smoltalk2 에서 쓰는 SFT 재료는 **aya 15,222행 하나만** 남는다(선호 216,385쌍은 D2-0105 예외로 별도). data-plan 의 「영어 허용 모델 생성 25%」 묶음(open-corpora-survey §184)에서 systemchats 가 빠진다. 시스템 프롬프트를 따르는 다양한 형식의 학습 재료를 다른 데서 찾아야 한다.
3. `sources.toml` 의 `hf_smoltalk2_qwen3` 주석은 systemchats 를 「SystemChat-2.0 질문」으로만 적었다. 생성 모델(Azure OpenAI·Gemini)을 basis_note 에 남겨야 한다(조율자 몫).

---

## 1. systemchats — SystemChat-2.0 의 질문은 누가 만들었나

### 1.1 출처 사슬 ㉡
- smoltalk2 카드(@fc6cc21): "[SmolTalk] (systemchats-30k): … generated with Qwen3-32B with the prompts in SmolTalk." — 카드의 행 수 표기(244736)는 복붙 오류로 보이고, 통계 표에는 27,436 이 적혀 있다.
- SmolTalk v1 카드(<https://huggingface.co/datasets/HuggingFaceTB/smoltalk>, 2026-10-18 조회): "SystemChats2.0: … we add 30k samples from the SystemChat-2.0 dataset."
- SystemChat-2.0(<https://huggingface.co/datasets/QuixiAI/SystemChat-2.0>, 옛 이름 cognitivecomputations, sha `4a8d0a22`): README 166 B 로 license apache-2.0 만 있다. 파일 `SystemChat_filtered.jsonl` 은 140,927행, sha256 `88448dc4…3645f90` ㉠. HF 커밋 이력상 이 파일은 2024-05-29 ~ 2024-05-31 에 올라갔다 ㉡.
- Dolphin 2.9.2 카드(<https://huggingface.co/dphn/dolphin-2.9.2-mixtral-8x22b>): "New in 2.9.2 is SystemChat 2.0 … OnDemand - provided inference sponsorship, enabling creation of SystemChat." 생성 모델명은 없다.

### 1.2 SystemChat 1.0·1.1 은 Mistral 계열이지만 2.0 과는 별개다
- 1.0(<https://huggingface.co/datasets/abacusai/SystemChat>): "generated mainly with Mistral-Medium and dolphin-2.7-mixtral-8x7b" ㉡
- 1.1(<https://huggingface.co/datasets/abacusai/SystemChat-1.1>, sha `98dfec4b`): "generated mainly with Smaug-2-72B, dolphin-2.7-mixtral-8x7b, and Mistral-Medium" ㉡
- 위 1.x 는 cognitivecomputations 사본이 401 로 막혔지만 abacusai 원본은 열린다.
- **smoltalk2 systemchats 와 1.1 의 겹침** ㉠: (시스템, 첫 사용자) 쌍 0/27,436, 사용자 발화 27(흔한 질문의 우연 일치), 시스템 프롬프트 568행(아래 「mechanical」 목록 일부).
- 2.0 의 생성 풀(3,656개)은 1.1 의 시스템 프롬프트와 **0개** 겹친다 ㉠. 따라서 1.x 카드의 「Mistral 생성」 문구는 2.0 에 옮겨 쓸 수 없다.

### 1.3 생성 코드 — github.com/cognitivecomputations/systemchat ㉡
- 저장소: <https://github.com/cognitivecomputations/SystemChat>(현 QuixiAI/SystemChat), Apache-2.0, HEAD `cc795bd8`, 2024-05-15 ~ 07-05.

| 스크립트(첫 커밋) | 만드는 것 | 모델 |
|---|---|---|
| `generate_system_messages.py`(05-15) | 시스템 프롬프트 풀 `system_messages.txt` | `AzureOpenAI(...)`, `model=deployment_name` |
| `generate_intents.py`(05-15) | 사용자 의도 목록 `user_intents.txt` | `AzureOpenAI` |
| `generate_conversations.py`(05-16) | 출력 `SystemChat.jsonl`. 의도를 받아 "take the role of Sam and write a prompt" → **첫 사용자 발화를 LLM 이 지음**. 이후 턴도 LLM 이 Sam 을 연기한다 | `AzureOpenAI` |
| `generate_conversations_google.py`(05-22) | `SystemChat_gemini.jsonl` | `model_name = "gemini-1.5-pro-latest"` |
| `generate_conversations_mistral.py` | 05-16 ~ 06-13 판은 `AzureOpenAI`. 06-14 에 `CATTO_*` 엔드포인트로 바뀌었는데, 2.0 업로드 뒤의 일이다 | — |
| `filter.py`(2024-05-30 판) | `in_file = "SystemChat.jsonl"` → `out_file = "SystemChat_filtered.jsonl"`. 업로드된 파일명과 같다. 금지어 목록에 "openai"·"chatgpt"·"As an AI language model" 이 있다 | — |

- `.env.example`: `OPENAI_API_VERSION`·`DEPLOYMENT_NAME`·`AZURE_ENDPOINT`. **배포 모델명은 어디에도 적혀 있지 않다.**

### 1.4 실측 대조 ㉠

| 대조 | 결과 |
|---|---|
| smoltalk2 systemchats 의 (시스템, 사용자) ↔ SystemChat-2.0 의 (시스템, **첫** 사용자 턴) | **27,436/27,436 일치.** 뒤쪽 사용자 턴과 맞는 행은 0 |
| smoltalk2 시스템 프롬프트 ↔ 저장소 `system_messages.txt`(2024-05-16 `3df1b6e` 판 3,794줄) | 27,414행(99.9%). 고유 3,793 중 3,792 |
| 그중 Azure 생성기 출력분(`6c05be1` 판 — mechanical 139줄을 떼어 낸 풀) | **25,605행(93.3%)** |
| 생성기 없이 손으로 올린 `mechanical_system_messages.txt`(139줄, 「Always respond in exactly 10 words」 류 형식 제약) | 1,831행(6.7%). 이 중 37개는 1.1 에도 있었다. 작성 주체는 미확인(사람 또는 1.x 시절 모델) |
| 저장소에 커밋됐던 Azure 스크립트 출력 표본 `SystemChat.jsonl`(`d58904e^`, 2,522 대화) ↔ SystemChat-2.0 | 1,914 대화의 (시스템, 첫 사용자)가 2.0 에 있다. 그중 **1,902 는 대화 전체가 동일** |
| 위 Azure 표본 ↔ smoltalk2 systemchats | 442행이 그 표본 대화의 첫 사용자 턴 그대로다 |
| SystemChat-2.0 assistant 턴의 자기소개 표지 | OpenAI/ChatGPT 0, Gemini 자기소개 0(「Gemini」 18건은 거래소·은하 이름), Claude/Anthropic 등은 인명·문맥 오탐. 판정에 쓸 수 없다. `filter.py` 가 걸렀기 때문으로 보인다 ㉢ |

### 1.5 판정 — 금지(등록만)
- 사용자 발화는 전부 SystemChat-2.0 에서 LLM 이 「Sam」 역할로 지은 질문이다 ㉠+㉡. 그 LLM 은 2.0 업로드 시점(2024-05-29~31)의 스크립트 기준으로 Azure OpenAI 배포와 Gemini 1.5 Pro 둘뿐이다 ㉡. 2.0 이 Azure 스크립트 출력(`SystemChat.jsonl` → `filter.py` → `SystemChat_filtered.jsonl`)이라는 연결은 파일명과 1,902 대화 동일로 확인했다 ㉠+㉡.
- Azure OpenAI 의 `AzureOpenAI` 클라이언트는 `/openai/deployments/<배포>/chat/completions` 경로를 쓰며, 이 경로는 Azure OpenAI 서비스(OpenAI 모델 전용)에만 있다. 2024년 5월 당시 그 서비스에서 고를 수 있던 모델은 GPT-3.5/GPT-4/GPT-4 Turbo/GPT-4o 였다(GPT-4o 의 Azure 출시는 2024-05-13 — <https://azure.microsoft.com/en-us/blog/introducing-gpt-4o-openais-new-flagship-multimodal-model-now-in-preview-on-azure/>) ㉢. **정확한 GPT 판은 미확인**이다. 다만 GPT 든 Gemini 든 둘 다 금지 모델이라 판정은 바뀌지 않는다.
- 행 단위 구제도 안 된다. mechanical 시스템 프롬프트를 쓴 6.7% 행도 사용자 발화는 같은 생성기에서 나왔다.

---

## 2. table_gpt — Table-GPT 의 prompt 에 GPT 출력이 들어 있나

### 2.1 출처 사슬 ㉡
- smoltalk2 카드: "[Table-GPT](https://huggingface.co/datasets/LipengCS/Table-GPT): 13201 rows generated with Qwen3-32B with the prompts in Table-GPT."
- LipengCS/Table-GPT(sha `25754c7a`, MIT, 2024-05-21) 카드에는 "We temporarily remove some synthesized data that was used in our original paper due to licensing reasons" 라고 적혀 있다. 공개 train 세트는 14개 과제 **13,222행**이다.
- 이 「licensing reasons」 는 원 표 코퍼스의 권리 문제로 읽힌다 ㉢. 카드는 GPT 출력 제거를 뜻하는 말을 하지 않는다 ㉡.
- 코드: <https://github.com/microsoft/Table-GPT>(MIT, `e9f2624e`, 2024-05-21).

### 2.2 논문 원문(Li et al., *Table-GPT*, SIGMOD'24, arXiv 2310.09263v1 HTML, 2026-10-18 조회) ㉡
- §4.3 Instruction-level augmentations: "we augment the canonical instruction using **generative models like GPT to paraphrase the canonical human-written instruction** into many different variants." 예시는 TS 정형 지시문 "Please look at the table below and provide a title…" → "Please examine the table below and give it a descriptive title".
- §4.2 (T-7) Schema Matching: T2 의 열 이름을 "a mapping of semantically-similar column-names **generated by GPT**" 로 바꿔 쓴다. 즉 프롬프트 안의 표 머리글이 GPT 출력이다.
- §4.3 Completion-level, Language-model assisted(Entity Matching): "we generate by **providing GPT with the yes/no answer**, and then ask the model to produce reasoning-steps as our new C′."
- Error Detection 의 추론 완성문은 "use the ground-truth … to generate augmented completions" 로 만든다. 즉 GPT 가 아니라 템플릿이다.
- 실험 §5: "5 different prompt templates … paraphrased automatically using GPT, from a canonical prompt template written by humans."
- 저자는 Microsoft 소속이고 실험 모델은 text-davinci-002·text-chat-davinci-002 다. 「GPT」 는 OpenAI GPT 계열이다 ㉢.

### 2.3 실측 ㉠
- smoltalk2 table_gpt 프롬프트 ↔ `train/train_All.jsonl`(sha256 `e6f873fd…`): **13,201/13,201 정확 일치.** train 쪽에만 있는 21행(LE 10·EM 6·DI 2·TS 2·RCSW 1)은 smoltalk2 의 오염 제거·이모지 제거로 빠진 것으로 보인다 ㉢. 즉 train_large 가 아니라 **train** 세트다.
- 학습 데이터 생성은 `generate_tablegpt_data.py --mode train` 이고 `use_random_template=True` 다. 그러면 과제마다 `get_task_descriptions()` 의 지시문 목록(과제당 21~81개)에서 무작위로 하나를 고른다. 목록의 0번이 정형 지시문이다. 예: TS 0번 "Please look at the table below and provide a title for the table." 와 그 뒤 44개 변형.

| 측정 | 행 | 비율 |
|---|---|---|
| 지시문이 목록 0번(정형) | 467 | 3.5% |
| 지시문이 목록 1번 이후(변형) | **12,734** | **96.5%** |
| Schema Matching(열 이름 GPT 매핑) | 2,068 | 15.7% |
| Entity Matching few-shot — 예시 답이 GPT 추론문("… Therefore, the final answer is …") | 1,008 | 7.6% |
| Error Detection few-shot — 예시 답이 템플릿 추론문(GPT 아님) | 342 | 2.6% |

- 코드의 변형 목록이 논문이 말한 「GPT 로 바꿔 쓴 변형」과 같은 것이라는 점은 ㉢(강)이다. 근거: 논문이 같은 장치를 그렇게 설명했다. 과제마다 0번 정형문 뒤에 40개 안팎의 바꿔 쓰기가 붙는 꼴이다. "Your input is valued – kindly summarize…" 같은 문체도 그렇다. 다만 논문 예시문 그 자체는 목록에 없다.

### 2.4 판정 — 금지(등록만)
- 질문 형태로 GPT 출력이 든다. 지시문 변형(96.5%)은 ㉡+㉢, SM 머리글(15.7%)과 EM 예시 답(7.6%)은 ㉡+㉠ 이다. 이 셋에 걸리지 않는 행은 「정형 지시문 + SM 아님 + EM few-shot 아님」뿐이고, 수백 행 수준이다. 그래서 하위셋 단위로 판정한다.
- 표 본문은 웹 표·DB 표, 정답은 프로그램 합성이거나 사람 라벨(WikiSQL·784datasets)이라 허용 성분이다. 하지만 기준은 「금지 모델 출력이 질문 형태로 들었나」다.

---

## 3. smoltalk2 쪽 생성 방식(질문 3)
- 블로그 <https://huggingface.co/blog/smollm3>(2026-10-18 조회) ㉡: "we generated synthetic data by prompting Qwen3-32B in reasoning mode with prompts from existing non-reasoning datasets." 작성자 댓글: "The dataset card details which datasets were generated using Qwen3-32B."
- `github.com/huggingface/smollm`(HEAD `438be18d`)에는 smoltalk2 Qwen3 하위셋 생성 코드가 없다. systemchats·table_gpt·Qwen3 를 찾아도 0건이다 ㉠. `HuggingFaceTB/smollm3-configs` 에는 사전학습 설정만 있다 ㉠.
- 실측 ㉠: 두 하위셋 모두 행 전부가 `(user, assistant)` 2턴이다(카드 통계 표의 「turns 2」와 맞음). systemchats 의 원천 SystemChat-2.0 은 사용자 턴 1~12개짜리 대화(1턴짜리는 29,000/140,927)다. 그런데 smoltalk2 는 모든 행에서 **첫 사용자 턴만** 썼고 원 assistant 턴은 버렸다. 이전 턴을 Qwen 이 다시 만든 행은 없다.
- 같은 원천의 no_think 판(`smoltalk_smollm3_systemchats_30k_no_think`, 평균 6.27턴)은 원 다턴을 유지한 것으로 보인다(카드 표 ㉡). 우리는 반입하지 않았다.

---

## 4. 사람이 정할 것

```
── 사람이 정할 것 [1] ──
  변수      : smoltalk2 의 systemchats·table_gpt 두 하위셋을 학습에 쓸지 — 「질문이 금지 모델(GPT·Gemini) 생성인 하위셋」 기준(D2-0103 ③)을 이 둘에도 적용할지
              (sources.toml hf_smoltalk2_qwen3.out_of_scope_subsets)
  지금 값   : 둘 다 「사용 유지 + 추가 조사」(D2-0108 ①) — 금지 모델이 밝혀지면 등록만
  후보      : (가) 둘 다 등록만 — out_of_scope_subsets 에 두 이름을 더함. smoltalk2 SFT 사용분이 aya 15,222행 하나로 줄어듦
              (나) table_gpt 만 D2-0105 식 예외로 사용 — 표 이해 재료를 지킴. 그 대신 「질문 속 금지 모델 출력」 예외가 선호 1건에서 SFT 2건으로 넓어짐
              (다) table_gpt 를 행 단위로 거름(정형 지시문 + SM 아님 + EM few-shot 아님, 수백 행) — 지시문 다양성이 사라져 재료 가치가 거의 없고, 「코드 목록 = GPT 변형」이 ㉢ 이라 정형문 판정도 추론에 기댐
  선행 연구 : 저장소 안 docs/research/2026-10-16_open-corpora-survey.md(§91·§184), D2-0103 ③·D2-0105·D2-0108 ① 선례(everyday = Llama 질문 → 등록만)
              저장소 밖 — 이 문서 §1·§2(SystemChat 생성 스크립트, Table-GPT 논문 §4.2·§4.3)
  영향      : data-plan 「영어 허용 모델 생성」 묶음에서 시스템 프롬프트 준수 재료(27,436)와 표 과제 재료(13,201)가 빠짐 → 대체 재료 조사 필요
              (예: Qwen·Mistral 계열이 질문까지 만든 공개셋, 또는 우리 쪽 자체 생성)
  추천      : (가) 둘 다 등록만 — 두 하위셋 모두 금지 모델 출력이 질문 대부분(사용자 발화 100%, 지시문 96.5%)에 들어 있어 D2-0103 ③·D2-0108 ① 선례와 같은 경우다.
              예외(D2-0105)는 「재료가 부족하고 레코드 단위로 못 가름」이 이유였는데, SFT 일반 재료는 그만큼 부족하지 않음
  되돌리기  : 가능 — 원본은 corpus/instruct/smoltalk2_qwen3/SFT/ 에 그대로 있음. out_of_scope_subsets 에서 이름만 빼면 복귀
```

**추가 제안 문구**(`hf_smoltalk2_qwen3.out_of_scope_subsets` 에 더할 이름 — 조율자가 기록):
- `"smoltalk_systemchats_Qwen3_32B_think"` — 질문 = SystemChat-2.0 의 첫 사용자 턴, Azure OpenAI(GPT 계열 [추론]) 또는 Gemini 1.5 Pro 생성. 시스템 프롬프트 93.3% 는 Azure OpenAI 생성(docs/research/2026-10-18_smoltalk2-prompt-origin.md §1)
- `"table_gpt_Qwen3_32B_think"` — 질문 = Table-GPT train prompt. 지시문은 GPT 로 바꿔 쓴 변형이 96.5%, SM 열 이름은 GPT 매핑, EM few-shot 예시 답은 GPT 추론문(같은 문서 §2)

등록은 `docs/decisions/open.md` 의 Q2 로 제안한다(번호는 조율자가 매김).

---

## 5. 채택하지 않은 것·반증
- **「SystemChat 은 Mistral 생성」(1.0·1.1 카드)** — 2.0 과 겹침이 0 이라(§1.2) 적용하지 않음.
- **「Dolphin 은 GPT-4 데이터로 학습」(Dolphin 카드)** — Dolphin 학습 혼합 전체에 관한 말이다. SystemChat 생성 모델의 근거로 쓰지 않음.
- **OnDemand 추론 후원**(Dolphin 2.9.2 카드) — 어떤 모델을 후원했는지 기재가 없다. 2.0 업로드 전 스크립트에 OnDemand 엔드포인트도 없다. 판정에 쓰지 않음.
- **assistant 턴 자기소개 표지** — 원천 필터(`filter.py`)가 OpenAI·ChatGPT 표지를 지웠으므로 「표지 0 = GPT 아님」 으로 읽으면 안 된다(§1.4).
- **Table-GPT 카드의 「licensing reasons 로 일부 제거」** — GPT 출력 제거로 읽을 근거가 없다. 공개 train 의 prompt 에 GPT 변형이 그대로 남아 있음을 실측했다(§2.3).

## 6. 확인하지 못한 것
- SystemChat-2.0 의 Azure 배포 모델명(GPT-3.5/4/4-Turbo/4o 중 무엇인지). 저자 공지·X·블로그·카드·저장소 어디에도 없다. 2.0 안에서 Azure 출력과 Gemini 출력의 비율도 가를 수 없다. **판정에는 영향 없음**(둘 다 금지 모델).
- `mechanical_system_messages.txt` 139개의 작성 주체. 생성 스크립트 없이 커밋됐고, 일부는 1.1 에도 있었다. 사용자 발화가 금지 모델 생성이라 행 판정에는 영향 없음.
- Table-GPT 코드의 지시문 변형 목록이 GPT 출력이라는 직접 기록(생성 로그·커밋 메시지). 커밋이 `init` 하나뿐이다.
