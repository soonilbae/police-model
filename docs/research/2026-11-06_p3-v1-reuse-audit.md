# 단계 3(P3) 설계용 — 1차 과제(v1, `dsm/`) 재사용 점검 (2026-11-06)

> 읽기 전용 조사. v1 코드는 **읽기만** 했고 실행·import 하지 않았습니다. v1 산출물(`/DATA/artifacts`)은 요약 수치(점수·건수·머리말)만 열었고, 시험 문항 글은 옮기지 않았습니다.
> 대조한 v2 문서: 계획 P3 절(`docs/plan/rebuild-plan.md` 「### P3.」)·결정 D2-0383·0384·0385·0388·설계 방향(`2026-11-06_p3-design-direction.md`)·`docs/tools/ckpt.md` §12·`pbench.md` §18·`eval.md` §14·v1 교훈 두 문서(`2026-10-17_v1-long-run-failures.md`·`2026-10-30_v1-datagen-defects.md`).
> 판정 네 가지: **복사**(그대로 복사 가능 — v2 도구 안으로 옮기고 import 경로만 정리) · **고쳐서**(고쳐서 재사용) · **참고**(설계 참고만) · **불가**(쓰지 않음 — 이유를 적음). v2 는 v1 을 import 하지 않으므로 「복사」도 v2 도구 안의 사본입니다(D2-0001·0007).

---

## 0. 맨 위 요약

### 0.1 바로 재사용할 것 — 상위 목록

| # | v1 위치 | 무엇 | 판정 | v2 자리 |
|---|---|---|---|---|
| 1 | `dsm/pipeline/stages/s03_augment/_s03lib/shards.py:917-932` `wilson()` | Wilson 95% 구간(순수 함수, n=0 처리 포함) | **복사** | eval §14.4 작은 표본 구간 · pbench §18.5 감사 오류율 카드(계획 P3 완료 조건 「Wilson 95%」) |
| 2 | `dsm/pipeline/stages/s12_reinforce/run.py:792-809` `_paired_cluster_ci()` + `:194-195` `_stable_rng()` | **묶음(기록) 단위 짝 bootstrap** 95% 구간 — Miller(arXiv:2411.00640) 식 | **고쳐서** (백분위 색인 비대칭 고침·시드 규칙·묶음 = 연결 성분) | eval §14.5 주 검정(D2-0384 A6) |
| 3 | `dsm/pipeline/stages/s04_evalset/run.py:856-916` `_stratified()`·`_largest_remainder()` | 층화 표본 + 최대잔여법 배분(합이 정확히 n, 결정적) | **복사** | pbench §18.5 표본 감사(`holdout.audit_sample_per_task`) · eval few-shot 표집 |
| 4 | `dsm/tools/chat_vector_check.py:30-40` `shapes_local()` | safetensors 머리(8바이트 길이 + JSON)만 읽어 텐서 이름·모양을 얻음 — torch 없이, 오프라인 | **고쳐서** (스냅숏 고르기를 revision 고정으로) | ckpt §12.1 어댑터 ④ 매개변수 셈(전체·텍스트 몸통)·떼어 낸 텐서 이름 audit, §12.2 ⑤ 장비 칸의 입력 |
| 5 | `dsm/research/2026-10-01_gemma4_base_eligibility.md` §2.1·§3.1~3.4·§4.4 | **텍스트 전용 클래스로 다중모달 체크포인트를 열면 오류 없이 난수가 됨**(키 겹침 0, 손실이 균일 분포보다 나쁨) · BOS 유무로 손실 5.7↔16.4 · 메모리는 「저장」 파라미터를 따름 | **참고**(핵심 근거) | ckpt §12.2 ③④ 왕복 시험의 음성 대조·「적재 시 누락·남는 키 0」 확인 칸 |
| 6 | `dsm/tools/harness/model.py:170-211` | BOS 접두를 「빈 문자열을 토크나이즈해 얻는」 계열 무관 규칙, 첫 토큰·접두는 점수에서 뺌 | **고쳐서** (같은 파일의 계열 이름 분기 `gemma4` 는 버림) | eval 순전파(§14.1 렌더 공통) · ckpt §12.2 ③ |
| 7 | `dsm/pipeline/dsm_core/blocklist.py:1-79` | 정규화 → n어절 슁글 해시(blake2b-64) · n 미만 짧은 글 전체 일치 항목 `w<k>:해시` · 조문 슁글 빼기 | **고쳐서** (n·단위 재보정, 전역 캐시 제거, 판 이름) | pbench §18.4 「학습 자료와의 실제 겹침」 대조(`contam_report`)·§18.7 KMMLU↔기출 대조의 「긴 글」 쪽 |
| 8 | `dsm/pipeline/stages/s04_evalset/run.py:1710-1782`·`:1880-1888` | 짧은 글 규칙(최소 어절·「내용 없는 답 토큰」 어휘 제외) · **표면 변형 등재**(원순서·**보기 정렬**·보기 단독·발문 단독) | **고쳐서** | pbench §18.1 「기출은 줄기 + 정렬한 보기」·짧은 질문 완전 일치 쪽 |
| 9 | `dsm/pipeline/stages/s03_augment/_s03lib/benchgate.py:727-790` `blind_baselines()` | 찍기 기준선 둘(균등 1/가지수·다수 정답 비율)과 하위 칸의 한쪽 쏠림 표시 | **고쳐서** (v1 문항 꼴 열쇠 `_ask_key` 를 과제 카드 필드로) | pbench 문항 카드 「우연 정답률·선택지만 기준선」(D2-0128 ③) |
| 10 | `dsm/tools/harness/generation.py:176-215` `extract_answer()` | 생성형 답 추출 규칙 ①~⑤(표식 뒤 → 「정답은 X」 → 단독 보기 → 마지막 줄 → 보기 본문 일치, 생각 구간 지움, 본문 속 숫자 줍지 않음) | **고쳐서** (한국어 꼴 「③·(다)·㉢」 더하고 「둘 이상이면 오답」 규칙) | eval §14.3 `extract-1` 의 출발 재료 |

### 0.2 피해야 할 v1 교훈 (단계 3 관련, 자세한 근거 §6)

1. **조용한 오적재** — 공식 다중모달 체크포인트를 텍스트 전용 클래스로 열면 예외 없이 난수 가중치가 됨(v1 실측). 반입 「성공」을 믿지 말고 **로그 확률 왕복 + 누락 키 0 + 기준 손실 범위**로 확인해야 함 → ckpt §12.2 ③④ 그대로 유지·강화.
2. **렌더 불일치가 점수를 찍기 수준으로 떨어뜨림** — v1 선별에서 지시 모델(Gemma 4 IT)을 base 꼴 우도 프롬프트로 재 기출 정답률이 찍기 근처(약 0.23, 4지선다)였고 예측이 첫 보기로 쏠림. → 렌더는 등록부 선언대로(eval §14.1), 지시 모델 행은 render-2, 예측 분포를 늘 함께 기록.
3. **측정 조건이 본 학습 조건과 달랐음** — 학습 가능성(feasibility)을 처음엔 카드 한 장·옵티마이저 없이 재서 판정했고, 뒤에 8장·ZeRO-3 실측 도구를 따로 만들어야 했음. 같은 사실(12B 의 32K OOM)을 한 단위는 기록하고 다른 단위는 예외로 멈춰 **앞서 잰 값을 통째로 잃음**(D-0643). → ⑤ 장비 칸은 config 장비 값의 **식**이 정본, 실측은 보조이고 OOM 은 「측정 결과」로 기록.
4. **겹침 대조의 숫자가 측정으로 정해진 적이 없음** — 13어절 슁글은 끝까지 `PENDING_MEASUREMENT`(원 출처 GPT-3 도 「보수적으로 크게」 잡은 값), 짧은 글(13어절 미만)이 기출 발문의 57%·KMMLU 79% 라 슁글이 하나도 안 남. IDF 보조 점수는 본 실행에서 새로 잡은 문항 0. → A1 길이 적응형·표본 정밀도로 끝값 등록(pbench §18.1) 방향이 맞음.
5. **판정이 점 추정 문턱·독립 가정 위에 섬** — v1 게이트는 `polqa_dev_acc − base_acc ≥ 0.08` 꼴(구간 없음), 짝 비교는 McNemar 만 규정, 묶음 설계효과는 조사에서 「유효 표본 1,600 → 약 400」으로 드러났으나 판정식에 되먹지 않음. 동결 게이트를 ADR 로 여러 번 고침. → 묶음 bootstrap 주 검정 + 작동특성을 **사전 등록 전에** 숫자로(이미 D2-0384).
6. **선별이 결론 없이 끝남** — v1 은 선별·비교 파일럿 사슬에 수 주를 썼지만 `base_selection.status` 는 끝까지 `PENDING_PILOTS`(사람 선정 미기록). 짧은 CPT 비교 파일럿이 비용의 대부분. → v2 는 짧은 CPT 탐침 없음(D2-0384 B4)·관문 먼저.
7. **자기 인증 검사** — v1 탈오염 게이트 셋이 「거르는 조건 = 세는 조건」이라 구조상 실패할 수 없었음(`dsm/tools/decontam_audit.py` 머리말). → pbench·mix 의 겹침 측정은 산출물에서 **처음부터 다시 세는** 독립 검산(postcheck)으로.

### 0.3 영역별 판정 집계

| 영역 | 복사 | 고쳐서 | 참고 | 불가 | 대표 항목 |
|---|---:|---:|---:|---:|---|
| 1. 모델 반입 관문 | 0 | 4 | 7 | 3 | 고쳐서: safetensors 머리 읽기·BOS 규칙·후보 조달 확인·fertility / 참고: 다중모달 오적재·BOS·저장 대 활성 메모리 실측 기록 / 불가: 카드 한 장 실측 판정·계열 인자 하드코딩 생성 클라이언트·라이선스 대조(없음) |
| 2. 판정 통계·사전 등록 | 2 | 1 | 6 | 3 | 복사: Wilson·층화 배분 / 고쳐서: 묶음 짝 bootstrap / 참고: 설계효과 셈·MDE 표·동결 장치 / 불가: McNemar 단독 주 검정·점 추정 문턱·사전 등록 틀(없음) |
| 3. 보존·차단목록·오염 대조 | 0 | 5 | 7 | 3 | 고쳐서: 슁글·짧은 글·표면 변형·찍기 기준선·기출 발문 대조 / 참고: IDF 보조 점수·독립 재계산·조문 인용 이중 점수 / 불가: 조립 단계 전용 정방향 차단·실행 중 HF 내려받기·삼중 따옴표 복구(이미 이식) |
| 4. 후보 선별 | 0 | 0 | 5 | 5 | 참고: 「이진 관문 먼저」 순서·조건 통제·토크나이저 불일치 교훈·결과표 꼴 / 불가: 짧은 CPT 비교 파일럿·에이전트·서빙 축·chat vector 관문·환경 변수 스위치 |
| 5. 하네스(목록만) | — | — | — | — | §5 |

---

## 1. 모델 반입 관문 (ckpt import — 구조 어댑터·텍스트 몸통·왕복·장비·라이선스·채팅 틀/생각 모드)

**결론**: v1 에는 「반입 도구」라 부를 하나의 자리가 없습니다. 조달 확인은 `s07_screen` 에, 키·모양 대조는 chat vector 관문에, 적재 규칙은 평가 하네스 어댑터에, 메모리 실측은 별도 도구에 흩어져 있었고, **왕복 시험(저장 → 다시 적재 → 같은 로그 확률)은 어디에도 없습니다.** 라이선스 대조 코드도 없습니다(계약 주석뿐). 가져올 것은 작은 함수 몇 개와, 무엇보다 **실측으로 찾은 함정 목록**입니다.

| # | v1 위치(줄) | 하는 일 | 품질(시험·결함) | v2 원칙 | 판정 | v2 자리 |
|---|---|---|---|---|---|---|
| 1-1 | `pipeline/stages/s07_screen/run.py:227-269` `_hf_snapshot`·`_has_weights`·`_has_tokenizer`·`availability` | HF 캐시에서 스냅숏을 찾아 가중치(`*.safetensors`/`*.bin`)·토크나이저 유무와 「미획득」 사유를 냄 | 시험 없음. **결함: 지정 revision 이 캐시에 없으면 가장 최근 스냅숏으로 조용히 대체**(:236-238) — 판 고정이 깨짐 | 오프라인 ✓, 계열 가정 없음 ✓ | **고쳐서** — revision 없으면 대체하지 말고 `model_files_missing` | ckpt §11.2 CK-09 · §12.2 ② |
| 1-2 | `tools/chat_vector_check.py:30-40` `shapes_local` | safetensors 앞 8바이트(머리 길이) + JSON 머리만 읽어 `{텐서 이름: 모양}` | 표준 라이브러리만. 시험 없음. 같은 파일 `local_snapshot`(:22-27)도 최신 스냅숏 대체 결함 | 오프라인 ✓ (같은 파일의 `shapes()`·`vocab()` 은 **원격**(`get_safetensors_metadata`·`hf_hub_download`) — 불가) | **고쳐서**(머리 읽기만) | ckpt §12.1 어댑터 ④ 매개변수 셈, 떼어 낸 텐서 목록 audit, §12.2 ⑤ 입력 |
| 1-3 | `pipeline/stages/s07_screen/run.py:756-877` `unit_b1_chatvector`·`_compare_state_dicts` | base↔IT 키 집합·모양·임베딩 행 수 대조 | 증거 「간접」 표시까지 함(좋은 태도). 임베딩 키를 이름(`embed_tokens.weight`)으로 찾음 — 계열 가정 | — | **참고** — 비교 대상(키·모양)과 「증명하지 못하는 것」을 적는 꼴만. chat vector 관문 자체는 P3 범위 밖 | ckpt §12.2 ④ 의 「다시 적재 뒤 키·모양 같음」 보조 확인 |
| 1-4 | `pipeline/stages/s07_screen/run.py:643-668` `_vocab_size` | 어휘 크기를 설정 이름이 아니라 **실제 임베딩 행 수**로 읽음(Gemma 4 통합 설정은 최상위에 `vocab_size` 가 없음 — 실측 AttributeError) | 실측 근거 있음 | 계열 무관 ✓ | **참고**(규칙으로) | ckpt 어댑터 접점 「구조 표지 확인」 — 이름 대신 텐서에서 읽는 원칙 |
| 1-5 | `tools/harness/model.py:131-211` `HFCausalLM` | transformers 적재·후보 로그 확률·본문 로그 확률. BOS 접두를 `tok("", add_special_tokens=True)` 로 얻음(:170-173), 접두·첫 토큰은 점수에서 뺌(:203-211) | README 스스로 「한 번도 돌지 않았다」(뒤에 선별에서 처음 돔). **`model_type.startswith("gemma4")` 계열 분기**(:160) — D2-0383 위반 꼴. 후보마다 순전파를 따로 함(느림, 결과는 맞음) | 계열 분기 ✗ | **고쳐서** — BOS 규칙·접두 제외는 가져오고, 모델 클래스 선택은 등록부 `arch` → 어댑터 표로 | eval 순전파 · ckpt §12.2 ③ |
| 1-6 | `research/2026-10-01_gemma4_base_eligibility.md` §2.1·§3.1~3.4 | ① BOS 없으면 손실 16.37, 붙이면 5.72(균일 분포 12.48보다 나쁨) ② 다중모달 공식 저장소 가중치 이름은 `model.language_model.*`, 텍스트 전용 클래스는 `model.*` 를 기대 → **겹침 0, 예외 없이 난수 초기화**(손실 14.4) ③ 되는 경로: 전체 래퍼로 열고 비텍스트 동결(경로 A) / 접두 떼어 낸 사본(경로 B, 미검증) / vLLM 은 접두 매핑을 이미 가짐 ④ 비텍스트 비율 0.44~5.98% | 실측 기록(메타 장치 키 대조·손실). 「사람이 정할 것」 절 포함 | 조사 문서 | **참고(핵심)** | ckpt §12.1 어댑터 ② 「텍스트 몸통 꺼내기」의 선택지와 함정 · §12.3 ⑤ 시험의 음성 대조(「접두 안 맞는 클래스로 연 대역 → ③ 이 잡음」) |
| 1-7 | 같은 문서 §4.3~4.4 | 계산량(6ND)은 **활성**을, 메모리는 **저장** 파라미터를 따름 — 「E4B 는 4B 모델이 아님」(전체 학습 120GB) | 셈 근거 명시 | — | **참고** | ckpt §12.2 ⑤ 장비 칸: 세는 매개변수 = 꺼낸 텍스트 몸통의 **저장** 텐서(층별 임베딩 등 조회표 포함) — 활성 수로 세면 과소 |
| 1-8 | `pipeline/stages/s07_screen/run.py:597-726` `unit_b1_feasibility`·`_measure_feasibility` | 무작위 토큰으로 한 걸음 순전파+역전파 → 최대 메모리·처리량 | **결함: 카드 한 장·옵티마이저 상태 없음**이라 본 학습 조건이 아님(뒤 도구 머리말이 스스로 지적). OOM 처리는 했으나 다른 단위와 처리 방식이 갈림(D-0643) | GPU 실측 — v2 ⑤ 칸은 식 계산 | **불가**(판정용) / 참고(OOM 을 결과로 기록하는 꼴) | — |
| 1-9 | `/DATA/dsm/repo/worktree/tools/parallel_probe.py`(261줄, v1 작업 사본) | 8장 FSDP2·DeepSpeed ZeRO-3 로 15걸음 실측(난수 토큰 — 메모리·처리량은 모양이 정함), 랭크별 최대 메모리 | 실측 기록 `/DATA/artifacts/_ops/parallel_probe_*.json`(예: 12B·8장·ZeRO-3·seq 8,192 카드당 할당 최고 23.4GiB). 경로가 `/home/dsm/...` 로 박힘, v1 `tools/train` 에 의존 | 실행 때 GPU, 하드코딩 경로 ✗ | **참고** — 식(16바이트/파라미터)이 맞는지 한 번 대조하는 선택 실측의 설계 재료(cpt 쪽 메모리 사전 검사 회차) | cpt precheck(뒤) · compute-budget 문서 |
| 1-10 | `tools/b0_fertility.py`(156줄) | 토크나이저만 열어 채널별 글자/토큰 → 코퍼스 가중 fertility | 채널 경로가 v1 원천 디렉터리로 박힘(:31-37). 방향(글자/토큰, 높을수록 효율) 주석이 좋음 | GPU 없음 ✓, v1 경로 의존 ✗ | **고쳐서** — 입력을 `clean_text_jsonl` 표본으로 | ckpt §11.1 `fertility = full` |
| 1-11 | `contracts/models.yaml:7-76` `checkpoints` | 등록부: `hf_id`·`revision`(전체 SHA)·`kind`·`params`·`released`·`pretrain_cutoff`·`attn_implementation`·`thinking: {control: enable_thinking}`·`multimodal`·`tokenizer_change` 주석 | 사람이 읽기 좋은 주석 많음. `thinking.control` 이 한 계열의 인자 이름 | 계열 가정 ✗ | **참고** — v2 등록부(`base_model.models.<이름>`)가 이미 더 일반적(`off_method`·`off_value`·`license`) | config `base_model` 머리 주석 |
| 1-12 | `tools/harness/generation.py:66-90`·`:100-140` | 생성 서버(OpenAI 호환 HTTP·Vertex)에 `chat_template_kwargs: {"enable_thinking": …}` 를 넘김 · 외부 API 는 `thinking_budget=0` | 계열 인자 이름 하드코딩, 외부 API·네트워크 | ✗ | **불가** — v2 는 등록부 `thinking` 선언에서 렌더(eval §14.1) | — |
| 1-13 | 라이선스 | v1 에는 **학습 후보 라이선스 허용 목록·대조 코드 없음**. 계약 주석(`benchmarks.yaml` 벤치 라이선스, gemma4 조사 §5)만 | — | — | **불가(없음)** — v2 새로 작성(D2-0388: Apache-2.0·MIT·BSD-2/3) | ckpt §12.2 ⑥ |
| 1-14 | `research/2026-10-01_gemma4_base_eligibility.md` §5, `contracts/models.yaml:35-76`(Qwen3.5-9B-Base 의 `multimodal: true`·`tokenizer_change`) | 「후보를 바꾸면 토크나이저 기준 승인값이 전부 다시 계산된다」 기록 | — | — | **참고** | v2 는 `tokenizer_line` 으로 이미 분리 — 교훈만 |

**영역 1 정리 — v2 에 더할 것(계약 문안 후보, 구현 회차 몫)**
- 왕복 시험 ③④ 에 **적재 보고(누락·남는 키 수) = 0** 을 칸으로 더함(1-6 ②: 손실만 보면 「낮지는 않은데 이상한」 경우를 놓칠 수 있고, 키 겹침 0 은 기계로 바로 잡힘).
- ③ 의 고정 확인 문항에 **기준 손실 범위**(균일 분포 `ln(어휘 크기)` 보다 충분히 낮음)를 보조로 — 난수 적재는 균일보다 나쁨(1-6 ①②).
- BOS 규칙은 「빈 문자열을 토크나이즈한 접두」로 계열 무관하게(1-5), base 와 지시판 토크나이저가 BOS 를 달리 붙이는 경우를 audit 에 남김(1-6 ①: 지시판 토크나이저는 BOS 를 자동으로 붙이지 않은 사례).
- 스냅숏 선택은 **revision 정확 일치만**(1-1·1-2 의 「최신으로 대체」 금지).

---

## 2. 판정 통계·사전 등록 (묶음 bootstrap·McNemar mid-p·Wilson·작동특성·중단 규칙·사전 등록 틀)

**결론**: v1 에는 통계 **함수**는 몇 개 있고(문항 bootstrap·묶음 짝 bootstrap·Wilson), **McNemar 는 검정력 숫자로만**(코드 없음, mid-p 없음), **작동특성 시뮬레이션·사전 등록 문서 틀은 없습니다**(v2 는 이미 `scripts/research/stop_rule_oc_v3.py` 가 있음). v1 조사 문서가 묶음 설계효과·Kish 가중 효과를 이미 셈해 두어 근거 재료로 쓸 수 있습니다.

| # | v1 위치(줄) | 하는 일 | 품질 | v2 원칙 | 판정 | v2 자리 |
|---|---|---|---|---|---|---|
| 2-1 | `pipeline/stages/s03_augment/_s03lib/shards.py:917-932` `wilson(k, n, z=1.96)` | (추정치, 하한, 상한) — n=0 이면 (0, 0, 1) | 순수 함수, 공식 표준. 반올림 4자리(보고용 — 판정 계산에는 반올림 전 값을 쓰도록 함수 밖에서) | ✓ | **복사** | eval §14.4 · pbench §18.5 감사 카드 |
| 2-2 | `pipeline/stages/s12_reinforce/run.py:792-809` `_paired_cluster_ci` (+ `:194-195` `_stable_rng`) | 묶음(기록)마다 짝 차이 목록 → 묶음을 복원 재표집 → 풀린 문항 평균 → 백분위 95% | 근거 문헌 명시(Miller 2024 §2.2·§4.2). **결함: 하한 색인 `int(0.025·B) − 1`·상한 `int(0.975·B)` 가 비대칭**(하한이 한 칸 아래) · 시드 = 문자열 sha256 mod 2³² · 시험 없음(실행 경로가 스텁) | 결정적 ✓ | **고쳐서** — 색인을 한 규칙으로(예 하한 `⌊0.025(B−1)⌋`·상한 `⌈0.975(B−1)⌉` 또는 v2 eval `bootstrap_ci` 와 같은 규칙), 묶음 = pbench `group_id`(연결 성분), 음성 대조 시험(묶음 무시 재표집 → 구간이 좁아짐, eval §14.7 ⑥) | eval §14.5 주 검정 |
| 2-3 | `tools/harness/likelihood.py:160-182` `_bootstrap_ci`·`_ci_seed` | 문항 단위 백분위 bootstrap, **시드를 (배터리·모델·문항 id) 의 blake2b 에서 유도** | 「없는 값을 코드가 지어내지 않는다」는 설명이 좋음. 문항 독립 가정 | ✓ | **참고** — v2 eval `scoring.py:174` 에 문항 bootstrap 이 이미 있음. 시드 유도 규칙만 비교 | eval 기존 구현과 대조 |
| 2-4 | `tools/harness/likelihood.py:95-120` `per_item` 주석 | 「요약만 남기면 짝을 복원할 수 없다 — 문항별 정오·로그 확률을 남겨라」 | 원칙 | ✓ | **참고** — v2 `eval_trace.jsonl`·문항 단위 결과가 이미 같은 원칙 | — |
| 2-5 | McNemar | 코드 없음. `contracts/benchmarks.yaml:407-411`(기출 248~250 에서 단일 ±6.2pp·독립 비교 8.8pp·「쌍체 검정 필수」), `:1892-1896`(KoBBQ MDE), `contracts/gates.yaml:987-992`(KMMLU 짝 차이 MDE 표 — 불일치율별) | 정규근사 MDE 식 `(z_a+z_b)√(p_d/n)` | — | **불가**(McNemar 를 주 검정으로 둔 규정) / **참고**(MDE 표 — 사전 등록의 검정력 칸 재료) | eval §14.5 민감도(mid-p 는 새로 작성) |
| 2-6 | `research/2026-10-07_benchmark_design_deepdive.md` §0.2·§5.1 | 묶음 설계효과 `1+(m−1)ρ` × Kish 가중 `n·Σw²/(Σw)²` → 「1,600 문항이 유효 약 400」·McNemar 표본 크기 식 | 셈 과정 명시, 문헌 [검증]/[기존지식] 표시 | — | **참고** — 묶음 bootstrap 을 주 검정으로 한 근거(A6)의 보강 재료 | 1차 사전 등록 문서의 「왜 묶음인가」 절 |
| 2-7 | `contracts/gates.yaml:954-1003` `g_pretrain`(frozen) | `polqa_dev_acc − base_acc ≥ 0.08`, `kmmlu_drop ≤ 3.0` — 점 추정 문턱 | 단위를 %p→비율로 고치려고 동결 게이트를 ADR 로 변경(D-0541), 게이트 소유 스테이지 이전(D-0551) | — | **불가**(판정 꼴) · 교훈 §6 | — |
| 2-8 | `contracts/gates.yaml:1-17` 머리말 + `frozen`/`frozen_change` | 동결 게이트는 ADR 없이 값 변경 불가 | 장치는 좋았으나 실제로 여러 번 바뀜 | — | **참고** — v2 「분석 코드 해시 고정 + 사람 서명」(계획 P3 baseline·판정 행)의 선례 | 사전 등록 문서 |
| 2-9 | `contracts/models.yaml:1485-1520` `staged.stop_rule` + `pipeline/stages/s08_select/cpt_pilot.py:159-260` `_loglog_slope`·`_stop_verdict` | 비교 파일럿 1단계 끝 ΔBPB 수준(선두의 절반 미만) **과** 마지막 30% 로그-로그 기울기 둘 다일 때 끊기 · 「끊기 ≠ 탈락」 | 계약에만 있고 구현이 없던 기간이 있었음(D-0645 ㉠) | — | **참고** — P3 아님(짧은 CPT 탐침 없음, B4). P7.5 학습 곡선 판단 재료 | (뒤) 학습 곡선 지점 판정 |
| 2-10 | `contracts/benchmarks.yaml:2082-2085` | IFEval 유지율 문턱의 모의 4,000회(검출력·오경보) — 수치만, 코드 미확인 | — | — | **참고** — 「문턱마다 작동특성을 적는」 형식의 선례 | 사전 등록 작동특성 표 |
| 2-11 | 사전 등록 문서 틀 | **v1 에 없음** — 「사전등록」은 계약 주석·ADR 로만 | — | — | **불가(없음)** — v2 새로 작성 | 계획 P3 「P3 말 1차 사전 등록」 |
| 2-12 | `pipeline/stages/s04_evalset/run.py:856-916` `_stratified`·`_largest_remainder` | 층 크기 비례 배분(내림 → 소수부 큰 층부터, 동률은 이름순) + 층 안 시드 표집 — 합이 정확히 n | 실측 근거 주석(11층에서 `round()` 합이 1 모자랐음). 층 순서 정렬로 난수 소비 고정 | 결정적 ✓ | **복사** | pbench §18.5 표본 감사(과제별 100 · 신뢰성 범죄 하위셋) |

**영역 2 정리**: 복사·고쳐서 가져올 것은 2-1·2-2(그리고 2-3 의 시드 유도 생각)뿐입니다. 작동특성 재계산은 v2 의 `stop_rule_oc_v3.py` 가 출발점이고 v1 에 대응물이 없습니다. McNemar mid-p 는 새로 쓰되(정확 이항 + 반 확률), v1 MDE 표(2-5)는 사전 등록 검정력 칸의 대조값으로 쓸 수 있습니다.

---

## 3. 보존 분할·차단목록·오염 대조 (근접 중복·연결 성분·2층 차단목록·n-gram 겹침·탐침)

**결론**: v1 평가 쪽에는 **MinHash/LSH·연결 성분이 없습니다**(MinHash 는 v1 정제 `s02_clean/run.py:1928-2060` 에만 — v2 `tools/prep/src/pmodel_prep/dedup.py` 가 이미 그 후계). 기출의 해마다 되풀이 출제는 **정규화 뒤 완전 일치**로만 묶었고, 오염 대조는 **어절 13-gram 슁글 + 짧은 글 전체 일치 + IDF 보조 점수**였습니다. A1 의 길이 적응형 근접 중복은 v2 prep 의 MinHash·연결 성분 코드를 pbench 로 복사하는 쪽이 맞고, v1 에서는 짧은 쪽(완전 일치)·표면 변형·짧은 글 규칙·찍기 기준선을 가져옵니다.

| # | v1 위치(줄) | 하는 일 | 품질 | v2 원칙 | 판정 | v2 자리 |
|---|---|---|---|---|---|---|
| 3-1 | `pipeline/dsm_core/blocklist.py:20-79` | `norm_tokens`(NFC·소문자·문장부호→공백·공백 분할), `hash16`(blake2b-64), `shingles(n)`, `short_text_entry`(n 미만 전체 문자열 `w<어절수>:해시`), `statute_shingles`(조문 본문 슁글 집합 — 빼기용) | 시험 없음. **전역 캐시 `_STATUTE_CACHE`**(:56), pyarrow 지연 import. 쓰는 쪽·읽는 쪽이 한 함수를 공유하려고 만든 자리(v1 교훈 — v2 `norm.py` 머리말이 이미 인용) | 전역 상태 ✗(고침), 오프라인 ✓ | **고쳐서** — ① 단위(어절 vs 글자) 와 n 을 표본 정밀도로 정함(13 은 GPT-3 의 보수값, v1 내내 `PENDING_MEASUREMENT`) ② 캐시는 인스턴스로 ③ 판 이름 | pbench §18.4 겹침 대조(학습 자료 쪽, `contam_report`) · §18.7 |
| 3-2 | `pipeline/stages/s04_evalset/run.py:1710-1782` `blocklist_short_text*`·`blocklist_answer_token_vocab`·`short_entry` | 짧은 글은 전체 일치로 등재, **최소 어절 미만·「내용 없는 답 토큰만」(O/X·갑을 개수 꼴)은 빼고 셈**, 버린 것을 사유별로 셈 | 실측 근거 주석(3~4어절 28건 중 22건이 답 토큰). 정규화가 어휘를 지우는 경우(`○`·`×`)를 헤더에 경고 | ✓ | **고쳐서** — 어휘는 config 로, 길이 적응 문턱(A1)과 같은 축에 | pbench §18.1 짧은 질문 완전 일치 쪽 |
| 3-3 | `pipeline/stages/s04_evalset/run.py:1880-1888` | 기출 한 문항을 **네 표면형**으로 등재: 원순서(발문+지문+보기) · **보기 정렬** · 보기 단독 · 발문 단독 | 보기 순서 섞기 우회를 막는 장치. 보기 단독 등재는 오탐 위험(짧은 보기) — 3-2 규칙으로 걸러짐 | ✓ | **고쳐서** | pbench §18.1 「기출은 줄기 + 정렬한 보기」의 직접 선례 |
| 3-4 | `pipeline/stages/s04_evalset/run.py:143-150`(`stem_key`)·`:397-470`(`unit_stem_link`) | 발문 NFC + 공백 전부 제거 → 완전 일치로 해마다 되풀이 출제를 묶고 few-shot 예시 풀에서 뺌 | 실측으로 규칙을 고름(`SP04_evalset/research/2026-08-23_first_real_run.md` §1.1: 원문 일치 60/57 · **NFC+공백 제거 63/60** · +괄호주석 제거 72/69) · 2026 적격 250 중 **63(25%)이 옛 회차와 같은 발문** · 발문만 봄(보기 무시) | ✓ | **고쳐서** — 「줄기 + 정렬 보기」로 넓히고, v2 `norm-1`(NFC·casefold·공백·문장부호 제거)과 같은 정규화 판을 쓰는지 대조(괄호주석 제거 여부는 표본으로) | pbench §18.1 짧은 쪽 끝 · 기출 묶음 열쇠 |
| 3-5 | `pipeline/stages/s04_evalset/run.py:1784-2008` `unit_blocklist` + 산출 머리말 `/DATA/artifacts/blocklist/v0.idx` | v0 = 기출 2026(+표면형) · 공개 벤치 test · 보존 PPL 문서 → 슁글 133만·짧은 항목 390 · 원천별 통계·빠진 원천을 머리말에 적음 · 조문 인용 예외 → `statute_quoted_items.json` | 「없는 것을 헤더에 적는다」·「버린 것도 고유 수로」 태도가 좋음. 시판 교재는 PDF 라 못 넣음 | 실행 때 KB 파일 의존 | **참고** — v2 차단목록은 이미 2층(id 층 + 파생 층, `pbench.md` §4.3). 가져올 것은 머리말 통계 꼴·「빠진 원천」 기록 | pbench `blocklist` measure |
| 3-6 | 조문 인용 예외(D-0518): `blocklist.py:55-79`·`run.py:1817-1825`·`tools/harness/likelihood.py:244-250` `by_statute_quoted` | 13-gram 차단이 법령 원문 약 3% 를 학습에서 지우는 문제 → 조문 슁글은 등재하지 않고, 평가 때 「조문 인용 / 나머지」 두 점수 | 선별 결과에서 기출 248 중 48 이 조문 인용 표시 | ✓ | **참고** — v2 는 이미 「원천 문서는 파생 층으로 막지 않음」(D2-0125). 「겹친 문항을 따로 점수 내기」는 §18.4 「탐침 양성 제외」 민감도와 같은 꼴 | eval 민감도 열 |
| 3-7 | `pipeline/dsm_core/contam_score.py`(244줄) | Olmo 3 decon 식 IDF 가중 겹침 보조 점수(5어절, 길이 감쇠, 정답 근접, 「뜨거운」 n-gram 제외) — **보고 전용** | `selfcheck()`(:198-236: 샌 문항·바꿔 쓴 문항·조문 인용 문항 + 결정성) 있음. 단순화 ①~⑨ 를 조사 문서(`SP04_evalset/research/2026-09-30_olmo3_contamination_score.md`)에 적음. **본 실행 결과**(`/DATA/artifacts/data/train/_decontam/secondary_summary.json`): 문항 9,314 · 학습 청크 1,016만 주사 · 표시 1 · **「13-gram 은 안 걸렸는데 보조 점수가 높은」 문항 0** · 「13-gram 만」 551(조문·상투구 겹침으로 해석) | 오프라인 ✓ | **참고** — 새로 잡은 것이 0 이라 주 대조로는 근거 없음. §18.4 의 참고 열 후보로만(구현 우선순위 낮음) | (선택) pbench `contam_report` 보조 열 |
| 3-8 | `pipeline/stages/s03_augment/_s03lib/benchgate.py:727-790` `blind_baselines` | 균등(1/가지수)·다수 정답 비율 기준선, 하위 칸별 쏠림·한쪽만 있는 칸 이름 | 실측으로 쏠림을 잡은 이력(한 축 81.5% → 고친 뒤 기록, `contracts/benchmarks.yaml:1264-1278`). v1 결함 문서도 「좋았던 것」으로 꼽음(R-E4) | v1 문항 꼴 열쇠 `_ask_key` ✗ | **고쳐서** — 열쇠를 과제 카드 필드(과제·정답 꼴)로 | pbench 문항 카드 |
| 3-9 | `tools/decontam_audit.py`·`tools/suspect_audit.py` 머리말 | 「`measured` 를 읽지 않고 산출물에서 처음부터 다시 센다 — 둘이 갈리면 그것이 발견」, 자기 인증 게이트 셋의 구조적 결함 지적 | 원칙 | ✓ | **참고** | pbench·mix postcheck 의 독립 검산 원칙 |
| 3-10 | `tools/blocklist_impact.py` | 차단목록 판이 바뀔 때 학습 코퍼스 표본에서 「새 판에서만 걸리는」 양과 원인 배터리를 셈 | — | ✓ | **참고** | mix 의 차단 measure · pbench v0.1 의 「빠지는 토큰 표」(계획 P3 고정 전 측정 B11) |
| 3-11 | `tools/no_context_probe.py`·`tools/context_gain.py` | 원문 없이 풀리는 비율(찍기 보정, 여러 모델 다수결) · 맥락 이득 Δlog p | 둘 다 서빙 끝점(HTTP)을 씀. 「판정하지 않는다·임계를 박지 않는다」 | 네트워크·서빙 ✗(고치면 가능) | **참고** | 문항 카드 「문맥 없이 풀기」 — eval 이 오프라인 순전파로 |
| 3-12 | `pipeline/stages/s04_evalset/run.py:131-136` `repair_json` | 파이썬식 삼중 따옴표 → JSON 문자열 복구 | 옛 회차 12파일도 같은 손상(첫 실행 기록 §2) | — | **불가(이미 이식)** — v2 `tools/ingest/src/pmodel_ingest/adapters/benchitems.py` 가 같은 고침을 가짐 | — |
| 3-13 | `pipeline/stages/s04_evalset/run.py:939-1376` `unit_bench`(공개 벤치 반입) | revision 고정으로 HF 에서 **실행 중 내려받기**(:703-704, :1194-1195) | — | 오프라인 ✗ | **불가** — v2 는 P1 ingest 에서 판·해시 고정(D2-0162 ⑥) | — |
| 3-14 | v1 의 정방향 차단 자리(`contracts/corpora.yaml:104` `blocklist_required: s06#decontam`) | 차단목록을 조립(s06)에서만 적용 | v1 결함 문서 §7 이 이미 지적 | — | **불가** — v2 는 생산 도구마다 postcheck 로 | — |
| 3-15 | `pipeline/stages/s05_caseqa/run.py:249-350` `_unit_split` | 합성 기록 단위로 분할·층화 | 생성 문항용 | — | **참고**(묶음 분할의 선례일 뿐 — v2 는 연결 성분) | — |

**v1 에 없어서 v2 가 새로 해야 하는 것**
- **질문 근접 중복의 MinHash·LSH·연결 성분**: v1 평가 쪽에 없음 → v2 `tools/prep/src/pmodel_prep/dedup.py`(한 번 훑기 MinHash·LSH 밴드·정확 Jaccard·연결 성분, 결정적 `crc32`)를 pbench 로 **복사**하는 것이 지름길(v2 안 코드 — 단, 도구 간 import 금지 원칙대로 사본).
- **KMMLU 의 경찰 관련 출처 문항 ↔ 기출 보존분 대조**(§18.7 ①): v1 은 KMMLU 를 `Criminal-Law 200·Law 1000` 부분집합으로 썼고(`contracts/benchmarks.yaml:103`, 첫 실행 기록 §1) 공개 벤치를 차단목록에 넣기만 했을 뿐, **KMMLU 문항과 기출 문항 사이의 겹침은 잰 적이 없습니다.** 새 일.
- **문항 시점·모델 공개일 대조**: v1 등록부에 `released`·`pretrain_cutoff` 칸은 있었으나(`models.yaml:18-19`) 시점 분리 점수 코드는 없음.

---

## 4. 후보 선별(screen) — v1 `SP07_screen`·`SP08_select` 의 절차와 결과

### 4.1 v1 절차

- **s07(무학습 선별)** — 단위 8·산출 9(`SP07_screen/design/design_s07_screen.md` §1·§2): 이진 둘(학습 가능성·chat vector 호환)을 **먼저**, 그 뒤 fertility·기출/공개 벤치 우도 채점·긴맥락 BPB(2K/8K/32K)·추론 E1~E5·에이전트 대리·서빙. 게이트 `g_screen` 은 사람 체크리스트(기계 판정 없음). 측정 조건 통제(같은 `max_length`·잘림 0·base 는 우도·IT 는 생성 섞지 않음·few-shot 동결·revision 고정, 같은 문서 §3).
- **s08(학습 후 판정)** — 세 후보 전부 짧은 전체 CPT 비교 파일럿(9억 토큰, 단계식 끊기) → mini-SFT → 사람 선정용 결과표(`SP08_select/design/design_s08_select.md` §1·§8). 자동 가중 판정은 D-0256 으로 삭제.

### 4.2 v1 결과(요약 수치만 — `/DATA/artifacts/results/b1/`)

| 후보 | 기출 시범 우도 정확도(248문항, 시드 1개 예) | KMMLU(1,800) | 비고 |
|---|---:|---:|---|
| Qwen3.5-9B-Base | 0.524 | 0.559 | 조문 인용 문항 0.396 / 나머지 0.555 |
| Qwen3-8B-Base | 0.431 | 0.552 | |
| Gemma 4 12B base | 0.411 | 0.533 | 12B 단일 카드 32K OOM |
| Qwen3-8B(IT) | 0.423 | — | |
| Gemma 4 12B IT | **0.230** | — | 예측이 첫 보기로 쏠림(103/248) — base 꼴 렌더로 지시 모델을 잰 결과로 보임 |

- 학습 가능성: 처음엔 카드 한 장으로 재다 OOM·import 경합으로 실패(D-0639), 뒤에 8장 ZeRO-3 실측으로 통과 기록(`results/b1/feasibility.json` — 카드당 할당 최고 23.4GiB @8K, 47.6GiB @32K).
- `g_screen` 은 2026-10-15 사람 승인(`/DATA/artifacts/gates/g_screen.json`), **그러나 베이스 선정은 끝내 기록되지 않음**(`contracts/models.yaml:1387-1390` `status: PENDING_PILOTS`, `selected: null`).

### 4.3 판정

| # | v1 위치 | 무엇 | 판정 | 이유 / v2 자리 |
|---|---|---|---|---|
| 4-1 | s07 「이진 관문 먼저 — 실패하면 그 후보 경로가 통째로 사라진다」(설계 §2) | 순서 원칙 | **참고** | v2 ckpt §12.2 「관문 먼저」와 같음 — 근거로 인용 |
| 4-2 | s07 측정 조건 통제(설계 §3) | 같은 `max_length`·잘림 > 0 이면 무효·혼용 금지·동결 해시 | **참고** | eval §14.1 결과 기록(`bundle.json.render`)과 겹침 — 「잘림 > 0 이면 무효」는 eval measures 에 이미 `too_long_ids` |
| 4-3 | `pipeline/stages/s07_screen/run.py:1128-1155` `_polqa_task_bpb` + 조사 `2026-09-06_b1_screen_implementation.md` §4 ④ | 정답 BPB — **조건 문자열이 계약에 없어 구현이 정함(「사람 확인 대상」)** | **참고**(교훈) | eval §14.4 정답 BPB 는 조건 문자열(렌더)을 판으로 고정해야 함 |
| 4-4 | `SP08_select/design/design_s08_select.md` §6.1~6.2 | 「토크나이저가 다른 후보에 한 토크나이저로 만든 자료를 먹이면, 작은 어휘 쪽 id 는 큰 쪽 표에서 유효해 **조용히** 돌아간다」 → 비교 기준은 문서(바이트) | **참고** | 선별의 도메인 BPB 는 후보마다 자기 토크나이저 + 바이트 분모(이미 BPB 정의), 글자 수로 자름(`models.yaml:1514` 주석과 같은 이유) |
| 4-5 | s08 비교 파일럿(`cpt_pilot.py`·`run_arm`) | 짧은 전체 CPT 3팔 | **불가** | D2-0384 B4 — 짧은 CPT 탐침 없음. v1 에서 비용의 대부분이었고 결론에 이르지 못함 |
| 4-6 | s07 `b4_agent_proxy`·`b5_serving` | 에이전트 대리·서빙 처리량 | **불가** | 배포 비교층 제외(D2-0204), 에이전트 없음 |
| 4-7 | s07 `b1_chatvector` | chat vector 이식 가능성 관문 | **불가**(P3 관문으로는) | v2 후보 관문 ①~⑥ 에 없음. 키·모양 대조 함수만 1-2·1-3 으로 |
| 4-8 | s07 `b1_reasoning`(E1~E5) | 생각 모드 관찰 — 표집 파라미터 결정 대기로 막힘 | **불가** | 기준점은 생각 끔·탐욕(B1·B2) |
| 4-9 | s08 결과표·동률 순서(`models.yaml#base_selection.tie_break_order`, D-0522) | 사람 선정용 표 꼴 | **참고** | screen 보고 「후보마다 관문 통과·탈락 이유」 + 순위 안정성(eval §14.6) |
| 4-10 | v1 의 「이 단위는 GPU 를 쓰니 기본 꺼짐(`DSM_S07_LOAD_MODELS`)」 | 환경 변수로 실측을 켬 | **불가** | v2 는 설정 파일·레시피 run 으로(환경 변수 스위치 없음) |

---

## 5. 평가 하네스 — 나중에 쓸 수 있는 것 목록 (참고만, 평가 프로그램은 별도 과제 진행을 보고 구체화)

| v1 위치 | 쓸 만한 점 | 주의 |
|---|---|---|
| `tools/harness/likelihood.py` | 보기 **문자** 우도 argmax(본문 우도는 부정형 발문에서 체계적으로 반대 — 머리말 설명), 동점은 첫 후보, **후보 토큰 길이를 프롬프트에 이어 붙인 뒤** 잼(:129-141), 잘림·길이 불균일은 점수 아닌 위반, 예측 분포 기록 | v2 eval `scoring.py` 에 대부분 이미 있음 — 대조용 |
| `tools/harness/generation.py:176-215` `extract_answer` | 생성형 답 추출 규칙 순서·「본문 속 숫자 줍지 않음」 | 0.1 의 #10 — 한국어 보기 표기 추가 |
| `tools/harness/generative_mcq.py` | 보기 순서 순환 치환 × 프롬프트 변형, 보기 밖 응답은 분모에서 빼고 비율 보고, KoBBQ 지표 | 서빙 끝점 의존 → 오프라인 엔진으로 |
| `tools/harness/perplexity.py` | 채널별 BPB 병기 | — |
| `tools/harness/selfcheck.py` | 모델 없이 도는 종단 시험 사례(동점·잘림·불균일·알려진 정답률에서 CI) | v2 EV 시험의 음성 대조 아이디어 |
| `tools/harness/ifeval_ko/` | allganize/IFEval-Ko @54199e3 의 Apache-2.0 이식본(규칙 채점, 판정자 모델 없음) | koifeval 채점에 쓸 때 원 저작권 머리말 유지 |
| `pipeline/stages/s04_evalset/run.py:557-700` `unit_fewshot` | few-shot 을 (시드 × 과목)마다 동결, 평가 문항과 같은 발문 묶음의 예시를 뺌 | base 고정 few-shot(eval §14.6) 재료 |
| `pipeline/stages/s04_evalset/run.py:1454-1522` `body_ratio`·`ppl_exclude_rules` | 보존 PPL 문서를 한글 비율로 거름 | 도메인 BPB 표본 고르기 참고 |
| **쓰지 않음**: `rubric_judge.py`(LLM 심사 — §14.3 채점은 전부 규칙), `agent_episode.py`(에이전트), `proxy_sft.py`(등록만), `generation.py` 의 OpenAI 호환·Vertex 클라이언트(네트워크·외부 API — 같은 파일 `_cred_from_bashrc`(:164)는 셸 설정에서 자격 증명을 읽음, 옮기지 않음), `pipeline/stages/s04_evalset/run.py:2550-2710` `unit_frontier`(프론티어 외부 API — v2 는 선택 보고 단계뿐) | | |

---

## 6. v1 이 단계 3 에 해당하는 일에서 실패했거나 문제가 된 것 (교훈)

| # | 무엇이 | 근거(v1) | 원인 | v2 에 주는 것 |
|---|---|---|---|---|
| L1 | 텍스트 전용 클래스로 다중모달 공식 체크포인트를 열면 예외 없이 난수 가중치, HF 공식 문서 예제도 그 꼴 | `research/2026-10-01_gemma4_base_eligibility.md` §3.3 | 가중치 이름 접두 불일치 + 적재 경고만 냄 | ckpt 왕복 시험 ③④ + **누락·남는 키 0** 칸, 음성 대조 시험 |
| L2 | BOS 를 안 붙이면 손실이 균일 분포보다 나쁨, 지시판 토크나이저는 자동으로 안 붙인 경우 | 같은 문서 §2.1 | 계열마다 토크나이저 규칙 다름 | BOS 접두는 토크나이저에서 얻고 audit 에 남김 |
| L3 | 지시 모델을 base 꼴 우도 렌더로 재 찍기 근처 점수·첫 보기 쏠림 | `/DATA/artifacts/results/b1/polqa_pilot/likelihood_G-it_*.json` | 렌더가 모델 성격 무시 | render-1/2 를 등록부 선언으로(eval §14.1), 예측 분포 상시 기록 |
| L4 | 학습 가능성을 카드 한 장·옵티마이저 없이 재 판정, 뒤에 조건을 바꿔 다시 잼 | `/DATA/dsm/repo/worktree/tools/parallel_probe.py` 머리말, `run.py:671-726` | 단위가 카드를 하나씩 빌리는 구조에 측정 조건이 끌려감 | ⑤ 장비 칸 = config 장비 값의 **식**(저장 파라미터 × 16바이트), 실측은 보조 |
| L5 | 같은 OOM 사실을 한 단위는 기록, 다른 단위는 예외로 멈춰 앞서 잰 값까지 소실 · 메모리 미해제로 190GiB 점유 · import 경합 | `contracts/decisions.jsonl` D-0639·D-0643 | 측정 실패와 측정 결과를 구분하지 않음 | 후보 관문은 칸마다 `{name, step, ok, reason}` 로 기록하고 다음 칸·다음 후보로 넘어감(ckpt §12.2), 후보 = 따로 실행 |
| L6 | 지정 revision 이 없으면 최신 스냅숏으로 조용히 대체 | `s07_screen/run.py:236-238`, `tools/chat_vector_check.py:22-27` | 편의 대체 | revision 정확 일치만, 없으면 `model_files_missing` |
| L7 | 겹침 대조 n(13)이 끝까지 측정 미정, 짧은 글은 슁글이 안 생김(기출 발문 단독 57%·보기 28.8%·KMMLU 79.3% 가 13어절 미만) | `run.py:1704-1709` 주석, `v0.idx` 머리말 `n_gram_status=PENDING_MEASUREMENT`, `research/2026-10-07_benchmark_design_deepdive.md` §4.2 | 문헌값을 출발값으로 둔 채 보정 회차가 없음 | A1 길이 적응형 + 끝값을 표본 정밀도로 등록(pbench §18.1) |
| L8 | IDF 보조 점수를 공들여 이식했지만 본 실행에서 새로 잡은 문항 0 | `secondary_summary.json` | 어절 단위·한국어에서 미검증, 보고 전용 | 참고 열 이상으로 우선순위를 두지 않음 — 대조의 주는 실제 겹침(A5) |
| L9 | 조문 인용 때문에 13-gram 차단이 법령 원문을 지움 → 예외 + 이중 점수로 땜질 | `research/2026-09-29_eval_safety_data_decisions.md` §4, D-0518 | 차단 단위가 문항과 원문을 구분하지 않음 | 원천 문서는 파생 층으로 막지 않음(D2-0125 — 이미), 겹친 문항은 민감도 열로 |
| L10 | 탈오염 게이트 셋이 자기 인증(구조상 0) | `tools/decontam_audit.py` 머리말 | 거르는 조건과 세는 조건이 같음 | postcheck 는 산출물에서 독립 재계산 |
| L11 | 판정 문턱이 점 추정, 묶음·가중 설계효과가 판정에 되먹지 않음, 동결 게이트를 ADR 로 거듭 변경 | `contracts/gates.yaml:954-1003`, `research/2026-10-07_benchmark_design_deepdive.md` §0.2·§5.1, D-0541·D-0551 | 문턱 먼저, 검정력은 나중 | 작동특성·묶음 bootstrap 을 사전 등록 **전에** 숫자로, 분석 코드 해시 고정(계획 P3) |
| L12 | 「계약에 있는데 읽는 코드가 없다」 — 단계식 끊기·처리량 실측이 문서에만 | D-0645 ㉠, `parallel_probe.py` 머리말 | 선언과 구현의 대조 부재 | v2 계약 문안의 각 항목은 구현 회차 시험 번호와 짝(ckpt §12.3·eval §14.7 이미 그 꼴) |
| L13 | 선별·비교 파일럿 사슬이 수 주 걸리고 베이스 선정은 끝내 미기록 | `contracts/models.yaml:1387-1390`, D-0641~0646 | 짧은 CPT 비교를 선별의 필수 단계로 둠 | 관문 + 무학습 지표로 상위 2~3(B4), 사람 결정 기록을 완료 조건에 |
| L14 | 평가 문항을 학습과 같은 생성기·틀로 만들고 경계선 문항을 안 읽고 출고, 2차 심사를 에이전트가 함 | `docs/research/2026-10-30_v1-datagen-defects.md` §6 | 하한을 채우려는 설계 | D2-0385 ② — 판정 묶음은 사람 저작만(pbench §18.10·eval §14.8) |

---

## 7. v2 에 이미 있어 v1 에서 가져올 필요 없는 것 (중복 이식 방지)

- 파생 층 정규화 `norm-1`(v1 교훈을 머리말에 인용) — `tools/pbench/src/pmodel_pbench/norm.py`.
- 삼중 따옴표 JSON 복구 — `tools/ingest/src/pmodel_ingest/adapters/benchitems.py`.
- MinHash·LSH·연결 성분 — `tools/prep/src/pmodel_prep/dedup.py`(pbench 로 사본).
- 문항 bootstrap·정답 BPB·보기 회전·첫 최댓값 — `tools/eval/src/pmodel_eval/scoring.py`.
- 중단 규칙 작동특성 모의 — `scripts/research/stop_rule_oc_v3.py`.
- 전체 학습 메모리 식(16바이트/파라미터) — config `compute.external_gpu` 주석.
- tokenizer_line(토크나이저 정체성) — `tools/ckpt` 판 1.

## 8. 이 조사의 한계

- v1 코드를 실행하지 않았으므로 「결함」은 코드 읽기와 v1 자체 기록(결정 장부·조사 문서·산출 머리말)에 근거합니다. 2-2 의 백분위 색인 비대칭은 코드 읽기로만 확인했습니다.
- v1 의 McNemar·모의(2-5·2-10)는 계약 주석의 수치만 봤고 계산 코드를 찾지 못했습니다(에이전트 세션에서 손으로 셈한 값으로 보임).
- `/DATA/dsm/repo/worktree/` 는 `dsm/` 과 다른 v1 작업 사본입니다 — `parallel_probe.py` 하나만 머리말을 읽었습니다.
- v1 선별 점수는 시드 하나·요약 칸만 옮겼습니다(문항 글·문항별 결과는 열지 않음).
