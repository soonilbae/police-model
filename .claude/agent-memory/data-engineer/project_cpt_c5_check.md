---
name: cpt-c5-check
description: cpt 구현 회차 C5(망각·개발 기출 경보·점검 ⑤b) 독립 재계산 — 전부 일치, 어긋남은 안내 문구·분할 world 1 한계·preflight 낭비, 스크립트 위치
metadata:
  type: project
---

2026-11-21 cpt C5 검증. 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/c5/de/`: `de1.py <de_world> <태그>`(init·지점 가중치 독립 채점 + 구간 정확 재현, `--` 없이 전부), `de5.py`(⑤b — 보기마다 따로 채점 대 ref), `de6.py`(fa-stop 대 fa-off 바이트), `de8.py`(멈춘 run `_partial/probe` 고른 보기로 경보 재판정), `de9.py`(numpy 구간 폭 확인). 실행 `CUDA_VISIBLE_DEVICES= envs/train-hf/bin/python -I`. Bash 에서 `python3 - <<E` 같은 복합 명령은 worktree 격리 거부 → Write 로 파일 만들어 실행.

- 통과: 지점 목록·경보 평균(in_alarm_avg 단순 평균)·drop·구간(씨앗 sha256("cpt-watch-1|부분|토큰") 앞 8바이트 big-endian, random.choices — 독립 구현이 소수점 끝까지 일치)·개발 기출 diff·ci(group_id)·⑤b(일치 0.9451219512195121·평균 차 5.208333333333326 정확히 재현)·fa-stop 인정 이어 간 trace·points 바이트 = fa-off.
- m-fsdp 는 FSDP 엔진 world=1(2 순위 분할 아님). m-single 지점 64 는 내보낸 bf16 가중치 독립 채점이 measure 와 1줄 다름(마진 <1e-3, 평균 1.04%p) — 내보내기 반올림 vs 학습 중 값. train-state 는 파이썬 난수 상태·걸음 시간 때문에 원래 실행마다 다름(경보 무관).
- 어긋남(사소): domain_message 가 구간 수준 「95%」 고정(ci_level 바꾸면 거짓), 「순위 0:」·forgetting_watch 영문 이름·float 16자리가 사람 문구에 섞임, measures_meaning 「(판 3 C5)」 회차 이름, by_bench.diff_pp 부호(음수=하락) 대 drop_pp(양수=하락) 반대, avg_diff_pp -0.0, pf5b-bad 는 ⑤b 실패를 알고도 13걸음 짧은 학습 뒤 거부(약 19초 낭비·_partial 에 가중치 남음), 세 번째 run 의 logs/watch.json 은 재사용한 앞 지점 시간이 빠짐.
- 못 본 것: 2 순위 이상 분할 채점, 영역 없는 probe(domain 부분 없음) measure 꼴, train 명령 measure null(산출 재료 없음).
