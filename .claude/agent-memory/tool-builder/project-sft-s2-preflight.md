---
name: project-sft-s2-preflight
description: sft S2(preflight·어휘 포함 D2-0604 ①): 점검 측정은 엔진 첫 걸음 전 훅·재개 걸음 k 는 최근 둘 정리를 피해 고름·cpt forget 사본 대조법·importlib 로 읽은 dataclass 모듈은 sys.modules 등록 필요·없음 칸 통과 결함
metadata:
  type: project
---

sft 구현 회차 S2(2026-11-21, docs/tools/sft.md §27).

**알아낸 것:**
- 어휘 포함(D2-0604 ① (a)): Qwen3 4B·8B·14B 기반 151,665 ⊂ 지시 151,669, 더한 넷 151665~151668 < vocab_size 151,936. 포함 검사 하나로 실제 짝이 통과 — S1 의 「실제 쌍 거부」 시험을 뒤집고 종단 fixture 도 실제 기반 토크나이저로 바꿈(init 토크나이저는 학습에 안 쓰여 결과 불변).
- preflight 측정(② 기록마다 따로 ref 손실 · ③ 분포 격차 표본 · ⑨ 망각 채점)은 엔진 `_loop` 의 자기 점검 뒤·Checkpointer.restore 앞 훅(`_preflight_measures`) — spec 칸이 없으면 학습 명령은 그대로.
- ⑤ 재개 걸음: Checkpointer 는 resume_every 의 배수마다 쓰고 최근 둘만 남김 → k = n−3 은 n < 6 에서 상태 k 가 지워짐. n ≥ 6 이면 n−3, 아니면 ⌈n/2⌉.
- 공용 엔진 tr-2: cpt forget.py 를 사본으로 옮길 때 read_probe(도구 runtime 의존)만 뺌 → ruff format 이 빈 줄을 접어 정규식 대조가 깨짐. 시험은 `def read_probe(` ~ `def _int_list(` 를 잘라 본문 비교. cpt 모듈을 importlib 로 읽을 때 dataclass 가 있으면 `sys.modules[name] = mod` 먼저.
- data-engineer 가 잡은 문: 판정이 없는 칸을 0/null 로 읽어 통과(① too_long_share 없음 · equipment 칸 빠짐이 lora null 과 같음) — 「k not in got」 로 셈. 새 판정 함수는 칸 없음 사례를 단위 시험에.
- 하네스: `cd … && cat >> f <<'EOF'` 는 어떤 때는 되고 어떤 때는 「너무 복잡」 거부 — 시험 파일 덧붙임은 Edit 도구로.

**How to apply:** S3(LoRA)는 ⑧ 자리(preflight.judge c8 · _command_fit)와 MFU 식(4P+6P_a)을 채움, S4 는 train 의 probe(_command_fit 의 not_implemented 풀기)·alarm_points(plan.json alarm_points null 자리). [[project-sft-s1-build]] [[project-cpt-c4-preflight]]
