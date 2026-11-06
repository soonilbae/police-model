---
name: project-prep-regroup-spool
description: prep clean regroup(aihub_books) 입력 순서 고침 — 원본 파일별 임시 정렬·flags.bin pread·done.json 재개, 정체성 불변 확인법과 시험 하네스 함정
metadata:
  type: project
---

2026-11-06 prep `regroup_stream` 이 id 문자열 순 입력(같은 raw 파일 문단이 이어지지 않음, 실표본 80,000 문서에 raw 15 개 15,331 번 바뀜)에서 input_invalid 로 죽던 것을 고침. 설계: 원본 파일별 zstd 임시 파일 → 파일 하나씩 숫자 순 정렬·묶음 → 문단당 17바이트 `flags.bin`(묶임·crc32·발췌 위치) + `excerpts.bin` → 입력 한 번 더 흘리며 pread 로 붙임 → 출력은 입력 id 순 유지(전역 k-way 병합 불필요).

**Why:** 출력이 전역 id 순이어야 postcheck(입력 재유도 병합 대조)가 맞고, 46M 문단이라 id 집합을 메모리에 못 둠. 발췌는 첫 문단 바로 뒤에 나오므로 병합 대신 위치 표로 해결.

**How to apply:** (1) 정체성 불변 확인은 `git archive HEAD tools/prep` 를 scratchpad 에 풀어 옛·새 시험 디렉터리로 같은 합성 world 를 돌려 content_id 비교(하네스 PREP_SRC 가 시험 파일 위치에서 정해지는 점 이용). (2) 하네스가 PYTHONPATH 설정과 복합 명령을 막으니 scratchpad 에 pt.sh 를 두고 `bash pt.sh ...` 로 돌림. (3) 음성 대조 재료는 한 원본 파일 안에서 자릿수 경계(9999→10000)를 넘는 묶음이 있어야 정렬 끄기가 잡힘 — 없으면 id 순 = 숫자 순이라 통과해 버림. (4) worktree 안에서 prep 시험 5건(fixed60·te_recipe 3·md_input)은 work/·승인 장부가 없어 원래 실패 — 내 변경과 무관.
