---
name: project-qagen-v34-rule-cleanup
description: qagen 판 3.4(qk-10) 규칙 정리 — 반쯤 되돌리는 법(git apply -R 헌크 선택)·저장 기록 재생이 장부와 정확히 맞는 방법·기록만 규칙의 배선·삭제 규칙 0발동 확인법·하네스 제약
metadata:
  type: project
---

qagen 판 3.4(qakit qk-10, 2026-11-14, D2-0468 ⑤·D2-0469): 판 3.3 응용 변경(식별형·「또는」) 되돌림, 사건 수치 바꿈·질문-답 종류·일반 역할어·주제 이름 없음은 기록만, 0발동 둘 삭제, 통합 8, 서지 패턴 오탐 고침. 주제 이름은 조항 제목·숫자 머리글·정답 겹침을 안내에서 빼고 fact_preserve 전에 이름을 가림.

**Why:** 판 3.3 에서 통과가 326→271 로 줄었는데 원인은 되돌릴 응용 변경이 아니라 남기기로 한 주제 이름 안내의 부작용(이름 속 숫자·조항 제목)이었음.

**How to apply:**
- 반쯤 되돌릴 때는 `git diff <판 3.2> <판 3.3> -- 파일` 을 헌크로 쪼개 되돌릴 헌크만 `git apply -R --recount` (헌크 번호 고르는 스크립트를 /tmp 에 두고, 섞인 헌크는 손으로). 하네스가 `cd X && git ...`·`cd && python - <<E` 를 거부하므로 스크립트는 Write 로 파일에 두고 단독 실행.
- 파일럿 저장 기록 재생: units 장부 `slots[].attempts[0]` + calls 의 `gen` 칸 도구 호출 인수(question/statement)를 새 코드의 `plan_slots`+`text_checks` 로 → 옛 코드로 재생하면 장부 첫 C1 통과율(413/583=70.8%)이 **정확히** 재현돼 방법이 맞음을 증명. 같은 id 라도 꼴이 바뀐 자리는 재생에서 빼야(예전 글을 다른 꼴에 대면 거짓 탈락).
- 삭제 규칙 0발동 확인: 삭제한 규칙을 몽키패치로 되살린 계획과 새 계획의 자리 id 집합 비교(같음) — 두 조각 묶음 모두.
- 규칙을 껐을 때 총수가 3.2 와 같아지는지(부사 목록 55→83 + 명사구 검사 끔 → 723)로 「되돌림 = 판 3.2 동작」 확인.
- 기록만 배선: C1 은 `text_checks` info["recorded"], 자리는 `slot.extra["recorded"]` → `out.extra["recorded"]` → `gen.recorded`(GEN_KEYS_OPTIONAL) + measure `qagen.rules_recorded`(tool.toml → toolspec --sync-copies + ruff format). 선언된 check id 는 계약이라 합쳐도 id 는 남김(보고).
- 옛 시험 핀: 거름 이유 이름·판 번호·skill 판·PREC_TEXT fixture(판 3.3 이 경계어 문장을 넣었음 — 3.2 것으로 되돌림).
- 전체 시험 ≈165초, 실행 중 src·skills 편집 금지(시험이 skill 파일을 읽음). `-q -q` 는 요약 줄이 안 나옴.
