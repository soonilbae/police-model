---
name: feedback-tool-input-unicode-escapes
description: 도구 입력의 \uXXXX 는 파일에 글자로 풀려 들어간다 — 정규식·제어문자 코드는 쓴 뒤 이스케이프가 살았는지 확인하라(pdf2md 2026-10-23)
metadata:
  type: feedback
---

Write·heredoc 으로 파이썬 소스를 쓸 때 문자열·정규식 안의 `\uXXXX`(4자리)는 **글자 그 자체로 풀려** 파일에 들어간다
(U+FFFE·U+E000 같은 비문자·사용자 정의 영역 글자가 소스에 박힘). `\U0010FFFF`(8자리)·`\x01` 은 살아남았다.
`\\u` 로 두 번 써야 파일에 `\u` 가 남는다.

**Why:** 2026-10-23 pdf2md triage.py·fake.py 의 census 정규식이 보이지 않는 글자로 바뀌어 있었다 — 동작은 같았지만 사람이 읽을 수
없고 편집 때 깨지기 쉬움. 소스 안 비인쇄 글자 검사(unicodedata Cn/Co/Cc/Cf)로 찾았다.

**How to apply:** 제어문자·비BMP·사용자 정의 영역을 다루는 코드를 쓴 뒤 `python3 -c` 로 소스의 Cn/Co/Cc/Cf 글자를 세어 0 인지 본다.
고칠 때는 짧은 파이썬 스크립트로 그 줄의 비ASCII 를 `'\\u%04x'` 로 바꾼다. 관련: [[feedback-independent-ruler-before-done]]
