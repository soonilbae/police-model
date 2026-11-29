---
name: project-egfix-pool2-compat
description: EG-fix(2026-11-29) examgen 지움 금지·trainset ex-pool-2 — trainset [compat] 교환(exam_pool 빼고 exam 더함)으로 규칙판 안 낡게, 설계 시제품 정규식 비용 부풀림, worktree pmodel.toml 로 status
metadata:
  type: project
---

- trainset `source_digest` 는 tools/trainset/src 통째 → 어느 파일을 고쳐도 [compat] 밖 명령 run 이 전부 「낡음(코드 판 변경)」. 풀만 바꾸는 회차는 [compat].commands 에서 **exam_pool 을 빼고**(안 빼면 바뀐 풀이 「끝남(호환)」으로 숨음) **exam 을 더함**(승인 907 을 새 코드로 다시 지어 바이트 같음을 증거로). exam 출력을 바꾸는 다음 회차는 exam 을 다시 빼야 함 — tool.toml 주석에 적어 둠.
- 설계 메모의 풀 비용·투영은 시제품 정규식(`work/exam-fix/tmp/EG-fail/*.py`) 셈 — 「위 」·「이 절」에 낱말 경계가 없어 「행위 등은」·「이 절차」를 잡아 ㉲ 비용이 2~8배 부풀었음, 판례 「과거 시제 100」은 사실 지시어 100. 계약 수치를 옮기기 전에 시제품을 그대로 다시 돌려 무엇을 셌는지 본다.
- 개정표(참조조문 「구 X(… 개정되기 전의 것) 제N조」) 시제품은 네 낱말까지만 법령 이름을 읽고, 「가.나.다.」 겹 표지 조각을 놓침 — 구현은 조각 머리 규칙으로(874 vs 시제품 886).
- 격리 worktree 에서 `pmodel status` 는 worktree 에 pmodel.toml(output/corpus/work 를 본 저장소 절대 경로, env_file 없음)을 두고 돌림 — git 제외 파일. 전후 비교는 본 저장소 뿌리와 worktree 뿌리를 같은 스크립트로.
- 지움 검사의 「덩이」 = 레코드 edit.from/to(기계 최소 구간) — 이 정의는 「1천500만원→1천만원」 수치 자리도 지움으로 잡음(계약 질문으로 올림).

관련: [[feedback-contract-literal-over-interpretation]] [[feedback-suspect-your-own-metric]] [[project-examgen-ej3-accept2]]
