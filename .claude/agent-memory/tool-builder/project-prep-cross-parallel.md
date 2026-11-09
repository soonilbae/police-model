---
name: project-prep-cross-parallel
description: prep cross 병렬화(2026-11-09) — 풀 크기 첫 map 에 고정되던 함정·이 기계 112 스레드=물리 56 코어라 36~58배가 상한·golden 은 master 코드로 먼저·워크트리에서 원래 실패하는 시험 목록·guard(difflib) 제곱 비용
metadata:
  type: project
---

prep `cross` 를 일꾼(fork) + 입력 순서 이어 읽기 + 부모 순차 적용으로 병렬화(브랜치 prep-cross-fast, 커밋 cf1357d, docs/tools/prep.md §21).

- **ProcessPoolExecutor 크기를 첫 `map` 의 조각 수로 정하면** 줄 수 세기(샤드 30개)가 풀을 30으로 못 박아 전 단계가 30 프로세스로 돎(처리량이 일꾼 56·112 에서 같게 나옴 → CPU 사용률(`top`)로 의심). 지금은 `need > size` 면 풀을 다시 만듦. 병렬이 안 늘면 먼저 `ps` 로 프로세스 수를 센다.
- 이 기계: 논리 112 = 물리 56×2, Xeon 6330 2.0GHz. 순수 파이썬 루프 처리량이 28→56 일꾼에서 안 늘고 112 에서 ×58. 전체 cross 합성 실측: 일꾼 14·28·56·108 → 167·97·73·63초. 메모리는 일꾼당 ≈70MB(PSS, D 단계 LRU 가 지배 — 예산을 줄여 19→7.5GB).
- **golden 은 고치기 전 master 코드로 먼저**(`tests/fixtures/make_cross_golden.py`) — 합성 세계는 `tests/cross_synth.py`. 소스를 고치는 동안 벤치를 돌리면 표본 승인(`full_run_approval`)의 소스 digest 가 어긋나 `full_run_not_approved`(벤치 스크립트는 표본을 매번 새로).
- 워크트리에서 **원래 실패**하는 시험(`work/`·`output/` 없음): test_h22_fixed60, test_prep_v2_dev::…overlap_list_and_exclude_docs, test_prep_v2_te_recipe pr59 셋, test_normalize_guard_r2 둘, 변이 pr28-regroup-ignores-author-key·pr32-created-docs·pr33-whole-input, pmodel-testing test_p1_close_te::test_cf1_… (base_model 키). `git stash -u` 로 master 에서도 실패함을 확인한 것.
- guard(`unmatched_max` = difflib)는 글 길이 제곱(2천자 10ms·3만자 1.4초). 가지치기(범위 ≤ 문턱 건너뛰기)는 같은 결과지만 첫 호출이 지배해 이득 없음. 서픽스 자동자로 정확 재구현은 짧은 글에서 오히려 느리고 동치 증명이 무거워 접음. 비용 큰 쌍부터 나눠 꼬리만 줄임.
- 정확 Jaccard 는 blake2b 64비트 집합 대신 조각 글 집합(충돌 없으면 같은 값, 10배 빠름) — 보고에 밝힘. numpy 는 prep 선언 의존이 아니라 선택(없으면 같은 결과 느림).
- 변이 시험(`test_prep_v2_te.py` MUTANTS)은 소스 글 앵커 — cross.py 구조를 바꾸면 slow 변이 14개를 꼭 돌려 앵커를 옮긴다.
