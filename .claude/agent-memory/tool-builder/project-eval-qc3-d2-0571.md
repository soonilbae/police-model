---
name: project-eval-qc3-d2-0571
description: eval QC3(evaluate 선택 입력 qc)·D2-0571(시트 rows 문항 id 뺌·KCL law_current·신뢰성 벤치 제외): 묶음 group_id 가 정답 조를 실음·규칙 이름 올림 fq-2·결과 줄 보기 수 섞이면 results.bundle 실패·types record 는 보고
metadata:
  type: project
---

eval QC3 + D2-0571(eval.md §24.9.1 · §26, 2026-11-20): 새 모듈 qcuse.py(목록 읽기·정책 적용 — evaluate 와 사후 검사 eval.qc_recompute 가 공용), 시험 tests/test_eval_qc3.py.

**Why / How to apply:**
- **rows 에서 문항 id 를 빼면 끝이 아니다**: 떼어 둔 몫 묶음 줄의 `group_id` 가 법령 근거 찾기에서는 `law:<정답 조>`, 기한 계산은 규칙 id — rows.meta 에 그대로 실리면 같은 누출. key.pre 로 옮김. 새 시트 칸을 낼 때는 「정답에서 파생된 표지」인지 칸마다 보라.
- **sheet_boundary 가 key 의 item_id 를 이어 붙인 메모리 보기를 돌려줌** → 채택·재셈 코드는 그대로. 디스크 꼴 대조(sheet_recheck)만 `disk_rows` 로 뗌. 시험 helper read_sheet 도 같은 보기.
- **규칙 파일 doc 에 「뜻을 바꾸면 이름을 올림」** → KCL law_current 하나에도 fq-1 → fq-2(산출이 아직 없어도 글자대로 — [[feedback-contract-literal-over-interpretation]]).
- **evaluate fixture 함정**: 한 과제 안 문항의 보기 수가 섞이면 postcheck `results.bundle`(Σ n × 순환 수)이 실패 — 기존 검사의 가정(과제마다 보기 수 같음). 합성 묶음은 보기 수를 맞춰라.
- **types.toml record 의 rows 줄(item_id)은 손대지 않고 보고**(역할 규칙 — 브리프도 eval.md 만). QC1 은 tool-builder 가 types 를 같이 넣었지만 수정은 contract-designer 몫.
- toolspec --write 가 errors.py 따옴표를 바꿈 → `git checkout errors.py` 후 --check 일치 확인([[project-qagen-d2-0496-forms-addenda]] 와 같은 함정).
- 하네스: `find` 에 `test_p1*` 처럼 eval 글자 없는 것도 `-not -path` 와 같이 쓰면 「eval 문자열」로 거부될 때가 있음 → 단순 find. 시험 기본 addopts 가 slow 를 뺌 — 전부는 `-m "not gpu and not network"`. pytest-xdist 없음(-n 금지).
- **meta 같은 열린 dict 칸은 닫아라**: sheet.fields 가 rows 최상위만 보면 meta 안 누출은 입력 재구성(recheck)에만 기댐 → 닫힌 키 집합 검사를 더함(data-engineer 음성 대조로 발견).
- status 전후: work/qc3/status_cmp.sh(기준 git archive + 워크트리 사본, 출력 장부류만 복사) — 한 번 8~9분, 116 단계 비교는 cmp.py(stages 만).
