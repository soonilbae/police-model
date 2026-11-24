# 두 갈래 · 지시학습 응답 꼴 · 학습 관문 — v1 최종 결과 반영 계약(사람 결정 D2-0579, 판 1 문안 2026-11-21 · 판 2 2026-11-21 — D2-0582~D2-0584 반영 · 판 3 2026-11-21 — D2-0587·D2-0588 반영 · 판 4 2026-11-21 — 감사 TC1~TC17·D2-0597·D2-0598 반영 · 판 5 2026-11-21 — D2-0603 반영 · 판 6 2026-11-22 — D2-0608 · 판 7 2026-11-22 — D2-0635·D2-0636 반영, 구현 대기)

> **근거**: 장부 `docs/plan/rebuild-plan.md` §10 **D2-0579**(사람 결정 [1]~[7] + 과제 성공 기준 — 「모두 추천대로 진행해」) · **D2-0581**(「사전학습한 기본 모델 + 공식 지시 모델 병합」 갈래 보류 — 이 설계에 병합 갈래를 넣지 않음, [7] 관문 문구만 유지) · **D2-0580**(학습 장비 = A100 80GB ×8 또는 H200 ×2, 확정 전 — 「하드웨어 제한은 생각하지 마」; A100 ×2 기본 경로 대체 → 두 갈래의 모델 후보를 장비 제약 없이 다시 봄 — §1.5, 장비 재계산 정본 `docs/tools/cpt.md` §15.11a) · 분석 `docs/research/2026-11-20_v1-final-results-analysis.md`(이하 「분석」 — §0·§6·§9 가 이 문서의 재료; 수치는 그 문서의 ㉠·㉡ 표기를 그대로 따르고 여기서 다시 옮기지 않음) · 관련 결정 D2-0562·D2-0563·D2-0565·D2-0568~D2-0578 · D2-0050(증류 보류) · D2-0205·D2-0207 ⑦(공식 지시 모델과의 비교 지위) · D2-0420(판정 대신 결과 보고·분석 계획 고정) · D2-0544 ②(개발 기출 — 결정 문구 805, 승인 묶음 실제 804 ㉡ eval.md §19·§27.5).
>
> **판 7(2026-11-22 — 사람 결정 D2-0635·D2-0636 반영 · 배선 계획 `docs/design/qwen3-4b-current-server.md`)**: **Qwen3-4B 가 첫 전 과정 모델** — 이 서버(A100 80GB PCIe ×2)에서 시범 2×2(되새김 0 · 시드 둘 · B0 두 벌) → 본 학습 B1 + C → 최종 평가까지 하고 그 뒤 서버 이전(강화학습은 RL0 뒤). config `base_model.primary` = `qwen3-4b-base`(측정 전에 정함 — D2-0594 의 「세 후보를 먼저 재서 주 모델을 고름」은 **서버 이전 뒤** 주 모델 고르기로 옮겨 감) · 8B·14B 는 이 서버에서 공식 지시 모델 측정(A0 — 추론만)만 · `experiments.primary_size_arms` = 2×2 넷 + 짧은 B0 + 학습 곡선. 8B 전체 학습은 이 서버 메모리 식에 들어가지 않음(그 문서 §3). 바뀐 자리: §1.5 · §7.1a 순서 · §8 머리.
>
> **판 6(2026-11-22 — 사람 결정 D2-0608 반영 · mix 판 9 문안 `docs/tools/mix.md` §31)**: 지시학습 몫은 **전체 기준**(경찰 ≥ 0.60 · 경찰 밖 도메인 ≤ 0.10 · 일반 0.30 — B 갈래 S, C 갈래 S_C 는 경찰 ≥ 0.80 전체 기준) · S_C 는 S 의 부분집합이 아니라 **같은 재작성 산출에서 따로 혼합**(mix 새 명령 `sft-instruct-start`) · S_C 의 일반 몫은 열린 결정 Q2-230 · 재작성 산출 받는 규칙(원 산출과 함께 받으면 거부 · 재작성 안 된 객관식·단답 거부 · 실패분 되채우지 않음)은 mix §31.5. 바뀐 자리: §2.6.
>
> **판 5(2026-11-21 — 사람 결정 D2-0603 「추천대로 진행해」 — 도메인:민간 비율, 도메인 최대)**: 원칙 = **도메인 성능 최우선, 민간(일반) 성능은 경보로 지키는 제약**. ① 본 CPT 기본 되새김 **0.25 → 0.0** · 대리 탐침 점 **0·0.05·0.10·0.25**(0.30·0.50 뺌 — D2-0489 [5] 갱신) · 확정 규칙 = 시범 일반 능력 하락 5%p 안이면 0, 넘으면 0.05·0.10 중 덜 떨어지는 쪽(Q2-222 구체화) ② 지시학습 경찰 몫 하한 S **0.40 → 0.60** · C 의 S_C **0.80 이상** ③ 되새김 0 이면 본 CPT 필요 토큰 약 32.1억 → 약 25억(도메인 반복 상한 그대로 — 억지 반복 없음). 바뀐 자리 §2.6 · §7.1 · §7.1a 끝 · §7.2 4 · 맨 앞 표 · Q2-222 줄. 바뀐 자리마다 〔판 5〕.
>
> **판 2(2026-11-21 — 사람 결정 D2-0584 「모두 추천대로 진행해」 · 정정 D2-0582·D2-0583)**: 열린 결정 Q2-209~214 를 추천대로 닫음 — ① 학습 없는 **병합 진단 시험 1회**(§6.1a — cpt 새 명령 `chatvec` 추천) ② **B1 도 배포 후보** — B1 과 C 가운데 나은 쪽을 고름(§7.2a — `sel-1` 6~10) ③④ 응답 재작성 = 짝 공식 지시 모델 한 번·새 도구 `respgen`(도구 계약 **`docs/tools/respgen.md`** — R0) ⑤ 성공 기준 A0 대비 +10%p·95% 하한 > 0(§7.3) ⑥ C 지시학습 30,000 행 ⑦ 고르는 망각 폭 5%p ⑧ 모델 = 지시 모델 후보 생성 채점으로 개발 기출 최고(§1.5). 사람 사전 실험은 **Qwen3-4B·상대 약 15%·가중치 없음** → 각주(§7.3). 바뀐 자리에 〔판 2〕. 새로 연 물음 Q2-215·Q2-216(§11).
>
> **판 3(2026-11-21 — 사람 결정 D2-0587 「Qwen3.5말고 Qwen3으로 하자. 이전 파일럿의 실험결과야 참고해」 · D2-0588 「모두 추천대로 진행해」 · D2-0590 「좋아. 4가지로 하자」 · 두 갈래로 줄인 D2-0591 을 철회한 D2-0592 「그래 그렇다면 4개로 다시 원복하자」)**: ① 모델 후보에서 Qwen3.5 를 빼고(D2-0587) 이어 **이번 주기 후보 = Qwen3-4B · Qwen3-8B · Qwen3-14B**(D2-0593 「모델 후보를 이번에는 Qwen3로 하자. 4b, 8b, 14b. 그렇지만 이것은 config에서 수정할 수 있도록 해야돼」 — Gemma-4-12B 도 뺌, 후보·주 모델·짝은 설정에서만 바꿈 · 14B 는 H200 ×2 에서 전체 학습 불가 — §1.5) ② 사람 사전 파일럿(Qwen3-4B · LoRA 사전학습 + LoRA 지시학습 — `docs/research/2026-11-21_user-pilot-qwen3-4b-lora.md`)을 근거로 **시범(주 모델 크기 파일럿) 학습 방식 비교 2×2 네 갈래** — (1) 전체 CPT + 전체 SFT (2) LoRA CPT + LoRA SFT(사람 파일럿 재현) (3) LoRA CPT + 전체 SFT (4) 전체 CPT + LoRA SFT, 되새김 모두 0, 시드 둘, 비교 행 B0·A0, **순서 = 세 후보의 공식 지시 모델을 먼저 재서 주 모델을 고르고 네 갈래는 주 모델로만**(D2-0594 — 4B 동시 실행은 Q2-224)(§7.1a — D2-0588 의 「전체 23% · 전체 0 · LoRA 0」 구성은 D2-0590 으로 대체) · LoRA 사전학습 경로 `docs/tools/cpt.md` §15.24 · LoRA 지시학습 경로 §7.1b ③ **C 갈래 지시학습은 LoRA 고정**(D2-0590 — §1.1·§7.1b) ④ Q2-215 닫힘 — B1 에도 C 와 같은 강화학습 뒤 견줌 · 망각 기준 두 후보 모두 A0(§7.2a) ⑤ Q2-216 닫힘 — 017 뉴스 독해도 재작성(`docs/tools/respgen.md` §16.7) ⑥ Q2-217 닫힘 — 항목 목록 정답에 못 읽는 항목이 있으면 재작성에서 빼고 셈, 강화학습 보상 쪽은 trainset 검증기 새 판(`docs/tools/trainset.md` §20). 바뀐 자리에 〔판 3〕. 새로 연 물음 Q2-218~224(§11).
>
> **판 4(2026-11-21 — 감사 `docs/reviews/2026-11-21_training-contracts-audit.md` TC1~TC17 · 사람 결정 D2-0597 「모두 추천대로 진행해」 · D2-0598 「Qwen3-4B를 쓰자」)**: Q2-218~227 닫힘(§11) — 특히 **Q2-225: 공식 지시 출발 갈래의 멈춤 기준은 생성 채점이 정식, 학습 안 probe 는 조기 신호(보조)**(§4.1 의 두 단계 흐름이 정본으로 돌아옴 — 명령 꼴 `docs/tools/sft.md` §8.1) · LoRA 모듈 자리 = 공용 `packages/pmodel-train`(조율자 선택 — cpt.md §15.24 ④⑪) · 모델 반입 확인: Qwen3-4B·14B 기본·지시 판 고정 등록(§1.5 — 4B 짝 지시 = Qwen3-4B, 2507 은 짝 아님 D2-0598) · 4B·14B 반입 배선 회차 M-in(§9) · 판 3 이전 잔재(시드 하나·Gemma/Qwen3.5 후보 줄) 정리. 바뀐 자리에 〔판 4〕.
>
> **이 문서가 따로 있는 까닭**: 지시학습(sft)·강화학습(rl) 도구는 아직 계약 문서가 없다(`docs/tools/` 에 없음) — 〔판 4〕 지시학습은 이제 도구 계약 **`docs/tools/sft.md`**(판 2)가 있다(§4·§7.1b 의 정본은 그 문서), 강화학습(rl)은 아직 없음. 이번 결정은 sft·rl·eval·cpt·verdict·mix·새 생성 단계에 걸치므로, 도구별 계약 절이 생길 때까지 **갈래·응답 꼴·관문의 정본을 이 문서 한 곳**에 둔다. 도구 계약 절이 이미 있는 것은 그쪽에 적고 여기서는 가리킨다 — eval 은 `docs/tools/eval.md` §27(하네스 관문·생성 채점·개발 기출 망각 문항), cpt 는 `docs/tools/cpt.md` §15.8a·§15.8b(개발 기출 경보·내보내기 끝 토큰), verdict 는 `docs/tools/verdict.md` §13(주 표·성공 기준·선택 규칙), mix 는 `docs/tools/mix.md` §19 표 B2 줄(되새김 0 탐침 점).
>
> **값의 정본**: config 한 곳(D2-0049) — `base_model.models.qwen3-8b-instruct`·`base_model.instruct_pairs`·`base_model.model_choice`(config.yaml) · `sft.response_form`·`sft.instruct_start`·`sft.alarm`·`sft.merge_gate`(config/sft.yaml) · `cpt.training.domain_alarm`·`cpt.chatvec`(config/cpt.yaml) · `eval.validity`(config/eval.yaml) · `rl.report_thinking`(config/rl.yaml) · `experiments.arms.instruct_light_sft_rl`·`cpt_then_sft_replay0`·〔판 3〕 `lora_cpt_lora_sft_replay0`·`lora_cpt_full_sft_replay0`·`full_cpt_lora_sft_replay0`·`cpt.lora_arm`(config/cpt.yaml)·`sft.lora_arm`·`sft.instruct_start.training_method`(config/sft.yaml)·`experiments.success_criterion`·`experiments.selection`(〔판 3〕 `deploy_b1_rl`·`deploy_forgetting_reference` 더함 — config/decision.yaml). 이 문서의 숫자는 그 키를 가리킬 뿐이다.
>
> **범위**: 계약 문안·설정 키·열린 결정. 코드·tool.toml·types.toml·레시피 단계는 구현 회차(§9). 2026 기출 문항 내용은 이 문서·설정·보고 어디에도 싣지 않는다(문항 id·점수만).

---

## 0. 결정 → 계약 대응

| 사람 결정(D2-0579) | 계약 자리 | 지금 회차에 한 것 | 구현 회차 |
|---|---|---|---|
| [1] 두 갈래 — 연구 갈래(기본 + 지시학습 대 기본 + CPT + 지시학습) + 배포 후보 갈래(공식 지시 + 가벼운 도메인 학습 + 강화학습, `instruct_then_rl`) · 공식 지시 모델 판 고정·짝 · 주 표 = 같은 생성 채점 셋 비교 | §1 · eval §27.2 · verdict §13.1 | 등록부 `qwen3-8b-instruct` 판 고정 · 짝 표 `base_model.instruct_pairs` · 갈래 키 · 흐름 두 파일 주석·planned | 흐름 단계 배선(sft·rl 도구가 생긴 뒤) |
| [2] 응답 꼴 「짧은 근거 + 마지막 줄 `답: …`」, 출발 모델 재작성 · 정답 일치분만 · 객관식 「답: 문자」 | §2 | `sft.response_form` · 새 도구 추천(Q2-210) · 기본 출발 갈래 처리(Q2-209) | 응답 재작성 도구 R1~R2 |
| [3] 학습 전 하네스 자동 관문(우연 + 5%p · 위치 쏠림 + 15%p · 렌더 차 10%p · 분모 전체) | eval §27.3 | `eval.validity` | eval V1·V2 |
| [4] 사전학습 중 개발 기출 경보(0.3B 이후 연속 두 지점 뚜렷이 낮음) | cpt §15.8a · eval §27.5 | `cpt.training.domain_alarm` · 「뚜렷이」 통계 정의 | eval E-fp(망각 문항에 개발 기출) · cpt C5 |
| [5] 지시학습 멈춤 기준 · 기반 출발 짧은 파일럿 | §4 | `sft.alarm` | sft 계약 회차(S0) |
| [6] 생각 모드 주 채점 끔(강화학습 보고도 끔 주·켬 보조 — D2-0565 ③ 갱신) | §5 · eval §27.6 | `rl.report_thinking` · open.md Q2-004 행 보강 | eval V1 · rl 계약 회차 |
| [7] 병합 갈래는 추출 실패 ≤ 5% · 기출 ≥ 기본 갈래일 때만 — **D2-0581 로 병합 갈래 자체는 보류**(문구만 유지) | §6.1 | `sft.merge_gate`(병합을 할 경우의 조건) · `sft.arms` 주석에 B 보류 | 없음(보류 — 다시 넣으려면 사람 결정) |
| 그 밖 추천 — 체크포인트 저장 끝 토큰 확인 · 「도메인 이득」을 혼란도만으로 주장 안 함 · 공식 지시 출발 학습률 탐침 1e-6 포함 · 분량 수만 행 이하 | §6.2 · §6.3 · §1.1 · cpt §15.8b | `sft.instruct_start` · 분량 숫자 Q2-212 | cpt C5 · sft S0 · verdict |
| D2-0580 장비 후보 둘 — 장비 값·병렬화·메모리 식·일정 다시 계산, 두 갈래 모델 후보를 장비 제약 없이 | §1.5 · §8 · cpt §15.11a | config `compute` 머리 주석(확정 때 적을 셋 — 데이터 아님) · `base_model.primary` 주석 · 새 자리 `base_model.deploy_start` · 모델 선택 Q2-214 | 장비 확정 뒤 조율자가 `compute.*` 셋을 적음(후보 관문 다시) |
| 성공 기준 — 도메인 이득 우선 · 「되새김 0」 갈래 · 사람 사전 실험(+15%) · 〔판 5〕 D2-0603(되새김 기본 0 · 경찰 몫 S 0.60 · S_C 0.80) | §7 · §2.6 · verdict §13 · mix §19 B2·C6 줄 | 〔판 5〕 `cpt.replay_ratio` = 0.0 · `cpt.replay_ratio_probe` 주석 [0.0, 0.05, 0.10, 0.25] · `sft.mix.police_share_min` = 0.60 · 제안 `sft.mix.instruct_start_police_share_min`(0.80 — 주석) · `experiments.arms.cpt_then_sft_replay0` · `experiments.success_criterion`(Q2-211) · `experiments.selection`(Q2-213) | mix 대리 탐침 배선 · 파일럿 배선 · verdict 재정의 |
| 〔판 2〕 D2-0584 ①~⑧ — 병합 진단 · B1 도 배포 후보 · 재작성 자료·도구 · 성공 기준 · C 분량 · 고르는 망각 폭 · 모델 고르는 법 | §6.1a · §7.2a · §2.3~§2.5 · §7.3 · §1.1 · §7.2 · §1.5 | `cpt.chatvec`(새) · `experiments.selection.deploy_candidates`(새 잎) · `docs/tools/respgen.md`(R0) · `experiments.success_criterion` = A0·10 · `sft.instruct_start.max_records` = 30000 · `experiments.selection.forgetting_max_pp` = 5 · `base_model.model_choice`(새) | C-mg · R1·R2 · VD · MX-rw |
| 〔판 3〕 D2-0587 ①③ · D2-0588 ①~③ · D2-0590·D2-0592 · D2-0593 — Qwen3.5·Gemma 뺌, 후보 Qwen3-4B·8B·14B · 시범 2×2(LoRA) · C 지시학습 LoRA · B1 강화학습·망각 기준 · 017 재작성 · 집합 정답 못 읽는 항목 제외 | §1.5 · §7.1a·§7.1b · §7.2a · cpt §15.24 · respgen §16.7 · trainset §20 | `base_model.model_choice.instruct_candidates`·`base_candidates`(Qwen3 세 크기) · `instruct_pairs` 두 줄 · 등록부 `qwen3-14b-base`(새 — 반입 때 고정) · `cpt.lora_arm`·`sft.lora_arm`(새) · `sft.instruct_start.training_method`·`adapter`(새 잎) · `experiments.arms` 세 갈래·`arm_changes` 네 줄(새) · `experiments.selection.deploy_b1_rl`·`deploy_forgetting_reference`(새) · sft.yaml `respgen.include_general_mrc` 주석 | C-lora · S-lora · R1b · T-vf · 파일럿 배선 |

---

## 1. 두 갈래 [1]

### 1.1 갈래 정의

| 이름(표 행) | 출발 | 학습 | 흐름 | 답하는 물음 | 설정 |
|---|---|---|---|---|---|
| **A0** — 공식 지시 모델 | `qwen3-8b-instruct`(= `base_model.instruct_pairs[primary]`) | 없음 | `eval_only` | 넘어야 할 기준 | `experiments.arms.instruct_reference`(그대로) |
| **B0** — 기본 + 지시학습 | 기본 모델(`base_model.primary` — 옛 기본 경로 `qwen3-8b-base`(D2-0563 ⑦)는 D2-0580 으로 대체, 다시 고름 — §1.5·Q2-214) | 지시학습 S(연구 갈래 자료 — §2) | `sft_only` | 사전학습 효과의 대조군 | `sft_only`(그대로) |
| **B1** — 기본 + CPT + 지시학습 | 기본 모델 | 본 CPT(B1 레시피) → 같은 S | `cpt_then_sft` | **사전학습 효과 = B1 − B0**(연구 질문) | `cpt_then_sft`(그대로) |
| **C** — 배포 후보 | `base_model.deploy_start`(null = A0 — §1.5) | 가벼운 지시학습 S_C(자기 재작성 응답, 분량 ≤ `sft.instruct_start.max_records`, 학습률 탐침 `lr_probe` — 1e-6 포함, `epochs` 1) → 강화학습 | `instruct_then_rl` | **배포할 모델이 A0 를 이기는가**(C − A0) | `instruct_light_sft_rl`(새) · `sft.arms` 의 C(뜻 바뀜 — 값 그대로) |
| B1(되새김 0) | 기본 모델 | B1 레시피에서 되새김만 0 → 같은 S | `cpt_then_sft` | 도메인 이득 우선 선택의 재료(§7.1) — ~~파일럿만(시드 하나)~~ 〔판 4〕 2×2 의 (1) · 시드 둘(§7.1a) | `cpt_then_sft_replay0`(새) |

- 〔판 3 — 사람 결정 D2-0590〕 위 표의 **C 의 지시학습 S_C 는 LoRA**(학습 경로 §7.1b · 값 `sft.instruct_start.training_method: lora`·`adapter` — 출발 = 사전 파일럿의 r 256 · alpha 512). 학습률 탐침 세 점은 전체 학습 전제로 고른 값이라 다시 정함(열린 결정 Q2-221). 표 끝 줄 「B1(되새김 0) — 파일럿만(시드 하나)」은 2×2 의 (1) 로 대체(§7.1a — 시드 둘).
- 〔판 2 — D2-0584 ②〕 **B1 도 배포 후보**: 위 표의 「답하는 물음」은 그대로(B1 의 연구 몫 = B1 − B0)이고, 배포할 모델은 B1 과 C 가운데 §7.2a 규칙으로 고른 쪽이다(사람 사전 실험이 B1 꼴로 공식 지시 모델을 넘음 — D2-0582·D2-0583).
- **C 의 「가벼운 도메인 학습」 = 가벼운 지시학습**(설계 범위 안의 읽기): 분석 §6 ⑥ 의 추천(공식 지시 모델 위 지시학습은 분량 ≤ 수만 행 · 학습률 1e-6·3e-6·1e-5 · 1바퀴부터, 온정책 강화학습이 지시학습보다 덜 잊음)을 D2-0579 가 받았다. 옛 `sft.arms` C 의 「Instruct 에 짧은 CPT」는 **기본에서 뺀다** — v1 은 CPT 가 첫 측정점(20억 토큰) 전에 기출까지 깎았고(분석 §2.5), 공식 지시 모델은 사후학습 꼴이 깨지기 쉽다(분석 §3.3 S1). 다시 넣으려면 사람 결정(그때 Q2).
- **C 의 강화학습**은 rl 계약 회차가 정하는 같은 과제(결정적 보상 — D2-0501 ①·D2-0565 ①②)를 쓴다. 통제 갈래(`rl.control_arms`)·모델 축의 넓히기 규칙(`rl.scope: primary_first` — 주 모델 대 재현 모델)은 그대로다. 연구 갈래 B1 에 강화학습을 할지는 연구 흐름 `planned` 의 rl 그대로(rl 계약 회차).
- **B0·B1 이 같은 S**(`experiments.fixed_across_arms` 의 `sft_data`)여야 사전학습 효과가 갈린다. 그래서 S 의 응답 재작성은 갈래마다 따로 하지 않는다(§2.3).

### 1.2 공식 지시 모델 등록과 짝

- 등록부 `base_model.models.qwen3-8b-instruct` 를 판 고정으로 채웠다: `repo: Qwen/Qwen3-8B` · `revision: b968826d…`(이 기계 HF 캐시 refs/main — 2026-11-07 받음) · `arch: qwen3` · `chat_template: from_tokenizer` · `thinking: {default: "on", off_method: template_kwarg, off_value: enable_thinking}` · `released: "2025-04-29"` · `license: Apache-2.0` · `tokenizer.doc_sep_token: "<|endoftext|>"`(C 가 이 모델에서 학습을 시작하므로 학습 후보 용도 선언까지 채움 — ckpt.md §12.1). 값은 고정한 판의 파일에서 직접 읽었다 ㉠(config.json `model_type`, README 머리 `license`·`base_model`, tokenizer_config.json 의 틀에 `enable_thinking` 인자). 허브 최신 sha 와의 대조는 이 회차에 하지 않았다(원격 호출 금지) — `fetch_models` 가 받을 때 허브가 알린 sha256 과 맞댄다(ckpt.md §13 ③).
- **짝은 새 표 `base_model.instruct_pairs` 에 둔다**(설계 범위 안의 결정): 등록부 항목은 통째로 그 모델의 모든 run 의 파라미터라(spine `eachmodel.model_param` — `model` 파라미터는 ckpt·eval 에서 cache_ignore 가 아님 ㉠), 이미 반입·관문·기준점·토큰 셈을 마친 `qwen3-8b-base` 항목의 `instruct_pair` 칸을 채우면 그 run 들(`model_import`·`model_gate`·`token_census`·`compare_mix`·`baseline_*` — 2026-11-21 상태 「끝남」 ㉠)이 모두 낡는다. 짝 표가 짝의 **정본 한 곳**이고, 등록부의 `instruct_pair` 칸은 「옛 자리(읽는 도구 없음)」 — 값이 있던 `qwen3.5-9b-base` 의 짝도 표에 같은 값으로 옮겼다. 등록부 칸을 지우는 일은 그 모델 run 을 다시 돌릴 때 함께(지금 지우면 같은 이유로 낡음).
- 짝을 읽는 자리: `baseline.same_size_instruct: instruct_pair_of_primary`(A0) · C 의 출발 모델 · 응답 재작성 모델(§2). 셋 모두 「`instruct_pairs[base_model.primary]`」 — `primary` 가 null 이면(지금 — 옛 「12-04 기한에 조율자가 적음」은 D2-0580 으로 대체, 모델은 Q2-214 결정 뒤 적음) 그 자리의 도구는 실행 전에 거부한다(기본값으로 대신하지 않음). 레시피는 config 지도를 값으로 색인하지 못하므로(spine `cfg_get` 은 매핑 경로만) 단계는 모델 산출을 이름으로 받고(`art://ckpt/qwen3-8b-instruct…@approved`), 도구의 시작 전 검사가 「받은 모델 이름 = 짝 표[primary]」를 대조한다(§2.5 `rewriter_not_pair`).
- A0 반입·측정 길: `baseline.matrix` 에 이미 `qwen3-8b-instruct` 가 있어 `fetch_models`(네트워크 단계 — `base_model.fetch_enabled` 를 사람이 켤 때만)·`model_import`·기준점 단계의 그 모델 run 이 「모델 미정」 막힘에서 풀린다. 이 기계 캐시에 같은 판이 온전히 있으면 받지 않고 sha256 만 다시 셈(ckpt.md §13 ⑤).

### 1.3 주 표 — 같은 생성 채점으로 셋 비교

- **행**: A0 · B0 · B1 · C(그리고 C 의 지시학습 단계만 끝낸 C-sft 를 보조 행으로). 〔판 2〕 병합 진단 행(§6.1a — D2-0579 [7] 관문을 넘은 것만, 학습 없음 표시). 기본 모델·CPT 체크포인트는 생성 채점에서 답 줄을 못 내므로(v1 추출 실패 99.5~100% — 분석 §3.1) 이 표에 없다 → §1.4.
- **채점**: 모든 행이 **같은 생성 채점** — `render-7`(채팅 틀 + 생성 + 마지막 `답:` 줄 지시) · 생각 끔(등록부 선언대로) · 탐욕 1회 · 추출 `extract-2`(마지막 `답:` 줄 우선 — eval.md §27.2) · **분모 = 전체 문항**(추출 실패 = 오답, 실패율 병기 — `eval.validity.denominator`). 행 사이 렌더·추출·출력 상한이 같아야 한다(v1 은 기반과 공식 지시 모델을 같은 하네스로 잰 값이 없어 원인 분리가 막힘 — 분석 §3.1·§4 순위 3).
- **열**: 주 결과 기출(eval.md §21.5 — 1,414, 봉인 · 최종 평가에서만) · 개발 기출(804 — 개발 평가) · 2차 결과 셋 · 망각 감시(같은 생성 채점 — 객관식 벤치) · 지시 따르기 · 추출 실패율.
- **대비**: 연구 갈래 = **B1 − B0**(주 — D2-0420·eval.md §21.5 그대로) · 배포 후보 갈래 = **C − A0**(주 — 이번 결정; 〔판 2 — D2-0584 ②〕 배포 후보가 B1 으로 골라지면 그 대비는 **B1 − A0**, 고르는 법 §7.2a) · 서술: B1 − A0, C − B1.
- **A0 비교의 지위**(결정 사이 맞대기): D2-0205·D2-0207 ⑦ 「공식 지시 모델과의 비교는 참고로만 — 판정·결론 문장에 쓰지 않음」은 **연구 갈래의 결론 문장**에 그대로 적용한다(사전학습 효과는 B1 − B0 으로만 말함). 배포 후보 갈래는 D2-0579 [1]·성공 기준(「도메인 성능이 현저히 오르지 않으면 의미가 없다」)으로 A0 대비가 그 갈래의 주 결과다 — 이 읽기를 성공 기준 질문(Q2-211 ①)에서 사람이 확인한다. config `eval.final_margin`(여유 없이 우월/동등/열세)의 값은 그대로.
- 표 꼴·고정 문구·성공 기준 행은 verdict.md §13.

### 1.4 층 A 표(보기 문자 우도) — 기반·CPT 지점끼리만

기본 모델·CPT 지점(학습 곡선·탐침·파일럿)은 `render-1`(채팅 틀 없음, 보기 문자 우도) — eval.md §3·§14.1 그대로. 이 표는 **사전학습 효과의 과정 지표**(지점별 추세·망각 경보·개발 기출 경보)이고 주 표와 섞지 않는다. 공식 지시 모델을 이 렌더로 재지 않는다(v1 첫 비교표 무효의 원인 — 분석 §3.1).

### 1.5 두 갈래의 모델 후보 — 장비 제약 없이 다시 봄(D2-0580 · 〔판 2〕 고르는 법 = D2-0584 ⑧, Q2-214 닫힘)

- **자리**: 연구 갈래(기본 출발)의 모델 = `base_model.primary`(지금 null) · 배포 후보 갈래(공식 지시 출발)의 모델 = **`base_model.deploy_start`**(새 자리 — null 이면 `instruct_pairs[primary]`, 다른 계열·크기도 적을 수 있음) · 후보 선별 목록 = `base_model.candidates`(기본 출발 — 기존)와 기준점 행렬 `baseline.matrix`(지시 모델 — 기존). 셋 모두 등록부 이름만 적고, 고른 모델의 등록부 항목(판 고정·선언)을 그때 채운다.
- **장비 제약**: 「하드웨어 제한은 생각하지 마」(D2-0580) — 그래도 지금 규칙(전체 파라미터만 D2-0127 · 옵티마이저 8비트·CPU 내리기 금지 D2-0167 ②) 아래에서 **두 후보 장비 모두 30B 급 전체 파라미터 학습은 메모리 식으로 들어가지 않는다**(cpt.md §15.11a 표 ㉠ — 31B 는 A100 ×8 장당 약 109.5GB(융합 손실 하한 83.8) > 72, H200 ×2 약 297GB > 126.9). 30B 급은 기준점(추론 — 넘어야 할 기준을 높여 보는 비교 행)으로는 쓸 수 있다.

| 후보(등록부 이름 · 캐시 판 ㉠) | 연구 갈래(기본 출발) | 배포 후보 갈래(지시 출발) | A100 ×8 / H200 ×2 학습 | 지금 상태 |
|---|---|---|---|---|
| Qwen3-8B(`qwen3-8b-base` 49e3418… · `qwen3-8b-instruct` b968826…) | 가능 | 가능 | 통과 / 통과 | 기반은 반입·관문·기준점 끝 — 지시는 이번에 판 고정 |
| ~~Qwen3.5-9B~~ 〔판 3 — D2-0587 ① 후보에서 뺌〕(`qwen3.5-9b-base` 68c46c4… · 지시 `qwen3.5-9b` 판 미고정) | — | — | 통과 / 통과(계산 기록) | 기반 반입·관문·기준점 끝(등록부 항목은 끝난 run 의 파라미터라 그대로 둠) |
| Gemma-4-12B(`gemma-4-12b` 1a2c772… · 지시 `gemma-4-12b-it` 판 미고정 — 캐시에 있음) | 가능(D2-0563 ⑧ 조건 — 고친 엔진 학습률 탐침·MFU ≥ 0.25) | 가능(같은 조건) | 통과 / 융합 손실 켬이면 통과 | 기반 반입·기준점 끝 |
| Gemma-4-31B(지시 `google/gemma-4-31B-it` 842da37… 캐시 · 기반 `google/gemma-4-31B` 미반입) | 불가(지금 규칙) | 기준점만(학습 불가) | 거부 / 거부 | 등록부 항목 없음 |
| Qwen3.8-27B(`Qwen/Qwen3.8-27B` 1d4bf0f… 캐시 — 기반/지시 구분·공개일 미확인) | 불가(지금 규칙) | 기준점만 | 거부 / 거부 | 등록부 항목 없음 |

- **결정(D2-0584 ⑧ — Q2-214 (가) 그대로)**: 값 = config `base_model.model_choice`(후보·잠정·참고 상한 — `primary`·`deploy_start` 는 측정 보고 뒤 사람이 적음, 지금 null 그대로). 두 갈래 모두 **기준점 생성 채점(§1.3 — 개발 기출 804 · 망각 감시)으로 고른다** — 학습 가능한 지시 모델 후보(Qwen3-8B · Qwen3.5-9B · Gemma-4-12B 의 지시 판)를 같은 생성 채점으로 재서 개발 기출이 가장 높은 것을 배포 후보 갈래의 출발로, 그 기반 짝을 연구 갈래의 주 모델로(같은 계열이면 재작성 자료 하나로 세 갈래가 닫힘 — §2.3). 30B 급 지시 모델은 같은 표의 **참고 상한 행**(학습 없음)으로 넣어 「8~12B 를 학습해 어디까지 가는가」를 보임. 측정 전 잠정은 Qwen3-8B(반입·기준점·토크나이저 셈이 이미 끝나 일정 위험이 가장 작음).
- 〔판 7 — 사람 결정 D2-0635·D2-0636(2026-11-22)〕 **이 서버의 주 모델 = Qwen3-4B(`base_model.primary` — 측정 전에 정함)**. 아래 「측정 보고 뒤 사람이 적음」·「잠정 Qwen3-8B」는 서버 이전 뒤 주 모델 고르기에만 해당 — 세 후보 지시 모델 측정(A0)은 이 서버에서 하고(D2-0636 ②) 결과는 이전 뒤 고르기 재료.
- 〔판 3 — 사람 결정 D2-0587 ①〕 **Qwen3.5 를 후보에서 뺌 — Qwen3 계열로**: 지시 모델 후보 = Qwen3-8B · Gemma-4-12B 의 지시 판(config `model_choice.instruct_candidates` = `[qwen3-8b-instruct, gemma-4-12b-it]`), 잠정은 그대로 Qwen3-8B. Qwen3.5 의 문서 경계 마스킹 자기 점검 실패(D2-0585 — 선형 주의)는 해당 없어짐. 등록부 항목·`base_model.candidates` 목록·짝 표의 Qwen3.5 줄은 지우지 않음(끝난 반입·관문·기준점 run 이 사라지거나 낡지 않게 — 기록으로 남음). 측정 비용은 지시 모델 둘 + 30B 급 하나로 줄어듦.
- 〔판 3 — 사람 결정 D2-0593(2026-11-21 「모델 후보를 이번에는 Qwen3로 하자. 4b, 8b, 14b. 그렇지만 이것은 config에서 수정할 수 있도록 해야돼」)〕 **이번 주기 후보 = Qwen3-4B · Qwen3-8B · Qwen3-14B**(기본·공식 지시 짝 각각) — **Gemma-4-12B 도 후보에서 뺌**(위 표의 Gemma·Qwen3.5 줄과 D2-0587 ① 줄은 대체). 고르는 법(지시 모델 후보를 같은 생성 채점으로 재서 개발 기출 최고 → 그 기반 짝이 연구 갈래 주 모델)은 D2-0584 ⑧ 그대로, 잠정 Qwen3-8B 그대로. 4B 는 사람 사전 파일럿(Qwen3-4B)과 같은 크기라 직접 견줄 수 있다.
  - **설정에서만 바꿈**: 후보 목록 = `base_model.model_choice.instruct_candidates`(지시)·`base_candidates`(기본) · 짝 = `base_model.instruct_pairs` · 주 모델·출발 = `base_model.primary`·`deploy_start`. 모두 **읽는 run 이 없는 키**(측정·학습 단계가 생길 때 읽음)라 후보를 바꿔도 끝난 단계가 낡지 않는다. 기준점·반입을 펼치는 목록(`baseline.matrix`·`base_model.candidates` — each_model)과 등록부 항목의 run 파라미터 칸은 이 결정으로 고치지 않음(끝난 run 보호 — 기존 Qwen3-4B·14B 지시 항목은 「모델 미정」 자리 그대로, 반입할 저장소 이름은 주석).
  - **판 고정**: ~~이 기계 HF 캐시에는 Qwen3-8B 짝만 있음 — Qwen3-4B 짝·Qwen3-14B 짝은 「반입 때 고정」~~ → 〔판 4 — 사람 결정 D2-0597〕 사람이 2026-11-21 HF 캐시에 내려받음(끊긴 링크·미완료 0) — 등록부에 판 고정: `qwen3-4b-base` 906bfd4b… · `qwen3-4b-instruct`(= Qwen/Qwen3-4B, D2-0598) 1cfa9a72… · `qwen3-14b-base` 0b0bd373… · `qwen3-14b-instruct` 40c06982… (8B 짝 49e3418f…·b968826d… 그대로). 선언 칸(arch qwen3 · chat_template · thinking · released 2025-04-29 · license Apache-2.0 · doc_sep_token)은 고정 판 파일에서 읽음 ㉠ — 모양 config.json(cpt.md §15.11a 메모리 표의 4B·14B 줄이 ㉢ 카드 값에서 ㉠ 으로 바뀌고 수는 같음) · 지시 셋의 채팅 틀은 바이트 같음(sha256 a55ee1b1… — sft.md §4.3). 기존 4B·14B 지시 항목과 `qwen3-4b-base` 는 「모델 미정」 막힘이었고 끝난 run 이 없어(㉠ status) 칸을 채워도 낡는 단계가 없다. 같은 캐시의 Qwen3-4B-Instruct-2507(cdbee75f…)은 등록하지 않음(짝 아님 — D2-0598, 참고 행은 필요하면 나중에).
  - **장비**: 14B 전체 매개변수 학습은 A100 ×8 에서 들어가고(장당 약 62.6GB) **H200 ×2 에서는 들어가지 않는다**(약 151GB — 융합 손실 하한도 136GB > 126.9) — 계산 cpt.md §15.11a 〔D2-0593〕 표. 장비가 H200 ×2 로 정해지면 14B 는 측정만 하는 후보가 된다(열린 결정 Q2-223).
- 측정 비용(어림): 지시 모델 셋 + 30B 급 하나의 생성 채점(개발 기출 + 큰 벤치 넷) — 장비가 크면 수 시간. 그 전에 지시 모델 셋의 등록부 판 고정·반입이 필요 — 〔판 4〕 지시 셋(Qwen3-4B·8B·14B)은 판 고정 끝(D2-0597), 반입(`model_import`)은 세 지시 항목이 이미 `baseline.matrix` 에 있어 막힘이 풀림 · 참고 상한 Gemma-4-31B-it 은 등록부 항목 없음(측정 전 판 고정과 함께). ~~Gemma-4-12B-it·Qwen3.5-9B 지시~~(판 3 후보 — D2-0593 로 빠짐).

---

## 2. 지시학습 응답 꼴과 응답 재작성 [2]

### 2.1 꼴

- **assistant = 짧은 근거(1~3문장) + 마지막 줄 `답: <정답 꼴>`**. 객관식은 `답: <보기 문자>`(A, B, C, … — 평가 렌더 `render-1`·`render-7` 과 trainset 의 보기 글자(T9 `key` A~D)와 같음 — 「답: 문자」 통일). 단답은 그 과제 검증기의 정답 꼴(`exact-1` 날짜·숫자, `article-1` 조 열쇠, `set-f1-1` 목록 등 — trainset §6).
- 답 줄은 강화학습 보상의 `answer-line-1`(마지막 `답:` 줄 — `packages/pmodel-verify`)·평가 생성 채점 `extract-2`(eval.md §27.2)와 **같은 줄**이다. 세 곳이 같은 줄을 읽어야 v1 의 「답 줄을 못 지켜 KMMLU 추출 실패 25%」(분석 §3.3 S4)가 되풀이되지 않는다.
- **사용자 턴 끝에 같은 답 꼴 지시**를 붙인다 — 고정 문구 `ans-inst-1`(「마지막 줄에 `답: …` 형식으로 답을 적으세요」 — 정확한 글은 응답 재작성 도구의 계약 상수이고 eval `render-7`·trainset RL 사용자 턴과 **한 글**을 씀; 셋이 다르면 시작 전 검사가 거부). trainset RL 의 지시(§5.1 「마지막 줄에 `답: …` 으로 적으세요」)가 이미 있으므로 그 글을 정본으로 삼고 eval·재작성 도구가 사본을 대조한다(설계 범위).
- 생각 구간: 지시학습 자료에는 생각 흔적을 넣지 않는다(§5) — 출발 모델의 틀이 생각 끔 때 넣는 빈 생각 구간은 **프롬프트 쪽**(손실 없음)에 두어 추론 렌더와 같은 꼴로(sft 계약 회차).

### 2.2 대상 — 어느 기록을 다시 쓰나

| 생산자 | 대상(정답을 검증기로 확인할 수 있는 과제) | 대상 밖(그대로 통과) |
|---|---|---|
| trainset `sft_jsonl` | 과제 표(trainset §5)에서 검증기가 있는 과제 — 객관식(조문 번호 4지 등 `mcq-1`) · 단답(`exact-1`·`article-1`·`set-f1-1`·`issue-1`·`mrc-1`·`date`) — 정확한 과제 목록은 재작성 도구의 계약 상수 표 `RW_SCOPE_V1`(구현 회차가 trainset 실산출의 `task_name` 으로 확정) | 자유 글 과제(판시 요약 T6 등) · 일반 지시 원천 |
| casegen `case_sft_jsonl` | 사안 적용 문항(이미 「풀이 + 마지막 줄 `답: …`」 — casegen §6.1; 응답은 우리 끝점의 큰 생성 모델 글이라 출발 모델 꼴로 다시 씀) — 검증기 = casegen 계약의 rl 명령과 같은 것. 객관식 보기 표지 `①~④` 는 **「답: 문자」 통일로 A~ 로 바꿈**(사용자 턴의 보기 줄머리와 답 줄을 함께 — 줄머리 꼴이 규칙에 맞지 않으면 대상 실패 `option_markers`) | 판정 미통과분(원래 입력에 없음) |
| sftgen `synthetic_sft_jsonl` | 판 1 은 **대상 없음** — 응답이 근거를 이름으로 밝히는 서술형 꼴뿐이고(sftgen.md §4.1 「응답 꼴」) 짧은 정답 꼴이 없음 | 전부(그대로 통과) |

- 분석 §9 [2] 의 변수 정의(「지시학습 **객관식·단답** 기록의 응답 꼴」)를 그대로 범위로 삼았다(설계 범위 안의 읽기). 자유 글 기록의 자기 재작성(분포 격차를 줄이는 효과는 같음)은 이 결정 밖 — 필요하면 파일럿 뒤 새 결정.
- 일반 지시 원천(oasst2·dolly·aya·Magpie-Ko 등 — `sft.general_sources`)은 다시 쓰지 않는다(사람 저작·허용 모델 생성 그대로).
  - 〔2026-11-23 사람 결정 D2-0662 ①〕 **예외 — C 갈래(S_C)의 일반 몫**: 출발 모델(같은 크기 공식 지시)이 원 사용자 턴에 생각 끔·온도 0·씨앗으로 한 번 **자기 생성**한 응답으로 바꾼다(재작성이 아니라 자유 생성 — 정답 대조 없음, 목적은 출발 분포 보존). B 갈래 일반 몫은 위 문장 그대로(외부 응답). 도구 계약 `docs/tools/respgen.md` §21(명령 `selfgen`) · 받는 쪽 `docs/tools/mix.md` §36 · 안전 몫 포함 여부·S_C 일반 몫 원천 구성은 열린 결정 Q2-239·Q2-240.

### 2.3 갈래별 처리 — 누가 다시 쓰나

- **기본 모델은 응답을 쓸 수 없다**(지시학습 전 — 채팅 틀 생성 추출 실패 99.5~100%, 분석 §3.1). 그래서 「출발 모델이 직접 다시 쓴다」는 C 에서만 글자 그대로 성립한다.
- **결정(D2-0584 ③ — Q2-209 (가))**: 다시 쓰는 모델 = **짝 공식 지시 모델(A0) 하나**, 재작성 한 번의 산출을 **B0·B1·C 가 함께** 쓴다(C 는 그 부분집합 — `sft.instruct_start.max_records` 안). C 에게는 자기 재작성(분석 §6 ② (다) — SDFT), B0·B1 에게는 「같은 계열·같은 크기 공식 지시 모델이 쓴 꼴」이다.
  - `base_model.deploy_start` 를 짝과 다른 모델로 고르면(§1.5) C 의 자료는 그 모델이 자기 응답을 따로 다시 쓰고(재작성 두 벌), B0·B1 의 자료는 그대로 주 모델의 짝이 쓴다.
  - 까닭: ① B0·B1 은 같은 S 여야 하므로(§1.1) 갈래마다 다른 모델로 쓸 수 없다 ② 기본 갈래의 지시학습이 따라갈 꼴로 같은 계열 공식 사후학습의 꼴이 가장 가깝다(v1 은 다른 계열 큰 모델의 짧은 답을 따라가 공식 지시 모델 위에서도 MMLU-Pro −30%p — 분석 §3.3 S1·S3) ③ 재작성이 한 번이라 GPU 시간이 한 벌.
  - **D2-0050(증류 보류)과의 관계**: 증류는 「더 큰 교사의 출력으로 학생을 학습」(교사 상한 30B 대 — `sft.distill_teacher`)이다. 이 재작성은 정답·근거를 주고 **같은 크기·같은 계열** 공식 모델이 자기 꼴로 다시 쓰게 해 정답 일치분만 쓰는 것이라 별개로 기록한다(D2-0579 [2] 문구). config `sft.distill: off` 는 그대로.
- 대안(Q2-209 (나) 규칙 꼴·(다) 지금 꼴)은 채택되지 않음(open.md Q2-209 닫힘 기록).

### 2.4 어느 도구가 맡나 — 결정: 새 도구 `respgen`(응답 재작성 — D2-0584 ④, Q2-210 (가))

| 안 | 장점 | 문제 |
|---|---|---|
| **(가) 새 도구 `respgen`**(추천) | 실행 환경이 맞음 — 등록부 판 고정 모델을 **로컬 GPU 에서 오프라인**(vLLM 배치)으로 돌림(eval 의 생성 채점과 같은 엔진 길). 재작성 모델의 정체 = 반입 산출의 content_id → 산출 열쇠에 그대로 듦. 생산자 셋(trainset·sftgen·casegen)의 산출을 한 곳에서 받음. 검증은 `pmodel-verify`(trainset·rl 과 같은 코드) | 도구 하나가 늘어남(설계 §2.2 — 새 도구는 사람 결정 기록) |
| (나) sftgen 새 명령 | 생성 도구 자리 | sftgen·qagen·rephrase·casegen 은 **원격 끝점**(우리 서버의 큰 생성 모델) 길이고 끝점 판은 검증할 수 없음(`revision_verified false` — generation-common §G5). 생성 엔진 사본(`_vendor/pmodel_gen`)을 고치면 그 사본을 실은 도구의 산출 열쇠가 바뀔 수 있음 — **진행 중 단계(qagen_bulk_core_kci)가 같은 엔진 사본**을 씀 |
| (다) eval 새 명령 | 로컬 생성 엔진이 이미 있음 | 평가 도구가 학습 자료를 내게 됨(소비자·수명주기가 다름 — 평가 문항과 학습 자료를 한 도구가 다루면 봉인·차단 경계가 흐려짐) |

- 「우리 끝점 대신 출발 모델(로컬 GPU 추론)」: (가) 는 끝점을 쓰지 않는다 — 네트워크 단계가 아님(`compute.network_stages` 에 넣지 않음).

### 2.5 `respgen` 계약 초안(판 1 — 〔판 2〕 도구 계약 문서 **`docs/tools/respgen.md`**(R0)로 옮겨 지음 — 겹치면 그 문서가 이김, 아래 표는 이력)

> 〔판 2 — R0 에서 바뀐 것〕 ① 받는 입력 = trainset `sft_jsonl` 하나(원천당 run 하나) — sftgen 은 대상이 0 이라 받지 않고(통과만 시키는 사본을 만들지 않음 — 그 산출은 mix 가 직접 받음), casegen 은 쓰임 결정 뒤 판 2 ② 답 꼴 지시 사본 대조(`ans_inst.same_text`)는 시작 전 검사가 아니라 **계약 시험**(실행 중인 도구가 남의 소스를 읽지 않게) ③ 017 뉴스 MRC(일반 몫)의 포함은 열린 결정 Q2-216 ④ 규모 ㉠: trainset 지시학습 승인 산출 1,726,176 가운데 대상 꼴 1,478,753(017 을 빼면 1,119,538) — 아래 「분량 어림」(가정 5,000 tok/s·100만)은 respgen.md §12 의 프리필 포함 어림으로 대체 ⑤ 새 기록의 `task.evidence_span = null` ⑥ 실행 이미지 `containers/infer-vllm`(eval V1 생성 엔진과 같은 이미지) ⑦ 새 시작 전 검사 `model.output_use_allowed`(D2-0068 ② 금지 계열)·`inputs.single_source`·`inputs.scope_known`.

**명령 `rewrite`**

| 칸 | 내용 |
|---|---|
| consumes | `records`(여럿 — `sft_jsonl` · `case_sft_jsonl` · `synthetic_sft_jsonl`, 모두 승인 산출) · `model`(`checkpoint_hf` — 재작성 모델의 `model_import` 산출) · `verifier`(trainset `verifier` 묶음 — 이름-판·sha) · `evidence`(선택, 여럿 — `clean_text_jsonl`: 기록에 근거가 없을 때 `meta.source_doc_id`·`unit_key` 로 조 글을 찾는 재료) |
| produces | `records`: **`sft_rewritten_jsonl`**(새 타입 — `sft_jsonl` 의 하위, is_a — mix sft 가 FL-04 로 받음) — **입력 기록을 모두 냄**: 대상이고 통과한 기록 = 새 응답, 대상 밖 = 그대로(`meta.rewrite.applied = false`), 대상인데 실패 = 내지 않음(장부에 사유) · `report`: 기록 id·사유 코드·과제별 셈(글 없음) |
| parameters | `pairs`(← config `base_model.instruct_pairs`) · `primary`(← `base_model.primary`) · `form`·`keep`(← `sft.response_form.form`·`keep`) · `batch`(엔진 배치 — 생성 결정성이 「같은 기계·같은 배치」에서만이라 **실행 열쇠에 넣음**, eval.md §14.2) · `sample`(시범 — 원칙 10: 생산자마다 기록 1,000 먼저 → 사람 보고 → 전체) · 계약 상수(설정에 두지 않음 — D2-0049): 재작성 지시문 판 `rw-1`, 근거 문장 상한 3, 출력 상한 384 토큰, 답 꼴 지시 `ans-inst-1`, 대상 표 `RW_SCOPE_V1` |
| 재작성 | 사용자 턴 = `rw-1` 지시(「주어진 정답과 근거만으로 1~3문장의 짧은 근거를 쓰고 마지막 줄에 `답: <정답>` 을 그대로 적으세요 — 근거에 없는 조문·판례를 새로 들지 마세요」) + 원 사용자 턴(보기 포함) + 정답 꼴 + 근거(우선순위: 기록 안 근거 — trainset `task.evidence_span`·`context` 글 / `evidence` 입력에서 찾은 조 글 / 없으면 「근거 없음 — 문제 안의 사실로만」). 생각 끔(등록부 선언), 탐욕 1회 |
| 채택 | ① 생각 구간을 지우고 `answer-line-1` 로 마지막 `답:` 줄을 뽑음 ② 그 과제의 검증기(`verifier` 묶음 — trainset §6)로 정답과 대조 → **통과분만**(`sft.response_form.keep = answer_match_only`) ③ 통과한 기록의 답 줄은 정답의 정규 꼴 `답: <정답 꼴>` 로 바꿔 적음(학습 표적의 답 줄을 한 꼴로 — 설계 범위) ④ 근거 줄 수·출력 상한 초과는 실패(`too_long`) ⑤ 한국어 아닌 출력(한글 비율 — 계약 상수)은 실패(`lang`) ⑥ 객관식 보기 표지가 `①~⑳`·숫자 꼴이면 재작성 전에 사용자 턴의 보기 줄머리를 `A.`~ 로 바꾸고 정답도 글자로(규칙 — 바꿀 수 없으면 `option_markers` 실패) |
| 새 기록 | `messages` = [원 사용자 턴 + `ans-inst-1`, 새 assistant] · `meta.rewrite = {applied, model_content_id, prompt_ref: rw-1, verifier_ref, original_sha256}` · id·`group_id`·`exposure_key`·보존 표시는 원 기록 그대로(파생 id 없음 — 같은 기록의 다른 렌더) |
| precheck | `inputs.types`(위 셋 밖이면 `input_invalid`) · **`model.is_pair`**(받은 모델 이름 ∈ {`pairs[primary]`, `deploy_start`(← config `base_model.deploy_start` — 배포 후보 갈래의 자기 재작성, §2.3)} — 아니면 `rewriter_not_pair`; `primary` null 이면 `param_value_missing`) · `model.instruct_declared`(kind instruct·`chat_template = from_tokenizer`·생각 끄는 법 선언 — 아니면 eval 과 같은 `thinking_cannot_be_disabled`·`model_declaration_missing`) · `verifier.covers_scope`(대상 과제의 검증기가 묶음에 모두 있음 — 아니면 `verifier_missing`) · `ans_inst.same_text`(trainset RL 사용자 턴의 답 꼴 지시와 같은 글 — 아니면 `input_invalid`) · `env.gpu`·`output.*`(공통) |
| postcheck(checks) | `layout`·`jsonl`·`record` 공통 + `rewrite.ledger_balanced`(입력 = 대상 통과 + 대상 밖 + 대상 실패, 생산자별) · `rewrite.answer_line_last`(`applied` 기록의 마지막 줄 = `답: …`) · `rewrite.reverified`(저장한 응답을 같은 검증기로 다시 대조 = 모두 통과) · `rewrite.ids_preserved`(새 id 없음·중복 없음) · `messages.no_think`(생각 구간 없음) · 상속(`sft_jsonl` 의 requires — 보존 대조 `split.*` 포함) |
| measures | `respgen.counts{in, in_scope, rewritten, passed_through, dropped{answer_mismatch, no_answer_line, too_long, lang, option_markers}}`(생산자·과제별) · `respgen.pass_rate{by_task}` · `respgen.len_tokens{p50, p90, max}`(새 응답) · `respgen.citation_unverified_rate`(새 응답의 조문 인용 가운데 근거·질문에 없는 것의 몫 — **보고만**, 채택에 쓰지 않음: D2-0579 문구가 「정답 일치」만이라) · `respgen.gap{nll_old, nll_new}`(재작성 모델이 원 응답·새 응답에 매기는 토큰당 음의 로그 우도 평균 — 분포 격차, v1 1.59·1.16 이 비교 자리 ㉡ 분석 §3.3 S3) · `respgen.engine{vllm, batch, max_new_tokens}` |
| errors(recovery 재료) | `rewriter_not_pair`(config · 2 — 「재작성 모델 <받은 이름> 이 주 모델 <primary> 의 짝 <짝 이름>(config base_model.instruct_pairs)과 다릅니다. 단계의 model 입력을 짝 모델의 반입 산출로 바꾸거나, 짝 표를 고치려면 먼저 사람 결정을 받습니다」) · `verifier_missing`(input · 2 — 「대상 과제 <과제> 의 검증기 <이름> 이 검증기 묶음에 없습니다. trainset verifiers 를 새 판으로 다시 내고 승인합니다」) · `param_value_missing`(config · 2 — 「base_model.primary 가 비어 있어 짝을 정할 수 없습니다 — 장비 기한(Q2-110)에 조율자가 적습니다」) · 통과율이 낮은 것은 오류가 아니라 보고(과제별 통과율 — 사람이 승인 화면에서 봄) |
| 정체 | derivation_key = 입력 content_id 들 + 재작성 모델 content_id + 검증기 sha + `rw-1`·상수 판 + 엔진 판 + `batch`. 같은 기계·같은 배치에서만 바이트 같음을 주장(eval.md §14.2 와 같은 범위) |

- **시범 먼저**(원칙 10 · 사람 지시 「pilot first」): 생산자마다 1,000 기록 → 과제별 통과율·길이·인용 측정·분포 격차를 사람에게 보고 → 전체. 과제 통과율이 낮은 과제가 있으면(예 50% 미만 — 보고 표시만, 설계 범위) 그 과제는 지시문 판을 고쳐 다시 시범.
- **분량 어림**(가정을 밝힌 ㉠ — 실제는 시범 measure 로): 대상 기록 수 N, 새 응답 평균 약 120 토큰, 2장 vLLM 합산 출력 약 5,000 tok/s(가정)이면 N = 100만에서 약 6.7시간. 대상 기록 수는 trainset 승인 산출의 과제별 수로 구현 회차가 셈(trainset 지시학습 174.8만 가운데 검증기 있는 과제 몫 — 직접 확인).

### 2.6 mix·sft 와의 이음

- mix `sft` 는 재작성 산출을 받는다 — 같은 생산자의 원 산출과 재작성 산출을 **함께 받으면 거부**(같은 id 가 두 번 — 이미 있는 중복 검사로 잡힘)하고, 대상 생산자(trainset·casegen)는 재작성 산출만 받도록 레시피를 바꾼다(mix 계약 회차 — 지금 다른 에이전트가 mix 를 고치는 중이라 mix.md 에 쓰지 않음). 〔판 6 — mix §31.5〕 계약 문안: 함께 받으면 시작 전 검사가 부모 관계로 거부(`inputs.rewrite_not_doubled`), 재작성 안 된 객관식·단답 기록이 오면 거부(`response_form_unmet`), 실패분은 되채우지 않음, 보존 목록·몫 이름 같은 생산자 기록은 부모 trainset 산출에서 읽음, 한 혼합의 재작성 모델은 하나. 재작성으로 빠진 기록만큼 도메인 몫이 줄면 mix 의 기존 규칙(실현 가능한 최대 몫을 알리고 멈춤 — D2-0522 Q2-176 ⑤)이 그대로 다룬다.
- C 의 S_C 는 같은 재작성 산출에서 `sft.instruct_start.max_records` 만큼(mix 의 별도 갈래 — 표집 seed~~·도메인/일반 몫은 S 와 같은 규칙~~, mix 계약 회차 — 〔감사 TT11〕 몫은 S 와 다름: 아래 〔판 5〕·〔판 6〕). 〔판 6 — D2-0608 · mix §31.4〕 S_C 는 S 의 부분집합이 아니다(경찰 몫이 S 보다 커서 S 에서 고르게 뽑으면 못 지킴) — **같은 입력(재작성 산출)에서 mix 새 명령 `sft-instruct-start` 가 따로 혼합**(같은 seed·같은 순서 열쇠라 겹침은 큼). 일반 몫은 S 의 0.30 을 쓸 수 없어(경찰 ≥ 0.80 전체 기준이면 일반 ≤ 0.20) 새 키 `sft.mix.instruct_start_general_ratio`(열린 결정 Q2-230). 〔판 5 — D2-0603 ②〕 단 **경찰 몫 하한은 S 와 다르다**: S 는 `sft.mix.police_share_min` 0.60(B 갈래 — 연구 갈래 B0·B1·2×2 가 함께 쓰는 S), S_C 는 **0.80 이상**(config 제안 `sft.mix.instruct_start_police_share_min` — mix 소유 접두라 실키는 MX-rw 가 처분과 함께). 〔판 6 — D2-0608(Q2-228 (나))〕 두 값 모두 **분모 = 지시학습 전체 건수**(옛 문안 「도메인 몫 안」 대체 — S: 경찰 ≥ 0.60 · 경찰 밖 도메인 ≤ 0.10 · 일반 0.30). 공식 지시 모델은 일반 지시 능력을 이미 갖추었으므로 가벼운 지시학습은 경찰 쪽으로 더 기운다.

---

## 3. 학습 전 평가 하네스 관문 [3] — 정본 `docs/tools/eval.md` §27

요약만: 기준점(학습 전) 행마다 새 명령 `eval validity` 가 (a) 큰 벤치 95% 하한 > 우연 + `chance_margin_pp` (b) 고른 보기 자리 최대 몫 ≤ 정답 자리 최대 몫 + `position_margin_pp` (c) 지시 모델의 채팅 틀 우도와 생성 채점 차 ≤ `render_gap_pp` (d) 생성 정확도 분모 = 전체 문항을 기계로 확인하고, 실패한 **기준점** 행은 비교 표에서 빼고 이유를 남긴다((c) 만 실패면 우도 결과만 뺌). 학습한 모델의 행은 빼지 않고 「하네스 경보」로 보인다. 공식 지시 모델의 공개 점수 재현은 보고만(표 행 아님). 값 = `eval.validity`.

---

## 4. 지시학습 멈춤 기준 · 짧은 파일럿 [5] — sft 계약 회차(S0)가 도구 계약으로 옮김

> 〔S0 끝 — 2026-11-21〕 도구 계약 **`docs/tools/sft.md` §8**(멈춤 기준·파일럿 확인·분포 격차)로 옮겼다 — 겹치면 그 문서가 이긴다. ~~바뀐 것: §4.1 의 「지점마다 eval 생성 채점 → 다음 몫」 두 단계 흐름 대신 학습 안에서 eval `probe` 망각 문항(채팅 틀 보기 우도)으로 판정~~ → 〔판 4 — 사람 결정 D2-0597, Q2-225 닫힘〕 **아래 §4.1 의 두 단계 흐름(지점 생성 채점)이 정식 멈춤 기준으로 돌아옴** — 명령 꼴은 sft.md §8.1(`train-part` 조각 → eval 생성 채점 → 다음 조각의 시작 전 판정), 학습 안 probe 는 조기 신호(보고만). 파일럿 확인은 본 run 의 시작 전 검사(파일럿 결과·A0 결과 입력, 파일럿에 묶인 인정 키 — 파일럿 하나가 시드 둘 확인, sft.md §8.2).

### 4.1 공식 지시 출발(C)

- 학습 진행 몫 `sft.alarm.eval_points_share`(10%·25%·50% — 〔배선 S5〕 옛 자리 `sft.alarm.instruct_start.eval_points_share`, sft.md §35 ②)의 지점마다 가중치를 내보내 eval 이 **망각 감시 객관식 벤치**(cpt 경보와 같은 묶음 — cpt.md §15.8: KMMLU-Redux · KMMLU-Pro 비법률 · HAE-RAE(제외 하위 뺌) · MMLU-Pro 통과분(법 밖))를 **생성 채점**(render-7·생각 끔·분모 전체)으로 잰다. 기준점 = 출발 모델(A0)의 같은 채점(§3 관문을 지난 행).
- 평균 하락 = 출발 − 지금 > `drop_pp`(2.0) 이고 `ci_excludes_zero` 면 문항 짝 bootstrap 95% 구간이 0 을 덮지 않을 때 **멈춤 → 사람 확인**(오류 `sft_forgetting_alarm` — human · 2). 계속하려면 `acknowledged_until_share` 를 config.local.yaml 에 적고 같은 명령(cpt 망각 경보와 같은 짜임 — 경보 값은 cache_ignore, 산출 바이트 불변).
- 지점 평가는 지시학습 run 안이 아니라 eval 이 내보낸 지점을 읽어 잼(cpt 처럼 이미 렌더한 망각 문항을 학습 도구가 채점하는 길은 생성 채점에서는 비용·결정성 부담이 커 쓰지 않음 — 설계 범위: sft 는 지점마다 멈춰 eval 결과를 기다리는 두 단계 흐름 — `sft train --until <몫>` → eval → 다음 몫. 정확한 명령 꼴은 S0). 〔판 4〕 명령 꼴 = sft.md §8.1 — `train-part`(조각 · 산출 지점 가중치 `point` + 재개 상태 `state`) → eval 생성 채점 → 다음 조각이 시작 전 검사에서 판정(경보면 시작하지 않음 — 사람 확인) · 마지막 조각은 `train`. 학습 안 probe 보기 우도는 조기 신호로 보고만(D2-0597).

### 4.2 기반 출발 짧은 파일럿(B0·B1)

- 본 지시학습 전에 자료의 `pilot_share`(5%)로 먼저 학습 → 개발 기출 804(생성 채점·생각 끔·분모 전체) 정확도가 A0 보다 `exam_gap_pp`(5.0)%p **넘게** 낮으면(점 추정) 본 지시학습 전에 사람 확인.
- **멈춤이 아니라 확인인 까닭**: 연구 갈래는 A0 를 넘는 것이 목적이 아니라 B1 − B0 을 재는 것이라, A0 보다 낮아도 사람이 「레시피를 바꿀지 / 그대로 갈지」를 고른다(분석 §9 [5] 추천 (가) 문구 「본 지시학습 전에 사람 확인」 그대로). B1 의 파일럿은 본 CPT 가 끝난 뒤 그 체크포인트로.
- 같은 파일럿 결과에서 §2.5 의 분포 격차(`respgen.gap`)·추출 실패율·응답 길이를 함께 보고.

### 4.3 출발 전 기록 — 분포 격차

sft 출발 전 점검(S0)에 **출발 모델의 응답 손실**(지시학습 자료 표본의 assistant 토큰 평균 음의 로그 우도)을 기록한다(분석 §5 S3 행 — 설계 범위). 멈춤 기준이 아니라 보고: v1 은 공식 지시 모델 위 첫 걸음 응답 손실 1.59(전체)·1.16(재구성판) ㉡ 분석 §3.3 이었다.

---

## 5. 생각 모드 [6]

- **주 채점 = 생각 끔** — 기준점(D2-0384 B1 — 그대로)·지시학습 뒤·강화학습 뒤 모두. 강화학습 효과 보고는 **끔이 주, 켬이 보조**(config `rl.report_thinking`) — D2-0565 ③ 의 「주 채점 = 생성 후 파싱(생각 켬)」을 이렇게 갱신하고, 같은 결정의 나머지(추출 규칙 고정·추출률 함께 보고·보조 = 보기 문자 우도·분석 계획 고정 때 사전 등록)는 그대로.
- 켬 결과는 **따로 표**(추출 실패율 병기 — 주 결과와 섞지 않음; eval.md §14.1 「생각이 켜진 결과를 꺼진 행과 섞지 않음」).
- 지시학습 자료: 생각 흔적 없음(sftgen X7 그대로) · 출발 모델 틀이 끔 때 넣는 빈 생각 구간은 프롬프트 쪽(§2.1). 학습 데이터에 생각 흔적을 섞을지(추론 모드 혼합 비율·다턴 규칙·교사)는 열린 결정 **Q2-004** 에 그대로 남는다(이번 결정은 그 질문의 「채점 조건」 몫만 닫음 — open.md Q2-004 행에 적음).

---

## 6. 병합 갈래 관문 [7] · 저장 끝 토큰 · 해석 규칙

### 6.1 병합 갈래 — 보류(D2-0581) · 관문 문구만 유지(D2-0579 [7])

- **보류**: 사람 결정 D2-0581(「넣는 것은 보류하자」) — 「사전학습한 기본 모델 + 공식 지시 모델 병합」(chat vector — `sft.arms` 의 B) 갈래를 이 설계에 넣지 않는다. 배포 후보 = 공식 지시 모델 출발 + 도메인 학습 + 강화학습(C), 사전학습 효과 = 같은 마무리 학습끼리(B1 − B0). `sft.arms` 의 값 목록은 그대로 두되(값 변경은 사람 변수 — 뺄지는 sft 계약 회차의 보고 안건) B 는 돌리지 않으며, 주 표·구현 회차 목록에 병합 **갈래** 행이 없다. 〔판 2 — D2-0584 ①〕 다만 **학습 없는 병합 진단 시험 1회**를 사전학습 효과 갈래 안에 둔다(§6.1a) — 갈래가 아니라 진단이고, 관문을 넘을 때만 표에 한 행.
- **병합을 할 경우의 조건**(D2-0579 [7] 문구 그대로 — config `sft.merge_gate`): 같은 생성 채점으로 ① 추출 실패율 ≤ 5% ② 개발 기출 정확도 ≥ 같은 출발의 기본 갈래(A) — 둘 다 넘을 때만 비교 표·다음 단계에, 못 넘으면 수치와 함께 「관문 탈락」 보고만(v1 병합 셋 추출 실패 76~100% ㉡ 분석 §2.3).

### 6.1a 병합 진단 시험(〔판 2〕 사람 결정 D2-0584 ① — 학습 없음 · 사전학습 효과 갈래 안 · 1회)

> 근거: 분석 `docs/research/2026-11-21_v1-merge-analysis.md` §0·§6(v1 병합 시험은 병합본만 생성 설정 없이 서빙돼 끝 토큰 결함이 섞였고, 병합 전 층별 변화 크기 측정이 없었음 — 「방식이 안 된다」를 증명하지 못함 ㉡). 갈래(병합본 위에 지시학습·강화학습)는 **여전히 보류**(D2-0581) — 이것은 진단이다.

**무엇을 만드나** — 채팅 벡터 병합(작업 산술): 텐서마다 `W_병합 = W_CPT + α · (W_지시 − W_기반)`, α ∈ {0.5, 1.0}. 텐서 범위 = 텍스트 몸통 전부(임베딩·출력 머리 포함 — 셋의 어휘 크기·텐서 이름·모양이 모두 같을 때만; 다르면 거부 `input_invalid`). TIES 등 다른 병합법·격자 넓히기는 하지 않는다(D2-0584 ① 의 계수 둘만).

| 칸 | 내용 |
|---|---|
| 재료(학습 없음) | ① **감쇠 끝** = 파일럿 B1 첫 시드의 `pretrain` 산출 `final`(사람이 고른 바닥 갈래 — cpt.md §15.10) ② **이른 지점** = 같은 시드의 `stable` 산출 `points` 가운데 `tokens_seen` 이 `cpt.chatvec.early_point_tokens`(0.5B)에 가장 가까운 지점(같으면 이른 쪽). 새 학습을 하지 않는다 |
| 기반 · 지시판 | 기반 = B1 의 init(기본 모델 `model_import` 산출 — CPT 체크포인트 `checkpoint.json` 의 계보가 이것을 가리켜야 함) · 지시판 = `base_model.instruct_pairs[primary]` 의 `model_import` 산출(A0) |
| 계산 | 텐서 하나씩 흘려 읽기(셋 × 텐서 하나만 메모리에) · **fp32 로 계산해 bf16 으로 저장** · CPU 만(GPU 줄 아님) · 4 개(재료 둘 × 계수 둘), 하나에 수 분(v1 만들기 76~88초 ㉡ 분석 §6) |
| 설정 이어받기(v1 결함 M1 방지) | 토크나이저 파일·채팅 틀·`generation_config.json`·`config.json` = **지시판의 것을 바이트 그대로** 복사 · `checkpoint.json` 의 `declaration`·`tokenizer_line` = 지시판 값 · 계보 칸 `init = {mode: merged, merge{method: chat_vector, coef, cpt, base, instruct, point_tokens}}`(`init.mode` 닫힌 값에 `merged` 를 더함 — types.toml `checkpoint_hf` 주석·`checkpoint.meta_shape`, C-mg 가 시험과 한 커밋) |
| 끝 토큰 검사 | `checkpoint.eos_preserved` 를 병합 산출에도 — 기준 목록 = **지시판**의 `generation_config.json` 끝 토큰(Qwen3-8B 공식 지시 `[151645, 151643]` ㉠ §6.2) ⊆ 병합본 목록 · 덧붙여 `checkpoint.tokenizer_copied`(토크나이저 파일 sha256 = 지시판) |
| 병합 전 측정(기록만 — 문턱 없음, 선행 연구 없음 ㉡ 분석 §6 ④) | 층마다(그리고 임베딩·출력 머리 묶음) ‖W_CPT − W_기반‖_F · ‖W_지시 − W_기반‖_F · 크기 비 · 두 변화의 코사인 → 산출 `chatvec.json{layers[{name, cpt_norm, inst_norm, ratio, cosine}], summary{ratio_p50, ratio_max, cosine_p50}}` — 병합 가중치를 쓰기 **전에** 같은 run 이 셈(병합이 실패해도 측정은 남음) |
| 재계산 검사 | `cpt.chatvec_recompute` — 첫·가운데·마지막 텐서를 세 입력에서 다시 계산해 저장 바이트와 같음 · `chatvec.json` 의 첫 층 크기 다시 셈 |
| 평가 | 병합본 넷 = `checkpoint_hf`(채팅 틀 `from_tokenizer` 선언) → eval **생성 채점**(`render-7` · 생각 끔 · 탐욕 · `extract-2` · 분모 = 전체 — §1.3 과 같은 채점) — 개발 기출 804 + 망각 감시 큰 벤치. 하네스 관문(eval `validity`)에서는 계보에 CPT 가 있으므로 「학습한 행」(빼지 않고 경보 표시) |
| 원 출력 20개 | 보고(verdict 재정의 회차)가 병합본마다 **공개 망각 감시 벤치** 결과에서 sha256(`raw20:<seed>:<item_id>`) 순 앞 20 문항의 `model_output` 원문(생각 구간·잘림 표시 포함)을 싣는다 — 기출 글은 싣지 않음(개발 기출도 보고 문서에 문항 글을 옮기지 않는 규칙 그대로) |
| 관문(D2-0579 [7] — config `sft.merge_gate`) | 같은 생성 채점으로 ① 개발 기출 추출 실패율 ≤ 5% ② 개발 기출 정확도 ≥ 같은 init 의 기본 갈래 B0(파일럿 B0 — 점 추정). **둘 다 넘으면** 배포 후보 표에 한 행(「병합 진단 — 학습 없음」 표시), 못 넘으면 「관문 탈락」과 수치·원 출력 20개만. 판정은 보고 쪽이 이 산출들의 measure 를 읽어 적음(도구가 다른 단계 상태를 바꾸지 않음 — D2-0048) |
| 고르기와의 관계 | 병합 행은 배포 후보 **고르기 대상이 아니다**(D2-0584 ② 가 B1·C 둘로 정함 — §7.2a). 관문을 넘고 B1·C 보다 개발 기출이 높으면 그 사실을 보고하고 다음은 사람 결정(그때 Q2) |
| 비용 상한(분석 §6 ⑥) | 병합 넷 × 생성 채점 한 번. 학습·탐침 추가 없음 |

**어느 도구가 맡나 — 추천: cpt 의 새 명령 `chatvec`**(설계 범위 안의 결정 — 조율자가 다르면 바꿈)

| 안 | 장점 | 문제 |
|---|---|---|
| **(가) cpt 새 명령 `chatvec`**(추천) | 사전학습 효과 갈래의 도구 · fp32 평균 후 bf16 저장(`merged` — §15.7)·HF 내보내기·끝 토큰 검사(§15.8b)를 이미 계약에 둠 · 지금 구현 회차 중이라(C1 끝, C2~C5 남음) 명령을 더해도 **끝난 단계의 낡음이 늘지 않음**(cpt 승인 산출은 배선용 `cpt-tiny` 뿐 — 새 명령은 `[compat] commands` 로 기존 명령 산출 불변) | 학습 도구에 CPU 명령이 하나 섞임(단위 gpu = false 로 줄을 가름) |
| (나) ckpt 새 명령 `merge` | ckpt §1 이 `merge`(last-k 평균 등)를 「뒤로」로 적어 둔 자리 · 모델 파일 다루기 도구 | ckpt 는 **봉인된 단계 3 의 도구**(반입·관문 산출이 봉인 단계 기준점의 입력 — D2-0395) → 봉인 단계 도구 수정 금지(사람 규칙 2026-11-14). 고치면 src 판이 바뀌어 반입·관문·기준점 run 이 「코드 판 변경」 낡음(호환 선언으로 피할 수는 있으나 규칙 위반). 또 「last-k 평균」 몫은 이미 cpt `merged` 가 가져감 |
| (다) 새 도구 | 경계가 깨끗 | 진단 한 번을 위해 도구 하나(새 도구는 사람 결정 기록 필요) — 비용 대비 과함 |

- **명령 꼴**(C-mg 가 tool.toml 로): consumes `cpt`(`checkpoint_hf` — 하나, 선택) · `cpt_points`(`checkpoint_series` — 하나, 선택; 둘 가운데 정확히 하나 — `inputs.one_material`) · `base`(`checkpoint_hf`) · `instruct`(`checkpoint_hf`) / produces `merged`(`checkpoint_hf`) · `chatvec`(새 타입 `chatvec_report`) / parameters `coef`(float, 0 < α ≤ 2 — ← `cpt.chatvec.coef.<cv05|cv10>`) · `point_tokens`(int | null — ← `cpt.chatvec.early_point_tokens`, `cpt_points` 일 때만) · `pairs`·`primary`(← `base_model.*`).
- precheck(전수): `inputs.one_material` · `edges.cpt_from_base`(CPT 체크포인트 계보의 init = 받은 `base` content_id — 아니면 `input_invalid`) · `model.is_pair`(받은 지시판 이름 = `pairs[primary]` — 아니면 `rewriter_not_pair` 와 같은 꼴의 `instruct_not_pair`) · `inputs.same_shapes`(세 체크포인트의 텐서 이름·모양·어휘 크기 같음) · `model.instruct_declared`(지시판 `chat_template = from_tokenizer`·생각 끄는 법 선언) · `params.values_present`(primary null·coef 범위 밖 거부) · `params.command_fit`(`point_tokens` 는 `cpt_points` 와만) · `env.disk_free`(병합본 하나 bf16 크기 × 1.2) · `env.memory`(텐서 하나 fp32 × 4 + 여유) · `output.*`.
- postcheck: `checkpoint.files_present` · `checkpoint.meta_shape` · `checkpoint.eos_preserved`(기준 = 지시판) · `checkpoint.tokenizer_copied` · `cpt.chatvec_recompute` · `chatvec.shape`.
- 레시피(배선 회차): `chatvec_end_cv05`·`chatvec_end_cv10`·`chatvec_early_cv05`·`chatvec_early_cv10`(파라미터는 config 지도 경로 — 레시피는 리터럴 값을 못 둠) → 각각 eval 생성 채점 단계. 연구 흐름 `cpt_then_sft` 의 `planned` 에 둠(파일럿 B1 첫 시드 승인 뒤).
- 값 = config `cpt.chatvec`(D2-0584 ① 값 — 계수 0.5·1.0, 이른 지점 0.5B). 「감쇠 끝」을 `final` 로 읽은 것(같은 run 의 `merged` — k 평균 — 가 아님)은 설계 범위: 결정 문구 「감쇠 끝」이 학습이 끝난 그 지점이고, k 평균은 그 자체로 가중치 평균이라 병합 효과와 섞임.

### 6.2 체크포인트 저장 끝 토큰 검사(분석 §6 ⑨ — 설계 범위)

학습 도구가 내보내는 HF 체크포인트(cpt `final`·`points`·`merged`, sft 산출)의 `generation_config.json` 끝 토큰 목록이 **출발 모델(init)의 목록을 모두 포함**하는지 사후 검사한다(v1 지시학습 저장에서 생성 설정의 끝 토큰을 토크나이저 값으로 덮어쓴 경고 ㉡ — 분석 §3.5; 공식 Qwen3-8B 의 목록은 `[151645, 151643]`(`<|im_end|>`·`<|endoftext|>`) ㉠ 2026-11-21 이 기계 캐시 파일). sft 산출은 여기에 **채팅 틀의 턴 끝 토큰**(tokenizer_config 의 `eos_token`)도 반드시 포함 — 기본 모델 출발이면 init 의 목록에 턴 끝이 없을 수 있으므로. 검사 이름 `checkpoint.eos_preserved`(types.toml `checkpoint_hf` 쪽 — 구현 회차에 시험과 한 커밋; record 문자열·checks 는 시험 오라클이 파싱). cpt 쪽 문안은 cpt.md §15.8b.

### 6.3 해석 규칙 — 「도메인 이득」은 혼란도만으로 주장하지 않는다

보고(verdict §13.4)에서 「도메인 이득」·「도메인 지식이 늘었다」고 쓰려면 **정확도 지표(개발·최종 기출, 2차 결과)의 개선**이 함께 있어야 한다. 정답 BPB·held-out 혼란도는 그 옆의 보조 지표이고, 혼란도만 좋아진 경우는 「혼란도만 개선 — 정확도 이득 없음」으로 적는다(v1: 법령·판례 BPB −56%·−63% 인데 기출 −6~−8%p — 분석 §2.6·§0.1 (나)). 학습 중 BPB 재료(held-out 글)는 승인 조건에 **학습 문서와의 근접 중복 0 증명**을 둔다(v1 은 검사 없음 — 분석 §3.4; eval 계약 회차가 기존 근접 색인 `near-index-v01` 으로 대조).

---

## 7. 성공 기준과 선택 규칙 초안

### 7.1 「되새김 0」 갈래(D2-0579 성공 기준 — 「도메인 이득을 우선 지표로, 되새김 0 갈래를 대리 탐침·파일럿 비교에 포함」)

- **대리 탐침**(1.7B — P6): 되새김 탐침 점에 **0.0** 을 더함 → ~~`[0.0, 0.15, 0.25, 0.30, 0.50]`~~ 〔판 5 — D2-0603 ①〕 **`[0.0, 0.05, 0.10, 0.25]`**(0.15·0.30·0.50 뺌 — 선행 연구는 소량(수 %) 되새김만 지지, v1 은 되새김 ≈0.5 에서도 붕괴 · 원인은 비율이 아니라 재가열·문서 경계·짧은 답 SFT)(config `cpt.replay_ratio_probe` 주석 — mix 소유 접두라 실키는 mix 가 읽게 되는 배선 회차, mix.md §19 표 B2 줄). 같은 총 토큰(`experiments.replay_compare_fixed = total_tokens`) — 되새김 몫만큼 도메인 반복이 늘어나므로 반복 상한(`cpt.epochs_max`) 안에서 실현되는지 blend 가 점검표로 보임(넘으면 실현 가능한 만큼 — mix 기존 규칙).
- **파일럿**(주 모델 크기 — P7.5): `experiments.arms.cpt_then_sft_replay0`(~~시드 하나~~ 〔판 4〕 시드 둘 — 아래 〔판 3〕 문장대로 2×2 의 (1)) — B1 과 같은 파일럿 자료 표집에서 되새김만 0. 같은 짧은 SFT·같은 개발 평가. 대리 결과는 순위·방향에만 쓰므로(D2-0148 ②) 되새김의 망각 효과처럼 크기에 따라 달라지기 쉬운 것은 주 모델 크기에서 한 번 본다. 비용은 §8. 〔판 3 — D2-0590〕 이 갈래는 시범 2×2 의 **(1) 전체 CPT + 전체 SFT** 가 되고(§7.1a — 시드 둘), 파일럿의 「되새김 약 23%」 B1 갈래는 두지 않는다. 대리 탐침의 0.0 점은 옛 그대로(혼합 순위용 · 시드 하나).
- ~~지금 되새김 명목 0.25(실현 약 22.6% — 빈 코드 채널, `cpt.replay_ratio` 주석) — 「약 23%」.~~ 〔판 5 — D2-0603 ①〕 **본 CPT 기본 되새김 = 0.0**(`cpt.replay_ratio`) — 되새김이 없으므로 빈 채널 회계(명목·실현 차)도 없다. 아래 문장들의 「되새김 약 23% 갈래」는 옛 기본값을 가리킨다.
- 〔판 5 — D2-0603 ①, Q2-222 구체화〕 **본 CPT 되새김 확정 규칙**: 시범 (1)(되새김 0)의 일반 능력 하락(망각 감시 평균 — `experiments.selection.forgetting_max_pp` 와 같은 재기)이 **5%p 안이면 0**, 넘으면 **0.05·0.10 가운데 일반 능력이 덜 떨어지는 쪽**. 학습 중 망각 경보(cpt C5 — 2%p, 멈추고 사람 확인)가 안전장치. 「0.05·0.10 을 어디서 견주나」는 주 모델 크기 시범에 그 갈래가 없어(§7.1a — 네 갈래 모두 되새김 0) 열린 결정 Q2-229 로 올림.
- 〔2026-11-24 — 사람 결정 D2-0671 ③〕 **영어 조항**: 시범 (1)에서 **영어 하락(MMLU-Pro 망각 감시 — 법 밖 몫, 학습 전 대비)이 5%p 를 넘으면** 일반 평균이 5%p 안이어도 되새김 **0.05 — 영어 채널 포함**(`replay.channel_ratio` 그대로 — 영어 25%). 일반 평균이 5%p 를 넘으면 위 규칙(0.05·0.10 — 둘 다 영어 포함). 근거: 1차 Gemma 영어 되새김 0 → 영어 −10.9%p ㉡ D2-0671. 규칙 전문 `docs/tools/cpt.md` §15.32 ②(값 자리 config `cpt.replay_ratio` 주석 — 사람이 값을 고침, 기계는 바꾸지 않음).

### 7.1a 시범 학습 방식 비교 2×2(〔판 3〕 사람 결정 D2-0590·D2-0592 — D2-0587 ③·D2-0588 의 LoRA 갈래 구성을 대체, 두 갈래로 줄인 D2-0591 은 철회)

> 〔2026-11-24 — 사람 결정 D2-0673〕 ① C 갈래(공식 지시 출발)에 **전체 SFT 갈래**를 LoRA C 와 나란히(학습률 1e-6·3e-6·1e-5 — `docs/tools/sft.md` §39) ② 방식 비교 보고에 **「같은 학습 손실 지점」 표**(`docs/tools/verdict.md` §13.7 — 학습률이 다른 갈래는 학습량을 맞춰 견줌) ③ B 갈래 본 학습은 전체 그대로 — 아래 2×2 결과로 최종 확정.

- **왜**: 사람의 사전 성공 사례(Qwen3-4B 가 공식 지시 모델보다 경찰 기출 상대 약 15% 높음 — D2-0582·D2-0583)는 **LoRA 사전학습 + LoRA 지시학습**이었다(지시학습도 LoRA — 확인됨). 우리 주 경로는 전체 매개변수(D2-0127 ②)라, 사전학습·지시학습 각각에서 「전체 학습이 LoRA 보다 나은가」를 같은 모델·같은 자료로 잰다.
- **네 갈래**(주 모델 크기 파일럿 · 되새김 모두 0 — 사람 파일럿과 같은 조건 · 시드 둘 `stop_rule.pilot_seeds`). 네 갈래인 까닭(D2-0592): (1)·(2) 두 갈래만으로는 차이가 사전학습에서 왔는지 지시학습에서 왔는지 나눌 수 없다. 파일럿의 되새김 약 23% 갈래·4B 크기는 넣지 않는다(결과를 보고 필요하면 더함):

| 갈래 | 사전학습(CPT) | 지시학습(SFT) | config | 짝 비교 |
|---|---|---|---|---|
| (1) | 전체 | 전체(연구 갈래의 고정 지시학습 S) | `experiments.arms.cpt_then_sft_replay0` | 기준 |
| (2) | LoRA(`cpt.lora_arm`) | LoRA(`sft.lora_arm`) | `lora_cpt_lora_sft_replay0` | 사람 파일럿 재현 — 둘 다 LoRA |
| (3) | LoRA — (2) 와 같은 CPT 산출 | 전체 — (1) 과 같은 S | `lora_cpt_full_sft_replay0` | (3) − (1) = 사전학습 방식 |
| (4) | 전체 — (1) 과 같은 CPT 산출 | LoRA — (2) 와 같은 값 | `full_cpt_lora_sft_replay0` | (4) − (1) = 지시학습 방식 · (2) − (3) 도 같은 물음 |

- 〔판 7 — 사람 결정 D2-0635·D2-0636〕 **아래 순서는 이 서버에서 바뀜**: 주 모델 = Qwen3-4B 로 먼저 정하고(①의 측정을 기다리지 않음) 2×2 네 갈래를 4B 로 돈다. ①의 세 후보 측정은 이 서버에서 그대로 하되 그 결과는 서버 이전 뒤 주 모델(8B·14B 학습)을 고르는 데 쓴다. 아래 「4B 로도 네 갈래를 함께」 선택지는 주 모델이 4B 가 되어 본 시범과 같아짐(그 문장 끝 그대로).
- **순서**(〔판 3〕 사람 결정 D2-0594 「추천대로 진행해」): ① 세 후보(Qwen3-4B · 8B · 14B — `base_model.model_choice`)의 공식 지시 모델을 같은 생성 채점(개발 기출 804 · 생각 끔 · 분모 전체)으로 재서 **개발 기출이 가장 높은 것의 기반 짝을 주 모델로**(D2-0584 ⑧ 방식 — 사람이 `base_model.primary` 를 적음) ② 이 2×2 네 갈래는 **주 모델로만** 돈다 ③ 다른 크기는 필요하면 나중에 같은 구성으로 되풀이(새 갈래 키 없이 — 주 모델 자리만 바꿔 같은 단계를 다시 펼침).
- **선택지 — 4B 로도 네 갈래를 함께(사람 사전 파일럿과 같은 크기 · 직접 비교)**: ~~보고만 하고 사람 확인 대기(D2-0594 — 열린 결정 Q2-224)~~ → 〔판 4〕 사람 결정 D2-0597(Q2-224 (가)): **지금은 넣지 않음** — 주 모델 시범 결과를 보고 필요하면 그때. 아래 어림은 기록. 어림 ㉠(cpt.md §15.11a 〔D2-0593〕 표의 처리량 · 파일럿 자료 약 8.0억 토큰 · 4B 는 장당 메모리가 작아 A100 ×8 을 나눠 다른 학습과 동시에 돌 수 있음): 사전학습 4.4벌 → **A100 ×8 약 1.2일 · H200 ×2 약 1.5일**, 지시학습 8벌은 1억 토큰당 약 0.8시간(A100 ×8) · 약 1.0시간(H200 ×2) × 지시학습 크기(S0 가 셈), 개발 평가 갈래·시드 8 + B0. 주 모델이 4B 로 뽑히면 이 선택지는 본 시범과 같아져 없어진다.
- **비교 행**: B0(기본 + 지시학습 — 사전학습 효과의 기준) · A0(공식 지시 모델 — 넘어야 할 기준). LoRA 지시학습 갈래 (2)(4) 의 사전학습 효과를 B0 와 견주면 지시학습 방식이 섞이므로 〔판 4 — 사람 결정 D2-0597, Q2-220 (가)〕 **B0 를 지시학습 방식별로 둘**(B0 전체 · B0 LoRA — 둘 다 **짧은** 지시학습 한 벌 × 시드 둘: 2×2 와 같은 자료 양 — 감사 TC7, sft.md §7).
- **학습 비용의 짜임**: 사전학습은 **두 벌**(전체 · LoRA) × 시드 둘 — (1)(4) 가 전체 CPT 산출을, (2)(3) 이 LoRA CPT 산출을 함께 쓴다. 지시학습은 네 벌 × 시드 둘(지시학습 시드는 그 CPT 시드와 짝). 바닥 탐침·학습 곡선 지점·병합 진단(§6.1a)은 **(1) 의 첫 시드**(전체 CPT)에서 — 옛 「B1 첫 시드」 자리(설계 범위 — 파일럿에 되새김 약 23% 갈래가 없어짐).
- **출발 설정**(사전 파일럿 실제 실행 최고 R16-4): 사전학습 LoRA r 256 · alpha 512 · 정점 학습률 1e-4 · 1바퀴 · 일정 꼴은 (1) 과 같은 `wsd`(바닥 = 고른 `cpt.decay_floor`) — `cpt.lora_arm` · 지시학습 LoRA r 256 · alpha 512 · 학습률 2e-5 · 2바퀴 — `sft.lora_arm`. **걸음 크기**: 사전 파일럿 「배치 16」을 사전학습은 걸음 토큰으로(16 × 사전 파일럿 시퀀스 길이 — cpt.md §15.24 ③), 지시학습은 걸음 기록 수로(§7.1b ③) 환산, 학습률은 그대로. 사전 파일럿의 시퀀스 길이·묶음 방식·붙인 층·dropout 은 사람 확인(열린 결정 Q2-218) — 〔판 4〕 D2-0597(Q2-218 (나)): 모름 → 사전학습 걸음 = 다른 갈래와 같은 64 시퀀스(약 52만 토큰) · 지시학습 걸음 = 기록 16 · 주의·MLP 모든 선형 층 · dropout 0(config `cpt.lora_arm`·`sft.lora_arm`).
- **원칙과의 관계**: 전체 매개변수 원칙(D2-0127 ②)의 예외는 LoRA 를 쓰는 학습뿐 — 이 2×2 의 LoRA 사전학습·지시학습과 C 의 지시학습(D2-0590). 본 CPT·연구 갈래 B0·B1 은 전체 매개변수. 옵티마이저 메모리 절감 금지(D2-0167 ②)는 LoRA 학습에서도 그대로(어댑터의 Adam 상태 fp32). 결과로 본 학습 방식을 바꾸는 일은 새 사람 결정(〔판 4〕 사람 결정 D2-0597 — Q2-219 (가): 방법 비교 보고로만, 확실히 나으면 그때 사람이 결정).
- **판독**: 같은 개발 평가(개발 기출 804 생성 채점 · 망각 감시)로 2×2 표 + B0·A0 행. 갈래 차이가 두 시드의 흩어짐과 최소 검출 차이 안이면 「차이 없음」으로 적는다(사전 파일럿은 같은 설정 반복의 흩어짐이 1.3~1.7%p ㉡ 박제 문서 「조율자 관찰」).
- **되새김 비율과의 관계**(〔판 5〕 아래 Q2-222 규칙은 D2-0603 ① 로 구체화 — 기본 0 · 5%p 넘을 때만 0.05·0.10, §7.1): 파일럿에 되새김 약 23% 갈래가 없어져 §7.2 5(대리 탐침이 고른 되새김 비율을 주 모델 파일럿에서 확인)가 되새김 0 일 때만 성립한다 — 본 CPT 의 되새김 비율을 어떻게 정할지는 〔판 4〕 사람 결정 D2-0597(Q2-222 (가)): 대리 탐침 순위로 정하되, 시범 (1)(되새김 0)의 망각이 허용 폭(5%p) 안이고 도메인 이득이 대리 순위와 같은 방향이면 0 을 주 모델 크기에서 확인된 값으로 봄(대리가 0 이 아닌 값을 고르면 그 값 + 「주 모델 크기 확인 없음」). 학습 곡선(출발 = (1) 첫 시드)도 이 규칙으로 「본 레시피 곡선인가」를 읽음(감사 TC11 — sft.md §7).
- **대리 탐침**: D2-0590 의 「시범」을 주 모델 크기 파일럿으로 읽어 대리 탐침(1.7B)에는 LoRA 갈래를 두지 않는다(대리는 혼합 순위용 — D2-0029; 해석 — 사람 확인 권장). D2-0588 의 대리 「시드 둘」도 LoRA 갈래 구성과 함께 대체된 것으로 읽음.
- **비용**: §8.

### 7.1b 지시학습 LoRA 경로(〔판 3〕 사람 결정 D2-0590 — sft 도구 계약이 생길 때까지 이 절이 정본, S0 가 옮김)

> 〔S0 끝 — 2026-11-21〕 도구 계약 **`docs/tools/sft.md` §6.2** 로 옮겼다(겹치면 그 문서가 이김). 3 의 「묶었으면 걸음 토큰으로」는 판 1 에서 두지 않고 걸음 = 기록 수로 정의 — 〔판 4〕 D2-0597(Q2-218 ① (나)) 로 걸음 = 기록 16 확정. 7 의 「같은 모듈에서 쓰는지는 그 회차가 정함」은 〔판 4〕 조율자 선택으로 **공용 `packages/pmodel-train` 한 곳**(sft.md §17 · cpt.md §15.24 ④).

> 쓰는 곳: 2×2 의 (2)(4)(값 `sft.lora_arm`) · C 갈래의 가벼운 지시학습(값 `sft.instruct_start.training_method: lora`·`adapter`). 사전학습 쪽 경로(`docs/tools/cpt.md` §15.24)와 같은 규칙을 쓰고, 다른 점만 적는다.

1. **파라미터**: `training_method`(`full` | `lora`) · `lora{r, alpha, targets, dropout}`(꼴·검사·기본값 null 의 정체 보존 = cpt.md §15.24 ②) · 학습률 · 바퀴 · `grad_accum`. `training_method = lora` ⇔ `lora` 가 있음(아니면 `param_invalid`).
2. **학습 경로**: 동결 선형마다 ΔW = (alpha ÷ r) · B · A, A = 시드 kaiming 균등 · **B = 0**(첫 걸음 전 모델 = 출발 모델 그대로) · 학습 대상 = A·B 만 · 계산 bf16, 어댑터 주 가중치·기울기·Adam fp32(D2-0167 ② 그대로) · 손실 = 응답 토큰만(지시학습 손실 규칙 그대로 — 사용자 턴·틀 토큰은 손실 밖) · 채팅 틀·생각 끄는 법·끝 토큰은 전체 지시학습과 같음(§5·§6.2).
3. **걸음 크기**: 사전 파일럿 「배치 16」= 걸음당 기록 16. 우리도 걸음당 **기록 16** 을 장 수의 배수로 맞춤(⌈16 ÷ G⌉ × G — A100 ×8 은 16, H200 ×2 는 16). 사전 파일럿이 기록을 이어 붙여(packing) 묶었으면 걸음 토큰으로 맞춤(cpt.md §15.24 ③ 과 같은 식) — 어느 쪽인지·최대 길이는 사람 확인(Q2-218 ①). 학습률은 그대로.
4. **저장·내보내기**: 재개 상태 = 어댑터 + 어댑터 옵티마이저 + 난수 + 데이터 위치(출발 가중치는 입력 content_id 로 대조). 산출 체크포인트 = **병합한 전체 가중치**(fp32 로 W + 배율 · B · A → bf16) + `adapter/` + `checkpoint.json.training` — eval·rl·verdict 가 읽는 꼴 그대로. C 갈래의 강화학습 출발 = 이 병합 가중치(강화학습 도구 계약 RL0 이 LoRA 를 이을지는 그 회차 — 지금은 병합 가중치에서 출발로 읽음).
5. **점검**: 첫 걸음 손실 = 출발 모델 손실(B = 0) · 병합 동일성(어댑터 모델과 병합 가중치 모델의 같은 묶음 손실 상대 2e-3 안 — cpt.md §15.24 ⑦ ⑨ 와 같은 점검) · 메모리 식 = cpt.md §15.24 ⑧ 의 LoRA 식(로짓·활성값은 지시학습 길이로).
6. **멈춤 기준과의 관계**: C 의 지시학습 멈춤 기준(§4.1 — 일반 능력 2%p)·지점 평가는 방식과 무관하게 그대로(지점 = 병합 가중치).
7. **구현 회차 S-lora**: sft 도구 계약 S0 와 함께(지금 sft 도구 없음) — 위 1~6 · 시험(B = 0 첫 손실 · 어댑터만 기울기 · 병합 배율 빠진 사본을 점검이 잡음 · 끊고 이음 = 끊지 않음). cpt C-lora 와 감싼 선형 코드를 같은 모듈에서 쓰는지는 그 회차가 정함(공용 코드는 엔진 공유 규칙대로).

### 7.2 선택 규칙 `sel-1` 초안(분석 계획 고정 문서에 들어갈 꼴 — 고정·서명은 verdict 재정의 회차)

후보(되새김 비율 점 · 학습률 점 · C 의 학습률 점)를 고를 때:

1. **주 지표 = 도메인 이득** Δ_dom = 개발 기출 804 정확도(CPT 지점·탐침은 층 A 보기 우도, 지시학습 뒤는 생성 채점) − 기준점(그 갈래의 출발). 
2. **제약 = 망각** — 망각 감시 객관식 벤치 평균 하락 ≤ `experiments.selection.forgetting_max_pp`(**5%p** — D2-0584 ⑦, Q2-213 닫힘). 제약을 넘는 후보는 고르지 않음. 모두 넘으면 하락이 가장 작은 후보와 도메인 이득이 가장 큰 후보를 함께 사람에게 보이고 사람이 고름(기계가 고르지 않음).
3. 제약 안 후보 가운데 **Δ_dom 최대**. 최대와 차가 그 비교의 최소 검출 차이(개발 기출 804 — 짝 비교 구간 반폭) 안인 후보가 여럿이면 → 망각이 작은 쪽 → 토큰·시간이 적은 쪽.
4. ~~되새김 0 도 다른 점과 같은 후보다(따로 우대·배제하지 않음).~~ 〔판 5 — D2-0603 ①〕 **되새김 비율은 이 규칙으로 고르지 않는다** — 기본 0, 시범 일반 하락이 5%p 를 넘을 때만 0.05·0.10 가운데 덜 떨어지는 쪽(§7.1 확정 규칙). 대리 탐침은 그 판단의 재료(순위·방향)로만 쓴다. 학습률 점·C 의 학습률 점은 이 규칙 그대로. 〔판 3〕 2×2 의 LoRA 갈래(§7.1a)는 **이 규칙의 후보가 아니다** — 학습 방식 비교 보고로만 싣고, 본 학습 방식을 바꿀지는 사람(Q2-219 — 결정 전 기본 읽기).
5. 대리 탐침 결과로 고른 값은 주 모델 파일럿에서 Δ_dom 방향이 같은지 확인(다르면 파일럿 값이 이김 — 사람 확인).

- 학습 중 경보(cpt 2%p·개발 기출 연속 두 지점)는 **멈추고 보는 선**이고 이 제약은 **고르는 선**이다 — 값이 달라도 된다(Q2-213 의 추천 까닭).
- 「현저한 도메인 이득」의 숫자는 §7.3 성공 기준(최종 묶음)이고, 이 규칙은 그 전 단계의 고르기다.

### 7.2a 배포 후보 고르기 — B1 대 C(〔판 2〕 사람 결정 D2-0584 ② · `sel-1` 갱신)

D2-0584 ②: 기본 출발 갈래 **B1(기본 + CPT + 지시학습)도 배포 후보** — 사람 사전 실험이 B1 꼴로 공식 지시 모델을 넘었다(Qwen3-4B, 상대 약 15% ㉡ D2-0582·D2-0583). B1 과 C 가운데 **나은 쪽**을 배포 후보로 고른다. `sel-1` 에 아래 단계를 더한다(분석 계획 고정 문서에 이 꼴로 적음 — 고정·서명은 VD):

6. **후보** = B1(본 CPT + 같은 지시학습 S) · C(공식 지시 + S_C + 강화학습). 병합 진단 행(§6.1a)·B0·되새김 0 갈래는 후보가 아님.
7. **고르는 지표 = 개발 기출 804 의 생성 채점 정확도**(`render-7` · 생각 끔 · 분모 전체). **최종 기출(봉인 1,414)로 고르지 않는다** — 고르는 묶음과 성공을 재는 묶음을 나눠, 고른 뒤 최종 기출을 한 번 열어 §7.3 성공 기준과 대조(고른 쪽만이 아니라 두 후보 모두 표에 싣되 성공 기준 문장은 고른 쪽에 대해서만).
8. **제약** = 망각 감시 큰 벤치(생성 채점 평균)가 A0 보다 `experiments.selection.forgetting_max_pp`(5%p — D2-0584 ⑦) **넘게** 낮은 후보는 고르지 않음. 기준이 두 후보 모두 A0 인 까닭: B1 의 출발(기본 모델)은 생성 채점으로 잴 수 없고(§1.3), 배포 모델은 공식 지시 모델의 일반 능력을 크게 잃지 않아야 하므로(〔판 3〕 사람 결정 D2-0588 ① — Q2-215 ② (가) 확정, config `experiments.selection.deploy_forgetting_reference: instruct_reference`).
9. **고르기**: 제약 안에서 개발 기출이 높은 쪽. 차가 개발 기출 804 짝 비교의 최소 검출 차이(eval.md §21.5 — 문항 짝 bootstrap 반폭) 안이면 → 망각이 작은 쪽 → 그래도 같으면 C(공식 사후학습의 안전·지시 따르기 행동을 출발에서 물려받음). 둘 다 제약을 넘으면 기계가 고르지 않고 두 후보 수치를 사람에게.
10. **강화학습 차이**: C 는 강화학습 뒤, B1 은 결정 문구(「기본+CPT+SFT」)대로 강화학습 없이 견주면 「출발의 차」가 아니라 「강화학습을 했나」가 섞인다 — B1 에도 같은 강화학습을 한 뒤 견줄지는 **열린 결정 Q2-215**(추천: B1 에도 같은 과제·같은 예산의 강화학습을 한 뒤 견줌 — 연구 흐름 `cpt_sft_rl` 이 이미 있음). 결정 전 이 문서의 기본 읽기는 결정 문구 그대로(B1 = 강화학습 없음). 〔판 3 — 사람 결정 D2-0588 ① · Q2-215 ① (가) 닫힘〕 **B1 에도 C 와 같은 과제·같은 예산의 강화학습을 한 뒤 견준다**(config `experiments.selection.deploy_b1_rl: true` — 연구 흐름 `cpt_sft_rl`). 그래서 6 의 후보 B1 = 「본 CPT + S + 강화학습」이고 위 「결정 전 기본 읽기」는 대체. 비용 = 강화학습 한 벌(rl 계약 회차 RL0 가 셈). 연구 갈래의 결론 문장(B1 − B0)은 강화학습 전 지점으로 그대로.

### 7.3 성공 기준 · 사람 사전 실험 기준선(〔판 2〕 D2-0584 ⑤ — Q2-211 닫힘 · 사전 실험 정정 D2-0582·D2-0583)

- **성공 기준**(분석 계획 고정 문서에 학습 결과를 보기 전 적음 — config `experiments.success_criterion`): **배포 후보(§7.2a 로 고른 B1 또는 C)의 공식 지시 모델(A0) 대비 주 결과 기출(1,414 — 생성 채점·생각 끔·분모 전체) 정답률 차가 +10%p 이상(점 추정)이고 그 차의 95% 구간 하한 > 0** 이면 「성공」, 아니면 「미달」을 그대로 적는다(D2-0420 — 판정이 아니라 미리 정한 기준과의 대조 보고). 값: `compare_to: instruct_reference` · `min_gain_pp: 10`. 구간 = 문항 짝 묶음 bootstrap(eval.md §21.5 의 층 그대로).
- **A0 비교의 지위**: 배포 후보 갈래는 A0 대비가 주 결과(D2-0584 ⑤ 가 Q2-211 ① (가)를 받음). 연구 갈래의 결론 문장(사전학습 효과 = B1 − B0)에는 D2-0205·D2-0207 ⑦ 「A0 비교는 참고로만」이 그대로다.
- **사람 사전 실험**(정정 — D2-0582·D2-0583): **Qwen3-4B 기본 + 도메인 CPT(민간 데이터 없음) + SFT 가 공식 Qwen3-4B 지시 모델(학습 없음)보다 경찰 기출 약 1,800 문항에서 상대 약 15% 높았음**(예: 0.60 → 0.69 — 약 +9%p), 전처리 허술, **가중치 없음**. 같은 하네스로 잴 수 없으므로 표의 행이 아니라 **보고 표 아래 참고 기준선 각주**(사람이 적은 조건 그대로 — 모델 크기·비교 상대·문항 수·상대 %). 판 1 의 「기본 Qwen3-8B … 15% 향상」 문구는 이 정정으로 대체된다.
- 성공 기준 +10%p 와 사전 실험의 관계(D2-0583 ㉡): 공식 Qwen3-8B 지시 모델의 기출 정확도를 약 0.65 로 보면 +10%p 는 상대 약 +15% — 사전 실험을 「넘어야」 한다는 뜻의 최소선이다. 기출 1,414 의 최소 검출 차이(약 3.3~4.1%p ㉡ eval.md §21.5)의 두 배 반 남짓이라 우연과도 갈린다.

---

## 8. 일정 영향 — 장비 후보 둘(D2-0580)로 다시 셈(정본 계산 `docs/tools/cpt.md` §15.11a — 어림 ㉠, 가정 MFU 35%·필요 토큰 약 32.1억 ㉡ D2-0578)

> 〔판 7 — D2-0635·D2-0636〕 4B 를 이 서버(A100 80GB PCIe ×2)에서 끝까지 하는 일정 어림은 `docs/design/qwen3-4b-current-server.md` §4 가 정본(아래 표는 서버 이전 뒤 장비 후보 둘의 기록).

D2-0580 으로 D2-0570 일정표(A100 ×2 — 12-04 장비 기한 · 본 CPT 12-24~01-08)는 **대체**된다. 장비가 확정·반입되는 날짜를 아직 모르므로 아래는 「반입 뒤 며칠」로 적는다.

| 무엇 | A100 80GB ×8 | H200 ×2 | (옛 A100 ×2 — 비교) | 비고 |
|---|---|---|---|---|
| 대리 탐침(1.7B) 9회 + 되새김 0 한 점 | 약 0.9~1.1일 | 약 1.1~1.3일 | 약 3.3~4.1일 | 장마다 run 을 나눠 동시에(어림) |
| 학습률 탐침 3점(8B, 각 5,000만 토큰) | 약 2.3시간 | 약 3.0시간 | 약 9.4시간 | |
| 파일럿 CPT(B1 첫 시드 + 바닥 셋 + 둘째 시드 = 2.4벌, 한 벌 약 8.0억) | 약 1.3일 | 약 1.7일 | 약 5.3일 | |
| **+ 「되새김 0」 파일럿 갈래(1벌)** | **+약 0.55일** | **+약 0.7일** | +약 2.2일 | 이번 결정으로 더해짐 |
| 〔판 3 — D2-0590·D2-0592〕 **시범 2×2 의 사전학습**: 전체 CPT(바닥 탐침 포함 2.4벌) + LoRA CPT 시드 둘(2벌) = 4.4벌 — 옛 계획(B1 2.4벌 + 되새김 0 한 벌 = 3.4벌)보다 1벌 더 | **약 2.4일(+약 0.55일)** | **약 3.0일(+약 0.7일)** | 약 9.7일(+약 2.2일) | LoRA 는 전체 학습과 같은 시간으로 어림(보수 쪽 — cpt.md §15.24 ⑧). 위 두 줄(파일럿 2.4벌 · 되새김 0 한 벌)을 대체 |
| 〔판 3〕 LoRA 사전학습 출발 전 점검(파일럿 자료 1/50) | 약 15분 | 약 20분 | 약 1시간 | 전체 학습 점검과 따로(대조 칸에 학습 방식 — cpt.md §15.24 ⑦) |
| 〔판 3 — D2-0594 선택지 · Q2-224〕 4B 로도 네 갈래(〔판 4〕 지금은 넣지 않음 — D2-0597) | 사전학습 약 1.2일 + 지시학습 8벌 | 약 1.5일 + 지시학습 8벌 | — | 주 모델 시범과 장을 나눠 동시에 돌리면 달력 시간은 덜 늘어남. 주 모델이 4B 면 해당 없음. 위 2×2 줄의 시간(8B 기준)은 주 모델이 14B 면 A100 ×8 약 4.4일(cpt.md §15.11a) |
| 〔판 3〕 시범 지시학습: 네 갈래 × 시드 둘 = 8벌(+ 〔판 4〕 짧은 B0 전체·LoRA × 시드 둘 — D2-0597 Q2-220) + 개발 평가 | 지시학습 크기 미정 | 〃 | — | 짧은 지시학습 한 벌의 시간은 sft 계약 S0 가 셈(`docs/plan/compute-budget.md` §3). LoRA 지시학습은 전체보다 메모리·시간이 작음 · 〔S0〕 어림 `docs/tools/sft.md` §18(가정 — 혼합 100만 기록 × 800 토큰): 8B A100 ×8 에서 15벌 남짓 — 몫 10% 약 1.6일 · 5% 약 0.8일(크기 = 〔판 4〕 10% · 2바퀴 — D2-0597 Q2-227), 본 지시학습 한 벌 약 1.1일, C 탐침 셋 2시간 안쪽 |
| 〔판 3〕 대리 탐침 | 변화 없음 | 변화 없음 | — | 대리에는 LoRA 갈래를 두지 않음(§7.1a — 해석) |
| 본 CPT(32.1억 — 8B) | 약 2.2일 | 약 2.8일 | 약 8.8일 | ~~12B(Gemma)면 × 약 1.45~~ 〔판 4〕 후보는 Qwen3 셋(같은 토크나이저 — 토큰 수 그대로): 4B 약 1.1 / 1.4일 · 14B 약 4.0일 / H200 ×2 불가(측정만 — D2-0597 Q2-223) — cpt.md §15.11a |
| 응답 재작성(〔판 2〕 대상 1,119,538 기록 ㉠ — 017 제외, 프리필 포함 어림 respgen.md §12) | 약 2~4시간 | 약 5~8시간 | 약 9~13시간 | 017 포함(Q2-216)이면 × 약 1.32 · 실제는 시범 measure |
| 〔판 3〕 응답 재작성 — 017 포함(D2-0588 ② · 대상 1,478,753 기록 ㉠) | 약 3~5시간 | 약 7~11시간 | 약 12~17시간 | 위 줄 × 약 1.32(respgen.md §16.7) |
| 〔판 2〕 병합 진단(§6.1a — 병합 넷 CPU + 생성 채점 넷) | 병합 분 단위 · 채점 수 시간 | 〃 | — | 파일럿 B1 첫 시드 뒤 — GPU 줄에 채점만 |
| 공식 지시 모델 후보 생성 채점(§1.5 — ~~〔판 3〕 지시 둘(Qwen3.5 뺌) + 30B 급 하나~~ 〔판 4〕 지시 셋(Qwen3-4B·8B·14B — D2-0593·D2-0597 판 고정) + 30B 급 하나) | 수 시간 | 수 시간 | — | 모델 고르기 전(D2-0594) |
| C 갈래 — 학습률 탐침 3 × 수만 행 1바퀴 + 멈춤 지점 평가 | 각 1시간 안쪽(어림) + 〔판 4〕 지점 생성 채점 셋씩(sft.md §18) | 〃 | — | CPT 와 무관 — GPU 빈 틈에 · 〔판 4〕 단계 21(조각 사슬 — sft.md §8.1) |

- **결론**: GPU 줄은 3~4배 짧아져 장비 반입 뒤 **약 1주 안쪽**에 본 CPT 까지 닿는다(대리 탐침 약 1일 → 본 blend 승인 → 출발 점검 → 학습률 탐침 반나절 → 파일럿 약 2일 → 보고 → 본 CPT 약 2~3일). 「되새김 0」 파일럿 갈래의 비용도 반나절~하루 미만이라 일정 부담이 작다. **임계 경로는 GPU 가 아니라 구현 회차와 사람 확인**: eval V1·V2(생성 채점·관문) · E-fp·E-fp+ · cpt C2~C5(+개발 기출 경보) · 응답 재작성 R0~R2 · mix MX-rw · 모델 고르기(Q2-214 — 지시 모델 후보 생성 채점 뒤). 조율자가 장비 반입 날짜를 알면 장부 행으로 일정을 다시 적는다(D2-0570 의 12-04 기한·날짜는 대체 — 이 회차는 장부를 쓰지 않음).
- 〔판 3 — D2-0590·D2-0592〕 **2×2 로 GPU 줄은 사전학습 약 반나절 + 지시학습 네 벌(옛 두 벌 남짓) 만큼 길어진다**(+ B1 강화학습 한 벌 — D2-0588 ①, 강화학습 몫은 RL0 가 셈): 장비 반입 뒤 본 CPT 까지 **약 1주 남짓**(대리 약 1일 → 본 blend 승인 → 출발 점검 → 학습률 탐침 반나절 → 파일럿 사전학습 약 2.4~3.0일 + 지시학습·평가 → 보고 → 본 CPT 약 2~3일). LoRA 사전학습은 메모리가 작아(장당 약 25GB — cpt.md §15.24 ⑧) A100 ×8 을 4장씩 나눠 두 시드를 동시에 돌리면 그 몫이 약 절반으로 준다(걸음 시퀀스 수가 4 의 배수일 때 — 배선 회차가 고름). 임계 경로는 여전히 구현 회차(+ C-lora · S0·S-lora · R1b · T-vf)와 사람 확인.
- 장비가 바뀌어도 학습은 같은 학습이다(걸음당 토큰·순서가 장 수와 무관 — cpt.md §13.2·§15.11a) — 확정 장비에서 출발 전 점검만 다시.

## 9. 구현 회차 · 영향받는 도구(조율자가 구현자에게 통지 — 순서는 조율자·사람)

| 회차 | 담당 | 내용 | 선행 |
|---|---|---|---|
| **V1**(eval) | tool-builder eval · test-engineer | `render-7`(채팅 틀 생성 + `ans-inst-1`) · `extract-2` · 분모 = 전체 문항 · 생각 끔 주 / 켬 보조 표 분리 · 출력 상한(eval.md §27.2) | 지금 eval 구현 회차 뒤 |
| **V2**(eval) | 〃 | 명령 `validity`(관문 (a)~(d)) · 공개 점수 재현 보고 · 새 타입 `baseline_validity` | V1 |
| **E-fp+**(eval) | 〃 | `forgetting_probe` 에 개발 기출 804 부분(`part = domain_watch`)·기준 점수(eval.md §27.5) | E-fp(cpt.md §15.17) |
| **C5+**(cpt) | tool-builder cpt · test-engineer | 개발 기출 경보 판정·멈춤·인정(cpt.md §15.8a) · 내보내기 끝 토큰 검사(§15.8b) | C5 · E-fp+ |
| **R0~R2**(respgen — 새 도구, D2-0584 ④) | contract-designer(R0 — **끝: `docs/tools/respgen.md`**) → tool-builder · test-engineer(R1 — 약 2 실작업일, 가짜 엔진으로 모델 없이 시작 가능) → 배선·시범·전체(R2) | `rewrite` · 새 타입 `sft_rewritten_jsonl`·`respgen_report` · `containers/infer-vllm` · 시범 → 전체 | R1: trainset 승인 산출(있음 ㉠) · R2: A0 반입(`model_import`) · 모델 고르기(D2-0584 ⑧ — eval V1 뒤 지시 모델 후보 생성 채점 → 사람) · Q2-216(017 단계만) |
| **C-mg**(cpt — 〔판 2〕 D2-0584 ①) | contract-designer(문안 — 이 문서 §6.1a) → tool-builder cpt · test-engineer(약 1 실작업일) | 새 명령 `chatvec`(CPU) · 새 타입 `chatvec_report` · `checkpoint.json` `init.mode = merged` · `checkpoint.eos_preserved`(기준 = 지시판)·`checkpoint.tokenizer_copied`·`cpt.chatvec_recompute` · 레시피 넷 + eval 생성 채점 넷 | C3·C5+ · eval V1 · 파일럿 B1 첫 시드 승인(실행) |
| **MX-rw**(mix) | contract-designer → tool-builder mix | mix sft 가 재작성 산출을 받음 · C 의 S_C 갈래(분량 상한) · 「되새김 0」 대리 점·파일럿 표집 배선(`experiments.arm_params`) | R2 · 지금 진행 중인 mix 회차 뒤 |
| **C-lora**(cpt — 〔판 3〕 D2-0587 ③) | tool-builder cpt · test-engineer(약 1.5 실작업일) | `training_method = lora` 구현 · 파라미터 `lora` · 어댑터만 학습·저장·재개 · 병합 내보내기·병합 평균 · 출발 점검 ⑨(병합 동일성)·LoRA 메모리 식 · 계약 cpt.md §15.24 · 〔판 4〕 LoRA 모듈은 공용 `packages/pmodel-train` 에(S3 보다 먼저면 여기서 짓고 sft 가 사본) | C3·C4(끝) · ~~Q2-218 ②~~ 〔판 4〕 D2-0597 로 닫힘(all_linear·dropout 0) |
| **R1b**(respgen — 〔판 3〕 D2-0588 ③) | tool-builder respgen · test-engineer(약 0.5 실작업일) | 정답 확인 규칙 `gold-items-1`(못 읽는 항목이 하나라도 있으면 빼고 셈) · `pmodel-verify` 새 모듈 · 017 기록 건조 셈 — respgen.md §16.7 | R1(끝) |
| **T-vf**(trainset — 〔판 3〕 D2-0588 ③) | tool-builder trainset · test-engineer(약 1 실작업일) | 검증기 `set-f1-2`·`issue-2`(같은 새 모듈) · 묶음 vf-4 · 강화학습 과제 검증기 이름 바꿈 · `[compat]` 로 끝난 run 유지 — trainset.md §20 | R1b 와 같은 함수 · 강화학습 과제 묶음 확정(RL0) 전 |
| **S-lora**(sft — 〔판 3〕 D2-0590 · 〔S0〕 sft.md §19 의 S3) | contract-designer(S0 안 — §7.1b 를 옮김, **끝: `docs/tools/sft.md` §6.2**) → tool-builder sft · test-engineer | LoRA 지시학습 경로(§7.1b 1~7) — 2×2 의 (2)(4) · C 의 지시학습 | S0 |
| 파일럿 배선(〔판 3〕) | contract-designer(문안) → 조율자 | 시범 2×2 단계(사전학습 두 벌 × 시드 둘 · 지시학습 네 벌 × 시드 둘 — §7.1a · 〔판 4〕 + 짧은 B0 전체·LoRA × 시드 둘) · `primary_size_arms` 고침(파일럿에 되새김 약 23% B1 없음) · LoRA 일정 덩이 자리와 배선 시험 | C-lora · S-lora · (Q2-218·220·222 는 D2-0597 로 닫힘) |
| **M-in**(〔판 4 — 감사 TC10〕 4B·14B 반입 배선) | contract-designer(문안) → 조율자(test-engineer 시험 동반) | 기존 `qwen3-8b-base` 반입 run 꼴 그대로: `base_model.candidates` 에 `qwen3-14b-base` 를 더해 `fetch_models`·`model_import`·`model_gate`(·`token_census` 등 그 목록을 펼치는 단계) run 을 세움 — `qwen3-4b-base` 는 이미 목록 안(판 고정으로 막힘이 풀림) · 지시 셋은 `baseline.matrix` 안이라 반입·기준점 run 이 이미 있음(판 고정으로 막힘이 풀림). 목록을 넓힐 때 그 목록을 통째 읽는 run 이 있으면 낡으므로 회차가 먼저 `pmodel status --json` 전후 대조로 확인(낡으면 새 키로 따로 펼치는 안) · cf1 선언 집합 갱신 | D2-0597(판 고정 — 끝) · 실행은 `base_model.fetch_enabled` 를 사람이 켤 때(캐시에 온전히 있으면 받지 않고 sha256 만) · 지시 셋 측정(D2-0594 — 모델 고르기) 전 |
| **S0**(sft 계약) | contract-designer(**끝: `docs/tools/sft.md`** — 구현 회차 S1~S4 · 배선 S5 · 〔판 4〕 판 2 문안 S0b — 감사 TC1~TC16·D2-0597) | sft 도구 계약 문서 — §4 멈춤·파일럿·분포 격차 기록·§6.2 끝 토큰·빈 생각 구간·두 갈래 학습 설정(병합 갈래는 보류 — D2-0581, §6.1 조건 문구만 옮김) · 〔판 4〕 C 의 조각 사슬(`train-part`·`sft_state`) · 다턴 대조 자리표 차분 | — |
| **RL0**(rl 계약) | contract-designer | 생각 끔 주 채점 보고(`rl.report_thinking`) · C 의 출발 | S0 |
| **VD**(verdict 재정의) | contract-designer → tool-builder verdict | 주 표 셋 비교·성공 기준(〔판 2〕 A0 대비 +10%p·95% 하한 > 0)·선택 규칙 `sel-1`(6~10 배포 후보 고르기 포함)·해석 규칙·병합 진단 행·원 출력 20개(verdict.md §13) · 분석 계획 고정 문서 틀(§13.5 초안) | D2-0584 ⑤⑦(닫힘) · Q2-215 |
| 실행(사람·조율자) | — | `fetch_models`(공식 지시 모델 — 캐시에 있으면 받지 않음)·`model_import`·기준점(A0 생성 채점 — 〔판 4〕 지시 셋 4B·8B·14B 판 고정 끝, D2-0597) · 장비 확정 뒤 `compute.*` 셋 적기(cpt.md §15.11a — 후보 관문 다시) · 측정 뒤 `primary`·`deploy_start`(사람) | `base_model.fetch_enabled` 를 사람이 켤 때 · 장비 확정(D2-0580) |

**영향받는 도구 목록**: eval(V1·V2·E-fp+ — 〔판 2〕 생성 엔진 이미지 `containers/infer-vllm` 을 respgen 과 함께 씀) · cpt(C5+ · 〔판 2〕 C-mg `chatvec`) · mix(MX-rw — 대리 탐침 점·재작성 산출 받기·S_C) · 새 도구 respgen(〔판 2〕 R0 계약 끝 — R1·R2) · sft(미작성 — S0) · rl(미작성 — RL0) · verdict(VD) · ckpt(코드 변경 없음 — 짝 표는 등록부 밖이라 ckpt 파라미터 꼴 그대로; `qwen3-8b-instruct` 반입만 실행) · trainset(코드 변경 없음 — 답 꼴 지시 문구가 정본이 됨: 글을 바꾸면 eval·respgen 사본 대조가 거부). 〔판 3〕 + cpt(C-lora) · respgen(R1b · 017 단계 배선) · trainset(T-vf — 검증기 새 판, 기존 산출은 `[compat]`) · `pmodel-verify`(새 모듈 — 기존 모듈 불변) · verdict(VD — LoRA 갈래 행·B1 강화학습 뒤 비교) · rl(RL0 — B1 강화학습 한 벌·vf-4 전제). 〔판 4〕 + sft(S1 — 다턴 대조 자리표 차분 · S4 — `train-part`·`sft_state`·생성 채점 판정 · 파일럿 대조 열쇠 시드 뺌) · eval(코드 변경 없음 — C 의 지점 `point` 를 `model_native` 로 생성 채점, V1 뒤) · cpt(C-lora — LoRA 모듈은 `pmodel-train` · 다음 cpt 회차 — D2-0595 처분(b) `cpt.domain_watch` 판정 칸을 logs 로) · ckpt(코드 변경 없음 — 4B·14B 판 고정으로 반입 run 막힘이 풀림 · M-in 에서 14B 기반 반입 run) · verdict(VD — 배포 후보 B1 쪽 = `cpt_then_sft_rl` · 학습 곡선 「되새김 0 조건」 표시 · 조기 신호 측정 불일치 표시) · rl(RL0 — 갈래 이름 `cpt_then_sft_rl`).

---

## 10. 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트가 요구하는 측정값의 생산자 | 이 회차는 gates.toml 을 고치지 않음 — 새 관문(하네스 관문·경보·병합 관문)은 모두 **도구 안 판정 + measure**(eval `eval.validity`, cpt `cpt.domain_watch`, sft 판정)로 두고, gates.toml 줄은 그 measure 를 내는 구현 회차에 함께(생산자 없는 게이트를 먼저 넣으면 지금 단계가 막힘) |
| ② consumes 요구 ⊆ 생산자 checks | respgen `records` 입력 셋은 기존 타입(`sft_jsonl`·`case_sft_jsonl`·`synthetic_sft_jsonl`) — 요구 추가 없음. 새 타입 `sft_rewritten_jsonl` 은 `sft_jsonl` 의 requires 를 상속하고 respgen 이 그 checks 를 냄(위 postcheck) — mix sft 가 is_a 로 받음(FL-04) |
| ③ 단계 그래프가 types 로 이어지나 | trainset/casegen/sftgen → respgen(`sft_rewritten_jsonl`) → mix sft(`mixed_training_jsonl`) → sft(미작성) → eval(`render-7`) · model_import(`checkpoint_hf` — A0) → respgen `model`·sft(C 의 init)·eval · eval `forgetting_probe`(개발 기출 부분 더함) → cpt `probe` |
| 짝 표 ↔ 짝을 읽는 셋 | `baseline.same_size_instruct`·respgen `pairs`·C 의 출발 — 모두 `base_model.instruct_pairs` 한 곳(등록부 `instruct_pair` 칸은 읽지 않음 — 코드 grep ㉠: ckpt·생성 도구의 파라미터 꼴에 칸만 있고 읽는 코드 없음) |
| 〔판 2〕 ① frozen 게이트 | gates.toml 그대로 — 병합 진단 관문·배포 후보 고르기·성공 기준은 모두 보고 쪽(verdict) 대조라 게이트 줄 없음(생산자 없는 게이트를 먼저 넣지 않음) |
| 〔판 2〕 ② consumes ⊆ checks | respgen: 받는 `sft_jsonl` 의 checks 는 trainset 이 냄 · 내는 `sft_rewritten_jsonl` 은 `sft_jsonl` requires 상속 + 자기 checks(respgen.md §9) — **mix 는 지금 역할 타입 정확 일치 대조라 MX-rw 전에는 받지 못함**(받는다고 적지 않음) · chatvec: 받는 `checkpoint_hf`·`checkpoint_series` 는 cpt·ckpt 가 냄, 내는 `checkpoint_hf` 는 eval 이 받는 기존 타입(`checkpoint.tokenizer_line_matches` 요구 — 지시판 토크나이저를 복사하고 그 line 을 적으므로 성립) |
| 〔판 2〕 ③ 단계 그래프 | trainset `*-sft` → respgen(`sft_rewritten_jsonl`) → mix sft(MX-rw) → sft · cpt `pretrain`/`stable`(파일럿 B1) + ckpt `model_import`(기반·지시판) → cpt `chatvec`(`checkpoint_hf`) → eval 생성 채점 → verdict 보고 |
| 기존 단계 낡음 | 바꾼 값 = 새 키 + `qwen3-8b-instruct` 항목(그 run 은 「모델 미정」으로 막혀 끝난 산출 없음) — `pmodel status --json` 전후 대조는 커밋 메시지·보고에 |
| 〔판 4〕 폐포 | ① 게이트 그대로(멈춤 기준은 sft 도구 안 판정 + measure `sft.alarm_check`) ② sft 새 입력 `alarm_results`·`alarm_reference`(eval_results — eval V1 의 생성 채점 칸) · `alarm_model`(checkpoint_native — sft `train-part` 가 `segment_key` 를 냄) · `resume`(sft_state — sft 가 냄) ③ sft `train-part` → eval evaluate(render-7) → sft 다음 조각 · 등록부 4B·14B 판 고정 = 「모델 미정」 막힘 run 만 풀림(끝난 run 0 — status 전후 대조는 커밋 메시지) · `experiments.arms.cpt_then_sft_rl` = 흐름 `cpt_sft_rl` 의 갈래 이름(읽는 run 없음) |

---

## 11. 사람이 정할 것 → `docs/decisions/open.md`(〔판 2〕 Q2-209~214 는 D2-0584 로 모두 추천대로 닫힘 · 새로 Q2-215·216 · 〔판 3〕 Q2-215·216·217 은 D2-0588 로 닫힘 · 새로 Q2-218~224 · 〔S0 — sft 도구 계약〕 새로 Q2-225~227 · 〔판 4〕 Q2-218~227 은 D2-0597 로 모두 닫힘 — Q2-225 만 추천과 다르게 「생성 채점 정식 · probe 보조」)

| 번호 | 물음 | 추천 |
|---|---|---|
| ~~Q2-209~~ 닫힘(D2-0584) | 기본 출발 갈래(B0·B1)의 지시학습 응답을 누가 다시 쓰나 | (가) 짝 공식 지시 모델이 한 번 다시 쓴 자료를 B0·B1·C 가 함께 |
| ~~Q2-210~~ 닫힘(D2-0584) | 응답 재작성을 어느 도구가 맡나 | (가) 새 도구 `respgen`(로컬 GPU — 판 고정 모델) |
| ~~Q2-211~~ 닫힘(D2-0584) | 과제 성공 기준(비교 상대·크기)과 사람 사전 실험(+15%)의 자리 | A0 대비 · 주 결과 기출 생성 채점 · +10%p 이상 & 95% 하한 > 0 · 사전 실험은 가중치가 있으면 같은 채점으로 참고 행, 없으면 각주 |
| ~~Q2-212~~ 닫힘(D2-0584) | 배포 후보 갈래의 지시학습 분량 상한(「수만 행 이하」의 숫자) | 30,000 |
| ~~Q2-213~~ 닫힘(D2-0584) | 선택 규칙의 망각 허용 폭 | 5%p |
| ~~Q2-214~~ 닫힘(D2-0584) | 두 갈래의 모델(장비 제약 없이 — D2-0580)과 30B 급의 자리 | 학습 가능한 지시 모델 후보(Qwen3-8B·Qwen3.5-9B·Gemma-4-12B)를 같은 생성 채점으로 재서 개발 기출 최고를 배포 갈래 출발, 그 기반 짝을 연구 갈래 주 모델로 · 30B 급은 참고 상한 행(학습 안 함) · 측정 전 잠정 Qwen3-8B |
| ~~Q2-215~~ 닫힘(D2-0588 ①) | 배포 후보 고르기(B1 대 C)의 세부 — ① B1 에도 같은 강화학습 ② 망각 기준 | ① B1 에도 같은 과제·같은 예산의 강화학습 뒤 견줌 ② 두 후보 모두 A0 기준 — §7.2a |
| ~~Q2-216~~ 닫힘(D2-0588 ②) | 017 뉴스 MRC 의 응답도 다시 쓸지 | 다시 씀 — respgen.md §16.7 |
| ~~Q2-217~~ 닫힘(D2-0588 ③) | 항목 목록 정답에 채점기가 못 읽는 항목이 있으면 재작성에서 뺄지 | 빼고 셈 — respgen.md §6 1b · 강화학습 보상 쪽 trainset.md §20 |
| ~~Q2-218~~ 닫힘(D2-0597 — (나): 주의·MLP 모든 선형 · dropout 0 · 걸음 기본값) | 사람 사전 파일럿 설정의 사실 확인 — ① 사전학습·지시학습의 시퀀스 길이와 기록을 이어 붙였는지(「배치 16」 환산) ② LoRA 를 붙인 층·dropout ③ (참고) 두 번째 표가 추세 외삽표인지 | ① 알려 주시는 값으로 걸음 크기를 맞춤, 모르면 사전학습은 다른 갈래와 같은 걸음·지시학습은 걸음당 기록 16 ② 모르면 주의·MLP 모든 선형 층 · dropout 0 — cpt.md §15.24 ③ · §7.1b ③ |
| ~~Q2-219~~ 닫힘(D2-0597 — 추천대로) | 2×2 에서 LoRA 가 낫게 나오면 본 학습 방식을 바꿀 수 있게 둘지 | 방법 비교 보고로만 — 확실히 나으면 그때 사람이 정함(sel-1 후보에 넣지 않음) — §7.2 4 |
| ~~Q2-220~~ 닫힘(D2-0597 — 둘) | 비교 행 B0(기본 + 지시학습)를 지시학습 방식별로 둘 둘지 | 둘(B0 전체 · B0 LoRA) — LoRA 지시학습 갈래의 사전학습 효과를 같은 지시학습 방식끼리 셈, 비용은 짧은 지시학습 한 벌 × 시드 — §7.1a |
| ~~Q2-221~~ 닫힘(D2-0597 — 1e-5·2e-5·5e-5) | C 갈래가 LoRA 지시학습으로 고정됐으니 학습률 탐침 점을 어떻게 둘지 | [1e-5, 2e-5, 5e-5](사전 파일럿 지시학습 2e-5 를 가운데로 — 지금 세 점은 전체 학습 전제) — §1.1 |
| ~~Q2-222~~ 닫힘(D2-0597 — 추천대로) | 파일럿에 되새김 약 23% 갈래가 없으니 본 CPT 의 되새김 비율을 어떻게 정할지 | 대리 탐침의 sel-1 순위로 정하되, 파일럿 (1)(되새김 0)의 망각이 허용 폭(5%p) 안이고 도메인 이득이 대리 순위와 같은 방향이면 되새김 0 을 주 모델 크기에서 확인된 값으로 봄 — §7.1a · §7.2 5 · 〔판 5〕 D2-0603 ① 로 구체화: 기본 0, 시범 일반 하락 5%p 안이면 0, 넘으면 0.05·0.10 중 덜 떨어지는 쪽 — §7.1 |
| ~~Q2-223~~ 닫힘(D2-0597 — H200 ×2 면 14B 는 측정만) | 14B 는 H200 ×2 에서 전체 학습이 들어가지 않음 — 그 장비로 정해지면 14B 의 자리 | 측정만 하는 후보로(학습은 4B·8B 가운데서) — 장비가 A100 ×8 이면 세 크기 모두 학습 후보 — §1.5 |
| ~~Q2-224~~ 닫힘(D2-0597 — 지금 넣지 않음) | 주 모델 시범과 함께 4B 로도 네 갈래를 돌릴지(사람 사전 파일럿과 같은 크기) | 지금은 넣지 않음 — 주 모델 시범 결과를 보고 필요하면(D2-0594 「다른 크기는 필요하면 나중에」와 같은 길) · 비용 A100 ×8 사전학습 약 1.2일 + 지시학습 8벌 — §7.1a |
| ~~Q2-225~~ 닫힘(D2-0597 — **추천과 다름: 생성 채점이 정식**, probe 는 조기 신호) | C 갈래 멈춤 기준 「일반 능력 2%p」를 무엇으로 잴까 | ~~학습 안 망각 문항(채팅 틀 보기 우도)으로 판정 + 끝난 모델 생성 채점과 나란히 보고~~ → 지점 조각 + eval 생성 채점 + 다음 조각 시작 전 판정(sft.md §8.1) |
| ~~Q2-226~~ 닫힘(D2-0597 — 추천대로) | 연구 갈래·시범의 전체 지시학습 학습률·걸음·일정 | 2e-5 · 걸음당 기록 16 · 예열 3% 뒤 선형 감쇠 — R16-4 지시학습과 같게 |
| ~~Q2-227~~ 닫힘(D2-0597 — 추천대로) | 시범 「짧은 지시학습」 크기 | 같은 혼합의 10% · 2바퀴 |

---

## 12. v1 에서 가져온 것 · 버린 것(D2-0054 — 분석 문서 경유, v1 코드는 구현 회차가 직접 읽음)

- 가져옴: 층 B 하네스(채팅 틀 + 생성 + 답 줄 추출 — 공식 지시 모델 MMLU-Pro 0.755 로 제작사 카드와 1.7%p 안 ㉡ 분석 §0.1 (가)) 의 짜임 · 출력 상한 2048(512 에서 공식 지시 모델 17.8% 잘림 ㉡) · 재구성판의 방향(분량 줄이기·객관식 형식 — 분석 §8).
- 버림: 기반·지시 모델을 다른 하네스로 잰 비교표 · 추출 실패를 분모에서 뺀 정확도 · 지시 모델의 채팅 틀 없는 보기 우도 · 생각 켬 주 채점 · 시험 관문 없는 병합 갈래(지금은 병합 갈래 자체를 보류 — D2-0581) · 혼란도만으로 「CPT 성공」 판단 · 멈춤 기준 없는 30시간 지시학습 · 짧은 답만의 지시학습 응답(평균 약 85 토큰 ㉠ 분석 §3.3 S2).

## 13. 설계 범위 안의 결정(장부에 「설계 범위 안의 결정」으로 — 조율자 기록)

① 짝 표 `base_model.instruct_pairs`(등록부 칸 대신 — 기존 run 열쇠 보존) ② C 의 「가벼운 도메인 학습」 = 가벼운 지시학습, 짧은 CPT 는 기본에서 뺌 ③ 응답 꼴 대상 = 검증기 있는 객관식·단답 과제(분석 §9 [2] 의 변수 정의), sftgen 판 1 대상 없음 ④ 통과한 답 줄을 정답의 정규 꼴로 바꿔 적음 · 근거 인용 검사는 보고만 ⑤ 답 꼴 지시 한 글(trainset RL 사용자 턴이 정본) ⑥ 재작성 배치 크기를 실행 열쇠에 ⑦ 「뚜렷이 낮음」 = 기반 대비 짝 차 95% 구간 상한 < 0(cpt.md §15.8a) ⑧ 지시학습 경보에 `ci_excludes_zero`(cpt 경보와 같은 짜임) ⑨ 하네스 관문 실패 시 기준점 행만 빼고 학습한 행은 경보 표시 ⑩ 공개 점수 재현은 보고만·표시 문턱 계약 상수 ⑪ 체크포인트 끝 토큰 검사 ⑫ 「도메인 이득」 해석 규칙과 BPB 재료 근접 중복 0 ⑬ 「되새김 0」 파일럿 갈래 시드 하나 ⑭ 선택 규칙 `sel-1` 의 꼴(값 Q2-213 만 사람) ⑮ 배포 후보 갈래 출발 모델 자리 `base_model.deploy_start`(null = 주 모델의 짝) ⑯ 장비 후보 값은 config 주석에만(확정 전 데이터 아님 — cpt.md §14.5 안 B 그대로) ⑰ 메모리 식의 ③ 은 융합 손실 켬이면 조각 길이로(C2 가 상수 고정). 〔판 2〕 ⑱ 병합 진단 = cpt 새 명령 `chatvec`(ckpt 는 봉인 단계 3 도구라 고치지 않음) · 「감쇠 끝」 = `final`(k 평균 `merged` 아님) · 「이른 지점」 = 0.5B 에 가장 가까운 `stable` 지점 · 텐서 범위 = 텍스트 몸통 전부(어휘·모양 같을 때만) · 지시판 설정 파일 바이트 복사 · 끝 토큰 기준 = 지시판 · 병합 전 층별 크기·코사인 기록만(문턱 없음) · 원 출력 20개는 공개 망각 감시 벤치에서만 · 병합 행은 고르기 대상 아님 ⑲ 배포 후보 고르기 = 개발 기출 생성 채점(최종 기출로 고르지 않음) · 망각 기준 A0(사람 확인 Q2-215) · 동률 순서 망각 → C ⑳ respgen: 원천당 run · 입력 trainset 만(sftgen 통과 사본 안 만듦, casegen 판 2) · 답 꼴 지시 사본 대조를 계약 시험으로 · `extract-1` 되돌림 없음 · `task.evidence_span = null` · 재작성은 혼합 전에 대상 전부(총 건수 미정·혼합 뒤 실패가 몫을 깸) · 실행 이미지를 eval V1 과 공유 · 분포 격차는 고정 표본 2,000. 〔판 3〕 ⑲ 시범 2×2 의 학습 자료 = 네 갈래 공통 되새김 0 blend(같은 시드면 같은 시퀀스 순서) ⑳ 걸음 환산 = 사전학습은 걸음 토큰·지시학습은 걸음 기록 수 맞춤, 학습률 그대로, 장 수 배수로 올림 ㉑ LoRA 산출 = 병합한 전체 가중치(하류 타입 불변) + 어댑터 부록 ㉒ 병합 평균은 병합 가중치끼리 ㉓ LoRA 사전학습 바닥 = (1) 첫 시드 바닥 탐침으로 고른 값(다시 재지 않음) ㉔ 바닥 탐침·학습 곡선·병합 진단 자리 = (1) 첫 시드(옛 B1 첫 시드) ㉕ CPT 산출 하나를 지시학습 두 갈래가 함께 씀 ㉖ 대리 탐침에는 LoRA 없음(「시범」 = 파일럿으로 읽음 — 확인 권장) ㉗ C 의 강화학습 출발 = LoRA 지시학습의 병합 가중치 ㉘ 집합 정답 규칙의 대상에 115 쟁점의 참조조문 부분 포함 ㉙ 「빠지는 몫이 큼」 문턱 숫자 두지 않음
