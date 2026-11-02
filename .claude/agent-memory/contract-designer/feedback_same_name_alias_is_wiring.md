---
name: feedback-same-name-alias-is-wiring
description: 「새 판 산출을 X 에 배선하지 않는다」를 선언할 때 — 새 판이 옛 판과 같은 산출 이름을 쓰면 @approved 별칭이 옮겨 가 하류가 저절로 새 판을 읽는다
metadata:
  type: feedback
---
새 판 run 이 옛 판과 **같은 산출 이름**(예 prep 판 2 law run → `law-clean`)을 내면, 하류의 `art://prep/law-clean@approved` 는 새 판이 승인되는 순간 새 판을 가리킨다. 레시피에 새 간선이 없어도 사실상 배선이다.

**Why:** 2026-11-02 D2-0330 ① 「정제 판 2 산출을 derive·pbench·mix 에 배선하지 않음」을 문서에 넣고 grep 해 보니 derive_bench·derive_train·tiny_mix 가 같은 이름 @approved 로 이미 읽고 있었다(조율자 전제와 어긋남 — 보고로 올림).

**How to apply:** 「배선 안 함」 문구를 넣을 때 레시피 간선뿐 아니라 산출 이름 공유·별칭 이동을 확인한다. 막는 방법(내용 id 고정·새 이름·승인 순서 규칙)은 선택이 갈리므로 조율자에게 올린다. 관련 [[feedback-closure-edge-and-wiring-traps]].
