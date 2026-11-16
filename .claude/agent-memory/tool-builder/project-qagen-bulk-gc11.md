---
name: project-qagen-bulk-gc11
description: qagen 엔진 gc-11 대량 범위(D2-0498) — plan_run 을 생성·사후 검사가 공유·참거짓 균형만 몫 앞 전체 계획·실데이터 계획 건조 11분(법령 8만 조각)·동등성은 unit_key·gencore 만 다름
metadata:
  type: project
---

2026-11-16 qagen 을 rephrase·sftgen 과 같은 gc-11 로 맞춘 회차.

- **qgtypes.run_chunks/plan_run** 이 몫(part·subsets)·limit·소관 거름·참거짓 균형을 한 곳에서 처리하고 cli._prepare 와 checks.Inputs 가 같이 부름(사후 검사가 같은 자리를 다시 지으려면 필수). 참거짓 꼴이 설정에 있고 몫이 있을 때만 입력 전부를 계획한 뒤 몫 안으로 줄임(balance_truth 가 전체 자리에 걸친 결정). 현재 설정은 참거짓을 뺐으므로 실데이터에선 안 타 — 합성 음성 대조 시험으로만 확인.
- **동등성 증명**: HEAD 아카이브(`git archive HEAD tools/qagen packages/pmodel-gen`) 대 작업본에 같은 합성 입력(qagen_testlib T.SRC·T.REPO 를 바꿔 치기) — 호출 열쇠 차이 0, 줄 차이는 attempts[].unit_key·meta.gen.unit_key·gencore.tree/version 뿐(엔진 판이 unit_key 에 듦). 이건 정상.
- **실데이터 계획 건조 실행**: 법령 v3 는 83,637 조각·행정규칙 114,383 — 원천당 pool 짓기가 지배(법령 6분·행정규칙 6분, 전체 약 17분). 시간 한도 있는 도구 호출은 180초 뒤 자동 백그라운드로 감 → 산출 파일에 쓰고 until 루프로 기다림. `params(False).strata` 를 조각마다 부르는 실수(pydantic 재검증) 주의.
- toolspec: tool.toml 에 measure 줄을 넣고 `--write --sync-copies` → meaning.py 는 ruff 가 따옴표·후행 쉼표를 바꾸므로 HEAD 사본에 새 줄만 끼움, errors.py 는 git checkout. gen-engine env 엔 ruff 없음(`/DATA/police-model/.venv/bin/ruff`).
- 하네스: worktree 격리 에이전트는 `git` 이 들어간 복합 명령(`&&`, 변수 대입 + git)을 거부 → git 은 단독 호출. heredoc 파이썬 `python3 -I -` 은 워크트리 안에서만 됨.
- 레시피는 rephrase 와 달리 qagen 은 `qagen.gen_models`·`qagen.forms`·`qagen.exclude_addenda` 를 읽음(enabled_by 없음).
