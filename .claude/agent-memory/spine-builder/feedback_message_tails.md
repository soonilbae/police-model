---
name: message-tails-sweep
description: spine 사용자 문구의 반말 「…다」 꼬리를 명사형으로 일괄 바꿀 때 — 문자열 토큰만 바꾸는 변환기 + 시험 단언 조각 원문 유지 목록 + 음성 대조 자리 확인 (2026-10-23 실측)
metadata:
  type: feedback
---

반말 꼬리 일괄 정리는 tokenize 로 문자열 토큰(STRING·FSTRING_MIDDLE, 독스트링 제외)만 바꾸는 변환기로 하고, 「마다·보다·이다」 같은 조사·서술격은 예외로 둔다(첫 판이 「타입마다→타입마」「보다 높다→보 높음」을 만들었다).
그다음 빠른 묶음을 돌려 **글자로 단언하는 시험**이 깨진 조각만 원문으로 되돌리고 「파일:줄 — 시험 이름」 목록으로 보고한다. 시험 말뭉치 grep 으로 미리 되돌리는 방식은 일반 구절(「이 없다」)까지 잡아 과하게 되돌린다 — 쓰지 않는다.
**음성 대조 돌연변이 자리**(test_p0_negative_controls.py·test_negative_controls.py 의 old 글자)도 문구라 바뀔 수 있다 — 끝에 AST 로 각 자리 개수를 이전과 비교(config.py 「근거는 basis 에 적는다」가 0 이 되어 되살림).

**Why:** 조율자가 「예외 없이 명사형」을 요구하지만 기존 시험·음성 대조가 옛 글자를 단언한다. 둘 다 지키려면 되돌린 자리를 목록으로 넘겨 test-engineer 가 구조 단언으로 바꾸게 해야 한다.
**How to apply:** scratchpad tails/noun.py·keep.py 꼴을 다시 쓴다. 관련 [[cli-screen-round]]
