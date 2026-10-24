---
name: feedback-external-send-two-layers
description: 외부 API(프론티어 모델 등)로 문항을 보내는 선언을 만들 때 — config 허용 목록만으로는 열리지 않고 sources.toml cross_border_process(모든 원천 deny)가 둘째 층이다; 그리고 "되살림" 류 불리언을 켜면 대사용 표지가 사라지는지 본다
metadata:
  type: feedback
---

2026-10-24 D2-0207 ① 반영 때: 시연의 프론티어 모델 비교를 config `baseline.frontier`(enabled false·models []·allowed_benches 공개 벤치·send_sealed false)로 선언했지만, 실제 전송 권리는 sources.toml 의 `cross_border_process` 이고 D2-0112 ① 로 **모든 원천 deny**(적지 않음 = deny). 그래서 config 를 켜도 벤치 원천 행의 그 행위 값을 사람이 정하기 전에는 열리지 않는다 — 두 층을 문서·config 주석에 함께 적고 사람 질문으로 올렸다. 옛 키(`gemini_reference`)는 모델 이름이 든 키라 대체하고, 그 키를 부르던 문서(ingest.md §12.10.2)를 grep 으로 찾아 고쳤다.

같은 회차 H2: `convert.pdf_triage.revive_prior_ocr_only` 를 false→true(D2-0198 ③ 되살림)로 바꿨는데, 도구(triage.py)는 false 일 때만 옛 규칙·flag·measure 를 계산한다 → true 면 **되살린 파일 수가 산출물에 남지 않는다**. 값은 바꾸되 pdf2md.md §3.2.4 에 그 공백과 「표시만 하는 값」 판 올림 안건을 적고 보고했다. pdf2md 시험은 이 값을 config 에서 읽지 않아(base_params 가 null 고정) 깨지지 않았다.

**Why:** 허용 목록 키 하나로 외부 전송이 열린다고 쓰면 권리 층과 갈라진 선언이 된다. 불리언을 「켜는」 결정은 그 값에서만 계산되던 대사 기록을 조용히 없앨 수 있다.
**How to apply:** 외부로 무엇을 보내는 선언 → sources.toml 권리 행위와 맞대기. 도구가 읽는 불리언 값을 바꾸기 전 → 도구 코드에서 그 값의 각 분기가 무엇을 기록하는지 grep. 함께: [[feedback-filter-value-single-home]], [[feedback-audit-findings-vs-decisions]].
