# verdict — 판정 통계 · 작동특성 · 사전 등록 — 계약 초안(판 0, 문안만 — 구현 없음, 2026-11-06)

> 근거: 사람 결정 D2-0384 A2·A3·A6(주 검정 = 묶음 bootstrap, McNemar mid-p 는 민감도, 「악화」 규칙 유지 + 오경보 등록, 감사 강등 작동특성 등록) · D2-0389 ①(평가 프로그램은 뒤로, 지금은 반입 관문과 **판정 통계·사전 등록 틀**) · D2-0390(v1 재사용 점검 반영) · 계획 `docs/plan/rebuild-plan.md` P3 「고정 전 측정」의 등록 검정 코드(T-12)와 「P3 말 1차 사전 등록」·P7.5 · config `stop_rule.*`·`holdout.*`·`eval.bootstrap_n`. 조사: `docs/research/2026-11-06_p3-holdout-contamination-stats.md` §3(판정 통계)·`2026-11-06_p3-v1-reuse-audit.md` 영역 2 · 옛 규칙 문서 `docs/research/2026-10-14_stop-rule.md` §6·§8·§9(대체된 칸은 장부가 이김).
>
> **이 문서가 왜 따로 있나**: 판정 통계와 사전 등록은 eval(문항을 재는 하네스)과 수명주기가 다르고(eval 2판은 D2-0389 로 뒤로, 사전 등록은 P3 말에 필요), 실행 환경이 다르며(이 일은 CPU·numpy 만 — eval 은 GPU 이미지), 산출(작동특성 표·사전 등록 문서·판정 기록)을 단독으로 다시 쓸 가치가 있습니다 — 설계 §2.2 의 (a)(b)(c) 셋 모두. 그래서 **독립 도구 `verdict`(판정)** 로 두기를 추천하지만, 새 도구는 결정 기록이 필요하므로(설계 §2.2) **자리는 사람이 정할 일**입니다(§10 열린 결정 후보 ①). 다른 자리(eval 하위 명령·pbench 하위 명령)를 고르면 명령 이름만 옮기고 아래 계약은 그대로 씁니다. **파일 이름 `verdict.md` 는 추천 자리를 따른 임시** — 다른 자리로 정해지면 이 문서를 그 도구 문서의 절로 옮김.
>
> 2026 시험 문항 원문·기출 본문은 이 문서·산출물·measures·사전 등록 문서 어디에도 싣지 않습니다(문항 **id** 만).
>
> **D2-0420(사람 결정 2026-11-10) — 이 도구의 판정 몫이 빠졌습니다.** 학습 중단 규칙(판정 G1·G2·N1·GO, 판정 시험 `gate_once`, 작동특성·오경보율 표, 판정 기본 행동)을 이 과제에서 뺐으므로 아래 §2~§6 의 「판정·작동특성·판정식·중단·GO」 서술은 **옛 결정(역사 기록)** 입니다. **구현은 지우지 않고**, 레시피 단계 `prereg_oc`·`prereg` 는 꺼 둔 채(`stop_rule.prereg_enabled = false`) 두며, 이 도구를 **「분석 계획 고정(주 지표·비교·통계 방법·보고 표) + 결과 보고 통계(효과 크기·신뢰구간)」 용도로 다시 정의할지는 다음 계약 회차 안건**입니다(§12). 분석 계획 고정 시점은 사람 확인 2026-11-10 로 P3 말이 아니라 학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전 — B0·B1 을 처음 비교하기 전, 곧 학습한 모델의 평가 결과를 처음 보기 전)입니다. **[D2-0428(2026-11-11)]** tier 이름 `gate_once` 는 **`final_aux`(최종 보조 봉인 묶음 — 판정이 아니라 보고)로 이름·뜻이 바뀜**(정본 spine.md §5.7 · pbench.md §18.13). 이 도구 안의 `gate_once`(보존 ID 목록 뷰의 키·`prereg.json` 의 `holdout_id_lists`·`TEST_ID` 등)는 **옛 판정 시험 몫의 이름**이라 tier 이름 변경의 대상이 아니고, 이 도구의 재정의(Q2-149 ①) 회차에 정리합니다 — 이번에 바꾸지 않음. 또 spine 이 봉인 열기에 요구하던 「그 단계 frozen 판정 게이트의 `frozen_decision` 번호」는 **삭제**되므로 §10 ①·§8 의 이 조건에 기댄 서술(「spine 의 빈틈」 ④ 등)은 사라진 제약의 기록입니다.

## 1. 하는 일 — 명령 셋과 라이브러리 하나

| 명령 | 시점 | 입력 → 산출 |
|---|---|---|
| `verdict oc` | P3 말(사전 등록 전) | 보존 ID 목록 v0.1(판정 몫의 묶음 크기 — 문항 글 없음) + config → `oc`: `oc_table`(작동특성 표) |
| `verdict prereg` | P3 말 | `oc_table`@approved + 보존 ID 목록 v0.1 + config → `prereg`: `preregistration`(사전 등록 문서 + 기계용 값 + 가짜 자료로 돌린 판정) |
| `verdict judge` | P7.5(판정 시험 1회 뒤) | `preregistration`@approved + 문항 단위 점수(B0·B1 시드 2 — 판정 몫, 학습 곡선 지점 — 개발 평가 몫) → `verdict`: `outcome_record`(판정 하나 + 근거 수치 + 민감도) |

- **라이브러리 `pmodel_verdict/stats.py`**(정본): 묶음 bootstrap · 구간 규칙 · McNemar mid-p · Wilson · 층화 최대잔여 배분 · 시드 유도. pbench(표본 감사 표집·감사 카드 Wilson — pbench.md §18.5)와 eval(소표본 구간 — eval.md §14.4)은 이 파일의 **바이트 같은 사본**을 둠(tokline 사본 선례 — ckpt.md §10; 계약 시험이 sha256 대조). 도구끼리 import 하지 않음.
- 판정 결과는 게이트가 아니라 **pilot 단계의 판정 기록**이고 사람 결정으로 갑니다(gates.toml 머리 · spine.md 「중단 규칙(pilot) 계약 회차」 문단). 판정 자체는 코드가 냅니다(사람이 결과를 보고 판정하지 않음 — spine T8).

## 2. 통계 정의(판 이름으로 고정 — 판이 바뀌면 사전 등록도 새로)

**자료 꼴**: 판정 몫 문항 i 마다 과제 t(config `stop_rule.g1_tasks`), 묶음 g(i) = pbench 분할의 **연결 성분**(eval_suite·id_registry 의 `group_id` — pbench.md §18.2), B0 정오 y₀(i) ∈ {0,1}, B1 정오 = 데이터 순서 시드 2개의 평균 y₁(i) ∈ {0, ½, 1}(옛 규칙 문서 §6 「시드」 — 결합은 문항별 평균), 차이 d(i) = y₁(i) − y₀(i). 과제 효과 Δ_t = 문항 평균 d, G1 합산 Δ = Σ_t w_t Δ_t(w_t = config `stop_rule.g1_task_weight` — equal 이면 1/K).

| 판 | 정의 |
|---|---|
| `cb-1` 묶음 bootstrap(주 검정 — D2-0384 A6) | 층 = 과제. 층 t 안의 묶음 G_t(묶음 id 정렬)를 같은 수만큼 **복원 재표집**, 재표본 효과 Δ_t* = (뽑힌 묶음의 d 합) ÷ (뽑힌 묶음의 문항 수 합)(Miller 2024 §2.2 의 비율 꼴). 과제를 가로지르는 묶음(한 묶음에 G1 과제 둘 이상)은 따로 한 층으로 함께 뽑고 그 수를 measure `verdict.cross_task_groups` 로(기대 0). 과제별 구간·합산 구간·「악화」 판정은 **같은 재표본**에서. 재표본 수 B = config `eval.bootstrap_n`(지금 10,000 — 같은 키를 씀, 새 키 없음) |
| `ci-1` 구간 규칙 | 재표본 값 B 개를 정렬, k = ⌊(α/2)(B+1)⌋(α = 0.05), 하한 = 아래에서 k 번째, 상한 = 위에서 k 번째 — **양 꼬리 수가 언제나 같음**. B = 10,000 이면 k = 250(하한 250번째·상한 9,751번째). v1 `s12_reinforce/run.py:808-809`(하한 색인 `int(0.025B) − 1`·상한 `int(0.975B)`)은 0.025B 가 정수가 아니면 꼬리 수가 갈리고, v2 eval `scoring.py` `bootstrap_ci`(`int(0.025(n−1))`·`int(round(0.975(n−1)))`)는 n = 10,000 에서 꼬리가 249·250 으로 갈림 — eval 은 다음 판에 사본으로 바꿈(§9) |
| `seed-1` 시드 | 64비트 시드 = sha256(`<사전 등록 content_id>|<시험 id>|<비교 이름>`) 앞 8바이트(big-endian). 난수기 = numpy `Generator(PCG64(시드))`, 층 순서(과제 이름 정렬)대로 층마다 `integers(0, |G_t|, size=|G_t|)` 를 재표본마다. numpy 판은 이미지 lock 이 고정하고 기록에 적음. v1 의 「문자열 sha256 → 시드」 생각(`s12_reinforce/run.py:194-195`·`tools/harness/likelihood.py:160-182`)을 따르되 사전 등록 id 에 묶음 |
| `mn-1` McNemar mid-p(민감도) | 시드마다·과제마다 b = #{B1 맞고 B0 틀림}, c = 반대, n = b + c, m = min(b, c). p = min(1, 2·[Σ_{x≤m} C(n,x)/2ⁿ − ½·C(n,m)/2ⁿ]), n = 0 이면 1. 정수·분수로 정확히 셈(Fagerland 2013). 문항 독립을 가정하므로 민감도 — 주 검정과 판단이 갈리면 주 검정을 따르고 둘 다 보고(eval.md §14.5), 갈림 표시 `verdict.midp_disagree` |
| `wl-1` Wilson(소표본 — 과목별 하위 점수·감사 100) | v1 `s03_augment/_s03lib/shards.py:917-932` `wilson()` 복사. 고칠 점: 함수 안 반올림(4자리) 제거(판정·재계산은 반올림 전 값, 반올림은 보고 표에서만) · z = Φ⁻¹(0.975)(`statistics.NormalDist`) · n = 0 이면 추정치 null·구간 [0, 1] |
| `jb-1` 베타 사후 구간(소표본 보조 열 — eval.md §14.4·pbench.md §18.5 의 「Wilson·베타 사후」 중 베타) | Jeffreys 사전: Beta(k + ½, n − k + ½) 의 2.5%·97.5% 분위 — 정칙화 불완전 베타 함수의 역을 이분법으로(연분수 전개, 표준 라이브러리만 — scipy 에 기대지 않음). 판정에 쓰지 않고 Wilson 옆 보조 열. n = 0 이면 [0, 1] |
| `lr-1` 층화 최대잔여 배분 | v1 `s04_evalset/run.py:876-909` `_largest_remainder` **그대로 복사**(내림 → 소수부 큰 층부터, 동률은 층 이름, 층 용량 넘지 않음 — 합이 정확히 n). 층 안 고르기(v1 `:858-873` `_stratified` 의 `random.Random(seed).sample`)는 **고쳐서**: 층 안 id 를 sha256(`<시드>|<id>`) 순으로 세워 앞 k 개 — 파이썬 판에 기대지 않고, 묶음에 문항이 더해져도 이미 뽑힌 것이 덜 흔들림 |
| `iut-1` GO 쪽 | GO = 모든 조건 충족(교집합-합집합 검정, Berger 1982) — 조건마다 단측 2.5% 이면 거짓 GO ≤ 2.5%, **다중 비교 보정 없음**(근거로 인용) |
| `worse-1` 「악화」 쪽 | 어느 과제든 Δ_t 의 `ci-1` 상한 < 0(config `stop_rule.g1_any_task_negative`). 합집합이라 효과가 모두 0 일 때의 오경보율을 **사전 등록에 숫자로**(D2-0384 A2 — 규칙은 유지, 보정 없음) |

- **추세(학습 곡선)** — 중단 조건의 둘째 칸 「지점별 추세가 양(+)이 아님」(D2-0128 ②)은 **정의가 정해진 적이 없었음 → 사람 결정 D2-0392 ②: `ci_slope_positive`** → config `stop_rule.trend_rule`(null — 사람 값, §10 ②). 정해진 정의로 개발 평가(main) 지점별 B1 − B0 을 config `experiments.learning_curve_checkpoints` 에 회귀(기울기)하고, 구간은 `cb-1` 을 지점 공통 재표본으로.
- **기출 과목별 하위 점수**(config `holdout.polqa_subject_subscores`, D2-0162 ⑦): 모델마다 `wl-1`, 차이는 `mn-1` p 만 — 판정에 쓰지 않음(보고). 과목 필드는 원천이 적어 둔 값.
- **채택하지 않음**: 수백 문항 미만의 정규 근사·단순 bootstrap 구간(Bowyer 2025) · 사후 검정력 보고(Card 2020 — 사전 등록 문서에 「판정 뒤 사후 검정력을 보고하지 않음」 문장) · McNemar 를 주 검정으로(v1 규정 — 감사 2-5 불가) · 점 추정 문턱(v1 `contracts/gates.yaml:954-1003` — 감사 2-7 불가).

## 3. 작동특성 — `verdict oc`

- **무엇을 내나**(사전 등록 문서에 숫자로 들어감):
  1. **「악화」 오경보율** — 모든 과제 효과 0. 해석 값(과제 독립·단측 2.5% 씩): K = 2 → 4.94% · **K = 3 → 7.31%** · K = 4 → 9.63%(㉠ 2026-11-06 `1 − 0.975^K` 계산; 지금 `g1_tasks` 는 셋). 시뮬레이션 값: 실제 묶음 크기(보존 ID 목록의 판정 몫)와 묶음 내 상관 가정 격자, B1 공유로 생기는 과제 사이 양의 상관 포함 — 해석 값보다 낮게 나오는 것이 기대(조사 A §3.2).
  2. **감사 강등 작동특성**(D2-0384 A3 — config `holdout.audit_sample_per_task` = 100, 관측 오류율 > `audit_max_error_rate` 0.10 이면 강등 = 11건 이상): 참 오류율 3% → 0.000 · 5% → 0.011 · 7% → 0.091 · 10% → 0.417 · 12% → 0.666 · 15% → 0.901 · 20% → 0.994(㉠ 정확 이항 꼬리 — 시뮬레이션이 아니라 닫힌 식이 정본, 위 두 config 값에서 다시 셈).
  3. **판정 확률표** — 효과 시나리오 × 가정 격자마다 {중단, 악화, GO, 판단 불가} 확률. 시나리오 = 도구 상수(효과 0 · 고른 작은 효과 · 문턱 근처 · 기대 효과 config `stop_rule.min_cpt_gain_pp` · 한 과제만 음수 둘 — `scripts/research/stop_rule_oc_v3.py` 의 시나리오 꼴을 출발점으로, 그 스크립트의 옛 규칙(ρ 환산·시스템 비교)은 버림).
  4. **거짓 GO**(효과 0) — `iut-1` 에 따라 2.5% 이하여야 함 · **거짓 중단**(가족 단위, 효과 > 0 시나리오) — 계획 P3 「null 10만 회 이상」.
  5. 「어떤 measures 에서도 판정이 정확히 하나」 격자 전수 + 무작위 결과(D2-0032·0036).
- **모형**: 문항 정오를 묶음 임의효과(묶음 내 상관 ρ_g)·기준 정답률·불일치율 ψ·시드 사이 일치로 생성(가정 격자 = 도구 상수, 기록에 전부). 반복 수: 효과 0 은 100,000 이상, 나머지 20,000 이상, 몬테카를로 표준오차를 칸마다.
- **빠른 길과 대조**: 반복마다 B = 10,000 재표본은 비싸므로 작동특성 표는 **묶음 강건 표준오차**(같은 층·같은 비율 꼴)로 구간을 내는 빠른 길로 계산하고, 무작위 200 반복은 실제 `cb-1` 로 돌려 두 길의 판정 일치율을 표에 적음(일치율이 낮으면 그 사실을 사전 등록 문서에 — 숨기지 않음).
- **판정 함수는 judge 와 같은 코드**(`table-1` — §6). 작동특성을 낸 코드와 판정하는 코드가 다르면 등록이 뜻이 없음.

## 4. 사전 등록 문서의 틀 — `verdict prereg`(1차, P3 말 — config `stop_rule.preregistration` 의 `p3_end`)

`prereg.md`(사람이 읽음 — 도구 상수 틀 `PREREG_TEMPLATE_V2` 를 값으로 채움. **틀 판 2(D2-0398)**: 머리에 「서명하는 내용」을 쉬운 한국어(존댓말, 내부 식별자·결정 번호·「게이트」 없이 — 「판정 기준」)로 먼저 두고, 식별자·항목별 상세는 뒤의 부록으로 보냄. 서명하는 사람이 기관 담당자라 식별자 목록을 읽고 서명할 수 없기 때문. 문서의 모든 문장은 존댓말. 기출 긍정형·부정형 차는 이 요약에 **「문턱 없음, 보고만」** 으로 분명히 적고 첫 실제 점수 뒤 문턱 여부를 다시 묻는다고 함) + `prereg.json`(같은 값 — 기계가 읽음). **항목**(빈 칸이 하나라도 있으면 산출하지 않음 — `prereg_incomplete`):

| # | 항목 | 채우는 곳 |
|---|---|---|
| 1 | 시험 ID — 판정 시험(이 도구 내부 이름 gate_once — 옛 판정 몫이며 tier `final_aux` 와 다른 개념)·최종 보존(final_heldout)·조정(tune) 몫의 문항 id 목록(파일)과 그 sha256, 과제별 문항 수·묶음 수(Miller 표 3 — 묶음 수를 함께) | 보존 ID 목록 v0.1(문항 글 없음) |
| 2 | 분할 — 묶음 정의(연결 성분의 네 키 config `holdout.regroup_unit`·근접 중복 판)·분할 수(`holdout.polqa_split` — 보존 ID 목록에서 센 기출 판정 몫 개수가 `gate` 와 같아야 사전 점검을 통과, 아래 §11 잠정 규칙)·보존 ID 목록 content_id | 같은 곳 + config |
| 3 | 판정식 — 판정 순서 `table-1`(§6)과 문턱(config `stop_rule.pilot_gain_threshold_pp`·`trend_rule`·`g1_any_task_negative`·`g1_task_weight`·`indeterminate_default`·`g3_caseqa`·`caseqa_gate_min`), 안전장치(config `stop_rule.forgetting_limits`·`replay_bump_on_violation` — 게이트) | config |
| 4 | 주 검정·민감도 — `cb-1`·`ci-1`·`seed-1`·`mn-1`·`wl-1`·`jb-1`·`iut-1`·`worse-1` 판 이름, B, 시드 규칙, 「주 검정과 민감도가 갈리면 주 검정」 | 도구 상수 + config `eval.bootstrap_n` |
| 5 | 파일럿 크기 식 — max(`stop_rule.pilot_tokens`, `cpt.budget_tokens` × `pilot_budget_share`)와 지금 값(본 예산이 null 이면 「본 예산 미정 — 2차 사전 등록에서 값」), 시드 수(`pilot_seeds`), 학습 곡선 지점(`experiments.learning_curve_checkpoints`), 비율 알림(`pilot_share_alert_max`) | config |
| 6 | 과목별 하위 점수 — 과목 필드 이름·과목 목록과 과목별 문항 수·구간 `wl-1`·「판정 밖, 교재 지식 효과는 이것으로만 주장」(D2-0162 ⑦) | 보존 ID 목록 + config |
| 7 | 작동특성 — §3 의 1~5 숫자(오경보 7.31% 해석 값과 시뮬레이션 값·감사 강등 표·판정 확률표·거짓 GO·거짓 중단·몬테카를로 표준오차·빠른 길 일치율)와 `oc_table` content_id | `oc_table` |
| 8 | 문항 카드 규칙 — 감사 오류 유형(정답 열쇠·문항 결함·시점 지남 — pbench.md §18.5)·강등 규칙·「열쇠 수정은 결과를 보기 전에, 양쪽에 똑같이」·오염 민감도 세 열(전체 / 시점 분리 / 탐침 양성 제외 — 가중 고정, D2-0128 ③·D2-0384 A5) | config + pbench 계약 |
| 9 | 렌더·채점 — 판정 형식(config `bench.mcq_scoring`)·보기 위치(`bench.mcq_position`)·생각 끔(`base_model.thinking_mode`)·「파싱 실패·거절·잘림·동점 = 오답」(옛 규칙 문서 §5 끝 줄) | config |
| 10 | 접근 통제 — gate_once(옛 판정 몫 이름)·final_aux·final_heldout 봉인, 「판정 전 차이를 계산하지 않음」, **봉인 문항을 외부 API 로 보내지 않음**(조사 A §4.2 ②), 평문 금지 범위(논문 본문·부록·발표·공개 저장소·프롬프트 예시) | 도구 상수 |
| 11 | 「판정 뒤 사후 검정력을 보고하지 않음」(Card 2020) · 「판정 시험 결과를 보고 바꾼 모델은 같은 시험으로 다시 재지 않음」 | 도구 상수 |
| 12 | **가짜 자료로 돌린 판정** — 보존 ID 목록의 실제 묶음 구조 위에 효과 0 가짜 점수를 시드로 만들어 `judge` 와 같은 코드로 끝까지 돌린 판정·수치(코드가 결과보다 먼저 완성됐다는 증거 — 옛 규칙 문서 §9 「분석」) | 이 명령이 실행 |
| 13 | 분석 코드 고정 — `analysis_code_sha256`(§5 ①)·도구 판·numpy 판 | 이 명령이 셈 |
| 14 | 외부 통계 검토 — 검토자·날짜 또는 「검토자 없음 — 내부 재계산만」(계획 P3, D2-0118 ①) | **서명 결정의 근거 문장**(아래 16) |
| 15 | 변경 기록 — 앞 사전 등록과 다른 칸과 이유(첫 판은 빈 표). 결과를 본 뒤에는 이 표가 생길 수 없음(§5) | 앞 판 content_id(있으면) |
| 16 | **사람 서명 자리** — 문서 안에는 「서명 = 이 산출물의 `pmodel decide` 승인 결정(결정 번호·승인자·날짜). `pmodel show <이 산출물>` 이 보임」 한 줄. 산출물은 불변이라 서명 결정 번호를 안에 쓸 수 없음 — 서명은 결정 장부에 | 결정 장부 |

2차(config `stop_rule.preregistration` 의 `before_p7_5` — 혼합 manifest·예산·학습률·짧은 SFT 셋·probe 선택 규칙 결과)는 같은 명령의 틀 판 2 로 뒤에(이 계약 밖).

## 5. 동결 장치 — 바꾸지 못하게

① **사전 등록 = 불변 산출물**: content_id 가 문서·값·`analysis_code_sha256`(분석 모듈 목록 `ANALYSIS_MODULES` = `stats.py`·`table.py`·`judge.py` 의 경로 정렬 + 바이트의 sha256)·`config_snapshot`(§4 가 읽은 config 키 → 값)·`repo_commit`(만든 때의 저장소 커밋 — 되돌릴 판을 찾는 표지; 정체 대조는 sha256 이 함)·보존 ID 목록 content_id·`oc_table` content_id 를 담음. ② **서명 = 승인**: `pmodel decide` 로 승인(사람 이름) — `judge` 는 `@approved` 만 읽음(spine 이 승인 안 된 산출물을 해석하지 않음). ③ **판정 때 다시 대조**(`judge` precheck `prereg.intact`): 지금 설치된 분석 모듈의 sha256 · 지금 해석한 config 값 · 입력 점수의 문항 id 집합과 그 계보(점수 → 문항 묶음 → 보존 ID 목록 content_id)가 사전 등록과 하나라도 다르면 `prereg_mismatch`(human, 끝 코드 2) — 판정하지 않음. **문항 id 집합의 갈래(§6 과 같은 문장)**: 사전 등록에 있는 문항이 점수에 **모자라면** `item_scores_incomplete`(input — 빠진 점수를 오답으로 채우지 않음), 사전 등록에 **없는 문항이 더 있으면** `prereg_mismatch`(등록한 시험이 아님). 두 이름을 한 상황에 겹쳐 쓰지 않음. recovery 재료: 「사전 등록 뒤 바뀐 것: `<목록>`. 판정 시험을 이미 열었는지는 `pmodel status --stage <판정 시험 단계>`(봉인 사용 기록)로 봅니다. 열기 전이면 `pmodel run prereg`(새 사전 등록 — 변경 기록 칸에 이유) → `pmodel decide`(서명) → 다시. 연 뒤라면 등록된 판으로 되돌려 판정합니다 — 코드는 사전 등록 문서에 적힌 저장소 커밋(`prereg.json` 의 `repo_commit`)과 `analysis_code_sha256` 로, 값은 그 산출물의 config 사본으로 찾음. 결과를 본 뒤 기준을 바꾸지 않음」. ④ **spine 봉인과 잇기**: 판정 시험(gate_once)을 여는 `pmodel decide --preregistration <번호>` 는 「그 단계의 고정된(frozen) 막는 판정 기준의 `frozen_decision`」과 같아야 함(㉠ `packages/pmodel-core/src/pmodel_core/sealed.py:70-75`·`runner.py:954-962` 확인). 그래서 기준 고정 결정(`gate_change`)의 근거 문장에 사전 등록 content_id 를 적고, 그 결정 번호가 봉인 열기의 사전 등록 번호가 됨.

**spine 의 빈틈(발견 ㉠ 2026-11-06 — spine-builder 몫)**: 고정 결정 하나는 refs 에 **게이트 하나**만 가리키고(`gate_change` refs = `{gate_id, gate_version}`, `gates.py:237` 이 게이트마다 그 결정의 gate_id 가 자기 id 인지 봄), 봉인 열기는 그 단계의 고정 게이트 **전부의** `frozen_decision` 이 한 번호이기를 요구(`sealed.py:73-74` `fds != {pre}`). 따라서 **봉인을 여는 단계에 고정 게이트가 둘 이상이면 어떤 번호로도 열 수 없음**(지금 gates.toml 의 pilot 안전장치 게이트는 넷). 게다가 decide 쪽(`runner.py:955-957`)은 고정 결정 가운데 **아무 하나**로 봉인 열기 결정을 장부에 남기게 둬서, 장부에는 남지만 쓸 수 없는 결정이 생김(같음 조건이 둘로 갈림). **또 하나의 순서 문제**: 게이트 판정은 그 단계 실행 **뒤에** 일어나므로, 안전장치 게이트가 봉인을 여는 단계에 있으면 1회용 시험을 쓴 뒤에 안전장치가 판정됨 — 「판정 시험 전 안전장치」(옛 규칙 문서 §6 ⓪-b · 설계 §10 「⓪ 타당도·안전장치(main, gate 전) → eval(gate_once)」)와 어긋남. `sealed.issue` 는 앞 단계 게이트의 통과를 보지 않음.

고칠 길(추천 순): **ⓑ 주안 — 설계**: 안전장치 게이트(망각 한계)는 판정 시험 **전에** main 으로 재는 앞 단계에 두고, 봉인을 여는 단계는 그 앞 단계의 **승인된 산출물을 입력으로 받음**(그래야 「통과해야 봉인이 열림」이 spine 의 입력 해석으로 성립 — 승인 안 된 입력은 단계 전체가 막힘), 여는 단계의 고정 막는 게이트는 **하나**(사전 등록 서명 결정이 그 게이트의 `frozen_decision`). ⓐ 보강 — spine: `gate_change` refs 가 게이트 목록을 받게 하고, decide(`runner.py:955-957`)와 issue(`sealed.py:73-74`)의 같음 조건을 하나로 맞춤. 어느 쪽이든 pilot 계약 회차 전까지 정함(설계 §5.0.5 ⑬).

## 6. 판정 — `verdict judge`

- **입력 요구(eval 다음 판이 내야 할 것 — eval.md §14.9)**: 문항 단위 점수 기록 = `{item_id, task, group_id, subject, stem_polarity, correct, seed, model_role}`(**문항 글·보기·프롬프트 없음** — 봉인 문항이 판정 도구로 흘러오지 않게; 글 칸이 있으면 `sealed_text_in_input` human 2 로 거부) · 학습 곡선 지점별 개발 평가 점수(같은 꼴) · 정답 BPB 점수(방향 확인용). 판정 몫 문항 점수가 사전 등록 id 보다 **모자라면** `item_scores_incomplete`(input, 2 — 빠진 점수를 오답으로 채우지 않음; 실행 실패는 같은 설정으로 다시 재는 것이 먼저), 사전 등록에 **없는 문항이 더 있으면** `prereg_mismatch`(§5 ③ — 같은 문장). **시점 분리 표시**(`time_split` — 문항이 모델 공개일 뒤에 나왔는지 true·false)는 **모든** 판정 몫 문항에 있어야 하고, 없거나 일부 문항에만 있으면 `time_split_missing`(input, 2 — D2-0398 ①: 이 검사를 조용히 건너뛰던 길을 없앰. 표시를 빼거나 「아님」으로 치지 않음). 표시는 있는데 공개일 뒤 문항이 없는 과제가 있어 그 열을 셀 수 없는 경우는 거부하지 않고 판정 기록에 「검사가 돌지 못함」(`time_split_check`)을 남김. **조율자 결정 D2-0407**: 그때 **눈에 띄게** 적는다 — 판정 기록 `validity.time_split_notice`(「과제 … 는 시점 분리 검사를 하지 못함(공개일 뒤 문항 없음) — …」)·`validity.time_split_tasks_without_post_release_items`·결과 요약 문장 `sentence` 끝(※)·측정값 `verdict.time_split_check`(돌았으면 `ran`, 못 돌았으면 그 문장 — `pmodel show` 요약에 보임). 독립 재셈(recheck)이 못 돌았는데 문구가 기록·요약에 없으면 잡음. 사전 등록 문서 머리 요약(서명 내용 5)에도 미리 적음 — 사전 등록 시점에는 문항별 공개일을 알 수 없어(보존 ID 목록 단위에 날짜 칸이 없고 모델 공개일은 판정 파라미터가 아님) 「어떤 과제에 공개일 뒤 문항이 없으면 판정은 막지 않고 이 문구를 적는다」는 규칙 문장으로 적고, 어느 과제가 해당하는지는 판정 때 기록한다.
- **점수 전용 타입 필요(자리표시)**: 이 입력 꼴(`{item_id, task, group_id, subject, stem_polarity, time_split, correct, seed, model_role}` — 문항 글 없음)을 담는 **점수 전용 타입**이 types.toml 에 아직 없다. 지금은 `eval_results` 자리에 받지만 실제 `eval_results` 는 프롬프트 글을 포함하고 `gate.jsonl` 도 없어 **실제 평가 산출물을 받을 수 없음** — eval 다음 판(D2-0389 로 뒤)이 이 타입을 정할 때 contract-designer 가 types.toml 에 올리고 입력 타입을 바꿈(그 전까지 `judge` 의 입력은 합성 점수·시험용 산출물만).
- **판정 순서 `table-1`**(지금 장부·config 에서 읽히는 순서 — D2-0032·0036·0102 ①·0128 ①②·0204·0205·0209 ①. 1차 사전 등록 문서가 이 판을 고정): ⓪-a 타당도 검사(기출 긍정형·부정형 차·묶음 구간과 문항 구간의 판단 불일치·시점 분리 부호 반전 — 문턱은 사전 등록) 실패 → 판단 불가 · ⓪-b 안전장치는 판정 시험 **전 단계**의 게이트가 봄 — 봉인을 여는 단계가 그 단계의 승인된 산출물을 입력으로 받으므로 통과해야 봉인이 열림(§5 ⓑ — 여기 오면 통과) · ① **중단(NO-GO)** = 마지막 지점 Δ 의 상한 < `pilot_gain_threshold_pp` **그리고** 추세가 양이 아님(`trend_rule`) · ② **악화(WORSE)** = `worse-1`(행동은 기본 행동 — 기록은 판단 불가와 구별) · ③ **GO** = Δ 하한 > 0 그리고 같은 계열 정답 BPB 점추정 부호 일치 · ④ 그 밖 **판단 불가**. 시드 둘에 따로 적용한 판정이 다르면 판단 불가(옛 규칙 문서 §6 「일치 검사」 — 문턱은 사전 등록). 위에서 처음 걸리는 하나만.
- **판정 순서·타당도 검사의 해석(V7 — 구현이 문안을 읽은 대로, 한 줄씩. D2-0398 로 ①~③ 확정)**:
  1. 「시점 분리 부호 반전」 = 시점 분리 열의 구간이 전체 점 추정과 **반대편**에서 0 을 배제할 때(점 추정 부호만 갈리는 잡음은 반전으로 세지 않음 — 효과 0 에서도 절반이 실패로 잡히는 것을 막음. D2-0398 ③ 현 정의 유지).
  2. 시점 분리 표시가 모든 판정 몫 문항에 없으면 검사를 건너뛰지 않고 판정을 거부(위 §6 입력 요구 — D2-0398 ①).
  3. 「기출 긍정형·부정형 차」는 **보고만**(문턱 값이 사람 값으로 정해지지 않음 — 사전 등록에 「문턱 없음, 보고만」, 첫 실제 점수 뒤 문턱 여부를 다시 물음. D2-0398 ②).
  4. 「묶음 구간과 문항 구간의 판단 불일치」 = 합산 또는 어느 과제에서든 구간의 판단(+ / 0 / −)이 다름.
  5. 시드별 판정 불일치(⓪-c)는 타당도 검사 바로 뒤 칸 — 둘 다 판단 불가.
  6. ⓪-b 안전장치는 앞 단계의 판정 기준이 먼저 봄(§5 ⓑ) — 이 도구는 여기 왔으면 통과로 둠.
  7. 사전 등록 항목 15(변경 기록)는 앞 판 입력이 없어 첫 판 값(`changes: []`)만.
- **산출 `outcome_record`**(2026-11-06 개명 — 옛 타입 이름은 spine 분야 중립 검사에 걸리는 낱말이라 판정 칸 이름 `outcome` 에 맞춤, D2-0143 선례·D2-0398; 산출물은 아직 없어 영향 없음): 판정 하나 + 걸린 칸 경로 · 과제별·합산 Δ 와 `ci-1` 구간·묶음 수·문항 수 · `mn-1` 시드별 · 추세 · 시드 일치 · 과목별 하위 점수 `wl-1`(+ `jb-1` 보조 열) · 오염 민감도 세 열 · main 대 gate 차이(문턱 없이 보고 — 조사 A §4.2 ①) · 「판정 문장」(시드 표기 포함). 이 기록이 `pmodel decide` 로 사람에게 감(행동 기록).
- **postcheck = 독립 재셈**(v1 L10 — 「거르는 조건 = 세는 조건」이던 자기 인증 게이트 금지): 별도 모듈 `recheck.py` 가 **`stats.py`·`table.py` 를 import 하지 않고**(정적 시험) 입력 점수에서 Δ_t·b·c·mid-p(분수 합)·Wilson(닫힌 식)을 처음부터 다시 셈 · bootstrap 구간은 같은 시드·같은 난수 줄을 순수 파이썬 반복으로 다시 돌려 비트 같음 · 판정은 사전 등록 문서의 문장으로 따로 짠 두 번째 판정 함수가 같은 답 — 하나라도 다르면 `verdict_recheck_mismatch`(internal). `oc`·`prereg` 의 postcheck 도 같은 원칙(§3 의 닫힌 식 대조·감사 표 정확 이항 재셈·`analysis_code_sha256` 재셈).

## 7. 파라미터 · precheck · measures · 오류

- **파라미터**(params_from_config 만 — 값은 config 한 곳): §4 표의 config 키 전부 + `log_level`(cache_ignore). 도구 상수(시나리오·가정 격자·반복 수 하한·확인 틀)는 config 에 두지 않음.
- **precheck**: `params.outdated`·`params.schema`·`params.implemented` · `params.human_values_set`(`trend_rule` 등 판정식에 드는 사람 값이 null 이면 `human_value_missing` human 2 — 「config `<키>` 가 비어 판정식을 등록할 수 없습니다. config.local.yaml 에 `<키>: <값>` 을 적습니다 — 값 목록과 추천은 config 그 키의 주석에 있습니다」) · `input.no_item_text` · `input.time_split_marked`(judge — 시점 분리 표시가 모든 판정 몫 문항에 있음, D2-0398 ①) · `inputs.consistent`(보존 ID 목록의 기출 판정 몫 개수 = `holdout.polqa_split.gate` — D2-0398 V1 포함 — 와 기출 최종 보존 몫(`reason = final_reserve`) 개수 = `holdout.polqa_split.reserve` — **조율자 결정 D2-0407**, oc·prereg 시작 전) · `prereg.intact`(judge) · `env.engine_present`(numpy — 이미지 lock 판) · `output.dir_writable`·`output.by_key`.
- **measures**: oc — `verdict.oc_false_worse_analytic`·`verdict.oc_false_worse_sim`·`verdict.oc_false_go`·`verdict.oc_false_stop`·`verdict.oc_reps_min`·`verdict.oc_mcse_max`·`verdict.oc_fastpath_agreement` · prereg — `verdict.prereg_items`·`verdict.analysis_code_sha256`·`verdict.dryrun_verdict` · judge — `verdict.verdict`·`verdict.g1_delta`·`verdict.g1_ci_low`·`verdict.g1_ci_high`·`verdict.task_ci_high_min`·`verdict.trend_slope`·`verdict.seed_disagree`·`verdict.midp_disagree`·`verdict.cross_task_groups`·`verdict.groups_by_task`·`verdict.items_by_task`·`verdict.time_split_check`(돌았으면 `ran`, 공개일 뒤 문항이 없는 과제가 있어 못 돌았으면 그 사실을 적은 문장 — D2-0407).
- **오류**(정본은 `tools/verdict/src/pmodel_verdict/errors.py` = tool.toml `[errors]`, 쉬운 한국어 recovery 포함): `param_invalid`(config 2) · `param_value_not_implemented`(config 2 — 아직 구현 안 된 값) · `human_value_missing`(human 2) · `prereg_incomplete`(human 2) · `prereg_mismatch`(human 2) · `item_scores_incomplete`(input 2 — 점수가 모자람) · `time_split_missing`(input 2 — 시점 분리 표시가 없는 문항이 있음, D2-0398 ①) · `sealed_text_in_input`(human 2) · `input_missing`·`input_invalid`(input 2 — 입력이 없거나 도구가 받는 꼴이 아님. 보존 ID 목록이 연구용 v0.1 이상이 아님·과제에 보존 단위가 없음·**기출 판정 몫 개수가 `holdout.polqa_split.gate` 와 다름(D2-0398 V1)·기출 최종 보존 몫 개수가 `holdout.polqa_split.reserve` 와 다름(D2-0407)**·작동특성 표가 지금 config 나 보존 ID 목록과 다름 등이 이 이름) · `input_is_sample`(input 2 — 표본 실행 산출물이 입력) · `verdict_recheck_mismatch`(bug 1) · `engine_missing`(environment 2). 공통(다른 도구와 같음): `upstream_revoked`·`output_not_writable`·`disk_full`·`artifact_check_failed`·`postcheck_failed`·`internal_error`.
- **tool.toml 초안 요지**: `determinism = "deterministic"`(시드는 `seed-1` 로 유도 — `seeded = false`) · 이미지 data-cpu · `network = false` · `[resources] gpus = 0` · produces `oc_table`·`preregistration`·`outcome_record`(새 타입 셋 — types.toml 은 구현 회차; `preregistration` 의 requires = `analysis_code_sha256`·`config_snapshot`·`dryrun` 칸 있음, 문항 글 칸 없음).

## 8. 수용 시험(VD)

| # | 시험 | 음성 대조 |
|---|---|---|
| VD-01 | `ci-1` 대칭: d 의 부호를 모두 뒤집으면 구간이 정확히 (−상한, −하한) — B = 999·10,000 둘 다 | v1 색인 규칙(B = 999)·v2 eval `bootstrap_ci` 규칙(B = 10,000) 대역 → 대칭이 깨져 잡힘 |
| VD-02 | 묶음 내 상관이 있는 fixture 에서 `cb-1` 구간이 문항 단위 구간보다 넓음 | 묶음을 무시하고 문항을 뽑는 대역 → 좁아져 잡힘(eval.md §14.7 ⑥ 과 같은 꼴) |
| VD-03 | 같은 입력·같은 사전 등록 → 산출 바이트 같음 · 사전 등록 id 만 바꾸면 시드가 바뀜 | — |
| VD-04 | `mn-1`: (b, c) = (2, 8) → 0.06543 · (5, 5) → 1 · (0, 6) → 0.015625 · (10, 25) → 0.01133(㉠ 정확 분수 계산 2026-11-06) · b·c 를 바꿔도 같음 · n = 0 → 1 | 반 확률 항을 뺀 정확 검정 대역 → 값이 달라 잡힘 |
| VD-05 | `wl-1`(n = 100): 0 → [0.0, 3.7]% · 3 → [1.0, 8.5] · 5 → [2.2, 11.2] · 10 → [5.5, 17.4] · 15 → [9.3, 23.3](㉠ 닫힌 식 재계산 — 조사 A §3.2 와 같음) · n = 0 → 추정 null·[0, 1] | 함수 안 반올림을 남긴 대역 → 반올림 전 값 비교에서 잡힘 |
| VD-06 | `lr-1`: 11층 배분 합이 정확히 n(v1 실측 사례 — `round()` 면 1 모자람) · 층 용량 넘침 없음 · 동률은 층 이름 | 층마다 `round()` 대역 → 합이 n 이 아니어서 잡힘 |
| VD-07 | `oc`: 묶음 상관 0·과제 독립 효과 0 에서 시뮬레이션 「악화」 오경보가 1 − 0.975^K 의 몬테카를로 3 표준오차 안(K = 2·3·4) · 감사 강등 표 = 정확 이항 꼬리(§3 ②) · 거짓 GO ≤ 2.5% + 3 표준오차 | 판정 함수에 「악화」를 단측 5% 로 둔 대역 → 오경보가 벗어나 잡힘 |
| VD-08 | `table-1` 판정 하나: 격자 전수 + 무작위 10만 개 measures 에서 판정이 정확히 하나 | 순서 하나를 지운 대역 → 두 판정이 함께 나오는 칸이 생겨 잡힘 |
| VD-09 | 동결: 사전 등록 뒤 config 값 하나·`stats.py` 한 바이트·보존 ID 목록 하나를 바꾸면 judge precheck `prereg_mismatch` | precheck 를 건너뛴 대역 → 판정이 나와 버려 잡힘 |
| VD-10 | postcheck 독립성: `recheck.py` 가 `stats`·`table` 을 import 하지 않음(정적) · `stats.py` 에 부호 오류를 심은 대역 → postcheck 가 잡음 | recheck 가 stats 를 import 하는 대역 → 심은 오류를 못 잡음(자기 인증 — v1 L10) |
| VD-11 | 문항 글 없음: 점수 입력에 `prompt`·`question` 칸 → `sealed_text_in_input` · 사전 등록 문서·measures 에 문항 id 밖의 문항 글이 없음 | — |
| VD-12 | 사본: pbench·eval 의 `stats.py` 사본 sha256 = 정본 — **사본 소비자 판이 생길 때**(지금은 pbench·eval 에 사본이 없어 시험은 대조 함수와 합성 사본의 음성 대조만 함 — §11) | 사본 한 줄을 바꾼 대역 → 실패 |
| VD-13 | 사람 값 비었음: `trend_rule = null` 이면 prereg 가 `human_value_missing` 으로 산출하지 않음 | — |
| VD-14 | `jb-1`(n = 100): 5 → [1.93, 10.61]% · 10 → [5.26, 17.01]%(㉠ 2026-11-06 표준 라이브러리 연분수·이분법 계산 — 0.01%p 안) · 분위 함수가 단조 | 정규 근사로 바꾼 대역 → 값이 달라 잡힘 |

## 9. 구현 지시 — v1 에서 가져올 것(읽기만, 복사·정리)과 영향받는 곳

| v1 출처(줄) | 판정(감사) | 가져올 것 · 고칠 점 |
|---|---|---|
| `dsm/pipeline/stages/s03_augment/_s03lib/shards.py:917-932` `wilson()` | 복사(2-1) | `wl-1` — 반올림 제거·n = 0 처리·z 정밀값 |
| `dsm/pipeline/stages/s12_reinforce/run.py:795-811` `_paired_cluster_ci()`(감사 문서 표기 792-809) + `:194-195` `_stable_rng()` | 고쳐서(2-2) | `cb-1` 의 비율 꼴 재표본 — 색인을 `ci-1` 로 · 묶음 = 연결 성분(`group_id`) · 층 = 과제 · 난수 = `seed-1` · 반올림 제거 |
| `dsm/pipeline/stages/s04_evalset/run.py:858-909` `_stratified()`·`_largest_remainder()` | 복사(2-12) | `lr-1` — 배분 함수는 그대로, 층 안 고르기는 해시 순으로 고침 |
| `dsm/tools/harness/likelihood.py:160-182` `_bootstrap_ci`·`_ci_seed` | 참고(2-3) | 시드를 실행 정체에서 유도하는 생각만 |
| `dsm/contracts/benchmarks.yaml:407-411`·`contracts/gates.yaml:987-992` MDE 표 | 참고(2-5) | 사전 등록 검정력 칸의 대조값(정규 근사 MDE) — 숫자는 옮기지 않고 「그 문서 직접 확인」 |
| `dsm/research/2026-10-07_benchmark_design_deepdive.md` §0.2·§5.1 | 참고(2-6) | 사전 등록 문서 「왜 묶음인가」 절의 근거(설계효과 1 + (m−1)ρ) |
| `dsm/contracts/gates.yaml:1-17` frozen·ADR | 참고(2-8) | 동결 장치의 선례 — v1 은 그래도 여러 번 바뀜 → v2 는 §5 의 다시 대조로 |
| 쓰지 않음 | 불가(2-5·2-7·2-11) | McNemar 단독 주 검정 · 점 추정 문턱 · (v1 에 사전 등록 틀 없음 — 새로 씀) |
| v2 `scripts/research/stop_rule_oc_v3.py` | 출발점 | 시나리오 꼴만 — ρ 환산·시스템 비교·정규 근사 단독은 버림 |

- **영향받는 곳(구현 회차)**: 새 도구 `tools/verdict`(자리가 정해진 뒤 — §10 ①) · types.toml 새 타입 셋 · eval 다음 판(문항 단위 점수 기록·`bootstrap_ci` 를 `stats.py` 사본으로) · pbench(표본 감사 표집·Wilson 을 사본으로 — pbench.md §18.11) · spine(§5 빈틈 ⓐ) · gates.toml(pilot 게이트 배치 — §5 ⓑ 와 함께 pilot 계약 회차) · recipe.yaml(단계 `prereg_oc`·`prereg` — **연결됨 2026-11-06, D2-0395**. `pilot_verdict`(judge)는 점수 입력을 내는 평가 판이 없고 판정 시험을 여는 단계 배치가 pilot 계약 회차 몫이라 아직 레시피에 없음. 보존 ID 목록 입력은 지금 승인된 연구용 `id-registry-study-v0`(판 v0)를 가리켜 두었으나 이 도구는 v0.1 이상만 받음 — P3 `pbench holdout` 이 v0.1 을 내면 참조를 그 산출 이름으로 바꾼 뒤 사람이 켬: 두 단계는 config `stop_rule.prereg_enabled`(배포 값 false)로 꺼져 있고 연구 흐름 단계 목록에는 들어 있음(서명 승인 경로 — D2-0395)).

## 10. 사람이 정할 것(열린 결정 후보 — 번호는 조율자가 `docs/decisions/open.md` 에 등록)

① **판정 통계 코드를 어디에 둘까** — (가) 독립 도구 `verdict`(추천: 실행 환경·수명주기·산출 재사용이 모두 eval 과 다름 — 설계 §2.2 셋 다 해당, eval 이 뒤로 간 동안에도 P3 말 사전 등록을 낼 수 있음) · (나) eval 의 하위 명령(도구 수는 그대로지만 eval 2판이 미뤄진 동안 같이 묶임, GPU 이미지에서 CPU 일) · (다) pbench 의 하위 명령(평가 묶음을 만드는 도구가 그 결과를 판정 — 역할이 섞임).
② **「추세가 양(+)이 아님」의 정의** — config `stop_rule.trend_rule`. (가) `ci_slope_positive` — 기울기 구간 하한 > 0 일 때만 「양」(추천: 추세가 확실할 때만 중단을 막아, 효과 0 일 때의 중단 확률을 지키면서 확실히 오르는 곡선은 멈추지 않음) · (나) `point_slope_positive` — 점 추정 > 0 이면 「양」(잡음만으로도 절반쯤 중단이 막힘) · (다) `last_step_positive` — 마지막 두 지점 차. 어느 쪽이든 작동특성 표(§3)를 사전 등록 전에 셋 모두로 내어 보고.
③ (반입 관문 쪽 — 이 문서 밖) **장비 칸의 활성값 여유 몫**은 ckpt.md §12.4 에 적음(config `compute.train_memory_headroom_share`).

## 11. 구현 메모 — 판 1(2026-11-06, tool-builder · 코드 `tools/verdict/`)

- **구성**: `stats.py`(정본 — 위 §2 판 이름 그대로) · `table.py`(`table-1` — 칸마다 앞 칸의 반대를 글자로 적은 불 대수, 정확히 하나) · `judge.py`(점수 → `record.json`) — 이 셋이 `ANALYSIS_MODULES`. `oc.py`(작동특성) · `prereg.py`·`plan.py`(사전 등록·지문) · `recheck.py`(독립 재셈 — `stats`·`table`·`judge`·`oc` import 금지, `fakegen.py` 만 공유) · `checks.py`(precheck·postcheck) · `holdout.py`(보존 ID 목록 읽기).
- **v1 에서 가져온 것/버린 것**은 §9 표 그대로 — `wilson`(반올림 제거)·`_largest_remainder`(그대로)·묶음 짝 bootstrap(비율 꼴, 색인 `ci-1`)을 복사·정리했고 v1 은 import 하지 않았다. 시험이 v1 함수의 복사본을 golden 으로 두고 대조한다(`tools/verdict/tests/test_verdict_stats.py`).
- **점수 입력 형식**(eval 다음 판이 내야 할 것 — **점수 전용 타입 필요(자리표시)**: 그 타입이 `types.toml` 에 아직 없어 `eval_results` 자리에 받음. 실제 `eval_results` 는 프롬프트 글을 포함하고 `gate.jsonl` 이 없어 실제 평가 산출물은 받을 수 없음 — §6): 산출물 안 `gate.jsonl`(판정 몫)·`curve.jsonl`(학습 곡선 지점별 개발 평가, `point` 칸 더함)·`bpb.jsonl`(정답 BPB, `bpb` 칸) — 한 줄 = `{item_id, task, group_id, subject, stem_polarity, correct, seed, model_role}`(B0 는 곡선에서 `point` 없음). **`time_split` 은 필수 칸**(D2-0398 ① — 모든 판정 몫 문항에 있어야 하고 없으면 `time_split_missing` 으로 판정 거부). 선택 칸 `probe_positive` 가 있으면 오염 민감도 열을 채우고, 없으면 그 열은 `available: false`(없음 ≠ 0). 가짜 자료(`fakegen.py`)의 판정 몫 점수에도 시점 분리 표시를 붙여(난수를 쓰지 않고 순서로 번갈아) 사전 등록 가짜 자료 판정이 같은 검사를 지남.
- **보존 ID 목록의 과제·tier 칸이 없음(잠정 규칙)**: `id_registry` 단위에는 과제·tier 가 없어 단위의 `source` = 과제 이름(`<과제>_` 접두 허용), `reason = final_reserve` = 최종 보존, 나머지 과제 단위 = 판정 몫(gate_once). 점수의 `item_id` 는 단위의 `unit_id` 와 같다고 둠. pbench v0.1 이 과제·tier 칸을 더하면 `holdout.py` 만 바꾼다. **안전망(D2-0398 감사 V1)**: 접두로 센 기출(`polqa`) 판정 몫 개수가 config `holdout.polqa_split.gate` 와 다르면 `input_invalid` 로 거부 — 기출 원천 단위가 분할 없이(eval 원천 사유) 통째로 들어오면 접두 규칙이 전부 판정 몫으로 세어 조용히 틀리기 때문. **최종 보존(reserve) 개수도 대조(조율자 결정 D2-0407)**: 접두로 센 기출(`polqa`) 최종 보존 몫(`reason = final_reserve` 이고 접두 규칙으로 기출에 속한 단위)이 `holdout.polqa_split.reserve`(지금 420)와 다르면 oc·prereg 시작 전 `input_invalid` — 봉인할 문항 집합이 계획과 달라지는 것을 막음. 새 파라미터 없음(`polqa_split` 이 이미 세 수를 모두 담음) — 그래서 `params.py CONFIG_PATHS`·`tool.toml`·`recipe.yaml params_from_config` 를 바꾸지 않았고 run 정체성(키)도 그대로. judge 는 보존 ID 목록을 다시 읽지 않지만 `polqa_split`(reserve 포함)이 사전 등록의 config 사본에 들어 있어 값이 달라지면 `prereg_mismatch`.
- **계약 문안 해석**: ① 「시점 분리 부호 반전」 = 시점 분리 열의 구간이 전체 점 추정과 **반대편**에서 0 을 배제(점 추정 부호만 갈리는 잡음은 반전으로 세지 않음 — 효과 0 에서도 절반이 실패로 잡히는 것을 막음) ② ⓪-a 의 「기출 긍정형·부정형 차」는 **보고만**(문턱이 사람 값으로 정해지지 않음 — 사전 등록에 「문턱 없음, 보고만」으로 적음, D2-0398 ②) ③ 시드별 판정 불일치(⓪-c)는 타당도 검사 바로 뒤 칸(둘 다 판단 불가) ④ 판정 몫 점수 id 가 사전 등록보다 **모자라면** `item_scores_incomplete`, **더 있으면** `prereg_mismatch`(§5 ③ 과 §6 을 D2-0398 로 이 갈래로 통일) ⑤ 사전 등록 항목 15(변경 기록)는 앞 판 입력이 없어 첫 판 값(`changes: []`)만 ⑥ `jb-1` 은 계약 문안대로 k = 0·n 일 때도 Beta 분위 그대로(수정 Jeffreys 의 0·1 고정 없음) ⑦ 점수 중복·B0 둘 이상은 `item_scores_incomplete`.
- **작동특성 모형**: 문항 = (B0 정오, B1 시드 정오 둘) 여덟 꼴 — B0 ~ Bernoulli(0.5), 시드는 λ 확률로 B0 를 따르고 아니면 새로 뽑음, 효과 = 시나리오 + 훈련 실행 잡음(과제 사이 양의 상관 0.5) + 묶음 효과(묶음마다 ±, 문항 차이의 급내상관 ρ). 격자 ρ {0, .05, .15} × λ {0, .6} × 실행 잡음 {0, .01} = 12칸, 시나리오 6(효과 0·1%p·문턱 3%p·기대 5%p·한 과제 음수·두 과제 음수). **근사**: 구간은 묶음 강건 표준오차(빠른 길)·추세는 점근 다변량 정규·BPB 부호는 z 와 상관 0.7 인 가우스 부호 — 표에 적힘. 빠른 길과 실제 `cb-1` 의 일치율은 무작위 200 반복(악화·하한>0·상한<문턱 셋이 모두 같을 때만 일치).
- **재현 수치**(시험 `test_verdict_table_oc.py`): 효과 0 오경보 시뮬레이션이 `1 − 0.975^K`(4.94%·7.31%·9.63%)의 3 표준오차 안(반복 100,000 — 묶음 상관 0·실행 잡음 0 칸) · 감사 강등 .000/.011/.091/.417/.666/.901/.994 · 단측 5% 대역은 같은 시험이 잡음.
- **실행 시간(㉠ 2026-11-06 임시 저장소 전체 실행 — 실제 config·반복 하한·판정 몫 3과제 × 1,000문항·묶음 평균 약 1.9)**: `oc` 1,053초(한 코어, 메모리 약 180MB) · `prereg` 56초(가짜 자료 판정 + 독립 재셈) · `judge` 56초(독립 재셈 포함). 사전 등록 전 한 번.
- **그때 본 작동특성(합성 구조 — 진짜 보존 ID 목록이 아님)**: 「악화」 오경보 시뮬레이션 5.03%·7.37%·9.71%(K = 2·3·4) = 해석 값 4.94%·7.31%·9.63% 의 3 표준오차 안 · 빠른 길과 실제 `cb-1` 일치 200/200 · 거짓 GO 는 훈련 실행 잡음 0 칸에서 ≤ 0.7% 이나 **실행 잡음 0.01 · B0 따라가기 0.6 칸에서 2.7~2.8%(2.5% 를 5 표준오차 넘음)** — 구간이 모르는 훈련 실행 변동이 있으면 `iut-1` 의 2.5% 보증이 깨진다는 뜻이라 사전 등록 문서 7 항에 그대로 적힘 · 효과 0 에서 중단 칸이 36~88%(문턱 3%p 가 표준오차보다 커서) · 타당도 ⓪-a 실패 2%(묶음 상관 0)~19%(묶음 상관 0.15 + 실행 잡음) — 이 숫자가 사람이 문턱·규칙을 다시 볼 근거.
- **VD-12 의 실사본 대조(D2-0398 감사 지적 — 사본 소비자 판 전까지 미구현 기록)**: pbench·eval 에 `stats.py` 사본이 아직 없어(사본 소비자 판이 생길 때 — pbench.md §18.11·eval.md §14.4) 시험은 대조 함수(`copies_problems`)와 합성 사본의 음성 대조(`test_vd12_…`)만 한다. 사본이 생기는 판이 실사본 대조를 켠다.
- **사전 등록 틀 판 2(D2-0398 V9)**: `PREREG_TEMPLATE_V2` — `prereg.md` 머리 「서명하는 내용」(쉬운 존댓말)·뒤 부록(식별자). 시험이 머리에 내부 식별자·결정 번호·「게이트」·명령이 없고 문서 전체에 반말 꼬리가 없음을 정규식으로 보고, 그 검사가 옛 문안을 잡는지 음성 대조로 보임.
- **numpy 판 2.3.5 고정**(`uv.lock` — train-hf 이미지 lock 과 같은 판): 난수 줄(PCG64)이 판에 묶이므로 사전 등록 `versions.numpy` 에 적는다(판 불일치는 이번 판에서 판정 막음 사유가 아니라 기록 — 필요하면 `prereg.intact` 에 더함).

## 12. D2-0420 — 도구 목적 재정의 안건(계약 회차 몫 — 이번 회차는 문안만, 코드·tool.toml·시험 변경 없음)

**지금 상태**: `oc`(작동특성 표)·`prereg`(사전 등록 문서)·`judge`(판정 기록) 세 명령과 통계 라이브러리(`stats.py` — Tango CI·묶음 bootstrap·McNemar mid-p·Wilson 등)가 구현돼 있고, 필수 파라미터로 config `stop_rule.*`·`holdout.polqa_split` 등 판정 값을 읽습니다. 레시피 단계는 꺼져 있습니다.

| 명령·부품 | D2-0420 뒤의 쓸모(추천) |
|---|---|
| 통계 라이브러리(묶음 단위 짝 bootstrap 주 검정, 구간 계산) | **유지** — 결과 보고의 효과 크기·신뢰구간 계산에 그대로 쓰임 |
| `prereg`(문서 틀) | **분석 계획 고정 용도로 재정의 추천** — 칸에서 판정식·파일럿 크기 식·판단 불가 기본 행동을 빼고 주 지표·비교·통계 방법·보고 표(과목별 하위 점수 포함)·~~보조 1,000 포함 여부~~(D2-0543 ① 로 닫힘 — 포함, 주 결과 기출 1,414; 칸이 아니라 고정 사실로 적음 — 칸 초안 `docs/tools/eval.md` §21.5)를 넣음. 서명(`pmodel decide`)이 곧 고정이고 시점은 학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전) |
| `oc`(작동특성 표) | **폐기 추천** — 판정 규칙이 없어 오경보율·검정력 표가 쓸 곳이 없음(검정력 참고표가 필요하면 분석 계획의 부록으로) |
| `judge`(판정 기록) | **「결과 보고 표 생성」으로 재정의 추천**(GO·중단·불가 문장 대신 B1 − B0 효과 크기·구간·시드 수·미측정 분산 표기) |
| 필수 파라미터(`g1_*`·`pilot_*`·`indeterminate_default` 등) | 판 올림 때 판정 값은 빼고 분석 계획 칸 값만 남김 — **그때 config 키 삭제·이름 정리**(`holdout.polqa_split.gate` → 가칭 `final_aux_candidate` 포함), 계약 시험 선언 집합과 함께 |

**사람이 정할 것(추천)**: (1) 위 재정의를 할지, 아니면 verdict 를 접고 통계 라이브러리만 eval·report 로 옮길지 — **추천 = 재정의**(통계 코드 해시 고정·독립 재계산이라는 verdict 의 이유가 분석 계획 고정에도 같음) (2) 분석 계획 문서의 서명 시점 — 학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전)(확정, 사람 확인 2026-11-10) (3) 판 올림 시기 — 분석 계획 고정 직전에 완료돼야 하므로 P6 시작 전.

**덧붙은 안건(2026-11-16, 사람 결정 D2-0500 · D2-0489 — 정본 `docs/tools/eval.md` §18)**: 재정의한 「결과 보고 표 생성」이 할 일 둘 — ① 비교 표에 원천마다 **「사례 적용」 열 묶음**(사례 꼴 문항 수 · 행 모델마다 엄격 정오 [`wl-1`] · 짝 차이와 `cb-1` 구간(사례 꼴 문항에 한정) · `mn-1` 민감도)과 표 밑 고정 문구(eval.md §18.7) ② 순환 채점에서 문항 정오 y 의 정의(eval 하위 점수는 엄격 정오 — eval.md §18.6)를 과목별 하위 점수·주 결과와 맞춤. 같은 정리에서 v1 사건기록 평가(CaseQA)를 전제한 config `stop_rule.g3_caseqa`·`stop_rule.caseqa_gate_min` 을 지움(D2-0500 — v1 CaseQA 를 쓰지 않음).

## 13. D2-0579·D2-0580·D2-0581·D2-0584 — 주 표 셋 비교 · 성공 기준 · 선택 규칙 · 해석 규칙 · 분석 계획 고정 초안(보고 쪽 문안, 2026-11-21 · D2-0584 반영 같은 날 — 재정의 회차 VD 가 §12 와 함께 구현)

> 근거: 장부 D2-0579(두 갈래·생성 채점 셋 비교·과제 성공 기준) · D2-0580(장비 — 모델 후보 다시) · D2-0581(병합 갈래 보류 — 표에 병합 행 없음). 갈래·채점의 정본 = `docs/design/two-lines-post-training.md` §1.3·§7, 하네스 관문 = `docs/tools/eval.md` §27. 이 절은 **보고 표가 그것을 어떻게 싣는가**만 적는다. 2026 기출 내용은 싣지 않는다.

### 13.1 주 표 — 같은 생성 채점으로 셋 비교

- **행**: A0(공식 지시 모델 — 학습 없음) · B0(기본 + 지시학습) · B1(기본 + CPT + 같은 지시학습) · C(배포 후보 — 공식 지시 출발 + 가벼운 지시학습 + 강화학습; 보조 행 C-sft) · 참고 상한 행(30B 급 지시 모델 — 학습 없음, D2-0584 ⑧ 로 넣음 · config `base_model.model_choice.reference_upper`) · ~~참고 행(사람 사전 실험 모델 — 가중치가 있으면 같은 채점, Q2-211 ③)~~ → 가중치 없음(D2-0583) — 행이 아니라 §13.2 각주. 병합 **갈래** 행 없음(D2-0581). 〔D2-0584 ①〕 **병합 진단 행**: 학습 없는 병합본(갈래 설계 §6.1a — cpt `chatvec`)은 D2-0579 [7] 관문(같은 생성 채점으로 개발 기출 추출 실패 ≤ 5% · 개발 기출 ≥ 같은 init 의 B0)을 넘은 것만 「학습 없음 — 진단」 표시로 한 행. 못 넘은 병합본은 표 아래 「관문 탈락」과 수치·층별 변화 크기 요약·**원 출력 20개**(병합본마다 공개 망각 감시 벤치 결과에서 sha256(`raw20:<seed>:<item_id>`) 순 앞 20 문항의 모델 출력 원문 — 생각 구간·잘림 표시 포함, 기출 글은 싣지 않음). 병합 행은 배포 후보 고르기 대상이 아님(§13.3).
- **채점**: 모든 행 `render-7` · 생각 끔 · 탐욕 · `extract-2` · 분모 = 채점 대상 전체(추출 실패 = 오답) — 추출 실패율 열을 함께. 행마다 다른 채점을 섞지 않는다(v1 원인 분리 실패 — 분석 §4 순위 3).
- **대비**(효과 크기·구간·검정은 §2 통계 정의와 eval.md §21.5 의 층 그대로): 연구 갈래 **B1 − B0**(주 — 결론 문장의 사전학습 효과) · 배포 후보 갈래 **C − A0**(주 — 그 갈래의 결론 문장; 〔D2-0584 ②〕 배포 후보가 B1 으로 골라지면 **B1 − A0** — 고르는 법 §13.3; D2-0205·D2-0207 ⑦ 의 「A0 비교는 참고로만」은 연구 갈래 결론 문장에만 적용 — 사람 확인은 Q2-211 ①) · 서술: B1 − A0 · C − B1.
- **하네스 관문 처리**(eval `validity` 산출을 읽음): `exclude_row` 인 기준점 행은 표에서 빼고 각주 「하네스 관문 실패 — <검사>: <값>」 · `exclude_likelihood` 는 우도 표에서만 뺌 · 학습한 행의 `flag_trained` 는 빼지 않고 행 옆에 「하네스 경보」.
- **보조 표**: 생각 켬(같은 렌더, 출력 상한 4096 — 추출 실패율 병기, `rl.report_thinking.aux`) · 층 A(보기 문자 우도 — 기반·CPT 지점끼리, 학습 곡선·경보 값) · 망각 감시(따로 — eval.md §21.5).

### 13.2 성공 기준 행(D2-0584 ⑤ — Q2-211 닫힘, 값 config `experiments.success_criterion` = `compare_to: instruct_reference` · `min_gain_pp: 10`)

- 분석 계획 고정 문서(학습 결과를 보기 전 — 장부 P6 행)에 `compare_to`·`min_gain_pp` 를 적고, 최종 보고는 「주 결과 기출(생성 채점)의 정답률 차 ≥ `min_gain_pp`(점 추정) 그리고 95% 구간 하한 > 0」 이면 **성공**, 아니면 **미달**을 그대로 적는다(D2-0420 — 판정이 아니라 미리 정한 기준과의 대조 보고; 기계가 학습을 바꾸지 않음). 값이 null 이면 분석 계획 고정 문서를 서명할 수 없음(`prereg` 재정의 회차가 빈 칸을 거부).
- 대상 = **배포 후보**(§13.3 으로 고른 B1 또는 C) 대 A0, 주 결과 기출 1,414(생성 채점·생각 끔·분모 전체). 성공 문장은 고른 쪽에 대해서만 쓰고, 고르지 않은 후보의 A0 대비 차도 같은 표에 싣는다.
- 사람 사전 실험은 같은 하네스 값이 아니어서 행이 아니고 표 아래 **참고 기준선 각주** — 문구(사람이 적은 조건 그대로, D2-0582·D2-0583): 「Qwen3-4B 기본 + 도메인 추가 사전학습(민간 데이터 없음) + 지시학습 모델이 공식 Qwen3-4B 지시 모델(학습 없음)보다 경찰 기출 약 1,800 문항에서 상대 약 15% 높았음(전처리 허술, 가중치 없음 — 같은 채점으로 다시 잴 수 없음)」. 성공 기준 +10%p 는 공식 Qwen3-8B 지시 모델 기출 약 0.65 기준 상대 약 +15% 로, 사전 실험을 넘어야 한다는 뜻의 최소선(D2-0583).

### 13.3 선택 규칙 `sel-1`(초안 — 분석 계획 고정 문서에 들어갈 꼴; 정본 문안 갈래 설계 §7.2)

되새김 비율 점(「되새김 0」 포함)·학습률 점을 고를 때: 주 지표 = 도메인 이득(개발 기출 — 학습 전 대비), 제약 = 망각 감시 평균 하락 ≤ `experiments.selection.forgetting_max_pp`(5%p — D2-0584 ⑦), 제약 안 최대 → 최소 검출 차이 안이면 망각 작은 쪽 → 비용 작은 쪽, 모두 제약을 넘으면 사람이 고름. 판 이름 `sel-1` 은 이 회차(VD)가 §2 통계 정의 옆에 고정한다.

**배포 후보 고르기**(〔D2-0584 ②〕 `sel-1` 6~10 — 정본 문안 갈래 설계 §7.2a, 후보 config `experiments.selection.deploy_candidates`): 후보 B1·C → 지표 = **개발 기출 804 생성 채점**(최종 기출로 고르지 않음 — 고른 뒤 최종 기출을 한 번 열어 §13.2 와 대조) → 제약 = 망각 감시 큰 벤치가 A0 보다 5%p 넘게 낮으면 제외 → 제약 안 높은 쪽, 최소 검출 차이 안이면 망각 작은 쪽 → C → 둘 다 제약 위반이면 사람. B1 에도 같은 강화학습을 할지는 열린 결정 Q2-215(결정 전 읽기 = B1 은 강화학습 없음). 보고는 고른 근거(두 후보의 개발 기출·망각 수치와 적용한 단계 번호)를 표 아래 한 줄로 — 코드가 적음.

### 13.4 해석 규칙 — 「도메인 이득」(갈래 설계 §6.3)

- 보고 문장 틀이 「도메인 이득」·「도메인 지식 향상」을 쓰려면 같은 비교의 **정확도 지표(개발·최종 기출 또는 2차 결과)** 개선(구간 하한 > 0)이 있어야 한다. 정답 BPB·held-out 혼란도만 좋아졌으면 문장 틀은 「혼란도만 개선 — 정확도 이득 없음」(코드가 고름 — 사람이 바꿔 쓰지 않음).
- held-out 혼란도 표에는 「학습 문서와의 근접 중복 0 확인」 여부를 열로(확인 없는 표는 「근접 중복 미확인」 표시).

### 13.5 분석 계획 고정 문서 초안 — 이 과제에 고정할 항목(〔D2-0584〕 학습 결과를 보기 전 — 장부 P6 행, 서명 = `pmodel decide`)

| 칸 | 고정할 내용 | 값의 자리 |
|---|---|---|
| 주 결과 묶음 | 주 결과 기출 1,414(봉인 — 최종 평가에서 한 번) · 개발 기출 804(고르기·멈춤 기준) | eval.md §21.5 · §27.5 |
| 채점 | `render-7` · 생각 끔 · 탐욕 1회 · `extract-2` · 분모 = 채점 대상 전체 · 출력 상한 2048 · 행마다 같은 채점 | eval.md §27.2 |
| 주 비교 | 연구 갈래 B1 − B0(사전학습 효과 — 결론 문장) · 배포 후보 − A0(배포 후보 = B1·C 가운데 고른 쪽) | §13.1 |
| 성공 기준 | 배포 후보 − A0 ≥ **+10%p**(점 추정) 그리고 95% 구간 하한 > 0 → 「성공」, 아니면 「미달」 | `experiments.success_criterion` |
| 고르기 규칙 | `sel-1` 1~5(되새김·학습률 점 — 도메인 이득 최대, 망각 ≤ 5%p) · 6~10(배포 후보 B1 대 C — 개발 기출, 망각 기준 A0) | `experiments.selection` · 갈래 설계 §7.2·§7.2a |
| 통계 | 문항 짝 묶음 bootstrap 95% 구간(묶음 = pbench 연결 성분) · 최소 검출 차이 표기 · 다중 비교 보정은 §2 정의 그대로 | §2 · eval.md §21.5 |
| 병합 진단 | 관문 = 추출 실패 ≤ 5% · 개발 기출 ≥ 같은 init 의 B0 — 넘으면 한 행, 아니면 「관문 탈락」 + 원 출력 20개 · 고르기 대상 아님 | `sft.merge_gate` · 갈래 설계 §6.1a |
| 해석 | 「도메인 이득」 = 정확도 지표 개선(구간 하한 > 0)이 있을 때만 · 혼란도만이면 「혼란도만 개선」 | §13.4 |
| 각주 | 사람 사전 실험(Qwen3-4B · 상대 약 15% · 가중치 없음) · 하네스 관문 실패 행 · 계획 밖 변경 표시 | §13.2 · eval.md §27.3 |

값이 null 인 칸이 하나라도 있으면 서명할 수 없다(`prereg` 재정의 회차가 빈 칸을 거부) — 지금 남은 null 없음(성공 기준·망각 폭은 D2-0584 로 채움, Q2-215 는 고르기 단계 10 의 세부라 결정 전 기본 읽기가 있음).

### 13.6 v1 지시학습 분석 후속 — 보고 쪽에 더하는 것(〔D2-0662 ②③〕 2026-11-23 · contract-designer — 재정의 회차 VD 가 함께 구현)

> 생산자 계약: `docs/tools/sft.md` §37(스파이크 `sft.spikes` · 학습률 합 `sft.lr_sum` · 원천별 분포 격차 `sft.preflight.gap` · 5% 파일럿 갱신량 비교 점) · `docs/tools/mix.md` §36.5(`mix.general_profile`) · `docs/tools/eval.md` §37(원 출력 20 규칙 `raw20-2`). 모두 **보고만**(판정·문턱으로 결론을 바꾸지 않음).

- **원 출력 20 을 모든 생성 채점 행으로**: §13.1 주 표·보조 표의 생성 채점 행 가운데 과제별 추출 실패율이 5% 를 넘는 행마다, 결과 묶음 `results.jsonl` 에서 eval §37 ② 와 같은 규칙(`raw20-2` 사본 — `sha256("raw20:<ci_seed>:<item_id>")` 순 앞 20 · 사유 `none`)으로 고른 원 출력을 부록에 싣는다(§13.5 「병합 진단」 칸의 원 출력 20 은 이 규칙의 한 경우). 봉인 묶음 행은 id·사유만.
- **갱신량 표**(한 줄씩): 학습한 행(B0·B1·C-sft · 5% 파일럿 둘)마다 손실 토큰 합(`sft.tokens.loss`) · 걸음(`sft.steps.T`) · 학습률 합(`sft.lr_sum.cumulative`) · 같은 행의 개발 기출·망각 감시 결과. 5% 파일럿 두 점(2e-5·16 대 1e-5·64 — sft §37.3)은 나란히 「갱신량 비교」 한 줄. 비교 기준점(v1 두 실행의 같은 세 값과 낙폭)은 분석 `docs/research/2026-11-23_v1-sft-deep-analysis.md` §4.2 N4 를 각주로 가리킴(수치를 이 문서에 옮기지 않음). 단서 문장 고정: 「학습률 합은 거친 갱신량 대용(배치 크기가 다르면 방향 잡음이 다름)」.
- **학습 안정성 줄**: 학습한 행마다 `sft.spikes`(cpt 행은 `cpt.spikes` — 없으면 trace 에서 같은 `spike-1` 사본으로 셈) 의 `count`·`after_peak_count`·최대 비.
- **분포 격차 줄**: 점검(`sft_preflight`)의 원천별 `ratio_to_median` 표 — C 의 점검에서 자기 생성 일반 몫의 값을 따로 표시(D2-0662 ① 이 뜻대로 됐는지의 보고).
- **일반 몫 구성 줄**: 혼합 S·S_C 의 `mix.general_profile`(코드·풀이형·영어·긴 응답 몫·자기 생성 몫) — 분석 N3 의 바닥 후보(긴 응답 손실 토큰 20%)는 문턱으로 쓰지 않고 표에 값만(사람이 5% 파일럿 뒤 정할 값).
