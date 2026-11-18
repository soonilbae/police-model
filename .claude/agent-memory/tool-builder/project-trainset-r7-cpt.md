---
name: project-trainset-r7-cpt
description: trainset 회차 7 cpt(CPT 규칙 문답): 공유 _frame 이라 판 1 명령 판 고정은 frozen 감싸기·[compat] 음성 대조 status·B5 이음매 difflib 은 법령 표 문서에서 멈춤·괄호 안 마침표·겹친 조 열쇠 id 충돌·pkill -f 자기 죽임
metadata:
  type: project
---

trainset 구현 회차 7(2026-11-18): 새 명령 `cpt` → `cpt_qa_jsonl`(법령·행정규칙 꼴 10), 계약 판 2 + `[compat]`.

**Why / 알아낸 것:**
- `_frame.py` 는 derive·pbench·chunk 와 바이트 같은 사본이라 계약 판을 인수로 못 넘김 → `frozen.py` 가 판 1 명령 실행 동안만 `F.CONTRACT_VERSION = 1`. AST 계약 시험은 모듈 최상위 `CONTRACT_VERSION =` 만 tool.toml 과 대조(속성 대입은 안 걸림). content_id 는 manifest·measures·logs 밖이라 measure 이름을 더해도 판 1 산출 content_id 불변 — HEAD(git archive) 코드와 판 1 fixture 산출 8 개 content_id·resolved_config 대조로 증명.
- status 음성 대조: `[compat]` 을 뺀 사본은 세 판 1 단계가 「낡음: 코드 판 변경」, 있으면 「끝남(호환 — 계약 판 1 …)」. 사본에서 절을 뺄 때 문자열 index 로 자르면 머리 주석의 같은 글자에 걸림 — 줄 단위로.
- B5 이음매를 difflib 로 원문·뷰 비교하면 법령 정제 문서(표 빼기 속성 30k 문서 중 뷰가 자른 4,530)에서 사실상 멈춤 → 지운 구간을 prepview 규칙으로 다시 모으고 `cut_spans(원문, 구간) == 뷰 글` 바이트 대조(실측 대체 0). 반복 글에서는 difflib 이음매가 틀림(시험이 잡음).
- 실데이터 눈 확인이 잡은 것: 「(…말한다. 이하 같다)」 괄호 안 마침표에서 문장이 잘림 · 「90일 이내에」→「이상에」 어색한 거짓 단서 · 행정규칙 각 호가 줄이 아니라 문장에 붙어 list_items 0 · 행정규칙 문서에 같은 조 열쇠 둘 → id 충돌로 실행 실패(합성 fixture 엔 없던 꼴).
- 계약 문안 충돌(보고): attach 「[start,end) 가 at 을 담음」 글자대로면 문서 끝 근거가 늘 no_chunk · 「같은 조 수치 먼저」 vs 「같은 조 본문에 있으면 버림」 · param_value_missing 은 「기존 이름」이 아니었음.

- data-engineer 가 사후 검사 PASS 뒤에 잡은 것: 행정규칙 호가 문장에 붙어(「한다.1. 제목2.」) 단서 답 16.8% 오염 · 법령 정의 용어의 절반 이상이 위임 문구(「대통령령으로 정하는 …」) · 괄호 안 「말한다」 · 「내지」 준용. 내 눈 표본(꼴마다 4) 으로는 못 봄 — 꼴마다 30 표본 + 전수 정규식 셈이 필요했음.

**How to apply:**
- 공유 사본 틀을 쓰는 도구에서 명령별 판 고정이 필요하면 frozen 감싸기 + `[compat].commands` + HEAD 코드 content_id 대조 + compat 뺀 사본 status 음성 대조 순서.
- 하네스: `pkill -f <패턴>` 은 같은 명령 줄의 자기 bash 도 죽임(exit 144) — 프로세스 id 로 죽일 것. `tar --exclude=.git` 이 든 명령은 git 명령으로 오인돼 거부 → 스크립트 파일로.
- 건조 실행은 src 사본(/tmp/…/wt)으로 돌리면 시험·계약 시험과 겹쳐도 source_digest 흔들림 없음.
