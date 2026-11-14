---
name: project-gen-engine-step2
description: 생성 엔진 단계 2(gc-4) 회차 — 장부는 키를 정렬해 저장해 스키마 속성 순서를 잃음·플러그인은 함수 자체 등록(닫힘 지문)·reads_params 에 단위 나누기 파라미터 넣으면 열쇠가 흔들림·ruff format src 통째 금지(_vendor)·하네스 heredoc 제약
metadata:
  type: project
---

생성 엔진 이행 단계 2(묶음·플러그인·factcheck 이동·검증기 정본·열쇠 식 판 2, 2026-11-14) 회차에서 배운 것.

- **호출 장부는 키를 정렬해 저장한다** → `pack extract` 로 장부에서 뽑은 스키마·도구 정의는 속성 순서를 잃는다. 구조 출력(판정 스키마의 `checklist` 가 `verdict` 앞)은 순서가 뜻이라, 순서는 **옛 코드의 상수**에서 가져와 파일에 쓰고 장부와는 canonical(키 정렬) 같음으로만 대조했다. extract 는 이미 있는 파일을 덮지 않고 대조만 한다. **How to apply:** 장부에서 스키마를 뽑을 때 출력 파일 키 순서를 반드시 코드 값과 맞춘다(`test_checklist_items_and_reasons_equal_the_judge_schema_enums` 가 속성 순서도 단언).
- **플러그인 등록은 함수 객체 자체**(`R.register(kind, name, version=)(rpreq.feedback_of)`)로 하면 `fn.__module__` 이 구현 모듈이라 import 닫힘 지문이 정확하다(래퍼 모듈에서 시작하면 두 쪽이 같은 닫힘). 한 모듈에 요청·검사 코드가 섞인 qagen `units.py` 는 갈라내지 못해 닫힘이 같다(남은 일).
- **`reads_params` 함정**: 단위 나누기(`units`·`span`) 플러그인에 `forms`·`min_chars`·`limit` 같은 「어느 단위가 있나」 파라미터를 적으면 요청 쪽 `params` 에 들어가 실행 쪽 칸이 `unit_key` 를 흔든다. 자리 하나의 요청 바이트를 바꾸는 칸만 적는다(`qa_rules`·`boundary_terms`). 시험 `test_run_side_param_moves_neither_key` 가 잡음.
- **YAML 1.1 `on:`** 은 불리언 True 키 — `pack.yaml loop.<칸>.on` 은 로더가 `True` → `"on"` 으로 되돌린다(정렬 `canonical` 이 str/bool 비교로 터졌음).
- **`ruff format <src 폴더>` 금지 재발**: rephrase `_vendor/manifest.py`·`keyindex.py` 가 어긋나 파일 사본 동일성 시험이 깨졌다(`git checkout` 으로 복구). 파일 이름을 지정해 포맷할 것. 엔진 사본(`_vendor/pmodel_gen`)은 정본을 먼저 포맷한 뒤 `vendor sync`.
- **`RELEASES.json` 행은 덧붙이기만** — 정본이 최종일 때 한 번만 `vendor release`(gc-4). 그 뒤 엔진을 또 고치면 gc-5 가 필요하니 엔진 쪽 시험·문서를 먼저 끝내고 release.
- **하네스**: heredoc 이 든 긴 `python3 - <<EOF`·`cat >> file <<EOF` 가 「too complex」로 자주 거부됨 → Write 도구로 스크립트를 work/scratch-t2 에 쓰고 `python3 -I 파일` 로 실행. `git` 이 든 명령은 `&&`·`;` 로 못 묶음. `python3 -I` 는 PYTHONPATH 를 무시하니 엔진 명령은 `-I` 없이.
- **재생 동등성(원격 0)**: rephrase 3,203/3,203·qagen 2,214/2,214 호출 열쇠, 단위·레코드 차이 0 — `replay_diff` 허용 목록에 `gen.harness.runner`·`harness.runner`·`gen.pack`·`gen.gencore`·units.json 새 머리 칸(`pack`·`plugins`·`gencore`·`verifiers`)·`checker_version`·`contract_version`·measure `.pack` 을 더함. 샌드박스 전후 `find output -newermt` 0.
