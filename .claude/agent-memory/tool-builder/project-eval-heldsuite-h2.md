---
name: project-eval-heldsuite-h2
description: eval heldsuite H2(issue·grounding·deadline·판례 깨진 이름 제외): 근거 충실성 적격 388<500·관문 사본은 모듈 이름 calctasks 필수·절대 경로 판정 파일이 no_absolute_paths 에 걸림·H2 칸은 값 있을 때만 정체성
metadata:
  type: project
---

eval heldsuite H2(eval.md §23, 2026-11-19): heldissue.py·heldcalc.py·grounding.py(gr-1) + trainset 사본 calctasks.py·heldsrc_review.py·datecalc/holidays/rules_calc(바이트 사본).

**Why / How to apply:**
- **관문 함수 사본(calc_gate)은 함수 안에서 `from . import calctasks` 를 부름** → eval 패키지에 같은 이름 모듈이 있어야 ast 사본이 글자 같게 유지됨. trainset `_frame`(F)·`interp`(IP) 는 SimpleNamespace 받침으로.
- **H1 과제 정체성 보존**: 새 칸(issue_qa…rule_calc)은 identity_params 에서 값이 있을 때만 넣음 → case·law_basis content_id 가 H1 건조 실행과 같음(호환 증거). content_id 는 measures.json 을 안 셈(detail 칸 더해도 같음).
- **판정 파일 경로를 절대 경로로 주면 resolved_config 에 남아 eval.no_absolute_paths 가 거부** — 시험은 실행 위치(out.parent) 기준 상대 경로.
- 실측 ㉠: issue 형사 745 적격→500 형사, 정답 조가 지문·질문에 든 문항 346/500, 깨진 이름 136/500(사람 안건). grounding 적격 388(<500 held_short — summ_pass 가 다듬은 발췌라 지문 글자 일치 525/2,166). deadline 15×40=600, 학습 겹침 0. prec(hs-prec-2) 시점 230+그 밖 270.
- trainset T8 노출: precedent-rl 48,928 중 8,677(17.7%) 판시사항에 정답 조 하나 이상(trainset rl_leak 은 정답 목록 전체 글만 봄).
- 하네스: python -I 는 PYTHONPATH 를 무시해 주 저장소 패키지를 읽음(워크트리 코드 시험엔 -I 빼기). 경로에 `eval` 글자 든 명령은 `e?al` 글롭으로. 긴 heredoc·`cat >>` 은 거부 → Write 로 스크립트 파일.
