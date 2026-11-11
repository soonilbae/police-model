---
name: feedback_remote_endpoint_gen_contract
description: 원격 HTTP 끝점 생성 도구 계약(판 2, 2026-11-12)에서 확인한 spine 사실 — many 역할 이미 있음, pmodel.toml 모르는 키 거부, each_model use 닫힌 값, 회차 중 사람 지시 연속 도착
metadata:
  type: feedback
---

생성 도구 계약을 원격 끝점으로 바꿀 때 확인한 것(2026-11-12):
- `[[consumes]] many = true` 는 이미 있음(spine `spec.ConsumeDecl.many`, prep cross `cleans` 선례) — 「역할당 참조 하나」 전제로 고정 역할을 늘어놓지 말 것.
- 소비 역할 이름이 같은 도구의 산출 역할 이름과 같으면 spine 이 parent 를 못 풂 → 소비 쪽을 다른 이름(`arms`·`out`)으로.
- `pmodel.toml` 최상위 키는 `config.OTHER_KEYS = {recipe, hosts, images}` 밖이면 거부 → 끝점 표·env_file 은 spine 안건이 먼저.
- each_model `use` 는 `candidate|baseline|primary` 닫힌 값(eachmodel.USES) → 생성 모델용 `generator` 는 spine 안건. 등록부 이름 = 끝점 표 이름으로 두면 등록부 새 키가 필요 없음(ckpt ModelEntry 가 strict).
- `pmodel run --jobs N` 이 같은 단계 run 병렬 — 모델 갈래 병렬에 새 spine 일 없음.

**Why:** 한 회차 안에 조율자가 사람 지시를 두 번(병렬 파일럿·판정도 에이전트) 더 보냄 — 상태 기계·하네스 절을 한곳(generation-common)에 모아 두어 수정이 몇 군데로 끝났음.
**How to apply:** 생성 계약을 고칠 때 공통 문서 한 벌 + 도구 문서는 「다른 곳만」 원칙 유지. 위임 없음(D2-0347)이라 auditor 는 보고에 추천만 [[feedback_no_delegation_and_comment_only_config]].
