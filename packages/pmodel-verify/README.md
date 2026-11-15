# pmodel-verify — 검증기 정본

생성 검사(왕복 일치)·RL 보상·평가 채점이 **같이 쓰는 검증기**의 정본이다(설계 `docs/design/generation-engine.md` §E6, D2-0470 ④).
표준 라이브러리만 쓰고, 생성 엔진 판(`GENCORE_VERSION`)과 따로 판(`VERIFY_VERSION`, `vf-N`)을 둔다.

- 검증기는 `<이름>-<판>`(정수 판 — 동작을 바꾸면 **새 이름**으로 더함)으로 `REGISTRY` 에 올린다. `fn(answer, expected, args) -> VerifyResult{match, score, detail}`.
- 첫 등록 `qa-roundtrip-1` = 지금 qagen 의 왕복 일치 규칙(`qakit.roundtrip_match`)을 **동작 그대로** 옮긴 것(정규화 뒤 같음 · 구절 꼴 포함 관계 허용 · 객관식 보기 문자 · 참거짓 · 응용 예/아니오 · 목록).
- 쓰는 도구는 정본을 import 하지 않고 `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_verify/` **기계 사본**을 쓴다(동기화 명령 `python -m pmodel_gen.devtools vendor sync --tool <도구> --package verify`).
  사본은 머리 두 줄 + 원본 바이트이고 `VENDORED.json`·`RELEASES.json`(덧붙이기만)이 판을 대조한다. 판 고정 패키지 사본이라 정본보다 뒤처져도 된다(설계 §E7.1 〔GE9〕).
- `VerifierInfo.source_sha256` = 그 검증기를 정의한 파일의 **본문** sha256(사본의 머리 두 줄을 뺀 값 — 정본과 사본이 같은 값을 냄). 레코드 `verifier_ref`·`verifier_sha256` 에 남는다.
  판 vf-2(trainset 계약 §6.2 〔GE158〕): 모듈이 `DEPS`(기대는 패키지 안 모듈)를 선언하면 지문 = sha256(JSON{파일 이름: 본문 sha} — 정의 파일 + DEPS, 키 정렬) — 공용 정규화를 고치면 기대는 검증기 지문이 모두 바뀐다. `DEPS` 가 없으면 옛 식(`qa-roundtrip-1` 의 sha 불변).

## 판 vf-2 — 보상·채점 검증기(trainset 계약 판 1.1 §6)

| 검증기 | 갈래 | 판정 |
|---|---|---|
| `exact-1` | exact_match | 답 줄 정규화 뒤 같음 — 인수 `norm` ∈ text·number(`numnorm-1`)·article(`article-1`)·date(`datenorm-1`) |
| `set-f1-1` | set_f1 | 항목 열쇠 집합 F1(인수 `item` ∈ article·label·charge), match = F1 이 1 |
| `issue-1` | set_f1 | 「판단: 긍정|부정 / 참조조문: …」 — 판단이 틀리거나 둘 다면 0, 맞으면 참조조문 F1 |
| `mrc-1` | exact_match | 스팬 가운데 하나와 같음 · 답 없음이면 고정 문구 `abstain-1`(「답 없음」) |
| `mcq-1` | (보상 아님) | 보기 문자 하나 — 평가 채점·점검용 |
| `format-1` | (대조 갈래) | 대상 검증기의 꼴로 읽히면 1 — 형식 보상 대조 갈래 |

- 모든 보상·채점 검증기는 먼저 `answer_line.py`(`answer-line-1`)로 생각 구간(`<think>…</think>`)을 버리고 **마지막** `답:` 줄만 읽는다. 공용 정규화는 `norms.py`.
- 보상 갈래 별칭표 `ALIASES = {exact_match: [exact-1, mrc-1], set_f1: [set-f1-1, issue-1]}`(config 를 고치지 않음 — 엔진 설계 Q-E4 (가)).
- 사전 검증 셋: `probes/<검증기 이름의 - 를 _ 로>.py` 의 `PROBES`(정답·오답·경계·적대 각 10 이상 — 개발 시점의 검증 기준). `probes.run(ref, REGISTRY)` 가 돌린다. 셋이 `src` 아래 `.py` 라 사본·판 지문에 저절로 들고, 셋을 고치면 판을 올려야 한다.
- `qa-roundtrip-1` 의 셋은 동작을 **박제**한다 — 알려진 관대함(덧붙임 20 글자 안 포함 관계·응용 첫 낱말)과 알려진 결함(「참.」처럼 한 글자 + 마침표를 앞 번호표로 보고 지워 불일치)을 그대로 적었다. 고치려면 새 이름(`qa-roundtrip-2`).

```
PYTHONPATH=packages/pmodel-verify/src python -m pytest -q -p no:cacheprovider packages/pmodel-verify/tests
```
