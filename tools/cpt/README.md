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

- **판 3(본 크기 학습 — docs/tools/cpt.md §15, 구현 회차 C1)**: 구간(main·anneal)이 있는 학습 자료(mix `blend`)는 구간마다 섞어 main 다음 anneal 로 한 바퀴(`schedule.budget_tokens: null`) 학습합니다. 학습률 일정 `wsd`(예열 → 일정 유지 → 감쇠 구간 첫 걸음부터 선형 감쇠 → 바닥 `decay_floor`)·학습률 탐침용 `warmup_stable`(감쇠 없음), 정점은 `lr_peak`(본 크기)·`schedule.lr_peak`(tiny) 가운데 하나. 바닥까지 내린 체크포인트에서 다시 예열하면 실행 전에 막습니다(`rewarm_forbidden`). 정점·바닥이 비었거나 탐침 대기(`probe`)면 기본값으로 대신하지 않고 막습니다(`param_value_missing`). 구간 없는 학습 자료 + `linear_to_zero`(tiny 배선)는 판 2 와 같은 산출입니다.
- **명령 넷(판 3 — 구현 회차 C3·C4)**: `train`(위) · `stable`(예열 → 감쇠 시작 직전까지 — 평가 지점 묶음 + 재개 상태) · `pretrain`(처음부터 끝까지, 또는 `stable` 의 상태에서 감쇠 구간만 — 최종 + 평가 지점 + 병합) · `preflight`(출발 전 점검 — 본 학습과 같은 설정으로 앞 몫(`preflight_check.share`)만 학습해 점검 ①~⑧ 과 학습 계획(예상 장비 시간·학습 자료 점검표 요약)을 냄). 점검이 하나라도 통과하지 못하면 산출을 내지 않고 `preflight_check_failed` 로 멈춥니다. 사람이 점검 산출을 승인해야 본 크기 `stable`·`pretrain` 이 시작하고, 점검과 다른 학습 자료·모델·장비 쪽 설정이면 `preflight_mismatch` 로 막습니다. 장비 값(`gpu_peak_tflops` 등)은 config `compute.*` 한 곳에서 받습니다.
- **학습 중 망각 경보(판 3 — 구현 회차 C5)**: `stable`·`pretrain` 은 eval 이 미리 만든 망각 문항(`probe`)을 첫 걸음 전에 학습 전 모델로 채점해 eval 의 기준 점수와 맞는지 확인하고(점검 ⑤b — 어긋나면 `preflight_check_failed` 로 시작하지 않음), 평가 지점마다 다시 채점합니다. 일반 능력 평균이 학습 전보다 문턱(`forgetting_alarm.drop_pp`)을 넘게 떨어지거나(`forgetting_alarm`), 개발 기출 정확도가 뚜렷이 낮은 지점이 연속으로 나오면(`domain_alarm`) 그 지점까지의 재개 상태를 쓰고 멈춥니다. 사람이 보고 계속하려면 config.local.yaml 에 그 경보의 `acknowledged_until_tokens: <지점 토큰>` 을 적고 같은 명령을 다시 돌립니다 — 같은 자리에서 이어 가고 산출은 경보 없이 끝까지 간 학습과 같습니다. 기계는 학습을 끝내거나 설정을 바꾸지 않습니다.
- 표본 실행: params 의 `limit = N` → 앞 N 스텝, `status.sample.json`, 산출물은 승격·전체 실행의 입력이 되지 않음(`cpt.extrapolated_full` 에 전체 외삽).
- 시험 손잡이 `PMODEL_CPT_BREAK=nondeterministic`(결정 조건 끔 — 음성 대조 전용): 산출물에 `cpt.test_knobs` 표지가 붙고 캐시 포인터에 오르지 않음. 정상 실행에는 쓰지 않습니다.
- 결과: `measures.json`(스텝·토큰·손실 처음/끝·최대 GPU 메모리·결정 조건·토큰 장부·판 3 은 구간별 걸음과 학습률 일정), `trace.jsonl`(판 3 은 걸음 시간·자르기 칸 더함)·`data_order.json`(판 3 은 구간별 칸), 판 3 체크포인트의 `checkpoint.json` 에 일정 기록(`schedule` — 다음 학습의 재가열 검사가 읽음).
