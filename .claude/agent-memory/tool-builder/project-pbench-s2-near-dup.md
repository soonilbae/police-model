---
name: project-pbench-s2-near-dup
description: pbench 판 6 S2(overlap·길이 적응 근접 중복) — 「고정 0.8 이 어긋나는 쌍」은 글 끝에 한 글자 붙인 짧은 쌍(치환이 아님)·거부된 차단목록 입력은 final 이 외부 문항에서 직접 짓도록·contam/near_index parents carries 결함·워크트리 status 비교법
metadata:
  type: project
---

- **고정 0.8 vs 길이 적응이 갈리는 쌍**: 한 글자 *치환*은 짧은 글에서 Jaccard 가 낮아(L−9)/(L+1) 둘 다 합치지 않음 → 음성 대조가 안 잡힘. 갈리는 쌍은 **대조 글 맨 끝에 한 글자를 붙인** 짧은 쌍(5-그램 하나만 늘어 Jaccard ≈ 0.9) — 고정 0.8 은 합치고 `L ≤ e` 는 완전 일치만. 시험 자료는 마지막 정렬 보기에 한 글자 더.
- **부동소수 ⌈0.01·n⌉ 금지**: 틀 문구 되풀이 하한은 `max(20, (n+99)//100)` 정수 셈(100 의 배수 근처에서 한 칸 어긋남) — 산출·독립 재셈 둘 다 정수로.
- **거부된 승인 대상은 입력에서 빼고 소비자가 직접**: `holdout_v01` 이 받던 blocklist-tune/general 은 거부(되살릴 수 없음)라 영원히 막힘 — final 이 적격 외부 문항 전부(개발 tune·풀·KMMLU·지문 때문에 못 실은 봉인 문항)의 파생 줄을 원문 질문으로 직접 더함. 증거 시험 = 실제 holdout_dev 두 차단목록을 만들어 ⊆ 확인.
- **tool.toml `[[produces]]` parents 의 `carries_rights`**: 해시·id 만 있는 산출(contam·near_index·profile)에 `true` 를 두면 산출 권리(allow)가 parent 상한을 넘어 `pmodel decide` 승인(promote)이 거부됨 — `false`(id_registry 꼴)로. 도구 시험으로는 안 잡히고 `registry.promotion_problems`→`rights.ceiling_problems` 에서만 걸림.
- **워크트리에서 pmodel status 비교**: `pmodel.toml`·`recipes/police/config.local.yaml` 이 gitignored 라 워크트리에 복사해야 하고(본 저장소 파일은 안 건드림), 파이썬은 워크트리 `packages/*/src:tools/*/src` PYTHONPATH(types.toml 이 core 패키지에 있음) + env PMODEL_OUTPUT/CORPUS/WORK 를 본 저장소로. 공유 output 에서 다른 에이전트가 돌고 있어 chunk 같은 단계 줄이 시간에 따라 바뀜 → **`git archive HEAD` 기준 사본**(/tmp/base_s2)과 연달아 비교해 내 변경 몫만 가림. status 한 번이 1~2분(백그라운드로).
- **test_contract_tools 6건은 기준 커밋에서도 실패**(qagen·rephrase tool_toml_shape·postcheck_covers 3·smoke_budget_sum) — pbench 의 `suite.group_matches_registry`·`suite.gate_human_authored_only`·`suite.gen_only_reviewed` 가 types 에도 공통에도 없는 이름(S1 이후 결함, 계약 설계 몫).
- 같은 소스 사본 시험(PB-72)은 prep 파일에서 `ast` 로 함수 소스를 뽑아 대조(도구 사이 import 금지) — `ruff format` 을 mhash.py 에 돌려도 같았음.
