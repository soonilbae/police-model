---
name: project-p1-close-tests
description: P1 마무리 묶음 시험(설정 분리 CF·RP2·JB1·AL1) — packages/pmodel-testing/tests/test_p1_close_te.py, 설정 직접 읽기 → read_base_config 이행, 음성 대조 방식
metadata:
  type: project
---

- `config.yaml` 을 직접 yaml 로 읽던 시험·라이브러리는 `pmodel_core.recipe.read_base_config(<레시피 폴더>)` 로(설정이 config/*.yaml 로 나뉨). 글(주석)을 봐야 하면 config.yaml + config/*.yaml 이어 붙인 글(`hwp2md_te_lib.config_text`). 레시피 사본을 만드는 시험은 `config/` 도 함께 복사.
- CF1 은 저장소 시험: git HEAD 의 단일 config.yaml 사본 vs 나눈 레시피, 도구 소스는 한 번 복사해 둘이 공유(같은 순간 지문). HEAD 이후 더해진 키(`compute.jobs_memory_floor_gb`·`holdout.eval_overlap_min_chars`)는 선언 집합으로 고정하고 어떤 run 도 읽지 않음을 같이 봄(새 키를 run 이 읽으면 CF1 전제가 깨짐 — 그때는 이 두 키를 기준에서 빼는 방식이 아니라 계약을 다시 봐야 함).
- spine 음성 대조는 시험 안에서 core src 사본에 변이를 심고 `PYTHONPATH` 로 가리켜 같은 판정이 거짓이 되는지 확인(runner.py·recipe.py 문자열 하나). smoke.pmodel 의 extra_env PYTHONPATH 는 netblock 을 덮으므로 `[mut, smoke.NETBLOCK]` 로 이어 줌.
- RP2 모양: 산출물 + status.json 은 있고 `_runs/<단계>/<run>/attempt_*` 만 없음(shim 산출물). 소스 지문이 바뀌어도(키가 달라져도) 안 띄움.
- JB1 은 stub-a `PMODEL_STUB_SLEEP`·`PMODEL_STUB_BREAK=open_socket`·trace 로그로 동시성·실패 정지를 잼. 메모리 하한은 가짜 큰 값(1e9 GB)을 config 에.
- AL1: 「실질 전체 표본」은 ingest 잠금이 표본으로 받지 않아 실제 산출물로 못 만듦 — 승인 근거 안 됨 표시는 spine 합성 시험만 봄.
- t23 음성 대조는 판 17 로 ingest 에 실행 규약이 생겨(순서 변이 관찰 불가) 「승인 대기 검사를 끄면 대기가 사라짐」 변이로 바꿈.

**판 17 ingest 시험(2026-10-31)**: `tools/ingest/tests/test_v17_te{,_defects,_overlap,_docs}.py` + `v17_lib.py`. 도구 소스는 한 번 복사한 스냅숏(`U.copy_tools`)으로 spine·shim 이 같은 지문을 쓰게(구현자가 src 를 고치는 중이면 라이브 src 와 섞으면 키가 어긋남). 음성 대조 환경(PMODEL_TE_SRC_BASE)이면 그 스냅숏의 ingest src 를 변이 사본으로 바꿈. 판 12 옛 shim 으로 도는 회귀 시험은 `copy_recipe(single_config=True)`(합친 단일 config.yaml 사본). 변이 133~139. DOC1 은 문서 예시 JSON 의 최상위 키를 깊이 따라 읽어(잘려도) 실제 산출물·types.toml 선언과 대조.

**막힌 곳 고침 회차(§5.21)**: 외부 자원 시험은 `pytest.skip("<자원> 없음 — <자리>")`(taxonomy 는 h15_orig_rules.corpus_dir() 이 env→pmodel.toml→<repo>/corpus 순, sc00 은 이월 목록의 산출물이 output/ 에 있는지, train-hf 는 vslice_lib.require, root 실행자는 chmod 읽기 전용 시험 skip). `packages/pmodel-testing/tests/test_p1_screen_te.py`(UX1~3: 합성 stub 저장소 CLI, 긴 경로 저장소 이름으로 300자 초과 줄 만듦)·`test_ts1_te.py`(AST 로 skip 이유 글 점검). 서식: 시험·스크립트 84 파일을 `ruff format` — 남의 진행 중 파일(test_v18_dev·pdf2md src)은 건드리지 않고 보고. sc00 도구별 derivation_key 일치 시험은 도구 소스가 산출물 뒤에 바뀌면(pdf2md show 추가 등) 「일치 하나 이상」이 깨짐.

**FX 단계 격리 시험(D2-0293 ②)**: `packages/pmodel-testing/tests/test_fx_stage_isolation_te.py`. 단계 그래프는 레시피 consumes 로 따로 계산(후손 닫힘 밖은 안 변해야 함). 한계: 저장소 레시피는 승인 전 상류 탓에 대부분 단계가 막혀(plan 오류 코드만 비교) 키 비교가 실제로 도는 곳은 register·tiny_init 뿐 → 합성 stub(make→evaluate)·도구 source 지문 직접 대조(FX2)·ingest 골든 재실행으로 보강. 실제 발견: register run 이 convert.yaml(`convert.amend_tags`)·mix.yaml(`replay.augmentation_types_allowed`)을 읽음(FX1·FX5 빨강). types.toml 흔들기는 core 사본 + PYTHONPATH, requires 가 없는 종류는 새로 넣음(spine 은 모르는 requires 이름을 무시).
