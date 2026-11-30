---
name: baseline-from-archive
description: 고치기 전 시험 기준선은 git archive HEAD 사본에서 돌려라 — 작업 사본에서 백그라운드로 돌리며 소스를 고치면 하위 프로세스가 새 코드를 읽어 기준선이 오염됨
metadata:
  type: feedback
---

고치기 전 시험 기준선(「기존 실패 N 건 — 전후 같음」 확인용)은 `git archive -o work/<회차>/tmp/base.tar HEAD` 를 work 아래에 풀어 그 사본의 PYTHONPATH 로 돌린다. 같은 사본으로 MX-G4 꼴 전후 산출 해시 대조도 한다.

**Why:** SFT-impl-B(2026-11-30) 에서 mix 전체 시험을 작업 사본에서 백그라운드로 돌려 두고 sftmix 를 고쳤더니, 시험이 하위 프로세스(`python -m pmodel_mix`)로 도구를 띄우는 탓에 중간부터 새 코드를 읽어 실패 6 건(실제 기준은 3 건)이 나왔다. 또 기본 addopts 가 slow 를 빼므로 `-m "not gpu and not network"` 를 줘야 브리프의 기존 실패 목록과 맞는다.

**How to apply:** 기준선을 돌리는 동안에는 그 소스를 고치지 않거나, 처음부터 archive 사본에서 돌린다. 고친 뒤 전체 시험을 돌릴 때도 끝날 때까지 src 를 건드리지 않는다(문서·스크립트만).

관련: [[negative-control]] [[sandbox-not-real-root]]
