# pmodel-examgen

기출꼴 **거짓 보기 생성·판정** 도구 — 계약 [`docs/tools/examgen.md`](../../docs/tools/examgen.md)(판 2 · §17 EG2b · §19 EG2c), 사람 결정 D2-0700·D2-0710.

- 입력: trainset 의 기출꼴 참 문장 풀(`exam_pool_jsonl` — EG1). 산출: 거짓 보기 묶음(`exam_false_jsonl`)과 판정 기록.
- `generate` — 생성 끝점(우리 서버 Qwen3.5-122B·gpt-oss-120b)으로 쓰기 → 눈 가린 판정 두 단계 → 참 보기 판정(`true_vet`). 원격 호출이므로 `determinism = nondeterministic`, 재현은 호출 기록·캐시 재생(engine = replay).
- 과목 목표·그 밖 상한·조마다 상한(EG2c)은 `recipes/police/config/` 의 examgen 키로.
- **환경**: 이미지 `pmodel/gen-agent` = `envs/gen-engine`(python 3.12, httpx·zstandard·pyyaml·pydantic 13핀). GPU 없음.
- 품질 주의(D2-0710): 생성판 시범 검수에서 전 갈래 탈락(한 낱말 바꿈 모순·동의어 바꿈·낡은 교재) — 사람 방향 결정 뒤에만 대량 생성.

```bash
PYTHONPATH=tools/examgen/src envs/gen-engine/bin/python -m pmodel_examgen generate --params params.json --out output --run-dir output/_dev_runs/examgen.generate
.venv/bin/python -m pmodel_examgen toolspec --check   # [parameters]·errors·measures 사본 ↔ tool.toml
```

시험: `CUDA_VISIBLE_DEVICES= uv run --offline pytest -q -m 'not gpu and not network' tools/examgen/tests`.
