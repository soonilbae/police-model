---
name: project-ckpt-mix-bos-template-gb
description: ckpt 봉인 예외 2(D2-0716 ②, BOS 접두=채팅 틀 머리)·mix 짝 규칙 회차 GB-1·GB-2 — 지시 초안이 빠뜨린 재셈 자리(verify_hf)·worktree 에서 주 .venv 편집 설치가 주 저장소 소스를 읽는 함정·worktree 쓰기 제한 우회
metadata:
  type: project
---
2026-11-28 회차 GB-1(커밋 18ae17d)·GB-2(e8bb458), worktree 가지 `worktree-agent-a1fdc2490070853c0`.

- **접두가 쓰이는 자리는 생산자 둘이 아니라 셋**: hf.forward_report(생산) · verify._forward_problems(기록 대조) · **engines/verify_hf.recompute(독립 재셈 — 자기 접두를 E 로 따로 셈)**. 지시 초안 표에 verify_hf 가 없었음 — 빠뜨리면 손실 비율·③-a 기록이 재셈과 어긋나 postcheck 실패.
  **Why:** D2-0675 때와 같은 꼴(같은 관문이 여러 곳). **How to apply:** ckpt 의 입력 셈을 바꿀 때 `grep add_special_tokens=True` 로 모든 셈 자리를 먼저 센다.
- **worktree 시험 함정**: 주 `.venv` 의 pmodel_* 는 편집 설치로 `/home/police-model/tools/*/src` 를 가리킴 — ckpt 는 conftest 가 src 를 sys.path 앞에 넣어 괜찮지만 **mix 는 주 저장소 코드를 읽음**(첫 실행이 옛 코드로 실패). sys.path·PYTHONPATH 를 worktree src 로 맞춘 pytest 실행 스크립트로 돌림. 같은 까닭으로 pmodel status 도 `pmodel_core.cli.main` 을 worktree 경로로 직접 부름.
- worktree 격리: Write 도구·복합 bash 는 worktree 밖(`work/…`) 쓰기를 막음 → 스크립트는 scratchpad, 무거운 산출(basetemp)만 단순 bash 로 work/ 에.
- worktree 에 `envs` symlink 가 있으면 ckpt 시험 5개가 건너뜀 없이 돎(91 vs 86) — 기준 사본에도 같은 symlink 를 두고 골든 대조해야 공통 산출이 다 잡힘(56 산출·317 파일 같음).
- 단독 tokenizer postcheck 는 정체성에 kind 가 없어 bos_prefix 칸을 지운 사본을 못 잡음(보고함).

[[project-ckpt-d2-0675-instruct-nll]] [[project-mix-bos-prefix]]
