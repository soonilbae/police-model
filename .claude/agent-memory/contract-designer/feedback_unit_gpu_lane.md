---
name: feedback-unit-gpu-lane
description: 단위 수준 gpu 가 실행 줄을 가른다 — 스테이지 수준 gpu 는 상속되지 않고, 애매하면 true 가 안전한 쪽이다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

**단위에 `gpu:` 를 적는 것은 서술이 아니라 스케줄 지시다.** 실행기는 한 물결(`after` 로 서로를 안 기다리는 단위 묶음)을 CPU 줄(폭 = `retry_policy.yaml#concurrency`)과 **GPU 줄(폭 1)** 로 갈라 겹쳐 돈다. 줄을 가르는 근거는 **단위 수준 `gpu` 하나뿐이고 스테이지 수준 `gpu: true` 는 상속되지 않는다.**

**Why:** 2026-08-28 UX 검토 [8]. 동시 실행이 켜진 뒤(D-0165) `s09_pretrain` 의 `phase1`·`ablation` 이 **둘 다 CPT 학습인데 둘 다 `after: [pilot_v0]`** 이라 같은 물결이었고, 단위에 `gpu` 가 없어 CPU 줄로 분류돼 **학습 둘이 같은 장치에 동시에 올라갈 참**이었다. 스테이지 수준에는 `gpu: true` 가 있었다 — 그것이 막아 주지 않는다.

**How to apply:**
- 단위를 새로 만들거나 물결이 바뀌면 **그 스테이지의 모든 단위**에 대해 "카드를 쓰나"를 다시 판정한다. 근거는 `budgets.yaml#reference.stage_gpu_hours_estimate` 의 breakdown · `SP*/PRD.md` · 단위 `what`/`note`.
- **애매하면 `true`.** 잘못 CPU 로 두면 OOM 이거나 처리량 측정이 틀리고(예: vLLM 처리량을 재는 단위는 장치를 나눠 쓰면 값 자체가 틀린다), 잘못 GPU 로 두면 줄을 설 뿐이다 — 대칭이 아니다. 보수적으로 둔 자리는 `note` 에 그렇게 적는다.
- **예산 breakdown 에 칸이 없다고 CPU 가 아니다.** `s07_screen.b1_feasibility` 는 breakdown 에 항목이 없지만 PRD §B1.5 가 "학습 seq 에서 OOM 없이 도는가 · 실측 처리량"이라 실제로 카드를 쓴다.
- **스테이지 수준 `gpu` 를 상속시키자는 안은 반대다** — `s01`·`s02`·`s04` 는 스테이지가 `gpu: true` 여도 GPU 단위가 하나뿐이라, 상속시키면 물결 7~8개짜리가 통째로 폭 1 줄에 서서 동시 실행이 사라진다. 대신 **로드 시점 검사**("스테이지 `gpu: true` 인데 GPU 단위 0" · "스테이지 `gpu: false` 인데 GPU 단위 있음")를 제안한다.
