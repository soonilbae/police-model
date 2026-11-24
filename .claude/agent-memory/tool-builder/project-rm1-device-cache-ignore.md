---
name: project-rm1-device-cache-ignore
description: R-M1 cpt·sft 장비 값 cache_ignore: spine [compat] 은 params 를 비교해 옛 run 을 못 덮음·골든 params_hash 만 바뀜 재구성 증명·toolspec --write 가 사본 서식 흔듦·sft 는 gpus 칸 없음
metadata:
  type: project
---
2026-11-24 회차 R-M1(D2-0685, cpt.md §14.7 · sft.md §40): cpt `gpus`·`gpu_memory_gb`, sft `gpu_memory_gb` 를 cache_ignore 로.

- **spine `[compat]` 은 params 를 덮지 못함**: runner `_compat_body` 는 contract_version·tool_version·source_digest 만 건너뛰고 params 는 비교. 기존 파라미터를 cache_ignore 로 옮기면 그 값이 든 옛 실행 기록(`output/_runs/<stage>/<run>/attempt_*/plan.json` components.params)은 호환이 안 됨 → 끝난 run 은 다시 돎. tiny_cpt 는 vertical_slice 꺼짐이라 낡음 0.
  **How to apply:** 「[compat] 으로 낡음 0」 지시가 와도 params 성분이 바뀌는지 먼저 plan.json 으로 확인하고 보고에 구분해 적는다.
- **필수(기본값 없는) 파라미터를 cache_ignore 로 옮기면 단독 postcheck 가 깨짐**: resolved_config 본문만으로 `Params.model_validate` 하던 곳(cpt·sft checks.postcheck, 시험 `_params_of`)이 ValidationError. 빠른 시험은 다 통과하고 CPU 종단 10 건만 잡음 → `params_of_artifact`(본문 + run_context.params_ignored). headroom_share 는 기본값이 있어 숨어 있던 함정.
  **How to apply:** cache_ignore 로 옮길 이름이 required 인지 먼저 보고, 「resolved_config params 로 모델 재구성」하는 곳을 grep.
- 골든(c1·c2)의 params_hash 칸은 정체라 예정대로 바뀜 → 새 resolved_config params 에 fixture 장비 값을 다시 넣어 해시가 옛 값과 같음을 보이고(tmp/rm1/phash.py) 골든에 옛 값·근거 칸을 남김.
- `toolspec --write` 는 sync_copies 도 불러 errors.py·meaning.py 의 따옴표·끝 쉼표 서식만 바꿈 → 바꾸지 않은 사본은 git checkout 으로 되돌리고 `--check` 로 일치 확인.
- 전후 골든 틀: tmp/tr6 의 golden_cpt.py·golden_sft.py·run_golden.sh·cmp_golden.py + 다른 칸 분류 tmp/rm1/diffkeys*.py(yaml 도 읽음). cpt 976·sft 221 파일, 각 약 3 분.
- 하네스: `cd 워크트리 && … git diff` 섞인 명령·python heredoc+git 은 거부 → git 은 단독 명령, 스크립트는 tmp 에 Write.

[[project-training-audit-tt-fixes]] [[project-cpt-c6-ln]]
