---
name: project-mix-v9-mxrw
description: mix 판 9 MX-rw(경찰 몫 전체 기준·sft-instruct-start·재작성 받기·되새김 0) — config 변경이 시험 재료를 HEAD 에서 깸·뜻 바뀜 골든 등가 증명·재작성 입력은 부모 records 로 거슬러·하네스 거부
metadata:
  type: project
---

mix 판 9 회차 MX-rw(2026-11-22, 커밋 4ceedbf). 회차 메모 mix.md §32.

- **config 값 변경이 시험 재료를 HEAD 에서 이미 깸**: cpt.replay_ratio 0.25→0.0(D2-0603) 뒤 blend_fixture 가 저장소 값을 읽어 기준 시험 5 실패(blend 4 + is_a 사본 1). 기준 시험부터 돌려 「내 탓 아님」을 먼저 확인 → 재료에 0.25 고정.
- **뜻을 바꾸는 판의 골든**: 경찰 하한 분모 도메인→전체. 같은 하한 건수가 되는 값(0.4×0.70=0.28)으로 옛 골든을 돌리면 레코드 바이트 같음 → 변화가 분모뿐임을 증명(골든 값 안 바꿈).
- 0.9 같은 큰 시험 값은 새 사전 검사(일반+경찰 ≤ 1)에 먼저 걸림 — 몫 미달 음성 대조는 합 ≤ 1 안에서.
- **재작성 산출(respgen)은 registry·text 부모가 없음** → 보존 목록·생산자 설정·record.lineage 는 manifest 부모 `records` 를 find_dir 로 찾아 그 manifest 로(시작 전·사후 둘 다). 철회 검사가 조상 manifest 를 찾으므로 가짜 모델 산출(checkpoint_hf)도 지어야 함.
- 생성 입력 기록엔 meta.rewrite 없음 — 산출 검사 시험은 meta.mix.input 으로 가를 것.
- 되새김 0 판정: 정제 manifest 에 원천 칸이 없어 문서를 읽으며(read_docs) 셈.
- 산출 이름은 소문자만(`sft-S` 는 ManifestError).
- fx3[ckpt]·[mix](test_fx_stage_isolation_te)는 HEAD 에서도 실패(재료 ingest raw_files 타입 없음) — 내 회차와 무관 확인법 = git archive 기준 트리에서 같은 시험.
- 하네스: python3 heredoc 안에 `for line in s.split` 같은 복잡한 글이 있으면 「worktree 밖 git」으로 거부 → 스크립트 파일로. `cd X && git -C $PWD` 꼴도 거부.
