---
name: project-pbench-holdout-dev
description: pbench holdout_dev(기준점용 개발 묶음, D2-0433·§19) — spine R1 때문에 새 명령으로 갈라야 했음·새 measure 칸은 다른 명령 산출에 넣으면 옛 시험 4건이 깨짐·기존 바이트 불변을 git 기준 커밋 소스와 사슬 대조로 증명
metadata:
  type: project
---

- 계약이 「holdout 의 external 갈래 확장·새 명령 없이」라 했으나 spine 은 레시피 run 의 `outputs` 키 집합 = `roles_for(params, command)` 를 요구하고(`config.check_run_outputs`) `[[produces]].when` 은 `adapter_in` 만 받음 → `suite_easy` 없이 `suite_pool` 을 내는 run 은 **명령으로만** 가를 수 있다. `holdout_dev`(mix 의 cpt·count 선례)로 구현하고 보고. 계약 문안과 어긋나면 먼저 spine 규칙(`spec.py roles_for`·`config.check_run_outputs`)을 확인할 것.
  **Why:** 레시피 주석 초안이 로드 불가였음. **How to apply:** 도구에 「조건부 산출 역할」이 필요하면 `[[produces]].commands` 로 가르고, 입력 역할은 `[[consumes]].commands`·parent `optional` 로.
- 새 measure 칸을 다른 명령 산출의 measures.json 에도 null 로 넣으면 옛 「바이트 불변」 시험(test_pbench_v4_dev PB-47 둘·v4_te PB-47·PB-58)이 「계약 밖 새 measure」로 깨짐 → 새 칸은 그 명령에서만 쓰고(`MEASURE_DEV_ONLY`) 필수 이름 목록(`holdout_measure_names`)도 command 로 가름. 옛 소스 산출물의 단독 postcheck 가 통과해야 함.
- 「기존 산출 바이트·run_key 불변」 증명법: `git archive <기준 커밋> tools/pbench/src` 를 임시 폴더에 풀고 vslice `Chain` 두 개(옛 소스 env / 새 소스)로 ids → holdout 을 돌려 content_id·params 해시·산출 파일 바이트 대조 + 옛 산출물에 새 단독 postcheck + `runner._compat_why`(소스 지문만 다른 성분은 호환). run_key 는 source_digest 가 들어 소스를 고치면 반드시 바뀜 — 호환 판정이 `_COMPAT_SKIP` 으로 건너뜀. 음성 대조는 기본값(easy_share) 변이 소스를 새 쪽으로.
- 시험 실행: 워크트리에서 PYTHONPATH 를 `packages/*/src:tools/*/src` 로 앞세운 py.sh(scratchpad 하위 폴더), 옛 소스 전체 시험은 `git archive HEAD` 사본에서 따로(작업 중 소스를 고쳐도 기준선이 안 흔들림). pmodel-testing 전체는 20분 넘게 걸려 도구 관련 파일만(contract_tools·sc00·prep_v2_consumers·p1_close·fx_stage_isolation).
