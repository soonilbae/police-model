---
name: p1-close-audit
description: 2026-11-01 P1 마감 전 감사(연구용 보존 목록 pbench 판 4·마감 정리 문서·어휘 시험 예외) 지적 RP63~RP79 — 재감사 때 이 번호로 옴
metadata:
  type: project
---

P1 마감 전 감사(2026-11-01 — 읽기만, 바뀐 축만; 앞 회차 RP57~62 는 [[project_ingest_replay_audit]] 파일 끝):
- RP63 막음: P1 완료 조건 「id_registry v0 승격」(plan:157)이 어느 판인지 안 적힘. 연구용 판 21570010458a 는 전체 실행 승인(D2-0310)만, 산출물 승인 행 없음(ledger jsonl 0건, pmodel status 「결정 대기(승인)」)
- RP64 counted_reserved 「목표와 대조하는 값」(tool.toml qa_units 줄·pbench.md §17.11 ①) vs study.py:594-598 은 묶음 닫기·따라옴 포함 전부. ㉠ 115 목표 1,500/case_reserve 1,501/counted_reserved 2,215, 019 500/500/737, 형사법 500/550/908, 016 1,200/1,202/1,200. 시험 te:1849 가 지금 뜻을 고정
- RP65 cross_source_edges 판 4 경로에서 0 고정(study.py:606 — 「0=재어 보니 0」 규칙 위반), context_hash QA↔QA 미적용인데 keys_not_applied 에 없음(qa_doc_edges.dup_group 0). ㉠ 같은 사건이 둘 이상 원천에 2,557건, 갈라진 사건 16·학습 쪽 기록 16(019 3·115 1·형사법 12). 016 지문 쌍둥이 누출 0(보존 문서 156개의 쌍둥이 모두 보존)
- RP66 holdout.yaml:11 「question_near_dup v0 고정 전 적용」(D2-0099 ②) vs registry regroup_keys 3·§17.11 ④·plan:174 P3 v0.1
- RP67 신뢰성 벤치가 어느 보존 목록에도 없음(권리 학습 허용 → 평가 목록 밖, study run 은 eval_use_sources 안 줌), qa.trustbench_exception 읽는 도구 0
- RP68 pbench [run].approval_param 없음 + pdf2md·hwp2md 도 없음(HEAD 부터) vs spine.md:790·832 「hwp2md·pdf2md 선언」
- RP69 낡은 「구현 고침 대기」: pbench.md:458·549·551, recipe.yaml:926, holdout.yaml:48, recipe 주석 contains/disjoint_from; 고침 회차 구현 메모 없음
- RP70 status.md 낡음: :99 「실행 중」, :96·98, §0 (2026-10-24) 표, §3 KMMLU-Redux·4c·4d, §2-0 목록
- RP71 open.md Q2-137 닫힘 공지(:45 D2-0288)인데 표 행(:78) 이번에 추가
- RP72 spine 상한 상수 7,000 vs architecture:830·spine.md:701·704·705 6,000
- RP73 D2-0306 「추천 셋 모두」 vs 019·형사법 500(추천 1,000)
- RP74 static.py 「사람 결정(D2-0307)」(조율자 결정), 예외가 spine.md 분야 중립 절에 없음
- RP75 count_values_match 가 pbench.md 에 이름 없음, contract_version 주석 「precheck 둘」(실제 넷)
- RP76 manifest 에 어느 postcheck 가 돌았는지 없음(sources_disjoint_from 간접 증거도 없음)
- RP77 결정 근거 스크립트 work/holdout-study/de·de2 git 밖(§5.21 #10 관행과 비대칭)
- RP78 pbench README·사용자시나리오에 study run·승인 안내 없음 · RP79 [compat] 주석 「판 3 이상 두 run」(v0 는 판 2), architecture:767 PAS 잔존
- RP80 최우선: 승인 대조(checks.py approval_problems)는 contract_version 만 봄 — tool.toml full_run_not_approved recovery 「도구 코드가 바뀌면 표본부터 다시」와 모순, §17.12 ⑧ 은 이 약함에 기대 옛 표본 승인으로 새 코드 전체 실행 추천
- 감사 도중(07:55) pbench.md §17.12(원천 사이 사건 간선·counted_primary·precheck 목록, 구현 대기)가 새로 쓰임 → RP64·RP65(사건)·RP75(precheck) 문안 대응됨, context_hash QA↔QA·cross_source_edges 0 고정은 남음. 21570010458a 는 승인 안 함으로 정해짐
- 통과: 역할 이름 = 파라미터 이름 = 레시피 consumes, 사유 10 일치, 단위 합 15,262 ㉠, D2 1~310 결번·중복 0, 링크 0 깨짐, 되먹임 없음, 2026 기출 글 0(420 문항 20자 창 20,425개로 저장소·docs 전체·.claude·work/holdout-study 스캔), 어휘 시험 0건, 새 config 키 다섯 = NEW_KEYS_SINCE_HEAD

**Why:** 조율자는 바뀐 축만 다시 부른다. **How to apply:** 재감사 때 위 줄만 grep 으로 다시 확인. 다음 번호 RP81. [[feedback-persist-finding-ids]]
