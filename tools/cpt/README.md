# pmodel-cpt

추가 사전학습(`train`) — 판 1 은 엔진 hf(transformers + torch, GPU 한 장 — `num_gpus` ≥ 2 면 FSDP2 분할 학습, docs/tools/cpt.md §13)의 짧은 학습. 학습 데이터(`binidx`) + 시작 체크포인트(`checkpoint_hf`) →
최종 체크포인트(`checkpoint_native`, 꼴 hf) + 학습 기록(`train_trace`). 계약·근거: [`docs/tools/cpt.md`](../../docs/tools/cpt.md), 공통 규약 [`docs/design/vertical-slice.md`](../../docs/design/vertical-slice.md).

- **환경**: train-hf 이미지 인터프리터(`envs/train-hf/bin/python`). 결정 조건(cuBLAS 작업 공간·결정 알고리즘·cuDNN·시드·단일 장치)은 도구가 언제나 켭니다 — 같은 기계·이미지에서 두 번 → 같은 content_id.
- **실행 전에 막는 것**: 토크나이저·문서 구분 토큰이 다른 입력, 차단 계보가 없는 학습 데이터, 학습 권리 deny, 메모리 추정 초과(장당, GPU 한 장 메모리에서 여유 몫을 뺀 값 — 파라미터 `headroom_share`(config `compute.train_memory_headroom_share`, 기본 0.10 = 옛 90% 와 같은 판정). 사전 검사에만 쓰여 `cache_ignore` — 값을 바꿔도 산출 정체·run_key 는 그대로 — docs/tools/cpt.md §14).

```bash
PYTHONPATH=tools/cpt/src envs/train-hf/bin/python -m pmodel_cpt train --params params.json --out output --run-dir output/_dev_runs/cpt.train
PYTHONPATH=tools/cpt/src envs/train-hf/bin/python -m pmodel_cpt train ... --precheck-only   # 스텝 수·메모리 추정까지
PYTHONPATH=tools/cpt/src envs/train-hf/bin/python -m pmodel_cpt postcheck output/cpt/<이름>/<id12>
```

- 표본 실행: params 의 `limit = N` → 앞 N 스텝, `status.sample.json`, 산출물은 승격·전체 실행의 입력이 되지 않음(`cpt.extrapolated_full` 에 전체 외삽).
- 시험 손잡이 `PMODEL_CPT_BREAK=nondeterministic`(결정 조건 끔 — 음성 대조 전용): 산출물에 `cpt.test_knobs` 표지가 붙고 캐시 포인터에 오르지 않음. 정상 실행에는 쓰지 않습니다.
- 결과: `measures.json`(스텝·토큰·손실 처음/끝·최대 GPU 메모리·결정 조건·토큰 장부), `trace.jsonl`·`data_order.json`.
