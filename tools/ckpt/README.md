# pmodel-ckpt

체크포인트 가져오기(`import`) — 판 1 은 **무작위 초기화 tiny 모델**만(가중치를 내려받지 않음). 등록부 항목(config `base_model.models.<이름>`) 하나로
토크나이저 산출물(`tokenizer_line`)과 체크포인트(`checkpoint_hf`)를 냅니다. 계약·근거: [`docs/tools/ckpt.md`](../../docs/tools/ckpt.md), 공통 규약 [`docs/design/vertical-slice.md`](../../docs/design/vertical-slice.md).

- **환경**: train-hf 이미지 인터프리터(`envs/train-hf/bin/python` — 정본 `containers/train-hf`). workspace 환경(torch 없음)에서 돌리면 시작 전에 `engine_missing` 으로 멈춥니다.
- **토크나이저 파일**은 이 기계 HF 캐시에 이미 있는 스냅숏에서만 읽습니다(오프라인 강제, revision 고정). 없으면 `model_files_missing`.

```bash
# spine 이 띄우는 꼴(도구 단독 실행도 같음). params.json = {bundle_version, params, origin, recipe, outputs{tokenizer, checkpoint}}
PYTHONPATH=tools/ckpt/src envs/train-hf/bin/python -m pmodel_ckpt import --params params.json --out output --run-dir output/_dev_runs/ckpt.import
PYTHONPATH=tools/ckpt/src envs/train-hf/bin/python -m pmodel_ckpt import ... --precheck-only   # 시작 전 검사만(status.json 안 씀)
PYTHONPATH=tools/ckpt/src envs/train-hf/bin/python -m pmodel_ckpt postcheck output/ckpt/<이름>/<id12>   # 산출물 단독 재검사
.venv/bin/python -m pmodel_ckpt toolspec --check   # (tools/ckpt/src 를 PYTHONPATH 에) [parameters]·errors·measures 사본 ↔ tool.toml
```

- 토크나이저 산출물의 resolved_config 본문은 `model.tokenizer` 만 담습니다(시드·구조가 바뀌어도 같은 산출물). **다시 만들 때는 같은 실행의 checkpoint 산출물의 resolved_config 를 씁니다**(둘을 함께 다시 냄).
- 결과: `status.json`(run 디렉터리)·산출물의 `measures.json`(매개변수 수·어휘·임베딩 비율·tokenizer_line)·`logs/measures_meaning.json`(각 값의 뜻).
