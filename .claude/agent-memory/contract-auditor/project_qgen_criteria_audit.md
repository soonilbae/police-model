---
name: qgen-criteria-audit
description: 2026-12-05 D2-1185 respgen 문답 용도별 기준 재설계(§35.4·35.26~35.31) 감사 지적 CR1~CR10 — 다음 번호 CR11
metadata:
  type: project
---
감사 대상: 커밋 c267412(D2-1185) respgen §35.4·§35.26 ②′⑤′·§35.27~35.31, generation-common §G2.3 ⑥, open.md Q2-278 덧붙임·Q2-280·281, qgen.yaml·recipe.yaml 주석 초안.

- CR1 높음: §35.27 ①·35.31 「qgplan.PLAN_REASONS 에 plan_span_* 다섯 더함」 ↔ §35.29 ② 판 1 바이트 같음. qgrun.py `facts_dropped` 가 PLAN_REASONS 전부를 0 채움으로 report.json 에 씀(실산출 확인) → 골든 실패·판 6·파일럿 낡음. 같은 함정: rule_versions=G.RULES, chunks_skipped·slots_skipped 고정 튜플.
- CR2 중간: §35.4.1 「포괄 = 주 지표」·35.4.4 ⑤ 「꼴 수는 진단」이 미결 Q2-281 (가) 선채택(D2-1007 사람 결정 「4종 이상」 낮춤), 35.4.2·35.4.3 「다른 분자」가 Q2-280 선채택.
- CR3 중간: 확인 표본 사전 고정(qgen.yaml confirm 주석 「바꾸면 무효」) 뒤 exclude_doc_kinds 추가 — 0건 청크 몫 비교 분모 미정(yield 32 분모 0.719 vs 장부 39/48).
- CR4 중간: qg.source_attributed 「처음부터 탈락」 = police_bench 채택 규칙 예외를 설계자가 둠, 장부 행에 예외 미기재, funnel 칸 없음.
- CR5: coverage 같은 양 두 이름(facts_planned/touched ↔ facts_valid/accepted).
- CR6: qa.gen.rev2.checks_report_only 가 원 목록 사본.
- CR7: 잘림 재시도 근거 — [G] 판 1 생각 켬 재시도가 잘린 6 중 2(#20·#35) 살림을 빼고 단정; 잘림+형식 실패 겹칠 때 어느 재시도인지 미정.
- CR8: 보상 함수 정본을 trainset 이라 부름(정본 pmodel-verify vf-5·rl rw-1, exam_rl 미구현).
- CR9: 문안 낡음(§35.26 ⑥ rule qg-insp-1·⑦ axes_rule 없음·「D2-1185 예정」 두 곳·Q2-278 덧붙임 RL 탐침 층 빠짐).
- CR10: chunk exclude_chunks 역할의 carries_rights·부모 여부 미정.
통과: inspect 둘·chunk sample 호환 추가는 runner._compat_body 대조로 끝난 단계 안 낡힘(chunk sample 4단계 정확 열쇠 끝남), 수치 전부 일치, 메타 칸 실재.
