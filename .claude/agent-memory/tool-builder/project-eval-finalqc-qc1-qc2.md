---
name: project-eval-finalqc-qc1-qc2
description: eval 품질 확인 qcsheet·qcapply(QC1·QC2): 역할·씨앗 이름 충돌 회피·규칙 id 가 누출 대조 거짓 양성·단일 ArtRef 반복 버그·벤치 권리/하위 칸 계약 충돌·지문 창 빼기 속도
metadata:
  type: project
---

eval 최종 평가 품질 확인(eval.md §24 · 구현 기록 §25, 2026-11-20): finalqc.py(시트)·qcreview.py(공용 판정 봉투·장부·누출)·qcadopt.py(fq-1)·qcrecheck.py(독립 재셈)·qcflow.py, 규칙 rules/finalqc.json.

**Why / How to apply:**
- **역할 이름 충돌**: 계약의 산출 `sheet`·`qc` 는 formcheck 입력 `sheet`·QC3 evaluate 입력 `qc` 와 겹침 → 산출 `qc_sheet`·`qc_exclusions`, qcapply 입력 `judged_sheet`. 계약 `seed`(글 "fqc-v01")는 heldsuite 정수 `seed` 와 겹쳐 `qc_seed`. [[project-eval-forms-f1f2]] 와 같은 함정.
- **누출 대조 거짓 양성**: 20자 창이 규칙 id(`crim_final_appeal_7d` = 정확히 20자)·문항 id 와 맞음 → 공백 없는 ASCII 한 토큰은 대조 재료에서 빼고, 규칙 행 질문 글에 규칙 id 를 넣지 않음. 합성 fixture 의 프롬프트에 id 를 넣어도 같은 실패.
- `v or []` 로 ArtRef 하나(목록 아님)를 돌면 pydantic 모델이 (키, 값) 튜플로 풀림 → `refs = v if isinstance(v, list) else [v]`.
- 실측 ㉠: KBL 연도 없는 지식·추론 하위 798(설정 두 단위 밖), KMMLU-Pro 하위 칸 하나(법률·비법률 못 나눔), 신뢰성 벤치 train=allow 라 bench_eval_only 거부, KBL 보기 겹침 5·KMMLU 3 은 원천 결함, held:case 285 행.
- 봉인 지문 파일: 판례 정제 5.56억 자 창 빼기 ≈ 4분(1천만 자 4.5초) × 2(postcheck 재셈) — 봉인 실행 시간 예산에 넣을 것.
- 하네스: 경로에 `eval` 글자 → `e?al` 글롭, 워크트리 시험은 scratchpad py.sh(PYTHONPATH 워크트리). ruff 는 파일 지정 스크립트로(_vendor 금지 — [[feedback-ruff-format-vendor]]).
