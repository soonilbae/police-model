---
name: feedback-adding-a-stage
description: 스테이지를 새로 만들 때 선언 밖에서 걸리는 셋 — artifact.schema.json 의 stage enum(차단), 사용자 문서의 스테이지 수, 한 SP 에 스테이지 둘일 때의 번호
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

`pipeline/stages/<새 id>/stage.yaml` 을 만드는 것만으로는 서지 않는다. **선언 밖에서 셋이 걸린다.**

- **`contracts/artifact.schema.json#properties.stage.enum` 이 스테이지 id 를 열거한다.** 없으면 그래프·`status`·`plan` 은 멀쩡히 돌지만 **manifest 를 쓰는 순간** 죽는다 — `dsm dryrun` 이 새 스테이지 차례에서 `manifest 가 계약을 어긴다 ... is not one of [...]` 로 선다. 계약이라 내가 못 고친다. **계약 사본으로 증명하고 넘긴다**: `DSM_CONTRACTS_DIR=<사본>` + `DSM_STAGES_DIR=<사본>` + `DSM_ARTIFACT_ROOT=<임시>` 로 그 한 줄만 넣은 사본에서 dryrun 을 돌려 "이 한 줄이면 끝까지 이어진다"를 보고에 담는다. 진짜 산출을 건드리지 않으므로 s01 이 도는 중에도 안전하고, `--force` 를 쓸 이유가 없다.
- **`selftest.sh [8s]` 가 사용자 문서의 스테이지 수를 실제 개수와 대조한다.** `README.md`·`design_pipeline.md`·`pipeline/README.md`·`scenario_pipeline.md` 에서 **`16개 단계`뿐 아니라 `16단계를`(조사가 붙은 형태)** 도 걸린다 — 정규식이 `(\d+)\s*개?\s*(단계|스테이지|DAG)` 라 띄어쓰기가 없어도 잡는다. `grep "16개"` 만으로는 놓친다. **숫자만 세는 grep** 으로 훑어라.
- **한 SP 에 스테이지가 둘이면 "번호 = 위상 정렬 순서 = SP 번호"가 동시에 성립하지 않는다.** SP 번호를 택하고(재번호는 죽은 참조를 남긴 전례가 있다) 접미사 알파벳 순으로 정렬 순서를 맞춘다(`s13_authoring` < `s13_battery`). 다만 `topo_order` 는 id 정렬이라 **상류 없는 스테이지도 목록 중간에 찍힌다** — 착수 시점은 `dsm status` 의 READY 가 말한다. `s13_battery` 의 note 가 이미 "번호는 위상 정렬 라벨일 뿐"이라 적어 둔 선례가 있다.

**Why:** 2026-08-28 `s13_battery` 를 사람 저작분(`s13_authoring`)과 사례 결합분으로 가르면서 셋을 다 밟았다. enum 은 선언 검사를 **전부 통과한 뒤** 실행 단계에서 처음 드러나서, "선언이 섰다"와 "돌 수 있다"가 다르다는 것을 실물로 보여줬다.

**How to apply:** 새 스테이지를 만들 때. 고친 뒤 확인 셋은 [[feedback-verify-baseline]], 설계 문서 동기화는 [[feedback-design-doc-sync]].
