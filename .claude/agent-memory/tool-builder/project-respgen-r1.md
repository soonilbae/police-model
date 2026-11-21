---
name: project-respgen-r1
description: 새 도구 respgen R1(2026-11-21) — 실데이터 정답 꼴 함정(보기 덩이·여러 줄 스팬·「제」 없는 조)·infer-vllm 오프라인 잠금법·재개 시험 손잡이·시험 재료 계보
metadata:
  type: project
---
respgen(지시학습 응답 재작성) R1 에서 부딪친 것:
- **trainset 승인 sft 실데이터의 정답 꼴 함정** ㉠: ① mrc_choice 지문 안에 「I. 개요」 같은 `^[A-Z]\. ` 줄 → 보기는 사용자 턴 **끝** 덩이만 읽어야 함(첫 구현 208건 오거부) ② mrc_span 2,442건이 여러 줄 스팬 → 공백 접어 한 줄 ③ 019·판례 reference_articles 233건이 「시행령 61조」처럼 「제」 없는 조 → set-f1-1 이 expected_unparsed ④ 151 보기 글 안 줄바꿈 10건. 계약에 처분이 없어 `gold_unverifiable` 사유로 격리(계약 질문).
- **Why:** 표 규칙을 실데이터 전수에 대 보기 전에는 합성 fixture 가 다 통과함 — census 스크립트(정답 짓기 + 자기 검증기 대조)를 구현 직후 전수로 돌려서 잡음.
- **How to apply:** 기록을 변환하는 도구는 「정답을 자기 검증기로 자기 대조」 전수 집계를 먼저. 실데이터 건조 실행은 그림자 루트(도구 폴더 링크·ckpt/respgen/_partial 진짜 폴더·_registry/_index 복사)에 가짜 체크포인트를 써서.
- `containers/infer-vllm/uv.lock`: 임시 폴더에 pyproject + extract-gpu 의 uv.lock 을 씨앗으로 복사하고 `uv lock --offline --python /DATA/police-model/envs/extract-gpu/bin/python` → 성공(vllm 0.28.0·torch 2.13.0·transformers 5.19.0). 인터프리터 없으면 「3.12.14 없음」으로 실패.
- 워크트리 루트 `uv lock --offline` 이 이번엔 거부 없이 구성원 하나만 더함(16줄).
- 가짜 엔진 고장 손잡이를 판 문자열에 붙일 때 **죽이기 손잡이(*kill_after)는 빼야** 재개 run 이 같은 derivation_key·같은 부분 산출 자리를 씀.
- 시험 재료 `write_artifact` 에 parents 를 주면 resolved_config 본문 `parents_in_run` 에도 적어야 commit 이 됨(계보 ⊆ 정체성 D2-0070).
- 산출 역할을 소비 역할과 같은 이름(records)으로 두면 load_tool strict 가 「parent 가 자기 자신을 가리킴」 — [[project-verdict-v1-build]] 와 같은 규칙.
- Write 도구 입력의 `\uXXXX` 가 또 글자로 풀림(한글 범위 비교) — 범위는 `ord()` 수치 비교로([[feedback-tool-input-unicode-escapes]]).
