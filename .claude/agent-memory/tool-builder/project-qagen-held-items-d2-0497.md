---
name: project-qagen-held-items-d2-0497
description: qagen 조항 단위 보존(D2-0497 ②, gc-10) — 기준 장부 3ca83 엄격 재생이 HEAD 에서 이미 실패(판 3.5)·fake 엔진 두 코드 대조로 요청 바이트 동등성 증명·표본에서도 전체 조각으로 판정 꼴·참거짓 balance_truth 가 자리 목록 따라 바뀜
metadata:
  type: project
---

2026-11-15 qagen 회차(sftgen D2-0494 이식).

- **기준 장부 `3ca83ba5252c` 엄격 재생(`test_replay_equivalence -m slow`)은 변경 전 HEAD 에서도 실패**: 판 3.5(묶음 3.6·주제 이름 안내 기본 끔) 뒤 요청이 달라짐(첫 어긋남 judge 호출 같음). confirm2 장부도 마찬가지. **How to apply:** 재생이 실패하면 먼저 HEAD 를 `git archive HEAD tools/qagen packages/pmodel-gen | tar -x -C /tmp/…` 로 뽑아 같은 재생을 돌려 전후 비교. pytest 는 `-m slow -k reproduces_it`(기본에 slow 제외라 `-k baseline_ledger` 는 deselected)·`-q` 한 번만(두 번이면 헤더 pluggy 메타 오류).
- **요청 바이트 동등성의 대체 증명**: `replay_diff.sandbox` + `run_replay` 를 쓰는 스크립트로 confirm2 resolved_config 의 params(engine=fake)를 두 코드 사본(HEAD 아카이브·워크트리)에 돌려 calls 의 (unit,cell,attempt,turn)→call_key 대조. 사본만 vendor 교체한 중간 사본(`/tmp/qa_a`)을 두면 엔진 효과와 도구 변경 효과가 따로 보임(엔진 동기화 단독 차이 0). 하네스가 heredoc+긴 연쇄 명령을 거부 → 스크립트는 Write 로 /tmp 에.
- **자리 목록이 늘면 생기는 정당한 차이**: `balance_truth`(참거짓 참·거짓 균형이 전체 자리에 걸쳐 배정 — 참거짓이 설정에 있으면 85 자리 요청이 바뀜)·`judge_probes` 망침 표본(채택 전체에서 고름, 64 중 5 바뀜). 현재 설정은 참거짓을 뺐으므로 자리 단위 호출 열쇠 차이 0.
- **표본(limit)이어도 판정 꼴은 `all_chunks` 로**: `plan_slots` 에 taken 만 넘기면 이어짐 조각이 앞 조각을 못 찾아 `unsure`. `_prepare` 가 `HM.held_view(held, all_chunks)` 를 넘기고 plan_slots 는 HeldView 를 그대로 받음.
- 레코드→조각: qagen 레코드 `meta.gen.unit_id` = 조각 id(자리 id 아님) — `_held_overlap` 이 이걸로 조각을 찾음. `state.all_chunks` 추가.
- `toolspec --sync-copies` 가 errors.py 를 ruff 로 통째 바꾸지는 않았지만 내가 ruff format 을 직접 돌리면 errors.py 223 줄이 바뀜 → `git checkout` 로 되돌리고 meaning.py 는 HEAD 사본에 새 줄 둘만 끼움(스크립트).
- 확인 표본 2 계획: 법령 층 자리 9→43, 전체 361→395, 보존 뺀 조각 41→22(조 18·불확실 2·판례 문서째 2), 보존 판정 걸린 자리 0.
