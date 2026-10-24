---
name: project-pdf2md-audit
description: pdf2md 감사 지적 — 판 1 PD1~PD20, 판 1.3 PD21~PD40, 구현 감사(동결 v1, 2026-10-23) PD41~PD54(PD41 표 칸 & 거짓 격리) — 재감사가 번호로 올 때 본문
metadata:
  type: project
---

2026-10-23 pdf2md 계약 판 1 감사(tool.toml 초안·pdf2md.md·sources kci/doaj·config convert.spacing_word_len·recipe convert_pdf 주석·D2-0174·Q2-112/113).
기계 대조 통과: postcheck ⊇ md_docs 9개, doc §2.3~§2.6 ↔ tool.toml 1:1, load_tool 문제 0, kci/doaj 파일 수·바이트·admrul route null ㉠ 일치. 시험 실패 15(pdf2md 8 + workspace 1 = src 없음), vocab 통과.

- PD1 차단: P-1 전 ocr_only·flag text_stripped/prior_ocr_only 가 types.toml md_docs enums 에 없음 → required_fields 실패. §7 「받지 않으면 레코드 안 냄」은 records_closed·§4 보존식과 모순
- PD2 중: §3.2.3 ※ ocr_only_file 「여섯째 값」(표에 이미 6개 → 일곱째), 「정본 이 표」에 없음
- PD3 중: text_layer_only 제외 목록에 렌더 이스케이프(\#, \```, &lt;!--, 표 칸 HTML 엔티티) 없음 → 문서 격리
- PD4 중: 「ingest triage 가 OCR 전용」 잔존 — ingest.md:48, philosophy.md:73, document-screening.md:166, 장부 D2-0022 행 대체 표시 없음
- PD5 중: rebuild-plan.md:145 「pypdfium2·pdfminer」, D2-0024 행 머리 ④→D2-0174 ⑤ 표시 없음
- PD6 중: 설계 §4 끝칸·§13(638) 「flash = data-cpu」 ↔ mineru 는 모든 등급 extract-gpu 환경; status.md:125 「flash 지금 시작 가능」 ↔ 입력 0·판 불일치
- PD7 중: §1.2 과도 모드 없는 이유 「PDF 는 HWP 짝이면 정본 아님」 ↔ D2-0071 ② 짝 PDF 도 convert=true
- PD8~PD20 경: §6.7 page_map.jsonl(=H10), 수치 사본(§1.2 50·20·2, §14 4.5, config:225 30, config:210 90%), sample measure null 조건, §11 ↔ D2-0174 원번호 어긋남, resources.gpus=0, near_empty 뜻(=H8), image 행 pages_total, no_documents 가 전체 산출 막음, 쪽 넘는 문단 줄끝 미기록, ingest.md:1403·ingest tool.toml:74 낡음, open.md 머리 기록 없음, fake 고장 env 정체성 밖, 고정 규칙 분모(쪽−B)
- 조율자 몫: 단계 이름 convert vs convert_pdf, 과도 모드, 오류 이름 input_revoked↔upstream_revoked(spine 이름)·no_rows_routed↔no_rows_selected, precheck env.offline↔env.engine_offline, 제어문자 검사 이름(P-4)

**Why:** 재감사는 번호로 온다. **How to apply:** 재감사 때 이 번호의 근거 줄만 다시 grep. [[feedback-persist-finding-ids]] [[project-hwp2md-audit]]

## 판 1.3 감사(2026-10-23, 문서 07:25·tool.toml 06:43, 선언만) — PD21~PD40, 다음 번호 PD41
- PD21 높·차단: tool.toml [[consumes]] raw required=true + produces parents raw optional 없음 → pilot_pdf(consumes 없음)가 spine recipe.py:302 recipe_invalid·spec.py:375 parents_for ValueError. ㉠ load_tool: ('raw', True), optional False
- PD22 높·사람: §5.2·D2-0176④ 4.0.11 파일럿 ↔ D2-0170(4.0.12 재고정 뒤 파일럿). pdf2md 엔 hwp2md 같은 전체 승인(D2-0181/0182) 없음 — tier 만 정하면 4.0.12 전체가 파일럿 없이 돎
- PD23 중상: 실패 레코드 모양 — types.toml(conversion_error·timeout·encrypted → pages_total null·pages_excluded []) ↔ §2.2 pages_total 행·§4③(엔진 실패 null, image·zero_pages 빠짐)·§3.3.4 engine_failed·extract_failed·doc_check(§3.6 미정)
- PD24 중: 열기 오류 4 — §2.2.1 표 open_failed「5 아닌 모든 경우」·password「같은 조건(5)」·§3.1 ↔ ※·D2-0183②(4→password)
- PD25 중: 「스캔 절반 이상」 §5.4 scan_share≥0.5(16편 ㉠; 선정 4 중 manual28·112 는 2쪽 중 1쪽) ↔ §5.6·D2-0183⑧ 8편. 기존 renders(07:12)는 27 매뉴얼 = 11+16
- PD26 중: 표집 낡은 사본 D2-0174⑫(대체 표시 없음)·pdf2md.md:662·config:222·recipe:277 「경로 sha256 앞 N」, recipe:276 no_rows_routed
- PD27 중: tool.toml:17-18·D2-0174⑨ 「등급마다 두 번」 ↔ §5.2 한 번씩·§5.5 결정성 항목 없음
- PD28 중: philosophy.md:73·document-screening.md:166 ≥99% ↔ §10 S-census·S-legacy-census ≥98% (㉠ 기준선 KCI 1883/1913=98.4%)
- PD29~34 결측: 선정 목록 script 열 없음(KCI 1편 latin ㉠)·sha pending / 파일럿 외삽 분모·층 과대표집 치우침 / 렌더 대상 표본 밖 파일의 빠진 쪽 출처 / param_not_applicable 문구에 input_mode 없음 / open.md 머리 Q2-115 없음 / task-24 멈춤점 낡음
- PD35~40 비대칭: md 문법 두 벌(hwp2md 이스케이프 없음 vs pdf2md \# 제목·&quot;) / timeout↔engine_timeout·layout_mismatch↔doc_check·U+FFFE 지움↔공백 / tool.toml 이 D2-0183⑫⑮ 미반영(:76·:85·:1) / fake 판 문자열 / 머리 「판 1」↔§11 「1.3」 / §5.5 table_cells.empty ↔ empty_cells
- 통과: 파라미터 26·오류 25·measures 28·precheck·postcheck 문서↔tool.toml 1:1(㉠), config 키 14 실재, 링크, 몫 50·20·1+1 = 목록(㉠), 사람 지시 측정 9개·렌더 셋 §5 에 있음. PD20(분모 쪽−B)·resources.gpus 그대로

## 구현 감사(2026-10-23, 동결 freeze_pdf2md_v1.sha 66d3b356…, 문서 판 1.5) — PD41~PD54, 다음 번호 PD55
시험 266 통과. 재현 스크립트는 scratchpad audit-impl/scripts(휘발). 통과: 읽기 순서 재정렬 없음·표식=쪽−제외·page_map 빈틈 없음(합성 35파일)·다른 절대경로 두 번 같은 content_id·파일럿 산출물 언제나 표본·문턱 config·원천 기준선 50/50 일치·선정 72파일 sha/glob 일치.
- PD41 높: 표 칸 '&'(텍스트층에 있음) → `&amp;` 되돌림 조건(checks.py:1062 extra['&']≥1 요구)이 안 맞아 text_layer_only 거짓 실패 → 문서 통째 doc_check 격리. `&lt;`·`&quot;` 는 통과. unit test_render 는 렌더만 봄
- PD42 중상: 승인은 「표본과 같은 엔진 정체」만 봄(checks.py:762) — config.local 4.0.11 덮기가 남고 4.0.11 표본 id 를 승인하면 4.0.11 전체 실행 열림(§5.2·tool.toml engine_version_mismatch 문구 「표본만」과 어긋남)
- PD43 중: 표 블록 html 없음(worker.py:160 body 가 문자열 아님) → merge `<table></table>`, 배정 글자 소리 없이 사라짐(unplaced·stripped 어디에도 안 셈)
- PD44 중: 읽기 권한 없는 파일 하나 → 실행 전체 internal_error(run.py:327 precheck_bytes OSError 미격리)
- PD45 중: §3.4.2 ④ width_pt·height_pt 로 좌표 맞춤 — merge 가 EnginePage 크기를 안 씀·대조/측정 없음(자르기 상자≠미디어 상자 실데이터 미시험)
- PD46 중하: 승인 장치는 비표본만 — `--sample fraction:1`·큰 `--limit` 이면 승인 없이 전량(표본 표시라 하류는 막힘, GPU·원칙 10)
- PD47~54 경: no_absolute_paths 가 manifest 건너뜀·바늘 4뿌리(엔진 파이썬 저장소 밖이면 engine_run_context 에 절대경로) / chars_stripped.share 에 수식 LaTeX·그림 엔진 글 미포함 / chart_footnote·interline_equation 표 비대칭 / 실패 로그 꼴(앞60+tb) / env.gpu 각 카드↔하나라도 / select 4.5 사본 / 낡은 사본(philosophy:76 pdfminer·tool.toml:1 판 1.4·checks.py:129) / envcheck _PROBE torch(문자열, 이름공간 밖)
- 메모: config.yaml·recipe.yaml mtime 08:19 — 조율자가 준 시각(08:17·08:07)보다 뒤

## 좁은 재감사(동결 v3 a20a3114…, 2026-10-23 — 줄끝 공백 고침) — PD55~PD60, 다음 PD61
- PD55 중: 병합·검사가 normalize_layer·assign_chars·lcs_pairs 를 공유(checks.py:36) — 공백 유무의 정답(space_after)이 공용 함수에서 옴. neg_real.py 는 merge 모듈 이름만 바꿔 공용 결함을 못 덮음(재현: 공용째 깨면 통과)
- PD56 중: ① 다음 줄 머리 공백을 버림(merge.py:126) → 텍스트층 공백이 출력에서 사라짐(「다.-비오는」), pdfium 이 같은 기준선에서 줄을 끊으면 낱말이 붙음(「공범이있게」) — D2-0024 ② 「지우지 않음」과 어긋남, 검사도 같은 함수라 통과
- PD57 결측: 계약 §3.4.4·§2.4.2 에 표 칸 줄끝·「여러 줄 블록에서 표 제외」·줄 머리 공백 규칙 없음(문서 10:22)
- PD58: U+F613 PUA 공백 글리프 — 추천: 표에 넣지 않음(글꼴마다 뜻이 다름), pua_chars 로 세고 prep 몫
- PD59: pdf2md.parts 설명이 tool.toml:179·meaning.py:70 에 빈칸(구현은 레코드 page_parts 항목 수로 바뀜, 문서 §2.6 은 「블록 수」)
- PD60 경: chars_stripped.share 분모에만 수식·그림 엔진 글(engine_chars_unused) — 분자에 없음(PD48 잔여)

## 계약 판 2 감사(D2-0223, 2026-10-24, 선언만) — PD61~PD75, 다음 PD76
기계 대조 통과: measures 33=33(순서만 다름)·postcheck 1:1·lock 판(mineru 4.0.12·docvortex 0.5.16 등)=§6.2·setup §12·config, §10.1 기준선 수 ㉠ 재계산(count4.json·cases.tsv — 9쪽·6편·630곳·619 참고문헌·99.3%=101198/101917), 보조 목록 조건 325편 ㉠, dev 명령 dotlist(키=값/+sample_cap) 맞음. 시험 실패 10 = 예상 집합 그대로.
- PD61 중상: §3.4.4:484·장부 D2-0223 ② 「재추출 대상 쪽은 판 1 그대로」 ↔ 같은 절 :482 규칙(대상 쪽도 원문공백·없음 자리는 강제, 생성 공백 자리만 엔진)·§10.1:828 반대 방향 「재추출 블록 밖 0」 → 탐지 쪽의 못 바꾼 블록에서 엔진 공백 지움 → spacing_fail(D2-0024 ③) 늘 수 있음, 사람 안건 밖
- PD62 중: tool.toml:226·errors.py:133 full_run_not_approved 「config.yaml 에 적고」 ↔ §0 10·config:236 config.local.yaml
- PD63 중: tool.toml:83 line_end_spaces 주석 한쪽 방향 ↔ §2.4.2 ⇔·하나(D2-0196 「동결 해제 뒤 한 번에」인데 이번에 안 고침)
- PD64 중하: §2.6:315 revived 에 empty 포함 ↔ near_empty 는 exclude_reason·§5.4.1 {text,mixed}·D2-0198 ③
- PD65 중하: §10.1·§3 BAND 「45블록」 — 교재 run 몫 빠짐(수사교재 띠 1 → 46, 경찰대 교재 공백 계열 2)
- PD66 중하: 사람 결정 D2-0216 ③ 수치(75곳·16곳) ↔ §10.1 기준선 대응 없음(75 = s08 표 행, s08_reconcile: KCI 123 중 113 거짓 양성)
- PD67~75 경: 219곳은 글자값 U+0002 셈(표시 셈 아님) / 쪽 판정에도 하이픈 정규화(census 기준과 갈림) / docvortex 예외 세 문구·Q2 없음(2026-10-24 20:13 UTC 에 2주 지나 자연 해소) / 낡은 사본 config:205·212 「계약 판 1 — 구현 대기」·:207 「decide_after_pilot(지금)」·tool.toml:11·§6.3 docvortex 동봉 원문 / §0 7 「8개」↔5b / S-band 쪽 번호 모두 「- 12 -」면 label 안 섬 / 장부 D2-0223 이 0222 앞 / 학술 변환 범위 문장 §5.5·§8② 두 벌 / Q2-124 근거 99.3% 는 표본 전체 값
- 범위 밖: config:193 non_cpt_tiers: include ↔ D2-0219 C 등급 제외(사이버만) 모순
