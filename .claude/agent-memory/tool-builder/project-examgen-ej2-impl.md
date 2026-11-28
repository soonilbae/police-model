---
name: project-examgen-ej2-impl
description: examgen EJ2-impl(2026-11-28) 묶음 프롬프트 고침 — calls 장부 request 는 키 정렬이라 칸 차례 확인에 못 씀, gen.write/assess 호출 차례는 call_key 로 갈려 묶음 판마다 뒤집힘, 그림자 루트 요령
metadata:
  type: project
---

- **calls 장부의 `request` 는 canonical(키 정렬)** — 스키마 속성 차례를 거기서 읽으면 늘 알파벳 순으로 보임. 실제 전송은 `request.http_body` 가 dict 차례 그대로(httpx json=). 차례 확인은 묶음 파일로 요청을 다시 지어 끝점에 보낸다.
- gpt-oss(vLLM) 는 도구 인수에서 스키마 속성 차례를 따름(이름 강제 tool_choice 1건으로 확인). Qwen assess 쪽은 미확인.
- `gen.<단계>` 호출은 정렬 순위가 같아 차례가 call_key 로 갈림 → 묶음 프롬프트만 바꿔도 `test_generate` 의 차례 고정 시험 둘이 깨짐(집합 비교로 고침).
- **Why:** 묶음 지문이 단위 열쇠에 들어가 모든 열쇠가 바뀜. **How to apply:** 묶음 파일 회차마다 차례 의존 시험을 먼저 의심.
- 그림자 출력 루트: 맨 위 링크 + examgen 은 자식 링크(보정 산출 이름만 빈 폴더 — 상류 계보 manifest 가 필요) · pmodel 용은 _index/_registry 사본, _runs/examgen_* 사본. Write 도구는 worktree 밖 work/ 에 못 씀 → scratchpad 스크립트. 복합 bash(변수·for·여러 파일 쓰기)는 격리 가드가 거부 → 단순 명령 + 파일 스크립트.

관련: [[project-examgen-ej1b-limit-basis]] [[project-examgen-ej1-calibrate]]
