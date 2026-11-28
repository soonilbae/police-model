---
name: project-trainset-ex2
description: trainset EX2(2026-11-28) 결함 종류 둘 관문·EX_COHERE_V1 — 설계자 시제품 규칙으로 어림을 바이트 단위 재현, 새 규칙이 antonym·neg_drop 공급을 80 아래로 내림, 순차 조립 연쇄
metadata:
  type: project
---
EX2 회차(관문 정답=시트 전체·쉬움=꼴마다 D2-0737, 규칙 판 ex-edit-6·ex-item-5)에서 배운 것:
- 설계자 어림은 `work/exam-fix/tmp/EX2-c/{rules,coverage,load}.py` 에 시제품이 있음 — 그 판정과 보기 단위로 대 보면 계약 표 수(110/127·101/118·부수 손실)를 정확히 재현할 수 있었다. 어긋난 3 보기는 ① 가운뎃점 두 꼴(「시·도」 vs 「시ㆍ도」 — 원문이 섞어 씀, 기존 AGENT_RE 도 「ㆍ」 꼴을 못 찾음) ② 「앞 두 어절 안」을 설계자는 「…에서 뒤 어절 ≤ 2」로 셈.
- **설계자 어림은 잡는 수·부수 손실만 재고 공급(시트 가용 문항)을 재지 않았다** — 건조 실행하니 antonym 89→70·neg_drop 106→78 로 표본 80 미만(I1 이 neg_drop 11 을 줄임). 규칙 회차는 반드시 resolved_config 건조 실행으로 꼴별 가용을 재고 보고.
- 법령 exam 은 순차 조립(쓰임 상한·순위·특징 균형)이라 한 꼴 후보가 바뀌면 modal 만 쓰는 문항도 42/753 만 같음. 「골든 불변」 증거는 규칙 표를 비운 음성 대조(1,161 문항·rows 바이트 같음)로.
- 규칙 표를 모듈 전역 dict(`EX_COHERE_V1`)로 두고 판정 때 조회 → 시험이 monkeypatch 로 끌 수 있음(TS-EX2-7), 하네스도 같은 길로 규칙별 기여(I1 끄기)를 잼.
- worktree 격리: Write/Edit 는 `/home/police-model/work` 에 못 씀(지시서 임시 경로라도) → scratchpad. heredoc·`git -C`·`$S` 변수 명령은 거부 — 스크립트 파일을 Write 로 만들고 `python -I 파일` 로.
- 끝난 풀 [compat] 증거는 그 run 의 resolved_config 로 `XC.build_ctx`+`EPC.build_of(...).records` 를 다시 지어 shard 와 대조(법령 12,164·판례 1,549 같음, 각 3~4 분).
**Why:** 다음 기출꼴 보정(EX2b — 공급·재검수)에서 같은 하네스와 함정.
**How to apply:** 규칙 보정은 (시제품 대조 → 건조 실행 가용 → 규칙 끈 음성 대조 → 두 번 결정성) 순서. [[exam-ex1e]] [[project-trainset-exam-ex1]] [[feedback-suspect-your-own-metric]]
