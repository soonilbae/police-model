---
name: verify-own-test-harness-before-blaming-tool
description: 음성 대조가 이상한 결과를 내면 도구를 의심하기 전에 내가 만든 입력이 도구의 규약과 맞는지 먼저 확인하라
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

음성 대조·게이트 수동 평가에서 예상 밖의 실패가 나오면, **도구 결함이라고 결론짓기 전에 내가 넘긴 입력의 모양이 도구가 요구하는 모양인지** 소스에서 확인하라.

**Why:** 실제로 한 번 틀릴 뻔했다. `dsm gate g_acquire --measured` 에 `{"channel_body_tokens": {"law": 100}}` 를 넘겼더니 `식 평가 실패: unsupported operand type(s) for /: 'dict' and 'dict'` 가 나왔고, 나는 "`scope: per_channel` 을 평가기가 처리하지 못한다 — 계약이 이미 기록한 `registry_complete` 고장과 같은 부류가 재발했다"는 중대 결함으로 보고할 뻔했다. `dsm_core/gates.py#_scope_units` 를 읽어 보니 규약은 `measured["per_channel"] = {채널: {변수들}}` 였다 — **도구는 멀쩡했고 내 입력이 틀렸다.** 모양을 고쳐 다시 돌리니 세 규칙이 전부 정상 응답했다(registry 54→FAIL, 0→PASS, 격리 12.7%→FAIL, 채널 +50%→FAIL + 어긋난 채널 이름까지 지목).

**How to apply:** `--measured` 같은 인자를 쓸 때 **CLI 도움말 한 줄을 규약으로 믿지 마라** — 이 경우 도움말은 "측정값 JSON 경로"라고만 적혀 있어 컨테이너 모양을 알 수 없었다. 값을 넣기 전에 그 값을 읽는 함수(`_scope_units`·`_eval_rule` 류)를 직접 열어 기대 구조를 확인하라. 그리고 **거짓 양성 결함 보고는 비용이 크다** — 조율자가 "도구가 고장났다"고 올리면 사람이 tool-builder 를 부르고, 실제로는 고칠 것이 없다. 이 저장소가 겪은 "고장 난 게이트" 이력 때문에 그 방향의 확증 편향이 특히 강하다.

관련: [[verify-child-reports-yourself]] · [[negative-control-required]]
