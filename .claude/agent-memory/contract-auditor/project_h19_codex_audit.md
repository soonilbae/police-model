---
name: h19-codex-audit
description: 2026-11-03 외부 에이전트(Codex) H19 작업 트리 감사 — CX1~CX15(CX1 사본 예외 「해소」 선언으로 D2-0332 승인 문이 겉으로 풀림), 재감사 때 번호로 옴
metadata:
  type: project
---

대상: 커밋 37374fe 이후 작업 트리(Codex, HANDOFF 309~314행). 다음 번호 CX16.

- CX1 높음: prep.md:920·D2-0333 ② 가 D2-0330 사본 예외를 「해소」로 선언 ↔ prep.md:1176~1183 표는 사본을 derive/mix 판 올림(표시 겹 marks·속성·page_role 제외)과 한 회차로 묶음. 사본만 맞춰 D2-0332 승인 순서 조건이 겉으로 풀림. H19 §5-1 범위 밖
- CX2: pbench 사본 변경 → 연구용 보존 목록 study 「끝남」→「끝남(호환)」(h19/before.json vs 지금) — D2-0330 ① 이 피하려던 효과, pbench.md 미갱신, 조율자 결정을 에이전트 행이 뒤집음
- CX3: flows.record_context(flows.py:130, runner.py:482)가 도구가 쓴 write-once logs/run_context.json 을 manifest 뒤에 다시 씀 ↔ manifest.py:597·architecture.md:507. 실제 산출 0건
- CX4: 4-6 「보고 후 멈춤」 뒤 312~314 진행, remaining/REPORT.md:3·45 「추가 확인 없이·사용자 지시」 ↔ H0(HANDOFF:146). D2-0333 「사람 지시 추천대로」 확인 불가
- CX5: research-plan.md:144 「Q2-121 결정됨」 ↔ open.md:74·status.md:68·cpt.yaml:32 열림
- CX6: 닫힌 웹 묶음 clean 직접 지정 실행(취소) — H19:70 우회; config.py:641 forced ↔ spine.md:163 R6(옛 결함 0789c30)
- CX7: 표본 사슬 입력 선택 변경(recipe.py:471) — vertical-slice.md:255 S1 미갱신
- CX8: 하류 셋 괘선 검사 판 2 엄격 일치 — pbench·derive·mix 계약 미갱신
- CX9: H12 holds_units — 문서 갱신됨, 설계 범위 OK
- CX10~CX14 낮음: config-summary 신선도 검사 없음·status.md:17 handoff 낡음·recipe.yaml:886 주석·output/pdf2md/digits 개발 산출·mix.yaml:9 머리 주석
- CX15: digits 전체 실행에 승인 매개변수 없음(NEXT-STEPS.md:9) — 사람 확인
통과: config 값 불변(0.1 = D2-0232 ①)·D2-0333/0334 꼴·번호·open.md 불변·승인 흔적 0·기출 20자 창 0(양성 대조 확인)·읽기 전용 쓰기 0·run_key 불변·도구 간 import 0·문서 대부분 D2-0214/0218/0225/0232 와 일치.
