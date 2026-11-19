---
name: feedback-agent-authored-eval-intake
description: 에이전트 저작 고정 파일(평가 문항)을 파이프라인에 들일 때 — ingest 평가 전용 행으로(권리·trainblock 폐포 자동), 판정 파일엔 문항 글 금지, 학습 쌍을 같은 방식으로 만들라는 결정은 D2-0068 ② 와 충돌
metadata:
  type: feedback
---

2026-11-19 생성 평가 생산 계약(docs/design/geneval-production.md · casegen.md)에서 정한 길과 걸린 것.

1. **저작 파일은 ingest 로**(bench_items 새 모양 — 더하기만, compat 유지). 권리는 sources.toml 행 → manifest 로만 들어오고, 평가 전용 행(train deny)이면 eval `trainblock` 입력 폐포 시험이 그 반입을 차단 입력에 자동 요구 → 차단이 조용히 빠지지 않음. eval 이 설정 경로로 파일을 직접 읽게 하면 권리 기록이 없다.
2. **판정 파일(recipes/police/reviews/, 저장소에 실림)엔 문항 글·정답 글·원천 긴 인용 금지** — 공개 저장소의 평가 답은 그 자체가 누출. 정답 모르고 푼 답은 보기 자리·요소 id·「same/different」로만, basis ≤ 200자 + 시작 전 검사.
3. **「평가 짝 학습 데이터를 같은 방식으로」 류 결정**: 에이전트(Claude) 저작을 학습에 쓰면 D2-0068 ②(GPT·Claude·Gemini 출력 학습 금지)와 충돌 → 재해석하지 말고 Q2(추천 = 우리 끝점 Qwen 생성 + gpt-oss 판정).
4. 같은 도구 안 **소비 역할 이름이 다른 명령의 산출 역할 이름과 겹치는지** 표를 쓰기 전에 tool.toml 산출 역할을 grep(eval 은 `trainblock`·`gennear` 가 `blocklist` 를 산출 — 소비 쪽은 `sealed_blocklist`).
5. 봉인 객관식의 근접 대조는 봉인 묶음 대신 **봉인 전 열린 산출(bench_candidates)** 을 새 역할로 받음 — spine 열기 요구 회피([[feedback-sealed-inputs-and-self-ref-loops]]).
6. spine FL-04 는 입력 타입을 consumes 타입 또는 `is_a` 하위로 대조 → 새 학습 타입을 기존 타입의 `is_a` 하위로 두면 mix 코드 무변경으로 받음(옛 기억 「대조 없음」은 낡음 — [[feedback-platform-flows-and-common-forms]]).

**How to apply:** 개발 시점 에이전트 산출(문항·판정·라벨)을 파이프라인 입력으로 설계할 때 위 여섯을 먼저 점검. 관련 [[feedback-v2-rl-sft-contract-traps]] [[feedback-new-tool-toml-before-impl]].
