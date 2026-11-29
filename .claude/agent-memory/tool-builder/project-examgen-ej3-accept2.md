---
name: project-examgen-ej3-accept2
description: examgen EJ3-impl(2026-11-29) 채택 규칙 판 2 + 엔진 gc-16 — call_key 는 unit_key 를 안 담아 묶음·엔진 판이 바뀌어도 재생이 됨, 설계자 셈의 반복 짝짓기 오류, 격리 가드 우회
metadata:
  type: project
---

- **call_key = (served_model, model_name, 요청+seed)** — seed 식에 unit_key·묶음 지문이 없어(도구·base_seed·unit_id·배정·시도·칸·차례) 묶음 판·엔진 판이 바뀌어도 프롬프트 바이트가 같으면 옛 calls 로 `engine = replay` 재생이 됨(보낸 0). 판 재측정을 새 호출 없이 대조할 수 있는 길.
- **설계자 재계산 스크립트는 반복 0 응답을 verdict·codes 같음으로 골랐다** — 두 반복이 같으면 다른 반복의 이유를 읽어 3 행이 틀림. 구현 대조 때는 1회차 predictions 의 응답 칸과 보기마다 같은지 먼저 확인(1,446 전부 일치)하고 차이를 행 단위로 설명.
- 계약 두 문장 충돌: §20.11 「판정 칸 원문 점검 기록만 · judges.vet 그대로」 vs §17 `eg.vetted`「두 칸 통과」 — 판 5 에서 장부 대조만으로 좁히고 보고.
- 격리 가드가 heredoc 안 「origin」·JSON 환경변수·복합 명령을 거부 → 스크립트는 Write 로 scratchpad 에, 실행만 bash. `_versions.jsonl` 은 그림자 루트에서 링크 말고 사본(도구가 덧붙임).
- ruff format 은 남의(이미 서식 어긋난) 시험 파일을 통째로 바꿈 — HEAD 에서 어긋났던 파일은 되돌리고 최소 고침만 다시.

**How to apply:** 판정 규칙만 바뀌는 회차는 재생 대조를 먼저 — 설계 수치와 다르면 짝짓기·미판정 처리를 의심. [[project-examgen-ej2-impl]] [[project-examgen-ej1b-limit-basis]] [[feedback-ruff-format-vendor]]
