---
name: feedback-exam-gate-per-source-and-law-cap
description: 기출꼴 관문 실키·재검수 길을 짤 때 — 산출 measures 의 꼴별 행 수가 옛 판일 수 있음(장부 뒷 처분 먼저), 법령 규칙판 상한이 판례 문항 run 에 묶여 0 이 되는 숨은 막힘
metadata:
  type: feedback
---
원천마다 다른 사람 값(보류 꼴)은 원천별 잎으로 두고, 그 값을 고를 근거 수치는 **산출 measures 가 아니라 장부의 가장 늦은 처분부터** 확인한다.

**Why:** EX2-w(2026-11-28)에서 판례 시트 `643aef3c7d6b` measures(antonym 40·charge 80·neg_drop 80)로 보류 꼴을 [antonym] 으로 적었다가, 그 시트가 EX1e 전 판이고 D2-0708 이 판례 규칙판을 52 문항·55 행으로 줄였음을 늦게 찾아 [antonym, charge, neg_drop] 으로 고침. 같은 회차에 `trainset_exam_law` 의 `exam_case ← precedent-exam@approved` 때문에 판례 문항 0 이면 법령 상한 0 이 되는 막힘도 찾음(D2-0708 ① 「연동 풂」 처분이 배선 안 된 채 남아 있었음 — exam_case 는 도구 선택 입력이라 배선만으로 풂).

**How to apply:** 관문·재검수 경로를 적기 전에 ① 상류 산출 판이 마지막 규칙 회차 뒤인지(_versions.jsonl·장부) ② 문항 run 의 제어 입력(@approved)이 0 건이면 하류 상한이 0 이 되는지 ③ 「배선은 나중에」로 미룬 처분(장부 grep 「지금은 배선 그대로」)을 본다. 관련: [[feedback-sealed-inputs-and-self-ref-loops]] [[feedback-check-stage-refs-and-shared-config-subtree]]
