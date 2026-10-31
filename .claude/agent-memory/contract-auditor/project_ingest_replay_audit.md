---
name: ingest-replay-audit
description: 2026-10-29 일반 분야 원천 수집 감사 — 판 9·10 RP1~RP13, 판 11 RP14~RP24, 판 12 RP25~RP33, 2026-10-30 판 13·14·15·pbench 3 문안(가·나) RP34~RP45, 다음 RP46
metadata:
  type: project
---

2026-10-29 감사(ingest 회차 1·2 — 판 9·10, D2-0249~0253, Q2-130). 재감사가 번호로 오면 이 목록을 본다.

- RP1 판 10 「구현 전/지금은 주석」 잔재: ingest.md:43·1855·1857·1880, tool.toml:20, cli_ko.toml:507, config.yaml:184, README:53, sources.toml:1003-1004, recipe.yaml:196(「판 9 새 산출물」)
- RP2 끝 화면 {shape}: ingest.md §15.4·shim cli.sample_shape_text = 친 글자 그대로 vs D2-0253 ④·spine.md:295·cli_ko:508·runner._sample_text = 정규형
- RP3 rebuild-plan.md:630 D2-0253 행 6열(코드 span 안 `|` 미이스케이프)
- RP4 ingest.md:35 목차 §14 앵커 깨짐 + §15 목차 없음
- RP5 spine.md:294 「_sample_opt 고칠 것」·ingest.md:1777 「cli._sample 두 꼴만」 — 코드는 이미 고침
- RP6 architecture.md:807 이 --sample 꼴 정본이라 하면서 files|fraction 만
- RP7 tool.toml:487-490 외삽 메모리 「× 레코드 배율」 vs §12.4·ledger.py = multiplier
- RP8 D2-0250 (나) 전체 실행 사람 「진행」 게이트가 주석뿐(register 단계 sample_only/approval 없음)
- RP9 status.md 에 이 단계 없음 · RP10 판 10 표본 재실행 보고 위치 미기재
- RP11 T19 shim 시험이 정규형 꼴만 · RP12 운영 명령 shim vs pmodel run 둘 · RP13 §15.11 메모 2 닫힘 표시 없음
- 범위 밖: test_spine_has_no_domain_vocabulary 실패(types.toml annex_form — 별표 회차)

판 11 감사(ingest 회차 3, 2026-10-29 같은 날 — D2-0254·0255, Q2-130 닫힘·Q2-131):
- RP14 runner._execute 순서 바꿈(승인 판정이 실행 규약 검사보다 먼저) → ingest 13 run 이 human_input_needed + 다음 명령 `pmodel run register --run X --sample files:1`(규약 없어 실패할 명령)·status 「표본 없음」(shim 표본은 spine attempt 아님). ingest.md:1998 「tool_protocol_missing 먼저」와 모순, spine.md 미기재, T23 음성(test_v11_shim_spine:204)이 새 순서를 굳힘
- RP15 「구현 전/주석」 잔재: ingest.md:1975·1977·1997·2017·2043-2044, tool.toml:20, cli_ko.toml:512, config.yaml:196
- RP16 spine 막힘 메모 낡음: §16.11 「계약과 다르게」·sources.toml:1203·D2-0255 ⑥ 끝 — spine config.py:234 에 language_index 이미 있음
- RP17 spine 끝 화면 순서 register_only→language→sample(core cli._sample_report_lines) vs §16.5·shim; spine.md 에 language_register_only 없음
- RP18 status.md:95 Q2-130 열린 물음 그대로·판 11 행 없음 · RP19 config.yaml:864 「aya 15,222행 SFT」·:149 「Aya·oasst2 만 거름」 낡음
- RP20 open.md:70 Q2-131 「23 포함」 틀림(다섯 합 15,199 + 23 = 15,222) · RP21 fixed_seconds·extrapolated_full 이름이 measure 와 run 상태 파일에서 두 뜻
- RP22 ingest.md 목차 §16 없음 · RP23 oasst2 「영어 보조만」이 config·sources 주석뿐(mix·데이터 계획 없음) · RP24 T30 재검증·판 11 표본 13 보고 자리 없음
- 통과: 잠금 13 run = 여섯 어댑터 원천 13(스크립트), config 키 13 일치, toolspec --check 같음, v11 시험 174 통과, Aya sha256 일치, 언어 합 15,222

판 12 감사(ingest 회차 4 구현 뒤, 2026-10-29 — D2-0256~0259):
- RP25 「구현 전」 잔재: ingest.md:38(목차)·2119(제목)·2121(상태)·2257·2262·2272, §16.3 2012 「구현 대기」, tool.toml:20, cli_ko.toml:513 — §17.13 구현 메모·sources.toml:1209 풂과 모순
- RP26 메모리 외삽 잔재 §16: ingest.md:2014 run_estimate 줄의 peak_rss_mb 식, 2017 「같은 워커 수·메모리 예상」「판 11 코드」, 2020 「기저·증가분·작업 여유」, 2031 「메모리는 기저에 듦」, 2041 「초·MB」, cli_ko:513 「메모리는 한 프로세스 최대」, register.py:1314 주석
- RP27 spine 외삽 알림: spine.md:299·ingest.md:2147 「구현 대기·그 전까지 대조하지 못함: peak_rss_mb」 낡음(config.py:680 구현됨); 축 키 전무 시 한 줄(config.py:682)은 spine.md §5.4 에 없음
- RP28 ingest.md:2146 「peak_rss_mb 가 README 원천별 메모리 표의 출처」 vs README:100(PSS 합·/usr/bin/time, 13원천 행 없음)·README:56
- RP29 status.md 회차 4 행 없음·:96 낡음 · RP30 판 12 구현 해석 8건(§17.13) 장부 행 없음
- RP31 D2-0257 ⑩·D2-0258 (3) 대기 안건이 mix.md·prep.md·open.md 에 없음(§17.11·17.12 에만)
- RP32 input_read_failed 회복 문구(tool.toml:613)·README:64 「status.json 의 failed_chunk」 — 표본은 status.sample.json, 후검사 읽기 오류는 failed_chunk 없음
- RP33 hfdata.py:798 「qachecks 의 독립 사본」 실제는 hfflow.py:451; §17.13 ⑥ 정수 비교 vs 제품 0.5*letters(결과 같음) — 낮음
- 통과: 표식 아홉 4곳·정규식 4사본 바이트 같음·글자 범위 같음·toolspec 같음·v12 시험 125 통과, ㉠ Nemotron 972/11,789/14,670/744·tulu 216,385→9,829/206,556 재계산 일치, prep·mix 계약 불변

판 13(가)·14·15(나)·pbench 3 문안 감사(2026-10-30 — D2-0263~0265, Q2-133·134, 구현 전·시험 안 돌림):
- RP34 Q2-134 ④/§19.7(라) 「예규·학술지 evaluate deny」 추천 = D2-0082 ② 선례(「학습만」을 deny 로 읽으면 meet 최솟값으로 체크포인트 평가·시연 막힘)·rights.py:31 meet 와 충돌 — 최우선
- RP35 Q2-133 ① KoSimpleQA 판 = D2-0169 ③ 로 이미 닫힘(원판 1,000 판정·938 참고) — 다시 물음
- RP36 기출 보존분 PDF 실제 7개 3,606,658 B(26-2 두 개 포함) vs ingest.md:2357·2416·2459·sources.toml:950 「5 · 2,629,415 B」
- RP37 types.toml id_registry enums 지금 바꿈 → test_pbench_unit.py:55 실패(정적); 사본 넷인데(mix typechecks:59 포함) pbench.md §16.5·types 주석은 셋(pbench·derive·prep), §16.1 은 prep·derive·mix
- RP38 (가) sources.toml adapter 지금 bench_items vs (나) 「구현 커밋이」 — 효과 없음(활성 run 0, test_v9_declare 는 HF_KEYS 만); §12.8 ④(ingest.md:1321)는 tool.toml 네 곳 규칙이라 근거 안 됨
- RP39 §19.5 대조 결측: 전체 뒤 적중 처리·보고 자리·멈춤 해제 주체·짧은 줄기의 문서 쪽 방법·raw 만 행 적용·contam_short.py 가 적중 글 50자 출력·contam.py 가 corpus 원본 직접 읽음
- RP40 pbench §16.3 regroup_unit 네 키 중 case_key·context_hash 의 record 처리 없음(KoBBQ 템플릿 context 로 뭉칠 위험), doc_id 키 뜻 바뀜(config:511)
- RP41 id-registry-eval-v0 purpose=wiring(사전 등록 대상 아님) 인데 (나) 대조의 「고정 기준」 · 「경찰 문서 4종」(pbench:366·recipe:773·D2-0263) vs §19 3종+DOAJ 제외
- RP42 §19.6 「17 run 주석 풀기 기존 outputs 이름 그대로」 — 주석 블록 있는 것 9~10, outputs 없는 8(civil·114·mrc151·rag·rlhf·public_complaint·gutenberg·empathy); recipe:204 rlhf 「text 만 안 적음」 낡음
- RP43 §19.4 층화: 민원 glob 1개(층화 효과 없음·열 셋 변형 표본 보장 없음), 119 는 패턴 다섯(txt 포함)
- RP44 권리 비대칭: KCI·DOAJ evaluate poc_only [해석](sources:1458·1475) 은 (라)와 같은 구조인데 안 물음; RLHF 권리 train·evaluate allow 그대로; D2-0265 ①·§19.8 A 가 대기 중 (다)(마)를 이미 넣음
- RP45 잔재: status.md 에 D2-0262~0265·Q2-133·134 없음, config:142·144 「300문항·reserve 300」, config:142 「어댑터 대기(회차 4d)」, D2-0263 「(나) 계약 절(뒤 회차)」, 9.2만 재계산 92,675(고유 90,395), ingest.md:3 「지금 계약 판 7」·pbench.md:1 「계약 판 1」
- 통과: 목차 앵커·표 열 수·§참조, 판 번호 계획(13→14→15·pbench 2→3, 상수 12·2), §18.1 파일·행 수(KCL·KoBBQ·KMMLU·IFEval ㉠), 11모양·17행·21원천 산수, 「과제 안 평가용 RAG」 49 삭제·0 남음, 추가 types 줄 도메인 어휘 0, run_key 에 types.toml 없음, 레시피 _target_·latest·env 0

**Why:** 조율자는 바뀐 축만 다시 부른다. **How to apply:** 재감사 때 위 줄만 grep 으로 다시 확인. [[feedback-persist-finding-ids]]
