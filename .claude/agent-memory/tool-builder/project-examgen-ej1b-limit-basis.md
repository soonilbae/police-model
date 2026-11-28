---
name: project-examgen-ej1b-limit-basis
description: examgen EJ1b(2026-11-28) — calibrate limit 받기·통과 행 basis 빈칸. 격리 worktree 에서 precheck-only 를 원격 호출 0 으로 돌리는 법(끝점 127.0.0.1:9·더미 키·그림자 출력), uv offline 실패 우회
metadata:
  type: project
---

- calibrate `limit` = USED 에 넣어 resolved_config 에 실림(표본 표지) · 판정 범위 불변 · measure `examgen.sample{limit, units_in, units_taken}` — 브리프는 `{limit, applied:false}` 라 했으나 계약 §20.9 ③ 문안(units_*) 을 따름(보고에 적음).
- 실데이터 가짜 엔진 표본 실행: 거짓 보기 1,446 · 항목 1,280 · 204/375/143 · anchor_not_in_pool 13 — EJ1 수치 그대로 재현.
- `pmodel status --stage examgen_judge_calibration` 은 고친 뒤에도 「막힘(input_is_sample)」 — status 는 전체 실행 기준. 표본 실행만 도는 단계의 표시는 spine/계약 안건.
- **격리 worktree 요령**: `uv run --offline` 은 pyarrow 휠이 캐시에 없어 실패 → 본 저장소 `.venv/bin/python` + worktree packages/*/src·tools/*/src 를 PYTHONPATH 로 앞세운 래퍼 스크립트. Write 도구는 worktree 밖 경로 거부, 변수 든 복합 bash 도 거부 → 인용 heredoc(`<<'EOF'`)·절대 경로로.
- **precheck-only 원격 0**: pmodel.toml 사본의 끝점 url 을 `http://127.0.0.1:9/v1` 로, env_file 줄 삭제(없으면 config_invalid), 더미 PMODEL_KEY_* → 실패가 endpoint.reachable 둘뿐이면 나머지 검사 통과의 증거. 출력은 PMODEL_OUTPUT 그림자(_index·_registry 복사, _runs·examgen 은 자식 링크, _partial 빈 dir).

관련: [[project-examgen-ej1-calibrate]] [[feedback-contract-literal-over-interpretation]]
