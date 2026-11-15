---
name: project-judge-compare-round4
description: 판정 비교 회차 4(묶음 판 2.14·엔진 gc-8) — 변형을 판정 칸으로 옮길 때 loop 열쇠 삭제·가짜 엔진 단일 호출 점검표·관대 재생으로 판정 열쇠 대조·고친 규칙이 문답 single 을 adopt 로 뒤집음·새 파일럿 조각이 같은 표본
metadata:
  type: project
---

판정 방식 비교 회차 4(2026-11-15, D2-0486) 에서 배운 것.

- **묶음 `loop.<칸>.on` 자리에 false 를 직접 못 적는다**(`_LOOP_SLOT` 리터럴 거부). 판정 칸을 한 번 호출로 바꾸려면 `loop.judge` 열쇠를 지운다 — 그러면 `judge_max_model_calls` 가 묶음 참조에서 빠져 `param_refs` 시험이 깨진다(의도된 변화).
- **변형 → 판정 칸 이전은 파일 바이트 복사**(prompt.md → prompts/judge.user.txt, schema.json → schemas/judge.schema.json) + `plugins.context` 끝에 `rp.align`. 변형 경로는 묶음 context 뒤에 변형 context 를 더하므로 끝에 두면 같은 순서. 점검표는 머리 YAML 이 같아 그대로.
- **가짜 엔진은 단일 호출(response_format) 판정에 점검 목록을 안 채웠다** → 단위 줄 c2 에 `checklist` 가 없어 옛 시험 3건 KeyError. fake `_finish` 가 `response_format.json_schema`(name JudgeOut) 에서도 enum 을 읽게 고침(gc-8).
- **판정 열쇠 일치 확인법(원격 0)** — 엄격 replay 는 첫 판정에서 replay_miss 로 멈춤. `work/r4/tol_run.py` 꼴: 캐시 = 기준 장부 ∪ aligned 재판정 calls(gencheck.read_calls 감쌈), ReplayEngine.replay_only=False·chat 은 TransportFailure, `_call_uncached` 감싸 열쇠·적중을 jsonl 로. abort_after 를 크게. 결과 판정 249/249·생성 독립 호출 1,894/1,894. 망침은 채택 집합이 달라 단위가 바뀌므로 「같은 단위·같은 망친 글(후보 블록 sha)」로만 대조.
- **고친 채택 규칙(채택률 점 추정)이 문답 single 을 adopt 로 뒤집음**(−0.029979 ≥ −0.03, 결함률 +1.3%p) — 사람 결정 D2-0486 ②(기각, 단순 셈 5.1%→10.8%)와 어긋남. 결정 사안이라 보고만. **How to apply:** 규칙 고침이 이미 내린 사람 결정의 결론을 바꾸면 고친 표를 그대로 두고 조율자에게 선택지로 올린다.
- **새 통과분 라벨 판의 행을 rejudge 다시 안 돌리고 항목에 붙이려면** 감사 열쇠의 item_id 를 행 `origin.item_id` 로 실어야 한다(문답은 시트 글 ≠ 항목 글이라 (단위, 글 sha) 잇기 0/39). types.toml 기록 문안 추가는 보고 대상.
- **pilot-chunks@approved = v3 = 기준 장부와 같은 조각**이고 첫 시도 생성 요청이 바이트 같아 「새 표본 파일럿」이 사실상 같은 글을 다시 만든다 — 새 조각 표본은 레시피·config 결정(보고).
- 워크트리 `pmodel status` 전후 비교: HEAD 는 `git archive HEAD -o x.tar` → 풀어서 같은 pmodel.toml 두고 status. 엔진 사본이 바뀌면 그 도구의 모든 단계가 「코드 판 변경」으로 낡음.
