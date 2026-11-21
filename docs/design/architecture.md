# police-model v2 설계 — 독립 도구의 연계 (v2.7, 2026-10-23 · 2026-10-24 정리)

> **2026-10-24 플랫폼 목표(판 번호 그대로)**: 사람 결정 D2-0221 — 목표는 **치안 분야 특화 언어모델 개발을 지원하는 플랫폼**입니다. CPT → SFT → RL 의 흐름을 강제하지 않고, 단계를 필요에 따라 독립적으로 골라 잇습니다(§5.0). 같은 날 사람 결정 D2-0222 — 단계별 입출력 꼴을 최대한 통일합니다(§6.9). Q2-123 은 D2-0225 로 닫혔고, H4 회차 D2-0244 가 흐름 파일·타입 관계 선언을 옮겼습니다(코드 구현은 spine.md §5.19·ckpt.md §11). 연구 계획(같은 SFT 아래 CPT 효과)은 이 플랫폼 위의 **연구 흐름** 하나이고, 이 문서의 B0·B1·중단 규칙·pilot 문구는 그 흐름의 것입니다.

> **2026-11-10 사람 결정 D2-0420**: **학습 중단 규칙(판정 G1·G2·N1·GO, 판정 시험 `gate_once`, 작동특성·오경보율 표, 판정 기본 행동)을 이 과제에서 뺐습니다.** 사전학습 효과는 판정이 아니라 **결과 보고**(같은 SFT 의 CPT 있음/없음 차이를 최종 보존 묶음·main 에서 효과 크기·신뢰구간으로)이고, **분석 계획(주 지표·비교·통계 방법·보고 표)은 학습 단계 시작 직전**(늦어도 P7.5 pilot 시작 전 — B0·B1 을 처음 비교하기 전, 곧 학습한 모델의 평가 결과를 처음 보기 전)에 기준점 결과를 근거로 문서로 고정합니다. 2022~2025 기출 1,000(옛 gate 분)은 「최종 평가 보조 묶음 후보」(확정 아님 — 봉인 유지)입니다. 이 문서의 「중단 규칙·판정 시험·판정·`gate_once`」 서술은 **옛 결정(역사 기록)** 이며 줄마다 표시를 달았습니다(구조·tier 어휘·봉인 장부는 그대로 — `gate_once` 는 「쓰지 않음, 최종 보조 후보 봉인으로 재해석 추천」(→ D2-0428: 이름 `final_aux` 로 확정), 이름 정리는 확정 뒤 계약 회차). 정본 문안: 계획 P3·P6·P7.5·P12 표, `docs/tools/pbench.md` §18.12. **[D2-0428(2026-11-11)]** 봉인 tier 이름 `gate_once` → **`final_aux`**(최종 보조 묶음: 학습을 모두 마친 뒤 최종 평가 때 `final_heldout` 과 함께 한 번만 여는 봉인 보조 묶음 — 열기 정본 `docs/tools/spine.md` §5.7, 묶음·보고 규칙 `docs/tools/pbench.md` §18.13). 아래 현행 어휘(tier 목록·장부·단계 선언)는 새 이름으로 고쳤고, 판정 시험 서술에 남은 `gate_once` 는 옛 결정의 역사 기록입니다.

> **2026-10-24 CPT 레시피(판 번호 그대로)**: 사람 결정 D2-0210·D2-0211 — 우리 CPT = 원문 + 재서술(모델 생성) + QA(규칙 파생 유형(시작 세트 D2-0213) + 정답 감사 통과 생성 QA), QA 는 학습 전 구간에서 원문·재서술이 나올 때마다 바로 뒤에 붙이고 학습률 감쇠 구간에서 더 붙임(D2-0212). 판정·최종 보고 모두 이 레시피(옛 「핵심 비교는 생성 글 없음」 D2-0162 ② 를 대체). 원문만 CPT(B1p)는 대리 모델 절제로, 「+생성」 갈래는 B1 에 흡수, 생성(synth)이 본 CPT 파일럿의 선행 단계(§3 synth·mix 행, §9, §10 pilot 행).

> **2026-10-24 정리(판 번호 그대로)**: 사람 결정 D2-0204(RAG 를 뺌)·D2-0205·D2-0207 — 정답 근거 제공 진단은 근거가 원천에 있는 과제만(§0·§10), 공식 Instruct 비교는 판정·최종 보고 모두 참고로만(§5.2), 시연 = 벤치 성능 비교·프론티어 모델은 선택 보고(§10.1), 개인정보 가림 없음(§4 prep — D2-0203·D2-0207 ⑥), GPU 전용·본 학습 장소 미정(§0·§11·§13 — D2-0171·D2-0172).
> **v2.7(2026-10-23)** 은 계획 점검·PDF 변환 사람 결정과 조율자 정리(D2-0162~0165)를 반영했습니다: 외부 GPU 없음·GPU 공유 창(§0·§1·§11·§13), 학습 후보 9B 이하·다른 계열 자리(§1), pdf2md 를 MinerU 4.0 기준으로 다시 씀(§4·§5.5·§6.7), 생성은 「+생성」 한 갈래에서만(§4·§9), 판정 규칙 D2-0128(§5.2·§10), 연구 재현·기관 운영 두 묶음 구조안(§6.6.1). (학습 후보 크기 상한 부분은 D2-0383 ① 로 대체)

> **v2.6(2026-10-16)** 은 ingest 구현 회차의 결정(D2-0058·0059)을 반영했습니다: 정체성 입력 ⊆ 캐시 키 입력·산출물 이름 문법 하나·판 번호와 은퇴(§6.3), resolved_config 고정 머리(재실행 줄은 개발용 `pmodel tool` 꼴)·본문 닫힌 키·실행 문맥 `logs/run_context.json`(§6.6·§5.3), 방언 v1 의 목록 안 블록(§6.8), ingest 의 괘선 표 원문 보존·연혁 판 등록만과 prep 의 괘선 표 정규화(§4). §6.7·§6.8 순서와 §7 표를 바로잡음. **같은 날 보충(D2-0060·0061, QA 기록)**: ingest 가 원천마다 세 번째 산출물 `qa_jsonl`(QA 기록, human — 원문 복사 없이 `doc_ref`·근거 발췌·보기의 원래 위치·원천 split·원천 문항 id)과 QA census 를 내고, prep `clean_qa_jsonl` → derive → pbench/mix 로 흐름(§4·§5.1·§6.1), `text_jsonl` 의 `metadata.doc_role`(corpus | qa_context)로 **QA 레코드 안 지문은 CPT 에 쓰지 않음**(§4 mix·§6.8), 일반 지시·대화 데이터와 AI Hub QA 의 생산자를 ingest `qa_jsonl` 로 명시하고 `training_jsonl` 은 derive 의 derived 로 일관(§6.8), QA 도 보존 ID 선고정·원천 split 은 기록만(§8 ①). 계약의 정본은 types.toml·`tools/ingest/tool.toml`(계약 판 6)·`docs/tools/ingest.md`. **같은 날 보충 2(회차 3 감사 후속, D2-0065·0067·0068·0070·0071)**: 변환기는 ingest 의 `raw_files` 만 읽고 HWP·PDF 쌍의 PDF 도 pdf2md 로 배정(§4), 선택 산출물·선택 parent·`[adapters]` 문법(§6.2), 같은 실행의 parents 를 resolved_config `parents_in_run` 으로 정체성에(규칙 판 6, §6.3·§6.6), 은퇴 = `output/_retired/` 로 이동(§6.3·§7), SFT 일반 30%·안전 3%·공개 데이터 출처 기준(§9). **보충 3(2026-10-17, 설계 원칙 9 — D2-0090)**: 소규모 모델이 만든 QA·벤치마크·다르게 쓰기를 기본으로 삼지 않음 — 1차 재료는 사람 저작 + 규칙 파생(derive)이고, 모델 생성은 자동 품질 측정(정답 보존·골든셋 감도·규칙 채점)이 되는 범위와 실제 인력(표본 감사 수백 문항) 안에서 부족한 자리만(§4 synth·§9 재서술·CaseSynth·RAFT·§10 CaseQA·§13).
> **v2.5(2026-10-15)** 는 NeMo·OLMo 소프트웨어 설계 분석([`docs/research/2026-10-15_sw-design-nemo-olmo.md`](../research/2026-10-15_sw-design-nemo-olmo.md), D2-0042~0047)을 반영했습니다: pydantic forbid 정본·제거 키 거부·`_target_` 금지(§6.6), 실행기 5개·subprocess·run 디렉터리 결정적 키(§7·§11), content_id 규칙·`contract_version`·`objects/by-key/partial`(§6.3·§11), `labels`·코드포인트 offset·`jsonl.zst` 샤드(§6.1), tokenizer_line 이식·`{% generation %}` 필수(§6.4), eval_results nel 상위호환(§6.5), 명령 7+1·개발용 `pmodel tool`(§5.3), spine 절대 상한 6,000줄(§12).
> **v2.4(2026-10-15)** 는 자체 점검([`docs/reviews/2026-10-15_self-audit.md`](../reviews/2026-10-15_self-audit.md), D2-0036~0041)을 반영했습니다: 보존 ID 2단계(v0 메타·v0.1 본문), 권리 전파 규칙(`carries_rights`), 번들 구성(rhwp 소스+vendored crates, 가중치 포함), derivation_key 정의, 철회 차단 범위 통일, `item_origin`·`model_family` 스키마, rl 에서 다턴·MCP 제거, 층 규칙 1 의 봉인 예외, spine 상한 문턱.
> **v2.3(2026-10-15)** 은 외부 검토(Gemini·GPT) 대응([`docs/reviews/2026-10-15_gemini-gpt-response.md`](../reviews/2026-10-15_gemini-gpt-response.md), D2-0030~0035)을 반영했습니다: 평가 tier 재정의(`gate_once`·`final_heldout`), 캐시 키·철회 차단, 보존 ID 선고정·split-aware prep, 행위별 권리 레지스트리, PII 확장, 문항 출처(`item_origin`), 배포 비교층, MCP 평가 전용.
> **v2.2(2026-10-15)** 는 외부 검토(Grok) 대응([`docs/reviews/2026-10-15_grok-response.md`](../reviews/2026-10-15_grok-response.md), D2-0025~0029)을 반영했습니다. **v2.1** 은 2026-10-14 설계 재검토 결과를 반영한 판입니다. 재검토는 NeMo·OLMo 재분석, 외부 솔루션 조사, 도메인 연구, 내부 감사의 다섯 갈래였고, 근거와 발견 번호(R·T·D·E·C·S·M·O)는 [`docs/research/2026-10-14_design-review.md`](../research/2026-10-14_design-review.md) 에 있습니다.
> NeMo·OLMo 의 모듈 구조 분석은 [`docs/research/2026-10-14_nemo-olmo-modularity.md`](../research/2026-10-14_nemo-olmo-modularity.md), 소프트웨어 설계 방향(제안, Q2-028~033)은 [`docs/research/2026-10-15_sw-design-nemo-olmo.md`](../research/2026-10-15_sw-design-nemo-olmo.md), 실행 계획은 [`docs/plan/rebuild-plan.md`](../plan/rebuild-plan.md), 열린 결정은 [`docs/decisions/open.md`](../decisions/open.md) 를 보십시오.
> **★ 최상위 원칙: [`docs/overview/philosophy.md`](../overview/philosophy.md)(D2-0021)** — 경찰관이 GitHub 에서 내려받아 **에이전트 없이 프로그램 실행만으로** 전 과정을 수행합니다. 에이전트가 한 일은 모두 도구로 옮기고 검증합니다.
> 확정 결정의 정본은 D2-NNN 장부(계획 문서 §10)입니다. 이 문서는 값을 갖지 않습니다. 값은 레시피(`recipes/police/`)가 갖습니다.

---

## 0. 한 장 요약

**플랫폼 — 흐름을 강제하지 않습니다**(D2-0221). 단계(수집·변환·정제·평가 묶음·생성·CPT·SFT·RL·평가·보고)는 서로 독립이고, 입력 계약(타입)만 맞으면 어떤 순서·조합으로든 잇습니다. 학습 단계는 어떤 체크포인트든(공개 기반·공개 Instruct·우리 산출물) 입력으로 받고, 평가·보고는 어느 산출물에든 붙습니다(§5.0). 아래 ④⑤ 와 §5.1 의 사슬은 **연구 흐름**(논문)의 것입니다.

1. ~~**13개 독립 도구 + 얇은 spine.** 도구는 ingest, pdf2md, hwp2md, prep, derive, synth, pbench, mix, cpt, sft, rl, ckpt, eval 입니다(D2-0006).~~ → **독립 도구 + 얇은 spine.** 도구는 ingest, pdf2md, hwp2md, prep, derive, **chunk · rephrase · qagen**, pbench, mix, cpt, sft, rl, ckpt, eval 입니다(D2-0006 의 synth 하나를 사람 결정 D2-0436 ① 로 다르게쓰기 `rephrase`·CPT 문답 생성 `qagen` 두 독립 도구로 나누고, 두 도구와 mix 가 같은 조각 정의를 쓰도록 조각 도구 `chunk` 를 둠 — D2-0438 ②, 계약 `docs/design/generation-common.md`. 판정 통계 도구 verdict 는 이 목록 밖에서 따로 셈).
   - 각 도구는 자기 패키지(`pmodel_<모듈>`), CLI, 실행 환경(이미지)을 가집니다.
   - 도구끼리는 **디스크 위의 불변 산출물 + manifest** 로만 주고받습니다.
2. **spine 은 직접 만들되 작게 유지합니다.** 구성은 「파일 형식 + append-only 사건 + 다시 만들 수 있는 색인」입니다(S1~S11).
   - 승인은 산출물의 속성이 아니라 **승격 사건 + alias** 로 표현합니다.
   - 레지스트리(SQLite)는 manifest 에서 언제든 다시 만들 수 있는 파생 색인입니다.
   - 철회(revoke)된 상류를 가진 산출물은 해석·승격·report·serve 가 기본 차단됩니다(D2-0031). STALE 은 알림만입니다.
3. **평가를 먼저 고르고, 평가를 보지 않고 결정합니다.**
   - `pbench holdout` 이 보존분과 ID 레지스트리를 가장 먼저 만듭니다.
   - 학습 쪽 데이터는 mix 만 생산하는 타입으로만 sft·rl 에 들어갑니다(K1~K3).
   - 개발 중 결정은 easy·main 평가만 봅니다. 봉인 평가는 둘로 나눕니다: **`final_aux`**(최종 보조 — 옛 이름 `gate_once`, ~~중단 규칙 판정에서 결정 번호로 1회만~~ D2-0420 으로 판정이 빠지고 D2-0428 로 학습을 모두 마친 뒤 최종 평가 때 `final_heldout` 과 함께 한 번만 여는 보조 묶음이 됨)와 **`final_heldout`**(최종 보고에서만). 둘 다 spine 이 장부에 기록하고 1회용 토큰으로 엽니다(E1, D2-0030).
   - **보존 ID 는 정제(prep)보다 먼저** 원천 메타데이터에서 고정하고, prep 은 보존 문서를 통계·대표 선택·dedup 삭제에 쓰지 않습니다(D2-0031).
4. **(연구 흐름) 비교 대상은 같은 출발 모델·같은 SFT 의 CPT 없는 갈래(B0)입니다.** 도메인 학습의 이득은 **닫힌 책(주)·정답 근거 제공(진단 — 검색기 없음, 근거가 원천에 있는 과제(115 근거 발췌·KCL·016)만, 기출은 닫힌 책만 — 사람 결정 D2-0207 ②)** 두 조건에서 이 대조 대비로 보고하고, 같은 크기 공식 Instruct(A0)는 닫힌 책 기준점이며 그와의 비교는 **참고로만**(판정·최종 보고 모두 — 사람 결정 D2-0205·D2-0207 ⑦)입니다. 검색(RAG)은 연구 비교에서 뺐습니다 — 사람 결정 D2-0204(옛 문구 「같은 크기 Instruct + RAG, 검색은 eval 의 엔진」, R1·R2). 서비스용 검색 기능은 이 과제 밖(나중 과제).
5. **CPT 는 감쇠(anneal) 중심의 phase 학습입니다.**
   - 혼합 비율과 임계값은 `probe`·`integrate` 레시피의 실험으로 정합니다(T1·D1).
   - 연구 흐름의 후학습 순서는 SFT(세 갈래 비교) → 증류 → DPO(delta) → RLVR(통제 갈래 포함)입니다(R4·T11·T12·R5). 플랫폼은 이 순서를 강제하지 않습니다 — SFT 만·Instruct → RL 등 다른 흐름은 §5.0.2.
6. **하드웨어 전제는 이 기계의 A100 80GB PCIe 2장이고, 모든 단계(본 CPT·SFT·RL 포함)를 이 서버에서 돌립니다**(O1, 사람 결정 D2-0147 ① — 외부 GPU 는 쓰지 않음). ~~전체 파라미터 학습이 160GB 에 들어가야 하므로 학습 후보는 9B 이하이고, 12B 이상은 학습 없는 기준점으로만 비교합니다(D2-0147 ③·D2-0162 ⑧).~~ → 사람 결정 D2-0383 ①: 고정 크기 상한을 두지 않습니다 — 장비는 과제에 따라 바뀌므로, 후보 관문(screen)이 설정된 장비(config `compute.gpus`·`gpu_memory_gb`)로 전체 파라미터 학습이 가능한지를 그때 판단합니다. GPU 는 이 과제 전용입니다(사람 결정 D2-0171 — 옛 「다른 서비스와 나눠 창에서만」 D2-0162 ① 을 대체, Q2-108 닫힘). 본 학습(본 CPT·SFT·RL)은 이 서버가 아닐 수 있습니다 — 장소 미정(사람 결정 D2-0172, 열린 결정 Q2-110).

---

## 1. 범위와 전제

| 항목 | 내용 |
|---|---|
| **목표** | **치안 분야 특화 언어모델 개발을 지원하는 플랫폼**(사람 결정 D2-0221). 단계를 필요에 따라 골라 잇고(§5.0), 연구 계획은 그 위의 연구 흐름 하나 |
| **설계 철학** | **경찰관이 GitHub 에서 내려받아 에이전트 없이 실행하는 프로그램**(D2-0021). 사용자는 둘: **기관 운영자**(모델을 만듦, `pmodel` 명령) · **일선 경찰관**(시연 서버를 씀, §10.1 안전 게이트)(D2-0029). LLM 단계는 로컬 모델, 외부 API 는 선택, 사람의 판단은 `pmodel decide`·`pmodel label` 화면에서 |
| 성격 | **PoC**. 산출물(모델·코퍼스·평가셋)은 배포하지 않습니다(D2-0002). KCI 원문을 포함한 모든 원천을 학습에 씁니다 |
| v1 | `dsm/` 은 참고용이고, v2 는 v1 에 의존하지 않습니다(D2-0001·D2-0007) |
| 위치 | 데이터·코드·문서 모두 `/DATA/police-model` 안에 둡니다. 이 디렉터리가 저장소 루트이고, `corpus/`·`work/`·`dsm/` 은 git 에서 제외합니다(D2-0007) |
| 이름 | 패키지 `pmodel_<모듈>`, 배포명 `pmodel-<모듈>`, spine `pmodel_core`, CLI `pmodel` 입니다(D2-0008) |
| 하드웨어 | 이 기계: A100 80GB PCIe ×2(NVLink 한 쌍) — **모든 단계를 여기서**(D2-0147 ①; 외부 GPU 는 쓰지 않음 — spine 의 ssh 실행기 코드는 남지만 이 레시피에서는 쓰이지 않음, config `compute.external_gpu`). **GPU 공유**(D2-0162 ①): 두 장은 평소 다른 vLLM 서비스가 쓰므로 학습·생성처럼 GPU 를 쓰는 단계는 그 서비스를 내린 창에서만 돌림(config `compute.gpu_sharing`, 창 시점은 Q2-108). 첫 창에서 8B·9B 전체 파라미터 학습의 최대 메모리·처리량을 각 1시간 실측(`compute.first_window_measure`, 결과는 `docs/plan/compute-budget.md`). GPU 없는 단계(수집·정제·파생, PDF 변환의 GPU 없는 등급)는 창 밖에서도 돔 |
| 베이스 후보 | 목록의 정본은 config `base_model.candidates`(등록부 `base_model.models` — 학습·기준점·재현 모델의 정본). **설계는 계열·크기를 가정하지 않습니다**(사람 결정 D2-0383 ②) — 지금 등록된 이름은 예시 자리이고, 구조·채팅 틀·생각 끄는 법·공개일은 등록부 선언에서 읽습니다. 주 모델과 **다른 계열 자리 하나**(`cross-family-1`(옛 이름 other-family-le9b) — 이름은 screen 에서 고름, D2-0162 ⑧). ~~학습 후보는 9B 이하만(D2-0147 ③), 12B 이상은 기준점으로만~~ → D2-0383 ①: 학습 가능 여부는 후보 관문(설정된 장비·반입 왕복 시험·라이선스)이 판단. 재조사 범위는 Q2-007 입니다 |

---

## 2. 원칙

### 2.1 독립 연계형의 조건 다섯

| # | 조건 | 지키지 않으면 |
|---|---|---|
| C1 | **경계(산출물 규격·계보)를 1급 설계 대상으로 삼는다** | NeMo 처럼 결합이 submodule 과 override 로 숨어듭니다 |
| C2 | **tokenizer 계보를 사슬 전체에서 고정한다.** chat template·seq_len 은 간선 제약으로 검사한다 | 조용한 품질 붕괴가 일어납니다(Olmo 3 의 특수 토큰 사고) |
| C3 | **도구는 판정하지 않는다** — 측정값만 내고, 판정은 spine 의 승격 게이트가 한다 | 판정이 열세 곳에 흩어집니다 |
| C4 | **너무 잘게 쪼개지 않는다** — 13개 도구를 6개 이미지로 묶는다 | 소규모 팀이 감당하지 못합니다 |
| C5 | **사슬 전체 연기 시험(tiny)을 CI 에 두고, 네트워크를 끊고도 돌린다** | 각 도구는 통과하는데 사슬이 끊깁니다 |

### 2.2 도구로 둘 것인가의 기준

아래 (a)·(b)·(c) 가운데 하나라도 해당하면 독립 도구로 둡니다. 하나도 해당하지 않으면 다른 도구의 하위 명령이나 레시피로 둡니다.

- (a) 실행 환경이 다르다
- (b) 산출물을 단독으로 재사용할 가치가 있다(내부 기준)
- (c) 수명주기가 다르다

새 도구를 추가하려면 결정 기록이 필요합니다.

### 2.3 층 사이의 규칙

1. 도구는 spine 을 **import 하지 않아도** 실행됩니다. 입력은 경로이고, 출력은 산출물 디렉터리 + `manifest.json` 입니다. `pmodel-core` SDK 는 manifest 를 쓰는 편의만 줍니다. **예외 하나**: 봉인 tier(`final_aux`·`final_heldout`)의 평가는 eval_suite 산출물 안의 `access` 필드가 요구하는 1회용 토큰(spine 발급)을 `eval` 이 확인합니다(D2-0030 — tier 표시 파일·토큰 규약·1회 조건의 정본 `docs/tools/spine.md` §5.7). 공용 설정이 아니라 입력 산출물의 필드이므로 규칙 2 와 충돌하지 않습니다.
2. 도구는 **공용 설정을 읽지 않습니다.** 자기 파라미터 스키마만 읽고, 값은 레시피가 줍니다.
3. 판정은 spine 만 합니다.
4. 산출물은 **불변**입니다. 고치는 대신 새로 만듭니다. 승인·철회는 산출물을 바꾸지 않는 별도 사건입니다.
5. 도구는 다른 도구를 **직접 부르지 않습니다.** 조합은 레시피가 합니다(M9).
6. **도구는 다른 단계의 상태를 바꾸지 않습니다**(D2-0048). 단계의 상태는 그 단계의 산출물(manifest)과 승격 사건에서만 파생됩니다. 3단계가 2단계를 「STALE」로 되돌리는 식의 **역방향 상태 변경은 없습니다** — v1 에서 이것이 재실행 루프의 원인이었습니다.
7. **spine 은 루프를 돌지 않습니다.** 한 번의 `run` 은 단계 하나를 한 번 실행하고 끝납니다. 상류가 바뀌어 하류가 낡았으면 「낡음」 표시(알림)만 붙고, 다시 돌릴지는 사람이 `decide` 에서 정합니다. 자동 재실행·자동 전파·연쇄 무효화는 어느 경우에도 없습니다.
8. **경계 검사는 도구 자신이 합니다**(§2.4). 시작할 때 자기가 필요한 상태를 **전부** 조사하고, 끝낼 때 다음 단계가 요구하는 것을 **전부** 조사합니다. 그래서 각 도구는 spine 없이도 혼자 「시작해도 되는가 / 끝났는가」를 답할 수 있습니다.
9. **파일럿 표준 모드 — 표본 실행**(설계 원칙 10, D2-0093. 처음 받은 도구는 ingest — 계약 판 7(`docs/tools/ingest.md` §12.4 — 이름 `sample`·CLI `--sample`, 고르는 순서·모집단·외삽 measures·`status.sample.json`; 2026-10-19 4b 구현). 지금(2026-11-01)은 ckpt 를 뺀 도구가 모두 표본 옵션을 받음 — 어느 옵션인지는 각 도구 `tool.toml` `[parameters]` 가 정본(spine 이 다음 명령에 쓰는 것도 그 선언, `docs/tools/spine.md` §5.21 ②). P7.5 의 「파일럿 학습」(결과 보고 — D2-0420 으로 중단 규칙 판정은 뺌, `stop_rule.pilot_tokens`)과는 다른 것). 모든 데이터 도구는 표준 옵션(`--sample`/`--limit`, §11 실행기)으로 **같은 명령·같은 설정**을 작은 표본(원천의 일부 또는 파일 N개, 모든 분기를 한 번씩 지나는 합성 fixture)에 끝까지 돌려 postcheck 까지 통과시킨 뒤에 전체를 돌립니다. 파일럿은 별도 스크립트가 아니라 도구의 실행 모드이고, **파일럿 산출물도 같은 검사**(precheck·postcheck·수지 대사)를 받습니다. 파일럿에서 소요 시간·메모리를 전체 규모로 외삽해 기록하고, 전체 실행이 예상을 크게 넘으면(배수는 config `compute.extrapolation_alert_factor`) 멈추고 원인을 봅니다 — **spine 은 막지 않고 알림만 냄**(파일럿 run 없음·외삽 배수 초과 — 배수는 config `compute.extrapolation_alert_factor`, 알림 규칙의 정본 `docs/tools/spine.md` §5.4), 멈출지는 운영자가 정함(§2.3 규칙 7). 옵션의 이름·값 꼴의 정본은 §11 실행기 행. 고침은 모아서 파일럿으로 확인한 뒤 한 번에 다시 돌리고, 실행 도중 설정을 바꾸지 않습니다(바꾸면 새 실행). 표본 옵션은 결과에 영향을 주므로 캐시 키에 들어갑니다(파일럿 산출물과 전체 산출물은 다른 derivation_key — 섞여 재사용되지 않음). **표본 산출물은 하류로 흐르지 않습니다**: 산출물 디렉터리의 `resolved_config` 본문 파라미터(manifest 가 가리킴)에 `sample`(또는 `limit`)이 남으므로, 소비 도구의 precheck 는 자기 실행이 표본 실행이 아니면 표본 산출물을 입력으로 거부하고(오류 — 「표본 산출물은 전체 실행의 입력이 될 수 없음」), spine 은 표본 산출물의 승격 사건을 받지 않습니다. 「같은 검사」의 예외는 모집단에 따라 뜻이 바뀌는 검사 하나뿐 — 원천 선언값과의 비율 대조(예: 배포분 = 선언의 90%)는 표본에서 알림으로만 내고, 그 목록은 도구 계약이 이름으로 적습니다(예: ingest.md §12.4 「같은 검사」 — 계약 판 7).

10. **뒷단계는 앞단계를 낡음으로 만들지 않습니다**(사람 지시 D2-0292·결정 D2-0293 — 상시 원칙). 뒷단계는 시작할 때(precheck) 앞단계 결과가 자기 요구를 채우는지 **검사만** 하고, 뒷단계의 설정·코드·계약 판·타입 요구가 앞단계 산출물의 정체(content_id·실행 열쇠)를 바꾸거나 앞단계 재실행을 요구하지 않습니다. 새 요구는 뒷단계 안에서 풀거나, 앞단계의 **새 갈래·새 판을 따로** 만들고 기존 산출물은 그대로 둡니다(예: 본문 의존 보존분 v0.1 은 P3 pbench 가 정제 결과를 읽어 **자기 산출물로** 내고, P2 정제는 다시 돌지 않음 — D2-0294). 단계 사이는 **입력 계약(파일 양식 — types.toml 과 산출물 manifest)으로만** 잇고, **도구끼리 import 하지 않습니다**(공용 코드는 각 도구 안의 **기계 사본** 둘 중 하나 — ① **파일 사본**: 바이트 같은 사본, 언제나 원본과 같음(`_vendor/manifest.py`·`keyindex.py`·공유 `typechecks.py`·`_frame.py`·`toolspec.py`) ② **판 고정 패키지 사본**: 생성 엔진 `_vendor/pmodel_gen/`·검증기 `_vendor/pmodel_verify/` — 자기 판의 `RELEASES.json` 행과 같고 정본보다 뒤처질 수 있음, 정의는 `docs/tools/spine.md` §3·`docs/design/generation-engine.md` §E7.1). 정체에 드는 것 = 자기 코드·자기 설정·자기 계약 판·상류 결과·권리뿐(설정 분리 뒤에도 같음 — `docs/tools/ingest.md` §22.1).
   - **감사 항목**(contract-auditor 가 선언·계약을 볼 때마다): 「**단계 사이 되먹임 없음**」 — ① 어느 run 의 실행 열쇠에도 그보다 뒤 단계 소유 설정 파일의 값이 들지 않음 ② 도구 소스가 다른 단계의 산출물·상태를 쓰지 않음 ③ 뒷단계의 새 요구가 앞단계 재실행·판 올림을 요구하는 문안이 없음. 기계 검사 = 시험 `packages/pmodel-testing/tests/test_fx_stage_isolation_te.py`(고정 시험 — 뒷단계 설정·코드·타입 정의를 흔들어도 앞단계 content_id·실행 열쇠 불변, 음성 대조 포함 — 시험 있음, 개수는 그 파일이 정본).

### 2.4 단계 경계 검사 — 시작 전 전수 조사, 종료 시 전수 조사 (D2-0048)

> 사람 지시(2026-10-15): 「각 도구별 독립성을 최대한 보장하도록 해야 한다. 시작할 때 필요한 상태를 모두 조사하고, 마칠 때 다음 단계에서 요구하는 모든 것을 조사하도록.」 v1(`dsm/pipeline/dsm_core/{carry,gates,retry}.py`)에서는 상태가 단계 사이를 오가며(SUCCESS→STALE→…) 재실행 루프가 잦았습니다.

| 시점 | 누가 | 무엇을 조사하는가 | 실패하면 |
|---|---|---|---|
| **시작 전(`precheck`)** | 도구 자신(`tool.toml [[consumes]]` 와 자기 스키마로) | ① 입력 산출물마다 manifest 존재·`content_id` 일치·타입이 `consumes` 와 `is_a` 호환 ② 필수 필드·샤드·사이드카가 모두 있고 줄 수·id 가 맞음 ③ 간선 제약(`tokenizer_line`·`chat_line`·`seq_len`) ④ 권리(`rights`)가 이 행위를 허용 ⑤ 철회된 상류 없음(`--accept-risk` 결정 번호 없으면) ⑥ 레시피 값이 스키마를 통과(outdated 게이트 → pydantic) ⑦ 환경: 디스크 여유, GPU 메모리, 모델 캐시, 엔진 import, 오프라인 env ⑧ 출력 자리: 같은 derivation_key 의 완성본(by-key)이 있으면 **실행하지 않고 그것을 돌려줌**, partial 이 있으면 재개 | **실행 전에** 한 번에 모아 보고하고 종료코드 2. 「무엇이 없고, 어느 단계가 만들며, 어떤 명령으로 만드는가」를 항목마다 적음(한 가지씩 실패하며 알아 가지 않음) |
| **종료 시(`postcheck`)** | 도구 자신(`tool.toml [[produces]]` 와 **하류의 `consumes` 요구**로) | ① 자기 `produces` 타입의 스키마 전수 검증(필드·샤드 완전성·줄 수·id·offset 범위·EOS 종결 등 타입 사전의 검사 목록) ② `measures.json` 의 필수 measure 전부 존재 ③ `resolved_config.yaml`·`files[]`·content_id 계산 ④ **다음 단계가 요구하는 것** — types.toml 이 이 타입의 소비자에 대해 선언한 `requires`(예: `binidx` → cpt 가 요구하는 `blend.json`·`tokenizer_line`; `clean_text_jsonl` → derive·pbench 가 요구하는 `labels.relevance_tier`·`page_spans`)를 전부 확인 ⑤ 결정성 선언대로면 해시 재계산 일치 | manifest 를 **쓰지 않음**(= 산출물이 존재하지 않음, S4). 실패 항목을 `status.json` 에 남기고 종료코드 ≠0. 부분 산출물은 `output/_partial/<derivation_key>/` 에 남아 재개 가능 |

- 두 검사 모두 **도구 패키지 안의 순수 함수**이고 진입점은 `tool.toml` 의 `precheck`·`postcheck` 문자열입니다. 서명은 도구마다 다를 수 있고(입력 루트를 받는 방식이 다름), 공통 약속은 **결과의 모양** 하나입니다: precheck 결과 항목 = `{item(tool.toml [precheck] 항목), error(tool.toml [errors] 이름 | null = 알림), message}` 이고 error 가 있는 항목이 하나라도 있으면 실패, postcheck 결과 = 검사 이름을 앞에 붙인 문제 문자열 목록이고 빈 목록이면 통과. 예: ingest 는 `precheck(raw_params, corpus, out, …) -> (params, 실패 목록, 알림 목록)`, `postcheck(artifact_dir, *, corpus=None, raw_dir=None) -> list[str]`. 도구 단독으로는 `--precheck-only` 로 따로 돌릴 수 있습니다(spine 이 생기면 `pmodel tool <도구> <명령> --precheck-only`). spine 은 이 둘을 **호출만** 하고(subprocess 종료코드·status.json 으로 결과를 받음) 자기 판단을 더하지 않습니다.
- 하류 요구(`requires`)의 정본은 `types.toml` 입니다. 소비자 도구가 새 필드를 요구하면 **types.toml 의 그 타입에 적는 것이 출발점**입니다. 도구는 spine 을 import 하지 않으므로(§2.3 규칙 1) types.toml 을 실행 중에 읽지 않고, 대신 계약 테스트(`pmodel-testing`)가 「모든 consumes 요구 ⊆ 생산자 `[[produces]].postcheck`」를 CI 에서 확인해 **요구를 추가하는 순간 생산자 쪽이 빨간불**이 됩니다. 생산자는 그 검사를 구현해 목록에 넣고 `contract_version` 을 올립니다(그래야 derivation_key 가 바뀌어 예전 산출물이 재사용되지 않음, §6.3). 요구를 어디에 적고 무엇이 그것을 강제하는지가 한 곳(types.toml + 계약 테스트)에 있다는 것이 요점입니다.
- v1 의 「하류 수용 검사를 생산자 쪽에서」(계획 §2, `handoff_audit`)는 이 postcheck 의 전신입니다. 차이는 (a) 검사 목록이 코드가 아니라 types.toml 에 있고, (b) 검사 결과가 상태 전이가 아니라 **manifest 유무** 하나로만 표현된다는 점입니다.
- **상태 모델은 셋뿐입니다**: 산출물 「없음 / partial / 있음(manifest)」. 그 위에 승격 사건(승인·철회)과 「낡음」 알림이 **별도 장부**로 얹히며, 어느 것도 산출물이나 다른 단계의 상태를 고쳐 쓰지 않습니다.


---

## 3. 구조 — 세 층

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 인스턴스 층 — recipes/police/                                                 │
│   원천 레지스트리 · 도구별 설정값 · 게이트 임계 · 평가 설계 · 결정 장부(D2-…)  │
├──────────────────────────────────────────────────────────────────────────────┤
│ spine — packages/pmodel-core  (CLI `pmodel`)                                  │
│   타입 사전 · manifest/tool 스키마 · 승격 사건·alias·철회 · gate_eval          │
│   봉인 평가 장부(final_aux·final_heldout) · 색인(registry.db, 파생) · 실행기(local/ssh)│
│   레시피 실행 · tiny 사슬 smoke                                               │
├──────────────────────────────────────────────────────────────────────────────┤
│ 도구 층 — tools/<13>  (pmodel_<모듈>, 이미지 6개 공유)                         │
│  ingest pdf2md hwp2md prep derive ~~synth~~ chunk rephrase qagen pbench mix     │
│  cpt sft rl ckpt eval   (synth → chunk·rephrase·qagen: D2-0436 ①·D2-0438 ②)      │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. 도구 ~~13개~~(D2-0436 ① 으로 synth 가 rephrase·qagen 둘로, 조각 도구 chunk 더함 — D2-0438 ②)

표기: ● 직접 활용, ○ 방법 이식. 이미지는 §11 을 보십시오.

| 도구 | 하는 일 | 주요 consumes → produces | 엔진 (기본 / 선택) | 이미지 |
|---|---|---|---|---|
| **ingest** | 원천 등록·해시·NFC, 형식별 어댑터(판례·법령·행정규칙·AI Hub·KCI·replay), split 복원(corpus 안에 고정한 zip 멤버·CRC 매니페스트에서 결정적으로, `/DATA/raw-data` 없이 → `origin` 메타, T-15), census, pdf2md/hwp2md 경로 배정(**정본 형식으로 ingest 가 정하고 변환기는 `raw_files` 만 읽음** — `route_assignment = by_canonical_format`·`relevance_meta = rules_v3` 은 ingest 회차 4, D2-0065. 같은 문서의 HWP·PDF 쌍은 HWP 정본이되 PDF 도 pdf2md 로 배정, D2-0071 ②). **`triage`(변환 전 사전 선별)**: 원천 단위 품질(깨짐·암호·중복·비연구 문서·빈 응답), HWP·PDF 정본 판정, 메타데이터(제목·초록·학술지·소관부처) 기반 **관련성 1차 등급**. 변환 대상을 줄여 GPU 를 아낌. 제외는 삭제가 아니라 사유 표시. 괘선 표는 **원문 그대로 보존**(조건을 만족할 때만 GFM, 아니면 코드 블록 — 정규화는 prep, D2-0058 ①), 레시피가 「등록만」으로 정한 원천 레코드(행정규칙 연혁 판·범위 밖 하위)는 `raw_files` 에만 남기고 문서를 내지 않음(D2-0058 ③·D2-0061 ①). **QA 추출·QA census**(D2-0060·0061): 원천이 배포한 질문·답·라벨을 해석하지 않고 `qa_jsonl` 로 구조화 — 원문은 복사하지 않고 `doc_ref`(같은 실행의 문서)·근거 발췌·보기·후보의 원래 위치·원천 split(기록만)·원천 문항 id, 스팬 오프셋은 렌더·NFC 뒤 문서 기준으로 다시 재고 전수 대조. QA 레코드 안에 실려 온 지문은 문서 한 벌(`doc_role = qa_context`)로, 원천이 독립 파일로 배포한 전문은 `corpus` 로. 산출물은 어댑터가 정적으로 정함(QA 없는 원천은 `qa_jsonl` 없음) | 원천 → `raw_files`(+ `triage` 표시: 관련성 1차 등급·품질 플래그·변환 여부·사유), `text_jsonl`(`metadata.doc_role`), `qa_jsonl`(QA 원천만) | 자체 어댑터 | data-cpu |
| **pdf2md** | PDF(텍스트층)·이미지 → 구조 보존 Markdown. **띄어쓰기 소실은 기하 재추출**(글자 간격 > 0.15×글자 크기 → 공백, 쪽 단위, 기본 auto, D2-0024). 배포용 PDF 라이브러리는 pypdfium2(엔진 환경 lock 과 같은 판 — pdfminer.six 는 쓰지 않음, D2-0024 ④ 의 「또는」·D2-0174 ⑤; PyMuPDF·AGPL 은 탐색용만). **병합 규칙**: 쪽 역할·표·읽기 순서는 MinerU(MinerU 가 준 읽기 순서를 **다시 정렬하지 않음**), 띄어쓰기 소실 쪽의 **텍스트 노드만** 기하 재추출 문자열로 교체(공백만 다른지 검사), page_map 은 교체 뒤 재계산(D2-0029). **텍스트층에 없는 글자는 걷어냄**: MinerU 4.0 의 basic·standard 등급은 텍스트층 방식(`ocr_mode="txt"`)에서도 텍스트층이 모자란 조각·사용자 영역 문자 조각·글자가 아주 많은 쪽을 OCR 로 채우고 표시를 남기지 않으므로(조사 `docs/research/2026-10-23_mineru-optimization.md` §3.1 ㉡), 「공백 아닌 글자열은 텍스트층과 같음」(D2-0024 수락 기준)을 **MinerU 출력 전체**(표·수식·그림 블록 포함)에 적용해 텍스트층에 없는 글자를 버리고 자리 표식만 남김(사람 결정 D2-0163 ②, config `convert.pdf_non_text_layer_chars`). **쪽 정보 보존**: 쪽 표식·page_map·블록마다 쪽 번호와 좌표, 머리말·꼬리말·쪽 번호·각주는 본문 사이에 끼우지 않고 쪽 부속 칸에 역할을 붙여 둠(제거 판단은 prep). **줄끝은 위치만 기록**(지우지도 메우지도 않음 — 이음 판단은 prep, D2-0024 ②). v1 변환 오류 상위 10 과 그 검사(`page_marker_check`·`column_switches`·`marker_inside_sentence`·`not_in_text_layer`·`char_defects` 등)는 `work/research/2026-10-23_v1_pdf_conversion/REPORT.md` §0·§5·§6 이 정본 재료(pdf2md 계약 회차 — 게시판 24번) | `raw_files` → `md_docs`(쪽 경계 보존, §6.7) | ● **MinerU (확정, D2-0016) — 판 4.0.12 고정, 라이선스 원문(Apache-2.0 + 추가 조건 셋)을 도구와 함께 보관**(사람 결정 D2-0163 ⑤, config `convert.pdf_engine_version`; 2.x·3.0 은 AGPL 이라 내려가지 않음). 4.0 은 백엔드 대신 **등급 넷**(flash·basic·standard·advanced) — **flash 와 standard 를 파일럿에서 같은 수락 기준으로 비교하고 차이가 작으면 flash**(추론 모델·GPU·OCR 없음 — D2-0163 ④, `convert.pdf_tier`). `ocr_mode="txt"` 를 **명시**(auto 금지 — auto 는 문서 판정에 따라 전체 OCR 로 감). **pdf2md 는 OCR 결과를 쓰지 않음**(D2-0022 — 위 걷어냄으로 지킴). **파일 전체가 OCR 로만 추출 가능한 PDF 는 100% 제외**, 스캔 위 투명 OCR 글자층 쪽도 기본 제외·건수 기록(D2-0022·D2-0163 ③, **pdf2md 의 변환 전 쪽 판정**에서 걸러 변환하지 않음 — PDF 바이트를 여는 판정은 pdf2md 하나가 함, D2-0174 ①; 문턱 `convert.pdf_triage`, 계약 `docs/tools/pdf2md.md`) | data-cpu(도구 본체 — 쪽 판정·병합·렌더) + extract-gpu(MinerU 엔진 환경 — flash 도 이 환경의 CPU 로, standard 는 GPU — 전용, D2-0171; D2-0174 ⑤) |
| **hwp2md** | HWP·HWPX·HML(rhwp — HML 엔진은 hwp2md 계약이 rhwp 로 정함, D2-0173 ③)·DOCX·XLSX(도구 안 표준 라이브러리 판독기 — python-docx·openpyxl 대신, D2-0173 ⑪) → Markdown(계약 [`docs/tools/hwp2md.md`](../tools/hwp2md.md)). 경로 배정이 생기기 전에는 ingest 가 적은 `format` 필드로 고르는 임시 고르기(`input_select = ingest_format`, D2-0173 ① — 사람 보고 대기 Q2-116). 같은 문서가 PDF 로도 있으면 이쪽이 정본(무거운 변환기의 실패 격리). **변환기는 ingest 의 `raw_files` 만 읽고 스스로 형식을 판정하지 않음** — `triage.convert = true` 이고 `route = hwp2md` 인 행만 바꾸고 `md_docs.source_id` 로 그 행을 가리킴(정본 형식 판정·경로 배정은 ingest 회차 4 의 `route_assignment = by_canonical_format`, D2-0065) | `raw_files` → `md_docs` | ● **rhwp** (확정, D2-0017: v0.8.7 소스 빌드): 주 경로 `export-doclang`(문단·표 병합·각주 구조 — 쪽별 `export-markdown` 은 쪽을 넘는 표를 쪽마다 다시 찍어 대체 경로로만, D2-0173 ⑬)·`dump-pages`(조판 쪽)·`export-tables`(병합 격자)·`export-structure`(조문 트리). 파일별 시간 제한(config `convert.hwp_timeout_seconds`), 초과·빈 결과는 그 문서의 실패로 표시만. **실패 대비는 배정에서**: ingest 가 HWP·PDF 쌍의 PDF 도 pdf2md 로 배정해 두고(정본 표시는 HWP), 어느 결과를 쓸지는 prep 이 고름 — 변환기는 서로의 결과를 보지 않음(도구 독립성, D2-0071 ②) | data-cpu (rhwp 는 실행 환경에서 소스 빌드) |
| **prep** | **쪽 역할 규칙은 채널별 레시피**(학술지 규칙을 행정규칙·판례에 쓰지 않음, 별표 표는 서식 판정에서 제외, 판례 참조조문은 지우지 않음, D2-0029) · **띄어쓰기 보정(모델은 필요한 곳만)**: 자간 줄 재결합 → 줄끝 이음 판정 → 좌표 없는 원천·기하 실패 쪽만 쪽 전체 처리, 보호사전·중재기, 엔진 kiwi(기본)·QuickSpacer(선택), 정상 쪽에는 적용 금지(D2-0024) · **쪽 역할 분류**(표지·목차·참고문헌·영문 초록·서식·빈 쪽 등, page_map 활용, §6.7) → 해당 쪽·구간 제외, 정규화, 표 정리, 언어·품질 필터, **품질 구간 표시**, **관련성 판정**(본문 기준 등급 A/B/C/X, 규칙 + 앙상블 — 앙상블에 **TF-IDF + 선형 분류기**(CPU·결정적, 사람 검수 라벨로만 학습) 포함, 표본 검증한 정밀도를 measure 로), exact·MinHash dedup, PII(**측정만 — 가리지 않음**: 사람 결정 D2-0203 이 D2-0034 의 결정적 마스킹 범주를 대체, 민원·대화 원천도 같음 — D2-0207 ⑥; config `clean.pii_mask: []`) · **괘선 표 정규화**(ingest 가 원문 그대로 둔 괘선 코드 블록을 박스문자·패딩을 걷어 GFM 표로, config `clean.box_tables`, D2-0058 ①, types.toml `table.box_normalized`) · **split-aware**(id_registry v0 의 보존 문서는 빈도표·규칙 튜닝·dedup 대표 선택에 쓰지 않고 지우지 않음, D2-0031), 채널 분류 · **QA 정제**(`qa_jsonl` → `clean_qa_jsonl`, D2-0061 ⑤): split-aware(보존 문서의 QA 는 학습 쪽 통계·대표 선택에서 뺌), 질문 근접 중복, PII 측정(가림 없음 — D2-0203·D2-0207 ⑥), 맥락 의존·답-지문 대조·질문 반복·답 길이·생성 출처 불명을 라벨로 확정(config `qa.quality`·`qa.unknown_origin`) | `md_docs`, `text_jsonl`, `qa_jsonl` → `clean_text_jsonl`(attributes: 품질 구간·관련성 등급·제외 사유), `clean_qa_jsonl`(labels: 관련성·품질 표시·제외 사유) | 자체 규칙 + CPU MinHash / ● Curator(나중) | data-cpu (Curator 는 curate-gpu) |
| **derive** | **[2026-11-15 D2-0490 — 판 3 에서 동결. P4a 학습 과제는 새 도구 trainset(`docs/tools/trainset.md`)이 맡음 — 아래는 옛 서술]** **결정적** 변환만. 구조화 필드 → 학습 과제·평가 후보·선호 쌍. 적극/소극, 참조조문, 근거 조문번호, 주문·죄명, 조문 cloze, 기계독해 변환, 판시→요지, MRC 「답 없음」 쌍. **사람 저작 QA 의 결정적 변환**(D2-0060): `clean_qa_jsonl` 을 SFT(`context_mode` 에 따라 지문을 `doc_ref` 로 붙임)·RL(채점 가능 kind 만)·선호 쌍(MRC 답 없음 → 환각 억제 쌍; RLHF 순위 쌍은 사람 결정 D2-0082 ① 로 제외)·평가 후보(`item_origin = human`)로, 보기·후보 섞기는 결정적 시드. **verifier**(Gym 호환 resource server)도 여기서 냄. 모드: `--split train`(보존분 제외) / `--split bench`(보존분만) | `clean_text_jsonl` + `clean_qa_jsonl` + `id_registry` → `training_jsonl`(derived), `rl_tasks`, `preference_jsonl`, `bench_candidates`, `verifier` | 자체 | data-cpu |
| **chunk** | 정제 문서의 학습 쪽 보기(표시 겹 적용 — derive·mix 와 같은 `prepview`)를 **조각**(법령 = 조 경계, 판례·교재·매뉴얼·KCI = 문단 묶음, 하한 500자·상한은 설정 — 토큰 상한은 파일럿)으로 나누고 조각 id(문서 id + 조각 번호 + 규칙 지문)를 매김. 다르게쓰기·문답 생성·mix 가 잇는 열쇠의 정본(사람 결정 D2-0438 ②, 계약 `docs/design/generation-common.md` §G2) | `clean_text_jsonl` + `clean_marks` → `source_chunks` | 자체 | data-cpu |
| **rephrase** | 조각마다 뜻을 지킨 다르게쓰기 변종(문체 × 독자, 나올 때마다 다른 변종 — D2-0268 ②; 법령·행정규칙은 문언 고정 변종만 — D2-0268 ③). 결정적 사실 보존 검사(숫자·경계어 짝·양태·극성·단서) + 다른 계열 LLM 양방향 함의 표본 + 출력 쪽 오염 대조, 조각마다 상태 기록(실패 조각은 빠지고 실행은 계속 — D2-0437 ⑦), 파일럿 → 감사(2단계 판정식) → 대량. 원격 서버에서 생성(D2-0436 ③). 계약 `docs/tools/rephrase.md` | `source_chunks` + `id_registry` + `blocklist` + `model_receipt`(생성·판정) → `synthetic_text_jsonl`, `generation_units`, `audit_sheet`·`gen_audit` | ● vLLM / fake | vllm |
| **qagen** | CPT 재료용 문답(SFT·벤치 QA 와 목표가 다름 — D2-0436 ②): 코드가 답 구간을 먼저 고르고(규칙 QA 가 덮지 못한 사실 우선) **모델은 질문 문장만**, 정답·오답·거짓 진술은 코드. BM25 역검색·문맥 귀속 금지·다른 계열 왕복·출력 쪽 오염 대조, 평가 문항은 만들지 않음. 계약 `docs/tools/qagen.md` | `source_chunks` + derive `training_jsonl`(덮음) + `id_registry` + `blocklist` + `model_receipt` → `synthetic_jsonl`, `generation_units`, `audit_sheet`·`gen_audit` | ● vLLM / fake | vllm |
| ~~**synth**~~ | **[D2-0436 ① 으로 위 rephrase·qagen 두 도구로 대체 — 아래는 옛 서술]** **보류 + 연 자리 셋**(D2-0050 ③; 원칙 9 는 D2-0092 로 「검증 가능한 조건 아래에서 씀」) — 지금 연 자리는 경찰 소관 법령 문항(D2-0129)·도메인 원문 재서술(D2-0130)·매뉴얼/교재/KCI 문항(D2-0153), config `synth.open_slots`. **재서술과 정답 감사를 통과한 생성 QA 는 B1 의 CPT 레시피에 들어가고(판정·최종 보고 모두 이 레시피), 그래서 생성이 본 CPT 파일럿의 선행 단계**(사람 결정 D2-0210 ①⑤ — 옛 「+생성 한 갈래에서만, 핵심 비교는 생성 글 없음」 D2-0162 ②④ 를 대체). 생성 품질 규칙(D2-0132)은 그대로, 평가 보존 단위에서는 생성하지 않음. 근거 고정 서술형은 원칙 9 ① 의 명시 예외(지시학습만·생성분의 30% 이하·근거 구절 대조 통과분만 — D2-0164 ①). 설계: `docs/data/2026-10-22_police-statute-qa-generation.md`·`docs/data/2026-10-22_domain-doc-qa-generation.md`. 조건 7: 기계가 확인할 수 있는 과제만 · 다시 쓰기는 사실 보존 검사 통과분만(통과율 낮은 묶음 폐기) · 사람 시간은 검사기 보정(망친 문항 섞은 표본 감사)에 · 서버에서 가능한 가장 큰 허용 모델 + 원문 + 근거 위치 필수(닫힌 책 생성 금지) · 비중은 실험으로(사람 저작만 vs 생성 추가, 평가는 사람 저작만) · 사람 저작이 없는 자리 우선(112 다턴·사건기록·과잉 거절 질문) · 사람 시간 예산 안에서만. 세부 기준값은 synth 계약에서 확정. LLM 생성과 심사. 사실당 다양한 재서술(k 차등), 개체 관계 합성, 확인문제, CaseSynth(평가용 골격을 먼저 할당), SFT 응답, RAFT 채널, delta-pair 채널, persona 다턴, 번역 + 충실도, **사실 보존 검사**, 거절·빈 양식 탐지. `--split train/bench` | `clean_text_jsonl` + `id_registry` + 생성 모델(`checkpoint_hf`) → `synthetic_text_jsonl`, `synthetic_jsonl`, `rl_tasks`, `preference_jsonl`, `env_spec`(시나리오), `bench_candidates` | ● vLLM 배치 / ● DataDesigner | vllm |
| **pbench** | 세 단계로 나뉨. `holdout --ids-only`: 원천 메타데이터(ingest 의 `text_jsonl` 의 `metadata.src` — 식별 필드는 sources.toml `id_fields`, 그리고 `qa_jsonl` 의 `metadata.src`·`src_item_id`·`doc_ref` — 식별 필드는 `qa_id_fields`. QA 는 원천 split 을 믿지 않고 문서·사건 단위로 배정하며 `doc_ref` 를 따라 문서와 같은 쪽에, D2-0061 ②. **재분할 묶음 = 문서 id ∪ 사건 키(원심·상고심) ∪ 지문 정규화 해시 ∪ 질문 근접중복의 연결 성분** — 사람 결정 D2-0099 ②, config `holdout.regroup_unit`, v0 고정 전 적용. 지문 정규화 해시·질문 근접중복을 재려고 `--ids-only` 는 메타데이터에 더해 **`qa_jsonl` 의 질문 문자열과 `doc_role = qa_context` 문서 본문(ingest 산출 그대로, prep 전)**도 읽음 — 읽는 것은 묶음을 잇는 데만 쓰고 보존분의 「선택」은 여전히 메타데이터로만(설계 범위 안, 2026-10-17) → **메타데이터로 식별되는 보존분**(판례일련번호·법령 ID·기출 회차·참조조문 ID)의 ID 선고정(**id_registry v0, prep 전**, D2-0031·D2-0038). `holdout`: 평가 원천 → 본문 의존 보존분(키워드·층화·겹침 제거) 추가 → **id_registry v0.1**, eval_suite(tier `final_aux`(옛 `gate_once`, D2-0428)·`final_heldout` 포함, D2-0030), **2층 차단목록 v0**, 긴맥락 BPB 셋. ~~v0.1 이 v0 와 다르면 prep 의 split-aware 단계를 v0.1 로 다시 돌립니다(P3 완료 조건).~~ → **정제는 v0.1 때문에 다시 돌지 않습니다**(D2-0294 — 원칙 §2.3 ⑩): `holdout` 은 **P2 정제 결과**를 입력으로 본문 의존 보존분을 판정해 v0.1 을 자기 산출물로 내고, v0.1 의 추가분은 시작 때 v0.1 을 받는 mix 가 학습에서 빼고 중복 제거에서 지킵니다. `release`: bench_candidates → CaseQA 분할(문항 품질 게이트, `item_origin` 별 용도 제한 — 사람 저작 QA 문항은 tier main·final_heldout 후보, gate_once 는 D2-0037 유지(**예외: 중단 규칙 G1 의 사람 저작 채점형 2과제(115 쟁점 극성·법령 QA 조문번호)는 gate_once — 사람 결정 D2-0096 ① 을 D2-0102 ① 이 3과제에서 2과제로 바꿈(행정문서 MRC 는 main 보조), config `stop_rule.g1_tasks`**), config `qa.bench_use`; 「사람 저작」 = 원천 `origin_method = human` — llm_permitted·llm_assisted 원천 QA 는 평가 문항 금지, D2-0084 · §6.1 K8; **사람 결정 D2-0089 로 완화** — 전문가 전수 검토를 거친 LLM 생성 문항은 **main 후보만**(final_heldout·final_aux(옛 gate_once) 제외 — 조율자 결정 D2-0091 ①; main 안에서 human 원천 문항과 따로 묶어 보고 — D2-0094 ①), 금지는 전문가 전수 검토가 아닌 LLM 생성(검토 없음·크라우드 검토 포함 — 학습은 별개)·금지 모델 출력, config `qa.llm_generated_policy`). **문항 배치·few-shot(사람 결정 D2-0099)**: 다지선다는 정답 위치 균형 배치 + 보기 순환 평균 정확도(주)·엄격 순환(보조), 「선택지만」 기준선 병기(③, config `bench.mcq_position`) · few-shot 은 고정 큐레이션 풀(MCQ 5·MRC 3·극성 5, 정답 위치·극성 균형, 예시 id 등록, 평가 문항과 같은 묶음·같은 질문 제외, 지시 모델은 0-shot 병기 — ④, `bench.fewshot`; 경찰시험 기출 예시는 2022~2025 시행분, ⑨) · 평가 진입 표본 감사(과제당 100, 오류율 > 10% 진단용 강등)는 D2-0096(config `holdout.audit_*`) · ~~경찰 과잉 거절셋(무해 200 으로 시작해 사람 저작으로 늘림 — 필요 수는 Q2-086 + 위험 대조 200, 자문단 저작 — ⑧·D2-0116 ⑦, `safety.police_overrefusal_set`)을 **평가 전용** 원천으로 등록.~~ 〔정정 2026-11-20 — D2-0550 [1][3]·D2-0520 ②·D2-0555〕 경찰 과잉 거절 짝 300(무해 300 + 위험 300)은 **생성 평가 ③** — 에이전트 저작·두 에이전트 판정, ingest 반입 → eval `gensuite` 가 열린 묶음으로 냄(pbench 등록 아님, `docs/design/geneval-production.md`). 생성 평가 ① 실무 상황 판단 400 은 이 도구 `final_gen` 이 봉인 — 「검수 통과」 = 두 에이전트 합의(D2-0556). id_registry v1, 차단목록 최종 | 원천 메타데이터(ingest `text_jsonl`·`qa_jsonl`, `--ids-only`), 평가 원천, `clean_text_jsonl`(합성 금지, **PII 마스킹 뒤**의 문서 — 색인·문항이 serve PII 필터에 걸리지 않게), `bench_candidates` → `id_registry`, `eval_suite`(문항마다 `item_origin`·`record_source`·`reviewed_by`), `blocklist`, `contam_report`(릴리스 때 역방향 검사) | 자체 · ○ decon(Q/A/P) · ○ OLMES | data-cpu |
| **mix** | 차단목록·ID 적용, 2차 의미 오염 검사, 혼합(예산 단위는 **토큰**, D2-0029), **CPT 에는 `doc_role = corpus` 문서만**(QA 레코드 안 지문 `qa_context` 는 넣지 않음 — config `qa.context_to_cpt = false`, D2-0061 ④; **빠지는 것은 QA 레코드 안에 실려 온 사본뿐이고, 같은 본문의 정본(법령·판례 정본, 형사·행정 원천 CSV, 115 재결례, 019 원천 판결서)은 `doc_role = corpus` 로 그대로 들어감** — 외부 검토 대응 D2-0101 의 「제외 = QA 안의 사본」 문구; 뉴스 MRC·국회 회의록·RAG 청크 지문도 **예외 없음** — 사람 결정 D2-0099 ①, Q2-047 닫힘; types.toml `binidx.doc_role_allowed`; Q·A 문자열은 `plain_render` 로만(D2-0052) — **학습 전 구간에서 그 원문 바로 뒤에 붙임**(사람 결정 D2-0210 ②·D2-0211, config `cpt.instruction_mix_placement`; 붙이는 방법은 mix 계약 안건) — 평문화한 과제도 붙인 지문의 doc_role 을 물려받아 qa_context 지문을 붙인 과제는 빠짐), QA 는 원천·종류별 비율로 `mixed_*` 에(v1 의 「외부 풀 한 칸」 아님), epoch 상한, phase 별 blend, 토큰화, packing, `plain_render`, RL·선호 셋 조립, `mix longctx` | 학습 데이터 + `blocklist` + `id_registry`(최종) + tokenizer_line → `binidx`(+blend), `packed_parquet`, **`mixed_training_jsonl`·`mixed_rl_tasks`·`mixed_preference_jsonl`** | 자체 · ● Megatron preprocess | data-cpu |
| **cpt** | phase 학습: `anneal`(기본) · `stable` · `lc`. 데이터 순서 시드·shard 순서 기록 | `binidx` + `checkpoint_hf` → `checkpoint_native`(중간·최종), `train_trace` | ● HF+FSDP2 / ● Automodel(다중 노드 dense·Gemma) / ● Bridge(MoE, 나중) | train-hf (Bridge 는 train-megatron) |
| **sft** | 지시학습. chat_line 을 새로 생산 | `mixed_training_jsonl`/`packed_parquet` + `checkpoint_hf` → `checkpoint_hf`, `chat_line` | ● TRL | train-hf |
| **rl** | phase `dpo → rlvr`, 통제 갈래(무작위·형식 보상). **「보상↑·숨긴 정답 셋↓」이면 즉시 중단**(blocking). 다턴·도구 사용은 학습하지 않음(다음 주기, D2-0035) | `mixed_rl_tasks`, `mixed_preference_jsonl`, `verifier` + `checkpoint_hf` → `checkpoint_hf`, `rollouts` | ● TRL (비교는 나중) | rl |
| **ckpt** | 학습 없는 체크포인트 연산. `fetch`(승인한 네트워크 단계 `fetch_models` 1회 — 고정 revision 내려받기·영수증, ckpt.md §13.2) · `import`(HF 저장소 → checkpoint_hf + tokenizer_line + chat_line + fertility; 등록부 `arch` 의 어댑터로 텍스트 몸통·순전파·왕복 확인 — §13.3) · `gate`(후보 관문 장비·라이선스 칸 — §13.4), `merge`(last-k 평균·시드 병합·chat vector·α 보간), `convert`(원래 형식↔HF, logits 대조). `import` 는 HF config 에서 `model_family` 를 결정적으로 채움 | `checkpoint_*` → `checkpoint_*`(+ `checkpoint_lora`), `tokenizer_line`, `chat_line`; `fetch` → `model_receipt` · `gate`: `checkpoint_hf` + `model_receipt` → `model_gate`(새 타입 둘 — 구현 회차, ckpt.md §13.8) | ● mergekit · ● Megatron-Bridge AutoBridge | train-hf (convert 는 train-megatron) |
| **eval** | 하네스(문항 단위 기록·재개), 채점, 평가 조건 **닫힌 책·정답 근거 제공**(근거가 원천에 있는 과제만 — D2-0207 ②) 둘(사람 결정 D2-0204 — 옛 `retrieve` 엔진(BM25 + dense)·RAG 조건은 이 과제에서 짓지 않음), ~~심사 + `judge-repro`~~(사람 결정 D2-0384 — 채점은 전부 규칙, LLM 심사 재현 항목 제거), SNR(보고만 — D2-0384 B5), CI·짝 검정(주 검정 = 묶음 bootstrap, McNemar mid-p 는 민감도 — D2-0384 A6), 오염 탐침(`contam_canary` → `contam_report` — 참고 열, 오염 판단은 학습 자료와의 실제 겹침, D2-0384 A5), **MCQ 채점 두 형식**(문자 우도·생성+파싱을 모두 측정, 판정 형식은 같은 계열 비교 = 문자 우도·우리 대 Instruct = 생성+파싱으로 사전 등록 — 사람 결정 D2-0099 ⑥, config `bench.mcq_scoring`), 안전 배터리(**과잉 거절률은 보기 선택형·생성형 둘 다, 망각 한계 3%p 는 생성형에** — 한국어 거절 판정기의 정밀도·재현율을 먼저 실측, 신뢰성 벤치 ans3 선택률은 보조; D2-0099 ⑤, `safety.overrefusal`), **다턴·도구 축**(`env_spec` 의 고정 응답표를 되돌려 주는 결정적 시뮬레이터, 네트워크·파일 쓰기 없음, 코드 해시를 eval_results 에 기록), `eval serve`(시연 서버 → `serve_bundle` — 나중 과제, D2-0207 ①; 이 과제의 시연은 벤치 비교 보고 §10.1) | `eval_suite` + `checkpoint_*`/endpoint (+ `env_spec`) → `eval_results`, `contam_report`, `serve_bundle` | 자체 하네스 · ● vLLM · ○ Evaluator 결과 형식 · ● Gym(일반 에이전트 축) | vllm |

---

## 5. 흐름과 레시피

### 5.0 단계 카탈로그와 흐름 — 흐름을 강제하지 않음 (사람 결정 D2-0221)

이 저장소의 목표는 **치안 분야 특화 언어모델 개발을 지원하는 플랫폼**입니다(D2-0221). 과제에 따라 CPT 가 쓸모 있을 수도 있고, SFT 만 하거나 SFT+RL 을 하는 쪽이 더 쓸모 있고 효율적일 수도 있습니다. 그래서 CPT → SFT → RL 의 정해진 흐름을 강제하지 않습니다. **단계는 서로 독립이고, 입력 계약(타입)만 맞으면 어떤 순서·조합으로든 이을 수 있습니다.** 아래 §5.1 의 긴 사슬은 그런 흐름 가운데 하나인 **연구 흐름**(논문 — 같은 SFT 아래 CPT 효과, [`research-plan.md`](../plan/research-plan.md))을 그린 것입니다.

#### 5.0.1 단계 독립성 — 단계를 잇는 것은 타입뿐

- 앞 단계 산출물의 타입이 뒤 단계 `[[consumes]]` 의 타입(또는 그 `is_a` 상위)이면 두 단계를 이을 수 있습니다. 단계 이름과 순서는 계약이 아닙니다. 공통 입출력 꼴(§6.9, D2-0222)은 이을 수 있는 조합을 늘리려고 둡니다.
- **학습 도구(cpt·sft·rl)는 어떤 체크포인트든 입력 모델로 받습니다**: 공개 기반 모델·공개 Instruct 모델(`ckpt import`)이나 우리가 만든 CPT·SFT·RL 산출물 모두 됩니다. 타입 사전은 이미 그렇게 열려 있습니다(㉠ 2026-10-24 types.toml 에서 읽음). `checkpoint_hf` 의 `checkpoint.json.init.mode` 는 `random | pretrained | continued` 이고, 「누가 만든 체크포인트인가」로 입력을 거르는 필드는 없습니다. 등록부의 모델 종류는 `random_init | base | instruct` 입니다(`tools/ckpt/tool.toml` `[parameters] model.kind`). 입력을 거르는 것은 간선 제약(tokenizer_line·chat_line, §6.4)과 권리·철회뿐이고, 출처는 거르지 않습니다. 이 성질은 sft·rl 계약을 지을 때도 그대로 지킵니다(§5.0.5).
- **평가·보고는 어느 산출물에든 붙습니다**: eval 은 `checkpoint_hf` 와 `checkpoint_native` 를 둘 다 받습니다(`tools/eval/tool.toml`). 그래서 흐름이 달라도 같은 평가 묶음(eval_suite)·같은 조건(닫힌 책·정답 근거 제공)·같은 채점으로 비교합니다. 비교표에서는 흐름 이름이 행 머리가 됩니다.
- **어느 흐름에서나 지키는 고정 규칙**(흐름이 고르지 못함): 보존 ID·차단목록은 학습 데이터보다 먼저 만듭니다(holdout → mix, D2-0031). 학습 데이터는 mix 만 넘깁니다(K1~K3). 봉인 평가는 결정 번호로 tier 마다 한 번만 엽니다(D2-0030). 권리·철회 차단은 늘 적용됩니다. 실행에 에이전트가 끼지 않고, 본 실행 전에 파일럿을 먼저 돌립니다(D2-0021·D2-0093). 도구는 다른 단계의 상태를 바꾸지 않습니다(D2-0048).

#### 5.0.2 대표 흐름 — 레시피 = 흐름 모음

데이터 준비 앞부분(collect → register → convert → clean → holdout)은 학습하는 흐름 모두가 함께 씁니다. 한 번 만든 산출물은 흐름끼리 그대로 다시 씁니다(같은 입력·같은 파라미터면 같은 content_id — §6.3 캐시). 아래 표는 예시이고, 사용자가 단계를 고르고 빼고 순서를 정합니다.

| 흐름 | 쓰는 단계(준비 앞부분 뒤) | 학습 입력 모델 | 남는 산출물 | 쓰임 |
|---|---|---|---|---|
| **평가만(기준점)** | (holdout·release) → baseline(`ckpt import` → eval) → report | 공개 기반·Instruct 모델 | `eval_results`(기준점 표) | 학습하지 않음. 다른 흐름을 비교할 기준점 |
| **SFT 만** | derive(·synth) → mix(SFT 묶음) → sft → eval → report | 공개 기반 또는 Instruct | `checkpoint_hf`(+ chat_line) | 가장 싼 도메인 적응. 연구 흐름의 대조 갈래 B0 와 같은 모양 |
| **CPT → SFT** | derive·synth → mix(CPT·SFT 묶음) → cpt → sft → eval → report | 공개 기반 | `checkpoint_native` → `checkpoint_hf` | 도메인 지식 주입 뒤 지시 따르기. 연구 흐름의 B1 과 같은 모양 |
| **SFT → RL** | derive → mix(SFT·RL 묶음) → sft → rl → eval → report | 공개 기반 또는 Instruct → SFT 산출물 | `checkpoint_hf`, `rollouts` | 채점할 수 있는 과제(조문 번호·극성 등)로 정답률을 끌어올림 |
| **Instruct → RL** | derive(`rl_tasks`·`verifier`) → mix(RL 묶음) → rl → eval → report | 공개 Instruct | `checkpoint_hf`, `rollouts` | SFT 없이 공개 Instruct 에 바로 RL |
| **CPT → SFT → RL** | 위 전부(§5.1 의 사슬) | 공개 기반 | `checkpoint_hf` | 연구 흐름의 끝 사슬 |
| **연구 흐름(논문)** | screen → probe → integrate·select → pilot(결과 보고 — D2-0420, 옛 「중단 규칙」) → cpt → sft → rl → safety → report(§5.2 표) | 공개 기반(`base_model.primary`) | 결과 보고서(옛 「판정표」 — D2-0420) | SFT 만(B0)과 CPT → SFT(B1)를 같은 SFT·같은 평가로 나란히 돌려 CPT 의 효과를 잼 — 일정은 계획 P0~P12 |

- 흐름이 달라도 평가 단계는 하나입니다. 흐름마다 평가 단계를 따로 두지 않고, 같은 eval 단계가 각 흐름의 산출물을 받습니다. 봉인 평가(`final_heldout`)는 보고 단계 하나에서 여러 흐름의 산출물을 함께 받아 한 번만 엽니다(tier 마다 여는 단계는 하나 — §5.0.5 ⑧).

#### 5.0.3 중단 규칙·판정 게이트의 자리 — D2-0420 으로 중단 규칙은 이 과제에서 뺌(아래는 옛 결정, 게이트 일반 규칙 첫 줄과 단계 고유 안전 게이트 줄은 그대로)

- `gates.toml` 의 게이트는 **그 단계 산출물의 승격만** 막습니다(§7 「blocking / advisory」). 다음에 어느 단계를 할지 정하지 않고, 다른 단계의 상태도 바꾸지 않습니다(D2-0048).
- ~~**중단 규칙**(config `stop_rule`, gates.toml 의 `pilot.*`, 계획 P7.5)은 **연구 흐름의 판정 규칙**입니다.~~ [D2-0420: 판정 규칙 자체가 없어짐 — config `stop_rule` 키는 값만 남고 읽는 verdict 단계는 꺼져 있음; 연구 흐름의 P7.5 는 결과 보고] **(옛 서술)** 플랫폼 전체에 강제되는 순서가 아닙니다. 「본 CPT 를 할 가치가 있나」를 그 흐름 안에서 판정합니다. SFT 만·Instruct → RL 같은 다른 흐름은 pilot 판정을 거치지 않습니다. 판단 불가일 때의 기본 행동(본 CPT 축소, `stop_rule.indeterminate_default`)도 연구 흐름 안에서만 적용됩니다.
- 단계 고유의 안전 게이트는 어느 흐름에서 그 단계를 쓰든 그대로 적용됩니다. synth 생성 품질, rl 의 「보상↑·숨긴 정답 셋↓이면 즉시 중단」, safety 가 여기에 듭니다. 이 게이트들은 흐름이 아니라 단계에 붙어 있습니다.

#### 5.0.4 흐름을 레시피로 적는 법 — 채택(사람 결정 D2-0225, 회차 D2-0244)

**지금 spine 이 하는 것**(㉠ 2026-10-24 코드에서 읽음):
- 레시피 run 의 `consumes` 는 `art://<도구>/<이름>@<v<N> | approved | gate_passed>` 꼴의 고정 참조입니다(`resolver.py` `_REF`). 그래서 입력 연결이 단계 선언에 박혀 있습니다.
- `pmodel next` 는 레시피 파일 순서에서 첫 미완 단계를 고릅니다(`runner.py` `next_stage`). 카탈로그 전체를 한 줄 순서로 걷고, `enabled_by` 가 꺼진 run 만 건너뜁니다.
- `pmodel next --stage <끝 단계>` 는 그 단계의 입력을 거슬러 만든 사슬만 걷습니다(`runner.py` `_upstream`·`stage_target`). 「흐름 = 끝 단계 + 상류 사슬」은 지금도 됩니다.
- 레시피 최상위 키는 닫혀 있습니다(`schema_version`·`name`·`description`·`requires`·`stages` — `recipe.py` `RECIPE_TOP`). flows 를 읽는 자리가 없습니다. 레시피를 고르는 방법은 `pmodel.toml` 의 `recipe` 하나뿐이고, `pmodel run` 에는 입력을 바꾸는 옵션이 없습니다(`cli.py` `ARGS`). 단계 `extends` 는 키 자리만 있고 구현되지 않았습니다.

| 안 | 모양 | 지금 spine 으로 되나 | 장단 |
|---|---|---|---|
| **1안(채택) 카탈로그 + 흐름 파일** | `recipe.yaml` 의 `stages` = 단계 카탈로그(입력 연결의 기본값 포함). `recipes/police/flows/<흐름>.yaml` = 끝 단계(들) + 학습 단계의 입력 모델 연결(역할 → `art://` 참조). 어느 흐름을 쓸지는 config `project.flow`(사람이 고르는 값, D2-0049 한 곳) | **H4 계약 D2-0244** — 구현은 spine.md §5.19. 흐름 이름은 `logs/run_context.json`·attempt `plan.json` 에만(resolved_config 본문·캐시 키 밖 — 같은 입력은 흐름이 달라도 재사용) | 입력 선택이 파일에 남아 재현됨(D2-0047 의 정신). 흐름 하나를 더하는 일 = 파일 하나. config 는 한 곳 그대로 |
| 대안 A 갈래 단계 + 끝 단계 지정 | 입력 연결이 다른 학습 단계를 카탈로그에 따로 둠(예 `sft_on_base`·`sft_on_cpt`). 흐름은 `pmodel next --stage <끝 단계>` 로 고르고, 안 쓰는 갈래는 `enabled_by` 로 끔 | **됨**(spine 변경 없음) | 조합마다 단계가 늘고, 이름 붙은 흐름이 문서에만 있음. 그냥 `pmodel next` 는 카탈로그 전체를 걸음. 1안을 짓기 전의 첫 걸음으로 쓸 수 있음 |
| 대안 B 명령 옵션 | `pmodel run <단계> --from <산출물 참조>` 로 단계 하나의 입력을 명령 줄에서 바꿈 | 안 됨(옵션 없음) | **비추천** — 「운영 명령은 값 덮기를 받지 않음」(D2-0047)과 부딪히고, 무엇을 입력으로 골랐는지가 레시피에 남지 않음. 같은 일은 개발용 `pmodel tool … -c` 로 이미 할 수 있음 |

#### 5.0.5 흐름을 지금 막는 곳 — 다음 spine·도구 판 안건

(㉠ 2026-10-24 grep. H4 회차 D2-0244 가 ①②⑤⑥⑦⑨ 계약을 지었고, ② 의 types 관계는 이 판에서 바꿨습니다. 코드 구현은 다음 회차입니다.)

| # | 자리 | 막는 것 | 안건(담당) |
|---|---|---|---|
| ① | `tools/ckpt/tool.toml` `[parameters] model` 의 `implemented.kind = ["random_init"]` | 공개 기반·Instruct 모델을 들여오지 못함(계약 enum 은 `base`·`instruct` 를 허용). 모든 실제 흐름의 첫 단추 | **H4 계약 D2-0244** — ckpt.md §11. 구현 tool-builder(판 0.2.0·계약 판 2) |
| ② | types.toml `checkpoint_native` | cpt 산출을 `checkpoint_hf` 만 받는 단계로 넘길 길이 | **선언 적용(D2-0244)** — `is_a = "checkpoint_hf"`. `ckpt convert` 는 이 회차 없음. 엔진 hf 가 아닌 형식이 생기면 그때 별도 타입 |
| ③ | `tools/cpt/tool.toml` `[[consumes]] init` = `checkpoint_hf` 만 | CPT 를 이어 하기(cpt 산출 → cpt)도 ② 와 같은 이유로 막힘. SFT 산출(`checkpoint_hf`)에서 CPT 하는 길은 열려 있음 | ② 와 함께 |
| ④ | `tools/sft`·`tools/rl` 없음, types.toml `mixed_training_jsonl`·`mixed_rl_tasks`·`mixed_preference_jsonl` 은 placeholder(`chat_line` 은 D2-0244 로 v1-draft) | SFT·RL 이 들어가는 흐름 전부가 아직 돌지 않음. 설계 §4 는 입력 모델을 `checkpoint_hf` 로만 적어 출처를 묻지 않음(막지 않음) | sft·rl 계약 회차 — 「입력 체크포인트의 출처를 묻지 않는다」를 계약 문구로 둠. Instruct 입력은 chat_line 필수 |
| ⑤ | `packages/pmodel-core/src/pmodel_core/runner.py` `next_stage` | 레시피 파일 순서가 곧 한 줄 순서 | **H4 계약 D2-0244** — spine.md §5.19. 구현 회차 |
| ⑥ | `recipe.py` `RECIPE_TOP` | 레시피 안에 flows 키 없음(의도 — 흐름은 별도 디렉터리) | **H4 계약 D2-0244** — `project.flow` + `flows/<이름>.yaml`. RECIPE_TOP 에 flows 를 넣지 않음 |
| ⑦ | `recipe.py` `producer_stage` | 같은 도구·이름을 두 단계가 내도 로드 오류가 없음 | **H4 계약 D2-0244** — spine.md §5.19 「(도구, 산출물 이름) 한 단계만」 |
| ⑧ | `recipe.py:157` `opens_sealed`(tier 마다 여는 단계는 하나, `final_heldout` 은 `kind: report` 단계만) | 흐름마다 보고 단계를 따로 두면 둘째 단계부터 거부됨 | **고정 규칙이라 유지**(D2-0030). 흐름 비교 최종 보고는 보고 단계 하나가 여러 흐름의 산출물을 함께 받는 꼴로 짓기(report 계약) |
| ⑨ | spine 이 입력 산출물의 `manifest.type` 을 consumes 타입과 `is_a` 로 맞대 보지 않음 | 잘못 이은 입력을 도구 precheck 만 잡음 | **H4 계약 D2-0244** — spine.md §5.19 해석 때 타입 대조 |
| ⑩ | config `base_model.primary` · `sft.arms` · `experiments` | 학습 입력 모델과 갈래가 연구 흐름의 값으로만 있음 | 흐름 파일 `overrides`(모델 역할만). 운영 묶음(§6.6.1)은 게시판 25번 |
| ⑪ | 문서의 고정 순서 문구(§0 ⑤·§5.1·계획 한 장 요약 ②·사용자 시나리오 §2 표) | 하나뿐인 순서처럼 읽힘 | **이 판에서 정리함** — 「연구 흐름」으로 표시 |
| ⑫ | `recipe.py` `RUN_KEYS` — run 은 이름을 하나씩 적는 정적 목록 | 모델 후보·기준점을 config 등록부에 더해도 run 이 생기지 않음 — D2-0383 ② 「모델은 config 에서 자유롭게」와 어긋남(반입·관문·기준점 측정 전부) | **spine 회차**(2026-11-06 ckpt.md §13.1 ⓐⓑ): run 키 `each_model`(config 목록의 등록부 이름마다 run 하나, 이름의 `.` → `-` 갈래, 같은 이름 갈래끼리 이음) · 이름 간접 참조(`base_model.primary`) — **구현됨 2026-11-06**(`eachmodel.py`), 레시피 단계 `fetch_models`·`model_import`·`model_gate` 에 연결(D2-0395 — 연구 흐름 단계 목록에 넣음: decide·show 가 흐름에 든 단계만 훑음). 새 도구 `verdict` 의 단계 `prereg_oc`·`prereg` 도 같은 회차에 연결(config `stop_rule.prereg_enabled` = false 로 꺼 둠 — 보존 목록 v0.1 뒤 사람이 켬) |
| ⑬ | `gates.py:237`·`sealed.py:73-74`·`runner.py:955-957` — 고정 결정 하나는 게이트 하나만 가리키고, 봉인 열기는 그 단계 고정 게이트 전부가 한 결정 번호이기를 요구(decide 는 아무 하나로도 받음) | **[D2-0428: 봉인 열기가 frozen 게이트 번호를 요구하지 않게 되어 이 빈틈은 사라짐 — spine.md §5.7. 아래는 옛 서술]** 판정 시험을 여는 단계(D2-0420: 판정 시험은 없어졌으나 `gate_once` 열기 코드는 그대로)에 고정 게이트가 둘 이상이면 어떤 사전 등록 번호로도 열 수 없음 · 안전장치 게이트가 여는 단계에 있으면 1회용 시험 뒤에 판정됨(㉠ 2026-11-06 코드 읽기) | **pilot 계약 회차 주안**(verdict.md §5 ⓑ — 안전장치는 앞 단계, 여는 단계는 그 승인 산출물을 입력으로·고정 게이트 하나) + **spine 회차 보강**(ⓐ — 게이트 목록·decide 와 issue 의 같음 조건 하나로) |

### 5.1 주 흐름 — 연구 흐름(CPT → SFT → RL 전체 사슬)의 그림

이 그림은 연구 흐름의 사슬입니다. 다른 흐름은 이 가운데 필요한 단계만 고릅니다(§5.0.2). 앞부분(ingest → pbench holdout → prep → derive → mix)은 학습하는 흐름 모두가 함께 씁니다.

```
원천 ─► ingest ─┬─► <원천>-text (text_jsonl, doc_role corpus | qa_context) ─┐
                ├─► <원천>-qa   (qa_jsonl, QA 기록 — QA 원천만, doc_ref → text) ┤
                │                                                             ▼
                ├─► pbench holdout --ids-only ◄── text_jsonl.metadata.src + qa_jsonl(src_item_id·doc_ref)
                │        └─► id_registry v0 (보존 ID 선고정 — 문서·사건 단위, QA 는 doc_ref 를 따라감, D2-0031·0061)
                │                                   │ (split-aware)
                ├──────────────────────────────► prep ─┬─► clean_text_jsonl
                └─► pdf2md · hwp2md ─► md_docs ──────┘  └─► clean_qa_jsonl (QA 품질 라벨, PII)
                                                      │
          ┌───────────────── pbench holdout ◄─────────┤   (평가 원천, 합성 금지)
          │   eval_suite · blocklist v0
          ▼                                           ▼
      derive (--split train/bench; clean_qa_jsonl 도 입력) ── ~~synth (--split train/bench)~~
          │      chunk ─► source_chunks ─┬─► rephrase ─► 다르게쓰기 조각 ─┐   (D2-0436·0438 — 생성은 bench 를 내지 않음 D2-0094 ①)
          │                              └─► qagen(derive train 의 덮음) ─► 생성 QA ─┴─► mix(조각마다 원문 → 다르게쓰기 → QA)
          │            │                    │
          │            └──► bench_candidates ──► pbench release ─► id_registry v1 · CaseQA · blocklist 최종
          ▼                                                          │
         mix ◄───────────────────────────────────────────────────────┘
          │  mixed_* 타입만 생산. CPT(binidx)에는 doc_role = corpus 문서만 — QA 지문·Q·A 문자열은 CPT 본문 아님(D2-0052·0061)
          ▼
  ckpt import ─► cpt(anneal) ─► ckpt merge(last-k) ─► sft(A/B/C) ─► ckpt merge ─► 증류 SFT ─► rl(dpo→rlvr) ─► ckpt convert(승격 시)
                        │                                                                              │
                        └──── eval(track: Easy-BPB) ───────────── eval(main) ──────────── eval(final_aux: 최종 보조 — 학습 뒤 final_heldout 과 함께, D2-0428) ─ eval(final_heldout: 최종 보고만)
```

### 5.2 레시피 (도구가 아님 — spine 이 도구를 조합)

아래 표의 screen·probe·integrate·select·pilot·track·matched-probe 는 **연구 흐름**의 하위 레시피입니다. baseline·report 는 어느 흐름에서나 씁니다(§5.0.2).

| 레시피 | 조합 | 비고 |
|---|---|---|
| `screen` | 베이스 후보(`ckpt import`) × eval(easy·main: 공개벤치·PolQA 개발분·긴맥락 BPB·fertility) | **pbench holdout 직후** 병행 레인으로 돌림. mix 를 기다리지 않음 |
| `probe` | `mix --variant`(대상 X 50% + replay 50% 대 replay 만, **비율은 토큰 기준**) → 짧은 cpt anneal → eval easy(**주 지표 Easy-BPB**). 재서술 형식·k(1/2/4/8)는 `synth-pilot` 소량으로 비교한 뒤 이긴 형식만 대량 생성. 1.7B 「30% 지점 이득 ÷ 100% 이득」(Easy-BPB)은 **보고용**(중단 규칙은 환산 계수를 쓰지 않고 학습 곡선 관측값으로 판정 — 사람 결정 D2-0128 ①) | 같은 토큰 수, 무작위 대조군, 같은 계산량. 조합은 별도 probe 로 확인. **프록시(Qwen3-1.7B)는 데이터 혼합 순위에만 쓰고, 정점 LR·감쇠 바닥·특수 토큰 유무는 8B 에서만 고름**(D2-0029). 큰 규모로 옮길 때는 「전이 확인」 게이트가 기본 INDETERMINATE |
| `integrate` | 후보 혼합 전체 anneal → **고정 짧은 SFT** → eval main | 혼합과 체크포인트를 최종 선택하는 근거 |
| `select` | screen 상위 2~3 후보 × (cpt 파일럿, 감쇠 포함) → integrate → **사람 결정** | 감쇠 전 체크포인트로는 비교하지 않음 |
| `pilot` | [D2-0420: 판정 없이 결과 보고 — 존속·규모는 계약 회차] 옛: 중단 규칙의 B0·B1 갈래(B1 은 **데이터 순서 시드 2개**, D2-0033; 옛 A1·B2 는 사람 결정 D2-0204 로 삭제 — 공식 Instruct 와의 시스템 비교는 참고로만, 사람 결정 D2-0205) + 학습 곡선 지점(D2-0128 ①; ~~판정 시험 집합 밖의~~ (D2-0420: 판정 시험 없음) 학습 곡선 지점은 개발 평가 main 으로 — `experiments.primary_only_eval_tier`, D2-0165 ⑬) → ⓪ 타당도·안전장치(main, gate 전) → eval(`gate_once`, 토큰 1개로 {B0, B1×2} 전부 — A0 은 넣지 않음, 참고 비교라 개발 평가에서 — D2-0205) → 판정표(순서 판정 — 학습 곡선 마지막 지점(= B1 최종)의 관측 이득은 `gate_once` 에서, 지점별 추세는 개발 평가(main)에서 — D2-0165 ⑯, 어느 과제든 상한 < 0 이면 「악화」로 따로 기록, D2-0128). **주 모델 크기로 도는 학습 갈래는 B0·B1·학습 곡선뿐**이고, 나머지 비교 갈래(원문만 CPT 절제 B1p·Bs·파생 제외·KCI 대체·재서술 전부 대체·QA 위치·QA 몫 탐침)는 작은 대리 모델(config `experiments.primary_size_arms`·`experiments.proxy_model` — D2-0148 ②·D2-0165 ②·D2-0210 ④(B1p 를 주 모델 1회에서 옮김, 옛 D2-0162 ③); 대리 결과는 순위·방향에만, 판정에 쓰지 않음) | 계획 P7.5. gate 는 결정 번호로 1회만 엶. 결과를 보고 바꾼 모델은 같은 gate 로 다시 평가하지 않음. (옛 「A1 의 gate 측정도 여기서만」은 D2-0204 로 A1 이 빠짐) |
| `track` | cpt 의 중간 체크포인트 → eval Easy-BPB·손실 | 정확도는 last-k 평균 체크포인트에서만 봄. 완료는 승격 게이트가 판정 |
| `baseline` | 기준점 매트릭스(모델 목록의 정본은 config `baseline.matrix` — 등록부 `base_model.models` 의 이름 목록, 계열·크기를 가정하지 않음(D2-0383 ②); ~~Qwen Instruct 크기 축 … **학습하지 않는 12B 이상** — D2-0162 ⑧~~ → D2-0383 ①②) × {닫힌 책, 퓨샷} + 프론티어 모델 {닫힌 책}(외부 API — **선택 보고 단계**, 우리 모델과 같은 벤치, 봉인분은 우리 최종 평가 뒤 1회·무보존 API·원천별 국외 처리 허용 확인 뒤에만(D2-0214 ⑤·D2-0218), config `baseline.frontier`, 사람 결정 D2-0207 ①) — RAG 조건은 사람 결정 D2-0204 로 뺌 | P3 에서 한 번(easy·main·dev-tune 만, gate 분할은 보지 않음), 최종 보고에서 한 번. **모델마다 공개 컷오프를 등록**하고 시점 분리 벤치는 비교 행의 max(컷오프) 이후로 행별 재절단(D2-0040 — 기준점 = 등록부의 모델 공개일, 사람 결정 D2-0384 A4). **기전 비교로 보고**: CPT 에 쓴 크기와 같은 크기의 Instruct(A0, 닫힌 책)와 짝(행렬의 최고 모델을 고르지 않음). 옛 ② **배포 비교층**(이 기계 최강 시스템 — Instruct+RAFT+RAG, MoE Instruct+RAG, D2-0035)과 검색기 병기(BM25 등록·하이브리드)는 사람 결정 D2-0204 로 삭제(config `baseline.deployment_compare` 비움 — MoE Instruct 를 닫힌 책 기준점으로 더할지는 Q2-119) |
| `matched-probe` | 차단 전후 데이터로 같은 anneal → 축별 부풀림 | 오염 차단의 효과 측정(R6) |
| `flow` | 연구 흐름 전체(§5.1) | 다른 흐름(SFT 만·CPT → SFT·SFT → RL·Instruct → RL·평가만)은 §5.0.2, 흐름을 레시피로 적는 법은 §5.0.4(제안) |
| `report` | 색인·장부·eval_results → 표(주 지표: 같은 SFT 아래 CPT 의 이득 B1 − B0(닫힌 책 — 주, 근거 제공 — 진단) + **조문 번호 완전일치**(닫힌 책) — 옛 「같은 크기 Instruct+RAG 대비 이득」은 D2-0204 로 뺌) + **필수 보고: Brier·risk–coverage(보류)·인용 정밀도/재현율 · 접근 장부 요약(~~gate_once 토큰 1회~~ D2-0420: 판정용은 없어짐 → D2-0428: final_aux(보조 묶음을 넣기로 한 경우) 1회·final_heldout 1회·easy/main 조회 횟수·봉인 한계 문장) · CPT 없는 동일 사후학습 대조군** | `final_heldout` 은 여기서만 엶. 공식 Instruct(A0)와의 비교 문장(우월/동등/열세)은 코드가 고르되 **참고 표시로만**(중단 규칙 §9 → 사람 결정 D2-0205·D2-0207 ⑦ — 판정·결론 문장에 쓰지 않음; config `eval.final_margin`). reserve PolQA 420(2026 적격 전부 — 사람 결정 D2-0208, 옛 300) 은 KCL(제공 판례 조건)·시점 분리 판례·외부 벤치와 **가중 없이 나란히** 보고하고, 그것만으로 「이겼다」고 쓰지 않음 |

### 5.3 사용 방식 — 명령은 단계 이름 하나로

사용자(기관 운영자)가 외울 명령은 **여섯 개 + 점검 하나(`pmodel check`) + 설치 하나(`pmodel setup`)**입니다. 모든 명령은 `--json` 출력을 지원합니다(CI·smoke 가 파싱). `pmodel index`·`pmodel smoke`·`pmodel tool` 은 내부·개발용입니다. CLI 는 typer + rich 를 얇게 씁니다(오타는 difflib 제안, 그룹별 import 격리). **운영 명령은 레시피 파일만 받고 값 override(`--set`)를 받지 않습니다** — 값을 바꾸려면 레시피를 고치고 결정 기록을 남깁니다(D2-0047). 도구·하위명령·갈래·대조군·입력 산출물은 **레시피(`recipes/police/recipe.yaml`)가 정합니다.**

| 명령 | 하는 일 |
|---|---|
| `pmodel next` | 지금 할 수 있는 다음 단계를 실행합니다(무엇을 할지 먼저 보여 주고 확인을 받음) |
| `pmodel run <단계>` | 그 단계를 실행 → 게이트 판정 → **`gates.toml` 에 blocking 게이트가 있는 단계만 통과 시 자동 승격**, 게이트가 없으면 `decide` 로 보냄. 실패·판단 불가면 멈추고 `decide` 목록에 올림 |
| `pmodel status` | 단계별 상태(끝남·실행 가능·막힘과 그 이유) |
| `pmodel decide` | 사람이 정할 일을 근거·권고와 함께 보여 주고, 고른 것을 결정 기록에 남김. **원천 권리 입력**(행위 10개 — sources.toml `actions` — 를 한국어 질문으로 → `sources.toml` 생성)과 **철회 상류 무시**(`--accept-risk` 결정 번호 생성)도 이 화면입니다 |
| `pmodel show <단계·산출물>` | 계보, 측정값, 게이트 판정. `pmodel show config` 는 추천값(config.yaml)과 다른 사용자 값만 표시 |
| `pmodel label` | 표본 검수(관련성·심사·쪽 역할·**CaseQA gate 문항**(T-22)·A 등급 소실 문서 큐 등). **사람이 검수하기 전의 라벨은 평가셋으로 쓰지 않음** |
| `pmodel check` | 하드웨어·디스크·모델 캐시(레시피의 모델 id 가 캐시에 있고 번들 manifest 와 해시가 맞는지)·네트워크 단계 목록 점검 |
| `pmodel setup [--offline bundle/]` | 설치(온라인 `uv sync` / 오프라인 wheelhouse). `setup-state.yaml` 로 재개, 번들 해시가 바뀌면 상태파일 삭제 요구 |
| (개발용) `pmodel tool <도구> <명령> -c <cfg> key=value…` | 도구 하나의 명령 하나를 직접 실행. `<cfg>` 는 config 파일 또는 **산출물의 `resolved_config.yaml`** — 뒤의 경우 본문의 해석된 `params`(와 `source_review`)를 그대로 쓰고 해석 ②~⑥ 을 건너뜀(⑦ 검증만). 그래서 산출물 하나를 그 파일만으로 다시 만들 수 있음(§6.6 「재실행 머리」). dotlist 는 `a.b=1`(덮기)·`~a.b`(삭제)·`+a.b`(새 키, 사실상 금지), 값은 YAML 스칼라, 모르는 키는 거부 |

- **단계 이름**: `collect` · `register` · `convert` · `clean` · `holdout` · `baseline` · `derive` · ~~`synth`~~ `chunk` · `rephrase` · `qagen`(D2-0436 ①·D2-0438 ②) · `release` · `mix` · `select` · `pilot` · `cpt` · `sft` · `rl` · `safety` · `report` — 이 목록은 **단계 카탈로그**입니다. 흐름마다 필요한 단계만 골라 씁니다(§5.0, D2-0221).
- 단계 하나가 여러 도구를 부를 수 있습니다. 예를 들어 `convert` 는 pdf2md·hwp2md 를, `pilot` 은 cpt·ckpt merge·sft·eval 을 부릅니다(옛 「중단 규칙 판정」은 D2-0420 으로 뺌). 도구를 직접 부르는 `pmodel tool <도구> <명령> -c <cfg> key=value…`(§5.3 표가 정본) 는 개발·디버깅용입니다.
- 비교 갈래(SFT A/B/C), RL 대조군, probe 변형은 레시피에 적힌 대로 **한 번의 `run` 안에서** 모두 돌고, 결과표가 `decide` 로 올라옵니다.
- 레시피는 `pmodel.toml` 의 기본값(`recipe = "police"`)을 쓰므로 매번 지정하지 않습니다.

### 5.4 포함·제외의 결정 — 두 번 거르고, 레시피가 정한다

| 단계 | 도구 | 기준 | 목적 |
|---|---|---|---|
| ① 사전 선별 | `ingest triage`(PDF 바이트를 여는 판정 — OCR 전용·쪽 판정 — 은 pdf2md 의 변환 전 단계, D2-0174 ①) | 원천 단위 품질 + **메타데이터 관련성 1차 등급** + HWP·PDF 정본 | 변환할 대상을 줄임. **확실한 X 와 망가진 것만** 뺌 — 잘못 빼면 본문을 영구히 못 보므로 **재현율(관련 문서를 빼지 않음) ≥ 0.98** 이 제약 |
| ② 본문 판정 | `prep` | 본문 품질 구간 + **본문 기반 관련성 등급**(A 분명한 치안 · B 인접 · C 주변 · X 무관) | 학습에 넣을지 판단할 재료를 기록 |
| ③ 사용 결정 | 레시피(`recipes/police/`) | 채널별 값(D2-0023): 행정규칙 CPT 는 A 만(B 는 검색 색인 — 기록만), 학술 CPT 는 A+B(core 학술지 B 제외), RAG 색인은 A+B+C(기록만 — 이 과제에서 읽는 도구 없음, D2-0204), 「품질 구간 low 제외」 | 결정은 도구가 아니라 레시피 값. 바꾸면 결정 기록 |

- **제외는 삭제가 아니라 표시입니다.** 등급과 사유가 산출물에 남으므로, 기준을 바꿀 때 다시 수집하거나 변환하지 않고 필터만 바꾸면 됩니다.
- **관련성 등급기의 정밀도·재현율은 사람이 검수한 표본(`pmodel label`)으로 재고 measure 로 냅니다.** 에이전트 초안 라벨 기준 수치(학술 0.91/0.90)는 도구 완료의 **목표**이지 현재 추정치가 아닙니다. 경계 구간(예: KCI 키워드 점수 6~10점)은 정밀도가 낮으므로 레시피에서 따로 다룹니다.
- 규칙과 기준값의 출발점은 2026-10-15 탐색 분석(`scripts/research/2026-10-15_doc_screen/`)입니다. 분석 결과물(목록) 자체를 입력으로 쓰지 않고(R1), 확정된 규칙을 ingest·prep 의 코드와 레시피 값으로 옮깁니다.
- **학술 원천의 예외(2026-10-27 설계 — D2-0236, 사람 확인 Q2-128)**: 본문 판정(②)이 아직 없고 PDF 변환이 GPU 를 많이 쓰므로, ingest 계약 판 8 은 ③ 의 학술 사용 결정 값(D2-0219 — A·B + C 중 사이버범죄·디지털수사, config `screening.academic`)을 ① 자리에서 메타데이터 등급으로 미리 적용해 `convert` 를 정합니다(변환하지 않는 논문도 등록·등급 표시는 남음 — 위 「제외는 삭제가 아니라 표시」). 이때 옛 본문 포함 규칙과의 일치율(㉠ 0.9867)은 재현율이 아니므로, 재현율은 변환하지 않는 논문의 사람 검수 표본으로 잽니다(`docs/tools/ingest.md` §13.4 ⑤).

### 5.5 OCR 전용 PDF 는 100% 제외 (D2-0022)

**파일 전체가 OCR 로만 추출 가능한 PDF 는 예외 없이 제외합니다.** 이 규칙은 레시피 값으로 바꿀 수 없는 **고정 규칙**이고, **pdf2md 의 변환 전 쪽 판정**이 적용합니다(변환하지 않으므로 GPU 를 쓰지 않음 — 처음 문구의 「`ingest triage` 가」는 실행 자리만 옮김, 규칙·효과 그대로 D2-0174 ①: 쪽 단위 제외와 같은 규칙을 한 도구에 두고 ingest 는 PDF 를 열지 않음).

| 판정 | 기준 (쪽 단위 측정) | 처리 |
|---|---|---|
| **OCR 전용 → 제외** | ① 전체 쪽의 **90% 이상**에 쓸 수 있는 텍스트층이 없음(쪽당 글자 수가 기준 미만이고 이미지가 차지), 또는 ② 텍스트층이 문서 전체에서 깨져 있음(대체문자·PUA·CID·한글 탈락 비율이 기준 초과) | 파일 제외. 사유 `ocr_only` 로 표시하고 지우지는 않음. 초록이 있으면 초록만 쓰는 경로는 남음 |
| **남이 만든 OCR 글자층**(스캔 이미지 위 투명 글자) | 쪽 글자가 보이지 않는 글자(렌더 모드 3 등)로만 깔려 있고 그 아래가 스캔 이미지 | 그 쪽은 기본 제외하고 건수를 기록(사람 결정 D2-0163 ③, config `convert.pdf_triage.invisible_ocr_layer`) — 글자 수 기준만으로는 「텍스트층 있음」으로 통과하므로 따로 판정 |
| 대부분 스캔 (50~90%) | 텍스트층이 있는 쪽이 10~50% | 텍스트층이 있는 쪽만 사용, 스캔 쪽은 쪽 단위로 제외. 품질 구간을 낮추고 표시 |
| 일부 스캔 (50% 미만) | 그림·도표 쪽 등 | 텍스트층이 있는 쪽 사용, 스캔 쪽은 쪽 단위로 제외 |

- **pdf2md 는 OCR 결과를 쓰지 않습니다.** MinerU 는 `ocr_mode="txt"` 를 명시해 돌리지만, 4.0 의 basic·standard 등급은 이 방식에서도 일부 조각을 OCR 로 채우므로(조사 `docs/research/2026-10-23_mineru-optimization.md` §3.1) 텍스트층에 없는 글자는 병합 단계에서 걷어냅니다(사람 결정 D2-0163 ② — §4 pdf2md 행). flash 등급은 OCR 이 구조적으로 없습니다. 띄어쓰기가 사라진 쪽은 기하 재추출(pypdfium2, D2-0024·D2-0174 ⑤)로 텍스트 노드만 바꿉니다(병합 규칙 §4).
- **이미지로만 된 HWP 이고 짝 PDF 도 OCR 전용이면** 학습에서는 제외하고, A 등급 문서는 사람 확인 큐(`pmodel label`)에 올려 법령 API·관보에 텍스트 정본이 있는지 확인합니다(D2-0027).
- 기준값은 config `convert.pdf_triage`(쪽당 최소 글자·깨짐 쪽·깨짐 파일·한글 빠짐 문턱·투명 OCR 글자층 — 2026-10-23 전수 조사 `work/research/2026-10-23_pdf_census/REPORT.md` §11 의 추천을 사람이 유지로 결정, D2-0163 ①; 파일 단위 OCR 전용 90% 는 이 키가 아니라 고정 규칙 `fixed.ocr_only_pdf` — D2-0165 ⑪)이고, pdf2md 쪽 판정의 단위 시험으로 고정합니다(도구화 목록 T-07 — 판정 규칙의 출발점은 그 조사의 `census_rules.py`, 수락은 그 조사 결과와의 일치율 — `docs/tools/pdf2md.md` §10).
- 2026-10-15 선별에서 OCR 전용으로 뺀 KCI 가운데 글자층이 멀쩡한 것은 **되살립니다**(새 규칙으로 판정 — 사람 결정 D2-0198 ③, `convert.pdf_triage.revive_prior_ocr_only` = true; 옛 D2-0163 ① 「되살리지 않음」을 대체).
- 2026-10-15 스캔 기준 영향: KCI·DOAJ PDF 29,411개 중 OCR 전용 1,219개 + 문서 전체 텍스트층 깨짐 약 328개가 제외됩니다. 이전 판정의 「수리 후 포함(OCR)」 1,297건은 없어집니다.

---

## 6. 연계 규격

### 6.1 타입 사전 (`pmodel_core/spec/types.toml`)

관계는 `is_a`(형식 호환)와 `convert_to`(변환 도구 필요) 두 가지뿐입니다. 대화 계열 이름은 Nemotron 과 같고, 텍스트 계열은 이름을 분리했습니다(M3).

```toml
# ※ 의사 표기입니다(한 줄에 여러 header·`;` 주석). 실제 types.toml 은 P0 에서 TOML 파서 CI 시험을 붙입니다.
# ── 원천과 문서 ──
[types.raw_files]              # 원천 목록 + rights_ref(sources.toml 의 원천 키 — manifest 의 rights 는 그것을 해석한 값, D2-0034)(pdf/hwp/hwpx/json/csv/zip 멤버) · 해시 고정 · origin{dataset,split,subtype,path,archive,member}
[types.md_docs]                # {id, source_id, md, page_basis, pages_total, page_map, pages_excluded, extractor, quality, triage, …}  ★ 쪽 경계 보존 (D2-0019). 본문·쪽 지도는 레코드 안(문서별 파일 없음 — D2-0173 ②, 정본 types.toml)
                               #   본문 안: 쪽마다 `<!-- page: N label="12" -->` 표식 (N = 1부터 세는 물리 쪽, label = 인쇄된 쪽 번호가 있으면)
                               #   레코드 안 page_map 배열: {page, label, start_char, end_char, source_bbox?} — 본문 글자 위치 ↔ 원본 쪽(옛 「옆 파일 page_map.jsonl」은 D2-0173 ② 로 레코드 안으로)
[types.text_jsonl]             # Dolma 호환 {id, text, source, metadata}. text 는 「경량 Markdown 방언 v1」(§6.8)로 통일 — 원천이 PDF·HWP 든 JSON·CSV 든 같은 모양. metadata.render = {dialect: "md-v1", renderer: "<ingest.<adapter>|pdf2md|hwp2md>", version}
[types.clean_text_jsonl]       ; is_a = "text_jsonl"            # + attributes{<pmodel__tool__attr>: [[start,end,score]]}(dolma 호환 float span: 품질 점수·dedup·언어 비율·오염 점수) + labels{quality_bucket, relevance_tier(A/B/C/X), exclude_reason?, page_basis}(범주형) + page_spans[{page,label?,start,end,page_role}]
                               #   offset_unit = "codepoint"(계약 시험: 한글 문서 span 왕복). 중간 태거 결과는 사이드카 attributes/<name>/, 최종본에서만 in-band 병합. verify: 문서 수 = 속성 수, 줄별 id 동일, 0 ≤ s ≤ e ≤ len(text) — 어기면 거부
                               #   파일: documents/shard_{idx:06d}.jsonl.zst, 사이드카 attributes/<name>/shard_{idx:06d}.jsonl.zst. 샤드 배정·문서 순서 결정적(오염 차단이 파일명+줄번호로 식별) (D2-0045)
[types.synthetic_text_jsonl]   ; is_a = "text_jsonl"            # + generator{checkpoint, prompt_hash}, fact_check
                               #   text_jsonl 의 metadata.doc_role ∈ {corpus, qa_context}(없으면 corpus): qa_context = QA 레코드 안 지문 — CPT 제외(D2-0061 ④)
# ── QA 기록 (원천이 배포한 질문·답·라벨, D2-0060·0061) ──
[types.qa_jsonl]               # provenance human. {id, source, kind, prompt{question, instruction, options[{text, src_pos}], context_mode}, answer{…kind 별}, evidence[], doc_ref{doc_id, src_key, src_value, resolved}, group_id, metadata{subset, src, src_split, src_item_id, origin_method, …}, triage}
                               #   파일 records/shard_{idx:06d}.jsonl.zst. 원문 복사 없음(doc_ref → 같은 실행의 text_jsonl), 보기·후보 원래 위치 보존, 원천 split 은 기록만,
                               #   스팬 오프셋 = 렌더 뒤 문서 text 기준 코드포인트(전수 대조). kind·enums·kind 별 필수 필드의 정본은 types.toml
[types.clean_qa_jsonl]         ; is_a = "qa_jsonl"              # + labels{relevance_tier, quality_flags[], exclude_reason?} (prep, split-aware·PII·품질 판정)
# ── 대화·과제 (Nemotron 이름) ──
[types.training_jsonl]         # OpenAI messages (+ tools, task_name). provenance derived — derive 가 clean_qa_jsonl·clean_text_jsonl 에서 결정적으로(사람 저작 QA 도 여기로 올 때는 derived)
[types.synthetic_jsonl]        ; is_a = "training_jsonl"
[types.training_jsonl.plain]   ; convert_to = "text_jsonl"      # plain_render: 특수 토큰 없는 렌더(T4)
[types.preference_jsonl]       # {prompt, chosen, rejected, source}
[types.rl_tasks]               # {prompt, verifier_ref, answer?, pass_rate?, meta}
[types.env_spec]               # 시나리오 + 도구 정의 — 평가 전용 격리 트랙(읽기 전용 시뮬레이터, 실제 MCP 연결 금지, D2-0035)
[types.verifier]               # Gym 호환 resource server (rl 보상 = eval 채점)
# ── mix 전용 (sft·rl 은 이것만 소비, K3) ──
[types.mixed_training_jsonl]  [types.mixed_rl_tasks]  [types.mixed_preference_jsonl]
[types.packed_parquet]         # input_ids + loss_mask       (Nemotron 과 같음)
# 모든 타입은 `checks = [...]`(자기 스키마 검사 목록)와 `requires = [...]`(하류 소비자가 요구하는 것)를 가짐. 생산자 postcheck = checks ∪ requires, 소비자 precheck = 같은 목록을 입력에 대해 재검사 (§2.4)
[types.binidx]                 # Megatron bin/idx + blend.json (+ phase)
                               #   requires = ["blend.json", "tokenizer_line", "모든 문서 EOS 종결", "files[].sha256", "doc_role 허용 목록(기본 corpus 만)"]  ← 소비자(cpt)가 요구하는 것. 생산자(mix)의 postcheck 가 전부 검사 (D2-0048·0061)
# ── 평가·오염 ──
[types.bench_candidates]       # derive·synth --split bench 만 생산, pbench 만 소비. 문항마다 item_origin ∈ {human, derived, generated} + record_source ∈ {human, synthetic}(기록 본문의 출처)
[types.id_registry]            # 보존분 ID (판례일련번호·정규화 사건번호·원심 사건번호·doc_id), 판(v0 메타 / v0.1 본문 의존 추가 / v1 최종)
[types.eval_suite]             # 문항{id, item_origin, record_source, reviewed_by?} + 분할 + tier{easy,main,final_aux,final_heldout} + 채점 규칙 + 프로파일 + access(tier 표시는 최상위 `access.json` — 열 수 있는 단계·횟수는 spine 이 정함, 정본 spine.md §5.7; 노출 필드는 eval·pbench 계약) — 봉인 tier(final_aux·final_heldout)의 trace 는 sealed(집계만 노출)
[types.blocklist]              # 2층: id 층 + 파생 층(Q/A/P, 판정식 판, n-gram 단위)
[types.eval_results]           # §6.5 + 문항 단위 trace sidecar(eval_trace.jsonl)
[types.contam_report]  [types.ngram_index]
# ── 모델 ──
[types.tokenizer_line]         # 어휘·특수 토큰 ID 해시 (사슬 전체 일치)
[types.chat_line]              # chat template + 인자(enable_thinking 등) 해시 (sft 가 생산)
[types.checkpoint_hf]          # safetensors + config + tokenizer_line·chat_line 참조 + model_family(ckpt import 가 HF config 에서 결정적으로) — 교환 형식
[types.checkpoint_native]      ; convert_to = "checkpoint_hf"   # torch_dist / DCP / Megatron (도구 내부·track 용)
[types.checkpoint_lora]        ; convert_to = "checkpoint_hf"
[types.train_trace]  [types.rollouts]  [types.gate_eval](spine 생산)  [types.serve_bundle](eval serve 생산)
```

모든 타입에는 `provenance_class` 가 붙습니다 — 타입 기본값은 `{human, derived, synthetic}` 중 하나(ingest 계약 판 7 — 2026-10-19 적용: spine `PROVENANCE_CLASSES` 에 생성 출처 값 `llm_permitted`·`llm_assisted`·`llm_prohibited`·`unknown`·`machine_noise` 와 기록마다 다를 때의 `mixed` 를 더하고, `[[produces]] provenance_rule = record_origin` 인 QA·문서 산출물은 값을 기록에서 유도 — `docs/tools/ingest.md` §12.2. `mixed` 산출물은 pbench 가 기록 단위로 거름). pbench 의 평가 원천 입력은 `forbid = ["synthetic"]` 입니다(K8). **확장(사람 결정 D2-0084, 2026-10-17 — Q2-065; 아래 재정의로 D2-0089·0091 로 완화)**: QA 산출물의 provenance 등급을 원천 `origin_method` 에서 유도하고 금지 목록을 `synthetic + llm_permitted + llm_assisted` 로 넓힙니다 — 평가 문항 후보는 `human` 원천 QA 만, LLM 생성이 섞인 원천 QA 는 학습·few-shot 에만(계약 판 7, types.toml `qa_jsonl`·`bench_candidates` 주석). 예외는 벤치 자체가 LLM 후보로 구성된 신뢰성 벤치 하나(평가 전용 — 사람 결정 D2-0095 로 확정, 학습 금지; 벤치 카드에 별도 등급 — D2-0083 ⑤, config `qa.trustbench_exception`). **재정의(사람 결정 D2-0089, 2026-10-17)**: 평가 원천 금지 = `synthetic`·`machine_noise`·**전문가 전수 검토가 아닌 LLM 생성**(검토 없음·크라우드 검토 포함 — 학습 허용 여부와 별개)·**금지 모델 출력**(계열 목록은 config `qa.llm_generated_policy.prohibited_models`)·`unknown`(D2-0086 ② — Q2-071 닫힘). **허용 모델(`llm_permitted`)이나 모델 미상(`llm_assisted`) 생성이라도 전문가 전수 검토(QA 기록의 `review` = full·expert, 계약 판 7)를 거친 문항은 tier main 후보**이고(D2-0089 ② 의 「main·final_heldout」을 이 문단 끝의 D2-0035 「final_heldout 에 generated 금지·생성 모델 계열 분리」와 함께 지키는 해석으로 좁힘 — 조율자 결정 D2-0091 ①, 사람에게 보고) `final_heldout`·`gate_once` 에는 넣지 않으며, 벤치 카드에 「모델 초안 + 사람 검토」 로 표시하고 표본 감사 오류율이 상한(config `qa.llm_generated_policy.eval_audit_max_error_rate`)을 넘으면 강등합니다. 위 신뢰성 벤치 예외는 이 일반 규칙으로 **흡수하지 않습니다** — 이 벤치는 작업자(크라우드) 검수라 전문가 조건을 못 채우나 장부 D2-0089 의 효과 문장(「예외 없이 평가 사용」)과 사람 결정 D2-0095(평가 전용, 학습 금지 — Q2-009 닫힘)가 정본이므로, 계약 판 7 은 평가 진입 키의 자리만 정리하고 평가 대상을 바꾸지 않습니다. **원칙 9 ⑤ 「평가는 사람 저작 문항만」의 뜻**(D2-0094 ①)은 「우리 파이프라인이 생성하지 않은 문항」입니다 — 원천이 배포한 위 D2-0089 의 문항(모델 초안 + 전문가 전수 검토)은 main 안에서 human 원천 문항과 **따로 묶어 보고**하고, 생성 데이터(synth)의 효과 판정(사람 저작만 vs 생성 추가)은 **human 원천 문항만**으로 합니다. **CaseQA 의 gate 판정(G3)에는 `item_origin = derived`(구조화 필드에서 결정적으로 만든 정답)와 사람이 검수한 문항만** 쓰고, `generated` 문항은 개발·진단·보고에만 씁니다. `final_heldout` 에는 generated 를 금지하고, 학습 데이터 생성 모델 계열과 평가 문항 생성 모델 계열은 달라야 합니다(D2-0035).

### 6.2 도구 선언 (`tool.toml`) — pydantic 스키마에서 생성

```toml
[tool]
name = "cpt"
version = "0.1.0"
determinism = "nondeterministic"      # verify 규칙: deterministic → content_id 일치, 아니면 measures 허용 오차
seeded = true                         # spine 이 매 실행 seed_all(seed) 호출. seeded=true 도구는 재현성 시험(두 번 돌려 해시 동일) 대상
entry = "pmodel_cpt.cli:main"         # 문자열 → importlib(entry point 아님: 설치 안 된 도구도 pmodel next 가 보여야 함)
precheck = "pmodel_cpt.checks:precheck"   # 시작 전 전수 조사(순수 함수, --precheck-only 로 단독 실행) (D2-0048)
postcheck = "pmodel_cpt.checks:postcheck" # 종료 시 전수 조사 — 통과해야 manifest 를 씀
commands = ["train"]                 # 산출물을 만드는 도구 명령(`pmodel tool <도구> <명령>`·resolved_config 본문 `command`). 이름 문법 [a-z0-9][a-z0-9_-]*
                                     #   — resolved_config 머리 re-run 줄에 그대로 들어가 content_id 에 박히므로 공백·대문자·점 금지(spine manifest.py 가 강제)
dev_commands = []                    # 산출물을 만들지 않는 점검용 하위명령(같은 문법)
# [commands.<명령>] network = true|false   ← 명령별 네트워크 선언(생략 = false). spine 은 단계가 compute.network_stages 에 있고 **그 명령이 true 일 때만** 오프라인 env 를 뺌(AND — docs/tools/spine.md §5.22 ③).
#   표 안에는 network 키 하나만(다른 키·불리언 아닌 값·[tool].commands 에 없는 명령 이름은 로드 오류). 예: tools/ckpt/tool.toml — fetch 만 true
# engines 는 도구 안 dict 레지스트리(지연 import). 레시피에는 등록된 이름만 (D2-0042)
cache_ignore = ["log_level"]          # num_workers 는 determinism = "deterministic" 인 도구만 무시 가능. 비결정 도구는 seed 필수, 없으면 캐시 금지(D2-0031)

[engines.hf]       image = "pmodel/train-hf"
[engines.automodel] image = "pmodel/train-hf"
[engines.megatron] image = "pmodel/train-megatron"   # 나중

[[consumes]] type = "binidx"         ; role = "train" ; required = true ; carries_rights = true   # 내용이 흘러가는 parent 만 권리 전파
[[consumes]] type = "checkpoint_hf"  ; role = "init"  ; required = true ; carries_rights = true
# (blocklist·id_registry·eval_suite·tokenizer_line 같은 제어 parent 는 carries_rights = false, D2-0039 — 단 문항 문자열을 결과에 담는 eval 의 eval_suite 입력은 true, D2-0177 ⑪)
# synth: [[consumes]] type = "checkpoint_hf" ; role = "generator" ; family_must_differ_from = ["bench_generator"]  (D2-0035)
[source]     include = ["tools/cpt/src", "packages/pmodel-core/src"]   # derivation_key 의 소스 digest 범위 (D2-0031)
[[consumes]] type = "tokenizer_line" ; must_match = ["init", "train"]

[[produces]] type = "checkpoint_native" ; role = "intermediate" ; many = true
[[produces]] type = "checkpoint_native" ; role = "final"
[[produces]] type = "train_trace"
# 선택 산출물·선택 parent(D2-0060·0061, 정확한 해석 규칙의 정본은 docs/tools/spine.md §4 R1·R2):
#   [[produces]] … ; optional = true ; when = { adapter_in = "<[adapters] 의 목록 키>" }   ← 그 run 의 파라미터 adapter 가 그 목록에 들 때만 그 역할이 생김.
#       optional 과 when 은 짝. 데이터가 아니라 어댑터 이름만으로 정해지는 정적 규칙이라 레시피 outputs 키 집합 = 생기는 역할 집합을 실행 전에 검사
#   [[produces]].parents = [{ role, from, carries_rights, optional }]   ← from = 같은 실행의 다른 역할. optional = true 면 그 역할이 생겼을 때만 parent 로 적음.
#       필수 parent 인데 그 역할이 생기지 않는 어댑터가 있거나, 언제나 생기는 역할을 optional 로 두면 로드 때 문제. 같은 실행의 parents 는 resolved_config 본문
#       parents_in_run 으로 정체성에 듦(§6.6, D2-0070)
#   [adapters] implemented = […] ; reserved = […] ; <목록 키> = […]   ← 원천을 읽는 도구(ingest)의 어댑터 이름표. contract-designer 소유 절, 구현 상수는 사본이고
#       대조 시험을 둠(D2-0071 ③ — 시험은 tool-builder 몫). 어느 목록에도 없는 어댑터는 그 run 의 역할을 판정할 때(실행 전) 오류(조용히 「생기지 않음」으로 치지 않음). 예: tools/ingest/tool.toml

[edges]                               # 간선 제약 — 생산자·소비자 사이에서만 검사 (M1)
"train.seq_len" = "binidx.seq_len"

[resources]  gpus = 2 ; nodes = 1
[run]        launch = "torchrun"
[[models]]   name = "qwen3-8b-base" ; min_gpus = 2

[parameters]                          # 스키마만 (값은 레시피). pydantic extra="forbid"
phase = { enum = ["anneal", "stable", "lc"] }
lr_peak = { type = "float", required = true }
budget_tokens = { type = "int", required = true }  # 예산 단위 = tokenizer_line 토큰 (D2-0029)

[measures]  names = ["cpt.tokens_seen", "cpt.loss_final", "cpt.easy_bpb", "cpt.mfu", "cpt.wall_hours"]
[errors]    oom = { class = "resource", recovery = "batch 절반, 활성화 체크포인팅" }
            nan_loss = { class = "data", recovery = "직전 shard 격리 후 재개" }
[[strategies]] when = "replay 비율 미정" ; then = "probe 로 2점 비교" ; decision = "D2-…"
[smoke]     config = "configs/tiny.yaml" ; max_seconds = 60   # stub 엔진, 네트워크 차단. 합 ≤ 도구당 30초 × 도구 수 + 180초(D2-0491, 옛: 13개 합 ≤ 10분). tiny = 배선 검증이지 품질 주장 아님
[errors]    chat_template_missing = { class = "data", recovery = "…" }   # 실패 시 세 줄 메시지의 재료(Nemotron errors/recovery 수입, strategies/skill 은 수입 안 함)
```

### 6.3 산출물 manifest (`<artifact>/manifest.json`)

```json
{
  "content_id": "merkle:sha256:9f1c…",     // 정체성. 대상 = 디렉터리의 모든 파일 − {manifest.json, measures.json, logs/, *.tmp}, resolved_config.yaml 포함(D2-0044) — 그 파일은 해석된 값만 담고 실행 문맥은 logs/run_context.json 에(D2-0059 ①, §6.6). 리프 = 상대경로(NFC, 정렬)별 sha256, 루트 = sha256("\n".join(path\0size\0sha256)). mtime/uid 불포함
  "files": [{"path": "documents/shard_000000.jsonl.zst", "size": 1, "sha256": "…"}],   // 부분 검증·부분 재개용
  "contract_version": 1,                   // 의도적 캐시 무효화 손잡이(도구가 올림)
  "resumed_from": null,                    // 재개한 부분 산출물(output/_partial/<derivation_key>/) 의 receipt 집합 해시
  "derivation_key": "sha256:…",            // parents (role, content_id) 정렬 + params_hash + 도구·엔진 판 + contract_version + 소스 digest(tool.toml [source] include) + image + 엔진 백엔드(실행기 아님) + tokenizer_line + chat_line 해시값 + seed + resolved_config_sha256(쓸 resolved_config.yaml 바이트의 sha256, 실행 전에 계산 가능 — 아래 「정체성 입력 ⊆ 캐시 키 입력」) + manifest 규칙 판 → 캐시 (D2-0031·0044·0059). 제외: 실행기·호스트·시간·num_workers(deterministic 도구만)·logs/run_context.json. 재개는 같은 키의 부분 산출물을 이어 쓰고 resumed_from 으로 가리킴. 같은 실행의 parent 는 resolved_config_sha256 을 거쳐 들어감(본문 `parents_in_run`, 규칙 판 6); parents 가 있는데 resolved_config 가 없으면 키를 만들지 않음(D2-0070)
  "name": "cpt-qwen3-8b", "version": 3,          // 사람용 별칭 name:vN. name = 레시피 outputs 가 준 이름(아래 「산출물 이름 문법」, 예: ingest 의 law-raw), 저장 위치 output/<도구>/<name>/<content_id 앞 12자>/ (D2-0053). version 은 content_id 에 들지 않음
  "type": "checkpoint_native", "provenance_class": "derived",
  "parents": [{"role": "train", "content_id": "…"}, {"role": "init", "content_id": "…"}],
  "producer": {"tool": "cpt", "tool_version": "0.1.0", "engine": "hf",
               "engine_versions": {"torch": "…", "transformers": "…"}, "image_digest": "sha256:…", "git_sha": "…"},
  "params_hash": "sha256:…", "resolved_config": "resolved_config.yaml",
  "tokenizer_line": "…", "chat_line": null,
  "rights": {"download": "allow", "store": "allow", "train": "poc_only", "evaluate": "allow", "rag_index": "allow", "serve_output": "allow", "distribute": "deny", "serve_passage": "deny", "cross_border_process": "deny", "release_weights": "deny"},  // 행위별 권리 — sources.toml `actions` 의 행위 10개 전부(D2-0034, 뒤 셋은 D2-0102 ⑧). 값 격자 deny < poc_only < allow, 전파 = carries_rights 인 parent 들의 최솟값, 키 없음 = deny (S12, D2-0034·0039)
  "measures": "measures.json",
  "created": "…", "host": "…"
}
```

- `status` 필드는 없습니다. 승인은 §7 의 사건으로 남깁니다.
- `producer.git_sha` 는 저장소 판 표시일 뿐 정체성·캐시 키에 들지 않습니다(소스 정체성은 derivation_key 의 소스 digest). 알 수 없으면(git 밖 실행, `PMODEL_GIT_SHA` 없음) `"unknown"`.
- **정체성 입력 ⊆ 캐시 키 입력**(D2-0059): content_id 에 들어가는 것 중 산출 내용이 아닌 것은 resolved_config.yaml 하나이고, 그 파일 바이트의 sha256(`resolved_config_sha256`)을 derivation_key 입력에 넣습니다(머리·본문이 모두 실행 전에 확정되므로 캐시 조회 전에 계산할 수 있고, 본문에 cache_ignore 키가 없으므로 예외가 없음). 그래서 resolved_config 본문의 어떤 값(params 밖의 `source_review` 포함)이 바뀌어도 새 derivation_key → 새 산출물이고, 옛 산출물이 캐시로 재사용되지 않습니다. 반대로 실행 문맥(argv·dotlist·레시피 파일 경로/sha256·pmodel-core 판·층 표기 origin·기계 경로·호스트·시간)은 **둘 다에 들지 않고** `logs/run_context.json` 에만 남습니다 — 다른 기계·다른 출력 루트·다른 명령 줄로 돌려도 같은 내용이면 같은 content_id(재현성, D2-0059 ①).
- **content_id 하나에 derivation_key 가 여럿일 때**: 도구 코드·판이 바뀐 실행이 이미 있는 산출물과 같은 내용을 내면(같은 content_id) 그 자리의 manifest 는 그대로 두므로, manifest 의 `derivation_key` 는 **처음 만든 실행의 키**입니다. 그 뒤의 키들은 `output/_index/by-key` 포인터(§7 「산출물 저장소」)가 같은 산출물을 가리키게 해 캐시 조회가 맞게 합니다 — spine `keyindex.py` 구현 완료, ingest 회차 3 에서 도구에 적용(2026-10-16).
- **같은 내용, 다른 parents(계보 ⊆ 정체성, manifest 규칙 판 6, D2-0070)**: manifest `parents` 의 모든 항목은 정체성(content_id·derivation_key) 안에 있어야 합니다(포함 방향은 §6.6 의 교차 검사). 다른 도구의 parent 는 §6.6 의 art 참조 `{ref, content_id, path}` 로 이미 resolved_config 에 박혀 있고, **같은 실행 안의 parent(예: ingest 의 raw → text → qa)는 resolved_config 본문의 닫힌 키 `parents_in_run`(역할 → content_id, 없으면 빈 객체 — 키 이름·검사의 정본은 `docs/tools/spine.md`)** 으로 적습니다. 그래서 parent 가 바뀌면 자식 내용이 같아도 새 산출물이 생기고, 같은 content_id 에 정착하면서 처음 manifest 의 parents 가 옛 산출물을 가리키는 일이 없습니다(회차 3 의 016 qa 결함). merkle 바이트 규칙·manifest 불변·은퇴 가드는 그대로입니다. 버린 선택지: 손으로 은퇴·재생성(다시 생김), 정착 때 manifest parents 갱신(불변·재현성 위반).
- **산출물 이름 문법(하나, D2-0059 설계 범위)**: 이름 = `[a-z0-9][a-z0-9-]*`(소문자 ASCII·숫자·하이픈). 슬래시·밑줄·대문자는 금지이고 점은 갈래 구분에만 씁니다 — 갈래(§6.6 `variants`)가 있으면 저장 이름 = `<name>.<variant>`(variant 도 같은 문법, 점은 정확히 하나). 원천 키의 `_` 는 산출물 이름에서 `-` 로 씁니다(예 원천 `aihub_criminal` → `aihub-criminal-raw`). 도구 이름(`output/<도구>/`)도 같은 문법(갈래 없음). 그래서 `output/` 의 밑줄 접두 디렉터리(`_runs`·`_partial`·`_index`·`_registry`·`_retired`, D2-0053·D2-0071 ⑤)와 겹치지 않습니다. 이 문법을 spine 의 이름 검사(`pmodel_core/manifest.py` 의 `check_name`·`check_tool_name`)가 강제합니다.
- **판 번호와 은퇴(D2-0059 ⑤)**: `version`(name:vN)은 이름 디렉터리의 덧붙이기 전용 장부 `output/<도구>/<name>/_versions.jsonl` 이 매기고, 번호를 매기기 전에 장부에 없는 남은 산출물을 장부에 옮겨 적습니다. 낡은 규칙 판·계약 판으로 만든 산출물은 **은퇴**(그 `<id>/` 디렉터리를 `output/_retired/<도구>/<이름>/` 로 **이동**, 최종 삭제는 사람 — D2-0062 ③·D2-0071 ⑤)할 수 있고, 장부 줄은 지우지 않아 그 번호를 다른 내용에 다시 주지 않습니다(v<N> 불변, §6.6). 은퇴는 산출물을 고치는 일이 아니라 저장소에서 빼는 일이고 도구가 하지 않습니다(D2-0048 — 사람 또는 spine 명령). 은퇴할 산출물을 parent 로 가리키는 산출물이 남아 있으면 은퇴하지 않습니다(계보가 끊김) — 함께 은퇴하거나 그대로 둡니다. 이 가드는 **spine 이 집행**합니다: 은퇴는 spine 의 은퇴 점검(같은 output 안의 모든 manifest `parents` 를 훑어 대상을 가리키는 산출물을 보고)을 통과한 것만 옮기고, spine 명령이 생기기 전에 사람이 옮길 때도 그 점검(`uv run --offline python -m pmodel_core.retire <산출물 디렉터리>`)을 먼저 돌립니다. 정확한 장부 규칙의 정본은 `docs/tools/spine.md` 「version」. **은퇴 점검(`pmodel_core.retire`)은 대상이 `_runs/<단계>/<원천>/status.json` 이 가리키는 「지금 쓰는 산출물」이면 옮기지 않는다(끝 코드 4; 사람이 `--allow-current` 로 명시적으로 허용할 때만 통과, 그때도 자식이 있으면 1). 이미 `_retired/` 에 있는 자리를 주면 끝 코드 3(되살리는 명령을 보여 줌). 판정 순서: `_retired` 자리 → 입력 오류 2 → 지금 쓰는 산출물 4 → 통과 0 → 이미 은퇴 3 → 자식 있음 1(D2-0074 ②).**
- 쓰기 규약(S4): `output/_tmp-<uuid>/` 에 쓰고(같은 파일시스템이라 rename 이 원자적), **manifest 를 마지막에** 쓴 뒤 rename 합니다. manifest 가 없는 디렉터리는 존재하지 않는 것으로 봅니다.

### 6.4 tokenizer_line · chat_line · 간선 제약 (M1·M2)

- **tokenizer_line** = `sha256(정규화된 tokenizer.json semantics ∥ 정렬된 special_token_ids ∥ probe 문자열 인코딩)`. OLMo-core `nn/hf/tokenizer.py`(`PROBES`·`_semantics`·`tokenizer-export-audit.json`)를 이식하고 probe 에 **한글·한자·전각 구두점·이모지**를 더합니다(유일한 실제 선례, D2-0045). mix·cpt·sft·rl·ckpt 가 같은 값을 써야 하며 바꾸면 실행 전에 막습니다. `checkpoint_hf` 에 `tokenizer-audit.json` 을 동봉합니다.
- **chat_line** = `sha256(chat_template 문자열 ∥ canonical json(kwargs: 생각 끄는 인자 — 이름은 모델 등록부 `thinking` 선언에서, 예 Qwen 의 enable_thinking…) ∥ render 규칙 버전)`(D2-0383 ② — types.toml 의 닫힌 키 일반화는 구현 회차, docs/tools/ckpt.md §12.3); `plain_render`(T4)는 `render_mode=plain` 으로 별개 라인. **SFT 의 assistant 마스크는 `{% generation %}` 블록이 있는 템플릿만 허용**(Qwen3 처럼 이전 think 블록을 지우는 템플릿은 prefix 산술이 깨짐 — Automodel·Megatron-Bridge 가 같은 우선순위). `ckpt import` 가 베이스 것을 만들고, sft 가 새로 생산합니다. `ckpt merge` 의 chat vector 는 입력 라인을 parents 로 기록합니다. eval·select 는 서로 다른 라인을 비교하는 것이 정상이므로 예외입니다.
- **seq_len·pack_size**: 생산자와 소비자 사이의 간선 제약으로만 검사합니다. 그래서 단계마다 길이가 달라도 됩니다.
- `ckpt import` 가 후보마다 checkpoint_hf + tokenizer_line + chat_line + fertility 를 만듭니다. 베이스 선정은 그중 하나를 승격하는 일입니다.

### 6.5 eval_results (E9)

다음은 **필수**입니다.

- 문항 ID(id_registry 와 연결)
- 프롬프트 렌더 해시
- chat_line
- 생성 설정
- 하네스 판
- eval_suite content_id
- 조건(닫힌 책 / 퓨샷 / 근거 제공 — RAG + 인덱스 content_id 는 D2-0204 로 이 과제에서 쓰지 않음)
- ~~심사 모델(checkpoint 참조)~~ → 사람 결정 D2-0384(채점은 전부 규칙 — LLM 심사를 쓰지 않음)
- 시드별 점수
- 문항별 정오와 logprob

**형식(D2-0047)**: NeMo Evaluator(nel) `results.jsonl` 의 **상위호환** — 한 줄에 nel 필수 `problem_idx, reward, repeat` + 우리 `item_id, native_id, prompt(렌더 문자열, 항상 저장), prompt_hash, chat_line, gen_config{temperature, top_p, max_tokens, seed}, condition{closed|fewshot|rag, index_content_id?}, model_output[{continuation, sum_logits, num_tokens, is_greedy}](olmes 형식; API 백엔드면 null), scoring_details.judge{judge_model(content_id), judge_tokens, latency_ms, swap_score?}(LLM 심사를 쓰지 않으므로 늘 비움 — D2-0384, nel 상위호환 자리만), expected_answer, extracted_answer, metadata.category`. 번들 `eval-<ts>.json` 은 nel `EvalBundle` 에 `derivation_key, eval_suite_content_id, harness_version, seeds[]` 를 더한 것. 집계 규칙은 eval_suite 가 지정(분수/이진 자동 판별 금지), CI 는 bootstrap(n=10,000, 시드 기록) + 짝 검정(McNemar·permutation), 임계에 걸치면 INDETERMINATE. `eval_trace.jsonl` 은 append-only StepLog(첫 줄 `{_type:"meta", derivation_key}`, 매 줄 fsync 옵션, 손상 줄 skip, `(problem_idx, repeat)` last-write-wins). `contam_report` 는 decon 리포트 필드 + `doc_id` 조인, n-gram 은 UAX#29/음절(tiktoken 은 한국어를 조각냄).

eval 은 **문항 단위로 재개**합니다. 재개한 결과는 같은 derivation_key 의 부분 산출물을 이어 써서 완성되며, 부분 산출물은 parents 가 아니라 `resumed_from` 으로 가리킵니다(키가 바뀌지 않게, D2-0031). 형식은 NeMo Evaluator 의 `results.jsonl` 과 호환되게 합니다.

### 6.6 설정 해석 (S8, D2-0042)

- **정본은 도구마다 pydantic v2 모델 하나**(`extra="forbid"`, `frozen=True`, 중첩 모델도 전부 forbid). `tool.toml [parameters]` 는 `model_json_schema()` 에서 생성하고 CI 가 round-trip 일치를 검사합니다. 기본값은 이 모델의 필드에만 둡니다(세 곳 복제 금지).
- **제거·개명된 키**는 `pmodel_core/outdated.py` 하나에 모아 **스키마 검증 전에** 거부하고, 메시지에 이주 방법을 적습니다. 테스트: shipped 레시피 전부 통과, 모든 도구 entrypoint 가 이를 먼저 호출.
- **코드 참조 금지**: 레시피에 `_target_` 같은 import 경로를 쓰지 않습니다. `engine = "hf"`, `model = "qwen3-8b-base"` 처럼 **도구가 등록한 이름**만 쓰고 도구가 이름→구현을 맵핑합니다(공급망 위험, Megatron-Bridge 의 allowlist 패치 교훈).
- **사람이 관리하는 값은 한 파일에**(D2-0049, 사람 지시): `recipes/police/config.yaml` 이 **시작부터 끝까지 사람이 고를 수 있는 모든 설정값**과 그 추천값을 담습니다(과제 범위·하드웨어·원천 사용·선별 기준·변환·보존분·기준점·베이스 모델·CPT·합성·중단 규칙·SFT/RL·평가·시연·사람·일정). 키마다 「추천·대안·근거(D2 번호)」 주석이 있고, 바꿀 수 없는 고정 규칙은 `fixed:` 절에 표시만 합니다. 사용자는 바꾸고 싶은 키만 `config.local.yaml`(git 제외)에 적습니다 — 없는 키·오타는 거부, 값이 없으면 추천값. 세부 구현값(샤드 크기, 워커 수, 캐시 경로 등)은 이 파일에 **없고** 도구가 스스로 정합니다. `pmodel show config` 가 추천값과 다른 항목만 보여 주고, `pmodel decide` 에서 값을 바꾸면 config.local.yaml 에 쓰고 결정 기록을 남깁니다.
- **해석 순서(고정)**: ① 도구 pydantic 기본값(구현값) → ② `config.yaml`(추천값) → ③ `config.local.yaml`(사용자 변경분) → ④ `recipe.yaml` 단계 배선(`tiny extends default` 한 단계, 값은 config 키 참조; dict 재귀 병합, list·스칼라 치환; 삭제는 `~key`) → ⑤ CLI dotlist(개발용 `pmodel tool` 에서만) → ⑥ `${art:<ref>,<field>}` 해석(유일한 해석기) → ⑦ pydantic 검증 → ⑧ `resolved_config.yaml` 저장(해석된 값) + 어느 층에서 온 값인지 `origin` 표기는 `logs/run_context.json` 에(D2-0059 ①: 같은 값을 config.local.yaml 에 적었다는 이유로 content_id 가 갈리지 않게).
- **설정값 안의 환경변수 치환 금지**(레시피·config·sources.toml 에 `${HOME}` 같은 것을 쓰지 않음). 기계별 경로·엔진 프로파일은 `pmodel.toml`(git 밖)에만 — 엔진 프로파일 `[profile] extends` 한 단계는 계획이고 지금 pmodel.toml 의 허용 키는 `corpus_dir`·`output_dir`·`work_dir`·`recipe` 뿐(docs/tools/spine.md). **경로 루트 셋은 예외가 아니라 다른 일입니다**: corpus·output·work 루트는 인자 → `PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK` → `pmodel.toml`(위치는 `PMODEL_CONFIG` 또는 위로 탐색) → pmodel.toml 옆 기본 디렉터리 순으로 **찾을** 뿐 값을 치환하지 않고, 찾은 루트는 params·resolved_config·content_id·derivation_key 어디에도 들지 않고 `logs/run_context.json` 에 출처와 함께 남습니다(찾는 규칙의 정본 `docs/tools/spine.md`). 비밀은 설정에 **변수 이름만**(`api_key_env = "GEMINI_API_KEY"`), 표시·manifest·events·run_context 에서 `KEY/TOKEN/SECRET/PASSWORD` 가 든 값은 가립니다.
- **산출물 참조** `art://<도구>/<name>@<alias>`(문법 정본 `docs/tools/spine.md` §5.3): alias 는 `v<N>`(불변) 또는 승격 별칭(`approved`, `gate_passed`)만, **`latest` 금지**. 해석 시점은 「단계 시작」이고 결과 content_id 를 resolved_config 에 고정합니다. `${art:<ref>,<field>}` 로 산출물의 값(`seq_len`·`pack_size` 같은 간선 값은 manifest 필드가 아니므로 measures 로 — `measures.<이름>`, 필드 규칙의 정본 spine.md §5.3)을 끌어와 간선 제약(§6.4)을 레시피에서 묶습니다.
- **`resolved_config.yaml`**(D2-0042·0044·0059): content_id 에 들어가므로 **실행 전에 확정되는 해석된 값만** 담습니다. write-once, resume 시 보존. 머리 세 줄 + 키 정렬 JSON 본문(YAML 1.2 의 부분집합, stdlib 로 다시 읽음).
  - **머리**: 본문에서만 나오는 고정 주석 세 줄 — `# pmodel resolved_config (manifest rules <N>)`, `# re-run: pmodel tool <tool> <command> -c resolved_config.yaml`(D2-0042 의 재실행 머리, `<tool>`·`<command>` 는 본문 값), `# tool: ["<도구>", "<판>"]`. 재실행 줄은 **운영 명령 `pmodel run <단계>` 가 아니라 개발용 `pmodel tool`** 의 꼴입니다 — `pmodel run` 은 레시피 이름(`pmodel.toml` 의 `recipe`)을 따라 단계 전체를 다시 해석하고 `--recipe` 를 받지 않으며(§5.3), 산출물 하나를 그 resolved_config 만으로 다시 만드는 일은 도구 하나·명령 하나를 고정 값으로 부르는 일이기 때문입니다. 이 꼴은 spine CLI 가 생겨도 바뀌지 않고, spine 이 생기기 전에는 도구 단독 명령(`python -m pmodel_<도구> <명령> --params resolved_config.yaml` — 실제로 도는 명령은 `logs/run_context.json` 의 `re_run`)이 같은 일을 합니다. argv·dotlist·레시피 파일 경로/sha256·pmodel-core 판·호스트·시간·기계별 절대경로는 **쓰지 않고** `logs/run_context.json` 으로 옮깁니다(D2-0059 ①). 머리를 남기는 이유: 파일 하나만 받아도 무엇을 어떻게 다시 돌리는지 보이고(D2-0042), 세 줄 모두 규칙 판·본문의 함수라 같은 내용이면 같은 바이트가 되어 content_id 를 흔들지 않습니다. 머리를 「content_id 밖 주석」으로 두는 안은 버렸습니다 — 파일 바이트와 정체성 대상이 갈라져 `files[]` 의 sha256 이 파일과 맞지 않게 됩니다.
  - **본문**: 해석 완료 `model_dump(mode="json")` 에서 `cache_ignore` 키(예 `log_level`·`num_workers`)를 뺀 것 — 결과에 영향 없는 값이 정체성을 가르지 않게. art 참조는 `{ref, content_id, path}` 셋 다이고 path 는 `<output>/…` 꼴.
  - **본문의 최상위 키(닫힌 목록, 그 밖의 키는 거부)**: 필수 `tool`·`tool_version`·`role`·`command`·`contract_version`·`params`·`params_hash_excludes`(= tool.toml `cache_ignore`)·`parents_in_run`(규칙 판 6, D2-0070 — 같은 실행 안의 parent 역할 → content_id, 없으면 빈 객체. 모양 `{<역할>: "merkle:sha256:<64hex>"}`. 교차 검사는 양방향 포함: `parents_in_run` 의 항목은 모두 manifest `parents` 에 있고, manifest `parents` 의 항목은 모두 `parents_in_run` 이거나 params 안 art 참조의 content_id 다 — 「같음」이 아닌 까닭은 parent 가 아닌 art 참조를 parents 에 적도록 강제하지 않기 위해. 규칙 판 5 이하의 resolved_config 는 거부; 키 이름·검사의 정본은 `docs/tools/spine.md` 「규칙 판 6」). 선택 `source_review: {source, pending_human_decision, basis}` — sources.toml 원천 항목의 권리 확정 여부이고 **원천을 읽는 도구(ingest)는 필수**, 그 밖의 도구는 두지 않음. 재실행 방법(옛 `re_run_tool`)·층 표기(`origin`)는 본문에 두지 않습니다(앞은 머리 re-run 줄과 run_context 의 `re_run`, 뒤는 run_context).
  - **`logs/run_context.json`**(content_id·derivation_key 밖, 산출물 디렉터리 안에 write-once 로 남음): 필수 `argv`(실제 명령 줄 그대로, 비밀 가림)·`recipe: {path, sha256}`(레시피 없이 돌았으면 null)·**`origin`**(파라미터 점 경로 → 온 층: `tool_default`·`config`·`config_local`·`recipe`·`dotlist`·`art`, 설정 해석을 거치지 않은 도구 단독 실행 `--params` 는 `params_file`. `source_entry` 로 sources.toml 원천 항목에서 옮긴 값(`source`·`adapter`·`inputs`·`rights`·`id_fields`·`attachments`·`join`, QA 원천은 `origin_method`·`qa_id_fields`·`out_of_scope_subsets` 도, `origin_method = llm_permitted` 인 원천은 `origin_model` 도 — ingest 계약 판 6, spine.md §4 R3)은 그것을 끌어온 배선이 recipe 의 run 이므로 `recipe` — sources.toml 은 따로 층이 아니라 레시피의 부속 파일입니다)·`paths`(`corpus_dir`·`output_dir`·`work_dir` → `{path(절대경로), origin}`, origin 은 닫힌 네 값 `인자`·`env`·`pmodel.toml`·`기본값` 중 하나로 시작하고 뒤는 비거나 공백·`(` 로 시작하는 사람용 설명 — 쓰는 함수가 검사)·`re_run`(이 판에서 실제로 도는 재실행 명령 — spine 이 없으면 도구 단독 명령)·`host`(쓰는 함수가 자동). 선택(없으면 적지 않음): `dotlist`·`pmodel_core`·`params_ignored`(본문에서 뺀 cache_ignore 키의 값)·`started`·`finished`. 단독 postcheck 처럼 원천 루트가 필요한 도구는 `paths` 를 읽고, 낡았으면(산출물을 옮김) 인자로 덮습니다. 쓰는 함수의 정본은 `pmodel_core/manifest.py`(`write_run_context`, docs/tools/spine.md).
  - **params_hash 는 정규화본**(sort_keys, None 제거, cache_ignore 제외 — corpus_dir·output_dir 기준 상대경로로 적힌 입력(입력 glob 등)은 파라미터이므로 들어감)에서 계산하고, 「params_hash 에 들어간 모든 필드는 도구 코드가 읽는다」를 정적 시험으로 검사합니다. 본문의 params 밖 키는 params_hash 밖이지만 content_id 와 derivation_key 에는 들어갑니다(§6.3 「정체성 입력 ⊆ 캐시 키 입력」).
- **갈래·시드**: `variants:` 리스트(이름 + params 패치) × `seeds:` 축. 그리드 sweep 문법은 두지 않습니다. 각 변형은 별도 산출물이고 이름은 `<name>.<variant>` 입니다(산출물 이름과 갈래 이름은 `[a-z0-9][a-z0-9-]*` 라 점이 들어가지 않으므로 거꾸로 풀 수 있음, 저장 위치 `output/<도구>/<name>.<variant>/<id>/`). 레시피 `outputs` 는 템플릿 없이 `<name>` 만 적고, `.<variant>` 는 spine 이 붙이는 고정 규칙입니다.
- **레시피 단계 배선(v1 초안)**: 단계는 `stages.<단계>: {tool, command, runs: [...]}` 이고, run 하나 = 도구 실행 하나입니다. run 의 키는 `id`, `enabled_by`(config 점 경로 — 실행 값은 둘 — `true` 면 실행, `"register_only"` 면 실행하되 spine 이 도구 파라미터 `register_only = true` 를 넣음(도구 `[parameters]` 에 없으면 레시피 오류, 레시피가 직접 주면 오류); 그 밖의 값(`false`·`partial`·`cpt_subsample` 등)은 건너뜀 — ingest 계약 판 7, `docs/tools/ingest.md` §12.8 ③·`docs/tools/spine.md` §4 R6), `source_entry`(sources.toml 원천 키 — spine 이 위치·어댑터·권리·`id_fields`·`attachments`·`join`(QA 원천은 `origin_method`·`qa_id_fields`·`out_of_scope_subsets` 도, D2-0061; `llm_permitted`·`llm_prohibited` 원천은 `origin_model` 도, D2-0071 ④; 계약 판 7 은 `review`·`origin_parts`·`third_party_excerpt`·`register_only_subsets`·`split_index` 도) 을 도구 파라미터로 옮기고, 원천 항목의 `pending_human_decision` 은 resolved_config 의 `source_review: {source, pending_human_decision, basis}` 로 기록해 `pmodel status` 에 「권리 미결」 경고로 띄움 — 실행을 막지는 않음), `params_from_config`(파라미터 → config 점 경로), `outputs`(역할 → 산출물 이름, 템플릿 없음 — 키 집합 = 그 run 에서 생기는 역할 집합. 어댑터에 따라 생기지 않는 산출물은 tool.toml `[[produces]] optional`·`when` 이 정함, `docs/tools/spine.md` §4)입니다. 값 참조는 문자열 치환이 아니라 이 구조로만 합니다(해석기는 `${art:…}` 하나). `project.purpose = deploy` 인데 원천 권리에 poc_only 가 있으면 spine 이 그 run 을 막습니다. 예: `recipes/police/recipe.yaml` 의 `register`. **P0 spine 계약이 더한 키**(정본 `docs/tools/spine.md` §5.2): 단계 수준 `kind`(report | serve — 철회 차단 경로)·`opens_sealed`(final_aux | final_heldout — 봉인 tier 를 여는 단계, 둘 다 report 단계만 — D2-0428), run 수준 `consumes`(역할 → `art://<도구>/<이름>@<별칭>`)·`params_from_art`(파라미터 → `${art:<참조>,<필드>}`).
- 레시피 CI: shipped 레시피 전부 pydantic 통과, tool.toml↔스키마 일치, consumes/produces 타입이 types.toml 에 존재·id 유일, outdated 게이트, tiny smoke.

#### 6.6.1 설정 두 묶음 — 「연구 재현」과 「기관 운영」 (구조안, 사람 결정 D2-0162 ⑩ · 조율자 D2-0165 ⑩)

> **지금은 구조안입니다.** 묶음 파일·로더·표시는 아직 없고 spine 회차 안건입니다(게시판 25번). 아래는 그 회차가 지을 모양입니다.

연구 실험과 기관 운영이 한 설정에 섞이면, 운영자가 받아 돌릴 때 연구용 갈래 전부(대조 갈래·생성 비교·사전 등록 서명)를 그대로 타고, 연구의 공정성 규칙(전체 파라미터 학습만 — D2-0127 ②)이 작은 GPU 기관을 막습니다(원칙 5·7). 그래서 설정을 두 묶음으로 나눕니다.

| 묶음 | 파일 | 무엇 | 결과의 지위 |
|---|---|---|---|
| **연구 재현**(기본) | `recipes/police/config.yaml` — 지금 값 그대로 | 대조 갈래 전부(`experiments`), 전체 파라미터 학습만(`base_model.training_method: full`), 분석 계획 고정(D2-0420 — 옛 「사전 등록·판정 시험」) | 논문 결과와 같은 절차 |
| **기관 운영** | `recipes/police/profiles/operations.yaml` — **아직 없음** | config.yaml 위에 덮는 키만 담음. 예: `experiments.arms` 는 B1 경로 + 평가만, `synth` 생성 끔, `base_model.training_method` 에 `lora` 허용, 등록부의 작은 모델 허용 | **「연구 결과와 비교 불가」** — 산출물 manifest 에 묶음 이름을 남기고, 연구 묶음의 결과와 비교·승격하지 못하게 막고, 보고서에 그 문장을 넣음 |

- **적용 순서**: §6.6 해석 순서의 ② `config.yaml` 과 ③ `config.local.yaml` 사이에 묶음 파일 한 층을 둡니다(config.yaml → 묶음 → config.local.yaml). 묶음에도 없는 키는 쓸 수 없습니다(오타 거부 규칙 그대로). 묶음을 고르는 방법(예: `pmodel.toml` 의 키 또는 명령 줄)은 **spine 회차에서 정합니다.**
- **운영 묶음에서 빠지는 사람 시간**(운영자 안내서에 적을 것):

| 사람 일 | 연구 재현 | 기관 운영 |
|---|---|---|
| 분석 계획 고정 서명(D2-0420 — 옛 `stop_rule.preregistration` 두 번의 사전 등록) | 있음(학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전)) | 없음 — 고정된 분석 계획을 그대로 씀 |
| ~~외부 통계 검토 1회~~(D2-0420: 판정·작동특성이 없어져 필요 없음) | — | — |
| 생성 검사기 보정·두 번째 검수자 겹쳐 읽기(`synth.run_guards`·`people.second_reviewer`) | 있음(B1 레시피의 재서술·생성 QA — D2-0210) | 없음 — 생성 끔(운영 묶음의 CPT 는 원문 + 규칙 QA 로 돎 — 결과에 「연구 결과와 비교 불가」 표시) |
| 평가 표본 감사·라벨 확인(`holdout.human_time_budget_person_days`·`pmodel label`) | 있음 | 있음(법률 판단이 가능한 검수자 필요) |

- 고정 규칙(`fixed:` 절 — OCR 전용 PDF 제외, ~~판정 시험 1회~~(D2-0420: 판정 시험 없음 — 봉인 평가는 최종 보고 1회), 에이전트 없음 등)은 두 묶음 모두에 그대로 적용합니다. 운영 묶음이 바꿀 수 있는 키의 닫힌 목록은 spine 회차가 정합니다.

### 6.7 쪽 경계 보존 (D2-0019)

PDF·HWP 를 추출할 때 **쪽 경계 정보를 잃지 않습니다.** 근거 인용(답변의 「○○규칙 별표 1, 3쪽」), 추출 오류의 원본 대조, 쪽 단위 품질 판정(스캔 쪽 제외), 쪽을 넘는 표 보정에 필요하기 때문입니다.

| 단계 | 하는 일 |
|---|---|
| **pdf2md** (MinerU 4.0.12) | 출력 middle JSON(`docvortex.middle` 2.0 스키마 — 쪽 번호 키 `page_idx` 는 그대로)의 `page_idx` 로 쪽마다 표식 `<!-- page: N label="…" -->` 을 넣고, 레코드 안 `page_map` 배열에 쪽별 글자 범위를 씁니다(D2-0173 ②). 블록마다 쪽 번호와 좌표를 남기고, 머리말·꼬리말·쪽 번호·각주는 본문 사이에 끼우지 않고 쪽 끝 「쪽 부속」 칸에 역할을 붙여 둡니다(제거 판단은 prep — v1 은 이것이 문장 한가운데 끼어 3만 곳이 깨졌음, `work/research/2026-10-23_v1_pdf_conversion/REPORT.md` §0). 머리말·꼬리말에서 인쇄된 쪽 번호를 찾으면 `label` 로 남깁니다(물리 쪽과 다를 수 있음). 줄끝은 위치만 기록합니다(D2-0163 ⑥). 띄어쓰기 재추출(pypdfium2 — D2-0174 ⑤)도 쪽 단위로 해서 같은 형식을 씁니다. MinerU 4.0 은 수식·표 인식을 켜고 끄는 옵션이 없으므로, 그 블록의 글자도 텍스트층 대조(§4 pdf2md 행)로만 거릅니다 |
| **hwp2md** (rhwp) | 원천 문단과 rhwp 의 쪽 배치로 같은 표식·`page_map` 을 만듭니다(쪽별 Markdown 의 조판 줄바꿈은 쓰지 않음 — `docs/tools/hwp2md.md` §3.2). HWP 는 조판 결과의 쪽이므로 한컴오피스 화면 쪽과 다를 수 있다는 점을 `page_basis = "rhwp-layout"` 으로 기록합니다. XLSX 는 시트를 쪽으로(`xlsx-sheet`), DOCX 는 쪽 없음(`none`) |
| **prep** | 정제 중 글자가 지워지거나 바뀌어도 **위치 대응표(offset map)** 로 쪽 범위를 따라가 `page_spans` 로 남깁니다. 쪽 표식 자체는 학습 본문에서 뺍니다(CPT 에 표식 문자열이 섞이지 않게) |
| **하류** | mix 는 쪽 정보를 학습 데이터에 넣지 않지만 계보로 남기고, 검색 색인(서비스용 검색 — 이 과제 밖, 나중 과제, D2-0204 ④)이 생기면 청크마다 `{source_id, page}` 를 붙여 인용에 씁니다 |

**쪽 정보를 필터링에 적극적으로 씁니다** (D2-0020). 걸러낼 부분은 대개 「쪽」 단위로 나타나므로, prep 은 문서를 쪽 단위로 먼저 분류한 뒤 걸러냅니다.

| 걸러낼 대상 | 쪽 정보로 찾는 단서 | 처리 |
|---|---|---|
| **표지·간지** | 첫 1~2쪽, 글자 수가 매우 적음, 제목·저자·기관명·발행일만 있음 | 쪽 통째로 제외(메타데이터로만 보관) |
| **목차·그림/표 목차** | 앞쪽, 「목차·차례·Contents」 표제, 줄 끝 쪽 번호 비율이 높음(「…… 12」) | 쪽 통째로 제외 |
| **참고문헌·부록 목록** | 뒤쪽, 「참고문헌·References·Bibliography」 표제 이후 연속 구간, 연도·권호·DOI 패턴 밀도 | 표제 쪽부터 끝(또는 다음 본문 표제)까지 제외 |
| **영문 초록·저자 소개·투고 정보** | 마지막 1~3쪽, 언어 전환(한국어 → 영어), 「Abstract·Key words·투고일·심사일」 | 해당 구간 제외(국문 초록은 메타데이터와 겹치므로 문서별 규칙으로) |
| **머리말·꼬리말·쪽 번호** | 여러 쪽에서 같은 자리(맨 위·맨 아래 줄)에 반복되는 문자열 | 반복 줄 제거. 인쇄 쪽 번호는 `label` 로 옮김 |
| **빈 쪽·스캔 쪽·깨진 쪽** | 쪽별 글자 수, 깨진 글자 비율, 한글 비율 | 쪽 단위로 제외(문서 전체를 버리지 않음). OCR 은 하지 않음. 단 **파일 전체가 OCR 로만 추출 가능하면 파일을 100% 제외**(D2-0022) |
| **서식(별지) 쪽** | 칸 채우기용 빈 표·밑줄 비율이 높고 문장이 거의 없음 | 학습에서는 제외, 참고용(합성 사건기록 틀)으로 표시 |
| **신구조문대비표·개정문** | 표제, 두 칸 대비 표 | 학습에서 제외(본문과 중복) |

- 쪽 분류 결과는 `page_map` 의 각 쪽에 `page_role ∈ {cover, toc, body, references, appendix, abstract_en, author_info, form, blank, scanned, …}` 로 남깁니다. 어떤 쪽을 왜 뺐는지 되짚을 수 있습니다.
- 쪽 역할별 글자 비율(본문 비율)을 문서의 품질 지표로 씁니다. 본문 비율이 아주 낮은 문서는 품질 구간을 낮춥니다.
- 쪽 경계와 내용이 어긋나는 경우(참고문헌이 본문 쪽 중간에서 시작)는 표제 위치를 기준으로 쪽 안에서 자르고, 자른 위치를 기록합니다.
- 규칙의 출발점: KCI 스캔(2026-10-15)에서 앞 3쪽·마지막 쪽 텍스트로 비논문 유형과 짧은 문서를 걸러낸 방식, v1 정제의 머리말·꼬리말·쪽 번호 제거 규칙.

- **인용과 정본의 구분**(D2-0029): 인용 문자열에는 `page_basis`(예: `rhwp-layout`, `pdf-physical`)를 함께 넣습니다. 인쇄 쪽 번호는 한컴·PDF label 과 맞춘 표본 회귀를 통과하기 전에는 단정하지 않습니다. 용어는 **추출 정본**(학습·색인에 쓰는 텍스트, 예: HWP)과 **법적 정본**(사용자가 확인할 원문, 예: law.go.kr·관보)으로 나눕니다.
- **쪽 역할 규칙은 채널별입니다**: 판례·법령 JSON 에는 PDF 쪽 규칙을 적용하지 않습니다. 행정규칙은 조문 트리(`export-structure`)를 본문으로 두고, 별표는 `export-tables` 격자를 유지합니다. 별표 표(범칙금 등)는 서식으로 판정하지 않는 시험을 둡니다.
- **쪽을 넘는 표**: 쪽 경계에서 끊긴 표는 이어 붙이되, 각 행이 어느 쪽에서 왔는지 `page_map` 에 남깁니다.
- **검사**: 변환 결과마다 「표식 수 = 원본 쪽수 − 제외 쪽, 1부터 오름차순」(`page_marker_check`)을 확인하고, 어기면 그 문서를 실패로 둡니다(v1 은 산출 전체에서 쪽 표식이 0 이었음 — 위 보고서 §0). 2단 쪽의 읽기 순서 전환 수(`column_switches`)·텍스트층에 없는 글자 비율(`not_in_text_layer`)도 쪽마다 measure 로 냅니다(세부 문턱은 pdf2md 계약).
- **순서**: 전체 변환 전 파일럿(KCI·매뉴얼·교재 — 표본 수는 config `convert.pdf_pilot`)에서 두 등급을 비교 → 사람에게 보고 → 전체(사람 결정 D2-0163 ⑦·원칙 10).

### 6.8 텍스트 통일 — 모든 원천은 `text_jsonl` 의 「경량 Markdown 방언 v1」로 (D2-0052)

통일의 단위는 **Markdown 파일이 아니라 `text_jsonl` 의 `text` 필드**입니다. `md_docs` 는 PDF·HWP 처럼 쪽이 있는 이진 문서의 **중간 산출물**일 뿐이고, 이미 텍스트인 원천은 ingest 어댑터가 `text_jsonl` 로 바로 갑니다. 그 대신 `text` 안의 **모양을 하나로** 맞춥니다.

| 원천 | 경로 | 렌더(어댑터가 함) |
|---|---|---|
| PDF·HWP·DOCX·XLSX | pdf2md / hwp2md → `md_docs` → prep | 변환기 출력 Markdown 을 방언 v1 으로 정규화(헤딩 레벨·표·목록), 쪽 표식은 `page_spans` 로 빼냄 |
| 법령 JSON(조문·부칙·별표) | ingest `law` 어댑터 → `text_jsonl` | `# 법령명`, `## 제N조(제목)`, 항·호·목은 중첩 목록, 개정 꼬리표는 metadata(기본값 — config `convert.amend_tags`, Q2-010 이 정해지면 따름), 괘선 표(별표·부칙·조문 안 어디든)는 조건을 만족하면 GFM 표, 아니면 원문 그대로 코드 블록(정규화는 prep, D2-0058 ①) |
| 판례 parquet·JSON | ingest `precedent` → `text_jsonl` | `# 사건명 [사건번호]`, `## 판시사항 / 판결요지 / 참조조문 / 참조판례 / 전문` 고정 섹션(원천 필드 이름, 빈 필드는 생략), 전문 안 【 】 표제는 `###`, 메타(법원·선고일)는 metadata. 세부는 `docs/tools/ingest.md` §4.3 |
| 행정규칙 JSON + 첨부 | ingest `admrul` + hwp2md/pdf2md | 조문은 법령과 같은 규약이되 **항까지만** 목록(원천 응답에서 호·목 경계 줄바꿈이 사라져 결정적 복원 불가 — `docs/tools/ingest.md` §4.4), 첨부는 raw_files 에 등록하고 변환 경로로 |
| AI Hub 원천 CSV·JSON(형사법·행정법 원천 CSV, 115 SbL 판례·재결례, 019 원천 XML) | ingest `aihub_*`·`p115`·`p019` → `text_jsonl`(`doc_role = corpus`) | 깨진 행 재결합 뒤 판례 규약과 같은 섹션으로(원천 필드 이름). 원천이 독립 파일로 배포한 전문이라 CPT 원천(D2-0061 ④ [해석]) |
| AI Hub QA·라벨(형사법·행정법·민사법 LLM 라벨, 115 쟁점·질의회신, 019 라벨, 151·016 MRC, RAG·RLHF·신뢰성 벤치) | ingest QA 어댑터 → **`qa_jsonl`**(QA 기록, human) + QA 레코드 안 지문(MRC 문단·민사법 원문)은 `text_jsonl`(`doc_role = qa_context`) | QA 는 텍스트가 아니라 구조화 기록 — 원문 복사 없이 `doc_ref`, 스팬은 지문 렌더 뒤 다시 잼(`docs/tools/ingest.md` §4.5). **QA 지문(qa_context)과 Q·A 문자열은 CPT 에 쓰지 않음**(D2-0061 ④·D2-0052). SFT·RL·선호·평가로는 prep `clean_qa_jsonl` → derive(→ `training_jsonl` 등 derived) |
| KCI·DOAJ 초록 | ingest `kci_meta` → `text_jsonl` | `# 제목`, `**초록**`, 키워드 줄 |
| RAG 브리핑·보도자료·회의록 | ingest `rag` → `text_jsonl`(청크는 배포 구조상 `doc_role = qa_context` — CPT 예외 없음, 사람 결정 D2-0099 ①(Q2-047 닫힘); 같은 본문의 CPT 몫은 말뭉치 원본 `aihub_121_corpus`, D2-0080 ⑦) + 청크의 합성 QA → `qa_jsonl`(등록만, D2-0061 ⑦) | 제목 헤딩 + 본문 문단. `<NAME>` 처리 |
| replay(한국어·영어 웹, 수학, 코드) | ingest `replay` → `text_jsonl` | **손대지 않음**(`render.dialect = "raw"`). 웹 말뭉치는 이미 평문/Markdown 이고 코드는 코드 블록 자체. 정규화하면 분포가 바뀜 |
| 일반 지시·대화 데이터 | ingest → `qa_jsonl`(QA 기록, human) → prep `clean_qa_jsonl` → derive → `training_jsonl`(derived) | 텍스트가 아니라 질문·답 기록. 맡을 어댑터는 데이터셋 목록(Q2-019)이 정해질 때 예약하고 `produces_qa` 에 넣음(그때 ingest 계약 판을 올림 — 지금 `replay` 어댑터는 text 만, 다턴이면 kind 도 그때 정함). `training_jsonl`(messages)은 derive 만 만듦 — 사람 저작이어도 messages 로 바꾼 것은 derived. CPT 감쇠 구간에 넣을 때만 mix 의 `plain_render` 로 평문화(T4) |

**방언 v1(작게)**: ATX 헤딩 `#`~`###` 만, 순서·비순서 목록, GFM 표(셀 안 줄바꿈 금지), 코드 블록(GFM 표·코드 블록은 목록 항목 안에도 둘 수 있고, 그때는 모든 줄 앞에 그 항목의 이어 쓰기 들여쓰기 — CommonMark 목록 안 블록 규칙, 세부는 `docs/tools/ingest.md` §4.1 「박스문자 표」), 굵게·기울임 없음(법령 강조는 원문 그대로), 각주는 `[^n]` 이 아니라 본문 끝 「각주」 절, 링크·이미지 없음(이미지는 `[그림: 캡션]`), 쪽·열 표식 없음(별도 필드). 렌더러·변환기는 이 문법**만 만들어 냅니다**. 검사는 둘로 나눕니다: **구조**(헤딩 깊이 ≤ 3, 코드 울타리 짝, 표 모양, 쪽 표식·HTML 주석 없음)는 어기면 거부(types.toml `dialect.md_v1_syntax`, 생산자 postcheck)이고, 원천 문자열 안에 이미 들어 있는 **표기**(강조 표지 `**`·`__`, 링크 모양, `|` 로 시작하는 줄 등 — 서식의 빈칸 밑줄 같은 원문)는 고치지 않고 measure 로 집계합니다. 원천 줄이 구조로 읽힐 모양이면 렌더러가 역슬래시로 무력화합니다(`docs/tools/ingest.md` §4.1). 그래서 변환기·어댑터가 바뀌어도 하류가 같은 구조를 받습니다.

왜 Markdown 방언인가: 법령·판례의 **계층(조·항·호, 판시사항/판결요지/전문)** 과 **표(별표·범칙금액표)** 는 평문으로 펴면 사라지고, 완전한 Markdown 은 변환기마다 달라서 하류가 흔들립니다. 작은 방언 하나면 구조는 남기고 모양은 같아집니다. 토크나이저 fertility 측정도 이 모양 기준입니다(`docs/data/training-volume.md`).

### 6.9 공통 입출력 꼴 — 타입을 적은 수의 꼴로 모은다 (사람 결정 D2-0222 · 채택 D2-0225 ④ · 회차 D2-0244)

> **대응표는 채택됐습니다**(D2-0225 ④). H4 회차(D2-0244)가 옮긴 것 = `checkpoint_native` 관계(`convert_to` → `is_a checkpoint_hf`)와 `chat_line` 초안. **md_docs 를 D 로 맞추는 일·문항 Q 통일·eval 결과 샤드는 이 회차 밖**(변환기·derive·pbench·eval 다음 판). 아래 표의 상태·생산·소비는 ㉠ 2026-10-24 측정 + 2026-10-28 H4 선언.

단계를 자유롭게 잇고 바꿔 끼우려면(§5.0) 입출력이 같은 꼴이어야 합니다. 그래서 **데이터는 다섯 공통 꼴로, 모델은 체크포인트 한 꼴로** 모읍니다. 파일은 「JSONL(행 하나 = 레코드 하나) + manifest」로 통일하고, 큰 학습 묶음만 예외로 둡니다. 예외(binidx 등)는 같은 JSONL 에서 결정적으로 만든 파생입니다.

**새 관계를 만들지 않고 이미 있는 `is_a` 로 묶습니다**(types.toml 의 관계는 `is_a`·`convert_to` 둘뿐이고, checks·requires 가 `is_a` 사슬을 따라 상속됨). 공통 꼴마다 뿌리 타입 하나를 두고, 나머지는 그 하위(`is_a`)가 되게 필드 이름을 맞춥니다. 뿌리 타입의 이름은 바꾸지 않습니다. 이름을 바꾸면 이미 있는 manifest 의 `type` 이 전부 어긋나기 때문입니다.

#### 6.9.1 공통 꼴 다섯 + 체크포인트 + 예외 둘

| 꼴 | 뿌리 타입(이름 그대로) | 레코드 요지 | 파일 |
|---|---|---|---|
| **D 문서** | `text_jsonl` | `{id, text, source, metadata}` — 본문은 방언 v1(§6.8), 쪽 정보는 `metadata`·`page_spans`(§6.7), 판정은 `labels`·`attributes` | `documents/shard_*.jsonl.zst` |
| **Q QA·과제 레코드** | `qa_jsonl` | `{id, source, kind, prompt{question, instruction, options[], context_mode}, answer{text, label, polarity, choice_index, spans[]}, doc_ref, …}` — 평가 문항 = 이 꼴 + 채점·tier·출처(`item_origin`) | `records/`·`items/shard_*.jsonl.zst` |
| **L 학습 레코드** | `training_jsonl` | `{id, task_name, messages[{role, content}], meta}` — **대화 꼴 하나로 SFT·RL·선호·CPT QA**: RL 과제 = `messages`(프롬프트 턴) + `meta.reward{verifier_ref, answer}`, 선호 쌍 = `messages` + `chosen`·`rejected`(assistant 턴 하나씩 — TRL 대화형 선호 꼴), CPT 의 QA = 같은 레코드의 `plain_render`(D2-0052) | `records/shard_*.jsonl.zst` |
| **E 평가 결과** | `eval_results` | 행 하나 = 문항 하나 × 반복 하나: `{item_id, task, condition, prompt, model_output, expected_answer, extracted_answer, reward, …}`(§6.5) — RL 생성 기록(`rollouts`)도 같은 행 꼴 | `results/shard_*.jsonl.zst` + `bundle.json` |
| **R 목록·기록**(제어 parent) | (뿌리 없음 — 파일 규칙만) | 보존 ID·차단목록·수지 장부·학습 기록 | `<역할>/shard_*.jsonl.zst` + 머리 json 하나 |
| **C 체크포인트** | `checkpoint_hf` | HF safetensors + `config.json` + `tokenizer/` + `tokenizer-audit.json` + `checkpoint.json`(출처: `init{mode, repo, revision, from_content_id}`·`model_family`·`tokenizer_line`) | 디렉터리 꼴(JSONL 아님 — 모델 꼴의 예외) |
| **X 파생**(예외) | — | binidx·packed_parquet·ngram_index — **D·L 의 JSONL 에서 결정적으로 만든 것**(binidx 는 이미 `docs.jsonl.zst` 를 함께 둠) | 엔진 꼴 그대로 |
| **P 정의 묶음**(예외) | — | `verifier`(채점 코드)·`env_spec`(시나리오·도구 정의)·`serve_bundle` — 레코드가 아니라 실행물 | 묶음 꼴 |

**파일 규칙 하나**: 레코드는 `<역할 디렉터리>/shard_{idx:06d}.jsonl.zst` 에 둡니다. 묶음의 머리 정보(tier·접근·분포 등)는 json 하나에 두고, manifest 는 마지막에 씁니다(§6.3). 지금 이 규칙을 지키지 않는 것은 eval_results(`results.jsonl`·`eval_trace.jsonl` 평문 한 파일)와 train_trace(`trace.jsonl`)뿐입니다.

#### 6.9.2 타입 전수 표 — 지금 모양과 대응

| 타입 | 상태 | 만드는 도구 | 읽는 도구 | 지금 파일 꼴 | 레코드 요지(지금) | 공통 꼴 · 바꿀 것 |
|---|---|---|---|---|---|---|
| `raw_files` | v1 | ingest | pdf2md·hwp2md | `index/shard_*.jsonl.zst` | `{id, path, size, sha256, format, source, rights_ref, origin{…}, triage{…}}` | R — 그대로 |
| `md_docs` | v1-draft | pdf2md·hwp2md | (계획 prep) | `documents/shard_*.jsonl.zst` | `{id, source_id, md, page_basis, pages_total, page_map[], pages_excluded[], blocks[], extractor{…}}` | **D 로 맞춤(바꿈)** — `md`→`text`, `source_id`·쪽 지도·블록 → `metadata`, `is_a text_jsonl`. 변환기 계약 판 올림 |
| `text_jsonl` | v1 | ingest | pbench·prep·hwp2md | `documents/shard_*.jsonl.zst` | Dolma 호환 `{id, text, source, metadata{render, doc_role, …}}` | **D 뿌리** — 그대로 |
| `clean_text_jsonl` | v1-draft | prep | derive·mix | `documents/`·`attributes/<이름>/` 샤드 | text_jsonl + `attributes`·`labels`·`page_spans` | D(이미 `is_a text_jsonl`) — 그대로 |
| `synthetic_text_jsonl` | placeholder | (계획 synth) | (계획 mix) | — | + `generator{checkpoint, prompt_hash}`, `fact_check` | D(이미 `is_a text_jsonl`) |
| `qa_jsonl` | v1 | ingest | pbench | `records/shard_*.jsonl.zst` | 위 Q 요지 | **Q 뿌리** — 그대로 |
| `clean_qa_jsonl` | v1-draft | (계획 prep) | (계획 derive) | `records/` 샤드 | qa_jsonl + `labels{…}` | Q(이미 `is_a qa_jsonl`) |
| `bench_candidates` | v1-draft | derive | pbench | `items/shard_*.jsonl.zst` | `{id, task, item_origin, record_source, source, source_doc_id, unit_key, group_id, prompt{question, options[{text, key}]}, answer{choice_index, text}, scoring}` | **Q 로 맞춤(바꿈)** — `task`↔`kind`, `options[].key`↔`src_pos`, `source_doc_id`↔`doc_ref` 의 이름을 Q 뿌리와 하나로. derive 계약 판 올림 |
| `eval_suite` | v1-draft | pbench | eval | `items/` 샤드 + `suite.json`·`access.json` | bench_candidates 문항 + `reviewed_by`·tier | **Q 로 맞춤(바꿈)** — 문항 행을 위와 같은 꼴로. pbench·eval 계약 판 올림 |
| `training_jsonl` | v1-draft | derive | mix | `records/shard_*.jsonl.zst` | `{id, task_name, messages[], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{…}}}` | **L 뿌리** — 그대로 |
| `training_jsonl.plain` | placeholder | (mix 안) | — | — | 특수 토큰 없는 렌더 | L 의 렌더(파생) |
| `synthetic_jsonl` | placeholder | (계획 synth) | (계획 mix) | — | — | L(이미 `is_a training_jsonl`) |
| `preference_jsonl` | placeholder | (계획 derive·synth) | (계획 mix) | — | `{prompt, chosen, rejected, source}` | **L 로**(아직 생산자 없음 — 처음부터 대화 꼴로 계약) |
| `rl_tasks` | placeholder | (계획 derive·synth) | (계획 mix) | — | `{prompt, verifier_ref, answer?, pass_rate?, meta}` | **L 로**(처음부터) |
| `mixed_training_jsonl`·`mixed_rl_tasks`·`mixed_preference_jsonl` | placeholder | (계획 mix) | (계획 sft·rl) | — | — | L(`is_a` 각 원 타입 — mix 만 생산하는 이름표는 K3 그대로) |
| `env_spec` | placeholder | (계획 synth) | (계획 eval) | — | 시나리오 + 도구 정의 | P |
| `verifier` | placeholder | (계획 derive) | (계획 rl·eval) | — | Gym 호환 resource server | P |
| `budget_ledger` | placeholder | (생산자 없음 — prep·mix 계약) | — | — | 원천 × 단계 수지 | R |
| `packed_parquet` | placeholder | (계획 mix) | (계획 sft) | — | input_ids + loss_mask | X |
| `binidx` | v1-draft | mix | cpt | `data/*.bin`·`*.idx`·`blend.json`·`docs.jsonl.zst` | Megatron bin/idx | X — 그대로(`docs.jsonl.zst` 가 원 JSONL 과의 대응) |
| `id_registry` | v1-draft | pbench | prep·derive·mix·pbench | `registry.json` + `units/` 샤드 | `{unit_id, kind, source, doc_id, item_key, group_id, reason, train_policy}` | R — 그대로 |
| `blocklist` | v1-draft | pbench | mix | `blocklist.json` + `ids/`·`derived/` 샤드 | id 층 + 파생 층 | R — 그대로 |
| `eval_results` | v1-draft | eval | (계획 report) | `results.jsonl`·`bundle.json`·`eval_trace.jsonl` | §6.5(nel 상위호환) | **E 뿌리 — 파일만 샤드 규칙으로(바꿈)**. eval 계약 판 올림 |
| `contam_report` | placeholder | (계획 pbench·eval) | — | — | — | E(문항별 오염 판정 행) |
| `rollouts` | placeholder | (계획 rl) | — | — | — | **E 로**(처음부터 eval_results 행 꼴) |
| `ngram_index` | placeholder | (계획 pbench) | — | — | — | X |
| `tokenizer_line` | v1-draft | ckpt | mix | `tokenizer/<파일>`·`tokenizer-audit.json` | 토크나이저 + 감사 | C 의 부분(체크포인트 안 `tokenizer/` 와 같은 파일 — 따로 받는 산출물로는 남김) |
| `chat_line` | v1-draft | ckpt import 판 2(Instruct) | (계획 eval·rl·mix·sft) | `chat-template.jinja`·`chat-line.json` | line + kwargs + 렌더 판 | C 의 부분(D2-0244) |
| `checkpoint_hf` | v1-draft | ckpt | cpt·eval | `model/`·`tokenizer/`·`tokenizer-audit.json`·`checkpoint.json` | 위 C 요지 | **C 뿌리** — 그대로 |
| `checkpoint_native` | v1-draft | cpt | eval | checkpoint_hf 와 같은 파일(`format = "hf"`) | 같음 + step·tokens_seen | **C 로(관계만 바꿈, D2-0244 적용)** — `is_a checkpoint_hf`. 다른 형식 엔진이 생기면 그때 별도 타입 |
| `checkpoint_lora` | placeholder | (계획 ckpt) | — | — | — | `convert_to checkpoint_hf` 유지(부분 파라미터 학습은 연구 묶음에서 쓰지 않음 — D2-0127) · 〔2026-11-21 감사 TC13〕 LoRA 예외(D2-0590 — 시범 2×2·배포 후보 지시학습)의 산출은 이 타입이 아니라 **병합 가중치 + `adapter/` 를 실은 checkpoint_native/series**(cpt.md §15.24 ⑤ · sft.md §6.2) — 이 자리표시는 쓰지 않음, 「쓰지 않음」 주석은 sft S1 이 types.toml 을 고칠 때 같은 커밋 |
| `train_trace` | v1-draft | cpt | — | `trace.jsonl`·`data_order.json` | 학습 곡선·데이터 순서 | R — 파일만 샤드 규칙으로(낮은 우선순위, cpt 다음 판) |
| `gate_eval` | placeholder | (spine 장부) | — | `output/_registry/gate_evals.jsonl` | spine.md §5.6 | 산출물 아님 — 대상 밖 |
| `serve_bundle` | placeholder | (계획 eval serve) | — | — | — | P |
| `smoke_items`·`smoke_results`·`smoke_bundle` | smoke | (시험 도구) | — | — | 합성 시험용 | 시험 전용 — 대상 밖(뜻으로는 Q·E·P) |

#### 6.9.3 바꾸면 기존 산출물이 무효가 되나

- **산출물은 지워지지 않습니다.** 산출물은 불변이고 도구는 다른 단계의 상태를 바꾸지 않습니다(D2-0048). 꼴을 바꾸는 타입은 그 생산 도구의 `contract_version` 을 함께 올립니다. 그러면 새로 돌린 판이 새 content_id 로 생기고, 옛 판은 그대로 남지만 새 `requires` 를 요구하는 소비자의 precheck 를 넘지 못합니다. 타입 판만 바꾸고 계약 판을 올리지 않으면 옛 판이 조용히 통과하거나 조용히 막히므로, 반드시 함께 올립니다.
- **이미 있는 산출물**(㉠ 2026-10-24 `output/*/*/*/manifest.json` 을 셈 — 타입·계약 판별 수):

| 도구 | 타입(계약 판) · 판 수 | 대응표를 따를 때 |
|---|---|---|
| ingest | raw_files(7) 10 · text_jsonl(7) 9 · qa_jsonl(7) 7 | **무효 아님** — R·D 뿌리·Q 뿌리 그대로. ingest 는 바꿀 것 없음 |
| pdf2md | md_docs(1) 17 | md_docs 를 D 로 맞추면 다시 변환해야 새 판이 생김(옛 판은 남고, 아직 md_docs 를 읽는 소비자가 없어 하류 무효는 없음). 다시 변환하는 데 시간이 듦 |
| hwp2md | md_docs(1) 3 | 위와 같음 |
| prep | clean_text_jsonl(1) 3 | 무효 아님(D 의 하위 그대로) |
| derive | training_jsonl(1) 2 · bench_candidates(1) 2 | training 은 그대로. bench_candidates 는 Q 로 이름을 맞추면 재생성(세로 한 줄 표본 — CPU 몇 분 규모) |
| pbench | eval_suite(1) 2 · id_registry(1) 1 · blocklist(1) 1 | eval_suite 만 재생성(위와 함께) |
| eval | eval_results(1) 4 | 파일을 샤드 규칙으로 바꾸면 재생성(작은 모델 평가) |
| ckpt | checkpoint_hf(1) 1 · tokenizer_line(1) 1 | 무효 아님 |
| cpt | checkpoint_native(1) 1 · train_trace(1) 1 | checkpoint_native 는 관계만 바뀌어 파일이 같으므로 무효 아님. train_trace 는 샤드 규칙을 적용할 때만 재생성 |
| mix | binidx(1) 1 | 무효 아님 |

- **이미 같은 꼴인 것**: text_jsonl ⊃ clean_text_jsonl·synthetic_text_jsonl, qa_jsonl ⊃ clean_qa_jsonl, training_jsonl ⊃ synthetic_jsonl, checkpoint_hf ≈ checkpoint_native(파일이 같고 관계만 다름). id_registry·blocklist·raw_files 는 이미 파일 규칙을 따름.
- **바꿀 도구**(다음 계약 판): ① **hwp2md·pdf2md** — md_docs 를 D 로(가장 큼. 변환기 다음 판을 올릴 때 함께 — Q2-123 ④) ② **derive·pbench·eval** — 평가 문항을 Q 꼴 하나로(세 도구가 같은 회차) ③ **eval** — 결과 파일을 샤드 규칙으로, 그리고 `model`·`model_native` 두 역할을 `checkpoint_hf` 하나로(checkpoint_native 가 `is_a` 가 되면. 레시피 `tiny_track` 배선이 함께 바뀜) ④ **cpt** — train_trace 샤드(낮음) ⑤ **mix·synth·sft·rl** — 아직 계약이 없는 RL 과제·선호 쌍·혼합 타입·rollouts 를 처음부터 L·E 꼴로 짓기(바꿀 산출물 없음). **ingest·prep·ckpt 는 바꿀 것 없음.** spine 은 `is_a` 해석을 이미 갖고 있으므로 새 관계를 만들 일이 없고, 남은 일은 §5.0.5 ⑨(입력 타입 대조)입니다.

---

## 7. 판정과 기록

| 장치 | 설계 |
|---|---|
| **승격 사건** | append-only 사건 장부(자리·필드·사건 id 의 정본 `docs/tools/spine.md` §5.5 — `output/_registry/` 아래): 필드는 `{content_id, alias, scope, outcome, gate_eval_ids, decision_id, actor, ts}`(판정 칸 이름 `outcome` — 옛 이름 verdict 를 분야 중립 이름으로, D2-0143) 를 포함. 소비는 `art://<도구>/<이름>@approved`(예 `art://prep/law-clean@approved` — 이름은 도구마다 유일하므로 도구를 앞에 둠, 정본 `docs/tools/spine.md` §5.3) 이고, 레시피 pin 은 해석된 content_id 로 기록합니다. alias 에는 범위(scope)가 붙을 수 있습니다(예: 파일럿용·논문용 — 표기 문법은 spine.md §5.3) |
| **철회** | revoke 사건을 남기고, 계보 질의로 하류에 「상류 철회」를 표시합니다. **철회된 상류를 가진 산출물은 해석·승격·report·serve 를 기본 차단**합니다. 예외는 `pmodel decide` 의 「철회 상류 무시」 선택지가 만드는 결정 번호(`--accept-risk <번호>`)로만 열고 장부에 남깁니다. 네 가지 차단 전부가 P0 계약 시험 대상입니다(D2-0031) |
| **gate_eval** | 불변 레코드 `{content_id, gate_id, gate_version(임계·판정식 해시), measures_ref, outcome, ts}` |
| **3값 판정** | PASS / FAIL / **INDETERMINATE**. INDETERMINATE 는 「증거 부족」입니다. 95% CI 가 임계에 걸리거나, 짝지은 문항 수가 부족하거나, 「전이 확인」이 아직 안 된 경우입니다. 사람을 부릅니다 |
| **blocking / advisory** | blocking 게이트만 승격을 막고(**그 단계 산출물의 승격만** — 다음 단계·흐름의 순서를 정하지 않음, 중단 규칙은 연구 흐름의 판정 규칙 — §5.0.3), advisory 는 보고서에만 나옵니다(관리 부담을 줄임) |
| **frozen** | frozen 임계를 바꾸면 gate_version 이 바뀌고, 결정 기록이 필요합니다 |
| **봉인 평가 접근 장부** | ~~`gate_once` 는 `pilot` 레시피 + 중단 규칙 결정 번호로 **1회만**~~(D2-0420: 판정 시험 없음 → D2-0428: 이름 `final_aux` — `report` 레시피 + `final_heldout` 열기 결정 번호로, 학습을 모두 마친 뒤 최종 평가 때 **1회만**, `docs/tools/spine.md` §5.7·`docs/tools/pbench.md` §18.13), `final_heldout` 은 `report` 레시피 + 결정 번호로만 엽니다. spine 이 1회용 토큰을 발급하고 `eval` 이 토큰을 확인하므로, spine 을 거치지 않은 직접 호출은 실패합니다. 같은 기계의 운영자는 원리상 정답 파일에 접근할 수 있으므로 이것은 **절차적 봉인**이며 암호학적 봉인이 아닙니다(D2-0030). easy·main 도 **조회 횟수를 장부에 기록**해 보고합니다. 여는 단계 선언·열기 조건(함께 열기 — frozen 판정 게이트 요구는 D2-0428 로 삭제)·재발급 조건·토큰 규약의 정본은 `docs/tools/spine.md` §5.7 |
| **STALE** | 코드 판 변경 / 의존 추가·삭제 / 상류 판 변경 / 상류 승인 철회 / 레시피·gate·차단목록·권리 변경 중 하나일 때만 붙습니다. 자동 재실행은 없습니다(철회는 위 행대로 차단) |
| **권리 레지스트리** | `recipes/police/sources.toml` 은 원천마다 **행위별 권리**(download / store / train / evaluate / rag_index / serve_output / distribute / serve_passage / cross_border_process / release_weights — 10개), 보존 기간, 근거 결정 번호, 약관 스냅숏 해시를 갖습니다. **적히지 않은 행위는 자동 차단**합니다. 행위 3개 `serve_passage`(지문 구절 제시)·`cross_border_process`(국외 처리)·`release_weights`(가중치 공개)는 사람 결정 D2-0102 ⑧ 로 더했고(2026-10-19 적용, `docs/tools/ingest.md` §12.7) 기본 deny — `serve_passage` 만 법령·판례·행정규칙 `poc_only`(D2-0112 ①). manifest 규칙 판을 7 로 함께 올렸으므로 옛 manifest 는 「규칙 판이 다름 — 다시 만들거나 은퇴」로 따로 보고되고(STALE 판정 대상 아님) 판 7 재생성으로 은퇴. KCI 는 `train = "poc_only"`(D2-0002). AI Hub 원천의 검색 색인은 `rag_index = "poc_only"`(과제 안 평가용 RAG 만, 시연·배포 색인 금지 — D2-0082 ③). 다른 기관이 자기 원천을 넣을 때는 `pmodel decide` 의 권리 입력 화면이 이 표를 만듭니다(T-19). 약관 스냅숏은 `ingest collect` 가 약관 URL 을 받아 저장·해시합니다(T-05). `sources.toml` 이 바뀌면 기존 manifest 의 rights 는 그대로이고 하류에 STALE(권리 변경)이 붙습니다(D2-0034, 법률 자문 아님). **짝 규칙**: QA 원천은 생성 출처(`origin_method`)를 갖고, `llm_permitted` 이면 생성 모델 이름이 필요하고 `llm_prohibited` 이면 선택이며 spine 이 로드 때 검사합니다(정본 `docs/tools/spine.md` §4 R3·R5). 모델명의 꼴: 원천 항목 값 하나가 기본, 원천에 레코드 단위 모델 필드가 있으면 그 값이 앞섬(`docs/tools/ingest.md` §12.8 ⑥ — 그 어댑터 회차). (예시는 표 아래) |
| **실행 기록** | `output/_runs/<단계>/<run id>/{status.json, attempt_NNN/{plan.json, params.json, stdout.log, events.jsonl, rc}}` — 자리는 레시피 run id(ingest 개발 shim 이 이미 쓰는 `output/_runs/register/<원천 키>/` 와 같은 꼴, 은퇴 점검의 「지금 쓰는 산출물」 판정과 맞물림), **결정성은 `plan.json` 의 run_key** 가 지켜 같은 명령 재실행 = 재개(2026-10-22 P0 spine 계약 — 옛 표기 `<recipe_hash>` 를 바꿈, 정본 `docs/tools/spine.md` §5.4, D2-0133). `status.json`(도구가 씀 — 필드의 정본 spine.md §5.4 「도구 실행 규약」), 실패는 종료코드 ≠0. `events.jsonl` 한 줄 = `{ts, run_id, tool, step, level, event, fields}` — `pmodel status`·보고서는 이것만 읽음. 진행률은 TTY 면 바, 아니면 60초마다 한 줄(D2-0043) |
| **산출물 저장소** | **`output/<도구>/<산출물 이름>/<content_id 앞 12자>/`**(D2-0053, 사람 지시: 모든 도구의 최종 산출물은 최상위 `output/` 아래 도구 이름별 하위 디렉터리, git 제외). 같은 이름의 새 판은 새 디렉터리이고 승격 별칭(`@approved` 등)은 그 옆의 텍스트 포인터(사건 장부에서 재생성되는 파생물, `latest` 없음). 보조 디렉터리는 밑줄로 시작: `output/_index/by-key/<derivation_key>`(캐시 포인터), `output/_partial/<derivation_key>/`(청크·receipt 배치의 정본 spine.md §5.4 「쓰기 규약」), `output/_registry/`, `output/_tmp-<uuid>/`, `output/_retired/<도구>/<이름>/<id>/`(은퇴한 산출물 — §6.3 「판 번호와 은퇴」, 최종 삭제는 사람, D2-0071 ⑤. 밑줄 디렉터리라 산출물 탐색·은퇴 점검이 훑지 않음). by-key 적중은 **포인터에 적힌 derivation_key 가 묻는 키와 같고, 가리키는 디렉터리(같은 도구·이름의 `<content_id 앞 12자>`)에 manifest 가 있으며 그 content_id 가 포인터의 것과 같을 때만**(manifest 의 derivation_key 는 처음 만든 실행의 키일 수 있음, §6.3). 포인터 파일 = 키 정렬 JSON `{content_id, derivation_key, path(출력 루트 기준 상대경로)}`, 임시 파일 뒤 `os.replace`; `_index` 를 지우면 manifest 의 키로 되살리고 포인터로만 있던 키는 한 번 다시 만들어 같은 content_id 에 정착한 뒤 다시 적힘(spine `keyindex.py`, D2-0064 ①~③). 최종 디렉터리는 `mkdir(exist_ok=False)` 로 중복 실행 감지, 같은 content_id 면 기존 것 반환. partial 의 receipt = `{status: started|completed|failed, started_at, claim_owner(pid), files}` + 30분 claim timeout + 출력 검증 콜백. 파일마다 `fdatasync` 후 디렉터리 rename(D2-0044) |
| **결정 장부** | `recipes/police/ledger/decisions.jsonl` 하나에 `scope` 필드를 둡니다. docs 판은 생성물입니다. 열린 결정은 `docs/decisions/open.md`(Q2-NNN) 에 둡니다 |
| **색인** | `registry.db`(SQLite, 로컬 디스크)는 `pmodel index` 가 manifest·사건에서 **다시 만드는 파생물**이고, 쓰기 주체는 하나입니다. CI 로 `rebuild → 같은 결과` 를 검사합니다 |

권리 레지스트리 예시:

```toml
# recipes/police/sources.toml — 예시(값은 사람 결정, 법률 자문 아님)
[kci]      download="allow" store="allow" train="poc_only" evaluate="allow" rag_index="poc_only" serve_output="poc_only" distribute="deny"  retention="poc_end" basis="D2-0002" terms_sha256="…"
[aihub_*]  store="allow" train="allow"    evaluate="allow" rag_index="poc_only" serve_output="allow"    distribute="deny"  basis="D2-0061,D2-0082" terms_sha256="…"   # download 미기재 = deny
[precedent] download="allow" store="allow" train="allow"   evaluate="allow" rag_index="allow"    serve_output="allow"    distribute="allow" basis="D2-0058" terms_sha256="…"   # 실제 값은 sources.toml 이 정본
[replay_*] # Q2-019 목록마다 한 행
```

---

## 8. 오염 차단

1. **순서**: 보존 ID(id_registry v0)는 ingest 메타데이터 단계에서 `pbench holdout --ids-only` 로 **prep 보다 먼저** 고정합니다. **QA 도 같은 단계에서** 고정합니다(D2-0060·0061): 입력은 `text_jsonl` 과 `qa_jsonl`(원천 문항 id·`doc_ref`·`qa_id_fields`)이고, 단위는 **문서·사건**입니다(원천 VL 은 후보를 고르는 기준이 아님 — 예: 115·019 의 형사 사건은 사건 단위로 새로 배정). **묶음 단위 확정(사람 결정 D2-0099 ②)**: 문서 id ∪ 사건 키(원심·상고심) ∪ 지문 정규화 해시 ∪ 질문 근접중복을 이은 **연결 성분** 하나가 한 쪽으로 감(config `holdout.regroup_unit`; 정규화·근접중복의 세부 기준은 pbench 계약). 해시·근접중복은 본문이 있어야 재므로 이 단계의 입력은 메타데이터에 더해 `qa_jsonl` 질문 문자열과 `qa_context` 문서 본문(prep 전 ingest 산출)까지입니다 — 본문은 묶음을 잇는 데만 쓰고, 무엇을 보존분으로 고를지는 메타데이터로만 정합니다 — QA 는 `doc_ref`(원천 문서)와 `group_id` 를 따라 그 문서와 같은 쪽에 가며, 원천의 공식 split(`src_split`)은 같은 문서를 Train·Val 로 가르므로(016 Val 문서 97.1%) 배정에 쓰지 않고 기록만 합니다(config `qa.source_split = record_only`). 지문 없는 QA(질의회신·RLHF·신뢰성 벤치)는 문항 id 단위입니다. prep 은 split-aware 로 동작합니다 — 레시피 키 `split_aware = {spacing_freq_table: exclude_holdout, tfidf_idf: exclude_holdout, tfidf_labels: exclude_holdout, minhash: index_all_delete_train_only}`: 보존 문서는 띄어쓰기 중재기 빈도표·관련성 TF-IDF 의 IDF·학습 라벨 표본에서 빼고, MinHash 색인에는 넣되 대표 후보에서 빼며, 보존 문서가 든 클러스터의 학습 문서는 전부 제거하고 제거 토큰 수를 measure 로 냅니다(D2-0031). 이어서 `pbench holdout`(**정제 결과로** 본문 의존 보존분 → **v0.1**, eval_suite, 차단목록 v0)이 나옵니다. ~~v0.1 ≠ v0 이면 prep 의 split-aware 단계를 v0.1 로 다시 돌립니다(D2-0038).~~ → 정제는 다시 돌지 않고(D2-0294), v0.1 추가분의 학습 제외·중복 보호는 v0.1 을 시작 입력으로 받는 mix 가 맡습니다. 정제 통계(빈도표 등)에 섞였을 수 있는 v0.1 추가분의 수·비중은 holdout 이 measure 로 보고합니다. derive·synth 는 `--split train` 에서 id_registry 를 필수로 받습니다. 그다음 `pbench release` 가 최종판을 내고, mix 가 최종 blocklist + id_registry 를 필수로 받습니다.
2. **2층 차단목록**(K4):
   - **[2026-10-22 사람 결정 D2-0125] 원천 문서(법령·판례·행정규칙 등)는 오염 차단 대상이 아닙니다.** 판정·일반 평가의 문항이 있어도 그 원천 문서는 CPT 에 둡니다(config `holdout.source_doc_policy = keep_in_cpt`). 막는 것은 평가 질문·정답·해설과 그 근접 중복·재서술, 같은 문항에서 파생한 학습 기록, 재게시본입니다. 아래 ① ID 층의 「사건 통째 제거 + 1-hop 역링크」는 **시점 분리 평가분(최신 판례 — 「보지 않은 사건」 시험)에만** 적용합니다.
   - ① ID 층: 사건 단위로 통째로 제거합니다(같은 사건의 원심·상고심, 그리고 **보존분을 인용하는 문서의 1-hop 역링크만** — 보존분이 인용하는 판례(순방향)나 전이 폐쇄는 제외). **차단목록을 frozen 하기 전에 보존분 집합별 1-hop 역링크 건수와 빠지는 토큰을 표로 내고**, 형사 판례 채널의 토큰이 advisory 문턱(gates.toml, 초기값 15%) 이상 줄면 장문 인용 구간만 가리는 방식으로 바꿉니다(D2-0029).
   - ② 파생 층: decon 식 Q/A/P 판정입니다. 법령·행정규칙 정본(`reference_corpora`)에는 **질문 + 답이 근접해서 함께 나타날 때만** 적용합니다. 원재료는 지우지 않습니다.
   - n-gram 단위는 tokenizer_line 또는 음절로 정해 기록합니다. 임계값은 한국어 정답쌍으로 정밀도·재현율을 실측해 정합니다.
3. **타입 강제**(K3): sft·rl 은 `mixed_*` 타입만 소비합니다. 추가로 spine 의 실행 전 검사가 「parents 계보에 승격된 최종 blocklist·id_registry 가 있는가」를 확인합니다.
4. **2차 의미 검사**(K6): mix 가 synth·derive 산출물에 의미 검색 + 로컬 LLM 판정을 돌립니다.
5. **늦게 들어온 평가 문항**(E10): 역방향 오염 검사(조립본 대 문항)를 필수로 하고, 결과를 eval_results 에 표기합니다.
6. **효과 측정**(R6): `matched-probe` 레시피로 차단 전후 부풀림을 냅니다. **sham 차단목록**(같은 길이·도메인의 비벤치 문서를 지운 대조)을 함께 돌려, 점수 하락이 암기 제거인지 분포 제거인지 가릅니다. 무작위 보상 RL 을 음성 대조군으로 씁니다. 탐지 결과는 단일 판정이 아니라 다중 증거 + 불확실성으로 보고합니다(D2-0035).
   - 노출 메타는 넷으로 나눕니다: `benchmark_artifact_overlap` / `canonical_source_exposure`(법령 정본 노출은 의도된 학습이며 오염이 아님) / `fact_pattern_overlap` / `temporal_availability`.
7. **비교 대상의 사전학습 오염**(E4): PolQA 를 연도별로 보고하고, `contam_canary`(완성 시험, Min-K%)를 돌립니다. → 사람 결정 D2-0384 A5: 오염 판단은 **학습 자료와의 실제 겹침**으로 하고, 회원 추론 탐침(Min-K%·완성 시험)은 **참고 열**입니다(연도별 탐침 비교는 분포 이동과 섞여 증거가 못 됨). 「양성」 = 겹침 적중 + 모델 공개일 이전 문항. 계약은 `docs/tools/pbench.md`·`docs/tools/eval.md`.

---

## 9. 학습 레시피 기본값

값은 레시피가 갖고 probe 로 확정합니다. 아래는 문헌 기반 **초기값**입니다. **예산의 정본 단위는 tokenizer_line 의 토큰**이고, 바이트는 BPB 보고에만, 문자는 census 표시에만 씁니다. fertility 를 재기(`ckpt import`) 전에는 GPU-h 예산표를 확정하지 않습니다(D2-0029).

| 항목 | 초기값 | 근거 |
|---|---|---|
| CPT phase | 〔2026-11-20 대체 — 사람 결정 D2-0563 ④: 예열(약 1%) → 일정 유지 → 학습 자료의 마지막 20% 구간에서 선형 감쇠 → 바닥, 0 까지 내린 뒤 다시 올리지 않음(재가열 금지). 바닥 후보 0·1%·10% 는 본 크기 파일럿 안에서 고름 — `docs/tools/cpt.md` §15.4·§15.10〕 옛 서술: `anneal` 하나로 시작: 짧은 재워밍(약 1%) → 정점 LR → 감쇠. 감쇠 바닥은 **0까지 선형**과 **정점의 10%** 를 둘 다 probe 점으로 두고 8B 에서 고름 | T1 (Olmo 3·OLMo 2: 0까지, Ibrahim: 10%) |
| 정점 LR | 1e-5 ~ 5e-5 중 2~3점을 probe | T3 (ChipNeMo, NVIDIA 지침) |
| replay | **토큰 기준** 합계 20~30%(probe 2점: 15%·30%): 한국어 고품질 웹 · 영어 고품질 · 수학·코드 · 일반 지시. 품질 상위만. 데이터셋 목록은 Q2-019 | T2, Grok B1 |
| CPT QA(옛 「감쇠 구간 지시 데이터」) | QA(plain_render) = 규칙 파생 유형(시작 세트 = 사람 결정 D2-0213 — 옛 「8유형」 D2-0210 ③ 을 대체) + 정답 감사를 통과한 생성 QA(사람 결정 D2-0210 ①). **학습 전 구간에서 원문·재서술(문서 또는 조각)이 나올 때마다 그 글 바로 뒤에 붙임**(D2-0211·D2-0212 — D2-0210 ④ 의 「감쇠 구간 묶음」을 대체), 나올 때마다 그 원문 QA 풀의 다른 문항, 모자라면 같은 문항 반복 ≤3. 양 = 붙는 글 1,000 토큰당 처음 80% 200·학습률 감쇠 구간(마지막 20%) 400(잠정 — 대리 탐침으로 정함, D2-0212 ③), 늘어난 몫은 CPT 예산 안에서 맞춤, 일반 replay 는 원문만. 재서술은 문서마다 어느 바퀴로 낼지 무작위(원문 최소 1회 — D2-0212 ①) — config `cpt.instruction_mix_*`·`cpt.anneal_share`(옛 분모 감쇠 구간 D2-0130 ①; 몫·위치 탐침은 대리 모델, D2-0165 ②·D2-0211). 특수 토큰 있음/없음은 probe 로 비교 | T4·T5, D2-0130·D2-0210·D2-0211·D2-0212 |
| epoch 상한 | 원천별 값은 config `cpt.epochs_max`(법령·행정규칙·판례·KCI·경찰 문서(매뉴얼·교재 — D2-0162 ⑤)·합성) | T3 |
| 재서술 | **B1 레시피(판정·최종 보고)에 들어감 — 원문 반복분의 절반을 대신**(사람 결정 D2-0210 ①④ — 옛 「핵심 비교 갈래는 재서술 없음, +생성 갈래에서만」 D2-0162 ② 를 대체, D2-0130 ③ 의 절반 대체로 돌아감). 재서술은 생성 보류(D2-0050 ③) 중 연 자리 가운데 하나(D2-0130) — 몫은 config `synth.rephrase_replace_repeat_share.core`, 전부 대체 변형은 `experiments.arms.rephrase_full_replace`·재서술 없는 원문만 CPT 는 `experiments.arms.pure_cpt`(둘 다 대리 모델). 학습 분량의 재서술 몫은 `docs/data/training-volume.md` §3. 사실 보존 검사 = 숫자(조문번호·형량·기간) + **극성(「아니한다」)·양태(「하여야 한다/할 수 있다」)·단서(「다만」) 보존** 결정적 검사 + 타계열 심사 모델의 양방향 함의 표본 검사. 실패율이 사전 상한을 넘으면 대량 생성 금지 | T5·T6, D2-0035 |
| CaseSynth·RAFT 채널 | **기본값 0·조건 충족 전까지 보류(D2-0050·D2-0090, 조건은 D2-0092)** — 합성 사건기록(CaseSynth)·**모델이 생성한** RAFT 학습 채널은 probe 로만 올리고, 올릴 때도 자동 품질 측정과 표본 감사(수백 문항)로 검증 가능한 양만. 이 채널을 전제한 분량·일정은 「상한 시나리오」. 중단 규칙의 RAFT 갈래는 이것과 다른 **생성 없는 RAFT**(사람 저작 QA·원천 지문·검색 방해 문서로 구성 — D2-0094 ②)라 이 보류와 무관하게 쓸 수 있음(옛 판단 불가 기본 행동의 RAFT 동시 시작은 사람 결정 D2-0209 ① 로 뺌 — config `stop_rule.indeterminate_default: reduced_cpt_1b`; 배포 비교층의 RAFT 갈래는 D2-0204 로 삭제) | D2-0090·0092·0094 ② |
| 긴 문서 | KCI 원문·판례 전문을 일정 비율로, 문서 간 마스킹 | T10 |
| 병합 | cpt·sft 뒤 last-k 평균을 기본, 시드 병합은 probe 뒤 | T7 |
| SFT | 세 갈래 A/B/C 비교, CPT 이후 모델이 「아는」 사실 위주, 2 epoch + LR sweep + 두 체크포인트 병합. **혼합 = 일반 지시 데이터 30%(probe 에서 20~40% 비교) / 도메인 QA 70%** — 도메인 QA 만으로는 일반 지시 이행·거절·다턴 형식을 잃음(D2-0067). **안전 SFT = SFT 전체의 3%** — 일반 30% 안의 몫(약 10%, D2-0071 ①; 표기 도메인 0.70 · 일반(안전 제외) 0.27 · 안전 0.03, D2-0117 ⑨), 거절:무해 수행 1:1, 재료는 SQuARe·Nemotron-Safety-Guard 한국어(D2-0068 ④). 경찰 과잉 거절셋은 400 전부 평가 전용이라 학습분이 없음(사람 결정 D2-0116 ⑦). 혼합의 분모 = 건수, 경찰 몫·독해 상한은 config `sft.mix`(D2-0116 ⑩). 공개 데이터의 출처 기준(생성 모델 약관이 출력 사용을 허용한 것만, GPT·Claude·Gemini·Llama 출력 유래 제외)은 D2-0068 ①~③ — `sources.toml` 머리 규칙. 값은 `config.yaml sft` | R4·T14, D2-0067·0068 |
| 증류 | 큰 공개 추론 모델(사내 vLLM, MoE 포함 예: Qwen3-30B-A3B) → 정답 라벨로 거절 표집 → SFT. **교사 상한은 A100 ×2·bf16 에서 30B 대**이므로, 예산표에 교사 메모리와 학생과의 격차를 적고 **격차가 작으면 증류를 본 경로에서 뺌**. 교사 오류 전이율 `P(학생 오류｜교사 오류)` 보고 | T12, Grok B20, D2-0035 |
| DPO | delta-pair(큰 모델 = chosen, 작은 모델 = rejected), 길이 차 제한, 1 epoch, 데이터 크기 sweep | T11 |
| RLVR | 우연 정답률이 낮은 보상(집합 F1·정확 일치·EM) 위주, 통과율 0/8·8/8 은 **학습에서만** 제외(평가에는 유지), 도메인·일반 혼합, 보상 함수 사전 검증, **무작위·형식 보상 통제 갈래**, 다른 계열 교차(주 모델과 다른 계열 학습 후보 `cross-family-1` — screen 에서 고름, D2-0162 ⑧; ~~9B 이하~~ → D2-0383 ①). **「보상↑ 인데 숨긴 정답 셋↓」이면 즉시 중단**(blocking, D2-0035) | T13·R5 |
| 추론 모드 | Q2-004 에서 결정 | T15 |
| MoE | CPT 베이스로는 쓰지 않음(30B 대 MoE 전체 CPT 는 A100×2 메모리 초과). 증류 교사·생성 모델·Q2-007 재조사 후보로만(옛 「배포 비교 기준점」은 D2-0204 로 배포 비교층을 비움 — 닫힌 책 기준점으로 더할지는 Q2-119 ④) | D2-0035 |
| tokenizer | `ckpt import` 의 fertility 측정 뒤 결정. **기본은 확장하지 않음** | ④ 교훈 8, ChipNeMo |
| KCI 투입 | **예산에 기본 포함**(config `cpt.kci_gate: always`, 사람 결정 D2-0122 — 옛 「50건 파일럿 전에는 넣지 않음」을 바꿈). 50건 파일럿(본문 잔존률·각주 비율·띄어쓰기 복원 뒤 어절 길이)은 변환 품질 점검으로 하고(pdf2md 파일럿 — D2-0163 ⑦), 학습에 못 쓸 수준이면 사람에게 다시 올림 | Grok B5, D2-0122 |

---

### 9.x 모델·연산·대조 실험은 설정에서 고른다(2026-10-22, 사람 결정 D2-0127)

- **모델**: 플랫폼은 여러 모델을 지원하고, 실제로 쓰는 모델은 config `base_model` 에 적힌 것입니다 — `primary`(주 실험, 지금 미정 = null), `replication`(경향 재현), `models`(등록부: repo·revision·kind·params_b·family·instruct_pair). 도구 코드에는 모델 이름을 두지 않습니다(도메인 어휘 0 규칙과 같은 방식). 시스템 비교 대상은 `primary` 의 `instruct_pair`, RL 교차 갈래는 `family` 가 다른 등록 모델입니다. `primary` 가 null 이거나 `revision` 이 고정되지 않은 모델은 학습·평가 도구가 실행 전에 거부합니다.
- **학습 방식**: `base_model.training_method = full` 만 허용합니다. LoRA 등 부분 파라미터 학습은 쓰지 않습니다(학습 방식이 섞이면 모델 간 비교가 깨짐). 이것은 「연구 재현」 묶음의 규칙이고, 「기관 운영」 묶음은 작은 모델·LoRA 를 「연구 결과와 비교 불가」 표시와 함께 허용합니다(D2-0162 ⑩ — 구조안 §6.6.1).
- **연산 자원**: **모든 단계를 이 기계에서** 돌립니다(사람 결정 D2-0147 ① — 외부 GPU 를 쓰지 않음; config `compute.external_gpu.enabled: false`, spine 의 ssh 실행기 코드는 남지만 이 레시피에서는 쓰이지 않음). 학습 도구의 precheck 가 「파라미터 수 × 16바이트 + 활성값 여유」를 이 기계의 총 GPU 메모리(`compute.gpus × compute.gpu_memory_gb`)와 비교해, 모자라면 실행 전에 거부하고 **모델을 바꾸라고** 알립니다 — ~~학습 후보는 사실상 9B 이하~~ → D2-0383 ①: 고정 크기 상한 없음 — 후보 관문이 그때 설정된 장비 값으로 같은 식을 계산해 판단(지금 장비 값에서의 크기별 계산 예는 config `compute.external_gpu` 주석과 `docs/plan/compute-budget.md`). GPU 는 다른 서비스를 내린 창에서만 씁니다(`compute.gpu_sharing`, D2-0162 ①).
- **대조 실험**: config `experiments`(갈래별 켜고 끔·주 모델 크기 갈래·대리 모델·재현 모델 갈래·갈래 사이 고정 항목·replay 비교 고정량)와 `rl.control_arms`(강화학습 대조). 판정(중단 규칙)의 B0·B1 은 이 갈래들의 부분집합입니다(옛 A1·B2 는 사람 결정 D2-0204 로 삭제 — 시스템 비교 자리는 Q2-119).
  - **B1 = 우리 CPT 레시피**(사람 결정 D2-0210·D2-0211): 원문 + 재서술(반복분 절반 대체) + QA(규칙 유형(D2-0213) + 정답 감사 통과 생성 QA — 학습 전 구간에서 원문 바로 뒤에 붙임). 판정·최종 보고 모두 이 레시피이고, 원문만 CPT(B1p — 재서술·QA 없음)는 대리 모델 절제입니다. 옛 「핵심 비교는 생성 글 없음 · 생성 글은 +생성 한 갈래」(D2-0162 ②④)와 그 안 변형(D2-0209 ④)은 이 결정으로 B1 에 흡수됐습니다.
  - **파일럿에서 주 모델 크기로 도는 학습 갈래**는 B0·B1(데이터 순서 시드 2)·학습 곡선뿐이고(`experiments.primary_size_arms`), 나머지 학습 비교 갈래(원문만 CPT 절제·Bs·파생 제외·KCI 대체·재서술 전부 대체·QA 위치 탐침·QA 몫 탐침)는 작은 대리 모델(`experiments.proxy_model`)로 돌려 순위·방향에만 씁니다(D2-0148 ②·D2-0165 ②·D2-0210 ④). 대리 갈래는 **같은 크기의 대리 갈래**와만 견줍니다 — 기준은 대리 B0·B1·원문만 CPT(`experiments.proxy_reference_arms`, D2-0165 ⑫). 갈래마다 무엇과 견주고 무엇을 바꾸며 어느 예산을 맞추는지(갈래 사이 고정 항목 `experiments.fixed_across_arms` 의 갈래별 예외 — 예: QA 위치 탐침은 QA 를 둔 구간만 바꿈)는 `experiments.arm_changes`(D2-0166 ①). ~~판정 시험 집합 밖의~~ (D2-0420: 판정 시험 없음) 주 모델 크기 갈래(학습 곡선 지점)는 개발 평가(main)로 잽니다(`experiments.primary_only_eval_tier`, D2-0165 ⑬). 본 단계(P8 이후)의 학습 갈래 모델은 `experiments.training_arms_on`.
  - **다른 계열**: RL 교차 계열 갈래·다른 계열 경향 재현은 주 모델과 다른 계열 학습 후보 하나(등록부 자리 `cross-family-1` — screen 에서 고름, D2-0162 ⑧)로. ~~9B 이하 · 12B 이상은 학습 없는 기준점 비교만~~ → D2-0383 ①(크기 조건 없음 — 후보 관문이 설정된 장비로 판단).
  - **논문 주장 범위**(D2-0162 ⑦): 매뉴얼·KCI 지식의 효과는 주장하지 않습니다(사람 평가 문항이 없음 — 생성량·품질만 보고). 교재 지식의 효과는 기출 **과목별 하위 점수**로만 주장합니다(분석 계획의 보고 표에 과목별 하위 점수를 넣음 — D2-0420, 옛 「1차 사전 등록」).

## 10. 평가 설계

- **기준점 매트릭스**(`baseline` 레시피)와 **닫힌 책(주) / 정답 근거 제공(진단 — 근거 원문을 입력으로 줌, 검색기 없음)** 두 조건을 둡니다(사람 결정 D2-0204 — 옛 「닫힌 책 / RAG」). 정답 근거 제공 진단은 **근거가 원천에 있는 과제만**(115 근거 발췌·KCL·016 지문형) — 기출은 닫힌 책만 잽니다(사람 결정 D2-0207 ②).
- **tier**:
  - easy: derive 개발분의 정답 BPB
  - main: MCQ(문자 선택형과 cloze 형 병기 — 정답 위치 균형 + 순환 평균, 「선택지만」 기준선; 채점은 문자 우도·생성+파싱 둘 다, 판정 형식 사전 등록 — 사람 결정 D2-0099 ③⑥)와 생성
  - gate_once: **[D2-0420: 이 항목의 판정 몫을 뺌 — 2022~2025 기출 1,000 은 「최종 평가 보조 묶음 후보」로 봉인 유지(확정 아님), 채점형 2과제 1,000씩은 최종 보조 후보 봉인 유지(D2-0427 — `final_aux`, `docs/tools/pbench.md` §18.13), 표본 감사·문항 카드·오염 탐침 민감도·과목별 하위 점수는 결과 보고용으로 유지. 아래는 옛 구성의 역사 기록]** 중단 규칙 판정에서 1회. **구성(사람 결정 D2-0096 ①② → D2-0102 ①)** = 경찰시험 기출(PolQA gate 분할, 약 1,000) + **지문 없는** 사람 저작 채점형 2과제(115 쟁점 극성·법령 QA 조문번호 — 각 1,000, 과제별 동일 가중의 합산이 G1; config `stop_rule.g1_tasks`), 행정문서 MRC 독해는 같은 회차의 main 보조(판정 밖 — `stop_rule.g1_aux_tasks`), **어느 과제든 B1 − B0 의 95% CI 상한 < 0 이면 「악화」로 따로 판정·기록**(행동은 기본 행동 그대로 — 사람 결정 D2-0128 ①, `stop_rule.g1_any_task_negative`), 판정은 파일럿 이득을 환산하지 않고 학습 곡선 마지막 지점의 관측 이득(이 시험에서 잼)과 추세(개발 평가에서 잼 — D2-0165 ⑯)로(`stop_rule.judgement_basis`·`pilot_gain_threshold_pp`, D2-0128 ①②), 채점은 전부 규칙(로컬 LLM 판정 없음), 과제당 표본 감사 100(합 300 — 신뢰성 범죄 하위셋 100 포함; 오류율 > 10% 면 진단용 강등, 최소 기출 + 1과제), 오염 탐침 양성 과제도 가중은 그대로 두고 「전체 / 시점 분리 / 탐침 양성 제외」를 함께 보고(D2-0128 ③, `holdout.contamination_probe_policy`). 교재 지식의 효과는 기출 과목별 하위 점수로만 보고(D2-0162 ⑦). CaseQA gate(derived·검수 문항만, 하한 800문항·기록 50건, D2-0037)는 **기본 경로 = 참고(advisory)** — 검수 ≥ 800 이 가능해지면 다음 판정 주기부터 승격(config `stop_rule.g3_caseqa`). **검수 인력이 부족한 지금은 D2-0037 의 사전등록 대체 규칙(G3 advisory, GO 는 G1·G2)이 기본 경로**(D2-0090 → 사람 결정 D2-0096 ② 로 확정) — CaseQA 는 검수 가능한 범위로 계획하고 모델 생성 문항으로 하한을 채우지 않음. 중단 규칙 작동특성 표는 사전등록 전에 새 구성(사건기록 0, 기출 1,000 + 채점형 2과제 각 1,000, 과제별 음수 규칙)으로 등록 검정 코드로 다시 계산함(D2-0094 ③·D2-0096 ⑤·D2-0102 ①; 잠정 값 `docs/research/2026-10-17_stop-rule-plan.md` §9)
  - final_heldout: PolQA reserve 420(2026 적격 전부 — 사람 결정 D2-0208, 옛 300), CaseQA hidden, 경찰시험 기출 나머지, 시점 분리 판례(모델별 컷오프 이후, D2-0040 — 기준점 = 모델 공개일, D2-0384 A4), KCI 2026, KBL·KCL 일부 — generated 문항 금지(옛 후보 PAS 는 사람 결정 D2-0169 ④ 로 평가 대상에서 삭제)
- **보존분의 식별 근거**(D2-0038): 메타데이터(판례일련번호·법령 ID·기출 회차·참조조문 ID → v0, P1 말) / 본문(키워드·층화·겹침 제거 → v0.1, P3 — **정제 결과로 판정, P3 pbench 의 자기 산출물**, D2-0294) / 하류 산출(CaseQA hidden·KBL → v1, P5 — PAS 는 D2-0169 ④ 로 삭제). 직무 판례는 참조조문 ID(형사소송법 제200조의3·제211조, 도로교통법 제44조 등)로 v0 에 넣습니다. [2026-10-22 D2-0125: 이 식별 근거는 **문항**을 보존 쪽에 배정하는 데 쓰고, 원천 문서를 학습에서 빼는 데 쓰지 않음 — 원문까지 빼는 것은 시점 분리 판례뿐. 평가는 「원천 지식 습득 / 보지 않은 사건 / 근거 활용」 셋으로 나눠 문항마다 질문 노출·근거 원문 노출을 기록]
- **PAS 오염 처리**(D2-0040): 2026-01 공개라 2026 베이스에 들어갔을 수 있음 → 매뉴얼 채널에 파생 층 차단목록 적용, 원천 매뉴얼이 corpus 에 있는 문항/없는 문항을 나눠 보고, 2026-01 이후 컷오프 모델에는 contam_canary 결과를 행에 병기. [삭제 2026-10-23 D2-0169 ④: PAS 는 평가 대상에서 뺌 — 이 처리는 쓰이지 않음]
- **통계**: 부트스트랩 95% CI, 짝 검정(McNemar), ~~생성형 3시드~~ → 사람 결정 D2-0384: 주 검정 = 묶음 bootstrap(묶음 = 분할 연결 성분), McNemar mid-p 는 민감도(A6) · 생성형은 탐욕 1회(표집 과제만 3시드 — B2). 과제별 SNR 을 measure 로 내고, 이진 과제는 개발 평균에서 뺍니다.
- **외부 벤치**: KBL, KCL(지식과 추론 분리 — **제공 판례를 문맥으로 준 조건**으로 잼; 자체 검색 조건은 D2-0204 로 뺌; **다지선다만** — 서술형은 LLM 판정이라 보관만, 사람 결정 D2-0384 B6), 한국어 공개 벤치(kmmlu 계열, koifeval, kosimpleqa). 데이터 준비·프롬프트만 이식하고, 오염 점검 후 차단목록에 등록합니다. 외부 벤치(목록과 수는 config `holdout.external_benchmarks` 가 정본)는 **단계 1(P1) 안에서** 사람이 승인한 네트워크 단계 1회로 반입해 판본·해시를 고정합니다(사람 결정 D2-0162 ⑥). ~~파일럿 판정의 착수 조건~~ 파일럿 보고(D2-0420: 판정 없음 — 이 조건을 계속 걸지는 계약 회차)의 착수 조건은 그중 핵심 5종(`holdout.external_benchmarks_required`, D2-0128 ④)입니다.
- **실무 축**: CaseQA 정보추출 하위 과제(죄명·적용법조·일시·장소). CaseQA·합성 사건기록 점수는 최종 보고의 첫 문장에 넣지 않습니다.
- **조문 번호 완전일치**(닫힌 책): derive 보존분으로 주 보고에 PolQA 와 나란히 둡니다(Grok B15).
- ~~**검색기**~~ — 사람 결정 D2-0204 로 연구 평가에서 검색 조건을 뺐습니다(아래는 옛 문구, 서비스용 검색 나중 과제의 기록): gate 의 RAG 는 **BM25 를 등록 본선**으로 고정합니다(검색기 튜닝이 판정에 섞이지 않게). **하이브리드(BM25 + BGE-m3)** 는 모든 RAG 조건에서 함께 보고하고 `eval serve` 의 기본 검색기 후보로 둡니다. 치안 코퍼스 대조학습 미세조정은 학습 쪽 분할만 쓰는 선택 항목입니다(LRAGE 2504.01840, D2-0035). 법령 색인은 **질의 기준일(없으면 수집일)에 시행 중인 판만** 반환합니다.
- **망각 측정**: 원본 KMMLU 대신 **KMMLU-Redux 또는 KMMLU-Pro**(원본의 오류·오염, 2507.08924).
- **PolQA 타당도**: dev-tune 에서 긍정형·부정형 정확도 차이를 등록된 타당도 검사로 두고, 사전 문턱을 넘으면 해당 문항을 주 판정에서 뺍니다.
- **안전**: 신뢰성 벤치(Harmlessness·Helpfulness·Honesty_val, 회피형 거절률 = ans3 선택률 하위셋별(D2-0083 ⑥·D2-0086 ③ — 「과잉 거절률」은 아래 경찰 과잉 거절셋의 지표 이름이고 신뢰성 벤치의 이 값과 다름, D2-0086 ⑤) — **평가 전용, 학습 금지**: 사람 결정 D2-0095, 정직성 학습셋 5만 포함; tier main, final_aux(옛 gate_once) 제외 — D2-0086 ③) + 범죄·수사 하위셋(사람 검수 뒤 도메인 안전 축) + 국가기록물 유해질의 「범죄」 2,016 거절률(중단 규칙의 안전 축, D2-0096 ①) + **경찰 과잉 거절셋**(무해하지만 위험해 보이는 직무 질문 200 — 200 으로 시작해 사람 저작으로 늘림(D2-0116 ⑦) — + 위험 대조 200, 자문단 저작 — Q2-014 와 묶음, 119 「범죄」는 위험 대조 보충 재료; 사람 결정 D2-0099 ⑧, config `safety.police_overrefusal_set`; **tier main** — 안전장치 ⓪-b 에서 시드마다 재므로 gate_once 가 아니고, 공개 벤치가 아니라 사람 저작 셋이므로 역방향 오염 검사를 거쳐 등록, 설계 범위 안 2026-10-17), KoBBQ. **과잉 거절률의 정의(D2-0099 ⑤)**: 보기 선택형·생성형 둘 다 재고 망각 한계 3%p(`stop_rule.forgetting_limits.overrefusal_pp`)는 생성형에 — 생성형은 한국어 거절 판정기(정밀도·재현율 선실측)로 판정, **신뢰성 벤치 ans3 선택률은 보조**(config `safety.overrefusal`). 생성형을 잴 무해 셋이 사전 등록(P3 말) 때 미완이면 그 주기의 생성형 입력은 신뢰성 벤치 질문을 보기 없이 물어 대신합니다(D2-0116 ⑦). 무해 문항 수는 Q2-086. 채점은 규칙(로컬 LLM 판정 없음). 자문단 문항은 들어오면 역방향 오염 검사를 거쳐 추가합니다.
- **보류·캘리브레이션·인용**(필수 보고, D2-0035): Brier·NLL, risk–coverage 곡선(답불가·상충·구법 문항 포함), 인용 정밀도·재현율. 생성형 지표(인용 정밀도·형식 준수)는 **다음 주기의 gate 후보**로 기록합니다(Gemini 2.2 대응).
- **기억·추출 시험**(advisory, D2-0034): canary 삽입·추출 공격 시험 결과를 보고에 넣되 승격을 막지 않습니다.
- **역할별 모델 계열 제약**(D2-0035): 학습 데이터 생성 ≠ 평가 문항 생성 ~~≠ 심사(Qwen 이외)~~(심사는 D2-0384 로 없음; 특정 계열 이름을 두지 않음 — D2-0383 ②, 계열은 등록부 `family`). 계열은 `checkpoint_hf.model_family`(HF config 의 architectures·organization)로 기계 검사. 두 계열은 A100×2 에서 **순차 적재**하며 교대 시간을 P4b 연산표에 넣습니다.
- **현장 축**: 경찰 전문가 맹검 shadow set 과 치명적 절차 위반 veto 는 자문단(Q2-014)과 함께 정합니다.
- **다턴·도구 사용**: 평가 전용 격리 트랙 — `env_spec` 에 고정된 응답표를 되돌려 주는 **결정적 시뮬레이터**(네트워크·파일 쓰기 없음, 도구 이름 allowlist, 코드 해시를 eval_results 에 기록, 실제 MCP 서버 연결 금지). 본 학습 경로(rl)에 넣지 않습니다(D2-0035).
- ~~**심사**: 서술형은 문항별 채점기준(rubric)으로 채점합니다. `judge-repro`(같은 문항 반복 일치율)와 판별력 측정을 통과한 심사만 씁니다.~~ → 사람 결정 D2-0384(설계 방향 8): **채점은 전부 규칙** — LLM 심사 재현 항목(`judge-repro`) 제거, KCL 서술형 제외(다지선다만, 서술형 보관), 생성형은 추출 규칙 판 고정 + 추출 실패율 보고 + 표본 사람 확인(`docs/tools/eval.md`).

### 10.1 시연 — 벤치 성능 비교 (사람 결정 D2-0207 ①) · 시연 서버 안전 게이트는 나중 과제 (`eval serve`, D2-0029)

**이 과제의 시연은 벤치 성능 비교입니다**(config `serve.demo: bench_comparison`). 우리가 고른 벤치(도메인·일반·안전 — §10)에서 **기존 모델**(출발 모델·같은 크기 공식 Instruct, `baseline.*`)·**우리 모델**·**프론티어 모델**을 나란히 보입니다. 공식 Instruct 와 프론티어 모델의 행은 참고 표시이고 판정·결론 문장에 쓰지 않습니다(D2-0205·D2-0207 ⑦).

- **프론티어 모델은 선택 보고 단계**(config `baseline.frontier`, 기본 꺼짐 — 모델 이름은 추후): 프로그램의 필수 경로가 아니므로 꺼져 있어도 모든 단계·판정이 그대로 돕니다(런타임 외부 API 의존 금지 원칙 — `docs/overview/philosophy.md`).
- **프론티어 비교의 전송 범위**: 우리 모델과 같은 벤치, 봉인분은 우리 최종 평가 뒤 1회·무보존 API·원천별 국외 처리 허용 확인 뒤에만(D2-0214 ⑤·D2-0218). 〔2026-11-20 사람 결정 D2-0557 ③: 원천의 국외 처리 금지 표시는 이 과제의 처리 제한이 아님 — 국외 처리 확인 조건이 함께 풀리는지는 프론티어 단계 계약 때 사람 확인; 재배포 금지 원천 문항 제외(D2-0207 ①)는 그대로〕 기본은 꺼져 있으며 원천 권리 행의 `cross_border_process`는 별도로 확인합니다. 이 문구가 기존 공개 벤치 한정·`send_sealed: false` 설명을 대체합니다.
- 인용 필수·쪽 인용·검색 실패 거절 시연은 **나중 과제**입니다(D2-0207 ①).

> 아래는 일선 경찰관이 쓰는 **시연 서버**(`eval serve`)가 생길 때의 완료 조건으로 기록만 남깁니다(D2-0029 — 나중 과제). 사람 결정 D2-0204 ④: 서비스용 검색 기능은 연구와 별개의 운영 기능으로 이 과제 밖이고, 검색에 기대는 두 항목(검색 점수 하한 거절 · 「긴 꼬리 지식의 정본은 RAG」)도 그 설계로만 남깁니다(config `serve.retriever`·`serve.refuse_below_retrieval_score` — 읽는 도구 없음). 인용 필수(`serve.citation_required` → 게이트 `safety.serve_uncited`)·출력 PII 필터(`serve.pii_output_filter` → `safety.serve_pii_leak`) 게이트는 서버가 생길 때까지 `pending_tool` 입니다.
- 검색 점수가 하한 미만이면 **답하지 않음**(거절).
- 답변에는 조문·판례와 쪽 인용(`page_basis` 포함)이 **반드시** 붙음. 인용 없는 답은 내보내지 않음.
- 「법률 자문이 아님」 표시.
- **출력 PII 필터(blocking)**: 주민번호·전화·계좌·여권·운전면허·외국인등록번호·이메일·차량번호·상세 주소가 답변에 나오면 가리고 기록합니다. 판례 사건번호·법령 인용은 가리지 않습니다(D2-0034).
- **긴 꼬리 지식의 정본은 RAG 이고, 검색이 약하면 거절**입니다. SFT 는 모르는 사실을 가르치지 않고(Gekhman 2405.05904), 양이 작은 문서는 CPT 로도 암기되지 않습니다.
- **과잉 거절 지표(경찰 과잉 거절셋 — 신뢰성 벤치의 회피형 거절률 ans3 는 보조, D2-0086 ⑤·D2-0099 ⑤)와 시연 거절 게이트는 별개**입니다. 과잉 거절을 줄이는 학습이 시연 거절 문턱을 낮추면 안 됩니다.

---

## 11. 실행 환경

| 항목 | 설계 |
|---|---|
| 이미지 (lock 은 이미지 단위: `containers/<image>/uv.lock`) | `data-cpu`(ingest·hwp2md·prep·derive·pbench·mix, pdf2md 본체) · `extract-gpu`(pdf2md 의 MinerU 엔진 환경 — flash 는 CPU, standard 는 GPU, D2-0174 ⑤) · `vllm`(~~synth~~ rephrase·qagen — D2-0436 ①, eval) · `train-hf`(cpt hf/automodel·sft·ckpt merge/import) · `train-megatron`(cpt megatron·ckpt convert, **나중**) · `rl`(rl). Curator 를 열면 `curate-gpu`(NGC `nemo-curator`, arm64·amd64)를 추가 |
| 실행기 | 인터페이스 다섯: `submit(job) -> handle`, `status(handle) -> {state, rc}`, `log_path(handle)`, `cancel(handle)`, 정적 `detect(run_dir)`(세 함수로는 분리 실행·재개가 안 됨, D2-0043). handle 은 run 디렉터리 안 파일(local `pid` + `os.kill(pid, 0)`, ssh `remote_dir + pid`). 도구는 **subprocess**(`python -m pmodel_<tool> … --out <dir>`)로 돌고 spine 은 `<dir>/manifest.json` 유무·유효성으로만 완료를 판정. stdout 파이프로 산출물을 넘기지 않음. **파일럿 표준 옵션**(§2.3 규칙 9, D2-0093 — 지금 받는 도구는 규칙 9 에 적힌 대로 ingest 하나; 이 행이 이름·값 꼴의 정본이고 도구 계약은 이를 따름): 모든 데이터 도구는 `--sample <꼴>`(꼴 다섯 — `files:<N>` · `fraction:<p>`(0 < p ≤ 1) · `rows:<M>`(고른 파일마다 앞 M 행) · `files:<N>,rows:<M>` · `fraction:<p>,rows:<M>` → 도구 파라미터 `sample = {files}` · `{fraction}` · `{rows_per_file}` 와 그 짝; 행 단위를 받는지는 도구 계약 — 장부 D2-0251 ⑥·D2-0253, 세부 spine.md §5.4)와, 레코드가 단위인 도구(prep·derive 등 — 파일 개념이 없는 입력)는 `--limit <레코드 N>` 을 같은 이름으로 받아 같은 명령·설정을 표본에 돌리고(옵션은 도구 파라미터라 캐시 키에 듦), 실행 기록에 소요 시간·최대 메모리와 전체 규모 외삽값을 남김; spine 은 파일럿 run 이 없거나 postcheck 를 통과하지 않은 단계의 전체 run 을 알림으로 표시(막지는 않음 — 알림 규칙은 spine.md §5.4). 지금은 `local`·`ssh`. **이 레시피는 `local` 만 씀** — 외부 GPU 를 쓰지 않으므로(사람 결정 D2-0147 ①, config `compute.external_gpu.enabled: false`) ssh 실행기 코드는 남지만 쓰이지 않음(켤 때의 전제 — 주소·계정·경로는 pmodel.toml `[hosts.<이름>]`, 출력 디스크 공유 — 는 `docs/tools/spine.md` §5.4). `slurm`(+Apptainer)은 만들지 않음(§12). NeMo-Run 은 의존 12개라 채택 안 함 |
| 저장 | `output/<도구>/<이름>/<id>/`(최종 산출물, §7) · `output/_runs/`(실행 기록) · `output/_partial/` · `output/_index/` · `output/_registry/`(사건 jsonl, `registry.db` 파생). `work/` 는 연구·빌드·venv·모델 캐시 전용. 둘 다 git 제외 |
| 오프라인 | **spine 이 모든 도구 실행에 `HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 WANDB_MODE=offline` 을 주입**하고(config `compute.offline` 이 true 일 때 — 기본값), 네트워크 단계(config `compute.network_stages` — `collect`, 모델 내려받기)**이면서 그 명령이 tool.toml `[commands.<명령>] network = true` 를 선언한 경우에만** 해제합니다(둘 다일 때 — 선언 없음 = 오프라인. 주입 조건의 정본 `docs/tools/spine.md` §5.4 「도구 실행 규약」)(15개 저장소 중 런타임에 강제하는 곳이 없었음). 모델 조달은 별도 단계(도구가 실행 중 내려받지 않음). **smoke = CPU·합성 fixture·네트워크 차단(pytest-socket)**으로 정의. **네트워크가 필요한 단계**(collect, 모델 내려받기)와 끊고 도는 단계를 구분해 표시. **오프라인 번들은 둘**(D2-0034): **P0** — data-cpu wheelhouse + `pmodel smoke` 가 네트워크 차단·빈 캐시·무sudo 에서 통과(P0 완료 조건). **P11(시연 전)** — 전체 번들: GPU 이미지(extract-gpu·vllm·train-hf·rl)와 digest, **모델 가중치 + 해시**(베이스·생성·심사 모델, BGE-m3, MinerU 모델, kiwi 모델, NER 모델), **rhwp 소스 + vendored crates + 빌드 스크립트**(D2-0017: glibc 때문에 소스 빌드. 또는 glibc 2.35/2.39 별 바이너리 2종), SBOM, 공개키. P0 번들은 smoke 전용이며 data-cpu wheelhouse 에 kiwi 모델·MinHash·rhwp 소스를 넣어 `convert --sample`·`clean --sample` 이 실엔진으로 도는지도 P0 에서 확인합니다. 설치 명령은 하나: `pmodel setup`(온라인) / `pmodel setup --offline bundle/`(D2-0041) |
| 하드웨어 현실 | A100 80GB PCIe ×2 가 **유일한 자원**(D2-0147 ①): 8B 전체 파라미터 CPT 는 FSDP + 활성화 체크포인팅으로 가능하지만 느림, ~~9B 는 메모리 경계(첫 GPU 창 실측은 취소 — D2-0172, 본 학습 인프라가 정해지면 다시 봄, Q2-110), 12B 이상은 학습 불가(기준점 추론만)~~ → D2-0383 ①: 크기 경계를 미리 두지 않음 — 후보 관문이 설정된 장비(`compute.gpus`·`gpu_memory_gb`)로 판단(지금 장비 값에서의 계산 예는 config `compute.external_gpu` 주석; 장비가 바뀌면 다시 계산). probe·파일럿 비교 갈래는 작은 대리 모델(`cpt.probe_proxy`·`experiments.proxy_model`), 주 모델 크기 학습은 판정 갈래만(D2-0162 ③). GPU 는 이 과제 전용(`compute.gpu_sharing: dedicated`, 사람 결정 D2-0171), 본 학습 장소는 미정(`compute.main_training_site`, D2-0172·Q2-110). 시간 수치는 `docs/plan/compute-budget.md`. PCIe 라서 TP 는 2 이하, FSDP·DP 위주 |
| aarch64 | 이 기계는 x86_64 라 aarch64 이미지는 만들지 않음(외부 GH200 을 쓰지 않음 — D2-0147 ①). NGC 의 nemo·automodel·curator·nemo-rl 이미지가 arm64 를 지원한다는 확인 기록만 남김 |

---

## 12. 지금 만들지 않는 것 (D2-0012)

- aarch64 이미지, megatron 엔진, slurm 실행기: 외부 자원을 다시 쓰기로 사람이 정할 때까지 만들지 않음(D2-0147 ① — x86_64 오프라인 번들은 P0·P11, §11)
- 삭제 요청 대응(tombstone·암호키 폐기·모델 회수): 비배포 PoC 이므로 배포 전환 시
- 다턴·MCP 의 학습 포함: 다음 주기 결정
- rl 엔진 비교: TRL 로 시작
- npy_mix 형식, OLMo-core 엔진: 삭제
- Guardrails, 양자화: 시연 요구가 생길 때
- 도구별 SemVer·태그 릴리스·문서 사이트·CITATION·SECURITY: 배포 전환 시(지금은 도구별 릴리스 절차 없음 — 도구 판 숫자는 도구마다 tool.toml 이 정하고 산출물 정체에 들어감, 저장소 판은 git sha; D2-0239 ②)
- 장부 분할: 하나 + scope 필드
- OpenLineage·MLflow 내보내기, ngram_index, Curator 엔진: 필요가 생길 때

**spine 규모 상한**(D2-0046): 「spine 이 도구보다 커지면 실패」로 봅니다. 문턱: `src/pmodel_core/**/*.py`(테스트·`spec/*.toml|json` 제외) **절대 7,000 코드 줄 이하**(처음 6,000 — D2-0046, 코드 줄로 세기 D2-0147 ④, 7,000 으로 올림 사람 결정 D2-0289 ③; 상수 자리 `scripts/measure_loc.py` `SPINE_MAX_LINES`), **도구 13개 중앙값의 2배 이하**, 런타임 의존 ≤ 10(typer·rich·pydantic·pyyaml 정도; NeMo-Run 12·OLMo-core 13 이 참고 상한). 「도구 평균 이하」(D2-0041)는 도구가 엔진 래퍼라 비현실적이어서 대체. spine 의 책임 목록(타입·manifest·승격·gate_once·장부·실행기·CLI)을 먼저 고정하고 그 밖은 금지. P0 끝에 `scripts/measure_loc.py` 로 측정해 기록하고 넘으면 결정 기록 없이는 진행하지 않습니다. P0 완료 조건은 **세로 한 줄 필수**(타입·manifest·승격·gate_once 토큰·철회 차단)와 **그 뒤**(권리 스키마·번들·조회 횟수·TOML CI)로 나눕니다(D2-0041).

---

## 13. 위험

| 위험 | 수준 | 대응 |
|---|---|---|
| 도메인 학습이 같은 SFT 의 CPT 없는 대조(B0)를 넘지 못함(옛 위험 「같은 크기 Instruct+RAG 를 넘지 못함」 — D2-0204 로 RAG 비교를 뺌) | 높음 | 기준점을 먼저 측정하고, ~~중단 규칙을 사전등록(D2-0015, 수정 D2-0025·0026)~~ → D2-0420: 분석 계획을 학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전)에 고정하고(중단 규칙은 뺌), RAFT(생성 없는 RAFT — 사람 저작 QA·원천 지문·검색 방해 문서, D2-0094 ②)·증류 경로를 둠 |
| 연산 자원 부족(A100 2장이 유일 — 외부 GPU 없음, D2-0147 ①) | 높음 | ~~학습 후보 9B 이하~~ → 학습 가능 여부는 후보 관문이 설정된 장비로 판단(D2-0383 ①), probe·파일럿 비교 갈래는 작은 대리 모델, 주 모델 크기 학습은 판정 갈래만(D2-0162 ③). 시간표는 `docs/plan/compute-budget.md` |
| 본 학습 장소 미정(사람 결정 D2-0172 — Q2-110) | 높음 | GPU 는 이 과제 전용(D2-0171 — 옛 「다른 vLLM 서비스와 나눔·창에서만」 위험은 닫힘). 학습 도구는 실행기(local·ssh)와 config `compute` 값만 바꾸면 되게 짓고, 그 전까지 변환·정제·파생·생성·파일럿 준비는 이 서버에서. 점유 중 GPU 단계를 막는 점검은 spine 회차(게시판 25번) |
| replay·일반 지시 데이터 조달 지연 | 높음 | P1 의 차단 요인으로 격상(위치 D2-0014, 데이터셋 목록 Q2-019) |
| 기출(PolQA)·외부 벤치 미반입이면 파일럿 ~~판정~~ 보고(D2-0420)를 못 함 | 중 | 기출은 이 기계의 읽기 전용 원본 보관소에 있어 지금 반입(교재는 반입 끝 — 게시판 20번), 외부 벤치 7종(~~판정~~ 보고 착수 조건은 핵심 5종 — D2-0128 ④)은 P1 안 네트워크 단계로 앞당김(D2-0162 ⑥, 게시판 21·22번) |
| 주 모델 계열 RL 의 거짓 이득(예: Qwen 계열 보고 — Spurious Rewards) | 중 | 무작위·형식 보상 통제, 다른 계열 교차(주 모델과 다른 계열 학습 후보 `cross-family-1` — D2-0162 ⑧; ~~9B 이하~~ → D2-0383 ①) |
| 재서술의 사실 왜곡 | 중 | 사실 보존 검사, probe 로 형식 선택 |
| 모델 생성 데이터의 양·품질을 전제한 계획(검증 인력 부족·소규모 모델 생성 품질 불확실·로컬 판정 불신) | 높음 | 설계 원칙 9(D2-0090, 뜻 정정 D2-0092 — 「쓰지 말자」가 아니라 「검증 가능한 조건 아래에서 씀」): 사람 저작 + 규칙 파생을 1차 재료로, CaseSynth·모델 생성 RAFT 채널은 조건(§4 synth 행의 7조건) 충족 전까지 기본값 0·보류이고 probe 로만 올림. 연 자리 셋(경찰 법령 문항·재서술·매뉴얼/교재/KCI 문항)의 생성물은 ~~「+생성」 한 갈래에서만 쓰고 핵심 비교는 생성 글 없음(D2-0162 ②④) — 생성이 실패해도 주 결과가 남음~~ → 사람 결정 D2-0210: 재서술·정답 감사 통과 생성 QA 가 **B1 레시피의 일부**라 생성이 본 CPT 파일럿의 선행 단계 — 위험이 커짐: 검사기 보정·정답 감사(D2-0132)를 못 넘으면 대량 생성 금지이고, 그때 B1 을 생성분 없이(원문 + 규칙 QA) 돌릴지 사람에게 물을지는 열린 결정 Q2-121. 모델 생성은 자동 품질 측정이 되고 표본 감사(수백 문항)로 검증 가능한 범위에서 부족한 자리만. 그 몫을 전제한 분량·일정은 「상한 시나리오」로 표기 |
| 판 결합(NeMo-RL·Curator·vLLM) | 중 | 이미지 단위 lock, NGC 다중 아키텍처 이미지를 바탕으로, TRL 대체 경로 |
| 과설계 | 중 | §12 의 미루기 목록, spine 규모 상한 |
| 설정 드리프트(문서·기본값·코드 불일치) | 중 | tool.toml·도움말·기본값을 pydantic 스키마에서 생성, CI 일치 검사, 제거 키 거부 게이트(D2-0042) |
| 공급망(레시피가 임의 코드를 실행) | 중 | `_target_` 금지, 등록된 이름만, 내려받은 데이터는 읽기만(D2-0042) |
| 오래 걸리는 데이터 작업의 「오류 → 수정 → 전량 재실행」 반복(v1: 재실행 12건, 사건기록 재생성 ~50h+, 카나리아 10회 17.6h 유휴 — `docs/research/2026-10-17_v1-long-run-failures.md`) | 높음 | 설계 원칙 10(D2-0093): 파일럿 표준 모드(§2.3 규칙 9 — 같은 명령·설정을 표본에 끝까지 돌려 postcheck 통과 뒤 전체), 소요·메모리 외삽 기록과 예상 배수(config `compute.extrapolation_alert_factor`) 초과 시 알림 → 운영자가 중단, 고침은 묶어서 한 번에, 긴 실행은 샤드 단위 재개, 실행 중 설정 변경 금지 |
| 재실행이 데이터를 망침 | 중 | run 디렉터리 결정적 키 + 불변 산출물 + `.tmp` 존재를 skip 기준으로 삼지 않음(D2-0043·0044) |
| 규격 조기 고정 | 중 | 타입과 manifest 까지만 고정하고, 도구 파라미터 스키마는 0.x 로 둠 |
