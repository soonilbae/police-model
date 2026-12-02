---
name: vendor-hand-edit-needs-release
description: 공용 엔진(pmodel-train·gen·verify) 정본을 한 줄만 고쳐도 판 올림(release)+vendor sync 가 필요 — 사본을 손으로 고치면 머리 sha256·VENDORED.json 이 낡아 vendor check 실패
metadata:
  type: feedback
---
정본 `packages/pmodel-train` 등 공용 엔진의 `.py` 를 바꾸면(상수 한 줄이라도) `TRAIN_VERSION` 을 올리고 `python -m pmodel_gen.devtools vendor release --package train` → `vendor sync --tool cpt|sft --package train` → `vendor check`. 계약 판(contract_version)과 엔진 판(tr-N)은 별개 — 「판 안 정정」이어도 엔진 판은 오른다(release 는 같은 판에 다른 바이트를 거부).

**Why:** 2026-12-02 D2-0916 조율자가 TRAIN_BIG_FLIP_SHARE 를 사본 셋에 손으로 고쳐 커밋 → 사본 머리 sha256·VENDORED.json 불일치 4건. tr-10 로 올렸으나 사슬 v29 가 같은 코드로 도는 중이라 조율자가 되돌리라 함(판 번호가 manifest·대조 열쇠에 들어 점검·파일럿 판이 어긋날 수 있음) → 사본 대조 시험을 strict xfail 로 두고 다음 회차로. 엔진 판을 단언하는 시험(cpt c6·tr6, sft s3 의 VENDORED version)도 같이 고쳐야 함.

**How to apply:** 사슬이 그 도구로 돌고 있으면 판 올림 전에 조율자에게 먼저 묻는다. 엔진 사본 상수 변경 지시를 받으면 처음부터 판 올림까지 한 묶음으로 계획하고, 상수를 쓰는 경계 시험(cpt pt5·probe_precision_contract, sft s2 ⑨)을 grep 으로 찾는다. 기준선 시험 중 pkill -f 금지(자기 셸을 죽임) — PID 로 끈다.
