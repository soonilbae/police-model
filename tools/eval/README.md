# pmodel-eval

평가 하네스(`evaluate`) — 판 1 은 닫힌 책·0-shot. 평가 묶음(`eval_suite`) × 체크포인트 하나 → 결과(`eval_results`). main 문항은 **보기 문자 우도 + 보기 순환**
(정답이 모든 자리를 한 번씩 — 순환 평균이 주 지표), easy 문항은 정답 BPB(**보기 목록 없는 `render-2`** — `질문: …\n답:` 뒤 `" " + 정답`, D2-0428 ②; main 은 `render-1`, 결과 `bundle.json` 의 `harness_version = eval-2`·`render.id`). 계약·근거: [`docs/tools/eval.md`](../../docs/tools/eval.md), 공통 규약 [`docs/design/vertical-slice.md`](../../docs/design/vertical-slice.md).

- **환경**: train-hf 이미지 인터프리터(`envs/train-hf/bin/python`).
- **봉인 문항**(final_aux·final_heldout — 옛 이름 gate_once, D2-0428)은 spine 이 낸 일회용 토큰(env `PMODEL_SEALED_TOKEN`)으로만 엽니다 — 직접 실행은 `sealed_access_denied`. 시작 전 검사는 토큰을 쓰지 않습니다.
- 모델 최대 길이를 넘는 문항은 자르지 않고 빼며 `bundle.json.dropped_items`·장부 `dropped.prompt_too_long` 에 셉니다.
- 무작위 초기화 모델의 점수는 우연 수준(`eval.chance`)이 정상입니다 — 판 1 점수는 배선 확인일 뿐 판정·논문 수치가 아닙니다.

```bash
PYTHONPATH=tools/eval/src envs/train-hf/bin/python -m pmodel_eval evaluate --params params.json --out output --run-dir output/_dev_runs/eval.evaluate
PYTHONPATH=tools/eval/src envs/train-hf/bin/python -m pmodel_eval evaluate ... --precheck-only
PYTHONPATH=tools/eval/src envs/train-hf/bin/python -m pmodel_eval postcheck output/eval/<이름>/<id12>
```

- 시험 손잡이(시험 전용 — 산출물에 `eval.test_knobs` 표지, 승격·하류 해석 거부, 캐시 포인터에 오르지 않음): `PMODEL_EVAL_ENGINE=fake`(CPU 가짜 엔진 — torch 없이 돎), `PMODEL_EVAL_BREAK=skip_access|nondeterministic`(음성 대조).
- 결과: `results.jsonl`(문항 × 순환 한 줄 — 렌더한 프롬프트·보기마다 로그 확률), `bundle.json`(과제별 점수·95% CI·우연 수준), `measures.json`(노출 표지별 점수 `eval.by_task`).
