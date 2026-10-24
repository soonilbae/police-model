---
name: feedback-parallel-teams-shared-files
description: 두 계약 팀(pdf2md·hwp2md 등)이 같은 시각에 장부·open.md·config·types.toml·recipe.yaml 을 쓸 때 — 번호는 행을 쓰기 직전 grep, 공유 타입은 먼저 쓴 쪽 정의, 정의 한 줄씩 대조
metadata:
  type: feedback
---

2026-10-23 pdf2md 회차(게시판 24번)에서 hwp2md 팀이 동시에 돌았다. 작업 중에 D2-0172·0173·Q2-110·111 이 남에게 먼저 쓰였고, md_docs(types.toml)도 내가 쓰기 직전에 저쪽이 정의했다(지시서의 「수정 시각 확인」 규칙이 실제로 걸림).

**Why:** 문서 안에 번호를 먼저 적고 장부를 나중에 쓰면 번호를 다시 바꿔야 한다(문서 4곳 일괄 치환). 공유 타입을 먼저 쓴 쪽이 정하면 나머지는 그 정의에 맞추고 제안만 해야 한다.

**How to apply:**
- 장부·Q2 행을 **문서 작성보다 먼저** append 해서 번호를 잡고(쓰기 직전 `re.findall` 로 최대+1, assert), 그다음 문서에 그 번호를 적는다. 또는 문서엔 자리표시 후 일괄 치환하되 남의 행(같은 번호)은 건드리지 않게 「내가 쓴 줄만」 치환.
- 공유 타입(types.toml) 수정 직전 `stat` + 그 절 전문을 다시 읽는다. 남이 먼저 썼으면 제안 절(enum 추가·선택 필드 — 기존 레코드를 깨지 않음을 명시)로.
- 레시피 문법상 stage 하나 = tool 하나(recipe.py STAGE_KEYS) — 변환기 둘이 같은 단계 이름을 원하면 충돌, 조율자에게 올림.
- 남의 변경이 시험을 깨면(예: types.toml 주석의 분야 어휘 「조문」 → test_domain_vocab) 내 실패와 갈라 보고.
- 자리표시 행으로 번호를 잡아도 **남이 grep 없이 같은 번호를 뒤에 쓸 수 있다**(2026-10-24 spine 정리 회차: 내 D2-0222 자리표시 뒤에 사람 결정 행이 같은 번호로 붙음). 마지막 쓰기 직전에 `^| **D2-` 번호 중복을 다시 세고, 겹치면 남의 행은 두고 **내 행과 내 문서의 번호만** max+1 로 옮긴 뒤 보고에 적는다(지시서가 준 번호도 이미 쓰였을 수 있음 — 그때도 max+1).
- **Q2 번호도 같다**(2026-10-24 pdf2md 판 2): 시작 때 본 최대 Q2+1 을 문서에 9곳 적었는데 끝날 때 남이 그 번호(Q2-123)를 써서 일괄 치환. D2 만 자리표시로 잡지 말고 **Q2 행도 문서보다 먼저 append**.
관련: [[feedback-bulk-decision-rollout]], [[feedback-concurrent-implementer-reads-draft]]
