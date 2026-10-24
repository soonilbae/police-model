---
name: feedback-verify-relayed-numbers
description: 다른 에이전트가 계산해 온 수치는 계약 원문으로 재계산한 뒤에만 옮긴다 — 유도식의 차원(class 분할)을 빠뜨린 값이 실제로 두 번 돌았다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

**다른 에이전트(감사·조사)가 계산해 온 수치를 그대로 relay 하지 마라. 계약의 유도식 원문을 열어 직접 재계산한 뒤에 옮긴다.**

**Why:** 2026-08-25, `contract-auditor` 가 s01 추출 예산을 "약 379 GPU-h, 추정치 200 의 1.9배"라고 보고했고 내가 그대로 조율자에게 올렸다. 조율자는 그것을 계약 문제로 사람에게 올리려 했다. 실제 값은 **200.3 GPU-h — 추정치와 사실상 일치**였다. 원인은 `budgets.yaml#calibration.extraction.pdf_hybrid` 가 평평한 값이 아니라 **`table`(87.0s) 과 `image_only`(15.0s) 로 갈려 있는데** 감사가 hybrid 전량에 87.0 을 곱한 것이다. 유도식 `Σ(pages[track,class] × gpu_seconds_per_page[track,class])` 이 `class` 차원을 **이름으로 명시**하고 있었다.

**How to apply:** 예산·임계·규모 수치를 보고에 담기 전에 ① 유도식(`budget_policy.yaml#derivations`)의 **인덱스 차원을 전부** 확인하고 ② 단가 표를 `yaml.safe_load` 로 **펼쳐서** 중첩(class 분할)이 있는지 보고 ③ 그 다음에 계산한다. 단가 표를 `grep` 이나 `sed` 로 몇 줄만 보면 중첩이 안 보인다 — 이 사고가 정확히 그렇게 났다.

관련: [[feedback-verify-baseline]] (직접 뜬 기준선을 믿는다), [[feedback-design-doc-sync]].

## 수치만이 아니다 — **넘겨받은 `D-XXXX` 인용도 열어 본다**

2026-08-29, 과제 지시문에 적힌 «(D-0143 계열)» 을 그대로 설계 두 곳에 옮겼는데
그 레코드는 **s01 코드 40줄을 옮긴 결정**이었다. 되살린 표식과 아무 상관이 없다.
**ID 가 실재하므로 `grep` 검사는 통과한다** — 사람이 근거를 되짚을 때 엉뚱한
레코드를 열고, «그 규약을 세운 결정이 실은 없다»는 사실이 가려진다.

**적용:** 설계·선언에 `D-XXXX` 를 적기 전에
`python3 -c "import json; [print(json.loads(l)['id'], json.loads(l).get('decision','')[:120]) for l in open('contracts/decisions.jsonl')]" | grep D-0143`
로 **본문을 읽는다.** 맞는 레코드가 없으면 «결정 레코드가 없다»고 적는 것이
틀린 번호를 적는 것보다 낫다.
