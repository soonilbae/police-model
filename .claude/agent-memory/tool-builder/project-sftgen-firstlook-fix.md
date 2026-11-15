---
name: project-sftgen-firstlook-fix
description: sftgen 첫 보기(채택 0/20) 고침 회차 — 판정 모델 추론 글(reasoning)로 원인 확정·C1 오탐 셋을 오프라인 재생으로 0 으로·원격 호출 없이 하는 법·harness heredoc 제약
metadata:
  type: project
---

sftgen 묶음 1.1 회차(2026-11-15). 원인 확정은 **calls/ 원응답의 `message.reasoning`**(판정 모델 추론 글)에서 — 점검표 항목을 어떻게 읽었는지 그대로 나옴(general_knowledge 11/11 거짓은 「특정 규칙이라 일반 지식 아님」 추론).

- **이유 코드 짝이 없으면 판정이 코드를 새로 짓는다**(general_knowledge→unsupported/other): 질문 쪽 이유(low_value)가 아니면 c2_feedback 이 응답 고쳐 쓰기를 시도 → 판정 프롬프트에 항목→코드 표를 넣음.
- **오프라인 재생법**: `plan_slots` 의 `plan.planned`(taken 아님)로 SlotUnit 을 복원해 기록된 Q/A 에 `question_checks`·`answer_checks`(env 는 SimpleNamespace(keys,near,law_names))를 돌리면 C1 이유 계수가 장부와 정확히 일치(재생 신뢰 기준). 원 params 는 resolved_config.yaml 의 `#` 줄 뺀 JSON → `SftgenParams.model_validate`. 파이썬 `-I` 는 PYTHONPATH 를 무시하므로 이 재생엔 못 씀.
- **되풀이 닮음 분모가 짧은 쪽이면 정의 질문이 오탐**(짧은 질문이 법령 이름·용어를 다시 말하는 응답 안에 다 들어감) → 응답 기준 몫. key_named 후보가 조각 앞머리 낱말뿐이면 제대로 이름 붙인 질문도 걸림. find_pairs 가 `(1) 형법…` 의 `(1)` 을 조 괄호 제목으로 오인.
- 구조 출력(json_schema strict) + Qwen 에서 `"evidence": [` 뒤 탭 무한 반복 퇴화(2,656 토큰 소진) — 출력 상한 문제가 아님. 도구에서 못 고침(엔진·끝점).
- 원천 변환 오류(「제3조」→「제조」)를 모델이 조용히 고치면 C1 이 옳게 탈락 — 고치지 말 것.
- 하네스: heredoc 은 `&&` 와 엮이면 거부(단독 heredoc/`python3 -I -` 는 통과) — 스크립트는 Write 로 /tmp 에. 계약 시험(pmodel-testing)은 120 초를 넘어 백그라운드로 돎.
