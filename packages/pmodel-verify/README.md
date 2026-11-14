# pmodel-verify — 검증기 정본

생성 검사(왕복 일치)·RL 보상·평가 채점이 **같이 쓰는 검증기**의 정본이다(설계 `docs/design/generation-engine.md` §E6, D2-0470 ④).
표준 라이브러리만 쓰고, 생성 엔진 판(`GENCORE_VERSION`)과 따로 판(`VERIFY_VERSION`, `vf-N`)을 둔다.

- 검증기는 `<이름>-<판>`(정수 판 — 동작을 바꾸면 **새 이름**으로 더함)으로 `REGISTRY` 에 올린다. `fn(answer, expected, args) -> VerifyResult{match, score, detail}`.
- 첫 등록 `qa-roundtrip-1` = 지금 qagen 의 왕복 일치 규칙(`qakit.roundtrip_match`)을 **동작 그대로** 옮긴 것(정규화 뒤 같음 · 구절 꼴 포함 관계 허용 · 객관식 보기 문자 · 참거짓 · 응용 예/아니오 · 목록).
- 쓰는 도구는 정본을 import 하지 않고 `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_verify/` **기계 사본**을 쓴다(동기화 명령 `python -m pmodel_gen.devtools vendor sync --tool <도구> --package verify`).
  사본은 머리 두 줄 + 원본 바이트이고 `VENDORED.json`·`RELEASES.json`(덧붙이기만)이 판을 대조한다. 판 고정 패키지 사본이라 정본보다 뒤처져도 된다(설계 §E7.1 〔GE9〕).
- `VerifierInfo.source_sha256` = 그 검증기를 정의한 파일의 **본문** sha256(사본의 머리 두 줄을 뺀 값 — 정본과 사본이 같은 값을 냄). 레코드 `verifier_ref`·`verifier_sha256` 에 남는다.

```
PYTHONPATH=packages/pmodel-verify/src python -m pytest -q -p no:cacheprovider packages/pmodel-verify/tests
```
