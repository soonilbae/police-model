---
name: project-ckpt-verdict-d2-0398-fixes
description: D2-0398 감사 처리 회차(ckpt K6~K9·verdict V1·V9·시점 분리): 필수 선언 판정이 use·kind 에 걸림·시험 재료 기본값 갱신 지점·worktree 에서 시험 돌리는 법
metadata:
  type: project
---

ckpt: `needs_doc_sep(m, use)` = kind base 이거나 용도 candidate/primary(용도 없음=후보) → `tokenizer.doc_sep_token` 필수, family 는 candidate/primary 필수. 공식 지시 모델 기준점만 eos 대체(audit doc_sep_from). `model_family` 어댑터 이름 대체 삭제(기준점은 null).
verdict: 점수 기록의 `time_split` 은 모든 판정 몫 문항에 필수(`time_split_missing`, 독립 재셈 recheck 에도 안전망) · 기출 판정 몫 개수 = `holdout.polqa_split.gate` 대조(`holdout.split_count_problems`) · prereg 틀 V2(머리 서명 요약).

**Why:** 시험 재료(`verdict_fx.make_scores`·`verdict_env.Env`·ckpt `gate_fx.model_entry`)가 기본값으로 새 필수 칸을 채워야 기존 시험이 안 깨짐 — Env 는 polqa_split.gate 를 n_per_task 로 덮고(실 config 는 1000), make_scores 는 time_split 을 기본 포함(끄려면 time_split=False).

**How to apply:** 새 필수 칸을 더하면 (1) 정상 재료 기본값 (2) 칸을 뺀 음성 대조 (3) 한 겹 끈 대역이 다른 겹(재셈·postcheck)에 걸리는지까지 본다. 워크트리에서 시험할 때는 scratchpad 의 py.sh 에서 PYTHONPATH 로 워크트리 src 를 앞에 붙이고(main .venv 의 editable 은 본 트리를 가리킴) 도구 입력에 `python -c "import …;print"` 한 줄 꼴은 하네스가 막으니 파일로 실행. 다른 에이전트의 scratchpad/py.sh 를 덮어쓰지 말고 하위 폴더에 따로 둔다.
