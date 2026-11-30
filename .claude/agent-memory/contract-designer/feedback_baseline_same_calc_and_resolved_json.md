---
name: feedback-baseline-same-calc-and-resolved-json
description: 탐침·후보를 기준점과 견주는 규칙을 짤 때 — 망각 문항 기준 점수는 감시 묶음과 문항 집합이 달라 같은 셈이 아니고, resolved_config 는 JSON 이라 yaml 로 읽으면 5e-05 가 글자가 된다
metadata:
  type: feedback
---
설계 문구 「0 지점 비교값 = forgetting_probe base 기준 점수」 를 믿지 말고 산출을 열어 문항 수를 맞댄다. 감시 묶음(watch-suite-*, 규칙 ws-1)은 망각 문항(fp-1) 벤치의 부분집합 + HAE-RAE 질문 글 자름이라 수가 다르다(2,587/2,574 · 1,648/1,610 · 1,530/1,413 · 1,806/1,775). 개발 기출 299 만 두 산출이 같다. 같은 셈 기준점 = 기반 모델 `evaluate` 같은 묶음 run(감시 넷은 2026-11-29 기준 레시피에 없음 → base_lr0_* 넷 배선 제안).

**Why:** 2026-11-29 LR-select 회차(D2-0820) — 2%p 경계 규칙에 집합 차이가 끼면 자동 선택이 틀린다. 그리고 첫 자기 시험이 cpt resolved_config 의 `"lr_peak": 5e-05` 를 yaml.safe_load 가 문자열로 읽어 모두 실패.

**How to apply:** 기준 대비 규칙은 대조 칸(묶음 content_id·harness·render·n·position·scoring·engine·condition·모델 = init)을 기계로 맞대고 어긋나면 멈추게 한다. resolved_config.yaml 은 `#` 줄 빼고 json.loads 먼저. 운영 스크립트 선례 scripts/ops/select_lr_gemma.py(cpt.md §15.41). [[feedback_prep_branch_key_dump]]
