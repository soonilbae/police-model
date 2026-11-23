---
name: project-respgen-d2-0654-quality
description: respgen D2-0654 회차(빈칸 근거 검사·deadline_calc 원 응답 유지·문맥 상한 prompt_too_long) — 장부 22 대 재현 30, mix 꼴 검사는 applied 만 봄, mix_rw 13건 HEAD 기존 실패, 019 오프라인 셈 법
metadata:
  type: project
---
2026-11-23 respgen.md §20.

- **장부 수치 재현 실패**: D2-0653 의 article_cloze 22/204 는 같은 표본 산출에 data-engineer 판정 규칙을 그대로 돌려도 30(빈칸 20 대 12 — 옛 판이 「빈칸째 인용+답 따로」 8 을 뺀 듯). 「한 명」=「1명」 읽기 넣어 28. data-engineer 가 「6월 30일」 날짜를 거짓 통과로 짚었으나 문항 빈칸이 날짜의 일이라 정상 — 점검자 지적도 원 문항으로 다시 확인. **Why:** 남이 잰 수를 옮기지 않기 — 규칙을 재현해 보니 다름. **How to apply:** 사람 보고 기대치가 주어지면 그 규칙을 같은 산출에 다시 돌려 기록 단위로 대 보고, 차이는 data-engineer 확인 요청으로.
- 숫자 경계: 공백을 먼저 다 지우면 「1. 1년」이 「1.1년」(소수)이 되어 거짓 빠짐 — 근거 쪽은 공백을 남기고 답 글자 사이 `\s*` 로 찾음.
- mix `inputs.response_form` 은 `meta.rewrite.applied is True` 만 봄 → 「모델 없이 유지」 기록도 applied true 면 꼴 충족, RW_FORMS_V1 사본 불변. 유지 기록은 model·engine null(칸 여덟 유지).
- `tools/mix/tests/test_mix_rw.py` 13건은 HEAD 에서 이미 실패(설정 실키 police_share_extra·police_statute_ids 와 fixture 어긋남 → config_value_mismatch). 새 시험은 rc 대신 failures 항목 유무로.
- 019 문맥 상한 오프라인 셈: `envs/infer-vllm/bin/python`(transformers·zstandard 있음) + PYTHONPATH 워크트리 respgen src 로 rewrite.gold/prompt 를 그대로 부르고 ckpt `tokenizer/` 의 채팅 틀(enable_thinking=False)로 렌더·셈 — 14,769 기록 90초.
- 가짜 엔진에 「상한 넘는 프롬프트면 ValueError」를 넣어 두면 run.py 거름을 지운 음성 대조가 실사고(run 전체 실패)를 그대로 재현.
- types.toml 닫힌 목록(rewrite_drop_reason)은 계약 시험이 도구 사본과 대조 — 사유를 더하면 같은 커밋에서 같이, contract_version 올림.
