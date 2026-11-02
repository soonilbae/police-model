---
name: prep-v2-contract-audit
description: 2026-11-02 정제(prep) 판 2 — 계약 감사 CL1~CL57, 구현 감사 CL58~CL69(CL58 enum 사본 갈라짐) — 재감사 때 번호로 옴
metadata:
  type: project
---

2026-11-02 정제 계약 판 2 초안 감사(D2-0323 반영본). 다음 번호 CL23.

모순(착수 막음 표시 *):
- CL1* 평가 겹침 갈래 순서 — 원천 인용(셈만)이 질문 줄기 겹침보다 먼저(§17.7 479~480). 채택 추천 선행 §5.5 는 인용 예외를 지문·본문 갈래에만. 꼴 D5「판시 인용 80자+ 표시」와 C-11 ② 도 어긋남. 5-그램 대안·문장부호 제거·「조사만 바꾼 줄기」 양성 시험 빠짐
- CL2* 특수기호 범주 정의 So·Sk·No ↔ 예시·시험: ※ 는 Po(안 지워짐, 388·PR-15), ASCII ^ ` 는 Sk(지워짐 — 인라인 코드·지수), ² ₂ ½ 는 No(지워짐 — PR-14 는 ² 그대로, D2-0269 위첨자·아래첨자 보존), ° 는 So(단위 목록에 명시 없음), Å‰ 는 대상 밖
- CL3* 평가 목록도 purpose=study(pbench.md:390, 실산출 760412bba16d) — §17.1.4 의 purpose 검사로 평가 판을 못 가름, cross 의 「purpose = 평가용」 값 없음
- CL4* 가림 표지 소문자 변형을 대문자로 모음(351) ↔ 행정규칙 서식 소문자 양식 칸 <date>, 실제 요소 <address>. D2-0080 ⑫ 읽기는 축소 해석 — 사람 확인 몫
- CL5 쪽 역할 references = 글자 기준(438) ↔ 조사 scan_roles.py 는 블록 수 기준(§17.25 ⑬「그대로」), 역할 우선순위 없음
- CL6 PR-14 가 ㉠ 를 「그대로」 기대 ↔ §17.3.2·§17.24 ① 은 확인 전 지움
- CL7 clean.yaml:4「열 개 키」 실제 11, clean.yaml:20「§17.3 ⑥」 은 §17.3 2행
결측:
- CL8 clean_qa_jsonl(계획 §P2 목표·설계 234/239/344·types 399) 판 2 에 없음 — 학습 QA 글 위생 담당 미정(D2-0260 (나))
- CL9 D2-0287 ②(6) 권리(비영리) 표시 §17 에 0건, md 입력 metadata 새로 지어 문서 단위 권리 정보 유실 가능
- CL10 Q2-011(각주)·Q2-132 가 open.md 에 열린 채(D2-0323 ⑪⑩④⑥·D2-0287 이 정함)
- CL11 새 타입 둘(page_digits_jsonl·clean_marks) 문안만, mix·derive 의 표시 겹 읽기 경로 미선언(정합 결측, 예정됨)
- CL12 mix 영향 목록에 page_spans 의 쪽 역할 제외가 없음(883)
- CL13 pdf2md digits 가 raw 를 consumes 없이 manifest parents 로 읽음, cross 도 평가 qa 를 manifest 경로로 읽음(숨은 입력)
비대칭:
- CL14 꼴 C4「쪽 경계 공백 1칸」·D2-0288 ② 이음 채택 ↔ 계약은 규칙 없음·셈만(441) — 장부에 적어야
- CL15 꼴 C3「pdf2md 쪽 플래그+재변환」채택 ↔ 계약은 digits 명령(원칙 ⑩ 쪽이 낫지만 채택안 변경을 장부에)
- CL16 pdf2md 판 3 이 D2-0302 ①(쪽 크기 불일치 → 출력 변경)과 묶이면 compatible_from=2 거짓. D2-0320 시험(소스 지문 판별) 다시 깨질 수 있음. 소스 지문 바뀌면 convert 전체 실행 승인 다시
- CL17 md 쪽 번호 단독 줄 무조건 삭제(439 ③) ↔ text 쪽은 선언 원천만, 꼴 `N / M` 갈림
- CL18 수치 복제: §17.25 ⑧(20-그램·20×8)·⑫(「 / 」)·§17.24 ③(5·10) ↔ config. 표지 400자·머리 줄 120자·참고문헌 절반은 설정 밖 상수
- CL19 §17.24 6건 중 진짜 사람 결정은 ①뿐 — ②④ 는 D2-0323「추천대로」로 정해짐(④는 8건 눈 확인 작업만), ③ 은 정해진 사람 작업, ⑤⑥ 은 설계 범위
- CL20 record 단위 train_policy(exclude_doc 115:1·형사 4)를 무시, cross 레시피에 shard_docs 없음, dedup 키도 읽는 쪽 없음
- CL21 page_parts 의 figure_text·margin_note·unplaced 도 통째 버림 — 결정 근거는 각주·쪽 정보뿐
- CL22 §17.26 의 NEW_KEYS_SINCE_HEAD ↔ 시험 이름 NEW_KEYS_SINCE_BASE·CLEAN_V2_KEYS(감사 중 시험 파일이 고쳐짐)
통과: 각주 넣지 않음·자모 되돌림/제외·쪽 정보 걷기 조건 없음·(a) 출처 record_origin·(b) 함수 공유 안 함+PR-17·(c) spine 호환 판정 코드상 성립·스트리밍 C-15/PR-33·측정 이름 단위·판 1 다시 실행·2026 기출 본문 문서에 없음·config 키 14 = 시험 집합.

## 회차 3 재감사(2026-11-02) — CL24~CL42, 다음 CL43
CL1~CL5·CL7·CL22·CL23 해소 확인. 새 지적:
- CL24* ★ §17.7 정규화 근거 거짓: 계약「eval_overlap 스크립트와 같음(NFC·공백 제거), 45자는 그 정규화 값」↔ overlap.py pair_lcs 는 norm_win(NFC+소문자+[\W_]+ 제거)로 잼 — 계약대로면 2026 기출 검사가 정본보다 약함. CL1「다르게」근거 무너짐
- CL25* surrogate_names 열 weight 유무(계약 410 vs clean.yaml 89) · CL26 ADDRESS region_list 값 없음
- CL27* same_value=kind_per_doc 와 josa_match·DATE step 충돌 규칙 없음 · CL28 prep.surrogate_rule 이 postcheck·measure 겸용
- CL29 CHARGE·NUMBER·PHONE 유선 [설계 값] 표시 ↔ §17.24 ② ㉯ 사람 확인
- CL30* cross 배선에 hygiene·tables 없음(QA 위생 같은 게이트·mask_tag_map 필요)
- CL31 실존 인물·실제 번호 위험(조사: 한국 가상 대역 없음 ㉢, 배포 금지 대응) 계약에 없음 · CL32 가상 값 완료 조건 없음
- CL33 회차 3 설계 범위 장부 행·D2-0080 ⑫ 대체 꼬리표 없음 · CL34 §17.24 8건 open.md 미등록 · CL35 Q2-132 ③ 남은 몫 번호 없음
- CL36 status.md:98·139·prep.md:9·15·ingest.md:2581 Q2-132 열린 것처럼 · CL37 cross ledger measure 없음
- CL38 measure 단위 위반(uppercase_angle_words·mask_tags_seen·pua_removed_top·eval_overlap_stem_jaccard) · CL39 수치 복제(470·578·1067·1069·1070, holdout 짝 없는 0.8) · CL40 blank 10 설정 vs 400·절반 상수 · CL41 6a 수식 구간 vs 게이트 보호 · CL42 §17.18 번호 6·5

## 회차 4 재감사(2026-11-02) — CL43~CL52, 다음 CL53
CL24·CL25·CL27·CL30 등 회차 3 지적 해소 확인(norm_win 대조·Luhn/가중합 직접 계산·status 해시 7955970a 같음·설정 나누기 시험 18 통과·기출 20자 창 0).
- CL43* 꼴 자리 표시 닫힌 여섯({dN}{nN}{area}{birth}{sex}{c}) ↔ clean.yaml 의 {n:,}·{m}(CHARGE=만, DATE=월 두 뜻)·{d}·{yy}{mm}{dd}·{a5}·{surname} 정의 없음, 「{m}만 원」과 n_step 100 맞물림 없음, 날짜 기준일·간격의 바이트 쓰기 미정 — 고정 벡터 갈라짐(유일한 착수 막음)
- CL44 (k+1+b mod 9) 괄호 — 다르게 읽으면 252/2560 이 맞는 검증 숫자 · CL45 호칭이 앞뒤 둘 다일 때 우선 미정
- CL46 「45-79」 갈래·C-11 「44자/45자」 하한 복제 잔여 · CL47 이름 길이 성1·이름2(clean.yaml:60) vs 성1~2·이름1~3(§17.3.1)
- CL48 법원식 생년월일 「○○년생」 설정 주석만 · CL49 ad_marking 「Q2 제안」 낡음 · CL50 cross 에 formula_delimiters 없음(지금 값 하나라 무해)
- CL51 회차 4 장부 행·D2-0080 ⑫ 「밀도 상한 D2-0327 ⑤ 삭제」 꼬리표 아직 없음(조율자)
- CL52 범위 밖 낡은 문구: config.yaml:118·sources.toml:693(값·등록부 층 — 먼저)·data-plan:272·training-volume:118·corpus-review.md:78·92(설계자 목록에 없던 것)·ingest.md:2511·2640 — 착수 막지 않음

## 회차 4 반영 확인(2026-11-02) — CL53~CL57, 다음 CL58
CL43~CL50·CL52 반영 확인(won 2991값 1,000~300,000·man 30값 1~30 직접 계산, DATE range 5113일). CL51(회차 4 장부 행 + D2-0080 ⑫ 「밀도 상한 D2-0327 ⑤ 삭제」 꼬리표) 아직 없음.
- CL53* NAME#<등장 순번> 의 시작(0/1)·세는 범위(모든 NAME / 호칭 없는 것만) 미정 — 열쇠 글자가 달라 바이트 전부 갈림
- CL54* 꼴이 하나뿐일 때(mobile·card·resreg·plain·birth_format) 고르기 8바이트를 쓰는지 미정(「여럿이면」만) — PR-54 카드·주민번호 고정 벡터가 바로 갈림
- CL55 낮음: {sex} 0→1/3 대응 순서, birth_range 끝날 포함, {nN} N 범위, 「N자리」 앞 숫자 경계(12자리→2자리), {man} 못 쓸 때 남은 꼴 고르기
- CL56 낮음: PR-38 「질문 틀(39자)」 이 하한 45 에 묶인 고정 수
- CL57 낮음: 날짜 꼴에 연도가 없어 해 넘김 때 글로는 월이 줄어듦 — PR-43 「이르지 않음」은 내부 날짜로 재야
판정: CL53·CL54 두 줄 고치면 계약 확정 가능. 호칭 뒤쪽 우선 ↔ D2-0327 ② 충돌 없음(사람은 둘 다일 때를 정하지 않음 — 설계 범위, 장부에).

## 구현 감사(prep 판 2 + pdf2md 판 3 digits, 2026-11-02) — CL58~CL69, 다음 CL70
모순:
- CL58 types exclude_reason 13값 ↔ derive·pbench·mix typechecks 사본 3값 — D2-0230 ④(사본과 types 한 커밋)·§17.18 머리·§17.26 표(derive·pbench 같은 커밋) 위반. 구현 progress 가 「안 바꿈」 판단(pbench 소스 지문 → holdout_ids study 문구). 결정 조율자
- CL59 tool.toml registry_eval·eval_qa required=false ↔ §17.19 required true(precheck checks.py:730 이 막음)
- CL60 §17.3.3:456 「재개 영수증 남아 표 고친 뒤 앞 단계 안 다시 함」 ↔ 표 해시가 실행 키(§17.3.1)·cli.py:246 _partial/<key> — 표 고치면 전부 다시
- CL61 convert_digits 7 run(whitepaper 포함, 소비자 없음) ↔ §17.21:1033 table_digit_check 원천(6)·§17.20 police_docs 6
- CL62 낮음: params.py:600 ALLOWED_AT PASSWORD 에 {n} 허용(계약 {nN} = 전화·번호만), {c} 는 card·resreg 자리만(계약 「check 있는 꼴」)
비대칭(장부·계약에 올릴 구현 결정):
- CL63 위생 2~6 최대 3바퀴(hygiene.py:490 상수) — §17.3 「고정」 순서표·§17.28 에 없음, §18:1303 만 「반복 더함」; entity_max_passes 가 바퀴마다
- CL64 §18 결정 3·5~9 + cross 원천 = 첫 기록 source(checks.py:797·811) + 재개 영수증 모양 — D2 장부 미기재(마지막 D2-0328)
- CL65 대응표 출처 ㉢: 성 가중 기억 근사·이름 207 자작(Faker 아님)·regions 16시도 154줄(§18 「15」)·area_codes·계좌 꼴·luhn/resreg 원문 미확인(clean.yaml:66·81 그대로)
- CL66 낮음: evalmatch.norm_with_map 글자 단위 갈래에서 끝 시그마가 norm_win 과 다름(İ 가 있는 글 — ㉠ 재현)
- CL67 낮음: 게이트 실패 문구 문서 수를 앞 1,000줄에서 셈(cli.py:451), mask 문구에 원천·표지별 수 없음
- CL68 낮음: 비밀번호 한글 수사 앞 경계 없음(「열두 자리」→2)
- CL69 낮음: §17.19 cache_ignore 문안 2값 ↔ 실제 4값, pdf2md tool.toml 주석 「입력 md·raw」, progress 「+12 값」(실제 +10)
통과: status sha 3b1e82c7 같음·끝난 5단계·holdout_ids study/eval·convert_pdf 7 run 끝남(호환), law 표본 precheck findings 0, 2026 기출 창 5,560 개 0건, toolspec·load_tool·validate 0, 표 해시 17 일치.
