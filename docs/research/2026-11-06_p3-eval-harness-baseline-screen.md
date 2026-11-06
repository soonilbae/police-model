# 단계 3 평가 하네스·기준점·후보 선별 — 선행 연구 심층 분석 (2026-11-06 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 작성: 2026-11-06 · 조사 역할(횡단) · 조사 B(평가 하네스·기준점·후보 선별). 보존 분할·오염·판정 통계는 조사 A 몫이라 여기서 다루지 않는다(겹치는 곳은 「→ 조사 A」로만 표시).
- 물음: 단계 3(`docs/plan/rebuild-plan.md` 「### P3」 표 — eval 하네스·baseline·screen 행)과 평가 계약 초안(`docs/tools/eval.md` 판 1·판 2 일부)을 최신 선행 연구에 비춰 무엇을 바꾸거나 보강해야 하나.
- 먼저 본 저장소 문서(다시 검색하지 않음): `docs/research/2026-10-16_qa-utilization-prior-art.md`(OLMES 고정 5-shot·보기 순환·PriDe·선택지만 기준선·「My Answer is C」·tinyBenchmarks·과잉 거절 지표 — §1·§2·§4·§5), `2026-10-22_related-work-by-stage.md`(§2·§7·§12~16 — 도메인 CPT 선례·피할 주장), `2026-10-24_general-korean-benchmarks.md`(일반 한국어 벤치 후보·라이선스), `2026-10-14_stop-rule.md`(DataDecide·Signal and Noise 인용), `docs/data/corpus-intake-2026-10-23_eval.md`(외부 벤치 반입 판본), config `recipes/police/config/{eval,holdout}.yaml`·`config.yaml` 의 `base_model`.
- **수치 출처 표지**: ㉠ 내가 잰 것(이번에 HF·GitHub API·체크포인트 머리글을 직접 조회) · ㉡ 원문(arXiv 본문·초록·공식 문서)에서 읽음 · ㉢ 검색 요약·제3자 요약에서 읽음(옮기지 말고 원문을 직접 확인할 것). 확인 못 한 것은 [미확인], 근거 없는 판단은 [추정].
- 내려받은 것: 없음(가중치·데이터 미수령). HF·GitHub 메타데이터 API, 모델 카드 README·LICENSE·config.json, safetensors **머리글만**(범위 요청) 읽었다. 작업 디렉터리는 세션 스크래치 공간(저장소 밖).

---

## 0. 맨 위 — 지금 계획을 바꾸거나 보강해야 할 것(우선순위 순)

1. **「OLMES 식 MCQ 두 형식」의 뜻이 어긋나 있다.** OLMES 의 두 형식은 **보기 본문 우도(cloze)** 와 **보기 문자 우도**이고, 작은 모델은 문자 형식을 아직 못 다뤄 본문 우도로 재야 공정하다(OLMES ㉡). 우리 계획·config(`bench.mcq_scoring.measure`)의 두 형식은 **문자 우도 + 생성 후 파싱**이다. 둘 다 정당한 선택이지만 「OLMES 식」이라 부르면 틀린다. 더 중요한 것은 **작은 대리 모델(1.7B)과 학습 초기 체크포인트의 판단**이다. DataDecide(ICML 2025)와 Signal and Noise(2025)는 작은 규모의 판단에서 **연속 지표(정답 확률·정답 BPB)** 가 정확도보다 예측력이 높다고 보고한다(30과제 평균 SNR 10.0 → 31.5, 판정 정확도 개선 90% 과제 ㉡). → **main 과제에도 「정답 BPB(또는 정답 보기 본문 우도)」를 함께 기록하고, 대리 모델·후보 선별·학습 곡선 추세 판단에는 그것을 주 지표로** 둔다. 판정(gate) 형식은 그대로 둔다.
2. **지시 모델·SFT 모델의 우도 채점 렌더가 계약에 없다.** 판 1 렌더는 채팅 틀 없이 `질문 … 답:` 뒤에 `" " + 문자`를 붙인다(eval.md §3 ②③). 기준점 행렬은 거의 다 지시 모델이고 학습 곡선 판정도 짧은 SFT 뒤 모델이다. lm-eval 은 채팅 틀을 켜면 **이어쓰기 앞 공백을 없애고**(구분자 = 빈 문자열) few-shot 을 여러 턴으로 바꾼다(㉡ lm-eval 문서). 생각 끔 표지도 틀마다 다르다: Qwen3 혼합형은 생각을 끄면 도움말 머리 뒤에 빈 생각 구간을 넣고(㉠ Qwen3-8B 채팅 틀), Qwen3.5 는 **기본이 생각 켬**(㉡ 카드), Gemma 4 는 시스템 프롬프트의 생각 토큰으로 켠다(㉡ 카드). → 계약 판 2 에 **「채팅 틀 안 렌더」**(틀 문자열 해시·생각 끔 방식·도움말 머리까지 프롬프트·이어쓰기는 문자만)를 정의하고 결과 줄의 `chat_line` 을 채운다.
3. **기준점 행렬의 행 이름이 실제 모델과 1:1 로 대응하지 않는다.** ㉠ HF 조회: Qwen3 는 **4B·30B-A3B 만 2507 순수 지시판**이 있고, **8B·14B 는 생각 켬/끔 혼합형 하나뿐**이다. 「Qwen3 Instruct 4B/8B/14B」가 4B 에서 2507 판인지 혼합형인지 정해지지 않았다. Qwen3.5-9B 지시판은 생각이 기본으로 켜져 있다. Gemma 4 12B 는 **2026-10-30 에 토크나이저를 고쳤다**(이상 토큰 209개 정정 ㉠ 커밋 기록) — 저장소의 「공개 14일 미만 리비전 금지」 규칙에 따르면 2026-11-13 전에는 이 판을 고정할 수 없다. → 행마다 repo·revision·생각 끔 방식을 config 등록부에 적고(지금 대부분 `repo: null`), 생각 모드는 행렬 전체에 같은 규칙으로 둔다(사람 결정 [1]).
4. **P3 표에 남은 `judge-repro`(LLM 심사 재현)와 config `eval.judge_family_exclude`·`judge_votes` 는 「채점은 전부 규칙」 원칙과 어긋난다.** 같은 이유로 **KCL 서술형(169문항)은 루브릭 LLM 판정이라 우리가 채점할 수 없다**(KCL 초록 ㉡ — LLM-as-a-judge). → P3 eval 행에서 `judge-repro` 를 빼거나 「쓰지 않음」으로 적고, KCL 은 **다지선다 283문항만** 판정 밖 외부 벤치로 쓴다(서술형은 보관만 — 사람 결정 [6]).
5. **생성 후 파싱(규칙 추출)은 검증 없이 쓰면 안 된다.** xFinder(ICLR 2025)는 기존 평가 틀의 정규식 추출 정확도가 가장 좋은 틀에서도 74.38% 라고 보고했다(㉢ 검색 요약 — 원문 확인 필요). LawBench 는 「답을 추출하지 못한 비율」을 **기권률**로 따로 보고한다(㉡ README). → 계약에 ① 추출 규칙(한국어 「정답: ③」·「③번」·「(다)」 등 꼴 목록)을 버전으로 고정 ② 과제마다 **추출 실패율** 보고 ③ 기준점 실행 뒤 모델별 50문항 표본의 추출 정오를 사람이 확인(감사 몫은 조사 A 의 표본 감사 예산과 함께 셈)을 넣는다.
6. **망각 감시는 「형식」이 아니라 「지식」을 재야 한다.** Spurious Forgetting(ICLR 2025)은 연속 학습의 성능 하락 상당 부분이 지식 손실이 아니라 **과제 형식 정렬의 손상**이라고 보고했다(㉢ 검색 요약). KMMLU-Redux/Pro 저자 프로토콜은 **영점 CoT 생성·탐욕 디코딩**(㉡ 본문)이라 CPT 직후 base 체크포인트에는 맞지 않는다. → CPT·학습 곡선 체크포인트의 망각은 **우도 형식(문자 우도 + 정답 BPB)** 으로 재고, 생성형은 SFT 뒤에만 잰다. 우리 점수는 저자 공개 점수와 **비교 불가**라고 보고서에 적는다.
7. **「SNR」의 뜻을 단계별로 나눠야 한다.** Signal and Noise 의 SNR = 모델 집단의 최종 점수 상대 퍼짐 ÷ **한 학습의 마지막 n 체크포인트 상대 표준편차**(㉡). P3 에는 체크포인트 잡음이 없다(학습 전). → P3 에서는 「기준점 행렬 간 퍼짐 ÷ 문항 부트스트랩 표준오차」(문항 표집 잡음 SNR)만 재서 외부 벤치·하위 과목의 신호 크기를 **보고**하고, 체크포인트 잡음 SNR 은 학습 곡선 지점이 생기는 P7.5 로 넘긴다. 이 정의는 선행 연구와 다르므로 이름을 구분한다(「문항 SNR」·「체크포인트 SNR」).
8. **후보 선별(screen)에 「도구가 그 모델을 받을 수 있나」 관문이 없다.** ㉠ 체크포인트 머리글 조회: `Qwen3.5-9B-Base` 는 **시각 인코더(0.456B)·다중 토큰 예측 층(0.243B)이 붙은 이미지-텍스트 체크포인트**이고 층의 일부가 **선형 주의(linear attention)** 다. Gemma 4 E4B·12B 는 any-to-any(시각·음성 포함), Ministral 3 8B Base 도 시각 탑이 붙은 꼴이다. 지금 `ckpt import` 등록 구조는 `qwen3` 하나다(ckpt.md §3). → screen 첫 관문 = 「텍스트 몸통만 꺼내 적재·순전파·저장 왕복이 되는가」(ckpt import 계약 안건), 그다음이 점수.
9. **「9B 이하」를 세는 법이 정해져 있지 않다.** ㉠ `Qwen3.5-9B-Base` = 전체 9.653B · 시각 제외 9.197B · 시각·다중 토큰 예측 제외(임베딩 1.017 + 몸통 6.920 + 출력층 1.017) **8.954B**. 세는 법에 따라 후보 자격이 갈린다(사람 결정 [3]).
10. **긴맥락 BPB 는 긴맥락 손상을 놓칠 수 있다.** LongPPL(ICLR 2025)은 전 토큰 평균 PPL 이 긴 맥락이 필요한 소수 핵심 토큰을 묻어 버린다고 보고했다(LongPPL 과 긴맥락 벤치 상관 −0.96 ㉢). → 긴맥락 셋의 지표를 「같은 뒷부분의 BPB 를 **짧은 앞맥락 vs 긴 앞맥락**으로 두 번 재서 그 차(긴맥락 이득)」로 함께 기록한다. 외부 모델로 핵심 토큰을 고르는 LongPPL 원법은 실행 때 다른 모델이 필요해 쓰지 않는다. **선행 연구 없음 — 차이 지표의 정의는 우리가 처음 정하는 값**[추정 설계].
11. **보정(Brier·ECE)은 같은 후처리 단계끼리만 비교한다.** 지시·RLHF 모델은 base 보다 MCQ 보정이 나쁘다는 보고가 일관된다(㉢ 여러 arXiv). B1(CPT+SFT)과 A0(공식 지시판)의 Brier 차이에는 「학습 방식」이 섞인다. 보기 확률은 **순환 평균한 보기별 확률**로 계산하면 위치 편향을 덜 탄다[추정 설계].
12. **우리 하네스와 공개 구현을 한 번 맞대어 본다.** Lessons from the Trenches(2024)는 「다른 구현의 결과를 옮겨 오지 말라」고 권하고(㉡), HRET 는 한국어 평가에서 기관마다 프로토콜이 달라 **최대 10%p** 차이가 난다고 보고했다(㉡ 초록). → 개발 시점에 공개 과제 하나(예: KoBEST 또는 KMMLU-Redux 일부)를 우리 eval 과 lm-eval(MIT)로 같은 모델에 돌려 문항별 고른 답 일치율을 잰다. 제작사 카드 점수는 기준점 표에 옮기지 않는다.

새 사람 결정 6건(§7). 열린 결정 「베이스 후보 재조사 범위」(open.md Q2-007)와 「추론 모드 정책」(Q2-004)의 근거를 보강한다.

## 0.1 가장 중요한 발견 셋

1. **작은 규모 판단에는 연속 지표가 정확도보다 낫다** — Signal and Noise: BPB 로 바꾸면 30과제 평균 SNR 10.0 → 31.5, 판정 정확도가 90% 과제에서 좋아짐(㉡). DataDecide: 단일 작은 규모 순위가 1B 목표의 승자를 약 80% 맞히고, 연속 우도 지표를 쓰면 여러 과제가 훨씬 적은 계산으로 예측 가능(㉡ 초록). 우리 대리 모델(1.7B)·학습 곡선 추세·후보 선별이 바로 이 상황이다.
2. **기준점 행렬의 실체가 아직 없다** — 행 이름(「Qwen3 Instruct 8B/14B」)에 해당하는 순수 지시판은 존재하지 않고(혼합형만 ㉠), 최신 후보(Qwen3.5·Gemma 4)는 다중모달 체크포인트·생각 기본 켬·최근 토크나이저 변경이 겹친다(㉠). 렌더·생각 모드·판본을 정하지 않으면 행렬 숫자는 재현되지 않는다.
3. **9B 이하 다른 계열 후보 중 Apache-2.0 이면서 base·지시판 짝이 모두 공개된 것은 몇 개뿐이다**(㉠ HF 카드): Kanana-1.5-8B(카카오, Llama 구조, 맥락 32K), Tri-7B(트릴리온랩스, 맥락 4K), Gemma 4 E4B(다중모달), Ministral 3 8B(다중모달), Olmo 3 7B(한국어 약함 [추정]). Kanana-2 는 자체 라이선스(「Powered by Kanana」 표기 등), EXAONE 은 연구·교육 한정, HyperCLOVA X SEED 는 자체 라이선스(월 사용자 1천만 초과 시 별도 조건)다(㉠ LICENSE). A.X 4.0 Light 는 Qwen2.5 기반이라 「다른 계열」이 아니다(㉠ 카드).

---

## 1. 평가 하네스 설계

### 1.1 선행 연구·도구

| 도구·연구 | 무엇을 하나(조건) | 확인 | 라이선스 ㉠ |
|---|---|---|---|
| lm-evaluation-harness (EleutherAI) | 과제 YAML·우도/생성 채점. `--log_samples`(문항별 입력·출력 저장), `--use_cache`(모델 응답 SQLite 캐시 — 같은 요청 재실행 회피), `--apply_chat_template`·`--fewshot_as_multiturn`(채팅 틀 켜면 자동), `--seed` 기본 `0,1234,1234,1234`, `--samples`(문항 색인 지정) | ㉡ 문서 | MIT |
| Biderman et al., *Lessons from the Trenches*, 2024 ([arXiv 2405.14782](https://arxiv.org/abs/2405.14782)) | lm-eval 3년 경험. 권고: 평가 코드 공개 · 프롬프트·우도 매개변수·생성 설정·**답 추출 규칙** 명시 · 분산·유의성 보고 · 질적 오류 분석 · **다른 구현 결과 옮겨 오지 않기** · 모델 출력 공개. 프롬프트의 공백 하나도 성능을 크게 바꿈 | ㉡ 본문 | — |
| OLMES (Gu et al., Findings NAACL 2025, [arXiv 2406.08446](https://arxiv.org/abs/2406.08446)) | MCQ 를 **보기 본문 우도(CF)** 와 **보기 문자(MCF)** 둘 다 재고 나은 쪽 보고. 작은 base 는 CF 가 필요하고 능력이 붙으면 MCF 가 앞섬. 큐레이션 5-shot 고정 | 저장소 10-16 문서 §1 ㉡ + 이번 검색 | Apache-2.0 |
| lighteval (Hugging Face) | 문항별 세부 결과 저장, vLLM 백엔드, 다국어 과제 묶음, 사용자 과제 | ㉢ README 요약 | MIT |
| Inspect (UK AISI) | 실행마다 로그(`.eval`), `eval-retry` 가 실패·취소된 로그만 다시 돌리며 완료 문항 재사용(제3자 요약), 로그 상태(success/error/cancelled) | ㉡ 공식 문서 · ㉢ 재사용 세부 | MIT |
| OpenCompass | MCQ **순환 평가(CircularEval)** 내장 — 보기를 돌린 변형을 모두 맞혀야 정답, 「num 개 이상 맞힘」 지표도 있음. MMBench 기원(VLM 이 순환 적용 시 Top-1 10~20% 하락 ㉢) | ㉡ 문서 | Apache-2.0 |
| HELM (Liang et al., [arXiv 2211.09110](https://arxiv.org/abs/2211.09110)) | 정확도 외 **보정(ECE 10구간·1구간)**·**선택적 분류**(coverage c(t)·선택 정확도 a(t)·면적 SCAA·상위 10% 정확도) | ㉢ 검색 요약(정의는 본문 인용 문구) | Apache-2.0 |
| HRET (HAE-RAE, [arXiv 2503.22968](https://arxiv.org/abs/2503.22968) v5 2026-02) | 한국어 평가 등록부형 도구(KMMLU·HAE-RAE·HRM8K 등), 백엔드 vLLM·HF, 채점 = 문자열·부분 일치·우도·수학 검증·LLM 판정, **한국어 아닌 출력 벌점**. 「프로토콜 불일치로 기관 간 최대 10%p 차」 | ㉡ 초록 | Apache-2.0(저장소) |
| xFinder (Yu et al., ICLR 2025, [arXiv 2405.11874](https://arxiv.org/abs/2405.11874)) | 기존 틀의 정규식 추출 실패를 지적, 작은 LLM 추출기로 대체(정규식 최고 74.38% 대 93.42%) | ㉢ 검색 요약 | — |
| LawBench (EMNLP 2024, [GitHub](https://github.com/open-compass/LawBench)) | 추출 → 채점 2단계, 조문 번호 예측(3-1)은 **추출한 조문 번호 집합 F1**, 조문 암송은 ROUGE-L, **기권률 = 답을 추출하지 못한 비율** 별도 보고 | ㉡ README·㉢ 논문 요약 | Apache-2.0 |

### 1.2 우리 설계와 비교

| 항목 | 우리(eval.md 판 1·판 2 일부 + config) | 선행 관행 | 판단 |
|---|---|---|---|
| 문항 단위 기록 | `results.jsonl`(nel 상위호환)·`eval_trace.jsonl`·프롬프트 원문·해시 | lm-eval `log_samples`, lighteval 세부, Inspect 로그 | **같음**(오히려 계보·권리·봉인 장부가 더 있음) |
| 재개 | 판 1 은 trace 를 재개에 쓰지 않음(뒤로) | lm-eval 응답 캐시, Inspect 실패분 재실행 | **보강**: 결과 줄 단위 `_partial` 재개 시 「이미 쓴 줄은 다시 계산하지 않고 그대로, 마지막 줄은 버리고 다시」 규칙과 재개 전후 같은 content_id 시험(EV 추가). 응답 캐시(모델 응답을 키로 재사용)는 결정성 장부와 겹치므로 쓰지 않음 |
| 렌더 | 채팅 틀 없음, `" " + 문자` | 지시 모델은 채팅 틀 + 빈 구분자 + few-shot 여러 턴 | **바꿈**(§0 ②) |
| MCQ 형식 | 문자 우도 + 생성 파싱(사전 등록), 순환 평균 | OLMES: CF + MCF, 나은 쪽 | **보강**(§0 ①): 정답 BPB 를 main 에도 기록 |
| 위치 편향 | 순환 평균(주)·엄격 순환(보조)·선택지만 기준선 | CircularEval(엄격), PriDe | **같음**(저장소 10-16 문서 결정 그대로) |
| 답 추출 | 판 2 미정 | 정규식(실패 많음), LLM 추출기 | **보강**(§0 ⑤): 규칙 + 기권률 + 표본 확인. LLM 추출기는 원칙상 기각 |
| 재현 정보 | 프롬프트 해시·`gen_config`·`ci_seed` | + 채팅 틀·few-shot id·토크나이저·생각 모드 | **보강**(§1.3 ②) |
| few-shot | config `bench.fewshot` 고정 큐레이션(MCQ 5·MRC 3·극성 5), 지시 모델 0-shot 도 | OLMES 고정 5-shot, lm-eval few-shot 여러 턴 | **같음** + 지시 모델 few-shot 은 여러 턴으로 렌더 |

### 1.3 설계 방향·핵심 사항

- **① 엔진**: 우도 채점은 지금처럼 transformers 순전파(결정 조건), 생성은 vLLM. vLLM 은 배치 구성에 따라 같은 시드에서도 출력이 달라질 수 있다[추정 — 일반적으로 알려진 성질, 이번에 원문 미확인] → 생성형 결과의 결정성은 「같은 기계·같은 배치 크기」에서만 주장하고 measures 에 그 조건을 적는다.
- **② 결과·manifest 에 고정할 것(재현 목록)**: 프롬프트 원문·해시(있음) · **채팅 틀 문자열 해시와 출처(토크나이저 파일의 판)** · **생각 모드 방식**(끔 표지 문자열) · few-shot 문항 id 와 순서 · 디코딩(탐욕/표집·최대 토큰·정지 문자열) · **추출 규칙 판** · 토크나이저 판 · 엔진·판. 결과 줄 `chat_line` 은 지금 null 고정이므로 판 2 에서 채운다.
- **③ 지시·SFT 모델 우도 렌더(제안 `render-2`)**: `채팅틀(사용자: 지시 + 질문 + 보기) + 도움말 머리(+ 생각 끔 표지)` 를 프롬프트로, 이어쓰기 = 보기 문자(앞 공백 없음). base 모델은 `render-1` 그대로. 같은 모델 계열 안 비교(B1 − B0)는 같은 렌더만 쓴다.
- **④ 생성형 추출 규칙**: 한국어 답 꼴(「정답은 ③」·「3번」·「(다)」·「㉢」·영문자)을 규칙 목록으로 고정, 맨 끝 「정답」 문장 우선 → 없으면 첫 단독 보기 표기. 두 개 이상이면 오답(파싱 실패와 구분해 기록). 생각 구간(`<think>…</think>`)은 제거 후 추출. 기권률·추출 실패율·잘림 비율을 과제마다 measures 로.
- **⑤ 한국어 아닌 출력**: HRET 처럼 점수에 벌점을 주지는 않고(판정 규칙을 바꾸지 않음) 「출력 중 한글 비율 < 기준」 문항 비율만 보고한다[설계 범위 안].
- **⑥ 교차 구현 대조**(§0 ⑫): 개발 시점 1회. 우리 도구 실행 경로에 lm-eval 을 넣지는 않는다(실행 때 독립 도구 원칙). lm-eval 은 MIT 라 개발 시점 대조용으로 쓰는 데 라이선스 문제는 없다(배포물에 포함하지 않음).

---

## 2. 지표

### 2.1 보정 — Brier·ECE

- 선행: HELM 의 ECE(10구간)·선택적 분류(㉢). base 모델은 MCQ 에서 비교적 잘 보정되고 지시 학습·RLHF 가 보정을 해친다는 보고가 여럿(예: [arXiv 2606.03437](https://arxiv.org/abs/2606.03437) — Llama 3.1 8B 지시판이 정확도는 높으나 ECE·Brier 가 나쁨, [arXiv 2407.14614](https://arxiv.org/abs/2407.14614) — MCQ 프롬프트에서 지시 학습이 ECE 를 높임; 모두 ㉢ 검색 요약, 동료 심사 여부 미확인).
- 우리 설계: config `eval.required_report` 에 `brier` 가 있다. 정의는 아직 없다.
- 방향: ① 확률 = 보기 문자 로그 확률을 k 개 보기 안에서 정규화(softmax) ② **순환 r 마다 원래 보기 기준으로 되돌려 평균한 보기별 확률**로 Brier(다범주)·ECE(10구간 등폭)를 계산[추정 설계 — 위치 편향이 보정 추정에 섞이지 않게] ③ 비교는 **같은 후처리 단계끼리**(base↔base, SFT↔SFT). A0(공식 지시판)과의 보정 차이는 참고로만(§0 ⑪).
- 생성형 채점에는 확률이 없으므로 Brier·위험–적용률은 우도 형식에서만 낸다.

### 2.2 선택적 답변 — 위험–적용률(risk–coverage)

- 선행: AURC(모든 문턱에서 적용률·오류율 평균, 기권 서베이 [arXiv 2407.18418](https://arxiv.org/abs/2407.18418) ㉢), HELM 의 상위 10% 정확도·SCAA(㉢). 논문마다 과제·신뢰 신호가 달라 AURC 수치를 논문 간 비교할 수 없다(㉢).
- 방향: 신뢰 신호 = 순환 평균 최대 보기 확률. 보고 = AURC + 적용률 50%·80% 에서의 정확도 + 우연 수준 대비. **판정에는 쓰지 않고** 보고만(config 의 `required_report` 와 같음). 신뢰성 벤치의 「모름」류 보기(기존 결정의 보조 지표)와는 별개 축으로 둔다.

### 2.3 인용 정밀도·재현율, 조문 번호 완전일치

- 선행: ALCE(Gao et al., EMNLP 2023, [arXiv 2305.14627](https://arxiv.org/abs/2305.14627))의 인용 재현율·정밀도는 **NLI 모델**로 판정하고, NLI 가 「부분 지지」를 못 잡아 정밀도가 사람 평가보다 낮게 나온다고 저자가 밝힘(㉢). LawBench 조문 번호 예측은 **추출한 조문 번호 집합의 F1**(㉡ README·㉢). Dahl et al., *Large Legal Fictions*(J. Legal Analysis 2024, [arXiv 2401.01301](https://arxiv.org/abs/2401.01301))은 판례 메타데이터로 **검증 가능한 질의**를 만들어 환각률을 쟀다(미국 연방 판례, 공개 모델 58% 이상 — 학회판 ㉢).
- 우리 설계: 「닫힌 책 답의 조문·판례 인용과 근거 제공 조건의 근거 인용」의 정밀도·재현율(config 주석), 조문 번호 완전일치.
- 방향: NLI 판정은 쓰지 않는다(규칙만). **인용 = 정규화한 (법령 정식 이름, 조, 조의, 항) 튜플 집합**, 판례 = (법원, 정규화 사건번호). 정밀도 = 맞는 인용 ÷ 낸 인용, 재현율 = 맞힌 정답 인용 ÷ 정답 인용, **존재하지 않는 조문 번호 비율**(환각 인용 — 법령 원문 색인으로 존재 여부 확인)을 따로. 완전일치는 「조」 단위를 주, 「항」까지를 보조로. 법령 약칭(「도교법」 등) 사전과 시점(개정 전후 조문 번호 이동)은 근거 원천 판본을 고정해 판단 — 시점 규칙은 → 조사 A(법령 시점 tier). **한국어 법령 인용 정규화 규칙의 공개 선례는 찾지 못함 — 우리가 처음 정하는 값.**

### 2.4 BPB 와 긴맥락

- 선행: BPB = 정답의 음의 로그우도 ÷ UTF-8 바이트(Signal and Noise ㉡ — 우리 정의와 같음). 압축률(BPC)과 벤치 평균이 31개 모델·12벤치에서 거의 선형(피어슨 약 −0.9, Huang et al., COLM 2024, [arXiv 2404.09937](https://arxiv.org/abs/2404.09937) ㉢) — 토크나이저가 다른 모델 사이에서도 비교 가능하다는 근거. 단 말뭉치와 벤치가 무관하면 상관이 약하다(㉢ 제3자 요약). LongPPL(ICLR 2025, [arXiv 2410.23771](https://arxiv.org/abs/2410.23771))은 평균 PPL 이 긴맥락 핵심 토큰을 묻는다고 지적(㉢). HELMET(ICLR 2025)은 합성 바늘 찾기가 하류 성능을 잘 예측하지 못한다고 보고(㉢).
- 방향: ① easy 의 정답 BPB 는 그대로 ② 긴맥락 셋은 **긴맥락 이득 = BPB(뒷부분 | 짧은 앞맥락) − BPB(뒷부분 | 긴 앞맥락)** 을 함께 기록(§0 ⑩) — 망각 한계(config `forgetting_limits.longctx_bpb_rel_pct`)를 어느 쪽에 걸지는 조사 A·통계 쪽과 맞출 것(지금 값은 평균 BPB 기준으로 읽힘) ③ 합성 검색 과제(RULER, Apache-2.0 ㉠)는 규칙 채점이 가능하지만 하류 예측력이 약해(HELMET) **보조**로도 넣지 않음 — 넣자는 제안이 나오면 그때 본다.

### 2.5 망각 측정 묶음

- 선행(㉡ KMMLU-Redux/Pro 본문 [arXiv 2507.08924](https://arxiv.org/abs/2507.08924)): Redux 2,587문항(국가기술자격 100종), Pro 2,822문항(전문자격 14종). 프로토콜 = **영점 CoT, 한국어 프롬프트, 비추론 모델 탐욕 디코딩**, 추론 모델 온도 0.6. 원 KMMLU 는 시험셋 내 중복 5.36%·학습–시험 겹침 5.46%·FineWeb2 한국어 오염 1.88%·오류 문항 7.66%; Redux 는 쉬운 문항 38.6% 제거. KBL 논문은 「KMMLU 예시가 경찰 관련 자격시험 등에서 온다」고 적었다(㉡ KBL 본문 — KMMLU 원문은 미확인 → **조사 A 에 넘김: KMMLU 법 과목과 기출 보존분의 겹침 대조**).
- 방향: §0 ⑥. 망각 묶음 판단은 Pro 의 **비법률 몫**만(이미 결정된 방향과 같음). 저장소 10-24 문서의 HRM8K·KoBEST 추천(추론·한국어 이해 축)은 여전히 유효하며 이번 조사로 바뀌지 않는다.

### 2.6 신호 대 잡음(SNR)으로 벤치·하위 과목 고르기

- 선행(㉡ Signal and Noise [arXiv 2508.13144](https://arxiv.org/abs/2508.13144), 60M~32B·465모델·30벤치): 신호 = 비슷한 계산량 모델 집단의 최종 점수 최대 차 ÷ 평균, 잡음 = 한 학습의 마지막 n 체크포인트 상대 표준편차(판정 실험 n = 5). SNR 과 판정 정확도 상관 R = 0.791. 하위 과제를 SNR 순으로 골라 MMLU 는 16과목 부분집합이 전체보다 SNR 이 높고 판정 정확도 +2.6%. 낮은 SNR 과목 20개 중 10개가 라벨 오류 5% 이상 과목 — **낮은 SNR 이 품질 낮은 과제의 표지**일 수 있음. 마지막 체크포인트 평균으로 판정 정확도 68.9% → 71.3%. 어떤 벤치는 문항을 1/10 로 줄여도 SNR 이 더 높았음(「크다고 낫지 않다」).
- 방향: §0 ⑦. P3 에서 외부 벤치·하위 과목·우리 main 과제마다 「문항 SNR」을 기준점 행렬로 재서 표로 남기고, 낮은 과제는 표본 감사(→ 조사 A)의 우선 대상으로 표시. 체크포인트 평균(지수 이동 평균)은 학습 곡선 판정 쪽 안건으로 넘긴다(→ 조사 A·통계). **문항 SNR 을 판정 묶음 구성 변경에 쓸지는 사람 결정 [5].**

---

## 3. 기준점(baseline) 매트릭스

### 3.1 도메인 CPT 논문들이 무엇을 기준점으로 삼았나

| 연구 | 기준점 | 평가 조건 | 우리에게 | 확인 |
|---|---|---|---|---|
| SaulLM-7B (2024, [arXiv 2403.03883](https://arxiv.org/abs/2403.03883)) | 출발 모델 Mistral-7B, Llama2-7B(+chat), 일반 지시판 | 법률 문서 PPL(중앙값 8.69 대 Mistral 9.20·Llama2 9.74), LegalBench-Instruct, Legal-MMLU. **CPT base 만은 0.38(Llama2-7B-chat 0.39 수준)**, 법률 지시학습 뒤 0.61 | 「CPT 만으로는 지시 과제 점수가 안 오른다」 — 우리 판정이 짧은 SFT 뒤에 하는 것과 맞음 | ㉢ 검색 요약 |
| Meditron-70B (2023, [arXiv 2311.16079](https://arxiv.org/abs/2311.16079)) | 같은 크기 출발 모델 Llama-2-70B | ① 퓨샷 문맥 학습: 4벤치 평균 60.8 → 63.3(+2.5) ② 벤치별 미세조정 + CoT 자기일관성 | **같은 출발점 대비 이득이 수 %p** — 기준점은 출발 모델 자신이 가장 중요 | ㉢ 검색 요약 |
| BioMistral (2024, [arXiv 2402.10373](https://arxiv.org/abs/2402.10373)) | 출발 지시판 Mistral 7B Instruct, 다른 의료 모델(PMC-LLaMA·MedAlpaca·MediTron-7B·BioMedGPT), GPT-3.5 | 3-shot 문맥 학습(3시드 평균) + SFT, 영어 의료 QA 10종, 보정·진실성 분석 | 출발 지시판이 강한 기준점(평균 55.9 대 BioMistral 57.3 — 표 설정 미확인) | ㉢ 검색 요약 |
| Jeong et al. (EMNLP 2024, [arXiv 2411.04118](https://arxiv.org/abs/2411.04118)) | **같은 출발 모델**, 모델별 프롬프트 최적화 동일 적용, 통계 불확실성 | 의료 특화 7종 재검증 — 3-shot 에서 기반보다 나은 경우 12.1% | 공정 비교 장치 목록의 근거 | 저장소 10-22 문서 ㉡ |
| Chen et al. (ACML 2025) | 출발 TAIDE·지시판 | CPT 없는 대조 없음 | 「CPT 없는 대조」가 빠지면 주장 불가 | 저장소 10-22 문서 ㉡ |
| KBL (Findings EMNLP 2024, [arXiv 2410.08731](https://arxiv.org/abs/2410.08731)) | EEVE-10.8B·KULLM3-10.7B·EXAONE-3.0-7.8B·Qwen2-7B/72B + 상용 | **영점**, lm-eval, 오픈 모델은 (질문, 보기) 쌍 평균 로짓으로 채점(직접 문자를 생성하면 크게 떨어져서), 상용은 문자 생성, GPT 는 2~3회 평균, 닫힌 책 + BM25 RAG | 한국 법률 벤치의 채점 관행 = 우도. 우리 문자 우도 결정과 같은 방향 | ㉡ 본문 |
| KMMLU-Redux/Pro (2025) | 대형 오픈·상용, 추론 켬/끔 **따로 보고** | 영점 CoT 생성 | 생각 모드는 행을 나눠 보고하는 것이 관행 | ㉡ 본문 |

**정리.** ① 가장 중요한 기준점은 **같은 출발 모델(base)과 그 공식 지시판**이다(Meditron·BioMistral·Jeong). 우리 행렬의 A0(같은 크기 공식 지시판)과 CPT 없는 대조(B0)가 이 자리이고 이미 계획에 있다. ② 다른 도메인 특화 모델은 「참고」 수준이다(라이선스·언어가 맞는 한국어 법률 특화 공개 모델은 이번에도 찾지 못함 — LegalMidm 은 가중치 공개 여부 미확인, 저장소 10-22 문서와 같음). ③ 생각 모드는 행을 나눠 보고한다(KMMLU-Redux/Pro).

### 3.2 우리 행렬 점검 — 행별 실체(㉠ HF API 2026-11-06)

| config 행 | 실제 후보 repo | 라이선스 | 매개변수(카드 총계) | 주의 |
|---|---|---|---|---|
| qwen3-4b-instruct | `Qwen/Qwen3-4B-Instruct-2507`(순수 지시) **또는** `Qwen/Qwen3-4B`(혼합) | Apache-2.0 | 4.02B | 둘 중 하나로 고정 필요. qwen3-4b-base 의 「공식 짝」은 혼합형 쪽이 더 가깝다[추정 — 2507 은 사후학습이 다름] |
| qwen3-8b-instruct | `Qwen/Qwen3-8B`(혼합형뿐) | Apache-2.0 | 8.19B | 생각 끔 = 틀 인자로 빈 생각 구간 삽입(㉠) |
| qwen3-14b-instruct | `Qwen/Qwen3-14B`(혼합형뿐) | Apache-2.0 | 14.77B | 같음 |
| qwen3.5-text | `Qwen/Qwen3.5-9B` 등(4B·9B·27B·35B-A3B…) | Apache-2.0 | 9.65B(9B) | 이미지-텍스트 체크포인트, **생각 기본 켬**, 권장 표집이 탐욕이 아님(비생각 일반 과제 온도 0.7·presence_penalty 1.5 ㉡ 카드) |
| gemma-4-12b-it / gemma-4-12b | `google/gemma-4-12B-it` / `google/gemma-4-12B` | **Apache-2.0**(Gemma 3 의 자체 약관과 다름 ㉠) | 11.96B | any-to-any, **토크나이저 2026-10-30 수정**(14일 규칙) |
| korean-strong-1 | 아래 §4.2 | — | — | 자리표시 |
| qwen3-30b-a3b-instruct | `Qwen/Qwen3-30B-A3B-Instruct-2507` | Apache-2.0 | 30.53B | 순수 지시판(생각 없음) |

- 방향: 행마다 repo·revision·**생각 모드(끔)·끔 방식**·디코딩을 config 등록부에 적고, 행렬은 「생각 끔 + 탐욕」 한 조건으로 주 표를 만든다(사람 결정 [1]·[2]). base 행(Gemma 4 12B Base 등)은 render-1·고정 5-shot 우도로, 지시 행은 render-2(채팅 틀)·0-shot 과 few-shot 둘 다(config `bench.fewshot.instruct_zero_shot_too`).
- **제작사 카드 점수를 옮기지 않는다**(Lessons ㉡, HRET 10%p ㉡). 예: A.X 4.0 Light 카드의 KMMLU 78.3 은 「chat CoT」 등 다른 조건(㉠ 카드 YAML) — 우리 표에 쓰지 않음.

### 3.3 닫힌 책 vs 퓨샷

- base 행: 퓨샷이 주(OLMES·KMMLU 관행), 영점은 형식 실패로 낮게 나옴(KBL 의 생성 채점 하락과 같은 현상).
- 지시 행: 영점(채팅 틀)이 주, 퓨샷은 여러 턴 렌더로 보조.
- 기준점 표는 easy·main·dev-tune 만(계획 그대로 — gate 분할은 보지 않음).

---

## 4. 후보 base 모델 선별(screen)

### 4.1 선례

| 선례 | 무엇을 쟀나 | 우리에게 |
|---|---|---|
| DataDecide (Magnusson et al., ICML 2025, [arXiv 2504.11393](https://arxiv.org/abs/2504.11393)) | 25개 말뭉치 × 최대 1B × 3시드. 작은 단일 규모 순위가 1B 승자를 약 80% 맞힘, 스케일링 법칙 8종은 이를 넘지 못함, 중간 체크포인트도 같은 계산량 최종 체크포인트만큼 좋음, 연속 우도 지표가 예측력을 크게 올림 | 「데이터」를 고르는 문제지 「출발 모델」을 고르는 문제는 아님 — 직접 근거가 아니라 **지표 선택(연속 지표)** 의 근거 |
| Signal and Noise (2025) | §2.6 | 후보 간 비교에서 신호가 큰 과제를 골라 씀 |
| Zeng et al., *Can Pre-training Indicators Reliably Predict Fine-tuning Outcomes?* ([arXiv 2504.12491](https://arxiv.org/abs/2504.12491), 2025, 학회 미표시) | 1B 50개 변형(사전학습 설정만 다름) → SFT 뒤 어느 쪽이 나은지 쌍 예측. **같은 크기에서 PPL 은 오해를 부르는 지표**, 제안 대리 지표가 오류율 50% 이상 감소 | 후보 선별에 **BPB/PPL 하나만 쓰면 안 된다** — 과제 점수와 함께 |
| Compression Represents Intelligence Linearly (COLM 2024) | §2.4 — 31모델에서 BPC 와 벤치 평균 거의 선형 | 토크나이저가 다른 후보끼리 도메인 원문 BPB 로 비교할 근거(보조) |
| Swallow(도쿄과기대) | Llama 2·Mistral·Llama 3·Gemma 2 등 여러 출발 모델에 일본어 CPT, 출발 모델 선택은 공개 성능 기준. 2025-06 비교에서 Qwen3-8B-Base 가 일본어 평균 상위(0.551) | 「강한 출발 모델이 CPT 뒤에도 대체로 강하다」는 실무 근거 [㉢ 팀 블로그 요약 — 체계적 검증 아님] |
| Investigating Continual Pretraining ([arXiv 2402.17400](https://arxiv.org/abs/2402.17400)) | 1.5B 이하에서 작은 모델일수록 CPT 의 학습·망각이 모두 큼 | 4B 후보는 망각 감시를 더 촘촘히 [㉢] |
| 도메인 CPT 이득 크기(Meditron +2.5, Jeong 12.1%) | §3.1 | **출발 모델 간 차이 > CPT 이득**인 경우가 흔함[추정] → 정적 평가 선별이 합리적 |

**출발 모델을 고르는 체계적 연구는 찾지 못했다.** 실무 관행은 공개 벤치 점수로 고르는 것이고(Swallow·Sailor), 근거는 위의 간접 증거뿐이다. 「짧은 CPT 탐침으로 후보마다 학습 반응을 재서 고르는」 선례도 찾지 못했다 — **선행 연구 없음.**

### 4.2 9B 이하 후보 현황(㉠ HF API·카드·LICENSE, 2026-11-06)

| 후보 | 계열 | base·지시 짝 | 라이선스 | 매개변수 | 구조·맥락 | 주의 |
|---|---|---|---|---|---|---|
| Qwen3.5-9B-Base / -4B-Base | qwen | 9B·4B 지시판 있음 | Apache-2.0 | 9.65B(시각 포함)·4.66B | 이미지-텍스트, 선형+전체 주의 혼합, MTP 층, 최대 위치 262,144 | 텍스트 몸통 추출·도구 지원 확인 필요. 공개 2026-02 |
| Qwen3-8B-Base / -4B-Base / -1.7B-Base | qwen | 혼합형 지시판 | Apache-2.0 | 8.19 / 4.02 / 1.72B | `Qwen3ForCausalLM`(지금 ckpt 가 받는 구조) | 도구 바로 사용 가능 |
| **Kanana-1.5-8B-base** | kakao(Llama 구조) | `kanana-1.5-8b-instruct-2505`(Apache-2.0) | **Apache-2.0** | 8.03B | `LlamaForCausalLM`, 어휘 128,256, 맥락 32K(YaRN 128K) | 처음부터 학습했는지 [미확인]. 1.5 이후 판(Kanana-2)은 자체 라이선스 |
| **Tri-7B-Base** | trillion | `Tri-7B`(Apache-2.0) | **Apache-2.0** | 7.53B | 한·영·일 사전학습, **맥락 4,096** | 중간 체크포인트 공개(별도 repo). 긴맥락 축이 약함 |
| Gemma 4 E4B / E2B | gemma | `-it` 있음 | **Apache-2.0** | 8.00 / 5.12B(다중모달 포함, 「유효 4B/2B」) | any-to-any, 층별 임베딩 입력(차원 256), 슬라이딩 창 512 | 2026-11-03 수정(14일 규칙), 전체 학습 메모리 [미확인] |
| Ministral 3 8B Base(2512) | mistral | 지시·추론판 있음 | Apache-2.0 | 8.92B(시각 포함) | 시각 탑 + 언어 모델 | 한국어 능력 [미확인] |
| Olmo 3 7B | allenai | 지시판 있음 | Apache-2.0 | 7.30B | 학습 데이터 공개 | 학습 데이터를 알 수 있어 오염 대조에 유리 [추정], 한국어 약함 [추정] |
| A.X 4.0 Light | skt | 지시판만 | Apache-2.0 | 7.26B | **Qwen2.5 기반**(㉠ 카드) | 「다른 계열」 아님, base 없음 |
| A.X 3.1 Light | skt | 지시판만(처음부터 1.65T 토큰 ㉠ 카드) | Apache-2.0 | 7.26B | — | base 미공개 → 학습 후보로 부적합 |
| Midm 2.0 Mini | kt | 지시판만 | MIT | 2.31B | — | base 미공개 |
| EXAONE 4.0 1.2B / 3.5 7.8B | lg | 지시판 | **연구·교육 한정**(㉠ LICENSE 3.1) | 1.28 / 7.82B | — | 기준점 평가는 연구 목적이라 가능, 학습 후보·배포 부적합 |
| HyperCLOVA X SEED(0.5·1.5B·Omni 8B) | naver | 지시판 | 자체(사용 정책 동봉, 월 사용자 1천만 초과 시 별도 ㉠) | — | Omni 8B 는 다중모달 10.7B | 1.5B 는 게이트(auto) |
| Kanana-2 3B / 1.3B base | kakao | 지시판 | 자체(Kanana Open — 「Powered by Kanana」 표기, 일부 상업 행위 별도 허가 ㉠) | 3.18 / 1.29B | — | Apache 호환 아님 |
| Llama 3.1 8B | meta | 지시판 | Llama 3.1 약관(게이트 manual) | 8.03B | — | Apache 호환 아님, 한국어 약함 [추정] |

- 9B 넘는 한국어 공개 모델(EXAONE 4.5 33B, Kanana-2 30B-A3B, A.X K1·K2, Solar Open, K-EXAONE)은 학습 후보가 아니고, 기준점 행렬에 넣을지도 이번 범위 밖이다.
- **공급망**: 판본은 위 표 조회 시점의 `sha` 를 반입 때 다시 확인한다. 2026-10-23 이후 수정된 repo(Gemma 4 전부, Kanana-2 일부)는 14일 규칙에 걸린다.

### 4.3 선별 기준 제안(설계 방향)

1. **관문(통과/탈락)**: ① 라이선스가 Apache-2.0 호환(학습 후보) ② base 와 같은 계열 공식 지시판 공개(A0 기준점 자리) ③ **도구 왕복**: ckpt import → eval 순전파 → 저장 → 다시 적재가 텍스트 몸통으로 됨(§0 ⑧) ④ 첫 GPU 창 실측으로 A100 ×2 전체 학습 가능(config `compute.first_window_measure` — 이미 계획) ⑤ 「9B 이하」(세는 법은 사람 결정 [3]).
2. **점수(순위)**: main 과제 우도 정확도(base 는 고정 5-shot) + **정답 BPB**(연속 지표, §0 ①) + 도메인 원문 BPB(정제 결과의 보존 표본 — 학습에 쓸 원문이므로 「배울 여지」의 거친 대리 [추정]) + 일반 망각 여유(KMMLU-Redux 등 기준점 점수). 순위는 묶음 단위 부트스트랩으로 「상위 2~3」의 안정성(상위 집합에 드는 비율)을 함께 보고.
3. **보조 정보(점수에 안 넣고 보고)**: 한국어 법률 원문 fertility(토큰/바이트 — CPT 토큰 예산 환산), 공개 지식 컷오프(시점 분리용, 계획 「모델별 공개 컷오프 등록」), 맥락 길이.
4. 짧은 CPT 탐침은 넣지 않는 것을 추천(사람 결정 [4]).

### 4.4 「9B 이하」 세는 법(㉠ 실측)

`Qwen3.5-9B-Base` safetensors 머리글 합: 임베딩 1.017B · 언어 몸통 6.920B · 출력층 1.017B(묶이지 않음) · MTP 0.243B · 시각 0.456B = **9.653B**. 텍스트로 학습할 부분(임베딩 + 몸통 + 출력층) = **8.954B**. 사람 결정 [3].

---

## 5. 한국 법률·경찰 도메인 평가 벤치 현황

| 벤치 | 무엇·규모 | 채점 | 라이선스·상태 | 우리 쓰임 |
|---|---|---|---|---|
| KBL (2024) | 지식 7과제 510 · 추론 4과제 288 · 변호사시험(논문 2,510, 반입본 2,658) | 영점, 오픈 모델 우도 ㉡ | CC BY-NC 4.0, 반입됨(저장소 intake) | 외부 핵심 5종 |
| KCL (EACL 2026, [arXiv 2512.24572](https://arxiv.org/abs/2512.24572)) | 2024·2025 변호사시험 기반. 다지선다 283(근거 판례 제공) · 서술형 169(루브릭) | 다지선다 = 정답 일치, **서술형 = LLM 판정** ㉡ | CC BY-NC 4.0(기출 KOGL 1유형), 반입됨 | **다지선다만**(§0 ④) |
| KMMLU 법 과목·KMMLU-Pro 법률 4종 | Pro 696문항이 법률 자격(저장소 10-24 문서) | 원판 5-shot 우도·Pro 영점 CoT | CC BY-NC-ND(Pro) | 도메인 전이 보고(이미 결정) |
| CALRK-Bench ([arXiv 2603.26332](https://arxiv.org/abs/2603.26332), 2026-03) | 법규범의 시간적 효력 판단·판단에 필요한 법 정보 충분성·판단이 바뀐 이유 — 판례·법률상담 기록 기반, 전문가 검증 | 초록에 없음 | 코드 GitHub, **데이터 라이선스 미표기** ㉡ | 반입 대상 아님(라이선스 없음 — 기존 선례). 「법령 시점」 tier 의 선행 연구로 인용만 |
| TriBench-Ko ([arXiv 2605.03792](https://arxiv.org/abs/2605.03792), 2026-05) | 판례 요약·판례 검색·쟁점 추출·증거 분석에서 부정확·편향·비일관(프롬프트 민감도·비결정성)·월권 위험 | 초록에 없음 | arXiv 페이지 CC BY-SA 4.0(논문), 데이터 GitHub [미확인] | 「비일관성(프롬프트 민감도)」 측정의 선례로 인용. 반입은 라이선스·채점 방식 확인 뒤(LLM 판정이면 기각) |
| PAS (AAAI 2026) | 경찰 공문서 8,000+ 기반 경찰 행동 시나리오 | — | 라이선스 없음 → 이미 삭제(저장소 결정) | — |
| 한국 시험 리더보드(HF 게시물, openfree) | 공무원·자격 22종, 경찰간부후보 시험 포함 | 100점 환산 | [미확인 — 검색 요약만] | **경찰시험 문항이 공개 HF 에 돌고 있을 가능성 → 조사 A(오염)에 넘김** |

- **한국 경찰 채용·승진 시험 기출을 평가셋으로 쓴 논문은 이번에도 찾지 못했다.** 따라서 「경찰시험 기출 기준점 표」는 기여가 될 수 있으나, 위 리더보드가 이미 경찰간부후보 시험을 다룬다면 「처음」이라는 말은 피한다(§8).

---

## 6. 채택하지 않은 것

- **LLM 추출기(xFinder 등)·LLM 판정(KCL 서술형 루브릭·HRET 의 LLM 판정)**: 실행 때 에이전트·로컬 LLM 판정 없음 원칙. 규칙 추출 + 기권률 + 표본 확인으로 대신(§0 ⑤).
- **NLI 기반 인용 판정(ALCE)**: 같은 이유. 규칙 튜플 일치로 대신(§2.3).
- **LongPPL 원법(외부 모델로 핵심 토큰 고르기)**: 실행 때 다른 모델 의존. 짧은/긴 앞맥락 차이로 대신(§2.4).
- **RULER·바늘 찾기 합성 과제**: 하류 예측력 약함(HELMET ㉢), 우리 질문(도메인 CPT 의 긴맥락 망각)에 직접 답하지 않음.
- **외부 하네스(lm-eval·lighteval·OpenCompass·Inspect)를 실행 경로에 넣기**: 계보·권리·봉인 장부와 「단계마다 독립 도구」 원칙. 개발 시점 대조용으로만(§1.3 ⑥).
- **lm-eval 응답 캐시식 재개**: 결정성 장부와 겹치고 캐시 무효화 규칙이 하나 더 생김. 결과 줄 단위 재개로 충분.
- **PriDe 사후 보정**: 저장소 10-16 문서 결정 그대로(측정을 바꿈).
- **tinyBenchmarks 식 IRT 축소셋으로 후보 선별**: 평균 오차 약 2%(㉢)는 후보 간 차이보다 클 수 있고 한국어 법률 IRT 보정 데이터가 없다. 우리 main 은 크지 않아 전부 돌려도 된다[추정].
- **HRET 의 한국어 아닌 출력 벌점을 점수에 반영**: 판정 규칙이 바뀜. 비율 보고만.
- **기준점에 제작사 권장 표집을 주 조건으로**: 모델마다 디코딩이 달라져 비교가 흔들림. 민감도로만(사람 결정 [2]).
- **EXAONE·Kanana-2·HyperCLOVA X SEED·Llama 를 학습 후보로**: 라이선스가 Apache-2.0 호환이 아님(§4.2). 기준점 평가(연구 목적, 배포 없음)는 각 약관 범위에서 가능하나 넣을지는 사람이 정함 — 이번에 새 결정으로 올리지 않음.

---

## 7. 사람이 정할 것

```
── 사람이 정할 것 [1] ──
  변수      : 기준점 표에서 지시 모델의 「생각(추론) 모드」를 어떻게 둘지
  지금 값   : config base_model.thinking_mode = off(추천값, 「추론 모드 정책」 열린 결정에서 확정 예정) — 기준점 행렬에 적용한다는 규칙은 없음
  후보      : ① 모두 끔 — 한 조건, 생성이 짧아 시간 적게, 우리 모델(생각 없이 답하게 학습)과 같은 조건
              ② 끔(주) + 생각이 기본인 모델 한두 개만 켬(참고 행) — 「생각하면 얼마나 오르나」를 보이나 생각 구간 제거·추출 규칙이 늘고 시간 수 배
              ③ 제작사 기본값 — Qwen3.5 는 켬, 다른 모델은 끔이 되어 비교 조건이 섞임
  선행 연구 : 저장소 안 open.md 「추론 모드 정책」 / 저장소 밖 KMMLU-Redux/Pro(2507.08924 — 켬·끔 행을 따로 보고 ㉡), Qwen3.5 카드(생각 기본 켬 ㉡)
  영향      : 기준점 표의 조건 수·평가 시간, 추출 규칙 범위, 최종 보고의 참고 비교 문장
  추천      : ① — 판정과 주 비교가 모두 생각 없는 조건이므로 기준점도 같은 조건이어야 비교가 성립함
  되돌리기  : 예 — 나중에 켬 행을 더 재면 됨(기존 행은 그대로)
```

```
── 사람이 정할 것 [2] ──
  변수      : 기준점·평가의 생성형 채점에서 디코딩을 무엇으로 고정할지
  지금 값   : config eval.generation_seeds = 3(생성형 3시드) — 탐욕/표집은 정해지지 않음
  후보      : ① 탐욕 1회(주) — 모델 간 같은 조건, 결정적, 시간 최소
              ② 탐욕 1회(주) + 제작사 권장 표집 3시드(민감도, main 의 공개 벤치만) — 권장 조건 차이를 보이나 시간 약 4배
              ③ 제작사 권장 표집 3시드(주) — 제작사 보고와 가깝지만 모델마다 조건이 달라짐
  선행 연구 : 저장소 안 없음 / 저장소 밖 KMMLU-Redux/Pro(비추론 모델 탐욕 ㉡), Qwen3.5 카드(비생각 권장 온도 0.7·presence_penalty 1.5 ㉡), Lessons from the Trenches(생성 설정 명시 ㉡)
  영향      : 생성형 과제(기출의 생성 파싱 형식·과잉 거절 생성형) 점수의 분산과 평가 시간, 3시드 설정값의 뜻
  추천      : ① — 판정 비교는 같은 조건이 핵심이고, 3시드 설정은 표집이 필요한 과제(과잉 거절 생성형 등)에만 쓰는 것으로 뜻을 좁힘
  되돌리기  : 예 — 사전 등록 전까지는 바꿀 수 있음(등록 뒤에는 고정)
```

```
── 사람이 정할 것 [3] ──
  변수      : 학습 후보 자격 「9B 이하」를 어떤 매개변수로 셀지
  지금 값   : 규칙 없음(config 등록부 params_b 는 이름에서 읽은 값)
  후보      : ① 체크포인트 전체(시각·음성·보조 층 포함) — Qwen3.5-9B-Base 9.65B 로 탈락
              ② 텍스트로 학습하는 부분(임베딩 + 몸통 + 출력층, 시각·음성·다중 토큰 예측 층 제외) — Qwen3.5-9B-Base 8.95B 로 통과
              ③ 매개변수 수 대신 「첫 GPU 창 실측으로 A100 ×2 전체 학습이 되면 자격」 — 숫자 기준 없음
  선행 연구 : 저장소 밖 없음 — 우리가 처음 정하는 값. 실측은 이 문서 §4.4(㉠ 머리글 합)
  영향      : 주 후보 Qwen3.5-9B-Base 의 자격, 다중모달 후보(Gemma 4 E4B·Ministral 3 8B)의 자격
  추천      : ② — 학습하는 것은 텍스트 몸통이고 기준의 원래 이유(이 서버에서 전체 학습 가능)와 맞음. ③ 의 실측은 관문으로 따로 남김
  되돌리기  : 예 — 규칙 문장 변경
```

```
── 사람이 정할 것 [4] ──
  변수      : 후보 선별에서 상위 2~3 을 무엇으로 고를지
  지금 값   : 계획 「easy·main 평가 → 상위 2~3」(기준 미정)
  후보      : ① main 정확도만 — 단순하나 작은 차이에 흔들리고 학습 가능성·라이선스를 못 봄
              ② 관문(라이선스·지시판 짝·도구 왕복·첫 GPU 창 실측) + 점수(main 우도 정확도 + 정답 BPB + 도메인 원문 BPB + 일반 능력 여유) + 순위 안정성 보고
              ③ ② + 후보마다 짧은 CPT 탐침(수억 토큰)으로 학습 반응 측정 — 선례 없음, GPU 수일, 혼합 단계 전이라 탐침 데이터가 임시
  선행 연구 : 저장소 안 2026-10-14_stop-rule.md(DataDecide·Signal and Noise 인용) / 저장소 밖 DataDecide(작은 규모 순위 약 80% ㉡), Signal and Noise(연속 지표 ㉡), 2504.12491(PPL 단독은 오해 ㉡), Meditron·Jeong(CPT 이득 < 출발 모델 차이인 경우가 흔함 ㉢·㉡)
  영향      : 주 모델 결정(가장 큰 갈림길), 첫 GPU 창 일정, P3 길이
  추천      : ② — 출발 모델 간 차이가 CPT 이득보다 큰 경우가 흔해 정적 평가로 충분하고, 학습 불가·라이선스 탈락을 먼저 거를 수 있음
  되돌리기  : 부분 — 선별 결과로 주 모델을 정한 뒤에는 되돌리기 비쌈(선별 자체는 다시 돌릴 수 있음)
```

```
── 사람이 정할 것 [5] ──
  변수      : 「문항 SNR」(기준점 모델 간 점수 퍼짐 ÷ 문항 표집 오차)을 어디에 쓸지
  지금 값   : 계획에 「SNR」만 적혀 있고 정의·쓰임 없음
  후보      : ① 보고만 — 외부 벤치·하위 과목별 SNR 표를 남기고 판정 묶음은 그대로
              ② 사전 등록 전 한 번, SNR 이 낮은 외부 벤치(하위 과목)를 망각 판정 묶음에서 빼고 보고로 돌림
              ③ 판정용 과제의 문항까지 SNR 로 골라 줄임 — 조사 A 의 문항 수·검출력 설계와 충돌
  선행 연구 : 저장소 밖 Signal and Noise(하위 과제 선별로 판정 정확도 +2.6%, 낮은 SNR = 라벨 오류 과목 표지 ㉡) — 단 그 SNR 은 체크포인트 잡음 기준이라 우리 「문항 SNR」과 정의가 다름(선행 연구 없음 — 우리가 처음 정하는 정의)
  영향      : 망각 안전장치 묶음의 구성, 사전 등록 문서의 내용
  추천      : ① — 정의가 선행 연구와 달라 판정 구성 변경의 근거로 쓰기엔 이르고, 표만 있어도 표본 감사 우선순위에 쓸 수 있음
  되돌리기  : 예 — ② 로 넘어가는 것은 사전 등록 전까지 가능
```

```
── 사람이 정할 것 [6] ──
  변수      : 외부 벤치 KCL 중 서술형(169문항, LLM 루브릭 판정)을 어떻게 둘지
  지금 값   : 외부 벤치 목록에 「KCL」 한 줄(형식 구분 없음), 계획 「KCL 은 제공 판례 조건으로」
  후보      : ① 다지선다 283 만 쓰고 서술형은 보관만 — 규칙 채점 원칙과 맞음
              ② 서술형도 규칙(루브릭 핵심어·조문 번호 포함 여부)으로 채점 — 루브릭이 서술 판단이라 규칙화 정확도 미검증
              ③ 서술형은 사람이 표본 채점 — 사람 시간 예산(약 3인일) 밖
  선행 연구 : 저장소 안 docs/data/corpus-intake-2026-10-23_eval.md(KCL 452 = 283 + 169) / 저장소 밖 KCL 초록(서술형 = 루브릭 LLM 판정 ㉡)
  영향      : 외부 핵심 5종 중 KCL 의 문항 수(283 — 신뢰구간이 넓음), 「근거 제공 조건」 외부 비교의 범위
  추천      : ① — 채점은 전부 규칙이라는 원칙을 지키는 유일한 안
  되돌리기  : 예 — 서술형은 보관돼 있어 나중에 규칙이 생기면 추가
```

- 등록은 조율자가 `docs/decisions/open.md` 의 Q2 로(이 문서는 제안만). 관련 열린 결정: 「베이스 후보 재조사 범위」(Q2-007 — §4.2 표가 근거), 「추론 모드 정책」(Q2-004 — [1] 과 겹침: [1] 은 평가 조건, Q2-004 는 학습 데이터).
- 사람 결정 아닌 설계 범위 안의 것(조율자·eval 계약 담당 몫): 채팅 틀 렌더(§1.3 ③), 추출 규칙·기권률(§1.3 ④), 보정·위험–적용률 정의(§2.1·2.2), 인용 튜플 정규화(§2.3), 긴맥락 이득 지표(§2.4), 교차 구현 대조(§1.3 ⑥), 기준점 행 repo·revision 고정(§3.2 — 판본 값은 사람이 확인하는 기존 규칙대로).

---

## 8. 논문 관련 연구 절 — 비교 포인트와 피해야 할 신규성 주장

**비교 포인트(평가·기준점 절)**
- 평가 재현성: Lessons from the Trenches · OLMES · HRET(한국어 프로토콜 차 10%p) — 우리는 프롬프트·채팅 틀·추출 규칙·few-shot id 를 문항 단위로 남기고, 결과를 문항 원천의 권리·봉인 접근 장부와 계보로 묶는다(다른 점).
- MCQ 형식·위치 편향: OLMES(CF/MCF) · CircularEval/MMBench · PriDe · 「My Answer is C」 · KBL(오픈 모델 우도 채점) — 우리는 순환 평균 + 문자 우도/생성 파싱을 비교마다 사전 등록.
- 지표: Signal and Noise·DataDecide(BPB·SNR) · HELM(보정·선택적 분류) · ALCE(인용) · LawBench(조문 번호 F1·기권률) · LongPPL(긴맥락 PPL 한계).
- 기준점: Meditron·BioMistral·SaulLM·Jeong(같은 출발 모델·공식 지시판·공정 프롬프트) · KBL·KMMLU-Redux/Pro(한국어 모델·생각 모드 분리).
- 망각: Spurious Forgetting(형식 정렬 vs 지식) · KMMLU-Redux/Pro.
- 한국 법률 평가: KBL · KCL · CALRK-Bench(법 시점) · TriBench-Ko(사법 업무 위험).

**피해야 할 신규성 주장**
- 「보기 순환 평가」, 「고정 큐레이션 few-shot」, 「문항 단위 기록·재실행」, 「BPB 지표」, 「SNR 로 벤치 고르기」, 「위험–적용률·보정 보고」, 「조문 번호 F1」 — 모두 선례가 있다(위 목록).
- 「한국어 평가 프로토콜 표준화」 — HRET 가 먼저 주장했다.
- 「한국 경찰시험으로 LLM 을 처음 평가」 — 경찰간부후보 시험을 포함한 공개 리더보드가 있다는 검색 결과가 있다([미확인]). 쓰려면 그 리더보드의 문항·채점을 확인한 뒤 「사전 등록·봉인·오염 통제를 갖춘 첫 …」처럼 범위를 좁혀 말한다.
- 「긴맥락 이득 BPB 차이 지표」를 새 방법으로 내세우기 — LongPPL 의 단순화이므로 「LongPPL 을 외부 모델 없이 쓰려고 단순화했다」고만 적는다.
- 「출발 모델 선별이 최적」 — 체계적 선례도 우리 검증도 없다. 「정적 평가 + 관문으로 골랐다」는 절차 서술만.

**주장할 수 있는 것(평가 쪽)**: 규칙 채점만으로 짠 한국어 경찰·법률 평가 묶음(조문 인용 정규화·기권률 포함)과, 그 결과를 원천 권리·봉인 접근 장부와 함께 남기는 평가 기록 방식(공개 범위는 권리 확인 뒤).

---

## 9. URL 목록 (조회 2026-11-06)

평가 하네스·재현성
- https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/interface.md (lm-eval CLI)
- https://lm-evaluation-harness.readthedocs.io/running_evals/chat_templates/ (채팅 틀·구분자)
- https://arxiv.org/abs/2405.14782 · https://arxiv.org/html/2405.14782v3 (Lessons from the Trenches)
- https://arxiv.org/abs/2406.08446 · https://github.com/allenai/olmes (OLMES)
- https://github.com/huggingface/lighteval (lighteval)
- https://inspect.aisi.org.uk/reference/inspect_eval-retry.html · https://inspect.aisi.org.uk/eval-sets.html (Inspect)
- https://doc.opencompass.org.cn/advanced_guides/circular_eval.html (OpenCompass 순환 평가)
- https://arxiv.org/abs/2307.06281 (MMBench CircularEval)
- https://arxiv.org/abs/2211.09110 (HELM)
- https://arxiv.org/abs/2503.22968 (HRET)
- https://arxiv.org/abs/2405.11874 · https://mlanthology.org/iclr/2025/yu2025iclr-xfinder (xFinder)
- https://github.com/open-compass/LawBench · https://aclanthology.org/2024.emnlp-main.452/ (LawBench)

지표
- https://arxiv.org/abs/2508.13144 · https://arxiv.org/html/2508.13144v1 (Signal and Noise)
- https://arxiv.org/abs/2504.11393 · https://proceedings.mlr.press/v267/magnusson25a.html (DataDecide)
- https://arxiv.org/abs/2404.09937 (Compression Represents Intelligence Linearly)
- https://arxiv.org/abs/2410.23771 · https://iclr.cc/virtual/2025/poster/28884 (LongPPL)
- https://arxiv.org/abs/2410.02694 (HELMET)
- https://github.com/NVIDIA/RULER (RULER — Apache-2.0)
- https://arxiv.org/abs/2305.14627 (ALCE)
- https://arxiv.org/abs/2401.01301 (Large Legal Fictions)
- https://arxiv.org/abs/2407.18418 (기권 서베이)
- https://arxiv.org/abs/2606.03437 · https://arxiv.org/abs/2407.14614 · https://arxiv.org/abs/2609.26489 (보정 — 검색 요약 수준)
- https://arxiv.org/abs/2501.13453 · https://iclr.cc/virtual/2025/poster/29593 (Spurious Forgetting)
- https://arxiv.org/abs/2402.14992 (tinyBenchmarks)

기준점·도메인 CPT
- https://arxiv.org/abs/2403.03883 (SaulLM-7B)
- https://arxiv.org/abs/2311.16079 (Meditron)
- https://arxiv.org/abs/2402.10373 (BioMistral)
- https://arxiv.org/abs/2411.04118 (Jeong 의료 재검증)
- https://arxiv.org/abs/2504.12491 (사전학습 지표로 미세조정 결과 예측)
- https://arxiv.org/abs/2402.17400 (Investigating Continual Pretraining)
- https://arxiv.org/abs/2404.03608 (Sailor)
- https://swallow-llm.github.io/llama3.1-swallow.en.html (Swallow — 팀 페이지)
- https://arxiv.org/abs/2505.09388 (Qwen3 기술 보고서)
- https://arxiv.org/abs/2604.25297 (LegalMidm — 초록만)

한국 법률·경찰 벤치
- https://arxiv.org/abs/2410.08731 · https://arxiv.org/html/2410.08731v1 (KBL)
- https://arxiv.org/abs/2512.24572 (KCL)
- https://arxiv.org/abs/2507.08924 · https://arxiv.org/html/2507.08924 (KMMLU-Redux/Pro)
- https://arxiv.org/abs/2402.11548 (KMMLU)
- https://arxiv.org/abs/2603.26332 (CALRK-Bench)
- https://arxiv.org/abs/2605.03792 (TriBench-Ko)
- https://arxiv.org/abs/2601.03553 (PAS)
- https://huggingface.co/posts/openfree/682363513025265 (한국 시험 리더보드 — 미확인)

모델 카드·라이선스(㉠ HF API `https://huggingface.co/api/models/<repo>` 와 각 repo 의 README·LICENSE·config.json·safetensors 머리글)
- Qwen: Qwen3.5-9B-Base·4B-Base·9B·4B, Qwen3-8B-Base·4B-Base·1.7B-Base·8B·14B·4B-Instruct-2507·30B-A3B-Instruct-2507
- Google: gemma-4-E4B·E2B·12B·12B-it(커밋 기록 `api/models/google/gemma-4-12B/commits/main`), gemma-3-4b-pt
- Kakao: kanana-1.5-8b-base·instruct-2505, kanana-2-3b-base·1.3b-base(LICENSE)
- Trillion Labs: Tri-7B-Base·Tri-7B·Trida-7B
- SKT: A.X-4.0-Light·A.X-3.1-Light · KT: Midm-2.0-Mini-Instruct·Base-Instruct
- LG: EXAONE-4.0-1.2B(LICENSE)·EXAONE-3.5-7.8B-Instruct · NAVER: HyperCLOVAX-SEED-Omni-8B(LICENSE)·Text-Instruct-1.5B
- Mistral: Ministral-3-8B-Base-2512·Instruct-2512 · AI2: Olmo-3-1025-7B·Olmo-3-7B-Instruct · Meta: Llama-3.1-8B
- GitHub 라이선스(`api.github.com/repos/<repo>`): lm-evaluation-harness(MIT)·olmes(Apache-2.0)·lighteval(MIT)·inspect_ai(MIT)·opencompass(Apache-2.0)·helm(Apache-2.0)·haerae-evaluation-toolkit(Apache-2.0)·LongPPL(Apache-2.0)·RULER(Apache-2.0)·LawBench(Apache-2.0)·lbox-kr/kcl(NOASSERTION — 데이터는 HF 쪽 CC BY-NC 4.0)·lbox-kr/kbl(표기 없음 — 데이터는 HF 쪽 CC BY-NC 4.0)
