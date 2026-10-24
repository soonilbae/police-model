# 공개 코퍼스 조사 — SFT 일반 지시·일반 안전 SFT·CPT replay 후보 (2026-10-16 조사)

> **박제 문서.** 이 날짜 기준 조사다.
>
> **정정(2026-10-16 밤, 조율자)**: ① 사람 결정 D2-0068 — Q2-059·060·064 는 추천대로, **Q2-061 은 Qwen 과 Gemma 출력 모두 허용**(Llama 만 제외)으로 결정됨. 본문의 「Llama/Gemma 제외」 추천은 결정으로 대체. ② SFT 일반 30% 구성표의 안전 몫은 10%(= SFT 전체 3%, D2-0068 ④), 한국어 허용 LLM 생성은 20% 로 조정해 합 100%. 값이 달라지면 새 문서로 정정한다.
>
> **정정(2026-10-17, D2-0078)**: AI Hub 029 대규모 구매도서 말뭉치(약 21억 tok — 정본 `docs/data/training-volume.md` §6)·009 기술과학 멀티세션·017 뉴스 MRC·023 국회 회의록·민원 2종(공공·민간)을 반입 → replay 의 「한국어 정제 15%」(③ 구성표)는 029 로 채움(본문 `original_text`, 문학 편중). 71304 지식검색 대화·71305 공감형 대화·582 요약·71748 초거대AI 전체판은 **여전히 미신청**(Q2-062) — 사람 저작 한국어 일반 지시·다턴 대화의 공백은 그대로이고, 009 멀티세션은 LLM 흔적으로 Q2-067 결정 전 등록만. 본문의 「`corpus/replay/` 는 여전히 비어 있다」는 이 날짜로 낡음. 반입 `docs/data/corpus-intake-2026-10-17.md`, 스캔 `work/research/2026-10-17_new_corpora_scan/scan.md`.
> **정정(2026-10-17 2차, D2-0080)**: 71748 초거대AI **전체판을 반입**(위 정정의 「71748 … 여전히 미신청」은 낡음) — 말뭉치 원본(약 11.4억 tok 학습 가능, 공공·행정)·peS2o(영어 학술 29.7억 tok)·Project Gutenberg(영어 고전 23.4억 tok) 확보 → replay 의 **한국어 정제 채널**(029 도서 + 71748 원본)과 **영어 채널**의 재료가 디스크에 있음. 영어 채널은 peS2o 1순위·Gutenberg 10% 이하가 추천(사람 결정 Q2-068)이고, ②·③ 의 FineWeb-Edu 는 이제 **선택**(학술 문체 쏠림을 덜려면 섞는 것이 낫다는 정도). 71748 RLHF 는 답이 GPT-3.5 계열로 추정돼 사람 결정 Q2-069 전 등록만 — ① 5 의 「사람 저작 한국어는 AI Hub RLHF 로」 기대는 낮아짐. 정본: `docs/data/training-volume.md` §6.1, 분석 `work/research/2026-10-17_aihub121_scan/scan.md`.
> **정정(2026-10-17, 사람 결정 D2-0082)**: ① **71748 RLHF 는 제외**(Q2-069) — GPT-3.5 계열 추정에 D2-0068 ② 를 적용해 SFT·RM·PPO 모두 등록만(위 정정의 「Q2-069 전 등록만」이 확정). 따라서 **선호 학습 재료는 016 행정문서 MRC 의 「답 없음」 쌍과 공개 선호 데이터뿐**이고, ① 5 의 「사람 저작 한국어는 AI Hub RLHF 로」 기대는 없어짐. ② **영어 replay 채널은 peS2o 1순위로 확정**(Q2-068), Gutenberg 는 영어 채널의 소량(상한 값은 `recipes/police/config.yaml` `replay.english_channel`), 권리는 AI Hub 약관 보수 적용(학습만); 채널 비율 50:25:12.5:12.5(Q2-063)는 그대로. ③ 009 기술과학 멀티세션은 영어 끼어듦 발화 제거 + 표본 감사 통과 시 SFT 일반(한국어 다턴 몫)에만 씀(Q2-067, 조건은 config `qa.tech_multisession_exception`) — 위 정정의 「Q2-067 결정 전 등록만」은 낡음. ④ AI Hub 데이터의 검색 색인은 `poc_only`(Q2-066 — 과제 안 평가용 RAG 만). 장부 `docs/plan/rebuild-plan.md` §10 D2-0082 가 정본.
> **정정(2026-10-17 3차, D2-0088)**: SFT 일반 30% 구성표(③-1)의 **「한국어 사람 저작 35%」 재료를 확보** — AI Hub 3차 반입으로 71304 지식검색 대화(= 045, 사람 다턴 근거 인용형)·71305 공감형 대화(= 046)·582 요약(= 022)·71788 국가기록물(= 119, QA 45,000 — 조건부 지시 따르기)이 디스크에 있음(위 정정들의 「여전히 미신청」은 낡음; 데이터셋 대응은 선언 규모로 확인 — 045 세션 18,278·046 세션 31,821·022 검수 201,671). 그 표의 「71748 SFT 전체판(출처 확정 시)」은 **제외**(71748 RLHF 는 사람 결정 D2-0082 ① 로 등록만). 045 의 참조문(`reference_text`, 언론 기사 원문)은 권리 확인 전까지 학습 입력에서 뺌(config `qa.knowledge_dialog_reference_text`). 119 유해질의(「범죄」 배포분 2,016 — 이 문서의 10,560·2,240 은 선언값)는 학습이 아니라 Q2-056 위험 대조·거절 평가 재료(본문 ⑤ 그대로). 009 멀티세션은 사람 결정 D2-0089 로 영어 끼어듦 정제 뒤 SFT 일반에 씀(Q2-067 예외가 일반 규칙이 됨). 토큰 정본 `docs/data/training-volume.md` §6.2, 스캔 `work/research/2026-10-17_r3_corpora_scan/scan.md`.
> **정정(2026-10-18, D2-0103 ③·D2-0108 ①·D2-0110)**: smoltalk2 의 SFT 사용분은 **aya 하나**(15,222행) — 아래 표의 systemchats·table-gpt·multi-turn-reasoning-if 예시는 질문이 금지 모델 생성이라 제외 또는 등록만(선호 tulu 쌍은 사용, D2-0105·D2-0106).
> 범위: Q2-019(replay + 일반 지시 + 일반 안전 SFT 출처, D2-0067 로 넓힘). 베이스는 Qwen3.5 계열 9B 급(`Qwen/Qwen3.5-9B-Base`, Apache-2.0, 2026-02-26 공개 ㉡원문). PoC 이지만 권리는 보수적으로.
> 표기: ㉠ = 내가 이 조사에서 잰 것, ㉡원문 = 데이터 카드·AI Hub 상세 페이지·논문 본문에서 읽은 것, ㉡초록 = 초록만, [추론] = 근거를 적은 추정. 남에게 들은 수치(v1 문서 등)는 옮기지 않고 경로만 적는다.
> 조회일은 모두 2026-10-16. HF 데이터셋 리비전(sha 앞 10자)은 이날 API 로 읽은 값이다(재현용).
> 내려받은 것: aya_dataset train parquet, oasst2 ready jsonl, Nemotron-Safety-Guard-v3 ko/train.jsonl — 세션 스크래치에만 두고 **읽기만** 했다(`python3 -I`, 실행 코드 없음). `corpus/replay/` 는 여전히 비어 있다.

---

## ① 요약

1. **사람이 쓴 한국어 일반 지시 데이터는 HF 에 사실상 없다**: aya 한국어 361건 ㉠, oasst2 한국어 24건 ㉠. 나머지는 GPT 출력, Llama/Gemma 출력 번역, AI Hub 재가공 재게시, 생성 출처 불명이다. → 한국어 사람 저작분은 **AI Hub 비도메인 데이터(대화·요약·RLHF)** 로만 채울 수 있고, 신청·승인이 임계 경로에 들어온다.
2. **허용 약관 모델이 만든 공개 데이터는 있다**: Qwen3-32B(YiSang, smoltalk2 일부), Qwen2.5-72B(Qwen 라이선스), QwQ-32B(OpenThoughts3), DeepSeek-R1·Mixtral(Llama-Nemotron 일부), Mixtral+구글 번역(Nemotron-Safety-Guard 한국어 37,152건 ㉠). 쓸지는 사람 결정(④ [1]).
3. **v1 의 SFT 외부 풀 「ko_open」 은 못 쓴다**: 카드 라이선스만 봤다 — KoCommercial 은 AI Hub 재가공 + KorQuAD(CC BY-ND), kullm-v2 는 ChatGPT 출력 번역, KoAlpaca-RealQA 답은 GPT-4o, koVast 는 생성 모델 미표기.
4. **AI Hub 「생성 방식」 칸은 생성 출처가 아니다**(반증): 값이 LLM·LMM·합성데이터이고 교과 이미지 데이터에 LMM 이 붙는다[추론]. 우리 법률 3종에 붙은 「LLM」 으로 LLM 생성이라 판정하면 안 된다.
5. **로컬 RLHF 사본은 공개판(71748)의 정확히 1/10**(1,322/3,301/3,180 ㉠ 대 13,225/33,010/31,804 ㉡원문), 파일 날짜도 개방 전.

> 정정(2026-10-17 오후, 전체판 반입 뒤): 기존 RLHF 사본은 「공개판의 1/10 표본」이 아니라 **전체판의 Validation 분할 그 자체**(sha256 5/5 동일; Training 쪽은 PPO 25,443·RM 26,408·SFT 10,580 이 더 있음). 기존 RAG 사본도 전체판 `Other/RaG 데이터` 119 파일과 sha256 동일. 따라서 「사본 불완전」은 「검증 분할만 받았던 것」으로 읽어야 하고, 전체판 반입(`corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터/`)으로 해소됨.

   - **정정(2026-10-17, D2-0077)**: 데이터 설명서(`corpus/aihub/data-doc/aihub_rlhf/`, 쪽 1·2~3)로 재확인 — 설명서 선언 SFT 13,000 · RM 33,000 · PPO 31,000 대 사본 1,322 · 3,301 · 3,180(10.2 · 10.0 · 10.3%). AI Hub 페이지 값(13,225 등)과 설명서 값은 조금 다르나 1/10 결론은 같음. 같은 설명서가 RAG 말뭉치 사본도 불완전(20억 어절의 19.6%)임을 보임 → 전체판 재신청은 Q2-062 와 묶음(`docs/data/data-docs-2026-10-17.md` §0.1).
6. **replay 는 양이 아니라 선별·오염이 문제**: 필요량 약 3~6억 토큰[계산]에 후보는 수백억 단어. 한국어 웹·PDF 에 판례·법령·기출이 섞일 수 있어 replay 도 차단목록(Q2-013)을 통과해야 한다.
7. 추천(③): SFT 일반 30% = 한국어 70 : 영어 30, 안전 SFT 약 3%(거절:무해 1:1), replay = 한국어 50 : 영어 25 : 수학 12.5 : 코드 12.5.

---

## ② 후보표

열 설명: 생성 출처 = 사람 저작 / LLM(모델명) / 번역(엔진). 오염 위험 = 외부 벤치(KMMLU·KMMLU-Redux·KoBEST·koifeval·kosimpleqa·KoBBQ, 우리 PolQA·KBL·KCL)와 같은 원천에서 왔을 가능성. 판정: ◎ 추천 · ○ 조건부 · △ 보류(확인 필요) · ✕ 제외.

### A. SFT 일반 지시 데이터

#### A-1. 한국어 — AI Hub(모두 「내국인만 신청」 ㉡원문, 이용정책은 §⑤-1)

| 판정 | 이름 | 저장소·URL | 규모 | 형식 | 생성 출처 | 라이선스 | 한국어 | 오염 위험 | 비고 |
|---|---|---|---|---|---|---|---|---|---|
| ◎ | 한국어 성능이 개선된 초거대AI 언어모델 개발 및 데이터 (RLHF 부분) | [AI Hub 71748](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71748) | SFT 13,225 · RM 33,010(답 5개 순위) · PPO 31,804 ㉡원문 | json, 단일 턴 Q/A | 질문 획득 방식 필드 `question_type` ∈ {구매, 생성} ㉡원문(로컬 1,322건은 전부 「생성」 ㉠). 답변 작성 주체는 설명서 미확인 | AI Hub 이용정책 | 100% | 낮음[추론] | **로컬 사본은 1/10 판**(①-5). config 는 RLHF 를 `llm_assisted`[추론]로 두어 RM 선호 학습만 허용(D2-0061 ⑦) — 전체판 설명서로 출처 확정 후 SFT 허용 여부 재판정 |
| ◎ | 지식검색 대화 | [AI Hub 71304](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71304) | 18,278 세션 · 376,777 발화 ㉡원문 | tsv/json, 다턴 | 사람(질문자 + 「전문가」 역할이 인터넷 검색해 답) ㉡원문 | AI Hub | 100% | 낮음 | 비서형에 가장 가까운 사람 다턴. 사람-사람 대화라 역할 매핑은 결정적 변환 |
| ○ | 공감형 대화 | [AI Hub 71305](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71305) | 31,821 세션 · 472,055 발화 ㉡원문 | tsv/json, 다턴 | 사람(감정 화자·공감 화자 역할 부여) ㉡원문 | AI Hub | 100% | 낮음 | 민원 응대 어조. 일반 다턴 형식 유지용 |
| ○ | 일상대화 한국어 멀티세션 | [AI Hub 71678](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71678) | 멀티세션 61,553건 · 세션 153,372 ㉡원문 | txt/json | 크라우드 워커 직접 대화 + 문서 정보 태깅 ㉡원문 | AI Hub | 100% | 낮음 | 긴 맥락 기억. 2~4 세션 |
| △ | 전문분야(기술과학) 멀티세션 | [AI Hub 71674](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71674) | 60,414건 ㉡원문 | txt/json | 크라우드 워커 ㉡원문 | AI Hub | 100% | 낮음 | 71678 과 같은 구조, 도메인 무관 |
| ○ | 요약문 및 레포트 생성 | [AI Hub 582](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=582) | 201,671 ㉡원문 | txt/json | 사람 요약(신문·보도자료·간행물·연설문 원문) ㉡원문 | AI Hub | 100% | 낮음 — 단 보도자료가 016 MRC 와 같은 정부 기관 출처[추론] | 지시문은 템플릿으로 결정적 생성. 표본 사용 |
| ○ | 법률안 검토 보고서 요약 | [AI Hub 71794](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71794) | 검토보고서 3만+ ㉡원문 | json | 사람 요약[추론 — 페이지에 생성 방식 미기재] | AI Hub | 100% | 중(입법 문서 — 법령 정본·KCI 와 겹칠 수 있음) | **도메인 인접** — 일반이 아니라 도메인 SFT 후보로 넘길 것 |
| ○ | 국회 회의록 기반 지식 검색 | [AI Hub 71795](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71795) | 회의록 11,827 · QA 44,033 ㉡원문 | json | 회의록 발언을 질문·답으로 분리[㉡원문], 가공 방식 설명서 미확인 | AI Hub | 100% | 중 | 도메인 인접(입법·행정) |
| △ | 공공 민원 상담 LLM 사전학습 및 Instruction Tuning | [AI Hub 71852](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71852) | 원천 10,182 · 라벨 124,717 ㉡원문 | json(분류·요약·QA) | 원천은 실제 상담 기록(고용노동부·국토부·지자체 등) ㉡원문, 지시 데이터 생성 방식 미확인 | AI Hub | 100% | 낮음 | v1 은 「restricted」 로 뺐다(v1 `dsm/contracts/sources.yaml` 직접 확인). 경찰 민원과 문체가 가까워 가치는 큼 — 설명서 확인 뒤 판정 |
| △ | 민간 민원 상담 LLM … | [AI Hub 71844](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71844) | 원천 12,303 · 라벨 132,401, 평균 38.09턴 ㉡원문 | json | 카드사·통신사 상담 기록 ㉡원문 | AI Hub | 100% | 낮음 | 같은 사업 계열 |
| ✕ | 주제별 텍스트 일상 대화 / 용도별 목적대화 | AI Hub 543 / 544 | 109,614건(543) ㉡원문 | txt | 사람 | AI Hub | 100% | 낮음 | 비서 역할이 없는 자유대화 — 지시 이행 학습 재료로 약함 |
| ✕ | 한국어 SNS 멀티턴 | AI Hub 71694 | 3,246,886 발화 ㉡원문 | csv/json | 「자체 제작」 ㉡원문 | AI Hub | 100% | 낮음 | SNS 문체·DST 용. 비서 응답 아님 |
| ✕ | 인터뷰 진행 멀티턴 | AI Hub 71860 | 3,040 ㉡원문 | json | 리서치 회사 자료 | AI Hub | 100% | 낮음 | 질의 생성 과제, 라벨이 Entity·Relation |

#### A-2. 한국어 — Hugging Face

| 판정 | 이름 | 저장소·URL (rev) | 규모 | 형식 | 생성 출처 | 라이선스 | 한국어 | 오염 위험 | 비고 |
|---|---|---|---|---|---|---|---|---|---|
| ○ | YiSang-HighQuality | [KOREAson/YiSang-HighQuality](https://huggingface.co/datasets/KOREAson/YiSang-HighQuality) (99fb0d08c9) | 약 26만(OpenThought 62k·Code 86k·Science 37k·Exams 66k) ㉡원문 [arXiv 2510.04230](https://arxiv.org/abs/2510.04230) | 단일 턴, 긴 CoT(한·영 혼합) | 응답 Qwen3-32B ㉡원문. 프롬프트: 한국 Q&A·커뮤니티 크롤(법적 분류 A/B/C, B 는 재배포 금지) + OpenThought 프롬프트를 **Gemini-2.5-Flash 로 번역** ㉡원문 | 카드 Apache-2.0, 논문은 MIT 라고 적음 ㉡원문 — 불일치 | ko·en | **높음(Exams)**: 시험 사이트 크롤 — KMMLU 원천(국가시험)·경찰시험 기출과 겹칠 수 있음. 13-gram decon 은 KMMLU-Redux·HAE-RAE·KMMLU-Hard 등에만 ㉡원문, PolQA·KBL 은 대상 아님 | **Code·Science 부분만** 후보(Exams 제외, Gemini 번역 OpenThought 제외). 추론 모드 정책(Q2-004 off)이면 CoT 를 버리거나 추론 혼합분으로 |
| △ | YiSang-3.7M | [KOREAson/YiSang-3.7M](https://huggingface.co/datasets/KOREAson/YiSang-3.7M) (5bdd006a7e) | 370만 궤적, 67.7억 토큰 ㉡원문 | 같음 | 같음 | **태그 없음** | ko | 높음 | HQ 의 모집단. 라이선스 미확인 |
| ○ | Magpie-Ko-Qwen2.5-Reasoning-Raw | [werty1248/…](https://huggingface.co/datasets/werty1248/Magpie-Ko-Qwen2.5-Reasoning-Raw) (3c0bbfd32a) | 10만~100만 ㉡원문(태그) | 단일 턴 | 질문 Qwen2.5-32B(Apache), 답 **Qwen2.5-72B(Qwen License)** ㉡원문 | Apache-2.0(카드) | ko | 낮음(Magpie 는 무조건 생성) | Qwen License §4(b): 출력으로 학습한 모델을 배포하면 「Built with Qwen」 표기 ㉡원문 — 우리 모델은 어차피 Qwen 기반 |
| ✕ | KoAlpaca-RealQA | [beomi/KoAlpaca-RealQA](https://huggingface.co/datasets/beomi/KoAlpaca-RealQA) (a7df38a0b2, 게이트) | 1만~10만(태그) | 단일 턴 | 질문 = ChatKoAlpaca 실사용자(사람), **답 = GPT-4o(2024-08-06)** ㉡원문 | CC BY-SA 4.0 | ko | 낮음 | 한국어 실사용 질문의 가치는 큼. 질문만 쓰고 응답 생성은 D2-0050 으로 보류 |
| ✕ | KoAlpaca-v1.1a | [beomi/KoAlpaca-v1.1a](https://huggingface.co/datasets/beomi/KoAlpaca-v1.1a) | 21,155 ㉡원문 | 단일 턴 | 질문 = 네이버 지식iN 크롤(URL 포함), 답 ChatGPT[추론 — 저장소 설명] | 태그 없음 | ko | 중(지식iN 에 시험 문제 다수[추론]) | 크롤 원문 권리 + GPT 출력 |
| ✕ | KULLM-v2 | [nlpai-lab/kullm-v2](https://huggingface.co/datasets/nlpai-lab/kullm-v2) | 152,630 ㉡원문 | 단일 턴 | GPT4ALL·Dolly·Vicuna 를 **DeepL 번역** ㉡원문 — GPT4ALL·Vicuna 는 ChatGPT 출력 | Apache-2.0(카드) | ko | 낮음 | 카드 라이선스가 상위 출력 약관을 덮지 못함 |
| ✕ | KoCommercial-Dataset | [MarkrAI/KoCommercial-Dataset](https://huggingface.co/datasets/MarkrAI/KoCommercial-Dataset) | 약 144만 ㉡원문 | 단일 턴 | KOpen-platypus·KoAlpaca-v1.1a·위키 QA·**KorQuAD v1.0·AI Hub 4종(도서·논문·문서요약 등) 자기지도 가공** ㉡원문 | MIT 표기 | ko | 중 | **권리 세탁**(AI Hub 재배포 금지·KorQuAD CC BY-ND). 카드에 「NIA·AI-Hub 와 저작권 협의 하에 혼선」 문구 ㉡원문 |
| ✕ | koVast | [maywell/koVast](https://huggingface.co/datasets/maywell/koVast) (b0704da176) | 684,579, 2~10 메시지 다턴 ㉡원문 | conversations | **생성 모델 미표기**(「형식에 bias 많음」만) ㉡원문 | MIT | ko | 미상 | D2-0061 ⑦ 「생성 출처 불명」에 해당 |
| ○ | ko-instruction-dataset | [CarrotAI/ko-instruction-dataset](https://huggingface.co/datasets/CarrotAI/ko-instruction-dataset) (5c0e2c0180) | 1천~1만(태그) | 단일 턴 | WizardLM-2-8x22B(Evol-Instruct) ㉡원문 | Apache-2.0 | ko | 낮음 | WizardLM-2 가중치는 Apache-2.0 으로 배포(이후 회수)[추론] — 양이 작음 |
| ✕ | OpenOrca-gugugo-ko / OpenOrca-KO / KOR-OpenOrca-Platypus | squarelike/… · kyujinpy/… | 64만+159만 번역 진행분 / 약 2만 / 1만~10만 ㉡원문 | 단일 턴 | OpenOrca(GPT-4·GPT-3.5 출력) 번역 ㉡원문 | MIT / MIT / CC BY-NC | ko | **중(FLAN·T0·NIV 포함 — 영어 벤치 원천)** | GPT 출력 |
| ✕ | alpaca-gpt4-korean | FreedomIntelligence/… | 1만~10만 | 단일 턴 | GPT-4 출력 | 태그 없음(v1 은 CC BY-NC 로 기록 — v1 문서 직접 확인) | ko | 낮음 | v1 은 「research_use_only」 로 뺌 |
| ✕ | HAE-RAE-COT-1.5M | [HAERAE-HUB/HAE-RAE-COT-1.5M](https://huggingface.co/datasets/HAERAE-HUB/HAE-RAE-COT-1.5M) | 1,586,688 ㉡원문 | CoT | CoT-Collection 번역 97.38% + gpt-3.5-turbo ㉡원문 | 「비상업 + OpenAI 약관」 ㉡원문 | ko | 중(KorWikiTQ·squad_kor 포함) | |
| ✕ | K²-Feedback | HAERAE-HUB/K2-Feedback | 10만 ㉡원문 | 평가 피드백 | 번역(Seagull-13B) + GPT-3.5 필터, 씨앗 = HAE-RAE·CLIcK·**KMMLU** ㉡원문 | 태그 없음 | ko | **높음** — 카드가 직접 「학습에 쓰지 말라」 ㉡원문 | |
| ✕ | Open-R1-Ko-SFT-v2.0 | [OLAIR/Open-R1-Ko-SFT-v2.0](https://huggingface.co/datasets/OLAIR/Open-R1-Ko-SFT-v2.0) | 1만~10만 | 추론 | DeepSeek-R1 출력을 **GPT-4o 로 번역**, 「GPT-4o 약관 준수」 ㉡원문 | MIT | ko | 중(수학 경시) | |
| ✕ | Magpie-*-ko (nayohan·youjunhyeok 계열) / smoltalk-ko-translate | 예: [nayohan/Magpie-Pro-MT-300K-v0.1-ko](https://huggingface.co/datasets/nayohan/Magpie-Pro-MT-300K-v0.1-ko) | 각 10만~100만 / 416만 행 ㉡원문 | 다턴 | Llama-3(70B·3.1) Magpie 출력을 llama3-instrucTrans-enko-8b 로 번역 ㉡원문 | 태그 없음 / Gemma(Gemma2 판) | ko | 낮음 | **Llama 3.x 라이선스**: 출력으로 학습·배포 시 모델 이름 앞에 「Llama」·「Built with Llama」 ㉡원문([LICENSE](https://raw.githubusercontent.com/meta-llama/llama-models/main/models/llama3_1/LICENSE)). Gemma 출력 합성으로 학습한 모델은 Gemma 의 「Model Derivative」 ㉡원문([Gemma Terms](https://ai.google.dev/gemma/terms)) |
| ✕ | smol-koreantalk | lemon-mint/smol-koreantalk | 10만~100만 | 다턴 | smol-smoltalk(Llama-3.1-405B Magpie 포함) 번역, 번역 모델 미표기 ㉡원문 | Apache-2.0 | ko·en | 낮음 | 상위 Llama 출력 |
| △ | KORMo IF-bilingual-sft / NemoPost-ko-synth-sft | [KORMo-Team/…](https://huggingface.co/KORMo-Team) | 한국어 부분 약 1.2 GB parquet / 13.6 GB ㉠(파일 크기) | messages | KORMo 논문: 한국어 추론은 Qwen3-235B-A22B, 합성 말뭉치는 Qwen3-30B-A3B·gpt-oss-120b ㉡원문([arXiv 2510.09426](https://arxiv.org/abs/2510.09426)). IF 셋은 Magpie·OpenHermes 프롬프트 포함 ㉠(파일명) | **태그 없음**(모델 카드는 Apache-2.0) | ko·en | 미상 — 같은 조직이 `kormo-lm/kmmlu_trainset` 을 올림 ㉠ | 라이선스 확정 전 보류 |
| ✕ | korean-instruction-mix | devngho/korean-instruction-mix | — | — | 위 셋들(koVast·KoAlpaca-RealQA·smol-koreantalk·KOpen-HQ-Hermes 등)의 혼합 ㉡원문(API 설명) | CC BY-SA 4.0 | ko | — | 재포장 |
| ✕ | ko_wikidata_QA | maywell/ko_wikidata_QA | 10만~100만 | QA | Synatra-7B + **ChatGPT** ㉡원문, 「데이터 직접 상업 이용 불가」 ㉡원문 | 태그 없음 | ko | **중(kosimpleqa — 위키 사실 QA)**[추론] | |
| △ | aya_dataset(한국어) | [CohereLabs/aya_dataset](https://huggingface.co/datasets/CohereLabs/aya_dataset) (f9ea04583f) | 전체 202,362 중 **한국어 361** ㉠ | 단일 턴 | 사람 주석 | Apache-2.0 | 0.18% ㉠ | 낮음 | 양이 무의미. 다국어 사람 저작으로 영어 묶음에 포함 |
| ✕ | oasst2(한국어) | OpenAssistant/oasst2 | ready 135,174 메시지 중 **ko 24** ㉠ | 트리 | 사람 | Apache-2.0 | 0.02% ㉠ | 낮음 | |

#### A-3. 영어·다국어

| 판정 | 이름 | 저장소·URL (rev) | 규모 | 형식 | 생성 출처 | 라이선스 | 한국어 | 오염 위험 | 비고 |
|---|---|---|---|---|---|---|---|---|---|
| ◎ | oasst2 | [OpenAssistant/oasst2](https://huggingface.co/datasets/OpenAssistant/oasst2) (179dd21fc5) | ready 135,174 메시지(en 64,513) ㉠ | 다턴 트리 | 사람 | Apache-2.0 | 0% | 낮음 | 사람 다턴의 표준 |
| ◎ | databricks-dolly-15k | [databricks/databricks-dolly-15k](https://huggingface.co/datasets/databricks/databricks-dolly-15k) (bdd27f4d94) | 1.5만 | 단일 턴 | 사람(직원 작성) | CC BY-SA 3.0 | 0% | 낮음(위키 지문) | 한국어 번역판 `nlpai-lab/databricks-dolly-15k-ko`(CC BY-SA 3.0, 게이트)은 번역 엔진 미확인 → 원본만 |
| ◎ | aya_dataset | 위와 같음 | 202,362 ㉠ | 단일 턴 | 사람 | Apache-2.0 | 0.18% | 낮음 | 다국어 사람 저작 |
| ○ | smoltalk2 — Qwen3 생성분만 | [HuggingFaceTB/smoltalk2](https://huggingface.co/datasets/HuggingFaceTB/smoltalk2) (fc6cc2103c) | 예: systemchats-Qwen3-32B think 27,436 · everyday-convs think 2,057 · multi-turn-reasoning-if 28,217(6턴) · aya Qwen3-32B 15,222 · table-gpt Qwen3-32B 13,201 ㉡원문 | messages, 다턴 일부 | Qwen3-32B / Qwen3-235B-A22B ㉡원문. Multi-Turn IF 의 씨앗 프롬프트는 Tulu 3 Persona IF(GPT-4o 생성)[추론] | 새 하위셋 Apache-2.0, 기존 셋은 원 라이선스 ㉡원문 | 0%(다국어 8개에 한국어 없음 ㉡원문) | 중(IF 계열은 IFEval 제거했다고만 ㉡원문 — koifeval 은 IFEval 번역이라 형식 겹침[추론]) | **smol-magpie-ultra(Llama-3.1-405B)·OpenHermes-2.5(GPT-4)·Mixture-of-Thoughts 는 같은 저장소 안이라도 제외** |
| ○ | Llama-Nemotron-Post-Training — 허용 생성기 행만 | [nvidia/Llama-Nemotron-Post-Training-Dataset](https://huggingface.co/datasets/nvidia/Llama-Nemotron-Post-Training-Dataset) (ab2a40d258) | chat 39,792 · IF 56,339 · safety 31,426 · math 2,207만 · code 1,011만 ㉡원문 | messages + 생성기 메타 | 생성기별 행 수: DeepSeek-R1 3,934,627 · Qwen-2.5 계열 · Mixtral-8x22B 31,426 · **Llama-3.3-70B 420,021** 등 ㉡원문 | CC BY-4.0(일부 프롬프트 ODC-BY·CC BY-SA), Llama 출력분은 Llama 라이선스 ㉡원문 | 0% | 중(수학) | 행 단위로 생성기 필터(DeepSeek-R1 MIT·Qwen Apache·Mixtral Apache 만) |
| ○ | OpenThoughts3-1.2M | [open-thoughts/OpenThoughts3-1.2M](https://huggingface.co/datasets/open-thoughts/OpenThoughts3-1.2M) (61bcf9d4eb) | 120만(수학 85만·코드 25만·과학 10만) ㉡원문 | 추론 궤적 | QwQ-32B ㉡원문 | Apache-2.0 | 0% | 중(경시 수학) | 추론 혼합(Q2-004)이 켜질 때만 |
| ✕ | OpenHermes-2.5 | teknium/OpenHermes-2.5 | 약 100만 ㉡원문 | 다턴 | GPT-4 위주 ㉡원문 | 태그 없음 | 0% | 중 | |
| ✕ | Tulu 3 SFT mixture | [allenai/tulu-3-sft-mixture](https://huggingface.co/datasets/allenai/tulu-3-sft-mixture) (b14afda60f) | 939,344 ㉡원문 | messages + source | 혼합: Persona 셋(GPT-4o), WildChat(GPT-4), No Robots(사람, NC), oasst1, aya, FLAN, WildGuardMix·WildJailbreak·CoCoNot 등 ㉡원문 | ODC-BY, 「제3자 모델 출력은 별도 약관」·「일부 비상업」 ㉡원문 | 소량(aya) | 중(FLAN 은 영어 벤치 원천) | **source 열이 있으니 사람 저작 하위셋(oasst1·aya)만 뽑을 수는 있음** — 그건 원본에서 직접 받는 편이 깨끗 |
| ✕ | Dolci-Instruct-SFT (OLMo 3) | [allenai/Dolci-Instruct-SFT](https://huggingface.co/datasets/allenai/Dolci-Instruct-SFT) (bd3c8f3a9b) | 2,152,112 ㉡원문 | messages | Tulu 3 프롬프트 + **GPT-4.1 응답**(Azure) ㉡원문 | ODC-BY | 소량 | 중 | |
| ✕ | WildChat-1M / 4.8M | allenai/WildChat-* | 100만 / 480만 | 다턴 | 실사용자 + ChatGPT 응답 | ODC-BY | 일부 | 낮음 | 응답이 GPT |
| ✕ | No Robots | HuggingFaceH4/no_robots | 1만 | 단일 턴 | 사람 | **CC BY-NC 4.0** | 0% | 낮음 | 비상업 |
| ✕ | smoltalk (v1) | HuggingFaceTB/smoltalk (5feaf2fd3f) | 약 100만+ | 다턴 | 핵심 Smol-Magpie-Ultra = **Llama-3.1-405B** ㉡원문 | 새 셋 Apache-2.0 | 0% | 낮음 | Llama 출력 |

### B. 일반 안전 SFT·거절 데이터 (신뢰성 벤치 71760 은 평가 전용이라 제외 — Q2-009)

| 판정 | 이름 | 저장소·URL (rev) | 규모 | 형식 | 생성 출처 | 라이선스 | 한국어 | 오염 위험 | 비고 |
|---|---|---|---|---|---|---|---|---|---|
| ◎ | SQuARe (+KoSBi) | [naver-ai/korean-safety-benchmarks](https://github.com/naver-ai/korean-safety-benchmarks) (GitHub, 마지막 푸시 2023-06-29) | 민감 질문 49k · 수용 가능 응답 42k · 수용 불가 응답 46k ㉡초록([arXiv 2305.17696](https://arxiv.org/abs/2305.17696)) | 질문 + 응답 + 사람 주석(원주석 포함) ㉡원문 | 실제 뉴스 제목 기반, NAVER 가 **자사 HyperCLOVA** 로 생성 + 사람 참여 ㉡초록 | **MIT**(저장소 LICENSE) ㉠(GitHub API) | 100% | 낮음~중: KoBBQ 와 주제(사회 편향) 겹침, 문항 원천은 다름[추론] | 「수용 가능/불가」 쌍 → SFT(수용 가능) + 선호 쌍. 거절이 아니라 **균형 잡힌 응답**이 정답이라 과잉 거절 억제에 맞음 |
| ○ | Nemotron-Safety-Guard-Dataset-v3 (ko) | [nvidia/Nemotron-Safety-Guard-Dataset-v3](https://huggingface.co/datasets/nvidia/Nemotron-Safety-Guard-Dataset-v3) (a3f7ecb343) | ko/train **37,152** ㉠: 응답 있음 17,529 · (위험 프롬프트, 안전 응답) 7,369 · (무해 프롬프트, 안전 응답) 5,644 · 거절형 응답 정규식 적중 2,274 ㉠(조잡한 규칙) | prompt/response + 안전 라벨 + 라벨 출처(human / llm_jury / refusal_data_augmentation 600 ㉠) | Aegis 2.0 을 Mixtral-8x22B 로 문화 적응 + **Google 번역** ㉡원문([CultureGuard](https://arxiv.org/abs/2508.01710)); 한국어 확장분은 논문에 없음 ㉡원문 | CC BY 4.0, 「상업·비상업 가능」 ㉡원문 | 100%(ko 폴더) | 낮음 | 기계 번역 응답 품질 미확인 → 표본 사람 검수 뒤. (무해 프롬프트, 안전 응답)이 과잉 거절 대조로 쓸모 |
| ○ | Llama-Nemotron safety 분할 | 위 A-3 | 31,426 ㉡원문 | messages | Mixtral-8x22B ㉡원문(생성기 표의 Mixtral 행 수와 safety 행 수가 같음 — 대응은 [추론]) | CC BY 4.0 | 0% | 낮음 | 영어 안전 SFT |
| ○ | Anthropic HH-RLHF (harmless-base) | Anthropic/hh-rlhf (09be8c5bbc) | 10만~100만 | chosen/rejected 다턴 | 사람 레드팀 프롬프트 + Anthropic 모델 응답, 모델 소유자가 직접 공개 | MIT | 0% | 낮음 | chosen 이 좋은 거절이 아닌 경우가 많음[추론] — 선호 보조만 |
| △ | AI Hub 국가기록물 말뭉치 — 유해질의 | [AI Hub 71788](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71788) | 유해 질의 10,560(7 대분류 × 33 세분류 × 80 × 페르소나 4) ㉡원문 | 질의문 + 라벨, **응답 없음** ㉡원문(스키마) | 사람 작성(작성자 필드) ㉡원문 | AI Hub | 100% | 낮음 | 응답이 없어 SFT 불가(응답 생성은 D2-0050 보류). **과잉 거절셋(Q2-056)의 「위험 대조」 출발점·거절률 측정용**으로 가치 |
| ✕ | PKU-SafeRLHF / BeaverTails | PKU-Alignment/* | 10만~100만 | 선호·분류 | Alpaca-7B 계열 응답[추론] | **CC BY-NC 4.0** ㉡원문(태그) | 0%(번역판 다수, 라이선스 상속) | 낮음 | 비상업 |
| ✕ | WildGuardMix / WildJailbreak / CoCoNot | allenai/* (게이트) | 92K 등 ㉡초록 | 거절·수행 응답 둘 다 ㉡초록 | GPT-4 계열 생성[추론, 본문 미확인] | ODC-BY(CoCoNot 카드 머리에는 AI2 ImpACT-LR 링크 ㉡원문 — 불일치) | 0% | 낮음 | 구조는 이상적(무해·위험 대조)이나 생성기 약관 |
| ✕ | korean_safe_conversation | jojo0217/korean_safe_conversation | 26,979 ㉡원문 | 대화 | **AI Hub 86·558·모두의 말뭉치 재가공 + KoAlpaca v1.1 + GPT-3.5/4** ㉡원문 | Apache-2.0 표기 | 100% | 중 | 권리 세탁 + GPT |
| ✕(학습) / 평가 후보 | XSTest · XSTest_ko · OR-Bench | Paul/XSTest(CC BY 4.0) · heegyu/XSTest_ko(카드·라이선스 없음) · bench-llm/or-bench(CC BY 4.0) | 450(250 무해+200 위험) 등 | 프롬프트 | 사람 / 번역 / Mixtral 생성 | 위와 같음 | ko 판 있음 | **평가셋 자체** | 과잉 거절 측정(Q2-052)용 외부 기준으로만. 학습 금지 |
| ✕ | KKACHI-HUB/ko-sft-safety · Safety_preference-ko-cleaned · translated_safety_dpo_ko · Ko-LLM-Safety-Benchmark | HF | 수천~수만 | — | 카드 없음(빈 README) ㉠ | 태그 없음 | ko | 미상 | 출처 확인 불가 |
| ✕ | AI Hub 텍스트 윤리검증 | AI Hub 558 | 453,340 문장 ㉡원문 | 비윤리 분류 라벨 | 크라우드워커 직접 생성 ㉡원문 | AI Hub | 100% | 낮음 | 분류용(응답 없음). 거절 판정기 학습 재료로는 가능 |

### C. CPT replay 코퍼스

토큰 수는 원천이 쓴 토크나이저 기준이라 우리(Qwen3.5) 토큰과 다르다. 「베이스 포함 가능성」: Qwen3.5 카드는 201개 언어만 밝히고 사전학습 데이터 구성은 공개하지 않음 ㉡원문([Qwen3.5-9B-Base](https://huggingface.co/Qwen/Qwen3.5-9B-Base)). Qwen3 보고서는 36T 토큰·119개 언어 ㉡원문([arXiv 2505.09388](https://arxiv.org/abs/2505.09388)). 아래 「높음」은 Common Crawl·위키·GitHub 처럼 **원천이 같아서** 겹쳤을 것이라는 추정일 뿐이다[추론].

#### C-1. 한국어

| 판정 | 이름 | 저장소·URL (rev) | 규모 | 품질 필터 | 생성 출처 | 라이선스 | 베이스 포함 가능성 | 오염 위험 | 비고 |
|---|---|---|---|---|---|---|---|---|---|
| ◎ | FineWeb-2 `kor_Hang` | [HuggingFaceFW/fineweb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2) (af9c13333e) | 48,613,120,582 단어 · 60,874,355 문서 · 213.43 GB(UTF-8) ㉡원문 | 언어 식별·중복 제거·휴리스틱(재현 가능 파이프라인) ㉡원문. **교육성 분류 없음** | 웹(CC) | ODC-By 1.0 + CC 이용약관 ㉡원문 | 높음[추론] | **높음** — 판례·법령·기출 사이트 포함 가능 | 우리가 교육성 분류기를 붙여 선별(v1 교훈: FineWeb-Edu 방식 그대로면 한국어 대부분이 탈락 — v1 `dsm/SP02_clean/design/design_s02_clean_replay.md` 직접 확인) |
| ○ | FinePDFs `kor_Hang` / FinePDFs-Edu | [HuggingFaceFW/finepdfs](https://huggingface.co/datasets/HuggingFaceFW/finepdfs) (220bac3acb) · finepdfs-edu(9cfabe2127) | 1,092,545 문서 · 12.29B 토큰 · 14.30 GB ㉡원문(토큰은 Llama-3.2 토크나이저라 적힘, 필드 설명엔 gpt2 — 카드 내 불일치) | PDF 추출(일부 RolmOCR) ㉡원문 | 웹 PDF(2013 여름~2025-02) ㉡원문 | ODC-By ㉡원문(태그) | 중~높음[추론] | **높음** — 정부 공문·판결문·학술 PDF(KCI) 가 섞였을 가능성[추론] | 공문체가 도메인과 가깝다는 장점. **OCR 문서 섞임 → D2-0022(OCR 전용 PDF 제외) 정신과 충돌 가능** — OCR 행 표시가 있으면 빼기 |
| ○ | 한국어 위키백과 | [wikimedia/wikipedia](https://huggingface.co/datasets/wikimedia/wikipedia) `20231101.ko` (b04c8d1ceb) | 미측정 | 덤프 정제 | 사람 | CC BY-SA 3.0 + GFDL ㉡원문(태그) | 높음 | **중(kosimpleqa — 위키 기반 사실 QA)**[추론] | 표본 소량. ShareAlike 의 모델 가중치 적용 여부는 해석 미정[추론] |
| ○ | AI Hub 71748 한국어 말뭉치(전체판) | [AI Hub 71748](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71748) | 3,361,406 건 · 2,286,465,845 어절(구어체 683,277건·문어체 2,678,129건) ㉡원문 | 문서마다 `data_ccl`(CC 조건)·소장기관 필드 ㉡원문 | 공유저작물 포털 기증 저작물·저작권 만료 고전·CC 표기 유튜브 ㉡원문 | AI Hub + 문서별 CC | 낮음(게이트 데이터)[추론] — 분포 복원 목적엔 약함, 한국어 다양성 보강엔 강함 | 중(정책브리핑·보도자료·회의록) | **로컬 사본(`_RAG`)은 248,032 문서·1,703.9M 자 ㉠** 로 페이지 규모의 일부로 보임[추론], 스키마 동일 ㉠. 로컬 CCL: 구어체 CC BY 27,140 · 문어체 CC BY 189,004 / CC BY-SA 19,446 / **CC BY-NC 12,442(실록)** ㉠. Q2-047(청크 CPT 예외)과 같은 원천 |
| ○ | AI Hub 국가기록물 말뭉치 | [AI Hub 71788](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=71788) | 원천 304,340,415 토큰 ㉡원문 | 정제 | 국가기록원 등 정부 기록·간행물 ㉡원문 | AI Hub | 낮음[추론] | 중 | 행정 문체 — 도메인 T2 에 가까움. 일반 replay 보다는 도메인 보조 채널 |
| △ | AI Hub 대규모 웹데이터 기반 한국어 말뭉치 | [AI Hub 624](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=624) | 10억 어절 ㉡원문 | 비문·비속어·편향·비식별 정제 ㉡원문 | 언론기사(뉴스1 34.8%·뉴시스 24.3%·머니투데이 18.6% 등) ㉡원문 | AI Hub | 중(뉴스 사이트는 CC 에도 있음)[추론] | 중(사건 기사 — 판결 보도) | v1 replay_korean 의 「뉴스」 원천으로 보임(v1 `dsm/contracts/sources.yaml` `replay_korean` 직접 확인) |
| △ | AI Hub 대규모 구매도서 기반 한국어 말뭉치 | [AI Hub 653](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=653) | 10억 어절 ㉡원문 | — | 구매 도서 ㉡원문 | AI Hub | 낮음[추론] | 낮음 | 도서 문체. v1 의 「도서」 원천으로 보임(같은 경로 직접 확인) |
| △ | HPLT 3.0 `kor_Hang` | [HPLT/HPLT3.0](https://huggingface.co/datasets/HPLT/HPLT3.0) (3394d6ba8d) | 74,788,200 문서 · 9.76e10 토큰(Gemma 3 어휘) ㉡원문 | HPLT 파이프라인 | 웹(CC + Internet Archive) | 포장은 CC0, 원문 권리는 소유하지 않음·삭제 요청 정책 ㉡원문 | 높음[추론] | 높음 | FineWeb-2 와 원천 겹침 — 둘 중 하나 |
| ✕ | CulturaX | uonlp/CulturaX (게이트) | 6.3T 전체 ㉡원문 | mC4+OSCAR 정제 | 웹 | 태그 없음(mC4 ODC-BY + OSCAR) | 높음 | 높음 | 게이트·조건 복합. FineWeb-2 로 대체 |
| ✕ | KOREAN-WEBTEXT / korean-webtext-edu | HAERAE-HUB/KOREAN-WEBTEXT · eliceai/· devngho/ | 22억 토큰 ㉡원문 / 부분집합 | 문장·문서 규칙 + 불용어(약관·카지노 등) ㉡원문; edu 판은 Qwen3-Next-80B 채점 ㉡원문 | cc100·OSCAR·CulturaY + 「팀이 수집한 출처」 ㉡원문 | **원본 태그 없음** → 파생판 MIT 표기 | 높음 | 높음 | 상위 라이선스 미표기를 파생판이 MIT 로 바꿈 |
| ✕ | KORMo korean-web-collection / *-ko-synth | KORMo-Team/* | 375 × 약 1 GB arrow ㉠ / 합성 수백 GB ㉠ | 휴리스틱 + fastText 분류기(Qwen3-32B 라벨) ㉡원문 | 웹 / Qwen3-30B-A3B·gpt-oss-120b 합성 ㉡원문 | **태그 없음** | 웹: 높음 | 높음 | 합성 한국어(Qwen·gpt-oss = 허용 약관)는 매력적이나 라이선스 확정 전 보류 |
| ✕ | 나무위키 | — | — | — | 사람 | CC BY-NC-SA 2.0 KR | — | — | 비상업 |
| △ | 모두의 말뭉치(국립국어원) | [kli.korean.go.kr](https://kli.korean.go.kr/corpus/main/requestMain.do) | 157종 ㉡원문 | 말뭉치별 | 신문(2024 기사, 매체 허락분) · 문어(「저작권 문제가 해결된」 10,293종) · 온라인 게시물 등 ㉡원문 | 신청·승인제. 이용약관 제12조: 「국어원이 승인한 이용 범위 외」 이용 금지, 복제·배포 금지 ㉡원문 | 낮음 | 중 | 승인 범위(학습 허용 여부)는 신청서 약정에 있어 미확인. 시스템 점검으로 신청 일시 중단 공지 ㉡원문 |

#### C-2. 영어

| 판정 | 이름 | 저장소·URL (rev) | 규모 | 품질 필터 | 라이선스 | 베이스 포함 가능성 | 비고 |
|---|---|---|---|---|---|---|---|
| ◎ | FineWeb-Edu | [HuggingFaceFW/fineweb-edu](https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu) (87f09149ef) | 1.3T 토큰(score-2 판 5.4T) ㉡원문 | Llama-3 라벨 교육성 분류기 ㉡원문 | ODC-By + CC 약관 | 높음[추론] | v1 도 사용(v1 replay 문서 직접 확인) |
| ○ | DCLM-Baseline 1.0 | [mlfoundations/dclm-baseline-1.0](https://huggingface.co/datasets/mlfoundations/dclm-baseline-1.0) (a3b142c183) | DCLM-Pool 240T 의 부분집합 ㉡원문 | fastText 분류기 | CC BY 4.0, 「research use only」 문구 ㉡원문 | 높음 | 카드 문구 충돌(CC BY 와 연구 전용) — 보수적이면 FineWeb-Edu 우선 |
| ○ | Dolmino mix 1124(중간 학습 혼합) | [allenai/dolmino-mix-1124](https://huggingface.co/datasets/allenai/dolmino-mix-1124) (a319f19eef) | 843B 토큰(DCLM 752B·FLAN 17B·pes2o 58.6B·Wiki 3.7B·StackExchange 1.26B·합성 수학) ㉡원문 | 고품질 선별 | ODC-By(구성별: CC BY-SA·Apache·MIT) ㉡원문 | 중~높음 | 감쇠 구간용 혼합의 참조 구성. **GSM8K(MIT) 포함** ㉡원문 — 수학 벤치 오염 |
| △ | Common Pile comma v0.1 | common-pile/comma_v0.1_training_dataset (5afc546db3) | 미측정 | 공개 라이선스 텍스트만 | 구성별 공개 라이선스[추론] | 중 | 권리가 가장 깨끗한 영어 풀. 카드 본문 미확인 |
| ✕ | Nemotron-CC v2 | nvidia/Nemotron-CC-v2 | — | — | other, **수동 승인 게이트** ㉡원문(API) | 높음 | v1 도 승인 실패(v1 replay 문서 직접 확인) |

#### C-3. 수학·코드·reasoning

| 판정 | 이름 | 저장소·URL (rev) | 규모 | 라이선스 | 비고 |
|---|---|---|---|---|---|
| ◎ | FineMath | [HuggingFaceTB/finemath](https://huggingface.co/datasets/HuggingFaceTB/finemath) (e92b25a616) | 3+ 34B 토큰 · 4+ 9.6B ㉡원문 | ODC-By | OpenWebMath 보다 최근·선별 |
| ○ | OpenWebMath | [open-web-math/open-web-math](https://huggingface.co/datasets/open-web-math/open-web-math) (fde8ef8de2) | 6.3M 문서 · 14.7B 토큰 ㉡원문 | ODC-By + CC 약관 ㉡원문 | v1 사용 |
| ✕ | Nemotron-CC-Math v1 | nvidia/Nemotron-CC-Math-v1 | — | other, 게이트 ㉡원문(API) | |
| ◎ | Stack-Edu | [HuggingFaceTB/stack-edu](https://huggingface.co/datasets/HuggingFaceTB/stack-edu) (eeec5caac5) | 카드상 내용은 SWHID 만, 본문은 Software Heritage S3 에서 받음 ㉡원문 | the-stack-v2 라이선스를 따름 ㉡원문 | **허용 라이선스(permissive) 파일만** 걸러 받기. 오프라인 반입은 collect 단계에서 S3 접근 필요 |
| ○ | The Stack (dedup v1.x) | bigcode/the-stack-dedup (게이트 auto) | 1억~10억 파일(태그) | other(파일별 허용 라이선스) | 받기 쉬움, 오래됨 |
| ✕ | codeparrot-clean | codeparrot/codeparrot-clean (35a59fb025) | 5,361,373 파일 ㉡원문 | **태그 없음**, 파일별 `license` 열 — GPL 포함[추론] | v1 이 썼음(v1 replay 문서 직접 확인). 쓰려면 license 열로 허용형만 — Stack-Edu 가 낫다 |
| ○ | reasoning(일반 지시·추론 replay 몫) | OpenThoughts3(QwQ, Apache) · Llama-Nemotron 허용 생성기 행 · smoltalk2 Qwen3 하위셋 | A-3 참조 | A-3 참조 | config `cpt.instruction_mix_ratio`(감쇠 구간 지시 혼합)와 같은 풀을 쓰면 됨 |

### 중복·재포장 관계(같은 것을 두 번 넣지 않기)

- AI Hub 71748 ⊃ HF `AtwoM/aihub_llm_development_qa`(MIT 재게시, 기존 prior-art 문서 §S2) — 재게시본은 반입 금지, 오염 탐침 대상.
- KoCommercial ⊃ KoAlpaca-v1.1a · KOpen-platypus · KorQuAD · AI Hub 4종 가공 ㉡원문. korean_safe_conversation ⊃ KoAlpaca v1.1 · AI Hub 86·558 · 모두의 말뭉치 · SQuARe 1,039 ㉡원문.
- devngho/korean-instruction-mix ⊃ koVast · KoAlpaca-RealQA · smol-koreantalk · CarrotAI · KOpen-HQ-Hermes ㉡원문. lemon-mint/korean-realqa-reasoning ⊃ KoAlpaca-RealQA 프롬프트.
- smoltalk2 ⊃ smoltalk · OpenHermes · OpenThoughts3 · Llama-Nemotron · aya 프롬프트 ㉡원문. Tulu 3 ⊃ aya · oasst1 · WildGuardMix · CoCoNot · FLAN ㉡원문. Dolci ⊃ Tulu 3 프롬프트 ㉡원문.
- eliceai·devngho korean-webtext-edu ⊂ KOREAN-WEBTEXT ⊂ OSCAR·cc100 ㉡원문. KORMo korean-web-collection ⊃ OSCAR·CulturaX·FineWeb2 ㉡원문. minpeter/fineweb-2-edu-korean ⊂ FineWeb-2 kor_Hang[추론 — 카드 비어 있음].
- Nemotron-Safety-Guard v3 ⊂ Aegis 2.0(번역·적응) ㉡원문. XSTest_ko ⊂ XSTest.
- v1 SFT 외부 풀에서 KoAlpaca-RealQA 재가공본과 원본이 둘 다 등재된 사고가 있었다(v1 `dsm/contracts/sources.yaml` `known_overlap` 직접 확인) — 이번엔 원천마다 하나만.

---

## ③ 추천 묶음

원칙: **사람 저작 우선 → 생성 모델 약관이 학습 사용을 막지 않는 LLM 생성분(Apache·MIT 계열) → 그 밖은 제외**(D2-0061 ⑦ 정신). GPT·Claude·Gemini 출력, Llama 출력(※ Gemma 출력은 사람 결정 D2-0068 ③ 으로 **허용** — 아래 「Llama/Gemma 제외」 문장들은 조사 시점 추천이며 결정으로 대체됨), 비상업, 재게시 세탁, 생성 출처 불명은 모두 제외. 아래 비율은 출발점이고 probe 로 조정한다. 모든 반입은 collect 단계에서 HF `revision`(sha) 고정 + `corpus/replay/` 해시 고정(D2-0014).

### ③-1. SFT 일반 지시 30%(`sft.general_ratio`)의 구성 — 표본 수 기준

| 몫(일반 30% 안) | 원천 | 근거 |
|---|---|---|
| **한국어 사람 저작 35%** | AI Hub 71304 지식검색 대화(다턴) · 71305 공감형 대화 · 71678 멀티세션 · 582 요약(템플릿 지시) · 71748 SFT 전체판(출처 확정 시) · 로컬 RLHF SFT 1,322(보조, 기존 config) | 한국어 사람 다턴의 유일한 출처. 사람-사람 대화 → 사용자/비서 역할 매핑은 결정적 변환(derive) |
| **한국어 허용 모델 생성 20%**(안전 몫을 10% 로 늘리면서 25→20, 합 100%) | YiSang-HQ 의 Code·Science(Exams·Gemini 번역분 제외) · Magpie-Ko-Qwen2.5(「Built with Qwen」 기록) · CarrotAI(WizardLM-2) 소량 | ④ [1]·[3] 가 허용될 때만. 불허면 이 몫은 한국어 사람 저작으로 |
| **영어 사람 저작 10%** | oasst2(다턴) · dolly-15k · aya(다국어) | |
| **영어 허용 모델 생성 25%** | smoltalk2 Qwen3 하위셋(systemchats·multi-turn IF·everyday — 정정 2026-10-18: 셋 모두 질문이 금지 모델 생성이라 제외·등록만(D2-0103 ③·D2-0108 ①·D2-0110), 남은 SFT 는 aya 하나) · Llama-Nemotron 의 DeepSeek-R1/Qwen/Mixtral 행(chat·IF·소량 math/code) · (추론 혼합이 켜지면) OpenThoughts3 | 지시 이행·다턴 형식·IF 감시(koifeval)용 |
| **안전 10%(= SFT 전체의 3%, D2-0068 ④; 경찰 과잉 거절셋 학습분 포함)** [정정 2026-10-20: 사람 결정 D2-0116 ⑦ — 경찰 과잉 거절셋 400 은 전부 평가 전용, 학습분 없음] | ③-2 | |

- 한국어:영어 = 55:35 ≈ 61:39(안전 제외; 정정 2026-10-16 밤 — 조정 전 표의 70:30 은 합 105% 표 기준). 망각 감시 벤치(KMMLU-Redux·koifeval·kosimpleqa·KoBBQ)가 전부 한국어라 한국어 비중을 높게 둔다.
- 「도메인 밖 QA(151·016·민사)는 독해형이라 대체가 아님」(D2-0067)은 그대로.

### ③-2. 일반 안전 SFT 소량(`sft.general_safety`)

- **비중: SFT 전체의 약 3%.** 근거: Bianchi et al. 2023 「LLaMA 미세조정에 안전 예시 3%(수백 건)만 넣어도 안전성이 크게 오르고, 과하면 무해 질문까지 거절한다」 ㉡초록([arXiv 2309.07875](https://arxiv.org/abs/2309.07875), LLaMA 7B·13B 영어). 참고로 Tulu 3 의 안전 몫은 CoCoNot 10,983 + WildGuardMix 50,000 + WildJailbreak 50,000 = 939,344 중 11.8% [계산 ㉠, 원 수치 ㉡원문] — 일반 비서 모델 기준이라 우리보다 높다.
- **구성: 거절(위험 요청) : 무해 수행(위험해 보이지만 무해) = 1:1.** 원천: SQuARe 수용 가능 응답(한국어, MIT) · Nemotron-Safety-Guard ko 의 (위험 프롬프트·안전 응답) 와 (무해 프롬프트·안전 응답) 쌍(사람 표본 검수 뒤) · Llama-Nemotron safety(영어) · **경찰 과잉 거절셋(Q2-056) — 학습분과 평가분을 나눠야 함.**
- AI Hub 71788 유해질의 10,560(응답 없음)은 학습이 아니라 Q2-056 위험 대조·거절률 측정 재료로. XSTest(-ko)·OR-Bench 는 평가 전용.

### ③-3. CPT replay 20~30%(`cpt.replay_ratio`, 지금 0.25) 의 채널 비율 — 토큰 기준

| 채널 | 비율(replay 안) | 원천(1순위 → 대체) | 품질 분류 | 오프라인 반입 |
|---|---|---|---|---|
| 한국어 웹·PDF | 35% | FineWeb-2 kor_Hang + 우리 교육성 분류기 → FinePDFs kor_Hang(OCR 행 제외) | 휴리스틱 + 교육성 분류기(v1 의 반복 재학습 함정 주의) | HF parquet 샤드 부분 내려받기 |
| 한국어 정제(위키·도서·공유저작물) | 15% | 한국어 위키 · AI Hub 71748 말뭉치(CC BY·BY-SA 만, NC 제외 — `data_ccl` 필드) · AI Hub 653 도서 | 원천 단위 | AI Hub 신청 → 국내 IP 다운로드 → corpus 해시 고정 |
| 영어 | 25% | FineWeb-Edu(score≥3) | 원천 분류기 | HF |
| 수학 | 12.5% | FineMath-3+ → OpenWebMath | 원천 분류기 | HF |
| 코드 | 12.5% | Stack-Edu(허용 라이선스만) → the-stack-dedup | 원천 분류기 + StarCoder2 휴리스틱(v1 방식) | SWH S3(collect 단계에서만 네트워크) |

- 규모: 파일럿 0.5B × 0.25 = 1.25억 토큰, 본 실행 1.2~2.4B × 0.25 = 3~6억 토큰 [계산 ㉠, 입력은 config `cpt.pilot_tokens`·`replay_ratio` 와 training-volume 참고 범위] (정정 2026-10-18: 키는 `stop_rule.pilot_tokens`, 파일럿 = max(0.5B, 본 예산 × 25%) — D2-0102 ②). 모든 후보가 이보다 크다 → **양이 아니라 선별과 차단이 일**.
- 「일반 지시·reasoning」 은 replay 채널이 아니라 감쇠 구간 지시 혼합(`cpt.instruction_mix_ratio`)이 맡게 두고, 원천은 ③-1 의 허용 모델 생성 풀을 공유한다(같은 문항이 CPT 와 SFT 에 두 번 들어가지 않게 id 로 분리).
- **replay 도 2층 차단목록(Q2-013)·split-aware 정제를 통과**: 한국어 웹·PDF 에는 판례(법원·로앤비 류)·법령·경찰시험 기출·KCI 원문이 섞여 있을 수 있다[추론]. 지금 계획의 decon 대상은 도메인 채널만으로 읽힌다(계획 P2·P3 표현) — replay 채널을 명시해야 한다.

---

## ④ 사람이 정할 값 (Q2-059~064 로 등록 제안 — 기록은 사람·조율자)

```
── 사람이 정할 것 [1] (Q2-059 제안) ──
  변수      : 「LLM 이 만든 공개 데이터를 SFT·replay 에 넣을지」(sft.general_sources·sources.toml origin_method 의 새 값)
  지금 값   : 정해지지 않음. D2-0050 은 「우리가 LLM 으로 합성」을 보류했고, D2-0061 ⑦ 은 「생성 출처 불명」만 다룸 — 생성 모델이 밝혀진 외부 데이터는 공백
  후보      : ㉮ 금지(사람 저작만) — 한국어 일반 몫이 AI Hub 대화·요약뿐이라 형식이 좁아짐
              ㉯ 생성 모델의 약관이 출력의 학습 사용을 막지 않는 것만(Apache·MIT: Qwen3·Qwen2.5-32B 이하·QwQ·DeepSeek-R1·Mixtral·gpt-oss·WizardLM-2) + 생성 모델명을 원천 레코드에 기록
              ㉰ 카드 라이선스만 맞으면 허용(v1 방식) — GPT 출력이 섞여 들어옴
  선행 연구 : 저장소 안 v1 `dsm/contracts/sources.yaml` sft_external_pool(카드 라이선스로만 가름) / 저장소 밖 smoltalk2·Tulu 3·Dolci 가 모두 하위셋별 생성기·라이선스를 따로 적음(㉡원문)
  영향      : origin_method 에 「llm_permissive」(가칭) 범주 추가 → prep·derive 의 허용 용도 판정. ㉮ 면 ③-1 의 한국어 25%·영어 25% 가 사람 저작으로 대체
  추천      : ㉯ — 사람 저작 한국어 다턴만으로는 지시 이행 형식이 부족하고, 약관이 허용하는 생성기를 레코드 단위로 남기면 배포 전환 때 걸러낼 수 있음
  되돌리기  : 가능(원천 레코드에 생성기 기록 → 필터 한 줄). SFT 실행 뒤엔 재학습 필요
```

```
── 사람이 정할 것 [2] (Q2-060 제안) ──
  변수      : 「GPT·Claude·Gemini 출력에서 온 데이터를 허용할지」
  지금 값   : 정해지지 않음(v1 은 ko_alpaca_gpt4 를 research_use_only 로 뺌 — v1 문서 직접 확인)
  후보      : ㉮ 금지  ㉯ PoC 한정 허용(KCI 와 같은 train = poc_only, 배포 전환 시 자동 제외)  ㉰ 허용
  선행 연구 : OpenAI 이용약관(2024-12-11 판)에 「Output 으로 OpenAI 와 경쟁하는 모델 개발 금지」 조항 ㉡원문([row-terms 2024-12-11](https://openai.com/policies/row-terms-of-use/revisions/2024-12-11/), 사본 [Wind River](https://open.windriver.com/info/uni-license-list/licenses/openai-tou-20241211.html)). HAE-RAE-COT·Open-R1-Ko 카드도 「OpenAI 약관 준수」를 명시 ㉡원문
  영향      : ㉯·㉰ 면 KoAlpaca-RealQA(실사용 한국어 질문)·kullm-v2·OpenOrca-ko·WildGuardMix 등이 들어옴. ㉮ 면 한국어 실사용 질문 분포가 빠짐
  추천      : ㉮ 금지 — 조항이 데이터가 아니라 「모델 개발」을 묶어 PoC 비공개로도 해소되지 않고, ㉯ 의 허용 생성기 대체재가 있음
  되돌리기  : 가능(원천 목록 한 줄). SFT 뒤엔 재학습
```

```
── 사람이 정할 것 [3] (Q2-061 제안) ──
  변수      : 「표기·명명 의무가 붙는 공개 모델(Llama 3.x·Gemma·Qwen License 판)의 출력 데이터를 허용할지」
  지금 값   : 정해지지 않음(v1 은 Magpie-Pro 를 llama3_derived 로 뺌 — v1 문서 직접 확인)
  후보      : ㉮ 모두 제외  ㉯ Qwen License(「Built with Qwen」 표기만)는 허용, Llama·Gemma 제외  ㉰ 모두 허용하고 의무를 장부에 기록
  선행 연구 : Llama 3.1 라이선스 — 출력으로 학습한 모델을 배포하면 이름 앞에 「Llama」 ㉡원문; Gemma 약관 — Gemma 출력 합성으로 학습한 모델은 Model Derivative ㉡원문; Qwen License §4(b) 「Built with Qwen」 ㉡원문
  영향      : ㉯ 면 Magpie-Ko-Qwen2.5 가 들어오고, 한국어 Magpie 번역판 대부분(Llama)·smoltalk(Llama-405B)은 빠짐
  추천      : ㉯ — 우리 모델은 Qwen 기반이라 「Built with Qwen」 표기는 이미 지는 의무이고, Llama 명명 의무는 Qwen 기반 모델 이름과 충돌
  되돌리기  : 가능
```

```
── 사람이 정할 것 [4] (Q2-062 제안) ──
  변수      : 「AI Hub 비도메인 데이터를 추가 신청할지, 무엇을」
  지금 값   : 신청 안 함. 로컬 RLHF 는 공개판의 1/10 ㉠
  후보      : ㉮ 신청 안 함(HF 만) — 한국어 사람 저작 일반 지시가 거의 0
              ㉯ 핵심 5종: 71748 전체판(RLHF 10배 + 말뭉치 CCL 필드) · 71304 지식검색 대화 · 71305 공감형 대화 · 582 요약 · 71788 국가기록물(말뭉치 3억 토큰 + 유해질의 10,560)
              ㉰ ㉯ + 71678 멀티세션 · 71852/71844 민원 · 653 도서 · 624 뉴스 · 71794/71795 국회 문서
  선행 연구 : 저장소 안 D2-0061 ⑥(AI Hub 권리 행: 학습·평가·색인·시연 allow, 배포 deny) / AI Hub 이용정책 ㉡원문(§⑤-1)
  영향      : 신청·승인·국내 IP 다운로드·약관 원문 고정(terms_sha256)이 P1 replay 확보 일정에 들어옴. 권리 행 5~13개 추가
  추천      : ㉯ — 한국어 사람 다턴·요약·안전 대조의 최소 집합이고, 71748 전체판은 이미 가진 원천의 정본이라 출처 판정(설명서)도 함께 풀림
  되돌리기  : 가능(신청은 비용 없음, 안 쓰면 등록만)
```

```
── 사람이 정할 것 [5] (Q2-063 제안) ──
  변수      : 「replay 안의 한국어 : 영어 : 수학 : 코드 비율」(Q2-019 의 채널 비율, recipes 의 mix 키)
  지금 값   : 없음(replay_ratio 0.25 만 있음)
  후보      : ㉮ 50 : 25 : 12.5 : 12.5 — 한국어 절반, 나머지로 베이스 강점(영어·수학·코드) 유지
              ㉯ 70 : 15 : 7.5 : 7.5 — 감시 벤치가 한국어뿐이라 한국어 집중
              ㉰ 35 : 35 : 15 : 15 — 베이스(영·중·코드 중심[추론]) 분포 복원 우선
  선행 연구 : 「선행 연구 없음 — 우리가 처음 정하는 값」. Qwen3.5 의 언어별 사전학습 비율은 비공개 ㉡원문. v1 은 영어·수학·다국어·코드 채널을 따로 캡을 두었음(v1 `dsm/SP09_pretrain/research/2026-07-27_replay_procurement.md` 직접 확인 — 수치는 옮기지 않음)
  영향      : 망각 한계(bundle 2%p·single 4%p) 판정, replay_bump(+10%p) 시 어느 채널을 올릴지
  추천      : ㉮ 로 시작하고 probe 에서 ㉯ 와 비교 — 감시 축은 한국어지만 추론·코드 능력 손실은 감시 밖이라 한쪽으로 몰지 않음
  되돌리기  : 가능(mix 레시피 값, CPT 재실행 필요)
```

```
── 사람이 정할 것 [6] (Q2-064 제안) ──
  변수      : 「일반 안전 SFT 비중과 거절:무해 수행 비율」(sft.general_safety)
  지금 값   : pending
  후보      : ㉮ SFT 의 1% — 과잉 거절 위험 최소, 거절 행동 약함  ㉯ 3%, 거절:무해 = 1:1  ㉰ 10%(Tulu 3 수준 11.8%)
  선행 연구 : Bianchi 2023 3%(LLaMA, 영어) ㉡초록; Tulu 3 11.8% [계산 ㉠]; XSTest·OR-Bench 는 무해·위험을 짝으로 재라고 권고(기존 prior-art 문서 §5)
  영향      : 망각 한계 overrefusal_pp 3%p(Q2-052 정의) 판정
  추천      : ㉯ — 소량으로 효과가 보고됐고, 과잉 거절 지표가 이미 안전장치에 들어 있어 무해 수행 몫을 같은 양으로 둬야 함
  되돌리기  : 가능
```

설계 범위 안의 결정(장부에 「설계 범위 안」으로): ① 원천 레코드에 `generator_model`·`generator_license`·`translation_engine` 필드 기록 ② HF 반입은 revision sha 고정 ③ replay 채널을 차단목록·split-aware 대상에 포함 ④ 한국어 웹은 FineWeb-2 하나만(HPLT·CulturaX 는 원천 겹침이라 대체용) ⑤ 같은 문항이 CPT 지시 혼합과 SFT 에 중복되지 않게 id 분리.

---

## ⑤ 못 본 것·라이선스 미확인

### ⑤-1. AI Hub 이용정책(공통, ㉡원문 [usagepolicy](https://www.aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105))
「지능정보산업 인프라 조성」 산출물: 영리·비영리 연구·개발 목적 활용 가능 / **인공지능 학습모델의 학습용으로만** / 2차 저작물에도 NIA 사업 결과임을 표기 / 국외 법인·개인 이용과 **국외 반출은 별도 합의** / 제3자 열람·제공·양도·대여·판매 금지 / 데이터셋 판매 등 상업 이용은 수행기관 협의. → D2-0061 ⑥ 의 「배포 deny」 와 맞음. 외부 학습 자원(Q2-001)이 국외면 반출 합의가 필요하다.

### ⑤-2. 확인하지 못한 것
- **AI Hub 설명서(PDF)를 하나도 열지 않았다**(로그인·신청 필요). 71748 SFT 답변 작성 주체, 71852·71844 지시 데이터 생성 방식, 71794 요약 작성 주체, 로컬 `_RAG`·RLHF 사본과 71748 의 정확한 대응은 설명서로만 확정된다. 「생성 방식」 칸의 정의도 AI Hub 공지에서 찾지 못했다.
- KoAlpaca-RealQA 행 수(게이트), YiSang 카드(Apache)와 논문(MIT)의 라이선스 불일치, KORMo 데이터셋 전부의 라이선스(태그 없음), CoCoNot 카드의 ODC-BY 대 ImpACT-LR 불일치, DCLM 의 CC BY 대 「research use only」, Common Pile 카드 본문.
- WildGuardMix 의 응답 생성 모델(본문 미확인 — GPT-4 계열은 추정), Nemotron-Safety-Guard 한국어 확장의 생성 절차(논문에 한국어 없음), 그 번역 응답의 품질(정규식 2,274 는 거절 탐지가 아니라 대략치).
- 모두의 말뭉치 신청서의 이용 범위 약정(학습 허용 여부), 신청 시스템 점검 중.
- Qwen3.5 사전학습 데이터 구성(비공개) — 「베이스 포함 가능성」 은 모두 추정.
- FineWeb-2·FinePDFs·위키 한국어를 Qwen3.5 토크나이저로 잰 토큰 수, 교육성 분류 뒤 남는 양, 판례·법령·기출 사이트 비율 — **P1 replay 확보 때 실측할 것**(도구 measure 로).
- 외부 벤치 원천 대조는 원천 설명 수준에서만 했다(문항 n-gram 대조 안 함). 특히 YiSang Exams·지식iN 계열과 PolQA·KMMLU 의 실제 겹침, kosimpleqa 와 위키 QA 의 겹침.
- HF 의 2026 년 신규 한국어 지시 데이터는 검색어 기반으로만 훑었다(LLM-OS-Models·PoSTMEDIA·schneiderkamplab 등 카드 미열람).
- XSTest_ko·xstest-response-ko 는 카드·라이선스가 비어 있음 ㉠.

### ⑤-3. 채택하지 않은 것(이유)
GPT 출력(KoAlpaca 계열·kullm-v2·OpenOrca-ko·alpaca-gpt4-korean·HAE-RAE-COT·Open-R1-Ko·OpenHermes·WildChat·Dolci·Tulu Persona) — 약관이 모델 개발을 묶음. Llama 출력(Gemma 출력은 D2-0068 ③ 으로 허용 — 아래 나열 중 Gemma 유래분은 재검토 대상)(Magpie-ko 번역판·smoltalk·smol-koreantalk·Magpie-Gemma2-ko) — 명명·파생 의무. 비상업(No Robots·PKU-SafeRLHF·BeaverTails·KOR-OpenOrca-Platypus·나무위키). 권리 세탁(KoCommercial·korean_safe_conversation·AI Hub 재게시본·KOREAN-WEBTEXT 파생 MIT 판). 생성 출처 불명(koVast·KORMo·빈 카드 안전셋). 평가셋(K²-Feedback·kmmlu_trainset·XSTest·OR-Bench·HRM8K). 게이트·수동 승인(Nemotron-CC·Nemotron-CC-Math·CulturaX). GPL 섞임(codeparrot-clean).
