---
name: p0-split-build
description: P0 spine S2 를 두 spine-builder 가 동시에 지을 때 생긴 함정 — 공통 자료형 자리 선점, 계약 문구가 회차 중 바뀜, 도메인 어휘 검사기가 계약 필드명(verdict)을 잡음, 줄 상한 공동 압박 (2026-10-22)
metadata:
  type: project
---

2026-10-22 P0 S2: S2-A(실행 쪽)·S2-B(장부 쪽) 가 같은 패키지를 동시에 지음.

- 공통 `Problem` 자리를 계약이 정하지 않아 S2-B 가 `errors.py` 에 먼저 넣고 진행 파일에 적음 → S2-A 가 그대로 씀. 다음에도 **공용 자료형은 착수 즉시 자리를 선점하고 진행 파일에 한 줄**.
- 계약(spine.md)이 회차 중 두 번 바뀜(14:54 재발급 `.used`, 15:00 gate_version 칸 목록·끝 코드 8). 조율자가 메시지로 통지함 — 스냅숏 diff 로 확인 후 반영.
- test-engineer 시험이 내 자료형 내부(`dataclasses.replace(gate, frozen=False)`)에 기대므로 dataclass 필드를 줄이면 깨진다 — 공개 자료형 모양은 줄 수 줄이기 대상에서 뺀다.
- `pmodel-testing` 도메인 어휘 목록에 `verdict` 가 있어 계약이 정한 필드명(gate_eval.verdict·GateResult.verdict·promote(verdict=))이 「도메인 어휘」로 걸림 → 계약 질문으로 보고.
- 줄 상한 6,000 은 두 builder 가 함께 압박함(한때 6,185). 모듈 예산을 넘기면 바로 조율자에게 수치로.

**Why:** 동시 구현에서는 「누가 무엇을 먼저 정했나」가 조용히 갈라진다.
**How to apply:** 착수 때 공용 자리·추가 키워드 인자를 진행 파일에 적고, 계약 통지가 오면 diff 로 바뀐 절만 다시 맞춘다. 음성 대조 하네스는 scratchpad `s2b/mut.py` 꼴(옛 문자열 1개 일치 검사 + 「끝 코드 1 + failed」만 잡힘).
