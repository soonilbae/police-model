---
name: project-generation-engine-audit
description: 생성 엔진·생성 도구 계약 감사 — GE1~GE97(엔진 판 1~4.2) · sftgen 판 1 GE98~127 · 판 1.1 GE128~143(GE128 sheet 명령 엔진 자리 없음), 다음 GE144
metadata:
  type: project
---
## 판 1 (2026-11-14, df7a2fc, D2-0470·0471) — GE1~GE27
막음 GE1 검사 이름 바꿈 · GE2 replay 없음 · GE3 결함률 잴 자리. 고쳐야 함 GE4~GE15. 권고 GE16~GE27.

## 판 2 재감사 (2026-11-14, 4a3a233, D2-0472) — GE28~GE49
판정: GE1·4·5·6·8·10·12·13·14·15 해결, GE2·7·9·11 대부분, GE3 부분. 다르게 판단 둘(GE4 다양성 검사 쪽, GE11 (나) SFT 범위 유지) 타당.
- 막음 GE28: 설계 §E9.2 단계 1 에 계약 시험 6건(D2-0472 「첫 일」) 없음, 통과 기준 ④ 「기준선 대비 새 실패 0」이 시험 함수 단위라 이미 실패 중인 postcheck 범위 시험에 replay.sent_zero 가 더해져도 안 보임.
- 단계 1 고쳐야 함: GE29 postcheck 이름 범위(toolspec COMMON_POSTCHECK_SCOPE="artifact" 하나) · GE30 replay 의 EndpointInfo 출처·건너뛸 끝점 precheck·spine 이 키 env 를 넘김(network 는 명령 단위) · GE31 단계 1 _vendor/pmodel_gen 사본 시험 공백 · GE36 §E7.5 판 올림 규칙 vs 단계 1 계약 판 1 유지 · GE37 env PMODEL_<도구>_ENGINE 덮어쓰기(rephrase cli.py:117) · GE39 짝 산출 미지정(조각 e73261bd7a58·문항 a8d7992581b5), replay 산출 승인 대기 오염.
- 단계 2·3: GE32 select float 하나 vs 순위 칸 넷(units.py:1041) · GE33 개발 묶음 이질(audit8 감사자 하나·C1 탈락, audit6 key 없음, audit10·12 통과분만) · GE34 ROLE_LIMITS judge=1 vs D2-0468 ④ 두 모델 동시, 판정만 다시 하는 실행 길 없음 · GE35 생성 칸 비교에 결함률 기준 적용 불가 · GE38 c2_retry(요청) vs diversity_mode(검사) 기준 불일치 · GE40 끝점 0번 probe 줄(unit_id null)이 생성 끝점에도 감 · GE41 Q-E13 「기존 gen_audit 타입」 types.toml 에 없음.
- 권고 GE42~GE49(GN-10 대체 표시, ㉠ 오기 둘, Q2 미등록·status, 조사 실험 휘발, smoke 630>600, 닫힘 지문 모듈 단위, RELEASES 개발 중 판 올림, 두 단계 묶음 시험).
확인한 사실 ㉠: 지금 checker_version = 기준(rephrase c7ccb544c615+4b5598b7, qagen b1794ae73439 — envs/gen-agent 로 계산), skill 14/14·26/26·프롬프트 5/5 지문 같음, 기준 뒤 두 도구 src 커밋 없음, 끝점 0번 줄 장부마다 6, gen_failed 0, call_key 중복 0, rephrase n_candidates 3.
**How to apply:** 재감사는 GE 번호로 오면 바뀐 축만. 계약 시험은 `.venv/bin/python -m pytest packages/pmodel-testing/tests/test_contract_tools.py -q -p no:cacheprovider`.

## 판 4 감사 (2026-11-14, b3d3cce §E2.3·§E9.10, D2-0477·0478) — GE50~GE71
도중 D2-0478(생성 Qwen·판정 gpt-oss 고정, second/both 갈래 삭제, Q-E14 닫힘, Q-E15~17 추천대로) 도착 → 항목 5 는 「삭제된 갈래」, 반영 자리 목록 GE50.
- 막음(회차 1 전): GE50 D2-0478 미반영 자리 · GE51 consumes role 중복(judge_compare `arms` = compare `arms`, `reuse` 한 역할 두 타입 — toolspec.py:210 role 중복 규칙).
- 고쳐야 함: GE52 postcheck 이름 범위(rejudge.current_matches_base·judge_compare.recompute; scope.py 는 사본이라 회차 1 에서 못 고침) · GE53 문답 참거짓 audit15 통과 10/80 은 시트 글 sha ≠ 시도 text_sha256(㉠) → item_id 병합 깨짐 · GE54 개발 묶음 전용 행 재구성 칸 부족(qagen 자리·축, audit4/5 style 없음, audit4 조각 집합 k926570bd 가 chunks 입력에 없음) · GE55 탭 완전성(장부 judge 호출 전부 소비 검사 없음)·기준 재생은 replay 전용 엔진·기준 파라미터는 기준 manifest 에서 · GE56 판정 통과율이 판정 단위(366, 다르게쓰기 120 단위가 두 번 판정 ㉠) — 채택률·결함률 분모·부트스트랩 묶음 · GE57 채택 규칙 ③ 이 결함 개선 갈래(aligned)를 고를 길 없음 · GE58 회차 3 current 전체 실행이 파일럿 없이 원격 · GE59 config arms.judge_model 이 cross_judge.pairs 와 중복·spine 끝점은 paired_models 로만 감 · GE60 network_stages(config.yaml:65) 추가 계획 없음 · GE61 갈래별 단계의 파라미터 자리 · GE62 Q-E18 문서 vs D2-0477 어긋남 · GE63 audit_import run_key 가 work/ 파일 내용 모름.
- 권고 GE64~GE71(Q-E17 근거 수치 비짝 구간, 망침 고르기 순서 문구, audit.dir_readable 이름 꼴 vs audit4/6, judge_rerun 출처 등급, aligned 변형 폴더 지문 규칙 pack.py:425, judge_compare 기준 갈래 검증, D2-0478 ① 생성 모델 고정 vs Q2-155·config gen_models, audit14 표본 설계 가중).
㉠ 확인: 일치 결함 수치 전부 재현(D2-0468·0477·표), 라벨 행 260/260, 판정 입력 366/467·호출 883/825, Wilson 12/80 = 8.8~24.4, rephrase_pilot·qagen_pilot status 낡음(코드 판 변경).

## 판 4.1 재감사 (2026-11-14, d296aff, D2-0477~0479) — GE72~GE83
판정: GE51·52·56·58·62·63·64·65·67·68·71 해소, GE50 잔재(GE77), GE53·54 출처 칸 없음(GE75), GE55·59·61 끝점 전제 틀림(GE74), GE66 audit5 빠짐(GE80), GE69 회차 1 로 미룸(GE82), GE70 시작 조건과 충돌(GE76), GE57 Q-E20 열림.
- 회차 1 막음: GE72 새 타입 record 문안에 spine 금지 어휘 verdict·verdict_raw·judgement·tokens_per_judgment(임시 사본에 붙여 static._types_toml_hits ㉠ 5건) · GE73 tool.toml [parameters]·새 consumes 역할은 도구 src Params 와 같아야(test_parameters_match_params_model·equal_generated_table) — 「tool.toml 추가만」이면 끝 조건 「실패 0」 불가.
- 고쳐야 함: GE74 spine 은 params.model(each_model)이 있어야 끝점·짝 끝점 env 를 넘김(runner.py:221~231) — rejudge 초안에 each_model 없음 · GE75 단위 장부 시도 줄 = attempt·c1·c1_failed·(c2)·call_keys·cleanup·text_sha256·unit_key 뿐(judge_input_sha256·attempt_key·문체·대상 없음 ㉠) · GE76 §E9.2 시작 조건 ⑥ 「낡음 0」 vs ⑦ 다시 안 돌림, status 낡음 2 ㉠ · GE77 §E9.2:961 「∧ 비용 감소」 전 갈래 · GE78 rejudge 의 chunks 권리 action 미정 → action_for None → recipe.py:450 목적 검사 건너뜀.
- 권고 GE79 탭 cell 에 qagen roundtrip(525 ㉠) · GE80 audit5 섞인 폴더는 key.task 로 가름 · GE81 _audit_forbidden 명령 무관 · GE82 gen_pilot_compare solar 참조·Q2-155/161 open.md 열림·Q-E20 미등록 · GE83 새 산출 parents 미기재.
㉠ 계약 시험 기준선 149 통과, 역할 겹침 0, GE52 범위 주장 맞음, 230·516·617·2.41·1.77·층 분포 재현. 다음 GE84.

## 판정 비교 회차 1(계약, 685ac88, D2-0481·0483) 감사 (2026-11-15 KST) — GE84~GE97
통과 ㉠: 세 타입 문안 설계와 tomllib 비교 전부 같음(judge_compare summary 만 types 쪽 추가), 금지 어휘 0, 판 고정 v26 e948c598febc·v30 3ca83ba5252c·통과분 v21/23/25·v23/25/27/29 맞음, 기준 장부 limit null(표본 아님), params_from_config 16경로 전부 해석, resolver @v<N> 는 _versions 만 봄(낡음 무관), cell judge/probe·judge/roundtrip/probe 883·825·525, 같은 키 한 파일.
- 고쳐야 함: GE84 생성 칸 비교 — compare precheck 가 같은 모델 갈래 거부·SETUP_KEYS 에 harness(compare.py:29·126) · GE85 rejudge 가 행 source_text 를 끝점에 보내면 chunks 권리 검사 밖, chunk_absent 정할 곳 없음 · GE86 소비자 경계 재검사(inputs.boundary_recheck) 목록에 없음 · GE87 설계 :1280·:1473 Q-E20 null/열림 vs D2-0483 · GE88 회차 2 표에 config 실키·Q-E19(spine 에 pmodel.toml→파라미터 길 없음) 없음.
- 권고: GE89 gen_pilot_compare 막힘 안내가 rephrase_pilot 재실행·diffs 영원히 빔 · GE90 통과분 vN ↔ 단위 장부 vN+1 · GE91 chunks 등 @approved 떠 있음 · GE92 recompute 「산출만으로」 범위 · GE93 current 「보낸 호출 0」 한정 · GE94 judge_compare audits 선택 · GE95 읽는 곳 없는 키 둘 · GE96 「단계 3」 두 뜻 · GE97 status·옛 주석·gen_models 세 곳.


## sftgen 계약 판 1 문안(8619a5a, D2-0485·0487) 감사 (2026-11-15) — GE98~GE127
- 막음: GE98 엔진 공백 ⓑ 우회가 probe(run_pack_probes 가 _make_ctx 빈 상태, packflow.py:1126)·rejudge(rejudge.py:452~473 마지막 단계만 복원)에서 깨짐 → {question} 없으면 _slots_for pack_invalid(:399). gc-8 에서 outcome.extra["steps"] 복원 추천(사본은 판별 RELEASES 규칙이라 qagen·rephrase gc-7 유지 가능) · GE99 types 문안 금지 어휘 ㉠ verdict·statute·법령·행정규칙(sftgen.md:157·158).
- 고쳐야 함: GE100 판정 단일 호출 vs D2-0486 ②(문답 한 번 호출 10.8% vs 5.1%) · GE101 ⓓ 거짓 — GenTool.after_run(gencli.py:152·732, qagen dedup_pass) 있음, §16 ③ 추천 이유 틀린 전제, sg.dedup 은 C1 불가→after_run · GE102 D2-0487 반영 자리 · GE103 멈출 기준 키 중복(synth.generation.quality_target.defect_max_pct 에 sftgen 넣을 것) · GE104 점검표 꼴별 항목 거름 엔진에 없음(ⓔ) · GE105 단위 장부 두 층·units.covers_input · GE106 near-index 는 밴드만→정확 Jaccard 불가, MinHash 사본 자리 · GE107 police_ministries 파라미터 없음·행정규칙 필드(소관부처명 vs 담당부서기관명) · GE108 법령 이름은 metadata.src · GE109 GenParamsBase 상속 칸 · GE110 blocking 게이트=자동 승격 · GE111 ㉠ 조각 수 낡은 판 다섯 · GE112 v1 sft_response 235,305 는 manifest(파일 244,066) · GE113 opt/confirm 미사용 · GE114 감사 시트 명령 없음 · GE115 이웃 조각 비교 · GE116 D2-0129 ② 대체 표시 · GE117 허용 원천 정본 둘.
- 권고 GE118~GE127(틀린 지식 빈틈 6, 보정 망침 SFT 줄, smoke 합 570/600, 타입 검사 앞머리 sg., 이름 겹침, min_chars 재사용, @approved, 장부·open.md Q2-121 ⑥, situation_fits 둘로, 문서 안 값 복제).
㉠ 계약 시험 124 통과(기준선), v1 synthetic_instruction 수치 대부분 재현(질문 고유 81,324/137,046 은 instruction 칸 포함 시), 맥락 지시어 38.4% 재현 안 됨. 다음 GE128.

## sftgen 계약 판 1.1(25ec021) 재감사 (2026-11-15) — GE128~GE143
판정: GE99 해결(㉠ 금지 어휘 0·types.toml 합쳐도 0) · GE98 엔진 쪽 E1/E2/E4 맞음(기준 장부 경로는 snapshot_ctx 가 이미 steps 보존, E2 는 감사 행 전용 경로만) 단 GE129 남음 · GE106 부분(GE130·131) · GE107 필드 맞음(GE137) · GE109 대부분(GE135) · GE114 역할 이름 맞음.
- 막음: GE128 `sheet` 명령이 엔진 명령 틀에 자리 없음 — gencli.main 고정 dict(:992~1006), precheck 모르는 명령은 compare 분기 `assert p.arms`(:913) → 엔진 변경 E5(도구 명령 훅) 필요.
- 고쳐야 함: GE129 sg.context 가 probe 칸에도 {question}(_judge_call cell="probe", qagen 선례 probe 에 {}) · GE130 B4 규칙이 pbench final_gen(틀 뗀 변형·밴드≥3·길이 비≥0.5, gen.py:113~143)과 다름 ㉠ 조각 문장 2,785개 밴드≥1 26 vs ≥3+길이 2 · GE131 색인 해시 정본 = pbench near.py(5-그램 crc32)+mhash, prep 은 SHINGLE_N=20 이라 prep 대조 시험 불성립 · GE132 `params_invalid` → `param_invalid` · GE133 §15.1: each_model 산출 이름 `.qwen3-5-122b-a10b` 접미 · sheet_frames 키 §12.1 없음(없으면 레시피 로드 실패) · 첫 보기 limit → 표본 산출 → 시트 input_is_sample · 「승인 뒤 시트」 순서 모순 · GE134 audit_sheet `sheet.fields` 구현 0·sheet postcheck 목록 없음 · GE135 purpose 기본 sft·num_workers 누락·받지 않는 칸 장치·min_chars doc.
- 권고 GE136(jis 에 steps 없음·망침 몸통에 원 응답 없음 시험) · GE137 소관 거름 chunk 는 통째 일치(효과 같음 ㉠ 429/1,166·509/721) · GE138 줄 번호·gc-8 병합됨 · GE139 smoke 570+30=600=상한 · GE140 첫 보기는 opt 에서만·first_look_units 이름 · GE141 봉인 입력 셋 같은 실행 precheck · GE142 status.md sftgen 0 · GE143 min_chars null → param_invalid.
㉠ 계약 시험 124 통과, 조각 수·B1 78/390·파일럿 opt158/confirm148·v1 244,066 재현. 다음 GE144.
