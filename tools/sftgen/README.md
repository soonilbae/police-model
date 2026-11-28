# pmodel-sftgen

지시 학습 **문답 생성** 도구(원문 조각 → 질문·근거·답) — 계약 [`docs/tools/sftgen.md`](../../docs/tools/sftgen.md)(판 1.1 · §14), 생성 엔진 설계 §E9.

- 입력: chunk 산출(조각)과 소관 거름 목록. 산출: 지시 학습 원재료(`sft_material_jsonl`)와 호출 기록. 감사 시트 명령(`sheet`)은 엔진의 도구 고유 명령 훅과 함께 다음 회차.
- `generate` — 생성 끝점으로 쓰기·판정. 원격 호출이므로 `determinism = nondeterministic`, 재현은 호출 기록·캐시 재생(engine = replay).
- **환경**: 이미지 `pmodel/gen-agent` = `envs/gen-engine`(python 3.12, 13핀). GPU 없음. 2026 기출·봉인 평가 문항은 입력에 들지 않음(소관 거름).

```bash
PYTHONPATH=tools/sftgen/src envs/gen-engine/bin/python -m pmodel_sftgen generate --params params.json --out output --run-dir output/_dev_runs/sftgen.generate
.venv/bin/python -m pmodel_sftgen toolspec --check
```

시험: `CUDA_VISIBLE_DEVICES= uv run --offline pytest -q -m 'not gpu and not network' tools/sftgen/tests`.
