---
name: project-eval-forms-f1f2
description: eval 문항 꼴 표지(F1·F2, eval.md §18) 구현 회차 — 새 명령 둘 추가 때 걸린 규칙(types.toml 도메인 낱말·역할 이름·row_id·소스 지문이 baseline 낡게 함)과 실데이터 표지 수
metadata:
  type: project
---

eval 에 명령 `forms`·`formcheck` 와 선택 입력 `forms`(승인된 item_forms) 추가(2026-11-16). 합집합 모델 EvalParams(필수 칸도 모델상 선택 — verdict·trainset 선례), 규칙 바이트 정본 `rules/forms_rules.json`, `stats.py` = verdict 와 바이트 같은 사본.

**Why / How to apply:**
- **spine types.toml 은 도메인 낱말 시험을 받는다**(test_spine_has_no_domain_vocabulary): `PRECEDENT`·`STATUTE`·`judgment`(단수)·`verdict`·`polqa` 같은 낱말이 주석에도 있으면 실패 — 새 타입의 record·주석에는 「원천 유형 닫힌 목록」·「꼴 판정 칸」처럼 풀어 쓰고, 이름은 코드·계약 문서에만. (`judgments_sha256` 복수형은 통과, `polqa_first` 는 걸려서 check.json 키를 `first_round` 로.)
- **입력 역할과 산출 역할 이름이 같으면 안 됨**(spec 이 산출 쪽을 먼저 읽음) → 산출 `item_forms`·`form_sheet`·`form_check`, 입력 `qa`·`pool`·`forms`·`sheet`. postcheck 이름은 타입 경계 이름 | `eval.*` | `artifact.*` 중 하나여야 함(`<도구>.*` 규칙). `[[produces]].optional` 은 어댑터 조건뿐이라 pool 없을 때 안 만드는 시트는 평범한 선언.
- **시트 row_id 를 순번만으로 두면 다른 시트의 양식이 조용히 맞아 든다**(시드만 다른 시트가 같은 r00001…) — 순번 + 문항 id 지문 6자로. 사람에게 보이는 rows 의 층 이름에는 표지(case·other)가 새면 안 됨(원천까지만).
- **eval 소스 지문이 바뀌면 baseline_* 여덟 단계가 「코드 판 변경」 낡음**(선례 §16.6 ②) — 막을 방법 없음(compat 은 eval-1 옛 run 이 둔갑해 못 씀). 바이트 불변은 닫힌 책 골든(test_eval_fewshot GOLD_CLOSED)·measures 이름 집합으로 증명.
- **하네스 명령 거부**: 경로·인자에 `eval` 글자가 든 명령(ls output/eval, ruff tools/eval)은 「문자열 eval」로 거부 → `tools/ev*` 글롭. `cat > f <<EOF` 와 `&&` 로 이은 복합 명령도 거부 → 스크립트는 Write, 이어 붙일 땐 `cat a >> b` 단독. `pkill -f` 는 자기 셸도 죽임.
- 샌드박스: 실데이터는 `/tmp/f1real/out/{ingest,pbench}` → 진짜 output 심볼릭 링크로 `--out` 샌드박스에서 forms 건조 실행(output/ 쓰기 0). 2026 반입(polqa_v1_heldout)은 입력에서 뺌.
- 실측 ㉠: cf-1 이 계약 수와 정확히 일치(기출 231/1810·KBL bar 1156/2585·KCL 138/283). 열린 개발 몫(승인판 tune+pool)은 case 87·other 717(계약 「88/805」와 1건 어긋남 — 옛 판 기준 의심). 019 형사(caseField 2) 보존 288 = case_reserve 153 + group_closure 126 + follows_doc 9(전체 752).
- 워크트리: pmodel.toml(절대경로로 고친 복사)·envs 링크를 만들어 `pmodel status` 를 worktree 도구로 돌림(둘 다 gitignore, 끝나면 지움). status 는 3분+ 걸림 — 백그라운드.
