---
name: project-respgen-qg-chunk-groups
description: 〔옛 — 2026-12-05 균등 묶음으로 바뀜, project-respgen-qg-balanced-runcost〕 respgen §35.21 qgen·qanswer 덩이 = 청크 단위(2026-12-04): 옛 256 덩이가 엔진 1개만 돌린 원인·씨앗 문안 충돌(§35.10 seed+번호 vs §35.21 청크 id)·가짜 엔진 *seed_echo
metadata:
  type: project
---

- 덩이 열쇠: qgen Req 에 `chunk` 칸(계획·생성·재풀이 모두 청크 id) → `qgrun.group_by_chunk`; qanswer 는 `selfrun.chunked_by(items, unit_of)`(meta.gen.unit_id). 덩이 안 배치 구성이 청크로만 정해져 엔진 수와 무관 — 실엔진(vLLM batch_invariant)에서도 바이트 불변 근거.
- 옛 256 덩이로 되돌리면 엔진 4 요청에도 `respgen.qgen.cost.engines` = 1 — D2-1114 증상 그대로 재현(음성 대조).
- 재풀이 씨앗은 §35.10 문안대로 seed + 시도 번호(`qgrun.solve_seed`) — §35.21 「씨앗은 청크 id 로」와 글자가 다름 → 보고만(바꾸면 골든·914ce 기동 점검과 바이트 갈림).
- 가짜 엔진 `*seed_echo`(판 문자열에 붙음): 재풀이 생각 칸 끝에 seed= — 엔진이 받은 씨앗을 산출에 드러냄. 씨앗을 엔진 자리에 묶는 음성 대조를 이것으로 잡음.
- GPU 초 = 엔진별 합(qgen: 뜬 뒤 run 끝까지 · qanswer: run_chunks `engine_seconds` 로 뜬 뒤 닫힐 때까지). meaning.py 와 tool.toml measure 주석은 toolspec 이 대조하지 않음 — 손으로 둘 다.
- 기준선 실패 2건(mix ndb.py 사본 지문 — test_copies_bytes_equal_mix_origin·test_toolspec_copies_match)은 이 회차 전부터.

[[feedback-contract-literal-over-interpretation]] [[feedback-negative-control]]
