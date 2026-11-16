---
name: project-trainset-r2-build
description: trainset 회차 2(build·경계 B1~B7·문서 과제·vf-3): 실데이터 건조 실행법(심볼릭 링크 임시 루트)·T9 근접 40% 발견·MCQ 정답-프롬프트 지표 함정·status 비교는 stages 만
metadata:
  type: project
---

trainset 구현 회차 2(2026-11-16): build(T6·T7·T8 판례·T9·T10)·경계 B1~B7·강화학습 문턱·`qa-roundtrip-2`(vf-3).

**Why / 알아낸 것:**
- 실데이터 건조 실행 = 임시 루트 `/tmp/ts-real/output/<도구>/<이름>/<id>` 에 승인 산출물을 **심볼릭 링크**로 걸고 in-process 로 precheck·build·measures 만(쓰기 없음). 철회 확인만 「조상 manifest 를 못 찾음」으로 걸림(임시 루트에 조상이 없어서 — 정상).
- 실측: 법령 조 205,783 → T9 89,207 · T10 40,754. **T9 근접 적중 60,314(B1~B3 뒤 후보의 40%) 전부 밴드** — 같은 법령 봉인 조문 번호 문항과 틀 + 법령 이름 공유(GE167). 규칙은 안 바꾸고 보고만.
- 내 지표 의심: 「지시학습 정답이 프롬프트에 든 수」를 사용자 턴 전체로 재면 4지 보기에 정답이 늘 있어 T9 가 100% — `meta.qa.question` 으로 재야 함(음성 대조 원칙 그대로 걸림).
- 시간: 법령 읽기 47초·짓기 179초(근접 대조가 대부분)·4.7GB. 사후 검사 rederive 는 Boundary.near_memo 로 근접 재계산을 피하고, near_recheck 는 기억 없이 다시.
- `pmodel status --json` 비교: 루트 경로(`paths`)가 달라 바이트 cmp 는 늘 다름 → `result.stages` 만 대조(81 단계 같음).
- 하네스: `cat >> 파일 <<EOF` 와 `cd X && …` 복합은 거부 — 파일은 Write/Edit, 긴 실행은 run_in_background, 기다림은 `timeout N bash -c 'until …; do sleep 5; done'`.

**How to apply:** 회차 3(QA 과제) 실데이터 확인도 같은 링크 루트 스크립트(/tmp/ts_real.py 꼴)로. 새 지표는 0%/100% 에 붙으면 자를 먼저 의심([[feedback-suspect-your-own-metric]]).
