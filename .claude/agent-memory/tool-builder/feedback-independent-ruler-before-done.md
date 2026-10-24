---
name: feedback-independent-ruler-before-done
description: postcheck 가 통과해도 제품 코드를 import 하지 않는 독립 자(원천 한글·한자 수 vs 산출)로 보존을 재라 — 2026-10-15 ingest 에서 중첩 HTML 표 유실을 이것만 잡았다
metadata:
  type: feedback
---

산출 postcheck 가 전부 통과하고 두 번 실행 content_id 가 같아도 **내용 유실**은 못 잡는다(결정적으로 틀린 답도 재현된다).
완료 보고 전에 제품 코드를 import 하지 않는 짧은 독립 스크립트로 「원천의 한글·한자 글자 수 ≤ 산출 본문 + metadata 로 옮긴 것」을 레코드마다 잰다.

**Why:** 2026-10-15 ingest(admrul)에서 계약 검사 전부 PASS·재현 일치였는데, 이 자가 4레코드 1,671자 유실을 잡았다 —
`<table>…<table>…</table>…</table>` 를 비탐욕 정규식이 첫 `</table>` 에서 끊고 표 파서가 바깥 칸 글자를 덮어썼다.
같은 날 lint(B905)가 `zip()` 조용한 절단(부칙 배열 길이 불일치)도 잡았다.

**How to apply:** 텍스트를 바꾸는 도구(ingest·prep·pdf2md·hwp2md)를 만들 때마다. 자는 렌더가 더하지 않는 글자(한글·한자)만 센다 —
제목 반복·`[그림]` 처럼 렌더가 더하는 글자는 「산출 ≥ 원천」 방향이라 문제 없다. 손실 레코드는 전부 열어 원인을 본다.
2026-10-16 회차 3 에서도 같은 방법이 측정 결함을 잡았다: 016 NFC 분류가 698/698 로 대칭이라 의심해 원천을 독립으로 세니
879/804 — GFM 표 칸은 clean 의 NFC 단계 전에 떼어 NFC 하므로 변화가 metadata.nfc 에 안 잡혔다. 같은 회차에 html.parser 가
`;` 없는 참조(`R&D`)를 `&D;` 로 다시 지어 원천에 없는 글자를 더한 렌더 결함도 오프셋 재계산 실패 표본을 분류하다 찾음.
**측정값 쌍이 우연히 같거나 0/100% 면 렌더 정본 함수와 다른 손으로 원천을 다시 센다.**
관련: [[feedback-negative-control]] · [[feedback-suspect-your-own-metric]]
