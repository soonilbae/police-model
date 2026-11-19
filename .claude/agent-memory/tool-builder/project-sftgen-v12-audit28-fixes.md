---
name: project-sftgen-v12-audit28-fixes
description: sftgen 묶음 1.2(D2-0539 감사 고침) — 시범 채택분 오프라인 재생 틀·잘린 조각은 boundary+이웃 조각으로·규칙 yaml 은 import 닫힘 밖이라 지문 박기·py.sh 상대 경로로 남의 /tmp 스크립트 실행 사고
metadata:
  type: project
---

2026-11-19 sftgen 대량 시범 감사(audit28) 결함 고침 회차.

- **재생 틀**: `checks.Inputs(OUT, SftgenParams.model_validate(resolved_config 의 # 뺀 JSON["params"]))` → `inp.plan.planned`·`slot_by_id`, 레코드 자리 = `sgchk.slot_id_of(rec)`, 검사는 `question_checks`/`answer_checks`(fields = {"evidence": meta.gen.evidence}). 옛 코드로 계획 1,720·채택분 1차 탈락 0 이 산출과 일치 = 재생 신뢰 기준. CheckOne 칸은 `passed`(ok 아님).
- **잘린 조각 판정**: 조각 `metadata.chunk.boundary`(끝을 자른 수준, 마지막 = doc)만으론 부족 — paragraph 경계에도 PDF 문장 끊김이 있음. 같은 문서 이웃 조각(end==start)의 첫 줄을 보면 목록 이어짐을 정확히 가름. 매뉴얼은 명사로 끝나는 개조식 줄이 흔해 「문장 끝 글자 없음 = 끊김」은 거짓 양성이 70% 넘음 → 조사로 끝날 때만.
- **사례 상황 판정**: 「할 때/할 경우」(ㄹ 받침 = 일반 조건)와 「받은 경우/있을 때」(ㄴ·ㅆ 받침 = 사실)를 받침으로 가름. 묻는 말 검사는 질문 끝 30 글자만(앞 「영향을 줄 수 있는 지위」 오탐).
- **규칙 yaml 을 src 에 두면 플러그인 closure 지문(.py 만)에 안 듦** → 코드에 sha 상수 박고 import 때 대조. pack/ 에 두면 엔진이 「남는 파일」로 거부.
- **사고**: py.sh 가 `cd /tmp` 후 실행해서 상대 경로 `replay.py` 가 남의 `/tmp/replay.py`(읽기 전용 분석)를 돌림 — 결과 파일이 안 바뀌어 늦게 알아챔. **How to apply:** 래퍼가 cd 하면 스크립트·출력은 늘 절대 경로.
- 새 1차 검사를 더하면 postcheck `sg.checks_ran` 의 `applies()` 에 해당 자리 규칙도 더해야 함(안 하면 「한 번도 안 돈 검사」로 실패). 가짜 끝점 질문이 새 검사에 걸리면 fakesg 를 고침.
