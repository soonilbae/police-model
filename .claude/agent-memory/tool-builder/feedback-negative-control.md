---
name: feedback-negative-control
description: 게이트 PASS 만으로 완료가 아니다 — 일부러 망가뜨려 FAIL 하는지 보이고 되돌린 출력까지 보고에 넣는다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

게이트를 통과시켰다는 보고에는 **음성 대조**를 붙인다. 판정 논리를 일부러 망가뜨려
(예: `argmax` → `argmin`, 자산 파일 하나 치우기) 게이트가 **FAIL** 하는지 확인하고,
되돌린 뒤 다시 **PASS** 하는지 확인해 **양쪽 출력을 모두** 보고에 싣는다.

**Why:** 이 저장소가 반복해서 겪은 실패가 "조용히 틀린 답"이다 — 검사가 있으나 마나인데
PASS 가 뜨는 상태. `pipeline/selftest.sh` 의 머리말이 같은 말을 한다("동작한다"가 아니라
"안 될 때 잡힌다"를 본다). PASS 하나로는 검사가 실제로 무는지 알 수 없다.

**How to apply:** 스테이지 단위를 새로 세울 때마다. 게이트 규칙 하나마다 하나씩 —
규칙이 둘이면 대조도 둘이다. 되돌린 뒤 산출을 **재생성**해야 등록분(해시·code_sha256)이
디스크와 다시 맞는다. 되돌리기만 하고 재실행을 빠뜨리면 등록분이 무효인 채 남는다.

**게이트가 INDETERMINATE 인 스테이지에서도 음성 대조는 된다.** 산출을 다시 만들
필요 없이 **측정값 JSON 을 지어내** `dsm gate <이름> --measured <파일>` 로 세 갈래를
전부 보인다 — ① 기대값을 실측과 같게 → PASS ② 기대값을 어긋나게 → FAIL(어긋난
채널 이름까지) ③ 컨테이너를 빼거나 변수 이름을 옛것으로 → INDETERMINATE.
계약 파일은 건드리지 않는다. s01 에서 이 방법으로 세 규칙이 전부 무는 것을
확인했다(SP01_acquire/research/2026-08-24_s01_first_run.md §6.9).

같이 볼 것: [[feedback-report-dont-fix-contracts]]
