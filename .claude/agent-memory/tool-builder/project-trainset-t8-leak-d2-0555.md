---
name: project-trainset-t8-leak-d2-0555
description: trainset T8 정답 노출(D2-0555 ③): spine 호환은 명령 단위라 코드만으로 「한 run 만 낡음」 불가·src 고치면 [compat] 에 cpt 필수·판시사항만 판정(틀 글 붙음)·글 전체 일치의 「의2」 경계·승인 params.json 그대로 건조 실행
metadata:
  type: project
---

trainset T8 노출 고침(2026-11-19, 계약 §18.12): `precleak.py`(eval `heldsuite.prec_answer_in_prompt` 글자 같은 사본 — 정본 eval) + `build.whole_in_holding` + `reference_in_holding` + T8 규칙 판 `trainset-1.1`.

**Why / 알아낸 것:**
- **「판례 build 만 낡음」은 도구 코드로 못 만든다**: run 성분 가운데 도구가 바꿀 수 있는 건 source_digest 뿐이고 `_compat_why` 는 명령 단위(`[compat].commands`) — 같은 build 명령의 다른 원천과 갈라지지 않음. HEAD 에서도 build 10 단계는 이미 「끝남(호환)」. 길: `--rebuild-compatible`(spine §5.20 ②) 또는 레시피·config 에 판례 run 만의 값(계약 일). 조율자의 기대값과 다르면 선택지로 보고.
- **trainset src 를 고치면 cpt 단계가 낡음**: `[compat].commands` 에 cpt 가 없었음(판 2 의 새 명령이라) → 이 회차에 더함. 음성 대조 사본(cpt 뺌)에서 12 단계 「낡음: 코드 판 변경」.
- eval §23 셈은 사용자 턴 전체에 판정 → 틀 첫 줄이 판시사항 첫 법령 이름에 붙어 130 놓침. 판정은 지문(판시사항)만에.
- 정본 함수 ①② 는 괄호 연혁 옛 이름(「제N호」를 article_keys 가 뗌)을 놓쳐 정답 글 전체가 판시사항에 든 118 이 남음 → ③ 글 전체 일치 추가. 처음 판은 「가상법 제4조」 ⊂ 「제4조의2」 오탐 — 자기 시험의 경계 사례가 잡음(뒤 경계 `의?\d`).
- 수치 ㉠: 판례 T8 지시학습 69,735→53,459 · 강화학습 48,928→40,239, 019·MRC016 산출 content_id 승인과 같음, 두 번 돌려 같음.

**How to apply:**
- 건조 실행은 승인 run 의 `_runs/<단계>/<run>/attempt_*/params.json` 을 그대로 raw·bundle 로 `cli.run_build` in-process, `<output>/` 경로만 임시 루트에 링크 → 안 바뀐 원천은 승인 content_id 와 같아야 함(바이트 같음 증거). 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8/dry.py`.
- status 전후는 [[project-trainset-r9-wiring]] 틀(읽기 전용 출력 사본·config.local.yaml·pmodel.toml 복사, 사본마다 작업 폴더 따로).
- 하네스: `git archive -o` 는 변수 없는 절대 경로만, python heredoc 에 여러 줄 비교 스크립트는 거부될 수 있음 → Write 로 파일. 계약 시험 `test_fx_stage_isolation_te` 의 fx2 가 수십 분.
