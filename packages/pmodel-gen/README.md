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

`canon` `errors` `endpoint` `request` `transport`(실행 엔진 `openai_http`·`replay`) `fake`(`fake` 엔진) `ledger` `cleanup` `quotes` `cells/{single,tool_loop,judge}` `flow` `measures` `output` `scope`
— 단계 1(gc-3). 단계 2(gc-4)에서 더해진 것:

- `schema` — 출력 스키마 파일 읽기·`response_format`/최종 답 도구 정의 짓기·작은 검사기(속성 순서를 지킴).
- `pack` — 생성기 묶음 읽기·선언 `pack-1` 검사·요청 쪽/검사 쪽 지문(`request_digest`·`check_digest`)·파라미터 참조 풀기(닫힌 변환표)·skill 이어 붙이기(`compose`)·프롬프트 채우기(`render`)·`pack.version_bumped` 판정. skill 읽기(`load_skill`)·시스템 프롬프트 이음도 여기.
- `registry` — 코드 플러그인·검증기 이름 등록표(`Registry`)와 **import 닫힘 지문**. 요청 쪽/검사 쪽 종류표 `KEY_SIDE`. 용도는 어휘(`pack.PURPOSES`)만.
- `keys` — `unit_key` 판 2 식·`checker_version` 식(엔진 사본 tree_digest 포함)·파라미터 열쇠 쪽 공통 표(`COMMON_KEY_SIDE`)와 분류 기준 한 줄.
- `packflow` — 묶음 선언과 등록된 플러그인 **이름**만으로 단위 하나를 끝까지 도는 공통 흐름(gc-5): generate(단계 여럿·후보 n 개·단일 호출 또는 `ToolLoopRunner` 도구 반복) → check(단계별, 이름으로 부름) → rewrite(c1) → select → solve(역할 judge|solver, 모델 여럿 × k 회) → verify(검증기 표) → filter(거름 값은 파라미터 경로) → judge(점검표 구조 출력 + 인용 재대조) → rewrite(c2) → record · run 끝 probe(망침 표본). **엔진 수정 없이 새 생성기**를 만든다는 약속의 시험대는 `tests/test_packflow.py`(SFT 류 두 단계)·`tests/test_packflow_cells.py`(RL 류 solve 2모델 k=2 + verify + filter, 평가 류 judge + c2 고쳐 쓰기 + probe + 도구 반복). 두 이행 도구(rephrase·qagen)도 이 흐름으로 돈다 — 도구 안에는 플러그인·묶음·얇은 cli 만 남는다(`docs/design/generation-engine.md` §E3·§E5).
- `factcheck` — 공용 사실 검사(숫자 표기 `numnorm-1`·다르게쓰기 C1 검사·망침) 정본 한 곳(옛 두 도구의 바이트 같은 사본 2,702줄을 옮김 — 엔진 설계 Q-E5 (가)).

도구 쪽 `gencore.py` 는 옛 이름을 이 사본에서 다시 내보내는 호환 껍데기다. 엔진은 도구 고유의 실행 틀(`_frame`)·manifest 사본을 import 하지 않고 `pmodel_gen.bind(frame=…, manifest=…)` 로 주입받는다.

검증기 정본은 따로 `packages/pmodel-verify`(`vf-N` 판, `RELEASES.json`) — 같은 사본 규칙: `python -m pmodel_gen.devtools vendor sync --tool <도구> --package verify`. 묶음 뽑기(개발 명령): `python -m pmodel_gen.devtools pack extract --from <장부> --tool <도구>`(이미 있는 파일은 덮지 않고 장부와 대조만 — 장부는 키를 정렬해 저장하므로 속성 순서를 잃음).

## 시험

```
PYTHONPATH=packages/pmodel-gen/src python -m pytest -q -p no:cacheprovider packages/pmodel-gen/tests
```

사슬 대조(`testing/chains.py`)·장부 재생 대조(`testing/replay_diff.py`)는 개발 전용이며 `output/` 장부가 없는 기계에서는 건너뛴다.
