---
name: project-ingest-v11-lock-and-index
description: ingest 판 11 구현에서 알게 된 것 — 승인 값은 같은 --out 의 표본만 인정, 색인은 job 으로 워커에 전달, 워커 수가 메모리 외삽을 바꿈
metadata:
  type: project
---

ingest 판 11(표본 전용 잠금·언어 물려받기·외삽 판 11)을 구현할 때 코드만 봐서는 안 보이던 것들.

- 승인(`full_run_approval`)은 **전체 실행과 같은 `--out`** 의 `ingest/<raw 이름>/<id12>` 표본만 인정한다(다른 out 의 표본은 「없음」). 합성 시험·드라이버는 표본과 전체를 같은 out 에서 돌려야 하고, 그 결과 한 이름 아래 산출물이 둘(표본·전체)이라 시험의 `_art` 는 resolved_config 의 `params.sample` 로 갈라 골라야 한다.
- Python 3.14 기본 시작 방식이 forkserver 라 모듈 전역을 워커가 못 물려받는다 → 언어 색인은 청크 job 에 실어 보내고(`lang_map`), 재개 서명(`sig_of`)에서는 뺀다(대신 `lang_sig`).
- `--workers` 에 따라 qa 외삽 메모리가 크게 다르다(smoltalk2 표본: 16 워커 11.8 GB 대 1 워커 5.5 GB — 지금 상주 메모리 증가분이 병합 시점에 달라서). 합격 기준 대조는 같은 워커 수로.
- sources.toml 에 `language_index` 를 풀면 spine 의 원천 표 strict 로드(`config.SOURCE_ENTRY_KEYS`)가 거부한다 — 배선을 풀기 전에 spine-builder 몫을 확인하거나 보고에 적는다.
- `git stash` 는 쓰지 마라(작업 트리 전체가 움직임). 린트 기준선 비교는 파일 목록으로.

**Why:** 이 회차에서 위 네 가지가 시험 실패·재작업으로 드러났다.
**How to apply:** 승인 장치·색인·외삽을 건드리는 다음 회차(spine 이 상태 파일을 읽는 회차 포함)에서 먼저 확인.
