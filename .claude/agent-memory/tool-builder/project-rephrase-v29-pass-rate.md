---
name: project-rephrase-v29-pass-rate
description: rephrase 판 2.9 통과율 개선 — 저장 파일럿 재생법(호출 장부에서 시도 글 복원)·legal 인용+풀이 되풀이가 숫자·조건 탈락 주범·동그라미 수 NFKC 길이 불일치 버그·FakeEngine 판정 attempt 대역
metadata:
  type: project
---

- 저장 파일럿(output/rephrase/…/units + calls shard)에서 시도 글을 복원할 수 있다: calls 의 gen 호출 마지막 응답 tool_calls 인수 `text` → NFC·fix_fullwidth·clean_generated → `text_sha256` 로 대조(396 중 395 일치). 옛 factcheck 는 `git show HEAD:…/factcheck.py` 로 /tmp 에 떨궈 importlib 로 A/B(표준 라이브러리만이라 단독 임포트 됨).
- **법령 quoted_explain 의 숫자·조건 탈락 주범은 인용+풀이 되풀이**(같은 값·「제외」가 원문보다 많이 나옴, 숫자 탈락 29/97, 조건 10/20 시도). 가운데 해결 = 법령만 허용(값은 원문에 있으면 초과 허용, 조건은 2배까지).
- factcheck 구조 번호 버그: `_circled_spans` 이전 코드는 `len(text) == len(prep(text))` 일 때만 동그라미 수를 찾아 ⑩ 이상(NFKC 가 두 글자로 늘림)이 든 글은 통째로 값으로 셌다 — 글 전체 길이 비교로 위치를 가정하는 코드를 의심.
- `[N]` 대괄호는 판시 번호와 논문 인용 번호가 갈린다 — 줄머리·공백 둘·문장 끝 뒤에서만 구조 번호로(안 그러면 `[8]and` vs `[8] 또는` 불일치 회귀).
- 시험: FakeEngine 의 판정 호출은 attempt 가 항상 0(판정 프롬프트에 피드백 없음) → 판정 탈락 되돌림 시험용으로 gencore FakeEngine 에 `_c2_retried`(생성 요청에 「검수자가 다음 이유로 탈락」이 있으면 그 단위의 뒤 판정은 attempt 1) 추가 — knobs `judge: ["fail","pass"]`. gencore 를 고치면 qagen 사본 `cp` 후 두 도구 시험.
- 하네스가 복잡한 heredoc·`git` 이 든 긴 한 줄 명령을 거부한다 — python 스크립트는 파일로 쓰고, git 은 단순 명령으로 쪼갠다.
