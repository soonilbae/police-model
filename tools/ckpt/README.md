# pmodel-ckpt

체크포인트 반입 관문 — 세 단계 사슬 **`fetch` → `import` → `gate`**(계약 [`docs/tools/ckpt.md`](../../docs/tools/ckpt.md) §13, 구현 기록 §14).

- `fetch` — 등록부가 고정한 **40자리 커밋 해시** revision 의 파일(safetensors·config·토크나이저·모델 카드·라이선스)만 HF 캐시로 받고 파일마다 sha256 영수증(`model_receipt`)을 냄. pickle 가중치·실행 코드는 받지 않음. **네트워크를 쓰는 유일한 명령**(`[commands.fetch] network = true`).
- `import` — 오프라인. 무작위 초기화(`kind = random_init`, 배선 시험) 또는 승인한 영수증의 가중치(`base`·`instruct`)를 등록부 `arch` 의 **구조 어댑터**로 텍스트 몸통만 꺼내(`adapters.py`) ③ 순전파 대조·④ 왕복(저장 → 다시 적재가 비트까지 같음)·기준 손실 범위를 통과한 것만 `tokenizer_line`·`checkpoint_hf` 로 냄(CPU).
- `gate` — 칸 ⑤ 장비(저장 매개변수 × 16 바이트 ≤ gpus × 한 장 메모리 × (1 − 여유 몫))·⑥ 라이선스(등록부 선언 ↔ 허용 목록 ↔ 모델 카드)를 지금 config 값으로 계산해 `gate.json`(칸마다 true·false·null 과 이유)을 냄. torch 없이 돎.

- **환경**: train-hf 이미지 인터프리터(`envs/train-hf/bin/python` — 정본 `containers/train-hf`). `fetch`·`gate` 는 torch 가 없어도 돌지만 `import` 는 workspace 환경에서 시작 전에 `engine_missing` 으로 멈춥니다.
- **토크나이저·가중치 파일**은 이 기계 HF 캐시의 **정확히 그 revision** 스냅숏에서만 읽습니다(다른 스냅숏으로 대체하지 않음, 오프라인 강제). 없으면 `model_files_missing`, 영수증과 sha256 이 다르면 `model_files_changed`.
- 새 구조를 받으려면 `adapters.py` 표에 어댑터를 더합니다(계열 이름으로 분기하는 코드는 시험이 막음).

```bash
# spine 이 띄우는 꼴(도구 단독 실행도 같음). params.json = {bundle_version, params, origin, recipe, outputs{역할: 이름}} — 명령마다 fetch: receipt · import: tokenizer·checkpoint · gate: gate
PYTHONPATH=tools/ckpt/src envs/train-hf/bin/python -m pmodel_ckpt import --params params.json --out output --run-dir output/_dev_runs/ckpt.import
PYTHONPATH=tools/ckpt/src envs/train-hf/bin/python -m pmodel_ckpt import ... --precheck-only   # 시작 전 검사만(status.json 안 씀)
PYTHONPATH=tools/ckpt/src envs/train-hf/bin/python -m pmodel_ckpt postcheck output/ckpt/<이름>/<id12>   # 산출물 단독 재검사
.venv/bin/python -m pmodel_ckpt toolspec --check   # (tools/ckpt/src 를 PYTHONPATH 에) [parameters]·errors·measures 사본 ↔ tool.toml
```

- 토크나이저 산출물의 resolved_config 본문은 `model.tokenizer` 만 담습니다(시드·구조가 바뀌어도 같은 산출물). **다시 만들 때는 같은 실행의 checkpoint 산출물의 resolved_config 를 씁니다**(둘을 함께 다시 냄).
- 결과: `status.json`(run 디렉터리)·산출물의 `measures.json`(매개변수 수·어휘·임베딩 비율·tokenizer_line)·`logs/measures_meaning.json`(각 값의 뜻).
