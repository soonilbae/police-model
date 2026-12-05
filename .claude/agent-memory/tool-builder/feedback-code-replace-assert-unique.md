---
name: feedback-code-replace-assert-unique
description: 파이썬 str.replace(…, 1)로 코드를 고칠 때 앞뒤 문맥이 여러 클래스에 같은 꼴이면 엉뚱한 클래스에 들어간다 — count == 1 을 단언하고 클래스 머리까지 앵커로
metadata:
  type: feedback
---
코드 조각을 스크립트로 바꿔 넣을 때는 `assert s.count(old) == 1` 을 먼저 하고, 같은 꼴 메서드(예: `def mode(self): return self.profile.mode`)가 여러 클래스에 있으면 `class X` 머리 위치부터 찾아 그 뒤에서 바꾼다.

**Why:** R-thsplit 에서 `QanswerParams` 에 넣으려던 `srt_rule` 속성이 같은 `mode` 속성을 가진 `QverifyParams` 에 들어가, qanswer 골든 셋이 internal_error 로 실패했다(골든 대조가 잡음 — 시험보다 먼저).

**How to apply:** 여러 줄 치환 스크립트마다 유일성 단언 · 실패 시 클래스 앵커(`s.index('class X')` 뒤 `s.index(old, i)`) · 고친 뒤 `grep -n "def <새 이름>"` 으로 자리 확인.
