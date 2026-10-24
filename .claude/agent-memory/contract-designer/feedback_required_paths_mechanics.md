---
name: feedback-required-paths-mechanics
description: inputs.required_artifact_paths 를 채울 때의 기계적 제약 — 상류가 그 경로를 문자열 그대로 outputs 에 선언해야 하고, 와일드카드는 두 검사가 다른 답을 하며, produces 는 닫힌 enum 이다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

`inputs.required_artifact_paths` 로 인터페이스를 경로까지 못박으려 할 때 걸리는 것들.
**셋 다 2026-08-30 에 실물로 확인했다.**

- **상류가 그 경로를 `outputs[].path` 에 «문자열 그대로» 선언해 두지 않으면 로드가 거부된다.**
  `dsm_core/graph.py#_validate_handover` 는 `produced` 딕셔너리에 **정확히 같은 키**가
  있는지만 본다 — 접두 포함(`raw/` 가 `raw/x/y.jsonl` 을 덮는다)이 **아니다.**
  「아무도 만들지 않는 입력」이 그 메시지다. **고칠 자리는 하류가 아니라 상류 선언이다.**
  (이 검사가 옳게 걸렸다: s01 이 `raw/<sid>/aligned.jsonl` 을 실제로 내면서 선언한 적이 없었다.)

- **와일드카드(`raw/*/aligned.jsonl`)로 적지 마라 — 두 검사가 서로 다른 답을 한다.**
  인계 검사는 문자열 대조라 통과하는데, 상류가 **부분 실행**일 때 준비 판정이 쓰는
  `dsm_core/artifacts.py#path_unmet` 은 `artifacts_root()/rel` 의 **실제 존재**를 보므로
  「없다」가 된다. 게다가 **상류가 완결이면 `dep_status` 가 경로 검사에 닿기도 전에
  ready 를 돌려주어**(`left` 가 비면 즉시 True) 거짓 READY 로 보인다 — 실측했다.

- **`outputs[].produces` 는 닫힌 enum 이다.**
  `contracts/stage.schema.json#properties.outputs.items.oneOf[1].properties.produces`
  (jsonl·json·parquet·arrow·index·checkpoint·markdown·tex·pdf·dir)이고
  `dsm_core/graph.py#_validate_schema` 가 **로드마다** 강제한다(값을 바꿔 넣으니 거부됐다).
  형식이 둘 섞인 트리를 `dir` 로 뭉개면 「모른다」가 되어 하류가 입력을 짜는 근거가 사라진다 —
  **경로를 갈라 따로 선언하는 편이 낫다.** `raw/manifest.jsonl`·`raw/audit/`·`raw/cards/` 가
  이미 `raw/` 아래인데 따로 서 있다(그 파일 자신의 규약).

- **경로를 새로 선언했으면 그것을 만드는 단위의 `units[].outputs` 에도 적어라**(D-0078).
  안 적으면 `path_owners` 가 비어 진단이 「없다」에서 멈춘다 — 적으면
  「만드는 단위 미완: <unit>」까지 말해 준다.

- **★ 「선언을 고쳐도 STALE 이 안 는다」고 쓰지 마라 — 반만 맞다.**
  `stage.yaml` 은 **자기** `current_inputs` 에는 안 들어가지만
  `dsm_core/runner.py#config_hash` 가 `stage.decl` 을 해싱하고, **하류**의
  `current_inputs` 는 상류 manifest 의 `config_hash` 를 읽는다 —
  **상류가 다음 manifest 를 쓰는 순간 하류 전부가 「입력 변경」으로 뒤집힌다.**
  고친 직후 `dsm status` 가 조용한 것은 옛 `config_hash` 가 남아 있어서일 뿐이다.
  (2026-08-30 에 내가 「늘지 않는 것을 status 로 확인했다」고 설계에 적었다가
  `contract-auditor` 에게 잡혔다. **도구 동작을 주장할 때는 status 출력이 아니라
  코드를 읽어라.**) 뒤집히는 것 자체는 옳다 — 하류가 읽는 인터페이스가 바뀌었으니까.

**Why:** 2026-08-30, 판례 채널 본문 토큰의 큰 몫이 정제 밖에 있었다. 원인이
「s01 이 `aligned.jsonl` 을 내는데 선언은 `raw/`(markdown) 하나였고 s02 설계도
「입력은 전부 markdown」(D-0050)이라 **양쪽 선언이 서로를 반박하지 않았다**」였다.
경로를 못박으려다 위 셋을 순서대로 밟았다.

**How to apply:** 인터페이스를 경로로 못박을 때. 고친 뒤 확인은
[[feedback-verify-baseline]] 의 셋. 관련: [[feedback-output-record-design]] · [[feedback-adding-a-stage]]
