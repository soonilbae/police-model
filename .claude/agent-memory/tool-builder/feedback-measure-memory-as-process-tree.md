---
name: feedback-measure-memory-as-process-tree
description: 자원 표의 메모리는 /usr/bin/time 최대 RSS(가장 큰 프로세스 하나)가 아니라 프로세스 나무 PSS 합으로 재라 — 워커형 단계는 10배 넘게 차이 난다
metadata:
  type: feedback
---

멀티프로세스 도구의 「최대 메모리」는 `/usr/bin/time -v` 의 Maximum RSS(가장 큰 단일 프로세스)로 적지 말고, 본 프로세스 + 워커 나무의
PSS 합을 1초마다 표집해 최댓값을 적는다(스크립트 예: scripts/research/2026-10-16_ingest_regen6/rss_sampler.py). 「워커를 줄이면 메모리가 준다」 같은 안내도
한 번 재 보고 적는다.

**Why:** 2026-10-16 ingest 재생성 — 판례는 time 의 최대 RSS 0.8 GB 인데 나무 PSS 합은 18.9 GB(워커 16), 워커 4 로 6.0 GB.
반대로 016 은 16.2 GB 가 본 프로세스(QA 병합)라 워커를 줄여도 16.5 GB 그대로였다. 짐작으로 적었으면 둘 다 틀렸다.
덤: `pkill -f <스크립트 이름>` 은 그 이름이 명령 줄에 든 자기 쉘도 죽인다(끝 코드 144) — pgrep -af 로 pid 를 골라라.

**How to apply:** README 자원 표·운영 안내에 메모리 수치를 적을 때. 관련: [[feedback-suspect-your-own-metric]] · [[feedback-independent-ruler-before-done]]

추가(2026-10-23 hwp2md 파일럿 ㉠): 표집기에 넘길 pid 를 `pgrep -f "<명령 일부>" | head -1` 로 잡으면 그 명령 줄을 품은 바깥 셸이 먼저 걸린다 — 표집기가 셸을 지켜보며 끝나지 않고 남았다(값은 셸 나무 합이라 쓸 만했지만). `$!` 로 띄운 그 프로세스의 pid 를 넘기고, 끝나면 표집기가 남지 않았는지 `ps` 로 본다.
