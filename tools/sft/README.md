# sft — 지시학습

계약: `docs/tools/sft.md`(판 2 문안 · 구현 회차 S1). 선언: `tool.toml`. 실행 환경: `pmodel/train-hf`(GPU — 시험은 CPU·작은 가짜 모델).

- 입력: mix 의 지시학습 혼합(`mixed_training_jsonl` 하나) · 출발 체크포인트(`checkpoint_hf` 와 하위) · 틀 출처(`chat_source` — 기반 출발이면 짝 공식 지시 모델 반입 산출).
- 산출: `final`(`checkpoint_native` — 틀 출처의 토크나이저·채팅 틀·생성 설정을 바이트 그대로, 선언 `from_tokenizer`) · `trace`(`sft_trace`).
- 손실 가림: 표시 틀 표 `TPL_MARKS_V1`(`src/pmodel_sft/rules/` — 공식 틀 sha256 열쇠)과 자리표 차분의 이중 대조(기록마다 전수), 생각 끔 렌더 = 평가 render-7 의 프롬프트.
- 묶음: 걸음 = 기록 수, 장 안 이어 붙임 + 기록 경계 주의 차단(위치 번호 기록마다 0 부터 — 학습 전 패킹 동일성 자기 점검).
- LoRA(`training_method = lora` + `lora{r, alpha, targets, dropout}` — 구현 회차 S3): 동결 기반 bf16 + 어댑터(B = 0 시작), `final` = 병합 가중치 `model/` + `adapter/`(PEFT 꼴),
  재개 상태 = 어댑터·옵티마이저·난수만. 하류(eval·rl)는 전체 학습 산출과 같은 꼴로 읽음. 출발 전 점검 ⑧ = 병합 동일성.
- 공용 학습 엔진: `src/pmodel_sft/_vendor/pmodel_train/`(`packages/pmodel-train` 기계 사본 — 손으로 고치지 않음,
  `PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor sync --tool sft --package train --verify`).

```
python -m pmodel_sft train --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_sft postcheck <산출물 디렉터리>
python -m pmodel_sft toolspec --check|--write
```

시험: `CUDA_VISIBLE_DEVICES= python -m pytest tools/sft/tests -m 'not gpu and not network'`(CPU 묶음은 train-hf 인터프리터와 HF 캐시의 Qwen3 토크나이저가 있을 때만).
