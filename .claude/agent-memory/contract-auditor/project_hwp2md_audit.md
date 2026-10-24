---
name: project-hwp2md-audit
description: hwp2md 감사 지적 — 판 1(H1~H20)·D2-0181 판(H21~H37, R1-audit.md)·동결 구현 R2(H38~H54, R2-audit.md)·재동결 r2 R3(H55~H58)·r3+파일럿 R4(H59~H62)·r5 R5(H63~H65, R5-audit.md) — 재감사가 번호로 올 때 본문
metadata:
  type: project
---

## 6회차 R5 — r5(c95defd6…) D2-0201 + 운영 파일럿 b824e5d76b09(2026-10-23, R5-audit.md, r9 XLSX 빈 행·열)
- ① _not_zip info 통과 ② 「병합 범위 안 행·열」=「병합 칸 있는 행·열」 같은 뜻 ③ b824 승인 근거 조건 모두 참(approval_problems 통과, @approved ref, spine 상태 경로). 시험 250 통과
- H63 중: 장부 D2-0201 두 행(사람 결정 pii 등 ↔ hwp2md) — 추천: 사람 행을 새 번호로(hwp2md 소스 바꾸면 파일럿 무효)
- H64 경: 값 범위 밖 값 없는 병합은 격자·뺀 수에서 빠짐(계약 문구 고침) · H65 경: 격자 500만 칸 상한 → conversion_error, 계약에 없음
- 참고: 성평등 HWPX 60.06s 시간 초과 → 61.34s 본문 살림(D2-0193 ①, §12.2 예외)

## 5회차 R4 — r3(f83a9afd…) 재판정 + 파일럿 6de404408abf 대조(2026-10-23, R4-audit.md, r7 산출물 대조·r8 XLSX)
- H55·H56·H57 해소, 시험 228 통과. 파일럿: 장부·외삽·measures 27·표본 판정 참·r7 전수 문제 0
- H59 높: 파일럿이 손 꾸러미(ref @v7/@v8, recipe null)로 돎 → 레시피 @approved 와 params 비교에서 raw/text 다름 → 승인 불가. _registry 없음 → @approved 미해결(사람 pmodel decide 필요). 추천: 산출물 참조는 content_id 로만 비교
- H60 중: timing.max 240 = 3×60+60 안전 상한, XLSX 짓기(B.build)가 _bounded 밖(r8: 1.6KB 성긴 시트 짓기 27.5s)
- H61 중: peak_rss_mb 2814 vs GNU time 5461MB — _rss_mb 가 실행 안 postcheck 전 · H62 낮: 실패 실행이 output/_tmp-* 남김(abort 없음)
- H45 남음: 오라클 body_chars 19/135 불일치

## 4회차 R3 — 재동결 r2(f12c79f7…) + D2-0187(2026-10-23, R3-audit.md, 재현 audit_repro r1~r6·r2b)
- 해소: H38(r1 — 재빌드 뒤 재사용·승인 OK, 대조 키 판·커밋·탐침 상수)·H39·H40·H41(r6 — 디스크 재읽기)·H42·H43·H44·H46·H47·H48·H49·H53·H54·①. 남음: H45(md_docs_oracle 그대로)·H50 by_key 반만·H52 관찰
- H56 높: H39 고침 반작용 — integrity.check 의 RuntimeError(암호 비트)·NotImplementedError, dump-pages JSON(KeyError·JSONDecodeError, convert.py:314), 357행 쪽 없이 다시 짓기의 TableMismatch → 실행 전체 internal_error(r4·r5)
- H57 중: types md_docs page_parts_mixed 추가로 pdf2md toolspec --check 깨짐(MD_ENUMS) · H55 status.json traceback 칸 없음(시험 1 실패) · H58 계약 잔재(§3.1 engine_format, §3.3 anchor 표, 누름틀 셈, §16 초안)

## 3회차 R2 — 동결 구현(지문 7d20bcf9…) ↔ 계약(2026-10-23, 보고서 work/team/hwp2md/R2-audit.md, 재현 audit_repro/r1~r3) — H38~H54
- H38 높: 엔진 다시 빌드(sha 만 다름) → 같은 content_id 라 옛 manifest(옛 engine_versions) 남음(_settle_existing) → 승인 영영 불가·매 실행 전량 재변환. r1 재현. 추천: 정체 = 판·커밋·탐침, 근본 spine 안건 ①(resolved_config 키)
- H39 높: _worker 예외·EngineStuck → 문서 conversion_error worker_exit_1(실행 계속), rc -9 는 무조건 timeout. r2 재현
- H40 높: 표 밖 원천 `<table>`·URL 의 `/DATA/` → 실행 전체 postcheck_failed(전량 뒤). r3 재현. 구현자 ② 판정 (a) 이스케이프
- H41 중: 실행 중 postcheck 는 메모리 레코드만 — layout/jsonl/resolved_config 안 돎, selection_recheck 는 같은 ctx
- H42 중: tables_shape 자기 대조(A 의 engine_table_count = 같은 DocLang, tables[] 칸 = shape_of 재읽기), §3.3 export-tables ↔ §4.3 OTSL
- H43 중: 경로 B 각주·머리말 조용히 본문(test_hml_basic 실패) · H45 중: md_docs_oracle body_chars(최단 일치) ≠ hwp2md(중첩 표 30 vs 12)
- H44 anchor_char 문단 끝 근사(DOCX 도) · H46 partial.py _vendor 밖·바이트 다름 · H47 열거 사본 시험 없음 · H48 format_mismatch_outcomes 0 키 빠짐·multi_page_tables null
- H49 승인이 timeout 등 안 묶음 · H50 env.offline 코드 없음 · H51 「구현 전」 낡은 문구·recipe 단계 주석 · H52 음성 대조 「부모만 종료」 rc=0(단독은 잡힘) · H53 truth/integrity 상한 밖 · H54 HML `<HWPML` 바이트 보기
- 구현자 ①계약 고침(engine_missing 문구) ②H40 (a) ③그대로+spine toolgen 안건(배열 $ref KeyError 재현) ④계약 고침(engine_format = DocLang 거절 문구)
- 통과: _vendor manifest·keyindex 가 ingest 사본과 바이트 같음, toolspec, 허용 명령, D2-0065 경로 고르기, 층·text_rule, 승인 대조 항목, run_context params_ignored. 시험 slow 포함 207 통과·4 실패

## 2회차(2026-10-23 07:05, D2-0181 판, 보고서 work/team/hwp2md/R1-audit.md) — H21~H37
- H21 높: no_absolute_paths 가 logs 전체 → spine run_context(paths 절대경로·argv, artifact.resolved_config 가 존재 요구)와 충돌. 오라클 hwp2md_te_lib.py:1083. pdf2md tool.toml:85 도 같음
- H22 높: full_run_approval 이 무엇을 승인했는지에 안 묶임(형식만, config.local 에 영속, cache_ignore) → 입력·층·엔진 바뀐 뒤 옛 번호로 파일럿 없이 전체
- H23 중: resolved_config 재실행 머리(-c)가 cache_ignore 값 없이 → full_run_not_approved
- H24 중: §11.2:404 param_invalid ↔ pilot_sample_mismatch
- H25 중: logs/approval.json ↔ run_context params_ignored 두 벌
- H26 중: 엔진 정체 재사용 직전 대조가 pmodel run 지름길(spine.md:269, run_key 에 엔진 없음)에서 안 돎
- H27 중: 사람 보고 대기 2건(D2-0065 예외·D2-0019 재해석 = 옛 H2·H9) 장부 꼬리표에만 — 문안 (가)(나) 보고서에
- H28 중: spine 안건 ⓪(실행 전 승인)이 HANDOFF 25행에 없음
- H29~H31 경: D2-0181 영향 §17(없음), §3.3 §15.4→§15.5, tool.toml:26 §6.2
- H32 중: 파일럿-먼저 장치 셋(ingest 없음·pdf2md tier·hwp2md 번호), 승인 자리 config.local vs config.yaml
- H33 중: near_empty 뜻이 생산자마다 다름(P-7 로 공식화) — pdf2md 문턱 없음
- H34~H37 경: 생산자별 flag 부분집합 검사 없음, 과도·시범 변환·판 1.1 잔재·status.md:11 자기모순, open.md 「표」 vs 표 태그, 135·4% 사본·S01 경찰 우선
- 통과: 선언↔문서 집합 일치, 135 재계산, 링크·표 열·D2/Q2 번호, md_docs P-1~P-7

## 1회차(판 1) — H1~H20
- H1 차단(해소): engine_dispatch ↔ pages_unmapped. H2·H9 → H27 로 합침. H3~H8·H13~H19 반영, H10·H20 남음, H12(status 「hwp2md 대기」) 2회차에도 남음

**Why:** 재감사는 번호로 온다. **How to apply:** 재감사 때 이 번호의 근거 줄만 다시 grep. 다음 번호는 H66. [[feedback-persist-finding-ids]]
