---
name: vslice-audit
description: 2026-10-23 세로 한 줄(게시판 27번 회차 1, D2-0177) 일곱 도구 계약 감사 지적 번호 V1~V3 높음·V4~V14 중간·V15~V29 낮음 — 재감사 때 번호 대조용
metadata:
  type: project
---

기준 시각 2026-10-23 07:15 UTC. 대상 docs/design/vertical-slice.md, docs/tools/{pbench,prep,derive,mix,ckpt,cpt,eval}.md(tool.toml 초안은 문서 안), types.toml, config, recipe 주석 블록, D2-0177, Q2-114.

높음
- V1 pbench 초안: consumes·produces 둘 다 role `registry` → spec.load_tool 이 「suite_easy parent registry 가 다른 명령(ids) 역할」 문제를 냄(strict 로드 실패). 이름을 바꿔야 함
- V2 판례 선고일자에 단기 연호 45건(4284xxxx~4293xxxx) — `선고일자 ≥ 2025-07` 규칙이 1950년대 판례를 시점 분리(exclude_doc)로 잡음. ㉠ ≥20250701 1,031건 중 45
- V3 `mix.blocklist_hits` 뜻 충돌: mix §3·MX-02 = 찾아서 뺀 수(1), VL-04·types binidx.exclusions_applied = 넣은 데이터의 적중 0. cpt precheck 가 무엇을 읽는지 미정

중간
- V4 types requires 가 parent role 을 `id_registry`·`text` 로 적음(split.no_registered_units·record.lineage·binidx.exclusions_applied) ↔ 초안 역할 `registry`·`clean`
- V5 eval suite carries_rights=true ↔ D2-0039·설계 §6.2 319행 「eval_suite 는 제어 parent false」(stub-b 선례는 true). D2-0177 에 미기록
- V6 derive [[consumes]].clean 에 action 없음 ↔ A9·derive §2 의 명령별 evaluate/train. 명령별 action·required 는 S 목록에 없음(pbench required=false 우회도)
- V7 표본 사슬이 model_init 에서 끊김: ckpt 에 limit 없음 → --limit 주면 sample_not_supported, 전체 산출물은 @approved 필요 ↔ A10 「승인 없이」·A13 ②·VL-10·A3 「일곱 도구 모두 limit」
- V8 police_ministries(사람 값, Q2-114)가 pbench 도구 기본값 — config 에 없음, Q2-114 「자리」는 holdout.statute_qa_sampling 을 가리킴
- V9 D2-0125 ⑤(문항별 질문 노출·근거 원문 노출 표지 — eval·pbench 계약 안건) 미반영; config holdout.source_doc_policy 는 여전히 「읽는 도구 없음(pbench 미작성)」
- V10 prep inputs.registry_covers_source 둘째 갈래가 목적을 무력화(law 만으로 만든 registry 를 precedent 에 붙여도 통과)
- V11 pbench UNIT_RULES(doc_kind→필드)가 sources.toml id_fields 사본 — 설계 §4 pbench 행은 id_fields 를 씀
- V12 eval_results results.bundle 「scores n = results 줄 수」 ↔ 순환 k 줄/문항; types bundle 꼴이 eval.md 보다 좁음(accuracy_strict·bpb·chance)
- V13 config base_model 주석 「primary null 이면 학습·평가 거부」「kind base|instruct」「revision null → 학습 거부」 ↔ tiny-wiring·tiny cpt
- V14 장부 D2-0177 행 파이프 8개(머리 6) — `pbench ids|holdout`·`derive bench|train`

낮음 V15~V29: pbench 초안 suite_main·blocklist 생략(폐포 기계 대조 불가), S3 의 `pmodel check` 없음(COMMANDS 7), eval §8 조건부 요구는 이미 됨(_check_lineage), mix §8 parents_for 는 runner 가 안 씀, bench_candidates 주석 「placeholder」 잔재·summary --split, ckpt §1 표 `base|instruct` 파이프, prep 「사실표 §0」→§1, A14 ⑩ 누락, vocab 248,077 vs 248,128·「14.1GB」=14,098 MiB, article_eligible ② 조 본문 읽음(메타데이터만 원칙), A2 핀에 huggingface_hub 없음, pbench §3.3 스크립트 자리, 배선 registry 가 「v0」 이름, eval easy model_output 「보기마다」, special_token_ids 키(name vs content).

**How to apply:** 재감사 때 이 번호로 대조. 바뀐 축만 본다.

## 2026-10-23 09:10 구현 대 계약 감사 R1(동결 e6e1ac4c7f894c91) — I1~I11, 다음 I12
겹침 제외 = work/team/vslice/R3-contract-questions.md B1~B25·C1~C3. 보고 파일 work/team/vslice/audit/R1-audit.md(스크립트·하네스 같은 자리).
중간: I1 input_is_sample 문구가 `--sample` 시킴(여섯 도구는 --limit 만) · I2 pilot_missing 이 ckpt 에 `--limit 1` 제안(runner.py:230) · I3 VL-10 spine 시험 공허 통과·VL-06 spine 몫이 plan_stage 안 거침 · I4 config doc_sep_token 추가 + 레시피 켜짐 ↔ 동결 ckpt extra forbid → model_init param_invalid · I5 config 주석 「읽는 도구 없음」 여섯 줄(300·462·471·475·483·919) · I6 ckpt·cpt·eval README 없음(CI structure)·pbench errors.py/meaning.py ruff format
낮음: I7 cpt·eval ledger_closure 없음 · I8 A8 「각 도구 edges.tokenizer_line」 과장 · I9 cpt 가 blocklist_residual measure 만 믿음 · I10 VL-12 비교 도우미가 시험 함수뿐 · I11 pmodel.toml images 주석·train-hf 환경이 lock 과 갈림(zstandard)
통과: 폐포·strict·toolspec·오염 사슬 독립 재계산·봉인·표본·S1·S2·S3.

## 2026-10-23 11:20 재감사 R2(최종 동결 freeze_r3_final.files, D2-0189·0191·0194·0195) — I12~I20, 다음 I21
보고 work/team/vslice/audit/R2-audit.md, 재현 스크립트 work/team/vslice/audit/r2/(drive.py = 실제 pmodel run --limit 사슬 하네스, 시험 하네스 사본 r2/lib).
I1~I10 풀림, I11 사람 대기(zstandard 휠·pmodel.toml images).
중간: I12 시험 손잡이(BREAK env) 산출물이 정체성 밖이라 진짜 실행이 keyindex 훑기로 재사용 → 하류 영구 input_is_test_artifact(prep 재현, mix·cpt·eval 같은 꼴) · I13 D2-0195 ⑥ 「basis.by = 고른 단위·units = 장부 단위」 추인이 동결 구현과 다름(pbench ids by=문서인데 ratio=단위 25/10, 행정규칙 단위 포함)
낮음: I14 외삽 비율 곱 없음(자기 비율 1.0 일 때만 이어받기) · I15 S7 다음 명령 첫 줄 --limit 없음·거슬러 가지 않음·--run 잃음 · I16 precheck-only 에 외삽 초과 알림 · I17 config:919 옛 단계 이름 · I18 S7·train_hf_env.sh 「아직 없음」(§A13·시나리오) · I19 문구 잔여(pbench·derive param_value_not_implemented, spine 승격 거부 --sample) · I20 실제 파일럿 산출은 2회차 코드·eval 가짜 엔진
통과: S1b·S6 거부·precheck.json·메모리 외삽·소거 단서(파일럿 136=136)·여러 줄 칸·doc_sep(파일럿 248044)·개명·오염·봉인·권리·표본 사슬.
