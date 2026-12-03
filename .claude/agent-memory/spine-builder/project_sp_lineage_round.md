---
name: sp-lineage-round
description: SP-lineage(2026-12-03) status·decide 26~30분 병목 제거 회차 — 색인·장부 메모 설계, 실측 시운전 방법(snap 사본), 환경 함정
metadata:
  type: project
---

- 병목은 `registry.find_dir` 의 매 호출 glob(4만 번)이 1차, 2차는 장부 재파싱(`read` 수만 번 · event_id 해시)·`decisions.load` 전수 검사(4051회)·`aliases()` 재계산. 색인만 넣으면 status(blend_main) 172→8초지만 status 전체는 170초 → 장부 메모까지 넣어야 38초.
- 설계: 뿌리별 `_Idx`(id12→경로, 디렉터리 상태 sig, walks 메모). 못 찾음·사라진 후보·retired 맞음은 `_dir_sig`(이름 디렉터리 mtime+nlink) 재서 달라졌을 때만 재걷기, 맞는 쪽도 1초 1회 재기. 걸음 메모는 manifest 불변을 믿음(시험은 forget_index 로 비움). 장부·결정 장부는 (inode, size, mtime_ns) 가 같으면 메모 — **같은 크기·같은 mtime 틱(≈4ms) 안의 제자리 수정은 못 봄**(시험에서 크기 다르게 고칠 것).
- manifest.py 는 도구 `_vendor` 사본이라 건드리면 source_digest 가 바뀜 → 색인·훅은 registry·runner 에만(`_wait` 끝에 forget_index).
- 남은 병목: `manifest.tree_digest`(plan_stage 마다 도구 소스 해시, status 전체 중 약 1/3)·pyyaml 순수 파이썬 로드 5초 — 이번 범위 밖.
- 시운전: 진짜 output 은 변하므로(실행 중 run) before/after 바이트 대조가 안 맞음 → `output` 을 스냅숏(`_*` 는 복사, 산출물 id 디렉터리는 심볼릭 링크)으로 뜨고 pmodel.toml 의 output_dir 만 그곳으로 한 root 사본을 쓴다.
- 환경: worktree 에 .venv 없음 → 메인 `/home/police-model/.venv/bin/python` + PYTHONPATH(worktree src) 로 시험·실행(-I 는 PYTHONPATH 를 무시). `pkill -f <패턴>` 은 자기 명령줄에 걸려 자신을 죽임. `pmodel-testing` 의 fx 시험은 CPU 로 20분+ 걸림(실패 2건 test_fx1 은 before 도 동일 = 기존).
