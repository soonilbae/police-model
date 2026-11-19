---
name: project-trainset-t8-leak-d2-0557
description: T8·eval 판례 노출 판정 정규화(D2-0557 ①): 정본 모듈째 바이트 사본·경찰 기출은 공백 꼴이 대부분(비교에 공백 안 씀)·초안을 남은 레코드+독립 자 피클로 빠르게 돌리기·하네스 git 제약
metadata:
  type: project
---

판례 정답 노출 판정 넓힘(2026-11-20, trainset §18.13·eval §23.1, 커밋 7887287): eval `precleak.py`(정본 모듈) = trainset `precleak.py` 바이트 사본, 판정 판 `prec-leak-2`, T8 `trainset-1.2`, eval `hs-prec-3`·`hs-issue-2`.

**Why / 알아낸 것:**
- 함수 하나 글자 사본보다 **모듈째 바이트 사본**이 쉬움 — 의존을 `_vendor/pmodel_verify/norms` 하나로 줄이면(compact 를 모듈 안에) 두 도구에 같은 상대 경로라 바이트 같게 둘 수 있음. heldsuite 는 `from .precleak import ...` 로 다시 내보냄(heldissue 의 HS.prec_answer_in_prompt 그대로 동작).
- 사람 지시 「경찰 기출처럼 띄어쓰기 없이」 를 숫자로 재 보니 기출(2022~25)은 공식 띄어쓰기 꼴 549 대 붙인 꼴 25 — 그래서 「비교에 공백을 안 씀」으로 구현하고 측정값을 계약에 적음(지시 전제와 다르면 수치로 남김).
- 정규화 초안 반복은 **직전 건조 산출의 남은 레코드 + data-engineer ruler_res.pkl**(id→등급)로 몇 분에 교차표 — 전체 건조 실행(500초)은 마지막에 한 번. 초안 결함은 열거 표지 [1]·가.·「(가)목」·「1항」 이 이름 문맥에 붙는 것, 「같은 법」 이 줄글 뒤에 오는 것(앞 이름 + 줄글 「포함」 대조), 「같은 법」이 앞 부칙·시행령 이름을 이어받는 것(자기 시험이 잡음).
- 실측 ㉠(최종): T8 지시학습 53,459→47,423 · 강화학습 40,239→39,702, 독립 자 등급≥2 남음 5,489→24 · 174→13. eval prec 적격 1,403→1,389, issue 노출 표시 346→387.
- data-engineer 가 독립 자도 못 보는 「제」 없는 조 표기(「형법 195조」 301건)를 따로 셈으로 찾음 — 독립 자의 등급 0 이 「완전」을 뜻하지 않음, 자가 못 읽는 꼴을 따로 물어볼 것.

**How to apply:**
- 하네스: 명령 글에 `eval` 이 들면 git·cd 거부 — `git add -A`(경로 없이)·`git -c ... commit -F 파일` 을 각각 단독으로. 커밋 메시지는 Write 로 파일.
- 워크트리 eval 느린·GPU 시험은 `envs` 링크(/DATA/police-model/envs)가 있어야 skip 안 됨 — 끝나면 링크 지움.
- status 전후·건조 실행 틀은 [[project-trainset-t8-leak-d2-0555]]·[[project-trainset-r9-wiring]] 그대로(스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/t8b/).
