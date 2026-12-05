---
name: project-respgen-thsplit-srt2
description: respgen R-thsplit(2026-12-05) srt-2·qa-ans-2 — 채택 함수가 lang·V2 를 먼저 봄(차례 5) · selfrw 산출엔 생성 장부 없음 → logs 장부 · 공유 레시피 파일이 다른 회차 커밋에 쓸려 들어감
metadata:
  type: project
---
R-thsplit(계약 §34.13, 구현 기록 respgen.md §43)에서 알게 된 것.

- **srj-1 accept_rejection·srw-3 accept 안에 이미 lang·V2 숨은 근거가 있다** — srt-2 의 「차례 8 lang」은 거의 안 걸리고 영어 A 는 차례 5 에서 lang. 시험 기대를 차례 8 로 잡았다가 틀림. 판정 차례 시험은 채택 함수 안 순서부터 읽어라.
- **selfrw 산출에는 생성 장부가 없다**(덩이 파일은 커밋 때 지움) — 계약이 「생성 장부로 재판정」을 요구하면 logs/ 에 장부를 써야 하고, `_commit` 은 logs 를 postcheck **뒤에** 쓰므로 장부는 `_srw_commit` 에서 미리 씀. 그래서 리뷰의 「기존 srt-1 장부 재판정」 대안은 불가였음.
- **골든 기준선**: `git archive HEAD` 사본 + 하위 프로세스는 src 인자, **본 프로세스 fixture import 는 PYTHONPATH=<사본 src>** 로 고정(안 하면 편집 중 작업 사본 모듈을 읽음). 골든 열 = compat_golden 여섯 + qg_compat_golden 셋(기본·--insp·--v2) + srt-1 생각 켬 종단 셋(scratchpad think_golden.py).
- **공유 파일(recipe.yaml)에 넣은 내 변경이 다른 회차(contract-designer) 커밋에 통째로 쓸려 들어감**(52c7a546) — 짝 설정 잎(sft.yaml)은 미커밋으로 남아 HEAD 가 잠시 어긋남. 보고에 커밋 행방을 적어라: `git log -S <식별자> -- <파일>`.
- 낡음 기준선은 HEAD worktree + 절대 경로 pmodel.toml(env_file 줄 뺌)로 `pmodel status --json` 을 떠서 run 별 대조(1258 vs 1259 — 새 run 하나만 차이). 약 10분.
- 하위 에이전트 금지 회차라 data-engineer·test-engineer·contract-auditor 는 보고로 요청.
[[project-respgen-srt-think]] [[feedback-baseline-from-archive]] [[feedback-negative-control]] [[feedback-code-replace-assert-unique]]
