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

## 문항 꼴 표지 — `forms`·`formcheck`(docs/tools/eval.md §18·§19)

평가 하네스와 별개로 CPU 에서 몇 초에 도는 두 명령입니다(엔진·GPU 없음, 결정적). 기출·KBL·KCL 문항에 「사례 꼴」(규칙 `cf-1` + 과제표 `tm-1`)과 기출 원천 유형을 붙여, 평가가 「사례 적용」 하위 점수를 따로 내게 합니다.

- `forms` — 반입 산출 `qa_jsonl`(여럿) → `item_forms`(문항 id 별 표지, **글 없음**) + (열린 묶음 `pool` 을 주면) `form_sheet`(사람 확인 시트). 봉인 묶음을 `pool` 로 주면 `sheet_pool_sealed` 로 거부하고 그 문항은 읽지도 않습니다.
- `formcheck` — 사람이 채운 양식(config `eval.item_forms.judgments_path`·`judgments_sha256`)과 시트 → `form_check`(정밀도·놓침 Wilson 구간, 통과 기준 판정). 빈 판정 칸이 있으면 `judgments_unfilled`.
- `evaluate` 는 승인된 `item_forms` 를 **선택 입력** `forms` 로 받으면 결과 줄에 표지, `bundle.json` 에 하위 점수(`subscores` — 원천마다 사례 꼴/그 밖, 엄격 정오 Wilson)를 더합니다. 입력이 없으면 결과가 이 기능 전과 같은 바이트입니다.
- 규칙의 바이트 정본은 `src/pmodel_eval/rules/forms_rules.json`(sha256 이 표지 산출 머리에 들어감). 한 이름(`cf-1`·`tm-1`)의 뜻은 바꾸지 않고, 고치면 이름을 올립니다.
- 시험: `tools/eval/tests/test_eval_forms.py`(합성 자료만 — 어떤 원천 본문도 싣지 않음).

```bash
PYTHONPATH=tools/eval/src python -m pmodel_eval forms --params params.json --out output --run-dir output/_dev_runs/eval.forms
PYTHONPATH=tools/eval/src python -m pmodel_eval formcheck --params params.json --out output --run-dir output/_dev_runs/eval.formcheck
```
