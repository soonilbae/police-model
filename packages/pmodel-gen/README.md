# pmodel-gen — 생성 엔진 정본

생성 도구(`rephrase`·`qagen` … 앞으로 SFT·RL·평가 문답)가 **같이 쓰는 코드의 정본**이다. 설계는 `docs/design/generation-engine.md`(판 2).

- 이 폴더는 **정본**이다. 도구는 이 코드를 직접 import 하지 않고 `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_gen/` 의 **기계 사본**을 쓴다(도구끼리·도구와 엔진이 서로 import 하지 않음 — 도구 독립).
- 사본은 손으로 고치지 않는다. 정본을 고치면 `GENCORE_VERSION`(`src/pmodel_gen/__init__.py`)을 올리고 아래 명령으로 판 기록·사본을 갱신한다. 사본 무결성·정본 = 기록·두 도구 사본 동일은 `packages/pmodel-testing` 이 지킨다.

```
PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor sync --tool rephrase --verify
PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor check
PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor status
PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor release     # RELEASES.json 에 지금 판 한 행(덧붙이기만)
```

이 명령은 개발 시점의 소스 작업 명령이다(데이터 산출 단계 실행이 아님 — 설계 §E7.2). `devtools.py`·`testing/` 은 사본에 싣지 않는다.

## 모듈 (설계 §E2.2)

`canon` `errors` `endpoint` `request` `transport`(실행 엔진 `openai_http`·`replay`) `fake`(`fake` 엔진) `ledger` `registry` `pack` `cleanup` `quotes`
`cells/{single,tool_loop,judge}` `flow` `measures` `output` `scope`. 도구 쪽 `gencore.py` 는 옛 이름을 이 사본에서 다시 내보내는 호환 껍데기다(단계 2 에서 지움).

엔진은 도구 고유의 실행 틀(`_frame`)·manifest 사본·사실 검사 모듈을 import 하지 않고 `pmodel_gen.bind(frame=…, manifest=…, factcheck=…)` 로 주입받는다.

## 시험

```
PYTHONPATH=packages/pmodel-gen/src python -m pytest -q -p no:cacheprovider packages/pmodel-gen/tests
```

사슬 대조(`testing/chains.py`)·장부 재생 대조(`testing/replay_diff.py`)는 개발 전용이며 `output/` 장부가 없는 기계에서는 건너뛴다.
