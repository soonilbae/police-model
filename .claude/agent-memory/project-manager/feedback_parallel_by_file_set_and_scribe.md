---
name: parallel-by-file-set-and-scribe
description: 순서가 정해진 회차라도 뒤 단계 중 파일이 겹치지 않는 몫은 앞 단계와 병렬로 띄우고, 조율자 결정의 장부 기록은 쉬고 있는 contract-designer 에게 맡긴다
metadata:
  type: feedback
---

P0 spine 2회차(2026-10-23, 지시서 「1→2→3→4 순서, 앞이 끝나야 다음」)에서 1·2번(spine src·pmodel-testing·문구·docs)이 되돌림을 도는 동안 3번 중 파일이 겹치지 않는 몫(scripts/ci 검사기, scripts 머리줄·ruff, tools/ingest/tests·tests/ci 정리)을 먼저 띄웠고, 4번은 「읽기만 하는 실측·계획」을 먼저 돌린 뒤 시험 파일이 동결되자 적용했다. 겹치는 몫(packages 쪽 형식 정리·slow 표시)만 앞 단계 동결 뒤로 미뤘다. 전체 회차가 순차 대비 크게 줄었고 충돌 0.

**Why:** 지시서의 순서는 같은 파일을 두 손이 고치지 않게 하려는 것이지 손을 놀리라는 뜻이 아니다. 조율자는 docs·장부를 직접 쓰지 않으므로, 조율자 결정(형식 검사 범위·slow 나누기 등)은 쉬고 있는 contract-designer 를 SendMessage 로 깨워 「근거 = 내가 잰 값, 수치 복제 금지·출처만」으로 적게 하면 담당자가 남는다.

**How to apply:** 회차 시작 때 단계별로 「손댈 파일 집합」을 적고, 겹침이 없는 뒤 단계 몫은 앞 단계와 동시에 배분(프롬프트에 「이 파일들은 다른 손이 고치는 중 — 건드리지 마라」 명시). 실측·계획만 하는 몫은 언제든 병렬. 자식에게 「기다려라」고 시키면 끝나 버리니, 다음 판이 나오면 SendMessage 로 재개한다(작업 중인 자식에게 보낸 메시지는 다음 도구 호출 때 끼어 들어가 중간 지시로 쓸 수 있다). 관련: [[split-impl-by-module-set]] · [[freeze-before-verify]]
