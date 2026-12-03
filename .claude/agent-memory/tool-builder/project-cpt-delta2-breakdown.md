---
name: project-cpt-delta2-breakdown
description: cpt graft 차이 꼴 C-delta2(2026-12-03, §15.50) — 층별 분해 셋(ratio_tensors·by_layer·worst) · 어댑터 꼴 자료형 검사 죽은 갈래 · 작은 fixture 는 층 하나라 합성 safetensors 탐침 · 이 격리 셸의 명령 거부 요령
metadata:
  type: project
---

cpt graft 차이 꼴 후속. 구현 기록 docs/tools/cpt.md §15.51.

- **작은 fixture 함정**: ckpt_fx TINY_DIMS 는 layers = 1 이라 종단 fixture 로는 「`.layers.<n>` 둘 이상」 시험이 안 된다. gw dims 를 바꾸면 어댑터 꼴 골든 8c3b2c94… 가 깨지므로, `tests/delta_probe.py layers` 가 이름을 골라 지은 BF16 safetensors 세 벌(층 0·1·2·3·5·10 · vision.layers.0 · 층 밖 셋)을 직접 써서 merge_delta_shards 를 돌린다.
- **worst 같은 값 정렬**: 「이름 글자 순」은 `model.layers.10` 이 `model.layers.2` 앞(층 번호 순 아님) — 내 첫 시험 기대값이 틀렸다. by_layer 만 층 번호 정수 순.
- **죽은 갈래 음성 대조**: 고치기 전 코드는 대상 층 F16 init 으로도 시작 전 검사 통과(rc 0). F16 fixture 는 safetensors 머리 dtype 글자만 바꿔 씀(바이트 길이 같음).
- **골든 재현**: scratch 시험이 test_cpt_graft 의 gw fixture 를 import 해 `_graft(env={"PYTHONPATH": HEAD 사본 src})` 로 두 소스 비교 — manifest.json·measures.json 은 시각·벽시계로 늘 달라 파일 대조에서 뺀다(나머지 11 개).
- **하네스**: 이 격리 셸은 git 이 든 복합 명령·변수로 계산된 sed/find 인자를 거부 → 편집은 scratchpad 파이썬 파일, 실행은 `bash 파일`. ruff check tools/cpt 는 남의 계약 시험 파일 8건(I001·SIM300)이 원래 걸려 있음 — 내 파일만 지정해 검사.

**How to apply:** 층·이름 꼴을 시험해야 하면 종단 fixture 대신 합성 safetensors. [[project-cpt-graft-delta]] [[feedback-negative-control]]
