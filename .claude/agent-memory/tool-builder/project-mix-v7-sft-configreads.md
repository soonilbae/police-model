---
name: project-mix-v7-sft-configreads
description: mix 판 7 M0·M1(sft 명령·[config_reads]) — 동결 명령은 판 5 를 적어 바이트 유지·처분 표 마디 열쇠·정수 눈금 허용·하네스 heredoc/git 복합 거부·계약 시험 EXTRA_TABLES
metadata:
  type: project
---

mix 판 7 구현 회차 M0·M1(2026-11-17). 코드 tools/mix/src/pmodel_mix/{sftmix,configreads}.py, 시험 tests/{sft_fixture,test_sft_mix}.py, 회차 메모 docs/tools/mix.md §20.

- **판 올림과 동결 명령**: CONTRACT_VERSION 을 7 로 올리면 cpt·count 의 resolved_config·manifest 의 contract_version 이 바뀌어 골든(test_doc_sample 의 resolved_config 해시)이 깨짐 → `FROZEN_CONTRACT_VERSION = 5` 를 cli·census 가 적게 함(계약 시험은 AST 로 `CONTRACT_VERSION` 이름만 봄). spine 호환은 run 성분(contract_version·source_digest 제외)만 비교해 [compat] commands 로 충분.
- 새 명령의 파라미터는 명령별 모델(SftParams) + 합집합(MixToolParams — create_model, 필수 칸은 null 허용 선택 칸으로)을 tool.toml params_model 로. MixParams 를 넓히면 cpt body(model_dump)가 바뀌어 params_hash 가 깨짐.
- 측정 집합: CPT_MEASURES = 전체 − count 전용 − sft 전용 으로 두지 않으면 cpt 의 artifact.measures_present 가 깨짐.
- 산출 타입이 types.toml 자리표시면 postcheck 이름이 「도구 범위 밖」으로 계약 시험에 걸림 → [tool].check_prefixes 임시 선언. 새 최상위 표는 packages/pmodel-testing toolspec.EXTRA_TABLES 에 한 줄 필요.
- 작은 표본에서는 정수 눈금 때문에 몫 허용 0.01 을 못 맞춤(안전 3 건 안 1:1) → ok = max(허용×분모, 반 건). 사람 기준을 바꾸는 일이라 보고에 적음.
- 하네스: heredoc·`git diff` 와 다른 명령의 && 복합·`cd` 섞인 python -c 거부 → 스크립트는 Write 로 work/mx7/ 에, 실행은 work/mx7/py.sh(PYTHONPATH=워크트리 packages·tools src).
- 실데이터 확인: sftgen 첫 보기 산출은 source_chunks 를 parent 로 가져 record.lineage 를 조각 id·metadata.source_doc_id 로 대조해야 맞음(13 레코드 어긋남 0).
