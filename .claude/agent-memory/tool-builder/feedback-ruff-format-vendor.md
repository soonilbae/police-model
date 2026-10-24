---
name: feedback-ruff-format-vendor
description: tools/pdf2md/src 에 ruff format 을 통째로 돌리면 _vendor 사본(sha 헤더)이 재서식돼 spine 과 어긋난다 — 파일을 지정해 돌리고, 어긋났으면 헤더 2줄 + 원본으로 복원
metadata:
  type: feedback
---

`ruff format tools/pdf2md/src` 는 `_vendor/{keyindex,manifest,partial}.py`(헤더 2줄 + spine 원본 그대로)도 서식을 바꿔 동결 지문과 vendor 동일성 검사를 깬다.

**Why:** pdf2md 줄 경계 공백 수정(2026-10-23)에서 동결 v4 지문을 뜨기 전에야 발견 — 복원은 `헤더 2줄 + packages/pmodel-core/src/pmodel_core/<f>.py` 로 다시 쓰고 `pmodel_testing.vendor.check_vendored` 로 확인.

**How to apply:** 고친 파일만 지정해 format 한다. 동결 지문 전에 v3 와 diff 해서 바꾼 파일이 의도한 것뿐인지 본다.
