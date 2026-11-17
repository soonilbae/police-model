---
name: project-qagen-v37-answer-shape-refilter
description: qagen 판 3.7 사후 정답 검사·재거름(D2-0513) — C1 에 넣으면 요청 바이트가 바뀌는 이유·after_run 훅·replay 재거름엔 judge_probes 0·감사 표본 과적합(표본 10% vs 전체 1.5%)·실데이터 샌드박스 재생 법
metadata:
  type: project
---

2026-11-17 문답 대량 매뉴얼 감사 결함 12.5% 에 결정적 검사를 더하고 지난 산출을 원격 0 으로 다시 거른 회차.

- **새 검사는 C1 이 아니라 run 끝 훅(`GenTool.after_run` — qgchk.after_run = dedup → answer_shape)**: C1(text_checks·QG_IDS·checks.yaml)에 넣으면 고쳐 쓰기 요청이 생기고, 자기 점검 도구 `check_question`·판정 도구 `get_c1_results` 가 돌려주는 C1 표가 바뀌어 요청 바이트가 달라져 replay 가 깨진다. 엔진 `filter` 칸은 쓰면 검증기(왕복 불일치) 판정을 대신해 버려(packflow `_solve_and_verify`) 못 씀.
- **replay 재거름엔 judge_probes 0 필수**: 엔진 순서가 after_run → 망침 표본이라 채택이 줄면 표본 고르기가 바뀌어 장부에 없는 판정 호출 → replay_miss. judge_probes 는 run 쪽 칸이라 열쇠 불변. 레시피엔 리터럴 자리가 없어 config `synth.generation.bulk.refilter.{engine,judge_probes}` 키로 배선(scope_value 선례).
- **감사 표본 과적합**: 규칙을 audit25 결함으로 만들면 표본 채택분 10% 가 걸리는데 전체 8,639 는 1.5% 만 걸림 → 결함률 추정은 표본 안(2.8%)과 전체 비율(≈11%) 둘 다 보고. 대량 오탐 훑기(머리글 「예시」·「한 차례만」·「5,280 피트」·「0%」)가 규칙을 세 번 고쳤다 — 감사 ok 잡음 0 이어도 대량 표본을 눈으로 봐야 함.
- **옛 코드 장부 → 새 코드 재생 실증**: `git archive HEAD tools/qagen` 을 work/ 에 풀고 T.run(env={"PYTHONPATH": 옛 src}) 로 기준 장부, 새 src 로 replay — PACK_DIR 가 모듈 기준이라 옛 묶음이 따라옴.
- **실데이터 샌드박스 재생**: 진짜 _runs/<단계>/…/params.json 을 그대로 쓰되 reuse 에 `ref` 칸 필수. 계보 철회 확인이 조상 manifest 를 다 찾으므로 **진짜 트리 전체를 잎 링크로 그림자**(도구·이름 폴더는 진짜 폴더, _versions.jsonl 복사, _index·_registry 는 copytree). 생성 도구는 HTTP_PROXY env 가 있으면 거부. 재생 중엔 partial 이 안 생겨 진행 표시가 없음(단일 코어 100%, 4.5GB).
- **교재 이어가기**: _partial 열쇠(key_u)에 도구 소스 지문(source_digest)이 들어 코드를 바꾸면 이어 받기 캐시가 안 맞음(교재 520 호출 재전송). 시범 reuse(호출 열쇠 = 요청 바이트)는 그대로 맞음.
- 하네스: 명령 문자열에 `source` 낱말(grep 패턴 포함)이 있으면 거부, `sleep N; …` 연쇄 거부 → until 루프를 background 로.
