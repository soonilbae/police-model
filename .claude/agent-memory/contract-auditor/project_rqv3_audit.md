---
name: project-rqv3-audit
description: 2026-12-05 cfd7111c R-qv3 판정 필터 강화(D2-1288) 감사 지적 QF1~QF15 — 재감사 시 번호 대조용
metadata:
  type: project
---

대상: 커밋 cfd7111c(respgen qv-3·plant-1·qg-insp-3·insp-tally, 장부 D2-1288), 계약 respgen.md §35.36·§45, D2-1283·1285·1286.

- QF1 중 — insp-tally(insptally.py:262-266)가 PROMOTABLE_V3 밖(출처 특정·질문 결정성)도 promote 제안 가능 ↔ qverify 시작 전 검사(qvrun.py:413) 거부
- QF2 중 — types.toml:85·1060 qgen_inspection 「어떤 consumes 에도 없음」 ↔ tool.toml consumes inspections(insp-tally)
- QF3 중 — 판정자 등급 규칙 셋 불일치: 계약 §35.36.6⑥·§45.2⑭(자기 일치 포함) ↔ §45.6②·insp3.grade_of(민감도만) — §45.3 어긋남 목록에 없음
- QF4 — §45.1 filter_targets{precision_min,recall_min} 낡음(코드 residual_max)
- QF5 — 계약 §35.36.8⑤ 설정 초안 꼴(mass 에 repeat_share·sensitivity_min, targets 스칼라) ≠ 파라미터 꼴(extra forbid)
- QF6 — measure respgen.inspect.tally 문안(열쇠 셋·칸) ≠ 코드(열쇠 넷·suggestions)
- QF7 — types qgen_insp_tally 주석 sensitivity 두 번
- QF8 중 — 출처 특정·질문 결정성 승격(탈락 사유 추가) 후속 회차 추적 항목 없음(통과층 결함 최대 몫)
- QF9 — 판 1·2 바이트 불변은 고정 골든 상수 시험으로 뒷받침(직접 돌려 통과); 판 3 생성 골든·null 빼기 음성 대조는 scratch 만, [compat] ⑬ 줄 없음, 「낡음 0」은 compat 로 자동
- QF10 — D2-1286 결정적 주장 보고·D2-1283④ 다시 쓰기 경로 자리만, 추적 없음
- QF11 — qv.plant_isolated mix 요구 제안·valid_view.shortfall 칸 답 없음
- QF12 — inspector.md 판 3 미정렬(「결과 품질 미정」 문장)
- QF13 — insp-tally 누적 열쇠에 판정자(inspector) 판 없음
- QF14 — 계약에 qv-vote-1(teacher_vote)·qv-vote-tag-1·qv-cf-1 이름 미등재
- QF15 — D2-1288 「D2-1285 ①②③④」 번호가 D2-1285 행에 없음, 「CPT 원천별 포괄·닫힌책 회상」 행방 없음

다음 번호 QF16.
